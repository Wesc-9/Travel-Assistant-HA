"""Security and API-compatibility checks for optional upstream awardflights control."""
from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
import sys
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
pkg=types.ModuleType("custom_components.eurobonus_ha")
pkg.__path__=[str(ROOT/"custom_components/eurobonus_ha")]
sys.modules.setdefault("custom_components.eurobonus_ha",pkg)

from custom_components.eurobonus_ha.external_scanner import (
    validate_scanner_url, scan_payload, scan_jobs, scanner_call, ScannerBridgeError,
)


class Response:
    def __init__(self,status=200,payload=None):
        self.status=status
        self.headers={"content-type":"application/json"}
        self.payload=payload if payload is not None else {"status":"started"}

    async def __aenter__(self):
        return self

    async def __aexit__(self,*args):
        return None

    async def json(self):
        return self.payload


class Session:
    def __init__(self,response=None):
        self.response=response or Response()
        self.calls=[]

    def request(self,method,url,**kwargs):
        self.calls.append((method,url,kwargs))
        return self.response


def prefs(**updates):
    p={"origins":"TRD","destinations":"ALC","trip_type":"one_way",
       "start_date":"","end_date":"","lookahead_days":30}
    p.update(updates)
    return p


class ExternalScannerTests(unittest.TestCase):
    def test_url_private_only_and_no_credentials(self):
        self.assertEqual(
            validate_scanner_url("http://192.168.1.100:4000/"),
            "http://192.168.1.100:4000",
        )
        self.assertEqual(
            validate_scanner_url("http://127.0.0.1:4000"),
            "http://127.0.0.1:4000",
        )
        self.assertEqual(validate_scanner_url(""),"")
        blocked=[
            "https://google.com:4000",
            "https://8.8.8.8:4000",
            "http://169.254.169.254:80",
            "http://0.0.0.0:4000",
            "http://192.168.1.100:4000/api/scan",
            "http://user:password@192.168.1.100:4000",
            "http://192.168.1.100:4000/?url=x",
            "ftp://192.168.1.100:4000",
            "http://192.168.1.100",
            "http://100.64.0.1:4000",
            "http://192.0.0.10:4000",
            "http://198.18.0.1:4000",
        ]
        for url in blocked:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_scanner_url(url)

    def test_one_way_bounded_scan(self):
        scan=scan_payload(prefs(),date(2026,10,26))
        self.assertEqual(scan["origins"],["TRD"])
        self.assertEqual(scan["destinations"],["ALC"])
        self.assertEqual(scan["start_date"],"2026-10-26")
        self.assertEqual(scan["end_date"],"2026-11-01")
        self.assertEqual(scan["max_concurrency"],1)
        self.assertEqual(scan["skip_days"],14)
        self.assertNotIn("cookies",scan)
        self.assertNotIn("credentials",scan)

    def test_roundtrip_never_contains_self_routes_or_cross_destinations(self):
        jobs=scan_jobs(prefs(trip_type="round_trip",destinations="ALC,AGP"),
                       date(2026,10,26))
        pairs=[(x["origins"][0],x["destinations"][0]) for x in jobs]
        expected=[("TRD","ALC"),("TRD","AGP"),("ALC","TRD"),("AGP","TRD")]
        self.assertEqual(pairs,expected * 5)  # 30 days = five 7-day batches
        self.assertTrue(all(o!=d for o,d in pairs))
        self.assertEqual(len(jobs),20)
        self.assertTrue(all(len(x["origins"])==len(x["destinations"])==1 for x in jobs))

    def test_multi_destinations_one_way(self):
        jobs=scan_jobs(prefs(destinations="ALC,AGP,BCN"),date(2026,10,26))
        self.assertEqual(
            [x["destinations"] for x in jobs],
            [["ALC"],["AGP"],["BCN"]] * 5,
        )
        self.assertEqual(len(jobs),15)
        self.assertEqual(jobs[0]["end_date"],"2026-11-01")

    def test_sixty_day_window_fully_planned_as_manual_seven_day_jobs(self):
        jobs=scan_jobs(prefs(lookahead_days=60),date(2026,10,26))
        self.assertEqual(len(jobs),9)
        self.assertEqual(jobs[0]["start_date"],"2026-10-26")
        self.assertEqual(jobs[0]["end_date"],"2026-11-01")
        self.assertEqual(jobs[-1]["start_date"],"2026-12-21")
        self.assertEqual(jobs[-1]["end_date"],"2026-12-24")
        self.assertTrue(all(
            (date.fromisoformat(x["end_date"])-date.fromisoformat(x["start_date"])).days < 7
            for x in jobs
        ))
        self.assertEqual(len(scan_jobs(prefs(lookahead_days=30),date(2026,10,26))),5)

    def test_planner_bounds_excessive_airport_combinations(self):
        with self.assertRaisesRegex(ScannerBridgeError,"over 200"):
            scan_jobs(prefs(
                origins="TRD,OSL,BGO,SVG,BOO,TOS,AES,EVE",
                destinations="ALC,AGP,BCN,MAD,PMI,CDG,LHR,JFK",
                trip_type="round_trip",lookahead_days=60,
            ),date(2026,10,26))

    def test_start_calls_only_fixed_upstream_api(self):
        sess=Session()
        payload=scan_payload(prefs(),date(2026,10,26))
        result=asyncio.run(scanner_call(
            sess,"http://192.168.1.100:4000",method="POST",payload=payload))
        self.assertEqual(result["status"],"started")
        method,url,options=sess.calls[0]
        self.assertEqual(method,"POST")
        self.assertEqual(url,"http://192.168.1.100:4000/api/scan")
        self.assertEqual(options["json"],payload)
        self.assertFalse(options["allow_redirects"])

    def test_status_get_never_triggers_scan(self):
        sess=Session(Response(payload={"scanning":False,"results_count":3}))
        result=asyncio.run(scanner_call(sess,"http://127.0.0.1:4000"))
        self.assertEqual(result["results_count"],3)
        self.assertEqual(sess.calls[0][0],"GET")
        self.assertTrue(sess.calls[0][1].endswith("/api/scan/status"))

    def test_scanner_rejection_explained(self):
        sess=Session(Response(status=422))
        with self.assertRaisesRegex(ScannerBridgeError,"SAS credentials"):
            asyncio.run(scanner_call(
                sess,"http://192.168.1.100:4000",method="POST",payload={}))
        sess=Session(Response(status=409))
        with self.assertRaisesRegex(ScannerBridgeError,"already running"):
            asyncio.run(scanner_call(
                sess,"http://192.168.1.100:4000",method="POST",payload={}))


if __name__=="__main__":
    unittest.main()
