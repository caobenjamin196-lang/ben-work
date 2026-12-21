"""Trusted role controls identity. Profile preferences only select a layout."""
from html import escape
NAMES = {
    "dog": ("豆豆","Dodo"), "light": ("芽芽","Brote"), "power": ("力力","Pesa"),
    "balance": ("碗碗","Tazón"), "nourish": ("暖暖","Sol"), "kids": ("桃桃","Durazno"),
}

def identity(theme, admin=False):
    if admin is True:
        return "dog"
    return theme if isinstance(theme,str) and theme in NAMES and theme != "dog" else "balance"

def path(theme, admin=False, eating=False):
    k=identity(theme,admin)
    if k=="dog":
        return "doudou/doudou_eat.svg" if eating else "doudou/doudou_happy.svg"
    return f"companions/{k}.svg"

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
    note=tr("管理员切换布局后仍使用豆豆。","Tu avatar de administrador sigue siendo Dodo.") if admin else tr("保存后，伙伴会随界面一起切换。","Al guardar, tu compañero cambia con el tema.")
    return '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(73px,1fr));gap:6px">'+''.join(items)+'</div><p style="font-size:.87rem;margin:6px 0">'+note+'</p>'
