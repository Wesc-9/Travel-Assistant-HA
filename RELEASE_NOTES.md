# EuroBonus HA v0.4.10 – mellomlandinger

- Velg **kun direkte**, **maks én mellomlanding** eller **maks to mellomlandinger** både ved registrering og via Konfigurer → Reise og flyplasser.
- Nye søk bruker maks én mellomlanding som standard. Eksisterende søk kan endres i Konfigurer.
- Seats.aero-søk sender den valgte begrensningen som `max_stops` og filtrerer mottatte reiseforslag mot samme grense.
- Importerte `awardflights` CSV-filer kan nå filtreres etter mellomlandinger når eksporten inneholder kolonnen `stops`.
- Tur-retur holder orden på antall mellomlandinger separat for utreise og hjemreise.
- Fem nye offline enhetstester og utvidet Home Assistant-oppsettstest bekrefter dette.

**Viktig:** Et treff er ikke nødvendigvis én gjennomgående bonusbillett. Sammenkobling av separate billetter eller SAS-tilslutningsfly må verifiseres med SAS. Kildens cache kan fortsatt mangle Trondheim–Alicante.
