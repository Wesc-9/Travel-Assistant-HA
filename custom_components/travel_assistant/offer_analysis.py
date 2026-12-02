"""Comparable observed alternatives within the same search, no additional API calls."""
from .search import identity

def alternatives(offers):
    # Conservative comparison: same hotel, destination, exact room/board/supplier,
    # duration and booking party (the same search); no cross-product assumptions.
    result={}
    packages=[o for o in offers if o.get("travel_type","package")=="package" and all(o.get(k) for k in ("hotel_key","room_type","supplier_name","origin_airport_code","departure_date","return_date","number_of_nights","destination_name"))]
    for offer in packages:
        base=("hotel_key","room_type","board_type","supplier_name","number_of_nights","destination_name","country_code")
        comparable=[o for o in packages if all(o.get(k)==offer.get(k) for k in base) and o["total_price"]<offer["total_price"]]
        airport=[o for o in comparable if o["origin_airport_code"]!=offer["origin_airport_code"] and o["departure_date"][:10]==offer["departure_date"][:10] and o["return_date"][:10]==offer["return_date"][:10]]
        dates=[o for o in comparable if o["origin_airport_code"]==offer["origin_airport_code"] and o["departure_date"][:10]!=offer["departure_date"][:10]]
        choices={}
        for label,items in (("airport",airport),("dates",dates)):
            if items:
                best=min(items,key=lambda o:o["total_price"])
                choices[label]={k:best[k] for k in ("origin_airport_code","departure_date","return_date","total_price","url") if k in best}
                choices[label]["difference_nok"]=offer["total_price"]-best["total_price"]
        if choices:result[identity(offer)]=choices
    return result
