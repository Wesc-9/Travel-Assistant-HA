"""SkyTeam candidates via documented Seats.aero Partner API.

A cached seat published for Flying Blue/Delta/Virgin Atlantic may not be
bookable by EuroBonus. Mileage prices are foreign-program prices and MUST
NOT be presented as SAS EuroBonus points.
"""
from __future__ import annotations
from datetime import datetime, timezone

CABINS = {"Y": "economy", "W": "premium_economy",
          "J": "business", "F": "first"}
SOURCES = {"flyingblue", "delta", "virginatlantic"}


class PartnerFormatError(ValueError):
    pass


def parse_partner_candidates(
    payload: dict, *, origin: str, destination: str,
    start: str, end: str, allowed_sources: set[str] | None = None,
    observed_at: datetime | None = None,
) -> list[dict]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise PartnerFormatError("Seats.aero response missing a data array.")
    allowed = allowed_sources or SOURCES
    timestamp = (observed_at or datetime.now(timezone.utc)).isoformat()
    best = {}
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        route = item.get("Route") or {}
        if not isinstance(route, dict):
            continue
        o = str(route.get("OriginAirport") or "").upper()
        d = str(route.get("DestinationAirport") or "").upper()
        source = str(route.get("Source") or "").lower()
        day = str(item.get("Date") or "")
        if (o, d) != (origin, destination) or source not in allowed:
            continue
        if not (start <= day <= end):
            continue
        for prefix, cabin in CABINS.items():
            if item.get(prefix + "Available") is not True:
                continue
            carriers = [
                x.strip().upper() for x in str(
                    item.get(prefix + "Airlines") or "").split(",") if x.strip()
            ]
            # We want partners, not the same SAS-only result counted twice.
            if not carriers or all(c == "SK" for c in carriers):
                continue
            raw = item.get(prefix + "RemainingSeats")
            seats = raw if type(raw) is int and raw > 0 else None
            row = {
                "origin": o, "destination": d, "date": day, "cabin": cabin,
                "operating_carriers": carriers, "seats_confirmed": seats,
                "seat_count_unknown": seats is None, "source_program": source,
                "points": None, "points_source": "not_eurobonus",
                "observed_at": timestamp,
                "bookable_with_eurobonus": "not_verified",
            }
            key = (o, d, day, cabin, tuple(carriers))
            current = best.get(key)
            if current is None or (seats or 0) > (current["seats_confirmed"] or 0):
                best[key] = row
    return list(best.values())
