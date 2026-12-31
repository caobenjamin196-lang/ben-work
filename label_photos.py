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
VERSION = "labels-2"
NAMES = ("energy", "protein", "carbs", "fat")


def which(filename):
    """china_01_whatever.jpg -> china_01"""
    found = re.match(r"(china|uruguay)_(\d\d)(?!\d)", str(filename).casefold())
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
        energy = {"kcal": kcal, "kJ": kj}.get(str(reply.get("energy_unit")))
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
        product, warned = pf.checked(dict(reply, name=reply.get("name") or "?", barcode=""))
        warned = warned or bool(pf.label_conflicts(product, reply))
    except (ValueError, KeyError, TypeError):
        warned = True
    bad = any(m in ("wrong", "invented", "missing") for m in marks.values())
    # Report missing evidence separately. A generic warning is not a detected error.
    return dict(key=key, marks=marks, ok=not bad, silent=bad and not warned,
                missing_text=pf.missing_transcript(reply))


def totals(rows, failed=()):
    marks = [m for r in rows for m in r["marks"].values()]
    missing_text=sum(bool(r.get("missing_text")) for r in rows)
    return dict(incomplete_transcripts=missing_text,photos=len(rows)+len(failed), failed=len(failed), perfect=sum(r["ok"] for r in rows), silent=sum(r["silent"] for r in rows),
                fields=len(marks)+5*len(failed), unreadable_fields=5*len(failed), right=sum(m in ("right", "empty") for m in marks), wrong=marks.count("wrong"),
                missing=marks.count("missing"), invented=marks.count("invented"))


def panel(ctx, st):
    if ctx.get("me",{}).get("role")!="admin":
        return
    from core import ask, parse_json
    from flash_trial import receipt
    from label_eval import costs
    tr = ctx["tr"]
    with st.expander(tr("管理员 · 真实标签照片测试", "Admin · Fotos reales de etiquetas")):
        vendor = (ctx["cfg"].get("vision") or {}).get("provider", "")
        st.caption(tr(f"上传那 20 张标签照片（文件名保留 china_01、uruguay_01 这样的编号）。每张调用 {vendor} 一次，占一次额度，照片不保存。",
                      f"Subí las 20 fotos (con china_01, uruguay_01 en el nombre). Cada una usa una consulta a {vendor}. No se guardan."))
        files = st.file_uploader(tr("标签照片", "Fotos"), type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key="real_labels")
        chosen = {which(f.name): f for f in files or [] if which(f.name)}
        invalid=len(chosen)!=len(files or [])
        if invalid:
            st.warning(tr("编号重复或无法识别，请核对后再测。","Verificá los códigos duplicados o no reconocidos."))
        if chosen:
            st.caption(tr(f"认出 {len(chosen)} 张，将调用 {len(chosen)} 次。费用按可用的用量数据估算。",
                          f"{len(chosen)} fotos, {len(chosen)} consultas. Costo estimado según el uso disponible."))
        if st.button(tr("开始测试", "Empezar"), key="real_labels_go", disabled=invalid or not chosen or not vendor or ctx["ai_left"]() < len(chosen)):
            events, rows, failed, records = [], [], [], {}
            try:
                prepared={k:pf.jpeg(f.getvalue()) for k,f in chosen.items()}
            except (ValueError, OSError):
                st.warning(tr("图片无法读取，本组未发送。","Imagen inválida. No se envió la tanda."))
                return
            if len(set(prepared.values()))!=len(prepared):
                st.warning(tr("同一张照片用了多个编号，本组未发送。","Foto repetida con distintos códigos. No se envió la tanda."))
                return
            cfg = dict(ctx["cfg"])
            meter = cfg.get("_meter")

            def collect(event):
                events.append(receipt(event))
                if meter:
                    meter(event)
            cfg["_meter"] = collect
            bar = st.progress(0.0)
            for n, key in enumerate(sorted(prepared)):
                bar.progress(n / len(chosen), text=key)
                start=len(events)
                result=None
                try:
                    photo = prepared[key]
                    with ctx["ai_spend"]("real_label_" + hashlib.sha256(photo).hexdigest()):
                        before=len(events)
                        try:
                            reply=parse_json(ask(cfg, pf.PROMPT, [photo], json_mode=True))
                            if not isinstance(reply,dict) or not any(k in reply for k in NAMES):
                                raise ValueError("Invalid result")
                            result=score(key, reply)
                        finally:
                            if len(events)==before:
                                events.append({})
                except Exception:
                    result=None
                if result is None:
                    failed.append(key)
                else:
                    rows.append(result)
                records[key]=dict(result=result,events=events[start:])
            bar.empty()
            cost=costs(events, {})
            cost["models"]=sorted({e.get("model") or "?" for e in events})
            st.session_state["label_export_v2"]=dict(version=VERSION,rows=records)
            st.session_state.real_labels_result = rows, failed, cost
        if ctx["ai_left"]() < max(1, len(chosen)):
            st.caption(tr("今日 AI 次数不够，可分两天测。", "No alcanza el cupo de hoy. Podés dividirlo en dos días."))
        done = st.session_state.get("real_labels_result")
        if done:
            rows, failed, cost = done
            export=st.session_state.get("label_export_v2")
            t = merge([export])["totals"] if export else totals(rows,failed)
            if t.get("not_sent"):
                st.warning(tr(f"未发送 {t['not_sent']} 张，已从模型评分中剔除。",f"Sin enviar: {t['not_sent']}. Excluidas de la evaluación del modelo."))
            st.caption(tr("上次测试 · 失败计入分母 · ","Última prueba · Incluye fallos · ")+", ".join(cost.get("models",[])))
            if t["failed"]:
                st.warning(tr(f"失败 {t['failed']} 张，未评分 {t['unreadable_fields']} 项。",f"Fallaron {t['failed']} fotos, {t['unreadable_fields']} campos sin evaluar."))
            st.write(tr(f"整张全对 {t['perfect']}/{t['photos']} · 字段正确 {t['right']}/{t['fields']} · 读错 {t['wrong']} · 漏读 {t['missing']} · 编造 {t['invented']}",
                        f"Perfectas {t['perfect']}/{t['photos']} · Campos {t['right']}/{t['fields']} · Mal {t['wrong']} · Faltan {t['missing']} · Inventados {t['invented']}"))
            (st.warning if t["silent"] else st.caption)(tr(f"自动检查漏报 {t['silent']} 张 · 原文不全 {t['incomplete_transcripts']} 张",
                f"Errores no detectados {t['silent']} · Transcripciones incompletas {t['incomplete_transcripts']}"))
            if export:
                st.download_button(tr("下载脱敏标签评测","Descargar evaluación sin fotos"),
                    json.dumps(export,allow_nan=False,indent=2),file_name="label-trial.json",
                    mime="application/json",key="label_trial_export")
            for r in rows:
                if not r["ok"]:
                    st.text(r["key"] + " · " + ", ".join(f"{k} {v}" for k, v in r["marks"].items() if v not in ("right", "empty")))
            if failed:
                st.text(tr("没有读成：", "Sin resultado: ") + ", ".join(failed))
            st.caption(tr("以下仅为已知模型费用估计，未计价调用和其他费用未算入。","Solo IA con datos de precio. No incluye consultas sin precio ni otros gastos."))
            if cost["attempts"]==cost["unpriced"]:
                st.caption(tr("没有可计价的模型回执，费用未知。","Costo desconocido, sin recibos con precio."))
                return
            st.text("USD %.5f – %.5f (%d/%d)" % (*cost["model_usd"], cost["attempts"] - cost["unpriced"], cost["attempts"]))


def merge(exports, ledger=None):
    """Aggregate trusted app exports offline. Count failed and unattempted cases separately."""
    from label_eval import costs
    records={}
    for batch in exports:
        if not isinstance(batch,dict) or batch.get("version")!=VERSION or not isinstance(batch.get("rows"),dict):
            raise ValueError("invalid label export")
        for key,entry in batch["rows"].items():
            if key not in ANSWERS or key in records or not isinstance(entry,dict) or set(entry)!={"events","result"}:
                raise ValueError("unexpected or repeated photo")
            row,events=entry["result"],entry["events"]
            if not isinstance(events,list) or len(events)>1 or not all(isinstance(e,dict) for e in events):
                raise ValueError("invalid receipts")
            if row is not None:
                if not events or not isinstance(row,dict) or row.get("key")!=key:
                    raise ValueError("missing receipt or mismatched ID")
                marks=row.get("marks")
                if (not isinstance(marks,dict) or set(marks)!={"base",*NAMES}
                    or not all(x in ("right","empty","invented","wrong","missing") for x in marks.values())
                    or marks["base"] not in ("right","wrong")
                    or row.get("ok") is not all(x in ("right","empty") for x in marks.values())
                    or type(row.get("silent")) is not bool or (row["ok"] and row["silent"])
                    or not isinstance(row.get("missing_text"),list)
                    or not all(k in pf.TRANSCRIPT for k in row["missing_text"])):
                    raise ValueError("invalid field results")
            records[key]=entry
    if not records:
        raise ValueError("empty export")
    events=[e for r in records.values() for e in r["events"]]
    cost=costs(events,ledger or {})
    if cost["unpriced"]==len(events):
        cost["model_usd"]=cost["total_usd"]=None
    def counts(keys):
        attempted=[records[k]["result"] for k in keys if records[k]["events"]]
        return dict(totals([r for r in attempted if r],[None for r in attempted if r is None]),
                    not_sent=len(keys)-len(attempted))
    markets={m:counts([k for k in records if k.startswith(m+"_")]) for m in ("china","uruguay")}
    return dict(version=VERSION,totals=counts(records),markets=markets,cost=cost,
                outstanding=sorted(k for k in ANSWERS if k not in records or records[k]["result"] is None))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Merge anonymized label-trial exports offline")
    parser.add_argument("files",nargs="+",type=Path)
    parser.add_argument("--ledger",type=Path)
    args=parser.parse_args()
    print(json.dumps(merge([json.loads(p.read_bytes()) for p in args.files],
                           json.loads(args.ledger.read_bytes()) if args.ledger else None),
                     indent=2,allow_nan=False))
