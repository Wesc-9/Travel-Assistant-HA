# Travel Assistant HA

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wesc-9&repository=Travel-Assistant-HA&category=integration)

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant)

**Version 1.0.25 – development** · Home Assistant custom integration · Norsk / English

Overvåk reisepriser fra Norge, kombiner reisefiltre, sett egne prisgrenser og bygg opp lokal prishistorikk. Ingen separat Home Assistant-app eller obligatorisk betalt API.

> Repositoryet er offentlig. 1.0.10 er en testutgivelse for første installasjon gjennom HACS, ikke en ferdig godkjent produksjonsversjon. Velg aldri gamle EuroBonus-releases. Før installasjon anbefales sikkerhetskopi. Live HA-testing gjenstår.

## Installasjon med HACS

1. Installer HACS hvis du ikke har det: https://hacs.dev/docs/use/
2. Trykk **Open in HACS** øverst på denne siden. Velg din Home Assistant-instans og bekreft.
3. Oppdater repositoryinformasjonen i HACS. Velg **v1.0.10** når utgivelsen er publisert, eller `main` for utviklingsversjonen. Ikke velg gamle EuroBonus-versjoner. Hvis HACS fortsatt viser EuroBonus Award Search, avbryt, fjern den gamle HACS-oppføringen og legg til dette repositoryet på nytt. Ta backup først; gammel EuroBonus-konfigurasjon migreres ikke.
4. Start Home Assistant på nytt.
5. Trykk **Add integration** øverst, eller velg Innstillinger → Enheter og tjenester → Legg til integrasjon → Travel Assistant.

Alternativt: HACS → menyen med tre prikker → Custom repositories → `https://github.com/Wesc-9/Travel-Assistant-HA` → Integration.

### Manuell installasjon for testing

Last ned kildekoden fra GitHub. Kopier hele `custom_components/travel_assistant/` (inkludert frontend og oversettelser) til `<HA config>/custom_components/travel_assistant/`. Start HA på nytt. Legg til integrasjonen. Ikke erstatt Home Assistants config-mappe eller slett prisdatabasen ved oppdatering.

## Reisesøk

- Pakkereiser fra Restplass.no: flere avreiseflyplasser, land og reisemål; hotellnavn, stjerner, gjestevurdering, fasiliteter, måltider og temperatur.
- Faste datoer, eksakt utreise/retur, rullerende avreisevindu og fleksibelt antall netter.
- Prisgrense totalt, per person eller per natt (pakker); valgfritt prisfallvarsel, flere mobilmottakere og fersk API-kontroll før varsling.
- Daglig markedsovervåking uten varsler, egne favoritthotellvarsler og felles begrenset forespørselskø.
- Opptil 12 rute-/reisemålkombinasjoner; 1–3 sider per pakkereiserute, maks 24 forespørsler per søk. Dekning avhenger av API-treffene.
- Fly tur-retur med bagasjefiltre er implementert som en eksperimentell adapter, men positive live-treff er ikke verifisert. Kun hotell: eksperimentell Google Hotels-adapter via egen SerpApi-nøkkel; se [datakilder](docs/providers.md).

Eksempel: OSL, TRD → EG → 10–14 netter → minimum fem stjerner → basseng → all inclusive → to voksne → 25 000 kr totalt. Opprett ett reisesøk per integrasjonsoppføring. Alle filtre endres i integrasjonens konfigurasjon.

## Dashboard og historikk

Følg [dashboardoppsettet](docs/dashboard.md). Registrer JavaScript-ressursen én gang; velg deretter reisesøk i den visuelle editoren. Kortet viser tilbud, prisutvikling, favoritter, søkestatus, prisgrenser og lagringsinnstillinger.

Felles lokal SQLite-database: `travel_assistant_prices.sqlite3` i HA sin config-mappe. Standard sju dager med prisendringer, ett år med dagspriser og fem år med ukedata; favoritter kan beholde dagsdata i fem år. Ingen fiktiv tilbakefylling av historikk. CSV-eksport tilgjengelig.

Prisene er observerte API-priser, ikke en garanti ved bestilling. Ukjent bagasje og obligatoriske tillegg skal ikke presenteres som inkludert. Felles API-grenser er lokale sikkerhetsgrenser, ikke bekreftede leverandørkvoter.

## Testing og versjoner

- [GitHub Actions](https://github.com/Wesc-9/Travel-Assistant-HA/actions) – enhetstester, frontend-syntaks, hassfest og HACS-validering.
- [Versjonshistorikk](docs/development-history.md).
- [Utgivelser](https://github.com/Wesc-9/Travel-Assistant-HA/releases) – 1.0.10 er klargjort for testutgivelse. Ingen offisiell HACS-kataloggodkjenning ennå.
- [Utgivelsessjekkliste](docs/release.md).

Datakilde: [Restplass.no API](https://www.restplass.no/api).

HotelMonitor: handlingen `travel_assistant.hotel_destination_reference` henter historiske reisemålsreferanser i GBP. Se [datakilder](docs/providers.md).

Hotellsøk i 1.0.9: søk etter bestemt hotell (valgfritt eksakt navn), by eller nær et referansested. Ved nærhetssøk velges et punkt på HA-kartet og radius 0,5–50 km via slider. Avstanden beregnes fra hotellkoordinater i luftlinje; manglende GPS utelates. Søkets by/referansenavn brukes i leverandørens tekstsøk, ikke en garantert uttømmende geografisk indeks. Se [datakilder](docs/providers.md).

### 1.0.11 – Flyplass- og landvalg
Søkbare flervalg med flyplassnavn og IATA, samt manuelle koder. Avreiseland inkluderer alle katalogflyplasser i landet og eventuelle ekstra valgte enkeltflyplasser. Norge inkluderer 46 flyplasser med rutetrafikk i OurAirports-listen og Værøy helikopterplass (47 valg). Øvrige land har et kuratert utvalg. Reiseland for pakkereiser bruker leverandørens landfilter; for fly utvides land til katalogflyplasser. Store landvalg: maks 600 kombinasjoner inkl. sider, 24 forespørsler per ordinær kjøring, rullerende startpunkt, delvis status og eksisterende felles API-kvote. Samlet søkeminimum arkiveres bare ved fullstendig enkeltkjøring, enkeltpriser også ved delvise søk. Rotasjon er i minnet og nullstilles ved omstart. Ingen garanti for API-dekning, spesielt små flyplasser. Hotell alene bruker fortsatt tekstbasert by/land. Ingen HA-live-test verifisert.

### 1.0.12 – Hybrid Norge-søk
Velg Norge under avreiseland for brede Restplass-søk uten avreiseflyplass (pakker og fly). Én bred førsteside per reiseland/destinasjonskombinasjon, opptil 12 brede kall per kjøring. Enkelte eksplisitt valgte avreiseflyplasser prioriteres med opptil to kall, deretter roterer øvrige flyplass-/sidekombinasjoner med opptil to kall per aktiv kjøring (ti ved daglig markedsmodus). Alle gruppenes rotasjon lagres lokalt per søk. Felles grense er fortsatt 300 Restplass-kall per rullerende døgn og 60 per time, i minnet og nullstilt ved HA-restart. Kontrollkall teller. Ingen garanti om full dekning hver dag; API-grense, antall land, sider og andre søk påvirker. Historikk per tilbud omfatter alle observerte relevante treff. Samlet historikk i hybridmodus bygger bare på komplette brede Norge-søk; tidligere samlehistorikk fra individuell skanning holdes adskilt. Status viser delvis dekning. Bred søkemodus gjelder Norge, ikke utenlandske avreiseland. Positiv live-test og HA-runtime-test gjenstår.

Pakkereiser: temperaturfilter med min/maks forventet dagtemperatur og min badetemperatur, alle i °C med slider (0 = av). Restplass oppgir forventet temperatur, ikke en værprognose; den eksakte beregningsperioden er ikke dokumentert. Fikset syntaksfeil i konfigurasjonsflyt.

### 1.0.13 – Klima i reiseperioden
Pakkereiser: minimum/maksimum forventet dagtemperatur og minimum badetemperatur via Restplass, uten ekstra klimakall. Valgfritt historisk klima for pakke og kun hotell via Open-Meteo / ERA5, fem siste hele kalenderår, vektede månedsgjennomsnitt for reisens faktiske netter; typisk daglig maksimum/minimum, soltimer og nedbør per dag. Ikke værvarsel eller garanti. Slå på historisk kilde og bekreft ikke-kommersiell bruk; ingen API-nøkkel. Klimakall er separat fra Restplass, maks 12 oppslag per rullerende døgn og 4/time per kjørende HA-instans, maks 3 nye områder per søk, gjenbruk av 512 lokale månedsserier. Leverandørens vektede kvote kan telle mer enn ett per oppslag. Ukjent klima utelater treff, markerer delvis status og hindrer misvisende samlet søkehistorikk. Rene flysøk har ikke klimafilter ennå. Fikset syntaksfeil i config flow. Live HA-test gjenstår.

### 1.0.14 – Ett varsel, én konfigurasjon
Opprett en Travel Assistant-konfigurasjon per reisevarsel. Integrasjonen støtter uttrykkelig flere config entries; ikke gjenbruk eller overskriv eksisterende varsel. Åpne [Nytt reisevarsel](https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant) eller gå til Innstillinger → Enheter og tjenester → Travel Assistant og legg til en oppføring. Gi hvert varsel et eget navn. Endre alle filtre via oppføringens konfigurasjon; pause, prisgrense og prisfall kan også styres fra reisekortet. Administratorer får snarveier for å opprette og administrere varsler fra kortet. Kortets standardtittel følger navnet på valgt varsel. Hvert varsel har egen coordinator, enhet, sensorer, favoritter og varslingshistorikk. Felles API-kvoter og observerte produktpriser deles med hensikt; sletting av et varsel fjerner dets lokale varslings-/favorittdata, ikke hele prisarkivet. Ingen migrering til subentries eller endring av eksisterende entry-ID-er. Flight Assistant er en separat integrasjon og er ikke endret. Live HA-test gjenstår.

### 1.0.15 – Mer kompakt konfigurasjon
Antall reisende/netter og andre heltallsfelt bruker synlige tallfelt i stedet for slidervisning. Temperatur og radius beholder slider. Mobilvarsling viser registrerte `notify.mobile_app_*`-handlinger med flervalg per varsel; tomt valg gir kun HA-varsel. Koble nye mobiler til HA med Companion-appen og tillat varslinger, åpne deretter konfigurasjonen på nytt. Tidligere valgte tjenester beholdes i listen, men må være registrert for å lagre konfigurasjonen. Ekskluderte land ligger i en innfelt seksjon som er lukket som standard. Lagrede felt og entry-ID-er beholdes. Krever HA som støtter config flow sections. HA-runtime-test gjenstår.

### 1.0.16 – Betinget reiseperiode
Oppretting og redigering: velg datotype først, deretter vises kun relevante datofelt i neste trinn, før øvrige reisefiltre. Fast periode har start/slutt, valgfri seneste avreise og netter. Rullerende perioder har kun antall dager og netter. Eksakte datoer har bare utreise og retur; netter beregnes automatisk. Hotell hopper direkte til innsjekk/utsjekk. Datoer valideres før øvrige filtre. Lagrede innstillinger holdes flate og eksisterende entry-ID-er beholdes; skjulte, irrelevante tidligere verdier endrer ikke beregningen. Native HA config flow viser ikke betingede felt live i samme skjema; derfor separate trinn. Runtime-test gjenstår.

### 1.0.17 – Administrasjon, kvoter og varsling
Oppretting med kategoritrinn, redigeringsmeny og oppsummering før lagring. Nye standarder fra Felles standardinnstillinger (voksne, avreiseflyplasser/-land, mobilvalg og valgfri SerpApi-nøkkel) kopieres ved oppretting, eksisterende varsler endres ikke. Egen oversikt `custom:travel-assistant-overview` (samme JS-ressurs), detaljvisning, pause, duplisering som pauset kopi og test mobilvarsling. Restplass, klima og HotelMonitor-kvoter lagres på disk før kall, også leverandørens backoff; normal prioritet reserverer 6/time og 30/døgn av Restplass-grensen til kontrollsøk/høy prioritet. Høy prioritet kan også bruke reserven, ikke overskride totalgrensen. Valgfri adaptiv polling (dobler intervallet ved komplett søk uten nye varselkandidater eller utsatt søk), stilleperiode, daglig oppsummering etter valgt time ved neste vellykkede søk, varsler om ny observert prisrekord før arkivering. Ikke garantert eksakt utsendingstid; stilleperiode kan føre til at et tilbud ikke blir varslet. Oppsummering viser kun denne kjøringen. Ingen automatiske kjøp. Alle nye funksjoner er utviklingskode, HA-runtime og release-status må verifiseres.

Flyfiltre: maks mellomlandinger og reisetid per vei, tillatte/ekskluderte markedsførende flyselskap (IATA). Reisetid beregnes kun når begge tidsstempler har tidssone. Manglende data utelater treff når filteret er aktivt. Flynummer gir ikke nødvendigvis opererende flyselskap. Ingen pålitelig ventetid per mellomlanding eller lokal avgangstid uten mer data. Sammenligning av pakkereiser finner rimeligere observerte alternativer med samme hotell, romtype, leverandør, reisemål og varighet i samme søk; separat avreiseflyplass eller dato. Prisforskjell er ikke en garanti om identiske avtalevilkår, og inkluderer ikke eventuell transport til avreiseflyplassen.

### 1.0.18 – Samlet administrasjonsoppdatering
Inneholder alle 1.0.17-endringene, ukentlig oppsummering av dokumenterte prisfall blant aktuelle treff (mot siste syv dagers median, minst tre observerte dager), sortering av de returnerte topp-ti tilbudene, budsjettreff på felleskort, standard barn/spedbarn og justerbare felles Restplass-grenser innenfor 30–300/døgn og 6–60/time. Kvoter gjelder umiddelbart; eksisterende individuelle standardverdier endres ikke. Ukentlig oppsummering sendes ved første kvalifiserende oppdatering etter valgt time i kalenderuken, ikke en eksakt tidsplan. Ingen høyere kvoter uten ny leverandøravklaring. Prisrekorder og historikk er observerte; ukjente sammenligningsgrunnlag rangeres ikke som prisfall. Ren flytid, stopp og markedsførende flyselskap støttes; individuell mellomlandingsventetid og verifisert lokal klokkeslettfiltrering gjenstår. Felles datakildepanel, sammensatt tilbudsscore og sammenligning pakke mot separat bestilling er ikke implementert. Praktisk HA-testing gjenstår.

### 1.0.19 – Enklere datovalg og Restplass-temperatur
Tre datovalg i egen meny: Fast dato (eksakt utreise/retur), Periode (faste grenser og netter), Ingen dato satt (rullerende avreiser de neste 365 dagene, med ønsket antall netter og leverandørens faktiske dekning). Eldre rullerende varsler beholdes uendret til datovalget endres. Hotell alene beholder eksakte innsjekk/utsjekkdatoer. Kun Restplass-klimafiltre for pakkereiser; direkte tallfelt for minimum/maksimum forventet dagtemperatur og minimum badetemperatur. Klimakildevalget er fjernet. Eksisterende Open-Meteo-varsler stoppes med status climate_reconfigure inntil bruker bekrefter bytte i klimainnstillingene; ingen automatiske Open-Meteo-oppslag eller stille fjerning av historiske krav. Hotell/fly får ikke nye klimafiltre uten dokumentert datagrunnlag. HA-runtime-test gjenstår.

### 1.0.20 – Varselnavn, bagasje og treff
Oppsummeringen bruker en meny med Lagre reisevarsel i stedet for review_action. Oppdatert oversettelser for mobilvarsling og prioritet. Pakkereiser har ønsket bagasje og valgfri egen bagasjereserve i kroner for hele reisen. Restplass dokumenterer bagasjepris kun for flysøk; pakkenes bagasje er ikke bekreftet. Reserven påvirker budsjettkontrollen, ikke historiske API-priser. Ved ønsket bagasje uten reserve kvalifiserer ikke tilbud som innenfor budsjett. Rene flysøk beholder verifisert bagasjepris. Kortet viser opptil 25 observerte tilbud, egen budsjettfane, tydelig estimert total og antall returnerte treff. Etter oppdatering: restart HA og hardoppdater nettleseren for nye oversettelser og JS. Full HA-runtime-test gjenstår.

### 1.0.21 – Komplett reisedashboard
Ferdig dashboard følger med integrasjonen i `custom_components/travel_assistant/frontend/dashboard.yaml`, tilgjengelig lokalt via `/travel_assistant/dashboard.yaml`. Fem faner: oversikt, treff, favoritter, prishistorikk og søkeplan. Kort finner alle varsler uten manuelle entitetsnavn. Opprett et eget tomt dashboard og importer YAML én gang via rå konfigurasjonseditor; ingen automatisk overskriving av eksisterende dashboards. Oppdater JS-ressurs til `/travel_assistant/travel-assistant-card.js?v=1.0.21`. Se [installasjon](docs/dashboard.md). Favoritter lagrer original hotellidentitet og reisetreffets historikknøkkel, slik at historikk kan åpnes når hotellet ikke lenger finnes i treffene. Egne hotellvarsler kan arve datoer eller (pakke) søke fleksibelt fremover. Eksisterende gamle favoritter uten lagret nøkkel må lagres på nytt fra aktuelle treff for offline historikk. Per varsel: intervall, faste lokale klokkeslett eller kun manuelt. Minst én time mellom faste søk; hotell/markedsmodus ett daglig tidspunkt. Søkeplanen respekterer kvote, pausing og backoff. Ingen automatisk oppsamling av tapte kjøringer etter nedetid. Fast/manuelt gjør ikke oppstartssøk; treff vises etter første søk. Historikk er lokal og beholdes. Full HA-runtime-test gjenstår.

### 1.0.22 – Alle observerte treff og bekreftet bagasje
Alle filtrerte og dedupliserte tilbud fra siste kjøring beholdes i minnet; sensor viser kun 25 forhåndsvisninger. Dashboardets Reisetreff henter alle via lokale sider på 50, med hotellgruppering eller alle tilbud. Ingen ekstra leverandørkall ved visning. Pakkereisesider kan økes til 10 innenfor eksisterende rutebudsjett; fly returnerer opptil 25 per kall. Ikke alle tilbud i markedet; API-dekning og delvise søk gjelder. Trefflisten er fra siste kjøring, ikke persistent etter omstart. Bagasjereserve ignoreres, ingen prisestimat. Tre bagasjemoduser: ingen krav, krev bekreftet medregnet bagasje, eller vis ukjent med advarsel. Varslingsmodus med advarsel kan sende mulig budsjettreff basert på oppgitt pris, men ikke telle som bekreftet budsjettmatch. Rene flysøk med advarsel søker både med og uten bagasje; dette kan doble kall og inngår i kvotene. Pakkereiser uten dokumentert bagasjepris kan ikke oppfylle strengt krav. Ikke verifisert i HA-runtime.

### 1.0.25 – Nordiske datakilder, salgsmarkeder og budsjett
Pakkereise og fly: velg faktiske avreiseland Norge, Sverige, Danmark og Finland, eller flyplasser i disse landene. Oppslag rutes til Restplass, Sistaminuten, Afbudsrejser eller Akkilahdot. Felles eksisterende reise-API-kvote gjelder på tvers av portalene; ingen ekstra abonnement. Ved utenlandske treff vises originalpris og NOK omregnet med datert ECB-referansekurs; bankpåslag og transport til avreiseflyplassen er ikke med. Utenlandsk hotellidentitet holdes adskilt per portal. Historiske NOK-priser påvirkes også av valutakurs. Andre avreiseland, inkludert Storbritannia, krever ny adapter og dokumentert tilgang. Dette er ikke VPN-søk etter samme norske avreise.
Kun hotell: velg inntil fire ekstra salgsmarkeder under Grunninnstillinger. Norge søkes alltid, pluss valgte markeder via SerpApi `gl` og `geo_search` der leverandøren støtter det, med NOK som valuta. Samme hotellidentitet og datoer sammenlignes, men rom, leverandør, bostedskrav og vilkår kan variere. Egen tilbudshistorikk per marked. Vanlige budsjett-/prisfallvarsler oppgir marked, ikke garantert besparelse. Søkehistorikk for Norge beholdes separat. Søkeplanen styrer tidspunkt; ett kall per marked pluss eventuelt kontrollsøk. Gratisplan og lokal kvote 200/31 døgn beholdes. Restplass-bagasje er ikke estimert.
Budsjett: per person multipliseres som før med reisende, men kan nå bruke eksplisitt antall under Budsjett og varsling (0 = alle). To personer × 9 000 = 18 000 NOK. Kontroller reisende separat; et budsjettgrunnlag på 2 endrer ikke antall reisende i API-søket. Dashboardet viser regnestykket. Oppdater JS-ressurs til `/travel_assistant/travel-assistant-card.js?v=1.0.25`. Runtime-test og publisering gjenstår.

API-dokumentasjon: https://www.restplass.no/api · https://www.sistaminuten.se/api · https://www.afbudsrejser.dk/api · https://www.akkilahdot.fi/api · https://serpapi.com/google-hotels-api · https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
