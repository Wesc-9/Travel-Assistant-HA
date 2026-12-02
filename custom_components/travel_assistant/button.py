from homeassistant.components.button import ButtonEntity
from .entity import TravelEntity
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Refresh(hass.data[DOMAIN][entry.entry_id], entry, "search_now")])

class Refresh(TravelEntity, ButtonEntity):
    @property
    def available(self):
        return True
    @property
    def extra_state_attributes(self):
        return self.travel_metadata.copy()
    async def async_press(self):
        await self.coordinator.async_request_refresh()
