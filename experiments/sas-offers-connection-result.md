# SAS Offers connectivity: 27 October 2026

## Actual one-shot test

GitHub Actions diagnostic: https://github.com/Wesc-9/Eurobonus_HA/actions/runs/40492789737

- Candidate route: TRD → ALC, departure 2027-05-25, one adult, `bookingFlow=points`.
- Host/API path followed the interface documented in ericmj/awardflights SasOffersApi.
- Exactly **one** ordinary HTTPS GET was made, without SAS login/session cookies,
  browser impersonation, retry loop, or anti-bot circumvention.
- Actual response: **HTTP 403**, **Content-Type: text/html; charset=UTF-8**.
- No valid `outboundFlights` JSON, no observed real-time points amount and
  **no live verification of the 11 210-point fare**.

## Interpretation

- The public unauthenticated endpoint is not available to this GitHub runner.
- This is a **connectivity/access failure**, NOT 'no availability'.
- The previous offline Awardflights parsing regressions (26 tests) passed,
  but those tests do not demonstrate access to SAS data.
- The main source project requires a logged-in SAS session, and has a separate
  Docker-based HTTP/TLS impersonation workaround. Its use is not evidence of a
  stable or authorized HACS direct API.

## Production gate

The HACS-only v2 code must not be presented as having a working real-time SAS
pricing provider until a permitted, successfully authenticated price feed
actually returns a fare with `price.points`, fare family (LIGHT versus
BONUS), operating flight segments and a timestamp.

No code was deployed to `main` or `release` by this experiment.
Existing Home Assistant add-on must not be uninstalled based on this test.

SAS website terms prohibit automated access/collection absent express written
permission; do not assume a simple unauthenticated test authorizes scanning.
