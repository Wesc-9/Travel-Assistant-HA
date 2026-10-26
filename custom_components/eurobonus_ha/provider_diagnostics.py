"""Human-readable status for award providers without inventing availability.

No search data is ever synthesized. A connection error means unknown,
not "zero award seats".
"""
from __future__ import annotations

from typing import Any


def diagnostic_for(error: BaseException | None, source: str) -> dict[str, str]:
    """Classify recorded provider failures without leaking tokens or headers."""
    if error is None:
        return {"code": "no_response", "reason": "Søket har ennå ikke gitt et bekreftet resultat.",
                "action": "Prøv Sjekk søk nå, eller åpne logger for EuroBonus HA."}
    message = str(error)
    lower = message.lower()
    if "no recognized public cached-flight search tool" in lower or (
        "no award-search tool" in lower or
        "cannot run this cached search" in lower or
        "tool does not expose compatible" in lower
    ):
        return {
            "code": "unsupported_provider",
            "reason": "Den offentlige Seats.aero MCP-kilden tilbyr ikke et kompatibelt søkeverktøy for dette oppsettet.",
            "action": "Dette er ikke et funn på null seter. Vurder awardflights CSV som alternativ datakilde, eller en autorisert Seats.aero-tilkobling når du får tilgang.",
        }
    if "rate limit" in lower or "429" in lower:
        return {"code": "rate_limited",
                "reason": "Datakilden har stoppet søket på grunn av forespørselsgrensen.",
                "action": "Vent på at grensen nullstilles. Unngå gjentatt manuelt søk."}
    if "401" in lower or "403" in lower or "rejected anonymous" in lower or "unauthorized" in lower:
        return {"code": "access_denied",
                "reason": "Datakilden avviste anonym tilgang.",
                "action": "Offentlig MCP-tilgang kan være begrenset. Velg en tilgjengelig, autorisert datakilde."}
    if "results.csv" in lower or "export" in lower:
        return {"code": "csv_missing_or_invalid",
                "reason": "Den lokale awardflights-eksporten kan ikke leses.",
                "action": "Eksporter results.csv fra originalprogrammet og kopier den til Home Assistant-config/eurobonus/results.csv."}
    if "timeout" in lower or "timed out" in lower or "connection" in lower:
        return {"code": "network_error",
                "reason": "Datakilden kunne ikke kontaktes.",
                "action": "Kontroller Home Assistants internettforbindelse, og prøv igjen senere."}
    if "separate" in lower and "requests" in lower:
        return {"code": "too_many_requests",
                "reason": "Søket omfatter for mange separate flyplass- eller datokombinasjoner.",
                "action": "Reduser flyplasser eller datoer for dette søket."}
    return {"code": "provider_error",
            "reason": "Søket kunne ikke fullføres hos valgt datakilde.",
            "action": "Se EuroBonus HA i Home Assistant → System → Logger for detaljert feilmelding."}


def safe_error(error: Any) -> str | None:
    """Keep only a bounded message; do not expose an exception traceback."""
    if error is None:
        return None
    return str(error)[:450]
