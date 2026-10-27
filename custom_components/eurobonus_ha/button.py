"""Button to trigger an on-demand below-standard search in Home Assistant."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
 
from .const import DOMAIN
from .entity import EurobonusEntity
from .ha_app_schedule import async_manual_app_action


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EurobonusTestNotification(coordinator),
        EurobonusCheckSearch(coordinator),
        EurobonusStartApp(coordinator),
        EurobonusStopApp(coordinator),
    ])


class EurobonusSearchBelowStandard(EurobonusEntity, ButtonEntity):
    """Refresh the provider and report all awards below the selected chart."""

    _attr_translation_key = "search_below_standard"
    _attr_icon = "mdi:airplane-search"

    def __init__(self, coordinator):
        super().__init__(coordinator, "search_below_standard")

    async def async_press(self) -> None:
        await self.coordinator.async_search_below_standard()


class EurobonusTestNotification(EurobonusEntity, ButtonEntity):
    """Send one real push to the registered phone selected in the options."""

    _attr_translation_key = "test_notification"
    _attr_icon = "mdi:cellphone-message"

    def __init__(self, coordinator):
        super().__init__(coordinator, "test_notification")

    @property
    def available(self) -> bool:
        # Test pushes must work even if Seats.aero or CSV data is unavailable.
        return True

    async def async_press(self) -> None:
        await self.coordinator.async_send_test_notification()


class EurobonusCheckSearch(EurobonusEntity, ButtonEntity):
    """Manual provider check with an in-app explanation on failure."""

    _attr_translation_key = "check_search"
    _attr_icon = "mdi:cloud-search"

    def __init__(self, coordinator):
        super().__init__(coordinator, "check_search")

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        await self.coordinator.async_check_search_status()


class EurobonusStartExternalScanner(EurobonusEntity, ButtonEntity):
    """Explicitly start the independent local awardflights server."""

    _attr_translation_key = "start_external_scanner"
    _attr_icon = "mdi:airplane-plus"

    def __init__(self, coordinator):
        super().__init__(coordinator, "start_external_scanner")

    @property
    def available(self) -> bool:
        return bool(self.coordinator.preferences.get("scanner_url"))

    async def async_press(self) -> None:
        await self.coordinator.async_start_external_scanner()


class EurobonusCheckExternalScanner(EurobonusEntity, ButtonEntity):
    """Fetch status without triggering scans or consuming SAS API quota."""

    _attr_translation_key = "check_external_scanner"
    _attr_icon = "mdi:airplane-clock"

    def __init__(self, coordinator):
        super().__init__(coordinator, "check_external_scanner")

    @property
    def available(self) -> bool:
        return bool(self.coordinator.preferences.get("scanner_url"))

    async def async_press(self) -> None:
        await self.coordinator.async_external_scanner_status()


class EurobonusStartApp(EurobonusEntity, ButtonEntity):
    """Manually start the selected SAS Award Finder HAOS app."""

    _attr_translation_key = "start_sas_finder"
    _attr_icon = "mdi:play-circle-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "start_sas_finder")

    @property
    def available(self):
        return True

    async def async_press(self):
        await async_manual_app_action(
            self.coordinator.hass, self.coordinator.preferences, "app_start"
        )


class EurobonusStopApp(EurobonusEntity, ButtonEntity):
    """Stop SAS Finder while preserving previously collected seat observations."""

    _attr_translation_key = "stop_sas_finder"
    _attr_icon = "mdi:stop-circle-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "stop_sas_finder")

    @property
    def available(self):
        return True

    async def async_press(self):
        await async_manual_app_action(
            self.coordinator.hass, self.coordinator.preferences, "app_stop"
        )
        await self.coordinator.async_request_refresh()
