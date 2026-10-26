# EuroBonus HA v0.4.6 – poenggrense og flere destinasjoner

- **Trondheim → Alicante, SAS Economy:** viser automatisk ordinær referanse **15 000 poeng per person én vei** når riktig prisområde er kjent.
- Nytt kort poengsteg etter flyplassvalgene. Du kan velge en **egen maksimalpris** (for eksempel 10 000 poeng) eller 0 for ubegrenset søk, samt om søket bare skal vise reiser under standardpris.
- Viser standardprisen per valgt flyplasspar, også når flere destinasjoner er valgt.
- Støtter flere destinasjonsflyplasser i ett søk. Søkemotoren bruker dokumenterte lister når kilden støtter dem, ellers atskilte søk med en fast sikkerhetsgrense for antall API-kall.
- Retter at Seats.aero-søkeren var for streng på verktøynavn, feltkombinasjoner og lange datoperioder. Bruker riktig `sas`-kildeidentifikator.
- Bedre feilmelding dersom det offentlige MCP-endepunktet faktisk ikke tilbyr kompatible anonymt tilgjengelige søkeverktøy.
- Eksisterende søk kan endres via **Konfigurer → Poeng og lavprissøk**; ingen fjerning av tidligere innstillinger.

**Viktig:** Vi har testet logikken og konfigurasjonsskjemaene lokalt i GitHub, men kan ennå ikke bekrefte at det offentlige Seats.aero MCP tilbyr et fungerende, komplett søk for akkurat din rute. Offentlige cachedata er ikke sanntidsbekreftet bonusinventar.
