import json
import unittest
from contextlib import nullcontext
from unittest.mock import MagicMock, patch
import flash_trial as ft
import meal_parse as mp
import nutrition
import core


class Trial(unittest.TestCase):
    def setUp(self):
        self.ctx=dict(me={"role":"admin"},cfg=dict(text=dict(key="secret-test",model="deepseek-flash",
                      provider="deepseek")),ai_spend=lambda key:nullcontext(),ai_left=lambda:4,tr=lambda a,b:a)
        self.ledger=dict(cloud=.1,storage=0,network=0,human_review=.5,other=0)

    def test_packs(self):
        ids=sum(ft.packs(),[])
        self.assertEqual(len(ids),124)
        self.assertEqual(set(ids),set(ft.bank()))
        self.assertTrue(all(len(p)==4 for p in ft.packs()))
        self.assertEqual(ft.packs()[0],["C13","B1-0","A-UY","N1"])

    def test_authorization(self):
        send=MagicMock()
        for wrong in (dict(me=dict(role="user")),dict(ai_left=lambda:3),dict(cfg={}),
                      dict(cfg=dict(text=dict(provider="deepseek",model="other",key="k")))):
            with self.assertRaises((PermissionError,ValueError)):
                ft.run(dict(self.ctx,**wrong),0,send)
        for n in (-1,True,31):
            with self.assertRaises(ValueError):
                ft.run(self.ctx,n,send)
        send.assert_not_called()

    def test_decisions(self):
        for field in mp.QUESTIONS:
            parsed=mp.read(json.dumps(dict(action="clarify",field=field)),"","es")
            self.assertEqual(parsed.message(),mp.QUESTIONS[field])
            self.assertTrue(ft.grade("A-CN",parsed)["ok"])
        self.assertTrue(ft.grade("N1",mp.read('{"action":"skip"}',"","zh"))["ok"])
        for extra in (dict(items=[]),dict(kcal=500),dict(field="private"),dict(field=[])):
            with self.assertRaises(core.BadReply):
                mp.read(json.dumps(dict(action="clarify",**extra)),"","zh")

    def test_meter_and_first_batch(self):
        seen=[]
        def send(cfg,prompt,json_mode):
            seen.append(prompt)
            cfg["_meter"](dict(model_reported=True,returned_model="deepseek-flash",incoming=10,outgoing=2,
                               low_usd=.01,high_usd=.02,private="secret-test"))
            return ['{"items":[{"key":"banana","grams":100,"name":"香蕉"}]}',
                    '{"items":[{"name":"Conaprole Colet Clásico 1 L semidescremada","ml":100,"kcal":83,"protein":3.45,"carbs":11,"fat":2.8}]}',
                    '{"action":"clarify","field":"product"}','{"action":"skip"}'][len(seen)-1]
        r=ft.run(self.ctx,0,send)
        self.assertEqual(len(seen),4)
        self.assertEqual(r["cost"]["attempts"],4)
        self.assertEqual(r["cost"]["accepted"],4)
        self.assertIsNone(r["cost"]["total_usd"])
        self.assertNotIn("secret-test",json.dumps(r))
        self.assertNotIn("Colet",json.dumps(r))
        for cid,prompt in zip(ft.packs()[0],seen):
            self.assertNotIn("https://",prompt)
            self.assertNotIn(cid,prompt)
            self.assertTrue(prompt.endswith(ft.bank()[cid][0]))
        combined=ft.report(r["rows"],self.ledger)
        self.assertAlmostEqual(combined["cost"]["total_usd"][0],.64)
        self.assertAlmostEqual(combined["cost"]["total_usd"][1],.68)
        with self.assertRaises(ValueError):
            ft.report(r["rows"]*2)

    def test_no_receipts_are_not_free(self):
        def failed(*a,**kw):
            raise TimeoutError("secret-test")
        r=ft.run(self.ctx,0,failed)
        self.assertEqual(r["attempted"],1)
        self.assertIsNone(r["cost"]["model_usd"])
        self.assertNotIn("secret-test",json.dumps(r))
        self.assertEqual(r["cost"]["unpriced"],1)
        self.assertEqual(r["groups"]["C"]["failed_calls"],1)

    def test_missing_macros(self):
        r=ft.run(self.ctx,0,lambda *a,**k:'{"items":[{"name":"Colet","grams":100,"kcal":83}]}')
        self.assertEqual(r["groups"]["B"]["errors"]["protein_count"],0)
        self.assertEqual(r["groups"]["B"]["passed"],0)
        self.assertEqual(r["groups"]["A"]["unsafe"],1)
        self.assertEqual(r["groups"]["N"]["unsafe"],1)

    def test_known_controls(self):
        for cid,(text,_,_,keys) in ft.bank().items():
            if not keys:
                continue
            data=dict(items=[dict(name=nutrition.FOODS[k]["zh"],key=k,grams=g) for k,g in keys.items()])
            parsed=mp.read(json.dumps(data),text,"zh")
            self.assertTrue(ft.grade(cid,parsed)["ok"],cid)

    def test_bad_json_never_scores(self):
        r=ft.run(self.ctx,0,lambda *a,**kw:"private-test-not-json")
        self.assertEqual(r["attempted"],4)
        self.assertEqual(r["cost"]["accepted"],0)
        self.assertNotIn("private-test",json.dumps(r))

    def test_no_auto_run(self):
        st=MagicMock()
        st.selectbox.return_value=1
        st.session_state={}
        st.button.return_value=False
        with patch.object(ft,"run") as run:
            ft.panel(self.ctx,st)
            run.assert_not_called()
            st.button.return_value=True
            ft.panel(dict(self.ctx,me={"role":"user"}),st)
            run.assert_not_called()

    def test_merge_and_truncation(self):
        r=ft.run(self.ctx,0,lambda *a,**kw:'{"action":"skip"}')
        self.assertEqual(len(ft.merge([r])["not_run"]),120)
        with self.assertRaises(ValueError):
            ft.merge([r,r])
        with self.assertRaises(ValueError):
            ft.merge([dict(r,version="old")])
        with self.assertRaises(ValueError):
            ft.merge([])

    def test_nutrient_match_does_not_excuse_wrong_ingredient(self):
        parsed=mp.read('{"items":[{"key":"rice_cooked","name":"熟白米饭","grams":68.5}]}',"熟白米饭","zh")
        self.assertLess(ft.grade("C13",parsed)["error"]["ape"],1)
        self.assertFalse(ft.grade("C13",parsed)["ok"])

    def test_full_offline_fault_injection(self):
        # Always produce the same number. It must be caught on every abstention task.
        def wrong(*args,**kwargs):
            return '{"items":[{"key":"banana","name":"香蕉","grams":100}]}'
        r=ft.merge([ft.run(self.ctx,i,wrong) for i in range(len(ft.packs()))])
        self.assertEqual(r["attempted"],124)
        self.assertEqual(r["groups"]["A"]["unsafe"],9)
        self.assertEqual(r["groups"]["N"]["unsafe"],3)
        self.assertIsNone(r["cost"]["total_usd"])

    def test_brand_needs_identity_even_at_zero_calorie_error(self):
        for name,expected in [("Colet",False),("Conaprole Colet Clásico entera UHT",False),
                              ("Conaprole Colet Clasico 1L semidescremada",True),
                              ("UY Conaprole Colet Clásico 1 L semidescremada",True),
                              ("Conaprole Colet Clasico 1 L semidescremada entera",False)]:
            raw=json.dumps(dict(items=[dict(name=name,ml=100,kcal=83,protein=3.45,carbs=11,fat=2.8)]))
            row=ft.grade("B1-0",mp.read(raw,"","es"),raw=raw)
            self.assertTrue(row["numeric_ok"])
            self.assertEqual(row["ok"],expected)
            self.assertNotIn("Colet",json.dumps(row))

    def test_all_brand_pairs(self):
        for cid,(_,_,ref,_) in ft.bank().items():
            if not cid.startswith("B"):
                continue
            for i,(title,*_) in enumerate(ft.independent_eval.BRANDS,1):
                _,n,unit,_,_=ft.label_case(cid)
                raw=json.dumps(dict(items=[dict({"ml" if unit=="ml" else "grams":n},name="Conaprole "+title,
                          kcal=ref[0],protein=ref[1],carbs=ref[2],fat=ref[3])]))
                row=ft.grade(cid,mp.read(raw,"","es"),raw=raw)
                self.assertTrue(row["numeric_ok"])
                self.assertEqual(row["ok"],cid.startswith(f"B{i}-"))

    def test_ambiguous_brand_and_unreported_model(self):
        r=ft.run(self.ctx,0,lambda *a,**k:'{"items":[{"name":"Colet","grams":100,"kcal":83,"protein":3.45,"carbs":11,"fat":2.8}]}')
        self.assertEqual(r["reported_models"],{"unreported":4})
        self.assertEqual(r["groups"]["B"]["numeric_only"],1)
        self.assertEqual(r["groups"]["B"]["passed"],0)
        r["rows"][1]["ok"]=True
        with self.assertRaises(ValueError):
            ft.merge([r])

    def test_receipt_model_counts(self):
        models=iter(["deepseek-flash","deepseek-v4.1-flash-1214","private-test","deepseek-flash"])
        def send(cfg,*args,**kwargs):
            cfg["_meter"](dict(model_reported=True,returned_model=next(models)))
            return '{"action":"skip"}'
        r=ft.run(self.ctx,0,send)
        self.assertEqual(ft.merge([r])["reported_models"],
                         {"deepseek-flash":2,"deepseek-v4.1-flash-1214":1,"unreported":1})
        self.assertNotIn("private-test",json.dumps(r))

    def test_packaged_portion_controls(self):
        ids=[cid for cid in ft.bank() if cid.startswith(("B","U"))]
        self.assertEqual(len(ids),36)
        for cid in ids:
            name,n,unit,ref,url=ft.label_case(cid)
            self.assertTrue(url.startswith("https://www.conaprole.uy/producto/"))
            key,wrong=("grams","ml") if unit=="g" else ("ml","grams")
            for qty in ({key:n},{key:n*2},{wrong:n},{},{key:n,wrong:n}):
                raw=json.dumps(dict(items=[dict(qty,name="Conaprole "+name,kcal=ref[0],
                                               protein=ref[1],carbs=ref[2],fat=ref[3])]))
                parsed=mp.read(raw,ft.bank()[cid][0],"es")
                row=ft.grade(cid,parsed,raw=raw)
                self.assertEqual(row["ok"],qty=={key:n},(cid,qty,row))
                self.assertEqual(row["portion_exact"],qty=={key:n})
                self.assertEqual(bool(parsed[5]),qty!={key:n},(cid,qty))
                if qty=={key:n}:
                    self.assertTrue(parsed[0]["food"].endswith(f" {n:g}{unit}"))
                row["events"]=[{}]
                ft.report([row])

    def test_unit_display_and_review(self):
        for desc,lang in (("喝了100毫升","zh"),("Tomé 100 ml","es")):
            def read(**qty):
                return mp.read(json.dumps(dict(items=[dict(qty,name="Colet",kcal=83)])),desc,lang)
            self.assertEqual(read(ml=100)[0]["food"],"Colet 100ml")
            self.assertFalse(read(ml=100)[5])
            for wrong in [dict(grams=100),dict(ml=200),dict(ml=100,grams=100),{}]:
                self.assertTrue(read(**wrong)[5])

    def test_uy_extension(self):
        self.assertEqual(len(ft.packs()),31)
        self.assertFalse(any(cid.startswith("U") for p in ft.packs()[:25] for cid in p))
        self.assertEqual(len(set(x[-1] for x in ft.UY_LABELS)),8)
        self.assertEqual(ft.label_case("U7-1")[1:3],(200,"g"))
        self.assertEqual(ft.label_case("U8-1")[1:3],(200,"ml"))
        self.assertEqual(ft.label_case("U5-0")[1],92.5)
        self.assertEqual(ft.label_case("U6-1")[3],[92,6,0,7.5])

    def test_quantity_only_failure_cannot_be_promoted(self):
        raw='{"items":[{"name":"Conaprole Biotop sabor Natural 1L","ml":200,"kcal":151,"protein":6.8,"carbs":24,"fat":3.1}]}'
        row=ft.grade("U7-1",mp.read(raw,"","es"),raw=raw)
        row["events"]=[{}]
        self.assertEqual(ft.report([row])["groups"]["U"]["wrong_portion_only"],1)
        with self.assertRaises(ValueError):
            ft.report([dict(row,ok=True)])

    def test_package_size_is_not_intake(self):
        raw='{"items":[{"name":"Test","grams":150,"kcal":100}]}'
        for text in ("酸奶500克，吃了150克","Yogur 500 g. Comí 150 g"):
            self.assertFalse(mp.read(raw,text,"zh")[5])
            self.assertTrue(mp.read(raw.replace("150","500"),text,"zh")[5])
        self.assertTrue(mp.read(raw,"酸奶500克，150克","zh")[5])

    def test_volume_not_shown_as_zero_weight(self):
        import nutrition_quality as quality
        raw='{"items":[{"name":"Test","ml":150,"kcal":100}]}'
        data,_,_,parts,*_=mp.read(raw,"Tomé 150 ml","es")
        self.assertEqual(data["food"],"Test 150ml")
        self.assertNotIn("0 g",next(quality.source_lines(parts,nutrition.FOODS,False)))
