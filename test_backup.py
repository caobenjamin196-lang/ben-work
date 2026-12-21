import copy, json, unittest
import backup as B

class Store(dict): pass
class Snap:
    def __init__(s, st, path): s.st, s.path, s.id = st, path, path.split("/")[-1]; s.exists = path in st; s.reference = Doc(st, path)
    def to_dict(s): return copy.deepcopy(s.st.get(s.path))
class Doc:
    def __init__(s, st, path): s.st, s.path, s.id = st, path, path.split("/")[-1]
    def get(s): return Snap(s.st, s.path)
    def create(s,d):
        if s.path in s.st: raise B.AlreadyExists("existing")
        s.set(d)
    def set(s, d): s.st[s.path] = copy.deepcopy(d)
    def collection(s, n): return Col(s.st, s.path + "/" + n)
class Col:
    def __init__(s, st, path): s.st, s.path = st, path
    def document(s, i): return Doc(s.st, s.path + "/" + i)
    def stream(s):
        pre = s.path + "/"
        return [Snap(s.st, p) for p in sorted(s.st) if p.startswith(pre) and "/" not in p[len(pre):]]

def seeded():
    st = Store()
    root = Doc(st, "nutrition_v2/u1")
    root.set({"name": "本比", "target": 1800})
    root.collection("entries").document("e1").set({"food": "番茄炒蛋", "calories": 420, "date": "2026-12-20"})
    root.collection("entries").document("e2").set({"food": "bife de vacío", "calories": 600, "date": "2026-12-19"})
    root.collection("weights").document("2026-12-20").set({"kg": 70.2})
    kid = root.collection("kids").document("k1"); kid.set({"name": "小宝"})
    kid.collection("growth").document("g1").set({"cm": 80})
    return st, root

class BackupTest(unittest.TestCase):
    def test_roundtrip_into_empty_account(self):
        st, root = seeded()
        raw = B.export(root, "a@b.com")
        data = B.load(raw)
        self.assertEqual(B.summary(data), {"entries": 2, "weights": 1, "kids": 1})
        st2 = Store(); root2 = Doc(st2, "nutrition_v2/u2")
        stats = B.restore(root2, data)
        self.assertTrue(stats["profile"]); self.assertEqual(stats["added"], 5); self.assertEqual(stats["skipped"], 0)
        self.assertEqual({k.replace("u2", "u1"): v for k, v in st2.items()}, dict(st))

    def test_restore_never_overwrites(self):
        st, root = seeded()
        data = B.load(B.export(root))
        root.collection("entries").document("e1").set({"food": "改过的", "calories": 1})
        st.pop("nutrition_v2/u1/entries/e2")
        stats = B.restore(root, data)
        self.assertEqual(stats["added"], 1); self.assertEqual(stats["by"], {"entries": 1}); self.assertFalse(stats["profile"])
        self.assertEqual(st["nutrition_v2/u1/entries/e1"]["food"], "改过的")
        self.assertIn("nutrition_v2/u1/entries/e2", st)

    def test_rejects_foreign_files(self):
        for raw in ('{"a":1}', '[]', json.dumps({"app": "nutrition-diary", "version": 99})):
            with self.assertRaises(ValueError): B.load(raw)
        with self.assertRaises(ValueError): B.load("not json")

if __name__ == "__main__":
    unittest.main()
