"""Reuse only actual food logs. Never copy identity, dates or deleted flags."""
import datetime as dt
import uuid

import streamlit as st
from google.cloud import firestore as fs
from google.api_core.exceptions import FailedPrecondition
from google.cloud.firestore_v1.field_path import FieldPath
from core import validate, FIELDS, MEALS
from reliability import fingerprint


def snapshot(row):
    item = validate(row)
    for field in ("groups","keys"):
        if isinstance(row.get(field),list):
            item[field] = [x for x in row[field] if isinstance(x,str)]
    return item


def history(rows, day, kind):
    result={}
    for row in rows:
        if row.get("removed") or row.get("kind")!=kind or kind not in MEALS or row["date"]>day:
            continue
        try:
            item=snapshot(row)
        except (ValueError,KeyError):
            continue
        result.setdefault(row["date"],[]).append(item)
    return result


def scale(item, multiplier):
    if not 0 < multiplier <= 5:
        raise ValueError("invalid multiplier")
    data=snapshot(item)
    if multiplier!=1:
        data["food"]=f'{data["food"][:380]} ×{multiplier:g}'
        for key in FIELDS:
            data[key]=round(data[key]*multiplier,1)
    return snapshot(data)


def save_copy(ctx, kind, items, origin="copy"):
    batch=ctx["db"].batch()
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    refs=[]
    # The same destination snapshot and items generate the same create IDs across tabs.
    existing=sorted(k for k,v in ctx["rows_all"].items() if v["date"]==ctx["day"] and v["kind"]==kind)
    removed=sorted(k for k,v in ctx.get("removed",{}).items() if v["kind"]==kind)
    token=fingerprint(ctx["day"],kind,items,existing,removed)
    for i,item in enumerate(items):
        ref=ctx["entries"].document(f"copy_{token}_{i}")
        refs.append(ref)
        batch.create(ref,dict(snapshot(item),date=ctx["day"],kind=kind,created=now,origin=origin))
    results=batch.commit()
    return [(ref.id,res.update_time) for ref,res in zip(refs,results)]


def undo(ctx, saved):
    batch=ctx["db"].batch()
    for doc,version in saved:
        batch.update(ctx["entries"].document(doc),{"removed":True},option=fs.LastUpdateOption(version))
    batch.commit()


def render(ctx,kind,label,inline=False,preset=None):
    day,tr,ss=ctx["day"],ctx["tr"],st.session_state
    meals=history(ctx["rows_all"].values(),day,kind)
    current=meals.pop(day,[])
    prefix=day+kind
    prior=ss.get("last_copy")
    if prior and prior[0]==prefix:
        if all(doc in ctx["rows_all"] for doc,_ in prior[1]):
            if st.button(tr("撤销上次复制","Deshacer copia"),key="undo"+prefix):
                try:
                    undo(ctx,prior[1])
                except FailedPrecondition:
                    st.warning(tr("记录已修改，请逐项检查。","Los registros cambiaron. Revisalos antes de borrar."))
                    return
                ss.pop("last_copy")
                st.rerun()
    if ss.pop("menu_saved",False):
        st.success(tr("已保存到常用套餐。","Menú guardado."))
    templates=ctx["profile"].get("meal_templates") or {}
    choices={d:meals[d] for d in sorted(meals,reverse=True)}
    yesterday=(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat()
    labels={d:tr("和昨天一样","Igual que ayer") if d==yesterday else d for d in choices}
    singles={}
    for row in sorted(ctx["rows_all"].values(),key=lambda r:r["date"],reverse=True):
        if row["date"]<=day and row["kind"] in MEALS and not row.get("removed") and len(singles)<10:
            try:
                singles.setdefault(row["food"],snapshot(row))
            except (KeyError,ValueError):
                continue
    if singles:
        choices["single"]=list(singles.values())
        labels["single"]=tr("最近单品","Alimentos recientes")
    for k,t in templates.items():
        if isinstance(t,dict) and isinstance(t.get("name"),str) and isinstance(t.get("items"),list) and t["items"]:
            choices[k]=t["items"]
            labels[k]=tr("套餐 · ","Menú · ")+str(t["name"])
    if current:
        choices["save"]=current
        labels["save"]=tr("将本餐存为套餐","Guardar esta comida")
    if not choices:
        if inline:
            st.info(tr("还没有历史记录。先用拍照、文字或手填记一次，之后就能一键重复。","Todavía no hay historial. Registrá una comida y después podrás repetirla."))
        return
    heading = tr("和昨天一样 · 历史与套餐","Igual que ayer · Historial y menús") if yesterday in meals else tr("历史餐次与常用套餐","Historial y menús guardados")
    with (st.container(border=True,key="card_reuse") if inline else st.expander(heading)):
        selected=preset or st.selectbox(tr("选择来源","Origen"),list(choices),format_func=labels.get,key="src"+prefix)
        items=choices[selected]
        if selected=="single":
            food=st.selectbox(tr("最近单品","Alimentos recientes"),list(singles),key="single"+prefix)
            items=[singles[food]]
        if len(items)>40:
            st.info(tr("单次最多 40 项，请分餐记录。","Máximo 40 elementos."))
            return
        if not preset and selected in templates:
            with st.popover(tr("移除此套餐","Quitar este menú")):
                if st.button(tr("确认移除，保留历史记录","Confirmar, sin borrar el historial"),key="confirm"+selected):
                    ctx["root"].update({FieldPath("meal_templates",selected).to_api_repr():fs.DELETE_FIELD})
                    st.rerun()
        if current and selected!="save":
            st.caption(tr("本餐已有记录。相同食物默认不勾选，确认后仅追加。","Ya hay registros. Los repetidos se desmarcan. Solo se agrega lo seleccionado."))
        key=fingerprint(prefix,selected,items,current)
        output=[]
        for i,item in enumerate(items):
            mark=key+str(i)
            include=st.checkbox(item["food"],value=selected=="save" or not any(x["food"]==item["food"] for x in current),key="take"+mark)
            if include:
                n=st.number_input(tr("份量倍数","Porciones"),.1,5.,1.,.1,key="scale"+mark)
                try:
                    output.append(scale(item,n))
                except (ValueError,KeyError):
                    st.warning(tr("请核对份量。","Revisá las porciones."))
                    return
        if not output:
            st.caption(tr("请勾选至少一项。","Seleccioná al menos un alimento."))
            return
        kcal=sum(x["calories"] for x in output)
        protein=sum(x["protein"] for x in output)
        st.caption(f'{day} · {label} · {kcal:.0f} kcal · {tr("蛋白质","Proteína")} {protein:.1f} g')
        if selected=="save":
            title=st.text_input(tr("套餐名称","Nombre del menú"),max_chars=32,key="menu"+prefix).strip()
            if st.button(tr("保存为套餐","Guardar menú"),disabled=not title,key="save"+key):
                if any(t.get("name","").casefold()==title.casefold() for t in templates.values() if isinstance(t,dict)):
                    st.warning(tr("已有同名套餐。","Ya existe ese nombre."))
                    return
                if len(templates)>=20:
                    st.warning(tr("已满 20 个套餐，请先移除一个。","Límite de 20 menús."))
                    return
                ctx["root"].update({"meal_templates.m"+uuid.uuid4().hex:dict(name=title,items=output)})
                ss.menu_saved=True
                st.rerun()
        elif st.button(tr("确认加到","Agregar a ")+label,key="copy"+key,type="primary"):
            try:
                saved=save_copy(ctx,kind,output)
            except Exception:
                st.warning(tr("保存结果不确定，请先刷新核对。","Actualizá antes de volver a guardar."))
                return
            if preset:
                ss.saves=ss.get("saves",0)+1
            ss.last_copy=(prefix,saved)
            ss.just_saved=dict(food=" + ".join(x["food"] for x in output),kind=kind,date=day,calories=kcal)
            st.rerun()


def yesterday_context(text, rows, day, kind):
    import re
    if not re.search(r"昨天.{0,6}(一样|相同|照旧)|照昨天|同昨天|igual (?:que |a )?ayer|lo mismo (?:que |de )?ayer",text,re.I):
        return None
    yesterday=(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat()
    return [item["food"] for item in history(rows,day,kind).get(yesterday,[])]
