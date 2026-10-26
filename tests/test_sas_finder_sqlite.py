"""Contract tests against kcb064/SAS-Award-Finder SQLite v001 schema.

Tables, column names and status values were inspected from the upstream
2026-07-24 migration. This is read-only interoperability, not copied code.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
package=types.ModuleType("custom_components.eurobonus_ha")
package.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",package)
from custom_components.eurobonus_ha.sas_finder_sqlite import (
    read_sas_finder, SASFinderSourceError,
)


NOW=datetime(2026,10,26,20,0,tzinfo=timezone.utc)


class FinderSQLiteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"sas_award_finder.db"
        self.db=sqlite3.connect(self.path)
        self.db.executescript("""
        CREATE TABLE availability_snapshots(
          origin TEXT, destination TEXT, scope TEXT, fetched_at TEXT,
          status TEXT);
        CREATE TABLE award_current(
          origin TEXT, destination TEXT, direction TEXT,
          flight_date TEXT, cabin TEXT, seats INTEGER, is_sas_operated INTEGER,
          last_seen_at TEXT, first_seen_at TEXT);
        """)
        self.insert_scan("TRD","ALC","route",NOW)
        self.insert_flight("TRD","ALC","2026-11-03","AG",2,NOW)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def insert_scan(self,origin,dest,scope,stamp,status="ok"):
        self.db.execute(
            "INSERT INTO availability_snapshots VALUES (?,?,?,?,?)",
            (origin,dest,scope,stamp.isoformat(),status),
        )

    def insert_flight(self,origin,dest,travel,cabin,seats,stamp,is_sas=1,direction="outbound"):
        self.db.execute(
            "INSERT INTO award_current VALUES (?,?,?,?,?,?,?,?,?)",
            (origin,dest,direction,travel,cabin,seats,is_sas,
             stamp.isoformat(),stamp.isoformat())
        )

    def read(self,**changes):
        values={
            "origins":{"TRD"},"destinations":{"ALC"},
            "start":date(2026,10,27),"end":date(2026,11,20),
            "cabin":"economy","passengers":2,"now":NOW,
        }
        values.update(changes)
        return read_sas_finder(self.path,**values)

    def test_reads_real_observed_seats_without_fabricating_price(self):
        rows=self.read()
        self.assertEqual(len(rows),1)
        flight=rows[0]
        self.assertEqual((flight["origin"],flight["destination"]),("TRD","ALC"))
        self.assertEqual(flight["seats"],2)
        self.assertEqual(flight["date"],"2026-11-03")
        self.assertIsNone(flight["points"])
        self.assertIsNone(flight["stops"])
        self.assertFalse(flight["notification_eligible"])
        self.assertFalse(flight["provider_fare_quote_available"])

    def test_outbound_and_multiple_destinations_filter(self):
        self.insert_scan("TRD",None,"network",NOW)
        self.insert_flight("TRD","AGP","2026-11-06","AG",3,NOW)
        self.db.commit()
        rows=self.read(destinations={"ALC","AGP"})
        self.assertEqual({r["destination"] for r in rows},{"ALC","AGP"})

    def test_inbound_is_correctly_reversed_not_misread_as_outbound(self):
        self.insert_flight("TRD","ALC","2026-11-12","AG",3,NOW,
                           direction="inbound")
        self.db.commit()
        outgoing=self.read()
        incoming=self.read(direction="inbound")
        self.assertEqual(len(outgoing),1)
        self.assertEqual(len(incoming),1)
        self.assertEqual(
            (incoming[0]["origin"],incoming[0]["destination"]),
            ("ALC","TRD"),
        )
        self.assertEqual(incoming[0]["upstream_direction"],"inbound")
        self.assertEqual(incoming[0]["date"],"2026-11-12")

    def test_different_source_does_not_create_false_oneway_seat(self):
        self.insert_flight("TRD","ALC","2026-11-12","AG",3,NOW,
                           direction="inbound")
        self.db.commit()
        self.assertEqual(len(self.read(direction="outbound")),1)
        self.assertEqual(len(self.read(direction="inbound")),1)

    def test_seat_count_and_cabin(self):
        self.assertEqual(self.read(passengers=3),[])
        self.assertEqual(self.read(cabin="business"),[])

    def test_old_cache_never_triggers_availability(self):
        stale=NOW-timedelta(days=4)
        self.db.execute("UPDATE availability_snapshots SET fetched_at=?", (stale.isoformat(),))
        self.db.commit()
        with self.assertRaisesRegex(SASFinderSourceError,"48"):
            self.read()

    def test_undiscovered_route_is_not_declared_zero_seats(self):
        with self.assertRaisesRegex(SASFinderSourceError,"nylig skannet"):
            self.read(origins={"OSL"},destinations={"ALC"})

    def test_missing_file(self):
        self.db.close()
        self.path.unlink()
        with self.assertRaisesRegex(SASFinderSourceError,"ingen database"):
            self.read()
        self.db=sqlite3.connect(self.path)

    def test_read_only_does_not_mutate_upstream_database(self):
        original=self.db.execute("SELECT count(*) FROM award_current").fetchone()[0]
        self.read()
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM award_current").fetchone()[0],original)


if __name__=="__main__":
    unittest.main()
