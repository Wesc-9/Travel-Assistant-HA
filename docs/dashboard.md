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

Fra 1.0.7: velg Travel Assistant i kortvelgeren og velg reisesøket i den visuelle editoren. Entiteter kobles via integrasjonens metadata, ikke navnegjetting. Gamle YAML-oppsett virker fortsatt. Ressursen må fremdeles registreres én gang. Administrator kan pause/aktivere søket og endre budsjett/prisfall direkte fra kortet. Øvrige filtre redigeres i integrasjonen.

Administrator kan åpne Lagringsinnstillinger direkte i kortet. Kortere oppbevaring må bekreftes, og kan medføre permanent tap av eldre detaljer. Prishistorikk → Eksporter CSV lagrer de observerte dags-/ukeminimum for valgt periode i nettleseren.

## Felles oversikt (1.0.17)
Bruk samme JS-ressurs som det individuelle kortet. Legg til manuelt kort:

```yaml
type: custom:travel-assistant-overview
```

Kortet finner komplette Travel Assistant-sensorgrupper som er synlige for brukeren. Åpne enkeltvarselet, eller bruk pause/duplisering/test mobil som administrator. Duplikater opprettes pauset. Sletting og full konfigurasjon gjøres via HA-integrasjonsoppføringene. Felles API-tall er siste rapporterte maksimum på synlige Restplass-statuser, ikke en sum. Ingen automatisk installasjon av Lovelace-ressursen.

Fra 1.0.20: bruk ressurs `/travel_assistant/travel-assistant-card.js?v=1.0.20` (oppdater eksisterende ressurs, ikke legg til dobbelt). Kortet viser opptil 25 treff og egen fane for budsjett. Bagasjereserve ved pakker er et eget estimat, ikke verifisert tillegg. Alle faktiske priser må kontrolleres på arrangørens side.
