"""A single HA OS app clock for all EuroBonus watches.

The installed SAS Award Finder app (and only that app) is started/stopped
through Home Assistant Supervisor's documented hassio.app_start/app_stop
actions. No Supervisor tokens or Docker access are required.

One global controller prevents two EuroBonus watches from issuing conflicting
start/stop commands. This is scheduled by Home Assistant local time.
"""
from __future__ import annotations

from datetime import time
import logging
import re

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOG = logging.getLogger(__name__)
CONTROLLER_KEY = f"{DOMAIN}_app_schedule"
_APP_SLUG = re.compile(r"^(?:(?:local|[a-z0-9]{6,24})_)?sas_finder$")


def validate_scanner_app(slug: str) -> str:
    """Do not let an EuroBonus action start/stop unrelated HA OS apps."""
    if not isinstance(slug, str) or not _APP_SLUG.fullmatch(slug):
        raise ValueError(
            "Velg den installerte EuroBonus – SAS Award Finder-appen, "
            "ikke en annen Home Assistant-app."
        )
    return slug


def _inside_window(now: time, start: time, stop: time) -> bool:
    """Support overnight windows; times use Home Assistant local timezone."""
    if start < stop:
        return start <= now < stop
    return now >= start or now < stop


async def async_change_app(hass, slug: str, action: str) -> None:
    """Use only documented HAOS Supervisor app actions."""
    validate_scanner_app(slug)
    if action not in ("app_start", "app_stop"):
        raise ValueError("Ugyldig skannerhandling.")
    if not hass.services.has_service("hassio", action):
        raise HomeAssistantError(
            "Home Assistant Supervisor mangler handlingen hassio."
            + action + ". Kontroller at Home Assistant OS og appen er installert."
        )
    try:
        await hass.services.async_call(
            "hassio", action, {"app": slug}, blocking=True
        )
    except Exception as err:
        _LOG.exception("SAS Award Finder %s failed", action)
        raise HomeAssistantError(
            "Kunne ikke " + ("starte" if action == "app_start" else "stoppe")
            + " SAS Award Finder. Se Supervisor-loggen."
        ) from err


async def async_manual_app_action(hass, prefs: dict, action: str) -> None:
    """Button handler that fails visibly if no SAS Finder app was selected."""
    slug = validate_scanner_app(prefs.get("finder_app", ""))
    await async_change_app(hass, slug, action)


def _active_entries(hass) -> list:
    return sorted(
        hass.data.get(DOMAIN, {}).values(),
        key=lambda coordinator: coordinator.entry.entry_id,
    )


def remove_schedule(hass) -> None:
    """Remove all existing timers before config reload or watcher removal."""
    unregister = hass.data.pop(CONTROLLER_KEY, [])
    for cancel in unregister:
        cancel()


def install_schedule(hass) -> None:
    """One shared app schedule (no competing timers for multiple watches)."""
    remove_schedule(hass)
    watches = _active_entries(hass)
    if not watches:
        return
    # Choose the same owner as the settings publisher: the first watch with
    # daily management enabled, otherwise the first watch.
    selected = next(
        (c for c in watches if c.preferences.get("finder_schedule_enabled")),
        watches[0],
    )
    prefs = selected.preferences
    if not prefs.get("finder_schedule_enabled"):
        return
    slug = validate_scanner_app(prefs.get("finder_app", ""))
    start = time.fromisoformat(str(prefs["finder_start_time"]))
    stop = time.fromisoformat(str(prefs["finder_stop_time"]))
    for other in watches:
        if other is selected:
            continue
        if other.preferences.get("finder_schedule_enabled") and (
            other.preferences.get("finder_app") != slug
            or other.preferences.get("finder_start_time") != prefs["finder_start_time"]
            or other.preferences.get("finder_stop_time") != prefs["finder_stop_time"]
        ):
            _LOG.warning(
                "Conflicting EuroBonus watch schedules; using %s for the "
                "single SAS Finder app", selected.entry.entry_id
            )
    unregister = []

    async def _start(now) -> None:
        try:
            await async_change_app(hass, slug, "app_start")
        except HomeAssistantError:
            _LOG.exception("Scheduled SAS Award Finder startup failed")

    async def _stop(now) -> None:
        try:
            await async_change_app(hass, slug, "app_stop")
        except HomeAssistantError:
            _LOG.exception("Scheduled SAS Award Finder shutdown failed")
        # Read cache while stopped; the status of the scanner process is not
        # the same as award availability.
        for coordinator in _active_entries(hass):
            await coordinator.async_request_refresh()

    unregister += [
        async_track_time_change(
            hass, _start,
            hour=start.hour, minute=start.minute, second=start.second,
        ),
        async_track_time_change(
            hass, _stop,
            hour=stop.hour, minute=stop.minute, second=stop.second,
        ),
    ]

    async def _reconcile(event=None):
        current = dt_util.now().timetz().replace(tzinfo=None)
        await (_start(current) if _inside_window(current, start, stop)
               else _stop(current))

    if hass.is_running:
        # At (re)load make the app obey the configured window, including after
        # Home Assistant restarts during the selected running hours.
        task = hass.async_create_task(_reconcile())
    else:
        async def _ha_started(event):
            await _reconcile(event)
        unregister.append(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _ha_started)
        )
    hass.data[CONTROLLER_KEY] = unregister
