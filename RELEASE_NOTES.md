# EuroBonus HA v0.6.4 – SAS Award Finder som eneste kilde og komplett appstyring

- **Kun SAS Award Finder** brukes som kilde i Home Assistant-integrasjonen; gamle kildevalg blir ignorert.
- Nye, alltid tilgjengelige knapper på EuroBonus-enheten: **Start SAS Award Finder** og **Stopp SAS Award Finder**.
- Start og stopp bruker Home Assistant Supervisor sine dokumenterte `hassio.app_start` og `hassio.app_stop`-handlinger.
- Manuell start utløser ett avgrenset søk på de valgte rutene, også når daglig tidsplan er av. Manuell stopp stanser appen uten å slette lagrede seter.
- Flere reisesøk deler én tidsplan for den samme appen, slik at ulike søk ikke forsøker å starte og stoppe den samtidig.
- HACS sjekker at valgt app faktisk er SAS Award Finder før handlinger kan utføres.
- Innstillingene skrives uten passord til en delt JSON-fil og trer i kraft ved neste oppstart av scanner-appen.
- Poengfilteret forblir redigerbart i **Konfigurer → Poenggrense**. Det filtrerer estimater basert på SAS-pristabellen, **ikke live bonuspriser** og kan ikke garantere rabattseter under vanlig poengpris.
- Automatiske kjøreperioder er av som standard. Anbefalt testvindu: 02:00–04:00.
- Scanner-appens egen versjon er nå **0.2.3** og må oppdateres separat via Home Assistant → Apper.

**Gjenstår lokalt:** Full ende-til-ende-verifisering av automatisk skanning, appstyring og mobilvarsling på brukerens Home Assistant OS mini-PC. GitHub-tester kan ikke erstatte denne kontrollen.

- Endelig HACS v0.6.4 inkluderer første-skanning som stille varslingsreferanse, varsler bare ved nye observerte seter, samt manuell start/stopp fra Home Assistant og stabil daglig plan.
