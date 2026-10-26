"""Verified itinerary details, comfort filters and cross-provider reconciliation.

Segments are never invented by combining unrelated awards or hub flights.
Unknown connection times do not satisfy a positive layover limit.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

WINDOWS = {
    "any": None,
    "early": (0, 6),
    "morning": (6, 12),
    "afternoon": (12, 18),
    "evening": (18, 24),
}


def parse_segments(raw: Any) -> list[dict]:
    """Parse ericmj/awardflights segment data without executing their code."""
    if not isinstance(raw, str) or not raw.strip():
        return []
    output = []
    for text in raw.split(";")[:12]:
        fields = [part.strip() for part in text.split("|")]
        # flight_number|departure|arrival|departure_time|arrival_time|
        # duration|marketing_carrier|operating_carrier
        if len(fields) < 8:
            continue
        output.append({
            "flight_number": fields[0] or None,
            "origin": fields[1] or None,
            "destination": fields[2] or None,
            "departure": fields[3] or None,
            "arrival": fields[4] or None,
            "duration_minutes": _integer(fields[5]),
            "marketing_carrier": fields[6] or None,
            "operating_carrier": fields[7] or None,
        })
    return output


def _integer(value: Any) -> int | None:
    try:
        result = int(value)
        return result if result >= 0 else None
    except (ValueError, TypeError):
        return None


def parse_layovers(raw: Any) -> list[dict]:
    """Parse 'OSL|75;CPH|120' into known transfer airports and minutes."""
    if not isinstance(raw, str) or not raw.strip():
        return []
    result = []
    for item in raw.split(";")[:10]:
        if not item.strip():
            continue
        code, _, minutes = item.partition("|")
        airport = code.strip().upper()
        if len(airport) != 3 or not airport.isalpha():
            continue
        result.append({"airport": airport, "minutes": _integer(minutes)})
    return result


def enrich_itinerary_details(flight: dict) -> dict:
    """Expose the full evidenced route for device sensors and notifications."""
    row = dict(flight)
    segments = parse_segments(row.get("itinerary_segments"))
    layovers = parse_layovers(row.get("layover_details"))
    if segments:
        row["segments"] = segments
        row["route_via"] = [
            segments[0]["origin"],
            *[leg["destination"] for leg in segments]
        ]
        row["segment_count"] = len(segments)
    else:
        row["segments"] = []
        row["route_via"] = [row.get("origin"), row.get("destination")]
        row["segment_count"] = None
    row["layovers"] = layovers
    row["longest_layover_minutes"] = (
        max((x["minutes"] for x in layovers if x["minutes"] is not None),
            default=None)
    )
    row["total_duration_minutes"] = _integer(
        row.get("duration_minutes") or row.get("duration")
    )
    row["itinerary_verified_as_single_booking"] = False
    row["booking_status"] = "Search observation – verify with SAS"
    row["award_vs_cash_points"] = (
        "Observed EuroBonus award-price listing. Cash+Points "
        "is not searched; fare eligibility must be confirmed by SAS."
    )
    return row


def time_window_matches(departure: Any, window: str) -> bool:
    """Use the actual local departure clock; never infer timezone."""
    hours = WINDOWS.get(window)
    if hours is None:
        return True
    if not isinstance(departure, str):
        return False
    try:
        dt = datetime.fromisoformat(departure.replace("Z", "+00:00"))
    except ValueError:
        return False
    return hours[0] <= dt.hour < hours[1]


def passes_comfort_filters(flight: dict, *, max_layover_minutes: int,
                           departure_window: str) -> bool:
    """Check outward and return legs separately, not as a pooled itinerary."""
    for prefix in ("", "return_") if flight.get("return_date") else ("",):
        if prefix == "return_":
            stop_count = flight.get("return_stops")
            delay = flight.get("return_longest_layover_minutes")
            departure = flight.get("return_departure_time")
        else:
            stop_count = flight.get("stops")
            delay = flight.get("longest_layover_minutes")
            departure = flight.get("departure_time")
        if max_layover_minutes and stop_count:
            # No evidence about connection length => unknown, not compliant.
            if delay is None or delay > max_layover_minutes:
                return False
        if not time_window_matches(departure, departure_window):
            return False
    return True


def _fingerprint_for_merge(flight: dict) -> tuple | None:
    """Merge only matching, positively identified flight observations."""
    number = str(flight.get("flight_number") or "").strip()
    departure = str(flight.get("departure_time") or "").strip()
    # If flight identities are incomplete, do not collapse source observations.
    if not (number and departure):
        return None
    return (
        flight.get("origin"), flight.get("destination"), flight.get("date"),
        flight.get("return_date"), flight.get("cabin"),
        number, departure[:16],
        flight.get("return_flight_number"),
    )


def merge_provider_matches(records: list[dict]) -> list[dict]:
    """Deduplicate identical observed itineraries at the same points price.

    Different observed prices are kept separate, because provider data can
    have different ages and the cheaper quote is not confirmed bookable.
    """
    results: list[dict] = []
    by_key: dict[tuple, int] = {}
    for original in records:
        flight = dict(original)
        source = str(flight.get("source") or "unknown")
        flight["sources"] = [source]
        key = _fingerprint_for_merge(flight)
        price_key = (key, flight.get("points")) if key is not None else None
        if price_key is not None and price_key in by_key:
            existing = results[by_key[price_key]]
            if source not in existing["sources"]:
                existing["sources"].append(source)
            # A fresh confirmed source makes this combined observation safe
            # even when the first matching row lacked a CSV timestamp.
            existing["notification_eligible"] = (
                existing.get("notification_eligible", True)
                or flight.get("notification_eligible", True)
            )
            # Prefer the source providing the most complete itinerary fields.
            if not existing.get("segments") and flight.get("segments"):
                existing["segments"] = flight["segments"]
                existing["route_via"] = flight.get("route_via")
                existing["layovers"] = flight.get("layovers")
                existing["longest_layover_minutes"] = flight.get("longest_layover_minutes")
            continue
        if price_key is not None:
            by_key[price_key] = len(results)
        results.append(flight)
    # Conflicting amounts for the same identified itinerary are displayed,
    # but must never be passed into price-drop/new-match alert history as
    # alternating "cheaper" observations of one ticket.
    identity_to_prices = {}
    for flight in results:
        key = _fingerprint_for_merge(flight)
        if key is not None:
            identity_to_prices.setdefault(key, set()).add(flight.get("points"))
    for flight in results:
        key = _fingerprint_for_merge(flight)
        flight["price_conflict"] = bool(
            key is not None and len(identity_to_prices.get(key, ())) > 1
        )
    return sorted(results,key=lambda r:(
        r.get("points") is None, r.get("points") or 0,
        r.get("date") or "", r.get("origin") or ""
    ))
