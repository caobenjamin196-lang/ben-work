import unittest
import nutrition as N

class NutritionTest(unittest.TestCase):
    def test_totals_match_usda(self):
        t = N.totals({"egg": 100})
        self.assertEqual(t["kcal"], 143.0); self.assertEqual(t["protein"], 12.6)
        t = N.totals({"rice_cooked": 150, "egg_boiled": 50})
        self.assertAlmostEqual(t["kcal"], 130 * 1.5 + N.FOODS["egg_boiled"]["kcal"] / 2, delta=0.2)

    def test_same_meal_same_numbers_in_both_languages(self):
        items = {"items": [{"key": "rice_cooked", "grams": 150}, {"key": "egg_boiled", "grams": 50}]}
        zh, m1, n1 = N.from_ai(items, "zh"); es, m2, n2 = N.from_ai(items, "es")
        for k in ("calories", "protein", "carbs", "fat"):
            self.assertEqual(zh[k], es[k])
        self.assertEqual((m1, n1), (2, 2)); self.assertIn("米饭 150g", zh["food"]); self.assertIn("arroz cocido 150g", es["food"])

    def test_unknown_items_use_ai_numbers(self):
        rec, matched, n = N.from_ai({"items": [{"key": "", "name": "宫廷糕点", "grams": 50, "kcal": 200, "protein": 3, "carbs": 30, "fat": 8},
                                               {"key": "milk_whole", "grams": 200}]})
        self.assertEqual((matched, n), (1, 2)); self.assertAlmostEqual(rec["calories"], 200 + 2 * N.FOODS["milk_whole"]["kcal"], delta=0.2)

    def test_rejects_bad_input(self):
        for bad in [{}, {"items": []}, {"items": [{"key": "egg"}]}, {"items": [{"key": "egg", "grams": -5}]},
                    {"items": [{"key": "x", "grams": 10, "kcal": float("nan"), "protein": 0, "carbs": 0, "fat": 0}]},
                    {"items": [{"key": "egg", "grams": 10}] * 21}]:
            self.assertRaises(ValueError, N.from_ai, bad)

    def test_catalog_has_every_food(self):
        self.assertEqual(N.catalog().count("="), len(N.FOODS))

    def test_dishes_reference_known_foods(self):
        for d in N.ALL:
            self.assertTrue(d["n"]["kcal"] > 0, d["key"])

    def test_recommend_respects_meal_and_theme(self):
        eaten = dict(protein=20, carbs=60, fat=10)
        for theme in ("light", "power", "balance", "nourish", "dog"):
            for meal in ("breakfast", "lunch", "dinner", "snacks"):
                recs = N.recommend(theme, meal, 800, 60, eaten)
                self.assertTrue(recs, (theme, meal))
                self.assertTrue(all(meal in d["meals"] for d in recs))
        self.assertEqual(N.recommend("light", "exercise", 800, 0, eaten), [])
        light = N.recommend("light", "dinner", 300, 0, eaten)
        self.assertTrue(all(d["n"]["kcal"] <= 350 for d in light))
        nothing_fits = N.recommend("light", "dinner", 0, 0, eaten)
        lightest = min(x["n"]["kcal"] for x in N.ALL if "dinner" in x["meals"])
        self.assertEqual(nothing_fits[0]["n"]["kcal"], lightest)
        power = N.recommend("power", "dinner", 900, 80, eaten)
        self.assertGreaterEqual(power[0]["n"]["protein"], 30)
        nourish = N.recommend("nourish", "dinner", 700, 40, eaten)
        self.assertTrue(any("soft" in d["tags"] for d in nourish))

    def test_local_cuisine_preference(self):
        uy = N.recommend("balance", "lunch", 700, 30, {}, zone="America/Montevideo", k=5)
        self.assertTrue(any(d["cuisine"] == "uy" for d in uy))

if __name__ == "__main__":
    unittest.main()
