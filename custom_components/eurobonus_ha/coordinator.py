"""Bounded, time-windowed searches running inside Home Assistant only."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import asyncio
import logging

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import DOMAIN, DEFAULTS
from .engine import (
    inside_window, selected_dates, scheduled_batch, deduplicate_offers,
    deduplicate_partners, below_budget, new_low_price_alerts,
    award_scan_window, flight_within_stops,
)
from .offers import parse_offers, OfferFormatError
from .award_cache import (
    parse_eurobonus_summaries, parse_eurobonus_trips, EuroBonusAwardFormatError,
)
from .partners import parse_partner_candidates, PartnerFormatError
from .transport import (
    get_offers, get_partner_candidates,
    get_eurobonus_cached, get_eurobonus_trips, FeedError,
)

_LOGGER = logging.getLogger(__name__)


class EuroBonusCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry, options: dict) -> None:
        self.entry = entry
        self.options = {**DEFAULTS, **options}
        self.store = Store(hass, 1, f"{DOMAIN}_v2_{entry.entry_id}")
        self.state: dict = {}
        self._scan_lock = asyncio.Lock()
        super().__init__(
            hass, _LOGGER,
            name=f"EuroBonus HA {entry.title}",
            update_interval=timedelta(minutes=15),
        )

    async def async_initialize(self) -> None:
        saved = await self.store.async_load()
        self.state = saved if isinstance(saved, dict) else {}
        self.state.setdefault("offers", [])
        self.state.setdefault("award_offers", [])
        self.state.setdefault("award_cursor", 0)
        self.state.setdefault("trip_candidate_cursor", 0)
        self.state.setdefault("partners", [])
        self.state.setdefault("lowest_seen", {})
        self.state.setdefault("cursor", 0)
        self.state.setdefault("today_requests", 0)
        self.state.setdefault("request_date", "")
        self.state.setdefault("has_baseline", False)
        self.state.setdefault("last_scan_at", "")
        self.state.setdefault("last_scan_error", "")
        self.state.setdefault("last_source_status", "unconfigured")
        # A filter edit creates a new watch: old prices and seen-alert baselines
        # from the previous route/cabin/budget must not suppress fresh matches.
        filter_signature = "|".join(str(self.options[k]) for k in (
            "origin", "destination", "date_from", "date_to", "return_date",
            "lookahead_days", "cabin", "passengers", "max_points", "max_stops",
        ))
        if self.state.get("filter_signature") != filter_signature:
            self.state["filter_signature"] = filter_signature
            self.state["offers"] = []
            self.state["award_offers"] = []
            self.state["partners"] = []
            self.state["lowest_seen"] = {}
            self.state["has_baseline"] = False
            self.state["cursor"] = 0
            self.state["award_cursor"] = 0
            self.state["trip_candidate_cursor"] = 0
            self.state["last_scan_at"] = ""

    def _view(self, status: str) -> dict:
        settings = self.options
        valid_dates = set(selected_dates(settings, dt_util.now().date()))
        offers = [
            r for r in self.state["offers"]
            if (r.get("cabin") == settings["cabin"] or settings["cabin"] == "any")
            and r.get("seats", 0) >= settings["passengers"]
            and r.get("date") in valid_dates
            and r.get("origin") == settings["origin"]
            and r.get("destination") == settings["destination"]
            and r.get("direction") == "outbound"
            and (r.get("stops") is None or
                 flight_within_stops(r, int(settings["max_stops"])))
        ]
        ceiling = int(settings["max_points"])
        # Cached EuroBonus awards are separate from regular SAS Light/Flex offers.
        # A successful historical scan does NOT mean seats are still bookable.
        from datetime import datetime as _datetime
        now_utc = dt_util.utcnow()
        def recent(row):
            try:
                ts = _datetime.fromisoformat(row["observed_at"])
                return (now_utc - ts).total_seconds() <= 48 * 3600
            except (ValueError, TypeError, KeyError):
                return False
        award_offers = [
            r for r in self.state["award_offers"]
            if r.get("date") in valid_dates
            and r.get("origin") == settings["origin"]
            and r.get("destination") == settings["destination"]
            and (r.get("cabin") == settings["cabin"] or settings["cabin"] == "any")
            and r.get("seats", 0) >= int(settings["passengers"])
            and flight_within_stops(r, int(settings["max_stops"]))
            and recent(r)
        ]
        award_deals = [
            r for r in award_offers
            if below_budget(r, ceiling, int(settings["passengers"]), settings["cabin"])
        ]
        award_deals.sort(key=lambda r: (r["points"], r["date"]))
        deals = [
            r for r in offers
            if below_budget(r, ceiling, int(settings["passengers"]),
                            settings["cabin"])
        ]
        deals.sort(key=lambda r: (r["points"], r["date"]))
        return {
            "status": status,
            "offers": sorted(offers, key=lambda r: (r["points"], r["date"]))[:250],
            "deals": deals[:100],
            "award_offers": sorted(award_offers, key=lambda r: (r["points"], r["date"]))[:250],
            "award_deals": award_deals[:100],
            "partner_candidates": self.state["partners"][:250],
            "last_scan_at": self.state["last_scan_at"],
            "last_error": self.state["last_scan_error"],
            "provider_status": self.state["last_source_status"],
            "requests_today": self.state["today_requests"],
            "request_limit": int(settings["max_requests_per_day"]),
            "configured": bool(settings["offer_feed_url"] or (settings["enable_eurobonus_awards"] and settings["skyteam_api_key"])),
            "eurobonus_cached_enabled": bool(settings["enable_eurobonus_awards"] and settings["skyteam_api_key"]),
            "skyteam_enabled": bool(settings["enable_skyteam"]
                                    and settings["skyteam_api_key"]),
        }

    async def _async_update_data(self) -> dict:
        return await self._scan(force=False)

    async def async_manual_scan(self) -> None:
        result = await self._scan(force=True)
        self.async_set_updated_data(result)

    async def _scan(self, *, force: bool) -> dict:
        async with self._scan_lock:
            return await self._scan_locked(force=force)

    async def _scan_locked(self, *, force: bool) -> dict:
        options = self.options
        now = dt_util.now()
        today = now.date()
        if self.state["request_date"] != today.isoformat():
            self.state["request_date"] = today.isoformat()
            self.state["today_requests"] = 0
        if not force and not inside_window(
            now.time(), options["scan_start"], options["scan_end"]
        ):
            return self._view("outside_scan_window")
        if not options["offer_feed_url"] and not (
            options["enable_skyteam"] and options["skyteam_api_key"]
        ) and not (
            options["enable_eurobonus_awards"] and options["skyteam_api_key"]
        ):
            self.state["last_source_status"] = "awaiting_authorized_provider"
            return self._view("not_configured")
        last_text = self.state.get("last_scan_at") or ""
        if not force and last_text:
            try:
                last = datetime.fromisoformat(last_text)
                if (now.astimezone(timezone.utc) - last).total_seconds() < (
                    int(options["scan_interval_minutes"]) * 60
                ):
                    return self._view("waiting_for_interval")
            except ValueError:
                pass
        if self.state["today_requests"] >= int(options["max_requests_per_day"]):
            return self._view("daily_request_limit")
        session = async_get_clientsession(self.hass)
        found: list[dict] = []
        found_awards: list[dict] = []
        partners: list[dict] = []
        errors = []
        remaining = int(options["max_requests_per_day"]) - self.state["today_requests"]
        dates, next_cursor = scheduled_batch(options, today, int(self.state["cursor"]))
        successful_requests = 0
        if options["offer_feed_url"]:
            for travel_date in dates[:remaining]:
                self.state["today_requests"] += 1
                try:
                    payload = await get_offers(
                        session, options["offer_feed_url"], options["offer_feed_token"],
                        origin=options["origin"], destination=options["destination"],
                        date=travel_date, return_date=options["return_date"],
                        passengers=int(options["passengers"]),
                    )
                    results = parse_offers(
                        payload, origin=options["origin"],
                        destination=options["destination"],
                        outbound_date=travel_date, return_date=options["return_date"],
                        adults=int(options["passengers"]),
                    )
                    found.extend(results)
                    successful_requests += 1
                except (FeedError, OfferFormatError, ValueError) as exc:
                    errors.append(f"Offers {travel_date}: {exc}")
            self.state["cursor"] = next_cursor
        if (options["enable_eurobonus_awards"] and options["skyteam_api_key"]
                and self.state["today_requests"] < int(options["max_requests_per_day"])):
            start, end, next_cursor = award_scan_window(
                options, today, int(self.state["award_cursor"])
            )
            if start:
                self.state["today_requests"] += 1
                try:
                    payload = await get_eurobonus_cached(
                        session, options["skyteam_api_key"],
                        origin=options["origin"], destination=options["destination"],
                        start=start, end=end,
                    )
                    candidates = parse_eurobonus_summaries(
                        payload, origin=options["origin"],
                        destination=options["destination"], start=start, end=end,
                        cabin=options["cabin"], adults=int(options["passengers"]),
                        max_points=int(options["max_points"]),
                    )
                    if payload.get("hasMore") is True:
                        errors.append("EuroBonus cache page truncated; narrower date window recommended.")
                    candidate_cursor = int(self.state["trip_candidate_cursor"])
                    ordered = (
                        candidates[candidate_cursor % len(candidates):] +
                        candidates[:candidate_cursor % len(candidates)]
                        if candidates else []
                    )
                    detail_limit = int(options["max_trip_checks_per_scan"])
                    self.state["trip_candidate_cursor"] = candidate_cursor + min(
                        detail_limit, len(candidates)
                    )
                    for candidate in ordered[:detail_limit]:
                        if self.state["today_requests"] >= int(options["max_requests_per_day"]):
                            break
                        self.state["today_requests"] += 1
                        try:
                            trip_payload = await get_eurobonus_trips(
                                session, options["skyteam_api_key"],
                                candidate["availability_id"],
                            )
                            exact = parse_eurobonus_trips(
                                trip_payload, candidate=candidate,
                                adults=int(options["passengers"]),
                                max_points=int(options["max_points"]),
                            )
                            found_awards.extend(
                                t for t in exact
                                if flight_within_stops(t, int(options["max_stops"]))
                            )
                        except (FeedError, EuroBonusAwardFormatError, ValueError) as exc:
                            errors.append(f"EuroBonus trips {candidate['date']}: {exc}")
                    self.state["award_cursor"] = next_cursor
                    successful_requests += 1
                except (FeedError, EuroBonusAwardFormatError, ValueError) as exc:
                    errors.append(f"EuroBonus cached {start}..{end}: {exc}")
        if (options["enable_skyteam"] and options["skyteam_api_key"]
                and self.state["today_requests"] < int(options["max_requests_per_day"])):
            days = selected_dates(options, today)
            if days:
                self.state["today_requests"] += 1
                try:
                    payload = await get_partner_candidates(
                        session, options["skyteam_api_key"],
                        origin=options["origin"], destination=options["destination"],
                        start=days[0], end=days[-1],
                    )
                    partners = parse_partner_candidates(
                        payload, origin=options["origin"],
                        destination=options["destination"],
                        start=days[0], end=days[-1],
                        allowed_sources=set(options["skyteam_sources"].split(",")),
                    )
                    successful_requests += 1
                except (FeedError, PartnerFormatError, ValueError) as exc:
                    errors.append(f"SkyTeam: {exc}")
        old_has_baseline = bool(self.state["has_baseline"])
        if successful_requests:
            seen, alerts = new_low_price_alerts(
                self.state["lowest_seen"], [*found, *found_awards],
                ceiling=int(options["max_points"]),
                passengers=int(options["passengers"]),
                cabin=options["cabin"],
                first_scan=not old_has_baseline,
                notify_on_first_scan=bool(options["notify_initial_matches"]),
            )
            self.state["lowest_seen"] = seen
            self.state["offers"] = deduplicate_offers(self.state["offers"], found)
            self.state["award_offers"] = deduplicate_offers(self.state["award_offers"], found_awards)
            self.state["partners"] = deduplicate_partners(self.state["partners"], partners)
            self.state["has_baseline"] = True
            for item in alerts[:5]:
                await self._notify(item)
        self.state["last_scan_at"] = dt_util.utcnow().isoformat()
        self.state["last_scan_error"] = "; ".join(errors)[:500]
        self.state["last_source_status"] = (
            "partial" if errors and successful_requests else
            "error" if errors else "ok"
        )
        await self.store.async_save(self.state)
        return self._view(self.state["last_source_status"])

    async def _notify(self, row: dict) -> None:
        """Only observed exact provider quotes within budget get an alert."""
        kind = ("SAS EuroBonus-bonusreise (Seats.aero cache)" if
                row["source"] == "seats_aero_eurobonus_cached" else
                "Ordinær SAS-poengbillett")
        flight_ids = ", ".join(row.get("flight_numbers") or [])
        message = (
            f"{row['origin']}–{row['destination']} {row['date']}: "
            f"{row['points']:,} poeng per voksen, {row['cabin']}, "
            f"{row.get('stops', '?')} mellomlandinger. "
            f"{flight_ids}. {kind}. Kontroller pris og seter hos SAS."
        ).replace(",", " ")
        persistent_notification.async_create(
            self.hass, message, title="EuroBonus: poengtilbud",
            notification_id=f"{DOMAIN}_fare_{row['id']}",
        )
        self.hass.bus.async_fire(f"{DOMAIN}_new_low_points", {
            "route": f"{row['origin']}-{row['destination']}",
            "date": row["date"], "points": row["points"],
            "cabin": row["cabin"], "fare_family": row["fare_family"],
            "source": row["source"], "flights": row.get("flight_numbers", []),
            "stops": row.get("stops"),
        })
        notify = self.options.get("notify_service") or ""
        if notify and self.hass.services.has_service("notify", notify):
            try:
                await self.hass.services.async_call(
                    "notify", notify, {"title": "EuroBonus – poengtilbud",
                                       "message": message}, blocking=False,
                )
            except Exception:
                _LOGGER.exception("EuroBonus notification could not be delivered")
