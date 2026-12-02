import sys,types,unittest
from pathlib import Path
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.schedule import configured_times,validate_schedule

class ScheduleTest(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(configured_times({"schedule_mode":"fixed","search_times":"18:30,08:00,08:00"}),["08:00","18:30"])
        for value in ("08:00,08:30","23:30,00:00","25:00",""):
            with self.assertRaises(ValueError):
                validate_schedule({"schedule_mode":"fixed","search_times":value})
    def test_modes(self):
        self.assertEqual(configured_times({"schedule_mode":"manual"}),[])
        with self.assertRaisesRegex(ValueError,"one_daily_search"):
            validate_schedule({"schedule_mode":"fixed","search_times":"08:00,18:00","travel_type":"hotel"})
