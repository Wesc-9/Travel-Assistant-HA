# EuroBonus – SAS Award Finder (experimental)

An optional **Home Assistant OS app** wrapping the independently published
[upstream SAS Award Finder](https://github.com/kcb064/SAS-Award-Finder)
container. It is an **actual local scanner/data source**, not a web-only link.

* Supported architecture: **amd64** only (upstream Chrome image).
* Runs on Home Assistant OS via Supervisor; you do **not** install Docker.
* An initial test requires **manual configuration of a unique password**.
* It intentionally **does not start automatic SAS queries** until you opt in.
* Uses the shared folder `/share/eurobonus/sas_finder/`, which EuroBonus HA
  can read without giving this third-party app access to your secrets.

The external project may require a full Google Chrome browser and substantial
memory. Upstream doesn't publish a source LICENSE. This app repository adds
only a startup/config wrapper; it does **not** copy upstream source or binaries.

Open the **Documentation** tab for installation and security guidance.

To install on Home Assistant OS, use **Innstillinger → Apper → Appbutikk → ⋮ → Repositories**, manually add `https://github.com/Wesc-9/Eurobonus_HA`, and refresh the store. Do not use HACS. The My Home Assistant auto-add redirect may silently fail on current versions.

App 0.1.3 has a **required password field** (12 characters minimum),
with an explicit startup error in the Logg tab if invalid options prevent
the service from starting. It has no preselected password.

- **Version 0.2.0:** points estimate search directly in the app's web UI
  and an [optional HA OS daily start/stop automation blueprint](../blueprints/automation/wesc9/sas_finder_daily_window.yaml)
  to keep the whole container off outside the chosen schedule.
- **Caution:** points are derived from the upstream local fare table, not
  quoted live by SAS. The original app still runs unchanged under `/search`.


## Watch-vinduet (app 0.3.1)

Åpne appen og trykk **Overvåkinger**. Her kan du legge til en eller
flere ruter (for eksempel TRD → ALC, AGP og BCN), tur-retur-datoer,
reiseklasse og seter. Appen viser SAS-standardpoeng for hele reisen
per person før du lagrer. Eksempel: TRD–ALC Economy er normalt
15 000 én vei / 30 000 tur-retur, men den faktisk bookbare prisen
må kontrolleres hos SAS. Overvåkingene lagres i den opprinnelige
SAS Finder-databasen og kan aktiveres, pauses og slettes.

**Viktig:** Installer/oppdater selve Home Assistant OS-appen til **0.3.1**
under **Innstillinger → Apper**. Dette er ikke en HACS-funksjon som
vises automatisk i den gamle app-containeren. Se [detaljert oppsett](DOCS.md).

## SkyTeam-partnerbonusreiser (0.3.2)

SAS-setene kommer fortsatt fra **SAS Award Finder**. Partnerbonusreiser kan nå
hentes via den samme Home Assistant OS-appen, som har en egen integrasjon mot
**Seats.aero Partner API** i upstream-prosjektet. HACS trenger ikke en ny
flydatakilde: den leser kun lokale filer skrevet av Finder-appen.

1. I **HACS → EuroBonus HA → Konfigurer → Flyselskaper**, velg **SAS + SkyTeam**.
2. I **Innstillinger → Apper → EuroBonus – SAS Award Finder → Konfigurasjon**,
   fyll inn den **egne Seats.aero Partner API-nøkkelen** i det valgfrie
   `seats_aero_api_key`-feltet. Nøkkelen blir i Supervisor-appens innstillinger,
   ikke i HACS-integrasjonen eller delte resultatfiler. Tilgangen krever
   abonnement/API-rettigheter hos Seats.aero.
3. `skyteam_sources` kan være `flyingblue`, `delta`, `virginatlantic`
   eller kommaseparert kombinasjon. Flere programmer kan øke API-forbruket.
4. Start appen under valgt søkevindu. Den skriver en tidsstemplet
   `/share/eurobonus/sas_finder/skyteam_awards.json` etter et begrenset
   partnersøk. HACS viser SAS og partnerkandidater hver for seg.

En SkyTeam-kandidat fra Flying Blue/Delta/Virgin er **ikke bekreftet**
bestillbar med EuroBonus. Deres poengpriser brukes **ikke** som SAS-pris.
EuroBonus HA beregner bare en offentlig **partnerreferanse**; faktisk pris,
tilgjengelighet og avgifter må sjekkes hos SAS. Air Europa, China Airlines og
Vietnam Airlines har egne regler med dobbel partnerpoengpris. Kombinasjoner
som ikke kan prises sikkert vises uten oppdiktet poengbeløp. Ingen
prisfall-/nye-seter-varsler sendes for uverifiserte SkyTeam-kandidater.

Uten API-nøkkel viser SkyTeam-kilden **«ikke konfigurert»** og SAS-søket
fortsetter. Hvis bare SkyTeam er valgt, viser integrasjonen en feil inntil
kilden er klar. Cache eldre enn 48 timer blir avvist. Tidsplanen for
oppstart/stopp fortsetter å styres via HACS.

## Ordinære SAS-billetter som betales helt med poeng (0.3.3)

SAS viser **to ulike billettyper** under «Betal med poeng»:

- **Ordinær SAS-billett i poeng** (Light/Standard/Flex): varierende
  poengpris, og ordinære billettregler.
- **SAS Bonus** (gullprikk): fast poengpris fra SAS sin bonuspristabell.

**Eksempel fra bookingvindu:** TRD → ALC 25. mai 2027, Economy
Light 11 210 poeng for 1 voksen. På samme side er SAS Bonus 15 000
poeng (gullprikk). 11 210 er ikke en kampanje på 15 000-bonusbilletten,
men en **annen billettype med andre regler**.

Den eksisterende SAS Award Finder-kilden leverer **bonusseter** og ikke
løpende ordinære SAS-billetter betalt med poeng. Ingen punktverdi,
vekslingskurs, kontantpris eller standardtabell kan brukes til å utlede
den faktiske ordinære prisen på 11 210 poeng.

**Manuell innsamling via SAS Award Finder 0.3.3:** Åpne HA OS-appen,
velg **Mine observerte priser**, lim inn URL-en til en allerede valgt
SAS-flygning, skriv inn poengsummen per voksen og velg billettype
og retning. Appen leser dato, reiserute, bookingklasse og de valgte
flynumrene fra SAS-lenken. **Beløpet hentes ikke fra URL-en**.
Kun strukturerte opplysninger, ikke innloggingsinformasjon eller
hele søkelenken, lagres privat i
`/share/eurobonus/sas_finder/observed_points.json`.

HACS-integrasjonen viser **Antall observerte poengpriser** og
**Laveste tidligere observerte poengpris**, med metadata om når du
sist så tilbudet. Prisbudsjett og flyplassfilter gjelder også disse
manuelt lagrede observasjonene. Bruk **Sjekk søk nå** i HACS for å
oppdatere sensorene raskt etter en ny registrering.

**Begrensning:** Dette er ikke et automatisk dynamisk prissøk eller
bookinggaranti. Den bruker ikke udokumenterte SAS-booking-endepunkter,
og utløser ingen automatiske pris- eller setevarsler. SAS krever
uttrykkelig skriftlig tillatelse til automatisert innhenting av
innhold/priser fra nettsidene sine. Automatisk eksakt prissøk krever
en godkjent kilde som faktisk leverer disse ordinære billettprisene.
En **utreisepris må aldri** tolkes som prisen på hele tur-retur-reisen.

Kilde om billettyper:
https://www.sas.no/eurobonus/points-cash
Kilde om adgang til automatisert innhenting:
https://www.flysas.com/en/legal-info/website-terms-of-use
