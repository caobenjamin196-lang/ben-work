"""Which time zone a diary uses. Asking the phone beats assuming everybody is in China."""
import datetime as dt
from zoneinfo import ZoneInfo, available_timezones

NAMES = {"Asia/Shanghai": ("中国（上海）", "China (Shanghái)"), "America/Montevideo": ("乌拉圭（蒙得维的亚）", "Uruguay (Montevideo)"),
         "America/Argentina/Buenos_Aires": ("阿根廷（布宜诺斯艾利斯）", "Argentina (Buenos Aires)"), "America/Sao_Paulo": ("巴西（圣保罗）", "Brasil (San Pablo)"),
         "America/Santiago": ("智利（圣地亚哥）", "Chile (Santiago)"), "America/Bogota": ("哥伦比亚（波哥大）", "Colombia (Bogotá)"),
         "America/Lima": ("秘鲁（利马）", "Perú (Lima)"), "America/Mexico_City": ("墨西哥（墨西哥城）", "México (Ciudad de México)"),
         "America/New_York": ("美国东部（纽约）", "EE. UU. (Nueva York)"), "America/Los_Angeles": ("美国西部（洛杉矶）", "EE. UU. (Los Ángeles)"),
         "Europe/London": ("英国（伦敦）", "Reino Unido (Londres)"), "Europe/Madrid": ("西班牙（马德里）", "España (Madrid)"),
         "Asia/Hong_Kong": ("中国香港", "Hong Kong"), "Asia/Singapore": ("新加坡", "Singapur")}
SAME = {"America/Buenos_Aires": "America/Argentina/Buenos_Aires", "Asia/Chongqing": "Asia/Shanghai", "Asia/Urumqi": "Asia/Shanghai",
        "PRC": "Asia/Shanghai"}


def device():
    """The phone's own zone, or None when the browser does not say."""
    import streamlit as st
    try:
        zone = st.context.timezone
    except Exception:
        return None
    zone = SAME.get(zone, zone)
    return zone if zone in available_timezones() else None


def label(zone, tr):
    return tr(*NAMES[zone]) if zone in NAMES else zone.split("/")[-1].replace("_", " ")


def options(*first):
    """The given zones on top, then the usual ones."""
    return list(dict.fromkeys([z for z in first if z] + list(NAMES)))


def differs(a, b, now=None):
    """Do two zones show a different clock right now?"""
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.astimezone(ZoneInfo(a)).utcoffset() != now.astimezone(ZoneInfo(b)).utcoffset()


def ask(root, profile, tr):
    """The phone is somewhere else than the diary: offer to move the diary. Asked once per place."""
    import streamlit as st
    here, zone = device(), profile.get("timezone", "Asia/Shanghai")
    if not here or profile.get("zone_keep") == here or not differs(here, zone):
        return
    with st.container(border=True, key="card_zone"):
        st.markdown(tr(f"**你的手机在{label(here, tr)}时间，记账还按{label(zone, tr)}时间**", f"**Tu teléfono usa la hora de {label(here, tr)}; el diario, la de {label(zone, tr)}**"))
        st.caption(tr("时间不一致，晚上记的饮食可能算到另一天。以前的记录不会变。", "Lo que anotes de noche puede caer en otro día. Los registros anteriores no cambian."))
        with st.container(horizontal=True):
            if st.button(tr("改成手机时间", "Usar la del teléfono"), key="zone_use", type="primary"):
                root.update({"timezone": here})
                st.rerun()
            if st.button(tr("保持不变", "Dejar como está"), key="zone_keep"):
                root.update({"zone_keep": here})
                st.rerun()
