import unittest
import json
from unittest.mock import MagicMock
import run_cost as rc

ZERO={k:0 for k in rc.CATEGORIES}


class Measure(unittest.TestCase):
    def setUp(self):
        self.batch=rc.new()
        self.ss={rc.SLOT:self.batch}
        self.ctx={"me":{"role":"admin"}}

    def request(self,n=1,images=0,status="draft"):
        row=rc.begin(self.ss,self.ctx,[b"private image"]*images)
        for _ in range(n):
            rc.measured({},row)["_meter"](dict(low_usd=.01,high_usd=.03,private="private text"))
        if status=="draft":
            rc.draft(self.ss,self.ctx,row)
        else:
            row["status"]=status
        return row

    def confirm(self,edited=False,manual=False):
        rc.confirmed(self.ss,self.ctx,from_draft=not manual,edited=edited)

    def report(self,ledger=ZERO,invoice=None):
        return rc.summarize(self.batch["rows"],ledger,invoice)

    def test_off_and_role(self):
        self.assertIsNone(rc.begin({},self.ctx,[]))
        self.assertIsNone(rc.begin(self.ss,{"me":{"role":"user"}},[]))
        self.batch["active"]=False
        self.assertIsNone(rc.begin(self.ss,self.ctx,[]))
        cfg={}
        self.assertIs(rc.measured(cfg,None),cfg)
        self.assertFalse(self.batch["rows"])

    def test_cost_includes_every_attempt(self):
        self.request(n=2,images=2)
        self.confirm()
        self.confirm()
        self.request(status="failed")
        self.request(status="skip")
        self.request(status="clarify")
        self.request()
        self.confirm(edited=True)
        self.request()
        out=self.report(dict(ZERO,cloud=.1,human_review=.2,image_processing=.03))
        self.assertEqual((out["requests"],out["attempts"],out["retries"]),(6,7,1))
        self.assertEqual((out["confirmed"],out["edited"],out["draft"]),(2,1,1))
        self.assertEqual(out["image_submissions"],4)
        self.assertEqual(out["total_usd"],[.4,.54])
        self.assertEqual(out["per_save_usd"],[.2,.27])
        self.assertEqual(out["channels"]["photo"]["confirmed"],1)
        self.assertEqual(out["channels"]["text"]["confirmed"],1)
        self.assertNotIn("private",json.dumps(self.batch))

    def test_manual_unrelated(self):
        self.request()
        self.confirm(manual=True)
        self.confirm()
        self.assertEqual(self.report()["confirmed"],0)
        self.assertIsNone(self.report()["per_save_usd"])

    def test_replacement_and_clarification(self):
        self.request()
        self.request(images=1)
        self.request(status="clarify")
        self.confirm()
        self.assertEqual(self.report()["channels"]["photo"]["confirmed"],1)
        self.assertEqual(self.report()["channels"]["text"]["confirmed"],0)
        self.assertEqual(self.report()["draft"],1)

    def test_unknown_invoice_override(self):
        self.request()
        self.confirm()
        row=self.request(n=0,status="failed")
        rc.measured({},row)
        self.assertEqual(self.report()["unpriced"],1)
        self.assertIsNone(self.report()["total_usd"])
        self.assertEqual(self.report()["priced_subset_usd"],[.01,.03])
        self.assertEqual(self.report(dict(ZERO,network=.03),.25)["per_save_usd"],[.28,.28])
        self.assertIsNone(self.report({},.25)["per_save_usd"])

    def test_zero_and_empty(self):
        self.assertIsNone(self.report()["model_usd"])
        self.assertIsNone(self.report()["per_attempt_usd"])
        self.request()
        self.confirm()
        self.assertEqual(self.report(invoice=0)["per_save_usd"],[0.,0.])
        self.assertIsNone(self.report(dict(ZERO,storage=None))["total_usd"])

    def test_validation(self):
        self.request()
        for x in (True,"0",float("nan"),float("inf"),-1):
            with self.assertRaises(ValueError):
                self.report(dict(ZERO,other=x))
            with self.assertRaises(ValueError):
                self.report(invoice=x)
        with self.assertRaises(ValueError):
            self.report(dict(ZERO,model=3))

    def test_existing_meter(self):
        events=[]
        row=self.request(n=0,status="failed")
        def meter(e):
            events.append(e)
            e["unsynced"]=True
        event=dict(low_usd=.5,high_usd=.25)
        rc.measured({"_meter":meter},row)["_meter"](event)
        self.assertEqual(events,[event])
        self.assertEqual(self.report()["unsynced"],1)
        self.assertIsNone(self.report()["model_usd"])

    def test_frozen_batch(self):
        self.request()
        self.batch["active"]=False
        self.confirm()
        self.assertEqual(self.report()["confirmed"],0)
        self.ss[rc.SLOT]=rc.new()
        self.confirm()
        self.assertEqual(self.ss[rc.SLOT]["rows"],[])

    def test_export_no_identity(self):
        self.request()
        self.confirm()
        self.batch["active"]=False
        st=MagicMock()
        st.session_state=self.ss
        st.number_input.return_value=0.
        st.button.return_value=False
        rc.panel(dict(self.ctx,tr=lambda a,b:a),st)
        raw=st.download_button.call_args.args[1]
        self.assertNotIn(self.batch["cycle"],raw)
        self.assertNotIn("private",raw)
        self.assertEqual(json.loads(raw)["confirmed"],1)
