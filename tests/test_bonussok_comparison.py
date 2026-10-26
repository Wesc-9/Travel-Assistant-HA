"""Manual Bonussøk comparison must not imply a third automatic API."""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
package = types.ModuleType("custom_components.eurobonus_ha")
package.__path__ = [str(ROOT / "custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", package)

from custom_components.eurobonus_ha.bonussok_comparison import (
    BONUSSOK_SEARCH, comparison_details, comparison_message,
)


class TestBonussokComparison(unittest.TestCase):
    def setUp(self):
        self.prefs = dict(
            origins="TRD", destinations="ALC,AGP", trip_type="round_trip",
            cabin="economy", passengers=2, max_points=12000,
            max_stops=1, lookahead_days=30, start_date="", end_date="",
        )

    def test_same_selected_airports_points_and_seats(self):
        data = comparison_details(self.prefs)
        self.assertEqual(data["origins"], ["TRD"])
        self.assertEqual(data["destinations"], ["ALC", "AGP"])
        self.assertEqual(data["seats"], 2)
        self.assertEqual(data["max_points"], 12000)
        self.assertEqual(data["travel"], "Tur-retur")
        self.assertFalse(data["automatic"])
        self.assertFalse(data["booking_verified"])
        self.assertEqual(data["url"], BONUSSOK_SEARCH)
        message = comparison_message(self.prefs)
        for text in ("TRD", "ALC", "AGP", "12 000 poeng", "2",
                     "30 dager", "manuelt", "Bonussøk"):
            self.assertIn(text, message)

    def test_no_fake_deep_link_or_results(self):
        self.assertEqual(BONUSSOK_SEARCH, "https://www.bonussok.no/search")
        self.assertNotIn("?", BONUSSOK_SEARCH)
        msg = comparison_message(self.prefs)
        self.assertIn("ikke automatisk", msg)
        self.assertIn("ikke fra denne nettsiden", msg)
        self.assertIn("Bekreft seter og poeng hos SAS", msg)

    def test_fixed_dates_and_no_limit(self):
        config = {
            **self.prefs, "start_date":"2026-11-02", "end_date":"2026-11-20",
            "max_points":0, "origins":"TRD,OSL",
            "destinations":"ALC,BCN",
        }
        message = comparison_message(config)
        self.assertIn("2026-11-02 til 2026-11-20", message)
        self.assertIn("Ingen maksgrense", message)
        self.assertIn("TRD, OSL", message)
        self.assertIn("ALC, BCN", message)

    def test_invalid_airports_rejected(self):
        for origins in ("", "TRD;OSL", "TRD,TRØ", "https://evil.test"):
            with self.assertRaises(ValueError):
                comparison_details({**self.prefs,"origins":origins})
        with self.assertRaises(ValueError):
            comparison_details({**self.prefs,"destinations":"TRD"})

    def test_unknown_options_do_not_crash(self):
        p = dict(self.prefs)
        p["cabin"] = "any"
        p["trip_type"] = "one_way"
        data = comparison_details(p)
        self.assertEqual(data["cabin"], "Alle")
        self.assertEqual(data["travel"], "Én vei")


if __name__ == "__main__":
    unittest.main()
