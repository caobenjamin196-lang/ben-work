import datetime as dt
from unittest import TestCase
from unittest.mock import MagicMock
from streamlit.testing.v1 import AppTest
import access_review as a
from me_page import display_name


class AccessTests(TestCase):
    def test_status(self):
        for state in ("denied","paused"):
            self.assertEqual(a.effective(state,True),state)
        self.assertEqual(a.effective("approved",False),"approved")
        self.assertEqual(a.effective("pending",True),"approved")
        self.assertEqual(a.effective("pending",False),"pending")

    def test_code(self):
        now=dt.datetime.now(a.UTC)
        later=now+dt.timedelta(hours=1)
        for state,expires,used,ok in [("paused",later,None,False),("denied",later,None,False),
                                    ("pending",now,None,False),("pending",later,"someone",False),
                                    ("pending",later,None,True)]:
            tx,request,ticket=MagicMock(),MagicMock(),MagicMock()
            request.get.return_value.to_dict.return_value=dict(email="demo",state=state)
            ticket.get.return_value.to_dict.return_value=dict(expires=expires,used_by=used)
            self.assertEqual(a.consume(tx,request,ticket,"id","demo",now),ok)
            self.assertEqual(tx.update.call_count,2 if ok else 0)

    def test_display_name(self):
        self.assertEqual(display_name({},"demo@example.org"),"demo")
        self.assertEqual(display_name({"nickname":"  小米 "},"demo@example.org"),"小米")

    def test_name_form(self):
        app=AppTest.from_string("""
from me_page import edit_name
import streamlit as st
class Root:
    def update(self,data):
        st.session_state.saved=data
edit_name(Root(),st.session_state.get("saved",{}),lambda a,b:a)
""").run()
        app.text_input[0].set_value("María")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.saved,{"nickname":"María"})
