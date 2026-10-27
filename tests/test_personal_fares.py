"""Tests of read-only integration with manually observed points fares."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import json
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "personal_fares_test",ROOT/"custom_components/eurobonus_ha/personal_fares.py"
)
assert spec and spec.loader
source=importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


class PersonalFareTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"observations.json"
        self.now=datetime(2026,10,27,10,0,tzinfo=timezone.utc)
        self.example={
            "schema_version":1,
            "observations":[{
                "origin":"TRD","destination":"ALC","date":"2027-05-25",
                "direction":"out","cabin":"economy","fare_kind":"regular_points",
                "fare_family":"LIGHT","flight_numbers":["SK341","SK4675"],
                "points_per_adult":11210,"adults_in_search":1,
                "observed_at":self.now.isoformat(),
            }],
        }

    def _write(self):
        self.path.write_text(json.dumps(self.example))

    def _read(self,**kwargs):
        return source.read_personal_fares(
            self.path,origins={"TRD"},destinations={"ALC"},
            start=date(2027,5,1),end=date(2027,6,1),
            cabin="economy",passengers=1,now=self.now,**kwargs
        )

    def test_exact_user_offer_without_claiming_live(self):
        self._write()
        found=self._read()
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["points_per_adult"],11210)
        self.assertEqual(found[0]["fare_kind"],"regular_points")
        self.assertTrue(found[0]["observation_recent"])
        self.assertFalse(found[0]["bookability_confirmed"])
        self.assertFalse(found[0]["is_automatic_quote"])

    def test_budget_selection_accepts_exact_fare(self):
        self._write()
        self.assertEqual(len(self._read(maximum_points=12000)),1)
        self.assertEqual(len(self._read(maximum_points=11000)),0)
        self.assertEqual(len(self._read(minimum_points=15000)),0)

    def test_different_passenger_count_is_not_same_quote(self):
        self._write()
        self.assertEqual(source.read_personal_fares(
            self.path,origins={"TRD"},destinations={"ALC"},
            start=date(2027,5,1),end=date(2027,6,1),
            cabin="economy",passengers=2,now=self.now
        ),[])

    def test_obsolete_observation_labeled_historical(self):
        self.example["observations"][0]["observed_at"]=(
            self.now-timedelta(days=5)).isoformat()
        self._write()
        self.assertFalse(self._read()[0]["observation_recent"])

    def test_missing_file_not_error(self):
        self.assertEqual(self._read(),[])

if __name__=="__main__":
    unittest.main()
