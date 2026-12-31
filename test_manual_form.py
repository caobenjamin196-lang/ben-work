"""Exercise real form validation and the save boundary with fake widgets."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch


class State(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


class Manual(unittest.TestCase):
    def setUp(self):
        mocks = {name: MagicMock() for name in (
            "streamlit", "browser", "evidence", "companions", "reliability", "budgets",
            "loader", "stage", "meal_reuse", "quick", "ui")}
        spec = importlib.util.spec_from_file_location("page_under_test", Path(__file__).with_name("record_page.py"))
        self.page = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, mocks):
            spec.loader.exec_module(self.page)
        self.st = mocks["streamlit"]
        self.save = mocks["reliability"].save_entry
        mocks["ui"].take_saved.return_value = None
        self.ctx = dict(day="2026-01-01", tr=lambda a,b:a, entries=None, profile={}, th_key="light",
                        ai_limit=1, ai_left=lambda:1, cfg=dict(text=True), hour=22, me=dict(role="user"), removed={})
        scope = self.ctx["day"] + "snacks"
        self.st.session_state = State(kind="snacks", rec_mode="manual",
            draft=(scope, dict(food="样品", calories=150, protein=0, carbs=0, fat=0)),
            draft_meta=(scope, dict(original_food="样品", keys=["cookies"], origin="ai_db")))
        self.st.segmented_control.side_effect = lambda *a, key, **kw: self.st.session_state[key]
        self.st.checkbox.return_value = False
        self.st.text_input.return_value = "样品"
        self.columns = [MagicMock() for i in range(4)]
        self.st.columns.return_value = self.columns
        for col,n in zip(self.columns, [150.,0.,0.,0.]):
            col.number_input.return_value = n
        self.st.form_submit_button.return_value = True

    def test_manual_wins_even_with_identical_pending_estimate(self):
        self.page.render(self.ctx, dict(rows={}))
        self.save.assert_called_once()
        item = self.save.call_args.args[1]
        self.assertEqual((item["origin"],item["kind"],item["calories"]), ("manual","snacks",150))
        self.assertNotIn("keys",item)
        self.assertNotIn("draft",self.st.session_state)
        self.st.rerun.assert_called_once()

    def test_invalid_calories_keep_pending_estimate(self):
        self.columns[0].number_input.return_value = 0.
        self.page.render(self.ctx, dict(rows={}))
        self.save.assert_not_called()
        self.assertIn("draft",self.st.session_state)
        self.assertIn("kcal",self.st.warning.call_args.args[0])

    def test_failed_write_keeps_draft(self):
        self.save.side_effect = RuntimeError("unconfirmed")
        with self.assertRaises(RuntimeError):
            self.page.render(self.ctx, dict(rows={}))
        self.assertIn("draft",self.st.session_state)
        self.st.rerun.assert_not_called()
