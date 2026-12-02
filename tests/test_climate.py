import sys,types,unittest
from pathlib import Path
from datetime import date,timedelta
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.climate import summarize,period_summary,matches,validate_climate,VARIABLES,cell_for
from travel_assistant.search import DEFAULTS,queries
from travel_assistant.history import scope_key

class ClimateTest(unittest.TestCase):
    def test_period_cross_month(self):
        months={str(m):{"day_c":20 if m==1 else 30,"night_c":15,"sun_hours":8,"precip_mm":2} for m in range(1,13)}
        stats=period_summary(months,{"departure_date":"2027-01-30","return_date":"2027-02-04"},(2021,2025))
        self.assertEqual(stats["day_c"],26)
        self.assertTrue(matches(stats,{"temperature":25,"temperature_max":30,"sun_hours_min":7,"precipitation_max":3}))
        self.assertFalse(matches(stats,{"temperature":27}))
        self.assertFalse(matches(None,{}))
        self.assertIsNone(cell_for({"lat":91,"lon":0}))
    def test_aggregation(self):
        years=(2021,2025)
        start=date(2021,1,1);end=date(2026,1,1)
        n=(end-start).days
        daily={"time":[str(start+timedelta(days=i)) for i in range(n)]}
        for k,value in zip(VARIABLES,[27,18,28800,2]):daily[k]=[value]*n
        payload={"daily":daily,"daily_units":dict(zip(VARIABLES,["°C","°C","s","mm"]))}
        months=summarize(payload,years)
        self.assertEqual(months["2"],{"day_c":27,"night_c":18,"sun_hours":8,"precip_mm":2})
        with self.assertRaises(ValueError):summarize({"daily":daily},years)
    def test_provider_bounds_and_legacy_scope(self):
        c={**DEFAULTS,"start":"2027-01-01","end":"2027-02-01","temperature":25,"temperature_max":32}
        q=dict(queries(c,date(2026,12,2))[0])
        self.assertEqual((q["temp_air_day_min"],q["temp_air_day_max"]),(25,32))
        h={**c,"climate_source":"historical","climate_noncommercial_confirmed":True}
        validate_climate(h)
        self.assertNotIn("temp_air_day_min",dict(queries(h,date(2026,12,2))[0]))
        self.assertNotIn("temp_air_day_max",dict(queries(h,date(2026,12,2))[0]))
        self.assertNotEqual(scope_key(c),scope_key(h))
        with self.assertRaises(ValueError):validate_climate({**h,"climate_noncommercial_confirmed":False})
        with self.assertRaises(ValueError):validate_climate({**c,"temperature_max":20})
        legacy={**c,"temperature_max":0}
        self.assertEqual(scope_key(legacy),scope_key({**legacy,"climate_source":"provider","night_temperature":-99,"sun_hours_min":0,"precipitation_max":-1}))
