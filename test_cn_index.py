import unittest
from unittest.mock import MagicMock
from pydantic import ValidationError
import cn_index as c
import cn_holdout


class IndexTests(unittest.TestCase):
    def test_every_variant(self):
        available=set()
        counts=[0,0]
        for d,rows in c.INDEX.items():
            self.assertEqual(c.lookup(c.Query(dish=d))["status"],"choose")
            for i,r in rows.items():
                q=c.Query(dish=d,variant=i,grams=r["grams"],oil_g=0,sugar_g=0,fraction=.5,checked=True,net_oil_confirmed=True)
                v=c.lookup(q)
                if r["missing"]:
                    self.assertNotIn("batch",v)
                    self.assertEqual(v["status"],"unmapped")
                    counts[0]+=1
                else:
                    available.add(d)
                    self.assertEqual(v["status"],"estimate")
                    q.oil_g=5
                    delta=c.lookup(q)["portion"]["kcal"]-v["portion"]["kcal"]
                    self.assertAlmostEqual(delta,22.1,delta=.011)
                    counts[1]+=1
        self.assertEqual((len(c.INDEX),len(available),counts),(541,386,[175,605]))

    def test_require_details(self):
        d="鱼香肉丝"
        q=c.Query(dish=d,variant=next(iter(c.INDEX[d])),oil_g=0,sugar_g=0,fraction=1.,checked=True,net_oil_confirmed=True)
        self.assertEqual(c.lookup(q)["status"],"clarify")
        q.grams={"木耳":5}
        self.assertEqual(c.lookup(q)["status"],"estimate")
        for k,v in [("checked",False),("fraction",None),("oil_g",None),("sugar_g",None)]:
            self.assertNotIn("portion",c.lookup(q.model_copy(update={k:v})))
        with self.assertRaises(ValueError):
            c.lookup(q.model_copy(update={"grams":{"额外":20}}))
        for v in (True,float("nan"),-1):
            with self.assertRaises(ValidationError):
                c.Query(dish=d,oil_g=v)
        self.assertEqual(c.lookup(c.Query(dish="没吃鱼香肉丝"))["status"],"unknown")

    def test_external(self):
        r=cn_holdout.run()
        self.assertEqual(r["distinct_recipes"],2)
        self.assertEqual([x["omitted_kcal"] for x in r["examples"]],[26.52,26.52,35.36,35.36])

    def test_panel(self):
        st=MagicMock()
        d="西红柿炒鸡蛋"
        st.selectbox.side_effect=[d,next(iter(c.INDEX[d])),None]
        st.number_input.side_effect=lambda *a,key,**kw: 50 if key.endswith("pct") else 0 if key.endswith(("oil","sugar")) else None
        st.checkbox.side_effect=lambda *a,key: not key.endswith("use")
        c.panel(st,lambda a,b:a,"test")
        self.assertEqual(st.write.call_count,2)
        st.button.assert_not_called()


class LocalSources(unittest.TestCase):
    def query(self, dish, item):
        key = next(k for k,r in c.INDEX[dish].items() if item in r["grams"])
        return c.Query(dish=dish, variant=key, fraction=.5, checked=True, oil_g=0, sugar_g=0)

    def test_explicit_state_and_portion(self):
        for dish, item, expected in [
            ("二米饭","黑米",(341,9.4,72.2,2.5)),
            ("白灼西兰花","虾皮",(153,30.7,2.5,2.2)),
            ("尖椒豆干","豆干",(197,14.9,9.6,11.3)),
            ("香菜拌豆腐干","豆腐干",(197,14.9,9.6,11.3))]:
            with self.subTest(item=item):
                q = self.query(dish,item)
                prompt = c.lookup(q)
                self.assertNotIn("portion",prompt)
                self.assertEqual(prompt["next_question"]["ingredient"],item)
                q.grams = {item:5}
                a = c.lookup(q)
                self.assertIn(".gov.cn/",a["ingredient_sources"][item]["url"])
                q.grams = {item:15}
                b = c.lookup(q)
                for field,value in zip(("kcal","protein","carbs","fat"),expected):
                    self.assertAlmostEqual(b["portion"][field]-a["portion"][field],value*.05,delta=.011)

    def test_override_drops_generic_source(self):
        q = self.query("白灼西兰花","虾皮")
        q.grams = {"虾皮":10}
        baseline = c.lookup(q)
        q.labels = {"虾皮":c.Label100(kcal=193,protein=35,carbs=6,fat=3)}
        result = c.lookup(q)
        self.assertNotIn("虾皮",result["ingredient_sources"])
        self.assertAlmostEqual(result["portion"]["kcal"]-baseline["portion"]["kcal"],2,delta=.011)

    def test_seasoned_tofu_is_not_plain(self):
        for dish,item in [("芹菜炒香干","豆腐干"),("青菜香干","豆干")]:
            q = self.query(dish,item)
            q.grams = {item:25}
            result = c.lookup(q)
            self.assertNotIn("portion",result)
            self.assertEqual(result["next_question"]["field"],"labels")
