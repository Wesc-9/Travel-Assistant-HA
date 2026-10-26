"""Safe optional local bridge to an independently installed awardflights server.

The unmodified upstream application owns all SAS login/session handling,
rate limiting and scans. No upstream code is vendored or copied here.

Upstream repo: https://github.com/ericmj/awardflights
It exposes POST /api/scan and GET /api/scan/status. Both endpoints are
UNAUTHENTICATED upstream. Do not expose the server to the public Internet.
"""
from __future__ import annotations

from datetime import date, timedelta
from ipaddress import ip_address
from urllib.parse import urlsplit

import aiohttp

MAX_ROUTE_DAYS = 28
MAX_DAYS_PER_BUTTON_PRESS = 7


class ScannerBridgeError(ValueError):
    """The independent scanner is unavailable or rejected this request."""


def validate_scanner_url(value: str) -> str:
    """Permit only local/private literal IPs, no DNS names or URL payloads."""
    if not isinstance(value, str):
        raise ValueError("Scanner address must be a local URL.")
    address = value.strip().rstrip("/")
    if not address:
        return ""
    try:
        parts = urlsplit(address)
        host = parts.hostname
        ip = ip_address(host) if host else None
        port = parts.port
    except (ValueError, TypeError) as exc:
        raise ValueError("Scanner URL must use a private IP address.") from exc
    if (
        parts.scheme not in ("http", "https")
        or not ip
        or not (ip.is_private or ip.is_loopback)
        or ip.is_link_local or ip.is_multicast or ip.is_unspecified
        or parts.username is not None or parts.password is not None
        or parts.path not in ("", "/") or parts.query or parts.fragment
        or port is None
    ):
        raise ValueError(
            "Only a private-network IP and port are allowed, "
            "e.g. http://192.168.1.10:4000. Do not expose the scanner publicly."
        )
    if not (1 <= port <= 65535):
        raise ValueError("Invalid scanner port.")
    return address


def scan_payload(prefs: dict, today: date) -> dict:
    """Bound each button-triggered scan to avoid accidental SAS request floods."""
    origins = list(dict.fromkeys(x.strip().upper() for x in prefs["origins"].split(",")
                                 if x.strip()))
    dests = list(dict.fromkeys(x.strip().upper() for x in prefs["destinations"].split(",")
                               if x.strip()))
    if not origins or not dests:
        raise ScannerBridgeError("Choose valid departure and arrival airports.")
    direction_pairs = len(origins) * len(dests)
    if prefs.get("trip_type") == "round_trip":
        direction_pairs *= 2
    # Upstream scans a Cartesian product of origins and destinations.
    # Account for that actual cardinality before submitting the job.
    all_origins = sorted(set(origins + (
        dests if prefs.get("trip_type") == "round_trip" else []
    )))
    all_destinations = sorted(set(dests + (
        origins if prefs.get("trip_type") == "round_trip" else []
    )))
    direction_pairs = len(all_origins) * len(all_destinations)
    if direction_pairs > 4:
        raise ScannerBridgeError(
            "The original scanner would generate more than four airport pairs "
            "from these selections. Choose fewer airports or split the scan "
            "into jobs in the original application's UI."
        )
    fixed_start = prefs.get("start_date")
    fixed_end = prefs.get("end_date")
    start = max(date.fromisoformat(fixed_start), today) if fixed_start else today
    requested_end = (date.fromisoformat(fixed_end) if fixed_end
                     else today + timedelta(days=int(prefs.get("lookahead_days", 7)) - 1))
    end = min(requested_end, start + timedelta(days=MAX_DAYS_PER_BUTTON_PRESS - 1))
    if end < start:
        raise ScannerBridgeError("Selected travel dates are in the past.")
    if ((end - start).days + 1) * direction_pairs > MAX_ROUTE_DAYS:
        raise ScannerBridgeError("Too many airport/date combinations for one scan.")
    return {
        "origins": all_origins,
        "destinations": all_destinations,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "max_concurrency": 1,
        "skip_days": 14,
    }


async def scanner_call(
    session: aiohttp.ClientSession, base_url: str, *,
    method: str = "GET", payload: dict | None = None,
) -> dict:
    """Call only the exact fixed upstream endpoints with redirects disabled."""
    host = validate_scanner_url(base_url)
    if not host:
        raise ScannerBridgeError("Set the local scanner address in Configure first.")
    suffix = "/api/scan" if method == "POST" else "/api/scan/status"
    try:
        timeout = aiohttp.ClientTimeout(total=12)
        async with session.request(
            method, host + suffix,
            json=payload if method == "POST" else None,
            allow_redirects=False, timeout=timeout,
        ) as response:
            if response.status == 409:
                raise ScannerBridgeError("The awardflights scanner is already running.")
            if response.status == 422:
                raise ScannerBridgeError(
                    "Scanner rejected the job. Confirm SAS credentials are configured "
                    "inside the original awardflights application."
                )
            if response.status != 200:
                raise ScannerBridgeError(f"Scanner returned HTTP {response.status}.")
            if "json" not in response.headers.get("content-type", ""):
                raise ScannerBridgeError("Scanner returned a non-JSON response.")
            output = await response.json()
            if not isinstance(output, dict):
                raise ScannerBridgeError("Unexpected scanner response.")
            return output
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise ScannerBridgeError("Cannot connect to private awardflights scanner.") from exc
