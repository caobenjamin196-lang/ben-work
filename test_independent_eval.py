import json
import unittest
import independent_eval as ev
import usda_catalog as u
from agent_api import LabelQuery, lookup_label


class Independent(unittest.TestCase):
    def test_prompt_isolation(self):
        rows = list(ev.inputs())
        self.assertEqual(len({r["id"] for r in rows}),77)
        self.assertTrue(all(set(r)=={"id","text","amount","unit"} for r in rows))
        self.assertNotIn("https://",json.dumps(rows))
        self.assertTrue(all(c[7].startswith("https://") for c in ev.cases() if not c[0].startswith("A-")))

    def test_portions(self):
        rows = {c[0]:c for c in ev.cases()}
        self.assertEqual(rows["B1-0"][2:4],(100,83))
        self.assertEqual(rows["B2-1"][2:4],(250,209))
        self.assertEqual(rows["B3-2"][2:4],(165,210))
        self.assertEqual(rows["M1"][3],155)
        self.assertEqual(rows["M2"][3],102.5)

    def test_missing_is_not_a_pass(self):
        r=ev.evaluate([dict(id="A-UY",action="clarify",kcal=0),
                       dict(id="A-CN",action="clarify"),
                       dict(id="S01-zh",action="estimate",kcal=100,protein=False)])
        self.assertEqual(r["clarification"],dict(total=9,correct=1,unsafe_numeric=1,missing=7))
        self.assertEqual(r["metrics"]["S"]["missing_energy"],47)
        self.assertEqual(r["metrics"]["S"]["complete"],0)
        self.assertEqual(r["metrics"]["B"]["kcal_mae"],None)
        for batch in [[dict(id="A-UY")]*2,[dict(id="private")]]:
            with self.assertRaises(ValueError):
                ev.evaluate(batch)

    def test_retry_receipts(self):
        events=[dict(id=r["id"],provider="deepseek",model="deepseek-flash",low_usd=.01,high_usd=.02)
                for r in ev.inputs()]
        ledger=dict(cloud=0,storage=0,network=0,human_review=.1,other=0)
        with self.assertRaises(ValueError):
            ev.budgeted([],events[:-1],ledger)
        events.append(events[0].copy())
        out=ev.budgeted([dict(id="A-CN",action="clarify")],events,ledger)["cost"]
        self.assertEqual(out["attempts"],78)
        self.assertAlmostEqual(out["per_complete_usd"][0],.88)
        events[-1].pop("low_usd")
        self.assertIsNone(ev.budgeted([],events,ledger)["cost"]["total_usd"])

    def test_cooking_state(self):
        for text in ev.CONFLICTS:
            with self.subTest(text=text):
                self.assertFalse(u.search(text))
                r=lookup_label(None,None,LabelQuery(query=text,unit="g",amount=84))
                self.assertEqual(r.get("reason"),"confirm_seafood_preparation")
        for text,fid in [("咸鳕鱼","174190"),("bacalao fresco cocido","171956"),
                         ("炸鱿鱼","171982"),("生鱿鱼","174223"),("熟龙虾","174209")]:
            self.assertEqual(u.search(text,1)[0]["query"],"FDC:"+fid)

    def test_comparator_denominator(self):
        result=ev.lookup()
        self.assertEqual(result["reference_only"]["attempted"],16)
        self.assertEqual(result["top1_exact"],48)
        self.assertEqual(result["explicit_clarifications"],12)

    def test_replay_does_not_send_answers(self):
        prompts=[]
        def send(prompt):
            prompts.append(prompt)
            if len(prompts)==1:
                raise TimeoutError("do not echo")
            return {"action":"clarify"},dict(low_usd=.01,high_usd=.02)
        result=ev.replay_flash(send,{})
        self.assertEqual(len(prompts),77)
        for token in ['"id"', 'https://', '174205', '"kcal":']:
            self.assertNotIn(token, ''.join(prompts))
        self.assertEqual(result["cost"]["unpriced"],1)
        self.assertIsNone(result["cost"]["total_usd"])
        self.assertNotIn("do not echo",json.dumps(result))
