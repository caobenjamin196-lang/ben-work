import unittest
import budgets


class ActivityTest(unittest.TestCase):
    def test_estimates(self):
        for k in budgets.ACTIVITIES:
            self.assertGreater(budgets.active_kcal(k, 60, 65), budgets.active_kcal(k, 30, 65))
        self.assertEqual(budgets.active_kcal("bike",60,65),195)
        with self.assertRaises(ValueError):
            budgets.active_kcal("bike",0,65)

    def test_credit(self):
        self.assertEqual(budgets.added_credit(0,260,"减脂"),130)
        self.assertEqual(budgets.added_credit(0,220,"减脂"),110)
        self.assertEqual(budgets.added_credit(0,260,"增肌"),182)
        self.assertEqual(budgets.added_credit(101,1,"减脂"),1)
        row = dict(kind="exercise",date="2026-12-21",burned=260)
        self.assertEqual(budgets.total(dict(goal="减脂",target=1800),row["date"],
            [row,dict(row,removed=True),dict(row,date="2026-12-20")]),1930)
