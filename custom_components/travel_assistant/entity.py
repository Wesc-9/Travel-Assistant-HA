from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

class TravelEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self.travel_metadata={"travel_entry_id":entry.entry_id,"travel_role":key,"travel_name":entry.title}
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, manufacturer="Travel Assistant", model="Google Hotels via SerpApi" if coordinator.settings.get("travel_type")=="hotel" else "Restplass fly" if coordinator.settings.get("travel_type")=="flight" else "Restplass pakkereiser")
