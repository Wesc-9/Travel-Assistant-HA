"""Import exported awardflights CSV data without importing upstream code."""
import tempfile
import unittest
from pathlib import Path
import sys,types
from datetime import date
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)
from custom_components.eurobonus_ha.awardflights_csv import read_export,parse_export,CSVImportError
from custom_components.eurobonus_ha.itineraries import pair_round_trips


class CSVTests(unittest.TestCase):
    def test_csv_awardflight_partner_and_return(self):
        source="""source,departure,arrival,date,booking_class,cabin,available_tickets,points,carriers,operating_carriers,departure_time,arrival_time,duration,segments,stops,timestamp
award,OSL,JFK,2026-11-01,Economy,Economy,2,42000,KL,KL,2026-11-01T09:00,,,,"",""
award,JFK,OSL,2026-11-08,Economy,Economy,2,42000,KL,KL,2026-11-08T09:00,,,,"",""
direct,OSL,JFK,2026-11-02,Economy,Economy,2,30000,SK,SK,2026-11-02T09:00,,,,"",""
"""
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"results.csv"
            f.write_text(source,encoding="utf-8")
            rows=read_export(f)
        base={"cabin":"economy","passengers":2,"program":"partner"}
        outward=parse_export(rows,origins={"OSL"},destinations={"JFK"},
            start=date(2026,11,1),end=date(2026,11,3),**base)
        back=parse_export(rows,origins={"JFK"},destinations={"OSL"},
            start=date(2026,11,7),end=date(2026,11,10),**base)
        self.assertEqual(len(outward),1)
        self.assertEqual(len(back),1)
        x=pair_round_trips(outward,back,4,14)
        self.assertEqual(x[0]["points"],84000)
        self.assertEqual(x[0]["nights"],7)

    def test_malformed_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"results.csv"
            with self.assertRaises(CSVImportError):read_export(f)
            f.write_text("a,b,c\n1,2,3\n")
            with self.assertRaises(CSVImportError):read_export(f)


if __name__=="__main__":unittest.main()
