import os
import unittest
from unittest.mock import patch
import qa_local
import auth


class LocalMode(unittest.TestCase):
    def test_normal(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(qa_local.enabled())

    def test_fail_closed(self):
        for k in qa_local.ENV:
            env = qa_local.ENV.copy()
            del env[k]
            with patch.dict(os.environ, env, clear=True), self.assertRaises(RuntimeError):
                qa_local.enabled()
        for key in (*qa_local.ENV, "GOOGLE_CLOUD_PROJECT", "GOOGLE_APPLICATION_CREDENTIALS"):
            with patch.dict(os.environ, {**qa_local.ENV, key:"invalid"}, clear=True), self.assertRaises(RuntimeError):
                qa_local.enabled()

    def test_auth_url(self):
        with patch.dict(os.environ, qa_local.ENV, clear=True):
            url = auth.call("unused", "lookup", {}, send=lambda req: req.full_url)
            self.assertEqual(url,"http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:lookup?key=demo-key")

    def test_calendar(self):
        from ui import follow_today
        state = dict(daysel="2026-12-31", plan_date="2026-12-31")
        follow_today(state, "2026-12-31")
        follow_today(state, "2027-01-01")
        self.assertEqual(state["daysel"], "2027-01-01")
        self.assertEqual(state["plan_date"], "2027-01-01")
        state.update(daysel="2026-12-30", plan_date="2026-12-30")
        follow_today(state, "2027-01-02")
        self.assertEqual(state["daysel"], "2026-12-30")
        self.assertEqual(state["plan_date"], "2026-12-30")

    def test_local_clock(self):
        with patch.dict(os.environ, {**qa_local.ENV, "NUTRITION_QA_NOW":"2027-01-01T00:10:00+08:00"}, clear=True):
            self.assertEqual(qa_local.clock("Asia/Shanghai").day, 1)
            self.assertEqual(qa_local.clock("America/Montevideo").day, 31)
