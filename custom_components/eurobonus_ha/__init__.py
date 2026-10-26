"""EuroBonus award availability via the public Seats.aero MCP endpoint."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
import voluptuous as vol
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN, PLATFORMS
from .coordinator import EurobonusCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Initialize one independent award search."""
    coordinator = EurobonusCoordinator(hass, entry)
    await coordinator.async_initialize()
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady(f"EuroBonus MCP unavailable: {err}") from err
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    if not hass.services.has_service(DOMAIN, "search_now"):
        async def handle_search_now(call: ServiceCall) -> None:
            await _async_search_now(hass, call)

        hass.services.async_register(
            DOMAIN, "search_now", handle_search_now,
            schema=vol.Schema({vol.Optional("entry_id"): str}),
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config after option edits."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_search_now(hass: HomeAssistant, call: ServiceCall) -> None:
    """Manual refresh (one watch or all watches) using Home Assistant's service API."""
    selected = call.data.get("entry_id")
    for entry_id, coordinator in hass.data.get(DOMAIN, {}).items():
        if selected is None or selected == entry_id:
            await coordinator.async_request_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload and clean up one search."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, "search_now")
    return unloaded
