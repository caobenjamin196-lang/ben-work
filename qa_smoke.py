"""Opt-in integration check. Run in a separate process with local emulators."""
import json
import secrets
import urllib.request
import uuid
from run_qa import configure
import qa_local


def main(replay=None, *, zone="Asia/Shanghai", goal="减脂", gender="男", spanish=False, switch_accounts=False):
    configure()
    from streamlit.testing.v1 import AppTest
    import auth

    email = f"qa-{uuid.uuid4().hex}@example.test"
    password = secrets.token_urlsafe(24)
    app = AppTest.from_file("app.py", default_timeout=15).run()

    def click(label):
        assert not app.exception
        assert any("demo-nutrition-qa" in c.value for c in app.caption)
        button = next((b for b in app.button if b.label == label), None)
        assert button is not None, (label, [b.label for b in app.button])
        button.click().run()
        assert not app.exception

    def register(email, password):
        app.text_input(key="up_email").input(email)
        for key in ("up_pw", "up_pw2"):
            app.text_input(key=key).input(password)
        click("注册")
        pending = app.session_state.pending_verify
        url = f"http://{qa_local.AUTH}/emulator/v1/projects/{qa_local.PROJECT}/oobCodes"
        with qa_local.local_open(urllib.request.Request(url), 5) as result:
            code = next(x["oobCode"] for x in json.load(result)["oobCodes"] if x["email"] == email)
        auth.call("demo-key", "update", {"oobCode": code})
        click("我已验证，继续登录")
        assert app.session_state.account["uid"] == pending["uid"]
        return pending["uid"]

    uid = register(email, password)
    for label, value in (("性别", gender), ("所在时区", zone), ("主要目标", goal)):
        next(w for w in app.selectbox if w.label == label).select(value)
    app.checkbox(key="legal_ok").check()
    click("生成我的专属方案")
    db = qa_local.database()
    root = db.collection("nutrition_v2").document(uid)
    assert root.get().to_dict()["weight"] == 65
    profile = root.get().to_dict()
    assert (profile["timezone"], profile["goal"], profile["gender"]) == (zone, goal, gender)
    day = qa_local.clock(zone).date().isoformat()
    ref = root.collection("checks").document(day)
    app.button(key="quick_water").click().run()
    assert not ref.get().exists
    next(n for n in app.number_input if "饮水" in n.label).set_value(1500)
    click("保存记录")
    assert ref.get().to_dict()["water_ml"] == 1500
    ref.set({"water_ml":1375}, merge=True)
    app.button(key="sync_data").click().run()
    assert "1375" in app.button(key="quick_water").label
    if replay:
        if spanish:
            app.session_state.lang = "es"
            app.run()
        replay(app, root, click)
    if switch_accounts:
        def logout():
            app.session_state.nav_next = "me"
            app.run()
            app.button(key="me_logout").click().run()
            assert not app.exception and app.text_input(key="in_email") is not None

        logout()
        other = register(f"qa-{uuid.uuid4().hex}@example.test", secrets.token_urlsafe(24))
        assert other != uid
        app.checkbox(key="legal_ok").check()
        click("生成我的专属方案")
        assert "1375" not in app.button(key="quick_water").label
        app.button(key="quick_water").click().run()
        next(n for n in app.number_input if "饮水" in n.label).set_value(625)
        click("保存记录")
        other_root = db.collection("nutrition_v2").document(other)
        assert other_root.collection("checks").document(day).get().get("water_ml") == 625
        assert ref.get().get("water_ml") == 1375
        assert not list(other_root.collection("entries").stream())
        logout()
        app.text_input(key="in_email").input(email)
        app.text_input(key="in_pw").input(password)
        click("登录")
        assert app.session_state.account["uid"] == uid
        assert "1375" in app.button(key="quick_water").label
        logout()
        print("PASS same AppTest session A -> B -> A")
    app = AppTest.from_file("app.py", default_timeout=15).run()
    app.radio(key="lang_picker").set_value("Español").run()
    app.text_input(key="in_email").input(email)
    app.text_input(key="in_pw").input(password)
    click("Entrar")
    assert "1375" in app.button(key="quick_water").label
    assert app.session_state.account["uid"] == root.id
    token = app.session_state.account["token"]
    app.session_state.nav_next = "me"
    app.run()
    app.button(key="me_logout").click().run()
    assert not app.exception and app.text_input(key="in_email") is not None
    assert not auth.resume(db.collection("sessions"), token)
    print("PASS logout and session revocation")
    print("PASS registration, verification, onboarding, hydration, refresh, Spanish fresh sign-in")


if __name__ == "__main__":
    main()
