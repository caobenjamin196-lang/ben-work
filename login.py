"""Bilingual login gate. Returns the signed-in account or stops the script."""
import streamlit as st
import browser
from auth import (check_verified, clean_email, AuthError, SESSION_DAYS, MIN_PASSWORD, end_session, new_session,
                  reset_password, resend_verification, resume, role, sign_in, sign_up)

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


def restore_language():
    if "lang" not in st.session_state:
        st.session_state.lang = "es" if (st.session_state.get("memory") or {}).get("lang") == "es" else "zh"


def select_language():
    st.session_state.lang = "es" if st.session_state.lang_picker == "Español" else "zh"
    st.session_state.lang_changed = True


def language_picker(compact=False):
    restore_language()
    choice = st.radio("语言 · Idioma", ["中文", "Español"], horizontal=True,
                      index=1 if lang() == "es" else 0, key="lang_picker", on_change=select_language,
                      label_visibility="collapsed" if compact else "visible")
    picked = "es" if choice == "Español" else "zh"
    if picked != st.session_state.lang or st.session_state.pop("lang_changed", False):
        st.session_state.lang = picked
        browser.keep_language(picked)


VOUCH_DOC = ("config", "verified")


def vouched(db):
    """Emails an admin marked as verified by hand (for people whose verification mail never arrives)."""
    try:
        return {e.lower() for e in (db.collection(VOUCH_DOC[0]).document(VOUCH_DOC[1]).get().to_dict() or {}).get("emails", [])}
    except Exception:
        return set()


def set_vouched(db, emails):
    db.collection(VOUCH_DOC[0]).document(VOUCH_DOC[1]).set({"emails": sorted({e.lower() for e in emails})})


def finish_login(sessions, uid, email, verified, remember=False):
    from google.api_core.exceptions import GoogleAPICallError, RetryError
    try:
        token = new_session(sessions, uid, email, email_verified=verified)
    except (GoogleAPICallError, RetryError):
        st.warning(tr("账号已验证，登录会话暂时无法保存。请稍后重试，无需重新注册。",
                      "Cuenta verificada. No pudimos guardar la sesión. Volvé a intentar sin registrarte de nuevo."))
        st.stop()
    st.session_state.pop("pending_verify", None)
    st.session_state.account = dict(uid=uid, email=email, token=token)
    st.session_state.keep_login = dict(days=SESSION_DAYS if remember else None)
    st.rerun()


def verification_panel(key, sessions, locale):
    pending = st.session_state.get("pending_verify")
    if not pending:
        return
    with st.container(border=True):
        st.subheader(tr("账号已创建 · 等待邮箱验证", "Cuenta creada · Verificá tu correo"))
        st.text(pending["email"])
        if pending.get("error"):
            st.warning(tr("未能确认邮件发送成功。请先查收，未收到可重发，无需重新注册。",
                          "No se confirmó el envío. Revisá tu correo o reenviá el mensaje sin crear otra cuenta."))
        st.write(tr("点击最新验证邮件中的链接，然后回到这里检查结果。若链接打开后空白，可先点下方按钮检查，仍未验证时请在系统浏览器打开邮件链接。",
                    "Abrí el enlace del último correo y volvé aquí. Si la página queda en blanco, comprobá el estado y, si sigue pendiente, abrí el enlace en tu navegador."))
        check = st.button(tr("我已验证，继续登录", "Ya verifiqué, entrar"), type="primary")
        resend = st.button(tr("重新发送验证邮件", "Reenviar verificación"))
        if st.button(tr("返回登录或更换账号","Volver o cambiar de cuenta")):
            st.session_state.pop("pending_verify", None)
            st.rerun()
        if check or resend:
            try:
                if check_verified(key, pending):
                    finish_login(sessions, pending["uid"], pending["email"], True, pending.get("remember", False))
                elif resend:
                    resend_verification(key, pending["token"], locale)
                    pending.pop("error", None)
                    pending["sent"] = True
                    st.rerun()
                else:
                    st.info(tr("暂未收到验证确认。请检查最新邮件或稍后重试。","Todavía no se confirmó. Revisá el último correo o volvé a intentar."))
            except AuthError as e:
                if e.code in ("INVALID_ID_TOKEN","TOKEN_EXPIRED","USER_NOT_FOUND","USER_DISABLED"):
                    st.session_state.pop("pending_verify", None)
                    st.session_state.login_notice = tr("请用原邮箱和密码重新登录，无需重复注册。","Volvé a entrar con tu correo y contraseña. No hace falta registrarte otra vez.")
                    st.rerun()
                explain(e)
        elif pending.pop("sent", False):
            st.success(tr("验证邮件已发送，请同时检查垃圾邮件。","Correo enviado. Revisá también el spam."))
    st.stop()


def opening():
    """Shown for a moment while the browser hands over what it remembers."""
    st.html('''<style>.stApp{background:#C9F0E6 url(app/static/art/scene_light.svg) center bottom/auto 380px repeat-x!important}
      [data-testid="stHeader"]{background:transparent!important}.opening{display:flex;flex-direction:column;align-items:center;padding-top:24vh;font-weight:700;color:#0B5C41}
      .opening img{width:150px;height:150px}.st-key-skip_opening{opacity:0;animation:late .3s 5s forwards;align-items:center}@keyframes late{to{opacity:1}}</style>
      <div class="opening"><img src="app/static/art/light_wave.svg" alt=""><span>饮食日记 · Diario de comidas</span></div>''')
    with st.container(key="skip_opening"):
        if st.button("直接登录 · Entrar", key="skip_opening_button"):
            st.session_state.memory = {}
            st.rerun()
    st.stop()


def forget_account():
    """Start over in this tab, keeping only the language and the email to fill in."""
    keep, memory = lang(), st.session_state.get("memory") or {}
    account = st.session_state.get("account") or {}
    st.session_state.clear()
    st.session_state.lang = keep
    st.session_state.memory = dict(token=None, lang=keep, email=memory.get("email") or account.get("email"))
    st.session_state.cleared = True


def gate(db, settings):
    """Return dict(uid, email, role). Stops the script while signed out."""
    if "account" not in st.session_state and browser.memory() is None:
        opening()
    memory = st.session_state.get("memory") or {}
    restore_language()
    sessions = db.collection("sessions")
    key = settings["FIREBASE_WEB_API_KEY"]
    prior = st.session_state.get("account")
    token = prior.get("token") if prior else memory.get("token")
    found = resume(sessions, token) if token else None
    if found and prior and (found["uid"], found["email"]) != (prior.get("uid"), prior.get("email")):
        found = None
    if found:
        current = role(found["email"], settings)
        if current != "admin" or found.get("email_verified") is True:
            account = dict(uid=found["uid"], email=found["email"], token=token, role=current, email_verified=found.get("email_verified") is True)
            st.session_state.account = account
            keep = st.session_state.pop("keep_login", None)
            if keep:
                browser.keep_login(token, found["email"], keep["days"])
            return account
    if token:
        forget_account()
    if st.session_state.pop("cleared", False):
        browser.drop_login()
    language_picker()
    st.html('''<style>h1{font-size:1.75rem!important;padding:.4rem 0 0!important}.block-container{max-width:480px!important;padding-top:1.2rem!important}
      .brandrow{display:flex;justify-content:center;align-items:flex-end;background:#C9F0E6 url(app/static/art/scene_light.svg) center bottom/auto 230px repeat-x;border-radius:30px 30px 30px 10px;padding:34px 8px 4px;overflow:hidden}
      .brandrow img{width:21%;max-width:104px;min-width:0;margin:0 -1.2%;animation:hello 2.6s ease-in-out infinite}.brandrow img:nth-child(3){width:30%;max-width:146px;z-index:1}
      .brandrow img:nth-child(odd){animation-delay:.5s}@keyframes hello{0%,100%{transform:none}50%{transform:translateY(-5px)}}
      .stApp{background:#F1FAEF}[data-testid="stHeader"]{background:transparent!important}[data-testid="stForm"]{background:#fff;border:0;border-radius:30px 30px 30px 10px}
      [data-testid="stTextInputRootElement"]{background:#F1FAEF!important}
      .stFormSubmitButton button[data-testid="stBaseButton-primaryFormSubmit"]{background:#0B7A55;border:0;border-radius:20px 20px 20px 8px;min-height:52px;padding-bottom:.75rem;box-shadow:inset 0 -5px 0 #08583D}
      .stFormSubmitButton button p{font-weight:800}
      @media (prefers-reduced-motion:reduce){.brandrow img{animation:none}}</style>
      <div class="brandrow">'''+"".join(f'<img src="app/static/art/{k}_wave.svg" alt="">' for k in ("power","balance","light","nourish","kids"))+"</div>")
    st.title(tr("饮食日记", "Diario de comidas"))
    st.caption(tr("登录后，你的记录只有你自己能看到。", "Tus registros solo los ves tú."))
    locale = LOCALES[lang()]
    verification_panel(key, sessions, locale)
    notice = st.session_state.pop("login_notice", None)
    if notice:
        st.info(notice)
    tab_in, tab_up, tab_reset = st.tabs([tr("登录", "Entrar"), tr("注册", "Crear cuenta"), tr("忘记密码", "Olvidé mi contraseña")])

    with tab_in:
        with st.form("sign_in"):
            email = st.text_input(tr("邮箱", "Correo"), value=memory.get("email") or "", key="in_email", autocomplete="username")
            password = st.text_input(tr("密码", "Contraseña"), type="password", key="in_pw", autocomplete="current-password")
            remember = st.checkbox(tr(f"在此设备保持登录 {SESSION_DAYS} 天", f"Mantener sesión por {SESSION_DAYS} días"), value=True, key="remember_login")
            st.caption(tr("勾选后，下次打开直接进入，不用再输密码。共用的手机或电脑请取消勾选。","Si lo dejás marcado, la próxima vez entrás directo, sin contraseña. Desmarcalo en equipos compartidos."))
            go = st.form_submit_button(tr("登录", "Entrar"), type="primary", use_container_width=True)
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
                    st.session_state.pending_verify = dict(uid=uid, email=email, token=id_token, remember=remember)
                    st.rerun()
                else:
                    finish_login(sessions, uid, email, confirmed, remember)

    with tab_up:
        with st.form("sign_up"):
            email = st.text_input(tr("邮箱", "Correo"), key="up_email")
            password = st.text_input(tr(f"密码（至少 {MIN_PASSWORD} 位）", f"Contraseña (mínimo {MIN_PASSWORD})"), type="password", key="up_pw", autocomplete="new-password")
            again = st.text_input(tr("再次输入密码", "Repite la contraseña"), type="password", key="up_pw2", autocomplete="new-password")
            go = st.form_submit_button(tr("注册", "Crear cuenta"), type="primary", use_container_width=True)
        if go:
            if password != again:
                st.warning(tr("两次输入的密码不一致。", "Las contraseñas no coinciden."))
            else:
                try:
                    created = sign_up(key, email, password, locale)
                except AuthError as e:
                    if e.code == "EMAIL_EXISTS":
                        st.session_state.login_notice = tr("账号已存在。请直接登录，未验证时可重新发信。","La cuenta ya existe. Iniciá sesión para reenviar la verificación si hace falta.")
                        st.rerun()
                    elif e.code == "NETWORK":
                        st.warning(tr("暂时无法确认账号是否创建，请先尝试用原邮箱登录。","No se pudo confirmar el registro. Probá iniciar sesión primero."))
                    else:
                        explain(e)
                else:
                    st.session_state.pending_verify = dict(uid=created["localId"], email=clean_email(email),
                        token=created["idToken"], error=created.get("verification_error"),
                        sent=not created.get("verification_error"))
                    st.rerun()
        if settings.get("REGISTRATION","invite") != "open":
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
    forget_account()
    st.rerun()
