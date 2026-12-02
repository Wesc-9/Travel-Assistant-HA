import asyncio
import sys
import types
import unittest
from pathlib import Path
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.request_pool import RequestPool,DeferredSearch

class Response:
    def __init__(self,status=200):
        self.status=status
        self.headers={"Retry-After":"120"}
    async def __aenter__(self): return self
    async def __aexit__(self,*args): pass
    async def json(self): return {"results":[{"price":10}]}

class Session:
    def __init__(self):
        self.n=0
        self.status=200
    def get(self,*args,**kwargs):
        self.n+=1
        return Response(self.status)

class PoolTests(unittest.IsolatedAsyncioTestCase):
    async def test_cache_fresh_and_budget(self):
        s=Session()
        p=RequestPool(s,None,spacing=0,hour_limit=2,day_limit=3)
        a,b=await asyncio.gather(p.fetch("u",[("a",1)]),p.fetch("u",[("a",1)]))
        self.assertEqual(s.n,1)
        a["results"][0]["price"]=0
        self.assertEqual(b["results"][0]["price"],10)
        await p.fetch("u",[("a",1)],fresh=True)
        self.assertEqual(s.n,2)
        with self.assertRaises(DeferredSearch):
            await p.fetch("u",[("a",2)])
        self.assertEqual(s.n,2)
    async def test_retry_after(self):
        s=Session()
        s.status=429
        p=RequestPool(s,None,spacing=0)
        with self.assertRaises(DeferredSearch): await p.fetch("u",[])
        with self.assertRaises(DeferredSearch): await p.fetch("u",[])
        self.assertEqual(s.n,1)
        self.assertGreater(p.diagnostics()["backoff_seconds"],0)
