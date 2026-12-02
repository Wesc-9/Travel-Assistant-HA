# Travel Assistant HA

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wesc-9&repository=Travel-Assistant-HA&category=integration)

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=travel_assistant)

**Development version 1.0.9** · Home Assistant custom integration · Norsk / English

Overvåk reisepriser fra Norge, kombiner reisefiltre, sett egne prisgrenser og bygg opp lokal prishistorikk. Ingen separat Home Assistant-app eller obligatorisk betalt API.

> HACS krever et offentlig GitHub-repository. Så lenge dette repoet er privat, kan HACS-knappen åpne Home Assistant, men ikke laste ned integrasjonen. Før offentliggjøring må tidligere privat historikk, arkivgrener og gamle EuroBonus-releases vurderes. Denne utviklingsversjonen er ikke godkjent gjennom en komplett HA-test.

## Installasjon med HACS (når repoet er offentlig)

1. Installer HACS hvis du ikke har det: https://hacs.dev/docs/use/
2. Trykk **Open in HACS** øverst på denne siden. Velg din Home Assistant-instans og bekreft.
3. Last ned Travel Assistant som en **Integration**. Velg en Travel Assistant-versjon, ikke en gammel EuroBonus-versjon.
4. Start Home Assistant på nytt.
5. Trykk **Add integration** øverst, eller velg Innstillinger → Enheter og tjenester → Legg til integrasjon → Travel Assistant.

Alternativt: HACS → menyen med tre prikker → Custom repositories → `https://github.com/Wesc-9/Travel-Assistant-HA` → Integration.

### Manuell installasjon for privat testing

Last ned kildekoden fra GitHub mens du er innlogget. Kopier hele `custom_components/travel_assistant/` (inkludert frontend og oversettelser) til `<HA config>/custom_components/travel_assistant/`. Start HA på nytt. Legg til integrasjonen. Ikke erstatt Home Assistants config-mappe eller slett prisdatabasen ved oppdatering.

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
- [Utgivelser](https://github.com/Wesc-9/Travel-Assistant-HA/releases) – en ny Travel Assistant-release må publiseres etter verifisering. Ingen offisiell HACS-kataloggodkjenning ennå.
- [Utgivelsessjekkliste](docs/release.md).

Datakilde: [Restplass.no API](https://www.restplass.no/api).

HotelMonitor: handlingen `travel_assistant.hotel_destination_reference` henter historiske reisemålsreferanser i GBP. Se [datakilder](docs/providers.md).

Hotellsøk i 1.0.9: søk etter bestemt hotell (valgfritt eksakt navn), by eller nær et referansested. Ved nærhetssøk velges et punkt på HA-kartet og radius 0,5–50 km via slider. Avstanden beregnes fra hotellkoordinater i luftlinje; manglende GPS utelates. Søkets by/referansenavn brukes i leverandørens tekstsøk, ikke en garantert uttømmende geografisk indeks. Se [datakilder](docs/providers.md).
