import importlib.util
from datetime import date
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("search", Path(__file__).resolve().parents[1] / "custom_components/travel_assistant/search.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

class SearchTests(unittest.TestCase):
    def setUp(self):
        self.c = {**s.DEFAULTS, "start":"2027-01-01", "end":"2027-02-28", "airports":"OSL, TRD", "countries":"EG", "features":["pool","gym"]}
        self.today = date(2026,12,2)

    def test_query(self):
        s.validate(self.c,self.today)
        q=s.queries(self.c,self.today)
        self.assertEqual(len(q),2)
        self.assertIn(("country_iso","EG"),q[0])
        self.assertIn(("features","gym"),q[0])
        self.assertNotIn("max_price",dict(q[0]))
        self.assertEqual(dict(q[1])["origin_airport_code"],"TRD")

    def test_budget(self):
        self.c["budget_mode"]="per_person"
        self.assertEqual(s.total_budget(self.c),50000)

    def test_expired(self):
        self.assertEqual(s.queries(self.c,date(2027,3,1)),[])

    def test_bad_response(self):
        for payload in ({}, {"results":[{"currency":"EUR","total_price":3}]}):
            with self.assertRaises(ValueError):
                s.parse(payload)
        self.assertEqual(s.parse({"results":[]}),[])

    def test_valid_offer(self):
        raw={"hotel_name":"Test hotel","departure_date":"2027-01-10T00:00:00Z","return_date":"2027-01-17T00:00:00Z","origin_airport_code":"OSL","supplier_name":"Test supplier","currency":"NOK","total_price":22000,"number_of_nights":7,"url":"https://example.com/offer"}
        o=s.parse({"results":[raw]})[0]
        self.assertTrue(s.within_dates(o,self.c,self.today))
        self.assertTrue(s.matching(o,self.c))
        self.assertEqual(s.identity(o),s.identity({**o,"total_price":20000}))

    def test_route_cap(self):
        self.c["countries"]="EG, ES, GR"
        with self.assertRaisesRegex(ValueError,"too_many_routes"):
            s.validate(self.c,self.today)

if __name__=="__main__":
    unittest.main()
