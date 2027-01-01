"""Opt-in AppTest with local emulators, no AI calls."""
import qa_smoke
from budgets import total
from trends_page import daily
from home_page import day_data


def replay(app, root, click):
    app.session_state.nav_next = "rec"
    app.session_state.rec_kind = "exercise"
    app.run()
    pills = next(w for w in app.get("button_group") if (w.key or "").startswith("activity_"))
    pills.set_value("jog").run()
    next(w for w in app.number_input if (w.key or "").startswith("active_")).set_value(260.).run()
    assert any("预算 +130 kcal" in c.value for c in app.caption)
    click("确认记下")
    docs = list(root.collection("entries").stream())
    assert len(docs)==1 and docs[0].get("burned")==260
    assert any("预算 +130 kcal" in c.value for c in app.info)
    profile = root.get().to_dict()
    row = docs[0].to_dict()
    day = row["date"]
    assert daily([row], {}, {}, 100)[day]["burned"] == 260
    assert total(profile,day,[row])==profile["target"]+130
    assert day_data({"a":row},day,profile,profile["target"])["credited"]==130
    app.number_input(key="edit"+docs[0].id+"burned").set_value(220.)
    click("保存修改")
    assert any("预算 +110 kcal" in c.value for c in app.info)
    import record_page
    from unittest.mock import patch
    from contextlib import nullcontext
    render = record_page.render

    def with_mock(ctx, data):
        return render(dict(ctx, cfg={"text":{"provider":"mock"}}, ai_left=lambda:1,
                           ai_limit=1, ai_spend=lambda _key:nullcontext()), data)

    with patch.object(record_page, "render", with_mock), patch.object(
            record_page, "ask", return_value='{"items":[{"move":"run","name":"跑步","minutes":30}]}') as mock:
        next(w for w in app.get("button_group") if (w.key or "").startswith("activity_")).set_value("other").run()
        next(t for t in app.text_input if (t.key or "").startswith("desc")).input("跑步30分钟").run()
        click("AI 估算")
        mock.assert_called_once()
        assert next(n for n in app.number_input if (n.key or "").startswith("new") and n.key.endswith("burned")).value == 260
        click("确认记下")
        assert any("预算 +240 kcal" in c.value for c in app.info)
        assert sorted(x.get("burned") for x in root.collection("entries").stream()) == [220,260]
    print("PASS mock AI 260 after 220: 480 credited 240")
    print("PASS 260 -> 130, edit 220 -> 110")


if __name__ == "__main__":
    qa_smoke.main(replay)
