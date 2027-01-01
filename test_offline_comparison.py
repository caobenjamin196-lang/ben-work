import unittest
from offline_comparison import freeze, portions, scenarios, backtest


class Compare(unittest.TestCase):
    def test_pairs(self):
        r = portions()
        s = r["total"]
        self.assertEqual(s["n"], 1000)
        self.assertEqual(s["wins"]+s["ties"]+s["losses"], s["n"])
        self.assertEqual(sum(y["checks"] for y in r["by_scenario"].values()),r["extra_rule_checks"])
        self.assertEqual(r["mae_gain_g"],round(s["recent"]["mae_g"]-s["personal"]["mae_g"],2))

    def test_forward_only(self):
        history = [75]*7+[74]*7+[73]*7
        self.assertEqual(freeze(history),dict(last=73,linear=72,smoothed=72))
        with self.assertRaises(ValueError):
            freeze(history+[72]*7)
        for value in (72,74):
            r = backtest(history+[value]*7)
            self.assertEqual(r["metrics"]["smoothed"]["mae_kg"],abs(value-72))
            self.assertEqual(r["flags"],int(value!=72))
            self.assertEqual(r["sparse_diary_flags"],0)

    def test_missing(self):
        r = backtest(dict(scenarios())["gaps"])
        self.assertEqual((r["windows"],r["refused"],r["missing"],r["scored"]),(13,6,2,5))
        self.assertIsNone(backtest([None]*28)["metrics"]["linear"])
        self.assertIsNone(freeze(([True]*3+[77]*4)*3))

    def test_outlier(self):
        r = backtest([75]*27+[100])
        self.assertEqual(r["metrics"]["last"]["within_half_kg"],1)
        self.assertEqual(r["flags"],0)
