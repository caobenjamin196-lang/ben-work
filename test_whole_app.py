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
            user = dict(localId=self.uid, email=self.email, emailVerified=True)
            return io.BytesIO(json.dumps(dict(localId=self.uid, idToken="token-"+self.uid, users=[user])).encode())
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

    def sessions(self, admin=False):
        for lang, say in (("zh", lambda a, b: a), ("es", lambda a, b: b)):
            self.uid, self.email = "u1", EMAIL
            self.db.docs.clear()
            self.gone.clear()
            at = AppTest.from_file(str(Path(__file__).parent / "app.py"), default_timeout=90)
            at.secrets.update(FIREBASE_WEB_API_KEY="k", FIREBASE_JSON="{}", REGISTRATION="open", AI_DAILY_LIMIT=0)
            if admin:
                at.secrets.update(ADMIN_EMAILS=[EMAIL])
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
            # AppTest evaluates widget formatters on the test thread between runs.
            import streamlit as st
            before = st.session_state.get("lang")
            st.session_state["lang"] = lang
            try:
                yield at, root, day, say, lang
            finally:
                if before is None:
                    st.session_state.pop("lang", None)
                else:
                    st.session_state["lang"] = before

    def test_public_version_does_not_open_database(self):
        at = AppTest.from_file(str(Path(__file__).parent / "app.py"), default_timeout=30)
        at.query_params["qa_version"] = "1"
        at.secrets.update(FIREBASE_WEB_API_KEY="test", FIREBASE_JSON="{}")
        with patch.object(boot, "database", side_effect=AssertionError("version opened database")):
            self.ok(at.run())
        self.assertRegex(at.code[0].value, r"^nutrition-[0-9a-f]{16}$")
        self.assertFalse(at.text_input)

    def test_verified_label_round_trip(self):
        import meal_parse, personal_foods
        for at, root, day, say, lang in self.sessions():
            scope = day + "snacks"
            draft = dict(food="Sample Crisp 50g", calories=220, protein=5, carbs=32, fat=8)
            at.session_state["nav_next"] = "rec"
            at.session_state["rec_kind"] = "snacks"
            at.session_state["rec_mode"] = "manual"
            at.session_state["draft"] = (scope, draft)
            at.session_state["draft_meta"] = (scope, dict(original_food=draft["food"], origin="ai"))
            self.ok(at.run())
            self.ok(next(w for w in at.checkbox if (w.key or "").startswith("pending_")).check().run())
            save_label = next(w for w in at.checkbox if (w.key or "").endswith("label"))
            self.assertFalse(save_label.value)
            save_label.check()
            for field, value in dict(calories=205., protein=4., carbs=27., fat=9.).items():
                next(w for w in at.number_input if (w.key or "").endswith(field)).set_value(value)
            self.click(at, say("确认记下", "Guardar"))
            rows = [r.to_dict() for r in root.collection("entries").stream()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["ai_gap"], dict(calories=15, protein=1, carbs=5, fat=-1))
            labels = personal_foods.library({"root": root})
            self.assertEqual(len(labels), 1)
            reply = json.dumps(dict(items=[dict(name="Sample Crisp", grams=50, key="", kcal=220,
                                                protein=5, carbs=32, fat=8)]))
            food = meal_parse.read(reply, draft["food"], lang, foods=labels)[0]
            self.assertEqual([food[k] for k in ("calories", "protein", "carbs", "fat")], [205, 4, 27, 9])

    def test_exercise_estimate_round_trip(self):
        import record_page
        for at, root, day, say, lang in self.sessions():
            at.secrets.update(DEEPSEEK_API_KEY="k", AI_DAILY_LIMIT=5)
            replies = [dict(items=[dict(move="run", name="Trote", minutes=45)]),         # a duration nobody wrote
                       dict(items=[dict(move="split_squat", name="Prueba A", reps=100, kg=5, minutes=70),
                                   dict(move="bridge", name="Prueba B", reps=100, kg=20, minutes=40)])]
            asked = []

            def ask(cfg, prompt, *_, **__):
                asked.append(prompt)
                return json.dumps(replies[len(asked) - 1])

            def estimate(text):
                next(w for w in at.text_input if (w.key or "").startswith("desc")).set_value(text)
                self.ok(at.run())
                self.click(at, key="estimate_" + day + "exercise")

            at.session_state["nav_next"] = "rec"
            at.session_state["rec_kind"] = "exercise"
            self.ok(at.run())
            self.ok(next(w for w in at.get("button_group") if (w.key or "").startswith("activity_")).set_value("other").run())
            with patch.object(record_page, "ask", ask):
                estimate(say("跑步", "Trote"))
                self.assertNotIn("draft", at.session_state)
                self.assertTrue(any(say("做了多久", "Cuánto duró") in w.value for w in at.warning), [w.value for w in at.warning])
                estimate(say("分腿蹲 5 公斤 100 次，臀桥 20 公斤 100 次", "sentadilla búlgara 5 kg 100 reps, puente 20 kg 100 reps"))
            self.assertEqual(len(asked), 2)
            kcal = at.session_state["draft"][1]["burned"]
            self.assertTrue(25 <= kcal <= 60, kcal)         # 60 kg
            self.assertTrue(any("2024 Compendium" in c.value for c in at.caption))
            self.click(at, say("确认记下", "Guardar"))
            record, = root.collection("entries").stream()
            row = record.to_dict()
            self.assertEqual((row["origin"], row["kind"], row["burned"], len(row["moves"])), ("moves", "exercise", kcal, 2))
            self.assertIn("Prueba A 5 kg 100", row["food"])
            self.click(at, key="edit_row_" + record.id)
            self.assertTrue(any("5 MET" in c.value for c in at.caption))
            at.number_input(key="edit" + record.id + "burned").set_value(50.)
            self.click(at, say("保存修改", "Guardar cambios"))
            row = root.collection("entries").document(record.id).get().to_dict()
            self.assertEqual((row["burned"], row["origin"], row["ai_burned"]), (50, "manual", kcal))
            at.session_state["nav_next"] = "home"
            self.ok(at.run())
            self.assertTrue(any("50 kcal" in h.proto.body for h in at.get("html")))

    def test_account_switch_isolation(self):
        import personal_foods
        for at, first, day, say, lang in self.sessions():
            name = "QA Sample 50g"
            meal = dict(food=name, calories=205, protein=4, carbs=27, fat=9)
            label = personal_foods.from_entry(name, meal)
            personal_foods.save(first, label)
            first.collection("entries").document("first-only").set(dict(
                meal, kind="snacks", date=day, created=day + "T12:00:00+00:00", origin="manual"))
            at.session_state["nav_next"] = "me"
            self.ok(at.run())
            at.session_state["draft"] = (day + "snacks", meal)
            at.session_state["draft_meta"] = (day + "snacks", dict(original_food=name))
            self.click(at, key="me_logout")
            for key in ("draft", "draft_meta"):
                self.assertNotIn(key, at.session_state)
            self.uid, self.email = "u2", "second@example.test"
            second = self.db.collection("nutrition_v2").document(self.uid)
            second.set(dict(first.get().to_dict(), email=self.email))
            at.text_input(key="in_email").set_value(self.email)
            at.text_input(key="in_pw").set_value(PASSWORD)
            self.click(at, say("登录", "Entrar"))
            self.assertFalse(any(name in h.proto.body for h in at.get("html")))
            self.assertFalse(personal_foods.library({"root": second}))
            at.session_state["nav_next"] = "rec"
            at.session_state["rec_kind"] = "snacks"
            at.session_state["rec_mode"] = "manual"
            self.ok(at.run())
            field = next(w for w in at.text_input if (w.key or "").startswith("manual_"))
            self.assertNotEqual(field.value, name)
            field.set_value("Second sample")
            next(w for w in at.number_input if (w.key or "").endswith("calories")).set_value(110.)
            self.click(at, say("确认记下", "Guardar"))
            self.assertEqual([r.to_dict()["food"] for r in second.collection("entries").stream()], ["Second sample"])
            self.assertEqual([r.id for r in first.collection("entries").stream()], ["first-only"])
            self.assertEqual(len(personal_foods.library({"root": first})), 1)

    def test_manual_round_trip(self):
        for at, root, day, say, lang in self.sessions():
            scope = day + "snacks"
            at.session_state["nav_next"] = "rec"
            at.session_state["rec_kind"] = "snacks"
            at.session_state["rec_mode"] = "manual"
            at.session_state["draft"] = (scope, dict(food="Test", calories=150, protein=0, carbs=0, fat=0))
            at.session_state["draft_meta"] = (scope, dict(original_food="Test", keys=["cookies"], origin="ai_db"))
            self.ok(at.run())
            entries = root.collection("entries")
            def add(kcal):
                next(w for w in at.text_input if (w.key or "").startswith("manual_")).set_value("Test")
                next(w for w in at.number_input if (w.key or "").endswith("calories")).set_value(kcal)
                self.click(at, say("确认记下", "Guardar"))

            add(0.)
            self.assertTrue(at.warning)
            self.assertIn("draft", at.session_state)
            self.assertEqual(list(entries.stream()), [])
            add(150.)
            self.assertNotIn("draft", at.session_state)
            record, = entries.stream()
            ref = entries.document(record.id)
            self.assertEqual(record.to_dict()["origin"], "manual")
            self.assertNotIn("keys", record.to_dict())
            add(150.)
            self.assertEqual(len(list(entries.stream())), 1)
            self.assertTrue(any("10" in msg.value for msg in at.info))
            self.ok(at.run())
            self.click(at, key="edit_row_" + record.id)
            at.number_input(key="edit" + record.id + "calories").set_value(175.)
            self.click(at, say("保存修改", "Guardar cambios"))
            self.assertEqual(ref.get().to_dict()["calories"], 175)
            self.click(at, key="edit_row_" + record.id)
            self.ok(at.checkbox(key="check" + record.id).check().run())
            self.click(at, key="remove" + record.id)
            self.assertTrue(ref.get().to_dict()["removed"])
            self.click(at, key="restore" + record.id)
            self.assertFalse(ref.get().to_dict()["removed"])
            self.assertEqual(len(list(entries.stream())), 1)

    def test_preferences_in_profile(self):
        for at, root, day, say, lang in self.sessions():
            at.session_state["nav_next"] = "me"
            self.ok(at.run())
            self.click(at, key="me_portions")
            doc = root.collection("portion_preferences").document("current")
            self.assertFalse(doc.get().exists)
            self.ok(next(w for w in at.checkbox if (w.key or "").endswith("opt")).check().run())
            self.click(at, say("启用常用量", "Activar preferencias"))
            self.assertEqual(doc.get().to_dict()["items"], {})
            next(w for w in at.text_input if w.label == say("杯碗名称","Nombre del recipiente")).set_value("Taza")
            next(w for w in at.number_input if "ml" in w.label).set_value(240.)
            self.click(at, say("保存容量","Guardar volumen"))
            cup, = doc.get().to_dict()["items"].values()
            self.assertEqual((cup["name"],cup["amount"]), ("Taza",240.))
            self.assertFalse(self.db.document("nutrition_v2/u2/portion_preferences/current").get().exists)
            at.session_state["nav_next"] = "rec"
            at.session_state["rec_mode"] = "label"
            self.ok(at.run())
            def amount():
                return next(w for w in at.number_input if w.label.endswith("(ml)"))
            self.assertEqual(amount().value, 200.)
            self.ok(next(w for w in at.selectbox if "pick" in (w.key or "")).select_index(0).run())
            self.assertEqual(amount().value, 240.)
            self.ok(amount().set_value(210.).run())
            self.click(at, say("只保存这个规格的常用量","Guardar solo esta presentación"))
            self.assertEqual(amount().value, 210.)
            self.ok(at.run())
            self.assertEqual(amount().value, 210.)
            self.assertEqual(list(root.collection("entries").stream()), [])
            self.click(at, say("确认记下", "Guardar"))
            entry, = root.collection("entries").stream()
            self.assertIn("210 ml", entry.to_dict()["food"])
            self.assertEqual(entry.to_dict()["calories"], 130.2)
            self.assertEqual(amount().value, 200.)
            at.session_state["nav_next"] = "me"
            at.session_state["me_sub"] = "portions"
            self.ok(at.run())
            self.ok(next(w for w in at.checkbox if (w.key or "").endswith("sure")).check().run())
            self.click(at, say("关闭并清除","Desactivar y borrar"))
            self.assertFalse(doc.get().exists)
            unchanged, = root.collection("entries").stream()
            self.assertEqual(unchanged.to_dict(), entry.to_dict())

    def test_local_alias_count(self):
        import portion_memory as pm
        for at, root, day, say, lang in self.sessions():
            product=dict(name="Test cookies",unit="g",base=100,values=[400,6,60,15],barcode="")
            root.collection("personal_foods").document("cookie").set(product)
            target=pm.token("personal","cookie",product["name"],"g",100,product["values"])
            state=pm.transition({},None,"enable")
            pref=dict(type="product",name=say("饼干","galletas"),amount=25.,unit="g",product=target)
            doc=root.collection("portion_preferences").document("current")
            doc.set(pm.transition(state,state["revision"],"save",pref))
            at.session_state["nav_next"]="rec"
            at.session_state["rec_kind"]="snacks"
            at.session_state["rec_mode"]="again"
            self.ok(at.run())
            query=next(w for w in at.text_input if (w.key or "").startswith("usual_"))
            self.ok(query.set_value(say("今天吃了九块饼干","Hoy comí 9 unidades de galletas")).run())
            self.assertFalse(any(b.key and b.key.startswith("habit_") for b in at.button))
            grams=next(w for w in at.number_input if (w.key or "").endswith("each"))
            self.assertIsNone(grams.value)
            self.ok(grams.set_value(8.).run())
            self.assertEqual(list(root.collection("entries").stream()),[])
            self.click(at,say("确认记下本次用量","Confirmar esta cantidad"))
            entry,=root.collection("entries").stream()
            self.assertEqual(entry.to_dict()["food"],"Test cookies 72 g")
            self.assertEqual(entry.to_dict()["calories"],288.)
            self.assertEqual(entry.to_dict()["kind"],"snacks")
            self.assertEqual(next(iter(doc.get().to_dict()["items"].values())),pref)

    def test_half_oil_yesterday(self):
        import datetime as dt
        import home_dish as h
        for at, root, day, say, lang in self.sessions():
            yesterday=(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat()
            entries=root.collection("entries")
            base=dict(h.BASE[h.TOMATO],oil=12.)
            row=dict(food="西红柿炒鸡蛋"+say("（估算）"," (estimación)")+" 10%",calories=35.,
                     protein=1.,carbs=1.,fat=2.,date=yesterday,kind="lunch",origin="home_dish_estimate",
                     recipe_grams=base,recipe_basis={"oil":"input"},recipe_fraction=.1)
            entries.document("dish").set(row)
            at.session_state["nav_next"]="rec"
            at.session_state["rec_kind"]="lunch"
            at.session_state["rec_mode"]="again"
            self.ok(at.run())
            query=next(w for w in at.text_input if (w.key or "").startswith("usual_"))
            self.ok(query.set_value(say("跟昨天一样，但是少放了一半油","igual que ayer con la mitad de aceite")).run())
            oil=next(w for w in at.number_input if (w.key or "").endswith("oil"))
            self.assertEqual(oil.value,6.)
            pct=next(w for w in at.number_input if (w.key or "").endswith("pct"))
            self.assertIsNone(pct.value)
            self.ok(pct.set_value(50.).run())
            self.click(at,say("确认记下本次用量","Confirmar esta cantidad"))
            today,=[s.to_dict() for s in entries.stream() if s.id!="dish"]
            self.assertEqual(today["recipe_fraction"],.5)
            self.assertEqual(today["recipe_grams"],dict(base,oil=6.))
            self.assertEqual(entries.document("dish").get().to_dict(),row)

    def test_explicit_menu(self):
        from types import SimpleNamespace
        for at, root, day, say, lang in self.sessions():
            meal=dict(food="Test breakfast",calories=300.,protein=20.,carbs=28.,fat=12.)
            root.update(dict(meal_templates={"m1":dict(name="Menu A",items=[meal]),
                                             "m2":dict(name="Menu B",items=[dict(meal,food="Other")])}))
            at.session_state["nav_next"]="rec"
            at.session_state["rec_kind"]="breakfast"
            at.session_state["rec_mode"]="again"
            self.ok(at.run())
            query=next(w for w in at.text_input if (w.key or "").startswith("usual_"))
            self.ok(query.set_value(say("早上还是老样子","desayuno lo de siempre")).run())
            pick=next(w for w in at.selectbox if (w.key or "").startswith("habit_"))
            self.assertIsNone(pick.value)
            self.ok(pick.select_index(0).run())
            self.assertEqual(list(root.collection("entries").stream()),[])
            # Emulate the batch-create surface used by the existing meal copy path.
            tx=self.db.transaction()
            def commit():
                writes=list(tx.writes)
                tx._commit()
                return [SimpleNamespace(update_time=self.db.versions[path]) for _,path,_ in writes]
            with patch.object(self.db,"batch",create=True,return_value=SimpleNamespace(create=tx.create,commit=commit)):
                self.click(at,say("确认加到早餐","Agregar a Desayuno"))
            logged,=root.collection("entries").stream()
            self.assertEqual(logged.to_dict()["food"],"Test breakfast")
            self.assertEqual(logged.to_dict()["kind"],"breakfast")

    def test_text_decisions(self):
        import meal_parse
        for at, root, day, say, lang in self.sessions():
            at.secrets.update(DEEPSEEK_API_KEY="offline-only",AI_DAILY_LIMIT=8)
            at.session_state["nav_next"]="rec"
            at.session_state["rec_kind"]="lunch"
            at.session_state["rec_mode"]="text"
            self.ok(at.run())
            import record_page
            for text,action,field in [(say("一盘菜分着吃","Comimos de un plato compartido"),"clarify","portion"),
                                      (say("计划吃苹果","Pienso comer manzana"),"skip",None)]:
                desc=next(w for w in at.text_input if (w.key or "").startswith("desc"))
                self.ok(desc.set_value(text).run())
                reply=dict(action=action)
                if field:
                    reply["field"]=field
                with patch.object(record_page,"ask",return_value=json.dumps(reply)) as send:
                    self.click(at,key="estimate_"+day+"lunch")
                    send.assert_called_once()
                self.assertNotIn("draft",at.session_state)
                self.assertEqual(list(root.collection("entries").stream()),[])
                self.assertIn(say(*meal_parse.Decision(action,field).message()),[w.value for w in at.info])

    def test_plate_form_and_metadata(self):
        from PIL import Image
        import record_page
        buf=io.BytesIO()
        meta=Image.Exif()
        meta[270]="synthetic-only-private-marker"
        Image.new("RGB",(30,20)).save(buf,"JPEG",exif=meta)
        self.assertIn(b"synthetic-only-private-marker",buf.getvalue())
        clean=record_page.compress(buf.getvalue())
        self.assertNotIn(b"synthetic-only-private-marker",clean)
        self.assertFalse(Image.open(io.BytesIO(clean)).getexif())
        for lang in ("zh","es"):
            at=AppTest.from_string("""
import streamlit as st
import plate_trial, record_page
lang=st.session_state.lang
ctx=dict(me=dict(role="admin"), tr=lambda a,b:a if lang=="zh" else b,
         cfg=dict(vision=dict(provider="deepseek",model="deepseek-flash",key="offline-only")),
         ai_left=lambda:2)
plate_trial.panel(ctx,st,record_page.compress)
""")
            at.session_state.lang=lang
            self.ok(at.run())
            self.assertEqual(len(at.number_input),6)
            self.assertEqual(len(at.button),1)
            self.assertFalse(at.button[0].disabled)
            self.ok(at.button[0].click().run())
            self.assertTrue(at.warning)
            self.assertEqual(at.session_state["plate_trials_v1"],{})

    def test_mobile_trial(self):
        from copy import deepcopy
        import mobile_trial as m
        for at,root,day,say,lang in self.sessions(admin=True):
            at.session_state["nav_next"]="me"
            at.session_state["me_sub"]="admin"
            self.ok(at.run())
            before = deepcopy(self.db.docs)
            self.click(at,key="trial_open")
            if lang == "es":
                self.ok(at.toggle("trial_reverse").set_value(True).run())
                self.ok(at.toggle("trial_swap").set_value(True).run())
            for i in range(8):
                self.click(at,key=f"trial_start{i}")
                key = f"trial_{i}_"
                task = at.session_state[m.KEY]["active"]
                sample = m.SAMPLES[task["product"]]
                alias = say(*sample.aliases)
                amount = task["amount"]
                text = alias+str(amount)+sample.unit
                if task["mode"] == "A":
                    at.text_input(key+"food").set_value(text)
                    for field,value in zip(m.FIELDS,sample.labels[amount]):
                        at.number_input(key+field).set_value(float(value))
                    self.click(at,label=say("确认试记","Confirmar prueba"))
                else:
                    self.ok(at.text_input(key+"query").set_value(alias).run())
                    self.click(at,key=key+"check")
                    if task["changed"]:
                        self.ok(at.text_input(key+"query").set_value(text).run())
                        self.click(at,key=key+"check")
            result=m.report(at.session_state[m.KEY])
            self.assertEqual(result["protocol"],"mobile-v2")
            self.assertEqual(result["A"]["first_pass"],4)
            self.assertEqual(result["B"]["old_portions"],2)
            self.assertEqual(result["B"]["completed"],4)
            self.assertEqual(result["paired"]["changed"]["pairs"],2)
            self.click(at,key="trial_exit")
            self.assertNotIn(m.KEY,at.session_state)
            self.assertEqual(before,self.db.docs)

    def test_meal_cost_roundtrip(self):
        import record_page, run_cost
        for at,root,day,say,lang in self.sessions(admin=True):
            def admin():
                at.session_state["nav_next"]="me"
                at.session_state["me_sub"]="admin"
                self.ok(at.run())
            admin()
            self.click(at,key="cost_start")
            at.secrets.update(DEEPSEEK_API_KEY="offline-only",AI_DAILY_LIMIT=8)
            at.session_state["nav_next"]="rec"
            at.session_state["rec_kind"]="lunch"
            at.session_state["rec_mode"]="text"
            self.ok(at.run())
            desc=next(w for w in at.text_input if (w.key or "").startswith("desc"))
            self.ok(desc.set_value(say("香蕉100克","banana 100 g")).run())
            replies=iter(["invalid",json.dumps(dict(items=[dict(name="banana",key="banana",grams=100)]))])
            def send(cfg,*args,**kwargs):
                cfg["_meter"](dict(low_usd=.01,high_usd=.02,returned_model="test",route="text",incoming=100,outgoing=30,ms=50,hit=0,model="test",rate_date="test"))
                return next(replies)
            with patch.object(record_page,"ask",side_effect=send) as ask:
                self.click(at,key="estimate_"+day+"lunch")
                self.assertEqual(ask.call_count,2)
            def summary():
                return run_cost.summarize(at.session_state[run_cost.SLOT]["rows"])
            self.assertEqual(summary()["confirmed"],0)
            self.assertEqual(summary()["retries"],1)
            self.click(at,say("确认记下","Guardar"))
            self.assertEqual(summary()["confirmed"],1)
            self.assertEqual(summary()["model_usd"],[.02,.04])
            entry,=root.collection("entries").stream()
            self.assertNotIn("events",entry.to_dict())
            admin()
            prefix=at.session_state[run_cost.SLOT]["cycle"]
            self.click(at,key=prefix+"finish")
            for k in run_cost.CATEGORIES:
                at.number_input(key=prefix+k).set_value(.1 if k=="cloud" else 0.)
            self.ok(at.run())
            self.assertIn("USD 0.12000000 – 0.14000000",str([x.value for x in at.markdown]))
            self.click(at,key=prefix+"clear")
            self.assertNotIn(run_cost.SLOT,at.session_state)
            self.assertEqual(len(list(root.collection("entries").stream())),1)

    def test_from_login_to_goodbye(self):
        for at, root, day, say, lang in self.sessions():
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
