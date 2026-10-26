"""Interoperability adapter for awardflights/results.csv.

Reads exported DATA from ericmj/awardflights without copying or executing the
upstream project code. The original project has no LICENSE file as of 2026-10-26.
Upstream: https://github.com/ericmj/awardflights
"""
from __future__ import annotations
import csv
from datetime import date
import re
from pathlib import Path

HEADERS={"source","departure","arrival","date","cabin",
         "available_tickets","points"}
CABINS={
    "economy":"economy","economy class":"economy","y":"economy",
    "premium":"premium_economy","premium economy":"premium_economy",
    "premium_economy":"premium_economy","w":"premium_economy",
    "business":"business","business class":"business","j":"business",
    "first":"first","first class":"first","f":"first",
}
MAX_CSV_SIZE=8*1024*1024


class CSVImportError(ValueError):
    """An incompatible, invalid or missing upstream export."""


def read_export(file_path:Path)->list[dict]:
    """Read bounded CSV records. Caller must supply a HA-owned fixed path."""
    if not file_path.is_file():
        raise CSVImportError(
            f"No exported results.csv found at {file_path}. "
            "Run awardflights separately and copy its export to this location."
        )
    if file_path.stat().st_size>MAX_CSV_SIZE:
        raise CSVImportError("Export exceeds 8MB maximum size.")
    try:
        with file_path.open("r",encoding="utf-8-sig",newline="") as handle:
            reader=csv.DictReader(handle)
            if not reader.fieldnames or not HEADERS.issubset(reader.fieldnames):
                raise CSVImportError("Invalid awardflights results.csv column headers.")
            return list(reader)[:12000]
    except (OSError,UnicodeError,csv.Error) as err:
        raise CSVImportError(f"Unable to read awardflights CSV: {err}") from err


def parse_export(rows:list[dict],*,origins:set[str],destinations:set[str],
                 start:date,end:date,cabin:str,passengers:int,
                 program:str,max_stops:int=2)->list[dict]:
    """Convert externally produced CSV observations to our independent format."""
    found=[]
    seen=set()
    for row in rows:
        origin=str(row.get("departure") or "").upper().strip()
        destination=str(row.get("arrival") or "").upper().strip()
        if not re.fullmatch(r"[A-Z]{3}",origin) or not re.fullmatch(r"[A-Z]{3}",destination):
            continue
        if origin not in origins or destination not in destinations:
            continue
        try:
            day=date.fromisoformat(str(row.get("date") or "")[:10])
        except ValueError:
            continue
        if not start<=day<=end:
            continue
        category=CABINS.get(str(row.get("cabin") or "").lower().strip())
        if not category or (cabin!="any" and category!=cabin):
            continue
        source=str(row.get("source") or "").lower().strip()
        if program=="partner" and source not in ("award","partner","award_api"):
            continue
        if program=="sas" and source not in ("sas","direct","offers","sas_direct"):
            continue
        try:
            seats=int(row.get("available_tickets") or 0)
        except ValueError:
            continue
        if seats<passengers:
            continue
        # Upstream stores layovers as semicolon-separated airport|minutes rows.
        # An empty field means a nonstop flight, but an absent column is
        # unknown and cannot be claimed as nonstop when filtering strictly.
        stops_raw=row.get("stops")
        if stops_raw is None:
            stops_count=None
        elif str(stops_raw).strip()=="":
            stops_count=0
        else:
            stops_count=len([v for v in str(stops_raw).split(";") if v.strip()])
        if stops_count is not None and stops_count>max_stops:
            continue
        if stops_count is None and max_stops<2:
            continue
        try:
            points=int(float(row["points"])) if row.get("points") else None
        except (TypeError,ValueError):
            points=None
        if points is not None and points<=0:
            points=None
        flight_key=(
            origin,destination,day,category,row.get("departure_time"),
            row.get("segments"),row.get("booking_class"),
        )
        if flight_key in seen:
            continue
        seen.add(flight_key)
        found.append({
            "date":day.isoformat(),"origin":origin,"destination":destination,
            "cabin":category,"points":points,"seats":seats,
            "departure_time":row.get("departure_time") or None,
            "arrival_time":row.get("arrival_time") or None,
            "duration_minutes":row.get("duration") or None,
            "flight_number":None,
            "operating_carrier":row.get("operating_carriers") or None,
            "itinerary_segments":row.get("segments") or None,
            "stops":stops_count,
            "layover_details":stops_raw or None,
            "trip_type":"one_way",
            "source":"awardflights CSV export (user-supplied; may be stale)",
            "program":"EuroBonus",
        })
    return sorted(found,key=lambda f:(f["points"] is None,f["points"] or 0,f["date"]))[:1000]
