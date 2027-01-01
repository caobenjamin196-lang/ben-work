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
        self.assertEqual((len(c.INDEX),len(available),counts),(541,407,[153,627]))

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

    def test_fresh_references(self):
        for dish, item, expected in [
            ("荠菜羹","荠菜",(35,4.3,7,.1)),
            ("杏鲍菇炒牛肉","杏鲍菇",(31,2.8,6,.4)),
            ("炒木耳菜","木耳菜",(11,.7,2.6,.2)),
            ("蒜苔炒肉丝","蒜苔",(44,1.9,10.6,.3)),
            ("菌菇汤","蟹味菇",(26,2.7,4.8,.5)),
            ("清炒菜心","菜心",(18,2.1,1.6,.3))]:
            with self.subTest(item=item):
                q=self.query(dish,item)
                row=c.INDEX[dish][q.variant]
                q.grams={k:v for k,v in row["grams"].items() if k!=item}
                r=c.lookup(q)
                self.assertNotIn("portion",r)
                self.assertEqual(r["next_question"]["ingredient"],item)
                q.grams[item]=100
                a=c.lookup(q)
                self.assertEqual(a["ingredient_sources"][item]["basis_g"],100)
                q.grams[item]=200
                b=c.lookup(q)
                for field,v in zip(("kcal","protein","carbs","fat"),expected):
                    self.assertAlmostEqual(b["portion"][field]-a["portion"][field],v/2,delta=.011)
        self.assertNotIn("蒜苗",c.FOOD)
        self.assertNotIn("迟菜心",c.FOOD)


class WeighedServing(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(c.serving_ratio(600,150,True),.25)
        self.assertEqual(c.serving_ratio(200,200,True),1)
        for inputs in [(200,None,True),(None,100,True),(200,150,False)]:
            self.assertIsNone(c.serving_ratio(*inputs))
        for eaten in (0,201,-1,float("nan"),True):
            with self.assertRaises(ValueError):
                c.serving_ratio(200,eaten,True)

    def test_panel(self):
        for eaten,uniform,ok in [(150,True,True),(601,True,False),(150,False,False),(None,True,False)]:
            st=MagicMock()
            dish="西红柿炒鸡蛋"
            st.selectbox.side_effect=[dish,next(iter(c.INDEX[dish])),None]
            st.toggle.side_effect=lambda *a,key: key.endswith("weighed")
            st.checkbox.side_effect=lambda *a,key: uniform if "uniform-" in key else not key.endswith("use")
            def number(*args,key,**kw):
                self.assertFalse(key.endswith("pct"))
                if key.endswith("batch_g"): return 600
                if key.endswith("eaten_g"): return eaten
                return 0 if key.endswith(("oil","sugar")) else None
            st.number_input.side_effect=number
            c.panel(st,lambda zh,es:es,"weigh")
            self.assertEqual(st.write.call_count,2 if ok else 0)
            if ok:
                total,portion=[call.args[1] for call in st.write.call_args_list]
                self.assertAlmostEqual(portion,total/4,delta=.01)
