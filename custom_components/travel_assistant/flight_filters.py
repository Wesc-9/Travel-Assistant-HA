"""Local filters from documented NDC-like flight legs, not inferred flight paths."""
from datetime import datetime
import re

DEFAULTS={"max_stops":-1,"max_flight_minutes":0,"airline_include":"","airline_exclude":""}

def carriers(value):
    return {x.strip().upper() for x in value.split(",") if x.strip()}

def validate(c):
    for key,lo,hi in (("max_stops",-1,5),("max_flight_minutes",0,2880)):
        v=c.get(key,DEFAULTS[key])
        if type(v) is not int or not lo<=v<=hi:
            raise ValueError("invalid_flight_filter")
    for key in ("airline_include","airline_exclude"):
        if any(not re.fullmatch(r"[A-Z0-9]{2}",x) for x in carriers(c.get(key,""))):
            raise ValueError("invalid_flight_filter")

def metrics(legs):
    stops=[]
    durations=[]
    codes=set()
    codes_known=True
    if not isinstance(legs,list) or len(legs)!=2:
        return {}
    for leg in legs:
        if not isinstance(leg,dict):return {}
        count=leg.get("stop_quantity")
        if type(count) is int and count>=0:stops.append(count)
        numbers=leg.get("flight_numbers")
        if not isinstance(numbers,list) or not numbers:
            codes_known=False
        else:
            for number in numbers:
                m=re.fullmatch(r"([A-Z0-9]{2})\s?\d{1,5}[A-Z]?",number.upper()) if isinstance(number,str) else None
                if m:codes.add(m.group(1))
                else:codes_known=False
        try:
            start=datetime.fromisoformat(leg["departure"]["datetime"].replace("Z","+00:00"))
            end=datetime.fromisoformat(leg["arrival"]["datetime"].replace("Z","+00:00"))
            if start.utcoffset() is not None and end.utcoffset() is not None:
                seconds=(end-start).total_seconds()
                if 0<seconds<=172800:
                    durations.append(round(seconds/60))
        except (TypeError,KeyError,ValueError,AttributeError):
            pass
    result={}
    if len(stops)==2:result["stops"]=max(stops)
    if len(durations)==2:result["duration_minutes"]=max(durations)
    if codes_known and codes:result["marketing_airlines"]=sorted(codes)
    return result

def matches(offer,c):
    data=metrics(offer.get("legs"))
    limit=c.get("max_stops",-1)
    duration=c.get("max_flight_minutes",0)
    if limit>=0 and ("stops" not in data or data["stops"]>limit):
        return False
    if duration and ("duration_minutes" not in data or data["duration_minutes"]>duration):
        return False
    include,exclude=carriers(c.get("airline_include","")),carriers(c.get("airline_exclude",""))
    if include or exclude:
        actual=set(data.get("marketing_airlines",[]))
        if not actual or (include and not actual.issubset(include)) or actual&exclude:
            return False
    return True
