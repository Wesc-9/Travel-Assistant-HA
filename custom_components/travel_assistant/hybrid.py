"""Bounded broad-first Norway scanning for the documented Restplass endpoints."""
from .locations import AIRPORTS, selected_codes

def enabled(config):
    return config.get("travel_type","package") in ("package","flight") and "NO" in selected_codes(config.get("origin_countries",""))

def partition(config,queries):
    origin="orig" if config.get("travel_type")=="flight" else "origin_airport_code"
    priority=set(selected_codes(config.get("airports","")))
    broad,seen,preferred,detail=[],set(),[],[]
    for q in queries:
        params=dict(q)
        airport=params.get(origin)
        if AIRPORTS.get(airport,(None,None))[0]=="NO" and params.get("pg",0)==0:
            wide=[(k,v) for k,v in q if k!=origin]
            key=tuple(wide)
            if key not in seen:
                broad.append(wide)
                seen.add(key)
        if airport in priority:
            preferred.append(q)
        else:
            detail.append(q)
    return {"broad":broad,"priority":preferred,"detail":detail}

def schedule(config,queries,cursors):
    groups=partition(config,queries)
    limits={"broad":12,"priority":2,"detail":10 if config.get("watch_mode")=="market" else 2}
    plan=[]
    for name,items in groups.items():
        if not items:
            continue
        offset=cursors.get(name,0)%len(items)
        rotated=items[offset:]+items[:offset]
        plan.extend((name,q) for q in rotated[:limits[name]])
    return groups,plan

def advance(cursors,groups,completed):
    return {name:(cursors.get(name,0)+completed.get(name,0))%len(items) if items else 0 for name,items in groups.items()}
