"""UI-only installation: no HACS add-on, Docker or external local service."""
from __future__ import annotations

from datetime import date, time
import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import (
    TextSelector, TextSelectorConfig, TextSelectorType,
)

from .const import DOMAIN, DEFAULTS, CABINS, MAX_DATE_RANGE
from .transport import validate_authorized_url, FeedError


def _iata(value: str) -> str:
    normalized = str(value).strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", normalized):
        raise vol.Invalid("airport")
    return normalized


def validate_options(values: dict) -> dict:
    item = {**DEFAULTS, **values}
    item["origin"] = _iata(item["origin"])
    item["destination"] = _iata(item["destination"])
    if item["origin"] == item["destination"]:
        raise vol.Invalid("same_airport")
    if item["cabin"] not in CABINS:
        raise vol.Invalid("cabin")
    if not 1 <= int(item["passengers"]) <= 9:
        raise vol.Invalid("passengers")
    if not 1 <= int(item["lookahead_days"]) <= MAX_DATE_RANGE:
        raise vol.Invalid("lookahead")
    if not 1 <= int(item["batch_days"]) <= 20:
        raise vol.Invalid("batch")
    if not 8 <= int(item["max_requests_per_day"]) <= 150:
        raise vol.Invalid("budget")
    if int(item["batch_days"]) > int(item["max_requests_per_day"]):
        raise vol.Invalid("budget")
    if not 15 <= int(item["scan_interval_minutes"]) <= 240:
        raise vol.Invalid("interval")
    if not 0 <= int(item["max_points"]) <= 2_000_000:
        raise vol.Invalid("points")
    first, last = item["date_from"], item["date_to"]
    if bool(first) != bool(last):
        raise vol.Invalid("dates")
    try:
        if first and date.fromisoformat(first) > date.fromisoformat(last):
            raise vol.Invalid("dates")
        if item["return_date"] and date.fromisoformat(item["return_date"]) < date.today():
            raise vol.Invalid("return_date")
        time.fromisoformat(item["scan_start"])
        time.fromisoformat(item["scan_end"])
    except ValueError as exc:
        raise vol.Invalid("dates") from exc
    if item["scan_start"] == item["scan_end"]:
        raise vol.Invalid("window")
    try:
        validate_authorized_url(item["offer_feed_url"])
    except FeedError as exc:
        raise vol.Invalid("provider_url") from exc
    sources = [x.strip().lower() for x in item["skyteam_sources"].split(",") if x.strip()]
    if not sources or not set(sources).issubset({"flyingblue", "delta", "virginatlantic"}):
        raise vol.Invalid("skyteam_sources")
    item["skyteam_sources"] = ",".join(dict.fromkeys(sources))
    if not isinstance(item["enable_eurobonus_awards"], bool):
        raise vol.Invalid("enable_eurobonus_awards")
    if not isinstance(item["notify_initial_matches"], bool):
        raise vol.Invalid("notify_initial_matches")
    if not 7 <= int(item["seats_window_days"]) <= 60:
        raise vol.Invalid("seats_window_days")
    if not 1 <= int(item["max_trip_checks_per_scan"]) <= 15:
        raise vol.Invalid("max_trip_checks_per_scan")
    if not 0 <= int(item["max_stops"]) <= 5:
        raise vol.Invalid("max_stops")
    if not isinstance(item["enable_skyteam"], bool):
        raise vol.Invalid("enable_skyteam")
    notifier = str(item["notify_service"] or "").strip()
    if notifier and not re.fullmatch(r"mobile_app_[a-z0-9_]{1,96}", notifier):
        raise vol.Invalid("notify_service")
    item["notify_service"] = notifier
    return item


def schema(settings: dict) -> vol.Schema:
    # Token selectors protect the entered API keys from ordinary text UI.
    password = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
    return vol.Schema({
        vol.Required("origin", default=settings["origin"]): str,
        vol.Required("destination", default=settings["destination"]): str,
        vol.Required("date_from", default=settings["date_from"]): str,
        vol.Required("date_to", default=settings["date_to"]): str,
        vol.Required("return_date", default=settings["return_date"]): str,
        vol.Required("lookahead_days", default=settings["lookahead_days"]): vol.All(vol.Coerce(int),vol.Range(min=1,max=365)),
        vol.Required("cabin", default=settings["cabin"]): vol.In(CABINS),
        vol.Required("passengers", default=settings["passengers"]): vol.All(vol.Coerce(int),vol.Range(min=1,max=9)),
        vol.Required("max_points", default=settings["max_points"]): vol.All(vol.Coerce(int),vol.Range(min=0,max=2_000_000)),
        vol.Required("offer_feed_url", default=settings["offer_feed_url"]): str,
        vol.Optional("offer_feed_token", default=""): password,
        vol.Required("enable_eurobonus_awards", default=settings["enable_eurobonus_awards"]): bool,
        vol.Required("seats_window_days", default=settings["seats_window_days"]): vol.All(vol.Coerce(int),vol.Range(min=7,max=60)),
        vol.Required("max_trip_checks_per_scan", default=settings["max_trip_checks_per_scan"]): vol.All(vol.Coerce(int),vol.Range(min=1,max=15)),
        vol.Required("max_stops", default=settings["max_stops"]): vol.All(vol.Coerce(int),vol.Range(min=0,max=5)),
        vol.Required("notify_initial_matches", default=settings["notify_initial_matches"]): bool,
        vol.Required("enable_skyteam", default=settings["enable_skyteam"]): bool,
        vol.Optional("skyteam_api_key", default=""): password,
        vol.Required("skyteam_sources", default=settings["skyteam_sources"]): str,
        vol.Required("scan_start", default=settings["scan_start"]): str,
        vol.Required("scan_end", default=settings["scan_end"]): str,
        vol.Required("scan_interval_minutes", default=settings["scan_interval_minutes"]): vol.All(vol.Coerce(int),vol.Range(min=15,max=240)),
        vol.Required("batch_days", default=settings["batch_days"]): vol.All(vol.Coerce(int),vol.Range(min=1,max=20)),
        vol.Required("max_requests_per_day", default=settings["max_requests_per_day"]): vol.All(vol.Coerce(int),vol.Range(min=8,max=150)),
        vol.Required("notify_service", default=settings["notify_service"]): str,
    })


def merged_with_old_secrets(base: dict, proposed: dict) -> dict:
    result = {**base, **proposed}
    for name in ("offer_feed_token", "skyteam_api_key"):
        if not proposed.get(name):
            result[name] = base.get(name, "")
    return result


class EuroBonusFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 2

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                data = validate_options(merged_with_old_secrets(DEFAULTS, user_input))
            except (vol.Invalid, ValueError) as exc:
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(
                    title=f"EuroBonus {data['origin']} – {data['destination']}", data=data
                )
        return self.async_show_form(
            step_id="user", data_schema=schema(DEFAULTS), errors=errors
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return EuroBonusOptionsFlow()


class EuroBonusOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        previous = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}
        errors = {}
        if user_input is not None:
            try:
                data = validate_options(merged_with_old_secrets(previous, user_input))
            except (vol.Invalid, ValueError):
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(title="", data=data)
        return self.async_show_form(
            step_id="init", data_schema=schema(previous), errors=errors
        )
