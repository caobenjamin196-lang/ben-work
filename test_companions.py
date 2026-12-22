import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree
import auth
import backup
import companions as c
import loader
import login
import me_page
import themes
import ui


class State(dict):
    __setattr__ = dict.__setitem__


class CompanionTests(unittest.TestCase):
    def test_identity(self):
        for key in ("light", "power", "balance", "nourish", "kids"):
            self.assertEqual(c.identity(key), key)
            self.assertEqual(c.identity(key, True), "dog")
            self.assertIn(c.pose(key, action="scan"), loader.html(key, ["ok"]))
            self.assertIn("dog_scan", loader.html(key, ["ok"], admin=True))
            ElementTree.parse(Path("static") / c.path(key))
        for key in ("dog", None, "../dog", []):
            self.assertEqual(c.identity(key), "balance")
        self.assertNotEqual(themes.pick({"theme":"dog"}, False), "dog")
        self.assertNotIn("dog_", c.gallery(False, lambda a,b:b))
        self.assertNotIn("<script>", ui.head("<script>"))

    def test_admin_page(self):
        panel = MagicMock()
        me_page.s_admin({"me":{"role":"user"}, "admin_panel":panel})
        panel.assert_not_called()

    def test_expiry(self):
        col = MagicMock()
        col.document.return_value.get.return_value.to_dict.return_value = dict(uid="a", expires=100)
        self.assertIsNone(auth.resume(col, "x"*30, now=100))

    def test_session_refresh(self):
        prior = dict(email="a@example.com", uid="test", token="x"*32)
        settings = dict(ADMIN_EMAILS=[prior["email"]], FIREBASE_WEB_API_KEY="demo")
        for doc in (None, prior, dict(prior, email_verified=True)):
            state = State(account=prior, private="demo")
            with patch.object(login, "st") as st, patch.object(login, "resume", return_value=doc), patch.object(login,"language_picker",side_effect=StopIteration):
                st.session_state = state
                if doc and doc.get("email_verified"):
                    self.assertEqual(login.gate(MagicMock(),settings)["role"],"admin")
                else:
                    with self.assertRaises(StopIteration):
                        login.gate(MagicMock(),settings)
                    self.assertNotIn("private", state)

    def test_backup_preflight(self):
        for group in ({"entries":{"a/b/c":{"data":{}}}}, {"sessions":{}}, {"kids":{"kid":{"data":{}, "sub":{"unknown":{}}}}}):
            root = MagicMock()
            with self.assertRaises(ValueError):
                backup.restore(root, {"profile":{"name":"test"}, "collections":group})
            self.assertFalse(root.mock_calls)


class PersonalizationTests(unittest.TestCase):
    def test_avatar_rules(self):
        for setting in ("auto","dog","../bad",None,[]):
            self.assertEqual(c.chosen("light",dict(avatar=setting)),"light")
        for key in c.OPTIONS:
            profile = dict(avatar=key)
            self.assertEqual(c.chosen("power",profile),key)
            self.assertIn(c.pose(key,action="scan"),loader.html("light",["ok"],profile=profile))
            self.assertIn("dog_scan",loader.html("light",["ok"],profile=profile,admin=True))

    def test_picker(self):
        from streamlit.testing.v1 import AppTest
        app=AppTest.from_string("""
import streamlit as st
from me_page import avatar_picker
class Root:
    def update(self,data):
        st.session_state.changes=data
avatar_picker(Root(),st.session_state.get("changes",{}),"light",lambda a,b:a)
""").run()
        self.assertEqual(len(app.button),6)
        for key in ("power","auto"):
            app.button(key="avatar_"+key).click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state.changes,{"avatar":key})
