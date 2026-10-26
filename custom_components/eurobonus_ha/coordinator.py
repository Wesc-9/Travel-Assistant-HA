"""Home Assistant coordinator for EuroBonus searches and fee/points estimates.

Remote award data is neither real-time nor confirmed bookable.
"""
from __future__ import annotations

from datetime import date,timedelta,datetime,timezone
import hashlib
import json
import logging

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator,UpdateFailed

from .airports import booking_url, fare_reference
from .mobile_notifications import (
    async_push_findings, async_send_test, safe_booking_link, NO_MOBILE,
)
from homeassistant.exceptions import HomeAssistantError
from .const import (
    CONF_ORIGINS,CONF_DESTINATIONS,CONF_START_DATE,CONF_END_DATE,
    CONF_LOOKAHEAD,CONF_CABIN,CONF_PASSENGERS,CONF_INTERVAL,
    CONF_TRIP_TYPE,CONF_MAX_STOPS,CONF_MAX_LAYOVER,CONF_DEPARTURE_WINDOW,
    CONF_MIN_NIGHTS,CONF_MAX_NIGHTS,CONF_DEAL_THRESHOLD,
    CONF_MAX_POINTS,CONF_MIN_POINTS,CONF_ONLY_DEALS,CONF_ONLY_BELOW_STANDARD,
    CONF_NOTIFY,CONF_NOTIFY_ONLY_DEALS,CONF_NOTIFY_PRICE_DROPS,CONF_MOBILE_TARGET,
    CONF_MIN_SAVING_PERCENT,CONF_MAX_CASH_NOK,CONF_VOUCHER,
    CONF_TAXES_NOK,CONF_EXTRA_CASH_NOK,CONF_DATA_SOURCE,CONF_FARE_PROGRAM,
    CONF_SCANNER_URL,
    DOMAIN,DEFAULTS,EVENT_NEW_AWARDS,EVENT_DEALS,EVENT_BELOW_STANDARD,
    EVENT_PRICE_DROP,
)
from .costs import price_breakdown
from .awardflights_csv import read_export, parse_export, CSVImportError
from .sas_finder_sqlite import read_sas_finder, SASFinderSourceError
from pathlib import Path
from .history import update_history
from .provider_diagnostics import diagnostic_for, safe_error
from .external_scanner import scan_jobs, scanner_call, ScannerBridgeError
from .itineraries import pair_round_trips
from .itinerary_details import (
    enrich_itinerary_details, passes_comfort_filters, merge_provider_matches,
)
from .mcp import MCPError,SeatsMCPClient,normalize_results
from .standards import all_published_standards

_LOGGER=logging.getLogger(__name__)


class EurobonusCoordinator(DataUpdateCoordinator):
    """An independent search, with bounded persisted price history."""

    def __init__(self,hass:HomeAssistant,entry:ConfigEntry)->None:
        self.entry=entry
        self.preferences={**DEFAULTS,**entry.data,**entry.options}
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}")
        self._history:dict|None=None
        self._external_scanner_status:dict = {"connected": False, "scanning": False}
        self._scanner_plan_state:dict = {}
        self.standards=all_published_standards(self.preferences)
        super().__init__(
            hass,_LOGGER,name=f"EuroBonus {entry.title}",
            update_interval=timedelta(hours=max(6,int(self.preferences[CONF_INTERVAL]))),
        )

    async def async_initialize(self)->None:
        saved=await self.store.async_load()
        if isinstance(saved,dict) and isinstance(saved.get("scanner_plan"),dict):
            self._scanner_plan_state=saved["scanner_plan"]
        if isinstance(saved,dict) and isinstance(saved.get("history"),dict):
            self._history=saved["history"]
        elif isinstance(saved,dict) and isinstance(saved.get("prices"),dict):
            self._history={
                k:{"first_seen":"","last_seen":"","first_points":v,
                   "last_points":v,"lowest_points":v,"samples":[]}
                for k,v in saved["prices"].items()
            }
        else:
            self._history=None

    @staticmethod
    def _fingerprint(f:dict)->str:
        fields=("origin","destination","date","return_date","cabin",
                "flight_number","return_flight_number","departure_time",
                "return_departure_time")
        identity=[f.get(x) for x in fields]
        if not f.get("flight_number"):
            # Original awardflights CSV often omits a top-level flight number.
            # Two different connecting itineraries can depart at the same
            # time. Include the actual segments instead of collapsing them.
            identity.append(f.get("itinerary_segments") or f.get("segments"))
            identity.append(f.get("return_segments"))
        return hashlib.sha256(
            json.dumps(identity,sort_keys=False,default=str).encode()
        ).hexdigest()

    async def _fetch(self,client,origins:list[str],destinations:list[str],
                     start:date,end:date)->list[dict]:
        if start>end:
            return []
        p=self.preferences
        raw=await client.search(origins=origins,destinations=destinations,
            start=start,end=end,cabin=p[CONF_CABIN],
            passengers=int(p[CONF_PASSENGERS]),
            max_stops=int(p[CONF_MAX_STOPS]))
        return normalize_results(raw,cabin=p[CONF_CABIN],
            passengers=int(p[CONF_PASSENGERS]),max_points=0,
            deal_threshold_points=0,origins=set(origins),
            destinations=set(destinations),start=start,end=end,
            max_stops=int(p[CONF_MAX_STOPS]))

    def _enrich(self,flight:dict)->dict:
        p=self.preferences
        row=dict(flight)
        price=row.get("points")
        reference=fare_reference(
            p,row["origin"],row["destination"],row["cabin"])
        standard=reference.get("points")
        if row.get("return_date"):
            if p["standard_mode"]=="custom":
                # Custom reference is understood to mean total trip price.
                standard=p["reference_points"]
            elif p["fare_program"]=="partner":
                # These results are two INDEPENDENT one-way observations.
                # Compare like-for-like with 2 × partner one-way chart (60% each),
                # NOT the standard 100% return chart, which requires actual
                # return booking and is not quoted by this data provider.
                standard=2*standard if standard is not None else None
                row["published_partner_return_reference_points"]=reference.get("return_points")
                row["trip_quote_basis"]="sum_of_two_one_way_results"
                row["booking_fee_assumption"]="single_combined_booking_unconfirmed"
            else:
                other=fare_reference(
                    p,row["destination"],row["origin"],row["cabin"])
                standard=(standard+other["points"]
                          if standard is not None and other.get("points") is not None else None)
        is_below=(standard is not None and price is not None and price<standard)
        threshold=int(p[CONF_DEAL_THRESHOLD])
        is_deal=price is not None and threshold>0 and price<=threshold
        booking_link, booking_is_prefilled = safe_booking_link(row, p)
        row.update({
            "standard_points":standard,
            "standard_label":reference.get("label"),
            "standard_basis":"Round-trip" if row.get("return_date") else reference.get("basis"),
            "standard_source_url":reference.get("source_url"),
            "is_below_standard":is_below,
            "points_below_standard":(standard-price) if is_below else None,
            "percent_below_standard":round((standard-price)*100/standard,1) if is_below else None,
            "is_deal":is_deal,
            "points_saved":max(0,standard-price) if standard and price is not None else None,
            "saving_percent":round(max(0,standard-price)*100/standard,1)
                             if standard and price is not None else None,
            "booking_url":booking_link,
            "data_source":row.get("source", p[CONF_DATA_SOURCE]),
            "fare_type":(
                "Seter observert; poengsum er kun estimert fra SAS-pristabell"
                if row.get("points_is_estimate")
                else "SAS EuroBonus bonusreise (observert, ikke verifisert)"
            ),
            "cash_plus_points_quote":False,
            "booking_url_is_prefilled":booking_is_prefilled,
            "joint_roundtrip_booking_unverified":bool(row.get("return_date")),
        })
        row.update(price_breakdown(
            points_per_person=price,passengers=int(p[CONF_PASSENGERS]),
            voucher=bool(p[CONF_VOUCHER]),
            program=p["fare_program"],origin=row["origin"],
            destination=row["destination"],cabin=row["cabin"],
            taxes_nok_per_person=int(p[CONF_TAXES_NOK]),
            extra_cash_nok=int(p[CONF_EXTRA_CASH_NOK]),
        ))
        return row

    def _filter(self,flights:list[dict])->list[dict]:
        p=self.preferences
        out=[]
        for row in flights:
            pts=row.get("points")
            if p[CONF_MIN_POINTS] and (pts is None or pts<int(p[CONF_MIN_POINTS])):
                continue
            if p[CONF_MAX_POINTS] and (pts is None or pts>int(p[CONF_MAX_POINTS])):
                continue
            if p[CONF_ONLY_DEALS] and not row["is_deal"]:
                continue
            if p[CONF_ONLY_BELOW_STANDARD] and not row["is_below_standard"]:
                continue
            saving=row.get("percent_below_standard")
            if p[CONF_MIN_SAVING_PERCENT] and (saving is None or saving<int(p[CONF_MIN_SAVING_PERCENT])):
                continue
            estimated=row.get("estimated_total_cash_nok")
            if p[CONF_MAX_CASH_NOK] and (estimated is None or estimated>int(p[CONF_MAX_CASH_NOK])):
                continue
            if not passes_comfort_filters(
                row, max_layover_minutes=int(p[CONF_MAX_LAYOVER]),
                departure_window=p[CONF_DEPARTURE_WINDOW],
            ):
                continue
            out.append(row)
        return out

    async def _async_update_data(self)->dict:
        p=self.preferences
        today=dt_util.now().date()
        start=date.fromisoformat(p[CONF_START_DATE]) if p[CONF_START_DATE] else today
        end=(date.fromisoformat(p[CONF_END_DATE]) if p[CONF_END_DATE]
             else today+timedelta(days=int(p[CONF_LOOKAHEAD])-1))
        if end<today:
            return {"matches":[],"below_standard":[],"history":[],"source":"date_range_expired",
                    "last_checked":dt_util.utcnow()}
        start=max(start,today)
        end=min(end,today+timedelta(days=59))
        origins=p[CONF_ORIGINS].split(",")
        destinations=p[CONF_DESTINATIONS].split(",")
        source_errors = {}
        source_status = {}
        all_flights = []
        selected = p[CONF_DATA_SOURCE]
        # Every source produces independently observed itineraries. Never
        # construct an alleged through-ticket from unmatched hub segments.
        configured_sources = {
            "both": ("seats_mcp", "awardflights_csv"),
            "seats_and_finder": ("seats_mcp", "sas_finder_sqlite"),
            "all_three": ("seats_mcp", "awardflights_csv", "sas_finder_sqlite"),
        }.get(selected, (selected,))
        for provider in configured_sources:
            try:
                if provider == "awardflights_csv":
                    csv_path = Path(self.hass.config.path("eurobonus", "results.csv"))
                    raw_rows = await self.hass.async_add_executor_job(read_export, csv_path)
                    def csv_leg(orig, dest, first, last):
                        return parse_export(
                            raw_rows, origins=set(orig), destinations=set(dest),
                            start=first, end=last, cabin=p[CONF_CABIN],
                            passengers=int(p[CONF_PASSENGERS]),
                            program=p[CONF_FARE_PROGRAM],
                            max_stops=int(p[CONF_MAX_STOPS]),
                        )
                    outbound = csv_leg(origins, destinations, start, end)
                    inbound = (
                        csv_leg(destinations, origins, start + timedelta(days=1), end)
                        if p[CONF_TRIP_TYPE] == "round_trip" else []
                    )
                    # The export is read on every scheduled scan. A local scanner
                    # can replace it atomically; no SAS credentials in HA.
                    source_status[provider] = "ok"
                elif provider == "sas_finder_sqlite":
                    # Independent, separately installed SAS Award Finder
                    # writes its own SQLite/WAL database. We read it in an
                    # executor, without running the scanner or SAS HTTP calls.
                    # Home Assistant OS app writes to the shared /share
                    # directory. Keep the previous config-relative path for
                    # installations with an independent external scanner.
                    haos_path = Path(
                        "/share/eurobonus/sas_finder/award_finder.db"
                    )
                    legacy_path = Path(
                        self.hass.config.path("eurobonus", "sas_award_finder.db")
                    )
                    finder_path = (
                        haos_path if haos_path.is_file() else legacy_path
                    )
                    def finder_leg(orig, dest, first, last):
                        return read_sas_finder(
                            finder_path, origins=set(orig),
                            destinations=set(dest), start=first, end=last,
                            cabin=p[CONF_CABIN],
                            passengers=int(p[CONF_PASSENGERS]),
                        )
                    outbound = await self.hass.async_add_executor_job(
                        finder_leg, origins, destinations, start, end
                    )
                    inbound = (
                        await self.hass.async_add_executor_job(
                            finder_leg, destinations, origins,
                            start + timedelta(days=1), end
                        ) if p[CONF_TRIP_TYPE] == "round_trip" else []
                    )
                    # SAS Finder records seat counts but NO points quotes.
                    # Display the official fare as an *estimate*, and never
                    # produce mobile price-drop alerts from this estimate.
                    for flight in outbound + inbound:
                        ref = fare_reference(
                            p, flight["origin"], flight["destination"],
                            flight["cabin"]
                        )
                        flight["points"] = ref.get("points")
                        flight["points_is_estimate"] = True
                        flight["price_source"] = "SAS published fare chart (not quote)"
                    source_status[provider] = "ok"
                else:
                    client = SeatsMCPClient(async_get_clientsession(self.hass))
                    outbound = await self._fetch(client, origins, destinations, start, end)
                    inbound = (
                        await self._fetch(
                            client, destinations, origins,
                            start + timedelta(days=1), end,
                        ) if p[CONF_TRIP_TYPE] == "round_trip" else []
                    )
                    source_status[provider] = "ok"
                outbound = [enrich_itinerary_details(f) for f in outbound]
                inbound = [enrich_itinerary_details(f) for f in inbound]
                if p[CONF_TRIP_TYPE] == "round_trip":
                    travel = pair_round_trips(outbound, inbound, 1, 59)
                else:
                    travel = [{**f, "trip_type": "one_way", "return_date": None}
                              for f in outbound]
                all_flights.extend(travel)
            except (MCPError, CSVImportError, SASFinderSourceError,
                    ValueError, TimeoutError, OSError) as err:
                source_errors[provider] = str(err)[:360]
                source_status[provider] = "error"
                _LOGGER.warning("EuroBonus provider %s failed: %s", provider, err)
        if not any(status == "ok" for status in source_status.values()):
            raise UpdateFailed(
                "No award provider succeeded: " + "; ".join(
                    f"{k}: {v}" for k, v in source_errors.items()
                )
            )
        all_flights = merge_provider_matches(all_flights)
        all_flights = [self._enrich(f) for f in all_flights]

        matches=self._filter(all_flights)
        below=[f for f in all_flights if f["is_below_standard"]]
        first_success=self._history is None
        # Opposite prices for the same flight from different sources are
        # disputed observations, not genuine drops; do not push alerts.
        # Undated/unverifiable CSV rows may be shown for investigation, but
        # must not enter the alert baseline or trigger new/promotion pushes.
        undisputed = [
            f for f in all_flights
            if not f.get("price_conflict") and f.get("notification_eligible",True)
        ]
        updated,_,drops=update_history(self._history or {},undisputed,
                                        self._fingerprint)
        pending_pushes = []
        if not first_success and p[CONF_NOTIFY]:
            fresh=[f for f in matches if not f.get("price_conflict")
                   and f.get("notification_eligible",True)
                   and self._fingerprint(f) not in self._history]
            if p[CONF_NOTIFY_ONLY_DEALS]:
                fresh=[f for f in fresh if f["is_deal"] or f["is_below_standard"]]
            if fresh:
                self._announce(fresh,EVENT_NEW_AWARDS,"Nye bonusreiser")
                pending_pushes.append((fresh, False))
            if p[CONF_NOTIFY_PRICE_DROPS]:
                reduced=[f for f in drops if self._fingerprint(f) in {
                    self._fingerprint(m) for m in matches}]
                if reduced:
                    self._announce(reduced,EVENT_PRICE_DROP,"Lavere poengpris")
                    pending_pushes.append((reduced, True))
        self._history=updated
        # Commit history first: repeated refreshes do not resend existing results.
        await self.store.async_save({
            "history":updated, "scanner_plan":self._scanner_plan_state
        })
        for new_flights, is_drop in pending_pushes:
            try:
                await async_push_findings(
                    self.hass, p.get(CONF_MOBILE_TARGET, NO_MOBILE),
                    new_flights, p, price_drop=is_drop,
                )
            except Exception:
                # A temporarily unavailable mobile must not corrupt the
                # search coordinator or trigger repeated push storms.
                _LOGGER.exception("Failed to deliver EuroBonus mobile notification")
        history_rows=[
            {"flight_id":key,"first_points":value.get("first_points"),
             "lowest_points":value.get("lowest_points"),
             "last_points":value.get("last_points"),
             "samples":value.get("samples",[])}
            for key,value in list(updated.items())[-15:]
        ]
        return {"matches":matches,"below_standard":below,
                "history":history_rows,"last_checked":dt_util.utcnow(),
                "source":(
                    "Seats.aero + awardflights CSV (unverified)"
                    if selected == "both" else
                    "awardflights CSV export (user-supplied)"
                    if selected == "awardflights_csv" else
                    "Seats.aero (cached, unverified booking)"
                ),
                "source_status": source_status,
                "source_errors": source_errors,
                "partial_results": bool(source_errors),
            }

    def _announce(self,flights:list[dict],event:str,title:str)->None:
        self.hass.bus.async_fire(event,{
            "entry_id":self.entry.entry_id,"watch":self.entry.title,
            "count":len(flights),"flights":flights[:10],
        })
        if any(f.get("is_deal") or f.get("is_below_standard") for f in flights):
            self.hass.bus.async_fire(EVENT_DEALS,{
                "entry_id":self.entry.entry_id,"watch":self.entry.title,
                "count":len(flights),"flights":flights[:10],
            })
        lines=[
            f"{f['origin']}–{f['destination']} {f['date']}: "
            f"{f['points'] if f['points'] is not None else 'ukjent'} poeng"
            for f in flights[:5]]
        persistent_notification.async_create(self.hass,
            f"{len(flights)} treff for {self.entry.title}\n"+
            "\n".join(lines)+"\nKontroller pris og tilgjengelighet hos SAS.",
            title=f"EuroBonus: {title}",
            notification_id=f"{DOMAIN}_{event}_{self.entry.entry_id}")

    async def _save_scanner_progress(self) -> None:
        await self.store.async_save({
            "history": self._history,
            "scanner_plan": self._scanner_plan_state,
        })

    def _scanner_plan_key(self) -> str:
        """Only flight-selection settings determine the active scan queue."""
        p=self.preferences
        fields=(
            CONF_ORIGINS,CONF_DESTINATIONS,CONF_TRIP_TYPE,
            CONF_START_DATE,CONF_END_DATE,CONF_LOOKAHEAD,
        )
        return hashlib.sha256(
            json.dumps([p.get(f) for f in fields], separators=(",",":")).encode()
        ).hexdigest()

    def _scanner_queue_status(self) -> dict:
        state=self._scanner_plan_state
        jobs=state.get("jobs",[])
        next_index=state.get("next",0)
        return {
            "completed_jobs":max(0,next_index-(1 if state.get("awaiting") else 0)),
            "submitted_jobs":next_index,
            "total_jobs":len(jobs),
            "remaining_jobs":max(0,len(jobs)-next_index),
            "last_submitted":state.get("last_started"),
            "last_route":state.get("last_route"),
            "awaiting_export":bool(state.get("awaiting")),
            "manual_next_step_required":True,
        }

    async def async_external_scanner_status(self) -> dict:
        """Read upstream progress; this never triggers a SAS request."""
        address=self.preferences.get(CONF_SCANNER_URL,"")
        try:
            info=await scanner_call(
                async_get_clientsession(self.hass), address, method="GET"
            )
        except ScannerBridgeError as err:
            self._external_scanner_status={
                "connected":False,"scanning":False,
                "message":str(err),**self._scanner_queue_status(),
            }
            self.async_update_listeners()
            raise HomeAssistantError(str(err)) from err
        scanning=bool(info.get("scanning",False))
        message=("Kjører" if scanning else
                 "Ferdig – kopier eksport og start neste jobb manuelt"
                 if self._scanner_plan_state.get("awaiting") else "Klar")
        self._external_scanner_status={
            "connected":True,"scanning":scanning,
            "completed":info.get("completed"),
            "total":info.get("total"),
            "results_count":info.get("results_count"),
            "errors_count":info.get("errors_count"),
            "skipped_count":info.get("skipped_count"),
            "message":message,
            **self._scanner_queue_status(),
        }
        self.async_update_listeners()
        return info

    async def async_start_external_scanner(self) -> None:
        """Submit ONLY one planned route/date job after explicit user action.

        The queue and progress persist across Home Assistant restarts. There
        is intentionally NO background auto-start: additional jobs can send
        SAS requests and must be initiated by the user.
        """
        address=self.preferences.get(CONF_SCANNER_URL,"")
        if not address:
            raise HomeAssistantError(
                "Velg lokal skanneradresse under Konfigurer først."
            )
        today=dt_util.now().date()
        key=self._scanner_plan_key()
        state=self._scanner_plan_state
        try:
            if (not state or state.get("key")!=key or
                    (state.get("jobs") and
                     state["jobs"][-1]["end_date"]<today.isoformat())):
                state={
                    "key":key, "jobs":scan_jobs(self.preferences,today),
                    "next":0, "awaiting":False,
                }
                self._scanner_plan_state=state
            # Check scanner BEFORE starting any new job.
            info=await scanner_call(
                async_get_clientsession(self.hass),address,method="GET"
            )
            if info.get("scanning"):
                raise ScannerBridgeError(
                    "Skanneren kjører allerede. Vent til forrige jobb er ferdig."
                )
            if state.get("awaiting"):
                if int(info.get("results_count") or 0)>0:
                    # Each job may overwrite/cycle the upstream export.
                    # Require that the user has synchronized the previous job
                    # before allowing another job to replace it.
                    file=Path(self.hass.config.path("eurobonus","results.csv"))
                    started=float(state.get("last_started_epoch") or 0)
                    if (not file.is_file() or
                            file.stat().st_mtime < started - 120):
                        raise ScannerBridgeError(
                            "Forrige søk fant reiser. Synkroniser ny results.csv "
                            "til Home Assistant før du starter neste jobb, "
                            "ellers kan resultatene overskrives."
                        )
                state["awaiting"]=False
            if state.get("next",0)>=len(state.get("jobs",[])):
                await self._save_scanner_progress()
                raise ScannerBridgeError(
                    "Alle planlagte skannejobber er sendt. Endre rute/dato for "
                    "å opprette ny søkekø; automatiske gjentakelser er av."
                )
            payload=state["jobs"][state["next"]]
            # Retain queue index until upstream explicitly accepts the job.
            result=await scanner_call(
                async_get_clientsession(self.hass),address,
                method="POST",payload=payload,
            )
            if result.get("status")!="started":
                raise ScannerBridgeError(
                    "Skanneren bekreftet ikke at jobben ble startet."
                )
        except (ScannerBridgeError,ValueError,OSError) as err:
            raise HomeAssistantError(str(err)) from err
        state["next"]+=1
        state["awaiting"]=True
        state["last_started"]=dt_util.utcnow().isoformat()
        state["last_started_epoch"]=datetime.now(timezone.utc).timestamp()
        state["last_route"]=(
            f"{payload['origins'][0]} → {payload['destinations'][0]} "
            f"{payload['start_date']} – {payload['end_date']}"
        )
        await self._save_scanner_progress()
        self._external_scanner_status={
            "connected":True,"scanning":True,
            "message":"Søk startet (manuell kø)",
            **self._scanner_queue_status(),
        }
        self.async_update_listeners()
        persistent_notification.async_create(
            self.hass,
            f"Jobb **{state['next']} av {len(state['jobs'])}** er startet: "
            f"{state['last_route']}. "
            "Dette er én gyldig rute og høyst sju reisedager. "
            "Etter fullføring: synkroniser originalprogrammets results.csv "
            "til Home Assistant og trykk Start awardflights-søk igjen "
            "for neste jobb. Ingen ytterligere SAS-søk startes automatisk.",
            title="EuroBonus – awardflights-søk startet",
            notification_id=f"{DOMAIN}_scanner_{self.entry.entry_id}",
        )

    async def async_send_test_notification(self) -> None:
        """Button handler; sends a push without searching or changing history."""
        try:
            await async_send_test(
                self.hass,
                self.preferences.get(CONF_MOBILE_TARGET, NO_MOBILE),
                self.preferences,
            )
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_check_search_status(self) -> None:
        """Refresh now and report provider status through Home Assistant UI.

        Never claim zero award seats when the search provider failed.
        """
        await self.async_request_refresh()
        if not self.last_update_success:
            problem = diagnostic_for(
                self.last_exception,
                self.preferences.get(CONF_DATA_SOURCE, "seats_mcp"),
            )
            message = (
                f"**Datakilde:** {self.preferences.get(CONF_DATA_SOURCE)}\\n"
                f"**Status:** {problem['reason']}\\n"
                f"**Anbefalt handling:** {problem['action']}\\n"
                f"**Teknisk feilmelding:** {safe_error(self.last_exception) or 'ukjent'}\\n\\n"
                "Ingen ledighet er bekreftet. Dette er IKKE et søk med null treff."
            )
        else:
            matches = len((self.data or {}).get("matches", []))
            message = (
                f"Søk hos {self.preferences.get(CONF_DATA_SOURCE)} fullført.\\n"
                f"**Treff etter filtrering:** {matches}\\n"
                "Resultatene er mellomlagrede og må bekreftes hos SAS."
            )
        persistent_notification.async_create(
            self.hass, message,
            title="EuroBonus – søkestatus",
            notification_id=f"{DOMAIN}_diagnostic_{self.entry.entry_id}",
        )

    async def async_search_below_standard(self)->None:
        await self.async_request_refresh()
        if not self.last_update_success:
            raise UpdateFailed("Ingen vellykket oppdatering fra datakilden")
        flights=self.data.get("below_standard",[])
        self.hass.bus.async_fire(EVENT_BELOW_STANDARD,{
            "entry_id":self.entry.entry_id,"watch":self.entry.title,
            "count":len(flights),"flights":flights[:15],
        })
        lines=[
            f"{x['date']} {x['origin']}–{x['destination']}: "
            f"{x['points']:,} poeng (standard {x['standard_points']:,})"
            for x in flights[:8]]
        persistent_notification.async_create(self.hass,
            f"{len(flights)} treff under standard.\n"+
            ("\n".join(lines) if lines else
            "Ingen indekserte treff under standard. Dette utelukker ikke øvrige tilbud.")+
            "\nBekreft pris hos SAS.",
            title="EuroBonus – under standard",
            notification_id=f"{DOMAIN}_below_{self.entry.entry_id}")
