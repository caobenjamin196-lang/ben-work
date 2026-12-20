import datetime as dt
import unittest
import weekly as W
import nutrition as N

P = dict(gender="女", age=30, height=165, weight=62, goal="减脂", target=1500, tdee=1900,
         macros=dict(protein=110, carbs=150, fat=45), timezone="America/Montevideo")
MON = dt.date(2026, 12, 21)

class WeeklyTest(unittest.TestCase):
    def test_week_shape_and_targets(self):
        for theme, prof in [("light", P), ("power", dict(P, goal="增肌", target=2400, macros=dict(protein=150, carbs=280, fat=70))),
                            ("balance", dict(P, goal="营养监测/维持健康", target=1900)), ("nourish", dict(P, age=68, target=1700)),
                            ("dog", P)]:
            days = W.build(prof, theme, MON, seed=1)
            self.assertEqual(len(days), 7)
            self.assertEqual(days[0]["date"], "2026-12-21")
            for d in days:
                self.assertEqual(set(d["meals"]), set(W.MEALS))
                self.assertLess(abs(d["totals"]["kcal"] - prof["target"]) / prof["target"], 0.25, (theme, d["date"], d["totals"]["kcal"]))

    def test_variety(self):
        days = W.build(P, "light", MON, seed=3)
        for i in range(1, 7):
            today = {m["key"] for m in days[i]["meals"].values()}
            yesterday = {m["key"] for m in days[i - 1]["meals"].values()}
            self.assertFalse(today & yesterday, days[i]["date"])

    def test_power_protein(self):
        prof = dict(P, goal="增肌", target=2400, macros=dict(protein=150, carbs=280, fat=70))
        avg = W.week_stats(W.build(prof, "power", MON, seed=2))["protein"]
        self.assertGreater(avg, 110)

    def test_nourish_sodium_and_soft(self):
        days = W.build(dict(P, age=70, target=1700), "nourish", MON, seed=4)
        self.assertLess(W.week_stats(days)["sodium"], W.SODIUM_LIMIT)

    def test_exclusions(self):
        for excl in (["beef"], ["seafood", "pork"], ["vegetarian"], ["dairy", "egg"]):
            days = W.build(P, "balance", MON, dict(exclude=excl), seed=5)
            for d in days:
                for m in d["meals"].values():
                    self.assertTrue(W._allowed(W.DISH[m["key"]], excl), (excl, m["key"]))

    def test_deterministic_and_seeded(self):
        self.assertEqual(W.build(P, "light", MON, seed=7), W.build(P, "light", MON, seed=7))
        self.assertNotEqual(W.build(P, "light", MON, seed=7), W.build(P, "light", MON, seed=8))

    def test_swap(self):
        days = W.build(P, "light", MON, seed=1)
        before = days[2]["meals"]["lunch"]["key"]
        W.swap(days, 2, "lunch", P, "light")
        self.assertNotEqual(days[2]["meals"]["lunch"]["key"], before)
        self.assertAlmostEqual(days[2]["totals"]["kcal"], sum(m["n"]["kcal"] for m in days[2]["meals"].values()), delta=0.5)

    def test_explanations_use_real_numbers(self):
        days = W.build(P, "light", MON, seed=1)
        pt = W.portrait(P, "light", {"2026-12-15": dict(calories=1700, protein=60, carbs=200, fat=60)})
        text = " ".join(W.explain_week(days, pt))
        self.assertIn(f"{W.week_stats(days)['kcal']:.0f} kcal", text)
        self.assertIn("蛋白质平均只达到目标", text)
        es = " ".join(W.explain_week(days, pt, "es"))
        self.assertIn("kcal", es); self.assertNotIn("蛋白质", es)
        for d in days:
            for m in d["meals"].values():
                W.reasons_for_meal(m); W.reasons_for_meal(m, "es")

    def test_no_age_wording(self):
        days = W.build(dict(P, age=72), "nourish", MON, seed=1)
        text = " ".join(W.explain_week(days, W.portrait(dict(P, age=72), "nourish", {})))
        for w in ("岁", "老年", "银龄", "años", "mayor"):
            self.assertNotIn(w, text)

if __name__ == "__main__":
    unittest.main()
