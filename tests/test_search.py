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

    def test_flexible_nights(self):
        self.c["nights_max"] = 14
        q = dict(s.queries(self.c, self.today)[0])
        self.assertEqual((q["days_min"], q["days_max"]), (7,14))
        self.assertNotIn("number_of_nights", q)

    def test_rolling_dates(self):
        self.c.update(date_mode="rolling", lead_days=2, horizon_days=30)
        self.assertEqual(s.date_window(self.c,self.today), (date(2026,12,4),date(2027,1,1)))

    def test_filters_fail_closed(self):
        raw={"hotel_name":"Test hotel","country_code":"EG","departure_date":"2027-01-10","return_date":"2027-01-17","origin_airport_code":"OSL","supplier_name":"Supplier","currency":"NOK","total_price":22000,"number_of_nights":7,"url":"https://example.com/offer","rating":5,"features":["pool","gym"]}
        self.c["stars"]=5
        self.assertTrue(s.satisfies_filters(raw,self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"country_code":"ES"},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"features":["pool"]},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"rating":None},self.c,self.today))

    def test_notification_services(self):
        self.c["notify_service"]="mobile_app_a, mobile_app_b, mobile_app_a"
        self.assertEqual(s.notify_services(self.c),["mobile_app_a","mobile_app_b"])
        s.validate(self.c,self.today)

    def test_hotel_identity(self):
        a = {"url":"https://www.restplass.no/hotel/123/280/hotel?offer_id=a", "hotel_name":"Hotel"}
        b = {**a, "url":"https://www.restplass.no/hotel/123/280/hotel?offer_id=b"}
        self.assertEqual(s.hotel_identity(a),s.hotel_identity(b))
        self.assertNotEqual(s.hotel_identity(a),s.hotel_identity({**b,"url":"https://www.restplass.no/hotel/124/280/hotel"}))

    def test_route_cap(self):
        self.c["countries"]="EG, ES, GR"
        with self.assertRaisesRegex(ValueError,"too_many_routes"):
            s.validate(self.c,self.today)

if __name__=="__main__":
    unittest.main()
