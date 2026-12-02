"""Shared persistent derived climate cache; bounded new area requests."""
import asyncio
from time import monotonic
from aiohttp import ClientError
from .climate import URL,baseline,cell_for,query,summarize,period_summary
from .request_pool import DeferredSearch

class ClimateClient:
    def __init__(self,pool,store):
        self.pool,self.store=pool,store
        self.cache=None
        self.lock=asyncio.Lock()
        self.failed={}

    async def evaluate(self,offer,today,budget):
        cell=cell_for(offer)
        if cell is None:
            return None
        years=baseline(today)
        key=f"{years[0]}:{years[1]}:{cell[0]}:{cell[1]}"
        async with self.lock:
            if self.cache is None:
                data=await self.store.async_load()
                self.cache=data if isinstance(data,dict) else {}
            months=self.cache.get(key)
            if isinstance(months,dict):
                result=period_summary(months,offer,years)
                if result is not None:
                    return result
            now=monotonic()
            self.failed={k:v for k,v in self.failed.items() if v>now}
            if budget[0]<=0 or key in self.failed or (len(budget)>1 and key in budget[1]):
                return None
            budget[0]-=1
            if len(budget)>1:
                budget[1].add(key)
            try:
                payload=await self.pool.fetch(URL,query(cell,years))
                months=summarize(payload,years)
            except DeferredSearch:
                budget[0]=0
                return None
            except (ClientError,ValueError,OSError,asyncio.TimeoutError):
                self.failed[key]=monotonic()+3600
                self.failed=dict(list(self.failed.items())[-512:])
                return None
            self.cache.pop(key,None)
            self.cache[key]=months
            self.cache=dict(list(self.cache.items())[-512:])
            try:
                await self.store.async_save(self.cache)
            except (OSError,ValueError):
                pass
            return period_summary(months,offer,years)
