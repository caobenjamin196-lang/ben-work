import unittest
import core
from core import *
class Test(unittest.TestCase):
    def test_dates(self):
        t=dt.datetime(2026,12,31,18,tzinfo=dt.timezone.utc)
        self.assertEqual(str(local_day("Asia/Shanghai",t)),"2027-01-01")
        self.assertEqual(str(local_day("America/Montevideo",t)),"2026-12-31")
    def test_month(self):
        self.assertEqual(month(dt.date(2024,2,1)),("2024-02-01","2024-02-29"))
    def test_append(self):
        d="2026-12-01"
        r=list(legacy_days({d:{"snacks":{"food":"茶","calories":80},"exercise":{"burned_calories":30},"lunch":{"food":"解析失败"}}}))
        self.assertEqual(len(r),2)
        self.assertEqual(summary(r+r+[dict(r[0],date="2027-01-01")],d,"2026-12-31")[d]["calories"],160)
    def test_bad(self):
        for v in [0,-1,math.nan,True,"10"]:
            self.assertRaises(ValueError,validate,dict(food="x",calories=v,protein=1,carbs=2,fat=3))
    def test_route(self):
        cfg={k:dict(provider=v,key="fake",model="test") for k,v in [("vision","deepseek"),("text","qwen")]}
        self.assertIn("dashscope",ask(cfg,"test",send=lambda r:r.full_url))
        req=ask(cfg,"test",[b"1",b"2"],lambda r:r)
        self.assertIn("deepseek",req.full_url)
        self.assertEqual(len(json.loads(req.data)["messages"][0]["content"]),3)

class ParseTest(unittest.TestCase):
    def test_json_anywhere(self):
        for raw in ['{"a":1}', '```json\n{"a":1}\n```', '好的：\n```json\n{"a":1}\n```\n以上', 'Here: {"a":1} done']:
            self.assertEqual(parse_json(raw), {"a": 1})
        for bad in ["", "no json", "{broken"]:
            self.assertRaises(ValueError, parse_json, bad)
    def test_num(self):
        for v, want in [(300, 300.0), ("300", 300.0), ("150g", 150.0), (" 12.5 克 ", 12.5), ("80 kcal", 80.0)]:
            self.assertEqual(num(v), want)
        for v, want in [("约150g", 150.0), ("150-200 g", 175.0), ("100克~120克", 110.0), ("大约 80 克左右", 80.0), ("unos 90 g", 90.0)]:
            self.assertEqual(num(v), want, v)
        for bad in [None, "", "abc", "1,5", True, [1], "少许", "-5", "3 个"]:
            self.assertRaises(ValueError, num, bad)
    def test_json_list(self):
        self.assertEqual(parse_json('[{"key":"egg","grams":50}]'), {"items": [{"key": "egg", "grams": 50}]})
        self.assertEqual(parse_json('{"items":[{"a":1}]}'), {"items": [{"a": 1}]})
        with self.assertRaisesRegex(core.BadReply, "broken json at"):
            parse_json('{"items":[{"key":"egg","grams":}]}')
    def test_empty_answer_says_why(self):
        """What the log needs when the AI spends everything on thinking."""
        reply = {"choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "..."}}],
                 "usage": {"completion_tokens": 4096, "completion_tokens_details": {"reasoning_tokens": 4096}}}
        with self.assertRaisesRegex(core.BadReply, "finish=length out=4096 thinking=4096"):
            core.answer(reply)
        self.assertEqual(core.answer({"choices": [{"message": {"content": " ok "}}]}), "ok")
    def test_deepseek_answers_without_thinking(self):
        for provider, want in (("deepseek", {"type": "disabled"}), ("qwen", None)):
            cfg = {k: dict(provider=provider, key="k", model="m") for k in ("text", "vision")}
            for photos in ((), [b"1"]):
                self.assertEqual(json.loads(ask(cfg, "x", photos, json_mode=True, send=lambda r: r).data).get("thinking"), want)
    def test_json_mode(self):
        cfg = {k: dict(provider="deepseek", key="k", model="m") for k in ("text", "vision")}
        self.assertEqual(json.loads(ask(cfg, "x", json_mode=True, send=lambda r: r).data)["response_format"], {"type": "json_object"})
        self.assertNotIn("response_format", json.loads(ask(cfg, "x", send=lambda r: r).data))

class ProbeTest(unittest.TestCase):
    def test_gate(self):
        from probe import allowed
        self.assertFalse(allowed("",""))
        self.assertFalse(allowed("short","short"))
        self.assertFalse(allowed("a"*24,"b"*24))
        self.assertTrue(allowed("a"*24,"a"*24))
    def test_both_routes(self):
        from probe import config
        for images in ([],[b"test"]):
            req=ask(config("placeholder"),"sample",images,lambda req:req)
            self.assertEqual(req.full_url,"https://api.deepseek.com/chat/completions")
            self.assertEqual(json.loads(req.data)["model"],"deepseek-flash")
            self.assertNotIn(b"placeholder",req.data)

class DatabaseProbe(unittest.TestCase):
    def setUp(self):
        from unittest.mock import MagicMock
        from probe import PROJECT
        self.db=MagicMock(project=PROJECT)
        self.ref=self.db.collection.return_value.document.return_value
        self.ref.get.return_value.to_dict.return_value={"sample":"arroz-200-demo"}
    def test_wrong_project(self):
        from probe import roundtrip
        self.db.project="other"
        self.assertRaises(ValueError,roundtrip,self.db)
        self.db.collection.assert_not_called()
    def test_missing_source(self):
        from probe import roundtrip
        self.ref.get.return_value.to_dict.return_value=None
        self.assertRaises(ValueError,roundtrip,self.db)
        self.ref.set.assert_not_called()
    def test_stale_response(self):
        from probe import roundtrip
        self.assertFalse(roundtrip(self.db))
    def test_match(self):
        from probe import roundtrip
        self.ref.set.side_effect=lambda data,**kw:setattr(self.ref.get.return_value.to_dict,"return_value",data)
        self.assertTrue(roundtrip(self.db))
        self.db.collection.assert_called_once_with("integration_checks")

class CredentialsTest(unittest.TestCase):
    def test_json(self):
        from probe import firebase_config, PROJECT
        c=dict(type='service_account',project_id=PROJECT,client_email='nutrition-streamlit-test@ben-nutrition-test.iam.gserviceaccount.com',token_uri='https://oauth2.googleapis.com/token')
        self.assertEqual(firebase_config({'FIREBASE_JSON':json.dumps(c)}),c)
        self.assertEqual(firebase_config({'firebase':c}),c)
    def test_reject(self):
        from probe import firebase_config
        for value in ['{}','[]','invalid','{"project_id":"other"}']:
            self.assertRaises(ValueError,firebase_config,{'FIREBASE_JSON':value})

class LayoutTest(unittest.TestCase):
    def test_valid_pair(self):
        from probe import normalized, PROJECT
        sample=json.dumps(dict(type='service_account',project_id=PROJECT,client_email='nutrition-streamlit-test@ben-nutrition-test.iam.gserviceaccount.com',token_uri='https://oauth2.googleapis.com/token'))
        lines='TEST_TOKEN = "'+'x'*24+'"\nDEEPSEEK_API_KEY = "'+'sk-'+'sample"'
        for raw in (sample+'\n'+lines,lines+'\n'+sample):
            self.assertEqual(normalized({'FIREBASE_JSON':raw})['FIREBASE_JSON'],sample)
    def test_fail_closed(self):
        from probe import normalized
        for source in ({'TEST_TOKEN':'existing'}, {'FIREBASE_JSON':'invalid'}, {'FIREBASE_JSON':'{}\nTEST_TOKEN="short"'}):
            self.assertIs(normalized(source),source)
