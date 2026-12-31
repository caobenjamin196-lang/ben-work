import unittest
from unittest.mock import patch
import json
import flash_eval as ev
import label_photos as photos
from label_eval import costs

BUDGET=dict(cloud=.1,storage=.1,network=0,human_review=.3,other=0)
EVENT=dict(low_usd=.01,high_usd=.02,returned_model="deepseek-flash")
CHANNEL=dict(provider="deepseek",model="deepseek-flash",key="private-test-value")


class Calibration(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(len({x[0] for x in ev.CASES}),15)
        for c in ev.CASES:
            self.assertTrue(c[-1].startswith("https://"))
            self.assertNotIn(c[-1],ev.prompt(c))
            self.assertEqual(ev.score(c,dict(zip(ev.FIELDS,c[3:7])))["ape"],0)

    def test_missing_fields(self):
        scores=[ev.score(ev.CASES[0],answer) for answer in
                (None,{"kcal":True},{"kcal":float("nan")},{"kcal":143},{"kcal":117})]
        s=ev.summary(scores)
        self.assertEqual((s["attempted"],s["complete"],s["kcal_count"]),(5,0,2))
        self.assertEqual((s["mape_pct"],s["kcal_mae"],s["fat_mae"]),(10,13,None))

    def test_failed_requests_and_privacy(self):
        def send(cfg,prompt,json_mode):
            if "Panceta" in prompt:
                raise TimeoutError("private-test-value")
            cfg["_meter"](EVENT)
            return "invalid" if "Salame" in prompt else '{"kcal":169,"protein":11,"carbs":14,"fat":7.7}'
        result=ev.evaluate("brand",CHANNEL,BUDGET,send)
        self.assertEqual(result["metrics"]["complete"],1)
        self.assertEqual(result["cost"]["attempts"],3)
        self.assertEqual(result["cost"]["unpriced"],1)
        self.assertIsNone(result["cost"]["total_usd"])
        self.assertNotIn("private-test-value",json.dumps(result))

    def test_costs(self):
        c=costs([EVENT,EVENT],BUDGET,accepted=1)
        self.assertEqual(c["per_complete_usd"],[.52,.54])
        self.assertIsNone(costs([EVENT],BUDGET,accepted=0)["per_complete_usd"])
        self.assertIsNone(costs([EVENT],dict(BUDGET,cloud=None))["total_usd"])
        for v in (-1,True,float("nan"),float("inf"),.03):
            with self.assertRaises(ValueError):
                costs([dict(EVENT,low_usd=v)],BUDGET)

    def test_unreadable_and_mixed_photos(self):
        self.assertIsNone(photos.which("china_010.jpg"))
        self.assertFalse(photos.score("china_01",dict(energy_unit=[]))["ok"])
        self.assertEqual(photos.totals([],["china_01"])["photos"],1)
        r=photos.score("china_01",dict(base=100,unit="g",energy=2139,energy_unit="kJ",protein=9.7,carbs=57.4,fat=26.1))
        s=photos.totals([r],["china_02"])
        self.assertEqual((s["photos"],s["perfect"],s["fields"],s["right"],s["failed"]),(2,1,10,5,1))

    def test_frozen_foods(self):
        b=ev.baseline()
        self.assertEqual(b["metrics"]["kcal_count"],12)
        self.assertEqual(len({r["fdc"] for r in b["scores"]}),12)
        self.assertAlmostEqual(b["scores"][0]["kcal_error"],52*2.42-130)

    def test_dish_layout(self):
        from food_markets import MARKETS
        samples=ev.Path(ev.__file__).with_name("eval_dishes.txt").read_text(encoding="utf8").splitlines()
        self.assertEqual({s[:2] for s in samples},set(MARKETS))
        self.assertEqual(len(samples),9)
        for s in samples:
            names=s[3:].split("|")
            self.assertEqual(len(set(names)),60)
            self.assertTrue(all(x.strip() for x in names))

    def test_injected_errors(self):
        rows=ev.replay_photos()
        self.assertEqual(rows["control"]["perfect"],20)
        for key in ("swap_unit","energy_x10","fat_plus_one","omit_protein"):
            self.assertEqual(rows[key]["perfect"],0)
        self.assertEqual(rows["omit_protein"]["missing"],20)

    def test_panel_all_failed(self):
        from unittest.mock import MagicMock
        from contextlib import nullcontext
        st=MagicMock()
        class State(dict):
            __setattr__=dict.__setitem__
        st.session_state=State()
        image=MagicMock()
        image.name="china_01.jpg"
        st.file_uploader.return_value=[image]
        ctx=dict(me={"role":"admin"},tr=lambda zh,es:zh,ai_left=lambda:1,ai_spend=lambda k:nullcontext(),
                 cfg=dict(vision=CHANNEL))
        with patch("personal_foods.jpeg",return_value=b"dummy"),patch("core.ask",side_effect=TimeoutError):
            photos.panel(ctx,st)
        st.success.assert_not_called()
        st.warning.assert_called()
        self.assertIn("0/1",st.write.call_args.args[0])
        self.assertEqual(st.session_state["real_labels_result"][2]["unpriced"],1)

class MissingWarningTest(unittest.TestCase):
    def test_unwarned_omission_counts_as_silent(self):
        with patch.object(photos.pf, "checked", return_value=({}, [])), patch.object(photos.pf, "label_conflicts", return_value=[]):
            self.assertEqual(ev.replay_photos()["omit_protein"]["silent"], 20)
