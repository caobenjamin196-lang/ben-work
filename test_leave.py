"""Deleting an account: everything of that person goes, nothing of anybody else, and a failure can be repeated."""
import io, json, unittest
import backup, legal
import auth, leave, fake_firestore
from streamlit.testing.v1 import AppTest


class Google:
    """Stands in for Firebase sign-in."""
    def __init__(self, password="secret-pass"):
        self.password, self.calls, self.deleted, self.broken = password, [], False, False

    def __call__(self, req):
        action, body = req.full_url.split("accounts:")[1].split("?")[0], json.loads(req.data)
        self.calls.append(action)
        if action == "signInWithPassword":
            if body["password"] != self.password:
                raise auth.AuthError("INVALID_LOGIN_CREDENTIALS")
            return dict(localId="a", idToken="fresh")
        if action == "lookup":
            return dict(users=[dict(localId="a", email="ana@example.test", emailVerified=True)])
        if self.broken:
            raise auth.AuthError("NETWORK")
        assert action == "delete" and body["idToken"] == "fresh"
        self.deleted = True
        return {}


def world():
    db = fake_firestore.Client()
    for uid, email in (("a", "ana@example.test"), ("b", "beto@example.test")):
        root = db.collection("nutrition_v2").document(uid)
        root.set(dict(goal="减脂"))
        for name in ("entries", "weights", "checks", "plans", "agent_pending", "agent_requests", "agent_log", "entry_guards", "personal_foods", "something_new"):
            root.collection(name).document("x").set(dict(n=1))
        root.collection("usage").document("d").collection("requests").document("r").set(dict(n=1))      # its parent has no data
        kid = root.collection("kids").document("k")
        kid.set(dict(name="小宝"))
        kid.collection("growth").document("g").set(dict(cm=80))
        db.collection("beta_access").document(uid).set(dict(email=email))
        db.collection("beta_codes").document("code_" + uid).set(dict(used_by=uid))
        for n in "12":
            db.collection("sessions").document(uid + n).set(dict(uid=uid, email=email))
    both = ["ana@example.test", "beto@example.test"]
    db.collection("config").document("access").set(dict(emails=both))
    db.collection("config").document("verified").set(dict(emails=both))
    db.collection("config").document("bindings").set(dict(items=[dict(email=e, name="n") for e in both]))
    return db


ME = dict(uid="a", email="ana@example.test", role="user")


class Leave(unittest.TestCase):
    def test_all_of_one_and_nothing_of_the_other(self):
        db, google = world(), Google()
        before = {p: d for p, d in db.docs.items() if "/b" in p}
        leave.leave(db, "k", ME, "secret-pass", send=google)
        self.assertTrue(google.deleted)
        left = json.dumps(db.docs, ensure_ascii=False)
        self.assertNotIn("ana@", left)
        self.assertFalse([p for p in db.docs if p.startswith(("nutrition_v2/a", "sessions/a", "beta_access/a"))])
        self.assertEqual({p: d for p, d in db.docs.items() if "/b" in p and "config/bindings" not in p}, {k: v for k, v in before.items() if "config/bindings" not in k})
        self.assertIn("beto@", json.dumps(db.docs["config/bindings"]))
        self.assertEqual(db.docs["beta_codes/code_a"], dict(used_by="deleted"))

    def test_wrong_password_or_person_changes_nothing(self):
        for me, password in ((ME, "guess"), (dict(ME, uid="b"), "secret-pass")):
            db, google = world(), Google()
            before = dict(db.docs)
            self.assertRaises(auth.AuthError, leave.leave, db, "k", me, password, google)
            self.assertEqual((db.docs, google.deleted), (before, False))

    def test_leftovers_keep_the_account(self):
        db, google = world(), Google()
        real, db.recursive_delete = db.recursive_delete, lambda ref: 0          # Google's helper does not raise when a delete fails
        self.assertRaises(leave.Unfinished, leave.leave, db, "k", ME, "secret-pass", google)
        self.assertFalse(google.deleted)
        self.assertIn("beta_access/a", db.docs)
        db.recursive_delete, google.broken = real, True
        self.assertRaises(auth.AuthError, leave.leave, db, "k", ME, "secret-pass", google)
        google.broken = False
        leave.leave(db, "k", ME, "secret-pass", google)          # pressed again
        self.assertTrue(google.deleted)

    def test_backup_has_what_the_person_would_lose(self):
        db = world()
        copied = json.loads(backup.export(db.collection("nutrition_v2").document("a")))["collections"]
        self.assertLessEqual({"entries", "weights", "checks", "plans", "kids", "agent_requests", "agent_log", "personal_foods"}, {k for k, v in copied.items() if v})


PAGE = '''
import streamlit as st, fake_firestore, leave, login, auth
zh = LANG == "zh"
st.session_state.lang = LANG
if "login_notice" in st.session_state: st.success(st.session_state.login_notice); st.stop()
st.session_state.setdefault("account", dict(uid="a", email="ana@example.test", token="t"))
real = auth.call
auth.call = lambda key, action, body, locale=None, send=None: real(key, action, body, locale, fake_firestore.GOOGLE)
try: leave.page(dict(tr=lambda a, b: a if zh else b, me=dict(uid="a", email="ana@example.test", role=ROLE), db=fake_firestore.CURRENT, auth_key="k"))
finally: auth.call = real
'''


class Page(unittest.TestCase):
    def open(self, lang, role="user"):
        fake_firestore.CURRENT, fake_firestore.GOOGLE = world(), Google()
        at = AppTest.from_string(f"LANG, ROLE = {lang!r}, {role!r}\n" + PAGE, default_timeout=60).run()
        self.assertFalse(at.exception, at.exception and at.exception[0].message)
        return at

    def press(self, at, password, sure):
        at.text_input(key="leave_pw").set_value(password)
        at.checkbox(key="leave_sure").set_value(sure)
        [b for b in at.button if "leave" in str(b.key or "") or b.label in ("永久注销账号", "Eliminar mi cuenta para siempre")][-1].click().run()
        self.assertFalse(at.exception, at.exception and at.exception[0].message)
        return "nutrition_v2/a" not in fake_firestore.CURRENT.docs

    def test_page(self):
        for lang in ("zh", "es"):
            self.assertFalse(self.press(self.open(lang), "secret-pass", False))
            at = self.open(lang)
            self.assertFalse(self.press(at, "wrong", True))
            self.assertEqual(len(at.warning), 1)
            self.assertTrue(self.press(at, "secret-pass", True))
            self.assertEqual(len(at.success), 1)
            self.assertNotIn("account", at.session_state)

    def test_admin_is_told_what_to_do_first(self):
        self.assertFalse(self.open("zh", "admin").text_input)


class Legal(unittest.TestCase):
    def test_both_languages_name_everyone_who_gets_data(self):
        for text in legal.PRIVACY:
            for who in ("Firebase", "Streamlit", "DeepSeek", "Open Food Facts"):
                self.assertIn(who, text)
        self.assertEqual(*(t.count("\n- ") for t in legal.PRIVACY))
        self.assertEqual(*(t.count("\n- ") for t in legal.TERMS))


if __name__ == "__main__":
    unittest.main()
