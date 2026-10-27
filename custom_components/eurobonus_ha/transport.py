"""HTTP transport for services the user is authorized to access.

Does not contain SAS cookies, TLS impersonation, Cloudflare workarounds,
undocumented booking endpoints, or web scraping.
"""
from __future__ import annotations

from datetime import timedelta
from ipaddress import ip_address
from urllib.parse import urlsplit
import asyncio
import json
from aiohttp import ClientError

SEATS_AERO_URL = "https://seats.aero/partnerapi/search"


class FeedError(ValueError):
    """A provider request failed or returned unexpected data."""


def validate_authorized_url(url: str) -> str:
    if not isinstance(url, str) or not url:
        return ""
    if len(url) > 1024:
        raise FeedError("Offer feed URL is too long.")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or
            parsed.username or parsed.password or parsed.fragment):
        raise FeedError("Authorized price provider must use an HTTPS URL.")
    if parsed.port not in (None, 443):
        raise FeedError("Only standard HTTPS port 443 is supported.")
    if parsed.hostname.lower() in ("localhost", "127.0.0.1", "::1"):
        raise FeedError("Do not configure a loopback URL.")
    try:
        if not ip_address(parsed.hostname).is_global:
            raise FeedError("Private or reserved IP addresses are not supported.")
    except ValueError as exc:
        if isinstance(exc, FeedError):
            raise
    return url


async def _json_get(session, url: str, *, params: dict, headers: dict) -> dict:
    try:
        async with session.get(
            url, params=params, headers=headers,
            timeout=30, allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise FeedError(f"Provider returned HTTP {response.status}.")
            if "json" not in response.headers.get("Content-Type", ""):
                raise FeedError("Provider did not return JSON.")
            raw = await response.content.read(1_500_001)
            if len(raw) > 1_500_000:
                raise FeedError("Provider response exceeds 1.5 MB.")
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise FeedError("Provider response must be a JSON object.")
            return value
    except (asyncio.TimeoutError, OSError, ClientError) as exc:
        raise FeedError("Provider connection error or timeout.") from exc
    except (ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, FeedError):
            raise
        raise FeedError("Could not decode provider JSON.") from exc


async def get_offers(session, url: str, token: str, *,
                     origin: str, destination: str, date: str,
                     return_date: str, passengers: int) -> dict:
    validate_authorized_url(url)
    if not url:
        raise FeedError("No authorized Offers feed configured.")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    params = {
        "from": origin, "to": destination,
        "outDate": date.replace("-", ""),
        "adt": str(passengers),
        "bookingFlow": "points",
    }
    if return_date:
        params["inDate"] = return_date.replace("-", "")
    return await _json_get(session, url, params=params, headers=headers)


async def get_partner_candidates(session, key: str, *,
                                 origin: str, destination: str,
                                 start: str, end: str) -> dict:
    if not key:
        raise FeedError("Seats.aero API key not configured.")
    return await _json_get(
        session, SEATS_AERO_URL,
        params={
            "origin_airport": origin,
            "destination_airport": destination,
            "start_date": start,
            "end_date": end,
            "take": "500",
            "include_trips": "false",
            "only_direct_flights": "false",
        },
        headers={
            "Accept": "application/json",
            "Partner-Authorization": key,
        },
    )


async def get_eurobonus_cached(session, key: str, *,
                               origin: str, destination: str,
                               start: str, end: str) -> dict:
    """Single Seats.aero cached search for EuroBonus, including filtered pricing.

    This queries a published Partner API, not SAS' protected booking site.
    """
    if not key:
        raise FeedError("Seats.aero API key not configured.")
    return await _json_get(
        session, SEATS_AERO_URL,
        params={
            "origin_airport": origin,
            "destination_airport": destination,
            "start_date": start,
            "end_date": end,
            "sources": "eurobonus",
            "include_filtered": "true",
            "take": "500",
            "include_trips": "false",
        },
        headers={
            "Accept": "application/json",
            "Partner-Authorization": key,
        },
    )


async def get_eurobonus_trips(session, key: str, availability_id: str) -> dict:
    """Retrieve specific priced itineraries for one cached availability row."""
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]{8,96}", availability_id):
        raise FeedError("Invalid availability ID from provider.")
    return await _json_get(
        session, f"https://seats.aero/partnerapi/trips/{availability_id}",
        params={"include_filtered": "true"},
        headers={
            "Accept": "application/json",
            "Partner-Authorization": key,
        },
    )
