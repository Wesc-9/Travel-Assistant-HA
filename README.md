# EuroBonus HA 🛫

**Community-led, unofficial Home Assistant EuroBonus award search** — v0.5.6 **experimental**.

![EuroBonus HA – unofficial independent community project](custom_components/eurobonus_ha/brand/logo.png)

[![Open in Home Assistant / HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wesc-9&repository=Eurobonus_HA&category=integration)

This integration helps you compare award flights against published reference prices and find cheaper dates, without needing a paid API key. It is not endorsed by SAS, Seats.aero, or the creators of other open-source projects. The emblem is independently created and is **not** an SAS or EuroBonus corporate logo. The EuroBonus name belongs to its respective trademark owner.

**Important:** The free anonymous Seats.aero MCP provider is **not yet verified end-to-end** on an actual Home Assistant installation. Results may be cached or missing, and its schema may change. Never treat matches as confirmed bookable flights.

## Install SAS Award Finder on Home Assistant OS (app store, not HACS)

[**Open Home Assistant and add SAS Award Finder app repository**](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FWesc-9%2FEurobonus_HA)

⚠️ My Home Assistant has a known 2026 regression where this redirect may
open the app store without adding the repository. **Use the manual
method if the link spins**: Settings → Apps → App store → ⋮ → Repositories,
paste `https://github.com/Wesc-9/Eurobonus_HA`, select Add, then **Check
for updates** and refresh. Find the third-party
repository **EuroBonus HA – separate Home Assistant OS apps**. Install
**EuroBonus – SAS Award Finder (test)** and set a unique 12+ character
password in Configuration before attempting to start it.

**A HACS update does not install an app.** The app store and HACS are
independent. If you cannot see the app, verify the repository was added
to the *app store* (not HACS), refresh the app store, and check
**Settings → System → Logs → Supervisor**. A rejected repository's
schema error should be visible there. The scanner is offered only
on **amd64** Home Assistant OS mini-PCs.

This repo's CI has started the container, but **no app was installed on
your mini-PC remotely** and no live bonus seat availability from Trondheim
has been confirmed. Before enabling automatic searches, manually scan
a route in the app UI. Select the new data source in EuroBonus HA
only after the independent scanner has completed a successful scan.

## Branding

The image above is the chosen independent EuroBonus HA community-project logo. Home Assistant 2026.3+ loads local branding from `custom_components/eurobonus_ha/brand/`: a square `icon.png` without the small wordmark and `logo.png` with the complete selected symbol and wording. Local branding is supported in HA, but HACS may still display a generic placeholder in some versions. **Do not present this integration as an official SAS product.**

## One-click HACS installation

Click the badge above. You must have **HACS** installed. In your own Home Assistant confirm installation, restart Home Assistant, then go to **Settings → Devices & services → Add integration → EuroBonus Award Search**. If HACS cannot resolve it, add `https://github.com/Wesc-9/Eurobonus_HA` as a custom **Integration** repository.

### Troubleshooting setup

Version **0.4.2** fixes `Config flow could not be loaded: {"message":"Invalid handler specified"}` caused by importing the removed `homeassistant.helpers.dt` path. The correct date utility comes from `homeassistant.util.dt` in the 2026.10 Home Assistant runtime.

If you installed 0.4.1 and could not open the setup form, update to **v0.4.2** in HACS and restart Home Assistant Core; then try **Settings → Devices & services → Add integration → EuroBonus Award Search**. You do **not** need to delete the HACS repository or remove an existing configuration. If it still fails, copy the Home Assistant Core log line beginning `Error occurred loading flow for integration eurobonus_ha`, including its traceback, from Settings → System → Logs.

Each published release now also runs an integration import + first-form smoke test against a real Home Assistant 2026.10 environment, in addition to syntax tests and Hassfest.

## A simpler setup in v0.4.3

The initial Home Assistant form now has seven essential fields: two **searchable airport/city dropdowns** (supports multiple choices and custom IATA codes), cabin class, **minimum available award seats** in a compact number box, one-way/return, and a 7/14/30/60-day rolling travel window.

All other choices live under integration **Configure** options, grouped into smaller pages: Trip, Exact dates, Points, Cash costs, Alerts, Data source, and Fare reference. No night-count sliders are shown. Outbound/return legs are paired within the selected travel window without manual night selection. Existing stored watches and custom point filters are preserved.

## Mobile notifications and direct booking access (v0.4.7)

After choosing route and points ceiling, setup presents a dedicated **Mobile notifications** screen containing **two controls on one page**: a switch labeled "Aktiver mobilvarsler" (off by default) and a dropdown of registered Home Assistant Companion phones (`notify.mobile_app_*`). Enable the switch and select a phone to receive new qualifying matches. Leave it disabled and choose no phone to finish setup without mobile notifications. If no phones are registered, setup still completes and explains how to enable this later in **Configure → Varsler**.
Only existing registered notification targets are selectable; the integration
never asks for your Apple/Google account, push token or SAS login.

Even if the external flight data source is temporarily unavailable, the integration remains configured and keeps the mobile test button usable. Award-search sensors show unavailable until data returns.\n\nThe integration creates a separate **Send test notification / Send testvarsel**
button on each EuroBonus HA device in Home Assistant's Entities list. Press it
to send one test push to the selected phone. The test **does not run a flight
search and does not reset notification history**.

### What triggers a mobile push?

- A **new itinerary matching your filters** on a successful scan, not a repeat
  of all seats reported every six hours. The initial scan is used as a baseline
  to avoid a flood of older results.
- An **actual points-price drop** for a previously observed itinerary, if
  price-drop notifications are enabled.
- Each push describes **that newly found flight**, including route, date,
  cabin and points. At most five new-flight pushes are sent per refresh to
  avoid notification storms. Other matches remain in the HA sensor attributes.
- History is persisted across restarts. If a matching flight has already
  been seen at that price, refreshing does not send it again.

### Tap the notification to continue to booking

On both iOS and Android, tap a push or the **Åpne hos SAS** action to open its
HTTPS booking/search URL. The integration prefers a booking link from the
provider **only when it points to an allowed official SAS HTTPS domain**.
Otherwise it sends you to SAS's official EuroBonus award booking search
page and you must re-enter the journey. The public provider normally does
**not** guarantee a one-click checkout for the exact seat. We do not invent
deep links or pretend the availability is confirmed.

Home Assistant's in-app notifications and existing events are retained.
If your phone was renamed and the registered mobile service no longer exists,
edit the target under **Configure → Varsler** and run the test button again.

## Published fare reference and your own points limit (v0.4.6)

On the first page you can select **multiple destination airports** from the searchable city/IATA dropdown (e.g. Alicante, Málaga, Barcelona) and/or multiple origins. The integration preserves all selected destinations and runs **one query per origin/destination pair** so it works with provider tools that only accept a single airport. It caps total remote calls at 100 per scan, and explains how to narrow an excessive search.

The next **points** page displays a **published standard comparison for every selected route**, calculated from manually curated airport-to-country mappings and SAS/partner fare charts. Example: **Trondheim (TRD) → Alicante (ALC), SAS Economy: 15,000 points per person, one way**. You may set **any maximum points price**, e.g. 10,000, or **0 for unlimited**. Independently, enable **Only below standard**. Current watches can adjust this in **Configure → Points and bargain search** without recreating the search.

### Seats.aero public-provider restrictions

The prior error "no award-search tool compatible with configured route/date filters" could be caused by our overly strict tool-name detection, lack of multiple-airport handling, or tool-specific single-date limitations. The adapter now recognizes additional cached/public flight-search tool names and builds bounded searches against only fields the server explicitly advertises. It uses the official Seats.aero **`eurobonus`** source label (corrected in v0.4.8), not `sas`. To prevent free-tier quota abuse, it never runs more than 100 provider calls per scan.

**This is not a guarantee of compatible anonymous award inventory.** The official public MCP interface is intended for AI assistants and may not publish cached search tools that support Home Assistant polling on arbitrary routes, or flights on the selected route. Some routes simply are not present in the cache. The integration remains loaded and the mobile test button works during provider errors; the error now describes the unsupported tool/schema more precisely. You can instead use a local **awardflights CSV** export when allowed. No private SAS APIs or licensed Seats.aero Partner API are called without credentials.

## When the search sensors show **Unavailable** (v0.4.9)

**Unavailable does NOT mean that SAS has no bonus seats.** It means that no
successful search result has been received from the selected provider. We
corrected a real integration bug in v0.4.8: Seats.aero's official mileage
source is **`eurobonus`**, not `sas`. Reference:
[Seats.aero source concepts](https://developers.seats.aero/reference/concepts-copy).

The integration now adds:

- **Søkestatus** sensor: always available and shows `ok`,
  `unsupported_provider`, `access_denied`, `network_error`,
  `rate_limited`, or another diagnostic code. Its attributes contain the
  latest error and a suggested next step. An error does not produce a fake
  zero-seat result.
- **Sjekk søk nå** button: refreshes the provider once and opens an in-app
  persistent notification with the observed result count or exact problem.
  It remains usable while the search sensors are unavailable. It does
  **not** send an award-match push or reset alert history.
- **Standardpris per enkeltreise** remains available without any external
  provider because it is derived from the reference chart. If you select
  multiple destinations with the same published standard price, the sensor
  shows that common number and provides a per-route breakdown in attributes.
  Different standard prices are listed in attributes while the main
  sensor value remains `unknown`.

### Provider limitation and compatible alternatives

Seats.aero says SAS EuroBonus is tracked, but its public MCP server is
principally intended for **AI-assistant integrations**, whereas normal
applications are directed to the **Login with Seats.aero OAuth Apps** route.
We **have not verified** that anonymous MCP tools can query arbitrary
EuroBonus routes from Home Assistant. Cached searches may omit many routes
and connecting itineraries. The integration cannot fix an upstream tool
not being offered to an anonymous Home Assistant client.

For users without approved Seats.aero API/OAuth access, the supported
alternative remains **awardflights CSV import**, documented
[here](docs/awardflights_compat.md). It requires separately generating
the CSV from the original project; it is not an automated SAS lookup.
Neither API credentials nor SAS login cookies are embedded in EuroBonus HA.

### Verified public MCP tool and result mapping (26 October 2026)

A bounded live probe through GitHub Actions established that the anonymous
Seats.aero MCP server **does expose** a public `get_flights` tool. Its
arguments include `origins`, `destinations`, `start_date`, `end_date`,
`programs`, `min_seats`, `max_stops` and `max_results`.

The previous adapter had several real bugs:

- It sent `sas` rather than the correct program identifier `eurobonus`.
- It sent `programs` as a string instead of a JSON array.
- It requested **100** rows even though the public tool caps results at **50**.
- It omitted `min_seats`, and by omitting `max_stops` defaulted to
  **nonstop flights only**; searches now allow at most two stops.
- It did not recognize real output fields such as `departs_at`,
  `remaining_seats`, `miles_price`, `mileage_program` and `flights`.

All these have been corrected and tested with the server's actual public
input schema and sample response shape. A live search for **CPH → JFK**
returned award availability through the public MCP interface. A live
cached search for **TRD → ALC** returned `no_availability` over a
50-day window, even with stops allowed. This is **not evidence that SAS has
no bookable awards**; it only means Seats.aero had no indexed qualifying
matches. The public service indexes selected routes, and connecting
itineraries may not be present.

The `Søkestatus` sensor and `Sjekk søk nå` button make this distinction
visible directly in Home Assistant. If TRD–ALC is missing, consider
searching larger SAS hub routes, check directly with SAS, or import a
separately generated awardflights CSV. Do not report invented availability.

## Connections / layover filter (v0.4.10)

Both initial setup and **Configure → Reise og flyplasser** include a simple
`Mellomlandinger` dropdown with **only nonstop / up to one / up to two**
layovers. Newly created searches default to **one** stop, including
itineraries from Trondheim via Oslo or Copenhagen. Existing watches can
change the limit without recreating or deleting the configuration.

The selected limit is sent as `max_stops` to Seats.aero's published public
`get_flights` tool, and results are filtered a second time to avoid displaying
unwanted connections. Imported awardflights CSV rows interpret
`stops` as a semicolon-separated layover list; a missing stop count cannot
be certified as nonstop. For round trips, the restriction applies separately
to outbound and return legs, whose stop counts are kept distinct in attributes.

**Important:** An availability result from a connection-search tool does not
guarantee a protected single booking or that separate connection segments can
be combined at the reference award fare. No itineraries are invented by
pairing independently priced segment flights. Final fares and connection
rules must be checked with SAS; different carriers may have different rules.

## Multiple data sources, full travel details and comfort settings (v0.5.1)

In **Configure → Datakilde**, select:

- **Seats.aero** (public cached MCP)
- **awardflights CSV** (separately installed independent scanner)
- **Begge**: both sources are read in one refresh. A failed source is
  recorded separately, while a successful one can still return results.

The **Beste reiseforslag** sensor exposes the lowest-point matching flight,
its actual published itinerary segments (when available), routes via
intermediate airports, transfer minutes, duration, flight numbers, source
names, observed cash fees in their original currency, and SAS booking-search
link. If the provider returns only a stop count, no intermediate airports or
waits are invented. This is **not** a guaranteed through-ticket.

In **Configure → Reisetid og komfort**, optionally choose a maximum
individual layover of 2/3/5/8 hours or any, and local departure window:
night/morning/afternoon/evening/any. The default is **no connection-time or
departure-time limit**. A strict time filter excludes unreported values
rather than guessing. Round-trip filters apply to **each direction**.

The only fare data that EuroBonus HA currently queries are EuroBonus
**award-price observations**. It does *not* offer a separate SAS Cash+Points
product search; you can compare awards against published reference fares,
but cannot infer Cash+Points eligibility from a small points amount.

To use the secondary source without copying or running SAS authentication
inside Home Assistant, see
[Independent scanner setup and automatic CSV sync](docs/extra_sources_and_scanner.md).
The integration re-reads the local CSV on each scan and preserves source
errors and status even in partially successful combined searches. It never
merges different source prices into a fictitious guaranteed cheapest booking.
We cannot automatically trigger upstream SAS scans without separately
setting up that project's authorized scanner. Two conflicting quotes for the same identified flight remain visible but cannot create bogus new-availability or price-drop push alerts.

Independent Bonussøk web-only comparison has been removed as requested. Only sources that can return machine-readable observations are selectable.

## Remote control of the independent awardflights app (v0.5.2)

We inspected [ericmj/awardflights](https://github.com/ericmj/awardflights)
and confirmed that the upstream Phoenix app already implements:

- `POST /api/scan`: start an authorized scan with airport/date parameters
- `GET /api/scan/status`: retrieve job progress and result/error counts
- Its own `results.csv` export file, supported by our existing CSV adapter.

**No source code is copied or vendored** from upstream. We have not found a
LICENSE in that repository; a publicly readable GitHub repo does not by
itself authorize redistribution of its code. All credits remain with
upstream creator Eric M. (GitHub @ericmj).

### Optional setup

1. Install and run the **original** awardflights app on a private machine
   using its own README. Authenticate with SAS *inside the upstream app only*,
   on a trusted machine. Its credential store persists raw cookies/tokens in
   a local 0600 CSV file; secure that host and directory.
2. Make its HTTP server accessible to Home Assistant over **private LAN only**
   (example `http://192.168.1.100:4000`). **WARNING:** upstream's scan API
   has no API authentication or origin access protection. Do **not** expose
   port 4000 to the Internet or an untrusted network; use firewall rules,
   VPN or isolated trusted network access.
3. In Home Assistant select **EuroBonus HA → Configure → Ekstern
   awardflights-skanner**, and enter the server's private IP and port.
   For SSRF safety only private/loopback IP literals with ports are accepted,
   and redirects are never followed.
4. The EuroBonus device now has **Start awardflights-søk** and
   **Sjekk awardflights-status** buttons and an external scanner status sensor.
   **Starting a search is always a manual button action**; simply updating a
   sensor never triggers extra SAS requests. Scanner settings are conservative:
   at most 7 travel days, max 28 actual route-days, concurrency one and a
   14-day upstream skip interval. Large searches belong in upstream's UI.
5. The original app writes `results.csv` **on the scanner machine**, not
   magically in HA. Mount/share the directory or run
   [our atomic copy helper](scripts/sync_awardflights.py) once the scanner
   has updated the file. The integration reads the copied file at
   `<HA config>/eurobonus/results.csv` automatically on next refresh.
   Choose **Datakilde → Begge** to combine it with Seats.aero.

**Status and start controls are not the same as a direct SAS API
implementation in Home Assistant.** We use the original app's documented
interface (with separate, self-managed login, environment, and file output).
If SAS changes its login/session methods, the upstream scanner may stop
working; no guarantee of uninterrupted availability or bookings is given.
The original `awardflights` uses undocumented SAS services and its Direct
mode describes Cloudflare fingerprint evasion. This integration neither
copies nor implements those internal methods. Ensure you have authorization
and comply with SAS access conditions.

## External awardflights stabilization (v0.5.3)

The original scanner creates a **Cartesian product** of the submitted
airport lists. A return journey must not submit all airports in both lists:
that would also request TRD → TRD, ALC → ALC and unrelated routes.

**EuroBonus HA now queues one real origin/destination pair per job**, in
both directions where a round-trip search was selected. The full chosen
travel horizon (up to 60 days) is split into seven-day windows. A 30-day
TRD ↔ ALC search becomes ten explicit jobs (five weeks × two directions);
a 60-day one becomes eighteen. The **Start awardflights-søk** button starts
**exactly one** job per press, and never initiates another scan on a timer.
The queue and its progress are saved across Home Assistant restarts.
Use **Sjekk awardflights-status** to inspect progress and read the external
scanner status sensor's `remaining_jobs`, `last_route` and
`awaiting_export` attributes.

**Before starting the next job**, finish and synchronize the external
scanner's latest CSV output when it found results. Otherwise the next
job may overwrite or replace the previous export. The button refuses to
advance if the prior job reported results and Home Assistant has not yet
received a new CSV file after that job started. Searches that yielded no
results can advance without a newly copied file. At most 200 planned
jobs are allowed (choose fewer routes/dates for broader selections).
An upstream scan already running also prevents another start.

### Why fresh file timestamps alone are not enough

The upstream writer keeps rows belonging to other routes and dates in
`results.csv` even if the file was recently rewritten. It includes a
per-row `timestamp`. EuroBonus HA v0.5.3 now rejects rows with timestamps
older than **48 hours**, malformed timestamps or timestamps clearly in the
future. The entire file is also rejected if it is older than 48 hours. An
older file cannot become fresh just because it is copied again: the
atomic sync helper retains the original modification time.

Legacy CSV rows without a verifiable timestamp are labeled
`observation_freshness: unverified` and cannot generate **new-flight
or price-drop push notifications**; they remain visible for manual review
when the export file itself is recent. Results confirmed by fresh sources
can still notify normally.

The original app's HTTP API **does not authenticate requests**.
Only explicit RFC1918 LAN, loopback or IPv6 unique-local IPs with a port
are accepted. Access to the original scanner must be protected by a
firewall or private network; do not publish the upstream scanner to the
Internet. The integrated button uses the upstream's normal rate-limit
handling with concurrency one.

## Search options

- **Data source:** public anonymous Seats.aero MCP; alternatively import a separately generated [awardflights results.csv](docs/awardflights_compat.md).
- **Origin/destination:** searchable airport/city dropdowns with multiple three-letter IATA airport codes.
- **Trip type:** one-way or round-trip; for round-trip dates are paired automatically within the window. Pairs are *suggestions*, not a verified single booking. For partner awards, the combined estimate sums **two independently observed one-way prices** (normally 120% of a published round-trip chart). Actual bookable partner return pricing may differ. Partner booking fees depend on whether one combined reservation can be made.
- **Travel window:** date range or rolling search within **60 days**; exact MCP tool restrictions may be narrower.
- **Cabin and seat count:** Economy, Premium Economy, Business, First or any (as provider supports), 1–9 passengers.
- **Points:** independent custom minimum / maximum points *per traveler and itinerary*, default **unlimited**. No fixed **8,000** point ceiling.
- **Savings:** automatic reference against the published SAS/partner bonus table for **known airports**; override region manually for unknown airports; optionally require a minimum percentage below the published reference.
- **Below standard:** the "Finn reiser under standard" button triggers refresh and a Home Assistant notification; regular search can be configured to show only below-standard matches.
- **Custom bargain threshold:** optional point ceiling **default 0/off**, independent of the official standard; choose *any* point amount for your own search.
- **Cash costs:** add optional user-estimated airport taxes per person, extra cash charges, max estimated cash budget. Partner booking fee tier uses SAS' **published May 2026** fee schedule. If tax estimate is absent, the total cash amount is **unknown**, not zero.
- **Amex 2-for-1:** optional indicative points calculator for exactly **two travelers**. Actual eligible fare, voucher, membership, cabin, and expiry must be verified with SAS; taxes and fees are still per traveler.
- **Price history:** capped history of first/last/lowest observed points prices, and automatic price-drop events. It is not a complete historic fare archive.
- **SAS booking page:** official non-prefilled booking-page link provided for each result; you must enter the journey again and verify availability.

## Home Assistant entities

Sensors show matching itinerary count, lowest points, under-standard count, published standard, custom deal count, lowest deal, percentage saving, estimated cash (NOK), **known partner booking fees** (NOK), **modeled total points with optional voucher**, observed price-history count and last successful scan. Binary sensor shows availability. **Finn reiser under standard** button triggers a search and in-app notification.

Events:
`eurobonus_ha_new_availability`, `eurobonus_ha_deal_found`,
`eurobonus_ha_price_drop`, and `eurobonus_ha_below_standard_results`.

For a manual scan, use Developer Tools → Actions → `eurobonus_ha.search_now`. Mobile push notifications are now built in: select a registered phone under **Configure → Varsler** and press the **Send testvarsel** button to verify delivery. Home Assistant persistent notifications and events remain available for additional custom automations.

### Example

Search **OSL → BCN** in Economy with "SAS Bonus", automatic pricing, one traveler, maximum **10,000 points** and "show only below standard" enabled. The chart comparison for the mapped SAS Nordic+ → Europe route is **15,000 points one-way**, but this software does **not** guarantee there are 10,000-point awards.

## Fare references, taxes and provider limitations

- [Official SAS/partner award fare reference charts](docs/standard_pricing.md).
- [SAS partner award fares](https://www.sas.no/eurobonus/poeng/bruke/partnerbonusreiser/).
- [SAS partner booking-fee changes, May 2026](https://www.sas.no/eurobonus/partner/): 250 NOK for domestic/intra-European Economy, 950 NOK for intercontinental Business, otherwise 450 NOK **per traveler**, based on manually/internally mapped origin/destination and cabin. Unknown routes may not have a definitive fee tier.
- [SAS Amex 2-for-1 conditions](https://www.sas.no/eurobonus/betalingskort/amex-kupong): no automatic voucher verification, one voucher per booking and maximum two travelers.
- **Unknown taxes are never invented.** The user may input a separate planning estimate, which is clearly marked as such.
- Some partner airlines may require twice the standard points. Partner one-way fares are 60% of the published round-trip points. This integration does not automatically infer carrier-specific exceptions.
- Mixed cash/points normal tickets, privately targeted offers and live SAS prices are not guaranteed to appear in the public MCP data.
- The initial scan establishes alert history but intentionally does not notify for existing old results.
- A data source failure is presented as **unavailable**, not "zero seats".

## Attribution and independent operation

**Thanks to Eric MJ's [awardflights](https://github.com/ericmj/awardflights)** for the idea of a SAS award scanner and trip correlator. Our CSV adapter can consume the **output data** of that app when supplied by its user, and links directly to the original project. It does not embed, copy or execute its code, or expose/collect SAS cookies. The upstream repository currently publishes **no license**, so please contact the author before any source-code reuse. Its results file must be created by the upstream application independently.

This repository is MIT-licensed. It is a community convenience tool, not a replacement for the original project.

## Validate and contribute

GitHub Actions runs Python unit tests and Home Assistant hassfest validation on each push. Contributions, issue reports, additional airport mappings and anonymized provider output examples are welcome. **No SAS credentials or personal booking details in issues.**

## Third automated source: SAS Award Finder (v0.5.5)

**SAS Award Finder** is a separate, self-hosted project:
[github.com/kcb064/SAS-Award-Finder](https://github.com/kcb064/SAS-Award-Finder).
It operates an independent SAS bonus-seat scanner and stores seat
observations in a **SQLite database**. EuroBonus HA now reads that
database **automatically** at each scheduled refresh, alongside the
existing Seats.aero MCP and awardflights CSV source if selected.

### How to connect

1. Install the **unmodified upstream SAS Award Finder** separately,
   using its own README and Docker instructions. Set its
   `AF_HOME_AIRPORTS` to `TRD` if you want to observe routes from
   Trondheim. Its own SAS-fetching software handles SAS access,
   local browser profile, and scanning schedule. EuroBonus HA does
   **not** install, control or copy that software.
2. Mount its SQLite database read-only to the Home Assistant config
   directory as **`<HA config>/eurobonus/sas_award_finder.db`**.
   Its upstream default path is `<SAS Finder data>/award_finder.db`.
   Because SQLite uses WAL mode, share the **live database directory**
   (database plus WAL and SHM files) rather than copying only the
   main DB while a write is active; or make a consistent SQLite backup
   on the source host and mount that completed backup.
3. In Home Assistant open **EuroBonus HA → Konfigurer → Datakilde**.
   Select **SAS Award Finder – lokal database** or
   **Seats.aero + SAS Award Finder** for a direct comparison.
   **Alle tre** also includes the independent awardflights CSV.
4. Press **Sjekk søk nå**. Then inspect **Søkestatus** and
   **Beste reiseforslag**; the source name identifies where the
   observation came from.

The integration queries the upstream `award_current` and
`availability_snapshots` table contract in SQLite **read-only**.
It only accepts successfully scanned source data from the past
**48 hours**, requires actual seats for your chosen passenger count,
and treats an unscanned route as **not checked**, not as zero seats.
It reads multiple airport pairs as selected. No login cookies or
SAS credentials are collected by Home Assistant.

**Pricing and connection limits:** SAS Award Finder's stored
`award_current` table contains seat counts, dates and cabin codes
but **does not include the actual points quote, flight number or
full segments**. EuroBonus HA shows an estimated points cost derived
from the configured SAS published award chart, marked as an
**estimate, not an actual provider quote**. Unknown stop counts
are not displayed as verified connections; verify the full itinerary
with SAS. This source cannot establish discounted awards below the
published standard fare. Its observations **never trigger price-drop
or new-offer mobile pushes**, since those would require verified
itineraries and prices. The previously supported Seats.aero and
awardflights notifications continue unchanged.

The upstream project currently provides no stated LICENSE. We do not
redistribute or copy its source; its installation and use are the
user's responsibility. The upstream implementation uses a real Chrome
browser to reach SAS's award feed behind Cloudflare, which may be
restricted or change without notice. Review SAS terms and operate only
with authorized access. We do not implement Cloudflare bypasses.

Unlike the removed Bonussøk button, this source **returns data into HA**,
but **only after you set up and run the external scanner**. A HACS
update alone cannot produce an independent SAS data feed.


## Home Assistant OS scanner app (v0.5.6)

EuroBonus HA now includes an **optional Home Assistant OS app repository**.
If you run HA OS on an **amd64 mini-PC**, you do **not** have to
install or manage Docker manually.

1. Open **Innstillinger → Apper → Appbutikk → ⋮ → Repositories**.
2. Add `https://github.com/Wesc-9/Eurobonus_HA` as an **app repository**
   (separate from the same URL as a HACS integration).
3. Install **EuroBonus – SAS Award Finder (test)**. Set a unique
   **auth_password** (12+ characters) before starting, and
   **home_airports: TRD**. By default, background scans are disabled.
4. Open its web interface from the HA app page and run a manual SAS
   award availability search. Access is protected by the app username
   and password. The upstream Chrome-based scanner may still be blocked
   or become unavailable.
5. Under **EuroBonus HA → Konfigurer → Datakilde** select
   **Seats.aero + SAS Award Finder** or **SAS Award Finder**.
   Press **Sjekk søk nå**.

The app pulls the upstream `ghcr.io/kcb064/sas-award-finder:latest`
image as a Docker build base on the HA OS machine, and adds only a
small independent configuration launcher. **No upstream SAS source or
login information is embedded in this repository.** Since its GitHub
repository has no published source license, review terms and get
permission before redistribution beyond personal setup.

### How data moves safely

The app mounts only `/share:rw` and writes its SQLite database,
Chrome browser profile, and snapshots at
`/share/eurobonus/sas_finder/award_finder.db`.
EuroBonus HA now automatically reads this fixed Home Assistant OS
path; the legacy config-local `eurobonus/sas_award_finder.db` remains
supported when the new app is not installed. The two HA parts share
the file locally, not credentials or Docker control.

The scanner's web UI runs on LAN TCP port **8617**, is required to
have a unique 12+-character password, and must **never** be made
public. Only `amd64` is supported by this initial wrapper.
Actual compatibility with your mini-PC and SAS's live service has
**not** been verified remotely; the app must be installed and manually
tested. It is not an official SAS service and does not guarantee
points, seats or bookability.

The scanner provides observations (not quoted points prices) into
Home Assistant. Estimated chart prices are clearly labelled;
automated phone pushes remain disabled for estimates.
Full steps and troubleshooting: [SAS Finder app documentation](sas_finder/DOCS.md).

## Search by points + daily start/stop (SAS Finder app 0.2.0)

The optional Home Assistant OS scanner app now has a password-protected
**`/points`** web page as its default **Open Web UI**. Search from TRD
(or other selected airport) to one destination with dates, cabin,
traveler count, and minimum/maximum **estimated** points price.
Set `0` to disable a points bound. The original provider and UI
remain untouched. SAS's seat feed does **not** quote points prices, and
the upstream seed fare table can be stale; the displayed points and
filter limits are estimates, never live or confirmed booking prices.

For a hard **offline window**, import the
[HA OS start/stop blueprint](blueprints/automation/wesc9/sas_finder_daily_window.yaml),
choose the installed scanner app and daily start/stop local times.
This uses the official `hassio.app_start` / `hassio.app_stop` actions;
the whole container stops outside that window. Configure
`auto_destinations: ALC`, `scan_on_start: true` and
`scheduler_enabled: true` in the app. The wrapper will then run
a bounded scan shortly after each scheduled startup (up to eight
origin/destination pairs) so a two-hour window is sufficient for a
single daily pass. Manual web searches can still trigger an immediate
SAS fetch while the app is running.

[Full setup and caveats](sas_finder/DOCS.md).
