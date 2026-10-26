"""Award match count, cheapest price and last successful update."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.core import callback

from .const import DOMAIN
from .entity import EurobonusEntity
from .airports import fare_reference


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
        EurobonusCashEstimate(coordinator),
        EurobonusKnownBookingFees(coordinator),
        EurobonusEstimatedTotalPoints(coordinator),
        EurobonusHistoryCount(coordinator),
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
            "flights": self.coordinator.data["matches"][:8],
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
        if cabin == "any":
            return None
        p=self.coordinator.preferences
        origins=p["origins"].split(",")
        destinations=p["destinations"].split(",")
        if p.get("auto_zone",True):
            if len(origins)!=1 or len(destinations)!=1:
                return None
            reference=fare_reference(p,origins[0],destinations[0],cabin)
        else:
            reference=self.coordinator.standards.get(cabin,{})
        amount=reference.get("points")
        if amount is None or p["trip_type"]!="round_trip":
            return amount
        if p["standard_mode"]=="custom":
            return int(p["reference_points"])
        if p["fare_program"]=="partner":
            return reference.get("return_points")
        reverse=(fare_reference(p,destinations[0],origins[0],cabin)
                 if p.get("auto_zone",True) else reference)
        return amount+reverse["points"] if reverse.get("points") is not None else None

    @property
    def extra_state_attributes(self):
        cabin = self.coordinator.preferences["cabin"]
        return {
            "selected_reference_type": self.coordinator.preferences["standard_mode"],
            "automatic_zone": self.coordinator.preferences.get("auto_zone", True),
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
            "flights": self.coordinator.data.get("below_standard", [])[:8],
            "note": "Only cached provider records; not a bookability guarantee.",
        }

class EurobonusCashEstimate(EurobonusEntity, SensorEntity):
    """Estimated cash for the cheapest matching bookable-point itinerary."""

    _attr_translation_key="estimated_cash"
    _attr_native_unit_of_measurement="NOK"
    _attr_icon="mdi:cash-multiple"

    def __init__(self, coordinator):
        super().__init__(coordinator,"estimated_cash")

    @property
    def native_value(self):
        valid=[f["estimated_total_cash_nok"]
               for f in self.coordinator.data["matches"]
               if f.get("estimated_total_cash_nok") is not None]
        return min(valid) if valid else None

    @property
    def extra_state_attributes(self):
        return {"not_a_quote":True,"taxes_are_user_estimated":True,
                "taxes_unknown_when_unconfigured":True,
                "booking_fee_source":"https://www.sas.no/eurobonus/partner/"}


class EurobonusHistoryCount(EurobonusEntity, SensorEntity):
    """Persistent bounded per-itinerary price samples."""

    _attr_translation_key="price_history"
    _attr_icon="mdi:chart-line"

    def __init__(self, coordinator):
        super().__init__(coordinator,"price_history")

    @property
    def native_value(self):
        return len(self.coordinator._history or {})

    @property
    def extra_state_attributes(self):
        return {"latest":self.coordinator.data.get("history",[])[:8],
                "max_samples_per_itinerary":10,"max_itineraries":600}

class EurobonusKnownBookingFees(EurobonusEntity, SensorEntity):
    """Minimum published partner booking fee among matching itineraries."""

    _attr_translation_key = "known_booking_fees"
    _attr_native_unit_of_measurement = "NOK"
    _attr_icon = "mdi:cash-check"

    def __init__(self,coordinator):
        super().__init__(coordinator,"known_booking_fees")

    @property
    def native_value(self):
        fees=[
            row["booking_fee_nok_total"]
            for row in self.coordinator.data["matches"]
            if row.get("booking_fee_nok_total") is not None
        ]
        return min(fees) if fees else None

    @property
    def extra_state_attributes(self):
        return {"per_booking_for_all_configured_travelers":True,
                "source":"https://www.sas.no/eurobonus/partner/",
                "not_including_taxes_or_airport_surcharges":True}


class EurobonusEstimatedTotalPoints(EurobonusEntity, SensorEntity):
    """Smallest modeled points total with optional companion voucher."""

    _attr_translation_key="total_points_estimate"
    _attr_native_unit_of_measurement="points"
    _attr_icon="mdi:account-multiple-check-outline"

    def __init__(self,coordinator):
        super().__init__(coordinator,"total_points_estimate")

    @property
    def native_value(self):
        points=[row["total_points"] for row in self.coordinator.data["matches"]
                if row.get("total_points") is not None]
        return min(points) if points else None

    @property
    def extra_state_attributes(self):
        return {"number_of_travelers":self.coordinator.preferences["passengers"],
                "companion_voucher_simulated":self.coordinator.preferences["amex_2for1"],
                "voucher_eligibility_not_verified":True}
