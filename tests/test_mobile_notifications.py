"""Offline tests for registered-phone targeting, tappable SAS links and dedupe."""
from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pkg = types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__ = [str(ROOT / "custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha", pkg)

from custom_components.eurobonus_ha.mobile_notifications import (
    available_mobiles, async_push_findings, async_send_test,
    is_registered_mobile, safe_booking_link, format_award,
    NO_MOBILE, MAX_PUSHES_PER_SCAN,
)
from custom_components.eurobonus_ha.history import update_history


class FakeServices:
    def __init__(self):
        self.calls = []

    def async_services(self):
        return {"notify": {
            "notify": object(),
            "mobile_app_iphone_18": object(),
            "mobile_app_pixel_9": object(),
            "email": object(),
        }, "other": {"mobile_app_fake": object()}}

    async def async_call(self, domain, action, data, blocking=False):
        self.calls.append((domain, action, data, blocking))


class FakeHass:
    def __init__(self):
        self.services = FakeServices()


def sample(date_string="2026-11-01", price=7000):
    return {
        "date": date_string,
        "origin": "TRD", "destination": "BCN",
        "cabin": "economy", "seats": 2, "points": price,
        "flight_number": "SK123",
    }


class MobileNotificationTests(unittest.TestCase):
    def test_only_registered_companion_app_actions(self):
        hass = FakeHass()
        choices = available_mobiles(hass)
        self.assertEqual(len(choices), 2)
        self.assertTrue(is_registered_mobile(hass, "mobile_app_iphone_18"))
        self.assertFalse(is_registered_mobile(hass, "notify"))
        self.assertFalse(is_registered_mobile(hass, "mobile_app_other"))

    def test_allow_only_official_sas_https(self):
        prefs = {"fare_program": "sas"}
        fallback, exact = safe_booking_link(None, prefs)
        self.assertTrue(fallback.startswith("https://www.sas.no/"))
        self.assertFalse(exact)
        for candidate in [
            "https://evil.com/sas.no/",
            "https://sas.no.evil.com/book",
            "https://sas.no@evil.com/book",
            "javascript:alert(1)",
            "http://www.sas.no/book",
            "https://www.sas.no:1234/book",
        ]:
            selected, was_exact = safe_booking_link(
                {"booking_url": candidate}, prefs
            )
            self.assertEqual(selected, fallback)
            self.assertFalse(was_exact)
        valid, _ = safe_booking_link(
            {"booking_url": "https://booking.flysas.com/my-award-page"}, prefs
        )
        self.assertEqual(valid, "https://booking.flysas.com/my-award-page")

    def test_test_button_payload_opens_sas_from_ios_android(self):
        hass = FakeHass()
        asyncio.run(
            async_send_test(hass, "mobile_app_iphone_18", {"fare_program": "sas"})
        )
        self.assertEqual(len(hass.services.calls), 1)
        domain, target, payload, blocking = hass.services.calls[0]
        self.assertEqual((domain, target, blocking), ("notify", "mobile_app_iphone_18", True))
        self.assertIn("testvarsel", payload["title"])
        url = payload["data"]["url"]
        self.assertEqual(payload["data"]["clickAction"], url)
        self.assertEqual(payload["data"]["actions"][0]["uri"], url)
        self.assertEqual(payload["data"]["actions"][0]["action"], "URI")

    def test_no_unsafe_or_missing_target(self):
        hass = FakeHass()
        with self.assertRaises(ValueError):
            asyncio.run(async_send_test(hass, NO_MOBILE, {"fare_program": "sas"}))
        self.assertEqual(hass.services.calls, [])

    def test_new_matches_only_with_max_pushes(self):
        hass = FakeHass()
        rows = [sample(date_string=f"2026-11-{i:02d}") for i in range(1, 9)]
        n = asyncio.run(async_push_findings(
            hass, "mobile_app_pixel_9", rows, {"fare_program":"sas"}
        ))
        self.assertEqual(n, MAX_PUSHES_PER_SCAN)
        self.assertEqual(len(hass.services.calls), MAX_PUSHES_PER_SCAN)
        for idx, (_, target, data, _) in enumerate(hass.services.calls):
            self.assertEqual(target, "mobile_app_pixel_9")
            self.assertIn(rows[idx]["date"], data["message"])
            self.assertNotIn(rows[-1]["date"], data["message"])
            self.assertIn("SAS", data["message"])

    def test_persisted_history_identifies_new_and_price_drop_once(self):
        key = lambda f: f["date"]
        state, new, drops = update_history({}, [sample()], key)
        self.assertEqual(len(new), 1)
        self.assertEqual(drops, [])
        state, new, drops = update_history(state, [sample()], key)
        self.assertEqual((new, drops), ([], []))
        state, new, drops = update_history(state, [sample(price=5000)], key)
        self.assertEqual(new, [])
        self.assertEqual(len(drops), 1)
        self.assertEqual(drops[0]["price_drop_points"], 2000)
        state, new, drops = update_history(state, [sample(price=5000)], key)
        self.assertEqual((new, drops), ([], []))


if __name__ == "__main__":
    unittest.main()
