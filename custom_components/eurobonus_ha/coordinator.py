"""Scheduled EuroBonus searches, deduplication and HA events."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.components import persistent_notification

from .const import (
    CONF_CABIN, CONF_DESTINATIONS, CONF_END_DATE, CONF_INTERVAL,
    CONF_LOOKAHEAD, CONF_MAX_POINTS, CONF_NOTIFY, CONF_ORIGINS,
    CONF_PASSENGERS, CONF_START_DATE, DOMAIN, EVENT_NEW_AWARDS,
)
from .mcp import MCPError, SeatsMCPClient, normalize_results

_LOGGER = logging.getLogger(__name__)


class EurobonusCoordinator(DataUpdateCoordinator):
    """One polling coordinator per independently configured route watch."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.preferences = {**entry.data, **entry.options}
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._seen: set[str] | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"EuroBonus {entry.title}",
            update_interval=timedelta(hours=max(6, int(self.preferences[CONF_INTERVAL]))),
        )

    async def async_initialize(self) -> None:
        """Restore previous successful scans, avoiding restart alert storms."""
        data = await self.store.async_load()
        self._seen = set(data["seen"]) if isinstance(data, dict) and isinstance(data.get("seen"), list) else None

    async def _async_update_data(self) -> dict:
        p = self.preferences
        start = date.fromisoformat(p[CONF_START_DATE]) if p[CONF_START_DATE] else date.today()
        end = date.fromisoformat(p[CONF_END_DATE]) if p[CONF_END_DATE] else date.today() + timedelta(days=int(p[CONF_LOOKAHEAD]) - 1)
        if end < date.today():
            return {"matches": [], "last_checked": datetime.now(timezone.utc), "source": "expired_date_range"}
        start = max(start, date.today())
        end = min(end, date.today() + timedelta(days=60))
        try:
            client = SeatsMCPClient(async_get_clientsession(self.hass))
            result = await client.search(
                origins=p[CONF_ORIGINS].split(","),
                destinations=p[CONF_DESTINATIONS].split(","),
                start=start,
                end=end,
                cabin=p[CONF_CABIN],
                passengers=int(p[CONF_PASSENGERS]),
            )
            matches = normalize_results(
                result, cabin=p[CONF_CABIN], passengers=int(p[CONF_PASSENGERS]),
                max_points=int(p[CONF_MAX_POINTS]),
                origins=set(p[CONF_ORIGINS].split(",")),
                destinations=set(p[CONF_DESTINATIONS].split(",")),
                start=start, end=end,
            )
        except (MCPError, ValueError, TimeoutError, OSError) as err:
            raise UpdateFailed(str(err)) from err

        fingerprints = {self._fingerprint(item) for item in matches}
        if self._seen is not None and p[CONF_NOTIFY]:
            newly_found = [item for item in matches if self._fingerprint(item) not in self._seen]
            if newly_found:
                self._announce(newly_found)
        self._seen = fingerprints
        await self.store.async_save({"seen": sorted(fingerprints)})
        return {"matches": matches, "last_checked": datetime.now(timezone.utc), "source": "seats_aero_public_mcp"}

    @staticmethod
    def _fingerprint(item: dict) -> str:
        identity = [
            str(item.get(key) or "") for key in
            ("origin", "destination", "date", "cabin", "flight_number", "departure_time")
        ]
        return hashlib.sha256("|".join(identity).encode()).hexdigest()

    def _announce(self, matches: list[dict]) -> None:
        """Notify only on new matches (first successful scan becomes baseline)."""
        self.hass.bus.async_fire(
            EVENT_NEW_AWARDS, {"entry_id": self.entry.entry_id,
                               "watch": self.entry.title, "count": len(matches),
                               "flights": matches[:10]}
        )
        summary = "\n".join(
            f"- {m['date']} {m['origin']} → {m['destination']} "
            f"({m['cabin']}): {m['points'] if m['points'] is not None else 'ukjent antall'} poeng"
            for m in matches[:5]
        )
        persistent_notification.async_create(
            self.hass,
            f"{len(matches)} nye bonusreise-treff for {self.entry.title}\n{summary}\n"
            "Bekreft alltid faktisk tilgjengelighet og pris hos SAS før bestilling.",
            title="EuroBonus: nye bonusseter",
            notification_id=f"{DOMAIN}_{self.entry.entry_id}",
        )
