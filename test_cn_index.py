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
        self.assertEqual((len(c.INDEX),len(available),counts),(541,362,[223,557]))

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
