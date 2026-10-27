# EuroBonus HA v2 — automatisk søk og varsler

Dette er en uavhengig **HACS-integrasjon** for Home Assistant. Du legger
inn et søk **én gang** (avreise, destinasjon, datoer, reiseklasse,
reisende, poenggrense og maks antall mellomlandinger), så kontrollerer
Home Assistant automatisk nye avganger innenfor det valgte søkevinduet.
Den kan sende push til Home Assistant Companion-mobilappen via konfigurert
`notify.mobile_app_...`-tjeneste.

## To forskjellige typer poengbilletter — ikke slå dem sammen

**1. SAS EuroBonus-bonusbilletter (fungerende kode, API-nøkkel kreves).**
Bruker offisielt dokumentert Seats.aero Partner API, med
`sources=eurobonus`. Søker gjennom cached ruteresultater og verifiserer
en mulig billig dato mot `GET /partnerapi/trips/{id}` før et varsel
godtas. Sjekker faktisk trip-pris, flight numbers, reisevei, antall
seter, maks mellomlandinger og ønsket poenggrense. Den har en separat
bonus-oversikt i Home Assistant. **Kilden er cache, ikke sanntid**;
endelig tilgjengelighet bekreftes alltid hos SAS.

**2. Ordinære SAS-billetter betalt i poeng (Light/Standard/Flex).**
Dette er fremdeles en **egen, ufullstendig datakilde**. V2 har en parser
for legitime SAS Offers-kompatible JSON-tilbud, men en fungerende,
autorisert og kontinuerlig SAS Offers-feed er **ikke tilkoblet**.
Seats.aero-bonusresultater verifiserer IKKE at en ordinær Economy Light
kan kjøpes for f.eks. 11 210 poeng. Ingen av disse prisene fabrikeres.

## Slik fungerer automatisk søk

- Home Assistant kjører søket uten at PC, nettleser eller bruker er aktiv.
- Standard søkevindu er 02:00–04:00 lokal tid. Oppdateringsintervall,
  maksimal API-bruk og antall datoer per søk kan endres i innstillinger.
- 30-dagers områder roteres til hele datoperioden er undersøkt.
- Bare mulige treff henter detaljerte flyreiser, med opptil fem
  detaljoppslag per skanning (kan endres).
- Korrekt kilde og tidspunkt følger alle lagrede data; pris fra cache
  identifiseres alltid som bonusreise (aldri Light).
- Nye treff som passer filter kan varsles allerede på første søk.
  Samme funn varsles ikke på nytt ved hvert søk; lavere pris utløser
  nytt varsel. Ved kildefeil vises en feilmelding, ikke «ingen ruter».
- Hver ønsket rute kan legges inn som en separat HA-integrasjonsoppføring.
- Sensorene viser **SAS EuroBonus-bonusreiser i cache**, laveste
  poengpris, hvor mange treff som passer filteret og status.
- Tidligere observert reise skjules fra aktiv oversikt etter
  48 timer uten ny prisobservasjon, for å redusere risiko for utdaterte
  resultater.

## Hva du må gjøre én gang

1. Ha en Seats.aero Pro-konto med **Partner API-tilgang**.
   Tilgangen er ikke gitt til alle konti/land.
2. Installer denne HACS-integrasjonen når testgren er klar for
   distribusjon, og opprett ønsket rute i integrasjonsoppsettet.
3. Legg inn Seats.aero API-nøkkelen lokalt i HA-konfigurasjonen og
   velg telefonens notify-tjeneste, for eksempel
   `mobile_app_min_iphone` uten `notify.`-prefiks.
4. La **Søk automatisk etter EuroBonus-bonusbilletter** stå på.
   Du trenger aldri å starte nye søk manuelt.

Uten API-nøkkel blir status **not_configured**, ikke falske treff.
Ingen hemmeligheter legges i GitHub.

## Forutsetninger

- Dette er en **testgren, ikke produksjonsrelease**.
- CI kjører offline-testene og Home Assistant Hassfest. Testsvarene
  inneholder syntetiske priser; vi har IKKE gjort faktiske API-kall
  med brukerens nøkkel eller sendt reelle mobilvarsler.
- Seats.aero Pro tilbyr cached Partner API for kvalifiserte private
  brukere; live-search via samme API er for kommersielt godkjent tilgang.
- Ordinære SAS Light-poengpriser krever fortsatt en separat tilbudskilde.
  Det gamle HA-oppsettet bør ikke avinstalleres før end-to-end-testing.

Dokumentasjon:
https://developers.seats.aero/reference/cached-search
https://developers.seats.aero/reference/get-trips
https://developers.seats.aero/reference/concepts-copy
https://docs.seats.aero/article/68-seatsaero-pro-api-access-limits-and-usage

---

# EuroBonus HA 2 — en ren HACS-integrasjon

Et nytt, uavhengig prosjekt bygd fra bunnen for Home Assistant OS.
**Ingen separat HA OS-app, Docker-container eller HACS->add-on-kobling.**

## Mål

1. Søk **ordinære SAS-billetter betalt i poeng** og **SAS Bonus**
   separat, med beløp hentet fra et autorisert tilbudssvar og billettype
   (LIGHT/STANDARD/FLEX/BONUS) intakt.
2. Legg til **SkyTeam-kandidater** fra Seats.aero's offisielle Partner API
   uten å forveksle Flying Blue-/Delta-miles med EuroBonus.
3. Søk kun innenfor planlagt tidsvindu (standard 02–04, HA lokal tid).
   Rotér avreisedatoer over flere kjøringer; respekter daglig API-grense.
4. Filtrer på reise, dato, reiseklasse, voksne og **faktisk returnert pris**.
   Lagre historikk lokalt og send varsel om **nye, lavere** bekreftede
   kildetilbud som faller under poenggrensen.
5. Vis kildestatus, mellomlandinger, flynumre og tidspunkt for siste søk
   i HA-enheter.

## Eksempel: TRD–OSL–ALC 25.05.2027

Et hypotetisk gyldig tilbudssvar til parseren kan inneholde to forskjellig
prisede produkter for samme flyreise:

| Produkt | Poeng i testdata | Flysegmenter |
|---|---:|---|
| Ordinær Economy LIGHT | 11 210 | SK341, SK4675 |
| SAS BONUS | 15 000 | SK341, SK4675 |

Dette er hentet fra brukerens skjermbilde og brukes **kun til
regresjonstester**, ikke som en direkte API-observasjon fra SAS i 2026.
Parseren sorterer tilbudene og beholder både poengbeløp og fare family.
Den filtrerer vekk tilbud der `basePrice > 0`, altså blandede
kontant-/poengbilletter.

## Installasjon og status

Denne renoveringen utvikles på `v2/from-scratch`. **Ikke avinstaller den
eksisterende løsningen ennå.** Ingen SAS Offers-tilgang er aktivert før en
autorisert, fungerende JSON-tilbyder er konfigurert, testet og bekreftet.

Etter godkjent overgang: legg GitHub-repoet til som tilpasset
integrasjon i HACS, installer, restart HA og velg
`Innstillinger → Enheter og tjenester → Legg til integrasjon → EuroBonus HA 2`.
Oppsett og senere konfigurasjon skjer gjennom HA-integrasjonen.
Manuelle engangssøk finnes som en knapp. Daglige automatiske
skanninger kjøres innenfor valgt tidsvindu.

## Hvordan vi får eksakte poengpriser automatisk

**Datakilden er den kritiske avhengigheten.** SAS Award Finder / Seats.aero
kan gi informasjon om bonusseter, men ikke nødvendigvis priser på
ordinære SAS-billetter betalt med poeng. De 11 210 poengene ligger
i bookingtilbudet, ikke i den faste bonuspristabellen.

Koden i denne versjonen aksepterer en **autorisert HTTPS JSON-offerfeed**
som returnerer en SAS Offers-kompatibel `outboundFlights`-struktur.
Eksempel på et legitimt tilbudssvar og alle normaliserte felt finnes i
`tests/test_contract.py`. Integrasjonen sender
`from`, `to`, `outDate`, `adt`, `bookingFlow=points` og eventuelt
`inDate`. Prisen leses fra `price.points`; `price.basePrice=0`
kreves for en hele-poeng-billett. For flere voksne behandles prisens
enhet som usikker med mindre kilden uttrykkelig sier `perAdult=true`.

Denne koden inneholder **ikke** en offentlig fungerende SAS-billettpris-API,
innloggingscookies, blokkeringomgåelser, reverse-proxy til SAS, eller en
autorisert nøkkel. Vi har **ikke** påstått å finne en live 11 210-pris.
Det må etableres lisensiert/godkjent tilgang til slik prisfeed før
automatiske ordinære poengpriser kan fungere.

SAS' nettstedvilkår krever uttrykkelig skriftlig tillatelse til
automatisert innhenting:
https://www.flysas.com/en/legal-info/website-terms-of-use

## SkyTeam — valgfritt

Oppgi en personlig Seats.aero Partner API-nøkkel dersom kontoen har slik
tilgang. Vi bruker det dokumenterte endpointet
`https://seats.aero/partnerapi/search`, og `Partner-Authorization`
i headeren. Standard er Flying Blue som kilde, med Delta og Virgin
Atlantic som valg. API-et returnerer potensielle partnerbonusseter,
men de er ikke bekreftet bookbare med EuroBonus. Ingen fremmed
lojalitetsprogrampris vises som EuroBonus-poeng.

https://developers.seats.aero/reference/cached-search

## Begrensninger før produksjon

- Integrasjonen krever ikke separat app, men **krever autorisert
  tilbudsdatakilde** for ordinære SAS-poengpriser.
- Eksemplene og testene er offline, ikke live mot SAS.
- Daterotasjonen gjør ikke alle 365 datoer ferdig i én kjøring.
- Flere voksne kan ha uklart poenggrunnlag; ikke utled pris per voksen.
- Utreise og hjemreise lagres separat. En reell tur-retur-pris
  må dokumenteres av tilbyderen; vi summerer ikke separate enkeltpriser
  og utgir dem som et samlet SAS-bookingtilbud.
- Bokbarhet og endelig poengbeløp må alltid bekreftes hos SAS.
- Home Assistant kjører kontinuerlig, men **ingen API-skanning utenfor
  søkevinduet** (med mindre man trykker på «Søk nå»).

## Utvikling

Kjør offline-validering:

    python -m pip install aiohttp
    python -m unittest discover -s tests -v

GitHub Actions kjører samme tester mot kildekoden, helt uten SAS-legitimasjon.

Denne v2-koden er skrevet uavhengig med inspirasjon fra feltskjemaet
i ericmj/awardflights (SasOffersApi); ingen kode for TLS-impersonering
eller skraping av SAS er kopiert.
