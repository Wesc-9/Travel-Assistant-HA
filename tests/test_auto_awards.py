"""Offline automated-monitoring acceptance tests with fake Seats.aero data."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components" / "eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)

from custom_components.eurobonus_ha.award_cache import (
    parse_eurobonus_summaries, parse_eurobonus_trips, EuroBonusAwardFormatError
)
from custom_components.eurobonus_ha.engine import (
    award_scan_window, new_low_price_alerts, flight_within_stops
)


def summaries():
    return {"data": [
        {"ID": "aeroOffer00001", "Route": {
            "OriginAirport": "TRD", "DestinationAirport": "ALC",
            "Source": "eurobonus"
        }, "Date": "2027-05-25", "UpdatedAt": "2026-10-27T10:00:00Z",
         "YAvailable": True, "YMileageCost": "10000",
         "YRemainingSeats": 4,
         "JAvailable": True, "JMileageCost": "60000",
         "JRemainingSeats": 1},
        {"ID": "otherScheme0002", "Route": {
            "OriginAirport": "TRD", "DestinationAirport": "ALC",
            "Source": "flyingblue"
        }, "Date": "2027-05-25", "YAvailable": True,
         "YMileageCost": "8000", "YRemainingSeats": 5},
        {"ID": "wrongRoute0003", "Route": {
            "OriginAirport": "OSL", "DestinationAirport": "ALC",
            "Source": "eurobonus"
        }, "Date": "2027-05-25", "YAvailable": True,
         "YMileageCost": "7500", "YRemainingSeats": 9}
    ]}


def trips():
    return {"data": [
        {"ID": "a-trip", "Source": "eurobonus", "Cabin": "economy",
         "MileageCost": 10000, "RemainingSeats": 1, "Stops": 1,
         "FlightNumbers": "SK341, SK4675",
         "AvailabilitySegments": [
             {"FlightNumber": "SK341", "OriginAirport": "TRD",
              "DestinationAirport": "OSL", "Order": 0},
             {"FlightNumber": "SK4675", "OriginAirport": "OSL",
              "DestinationAirport": "ALC", "Order": 1}
         ]},
        {"ID": "b-trip", "Source": "eurobonus", "Cabin": "economy",
         "MileageCost": 11210, "RemainingSeats": 2, "Stops": 1,
         "FlightNumbers": "SK341, SK4675",
         "AvailabilitySegments": [
             {"FlightNumber": "SK341", "OriginAirport": "TRD",
              "DestinationAirport": "OSL", "Order": 0},
             {"FlightNumber": "SK4675", "OriginAirport": "OSL",
              "DestinationAirport": "ALC", "Order": 1}
         ]},
        {"ID": "third-party", "Source": "flyingblue", "Cabin": "economy",
         "MileageCost": 8000, "RemainingSeats": 6,
         "AvailabilitySegments": []}
    ]}


class AutoAwardTests(unittest.TestCase):
    def test_search_filters_route_source_class_dates_adults_budget(self):
        result = parse_eurobonus_summaries(
            summaries(), origin="TRD", destination="ALC",
            start="2027-05-25", end="2027-05-27",
            cabin="economy", adults=2, max_points=12000,
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["availability_id"], "aeroOffer00001")
        self.assertEqual(result[0]["indicative_points"], 10000)
        with self.assertRaises(EuroBonusAwardFormatError):
            parse_eurobonus_summaries({}, origin="TRD", destination="ALC",
                                      start="2027-05-25", end="2027-05-27",
                                      cabin="economy", adults=1,
                                      max_points=12000)

    def test_trip_level_prevents_false_low_price_alert(self):
        candidates = parse_eurobonus_summaries(
            summaries(), origin="TRD", destination="ALC",
            start="2027-05-25", end="2027-05-27",
            cabin="economy", adults=2, max_points=12000,
        )
        confirmed = parse_eurobonus_trips(
            trips(), candidate=candidates[0], adults=2, max_points=12000
        )
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0]["points"], 11210)
        self.assertEqual(confirmed[0]["flight_numbers"], ["SK341", "SK4675"])
        self.assertEqual(confirmed[0]["via"], ["OSL"])
        self.assertEqual(confirmed[0]["source"], "seats_aero_eurobonus_cached")
        self.assertFalse(confirmed[0]["product_is_regular_light"])
        self.assertFalse(confirmed[0]["availability_confirmed"])

    def test_matching_first_scan_notifies_once_and_price_drop_again(self):
        candidate = parse_eurobonus_summaries(
            summaries(), origin="TRD", destination="ALC",
            start="2027-05-25", end="2027-05-25",
            cabin="economy", adults=2, max_points=12000,
        )[0]
        row = parse_eurobonus_trips(
            trips(), candidate=candidate, adults=2, max_points=12000
        )[0]
        seen, notify = new_low_price_alerts(
            {}, [row], ceiling=12000, passengers=2, cabin="economy",
            first_scan=True, notify_on_first_scan=True,
        )
        self.assertEqual([r["points"] for r in notify], [11210])
        seen, notify = new_low_price_alerts(
            seen, [row], ceiling=12000, passengers=2, cabin="economy",
            first_scan=False, notify_on_first_scan=True,
        )
        self.assertEqual(notify, [])
        cheaper = {**row, "points": 10000}
        seen, notify = new_low_price_alerts(
            seen, [cheaper], ceiling=12000, passengers=2, cabin="economy",
            first_scan=False,
        )
        self.assertEqual([r["points"] for r in notify], [10000])
        self.assertTrue(flight_within_stops(row, 1))
        self.assertFalse(flight_within_stops(row, 0))

    def test_date_window_rotates_without_manual_search(self):
        settings = {
            "date_from": "2027-05-01", "date_to": "2027-07-31",
            "lookahead_days": 365, "seats_window_days": 30
        }
        a, b, next_cursor = award_scan_window(settings, date(2026, 10, 27), 0)
        self.assertEqual((a, b, next_cursor),
                         ("2027-05-01", "2027-05-30", 30))
        a, b, next_cursor = award_scan_window(
            settings, date(2026, 10, 27), next_cursor
        )
        self.assertEqual((a, b, next_cursor),
                         ("2027-05-31", "2027-06-29", 60))


if __name__ == "__main__":
    unittest.main()
