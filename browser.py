"""What the page keeps in the user's own browser (sign-in, language) and the photo picker.

Streamlit Community Cloud does not pass the browser's cookies on to the app, so the page reads its own storage and
hands the values over. Photos are shrunk on the phone before they travel: any size and format the phone can open works.
"""
import base64
import json

import streamlit as st

KEEP = "nt_session"

READ = """
export default function({ setStateValue }) {
  const out = { token: null, lang: null, email: null };
  try { out.token = sessionStorage.getItem('nt_session'); } catch (e) {}
  try {
    const kept = JSON.parse(localStorage.getItem('nt_session') || 'null');
    if (!out.token && kept && kept.until > Date.now()) out.token = kept.token;
    out.lang = localStorage.getItem('nt_lang');
    out.email = localStorage.getItem('nt_email');
  } catch (e) {}
  setStateValue('found', out);
}
"""

PHOTO_CSS = """
:host { display: block; }
.row { display: flex; gap: 10px; }
label { position: relative; overflow: hidden; box-sizing: border-box; display: flex; align-items: center; justify-content: center; gap: 8px; flex: 1 1 0; min-height: 56px; padding: 0 10px 5px;
  font: 800 1rem/1.25 system-ui, "PingFang SC", sans-serif; text-align: center; cursor: pointer; border-radius: var(--r); }
label.main { background: var(--solid); color: #fff; box-shadow: inset 0 -5px 0 var(--edge); flex-grow: 1.35; }
label.alt { background: var(--card); color: var(--ink); border: 1.5px solid var(--line); padding-bottom: 0; }
label:focus-within { outline: 3px solid var(--line); outline-offset: 2px; }
label:active { transform: translateY(1px); }
svg { width: 22px; height: 22px; flex: none; }
input { position: absolute; inset: 0; opacity: 0; width: 100%; height: 100%; cursor: pointer; font-size: 0; }
.busy label { opacity: .55; pointer-events: none; }
p { margin: 10px 2px 0; font: 600 .9rem/1.45 system-ui, "PingFang SC", sans-serif; color: var(--ink); }
p:empty { display: none; }
p.bad { color: var(--bad); }
"""

PHOTO_HTML = """
<div class="row">
  <label class="main"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/></svg><span id="cam"></span><input id="camera" type="file" accept="image/*" capture="environment"></label>
  <label class="alt"><span id="alb"></span><input id="album" type="file" accept="image/*" multiple></label>
</div><p id="note" role="status"></p>
"""

PHOTO_JS = """
const SIDE = 1440, WAIT = 9000, TRIES = 4;

function shrink(file) {
  return new Promise((done, fail) => {
    const url = URL.createObjectURL(file), im = new Image();
    im.onload = () => {
      const k = Math.min(1, SIDE / Math.max(im.naturalWidth, im.naturalHeight));
      const c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(im.naturalWidth * k));
      c.height = Math.max(1, Math.round(im.naturalHeight * k));
      c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      const out = c.toDataURL('image/jpeg', 0.82);
      out.startsWith('data:image/jpeg') ? done(out.split(',')[1]) : fail(new Error('encode'));
    };
    im.onerror = () => { URL.revokeObjectURL(url); fail(new Error('decode')); };
    im.src = url;
  });
}

export default function(component) {
  const { data, parentElement, setTriggerValue } = component;
  const $ = (id) => parentElement.querySelector('#' + id);
  const row = parentElement.querySelector('.row'), note = $('note'), t = data.text;
  for (const [k, v] of Object.entries(data.look)) { row.parentNode.host ? row.parentNode.host.style.setProperty(k, v) : row.parentNode.style.setProperty(k, v); }
  $('camera').parentNode.className = data.count ? 'alt' : 'main';
  $('cam').textContent = data.count ? t.more : t.camera;
  $('alb').textContent = t.album;
  const say = (text, bad) => { note.textContent = text; note.className = bad ? 'bad' : ''; };
  const box = parentElement.box = parentElement.box || {};
  box.send = setTriggerValue;

  const stop = () => { clearInterval(box.timer); box.timer = null; row.classList.remove('busy'); };
  if (box.id && data.got === box.id) { stop(); box.id = box.load = null; say(''); }

  // Coming back from the camera the connection may still be down, so repeat until the server says it has the photos.
  const push = () => {
    stop(); row.classList.add('busy'); say(t.sending); box.left = TRIES;
    const once = () => {
      if (!parentElement.isConnected) return stop();
      if (box.left-- === 0) { stop(); say(t.offline, true); return; }
      box.send('photos', { id: box.id, list: box.load });
    };
    once(); box.timer = setInterval(once, WAIT);
  };

  const take = async (input) => {
    const files = Array.from(input.files || []).slice(0, Math.max(0, data.max - data.count));
    if (!files.length) return;
    row.classList.add('busy'); say(t.working);
    const list = [];
    for (const f of files) { try { list.push(await shrink(f)); } catch (e) {} }
    input.value = '';
    if (!list.length) { row.classList.remove('busy'); say(t.unreadable, true); return; }
    box.id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8); box.load = list;
    push();
  };
  $('camera').onchange = (e) => take(e.target);
  $('album').onchange = (e) => take(e.target);
  note.onclick = () => { if (box.load && !box.timer) push(); };
}
"""

_reader = st.components.v2.component("nt_reader", js=READ)
_photos = st.components.v2.component("nt_photos", html=PHOTO_HTML, css=PHOTO_CSS, js=PHOTO_JS)


def _js(value):
    """A value as a script literal. No "<", so the HTML filter leaves the script alone."""
    return json.dumps(value).replace("<", "\\u003c")


def _run(body):
    st.html("<script>(() => { try { " + body + " } catch (e) {} })();</script>", unsafe_allow_javascript=True)


def memory():
    """dict(token, lang, email) kept by this browser, or None while the page is still handing it over."""
    if "memory" not in st.session_state:
        found = _reader(key="nt_reader", default={"found": None}, on_found_change=lambda: None).found
        if found is None:
            return None
        st.session_state.memory = {k: v if isinstance((v := found.get(k)), str) else None for k in ("token", "lang", "email")}
    return st.session_state.memory


def keep_login(token, email, days=None):
    """days: how long to stay signed in on this device; None keeps it for this tab only."""
    if days:
        _run(f"localStorage.setItem('{KEEP}', JSON.stringify({{ token: {_js(token)}, until: Date.now() + {int(days)} * 864e5 }}));"
             f"localStorage.setItem('nt_email', {_js(email)}); sessionStorage.removeItem('{KEEP}');")
    else:
        _run(f"sessionStorage.setItem('{KEEP}', {_js(token)}); localStorage.removeItem('{KEEP}'); localStorage.removeItem('nt_email');")


def drop_login():
    """Sign out on this device. The old cookie goes too."""
    _run(f"sessionStorage.removeItem('{KEEP}'); localStorage.removeItem('{KEEP}'); document.cookie = '{KEEP}=; Path=/; Max-Age=0';")


def keep_language(lang):
    _run(f"localStorage.setItem('nt_lang', {_js(lang)});")


def photo_picker(tr, look, count, most, got, key):
    """Camera and album buttons. Returns dict(id, list of JPEG bytes) once per pick, else None.
    got: id of the last pick the server has stored, so the page can stop resending."""
    text = dict(camera=tr("拍照", "Tomar foto"), more=tr("再拍一张", "Otra foto"), album=tr("从相册选", "Elegir de la galería"),
                working=tr("正在处理照片…", "Preparando la foto…"), sending=tr("正在上传…", "Subiendo…"),
                unreadable=tr("这张照片打不开，请换一张。", "No se pudo abrir esa foto. Probá con otra."),
                offline=tr("网络不稳，照片还没传上去。点这里再试一次。", "Conexión inestable: la foto no se subió. Tocá aquí para reintentar."))
    sent = _photos(key=key, data=dict(text=text, look=look, count=count, max=most, got=got), on_photos_change=lambda: None).photos
    if not isinstance(sent, dict) or not isinstance(sent.get("list"), list) or not isinstance(sent.get("id"), str) or sent["id"] == got:
        return None
    raw = [base64.b64decode(b) for b in sent["list"][:most] if isinstance(b, str) and len(b) <= 6_000_000]
    return dict(id=sent["id"][:40], list=raw)
