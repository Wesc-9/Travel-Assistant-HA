"""Historical seasonal estimates, not weather forecasts."""
from collections import defaultdict
from datetime import date,timedelta
from math import isfinite
from statistics import mean

URL="https://archive-api.open-meteo.com/v1/archive"
VARIABLES=("temperature_2m_max","temperature_2m_min","sunshine_duration","precipitation_sum")
METRICS=("day_c","night_c","sun_hours","precip_mm")
SETTINGS={"temperature":0,"temperature_max":0,"night_temperature":-99,"sun_hours_min":0,"precipitation_max":-1}

def historical(c):
    return c.get("climate_source")=="historical"

def active(c):
    return historical(c) and any(c.get(k,v)!=v for k,v in SETTINGS.items())

def validate_climate(c):
    source=c.get("climate_source","provider")
    if source not in ("provider","historical"):
        raise ValueError("invalid_climate")
    limits={"temperature":(0,50),"temperature_max":(0,50),"night_temperature":(-99,40),"sun_hours_min":(0,24),"precipitation_max":(-1,100)}
    for key,(lo,hi) in limits.items():
        x=c.get(key,SETTINGS[key])
        if type(x) not in (int,float) or not isfinite(x) or not lo<=x<=hi:
            raise ValueError("invalid_climate")
    if c.get("temperature_max",0) and c.get("temperature",0)>c["temperature_max"]:
        raise ValueError("invalid_climate")
    kind=c.get("travel_type","package")
    requested=any(c.get(k,v)!=v for k,v in SETTINGS.items())
    if kind=="flight" and (requested or historical(c)):
        raise ValueError("climate_unsupported")
    if source=="provider" and ((kind=="hotel" and requested) or any(c.get(k,SETTINGS[k])!=SETTINGS[k] for k in ("night_temperature","sun_hours_min","precipitation_max"))):
        raise ValueError("climate_historical_required")
    if historical(c) and not c.get("climate_noncommercial_confirmed"):
        raise ValueError("climate_permission_required")

def cell_for(offer):
    lat=offer.get("latitude",offer.get("lat"))
    lon=offer.get("longitude",offer.get("lon"))
    if type(lat) not in (int,float) or type(lon) not in (int,float) or not isfinite(lat) or not isfinite(lon) or not -90<=lat<=90 or not -180<=lon<=180:
        return None
    return round(round(lat*20)/20,2),round(round(lon*20)/20,2)

def baseline(today):
    return today.year-5,today.year-1

def query(cell,years):
    return [("latitude",cell[0]),("longitude",cell[1]),("start_date",f"{years[0]}-01-01"),("end_date",f"{years[1]}-12-31"),("daily",",".join(VARIABLES)),("timezone","auto"),("models","era5")]

def summarize(payload,years):
    if not isinstance(payload,dict) or payload.get("error"):
        raise ValueError("Invalid climate response")
    daily=payload.get("daily")
    if not isinstance(daily,dict):
        raise ValueError("Missing climate data")
    times=daily.get("time")
    if not isinstance(times,list) or any(not isinstance(daily.get(k),list) or len(daily[k])!=len(times) for k in VARIABLES):
        raise ValueError("Incomplete climate data")
    units=payload.get("daily_units",{})
    if not isinstance(units,dict) or [units.get(k) for k in VARIABLES]!=["°C","°C","s","mm"]:
        raise ValueError("Unexpected climate units")
    buckets=defaultdict(list)
    seen=set()
    for i,stamp in enumerate(times):
        try:
            d=date.fromisoformat(stamp)
        except (TypeError,ValueError):
            continue
        if not years[0]<=d.year<=years[1] or d in seen:
            continue
        seen.add(d)
        row=[daily[k][i] for k in VARIABLES]
        if any(type(x) not in (int,float) or not isfinite(x) for x in row):
            continue
        high,low,sun,rain=row
        if low>high or not -90<=low<=high<=65 or not 0<=sun<=86400 or rain<0:
            continue
        buckets[d.month].append((high,low,sun/3600,rain))
    result={str(m):{k:round(mean(row[i] for row in rows),3) for i,k in enumerate(METRICS)} for m,rows in buckets.items() if len(rows)>=112}
    if len(result)!=12:
        raise ValueError("Insufficient climate history")
    return result

def period_summary(months,offer,years):
    try:
        start=date.fromisoformat(offer["departure_date"][:10])
        end=date.fromisoformat(offer["return_date"][:10])
    except (KeyError,ValueError,TypeError):
        return None
    nights=(end-start).days
    if not 1<=nights<=60:
        return None
    rows=[]
    for offset in range(nights):
        row=months.get(str((start+timedelta(days=offset)).month))
        if not isinstance(row,dict) or any(type(row.get(k)) not in (int,float) or not isfinite(row[k]) for k in METRICS):
            return None
        rows.append(row)
    return {**{k:round(mean(row[k] for row in rows),2) for k in METRICS},
            "source":"Open-Meteo / ERA5","type":"historical_monthly_means_weighted_by_stay",
            "baseline_start":years[0],"baseline_end":years[1],"period_start":str(start),"period_end":str(end),"days":nights}

def matches(stats,c):
    if stats is None:
        return False
    return (not c.get("temperature",0) or stats["day_c"]>=c["temperature"]) and (not c.get("temperature_max",0) or stats["day_c"]<=c["temperature_max"]) and stats["night_c"]>=c.get("night_temperature",-99) and stats["sun_hours"]>=c.get("sun_hours_min",0) and (c.get("precipitation_max",-1)<0 or stats["precip_mm"]<=c["precipitation_max"])
