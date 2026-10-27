# One-off SAS login and real Offers data diagnostic

This is a **single interactive test**. It is not a production API, SAS
authorization, an automated fare scanner, or a workaround for HTTP 403.

## Why this test exists

Our previous unauthenticated request in GitHub Actions:
https://github.com/Wesc-9/Eurobonus_HA/actions/runs/40492789737
received HTTP **403**, with an HTML response rather than pricing JSON.

The open-source project `ericmj/awardflights` says its SAS Offers client
requires cookies from a logged-in SAS account. It also uses Docker and a
client designed to evade Cloudflare TLS bot defenses. This experiment **does
not copy or run any of that bypass code**.

We only want to know whether the user's own normal browser flight search
generates a standard JSON response containing `price.points` and the
correct flight details. We will not replay the request outside the browser.

## Run on your Windows PC

1. Go to the GitHub branch
   `experiment/sas-login-browser-diagnostic`, choose **Code > Download ZIP**
   and extract it.
2. Have Python 3.11+ installed from https://www.python.org/downloads/windows/
   (checking 'Add python.exe to PATH' is recommended).
3. Double-click **`experiments/sas_login/run_windows.cmd`** in the extracted
   folder. It creates an isolated Python environment and installs a
   temporary browser with Playwright. It may take a moment on first launch.
4. A browser window opens. Log in **on the SAS website in that window**
   (not in ChatGPT, GitHub, or the terminal). Search
   **TRD–ALC, departure 25 May 2027, return 4 June 2027, one adult,
   pay with points**.
5. Look at terminal output after opening the flight results page. Press
   **ENTER** in the terminal to finish. It will automatically finish after
   seven minutes. Only **sanitized** HTTP status and points/fare summaries
   should appear.

If your internet or antivirus policies prevent installing Playwright,
you can instead use these commands from a terminal:

```powershell
py -3 -m venv .sas-login-venv
.\.sas-login-venv\Scripts\python.exe -m pip install playwright
.\.sas-login-venv\Scripts\python.exe -m playwright install chromium
.\.sas-login-venv\Scripts\python.exe experiments\sas_login\browser_probe.py
```

## Safety

- The script opens a visible **nonpersistent** browser context for the user to
  log into SAS themselves. The program doesn't ask for or send a SAS password.
- No SAS cookies, session tokens, browser state, raw JSON or account
  identifiers are exported to disk or GitHub by this script.
- The listener watches browser responses for the SAS Offers URL and prints
  only the status, response format and a restricted price summary.
- It does **not** use alternate TLS fingerprints, CAPTCHA tools, proxies,
  fake user-agents, connection replay, or automated search loops.
- Do not paste sensitive authentication data into support messages.
- The user is responsible for the website terms. SAS states that automated
  extraction from its website requires express written permission:
  https://www.flysas.com/en/legal-info/website-terms-of-use

## How to interpret the test

- **HTTP 200 + JSON + 11,210 LIGHT**: We have demonstrated that the user-run
  ordinary browser sees an offer with those point details. **Not** that
  a backend HACS integration can obtain the same feed or that automated
  scanning is permitted.
- **HTTP 403 or HTML**: The request was not accessible as offer JSON;
  signing in did not solve data access in this setup.
- **No matching SAS Offers request detected**: SAS may now use a different
  URL, or no points booking search reached the Offers endpoint.
- **No 11,210 result**: The fare may have changed, the itinerary was
  different, or the parser requires adaptation. Don't manufacture a price.

The only requested user feedback is the **RESULT** section printed by the
program. Don't send cookies, bearer tokens, passwords or a browser HAR file.
