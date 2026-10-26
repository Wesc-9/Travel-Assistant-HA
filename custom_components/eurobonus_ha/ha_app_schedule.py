"""Optional daily scanner window controlled by HACS integration options.

Only installed Home Assistant OS apps are selectable. Disabled by default.
There are no tokens, Supervisor raw REST calls, or container access.
"""
from __future__ import annotations
from datetime import datetime, time
import logging

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

_LOG = logging.getLogger(__name__)


def _inside_window(now: time, start: time, stop: time) -> bool:
    if start < stop:
        return start <= now < stop
    return now >= start or now < stop


async def _change_app(hass, slug: str, action: str) -> None:
    if not slug or not hass.services.has_service("hassio", action):
        _LOG.warning("SAS Finder app control not available: %s", action)
        return
    try:
        await hass.services.async_call(
            "hassio", action, {"app": slug}, blocking=True
        )
    except Exception:
        _LOG.exception("Unable to %s configured SAS Finder app", action)


def install_schedule(hass, entry, prefs) -> None:
    """Register HA-clock callbacks on config-entry unload."""
    if not prefs.get("finder_schedule_enabled", False):
        return
    slug = prefs.get("finder_app", "")
    if not slug:
        _LOG.warning("SAS Finder daily window requires choosing an installed app")
        return
    start = time.fromisoformat(prefs.get("finder_start_time", "02:00:00"))
    stop = time.fromisoformat(prefs.get("finder_stop_time", "04:00:00"))

    async def _start(now) -> None:
        await _change_app(hass, slug, "app_start")

    async def _stop(now) -> None:
        await _change_app(hass, slug, "app_stop")
        # A stopped scanner leaves its last cached snapshot available.
        # Refresh dashboard sensors after the scheduled search window ends.
        coordinator = hass.data.get("eurobonus_ha", {}).get(entry.entry_id)
        if coordinator is not None:
            await coordinator.async_request_refresh()

    unsub_start = async_track_time_change(
        hass, _start, hour=start.hour, minute=start.minute, second=start.second
    )
    unsub_stop = async_track_time_change(
        hass, _stop, hour=stop.hour, minute=stop.minute, second=stop.second
    )
    entry.async_on_unload(unsub_start)
    entry.async_on_unload(unsub_stop)

    async def reconcile(event) -> None:
        # HA OS may start after an automation boundary was missed.
        current = dt_util.now().timetz().replace(tzinfo=None)
        action = "app_start" if _inside_window(current, start, stop) else "app_stop"
        await _change_app(hass, slug, action)

    async def on_start(event) -> None:
        await reconcile(event)

    # Runtime: there is no user login in the integration. HA OS handles
    # app actions according to its own Supervisor permissions.
    if hass.is_running:
        hass.async_create_task(reconcile(None))
    else:
        unsub = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, on_start)
        entry.async_on_unload(unsub)
