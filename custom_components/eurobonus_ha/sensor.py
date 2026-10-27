"""Home Assistant sensors: provider-observed points differ from partner seats."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

DESCRIPTIONS = (
    ("status", "Skannestatus", "mdi:radar", None),
    ("quote_count", "Observerte SAS-poengtilbud", "mdi:ticket-percent", None),
    ("best_quote", "Laveste observerte SAS-poengpris", "mdi:ticket", "points"),
    ("deal_count", "Treff innenfor poenggrensen", "mdi:tag-check", None),
    ("award_count", "EuroBonus-bonusreiser i cache", "mdi:airplane-check", None),
    ("award_best", "Laveste EuroBonus-bonuspris i cache", "mdi:ticket-confirmation", "points"),
    ("award_deals", "EuroBonus-treff innenfor filter", "mdi:bell-ring", None),
    ("skyteam_count", "SkyTeam-kandidater", "mdi:airplane", None),
    ("last_scanned", "Sist kontrollert", "mdi:clock-check", None),
    ("requests", "Forespørsler i dag", "mdi:counter", None),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EuroBonusSensor(coordinator, name, title, icon, unit)
        for name, title, icon, unit in DESCRIPTIONS
    ])


class EuroBonusSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, title, icon, unit):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_name = title
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit
        self.key = key
        if key == "last_scanned":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        key = self.key
        if key == "status":
            return d.get("status", "unknown")
        if key == "quote_count":
            return len(d.get("offers", []))
        if key == "best_quote":
            quotes = d.get("offers", [])
            return min((r["points"] for r in quotes
                        if r.get("points_basis") == "per_adult"),
                       default=None)
        if key == "deal_count":
            return len(d.get("deals", []))
        if key == "award_count":
            return len(d.get("award_offers", []))
        if key == "award_best":
            return min((r["points"] for r in d.get("award_offers", [])), default=None)
        if key == "award_deals":
            return len(d.get("award_deals", []))
        if key == "skyteam_count":
            return len(d.get("partner_candidates", []))
        if key == "last_scanned":
            from datetime import datetime
            value = d.get("last_scan_at")
            if not value:
                return None
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return None
        if key == "requests":
            return d.get("requests_today", 0)
        return None

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data or {}
        if self.key == "quote_count":
            return {
                "offers": d.get("offers", [])[:20],
                "note": "Kildetilbud, ikke garanti for booking.",
            }
        if self.key == "best_quote":
            rows = [r for r in d.get("offers", [])
                    if r.get("points_basis") == "per_adult"]
            cheapest = min(rows, key=lambda r: r["points"], default=None)
            return {
                "lowest_offer": cheapest,
                "price_kind": "provider_observed_not_booking_guarantee",
                "source_status": d.get("provider_status"),
            }
        if self.key == "deal_count":
            return {"offers": d.get("deals", [])[:20],
                    "only_real_returned_quotes": True}
        if self.key == "award_count":
            return {"cached_trips": d.get("award_offers", [])[:20],
                    "not_live_sas_prices": True}
        if self.key == "award_best":
            rows = d.get("award_offers", [])
            return {"cached_lowest": min(rows, key=lambda r: r["points"], default=None),
                    "booking_not_verified": True}
        if self.key == "award_deals":
            return {"matches": d.get("award_deals", [])[:20],
                    "alert_source": "Seats.aero cached SAS EuroBonus awards",
                    "does_not_cover_regular_sas_light": True}
        if self.key == "skyteam_count":
            return {
                "candidates": d.get("partner_candidates", [])[:20],
                "EuroBonus_booking_unverified": True,
                "foreign_program_miles_are_not_EuroBonus_points": True,
            }
        if self.key == "status":
            return {
                "provider_status": d.get("provider_status"),
                "last_error": d.get("last_error"),
                "configured": d.get("configured"),
                "eurobonus_cached_enabled": d.get("eurobonus_cached_enabled"),
                "skyteam_enabled": d.get("skyteam_enabled"),
                "request_limit": d.get("request_limit"),
                "last_scan_at": d.get("last_scan_at"),
            }
        return {}
