"""Connection-count filtering is honored by all EuroBonus search providers."""
from datetime import date
from pathlib import Path
import sys, types, unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
package=types.ModuleType("custom_components.eurobonus_ha")
package.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",package)
from custom_components.eurobonus_ha.mcp import _build_arguments,normalize_results
from custom_components.eurobonus_ha.awardflights_csv import parse_export
from custom_components.eurobonus_ha.itineraries import pair_round_trips

SCHEMA={"properties":{
    "origins":{"type":"array"},"destinations":{"type":"array"},
    "start_date":{"type":"string"},"end_date":{"type":"string"},
    "max_stops":{"type":"integer"},"only_direct":{"type":"boolean"},
    "programs":{"type":"array"}
},"required":["origins","destinations","start_date","end_date"]}

def flight(day,stops):
    return {"origin":"TRD","destination":"ALC","cabin":"economy",
            "departs_at":day+" 08:30","remaining_seats":2,
            "miles_price":15000,"stops":stops,"mileage_program":"eurobonus"}

def normalize(rows,max_stops):
    return normalize_results([{"structuredContent":{"status":"results","flights":rows}}],
        cabin="economy",passengers=1,max_points=0,
        origins={"TRD"},destinations={"ALC"},
        start=date(2026,11,1),end=date(2026,11,8),
        max_stops=max_stops)


class LayoverFiltersTests(unittest.TestCase):
    def test_provider_arguments_follow_exact_choice(self):
        for requested in (0,1,2):
            with self.subTest(max_stops=requested):
                calls=_build_arguments(SCHEMA,["TRD"],["ALC"],
                    date(2026,11,1),date(2026,11,8),
                    "economy",2,max_stops=requested)
                self.assertEqual(len(calls),1)
                self.assertEqual(calls[0]["max_stops"],requested)
                self.assertEqual(calls[0]["only_direct"],requested==0)
                self.assertEqual(calls[0]["programs"],["eurobonus"])

    def test_mcp_stops_filter_stays_strict(self):
        rows=[flight("2026-11-01",0),flight("2026-11-02",1),
              flight("2026-11-03",2)]
        self.assertEqual([r["stops"] for r in normalize(rows,0)],[0])
        self.assertEqual([r["stops"] for r in normalize(rows,1)],[0,1])
        self.assertEqual([r["stops"] for r in normalize(rows,2)],[0,1,2])

    def test_unknown_connections_not_claimed_direct(self):
        rows=[flight("2026-11-04",None)]
        self.assertEqual(normalize(rows,0),[])
        self.assertEqual(normalize(rows,1),[])
        self.assertEqual(len(normalize(rows,2)),1)

    def test_csv_stops_and_layover_details(self):
        base={"source":"direct","departure":"TRD","arrival":"ALC",
            "cabin":"Economy","date":"2026-11-01",
            "available_tickets":"2","points":"15000"}
        rows=[{**base,"departure_time":"07:00","stops":""},
              {**base,"departure_time":"08:00","stops":"OSL|70"},
              {**base,"departure_time":"09:00","stops":"OSL|70;CPH|90"}]
        common=dict(origins={"TRD"},destinations={"ALC"},
            start=date(2026,11,1),end=date(2026,11,4),
            cabin="economy",passengers=1,program="sas")
        self.assertEqual([r["stops"] for r in parse_export(rows,**common,max_stops=0)],[0])
        self.assertEqual([r["stops"] for r in parse_export(rows,**common,max_stops=1)],[0,1])
        self.assertEqual([r["stops"] for r in parse_export(rows,**common,max_stops=2)],[0,1,2])

    def test_round_trip_separate_leg_connections(self):
        out=[{"origin":"TRD","destination":"ALC","date":"2026-11-01",
              "cabin":"economy","points":15000,"stops":1}]
        back=[{"origin":"ALC","destination":"TRD","date":"2026-11-06",
              "cabin":"economy","points":15000,"stops":0}]
        matched=pair_round_trips(out,back,1,10)
        self.assertEqual(matched[0]["outbound_stops"],1)
        self.assertEqual(matched[0]["return_stops"],0)


if __name__ == "__main__":
    unittest.main()
