from dataclasses import replace
from datetime import date, timedelta
import unittest

from personal_trial import Measure, compare, demo, predict, weekly

DAY = date(2026,12,31)
Y = str(DAY-timedelta(days=1))


class ReportTests(unittest.TestCase):
    def test_demo(self):
        w, result = demo()
        self.assertEqual([w[k] for k in ("logged","skipped","unknown","repeats","complete_days")],[19,1,1,1,6])
        self.assertEqual(result["personal_coverage"],.5)
        self.assertGreater(result["personal"]["mae_g"],result["recent"]["mae_g"])

    def test_all_skipped_not_zero(self):
        w = weekly([], {Y:dict(skipped=["breakfast","lunch","dinner"])}, DAY)
        self.assertEqual((w["skipped"],w["unknown"],w["complete_days"]),(3,18,0))
        self.assertIsNone(w["mean_kcal"])

    def test_conflict_and_exclusions(self):
        r = dict(id="one",kind="dinner",date=Y,calories=200)
        rows = [r,dict(r,id="two",removed=True,kind="lunch"),
                dict(r,id="three",kind="breakfast",date=str(DAY)),dict(r,id="four",kind="snacks")]
        w=weekly(rows,{Y:dict(skipped=["dinner"])},DAY)
        self.assertEqual((w["logged"],w["skipped"],w["conflicts"]),(1,0,1))
        self.assertIsNone(w["mean_kcal"])
        with self.assertRaises(ValueError):
            weekly([r,dict(r,removed=True)],{},DAY)

    def test_mean_uses_complete_days(self):
        rows=[dict(id=f"{i}{k}",date=str(DAY-timedelta(days=i)),kind=k,calories=100)
              for i in (1,2,3) for k in ("breakfast","lunch","dinner") if i!=3 or k=="lunch"]
        self.assertEqual(weekly(rows+rows,{},DAY)["mean_kcal"],300)


class Portions(unittest.TestCase):
    def setUp(self):
        self.history=[Measure(str(i),DAY-timedelta(days=i),"a","rice","cup",g)
                      for i,g in enumerate([201,205,198],1)]
        self.target=replace(self.history[0],day=DAY,id="test",amount=200)

    def pred(self, rows):
        return predict(rows,account="a",food="rice",vessel="cup",day=DAY,default_g=150)

    def test_isolation(self):
        for change in [dict(unit="ml"),dict(account="b"),dict(vessel="other"),dict(food="raw"),
                       dict(day=DAY),dict(day=DAY+timedelta(days=1)),dict(day=DAY-timedelta(days=61)),
                       dict(removed=True),dict(confirmed=False),dict(weighed=False),dict(amount=True)]:
            self.assertTrue(self.pred(self.history[:2]+[replace(self.history[2],**change)])["ask"],change)

    def test_repetition(self):
        a,b=self.history[:2]
        self.assertTrue(self.pred([a,a,b,replace(b,id="extra")])["ask"])
        self.assertEqual(self.pred(self.history)["personal"],201)
        self.assertEqual(self.pred([a,b,replace(self.history[2],amount=100)])["reason"],"variable")

    def test_holdout(self):
        t=(self.target,150,130)
        with self.assertRaises(ValueError):
            compare(self.history,[t,t])
        with self.assertRaises(ValueError):
            compare(self.history,[(self.history[0],150,130)])
        self.assertIsNone(compare([],[])["personal"])
        self.assertIsNone(compare([],[t])["matched_suggestions"]["personal"])
        score=compare(self.history,[t])
        self.assertEqual(score["personal"]["mae_kcal"],1.3)
        self.assertEqual(score["default"]["mae_g"],50)
