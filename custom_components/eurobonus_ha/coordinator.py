"""Scheduled EuroBonus searches, deduplication and HA events."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.components import persistent_notification

from .const import (
    CONF_CABIN, CONF_DESTINATIONS, CONF_END_DATE, CONF_INTERVAL,
    CONF_LOOKAHEAD, CONF_MAX_POINTS, CONF_MIN_POINTS, CONF_DEAL_THRESHOLD,
    CONF_REFERENCE_POINTS, CONF_ONLY_DEALS, CONF_NOTIFY_ONLY_DEALS,
    CONF_NOTIFY, CONF_ORIGINS, CONF_PASSENGERS, CONF_START_DATE,
    DEFAULTS, DOMAIN, EVENT_NEW_AWARDS, EVENT_DEALS,
)
from .mcp import MCPError, SeatsMCPClient, normalize_results

_LOGGER = logging.getLogger(__name__)


class EurobonusCoordinator(DataUpdateCoordinator):
    """One polling coordinator per independently configured route watch."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.preferences = {**DEFAULTS, **entry.data, **entry.options}
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._seen_prices: dict[str, int | None] | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"EuroBonus {entry.title}",
            update_interval=timedelta(hours=max(6, int(self.preferences[CONF_INTERVAL]))),
        )

    async def async_initialize(self) -> None:
        """Restore previous successful scans, avoiding restart alert storms."""
        data = await self.store.async_load()
        if isinstance(data, dict) and isinstance(data.get("prices"), dict):
            self._seen_prices = data["prices"]
        elif isinstance(data, dict) and isinstance(data.get("seen"), list):
            # Compatibility with v0.1.0: known IDs, but no historic prices available.
            self._seen_prices = {key: None for key in data["seen"]}
        else:
            self._seen_prices = None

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
                min_points=int(p[CONF_MIN_POINTS]),
                deal_threshold_points=int(p[CONF_DEAL_THRESHOLD]),
                reference_points=int(p[CONF_REFERENCE_POINTS]),
                only_deals=bool(p[CONF_ONLY_DEALS]),
                origins=set(p[CONF_ORIGINS].split(",")),
                destinations=set(p[CONF_DESTINATIONS].split(",")),
                start=start, end=end,
            )
        except (MCPError, ValueError, TimeoutError, OSError) as err:
            raise UpdateFailed(str(err)) from err

        current = {self._fingerprint(item): item["points"] for item in matches}
        if self._seen_prices is not None and p[CONF_NOTIFY]:
            previous = self._seen_prices
            new = [item for item in matches if self._fingerprint(item) not in previous]
            if p[CONF_NOTIFY_ONLY_DEALS]:
                new = [item for item in new if item["is_deal"]]
            if new:
                self._announce(new)
            drops = [
                item for item in matches
                if self._fingerprint(item) in previous
                and previous[self._fingerprint(item)] is not None
                and item["points"] is not None
                and item["points"] < previous[self._fingerprint(item)]
                and item["is_deal"]
            ]
            if drops:
                self._announce_price_drops(drops)
        self._seen_prices = current
        await self.store.async_save({"prices": current})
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
        if any(m["is_deal"] for m in matches):
            self.hass.bus.async_fire(EVENT_DEALS, {
                "entry_id": self.entry.entry_id,
                "watch": self.entry.title,
                "count": sum(m["is_deal"] for m in matches),
                "flights": [m for m in matches if m["is_deal"]][:10],
                "reason": "new_availability",
            })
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

    def _announce_price_drops(self, matches: list[dict]) -> None:
        """Notify when a previously seen flight falls below the configured deal ceiling."""
        self.hass.bus.async_fire(
            EVENT_DEALS, {
                "entry_id": self.entry.entry_id,
                "watch": self.entry.title,
                "count": len(matches),
                "flights": matches[:10],
                "reason": "price_drop",
            },
        )
        summary = "\\n".join(
            f"- {m['date']} {m['origin']} → {m['destination']}: {m['points']:,} poeng"
            for m in matches[:5]
        )
        persistent_notification.async_create(
            self.hass,
            f"Poengprisen er redusert for {len(matches)} bonusreise(r):\\n{summary}\\n"
            "Kontroller tilgjengeligheten hos SAS før bestilling.",
            title="EuroBonus: lavere poengpris",
            notification_id=f"{DOMAIN}_deals_{self.entry.entry_id}",
        )
