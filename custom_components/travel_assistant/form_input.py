"""Keep persisted watch settings flat and backwards compatible with previous forms."""
import re

INTEGER_FIELDS=("hotel_queries_per_run","hotel_flex_days","lead_days","horizon_days","nights","nights_max","adults","children","infants","budget","budget_persons","price_drop_percent","interval","checked_bag","carryon_bag","package_bag_reserve","stars","beach","centre","airport_distance","package_pages","max_stops","max_flight_minutes","digest_hour")

def mobile_services(value):
    items=value if isinstance(value,list) else str(value or "").split(",")
    return list(dict.fromkeys(str(x).strip().removeprefix("notify.") for x in items if str(x).strip()))

def mobile_options(registered,saved):
    valid={x for x in registered if re.fullmatch(r"mobile_app_[a-z0-9_]+",x)}
    previous={x for x in mobile_services(saved) if re.fullmatch(r"mobile_app_[a-z0-9_]+",x)}
    return [{"value":x,"label":x.removeprefix("mobile_app_").replace("_"," ")+(f" ({x})" if x in valid else f" ({x}; offline/unregistered)")} for x in sorted(valid|previous)]

def flatten_form(user_input):
    data=dict(user_input)
    section=data.pop("country_filters",None)
    if isinstance(section,dict) and "excluded_countries" in section:
        data["excluded_countries"]=section["excluded_countries"]
    if "notify_service" in data:
        data["notify_service"]=",".join(mobile_services(data["notify_service"]))
    for k in INTEGER_FIELDS:
        value=data.get(k)
        if type(value) is float and value.is_integer():
            data[k]=int(value)
    return data

DATE_FIELDS={
    "fixed":("start","end","departure_end","nights","nights_max"),
    "rolling":("lead_days","horizon_days","nights","nights_max"),
    "rolling_departure":("lead_days","horizon_days","nights","nights_max"),
    "exact":("start","end"),
    "flex":("start","hotel_flex_days","nights","nights_max"),
    "none":("nights","nights_max"),
}

def date_input(values,user_input):
    """Only accept date fields for the chosen mode; preserve other settings."""
    mode=values.get("date_mode","fixed")
    incoming=flatten_form(user_input)
    changes={k:incoming[k] for k in DATE_FIELDS[mode] if k in incoming}
    if mode=="fixed" and "departure_end" not in changes:
        changes["departure_end"]=""
    return {**values,**changes,"date_mode":mode}

def date_error(values,today):
    from .search import date_window,latest_departure,night_range
    from datetime import timedelta
    try:
        start,end=date_window(values,today)
        lo,hi=night_range(values)
        maximum=30 if values.get("travel_type")=="hotel" else 60
        if values.get("date_mode")=="flex" and (values.get("travel_type")!="hotel" or type(values.get("hotel_flex_days")) is not int or not 0<=values["hotel_flex_days"]<=30):
            return "invalid_dates"
        if not 1<=lo<=hi<=maximum:
            return "invalid_nights"
        if values.get("date_mode")=="exact" and start<today:
            return "invalid_dates"
        if values.get("date_mode") in ("rolling","rolling_departure") and values["lead_days"]>values["horizon_days"]:
            return "invalid_dates"
        if end<start+timedelta(days=lo) or latest_departure(values,today)<start:
            return "invalid_dates"
        if values.get("date_mode")=="fixed" and values.get("departure_end") and latest_departure(values,today)<start:
            return "invalid_dates"
    except (ValueError,TypeError,KeyError,OverflowError):
        return "invalid_dates"
    return None

from .schedule import DEFAULTS as SCHEDULE_DEFAULTS

WATCH_SETTINGS={**SCHEDULE_DEFAULTS,"watch_priority":"normal","adaptive_polling":False,"quiet_hours":False,"quiet_start":"23:00:00","quiet_end":"07:00:00","record_alert":False,"daily_digest":False,"weekly_digest":False,"digest_hour":18}

def quiet_now(config,now):
    if not config.get("quiet_hours"):
        return False
    from datetime import time
    try:
        start=time.fromisoformat(config.get("quiet_start","23:00:00"))
        end=time.fromisoformat(config.get("quiet_end","07:00:00"))
    except ValueError:
        return True
    current=now.time()
    if start==end:return False
    return start<=current<end if start<end else current>=start or current<end

def group_fields(kind,category):
    groups={
      "general":{"name","enabled","watch_mode","hotel_markets","hotel_queries_per_run"},
      "locations":{"origin_countries","airports","countries","destination_airports","destination","hotel","hotel_exact_name","hotel_search_mode","hotel_reference","hotel_center","hotel_radius_km","country_filters"},
      "travellers":{"adults","children","infants","hotel_children_ages","checked_bag","carryon_bag","baggage_mode"},
      "filters":{"direct","suppliers","stars","guest_rating","board","features","beach","centre","airport_distance","package_pages","category","hotel_free_cancellation","max_stops","max_flight_minutes","airline_include","airline_exclude"},
      "climate":{"climate_source","climate_noncommercial_confirmed","temperature","temperature_max","night_temperature","sun_hours_min","precipitation_max","water_temperature"},
      "notifications":{"schedule_mode","search_times","budget","budget_persons","budget_mode","price_drop_percent","interval","notify_service","watch_priority","adaptive_polling","quiet_hours","quiet_start","quiet_end","record_alert","daily_digest","weekly_digest","digest_hour"},
    }
    return groups[category]

def categories(kind):
    return ["general","locations","travellers","filters"]+(["climate"] if kind=="package" else [])+["notifications"]

def estimate_requests(c,today):
    from .search import queries
    from .hybrid import enabled,schedule
    if not c.get("enabled",True):return 0
    qs=queries(c,today)
    interval=1440 if c.get("watch_mode")=="market" else c["interval"]
    if enabled(c):
        _,plan=schedule(c,qs,{})
        count=len(plan)
    elif c.get("travel_type")=="hotel":
        from .hotel import hotel_batch_size
        count=min(len(qs),hotel_batch_size(c))
    else:
        count=min(len(qs),24)
    from math import ceil
    from .schedule import configured_times
    mode=c.get("schedule_mode","interval")
    if mode=="manual":return 0
    if mode=="fixed":return count*len(configured_times(c))
    return ceil(count*1440/interval)

SHARED_WATCH_KEYS=("adults","children","infants","airports","origin_countries","notify_service","hotel_api_key","hotel_storage_confirmed")
def quota_limits(settings):
    day=settings.get("restplass_day_limit",300)
    hour=settings.get("restplass_hour_limit",60)
    if type(day) is not int or type(hour) is not int or not 30<=day<=300 or not 6<=hour<=60 or hour>day:
        raise ValueError("invalid_quota")
    return day,hour

def restplass_climate(values):
    """Explicit climate edit replaces old historical filters, not unrelated edits."""
    result={**values,"climate_source":"provider"}
    # Explicit defaults also override values in the original config entry data.
    result.update(climate_noncommercial_confirmed=False,night_temperature=-99,sun_hours_min=0,precipitation_max=-1)
    if result.get("travel_type")!="package":
        result.update(temperature=0,temperature_max=0,water_temperature=0)
    return result
