"""UI setup and options for an anonymous EuroBonus search watch."""
from __future__ import annotations

from datetime import date, timedelta
import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectOptionDict

from .standards import SAS_CATEGORIES, SAS_CATEGORY_LABELS, PARTNER_ZONES
from .const import (
    CONF_DATA_SOURCE, CONF_AUTO_ZONE, CONF_TRIP_TYPE, CONF_MIN_NIGHTS, CONF_MAX_NIGHTS,
    CONF_VOUCHER, CONF_TAXES_NOK, CONF_EXTRA_CASH_NOK, CONF_MAX_CASH_NOK,
    CONF_MIN_SAVING_PERCENT, CONF_NOTIFY_PRICE_DROPS,
    CONF_FARE_PROGRAM, CONF_SAS_CATEGORY,
    CONF_PARTNER_ORIGIN_ZONE, CONF_PARTNER_DESTINATION_ZONE,
    CONF_STANDARD_MODE, CONF_ONLY_BELOW_STANDARD,
    CABINS, CONF_CABIN, CONF_DESTINATIONS, CONF_END_DATE, CONF_INTERVAL,
    CONF_LOOKAHEAD, CONF_MAX_POINTS, CONF_MIN_POINTS, CONF_DEAL_THRESHOLD,
    CONF_REFERENCE_POINTS, CONF_ONLY_DEALS, CONF_NOTIFY_ONLY_DEALS,
    CONF_NOTIFY, CONF_ORIGINS,
    CONF_PASSENGERS, CONF_START_DATE, DEFAULTS, DOMAIN, MAX_SEARCH_DAYS,
)


def validate(values: dict) -> dict:
    """Validate preferences; never request or store airline login details."""
    result = {**DEFAULTS, **values}
    for key in (CONF_ORIGINS, CONF_DESTINATIONS):
        parts = [x.strip().upper() for x in str(result[key]).split(",") if x.strip()]
        if not 1 <= len(parts) <= 8 or any(not re.fullmatch(r"[A-Z]{3}", x) for x in parts):
            raise ValueError("airports")
        result[key] = ",".join(dict.fromkeys(parts))
    if set(result[CONF_ORIGINS].split(",")) & set(result[CONF_DESTINATIONS].split(",")):
        raise ValueError("same_airport")
    start_text, end_text = result[CONF_START_DATE].strip(), result[CONF_END_DATE].strip()
    if bool(start_text) != bool(end_text):
        raise ValueError("dates")
    if start_text:
        try:
            start, end = date.fromisoformat(start_text), date.fromisoformat(end_text)
        except ValueError as err:
            raise ValueError("dates") from err
        if start < date.today() or end < start or end > date.today() + timedelta(days=MAX_SEARCH_DAYS):
            raise ValueError("date_range")
    if not (1 <= int(result[CONF_LOOKAHEAD]) <= MAX_SEARCH_DAYS):
        raise ValueError("date_range")
    if not (1 <= int(result[CONF_PASSENGERS]) <= 9):
        raise ValueError("passengers")
    if int(result[CONF_MIN_POINTS]) and int(result[CONF_MAX_POINTS]) and int(result[CONF_MIN_POINTS]) > int(result[CONF_MAX_POINTS]):
        raise ValueError("point_range")
    if int(result[CONF_DEAL_THRESHOLD]) < 0 or int(result[CONF_REFERENCE_POINTS]) < 1:
        raise ValueError("point_range")
    if result[CONF_FARE_PROGRAM] not in ("sas", "partner") or result[CONF_STANDARD_MODE] not in ("official", "custom"):
        raise ValueError("standard")
    if result[CONF_SAS_CATEGORY] not in SAS_CATEGORIES:
        raise ValueError("standard")
    if (result[CONF_PARTNER_ORIGIN_ZONE] not in PARTNER_ZONES or
            result[CONF_PARTNER_DESTINATION_ZONE] not in PARTNER_ZONES):
        raise ValueError("standard")
    if result[CONF_DATA_SOURCE] not in ("seats_mcp","awardflights_csv"):
        raise ValueError("source")
    if result[CONF_TRIP_TYPE] not in ("one_way","round_trip"):
        raise ValueError("trip")
    if not (1 <= int(result[CONF_MIN_NIGHTS]) <= int(result[CONF_MAX_NIGHTS]) <= 30):
        raise ValueError("trip")
    if result[CONF_VOUCHER] and int(result[CONF_PASSENGERS]) != 2:
        raise ValueError("voucher")
    if result[CONF_ONLY_DEALS] and not int(result[CONF_DEAL_THRESHOLD]):
        raise ValueError("point_range")
    if int(result[CONF_INTERVAL]) < 6:
        raise ValueError("interval")
    return result


def schema(defaults: dict) -> vol.Schema:
    """Build the same form for setup and later editing."""
    return vol.Schema({
        vol.Required(CONF_ORIGINS, default=defaults[CONF_ORIGINS]): str,
        vol.Required(CONF_DESTINATIONS, default=defaults[CONF_DESTINATIONS]): str,
        vol.Required(CONF_DATA_SOURCE, default=defaults[CONF_DATA_SOURCE]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value="seats_mcp",label="Seats.aero – gratis offentlig MCP"),
                SelectOptionDict(value="awardflights_csv",label="awardflights – importer eksportert results.csv"),
            ])
        ),
        vol.Required(CONF_CABIN, default=defaults[CONF_CABIN]): vol.In(CABINS),
        vol.Required(CONF_TRIP_TYPE, default=defaults[CONF_TRIP_TYPE]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value="one_way",label="Kun én vei"),
                SelectOptionDict(value="round_trip",label="Tur-retur"),
            ])
        ),
        vol.Required(CONF_MIN_NIGHTS, default=defaults[CONF_MIN_NIGHTS]): vol.All(vol.Coerce(int),vol.Range(min=1,max=30)),
        vol.Required(CONF_MAX_NIGHTS, default=defaults[CONF_MAX_NIGHTS]): vol.All(vol.Coerce(int),vol.Range(min=1,max=30)),
        vol.Required(CONF_AUTO_ZONE, default=defaults[CONF_AUTO_ZONE]): bool,
        vol.Required(CONF_PASSENGERS, default=defaults[CONF_PASSENGERS]): vol.All(vol.Coerce(int), vol.Range(min=1, max=9)),
        vol.Required(CONF_LOOKAHEAD, default=defaults[CONF_LOOKAHEAD]): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
        vol.Optional(CONF_START_DATE, default=defaults[CONF_START_DATE]): str,
        vol.Optional(CONF_END_DATE, default=defaults[CONF_END_DATE]): str,
        vol.Required(CONF_MIN_POINTS, default=defaults[CONF_MIN_POINTS]): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Required(CONF_MAX_POINTS, default=defaults[CONF_MAX_POINTS]): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Required(CONF_FARE_PROGRAM, default=defaults[CONF_FARE_PROGRAM]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value="sas", label="SAS Bonus – én vei"),
                SelectOptionDict(value="partner", label="Partnerbonus – 60 % av tur-retur"),
            ])
        ),
        vol.Required(CONF_SAS_CATEGORY, default=defaults[CONF_SAS_CATEGORY]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value=k, label=v) for k, v in SAS_CATEGORY_LABELS.items()
            ])
        ),
        vol.Required(CONF_PARTNER_ORIGIN_ZONE, default=defaults[CONF_PARTNER_ORIGIN_ZONE]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value=k, label=v) for k, v in PARTNER_ZONES.items()
            ])
        ),
        vol.Required(CONF_PARTNER_DESTINATION_ZONE, default=defaults[CONF_PARTNER_DESTINATION_ZONE]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value=k, label=v) for k, v in PARTNER_ZONES.items()
            ])
        ),
        vol.Required(CONF_STANDARD_MODE, default=defaults[CONF_STANDARD_MODE]): SelectSelector(
            SelectSelectorConfig(options=[
                SelectOptionDict(value="official", label="SAS – offisiell poengtabell"),
                SelectOptionDict(value="custom", label="Egen sammenligningspris"),
            ])
        ),
        vol.Required(CONF_ONLY_BELOW_STANDARD, default=defaults[CONF_ONLY_BELOW_STANDARD]): bool,
        vol.Required(CONF_DEAL_THRESHOLD, default=defaults[CONF_DEAL_THRESHOLD]): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Required(CONF_REFERENCE_POINTS, default=defaults[CONF_REFERENCE_POINTS]): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Required(CONF_ONLY_DEALS, default=defaults[CONF_ONLY_DEALS]): bool,
        vol.Required(CONF_NOTIFY_ONLY_DEALS, default=defaults[CONF_NOTIFY_ONLY_DEALS]): bool,
        vol.Required(CONF_MIN_SAVING_PERCENT, default=defaults[CONF_MIN_SAVING_PERCENT]): vol.All(vol.Coerce(int),vol.Range(min=0,max=99)),
        vol.Required(CONF_VOUCHER, default=defaults[CONF_VOUCHER]): bool,
        vol.Required(CONF_TAXES_NOK, default=defaults[CONF_TAXES_NOK]): vol.All(vol.Coerce(int),vol.Range(min=0)),
        vol.Required(CONF_EXTRA_CASH_NOK, default=defaults[CONF_EXTRA_CASH_NOK]): vol.All(vol.Coerce(int),vol.Range(min=0)),
        vol.Required(CONF_MAX_CASH_NOK, default=defaults[CONF_MAX_CASH_NOK]): vol.All(vol.Coerce(int),vol.Range(min=0)),
        vol.Required(CONF_NOTIFY_PRICE_DROPS, default=defaults[CONF_NOTIFY_PRICE_DROPS]): bool,
        vol.Required(CONF_INTERVAL, default=defaults[CONF_INTERVAL]): vol.All(vol.Coerce(int), vol.Range(min=6, max=48)),
        vol.Required(CONF_NOTIFY, default=defaults[CONF_NOTIFY]): bool,
    })


class EurobonusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure separate route watches as separate HA integration entries."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                validated = validate(user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                await self.async_set_unique_id(
                    "|".join(str(validated[key]) for key in (
                        CONF_ORIGINS, CONF_DESTINATIONS, CONF_CABIN,
                        CONF_START_DATE, CONF_END_DATE, CONF_TRIP_TYPE,
                    ))
                )
                self._abort_if_unique_id_configured()
                title = f"{validated[CONF_ORIGINS]} → {validated[CONF_DESTINATIONS]} ({validated[CONF_CABIN]})"
                return self.async_create_entry(title=title, data=validated)
        return self.async_show_form(step_id="user", data_schema=schema(DEFAULTS), errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return EurobonusOptionsFlow()


class EurobonusOptionsFlow(config_entries.OptionsFlow):
    """Edit a watch without removing and adding it again."""

    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                values = validate(user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                return self.async_create_entry(title="", data=values)
        defaults = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=schema(defaults), errors=errors)
