"""Bounded local daily observations; no fabricated backfill or missing-day interpolation."""
from datetime import date,timedelta
from statistics import median
import hashlib
import json

PERIODS=(7,30,90,180,365,1825)
MAX_SERIES=500
ALERT_MIN_DAYS=3

def scope_key(config):
    # Changing price limits, notification settings or the polling interval does not change the compared product.
    skip={"name","enabled","budget","budget_mode","interval","notify_service","price_drop_percent","watch_mode","hotel_api_key","hotel_storage_confirmed","watch_priority","adaptive_polling","quiet_hours","quiet_start","quiet_end","record_alert","daily_digest","weekly_digest","digest_hour","package_bag_reserve","schedule_mode","search_times","budget_persons","hotel_markets","hotel_queries_per_run"}
    keys={k:v for k,v in config.items() if k not in skip}
    from .search import baggage_mode
    if baggage_mode(config)=="any":keys.pop("baggage_mode",None)
    else:keys["baggage_mode"]=baggage_mode(config)
    from .flight_filters import DEFAULTS as FLIGHT_SETTINGS
    for k,v in FLIGHT_SETTINGS.items():
        if keys.get(k,v)==v:keys.pop(k,None)
    from .climate import SETTINGS as CLIMATE_SETTINGS
    keys.pop("climate_noncommercial_confirmed",None)
    if keys.get("climate_source","provider")=="provider":
        keys.pop("climate_source",None)
    for k,v in CLIMATE_SETTINGS.items():
        if k!="temperature" and keys.get(k,v)==v:
            keys.pop(k,None)
    from .hybrid import enabled as hybrid_enabled
    if hybrid_enabled(config):
        keys["search_sampling"]="norway_broad_v1"
    if not keys.get("origin_countries"):
        keys.pop("origin_countries",None)
    if keys.get("package_pages",1)==1 or keys.get("travel_type")=="flight":
        keys.pop("package_pages",None)
    if keys.get("travel_type")=="hotel":
        from .hotel import search_mode
        # Unchanged legacy name/city settings retain their existing history scope.
        if search_mode(config)!="nearby":
            for k in ("hotel_search_mode","hotel_reference","hotel_center","hotel_radius_km"):
                keys.pop(k,None)
        if not keys.get("hotel_exact_name"):
            keys.pop("hotel_exact_name",None)
    if keys.get("date_mode")=="none":
        for k in ("start","end","departure_end","lead_days","horizon_days"):
            keys.pop(k,None)
    if keys.get("date_mode") in ("rolling","rolling_departure"):
        for k in ("start","end","departure_end"):
            keys.pop(k,None)
    return hashlib.sha256(json.dumps(keys,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def clean_series(series,today):
    cutoff=(today-timedelta(days=364)).isoformat()
    return {d:p for d,p in series.items() if isinstance(d,str) and cutoff<=d<=today.isoformat() and type(p) is int and p>0}

def points_for(series,today,days,prior_only=False):
    start=(today-timedelta(days=days if prior_only else days-1)).isoformat()
    end=today.isoformat()
    return [[d,p] for d,p in sorted(series.items()) if start<=d<=end and (not prior_only or d<end)]

def stats(points):
    if not points:
        return {"days_observed":0,"lowest":None,"highest":None,"median":None,"first":None,"last":None}
    values=[p for _,p in points]
    return {"days_observed":len(points),"lowest":min(values),"highest":max(values),"median":median(values),"first":points[0][0],"last":points[-1][0]}

class PriceHistory:
    def __init__(self,raw=None):
        self.series={k:v for k,v in raw.items() if isinstance(k,str) and isinstance(v,dict)} if isinstance(raw,dict) else {}

    def record(self,scope,offers,today):
        self.series={k:clean_series(v,today) for k,v in self.series.items()}
        self.series={k:v for k,v in self.series.items() if v}
        prices={scope+":search":min(offers.values())} if offers else {}
        prices.update({scope+":"+key:price for key,price in offers.items()})
        day=today.isoformat()
        for key,price in prices.items():
            series=self.series.setdefault(key,{})
            series[day]=min(price,series.get(day,price))
        if len(self.series)>MAX_SERIES:
            # Retain currently observed keys first, then most recent series.
            keep=sorted(self.series,key=lambda k:(k in prices,k.endswith(":search"),max(self.series[k]),k),reverse=True)[:MAX_SERIES]
            self.series={k:self.series[k] for k in keep}

    def get(self,scope,key,today,days):
        return points_for(self.series.get(scope+":"+key,{}),today,days)

    def compare(self,scope,key,today,price):
        historical=points_for(self.series.get(scope+":"+key,{}),today,30,True)
        summary=stats(historical)
        reference=summary["median"]
        percent=round((reference-price)/reference*100,1) if reference and len(historical)>=ALERT_MIN_DAYS else None
        return {**summary,"discount_percent":percent}

    def qualifies(self,scope,key,today,price,threshold):
        if not threshold:
            return False
        comparison=self.compare(scope,key,today,price)
        return comparison["discount_percent"] is not None and comparison["discount_percent"]>=threshold
