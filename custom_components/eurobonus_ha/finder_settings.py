"""Publish scanner's non-secret configuration to a Home Assistant OS shared file.

SAS Award Finder is the only availability source for this integration.
HACS cannot change a Supervisor app's credential/options schema directly.
Instead the independent app reads this file on its NEXT container start.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import re
import tempfile

from .airports import fare_reference
from .const import (
    CONF_DESTINATIONS, CONF_FINDER_BUDGET, CONF_FINDER_REFRESH,
    CONF_FINDER_WATCH, CONF_ORIGINS, CONF_AWARD_COVERAGE,
    CONF_LOOKAHEAD, DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
SHARED_SETTINGS = Path("/share/eurobonus/scanner_settings.json")
IATA = re.compile(r"^[A-Z]{3}$")
MAX_PAIRS = 8


class FinderSettingsError(ValueError):
    """Too many distinct selected routes to scan safely."""


def payload_for_entries(entries: list[dict]) -> dict:
    """Aggregate HACS route selections; cap calls without inventing routes."""
    pairs = []
    seen = set()
    for prefs in entries:
        origins = [x.strip().upper() for x in prefs[CONF_ORIGINS].split(",")]
        destinations = [x.strip().upper() for x in prefs[CONF_DESTINATIONS].split(",")]
        for origin in origins:
            for destination in destinations:
                if not IATA.fullmatch(origin) or not IATA.fullmatch(destination):
                    raise FinderSettingsError("Ugyldig flyplasskode i HACS-søket.")
                if origin == destination:
                    continue
                pair = f"{origin}:{destination}"
                if pair not in seen:
                    seen.add(pair)
                    pairs.append(pair)
    if not pairs:
        raise FinderSettingsError("Ingen gyldige SAS Award Finder-ruter er konfigurert.")
    if len(pairs) > MAX_PAIRS:
        raise FinderSettingsError(
            f"Søket omfatter {len(pairs)} ulike ruter, men SAS Award Finder "
            f"kan skanne maksimalt {MAX_PAIRS} automatisk per oppstart. "
            "Del opp eller reduser antall flyplasser."
        )
    # SAS published chart is the only standard-price source for both UIs.
    # Never export custom budgets or the upstream app's old seed prices.
    official = {"fare_program": "sas", "auto_zone": True, "standard_mode": "official"}
    codes = {"economy": "AG", "premium_economy": "AP", "business": "AB"}
    references = {}
    for pair in pairs:
        origin, destination = pair.split(":")
        for a, b in ((origin, destination), (destination, origin)):
            for cabin, code in codes.items():
                price = fare_reference(official, a, b, cabin).get("points")
                if isinstance(price, int) and price > 0:
                    references[f"{a}:{b}:{code}"] = price
    # A single HAOS scan schedule owns the cadence; all entries add routes.
    main = next(
        (item for item in entries if item.get("finder_schedule_enabled")),
        entries[0],
    )
    return {
        "home_airports": ",".join(dict.fromkeys(pair.split(":")[0] for pair in pairs)),
        "auto_destinations": ",".join(dict.fromkeys(pair.split(":")[1] for pair in pairs)),
        "route_pairs": pairs,
        "skyteam_enabled": any(
            prefs.get(CONF_AWARD_COVERAGE, "both") in ("skyteam", "both")
            for prefs in entries
        ),
        "skyteam_lookahead_days": min(90, max(
            int(prefs.get(CONF_LOOKAHEAD, 60)) for prefs in entries
        )),
        "fare_reference_version": "SAS-2025-12-01",
        "route_reference_points": references,
        "scheduler_enabled": bool(main.get("finder_schedule_enabled", False)),
        # Manual HACS start should run one bounded snapshot even when the
        # recurring timer has not been enabled.
        "scan_on_start": True,
        "network_refresh_hours": int(main[CONF_FINDER_REFRESH]),
        "watch_refresh_minutes": int(main[CONF_FINDER_WATCH]),
        "daily_request_budget": int(main[CONF_FINDER_BUDGET]),
    }


def _write_settings(settings: dict, destination: Path) -> None:
    """Atomic file publication outside Home Assistant's event loop."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(
        prefix=".scanner-settings-", suffix=".json", dir=destination.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(settings, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(filename, destination)
    finally:
        if os.path.exists(filename):
            os.unlink(filename)


async def async_sync_finder_settings(hass) -> None:
    """Synchronize all currently loaded searches to the separate app.

    Will not disrupt existing app config if too many routes are selected or
    Home Assistant lacks access to /share. No passwords ever leave app options.
    """
    coordinators = hass.data.get(DOMAIN, {})
    if not coordinators:
        return
    entries = [c.preferences for _, c in sorted(coordinators.items())]
    # Upgrade safety: do not overwrite working app settings with defaults.
    # HACS takes ownership only after the user selects the installed app.
    primary = next((p for p in entries if p.get("finder_app")), None)
    if primary is None:
        return
    ordered = [primary] + [p for p in entries if p is not primary]
    try:
        settings = payload_for_entries(ordered)
        await hass.async_add_executor_job(_write_settings, settings, SHARED_SETTINGS)
    except (FinderSettingsError, OSError) as exc:
        _LOGGER.error("Could not sync SAS Finder settings to HA app: %s", exc)
        # Do not break the integration's sensors/mobile test on configuration
        # sync failure; the add-on retains its previously saved settings.
