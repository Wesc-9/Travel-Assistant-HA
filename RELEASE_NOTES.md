# EuroBonus HA v0.5.6 – Home Assistant OS-app for SAS Award Finder

- Lagt til et eget Home Assistant-app-repository i samme GitHub-repo: `repository.yaml` og `sas_finder/`.
- På **Home Assistant OS (amd64)** kan brukeren installere appen fra **Innstillinger → Apper**, uten å installere Docker manuelt. Appen bygger et lite oppstarts-wrapperlag over originalprosjektets offentlige GHCR-image, og inneholder ikke kopiert tredjepartskode.
- Innstillinger: avreiseflyplasser (TRD som standard), brukernavn/passord for den separate appen og konservative søkegrenser. Appen starter ikke hvis et unikt passord med minst 12 tegn mangler.
- Bakgrunnssøk er av inntil brukeren selv slår det på. En nettleserbasert SAS-skanner kjører separat, uten Home Assistant-/SAS-innlogging i EuroBonus HA.
- Skanneren bruker en delt Home Assistant-mappe `/share/eurobonus/sas_finder/` for SQLite-database, nettleserprofil og lokale data, uten å montere HA-konfigurasjonen med hemmeligheter.
- EuroBonus HA leser nå `/share/eurobonus/sas_finder/award_finder.db` automatisk; eksisterende manuelt monterte lokale database er fortsatt støttet.
- Den nye kilden kan testes alene eller sammen med Seats.aero via **Konfigurer → Datakilde**.

**Begrensninger:** Oppstrømsprogrammet er tredjepart uten angitt kildekodelisens og avhenger av SAS' nettsider/Chrome, som kan endre seg eller avvise søk. Det er ikke bekreftet at dette faktisk kan installeres og hente bonusseter på brukerens mini-PC. `amd64` er foreløpig eneste deklarerte arkitektur. Test lokale søk manuelt før automatisering.
