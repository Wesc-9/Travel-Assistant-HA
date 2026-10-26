"""Prepare a *manual* Bonussøk comparison without impersonating its private API.

Bonussøk's public site lets humans search SAS award seats, while its MCP
endpoint is login-gated and currently focuses on selected partner flights.
No scraping, guessed query parameters, SAS cookies, or fabricated results.
"""
from __future__ import annotations

import re

BONUSSOK_SEARCH = "https://www.bonussok.no/search"
BONUSSOK_PROVIDER = "Bonussøk.no"
IATA = re.compile(r"^[A-Z]{3}$")
CABIN_LABELS = {
    "any": "Alle",
    "economy": "Economy",
    "premium_economy": "Premium",
    "business": "Business",
    "first": "First (hvis tilbudt)",
}


def _airports(codes: str) -> list[str]:
    choices = list(dict.fromkeys(
        token.strip().upper() for token in codes.split(",") if token.strip()
    ))
    if not 1 <= len(choices) <= 8 or any(not IATA.fullmatch(c) for c in choices):
        raise ValueError("Ugyldige IATA-koder i valgt EuroBonus-søk.")
    return choices


def comparison_details(preferences: dict) -> dict:
    """Provide truthful instructions for recreating this exact route on the site."""
    origins = _airports(str(preferences.get("origins", "")))
    destinations = _airports(str(preferences.get("destinations", "")))
    if set(origins) & set(destinations):
        raise ValueError("Avreise og ankomst kan ikke være samme flyplass.")
    travel = (
        "Tur-retur" if preferences.get("trip_type") == "round_trip"
        else "Én vei"
    )
    cabin = CABIN_LABELS.get(preferences.get("cabin"), "Alle")
    required_seats = int(preferences.get("passengers", 1))
    if not 1 <= required_seats <= 9:
        raise ValueError("Antall bonusseter må være 1–9.")
    max_points = int(preferences.get("max_points", 0))
    if max_points < 0:
        raise ValueError("Maksimal poengpris må være positiv eller 0.")
    departure_from = str(preferences.get("start_date") or "")
    departure_to = str(preferences.get("end_date") or "")
    horizon = int(preferences.get("lookahead_days", 30))
    if departure_from and departure_to:
        date_text = f"{departure_from} til {departure_to}"
    else:
        date_text = f"Neste {horizon} dager"
    return {
        "url": BONUSSOK_SEARCH,
        "origins": origins,
        "destinations": destinations,
        "travel": travel,
        "cabin": cabin,
        "seats": required_seats,
        "max_points": max_points,
        "dates": date_text,
        "stops": int(preferences.get("max_stops", 1)),
        "automatic": False,
        "booking_verified": False,
    }


def comparison_message(preferences: dict) -> str:
    """Show the user's configured search in a Home Assistant notification."""
    data = comparison_details(preferences)
    origins = ", ".join(data["origins"])
    destinations = ", ".join(data["destinations"])
    point_budget = (
        f"{data['max_points']:,}".replace(",", " ") + " poeng"
        if data["max_points"] else "Ingen maksgrense"
    )
    return "\n".join([
        "**Alternativ datakilde – manuelt nettsøk**",
        "",
        f"[Åpne Bonussøk.no]({data['url']})",
        "",
        "Bruk samme valg som i EuroBonus HA:",
        f"- **Fra:** {origins}",
        f"- **Til:** {destinations}",
        f"- **Reise:** {data['travel']}",
        f"- **Periode:** {data['dates']}",
        f"- **Klasse:** {data['cabin']}",
        f"- **Antall bonusseter:** {data['seats']}",
        f"- **Poenggrense:** {point_budget}",
        f"- **Maks mellomlandinger:** {data['stops']}",
        "",
        "Bonussøk kan kreve innlogging eller abonnement. Gratisnivået",
        "oppgir normalt ett direkte SAS-søk per dag. Du må velge ruten",
        "på nettsiden: ingen offisiell ruteutfylt søkelenke er dokumentert.",
        "",
        "**Dette er et manuelt sammenligningssøk.** EuroBonus HA henter",
        "ikke automatisk Bonussøk-resultater, og mobilvarsler kommer",
        "ikke fra denne nettsiden. Bekreft seter og poeng hos SAS.",
    ])
