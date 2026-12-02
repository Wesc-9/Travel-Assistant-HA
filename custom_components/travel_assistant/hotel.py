"""SerpApi Google Hotels; explicitly tax-inclusive stay totals only."""
from datetime import date,timedelta
from hashlib import sha256
from math import ceil,isfinite,radians,sin,cos,asin,sqrt
import re
import unicodedata
from urllib.parse import urlencode
from .search import https_url

URL="https://serpapi.com/search.json"
ACCOUNT="https://serpapi.com/account.json"
HOTEL_FEATURES={"pool":{"pool","outdoor pool","indoor pool"},"gym":{"fitness center","fitness centre","gym"},"spa":{"spa"},"ac":{"air conditioning"},"restaurant":{"restaurant"},"bar":{"bar"}}

def search_mode(c):
    return c.get("hotel_search_mode") or ("name" if c.get("hotel","").strip() else "city")

def normalized_name(value):
    text=unicodedata.normalize("NFKD",value.casefold())
    text="".join(x for x in text if not unicodedata.combining(x))
    return " ".join(re.findall(r"\w+",text))

def coordinates(value):
    if not isinstance(value,dict):
        return None
    lat,lon=value.get("latitude"),value.get("longitude")
    if type(lat) not in (int,float) or type(lon) not in (int,float) or not isfinite(lat) or not isfinite(lon) or not -90<=lat<=90 or not -180<=lon<=180:
        return None
    return float(lat),float(lon)

def distance_km(a,b):
    """Great-circle distance, including antimeridian and pole cases."""
    lat1,lon1=map(radians,a)
    lat2,lon2=map(radians,b)
    h=sin((lat2-lat1)/2)**2+cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 6371.0088*2*asin(sqrt(min(1,max(0,h))))

def ages(c):
    raw=c.get("hotel_children_ages","").strip()
    if not raw:return []
    try:
        result=[int(x.strip()) for x in raw.split(",")]
    except ValueError:
        raise ValueError("invalid_hotel_ages") from None
    if len(result)>6 or any(not 1<=x<=17 for x in result):
        raise ValueError("invalid_hotel_ages")
    return result

MARKETS={"no":"Norge","se":"Sverige","dk":"Danmark","fi":"Finland","de":"Tyskland","uk":"Storbritannia","nl":"Nederland","fr":"Frankrike","es":"Spania","it":"Italia","pl":"Polen","us":"USA","ae":"Emiratene"}

def markets(c):
    values=c.get("hotel_markets",[])
    if not isinstance(values,list) or any(not isinstance(v,str) or v not in MARKETS for v in values):
        raise ValueError("invalid_markets")
    selected=list(dict.fromkeys(["no",*values]))
    return selected

def validate_hotel(c,today):
    markets(c)
    limit=c.get("hotel_queries_per_run",hotel_batch_size(c))
    if type(limit) is not int or not 1<=limit<=10:raise ValueError("invalid_hotel_interval")
    if not c.get("hotel_api_key","").strip() or not c.get("hotel_storage_confirmed"):
        raise ValueError("hotel_access_required")
    if not c.get("destination","").strip() or not c.get("name","").strip():
        raise ValueError("invalid_name")
    from .form_input import date_error
    from .search import date_window
    if c.get("date_mode") not in ("exact","fixed","flex","none") or date_error(c,today):
        raise ValueError("invalid_dates")
    start,end=date_window(c,today)
    if (end-start).days>396 or (c.get("date_mode")=="flex" and (type(c.get("hotel_flex_days")) is not int or not 0<=c["hotel_flex_days"]<=30)):
        raise ValueError("invalid_dates")
    if not 1<=c["adults"]<=8 or not 1440<=c["interval"]<=10080:
        raise ValueError("invalid_hotel_interval")
    mode=search_mode(c)
    if mode not in ("name","city","nearby"):
        raise ValueError("invalid_hotel_search_mode")
    if mode=="name" and not normalized_name(c.get("hotel","")):
        raise ValueError("hotel_name_required")
    if mode=="nearby":
        radius=c.get("hotel_radius_km",2)
        if not c.get("hotel_reference","").strip() or coordinates(c.get("hotel_center")) is None or type(radius) not in (int,float) or not isfinite(radius) or not .5<=radius<=50:
            raise ValueError("hotel_radius_required")
    ages(c)
    if any(x not in HOTEL_FEATURES for x in c["features"]):
        raise ValueError("invalid_hotel_features")

def hotel_access(c,shared):
    """An explicitly configured shared connection supersedes legacy watch credentials."""
    if shared.get("hotel_api_key") and shared.get("hotel_storage_confirmed"):
        return {**c,"hotel_api_key":shared["hotel_api_key"],"hotel_storage_confirmed":True}
    return c

def hotel_batch_size(c):
    default=5 if c.get("date_mode")=="exact" else 4
    value=c.get("hotel_queries_per_run",default)
    return value if type(value) is int and 1<=value<=10 else default

def hotel_stays(c,today):
    from .search import date_window,latest_departure,night_range
    start,end=date_window(c,today)
    lo,hi=night_range(c)
    if start<today or end<=start or not 1<=lo<=hi<=30:return []
    if c.get("date_mode")=="exact":return [(start,end)]
    last=min(latest_departure(c,today),end-timedelta(days=lo))
    if last<start:return []
    # Broad undated watches sample weekly, fixed periods and +/- sample daily.
    step=7 if c.get("date_mode")=="none" else 1
    offsets=list(range(0,(last-start).days+1,step))
    if offsets[-1]!=(last-start).days:offsets.append((last-start).days)
    durations=sorted({lo,hi,(lo+hi)//2})
    return [(start+timedelta(days=d),start+timedelta(days=d+n))
            for d in offsets for n in durations if start+timedelta(days=d+n)<=end]

def hotel_queries(c,today):
    stays=hotel_stays(c,today)
    if not stays:return []
    a=ages(c)
    mode=search_mode(c)
    name=c.get("hotel","").strip()
    city=c["destination"].strip()
    if mode=="nearby":
        query=(name or "Hotels")+" near "+c["hotel_reference"].strip()+", "+city
    else:
        query=" ".join(x for x in (name,city) if x) if name else "Hotels in "+city
    params={"engine":"google_hotels","q":query,"adults":c["adults"],"children":len(a),"currency":"NOK","gl":"no","hl":"en","no_cache":"true"}
    if a:params["children_ages"]=",".join(map(str,a))
    if c["stars"]:params["hotel_class"]=",".join(map(str,range(max(2,c["stars"]),6)))
    if c.get("hotel_free_cancellation"):params["free_cancellation"]="true"
    return [list({**params,"check_in_date":str(start),"check_out_date":str(end),"gl":market,**({"geo_search":"true"} if market!="no" else {})}.items())
            for start,end in stays for market in markets(c)]

def hotel_price_confirmed(offer):
    return offer.get("travel_type")!="hotel" or offer.get("tax_status")=="included_in_reported_total"

def positive_price(value):
    return type(value) in (int,float) and isfinite(value) and value>0

def observed_total(raw):
    total=raw.get("total_rate")
    if not isinstance(total,dict):return None,None
    price=total.get("extracted_after_taxes_fees")
    if positive_price(price):return price,"included_in_reported_total"
    # Only actual stay totals, never extrapolate a nightly rate or assume tax inclusion.
    for field in ("extracted_before_taxes_fees","extracted_display_price","extracted_lowest"):
        price=total.get(field)
        if positive_price(price):
            return price,"taxes_excluded" if field=="extracted_before_taxes_fees" else "taxes_unverified"
    return None,None

def parse_hotels(payload,params,c,diagnostics=None):
    if not isinstance(payload,dict) or payload.get("error") or (payload.get("search_metadata") or {}).get("status")!="Success":
        raise ValueError("Hotel provider returned an unsuccessful search")
    echo=payload.get("search_parameters") or {}
    if any(str(echo.get(k))!=str(params[k]) for k in ("currency","gl","check_in_date","check_out_date","adults","children")):
        raise ValueError("Hotel response does not confirm currency, dates and party")
    if ages(c) and str(echo.get("children_ages"))!=params["children_ages"]:
        raise ValueError("Hotel response does not confirm child ages")
    properties=payload.get("properties")
    if not isinstance(properties,list):
        info=payload.get("search_information") or {}
        if info.get("hotels_results_state")=="Showing results for property details" and payload.get("type")=="hotel":
            properties=[payload]
        else:
            raise ValueError("Hotel response has no property list or recognized single hotel")
    counts={"properties":len(properties),"hotels":0,"without_price":0,"without_identity":0,"filtered":0,"accepted":0,"unverified":0,"filtered_stars":0,"filtered_rating":0,"filtered_features":0,"filtered_cancellation":0,"filtered_name":0,"filtered_radius":0}
    offers=[]
    for raw in properties:
        if not isinstance(raw,dict) or raw.get("type")!="hotel":continue
        counts["hotels"]+=1
        name,token=raw.get("name"),raw.get("property_token")
        price,tax_status=observed_total(raw)
        if not isinstance(name,str) or not name or not isinstance(token,str) or not token:
            counts["without_identity"]+=1
            continue
        if price is None:
            counts["without_price"]+=1
            continue
        stars,rating=raw.get("extracted_hotel_class"),raw.get("overall_rating")
        if type(stars) not in (int,float) and type(raw.get("hotel_class")) in (int,float):
            stars=raw["hotel_class"]
        amenities=raw.get("amenities")
        known={v.casefold() for v in amenities if isinstance(v,str)} if isinstance(amenities,list) else set()
        features=[k for k,v in HOTEL_FEATURES.items() if v&known]
        if c["stars"] and (type(stars) not in (int,float) or not c["stars"]<=stars<=5):
            counts["filtered_stars"]+=1
            continue
        if c["guest_rating"] and (type(rating) not in (int,float) or not 0<=rating<=5 or rating*2<c["guest_rating"]):
            counts["filtered_rating"]+=1
            continue
        if not set(c["features"]).issubset(features):
            counts["filtered_features"]+=1
            continue
        if c.get("hotel_free_cancellation") and raw.get("free_cancellation") is not True:
            counts["filtered_cancellation"]+=1
            continue
        requested=normalized_name(c.get("hotel",""))
        actual=normalized_name(name)
        if requested and (actual!=requested if c.get("hotel_exact_name",False) else requested not in actual):
            counts["filtered_name"]+=1
            continue
        gps=coordinates(raw.get("gps_coordinates"))
        distance=None
        if search_mode(c)=="nearby":
            center=coordinates(c.get("hotel_center"))
            if gps is None or center is None:
                counts["filtered_radius"]+=1
                continue
            distance=distance_km(center,gps)
            if distance>c.get("hotel_radius_km",2):
                counts["filtered_radius"]+=1
                continue
        key=sha256(("serpapi:"+token).encode()).hexdigest()
        link="https://www.google.com/travel/search?"+urlencode({"q":name+" "+c["destination"],"checkin":params["check_in_date"],"checkout":params["check_out_date"],"gl":params["gl"],"curr":"NOK","hl":"en"})
        offer={"travel_type":"hotel","provider":"serpapi","sales_market":params["gl"],"hotel_key":key,"hotel_name":name,"destination_name":c["destination"],"departure_date":params["check_in_date"],"return_date":params["check_out_date"],"number_of_nights":(date.fromisoformat(params["check_out_date"])-date.fromisoformat(params["check_in_date"])).days,"origin_airport_code":"","supplier_name":"Google Hotels via SerpApi","total_price":ceil(price),"currency":"NOK","url":link,"features":features,"tax_status":tax_status,"price_type":"lowest_reported_stay_total" if tax_status=="included_in_reported_total" else "unverified_reported_stay_total","free_cancellation":raw.get("free_cancellation") is True}
        if gps is not None:offer.update(latitude=gps[0],longitude=gps[1])
        if distance is not None:offer.update(distance_km=round(distance,3),distance_reference=c["hotel_reference"].strip(),radius_km=c.get("hotel_radius_km",2))
        if type(stars) in (int,float) and 0<=stars<=5:offer["rating"]=stars
        if type(rating) in (int,float) and 0<=rating<=5:offer["guest_rating"]=rating*2
        images=raw.get("images")
        if isinstance(images,list) and images and isinstance(images[0],dict) and https_url(images[0].get("thumbnail")):offer["hotel_image"]=images[0]["thumbnail"]
        offers.append(offer)
        counts["accepted"]+=1
        if not hotel_price_confirmed(offer):counts["unverified"]+=1
    counts["filtered"]=counts["hotels"]-counts["without_identity"]-counts["without_price"]-counts["accepted"]
    if diagnostics is not None:
        for key,value in counts.items():diagnostics[key]=diagnostics.get(key,0)+value
    return sorted(offers,key=lambda o:o["total_price"])

def market_observations(offers):
    """Same property token and stay; room, supplier and terms not guaranteed identical."""
    grouped={}
    for o in offers:
        if o.get("travel_type")!="hotel" or not o.get("hotel_key") or not hotel_price_confirmed(o):continue
        key=tuple(o.get(k) for k in ("hotel_key","departure_date","return_date","free_cancellation","price_type"))
        prices=grouped.setdefault(key,{})
        market=o.get("sales_market","no")
        prices[market]=min(o["total_price"],prices.get(market,o["total_price"]))
    for o in offers:
        if o.get("travel_type")!="hotel":continue
        key=tuple(o.get(k) for k in ("hotel_key","departure_date","return_date","free_cancellation","price_type"))
        prices=grouped.get(key,{})
        if len(prices)>1:
            o["market_prices"]=[{"market":m,"price":v} for m,v in sorted(prices.items(),key=lambda x:x[1])]
