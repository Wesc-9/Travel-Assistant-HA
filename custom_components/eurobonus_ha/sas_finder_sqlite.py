"""Read-only interoperability with the independent SAS Award Finder.

Project: https://github.com/kcb064/SAS-Award-Finder (no published license
at review time, 26 Oct 2026). Nothing from that project is vendored.
Its observed `award_current` SQLite table is a *seat availability* feed,
not proof of ticketing or of the exact EuroBonus price. The source itself
runs independently, and handles all SAS access on its own host.

Never claim a route was checked if there is no fresh route/network snapshot.
Do not send push notifications for stale observations or unpriced quotes.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote
import sqlite3
import re

MAX_AGE_HOURS = 48
CABIN_FROM_SAS = {"AG": "economy", "AP": "premium_economy", "AB": "business"}
IATA = re.compile(r"^[A-Z]{3}$")
ALLOWED_TABLES = ("award_current", "availability_snapshots")


class SASFinderSourceError(ValueError):
    """Source file is missing, invalid, out of date or route not scanned."""


def _fresh(iso: str | None, now: datetime) -> bool:
    if not iso:
        return False
    try:
        parsed = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = (now - parsed.astimezone(timezone.utc)).total_seconds()
        return 0 <= age <= MAX_AGE_HOURS * 3600
    except (ValueError, TypeError):
        return False


def read_sas_finder(
    path: Path, *, origins: set[str], destinations: set[str],
    start: date, end: date, cabin: str, passengers: int,
    now: datetime | None = None, direction: str = "outbound",
) -> list[dict]:
    """Read latest observed award seats. No automatic scanner invocation.

    The input location is a fixed HA-config subpath, set by the integration
    rather than a user-supplied arbitrary SQLite URL.
    """
    if not path.is_file():
        raise SASFinderSourceError(
            "SAS Award Finder har ingen database ennå. Installer og kjør "
            "Home Assistant-appen, og kontroller /share/eurobonus/sas_finder/award_finder.db."
        )
    if not origins or not destinations or any(
        not IATA.fullmatch(code) for code in origins | destinations
    ):
        raise SASFinderSourceError("Ugyldige IATA-flyplasskoder.")
    if direction not in ("outbound", "inbound"):
        raise SASFinderSourceError("Ukjent flyretning.")
    if not 1 <= passengers <= 9:
        raise SASFinderSourceError("Ugyldig antall passasjerer.")
    if end < start:
        raise SASFinderSourceError("Ugyldig søkeperiode.")
    at = now or datetime.now(timezone.utc)
    selected = set(CABIN_FROM_SAS) if cabin == "any" else {
        key for key,value in CABIN_FROM_SAS.items() if value == cabin
    }
    if not selected:
        return []

    # sqlite immutable=1 can ignore the active WAL, so mode=ro is required.
    # SQLite will open the WAL read-only on the shared mounted filesystem.
    uri = "file:" + quote(str(path.resolve()), safe="/") + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=3.0)
    except (sqlite3.Error, OSError) as exc:
        raise SASFinderSourceError("Kunne ikke åpne SAS Award Finder-databasen.") from exc
    try:
        connection.row_factory = sqlite3.Row
        actual_tables = {
            row["name"] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not set(ALLOWED_TABLES).issubset(actual_tables):
            raise SASFinderSourceError(
                "Databasen har ikke tabellene award_current og availability_snapshots."
            )
        # Confirm a recent successful source fetch. Older cached observations
        # must never silently be interpreted as currently available seats.
        scans = connection.execute(
            """SELECT origin, destination, scope, fetched_at
               FROM availability_snapshots
               WHERE status='ok' ORDER BY fetched_at DESC LIMIT 1000"""
        ).fetchall()
        recent = [
            row for row in scans if _fresh(row["fetched_at"], at)
        ]
        if not recent:
            raise SASFinderSourceError(
                "SAS Award Finder har ingen vellykkede skanninger de siste "
                "48 timene. Kontroller den separate skanneren."
            )
        records = connection.execute(
            """SELECT origin,destination,direction,flight_date,cabin,
                      seats,is_sas_operated,last_seen_at,first_seen_at
               FROM award_current
               WHERE flight_date BETWEEN ? AND ?
                 AND seats >= 1
               ORDER BY flight_date ASC LIMIT 5000""",
            (start.isoformat(), end.isoformat())
        ).fetchall()
        output = []
        seen = set()
        for row in records:
            # Upstream stores BOTH directions against the search route
            # (TRD -> ALC). An inbound award_current row's origin and
            # destination are STILL TRD and ALC, not reversed.
            origin, destination = row["origin"], row["destination"]
            if row["direction"] != direction:
                continue
            if origin not in origins or destination not in destinations:
                continue
            if row["cabin"] not in selected or row["seats"] < passengers:
                continue
            if not row["is_sas_operated"] or not _fresh(row["last_seen_at"], at):
                continue
            # A fresh observation must be backed by an actual successful
            # snapshot from the source origin (route OR network inventory).
            supported = any(
                scan["origin"] == origin and (
                    (scan["scope"] == "route" and
                     scan["destination"] == destination)
                    or scan["scope"] == "network"
                )
                for scan in recent
            )
            if not supported:
                continue
            actual_origin, actual_destination = (
                (origin, destination) if direction == "outbound"
                else (destination, origin)
            )
            key=(actual_origin,actual_destination,row["flight_date"],row["cabin"])
            if key in seen:
                continue
            seen.add(key)
            output.append({
                "origin":actual_origin,"destination":actual_destination,
                "upstream_direction": direction,
                "date":row["flight_date"],
                "cabin":CABIN_FROM_SAS[row["cabin"]],
                "seats":int(row["seats"]),
                # Upstream award_current does NOT store a price or flight
                # segments. A SAS chart reference is not a provider quote.
                "points":None,
                "flight_number":None,"departure_time":None,
                "stops":None,"route_via":None,
                "source":"SAS Award Finder (local snapshot)",
                "source_observed_at":str(row["last_seen_at"]),
                "observation_freshness":"recent_cache",
                "provider_fare_quote_available":False,
                "provider_stops_verified":False,
                # Positive, fresh observed seats can be notified as NEW
                # availability. Price discounts/drops are not supported.
                "notification_eligible":True,
                "program":"EuroBonus",
            })
        # An empty scan of a route not checked must not be called 'zero seats'.
        routes = {(s["origin"],s["destination"]) for s in recent
                  if s["scope"]=="route"}
        network_origins={s["origin"] for s in recent if s["scope"]=="network"}
        unchecked = [
            (origin,destination) for origin in origins for destination in destinations
            if origin not in network_origins and (origin,destination) not in routes
        ]
        if not output and len(unchecked)==len(origins)*len(destinations):
            raise SASFinderSourceError(
                "Ingen av valgte flyplasspar er nylig skannet i SAS Award Finder. "
                "Legg til en overvåking for disse rutene i den separate appen."
            )
        return output
    except sqlite3.Error as exc:
        raise SASFinderSourceError(
            "Kunne ikke lese SAS Award Finder-tabellene (SQLite-format endret?)."
        ) from exc
    finally:
        connection.close()
