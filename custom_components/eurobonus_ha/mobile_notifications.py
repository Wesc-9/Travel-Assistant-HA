"""EuroBonus mobile notifications with safe booking URLs.

The integration only targets Home Assistant Companion app services registered
as notify.mobile_app_*. A target is selected from HA, not entered as free text.
Never invent a flight-specific checkout URL from airport/date data.
"""
from __future__ import annotations

import logging
from urllib.parse import urlsplit

from .airports import booking_url

_LOGGER = logging.getLogger(__name__)
NO_MOBILE = "none"
MAX_PUSHES_PER_SCAN = 5


def available_mobiles(hass) -> list[tuple[str, str]]:
    """Return registered mobile-app notify service names, excluding generic notify."""
    services = hass.services.async_services().get("notify", {})
    return sorted(
        (
            (name, name.removeprefix("mobile_app_").replace("_", " ").strip().title())
            for name in services
            if name.startswith("mobile_app_")
        ),
        key=lambda item: item[1].casefold(),
    )


def is_registered_mobile(hass, name: str | None) -> bool:
    return bool(
        isinstance(name, str)
        and name.startswith("mobile_app_")
        and name in dict(available_mobiles(hass))
    )


def safe_booking_link(flight: dict | None, preferences: dict) -> tuple[str, bool]:
    """Prefer a validated SAS booking link; otherwise open official SAS award search.

    Provider URLs are untrusted. Do not follow user-supplied arbitrary domains,
    javascript schemes, credentials, ports or HTTP links.
    """
    proposed = (flight or {}).get("booking_url")
    if isinstance(proposed, str):
        try:
            parsed = urlsplit(proposed)
            host = (parsed.hostname or "").lower().rstrip(".")
            allowed = host in ("sas.no", "flysas.com") or (
                host.endswith(".sas.no") or host.endswith(".flysas.com")
            )
            if (
                parsed.scheme == "https" and allowed
                and not parsed.username and not parsed.password
                and parsed.port in (None, 443)
                and len(proposed) <= 2048
            ):
                return proposed, bool((flight or {}).get("booking_url_is_prefilled"))
        except ValueError:
            pass
    return booking_url(preferences), False


def format_award(flight: dict) -> str:
    """Compact mobile text for a single newly matched itinerary."""
    direction = f"{flight['origin']} → {flight['destination']}"
    date_range = flight["date"]
    if flight.get("return_date"):
        date_range += f" – {flight['return_date']}"
    cost = flight.get("points")
    price = f"{cost:,}".replace(",", " ") + " poeng" if cost is not None else "ukjent poengpris"
    if flight.get("points_is_estimate") or flight.get("points_require_booking_check"):
        price = (
            f"{cost:,}".replace(",", " ") + " poeng (SAS standardpris, faktisk tilbud ukjent)"
            if cost is not None else "faktisk poengpris ukjent"
        )
    seats = flight.get("seats")
    seat_text = f", {seats} seter" if seats is not None else ""
    return f"{direction} | {date_range} | {flight.get('cabin', 'bonusreise')} | {price}{seat_text}"


async def async_send_mobile(hass, target: str, *, title: str, message: str, url: str) -> None:
    """Deliver a Companion app push; tapping it or its button opens the SAS URL."""
    if not is_registered_mobile(hass, target):
        raise ValueError("Valgt mobil finnes ikke som notify.mobile_app_-tjeneste.")
    await hass.services.async_call(
        "notify", target,
        {
            "title": title,
            "message": message,
            "data": {
                "url": url,          # Home Assistant Companion iOS
                "clickAction": url,  # Home Assistant Companion Android
                "actions": [
                    {"action": "URI", "title": "Åpne hos SAS", "uri": url},
                ],
            },
        },
        blocking=True,
    )


async def async_send_test(hass, target: str, preferences: dict) -> None:
    """Send a sample push without querying seats or mutating price history."""
    if not is_registered_mobile(hass, target):
        raise ValueError("Velg en registrert mobil under Konfigurer → Varsler først.")
    url, _ = safe_booking_link(None, preferences)
    await async_send_mobile(
        hass, target,
        title="EuroBonus HA – testvarsel",
        message=(
            "Testvarsel fungerer! Trykk her for å åpne SAS sitt "
            "bonusreisesøk. Lenken er ikke en ferdig utfylt bestilling."
        ),
        url=url,
    )


async def async_push_findings(hass, target: str, flights: list[dict],
                              preferences: dict, *, price_drop: bool = False) -> int:
    """Send only new/dropped flights. Never resend the whole current result list.

    Persisted deduplication is handled by the coordinator before this call.
    """
    if not target or target == NO_MOBILE:
        return 0
    if not is_registered_mobile(hass, target):
        _LOGGER.warning("EuroBonus notify target %r is no longer registered", target)
        return 0
    sent = 0
    for flight in flights[:MAX_PUSHES_PER_SCAN]:
        url, exact = safe_booking_link(flight, preferences)
        title = "EuroBonus HA – poengpris redusert" if price_drop else "EuroBonus HA – nye bonusseter"
        footer = (
            "Trykk for bestillingslenken; kontroller seter og poeng hos SAS."
            if exact else
            "Trykk for SAS sitt bonusreisesøk; velg reisen der og bekreft pris/ledighet."
        )
        await async_send_mobile(
            hass, target, title=title,
            message=f"{format_award(flight)}. {footer}",
            url=url,
        )
        sent += 1
    return sent
