import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import auth
import login


class VerificationTest(unittest.TestCase):
    def test_delivery_timeout_preserves_account(self):
        def send(req):
            if "signUp" in req.full_url:
                return dict(localId="u",idToken="test")
            raise auth.AuthError("NETWORK")
        result = auth.sign_up("test","demo@example.org","password",send=send)
        self.assertEqual(result["verification_error"],"NETWORK")
        self.assertEqual(result["localId"],"u")

    def test_verification_is_bound_to_account(self):
        pending=dict(token="test",email="demo@example.org",uid="u")
        user=dict(localId="u",email=pending["email"],emailVerified=True)
        def lookup(req):
            return {"users":[user]}
        self.assertTrue(auth.check_verified("key",pending,lookup))
        user["emailVerified"]="false"
        self.assertFalse(auth.check_verified("key",pending,lookup))
        user["emailVerified"]=True
        for field in ("localId","email","disabled"):
            before=user.copy()
            user[field]="other"
            with self.assertRaises(auth.AuthError):
                auth.check_verified("key",pending,lookup)
            user=before

    def test_retry_then_verify(self):
        app = AppTest.from_string("""
import login,streamlit as st
from unittest.mock import MagicMock
a = login.gate(MagicMock(),dict(FIREBASE_WEB_API_KEY="demo",REGISTRATION="open"))
st.success(a["role"])
""")
        with patch.object(login,"sign_up",return_value=dict(localId="u",idToken="fake",verification_error="NETWORK")), \
             patch.object(login,"check_verified",side_effect=[False,False,True]), \
             patch.object(login,"resend_verification") as send, \
             patch.object(login,"new_session",return_value="test") as new, \
             patch.object(login,"resume",side_effect=lambda s,t: dict(uid="u",email="demo@example.org",email_verified=True) if t=="test" else None), \
             patch.object(login.browser,"keep_login"):
            app.session_state["memory"] = {}
            app.run()
            for field in app.text_input:
                if field.key.startswith("up_"):
                    field.set_value("demo@example.org" if field.key=="up_email" else "password")
            app.button[1].click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.warning)
            app.button[0].click().run()
            new.assert_not_called()
            app.button[1].click().run()
            send.assert_called_once()
            new.assert_not_called()
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.success[0].value,"user")
            new.assert_called_once()
            self.assertNotIn("pending_verify",app.session_state)
