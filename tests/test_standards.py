"""Official EuroBonus chart vs. cached flight point prices (offline tests)."""
from datetime import date
from pathlib import Path
import sys
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)

from custom_components.eurobonus_ha.standards import published_standard, PARTNER_MAJOR_ZONES, ROWS
from custom_components.eurobonus_ha.mcp import normalize_results


class OfficialStandardTests(unittest.TestCase):
    def test_sas_oneway(self):
        p={"fare_program":"sas","sas_category":"nordic_plus_europe"}
        self.assertEqual(published_standard(p,"economy")["points"],15000)
        self.assertEqual(published_standard(p,"business")["points"],35000)
        self.assertIsNone(published_standard(p,"first")["points"])

    def test_partner_europe_oneway_60_pct(self):
        p={"fare_program":"partner","partner_origin_zone":"europe","partner_destination_zone":"europe"}
        economy=published_standard(p,"economy")
        self.assertEqual(economy["return_points"],40000)
        self.assertEqual(economy["points"],24000)
        self.assertEqual(published_standard(p,"business")["points"],48000)

    def test_partner_europe_to_north_america(self):
        p={"fare_program":"partner","partner_origin_zone":"europe","partner_destination_zone":"north_america"}
        economy=published_standard(p,"economy")
        self.assertEqual(economy["return_points"],70000)
        self.assertEqual(economy["points"],42000)

    def test_full_partner_chart(self):
        self.assertEqual(len(ROWS),9)
        self.assertTrue(all(len(ROWS[zone])==9 for zone in PARTNER_MAJOR_ZONES))

    def test_custom_price(self):
        self.assertEqual(published_standard({"standard_mode":"custom","reference_points":12000},"economy")["points"],12000)

    def test_strict_below_standard_is_separate_from_deal_ceiling(self):
        sample=[{"data":[
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-01",
             "Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":12000},
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-02",
             "Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":15000},
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-03",
             "Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":16000}
        ]}]
        standard=published_standard({"fare_program":"sas","sas_category":"nordic_plus_europe"},"economy")
        kw={"cabin":"economy","passengers":1,"max_points":0,
            "origins":{"OSL"},"destinations":{"BCN"},
            "start":date(2026,11,1),"end":date(2026,11,4),
            "deal_threshold_points":8000,"standards":{"economy":standard}}
        all_rows=normalize_results(sample,**kw)
        self.assertEqual(len(all_rows),3)
        self.assertFalse(all_rows[0]["is_deal"])
        self.assertTrue(all_rows[0]["is_below_standard"])
        self.assertEqual(all_rows[0]["points_below_standard"],3000)
        self.assertEqual(all_rows[0]["percent_below_standard"],20.0)
        below=normalize_results(sample,only_below_standard=True,**kw)
        self.assertEqual(len(below),1)
        self.assertEqual(below[0]["points"],12000)

    def test_no_price_cannot_claim_below_standard(self):
        sample=[{"data":[{"OriginAirport":"OSL","DestinationAirport":"BCN",
            "Date":"2026-11-01","Source":"eurobonus","YAvailable":True,
            "YSeats":2,"YMileageCost":7000}]}]
        result=normalize_results(sample,cabin="economy",passengers=1,max_points=0,
            origins={"OSL"},destinations={"BCN"},
            start=date(2026,11,1),end=date(2026,11,2),
            standards={"economy":{"points":None}},only_below_standard=True)
        self.assertEqual(result,[])


if __name__=="__main__":
    unittest.main()
