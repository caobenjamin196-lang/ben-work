import unittest
from unittest.mock import patch
from hydration import water_ml
from login import write_cookie


class RefreshUnits(unittest.TestCase):
    def test_units(self):
        self.assertIsNone(water_ml({}))
        self.assertEqual(water_ml({"water":8}),2000)
        self.assertEqual(water_ml({"water":8,"water_ml":0}),0)
        self.assertEqual(water_ml({"water_ml":1375}),1375)

    @patch("login.st.html")
    def test_duration(self, html):
        for age in (None, 0, 2592000):
            write_cookie("example", age)
            script = html.call_args.args[0]
            if age is None:
                self.assertNotIn("Max-Age",script)
            else:
                self.assertIn("Max-Age="+str(age)+";",script)
