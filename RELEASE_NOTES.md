# EuroBonus HA v0.6.6 + SAS Finder HA OS-app v0.2.4

## Korrekte referansepriser og trygg håndtering av ukjent faktisk pris

- Én felles kilde for SAS sin gjeldende publiserte poengtabell (gyldig fra 1. desember 2025): EuroBonus HA beregner standardprisen per rute/reiseklasse og deler verdiene med SAS Finder-appen via `scanner_settings.json`. Eksempel TRD–ALC Economy: **15 000 poeng én vei**, ikke den tidligere gamle seed-verdien 16 000.
- Scannerens **/points**-side viser disse offisielle *referanseprisene*, ikke sitt opprinnelige tabellestimat. Ukjente kombinasjoner viser ukjent.
- Søk på maks/min poeng fungerer som et ønsket **budsjett**, men har ingen autoritativ kampanjepris. Tilgjengelige bonusseter **skjules ikke** bare fordi referanseprisen er over budsjettet. En faktisk pris må innhentes hos SAS før treffet kan godkjennes som innenfor budsjettet.
- Ny sensor **Seter med ukjent faktisk poengpris**; sensoren **Laveste bekreftede poengpris** viser ukjent uten faktisk billettpristilbud.
- Nye-seter-varsler beholdes og merkes med at faktisk billettpris ikke er kjent. Estimerte prisendringer kan **ikke** sendes som ekte prisfallsvarsler.
- Flere eksisterende HACS-søk deler offisiell pristabell og skannerkontroll. Passord forblir i Home Assistant OS-appens konfigurasjon.
- Scanner-appen v0.2.4 inkluderer `fare_catalog.py` i wrapper-Docker-imaget. Originalt SAS Award Finder-prosjekt distribueres ikke på nytt som kildekode av dette repoet.

## Viktig begrensning

SAS sitt award-finder-feed inneholder setetilgjengelighet, men ikke faktisk poengpris, reiseavgifter eller billettype. Derfor kan ingen av dagens filtre bevise at en TRD–ALC-reise koster 8 000 poeng. Vi har rettet prisvisning og søkesikkerhet, **ikke bygget et fungerende live tilbudspris-API**. Et slikt API krever godkjent tilgang og egen verifisering av faktiske pristilbud.

Etter oppdatering av **begge** Home Assistant-komponenter må den faktiske funksjonen testes på brukerens mini-PC.

**Utgivelse:** v0.6.6 er korrekt samlet HACS-tag. v0.6.5 ble tagget før alle kildefilene og scanner-testene var ferdig publisert; bruk v0.6.6 eller nyere.
