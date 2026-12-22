"""What people see while the app is working: the opening curtain, the soft change between pages, and the AI screen.

Python sends a page piece by piece, so without this the old page, the new page and unstyled text show up together.
A cover goes up first, the page is built behind it, and a marker at the end of the run takes the cover away.
All movement is CSS: it keeps going while Python waits, and every cover also leaves by itself (an error, a run that
stopped early, or a time limit), so it can never lock anyone out.
"""
import base64
import pathlib
import threading
import time

import streamlit as st

import companions
from themes import WORLDS

ART = pathlib.Path(__file__).parent / "static" / "art"
RUNNING = '.stApp[data-test-script-state="running"]'
STOPPED = '.stApp[data-test-script-state="notRunning"]'
_run = threading.local()
_inline = {}
# the helper blocks take no room on the page, and nothing fades to grey while a run is on its way
LAYOUT = """:is([data-testid="stLayoutWrapper"],[data-testid="stVerticalBlock"]):has(>.st-key-stage),[data-testid="stLayoutWrapper"]:has(>.st-key-stage_end){position:static}
[data-testid="stLayoutWrapper"]:is(:has(>.st-key-stage),:has(>.st-key-stage_end)){position:absolute!important;height:0!important}
[data-stale="true"]{opacity:1!important;transition:none!important}"""


def inline(name):
    """A picture inside the page itself, so it is there from the first frame instead of popping in."""
    if name not in _inline:
        _inline[name] = "data:image/svg+xml;base64," + base64.b64encode((ART / f"{name}.svg").read_bytes()).decode()
    return _inline[name]


def leave(cover, token, away):
    """Rules that take a cover away. Three names for one movement: changing the delay of a running animation would make it jump.
    Only one rule may match at a time, or the cover would play again on the next tap."""
    return f"""@keyframes {away}-a{{to{{VAR}}}}@keyframes {away}-b{{to{{VAR}}}}@keyframes {away}-c{{to{{VAR}}}}
    {STOPPED}:not(:has(.hold-{token},.done-{token})) {cover}{{animation:{away}-b .5s .5s cubic-bezier(.65,0,.35,1) forwards}}
    .stApp:has(.done-{token}) {cover},.stApp:has([data-testid="stException"]) {cover}{{animation:{away}-c .5s cubic-bezier(.65,0,.35,1) forwards}}"""


def curtain(token):
    """Opening the app: the five companions hop on the hills, then the curtain lifts."""
    cast = "".join(f'<img src="{inline(k + "_wave")}" style="animation-delay:{i * .13:.2f}s" alt="">'
                   for i, k in enumerate(("power", "balance", "light", "nourish", "kids")))
    away = leave(".curtain", token, "lift").replace("VAR", "transform:translateY(-104%);visibility:hidden")
    return f"""<style>
    .curtain{{position:fixed;inset:0;z-index:1000000;pointer-events:none;overflow:hidden;border-radius:0 0 40px 40px;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;
      background:#C9F0E6 url("{inline('scene_light')}") center bottom/auto max(380px,46vh) repeat-x;animation:lift-a .5s 15s forwards}}
    .curtain .name{{position:absolute;top:21vh;left:0;right:0;text-align:center;color:#0B5C41}}
    .curtain .name b{{display:block;font-size:2.3rem;font-weight:900;letter-spacing:.06em;line-height:1.2}}.curtain .name :is(b,span){{color:#0B5C41!important}}.curtain .name span{{font-size:1rem;font-weight:700;opacity:.75}}
    .curtain .dots{{display:flex;gap:9px;justify-content:center;margin-top:20px}}.curtain .dots i{{width:11px;height:11px;border-radius:50%;background:#0B7A55;animation:dot 1.1s ease-in-out infinite}}
    .curtain .dots i:nth-child(2){{animation-delay:.16s}}.curtain .dots i:nth-child(3){{animation-delay:.32s}}
    .curtain .cast{{display:flex;align-items:flex-end;justify-content:center;width:min(100%,520px);margin-bottom:8.5vh}}
    .curtain .cast img{{width:21%;margin:0 -.8%;transform-origin:50% 100%;animation:hop 1.5s cubic-bezier(.35,0,.35,1) infinite}}.curtain .cast img:nth-child(3){{width:31%;z-index:1}}
    @keyframes dot{{0%,60%,100%{{transform:none;opacity:.35}}30%{{transform:translateY(-8px);opacity:1}}}}
    @keyframes hop{{0%,55%,100%{{transform:none}}8%{{transform:scale(1.06,.92)}}26%{{transform:translateY(-24px) scale(.97,1.05)}}44%{{transform:scale(1.07,.92)}}}}
    .st-key-skip_opening{{position:fixed!important;left:0;right:0;bottom:5vh;z-index:1000001;opacity:0;animation:late .4s 6s forwards;align-items:center}}@keyframes late{{to{{opacity:1}}}}
    .stApp:not(:has(.hold-{token})) .st-key-skip_opening{{display:none}}
    {away}
    @media (prefers-reduced-motion:reduce){{.curtain .cast img,.curtain .dots i{{animation:none}}}}
    </style><div class="curtain" role="status" aria-label="饮食日记 · Diario de comidas"><div class="name"><b>饮食日记</b><span>Diario de comidas</span><div class="dots"><i></i><i></i><i></i></div></div><div class="cast">{cast}</div></div>"""


def veil(token, theme, avatar):
    """Between pages: the page color comes up softly; the companion only appears if it takes longer than a moment."""
    w = WORLDS[theme]
    away = leave(".veil", token, "fade").replace("VAR", "opacity:0;visibility:hidden").replace(".5s cubic", ".28s cubic")
    return f"""<style>
    .veil{{position:fixed;inset:0;z-index:900;pointer-events:none;display:flex;flex-direction:column;align-items:center;justify-content:center;padding-bottom:120px;box-sizing:border-box;
      background:linear-gradient(180deg,{w['sky']} 0,{w['page']} 230px);animation:veil-in .16s ease-out both,fade-a .3s 12s forwards}}
    .veil img{{width:132px;height:132px;opacity:0;transform-origin:50% 100%;animation:show .25s .35s forwards,hop 1.1s .35s cubic-bezier(.35,0,.35,1) infinite}}
    .veil i{{width:72px;height:11px;border-radius:50%;background:{'rgba(0,0,0,.45)' if theme == 'power' else 'rgba(15,40,40,.13)'};opacity:0;animation:show .25s .35s forwards,shade 1.1s .35s infinite}}
    @keyframes veil-in{{from{{opacity:0}}}}@keyframes show{{to{{opacity:1}}}}
    @keyframes hop{{0%,55%,100%{{transform:none}}8%{{transform:scale(1.06,.92)}}26%{{transform:translateY(-24px) scale(.97,1.05)}}44%{{transform:scale(1.07,.92)}}}}
    @keyframes shade{{0%,55%,100%{{transform:none}}26%{{transform:scaleX(.62)}}}}
    {away}
    .stApp:has(.done-{token}) .veil :is(img,i){{animation:none}}
    @media (prefers-reduced-motion:reduce){{.stApp:not(:has(.done-{token})) .veil img,.stApp:not(:has(.done-{token})) .veil i{{animation:show .25s .35s forwards}}}}
    </style><div class="veil" aria-hidden="true"><img src="app/static/{avatar}" alt=""><i></i></div>"""


def scene():
    """Which page the next run will show. A change here is what brings up a cover."""
    ss = st.session_state
    if "account" not in ss:
        return ("open",)
    page = ss.get("nav_next") or ss.get("nav") or "today"
    if page == "me":
        sub = ss.get("me_sub")
        return page, sub, (ss.get("view_next") or ss.get("kid_sel")) if sub == "kids" else None
    return page, ss.get("plan_dish") if page == "plan" else None


def begin():
    """First thing in every run."""
    ss, now = st.session_state, scene()
    if now not in (ss.get("_going"), ss.get("_shown")) or "_stage" not in ss:
        token = format(time.time_ns(), "x")[-9:]
        shown = ss.get("_shown")
        if shown is None or shown == ("open",) or now == ("open",):
            html = curtain(token)
        else:
            theme = "kids" if now[0] == "me" and now[2] else (ss.get("_seen") or (None, "light"))[1]
            html = veil(token, theme, "art/kids_train.svg" if theme == "kids" else ss.get("_avatar", "art/light_train.svg"))
        ss["_stage"] = (token, html)
        ss["_going"] = now
    with st.container(key="stage"):
        st.html("<style>" + LAYOUT + "</style>" + ss["_stage"][1])
        _run.slot = st.empty()


def hold():
    """The run ends here but the page is not ready: keep the curtain."""
    if "_stage" not in st.session_state:
        return
    with st.container(key="stage_end"):
        st.html(f'<i class="hold-{st.session_state["_stage"][0]}"></i>')


def done():
    """The page is complete: take the cover away."""
    ss = st.session_state
    if "_stage" not in ss:
        return
    ss["_shown"] = ss["_going"] = scene()
    with st.container(key="stage_end"):
        st.html(f'<i class="done-{ss["_stage"][0]}"></i>')


def busy(html):
    """Cover the screen with the AI animation (loader.html)."""
    slot = getattr(_run, "slot", None) or st.empty()
    with slot:
        st.html(html)


def idle():
    slot = getattr(_run, "slot", None)
    if slot is not None:
        slot.empty()
