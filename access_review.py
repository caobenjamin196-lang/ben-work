"""Server-side beta admission after authentication. No client-supplied roles."""
import ahead
import datetime as dt
import hashlib
import secrets

import streamlit as st
from google.cloud import firestore as fs
from google.api_core.exceptions import AlreadyExists, FailedPrecondition

UTC = dt.timezone.utc
STATUS = {"pending":("待审核","Pendiente"), "approved":("已开通","Activo"),
          "denied":("未通过","Rechazado"), "paused":("已暂停","Suspendido")}


def effective(state, allowed):
    if state in ("paused","denied"):
        return state
    if state=="approved" or (state=="pending" and allowed):
        return "approved"
    return "pending"


def code_id(code):
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def issue(db, admin):
    code = secrets.token_hex(8).upper()
    db.collection("beta_codes").document(code_id(code)).create({
        "expires":dt.datetime.now(UTC)+dt.timedelta(days=7), "issuer":admin,
        "created":fs.SERVER_TIMESTAMP})
    return code


def consume(tx, request, ticket, uid, email, now):
    row = request.get(transaction=tx).to_dict() or {}
    if row.get("state")!="pending" or row.get("email")!=email:
        return False
    data = ticket.get(transaction=tx).to_dict() or {}
    if data.get("used_by") or data.get("expires",now)<=now:
        return False
    tx.update(ticket,dict(used_by=uid, used_at=fs.SERVER_TIMESTAMP))
    tx.update(request,dict(state="approved", via="code", changed=fs.SERVER_TIMESTAMP))
    return True


def admit(db, me, invited, tr, sign_out, draw_header):
    if me["role"]=="admin":
        return
    uid, email = me["uid"], me["email"]
    ref = db.collection("beta_access").document(uid)
    row = ahead.get(ref).to_dict()
    allowed = me["role"]=="user" or email in invited
    today = dt.datetime.now(UTC).date().isoformat()
    if not row:
        try:
            ref.create(dict(email=email,state="pending",first=fs.SERVER_TIMESTAMP,last_day=today))
            row = dict(email=email,state="pending",last_day=today)
        except AlreadyExists:
            row = ref.get().to_dict() or {}
    if row.get("email")!=email:
        st.warning(tr("账号资料已变更，请联系管理员。","La cuenta cambió. Contactá al administrador."))
        if st.button(tr("退出","Salir")):
            sign_out(db)
        st.stop()
    state = effective(row.get("state"),allowed)
    if state=="approved":
        if row.get("last_day")!=today:
            ref.update(dict(last_day=today))
        me["role"]="user"
        return
    draw_header("light")
    if state=="pending":
        import html, companions
        steps = [(tr("账号已建好","Cuenta creada"), html.escape(email), "ok"),
                 (tr("等管理员开通","Falta que un administrador la active"), tr("这是小范围内测，管理员会逐个人工开通。认识邀请你的人，可以直接提醒一声。","Es una prueba cerrada y cada acceso se aprueba a mano. Si conocés a quien te invitó, avisale."), "now"),
                 (tr("填资料，开始用","Completar tus datos y empezar"), tr("开通后回到这一页，点「看看开通了没」就能进去。","Cuando te activen, volvé acá y tocá «Ver si ya está»."), "")]
        st.html(f'''<div class="hero"><div class="top"><img class="anim-bob" src="app/static/{companions.pose("light",False,"wave")}" alt="" style="width:104px;height:104px;margin:-8px">
          <div><div style="font-size:1.25rem;font-weight:650">{tr("就差一步了","Falta un paso")}</div>
          <div class="sub">{tr("申请已经自动提交，不用重复注册。","Tu solicitud ya se envió, no hace falta registrarte otra vez.")}</div></div></div></div>
          <ol class="steps">'''+"".join(f'<li class="{c}"><b>{t}</b><span>{x}</span></li>' for t,x,c in steps)+"</ol>")
        if me.get("email_verified"):
            with st.form("redeem",clear_on_submit=True):
                code = st.text_input(tr("有邀请码？","¿Tenés un código?"),max_chars=32,placeholder=tr("16 位字母和数字，有就能马上开通","16 letras y números: activa al instante"))
                if st.form_submit_button(tr("使用邀请码开通","Activar con código"),type="primary"):
                    ticket=db.collection("beta_codes").document(code_id(code))
                    if code.strip() and fs.transactional(consume)(db.transaction(),ref,ticket,uid,email,dt.datetime.now(UTC)):
                        st.rerun()
                    st.warning(tr("邀请码无效、过期或已使用。请检查或刷新状态。","Código inválido, vencido o usado. Actualizá el estado."))
        else:
            st.caption(tr("使用邀请码需完成邮箱验证并重新登录。","Verificá el correo y volvé a entrar para usar un código."))
    else:
        st.subheader(tr(*STATUS[state]))
        st.text(email)
        st.info(tr("如需复核，请联系管理员。","Contactá al administrador para una revisión."))
    if st.button(tr("看看开通了没","Ver si ya está"),type="primary",width="stretch"):
        st.rerun()
    if st.button(tr("退出并切换账号","Cambiar cuenta"),width="stretch"):
        sign_out(db)
    st.stop()


def panel(db, me, invited, settings, tr):
    from auth import role
    if me.get("role")!="admin":
        st.stop()
    st.subheader(tr("内测审核","Acceso a la prueba"))
    groups={key:[] for key in STATUS}
    for snap in db.collection("beta_access").stream():
        row=snap.to_dict()
        email=row["email"]
        base=role(email,settings)
        if base=="admin":
            continue
        state=effective(row["state"],base=="user" or email in invited)
        groups[state].append((snap,row))
    today=dt.datetime.now(UTC).date().isoformat()
    active=sum(r.get("last_day")==today for _,r in groups["approved"])
    st.caption(tr(f'已开通 {len(groups["approved"])} · 今日访问 {active}（UTC，仅统计新版访问过的普通账号）',
                  f'Activos {len(groups["approved"])} · Hoy {active} (UTC, solo cuentas vistas desde la actualización)'))
    if st.button(tr("生成单次邀请码 · 7 天有效","Crear código de un uso · 7 días")):
        st.code(issue(db,me["uid"]))
        st.caption(tr("仅显示本次，请复制后私下交给受邀人。","Se muestra una vez. Copialo y compartilo en privado."))
    actions={"pending":["approved","denied"],"approved":["paused"],"paused":["approved"],"denied":["approved"]}
    for state,items in groups.items():
        with st.expander(f"{tr(*STATUS[state])} · {len(items)}",expanded=state=="pending"):
            for snap,row in items:
                st.text(row["email"])
                first=row.get("first")
                if first:
                    st.caption(tr("首次申请或访问 ","Primera solicitud o visita ")+first.strftime("%Y-%m-%d %H:%M UTC"))
                with st.container(horizontal=True):
                    for dest in actions[state]:
                        label={"approved":tr("通过","Aprobar") if state=="pending" else tr("恢复","Restaurar"),
                               "denied":tr("拒绝","Rechazar"),"paused":tr("暂停","Suspender")}[dest]
                        if st.button(label,key=f"review_{snap.id}_{state}_{dest}"):
                            try:
                                snap.reference.update(dict(state=dest,via="admin",reviewer=me["uid"],changed=fs.SERVER_TIMESTAMP),
                                                      option=fs.LastUpdateOption(snap.update_time))
                            except FailedPrecondition:
                                st.warning(tr("状态已变化，请刷新。","El estado cambió. Actualizá la página."))
                                st.stop()
                            st.rerun()
