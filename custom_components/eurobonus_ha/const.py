"""EuroBonus HA v2 - no Supervisor add-on required."""
from __future__ import annotations

DOMAIN = "eurobonus_ha"
PLATFORMS = ["sensor", "button"]
DEFAULTS = {
    "origin": "TRD",
    "destination": "ALC",
    "date_from": "",
    "date_to": "",
    "return_date": "",
    "lookahead_days": 240,
    "cabin": "economy",
    "passengers": 1,
    "max_points": 12000,
    "offer_feed_url": "",
    "offer_feed_token": "",
    "skyteam_api_key": "",
    "enable_skyteam": False,
    "enable_eurobonus_awards": True,
    "seats_window_days": 30,
    "max_trip_checks_per_scan": 5,
    "notify_initial_matches": True,
    "max_stops": 2,
    "skyteam_sources": "flyingblue",
    "scan_start": "02:00",
    "scan_end": "04:00",
    "scan_interval_minutes": 60,
    "batch_days": 8,
    "max_requests_per_day": 32,
    "notify_service": "",
}
CABINS = ("any", "economy", "premium_economy", "business", "first")
SKYTEAM_SOURCES = {"flyingblue", "delta", "virginatlantic"}
MAX_DATE_RANGE = 365
MAX_OFFERS_PER_CACHE = 500
MAX_SEAT_ROWS_PER_CACHE = 500
