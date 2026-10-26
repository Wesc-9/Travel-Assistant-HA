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
        max_stops: int = 2,
    ) -> list[Any]:
        initialized = await self._call("initialize", {
            "protocolVersion": self.protocol_version,
            "capabilities": {},
            "clientInfo": {"name": "Eurobonus Home Assistant", "version": "0.4.10"},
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
            visible_names = [str(t.get("name", "")) for t in tools if isinstance(t, dict)]
            raise MCPError(
                "Seats.aero exposes no recognized public cached-flight search tool. "
                f"Discovered: {', '.join(visible_names[:12]) or 'none'}. "
                "This source may not support an anonymous automated Home Assistant client."
            )
        failures = []
        # One request per airport pair: this works even when the provider
        # does not accept a comma-separated list or array of multiple airports.
        # A cached result for one destination must never suppress searches for
        # the other selected destinations.
        airport_pairs = list(dict.fromkeys(
            (origin, destination)
            for origin in origins for destination in destinations
        ))
        for tool in candidates:
            try:
                variants = []
                for origin, destination in airport_pairs:
                    variants.extend(_build_arguments(
                        tool.get("inputSchema", {}), [origin], [destination],
                        start, end, cabin, passengers,
                        max_stops=max_stops,
                    ))
                    if len(variants) > MAX_SEARCH_CALLS:
                        raise MCPError(
                            f"Search requires more than {MAX_SEARCH_CALLS} individual "
                            "provider requests. Choose fewer airports or a shorter "
                            "date range."
                        )
            except MCPError as err:
                failures.append(f"{tool.get('name')}: {err}")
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
            "The public Seats.aero MCP tools cannot run this cached search. "
            + "; ".join(failures[:3])
            + ". Try the local awardflights CSV source if the public MCP server has no supported tool."
        )


def _score(tool: dict) -> int:
    """Favor anonymous, cached route+date lookup; never invoke paid live search."""
    name = str(tool.get("name", "")).lower()
    description = str(tool.get("description", "")).lower()
    if any(x in name for x in (
        "live", "alert", "transfer", "booking", "hotel", "deal", "upgrade",
        "refresh", "manage", "create", "delete",
    )):
        return 0
    recognized = (
        "search" in name or "availability" in name or
        name in ("get_flights", "find_flights", "get_awards", "find_awards")
    )
    if not recognized:
        return 0
    score = 10
    if "search" in name:
        score += 25
    if "cached" in name or "public" in name or "cached" in description:
        score += 20
    if "award" in name or "award" in description:
        score += 10
    if "flight" in name:
        score += 10
    return score


MAX_SEARCH_CALLS = 100


def _build_arguments(
    schema: dict, origins: list[str], destinations: list[str],
    start: date, end: date, cabin: str, passengers: int,
    max_stops: int = 2,
) -> list[dict]:
    """Build bounded calls using fields exposed by a discovered MCP tool.

    No arbitrary endpoint guesses: only the tool's advertised schema is used.
    A known comma-separated airport field supports multiple selected airports;
    otherwise independently query each pair. Never discard selected airports.
    """
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise MCPError("Invalid search tool properties.")
    args: dict = {}
    route_keys: list[tuple[str, list[str], bool]] = []
    has_start = has_end = False
    single_date_key: str | None = None

    for key, raw_spec in properties.items():
        spec = raw_spec if isinstance(raw_spec, dict) else {}
        normalized = re.sub(r"[^a-z]", "", key.lower())
        field_type = spec.get("type", "string")
        # JSON Schema nullable types are often ["array", "null"].
        is_array = field_type == "array" or (
            isinstance(field_type, list) and "array" in field_type
        )
        plural = normalized in (
            "origins", "originairports", "departureairports", "fromairports",
            "destinations", "destinationairports", "arrivalairports", "toairports",
        )
        is_origin = normalized in (
            "origin", "originairport", "origins", "originairports",
            "departureairport", "departureairports", "from", "fromairport",
            "fromairports",
        )
        is_destination = normalized in (
            "destination", "destinationairport", "destinations",
            "destinationairports", "arrivalairport", "arrivalairports",
            "to", "toairport", "toairports",
        )
        if is_origin or is_destination:
            choices = origins if is_origin else destinations
            # Some public cached endpoints document originAirport as a
            # comma-separated string despite its singular spelling.
            description = str(spec.get("description", "")).lower()
            supports_list = (
                plural or is_array or
                any(x in description for x in (
                    "comma", "multiple airports", "airport codes", "list of",
                ))
            )
            if supports_list:
                args[key] = choices if is_array else ",".join(choices)
            else:
                args[key] = choices[0]
                route_keys.append((key, choices, False))
        elif normalized in (
            "startdate", "datefrom", "fromdate", "departuredatefrom",
            "departurestartdate", "earliestdate", "travelstartdate",
        ):
            args[key] = start.isoformat()
            has_start = True
        elif normalized in (
            "enddate", "dateto", "todate", "departuredateto",
            "departureenddate", "latestdate", "travelenddate",
        ):
            args[key] = end.isoformat()
            has_end = True
        elif normalized in ("date", "departuredate", "traveldate"):
            single_date_key = key
            args[key] = start.isoformat()
        elif normalized in ("cabin", "cabins", "cabinclass", "class", "travelclass"):
            enum = spec.get("enum")
            if cabin == "any":
                if enum:
                    option = next((x for x in enum if str(x).lower() in ("all", "any")), None)
                    if option is not None:
                        args[key] = option
                continue
            options = {
                "economy": ("economy", "y"),
                "premium_economy": ("premiumeconomy", "premium", "w"),
                "business": ("business", "j"),
                "first": ("first", "f"),
            }[cabin]
            if enum:
                chosen = next(
                    (x for x in enum if re.sub(r"[^a-z]", "", str(x).lower()) in options),
                    None,
                )
                if chosen is None:
                    continue
            else:
                chosen = cabin
            args[key] = [chosen] if is_array else chosen
        elif normalized in (
            "passengers", "adults", "seatcount", "seats",
            "numberofpassengers", "minseats", "minimumseats",
        ):
            args[key] = passengers
        elif normalized in ("program", "programs", "source", "sources", "loyaltyprogram", "mileageprogram"):
            # Official Seats.aero source ID is 'eurobonus', not 'sas'.
            # See https://developers.seats.aero/reference/concepts-copy
            # Do not silently search unrelated mileage programs.
            enum = spec.get("enum") or (
                spec.get("items", {}).get("enum", [])
                if isinstance(spec.get("items"), dict) else []
            )
            if enum:
                value = next(
                    (x for x in enum if str(x).lower() == "eurobonus"), None
                )
                if value is None:
                    raise MCPError("Seats.aero search tool does not list EuroBonus as an available source.")
            else:
                value = "eurobonus"
            args[key] = [value] if is_array else value
        elif normalized in ("limit", "maxresults", "pagesize", "take"):
            # Official public get_flights accepts at most 50, not 100.
            maximum = spec.get("maximum")
            args[key] = min(50, int(maximum)) if isinstance(maximum, (int, float)) else 50
        elif normalized in ("maxstops", "maximumstops", "maxconnections"):
            # Respect the user's configured maximum connections.
            args[key] = max_stops
        elif normalized in ("onlydirect", "onlydirectflights"):
            args[key] = max_stops == 0

    has_origin = any(
        re.sub(r"[^a-z]", "", k.lower()) in (
            "origin", "originairport", "origins", "originairports",
            "departureairport", "departureairports", "from", "fromairport", "fromairports"
        ) for k in args
    )
    has_dest = any(
        re.sub(r"[^a-z]", "", k.lower()) in (
            "destination", "destinationairport", "destinations",
            "destinationairports", "arrivalairport", "arrivalairports",
            "to", "toairport", "toairports"
        ) for k in args
    )
    if not (has_origin and has_dest and (has_start or has_end or single_date_key)):
        raise MCPError("Tool does not expose compatible airport and date filters.")
    if not (has_start and has_end) and single_date_key is None:
        raise MCPError("Tool lacks a complete date range or single departure date.")
    missing = set(schema.get("required", [])) - set(args)
    if missing:
        raise MCPError("Unsupported required search fields: " + ", ".join(sorted(missing)))

    from itertools import product
    dimensions = [[(key, value) for value in choices] for key, choices, _ in route_keys]
    day_variants = (
        [(start + timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
        if not (has_start and has_end)
        else [None]
    )
    calls = len(day_variants)
    for dimension in dimensions:
        calls *= len(dimension)
    if calls > MAX_SEARCH_CALLS:
        raise MCPError(
            f"Search needs {calls} separate public-provider calls; limit is "
            f"{MAX_SEARCH_CALLS} per scan. Select fewer destinations or a shorter window."
        )

    result = []
    for combination in product(*dimensions) if dimensions else [()]:
        configured = dict(args)
        for k, airport in combination:
            configured[k] = airport
        for day in day_variants:
            variant = dict(configured)
            if day is not None:
                variant[single_date_key] = day
            result.append(variant)
    return result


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
            and _get(obj, "date", "departureDate", "flightDate", "departs_at", "departsAt")):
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
    max_stops: int = 2,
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
        raw_date = _get(row, "date", "departureDate", "flightDate", "departs_at", "departsAt")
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
        # Public get_flights calls Premium Economy "premium".
        if row_cabin == "premium":
            row_cabin = "premium_economy"
        selected = CABIN_FIELDS if cabin == "any" else {cabin: CABIN_FIELDS[cabin]}
        for cabin_name, (prefix, label) in selected.items():
            if row_cabin and re.sub(r"[^a-z]", "", row_cabin) != re.sub(r"[^a-z]", "", cabin_name):
                continue
            available = _as_bool(_get(row, f"{prefix}Available", f"{label}Available"))
            seats = _number(_get(
                row, f"{prefix}Seats", f"{label}Seats", "availableSeats",
                "seats", "remaining_seats", "remainingSeats"
            ))
            points = _number(_get(
                row, f"{prefix}MileageCost", f"{label}MileageCost",
                f"{prefix}Points", f"{label}Points", "points", "miles",
                "mileageCost", "miles_price", "milesPrice"
            ))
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
            stops = _number(_get(row, "stops", "connections"))
            if stops is not None and (stops < 0 or stops > max_stops):
                continue
            # Do not assert direct/one-stop status when a provider omits it.
            if stops is None and max_stops < 2:
                continue
            flight_no = str(_get(row, "flightNumber", "flight", "flightNo", "flights") or "")
            dep_time = str(_get(row, "departureTime", "departureDateTime", "departs_at") or "")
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
                "arrival_time": _get(row, "arrives_at", "arrivalTime"),
                "stops": stops,
                "operating_carriers": _get(row, "operating_carriers", "operatingCarriers"),
                "provider_flight_ref": _get(row, "flight_ref", "flightRef"),
                "provider_minutes_old": _number(_get(row, "minutes_old", "minutesOld")),
                # Upstream taxes may be quoted in a foreign currency or marked
                # unknown; never silently treat this string as Norwegian kroner.
                "provider_taxes_raw": _get(row, "taxes"),
                "provider_warnings": _get(row, "warnings"),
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
