"""Bounded, privacy-light price history and new/lowered fare detection."""
from __future__ import annotations
from datetime import datetime,timezone

MAX_FLIGHTS=600
MAX_SAMPLES=10

def update_history(previous:dict,flights:list[dict],key_fn):
    """Return (state, freshly seen, decreased) without altering previous dict."""
    when=datetime.now(timezone.utc).isoformat()
    state={k:dict(v) for k,v in (previous or {}).items()}
    new=[]
    drops=[]
    for flight in flights:
        key=key_fn(flight)
        price=flight.get("points")
        old=state.get(key)
        if old is None:
            new.append(flight)
            state[key]={"first_seen":when,"last_seen":when,
                        "first_points":price,"last_points":price,
                        "lowest_points":price,
                        "samples":[{"time":when,"points":price}]}
            continue
        prior=old.get("last_points")
        if prior is not None and price is not None and price<prior:
            drops.append({**flight,"previous_points":prior,"price_drop_points":prior-price})
        old["last_seen"]=when
        old["last_points"]=price
        if price is not None and (old.get("lowest_points") is None or price<old["lowest_points"]):
            old["lowest_points"]=price
        if price!=prior:
            old["samples"]=(old.get("samples",[])+[{"time":when,"points":price}])[-MAX_SAMPLES:]
        state[key]=old
    if len(state)>MAX_FLIGHTS:
        sorted_items=sorted(state.items(),key=lambda t:t[1].get("last_seen",""),reverse=True)
        state=dict(sorted_items[:MAX_FLIGHTS])
    return state,new,drops
