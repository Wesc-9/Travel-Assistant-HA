"""Minimal anonymous Streamable HTTP MCP client for Seats.aero.

No SAS credentials, no API keys, no scraping and no hidden endpoints.
Tool discovery is runtime-based because Seats.aero's MCP tool schemas may evolve.
"""
from __future__ import annotations

from datetime import date, timedelta
import json
import re
from typing import Any

import aiohttp

from .const import MCP_ENDPOINT


class MCPError(Exception):
    """MCP communication or unsupported public search capability."""


class SeatsMCPClient:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self.session = session
        self.session_id: str | None = None
        self.protocol_version = "2025-06-18"
        self.next_id = 0

    async def _call(self, method: str, params: dict | None = None, *, notification=False) -> dict:
        self.next_id += 1
        body = {"jsonrpc": "2.0", "method": method}
        if not notification:
            body["id"] = self.next_id
        if params is not None:
            body["params"] = params
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": self.protocol_version,
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        try:
            async with self.session.post(
                MCP_ENDPOINT, json=body, headers=headers,
                timeout=aiohttp.ClientTimeout(total=45),
            ) as response:
                if response.status in (401, 403):
                    raise MCPError("Seats.aero rejected anonymous MCP access. The public service may have changed.")
                if response.status == 429:
                    raise MCPError("Seats.aero MCP rate limit reached; try again later.")
                if response.status >= 400:
                    raise MCPError(f"Seats.aero MCP HTTP {response.status}")
                if session_id := response.headers.get("Mcp-Session-Id"):
                    self.session_id = session_id
                raw = await response.text()
                if notification and not raw.strip():
                    return {}
                content_type = response.headers.get("Content-Type", "")
                if "text/event-stream" in content_type:
                    events = []
                    for line in raw.splitlines():
                        if line.startswith("data:"):
                            try:
                                events.append(json.loads(line[5:].strip()))
                            except json.JSONDecodeError:
                                pass
                    data = next((x for x in reversed(events) if x.get("id") == body.get("id")), None)
                    if data is None:
                        raise MCPError("MCP server did not return a matching SSE response.")
                else:
                    try:
                        data = json.loads(raw) if raw.strip() else {}
                    except json.JSONDecodeError as err:
                        raise MCPError("MCP server returned invalid JSON.") from err
                if "error" in data:
                    error = data["error"]
                    raise MCPError(f"MCP error: {error.get('message', error)}")
                return data.get("result", {})
        except (aiohttp.ClientError, TimeoutError) as err:
            raise MCPError(f"MCP connection failed: {err}") from err

    async def search(
        self, *, origins: list[str], destinations: list[str],
        start: date, end: date, cabin: str, passengers: int,
    ) -> list[Any]:
        initialized = await self._call("initialize", {
            "protocolVersion": self.protocol_version,
            "capabilities": {},
            "clientInfo": {"name": "Eurobonus Home Assistant", "version": "0.4.4"},
        })
        self.protocol_version = initialized.get("protocolVersion", self.protocol_version)
        await self._call("notifications/initialized", notification=True)
        available = await self._call("tools/list", {})
        tools = available.get("tools", [])
        if not isinstance(tools, list):
            raise MCPError("MCP tools/list returned an unexpected result.")
        # Prefer published public search tools, not live/search-with-account APIs.
        candidates = sorted(
            (t for t in tools if isinstance(t, dict) and _score(t) > 0),
            key=_score, reverse=True,
        )
        if not candidates:
            raise MCPError("No suitable anonymous award-search tool exposed by Seats.aero.")
        for tool in candidates:
            try:
                variants = _build_arguments(
                    tool.get("inputSchema", {}), origins, destinations,
                    start, end, cabin, passengers,
                )
            except MCPError:
                continue
            all_results = []
            for arguments in variants:
                result = await self._call("tools/call", {
                    "name": tool["name"], "arguments": arguments,
                })
                if result.get("isError"):
                    detail = result.get("content", [])
                    raise MCPError(f"MCP search tool error: {str(detail)[:250]}")
                all_results.append(result)
            return all_results
        raise MCPError(
            "Seats.aero has no award-search tool compatible with the configured route/date filters. "
            "Try a single airport and a shorter date range."
        )


def _score(tool: dict) -> int:
    text = (tool.get("name", "") + " " + tool.get("description", "")).lower()
    name = tool.get("name", "").lower()
    if any(x in name for x in ("live", "alert", "transfer", "booking", "hotel", "deal", "upgrade")):
        return 0
    if not ("search" in name or "availability" in name):
        return 0
    return (20 if "award" in text else 0) + (12 if "search" in name else 4) + (8 if "flight" in text else 0)


def _build_arguments(
    schema: dict, origins: list[str], destinations: list[str],
    start: date, end: date, cabin: str, passengers: int,
) -> list[dict]:
    """Match documented JSON Schema parameter names, never guess private endpoints."""
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise MCPError("Unexpected search tool schema.")
    args = {}
    found_origin = found_dest = found_date = False
    has_range = False
    single_date_key = None
    for key, spec in properties.items():
        normalized = re.sub(r"[^a-z]", "", key.lower())
        spec = spec if isinstance(spec, dict) else {}
        if normalized in ("origins", "originairports", "departureairports", "fromairports"):
            args[key] = origins if spec.get("type") == "array" else ",".join(origins)
            found_origin = True
        elif normalized in ("destinations", "destinationairports", "arrivalairports", "toairports"):
            args[key] = destinations if spec.get("type") == "array" else ",".join(destinations)
            found_dest = True
        elif normalized in ("origin", "originairport", "from", "fromairport", "departureairport"):
            if len(origins) > 1:
                raise MCPError("Selected tool accepts one origin at a time.")
            args[key] = origins[0]
            found_origin = True
        elif normalized in ("destination", "destinationairport", "to", "toairport", "arrivalairport"):
            if len(destinations) > 1:
                raise MCPError("Selected tool accepts one destination at a time.")
            args[key] = destinations[0]
            found_dest = True
        elif normalized in ("startdate", "datefrom", "fromdate", "departuredatefrom", "departurestartdate", "earliestdate"):
            args[key] = start.isoformat()
            found_date = has_range = True
        elif normalized in ("enddate", "dateto", "todate", "departuredateto", "departureenddate", "latestdate"):
            args[key] = end.isoformat()
            found_date = has_range = True
        elif normalized in ("date", "departuredate", "traveldate"):
            single_date_key = key
            args[key] = start.isoformat()
            found_date = True
        elif normalized in ("cabin", "cabinclass", "class", "travelclass"):
            enum = spec.get("enum")
            value = cabin
            if cabin == "any":
                if not enum:
                    continue
                match = next((x for x in enum if str(x).lower() in ("all", "any")), None)
                if match is None:
                    continue
                value = match
            elif enum:
                match = next((x for x in enum if re.sub(r"[^a-z]", "", str(x).lower()) ==
                              re.sub(r"[^a-z]", "", cabin)), None)
                if match is None:
                    continue
                value = match
            args[key] = value
        elif normalized in ("passengers", "adults", "seatcount", "seats", "numberofpassengers"):
            args[key] = passengers
        elif normalized in ("program", "programs", "source", "sources", "loyaltyprogram", "mileageprogram"):
            enums = spec.get("enum", [])
            match = next((v for v in enums if "eurobonus" in str(v).lower()), None)
            value = match or "eurobonus"
            args[key] = [value] if spec.get("type") == "array" else value
        elif normalized in ("limit", "maxresults", "pagesize"):
            args[key] = 100
    if not (found_origin and found_dest and found_date):
        raise MCPError("The search tool is missing route or date filtering parameters.")
    if not has_range and end > start:
        if single_date_key is None:
            raise MCPError("This MCP search tool does not support date intervals.")
        if (end - start).days >= 7:
            raise MCPError("This search tool supports single dates only; select a date range of 7 days or less.")
        variants = []
        for index in range((end - start).days + 1):
            current = dict(args)
            current[single_date_key] = (start + timedelta(days=index)).isoformat()
            variants.append(current)
    else:
        variants = [args]
    unknown = set(schema.get("required", [])) - set(args)
    if unknown:
        raise MCPError("Search tool requires unsupported fields: " + ", ".join(sorted(unknown)))
    return variants


def _get(row: dict, *keys):
    """Retrieve fields from different documented JSON result conventions."""
    index = {re.sub(r"[^a-z0-9]", "", k.lower()): v for k, v in row.items()}
    for key in keys:
        value = index.get(re.sub(r"[^a-z0-9]", "", key.lower()))
        if value is not None:
            return value
    return None


def _as_bool(value) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    return str(value).lower() in ("yes", "true", "1", "available")


def _number(value) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        candidate = value.replace(",", "").replace(" ", "").replace("points", "").strip()
        if candidate.isdigit():
            return int(candidate)
    return None


def _extract(obj: Any, depth: int = 0) -> list[dict]:
    """Unwrap JSON-compatible MCP content, including text blocks with JSON strings."""
    if depth > 8:
        return []
    if isinstance(obj, str):
        try:
            return _extract(json.loads(obj), depth + 1)
        except json.JSONDecodeError:
            return []
    if isinstance(obj, list):
        rows = []
        for item in obj:
            rows.extend(_extract(item, depth + 1))
        return rows
    if not isinstance(obj, dict):
        return []
    if (_get(obj, "origin", "originAirport", "departureAirport", "from")
            and _get(obj, "destination", "destinationAirport", "arrivalAirport", "to")
            and _get(obj, "date", "departureDate", "flightDate")):
        return [obj]
    rows = []
    for key in ("structuredContent", "content", "text", "results", "flights", "data", "availability", "trips", "items", "awards", "routes"):
        candidate = _get(obj, key)
        if candidate is not None:
            rows.extend(_extract(candidate, depth + 1))
    return rows


def _explicit_empty_results(value: Any, depth: int = 0) -> bool:
    """Recognize a genuine structured empty result, not an unparsed text summary."""
    if depth > 8:
        return False
    if isinstance(value, str):
        try:
            return _explicit_empty_results(json.loads(value), depth + 1)
        except json.JSONDecodeError:
            return False
    if isinstance(value, list):
        return any(_explicit_empty_results(v, depth + 1) for v in value)
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in ("results", "data", "flights", "availability", "trips", "items", "awards") and item == []:
                return True
            if isinstance(item, (list, dict, str)) and _explicit_empty_results(item, depth + 1):
                return True
    return False


CABIN_FIELDS = {
    "economy": ("Y", "Economy"),
    "premium_economy": ("W", "PremiumEconomy"),
    "business": ("J", "Business"),
    "first": ("F", "First"),
}


def normalize_results(
    payload: Any, *, cabin: str, passengers: int, max_points: int,
    origins: set[str], destinations: set[str], start: date, end: date,
    min_points: int = 0, deal_threshold_points: int = 0,
    reference_points: int = 15000, only_deals: bool = False,
    standards: dict[str, dict] | None = None,
    only_below_standard: bool = False,
) -> list[dict]:
    """Normalize only structured, evidenced availability, never synthesize flights."""
    candidates = _extract(payload)
    if not candidates:
        # A successful search returning [] is valid, not a transport failure.
        # A plain prose response is NOT proof of no flights.
        if _explicit_empty_results(payload):
            return []
        raise MCPError(
            "The MCP tool returned no structured flight records. "
            "Its output format may have changed; check integration logs."
        )
    output: list[dict] = []
    seen: set[tuple] = set()
    for row in candidates:
        origin = str(_get(row, "origin", "originAirport", "departureAirport", "from") or "").upper()
        destination = str(_get(row, "destination", "destinationAirport", "arrivalAirport", "to") or "").upper()
        raw_date = _get(row, "date", "departureDate", "flightDate")
        try:
            when = date.fromisoformat(str(raw_date)[:10])
        except (ValueError, TypeError):
            continue
        if origin not in origins or destination not in destinations or not start <= when <= end:
            continue
        program = _get(row, "source", "program", "mileageProgram", "loyaltyProgram")
        if program and "eurobonus" not in str(program).lower() and str(program).lower() != "sas":
            continue
        row_cabin = str(_get(row, "cabin", "cabinClass", "travelClass") or "").lower()
        selected = CABIN_FIELDS if cabin == "any" else {cabin: CABIN_FIELDS[cabin]}
        for cabin_name, (prefix, label) in selected.items():
            if row_cabin and re.sub(r"[^a-z]", "", row_cabin) != re.sub(r"[^a-z]", "", cabin_name):
                continue
            available = _as_bool(_get(row, f"{prefix}Available", f"{label}Available"))
            seats = _number(_get(row, f"{prefix}Seats", f"{label}Seats", "availableSeats", "seats"))
            points = _number(_get(row, f"{prefix}MileageCost", f"{label}MileageCost",
                                  f"{prefix}Points", f"{label}Points", "points", "miles", "mileageCost"))
            if available is None:
                available = _as_bool(_get(row, "available", "hasAvailability"))
            if available is False or (seats is not None and seats < passengers):
                continue
            if available is not True and (seats is None or seats < passengers):
                continue
            if passengers > 1 and seats is None:
                continue  # Never claim multiple award seats when count is unknown.
            standard = (standards or {}).get(cabin_name, {})
            standard_points = standard.get("points")
            below_standard = (
                standard_points is not None and points is not None
                and points < standard_points
            )
            if only_below_standard and not below_standard:
                continue
            if max_points and (points is None or points > max_points):
                continue
            if min_points and (points is None or points < min_points):
                continue
            if only_deals and (points is None or points > deal_threshold_points):
                continue
            flight_no = str(_get(row, "flightNumber", "flight", "flightNo") or "")
            dep_time = str(_get(row, "departureTime", "departureDateTime") or "")
            effective_reference = (standard_points if standards is not None else reference_points)
            booking_link = _get(
                row, "bookingUrl", "bookingLink", "bookingURI", "bookingHref",
                "deepLink",
            )
            entry = {
                "date": when.isoformat(), "origin": origin, "destination": destination,
                "cabin": cabin_name, "seats": seats, "points": points,
                "flight_number": flight_no or None,
                "departure_time": dep_time or None,
                "source": "Seats.aero (cached)", "program": "EuroBonus",
                # Untrusted provider links are validated against official SAS
                # HTTPS hosts before being used in a mobile notification.
                "booking_url": booking_link if isinstance(booking_link, str) else None,
                "standard_points": standard_points,
                "standard_label": standard.get("label"),
                "standard_basis": standard.get("basis"),
                "standard_return_points": standard.get("return_points"),
                "standard_source_url": standard.get("source_url"),
                "is_below_standard": below_standard,
                "points_below_standard": standard_points - points if below_standard else None,
                "percent_below_standard": round(
                    (standard_points - points) * 100 / standard_points, 1
                ) if below_standard else None,
                "is_deal": points is not None and deal_threshold_points > 0 and points <= deal_threshold_points,
                "points_saved": max(0, effective_reference - points)
                                if points is not None and effective_reference else None,
                "saving_percent": round(max(0, effective_reference - points) * 100 / effective_reference, 1)
                                  if points is not None and effective_reference else None,
            }
            key = (when, origin, destination, cabin_name, flight_no, dep_time)
            if key not in seen:
                output.append(entry)
                seen.add(key)
    output.sort(key=lambda m: (m["points"] is None, m["points"] or 0, m["date"]))
    return output[:100]
