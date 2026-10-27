"""HACS-to-Home Assistant OS SAS Finder configuration contract."""
from __future__ import annotations

from pathlib import Path
import json
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)

from custom_components.eurobonus_ha.finder_settings import (
    FinderSettingsError, payload_for_entries, _write_settings,
)

def prefs(origins="TRD", destinations="ALC", **kwargs):
    return {
        "origins": origins, "destinations": destinations,
        "finder_schedule_enabled": True,
        "finder_network_refresh_hours": 2,
        "finder_watch_refresh_minutes": 30,
        "finder_daily_request_budget": 100,
        **kwargs,
    }

class SharedFinderSettingsTests(unittest.TestCase):
    def test_one_source_scheduled_and_no_credentials(self):
        result = payload_for_entries([prefs()])
        self.assertEqual(result["route_pairs"], ["TRD:ALC"])
        self.assertEqual(result["home_airports"], "TRD")
        self.assertEqual(result["auto_destinations"], "ALC")
        self.assertTrue(result["scan_on_start"])
        self.assertTrue(result["scheduler_enabled"])
        self.assertNotIn("auth_password", result)

    def test_manual_start_scans_routes_without_daily_schedule(self):
        result = payload_for_entries([
            prefs(finder_schedule_enabled=False),
        ])
        self.assertFalse(result["scheduler_enabled"])
        self.assertTrue(result["scan_on_start"])
        self.assertEqual(result["route_pairs"], ["TRD:ALC"])

    def test_first_scheduled_watch_owns_single_scanner(self):
        result = payload_for_entries([
            prefs(origins="TRD", destinations="ALC",
                  finder_schedule_enabled=False,
                  finder_network_refresh_hours=6),
            prefs(origins="OSL", destinations="BCN",
                  finder_schedule_enabled=True,
                  finder_network_refresh_hours=2),
        ])
        self.assertEqual(result["network_refresh_hours"], 2)
        self.assertEqual(result["route_pairs"], ["TRD:ALC", "OSL:BCN"])

    def test_multiple_searches_exact_pairs_no_extra_routes(self):
        result = payload_for_entries([
            prefs(origins="TRD", destinations="ALC,AGP"),
            prefs(origins="OSL", destinations="BCN"),
            prefs(origins="TRD", destinations="ALC"),
        ])
        self.assertEqual(result["route_pairs"], ["TRD:ALC", "TRD:AGP", "OSL:BCN"])
        self.assertEqual(len(result["route_pairs"]), 3)

    def test_too_many_combined_routes_fails_instead_of_truncating(self):
        with self.assertRaises(FinderSettingsError):
            payload_for_entries([
                prefs(origins="TRD,OSL", destinations="ALC,AGP,BCN,PMI"),
                prefs(origins="TRD", destinations="FAO"),
            ])

    def test_atomic_private_file_does_not_persist_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            destination=Path(folder)/"nested"/"scanner_settings.json"
            expected=payload_for_entries([prefs()])
            _write_settings(expected,destination)
            saved=json.loads(destination.read_text(encoding="utf-8"))
            self.assertEqual(saved,expected)
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("password", destination.read_text())
            self.assertEqual(list(destination.parent.iterdir()),[destination])


if __name__=="__main__":
    unittest.main()
