# Travel Assistant HA
Ny Home Assistant-integrasjon (1.0.0 utviklingsversjon) for prisovervåking av pakkereiser fra Norge. Ingen SAS Award Finder, gammel EuroBonus-kode eller separat app.

## Oppsett
Privat repository: HACS krever tilgang til repoet; alternativt kopier custom_components/travel_assistant til Home Assistant sin config/custom_components-mappe og restart. Dette er ikke en publisert HACS-release ennå. Fjern den gamle EuroBonus-integrasjonen og eventuelt den separate SAS Finder-appen manuelt dersom de fortsatt finnes.

Velg Innstillinger → Enheter og tjenester → Legg til integrasjon → Travel Assistant. Opprett ett reisesøk per integrasjonsoppføring. Eksempel: flyplasser OSL,TRD; land EG; 14 netter; 5 stjerner; all inclusive; 2 voksne; 25 000 NOK totalt. Søk kan endres gjennom Konfigurer. Ingen YAML påkrevd.

## Funksjoner
- Restplass.no sitt dokumenterte pakkereise-API: https://www.restplass.no/api
- Opptil fire kombinasjoner av flyplass og land per søk; tomt felt betyr alle. Landkoder er ISO (EG, ES), flyplasser IATA (OSL, TRD). Eksakt antall netter eller intervall (f.eks. 10–14). Faste eller rullerende datoer. Hotellets vurdering, fasiliteter, måltider, direktefly, strandavstand og forventet temperatur.
- Prisgrensen kan være total eller gjennomsnitt per reisende (inkludert barn/spedbarn i beregningen). Søk uten prisbegrensning for å vise billigste observerte pris også over målpris.
- Sensorer: laveste pris, makspris, antall treff innenfor budsjett blant returnerte tilbud, søkestatus og siste vellykkede søk. Binærsensor under budsjett og knapp Søk nå. Prishistorikk gjennom HA Recorder dersom den er aktivert.
- HA-varsel samt opptil åtte eksisterende notify.mobile_app_* tjenester, direkte lenke og valgfritt bilde. Nytt eller billigere beste tilbud kontrolleres på nytt mot samme API før varsel. Historikk for inntil 250 tilbudsidentiteter lagres lokalt. Maks ett tilbud varsles per søkesyklus. Ingen booking eller betalingshandlinger.
- Standard 60 minutter per søk, maks ti returnerte tilbud per kombinasjon, ingen automatisk rask retry. Utgåtte og pausede søk gjør ingen forespørsler. API-feil gir utilgjengelige prissensorer, ikke null kroner.
- Pris er observert API-pris, ikke garanti ved booking. Måltider og flere andre filtre håndheves av kilden; datakilden returnerer ikke alle filterfelt for uavhengig validering. Bruksgrenser for hyppig automatisk polling er ikke avklart; start med ett søk.

## Status
Utviklingsversjon: ikke end-to-end-testet i Home Assistant eller publisert som release. Kun pakkereiser; fly, kun hotell, utvidet prishistorikk er senere arbeid. Ingen automatisk migrering fra EuroBonus. Standard HA-dashboard kan bruke de opprettede sensorene og søkeknappen.

## Tester
python -m unittest discover -s tests -v

## Videreutvikling
Rullerende datovindu regnes på nytt ved hvert søk. Tilgjengelige, målbare API-felter kontrolleres lokalt før et tilbud godkjennes. Direktefly, kategori, rom/måltider og tekstsøk avhenger fortsatt av leverandørens filtre. Varsling til flere mobiler bruker kommaseparerte tjenestenavn; ved delvis mislykket levering kan et varsel gjentas. Prisene kan utelate lokale avgifter; sjekk bestillingssiden.

## Dashboard og favoritter
Se [dashboardoppsett](docs/dashboard.md) for det nye Lovelace-kortet. Favoritter lagres lokalt per søk; pris vises kun ved treff i siste søk. Separat overvåking av et hotell gjøres ved et eget søk med hotellnavn. Ressursregistrering gjøres manuelt én gang. Frontend og tjenester er ikke testet end-to-end ennå.

## 1.0.2
Velg pakkereise eller kun fly (tur-retur) ved opprettelse; hotellfiltre skjules for fly. Eksakte datoer, egen seneste avreise, destinasjonsflyplasser, ekskluderte land, arrangørfilter og pris per natt for pakkereiser. Maks fire kombinasjoner per søk. Lokale arrangør-/eksklusjonsfiltre kan ikke garantere uttømmende søkeresultater. Flyadapter er basert på dokumentert responsformat, men positive live flyresultater og bagasjepris er ikke verifisert. Kun hotell er ikke aktivert uten en separat datakilde. Rullerende perioder avgrenser også retur. Ingen betalte API-er aktiveres automatisk.

Datomoduser inkluderer nå både hele reisen innen X dager og avreise innen X dager (hjemreise kan komme etter). Eksakte datoer beregner antall netter automatisk. Tester dekker disse forskjellene, flyadapteren og pris per natt.

## 1.0.3 – Bagasje og prishistorikk
Fly: bekreftet antall kolli, bagasjegebyr som del av totalprisen og eksplisitt status. Krav til bagasje forkaster ukjent eller utilstrekkelig bagasje. Pakkereiser viser ukjent bagasjestatus. Bagasje kan måtte legges til manuelt på bestillingssiden. Prisarkiv lagrer laveste observerte dagspris per søk og sammenlignbart tilbud i opptil 365 dager (maks 500 serier per søk, eldre serier kan bli fjernet). Ingen historisk tilbakefylling. Endret søkegrunnlag gir separat historikk. Kortet viser 7/30/90/180/365 dager. Valgfritt prisfallvarsel baseres på medianen av tidligere 30 dagers observerte dagspriser for samme tilbud, minimum tre dager med observasjoner, uten å kreve at budsjettet er nådd; fortsatt duplikatkontroll og ny API-kontroll. Flytilbud med bagasje er ikke verifisert live. Historikk er ikke testet i HA ennå.

## 1.0.4 – Felles SQLite-prisarkiv
Home Assistant sin config-mappe får travel_assistant_prices.sqlite3. Databasen lagrer én prisserie per sammenlignbare tilbud på tvers av søk, og egne søkeresultatserier. Alle matchende returnerte tilbud lagres, også over budsjett. Prisendringer siste 7 dager, daglig minimum/maksimum/siste i 365 dager, deretter ukentlig lav/høy/siste i opptil 1825 dager. Lagrede favoritthoteller beholder dagsdata i opptil fem år. Prisrekorder bevares. SQLite max_page_count sikter mot 1 GiB for hovedfilen; journal og backup kan kreve ekstra plass. Ved full disk/database markeres historikkfeil og ordinære prisgrensevarsler fortsetter. Ingen automatisk nedlasting av hele markedet; eksisterende API-resultatgrense gjelder. Eksisterende lokale dagsminimum importeres én gang per oppføring; originalfilen beholdes som backup. Tidligere maksimum/siste kan ikke rekonstrueres fra gamle minimum. Sletting av et søk sletter ikke delte prisdata. Service travel_assistant.get_price_history støtter days 7/30/90/180/365/1825 og csv: true. CSV inneholder observerte dags-/ukeminimum; ikke komplett rådata. Dashboard viser databaseforbruk og historikk; egen visning av intradagspunkter gjenstår. Globalt justerbare lagringsgrenser, bred markedsskanning og separat favorittskanning gjenstår. Ingen live HA-test bekreftet.

Migrerte dagsminimum har ukjent faktisk maksimum og sist observert pris; de fyller ikke disse feltene. Nyregistrerte observasjoner har full dagsoppsummering. Siste sju dagers prisendringer kan også vises i kortet (inntil 100 siste i detaljvisningen).

## 1.0.5 – Felles søkekø og markedsovervåking
Velg overvåkingsmodus Daglig markedsovervåking ved opprettelse eller redigering. Bruk ønskede avreiseflyplasser, land, hotellstandard, rullerende datoer og andre filtre. Markedsmodus kjører med 24 timers intervall, lagrer alle relevante returnerte tilbud og sender ingen prisvarsler. Aktivt varsel følger valgt intervall. Maks 12 kombinasjoner per søk. Felles Restplass-kø: én samtidig forespørsel, minst 2 sekunder mellom start av kall, fem minutters hurtiglager for identiske forespørsler, maks 60 kall per rullerende time og 300 per døgn per kjørende HA-instans. Grensene er konservative lokale standarder, ikke offisielle leverandørkvoter. HTTP 429/503 respekterer Retry-After med minst 60 sekunder og 15 minutter som fallback. Varsler krever ferskt kontrollkall uten hurtiglager. Ved delvis søk arkiveres observerte enkeltpriser, men ikke samlet søkeminimum. Status og antall kontrollerte ruter vises separat. Trafikkbudsjett nullstilles ved HA-restart; ingen automatisk ekstra skanning aktiveres. Kun tilgjengelige API-treff, ikke hele markedet. Ingen generell hotell-only kilde eller kjørende HA-test verifisert.

Delvis gjennomførte søk roterer startpunkt ved neste ordinære kjøring, slik at gjenværende ruter prioriteres innen samme søk. Dashboard skiller delvise og utsatte søk, viser rutefremdrift og et øyeblikksbilde av API-budsjettet. Ved delvis søk uten treff er binærsensoren ukjent, ikke av. Ingen ekstra automatiske forsøk utenfor ordinær søkeplan.

## 1.0.6 – Favorittvarsler
Lagre et hotell som favoritt og velg Opprett eget prisvarsel på favorittkortet. Velg makspris, prisgrunnlag og eventuelt prisfall. Nytt selvstendig pakkereisesøk arver datoer, reisende, flyplasser, måltider og øvrige kriterier. Lokal hotell-ID må også stemme. Det bruker samme API-kø og arkiv, og kan redigeres eller fjernes separat i Enheter og tjenester. Ett eget varsel per hotell per foreldresøk. Fjerning av bokmerke sletter ikke et selvstendig varsel. Utløpte foreldredatoer må oppdateres før opprettelse. Ingen live HA-test verifisert.

Admin-tjenestene travel_assistant.get_archive_settings og travel_assistant.set_archive_settings lar deg endre detail_days (1–30), daily_days (30–730), favorite_daily_days (30–1825), retention_days (90–1825) og max_mb (64–4096). Standardene er uendret. Kortere oppbevaring krever confirm_shorter_retention: true; endringen gjelder ved neste arkivering, kan aggregere/slette permanent og kan ikke tilbakefylles. SQLite hovedfilgrense, journal/backup kan kreve ekstra plass. Historikkinnstillinger er felles, lagres gjennom HA Store og er ikke per søk. Eget grafisk innstillingspanel gjenstår; bruk Utviklerverktøy → Handlinger. Selvstendige favorittvarsler beholder beskyttelsen av hotellets dagsdata også om foreldrebokmerket fjernes.

## 1.0.7 – Dypere pakkereisesøk
Pakkereiser støtter 1–3 resultatsider per rute (10 tilbud per side), maks 24 forespørsler per søk, fortsatt under felles trafikkbudsjett. Standard én side beholder eksisterende historikkidentitet; endret søkedybde gir separat samlet søkehistorikk. Fersk priskontroll gjentar den faktiske resultatsiden der tilbudet ble funnet. Hvert observert relevant tilbud lagres selv om dashboardet bare viser de ti billigste. Dette er ikke full markedsdekning. Kun hotell avventer en verifisert datakilde.

1.0.7 inkluderer visuell korteditor med automatisk kobling av entiteter for valgt reisesøk, og admin-knapper for pause/aktivering, makspris og prisfall. Første ressursregistrering er fortsatt manuell; ingen eksisterende dashboard endres automatisk.

Dashboardkortet har nå et administratorpanel for globale lagringsinnstillinger med eksplisitt bekreftelse ved kortere oppbevaring. Prishistorikk kan eksporteres som CSV direkte fra kortet. Krever fortsatt at ressursen registreres én gang.
