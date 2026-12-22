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

def path(theme, admin=False, eating=False):
    k=identity(theme,admin)
    if k=="dog":
        return "doudou/doudou_eat.svg" if eating else "doudou/doudou_happy.svg"
    return f"companions/{k}.svg"

MOODS=("happy","eat","full","cheer","worry","sleep")

def mood_path(theme, admin=False, mood="happy"):
    k=identity(theme,admin)
    mood=mood if mood in MOODS else "happy"
    if k=="dog":
        return f"doudou/doudou_{mood}.svg"
    return f"companions/{k}.svg" if mood=="happy" else f"companions/{k}_{mood}.svg"

def image(theme, admin, tr, size=52):
    name=tr(*NAMES[identity(theme,admin)])
    return f'<img src="app/static/{path(theme,admin)}" width="{size}" height="{size}" alt="{escape(name)}" style="display:block;object-fit:contain">'

def gallery(admin,tr):
    from themes import THEMES
    items=[]
    for k in ("light","power","balance","nourish"):
        t=THEMES[k]
        label=tr(t["zh"],t["es"])
        items.append(f'<div style="text-align:center;background:{t["soft"]};color:{t["dark"]};border-radius:18px;padding:6px 0 9px;display:grid;justify-items:center">{image(k,False,tr,54)}<b style="font-size:.82rem">{label}</b></div>')
    note=tr("管理员切换布局后仍使用豆豆。","Tu avatar de administrador sigue siendo Dodo.") if admin else tr("仅在头像设置为「跟随主题」时自动切换。","El avatar cambia solo si elegís seguir el tema.")
    return '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(73px,1fr));gap:6px">'+''.join(items)+'</div><p style="font-size:.87rem;margin:6px 0">'+note+'</p>'
