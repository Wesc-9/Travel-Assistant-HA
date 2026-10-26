"""Offline regression tests for safe multi-provider itinerary filters."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import importlib.util
import sys
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)

from custom_components.eurobonus_ha.itinerary_details import (
    enrich_itinerary_details, passes_comfort_filters, time_window_matches,
    parse_segments, parse_layovers, merge_provider_matches,
)
from custom_components.eurobonus_ha.itineraries import pair_round_trips
from custom_components.eurobonus_ha.awardflights_csv import parse_export


class DetailsTests(unittest.TestCase):
    def test_parse_genuine_awardflights_segments_and_layovers(self):
        segments=(
            "SK1200|TRD|OSL|2026-11-01T08:00+01:00|2026-11-01T09:00+01:00|60|SK|SK;"
            "SK4700|OSL|ALC|2026-11-01T10:30+01:00|2026-11-01T14:45+01:00|255|SK|SK"
        )
        f=enrich_itinerary_details({
            "origin":"TRD","destination":"ALC","date":"2026-11-01",
            "departure_time":"2026-11-01T08:00+01:00",
            "stops":1,"itinerary_segments":segments,
            "layover_details":"OSL|90","duration_minutes":405,
        })
        self.assertEqual(f["route_via"],["TRD","OSL","ALC"])
        self.assertEqual(f["segments"][0]["flight_number"],"SK1200")
        self.assertEqual(f["longest_layover_minutes"],90)
        self.assertEqual(f["total_duration_minutes"],405)
        self.assertFalse(f["itinerary_verified_as_single_booking"])
        self.assertTrue(passes_comfort_filters(
            f,max_layover_minutes=120,departure_window="morning"))
        self.assertFalse(passes_comfort_filters(
            f,max_layover_minutes=60,departure_window="morning"))
        self.assertFalse(passes_comfort_filters(
            f,max_layover_minutes=120,departure_window="evening"))

    def test_unknown_connection_duration_does_not_pass_limit(self):
        f=enrich_itinerary_details({
            "origin":"TRD","destination":"ALC","stops":1,
            "departure_time":"2026-11-01 09:00",
        })
        self.assertEqual(f["route_via"],["TRD","ALC"])
        self.assertFalse(passes_comfort_filters(
            f,max_layover_minutes=300,departure_window="any"))
        self.assertTrue(passes_comfort_filters(
            f,max_layover_minutes=0,departure_window="any"))

    def test_return_leg_must_match_own_window_and_layover(self):
        out=enrich_itinerary_details({
            "date":"2026-11-01","origin":"TRD","destination":"ALC",
            "points":15000,"cabin":"economy","stops":1,
            "departure_time":"2026-11-01T08:00:00+01:00",
            "layover_details":"OSL|65",
        })
        back=enrich_itinerary_details({
            "date":"2026-11-07","origin":"ALC","destination":"TRD",
            "points":15000,"cabin":"economy","stops":1,
            "departure_time":"2026-11-07T19:00:00+01:00",
            "layover_details":"CPH|310",
        })
        r=pair_round_trips([out],[back],1,10)[0]
        self.assertEqual(r["return_longest_layover_minutes"],310)
        self.assertFalse(passes_comfort_filters(
            r,max_layover_minutes=300,departure_window="any"))
        self.assertFalse(passes_comfort_filters(
            r,max_layover_minutes=480,departure_window="morning"))
        self.assertTrue(passes_comfort_filters(
            r,max_layover_minutes=480,departure_window="any"))

    def test_provider_reconciliation_is_conservative(self):
        base={
            "origin":"TRD","destination":"ALC",
            "date":"2026-11-01","return_date":None,"cabin":"economy",
            "departure_time":"2026-11-01T08:00:00+01:00",
            "flight_number":"SK1200","points":15000,
            "stops":1,
        }
        a={**base,"source":"Seats.aero (cached)","segments":[]}
        b={**base,"source":"awardflights CSV export","segments":[{"origin":"TRD"}]}
        merged=merge_provider_matches([a,b])
        self.assertEqual(len(merged),1)
        self.assertEqual(len(merged[0]["sources"]),2)
        self.assertEqual(merged[0]["segments"],[{"origin":"TRD"}])
        joined=merge_provider_matches([
            {**a,"notification_eligible":False},
            {**b,"notification_eligible":True},
        ])
        self.assertTrue(joined[0]["notification_eligible"])
        changed=merge_provider_matches([a,{**b,"points":17000}])
        self.assertEqual(len(changed),2)
        self.assertTrue(all(row["price_conflict"] for row in changed))
        self.assertFalse(merged[0]["price_conflict"])
        # No flight ID: could be completely different flight at same time.
        weak=merge_provider_matches([
            {**a,"flight_number":None},{**b,"flight_number":None},
        ])
        self.assertEqual(len(weak),2)

    def test_windows_are_local_not_utc_transformed(self):
        self.assertTrue(time_window_matches(
            "2026-11-01T23:05:00+02:00","evening"))
        self.assertFalse(time_window_matches(None,"morning"))
        self.assertTrue(time_window_matches(None,"any"))

    def test_awardflights_csv_uses_segment_data(self):
        row={
            "source":"direct","departure":"TRD","arrival":"ALC",
            "date":"2026-11-01","cabin":"economy",
            "available_tickets":"2","points":"15000","stops":"OSL|75",
            "segments":"SK1200|TRD|OSL|2026-11-01T07:00+01:00|2026-11-01T08:00+01:00|60|SK|SK",
            "departure_time":"2026-11-01T07:00+01:00","duration":"350",
            "arrival_time":"2026-11-01T12:50+01:00",
        }
        rows=parse_export([row],origins={"TRD"},destinations={"ALC"},
            start=date(2026,11,1),end=date(2026,11,3),
            cabin="economy",passengers=1,program="sas",max_stops=1)
        self.assertEqual(len(rows),1)
        f=enrich_itinerary_details(rows[0])
        self.assertEqual(f["longest_layover_minutes"],75)
        self.assertEqual(f["total_duration_minutes"],350)

    def test_atomic_sidecar_import_validation(self):
        script=ROOT/"scripts"/"sync_awardflights.py"
        spec=importlib.util.spec_from_file_location("sync_awardflights",script)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/"scan.csv"
            output=Path(td)/"homeassistant"/"results.csv"
            source.write_text(
                "source,departure,arrival,date,cabin,available_tickets,points\n"
                "direct,TRD,ALC,2026-11-01,economy,2,15000\n",
                encoding="utf-8"
            )
            self.assertEqual(mod.sync(source,output),1)
            self.assertEqual(output.read_bytes(),source.read_bytes())
            source.write_text("not,a,valid,file\n",encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.sync(source,output)
            self.assertIn("direct,TRD",output.read_text())


if __name__=="__main__":
    unittest.main()
