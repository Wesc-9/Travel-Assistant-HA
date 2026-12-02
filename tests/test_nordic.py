import sys,types,unittest
from pathlib import Path
from datetime import date
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.nordic import endpoint,query_market,parse_rates,convert_offers

class NordicTest(unittest.TestCase):
    def test_endpoints(self):
        self.assertEqual(query_market([("orig","ARN")],True),"SE")
        self.assertEqual(query_market([("origin_airport_code","CPH")]),"DK")
        self.assertEqual(query_market([("origin_airport_code","HEL")]),"FI")
        self.assertEqual(query_market([]),"NO")
        self.assertEqual(endpoint("SE",True),("https://www.sistaminuten.se/services/flights/api_search","SEK"))
        with self.assertRaises(ValueError):endpoint("GB")
    def test_rates(self):
        xml='<root><Cube time="2026-12-01"><Cube currency="NOK" rate="11"/><Cube currency="SEK" rate="10"/><Cube currency="DKK" rate="7.5"/></Cube></root>'
        day,rates=parse_rates(xml,date(2026,12,2))
        offers=convert_offers([{"currency":"SEK","total_price":10000,"hotel_key":"original"}],"SE",day,rates["SEK"])
        self.assertEqual(offers[0]["total_price"],11000)
        self.assertEqual(offers[0]["original_price"],10000)
        self.assertEqual(offers[0]["original_currency"],"SEK")
        self.assertNotEqual(offers[0]["hotel_key"],"original")
        with self.assertRaises(ValueError):parse_rates(xml,date(2026,12,10))
