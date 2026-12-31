"""Preview evidence is computed locally. It cannot be supplied by the caller."""
import hashlib
import tempfile
import unittest
import uuid
from pathlib import Path
from fastapi.testclient import TestClient
import agent_api as api
import nutrition_quality as q
import latam_recipes as latam


class Evidence(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        token=uuid.uuid4().hex
        grants={hashlib.sha256(token.encode()).hexdigest():
                dict(uid="demo",agent="qa",expires="2099-01-01T00:00:00+00:00",scopes=["preview"])}
        self.client=TestClient(api.make_app(api.Demo(str(Path(folder.name)/"test.db")),grants))
        self.client.headers["Authorization"]="Bearer "+token

    def call(self,path,**payload):
        r=self.client.post("/v1/"+path,json=payload)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_label_market_and_unit(self):
        lookup=lambda unit:self.call("labels/lookup",query="Conaprole 常温全脂奶",amount=300,unit=unit)
        self.assertEqual(lookup("ml")["quality"]["grade"],"A")
        self.assertIsNone(lookup("g")["quality"]["grade"])
        self.assertEqual(self.call("labels/lookup",query="FDC:175180",unit="g",amount=30)["quality"]["grade"],"B")
        self.assertIsNone(self.call("labels/lookup",query="熟鱿鱼",unit="g",amount=30)["quality"]["grade"])

    def test_no_portion_no_personal_grade(self):
        result=self.call("home-dishes/preview",dish="西红柿炒鸡蛋")
        self.assertIsNone(result["quality"]["grade"])
        self.assertNotIn("oil_comparison",result["quality"])
        self.assertIsNone(result["portion"])

    def test_template_oil_and_fraction(self):
        r=self.call("home-dishes/preview",dish="西红柿炒鸡蛋",fraction=.5)
        level=r["quality"]
        self.assertEqual(level["grade"],"D")
        self.assertIn("oil",level["defaults"])
        scenarios=level["oil_comparison"]
        self.assertAlmostEqual(scenarios[-1]["portion_kcal"]-scenarios[0]["portion_kcal"],44.2,places=1)
        self.assertEqual(scenarios[1]["portion_kcal"],r["portion"]["kcal"])

    def test_counts_are_assumptions_zero_is_confirmed(self):
        query=dict(dish="西红柿炒鸡蛋",fraction=.5,grams=dict(tomato=200,sugar=0,oil=0))
        level=self.call("home-dishes/preview",eggs=2,**query)["quality"]
        self.assertEqual(level["defaults"],["egg"])
        self.assertNotIn("oil_comparison",level)
        query["grams"]["egg"]=100
        self.assertEqual(self.call("home-dishes/preview",**query)["quality"]["grade"],"C")

    def test_eight_markets(self):
        for market,(name,*_) in latam.DISHES.items():
            data=dict(market=market,dish=name)
            r=self.call("latam/preview",**data)
            self.assertIsNone(r["quality"]["grade"])
            calc=self.call("latam/preview",**data,checked=True,fraction=.5,grams=dict.fromkeys(r["required"],30))
            self.assertEqual(calc["quality"]["grade"],"C")

    def test_partial_energy(self):
        self.assertIsNone(self.call("drinks/preview",ethanol_g=10)["quality"]["grade"])
        self.assertEqual(self.call("drinks/preview",consumed_ml=50,label_kcal_per_100ml=0)["quality"]["grade"],"C")

    def test_untrusted_input_and_mixed_meal(self):
        rice=dict(name="米饭",key="rice_cooked",grams=100)
        sweet=dict(name="小点心",grams=20,kcal=80,protein=2,carbs=9,fat=4)
        data=dict(description="米饭和小点心",items=[rice,sweet])
        r=self.call("preview",**data)
        self.assertEqual(r["quality"]["grade"],"E")
        self.assertTrue(r["review"])
        self.assertNotIn("quality",r["record"])
        self.assertEqual(self.client.post("/v1/preview",json=dict(data,quality={"grade":"A"})).status_code,422)

    def test_source_is_not_weight_certainty(self):
        self.assertEqual(q.meal_evidence(2,2,ai=True)["grade"],"D")
        self.assertEqual(q.meal_evidence(2,2)["portion_basis"],"check_amount")
        self.assertIsNone(q.meal_evidence(2,2,missing=True)["grade"])
        self.assertIn("Fuente C",q.caption(q.evidence("personal"),lambda a,b:b))
        self.assertEqual(q.label_evidence(dict(status="matched",record={"calories":5},source="user_confirmed"))["grade"],"C")

    def test_all_chinese_reference_variants(self):
        import cn_index as cn
        from collections import Counter
        grades=Counter()
        for name,variants in cn.INDEX.items():
            for variant,row in variants.items():
                query=cn.Query(dish=name,variant=variant,grams=row["grams"],oil_g=0,
                               sugar_g=0,fraction=.5,checked=True,net_oil_confirmed=True)
                result=cn.lookup(query)
                grades[q.recipe_evidence(result)["grade"]]+=1
        self.assertEqual(grades,{"C":557,None:223})
        name="鱼香肉丝"
        recipe=cn.Query(dish=name, variant=next(iter(cn.INDEX[name])), grams={"木耳":5},
                        oil_g=0,sugar_g=0,fraction=1,checked=True,net_oil_confirmed=True)
        result=q.recipe_evidence(cn.lookup(recipe))
        self.assertEqual(result["grade"],"D")
        self.assertNotIn("木耳",result["defaults"])

    def test_no_grade_for_name_only(self):
        import regional_catalog as catalog
        for market,rows in catalog.MENU.items():
            for row in rows.values():
                request=catalog.Entry(market=market,dish=row["dish"])
                result=catalog.preview(request)
                self.assertIsNone(q.recipe_evidence(result)["grade"])

    def test_regional_source_discrimination(self):
        import regional_catalog as catalog
        route="latam/catalog/preview"
        item=dict(market="UY",dish="Dulce de leche",context="chain",size_g=40,fraction=.5,checked=True)
        known=self.call(route,sku=catalog.PRODUCTS["UY","dulce de leche"][0],**item)
        self.assertEqual(known["quality"]["grade"],"A")
        entered=self.call(route,brand="Example",reference="Test",label=dict(kcal=250,protein=4,carbs=30,fat=12),**item)
        self.assertEqual(entered["quality"]["grade"],"C")
        self.assertEqual(entered["quality"]["basis"],"personal")

    def test_chain_grade_requires_serving(self):
        item=dict(market="BR",item="big-mac",confirmed=True)
        self.assertIsNone(self.call("latam/brand/preview",grams=50,**item)["quality"]["grade"])
        self.assertEqual(self.call("latam/brand/preview",units=.5,**item)["quality"]["grade"],"A")

    def test_followup_preserves_preview_gates(self):
        for path,args,expected in [
            ("home-dishes/preview",dict(dish="番茄炒蛋"),"fraction"),
            ("home-dishes/reference",dict(dish="鱼香肉丝"),"variant"),
            ("latam/catalog/preview",dict(market="CO",dish="Arepa con queso"),"fraction"),
            ("latam/preview",dict(market="VE",dish="Arepa con queso"),"dish")]:
            result=self.call(path,**args)
            self.assertEqual(result["next_question"]["field"],expected)
            self.assertIsNone(result.get("portion"))
            self.assertIsNone(result["quality"]["grade"])
        r=self.call("home-dishes/preview",dish="番茄炒蛋",fraction=.5,eggs=3)
        self.assertEqual(r["next_question"]["ingredient"],"oil")
        self.assertEqual(r["quality"]["grade"],"D")
