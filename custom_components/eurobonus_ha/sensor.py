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
        EurobonusDealCount(coordinator),
        EurobonusCheapestDeal(coordinator),
        EurobonusBestSavings(coordinator),
        EurobonusOfficialStandard(coordinator),
        EurobonusBelowStandardCount(coordinator),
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
            "deal_threshold_points": self.coordinator.preferences["deal_threshold_points"],
            "reference_points": self.coordinator.preferences["reference_points"],
            "official_standards": self.coordinator.standards,
            "below_standard": self.coordinator.data.get("below_standard", [])[:15],
            "min_points": self.coordinator.preferences["min_points"],
            "max_points": self.coordinator.preferences["max_points"],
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

class EurobonusDealCount(EurobonusEntity, SensorEntity):
    """Number of flights at or below the configured deal ceiling."""

    _attr_translation_key = "deals"
    _attr_icon = "mdi:tag-check-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "deals")

    @property
    def native_value(self):
        return sum(bool(flight["is_deal"]) for flight in self.coordinator.data["matches"])


class EurobonusCheapestDeal(EurobonusEntity, SensorEntity):
    """Lowest priced deal, or unknown if no qualifying deal exists."""

    _attr_translation_key = "cheapest_deal"
    _attr_native_unit_of_measurement = "points"
    _attr_icon = "mdi:ticket-percent-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "cheapest_deal")

    @property
    def native_value(self):
        costs = [f["points"] for f in self.coordinator.data["matches"] if f["is_deal"]]
        return min(costs) if costs else None


class EurobonusBestSavings(EurobonusEntity, SensorEntity):
    """Largest percentage discount versus the configured comparison amount."""

    _attr_translation_key = "best_savings"
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:percent-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "best_savings")

    @property
    def native_value(self):
        percentages = [
            flight["saving_percent"] for flight in self.coordinator.data["matches"]
            if flight["is_deal"] and flight["saving_percent"] is not None
        ]
        return max(percentages) if percentages else None

class EurobonusOfficialStandard(EurobonusEntity, SensorEntity):
    """Official one-way award fare for the selected route group and cabin."""

    _attr_translation_key = "standard_points"
    _attr_native_unit_of_measurement = "points"
    _attr_icon = "mdi:information-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "standard_points")

    @property
    def native_value(self):
        cabin = self.coordinator.preferences["cabin"]
        return self.coordinator.standards.get(cabin, {}).get("points")

    @property
    def extra_state_attributes(self):
        cabin = self.coordinator.preferences["cabin"]
        return {
            "selected": self.coordinator.standards.get(cabin),
            "all_cabins": self.coordinator.standards,
            "comparison_is_per_one_way": True,
            "route_group_is_manually_selected": True,
        }


class EurobonusBelowStandardCount(EurobonusEntity, SensorEntity):
    """How many priced available flights fall strictly under the selected chart."""

    _attr_translation_key = "below_standard_count"
    _attr_icon = "mdi:trending-down"

    def __init__(self, coordinator):
        super().__init__(coordinator, "below_standard_count")

    @property
    def native_value(self):
        return len(self.coordinator.data.get("below_standard", []))

    @property
    def extra_state_attributes(self):
        return {
            "flights": self.coordinator.data.get("below_standard", [])[:15],
            "note": "Only cached provider records; not a bookability guarantee.",
        }
