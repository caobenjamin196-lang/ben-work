"""Rules that protect people: budget floor, restrictions, one set of numbers, the right day."""
import datetime as dt
import unittest

import budgets
import ideas_page
import nutrition as N
import weekly as W
import zones

SMALL = dict(gender="女", weight=45, height=150, age=68, activity="几乎不运动", goal="减脂")


def metrics(p):
    b, t, target, m = budgets.calculate_metrics(*(p[k] for k in ("gender", "weight", "height", "age", "activity", "goal")))
    return dict(p, bmr=b, tdee=t, target=target, macros=m)


class Floor(unittest.TestCase):
    def test_never_below_floor_nor_above_use(self):
        for gender in ("女", "男"):
            for weight in range(40, 160, 10):
                for height in (150, 165, 185):
                    for age in (18, 45, 80):
                        if not budgets.may_lose(weight, height):
                            continue
                        p = metrics(dict(SMALL, gender=gender, weight=weight, height=height, age=age))
                        self.assertGreaterEqual(p["target"], min(budgets.FLOOR[gender], p["tdee"]))
                        self.assertLessEqual(p["target"], p["tdee"])
                        m = p["macros"]
                        self.assertGreaterEqual(m["carbs"] * 4, p["target"] * .24)
                        self.assertIn(p["target"] - m["protein"]*4 - m["carbs"]*4 - m["fat"]*9, range(4))

    def test_reported_case(self):
        p = metrics(SMALL)
        self.assertEqual(p["target"], p["tdee"])       # 1063: already below 1200, so nothing is taken off
        self.assertEqual(budgets.held(p), "floor")

    def test_underweight_gets_no_deficit(self):
        p = metrics(dict(SMALL, weight=45, height=165, age=25))
        self.assertFalse(budgets.may_lose(45, 165))
        self.assertEqual(p["target"], p["tdee"])
        self.assertEqual(budgets.held(p), "under")

    def test_old_profiles_are_lifted(self):
        old = dict(SMALL, bmr=886, tdee=1063, target=663, macros=dict(protein=81, carbs=3, fat=36))
        new = budgets.safe(old)
        self.assertEqual(new["target"], 1063)
        m = new["macros"]
        self.assertLessEqual(m["protein"]*4 + m["carbs"]*4 + m["fat"]*9, 1063)
        self.assertEqual(old["target"], 663)
        fine = metrics(dict(SMALL, gender="男", weight=90, height=180, age=30))
        self.assertIs(budgets.safe(fine), fine)
        self.assertIsNone(budgets.held(fine))
        self.assertEqual(budgets.safe({"goal": "减脂"}), {"goal": "减脂"})

    def test_other_goals_untouched(self):
        for goal, delta in (("增肌", 300), ("营养监测/维持健康", 0)):
            p = metrics(dict(SMALL, goal=goal))
            self.assertEqual(p["target"], p["tdee"] + delta)
            self.assertIsNone(budgets.held(p))


class Restrictions(unittest.TestCase):
    def test_every_theme_and_meal(self):
        for group, hit in N.EXCLUDE_GROUPS.items():
            for theme in ("light", "power", "balance", "nourish", "dog"):
                for meal in N.MEAL_KCAL:
                    dishes = N.recommend(theme, meal, 500, 40, {}, "America/Montevideo", k=99, exclude=[group])
                    self.assertTrue(dishes, (group, theme, meal))
                    self.assertFalse([d["key"] for d in dishes if any(hit(k) for k in d["ingredients"])])

    def test_hidden_ingredients(self):
        self.assertTrue(N.EXCLUDE_GROUPS["egg"]("noodles_cooked"))
        self.assertTrue(N.EXCLUDE_GROUPS["egg"]("mayonnaise"))
        self.assertFalse(N.EXCLUDE_GROUPS["egg"]("eggplant"))
        self.assertTrue(N.EXCLUDE_GROUPS["dairy"]("croissant"))
        self.assertFalse(N.allowed(dict(ingredients={"lamb": 100}), ["vegetarian"]))
        self.assertFalse(any(N.allowed(d, ["vegetarian"]) and set(d["ingredients"]) & {"lamb", "beef_tripe", "pork_liver"} for d in N.ALL))

    def test_saved_plan_that_breaks_a_rule_is_stale(self):
        p = dict(metrics(dict(SMALL, weight=65, height=170, age=25)), timezone="America/Montevideo")
        start = dt.date(2026, 12, 21)
        prefs = dict(cuisine="auto", exclude=["egg"])
        days = W.build(p, "light", start, prefs)
        keys = sorted({m["key"] for d in days for m in d["meals"].values()})
        saved = dict(days=days, prefs=prefs, theme="light", target=float(p["target"]), dish_keys=keys)
        self.assertFalse(W.is_stale(saved, prefs, "light", p["target"], "2026-12-21"))
        egg = next(d["key"] for d in N.ALL if "egg" in d["ingredients"])
        days[3]["meals"]["lunch"] = W.portion(egg, 1.0)
        self.assertTrue(W.is_stale(saved, prefs, "light", p["target"], "2026-12-21"))
        self.assertFalse(W.is_stale(saved, prefs, "light", p["target"], "2026-12-25"))     # past days stay as they were
        self.assertFalse(W.is_stale(saved, prefs, "light", p["target"], "2026-12-21", {(days[3]["date"], "lunch")}))


class OneSuggestion(unittest.TestCase):
    def test_plan_leads(self):
        recs = N.recommend("light", "dinner", 700, 30, {}, k=4)
        item = W.portion(recs[2]["key"], 1.2)
        out, over = ideas_page.put_plan_first(recs, item, 700)
        self.assertEqual((out[0]["key"], out[0]["factor"], out[0]["n"]["kcal"]), (item["key"], 1.2, item["n"]["kcal"]))
        self.assertEqual(len({d["key"] for d in out}), len(out))
        self.assertIsNone(over)

    def test_too_much_for_today_goes_last(self):
        recs = N.recommend("light", "dinner", 250, 30, {}, k=4)
        big = max((d for d in N.ALL if "dinner" in d["meals"]), key=lambda d: d["n"]["kcal"])
        out, over = ideas_page.put_plan_first(recs, W.portion(big["key"], 1.4), 250)
        self.assertEqual(over["key"], big["key"])
        self.assertNotEqual(out[0]["key"], big["key"])
        self.assertEqual(out[-1]["key"], big["key"])

    def test_skipped_or_missing(self):
        recs = N.recommend("light", "dinner", 700, 30, {}, k=4)
        self.assertEqual(ideas_page.put_plan_first(recs, None), (recs, None))
        self.assertEqual(ideas_page.put_plan_first(recs, dict(W.portion(recs[0]["key"], 1), skip=True)), (recs, None))

    def test_plan_reaches_protein(self):
        p = dict(metrics(dict(gender="女", weight=65, height=170, age=25, activity="几乎不运动", goal="减脂")), timezone="America/Montevideo")
        for seed in range(5):
            for d in W.build(p, "light", dt.date(2026, 12, 21), seed=seed):
                self.assertGreater(d["totals"]["protein"], p["macros"]["protein"] * .8)
                self.assertLess(abs(d["totals"]["kcal"] - p["target"]) / p["target"], .15)


class Zones(unittest.TestCase):
    def test_same_clock_is_no_reason_to_ask(self):
        now = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc)
        self.assertFalse(zones.differs("America/Montevideo", "America/Sao_Paulo", now))
        self.assertTrue(zones.differs("America/Montevideo", "Asia/Shanghai", now))

    def test_options(self):
        self.assertEqual(zones.options("America/Montevideo")[0], "America/Montevideo")
        self.assertEqual(len(zones.options("Asia/Shanghai")), len(zones.NAMES))
        self.assertEqual(zones.options(None, "Africa/Lagos")[0], "Africa/Lagos")
        self.assertEqual(zones.label("Africa/Lagos", lambda a, b: a), "Lagos")


if __name__ == "__main__":
    unittest.main()
