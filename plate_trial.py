"""One weighed plate, two independent prompts. Never write to the diary."""
import hashlib
import json
import math
import statistics

import core
import flash_trial
import meal_parse
from label_eval import costs

VERSION="plate-1"
FIELDS=("grams","kcal","protein","carbs","fat")
ARMS=("photo","weighed")


def reference(grams,kcal,protein=None,carbs=None,fat=None):
    values=dict(zip(FIELDS,(grams,kcal,protein,carbs,fat)))
    for k,x in values.items():
        if x is None and k not in ("grams","kcal"):
            continue
        if type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=(3000 if k=="grams" else 50000):
            raise ValueError("range")
    if grams<=0 or kcal<=0 or sum(x or 0 for x in (protein,carbs,fat))>grams+1:
        raise ValueError("inconsistent plate")
    return values


def grade(raw,text,lang,ref):
    absent=set()
    try:
        parsed=meal_parse.read(raw,text,lang,audit=absent)
    except meal_parse.CookieDetailsNeeded:
        return {"action":"clarify"}
    if isinstance(parsed,meal_parse.Decision):
        return {"action":parsed.action}
    food,matched,total,parts,skipped,review,_=parsed
    if skipped:
        return {"action":"partial"}
    values=core.validate(food)
    values["kcal"]=values.pop("calories")
    if parts and all(g>0 for _,g,_ in parts):
        values["grams"]=sum(g for _,g,_ in parts)
    errors={k:round(values[k]-ref[k],5) for k in FIELDS
            if k in values and k not in absent and ref[k] is not None}
    return dict(action="estimate",errors=errors,ape=100*abs(errors["kcal"])/ref["kcal"],
                matched=matched,items=total,review=bool(review))


def run(ctx,photo,ref,lang,send=core.ask):
    channel=ctx["cfg"].get("vision") or {}
    if (ctx["me"]["role"]!="admin" or channel.get("provider")!="deepseek"
            or channel.get("model")!="deepseek-flash" or not channel.get("key")):
        raise PermissionError("Flash vision admin only")
    if not isinstance(photo,bytes) or not photo or ctx["ai_left"]()<2 or lang not in ("zh","es"):
        raise ValueError("input or quota")
    ref=reference(**ref)
    digest=hashlib.sha256(photo).hexdigest()
    result={"version":VERSION,"arms":{}}
    for arm in ARMS:
        text="我吃完了图中的整份食物。" if lang=="zh" else "Comí toda la porción de la foto."
        if arm=="weighed":
            text+=("实测可食净重" if lang=="zh" else " Peso comestible medido: ")+f'{ref["grams"]} g.'
        events=[]
        def meter(event):
            try:
                if ctx["cfg"].get("_meter"):
                    ctx["cfg"]["_meter"](event)
            finally:
                events.append(flash_trial.receipt(event))
        row=dict(action="not_run")
        try:
            with ctx["ai_spend"]("plate_"+arm+"_"+digest):
                row=dict(action="failed")
                try:
                    raw=send(dict(vision=channel,_meter=meter),meal_parse.food_prompt(text,lang),[photo],json_mode=True)
                finally:
                    if not events:
                        events.append({})
                try:
                    row=grade(raw,text,lang,ref)
                except (ValueError,KeyError,TypeError,AttributeError,ArithmeticError):
                    pass
        except Exception:
            result["arms"][arm]=dict(row,events=events)
            break
        result["arms"][arm]=dict(row,events=events)
    return result


def summarize(results,ledger=None):
    if not results or any(r.get("version")!=VERSION for r in results):
        raise ValueError("invalid batch")
    groups={}
    events=[]
    for arm in ARMS:
        rows=[r["arms"].get(arm,{"action":"not_run","events":[]}) for r in results]
        events.extend(e for row in rows for e in row["events"])
        counts={k:sum(r["action"]==k for r in rows)
                for k in ("estimate","partial","clarify","skip","failed","not_run")}
        for field in FIELDS:
            errors=[abs(r["errors"][field]) for r in rows if field in r.get("errors",{})]
            counts[field+"_n"]=len(errors)
            counts[field+"_mae"]=statistics.mean(errors) if errors else None
        relative=[r["ape"] for r in rows if "ape" in r]
        counts["kcal_mape_pct"]=statistics.mean(relative) if relative else None
        counts["within_10"]=sum(r.get("ape",math.inf)<=10 for r in rows)
        counts["grams_missing"]=counts["estimate"]-counts["grams_n"]
        counts["within_10_without_weight"]=sum(r.get("ape",math.inf)<=10 and
                                                 "grams" not in r.get("errors",{}) for r in rows)
        groups[arm]=counts
    paired=[r["arms"] for r in results if all("ape" in r["arms"].get(k,{}) for k in ARMS)]
    changes=[p["photo"]["ape"]-p["weighed"]["ape"] for p in paired]
    weight_pairs=[p for p in paired if all("grams" in p[k]["errors"] for k in ARMS)]
    weight_change=[abs(p["photo"]["errors"]["grams"])-abs(p["weighed"]["errors"]["grams"])
                   for p in weight_pairs]
    cost=costs(events,ledger or {})
    if cost["unpriced"]==len(events):
        cost["model_usd"]=None
        cost["total_usd"]=None
    return dict(plates=len(results),arms=groups,paired=len(paired),
                weight_pairs=len(weight_pairs),
                weight_mae_reduction_g=statistics.mean(weight_change) if weight_change else None,
                improvement_pp=statistics.mean(changes) if changes else None,
                improved=sum(v>0 for v in changes),worse=sum(v<0 for v in changes),cost=cost)


def panel(ctx,st,compress):
    channel=ctx["cfg"].get("vision") or {}
    if (ctx["me"]["role"]!="admin" or channel.get("provider")!="deepseek"
            or channel.get("model")!="deepseek-flash" or not channel.get("key")):
        return
    tr=ctx["tr"]
    with st.expander(tr("管理员 · 称重餐盘对照","Admin · Platos pesados")):
        st.caption(tr("仅用已获授权、无个人信息的测试照片。整份吃完，净重不含容器、骨头和剩菜。参考营养值须独立核算。每张向 DeepSeek 发送两次，第二次附净重。不会写入日记。",
                      "Solo fotos autorizadas sin datos personales. Porción completa sin envase, huesos ni sobras. Usá valores independientes. Dos consultas a DeepSeek, la segunda con peso. Sin guardar en el diario."))
        slot="plate_trials_v1"
        saved=st.session_state.setdefault(slot,{})
        with st.form("weighed_trial",clear_on_submit=False):
            sample=st.number_input(tr("样本编号","Caso"),1,20,1)
            file=st.file_uploader(tr("单张餐盘照","Foto del plato"),type=["jpg","jpeg","png","webp"],key="plate_file")
            inputs=[st.number_input(tr(a,b),0.,limit,value=None,key="plate_"+k) for k,a,b,limit in (
                ("g","实测可食净重 g","Peso comestible g",3000.),
                ("k","整份参考热量 kcal","Energía de referencia kcal",50000.),
                ("p","蛋白质 g（可空）","Proteína g (opcional)",3000.),
                ("c","碳水 g（可空）","Carbohidratos g (opcional)",3000.),
                ("f","脂肪 g（可空）","Grasas g (opcional)",3000.))]
            paid=st.form_submit_button(tr("运行两次计费对照","Ejecutar dos consultas facturables"),disabled=ctx["ai_left"]()<2)
        if paid and ctx["ai_left"]()>=2:
            try:
                ref=reference(*inputs)
                photo=compress(file.getvalue()) if file else None
                if not photo:
                    raise ValueError
                digest=hashlib.sha256(photo).hexdigest()
                if sample in saved or digest in [v[0] for v in saved.values()]:
                    st.warning(tr("本次会话已有该编号或照片，未重复调用。","Número o foto repetidos en esta sesión. Sin consultas."))
                else:
                    outcome=run(ctx,photo,ref,st.session_state.get("lang","zh"))
                    if any(r["events"] for r in outcome["arms"].values()):
                        saved[sample]=(digest,outcome)
                    if any(outcome["arms"].get(k,{}).get("action") in (None,"failed","not_run") for k in ARMS):
                        st.warning(tr("对照未完整运行，已保留可用回执。","Comparación incompleta. Se conservaron los recibos disponibles."))
            except (ValueError,TypeError,OSError):
                st.warning(tr("请核对照片、净重、参考热量和剩余额度。","Verificá foto, peso, energía y cupo disponible."))
        if saved:
            rows={str(k):v[1] for k,v in saved.items()}
            stats=summarize(list(rows.values()))
            st.caption(tr("进步值仅对两次都有热量的样本计算，正值表示补重量后误差下降。缺失成本不按零计。结果只在本次会话保留。",
                          "Mejora solo en pares con ambas estimaciones. Un valor positivo indica menor error. Costos faltantes desconocidos. Resultados solo en esta sesión."))
            st.caption(tr("克重改善只统计两次都给出克重的配对。仅给毫升时不推算克数。",
                          "La mejora de peso requiere gramos en ambas pruebas. No se convierten ml a gramos."))
            st.write(stats)
            st.download_button(tr("下载餐盘评测结果","Descargar resultados de platos"),
                json.dumps(dict(version=VERSION,rows=rows,stats=stats),allow_nan=False,indent=2),
                file_name="plate-trial.json",mime="application/json",key="plate_export")


def merge(exports,ledger=None):
    """Use unique slot numbers across sessions. Do not re-use precomputed totals."""
    rows={}
    for doc in exports:
        if doc.get("version")!=VERSION or not isinstance(doc.get("rows"),dict):
            raise ValueError("wrong export")
        for key,row in doc["rows"].items():
            if key not in {str(i) for i in range(1,21)} or key in rows:
                raise ValueError("unknown or duplicate plate")
            if not isinstance(row,dict) or not isinstance(row.get("arms"),dict) or set(row["arms"]) - set(ARMS):
                raise ValueError("invalid arms")
            for arm in row["arms"].values():
                if arm.get("action") not in {"failed","estimate","clarify","skip","partial","not_run"}:
                    raise ValueError("invalid action")
                if not isinstance(arm.get("events"),list) or len(arm["events"])!=int(arm["action"]!="not_run"):
                    raise ValueError("invalid receipt count")
                if arm["action"]=="estimate":
                    values=[arm["ape"],arm["errors"]["kcal"],*arm["errors"].values()]
                    if not all(type(v) in (float,int) and math.isfinite(v) for v in values) or arm["ape"]<0:
                        raise ValueError("invalid errors")
                elif "ape" in arm or "errors" in arm:
                    raise ValueError("unexpected scores")
            if not any(a["events"] for a in row["arms"].values()):
                raise ValueError("missing attempts")
            rows[key]=row
    return summarize(list(rows.values()),ledger)


if __name__=="__main__":
    import argparse
    from pathlib import Path
    cli=argparse.ArgumentParser(description="Offline merge of trusted plate exports")
    cli.add_argument("files",nargs="+",type=Path)
    cli.add_argument("--ledger",type=Path)
    opts=cli.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(merge([load(f) for f in opts.files],load(opts.ledger) if opts.ledger else None),
                     indent=2,allow_nan=False))
