# Datakilder

Restplass er standard. Ingen nye betalingspliktige tjenester aktiveres automatisk.

## HotelMonitor
Administratorhandlingen travel_assistant.hotel_destination_reference henter historiske typiske nattpriser i GBP for et reisemål. Bruk f.eks. destination: tenerife. Agent-API-et krever ingen nøkkel ifølge dokumentasjonen. Kilden brukes ikke som live-pris, arkiveres ikke i prisdatabasen og utløser ikke prisvarsler. Lokal begrensning 10 kall/time og 30/døgn. Live-svar kunne ikke verifiseres.
Historiske enkeltprisdata fra /api/public/* krever søknad om egen nøkkel og avklaring av lagringsrettigheter.
https://hotelmonitor.co.uk/developers

## Kiwi.com
Tequila krever partnerinvitasjon. MCP-tjenesten er beregnet på assistentsøk; tillatelse for regelmessig automatisert overvåking og langtidslagring er ikke bekreftet. Ingen adapter eller uoffisielle endepunkter aktivert.
https://media.kiwi.com/articles-and-interviews/better-for-business-kiwi-com-takes-a-new-approach-to-partnerships/

## SerpApi
Google Hotels dokumenterer hotellpriser for eksakte datoer og reisende; gratisplan 250 søk/måned. Adapter under utvikling. Bruk egen nøkkel, avklar databruk og lagring først.
https://serpapi.com/google-hotels-api
https://serpapi.com/account-api
https://serpapi.com/legal

## SerpApi – eksperimentell hotellovervåking
Opprett Kun hotell, angi egen nøkkel lokalt i HA og bekreft at vilkårene tillater lokal lagring (inkludert HA Recorder). Nøkkel lagres i HA config entries / backup, ikke prisarkiv eller sensorattributter. Eksakte datoer 1–30 netter; 1–8 voksne, barn 1–17; hotellnavn, reisemål, stjerner, gjestevurdering, støttede fasiliteter og rapportert gratis avbestilling. Bare eksplisitte totalsummer etter oppgitte skatter/gebyrer i NOK med samsvarende datogrunnlag godtas. Historikk gjelder laveste rapporterte hotellpris, ikke identisk rom-/måltidsavtale. Ingen garanti om tilgjengelighet. Søkelenken er Google Hotels, ikke en verifisert bestillingslenke.
Minst 24 timer mellom ordinære søk. Felles grense 200 forsøk per rullerende 31 dager, lagret lokalt før hvert søk. Kontroller aktiv gratisplan og gjenværende kvote via Account API. Fersk kontroll før varsling bruker også et søk. Manuelle søk teller. Ingen kjøp eller oppgradering. Ekstern bruk av samme konto kan påvirke kvoten. Positive live-svar ikke verifisert; API-kontraktbasert utviklingskode. Bruk ikke før lagringsrettigheter er avklart.
