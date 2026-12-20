import unittest
from themes import segment, pick, macro_balance, bmi, THEMES


class SegmentTest(unittest.TestCase):
    def p(self, **kw):
        base = dict(age=30, goal="减脂", height=170, weight=70)
        base.update(kw); return base

    def test_rules(self):
        self.assertEqual(segment(self.p()), "light")
        self.assertEqual(segment(self.p(goal="增肌")), "power")
        self.assertEqual(segment(self.p(goal="营养监测/维持健康")), "balance")
        self.assertEqual(segment(self.p(age=50)), "balance")
        self.assertEqual(segment(self.p(age=50, goal="增肌")), "balance")
        self.assertEqual(segment(self.p(age=65, goal="减脂")), "nourish")
        self.assertEqual(segment(self.p(age=60, goal="增肌")), "nourish")

    def test_underweight_not_pushed_to_diet(self):
        self.assertLess(bmi(self.p(weight=50)), 18.5)
        self.assertEqual(segment(self.p(weight=50)), "balance")

    def test_pick(self):
        prof = self.p()
        self.assertEqual(pick(prof, is_admin=True), "dog")
        self.assertEqual(pick(prof, is_admin=False), "light")
        self.assertEqual(pick(dict(prof, theme="power"), False), "power")
        self.assertEqual(pick(dict(prof, theme="dog"), False), "light")  # exclusive theme stays with admins
        self.assertEqual(pick(dict(prof, theme="nourish"), True), "nourish")

    def test_names_never_mention_age(self):
        for t in THEMES.values():
            for text in (t["zh"], t["es"], t["tip_zh"], t["tip_es"]):
                for word in ("岁", "老", "银龄", "años", "mayor", "joven", "年轻"):
                    self.assertNotIn(word, text)

    def test_macro_balance(self):
        self.assertEqual(macro_balance(0, 0, 0)[0], 0)
        self.assertEqual(macro_balance(25, 70, 14)[0], 3)   # ~20% protein, 56% carbs, 25% fat
        self.assertEqual(macro_balance(5, 100, 2)[0], 0)    # ~91% carbs: nothing in range
        self.assertEqual(macro_balance(30, 60, 25)[0], 1)   # protein ok, fat and carbs off


if __name__ == "__main__":
    unittest.main()
