import unittest
from copy import deepcopy
from datetime import date, timedelta
from diary_review import review, MEALS

TODAY=date(2026,12,28)


def day(i):
    return str(TODAY-timedelta(days=i))


def meal(i,kind="lunch",**kw):
    return dict(date=day(i),id=f"{i}-{kind}",kind=kind,calories=500,**kw)


def run(rows, checks=None, weights=None, **kw):
    return review(rows, checks or {}, weights or {}, TODAY, **kw)


class Review(unittest.TestCase):
    def test_no_inference(self):
        self.assertIsNone(run([])["question"])
        rows=[meal(i,food="fried",oil_unconfirmed=False) for i in range(1,29)]
        self.assertIsNone(run(rows)["question"])

    def test_pending(self):
        for code in ("oil","sauce","drink"):
            rows=[meal(i,**{code+"_status":"pending"}) for i in (1,2)]
            self.assertEqual(run(rows)["question"]["code"],code)
            rows[0][code+"_status"]="included"
            self.assertIsNone(run(rows)["question"])

    def test_ignore_old_removed_future_duplicates(self):
        a=meal(1,oil_unconfirmed=True)
        self.assertIsNone(run([a,a,meal(0,oil_unconfirmed=True),meal(29,oil_unconfirmed=True),
                               meal(2,oil_unconfirmed=True,removed=True)])["question"])
        self.assertEqual(run([a,meal(28,oil_unconfirmed=True)])["question"]["code"],"oil")

    def test_portion(self):
        rows=[meal(i,product_key="rice-cooked",vessel_key="small-full",unit="g",
                   estimate_g=100,measured_g=125,weighed_confirmed=True) for i in (1,2,3)]
        self.assertEqual(run(rows)["question"]["code"],"portion")
        for change in (dict(unit="ml"),dict(product_key="raw"),dict(vessel_key="big"),
                       dict(measured_g=True),dict(weighed_confirmed=False),dict(date=day(1)),
                       dict(measured_g=105)):
            self.assertIsNone(run([*rows[:2],dict(rows[2],**change)])["question"])

    def test_weekend(self):
        rows=[meal(i,k) for i in range(1,29) for k in MEALS
              if i%7 not in (1,2) or k=="lunch"]
        self.assertEqual(run(rows)["question"]["code"],"weekend")
        checks={day(i):dict(skipped=["breakfast","dinner"]) for i in range(1,29) if i%7 in (1,2)}
        self.assertIsNone(run(rows,checks)["question"])
        self.assertIsNone(run(rows[:10])["question"])

    def test_exercise(self):
        a=dict(date=day(1),kind="exercise",id="a",session_key="source-001",burned=180)
        b=dict(a,id="b")
        self.assertEqual(run([a,b])["question"]["code"],"exercise")
        for r in (a,dict(b,removed=True),dict(b,session_key="other"),dict(b,date=day(2))):
            self.assertIsNone(run([a,r])["question"])

    def test_trend(self):
        rows=[meal(i,k) for i in range(1,29) for k in MEALS]
        f=dict(issued=day(8),end=day(1),median_kg=75)
        w={day(i):77 for i in range(1,8)}
        self.assertEqual(run(rows,weights=w,forecast=f)["question"]["code"],"trend")
        for r,weights,forecast in [(rows,{},f),(rows,w,None),(rows[:30],w,f),
                  (rows,w,dict(f,issued=day(1))),(rows,{day(i):75 if i!=1 else 78 for i in range(1,8)},f)]:
            self.assertIsNone(run(r,weights=weights,forecast=forecast)["question"])

    def test_one_question(self):
        rows=[meal(i,oil_unconfirmed=True,drink_status="pending") for i in (1,2)]
        initial=deepcopy(rows)
        checks={day(1):dict(skipped=["lunch"])}
        self.assertEqual(run(rows,checks)["question"]["code"],"conflict")
        self.assertEqual(run(rows,checks,dismissed=["conflict"])["question"]["code"],"oil")
        self.assertIsNone(run(rows,checks,dismissed=["conflict","oil","drink"])["question"])
        self.assertEqual(rows,initial)
