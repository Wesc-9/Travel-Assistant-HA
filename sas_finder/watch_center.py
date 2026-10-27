"""Norwegian watch management window for the independent SAS Award Finder app.

Replaces ONLY the original GET /watches presentation. The upstream database,
watch sweeper, and POST /watches/{id}/run|toggle|delete actions remain intact.
"""
from __future__ import annotations

from datetime import date
from html import escape
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute

from watch_logic import (
    CABINS, WatchFormError, create_watches, default_form,
    fare_previews, validate_watch_form,
)

WATCH_URL = "/watches"


def h(value: object) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def _input(label: str, key: str, form: dict, *, input_type: str = "text",
           extra: str = "") -> str:
    return (
        '<label class="field"><span>' + h(label) + '</span>'
        '<input name="' + h(key) + '" id="watch-' + h(key) + '" '
        'type="' + h(input_type) + '" value="' + h(form.get(key,"")) + '" '
        + extra + '></label>'
    )


def _select(label: str, key: str, form: dict, options: list[tuple[str, str]]) -> str:
    return (
        '<label class="field"><span>' + h(label) + '</span>'
        '<select name="' + h(key) + '" id="watch-' + h(key) + '">'
        + "".join(
            '<option value="' + h(value) + '"' +
            (' selected' if str(form.get(key,"")) == value else "") +
            '>' + h(display) + '</option>'
            for value, display in options
        ) + '</select></label>'
    )


def _point_amount(amount: int | None) -> str:
    return f"{amount:,}".replace(",", " ") + " p" if amount is not None else "Ukjent"


def _watch_tile(w, catalog: dict[str,int]) -> str:
    rows=fare_previews(w.origin,w.destination,w.trip_type,w.cabin or "",catalog)
    reference = ", ".join(
        h(row["cabin_label"]) + " " + _point_amount(row["total_points"])
        for row in rows if row["total_points"] is not None
    ) or "Ukjent standardpris"
    state=(
        "Søkefeil" if w.last_status == "failed" else
        "Ledige seter observert" if w.had_bookable else
        "Ingen treff ennå" if w.last_run_at else
        "Ikke sjekket"
    )
    route = h(w.origin) + (" ⇄ " if w.trip_type == "RT" else " → ") + h(w.destination)
    date_label = h(w.date_from) + " – " + h(w.date_to)
    if w.trip_type == "RT":
        date_label += " · Retur " + h(w.return_from) + " – " + h(w.return_to)
    cabin = h(CABINS.get(w.cabin, "Alle klasser"))
    return (
        '<article class="watch-item' + (' inactive' if not w.enabled else '') + '">'
        '<div class="watch-meta"><div class="route">' + route + '</div>'
        '<div class="tiny">' + (h(w.label)+" · " if w.label else "") +
        cabin + ' · ' + date_label + '</div>'
        '<div class="small"><strong>SAS standard per person: </strong>' +
        reference + ' <span class="muted">— ikke en bekreftet pris</span></div>'
        '</div><div class="watch-actions"><div class="state">' +
        h(state) + (' · På pause' if not w.enabled else '') + '</div>'
        '<div class="tiny">Sist: ' + h(w.last_run_at[:16].replace("T"," ") if w.last_run_at else "aldri") +
        '</div><div class="buttons">'
        '<form method="post" action="/watches/' + str(w.id) + '/run">'
        '<button class="secondary" type="submit"' + (' disabled' if not w.enabled else '') +
        '>Sjekk nå</button></form>'
        '<form method="post" action="/watches/' + str(w.id) + '/toggle">'
        '<button class="secondary" type="submit">' + ('Aktiver' if not w.enabled else 'Pause') +
        '</button></form>'
        '<form method="post" action="/watches/' + str(w.id) + '/delete" '
        'onsubmit="return confirm(\'Vil du slette denne overvåkingen?\')">'
        '<button class="delete" type="submit">Slett</button></form>'
        '</div></div></article>'
    )


def _render_page(form: dict, watches: list, catalog: dict, *,
                 flash: str = "", error: str = "", notify_enabled: bool = True) -> str:
    today=date.today().isoformat()
    cards = "".join(_watch_tile(w,catalog) for w in watches)
    if not cards:
        cards='<p class="empty">Ingen overvåkinger ennå. Lag din første rute over.</p>'
    flash_block = ('<div class="flash success" role="status">' + h(flash) + '</div>') if flash else ""
    error_block = ('<div class="flash danger" role="alert">' + h(error) + '</div>') if error else ""
    notify = (
        '<p class="warning">Mobilpush er ikke konfigurert i selve SAS Finder-appen '
        '(AF_NOTIFY_URLS). Overvåkingene lagres, men varsler fra denne appen '
        'vises foreløpig på <a href="/alerts">Varsler</a>-siden. '
        'Dette er separat fra mobiltestknappen i Home Assistant.</p>'
        if not notify_enabled else ''
    )
    checkbox_sas = " checked" if str(form.get("sas_only",""))=="1" else ""
    checkbox_voucher = " checked" if str(form.get("voucher_mode",""))=="1" else ""
    choices = _select("Reise", "trip_type", form, [("RT","Tur-retur"),("OW","Én vei")])
    choices += _select("Reiseklasse", "cabin", form, [
        ("","Alle reiseklasser"),("AG","Economy"),("AP","Premium"),("AB","Business")
    ])
    form_fields = (
        _input("Fra", "origin",form,extra='required maxlength="3" pattern="[A-Za-z]{3}"')
        + _input("Til – flere flyplasser skilles med komma","destinations",form,
                 extra='required maxlength="32" placeholder="ALC, AGP, BCN"')
        + choices
        + _input("Avreise fra","date_from",form,input_type="date",extra='required min="'+today+'"')
        + _input("Avreise til","date_to",form,input_type="date",extra='required min="'+today+'"')
        + '<div class="return-field">' + _input(
            "Hjemreise fra","return_from",form,input_type="date",extra='min="'+today+'"'
        ) + '</div><div class="return-field">' + _input(
            "Hjemreise til","return_to",form,input_type="date",extra='min="'+today+'"'
        ) + '</div>'
        + '<div class="return-field">' + _input(
            "Minimum opphold (dager)","min_stay_days",form,input_type="number",
            extra='min="0" max="365"'
        ) + '</div><div class="return-field">' + _input(
            "Maksimum opphold (dager)","max_stay_days",form,input_type="number",
            extra='min="0" max="365"'
        ) + '</div>'
        + _input("Seter per reiseklasse","min_seats",form,input_type="number",
                 extra='min="1" max="9" required')
        + _input("Navn på overvåkingen (valgfritt)","label",form,extra='maxlength="60"')
    )
    return """<!doctype html><html lang="no"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EuroBonus · Mine overvåkinger</title>
<style>
:root{color-scheme:light;--bg:#f5f7fa;--panel:#fff;--ink:#172333;--dim:#65758a;--line:#e4eaf1;--blue:#096ec7;--soft:#eaf4ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);font:15px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink)}
main{max-width:1140px;padding:24px 22px 60px;margin:auto}
nav{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:26px}
nav strong{font-size:19px;letter-spacing:-.025em}nav .links{display:flex;gap:18px;flex-wrap:wrap}a{color:var(--blue)}
nav a{text-decoration:none;font-weight:600}
h1{font-size:29px;letter-spacing:-.04em;margin:0 0 6px}h2{font-size:19px;margin:0 0 13px;letter-spacing:-.025em}
p.lead{color:var(--dim);margin:0 0 22px}
.panel{border:1px solid var(--line);background:var(--panel);border-radius:17px;padding:25px;margin:17px 0;box-shadow:0 7px 20px rgba(16,35,60,.03)}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.field{display:flex;flex-direction:column;gap:6px;color:#526277;font-size:13px;font-weight:600}
.field input,.field select{width:100%;min-height:45px;border:1px solid #d6dfeb;border-radius:10px;padding:10px 12px;background:#fbfcff;color:#142339;font:inherit}
.field input:focus,.field select:focus{outline:2px solid #afd6ff;border-color:#3685d2}
.controls{display:flex;gap:22px;flex-wrap:wrap;margin:18px 0}
.controls label{display:flex;align-items:center;gap:8px;font-size:14px}
.actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:20px}
button{border:0;background:var(--blue);color:white;border-radius:10px;padding:12px 18px;font-weight:700;cursor:pointer}
button.secondary{background:#e8f0fb;color:#145187;padding:8px 11px}
button.delete{background:#fff2f2;color:#ae4242;padding:8px 11px}
button:disabled{opacity:.5;cursor:not-allowed}.tiny{font-size:12px;color:var(--dim)}
.muted,.small{color:var(--dim);font-size:13px}
.preview{background:var(--soft);border-radius:13px;padding:17px;margin-top:19px}
.preview h3{font-size:15px;margin:0 0 7px}
.preview-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin-top:11px}
.price-card{border:1px solid #cbdff7;border-radius:11px;padding:11px;background:#fff}
.price-card .number{font-weight:750;font-size:21px;color:#075ba4;margin:4px 0}
.note{font-size:12px;color:#566e8d;line-height:1.5}
.warning{border-radius:11px;background:#fff8e8;padding:13px;color:#795b14;font-size:13px}
.flash{padding:12px 15px;border-radius:10px;margin:10px 0}.flash.success{background:#e5f7ee;color:#136d3e}
.flash.danger{background:#ffe9e9;color:#a52828}
.watch-item{display:flex;align-items:center;justify-content:space-between;gap:15px;padding:18px 0;border-top:1px solid var(--line)}
.watch-item:first-child{border-top:0}.watch-item.inactive{opacity:.65}
.watch-meta{min-width:0}.route{font-size:18px;font-weight:750;margin-bottom:4px}
.watch-actions{text-align:right}.state{font-weight:700;font-size:13px}
.buttons{display:flex;gap:6px;justify-content:flex-end;margin-top:9px}
.buttons form{margin:0}.empty{color:var(--dim)}
@media(max-width:860px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.watch-item{align-items:flex-start;flex-direction:column}.watch-actions{text-align:left}.buttons{justify-content:flex-start}}
@media(max-width:500px){main{padding:15px 13px 35px}.panel{padding:17px}.grid{grid-template-columns:1fr}.watch-item{gap:9px}h1{font-size:25px}}
</style></head><body><main>
<nav><strong>✈ EuroBonus · SAS Finder</strong><div class="links">
<a href="/points">Poengsøk</a><a href="/search">Flyreiser</a>
<a href="/watches" aria-current="page">Overvåkinger</a><a href="/alerts">Varsler</a></div></nav>
<h1>Mine overvåkinger</h1>
<p class="lead">Legg til ruter du vil følge med på. Se forventet SAS-standardpris før du lagrer.</p>
""" + flash_block + error_block + """
<section class="panel"><h2>Ny overvåking</h2>
<form id="watch-form" action="/watch-center/create" method="post" autocomplete="on">
<div class="grid">""" + form_fields + """</div>
<div class="controls">
<label><input type="checkbox" name="sas_only" value="1" """ + checkbox_sas + """> Bare SAS-opererte flygninger</label>
<label><input type="checkbox" name="voucher_mode" value="1" """ + checkbox_voucher + """> 2-for-1 / minst 2 seter</label>
</div><section class="preview" aria-live="polite">
<h3>Forventet poengpris</h3><div id="price-content"><span class="muted">Henter SAS-standardpris …</span></div>
<p class="note">Dette er publisert referansepris per person for hele reisen, ikke en bekreftet bonuspris.
SAS Finder observerer seter, men henter ikke faktisk poengpris fra SAS.
Overvåkingen får derfor ikke et automatisk maksprisfilter basert på disse estimatene.</p>
</section>
<div class="actions"><button type="submit">Legg til overvåking</button>
<span class="muted">Flere destinasjoner blir lagret som separate overvåkinger.</span></div>
</form></section>
<section class="panel"><h2>Aktive og lagrede overvåkinger (""" + str(len(watches)) + """)</h2>
""" + cards + """
</section>""" + notify + """
<p class="note">Overvåkingen kjøres når SAS Finder-appen og dens skanner/tidsplan er aktive.
«Sjekk nå» bruker den originale søkerutinen. Bekreft alltid seter og poengpris hos SAS.</p>
</main>
<script>
(function(){
 var form=document.getElementById('watch-form');
 var target=document.getElementById('price-content');
 var fields=['origin','destinations','cabin','trip_type'];
 function refresh(){
  var q=new URLSearchParams();
  fields.forEach(function(name){q.set(name,form.elements[name].value)});
  fetch('/watch-center/fares?'+q.toString(),{credentials:'same-origin'})
   .then(function(r){if(!r.ok)throw Error('bad');return r.json()})
   .then(function(data){
    target.replaceChildren();
    if(!data.rows.length){target.textContent='Skriv en gyldig flyplass fra og til.';return}
    var grid=document.createElement('div');grid.className='preview-grid';
    data.rows.forEach(function(row){
      var card=document.createElement('div');card.className='price-card';
      var label=document.createElement('div');label.textContent=row.origin+' → '+row.destination+' · '+row.cabin_label;
      var price=document.createElement('div');price.className='number';
      price.textContent=row.total_points===null?'Ukjent':row.total_points.toLocaleString('nb-NO')+' poeng';
      var detail=document.createElement('div');detail.className='tiny';
      detail.textContent=row.trip_type==='RT'
       ?('Utreise: '+format(row.outbound_points)+' · Hjem: '+format(row.return_points))
       :'Én vei per person';
      card.append(label,price,detail);grid.appendChild(card);
    });
    target.appendChild(grid);
   }).catch(function(){target.textContent='Kunne ikke hente referansepris fra oppsettet.'});
 }
 function format(p){return p===null?'ukjent':p.toLocaleString('nb-NO')+' p'}
 function toggle(){
   var rt=form.elements['trip_type'].value==='RT';
   document.querySelectorAll('.return-field').forEach(function(x){x.hidden=!rt});
   ['return_from','return_to'].forEach(function(name){form.elements[name].required=rt});
 }
 fields.forEach(function(name){form.elements[name].addEventListener('change',refresh)});
 ['origin','destinations'].forEach(function(name){form.elements[name].addEventListener('input',refresh)});
 form.elements['trip_type'].addEventListener('change',toggle);
 toggle();refresh();
})();
</script></body></html>"""


async def page(request: Request) -> HTMLResponse:
    from fare_catalog import load_route_references
    service=request.app.state.services
    q=request.query_params
    form=default_form()
    for field in form:
        if field in q:
            form[field]=q[field]
    # Existing "Watch this route" buttons prefill using upstream names.
    for old,new in (
        ("destination","destinations"),("out_from","date_from"),
        ("out_to","date_to"),("ret_from","return_from"),
        ("ret_to","return_to"),
    ):
        if old in q and new not in q:
            form[new]=q[old]
    watches=service.watches.list_all()
    return HTMLResponse(_render_page(
        form,watches,load_route_references(),
        flash=q.get("ok","")[:300],error=q.get("err","")[:300],
        notify_enabled=service.notifier.enabled,
    ))


async def fares(request: Request) -> JSONResponse:
    q=request.query_params
    rows=fare_previews(
        q.get("origin",""),q.get("destinations",""),
        q.get("trip_type","RT"),q.get("cabin",""),
    )
    return JSONResponse({"rows": rows}, headers={"Cache-Control":"no-store"})


async def create(request: Request):
    if request.headers.get("origin"):
        from urllib.parse import urlsplit
        origin=urlsplit(request.headers["origin"])
        if origin.netloc.lower()!=request.url.netloc.lower() or origin.scheme!=request.url.scheme:
            return HTMLResponse("Origin ikke tillatt",status_code=403)
    fields=await request.form()
    form=default_form()
    for key in form:
        if key in fields:
            form[key]=str(fields[key])[:100]
        elif key in ("sas_only","voucher_mode"):
            form[key]=""
    service=request.app.state.services
    from fare_catalog import load_route_references
    try:
        validated=validate_watch_form(form)
        ids=create_watches(service.watches,validated)
    except (WatchFormError,ValueError) as exc:
        return HTMLResponse(
            _render_page(form,service.watches.list_all(),load_route_references(),
                         error=str(exc)[:250],notify_enabled=service.notifier.enabled),
            status_code=422,
        )
    if ids:
        msg=str(len(ids))+" overvåking(er) opprettet. Første kontroll skjer ved neste skann, eller via «Sjekk nå»."
    else:
        msg="Disse rutene overvåkes allerede. Ingen duplikater ble opprettet."
    return RedirectResponse("/watches?ok="+quote(msg),status_code=303)


def install_watch_center(app) -> None:
    """Replace only upstream watch GET presentation, leave every mutation intact."""
    previous=[
        route for route in app.router.routes
        if isinstance(route,APIRoute) and route.path==WATCH_URL
        and route.methods == {"GET"}
    ]
    if len(previous)!=1:
        raise RuntimeError("Expected exactly one upstream GET /watches route")
    app.router.routes.remove(previous[0])
    app.add_api_route(WATCH_URL,page,methods=["GET"],response_class=HTMLResponse)
    app.add_api_route("/watch-center/fares",fares,methods=["GET"])
    app.add_api_route("/watch-center/create",create,methods=["POST"])
