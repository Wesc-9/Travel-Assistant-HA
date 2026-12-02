# Travel Assistant 1.0.26 — TEST RELEASE

- Shared SerpApi account setup before creating any hotel watch; locally verified free-plan access and storage confirmation.
- Separate hotel dashboard section with multiple hotel watches, results, favorites, history and search plan.
- Exact dates, flexible check-in ±0–30 days, date ranges and undated searches.
- All 13 hotel sales markets selectable. Bounded rotating batches (5 exact / 2 flexible) and persisted progress; checked stays shown in diagnostics. Undated searches sample weekly, flexible durations sample minimum, midpoint and maximum.
- Existing city, name, radius, star, rating, amenities and budget filters retained.
- Existing per-watch keys remain fallback; new watches reuse shared credentials. Global cap 200 attempts / rolling 31 days retained.
- No new paid services or package/flight providers. The displayed results are the latest checked batch; exhaustive coverage, fair quota allocation across all watches and combined price calendar are not implemented.
- Unit tests and static checks required. Live Home Assistant and real SerpApi testing still pending; do not treat this as a validated production release.
- Restart HA and update the dashboard YAML and JS resource version to 1.0.26.
