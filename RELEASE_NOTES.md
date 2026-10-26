# EuroBonus HA v0.5.1 – flere søkekilder, komfort og trygge varsler

- Kombiner Seats.aero sitt offentlige MCP-søk med eksisterende `awardflights` CSV-import via **Konfigurer → Datakilde → Begge**.
- Et teknisk problem med én kilde blokkerer ikke resultatene fra den andre. Status og feilmeldinger vises i sensorattributtene.
- Ny **Beste reiseforslag**-sensor med dokumenterte flysegmenter, mellomlandingsflyplass, ventetid, avgang/ankomst, samlet reisetid, poeng, seter, originalt skatteformat og kildeinformasjon.
- Valgfrie komfortfiltre under **Konfigurer → Reisetid og komfort**: maks 2/3/5/8 timers mellomlanding og natt/morgen/ettermiddag/kveld for avgang. Hver retning kontrolleres separat.
- Selvstendig filsynkroniseringsskript som trygt kopierer `awardflights/results.csv` atomisk til Home Assistant når originalprogrammet har produsert en eksport.
- **Viktig retting fra v0.5.0:** Ulike poengpriser fra forskjellige kilder på samme identifiserte flygning gir ikke falske varsel om nye reiser eller prisfall. De uenige prisene beholdes synlige.
- Eksisterende mobilvalg og **Send testvarsel** er bevart. Alle kilder er uoffisielle/mellomlagrede, og bestilling må verifiseres hos SAS.

**Dette krever separat oppsett:** Originalprogrammet `ericmj/awardflights` må kjøre på egen maskin med godkjent SAS-sesjon og levere eksportfilen til Home Assistant. EuroBonus HA lagrer ikke sesjonen og kjører ikke SAS-skanneren selv. Bonussøk og AwardFares krever en avtalt og dokumentert integrasjon før de kan tilbys som kilder.

**Oppdatering:** Installer v0.5.1 fra HACS, start Home Assistant på nytt, velg eventuelt **Begge** under Datakilde.
