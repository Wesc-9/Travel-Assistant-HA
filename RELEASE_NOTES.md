# EuroBonus HA v0.5.0 – flere kilder og bedre reiseforslag

- Nytt valg **«Begge – Seats.aero + awardflights CSV»** under Konfigurer → Datakilde.
- Søker begge kildene uavhengig. Én kilde kan feile mens den andre leverer, med separate status- og feilattributter.
- Sammenligner resultater og slår kun sammen *sikkert identifiserte* reiser med identisk dato, flygning, tidspunkt, reiseklasse og poengpris. Ulike priser beholdes, fremfor å påstå at en billigere pris er bekreftet.
- Ny **Beste reiseforslag**-sensor med faktiske flysegmenter, mellomlandingsflyplass, oppgitte ventetider, total reisetid, seter, poeng, originalt avgiftsformat og kilder – når informasjonen finnes.
- Ny innstillingsside **Reisetid og komfort** med valgfritt maksimalt 2/3/5/8 timers opphold per mellomlanding og avgangstid som natt/morgen/ettermiddag/kveld. Standard er ingen tidsbegrensning.
- Ved tur-retur gjelder tids- og komfortfiltrene separat for begge reiseretninger.
- Nytt uavhengig verktøy `scripts/sync_awardflights.py` som validerer og kopierer en eksport fra `ericmj/awardflights` atomisk inn i Home Assistant. Originalprosjektet er kreditert, og sesjonsinformasjon for SAS holdes utenfor HA.
- Oppdatert dokumentasjon for hvordan ekstern skanner og planlagt filsynchronisering kan settes opp.
- Filtre gjelder observerte **EuroBonus-bonusreiser**, ikke Cash+Points-billetter.
- Den eksisterende mobilvarslings- og Testvarsel-funksjonen videreføres.

**Begrensninger:** awardflights må installeres og kjøres separat med gyldig autorisert SAS-sesjon, og eksporten må kopieres eller synkroniseres. Bonussøk/AwardFares er ikke koblet til uten dokumentert, godkjent API. Alle priser og seter må verifiseres hos SAS før booking.
