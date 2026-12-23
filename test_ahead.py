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
                patch.object(type(query), "stream", lambda self, *a, **k: iter([snap(entries.document("e1"))])):
            ahead.want(db, refs, {key: query, "weights": root.collection("weights")})
            self.assertEqual([ahead.get(r).to_dict()["n"] for r in refs], ["u", "2026-12-22", "access"])
            self.assertEqual([d.id for d in ahead.rows("weights", root.collection("weights"))], ["e1"])
            for page in ("today", "rec", "trend"):
                self.assertEqual(list(reliability.read_entries(entries, today, today, page, "dog")), ["e1"])


class Kept(unittest.TestCase):
    """Answers are reused only while nobody wrote, and never across people."""
    def setUp(self):
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import firestore
        ahead.clear(); ahead._kept.clear()
        self.fs, self.db = firestore, firestore.Client(project="test", credentials=AnonymousCredentials())
        self.api = MagicMock()
        self.commit = self.api.commit                            # stays reachable after watch() wraps it
        self.commit.return_value.write_results = [MagicMock()]
        self.db._firestore_api_internal = self.api
        self.reads, self.value = [], 1
        snap = lambda ref: firestore.DocumentSnapshot(ref, {"n": self.value}, True, None, None, None)
        for p in (patch.object(firestore.Client, "get_all", lambda c, r: [self.reads.append(x.path) or snap(x) for x in r]),
                  patch.object(firestore.CollectionReference, "stream", lambda c, *a, **k: self.reads.append(c.id) or iter([snap(c.document("d"))]))):
            p.start(); self.addCleanup(p.stop)

    def visit(self, who, first=None):
        root = self.db.collection("nutrition_v2").document(who)
        ahead.clear()
        ahead.want(self.db, [root, self.db.collection("config").document("access")], {"weights": root.collection("weights")}, owner=who)
        return ahead.get(root).to_dict()["n"], [d.to_dict()["n"] for d in ahead.rows("weights", root.collection("weights"))]

    def write(self, path, n=2):
        self.value = n
        self.db.document(path).set({"n": n})

    def test_reused_until_a_write(self):
        self.assertEqual(self.visit("a"), (1, [1]))
        self.reads.clear(); self.visit("a"); self.assertEqual(self.reads, [])
        self.write("nutrition_v2/a/entries/x")
        self.assertEqual(self.visit("a"), (2, [2]))

    def test_other_people(self):
        self.visit("a"); self.value = 7
        self.assertEqual(self.visit("b"), (7, [7]))              # same query name, other person: asked again
        self.reads.clear(); self.write("nutrition_v2/b/entries/x", 9)
        self.assertEqual(self.visit("a"), (1, [1])); self.assertEqual(self.reads, [])
        self.write("config/access", 11)                          # shared lists touch everybody
        self.assertEqual(self.visit("a"), (11, [11]))

    def test_batch_failed_write_age_and_refresh(self):
        self.visit("a")
        batch = self.db.batch(); batch.set(self.db.document("nutrition_v2/a/checks/d"), {"n": 1}); self.value = 3; batch.commit()
        self.assertEqual(self.visit("a")[0], 3)
        self.commit.side_effect = OSError; self.value = 4        # unknown outcome: do not trust the memory
        with self.assertRaises(OSError):
            self.db.document("nutrition_v2/a").set({"n": 4})
        self.assertEqual(self.visit("a")[0], 4)
        self.value = 5
        with patch.object(ahead, "KEEP", 0): self.assertEqual(self.visit("a")[0], 5)
        self.value = 6; ahead.forget("a"); self.assertEqual(self.visit("a")[0], 6)

    def test_answer_sent_for_before_a_write_is_not_kept(self):
        root = self.db.collection("nutrition_v2").document("a")
        ahead.clear(); ahead.want(self.db, [root], owner="a"); ahead.get(root)
        ahead.clear(); ahead.forget("a"); ahead.want(self.db, [root], owner="a")
        self.write("nutrition_v2/a", 8)                          # lands while the read may still be under way
        ahead.get(root); self.assertEqual(self.visit("a")[0], 8)

    def test_without_an_owner_queries_are_not_kept(self):
        col = self.db.collection("nutrition_v2").document("a").collection("weights")
        for _ in range(2):
            ahead.clear(); ahead.want(self.db, [], {"weights": col}); ahead.rows("weights", col)
        self.assertEqual(self.reads.count("weights"), 2)


class AskTwice(unittest.TestCase):
    def run_with(self, *replies):
        prompts, replies = [], list(replies)

        def fake(cfg, prompt, images, json_mode=False):
            prompts.append(prompt)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        with patch.object(record_page, "ask", fake):
            try:
                return record_page.ask_twice({}, "P", [], record_page.parse_json), prompts
            except Exception as e:
                return e, prompts

    def test_second_try(self):
        from core import BadReply
        self.assertEqual(self.run_with('{"a":1}')[1], ["P"])
        got, prompts = self.run_with(BadReply("empty answer"), '{"a":1}')
        self.assertEqual((got, len(prompts)), ({"a": 1}, 2))
        self.assertIn("纯数字", prompts[1])
        got, prompts = self.run_with("???", "???")
        self.assertIsInstance(got, BadReply)
        self.assertEqual(len(prompts), 2)

    def test_network_errors_are_not_repeated(self):
        got, prompts = self.run_with(TimeoutError())
        self.assertIsInstance(got, TimeoutError)
        self.assertEqual(len(prompts), 1)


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
