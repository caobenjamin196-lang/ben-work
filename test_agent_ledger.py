"""The same behaviour in the sandbox and in the cloud adapter: what waits, what counts, what can be undone."""
import datetime as dt, hashlib, tempfile, unittest, uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
import agent_ledger as ledger
from agent_api import Demo, Firestore, make_app
from fake_firestore import Client

RICE = dict(name="米饭", key="rice_cooked", grams=150)
FRIED = dict(name="炸鸡", key="chicken_breast", grams=100)


class Rules:
    """Run by both classes below."""
    def setUp(self):
        self.store = self.make()
        self.grants = {}
        self.full = ["preview", "summary:read", "meals:write", "exercise:write", "entries:edit", "entries:undo"]
        self.a, self.other = self.token("a"), self.token("a", agent="other")
        self.strict = self.token("a", agent="strict", confirm="all")
        self.c = TestClient(make_app(self.store, self.grants, per_minute=600))
        self.day = dt.date.today().isoformat()

    def token(self, uid, agent="qa", **more):
        t = uuid.uuid4().hex
        self.grants[hashlib.sha256(t.encode()).hexdigest()] = dict(more, uid=uid, agent=agent, scopes=self.full, expires="2099-01-01T00:00:00+00:00")
        return {"Authorization": "Bearer " + t}

    def meal(self, *items, **kw):
        return dict(dict(description="餐", items=list(items), day=self.day, kind="lunch", request_id=str(uuid.uuid4())), **kw)

    def log(self, entry, auth=None):
        return self.c.post("/v1/meals", json=entry, headers=auth or self.a)

    def revise(self, entry, version, new, auth=None):
        return self.c.post("/v1/revise", json=dict(request_id=entry["request_id"], expected_version=version, replacement=new), headers=auth or self.a)

    def today(self):
        s = self.c.get("/v1/summary/" + self.day, headers=self.a).json()
        return s["count"], s["calories"], s["pending"]

    def decide(self, key, accept):
        return self.store.atomic("a", ledger.decide, key, accept)

    def test_handoff_race(self):
        meal = self.meal(RICE)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda auth: self.log(meal, auth), [self.a, self.other]))
        self.assertEqual(sorted(r.status_code for r in replies), [200, 409])
        self.assertEqual(self.today(), (1, 195, 0))
        self.assertEqual(len(self.logs()), 1)

    def test_handoff_scope(self):
        meal = self.meal(RICE)
        self.assertTrue(self.log(meal).json()["created"])
        self.assertFalse(self.log(meal).json()["created"])
        self.assertEqual(self.log(dict(meal, description="different"), self.other).status_code, 409)
        self.assertEqual(self.revise(meal, 1, None, self.other).status_code, 404)
        self.assertTrue(self.log(self.meal(RICE), self.other).json()["created"])
        self.assertEqual(self.today(), (2, 390, 0))
        if isinstance(self.store, Firestore):
            self.store.root("b").set(dict(goal="x"))
        self.assertTrue(self.log(meal, self.token("b")).json()["created"])
        self.assertEqual(self.today(), (2, 390, 0))

    def test_handoff_cannot_bypass_review_or_undo(self):
        meal = self.meal(RICE)
        pending = self.log(meal, self.strict).json()
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(self.log(meal).status_code, 409)
        self.decide(pending["id"], False)
        self.assertEqual(self.log(meal).status_code, 409)
        second = self.meal(RICE)
        self.log(second)
        self.assertTrue(self.revise(second, 1, None).json()["removed"])
        self.assertEqual(self.log(second, self.other).status_code, 409)
        self.assertEqual(self.today(), (0, 0, 0))

    def test_clean_entry_is_saved(self):
        r = self.log(self.meal(RICE)).json()
        self.assertEqual((r["status"], r["created"]), ("saved", True))
        self.assertEqual(self.today(), (1, 195, 0))

    def test_doubtful_entry_waits_for_the_person(self):
        entry = self.meal(FRIED)
        r = self.log(entry).json()
        self.assertEqual((r["status"], r["created"]), ("pending", True))
        self.assertIn("炸鸡", r["review"][0])
        self.assertEqual(self.today(), (0, 0, 1))
        again = self.log(dict(entry, reviewed=True)).json()         # an Agent saying so changes nothing
        self.assertEqual((again["status"], again["created"]), ("pending", False))
        self.assertEqual(self.log(self.meal(FRIED, reviewed=True)).json()["status"], "pending")
        self.assertEqual(self.today()[0], 0)
        self.assertEqual(self.decide(r["id"], True), "saved")
        self.assertEqual(self.decide(r["id"], True), "gone")        # a double tap
        self.assertEqual(self.today(), (1, 165, 1))
        self.assertEqual(self.log(entry).json()["status"], "saved")

    def test_turned_down_stays_down(self):
        entry = self.meal(FRIED)
        key = self.log(entry).json()["id"]
        self.assertEqual(self.decide(key, False), "rejected")
        self.assertEqual(self.log(entry).status_code, 409)
        self.assertEqual(self.today(), (0, 0, 0))
        self.assertEqual(self.revise(entry, 1, dict(entry, items=[RICE])).status_code, 404)

    def test_correct_or_withdraw_while_waiting(self):
        entry = self.meal(FRIED)
        self.log(entry)
        bigger = dict(entry, items=[dict(FRIED, grams=200)])
        self.assertEqual(self.revise(entry, 1, bigger).json()["status"], "pending")
        self.assertEqual(self.revise(entry, 1, bigger).json()["version"], 2)          # retry
        self.assertEqual(self.revise(entry, 2, dict(entry, items=[RICE])).json()["status"], "saved")
        self.assertEqual(self.today(), (1, 195, 0))
        second = self.meal(FRIED)
        self.log(second)
        self.assertEqual(self.revise(second, 1, None, self.other).status_code, 404)
        self.assertEqual(self.revise(second, 1, None).json()["status"], "withdrawn")
        self.assertEqual(self.log(second).status_code, 409)
        self.assertEqual(self.today(), (1, 195, 0))

    def test_doubtful_change_keeps_the_old_one(self):
        entry = self.meal(RICE)
        key = self.log(entry).json()["id"]
        change = dict(entry, items=[FRIED])
        self.assertEqual(self.revise(entry, 1, change).json()["status"], "pending")
        self.assertEqual(self.revise(entry, 1, change).json()["status"], "pending")
        self.assertEqual(self.today(), (1, 195, 1))
        self.assertEqual(self.decide(key, False), "rejected")
        self.assertEqual(self.today(), (1, 195, 0))
        self.assertEqual(self.revise(entry, 1, change).status_code, 409)
        self.assertEqual(self.revise(entry, 1, dict(entry, items=[dict(FRIED, grams=50)])).json()["status"], "pending")
        self.assertEqual(self.decide(key, True), "saved")
        self.assertEqual(self.today(), (1, 82.5, 0))

    def test_stale_change_is_dropped(self):
        entry = self.meal(RICE)
        key = self.log(entry).json()["id"]
        self.revise(entry, 1, dict(entry, items=[FRIED]))
        self.touch(key, dict(origin="manual", calories=500))         # the person edits it in the app meanwhile
        self.assertEqual(self.decide(key, True), "stale")
        self.assertEqual(self.today()[1], 500)
        r = self.revise(entry, 1, dict(entry, items=[RICE]))
        self.assertEqual((r.status_code, "user" in r.json()["detail"]), (409, True))

    def test_history_and_restore(self):
        entry = self.meal(dict(RICE, grams=123))
        self.log(entry)
        self.revise(entry, 1, dict(entry, items=[dict(RICE, grams=321)]))
        logs = self.logs()
        self.assertEqual([l["op"] for _, l in logs], ["add", "edit"])
        self.assertIn("123g", logs[1][1]["before"]["food"])
        self.assertEqual(self.store.atomic("a", ledger.restore, logs[0][0]), "changed")      # older than the latest change
        self.assertEqual(self.store.atomic("a", ledger.restore, logs[1][0]), "restored")
        self.assertEqual(self.store.atomic("a", ledger.restore, logs[1][0]), "gone")
        self.assertEqual(self.today()[:2], (1, round(1.23 * 130, 1)))
        self.assertEqual(self.revise(entry, 3, None).status_code, 409)       # and the Agent cannot change it back
        second = self.meal(RICE)
        self.log(second)
        self.assertTrue(self.revise(second, 1, None).json()["removed"])
        self.assertEqual(self.today()[0], 1)
        self.assertEqual(self.store.atomic("a", ledger.restore, self.logs()[-1][0]), "restored")
        self.assertEqual(self.today()[0], 2)

    def test_undo_an_addition(self):
        self.log(self.meal(RICE))
        self.assertEqual(self.store.atomic("a", ledger.restore, self.logs()[0][0]), "restored")
        self.assertEqual(self.today()[0], 0)

    def test_grant_that_confirms_everything(self):
        self.assertEqual(self.log(self.meal(RICE), self.strict).json()["status"], "pending")
        r = self.c.post("/v1/exercise", json=dict(day=self.day, request_id=str(uuid.uuid4()), activity="walk", burned=90), headers=self.strict)
        self.assertEqual(r.json()["status"], "pending")
        self.assertEqual(self.today(), (0, 0, 2))

    def test_at_the_same_time(self):
        entry = self.meal(RICE)
        with ThreadPoolExecutor(8) as pool:
            made = [r.json() for r in pool.map(lambda _: self.log(entry), range(16))]
        self.assertEqual(sum(bool(m.get("created")) for m in made), 1)
        with ThreadPoolExecutor(4) as pool:
            codes = [r.status_code for r in pool.map(lambda g: self.revise(entry, 1, dict(entry, items=[dict(RICE, grams=g)])), (100, 110, 120, 130))]
        self.assertEqual(codes.count(200), 1)
        self.assertLessEqual(set(codes), {200, 409, 503})
        self.assertEqual(len(self.logs()), 2)


class Sandbox(Rules, unittest.TestCase):
    def make(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Demo(tmp.name + "/a.db")

    def touch(self, key, data):
        self.store.atomic("a", lambda tx: tx.put(ledger.ENTRIES, key, dict(tx.get(ledger.ENTRIES, key), **data)))

    def logs(self):
        import json, sqlite3
        with sqlite3.connect(self.store.path) as db:
            return [(k, json.loads(d)) for k, d in db.execute("SELECT id,data FROM docs WHERE col=? ORDER BY id", (ledger.LOG,))]


class Cloud(Rules, unittest.TestCase):
    def make(self):
        db = Client()
        db.collection("nutrition_v2").document("a").set(dict(goal="x"))
        return Firestore(db)

    def touch(self, key, data):
        self.store.root("a").collection(ledger.ENTRIES).document(key).update(data)

    def test_a_deleted_diary_stays_deleted(self):
        self.store.root("a").delete()
        self.assertEqual(self.log(self.meal(RICE)).status_code, 403)
        self.assertEqual((self.entries_left(), self.logs()), ([], []))

    def entries_left(self):
        return self.store.root("a").collection(ledger.ENTRIES).stream()

    def test_a_change_during_the_transaction_starts_it_over(self):
        entry = self.meal(RICE)
        key = self.log(entry).json()["id"]
        self.revise(entry, 1, dict(entry, items=[FRIED]))
        ref, tries = self.store.root("a").collection(ledger.ENTRIES).document(key), []

        def slow(tx, *args):
            result = ledger.decide(tx, *args)
            if not tries:
                ref.update(dict(origin="manual", calories=500))      # the person saves an edit on another phone right now
            tries.append(result)
            return result
        self.assertEqual(self.store.atomic("a", slow, key, True), "stale")
        self.assertEqual((tries, ref.get().to_dict()["calories"]), (["saved", "stale"], 500))

    def logs(self):
        return [(s.id, s.to_dict()) for s in self.store.root("a").collection(ledger.LOG).stream()]


class Limits(unittest.TestCase):
    def app(self, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.good, self.second = uuid.uuid4().hex, uuid.uuid4().hex
        grants = {hashlib.sha256(t.encode()).hexdigest(): dict(uid=t[:4], agent="qa", scopes=["preview", "summary:read"], expires="2099-01-01T00:00:00+00:00") for t in (self.good, self.second)}
        return TestClient(make_app(Demo(tmp.name + "/a.db"), grants, **kw))

    def ask(self, c, token):
        return c.get("/v1/summary/2026-12-01", headers={"Authorization": "Bearer " + token})

    def test_rate(self):
        c = self.app(per_minute=5)
        self.assertEqual([self.ask(c, self.good).status_code for _ in range(7)], [200]*5 + [429]*2)
        self.assertTrue(1 <= int(self.ask(c, self.good).headers["Retry-After"]) <= 60)
        self.assertEqual(self.ask(c, self.second).status_code, 200)
        guesses = [self.ask(c, uuid.uuid4().hex).status_code for _ in range(8)]
        self.assertEqual(guesses, [401]*5 + [429]*3)
        self.assertEqual(self.ask(c, self.second).status_code, 200)       # guessing does not lock anybody out

    def test_size(self):
        c = self.app()
        h = {"Authorization": "Bearer " + self.good, "Content-Type": "application/json"}
        self.assertEqual(c.post("/v1/preview", content=b"x" * 100_001, headers=h).status_code, 413)
        self.assertEqual(c.post("/v1/preview", content=(b"x" * 50_000 for _ in range(4)), headers=h).status_code, 413)      # no announced length
        ok = b'{"description":"\xe7\xb1\xb3","items":[{"name":"\xe7\xb1\xb3\xe9\xa5\xad","key":"rice_cooked","grams":100}]}'
        self.assertEqual(c.post("/v1/preview", content=iter([ok[:20], ok[20:]]), headers=h).json()["record"]["calories"], 130)


if __name__ == "__main__":
    unittest.main()
