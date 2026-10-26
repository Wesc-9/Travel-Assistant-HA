# Using awardflights export in EuroBonus HA

Credit and original source: **[ericmj/awardflights](https://github.com/ericmj/awardflights)**.

The original Elixir/Phoenix project independently scans SAS bonus availability using a user's authenticated SAS session. It can export `results.csv`. This project **does not copy the program or its private API implementation**. At the time of review (26 October 2026) the repository had **no declared source license**, so its source code is not included here.

To use your own exported availability observations:

1. Run and configure awardflights **separately** using its own instructions and requirements. Respect SAS terms and account security.
2. Export `results.csv` from that app; do not upload any SAS session cookies, tokens or personal details to GitHub or to Home Assistant configurations.
3. Place that file at **`<homeassistant-config>/eurobonus/results.csv`**. Create the `eurobonus` folder if necessary.
4. In this integration choose **awardflights – importer eksportert results.csv** as your data source, select **SAS** or **Partner** to filter the export's `source` column, and configure airports, cabin, date range and trip duration.
5. Use the "Search now" Home Assistant action when you have copied a newer export. Home Assistant will only re-read the local file; **the integration cannot initiate an awardflights SAS scan**.

Supported upstream CSV columns: `source,departure,arrival,date,booking_class,cabin,available_tickets,points,carriers,operating_carriers,departure_time,arrival_time,duration,segments,stops,timestamp`. A recent export is recommended; stale results may no longer be bookable.

### Copyright and contribution

This is an independently written interoperability adapter based on the public documented data format, without copying upstream implementation logic. Users remain responsible for their own exports. Submit improvements back to the original project when useful, and credit the original author.

If the upstream author later chooses a source license, we may review whether a broader optional integration is appropriate. Until then, we do **not** bundle code or automatic SAS credential collection.
