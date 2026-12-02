"""Travel Assistant integration."""
from pathlib import Path
import voluptuous as vol
from homeassistant.components.http import StaticPathConfig
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util
from .history import PERIODS, stats
from homeassistant.helpers import entity_registry as er, config_validation as cv
from .const import DOMAIN, PLATFORMS
from .coordinator import TravelCoordinator

async def async_setup(hass, config):
    await hass.http.async_register_static_paths([
        StaticPathConfig("/travel_assistant/travel-assistant-card.js", str(Path(__file__).parent / "frontend" / "travel-assistant-card.js"), False)
    ])

    async def toggle(call):
        entity = er.async_get(hass).async_get(call.data["entity_id"])
        if not entity or entity.platform != DOMAIN or entity.domain != "sensor":
            raise HomeAssistantError("Select a Travel Assistant sensor")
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
        points=coordinator.history.get(coordinator.history_scope,call.data["key"],dt_util.now().date(),call.data["days"])
        return {"points":points,**stats(points),"days":call.data["days"],"currency":"NOK"}

    hass.services.async_register(DOMAIN,"get_price_history",history,schema=vol.Schema({
        vol.Required("entity_id"):cv.entity_id,
        vol.Optional("key",default="search"):vol.Match(r"^(search|[a-f0-9]{64})$"),
        vol.Optional("days",default=30):vol.All(vol.Coerce(int),vol.In(PERIODS)),
    }),supports_response=SupportsResponse.ONLY)
    return True

async def async_setup_entry(hass, entry):
    coordinator = TravelCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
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
