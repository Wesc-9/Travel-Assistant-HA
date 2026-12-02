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
