# EuroBonus HA 🛫

**Unofficial Home Assistant integration for EuroBonus award-seat searches.**  
Status: **v0.3.0 experimental**. No SAS account, scraping, subscription, or Seats.aero Partner API key required.

The initial data source is the **public, anonymous Seats.aero MCP server** at `https://seats.aero/mcp`. Seats.aero documents public award-flight searches within 60 days, with an anonymous IP rate limit. This integration uses runtime MCP tool discovery to avoid hardcoding unofficial SAS API endpoints. It has **not yet been live-tested against the remote MCP server from Home Assistant**; providers can change their tool schemas and restrict clients.

## Install directly in Home Assistant

[![Open in HACS / Installer i Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wesc-9&repository=Eurobonus_HA&category=integration)

The button opens this repository in HACS in **your own Home Assistant**. You must have HACS installed. Confirm the download, restart Home Assistant, and add **EuroBonus Award Search** in Settings → Devices & services.

## Søk under SAS' standardpoengpris

**SAS og partnerflyselskaper har forskjellige pristabeller.** Ved oppsett velger
du pristabell og riktig område/region manuelt. Integrasjonen gjetter aldri
region fra flyplasskoden.

Home Assistant viser standardprisen i sensoren **Standardpris per enkeltreise**.
For en Economy-bonusreise med SAS fra Norden+ til øvrige Europa er denne
**15 000 poeng én vei**. For partnerbonus mellom regionene Europa og Europa
er standarden **40 000 poeng tur-retur, eller 24 000 poeng én vei** (60 %).

**Slik finner du reiser under standard:**

1. Trykk **Finn reiser under standard** (en knapp-entitet på EuroBonus-enheten).
   Det kjøres et manuelt søk. Treff der den rapporterte poengprisen er
   *strengt lavere* enn riktig standardpris presenteres i en varsling i
   Home Assistant; også hvis de er over en separat 8 000-poenggrense.
2. Slå på **Vis bare flygninger under standardprisen** i integrasjonsvalgene
   for å skjule alle andre treff i den vanlige trefflisten. Sensoren **Reiser
   under standard** telles fra søket uavhengig av lavprisgrensen.

Sensoren **Standardpris per enkeltreise** inneholder også alle offisielle
referansepriser i attributtene for Economy, Premium, Business og First,
der SAS har publisert en pris. Velg **Egen sammenligningspris** dersom
referansebeløpet skal overstyres manuelt.

Hele pristabellen, regionale begrensninger og lenker til offisielle
SAS-kilder: [Poengpriser og sammenligningsregler](docs/standard_pricing.md).

*Obs:* Sammenligningsbeløpet er et referansetall, ikke et løfte om en
rabattpris eller en garanti for bestilling. Data fra gratis Seats.aero MCP
er mellomlagret, og kan mangle spesielt rimelige «Betal med poeng»-tilbud
som ikke inngår i bonusinventaret. Skatter, gebyrer, eventuelle partnerpriser
med dobbel poengkostnad og vouchere tas ikke automatisk med.

## Low-points deal finder

Create a search for an origin, destination, cabin and a flexible or fixed date range. Configure:

- **Minimum points** (0 = no lower limit).
- **Maximum points** (0 = no upper limit). Set **8,000** to see only award fares at or below 8,000 points, if the provider reports a numeric fare.
- **Deal price ceiling** (default **8,000**): highlight results at or under this price.
- **Comparison price** (default **15,000**): calculate the number and percentage of points saved. This is a **user-selected reference**, not a claim that every route should cost 15,000.
- **Only show deals** to hide flights above your configured deal ceiling.
- **Notify only about deals** to avoid notifications for regular-price results. Notifications also trigger if a previously seen flight falls to your deal price ceiling.

Example: An 8,000-point flight compared with 15,000 saves 7,000 points (**46.7%**); a 7,000-point flight saves 8,000 (**53.3%**). SAS lists 15,000 points for some **one-way Economy travel between Nordic+ and Europe**, but prices depend on route and cabin. Fees and taxes are not included in the points comparison.

You will see a **Deal matches** count, **Cheapest deal** and **Best saving (%)** sensors. A 0-match result does not guarantee that SAS has no such seats: public data is cached and the provider may not publish all fares, especially discounted ones.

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
- Economy, Premium Economy, Business or First; seat count, minimum and maximum points, deal threshold, reference fare, and discounted-only filters.
- A match-count sensor with details in the `flights` attribute (up to 15 results).
- A cheapest-points sensor, deal count, cheapest deal, best percentage saving, last-successful-check sensor, and a binary availability sensor.
- A standard points sensor, below-standard count and a Home Assistant button for running a below-standard search independently of the 8,000-point deal filter.
- New-match and qualifying price-drop notifications after the first successful scan, persisted across restarts; HA events `eurobonus_ha_new_availability` and `eurobonus_ha_deal_found`.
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
- A drop in the recorded points price is treated as a new deal only if the price is at or below your selected deal ceiling. Existing flights with unknown prices cannot generate price-drop alerts.
- If an MCP tool supplies no seat counts, searches requiring multiple seats omit such results.

## Source and licensing

- [Seats.aero official MCP documentation](https://developers.seats.aero/reference/mcp-overview)
- [Seats.aero public MCP](https://seats.aero/mcp)
- [SAS EuroBonus](https://www.flysas.com/)

MIT license. Not affiliated with or endorsed by SAS, EuroBonus or Seats.aero.
