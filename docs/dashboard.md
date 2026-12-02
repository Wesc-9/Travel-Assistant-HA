# Travel Assistant-dashboard
Det innebygde Lovelace-kortet er tilgjengelig når integrasjonen er lastet. I Home Assistant: Innstillinger → Dashboards → Ressurser (avansert modus kan være nødvendig) → Legg til ressurs. URL: /travel_assistant/travel-assistant-card.js. Type: JavaScript-modul. Oppdater nettleseren. Bruk et manuelt kort med følgende eksempel; bytt samtlige entity-IDer til de faktiske sensorene/knappen for **samme** reisesøk.

```yaml
type: custom:travel-assistant-card
title: Egypt
entity: sensor.egypt_lowest_price
budget_entity: sensor.egypt_total_budget
favorites_entity: sensor.egypt_favorite_hotels
status_entity: sensor.egypt_search_status
refresh_entity: button.egypt_search_now
```

Kortet viser siste observerte totalpris, budsjett, hotellbilder, datoer, turoperatør, bestillingslenke, treff og favoritter. Knappene Søk nå og Lagre/Fjern utfører faktiske HA-tjenester. Favorittene lagres per søk og har kun aktuell pris når de finnes blant siste returnerte treff. For uavhengig prisovervåking av et bestemt hotell, opprett et nytt reisesøk med hotellnavnet. Kortet utvider ikke søkevolumet automatisk. Endre øvrige kriterier via Administrer reisesøk. Kortet har ikke en visuell konfigurasjonseditor ennå.

Prishistorikk: legg til et standard History graph-kort med laveste pris og budsjett. Recorder må være aktivert. Kortets egen UI er ikke testet i en kjørende HA-instans.
