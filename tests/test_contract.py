"""Executable zero-network contract tests for the clean HACS v2 rebuild."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components" / "eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)

from custom_components.eurobonus_ha.engine import (
    inside_window, scheduled_batch, deduplicate_offers,
    new_low_price_alerts, below_budget,
)
from custom_components.eurobonus_ha.offers import parse_offers, OfferFormatError
from custom_components.eurobonus_ha.partners import parse_partner_candidates
from custom_components.eurobonus_ha.transport import validate_authorized_url, FeedError


def example_response():
    return {
        "outboundFlights": {
            "F1": {
                "origin": {"code": "TRD"},
                "destination": {"code": "ALC"},
                "segments": [
                    {"flightNumber": "341", "departureAirport": {"code": "TRD"},
                     "arrivalAirport": {"code": "OSL"},
                     "marketingCarrier": {"code": "SK"},
                     "operatingCarrier": {"code": "SK"}},
                    {"flightNumber": "4675", "departureAirport": {"code": "OSL"},
                     "arrivalAirport": {"code": "ALC"},
                     "marketingCarrier": {"code": "SK"},
                     "operatingCarrier": {"code": "SK"}},
                ],
                "cabins": {
                    "ECONOMY": {
                        "LIGHT": {"products": {
                            "L": {"price": {"points": 11210, "basePrice": 0},
                                  "fares": [{"bookingClass": "Y", "avlSeats": 3}]},
                        }},
                        "BONUS": {"products": {
                            "B": {"price": {"points": 15000, "basePrice": 0},
                                  "fares": [{"bookingClass": "X", "avlSeats": 1}]},
                        }},
                        "CASH_POINTS": {"products": {
                            "C": {"price": {"points": 5000, "basePrice": 500},
                                  "fares": [{"bookingClass": "M", "avlSeats": 5}]},
                        }}
                    }
                },
            }
        }
    }


class OfferParsingTests(unittest.TestCase):
    def test_11210_light_with_15000_bonus_on_exact_connection(self):
        rows = parse_offers(
            example_response(), origin="TRD", destination="ALC",
            outbound_date="2027-05-25",
            fetched_at=datetime(2026, 10, 27, tzinfo=timezone.utc),
        )
        self.assertEqual(len(rows), 2)
        cheap, bonus = sorted(rows, key=lambda x: x["points"])
        self.assertEqual(cheap["points"], 11210)
        self.assertEqual(cheap["fare_family"], "LIGHT")
        self.assertEqual(cheap["fare_type"], "regular_points")
        self.assertEqual(cheap["flight_numbers"], ["SK341", "SK4675"])
        self.assertEqual(cheap["via"], ["OSL"])
        self.assertEqual(cheap["stops"], 1)
        self.assertEqual(bonus["points"], 15000)
        self.assertEqual(bonus["fare_family"], "BONUS")
        self.assertEqual(bonus["fare_type"], "sas_bonus")
        self.assertFalse(cheap["availability_confirmed"])
        self.assertTrue(below_budget(cheap, 12000, 1, "economy"))
        self.assertFalse(below_budget(bonus, 12000, 1, "economy"))

    def test_cash_plus_points_excluded_and_errors_not_zero_seats(self):
        with self.assertRaises(OfferFormatError):
            parse_offers({"errors": ["unavailable"]},
                         origin="TRD", destination="ALC",
                         outbound_date="2027-05-25")
        with self.assertRaises(OfferFormatError):
            parse_offers({}, origin="TRD", destination="ALC",
                         outbound_date="2027-05-25")

    def test_missing_multi_adult_price_unit_does_not_trigger_budget(self):
        rows = parse_offers(
            example_response(), origin="TRD", destination="ALC",
            outbound_date="2027-05-25", adults=2,
        )
        cheap = min(rows, key=lambda x: x["points"])
        self.assertEqual(cheap["points_basis"], "booking_or_unknown")
        self.assertFalse(below_budget(cheap, 12000, 2, "economy"))

    def test_roundtrip_does_not_invent_combined_price(self):
        payload = example_response()
        flight = payload["outboundFlights"]["F1"]
        payload["inboundFlights"] = {
            "B1": {**flight, "origin": {"code": "ALC"},
                   "destination": {"code": "TRD"}, "segments": []}
        }
        rows = parse_offers(
            payload, origin="TRD", destination="ALC",
            outbound_date="2027-05-25", return_date="2027-06-04",
        )
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(not x["round_trip_total_verified"] for x in rows))
        self.assertEqual({x["direction"] for x in rows}, {"outbound", "inbound"})


class SkyTeamTests(unittest.TestCase):
    def test_partner_source_does_not_masquerade_as_eurobonus_price(self):
        fixture = {"data": [
            {"Route": {"Source": "flyingblue", "OriginAirport": "TRD",
                       "DestinationAirport": "ALC"},
             "Date": "2027-05-25", "YAvailable": True,
             "YRemainingSeats": 2, "YAirlines": "KL",
             "YMileageCost": "12000"},
            {"Route": {"Source": "flyingblue", "OriginAirport": "TRD",
                       "DestinationAirport": "ALC"},
             "Date": "2027-05-25", "YAvailable": True,
             "YRemainingSeats": 2, "YAirlines": "SK"},
        ]}
        rows = parse_partner_candidates(
            fixture, origin="TRD", destination="ALC",
            start="2027-05-25", end="2027-05-25"
        )
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["points"])
        self.assertEqual(rows[0]["bookable_with_eurobonus"], "not_verified")


class SchedulingTests(unittest.TestCase):
    def test_overnight_window_and_boundary(self):
        self.assertTrue(inside_window(time(2, 30), "02:00", "04:00"))
        self.assertFalse(inside_window(time(4, 0), "02:00", "04:00"))
        self.assertTrue(inside_window(time(23, 50), "22:00", "02:00"))
        self.assertTrue(inside_window(time(1, 0), "22:00", "02:00"))
        self.assertFalse(inside_window(time(12, 0), "22:00", "02:00"))

    def test_cursor_rotates_through_future_fixed_dates(self):
        prefs = {"date_from": "2027-05-25", "date_to": "2027-05-27",
                 "lookahead_days": 365, "batch_days": 2}
        today = date(2026, 10, 27)
        first, cursor = scheduled_batch(prefs, today, 0)
        self.assertEqual(first, ["2027-05-25", "2027-05-26"])
        second, cursor2 = scheduled_batch(prefs, today, cursor)
        self.assertEqual(second, ["2027-05-27", "2027-05-25"])

    def test_new_price_replaces_stale_same_fare(self):
        old = {"id": "a", "origin": "TRD", "destination": "ALC",
               "date": "2027-05-25", "direction": "outbound",
               "cabin": "economy", "fare_family": "LIGHT",
               "booking_class": "Y", "flight_numbers": ["SK341", "SK4675"],
               "via": ["OSL"], "points": 15000}
        newer = {**old, "id": "b", "points": 11210}
        kept = deduplicate_offers([old], [newer])
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["points"], 11210)

    def test_only_changed_real_prices_notify_after_baseline(self):
        offers = parse_offers(
            example_response(), origin="TRD", destination="ALC",
            outbound_date="2027-05-25",
        )
        prior, alerts = new_low_price_alerts(
            {}, offers, ceiling=12000, passengers=1,
            cabin="economy", first_scan=True,
        )
        self.assertEqual(alerts, [])
        prior, alerts = new_low_price_alerts(
            prior, offers, ceiling=12000, passengers=1,
            cabin="economy", first_scan=False,
        )
        self.assertEqual(alerts, [])
        improved = [
            {**x, "points": 10000} if x["fare_family"] == "LIGHT" else x
            for x in offers
        ]
        prior, alerts = new_low_price_alerts(
            prior, improved, ceiling=12000, passengers=1,
            cabin="economy", first_scan=False,
        )
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["points"], 10000)

    def test_no_http_sas_page_or_private_address_accepted_as_feed(self):
        for url in ("http://example.com", "https://127.0.0.1:8123/api",
                    "https://user:pass@example.com/feed"):
            with self.assertRaises(FeedError):
                validate_authorized_url(url)


if __name__ == "__main__":
    unittest.main()
