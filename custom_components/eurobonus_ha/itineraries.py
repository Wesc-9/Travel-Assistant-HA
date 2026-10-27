"""Assemble round trips from two authenticated-or-anonymous availability searches."""
from __future__ import annotations
from datetime import date

def pair_round_trips(outbounds:list[dict],returns:list[dict],
                     min_nights:int,max_nights:int,limit:int=150)->list[dict]:
    """One outward + one homeward record sharing the reverse endpoints."""
    output=[]
    for outgoing in outbounds:
        for inbound in returns:
            if not (outgoing["origin"]==inbound["destination"] and
                    outgoing["destination"]==inbound["origin"]):
                continue
            if outgoing.get("cabin") != inbound.get("cabin"):
                continue
            nights=(date.fromisoformat(inbound["date"])-date.fromisoformat(outgoing["date"])).days
            if not min_nights<=nights<=max_nights:
                continue
            out_price,in_price=outgoing.get("points"),inbound.get("points")
            total=out_price+in_price if out_price is not None and in_price is not None else None
            key=f"{outgoing['date']}|{inbound['date']}|{outgoing['origin']}|{outgoing['destination']}|{outgoing.get('cabin')}|{outgoing.get('flight_number')}|{inbound.get('flight_number')}"
            output.append({
                **outgoing,
                "date":outgoing["date"],"return_date":inbound["date"],
                "nights":nights,"points":total,
                "outbound_points":out_price,"inbound_points":in_price,
                "return_flight_number":inbound.get("flight_number"),
                "return_departure_time":inbound.get("departure_time"),
                "return_arrival_time":inbound.get("arrival_time"),
                "return_segments":inbound.get("segments", []),
                "return_route_via":inbound.get("route_via", []),
                "return_layovers":inbound.get("layovers", []),
                "return_longest_layover_minutes":inbound.get("longest_layover_minutes"),
                "return_duration_minutes":inbound.get("total_duration_minutes"),
                "return_seats":inbound.get("seats"),
                "outbound_stops":outgoing.get("stops"),
                "return_stops":inbound.get("stops"),
                # "stops" remains the outbound leg for compatibility,
                # but never imply the return leg has the same stop count.
                "return_layover_details":inbound.get("layover_details"),
                "trip_type":"round_trip","itinerary_key":key,
            })
    output.sort(key=lambda x:(x["points"] is None,x["points"] or 0,x["date"]))
    return output[:limit]
