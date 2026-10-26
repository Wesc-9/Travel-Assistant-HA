# EuroBonus HA v0.5.2 – styr original awardflights direkte fra Home Assistant

- Undersøkt `ericmj/awardflights` og bekreftet at originalprogrammet allerede har API for `POST /api/scan` og `GET /api/scan/status`.
- Egen side **Konfigurer → Ekstern awardflights-skanner** for lokal IP-adresse og port til en separat installert awardflights-instans.
- Nye entiteter **Start awardflights-søk**, **Sjekk awardflights-status** og **Ekstern awardflights – status**.
- Søk startes eksplisitt av brukeren. Automatisk oppdatering av EuroBonus HA utløser **ikke** nye skann mot SAS.
- Konservativ grense: maks sju reisedager, maks 28 rutekombinasjoner × dager, én samtidig forespørsel, 14 dagers hoppe-/bufferinnstilling i originalskanneren.
- Sikkerhetskrav: kun lokal/privat IP med port, aldri vilkårlige nettsteder; HTTP-videresending avvises. Originalt `awardflights`-API mangler selv autentisering, så skanneren må skjermes fra internett.
- Ingen kopiering av originalkode, ingen SAS-cookies eller passord inne i Home Assistant; full kreditering til `ericmj/awardflights`.
- Eksisterende kombinert søk, komfortfiltre, varsler og atomisk synkronisering av originalprogrammenes CSV-eksport videreføres.

**Viktig:** Skanneren må installeres og konfigureres separat med autorisert SAS-sesjon, og resultatfilen må være tilgjengelig i Home Assistant. Programmet har ingen lisensfil funnet 26.10.2026, og ingen kode er kopiert. Testing er mot simulert lokal API, ikke brukerens SAS-konto eller Home Assistant-installasjon.
