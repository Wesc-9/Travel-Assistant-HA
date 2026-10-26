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
from custom_components.eurobonus_ha.mcp import _build_arguments, normalize_results, MCPError


class TestMCP(unittest.TestCase):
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
        with self.assertRaises(MCPError):
            _build_arguments(schema, ["OSL"], ["LAX"], date(2026, 11, 1),
                             date(2026, 11, 10), "business", 1)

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

    def test_text_only_fails_closed(self):
        with self.assertRaises(MCPError):
            normalize_results([{"content": [{"text": "Found 5 great flights"}]}],
                              cabin="business", passengers=1, max_points=0,
                              origins={"OSL"}, destinations={"JFK"},
                              start=date(2026, 11, 1), end=date(2026, 11, 2))


if __name__ == "__main__":
    unittest.main()
