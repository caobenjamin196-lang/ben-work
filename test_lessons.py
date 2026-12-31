"""Each lesson with the mistake that taught it. Simulated model replies, no network, no personal records."""
import json
import unittest

import evidence
import lessons
import meal_parse
import nutrition
import nutrition_quality as quality
import personal_foods

UY = "America/Montevideo"
TEXT = ("麦当劳（乌拉圭）：McNífica 单层牛肉芝士汉堡 1个（约262g）；Tostado Criollo 里脊火腿芝士鸡蛋三明治 1个；"
        "中杯美式咖啡加牛奶 1杯（无糖）")


def known(key, grams, name=""):
    return dict(key=key, name=name or nutrition.FOODS[key]["zh"], grams=grams)


def guess(name, kcal, p=None, c=None, f=None, **more):
    return dict(key="", name=name, kcal=kcal, protein=p, carbs=c, fat=f, **more)


COFFEE = [known("coffee", 300), known("milk_whole", 50)]
SPLIT = [known("bread_white", 80), known("pork_lean", 60), known("ham", 30), known("cheese_cheddar", 20), known("egg_fried", 50)]
MCNIFICA = guess("McNífica 单层牛肉芝士汉堡（麦当劳，约262g）", 680, 35, 47, 38, grams=262)
CRIOLLO = guess("McDonald's Criollo con Lomito Queso y Huevo", 500, 25, 50, 22, grams=180, units=1)


def read(items, info=TEXT, zone=UY, lang="zh", foods=()):
    food, matched, total, parts, skipped, review, notes = meal_parse.read(json.dumps({"items": items}), info, lang, zone=zone, foods=foods)
    return food, parts, " ".join(review), " ".join(notes)


class Breakfast(unittest.TestCase):
    """McDonald's Uruguay, first estimate 1262 kcal against about 1005 from the official pages."""
    def test_same_reply_no_longer_passes(self):
        food, parts, review, _ = read([MCNIFICA, *SPLIT, *COFFEE])
        self.assertEqual(parts[0][2], 517)
        self.assertIn("455", review)
        self.assertIn("可能是同一样", review)
        self.assertNotIn("可能重复计算", review)
        self.assertLess(food["calories"], 1262 - 160)

    def test_reply_that_follows_the_rules(self):
        food, parts, review, notes = read([MCNIFICA, CRIOLLO, *COFFEE])
        self.assertAlmostEqual(food["calories"], 517 + 455 + 33.5, delta=1)
        self.assertEqual((review, notes), ("", ""))
        lines = list(quality.source_lines(parts, nutrition.FOODS, True))
        self.assertIn("McNífica", lines[0])
        self.assertIn("官网", lines[0])
        self.assertIn("2 项用官网或标签", evidence.food_note(lambda a, b: a, parts))

    def test_whole_and_parts(self):
        _, _, review, _ = read([MCNIFICA, CRIOLLO, known("ham", 30), *COFFEE])
        self.assertIn("可能重复计算：火腿", review)
        _, _, review, _ = read([MCNIFICA, CRIOLLO, known("ham", 30), *COFFEE], TEXT + "；另外吃了火腿 30g")
        self.assertNotIn("可能重复计算", review)

    def test_prompt_carries_the_rules(self):
        prompt = meal_parse.food_prompt("x", "zh")
        for lesson in lessons.LESSONS:
            self.assertIn(lesson["prompt"], prompt)


class Menu(unittest.TestCase):
    def test_other_products_are_not_the_plain_one(self):
        for text in ("McNífica doble", "双层 McNífica", "McNífica con bacon", "McNífica sin queso", "没吃 McNífica", "Big Mac 套餐",
                     "Big Mac BLT", "麦当劳 hamburguesa con queso", "McDonald's doble criollo con lomito queso y huevo",
                     "McDonald's criollo con bacon queso y huevo", "麦当劳 criollo", "家里做的 hamburguesa"):
            self.assertIsNone(lessons.product(text, "UY"), text)

    def test_amounts(self):
        for text, units in (("McNífica", None), ("2 Big Mac", 2), ("半个巨无霸", .5), ("两个 McNífica", 2), ("McNífica 1,5 unidades", 1.5),
                            ("McNífica 262g", None)):
            hit = lessons.product(text, "UY")
            self.assertIsNotNone(hit, text)
            self.assertEqual(hit[1], units, text)

    def test_market_is_never_swapped(self):
        self.assertEqual(lessons.market_of("午饭", UY), "UY")
        self.assertEqual(lessons.market_of("en Argentina comí", UY), "AR")
        self.assertEqual(lessons.market_of("在中国吃的", UY), "OTHER")
        self.assertIsNone(lessons.market_of("午饭", "Asia/Shanghai"))
        food, *_ = read([guess("McNífica", 680, 35, 47, 38, grams=262)], "麦当劳 McNífica 1个", "Asia/Shanghai")
        self.assertEqual(food["calories"], 680)

    def test_model_omits_modifiers(self):
        for text in ("双层 McNífica", "McNífica 加培根", "McNífica 套餐", "McNífica 去芝士", "McNífica 去酱",
                     "家里自制 McNífica", "在家自己做的汉堡", "McNífica + 培根", "McNífica，去芝士"):
            with self.subTest(text=text):
                food, _, review, _ = read([MCNIFICA], text)
                self.assertEqual(food["calories"], 680)
                self.assertIn("未套用标准单品", review)

    def test_model_omits_spanish_modifiers(self):
        for text in ("McNífica doble", "combo McNífica", "McNífica, sin queso", "McNífica sin salsa",
                     "McNífica casera", "McNífica con panceta"):
            with self.subTest(text=text):
                food, _, review, _ = read([MCNIFICA], text, lang="es")
                self.assertEqual(food["calories"], 680)
                self.assertIn("No se usó", review)

    def test_explicit_half_beats_default_whole_weight(self):
        self.assertEqual(read([MCNIFICA], "半个 McNífica")[0]["calories"], 258.5)

    def test_portions(self):
        half = read([guess("McNífica", 340, 18, 24, 19, grams=131, units=.5)], "McNífica 半个")
        self.assertEqual((half[0]["calories"], half[2]), (258.5, ""))
        by_weight = read([guess("McNífica", 340, 18, 24, 19, grams=133)], "McNífica，吃了一半")
        self.assertEqual(by_weight[0]["calories"], 258.5)
        self.assertIn("描述里写的是 2 份", read([guess("McNífica", 680, 35, 47, 38, units=1)], "McNífica 2个")[2])
        self.assertIn("按 1 份计算", read([guess("McDonald's Criollo con lomito queso y huevo", 500)], "麦当劳早餐")[2])

    def test_yesterday_is_only_a_reference(self):
        self.assertEqual(read([known("rice_cooked", 100)], "米饭 100g 前一天同餐内容为「米饭 100g、McDonald's · McNífica 266g」。")[2], "")

    def test_home_food_is_left_alone(self):
        items = [guess("自制 hamburguesa", 500, 30, 40, 24, grams=200)]
        self.assertEqual(read(items, "家里做的 hamburguesa 一个")[0]["calories"], 500)

    def test_model_cannot_claim_a_source(self):
        fake = guess("自制汉堡", 500, 30, 40, 24, grams=200, _official=dict(item="x", url="x", checked_on="x"))
        self.assertIsNone(read([fake], "自制汉堡")[1][0].official)


class Checks(unittest.TestCase):
    def test_meat_pairs(self):
        pair = [known("pork_lean", 60), known("ham", 30)]
        self.assertIn("同一样", read(pair, "里脊火腿三明治")[2])
        self.assertIn("同一样", read(pair, "tostado de lomito")[2])
        self.assertNotIn("同一样", read(pair, "里脊 60g，火腿 30g")[2])
        self.assertNotIn("同一样", read([known("beef_lean", 60), known("ham", 30)], "牛肉火腿拼盘")[2])

    def test_numbers_must_agree(self):
        self.assertIn("按营养素算", read([guess("某成品", 2000, 30, 48, 36, grams=262)], "某成品")[2])
        self.assertIn("每克超过 9", read([guess("某成品", 1000, 0, 0, 111, grams=50)], "某成品")[2])
        self.assertEqual(read([guess("某成品", 680, 35, 47, 38, grams=262)], "某成品")[2], "")
        self.assertEqual(read([guess("fernet con cola", 220, 0, 20, 0, ml=300)], "fernet con cola")[2], "")

    def test_main_share_is_named(self):
        _, _, review, notes = read([guess("某家餐厅的馅饼", 680, 35, 47, 38, grams=262), known("rice_cooked", 150)], "馅饼和米饭")
        self.assertIn("某家餐厅的馅饼", notes)
        self.assertEqual(review, "")

    def test_broken_replies(self):
        for items in ([None, known("ham", 30)], [dict(key=["x"], name=None, grams="30", kcal="90")], [dict(name=5, kcal=100, units="两")]):
            read(items, "x")
        self.assertIn("McNífica", read([MCNIFICA, *SPLIT], TEXT.replace("；", "，"), lang="es")[0]["food"])


OREO = dict(name="Oreo Sandwich Helado 奥利奥冰淇淋三明治", barcode="", unit="g", base=81, values=[244, 4.6, 36, 8.5])


def oreo(name=OREO["name"], **more):
    return guess(name, **{**dict(kcal=245, p=4, c=33, f=12, grams=81), **more})


class Labels(unittest.TestCase):
    """A packaged ice cream: 245 against 244 kcal, yet 12 g of fat against 8.5 g on the label."""
    def test_verified_label_replaces_the_guess(self):
        food, parts, review, notes = read([oreo()], "奥利奥冰淇淋三明治 81g", foods=[OREO])
        self.assertEqual([food[k] for k in ("calories", "protein", "carbs", "fat")], [244, 4.6, 36, 8.5])
        self.assertEqual((review, notes), ("", ""))
        self.assertIn("我的食品标签", next(quality.source_lines(parts, nutrition.FOODS, True)))
        half = read([oreo("奥利奥冰淇淋三明治", grams=40.5)], "半个", foods=[OREO])[0]
        self.assertEqual(half["calories"], 122)

    def test_without_the_label_nothing_changes(self):
        self.assertEqual(read([oreo()], "奥利奥冰淇淋三明治 81g")[0]["calories"], 245)

    def test_other_products_keep_their_own_values(self):
        for name in ("Oreo", "奥利奥", "Oreo Sandwich Helado Chocolate", "Oreo Sandwich Helado 无糖奥利奥冰淇淋三明治", "Oreo Cookies 奥利奥饼干"):
            self.assertEqual(read([oreo(name)], name, foods=[OREO])[0]["calories"], 245, name)
        self.assertIn("名称相近", read([oreo("Oreo Sandwich Helado 奥利奥冰淇淋")], "x", foods=[OREO])[3])
        self.assertFalse(lessons.same_product("Leche 3,2%", "Leche 1,5%"))
        self.assertFalse(lessons.same_product("Coca Cola", "Coca Cola Zero"))
        self.assertTrue(lessons.same_product("Coca-Cola 600 ml", "coca cola"))

    def test_unit_and_duplicates_are_asked(self):
        self.assertIn("补充克数或毫升", read([oreo(grams=None, ml=80)], "x", foods=[OREO])[2])
        twin = dict(OREO, values=[300, 5, 40, 12])
        food, _, review, _ = read([oreo()], "x", foods=[OREO, twin])
        self.assertIn("多个同名标签", review)
        self.assertEqual(food["calories"], 245)

    def test_maker_sheet_needs_the_same_market(self):
        milk = guess("Conaprole Leche larga vida entera", 180, 9, 14, 9, ml=300)
        self.assertEqual(read([milk], "x")[0]["calories"], 186)
        self.assertEqual(read([milk], "x", "Asia/Shanghai")[0]["calories"], 180)

    def test_broken_library(self):
        for foods in ([{}], [dict(OREO, values=None)], [dict(OREO, base=0)], None):
            self.assertEqual(read([oreo()], "x", foods=foods)[0]["calories"], 245)

    def test_written_figures_are_used(self):
        text = "冰淇淋一个 81g，244千卡，蛋白质4.6g，碳水36g，脂肪8,5g，饱和脂肪5.3g"
        self.assertEqual(lessons.stated_values(text), dict(kcal=244, protein=4.6, carbs=36, fat=8.5))
        self.assertEqual(read([oreo()], text)[0]["fat"], 8.5)
        for other in ("每100g 301千卡", "预算 2000 千卡", "大概 300 千卡", "por 100 g 301 kcal", "244千卡和300千卡", "81g"):
            self.assertEqual(lessons.stated_values(other), {}, other)
        rice = read([known("rice_cooked", 100)], "米饭 100g 120千卡")[0]
        self.assertEqual(rice["calories"], 120)
        self.assertGreater(rice["carbs"], 20)

    def test_errors_that_cancel_out(self):
        truth = dict(calories=244, protein=4.6, carbs=36, fat=8.5)
        gap = lessons.gap(dict(calories=245, protein=4, carbs=33, fat=12), truth)
        self.assertEqual(gap, dict(calories=1, protein=-.6, carbs=-3, fat=3.5))
        self.assertEqual(lessons.hidden_error(gap, truth), ["fat"])
        result = lessons.accuracy([dict(truth, ai_gap=gap), dict(calories=100), dict(truth, ai_gap=gap, removed=True), dict(truth, ai_gap={"calories": "x"})])
        self.assertEqual((result["n"], result["hidden"], result["fat"]), (1, 1, 3.5))
        self.assertIsNone(lessons.accuracy([]))

    def test_entry_becomes_a_label(self):
        item = dict(calories=244, protein=4.6, carbs=36, fat=8.5)
        product = personal_foods.from_entry(OREO["name"] + " 81g", item)
        self.assertEqual((product["name"], product["base"], product["values"]), (OREO["name"], 81, [244, 4.6, 36, 8.5]))
        for food in ("米饭 100g、鸡蛋 50g", "奥利奥一个", ""):
            self.assertIsNone(personal_foods.from_entry(food, item), food)
        self.assertIsNone(personal_foods.from_entry("x 81g", dict(item, fat=90)))


class MixedOrders(unittest.TestCase):
    big = guess("Big Mac", 620, 30, 42, 32, units=1)

    def test_modifier_targets_one_product_in_any_order(self):
        for text in ("双层 McNífica，Big Mac", "Big Mac，McNífica + 培根",
                     "McNífica con panceta y Big Mac", "Big Mac 和双层 McNífica",
                     "McNífica，去芝士；Big Mac", "Big Mac, McNífica, sin queso"):
            for items in ([self.big, MCNIFICA], [MCNIFICA, self.big]):
                with self.subTest(text=text, first=items[0]["name"]):
                    food, _, review, _ = read(items, text)
                    self.assertEqual(food["calories"], 680 + 532)
                    self.assertIn("McNífica", review)
                    self.assertNotIn("Big Mac", review)

    def test_same_product_with_two_recipes_needs_review(self):
        food, _, review, _ = read([MCNIFICA, MCNIFICA], "一个 McNífica，双层 McNífica")
        self.assertIn("未套用标准单品", review)
        self.assertEqual(food["calories"], 1360)

    def test_half_with_other_items(self):
        for text in ("半个 McNífica，Big Mac", "McNífica，吃了一半，Big Mac",
                     "Big Mac, McNífica, comí la mitad", "Big Mac，McNífica只吃了一半"):
            with self.subTest(text=text):
                food, _, review, _ = read([self.big, MCNIFICA], text)
                self.assertEqual((food["calories"], review), (532 + 258.5, ""))

    def test_half_does_not_cross_another_food(self):
        food = read([MCNIFICA, *COFFEE], "McNífica，咖啡，喝了一半")[0]
        self.assertEqual(food["calories"], 517 + 33.5)

    def test_repeated_portions_split_or_combined(self):
        for text, expected in (("McNífica 1个，半个 McNífica", 775.5),
                               ("半个 McNífica，半个 McNífica", 517),
                               ("McNífica 1个，McNífica 1个", 1034)):
            for count in (1, 2):
                with self.subTest(text=text, rows=count):
                    food, _, review, _ = read([MCNIFICA] * count, text)
                    self.assertEqual((food["calories"], review), (expected, ""))

    def test_duplicate_without_second_mention_is_flagged(self):
        self.assertIn("是否重复", read([MCNIFICA, MCNIFICA], "一个 McNífica")[2])

    def test_ambiguous_repetition(self):
        self.assertIn("总份量", read([MCNIFICA], "McNífica，McNífica")[2])

    def test_half_stops_at_a_new_sentence(self):
        for text in ("McNífica。吃了一半", "McNífica；吃了一半"):
            self.assertIn("未套用标准单品", read([MCNIFICA], text)[2])

    def test_spanish_decimal(self):
        self.assertEqual(read([MCNIFICA], "McNífica 1,5 unidades")[0]["calories"], 775.5)

    def test_saved_label_reused_next_to_custom_item(self):
        from unittest.mock import MagicMock
        root = MagicMock()
        collection = root.collection.return_value
        truth = dict(calories=244, protein=4.6, carbs=36, fat=8.5)
        product = personal_foods.from_entry(OREO["name"] + " 81g", truth)
        self.assertEqual(personal_foods.keep(root, product), "saved")
        saved = collection.document.return_value.create.call_args.args[0]
        doc = MagicMock()
        doc.to_dict.return_value = saved
        collection.stream.return_value = [doc]
        labels = personal_foods.library({"root": root})
        food, _, review, _ = read([MCNIFICA, oreo()], "双层 McNífica，Oreo Sandwich Helado 81g", foods=labels)
        self.assertIn("未套用标准单品", review)
        for key, value in dict(calories=924, protein=39.6, carbs=83, fat=46.5).items():
            self.assertAlmostEqual(food[key], value)
        self.assertEqual(read([oreo()], "Oreo Sandwich Helado", foods=[])[0]["calories"], 245)


if __name__ == "__main__":
    unittest.main()
