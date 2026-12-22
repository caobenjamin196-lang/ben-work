"""Trusted role controls identity. Only allow built-in user avatars."""
from html import escape
NAMES = {
    "dog": ("豆豆","Dodo"), "light": ("芽芽","Brote"), "power": ("力力","Pesa"),
    "balance": ("碗碗","Tazón"), "nourish": ("暖暖","Sol"), "kids": ("桃桃","Durazno"),
}

OPTIONS = ("light","power","balance","nourish","kids")


def chosen(theme, profile):
    selected = (profile or {}).get("avatar")
    return selected if selected in OPTIONS else theme


def identity(theme, admin=False):
    if admin is True:
        return "dog"
    return theme if isinstance(theme,str) and theme in NAMES and theme != "dog" else "balance"

# what the app feels -> which of the eight drawn actions to play (static/art/<key>_<action>.svg)
ACTIONS = ("wave", "eat", "cheer", "train", "scan", "drink", "hug", "sleep")
MOODS = dict(happy="wave", eat="train", full="cheer", cheer="train", worry="hug", sleep="sleep")


def pose(theme, admin=False, action="wave"):
    action = MOODS.get(action, action)
    return f"art/{identity(theme, admin)}_{action if action in ACTIONS else 'wave'}.svg"


def path(theme, admin=False):
    """Head and shoulders, standing still: avatars and the browser tab icon."""
    return f"art/{identity(theme, admin)}_face.svg"


def image(theme, admin, tr, size=52, action=None):
    name=tr(*NAMES[identity(theme,admin)])
    return f'<img src="app/static/{pose(theme,admin,action) if action else path(theme,admin)}" width="{size}" height="{size}" alt="{escape(name)}" style="display:block;object-fit:contain">'

def gallery(admin,tr):
    from themes import THEMES
    items=[]
    for k in ("light","power","balance","nourish"):
        t=THEMES[k]
        label=tr(t["zh"],t["es"])
        items.append(f'<div style="text-align:center;background:{t["soft"]};color:{t["dark"]};border-radius:18px;padding:6px 0 9px;display:grid;justify-items:center">{image(k,False,tr,54)}<b style="font-size:.82rem">{label}</b></div>')
    note=tr("管理员切换布局后仍使用豆豆。","Tu avatar de administrador sigue siendo Dodo.") if admin else tr("仅在头像设置为「跟随主题」时自动切换。","El avatar cambia solo si elegís seguir el tema.")
    return '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(73px,1fr));gap:6px">'+''.join(items)+'</div><p style="font-size:.87rem;margin:6px 0">'+note+'</p>'
