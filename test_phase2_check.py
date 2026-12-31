"""No real photographs, model calls, database or external barcode service."""
import json
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import MagicMock,patch
import barcode_preview as off
import label_photos as labels
import personal_foods as pf
import plate_trial as plate
from food_markets import MARKETS,restrict
from test_markets import SAMPLES


def scan(key):
    base,unit,kcal,kj,p,c,f=labels.ANSWERS[key][0]
    energy,eu=(kcal,"kcal") if kcal is not None else (kj,"kJ")
    return dict(name="example",base=base,unit=unit,energy=energy,energy_unit=eu,
                protein=p,carbs=c,fat=f,basis_text=f"{base} {unit}",energy_text=f"{energy} {eu}",
                **{k+"_text":f"{v} g" if v is not None else None
                   for k,v in (("protein",p),("carbs",c),("fat",f))})


class PhaseTwo(TestCase):
    def test_independent_text_readout(self):
        counts=dict.fromkeys(labels.NAMES,0)
        for key in labels.ANSWERS:
            raw=scan(key)
            self.assertTrue(labels.score(key,raw)["ok"])
            for field in labels.NAMES:
                if raw[field] is None:
                    continue
                result=labels.score(key,dict(raw,**{field:raw[field]+1}))
                self.assertFalse(result["ok"])
                self.assertFalse(result["silent"])
                counts[field]+=1
        self.assertEqual(counts["energy"],20)
        self.assertGreaterEqual(min(counts.values()),18)
        self.assertEqual(len(pf.missing_transcript({})),5)
        raw=scan("china_01")
        raw["protein_text"]="9,7 g"
        product,_=pf.checked(raw)
        self.assertEqual(pf.label_conflicts(product,raw),[])
        self.assertEqual(pf.label_conflicts(product,dict(raw,carbs_text="58 g")),["carbs_text"])
        self.assertTrue(set(product).isdisjoint(pf.TRANSCRIPT))

    def test_label_merge(self):
        key="china_01"
        doc=dict(version=labels.VERSION,rows={key:dict(events=[{}],result=labels.score(key,scan(key)))})
        failed=dict(version=labels.VERSION,rows={"uruguay_01":dict(events=[{}],result=None),
                                                "china_02":dict(events=[],result=None)})
        r=labels.merge([doc,failed])
        self.assertEqual(r["totals"]["photos"],2)
        self.assertEqual(r["totals"]["not_sent"],1)
        self.assertEqual(r["totals"]["fields"],10)
        self.assertEqual(r["markets"]["uruguay"]["failed"],1)
        self.assertEqual(len(r["outstanding"]),19)
        self.assertIsNone(r["cost"]["model_usd"])
        for bad in [doc,dict(doc,version="old"),dict(doc,rows={"other":{}})]:
            with self.assertRaises(ValueError):
                labels.merge([doc,bad])
        doc["rows"][key]["result"]["ok"]=False
        with self.assertRaises(ValueError):
            labels.merge([doc])

    def test_label_panel_isolation(self):
        class State(dict):
            __setattr__=dict.__setitem__
        st=MagicMock()
        st.session_state=State()
        ctx=dict(me=dict(role="user"),tr=lambda a,b:a,ai_left=lambda:4,
                 ai_spend=lambda k:nullcontext(),cfg=dict(vision=dict(provider="deepseek",key="private-secret")))
        labels.panel(ctx,st)
        st.file_uploader.assert_not_called()
        ctx["me"]["role"]="admin"
        images=[MagicMock(),MagicMock()]
        for i,image in enumerate(images,1):
            image.name=f"china_0{i}_private.jpg"
        st.file_uploader.return_value=images
        with patch("personal_foods.jpeg",return_value=b"same"),patch("core.ask") as ask:
            labels.panel(ctx,st)
            ask.assert_not_called()
            st.file_uploader.return_value=images[:1]
            ask.return_value=json.dumps(scan("china_01"))
            labels.panel(ctx,st)
        doc=st.session_state["label_export_v2"]
        self.assertEqual(labels.merge([doc])["totals"]["perfect"],1)
        for private in ("private","example","same","2139","jpg"):
            self.assertNotIn(private,json.dumps(doc))

    def test_nine_market_barcodes(self):
        for m,code,_ in SAMPLES:
            prod=dict(product_name="fixture",code=code,product_quantity_unit="g",nutrition_data_per="100g",
                      countries_tags=[MARKETS[m][2]],nutriments={"energy-kcal_100g":100,"proteins_100g":5,
                      "carbohydrates_100g":20,"fat_100g":0})
            def check(**args):
                return restrict(off.parse({"product":dict(prod,**args)},code),m)
            self.assertEqual(check()["status"],"preview")
            self.assertEqual(check(product_quantity_unit="l",nutrition_data_per="100ml")["unit"],"ml")
            for change,status in [({"code":"wrong"},"unverified"),({"countries_tags":[]},"check_market"),
                                  ({"product_quantity_unit":"ml"},"check_package"),
                                  ({"nutrition_data_per":"100ml"},"check_package"),
                                  ({"nutrition_data_per":"serving"},"check_package")]:
                item=check(**change)
                self.assertEqual(item["status"],status)
                self.assertNotIn("values",item)
            self.assertEqual(off.parse({"status":0},code)["status"],"not_found")

    def test_agent_wrong_unit(self):
        from agent_api import lookup_label, LabelQuery
        code=SAMPLES[0][1]
        with patch.object(off,"fetch",return_value=dict(status="preview",code=code,unit="ml",
                                                        values=[100,5,20,0],base=100)):
            result=lookup_label(None,"demo",LabelQuery(query=code,external=True,unit="g",amount=20))
        self.assertEqual(result["status"],"unit_mismatch")
        self.assertTrue({"base","values","portion"}.isdisjoint(result))

    def test_weight_pair_denominator(self):
        ref=plate.reference(100,100)
        def arm(qty):
            raw=json.dumps({"items":[dict(name="test",kcal=100,**qty)]})
            return dict(plate.grade(raw,"","zh",ref),events=[{}])
        def pair(qty):
            return dict(version=plate.VERSION,arms=dict(photo=arm(qty),weighed=arm(dict(grams=100))))
        s=plate.summarize([pair(dict(ml=100)),pair(dict(grams=70))])
        self.assertEqual((s["paired"],s["weight_pairs"],s["weight_mae_reduction_g"]),(2,1,30))
        self.assertEqual(s["arms"]["photo"]["within_10_without_weight"],1)
        self.assertIsNone(plate.summarize([pair({})])["weight_mae_reduction_g"])

    def test_offline_barcode_transport(self):
        from urllib.error import HTTPError
        for m,code,_ in SAMPLES:
            for error,expected in ((TimeoutError(),"unavailable"),(HTTPError("",429,"",{},None),"rate_limit"),
                                   (HTTPError("",404,"",{},None),"not_found"),(HTTPError("",503,"",{},None),"unavailable")):
                with patch.object(off,"_after",0),patch("urllib.request.build_opener") as build:
                    build.return_value.open.side_effect=error
                    item=restrict(off.fetch(code),m)
                    self.assertEqual(item,{"status":expected})

    def test_transcript_same_error_still_requires_user_review(self):
        sample=scan("china_01")
        bad=dict(sample,fat=28.1,fat_text="28.1 g")
        self.assertTrue(labels.score("china_01",bad)["silent"])
        self.assertFalse(labels.score("china_01",dict(bad,fat_text="26.1 g"))["silent"])
