"""SerpApi Google Hotels; explicitly tax-inclusive stay totals only."""
from datetime import date
from hashlib import sha256
from math import ceil,isfinite
from urllib.parse import urlencode
from .search import https_url

URL="https://serpapi.com/search.json"
ACCOUNT="https://serpapi.com/account.json"
HOTEL_FEATURES={"pool":{"pool","outdoor pool","indoor pool"},"gym":{"fitness center","fitness centre","gym"},"spa":{"spa"},"ac":{"air conditioning"},"restaurant":{"restaurant"},"bar":{"bar"}}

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

def validate_hotel(c,today):
    if not c.get("hotel_api_key","").strip() or not c.get("hotel_storage_confirmed"):
        raise ValueError("hotel_access_required")
    if not c.get("destination","").strip() or not c.get("name","").strip():
        raise ValueError("invalid_name")
    if c.get("date_mode")!="exact" or date.fromisoformat(c["start"])<today or not 1<=(date.fromisoformat(c["end"])-date.fromisoformat(c["start"])).days<=30:
        raise ValueError("invalid_dates")
    if not 1<=c["adults"]<=8 or not 1440<=c["interval"]<=10080:
        raise ValueError("invalid_hotel_interval")
    ages(c)
    if any(x not in HOTEL_FEATURES for x in c["features"]):
        raise ValueError("invalid_hotel_features")

def hotel_queries(c,today):
    start,end=date.fromisoformat(c["start"]),date.fromisoformat(c["end"])
    if start<today or end<=start:return []
    a=ages(c)
    params={"engine":"google_hotels","q":" ".join(x for x in (c.get("hotel","").strip(),c["destination"].strip()) if x),"check_in_date":str(start),"check_out_date":str(end),"adults":c["adults"],"children":len(a),"currency":"NOK","gl":"no","hl":"en","no_cache":"true"}
    if a:params["children_ages"]=",".join(map(str,a))
    if c["stars"]:params["hotel_class"]=",".join(map(str,range(max(2,c["stars"]),6)))
    if c.get("hotel_free_cancellation"):params["free_cancellation"]="true"
    return [list(params.items())]

def parse_hotels(payload,params,c):
    if not isinstance(payload,dict) or payload.get("error") or (payload.get("search_metadata") or {}).get("status")!="Success":
        raise ValueError("Hotel provider returned an unsuccessful search")
    echo=payload.get("search_parameters") or {}
    if any(str(echo.get(k))!=str(params[k]) for k in ("currency","check_in_date","check_out_date","adults","children")):
        raise ValueError("Hotel response does not confirm currency, dates and party")
    if ages(c) and str(echo.get("children_ages"))!=params["children_ages"]:
        raise ValueError("Hotel response does not confirm child ages")
    properties=payload.get("properties")
    if not isinstance(properties,list):raise ValueError("Hotel response has no property list")
    offers=[]
    for raw in properties:
        if not isinstance(raw,dict) or raw.get("type")!="hotel":continue
        name,token=raw.get("name"),raw.get("property_token")
        total=raw.get("total_rate") or {}
        price=total.get("extracted_after_taxes_fees") if isinstance(total,dict) else None
        if not isinstance(name,str) or not name or not isinstance(token,str) or not token or type(price) not in (int,float) or not isfinite(price) or price<=0:continue
        stars,rating=raw.get("extracted_hotel_class"),raw.get("overall_rating")
        amenities=raw.get("amenities")
        known={v.casefold() for v in amenities if isinstance(v,str)} if isinstance(amenities,list) else set()
        features=[k for k,v in HOTEL_FEATURES.items() if v&known]
        if c["stars"] and (type(stars) not in (int,float) or not c["stars"]<=stars<=5):continue
        if c["guest_rating"] and (type(rating) not in (int,float) or not 0<=rating<=5 or rating*2<c["guest_rating"]):continue
        if not set(c["features"]).issubset(features):continue
        if c.get("hotel_free_cancellation") and raw.get("free_cancellation") is not True:continue
        if c.get("hotel") and c["hotel"].strip().casefold() not in name.casefold():continue
        key=sha256(("serpapi:"+token).encode()).hexdigest()
        link="https://www.google.com/travel/search?"+urlencode({"q":name+" "+c["destination"],"checkin":params["check_in_date"],"checkout":params["check_out_date"]})
        offer={"travel_type":"hotel","provider":"serpapi","hotel_key":key,"hotel_name":name,"destination_name":c["destination"],"departure_date":params["check_in_date"],"return_date":params["check_out_date"],"number_of_nights":(date.fromisoformat(params["check_out_date"])-date.fromisoformat(params["check_in_date"])).days,"origin_airport_code":"","supplier_name":"Google Hotels via SerpApi","total_price":ceil(price),"currency":"NOK","url":link,"features":features,"tax_status":"included_in_reported_total","price_type":"lowest_reported_stay_total","free_cancellation":raw.get("free_cancellation") is True}
        if type(stars) in (int,float) and 0<=stars<=5:offer["rating"]=stars
        if type(rating) in (int,float) and 0<=rating<=5:offer["guest_rating"]=rating*2
        images=raw.get("images")
        if isinstance(images,list) and images and isinstance(images[0],dict) and https_url(images[0].get("thumbnail")):offer["hotel_image"]=images[0]["thumbnail"]
        offers.append(offer)
    return sorted(offers,key=lambda o:o["total_price"])
