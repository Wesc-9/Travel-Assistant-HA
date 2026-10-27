"""Private add-on view for storing a fare the user personally saw at SAS.

This does NOT scan SAS, request hidden APIs, or treat a saved screenshot
price as live availability. Protected by the upstream app's Basic Auth AND
a per-process form CSRF token. Never exposes credentials or full URLs.
"""
from __future__ import annotations

from datetime import datetime
from html import escape
from secrets import compare_digest, token_urlsafe
from urllib.parse import quote
import logging

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse

from observed_points import (
    FareObservationError, parse_personal_observation, read_observations,
    save_observation,
)

LOGGER = logging.getLogger("eurobonus_ha.observed_points")
CSRF = token_urlsafe(32)


def _html(message: str = "", failure: bool = False) -> str:
    try:
        saved = read_observations()[:30]
    except FareObservationError as exc:
        saved = []
        message, failure = str(exc), True
    rows = ""
    for record in saved:
        when = record.get("observed_at", "")[:16].replace("T", " ")
        kind = (
            "Ordinær billett betalt med poeng"
            if record.get("fare_kind") == "regular_points" else "SAS Bonus"
        )
        codes = ", ".join(record.get("flight_numbers") or [])
        rows += (
            "<tr><td>" + escape(str(record.get("date", ""))) + "</td>"
            "<td>" + escape(str(record.get("origin", ""))) + " → "
            + escape(str(record.get("destination", ""))) + "</td>"
            "<td>" + escape(codes) + "</td>"
            "<td>" + escape(kind) + " / "
            + escape(str(record.get("fare_family", ""))) + "</td>"
            "<td><strong>" + escape(f"{record.get('points_per_adult', 0):,}".replace(",", " "))
            + " p</strong></td><td>" + escape(when) + "</td></tr>"
        )
    msg = ('<p class="message ' + ("error" if failure else "success") + '">'
           + escape(message) + "</p>") if message else ""
    return ("""<!doctype html><html lang="no"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EuroBonus – Observerte SAS-poengpriser</title>
<style>
*{box-sizing:border-box}body{background:#101318;color:#eef3f9;font:15px system-ui,sans-serif;margin:0}
main{max-width:1100px;margin:0 auto;padding:25px}
a{color:#7ac7ff}h1{font-size:25px}
nav{display:flex;gap:18px;flex-wrap:wrap;margin:12px 0 22px}
article{padding:22px;border-radius:16px;background:#1d2532;margin:16px 0}
form{display:grid;gap:15px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
label{display:flex;flex-direction:column;gap:7px;color:#cbd2e1}
label.link{grid-column:1/-1}
input,select{padding:12px;border:1px solid #647083;border-radius:8px;background:#101318;color:white;min-width:0}
button{padding:12px;border:0;border-radius:8px;background:#7ac7ff;font-weight:700;cursor:pointer}
small,p.note{color:#bec8d7;line-height:1.5}
table{width:100%;border-collapse:collapse}td,th{padding:9px;text-align:left;border-bottom:1px solid #465268}
.scroll{overflow-x:auto}
.message{padding:11px;border-radius:9px}.error{background:#6a3030}.success{background:#215641}
</style></head><body><main>
<h1>Mine observerte SAS-poengpriser</h1>
<nav><a href="/points">Poengsøk</a><a href="/skyteam">SkyTeam</a><a href="/search">SAS-søk</a></nav>
<p class="note">Lagre en pris du selv så i SAS sin innloggede bestilling.
Dette er <strong>ikke</strong> et automatisk SAS-søk, et oppdatert pristilbud
eller en bekreftet booking. En tur-retur-lenke kan inneholde priser for
flere billettyper: registrer <strong>kun den valgte retningen</strong>.
En oppgitt utreisepris er aldri automatisk tur-retur-prisen.</p>
""" + msg + """
<article><h2>Registrer vist pris</h2>
<form method="post" action="/observations" autocomplete="off">
<input type="hidden" name="csrf_token" value="__CSRF__">
<label class="link">SAS-lenken fra adresselinjen
<input name="link" type="url" required maxlength="3500" placeholder="https://www.flysas.com/en/book/flights/?search=..." /></label>
<label>Poeng per voksen i valgt retning
<input name="points" type="number" min="1" max="2000000" required placeholder="11210"></label>
<label>Valgt retning
<select name="leg"><option value="out">Utreise</option><option value="in">Hjemreise</option></select></label>
<label>Billettype
<select name="fare_kind">
<option value="regular_points">Ordinær billett for poeng (f.eks. Light)</option>
<option value="sas_bonus">SAS Bonus (gullprikk)</option>
</select></label>
<button type="submit">Lagre observert billettpris</button>
</form></article>
<article><h2>Lagrede observasjoner</h2><div class="scroll"><table>
<thead><tr><th>Dato</th><th>Reise</th><th>Flynumre</th><th>Type</th><th>Poeng/voksen</th><th>Sett (UTC)</th></tr></thead>
<tbody>""" + rows + """</tbody></table></div>
<p class="note">En tidligere observert poengpris kan ha endret seg.
Bekreft alltid prisen hos SAS før bestilling. Ingen automatiske prisvarsler
lages på grunnlag av manuelle observasjoner.</p></article></main></body></html>""").replace("__CSRF__", escape(CSRF, quote=True))


def register_observed_pages(app) -> None:
    @app.get("/observations", response_class=HTMLResponse)
    async def observations_page(request: Request):
        return HTMLResponse(_html())

    @app.post("/observations", response_class=HTMLResponse)
    async def save_observation_page(request: Request):
        # Malicious cross-origin forms must not be able to write to the local
        # scanner, even if the browser caches its BasicAuth authorization.
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return HTMLResponse(_html("Ugyldig forespørselsopphav.", True), status_code=403)
        form = await request.form()
        if not compare_digest(str(form.get("csrf_token", "")), CSRF):
            return HTMLResponse(_html("Ugyldig skjema. Åpne siden på nytt.", True), status_code=403)
        try:
            observation = parse_personal_observation(
                str(form.get("link", "")), points=str(form.get("points", "")),
                leg=str(form.get("leg", "out")),
                fare_kind=str(form.get("fare_kind", "regular_points")),
            )
            save_observation(observation)
        except (FareObservationError, OSError, TypeError) as exc:
            return HTMLResponse(_html(str(exc), True), status_code=400)
        LOGGER.info(
            "Stored personal observed points %s %s-%s %s",
            observation["date"], observation["origin"], observation["destination"],
            observation["fare_kind"],
        )
        return HTMLResponse(_html("Prisobservasjonen er lagret lokalt i Home Assistant."))
