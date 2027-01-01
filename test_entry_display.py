import inspect
import re
import unittest
from pathlib import Path

import home_page
import record_page
import ui


class EntryDisplay(unittest.TestCase):
    def test_actual_mode_order_and_masks(self):
        order = re.findall(r'modes\["(\w+)"\] = tr', inspect.getsource(record_page))
        self.assertEqual(order, ["photo", "text", "again", "label", "home_dish", "manual"])
        css = ui.button_icons()
        for disabled in ((), ("photo",), ("text",), ("photo", "text")):
            modes = [m for m in order if m not in disabled]
            for index, mode in enumerate(modes, 1):
                selector = f'.st-key-rm_{"_".join(modes)} [role="radiogroup"] button:nth-of-type({index})::before'
                self.assertIn(selector + "{background-color:currentColor;" + ui._mask(ui.REC_MODES[mode]) + "}", css)
                self.assertTrue((Path(__file__).parent / "static/ui" / (ui.REC_MODES[mode] + ".svg")).is_file())
        self.assertNotRegex(inspect.getsource(ui), r'st-key-recmode .*?button::before [^}]*background')

    def test_multiple_rows(self):
        html = home_page.meal_detail([dict(food="A&B"), dict(food="<img>")], lambda zh, es: zh)
        self.assertIn("共 2 条记录", html)
        self.assertIn("A&amp;B<br>&lt;img&gt;", html)
        self.assertNotIn("<img>", html)

    def test_combined_row(self):
        meal = "Arroz con pollo, huevos y ensalada"
        html = home_page.meal_detail([dict(food=meal)], lambda zh, es: es)
        self.assertIn("Ver detalle", html)
        self.assertIn(meal, html.split("</summary>")[1])
        self.assertNotIn("registros", html)

    def test_single_short_row(self):
        html = home_page.meal_detail([dict(food="鸡蛋")], lambda zh, es: zh)
        self.assertIn("鸡蛋", html)
        self.assertNotIn("<details", html)
