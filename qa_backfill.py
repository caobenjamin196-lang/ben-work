"""Focused AppTest replay against local Firebase emulators."""
import datetime as dt
import qa_smoke
import qa_local


def replay(app, root, click):
    today = qa_local.clock("Asia/Shanghai").date()
    app.session_state.nav_next = "rec"
    app.session_state.rec_kind = "dinner"
    app.run()
    entries = root.collection("entries")
    for age in (1, 10):
        target = today - dt.timedelta(days=age)
        app.date_input(key="daysel_far").set_value(target).run()
        expected = "new"+target.isoformat()+"dinner"
        prefix = next((w.key[:-4] for w in app.text_input if (w.key or "").startswith(expected) and w.key.endswith("food")), None)
        assert prefix, (target, [w.key for w in app.text_input])
        app.text_input(key=prefix+"food").input("补录牛肉")
        app.number_input(key=prefix+"calories").set_value(220.)
        click("确认记下")
        docs = list(entries.where("date","==",target.isoformat()).stream())
        assert len(docs)==1 and docs[0].get("food")=="补录牛肉"
        assert not list(entries.where("date","==",today.isoformat()).stream())
        next(w for w in app.get("button_group") if w.key=="daysel").set_value(today.isoformat()).run()
        assert any((w.key or "").startswith("new"+today.isoformat()) for w in app.text_input)
        assert app.date_input(key="daysel_far").value is None
        print("PASS backfill and return to today",age)


if __name__ == "__main__":
    qa_smoke.main(replay, switch_accounts=True)
