# Travel Assistant 1.0.10 — TEST RELEASE

First Travel Assistant test distribution for HACS, replacing the legacy EuroBonus release as the latest selectable version. Requires Home Assistant 2025.1 or newer (declared minimum; runtime compatibility not yet verified).

- Package and experimental flight search, advanced filters, exact and rolling dates.
- Local shared SQLite price history, favorites, budget and price-drop alerts.
- Optional experimental Google Hotels via SerpApi; own free-tier key and storage permission required. Named hotel, city and map radius.
- HotelMonitor historical reference action, not live booking offers.
- Visual Lovelace card, price history and CSV export.

This is a test build, not a production-ready certification. Positive flight and hotel results, actual notification delivery and full HA runtime behavior are not yet verified. Confirm all prices/fees with the supplier. No migration from EuroBonus; back up HA before removing the old integration. Install via HACS, restart HA, then add Travel Assistant under Devices & services. See README and docs/dashboard.md.
