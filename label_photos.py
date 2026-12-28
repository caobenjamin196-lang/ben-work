"""Score how the app reads real package photos: the same prompt and checks as "add a label", against values read by eye.

An admin uploads the photos; they are sent to the configured model and kept nowhere. What matters most is not a wrong
value but a wrong value that no check would have pointed out.
"""
import hashlib
import json
import re
from pathlib import Path

import personal_foods as pf

ANSWERS = json.loads((Path(__file__).parent / "data" / "label_photos.json").read_text(encoding="utf8"))["photos"]
NAMES = ("energy", "protein", "carbs", "fat")


def which(filename):
    """china_01_whatever.jpg -> china_01"""
    found = re.search(r"(china|uruguay)_(\d\d)", str(filename).casefold())
    return found[0] if found and found[0] in ANSWERS else None


def _num(value):
    try:
        return pf.number(value)
    except ValueError:
        return None


def score(key, reply):
    """{field: right | wrong | missing | invented | empty} against the column the reader seems to have used, and
    whether a wrong result would pass the app's own checks without a word."""
    reply = reply if isinstance(reply, dict) else {}
    best = None
    for base, unit, kcal, kj, *macros in ANSWERS[key]:
        energy = {"kcal": kcal, "kJ": kj}.get(reply.get("energy_unit"))
        marks = {}
        for name, want in zip(NAMES, (energy, *macros)):
            raw = reply.get(name)
            got = _num(raw)
            known = want is not None or name == "energy"        # energy is legible on every photo
            if raw is None or raw == "":
                marks[name] = "missing" if known else "empty"
            elif not known:
                marks[name] = "invented"
            else:
                marks[name] = "right" if want is not None and got is not None and abs(got - want) < 0.051 else "wrong"
        marks["base"] = "right" if _num(reply.get("base")) == base and reply.get("unit") == unit else "wrong"
        rank = sum(m in ("right", "empty") for m in marks.values())
        if best is None or rank > best[0]:
            best = rank, marks
    marks = best[1]
    try:
        warned = pf.checked(dict(reply, name=reply.get("name") or "?", barcode=""))[1]
    except (ValueError, KeyError, TypeError):
        warned = True
    bad = any(m in ("wrong", "invented") for m in marks.values())
    return dict(key=key, marks=marks, ok=not bad and "missing" not in marks.values(), silent=bad and not warned)


def totals(rows):
    marks = [m for r in rows for m in r["marks"].values()]
    return dict(photos=len(rows), perfect=sum(r["ok"] for r in rows), silent=sum(r["silent"] for r in rows),
                fields=len(marks), right=sum(m in ("right", "empty") for m in marks), wrong=marks.count("wrong"),
                missing=marks.count("missing"), invented=marks.count("invented"))


def panel(ctx, st):
    from core import ask, parse_json
    from label_eval import costs
    tr = ctx["tr"]
    with st.expander(tr("管理员 · 真实标签照片测试", "Admin · Fotos reales de etiquetas")):
        vendor = (ctx["cfg"].get("vision") or {}).get("provider", "")
        st.caption(tr(f"上传那 20 张标签照片（文件名保留 china_01、uruguay_01 这样的编号）。每张调用 {vendor} 一次，占一次额度，照片不保存。",
                      f"Subí las 20 fotos (con china_01, uruguay_01 en el nombre). Cada una usa una consulta a {vendor}. No se guardan."))
        files = st.file_uploader(tr("标签照片", "Fotos"), type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key="real_labels")
        chosen = {which(f.name): f for f in files or [] if which(f.name)}
        if chosen:
            st.caption(tr(f"认出 {len(chosen)} 张，将调用 {len(chosen)} 次。每张不到 0.01 美元，跑完显示实际费用。",
                          f"{len(chosen)} fotos, {len(chosen)} consultas. Menos de USD 0,01 cada una; al final se ve el costo."))
        if st.button(tr("开始测试", "Empezar"), key="real_labels_go", disabled=not chosen or not vendor or ctx["ai_left"]() < len(chosen)):
            events, rows, failed = [], [], []
            cfg = dict(ctx["cfg"])
            meter = cfg.get("_meter")

            def collect(event):
                events.append(event)
                if meter:
                    meter(event)
            cfg["_meter"] = collect
            bar = st.progress(0.0)
            for n, (key, file) in enumerate(sorted(chosen.items())):
                bar.progress(n / len(chosen), text=key)
                try:
                    photo = pf.jpeg(file.getvalue())
                    with ctx["ai_spend"]("real_label_" + hashlib.sha256(photo).hexdigest()):
                        rows.append(score(key, parse_json(ask(cfg, pf.PROMPT, [photo], json_mode=True))))
                except Exception:
                    failed.append(key)
            bar.empty()
            st.session_state.real_labels_result = rows, failed, costs(events, {})
        if ctx["ai_left"]() < max(1, len(chosen)):
            st.caption(tr("今日 AI 次数不够，可分两天测。", "No alcanza el cupo de hoy. Podés dividirlo en dos días."))
        done = st.session_state.get("real_labels_result")
        if done:
            rows, failed, cost = done
            t = totals(rows)
            st.write(tr(f"整张全对 {t['perfect']}/{t['photos']} · 字段正确 {t['right']}/{t['fields']} · 读错 {t['wrong']} · 漏读 {t['missing']} · 编造 {t['invented']}",
                        f"Perfectas {t['perfect']}/{t['photos']} · Campos {t['right']}/{t['fields']} · Mal {t['wrong']} · Faltan {t['missing']} · Inventados {t['invented']}"))
            (st.warning if t["silent"] else st.success)(tr(f"读错但 App 没有提醒：{t['silent']} 张", f"Errores sin aviso de la app: {t['silent']}"))
            for r in rows:
                if not r["ok"]:
                    st.text(r["key"] + " · " + ", ".join(f"{k} {v}" for k, v in r["marks"].items() if v not in ("right", "empty")))
            if failed:
                st.text(tr("没有读成：", "Sin resultado: ") + ", ".join(failed))
            st.text("USD %.5f – %.5f (%d/%d)" % (*cost["model_usd"], cost["attempts"] - cost["unpriced"], cost["attempts"]))
