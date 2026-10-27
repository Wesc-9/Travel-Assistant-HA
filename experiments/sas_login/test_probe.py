"""Offline unit tests; no SAS network access, browser or credentials."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import unittest

BASE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("browser_probe", BASE / "browser_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class BrowserDiagnosticTests(unittest.TestCase):
    def test_only_official_sas_offers_host_is_processed(self):
        self.assertTrue(probe._is_sas_offers_response(
            "https://www.sas.se/api/offers/flights?from=TRD&bookingFlow=points"
        ))
        self.assertFalse(probe._is_sas_offers_response(
            "https://evil.example/api/offers/flights"
        ))
        self.assertFalse(probe._is_sas_offers_response(
            "https://www.sas.se.example.com/api/offers/flights"
        ))
        self.assertFalse(probe._is_sas_offers_response(
            "https://www.sas.se/api/sensitive/profile"
        ))

    def test_pricing_from_fixture_only_not_invented(self):
        fixture = {
            "outboundFlights": {
                "example": {
                    "origin": {"code": "TRD"},
                    "destination": {"code": "ALC"},
                    "segments": [
                        {"flightNumber": "341", "marketingCarrier": {"code": "SK"},
                         "departureAirport": {"code": "TRD"},
                         "arrivalAirport": {"code": "OSL"}},
                        {"flightNumber": "4675", "marketingCarrier": {"code": "SK"},
                         "departureAirport": {"code": "OSL"},
                         "arrivalAirport": {"code": "ALC"}}
                    ],
                    "cabins": {"ECONOMY": {
                        "LIGHT": {"products": {"foo": {
                            "price": {"points": 11210, "basePrice": 0},
                            "fares": [{"bookingClass": "Y", "avlSeats": 1}]
                        }}}
                    }},
                }
            }
        }
        summary, rows = probe._display_payload(fixture)
        self.assertIn("1 points-only", summary)
        self.assertTrue(any("11,210" in r for r in rows))
        self.assertTrue(any("SK341-SK4675" in r for r in rows))
        self.assertTrue(any("LIGHT" in r for r in rows))

    def test_invalid_json_shape_no_false_quote(self):
        summary, rows = probe._display_payload({"error": "denied"})
        self.assertEqual(rows, [])
        self.assertIn("no outboundFlights", summary)


if __name__ == "__main__":
    unittest.main()
