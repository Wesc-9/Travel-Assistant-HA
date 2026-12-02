"""Validated installation-wide price archive policy."""
DEFAULT_POLICY={"detail_days":7,"daily_days":365,"retention_days":1825,"favorite_daily_days":1825,"max_mb":1024}
BOUNDS={"detail_days":(1,30),"daily_days":(30,730),"retention_days":(90,1825),"favorite_daily_days":(30,1825),"max_mb":(64,4096)}

def validate_policy(raw):
    p={**DEFAULT_POLICY,**raw}
    if set(p)!=set(DEFAULT_POLICY):
        raise ValueError("Unknown archive setting")
    for key,(lo,hi) in BOUNDS.items():
        if type(p[key]) is not int or not lo<=p[key]<=hi:
            raise ValueError("Invalid archive setting: "+key)
    if not p["detail_days"]<=p["daily_days"]<=p["favorite_daily_days"]<=p["retention_days"]:
        raise ValueError("Retention must satisfy detail <= daily <= favorite daily <= total")
    return p
