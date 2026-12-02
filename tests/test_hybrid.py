import sys,types,unittest
from pathlib import Path
from datetime import date
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.search import DEFAULTS,queries
from travel_assistant.hybrid import enabled,schedule,advance

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.c={**DEFAULTS,"origin_countries":"NO","airports":"TRD","countries":"EG","start":"2027-01-01","end":"2027-03-01"}
        self.q=queries(self.c,date(2026,12,2))
    def test_broad_priority_and_rotation(self):
        self.assertTrue(enabled(self.c))
        groups,plan=schedule(self.c,self.q,{})
        self.assertEqual(len(groups["broad"]),1)
        self.assertNotIn("origin_airport_code",dict(groups["broad"][0]))
        self.assertEqual(dict(groups["priority"][0])["origin_airport_code"],"TRD")
        self.assertEqual(len(plan),4)
        visited=set()
        cursor={}
        for _ in range(23):
            groups,plan=schedule(self.c,self.q,cursor)
            visited.update(dict(q)["origin_airport_code"] for k,q in plan if k=="detail")
            cursor=advance(cursor,groups,{"broad":1,"priority":1,"detail":2})
        self.assertEqual(len(visited),46)
    def test_flight_and_market(self):
        c={**self.c,"travel_type":"flight","countries":"","destination_airports":"AGP","watch_mode":"market"}
        q=queries(c,date(2026,12,2))
        groups,plan=schedule(c,q,{})
        self.assertNotIn("orig",dict(groups["broad"][0]))
        self.assertEqual(len(plan),12)
    def test_no_group_unchanged(self):
        self.assertFalse(enabled({**self.c,"origin_countries":""}))
