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
