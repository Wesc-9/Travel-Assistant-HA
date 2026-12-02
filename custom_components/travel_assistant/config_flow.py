"""One saved watch per config entry; travel-type-specific filters."""
from datetime import timedelta
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .search import DEFAULTS, FEATURES, BOARDS, validate, notify_services
from .locations import airport_options, country_options, selected_codes, canonical_codes
from .climate import SETTINGS as CLIMATE_SETTINGS
from .form_input import flatten_form, mobile_options, mobile_services

def defaults():
    today=dt_util.now().date()
    return {**DEFAULTS,"start":str(today),"end":str(today+timedelta(days=90))}

def select(options,key,multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(options=list(options),translation_key=key,multiple=multiple))

def schema(values,hass):
    def field(k):
        return vol.Required(k,default=values[k])
    def optional(k):
        return vol.Optional(k,default=values.get(k,""))
    def number(low,high):
        return selector.NumberSelector(selector.NumberSelectorConfig(min=low,max=high,step=1,mode=selector.NumberSelectorMode.BOX))
    def mobile_field():
        options=mobile_options(hass.services.async_services().get('notify',{}),values.get('notify_service',''))
        return {vol.Optional('notify_service',default=mobile_services(values.get('notify_service',''))):selector.SelectSelector(selector.SelectSelectorConfig(options=options,multiple=True,mode=selector.SelectSelectorMode.DROPDOWN))}
    def climate_fields():
        def climate_slider(k,low,high,unit):
            return (vol.Required(k,default=values.get(k,CLIMATE_SETTINGS[k])),selector.NumberSelector(selector.NumberSelectorConfig(min=low,max=high,step=1,unit_of_measurement=unit,mode=selector.NumberSelectorMode.SLIDER)))
        return {vol.Required("climate_source",default=values.get("climate_source","provider")):select(["provider","historical"],"climate_source"),
                vol.Required("climate_noncommercial_confirmed",default=values.get("climate_noncommercial_confirmed",False)):bool,
                **dict([climate_slider("temperature",0,50,"°C"),climate_slider("temperature_max",0,50,"°C"),climate_slider("night_temperature",-99,40,"°C"),climate_slider("sun_hours_min",0,24,"h"),climate_slider("precipitation_max",-1,100,"mm")])}
    if values.get("travel_type")=="hotel":
        from .hotel import HOTEL_FEATURES, search_mode
        location_field=vol.Optional("hotel_center",default=values["hotel_center"]) if values.get("hotel_center") else vol.Optional("hotel_center")
        return vol.Schema({field("name"):str,field("enabled"):bool,field("watch_mode"):select(["alert","market"],"watch_mode"),
            vol.Optional("hotel_api_key"):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            vol.Required("hotel_storage_confirmed",default=values.get("hotel_storage_confirmed",False)):bool,
            vol.Required("hotel_search_mode",default=search_mode(values)):select(["name","city","nearby"],"hotel_search_mode"),
            field("destination"):str,optional("hotel"):str,vol.Required("hotel_exact_name",default=values.get("hotel_exact_name",False)):bool,
            optional("hotel_reference"):str,location_field:selector.LocationSelector(),
            vol.Required("hotel_radius_km",default=values.get("hotel_radius_km",2)):selector.NumberSelector(selector.NumberSelectorConfig(min=.5,max=50,step=.5,unit_of_measurement="km",mode=selector.NumberSelectorMode.SLIDER)),
            field("start"):selector.DateSelector(),field("end"):selector.DateSelector(),
            field("adults"):number(1,8),optional("hotel_children_ages"):str,field("stars"):number(0,5),field("guest_rating"):vol.All(vol.Coerce(float),vol.Range(min=0,max=10)),
            field("features"):select(HOTEL_FEATURES,"features",True),**climate_fields(),vol.Required("hotel_free_cancellation",default=values.get("hotel_free_cancellation",False)):bool,
            field("budget"):number(1,10000000),field("budget_mode"):select(["total","per_person","per_night"],"budget_mode"),
            field("price_drop_percent"):number(0,90),field("interval"):number(1440,10080),**mobile_field()})
    def location_field(key,options):
        return (vol.Optional(key,default=selected_codes(values.get(key,""))),selector.SelectSelector(selector.SelectSelectorConfig(options=options,multiple=True,custom_value=True,mode=selector.SelectSelectorMode.DROPDOWN)))
    flight=values.get("travel_type")=="flight"
    fields={
        field("name"):str,field("enabled"):bool,
        field("watch_mode"):select(["alert","market"],"watch_mode"),
        **dict([location_field("origin_countries",country_options(True)),location_field("airports",airport_options()),location_field("countries",country_options()),location_field("destination_airports",airport_options())]),
        field("date_mode"):select(["fixed","rolling","rolling_departure","exact"],"date_mode"),
        field("start"):selector.DateSelector(),field("end"):selector.DateSelector(),
        optional("departure_end"):str,field("lead_days"):number(0,365),field("horizon_days"):number(1,365),
        field("nights"):number(1,60),field("nights_max"):number(0,60),
        field("adults"):number(1,9),field("children"):number(0,6),field("infants"):number(0,6),
        field("direct"):bool,optional("suppliers"):str,
        field("budget"):number(1,10000000),field("budget_mode"):select(["total","per_person"] if flight else ["total","per_person","per_night"],"budget_mode"),
        field("price_drop_percent"):number(0,90),field("interval"):number(60,1440),**mobile_field(),
    }
    if flight:
        fields.update({field("checked_bag"):number(0,20),field("carryon_bag"):number(0,20)})
    else:
        fields.update({
            optional("destination"):str,optional("hotel"):str,
            field("stars"):number(0,5),field("guest_rating"):vol.All(vol.Coerce(float),vol.Range(min=0,max=10)),
            field("board"):select(BOARDS,"board"),field("features"):select(FEATURES,"features",True),
            field("beach"):number(-1,100000),
            **climate_fields(),
            field("water_temperature"):selector.NumberSelector(selector.NumberSelectorConfig(min=0,max=40,step=1,unit_of_measurement="°C",mode=selector.NumberSelectorMode.SLIDER)),
            field("centre"):number(-1,100000),field("airport_distance"):number(-1,1000),
            field("package_pages"):number(1,3),
            field("category"):select(["any","SUNBATH","CITY","SKI","EXOTIC"],"category"),
            vol.Required("country_filters"):section(vol.Schema(dict([location_field("excluded_countries",country_options())])),{"collapsed":True}),
        })
    if values.get("favorite_hotel_key"):
        fields={k:v for k,v in fields.items() if k.schema!="hotel"}
    return vol.Schema(fields)

def normalize_locations(values):
    for key in ("origin_countries","airports","destination_airports","countries","excluded_countries"):
        if key in values:
            values[key]=canonical_codes(values[key])
    for key in (*CLIMATE_SETTINGS,"water_temperature"):
        value=values.get(key)
        if type(value) is float and value.is_integer():
            values[key]=int(value)
    return values

def errors_for(hass,data):
    try:
        validate(data,dt_util.now().date())
    except ValueError as exc:
        return {"base":str(exc) if str(exc) in ("invalid_codes","too_many_routes","invalid_dates","invalid_name","invalid_notify","invalid_nights","unsupported_type","invalid_mode","too_many_pages","hotel_access_required","invalid_hotel_ages","invalid_hotel_interval","invalid_hotel_features","invalid_hotel_search_mode","hotel_name_required","hotel_radius_required","airport_country_conflict","country_airports_missing","too_many_group_routes","invalid_temperature","invalid_climate","climate_unsupported","climate_historical_required","climate_permission_required") else "invalid_dates"}
    if any(not hass.services.has_service("notify",service) for service in notify_services(data)):
        return {"base":"invalid_notify"}
    return {}

class TravelConfigFlow(config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=1
    async def async_step_user(self,user_input=None):
        if user_input is not None:
            self.travel_type=user_input["travel_type"]
            return await self.async_step_filters()
        return self.async_show_form(step_id="user",data_schema=vol.Schema({vol.Required("travel_type",default="package"):select(["package","flight","hotel"],"travel_type")}))

    async def async_step_favorite(self,user_input=None):
        if not user_input or not user_input.get("config"):
            return self.async_abort(reason="invalid_favorite")
        config=user_input["config"]
        await self.async_set_unique_id("favorite:"+user_input["parent_id"]+":"+config["favorite_hotel_key"])
        self._abort_if_unique_id_configured()
        if errors_for(self.hass,config):
            return self.async_abort(reason="invalid_favorite")
        return self.async_create_entry(title=config["name"],data=config)

    async def async_step_filters(self,user_input=None):
        base=defaults()
        if self.travel_type=="hotel":
            base.update(date_mode="exact",interval=1440,end=str(dt_util.now().date()+timedelta(days=7)))
        values={**base,"travel_type":self.travel_type,**flatten_form(user_input or {})}
        errors={}
        if user_input is not None:
            normalize_locations(values)
            errors=errors_for(self.hass,values)
            if not errors:
                return self.async_create_entry(title=values["name"],data=values)
        return self.async_show_form(step_id="filters",data_schema=schema(values,self.hass),errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return TravelOptionsFlow()

class TravelOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        values={**defaults(),**self.config_entry.data,**self.config_entry.options}
        errors={}
        if user_input is not None:
            if values.get("travel_type")=="hotel" and not user_input.get("hotel_api_key"):
                user_input={**user_input,"hotel_api_key":values.get("hotel_api_key","")}
            values={**values,**flatten_form(user_input)}
            if values.get("favorite_hotel_key"):
                values["hotel"]=self.config_entry.data["hotel"]
            normalize_locations(values)
            errors=errors_for(self.hass,values)
            if not errors:
                self.hass.config_entries.async_update_entry(self.config_entry,title=values["name"])
                return self.async_create_entry(title="",data=values)
        return self.async_show_form(step_id="init",data_schema=schema(values,self.hass),errors=errors)
