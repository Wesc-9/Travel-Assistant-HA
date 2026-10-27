# EuroBonus HA v0.6.2 – bare SAS Award Finder

- **Globale tidsplaner:** Én felles appstyring for alle opprettede EuroBonus-søk. HACS overstyrer ikke innstillinger i en allerede fungerende skanner før appen er valgt.
- **Én datakilde:** SAS Award Finder. Seats.aero, awardflights CSV og eksterne søkekilder brukes ikke lenger av Home Assistant-integrasjonen. Eksisterende valg migreres i minnet; ruter, poengfilter og mobilvalg bevares.
- Ny HACS-side **SAS Award Finder – skanner og tidsstyring**. Velg den installerte Home Assistant OS-appen med Home Assistant sin egen appvelger, og angi ønsket nattlig kjørevindu, nettverksoppdateringer, overvåkingsintervall og daglig forespørselsbudsjett.
- HACS deler **ikke-hemmelige** scannerinnstillinger via `/share/eurobonus/scanner_settings.json`. Appens passord forblir i Supervisor. Endringene brukes ved neste appstart.
- Automatisk appstyring er av som standard. Når det er aktivert, bruker integrasjonen Home Assistants egne `hassio.app_start` og `hassio.app_stop`-handlinger. Containeren skal være helt stoppet utenfor valgt tidsvindu.
- **Tur-retur rettet:** SAS Award Finder lagrer begge flyretningene under ruten som ble skannet. EuroBonus HA skiller nå korrekt mellom `outbound` og `inbound`, og vender faktisk reiseretning før sammenkobling av ut- og hjemreise.
- HACS-søk kan nå gå **365 dager frem**, slik at blant annet mars–mai 2027 kan vises.
- Gamle kildesensorer, skanneknapper og tilbudssensorer er fjernet fra aktive entiteter. Beholdt: søketreff, estimert poengpris, beste reise, søkestatus, sist kontrollert, samlet beregning og testvarsel.
- Beregnet poengsum merkes som **estimat**, ikke en verifisert pris. Unngår falske prisfall/rabattvarsler på grunnlag av kun observerte SAS-bonusseter.
- Krever den separate Home Assistant OS-appen oppdatert til **0.2.1**. HACS-integrasjonen er **0.6.2**.

**Ingen endring i SAS-innlogging:** Integrasjonen lagrer ikke SAS-login, app-passord eller private tokens. HACS installerer ikke selve appen. Søke- og tidsstyringsfunksjonene må fortsatt prøves på brukerens egen Home Assistant OS-installasjon.

- v0.6.2: Samlet start/stoppstyring for flere søk, ekstra sjekk av at valgt app faktisk er SAS Award Finder, og tydelig feilhåndtering dersom Supervisor ikke starter/stopper appen.
