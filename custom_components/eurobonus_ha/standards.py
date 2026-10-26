"""Official SAS EuroBonus award chart reference values, checked 2026-10-26.

IMPORTANT: Route zones are only inferred for conservatively mapped IATA airports.
Unknown zones have no automatic reference; we never claim the provider guarantees
a specific points fare. SaaS "SAS Bonus" chart is one-way; partner is RT.
For partner one-way SAS says 60% of the published return fare.
"""
from __future__ import annotations

from typing import Any

SAS_SOURCE = "https://www.sas.no/eurobonus/bonusreiser"
PARTNER_SOURCE = "https://www.sas.no/eurobonus/poeng/bruke/partnerbonusreiser/"

SAS_CATEGORIES = {
    "domestic": {"economy": 5000, "premium_economy": 10000},
    "nordic_plus": {"economy": 10000, "business": 20000},
    "nordic_plus_europe": {"economy": 15000, "business": 35000},
    "europe_europe": {"economy": 25000, "business": 40000},
    "asia_north_america": {"economy": 30000, "premium_economy": 45000, "business": 60000},
}
SAS_CATEGORY_LABELS = {
    "domestic": "SAS: innenlands i Norge, Sverige eller Danmark",
    "nordic_plus": "SAS: mellom land i Norden+",
    "nordic_plus_europe": "SAS: Norden+ til/fra øvrige Europa",
    "europe_europe": "SAS: mellom øvrige europeiske destinasjoner",
    "asia_north_america": "SAS: til/fra Asia og Nord-Amerika",
}
PARTNER_ZONES = {
    "europe": "Europa",
    "north_america": "Nord-Amerika",
    "central_america": "Mellom-Amerika og Karibia",
    "south_america": "Sør-Amerika",
    "north_africa_middle_east": "Nord-/Sentral-Afrika og Midtøsten",
    "southern_africa": "Sør-Afrika",
    "central_east_south_asia": "Sentral-, Øst- og Sør-Asia",
    "southeast_asia": "Sørøst-Asia",
    "pacific": "Stillehavet",
    "domestic_denmark": "Innenriks Danmark (partner)",
    "domestic_norway": "Innenriks Norge (partner)",
    "domestic_sweden": "Innenriks Sverige (partner)",
    "domestic_spain": "Innenriks Spania (partner)",
    "domestic_france": "Innenriks fransk storbyområde (partner)",
}
PARTNER_MAJOR_ZONES = tuple(list(PARTNER_ZONES)[:9])
# Return-ticket fares (Economy, Premium, Business, First), partner chart.
# Explicit directional rows, not a symmetric approximation.
ROWS: dict[str, dict[str, tuple[int | None, ...]]] = {}
def _row(origin: str, fare_rows: list[tuple[int | None, ...]]) -> None:
    ROWS[origin] = dict(zip(PARTNER_MAJOR_ZONES, fare_rows, strict=True))

_row("europe", [
    (40000,None,80000,None),(70000,105000,140000,175000),
    (80000,120000,180000,200000),(90000,135000,190000,225000),
    (60000,90000,130000,140000),(90000,135000,180000,225000),
    (90000,135000,180000,225000),(95000,142500,190000,257500),
    (140000,210000,280000,380000),
])
_row("north_america", [
    (70000,105000,140000,175000),(25000,37500,50000,70000),
    (37500,56250,75000,95000),(50000,75000,100000,120000),
    (80000,120000,160000,190000),(100000,150000,200000,235000),
    (90000,135000,180000,225000),(90000,135000,180000,225000),
    (90000,135000,180000,225000),
])
_row("central_america", [
    (80000,120000,180000,200000),(37500,56250,75000,95000),
    (25000,37500,50000,70000),(37500,56250,75000,95000),
    (90000,135000,180000,212500),(85000,127500,170000,205000),
    (100000,150000,200000,237500),(100000,150000,200000,237500),
    (100000,150000,200000,237500),
])
_row("south_america", [
    (90000,135000,190000,225000),(50000,75000,100000,120000),
    (37500,56250,75000,95000),(37500,56250,75000,70000),
    (100000,150000,200000,235000),(70000,105000,140000,175000),
    (110000,165000,220000,250000),(110000,165000,220000,250000),
    (110000,165000,220000,250000),
])
_row("north_africa_middle_east", [
    (60000,90000,130000,140000),(80000,120000,160000,190000),
    (90000,135000,180000,212500),(100000,150000,200000,235000),
    (25000,37500,50000,70000),(60000,90000,120000,140000),
    (80000,120000,160000,190000),(70000,105000,140000,130000),
    (100000,150000,200000,235000),
])
_row("southern_africa", [
    (90000,135000,180000,225000),(100000,150000,200000,235000),
    (85000,127500,170000,205000),(70000,105000,140000,175000),
    (60000,90000,120000,140000),(25000,37500,50000,70000),
    (120000,180000,240000,285000),(90000,135000,180000,225000),
    (100000,150000,200000,235000),
])
_row("central_east_south_asia", [
    (90000,135000,180000,225000),(90000,135000,180000,225000),
    (100000,150000,200000,237500),(110000,165000,220000,250000),
    (80000,120000,160000,190000),(120000,180000,240000,285000),
    (25000,37500,50000,70000),(50000,75000,100000,120000),
    (70000,105000,140000,175000),
])
_row("southeast_asia", [
    (95000,142500,190000,257500),(90000,135000,180000,225000),
    (100000,150000,200000,237500),(110000,165000,220000,250000),
    (70000,105000,140000,130000),(90000,135000,180000,225000),
    (50000,75000,100000,120000),(25000,37500,50000,70000),
    (70000,105000,140000,175000),
])
_row("pacific", [
    (140000,210000,280000,380000),(90000,135000,180000,225000),
    (100000,150000,200000,237500),(110000,165000,220000,250000),
    (100000,150000,200000,235000),(100000,150000,200000,235000),
    (70000,105000,140000,175000),(70000,105000,140000,175000),
    (25000,37500,50000,70000),
])
CABIN_INDEX = {"economy":0,"premium_economy":1,"business":2,"first":3}


def published_standard(preferences: dict[str, Any], cabin: str) -> dict[str, Any]:
    """Return a per-one-way comparison; never confuse partner RT with OW."""
    source_type = preferences.get("fare_program", "sas")
    if preferences.get("standard_mode", "official") == "custom":
        reference = int(preferences.get("reference_points", 0))
        return {
            "points": reference or None, "reference_type": "custom",
            "fare_program": source_type, "basis": "Custom comparison, per one-way",
            "source_url": None, "return_points": None,
            "label": "Egen sammenligningspris",
        }
    if source_type == "sas":
        category = preferences.get("sas_category", "nordic_plus_europe")
        price = SAS_CATEGORIES.get(category, {}).get(cabin)
        return {
            "points": price, "reference_type": "official",
            "fare_program": "sas", "basis": "SAS Bonus, one-way",
            "source_url": SAS_SOURCE, "return_points": None,
            "label": SAS_CATEGORY_LABELS.get(category, "Unknown SAS route group"),
        }
    origin = preferences.get("partner_origin_zone", "europe")
    dest = preferences.get("partner_destination_zone", "europe")
    if origin == dest and origin.startswith("domestic_"):
        row = (20000,None,40000,None)
    elif origin in ROWS and dest in ROWS[origin]:
        row = ROWS[origin][dest]
    else:
        row = (None,None,None,None)
    round_trip = row[CABIN_INDEX[cabin]] if cabin in CABIN_INDEX else None
    one_way = int(round_trip * 0.6) if round_trip is not None else None
    return {
        "points": one_way, "reference_type": "official",
        "fare_program": "partner", "basis": "Partner, one-way (60% of round-trip)",
        "source_url": PARTNER_SOURCE, "return_points": round_trip,
        "label": f"Partner: {PARTNER_ZONES.get(origin, origin)} → {PARTNER_ZONES.get(dest, dest)}",
    }


def all_published_standards(preferences: dict[str, Any]) -> dict[str, dict]:
    """Expose the chart for Economy/Premium/Business/First to HA sensors."""
    return {cabin: published_standard(preferences, cabin) for cabin in CABIN_INDEX}
