"""Offline tests for provider schema and result normalization."""
from datetime import date
import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Import the MCP implementation without initializing the Home Assistant package.
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)
from custom_components.eurobonus_ha.mcp import _build_arguments, normalize_results, MCPError, _score, SeatsMCPClient


class TestMCP(unittest.TestCase):
    def test_search_runs_each_selected_destination_separately(self):
        import asyncio
        client = SeatsMCPClient(None)
        seen = []
        async def mock_call(method, params=None, notification=False):
            if method == "initialize":
                return {"protocolVersion":"2025-06-18"}
            if method == "notifications/initialized":
                return {}
            if method == "tools/list":
                return {"tools":[{
                    "name":"search_awards",
                    "description":"Cached award seats",
                    "inputSchema":{"properties":{
                        "origin":{"type":"string"},
                        "destination":{"type":"string"},
                        "startDate":{"type":"string"},
                        "endDate":{"type":"string"},
                        "source":{"type":"string"}
                    },"required":["origin","destination","startDate","endDate"]}
                }]}
            if method == "tools/call":
                seen.append(params["arguments"])
                return {"content":[{"type":"text","text":"{}"}]}
            raise AssertionError(method)
        client._call = mock_call
        results = asyncio.run(client.search(
            origins=["TRD"],destinations=["ALC","AGP","BCN"],
            start=date(2026,11,1),end=date(2026,11,20),
            cabin="economy",passengers=2
        ))
        self.assertEqual(len(results),3)
        self.assertEqual([v["destination"] for v in seen],["ALC","AGP","BCN"])
        self.assertTrue(all(v["origin"] == "TRD" and v["source"] == "eurobonus" for v in seen))

    def test_official_public_get_flights_schema(self):
        """Replicates actual get_flights fields inspected on 2026-10-26."""
        schema={"properties":{
            "origins":{"type":"array","items":{"type":"string"}},
            "destinations":{"type":"array","items":{"type":"string"}},
            "start_date":{"type":"string"},
            "end_date":{"type":"string"},
            "cabin":{"type":["string","null"],"enum":["economy","premium","business","first"]},
            "programs":{"type":["array","null"],"items":{"enum":["eurobonus","aeroplan"],"type":"string"}},
            "min_seats":{"type":["integer","null"]},
            "max_results":{"type":["integer","null"],"minimum":0,"maximum":50},
        },"required":["origins","destinations","start_date","end_date"]}
        calls=_build_arguments(
            schema,["TRD"],["ALC"],date(2026,11,1),
            date(2026,11,30),"economy",2
        )
        self.assertEqual(len(calls),1)
        args=calls[0]
        self.assertEqual(args["origins"],["TRD"])
        self.assertEqual(args["destinations"],["ALC"])
        self.assertEqual(args["programs"],["eurobonus"])
        self.assertEqual(args["min_seats"],2)
        self.assertEqual(args["max_results"],50)
        self.assertEqual(args["cabin"],"economy")
        self.assertEqual(args["start_date"],"2026-11-01")
        self.assertEqual(args["end_date"],"2026-11-30")

    def test_range_schema(self):
        schema = {"properties": {
            "origins": {"type": "array"}, "destinations": {"type": "array"},
            "start_date": {"type": "string"}, "end_date": {"type": "string"},
            "source": {"type": "string"},
        }, "required": ["origins", "destinations", "start_date", "end_date"]}
        args = _build_arguments(schema, ["OSL", "TRD"], ["JFK"], date(2026, 11, 1),
                                date(2026, 11, 10), "business", 2)
        self.assertEqual(args[0]["origins"], ["OSL", "TRD"])
        self.assertEqual(args[0]["source"], "eurobonus")

    def test_single_date_schema(self):
        schema = {"properties": {
            "origin": {"type": "string"}, "destination": {"type": "string"},
            "departure_date": {"type": "string"}
        }, "required": ["origin", "destination", "departure_date"]}
        args = _build_arguments(schema, ["OSL"], ["LAX"], date(2026, 11, 1),
                                date(2026, 11, 3), "business", 1)
        self.assertEqual(len(args), 3)
        extended = _build_arguments(schema, ["OSL"], ["LAX"], date(2026, 11, 1),
                             date(2026, 11, 10), "business", 1)
        self.assertEqual(len(extended), 10)

    def test_multi_destination_single_airport_search(self):
        schema = {"properties": {
            "origin": {"type":"string"},
            "destination": {"type":"string"},
            "startDate": {"type":"string"}, "endDate": {"type":"string"},
            "source": {"type":"string"},
        }, "required": ["origin","destination","startDate","endDate"]}
        calls = _build_arguments(schema, ["TRD"], ["ALC","AGP","BCN"],
                                 date(2026, 11, 1), date(2026, 11, 30),
                                 "economy", 2)
        self.assertEqual(len(calls), 3)
        self.assertEqual({x["destination"] for x in calls}, {"ALC", "AGP", "BCN"})
        self.assertTrue(all(x["source"] == "eurobonus" for x in calls))

    def test_cached_get_flights_csv_search(self):
        tool = {
            "name": "get_flights", "description": "Search cached flights",
            "inputSchema": {"properties": {
                "originAirport": {"type":"string","description":"Comma-delimited airport codes"},
                "destinationAirport": {"type":"string","description":"Comma-delimited airport codes"},
                "startDate": {"type":"string"}, "endDate": {"type":"string"},
                "sources": {"type":"string"},
            }, "required":["originAirport","destinationAirport"]},
        }
        self.assertGreater(_score(tool), 0)
        args = _build_arguments(tool["inputSchema"], ["TRD","OSL"], ["ALC","AGP"],
                               date(2026,11,1), date(2026,11,30), "economy", 1)
        self.assertEqual(len(args), 1)
        self.assertEqual(args[0]["originAirport"], "TRD,OSL")
        self.assertEqual(args[0]["destinationAirport"], "ALC,AGP")
        self.assertEqual(args[0]["sources"], "eurobonus")

    def test_avoid_live_and_bound_provider_calls(self):
        self.assertEqual(_score({"name":"live_search","description":"live flights"}),0)
        schema = {"properties": {
            "origin":{"type":"string"},"destination":{"type":"string"},
            "departureDate":{"type":"string"}}}
        with self.assertRaisesRegex(MCPError, "separate public-provider calls"):
            _build_arguments(schema, ["TRD","OSL"], ["ALC","AGP"],
                             date(2026,11,1),date(2026,12,10),
                             "economy",1)

    def test_real_public_get_flights_structured_result(self):
        """Shape verified against actual anonymous Seats.aero MCP response."""
        sample=[{
            "structuredContent":{
                "status":"results","warnings":[],
                "flights":[{
                    "flight_ref":"sampleflightreference",
                    "origin":"CPH","destination":"JFK",
                    "cabin":"economy",
                    "departs_at":"2026-11-03 12:55",
                    "arrives_at":"2026-11-03 15:45",
                    "flights":"SK915",
                    "mileage_program":"eurobonus",
                    "miles_price":30000,
                    "remaining_seats":8,
                    "stops":0,
                    "taxes":"$0.00 USD",
                    "minutes_old":397,
                    "warnings":["unknown_taxes"]
                }]
            },
            "content":[{"type":"text","text":"Found an award flight"}]
        }]
        matches=normalize_results(sample,cabin="economy",passengers=2,max_points=0,
            origins={"CPH"},destinations={"JFK"},
            start=date(2026,11,1),end=date(2026,11,9))
        self.assertEqual(len(matches),1)
        flight=matches[0]
        self.assertEqual(flight["date"],"2026-11-03")
        self.assertEqual(flight["points"],30000)
        self.assertEqual(flight["seats"],8)
        self.assertEqual(flight["flight_number"],"SK915")
        self.assertEqual(flight["stops"],0)
        self.assertEqual(flight["provider_warnings"],["unknown_taxes"])
        self.assertEqual(flight["provider_taxes_raw"],"$0.00 USD")
        self.assertEqual(flight["provider_minutes_old"],397)

    def test_real_public_get_flights_no_availability(self):
        result=[{"structuredContent":{
            "status":"no_availability","flights":[],"warnings":"Route not cached."
        },"content":[{"type":"text","text":"No availability found."}]}]
        matches=normalize_results(result,cabin="economy",passengers=1,max_points=0,
            origins={"TRD"},destinations={"ALC"},
            start=date(2026,10,26),end=date(2026,11,3))
        self.assertEqual(matches,[])

    def test_normalize_cached_availability(self):
        sample = [{"content": [{"type": "text", "text": '{"data":[{"OriginAirport":"OSL","DestinationAirport":"JFK","Date":"2026-11-01","Source":"eurobonus","JAvailable":true,"JSeats":2,"JMileageCost":60000}]}'}]}]
        rows = normalize_results(sample, cabin="business", passengers=2,
                                 max_points=100000, origins={"OSL"}, destinations={"JFK"},
                                 start=date(2026, 11, 1), end=date(2026, 11, 2))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["points"], 60000)
        self.assertEqual(rows[0]["seats"], 2)
        self.assertEqual(normalize_results(sample, cabin="business", passengers=3,
                                 max_points=0, origins={"OSL"}, destinations={"JFK"},
                                 start=date(2026, 11, 1), end=date(2026, 11, 2)), [])

    def test_empty_structured_results_are_zero(self):
        values = normalize_results([{"content": [{"type": "text", "text": '{"data":[]}'}]}],
                      cabin="business", passengers=1, max_points=0,
                      origins={"OSL"}, destinations={"JFK"},
                      start=date(2026, 11, 1), end=date(2026, 11, 2))
        self.assertEqual(values, [])

    def test_point_price_deals_and_savings(self):
        sample = [{"data": [
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-01","Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":8000},
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-02","Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":7000},
            {"OriginAirport":"OSL","DestinationAirport":"BCN","Date":"2026-11-03","Source":"eurobonus","YAvailable":True,"YSeats":2,"YMileageCost":15000}
        ]}]
        base = dict(cabin="economy", passengers=1, max_points=0,
                    origins={"OSL"}, destinations={"BCN"},
                    start=date(2026,11,1), end=date(2026,11,4))
        matches = normalize_results(sample, deal_threshold_points=8000,
                                    reference_points=15000, only_deals=True, **base)
        self.assertEqual([m["points"] for m in matches], [7000,8000])
        self.assertEqual(matches[0]["saving_percent"], 53.3)
        self.assertEqual(matches[0]["points_saved"], 8000)
        self.assertEqual(matches[1]["saving_percent"], 46.7)
        self.assertTrue(all(m["is_deal"] for m in matches))
        between = normalize_results(sample, min_points=8000, max_points=15000,
                        deal_threshold_points=8000, reference_points=15000,
                        origins=base["origins"], destinations=base["destinations"],
                        start=base["start"], end=base["end"],
                        cabin=base["cabin"], passengers=base["passengers"])
        self.assertEqual([m["points"] for m in between],[8000,15000])
        under = normalize_results(sample, max_points=8000, origins=base["origins"],
                           destinations=base["destinations"], start=base["start"],
                           end=base["end"], cabin=base["cabin"], passengers=1)
        self.assertEqual(len(under), 2)

    def test_text_only_fails_closed(self):
        with self.assertRaises(MCPError):
            normalize_results([{"content": [{"text": "Found 5 great flights"}]}],
                              cabin="business", passengers=1, max_points=0,
                              origins={"OSL"}, destinations={"JFK"},
                              start=date(2026, 11, 1), end=date(2026, 11, 2))


if __name__ == "__main__":
    unittest.main()
