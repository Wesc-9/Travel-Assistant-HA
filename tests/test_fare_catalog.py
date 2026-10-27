"""Offline tests: HACS chart is the single official reference for both apps."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import importlib.util
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)
from custom_components.eurobonus_ha.finder_settings import payload_for_entries

spec = importlib.util.spec_from_file_location("finder_fare_catalog", ROOT / "sas_finder/fare_catalog.py")
assert spec and spec.loader
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


def selected(**changes):
    return {
        "origins": "TRD",
        "destinations": "ALC",
        "finder_schedule_enabled": False,
        "finder_network_refresh_hours": 2,
        "finder_watch_refresh_minutes": 30,
        "finder_daily_request_budget": 100,
        **changes,
    }


class SharedOfficialPriceTests(unittest.TestCase):
    def test_sas_chart_not_old_upstream_seed(self):
        payload=payload_for_entries([selected()])
        self.assertEqual(payload["fare_reference_version"],"SAS-2025-12-01")
        refs=payload["route_reference_points"]
        self.assertEqual(refs["TRD:ALC:AG"],15000)
        self.assertEqual(refs["ALC:TRD:AG"],15000)
        self.assertEqual(refs["TRD:ALC:AB"],35000)
        self.assertNotIn("TRD:ALC:AP",refs)
        self.assertNotIn("auth_password",payload)

    def test_no_route_reference_for_unknown_airports(self):
        payload=payload_for_entries([selected(destinations="ZZZ")])
        self.assertNotIn("TRD:ZZZ:AG",payload["route_reference_points"])

    def test_existing_domestic_chart(self):
        payload=payload_for_entries([selected(destinations="OSL")])
        self.assertEqual(payload["route_reference_points"]["TRD:OSL:AG"],5000)

    def test_scanner_reads_same_oneway_and_return_chart(self):
        payload=payload_for_entries([selected()])
        with TemporaryDirectory() as folder:
            file=Path(folder)/"scanner_settings.json"
            file.write_text(json.dumps(payload),encoding="utf-8")
            ow=SimpleNamespace(origin="TRD",destination="ALC",cabin="AG",inbound_date=None)
            rt=SimpleNamespace(origin="TRD",destination="ALC",cabin="AG",inbound_date="2027-05-18")
            self.assertEqual(catalog.fare_reference_for_trip(ow,file),15000)
            self.assertEqual(catalog.fare_reference_for_trip(rt,file),30000)
            self.assertEqual(catalog.fare_reference_for_trip(
                SimpleNamespace(origin="TRD",destination="ALC",cabin="AP",inbound_date=None),file),None)

    def test_invalid_or_missing_chart_is_unknown_never_fallback(self):
        with TemporaryDirectory() as folder:
            file=Path(folder)/"prices.json"
            trip=SimpleNamespace(origin="TRD",destination="ALC",cabin="AG",inbound_date=None)
            self.assertIsNone(catalog.fare_reference_for_trip(trip,file))
            file.write_text('{"fare_reference_version":"old","route_reference_points":{"TRD:ALC:AG":16000}}')
            self.assertIsNone(catalog.fare_reference_for_trip(trip,file))
            file.write_text('{"fare_reference_version":"SAS-2025-12-01","route_reference_points":{"TRD:ALC:AG":-200}}')
            self.assertIsNone(catalog.fare_reference_for_trip(trip,file))


if __name__ == "__main__":
    unittest.main()
