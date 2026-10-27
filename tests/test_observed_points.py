"""Tests of personal SAS points fare observations, no SAS network access."""
from __future__ import annotations

from pathlib import Path
import importlib.util
import json
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "observed_points_test", ROOT/"sas_finder/observed_points.py"
)
assert spec and spec.loader
fares=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fares)

URL=("https://www.flysas.com/en/book/flights/?"
"search=RT_TRD-ALC-20270525-20270604_a1c0i0y0"
"&view=upsell&bookingFlow=points"
"&out_class=ECONOMY&out_sub_class=LIGHT"
"&out_flight_number=SK341,SK4675"
"&in_class=ECONOMY&in_sub_class=LIGHT"
"&in_flight_number=SK4676,SK358")


class ObservedFareTests(unittest.TestCase):
    def test_user_example_fare_11210_is_not_15000_bonus(self):
        row=fares.parse_personal_observation(URL, points="11 210")
        self.assertEqual(row["points_per_adult"], 11210)
        self.assertEqual(row["origin"], "TRD")
        self.assertEqual(row["destination"], "ALC")
        self.assertEqual(row["date"], "2027-05-25")
        self.assertEqual(row["flight_numbers"], ["SK341", "SK4675"])
        self.assertEqual(row["fare_family"], "LIGHT")
        self.assertEqual(row["fare_kind"], "regular_points")
        self.assertEqual(row["adults_in_search"], 1)
        self.assertFalse(row["quote_is_live"])
        self.assertNotIn("sas_search_url", row)

    def test_return_leg_not_automatically_priced_as_outbound(self):
        back=fares.parse_personal_observation(
            URL, leg="in", points=21115, fare_kind="regular_points"
        )
        self.assertEqual(back["origin"], "ALC")
        self.assertEqual(back["destination"], "TRD")
        self.assertEqual(back["date"], "2027-06-04")
        self.assertEqual(back["points_per_adult"], 21115)
        self.assertEqual(back["flight_numbers"], ["SK4676","SK358"])

    def test_price_not_present_in_url(self):
        with self.assertRaises(fares.FareObservationError):
            fares.parse_personal_observation(URL, points="")
        with self.assertRaises(fares.FareObservationError):
            fares.parse_personal_observation(URL, points=0)

    def test_invalid_or_private_urls_rejected(self):
        for url in (
            URL.replace("www.flysas.com", "flysas.com.evil.org"),
            URL.replace("https://", "http://"),
            URL.replace("book/flights", "account/profile"),
            URL.replace("SK341", "bad<script>"),
            URL.replace("20270525", "20271354"),
        ):
            with self.assertRaises(fares.FareObservationError, msg=url):
                fares.parse_personal_observation(url, points=11210)

    def test_storage_upsert_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"private"/"observations.json"
            row=fares.parse_personal_observation(URL, points=11210)
            fares.save_observation(row,path)
            newer=fares.parse_personal_observation(URL, points=10999)
            fares.save_observation(newer,path)
            saved=fares.read_observations(path)
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["points_per_adult"],10999)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertNotIn("www.flysas.com",path.read_text())

if __name__=="__main__":
    unittest.main()
