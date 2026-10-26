# EuroBonus HA v0.5.5 – automatisk tredjekilde: SAS Award Finder

- Fjernet den manuelle Bonussøk-knappen fra v0.5.4, slik brukeren ønsket.
- Lagt til **SAS Award Finder – lokal database** som selvstendig datakilde. EuroBonus HA leser automatisk fra en separat installasjons SQLite-database ved hver ordinære oppdatering.
- Velg kilden via **Konfigurer → Datakilde**, alene eller sammen med Seats.aero og den eksisterende awardflights CSV-kilden.
- Flere avreise- og destinasjonsflyplasser støttes; bare faktisk observerte seter vises.
- Sikkerhet: databasetilgang er skrivebeskyttet, med fast monteringsplassering under Home Assistant-konfigurasjonen, uten SAS-innlogging eller udokumenterte forespørsler fra denne integrasjonen.
- Datakvalitet: avviser manglende/utdaterte (eldre enn 48 timer) observasjoner. Ruter som ikke er skannet, rapporteres som ukontrollert i stedet for «ingen ledige seter».
- SAS Award Finder lagrer ikke reelle poengsitater i `award_current`. EuroBonus HA markerer derfor prisen som estimert fra SAS-pristabellen og sender **ikke** nye-tilbud- eller prisfallsvarsler basert på denne tredjekilden.
- Regresjonstester for reelle SQLite-tabellnavn, ferskhet, flere ruter, seteantall og ingen oppdiktet pris.

**Krever egen installasjon:** SAS Award Finder må kjøres separat, og databasen må være tilgjengelig på `<HA config>/eurobonus/sas_award_finder.db`. Har datakilden ikke tilgang, fungerer Seats.aero fortsatt i kombinasjonsmodus. Ingen bestilling hos SAS er bekreftet.
