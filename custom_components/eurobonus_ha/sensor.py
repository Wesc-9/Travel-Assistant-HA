"""Award match count, cheapest price and last successful update."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.core import callback

from .const import DOMAIN
from .entity import EurobonusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EurobonusMatches(coordinator),
        EurobonusLowestPoints(coordinator),
        EurobonusLastChecked(coordinator),
    ])


class EurobonusMatches(EurobonusEntity, SensorEntity):
    _attr_translation_key = "matches"
    _attr_icon = "mdi:airplane-search"

    def __init__(self, coordinator):
        super().__init__(coordinator, "matches")

    @property
    def native_value(self):
        return len(self.coordinator.data["matches"])

    @property
    def extra_state_attributes(self):
        return {
            "source": self.coordinator.data["source"],
            "cached_results": True,
            "flights": self.coordinator.data["matches"][:15],
            "watch": self.coordinator.entry.title,
            "note": "Cached results are not a booking guarantee.",
        }


class EurobonusLowestPoints(EurobonusEntity, SensorEntity):
    _attr_translation_key = "lowest_points"
    _attr_native_unit_of_measurement = "points"
    _attr_icon = "mdi:ticket-percent"

    def __init__(self, coordinator):
        super().__init__(coordinator, "lowest_points")

    @property
    def native_value(self):
        prices = [
            flight["points"] for flight in self.coordinator.data["matches"]
            if flight["points"] is not None
        ]
        return min(prices) if prices else None


class EurobonusLastChecked(EurobonusEntity, SensorEntity):
    _attr_translation_key = "last_checked"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "last_checked")

    @property
    def native_value(self):
        return self.coordinator.data["last_checked"]
