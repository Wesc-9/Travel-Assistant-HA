# Official EuroBonus reference fares

The integration uses manually selected *fare category/region* values, never guessed airport-to-country mapping. Choosing the correct zone is the user's responsibility. Fare values checked against the official SAS pages on **26 October 2026**. The service can change them.

## SAS own bonus flights (ONE-WAY)

| Region group | Economy | Premium | Business |
|---|---:|---:|---:|
| Domestic Denmark, Norway or Sweden | 5,000 | 10,000 | n/a |
| Between Nordic+ destinations | 10,000 | n/a | 20,000 |
| Nordic+ to/from other Europe | 15,000 | n/a | 35,000 |
| Between other European destinations | 25,000 | n/a | 40,000 |
| To/from Asia or North America | 30,000 | 45,000 | 60,000 |

Source: https://www.sas.no/eurobonus/bonusreiser (SAS's chart, effective 1 December 2025).

Nordic+ includes Denmark, Estonia, Finland, Norway, Sweden, Germany, Latvia, Lithuania and Poland.

## Partner award fares

Partner chart publishes **ROUND-TRIP** fares. Per SAS rules, a one-way partner ticket costs **60% of the round-trip award rate**, not 50%. This integration always compares results per **one-way seat**, and displays the round-trip reference separately. Partner tables cover 9 regions in 4 cabins. Examples:

| Region | Economy return | Economy one way | Business return | Business one way |
|---|---:|---:|---:|---:|
| Europe – Europe | 40,000 | 24,000 | 80,000 | 48,000 |
| Europe – North America | 70,000 | 42,000 | 140,000 | 84,000 |
| Europe – Southeast Asia | 95,000 | 57,000 | 190,000 | 114,000 |
| Domestic Norway/Denmark/Sweden (eligible partner routes) | 20,000 | 12,000 | 40,000 | 24,000 |

Source: https://www.sas.no/eurobonus/poeng/bruke/partnerbonusreiser/

Some partner carriers (Air Europa, China Airlines, Vietnam Airlines) require *double points*. The static fare comparison does NOT currently apply carrier-specific surcharges or verify whether that operator serves the flight. Do not confuse a below-chart result with a bookable price or guaranteed discount.

**Taxes and fees** are extra. Partner booking fees are 250–950 NOK per passenger depending on ticket. Seat availability is limited; the anonymous Seats.aero MCP data may be cached or missing discounted departures. A zero-result scan is not proof of no award availability.

### Compare route prices responsibly

- Select either `SAS Bonus` or `Partner bonus` when adding a watch, and select the correct pricing route group or partner origin/destination zone.
- Keep `Official reference` to have the reference amount calculated for each cabin. If no official amount applies, the reference sensor is unknown rather than guessing.
- Choose `Custom reference` only if you deliberately want your own number (e.g. your target fare).
- Switch **Only below official standard** on to list only matches whose known price is strictly below the per-one-way reference. Alternatively press the **Search below standard** button to run a fresh scan and get a summary without hiding other normal results.
- The ordinary **deal ceiling** is separate: you can still set 8,000 points and use the cheaper-of-two filters independently.

**Important:** SAS's ordinary "Pay with points" options are not necessarily award inventory. A dynamically cheap points redemption (e.g. 7,000 or 8,000) will appear here only if the public data source actually reports it as a priced award result.

