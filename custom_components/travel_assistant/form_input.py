"""Keep persisted watch settings flat and backwards compatible with previous forms."""
import re

INTEGER_FIELDS=("lead_days","horizon_days","nights","nights_max","adults","children","infants","budget","price_drop_percent","interval","checked_bag","carryon_bag","stars","beach","centre","airport_distance","package_pages")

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
}

def date_input(values,user_input):
    """Only accept date fields for the chosen mode; preserve other settings."""
    mode=values.get("date_mode","fixed")
    if values.get("travel_type")=="hotel":
        mode="exact"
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
