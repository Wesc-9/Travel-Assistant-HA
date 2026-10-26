"""Verify HA OS app manifest/bootstrap without starting third-party browser."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

import yaml

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"sas_finder"
module_spec=importlib.util.spec_from_file_location("sas_finder_bootstrap",APP/"bootstrap.py")
assert module_spec and module_spec.loader
boot=importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(boot)


class AddonContractTests(unittest.TestCase):
    def test_ha_supervisor_repository_and_app_structure(self):
        meta=yaml.safe_load((ROOT/"repository.yaml").read_text())
        app=yaml.safe_load((APP/"config.yaml").read_text())
        self.assertEqual(meta["url"],"https://github.com/Wesc-9/Eurobonus_HA")
        self.assertEqual(app["slug"],"sas_finder")
        self.assertEqual(app["arch"],["amd64"])
        self.assertIn({"type":"share","read_only":False},app["map"])
        self.assertFalse(any(m.get("type")=="homeassistant_config" for m in app["map"]))
        self.assertEqual(app["ports"]["8617/tcp"],8617)
        self.assertEqual(app["options"]["home_airports"],"TRD")
        self.assertEqual(app["webui"],"http://[HOST]:[PORT:8617]/points")
        self.assertEqual(app["options"]["auto_destinations"],"ALC")
        self.assertFalse(app["options"]["scheduler_enabled"])
        self.assertFalse(app["options"]["scan_on_start"])
        self.assertEqual(app["options"]["watch_refresh_minutes"],30)
        self.assertTrue((APP/"ha_site.py").is_file())
        self.assertIn("COPY ha_site.py", (APP/"Dockerfile").read_text())
        blueprint=(ROOT/"blueprints/automation/wesc9/sas_finder_daily_window.yaml").read_text()
        self.assertIn("hassio.app_start",blueprint)
        self.assertIn("hassio.app_stop",blueprint)
        self.assertIn("selector:" + chr(10) + "        app:", blueprint)
        self.assertTrue((APP/"Dockerfile").is_file())

    def test_defaults_require_nontrivial_dashboard_password(self):
        options=yaml.safe_load((APP/"config.yaml").read_text())["options"]
        with self.assertRaisesRegex(boot.AddonConfigurationError,"passord"):
            boot.build_env(options,parent={})
        self.assertNotIn("auth_password", options)
        self.assertEqual(
            yaml.safe_load((APP/"config.yaml").read_text())["schema"]["auth_password"],
            "password(12,)",
        )
        options["auth_password"]="some-long-different-password"
        configured=boot.build_env(options,parent={"AF_PROVIDER":"seats_aero","PATH":"/usr/bin"})
        self.assertEqual(configured["AF_PROVIDER"],"sas_direct")
        self.assertEqual(configured["AF_HOME_AIRPORTS"],"TRD")
        self.assertEqual(configured["AF_SCHEDULER_ENABLED"],"false")
        self.assertEqual(configured["AF_HA_DESTINATIONS"],"ALC")
        self.assertEqual(configured["AF_HA_SCAN_ON_START"],"false")
        self.assertEqual(configured["AF_DATA_DIR"],"/share/eurobonus/sas_finder")
        self.assertEqual(configured["AF_BASIC_AUTH_PASS"],"some-long-different-password")
        self.assertEqual(configured["PATH"],"/usr/bin")

    def test_multi_airport_and_strict_validation(self):
        options={
            "home_airports":"TRD, OSL,TRD",
            "auth_username":"eurobonus",
            "auth_password":"long-safe-dashboard-password",
            "network_refresh_hours":12,
            "daily_request_budget":100,
            "scheduler_enabled":True,
            "scan_on_start":True,
            "auto_destinations":"ALC,AGP",
            "watch_refresh_minutes":30,
        }
        self.assertEqual(boot.build_env(options,parent={"PATH":"/usr/bin"})["AF_HOME_AIRPORTS"],"TRD,OSL")
        self.assertEqual(boot.build_env(options,parent={})["AF_SCHEDULER_ENABLED"],"true")
        self.assertEqual(boot.build_env(options,parent={})["AF_HA_SCAN_ON_START"],"true")
        self.assertEqual(boot.build_env(options,parent={})["AF_HA_DESTINATIONS"],"ALC,AGP")
        for invalid in ["TRD;OSL","TR","../../config","TRD,1234"]:
            with self.assertRaises(boot.AddonConfigurationError):
                boot.build_env({**options,"home_airports":invalid},parent={})
        with self.assertRaises(boot.AddonConfigurationError):
            boot.build_env({**options,"daily_request_budget":100000},parent={})
        with self.assertRaises(boot.AddonConfigurationError):
            boot.build_env({**options,"watch_refresh_minutes":1},parent={})
        with self.assertRaises(boot.AddonConfigurationError):
            boot.build_env({**options,"auto_destinations":"ALC;AGP"},parent={})
        with self.assertRaises(boot.AddonConfigurationError):
            boot.build_env({**options,"auto_destinations":"ALC,AGP,BCN,PMI,LYS"},parent={})
        with self.assertRaises(boot.AddonConfigurationError):
            boot.build_env({**options,"auth_password":"short"},parent={})


if __name__=="__main__":
    unittest.main()
