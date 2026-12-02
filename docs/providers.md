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

### Hotellsøk etter sted (1.0.9)
Velg Bestemt hotell, By eller reisemål, eller Nær et sted. Angi byen/reisemålet for å avgrense tekstsøket. I nærhetsmodus angis referansestedets navn og kartpunktet manuelt; avstandsgrense 0,5–50 km, intervall 0,5 km. Hotellnavn kan også kombineres med nærhet; eksakt navnematching ignorerer store/små bokstaver, diakritiske tegn og tegnsetting. Ingen automatisk geokoding eller bruk av hjemmets posisjon. Haversine-avstand er luftlinje, ikke gang-/kjøreavstand. Hoteller uten gyldige koordinater godtas ikke i nærhetsmodus. Et eksakt navn kan gi en enkelt hotelldetaljrespons; begge dokumenterte formater håndteres. Kun returnerte tilbud kan evalueres; ingen garanti om kommunale grenser ved tekstbasert bysøk eller komplett radiusdekning. Ingen ekstra API-kall for kartavstand. Bruker velger kartpunktet. Referansekoordinater lagres i lokal HA-konfigurasjon. Live-test gjenstår.

## Open-Meteo – historisk klima
Valgfri kilde for ikke-kommersiell bruk, med eksplisitt bekreftelse. Historiske ERA5-data: https://open-meteo.com/en/docs/historical-weather-api ; vilkår: https://open-meteo.com/en/pricing . Datalisens CC BY 4.0; attribusjon i kortet. Kun koordinater, tidligere år og værvariabler sendes til Open-Meteo. Hotellplassering avrundes til 0,05 grader for å dele cache; lokal variasjon, fjell og kyst kan gi avvik. Femårsperioden er et nyere historisk estimat, ikke en offisiell 30-års klimanormal. Vektet gjennomsnitt av månedlige daglige maksimum/minimum, soltimer og nedbør per faktisk oppholdsnatt; ingen garanti for enkelte dager. Badetemperatur fortsatt fra Restplass; metode for periodeaggregering hos Restplass er ikke dokumentert. Ikke bruk gratis endepunkt ved kommersiell bruk. Ukjente/manglende koordinater, klima eller kvote gir delvis søk, ingen prisvarsel for ukontrollert treff. Ingen faktisk hotell- eller flypristest utført.
