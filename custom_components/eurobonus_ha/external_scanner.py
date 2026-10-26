"""Safe optional local bridge to an independently installed awardflights server.

The unmodified upstream application owns all SAS login/session handling,
rate limiting and scans. No upstream code is vendored or copied here.

Upstream repo: https://github.com/ericmj/awardflights
It exposes POST /api/scan and GET /api/scan/status. Both endpoints are
UNAUTHENTICATED upstream. Do not expose the server to the public Internet.
"""
from __future__ import annotations

from datetime import date, timedelta
from ipaddress import ip_address, ip_network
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
    # ip.is_private includes reserved and non-LAN networks. Only explicit
    # RFC1918, loopback and IPv6 unique-local addresses may be contacted.
    allowed_networks = (
        "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
        "127.0.0.0/8", "fc00::/7", "::1/128",
    )
    permitted = bool(ip and any(
        ip in ip_network(network) for network in allowed_networks
    ))
    if (
        parts.scheme not in ("http", "https")
        or not permitted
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


def scan_jobs(prefs: dict, today: date) -> list[dict]:
    """Plan bounded, *individual* route and 7-day batches.

    The upstream ScanRunner produces a Cartesian product of origins and
    destinations. Therefore, NEVER send a mixed airport list for round trips:
    it would also scan TRD-TRD / ALC-ALC and other unrelated combinations.
    Jobs are only executed by an explicit Home Assistant button press.
    """
    import re

    def airports(csv: str) -> list[str]:
        result = list(dict.fromkeys(x.strip().upper() for x in csv.split(",")
                                    if x.strip()))
        if not result or len(result) > 8 or any(
            re.fullmatch(r"[A-Z]{3}", x) is None for x in result
        ):
            raise ScannerBridgeError("Choose between 1 and 8 valid IATA airports.")
        return result

    origins = airports(prefs["origins"])
    destinations = airports(prefs["destinations"])
    pairs = [(o, d) for o in origins for d in destinations if o != d]
    if prefs.get("trip_type") == "round_trip":
        pairs += [(d, o) for o in origins for d in destinations if o != d]
    pairs = list(dict.fromkeys(pairs))
    if not pairs:
        raise ScannerBridgeError("No valid departure/destination pair selected.")

    fixed_start = prefs.get("start_date")
    fixed_end = prefs.get("end_date")
    try:
        start = max(date.fromisoformat(fixed_start), today) if fixed_start else today
        requested_end = (
            date.fromisoformat(fixed_end) if fixed_end else
            today + timedelta(days=int(prefs.get("lookahead_days", 7)) - 1)
        )
    except (ValueError, TypeError) as err:
        raise ScannerBridgeError("Invalid travel dates.") from err
    if requested_end < start:
        raise ScannerBridgeError("Selected travel dates are in the past.")
    # The original Home Assistant integration's search horizon is 60 days.
    end = min(requested_end, today + timedelta(days=59))
    jobs = []
    current = start
    while current <= end:
        last = min(end, current + timedelta(days=MAX_DAYS_PER_BUTTON_PRESS - 1))
        for origin, destination in pairs:
            jobs.append({
                "origins": [origin], "destinations": [destination],
                "start_date": current.isoformat(), "end_date": last.isoformat(),
                "max_concurrency": 1, "skip_days": 14,
            })
            if len(jobs) > 200:
                raise ScannerBridgeError(
                    "Search would need over 200 separate jobs. Reduce airport "
                    "choices or shorten the date range."
                )
        current = last + timedelta(days=1)
    return jobs


def scan_payload(prefs: dict, today: date) -> dict:
    """Backward-compatible preview: the first *one-route* planned job only."""
    return scan_jobs(prefs, today)[0]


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
