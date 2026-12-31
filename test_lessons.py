"""Each lesson with the mistake that taught it. Simulated model replies, no network, no personal records."""
import json
import unittest

import evidence
import lessons
import meal_parse
import nutrition
import nutrition_quality as quality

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


def read(items, info=TEXT, zone=UY, lang="zh"):
    food, matched, total, parts, skipped, review, notes = meal_parse.read(json.dumps({"items": items}), info, lang, zone=zone)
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
        self.assertIn("2 项用官网", evidence.food_note(lambda a, b: a, parts))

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


if __name__ == "__main__":
    unittest.main()
