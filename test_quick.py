"""顺手记 and 日记: guesses come from the person's own records, gaps are only asked about when they are real."""
import datetime as dt
import unittest

import quick as Q
import trends_page
import ui

DAY = "2026-12-23"      # a Wednesday


def ago(n):
    return (dt.date.fromisoformat(DAY) - dt.timedelta(days=n)).isoformat()


def row(n, kind, food, kcal=300, **kw):
    return dict(date=ago(n), kind=kind, food=food, calories=kcal, protein=10, carbs=10, fat=5, created=f"{ago(n)}T0{len(food) % 9}", **kw)


class State(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v


class Usual(unittest.TestCase):
    def test_habit_first_with_latest_portion(self):
        rows = [row(n, "breakfast", "燕麦牛奶", 300 + n) for n in (2, 4, 6, 9)] + [row(1, "breakfast", "煎饼", 500)]
        out = Q.usual(rows, "breakfast", DAY)
        self.assertEqual([c["why"] for c in out], ["often", "yesterday"])
        self.assertEqual((out[0]["times"], out[0]["items"][0]["calories"]), (4, 302))

    def test_same_food_other_amount_or_size(self):
        rows = [row(1, "lunch", "米饭 200g"), row(2, "lunch", "米饭 150克"), row(3, "lunch", "米饭 ×1.2")]
        self.assertEqual(Q.usual(rows, "lunch", DAY)[0]["times"], 3)

    def test_whole_meals_and_single_foods(self):
        rows = []
        for n, side in ((1, "青菜"), (2, "豆腐"), (3, "番茄"), (4, "黄瓜")):
            rows += [row(n, "dinner", "米饭"), row(n, "dinner", side)]
        out = Q.usual(rows, "dinner", DAY)
        self.assertEqual(out[0]["key"], ("米饭",))
        self.assertIn("yesterday", [c["why"] for c in out])
        self.assertEqual(len(next(c for c in out if c["why"] == "yesterday")["items"]), 2)

    def test_part_of_a_shown_meal_is_not_repeated(self):
        rows = [r for n in (1, 2, 3) for r in (row(n, "lunch", "米饭"), row(n, "lunch", "牛肉"))]
        self.assertEqual(len(Q.usual(rows, "lunch", DAY)), 1)

    def test_only_this_meal_the_past_and_live_rows(self):
        rows = [row(1, "lunch", "面"), row(0, "dinner", "汤"), row(1, "dinner", "鱼", removed=True), row(40, "dinner", "鸡"), row(1, "exercise", "跑步")]
        self.assertEqual(Q.usual(rows, "dinner", DAY), [])

    def test_one_time_meals_fade(self):
        self.assertEqual(Q.usual([row(12, "lunch", "披萨")], "lunch", DAY), [])
        self.assertEqual(Q.usual([row(3, "lunch", "披萨")], "lunch", DAY)[0]["why"], "recent")

    def test_menus_fill_free_places(self):
        menus = {"m1": dict(name="上班早餐", items=[row(5, "breakfast", "三明治")]), "bad": "x"}
        out = Q.usual([row(1, "breakfast", "蛋")], "breakfast", DAY, menus)
        self.assertEqual([c["why"] for c in out], ["yesterday", "menu"])

    def test_steady_order(self):
        rows = [row(n, "lunch", f) for n in (1, 3, 5) for f in "abcd"]
        self.assertEqual([c["key"] for c in Q.usual(rows, "lunch", DAY)], [c["key"] for c in Q.usual(rows[::-1], "lunch", DAY)])


class Gaps(unittest.TestCase):
    full = [row(n, m, "x") for n in range(1, 6) for m in Q.MAIN]

    def test_only_after_the_meal(self):
        self.assertEqual(Q.missed(self.full, DAY, 9), [])
        self.assertEqual(Q.missed(self.full, DAY, 12), ["breakfast"])
        self.assertEqual(Q.missed(self.full, DAY, 22), ["breakfast", "lunch", "dinner"])

    def test_logged_or_not_eaten(self):
        self.assertEqual(Q.missed(self.full + [row(0, "breakfast", "x")], DAY, 16, ["lunch"]), [])

    def test_never_asks_about_a_meal_this_person_does_not_have(self):
        rows = [row(n, m, "x") for n in range(1, 6) for m in ("lunch", "dinner")]
        self.assertEqual(Q.missed(rows, DAY, 16), ["lunch"])
        self.assertEqual(Q.missed([], DAY, 22), [])

    def test_complete_days(self):
        rows = [row(1, "lunch", "x"), row(1, "dinner", "x"), row(2, "lunch", "x"), row(3, "dinner", "x")]
        checks = {ago(2): {"skipped": ["dinner"]}, ago(4): {"skipped": ["lunch", "dinner"]}}
        self.assertEqual(Q.complete(rows, checks, [ago(n) for n in (1, 2, 3, 4)], ("lunch", "dinner")), [ago(1), ago(2)])

    def test_share(self):
        rows = [row(1, "lunch", "x", origin="quick"), row(1, "dinner", "x"), row(2, "lunch", "x"), row(1, "exercise", "跑")]
        self.assertEqual(Q.share(rows, {ago(1), ago(2)}), (1, 3, 1))

    def test_not_eaten_is_not_a_habit_check(self):
        self.assertNotIn("checks", trends_page.daily([], {}, {DAY: {"skipped": ["lunch"]}}, 80)[DAY])


class Pages(unittest.TestCase):
    def test_pages_behind_today(self):
        self.assertEqual(ui.where(State()), "today")
        self.assertEqual(ui.where(State(nav="today", behind="idea")), "idea")
        self.assertEqual(ui.where(State(nav="diary", behind="idea")), "diary")
        self.assertEqual(ui.where(State(nav="today", nav_next="rec", behind="plan")), "rec")
        self.assertEqual(ui.where(State(nav="plan")), "today")       # a tab from before this version
        self.assertEqual(ui.where(State(nav=None, nav_last="diary")), "diary")

    def test_icons_exist(self):
        import pathlib
        for name in set(ui.BUTTON_ICONS.values()):
            self.assertTrue(pathlib.Path(f"static/ui/{name}.svg").exists(), name)


if __name__ == "__main__":
    unittest.main()
