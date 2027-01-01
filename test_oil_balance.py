import unittest
from unittest.mock import MagicMock
from cooking import OilBalance, oil_panel
import home_dish as home
import cn_index as cn
import portion_memory as pm


class OilTests(unittest.TestCase):
    def setUp(self):
        self.b = OilBalance(additions_g=[6,0,4], recovered_g=3)
        self.dish = "西红柿炒鸡蛋"

    def test_limits(self):
        for steps,left in [([],0),([1]*7,0),([True],0),([-1],0),([1],2),
                           ([1],-1),([301],0),([float("nan")],0),([1],False)]:
            with self.assertRaises(ValueError):
                OilBalance(additions_g=steps,recovered_g=left)
        self.assertEqual(OilBalance(additions_g=[.1,.2],recovered_g=.3).net,0)
        self.assertEqual(OilBalance(additions_g=[500],recovered_g=490).net,10)

    def test_home_and_memory(self):
        req=home.Dish(dish=self.dish,oil_balance=self.b,fraction=.5)
        r=home.preview(req)
        self.assertEqual(r["ingredients"]["oil"],7)
        self.assertFalse(r["oil_unconfirmed"])
        row=pm.recipe_entry(home.TOMATO,req)
        self.assertEqual(row["grams"],{"oil":7})
        self.assertIsNone(row["oil_steps"])
        restored=home.Dish(dish=self.dish,grams=row["grams"],fraction=.5)
        self.assertEqual(home.preview(restored)["portion"],r["portion"])
        base=home.preview(home.Dish(dish=self.dish,grams={"oil":0},fraction=.5))
        self.assertAlmostEqual(r["portion"]["kcal"]-base["portion"]["kcal"],30.94,delta=.011)
        self.assertAlmostEqual(r["portion"]["fat"]-base["portion"]["fat"],3.5,delta=.011)

    def test_frying(self):
        name="干煸豆角"
        q=cn.Query(dish=name,variant=next(iter(cn.INDEX[name])),checked=True,
                   oil_balance=self.b,sugar_g=0,fraction=.25)
        self.assertEqual(cn.lookup(q)["next_question"]["field"],"net_oil_confirmed")
        q.net_oil_confirmed=True
        r=cn.lookup(q)
        self.assertEqual(r["oil_g"],7)
        self.assertIsNone(q.oil_g)
        direct=q.model_copy(update={"oil_balance":None,"oil_g":7})
        self.assertEqual(r["portion"],cn.lookup(direct)["portion"])

    def test_no_double_count(self):
        for kw in ({"grams":{"oil":0}},{"oil_steps":(6,4)}):
            with self.assertRaises(ValueError):
                home.Dish(dish=self.dish,oil_balance=self.b,**kw)
        with self.assertRaises(ValueError):
            cn.Query(dish=self.dish,oil_g=7,oil_balance=self.b)

    def test_incomplete(self):
        for values in ([2,6,4,None],[2,6,None,0],[2,6,4,11]):
            st=MagicMock()
            st.number_input.side_effect=values
            self.assertIsNone(oil_panel(st,lambda a,b:a,"x"))

    def test_panels(self):
        for guide in (True,False):
            st=MagicMock()
            st.toggle.side_effect=lambda *a,key:key.endswith("balance")
            st.checkbox.side_effect=lambda *a,key,**kw:not key.endswith(("use","net"))
            st.selectbox.side_effect=([self.dish,next(iter(cn.INDEX[self.dish])),None]
                                      if guide else [home.TOMATO])
            def amount(*args,key,**kw):
                for suffix,value in [("balance_times",2),("balance_0",6),("balance_1",4),
                                     ("balance_left2",3),("pct",50),("sugar",0)]:
                    if key.endswith(suffix):
                        return value
                self.assertFalse(key.endswith("oil"))
            st.number_input.side_effect=amount
            if guide:
                cn.panel(st,lambda a,b:b,"guide")
                self.assertEqual(st.write.call_count,2)
            else:
                out=home.panel(st,lambda a,b:a,"home")
                self.assertEqual(out["oil_balance"]["retained_g"],7)
