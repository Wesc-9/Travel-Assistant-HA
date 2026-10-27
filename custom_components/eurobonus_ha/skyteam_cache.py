"""Read the SkyTeam cache produced locally by the SAS Award Finder HA OS app.

The app's SkyTeam data comes from other mileage programs' cached award space.
This is NOT a confirmed SAS EuroBonus seat, fare quote, or booking. Fail closed
on missing/old/unsuccessful route scans. Unknown seat counts cannot meet a
confirmed passenger requirement. Keep this adapter read-only and local.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import json
import re

MAX_CACHE_BYTES = 2_000_000
MAX_AGE_HOURS = 48
IATA = re.compile(r"^[A-Z]{3}$")
CARR = re.compile(r"^[A-Z0-9]{2}$")
CABINS = {"economy", "premium_economy", "business"}
SKYTEAM_PARTNERS = {
    "AR", "AM", "UX", "AF", "CI", "MU", "DL", "GA", "KQ", "KL",
    "KE", "ME", "SV", "RO", "VN", "VS", "MF",
}
DOUBLE_POINTS_CARRIERS = {"UX", "CI", "VN"}


class SkyTeamCacheError(ValueError):
    """SkyTeam source missing, unconfigured, stale or invalid."""


def _recent(timestamp: object, now: datetime) -> bool:
    if not isinstance(timestamp, str):
        return False
    try:
        observed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if observed.tzinfo is None:
            return False
        age = (now - observed.astimezone(timezone.utc)).total_seconds()
        return -120 <= age <= MAX_AGE_HOURS * 3600
    except ValueError:
        return False


def read_skyteam_cache(
    path: Path, *, origins: set[str], destinations: set[str],
    start: date, end: date, cabin: str, passengers: int,
    now: datetime | None = None, direction: str = "outbound",
) -> list[dict]:
    """Return indicative partner rows for the requested direction.

    A route is considered searched only when the export explicitly names it
    in routes_checked; failures are never confused with zero available seats.
    """
    if direction not in ("outbound", "inbound") or not 1 <= passengers <= 9:
        raise SkyTeamCacheError("Ugyldig SkyTeam-søk.")
    if not origins or not destinations or any(
        not IATA.fullmatch(x) for x in origins | destinations
    ):
        raise SkyTeamCacheError("Ugyldige flyplasskoder for SkyTeam.")
    if not path.is_file():
        raise SkyTeamCacheError(
            "SkyTeam er ikke konfigurert eller har ikke kjørt ennå. "
            "Sett Seats.aero Partner API-nøkkel i SAS Award Finder-appen."
        )
    try:
        if path.stat().st_size > MAX_CACHE_BYTES:
            raise SkyTeamCacheError("SkyTeam-bufferen er for stor.")
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise SkyTeamCacheError("Kunne ikke lese SkyTeam-bufferen.") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise SkyTeamCacheError("Ukjent format på SkyTeam-bufferen.")
    status = raw.get("scan_status")
    if status not in ("ok", "partial"):
        raise SkyTeamCacheError(
            str(raw.get("message") or "SkyTeam-søk er ikke konfigurert.")[:220]
        )
    checked_at = raw.get("scanned_at")
    if not _recent(checked_at, now or datetime.now(timezone.utc)):
        raise SkyTeamCacheError("SkyTeam-søket er eldre enn 48 timer.")
    route_list = raw.get("routes_checked")
    rows = raw.get("rows")
    if not isinstance(route_list, list) or not isinstance(rows, list) or len(rows) > 5000:
        raise SkyTeamCacheError("Ugyldige SkyTeam-ruteopplysninger.")
    checked = {r for r in route_list if isinstance(r, str)
               and re.fullmatch(r"[A-Z]{3}:[A-Z]{3}", r)}
    wanted = {
        f"{o}:{d}" if direction == "outbound" else f"{d}:{o}"
        for o in origins for d in destinations
    }
    if not checked.intersection(wanted):
        raise SkyTeamCacheError(
            "De valgte SkyTeam-rutene er ikke skannet. "
            "Kontroller API-nøkkel og neste planlagte oppstart."
        )
    output = []
    seen = set()
    for item in rows:
        if not isinstance(item, dict):
            continue
        o, d = item.get("origin"), item.get("destination")
        if f"{o}:{d}" not in wanted or f"{o}:{d}" not in checked:
            continue
        try:
            day = date.fromisoformat(item["date"])
        except (ValueError, TypeError, KeyError):
            continue
        if not start <= day <= end:
            continue
        category = item.get("cabin")
        if category not in CABINS or (cabin != "any" and cabin != category):
            continue
        available = item.get("seats")
        if type(available) is not int or not passengers <= available <= 9:
            continue
        carriers = item.get("operating_carriers")
        if (not isinstance(carriers, list) or not carriers
                or any(not isinstance(v, str) or not CARR.fullmatch(v) for v in carriers)):
            continue
        partner_carriers = set(carriers) - {"SK"}
        if not partner_carriers or not partner_carriers.issubset(SKYTEAM_PARTNERS):
            continue
        doubles = partner_carriers & DOUBLE_POINTS_CARRIERS
        normal = partner_carriers - DOUBLE_POINTS_CARRIERS
        multiplier = None if doubles and normal else 2 if doubles else 1
        source_program = item.get("source_program")
        if source_program not in {"flyingblue", "delta", "virginatlantic"}:
            continue
        key = (o, d, day.isoformat(), category, tuple(sorted(carriers)))
        if key in seen:
            continue
        seen.add(key)
        output.append({
            "origin": o, "destination": d, "date": day.isoformat(),
            "cabin": category, "seats": available,
            "operating_carriers": sorted(carriers),
            "fare_program": "partner",
            "partner_points_multiplier": multiplier,
            "points": None, "points_is_estimate": True,
            "flight_number": None, "departure_time": None,
            "stops": 0 if item.get("direct") is True else None,
            "provider_stops_verified": item.get("direct") is True,
            "provider_fare_quote_available": False,
            "notification_eligible": False,
            "observation_freshness": "third_party_cache_not_eurobonus_confirmed",
            "source_observed_at": checked_at,
            "source_program": source_program,
            "source": "SAS Award Finder – SkyTeam cache",
            "program": "EuroBonus (partner – unverified)",
        })
    return output
