"""Email/password accounts via Firebase Authentication REST API.

All calls run on the server, so users' browsers never contact Google directly.
Sessions are random tokens kept in a cookie; only their SHA-256 digest is stored
in Firestore, so a database leak does not expose usable session tokens.
"""
import qa_local
import ahead
import hashlib
import json
import re
import secrets
import time
import urllib.error
import urllib.request

BASE = "https://identitytoolkit.googleapis.com/v1/accounts:"
SESSION_DAYS = 30
MIN_PASSWORD = 8
EMAIL_RE = re.compile(r"[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}")


class AuthError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def clean_email(email):
    email = (email or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise AuthError("INVALID_EMAIL")
    return email


def call(key, action, body, locale=None, send=None):
    headers = {"Content-Type": "application/json"}
    if locale:
        headers["X-Firebase-Locale"] = locale
    local = qa_local.enabled()
    base = f"http://{qa_local.AUTH}/identitytoolkit.googleapis.com/v1/accounts:" if local else BASE
    if local:
        key = "demo-key"
    req = urllib.request.Request(base + action + "?key=" + key, json.dumps(body).encode(), headers)
    if send:
        return send(req)
    try:
        with (qa_local.local_open if local else urllib.request.urlopen)(req, timeout=15) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        try:
            message = json.load(e)["error"]["message"]
        except Exception:
            message = "UNKNOWN"
        raise AuthError(re.split(r"[ :]", message, maxsplit=1)[0]) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise AuthError("NETWORK") from None


def sign_up(key, email, password, locale=None, send=None):
    email = clean_email(email)
    if len(password) < MIN_PASSWORD or len(password) > 128:
        raise AuthError("WEAK_PASSWORD")
    data = call(key, "signUp", dict(email=email, password=password, returnSecureToken=True), locale, send)
    try:
        call(key, "sendOobCode", dict(requestType="VERIFY_EMAIL", idToken=data["idToken"]), locale, send)
    except AuthError as error:
        # Account creation already succeeded. Only delivery needs retrying.
        data["verification_error"] = error.code
    return data


def check_verified(key, pending, send=None):
    users = call(key, "lookup", dict(idToken=pending["token"]), send=send).get("users") or []
    if len(users) != 1:
        raise AuthError("INVALID_ID_TOKEN")
    user = users[0]
    if user.get("disabled"):
        raise AuthError("USER_DISABLED")
    if user.get("localId") != pending["uid"] or user.get("email","").lower() != pending["email"]:
        raise AuthError("INVALID_ID_TOKEN")
    return user.get("emailVerified") is True


def sign_in(key, email, password, send=None):
    """Return (uid, email, verified, id_token)."""
    email = clean_email(email)
    if not password:
        raise AuthError("INVALID_LOGIN_CREDENTIALS")
    data = call(key, "signInWithPassword", dict(email=email, password=password, returnSecureToken=True), send=send)
    users = call(key, "lookup", dict(idToken=data["idToken"]), send=send).get("users") or []
    if len(users) != 1 or users[0].get("localId", data["localId"]) != data["localId"]:
        raise AuthError("INVALID_LOGIN_CREDENTIALS")
    user = users[0]
    if user.get("disabled"):
        raise AuthError("USER_DISABLED")
    return data["localId"], user.get("email", email).lower(), user.get("emailVerified") is True, data["idToken"]


def resend_verification(key, id_token, locale=None, send=None):
    call(key, "sendOobCode", dict(requestType="VERIFY_EMAIL", idToken=id_token), locale, send)


def reset_password(key, email, locale=None, send=None):
    """Always looks successful to the caller, so the form cannot reveal which emails exist."""
    try:
        call(key, "sendOobCode", dict(requestType="PASSWORD_RESET", email=clean_email(email)), locale, send)
    except AuthError as e:
        if e.code in ("INVALID_EMAIL", "NETWORK", "TOO_MANY_ATTEMPTS_TRY_LATER"):
            raise


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(sessions, uid, email, now=None, *, email_verified=False):
    token = secrets.token_urlsafe(32)
    now = time.time() if now is None else now
    sessions.document(digest(token)).set(dict(uid=uid, email=email, email_verified=email_verified, created=now, expires=now + SESSION_DAYS * 86400))
    return token


def resume(sessions, token, now=None):
    if not isinstance(token, str) or not 20 <= len(token) <= 100:
        return None
    snap = ahead.get(sessions.document(digest(token)))
    data = snap.to_dict() if snap.exists else None
    if not data or not data.get("uid") or data.get("expires", 0) <= (time.time() if now is None else now):
        return None
    return data


def end_session(sessions, token):
    if isinstance(token, str) and 20 <= len(token) <= 100:
        sessions.document(digest(token)).delete()


def role(email, settings):
    """'admin', 'user' or None. Invite mode (default) only admits listed emails."""
    admins = {e.lower() for e in settings.get("ADMIN_EMAILS", [])}
    if email in admins:
        return "admin"
    if settings.get("REGISTRATION", "invite") == "open":
        return "user"
    invited = {e.lower() for e in settings.get("ALLOWED_EMAILS", [])}
    return "user" if email in invited else None
