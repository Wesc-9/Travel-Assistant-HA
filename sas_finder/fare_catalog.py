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


# Conservative fallback for new watches not already present in the HACS
# route list. These published SAS-chart references are not actual fare quotes.
# Unknown IATA codes and cabins deliberately return None.
_KNOWN_COUNTRIES = {
    **dict.fromkeys(("TRD","OSL","BGO","SVG","TOS","BOO","EVE","AES",
                     "KRS","MOL","ALF","LYR","HAU"),"NO"),
    **dict.fromkeys(("ARN","GOT","MMX","UME"),"SE"),
    **dict.fromkeys(("CPH","BLL","AAL"),"DK"),
    **dict.fromkeys(("HEL","OUL","TMP","RVN"),"FI"),
    **dict.fromkeys(("TLL",),"EE"),
    **dict.fromkeys(("RIX",),"LV"),
    **dict.fromkeys(("VNO",),"LT"),
    **dict.fromkeys(("WAW","KRK","GDN"),"PL"),
    **dict.fromkeys(("BER","FRA","MUC","HAM","DUS"),"DE"),
    **dict.fromkeys(("LHR","LGW","MAN","EDI"),"GB"),
    **dict.fromkeys(("CDG","ORY","NCE","LYS"),"FR"),
    **dict.fromkeys(("ALC","AGP","BCN","MAD","PMI"),"ES"),
    **dict.fromkeys(("LIS","OPO"),"PT"),
    **dict.fromkeys(("FCO","MXP","VCE"),"IT"),
    **dict.fromkeys(("AMS",),"NL"),
    **dict.fromkeys(("BRU",),"BE"),
    **dict.fromkeys(("VIE",),"AT"),
    **dict.fromkeys(("ZRH",),"CH"),
    **dict.fromkeys(("PRG",),"CZ"),
    **dict.fromkeys(("ATH",),"GR"),
    **dict.fromkeys(("DUB",),"IE"),
    **dict.fromkeys(("KEF",),"IS"),
    **dict.fromkeys(("ZAG",),"HR"),
    **dict.fromkeys(("BUD",),"HU"),
    **dict.fromkeys(("JFK","EWR","LAX","SFO","ORD","BOS","MIA","ATL",
                     "IAD","SEA","DEN","DFW"),"US"),
    **dict.fromkeys(("YYZ","YVR","YUL"),"CA"),
    **dict.fromkeys(("HND","NRT","KIX"),"JP"),
    **dict.fromkeys(("ICN",),"KR"),
    **dict.fromkeys(("PVG","PEK"),"CN"),
    **dict.fromkeys(("HKG",),"HK"),
    **dict.fromkeys(("BKK",),"TH"),
    **dict.fromkeys(("SIN",),"SG"),
}
_NORDIC_PLUS = {"NO","SE","DK","FI","EE","LV","LT","PL","DE"}
_EUROPE = _NORDIC_PLUS | {
    "GB","FR","ES","PT","IT","NL","BE","AT","CH","CZ","GR",
    "IE","IS","HR","HU",
}
_LONG_HAUL = {"US","CA","JP","KR","CN","HK","TH","SG"}
_SAS_CHART = {
    "domestic":{"AG":5000,"AP":10000},
    "nordic":{"AG":10000,"AB":20000},
    "north_to_europe":{"AG":15000,"AB":35000},
    "europe":{"AG":25000,"AB":40000},
    "long_haul":{"AG":30000,"AP":45000,"AB":60000},
}


def fare_reference_for_route(
    origin: str, destination: str, cabin: str,
    refs: dict[str,int] | None = None,
) -> int | None:
    """Use HACS route chart first, then known SAS chart zone rules only."""
    origin, destination, cabin = origin.upper(), destination.upper(), cabin.upper()
    saved = refs if refs is not None else load_route_references()
    configured = saved.get(f"{origin}:{destination}:{cabin}")
    if configured is not None:
        return configured
    from_country = _KNOWN_COUNTRIES.get(origin)
    to_country = _KNOWN_COUNTRIES.get(destination)
    if from_country is None or to_country is None or origin == destination:
        return None
    if from_country == to_country and from_country in {"NO","SE","DK"}:
        group = "domestic"
    elif from_country in _NORDIC_PLUS and to_country in _NORDIC_PLUS:
        group = "nordic"
    elif from_country in _EUROPE and to_country in _EUROPE:
        group = (
            "north_to_europe" if (
                from_country in _NORDIC_PLUS or to_country in _NORDIC_PLUS
            ) else "europe"
        )
    elif ((from_country in _NORDIC_PLUS and to_country in _LONG_HAUL)
          or (to_country in _NORDIC_PLUS and from_country in _LONG_HAUL)):
        group = "long_haul"
    else:
        return None
    return _SAS_CHART[group].get(cabin)
