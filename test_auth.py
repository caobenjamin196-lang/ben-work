import io
import json
import unittest
import urllib.error
from unittest.mock import patch

import auth


class FakeDoc:
    def __init__(self, store, key):
        self.store, self.key = store, key

    def set(self, data):
        self.store[self.key] = dict(data)

    def delete(self):
        self.store.pop(self.key, None)

    def get(self):
        doc = self

        class Snap:
            exists = doc.key in doc.store

            def to_dict(self):
                return dict(doc.store[doc.key])
        return Snap()


class FakeCollection:
    def __init__(self):
        self.store = {}

    def document(self, key):
        return FakeDoc(self.store, key)


class Recorder:
    """Stands in for urllib: records requests, answers from a script."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, req):
        action = req.full_url.split("accounts:")[1].split("?")[0]
        self.calls.append((action, json.loads(req.data), dict(req.header_items())))
        return self.answers[action]


class EmailTest(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(auth.clean_email("  Ben@Example.COM "), "ben@example.com")
        for bad in ["", "ben", "ben@", "a b@x.com", "ben@example", "x" * 300 + "@a.com"]:
            self.assertRaises(auth.AuthError, auth.clean_email, bad)


class FlowTest(unittest.TestCase):
    def test_sign_up_sends_verification_in_locale(self):
        rec = Recorder({"signUp": {"idToken": "tok", "localId": "u1"}, "sendOobCode": {}})
        auth.sign_up("K", "Ana@x.com", "longpassword", "es-419", rec)
        self.assertEqual([c[0] for c in rec.calls], ["signUp", "sendOobCode"])
        self.assertEqual(rec.calls[0][1]["email"], "ana@x.com")
        self.assertEqual(rec.calls[1][1], {"requestType": "VERIFY_EMAIL", "idToken": "tok"})
        self.assertEqual(rec.calls[1][2]["X-firebase-locale"], "es-419")

    def test_weak_password_never_calls_server(self):
        rec = Recorder({})
        self.assertRaises(auth.AuthError, auth.sign_up, "K", "a@x.com", "short", None, rec)
        self.assertEqual(rec.calls, [])

    def test_sign_in_reports_verification(self):
        for flag in (True, False):
            rec = Recorder({"signInWithPassword": {"idToken": "t", "localId": "u9"},
                            "lookup": {"users": [{"email": "A@x.com", "emailVerified": flag}]}})
            self.assertEqual(auth.sign_in("K", "a@x.com", "pw", rec), ("u9", "a@x.com", flag, "t"))

    def test_http_error_code_is_extracted(self):
        body = io.BytesIO(json.dumps({"error": {"message": "WEAK_PASSWORD : Password should be at least 6 characters"}}).encode())
        err = urllib.error.HTTPError("u", 400, "bad", {}, body)
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(auth.AuthError) as ctx:
                auth.call("K", "signUp", {})
        self.assertEqual(ctx.exception.code, "WEAK_PASSWORD")

    def test_network_error(self):
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(auth.AuthError) as ctx:
                auth.call("K", "lookup", {})
        self.assertEqual(ctx.exception.code, "NETWORK")

    def test_reset_hides_unknown_email(self):
        def missing(req):
            raise auth.AuthError("EMAIL_NOT_FOUND")
        auth.reset_password("K", "nobody@x.com", send=missing)  # no exception
        def limited(req):
            raise auth.AuthError("TOO_MANY_ATTEMPTS_TRY_LATER")
        self.assertRaises(auth.AuthError, auth.reset_password, "K", "a@x.com", None, limited)


class SessionTest(unittest.TestCase):
    def test_roundtrip_and_logout(self):
        col = FakeCollection()
        token = auth.new_session(col, "u1", "a@x.com", now=1000)
        self.assertNotIn(token, col.store)  # only the digest is stored
        self.assertEqual(auth.resume(col, token, now=2000)["uid"], "u1")
        auth.end_session(col, token)
        self.assertIsNone(auth.resume(col, token, now=2000))

    def test_expiry_and_garbage(self):
        col = FakeCollection()
        token = auth.new_session(col, "u1", "a@x.com", now=0)
        self.assertIsNone(auth.resume(col, token, now=auth.SESSION_DAYS * 86400 + 1))
        for bad in [None, "", "short", "x" * 500, 123]:
            self.assertIsNone(auth.resume(col, bad))

    def test_tokens_are_unique(self):
        col = FakeCollection()
        self.assertEqual(len({auth.new_session(col, "u", "e") for _ in range(50)}), 50)


class RoleTest(unittest.TestCase):
    def test_invite_default(self):
        s = {"ADMIN_EMAILS": ["Boss@x.com"], "ALLOWED_EMAILS": ["friend@x.com"]}
        self.assertEqual(auth.role("boss@x.com", s), "admin")
        self.assertEqual(auth.role("friend@x.com", s), "user")
        self.assertIsNone(auth.role("stranger@x.com", s))
        self.assertIsNone(auth.role("a@x.com", {}))

    def test_open(self):
        self.assertEqual(auth.role("anyone@x.com", {"REGISTRATION": "open"}), "user")


if __name__ == "__main__":
    unittest.main()
