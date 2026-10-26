"""Button to trigger an on-demand below-standard search in Home Assistant."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components import persistent_notification

from .bonussok_comparison import comparison_message

from .const import DOMAIN
from .entity import EurobonusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EurobonusSearchBelowStandard(coordinator),
        EurobonusTestNotification(coordinator),
        EurobonusCheckSearch(coordinator),
        EurobonusStartExternalScanner(coordinator),
        EurobonusCheckExternalScanner(coordinator),
        EurobonusOpenBonussok(coordinator),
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


class EurobonusOpenBonussok(EurobonusEntity, ButtonEntity):
    """Show verified Bonussøk search page and route; never claim API results."""

    _attr_translation_key = "open_bonussok"
    _attr_icon = "mdi:open-in-new"

    def __init__(self, coordinator):
        super().__init__(coordinator, "open_bonussok")

    @property
    def available(self) -> bool:
        # An independent manual provider can be checked even if MCP is down.
        return True

    async def async_press(self) -> None:
        instructions = comparison_message(self.coordinator.preferences)
        persistent_notification.async_create(
            self.coordinator.hass,
            instructions,
            title="EuroBonus – sammenlign med Bonussøk.no",
            notification_id=(
                f"{DOMAIN}_bonussok_manual_{self.coordinator.entry.entry_id}"
            ),
        )
