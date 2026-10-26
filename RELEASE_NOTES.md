# EuroBonus HA v0.4.9 – faktisk fungerende MCP-format for bonusreiser

- Diagnostiserte det offentlige Seats.aero-MCP-endepunktet fra GitHub med anonym tilgang.
- Bekreftet at verktøyet `get_flights` er tilgjengelig og kan returnere SAS EuroBonus-seter i sin hurtigbuffer.
- Rettet søkepayload: `programs: ["eurobonus"]`, maksimalt 50 resultater, `min_seats`, og `max_stops: 2` for mellomlandinger.
- Rettet mottaksformat: leser nå `structuredContent.flights` og feltene `departs_at`, `remaining_seats`, `miles_price`, `flights`, `mileage_program` og `taxes`.
- Legger ved kildens opprinnelige skattestreng og advarsler uten å oppgi fremmed valuta som norske kroner.
- Reelle testsvar: **CPH → JFK** ga tre flygninger i et begrenset offentlig testkall, og resultatformatet er dekket av enhetstester. **TRD → ALC** ga ingen treff i den offentlige hurtigbufferen for den testede perioden, selv med mellomlandinger.
- Sensoren **Søkestatus**, statisk **Standardpris per enkeltreise** og knappen **Sjekk søk nå** fra v0.4.8 er beholdt.
- Varslingsfunksjonen med valgt mobil, testvarsel og varsling bare ved nye treff er beholdt.

**Viktig:** Mellomlagrede data er ikke sanntidsbekreftede SAS-bookinger. Ingen treff for én rute betyr ikke at SAS selv har null bonusseter. Bekreft poeng og reise hos SAS.
