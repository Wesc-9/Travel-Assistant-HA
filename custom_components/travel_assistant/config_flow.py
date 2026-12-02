"""One config entry per independent travel watch."""
from datetime import timedelta
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .search import DEFAULTS, FEATURES, BOARDS, validate, notify_services

def schema(values):
    def field(k):
        return vol.Required(k, default=values[k])
    def optional(k):
        return vol.Optional(k, default=values.get(k, ""))
    def number(low, high):
        return vol.All(vol.Coerce(int), vol.Range(min=low, max=high))
    return vol.Schema({
        field("name"): str, field("enabled"): bool,
        optional("airports"): str, optional("countries"): str,
        optional("destination"): str, optional("hotel"): str,
        field("date_mode"): selector.SelectSelector(selector.SelectSelectorConfig(options=["fixed","rolling"], translation_key="date_mode")),
        field("start"): selector.DateSelector(), field("end"): selector.DateSelector(),
        field("lead_days"): number(0,365), field("horizon_days"): number(1,365),
        field("adults"): number(1,9), field("children"): number(0,6), field("infants"): number(0,6),
        field("nights"): number(1,60), field("nights_max"): number(0,60), field("stars"): number(0,5),
        field("guest_rating"): vol.All(vol.Coerce(float), vol.Range(min=0,max=10)),
        field("board"): selector.SelectSelector(selector.SelectSelectorConfig(options=list(BOARDS), translation_key="board")),
        field("features"): selector.SelectSelector(selector.SelectSelectorConfig(options=list(FEATURES), multiple=True, translation_key="features")),
        field("direct"): bool, field("beach"): number(-1,100000),
        field("temperature"): number(0,50), field("water_temperature"): number(0,50),
        field("centre"): number(-1,100000), field("airport_distance"): number(-1,1000),
        field("category"): selector.SelectSelector(selector.SelectSelectorConfig(options=["any","SUNBATH","CITY","SKI","EXOTIC"], translation_key="category")),
        field("budget"): number(1,10000000),
        field("budget_mode"): selector.SelectSelector(selector.SelectSelectorConfig(options=["total","per_person"], translation_key="budget_mode")),
        field("interval"): number(60,1440), optional("notify_service"): str,
    })

def defaults():
    today = dt_util.now().date()
    return {**DEFAULTS, "start": str(today), "end": str(today + timedelta(days=90))}

def errors_for(hass, data):
    try:
        validate(data, dt_util.now().date())
    except ValueError as exc:
        return {"base": str(exc) if str(exc) in ("invalid_codes","too_many_routes","invalid_dates","invalid_name","invalid_notify","invalid_nights") else "invalid_dates"}
    if any(not hass.services.has_service("notify", service) for service in notify_services(data)):
        return {"base": "invalid_notify"}
    return {}

class TravelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            user_input = {**defaults(), **user_input}
            errors = errors_for(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title=user_input["name"], data=user_input)
        return self.async_show_form(step_id="user", data_schema=schema(user_input or defaults()), errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return TravelOptionsFlow()

class TravelOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        values = {**defaults(), **self.config_entry.data, **self.config_entry.options}
        errors = {}
        if user_input is not None:
            values = {**defaults(), **user_input}
            errors = errors_for(self.hass, values)
            if not errors:
                self.hass.config_entries.async_update_entry(self.config_entry, title=values["name"])
                return self.async_create_entry(title="", data=values)
        return self.async_show_form(step_id="init", data_schema=schema(values), errors=errors)
