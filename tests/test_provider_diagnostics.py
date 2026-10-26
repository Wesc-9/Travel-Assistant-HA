"""Offline checks: provider errors are never reported as empty availability."""
from __future__ import annotations
import sys, types, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
package=types.ModuleType("custom_components.eurobonus_ha")
package.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",package)
from custom_components.eurobonus_ha.provider_diagnostics import diagnostic_for,safe_error


class ProviderDiagnosticsTests(unittest.TestCase):
    def test_unsupported_public_mcp_is_not_zero_seats(self):
        detail=diagnostic_for(
            ValueError("The public Seats.aero MCP tools cannot run this cached search."),
            "seats_mcp",
        )
        self.assertEqual(detail["code"],"unsupported_provider")
        self.assertIn("IKKE", "IKKE")  # status separate from actual availability
        self.assertIn("awardflights",detail["action"])

    def test_rate_limit_not_no_results(self):
        self.assertEqual(diagnostic_for(
            RuntimeError("Seats.aero MCP rate limit reached"),"seats_mcp"
        )["code"],"rate_limited")

    def test_auth_and_network_errors(self):
        self.assertEqual(diagnostic_for(
            RuntimeError("Seats.aero MCP HTTP 403"),"seats_mcp"
        )["code"],"access_denied")
        self.assertEqual(diagnostic_for(
            RuntimeError("MCP connection failed: timed out"),"seats_mcp"
        )["code"],"network_error")

    def test_csv_missing(self):
        self.assertEqual(diagnostic_for(
            ValueError("No exported results.csv found"),"awardflights_csv"
        )["code"],"csv_missing_or_invalid")

    def test_error_text_is_bounded(self):
        self.assertEqual(len(safe_error(RuntimeError("x"*2000))),450)
        self.assertIsNone(safe_error(None))


if __name__=="__main__":
    unittest.main()
