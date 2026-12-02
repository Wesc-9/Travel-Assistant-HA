"""Archive tests independent of a running HA."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from datetime import date,timedelta

pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.archive import Archive, product_key

class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Archive(Path(self.tmp.name)/"prices.sqlite3")
        self.db.initialize()
        self.c={"adults":2,"children":0,"infants":0,"board":"any"}
        self.o={"history_key":"a"*64,"total_price":10000,"hotel_key":"hotel","hotel_name":"Hotel"}
        self.today=date(2026,12,2)
    def record(self,scope,day,price,at="12:00:00"):
        self.db.record(scope,self.c,[{**self.o,"total_price":price}],day,day.isoformat()+"T"+at+"+00:00")
    def test_dedup_and_daily(self):
        self.record("scope1",self.today,10000)
        self.record("scope2",self.today,12000,"13:00:00")
        self.record("scope2",self.today,9000,"14:00:00")
        result=self.db.read("scope1",self.o["history_key"],self.today,7)
        self.assertEqual(result["points"],[["2026-12-02",9000]])
        self.assertEqual(result["highest"],12000)
        self.assertEqual(len(result["intraday"]),3)
        self.assertEqual(self.db.read("scope1","search",self.today,30)["lowest"],10000)
        with self.db.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM daily WHERE key LIKE 'offer:%'").fetchone()[0],1)
        self.assertNotEqual(product_key(self.o,self.c),product_key(self.o,{**self.c,"adults":3}))
    def test_rollup_and_favorite(self):
        old=self.today-timedelta(days=400)
        self.record("scope",old,11000)
        self.db.set_favorites("entry",["hotel"])
        self.record("scope",self.today,9000)
        self.assertEqual(len(self.db.read("scope",self.o["history_key"],self.today,1825)["points"]),2)
        self.assertEqual(len(self.db.read("scope","search",self.today,1825)["weekly_points"]),1)
        self.db.set_favorites("entry",[])
        self.record("scope",self.today+timedelta(days=1),8000)
        self.assertEqual(len(self.db.read("scope",self.o["history_key"],self.today+timedelta(days=1),1825)["weekly_points"]),1)
    def test_custom_retention(self):
        from travel_assistant.archive_policy import validate_policy
        self.db.policy=validate_policy({"daily_days":30,"favorite_daily_days":90,"retention_days":180,"detail_days":3})
        old=self.today-timedelta(days=60)
        self.record("scope",old,11000)
        self.db.set_favorites("entry",["hotel"])
        self.record("scope",self.today,9000)
        self.assertEqual(len(self.db.read("scope","search",self.today,90)["weekly_points"]),1)
        self.assertEqual(len(self.db.read("scope",self.o["history_key"],self.today,90)["points"]),2)
        with self.assertRaises(ValueError):
            validate_policy({"daily_days":365,"retention_days":90})

    def test_extended_policy_keeps_existing_weekly_data_visible(self):
        from travel_assistant.archive_policy import validate_policy
        self.db.policy=validate_policy({"daily_days":30,"favorite_daily_days":90,"retention_days":180})
        self.record("scope",self.today-timedelta(days=60),11000)
        self.record("scope",self.today,9000)
        self.db.policy=validate_policy({})
        self.assertEqual(len(self.db.read("scope","search",self.today,90)["weekly_points"]),1)

    def test_migration_idempotent(self):
        scope="b"*64
        raw={scope+":"+self.o["history_key"]:{"2026-11-30":15000}}
        self.db.migrate("entry",raw,self.today)
        self.db.migrate("entry",raw,self.today)
        self.assertIsNone(self.db.read(scope,self.o["history_key"],self.today,30)["highest"])
        self.record(scope,self.today,10000)
        result=self.db.read(scope,self.o["history_key"],self.today,30)
        self.assertEqual(result["points"],[["2026-11-30",15000],["2026-12-02",10000]])
    def test_comparison_requires_prior_days(self):
        for offset in (3,2,1):
            self.record("scope",self.today-timedelta(days=offset),10000)
        offer={**self.o,"total_price":7500}
        result=self.db.comparisons("new",self.c,[offer],self.today)[offer["history_key"]]
        self.assertEqual(result["discount_percent"],25)
