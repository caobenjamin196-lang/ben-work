"""Design system in code: tokens per theme, global CSS, line icons, bottom nav, week strip, page heads.

Icons are files under static/ui (see tools/make_ui_icons.py), drawn with CSS masks so they take any color
and work inside st.html (which strips inline SVG).
"""
import datetime as dt
from html import escape

import streamlit as st

from themes import THEMES

ICON_NAMES = ("home calendar plus trend user camera pen history chevron back info check sun bowl moon apple run target globe "
              "shield download sliders utensils child scale flame dumbbell sparkle logout droplet leaf refresh milk grain fish "
              "book clock trash").split()

NIGHT = dict(bg="#0E0D24", card="#17163A", ink="#F1F5F9", muted="#A5A9C9", line="#2A2860", field="#1C1B3D")
DAY = dict(bg="#F6F7F9", card="#FFFFFF", ink="#0F172A", muted="#64748B", line="#E2E8F0", field="#FFFFFF")
WEEKDAYS = (("一", "L"), ("二", "M"), ("三", "X"), ("四", "J"), ("五", "V"), ("六", "S"), ("日", "D"))


def icon(name, cls=""):
    return f'<span class="ic ic-{name} {cls}" aria-hidden="true"></span>'


def palette(th_key):
    T = THEMES[th_key]
    return dict(NIGHT if T.get("night") else DAY, main=T["main"], soft=T["soft"], dark=T["dark"])


def css(th_key):
    """All app CSS for one theme. Sent once per run."""
    T = THEMES[th_key]
    p = palette(th_key)
    night = bool(T.get("night"))
    big = bool(T.get("big"))
    icons = "".join(f".ic-{n}{{--m:url(app/static/ui/{n}.svg)}}" for n in ICON_NAMES)
    top = p["bg"] if night else T["soft"]
    base_size = "1.08rem" if big else "0.95rem"
    nav_icons = "".join(
        f'.st-key-bottomnav [role="radiogroup"] button:nth-of-type({i + 1})::before{{-webkit-mask-image:url(app/static/ui/{n}.svg);mask-image:url(app/static/ui/{n}.svg)}}'
        for i, n in enumerate(("home", "calendar", "plus", "trend", "user")))
    night_css = f"""
    .stApp p, .stApp li, .stApp label, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stMarkdown {{ color: {p['ink']}; }}
    details[data-testid="stExpander"], [data-testid="stForm"] {{ background: {p['card']} !important; }}
    details[data-testid="stExpander"] summary * {{ color: {p['ink']} !important; }}
    [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, [data-baseweb="textarea"],
    [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {{ background: {p['field']} !important; color: {p['ink']} !important; border-color: {p['line']} !important; }}
    .stButton > button, .stFormSubmitButton > button {{ background: {p['field']} !important; color: {p['ink']} !important; border-color: {p['line']} !important; }}
    .stButton > button p {{ color: {p['ink']} !important; }}
    [data-testid="stFileUploaderDropzone"] {{ background: {p['field']} !important; border-color: {p['line']} !important; }}
    [data-testid="stButtonGroup"] button {{ background: {p['field']} !important; color: {p['ink']} !important; border-color: {p['line']} !important; }}
    """ if night else ""
    return f"""<style>
    :root {{ --brand:{T['main']}; --brand-d:{T['dark']}; --tsoft:{T['soft']}; --ink:{p['ink']}; --muted:{p['muted']};
             --line:{p['line']}; --card:{p['card']}; --soft:{'#1C1B3D' if night else '#F1F5F9'}; }}
    html, body, .stApp, button, input, textarea, select, [class*="st-"] {{
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei",
                     "Segoe UI", Roboto, "Noto Sans SC", "Helvetica Neue", Arial, sans-serif !important;
        -webkit-font-smoothing: antialiased; }}
    .material-symbols-rounded, [data-testid="stIconMaterial"] {{ font-family: 'Material Symbols Rounded' !important; }}
    .stApp {{ background: linear-gradient(180deg, {top} 0px, {p['bg']} 260px) !important; color: var(--ink); }}
    header[data-testid="stHeader"], #MainMenu, footer {{ display: none !important; }}
    /* Keep the scrolling viewport above the fixed controls, including the Cloud badge. */
    [data-testid="stMain"]:has(.st-key-bottomnav) {{
        height: calc(100dvh - 138px - env(safe-area-inset-bottom)) !important;
        flex: 0 0 auto !important; min-height: 0 !important; scroll-padding-block: 12px;
    }}
    .block-container {{ max-width: 560px !important; padding: .75rem 1rem 1.5rem !important; }}
    @media (max-height: 480px) {{
        [data-testid="stMain"]:has(.st-key-bottomnav) {{ height: calc(100dvh - 76px - env(safe-area-inset-bottom)) !important; }}
        .st-key-bottomnav {{ bottom: calc(4px + env(safe-area-inset-bottom)) !important; right: 62px !important; }}
    }}
    .st-key-meal_actions [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 8px; }}
    .st-key-meal_actions [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    .stApp p, .stApp li, .stApp label, .stMarkdown {{ font-size: {base_size}; line-height: 1.55; font-weight: 400; }}
    h1 {{ font-size: 1.5rem !important; font-weight: 650 !important; letter-spacing: 0 !important; }}
    h2, h3 {{ font-size: 1.08rem !important; font-weight: 650 !important; letter-spacing: 0 !important; margin: .2rem 0 .4rem !important; }}
    strong {{ font-weight: 650; color: inherit; }}
    [data-testid="stCaptionContainer"], .stCaption {{ color: var(--muted) !important; font-size: .82rem !important; }}
    [data-testid="stCaptionContainer"] * {{ color: var(--muted) !important; }}

    .ic {{ display:inline-block; width:1.15em; height:1.15em; background:currentColor; vertical-align:-.2em; flex:none;
           -webkit-mask: var(--m) center / contain no-repeat; mask: var(--m) center / contain no-repeat; }}
    {icons}

    [class*="st-key-card"] {{ padding: 1rem 1rem .7rem !important; background: var(--card); border: none !important;
        border-radius: 22px !important; box-shadow: 0 6px 24px rgba(15,23,42,{'0' if night else '0.06'}); }}
    details[data-testid="stExpander"] {{ background: var(--card); border: none !important; border-radius: 18px !important;
        box-shadow: 0 2px 12px rgba(15,23,42,{'0' if night else '0.05'}); overflow: hidden; }}
    details[data-testid="stExpander"] summary {{ font-weight: 600; padding: .85rem 1rem !important; }}
    [data-testid="stForm"] {{ border: none !important; background: var(--soft); border-radius: 16px; padding: .9rem !important; }}
    [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
        background: #fff !important; border-radius: 12px !important; border-color: var(--line) !important; }}
    [data-testid="stFileUploaderDropzone"] {{ background: var(--soft) !important; border: 1.5px dashed #cbd5e1 !important; border-radius: 16px !important; }}
    .stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {{
        border-radius: 14px !important; font-weight: 600 !important; padding: .55rem 1.1rem !important;
        border: 1px solid var(--line) !important; background: #fff !important; color: var(--ink) !important; box-shadow: none !important;
        transition: transform .12s ease !important; }}
    .stButton > button:active, .stFormSubmitButton > button:active {{ transform: scale(.97); }}
    .stButton > button[data-testid="stBaseButton-primary"],
    .stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"],
    .stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"] {{
        background: {T['dark'] if not night else T['main']} !important; border-color: {T['dark'] if not night else T['main']} !important; color: #fff !important; }}
    .stButton > button[data-testid="stBaseButton-primary"] p, .stFormSubmitButton > button p {{ color: #fff !important; }}
    .stButton > button:disabled, .stFormSubmitButton > button:disabled {{ opacity: .45 !important; filter: grayscale(1) !important; }}
    [data-testid="stButtonGroup"] button {{ border-radius: 999px !important; font-weight: 600 !important; }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[aria-checked="true"] {{
        background: {T['soft']} !important; color: {T['dark']} !important; border-color: {T['main']} !important; }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"] *, [data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: {T['dark']} !important; }}

    /* bottom nav: 今日 · 计划 · ＋ · 趋势 · 我的 */
    .st-key-bottomnav {{ position: fixed !important; left: 12px; right: 12px; bottom: calc(68px + env(safe-area-inset-bottom)); z-index: 1000;
        width: auto !important; max-width: 560px; margin: 0 auto; background: {'rgba(18,17,46,.97)' if night else 'rgba(255,255,255,.97)'};
        border: 1px solid var(--line); border-radius: 24px; padding: 6px 8px !important; box-shadow: 0 10px 30px rgba(15,23,42,.16); }}
    .st-key-bottomnav [data-testid="stElementContainer"], .st-key-bottomnav [data-testid="stButtonGroup"] {{ width: 100% !important; margin: 0 auto; }}
    .st-key-bottomnav [role="radiogroup"] {{ display: flex !important; width: 100% !important; max-width: none !important; gap: 2px; flex-wrap: nowrap !important; }}
    .st-key-bottomnav [role="radiogroup"] button {{ flex: 1 1 0 !important; min-width: 0 !important; display: flex !important; flex-direction: column !important; align-items: center !important;
        gap: 2px; border: none !important; border-radius: 16px !important; padding: .35rem .1rem !important; background: transparent !important; min-height: 52px; }}
    .st-key-bottomnav [role="radiogroup"] button::before {{ content: ""; width: 22px; height: 22px; background: var(--muted);
        -webkit-mask-size: contain; mask-size: contain; -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-position: center; mask-position: center; }}
    .st-key-bottomnav [role="radiogroup"] button p {{ font-size: .72rem !important; color: var(--muted) !important; font-weight: 500 !important; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"] {{ background: transparent !important; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"]::before {{ background: {T['main'] if night else T['dark']}; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"] p {{ color: {T['main'] if night else T['dark']} !important; font-weight: 650 !important; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3) {{ flex: 0 0 62px !important; min-height: 54px; margin-top: -4px; border-radius: 999px !important;
        background: {T['main']} !important; box-shadow: 0 8px 20px {T['main']}55; justify-content: center !important; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3)::before {{ background: #fff !important; width: 26px; height: 26px; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3) p {{ display: block; color: white !important; font-size: .7rem !important; }}
    @media (max-width: 460px) {{
        .st-key-bottomnav [role="radiogroup"] button:nth-of-type(4) {{ flex-grow: 1.35 !important; }}
        .st-key-bottomnav [role="radiogroup"] button:nth-of-type(5) {{ flex-grow: .85 !important; }}
    }}
    {nav_icons}

    /* week strip */
    .st-key-weekstrip [data-testid="stElementContainer"], .st-key-weekstrip [data-testid="stButtonGroup"] {{ width: 100% !important; }}
    .st-key-weekstrip [role="radiogroup"] {{ display: grid !important; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; width: 100% !important; max-width: none !important; }}
    .st-key-weekstrip [role="radiogroup"] button {{ width: 100% !important; min-width: 0 !important; }}
    .st-key-farday {{ margin-block: -10px -8px; }}
    .st-key-farday .st-key-sync_data button {{ min-height: 38px !important; padding: 0 .25rem !important; }}
    .st-key-farday .st-key-sync_data button p {{ font-size:.82rem !important; color:var(--muted) !important; }}
    .st-key-farday [data-testid="stPopover"] button {{ height:38px; }}
    .st-key-card_quick_measure {{ padding: .4rem !important; border-radius: 18px !important; }}
    .st-key-quick_weight button, .st-key-quick_water button {{ padding: .45rem .35rem !important; min-height:44px; }}
    .st-key-quick_weight button p, .st-key-quick_water button p {{ font-size: .88rem !important; }}
    .st-key-indicators [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap:6px; }}
    .st-key-indicators [data-testid="stColumn"] {{ min-width:0 !important; flex:1 1 0 !important; }}
    .st-key-indicators .stButton button {{ width:100%; padding: .5rem .12rem !important; min-height: 90px; }}
    .st-key-indicators .stButton button p {{ font-size:.79rem !important; line-height:1.45; overflow-wrap:anywhere; }}
    .st-key-indicators .stButton button strong {{ font-size:.94rem !important; }}
    .st-key-indicators .stButton button:disabled {{ opacity:1 !important; filter:none !important; cursor:default; }}
    @media (max-width: 600px) {{
        .st-key-card_log [data-testid="stForm"] [data-testid="stHorizontalBlock"] {{ gap:8px !important; flex-wrap:wrap !important; }}
        .st-key-card_log [data-testid="stForm"] [data-testid="stColumn"] {{ min-width:0 !important; flex:1 1 46% !important; }}
    }}
    .st-key-farday [data-testid="stPopover"] button {{ border: none !important; background: transparent !important; padding: 0 .2rem !important; min-height: 0 !important; }}
    .st-key-farday [data-testid="stPopover"] button p {{ font-size: .8rem !important; color: var(--muted) !important; font-weight: 500 !important; }}
    .st-key-weekstrip [role="radiogroup"] button {{ border: none !important; border-radius: 14px !important; background: transparent !important;
        padding: .35rem 0 !important; min-height: 50px; }}
    .st-key-weekstrip [role="radiogroup"] button p {{ white-space: pre-line !important; line-height: 1.25 !important; font-size: .95rem !important;
        font-weight: 650 !important; color: var(--ink) !important; text-align: center; }}
    .st-key-weekstrip [role="radiogroup"] button[aria-checked="true"] {{ background: {p['ink']} !important; }}
    .st-key-weekstrip [role="radiogroup"] button[aria-checked="true"] p {{ color: {p['bg']} !important; }}

    /* page head and shared pieces */
    .phead {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin:.1rem 0 .5rem; }}
    .phead > div:first-child {{ min-width:0;overflow-wrap:anywhere; }}
    .phead .sub {{ font-size:.82rem; color:var(--muted); }}
    .phead .title {{ font-size:{'1.6rem' if big else '1.4rem'}; font-weight:650; color:var(--ink); line-height:1.25; }}
    .phead .avatar {{ width:54px; height:54px; flex:none; border-radius:999px; background:var(--tsoft); display:flex; align-items:center; justify-content:center; flex:none; }}
    .phead .avatar img {{ width:52px; height:52px; }}
    .hcard {{ background:var(--card); border-radius:22px; padding:16px 18px; box-shadow:0 6px 24px rgba(15,23,42,{'0' if night else '0.06'}); color:var(--ink); }}
    .hcard .ht {{ display:flex; justify-content:space-between; align-items:baseline; margin-bottom:10px; }}
    .hcard .ht b {{ font-size:{'1.15rem' if big else '1rem'}; font-weight:650; }}
    .hcard .ht span {{ font-size:.78rem; color:var(--muted); }}
    .num {{ font-variant-numeric: tabular-nums; }}
    .chip {{ display:inline-block; padding:3px 10px; border-radius:999px; background:var(--soft); color:var(--muted); font-size:.78rem; margin:2px 4px 2px 0; }}
    .chip.on {{ background:{T['soft']}; color:{T['dark'] if not night else T['main']}; font-weight:600; }}
    .muted {{ color:var(--muted); }}
    @keyframes ringin {{ from {{ opacity:.25; transform: rotate(-20deg) scale(.96); }} to {{ opacity:1; transform:none; }} }}
    @keyframes pop {{ 0% {{ transform: scale(.4); }} 60% {{ transform: scale(1.15); }} 100% {{ transform: scale(1); }} }}
    @keyframes bob {{ 0%,100% {{ transform: translateY(0) rotate(0); }} 50% {{ transform: translateY(-6px) rotate(-3deg); }} }}
    .anim-ring {{ animation: ringin .6s cubic-bezier(.2,.8,.2,1); }}
    .anim-pop {{ animation: pop .4s ease-out; }}
    .anim-bob {{ animation: bob 2.4s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{ .anim-ring, .anim-pop, .anim-bob {{ animation: none !important; }} }}
    .portrait {{ background:var(--card); border-radius:20px; padding:14px 16px; box-shadow:0 6px 24px rgba(15,23,42,{'0' if night else '.06'}); margin-bottom:.6rem; color:var(--ink); }}
    .portrait .ph {{ font-weight:650; margin-bottom:8px; }}
    .portrait .grid {{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:10px; }}
    .portrait .grid div {{ background:var(--soft); border-radius:12px; padding:8px 10px; }}
    .portrait small {{ display:block; font-size:.7rem; color:var(--muted); }}
    .portrait b {{ font-size:.95rem; color:var(--ink); }}
    .portrait .focus {{ margin-top:10px; font-size:.82rem; color:var(--muted); }}
    .portrait .focus span {{ display:inline-block; background:{T['soft']}; color:{T['dark'] if not night else T['main']}; border-radius:999px; padding:2px 10px; margin:3px 4px 0 0; font-weight:600; }}
    .dishphoto {{ width:100%; aspect-ratio:4/3; object-fit:cover; border-radius:16px; display:block; background:var(--soft); margin-bottom:10px; }}
    .kidhead {{ display:flex; align-items:center; gap:12px; background:var(--card); border-radius:22px; padding:14px 16px; box-shadow:0 6px 24px rgba(15,23,42,.06); }}
    .kidhead img {{ width:52px; height:52px; background:{T['soft']}; border-radius:16px; padding:6px; }}
    .kidhead .kn {{ font-size:1.25rem; font-weight:650; color:{T['dark']}; }}
    .kidhead .ks {{ font-size:.85rem; color:var(--muted); }}
    .kindrow {{ display:flex; align-items:center; gap:10px; margin:.2rem 0 .1rem; }}
    .kindrow img {{ width:40px; height:40px; background:{T['soft']}; border-radius:12px; padding:5px; }}
    .kindrow span {{ font-weight:600; color:{T['dark']}; }}
    .info-box {{ background:#f0f9ff; color:#0369a1; padding:14px 16px; border-radius:16px; }}
    .period-box {{ background:#fff1f2; color:#be185d; padding:14px 16px; border-radius:16px; }}
    {night_css}
    </style>"""


NAV = ("today", "plan", "rec", "trend", "me")


def nav(tr):
    labels = {"today": tr("今日", "Hoy"), "plan": tr("计划", "Plan"), "rec": tr("记录", "Registrar"),
              "trend": tr("趋势", "Tendencias"), "me": tr("我的", "Perfil")}
    if "nav_next" in st.session_state:
        st.session_state.nav = st.session_state.pop("nav_next")
    if st.session_state.get("nav") not in NAV:
        st.session_state.nav = "today"
    with st.container(key="bottomnav"):
        return st.segmented_control("nav", list(NAV), format_func=labels.get, key="nav", label_visibility="collapsed") or "today"


def go(page, **state):
    """Switch page from code (the nav widget itself cannot be set after it is drawn)."""
    st.session_state.nav_next = page
    for k, v in state.items():
        st.session_state[k] = v
    st.rerun()


def week_strip(today, tr, key):
    """Seven-day strip ending today; 'earlier' opens a date picker. Returns the chosen date."""
    days = [today - dt.timedelta(days=i) for i in range(6, -1, -1)]
    es = st.session_state.get("lang") == "es"
    opts = [d.isoformat() for d in days]
    lab = {d.isoformat(): f"{WEEKDAYS[d.weekday()][1 if es else 0]}\n{d.day}" for d in days}
    def choose_date():
        picked = st.session_state.get(key + "_far") or today
        value = picked.isoformat()
        st.session_state[key] = value if value in opts else None
        st.session_state.far_day = None if value in opts else value

    def choose_strip():
        st.session_state.far_day = None
        st.session_state[key + "_far"] = None

    with st.container(key="weekstrip"):
        val = st.segmented_control("day", opts, format_func=lab.get, default=opts[-1], key=key,
                                   on_change=choose_strip, label_visibility="collapsed")
    with st.container(key="farday", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        refresh_control(tr)
        with st.popover(tr("选其他日期", "Otra fecha"), use_container_width=False):
            st.date_input(tr("补录哪一天", "Día a completar"), value=None, max_value=today,
                          key=key + "_far", on_change=choose_date)
    far = st.session_state.get("far_day")
    return dt.date.fromisoformat(far or val or opts[-1])


def head(title, sub="", avatar=""):
    av = f'<div class="avatar">{avatar}</div>' if avatar else ""
    return f'<div class="phead"><div><div class="sub">{escape(sub)}</div><div class="title">{escape(title)}</div></div>{av}</div>'


def greeting(tr, hour):
    if hour < 11:
        return tr("早上好", "Buen día")
    if hour < 14:
        return tr("中午好", "Buenas")
    if hour < 18:
        return tr("下午好", "Buenas tardes")
    return tr("晚上好", "Buenas noches")


def refresh_control(tr):
    import streamlit as st
    if st.button(tr("↻ 刷新", "↻ Actualizar"), key="sync_data", type="tertiary",
                 help=tr("也可在页面顶部下拉刷新","También podés deslizar hacia abajo al inicio")):
        st.toast(tr("正在刷新…","Actualizando…"))
    st.html("""<style>[data-testid="stMain"]{overscroll-behavior-y:contain}</style>
    <script>
    (() => {
      if (window.nutritionPull) window.nutritionPull.abort();
      const ctrl = window.nutritionPull = new AbortController();
      const opts = {passive:true, signal:ctrl.signal};
      let start;
      const top = () => window.scrollY <= 0 &&
        (document.querySelector('[data-testid="stMain"]')?.scrollTop || 0) <= 0;
      document.addEventListener('touchstart', e => {
        start = top() && e.touches.length === 1 &&
          !e.target.closest('input,textarea,select,[role="dialog"],[role="slider"],canvas')
          ? e.touches[0] : null;
      }, opts);
      document.addEventListener('touchcancel', () => start=null, opts);
      document.addEventListener('touchend', e => {
        const from=start, to=e.changedTouches[0];
        start=null;
        if (!from || !to || !top() || to.clientY-from.clientY<85 ||
            Math.abs(to.clientX-from.clientX)>50) return;
        document.querySelector('.st-key-sync_data button:not(:disabled)')?.click();
      }, opts);
    })();
    </script>""", unsafe_allow_javascript=True)


def follow_today(state, today):
    """Follow midnight only on views that were showing today."""
    previous = state.get("_calendar_today")
    state["_calendar_today"] = today
    if previous and previous != today:
        if state.get("daysel") == previous and not state.get("far_day"):
            state["daysel"] = today
        if state.get("plan_date") == previous and not state.get("week_offset"):
            state["plan_date"] = today
            state["week_switch"] = state.get("week_switch", 0) + 1
