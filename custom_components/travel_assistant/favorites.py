"""Create independent, explicitly enabled favorite hotel watches."""
from .search import DEFAULTS, validate, night_range

def favorite_watch(parent,hotel,key,budget,mode,percent,today,date_choice="inherit"):
    kind=parent.get("travel_type","package")
    if kind not in ("package","hotel"):
        raise ValueError("Favorite hotels require a hotel or package search")
    if date_choice not in ("inherit","flexible") or (date_choice=="flexible" and kind!="package"):
        raise ValueError("Invalid favorite date choice")
    if not isinstance(hotel.get("hotel_name"),str) or not hotel["hotel_name"].strip():
        raise ValueError("Favorite has no hotel name")
    if type(budget) is not int or not 1<=budget<=10000000 or mode not in ("total","per_person","per_night") or type(percent) is not int or not 0<=percent<=90:
        raise ValueError("Invalid favorite price settings")
    config={**DEFAULTS,**parent,"name":hotel["hotel_name"],"hotel":hotel["hotel_name"],
        "favorite_hotel_key":key,"watch_mode":"alert","enabled":True,
        "budget":budget,"budget_mode":mode,"price_drop_percent":percent}
    if hotel.get("country_code"):
        config["countries"]=hotel["country_code"]
    if kind=="hotel":
        config.update(hotel_search_mode="name",hotel_exact_name=True)
    if date_choice=="flexible":
        lo,hi=night_range(parent)
        config.update(date_mode="none",nights=lo,nights_max=hi,departure_end="")
    validate(config,today)
    return config
