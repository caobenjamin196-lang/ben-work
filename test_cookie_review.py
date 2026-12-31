import unittest
from fastapi import HTTPException
from agent_api import Meal, preview
import nutrition


class Cookies(unittest.TestCase):
    def test_serving_estimate_kept_with_warning(self):
        for name in ("巧克力饼干", "galletitas de chocolate", "chocolate chip cookies", "biscoitos de chocolate"):
            meal = Meal(description=name, items=[dict(name=name, key="cookies", grams=60,
                        kcal=310, protein=4, carbs=39, fat=15)])
            result = preview(meal)
            self.assertIn(name, result["record"]["food"])
            self.assertEqual(result["record"]["calories"], 310)
            self.assertTrue(result["review"])
            self.assertEqual(result["matched"], 0)

    def test_description_recovers_generic_single_item(self):
        original = dict(name="饼干", key="cookies", grams=30, kcal=152)
        checked, reasons = nutrition.review_foods(dict(items=[original]), "两块巧克力饼干")
        self.assertEqual(original["key"], "cookies")
        self.assertTrue(reasons)
        self.assertIn("巧克力饼干", nutrition.from_ai(checked)[0]["food"])

    def test_distinct_references(self):
        for name, code, kcal in (("巧克力威化饼干", "172714", 216.5),
                                 ("巧克力奶油夹心饼干", "172718", 232),
                                 ("soft chocolate chip cookies", "172717", 222)):
            result = preview(Meal(description=name, items=[dict(name=name, key="cookies", grams=50)]))
            self.assertEqual(result["record"]["calories"], kcal)
            self.assertIn(code, result["review"][0])

    def test_no_silent_generic_or_fabricated_portion(self):
        with self.assertRaises(HTTPException) as err:
            preview(Meal(description="巧克力饼干", items=[dict(name="巧克力饼干", key="cookies", grams=25)]))
        self.assertEqual(err.exception.status_code, 422)
        data, _ = nutrition.review_foods(dict(items=[dict(name="巧克力威化", key="cookies")]), "几块巧克力威化")
        with self.assertRaises(ValueError):
            nutrition.from_ai(data)

    def test_mixed_meal_does_not_relabel_plain_cookie(self):
        plain = dict(name="饼干", key="cookies", grams=20)
        data, _ = nutrition.review_foods(dict(items=[plain, dict(name="巧克力饼干", key="cookies", grams=25, kcal=120)]),
                                        "饼干和巧克力饼干")
        self.assertEqual(data["items"][0], plain)
        self.assertEqual(nutrition.from_ai(data)[0]["calories"], 213.4)
