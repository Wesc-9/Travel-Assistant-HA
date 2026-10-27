"""Small independently authored read-only points search view.

Extends, but does not modify or copy, the third-party SAS Award Finder app.
The upstream SAS feed contains seat observations, not live miles prices.
The prices shown here use its own configurable seeded fare table.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from html import escape
import asyncio
import logging
import os
import re
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import HTMLResponse

from app.main import app
from app.providers.sas_direct.endpoints import booking_url
from fare_catalog import fare_reference_for_trip
from skyteam_export import export_skyteam
from observed_points_ui import register_observed_pages

register_observed_pages(app)
from watch_center import install_watch_center

_LOGGER = logging.getLogger("eurobonus_ha.points")
_IATA = re.compile(r"^[A-Z]{3}$")
_CABINS = {"": "Alle klasser", "AG": "Economy", "AP": "Premium", "AB": "Business"}


def _safe_integer(value: str | None, *, default: int, minimum: int, maximum: int) -> int:
    if not value:
        return default
    parsed = int(value)
    if not minimum <= parsed <= maximum:
        raise ValueError(f"Verdien må være mellom {minimum} og {maximum}.")
    return parsed


def filter_priced_trips(trips: list, minimum: int, maximum: int) -> list:
    """Never reject seats because an unquoted reference exceeds the budget.

    Actual prices are unavailable in SAS's award-finder feed. A low-points
    campaign might exist, so all observed seats are retained for booking check.
    """
    return sorted(
        trips, key=lambda item: (
            fare_reference_for_trip(item.trip) is None,
            fare_reference_for_trip(item.trip) or 0,
            item.trip.outbound_date,
            item.trip.inbound_date or "",
        )
    )

def _h(value: object) -> str:
    return escape(str(value), quote=True)


def _input(name: str, label: str, value: object, *, kind: str = "text",
           extra: str = "") -> str:
    return (
        f'<label>{_h(label)}<input type="{_h(kind)}" name="{_h(name)}" '
        f'value="{_h(value)}" {extra}></label>'
    )


def _card_line(item, origin: str, destination: str) -> str:
    trip, price = item.trip, item.price
    dates = trip.outbound_date
    if trip.inbound_date:
        dates += " → " + trip.inbound_date
    seats = str(trip.out_seats)
    if trip.inbound_date:
        seats += "/" + str(trip.in_seats)
    url = booking_url(origin, destination, trip.outbound_date, trip.inbound_date)
    chart = fare_reference_for_trip(trip)
    shown = f"{chart:,} (standard)" if chart is not None else "Ukjent"
    return (
        '<tr>'
        f'<td><strong>{_h(_CABINS.get(trip.cabin, trip.cabin))}</strong></td>'
        f'<td>{_h(dates)}</td><td>{_h(seats)}</td>'
        f'<td><strong>{_h(shown)}</strong><div>Faktisk pris ikke bekreftet</div></td>'
        f'<td><a href="{_h(url)}" target="_blank" rel="noopener noreferrer">'
        'Kontroller hos SAS</a></td></tr>'
    )


def _render(form: dict, *, message: str = "", trips: list | None = None,
            source: str | None = None) -> str:
    controls = (
        _input("origin", "Fra", form["origin"], extra='pattern="[A-Za-z]{3}" maxlength="3" required')
        + _input("destination", "Til", form["destination"], extra='pattern="[A-Za-z]{3}" maxlength="3" required')
        + '<label>Reise<select name="trip_type">'
        + "".join(
            f'<option value="{key}" {"selected" if form["trip_type"] == key else ""}>{label}</option>'
            for key, label in (("RT", "Tur-retur"), ("OW", "Én vei"))
        ) + '</select></label>'
        + '<label>Klasse<select name="cabin">'
        + "".join(
            f'<option value="{key}" {"selected" if form["cabin"] == key else ""}>{label}</option>'
            for key, label in _CABINS.items()
        ) + '</select></label>'
        + _input("out_from", "Avreise fra dato", form["out_from"], kind="date")
        + _input("out_to", "Avreise til dato", form["out_to"], kind="date")
        + _input("min_seats", "Min. seter", form["min_seats"], kind="number",
                 extra='min="1" max="9" step="1"')
        + _input("min_points", "Ønsket min. poeng / person", form["min_points"],
                 kind="number", extra='min="0" max="1000000" step="1000"')
        + _input("max_points", "Ønsket maks. poeng / person", form["max_points"],
                 kind="number", extra='min="0" max="1000000" step="1000"')
    )
    rows = ""
    if trips is not None:
        rows = (
            f'<p>Viser {len(trips)} setealternativer sortert på publisert standardpris. '
            f'Datakilde: {_h(source or "ukjent")}. '
            'Referansen gjelder hele reisen per person, ikke per flystrekning. Faktisk tilbud kan være lavere eller høyere.</p>'
        )
        if trips:
            rows += (
                '<div style="overflow-x:auto"><table><thead><tr>'
                '<th>Klasse</th><th>Datoer</th><th>Seter ut/hjem</th>'
                '<th>SAS standardpris / person</th><th>Kontroller</th>'
                '</tr></thead><tbody>'
                + "".join(_card_line(item, form["origin"], form["destination"])
                          for item in trips[:150])
                + '</tbody></table></div>'
            )
        else:
            rows += '<p>Ingen observerte seter innenfor datoer og øvrige filtre.</p>'
    alert = f'<p class="alert">{_h(message)}</p>' if message else ""
    return f"""<!DOCTYPE html><html lang="no"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>EuroBonus – søk etter poeng</title>
    <style>
    :root {{color-scheme:dark}} * {{box-sizing:border-box}}
    body {{background:#101318;color:#edf0f5;font:16px system-ui,sans-serif;margin:0}}
    main {{max-width:1080px;margin:0 auto;padding:23px}}
    header {{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:20px}}
    a {{color:#7ac7ff}} h1 {{font-size:25px;margin:0}} h2 {{font-size:20px}}
    .panel {{background:#1d2532;padding:22px;border-radius:18px;margin:15px 0}}
    .fields {{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
    label {{display:flex;flex-direction:column;gap:8px;font-size:14px;color:#cbd2e1}}
    input,select {{border:1px solid #465268;color:white;background:#111722;border-radius:9px;padding:13px;min-width:0}}
    button {{background:#67b9ef;border:0;border-radius:9px;padding:13px 20px;color:#0b1520;font-weight:700;margin-top:18px;cursor:pointer}}
    table {{border-collapse:collapse;width:100%}} td,th {{border-bottom:1px solid #445065;padding:12px 9px;text-align:left;white-space:nowrap}}
    .note {{color:#e2cda0;font-size:14px;line-height:1.5}}
    .alert {{background:#472c2c;padding:14px;border-radius:10px}}
    </style></head><body><main>
    <header><h1>EuroBonus · Søk etter poeng</h1>
    <a href="/search">Originalt søk</a>
    <a href="/skyteam">SkyTeam-søk</a>
    <a href="/observations">Mine observerte priser</a>
    <a href="/watches">Overvåkinger</a>
    <a href="/status">Status</a></header>
    <div class="panel"><h2>Finn bonusreiser innenfor poengbudsjettet</h2>
    <form method="get" action="/points"><div class="fields">{controls}</div>
    <button type="submit" name="run" value="1">Søk bonusreiser</button></form>
    </div><p class="note"><strong>Viktig:</strong> SAS Award Finder får kun
    informasjon om ledige seter fra SAS, men ikke faktisk poengpris.
    Vi viser HACS sin <em>offisielle standardpris</em> for kjente ruter.
    Faktiske kampanjepriser og avgifter er ukjente og må bekreftes hos SAS.
    Derfor skjuler ikke min-/maksgrensen tilgjengelige seter basert
    på et estimat. Et budsjett kan først håndheves når en faktisk pris finnes.
    Et manuelt søk kan hente live-data også utenom valgt nattlig
    oppdateringsvindu mens appen er startet. Home Assistant-tidsplanen
    styrer om appen kjører.</p>
    {alert}<section class="panel">{rows}</section></main></body></html>"""


@app.get("/points", response_class=HTMLResponse)
async def points_search(request: Request) -> HTMLResponse:
    """Requires same upstream BasicAuth middleware as its regular pages."""
    q = request.query_params
    form = {
        "origin": (q.get("origin") or "TRD").strip().upper(),
        "destination": (q.get("destination") or "ALC").strip().upper(),
        "trip_type": q.get("trip_type", "RT"),
        "cabin": q.get("cabin", ""),
        "out_from": q.get("out_from", ""),
        "out_to": q.get("out_to", ""),
        "min_seats": q.get("min_seats", "1"),
        "min_points": q.get("min_points", "0"),
        "max_points": q.get("max_points", "0"),
    }
    message = ""
    filtered = None
    source = None
    if q.get("run") == "1":
        try:
            if not _IATA.fullmatch(form["origin"]) or not _IATA.fullmatch(form["destination"]):
                raise ValueError("Fra og til må være gyldige IATA-koder på tre bokstaver.")
            if form["origin"] == form["destination"]:
                raise ValueError("Fra og til kan ikke være samme flyplass.")
            if form["trip_type"] not in ("OW", "RT") or form["cabin"] not in _CABINS:
                raise ValueError("Ukjent reisetype eller reiseklasse.")
            for label in ("out_from", "out_to"):
                if form[label]:
                    date.fromisoformat(form[label])
            min_seats = _safe_integer(form["min_seats"], default=1, minimum=1, maximum=9)
            low = _safe_integer(form["min_points"], default=0, minimum=0, maximum=1_000_000)
            high = _safe_integer(form["max_points"], default=0, minimum=0, maximum=1_000_000)
            if high and low > high:
                raise ValueError("Minste poengpris kan ikke overstige maksimum.")
            svc = request.app.state.services.search
            result = await svc.search(
                form["origin"], form["destination"],
                trip_type=form["trip_type"], cabin=form["cabin"] or None,
                out_from=form["out_from"] or None,
                out_to=form["out_to"] or None,
                min_seats=min_seats, collapse=False,
            )
            filtered = filter_priced_trips(result.trips, low, high)
            source = result.source
        except (ValueError, OSError, RuntimeError) as exc:
            message = str(exc)[:300]
        except Exception:
            _LOGGER.exception("points comparison search failed")
            message = "Klarte ikke hente søkeresultatene; se SAS Award Finder-loggen."
    return HTMLResponse(_render(form, message=message, trips=filtered, source=source))


async def _scan_configured_routes(services) -> None:
    """One bounded initial refresh per allowed route pair, not a polling loop."""
    # Upstream server is ready after lifespan initialization. Avoid pounding
    # SAS during app startup or first-run database migration.
    await asyncio.sleep(15)
    # HACS writes exact pairs; never create accidental Cartesian-product routes.
    pairs = []
    for raw in os.environ.get("AF_HA_ROUTE_PAIRS", "").split(","):
        if ":" not in raw:
            continue
        origin, destination = raw.split(":", 1)
        if _IATA.fullmatch(origin) and _IATA.fullmatch(destination) and origin != destination:
            pairs.append((origin, destination))
    for origin, destination in pairs[:8]:
        try:
            result = await services.search.search(
                origin, destination, trip_type="RT", collapse=True
            )
            _LOGGER.info(
                "Initial SAS snapshot %s-%s: %s journeys (%s)",
                origin, destination, len(result.trips), result.source,
            )
        except Exception:
            _LOGGER.exception("Startup snapshot failed for %s-%s", origin, destination)


_original_lifespan = app.router.lifespan_context


@asynccontextmanager
async def _ha_lifespan(instance):
    async with _original_lifespan(instance):
        task = None
        partner_task = None
        # A single bounded startup scan must also work when the daily
        # schedule is disabled and the HACS manual Start button is used.
        if os.environ.get("AF_HA_SCAN_ON_START", "false") == "true":
            task = asyncio.create_task(
                _scan_configured_routes(instance.state.services),
                name="eurobonus_ha_startup_scan",
            )
        # SkyTeam results are exported once on add-on start, within HA's
        # configured time window. Never equate cached partner space to a
        # confirmed EuroBonus booking.
        if os.environ.get("AF_HA_SCAN_ON_START", "false") == "true":
            partner_task = asyncio.create_task(
                export_skyteam(instance.state.services),
                name="eurobonus_ha_skyteam_snapshot",
            )
        try:
            yield
        finally:
            if partner_task is not None:
                partner_task.cancel()
                try:
                    await partner_task
                except asyncio.CancelledError:
                    pass
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass


app.router.lifespan_context = _ha_lifespan


# Replace only original GET /watches; upstream POST routes and persistence survive.
install_watch_center(app)
