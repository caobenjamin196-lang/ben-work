import io
import types
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

import ahead
import browser
import record_page


def doc(path, value="x"):
    ref = MagicMock(path=path)
    ref.get.side_effect = lambda: types.SimpleNamespace(value=value, late=True)
    return ref


class Ahead(unittest.TestCase):
    def setUp(self):
        ahead.clear()

    def test_one_trip_for_all_documents(self):
        a, b = doc("c/a"), doc("c/b")
        db = MagicMock()
        db.get_all.side_effect = lambda refs: [types.SimpleNamespace(reference=r, value=r.path, late=False) for r in refs]
        ahead.want(db, [a, b])
        ahead.want(db, [a])                       # already on its way
        self.assertEqual(ahead.get(a).value, "c/a")
        self.assertEqual(ahead.get(b).value, "c/b")
        self.assertEqual(db.get_all.call_count, 1)
        a.get.assert_not_called()
        self.assertTrue(ahead.get(a).late)        # handed out once, then read again

    def test_failure_falls_back_to_a_normal_read(self):
        db = MagicMock()
        db.get_all.side_effect = OSError
        a = doc("c/a")
        ahead.want(db, [a], {"q": MagicMock(stream=MagicMock(side_effect=OSError))})
        self.assertTrue(ahead.get(a).late)
        self.assertEqual(ahead.rows("q", MagicMock(stream=lambda: iter([1, 2]))), [1, 2])

    def test_nothing_survives_into_the_next_run(self):
        db, a = MagicMock(), doc("c/a")
        db.get_all.side_effect = lambda refs: [types.SimpleNamespace(reference=r, late=False) for r in refs]
        ahead.want(db, [a])
        ahead.clear()
        self.assertTrue(ahead.get(a).late)


class RealClient(unittest.TestCase):
    """The same calls on the real Firestore classes, whose attributes differ from any stand-in."""
    def test_page_queries_and_batch(self):
        import datetime as dt
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import firestore
        import reliability
        db = firestore.Client(project="test", credentials=AnonymousCredentials())
        root = db.collection("nutrition_v2").document("u")
        entries, today = root.collection("entries"), dt.date(2026, 12, 22)
        key, query = reliability.between(entries, "2026-12-16", "2026-12-22")
        self.assertEqual(key, ("nutrition_v2/u", "2026-12-16", "2026-12-22"))
        snap = lambda ref: firestore.DocumentSnapshot(ref, {"n": ref.id}, True, None, None, None)
        refs = [root, root.collection("checks").document("2026-12-22"), db.collection("config").document("access")]
        ahead.clear()
        with patch.object(firestore.Client, "get_all", lambda self, r: [snap(x) for x in r]), \
                patch.object(type(query), "stream", lambda self: iter([snap(entries.document("e1"))])):
            ahead.want(db, refs, {key: query, "weights": root.collection("weights")})
            self.assertEqual([ahead.get(r).to_dict()["n"] for r in refs], ["u", "2026-12-22", "access"])
            for page in ("today", "rec", "trend"):
                self.assertEqual(list(reliability.read_entries(entries, today, today, page, "dog")), ["e1"])


class Photos(unittest.TestCase):
    def jpeg(self, size=(1440, 1080)):
        buf = io.BytesIO()
        Image.new("RGB", size, "red").save(buf, "JPEG")
        return buf.getvalue()

    def test_compress(self):
        with Image.open(io.BytesIO(record_page.compress(self.jpeg(), 480))) as im:
            self.assertEqual(im.size, (480, 360))
        with self.assertRaises(Exception):
            record_page.compress(b"not a photo")

    def pick(self, sent, got=None):
        with patch.object(browser, "_photos", return_value=types.SimpleNamespace(photos=sent)):
            return browser.photo_picker(lambda zh, es: zh, {}, 0, 3, got, "k")

    def test_same_pick_counts_once(self):
        sent = {"id": "p1", "list": ["AAAA", "AAAA", "AAAA", "AAAA"]}
        self.assertEqual(len(self.pick(sent)["list"]), 3)
        self.assertIsNone(self.pick(sent, got="p1"))
        for bad in (None, "x", {"id": 3, "list": []}, {"id": "a"}):
            self.assertIsNone(self.pick(bad))


if __name__ == "__main__":
    unittest.main()
