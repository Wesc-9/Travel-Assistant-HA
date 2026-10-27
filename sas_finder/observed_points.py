"""Private, manually saved SAS booking-screen point observations.

The SAS Award Finder seat feed cannot quote ordinary revenue tickets paid
entirely with EuroBonus points. This module NEVER fetches SAS, never guesses
a conversion rate, and never interprets an outbound amount as a round-trip
total. A user can record a currently displayed fare from their own booking
screen, including the exact selected flight numbers and fare family.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import json
import os
import re
import tempfile

OBSERVATIONS = Path("/share/eurobonus/sas_finder/observed_points.json")
MAX_ROWS = 250
MAX_BYTES = 300_000
IATA = re.compile(r"^[A-Z]{3}$")
FLIGHT = re.compile(r"^[A-Z0-9]{2}[0-9]{1,4}[A-Z]?$")
SEARCH = re.compile(
    r"^(OW|RT)_([A-Z]{3})-([A-Z]{3})-(\d{8})(?:-(\d{8}))?_a([1-9])c(\d)i(\d)y(\d)$"
)
CABINS = {"ECONOMY": "economy", "PREMIUM": "premium_economy", "BUSINESS": "business"}


class FareObservationError(ValueError):
    """Invalid input or unreadable persisted observation."""


def _single(query: dict, name: str) -> str:
    values = query.get(name, [])
    return values[0] if len(values) == 1 else ""


def parse_personal_observation(
    link: str, *, points: str | int, leg: str = "out",
    fare_kind: str = "regular_points",
) -> dict:
    """Validate personal screenshot transcription + an SAS URL.

    The URL contains route/dates/selected flight ids, but NO price. Price
    comes only from the explicit entered observation. Do not store tokens,
    cookies or any other query parameters from the pasted URL.
    """
    if fare_kind not in ("regular_points", "sas_bonus"):
        raise FareObservationError("Velg vanlig poengbillett eller SAS Bonus.")
    if leg not in ("out", "in"):
        raise FareObservationError("Velg utreise eller hjemreise.")
    if not isinstance(link, str) or len(link) > 3500:
        raise FareObservationError("Bruk en SAS-søkelenke fra nettleseren.")
    parsed = urlsplit(link.strip())
    if (parsed.scheme != "https" or parsed.hostname not in
            {"www.flysas.com", "flysas.com", "www.sas.no", "sas.no"}
            or parsed.username or parsed.password or parsed.port is not None
            or not re.fullmatch(r"/(?:[a-z]{2}/)?book/flights/?", parsed.path)):
        raise FareObservationError("Kun SAS sin HTTPS-flysøkelenke godtas.")
    qs = parse_qs(parsed.query, strict_parsing=False)
    search = SEARCH.fullmatch(_single(qs, "search"))
    if not search:
        raise FareObservationError("Lenken mangler et forståelig SAS-flysøk.")
    trip, origin, destination, out_day, in_day, adults, _, _, _ = search.groups()
    if origin == destination or (trip == "RT") != bool(in_day):
        raise FareObservationError("Ugyldig søkestruktur i SAS-lenken.")
    if leg == "in" and not in_day:
        raise FareObservationError("Enveisreisen har ingen hjemreise.")
    dates = (out_day, in_day) if in_day else (out_day,)
    try:
        days = [date(int(d[:4]), int(d[4:6]), int(d[6:])) for d in dates]
    except ValueError as exc:
        raise FareObservationError("Ugyldig reisedato i SAS-lenken.") from exc
    if len(days) == 2 and days[1] < days[0]:
        raise FareObservationError("Hjemreise må være etter utreise.")
    prefix = "out" if leg == "out" else "in"
    code = _single(qs, f"{prefix}_class").upper()
    cabin = CABINS.get(code)
    if cabin is None:
        raise FareObservationError("Fant ingen støttet reiseklasse i SAS-lenken.")
    flight_codes = [
        item.strip().upper()
        for item in _single(qs, f"{prefix}_flight_number").split(",")
    ]
    if not 1 <= len(flight_codes) <= 4 or any(
        not FLIGHT.fullmatch(code) for code in flight_codes
    ):
        raise FareObservationError("SAS-lenken må inneholde valgte flynumre.")
    fare_family = _single(qs, f"{prefix}_sub_class").upper()
    if not re.fullmatch(r"[A-Z]{2,20}", fare_family):
        raise FareObservationError("Mangler billettype i SAS-lenken.")
    try:
        amount = int(str(points).replace(" ", "").replace("\u00a0", ""))
    except ValueError as exc:
        raise FareObservationError("Skriv poengsummen fra SAS-siden.") from exc
    if not 1 <= amount <= 2_000_000:
        raise FareObservationError("Ugyldig poengbeløp per voksen.")
    actual_origin, actual_dest = (
        (origin, destination) if leg == "out" else (destination, origin)
    )
    departure = days[0] if leg == "out" else days[1]
    # Store only fields necessary to identify the exact selected leg. The
    # provided URL may contain private search state, so it is not persisted.
    row = {
        "origin": actual_origin, "destination": actual_dest,
        "date": departure.isoformat(), "direction": leg,
        "return_search_date": days[1].isoformat() if in_day else None,
        "cabin": cabin, "fare_family": fare_family,
        "fare_kind": fare_kind, "flight_numbers": flight_codes,
        "points_per_adult": amount, "adults_in_search": int(adults),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "source": "Manually entered SAS booking-screen observation",
        "quote_is_live": False,
    }
    identity = (
        actual_origin, actual_dest, row["date"], leg, cabin, fare_family,
        fare_kind, tuple(flight_codes), int(adults),
    )
    row["id"] = sha256(repr(identity).encode()).hexdigest()[:20]
    return row


def read_observations(path: Path = OBSERVATIONS) -> list[dict]:
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_BYTES:
            raise FareObservationError("Lagrede poengtilbud er for store.")
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise FareObservationError("Kunne ikke lese lagrede poengtilbud.") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise FareObservationError("Ukjent format for lagrede poengtilbud.")
    rows = payload.get("observations")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise FareObservationError("Ugyldig samling av poengtilbud.")
    return rows


def save_observation(record: dict, path: Path = OBSERVATIONS) -> int:
    """Atomic private upsert: exact itinerary+fare updated by a newer view."""
    rows = [x for x in read_observations(path)
            if isinstance(x, dict) and x.get("id") != record["id"]]
    rows.insert(0, record)
    rows = rows[:MAX_ROWS]
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(
        prefix=".observed-points-", suffix=".json", dir=path.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump({"schema_version": 1, "observations": rows},
                      stream, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return len(rows)
