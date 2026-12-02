"""Local-time schedules; no catch-up bursts after downtime."""
import re

DEFAULTS={"schedule_mode":"interval","search_times":"08:00,18:00"}

def times(value):
    if not isinstance(value,str):
        raise ValueError("invalid_schedule")
    parts=[x.strip() for x in value.split(",") if x.strip()]
    if not parts or len(parts)>24 or any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",x) for x in parts):
        raise ValueError("invalid_schedule")
    return sorted(set(parts))

def validate_schedule(config):
    mode=config.get("schedule_mode","interval")
    if mode not in ("interval","fixed","manual"):
        raise ValueError("invalid_schedule")
    if mode!="fixed":
        return
    values=times(config.get("search_times",DEFAULTS["search_times"]))
    if config.get("travel_type")=="hotel" or config.get("watch_mode")=="market":
        if len(values)!=1:
            raise ValueError("one_daily_search")
    minutes=[int(x[:2])*60+int(x[3:]) for x in values]
    if len(minutes)>1 and any(b-a<60 for a,b in zip(minutes,minutes[1:]+[minutes[0]+1440])):
        raise ValueError("invalid_schedule")

def configured_times(config):
    if config.get("schedule_mode","interval")!="fixed":
        return []
    validate_schedule(config)
    return times(config.get("search_times",DEFAULTS["search_times"]))
