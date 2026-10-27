"""No-network contract tests for the Finder-app SkyTeam snapshot exporter."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import asyncio
import importlib.util
import json
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "skyteam_export_test", ROOT / "sas_finder/skyteam_export.py"
)
assert spec and spec.loader
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class FakeSkyTeam:
    def __init__(self, seats=2, carriers=("KL",)):
        self.calls = []
        self.seats = seats
        self.carriers = carriers

    async def search(self, **params):
        self.calls.append(params)
        row = SimpleNamespace(
            origin=params["origins"][0],
            destination=params["destinations"][0],
            date=date.today().isoformat(),
            cabin="AG", seats=self.seats,
            airlines=self.carriers,
            direct=False, source="flyingblue",
        )
        return SimpleNamespace(rows=[row], truncated=False)


class SkyTeamExportTests(unittest.IsolatedAsyncioTestCase):
    async def test_unconfigured_never_says_no_seats(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"cache.json"
            with patch.dict("os.environ", {"AF_HA_SKYTEAM_ENABLED":"true"}, clear=True):
                snapshot=await exporter.export_skyteam(
                    SimpleNamespace(skyteam=None), path=target
                )
            self.assertEqual(snapshot["scan_status"], "not_configured")
            self.assertEqual(snapshot["rows"], [])
            self.assertIn("API", snapshot["message"])

    async def test_two_directions_and_partner_only(self):
        fake = FakeSkyTeam()
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"cache.json"
            env={
                "AF_HA_SKYTEAM_ENABLED":"true",
                "AF_HA_ROUTE_PAIRS":"TRD:ALC",
                "AF_HA_SKYTEAM_HORIZON_DAYS":"30",
            }
            with patch.dict("os.environ", env, clear=True):
                snapshot=await exporter.export_skyteam(
                    SimpleNamespace(skyteam=fake), path=target
                )
            self.assertEqual(snapshot["scan_status"], "ok")
            self.assertEqual(snapshot["routes_checked"], ["ALC:TRD", "TRD:ALC"])
            self.assertEqual(len(snapshot["rows"]), 2)
            self.assertEqual(len(fake.calls), 2)
            self.assertNotIn("mileage_cost", json.dumps(snapshot))
            self.assertEqual(json.loads(target.read_text()), snapshot)

    async def test_sas_metal_and_unknown_count_never_partner(self):
        for seats, carriers in ((3, ("SK",)), (0, ("AF",))):
            fake=FakeSkyTeam(seats=seats, carriers=carriers)
            with tempfile.TemporaryDirectory() as folder:
                with patch.dict("os.environ", {
                    "AF_HA_SKYTEAM_ENABLED":"true",
                    "AF_HA_ROUTE_PAIRS":"TRD:ALC",
                }, clear=True):
                    snapshot=await exporter.export_skyteam(
                        SimpleNamespace(skyteam=fake),
                        path=Path(folder)/"skyteam.json",
                    )
                self.assertEqual(snapshot["scan_status"], "ok")
                self.assertEqual(snapshot["rows"], [])

    async def test_failed_scan_does_not_claim_zero_availability(self):
        class Broken:
            async def search(self, **params):
                raise RuntimeError("Provider failure")
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict("os.environ", {
                "AF_HA_SKYTEAM_ENABLED":"true",
                "AF_HA_ROUTE_PAIRS":"TRD:ALC",
            }, clear=True):
                snapshot=await exporter.export_skyteam(
                    SimpleNamespace(skyteam=Broken()),
                    path=Path(folder)/"skyteam.json",
                )
            self.assertEqual(snapshot["scan_status"], "error")
            self.assertEqual(snapshot["routes_checked"], [])
            self.assertTrue(snapshot["errors"])


if __name__ == "__main__":
    unittest.main()
