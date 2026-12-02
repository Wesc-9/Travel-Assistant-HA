import importlib.util
from datetime import date
from pathlib import Path
import unittest
import sys
import types

# Load pure provider modules without requiring Home Assistant.
pkg = types.ModuleType("travel_assistant")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/travel_assistant")]
sys.modules["travel_assistant"] = pkg

spec = importlib.util.spec_from_file_location("travel_assistant.search", Path(__file__).resolve().parents[1] / "custom_components/travel_assistant/search.py")
s = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = s
spec.loader.exec_module(s)
from travel_assistant.flight import parse_flights
from travel_assistant.history import PriceHistory,scope_key,stats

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

    def test_exact_date_duration_is_derived(self):
        self.c.update(date_mode="exact",start="2027-01-01",end="2027-01-15")
        s.validate(self.c,self.today)
        q=dict(s.queries(self.c,self.today)[0])
        self.assertEqual(q["number_of_nights"],14)
        self.assertIn("depart_date_exact",q)
        self.assertIn("return_date_exact",q)
        self.assertEqual(s.queries(self.c,date(2027,1,2)),[])

    def test_rolling_departure(self):
        self.c.update(date_mode="rolling_departure",horizon_days=3,nights=7)
        s.validate(self.c,self.today)
        self.assertEqual(s.latest_departure(self.c,self.today),date(2026,12,5))
        self.assertEqual(s.date_window(self.c,self.today)[1],date(2026,12,12))

    def test_flight_adapter(self):
        self.c.update(travel_type="flight",countries="",destination_airports="AGP",checked_bag=2,direct=True)
        q=dict(s.queries(self.c,self.today)[0])
        self.assertEqual((q["orig"],q["dest"],q["checked_bag"]),("OSL","AGP",2))
        self.assertNotIn("features",q)
        def leg(a,b,d):
            return {"departure":{"airport_code":a,"datetime":d},"arrival":{"airport_code":b,"datetime":d},"stop_quantity":0}
        raw={"supplier":"Test","total_price":{"amount":7000,"currency_code":"NOK"},"origin_destinations":[leg("OSL","AGP","2027-01-10"),leg("AGP","OSL","2027-01-17")],"trip_duration_nights":7,"url":"https://example.com/offer","baggage":{"checked_bags":2,"carryon_bags":0,"fee_amount":500,"included_in_total_price":True}}
        offer=parse_flights({"offers":[raw]})[0]
        self.assertTrue(s.satisfies_filters(offer,self.c,self.today))
        self.assertFalse(s.satisfies_filters({**offer,"baggage":None},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**offer,"baggage":{**offer["baggage"],"included_in_total_price":False}},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**offer,"baggage":{**offer["baggage"],"checked_bags":1}},self.c,self.today))
        self.assertEqual(s.identity(offer),s.identity({**offer,"baggage":{**offer["baggage"],"fee_amount":900}}))
        self.assertEqual(parse_flights({"offers":[]}),[])
        with self.assertRaises(ValueError):
            parse_flights({"offers":[{**raw,"total_price":{"amount":7000,"currency_code":"EUR"}}]})

    def test_per_night(self):
        self.c.update(budget_mode="per_night",budget=1000)
        self.assertTrue(s.matching({"total_price":7000,"number_of_nights":7},self.c))
        self.assertFalse(s.matching({"total_price":7001,"number_of_nights":7},self.c))

    def test_history(self):
        h=PriceHistory()
        scope=scope_key(self.c)
        for day,price in [(date(2026,11,29),10000),(date(2026,11,30),12000),(date(2026,12,1),11000)]:
            h.record(scope,{"a":price},day)
        self.assertTrue(h.qualifies(scope,"a",self.today,8000,20))
        self.assertFalse(h.qualifies(scope,"missing",self.today,8000,20))
        self.assertEqual(scope_key({**self.c,"budget":1}),scope)
        self.assertNotEqual(scope_key({**self.c,"adults":3}),scope)
        h.record(scope,{"a":8000},self.today)
        h.record(scope,{"a":9000},self.today)
        self.assertEqual(stats(h.get(scope,"a",self.today,30))["lowest"],8000)
        self.assertEqual(len(h.get(scope,"search",self.today,30)),4)
        self.assertEqual(h.compare(scope,"a",self.today,8000)["median"],11000)

    def test_favorite_filter(self):
        from travel_assistant.favorites import favorite_watch
        key="a"*64
        c=favorite_watch(self.c,{"hotel_name":"Test hotel","country_code":"EG"},key,12000,"total",15,self.today)
        self.assertEqual(c["budget"],12000)
        self.assertEqual(c["watch_mode"],"alert")
        self.assertEqual(c["airports"],self.c["airports"])
        self.assertEqual(c["favorite_hotel_key"],key)
        raw={"hotel_key":key,"hotel_name":"Test hotel","country_code":"EG","departure_date":"2027-01-10","return_date":"2027-01-17","origin_airport_code":"OSL","supplier_name":"Supplier","currency":"NOK","total_price":10000,"number_of_nights":7,"features":["pool","gym"]}
        self.assertTrue(s.satisfies_filters(raw,c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"hotel_key":"b"*64},c,self.today))

    def test_package_pagination(self):
        self.c["package_pages"]=3
        s.validate(self.c,self.today)
        qs=s.queries(self.c,self.today)
        self.assertEqual(len(qs),6)
        self.assertEqual([dict(q).get("pg",0) for q in qs],[0,1,2,0,1,2])
        self.assertNotEqual(scope_key(self.c),scope_key({**self.c,"package_pages":1}))
        self.c["countries"]="EG,ES,GR,PT,IT"
        with self.assertRaisesRegex(ValueError,"too_many_pages"):
            s.validate(self.c,self.today)

    def test_country_groups(self):
        from travel_assistant.locations import origin_airports,flight_destinations,canonical_codes
        c={**self.c,"origin_countries":"NO","airports":"OSL,CPH","countries":"MV,SC","travel_type":"flight","destination_airports":""}
        self.assertEqual(len(origin_airports(c)),48)
        self.assertIn("TRD",origin_airports(c))
        self.assertIn("VRY",origin_airports(c))
        self.assertEqual(len(flight_destinations(c)),4)
        s.validate(c,self.today)
        self.assertEqual(len(s.queries(c,self.today)),192)
        self.assertEqual(canonical_codes(["osl","TRD, BGO","OSL"]),"OSL,TRD,BGO")
        with self.assertRaisesRegex(ValueError,"airport_country_conflict"):
            s.validate({**c,"destination_airports":"JFK"},self.today)
        self.assertEqual(flight_destinations({**c,"countries":"","destination_airports":"ZZZ"}),["ZZZ"])

    def test_temperature_range(self):
        self.c.update(temperature=25,temperature_max=32,water_temperature=23)
        s.validate(self.c,self.today)
        q=dict(s.queries(self.c,self.today)[0])
        self.assertEqual((q["temp_air_day_min"],q["temp_air_day_max"],q["temp_water"]),(25,32,23))
        with self.assertRaises(ValueError):
            s.validate({**self.c,"temperature_max":20},self.today)
        raw={"hotel_name":"Test hotel","country_code":"EG","departure_date":"2027-01-10","return_date":"2027-01-17","origin_airport_code":"OSL","number_of_nights":7,"features":["pool","gym"],"temp_air_day":27,"temp_water":24}
        self.assertTrue(s.satisfies_filters(raw,self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"temp_air_day":33},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"temp_air_day":None},self.c,self.today))
        self.assertFalse(s.satisfies_filters({**raw,"temp_water":22},self.c,self.today))

    def test_route_cap(self):
        self.c["countries"]="EG, ES, GR, PT, IT, FR, DE"
        with self.assertRaisesRegex(ValueError,"too_many_routes"):
            s.validate(self.c,self.today)

    def test_explicit_budget_person_count(self):
        c={**self.c,"adults":2,"children":0,"infants":0,"budget":9000,"budget_mode":"per_person"}
        self.assertEqual(s.total_budget(c),18000)
        self.assertEqual(s.total_budget({**c,"children":2}),36000)
        self.assertEqual(s.total_budget({**c,"children":2,"budget_persons":2}),18000)
        self.assertEqual(scope_key(c),scope_key({**c,"budget_persons":2}))
        with self.assertRaisesRegex(ValueError,"invalid_budget_persons"):
            s.validate({**c,"budget_persons":3},self.today)
        with self.assertRaisesRegex(ValueError,"unsupported_origin_market"):
            s.validate({**c,"airports":"LHR"},self.today)

if __name__=="__main__":
    unittest.main()
