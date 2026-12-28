"""The person's side, on the real pages: decide about what an Agent wrote, and undo it."""
import unittest
import agent_ledger as ledger
import fake_firestore
from streamlit.testing.v1 import AppTest

PAGE = '''
import datetime as dt, streamlit as st
import ahead, fake_firestore, home_page, me_page, themes
st.session_state.setdefault("lang", LANG)
zh = st.session_state.lang == "zh"
db = fake_firestore.CURRENT
root = db.collection("nutrition_v2").document("a")
prof = dict(weight=70, height=170, age=30, gender="男", goal="减脂", timezone="America/Montevideo")
ctx = dict(db=db, root=root, entries=root.collection("entries"), weights=root.collection("weights"), profile=prof, me=dict(role=ROLE, email="qa@example.test"),
    tr=lambda a, b: a if zh else b, th_key="light", T=themes.THEMES["light"], today=dt.date(2026,12,27), zone="America/Montevideo", hour=12,
    lang=st.session_state.lang, macros=dict(protein=100, carbs=180, fat=50), cfg={}, ai_left=lambda: 0, ai_spend=None, ai_limit=30,
    day="2026-12-27", removed={}, photos={})
rows = {d.id: d.to_dict() for d in ctx["entries"].stream() if not d.to_dict().get("removed")}
ctx["rows_all"] = rows
ahead.clear()
if st.session_state.get("me_sub"):
    me_page.SUBS[st.session_state.me_sub](ctx)
else:
    home_page.render(ctx, home_page.day_data(rows, "2026-12-27", prof, 1800))
'''


def row(food, kcal, **kw):
    return dict(dict(food=food, calories=kcal, protein=20, carbs=10, fat=5, kind="lunch", date="2026-12-27", created="2026-12-27T12:00:00+00:00",
                     origin="agent", agent_id="claw", agent_request=food), **kw)


class Inbox(unittest.TestCase):
    def setUp(self):
        self.db = fake_firestore.CURRENT = fake_firestore.Client()
        self.root = self.db.collection("nutrition_v2").document("a")
        self.addCleanup(delattr, fake_firestore, "CURRENT")

    def act(self, action, *args):
        return ledger.in_cloud(self.db, self.root, action, *args)

    def open(self, lang="zh", role="user", **state):
        at = AppTest.from_string(f"LANG, ROLE = {lang!r}, {role!r}\n" + PAGE, default_timeout=60)
        for k, v in state.items():
            at.session_state[k] = v
        return self.ok(at.run())

    def ok(self, at):
        self.assertFalse(at.exception, at.exception and at.exception[0].message)
        return at

    def entries(self):
        return {d.id: d.to_dict() for d in self.root.collection("entries").stream()}

    def test_nothing_waiting_shows_nothing(self):
        at = self.open()
        self.assertFalse([b for b in at.button if (b.key or "").startswith("agent_")])

    def test_decide_on_home(self):
        for lang in ("zh", "es"):
            for key, food in (("炸鸡", "炸鸡"), ("x", "<b>x</b>")):
                self.act(ledger.submit, key + lang, row(food, 165), ["“炸鸡”按“鸡胸肉”计算，请核对"])
            at = self.open(lang)
            self.assertIn("165 kcal", "".join(h.proto.body for h in at.get("html")))
            page = "".join(h.proto.body for h in at.get("html"))
            self.assertLess(page.index("1,800"), page.index("165 kcal"))      # below the scene, which would cover it
            self.assertNotIn("<b>x</b>", "".join(h.proto.body for h in at.get("html")))
            self.assertNotIn("炸鸡" + lang, self.entries())
            self.ok(at.button(key="agent_yes_炸鸡" + lang).click().run())
            self.assertEqual(len(at.success), 1)
            self.assertIn("user_confirmed", self.entries()["炸鸡" + lang])
            self.ok(at.button(key="agent_no_x" + lang).click().run())
            self.assertNotIn("x" + lang, self.entries())
            self.assertFalse([b for b in at.button if (b.key or "").startswith("agent_")])

    def test_link_to_history_and_undo(self):
        self.act(ledger.submit, "e", row("米饭", 195))
        self.act(ledger.revise, "e", "claw", "t", 1, row("米饭两碗", 390))
        self.act(ledger.submit, "p", row("炸鸡", 165), ["?"])
        at = self.ok(self.open().button(key="agent_all").click().run())
        self.assertEqual(at.session_state["me_sub"], "agent")
        undo = [b for b in at.button if (b.key or "").startswith("agent_undo_")]
        self.assertEqual(len(undo), 2)
        self.ok(undo[1].click().run())          # the older one would lose the newer change
        self.assertEqual((len(at.warning), self.entries()["e"]["calories"]), (1, 390))
        self.ok(at.button(key=undo[0].key).click().run())
        self.assertEqual((len(at.success), self.entries()["e"]["calories"]), (1, 195))

    def test_a_failure_is_told_and_home_still_opens(self):
        self.act(ledger.submit, "p", row("炸鸡", 165), ["?"])
        at = self.open()
        real, self.db.transaction = self.db.transaction, None
        self.ok(at.button(key="agent_yes_p").click().run())
        self.db.transaction = real
        self.assertEqual((len(at.warning), self.entries()), (1, {}))
        self.assertTrue(at.button(key="agent_yes_p"))


if __name__ == "__main__":
    unittest.main()
