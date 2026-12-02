"""Bounded API polling with independent persisted alert state."""
import asyncio
from datetime import timedelta
import logging
from aiohttp import ClientError, ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .flight import FLIGHT_URL, parse_flights
from .search import URL, queries, parse, identity, satisfies_filters, matching, total_budget, notify_services, DEFAULTS

_LOGGER = logging.getLogger(__name__)

class TravelCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.entry = entry
        self.settings = {**DEFAULTS, **entry.data, **entry.options}
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.sent = {}
        self.favorites = {}
        self.favorite_store = Store(hass, 1, f"{DOMAIN}.favorites.{entry.entry_id}")
        self.favorite_lock = asyncio.Lock()
        self.last_success = None
        self.session = async_get_clientsession(hass)
        super().__init__(hass, _LOGGER, name=entry.title, update_interval=timedelta(minutes=self.settings["interval"]))

    async def async_load(self):
        data = await self.store.async_load()
        if isinstance(data, dict):
            self.sent = data.get("sent", {}) if isinstance(data.get("sent"), dict) else {}

        favorites = await self.favorite_store.async_load()
        if isinstance(favorites, dict):
            self.favorites = {k:v for k,v in favorites.items() if isinstance(k,str) and isinstance(v,dict)}

    async def async_toggle_favorite(self, key):
        async with self.favorite_lock:
            favorites = dict(self.favorites)
            if key in favorites:
                favorites.pop(key)
            else:
                if not self.last_update_success or (self.data or {}).get("status") != "ok":
                    raise ValueError("No current offers available")
                offer = next((o for o in self.data.get("offers", []) if o.get("hotel_key") == key), None)
                if not offer:
                    raise ValueError("Hotel not in current results")
                if len(favorites) >= 100:
                    raise ValueError("Maximum 100 favorites per search")
                favorites[key] = {k:offer[k] for k in ("hotel_name","country_name","country_code","destination_name","hotel_image","rating","guest_rating") if k in offer}
            await self.favorite_store.async_save(favorites)
            self.favorites = favorites
            self.async_update_listeners()

    async def _fetch(self, q):
        flight=self.settings.get("travel_type")=="flight"
        async with self.session.get(FLIGHT_URL if flight else URL, params=q, timeout=ClientTimeout(total=30), allow_redirects=False) as response:
            if response.status != 200:
                raise UpdateFailed(f"Restplass HTTP {response.status}")
            return (parse_flights if flight else parse)(await response.json())

    async def _search(self, qs, today):
        combined = {}
        for q in qs:
            for offer in await self._fetch(q):
                if not satisfies_filters(offer, self.settings, today):
                    continue
                key = identity(offer)
                if key not in combined or offer["total_price"] < combined[key]["total_price"]:
                    combined[key] = offer
        return sorted(combined.values(), key=lambda o: o["total_price"])

    async def _async_update_data(self):
        today = dt_util.now().date()
        if not self.settings["enabled"]:
            return {"status": "paused", "offers": [], "matches": []}
        qs = queries(self.settings, today)
        if not qs:
            return {"status": "expired", "offers": [], "matches": []}
        try:
            offers = await self._search(qs, today)
            candidates = [o for o in offers if matching(o, self.settings) and o["total_price"] < self.sent.get(identity(o), float("inf"))]
            if candidates:
                # Re-query only the applicable origin/country combination, once.
                candidate = candidates[0]
                specific = [q for q in qs if dict(q).get("origin_airport_code",dict(q).get("orig",candidate["origin_airport_code"])) == candidate["origin_airport_code"] and dict(q).get("country_iso",candidate.get("country_code")) == candidate.get("country_code") and dict(q).get("destination_airport_code",dict(q).get("dest",candidate.get("destination_airport_code"))) == candidate.get("destination_airport_code")]
                if specific:
                    # Do not bypass provider limits with rapid retry loops.
                    try:
                        verified = await self._search(specific[:1], today)
                    except (ClientError, asyncio.TimeoutError, ValueError, UpdateFailed) as exc:
                        _LOGGER.warning("Travel alert could not be rechecked: %s", type(exc).__name__)
                    else:
                        confirmed = next((o for o in verified if identity(o) == identity(candidate) and matching(o, self.settings) and o["total_price"] < self.sent.get(identity(o), float("inf"))), None)
                        if confirmed:
                            await self._alert(confirmed)
            self.last_success = dt_util.utcnow()
            return {"status": "ok", "offers": offers[:10], "favorite_offers": {key: next(o for o in offers if o.get("hotel_key") == key) for key in {o.get("hotel_key") for o in offers} if key}, "matches": [o for o in offers if matching(o, self.settings)], "count": len(offers)}
        except (ClientError, asyncio.TimeoutError, ValueError) as exc:
            raise UpdateFailed(f"Restplass lookup failed: {type(exc).__name__}") from exc

    async def _alert(self, offer):
        price = offer["total_price"]
        title = f"Reisetilbud: {offer['hotel_name']}"
        budget_label = f"{self.settings['budget']:,} kr per natt" if self.settings["budget_mode"] == "per_night" else f"{total_budget(self.settings):,} kr totalt"
        message = (f"{price:,} kr totalt · {offer['destination_name'] if 'destination_name' in offer else ''} · "
                   f"{offer['departure_date'][:10]} – {offer['return_date'][:10]} · "
                   f"{offer['origin_airport_code']} · {offer['supplier_name']}. "
                   f"Makspris: {budget_label}. Pris kan endres før booking.")
        try:
            await self.hass.services.async_call("persistent_notification", "create", {"title": title, "message": message + "\n\n" + offer["url"], "notification_id": f"{DOMAIN}_{self.entry.entry_id}"}, blocking=True)
            for service in notify_services(self.settings):
                data = {"url": offer["url"], "actions": [{"action": "URI", "title": "Se tilbud", "uri": offer["url"]}]}
                if offer.get("hotel_image"):
                    data["image"] = offer["hotel_image"]
                await self.hass.services.async_call("notify", service, {"title": title, "message": message, "data": data}, blocking=True)
        except Exception:
            _LOGGER.exception("Travel notification failed; will retry on a later successful search")
            return
        self.sent[identity(offer)] = price
        self.sent = dict(list(self.sent.items())[-250:])
        try:
            await self.store.async_save({"sent": self.sent})
        except Exception:
            _LOGGER.exception("Unable to persist travel alert history")
