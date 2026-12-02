"""Bounded API polling with independent persisted alert state."""
import asyncio
from datetime import timedelta
import logging
import sqlite3
from aiohttp import ClientError, ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .flight import FLIGHT_URL, parse_flights
from .hotel import parse_hotels, market_observations, hotel_access, hotel_batch_size, hotel_price_confirmed
from .nordic import query_market, endpoint, convert_offers
from .climate import active as climate_active, matches as climate_matches
from .hybrid import enabled as hybrid_enabled, schedule, advance
from .locations import AIRPORTS, selected_codes
from .request_pool import DeferredSearch
from .history import scope_key
from .form_input import WATCH_SETTINGS, quiet_now
from .schedule import configured_times
from .offer_analysis import alternatives
from .archive import Archive
from .search import baggage_info, budget_price, potential_match, baggage_warning
from .search import URL, queries, parse, identity, satisfies_filters, matching, total_budget, notify_services, DEFAULTS

_LOGGER = logging.getLogger(__name__)

class TravelCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.entry = entry
        self.settings = {**DEFAULTS, **WATCH_SETTINGS, **entry.data, **entry.options}
        if self.settings.get("travel_type")=="hotel":self.settings=hotel_access(self.settings,hass.data[DOMAIN].get("_defaults",{}))
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.sent = {}
        self.digest_day=None
        self.digest_week=None
        self.base_interval=1440 if self.settings['watch_mode']=='market' else self.settings['interval']
        self.history_store = Store(hass, 1, f"{DOMAIN}.history.{entry.entry_id}")
        self.archive = hass.data[DOMAIN]["_archive"]
        self.history_error = False
        self.database_bytes = None
        self.comparisons = {}
        self.history_scope = scope_key(self.settings)
        self.favorites = {}
        self.favorite_store = Store(hass, 1, f"{DOMAIN}.favorites.{entry.entry_id}")
        self.favorite_lock = asyncio.Lock()
        self.last_success = None
        self.pool=hass.data[DOMAIN]["_pool"]
        self.hotel_client=hass.data[DOMAIN]["_hotel_client"]
        self.nordic_rates=hass.data[DOMAIN]["_nordic_rates"]
        self.climate_client=hass.data[DOMAIN]["_climate"]
        self.last_search_stats={}
        self.route_cursor=0
        self.hybrid_cursors={}
        self.hybrid_store=Store(hass,1,f"{DOMAIN}.hybrid.{entry.entry_id}")
        self.broad_offers=[]
        self.offer_queries={}
        interval=1440 if self.settings["watch_mode"]=="market" else self.settings["interval"]
        self.schedule_mode=self.settings.get("schedule_mode","interval")
        self.search_times=configured_times(self.settings)
        self._skip_initial_search=self.schedule_mode!="interval"
        super().__init__(hass, _LOGGER, name=entry.title, update_interval=timedelta(minutes=interval) if self.schedule_mode=="interval" else None)

    def protected_hotels(self,favorites=None):
        keys=set(self.favorites if favorites is None else favorites)
        if self.settings.get("favorite_hotel_key"):
            keys.add(self.settings["favorite_hotel_key"])
        return list(keys)

    async def async_load(self):
        cursor_data=await self.hybrid_store.async_load()
        if isinstance(cursor_data,dict) and cursor_data.get("scope")==self.history_scope and isinstance(cursor_data.get("cursors"),dict):
            self.hybrid_cursors={k:v for k,v in cursor_data["cursors"].items() if k in ("broad","priority","detail") and type(v) is int and v>=0}
        if isinstance(cursor_data,dict) and cursor_data.get("scope")==self.history_scope and type(cursor_data.get("route_cursor")) is int:
            self.route_cursor=max(0,cursor_data["route_cursor"])
        data = await self.store.async_load()
        if isinstance(data, dict):
            self.sent = data.get("sent", {}) if isinstance(data.get("sent"), dict) else {}
            self.digest_day=data.get("digest_day")
            self.digest_week=data.get("digest_week")

        try:
            await self.hass.async_add_executor_job(self.archive.initialize)
            legacy = await self.history_store.async_load()
            await self.hass.async_add_executor_job(self.archive.migrate,self.entry.entry_id,legacy,dt_util.now().date())
            self.database_bytes = await self.hass.async_add_executor_job(self.archive.size)
        except (sqlite3.Error,OSError):
            self.history_error=True
            _LOGGER.exception("Price archive unavailable; price-limit alerts remain active")
        favorites = await self.favorite_store.async_load()
        if isinstance(favorites, dict):
            self.favorites = {k:v for k,v in favorites.items() if isinstance(k,str) and isinstance(v,dict)}
        if not self.history_error:
            try:
                await self.hass.async_add_executor_job(self.archive.set_favorites,self.entry.entry_id,self.protected_hotels())
            except (sqlite3.Error,OSError):
                self.history_error=True
                _LOGGER.exception("Could not load favorite protection")

    async def async_toggle_favorite(self, key):
        async with self.favorite_lock:
            favorites = dict(self.favorites)
            if key in favorites:
                favorites.pop(key)
            else:
                if not self.last_update_success or (self.data or {}).get("status") not in ("ok","partial"):
                    raise ValueError("No current offers available")
                offer = next((o for o in self.data.get("offers", []) if o.get("hotel_key") == key), None)
                if not offer:
                    raise ValueError("Hotel not in current results")
                if len(favorites) >= 100:
                    raise ValueError("Maximum 100 favorites per search")
                favorites[key] = {k:offer[k] for k in ("hotel_name","country_name","country_code","destination_name","hotel_image","rating","guest_rating","history_key","departure_date","return_date","room_type","origin_airport_code") if k in offer}
                favorites[key]["saved_history_scope"]=self.history_scope
            await self.favorite_store.async_save(favorites)
            self.favorites = favorites
            try:
                await self.hass.async_add_executor_job(self.archive.set_favorites,self.entry.entry_id,self.protected_hotels(favorites))
            except (sqlite3.Error,OSError):
                self.history_error=True
                _LOGGER.exception("Could not synchronize archive favorite protection")
            self.async_update_listeners()

    async def _fetch(self, q, fresh=False):
        if self.settings.get("travel_type")=="hotel":
            access=hotel_access(self.settings,self.hass.data[DOMAIN].get("_defaults",{}))
            payload=await self.hotel_client.fetch(q,access["hotel_api_key"])
            return parse_hotels(payload,dict(q),self.settings,None if fresh else self._hotel_parse_stats)
        flight=self.settings.get("travel_type")=="flight"
        market=query_market(q,flight)
        url,currency=endpoint(market,flight)
        if market!="NO":
            stamp,rate=await self.nordic_rates.get(currency,dt_util.now().date())
        payload=await self.pool.fetch(url,q,fresh=fresh,priority=self.settings.get('watch_priority')=='high')
        offers=(parse_flights if flight else parse)(payload,currency)
        return convert_offers(offers,market,stamp,rate) if market!="NO" else offers

    async def _search(self, qs, today, fresh=False):
        combined = {}
        completed=0
        completed_markets=[]
        checked_stays=[]
        failed_markets=[]
        failed_routes=0
        attempted_routes=0
        hotel_search=self.settings.get("travel_type")=="hotel"
        market_of=lambda q:dict(q).get("gl","no") if hotel_search else query_market(q,self.settings.get("travel_type")=="flight").lower()
        climate_unknown=0
        climate_budget=[0 if fresh else 3,set()]
        require_climate=climate_active(self.settings)
        if not fresh:
            self.offer_queries={}
            self._hotel_parse_stats={}
        hybrid=not fresh and hybrid_enabled(self.settings)
        if hybrid:
            groups,plan=schedule(self.settings,qs,self.hybrid_cursors)
            completed_groups={k:0 for k in groups}
            attempted_groups={k:0 for k in groups}
            failed_groups={k:0 for k in groups}
            self.broad_offers=[]
        else:
            if not fresh and qs:
                offset=self.route_cursor%len(qs)
                qs=qs[offset:]+qs[:offset]
            limit=hotel_batch_size(self.settings) if hotel_search else 24
            plan=[("normal",q) for q in (qs if fresh else qs[:limit])]
        for kind,q in plan:
            try:
                results=await self._fetch(q,fresh=fresh)
            except DeferredSearch:
                if fresh:
                    raise
                break
            except (ClientError,asyncio.TimeoutError,ValueError,UpdateFailed) as exc:
                if not hybrid:
                    if not fresh and (hotel_search or len(qs)>1):
                        failed_markets.append(market_of(q))
                        failed_routes+=1
                        attempted_routes+=1
                        continue
                    raise
                # Isolate invalid/unsupported regional routes without marking them successful.
                attempted_groups[kind]+=1
                failed_groups[kind]+=1
                failed_markets.append(market_of(q))
                _LOGGER.debug("Hybrid route failed: %s",type(exc).__name__)
                continue
            completed+=1
            attempted_routes+=1
            completed_markets.append(market_of(q))
            if hotel_search:
                p=dict(q)
                checked_stays.append({"market":p["gl"],"check_in":p["check_in_date"],"check_out":p["check_out_date"]})
            if hybrid:
                attempted_groups[kind]+=1
                completed_groups[kind]+=1
            for offer in results:
                if offer.get("travel_type")=="flight":
                    offer["base_fare_without_checked_bag"]=not dict(q).get("checked_bag",0)
                if hybrid and kind=="broad" and AIRPORTS.get(offer.get("origin_airport_code"),(None,None))[0]!="NO":
                    continue
                if not satisfies_filters(offer, self.settings, today):
                    continue
                if require_climate:
                    try:
                        climate=await self.climate_client.evaluate(offer,today,climate_budget)
                    except (ClientError,OSError,ValueError,asyncio.TimeoutError):
                        climate=None
                    if climate is None:
                        climate_unknown+=1
                        continue
                    if not climate_matches(climate,self.settings):
                        continue
                    offer["climate"]=climate
                offer["bag_info"] = baggage_info(offer,self.settings)
                key = identity(offer)
                offer["history_key"] = key
                if hybrid and kind=="broad":
                    self.broad_offers.append(offer.copy())
                if key not in combined or offer["total_price"] < combined[key]["total_price"]:
                    combined[key] = offer
                    if not fresh:
                        self.offer_queries[key]=q
        if hybrid:
            self.hybrid_cursors=advance(self.hybrid_cursors,groups,attempted_groups)
            try:
                await self.hybrid_store.async_save({"scope":self.history_scope,"cursors":self.hybrid_cursors})
            except Exception:
                _LOGGER.exception("Could not persist hybrid search progress")
            self.last_search_stats={"hybrid":True,"failed_routes":sum(failed_groups.values()),"broad_completed":completed_groups["broad"],"broad_total":len(groups["broad"]),"priority_completed":completed_groups["priority"],"priority_total":len(groups["priority"]),"detail_completed":completed_groups["detail"],"detail_total":len(groups["detail"]),"routes_completed":completed_groups["priority"]+completed_groups["detail"],"routes_total":len(qs)}
        elif not fresh:
            self.last_search_stats={"routes_completed":completed,"routes_total":len(qs),"failed_routes":failed_routes}
            if qs:
                self.route_cursor=(self.route_cursor+attempted_routes)%len(qs)
                if hotel_search:
                    try:
                        await self.hybrid_store.async_save({"scope":self.history_scope,"route_cursor":self.route_cursor})
                    except Exception:
                        _LOGGER.warning("Could not persist hotel sampling progress")
            if hotel_search:
                self.last_search_stats["hotel_checked_stays"]=checked_stays
                self.last_search_stats["hotel_parse_stats"]=self._hotel_parse_stats.copy()
                self.last_search_stats["hotel_queries_per_run"]=hotel_batch_size(self.settings)
        if not fresh:
            self.last_search_stats.update(markets_completed=list(dict.fromkeys(completed_markets)),markets_failed=list(dict.fromkeys(failed_markets)),markets_requested=list(dict.fromkeys(market_of(q) for q in qs)))
            self.last_search_stats["climate_unverified"]=climate_unknown
            self.last_search_stats["climate_source"]=self.settings.get("climate_source","provider")
        if completed==0 and qs:
            if (hybrid and sum(failed_groups.values())) or failed_routes:
                raise UpdateFailed("All attempted routes failed")
            raise DeferredSearch("No routes could be searched")
        return sorted(combined.values(), key=lambda o: o["total_price"])

    def alert_key(self,offer):
        return self.history_scope+":"+identity(offer)

    def alert_eligible(self,offer,today):
        if not hotel_price_confirmed(offer):return False
        if self.settings["watch_mode"]=="market" or quiet_now(self.settings,dt_util.now()):
            return False
        key=identity(offer)
        drop = self.comparisons.get(key,{}).get("discount_percent")
        record=self.comparisons.get(key,{}).get("new_record",False)
        return ((self.settings.get("record_alert") and record) or matching(offer,self.settings) or potential_match(offer,self.settings) or (self.settings["price_drop_percent"] and drop is not None and drop>=self.settings["price_drop_percent"])) and offer["total_price"] < self.sent.get(self.alert_key(offer),float("inf"))

    async def _compare(self,offers,today):
        try:
            self.comparisons.update(await self.hass.async_add_executor_job(self.archive.comparisons,self.history_scope,self.settings,[o for o in offers if hotel_price_confirmed(o)],today))
        except (sqlite3.Error,OSError):
            self.history_error=True
            self.comparisons.clear()
            _LOGGER.exception("Price comparison unavailable")

    async def _async_update_data(self):
        today = dt_util.now().date()
        self.last_search_stats={}
        self.update_interval=timedelta(minutes=self.base_interval) if self.schedule_mode=="interval" else None
        if self._skip_initial_search:
            self._skip_initial_search=False
            return {"status":"waiting" if self.settings["enabled"] else "paused","offers":[],"matches":[]}
        if not self.settings["enabled"]:
            return {"status": "paused", "offers": [], "matches": []}
        if self.settings.get("travel_type")=="hotel" and not hotel_access(self.settings,self.hass.data[DOMAIN].get("_defaults",{})).get("hotel_storage_confirmed"):
            return {"status":"paused","offers":[],"matches":[]}
        if self.settings.get("climate_source")=="historical":
            return {"status":"climate_reconfigure","offers":[],"matches":[]}
        qs = queries(self.settings, today)
        if not qs:
            return {"status": "expired", "offers": [], "matches": []}
        try:
            offers = await self._search(qs, today)
            self.comparisons = {}
            await self._compare(offers,today)
            hybrid=self.last_search_stats.get("hybrid",False)
            climate_complete=not self.last_search_stats.get("climate_unverified",0)
            complete=climate_complete and self.last_search_stats["routes_completed"]==self.last_search_stats["routes_total"]
            broad_complete=climate_complete and hybrid and self.last_search_stats["broad_total"]>0 and self.last_search_stats["broad_completed"]==self.last_search_stats["broad_total"]
            # The aggregated history for hybrid searches uses only the stable broad Norway sample.
            summary_offers=self.broad_offers if hybrid else None
            candidates = [o for o in offers if self.alert_eligible(o,today)]
            if candidates:
                # Re-query only the applicable origin/country combination, once.
                candidate = candidates[0]
                source_query=self.offer_queries.get(identity(candidate))
                specific=[source_query] if source_query else []
                if specific:
                    # Do not bypass provider limits with rapid retry loops.
                    try:
                        verified = await self._search(specific[:1], today, fresh=True)
                    except (ClientError, asyncio.TimeoutError, ValueError, UpdateFailed, DeferredSearch) as exc:
                        _LOGGER.warning("Travel alert could not be rechecked: %s", type(exc).__name__)
                    else:
                        await self._compare([o for o in verified if identity(o)==identity(candidate)],today)
                        confirmed = next((o for o in verified if identity(o) == identity(candidate) and self.alert_eligible(o,today)), None)
                        if confirmed:
                            await self._alert(confirmed)
                            offers = [confirmed if identity(o)==identity(confirmed) else o for o in offers]
                            offers.sort(key=lambda o:o["total_price"])
            hotel_search=self.settings.get("travel_type")=="hotel"
            if hotel_search:
                market_observations(offers)
                summary_offers=[o for o in offers if o.get("sales_market","no")=="no" and hotel_price_confirmed(o)]
            options=alternatives([o for o in offers if hotel_price_confirmed(o)])
            for offer in offers:
                offer["comparison"] = self.comparisons.get(identity(offer),{})
                offer["budget_match"]=matching(offer,self.settings)
                offer["budget_price"]=budget_price(offer,self.settings)
                offer["potential_match"]=potential_match(offer,self.settings)
                offer["baggage_warning"]=baggage_warning(offer,self.settings)
                if identity(offer) in options:offer["alternatives"]=options[identity(offer)]
            try:
                if self.history_error:
                    await self.hass.async_add_executor_job(self.archive.initialize)
                    legacy=await self.history_store.async_load()
                    await self.hass.async_add_executor_job(self.archive.migrate,self.entry.entry_id,legacy,today)
                    await self.hass.async_add_executor_job(self.archive.set_favorites,self.entry.entry_id,self.protected_hotels())
                await self.hass.async_add_executor_job(self.archive.record,self.history_scope,self.settings,[o for o in offers if hotel_price_confirmed(o)],today,dt_util.utcnow().isoformat(),broad_complete if hybrid else (self.settings.get("date_mode")=="exact" and "no" in self.last_search_stats.get("markets_completed",[]) if hotel_search else complete),summary_offers)
                self.database_bytes = await self.hass.async_add_executor_job(self.archive.size)
                self.history_error=False
            except (sqlite3.Error,OSError):
                self.history_error=True
                _LOGGER.exception("Unable to persist price history; check disk space")
            if complete or broad_complete or (hotel_search and self.last_search_stats.get("routes_completed",0)>0):
                self.last_success = dt_util.utcnow()
            if self.schedule_mode=="interval" and self.settings.get("adaptive_polling") and self.settings["watch_mode"]!="market" and not candidates and complete:
                self.update_interval=timedelta(minutes=min(1440,self.base_interval*2))
            await self._digest([o for o in offers if hotel_price_confirmed(o)],dt_util.now())
            return {"status": "ok" if complete else "partial", "offers": offers, "snapshot":dt_util.utcnow().isoformat(), "favorite_offers": {key: next(o for o in offers if o.get("hotel_key") == key) for key in {o.get("hotel_key") for o in offers} if key}, "matches": [o for o in offers if matching(o, self.settings)], "count": len(offers)}
        except DeferredSearch:
            if self.schedule_mode=="interval" and self.settings.get("adaptive_polling"):
                self.update_interval=timedelta(minutes=min(1440,self.base_interval*2))
            if not self.last_search_stats:
                self.last_search_stats={"routes_completed":0,"routes_total":len(qs)}
            return {"status":"deferred","offers":[],"matches":[]}
        except (ClientError, asyncio.TimeoutError, ValueError) as exc:
            raise UpdateFailed(f"Travel provider lookup failed: {type(exc).__name__}") from exc

    async def _digest(self,offers,now):
        if self.settings["watch_mode"]!="alert" or quiet_now(self.settings,now) or now.hour<self.settings.get("digest_hour",18) or not offers:
            return
        day=str(now.date())
        year,week,_=now.isocalendar()
        week_key=f"{year}-{week}"
        daily=self.settings.get("daily_digest") and self.digest_day!=day
        weekly=self.settings.get("weekly_digest") and self.digest_week!=week_key
        if not daily and not weekly:return
        blocks=[]
        if daily:
            blocks.append("Beste observerte priser i denne kjøringen (bagasje kan komme i tillegg; kontroller arrangøren):\n"+"\n".join(f"{o['hotel_name']}: {o['total_price']:,} NOK" for o in offers[:3]))
        if weekly:
            ranked=[]
            for offer in offers:
                drop=offer.get("comparison",{}).get("weekly_discount_percent")
                if type(drop) in (int,float) and drop>0:
                    ranked.append((drop,offer))
            ranked.sort(key=lambda pair:pair[0],reverse=True)
            blocks.append("Ukens prisfall blant dagens treff (mot median siste 7 dager, minst 3 observerte dager):\n"+("\n".join(f"{o['hotel_name']}: {d:.1f}% · {o['total_price']:,} NOK" for d,o in ranked[:3]) if ranked else "Ingen dokumenterte prisfall med tilstrekkelig historikk."))
        message="\n\n".join(blocks)+"\nPrisene er observerte, ikke en full markedssammenligning."
        try:
            for service in notify_services(self.settings):
                await self.hass.services.async_call("notify",service,{"title":"Reiseoversikt: "+self.entry.title,"message":message},blocking=True)
            await self.hass.services.async_call("persistent_notification","create",{"title":"Reiseoversikt: "+self.entry.title,"message":message,"notification_id":f"{DOMAIN}_digest_{self.entry.entry_id}"},blocking=True)
            if daily:self.digest_day=day
            if weekly:self.digest_week=week_key
            await self.store.async_save({"sent":self.sent,"digest_day":self.digest_day,"digest_week":self.digest_week})
        except Exception:
            _LOGGER.warning("Travel digest could not be delivered")

    async def _alert(self, offer):
        price = offer["total_price"]
        title = f"Ny prisrekord: {offer['hotel_name']}" if self.settings.get("record_alert") and self.comparisons.get(identity(offer),{}).get("new_record") else f"Reisetilbud: {offer['hotel_name']}" if matching(offer,self.settings) else f"Prisfall: {offer['hotel_name']}"
        bag=offer.get("bag_info",{})
        status=bag.get("status")
        if status=="included":
            bag_text=f"Bagasje medregnet: {bag['checked_bags']} innsjekket, {bag['carryon_bags']} håndbagasje. Bagasjeandel av oppgitt pris: {bag['fee_amount']} kr. Legg til samme bagasje hos arrangøren før betaling."
        elif status=="without_checked_bag":
            bag_text="Oppgitt flypris er uten innsjekket bagasje. Eventuelt tillegg må sjekkes hos arrangøren."
        elif status=="not_included":
            bag_text="Bagasje er ikke medregnet. Sjekk pris hos arrangøren."
        elif status=="not_applicable":
            bag_text="Kun hotell; bagasje er ikke relevant."
        else:
            bag_text="Bagasje ikke bekreftet. Eventuelt tillegg må sjekkes hos arrangør."
        if baggage_warning(offer,self.settings):
            title="Mulig reisetilbud – bagasje må kontrolleres"
            bag_text+=" Ønsket bagasje og totalpris med bagasje er ikke bekreftet; budsjett kan overskrides."
        if offer.get("sales_market"):
            bag_text+=f" Salgsmarked: {offer['sales_market'].upper()}. Kontroller vilkår og bostedskrav før booking."
        if offer.get("original_currency"):
            bag_text+=f" Originalpris: {offer['original_price']} {offer['original_currency']}. NOK omregnet med ECB-kurs {offer['fx_date']}; valutapåslag og transport til avreiseflyplassen kan komme i tillegg."
        climate=offer.get("climate")
        if climate:
            bag_text+=f" Historisk klima i reiseperioden ({climate['baseline_start']}–{climate['baseline_end']}): {climate['day_c']:.1f} °C dag, {climate['night_c']:.1f} °C natt, {climate['sun_hours']:.1f} t sol/dag."
        elif type(offer.get("temp_air_day")) in (int,float):
            bag_text+=f" Forventet dagtemperatur (Restplass): {offer['temp_air_day']} °C."
        if type(offer.get("temp_water")) in (int,float):
            bag_text+=f" Forventet badetemperatur (Restplass): {offer['temp_water']} °C."
        comparison=self.comparisons.get(identity(offer),{})
        drop_text=f" {comparison['discount_percent']} % mot median av tidligere observerte dagspriser." if comparison.get("discount_percent") is not None else ""
        budget_label = f"{self.settings['budget']:,} kr per natt" if self.settings["budget_mode"] == "per_night" else f"{total_budget(self.settings):,} kr totalt"
        message = (f"{price:,} kr oppgitt pris · {offer['destination_name'] if 'destination_name' in offer else ''} · "
                   f"{offer['departure_date'][:10]} – {offer['return_date'][:10]} · "
                   f"{offer['origin_airport_code']} · {offer['supplier_name']}. "
                   f"Makspris: {budget_label}. {bag_text}{drop_text} Pris kan endres før booking.")
        try:
            await self.hass.services.async_call("persistent_notification", "create", {"title": title, "message": message + "\n\n" + offer["url"], "notification_id": f"{DOMAIN}_{self.entry.entry_id}"}, blocking=True)
            for service in notify_services(self.settings):
                data = {"url": offer["url"], "actions": [{"action": "URI", "title": "Se tilbud", "uri": offer["url"]}]}
                if offer.get("hotel_image"):
                    data["image"] = offer["hotel_image"]
                await self.hass.services.async_call("notify", service, {"title": title, "message": message, "data": data}, blocking=True)
        except Exception:
            _LOGGER.exception("Travel notification failed; will retry on a later successful search")
            return
        self.sent[self.alert_key(offer)] = price
        self.sent = dict(list(self.sent.items())[-250:])
        try:
            await self.store.async_save({"sent": self.sent,"digest_day":self.digest_day,"digest_week":self.digest_week})
        except Exception:
            _LOGGER.exception("Unable to persist travel alert history")
