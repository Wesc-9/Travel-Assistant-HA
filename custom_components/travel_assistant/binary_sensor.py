from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity import TravelEntity
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([TravelMatch(hass.data[DOMAIN][entry.entry_id], entry, "under_budget")])

class TravelMatch(TravelEntity, BinarySensorEntity):
    @property
    def is_on(self):
        data = self.coordinator.data or {}
        if data.get("status") in ("ok","partial") and data.get("matches"):
            return True
        return False if data.get("status")=="ok" else None
