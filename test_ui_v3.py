"""Companion moods, save feedback and ring growth."""
import pathlib
import unittest

import companions as C
import home_page as H
import ui

ROOT = pathlib.Path(__file__).parent / "static"
ZH = lambda zh, es: zh


class Feedback(unittest.TestCase):
    def test_every_mood_has_art(self):
        for theme in ("light", "power", "balance", "nourish", "kids"):
            for mood in C.MOODS:
                self.assertTrue((ROOT / C.mood_path(theme, False, mood)).exists(), (theme, mood))
        for mood in C.MOODS:
            self.assertTrue((ROOT / C.mood_path("light", True, mood)).exists(), mood)
        self.assertEqual(C.mood_path("light", False, "../x"), "companions/light.svg")

    def test_members_never_get_doudou(self):
        self.assertNotIn("doudou", C.mood_path("dog", False, "eat"))

    def test_saved_text(self):
        self.assertEqual(ui.saved_text(dict(kind="dinner", calories=539), ZH), "已记入晚餐 · +539 kcal")
        self.assertEqual(ui.saved_text(dict(kind="exercise", burned=260), ZH), "已记下运动 · 260 kcal")

    def test_tint_is_solid_hex(self):
        self.assertEqual(ui.mix("#000000", "#FFFFFF", .5), "#808080")

    def test_page_modules_are_reloaded_after_deploy(self):
        """A page module missing from the reload list stays stale on Streamlit Cloud after a push."""
        src = (ROOT.parent / "app.py").read_text(encoding="utf-8")
        self.assertLess(src.index("\n_reload_data_modules()"), src.index("from login import"), "the sign-in page must be fresh too")
        listed = src.split("for name in (", 1)[1].split(")", 1)[0]
        for name in ("hydration", "evidence", "meal_reuse", "companions", "ui", "home_page", "record_page", "trends_page", "me_page", "plan_page"):
            self.assertIn(f'"{name}"', listed)

    def test_plan_puts_the_coming_meal_first(self):
        from plan_page import meal_order
        eaten = {"breakfast": [1]}
        self.assertEqual(meal_order(18, eaten), ["dinner", "snacks", "lunch"])
        self.assertEqual(meal_order(8, {}), ["breakfast", "lunch", "dinner", "snacks"])
        self.assertEqual(meal_order(22, {"dinner": [1], "snacks": [1]}), ["breakfast", "lunch"])

    def test_every_icon_used_has_a_file(self):
        names = {*ui.ICON_NAMES, *ui.BUTTON_ICONS.values(), *ui.POPOVER_ICONS.values(), *ui.REC_MODES.values(),
                 "home_fill", "calendar_fill", "trend_fill", "user_fill"}
        for n in names:
            self.assertTrue((ROOT / "ui" / f"{n}.svg").exists(), n)

    def test_old_exercise_records_show_without_emoji(self):
        self.assertEqual(ui.plain("🏃 慢跑 · 30 min"), "慢跑 · 30 min")
        self.assertEqual(ui.plain("🏋️ 力量训练"), "力量训练")
        self.assertEqual(ui.plain("牛肉面"), "牛肉面")

    def test_scripts_survive_the_html_filter(self):
        """DOMPurify removes a script whose text contains '<' followed by a letter or digit, such as 'y<85'."""
        import re
        for name in ("ui.py", "login.py"):
            src = (ROOT.parent / name).read_text(encoding="utf-8")
            for body in re.findall(r"<script>(.*?)</script>", src, re.S):
                self.assertIsNone(re.search(r"<[/\w!]", body), name)

    def test_modules_exist_for_open_sections(self):
        for theme, names in H.OPEN.items():
            for n in names:
                self.assertIn(n, H.MODULES)
                self.assertIn(n, H.THEMES[theme]["home"])


if __name__ == "__main__":
    unittest.main()
