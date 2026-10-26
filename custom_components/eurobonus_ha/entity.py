"""Common identity fields for EuroBonus entities."""
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class EurobonusEntity(CoordinatorEntity):
    """Represent a sensor tied to a single watch."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{suffix}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.entry.entry_id)},
            "name": coordinator.entry.title,
            "manufacturer": "Community (unofficial)",
            "model": "SAS Award Finder – local seat observations",
            "configuration_url": "https://github.com/Wesc-9/Eurobonus_HA",
        }
