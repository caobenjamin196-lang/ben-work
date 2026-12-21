"""Bilingual login gate. Returns the signed-in account or stops the script."""
import json
import streamlit as st
from auth import (AuthError, SESSION_DAYS, MIN_PASSWORD, end_session, new_session,
                  reset_password, resend_verification, resume, role, sign_in, sign_up)

COOKIE = "nt_session"
LOCALES = {"zh": "zh-CN", "es": "es-419"}

MESSAGES = {
    "INVALID_EMAIL": ("邮箱格式不正确。", "El correo no es válido."),
    "WEAK_PASSWORD": (f"密码至少 {MIN_PASSWORD} 位。", f"La contraseña debe tener al menos {MIN_PASSWORD} caracteres."),
    "EMAIL_EXISTS": ("该邮箱已注册，请直接登录或找回密码。", "Ese correo ya está registrado. Inicia sesión o recupera la contraseña."),
    "INVALID_LOGIN_CREDENTIALS": ("邮箱或密码不正确。", "Correo o contraseña incorrectos."),
    "EMAIL_NOT_FOUND": ("邮箱或密码不正确。", "Correo o contraseña incorrectos."),
    "INVALID_PASSWORD": ("邮箱或密码不正确。", "Correo o contraseña incorrectos."),
    "USER_DISABLED": ("该账号已停用，请联系管理员。", "La cuenta está desactivada. Contacta al administrador."),
    "TOO_MANY_ATTEMPTS_TRY_LATER": ("尝试次数过多，请稍后再试。", "Demasiados intentos. Prueba más tarde."),
    "OPERATION_NOT_ALLOWED": ("邮箱登录尚未在 Firebase 开启。", "El acceso por correo no está activado en Firebase."),
    "NETWORK": ("网络连接失败，请稍后再试。", "Error de red. Prueba más tarde."),
}


def lang():
    return st.session_state.get("lang", "zh")


def tr(zh, es):
    return es if lang() == "es" else zh


def explain(error):
    zh, es = MESSAGES.get(error.code, ("登录服务暂时不可用。", "El servicio de acceso no está disponible."))
    st.warning(tr(zh, es))


def write_cookie(value, max_age):
    """Set or clear the session cookie from the browser (Streamlit cannot set cookies server-side)."""
    st.html(f"""<script>
    (function() {{
      var secure = location.protocol === 'https:' ? '; Secure' : '';
      var c = '{COOKIE}=' + {json.dumps(value)} + '; Path=/; Max-Age={int(max_age)}; SameSite=Lax' + secure;
      document.cookie = c;
      try {{ window.parent.document.cookie = c; }} catch (e) {{}}
    }})();
    </script>""", unsafe_allow_javascript=True)


def language_picker(compact=False):
    if "lang" not in st.session_state:
        st.session_state.lang = "es" if st.context.cookies.get("nt_lang") == "es" else "zh"
    choice = st.radio("语言 · Idioma", ["中文", "Español"], horizontal=True,
                      index=1 if lang() == "es" else 0, key="lang_picker",
                      label_visibility="collapsed" if compact else "visible")
    picked = "es" if choice == "Español" else "zh"
    if picked != st.session_state.lang or st.session_state.pop("lang_cookie", False):
        st.session_state.lang = picked
        st.html(f"""<script>(function(){{var c='nt_lang={picked}; Path=/; Max-Age=31536000; SameSite=Lax';
        document.cookie=c; try{{window.parent.document.cookie=c;}}catch(e){{}}}})();</script>""", unsafe_allow_javascript=True)


VOUCH_DOC = ("config", "verified")


def vouched(db):
    """Emails an admin marked as verified by hand (for people whose verification mail never arrives)."""
    try:
        return {e.lower() for e in (db.collection(VOUCH_DOC[0]).document(VOUCH_DOC[1]).get().to_dict() or {}).get("emails", [])}
    except Exception:
        return set()


def set_vouched(db, emails):
    db.collection(VOUCH_DOC[0]).document(VOUCH_DOC[1]).set({"emails": sorted({e.lower() for e in emails})})


def gate(db, settings):
    """Return dict(uid, email, role). Stops the script while signed out."""
    sessions = db.collection("sessions")
    key = settings["FIREBASE_WEB_API_KEY"]
    prior = st.session_state.get("account")
    token = prior.get("token") if prior else st.context.cookies.get(COOKIE)
    found = resume(sessions, token) if token else None
    if found and prior and (found["uid"], found["email"]) != (prior.get("uid"), prior.get("email")):
        found = None
    if found:
        current = role(found["email"], settings)
        if current != "admin" or found.get("email_verified") is True:
            account = dict(uid=found["uid"], email=found["email"], token=token, role=current)
            st.session_state.account = account
            if st.session_state.pop("set_cookie", False):
                write_cookie(token, SESSION_DAYS * 86400)
            return account
    if prior:
        keep = lang()
        st.session_state.clear()
        st.session_state.lang = keep
    if token:
        st.session_state.cleared = True

    if st.session_state.pop("cleared", False):
        write_cookie("", 0)
    language_picker()
    st.title(tr("饮食日记", "Diario de comidas"))
    st.caption(tr("登录后，你的记录只有你自己能看到。", "Tus registros solo los ves tú."))
    locale = LOCALES[lang()]
    tab_in, tab_up, tab_reset = st.tabs([tr("登录", "Entrar"), tr("注册", "Crear cuenta"), tr("忘记密码", "Olvidé mi contraseña")])

    with tab_in:
        with st.form("sign_in"):
            email = st.text_input(tr("邮箱", "Correo"), key="in_email")
            password = st.text_input(tr("密码", "Contraseña"), type="password", key="in_pw")
            go = st.form_submit_button(tr("登录", "Entrar"), type="primary")
        if go:
            try:
                uid, email, verified, id_token = sign_in(key, email, password)
            except AuthError as e:
                explain(e)
            else:
                confirmed = verified
                if not verified and role(email, settings) != "admin" and email in vouched(db):
                    verified = True
                if not verified:
                    st.session_state.unverified = id_token
                    st.info(tr("请先点击验证邮件中的链接，再回来登录。", "Primero abre el enlace del correo de verificación y vuelve a entrar."))
                else:
                    token = new_session(sessions, uid, email, email_verified=confirmed)
                    st.session_state.account = dict(uid=uid, email=email, token=token)
                    st.session_state.set_cookie = True
                    st.rerun()
        if st.session_state.get("unverified") and st.button(tr("重新发送验证邮件", "Reenviar verificación")):
            try:
                resend_verification(key, st.session_state.pop("unverified"), locale)
                st.success(tr("已重新发送，请查收（也看看垃圾邮件）。", "Enviado. Revisa también la carpeta de spam."))
            except AuthError as e:
                explain(e)

    with tab_up:
        with st.form("sign_up"):
            email = st.text_input(tr("邮箱", "Correo"), key="up_email")
            password = st.text_input(tr(f"密码（至少 {MIN_PASSWORD} 位）", f"Contraseña (mínimo {MIN_PASSWORD})"), type="password", key="up_pw")
            again = st.text_input(tr("再次输入密码", "Repite la contraseña"), type="password", key="up_pw2")
            go = st.form_submit_button(tr("注册", "Crear cuenta"), type="primary")
        if go:
            if password != again:
                st.warning(tr("两次输入的密码不一致。", "Las contraseñas no coinciden."))
            else:
                try:
                    sign_up(key, email, password, locale)
                except AuthError as e:
                    explain(e)
                else:
                    st.success(tr("注册成功。验证邮件已发送，点击邮件中的链接后即可登录。",
                                  "Cuenta creada. Te enviamos un correo de verificación; ábrelo y luego entra."))
        st.caption(tr("内测期间，注册后需管理员开通才能使用。", "Durante la prueba, un administrador debe habilitar tu cuenta."))

    with tab_reset:
        with st.form("reset"):
            email = st.text_input(tr("注册邮箱", "Correo de la cuenta"), key="reset_email")
            go = st.form_submit_button(tr("发送重置邮件", "Enviar enlace"))
        if go:
            try:
                reset_password(key, email, locale)
                st.success(tr("如果该邮箱已注册，你会收到重置密码的邮件。", "Si el correo está registrado, recibirás un enlace para cambiar la contraseña."))
            except AuthError as e:
                explain(e)
    st.stop()


def sign_out(db):
    account = st.session_state.get("account") or {}
    end_session(db.collection("sessions"), account.get("token"))
    keep = lang()
    st.session_state.clear()
    st.session_state.lang = keep
    st.session_state.cleared = True
    st.rerun()
