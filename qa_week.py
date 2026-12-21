"""Run in a dedicated QA process. Uses real app forms and local emulator writes."""
import datetime as dt
import os
from unittest.mock import patch
import qa_smoke

from zoneinfo import ZoneInfo

PROFILES = {
    "U01": ("Asia/Shanghai", "减脂", "女"),
    "U03": ("America/Montevideo", "增肌", "男"),
    "U12": ("Asia/Shanghai", "营养监测/维持健康", "男"),
}


def replay(app, root, click, start, es):
    def page(name):
        app.session_state.nav_next = name
        app.run()
        assert not app.exception

    food = "Carne vacuna 150g" if es else "牛肉 150g"
    entries = root.collection("entries")
    for i in range(7):
        instant = start + dt.timedelta(days=i)
        day = instant.date().isoformat()
        os.environ["NUTRITION_QA_NOW"] = instant.isoformat()
        app.session_state.rec_kind = "dinner"
        page("rec")
        prefix = next(w.key[:-4] for w in app.text_input if w.key and w.key.startswith("new"+day+"dinner") and w.key.endswith("food"))
        app.text_input(key=prefix+"food").input("Carne vacuna 100g" if es else "牛肉 100g")
        app.number_input(key=prefix+"calories").set_value(220.)
        click("Guardar" if es else "确认记下")
        docs = list(entries.where("date", "==", day).stream())
        assert len(docs)==1 and docs[0].get("kind")=="dinner"
        ref = docs[0].reference
        key = "edit"+ref.id
        app.text_input(key=key+"food").input(food)
        app.number_input(key=key+"calories").set_value(330.)
        click("Guardar cambios" if es else "保存修改")
        assert ref.get().get("calories")==330
        page("plan")
        assert [t.value for t in app.text].count(food)==1, [t.value for t in app.text]
        assert not any((b.key or "").startswith("log_"+day+"_dinner_") for b in app.button)
        page("rec")
        app.checkbox(key="check"+ref.id).check().run()
        app.button(key="remove"+ref.id).click().run()
        assert ref.get().get("removed") is True
        page("plan")
        assert food not in [t.value for t in app.text]
        page("rec")
        app.button(key="restore"+ref.id).click().run()
        assert not ref.get().get("removed")
        page("plan")
        assert food in [t.value for t in app.text]
        page("today")
        app.button(key="quick_weight").click().run()
        kg = round(65.1 + i / 10, 1)
        next(n for n in app.number_input if n.label == ("Peso kg" if es else "体重 kg")).set_value(kg)
        click("Guardar" if es else "保存记录")
        assert root.collection("weights").document(day).get().get("kg") == kg
        if i == 6:
            page("trend")
            assert any("65.1 → 65.7 kg" in c.value for c in app.caption)
        print("PASS", day, "add/edit/plan/remove/restore")
    os.environ["NUTRITION_QA_NOW"] = start.isoformat()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", choices=PROFILES, default="U01")
    user = parser.parse_args().user
    zone, goal, gender = PROFILES[user]
    es = user == "U03"
    start = dt.datetime(2026, 12, 28, 18, tzinfo=ZoneInfo(zone))
    print(user, start.isoformat(), goal)
    with patch.dict(os.environ, NUTRITION_QA_NOW=start.isoformat()):
        qa_smoke.main(lambda *args: replay(*args, start, es), zone=zone, goal=goal,
                      gender=gender, spanish=es)
