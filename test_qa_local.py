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
