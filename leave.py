"""Leave for good: every record of one person, their access, their sessions and their sign-in.

The order matters. Records go first and are checked to be gone; the sign-in goes last, so that after any failure the
person can still come back and press the button again.
"""
import streamlit as st

import ahead
import auth
import ui


class Unfinished(Exception):
    pass


def erase(db, uid, email):
    """Everything stored about this person except the sign-in itself. Safe to repeat."""
    from google.cloud.firestore_v1.base_query import FieldFilter
    root = db.collection("nutrition_v2").document(uid)
    try:
        db.recursive_delete(root)               # sub-collections of any name, also ones added later
        if root.get().exists or any(True for _ in root.collections()):
            raise Unfinished("records")
        for path in ("access", "verified"):
            ref = db.collection("config").document(path)
            listed = (ref.get().to_dict() or {}).get("emails", [])
            if email in [e.lower() for e in listed]:
                ref.set({"emails": [e for e in listed if e.lower() != email]})
        ref = db.collection("config").document("bindings")
        items = (ref.get().to_dict() or {}).get("items", [])
        if any(i["email"] == email for i in items):
            ref.set({"items": [i for i in items if i["email"] != email]})
        for snap in db.collection("beta_codes").where(filter=FieldFilter("used_by", "==", uid)).stream():
            snap.reference.update({"used_by": "deleted"})
        db.collection("beta_access").document(uid).delete()
        for snap in db.collection("sessions").where(filter=FieldFilter("uid", "==", uid)).stream():
            snap.reference.delete()             # signs every device out
    finally:
        ahead.forget(uid)


def leave(db, key, me, password, send=None):
    uid, email, _, token = auth.sign_in(key, me["email"], password, send=send)
    if uid != me["uid"]:
        raise auth.AuthError("INVALID_LOGIN_CREDENTIALS")
    erase(db, uid, email)
    auth.call(key, "delete", dict(idToken=token), send=send)


def page(ctx):
    import login
    tr, me = ctx["tr"], ctx["me"]
    if me["role"] == "admin":
        st.info(tr("管理员账号不能在这里注销。请先在 Streamlit Secrets 的 ADMIN_EMAILS 里移除这个邮箱。",
                   "Una cuenta de administrador no se elimina acá. Primero quitá el correo de ADMIN_EMAILS en Secrets."))
        return
    st.markdown(tr(
        "注销后会永久删除，**无法恢复**：\n- 个人资料、饮食、体重、饮水、每周方案\n- 孩子的记录、我的食品、Agent 的记录\n- 登录账号，所有设备都会退出",
        "Se borra para siempre, **sin vuelta atrás**:\n- Perfil, comidas, peso, agua y planes\n- Registros de niños, mis alimentos y lo que anotó el Agente\n- La cuenta de acceso; se cierra la sesión en todos los dispositivos"))
    st.caption(tr("数据库服务商的系统备份可能还会保留一段时间。旧版 App 里的档案不在这里，需要联系管理员删除。",
                  "Las copias del proveedor pueden durar un tiempo más. Los perfiles de la versión anterior no están acá: pedí su borrado al administrador."))
    st.button(tr("先下载我的数据", "Primero descargar mis datos"), key="leave_backup", width="stretch", on_click=ui.put, kwargs=dict(me_sub="backup"))
    with st.form("leave", border=True):
        password = st.text_input(tr("输入登录密码", "Tu contraseña"), type="password", key="leave_pw", autocomplete="current-password")
        sure = st.checkbox(tr("我明白数据删除后无法恢复", "Entiendo que los datos no se pueden recuperar"), key="leave_sure")
        go = st.form_submit_button(tr("永久注销账号", "Eliminar mi cuenta para siempre"), width="stretch")
    if not go:
        return
    if not sure:
        st.warning(tr("请先勾选确认。", "Marcá la confirmación primero."))
        return
    try:
        with st.spinner(tr("正在删除，请不要关闭页面…", "Eliminando, no cierres la página…")):
            leave(ctx["db"], ctx["auth_key"], me, password)
    except auth.AuthError as e:
        login.explain(e)
        return
    except Exception as e:
        print("account deletion unfinished", type(e).__name__)
        st.error(tr("没有全部删完，账号还在。请再试一次。", "No se pudo borrar todo y la cuenta sigue activa. Probá de nuevo."))
        return
    login.forget_account()
    st.session_state.memory["email"] = None
    st.session_state.login_notice = tr("账号和数据已删除。", "La cuenta y los datos fueron eliminados.")
    st.rerun()
