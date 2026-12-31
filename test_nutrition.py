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

    def test_long_brand_variant_retained_and_bounded(self):
        name="Conaprole Colet Clásico 1 L semidescremada"
        rec,_,_=N.from_ai({"items":[dict(name=name,grams=100,kcal=83)]},"es")
        self.assertEqual(rec["food"],name+" 100g")
        long,_,_=N.from_ai({"items":[dict(name="x"*500,grams=1,kcal=1)]*6})
        self.assertLessEqual(len(long["food"]),400)
        self.assertNotIn("x"*101,long["food"])

    def test_rejects_bad_input(self):
        for bad in [{}, {"items": []}, {"items": [{"key": "egg"}]}, {"items": [{"key": "egg", "grams": -5}]},
                    {"items": [{"key": "x", "grams": 10, "kcal": float("nan"), "protein": 0, "carbs": 0, "fat": 0}]},
                    {"items": [{"key": "egg", "grams": 10}] * 41}]:
            self.assertRaises(ValueError, N.from_ai, bad)

    def test_one_bad_ingredient_does_not_spoil_the_meal(self):
        left = []
        rec, matched, n = N.from_ai({"items": [
            {"key": "beef_liver", "name": "牛肝", "grams": "约150克"}, {"key": "mashed_potato", "grams": "180-220 g"},
            {"key": "", "name": "秘制酱", "grams": 20, "protein": 1, "carbs": 5, "fat": 2},      # no kcal: from the macros
            {"key": "", "name": "一瓶饮料", "kcal": 90},                                          # no weight, but energy
            {"key": "onion", "grams": "少许"}, {"key": "", "name": "香菜", "grams": 3}, "?"]}, "zh", skipped=left)
        self.assertEqual((matched, n), (2, 4))
        self.assertEqual(left, ["洋葱", "香菜", "?"])
        self.assertAlmostEqual(rec["calories"], 1.5 * 175 + 2 * 113 + (4 + 20 + 18) + 90, delta=0.2)

    def test_liver_and_mash_match_usda(self):
        liver, mash = N.FOODS["beef_liver"], N.FOODS["mashed_potato"]
        self.assertEqual((liver["ndb"], liver["kcal"], liver["protein"], liver["iron"]), ("13327", 175.0, 26.52, 6.17))
        self.assertEqual((mash["ndb"], mash["kcal"], mash["fat"]), ("11934", 113.0, 4.22))

    def test_no_name_points_to_two_foods(self):
        seen = {}
        for k, f in N.FOODS.items():
            for name in {f["zh"], f["es"], *f["alias_zh"], *f["alias_es"]}:
                self.assertNotIn(name.lower(), seen, (name, k, seen.get(name.lower())))
                seen[name.lower()] = k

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



class FoodChecks(unittest.TestCase):
    def test_cake(self):
        for name in ("芝士蛋糕", "起司蛋糕", "Cheesecake", "tarta de queso", "乳酪蛋糕"):
            item = dict(key="cheese_cheddar", name=name, grams=110)
            data, warnings = N.review_foods({"items": [item]}, name)
            self.assertTrue(warnings)
            record, matched, _ = N.from_ai(data)
            self.assertEqual((matched, record["calories"], record["protein"]), (0, 353.1, round(6.05, 1)))
            self.assertEqual(item["key"], "cheese_cheddar")

    def test_mixed_meal(self):
        data = {"items": [dict(key="cheese_mozzarella", name="马苏里拉", grams=40),
                          dict(key="cheese_cheddar", name="硬奶酪", grams=110)]}
        result, warnings = N.review_foods(data, "火腿奶酪三明治和一角芝士蛋糕")
        self.assertEqual(result, data)
        self.assertTrue(warnings)
        self.assertFalse(N.review_foods(data, "火腿奶酪三明治")[1])

    def test_drinks(self):
        milk = dict(key="milk_whole", name="牛奶", grams=270)
        self.assertTrue(N.review_foods({"items": [milk]}, "奶咖和六黑粉牛奶")[1])
        data, warnings = N.review_foods({"items": [dict(milk, name="六黑粉", kcal=140)]}, "六黑粉")
        self.assertTrue(warnings)
        self.assertEqual(N.from_ai(data)[0]["calories"], 140)

    def test_another_food_needs_a_check(self):
        for name, key, lang in (("炸鸡", "chicken_breast", "zh"), ("蛋炒饭", "rice_cooked", "zh"), ("苹果汁", "apple", "zh"), ("水煮鱼", "white_fish", "zh"),
                                ("无糖可乐", "cola", "zh"), ("milanesa", "beef_lean", "es"), ("tarta de manzana", "apple", "es"),
                                ("arroz con leche", "rice_cooked", "es"), ("leche condensada", "milk_whole", "es")):
            data, warnings = N.review_foods({"items": [dict(key=key, name=name, grams=100)]}, name, lang)
            self.assertTrue(warnings, name)
            self.assertIn(name, warnings[0])
            self.assertNotIn("notes", data)

    def test_other_wordings_do_not_stop_anyone(self):
        for name, key in (("西红柿", "tomato"), ("去皮鸡胸肉", "chicken_breast"), ("煮鸡蛋", "egg_boiled"), ("鸡蛋2个", "egg"), ("炸鱿鱼圈", "squid"),
                          ("huevo hervido", "egg_boiled"), ("papas al horno", "potato"), ("yogur natural sin azúcar", "yogurt_plain")):
            data, warnings = N.review_foods({"items": [dict(key=key, name=name, grams=100)]}, name)
            self.assertFalse(warnings, name)
        for name, key in (("法棍", "bread_white"), ("红富士苹果", "apple"), ("suprema de pollo", "chicken_breast")):
            data, warnings = N.review_foods({"items": [dict(key=key, name=name, grams=100)]}, name)
            self.assertFalse(warnings, name)
            self.assertIn(name, data["notes"][0])

    def test_catalog_names_are_never_doubted(self):
        for key, f in N.FOODS.items():
            for name in (f["zh"], f["es"], *f["alias_zh"], *f["alias_es"], *N._SAME.get(key, [])):
                self.assertEqual(N.name_check(name, key), 0, (name, key))

    def test_synonyms_stay_out_of_the_prompt(self):
        self.assertNotIn("西红柿", N.catalog("zh"))


if __name__ == "__main__":
    unittest.main()
