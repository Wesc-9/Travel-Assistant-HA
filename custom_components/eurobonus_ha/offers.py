"""Independent parser for offers returned by an *authorized* SAS-format feed.

In particular, do not collapse LIGHT and BONUS into one Economy product,
do not infer a quote from a published points table, and never synthesize a
round-trip total by adding unrelated legs.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from typing import Any
import json

CABINS = {
    "ECONOMY": "economy",
    "PREMIUM": "premium_economy",
    "PREMIUM ECONOMY": "premium_economy",
    "BUSINESS": "business",
    "FIRST": "first",
}


class OfferFormatError(ValueError):
    """Unrecognized provider response; must not mean 'zero availability'."""


def positive_integer(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not float(value).is_integer() or value <= 0 or value > 10_000_000:
        return None
    return int(value)


def _values(container: Any) -> list[dict]:
    if isinstance(container, dict):
        return [v for v in container.values() if isinstance(v, dict)]
    if isinstance(container, list):
        return [v for v in container if isinstance(v, dict)]
    return []


def _ident(entry: dict, key: str) -> str:
    value = entry.get(key)
    if isinstance(value, dict):
        return str(value.get("code") or "").upper()
    return str(value or "").upper()


def _segments(flight: dict) -> list[dict]:
    result = []
    for segment in flight.get("segments") or []:
        if not isinstance(segment, dict):
            continue
        carrier = _ident(segment, "marketingCarrier")
        number = str(segment.get("flightNumber") or "")
        full = carrier + number if carrier and number else None
        result.append({
            "flight_number": full,
            "origin": _ident(segment, "departureAirport") or None,
            "destination": _ident(segment, "arrivalAirport") or None,
            "departure_time": segment.get("departureDateTimeInLocal")
                 or segment.get("startTimeInLocal"),
            "arrival_time": segment.get("arrivalDateTimeInLocal")
                 or segment.get("endTimeInLocal"),
            "operating_carrier": _ident(segment, "operatingCarrier") or None,
        })
    return result[:8]


def parse_offers(
    payload: dict,
    *,
    origin: str,
    destination: str,
    outbound_date: str,
    return_date: str = "",
    fetched_at: datetime | None = None,
    adults: int = 1,
) -> list[dict]:
    """Extract actual provider-returned price amounts; never scrape SAS.

    The provider must attest to its own authorization. An offer is *observed*
    when fetched, but never guaranteed bookable until checked at checkout.
    Price fields may be per-booking for multiple adults, so do not invent
    'points per adult' except when adults == 1 or explicitly labelled.
    """
    if not isinstance(payload, dict):
        raise OfferFormatError("Provider response must be a JSON object.")
    if "errors" in payload and not payload.get("outboundFlights"):
        raise OfferFormatError("Provider returned an error, not a verified empty result.")
    if "outboundFlights" not in payload:
        raise OfferFormatError("Missing outboundFlights; source is not a SAS Offers feed.")
    fetched = (fetched_at or datetime.now(timezone.utc)).isoformat()
    output: list[dict] = []
    seen: set[str] = set()
    parts = [
        ("outbound", payload.get("outboundFlights"), origin, destination, outbound_date),
        ("inbound", payload.get("inboundFlights"), destination, origin, return_date),
    ]
    for direction, flights, first, last, day in parts:
        if direction == "inbound" and not return_date:
            continue
        for flight in _values(flights):
            actual_from = _ident(flight, "origin") or first
            actual_to = _ident(flight, "destination") or last
            if (actual_from, actual_to) != (first, last):
                continue
            segments = _segments(flight)
            via = [s["destination"] for s in segments[:-1] if s["destination"]]
            for cabin_label, families in (flight.get("cabins") or {}).items():
                cabin = CABINS.get(str(cabin_label).upper())
                if not cabin or not isinstance(families, dict):
                    continue
                for family_label, family in families.items():
                    if not isinstance(family, dict):
                        continue
                    family_name = str(family_label).upper()
                    for product in _values(family.get("products")):
                        price = product.get("price") or {}
                        if not isinstance(price, dict):
                            continue
                        points = positive_integer(price.get("points"))
                        cash = price.get("basePrice", 0)
                        if points is None or type(cash) not in (int, float) or cash != 0:
                            continue
                        for fare in _values(product.get("fares")):
                            seats = positive_integer(fare.get("avlSeats"))
                            if seats is None:
                                continue
                            booking_class = str(fare.get("bookingClass") or "").upper()
                            ident = [direction, first, last, day, cabin,
                                     family_name, booking_class, segments, points]
                            fingerprint = sha256(
                                json.dumps(ident, sort_keys=True, default=str).encode()
                            ).hexdigest()[:24]
                            if fingerprint in seen:
                                continue
                            seen.add(fingerprint)
                            output.append({
                                "id": fingerprint,
                                "origin": first, "destination": last, "date": day,
                                "direction": direction, "cabin": cabin,
                                "fare_family": family_name,
                                "fare_type": "sas_bonus" if "BONUS" in family_name else "regular_points",
                                "booking_class": booking_class,
                                "points": points,
                                "points_basis": ("per_adult" if adults == 1 or
                                    price.get("perAdult") is True else "booking_or_unknown"),
                                "base_cash": 0,
                                "seats": seats,
                                "flight_numbers": [s["flight_number"] for s in segments
                                                   if s["flight_number"]],
                                "segments": segments, "via": via,
                                "stops": len(via) if segments else None,
                                "source": "authorized_sas_offers_feed",
                                "observed_at": fetched,
                                "availability_confirmed": False,
                                "round_trip_total_verified": False,
                            })
    return output
