# EuroBonus HA v0.5.4 – Bonussøk til sammenligning

- En ny **Sammenlign hos Bonussøk**-knapp vises på EuroBonus-enheten.
- Knappen oppretter et Home Assistant-varsel med lenke til den offisielle Bonussøk-SAS-søkesiden og de samme kriteriene som i ditt registrerte søk: rute (inkludert flere destinasjoner), datoer, reiseklasse, seteantall, reisetype, poenggrense og mellomlandinger.
- Du kan sammenligne Trondheim–Alicante på Bonussøk og Seats.aero uten å endre den eksisterende integrasjonen.
- Eksisterende automatiske kilder, søk, mobildeling og prisvarslingsregler beholdes.
- Bonussøk er en **manuell** tredjekilde: det finnes ikke et dokumentert åpent API for vanlige SAS-flygninger, og Bonussøks MCP krever innlogging og dekker hovedsakelig partnerreiser. Resultater hentes ikke automatisk og utløser ikke mobilvarsler.
- Regresjonstester verifiserer rutevalg, filtrene, varselinnhold og at lenken ikke er et oppdiktet dyplenkeformat.

Bekreft alltid poengpris og ledighet hos SAS.
