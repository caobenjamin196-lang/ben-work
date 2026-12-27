import unittest
from unittest.mock import patch
import datetime as dt
import json
import core
import nutrition_quality as q
import food_benchmark as bench
import nutrition

class QualityTest(unittest.TestCase):
    today=dt.date(2026,12,27)
    def test_missing(self):
        entries=[dict(kind="lunch",date="2026-12-26",calories=500),
                 dict(kind="exercise",date="2026-12-25",burned=500),
                 dict(kind="breakfast",date="2026-12-26",calories=300,removed=True)]
        v=q.window_stats(entries,{},self.today,7)
        self.assertEqual((v["logged"],v["complete"],v["mean"],v["stable_intake"]),(1,0,None,None))
    def test_stability(self):
        days=[(self.today-dt.timedelta(days=i)).isoformat() for i in range(1,91)]
        rows=[dict(date=d,kind=k,calories=500) for d in days for k in core.MEALS]
        weights=dict.fromkeys(days,90)
        for n in (30,90):
            self.assertEqual(q.window_stats(rows,weights,self.today,n)["stable_intake"],2000)
        weights[days[0]]=96
        self.assertIsNone(q.window_stats(rows,weights,self.today,30)["stable_intake"])
        self.assertIsNone(q.window_stats(rows,{},self.today,30)["change"])
    def test_meter(self):
        channel=dict(provider="deepseek",model="deepseek-flash",key="never-log-this")
        logs=[]
        with patch("urllib.request.urlopen") as f:
            f.return_value.__enter__.return_value.read.return_value=json.dumps(dict(usage=dict(prompt_tokens=1000,prompt_cache_hit_tokens=200,completion_tokens=200),choices=[dict(message=dict(content="ok"))]))
            self.assertEqual(core.ask(dict(text=channel,_meter=logs.append),"private meal"),"ok")
        self.assertAlmostEqual(logs[0]["high_usd"],0.0004812)
        self.assertNotIn("private",str(logs))
        self.assertNotIn("never-log",str(logs))
        self.assertNotIn("low_usd",q.usage_event(channel,{},False,.01))
    def test_gates(self):
        self.assertFalse(q.enabled("model_meter"))
        self.assertTrue(q.enabled("model_meter",True))
        self.assertFalse(q.enabled("billing",True))
        self.assertFalse(q.enabled("auto_adjust"))
    def test_missing_reply(self):
        self.assertEqual(bench.score([(bench.SEEDS[0],None)])["failed"],1)
        self.assertEqual(sum(bench.TARGETS.values()),1000)
    def test_arithmetic(self):
        r=bench.offline()
        self.assertEqual(r["exact"],len(bench.SEEDS))
        self.assertLess(r["mape_pct"],.05)
    def test_sources(self):
        result=list(q.source_lines([("milk_whole",100,61),(None,50,20)],nutrition.FOODS,True))
        self.assertIn("01077",result[0])
        self.assertIn("核对",result[1])
    def test_cut_and_one_day(self):
        data={"items":[dict(key="beef_asado",name="asado",grams=150)]}
        self.assertTrue(nutrition.review_foods(data,"Asado cocido 150 g")[1])
        reviewed, warnings=nutrition.review_foods(data,"Asado de T-bone cocido 150 g")
        self.assertFalse(warnings)
        self.assertEqual(reviewed["items"][0]["key"],"beef_asado")
        rows=[dict(kind=k,date="2026-12-26",calories=500) for k in core.MEALS]
        self.assertIsNone(q.window_stats(rows,{},self.today,7)["mean"])
    def test_explicit_skips_and_missing(self):
        rows=[dict(kind="lunch",date=d,calories=800) for d in ("2026-12-25","2026-12-26")]
        rows.append(dict(kind="snacks",date="2026-12-26",calories=100))
        checks={"2026-12-25":{"skipped":["breakfast"]},
                "2026-12-26":{"skipped":["breakfast","dinner"]},
                "2026-12-24":{"skipped":["breakfast","lunch","dinner"]}}
        for n in (7,30,90):
            v=q.window_stats(rows,{},self.today,n,checks)
            self.assertEqual((v["logged"],v["complete"],v["skipped_days"],v["mean"]),(2,1,1,None))
        checks["2026-12-25"]["skipped"].append("dinner")
        self.assertEqual(q.window_stats(rows,{},self.today,30,checks)["mean"],850)
        rows.extend(dict(kind=k,date="2026-12-25",calories=200) for k in ("breakfast","dinner"))
        v=q.window_stats(rows,{},self.today,30,checks)
        self.assertEqual((v["mean"],v["skipped_days"]),(1050,1))
