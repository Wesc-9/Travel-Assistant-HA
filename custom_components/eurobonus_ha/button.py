"""Button to trigger an on-demand below-standard search in Home Assistant."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .const import DOMAIN
from .entity import EurobonusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([EurobonusSearchBelowStandard(hass.data[DOMAIN][entry.entry_id])])


class EurobonusSearchBelowStandard(EurobonusEntity, ButtonEntity):
    """Refresh the provider and report all awards below the selected chart."""

    _attr_translation_key = "search_below_standard"
    _attr_icon = "mdi:airplane-search"

    def __init__(self, coordinator):
        super().__init__(coordinator, "search_below_standard")

    async def async_press(self) -> None:
        await self.coordinator.async_search_below_standard()
