"""Read personal SAS booking-screen point observations saved by the HA OS app.

These are explicitly user-entered historical offers, NOT automatically
scanned fares, guaranteed availability, nor ticket prices supplied by the
SAS Award Finder database. Never merge them into seat availability/history.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import json
import re

MAX_BYTES = 300_000
IATA = re.compile(r"^[A-Z]{3}$")
CABINS = {"economy", "premium_economy", "business"}
FLIGHT = re.compile(r"^[A-Z0-9]{2}[0-9]{1,4}[A-Z]?$")


class PersonalFareError(ValueError):
    """Malformed personal quote store."""


def read_personal_fares(
    path: Path, *, origins: set[str], destinations: set[str],
    start: date, end: date, cabin: str, passengers: int,
    minimum_points: int = 0, maximum_points: int = 0,
    now: datetime | None = None,
) -> list[dict]:
    """Read only matching recorded observations; no HTTP/network work."""
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_BYTES:
            raise PersonalFareError("For mange lagrede poengtilbud.")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise PersonalFareError("Kan ikke lese lagrede poengtilbud.") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise PersonalFareError("Ukjent format for lagrede poengtilbud.")
    rows = data.get("observations")
    if not isinstance(rows, list) or len(rows) > 250:
        raise PersonalFareError("Ugyldige lagrede SAS-priser.")
    now = now or datetime.now(timezone.utc)
    matches = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        o, d = item.get("origin"), item.get("destination")
        if not (isinstance(o, str) and IATA.fullmatch(o)
                and isinstance(d, str) and IATA.fullmatch(d)):
            continue
        # Match either direction of configured flight pair without confusing
        # the quote's direction or summing the legs as one round-trip ticket.
        if not (
            (o in origins and d in destinations)
            or (o in destinations and d in origins)
        ):
            continue
        try:
            day = date.fromisoformat(item["date"])
            timestamp = datetime.fromisoformat(item["observed_at"].replace("Z", "+00:00"))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        if not start <= day <= end or timestamp.tzinfo is None:
            continue
        age = (now - timestamp.astimezone(timezone.utc)).total_seconds()
        if age < -120:
            continue
        if item.get("cabin") not in CABINS or (
            cabin != "any" and item["cabin"] != cabin
        ):
            continue
        points = item.get("points_per_adult")
        adult_count = item.get("adults_in_search")
        if type(points) is not int or not 1 <= points <= 2_000_000:
            continue
        if type(adult_count) is not int or adult_count != passengers:
            continue
        if minimum_points and points < minimum_points:
            continue
        if maximum_points and points > maximum_points:
            continue
        kind = item.get("fare_kind")
        if kind not in ("regular_points", "sas_bonus"):
            continue
        codes = item.get("flight_numbers")
        if (not isinstance(codes, list) or not 1 <= len(codes) <= 4 or
                any(not isinstance(x, str) or not FLIGHT.fullmatch(x) for x in codes)):
            continue
        family = item.get("fare_family")
        if not isinstance(family, str) or not re.fullmatch(r"[A-Z]{2,20}", family):
            continue
        matches.append({
            "origin": o, "destination": d, "date": day.isoformat(),
            "direction": item.get("direction"),
            "cabin": item["cabin"], "fare_kind": kind, "fare_family": family,
            "flight_numbers": codes, "points_per_adult": points,
            "adult_count": adult_count, "observed_at": timestamp.isoformat(),
            "age_hours": round(max(0, age)/3600, 2),
            "observation_recent": age <= 48*3600,
            "bookability_confirmed": False,
            "price_source": "personal_SAS_screen_transcription",
            "is_automatic_quote": False,
        })
    return sorted(matches, key=lambda x: (x["points_per_adult"], x["date"]))
