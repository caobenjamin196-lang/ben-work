import datetime as dt
import unittest
from kids import stage, months_old, age_text, CHECKS, TIPS, STAGES

T = dt.date(2026, 12, 20)
def ago(y=0, m=0, d=0):
    month = T.month - m - 12 * y
    year = T.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return dt.date(year, month, min(T.day, 28)) - dt.timedelta(days=d)

class KidsTest(unittest.TestCase):
    def test_stages(self):
        self.assertEqual(stage(ago(d=10), T), "milk")
        self.assertEqual(stage(ago(m=5), T), "milk")
        self.assertEqual(stage(ago(m=6), T), "wean")
        self.assertEqual(stage(ago(m=11), T), "wean")
        self.assertEqual(stage(ago(y=1), T), "toddler")
        self.assertEqual(stage(ago(y=4, m=11), T), "toddler")
        self.assertEqual(stage(ago(y=5), T), "school")
        self.assertEqual(stage(ago(y=10, m=11), T), "school")
        self.assertIsNone(stage(ago(y=11), T))
        self.assertIsNone(stage(T + dt.timedelta(days=3), T))

    def test_month_boundary(self):
        self.assertEqual(months_old(dt.date(2026, 6, 21), T), 5)
        self.assertEqual(months_old(dt.date(2026, 6, 20), T), 6)

    def test_age_text(self):
        self.assertEqual(age_text(dt.date(2025, 9, 20), T), "1 岁 3 个月")
        self.assertEqual(age_text(dt.date(2026, 12, 10), T), "10 天")
        self.assertEqual(age_text(dt.date(2025, 9, 20), T, es=True), "1 año y 3 meses")

    def test_every_stage_has_content(self):
        for k in STAGES:
            self.assertTrue(CHECKS[k]) ; self.assertTrue(TIPS[k])

    def test_no_calorie_or_weight_loss_language(self):
        for k in STAGES:
            for item in CHECKS[k] + TIPS[k]:
                for text in item:
                    for w in ("kcal", "千卡", "减肥", "减脂", "节食", "dieta"):
                        self.assertNotIn(w, text)

if __name__ == "__main__":
    unittest.main()
