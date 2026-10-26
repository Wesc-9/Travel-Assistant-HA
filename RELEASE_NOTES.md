# EuroBonus HA v0.5.3 – stabilisering av eksterne søk og varslingskvalitet

- **Riktige tur-retur-ruter:** Originalprogrammet `awardflights` danner automatisk alle kombinasjoner av avreise- og destinasjonslister. Vi sender derfor nå kun **ett faktisk flyplasspar per jobb**, for eksempel TRD → ALC og ALC → TRD, aldri TRD → TRD, ALC → ALC eller utilsiktede krysskombinasjoner.
- **Hele søkeperioden beholdes:** Valgte 7, 14, 30 eller 60 reisedager deles inn i maksimalt 7-dagersjobber. Ingen datoer skjules eller avkortes uten forklaring. Hver deljobb startes **manuelt** ved trykk på «Start awardflights-søk», og nye SAS-forespørsler starter ikke automatisk.
- **Lagrer søkekø:** Antall planlagte og gjennomførte jobber, siste rute og fremdrift lagres slik at en Home Assistant-omstart ikke mister søkekøen.
- **Beskyttelse mot overskriving:** Hvis forrige søk fant reiser, krever knappen at oppdatert `results.csv` er synkronisert til Home Assistant før neste søk kan starte. Maks 200 planlagte deljobber, én samtidig skanning, og venting hvis originalskanneren fortsatt kjører.
- **Gamle eksportdata ignoreres:** `awardflights`-filer som er eldre enn **48 timer**, og enkeltreiser med eldre kildetidsstempel, behandles ikke som fersk tilgjengelighet. Filer med fremtidige tidsstempler avvises. Eldre reiser som beholdes i en ellers ny CSV-fil filtreres bort.
- **Ingen falske mobilvarsler:** Eksporter uten et verifiserbart tidsstempel kan vises med merking «uverified», men de får ikke lov å utløse nye treff eller prisfallsvarsler. Kopieringsverktøyet beholder originalfilens endringstid slik at kopiering ikke gjør gamle data «nye».
- **Bedre sikkerhet:** Bare eksplisitt tillatte lokale IP-områder (RFC1918, loopback, IPv6 ULA) kan brukes som skanneradresse. Ingen videresending til andre domener; SAS-sesjonsdata håndteres fortsatt utelukkende av originalprogrammet.
- **Bedre visning:** Statussensoren viser fremdrift i den manuelle jobbkøen og beste reiseforslag viser kildetidsstempel og datakvalitet.
- **Tester:** Utvidede regresjonstester for tur-retur, søkeperioder, gamle CSV-er, filsynkronisering, datakvalitet og skanner-API. I tillegg kjøres en faktisk oppsett-/knappetest mot Home Assistant 2026.10.3 før publisering.

**Viktig:** Skanneren `ericmj/awardflights` må fortsatt installeres separat med autorisert SAS-sesjon og beskyttes på betrodd lokalnett. Resultatfilen må kopieres/mountes/synkroniseres etter hver skannejobb som ga treff, før neste jobb kjøres. Ingen faktisk SAS-bestilling er bekreftet; alle funn krever bekreftelse hos SAS.
