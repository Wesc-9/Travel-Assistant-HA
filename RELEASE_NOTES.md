# EuroBonus HA v0.4.5 – mobilvarsler og robust oppstart

- Velg en allerede registrert Home Assistant Companion-mobil under oppsett eller **Konfigurer → Varsler**.
- Nytt **Send testvarsel**-knapp under enheten i Home Assistant. Testen kjører ikke flysøk og endrer ikke historikk.
- En mobilvarsling sendes bare ved ny bonusreise som oppfyller søkefiltrene, eller ved registrert poengprisfall. Den samme reisen sendes ikke på nytt på hver oppdatering.
- Trykk varselet eller handlingsknappen **Åpne hos SAS** på iOS og Android. Gyldig, original SAS-bestillingslenke prioriteres hvis tilgjengelig; ellers åpnes offisielt SAS bonusreisesøk, og reisedetaljer må velges der.
- Varsler begrenses til fem per skanning for å unngå varslingsstormer; øvrige resultater vises i sensorene.
- Viktig robusthetsretting: **integrasjonen og testknappen lastes selv om Seats.aero/CSV-søket feiler**. Søkesensorene vises utilgjengelige til kilden lykkes, og søk prøves igjen automatisk.

**Datakilden er fortsatt eksperimentell.** Ledighet, poengpris og eventuelle avgifter må bekreftes hos SAS.
