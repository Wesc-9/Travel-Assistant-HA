"""EuroBonus availability from the local SAS Award Finder HA OS app only."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
import voluptuous as vol
import logging

_LOGGER = logging.getLogger(__name__)

from .const import DOMAIN, PLATFORMS
from .coordinator import EurobonusCoordinator
from .finder_settings import async_sync_finder_settings
from .ha_app_schedule import install_schedule, remove_schedule


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Initialize one independent award search."""
    coordinator = EurobonusCoordinator(hass, entry)
    await coordinator.async_initialize()
    # Initialize data and report provider errors without blocking the mobile
    # test button. Search sensors will correctly be unavailable until a
    # successful refresh, while the button can always test HA mobile push.
    await coordinator.async_refresh()
    if not coordinator.last_update_success:
        _LOGGER.warning(
            "EuroBonus provider did not return availability; the integration "
            "will retry scheduled searches. Mobile test button remains usable."
        )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    # Synchronize HACS settings for ALL configured searches into /share.
    await async_sync_finder_settings(hass)
    if not hass.services.has_service(DOMAIN, "search_now"):
        async def handle_search_now(call: ServiceCall) -> None:
            await _async_search_now(hass, call)

        hass.services.async_register(
            DOMAIN, "search_now", handle_search_now,
            schema=vol.Schema({vol.Optional("entry_id"): str}),
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    install_schedule(hass)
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
        remove_schedule(hass)
        if hass.data[DOMAIN]:
            await async_sync_finder_settings(hass)
            install_schedule(hass)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, "search_now")
    return unloaded
