"""Companion moods, save feedback and ring growth."""
import pathlib
import re
import unittest

import companions as C
import home_page as H
import nutrition as N
import themes
import ui
import world

ROOT = pathlib.Path(__file__).parent / "static"
ZH = lambda zh, es: zh


class Feedback(unittest.TestCase):
    def test_every_action_has_art(self):
        for theme in ("light", "power", "balance", "nourish", "kids"):
            for action in (*C.ACTIONS, *C.MOODS):
                self.assertTrue((ROOT / C.pose(theme, False, action)).exists(), (theme, action))
            self.assertTrue((ROOT / C.path(theme)).exists())
        for action in C.ACTIONS:
            self.assertTrue((ROOT / C.pose("light", True, action)).exists(), action)
        self.assertEqual(C.pose("light", False, "../x"), "art/light_wave.svg")

    def test_members_never_get_doudou(self):
        self.assertNotIn("dog", C.pose("dog", False, "eat"))
        self.assertNotIn("dog", C.path("dog"))

    def test_worlds(self):
        """Every scene, object and sticker the pages ask for exists, and each block of HTML closes what it opens."""
        d = dict(p=60, c=100, f=30, consumed=900, target=1500, credited=50, remaining=650)
        blocks = [world.garden(ZH, d, dict(protein=100, carbs=150, fat=50), "", "x", s) + "</div>" for s in range(4)]
        blocks += [world.gym(ZH, dict(d, p=p), 120, "", "<b>") + "</div>" for p in (0, 60, 200)]
        blocks += [world.table(ZH, d, have, dict.fromkeys(N.PLATE, "x"), "", "x") for have in ([], list(N.PLATE))]
        blocks += [world.yard(ZH, d, "", "x", n) for n in range(5)] + [world.porch("", "t", "l"), world.window("a", "b", True, "fish"), world.moment("light", "art/light_cheer.svg", "a", "b", 1)]
        css = "".join(ui.css(k) for k in themes.WORLDS)
        for html in blocks:
            self.assertEqual(html.count("<div"), html.count("</div>"), html[:120])
        for name in set(re.findall(r"app/static/(art/\w+\.svg)", "".join(blocks) + css)):
            self.assertTrue((ROOT / name).exists(), name)
        self.assertNotIn("<b>", blocks[4].split('class="note"')[-1].replace("&lt;b&gt;", ""))
        self.assertEqual(blocks[4].count("disk off"), 6)

    def test_every_sticker_has_a_picture(self):
        import kids
        for rows in kids.CHECKS.values():
            for key, zh, es in rows:
                self.assertIn(key, ui.STICKERS)
                self.assertTrue((ROOT / f"art/sticker_{ui.STICKERS[key]}.svg").exists())
                self.assertTrue((ROOT / f"art/ghost_{ui.STICKERS[key]}.svg").exists())

    def test_food_pictures_are_the_right_food(self):
        for key in N.FOODS:
            if H.food_art(key):
                self.assertTrue((ROOT / f"art/food_{H.food_art(key)}.svg").exists(), key)
        self.assertEqual([H.food_art(k) for k in ("eggplant", "sweet_potato", "banana", "rice_cooked")], [None, None, None, "rice"])

    def test_goal_moment_comes_once(self):
        """The big moment comes when the goal goes from open to met, not on a fresh visit and not twice."""
        import datetime as dt
        from unittest.mock import patch
        today = dt.date(2026, 12, 21)
        row = lambda kcal: dict(date=today.isoformat(), kind="lunch", food="x", calories=kcal, protein=10, carbs=0, fat=0)
        ctx = dict(th_key="light", day=today.isoformat(), today=today, profile={}, macros=dict(protein=90))
        def visit(*days):
            with patch.object(H.st, "session_state", {}):
                return [H.just_reached(ctx, H.day_data({str(i): row(k) for i, k in enumerate(rows)}, ctx["day"], {}, 1500), {}) for rows in days]
        self.assertEqual(visit([800], [800, 650], [800, 650], [800], [800, 650]), [False, True, False, False, False])
        self.assertEqual(visit([800, 650], [800, 650, 20]), [False, False])      # already met when the app opened
        self.assertEqual(visit([800], [800, 900]), [False, False])               # over the budget is not a goal

    def test_covers_always_leave(self):
        """Every cover goes when the page is done, on an error, when the run stops early, and after a time limit; and never plays twice."""
        import stage
        for html, name in ((stage.curtain("t1"), "curtain"), (stage.veil("t1", "power", "art/power_train.svg"), "veil")):
            self.assertIn(f":has(.done-t1) .{name}", html)
            self.assertIn(f'[data-testid="stException"]) .{name}', html)
            self.assertIn(f'"notRunning"]:not(:has(.hold-t1,.done-t1)) .{name}', html)
            self.assertRegex(html, r"\.%s\{[^}]*s 1[25]s forwards" % name)
            self.assertIn("pointer-events:none", html)
            self.assertNotIn("VAR", html)
            self.assertEqual(html.count("{"), html.count("}"))

    def test_cover_only_for_a_new_page(self):
        import stage
        from unittest.mock import MagicMock, patch
        class State(dict):
            pass
        ss = State(account={}, nav="today")
        with patch.object(stage, "st", MagicMock(session_state=ss)):
            stage.begin(); first = ss["_stage"]; self.assertIn('class="curtain"', first[1]); stage.done()
            stage.begin(); self.assertIs(ss["_stage"], first)              # a tap on the same page
            ss["nav"] = "diary"; stage.begin(); second = ss["_stage"]; self.assertIn('class="veil"', second[1])
            stage.begin(); self.assertIs(ss["_stage"], second); stage.done()   # the page ran again while building
            ss["nav"] = "me"; stage.begin(); stage.done(); third = ss["_stage"]
            ss["me_sub"] = "kids"; stage.begin(); self.assertIsNot(ss["_stage"], third)

    def test_saved_text(self):
        self.assertEqual(ui.saved_text(dict(kind="dinner", calories=539), ZH), "已记入晚餐 · +539 kcal")
        self.assertEqual(ui.saved_text(dict(kind="exercise", burned=260), ZH), "已记下运动 · 260 kcal")

    def test_tint_is_solid_hex(self):
        self.assertEqual(ui.mix("#000000", "#FFFFFF", .5), "#808080")

    def test_page_modules_are_reloaded_after_deploy(self):
        """A page module missing from the reload list stays stale on Streamlit Cloud after a push."""
        src = (ROOT.parent / "app.py").read_text(encoding="utf-8")
        self.assertLess(src.index("\n    _reload_data_modules()"), src.index("from login import"), "the sign-in page must be fresh too")
        listed = src.split("OUR_MODULES = (", 1)[1].split(")", 1)[0]
        for name in ("hydration", "evidence", "meal_reuse", "companions", "stage", "ui", "world", "home_page", "record_page", "trends_page", "me_page", "plan_page"):
            self.assertIn(f'"{name}"', listed)
        # everything the pages import, however deep and however late
        import ast
        seen, todo = set(), ["app"]
        while todo:
            tree = ast.parse((ROOT.parent / (todo.pop() + ".py")).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                for name in names:
                    if name not in seen and (ROOT.parent / (name + ".py")).exists():
                        seen.add(name)
                        todo.append(name)
        start_only = {"boot", "imports", "probe", "preview", "qa_local", "app"}      # used once, before the reload or without a login
        self.assertEqual({n for n in seen - start_only if f'"{n}"' not in listed}, set())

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
