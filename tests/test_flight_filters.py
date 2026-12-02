import sys,types,unittest
from pathlib import Path
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.flight_filters import metrics,matches,validate
from travel_assistant.offer_analysis import alternatives
from travel_assistant.search import identity

class FlightFiltersTest(unittest.TestCase):
    def test_verified_metrics(self):
        leg={"departure":{"datetime":"2027-02-01T10:00:00+01:00"},"arrival":{"datetime":"2027-02-01T14:30:00+02:00"},"stop_quantity":1,"flight_numbers":["SK123","DY456"]}
        legs=[leg,leg]
        self.assertEqual(metrics(legs),{"stops":1,"duration_minutes":210,"marketing_airlines":["DY","SK"]})
        self.assertTrue(matches({"legs":legs},{"max_stops":1,"max_flight_minutes":240,"airline_include":"SK,DY"}))
        self.assertFalse(matches({"legs":legs},{"max_stops":0}))
        self.assertFalse(matches({"legs":legs},{"airline_exclude":"DY"}))
        self.assertFalse(matches({"legs":[{},{}]},{"max_flight_minutes":240}))
        with self.assertRaises(ValueError):validate({"airline_include":"INVALID"})
    def test_comparable_alternatives(self):
        o={"hotel_key":"a","hotel_name":"Hotel","country_code":"EG","destination_name":"Hurghada","room_type":"Double, breakfast","supplier_name":"Supplier","number_of_nights":7,"origin_airport_code":"TRD","departure_date":"2027-01-10","return_date":"2027-01-17","total_price":20000}
        cheap={**o,"origin_airport_code":"OSL","total_price":18000}
        different={**cheap,"room_type":"Single","total_price":10000}
        self.assertEqual(alternatives([o,cheap,different])[identity(o)]["airport"]["difference_nok"],2000)
