"""Boolean for at least one award matching user's criteria."""
from homeassistant.components.binary_sensor import BinarySensorEntity

from .const import DOMAIN
from .entity import EurobonusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([EurobonusAvailability(hass.data[DOMAIN][entry.entry_id])])


class EurobonusAvailability(EurobonusEntity, BinarySensorEntity):
    _attr_translation_key = "availability"
    _attr_icon = "mdi:airplane-check"

    def __init__(self, coordinator):
        super().__init__(coordinator, "availability")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data["matches"])
