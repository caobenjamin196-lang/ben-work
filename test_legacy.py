import unittest

import legacy


class Snap:
    def __init__(self, store, path):
        self.id = path.split("/")[-1]
        self._d = store.get(path)

    def to_dict(self):
        return dict(self._d) if self._d is not None else None


class Ref:
    def __init__(self, store, path):
        self.store, self.path = store, path

    def get(self):
        return Snap(self.store, self.path)

    def set(self, data):
        self.store[self.path] = dict(data)

    def collection(self, name):
        return Col(self.store, self.path + "/" + name)


class Col:
    def __init__(self, store, path):
        self.store, self.path = store, path

    def document(self, key):
        return Ref(self.store, self.path + "/" + key)

    def stream(self):
        pre = self.path + "/"
        return [Snap(self.store, p) for p in sorted(self.store) if p.startswith(pre) and "/" not in p[len(pre):]]


class Batch:
    def __init__(self):
        self.ops = []

    def set(self, ref, data):
        self.ops.append((ref, data))

    def commit(self):
        for ref, data in self.ops:
            ref.set(data)


class DB:
    def __init__(self, store=None):
        self.store = {} if store is None else store

    def collection(self, name):
        return Col(self.store, name)

    def batch(self):
        return Batch()


OLD = {
    "users/本比": {"gender": "男", "weight": 72.0},
    "records/本比": {
        "2026-04-24": {"lunch": {"food": "米饭", "calories": 300, "protein": 6, "carbs": 66, "fat": 1},
                       "exercise": {"burned_calories": 200, "text": "走路"}},
        "2026-04-25": {"dinner": {"food": "解析失败", "calories": 0}},
    },
    "users/宝比": {"gender": "女"},
}


class LegacyTest(unittest.TestCase):
    def test_profiles_and_load(self):
        src = DB(dict(OLD))
        self.assertEqual(legacy.profiles(src), ["宝比", "本比"])
        prof, rows = legacy.load(src, "本比")
        self.assertEqual(prof["weight"], 72.0)
        self.assertEqual(sorted((r["date"], r["kind"]) for r in rows), [("2026-04-24", "exercise"), ("2026-04-24", "lunch")])
        self.assertEqual(legacy.load(src, "nobody"), (None, []))
        self.assertEqual(legacy.load(src, "../x"), (None, []))

    def test_copy_is_idempotent_and_tagged(self):
        dst = DB()
        entries = dst.collection("nutrition_v2").document("u1").collection("entries")
        _, rows = legacy.load(DB(dict(OLD)), "本比")
        for _ in range(2):
            self.assertEqual(legacy.copy_entries(dst, entries, rows), 2)
        stored = [d.to_dict() for d in entries.stream()]
        self.assertEqual(len(stored), 2)
        self.assertTrue(all(r["source"] == "legacy" for r in stored))

    def test_bindings_merge(self):
        db = DB()
        legacy.save_binding(db, "a@x.com", "本比")
        legacy.save_binding(db, "b@x.com", "宝比")
        legacy.save_binding(db, "a@x.com", None)
        got = legacy.bindings(db, {"bindings": {"C@x.com": "旧"}})
        self.assertEqual(got, {"c@x.com": "旧", "b@x.com": "宝比"})


if __name__ == "__main__":
    unittest.main()
