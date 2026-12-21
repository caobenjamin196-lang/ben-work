import unittest
from trends_page import daily, FOCUS
from themes import USER_THEMES


class TrendTests(unittest.TestCase):
    def test_missing_days_and_zero(self):
        d = daily([], {"a":70}, {"b":{"water":0}}, 95)
        self.assertNotIn("calories",d["a"])
        self.assertNotIn("water",d["a"])
        self.assertEqual(d["b"]["water"],0)

    def test_real_meals(self):
        r = dict(date="a",kind="dinner",groups=["veg","fruit"],keys=["tofu"],protein=40,calories=300)
        d = daily([r,r,dict(r,removed=True),dict(date="a",kind="exercise",burned=150)],{},{"a":{"water":8}},100)["a"]
        self.assertEqual([d[k] for k in ("calories","protein","burned","plate","variety","checks")],[600,80,150,2,1,4])

    def test_no_inferred_groups(self):
        d = daily([dict(date="a",kind="lunch",calories=100)],{}, {},100)
        self.assertNotIn("plate",d["a"])
        self.assertNotIn("variety",d["a"])

    def test_all_themes(self):
        self.assertEqual(set(FOCUS),set(USER_THEMES))
