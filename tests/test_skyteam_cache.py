"""Tests for the read-only SkyTeam-local-cache boundary."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import json
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "skyteam_cache_test", ROOT / "custom_components/eurobonus_ha/skyteam_cache.py"
)
assert spec and spec.loader
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


class SkyTeamCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "skyteam_awards.json"
        self.now = datetime(2026, 10, 27, 10, 0, tzinfo=timezone.utc)
        self.start = date(2026, 11, 1)
        self.end = date(2026, 11, 30)
        self.payload = {
            "schema_version": 1, "scan_status": "ok",
            "scanned_at": self.now.isoformat(),
            "routes_checked": ["TRD:ALC", "ALC:TRD"],
            "rows": [
                {"origin": "TRD", "destination": "ALC",
                 "date": "2026-11-10", "cabin": "economy",
                 "seats": 2, "operating_carriers": ["KL"],
                 "source_program": "flyingblue", "direct": False},
                {"origin": "ALC", "destination": "TRD",
                 "date": "2026-11-18", "cabin": "economy",
                 "seats": 2, "operating_carriers": ["AF"],
                 "source_program": "flyingblue", "direct": False},
            ],
        }

    def _read(self, direction="outbound", passengers=2):
        return cache.read_skyteam_cache(
            self.path, origins={"TRD"}, destinations={"ALC"},
            start=self.start, end=self.end, cabin="economy",
            passengers=passengers, now=self.now, direction=direction,
        )

    def _write(self):
        self.path.write_text(json.dumps(self.payload), encoding="utf-8")

    def test_missing_and_unconfigured_not_zero_seats(self):
        with self.assertRaises(cache.SkyTeamCacheError):
            self._read()
        self.payload["scan_status"] = "not_configured"
        self.payload["message"] = "API-nøkkel mangler"
        self._write()
        with self.assertRaisesRegex(cache.SkyTeamCacheError, "API-nøkkel"):
            self._read()

    def test_outbound_and_reverse_are_distinct(self):
        self._write()
        outward = self._read()
        inward = self._read("inbound")
        self.assertEqual(len(outward), 1)
        self.assertEqual(len(inward), 1)
        self.assertEqual(outward[0]["operating_carriers"], ["KL"])
        self.assertEqual(inward[0]["origin"], "ALC")
        self.assertEqual(inward[0]["destination"], "TRD")
        self.assertFalse(outward[0]["provider_fare_quote_available"])
        self.assertFalse(outward[0]["notification_eligible"])

    def test_stale_and_missing_route_rejected(self):
        self.payload["scanned_at"] = (self.now - timedelta(hours=49)).isoformat()
        self._write()
        with self.assertRaisesRegex(cache.SkyTeamCacheError, "eldre"):
            self._read()
        self.payload["scanned_at"] = self.now.isoformat()
        self.payload["routes_checked"] = ["OSL:CDG"]
        self._write()
        with self.assertRaisesRegex(cache.SkyTeamCacheError, "ikke skannet"):
            self._read()

    def test_double_points_and_mixed_are_not_fabricated(self):
        self.payload["rows"][0]["operating_carriers"] = ["VN"]
        self._write()
        self.assertEqual(self._read()[0]["partner_points_multiplier"], 2)
        self.payload["rows"][0]["operating_carriers"] = ["VN", "KL"]
        self._write()
        self.assertIsNone(self._read()[0]["partner_points_multiplier"])

    def test_sas_only_and_other_program_not_partner_eligibility(self):
        self.payload["rows"][0]["operating_carriers"] = ["SK"]
        self._write()
        self.assertEqual(self._read(), [])
        self.payload["rows"][0]["operating_carriers"] = ["KL"]
        self.payload["rows"][0]["source_program"] = "american"
        self._write()
        self.assertEqual(self._read(), [])

    def test_unknown_seat_count_never_passes_passenger_check(self):
        self.payload["rows"][0]["seats"] = 0
        self._write()
        self.assertEqual(self._read(), [])


if __name__ == "__main__":
    unittest.main()
