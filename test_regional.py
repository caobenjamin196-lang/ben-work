import unittest
from unittest.mock import MagicMock
import cn_index as c
import latam_recipes as l
from cooking import Label100

class Regional(unittest.TestCase):
    def test_cross_market(self):
        self.assertEqual(set(l.DISHES),set("UY AR MX BR CO PE CL VE".split()))
        for market,(name,zh,*_) in l.DISHES.items():
            for other,(title,*_) in l.DISHES.items():
                q=l.Request(market=market,dish=title)
                info=l.preview(q)
                self.assertNotIn("portion",info)
                if other!=market:
                    self.assertNotIn("required",info)
                    continue
                q.grams={x:50 for x in info["required"]}
                q.fraction=.5
                self.assertNotIn("portion",l.preview(q))
                q.checked=True
                result=l.preview(q)
                self.assertAlmostEqual(result["batch"]["kcal"],2*result["portion"]["kcal"],delta=.02)
                for x in info["required"]:
                    v=q.grams.pop(x)
                    self.assertNotIn("portion",l.preview(q))
                    q.grams[x]=v

    def test_both_arepas(self):
        for m in ("VE","CO"):
            self.assertNotIn("portion",l.preview(l.Request(market=m,dish="arepa")))
        q=l.Request(market="CO",dish="Arepa con queso",grams={"maiz":50,"queso":35,"oil":0,"sugar":0},fraction=1,checked=True)
        self.assertEqual(l.preview(q)["kcal_by_item"]["maiz"],183)
        q.labels={"maiz":Label100(kcal=350,protein=7,carbs=75,fat=2)}
        self.assertEqual(l.preview(q)["kcal_by_item"]["maiz"],175)
        with self.assertRaises(ValueError):
            l.Request(market="VE",dish="arepa",grams={"maiz":True})

    def test_all_panels(self):
        for m in l.DISHES:
            st=MagicMock()
            st.selectbox.return_value=m
            st.number_input.return_value=25.
            st.checkbox.side_effect=lambda *a,key: not key.endswith("custom")
            l.panel(st,lambda a,b:b,"demo")
            self.assertEqual(st.write.call_count,2)
            st.button.assert_not_called()

    def test_labels_and_frying(self):
        def query(name):
            return c.Query(dish=name,variant=next(iter(c.INDEX[name])),oil_g=3,sugar_g=0,fraction=1,checked=True)
        q=query("麻婆豆腐")
        self.assertEqual(c.lookup(q)["status"],"unmapped")
        q.labels={"豆瓣酱":Label100(kcal=100,protein=5,carbs=15,fat=2)}
        with self.assertRaises(ValueError):
            c.lookup(q)
        q.grams={"豆瓣酱":10}
        self.assertEqual(c.lookup(q)["status"],"estimate")
        q=query("干煸豆角")
        self.assertNotIn("batch",c.lookup(q))
        q.net_oil_confirmed=True
        self.assertIn("batch",c.lookup(q))
        q=query("土豆炖牛肉")
        q.method="勾芡"
        self.assertNotIn("batch",c.lookup(q))
        q.extra_starch_g=0
        v=c.lookup(q)["batch"]["kcal"]
        q.extra_starch_g=10
        self.assertAlmostEqual(c.lookup(q)["batch"]["kcal"]-v,38.1)

    def test_offline_scorer(self):
        import regional_eval as e
        import json
        answers=iter(e.CASES)
        def replay(cfg,prompt,json_mode):
            _,m,f,g=next(answers)
            return json.dumps(dict(market=m,fraction=f,oil_g=g))
        channel=dict(provider="deepseek",model="deepseek-flash")
        result=e.evaluate(channel,{},replay)
        self.assertEqual(result["exact"],24)
        self.assertIsNone(result["cost"]["total_usd"])
        result=e.evaluate(channel,{},lambda *a,**k:"{}")
        self.assertEqual(result["valid"],0)
        self.assertEqual(result["exact"],0)
