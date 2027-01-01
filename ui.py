"""Design system in code: tokens per theme, global CSS, line icons, bottom nav, week strip, page heads.

Icons are files under static/ui (see tools/make_ui_icons.py), drawn with CSS masks so they take any color
and work inside st.html (which strips inline SVG).
"""
import datetime as dt
from html import escape

import streamlit as st

from themes import THEMES, WORLDS

ICON_NAMES = ("home calendar plus trend user camera pen history chevron back info check sun bowl moon apple run target globe "
              "shield download sliders utensils child scale flame dumbbell sparkle logout droplet leaf refresh milk grain fish "
              "book clock trash cup walk bike heart heart_fill lock undo swap repeat text mail ruler alert").split()

# line icons in front of button labels: Streamlit key prefix -> icon
BUTTON_ICONS = dict(sync_data="refresh", back_today="undo", quick_weight="scale", quick_water="droplet", quick_editwater="pen",
                    log_="check", unlog_="undo", planundo="undo", undo="undo", open_="book", swap_="swap", next_swap="swap", log_idea_="plus", idea_back="back", idea_row="bulb", idea_week="calendar", plan_back="back",
                    way_photo="camera", way_text="text", way_manual="pen", undo_quick="undo", dy_edit_="pen", dy_unskip_="undo", diary_prev="back", to_diary="back",
                    lock_="lock", fav_="heart", unfav_="heart_fill", edit_="pen", child_open_="ruler",
                    me_back="back", kid_back="back", kid_add="plus", dish_back="back", me_profile="target", me_prefs="utensils", me_kids="child",
                    me_backup="shield", me_agent="pen", me_leave="trash", me_lang="globe", me_about="info", me_admin="sliders", me_logout="logout")
POPOVER_ICONS = dict(daypop="calendar", me_edit="pen")
REC_MODES = dict(photo="camera", text="text", again="repeat", label="book", home_dish="bowl", manual="pen")

NIGHT = dict(bg="#0E0D24", card="#17163A", ink="#F1F5F9", muted="#A5A9C9", line="#2A2860", field="#1C1B3D")
DAY = dict(bg="#F6F7F9", card="#FFFFFF", ink="#0F172A", muted="#64748B", line="#E2E8F0", field="#FFFFFF")
WEEKDAYS = (("一", "L"), ("二", "M"), ("三", "X"), ("四", "J"), ("五", "V"), ("六", "S"), ("日", "D"))


def mix(color, base, share):
    """Solid tint: `share` of color over base (both #RRGGBB)."""
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (color, base))
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02X}" for x, y in zip(a, b))


def photo_look(th_key):
    """Colors for the photo buttons, which live outside the page's own styles."""
    T, p, night = THEMES[th_key], palette(th_key), bool(THEMES[th_key].get("night"))
    solid = T["main"] if night else T["dark"]
    return {"--solid": solid, "--edge": mix("#000000", solid, .28), "--card": p["card"], "--ink": p["ink"], "--line": p["line"], "--r": WORLDS[th_key]["btn"],
            "--bad": "#FFB4B4" if night else "#B42318"}


def take_saved(day):
    """The entry saved in the previous run, once. None when there is nothing to celebrate."""
    item = st.session_state.pop("just_saved", None)
    return item if item and item.get("date") == day else None


def show_top():
    """Bring the feedback into view: the save button is often far down the page."""
    st.html("""<script>(() => { const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
      document.querySelector('[data-testid="stMain"]')?.scrollTo({top: 0, behavior: calm ? 'auto' : 'smooth'}); })();</script>""",
            unsafe_allow_javascript=True)


def saved_text(item, tr):
    """'已记入早餐 · +393 kcal' for a food entry, '已记下运动 · 260 kcal' for exercise."""
    names = {"breakfast": ("早餐", "desayuno"), "lunch": ("午餐", "almuerzo"), "dinner": ("晚餐", "cena"), "snacks": ("加餐", "colación")}
    if item["kind"] == "water":
        return tr("加了一杯水 · +", "Un vaso más · +") + f'{item.get("ml", 250)} mL'
    if item["kind"] == "exercise":
        return tr("已记下运动 · ", "Ejercicio registrado · ") + f'{item.get("burned", 0):.0f} kcal'
    zh, es = names[item["kind"]]
    return tr("已记入" + zh, "Registrado en " + es) + f' · +{item.get("calories", 0):.0f} kcal'


def saved_card(item, src, tr, extra=""):
    show_top()
    st.session_state["play"] = st.session_state.get("play", 0) + 1
    st.html(f'''<div class="savedcard" role="status"><img src="app/static/{src}?t={st.session_state.setdefault("play", 0)}" alt="">
      <div><b>{escape(saved_text(item, tr))}</b><div>{escape(plain(item.get("food", ""))[:40])}</div>{f"<div>{escape(extra)}</div>" if extra else ""}</div></div>''')


def plain(text):
    """Older exercise records start with an emoji. Show the words only."""
    return text.lstrip("🚶🏃🚲🏋️\ufe0f ") or text


def _hue(color):
    """Turn that brings Streamlit's green accent (sliders, toggles, checkboxes) to the theme color."""
    import colorsys
    deg = [colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360 for c in ("#10B981", color)]
    return round(deg[1] - deg[0])


def _mask(name):
    return f"-webkit-mask:url(app/static/ui/{name}.svg) center/contain no-repeat;mask:url(app/static/ui/{name}.svg) center/contain no-repeat"


FIELDS = """:is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] button, [data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] [role="group"]) { background-color: var(--soft) !important; }
[data-testid="stForm"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] button, [data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] [role="group"]) { background-color: var(--card) !important; }"""


def worlds_page(th_key):
    """Page background below the scene."""
    page = WORLDS[th_key]["page"]
    if th_key == "balance":
        return ("linear-gradient(90deg, rgba(191,224,251,.5) 50%, transparent 50%) 0 0/40px 40px, "
                f"linear-gradient(rgba(191,224,251,.5) 50%, transparent 50%) 0 0/40px 40px, #F3FAFF")
    if th_key == "kids":
        return "radial-gradient(#FFD3DA 4.5px, transparent 5px) 0 0/40px 40px, #FFE9EC"
    return page


STICKERS = dict(vitd="sun", iron="chicken", vegfruit="carrot", milk_ok="milk", no_salt="star", grain="rice", veg="broccoli", fruit="apple",
                protein="egg", dairy="milk", water="water", no_sugar="star", breakfast="bread", outdoor="ball")


def sticker_css():
    return "".join(f'[class*="st-key-stkon_{k}_"] button::before{{background-image:url(app/static/art/sticker_{a}.svg)!important}}'
                   f'[class*="st-key-stkoff_{k}_"] button::before{{background:url(app/static/art/ghost_{a}.svg) center/52% no-repeat!important;border:3px dashed #C98A97;border-radius:26px;opacity:.55}}'
                   for k, a in STICKERS.items())


def button_icons():
    base = 'content:"";display:inline-block;flex:none;width:1.15em;height:1.15em;margin-right:.4em;vertical-align:-.2em;background:currentColor;'
    rules = [f'.stElementContainer[class*=" st-key-{k}"] .stButton button p::before{{{base}{_mask(n)}}}' for k, n in BUTTON_ICONS.items()]
    rules += [f'[class*="st-key-{k}"] [data-testid="stPopover"] button p::before{{{base}{_mask(n)}}}' for k, n in POPOVER_ICONS.items()]
    rules += [f'[class*="st-key-activity_"] button:nth-of-type({i}) p::before{{{base}{_mask(n)}}}'
              for i, n in enumerate(("walk", "run", "bike", "dumbbell", "sparkle"), 1)]
    for optional in (("photo", "text"), ("text",), ("photo",), ()):
        combo = (*optional, "again", "label", "home_dish", "manual")
        rules += [f'.st-key-rm_{"_".join(combo)} [role="radiogroup"] button:nth-of-type({i})::before{{background-color:currentColor;{_mask(REC_MODES[m])}}}' for i, m in enumerate(combo, 1)]
    return "".join(rules)


def icon(name, cls=""):
    return f'<span class="ic ic-{name} {cls}" aria-hidden="true"></span>'


def palette(th_key):
    T = THEMES[th_key]
    return dict(NIGHT if T.get("night") else DAY, main=T["main"], soft=T["soft"], dark=T["dark"])


def css(th_key):
    """All app CSS for one theme. Sent once per run."""
    T = THEMES[th_key]
    p, w = palette(th_key), WORLDS[th_key]
    p["bg"] = w["page"]
    night = bool(T.get("night"))
    big = bool(T.get("big"))
    icons = "".join(f".ic-{n}{{--m:url(app/static/ui/{n}.svg)}}" for n in ICON_NAMES)
    top = p["bg"] if night else T["soft"]
    base_size = "1.08rem" if big else "0.95rem"
    nav_icons = "".join(
        f'.st-key-bottomnav [role="radiogroup"] button:nth-of-type({i + 1})::before{{-webkit-mask-image:url(app/static/ui/{n}.svg);mask-image:url(app/static/ui/{n}.svg)}}'
        for i, n in enumerate(("home", "calendar", "plus", "trend", "user")))
    es = st.session_state.get("lang") == "es"
    pick_txt = "Elegir archivo" if es else "选择文件"
    limit_txt = "Archivo .json" if es else "之前下载的 .json 文件"
    backup_pick = "Elegir copia" if es else "选择备份文件"
    solid = T['main'] if night else T['dark']
    nav_icons += "".join(
        f'.st-key-bottomnav [role="radiogroup"] button[aria-checked="true"]:nth-of-type({i})::before{{-webkit-mask-image:url(app/static/ui/{n}_fill.svg)!important;mask-image:url(app/static/ui/{n}_fill.svg)!important}}'
        for i, n in ((1, "home"), (2, "calendar"), (4, "trend"), (5, "user")))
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
    [data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] button,
    [data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stDateInput"] [role="group"] {{ background: {p['field']} !important; border-color: #3B3870 !important; color: {p['ink']} !important; }}
    [data-testid="stTextInputRootElement"] input, [data-testid="stNumberInputContainer"] input, [data-testid="stNumberInputContainer"] button {{ background: transparent !important; color: {p['ink']} !important; }}
    input::placeholder, textarea::placeholder {{ color: {p['muted']} !important; opacity: 1; }}
    [data-testid="stPopover"] button {{ background: {p['field']} !important; border-color: #3B3870 !important; }}
    .st-key-farday [data-testid="stPopover"] button {{ background: transparent !important; }}
    [data-testid="stAlertContainer"], [data-testid="stAlert"] > div {{ background: #26245A !important; color: {p['ink']} !important; }}
    [data-testid="stPopoverBody"] {{ background: {p['card']} !important; border: 1px solid #3B3870 !important; }}
    details[data-testid="stExpander"] summary:hover, [data-testid="stExpander"] summary:hover {{ background: transparent !important; }}
    [data-testid="stDateInputCalendar"] * {{ color: {p['ink']} !important; }} [data-testid="stDateInputCalendar"] [aria-disabled="true"] {{ opacity: .38; }}
    [data-testid="stMultiSelect"] button svg, [data-testid="stMultiSelect"] button {{ color: {p['ink']} !important; }}
    [data-testid="stPopoverBody"] :is(label, label p, p) {{ color: {p['ink']}; }}
    [data-testid="stDateInputField"], [data-testid="stMultiSelect"] [role="group"]:has(> [data-testid="stMultiSelectTagsContainer"]) {{ background: {p['field']} !important; border-color: #3B3870 !important; }}
    [data-testid="stDateInputField"] :is([role="spinbutton"], span, button) {{ color: {p['ink']} !important; }} [data-testid="stMultiSelect"] input {{ color: {p['ink']} !important; }}
    [data-testid="stCheckbox"] label > div:nth-of-type(1) {{ outline: 1px solid #85858F; }}
    """ if night else ""
    return f"""<style>
    :root {{ --brand:{T['main']}; --brand-d:{T['dark']}; --tsoft:{T['soft']}; --ink:{p['ink']}; --muted:{p['muted']};
             --line:{p['line']}; --card:{p['card']}; --soft:{'#1C1B3D' if night else w['page']}; }}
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
    .st-key-bottomnav [role="radiogroup"] button p {{ font-size: .76rem !important; color: var(--muted) !important; font-weight: 500 !important; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"] {{ background: transparent !important; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"]::before {{ background: {T['main'] if night else T['dark']}; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"] p {{ color: {T['main'] if night else T['dark']} !important; font-weight: 650 !important; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3) {{ flex: 0 0 62px !important; min-height: 54px; margin-top: -4px; border-radius: 999px !important;
        background: {T['main']} !important; box-shadow: 0 8px 20px {T['main']}55; justify-content: center !important; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3)::before {{ background: #fff !important; width: 26px; height: 26px; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3) p {{ display: block; color: white !important; font-size: .75rem !important; }}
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
    .anim-bob {{ animation: bob 2.4s ease-in-out 4; }}
    @media (prefers-reduced-motion: reduce) {{ .anim-ring, .anim-pop, .anim-bob {{ animation: none !important; }} }}
    .portrait {{ background:var(--card); border-radius:20px; padding:14px 16px; box-shadow:0 6px 24px rgba(15,23,42,{'0' if night else '.06'}); margin-bottom:.6rem; color:var(--ink); }}
    .portrait .ph {{ font-weight:650; margin-bottom:8px; }}
    .portrait .grid {{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:10px; }}
    .portrait .grid div {{ background:var(--soft); border-radius:12px; padding:8px 10px; }}
    .portrait small {{ display:block; font-size:.7rem; color:var(--muted); }}
    .portrait b {{ font-size:.95rem; color:var(--ink); }}
    .portrait .focus {{ margin-top:10px; font-size:.82rem; color:var(--muted); }}
    .portrait .focus span {{ display:inline-block; background:{T['soft']}; color:{T['dark'] if not night else T['main']}; border-radius:999px; padding:2px 10px; margin:3px 4px 0 0; font-weight:600; }}
    .dishphoto {{ width:100%; aspect-ratio:2.1; object-fit:cover; border-radius:16px; display:block; background:var(--soft); margin-bottom:10px; }}
    .kidhead {{ display:flex; align-items:center; gap:12px; background:var(--card); border-radius:22px; padding:14px 16px; box-shadow:0 6px 24px rgba(15,23,42,.06); }}
    .kidhead img {{ width:52px; height:52px; background:{T['soft']}; border-radius:16px; padding:6px; }}
    .kidhead .kn {{ font-size:1.25rem; font-weight:650; color:{T['dark']}; }}
    .kidhead .ks {{ font-size:.85rem; color:var(--muted); }}
    .kindrow {{ display:flex; align-items:center; gap:10px; margin:.2rem 0 .1rem; }}
    .kindrow img {{ width:40px; height:40px; background:{T['soft']}; border-radius:12px; padding:5px; }}
    .kindrow span {{ font-weight:600; color:{T['dark']}; }}
    .info-box {{ background:#f0f9ff; color:#0369a1; padding:14px 16px; border-radius:16px; }}
    .period-box {{ background:#fff1f2; color:#be185d; padding:14px 16px; border-radius:16px; }}
    /* v3: readable captions, clear selected state, companion ring, compact lists */
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ opacity: 1 !important; }}
    [data-testid="stCaptionContainer"] p {{ font-size: {'.95rem' if big else '.82rem'} !important; }}
    [class*="st-key-week-"] button:disabled, [class*="st-key-week0"] button:disabled, [class*="st-key-week1"] button:disabled,
    .st-key-indicators .stButton button:disabled {{ opacity: 1 !important; filter: none !important; }}
    .stButton > button[data-testid="stBaseButton-primary"]:disabled {{ filter: none !important; }}
    .stButton > button[data-testid="stBaseButton-tertiary"] {{ border: none !important; background: transparent !important; padding: .2rem .3rem !important; min-height: 40px; }}
    .stButton > button[data-testid="stBaseButton-tertiary"] p {{ font-size: .85rem !important; color: {T['dark']} !important; }}
    [data-testid="stExpander"], [data-testid="stExpander"] > details {{ border: none !important; }}
    [data-testid="stExpander"] > details {{ background: var(--card) !important; border-radius: 16px !important; }}
    [class*="st-key-card"] [data-testid="stExpander"] > details {{ background: var(--soft) !important; box-shadow: none; }}
    [data-testid="stElementToolbar"] {{ display: none !important; }}
    [data-testid="stFileUploaderDropzone"] {{ justify-content: center; flex-direction: column; align-items: center; gap: 8px; padding: 18px !important; }}
    [data-testid="stFileUploaderDropzone"] small, [data-testid="stFileUploaderDropzoneInstructions"] {{ display: none !important; }}
    .st-key-backup_up [data-testid="stFileUploaderDropzone"] button::after {{ content: "{backup_pick}"; }}
    .st-key-backup_up [data-testid="stFileUploaderDropzone"]::after {{ content: "{limit_txt}"; font-size: .8rem; color: var(--muted); }}
    [data-testid="stFileUploaderDropzone"] button {{ background: {solid} !important; border: none !important; border-radius: 14px !important; min-height: 48px; padding: 0 22px !important;
        font-size: 0 !important; display: inline-flex; align-items: center; gap: 8px; }}
    [data-testid="stFileUploaderDropzone"] button * {{ display: none !important; }}
    [data-testid="stFileUploaderDropzone"] button::before {{ content: ""; width: 20px; height: 20px; background: #fff;
        -webkit-mask: url(app/static/ui/history.svg) center / contain no-repeat; mask: url(app/static/ui/history.svg) center / contain no-repeat; }}
    [data-testid="stFileUploaderDropzone"] button::after {{ content: "{pick_txt}"; font-size: .95rem; font-weight: 600; color: #fff; }}
    /* refresh: pull down on phones; on a computer the button sits at the end of the page */
    :is(.st-key-topsync, .st-key-mesync), [data-testid="stLayoutWrapper"]:has(> :is(.st-key-topsync, .st-key-mesync)) {{ order: 99; align-items: center; }}
    @media (pointer: coarse) {{ :is(.st-key-topsync, .st-key-mesync), [data-testid="stLayoutWrapper"]:has(> :is(.st-key-topsync, .st-key-mesync)) {{ display: none !important; }} }}
    [class*="st-key-globalcss"], [data-testid="stLayoutWrapper"]:has(> [class*="st-key-globalcss"]) {{ display: none !important; }}

    [data-testid="stMain"] {{ overscroll-behavior-y: contain; }}
    /* option groups: whole borders, small gaps */
    [data-testid="stButtonGroup"] [role="radiogroup"], [data-testid="stButtonGroup"] [role="group"] {{ gap: 6px; }}
    [data-testid="stButtonGroup"] button {{ margin: 0 !important; border: 1px solid var(--line); }}
    [data-testid="stButtonGroup"] button[aria-checked="false"], [data-testid="stButtonGroup"] button[aria-pressed="false"] {{ border-color: {'#3B3870' if night else '#D5DDE6'} !important; }}
    /* Streamlit's own accent follows the theme */
    [data-testid="stSlider"] [role="group"], [data-testid="stCheckbox"] label > div:nth-of-type(1), [data-testid="stRadio"] label > div:nth-of-type(1),
    [data-testid="stProgress"] > div > div {{ filter: hue-rotate({_hue(T['main'])}deg); }}

    /* page head with the day button */
    .st-key-dayhead {{ flex-wrap: nowrap !important; align-items: center; }}
    .st-key-dayhead > .stElementContainer:first-child, .st-key-dayhead > [data-testid="stElementContainer"]:first-child {{ flex: 1 1 auto !important; min-width: 0; }}
    .st-key-dayhead .phead {{ margin: 0; }}
    [class*="st-key-daypop"], [data-testid="stLayoutWrapper"]:has(> [class*="st-key-daypop"]), [class*="st-key-daypop"] :is([data-testid="stLayoutWrapper"], [data-testid="stPopover"], [data-testid="stPopover"] > div, [data-testid="stPopover"] button) {{ flex: none !important; width: max-content !important; max-width: none !important; }}
    [class*="st-key-daypop"] [data-testid="stPopover"] button {{ border-radius: 999px !important; padding: .35rem .85rem !important; min-height: 42px; }}
    [class*="st-key-daypop"] button p {{ font-size: .88rem !important; white-space: nowrap; }}
    .st-key-weekstrip {{ min-width: min(330px, 78vw); }}
    /* meal: plain tabs; way of recording: icon tiles */
    .st-key-kind [role="radiogroup"] {{ display: flex !important; flex-wrap: nowrap !important; width: 100% !important; max-width: none !important; gap: 0 !important; border-bottom: 1px solid var(--line); }}
    .st-key-kind, .st-key-kind [data-testid="stButtonGroup"] {{ width: 100% !important; }}
    .st-key-kind [role="radiogroup"] button {{ flex: 1 1 auto !important; border: none !important; border-radius: 0 !important; background: transparent !important; min-height: 44px; min-width: 0 !important; padding: .3rem .1rem !important; border-bottom: 3px solid transparent !important; }}
    .st-key-kind [role="radiogroup"] button p {{ font-size: {'1.05rem' if big else '.95rem'} !important; color: var(--muted) !important; font-weight: 500 !important; white-space: nowrap; }}
    .st-key-kind [role="radiogroup"] button[aria-checked="true"] {{ border-bottom-color: {T['main']} !important; }}
    .st-key-kind [role="radiogroup"] button[aria-checked="true"] p {{ color: {T['dark']} !important; font-weight: 650 !important; }}
    @media (max-width: 380px) {{ .st-key-kind [role="radiogroup"] button p {{ font-size: .84rem !important; }} }}
    .st-key-recmode [role="radiogroup"] button {{ flex-direction: column !important; gap: 5px; min-height: 74px !important; border-radius: 18px !important; background: var(--card) !important; }}
    .st-key-recmode [role="radiogroup"] button::before {{ content: ""; width: 24px; height: 24px; }}
    .st-key-recmode [role="radiogroup"] button[aria-checked="true"] {{ background: {T['soft']} !important; }}
    /* plan */
    .st-key-weekjump {{ gap: 4px !important; margin: -6px 0 -4px; }}
    .st-key-weekjump button {{ padding: .2rem .8rem !important; min-height: 44px; border-radius: 999px !important; border: none !important; background: transparent !important; }}
    .st-key-weekjump button p {{ font-size: .88rem !important; color: var(--muted) !important; }}
    .st-key-weekjump button[data-testid="stBaseButton-primary"] {{ background: {T['soft']} !important; }}
    .st-key-weekjump button[data-testid="stBaseButton-primary"] p {{ color: {T['dark']} !important; }}
    .daysum {{ color: var(--ink); font-size: .86rem; }} .daysum .r {{ display: flex; justify-content: space-between; gap: 10px; }}
    .daysum .p {{ margin-top: 7px; font-size: .78rem; color: var(--muted); }} .daysum .m {{ height: 7px; border-radius: 9px; background: {mix(T['main'], p['card'], .16)}; margin-top: 6px; overflow: hidden; }} .daysum .m i {{ display: block; height: 100%; border-radius: 9px; background: {T['main']}; }}
    .nexttag {{ display: inline-block; background: {T['main']}; color: #fff; border-radius: 999px; padding: 1px 9px; font-size: .72rem; font-weight: 650; margin-right: 6px; }}
    [class*="st-key-donerow_"] {{ flex-wrap: nowrap !important; align-items: center; gap: 6px !important; }}
    [class*="st-key-donerow_"] > .stElementContainer:first-child, [class*="st-key-donerow_"] > [data-testid="stElementContainer"]:first-child {{ flex: 1 1 auto !important; min-width: 0; }}
    /* water tile */
    .st-key-checkrow [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 12px; align-items: stretch; }}
    .st-key-checkrow [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    .st-key-checkrow [data-testid="stColumn"]:first-child :is(.stVerticalBlock, [data-testid="stVerticalBlock"], .stElementContainer, .stHtml) {{ height: 100%; }}
    .st-key-watertile {{ background: var(--card); border-radius: 22px; padding: 14px 16px !important; gap: 8px !important; border: 2px solid #E7E5E4; height: 100%; }}
    .st-key-quick_add_water_tile button {{ background: {T['dark']} !important; border: none !important; min-height: 48px; }}
    .st-key-quick_add_water_tile button p {{ color: #fff !important; font-size: 1.02rem !important; }}
    .thumb {{ width: 44px; height: 44px; border-radius: 13px; object-fit: cover; flex: none; }}

    @property --p {{ syntax: "<angle>"; inherits: true; initial-value: 0deg; }}
    @keyframes ringfill {{ from {{ --p: var(--from); }} }}
    @keyframes jump {{ 0%,100% {{ transform: none; }} 30% {{ transform: translateY(-12px) scale(1.06); }} 55% {{ transform: translateY(0) scale(1.04,.94); }} 75% {{ transform: translateY(-5px); }} }}
    .bring {{ border-radius: 50%; display: flex; align-items: center; justify-content: center; flex: none; animation: ringfill .7s cubic-bezier(.2,.8,.2,1); }}
    .bring > div {{ border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .anim-jump {{ animation: jump .6s ease-out 2; }}
    @media (prefers-reduced-motion: reduce) {{ .bring, .anim-jump {{ animation: none !important; }} }}
    .hero {{ background: {mix(T['main'], p['card'], .22 if night else .15)}; border-radius: 26px; padding: 16px; color: var(--ink); }}
    .hero .top {{ display: flex; gap: 16px; align-items: center; }}
    .hero .lab {{ font-size: .82rem; color: {p['ink'] if night else T['dark']}; font-weight: 600; }}
    .hero .big {{ font-size: 2.6rem; font-weight: 700; line-height: 1.08; letter-spacing: -.02em; }}
    .hero .big small {{ font-size: 1rem; font-weight: 600; letter-spacing: 0; }}
    .hero .sub {{ font-size: .82rem; opacity: .82; }}
    .hero .say {{ margin-top: 8px; font-size: .86rem; line-height: 1.4; font-weight: 600; }}
    .hero .macs {{ display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 12px; margin-top: 14px; font-size: .76rem; }}
    .hero .macs b {{ display: block; font-size: .82rem; font-weight: 650; }}
    .hero .macs .mb {{ height: 7px; border-radius: 9px; background: {mix('#FFFFFF', p['card'], .14) if night else '#FFFFFF'}; margin-top: 5px; overflow: hidden; }}
    .hero .macs .mb i {{ display: block; height: 100%; border-radius: 9px; }}
    .hero .exn {{ margin-top: 12px; font-size: .78rem; opacity: .85; }}
    .savedcard {{ display: flex; align-items: center; gap: 12px; background: {mix(T['main'], p['card'], .22 if night else .15)}; border-radius: 20px; padding: 10px 14px; color: var(--ink); font-size: .85rem; line-height: 1.45; }}
    .savedcard img {{ width: 62px; height: 62px; flex: none; }} .savedcard b {{ font-size: 1rem; font-weight: 650; }}
    .dishcard {{ background: var(--card); border-radius: 22px; overflow: hidden; color: var(--ink); box-shadow: 0 6px 24px rgba(15,23,42,{'0' if night else '.06'}); }}
    .dishcard img {{ width: 100%; aspect-ratio: 2.1; object-fit: cover; display: block; }}
    .dishcard > div {{ padding: 12px 16px 14px; }}
    .dishcard .k {{ font-size: .8rem; font-weight: 600; color: {solid if not night else T['dark']}; }}
    .dishcard .n {{ font-size: {'1.25rem' if big else '1.12rem'}; font-weight: 650; line-height: 1.35; }}
    .dishcard .d {{ font-size: .82rem; color: var(--muted); }}
    .donerow {{ display: flex; align-items: center; gap: 12px; color: var(--ink); }}
    .donerow .t {{ width: 30px; height: 30px; border-radius: 50%; background: {T['main']}; color: #fff; display: flex; align-items: center; justify-content: center; flex: none; }}
    .donerow .f {{ flex: 1; min-width: 0; font-size: .82rem; color: var(--muted); }} .donerow .f b {{ display: block; font-size: .98rem; color: var(--ink); font-weight: 600; }}
    [data-testid="stFileUploaderDropzone"] button {{ width: 100% !important; justify-content: center; }}
    [data-testid="stFileUploaderDropzone"] > span {{ width: 100%; }}
    .st-key-quick_add_water {{ min-width: 0; flex: 0 0 54px !important; }}
    .st-key-card_quick_measure [data-testid="stHorizontalBlock"], .st-key-card_quick_measure .stHorizontalBlock {{ flex-wrap: nowrap !important; gap: 6px !important; }}
    .st-key-quick_weight, .st-key-quick_water {{ min-width: 0 !important; flex: 1 1 auto !important; }}
    .st-key-quick_weight button p, .st-key-quick_water button p {{ white-space: nowrap; }}
    .st-key-me_edit [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 8px; }}
    .st-key-me_edit [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    @media (max-width: 380px) {{ .st-key-quick_weight button p::before, .st-key-quick_water button p::before {{ display: none !important; }} }}
    .st-key-me_edit button {{ padding: .5rem .4rem !important; }}
    .st-key-onb_pairs [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 10px; }}
    .st-key-onb_pairs [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    [class*="st-key-planacts_"] {{ gap: 8px !important; }}
    @media (max-width: 380px) {{ [class*="st-key-planacts_"] button p::before {{ display: none !important; }} [class*="st-key-planacts_"] button {{ padding: .4rem .7rem !important; }} }}
    [class*="st-key-planacts_"] button {{ padding: .4rem .9rem !important; min-height: 42px; }}
    .st-key-meal_actions .stButton button {{ padding: .5rem .3rem !important; min-height: 46px; }}
    .st-key-meal_actions .stButton button p {{ font-size: .9rem !important; white-space: nowrap; }}
    {button_icons()}
    .st-key-quick_add_water button {{ padding: .45rem .2rem !important; min-height: 44px; background: var(--tsoft) !important; border: none !important; }}
    .st-key-quick_add_water button p {{ font-size: .85rem !important; color: {T['dark']} !important; }}
    .st-key-recmode [role="radiogroup"] {{ display: grid !important; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); grid-auto-flow: column; grid-auto-columns: 1fr; width: 100% !important; max-width: none !important; gap: 6px; }}
    .st-key-recmode [data-testid="stElementContainer"], .st-key-recmode [data-testid="stButtonGroup"] {{ width: 100% !important; }}
    .st-key-recmode [role="radiogroup"] button {{ border-radius: 14px !important; min-height: 46px; min-width: 0 !important; padding: .3rem .2rem !important; }}
    /* ---- worlds ---- */
    @font-face {{ font-family: "Baloo 2"; src: url(app/static/fonts/baloo2-800.woff2) format("woff2"); font-weight: 800; font-display: swap; }}
    .fig {{ font-family: "Baloo 2", "PingFang SC", sans-serif !important; font-weight: 800 !important; font-variant-numeric: tabular-nums; }}
    .stApp {{ background: {worlds_page(th_key)} !important; }}
    [data-testid="stMain"] {{ overflow-x: clip !important; }}
    [data-testid="stMain"]:not(:has(.world))::before {{ content: ""; position: absolute; left: 0; right: 0; top: 0; height: 190px; pointer-events: none;
        background: linear-gradient(180deg, {w['sky']} 0, {w['page'] if th_key != 'balance' else 'rgba(255,255,255,0)'} 190px); }}
    .block-container {{ position: relative; }}
    .st-key-dayhead, .st-key-back_today, .st-key-heroslot ~ *, [data-testid="stLayoutWrapper"]:has(> .st-key-dayhead) {{ position: relative; z-index: 2; }}
    .hcard, .dishcard, .portrait, [class*="st-key-card"], [data-testid="stExpander"] > details, .sets, .board {{ border-radius: {w['card']} !important; box-shadow: none !important; {'border: 3px solid #4DA6F7 !important;' if th_key == 'balance' else ''} }}
    [data-testid="stExpander"] > details {{ border-radius: {min(int(w['card'].split('px')[0]), 20)}px !important; {'border-width: 2px !important; border-color: #BFE0FB !important;' if th_key == 'balance' else ''} }}
    {'.hcard, .dishcard, .portrait, [class*="st-key-card"], .sets, .board { clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px); }' if th_key == 'power' else ''}
    .stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button, [data-testid="stFileUploaderDropzone"] button {{ border-radius: {w['btn']} !important; }}
    .stButton > button[data-testid="stBaseButton-primary"], .stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"],
    .stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"], [data-testid="stFileUploaderDropzone"] button {{
        border: 0 !important; min-height: 50px; padding-bottom: .75rem !important; box-shadow: inset 0 -5px 0 {mix('#000000', solid, .28)} !important; }}
    .stButton > button[data-testid="stBaseButton-primary"] p, .stFormSubmitButton > button p {{ font-weight: 800 !important; }}
    .st-key-weekjump .stButton button[data-testid] {{ min-height: 44px !important; padding-bottom: .2rem !important; box-shadow: none !important; }}
    .st-key-indicators .stButton button[data-testid] {{ min-height: 90px !important; padding-bottom: .5rem !important; border-radius: 18px !important; border: 1px solid var(--line) !important; }}
    .st-key-indicators .stButton button[data-testid="stBaseButton-primary"] {{ border-color: transparent !important; }}
    {FIELDS if not night else ''}
    /* one-tap logging */
    .qkhead {{ display: flex; flex-direction: column; color: var(--ink); margin: .5rem 2px -.25rem; }}
    .qkhead b {{ font-size: {'1.35rem' if big else '1.15rem'}; font-weight: 700; line-height: 1.35; }} .qkhead span {{ font-size: .86rem; color: var(--muted); }}
    .qk {{ color: var(--ink); min-width: 0; line-height: 1.4; }} .qk b {{ display: block; font-weight: 600; font-size: .98rem; overflow-wrap: anywhere; }}
    .qk span {{ display: block; font-size: .82rem; color: var(--muted); overflow-wrap: anywhere; }} .qk em {{ font-style: normal; font-weight: 500; font-size: .82rem; color: var(--muted); margin-left: 4px; }}
    .qk b .ic, .qk b svg, .qk b i {{ display: inline-block !important; vertical-align: -3px; color: {T['main']}; }}
    .st-key-card_quick, .st-key-card_gaps, .st-key-qkundo {{ background: var(--card); padding: 6px 14px !important; gap: 0 !important; border-radius: {w['card']}; }}
    .st-key-qkundo {{ background: var(--tsoft); }}
    :is([class*="st-key-qkrow_"], [class*="st-key-gap_"], .st-key-qkundo) {{ flex-wrap: nowrap !important; align-items: center; gap: 8px !important; min-height: 60px; }}
    :is([class*="st-key-qkrow_"], [class*="st-key-gap_"], .st-key-qkundo) > :is(.stElementContainer, [data-testid="stElementContainer"]):first-child {{ flex: 1 1 auto !important; min-width: 0; }}
    :is([class*="st-key-qkrow_"], [class*="st-key-gap_"], .st-key-qkundo) > :is(.stElementContainer, [data-testid="stElementContainer"]):not(:first-child) {{ flex: 0 0 auto !important; width: auto !important; }}
    :is([class*="st-key-qkrow_"], [class*="st-key-gap_"]) .stButton button[data-testid="stBaseButton-secondary"] {{ min-height: 44px !important; padding: .3rem .95rem !important; border: 0 !important; box-shadow: none !important; background: {T['soft'] if not night else '#2A2860'} !important; }}
    :is([class*="st-key-qkrow_"], [class*="st-key-gap_"]) .stButton button[data-testid="stBaseButton-secondary"] p {{ color: {T['dark'] if not night else '#E0E7FF'} !important; font-size: .92rem !important; font-weight: 600; white-space: nowrap; }}
    [data-testid="stLayoutWrapper"]:has(> [class*="st-key-qkrow_"]) + [data-testid="stLayoutWrapper"], [data-testid="stLayoutWrapper"]:has(> [class*="st-key-gap_"]) + :is([data-testid="stLayoutWrapper"], .stElementContainer) {{ border-top: 1px solid var(--line); }}
    .st-key-qkways [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 8px; }} .st-key-qkways [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    .st-key-editing {{ background: var(--soft); border-radius: 16px; padding: 12px !important; margin: 2px 0 8px; }}
    .st-key-idea_row button {{ justify-content: flex-start !important; min-height: 52px !important; background: var(--card) !important; }}
    .st-key-idea_row button > div {{ flex: 1 1 auto; justify-content: flex-start !important; text-align: left; }} .st-key-idea_row button p {{ text-align: left; }}
    .st-key-idea_row button::after {{ content: ""; margin-left: auto; width: 16px; height: 16px; background: var(--muted); -webkit-mask: url(app/static/ui/chevron.svg) center/contain no-repeat; mask: url(app/static/ui/chevron.svg) center/contain no-repeat; }}
    /* a filled look means "chosen", so everything else stays the color of a card */
    [data-testid="stButtonGroup"] button:not([aria-checked="true"], [aria-pressed="true"]) {{ background-color: var(--card); }}
    .stMain [data-testid="stPills"] button:not([aria-checked="true"], [aria-pressed="true"]) {{ background: var(--card) !important; }}
    [data-testid="stMain"] {{ overflow-x: hidden !important; }}
    .st-key-quick_add_water {{ flex: 0 0 auto !important; width: auto !important; }}
    .st-key-quick_add_water button {{ padding-inline: .55rem !important; }} .st-key-quick_add_water button p {{ white-space: nowrap !important; overflow: visible !important; font-size: .86rem !important; }}
    .st-key-card_quick_measure :is(.st-key-quick_weight, .st-key-quick_water) {{ flex: 1 1 0 !important; min-width: 0 !important; }}
    /* finger-sized targets */
    [data-testid="stExpander"] details > summary {{ min-height: 48px !important; box-sizing: border-box; align-items: center; }}
    [data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"] {{ width: 44px !important; min-width: 44px !important; }}
    .st-key-onb_pairs [data-testid="stNumberInputContainer"] button {{ display: none !important; }}      /* typed, not stepped */
    [data-testid="stMultiSelect"] .react-aria-ComboBox > [role="group"] {{ background: {p['field']} !important; }}
    [data-testid="stRadioOption"]:not([data-selected]) > div > div:first-child:not([data-testid]) {{ background: transparent !important; box-shadow: inset 0 0 0 2px {'#6C69A8' if night else '#94A3B8'}; }}
    [data-testid="stRadioOption"]:not([data-selected]) > div > div:first-child > div {{ background: transparent !important; }}
    [data-testid="stTextInputRootElement"] button {{ min-width: 44px !important; min-height: 40px !important; }}
    [data-testid="stButtonGroup"] button {{ min-height: 40px; }}
    .steps {{ list-style: none; margin: 4px 0 0; padding: 4px 18px; background: var(--card); border-radius: 18px; }}
    .steps li {{ position: relative; margin: 0 !important; padding: 12px 0 12px 34px; display: flex; flex-direction: column; gap: 3px; color: var(--ink); }}
    .steps li span {{ font-size: .85rem; color: var(--muted); line-height: 1.5; overflow-wrap: anywhere; }}
    .steps li::before {{ content: ""; position: absolute; left: 2px; top: 14px; width: 16px; height: 16px; border-radius: 50%; border: 2px solid #C5D0DB; box-sizing: border-box; }}
    .steps li.ok::before {{ background: {T['main']}; border-color: {T['main']}; }} .steps li.now::before {{ border-color: {T['main']}; border-width: 5px; }}
    .steps li:not(:last-child)::after {{ content: ""; position: absolute; left: 9px; top: 32px; bottom: -12px; width: 2px; background: #DCE4EC; }}
    .st-key-bottomnav {{ border-radius: {w['bar']} !important; }}
    .st-key-bottomnav [role="radiogroup"] button {{ border-radius: {w['btn']} !important; }}
    .st-key-bottomnav [role="radiogroup"] button[aria-checked="true"]:not(:nth-of-type(3)) {{ background: {T['soft'] if not night else '#3A3078'} !important; }}
    .st-key-bottomnav [role="radiogroup"] button:nth-of-type(3) {{ border-radius: {w['btn']} !important; background: {solid} !important; box-shadow: inset 0 -5px 0 {mix('#000000', solid, .28)} !important; }}
    .phead .title {{ font-weight: 800; font-size: {'1.7rem' if big else '1.5rem'}; }}
    .phead .avatar {{ width: 76px; height: 76px; background: none; margin: -14px -4px -18px 0; }} .phead .avatar img {{ width: 84px; height: 84px; }}
    .savedcard {{ border-radius: {w['card']}; }} .savedcard img {{ width: 92px; height: 92px; margin: -8px -4px -6px -6px; }}

    .world {{ position: relative; isolation: isolate; margin: -112px -1rem 0; padding-top: 112px; box-sizing: content-box; }}
    .world::before {{ content: ""; position: absolute; z-index: -1; top: -120px; bottom: 0; left: 50%; width: 100vw; transform: translateX(-50%);
        background: {w['sky']} url(app/static/art/scene_{th_key}.svg) center bottom / auto 380px repeat-x; }}
    .world > * {{ position: absolute; }} .world > .who, .world > div, .world > .bubble {{ margin-top: 112px; }}
    .world .who {{ line-height: 0; }}
    .bubble {{ width: fit-content; background: #fff; color: #1E1B4B; border-radius: 20px; padding: 10px 15px; font-weight: 700; font-size: {'1.05rem' if big else '.95rem'}; line-height: 1.4; }}
    .bubble::after {{ content: ""; position: absolute; left: 24px; bottom: -11px; width: 20px; height: 13px; background: #fff; clip-path: polygon(0 0, 100% 0, 15% 100%); }}
    .rowline {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; }} .rowline > span:first-child {{ white-space: nowrap; }}
    .hcard .lab, .board .lab {{ font-size: .85rem; font-weight: 700; color: var(--muted); }}
    .fig.huge {{ font-size: 2.7rem; line-height: 1; color: {T['dark']}; margin: 0 .3rem 0 .4rem; }} .fig small {{ font-size: .75em; }}
    .overlap {{ position: relative; margin-top: -22px; padding: 14px 16px; }}
    .hcard .exn, .board .exn, .platecap .exn {{ margin-top: 10px; font-size: .78rem; color: var(--muted); }}
    .pots {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); margin-top: 2px; }}
    .pot {{ display: flex; flex-direction: column; align-items: center; }} .pot b {{ font-size: 1.1rem; line-height: 1.2; margin-top: 4px; }} .pot b small {{ color: var(--muted); font-size: .8em; }} .pot span {{ font-size: .8rem; font-weight: 700; color: var(--muted); }}
    @keyframes grow {{ from {{ transform: scale(.6); opacity: .2; }} 60% {{ transform: scale(1.06); }} }} .grow {{ transform-origin: 50% 100%; animation: grow .6s ease-out; }}
    .board {{ background: #0B0820; color: #F4F2FF; padding: 14px 16px; position: relative; margin-top: -10px; }} .board .lab {{ color: #FFD25E; font-size: 1rem; }} .board .fig.huge {{ color: #FFD25E; font-size: 3rem; margin: 0; }}
    .board .note {{ font-size: .82rem; color: #B9B3E6; font-weight: 600; margin-top: 6px; }} .board .exn {{ color: #B9B3E6; }}
    .bar {{ position: relative; height: 74px; display: flex; align-items: center; gap: 3%; padding-left: 11%; }}
    .bar::before {{ content: ""; position: absolute; left: 0; right: 0; top: 33px; height: 9px; border-radius: 9px; background: linear-gradient(#8C88B8 55%, #6A6694 55%); }}
    .bar::after {{ content: ""; position: absolute; left: 7%; top: 26px; width: 10px; height: 23px; border-radius: 4px; background: #C9C6E6; }}
    .disk {{ position: relative; z-index: 1; flex: 0 0 11%; max-width: 44px; border-radius: 10px; background: linear-gradient(90deg, var(--a) 58%, var(--b) 58%); box-shadow: inset 6px 8px 0 -3px rgba(255,255,255,.28); animation: grow .5s ease-out; transform-origin: 50% 50%; }}
    .disk.off {{ background: #1E1942; border: 3px dashed #7D74B8; box-sizing: border-box; box-shadow: none; animation: none; }}
    .sets {{ background: transparent !important; clip-path: none !important; display: grid; gap: 8px; color: var(--ink); }} .sets .ht {{ display: flex; justify-content: space-between; align-items: baseline; }} .sets .ht span {{ font-size: .8rem; color: var(--muted); }}
    .set {{ display: flex; align-items: center; gap: 12px; min-height: 58px; padding: 8px 16px; background: var(--card); clip-path: polygon(12px 0, 100% 0, 100% calc(100% - 12px), calc(100% - 12px) 100%, 0 100%, 0 12px); }}
    .set > .fig {{ font-size: 1.35rem; min-width: 1.1em; }} .set > div {{ flex: 1; min-width: 0; }} .set div b {{ display: block; font-size: .98rem; font-weight: 700; }} .set div span {{ display: block; font-size: .8rem; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    .set i {{ width: 28px; height: 28px; flex: none; display: flex; align-items: center; justify-content: center; }} .set.done {{ background: #2A2359; }} .set.done i {{ background: #4FD1C5; color: #0C2F2B; clip-path: polygon(7px 0, 100% 0, 100% calc(100% - 7px), calc(100% - 7px) 100%, 0 100%, 0 7px); }}
    .plate {{ position: relative; margin-top: -26px; display: flex; flex-wrap: wrap; justify-content: center; align-content: center; gap: 8px 10px; padding: 26px 8%; min-height: 250px; box-sizing: border-box;
        border-radius: 50%; background: #F4F9FE; border: 6px solid #4DA6F7; outline: 8px solid #fff; outline-offset: -1px; box-shadow: 0 16px 0 2px #8FBFE6; }}
    .stHtml:has(.plate) {{ padding: 0 8px; }}
    .well {{ width: 27%; max-width: 104px; aspect-ratio: 1; box-sizing: border-box; border-radius: 50%; border: 4px dashed #7FB2DE; background: #EAF4FD; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #2F628F; font-weight: 700; font-size: .8rem; }}
    .well img {{ opacity: .28; }} .well.on {{ border: 4px solid #4DA6F7; background: #fff; color: #0F3E6B; animation: grow .5s ease-out; transform-origin: 50% 50%; }} .well.on img {{ opacity: 1; }}
    .platecap {{ text-align: center; font-size: .9rem; font-weight: 600; color: var(--ink); margin-top: 30px; }} .platecap + .platecap, .w-dog ~ .platecap {{ margin-top: 8px; }}
    .stamps {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px 4px; margin-top: 12px; }} .stamp {{ display: flex; flex-direction: column; align-items: center; gap: 3px; font-size: .74rem; color: var(--muted); min-width: 0; }}
    .stamp span {{ max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }} .stamp i {{ width: 48px; height: 48px; border-radius: 50%; border: 2px solid {T['main']}; background: {T['soft']}; display: flex; align-items: center; justify-content: center; color: {T['dark']}; font-style: normal; box-sizing: border-box; }}
    .track {{ height: 9px; border-radius: 9px; background: {mix(T['main'], p['card'], .16)}; overflow: hidden; }} .track i {{ display: block; height: 100%; border-radius: 9px; }}
    .bigline {{ display: flex; flex-direction: column; padding: 14px 0 2px; color: var(--ink); }} .bigline b {{ font-size: 1.5rem; font-weight: 800; line-height: 1.3; }} .bigline span {{ font-size: 1.08rem; color: var(--muted); }}
    .window {{ background: #EDE5DA; border: 5px solid #9B8B78; border-radius: 44px 44px 14px 14px; min-height: 142px; box-sizing: border-box; padding: 12px 14px; display: flex; flex-direction: column; justify-content: space-between; color: #3B3128; }}
    .window.on {{ background: #FFE3A3; border-color: #C2680F; color: #4A2508; }} .window b {{ display: block; font-size: 1.28rem; font-weight: 800; line-height: 1.25; }} .window span:not(.tick):not(.ic) {{ font-size: 1.02rem; }}
    .tick {{ width: 34px; height: 34px; border-radius: 50%; background: #A34F06; color: #fff; display: flex; align-items: center; justify-content: center; }}
    .st-key-windows [data-testid="stHorizontalBlock"], .st-key-bigactions [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 12px; align-items: stretch; }}
    .st-key-windows [data-testid="stColumn"], .st-key-bigactions [data-testid="stColumn"] {{ min-width: 0 !important; }} .st-key-windows :is([data-testid="stVerticalBlock"], [data-testid="stElementContainer"], .stElementContainer, .stHtml, .window) {{ height: 100%; }}
    .st-key-windows {{ gap: 12px !important; }} .st-key-bigactions button {{ min-height: 66px !important; }} .st-key-bigactions button p {{ font-size: 1.25rem !important; font-weight: 800 !important; }}
    .st-key-quick_add_water_tile button {{ background: #fff !important; box-shadow: inset 0 -5px 0 #E6D3B5 !important; }} .st-key-quick_add_water_tile button p {{ color: #4A2508 !important; }}
    .trio {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); text-align: center; }} .trio b {{ display: block; font-size: 1.2rem; line-height: 1.2; }} .trio span {{ font-size: .78rem; font-weight: 600; color: var(--muted); }}
    .paws {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); text-align: center; font-size: .78rem; font-weight: 600; color: var(--muted); }} .paw {{ display: block; width: 34px; height: 34px; margin: 0 auto 2px; -webkit-mask: url(app/static/art/paw.svg) center/contain no-repeat; mask: url(app/static/art/paw.svg) center/contain no-repeat; }}
    .moment {{ position: fixed; inset: 0; z-index: 2000; pointer-events: none; display: flex; align-items: center; justify-content: center; overflow: hidden; background: {mix(T['main'], '#FFFFFF', .22)}; animation: moment 1.7s ease-in forwards; }}
    .moment .rays {{ position: absolute; inset: -50%; background: repeating-conic-gradient({mix(T['main'], '#FFFFFF', .36)} 0 15deg, transparent 15deg 30deg); animation: spin 14s linear infinite; }}
    .moment .inner {{ position: relative; display: flex; flex-direction: column; align-items: center; text-align: center; color: #1E1B4B; padding: 0 24px; }} .moment b {{ font-size: 1.7rem; font-weight: 800; }} .moment span {{ color: #1E1B4B !important; font-size: 1.05rem; font-weight: 600; }}
    @keyframes moment {{ 0% {{ opacity: 0; }} 8%, 88% {{ opacity: 1; visibility: visible; }} 100% {{ opacity: 0; visibility: hidden; }} }} @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .kidname {{ left: 14px; top: 0; }} .kidname b {{ display: block; font-size: 1.5rem; font-weight: 800; color: {T['dark']}; }} .kidname span {{ font-size: .88rem; font-weight: 600; color: {T['dark']}; }}
    .st-key-kid_back {{ position: relative; z-index: 3; }}
    /* menus open outside the page, on the app's base color: give them the card color of this world */
    :is([data-testid="stPopoverBody"], [data-testid$="VirtualDropdown"], [data-rac][data-trigger], [data-testid="stDateInputCalendar"], [data-testid="stTooltipContent"]) {{ background-color: {p['card']} !important; color: {p['ink']} !important; }}
    [role="listbox"] [role="option"] {{ color: {p['ink']} !important; }} [role="listbox"] [role="option"]:is([aria-selected="true"], [data-focused], [data-hovered]) {{ background-color: {mix(T['main'], p['card'], .18)} !important; }}
    [data-rac][data-trigger] :is([role="grid"], [role="gridcell"], th, td, button, h2, span, p) {{ color: {p['ink']}; }}
    /* a thin moving line at the top when a tap takes longer than a moment */
    .stApp::after {{ content: ""; position: fixed; left: 0; top: 0; width: 38%; height: 4px; border-radius: 4px; z-index: 1200; pointer-events: none; opacity: 0;
        background: linear-gradient(90deg, transparent, {solid}); }}
    .stApp[data-test-script-state="running"]:not(:has(.think))::after {{ animation: slide 1.1s .6s ease-in-out infinite; }}
    @keyframes slide {{ 0% {{ transform: translateX(-100%); opacity: 1; }} 100% {{ transform: translateX(270%); opacity: 1; }} }}
    /* the next meal's button: always in view, then docks under its dish */
    [data-testid="stLayoutWrapper"]:has(> .st-key-nextlog) {{ position: sticky; bottom: 10px; z-index: 30; }}
    .st-key-nextlog button {{ box-shadow: inset 0 -5px 0 {mix('#000000', solid, .28)}, 0 8px 22px rgba(15, 23, 42, .22) !important; min-height: 54px !important; }}
    .st-key-nextlog button :is(div, span, p) {{ min-width: 0; max-width: 100%; }} .st-key-nextlog button p {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    /* photos and the estimate */
    .shot {{ display: block; width: 100%; height: 150px; object-fit: cover; border-radius: 18px; }}
    .st-key-shots_n2, .st-key-shots_n3 {{ flex-direction: row !important; gap: 8px !important; }} :is(.st-key-shots_n2, .st-key-shots_n3) > * {{ flex: 1 1 0 !important; min-width: 0 !important; width: auto !important; }}
    :is(.st-key-shots_n2, .st-key-shots_n3) .shot {{ height: 120px; }} [class*="st-key-shot_"] {{ position: relative; }}
    [class*="st-key-unshot_"] {{ position: absolute !important; top: 8px; right: 8px; width: auto !important; }}
    [class*="st-key-unshot_"] button {{ min-height: 40px !important; padding: 0 14px !important; border: 0 !important; border-radius: 999px !important; background: rgba(255, 255, 255, .94) !important; box-shadow: none !important; }}
    [class*="st-key-unshot_"] button p {{ color: #0F172A !important; font-size: .88rem !important; font-weight: 700 !important; }}
    .est {{ display: flex; gap: 14px; align-items: center; color: var(--ink); }} .est img {{ width: 92px; height: 92px; object-fit: cover; border-radius: 18px; flex: none; }}
    .est > div {{ display: flex; flex-direction: column; }} .est b {{ font-size: 2.3rem; line-height: 1.1; color: {T['dark']}; }} .est span {{ font-size: .88rem; font-weight: 600; color: var(--muted); }}
    /* sticker buttons on a child's page */
    .st-key-stickers [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 6px; }} .st-key-stickers [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    .st-key-stickers .stButton button {{ width: 100%; min-height: 128px; flex-direction: column; justify-content: flex-start; padding: 6px 2px !important; border: 0 !important; background: transparent !important; box-shadow: none !important; }}
    .st-key-stickers .stButton button p {{ font-size: .9rem !important; font-weight: 700 !important; line-height: 1.3; color: {T['dark']} !important; }}
    .st-key-stickers .stButton button::before {{ content: ""; width: 84px; height: 84px; margin: 0 auto 4px; box-sizing: border-box; flex: none; background: center/contain no-repeat; }}
    {sticker_css()}
    @media (prefers-reduced-motion: reduce) {{ .grow, .disk, .well.on, .moment .rays {{ animation: none !important; }} }}
    {night_css}
    </style>"""


NAV = ("today", "diary", "rec", "trend", "me")
BEHIND = ("idea", "plan")       # pages opened from today, without a tab of their own


def where(ss):
    """The page this run shows. The tab bar only knows NAV; the pages behind today are kept in ss.behind."""
    page = ss.get("nav_next") or ss.get("nav") or ss.get("nav_last") or "today"
    if page not in NAV:
        page = "today"
    return ss.get("behind") or page if page == "today" else page


def to_root(ss):
    """Tapping the open tab again goes back to its first screen, as in other phone apps."""
    page = ss.nav
    if page == "me":
        ss.me_sub = ss.kid_sel = None
    elif page == "today":
        ss.behind = None
        for k in ("plan_dish", "plan_factor", "plan_meal", "plan_date", "swap_slot"):
            ss.pop(k, None)
        ss.week_offset = 0
    elif page == "diary":
        ss.pop("diary_day", None)
        ss.diary_week = 0
        ss.week_switch = ss.get("week_switch", 0) + 1
    elif page == "rec":
        ss.daysel = ss.far_day = None
    ss.nav_top = True


def nav(tr):
    labels = {"today": tr("今日", "Hoy"), "diary": tr("日记", "Diario"), "rec": tr("记录", "Registrar"),
              "trend": tr("趋势", "Tendencias"), "me": tr("我的", "Perfil")}
    if "nav_next" in st.session_state:
        st.session_state.nav = st.session_state.pop("nav_next")
    ss = st.session_state
    again = "nav" in ss and ss.nav is None and ss.get("nav_last") in NAV     # the open tab was tapped again
    if again:
        ss.nav = ss.nav_last
        to_root(ss)
    if ss.get("nav") not in NAV:
        ss.nav = "today"
    if ss.nav != "today":
        ss.behind = None
    if ss.get("nav_last") == "rec" and ss.nav != "rec":
        ss.daysel = ss.far_day = None           # the record page opens on today again
    ss.nav_last = ss.nav
    if ss.pop("nav_top", False):
        show_top()
    with st.container(key="bottomnav"):
        st.segmented_control("nav", list(NAV), format_func=labels.get, key="nav", label_visibility="collapsed")
    return where(ss)


def turn(page, **state):
    """Same as go, for a button's on_click: the page is chosen before the run starts, so one tap costs one run."""
    st.session_state.behind = page if page in BEHIND else None
    st.session_state.nav_next = "today" if page in BEHIND else page
    for k, v in state.items():
        st.session_state[k] = v


def go(page, **state):
    """Switch page from code (the nav widget itself cannot be set after it is drawn)."""
    turn(page, **state)
    st.rerun()


def put(**state):
    """on_click: change what the next run shows."""
    for k, v in state.items():
        st.session_state[k] = v


def say(text):
    """on_click cannot draw: keep a message for the top of the page."""
    st.session_state["said"] = text


def said():
    if "said" in st.session_state:
        st.warning(st.session_state.pop("said"))


def day_head(today, tr, key, title, aside=None):
    """Page head plus a day button. The week strip and the date picker live inside the button, so they take no room.
    title: function(chosen date) -> (title, sub). Returns the chosen date."""
    days = [today - dt.timedelta(days=i) for i in range(6, -1, -1)]
    es = st.session_state.get("lang") == "es"
    opts = [d.isoformat() for d in days]
    lab = {d.isoformat(): f"{WEEKDAYS[d.weekday()][1 if es else 0]}\n{d.day}" for d in days}

    def close():
        st.session_state.day_pop = st.session_state.get("day_pop", 0) + 1     # a new popover starts closed

    def choose_date():
        picked = st.session_state.get(key + "_far") or today
        value = picked.isoformat()
        st.session_state[key] = value if value in opts else None
        st.session_state.far_day = None if value in opts else value
        close()

    def choose_strip():
        st.session_state.far_day = None
        st.session_state[key + "_far"] = None
        close()

    def back():
        st.session_state[key] = today.isoformat()
        choose_strip()

    far = st.session_state.get("far_day")
    if st.session_state.get(key) not in opts and not far:
        st.session_state[key] = opts[-1]
    chosen = dt.date.fromisoformat(far or st.session_state.get(key) or opts[-1])
    label = tr("今天", "Hoy") if chosen == today else tr(f"{chosen.month}月{chosen.day}日", f"{chosen.day}/{chosen.month}")
    with st.container(key="dayhead", horizontal=True, vertical_alignment="center"):
        st.html(head(*title(chosen)))
        with st.container(key=f"daypop{st.session_state.get('day_pop', 0)}"), st.popover(label):
            with st.container(key="weekstrip"):
                st.segmented_control("day", opts, format_func=lab.get, key=key, on_change=choose_strip, label_visibility="collapsed")
            st.date_input(tr("补录更早的日期", "Completar otra fecha"), value=None, max_value=today, key=key + "_far", on_change=choose_date)
    if chosen != today:
        with st.container(horizontal=True, key="dayback"):
            if aside:
                aside(chosen)
            st.button(tr("回到今天", "Volver a hoy"), key="back_today", type="tertiary", on_click=back)
    return chosen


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
    if st.button(tr("刷新", "Actualizar"), key="sync_data", type="tertiary",
                 help=tr("也可在页面顶部下拉刷新","También podés deslizar hacia abajo al inicio")):
        st.toast(tr("正在刷新…","Actualizando…"))
    # Keep a space after every "less than" sign: Streamlit's filter drops the whole script if it looks like a tag.
    st.html("""<script>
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
        if (!from || !to || !top() || to.clientY-from.clientY < 85 ||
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

