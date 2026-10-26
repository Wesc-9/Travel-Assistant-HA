"""Single-source scanner settings and bounded Home Assistant OS scheduling.

The HACS integration manages *non-secret* settings in a local shared file.
HA OS Supervisor owns app passwords and container lifecycle. No direct
Supervisor API tokens, third-party credentials, or shell access are needed.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta
import json
import logging
import os
from pathlib import Path
import tempfile

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN, DEFAULTS, CONF_ORIGINS, CONF_DESTINATIONS,
    CONF_FINDER_APP, CONF_FINDER_SCHEDULE, CONF_FINDER_START,
    CONF_FINDER_STOP, CONF_FINDER_REFRESH, CONF_FINDER_WATCH,
    CONF_FINDER_BUDGET,
)

_LOGGER = logging.getLogger(__name__)
MANAGED_CONFIG_PATH = Path("/share/eurobonus/sas_finder/managed_config.json")
MAX_ROUTE_PAIRS = 8


def _clock(value: str) -> time:
    return time.fromisoformat(str(value))


def in_window(now: datetime, start: str, stop: str) -> bool:
    """Timezone-aware window in Home Assistant local time, including midnight."""
    start_clock, stop_clock = _clock(start), _clock(stop)
    moment = now.time().replace(tzinfo=None)
    if start_clock == stop_clock:
        return False
    if start_clock < stop_clock:
        return start_clock <= moment < stop_clock
    return moment >= start_clock or moment < stop_clock


def effective_entries(entries: list) -> list[dict]:
    return [{**DEFAULTS, **item.data, **item.options} for item in entries]


def managed_payload(entries: list) -> dict:
    """Combine searches on one scanner, without inventing cross-route pairs."""
    prefs = effective_entries(entries)
    route_pairs: list[dict[str, str]] = []
    used = set()
    for p in prefs:
        for origin in str(p[CONF_ORIGINS]).split(","):
            for destination in str(p[CONF_DESTINATIONS]).split(","):
                if origin == destination:
                    continue
                key = (origin, destination)
                if key not in used:
                    used.add(key)
                    route_pairs.append({"origin": origin, "destination": destination})
    if not route_pairs:
        raise ValueError("Ingen gyldige flyplasspar er konfigurert.")
    if len(route_pairs) > MAX_ROUTE_PAIRS:
        raise ValueError(
            f"Du har {len(route_pairs)} forskjellige flyplasspar; grensen er "
            f"{MAX_ROUTE_PAIRS} per planlagte SAS-skanning."
        )
    # A single installed app can serve multiple EuroBonus searches. Pick the
    # entry that selected an app for scheduler preferences.
    primary = next((p for p in prefs if p.get(CONF_FINDER_APP)), prefs[0])
    origins = list(dict.fromkeys(pair["origin"] for pair in route_pairs))
    destinations = list(dict.fromkeys(pair["destination"] for pair in route_pairs))
    return {
        "version": 1,
        "home_airports": ",".join(origins),
        "auto_destinations": ",".join(destinations),
        "routes": route_pairs,
        "scheduler_enabled": bool(primary[CONF_FINDER_SCHEDULE]),
        "scan_on_start": bool(primary[CONF_FINDER_SCHEDULE]),
        "network_refresh_hours": int(primary[CONF_FINDER_REFRESH]),
        "watch_refresh_minutes": int(primary[CONF_FINDER_WATCH]),
        "daily_request_budget": int(primary[CONF_FINDER_BUDGET]),
    }


def write_managed_config(path: Path, payload: dict) -> None:
    """Atomic non-secret config replacement, never touching the scanner DB."""
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".managed-config-", suffix=".tmp", delete=False,
        ) as stream:
            temp_path = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_path, 0o644)  # Non-secret; shared with add-on user
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


async def async_sync_managed_config(hass) -> None:
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        return
    payload = managed_payload(entries)
    await hass.async_add_executor_job(write_managed_config, MANAGED_CONFIG_PATH, payload)


async def _app_action(hass, app: str, action: str) -> None:
    if not hass.services.has_service("hassio", action):
        _LOGGER.warning(
            "Supervisor app action hassio.%s unavailable; verify HA OS/Supervisor.", action
        )
        return
    try:
        await hass.services.async_call(
            "hassio", action, {"app": app}, blocking=True
        )
    except Exception:
        _LOGGER.exception("Could not execute hassio.%s for configured app", action)


def async_register_schedule(hass, entry, coordinator) -> None:
    """Register one start/stop window; callbacks are cleaned up at unload."""
    config = {**DEFAULTS, **entry.data, **entry.options}
    app = str(config.get(CONF_FINDER_APP, "")).strip()
    if not config[CONF_FINDER_SCHEDULE] or not app:
        return
    # Avoid duplicate conflicting jobs for multiple searches sharing one app.
    configured = sorted(
        (
            item.entry_id for item in hass.config_entries.async_entries(DOMAIN)
            if ({**DEFAULTS, **item.data, **item.options}).get(CONF_FINDER_APP) == app
            and ({**DEFAULTS, **item.data, **item.options}).get(CONF_FINDER_SCHEDULE)
        )
    )
    if configured and configured[0] != entry.entry_id:
        return
    start, stop = _clock(config[CONF_FINDER_START]), _clock(config[CONF_FINDER_STOP])
    if start == stop:
        _LOGGER.error("Scanner start and stop times cannot be equal")
        return

    @callback
    def start_app(now):
        hass.async_create_task(_app_action(hass, app, "app_start"))

    @callback
    def stop_app(now):
        async def stop_then_update():
            await _app_action(hass, app, "app_stop")
            await coordinator.async_request_refresh()
        hass.async_create_task(stop_then_update())

    entry.async_on_unload(async_track_time_change(
        hass, start_app, hour=start.hour, minute=start.minute, second=start.second
    ))
    entry.async_on_unload(async_track_time_change(
        hass, stop_app, hour=stop.hour, minute=stop.minute, second=stop.second
    ))

    # Reconcile the schedule when HA restarts, and after saving HACS options.
    now = dt_util.now()
    current_action = "app_start" if in_window(
        now, config[CONF_FINDER_START], config[CONF_FINDER_STOP]
    ) else "app_stop"
    hass.async_create_task(_app_action(hass, app, current_action))
