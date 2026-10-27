"""Pure scheduling and observation logic; no Home Assistant imports."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from .const import MAX_DATE_RANGE, MAX_OFFERS_PER_CACHE, MAX_SEAT_ROWS_PER_CACHE


def inside_window(local_clock: time, from_clock: str, to_clock: str) -> bool:
    start = time.fromisoformat(from_clock)
    end = time.fromisoformat(to_clock)
    if start == end:
        return False
    if start < end:
        return start <= local_clock < end
    return local_clock >= start or local_clock < end


def selected_dates(settings: dict, today: date) -> list[str]:
    first = date.fromisoformat(settings["date_from"]) if settings["date_from"] else today
    last = (
        date.fromisoformat(settings["date_to"])
        if settings["date_to"]
        else today + timedelta(days=int(settings["lookahead_days"]) - 1)
    )
    first = max(first, today)
    last = min(last, today + timedelta(days=MAX_DATE_RANGE - 1))
    if first > last:
        return []
    return [(first + timedelta(days=i)).isoformat()
            for i in range((last-first).days+1)]


def scheduled_batch(settings: dict, today: date, cursor: int) -> tuple[list[str], int]:
    days = selected_dates(settings, today)
    if not days:
        return [], 0
    length = min(len(days), max(1, int(settings["batch_days"])))
    start = cursor % len(days)
    chosen = [days[(start+i) % len(days)] for i in range(length)]
    return chosen, (start+length) % len(days)


def deduplicate_offers(current: list[dict], incoming: list[dict]) -> list[dict]:
    """Keep the latest quote for each *exact* itinerary and fare family.

    A fare may change from 15,000 to 11,210 points without changing its
    route/family/class. Older quotes are not considered still available.
    """
    indexed = {}
    for row in current + incoming:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        key = (
            row.get("origin"), row.get("destination"), row.get("date"),
            row.get("direction"), row.get("cabin"), row.get("fare_family"),
            row.get("booking_class"), tuple(row.get("flight_numbers") or []),
            tuple(row.get("via") or []),
        )
        indexed[key] = row
    return sorted(
        indexed.values(), key=lambda r: (
            r.get("date") or "", r.get("points") or 0
        )
    )[-MAX_OFFERS_PER_CACHE:]


def deduplicate_partners(current: list[dict], incoming: list[dict]) -> list[dict]:
    indexed = {}
    for item in current + incoming:
        if not isinstance(item, dict):
            continue
        key = (item.get("origin"), item.get("destination"),
               item.get("date"), item.get("cabin"),
               ",".join(item.get("operating_carriers") or []))
        indexed[key] = item
    return list(indexed.values())[-MAX_SEAT_ROWS_PER_CACHE:]


def below_budget(quote: dict, ceiling: int, passengers: int, cabin: str) -> bool:
    return (
        type(quote.get("points")) is int and
        ceiling > 0 and quote["points"] <= ceiling and
        quote.get("points_basis") == "per_adult" and
        quote.get("seats", 0) >= passengers and
        (cabin == "any" or quote.get("cabin") == cabin)
    )


def new_low_price_alerts(
    prior: dict[str, int], offers: list[dict], *,
    ceiling: int, passengers: int, cabin: str,
    first_scan: bool,
    notify_on_first_scan: bool = False,
) -> tuple[dict[str, int], list[dict]]:
    """Alerts on observed fare becoming newly cheaper than previous seen.

    Initial-match alerts are opt-in. Do not alert on estimates, missing
    prices, or SkyTeam's foreign-program mileage amounts.
    """
    history = dict(prior)
    alerts = []
    for offer in offers:
        if not offer.get("id") or not isinstance(offer.get("flight_numbers"), list):
            continue
        key = "|".join(map(str, (
            offer.get("source"), offer.get("origin"), offer.get("destination"),
            offer.get("date"), offer.get("direction"), offer.get("cabin"),
            offer.get("fare_family"), offer.get("booking_class"),
            ",".join(offer["flight_numbers"]),
        )))
        price = offer.get("points")
        if type(price) is not int or price <= 0:
            continue
        previous = history.get(key)
        if previous is None or price < previous:
            history[key] = price
            if (not first_scan or notify_on_first_scan) and below_budget(
                offer, ceiling, passengers, cabin
            ):
                alerts.append(offer)
    # Bound persisted history for small Home Assistant installations.
    if len(history) > 4000:
        history = dict(list(history.items())[-4000:])
    return history, alerts


def award_scan_window(settings: dict, today: date, cursor: int) -> tuple[str, str, int]:
    """Rotate non-overlapping date windows across configured dates."""
    days = selected_dates(settings, today)
    if not days:
        return "", "", 0
    start = cursor % len(days)
    size = min(int(settings["seats_window_days"]), len(days) - start)
    return days[start], days[start + size - 1], (start + size) % len(days)


def flight_within_stops(offer: dict, max_stops: int) -> bool:
    """Unknown stop count cannot satisfy a connection limit."""
    stops = offer.get("stops")
    return type(stops) is int and 0 <= stops <= max_stops
