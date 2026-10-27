"""Automated SAS EuroBonus award monitoring using official Seats.aero Partner API.

Cached results are not a live SAS booking quote and must never be labeled
'regular SAS Economy Light' or equal to SAS bookingFlow=points offers.

Search summaries identify candidates. Alerts require trip-level MileageCost,
RemainingSeats and flight segments from GET /partnerapi/trips/{id}; the summary
minimum fare and summary maximum seats may refer to different itineraries.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json

CABIN_PREFIX = {"Y": "economy", "W": "premium_economy", "J": "business", "F": "first"}
SUPPORTED_EUROBONUS_CABINS = ("Y", "J")


class EuroBonusAwardFormatError(ValueError):
    pass


def _miles(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and value.isdecimal():
        value = int(value)
    if type(value) is not int or not 0 < value < 5_000_000:
        return None
    return value


def _seats(value: object) -> int | None:
    return value if type(value) is int and value > 0 else None


def parse_eurobonus_summaries(
    payload: dict, *, origin: str, destination: str, start: str, end: str,
    cabin: str, adults: int, max_points: int,
) -> list[dict]:
    """Identify cached EuroBonus availability IDs worth detailed verification."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise EuroBonusAwardFormatError("No valid Seats.aero cached-search data array")
    output: list[dict] = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        route = item.get("Route") or {}
        if not isinstance(route, dict):
            continue
        source = str(route.get("Source") or item.get("Source") or "").lower()
        day = str(item.get("Date") or "")
        if source != "eurobonus" or (
            str(route.get("OriginAirport") or "").upper(),
            str(route.get("DestinationAirport") or "").upper()
        ) != (origin, destination) or not start <= day <= end:
            continue
        availability_id = item.get("ID")
        if not isinstance(availability_id, str) or not availability_id:
            continue
        for prefix in SUPPORTED_EUROBONUS_CABINS:
            current_cabin = CABIN_PREFIX[prefix]
            if cabin not in ("any", current_cabin):
                continue
            if item.get(prefix + "Available") is not True:
                continue
            # Important: summary cost and seat count are not guaranteed
            # to refer to the same flight. This is NOT an alertable quote.
            cost = _miles(item.get(prefix + "MileageCost"))
            seats = _seats(item.get(prefix + "RemainingSeats"))
            if cost is None or seats is None or seats < adults:
                continue
            if max_points > 0 and cost > max_points:
                # Summary cost is the minimum, so no trips within budget.
                continue
            output.append({
                "availability_id": availability_id,
                "origin": origin, "destination": destination,
                "date": day, "cabin": current_cabin,
                "indicative_points": cost,
                "summary_seats": seats,
                "last_source_update": str(item.get("UpdatedAt") or ""),
            })
    return sorted(output, key=lambda row: (
        row["indicative_points"], row["date"], row["availability_id"]
    ))


def parse_eurobonus_trips(
    payload: dict, *, candidate: dict, adults: int, max_points: int,
    fetched_at: datetime | None = None,
) -> list[dict]:
    """Extract exact trip-level cached EuroBonus mileage quotes.

    Do not claim bookability at SAS: only the cached provider data is observed.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise EuroBonusAwardFormatError("Trips response is not a data array")
    observed = (fetched_at or datetime.now(timezone.utc)).isoformat()
    rows: list[dict] = []
    for trip in payload["data"]:
        if not isinstance(trip, dict):
            continue
        source = str(trip.get("Source") or "").lower()
        if source != "eurobonus" or str(trip.get("Cabin") or "").lower() != candidate["cabin"]:
            continue
        points = _miles(trip.get("MileageCost"))
        seats = _seats(trip.get("RemainingSeats"))
        if points is None or seats is None or seats < adults:
            continue
        if max_points > 0 and points > max_points:
            continue
        segments = []
        raw = trip.get("AvailabilitySegments") or []
        if not isinstance(raw, list):
            continue
        for seg in sorted((s for s in raw if isinstance(s, dict)),
                          key=lambda s: s.get("Order") if isinstance(s.get("Order"), int) else 99):
            number = str(seg.get("FlightNumber") or "").strip().upper()
            airport_from = str(seg.get("OriginAirport") or "").strip().upper()
            airport_to = str(seg.get("DestinationAirport") or "").strip().upper()
            if not number or not airport_from or not airport_to:
                segments = []
                break
            segments.append({
                "flight_number": number,
                "origin": airport_from, "destination": airport_to,
                "departure_time": seg.get("DepartsAt"),
                "arrival_time": seg.get("ArrivesAt"),
                "cabin": str(seg.get("Cabin") or candidate["cabin"]),
            })
        if not segments or len(segments) > 8:
            # Avoid alerts for undetermined route or airline connections.
            continue
        if (segments[0]["origin"], segments[-1]["destination"]) != (
            candidate["origin"], candidate["destination"]
        ):
            continue
        # Match the departure date shown in a trip with the watched date.
        first_departure = segments[0].get("departure_time")
        if (isinstance(first_departure, str) and "T" in first_departure
                and first_departure.split("T", 1)[0] != candidate["date"]):
            continue
        if any(
            a["destination"] != b["origin"]
            for a, b in zip(segments, segments[1:])
        ):
            continue
        numbers = [seg["flight_number"] for seg in segments]
        via = [seg["destination"] for seg in segments[:-1]]
        fingerprint = sha256(json.dumps([
            candidate["date"], candidate["cabin"], numbers, points, seats
        ], sort_keys=True).encode()).hexdigest()[:24]
        rows.append({
            "id": fingerprint, "origin": candidate["origin"],
            "destination": candidate["destination"], "date": candidate["date"],
            "direction": "outbound", "cabin": candidate["cabin"],
            "fare_family": "SAS EUROBONUS AWARD (CACHED)",
            "fare_type": "sas_bonus", "booking_class": "",
            "points": points, "points_basis": "per_adult",
            "base_cash": None, "seats": seats,
            "flight_numbers": numbers, "segments": segments,
            "via": via, "stops": len(via),
            "source": "seats_aero_eurobonus_cached",
            "observed_at": observed,
            "source_updated_at": (str(trip.get("UpdatedAt") or
                candidate.get("last_source_update") or "") or None),
            "availability_confirmed": False,
            "round_trip_total_verified": False,
            "product_is_regular_light": False,
            "booking_verification_required": True,
        })
    return rows
