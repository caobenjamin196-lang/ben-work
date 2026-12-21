"""Run in a dedicated QA process. Uses real app forms and local emulator writes."""
import datetime as dt
import os
from unittest.mock import patch
import qa_smoke

START = dt.datetime.fromisoformat("2026-12-28T18:00:00+08:00")


def replay(app, root, click):
    def page(name):
        app.session_state.nav_next = name
        app.run()
        assert not app.exception

    entries = root.collection("entries")
    for i in range(7):
        instant = START + dt.timedelta(days=i)
        day = instant.date().isoformat()
        os.environ["NUTRITION_QA_NOW"] = instant.isoformat()
        app.session_state.rec_kind = "dinner"
        page("rec")
        prefix = next(w.key[:-4] for w in app.text_input if w.key and w.key.startswith("new"+day+"dinner") and w.key.endswith("food"))
        app.text_input(key=prefix+"food").input("牛肉 100g")
        app.number_input(key=prefix+"calories").set_value(220.)
        click("确认记下")
        docs = list(entries.where("date", "==", day).stream())
        assert len(docs)==1 and docs[0].get("kind")=="dinner"
        ref = docs[0].reference
        key = "edit"+ref.id
        app.text_input(key=key+"food").input("牛肉 150g")
        app.number_input(key=key+"calories").set_value(330.)
        click("保存修改")
        assert ref.get().get("calories")==330
        page("plan")
        assert [t.value for t in app.text].count("牛肉 150g")==1, [t.value for t in app.text]
        assert not any((b.key or "").startswith("log_"+day+"_dinner_") for b in app.button)
        page("rec")
        app.checkbox(key="check"+ref.id).check().run()
        app.button(key="remove"+ref.id).click().run()
        assert ref.get().get("removed") is True
        page("plan")
        assert "牛肉 150g" not in [t.value for t in app.text]
        page("rec")
        app.button(key="restore"+ref.id).click().run()
        assert not ref.get().get("removed")
        page("plan")
        assert "牛肉 150g" in [t.value for t in app.text]
        page("today")
        app.button(key="quick_weight").click().run()
        kg = round(65.1 + i / 10, 1)
        next(n for n in app.number_input if n.label == "体重 kg").set_value(kg)
        click("保存记录")
        assert root.collection("weights").document(day).get().get("kg") == kg
        if i == 6:
            page("trend")
            assert any("65.1 → 65.7 kg" in c.value for c in app.caption)
        print("PASS", day, "add/edit/plan/remove/restore")
    os.environ["NUTRITION_QA_NOW"] = START.isoformat()


if __name__ == "__main__":
    with patch.dict(os.environ, NUTRITION_QA_NOW=START.isoformat()):
        qa_smoke.main(replay)
