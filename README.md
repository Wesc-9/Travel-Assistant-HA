# EuroBonus HA – SAS Award Finder only

**EuroBonus HA now uses only the locally installed SAS Award Finder HA OS app.**
Seats.aero MCP, awardflights CSV, Bonussøk web comparisons and legacy external
scanner controls are not used for any new searches. Existing saved route, date,
point and phone settings are preserved. Legacy provider selections automatically
resolve to the local SAS Finder source.

## Installation

1. In Home Assistant OS → **Innstillinger → Apper**, install or update
   **EuroBonus – SAS Award Finder (test)** from the custom app repository
   `https://github.com/Wesc-9/Eurobonus_HA`. It is a *separate* HA OS
   app, **not** an app installed by HACS. Requires amd64 mini-PC.
2. Keep **auth_username** and your independently chosen **auth_password**
   (at least 12 characters) under the app's own **Konfigurasjon** screen.
   HACS never reads or updates the password.
3. In **HACS**, update the **EuroBonus HA integration** to v0.5.7.
   Restart Home Assistant.
4. Go to **Innstillinger → Enheter og tjenester → EuroBonus HA → Konfigurer**:
   - **Reise og flyplasser** – choose TRD, ALC or multiple destinations,
     Economy/Business, number of seats and search horizon up to 365 days.
   - **Poenggrense** – choose estimated minimum/maximum points per traveler.
   - **Mobilvarsler** – choose your registered Home Assistant Companion phone.
   - **SAS Award Finder – app og tidsplan** – **select the installed HA OS
     app** and configure daily start/stop window, refresh intervals, and
     request budget. **Save**.
5. The integration writes **only non-secret scanner settings** to
   `/share/eurobonus/scanner_settings.json`. The installed app reads them
   **on its next start** (or manual app restart). Do not enter SAS login,
   session cookies, or passwords in the shared settings.
6. When enabling the daily window, disable the app's own **Start ved oppstart**
   and **Overvåker (Watchdog)** toggles, or they could interfere with the
   deliberate app shutdown. Example daily schedule: **02:00–04:00 local
   Home Assistant time**. HA OS uses its supported
   `hassio.app_start`/`hassio.app_stop` actions automatically.
   The wrapper makes one bounded route scan after launch and can refresh
   watched routes while the container is running; the Home Assistant
   integration still reads saved observations when the app is off.
7. On the EuroBonus device, press **Sjekk søk nå** to read its local
   SQLite results and inspect sensor attributes. This **does not** query
   SAS live if the scanner is stopped.

## Understanding prices and alerts

The upstream [SAS Award Finder](https://github.com/kcb064/SAS-Award-Finder)
independently fetches SAS award **seat availability** into
`/share/eurobonus/sas_finder/award_finder.db`. EuroBonus HA reads the
database read-only, requires observations younger than 48 hours and reports
route scans separately from missing results. It does not invent live prices,
connections, booking confirmations or availability.

**Poengpriser are estimates from a fare chart**, not actual live SAS
quotes. The points ceiling is therefore an **estimated-price filter**.
For example, TRD → ALC Economy usually has a 15,000-point chart
reference for one-way SAS-operated awards, but this is not a guaranteed
ticket price; verify current prices, taxes, fare rules and whether your
connection can be booked as one itinerary with SAS.

Optional mobile alerts can announce **new observed seats** and link to
SAS's official search, but clearly mark points as estimated. They never
claim verified discounted awards or quote genuine points-price drops.
First successful import establishes a baseline to prevent a push storm;
repeated reads of the same observations do not resend them.

## Limitations

- HACS **cannot install or reconfigure the Supervisor app password**.
  Manage install/update and authentication under Home Assistant **Apper**.
  The options menu in the HACS integration controls **non-secret scanner
  settings and the Home Assistant app runtime schedule**, via a shared file.
- New scanner settings take effect **on the next app start**, not instantly
  in an already running browser process.
- There is no guarantee SAS will return the same results continuously; the
  independently operated browser scanner can be blocked or change.
- If you have more than one EuroBonus HA search entry, avoid giving different
  conflicting control windows to the same installed app. One installed app
  controls the scanning schedule.
- Shared files may be accessible to other local HA apps with /share access.
  Credentials are deliberately excluded.

Full app setup: [SAS Finder documentation](sas_finder/DOCS.md).
