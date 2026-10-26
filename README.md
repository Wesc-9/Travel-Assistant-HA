# EuroBonus HA — SAS Award Finder only

**EuroBonus HA v0.6.1** is a local Home Assistant integration that reads **only**
the independently installed [SAS Award Finder](https://github.com/kcb064/SAS-Award-Finder)
app's observed SAS award-seat inventory. It no longer calls Seats.aero,
awardflights CSV or another flight provider. Older saved provider choices are
ignored without destroying your search, travel preferences or mobile targets.

## Install / update

1. Update **EuroBonus HA** in HACS to **0.6.1**, and restart Home Assistant.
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
