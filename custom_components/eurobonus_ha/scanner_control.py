"""Non-secret shared settings for the sole SAS Award Finder source.

Supervisor owns app installation and authentication. Only whitelisted
non-secret values are synchronized into a /share file, read on app restart.
"""
from __future__ import annotations

from pathlib import Path
import json
import os
import re

SCANNER_SETTINGS = Path("/share/eurobonus/scanner_settings.json")
AIRPORT_CODE = re.compile(r"^[A-Z]{3}$")
_ALLOWED = {
    "home_airports", "auto_destinations", "scheduler_enabled",
    "scan_on_start", "network_refresh_hours", "watch_refresh_minutes",
    "daily_request_budget",
}


def scan_settings(prefs: dict) -> dict:
    origins = str(prefs.get("origins", "TRD")).upper().split(",")
    destinations = str(prefs.get("destinations", "ALC")).upper().split(",")
    if not origins or not destinations or any(
        not AIRPORT_CODE.fullmatch(code) for code in origins + destinations
    ):
        raise ValueError("Ugyldige flyplasskoder.")
    if len(origins) * len(destinations) > 8:
        raise ValueError("Maks åtte flyplasspar kan skannes ved oppstart.")
    max_requests = int(prefs.get("finder_daily_request_budget", 100))
    every = int(prefs.get("finder_network_refresh_hours", 2))
    watches = int(prefs.get("finder_watch_refresh_minutes", 30))
    if not 20 <= max_requests <= 500 or not 1 <= every <= 24 or not 15 <= watches <= 240:
        raise ValueError("Ugyldig skanneintervall eller forespørselsbudsjett.")
    enabled = bool(prefs.get("finder_schedule_enabled", False))
    return {
        "home_airports": ",".join(origins),
        "auto_destinations": ",".join(destinations),
        "scheduler_enabled": enabled,
        "scan_on_start": enabled,
        "network_refresh_hours": every,
        "watch_refresh_minutes": watches,
        "daily_request_budget": max_requests,
    }


def write_settings(path: Path, prefs: dict) -> None:
    """Atomically update one shared, non-secret file."""
    config = scan_settings(prefs)
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    os.chmod(scratch, 0o600)
    os.replace(scratch, path)


def load_scanner_overrides(path: Path) -> dict:
    """Validated bridge values; no passwords/credentials can be injected."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError("HACS-skannerinnstillinger kan ikke leses.") from exc
    if not isinstance(raw, dict) or set(raw) - _ALLOWED:
        raise ValueError("Skannerinnstillingene inneholder ukjente felter.")
    # HACS preferences share the same keys as the app config but no secrets.
    expected = {
        "origins": raw.get("home_airports", ""),
        "destinations": raw.get("auto_destinations", ""),
        "finder_schedule_enabled": raw.get("scheduler_enabled", False),
        "finder_network_refresh_hours": raw.get("network_refresh_hours", 2),
        "finder_watch_refresh_minutes": raw.get("watch_refresh_minutes", 30),
        "finder_daily_request_budget": raw.get("daily_request_budget", 100),
    }
    validated = scan_settings(expected)
    if raw.get("scan_on_start") != validated["scan_on_start"]:
        raise ValueError("Ugyldig planlagt oppstartsskanning.")
    return validated
