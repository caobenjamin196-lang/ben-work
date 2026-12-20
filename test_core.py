import unittest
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
    def test_identity(self):
        with self.assertRaises(PermissionError) as e: account("issuer","a",{})
        uid=str(e.exception)
        self.assertEqual(account("issuer","a",{uid:"A"}),(uid,"A"))
        self.assertRaises(PermissionError,account,"issuer","b",{uid:"A"})
        self.assertRaises(PermissionError,account,"issuer","a",{uid:"A","other":"A"})
    def test_route(self):
        cfg={k:dict(provider=v,key="fake",model="test") for k,v in [("vision","deepseek"),("text","qwen")]}
        self.assertIn("dashscope",ask(cfg,"test",send=lambda r:r.full_url))
        req=ask(cfg,"test",[b"1",b"2"],lambda r:r)
        self.assertIn("deepseek",req.full_url)
        self.assertEqual(len(json.loads(req.data)["messages"][0]["content"]),3)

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
