import unittest
from portion_stress import cases, evaluate, GROUPS


class StressTests(unittest.TestCase):
    def test_repeatable_and_balanced(self):
        rows = list(cases())
        self.assertEqual(rows, list(cases()))
        s = evaluate(rows)
        self.assertEqual(s["all"]["n"], 800)
        self.assertEqual(s["suggested"]["n"] + s["fallback"]["n"], 800)
        self.assertEqual(s["all"]["checks"], s["fallback"]["n"])
        for name in GROUPS:
            r = s["groups"][name]
            self.assertEqual(r["n"], 100)
            self.assertEqual(r["wins"]+r["ties"]+r["losses"], 100)

    def test_indistinguishable_histories(self):
        for i in range(10):
            pairs = {g:(hist,m) for g,hist,m,_,_ in cases(1,i)}
            for a,b in [("one_off","new_habit"),("stable","surprise")]:
                h,x = pairs[a]
                k,y = pairs[b]
                self.assertEqual(h,k)
                self.assertEqual((x.account,x.food,x.vessel),(y.account,y.food,y.vessel))
                self.assertNotEqual(x.amount,y.amount)

    def test_bowl_and_cold_start(self):
        s = evaluate(cases(10))
        for name in ("first","new_bowl"):
            r = s["groups"][name]
            self.assertEqual(r["checks"], 10)
            self.assertEqual(r["personal"], r["default"])
            self.assertEqual(r["recent"], r["default"])

    def test_no_leakage(self):
        g,h,m,d,k = next(cases(1))
        with self.assertRaises(ValueError):
            evaluate([(g,h+[m],m,d,k)])
        self.assertIsNone(evaluate([])["all"])

    def test_fixed_baseline(self):
        s = evaluate(cases())
        self.assertEqual(s["all"]["recent"]["mae_g"],35.70)
        self.assertEqual(s["all"]["personal"]["mae_g"],49.14)
        self.assertEqual(s["suggested"]["n"],213)
