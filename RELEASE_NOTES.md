# EuroBonus HA v0.4.7 – mobilvarsling under registrering

- Registreringsflyten har nå et tydelig valg **«Aktiver mobilvarsler for nye treff»** (av som standard).
- Samme registreringsside lar brukeren velge en eksisterende Home Assistant Companion-telefon fra en dynamisk nedtrekksliste.
- Hvis mobilvarsler er på, må en registrert telefon velges. Uten registrert telefon kan man fortsatt fullføre med varsler av.
- Eksisterende **«Send testvarsel»**-knapp beholdes blant EuroBonus-enhetens entiteter og fungerer også ved manglende flysøksdata.
- Mobile push-varsel fortsetter å gjelde bare nye aktuelle treff og registrerte poengprisfall, ikke hver oppdatering av alle eksisterende reiser.
- Alle valgte destinasjoner søkes som **ett separat søk per flyplasspar**. Dermed støttes flere «Til»-flyplasser selv når datakilden mangler søk med flyplassliste. Maks 100 fjernkall per skanning for å beskytte tjenesten.

**Merk:** Offentlig Seats.aero MCP kan fortsatt mangle egnet anonymt bonusreiseverktøy. Denne versjonen er testet med simulerte provider-svar og Home Assistant sitt oppsettskjema, ikke med garantert live-tilgjengelighet.
