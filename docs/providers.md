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
