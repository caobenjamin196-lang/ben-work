import unittest
from unittest.mock import patch
from hydration import water_ml
import browser


class RefreshUnits(unittest.TestCase):
    def test_units(self):
        self.assertIsNone(water_ml({}))
        self.assertEqual(water_ml({"water":8}),2000)
        self.assertEqual(water_ml({"water":8,"water_ml":0}),0)
        self.assertEqual(water_ml({"water_ml":1375}),1375)

    @patch("browser.st.html")
    def test_login_memory(self, html):
        """Ticked: kept on the device with an end date. Not ticked: this tab only. Nothing in the address or a cookie."""
        browser.keep_login("tok", "a@b.co", 30)
        kept = html.call_args.args[0]
        self.assertIn("localStorage.setItem('nt_session'", kept)
        self.assertIn("30 * 864e5", kept)
        browser.keep_login("tok", "a@b.co")
        tab = html.call_args.args[0]
        self.assertIn("sessionStorage.setItem('nt_session'", tab)
        self.assertNotIn("localStorage.setItem", tab)
        browser.drop_login()
        self.assertIn("localStorage.removeItem('nt_session')", html.call_args.args[0])
        browser.keep_login("tok", "</script><b>@x.co", 30)
        self.assertNotIn("</script><b", html.call_args.args[0])
