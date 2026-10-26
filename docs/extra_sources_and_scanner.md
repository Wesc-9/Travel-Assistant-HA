# Flere datakilder og automatisert import

EuroBonus HA is an independent, unofficial Home Assistant search aggregator.
No SAS/Bonussøk/AwardFares credentials are stored in this HACS integration.

## Supported sources

| Configure → Datakilde | What happens |
|---|---|
| Seats.aero MCP | Searches the public 60-day cached EuroBonus inventory via the published MCP tool. |
| awardflights CSV | Reads the independent upstream project's latest `results.csv` from your HA configuration. |
| **Begge** | Searches Seats.aero and reads `results.csv`; if one source fails, the other still works. The sensor reports source_status/source_errors. |

**These sources are not independent verified booking confirmations.**
Some routes (including certain feeder segments) may not be indexed by the
public Seats.aero cache. We never fabricate a through-fare from a collection
of separately priced flights.

## Running the separate awardflights scanner

Original upstream work (credit): **ericmj/awardflights**:
https://github.com/ericmj/awardflights

The upstream project is a Phoenix LiveView scanner supporting SAS Direct and
Partner award scans. It requires an authorized SAS user session. Follow the
upstream project's README and terms. Avoid high-frequency scanning, and do not
put SAS credentials into Home Assistant or this repository.

1. Install and run the **original** awardflights project separately on a
   machine you manage. Configure the routes (e.g. TRD → ALC, TRD → AGP),
   the date range and cabin in its own scanner UI.
2. Export/save its **results.csv**, which contains prices, seats, and complete
   segment/stops data. Verify it is valid and newly generated.
3. Make Home Assistant's configuration folder available to the scanner
   machine via a trusted volume or secure file-transfer process.
4. Copy it atomically to `<Home Assistant config>/eurobonus/results.csv`:

   ```bash
   python3 scripts/sync_awardflights.py \
     /path/to/awardflights/results.csv \
     /path/to/homeassistant/config/eurobonus/results.csv
   ```

   The independent script validates the CSV, copies to a temporary file in
   the destination directory, and atomically replaces it. It does not log in
   to SAS, trigger scans, or need credentials.
5. Set **Konfigurer → Datakilde → Begge**. EuroBonus HA will now read new CSV
   data on the next scheduled scan (minimum every six hours) or when you press
   **Sjekk søk nå**.

If the scanner and Home Assistant are on different machines, synchronize the
file securely *from a machine authorized to write to the HA config folder*.
A Home Assistant OS installation may need a Samba share, SSH, or a shared
volume; the above paths must refer to real mounted directories.

For scheduled synchronization, run **this copy script** via cron or systemd
after the upstream scanner has completed and written a complete CSV file.
Example for twice daily *copy-only* (you still arrange lawful scan execution
separately):

```cron
15 8,20 * * * /usr/bin/python3 /opt/eurobonus/scripts/sync_awardflights.py /opt/awardflights/results.csv /mnt/ha-config/eurobonus/results.csv
```

Do not confuse copy polling with triggering a live SAS scan. This is a bridge
for independently produced files, **not** direct SAS account access.

## Trip details and comfort filters

Results expose **verified fields actually provided by each source**:
origin/destination, timestamps, awarded points, available seats, number of
connections, complete flight segments if present, layover airports and
minutes, plus cash taxes in the original currency when available.
The dedicated **Beste reiseforslag** sensor shows these attributes.

**Konfigurer → Reisetid og komfort** offers:
- Maximum layover: unlimited (default) / 2 / 3 / 5 / 8 hours
- Departure: any (default) / 00–06 / 06–12 / 12–18 / 18–24

Maximum connection time is only applied when the data source includes
transfer duration. An itinerary with an unreported connection length is
excluded when a strict maximum is chosen, **not estimated**. For round trips,
both legs must satisfy the time window. The flight's local clock is used as
provided; it is not guessed from UTC when the source lacks its timezone.

## Sources without open public award-data interfaces

As of 26 October 2026, we have **not confirmed an authorized machine API**
for Bonussøk or AwardFares which may be used by this HACS integration.
Both are useful external manual search services; neither should be scraped
behind sign-in pages or implemented via guessed internal endpoints. We can
add an approved connector if the service supplies API terms and credentials.
For now the external provider list intentionally contains only working
adapters, not decorative nonfunctional source options.

## Result quality and alerts

A matching flight is deduplicated across providers **only when** a positive
flight number, departure time, route, cabin, date and price agree. Different
observed prices are shown separately rather than inventing which is correct.
Provider-specific failures are recorded while the other source can succeed.
Alerts use persisted price history and do not resend existing identical
itineraries on each scan. All booking links require confirmation with SAS.


## Start the independent scanner from Home Assistant (v0.5.2)

With the upstream application installed, open **Configure → Ekstern
awardflights-skanner**, enter the private-IP `http://IP:4000` and press
**Start awardflights-søk** on the EuroBonus device. The button calls the
existing upstream `POST /api/scan` (manual action only, <=7 days and <=28
route-days). **Sjekk awardflights-status** reads upstream
`GET /api/scan/status`; neither button obtains or stores SAS secrets.

Upstream credentials must be configured in the original app and its port must
be protected behind your LAN/firewall. The original API has *no authentication*.
For the raw results, the scanner still writes `results.csv` on its own
machine; mount a secure share or use our validated atomic sync script.

There is no LICENSE file in the upstream GitHub repo as inspected on
26 October 2026; we do not copy or vendor any upstream code. A direct port
or modification of the upstream SAS clients would require a license/permission
review plus an explicit assessment of SAS access terms and data security.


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

