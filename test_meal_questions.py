import unittest
from unittest.mock import MagicMock
import cn_index as cn
import home_dish as home
import latam_recipes as latin
import regional_catalog as regional
from cooking import Label100
import meal_questions as mq


class Questions(unittest.TestCase):
    def tomato(self,**values):
        return home.preview(home.Dish(dish="番茄炒蛋",**values))

    def test_incremental_and_stop(self):
        self.assertEqual(self.tomato()["next_question"]["field"],"fraction")
        opts=dict(fraction=.5)
        egg=self.tomato(**opts)["next_question"]
        self.assertEqual(egg["field"],"eggs")
        self.assertAlmostEqual(egg["scenario"]["portion_delta_kcal"],35.75)
        opts.update(eggs=3)
        oil=self.tomato(**opts)["next_question"]
        self.assertEqual(oil["ingredient"],"oil")
        self.assertAlmostEqual(oil["scenario"]["portion_delta_kcal"],22.1)
        opts.update(oil_steps=(6,4))
        result=self.tomato(**opts)
        self.assertIsNone(result["next_question"])
        self.assertEqual(result["basis"]["tomato"],"template")
        self.assertIn("sugar",result["ingredients"])
        self.assertEqual(result["ingredients"]["sugar"],3)
        self.assertEqual(result["portion"]["kcal"],175.26)
        no_sugar=self.tomato(**opts,grams={"sugar":0})
        self.assertEqual(no_sugar["portion"]["kcal"],169.45)
        self.assertEqual(no_sugar["basis"]["sugar"],"input")
        self.assertEqual(self.tomato(**dict(opts,fraction=1))["next_question"]["ingredient"],"sugar")

    def test_explicit_zero_and_split(self):
        values=dict(fraction=1,grams=dict(egg=100,sugar=0,tomato=200))
        self.assertEqual(self.tomato(**values)["next_question"]["ingredient"],"oil")
        self.assertIsNone(self.tomato(**values,oil_steps=(0,0))["next_question"])
        values["grams"]["oil"]=0
        self.assertEqual(self.tomato(**values)["portion"]["kcal"],179)
        self.assertIsNone(self.tomato(**values)["next_question"])

    def test_mandatory_oil_not_suppressed(self):
        for key in home.BASE.keys()-home.LEGACY:
            r=home.preview(home.Dish(dish=home.MENU[key][0],fraction=.01))
            self.assertEqual(r["next_question"]["reason"],"required_oil")
            self.assertEqual(r["next_question"]["ingredient"],"oil")

    def test_all_chinese_variants(self):
        for name,variants in cn.INDEX.items():
            self.assertEqual(cn.lookup(cn.Query(dish=name))["next_question"]["field"],"variant")
            for variant,row in variants.items():
                req=cn.Query(dish=name,variant=variant,grams=row["grams"],oil_g=0,sugar_g=0,
                             fraction=.5,net_oil_confirmed=True,checked=True)
                r=cn.lookup(req)
                if row["missing"]:
                    self.assertEqual(r["next_question"]["field"],"labels")
                    self.assertNotIn("portion",r)
                else:
                    self.assertIsNone(r["next_question"])
                    self.assertIn("portion",r)

    def test_fry_confirmation(self):
        dish="干煸豆角"
        q=cn.Query(dish=dish,variant=next(iter(cn.INDEX[dish])),fraction=.1,
                   sugar_g=0,oil_g=0,checked=True)
        r=cn.lookup(q)
        self.assertEqual(r["next_question"]["field"],"net_oil_confirmed")
        self.assertNotIn("portion",r)
        q.net_oil_confirmed=True
        self.assertIsNone(cn.lookup(q)["next_question"])

    def test_market_identity(self):
        for m,rows in regional.MENU.items():
            for row in rows.values():
                query=regional.Entry(market=m,dish=row["dish"])
                r=regional.preview(query)
                self.assertEqual(r["next_question"]["field"],"fraction")
                self.assertNotIn("portion",r)
                query.fraction=.5
                hint=regional.preview(query)["next_question"]
                self.assertEqual(hint["field"],"grams")
                self.assertTrue(hint["text"]["es"])
                self.assertIsNone(hint["scenario"])
        self.assertEqual(regional.preview(regional.Entry(market="VE",dish="unknown"))["next_question"]["field"],"dish")

    def test_incremental_regional(self):
        for m,(name,*_) in latin.DISHES.items():
            req=latin.Request(market=m,dish=name,fraction=.5)
            seen=set()
            for _ in range(20):
                r=latin.preview(req)
                hint=r["next_question"]
                self.assertNotIn("portion",r)
                if hint["field"]=="checked":
                    break
                x=hint["ingredient"]
                self.assertNotIn(x,seen)
                seen.add(x)
                req.grams[x]=0 if x in ("oil","sugar","fry") else 40
            self.assertEqual(seen,set(r["required"]))
            req.checked=True
            self.assertIsNone(latin.preview(req)["next_question"])

    def test_restaurant_and_chain(self):
        req=regional.Entry(market="UY",dish="Dulce de leche",context="chain")
        for field,value in [("brand","Test"),("reference","Test only"),
                            ("label",Label100(kcal=200,protein=10,carbs=22,fat=8)),
                            ("size_g",100),("fraction",.5),("checked",True)]:
            result=regional.preview(req)
            self.assertEqual(result["next_question"]["field"],field)
            self.assertNotIn("portion",result)
            setattr(req,field,value)
        self.assertIsNone(regional.preview(req)["next_question"])

    def test_one_prompt_and_scenario(self):
        st=MagicMock()
        mq.show(st,lambda zh,es:es,self.tomato(fraction=.5)["next_question"])
        st.info.assert_called_once()
        self.assertIn("huevos",st.info.call_args.args[0])
        self.assertIn("35.75",st.caption.call_args.args[0])
        mq.show(st,lambda zh,es:zh,None)
        st.info.assert_called_once()
