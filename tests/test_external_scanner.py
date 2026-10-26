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
    validate_scanner_url, scan_payload, scanner_call, ScannerBridgeError,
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

    def test_roundtrip_union_bounded_not_hidden_cartesian_requests(self):
        scan=scan_payload(prefs(trip_type="round_trip"),date(2026,10,26))
        self.assertEqual(scan["origins"],["ALC","TRD"])
        self.assertEqual(scan["destinations"],["ALC","TRD"])
        with self.assertRaises(ScannerBridgeError):
            scan_payload(prefs(trip_type="round_trip",destinations="ALC,AGP"),
                         date(2026,10,26))

    def test_multi_destinations_one_way(self):
        scan=scan_payload(prefs(destinations="ALC,AGP,BCN"),date(2026,10,26))
        self.assertEqual(scan["destinations"],["AGP","ALC","BCN"])
        self.assertEqual(scan["end_date"],"2026-11-01")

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
