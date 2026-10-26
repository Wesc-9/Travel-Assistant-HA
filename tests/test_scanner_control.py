"""Single-source integration: never sync passwords to the app's /share file."""
from __future__ import annotations
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)
from custom_components.eurobonus_ha.scanner_control import (
    scan_settings, write_settings, load_scanner_overrides,
)

PREFS={
    "origins":"TRD","destinations":"ALC,AGP",
    "finder_schedule_enabled":True,
    "finder_network_refresh_hours":2,
    "finder_watch_refresh_minutes":30,
    "finder_daily_request_budget":100,
    "auth_password":"SECRET_NOT_ALLOWED_IN_SHARED_SETTINGS",
}

class ScannerControlTests(unittest.TestCase):
    def test_only_non_secret_fields_are_written(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"eurobonus/scanner_settings.json"
            write_settings(target,PREFS)
            value=json.loads(target.read_text())
            self.assertEqual(value["home_airports"],"TRD")
            self.assertEqual(value["auto_destinations"],"ALC,AGP")
            self.assertTrue(value["scan_on_start"])
            self.assertTrue(value["scheduler_enabled"])
            self.assertNotIn("auth_password",value)
            self.assertEqual(load_scanner_overrides(target),value)

    def test_invalid_location_count_and_frequency_fail_closed(self):
        for prefs in [
            {**PREFS,"origins":"TRD,OSL,CPH","destinations":"ALC,AGP,BCN"},
            {**PREFS,"finder_daily_request_budget":5000},
            {**PREFS,"finder_network_refresh_hours":0},
            {**PREFS,"destinations":"ALC;AGP"},
        ]:
            with self.assertRaises(ValueError):
                scan_settings(prefs)

    def test_malicious_keys_are_rejected_by_app_bridge(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"scanner_settings.json"
            target.write_text(json.dumps({
                **scan_settings(PREFS),"auth_password":"injection"
            }))
            with self.assertRaises(ValueError):
                load_scanner_overrides(target)

    def test_disabled_schedule_has_no_automatic_scan(self):
        result=scan_settings({**PREFS,"finder_schedule_enabled":False})
        self.assertFalse(result["scheduler_enabled"])
        self.assertFalse(result["scan_on_start"])

if __name__=="__main__":
    unittest.main()
