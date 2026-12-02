"""Pure search validation, query construction and offer parsing."""
from datetime import date, timedelta
import hashlib
import json
import re
from urllib.parse import urlsplit
from .locations import selected_codes, origin_airports, flight_destinations
from .climate import validate_climate, historical
from .flight_filters import validate as validate_flight_filters, matches as flight_filter_matches

URL = "https://www.restplass.no/services/charter/api_search"
FEATURES = ("ac", "adultsonly", "apartment", "bar", "childspool", "gym", "heatedpool", "kidsclub", "pool", "seaview", "restaurant", "spa")
BOARDS = ("any", "breakfast", "half_board", "full_board", "all_inclusive")
FIELDS = ("offer_id", "hotel_name", "destination_name", "country_code", "country_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "number_of_nights", "room_type", "board_type", "supplier_name", "total_price", "price_per_pers", "currency", "rating", "guest_rating", "hotel_image", "url", "features", "distance_beach", "distance_centre", "distance_airport", "temp_air_day", "temp_water", "lat", "lon")
MAX_ROUTES = 12
DEFAULTS = dict(package_pages=1, watch_mode="alert", price_drop_percent=0, travel_type="package", destination_airports="", excluded_countries="", suppliers="", departure_end="", checked_bag=0, carryon_bag=0, name="Reisesøk", airports="OSL", countries="", destination="", hotel="", adults=2, children=0, infants=0, nights=7, nights_max=0, stars=0, guest_rating=0, board="any", features=[], direct=False, beach=-1, temperature=0, budget=25000, budget_mode="total", interval=60, notify_service="", enabled=True, date_mode="fixed", lead_days=0, horizon_days=90, category="any", water_temperature=0, centre=-1, airport_distance=-1)

def codes(value, size):
    items = selected_codes(value)
    if any(not re.fullmatch(r"[A-Z]{%d}" % size, x) for x in items):
        raise ValueError("invalid_codes")
    return items or [""]

def date_window(c, today):
    if c.get("travel_type")=="hotel" and c.get("date_mode")=="flex":
        preferred=date.fromisoformat(c["start"])
        days=c.get("hotel_flex_days",7)
        return max(today,preferred-timedelta(days=days)),preferred+timedelta(days=days+night_range(c)[1])
    if c.get("date_mode")=="none":
        return today,today+timedelta(days=365+night_range(c)[1])
    if c.get("date_mode") == "exact":
        return date.fromisoformat(c["start"]), date.fromisoformat(c["end"])
    if c.get("date_mode") in ("rolling", "rolling_departure"):
        extra = night_range(c)[1] if c.get("date_mode") == "rolling_departure" else 0
        return today + timedelta(days=c.get("lead_days", 0)), today + timedelta(days=c.get("horizon_days", 90) + extra)
    return max(date.fromisoformat(c["start"]), today), date.fromisoformat(c["end"])

def latest_departure(c, today):
    if c.get("travel_type")=="hotel" and c.get("date_mode")=="flex":
        return date.fromisoformat(c["start"])+timedelta(days=c.get("hotel_flex_days",7))
    if c.get("date_mode")=="none":
        return today+timedelta(days=365)
    start, end = date_window(c, today)
    if c.get("date_mode") == "exact":
        return start
    if c.get("date_mode") == "rolling_departure":
        return today + timedelta(days=c.get("horizon_days",90))
    if c.get("date_mode") == "rolling":
        return end
    return min(end, date.fromisoformat(c["departure_end"])) if c.get("departure_end") else end

def night_range(c):
    if c.get("date_mode") == "exact":
        nights = (date.fromisoformat(c["end"])-date.fromisoformat(c["start"])).days
        return nights,nights
    return c["nights"], c.get("nights_max", 0) or c["nights"]

def notify_services(c):
    from .form_input import mobile_services
    return mobile_services(c.get("notify_service",""))

def validate(config, today):
    from .schedule import validate_schedule
    validate_schedule(config)
    validate_climate(config)
    count=config.get("budget_persons",0)
    if type(count) is not int or not 0<=count<=21 or (config.get("budget_mode")=="per_person" and count>party_count(config)):
        raise ValueError("invalid_budget_persons")
    mode=baggage_mode(config)
    if mode not in ("any","required","warn") or (mode!="any" and not (config.get("checked_bag") or config.get("carryon_bag"))):
        raise ValueError("invalid_baggage")
    if any(type(config.get(k,0)) is not int or not 0<=config.get(k,0)<=20 for k in ("checked_bag","carryon_bag")):
        raise ValueError("invalid_baggage")
    if config.get("travel_type")=="flight":validate_flight_filters(config)
    if config.get("travel_type")=="hotel":
        from .hotel import validate_hotel
        validate_hotel(config,today)
        if len(notify_services(config))>8 or any(not re.fullmatch(r"mobile_app_[a-z0-9_]+",service) for service in notify_services(config)):
            raise ValueError("invalid_notify")
        return
    codes(config["airports"],3)
    codes(config.get("origin_countries",""),2)
    a, c = origin_airports(config), codes(config["countries"], 2)
    d = codes(config.get("destination_airports", ""), 3)
    codes(config.get("excluded_countries", ""), 2)
    from .nordic import SOURCES
    from .locations import AIRPORTS
    if any(country not in SOURCES for country in selected_codes(config.get("origin_countries",""))) or any(AIRPORTS.get(airport,("NO",None))[0] not in SOURCES for airport in a):
        raise ValueError("unsupported_origin_market")
    if config.get("travel_type", "package") not in ("package", "flight"):
        raise ValueError("unsupported_type")
    grouped=bool(selected_codes(config.get("origin_countries",""))) or (config.get("travel_type")=="flight" and bool(selected_codes(config.get("countries",""))))
    routes=len(a)*(len(flight_destinations(config)) if config.get("travel_type")=="flight" else len(c)*len(d))
    if config.get("travel_type")=="flight" and mode=="warn" and (config.get("checked_bag") or config.get("carryon_bag")):
        routes*=2
    if routes>MAX_ROUTES and not grouped:
        raise ValueError("too_many_routes")
    pages=config.get("package_pages",1) if config.get("travel_type")!="flight" else 1
    if type(pages) is not int or not 1<=pages<=10 or (routes*pages>24 and not grouped):
        raise ValueError("too_many_pages")
    if routes*pages>600:
        raise ValueError("too_many_group_routes")
    start, end = date_window(config, today)
    lo, hi = night_range(config)
    if hi < lo or not 1 <= lo <= hi <= 60:
        raise ValueError("invalid_nights")
    if config.get("date_mode") in ("rolling", "rolling_departure") and config.get("lead_days",0)>config.get("horizon_days",90):
        raise ValueError("invalid_dates")
    if end < start + timedelta(days=lo) or latest_departure(config,today) < start:
        raise ValueError("invalid_dates")
    if config.get("date_mode") == "exact" and (start < today or not lo <= (end-start).days <= hi):
        raise ValueError("invalid_dates")
    if config.get("watch_mode") not in ("alert","market"):
        raise ValueError("invalid_mode")
    if not config["name"].strip():
        raise ValueError("invalid_name")
    if len(notify_services(config)) > 8 or any(not re.fullmatch(r"mobile_app_[a-z0-9_]+", service) for service in notify_services(config)):
        raise ValueError("invalid_notify")

def party_count(c):
    if c.get("travel_type")=="hotel":
        from .hotel import ages
        return c["adults"]+len(ages(c))
    return c["adults"]+c["children"]+c["infants"]

def budget_person_count(c):
    count=c.get("budget_persons",0)
    return count or party_count(c)

def total_budget(c):
    return c["budget"]*budget_person_count(c) if c["budget_mode"]=="per_person" else c["budget"]

def queries(c, today):
    if c.get("travel_type")=="hotel":
        from .hotel import hotel_queries
        return hotel_queries(c,today)
    start, end = date_window(c, today)
    lo, hi = night_range(c)
    if not 1 <= lo <= hi <= 60 or end < start + timedelta(days=lo) or latest_departure(c,today)<start or (c.get("date_mode")=="exact" and start<today):
        return []
    if c.get("travel_type") == "flight":
        from .flight import flight_queries
        return flight_queries(c,today)
    base = {"adults": c["adults"], "children": c["children"], "infants": c["infants"], "depart_date_min": str(start)+"T00:00:00Z", "return_date_max": str(end)+"T23:59:59Z", "sort": "price_asc", "limit": 10}
    base["depart_date_max"] = str(latest_departure(c,today))+"T23:59:59Z"
    if c.get("date_mode") == "exact":
        for key in ("depart_date_min","depart_date_max","return_date_max"):
            base.pop(key,None)
        base.update(depart_date_exact=str(start)+"T00:00:00Z",return_date_exact=str(end)+"T23:59:59Z")
    if lo == hi:
        base["number_of_nights"] = lo
    else:
        base.update(days_min=lo, days_max=hi)
    if c.get("category", "any") != "any":
        base["category"] = c["category"]
    for key, val in (("destination_name", c["destination"].strip()), ("hotel_name", c["hotel"].strip()), ("rating", c["stars"]), ("guest_rating", c["guest_rating"]), ("temp_air_day_min", 0 if historical(c) else c["temperature"]), ("temp_air_day_max", 0 if historical(c) else c.get("temperature_max",0)), ("temp_water", c.get("water_temperature", 0))):
        if val:
            base[key] = int(val) if key in ("temp_air_day_min","temp_air_day_max","temp_water") and float(val).is_integer() else val
    if c["board"] != "any":
        base["board_type"] = c["board"]
    if c["direct"]:
        base["direct_flight"] = "true"
    if c["beach"] >= 0:
        base["distance_beach"] = c["beach"]
    for setting, parameter in (("centre", "distance_centre"), ("airport_distance", "distance_airport")):
        if c.get(setting, -1) >= 0:
            base[parameter] = c[setting]
    result = []
    for airport in origin_airports(c):
        for country in codes(c["countries"], 2):
            for destination in codes(c.get("destination_airports",""),3):
                q=dict(base)
                if airport:
                    q["origin_airport_code"]=airport
                if country:
                    q["country_iso"]=country
                if destination:
                    q["destination_airport_code"]=destination
                for page in range(c.get("package_pages",1)):
                    params={**q}
                    if page:
                        params["pg"]=page
                    result.append(list(params.items()) + [("features", f) for f in c["features"]])
    return result

def https_url(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False

def parse(payload,currency="NOK"):
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("Unexpected API response")
    offers = []
    for raw in payload["results"]:
        if not isinstance(raw, dict):
            continue
        price = raw.get("total_price")
        if type(price) is not int or price <= 0 or raw.get("currency") != currency:
            continue
        if not https_url(raw.get("url")) or not all(isinstance(raw.get(k), str) and raw[k] for k in ("hotel_name", "departure_date", "return_date", "origin_airport_code", "supplier_name")):
            continue
        try:
            date.fromisoformat(raw["departure_date"][:10])
            date.fromisoformat(raw["return_date"][:10])
        except ValueError:
            continue
        offer = {k: raw[k] for k in FIELDS if k in raw}
        offer["hotel_key"] = hotel_identity(offer)
        if not https_url(offer.get("hotel_image")):
            offer.pop("hotel_image", None)
        offers.append(offer)
    if payload["results"] and not offers:
        raise ValueError("No valid offers in expected currency")
    return sorted(offers, key=lambda x: x["total_price"])

def baggage_mode(config):
    if config.get("travel_type")=="hotel":
        return "any"
    explicit=config.get("baggage_mode")
    if explicit is not None:
        return explicit
    if not (config.get("checked_bag") or config.get("carryon_bag")):
        return "any"
    return "required" if config.get("travel_type")=="flight" else "warn"

def baggage_info(offer,config):
    """Only provider-confirmed baggage and actual reported prices."""
    if offer.get("travel_type")=="hotel":
        return {"status":"not_applicable"}
    raw=offer.get("baggage") if offer.get("travel_type")=="flight" else None
    if isinstance(raw,dict):
        checked,carryon,fee=(raw.get(k) for k in ("checked_bags","carryon_bags","fee_amount"))
        if raw.get("included_in_total_price") is True and all(type(x) is int and x>=0 for x in (checked,carryon,fee)) and fee<=offer["total_price"]:
            return {"status":"included","checked_bags":checked,"carryon_bags":carryon,"fee_amount":fee}
        if raw.get("included_in_total_price") is False:
            return {"status":"not_included"}
    if offer.get("travel_type")=="flight" and offer.get("base_fare_without_checked_bag") is True:
        return {"status":"without_checked_bag"}
    return {"status":"unknown"}

def baggage_confirmed(offer,c):
    info=baggage_info(offer,c)
    return info["status"]=="included" and info["checked_bags"]>=c.get("checked_bag",0) and info["carryon_bags"]>=c.get("carryon_bag",0)

def baggage_matches(offer,c):
    return baggage_mode(c)!="required" or baggage_confirmed(offer,c)

def baggage_warning(offer,c):
    return baggage_mode(c)=="warn" and not baggage_confirmed(offer,c)

def identity(offer):
    if offer.get("travel_type")=="hotel":
        fields=[offer.get(k) for k in ("provider","hotel_key","departure_date","return_date","price_type","free_cancellation")]
        market=offer.get("sales_market","no")
        if market!="no":fields.append(market)
        return hashlib.sha256(json.dumps(fields).encode()).hexdigest()
    if offer.get("travel_type") == "flight":
        bag = offer.get("baggage") if isinstance(offer.get("baggage"),dict) else {}
        fields=[offer.get(k) for k in ("travel_type","supplier_name","legs")]+[{k:bag.get(k) for k in ("checked_bags","carryon_bags","included_in_total_price")}]
        if offer.get("sales_market"):fields.append(offer["sales_market"])
        return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()
    fields = ("hotel_name", "country_code", "destination_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "room_type", "supplier_name")
    values=[offer.get(k) for k in fields]
    if offer.get("sales_market"):values.append(offer["sales_market"])
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()

def hotel_identity(offer):
    """Prefer provider hotel ID, otherwise normalized name and location."""
    parts = urlsplit(offer.get("url", "")).path.split("/")
    if len(parts) > 2 and parts[1] == "hotel" and parts[2].isdigit():
        key = ["restplass", parts[2]]
    else:
        key = [str(offer.get(k, "")).strip().casefold() for k in ("hotel_name", "country_code", "destination_name")]
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()

def within_dates(offer, config, today):
    start, end = date_window(config, today)
    dep = date.fromisoformat(offer["departure_date"][:10])
    ret = date.fromisoformat(offer["return_date"][:10])
    lo, hi = night_range(config)
    nights = offer.get("number_of_nights")
    return start <= dep <= min(ret,latest_departure(config,today)) and ret <= end and (config.get("date_mode")!="exact" or (dep==start and ret==end)) and type(nights) is int and lo <= nights <= hi

def satisfies_filters(offer, c, today):
    if c.get("travel_type")=="hotel":
        return offer.get("provider")=="serpapi" and offer.get("tax_status") in ("included_in_reported_total","taxes_excluded","taxes_unverified") and within_dates(offer,c,today)
    if not within_dates(offer, c, today):
        return False
    airports, countries = origin_airports(c), codes(c["countries"], 2)
    if airports != [""] and offer.get("origin_airport_code") not in airports:
        return False
    destinations=flight_destinations(c) if c.get("travel_type")=="flight" else codes(c.get("destination_airports",""),3)
    if destinations != [""] and offer.get("destination_airport_code") not in destinations:
        return False
    suppliers={x.strip().casefold() for x in c.get("suppliers","").split(",") if x.strip()}
    if suppliers and str(offer.get("supplier_name","")).casefold() not in suppliers:
        return False
    if c.get("travel_type")=="flight":
        if c["direct"] and not all(type(leg.get("stop_quantity")) is int and leg["stop_quantity"]==0 for leg in offer.get("legs",[]) or [{}]):
            return False
        if not flight_filter_matches(offer,c):
            return False
        if not baggage_matches(offer,c):
            return False
        return True
    if not baggage_matches(offer,c):
        return False
    if c.get("favorite_hotel_key") and offer.get("hotel_key") != c["favorite_hotel_key"]:
        return False
    if countries != [""] and offer.get("country_code") not in countries:
        return False
    excluded=codes(c.get("excluded_countries",""),2)
    if excluded != [""] and (not offer.get("country_code") or offer["country_code"] in excluded):
        return False
    for key, threshold in (("rating", c["stars"]), ("guest_rating", c["guest_rating"]), ("temp_air_day", 0 if historical(c) else c["temperature"]), ("temp_water", c.get("water_temperature", 0))):
        value = offer.get(key)
        if threshold and (type(value) not in (int, float) or value < threshold):
            return False
    if not historical(c) and c.get("temperature_max",0):
        value=offer.get("temp_air_day")
        if type(value) not in (int,float) or not -90<=value<=c["temperature_max"]:
            return False
    for key, threshold in (("distance_beach", c["beach"]), ("distance_centre", c.get("centre", -1)), ("distance_airport", c.get("airport_distance", -1))):
        value = offer.get(key)
        if threshold >= 0 and (type(value) not in (int, float) or not 0 <= value <= threshold):
            return False
    if c["features"] and (not isinstance(offer.get("features"), list) or not set(c["features"]).issubset(x for x in offer["features"] if isinstance(x, str))):
        return False
    return True

def budget_price(offer,c):
    if offer.get("travel_type")=="hotel" and offer.get("tax_status")!="included_in_reported_total":
        return None
    if baggage_mode(c)!="any" and not baggage_confirmed(offer,c):
        return None
    return offer["total_price"]

def potential_match(offer,c):
    if not baggage_warning(offer,c):
        return False
    limit=c["budget"]*offer["number_of_nights"] if c["budget_mode"]=="per_night" else total_budget(c)
    return offer["total_price"]<=limit

def matching(offer, c):
    price=budget_price(offer,c)
    if price is None:return False
    if c["budget_mode"] == "per_night":
        return price <= c["budget"] * offer["number_of_nights"]
    return price <= total_budget(c)
