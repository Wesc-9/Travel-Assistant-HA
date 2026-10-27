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
HACS_CONFIG = Path("/share/eurobonus/scanner_settings.json")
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
    destinations = list(dict.fromkeys(
        v.strip().upper() for v in str(options.get("auto_destinations", "ALC")).split(",")
        if v.strip()
    ))
    if not 1 <= len(destinations) <= 8 or any(
        not AIRPORT.fullmatch(airport) for airport in destinations
    ):
        raise AddonConfigurationError(
            "Velg 1–8 ankomstflyplasser, f.eks. ALC eller ALC,AGP."
        )
    route_pairs = options.get("route_pairs")
    if route_pairs is not None:
        if not isinstance(route_pairs, list) or not 1 <= len(route_pairs) <= 8:
            raise AddonConfigurationError("Forventet 1–8 rutepar fra HACS.")
        if any(
            not isinstance(pair, str)
            or not re.fullmatch(r"[A-Z]{3}:[A-Z]{3}", pair)
            or pair.split(":")[0] == pair.split(":")[1]
            for pair in route_pairs
        ) or len(route_pairs) != len(set(route_pairs)):
            raise AddonConfigurationError("Ugyldige rutepar fra HACS.")
    else:
        route_pairs = [
            f"{origin}:{destination}"
            for origin in airports for destination in destinations
            if origin != destination
        ]
    if len(route_pairs) > 8:
        raise AddonConfigurationError("Maks åtte flyplasspar for automatisk skanning.")
    try:
        refresh = int(options.get("network_refresh_hours", 2))
        watch_minutes = int(options.get("watch_refresh_minutes", 30))
        budget = int(options.get("daily_request_budget", 100))
    except (ValueError, TypeError) as exc:
        raise AddonConfigurationError("Ugyldig intervall eller dagsgrense.") from exc
    if not 1 <= refresh <= 24 or not 15 <= watch_minutes <= 240 or not 20 <= budget <= 500:
        raise AddonConfigurationError(
            "Nettverksintervall 1–24 timer, overvåking 15–240 minutter, "
            "dagsgrense 20–500."
        )
    if not isinstance(options.get("scheduler_enabled", False), bool) or not isinstance(
        options.get("scan_on_start", False), bool
    ):
        raise AddonConfigurationError("Automatisk skanner og skann ved start må være av/på.")
    skyteam_enabled = options.get("skyteam_enabled", False)
    if not isinstance(skyteam_enabled, bool):
        raise AddonConfigurationError("SkyTeam må være på eller av.")
    api_key = str(options.get("seats_aero_api_key") or "").strip()
    if len(api_key) > 500 or any(ch.isspace() for ch in api_key):
        raise AddonConfigurationError("Ugyldig Seats.aero API-nøkkel.")
    sources = [
        x.strip().lower() for x in str(
            options.get("skyteam_sources", "flyingblue")
        ).split(",") if x.strip()
    ]
    allowed_sources = {"flyingblue", "delta", "virginatlantic"}
    if not sources or len(sources) > 3 or any(
        source not in allowed_sources for source in sources
    ):
        raise AddonConfigurationError("Ukjent SkyTeam-program.")
    try:
        skyteam_budget = int(options.get("seats_aero_daily_budget", 100))
        skyteam_horizon = int(options.get("skyteam_lookahead_days", 60))
    except (ValueError, TypeError) as exc:
        raise AddonConfigurationError("Ugyldig SkyTeam-grense.") from exc
    if not 20 <= skyteam_budget <= 500 or not 1 <= skyteam_horizon <= 90:
        raise AddonConfigurationError("SkyTeam: dagsgrense 20–500, søkedager 1–90.")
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
        "AF_HA_DESTINATIONS": ",".join(destinations),
        "AF_HA_ROUTE_PAIRS": ",".join(route_pairs),
        "AF_HA_SCAN_ON_START": (
            "true" if options.get("scan_on_start", False) else "false"
        ),
        "AF_PROVIDER": "sas_direct",
        "AF_HA_SKYTEAM_ENABLED": "true" if skyteam_enabled else "false",
        "AF_HA_SKYTEAM_HORIZON_DAYS": str(skyteam_horizon),
        "AF_SEATS_AERO_API_KEY": api_key,
        "AF_SKYTEAM_SOURCES": ",".join(dict.fromkeys(sources)),
        "AF_SEATS_AERO_DAILY_BUDGET": str(skyteam_budget),
        "AF_BASIC_AUTH_USER": username,
        "AF_BASIC_AUTH_PASS": password,
        "AF_HEADLESS": "true",
        "AF_BROWSER_CHANNEL": "chrome",
        "AF_SCHEDULER_ENABLED": (
            "true" if options.get("scheduler_enabled", False) else "false"
        ),
        "AF_NETWORK_REFRESH_HOURS": str(refresh),
        "AF_WATCH_REFRESH_MINUTES": str(watch_minutes),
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
        # Non-secret settings can be managed in EuroBonus HA's HACS options.
        # Keep Supervisor's auth_username/auth_password as the ONLY auth source.
        if HACS_CONFIG.is_file():
            shared = json.loads(HACS_CONFIG.read_text(encoding="utf-8"))
            permitted = {
                "home_airports", "auto_destinations", "scheduler_enabled",
                "scan_on_start", "network_refresh_hours",
                "watch_refresh_minutes", "daily_request_budget",
                "route_pairs", "fare_reference_version",
                "route_reference_points", "skyteam_enabled",
                "skyteam_lookahead_days",
            }
            if not isinstance(shared, dict) or set(shared) - permitted:
                raise AddonConfigurationError(
                    "Ugyldig HACS-skannerkonfigurasjon. Kontroller Konfigurer i EuroBonus HA."
                )
            options = {**options, **shared}
            print(
                "[EuroBonus HA] Bruker flyplasser og skanneplan fra HACS-integrasjonen.",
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
        f"automatiske søk={env['AF_SCHEDULER_ENABLED']}, "
        f"oppstartsskann={env['AF_HA_SCAN_ON_START']}, "
        f"destinasjoner={env['AF_HA_DESTINATIONS']}). "
        "Søkeresultatene lagres i /share/eurobonus/sas_finder/award_finder.db.",
        flush=True,
    )
    argv = [
        ORIGINAL_ENTRYPOINT, "uvicorn", "ha_site:app",
        "--host", "0.0.0.0", "--port", "8617",
    ]
    os.execve(ORIGINAL_ENTRYPOINT, argv, env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
