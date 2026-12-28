"""app.py from the login page to a deleted account, on a stand-in database: catches wiring that page tests cannot see."""
import io, json, unittest, urllib.request
from pathlib import Path
from unittest.mock import patch
import agent_ledger as ledger
import boot, fake_firestore
from streamlit.testing.v1 import AppTest

EMAIL, PASSWORD = "ana@example.test", "only-for-this-test"


class Whole(unittest.TestCase):
    def setUp(self):
        self.db, self.gone = fake_firestore.Client(), []

        def google(req, *_, **__):
            url = req if isinstance(req, str) else req.full_url
            assert "identitytoolkit" in url, "nothing else may be contacted: " + url
            action = url.split("accounts:")[1].split("?")[0]
            if action == "delete":
                self.gone.append(1)
            user = dict(localId="u1", email=EMAIL, emailVerified=True)
            return io.BytesIO(json.dumps(dict(localId="u1", idToken="t", users=[user])).encode())
        for p in (patch.object(boot, "database", lambda *_: self.db), patch.object(urllib.request, "urlopen", google)):
            p.start()
            self.addCleanup(p.stop)

    def ok(self, at):
        self.assertFalse(at.exception, at.exception and (at.exception[0].message, at.exception[0].stack_trace[-4:]))
        return at

    def click(self, at, label=None, key=None):
        found = [b for b in at.button if (b.key == key if key else b.label == label)]
        self.assertTrue(found, (label or key, [b.label for b in at.button]))
        return self.ok(found[0].click().run())

    def test_from_login_to_goodbye(self):
        for lang, say in (("zh", lambda a, b: a), ("es", lambda a, b: b)):
            self.db.docs.clear()
            self.gone.clear()
            at = AppTest.from_file(str(Path(__file__).parent / "app.py"), default_timeout=90)
            at.secrets.update(FIREBASE_WEB_API_KEY="k", FIREBASE_JSON="{}", REGISTRATION="open", AI_DAILY_LIMIT=0)
            at.session_state["memory"] = dict(token=None, lang=lang, email=None)
            self.ok(at.run())
            self.assertIn("DeepSeek", "".join(m.value for m in at.markdown))        # the policy can be read before signing in
            at.text_input(key="in_email").set_value(EMAIL)
            at.text_input(key="in_pw").set_value(PASSWORD)
            self.click(at, say("登录", "Entrar"))
            def fill():         # by position: outside a run the test tool formats options in Chinese
                for label, value in ((say("主要目标", "Objetivo"), 2), (say("性别", "Sexo"), 1), (say("日常活动量（不含专门运动）", "Actividad diaria (sin ejercicio)"), 1), (say("所在时区", "Zona horaria"), 0)):
                    next(w for w in at.selectbox if w.label == label).select_index(value)
                for label, value in ((say("年龄", "Edad"), 30), (say("身高 (cm)", "Altura (cm)"), 165), (say("体重 (kg)", "Peso (kg)"), 60.0)):
                    next(w for w in at.number_input if w.label == label).set_value(value)
            root = self.db.collection("nutrition_v2").document("u1")
            fill()
            self.click(at, say("生成我的专属方案", "Crear mi plan"))
            self.assertFalse(root.get().exists, "a profile without consent")
            fill()
            at.checkbox(key="legal_ok").check()
            self.click(at, say("生成我的专属方案", "Crear mi plan"))
            self.assertEqual(root.get().to_dict()["consent"]["lang"], lang)

            import qa_local
            day = qa_local.clock(root.get().to_dict()["timezone"]).date().isoformat()
            row = dict(food="炸鸡", calories=165, protein=30, carbs=0, fat=4, kind="lunch", date=day, created=day + "T12:00:00+00:00", origin="agent", agent_id="claw", agent_request="f")
            ledger.in_cloud(self.db, root, ledger.submit, "p", row, ["?"])
            if lang == "zh":
                self.click(at, key="sync_data")
                self.click(at, key="agent_yes_p")
                self.assertTrue(root.collection("entries").document("p").get().exists)
                self.assertFalse([b for b in at.button if b.key == "agent_yes_p"])
            for sub in ("agent", "about", "backup", "leave"):
                at.session_state["nav_next"], at.session_state["me_sub"] = "me", sub
                self.ok(at.run())
            at.text_input(key="leave_pw").set_value(PASSWORD)
            at.checkbox(key="leave_sure").check()
            self.click(at, say("永久注销账号", "Eliminar mi cuenta para siempre"))
            self.assertTrue(self.gone)
            self.assertFalse([p for p in self.db.docs if "u1" in p or p.startswith("sessions/")], self.db.docs)
            self.assertTrue(at.text_input(key="in_email"))


if __name__ == "__main__":
    unittest.main()
