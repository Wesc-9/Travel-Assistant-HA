import sys,types,unittest
from pathlib import Path
pkg=types.ModuleType("travel_assistant")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/travel_assistant")]
sys.modules.setdefault("travel_assistant",pkg)
from travel_assistant.form_input import mobile_services,mobile_options,flatten_form

class FormInputTest(unittest.TestCase):
    def test_multiple_mobiles_and_legacy(self):
        self.assertEqual(mobile_services("mobile_app_one, mobile_app_two,mobile_app_one"),["mobile_app_one","mobile_app_two"])
        self.assertEqual(flatten_form({"notify_service":["mobile_app_one","mobile_app_two"]})["notify_service"],"mobile_app_one,mobile_app_two")
        self.assertEqual(flatten_form({"notify_service":[]})["notify_service"],"")
        options=mobile_options({"mobile_app_one":{},"notify":{}},"mobile_app_old")
        self.assertEqual({o["value"] for o in options},{"mobile_app_one","mobile_app_old"})
    def test_collapsed_country_section_and_numbers(self):
        self.assertEqual(flatten_form({"country_filters":{"excluded_countries":["EG","ES"]},"adults":2.0,"nights":14.0,"guest_rating":8.5}),{"excluded_countries":["EG","ES"],"adults":2,"nights":14,"guest_rating":8.5})
        self.assertEqual(flatten_form({"country_filters":{"excluded_countries":[]}}),{"excluded_countries":[]})
        self.assertEqual(flatten_form({}),{})

    def test_conditional_dates(self):
        from datetime import date
        from travel_assistant.form_input import date_input,date_error,DATE_FIELDS
        from travel_assistant.search import DEFAULTS,date_window,night_range
        today=date(2026,12,2)
        base={**DEFAULTS,"start":"2027-01-01","end":"2027-02-01","departure_end":"2027-01-20","date_mode":"exact"}
        exact=date_input(base,{"start":"2027-01-03","end":"2027-01-17","nights":1,"horizon_days":1})
        self.assertEqual(night_range(exact),(14,14))
        self.assertEqual(exact["nights"],base["nights"])
        self.assertIsNone(date_error(exact,today))
        fixed=date_input({**base,"date_mode":"fixed"},{"start":"2027-01-01","end":"2027-02-01","nights":7,"nights_max":14})
        self.assertEqual(fixed["departure_end"],"")
        rolling=date_input({**base,"date_mode":"rolling"},{"lead_days":2,"horizon_days":30,"nights":7,"nights_max":14,"start":"1999-01-01"})
        self.assertEqual(rolling["start"],base["start"])
        self.assertEqual(date_window(rolling,today),(date(2026,12,4),date(2027,1,1)))
        self.assertIsNone(date_error(rolling,today))
        self.assertEqual(date_error({**rolling,"horizon_days":3},today),"invalid_dates")
        self.assertIsNone(date_error({**rolling,"date_mode":"rolling_departure","horizon_days":3},today))
        self.assertNotIn("nights",DATE_FIELDS["exact"])
        self.assertNotIn("start",DATE_FIELDS["rolling"])

    def test_quiet_hours(self):
        from datetime import datetime
        from travel_assistant.form_input import quiet_now
        c={"quiet_hours":True,"quiet_start":"23:00:00","quiet_end":"07:00:00"}
        self.assertTrue(quiet_now(c,datetime(2027,1,1,23,30)))
        self.assertTrue(quiet_now(c,datetime(2027,1,1,6,59)))
        self.assertFalse(quiet_now(c,datetime(2027,1,1,7,0)))
