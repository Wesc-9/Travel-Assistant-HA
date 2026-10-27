"""Manual one-shot scan button, independent of nightly auto window."""
from __future__ import annotations
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([EuroBonusRunOnce(coordinator)])


class EuroBonusRunOnce(CoordinatorEntity, ButtonEntity):
    _attr_name = "Søk nå"
    _attr_has_entity_name = True
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_search_now"

    async def async_press(self) -> None:
        await self.coordinator.async_manual_scan()
