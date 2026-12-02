"""Restplass documented flight-only adapter; positive live results unverified."""
from datetime import date
from .search import codes, date_window, latest_departure, night_range, https_url, baggage_mode
from .locations import origin_airports, flight_destinations
from .flight_filters import metrics

FLIGHT_URL="https://www.restplass.no/services/flights/api_search"

def flight_queries(c,today):
    start,end=date_window(c,today)
    lo,hi=night_range(c)
    base=dict(adt=c["adults"],chd=c["children"],inf=c["infants"],nights_min=lo,nights_max=hi,sort="price_asc",limit=25,checked_bag=c.get("checked_bag",0) if baggage_mode(c)!="any" else 0,carryon_bag=c.get("carryon_bag",0) if baggage_mode(c)!="any" else 0)
    if c.get("date_mode")=="exact":
        base.update(dep_date=str(start),ret_date=str(end))
    else:
        base.update(dep_date_from=str(start),dep_date_to=str(latest_departure(c,today)),ret_date_to=str(end))
    if c["direct"]:
        base["direct"]="true"
    result=[]
    for airport in origin_airports(c):
        for dest in flight_destinations(c):
            q=dict(base)
            if airport:
                q["orig"]=airport
            if dest:
                q["dest"]=dest
            result.append(list(q.items()))
            if baggage_mode(c)=="warn" and (q["checked_bag"] or q["carryon_bag"]):
                result.append(list({**q,"checked_bag":0,"carryon_bag":0}.items()))
    return result

def parse_flights(payload,currency="NOK"):
    if not isinstance(payload,dict) or not isinstance(payload.get("offers"),list):
        raise ValueError("Unexpected flight API response")
    offers=[]
    for raw in payload["offers"]:
        try:
            price=raw["total_price"]
            legs=raw["origin_destinations"]
            if not isinstance(legs,list) or len(legs)!=2:
                continue
            outbound,inbound=legs
            dep,arr=outbound["departure"],outbound["arrival"]
            back,home=inbound["departure"],inbound["arrival"]
            if dep["airport_code"]!=home["airport_code"] or arr["airport_code"]!=back["airport_code"]:
                continue
            if price["currency_code"]!=currency or type(price["amount"]) is not int or price["amount"]<=0 or not https_url(raw["url"]):
                continue
            if not all(isinstance(x,str) and x for x in (dep["airport_code"],arr["airport_code"],raw["supplier"])):
                continue
            date.fromisoformat(dep["datetime"][:10])
            date.fromisoformat(back["datetime"][:10])
            offers.append({"travel_type":"flight","offer_id":raw.get("offer_id"),"hotel_name":dep["airport_code"]+" – "+arr["airport_code"],"destination_name":arr["airport_code"],"origin_airport_code":dep["airport_code"],"destination_airport_code":arr["airport_code"],"departure_date":dep["datetime"],"return_date":back["datetime"],"supplier_name":raw["supplier"],"total_price":price["amount"],"currency":currency,"number_of_nights":raw["trip_duration_nights"],"url":raw["url"],"legs":legs,"baggage":raw.get("baggage"),"flight_metrics":metrics(legs)})
        except (KeyError,TypeError,ValueError,AttributeError):
            continue
    if payload["offers"] and not offers:
        raise ValueError("No valid round-trip flight offers in expected currency")
    return sorted(offers,key=lambda x:x["total_price"])
