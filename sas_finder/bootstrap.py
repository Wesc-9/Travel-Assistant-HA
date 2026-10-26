"""Home Assistant OS wrapper for the independent SAS Award Finder image.

No SAS credentials, login tokens, or upstream source code are handled here.
Only a trusted, local source image is started with bounded settings.
Basic auth is mandatory because the upstream app may be exposed on LAN.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys

OPTIONS = Path("/data/options.json")
DATA_ROOT = Path("/share/eurobonus/sas_finder")
CONFIG_ROOT = Path("/data/sas_finder_config")
ORIGINAL_ENTRYPOINT = "/usr/local/bin/docker-entrypoint.sh"
AIRPORT = re.compile(r"^[A-Z]{3}$")
USERNAME = re.compile(r"^[A-Za-z0-9_-]{3,64}$")


class AddonConfigurationError(ValueError):
    """Configuration is unsafe or incomplete."""


def build_env(options: dict, parent: dict | None = None) -> dict:
    """Return upstream AF_* environment from validated HA app options."""
    airports = list(dict.fromkeys(
        v.strip().upper() for v in str(options.get("home_airports", "TRD")).split(",")
        if v.strip()
    ))
    if not 1 <= len(airports) <= 8 or any(
        not AIRPORT.fullmatch(airport) for airport in airports
    ):
        raise AddonConfigurationError(
            "Velg 1–8 flyplasser, f.eks. TRD eller TRD,OSL."
        )
    username = str(options.get("auth_username", "")).strip()
    password = str(options.get("auth_password", ""))
    if not USERNAME.fullmatch(username):
        raise AddonConfigurationError(
            "Brukernavn må ha 3–64 tegn (bokstaver, tall, _ eller -)."
        )
    if len(password) < 12 or password.isspace():
        raise AddonConfigurationError(
            "Sett et passord med minst 12 tegn i appens konfigurasjon "
            "FØR du starter appen. Ikke bruk SAS-passordet."
        )
    try:
        refresh = int(options.get("network_refresh_hours", 12))
        budget = int(options.get("daily_request_budget", 100))
    except (ValueError, TypeError) as exc:
        raise AddonConfigurationError("Ugyldig intervall eller dagsgrense.") from exc
    if not 6 <= refresh <= 24 or not 20 <= budget <= 500:
        raise AddonConfigurationError("Intervall må være 6–24 timer; dagsgrense 20–500.")
    if not isinstance(options.get("scheduler_enabled", False), bool):
        raise AddonConfigurationError("Automatisk skanner må velges som av/på.")
    # Whitelist only our intended AF configuration. Preserve other upstream
    # system variables, but ensure any pre-existing AF_* cannot override HA.
    env = {
        k: v for k, v in (parent or os.environ).items()
        if not k.startswith("AF_")
    }
    env.update({
        "AF_DATA_DIR": str(DATA_ROOT),
        "AF_CONFIG_DIR": str(CONFIG_ROOT),
        "AF_PORT": "8617",
        "AF_HOME_AIRPORTS": ",".join(airports),
        "AF_PROVIDER": "sas_direct",
        "AF_BASIC_AUTH_USER": username,
        "AF_BASIC_AUTH_PASS": password,
        "AF_HEADLESS": "true",
        "AF_BROWSER_CHANNEL": "chrome",
        "AF_SCHEDULER_ENABLED": (
            "true" if options.get("scheduler_enabled", False) else "false"
        ),
        "AF_NETWORK_REFRESH_HOURS": str(refresh),
        "AF_WATCH_REFRESH_MINUTES": "120",
        "AF_DAILY_REQUEST_BUDGET": str(budget),
        "AF_FETCH_MIN_INTERVAL_S": "8",
        "AF_FETCH_MAX_INTERVAL_S": "15",
        "AF_EXPLORE_SWEEP_BUDGET": "0",
    })
    return env


def main() -> int:
    try:
        options = json.loads(OPTIONS.read_text(encoding="utf-8"))
        if not isinstance(options, dict):
            raise AddonConfigurationError("Home Assistant app options er ugyldige.")
        print(
            "[EuroBonus HA] Leser appkonfigurasjon: "
            f"avreiseflyplasser={options.get('home_airports', 'TRD')}, "
            f"brukernavn={options.get('auth_username', '<mangler>')}, "
            f"passord={'satt' if options.get('auth_password') else 'MANGLER'}, "
            f"planlagte søk={'på' if options.get('scheduler_enabled') else 'av'}.",
            flush=True,
        )
        env = build_env(options)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(
            f"[EuroBonus HA] OPPSTART STOPPET – KONFIGURASJON: {exc}. "
            "Åpne Innstillinger → Apper → EuroBonus SAS Award Finder "
            "→ Konfigurasjon, angi brukernavn og et unikt passord "
            "på minst 12 tegn, lagre og start på nytt.",
            file=sys.stderr,
            flush=True,
        )
        return 2
    try:
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        CONFIG_ROOT.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"[EuroBonus HA] Fikk ikke skrive til delte data: {exc}", file=sys.stderr)
        return 3

    print(
        "[EuroBonus HA] Starter SAS Award Finder "
        f"(flyplasser={env['AF_HOME_AIRPORTS']}, "
        f"automatiske søk={env['AF_SCHEDULER_ENABLED']}). "
        "Søkeresultatene lagres i /share/eurobonus/sas_finder/award_finder.db.",
        flush=True,
    )
    argv = [
        ORIGINAL_ENTRYPOINT, "uvicorn", "app.main:app",
        "--host", "0.0.0.0", "--port", "8617",
    ]
    os.execve(ORIGINAL_ENTRYPOINT, argv, env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
