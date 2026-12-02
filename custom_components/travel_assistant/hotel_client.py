"""Shared persisted request budget, active free plan required."""
import asyncio
from datetime import datetime,timezone
from aiohttp import ClientTimeout
from .request_pool import DeferredSearch,retry_delay
from .hotel import URL,ACCOUNT

class HotelClient:
    def __init__(self,session,store):
        self.session,self.store=session,store
        self.lock=asyncio.Lock()
        self.calls=None
        self.remaining=None
        self.blocked_until=0
    def diagnostics(self):
        now=datetime.now(timezone.utc).timestamp()
        return {"hotel_requests_31d":sum(t>now-31*86400 for t in (self.calls or [])),"hotel_local_limit":200,"hotel_provider_remaining":self.remaining}
    async def _json(self,url,params):
        try:
            async with self.session.get(url,params=params,timeout=ClientTimeout(total=40),allow_redirects=False) as response:
                if response.status==429:
                    self.blocked_until=datetime.now(timezone.utc).timestamp()+retry_delay(response.headers.get("Retry-After"))
                    raise DeferredSearch("Hotel provider rate limit")
                if response.status!=200:raise ValueError("Hotel provider HTTP error")
                data=await response.json()
                if not isinstance(data,dict):raise ValueError("Invalid hotel provider response")
                return data
        except DeferredSearch:
            raise
        except Exception:
            # HTTP errors may contain the credential-bearing URL.
            raise ValueError("Hotel provider request failed") from None
    async def check_account(self,key):
        """Account verification does not run a hotel search or expose credentials."""
        account=await self._json(ACCOUNT,{"api_key":key})
        left=account.get("plan_searches_left")
        if account.get("account_status")!="Active" or type(account.get("plan_monthly_price")) not in (int,float) or account["plan_monthly_price"]!=0 or type(left) is not int:
            raise ValueError("Active free plan required")
        self.remaining=left
        return left

    async def fetch(self,params,key):
        async with self.lock:
            now=datetime.now(timezone.utc).timestamp()
            if now<self.blocked_until:raise DeferredSearch("Hotel provider backoff")
            if self.calls is None:
                raw=await self.store.async_load()
                self.calls=[x for x in raw if type(x) in (int,float)] if isinstance(raw,list) else []
            self.calls=[x for x in self.calls if x>now-31*86400]
            if len(self.calls)>=200:raise DeferredSearch("Hotel request budget exhausted")
            account=await self._json(ACCOUNT,{"api_key":key})
            left=account.get("plan_searches_left")
            self.remaining=left if type(left) is int else None
            if account.get("account_status")!="Active" or type(account.get("plan_monthly_price")) not in (int,float) or account["plan_monthly_price"]!=0 or type(left) is not int or left<1:
                raise DeferredSearch("Active free plan with remaining searches required")
            try:
                await self.store.async_save([*self.calls,now])
            except Exception:
                raise DeferredSearch("Hotel quota could not be persisted") from None
            self.calls.append(now)
            self.remaining=left-1
            return await self._json(URL,{**dict(params),"api_key":key})
