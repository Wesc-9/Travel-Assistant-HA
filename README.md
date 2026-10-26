# EuroBonus HA 🛫

**Unofficial Home Assistant integration for EuroBonus award-seat searches.**  
Status: **v0.1.0 experimental**. No SAS account, scraping, subscription, or Seats.aero Partner API key required.

The initial data source is the **public, anonymous Seats.aero MCP server** at `https://seats.aero/mcp`. Seats.aero documents public award-flight searches within 60 days, with an anonymous IP rate limit. This integration uses runtime MCP tool discovery to avoid hardcoding unofficial SAS API endpoints. It has **not yet been live-tested against the remote MCP server from Home Assistant**; providers can change their tool schemas and restrict clients.

## Install with HACS (custom repository)

1. HACS → three-dot menu → **Custom repositories**.
2. Paste `https://github.com/Wesc-9/Eurobonus_HA` and choose **Integration**.
3. Install **EuroBonus Award Search**, then restart Home Assistant.
4. Settings → Devices & services → Add integration → **EuroBonus Award Search**.
5. Configure IATA airports, cabin, passengers, optional fixed dates (YYYY-MM-DD), maximum points and refresh interval.
6. Add more integrations for additional routes. To edit a watch, use its **Configure** options.

If HACS cannot detect the integration yet, use the [manual installation](#manual-installation) until the repository is indexed.

### Manual installation

Copy `custom_components/eurobonus_ha/` into `<config>/custom_components/eurobonus_ha/` in Home Assistant and restart.

## What is included

- Multiple origins/destinations **when the public MCP tool exposes compatible parameters**.
- Rolling date search or a fixed date window, limited to 60 days; up to **7 days** if the current server tool supports only single-date searches.
- Economy, Premium Economy, Business or First; seat count and optional maximum points filters.
- A match-count sensor with details in the `flights` attribute (up to 15 results).
- A cheapest-points sensor, a last-successful-check sensor, and a binary availability sensor.
- New-match notifications after the first successful scan, persisted across restarts; HA event `eurobonus_ha_new_availability`.
- Poll interval of 6–48 hours, to avoid aggressive requests and respect anonymous usage limits.
- UI config/Options flow, no login credentials stored.
- Manual refresh using the `eurobonus_ha.search_now` action in Developer Tools → Actions, optionally passing an `entry_id`.

### Example push notification automation

Edit the notify service to match your phone, e.g. `notify.mobile_app_my_phone`.

```yaml
alias: EuroBonus - mobile notification for new seats
triggers:
  - trigger: event
    event_type: eurobonus_ha_new_availability
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "EuroBonus: new award seats"
      message: "{{ trigger.event.data.watch }}: {{ trigger.event.data.count }} new matches"
mode: queued
```

### Manually refresh a search

Developer Tools → Actions → `eurobonus_ha.search_now`:

```yaml
action: eurobonus_ha.search_now
```

Run this sparingly. The action respects the service endpoint but does not enforce the scheduled six-hour interval, and too many manual requests may hit Seats.aero's IP quota.

## Limitations and important notes

- This integration is **experimental**, not endorsed by SAS or Seats.aero. It has not been verified on a real Home Assistant instance.
- Anonymous MCP results are cached, **not a guarantee** of bookability. Check seats, points and fees on SAS before booking.
- Do not configure multiple integration instances with frequent polling across very broad dates; the shared IP can be rate-limited.
- A tool that does not expose sufficient route/date filters will cause a clear integration error rather than fabricated results.
- A tool returning plain text instead of structured JSON currently causes a clear error. This is deliberate; the integration never invents matches.
- No direct SAS scraping, no browser cookies, no credentials and **no live real-time SAS queries**.
- When a watched departure date passes, a fixed date-range watch becomes empty until edited.
- The first successful scan establishes a baseline and does not send a flood of historical notifications.
- '0 matches' only means the current provider data shows none for the configured filters, not that SAS has no seats.
- Existing matches with a changed points price are not treated as *new* matches.
- If an MCP tool supplies no seat counts, searches requiring multiple seats omit such results.

## Source and licensing

- [Seats.aero official MCP documentation](https://developers.seats.aero/reference/mcp-overview)
- [Seats.aero public MCP](https://seats.aero/mcp)
- [SAS EuroBonus](https://www.flysas.com/)

MIT license. Not affiliated with or endorsed by SAS, EuroBonus or Seats.aero.
