"""Travel Assistant integration."""
from pathlib import Path
import voluptuous as vol
from homeassistant.components.http import StaticPathConfig
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import SupportsResponse, callback
from homeassistant.helpers.event import async_track_time_change
from .schedule import validate_schedule
from homeassistant.util import dt as dt_util
from .history import PERIODS
from .archive import Archive
from .archive_policy import DEFAULT_POLICY, BOUNDS, validate_policy
from homeassistant.helpers.storage import Store
import asyncio
from .favorites import favorite_watch
from homeassistant.data_entry_flow import FlowResultType
import sqlite3
import csv
import io
from homeassistant.helpers import entity_registry as er, config_validation as cv
from .const import DOMAIN, PLATFORMS
from .coordinator import TravelCoordinator
from .request_pool import RequestPool
from .hotel_client import HotelClient
from .nordic import NordicRates
from .climate_client import ClimateClient
from .form_input import SHARED_WATCH_KEYS,quota_limits
from aiohttp import ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession

async def async_setup(hass, config):
    shared=hass.data.setdefault(DOMAIN,{})
    shared["_defaults_store"]=Store(hass,1,f"{DOMAIN}.defaults")
    saved_defaults=await shared["_defaults_store"].async_load()
    shared["_defaults"]={k:v for k,v in saved_defaults.items() if k in (*SHARED_WATCH_KEYS,"restplass_day_limit","restplass_hour_limit")} if isinstance(saved_defaults,dict) else {}
    try:
        day_limit,hour_limit=quota_limits(shared["_defaults"])
    except ValueError:
        day_limit,hour_limit=300,60
    shared["_pool"]=RequestPool(async_get_clientsession(hass),ClientTimeout(total=30),store=Store(hass,1,f"{DOMAIN}.restplass_quota"),day_limit=day_limit,hour_limit=hour_limit,reserve_hour=max(1,hour_limit//10),reserve_day=max(1,day_limit//10))
    await shared["_pool"].restore()
    shared["_nordic_rates"]=NordicRates(async_get_clientsession(hass),ClientTimeout(total=15))
    climate_pool=RequestPool(async_get_clientsession(hass),ClientTimeout(total=40),ttl=0,hour_limit=4,day_limit=12,store=Store(hass,1,f"{DOMAIN}.climate_quota"))
    await climate_pool.restore()
    shared["_climate"]=ClimateClient(climate_pool,Store(hass,1,f"{DOMAIN}.climate_normals"))
    shared["_hotel_client"]=HotelClient(async_get_clientsession(hass),Store(hass,1,f"{DOMAIN}.hotel_quota"))
    shared["_hotelmonitor_pool"]=RequestPool(async_get_clientsession(hass),ClientTimeout(total=20),hour_limit=10,day_limit=30,store=Store(hass,1,f"{DOMAIN}.hotelmonitor_quota"))
    await shared["_hotelmonitor_pool"].restore()
    policy_store=Store(hass,1,f"{DOMAIN}.archive_policy")
    saved=await policy_store.async_load()
    try:
        policy=validate_policy(saved if isinstance(saved,dict) else {})
    except ValueError:
        policy=DEFAULT_POLICY.copy()
    shared["_archive"]=Archive(hass.config.path("travel_assistant_prices.sqlite3"),policy)
    policy_lock=asyncio.Lock()
    await hass.http.async_register_static_paths([
        StaticPathConfig("/travel_assistant/travel-assistant-card.js", str(Path(__file__).parent / "frontend" / "travel-assistant-card.js"), False),
        StaticPathConfig("/travel_assistant/dashboard.yaml", str(Path(__file__).parent / "frontend" / "dashboard.yaml"), False)
    ])

    async def toggle(call):
        entity = er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform != DOMAIN or entity.domain != "sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.permissions.check_entity(entity.entity_id,"control"):
                raise HomeAssistantError("No control access to this entity")
        coordinator = hass.data.get(DOMAIN, {}).get(entity.config_entry_id)
        if not coordinator:
            raise HomeAssistantError("Travel search is not loaded")
        try:
            await coordinator.async_toggle_favorite(call.data["hotel_key"])
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc

    hass.services.async_register(DOMAIN, "toggle_favorite", toggle, schema=vol.Schema({
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("hotel_key"): vol.Match(r"^[a-f0-9]{64}$"),
    }))
    async def create_favorite(call):
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.is_admin:
                raise HomeAssistantError("Administrator permission required")
        entity=er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform!=DOMAIN or entity.domain!="sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        parent=hass.data.get(DOMAIN,{}).get(entity.config_entry_id)
        key=call.data["hotel_key"]
        if not parent or key not in parent.favorites:
            raise HomeAssistantError("Save this hotel as a favorite first")
        try:
            settings=favorite_watch(parent.settings,parent.favorites[key],key,call.data["budget"],call.data["budget_mode"],call.data["price_drop_percent"],dt_util.now().date(),call.data["date_choice"])
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"favorite"},data={"config":settings,"parent_id":parent.entry.entry_id})
        if result.get("type")!=FlowResultType.CREATE_ENTRY:
            raise HomeAssistantError("Favorite watch not created: "+str(result.get("reason","unknown")))
        parent.async_update_listeners()

    hass.services.async_register(DOMAIN,"create_favorite_watch",create_favorite,schema=vol.Schema({
        vol.Required("entity_id"):cv.entity_id,
        vol.Required("hotel_key"):vol.Match(r"^[a-f0-9]{64}$"),
        vol.Required("budget"):vol.All(vol.Coerce(int),vol.Range(min=1,max=10000000)),
        vol.Optional("budget_mode",default="total"):vol.In(("total","per_person","per_night")),
        vol.Optional("price_drop_percent",default=0):vol.All(vol.Coerce(int),vol.Range(min=0,max=90)),
        vol.Optional("date_choice",default="inherit"):vol.In(("inherit","flexible")),
    }))

    async def require_admin(call):
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.is_admin:
                raise HomeAssistantError("Administrator permission required")

    async def hotelmonitor(call):
        await require_admin(call)
        slug=call.data["destination"].strip().lower().replace(" ","-")
        try:
            payload=await shared["_hotelmonitor_pool"].fetch("https://hotelmonitor.co.uk/api/agent/v1/destination/"+slug,[("via","travel_assistant")])
        except Exception:
            raise HomeAssistantError("HotelMonitor reference unavailable") from None
        if not isinstance(payload,dict) or not isinstance(payload.get("months"),list) or payload.get("error"):
            raise HomeAssistantError("Unexpected HotelMonitor reference response")
        return {"source":"HotelMonitor","historical_reference":True,"currency":"GBP","destination":payload.get("destination"),"data_as_of":payload.get("data_as_of"),"page_url":payload.get("page_url"),"months":payload["months"]}

    hass.services.async_register(DOMAIN,"hotel_destination_reference",hotelmonitor,schema=vol.Schema({vol.Required("destination"):vol.Match(r"^[A-Za-z0-9 _-]{1,80}$")}),supports_response=SupportsResponse.ONLY)

    async def get_policy(call):
        await require_admin(call)
        archive=shared["_archive"]
        return {**archive.policy,"database_bytes":await hass.async_add_executor_job(archive.size)}

    async def set_policy(call):
        await require_admin(call)
        async with policy_lock:
            archive=shared["_archive"]
            values={k:v for k,v in call.data.items() if k!="confirm_shorter_retention"}
            try:
                policy=validate_policy({**archive.policy,**values})
            except ValueError as exc:
                raise HomeAssistantError(str(exc)) from exc
            if any(policy[k]<archive.policy[k] for k in ("detail_days","daily_days","favorite_daily_days","retention_days")) and not call.data["confirm_shorter_retention"]:
                raise HomeAssistantError("Shorter retention can permanently remove or aggregate history. Confirm explicitly.")
            size=await hass.async_add_executor_job(archive.size)
            if size>policy["max_mb"]*1048576:
                raise HomeAssistantError("New database limit is below current disk usage")
            await policy_store.async_save(policy)
            archive.policy=policy
            for coordinator in tuple(shared.values()):
                if isinstance(coordinator,TravelCoordinator):
                    coordinator.async_update_listeners()
            return {**policy,"database_bytes":size}

    hass.services.async_register(DOMAIN,"get_archive_settings",get_policy,supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN,"set_archive_settings",set_policy,schema=vol.Schema({
        **{vol.Optional(k):vol.All(vol.Coerce(int),vol.Range(min=lo,max=hi)) for k,(lo,hi) in BOUNDS.items()},
        vol.Optional("confirm_shorter_retention",default=False):cv.boolean,
    }),supports_response=SupportsResponse.OPTIONAL)

    def watch_for(call):
        entity=er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform!=DOMAIN or entity.domain!="sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        coordinator=shared.get(entity.config_entry_id)
        if not isinstance(coordinator,TravelCoordinator):
            raise HomeAssistantError("Travel search is not loaded")
        return coordinator

    async def test_mobile(call):
        await require_admin(call)
        coordinator=watch_for(call)
        from .search import notify_services
        targets=notify_services(coordinator.settings)
        if not targets:
            raise HomeAssistantError("No mobile devices selected for this watch")
        failed=[]
        for service in targets:
            try:
                await hass.services.async_call("notify",service,{"title":"Travel Assistant","message":"Testvarsel: "+coordinator.entry.title},blocking=True)
            except Exception:
                failed.append(service)
        if failed:
            raise HomeAssistantError("Test failed for one or more selected devices")

    async def duplicate_watch(call):
        await require_admin(call)
        coordinator=watch_for(call)
        settings={**coordinator.settings,"name":coordinator.entry.title+" – kopi","enabled":False}
        result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"duplicate"},data={"config":settings})
        if result.get("type")!=FlowResultType.CREATE_ENTRY:
            raise HomeAssistantError("Could not create independent watch")

    action_schema=vol.Schema({vol.Required("entity_id"):cv.entity_id})
    hass.services.async_register(DOMAIN,"test_mobile",test_mobile,schema=action_schema)
    hass.services.async_register(DOMAIN,"duplicate_watch",duplicate_watch,schema=action_schema)

    async def update_watch(call):
        await require_admin(call)
        entity=er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform!=DOMAIN or entity.domain!="sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        coordinator=shared.get(entity.config_entry_id)
        if not isinstance(coordinator,TravelCoordinator):
            raise HomeAssistantError("Travel search is not loaded")
        changes={k:v for k,v in call.data.items() if k!="entity_id"}
        if changes:
            try:
                validate_schedule({**coordinator.settings,**changes})
                if "interval" in changes:
                    lo,hi=(1440,10080) if coordinator.settings.get("travel_type")=="hotel" else (60,1440)
                    if not lo<=changes["interval"]<=hi:
                        raise ValueError("invalid_interval")
            except ValueError as exc:
                raise HomeAssistantError("Invalid search schedule; use HH:MM, at least 60 minutes apart (hotel/market: one daily search).") from exc
            entry=coordinator.entry
            hass.config_entries.async_update_entry(entry,options={**entry.options,**changes})

    hass.services.async_register(DOMAIN,"update_watch",update_watch,schema=vol.Schema({
        vol.Required("entity_id"):cv.entity_id,
        vol.Optional("enabled"):cv.boolean,
        vol.Optional("schedule_mode"):vol.In(("interval","fixed","manual")),
        vol.Optional("search_times"):cv.string,
        vol.Optional("interval"):vol.All(vol.Coerce(int),vol.Range(min=60,max=10080)),
        vol.Optional("budget"):vol.All(vol.Coerce(int),vol.Range(min=1,max=10000000)),
        vol.Optional("price_drop_percent"):vol.All(vol.Coerce(int),vol.Range(min=0,max=90)),
    }))

    async def results(call):
        entity=er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform!=DOMAIN or entity.domain!="sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.permissions.check_entity(entity.entity_id,"read"):
                raise HomeAssistantError("No access to this entity")
        coordinator=shared.get(entity.config_entry_id)
        if not isinstance(coordinator,TravelCoordinator):
            raise HomeAssistantError("Travel search is not loaded")
        data=coordinator.data or {}
        status=data.get("status")
        snapshot=data.get("snapshot")
        if not coordinator.last_update_success or status not in ("ok","partial"):
            return {"offers":[],"total":0,"hotels":0,"status":"unavailable","snapshot":None}
        if call.data.get("snapshot") and snapshot!=call.data["snapshot"]:
            raise HomeAssistantError("Results updated; reload the list")
        offers=data.get("offers",[])
        if call.data["within_budget"]:offers=[o for o in offers if o.get("budget_match") is True]
        hotels={}
        for offer in offers:
            key=offer.get("hotel_key")
            if not key:continue
            if key not in hotels:hotels[key]={**offer,"hotel_offer_count":0}
            hotels[key]["hotel_offer_count"]+=1
        rows=list(hotels.values()) if call.data["group_hotels"] else offers
        offset=call.data["offset"]
        return {"offers":rows[offset:offset+50],"total":len(rows),"hotels":len(hotels),"status":status,"snapshot":snapshot}

    hass.services.async_register(DOMAIN,"get_results",results,schema=vol.Schema({
        vol.Required("entity_id"):cv.entity_id,
        vol.Optional("offset",default=0):vol.All(vol.Coerce(int),vol.Range(min=0,max=100000)),
        vol.Optional("within_budget",default=False):cv.boolean,
        vol.Optional("group_hotels",default=False):cv.boolean,
        vol.Optional("snapshot"):cv.string,
    }),supports_response=SupportsResponse.ONLY)

    async def history(call):
        entity = er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform != DOMAIN or entity.domain != "sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.permissions.check_entity(entity.entity_id,"read"):
                raise HomeAssistantError("No access to this entity")
        coordinator=hass.data.get(DOMAIN,{}).get(entity.config_entry_id)
        if not coordinator:
            raise HomeAssistantError("Travel search is not loaded")
        try:
            scope,key=coordinator.history_scope,call.data["key"]
            if call.data["favorite"]:
                favorite=coordinator.favorites.get(key,{})
                key=favorite.get("history_key")
                scope=favorite.get("saved_history_scope",scope)
                if not key:
                    raise HomeAssistantError("No saved itinerary history. Re-save this hotel from a current result.")
            result=await hass.async_add_executor_job(coordinator.archive.read,scope,key,dt_util.now().date(),call.data["days"])
        except (sqlite3.Error,OSError) as exc:
            raise HomeAssistantError("Price archive unavailable") from exc
        if call.data.get("csv"):
            buffer=io.StringIO()
            writer=csv.writer(buffer)
            writer.writerow(["date","lowest_observed_nok","resolution"])
            for day,price in result["weekly_points"]:
                writer.writerow([day,price,"weekly"])
            for day,price in result["points"]:
                writer.writerow([day,price,"daily"])
            result["csv"]=buffer.getvalue()
        return result

    hass.services.async_register(DOMAIN,"get_price_history",history,schema=vol.Schema({
        vol.Required("entity_id"):cv.entity_id,
        vol.Optional("key",default="search"):vol.Match(r"^(search|[a-f0-9]{64})$"),
        vol.Optional("days",default=30):vol.All(vol.Coerce(int),vol.In(PERIODS)),
        vol.Optional("csv",default=False):cv.boolean,
        vol.Optional("favorite",default=False):cv.boolean,
    }),supports_response=SupportsResponse.ONLY)
    return True

async def async_setup_entry(hass, entry):
    coordinator = TravelCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    if coordinator.schedule_mode=="fixed" and coordinator.settings["enabled"]:
        async def run_scheduled(now):
            # HA local time; API quotas and provider backoff still apply.
            await coordinator.async_request_refresh()
        for stamp in coordinator.search_times:
            hour,minute=map(int,stamp.split(":"))
            entry.async_on_unload(async_track_time_change(hass,run_scheduled,hour=hour,minute=minute,second=0))
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False

async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
    await Store(hass, 1, f"{DOMAIN}.favorites.{entry.entry_id}").async_remove()
    await Store(hass, 1, f"{DOMAIN}.history.{entry.entry_id}").async_remove()
    await Store(hass, 1, f"{DOMAIN}.hybrid.{entry.entry_id}").async_remove()
    archive=hass.data.get(DOMAIN,{}).get("_archive") or Archive(hass.config.path("travel_assistant_prices.sqlite3"))
    try:
        await hass.async_add_executor_job(archive.initialize)
        await hass.async_add_executor_job(archive.set_favorites,entry.entry_id,[])
    except (sqlite3.Error,OSError):
        pass
    # Shared observed prices remain for other searches and retention policy.
