# Install on Home Assistant OS (mini-PC / amd64)

This app is experimental. There is no guarantee that the independently
maintained upstream Chrome scanner can access the SAS award service on
your particular network or with your particular hardware. You should review
SAS terms and the upstream project's security considerations.

## 1. Install the app

1. In Home Assistant open **Innstillinger → Apper → Appbutikk → ⋮ → Repositories**. **Manually** add `https://github.com/Wesc-9/Eurobonus_HA`. The `my.home-assistant.io` one-click repository link has a reported 2026 regression and may hang or silently fail to add the URL. This is **not HACS**.
2. In the app store menu **⋮ → Repositories**, add this custom repository:
   `https://github.com/Wesc-9/Eurobonus_HA`.
   This Git repository contains both the HACS integration and an app
   repository file; install the scanner from **Apps**, not from HACS.
3. Select **Check for updates**, refresh the store, and look under **EuroBonus HA – separate Home Assistant OS apps**, then choose **EuroBonus – SAS Award Finder (test)**. If absent, open **Innstillinger → System → Logger → Supervisor**, and ensure HA OS mini-PC uses amd64 architecture.
4. **Important:** in **Configuration**, set a unique **auth_password** (12+ characters) before starting. The app cannot start without one.
   It is the scanner dashboard password, **not your SAS password**.
5. Set **home_airports** to `TRD` or e.g. `TRD,OSL`.
6. Keep **scheduler_enabled: false** during the initial check.
7. Install and start the app. The Home Assistant OS mini-PC must be
   `amd64`; aarch64/Raspberry Pi is not currently supported.

## 2. Access and test

Select **Open Web UI** to open the scanner UI. If necessary, open
`http://<mini-PC-LAN-IP>:8617` on your trusted local network. Use
`auth_username` and `auth_password` from the app configuration.

Inside the scanner, search TRD → ALC in Economy over a short future
window, then test TRD → OSL or a direct SAS route. The upstream scanner
uses Google Chrome to fetch an independently maintained SAS feed, and
Cloudflare or changes to SAS may stop it working. A published result
does **not** prove bookability or that segments form one protected ticket.

The app stores its SQLite database, browser profile and snapshots in
`/share/eurobonus/sas_finder/`. Its standard database filename is
`award_finder.db`. For SQLite WAL files, keep the live directory intact.

## 3. Connect EuroBonus HA

Update the HACS integration to version **0.5.6 or later**, then choose:

**Innstillinger → Enheter og tjenester → EuroBonus HA → Konfigurer → Datakilde**

Select **Seats.aero + SAS Award Finder** to test both, or
**SAS Award Finder – lokal database** to test just the new scanner.
Press the **Sjekk søk nå** button. The integration reads the database
from `/share/eurobonus/sas_finder/award_finder.db` automatically.

The scanner must have successfully inspected the route. A database that
is merely created does **not** mean it has found award seats. The HA
integration refuses observations older than 48 hours and never
manufactures price quotes, connections, or booking confirmation.

Once you have verified manual searches, you may opt into
**scheduler_enabled: true** for background refreshes. Be mindful of
upstream SAS request limits. Home Assistant does not auto-press the
scanner's search buttons.

## Security

* Port **8617** is opened on the **local HA OS host** for the app's
  dashboard; keep the host/firewall off the public Internet. The wrapper
  refuses to start without a 12+ character authentication password.
* Do not reuse your Home Assistant or SAS password in the scanner.
* The app maps only `/share`, not Home Assistant's `/config`.
* Other local apps with access to `/share` may still read those files.
* We do not ask for SAS logins, cookies or API keys in Home Assistant.
* Do not expose the scanner web UI to the Internet or publish its
  browser-profile files.
* `/share` data is **not automatically included** in the app's own backup;
  back up the shared folder separately.
* The third-party source repository has no explicit license on its public
  GitHub page as of 26 October 2026; this launcher does not copy its code,
  but consult its author before further redistribution or modification.

## Troubleshooting

* **Can't install / unsupported platform:** check HA OS CPU architecture;
  only `amd64` is declared because the upstream image builds for x86-64.
* **Container build fails:** check that
  `ghcr.io/kcb064/sas-award-finder:latest` can be fetched. The image
  is third-party maintained and can change without notice.
* **App starts but shows 401:** authenticate with the **app** password.
* **No flights in Home Assistant:** use the scanner's UI to fetch TRD
  routes first. Verify that `award_finder.db` exists in the shared folder.
* **Home Assistant Søkestatus says source error:** inspect the add-on logs
  and `source_errors` attributes in the sensor.
* **Cloudflare or browser errors:** the upstream scanner is responsible
  for SAS connectivity; our app does not work around anti-bot measures.

### If the app shows «Feil» and port 8617 refuses connections

A screenshot with **Nåværende versjon 0.1.0** shows the *old* app installed.
The repaired app is **0.1.3**. Under **Appbutikk → ⋮ → Check for updates**
refresh the app repository and then **Update** the app itself. A HACS
update does **not** update the scanner app.

The app requires a unique `auth_password` of **at least 12 characters**.
Its latest manifest makes this field explicitly required by Home Assistant
rather than allowing an empty default. Set it under **Konfigurasjon → Lagre**
and then **Start**. Until the app says `Kjører`, the browser will show
`ERR_CONNECTION_FAILED` on port 8617; this is not a wrong password error.

If the state remains **Feil**, open the app's **Logg** tab, tap **Start**
once and refresh logs, then share the *error lines only*. Remove any
credentials or session tokens before sharing. Examples include
`OPPSTART STOPPET`, `PermissionError`, `bind: address already in use`,
`sqlite3.OperationalError` or `Error starting Chrome`.
The GitHub test uses a different machine, so a real HA OS log is needed to
tell which failure is happening on your mini-PC.

## Points-based award search (app 0.2.0)

**Open Web UI** opens `/points`, a new Norwegian search view built into
the Home Assistant app as an independent extension, not an upstream-code fork.
Enter route, one-way or round-trip, dates, cabin, number of seats and **minimum/
maximum points per traveler**, then submit. Set 0 for no points bound.
The original upstream pages remain available under **Originalt søk**,
**Overvåkinger**, **Status**, and `/search`.

**IMPORTANT:** the SAS seat-availability feed has NO actual points quotes.
Prices come from the upstream app's **editable seed zone table** and are
only **estimates**. The distributed original seed table may disagree with
the latest SAS pricing (for example Norway–Spain Economy can show 16 000
instead of 15 000). The points filter is based on the displayed estimate,
not a verified discounted award; confirm the fare with SAS before booking.
The filter does not change upstream seat availability or tracking.

## Time window: start and STOP the entire container

This is an **optional Home Assistant automation**, not a background job
running inside a stopped container. Home Assistant OS has native actions
`hassio.app_start` and `hassio.app_stop`.

A ready-made automation blueprint is available at
[EuroBonus daily app window](../blueprints/automation/wesc9/sas_finder_daily_window.yaml).
Import it from **Innstillinger → Automatiseringer og scener → Maler →
Importer mal**, using the GitHub file URL. Create an automation from it,
select **EuroBonus – SAS Award Finder (test)** and choose local start
and stop times, e.g. **02:00–04:00** Europe/Oslo. It reconciles startup
after a Home Assistant restart, including windows crossing midnight.

To make sure the app fetches the actual routes before the stop time,
under its **Konfigurasjon** set:

```yaml
home_airports: TRD
auto_destinations: ALC
scheduler_enabled: true
scan_on_start: true
network_refresh_hours: 2
watch_refresh_minutes: 30
daily_request_budget: 100
```

Keep your existing `auth_username` and the **12+ character**
`auth_password`; never paste the password into an automation.
When HA starts the app, the independent wrapper triggers one bounded
route search around 15 seconds after startup, up to eight route pairs.
Further scanning can run while the app is up if scheduler is enabled.
The HA automation **stops the container completely** at the end.
Outside the window even the web interface on port 8617 is unavailable.
EuroBonus HA can still read **historical** database snapshots but refuses
seat observations older than 48h. If you enable the add-on **Watchdog**
or **Start at boot** independently, they can interfere with this window:
leave both switched off.

The routine requires a working connection to SAS, sufficient available
daily budget and a Home Assistant OS **administrator** authorized to
call Supervisor app actions. The separate source can fail due to provider
availability or Google Chrome restrictions without affecting the
other EuroBonus HA source.

## HACS-managed mode (EuroBonus HA v0.5.7 / app 0.2.1)

Once your SAS Finder app is installed and has a 12+ character **app-only** password,
use **EuroBonus HA → Konfigurer → SAS Award Finder – app og tidsplan** to choose the
installed Home Assistant OS app and set your airport list, scanning cadence,
daily request budget, and automatic local-time start/stop window. The integration
writes only non-secret settings to `/share/eurobonus/scanner_settings.json`; the
app applies them on its **next start**. SAS Finder is the *only* source for
EuroBonus HA now; no other bonus-flight service is polled by the HACS integration.

Disable **Start ved oppstart** and **Overvåker** toggles when using HACS-managed
start/stop so the scanner will stay off outside its chosen window. The app's
regular web search works when it is running; HACS reads its locally cached
observations at any time. The local reference points are **estimates**, not SAS
quotes, and the app password stays in Supervisor.

## Styr appen fra EuroBonus HA v0.6.3

Etter oppdatering av EuroBonus HA i HACS og SAS Finder-appen til
**0.2.3** i **Innstillinger → Apper**, åpne **Konfigurer →
SAS Award Finder – app og tidsplan**. Velg den installerte SAS Finder-appen
i nedtrekkslisten. App-passordet skal fortsatt ligge i appens egen
konfigurasjon (minst 12 tegn).

Velg om du vil bruke et daglig tidsvindu, f.eks. 02:00–04:00, eller
styre den manuelt med entitetene **Start SAS Award Finder** og
**Stopp SAS Award Finder**. Ved manuell start gjør appen ett kort,
avgrenset søk basert på flyplassene i integrasjonen selv om
automatisk tidsplan er av. Den må stoppes med Stopp-knappen når
du er ferdig. Ved tidsplan stopper Home Assistant automatisk hele
appen utenfor det valgte vinduet.

Slå av **Start ved oppstart** og **Overvåker** for SAS Finder-appen
i Home Assistant dersom du ønsker at HACS-tidsplanen skal bestemme
driftstiden. Ved ny oppstart vil valgte flyplasser og skanneparametere
hentes fra den delte JSON-filen. De oppgitte poenggrensene er kun
filtre mot anslått SAS-pristabell, ikke bekreftede lavpriser.


## Price accuracy in v0.2.4

In the standalone app, use **Åpne webgrensesnitt** → `/points`.
Unlike upstream `/search`, this page displays official SAS chart
references shared by EuroBonus HACS through
`/share/eurobonus/scanner_settings.json`.
The public SAS award-finder feed exposes seats, not actual booking
points/taxes. Your maximum point target must **not** reject apparently
more expensive seat inventory, because an unobserved campaign fare
could exist. Check the exact real booking cost on SAS before purchasing.
If HACS has not yet written the price catalog, the standard reference is
**unknown** (not a made-up default).


## Overvåkinger / Watch (HA OS-app 0.3.1)

Åpne den installerte **EuroBonus – SAS Award Finder (test)**-appen og
velg **Overvåkinger** i toppmenyen, eller gå direkte til
`http://DIN-HA-IP:8617/watches` med appens eget brukernavn/passord.
Den gamle «New watch»-visningen er erstattet med et norsk Watch-vindu.

- Opprett tur-retur eller én vei. Tur-retur får egne obligatoriske
  datointervaller for utreise og hjemreise. Standarddatoer er gyldig utfylt
  som utgangspunkt; endre dem etter behov.
- Skriv `TRD` som avreise og for eksempel `ALC, AGP, BCN` som
  destinasjoner. Dette oppretter én separat ekte overvåking per valgt
  destinasjon i originalprogrammets WatchStore, maksimalt seks per lagring.
- Velg reiseklasse, ønsket antall seter, oppholdslengde, SAS-opererte flygninger
  og valgfritt 2-for-1. Overvåkinger kan pauses, aktiveres, sjekkes manuelt
  og slettes som tidligere.
- Under **Forventet poengpris** oppdateres oversikten automatisk når du
  velger flyplasser, reiseklasse eller reisetype. Den prioriterer de
  offisielle SAS-referansene som HACS har publisert i
  `scanner_settings.json`, og bruker en konservativ SAS-tabell for kjente
  flyplasser som ikke er konfigurert i HACS.
  Eksempel for TRD–ALC i Economy: **15 000 poeng én vei**,
  **30 000 poeng tur-retur per person**. Dette er *ikke* et sanntidstilbud.
- Ved manglende offisiell/entydig referanse vises **Ukjent**. Vi oppgir
  aldri en oppdiktet poengpris.
- Varsling på Watch er fortsatt den originale SAS Finder-funksjonen. Hvis
  `AF_NOTIFY_URLS` ikke er konfigurert, blir varsler kun synlige på
  appens **Varsler**-side. Mobilvarsel i HACS er et separat oppsett.
  Watch-rutene sjekkes når appen og dens planlagte skanner er aktive.

Den nye siden og dens poeng-API ligger bak originalprogrammets påkrevde
BasicAuth. Den bruker originalprogrammets eksisterende database og
overvåkingsrutiner; ingen tredjepartskode er kopiert.

**Oppdatering:** Installer SAS Finder-app **0.3.1 eller nyere** fra
**Innstillinger → Apper**. HACS-oppdatering alene erstatter ikke dette
vinduet i den separat installerte HA OS-appen.
