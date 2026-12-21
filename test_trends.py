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

    def test_manual_tags(self):
        from nutrition import with_food_tags
        for name in ("鸡蛋，米饭 100g","huevo + arroz cocido"):
            row = with_food_tags(dict(food=name,calories=253))
            self.assertEqual(row["groups"],["grain","protein"])
            self.assertEqual(row["calories"],253)
        self.assertEqual(with_food_tags(dict(food="牛肉"))["groups"],["protein"])
        self.assertNotIn("groups",with_food_tags(dict(food="牛肉味薯片")))

    def test_gaps(self):
        from trends_page import gaps
        dates = ["01","02","03","04"]
        data = {"02":{"water":0},"04":{"water":2}}
        self.assertEqual(gaps(data,dates,"water"),("04",["03"]))
        self.assertEqual(gaps(data,dates,"weight"),(None,[]))

    def test_backfill_preserves_current_profile(self):
        from unittest.mock import MagicMock
        import datetime as dt
        from trends_page import save_measure
        ctx = dict(db=MagicMock(),root=MagicMock(),weights=MagicMock(),today=dt.date(2026,12,20))
        save_measure(ctx,"weight","2026-12-19",65.)
        ctx["db"].batch.return_value.update.assert_not_called()
        ctx["db"].batch.return_value.commit.assert_called_once()
        save_measure(ctx,"water","2026-12-19",0)
        ctx["root"].collection.return_value.document.return_value.set.assert_called_once_with({"water":0},merge=True)
