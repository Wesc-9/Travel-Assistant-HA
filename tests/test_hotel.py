import sys
import types
import unittest
from pathlib import Path
from datetime import date
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.hotel import hotel_queries,parse_hotels,validate_hotel,distance_km
from travel_assistant.search import DEFAULTS,matching,identity
from travel_assistant.history import scope_key
from travel_assistant.archive import product_key

class HotelTest(unittest.TestCase):
    def setUp(self):
        self.c={**DEFAULTS,"travel_type":"hotel","date_mode":"exact","start":"2027-02-01","end":"2027-02-08","destination":"Tenerife","hotel_api_key":"fake","hotel_storage_confirmed":True,"interval":1440,"stars":4,"features":["pool"],"hotel_children_ages":"5"}
        self.today=date(2026,12,2)
        validate_hotel(self.c,self.today)
        self.q=dict(hotel_queries(self.c,self.today)[0])
        self.raw={"type":"hotel","name":"Test hotel","property_token":"test","extracted_hotel_class":5,"overall_rating":4.5,"amenities":["Pool"],"total_rate":{"extracted_after_taxes_fees":7000.2}}
    def payload(self,raw):
        return {"search_metadata":{"status":"Success"},"search_parameters":self.q,"properties":[raw]}
    def test_price_and_filters(self):
        o=parse_hotels(self.payload(self.raw),self.q,self.c)[0]
        self.assertEqual(o["total_price"],7001)
        self.assertTrue(matching(o,self.c))
        self.assertEqual(parse_hotels(self.payload({**self.raw,"amenities":[]}),self.q,self.c),[])
        unknown=parse_hotels(self.payload({**self.raw,"total_rate":{"extracted_lowest":5000}}),self.q,self.c)[0]
        self.assertEqual(unknown["total_price"],5000)
        self.assertEqual(unknown["tax_status"],"taxes_unverified")
        self.assertFalse(matching(unknown,self.c))
        self.assertNotEqual(identity(o),identity(unknown))
        stats={}
        observed=parse_hotels(self.payload({**self.raw,"total_rate":{"extracted_display_price":4000}}),self.q,self.c,stats)[0]
        self.assertEqual(observed["total_price"],4000)
        self.assertEqual(stats["unverified"],1)
        pre=parse_hotels(self.payload({**self.raw,"total_rate":{"extracted_before_taxes_fees":3500,"extracted_display_price":4000}}),self.q,self.c)[0]
        self.assertEqual(pre["tax_status"],"taxes_excluded")
        self.assertEqual(pre["total_price"],3500)
        self.assertFalse(matching(pre,self.c))
        rejected={}
        self.assertEqual(parse_hotels(self.payload({**self.raw,"extracted_hotel_class":3}),self.q,self.c,rejected),[])
        self.assertEqual(rejected["filtered_stars"],1)
        self.assertEqual(self.q["q"],"Hotels in Tenerife")
        self.assertEqual(parse_hotels(self.payload({**self.raw,"total_rate":{},"rate_per_night":{"extracted_lowest":500}}),self.q,self.c),[])
        self.assertNotIn("api_key",self.q)
        self.assertEqual(scope_key(self.c),scope_key({**self.c,"hotel_api_key":"changed"}))
        o["history_key"]=identity(o)
        self.assertNotEqual(product_key(o,self.c),product_key(o,{**self.c,"hotel_children_ages":"10"}))
    def test_wrong_currency(self):
        p=self.payload(self.raw);p["search_parameters"]={**self.q,"currency":"USD"}
        with self.assertRaises(ValueError):parse_hotels(p,self.q,self.c)

    def test_sales_markets(self):
        from travel_assistant.hotel import market_observations,markets
        c={**self.c,"hotel_markets":["se","uk"]}
        qs=[dict(q) for q in hotel_queries(c,self.today)]
        self.assertEqual([q["gl"] for q in qs],["no","se","uk"])
        self.assertEqual(qs[1]["geo_search"],"true")
        self.assertTrue(all(q["currency"]=="NOK" for q in qs))
        a=parse_hotels(self.payload(self.raw),self.q,self.c)[0]
        payload=self.payload({**self.raw,"total_rate":{"extracted_after_taxes_fees":6000}})
        payload["search_parameters"]=qs[1]
        b=parse_hotels(payload,qs[1],c)[0]
        self.assertEqual(a["hotel_key"],b["hotel_key"])
        self.assertNotEqual(identity(a),identity(b))
        market_observations([a,b])
        self.assertEqual(a["market_prices"][0],{"market":"se","price":6000})
        self.assertEqual(scope_key(c),scope_key(self.c))
        with self.assertRaises(ValueError):parse_hotels(payload,qs[0],c)
        self.assertEqual(len(markets({"hotel_markets":["se","dk","fi","de","uk"]})),6)
        with self.assertRaises(ValueError):markets({"hotel_markets":["xx"]})

    def test_flexible_and_undated(self):
        from travel_assistant.hotel import hotel_stays,hotel_batch_size,hotel_access,MARKETS
        from travel_assistant.search import within_dates
        c={**self.c,"date_mode":"flex","hotel_flex_days":3,"nights":2,"nights_max":4,"hotel_markets":list(MARKETS)}
        validate_hotel(c,self.today)
        stays=hotel_stays(c,self.today)
        self.assertEqual(len(stays),21)
        self.assertEqual(str(stays[0][0]),"2027-01-29")
        self.assertEqual(str(stays[-1][0]),"2027-02-04")
        self.assertEqual(len(hotel_queries(c,self.today)),21*13)
        self.assertEqual(hotel_batch_size(c),4)
        self.assertEqual(hotel_batch_size({**c,"hotel_queries_per_run":6}),6)
        self.assertEqual(scope_key(c),scope_key({**c,"hotel_queries_per_run":6}))
        with self.assertRaises(ValueError):validate_hotel({**c,"hotel_queries_per_run":11},self.today)
        for a,b in stays:
            self.assertTrue(within_dates({"departure_date":str(a),"return_date":str(b),"number_of_nights":(b-a).days},c,self.today))
        self.assertEqual(hotel_access(self.c,{"hotel_api_key":"new","hotel_storage_confirmed":True})["hotel_api_key"],"new")
        self.assertEqual(hotel_access(self.c,{"hotel_api_key":"unconfirmed"})["hotel_api_key"],"fake")
        undated={**c,"date_mode":"none"}
        validate_hotel(undated,self.today)
        self.assertEqual(hotel_stays(undated,self.today)[0][0],self.today)
        fixed={**c,"date_mode":"fixed","departure_end":"2027-02-03"}
        validate_hotel(fixed,self.today)
        self.assertTrue(all(str(a)<="2027-02-03" for a,b in hotel_stays(fixed,self.today)))
