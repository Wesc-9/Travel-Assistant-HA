"""Create independent, explicitly enabled favorite hotel watches."""
from .search import DEFAULTS, validate

def favorite_watch(parent,hotel,key,budget,mode,percent,today):
    if parent.get("travel_type","package")!="package":
        raise ValueError("Favorite hotels require a package search")
    if not isinstance(hotel.get("hotel_name"),str) or not hotel["hotel_name"].strip():
        raise ValueError("Favorite has no hotel name")
    if type(budget) is not int or not 1<=budget<=10000000 or mode not in ("total","per_person","per_night") or type(percent) is not int or not 0<=percent<=90:
        raise ValueError("Invalid favorite price settings")
    config={**DEFAULTS,**parent,"name":hotel["hotel_name"],"hotel":hotel["hotel_name"],
        "favorite_hotel_key":key,"watch_mode":"alert","enabled":True,
        "budget":budget,"budget_mode":mode,"price_drop_percent":percent}
    if hotel.get("country_code"):
        config["countries"]=hotel["country_code"]
    validate(config,today)
    return config
