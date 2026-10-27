"""Official SAS reference prices shared by HACS; never a booking quote.

The upstream award-finder returns seat counts, not actual miles/taxes.
Its seeded local prices are NOT used by this wrapper for filtering or
displaying a verified ticket price.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

HACS_SETTINGS = Path("/share/eurobonus/scanner_settings.json")
KEY = re.compile(r"^[A-Z]{3}:[A-Z]{3}:(AG|AP|AB)$")
MAX_CATALOG_BYTES = 40000


def load_route_references(path: Path = HACS_SETTINGS) -> dict[str, int]:
    """Fail closed for invalid/stale schema: never use fabricated prices."""
    try:
        if not path.is_file() or path.stat().st_size > MAX_CATALOG_BYTES:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("fare_reference_version") != "SAS-2025-12-01":
            return {}
        refs = data.get("route_reference_points")
        if not isinstance(refs, dict) or len(refs) > 64:
            return {}
        clean = {}
        for key, amount in refs.items():
            if not isinstance(key, str) or not KEY.fullmatch(key):
                return {}
            if type(amount) is not int or not 1 <= amount <= 1_000_000:
                return {}
            clean[key] = amount
        return clean
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def fare_reference_for_trip(trip, path: Path = HACS_SETTINGS) -> int | None:
    """Return one-way or return standard PER PERSON, never a live fare."""
    refs = load_route_references(path)
    origin = str(trip.origin).upper()
    dest = str(trip.destination).upper()
    cabin = str(trip.cabin).upper()
    outward = refs.get(f"{origin}:{dest}:{cabin}")
    if outward is None:
        return None
    if getattr(trip, "inbound_date", None):
        inbound = refs.get(f"{dest}:{origin}:{cabin}")
        return outward + inbound if inbound is not None else None
    return outward
