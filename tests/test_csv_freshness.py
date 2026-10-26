"""Real upstream timestamps must be fresh before award alerts are trusted."""
from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import importlib.util
import os
import sys
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)

from custom_components.eurobonus_ha.awardflights_csv import (
    read_export, parse_export, CSVImportError,
)

NOW=datetime(2026,10,26,19,0,0,tzinfo=timezone.utc)
HEADER="source,departure,arrival,date,cabin,available_tickets,points,timestamp\n"


def record(timestamp: str|None) -> dict:
    return {
        "source":"direct","departure":"TRD","arrival":"ALC",
        "date":"2026-11-01","cabin":"economy",
        "available_tickets":"2","points":"15000","stops":"",
        "timestamp":timestamp,
    }


def convert(rows:list[dict]) -> list[dict]:
    return parse_export(rows,origins={"TRD"},destinations={"ALC"},
        start=date(2026,10,26),end=date(2026,11,10),
        cabin="economy",passengers=1,program="sas",
        max_stops=1,now=NOW)


class CsvFreshnessTests(unittest.TestCase):
    def test_upstream_per_row_timestamp_is_respected_even_when_file_is_new(self):
        fresh=record((NOW-timedelta(hours=3)).isoformat())
        stale=record((NOW-timedelta(days=5)).isoformat())
        self.assertEqual(len(convert([stale])),0)
        observed=convert([fresh])
        self.assertEqual(len(observed),1)
        self.assertTrue(observed[0]["notification_eligible"])
        self.assertEqual(observed[0]["observation_freshness"],"fresh")

    def test_timestamp_missing_is_visible_but_never_notified(self):
        row=record(None)
        result=convert([row])
        self.assertEqual(len(result),1)
        self.assertIsNone(result[0]["source_observed_at"])
        self.assertFalse(result[0]["notification_eligible"])
        self.assertEqual(result[0]["observation_freshness"],"unverified")

    def test_invalid_and_future_timestamps_are_rejected(self):
        self.assertEqual(convert([record("banana")]),[])
        self.assertEqual(convert([record((NOW+timedelta(hours=2)).isoformat())]),[])

    def test_age_boundary(self):
        accepted=convert([record((NOW-timedelta(hours=47)).isoformat())])
        self.assertEqual(len(accepted),1)
        rejected=convert([record((NOW-timedelta(hours=49)).isoformat())])
        self.assertEqual(rejected,[])

    def test_file_old_or_future_mtime_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"results.csv"
            path.write_text(HEADER+"direct,TRD,ALC,2026-11-01,economy,2,15000,\n")
            os.utime(path,(NOW.timestamp()-72*3600,)*2)
            with self.assertRaisesRegex(CSVImportError,"stale"):
                read_export(path,now=NOW)
            os.utime(path,(NOW.timestamp()+3600,)*2)
            with self.assertRaisesRegex(CSVImportError,"future"):
                read_export(path,now=NOW)
            os.utime(path,(NOW.timestamp()-3600,)*2)
            self.assertEqual(len(read_export(path,now=NOW)),1)

    def test_atomic_copy_retains_source_mtime_and_cannot_rejuvenate_old_export(self):
        spec=importlib.util.spec_from_file_location(
            "sync_awardflights",ROOT/"scripts"/"sync_awardflights.py"
        )
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"upstream.csv"
            dst=Path(tmp)/"homeassistant"/"results.csv"
            src.write_text(HEADER+"direct,TRD,ALC,2026-11-01,economy,2,15000,\n")
            old=NOW.timestamp()-72*3600
            os.utime(src,(old,old))
            module.sync(src,dst)
            self.assertAlmostEqual(dst.stat().st_mtime,old,delta=1)
            with self.assertRaisesRegex(CSVImportError,"stale"):
                read_export(dst,now=NOW)


if __name__=="__main__":
    unittest.main()
