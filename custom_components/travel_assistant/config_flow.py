"""One saved watch per config entry; travel-type-specific filters."""
from datetime import timedelta
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .hotel_client import HotelClient
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .search import DEFAULTS, FEATURES, BOARDS, validate, notify_services, queries, night_range, baggage_mode, total_budget, party_count, budget_person_count
from .locations import airport_options, country_options, selected_codes, canonical_codes
from .climate import SETTINGS as CLIMATE_SETTINGS
from .flight_filters import DEFAULTS as FLIGHT_SETTINGS
from .form_input import flatten_form, mobile_options, mobile_services, DATE_FIELDS, date_input, date_error, WATCH_SETTINGS, categories, group_fields, estimate_requests, SHARED_WATCH_KEYS, quota_limits, restplass_climate

def defaults():
    today=dt_util.now().date()
    return {**DEFAULTS,**WATCH_SETTINGS,"start":str(today),"end":str(today+timedelta(days=90))}

def select(options,key,multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(options=list(options),translation_key=key,multiple=multiple))

def number_box(low,high):
    return selector.NumberSelector(selector.NumberSelectorConfig(min=low,max=high,step=1,mode=selector.NumberSelectorMode.BOX))

def date_schema(values):
    mode=values["date_mode"]
    fields={}
    for key in DATE_FIELDS[mode]:
        if key=="departure_end":
            marker=vol.Optional(key,default=values[key]) if values.get(key) else vol.Optional(key)
            fields[marker]=selector.DateSelector()
        elif key in ("start","end"):
            fields[vol.Required(key,default=values[key])]=selector.DateSelector()
        else:
            low,high={"lead_days":(0,365),"horizon_days":(1,365),"nights":(1,30 if values.get("travel_type")=="hotel" else 60),"nights_max":(0,30 if values.get("travel_type")=="hotel" else 60),"hotel_flex_days":(0,30)}[key]
            fields[vol.Required(key,default=values.get(key,7 if key=="hotel_flex_days" else low))]=number_box(low,high)
    return vol.Schema(fields)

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
    def notification_fields():
        fields={vol.Required(k,default=values.get(k,v)):bool for k,v in WATCH_SETTINGS.items() if type(v) is bool}
        fields.update({vol.Required("schedule_mode",default=values.get("schedule_mode","interval")):select(["interval","fixed","manual"],"schedule_mode"),
            vol.Required("search_times",default=values.get("search_times","08:00,18:00")):str,
            vol.Required("watch_priority",default=values.get("watch_priority","normal")):select(["normal","high"],"watch_priority"),
            vol.Required("quiet_start",default=values.get("quiet_start","23:00:00")):selector.TimeSelector(),
            vol.Required("quiet_end",default=values.get("quiet_end","07:00:00")):selector.TimeSelector(),
            vol.Required("digest_hour",default=values.get("digest_hour",18)):number(0,23)})
        if values.get("watch_mode")=="market":
            fields={k:v for k,v in fields.items() if k.schema in ("watch_priority","adaptive_polling","schedule_mode","search_times")}
        return fields
    def climate_fields():
        return {vol.Required(k,default=values.get(k,0)):selector.NumberSelector(selector.NumberSelectorConfig(min=0,max=50,step=1,unit_of_measurement="°C",mode=selector.NumberSelectorMode.BOX)) for k in ("temperature","temperature_max")}
    if values.get("travel_type")=="hotel":
        from .hotel import HOTEL_FEATURES, search_mode, MARKETS
        location_field=vol.Optional("hotel_center",default=values["hotel_center"]) if values.get("hotel_center") else vol.Optional("hotel_center")
        return vol.Schema({field("name"):str,field("enabled"):bool,field("watch_mode"):select(["alert","market"],"watch_mode"),
            vol.Required("hotel_queries_per_run",default=values.get("hotel_queries_per_run",5 if values.get("date_mode")=="exact" else 4)):number(1,10),
            vol.Optional("hotel_markets",default=values.get("hotel_markets",[])):selector.SelectSelector(selector.SelectSelectorConfig(options=[{"value":k,"label":v} for k,v in MARKETS.items() if k!="no"],multiple=True,mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Required("hotel_search_mode",default=search_mode(values)):select(["name","city","nearby"],"hotel_search_mode"),
            field("destination"):str,optional("hotel"):str,vol.Required("hotel_exact_name",default=values.get("hotel_exact_name",False)):bool,
            optional("hotel_reference"):str,location_field:selector.LocationSelector(),
            vol.Required("hotel_radius_km",default=values.get("hotel_radius_km",2)):selector.NumberSelector(selector.NumberSelectorConfig(min=.5,max=50,step=.5,unit_of_measurement="km",mode=selector.NumberSelectorMode.SLIDER)),
            field("adults"):number(1,8),optional("hotel_children_ages"):str,field("stars"):number(0,5),field("guest_rating"):vol.All(vol.Coerce(float),vol.Range(min=0,max=10)),
            field("features"):select(HOTEL_FEATURES,"features",True),vol.Required("hotel_free_cancellation",default=values.get("hotel_free_cancellation",False)):bool,
            field("budget"):number(1,10000000),vol.Required("budget_persons",default=values.get("budget_persons",0)):number(0,21),field("budget_mode"):select(["total","per_person","per_night"],"budget_mode"),
            field("price_drop_percent"):number(0,90),field("interval"):number(1440,10080),**mobile_field(),**notification_fields()})
    def location_field(key,options):
        return (vol.Optional(key,default=selected_codes(values.get(key,""))),selector.SelectSelector(selector.SelectSelectorConfig(options=options,multiple=True,custom_value=True,mode=selector.SelectSelectorMode.DROPDOWN)))
    flight=values.get("travel_type")=="flight"
    fields={
        field("name"):str,field("enabled"):bool,
        field("watch_mode"):select(["alert","market"],"watch_mode"),
        **dict([location_field("origin_countries",country_options(True)),location_field("airports",airport_options()),location_field("countries",country_options()),location_field("destination_airports",airport_options())]),
        field("adults"):number(1,9),field("children"):number(0,6),field("infants"):number(0,6),
        field("direct"):bool,optional("suppliers"):str,
        field("budget"):number(1,10000000),vol.Required("budget_persons",default=values.get("budget_persons",0)):number(0,21),field("budget_mode"):select(["total","per_person"] if flight else ["total","per_person","per_night"],"budget_mode"),
        field("price_drop_percent"):number(0,90),field("interval"):number(60,1440),**mobile_field(),**notification_fields(),
    }
    fields.update({field("checked_bag"):number(0,20),field("carryon_bag"):number(0,20),
        vol.Required("baggage_mode",default=baggage_mode(values)):select(["any","required","warn"],"baggage_mode")})
    if flight:
        fields.update({
            vol.Required("max_stops",default=values.get("max_stops",-1)):number(-1,5),
            vol.Required("max_flight_minutes",default=values.get("max_flight_minutes",0)):number(0,2880),
            optional("airline_include"):str,optional("airline_exclude"):str})
    else:
        fields.update({
            optional("destination"):str,optional("hotel"):str,
            field("stars"):number(0,5),field("guest_rating"):vol.All(vol.Coerce(float),vol.Range(min=0,max=10)),
            field("board"):select(BOARDS,"board"),field("features"):select(FEATURES,"features",True),
            field("beach"):number(-1,100000),
            **climate_fields(),
            field("water_temperature"):selector.NumberSelector(selector.NumberSelectorConfig(min=0,max=40,step=1,unit_of_measurement="°C",mode=selector.NumberSelectorMode.BOX)),
            field("centre"):number(-1,100000),field("airport_distance"):number(-1,1000),
            field("package_pages"):number(1,10),
            field("category"):selector.SelectSelector(selector.SelectSelectorConfig(options=[
                {"value":key,"label":label} for key,label in zip(
                    ("any","SUNBATH","CITY","SKI","EXOTIC"),
                    ("Alle","Sol og strand","Storby","Ski","Eksotisk") if str(getattr(hass.config,"language","en")).lower().replace("_","-").split("-")[0] in ("nb","no","nn") else ("Any","Sun and beach","City","Ski","Exotic"))])) ,
            vol.Required("country_filters"):section(vol.Schema(dict([location_field("excluded_countries",country_options())])),{"collapsed":True}),
        })
    if values.get("favorite_hotel_key"):
        fields={k:v for k,v in fields.items() if k.schema!="hotel"}
    return vol.Schema(fields)

def category_schema(values,hass,category):
    full=schema(values,hass)
    allowed=group_fields(values.get("travel_type","package"),category)
    fields={k:v for k,v in full.schema.items() if k.schema in allowed}
    if category=="locations" and values.get("travel_type")=="hotel":
        from .hotel import search_mode
        mode=search_mode(values)
        omit={"hotel_search_mode"}
        if mode!="nearby":omit.update(("hotel_reference","hotel_center","hotel_radius_km"))
        fields={k:v for k,v in fields.items() if k.schema not in omit}
    if category=="climate" and values.get("climate_source")=="historical":
        fields[vol.Required("replace_historical_climate",default=False)]=bool
    if category=="notifications" and values.get("watch_mode")=="market":
        fields={k:v for k,v in fields.items() if k.schema not in ("notify_service","price_drop_percent","interval")}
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
        return {"base":str(exc) if str(exc) in ("invalid_codes","too_many_routes","invalid_dates","invalid_name","invalid_notify","invalid_nights","unsupported_type","invalid_mode","too_many_pages","hotel_access_required","invalid_hotel_ages","invalid_hotel_interval","invalid_hotel_features","invalid_hotel_search_mode","hotel_name_required","hotel_radius_required","airport_country_conflict","country_airports_missing","too_many_group_routes","invalid_temperature","invalid_climate","climate_unsupported","climate_historical_required","climate_permission_required","invalid_flight_filter","invalid_baggage","invalid_schedule","one_daily_search","invalid_budget_persons","invalid_markets","unsupported_origin_market") else "invalid_dates"}
    if any(not hass.services.has_service("notify",service) for service in notify_services(data)):
        return {"base":"invalid_notify"}
    return {}

# Native menu labels are passed explicitly so missing frontend translations never
# turn navigation rows into blank buttons. Respect the HA system language.
MENU_LABELS = {
    "nb": {
        "general": "Grunninnstillinger",
        "locations": "Reisemål og flyplasser",
        "travellers": "Reisende og bagasje",
        "filters": "Reisefiltre",
        "climate": "Temperatur på reisemålet",
        "notifications": "Budsjett og varsling",
        "date_mode": "Reiseperiode",
        "hotel_mode": "Hotellsøkemåte",
        "shared": "Felles standardinnstillinger",
        "save_watch": "Lagre reisevarsel",
        "dates_exact": "Fast dato",
        "dates_fixed": "Periode",
        "dates_none": "Ingen dato satt",
        "dates_flex": "Fleksibel innsjekk ± dager",
        "hotel_api": "Datakilder og API-er · hotell"
    },
    "en": {
        "general": "General",
        "locations": "Destinations and airports",
        "travellers": "Travelers and baggage",
        "filters": "Travel filters",
        "climate": "Destination temperature",
        "notifications": "Budget and notifications",
        "date_mode": "Travel dates",
        "hotel_mode": "Hotel search mode",
        "shared": "Shared defaults",
        "save_watch": "Save travel watch",
        "dates_exact": "Fixed dates",
        "dates_fixed": "Date range",
        "dates_none": "No date set",
        "dates_flex": "Flexible check-in ± days",
        "hotel_api": "Data sources and APIs · hotels"
    },
}

def menu_labels(language, steps):
    locale = str(language or "en").lower().replace("_", "-").split("-")[0]
    labels = MENU_LABELS["nb" if locale in ("nb", "no", "nn") else "en"]
    return {step: labels[step] for step in steps}

class WatchSteps:
    """Shared, stateful native HA flow for new and existing watches."""
    editing=False

    def _language(self):
        return getattr(self.hass.config, "language", "en")

    def _norwegian(self):
        return str(self._language()).lower().replace("_","-").split("-")[0] in ("nb","no","nn")

    def _choice(self, labels):
        return selector.SelectSelector(selector.SelectSelectorConfig(
            options=[{"value":key,"label":label} for key,label in labels.items()],
            mode=selector.SelectSelectorMode.LIST))

    def _show_named_menu(self, step_id, steps, **kwargs):
        labels=menu_labels(self._language(),steps)
        if step_id!="init":
            labels["back"]="Tilbake" if self._norwegian() else "Back"
        return self.async_show_form(step_id=step_id,data_schema=vol.Schema({
            vol.Required("navigation",default=next(iter(labels))):self._choice(labels)
        }),**kwargs)

    def _with_navigation(self, data_schema):
        labels={"next":"Neste" if self._norwegian() else "Next",
                "back":"Tilbake" if self._norwegian() else "Back"}
        return vol.Schema({**data_schema.schema,vol.Required("navigation",default="next"):self._choice(labels)})

    async def _go_back(self,current):
        if current=="date_mode":
            return await (self.async_step_init() if self.editing and hasattr(self,"config_entry") else self.async_step_review() if self.editing else self.async_step_user())
        if current.startswith("dates_"):
            return await self.async_step_date_mode()
        if current=="review":
            if not hasattr(self,"config_entry"):self.editing=False
            previous=getattr(self,"_last_completed",None)
            if previous=="dates":return await getattr(self,"async_step_dates_"+self.values["date_mode"])()
            if previous:return await getattr(self,"async_step_"+previous)()
            if hasattr(self,"config_entry"):return await self.async_step_init()
            return await self.async_step_notifications()
        if self.editing:
            if current=="locations" and self.values.get("travel_type")=="hotel":
                return await self.async_step_hotel_mode()
            return await (self.async_step_init() if hasattr(self,"config_entry") else self.async_step_review())
        sequence=self._sequence()
        if current in sequence and sequence.index(current)>0:
            return await getattr(self,"async_step_"+sequence[sequence.index(current)-1])()
        return await getattr(self,"async_step_dates_"+self.values["date_mode"])()

    async def _navigate_menu(self, current, user_input, allowed):
        selected=user_input.get("navigation")
        if selected=="back" and current!="init":
            return await self._go_back(current)
        if selected in allowed:
            return await getattr(self,"async_step_"+selected)()
        return self._show_named_menu(current,allowed)

    def _take_navigation(self,user_input):
        data=dict(user_input)
        return data.pop("navigation","next"),data

    def _sequence(self):
        kind=self.values.get("travel_type","package")
        result=categories(kind)
        if kind=="hotel":
            result.insert(result.index("locations"),"hotel_mode")
        if kind!="package" and self.values.get("climate_source")=="historical":
            result.insert(result.index("notifications"),"climate")
        return result

    def _next(self,current):
        sequence=self._sequence()
        if self.editing and current!="hotel_mode":
            return "review"
        if current=="dates":
            return "review" if self.editing else sequence[0]
        idx=sequence.index(current)+1
        return sequence[idx] if idx<len(sequence) else "review"

    async def _advance(self,current):
        self._last_completed=current
        return await getattr(self,"async_step_"+self._next(current))()

    async def async_step_date_mode(self,user_input=None):
        allowed=["dates_exact","dates_fixed","dates_none"]
        if self.values.get("travel_type")=="hotel":allowed.insert(1,"dates_flex")
        if user_input is not None:return await self._navigate_menu("date_mode",user_input,allowed)
        return self._show_named_menu("date_mode",allowed)

    async def _dates(self,mode,user_input=None):
        self.values["date_mode"]=mode
        errors={}
        if user_input is not None:
            navigation,changes=self._take_navigation(user_input)
            self.values=date_input(self.values,changes)
            if navigation=="back":return await self._go_back("dates_"+mode)
            error=date_error(self.values,dt_util.now().date())
            if not error:return await self._advance("dates")
            errors={"base":error}
        return self.async_show_form(step_id="dates_"+mode,data_schema=self._with_navigation(date_schema(self.values)),errors=errors)

    async def async_step_dates_flex(self,user_input=None):
        return await self._dates("flex",user_input)

    async def async_step_dates_fixed(self,user_input=None):
        return await self._dates("fixed",user_input)

    async def async_step_dates_none(self,user_input=None):
        return await self._dates("none",user_input)

    async def async_step_dates_rolling(self,user_input=None):
        return await self._dates("rolling",user_input)

    async def async_step_dates_rolling_departure(self,user_input=None):
        return await self._dates("rolling_departure",user_input)

    async def async_step_dates_exact(self,user_input=None):
        return await self._dates("exact",user_input)

    async def async_step_hotel_mode(self,user_input=None):
        from .hotel import search_mode
        if user_input is not None:
            navigation,changes=self._take_navigation(user_input)
            self.values["hotel_search_mode"]=changes["hotel_search_mode"]
            if navigation=="back":return await self._go_back("hotel_mode")
            return await self.async_step_locations()
        return self.async_show_form(step_id="hotel_mode",data_schema=self._with_navigation(vol.Schema({vol.Required("hotel_search_mode",default=search_mode(self.values)):select(["name","city","nearby"],"hotel_search_mode")})))

    async def _category(self,category,user_input=None):
        if user_input is not None:
            navigation,raw=self._take_navigation(user_input)
            changes=flatten_form(raw)
            if not changes.get("hotel_api_key"):
                changes.pop("hotel_api_key",None)
            self.values.update(changes)
            if self.values.get("favorite_hotel_key") and self.editing and hasattr(self,"config_entry"):
                self.values["hotel"]=self.config_entry.data["hotel"]
            normalize_locations(self.values)
            if navigation=="back":return await self._go_back(category)
            return await self._advance(category)
        return self.async_show_form(step_id=category,data_schema=self._with_navigation(category_schema(self.values,self.hass,category)))

    async def async_step_general(self,user_input=None):
        return await self._category("general",user_input)

    async def async_step_locations(self,user_input=None):
        return await self._category("locations",user_input)

    async def async_step_travellers(self,user_input=None):
        return await self._category("travellers",user_input)

    async def async_step_filters(self,user_input=None):
        return await self._category("filters",user_input)

    async def async_step_climate(self,user_input=None):
        if user_input is not None:
            if user_input.get("navigation")=="back":
                # Retain historical requirements unless the user confirms conversion.
                if self.values.get("climate_source")!="historical":return await self._category("climate",user_input)
                return await self._go_back("climate")
            if self.values.get("climate_source")=="historical" and not user_input.get("replace_historical_climate"):
                return self.async_show_form(step_id="climate",data_schema=self._with_navigation(category_schema(self.values,self.hass,"climate")),errors={"base":"confirm_climate_replacement"})
            changes=dict(user_input)
            changes.pop("replace_historical_climate",None)
            self.values=restplass_climate(self.values)
            return await self._category("climate",changes)
        return await self._category("climate")

    async def async_step_notifications(self,user_input=None):
        return await self._category("notifications",user_input)

    def _menu(self):
        return ["date_mode"]+[x for x in self._sequence() if x!="locations" or self.values.get("travel_type")!="hotel"]

    async def async_step_review(self,user_input=None):
        self.editing=True
        if user_input is not None:return await self._navigate_menu("review",user_input,["save_watch",*self._menu()])
        c=self.values
        try:
            requests=estimate_requests(c,dt_util.now().date())
        except (ValueError,TypeError,KeyError):
            requests="–"
        try:
            nights=night_range(c)
            duration=str(nights[0]) if nights[0]==nights[1] else f"{nights[0]}–{nights[1]}"
        except (ValueError,TypeError,KeyError):
            duration="–"
        summary={"name":str(c["name"]),"duration":duration,"budget":str(c["budget"]),"budget_mode":str(c["budget_mode"]),"adults":str(c["adults"]),"requests":str(requests),"source":"SerpApi" if c.get("travel_type")=="hotel" else "Restplass"}
        try:
            summary.update(party=str(party_count(c)),budget_persons=str(budget_person_count(c)),total_budget=str(total_budget(c)))
        except (ValueError,TypeError,KeyError):
            summary.update(party="–",budget_persons="–",total_budget="–")
        return self._show_named_menu("review", ["save_watch", *self._menu()], description_placeholders=summary)

    async def async_step_hotel_api(self,user_input=None):
        """Setup can be saved before any watch exists; no key in the form default."""
        shared=self.hass.data.get(DOMAIN,{})
        store=shared.get("_defaults_store") or Store(self.hass,1,f"{DOMAIN}.defaults")
        saved=shared.get("_defaults")
        if saved is None:saved=await store.async_load() or {}
        errors={}
        if user_input is not None:
            navigation,changes=self._take_navigation(user_input)
            if navigation=="back":
                if hasattr(self,"config_entry"):return await self.async_step_init()
                return await self.async_step_user()
            key=changes.get("hotel_api_key","").strip() or saved.get("hotel_api_key","")
            if not key or not changes.get("hotel_storage_confirmed"):
                errors={"base":"hotel_access_required"}
            else:
                client=shared.get("_hotel_client") or HotelClient(async_get_clientsession(self.hass),Store(self.hass,1,f"{DOMAIN}.hotel_quota"))
                try:
                    await client.check_account(key)
                    values={**saved,"hotel_api_key":key,"hotel_storage_confirmed":True}
                    pool=shared.get("_pool")
                    if pool:
                        async with pool.lock:
                            await store.async_save(values)
                            shared["_defaults"]=values
                    else:
                        await store.async_save(values)
                except Exception:
                    errors={"base":"hotel_connection_failed"}
                else:
                    if hasattr(self,"config_entry") or getattr(self,"_api_only",False):
                        return self.async_abort(reason="hotel_api_saved")
                    self.values.update(hotel_api_key=key,hotel_storage_confirmed=True)
                    return await self.async_step_date_mode()
        fields={vol.Optional("hotel_api_key"):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
                vol.Required("hotel_storage_confirmed",default=bool(saved.get("hotel_storage_confirmed"))):bool}
        return self.async_show_form(step_id="hotel_api",data_schema=self._with_navigation(vol.Schema(fields)),errors=errors)

    async def async_step_save_watch(self,user_input=None):
        if user_input is not None and user_input.get("fix_category") in self._menu():
            return await getattr(self,"async_step_"+user_input["fix_category"])()
        from .hotel import hotel_access
        if self.values.get("travel_type")=="hotel":
            shared=self.hass.data.get(DOMAIN,{}).get("_defaults")
            if shared is None:shared=await Store(self.hass,1,f"{DOMAIN}.defaults").async_load() or {}
            self.values=hotel_access(self.values,shared)
            self._shared_hotel_access=bool(shared.get("hotel_api_key") and shared.get("hotel_storage_confirmed"))
        errors=errors_for(self.hass,self.values)
        if not errors:
            return self._finish()
        return self.async_show_form(step_id="save_watch",data_schema=vol.Schema({vol.Required("fix_category"):self._choice(menu_labels(self._language(),self._menu()))}),errors=errors)

class TravelConfigFlow(WatchSteps,config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=1

    async def async_step_user(self,user_input=None):
        if user_input is not None:
            shared=self.hass.data.get(DOMAIN,{}).get("_defaults")
            if shared is None:shared=await Store(self.hass,1,f"{DOMAIN}.defaults").async_load() or {}
            kind=user_input["travel_type"]
            self._api_only=kind=="hotel_api"
            if self._api_only:return await self.async_step_hotel_api()
            if getattr(self,"values",{}).get("travel_type")!=kind:
                self.values={**defaults(),**{k:v for k,v in shared.items() if k in SHARED_WATCH_KEYS},"travel_type":kind}
                if kind=="hotel":
                    self.values.update(date_mode="none",interval=1440,children=0,infants=0,end=str(dt_util.now().date()+timedelta(days=7)))
                else:
                    self.values.pop("hotel_api_key",None)
                    self.values.pop("hotel_storage_confirmed",None)
            if kind=="hotel" and not (self.values.get("hotel_api_key") and self.values.get("hotel_storage_confirmed")):
                return await self.async_step_hotel_api()
            return await self.async_step_date_mode()
        return self.async_show_form(step_id="user",data_schema=vol.Schema({vol.Required("travel_type",default=getattr(self,"values",{}).get("travel_type","package")):select(["package","flight","hotel","hotel_api"],"travel_type")}))

    def _stored_watch(self,config):
        shared=self.hass.data.get(DOMAIN,{}).get("_defaults",{})
        if config.get("travel_type")=="hotel" and (getattr(self,"_shared_hotel_access",False) or (shared.get("hotel_api_key") and shared.get("hotel_storage_confirmed"))):
            return {k:v for k,v in config.items() if k not in ("hotel_api_key","hotel_storage_confirmed")}
        return config

    def _finish(self):
        return self.async_create_entry(title=self.values["name"],data=self._stored_watch(self.values))

    async def async_step_favorite(self,user_input=None):
        if not user_input or not user_input.get("config"):
            return self.async_abort(reason="invalid_favorite")
        config=user_input["config"]
        await self.async_set_unique_id("favorite:"+user_input["parent_id"]+":"+config["favorite_hotel_key"])
        self._abort_if_unique_id_configured()
        if errors_for(self.hass,config):
            return self.async_abort(reason="invalid_favorite")
        return self.async_create_entry(title=config["name"],data=self._stored_watch(config))

    async def async_step_duplicate(self,user_input=None):
        if not user_input or not user_input.get("config"):
            return self.async_abort(reason="invalid_favorite")
        config=user_input["config"]
        # New independent disabled watch; only an administrator can invoke the service.
        return self.async_create_entry(title=config["name"],data=self._stored_watch(config))

    @staticmethod
    def async_get_options_flow(config_entry):
        return TravelOptionsFlow()

class TravelOptionsFlow(WatchSteps,config_entries.OptionsFlow):
    editing=True

    async def async_step_init(self,user_input=None):
        if not hasattr(self,"values"):
            self.values={**defaults(),**self.config_entry.data,**self.config_entry.options}
        allowed=self._menu()+["hotel_api","shared"]
        if user_input is not None:return await self._navigate_menu("init",user_input,allowed)
        return self._show_named_menu("init",allowed)

    def _finish(self):
        if self.values.get("favorite_hotel_key"):
            self.values["hotel"]=self.config_entry.data["hotel"]
        self.hass.config_entries.async_update_entry(self.config_entry,title=self.values["name"])
        values=self.values
        if values.get("travel_type")=="hotel" and getattr(self,"_shared_hotel_access",False):
            values={k:v for k,v in values.items() if k not in ("hotel_api_key","hotel_storage_confirmed")}
        return self.async_create_entry(title="",data=values)

    async def async_step_shared(self,user_input=None):
        shared=self.hass.data[DOMAIN]
        saved=shared.get("_defaults",{})
        errors={}
        if user_input is not None:
            navigation,raw=self._take_navigation(user_input)
            if navigation=="back":return await self.async_step_init()
            changes=flatten_form(raw)
            for key in ("restplass_day_limit","restplass_hour_limit"):
                if key in changes and type(changes[key]) is float and changes[key].is_integer():changes[key]=int(changes[key])
            for key in ("airports","origin_countries"):
                if key in changes:changes[key]=canonical_codes(changes[key])
            if not changes.get("hotel_api_key"):changes.pop("hotel_api_key",None)
            values={**saved,**changes}
            try:
                day,hour=quota_limits(values)
            except ValueError:
                errors={"base":"invalid_quota"}
                saved=values
            else:
                pool=shared["_pool"]
                async with pool.lock:
                    await shared["_defaults_store"].async_save(values)
                    shared["_defaults"]=values
                    pool.day_limit,pool.hour_limit=day,hour
                    pool.reserve_day,pool.reserve_hour=max(1,day//10),max(1,hour//10)
                return self.async_abort(reason="shared_saved")
        phones=mobile_options(self.hass.services.async_services().get("notify",{}),saved.get("notify_service",""))
        fields={vol.Required("adults",default=saved.get("adults",2)):number_box(1,8),
            vol.Required("children",default=saved.get("children",0)):number_box(0,6),
            vol.Required("infants",default=saved.get("infants",0)):number_box(0,6),
            vol.Required("restplass_day_limit",default=saved.get("restplass_day_limit",300)):number_box(30,300),
            vol.Required("restplass_hour_limit",default=saved.get("restplass_hour_limit",60)):number_box(6,60),
            vol.Optional("airports",default=selected_codes(saved.get("airports","OSL"))):selector.SelectSelector(selector.SelectSelectorConfig(options=airport_options(),multiple=True,custom_value=True,mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Optional("origin_countries",default=selected_codes(saved.get("origin_countries",""))):selector.SelectSelector(selector.SelectSelectorConfig(options=country_options(True),multiple=True,mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Optional("notify_service",default=mobile_services(saved.get("notify_service",""))):selector.SelectSelector(selector.SelectSelectorConfig(options=phones,multiple=True,mode=selector.SelectSelectorMode.DROPDOWN))}
        return self.async_show_form(step_id="shared",data_schema=self._with_navigation(vol.Schema(fields)),errors=errors)
