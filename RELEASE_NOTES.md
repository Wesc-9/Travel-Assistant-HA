# EuroBonus HA v0.5.7 – SAS Award Finder som eneste kilde

- **SAS Award Finder er nå den eneste aktive datakilden**. Tidligere Seats.aero-, awardflights CSV-, Bonussøk- og ekstern skanner-valg er fjernet fra brukergrensesnittet; gamle valg migreres uten å slette eksisterende søk eller historikk.
- **Styr appen fra HACS-integrasjonen:** Konfigurer → **SAS Award Finder – app og tidsplan**. Velg installert Home Assistant OS-app, aktiver daglig start/stopp, sett klokkeslett, oppdateringsintervaller og maks antall forespørsler.
- Alle ikke-hemmelige skannerinnstillinger (inkludert valgte flyplasser) sendes lokalt via `/share/eurobonus/scanner_settings.json`, som appen leser ved neste oppstart.
- Appens **passord på minst 12 tegn ligger fortsatt kun i Home Assistant OS-appens konfigurasjon** – HACS har ikke tilgang til å endre eller hente det.
- **Fikset visning av returnerende SAS-seter**: inkluderer nå både outbound/inbound-observasjoner lagret under samme flyplasspar. Søkeperioder på opptil 365 dager støttes, inkludert reisene brukeren fant i 2027.
- Poengfilteret gjelder **estimert poengpris fra pristabell**, ikke livepris fra SAS. Gamle tilbuds- og prisfallfiltre som ikke kan underbygges av SAS Award Finder, skjules.
- Nye observerte seter kan varsles på valgt mobil med tydelig merking av estimerte poeng. Første import varsler ikke alle eksisterende seter på nytt. Ingen falske prisfallsvarsler.
- Fjernet ikke-relevante eksterne skannerkontroller og redusert enhetssensorene til relevante lokale SAS Finder-resultater.
- HA OS-appen oppdatert til 0.2.1; HACS-integrasjonen oppdateres separat til 0.5.7.

**Etter oppdatering:** Oppdater HA OS-appen under Apper, HACS-integrasjonen i HACS og start Home Assistant på nytt. Gå til Konfigurer → SAS Award Finder – app og tidsplan; velg app og lagre. Endringer gjelder ved neste appstart. Følg med på appens Logg og trykk Sjekk søk nå for å bekrefte lokal datainnhenting.
