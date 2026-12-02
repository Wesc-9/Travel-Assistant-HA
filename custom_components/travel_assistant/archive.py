"""Shared SQLite price archive. All methods are synchronous; call in HA executor."""
from contextlib import contextmanager
from datetime import date, timedelta
import hashlib
import json
import os
import sqlite3
from .history import stats, ALERT_MIN_DAYS
from .archive_policy import validate_policy

MAX_BYTES=1024**3
RETENTION_DAYS=1825
DAILY_DAYS=365
DETAIL_DAYS=7

def product_key(offer,config):
    # Same itinerary plus party/board/baggage and fare basis; filter-only changes
    # (stars, pool, geography, budget) do not make another copy of a price.
    basis=[offer["history_key"],offer.get("travel_type","package"),
           config["adults"],config["children"],config["infants"],
           offer.get("board_type",config.get("board","any")),
           config.get("direct",False), config.get("checked_bag",0),
           config.get("carryon_bag",0), offer.get("bag_info",{}).get("status")]
    if offer.get("travel_type")=="hotel":
        from .hotel import ages
        basis.extend([sorted(ages(config)),config.get("hotel_free_cancellation",False)])
    return "offer:"+hashlib.sha256(json.dumps(basis,sort_keys=True).encode()).hexdigest()

def search_key(scope):
    return "search:"+scope

def legacy_key(scope,key):
    return search_key(scope) if key=="search" else "legacy:"+scope+":"+key

def comparison(points,price):
    s=stats(points)
    ref=s["median"]
    return {**s,"discount_percent":round((ref-price)/ref*100,1) if ref and s["days_observed"]>=ALERT_MIN_DAYS else None}

class Archive:
    def __init__(self,path,policy=None):
        self.path=str(path)
        self.policy=validate_policy(policy or {})

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=30)
        try:
            db.execute("PRAGMA busy_timeout=30000")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA max_page_count="+str(self.policy["max_mb"]*1048576//db.execute("PRAGMA page_size").fetchone()[0]))
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        with self.connect() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS series (
                key TEXT PRIMARY KEY, hotel TEXT, name TEXT, destination TEXT,
                first_day TEXT NOT NULL, last_day TEXT NOT NULL
              );
              CREATE TABLE IF NOT EXISTS daily (
                key TEXT REFERENCES series(key) ON DELETE CASCADE, day TEXT,
                low INTEGER NOT NULL, high INTEGER, last INTEGER,
                last_at TEXT, PRIMARY KEY(key,day)
              ) WITHOUT ROWID;
              CREATE INDEX IF NOT EXISTS daily_day ON daily(day);
              CREATE TABLE IF NOT EXISTS detail (
                key TEXT REFERENCES series(key) ON DELETE CASCADE, at TEXT,
                day TEXT NOT NULL, price INTEGER NOT NULL, PRIMARY KEY(key,at)
              ) WITHOUT ROWID;
              CREATE INDEX IF NOT EXISTS detail_day ON detail(day);
              CREATE TABLE IF NOT EXISTS weekly (
                key TEXT REFERENCES series(key) ON DELETE CASCADE, week TEXT,
                low INTEGER NOT NULL, high INTEGER, last INTEGER,
                last_day TEXT NOT NULL, PRIMARY KEY(key,week)
              ) WITHOUT ROWID;
              CREATE INDEX IF NOT EXISTS weekly_week ON weekly(week);
              CREATE TABLE IF NOT EXISTS records (
                key TEXT PRIMARY KEY REFERENCES series(key) ON DELETE CASCADE,
                low INTEGER NOT NULL, high INTEGER, low_day TEXT NOT NULL, high_day TEXT
              );
              CREATE TABLE IF NOT EXISTS aliases (
                scope TEXT, old_key TEXT, key TEXT REFERENCES series(key) ON DELETE CASCADE,
                PRIMARY KEY(scope,old_key)
              ) WITHOUT ROWID;
              CREATE TABLE IF NOT EXISTS favorites (entry TEXT,hotel TEXT,PRIMARY KEY(entry,hotel)) WITHOUT ROWID;
              CREATE TABLE IF NOT EXISTS migrations (entry TEXT PRIMARY KEY);
              CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT);
            """)

    @staticmethod
    def _record(db,key,day,at,price,hotel=None,name=None,destination=None,detail=True,legacy=False):
        db.execute("""INSERT INTO series VALUES(?,?,?,?,?,?)
          ON CONFLICT(key) DO UPDATE SET first_day=min(first_day,excluded.first_day),
          last_day=max(last_day,excluded.last_day), hotel=coalesce(excluded.hotel,hotel),
          name=coalesce(excluded.name,name),destination=coalesce(excluded.destination,destination)""",
          (key,hotel,name,destination,day,day))
        db.execute("""INSERT INTO daily VALUES(?,?,?,?,?,?)
          ON CONFLICT(key,day) DO UPDATE SET low=min(low,excluded.low),high=CASE WHEN excluded.high IS NULL THEN high WHEN high IS NULL THEN excluded.high ELSE max(high,excluded.high) END,
          last=CASE WHEN excluded.last_at IS NOT NULL AND (last_at IS NULL OR excluded.last_at>=last_at) THEN excluded.last ELSE last END,
          last_at=CASE WHEN excluded.last_at IS NULL THEN last_at WHEN last_at IS NULL THEN excluded.last_at ELSE max(last_at,excluded.last_at) END""",(key,day,price,None if legacy else price,None if legacy else price,None if legacy else at))
        db.execute("""INSERT INTO records VALUES(?,?,?,?,?)
          ON CONFLICT(key) DO UPDATE SET low_day=CASE WHEN excluded.low<low THEN excluded.low_day ELSE low_day END,
          high_day=CASE WHEN excluded.high IS NOT NULL AND (high IS NULL OR excluded.high>high) THEN excluded.high_day ELSE high_day END,
          low=min(low,excluded.low),high=CASE WHEN excluded.high IS NULL THEN high WHEN high IS NULL THEN excluded.high ELSE max(high,excluded.high) END""",(key,price,None if legacy else price,day,None if legacy else day))
        if detail:
            previous=db.execute("SELECT price FROM detail WHERE key=? ORDER BY at DESC LIMIT 1",(key,)).fetchone()
            if previous is None or previous[0]!=price:
                db.execute("INSERT OR REPLACE INTO detail VALUES(?,?,?,?)",(key,at,day,price))

    def migrate(self,entry,raw,today):
        """Import old daily lows exactly once; never pretend they were last/high prices."""
        if not isinstance(raw,dict):
            return
        with self.connect() as db:
            if db.execute("SELECT 1 FROM migrations WHERE entry=?",(entry,)).fetchone():
                return
            for full,values in raw.items():
                if not isinstance(full,str) or ":" not in full or not isinstance(values,dict):
                    continue
                scope,key=full.split(":",1)
                if len(scope)!=64 or (key!="search" and len(key)!=64):
                    continue
                for day,price in values.items():
                    try:
                        observed=date.fromisoformat(day)
                    except (ValueError,TypeError):
                        continue
                    if not today-timedelta(days=364)<=observed<=today or type(price) is not int or price<=0:
                        continue
                    self._record(db,legacy_key(scope,key),day,day+"T00:00:00Z",price,detail=False,legacy=True)
            db.execute("INSERT INTO migrations VALUES(?)",(entry,))

    def set_favorites(self,entry,hotels):
        with self.connect() as db:
            db.execute("DELETE FROM favorites WHERE entry=?",(entry,))
            db.executemany("INSERT INTO favorites VALUES(?,?)",[(entry,k) for k in hotels])

    def record(self,scope,config,offers,today,at,complete=True,summary_offers=None):
        day=today.isoformat()
        with self.connect() as db:
            for offer in offers:
                key=product_key(offer,config)
                self._record(db,key,day,at,offer["total_price"],offer.get("hotel_key"),offer.get("hotel_name"),offer.get("destination_name"))
                db.execute("INSERT INTO aliases VALUES(?,?,?) ON CONFLICT(scope,old_key) DO UPDATE SET key=excluded.key",(scope,offer["history_key"],key))
            summary=offers if summary_offers is None else summary_offers
            if summary and complete:
                self._record(db,search_key(scope),day,at,min(o["total_price"] for o in summary),name=config.get("name"))
            self._cleanup(db,today)

    def _cleanup(self,db,today):
        day=today.isoformat()
        last=db.execute("SELECT value FROM meta WHERE key='cleanup'").fetchone()
        policy=self.policy
        cleanup_key=day+":"+json.dumps(policy,sort_keys=True)
        if last and last[0]==cleanup_key:
            return
        detail_cut=(today-timedelta(days=policy["detail_days"]-1)).isoformat()
        daily_cut=(today-timedelta(days=policy["daily_days"]-1)).isoformat()
        favorite_cut=(today-timedelta(days=policy["favorite_daily_days"]-1)).isoformat()
        oldest=(today-timedelta(days=policy["retention_days"]-1)).isoformat()
        db.execute("DELETE FROM detail WHERE day<?",(detail_cut,))
        # Only roll non-favorites after a year. Keep favorites' daily points up to five years.
        # SQLite strftime week start Monday, including Sunday and year boundaries.
        db.execute("""INSERT INTO weekly(key,week,low,high,last,last_day)
          SELECT d.key,date(d.day,'-' || ((CAST(strftime('%w',d.day) AS INTEGER)+6)%7) || ' days'),
          min(d.low),max(d.high),
          (SELECT x.last FROM daily x WHERE x.key=d.key AND x.day=maxday.last_day),
          maxday.last_day
          FROM daily d JOIN series s ON s.key=d.key
          JOIN (SELECT key,date(day,'-' || ((CAST(strftime('%w',day) AS INTEGER)+6)%7) || ' days') AS wk,max(day) AS last_day
                FROM daily x WHERE x.day<? OR (x.day<? AND NOT EXISTS(SELECT 1 FROM series z JOIN favorites f ON f.hotel=z.hotel WHERE z.key=x.key)) GROUP BY key,wk) maxday
            ON maxday.key=d.key AND maxday.wk=date(d.day,'-' || ((CAST(strftime('%w',d.day) AS INTEGER)+6)%7) || ' days')
          WHERE d.day<? OR (d.day<? AND (s.hotel IS NULL OR NOT EXISTS(SELECT 1 FROM favorites f WHERE f.hotel=s.hotel)))
          GROUP BY d.key,maxday.wk
          ON CONFLICT(key,week) DO UPDATE SET low=min(low,excluded.low),high=CASE WHEN excluded.high IS NULL THEN high WHEN high IS NULL THEN excluded.high ELSE max(high,excluded.high) END,
          last=CASE WHEN excluded.last_day>=last_day THEN excluded.last ELSE last END,last_day=max(last_day,excluded.last_day)""",(favorite_cut,daily_cut,favorite_cut,daily_cut))
        db.execute("""DELETE FROM daily WHERE day<? OR (day<? AND key IN (SELECT key FROM series s WHERE
          s.hotel IS NULL OR NOT EXISTS(SELECT 1 FROM favorites f WHERE f.hotel=s.hotel)))""",(favorite_cut,daily_cut))
        db.execute("DELETE FROM daily WHERE day<?",(oldest,))
        db.execute("DELETE FROM weekly WHERE last_day<?",(oldest,))
        db.execute("INSERT INTO meta VALUES('cleanup',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(cleanup_key,))

    def _keys(self,db,scope,key,product=None):
        if key=="search":
            return [search_key(scope)]
        if product is None:
            row=db.execute("SELECT key FROM aliases WHERE scope=? AND old_key=?",(scope,key)).fetchone()
            product=row[0] if row else None
        return [k for k in (product,legacy_key(scope,key)) if k]

    def _daily(self,db,keys,start,end):
        marks=",".join("?" for _ in keys)
        return [[day,low] for day,low in db.execute(
            f"SELECT day,min(low) FROM daily WHERE key IN ({marks}) AND day>=? AND day<=? GROUP BY day ORDER BY day",(*keys,start,end))]

    def comparisons(self,scope,config,offers,today):
        result={}
        start=(today-timedelta(days=30)).isoformat()
        end=(today-timedelta(days=1)).isoformat()
        with self.connect() as db:
            for offer in offers:
                old=offer["history_key"]
                keys=self._keys(db,scope,old,product_key(offer,config))
                points=self._daily(db,keys,start,end)
                result[old]=comparison(points,offer["total_price"])
                week_start=(today-timedelta(days=7)).isoformat()
                result[old]["weekly_discount_percent"]=comparison([point for point in points if point[0]>=week_start],offer["total_price"])["discount_percent"]
                marks=",".join("?" for _ in keys)
                previous=db.execute(f"SELECT min(low) FROM records WHERE key IN ({marks})",keys).fetchone()[0]
                result[old].update(previous_all_time_low=previous,new_record=previous is not None and offer["total_price"]<previous)
        return result

    def read(self,scope,key,today,days):
        start=(today-timedelta(days=days-1)).isoformat()
        end=today.isoformat()
        with self.connect() as db:
            keys=self._keys(db,scope,key)
            marks=",".join("?" for _ in keys)
            points=self._daily(db,keys,start,end)
            weekly=[[week,low] for week,low in db.execute(f"SELECT week,min(low) FROM weekly WHERE key IN ({marks}) AND last_day>=? AND week<=? GROUP BY week ORDER BY week",(*keys,start,end))] 
            highs=[x[0] for x in db.execute(f"SELECT max(high) FROM daily WHERE key IN ({marks}) AND day>=? AND day<=?",(*keys,start,end)) if x[0] is not None]
            if weekly:
                highs += [x[0] for x in db.execute(f"SELECT max(high) FROM weekly WHERE key IN ({marks}) AND last_day>=? AND week<=?",(*keys,start,end)) if x[0] is not None]
            alltime=db.execute(f"SELECT min(low),max(high) FROM records WHERE key IN ({marks})",keys).fetchone()
            intraday=[[at,price] for at,price in db.execute(f"SELECT at,min(price) FROM detail WHERE key IN ({marks}) AND day>=? GROUP BY at ORDER BY at",(*keys,max(start,(today-timedelta(days=self.policy["detail_days"]-1)).isoformat())))] if days<=30 else []
            summary=stats(points)
            if weekly:
                summary["lowest"]=min([p[1] for p in points+weekly])
                summary["median"]=None # daily and weekly lows are not equivalent samples
            summary["highest"]=max(highs) if highs else None
            if summary["lowest"] is not None and (summary["highest"] is None or summary["highest"]<summary["lowest"]):
                summary["highest"]=None
            return {**summary,"points":points,"weekly_points":weekly,"intraday":intraday,"weeks_observed":len(weekly),"all_time_low":alltime[0],"all_time_high":alltime[1],"days":days,"currency":"NOK","database_bytes":self.size()}

    def size(self):
        return sum(os.path.getsize(p) for p in (self.path,self.path+"-wal",self.path+"-shm",self.path+"-journal") if os.path.exists(p))
