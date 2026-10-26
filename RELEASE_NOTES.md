# EuroBonus HA v0.4.8 – synlig søkestatus og rettet bonusprogram

- **Feil rettet:** Integrasjonen brukte tidligere kildenavnet `sas`; Seats.aero oppgir **`eurobonus`** som riktig identifikator. Dette er nå korrigert.
- Ny sensor **Søkestatus** som er synlig selv når flysøket mislykkes. Den viser en konkret feilkategori samt råd og feilmelding i attributtene.
- Ny knapp **Sjekk søk nå** blant enhetens kontroller. Starter en manuell oppdatering og lager et Home Assistant-varsel som forklarer hva som lyktes eller hvorfor søket ikke kan gjennomføres.
- **Standardpris per enkeltreise** er nå tilgjengelig også uten søkedata, blant annet 15 000 poeng for TRD–ALC Economy. Ved flere valgte destinasjoner vises individuelle referanser i sensorattributtene.
- Feil mot Seats.aero gir ikke falske nulltreff. Varslingsfunksjonen for nye bonusreiser og testknappen for mobilen beholdes.
- Bedre dokumentasjon av offentlige Seats.aero-MCP-begrensninger og manuell `awardflights` CSV-import som alternativ.

**Viktig:** Seats.aero oppgir at SAS EuroBonus spores, men offentlig MCP-støtte for automatisk Home Assistant-søk er ikke bekreftet med et reelt søk. At integrasjonen kan lastes og at enhetstestene er grønne, beviser ikke at den eksterne datakilden fungerer.
