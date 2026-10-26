# EuroBonus HA v0.4.4 – mobilvarsler og testknapp

- Nytt mobilvalg i et kort, valgfritt steg etter flyplassoppsettet. Viser bare registrerte Home Assistant Companion-tjenester på telefoner.
- Mobil kan også endres via **Konfigurer → Varsler**; ingen manuell tjenestekode kreves.
- Ny entitet/knapp **Send testvarsel**, som sender et ekte push-varsel uten å starte søk eller endre søkehistorikken.
- Ved nye, relevante bonusreiser sender integrasjonen nå varsler automatisk til valgt mobil. Tidligere treff fra samme søk varsles ikke på nytt for hver oppdatering.
- Prisfall fra en tidligere registrert reise kan også varsles. Maksimalt fem individuelle mobilvarsler per gjennomgang for å begrense spam.
- Trykk på varslingen (iOS/Android) eller «Åpne hos SAS» for å åpne en trygg, offisiell SAS-bestillingslenke. Har datakilden ingen flyspesifikk SAS-lenke, åpnes SAS sitt bonusreisesøk og dato/reise må velges der.
- Mobilnotifikasjoner bruker `url` for iOS og `clickAction` for Android. Eksterne lenker valideres før de brukes.
- Eksisterende Home Assistant-varsler, søkefiltre og prishistorikk beholdes.

**Merk:** Gratis Seats.aero MCP-data er ikke bekreftet mot reell SAS-bestilling. Lenker garanterer ikke ledighet eller pris. Test knappen etter HACS-oppdatering og omstart.
