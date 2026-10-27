"""Award match count, cheapest price and last successful update."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.core import callback

from .const import DOMAIN
from .entity import EurobonusEntity
from .airports import fare_reference
from .provider_diagnostics import diagnostic_for, safe_error


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EurobonusMatches(coordinator),
        EurobonusLowestPoints(coordinator),
        EurobonusUnverifiedPriceCount(coordinator),
        EurobonusObservedFareCount(coordinator),
        EurobonusLowestObservedPoints(coordinator),
        EurobonusOfficialStandard(coordinator),
        EurobonusProviderStatus(coordinator),
        EurobonusBestItinerary(coordinator),
        EurobonusEstimatedTotalPoints(coordinator),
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
            "budget_requires_actual_quote": True,
            "unverified_price_count": self.coordinator.data.get("unverified_price_count", 0),
            "max_points": self.coordinator.preferences["max_points"],
            "note": "Cached results are not a booking guarantee.",
            "source_status": self.coordinator.data.get("source_status", {}),
            "source_errors": self.coordinator.data.get("source_errors", {}),
            "partial_results": self.coordinator.data.get("partial_results", False),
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
            and flight.get("provider_fare_quote_available")
            and not flight.get("points_is_estimate", True)
        ]
        return min(prices) if prices else None

    @property
    def extra_state_attributes(self):
        return {
            "price_kind": "verified_provider_quote_only",
            "unverified_price_count": self.coordinator.data.get("unverified_price_count", 0),
            "note": "Ikke kjent uten faktisk SAS-pris. Publisert referanse er en separat sensor.",
        }


class EurobonusUnverifiedPriceCount(EurobonusEntity, SensorEntity):
    """Observed seats for which no real points price has been quoted."""

    _attr_translation_key = "unverified_price_count"
    _attr_icon = "mdi:ticket-confirmation-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "unverified_price_count")

    @property
    def native_value(self):
        return self.coordinator.data.get("unverified_price_count", 0)

    @property
    def extra_state_attributes(self):
        return {
            "points_limit_not_enforceable": True,
            "reason": "SAS Award Finder registrerer seter, men ikke reell poengpris.",
            "action": "Kontroller faktisk poengpris, billettype og avgifter hos SAS.",
        }


class EurobonusObservedFareCount(EurobonusEntity, SensorEntity):
    """Exact prices recorded manually from an SAS booking screen; not live."""

    _attr_translation_key = "observed_point_offers"
    _attr_icon = "mdi:ticket-account"

    def __init__(self, coordinator):
        super().__init__(coordinator, "observed_point_offers")

    @property
    def native_value(self):
        return len((self.coordinator.data or {}).get("observed_fares", []))

    @property
    def extra_state_attributes(self):
        offers = (self.coordinator.data or {}).get("observed_fares", [])
        return {
            "observations": offers[:20],
            "source": "manual_SAS_screen_observation",
            "not_a_live_price": True,
            "not_automatically_refreshed": True,
            "different_fare_types_have_different_rules": True,
            "note": (
                "Hver pris er fra en retning og en bestemt billettype. "
                "Pris og tilgjengelighet kan være endret; se SAS før bestilling."
            ),
        }


class EurobonusLowestObservedPoints(EurobonusEntity, SensorEntity):
    """Cheapest previously seen offer, never an automatically checked quote."""

    _attr_translation_key = "lowest_observed_points"
    _attr_native_unit_of_measurement = "points"
    _attr_icon = "mdi:ticket-percent-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "lowest_observed_points")

    @property
    def native_value(self):
        offers = (self.coordinator.data or {}).get("observed_fares", [])
        return min((f["points_per_adult"] for f in offers), default=None)

    @property
    def extra_state_attributes(self):
        offers = (self.coordinator.data or {}).get("observed_fares", [])
        best = min(offers, key=lambda f: f["points_per_adult"], default=None)
        return {
            "observed_offer": best,
            "fare_price_source": "manual_observation_not_live",
            "price_last_confirmed_live": False,
            "note": (
                "Sist sett av bruker, ikke automatisk hentet. SAS må "
                "bekrefte billettype, pris og tilgjengelighet."
            ),
        }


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
    def available(self) -> bool:
        # Static published fare chart is valid independently of provider uptime.
        return True

    def _references(self):
        p = self.coordinator.preferences
        cabin = p["cabin"]
        if cabin == "any":
            return []
        result = []
        for origin in p["origins"].split(","):
            for destination in p["destinations"].split(","):
                reference = (
                    fare_reference(p, origin, destination, cabin)
                    if p.get("auto_zone", True)
                    else self.coordinator.standards.get(cabin, {})
                )
                amount = reference.get("points")
                if amount is not None and p["trip_type"] == "round_trip":
                    if p["standard_mode"] == "custom":
                        amount = int(p["reference_points"])
                    elif p["fare_program"] == "partner":
                        # Two independent one-way observations, not a quoted return.
                        amount *= 2
                    else:
                        return_ref = (
                            fare_reference(p, destination, origin, cabin)
                            if p.get("auto_zone", True) else reference
                        )
                        reverse = return_ref.get("points")
                        amount = amount + reverse if reverse is not None else None
                result.append({
                    "origin": origin, "destination": destination,
                    "points": amount, "cabin": cabin,
                    "program": p["fare_program"],
                    "booking_not_verified": True,
                })
        return result

    @property
    def native_value(self):
        references = self._references()
        prices = {r["points"] for r in references}
        # Several routes with identical published reference prices can share
        # one main sensor value; different prices require per-route attributes.
        return prices.pop() if len(prices) == 1 else None

    @property
    def extra_state_attributes(self):
        cabin = self.coordinator.preferences["cabin"]
        return {
            "selected_reference_type": self.coordinator.preferences["standard_mode"],
            "automatic_zone": self.coordinator.preferences.get("auto_zone", True),
            "all_cabins": self.coordinator.standards,
            "comparison_is_per_one_way": True,
            "route_group_is_manually_selected": not self.coordinator.preferences.get("auto_zone", True),
            "published_prices_by_route": self._references(),
            "provider_connection_required": False,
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


class EurobonusBestItinerary(EurobonusEntity, SensorEntity):
    """A compact summary with complete evidence-backed itinerary attributes."""

    _attr_translation_key = "best_itinerary"
    _attr_icon = "mdi:airplane-clock"

    def __init__(self, coordinator):
        super().__init__(coordinator, "best_itinerary")

    @property
    def native_value(self):
        matches = self.coordinator.data.get("matches", []) if self.coordinator.data else []
        if not matches:
            return None
        f = min(matches, key=lambda x: (
            x.get("points") is None, x.get("points") or 0, x.get("date", "")
        ))
        return f"{f['origin']} → {f['destination']} · {f['date']}"

    @property
    def extra_state_attributes(self):
        matches = self.coordinator.data.get("matches", []) if self.coordinator.data else []
        if not matches:
            return {"message": "Ingen bekreftede treff fra søkekildene."}
        f = min(matches, key=lambda x: (
            x.get("points") is None, x.get("points") or 0, x.get("date", "")
        ))
        keep = (
            "origin", "destination", "date", "return_date",
            "cabin", "points", "seats", "stops", "return_stops",
            "route_via", "return_route_via",
            "segments", "return_segments", "layovers", "return_layovers",
            "longest_layover_minutes", "return_longest_layover_minutes",
            "departure_time", "arrival_time", "return_departure_time",
            "return_arrival_time", "total_duration_minutes",
            "return_duration_minutes", "source", "sources",
            "provider_minutes_old", "provider_taxes_raw", "provider_warnings",
            "fare_type", "fare_program", "operating_carriers",
            "source_program", "partner_points_multiplier", "partner_price_note",
            "cash_plus_points_quote", "standard_points",
            "source_observed_at", "observation_freshness",
            "notification_eligible", "price_conflict",
            "estimated_total_cash_nok", "total_points", "booking_url",
            "booking_url_is_prefilled", "booking_status",
            "itinerary_verified_as_single_booking", "joint_roundtrip_booking_unverified",
        )
        return {
            **{key: f.get(key) for key in keep},
            "note": "SAS og SkyTeam er indikative observasjoner. SkyTeam kan komme fra et annet bonusprogram, og tilgjengelighet samt poengpris må bekreftes hos SAS.",
        }


class EurobonusProviderStatus(EurobonusEntity, SensorEntity):
    """Always available, independently of seats.aero and flight availability."""

    _attr_translation_key = "provider_status"
    _attr_icon = "mdi:cloud-search-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "provider_status")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        if self.coordinator.last_update_success:
            return "ok" if self.coordinator.data is not None else "not_checked"
        return diagnostic_for(
            self.coordinator.last_exception,
            self.coordinator.preferences.get("data_source", "seats_mcp")
        )["code"]

    @property
    def extra_state_attributes(self) -> dict:
        c = self.coordinator
        detail = diagnostic_for(
            c.last_exception, c.preferences.get("data_source", "seats_mcp")
        )
        last_checked = c.data.get("last_checked") if c.data else None
        return {
            "source": c.preferences.get("data_source", "seats_mcp"),
            "source_status": (c.data or {}).get("source_status", {}),
            "source_errors": (c.data or {}).get("source_errors", {}),
            "partial_results": (c.data or {}).get("partial_results", False),
            "problem": None if c.last_update_success else detail["reason"],
            "recommendation": None if c.last_update_success else detail["action"],
            "last_error": None if c.last_update_success else safe_error(c.last_exception),
            "previous_successful_check": last_checked.isoformat() if last_checked else None,
            "matches_are_unverified": True,
            "important": "Søkefeil er ikke det samme som null ledige bonusseter.",
        }


class EurobonusExternalScannerStatus(EurobonusEntity, SensorEntity):
    """Last observed external scanner status (no credential exposure)."""

    _attr_translation_key = "external_scanner_status"
    _attr_icon = "mdi:server-network"

    def __init__(self, coordinator):
        super().__init__(coordinator, "external_scanner_status")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        if not self.coordinator.preferences.get("scanner_url"):
            return "ikke_konfigurert"
        state = self.coordinator._external_scanner_status
        if not state.get("connected"):
            return "ikke_kontrollert"
        return "søker" if state.get("scanning") else "klar"

    @property
    def extra_state_attributes(self):
        state = self.coordinator._external_scanner_status
        return {
            k: state.get(k) for k in (
                "connected", "scanning", "completed", "total",
                "results_count", "errors_count", "skipped_count", "message",
                "completed_jobs", "submitted_jobs", "total_jobs",
                "remaining_jobs", "last_submitted", "last_route",
                "awaiting_export", "manual_next_step_required",
            )
        } | {"api_unprotected_upstream": True,
             "scanner_must_run_independently": True,
             "no_sas_credentials_stored_in_home_assistant": True}
