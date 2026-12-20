import io, json, unittest
from PIL import Image
import dish_photos as P
import nutrition as N

def png(w=1024, h=768):
    b = io.BytesIO(); Image.new("RGB", (w, h), (200, 120, 60)).save(b, "PNG"); return b.getvalue()

class Resp:
    def __init__(self, code=200, body=None, content=None):
        self.status_code = code; self._b = body; self.content = content if content is not None else json.dumps(body or {}).encode()
    def json(self): return self._b

class FakeHTTP:
    def __init__(self, statuses, fail_create=False):
        self.statuses = list(statuses); self.fail_create = fail_create; self.posted = None
    def post(self, url, headers, json, timeout):
        self.posted = (url, headers, json)
        if self.fail_create: return Resp(401, {"code": "InvalidApiKey", "message": "bad key"})
        return Resp(200, {"output": {"task_id": "t1", "task_status": "PENDING"}})
    def get(self, url, headers=None, timeout=None):
        if url.endswith("/tasks/t1"):
            st = self.statuses.pop(0)
            out = {"task_status": st}
            if st == "SUCCEEDED": out["results"] = [{"url": "https://img/x.png"}]
            if st == "FAILED": out.update(code="DataInspectionFailed", message="blocked")
            return Resp(200, {"output": out})
        return Resp(200, None, png())

class Doc:
    def __init__(self, store, k): self.s, self.id = store, k
    def set(self, d): self.s[self.id] = d
    def delete(self): self.s.pop(self.id, None)
    def to_dict(self): return self.s[self.id]
class Col:
    def __init__(self, store): self.s = store
    def document(self, k): return Doc(self.s, k)
    def stream(self): return [Doc(self.s, k) for k in list(self.s)]
class DB:
    def __init__(self): self.store = {}
    def collection(self, name): return Col(self.store)

class DishPhotoTest(unittest.TestCase):
    def test_every_dish_has_recipe(self):
        for d in N.DISHES:
            r = P.RECIPES[d["key"]]
            self.assertTrue(r["look"] and len(r["steps_zh"]) >= 2 and len(r["steps_zh"]) == len(r["steps_es"]), d["key"])
            self.assertGreater(r["minutes"], 0)
            for k in d["ingredients"]: self.assertIn(k, N.FOODS)

    def test_generate_polls_until_success(self):
        http = FakeHTTP(["PENDING", "RUNNING", "SUCCEEDED"])
        raw = P.generate("sk-x", P.prompt("vacio_salad"), http=http, sleep=lambda s: None)
        url, headers, body = http.posted
        self.assertTrue(url.endswith("/api/v1/services/aigc/text2image/image-synthesis"))
        self.assertEqual(headers["X-DashScope-Async"], "enable")
        self.assertEqual(body["model"], "wan2.2-t2i-flash")
        self.assertIn("vacío", body["input"]["prompt"])
        self.assertTrue(raw.startswith(b"\x89PNG"))

    def test_errors_are_reported(self):
        with self.assertRaisesRegex(P.PhotoError, "InvalidApiKey"):
            P.generate("sk-x", "p", http=FakeHTTP([], fail_create=True), sleep=lambda s: None)
        with self.assertRaisesRegex(P.PhotoError, "DataInspectionFailed"):
            P.generate("sk-x", "p", http=FakeHTTP(["FAILED"]), sleep=lambda s: None)
        with self.assertRaisesRegex(P.PhotoError, "timeout"):
            P.generate("sk-x", "p", http=FakeHTTP(["RUNNING"] * 100), sleep=lambda s: None, timeout_s=9)

    def test_compress_crops_to_4_3_and_is_small(self):
        jpg = P.compress(png(1024, 1024))
        im = Image.open(io.BytesIO(jpg))
        self.assertEqual(im.size, (720, 540)); self.assertLess(len(jpg), 150_000)

    def test_make_save_sync_roundtrip(self):
        db = DB(); P._CACHE["urls"] = None
        P.make(db, "tomato_egg_rice", P.settings({"DASHSCOPE_API_KEY": "sk-x"}),
               http=FakeHTTP(["SUCCEEDED"]), sleep=lambda s: None)
        urls = P.sync(db)
        self.assertIn("tomato_egg_rice", urls)
        self.assertTrue(urls["tomato_egg_rice"].startswith("app/static/dishes/tomato_egg_rice.jpg?v="))
        self.assertTrue((P.STATIC / "tomato_egg_rice.jpg").exists())
        P.delete(db, "tomato_egg_rice")
        self.assertNotIn("tomato_egg_rice", P.sync(db))

if __name__ == "__main__":
    unittest.main()
