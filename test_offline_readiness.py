"""Synthetic MCP tool -> in-process API -> fake Firestore. No external requests."""
from datetime import date
from unittest.mock import patch
import os
import unittest

import agent_mcp
import backup
import leave
from agent_api import Firestore
from test_agent_ledger import Rules, RICE
from test_leave import Google, ME
from fake_firestore import Client


class Readiness(unittest.TestCase):
    token, meal, log, today = Rules.token, Rules.meal, Rules.log, Rules.today

    def make(self):
        store = Firestore(Client())
        for uid in ("a", "b"):
            store.root(uid).set(dict(goal="demo"))
        return store

    def setUp(self):
        Rules.setUp(self)
        self.root = self.store.root("a")

    def invoke(self, fn, arg):
        # Only replace HTTP transport. Keep MCP request serialization and server authorization.
        client = self.c
        class Local:
            def __init__(self, **kw):
                self.headers = kw["headers"]
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def get(self, path):
                return client.get(path, headers=self.headers)
            def post(self, path, json):
                return client.post(path, json=json, headers=self.headers)
        with patch.dict(os.environ, DIARY_TOKEN=self.other["Authorization"].split()[1]), \
                patch.object(agent_mcp.httpx, "Client", Local):
            return fn(arg)

    def test_two_routes(self):
        meal = self.meal(RICE)
        self.assertTrue(self.log(meal).json()["created"])
        parsed = agent_mcp.MealEntry(**meal)
        self.assertEqual(self.invoke(agent_mcp.log_meal, parsed)["status"],409)
        result = self.invoke(agent_mcp.daily_summary, date.fromisoformat(self.day))
        self.assertEqual(result["result"]["calories"],195)
        other = agent_mcp.MealEntry(**self.meal(RICE))
        self.assertTrue(self.invoke(agent_mcp.log_meal, other)["result"]["created"])
        self.assertFalse(self.invoke(agent_mcp.log_meal, other)["result"]["created"])
        self.assertEqual(self.log(other.model_dump(mode="json")).status_code,409)
        self.assertEqual(self.today(), (2,390,0))

    def test_deleted_private_label(self):
        self.full.append("labels:read")
        body = dict(query="Demo", unit="ml", amount=150, personal=True)
        self.root.delete()
        with patch.object(self.store, "personal_label") as lookup:
            response = self.c.post("/v1/labels/lookup", headers=self.a, json=body)
            self.assertEqual(response.status_code, 403)
            lookup.assert_not_called()

    def test_restore_retry(self):
        meal = self.meal(RICE)
        self.log(meal)
        self.root.collection("portion_preferences").document("choice").set(dict(enabled=True))
        data = backup.load(backup.export(self.root))
        self.store.db.recursive_delete(self.root)
        self.root.set(dict(goal="preserve"))
        backup.restore(self.root,data)
        self.assertEqual(self.root.get().to_dict(),dict(goal="preserve"))
        self.assertEqual(backup.restore(self.root,data)["added"],0)
        self.assertFalse(self.root.collection("portion_preferences").document("choice").get().exists)
        self.assertEqual(self.log(meal,self.other).status_code,409)
        self.assertFalse(self.log(meal).json()["created"])
        self.assertEqual(self.today(),(1,195,0))

    def test_deleted_and_partial_cleanup(self):
        self.log(self.meal(RICE))
        self.root.delete()  # simulate interrupted recursive cleanup with child records remaining
        self.assertEqual(self.c.get("/v1/summary/"+self.day,headers=self.a).status_code,403)
        self.assertEqual(self.invoke(agent_mcp.daily_summary,date.fromisoformat(self.day))["status"],403)
        self.assertEqual(self.c.get(f"/v1/range/{self.day}/{self.day}",headers=self.a).status_code,403)
        self.assertEqual(self.log(self.meal(RICE)).status_code,403)
        google = Google()
        leave.leave(self.store.db,"k",ME,"secret-pass",send=google)
        self.assertTrue(google.deleted)
        self.assertFalse(any(p.startswith("nutrition_v2/a/") for p in self.store.db.docs))
        self.assertTrue(self.store.root("b").get().exists)
        self.assertEqual(self.log(self.meal(RICE)).status_code,403)

    def test_interrupted_restore(self):
        meal = self.meal(RICE)
        self.log(meal)
        data = backup.load(backup.export(self.root))
        self.store.db.recursive_delete(self.root)
        original = backup._restore_collection
        def stop(col, docs, tree, stats, name):
            original(col,docs,tree,stats,name)
            if name == "entries":
                raise RuntimeError("interrupted")
        with patch.object(backup,"_restore_collection",stop), self.assertRaises(RuntimeError):
            backup.restore(self.root,data)
        self.assertEqual(self.log(meal,self.other).status_code,409)
        backup.restore(self.root,data)
        self.assertEqual(self.today(),(1,195,0))
