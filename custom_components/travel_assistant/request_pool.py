"""Bounded shared provider request queue; no background workers to leak on unload."""
import asyncio
from collections import OrderedDict, deque
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import monotonic, time

class DeferredSearch(Exception):
    """Provider request budget/backoff prevents a complete search."""

def retry_delay(value):
    try:
        seconds=float(value)
        if seconds>=0 and seconds!=float("inf"):
            return max(60,seconds)
    except (TypeError,ValueError):
        pass
    try:
        dt=parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt=dt.replace(tzinfo=timezone.utc)
        return max(60,(dt-datetime.now(timezone.utc)).total_seconds())
    except (TypeError,ValueError,OverflowError):
        return 900

class RequestPool:
    def __init__(self,session,timeout,*,spacing=2,ttl=300,hour_limit=60,day_limit=300,clock=monotonic,wall_clock=time,store=None,reserve_hour=0,reserve_day=0):
        self.session=session
        self.timeout=timeout
        self.spacing=spacing
        self.ttl=ttl
        self.hour_limit=hour_limit
        self.day_limit=day_limit
        self.clock=clock
        self.wall_clock=wall_clock
        self.store=store
        self.reserve_hour=min(reserve_hour,max(0,hour_limit-1))
        self.reserve_day=min(reserve_day,max(0,day_limit-1))
        self.lock=asyncio.Lock()
        self.cache=OrderedDict()
        self.calls=deque()
        self.next_call=0
        self.blocked_until=0
        self.cache_hits=0
        self.pending=0
        self.total_requests=0

    async def restore(self):
        if self.store is None:
            return
        saved=await self.store.async_load()
        if not isinstance(saved,dict):
            return
        now,wall=self.clock(),self.wall_clock()
        stamps=saved.get("calls",[])
        if not isinstance(stamps,list):
            raise ValueError("Invalid saved request budget")
        self.calls=deque(sorted(now-max(0,wall-t) for t in stamps if type(t) in (float,int) and wall-86400<t<=wall+86400))
        until=saved.get("blocked_until",0)
        if type(until) in (float,int):
            self.blocked_until=now+max(0,until-wall)

    async def _persist(self):
        if self.store is None:
            return
        now,wall=self.clock(),self.wall_clock()
        try:
            await self.store.async_save({"calls":[wall-(now-t) for t in self.calls],"blocked_until":wall+max(0,self.blocked_until-now)})
        except Exception:
            raise DeferredSearch("Unable to persist request budget") from None

    def _prune(self,now):
        while self.calls and self.calls[0]<=now-86400:
            self.calls.popleft()
        for k,(stamp,_) in list(self.cache.items()):
            if stamp<=now-self.ttl:
                self.cache.pop(k,None)

    def diagnostics(self):
        now=self.clock()
        self._prune(now)
        return {"requests_last_hour":sum(t>now-3600 for t in self.calls),"requests_last_day":len(self.calls),
                "hour_limit":self.hour_limit,"day_limit":self.day_limit,"cache_hits":self.cache_hits,
                "reserve_hour":self.reserve_hour,"reserve_day":self.reserve_day,"pending":self.pending,"backoff_seconds":max(0,round(self.blocked_until-now))}

    async def fetch(self,url,params,*,fresh=False,priority=False):
        # Preserve repeated parameters and their original relative order.
        key=(url,tuple(sorted(params,key=lambda item:item[0])))
        self.pending+=1
        try:
            async with self.lock:
                now=self.clock()
                self._prune(now)
                if not fresh and key in self.cache:
                    self.cache_hits+=1
                    self.cache.move_to_end(key)
                    return deepcopy(self.cache[key][1])
                if now<self.blocked_until:
                    raise DeferredSearch("Provider backoff active")
                hourly=self.hour_limit if fresh or priority else self.hour_limit-self.reserve_hour
                daily=self.day_limit if fresh or priority else self.day_limit-self.reserve_day
                if sum(t>now-3600 for t in self.calls)>=hourly or len(self.calls)>=daily:
                    raise DeferredSearch("Shared request budget exhausted")
                delay=max(0,self.next_call-now)
                if delay:
                    await asyncio.sleep(delay)
                now=self.clock()
                self.calls.append(now)
                await self._persist()
                self.total_requests+=1
                self.next_call=now+self.spacing
                async with self.session.get(url,params=params,timeout=self.timeout,allow_redirects=False) as response:
                    if response.status in (429,503):
                        self.blocked_until=max(self.blocked_until,self.clock()+retry_delay(response.headers.get("Retry-After")))
                        await self._persist()
                        raise DeferredSearch("Provider requested backoff")
                    if response.status!=200:
                        raise ValueError(f"Provider HTTP {response.status}")
                    payload=await response.json()
                self.cache[key]=(self.clock(),payload)
                self.cache.move_to_end(key)
                while len(self.cache)>128:
                    self.cache.popitem(last=False)
                return deepcopy(payload)
        finally:
            self.pending-=1
