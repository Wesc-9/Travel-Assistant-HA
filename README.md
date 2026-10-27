# EuroBonus HA — SAS Award Finder only

**EuroBonus HA v0.6.4** is a local Home Assistant integration that reads **only**
the independently installed [SAS Award Finder](https://github.com/kcb064/SAS-Award-Finder)
app's observed SAS award-seat inventory. It no longer calls Seats.aero,
awardflights CSV or another flight provider. Older saved provider choices are
ignored without destroying your search, travel preferences or mobile targets.

## Install / update

1. Update **EuroBonus HA** in HACS to **0.6.2**, and restart Home Assistant.
2. Under **Innstillinger → Apper**, update **EuroBonus – SAS Award Finder
   (test)** separately to app **0.2.1**. Keep the existing app username and
   password (password at least 12 characters).
3. Go to **Innstillinger → Enheter og tjenester → EuroBonus HA → Konfigurer**.
   Select **Reise og flyplasser**, **Datoer**, or **Poeng** to set TRD,
   ALC and other selected airports, cabin, seats, travel dates (up to 365
   days ahead) and minimum / maximum points.
4. Select **SAS Award Finder – skanner og tidsstyring**. In the built-in HA OS app
   selector choose your installed SAS Finder app. Optionally turn on a daily
   schedule (e.g. **02:00–04:00 local time**) and set scan frequency and
   daily request budget. Changes to scanning options take effect on the
   **next SAS Finder app startup**; existing app operation is preserved until
   an app is explicitly selected here.

HACS manages the search and scanner's **non-secret configuration**. The HA OS
app is still installed, updated, and authenticated separately; HACS cannot
install the Docker container or manage its secret password.

## How HACS manages the app

After you select the installed scanner app, the integration writes a
whitelisted JSON configuration file atomically at:

`/share/eurobonus/scanner_settings.json`

The SAS Finder app reads it when it **starts**, overriding only these
non-secret settings: departures/destinations, initial route scanning,
internal refresh cadence, and maximum number of requests each day.
The app's `auth_username` and `auth_password` remain **only** in
the Supervisor app configuration.

With the **optional daily schedule**, the HACS integration invokes Home
Assistant's documented `hassio.app_start` and `hassio.app_stop` app actions
at the selected local times. The entire app is stopped outside the window,
and its web UI on port 8617 is unavailable while it is stopped.
An initial bounded scan of up to **8 airport pairs** starts after the
container is ready. Avoid setting the app's standalone **Start ved
oppstart** or **Overvåker** switches because they can interfere with the
window. The schedule is **off by default**, and the integration does not
stop an existing running scanner until you choose an app and enable it.

## Data and points limitations

SAS Award Finder's SQLite tables store **seat observations**, but **not
a live SAS EuroBonus point quote**. The Home Assistant integration computes
a clearly marked estimated fare from a published comparison chart. Limits
such as **max 15,000 points** compare against the estimate, not a verified
low-price offer. The independent scanner's own points page uses its own
editable local estimate chart, which can show a different reference number.

The reader correctly distinguishes `outbound` and `inbound` rows of a
single route before pairing journeys, requires scans observed in the past
48 hours, and does not invent empty-route searches or confirmed bookings.
The mobile **Send testvarsel** control remains. Because seat snapshots
lack verified flight IDs and live points prices, **price-drop pushes are
not emitted** from these estimates.

Read: [Home Assistant OS scanner setup](sas_finder/DOCS.md) ·
[Release notes](RELEASE_NOTES.md).

### HACS manual control (v0.6.4)

In **Innstillinger → Enheter og tjenester → EuroBonus HA → Konfigurer →
SAS Award Finder – app og tidsplan**, select **the installed
EuroBonus – SAS Award Finder app**. Only that app is permitted, not other
Home Assistant apps. Set the **start and stop times** in local HA timezone,
for example **02:00 to 04:00**. Keep the daily schedule disabled
until you've verified the exact app selection.

The EuroBonus device exposes two buttons:

- **Start SAS Award Finder** — starts the HA OS app through
  `hassio.app_start`. This takes the currently saved route selections
  and starts **one bounded route scan**, even when daily scheduling is off.
  The app remains running until the Stop button is pressed or its
  scheduled stop time arrives.
- **Stopp SAS Award Finder** — stops the HA OS app through
  `hassio.app_stop` and refreshes EuroBonus sensors from the saved
  observations. These cached results remain available while the
  scanner process is stopped.

With a daily schedule enabled, a **single timer** controls the app even
if several EuroBonus watches exist. Every selected route is sent to the
same scanner (maximum eight airport pairs per bounded startup pass).
Conflicting schedules from multiple watches are logged; the first
scheduled watch controls the shared scanner.

**Important:** `/share/eurobonus/scanner_settings.json` is loaded by
the HA OS app **at its next startup**. A changed poenggrense affects the
HACS *estimate filter* immediately after reloading the integration;
it does not create real SAS sale price data. The finder stores seat
observations, not discounted EuroBonus price quotes. Upstream scanner
authentication stays solely in the HA OS app's Configuration panel.
You still need to install/update the scanner separately in **Apper**.


## Correct chart prices vs actual SAS booking quotes (v0.6.6)

**Source of truth:** [SAS Bonus prices](https://www.sas.no/eurobonus/bonusreiser),
valid from **1 December 2025**. HACS calculates the official published
one-way fare for each selected airport pair and class, and exports only the
supported values to `/share/eurobonus/scanner_settings.json` as
`route_reference_points` with version `SAS-2025-12-01`. The scanner
wrapper reads this file for its **/points** search page. Examples:

- TRD → OSL Economy: **5,000 points, one-way** (published standard).
- TRD → ALC Economy: **15,000 points, one-way** (published standard).
- TRD → ALC Economy, round trip: **30,000 points** (sum of chart
  directions, not a verified flight quote).

If a route/class is absent from the official chart mapping, the scanner
shows **unknown**, never its old seeded 16,000 default. The upstream
original `/search` page still has its independent seed table, which may
show different rough estimates. Use the HACS integration and the
`/points` page as the consistent reference view.

**Important: price is NOT known from the availability feed.**
SAS Award Finder provides seat counts, cabin, and dates, **not actual
per-itinerary points prices, offer type, taxes, or cash+points quotes**.
Therefore neither HACS nor this standalone scanner can automatically
discover or guarantee 7,000–8,000-point campaigns at this stage.
A `max_points: 10000` target will **not eliminate** observed seats
with a 15,000-point published standard: their actual booking price is
`unverified`. The integration adds a **Seter med ukjent faktisk
poengpris** sensor and makes **Laveste bekreftede poengpris** unknown
until a true quote exists. No artificial price-drop alerts are generated
from chart reference changes. New seat availability pushes remain enabled
for users who chose that option, with explicit estimated-price labeling.

To get true per-itinerary campaign prices and taxes, we would need an
**authorized actual-fare quote interface** from SAS (or licensed data
provider) that returns booked fare type, tax currency, and timestamp.
The current SAS Award Finder browser feed does not expose this. No
private booking flow or anti-bot protections are bypassed.

Install both **HACS EuroBonus HA v0.6.6** and the separate HA OS
**SAS Finder app v0.2.4**. Keep **Start ved oppstart** and
**Overvåker** off when scheduling from HACS. Changed route references
are written to the shared settings file; the scanner wrapper reads the
catalog on each points-page request.

### SkyTeam i EuroBonus HA (0.7.0)

**SAS + SkyTeam** er nå et valg under `Konfigurer → Flyselskaper`.
Det betyr fortsatt **én lokal HA OS-app/SAS Award Finder som datakilde**.
Finder-appen kan valgfritt bruke sin eksisterende Seats.aero Partner API-
tilkobling til å hente indikative SkyTeam-seter; en gyldig Partner API-nøkkel
angis kun i HA-appens konfigurasjon. Partnercache leses lokalt sammen med
SAS-setene. Uten nøkkel får SkyTeam tydelig «ikke konfigurert», ikke falske
«ingen treff». Offentlige EuroBonus-partnerpriser er referanser, ikke faktiske
bookingtilbud. [Oppsett og begrensninger](sas_finder/README.md#skyteam-partnerbonusreiser-032).

### Ordinære poengbilletter og SAS Bonus

Ikke forveksle vanlige SAS-billetter betalt med poeng (f.eks.
11 210 p for en Economy Light-enkeltreise) med SAS Bonus (f.eks.
15 000 p, markert med gullprikk). De faste SAS Bonus-prisene i
Award Finder-kilden kan ikke brukes som **faktisk** pris på en ordinær
billett. I Home Assistant-appen kan brukeren nå lagre en selv observert
SAS-billettpris fra bookingvinduet. HACS viser observasjonene i egne
sensorer, skilt fra live-priser og bonusseter. Dette gir **ikke**
automatiske dynamiske prissøk; en tillatt prisdatakilde kreves.
Se [SAS Finder-dokumentasjonen](sas_finder/README.md#ordinære-sas-billetter-som-betales-helt-med-poeng-033).
