"""Opt-in admin measurement of AI-assisted meal saves in this session only."""
from decimal import Decimal
import json
import math
import uuid

SLOT="_meal_cost_v1"
CATEGORIES={
    "cloud":("云计算和数据库操作","Cómputo y operaciones de base de datos"),
    "storage":("存储","Almacenamiento"),
    "network":("网络传输","Transferencia de datos"),
    "image_processing":("另计的图片处理","Procesamiento de imágenes adicional"),
    "human_review":("人工复核","Revisión humana"),
    "other":("其他分摊开销","Otros gastos asignados"),
}


def new():
    return dict(active=True,cycle=uuid.uuid4().hex,rows=[],pending=None)


def active(ss,ctx):
    batch=ss.get(SLOT)
    if batch and batch["active"] and ctx["me"].get("role")=="admin":
        return batch


def begin(ss,ctx,images):
    batch=active(ss,ctx)
    if batch is None:
        return None
    row=dict(route="photo" if images else "text",images=len(images),events=[],status="failed")
    batch["rows"].append(row)
    return row


def money(value):
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1e12:
        raise ValueError("invalid expense")
    return Decimal(str(value))


def measured(cfg,row):
    """Reserve an attempt before the call, even if metering fails entirely."""
    if row is None:
        return cfg
    receipt={}
    row["events"].append(receipt)
    prior=cfg.get("_meter")
    def collect(event):
        try:
            if prior:
                prior(event)
        finally:
            receipt["unsynced"]=bool(event.get("unsynced"))
            try:
                low,high=money(event.get("low_usd")),money(event.get("high_usd"))
                if low<=high:
                    receipt.update(low_usd=float(low),high_usd=float(high))
            except (ValueError,OverflowError):
                pass
    return dict(cfg,_meter=collect)


def draft(ss,ctx,row):
    batch=active(ss,ctx)
    if batch is not None and row is not None and batch["rows"][-1] is row:
        row["status"]="draft"
        batch["pending"]=len(batch["rows"])-1


def confirmed(ss,ctx,*,from_draft,edited):
    batch=active(ss,ctx)
    if batch is None or batch["pending"] is None:
        return
    index=batch["pending"]
    batch["pending"]=None
    row=batch["rows"][index]
    if from_draft and row["status"]=="draft":
        row["status"]="edited" if edited else "saved"


def summarize(rows,ledger=None,invoice=None):
    ledger={} if ledger is None else ledger
    if set(ledger)-CATEGORIES.keys():
        raise ValueError("unexpected category")
    known={k:money(v) for k,v in ledger.items() if v is not None}
    missing=[k for k in CATEGORIES if k not in known]
    overhead=sum(known.values(),Decimal(0))
    events=[e for row in rows for e in row["events"]]
    low=high=Decimal(0)
    unpriced=0
    for e in events:
        if e.get("low_usd") is None or e.get("high_usd") is None:
            unpriced+=1
            continue
        a,b=money(e["low_usd"]),money(e["high_usd"])
        if a>b:
            raise ValueError("reversed range")
        low+=a
        high+=b
    charges=None
    if invoice is not None:
        charges=[money(invoice)]*2
    elif events and not unpriced:
        charges=[low,high]
    def counts(items):
        calls=sum(len(r["events"]) for r in items)
        states={k:sum(r["status"]==k for r in items) for k in ("saved","edited","draft","clarify","skip","failed")}
        return dict(requests=len(items),attempts=calls,retries=sum(max(0,len(r["events"])-1) for r in items),
                    confirmed=states["saved"]+states["edited"],**states)
    overall=counts(rows)
    saved=overall["confirmed"]
    total=[v+overhead for v in charges] if charges and not missing and events else None
    return dict(version="meal-cost-1",currency="USD",**overall,
                channels={k:counts([r for r in rows if r["route"]==k]) for k in ("text","photo")},
                image_submissions=sum(r["images"]*len(r["events"]) for r in rows),
                unpriced=unpriced,unsynced=sum(bool(e.get("unsynced")) for e in events),
                priced_subset_usd=[float(low),float(high)] if len(events)>unpriced else None,
                model_basis="invoice" if invoice is not None else "estimate" if charges else "unknown",
                model_usd=list(map(float,charges)) if charges else None,
                overhead={k:float(v) for k,v in known.items()},missing=missing,
                total_usd=list(map(float,total)) if total else None,
                per_attempt_usd=[float(v/len(events)) for v in total] if total else None,
                per_save_usd=[float(v/saved) for v in total] if total and saved else None)


def panel(ctx,st):
    if ctx["me"].get("role")!="admin":
        return
    tr,ss=ctx["tr"],st.session_state
    with st.expander(tr("AI 饮食记账成本（测试）","Costo de registros con IA (prueba)")):
        st.caption(tr("仅用模拟餐食。统计本会话文字和拍照估算，含失败、重试与追问。只计确认保存的 AI 草稿，含修改后保存，不扣除后续删除。开启统计本身不调用模型。离开会话前请导出。",
                      "Solo comidas simuladas. Incluye texto, fotos, fallos, reintentos y aclaraciones. Cuenta borradores IA guardados, incluso editados, sin descontar bajas posteriores. Activar no llama al modelo. Exportá antes de salir."))
        if SLOT not in ss:
            if st.button(tr("开始本轮统计","Iniciar medición"),key="cost_start"):
                ss[SLOT]=new()
                st.rerun()
            return
        batch=ss[SLOT]
        prefix=batch["cycle"]
        ledger={}
        invoice=None
        if batch["active"]:
            if st.button(tr("结束统计并核算","Finalizar y calcular"),key=prefix+"finish"):
                batch["active"]=False
                batch["pending"]=None
                st.rerun()
        else:
            st.caption(tr("仅填写本轮分摊的美元支出。无支出填 0，未知留空。同一费用只填一次。模型账单需覆盖本轮全部调用，填写后将替代模型估算。",
                          "Solo gastos en USD de esta tanda. Cero si no hubo gasto, vacío si se desconoce. No dupliques cargos. La factura completa reemplaza la estimación del modelo."))
            def amount(label,key):
                return st.number_input(label,0.,1e12,value=None,format="%.8f",step=.0001,key=prefix+key)
            invoice=amount(tr("本轮模型账单（可选）","Factura del modelo (opcional)"),"invoice")
            ledger={k:amount(tr(*names),k) for k,names in CATEGORIES.items()}
        report=summarize(batch["rows"],ledger,invoice)
        st.write(tr("估算请求 / 模型调用 / 重试 / 已保存","Solicitudes / llamadas / reintentos / guardados"),
                 " / ".join(str(report[k]) for k in ("requests","attempts","retries","confirmed")))
        if report["unpriced"] and invoice is None:
            st.warning(tr("存在未计价调用，需补本轮完整模型账单。","Faltan precios. Ingresá la factura completa."))
        if not batch["active"]:
            if report["missing"]:
                st.caption(tr("待补费用 · ","Gastos pendientes · ")+", ".join(tr(*CATEGORIES[k]) for k in report["missing"]))
            for name,field in [(tr("本轮总成本","Costo total"),"total_usd"),(tr("每笔成功记账","Por registro guardado"),"per_save_usd")]:
                bounds=report[field]
                value=tr("暂不可计算","No disponible")
                if bounds:
                    value="USD "+" – ".join(f"{x:.8f}" for x in dict.fromkeys(bounds))
                st.write(name,value)
            st.download_button(tr("下载汇总（不含饮食内容）","Descargar resumen sin comidas"),
                               json.dumps(report,allow_nan=False,indent=2),file_name="meal-cost.json",
                               mime="application/json",key=prefix+"export")
            if st.button(tr("清除本轮统计","Borrar medición"),key=prefix+"clear"):
                del ss[SLOT]
                st.rerun()
        st.json(report,expanded=False)
