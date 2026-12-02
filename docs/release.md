# Release checklist

The integration is currently a development build. Do not mark it production ready until runtime testing has passed.

1. Review all Git history, archived branches, tags, releases, issues, Actions artifacts and repository metadata for private information before making the repository public. A public clean-history mirror is an alternative if old history must stay private. Do not delete historical refs without approval.
2. Confirm repository owner chooses an appropriate license before public redistribution; no license is assigned here.
3. Ensure unit tests, JavaScript syntax and hassfest pass. Run HACS validation on the public repository; catalog-specific metadata/brand/license checks may need additional work.
4. Install the exact commit on a disposable or test Home Assistant installation; exercise config flow, multiple filters, notification, pause, reload, favorites, database migration, history and dashboard.
5. Check that no old EuroBonus release will be selected as the latest release.
6. Manually run the workflow **Publish tested release** on main after completing the runtime check. It creates a GitHub release matching manifest.version and refuses private repositories. The workflow runs unit/format/syntax checks first. It does not prove live HA compatibility.
7. Test the README HACS badge against a real HACS installation. Custom repository installation is separate from inclusion in the official HACS default catalog.

Minimum HA version declared in hacs.json: 2025.1.0 (not yet verified at runtime). Keep the archive database outside the integration directory.

## First HACS test release: v1.0.10
The dedicated **Publish Travel Assistant 1.0.10 test release** workflow is triggered by the commit adding it, or manually from Actions. It runs isolated Python unit tests, JSON parsing, integration structure and JS syntax checks before publishing the exact tested commit as a normal GitHub release labeled TEST RELEASE so HACS does not default to legacy EuroBonus. This is explicitly not a claim of HA runtime validation. It does not delete old releases, tags, branches or user data. The production release checklist above remains in force for future production releases. If the test workflow fails, do not bypass its checks; fix the failure and rerun. If a manual installation is needed, use main (development) rather than any v0.x release.
