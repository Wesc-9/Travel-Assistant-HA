"""Pure, independently authored validation and fare previews for SAS watch UI.

SAS Award Finder's upstream watch service remains the only persistence and
sweep engine. Published fare references are not verified booking quotes.
"""
from __future__ import annotations

from datetime import date, timedelta
import re

from fare_catalog import load_route_references, fare_reference_for_route

AIRPORT = re.compile(r"^[A-Z]{3}$")
CABINS = {"AG": "Economy", "AP": "Premium", "AB": "Business"}
MAX_WATCH_DESTINATIONS = 6


class WatchFormError(ValueError):
    """Invalid watch definition (safe to show next to the form)."""


def default_form(today: date | None = None) -> dict:
    now = today or date.today()
    return {
        "origin": "TRD", "destinations": "ALC",
        "label": "", "trip_type": "RT", "cabin": "AG",
        "date_from": (now + timedelta(days=7)).isoformat(),
        "date_to": (now + timedelta(days=37)).isoformat(),
        "return_from": (now + timedelta(days=10)).isoformat(),
        "return_to": (now + timedelta(days=51)).isoformat(),
        "min_stay_days": "3", "max_stay_days": "14",
        "min_seats": "1", "sas_only": "1", "voucher_mode": "",
    }


def parse_destinations(raw: str, origin: str) -> list[str]:
    candidates = list(dict.fromkeys(
        x.strip().upper() for x in re.split(r"[,;\\s]+", raw) if x.strip()
    ))
    if not 1 <= len(candidates) <= MAX_WATCH_DESTINATIONS:
        raise WatchFormError("Velg fra én til seks destinasjonsflyplasser.")
    if not AIRPORT.fullmatch(origin) or any(
        not AIRPORT.fullmatch(code) or code == origin for code in candidates
    ):
        raise WatchFormError("Flyplasser må være tre bokstaver, og fra/til kan ikke være like.")
    return candidates


def _days(value: str, name: str, today: date, *, allow_before: bool = False) -> date:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise WatchFormError("Velg gyldig dato for " + name + ".") from exc
    if (not allow_before and parsed < today) or parsed > today + timedelta(days=365):
        raise WatchFormError(name + " må være fra i dag til høyst 365 dager frem.")
    return parsed


def validate_watch_form(form: dict, today: date | None = None) -> dict:
    current = today or date.today()
    origin = str(form.get("origin", "")).strip().upper()
    destinations = parse_destinations(str(form.get("destinations", "")), origin)
    trip_type = str(form.get("trip_type", "RT"))
    if trip_type not in ("OW", "RT"):
        raise WatchFormError("Velg tur-retur eller én vei.")
    cabin = str(form.get("cabin", "")).strip().upper()
    if cabin not in ("", *CABINS):
        raise WatchFormError("Ukjent reiseklasse.")
    depart_from = _days(str(form.get("date_from", "")), "Avreise fra", current)
    depart_to = _days(str(form.get("date_to", "")), "Avreise til", current)
    if depart_from > depart_to:
        raise WatchFormError("Avreise fra må være før eller lik avreise til.")
    try:
        minimum = int(str(form.get("min_stay_days", "3")))
        maximum = int(str(form.get("max_stay_days", "14")))
        seats = int(str(form.get("min_seats", "1")))
    except ValueError as exc:
        raise WatchFormError("Opphold og seteantall må være heltall.") from exc
    if not (0 <= minimum <= maximum <= 365):
        raise WatchFormError("Opphold må være mellom 0 og 365 dager, med maks over min.")
    if not 1 <= seats <= 9:
        raise WatchFormError("Velg mellom ett og ni seter.")
    ret_from = ret_to = None
    if trip_type == "RT":
        ret_from = _days(str(form.get("return_from", "")), "Retur fra", current)
        ret_to = _days(str(form.get("return_to", "")), "Retur til", current)
        if ret_from > ret_to or ret_to < depart_from:
            raise WatchFormError("Retur må være etter avreise og ha riktig datointervall.")
        if ret_from < depart_from:
            raise WatchFormError("Retur fra kan ikke være før avreise fra.")
    voucher = str(form.get("voucher_mode", "")) == "1"
    if voucher and trip_type != "RT":
        raise WatchFormError("2-for-1-overvåking krever tur-retur.")
    if voucher and seats < 2:
        seats = 2
    label = str(form.get("label", "")).strip()
    if len(label) > 60:
        raise WatchFormError("Navnet kan ikke være lengre enn 60 tegn.")
    return {
        "origin": origin, "destinations": destinations,
        "label": label, "trip_type": trip_type,
        "cabin": cabin or None,
        "date_from": depart_from.isoformat(), "date_to": depart_to.isoformat(),
        "return_from": ret_from.isoformat() if ret_from else None,
        "return_to": ret_to.isoformat() if ret_to else None,
        "min_stay_days": minimum, "max_stay_days": maximum,
        "min_seats": seats, "sas_only": str(form.get("sas_only", "")) == "1",
        "voucher_mode": voucher,
    }


def fare_previews(
    origin: str, destinations: str, trip_type: str,
    cabin: str = "", refs: dict[str, int] | None = None,
) -> list[dict]:
    """Published per-person point references for entire intended itinerary."""
    origin = origin.strip().upper()
    try:
        dests = parse_destinations(destinations, origin)
    except WatchFormError:
        return []
    catalog = refs if refs is not None else load_route_references()
    cabin_options = [cabin] if cabin in CABINS else list(CABINS)
    rows = []
    for dest in dests:
        for code in cabin_options:
            outward = fare_reference_for_route(origin, dest, code, catalog)
            inward = fare_reference_for_route(dest, origin, code, catalog)
            whole_trip = (
                outward if trip_type == "OW" else
                outward + inward
                if outward is not None and inward is not None else None
            )
            rows.append({
                "origin": origin, "destination": dest, "cabin": code,
                "cabin_label": CABINS[code],
                "outbound_points": outward,
                "return_points": inward if trip_type == "RT" else None,
                "total_points": whole_trip,
                "trip_type": trip_type,
                "estimated": True,
            })
    return rows


def create_watches(store, validated: dict) -> list[int]:
    """Use upstream watch persistence; avoid duplicating identical watches."""
    existing = {
        (w.origin, w.destination, w.trip_type, w.date_from, w.date_to,
         w.return_from, w.return_to, w.cabin, w.min_seats,
         w.min_stay_days, w.max_stay_days)
        for w in store.list_all()
    }
    created = []
    for dest in validated["destinations"]:
        identity = (
            validated["origin"], dest, validated["trip_type"],
            validated["date_from"], validated["date_to"],
            validated["return_from"], validated["return_to"],
            validated["cabin"], validated["min_seats"],
            validated["min_stay_days"], validated["max_stay_days"],
        )
        if identity in existing:
            continue
        id_value = store.create(
            origin=validated["origin"], destination=dest,
            trip_type=validated["trip_type"],
            date_from=validated["date_from"], date_to=validated["date_to"],
            return_from=validated["return_from"],
            return_to=validated["return_to"],
            cabin=validated["cabin"], label=validated["label"] or None,
            min_stay_days=validated["min_stay_days"],
            max_stay_days=validated["max_stay_days"],
            min_seats=validated["min_seats"],
            sas_only=validated["sas_only"], voucher_mode=validated["voucher_mode"],
        )
        created.append(id_value)
        existing.add(identity)
    return created
