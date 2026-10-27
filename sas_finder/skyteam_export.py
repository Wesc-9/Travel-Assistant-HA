"""Export upstream SkyTeam observations into a bounded local JSON snapshot.

Uses the upstream SAS Award Finder SkyTeamService (Seats.aero Partner API).
Only partner-operated, confirmed positive-seat rows are exported. The
source program's mileage prices are deliberately NOT exported as EuroBonus
quotes; HACS will use the separately published SAS partner chart as an
unverified reference. No user credentials or API keys are written to disk.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import re
import tempfile

LOGGER = logging.getLogger("eurobonus_ha.skyteam")
CACHE_PATH = Path("/share/eurobonus/sas_finder/skyteam_awards.json")
IATA = re.compile(r"^[A-Z]{3}$")
SKYTEAM = {
    "AR", "AM", "UX", "AF", "CI", "MU", "DL", "GA", "KQ", "KL",
    "KE", "ME", "SV", "RO", "VN", "VS", "MF",
}
MAX_EXPORT_ROWS = 5000


def route_pairs(raw: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in raw.split(","):
        o, sep, d = item.partition(":")
        if sep and IATA.fullmatch(o) and IATA.fullmatch(d) and o != d:
            pair = (o, d)
            if pair not in pairs:
                pairs.append(pair)
    return pairs[:8]


def _write(snapshot: dict, path: Path = CACHE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".skyteam-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(snapshot, stream, ensure_ascii=False, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


async def export_skyteam(services, *, path: Path = CACHE_PATH) -> dict:
    """One bounded batch per add-on startup, never continuous polling.

    API/credential errors produce explicit failures rather than imaginary
    empty results. The source's cached results are only candidate availability
    and still require a booking check with SAS.
    """
    enabled = os.environ.get("AF_HA_SKYTEAM_ENABLED", "false") == "true"
    now = datetime.now(timezone.utc)
    snapshot: dict = {
        "schema_version": 1, "scanned_at": now.isoformat(),
        "scan_status": "not_configured", "routes_checked": [],
        "rows": [], "message": "", "errors": [],
    }
    if not enabled:
        snapshot["message"] = "SkyTeam er ikke aktivert i HACS."
        _write(snapshot, path)
        return snapshot
    if services.skyteam is None:
        snapshot["message"] = (
            "SkyTeam krever en Seats.aero Partner API-nøkkel i SAS Award Finder-appen."
        )
        _write(snapshot, path)
        return snapshot
    pairs = route_pairs(os.environ.get("AF_HA_ROUTE_PAIRS", ""))
    if not pairs:
        snapshot["scan_status"] = "error"
        snapshot["message"] = "Ingen gyldige SkyTeam-ruter konfigurert."
        _write(snapshot, path)
        return snapshot
    try:
        horizon = max(1, min(90, int(os.environ.get("AF_HA_SKYTEAM_HORIZON_DAYS", "60"))))
    except ValueError:
        horizon = 60
    from_day = date.today().isoformat()
    to_day = (date.today() + timedelta(days=horizon - 1)).isoformat()
    rows_by_key: dict[tuple, dict] = {}
    checked = set()
    errors: list[str] = []
    for first, last in pairs:
        # Search each direction independently. A successful outbound scan
        # does not prove the reverse was checked.
        for origin, destination in ((first, last), (last, first)):
            try:
                result = await services.skyteam.search(
                    origins=[origin], destinations=[destination],
                    date_from=from_day, date_to=to_day, trip_type="OW",
                    min_seats=1,
                )
                if result.truncated:
                    raise ValueError(
                        "SkyTeam-resultatene ble avkortet; velg kortere søkeperiode."
                    )
                checked.add(f"{origin}:{destination}")
                for flight in result.rows:
                    carriers = {c for c in flight.airlines if isinstance(c, str)}
                    partners = carriers - {"SK"}
                    if not partners or not partners.issubset(SKYTEAM):
                        continue
                    # Seats.aero uses 0 for UNKNOWN seat count. Do not
                    # advertise 1+ as confirmed for multiple travelers.
                    if not 1 <= flight.seats <= 9:
                        continue
                    obj = {
                        "origin": flight.origin, "destination": flight.destination,
                        "date": flight.date,
                        "cabin": {"AG": "economy", "AP": "premium_economy",
                                  "AB": "business"}.get(flight.cabin),
                        "seats": flight.seats,
                        "operating_carriers": sorted(carriers),
                        "direct": flight.direct,
                        "source_program": flight.source,
                    }
                    if obj["cabin"] is None:
                        continue
                    key = (
                        flight.origin, flight.destination, flight.date,
                        obj["cabin"], tuple(obj["operating_carriers"]),
                    )
                    previous = rows_by_key.get(key)
                    if previous is None or obj["seats"] > previous["seats"]:
                        rows_by_key[key] = obj
                    if len(rows_by_key) > MAX_EXPORT_ROWS:
                        raise ValueError("For mange SkyTeam-rader; forkort søkeperioden.")
            except Exception as exc:
                # Errors are diagnostic only, never include API keys or URLs
                # from authentication exceptions in the shared cache.
                LOGGER.warning("SkyTeam %s-%s failed (%s)", origin, destination, type(exc).__name__)
                errors.append(f"{origin}:{destination}: søk feilet ({type(exc).__name__})")
    snapshot.update({
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "scan_status": "partial" if checked and errors else "ok" if checked else "error",
        "routes_checked": sorted(checked),
        "rows": list(rows_by_key.values()),
        "errors": errors[:16],
        "message": ("SkyTeam-data er indikative bonusseter fra andre "
                    "lojalitetsprogrammer; SAS må bekrefte EuroBonus-booking."),
    })
    _write(snapshot, path)
    LOGGER.info(
        "SkyTeam snapshot: %s routes, %s candidate rows, %s errors",
        len(checked), len(rows_by_key), len(errors),
    )
    return snapshot
