import unittest
from unittest.mock import MagicMock
from streamlit.testing.v1 import AppTest
import meal_reuse as m
from plan_page import distinct_scopes

A=dict(food="米饭",calories=210,protein=4,carbs=44,fat=1,kind="lunch",date="2026-12-20",created="old",keys=["rice_cooked"])

class PhaseTwo(unittest.TestCase):
    def test_actual_only(self):
        actual=m.history([A,dict(A,kind="exercise"),dict(A,removed=True),dict(A,date="2026-12-22")],"2026-12-21","lunch")
        self.assertEqual(len(actual["2026-12-20"]),1)
        item=m.scale(actual["2026-12-20"][0],.5)
        self.assertEqual(item["calories"],105)
        self.assertEqual(item["keys"],A["keys"])
        self.assertNotIn("created",item)
        self.assertNotIn("date",item)
        self.assertEqual(A["calories"],210)

    def test_atomic_and_stable(self):
        db,entries=MagicMock(),MagicMock()
        ctx=dict(db=db,entries=entries,day="2026-12-21",rows_all={})
        for _ in range(2):
            m.save_copy(ctx,"breakfast",[A,A])
        ids=[c.args[0] for c in entries.document.call_args_list]
        self.assertEqual(ids[:2],ids[2:])
        self.assertNotEqual(ids[0],ids[1])
        self.assertEqual(db.batch.return_value.commit.call_count,2)
        self.assertEqual(db.batch.return_value.create.call_args.args[1]["date"],ctx["day"])

    def test_unique_scopes(self):
        ds=[dict(date=str(i),meals={"lunch":{}}) for i in range(7)]
        self.assertEqual(set(distinct_scopes(ds,0,"0",{})),{0,2})
        self.assertEqual(set(distinct_scopes(ds,6,"0",{})),{0,2})
        self.assertEqual(set(distinct_scopes(ds,6,"6",{})),{0})
        self.assertFalse(distinct_scopes(ds,6,"6",{("6","lunch")}))

    def test_picker(self):
        at=AppTest.from_string("""
import meal_reuse as m
from test_phase_two import A
from unittest.mock import MagicMock
import streamlit as st
r=MagicMock()
r.update.side_effect=lambda data:st.session_state.update(saved=data)
m.render(dict(root=r,profile={},tr=lambda a,b:a,day="2026-12-21",rows_all={"a":A,"b":dict(A,date="2026-12-21")}),"lunch","午餐")
""").run()
        self.assertFalse(at.exception)
        self.assertFalse(at.checkbox[0].value)
        at.selectbox[0].select("save").run()
        self.assertFalse(at.exception)
        at.text_input[0].set_value("午饭").run()
        at.button[-1].click().run()
        self.assertFalse(at.exception)
        self.assertEqual(next(iter(at.session_state.saved.values()))["name"],"午饭")

    def test_yesterday_language(self):
        for text in ("跟昨天一样，多加一个蛋","Lo mismo que ayer, con un huevo"):
            self.assertEqual(m.yesterday_context(text,[A],"2026-12-21","lunch"),["米饭"])
            self.assertEqual(m.yesterday_context(text,[A],"2026-12-21","dinner"),[])
        self.assertIsNone(m.yesterday_context("牛肉",[A],"2026-12-21","lunch"))

    def test_undo_only_unchanged_docs(self):
        db,entries=MagicMock(),MagicMock()
        m.undo(dict(db=db,entries=entries),[("first",1),("second",2)])
        self.assertEqual(db.batch.return_value.update.call_count,2)
        for call in db.batch.return_value.update.call_args_list:
            self.assertEqual(call.args[1],{"removed":True})
            self.assertIsNotNone(call.kwargs["option"])
        db.batch.return_value.commit.assert_called_once()
