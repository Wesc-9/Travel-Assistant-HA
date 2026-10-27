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
