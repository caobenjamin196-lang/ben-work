import unittest
from energy_feasibility import group_gaps, replay, audit
from nutrition_quality import CAPABILITIES


class Feasibility(unittest.TestCase):
    def test_source_rounding(self):
        rows = group_gaps()
        self.assertEqual([r["gap_kcal_day"] for r in rows],[307,370,333,253])
        self.assertEqual([r["gap_pct"] for r in rows],[12.6,15.2,15.5,11.3])

    def test_unobserved_omissions(self):
        a,b,c,d = audit()["synthetic_only"]
        for x,y in ((a,b),(c,d)):
            self.assertNotEqual(x["assumed_unlogged"],y["assumed_unlogged"])
            self.assertEqual(x["recorded_reference"],y["recorded_reference"])
            self.assertEqual(y["complete"],y["days"])
            self.assertEqual(y["recorded_reference"],2000)

    def test_visible_gaps(self):
        for n in (30,90):
            r=replay(n,2000,n//5)
            self.assertEqual(r["complete"],n-n//5)
            self.assertIsNone(r["stable_intake"])

    def test_no_adjustment(self):
        self.assertEqual(CAPABILITIES["auto_adjust"],"off")
        self.assertIsNone(replay(7,2000)["stable_intake"])
