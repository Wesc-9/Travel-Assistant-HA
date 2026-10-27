"""SAS Finder watch window: point references and real upstream watch-store writes.

Only our new pure helpers are imported. Third-party app code is neither
vendored nor used by the unit-test runner.
"""
from __future__ import annotations
from datetime import date
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sas_finder"))
from watch_logic import (
    WatchFormError, create_watches, default_form,
    fare_previews, parse_destinations, validate_watch_form,
)
from fare_catalog import fare_reference_for_route


class MemoryWatches:
    def __init__(self):
        self.entries = []
    def list_all(self):
        return self.entries
    def create(self, **kwargs):
        self.entries.append(SimpleNamespace(**kwargs))
        return len(self.entries)


class WatchCenterTests(unittest.TestCase):
    NOW = date(2026, 10, 27)

    def form(self, **updates):
        result = default_form(self.NOW)
        result.update(updates)
        return result

    def test_trondheim_alicante_standard_economy(self):
        points = fare_previews("TRD", "ALC", "OW", "AG", refs={})
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]["outbound_points"], 15000)
        self.assertEqual(points[0]["total_points"], 15000)
        roundtrip = fare_previews("TRD", "ALC", "RT", "AG", refs={})
        self.assertEqual(roundtrip[0]["return_points"], 15000)
        self.assertEqual(roundtrip[0]["total_points"], 30000)
        self.assertTrue(roundtrip[0]["estimated"])

    def test_several_destinations_same_reference_and_unknown(self):
        rows = fare_previews("TRD", "ALC,AGP,BCN", "RT", "AG", refs={})
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(x["total_points"] == 30000 for x in rows))
        self.assertIsNone(fare_reference_for_route("TRD", "ZZZ", "AG", {}))
        self.assertIsNone(fare_reference_for_route("TRD", "ALC", "AP", {}))
        self.assertEqual(
            fare_reference_for_route("TRD","ALC","AG",{"TRD:ALC:AG":12000}),
            12000,
        )

    def test_price_scope_per_cabin_and_one_way(self):
        rows=fare_previews("TRD","ALC","OW","",refs={})
        self.assertEqual(len(rows),3)
        self.assertEqual(next(r["total_points"] for r in rows if r["cabin"]=="AG"),15000)
        self.assertEqual(next(r["total_points"] for r in rows if r["cabin"]=="AB"),35000)

    def test_defaults_include_real_return_window(self):
        form=self.form()
        result=validate_watch_form(form,self.NOW)
        self.assertEqual(result["trip_type"],"RT")
        self.assertIsNotNone(result["return_from"])
        self.assertIsNotNone(result["return_to"])
        self.assertGreaterEqual(result["return_from"],result["date_from"])

    def test_missing_return_dates_rejected_before_saving(self):
        with self.assertRaisesRegex(WatchFormError,"Retur"):
            validate_watch_form(
                self.form(return_from="",return_to=""),self.NOW
            )
        one_way=validate_watch_form(
            self.form(trip_type="OW",return_from="",return_to=""),self.NOW
        )
        self.assertIsNone(one_way["return_from"])

    def test_invalid_origin_and_self_route_rejected(self):
        for dests in ("TRD", "ALC,TRD", "../tmp", "ABC1"):
            with self.subTest(dests=dests):
                with self.assertRaises(WatchFormError):
                    parse_destinations(dests,"TRD")

    def test_bulk_add_creates_individual_real_watches_without_duplicates(self):
        store=MemoryWatches()
        config=validate_watch_form(
            self.form(destinations="ALC, AGP, BCN",cabin="AG"),self.NOW
        )
        self.assertEqual(create_watches(store,config),[1,2,3])
        self.assertEqual([w.destination for w in store.entries],
                         ["ALC","AGP","BCN"])
        self.assertTrue(all(w.origin=="TRD" and w.trip_type=="RT" for w in store.entries))
        self.assertEqual(create_watches(store,config),[])
        self.assertEqual(len(store.entries),3)

    def test_voucher_requires_return_and_two_seats(self):
        with self.assertRaises(WatchFormError):
            validate_watch_form(
                self.form(trip_type="OW",voucher_mode="1"),self.NOW
            )
        result=validate_watch_form(self.form(voucher_mode="1"),self.NOW)
        self.assertTrue(result["voucher_mode"])
        self.assertEqual(result["min_seats"],2)

    def test_bad_ranges_and_excess_airports(self):
        with self.assertRaises(WatchFormError):
            validate_watch_form(
                self.form(date_to="2026-01-01"),self.NOW
            )
        with self.assertRaises(WatchFormError):
            validate_watch_form(
                self.form(min_stay_days="12",max_stay_days="3"),self.NOW
            )
        with self.assertRaises(WatchFormError):
            parse_destinations("ALC,AGP,BCN,MAD,PMI,LHR,JFK","TRD")


if __name__=="__main__":
    unittest.main()
