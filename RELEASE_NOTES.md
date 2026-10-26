# EuroBonus HA v0.4.2 – rettet konfigurasjonsfeil

- Rettet importfeilen som gjorde at Home Assistant viste **«Konfigurasjonsflyt kunne ikke lastes inn: Invalid handler specified»**.
- Endret datohjelpebibliotek fra `homeassistant.helpers.dt` til `homeassistant.util.dt`.
- Kjørte og bestod en ny faktisk oppstartstest av EuroBonus-konfigurasjonsskjemaet mot **Home Assistant 2026.10.3**.
- La inn den samme testen som et nødvendig kvalitetssteg før automatisk publisering av senere HACS-releaser.
- Bevarer valgt EuroBonus HA-logo og funksjonene fra v0.4.1.

## Oppdatering
Oppdater fra HACS til `v0.4.2`, start Home Assistant på nytt og forsøk å legge til «EuroBonus Award Search» under Innstillinger → Enheter og tjenester. Du trenger ikke slette integrasjonen først.

Datakilden Seats.aero MCP er fortsatt eksperimentell; ekte søk mot SAS er ikke bekreftet i brukerens Home Assistant.
