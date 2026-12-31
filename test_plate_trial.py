import io
import json
import unittest
from contextlib import nullcontext
from unittest.mock import MagicMock,patch

import plate_trial as p


def answer(g):
    return json.dumps(dict(items=[dict(name="香蕉",grams=g,key="banana")]))


class Plate(unittest.TestCase):
    def setUp(self):
        self.ctx=dict(me={"role":"admin"},cfg={"vision":dict(provider="deepseek",model="deepseek-flash",key="test-secret")},
                      ai_spend=lambda key:nullcontext(),ai_left=lambda:2,tr=lambda a,b:a)
        self.ref=p.reference(100.,89.,1.1,22.8,.3)
        self.calls=[]
        self.photo=b"test-only-placeholder"

    def send(self,cfg,prompt,images,json_mode):
        self.calls.append((prompt,images))
        cfg["_meter"](dict(model_reported=True,returned_model="deepseek-flash",low_usd=.01,high_usd=.02,
                           extra="private"))
        return answer(80 if len(self.calls)%2 else 100)

    def trial(self):
        return p.run(self.ctx,self.photo,self.ref,"zh",self.send)

    def test_paired(self):
        r=self.trial()
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[0][1],self.calls[1][1])
        prompts=[x[0].split("用户描述：")[-1] for x in self.calls]
        self.assertNotIn("100",prompts[0])
        self.assertIn("100",prompts[1])
        self.assertNotIn("89",str(prompts))
        self.assertNotIn("22.8",str(prompts))
        for word in ("test-secret","private","test-only-placeholder","香蕉"):
            self.assertNotIn(word,json.dumps(r,ensure_ascii=False))
        s=p.summarize([r])
        self.assertEqual(s["improvement_pp"],20)
        self.assertEqual(s["arms"]["photo"]["grams_mae"],20)
        self.assertEqual(s["arms"]["weighed"]["kcal_mae"],0)
        self.assertEqual(s["cost"]["attempts"],2)
        self.assertIsNone(s["cost"]["total_usd"])
        self.assertEqual(p.summarize([r],dict(cloud=0,network=0,storage=0,human_review=0,other=0))["cost"]["total_usd"],[.02,.04])

    def test_missing_is_not_zero(self):
        ref=p.reference(100,200,10,10,5)
        r=p.grade('{"items":[{"name":"x","kcal":200}]}',"","zh",ref)
        self.assertEqual(r["errors"],{"kcal":0.})

    def test_partial(self):
        raw='{"items":[{"name":"banana","key":"banana","grams":50},{"name":"x"}]}'
        self.assertEqual(p.grade(raw,"","es",self.ref)["action"],"partial")

    def test_timeout_stops_and_keeps_receipt(self):
        send=MagicMock(side_effect=TimeoutError("secret"))
        r=p.run(self.ctx,self.photo,self.ref,"es",send)
        send.assert_called_once()
        s=p.summarize([r])
        self.assertEqual(s["arms"]["photo"]["failed"],1)
        self.assertEqual(s["arms"]["weighed"]["not_run"],1)
        self.assertEqual(s["paired"],0)
        self.assertIsNone(s["improvement_pp"])
        self.assertIsNone(s["cost"]["model_usd"])
        self.assertNotIn("secret",str(r))

    def test_no_estimate(self):
        send=MagicMock(side_effect=['{"action":"clarify","field":"weight"}',answer(100)])
        r=p.run(self.ctx,self.photo,self.ref,"es",send)
        s=p.summarize([r])
        self.assertEqual(s["arms"]["photo"]["clarify"],1)
        self.assertEqual(s["arms"]["weighed"]["within_10"],1)
        self.assertEqual(s["paired"],0)
        self.assertEqual(s["cost"]["unpriced"],2)

    def test_access(self):
        for context in (dict(me=dict(role="user")),dict(ai_left=lambda:1),dict(cfg={}),
                        dict(cfg=dict(vision=dict(provider="other",model="deepseek-flash",key="abc")))):
            with self.assertRaises((ValueError,PermissionError)):
                p.run(dict(self.ctx,**context),self.photo,self.ref,"zh",self.send)
        self.assertFalse(self.calls)

    def test_bad_reference(self):
        for args in ((True,2),(0,100),(1,None),(10,100,20),(10,float("nan")),(3001,100)):
            with self.assertRaises(ValueError):
                p.reference(*args)

    def test_denominators(self):
        rows=[]
        for i in range(20):
            raw=[answer(80),answer(100)] if i<10 else [answer(100),answer(80)] if i<15 else ["invalid",answer(100)]
            rows.append(p.run(self.ctx,self.photo,self.ref,"es",MagicMock(side_effect=raw)))
        s=p.summarize(rows)
        self.assertEqual((s["paired"],s["improved"],s["worse"]),(15,10,5))
        self.assertEqual(s["arms"]["photo"]["failed"],5)
        self.assertEqual(s["arms"]["weighed"]["kcal_n"],20)
        self.assertAlmostEqual(s["improvement_pp"],100/15)

    def test_no_auto_or_duplicate(self):
        st=MagicMock()
        st.session_state={}
        st.file_uploader.return_value.getvalue.return_value=self.photo
        st.form_submit_button.side_effect=[False,True,True]
        st.number_input.side_effect=[1,100,89,None,None,None]*3
        with patch.object(p,"run",return_value=self.trial()) as run:
            p.panel(self.ctx,st,bytes)
            run.assert_not_called()
            p.panel(self.ctx,st,bytes)
            p.panel(self.ctx,st,bytes)
            run.assert_called_once()
            st.warning.assert_called_once()
            data=json.loads(st.download_button.call_args.args[1])
            self.assertEqual(data["stats"]["plates"],1)
            self.assertNotIn("test-only-placeholder",str(data))

    def test_merge(self):
        doc=dict(version=p.VERSION,rows={"1":self.trial()},stats={"plates":999})
        other=dict(version=p.VERSION,rows={"2":self.trial()})
        result=p.merge([doc,other])
        self.assertEqual((result["plates"],result["paired"],result["cost"]["attempts"]),(2,2,4))
        for bad in (doc,dict(other,version="old"),dict(other,rows={"21":self.trial()})):
            with self.assertRaises(ValueError):
                p.merge([doc,bad])
        other["rows"]["2"]["arms"]["photo"]["events"]=[]
        with self.assertRaises(ValueError):
            p.merge([other])
