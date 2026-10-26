"""Deterministic tests, requiring only Python standard library."""
import sys,types,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)
from custom_components.eurobonus_ha.airports import fare_reference
from custom_components.eurobonus_ha.costs import partner_booking_fee_nok,price_breakdown
from custom_components.eurobonus_ha.itineraries import pair_round_trips
from custom_components.eurobonus_ha.history import update_history

class Features(unittest.TestCase):
    def test_auto_reference_sas_and_partner(self):
        x=fare_reference({"fare_program":"sas","auto_zone":True},"OSL","BCN","economy")
        self.assertEqual(x["points"],15000)
        x=fare_reference({"fare_program":"partner","auto_zone":True},"OSL","JFK","economy")
        self.assertEqual(x["points"],42000)
        self.assertIsNone(fare_reference({"fare_program":"sas","auto_zone":True},"ZZZ","BCN","economy")["points"])

    def test_trondheim_alicante_economy_standard_is_15000(self):
        price=fare_reference({"fare_program":"sas","auto_zone":True},
                             "TRD","ALC","economy")
        self.assertEqual(price["points"], 15000)
        self.assertEqual(price["fare_program"], "sas")

    def test_manual_override(self):
        p={"fare_program":"sas","auto_zone":False,"sas_category":"nordic_plus"}
        self.assertEqual(fare_reference(p,"ZZZ","YYY","economy")["points"],10000)

    def test_partner_domestic_special_zone(self):
        ref=fare_reference({"fare_program":"partner","auto_zone":True},
                           "OSL","TRD","economy")
        self.assertEqual(ref["return_points"],20000)
        self.assertEqual(ref["points"],12000)

    def test_booking_fee_tiers(self):
        self.assertEqual(partner_booking_fee_nok("OSL","BCN","economy"),250)
        self.assertEqual(partner_booking_fee_nok("OSL","JFK","business"),950)
        self.assertEqual(partner_booking_fee_nok("OSL","JFK","economy"),450)
        self.assertIsNone(partner_booking_fee_nok("ZZZ","JFK","economy"))

    def test_voucher_and_taxes(self):
        c=price_breakdown(points_per_person=30000,passengers=2,voucher=True,
                          program="partner",origin="OSL",destination="JFK",
                          cabin="economy",taxes_nok_per_person=1000)
        self.assertEqual(c["total_points"],30000)
        self.assertEqual(c["booking_fee_nok_total"],900)
        self.assertEqual(c["estimated_total_cash_nok"],2900)
        self.assertIsNone(price_breakdown(points_per_person=30000,passengers=2,
            voucher=True,program="sas",origin="OSL",destination="BCN",
            cabin="economy")["estimated_total_cash_nok"])

    def test_round_trip(self):
        outward=[dict(date="2026-11-01",origin="OSL",destination="BCN",points=10000,cabin="economy")]
        back=[dict(date="2026-11-06",origin="BCN",destination="OSL",points=12000,cabin="economy")]
        x=pair_round_trips(outward,back,3,7)
        self.assertEqual(x[0]["points"],22000)
        self.assertEqual(x[0]["nights"],5)
        self.assertEqual(pair_round_trips(outward,back,6,9),[])

    def test_history_price_drop(self):
        initial=[{"points":15000,"date":"2026-11-01"}]
        state,new,drops=update_history({},initial,lambda x:x["date"])
        self.assertEqual(len(new),1)
        state,new,drops=update_history(state,[{"points":8000,"date":"2026-11-01"}],lambda x:x["date"])
        self.assertEqual(len(new),0)
        self.assertEqual(drops[0]["price_drop_points"],7000)
        self.assertEqual(state["2026-11-01"]["lowest_points"],8000)

if __name__=="__main__":unittest.main()
