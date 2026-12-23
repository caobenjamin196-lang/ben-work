"""Write every mascot action, food sticker and scene to static/art/*.svg.

Files are shown with <img>, so each action carries its own CSS animation. Run: python3 tools/make_art.py
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mascot_rig import C, POSES, mascot, p_ball, p_star

OUT = pathlib.Path(__file__).resolve().parent.parent / "static" / "art"
KEYS = {"light": "yaya", "power": "lili", "balance": "wanwan", "nourish": "nuan", "kids": "taotao", "dog": "doudou"}

BASE = """
.bd{transform-origin:0px 98px;animation:breathe 2.6s ease-in-out infinite}
.ey{animation:blink 4.4s linear infinite}.lf{animation:sway 1.8s ease-in-out infinite}
.ry{animation:turn 10s linear 1}.tl{animation:wag .32s ease-in-out infinite alternate}
@keyframes breathe{0%,100%{transform:scale(1,1)}50%{transform:scale(1.025,.97)}}
@keyframes blink{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.1)}}
@keyframes sway{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(7deg)}}
@keyframes turn{to{transform:rotate(180deg)}}
@keyframes wag{from{transform:rotate(-14deg)}to{transform:rotate(16deg)}}
"""
ACT = {
 "wave": ".ar{animation:hi .45s ease-in-out infinite alternate}@keyframes hi{from{transform:rotate(-13deg)}to{transform:rotate(11deg)}}",
 "eat": ".bd{animation:munch .34s ease-in-out 6}@keyframes munch{0%,100%{transform:scale(1,1)}50%{transform:scale(1.045,.945)}}",
 "cheer": ".bd{animation:jump .56s cubic-bezier(.3,0,.4,1) 4}.sd{animation:shade .56s ease-in-out 4}.cf{transform-origin:0px 0px;animation:pop .7s cubic-bezier(.2,1.4,.4,1)}"
          "@keyframes jump{0%,100%{transform:translateY(14px) scale(1.06,.92)}50%{transform:translateY(-10px) scale(.97,1.04)}}@keyframes pop{from{transform:scale(.25);opacity:0}}",
 "scan": ".bd{animation:look 1.7s ease-in-out infinite}@keyframes look{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(6deg)}}",
 "drink": ".bd{animation:sip 1.1s ease-in-out 4}@keyframes sip{0%,100%{transform:scale(1,1)}50%{transform:scale(1.02,.96)}}",
 "hug": ".bd{animation:rock 2.6s ease-in-out infinite}@keyframes rock{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}",
 "sleep": ".bd{animation:snore 3.6s ease-in-out infinite}.ey{animation:none}.zz{animation:zz 2.8s ease-in-out infinite}@keyframes snore{0%,100%{transform:scale(1,1)}50%{transform:scale(1.03,.94)}}@keyframes zz{0%{transform:translate(-6px,8px);opacity:.2}50%{opacity:1}100%{transform:translate(8px,-10px);opacity:.1}}",
}
TRAIN = {
 "light": ".ar{animation:pour 2.4s ease-in-out infinite}@keyframes pour{0%,100%{transform:rotate(0)}50%{transform:rotate(7deg)}}",
 "power": ".bd{animation:squat 1.9s cubic-bezier(.5,0,.3,1) infinite}@keyframes squat{0%,100%{transform:scale(1,1)}45%,60%{transform:scale(1.05,.87)}80%{transform:scale(.98,1.03)}}",
 "balance": ".cf{transform-origin:0px -40px;animation:toss .9s ease-in-out infinite alternate}.al,.ar{animation:tap .45s ease-in-out infinite alternate}@keyframes toss{from{transform:rotate(-13deg) translateY(5px)}to{transform:rotate(13deg) translateY(-5px)}}@keyframes tap{from{transform:rotate(-5deg)}to{transform:rotate(5deg)}}",
 "nourish": ".bd{animation:lean 4.2s ease-in-out infinite}@keyframes lean{0%,100%{transform:rotate(-4deg)}50%{transform:rotate(6deg)}}",
 "kids": ".bd{animation:hop .84s cubic-bezier(.3,0,.5,1) infinite}.rp{transform-origin:0px 36px;animation:rope .84s linear infinite}.sd{animation:shade .84s ease-in-out infinite}@keyframes hop{0%,100%{transform:translateY(12px) scale(1.05,.94)}50%{transform:translateY(-8px) scale(.98,1.03)}}@keyframes rope{0%,100%{transform:scaleY(1)}25%,75%{transform:scaleY(.1)}50%{transform:scaleY(-.62)}}",
 "dog": ".bd{animation:run .5s ease-in-out infinite alternate}.el{animation:earl .5s ease-in-out infinite alternate}.er{animation:earr .5s ease-in-out infinite alternate}@keyframes run{from{transform:translateY(0) rotate(-2deg)}to{transform:translateY(-7px) rotate(3deg)}}@keyframes earl{from{transform:rotate(4deg)}to{transform:rotate(-12deg)}}@keyframes earr{from{transform:rotate(-4deg)}to{transform:rotate(12deg)}}",
}
SHADE = "@keyframes shade{0%,100%{transform:scaleX(1.2)}50%{transform:scaleX(.85)}}"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none !important}}"

FOOD = {
 "rice": '<path d="M12,34C10,18 54,18 52,34Z" fill="#FFF0D2"/><path d="M40,23C50,25 53,30 52,34H36C42,31 42,27 40,23Z" fill="#EFD6A6"/><path d="M20,29h4M29,25h4M37,30h4" stroke="#E3C48C" stroke-width="2.600" stroke-linecap="round"/><path d="M6,33H58C57,49 45,56 32,56S7,49 6,33Z" fill="#FF7A59"/><path d="M58,33C57,49 45,56 32,56C28,56 24,55.500 21,54C40,54 48,46 49,33Z" fill="#DB5636"/>',
 "bread": '<path d="M10,26C4,14 18,8 32,8S60,14 54,26V50a5,5 0 0 1 -5,5H15a5,5 0 0 1 -5,-5Z" fill="#E8A552"/><path d="M15,27C11,18 22,13 32,13S53,18 49,27V47a3,3 0 0 1 -3,3H18a3,3 0 0 1 -3,-3Z" fill="#FFE0AC"/><circle cx="25" cy="27" r="2.500" fill="#E8C27F"/><circle cx="37" cy="36" r="3" fill="#E8C27F"/>',
 "egg": '<path d="M32,8C44,8 54,24 54,38S44,56 32,56 10,50 10,38 20,8 32,8Z" fill="#FFF6E4"/><path d="M45,16C51,23 54,31 54,38C54,52 44,56 32,56C27,56 22,55 18,52C42,52 48,34 45,16Z" fill="#EBDCC0"/><circle cx="32" cy="38" r="11" fill="#FFB42E"/><circle cx="28" cy="34" r="3.500" fill="#FFE09A"/>',
 "chicken": '<path d="M42,8C56,10 60,26 50,36C43,43 34,42 28,46L22,52L12,42L18,36C22,30 20,20 28,13C32,9 37,7 42,8Z" fill="#D98245"/><path d="M53,14C60,24 56,34 48,38C42,42 34,42 28,46L22,52L18,48C28,38 48,40 53,14Z" fill="#B7612B"/><path d="M12,42L22,52L17,55A5,5 0 1 1 9,53A5,5 0 1 1 8,46Z" fill="#FFF3DF"/><ellipse cx="38" cy="18" rx="6" ry="4" transform="rotate(-35 38 18)" fill="#F3B27C"/>',
 "broccoli": '<path d="M26,36H38L41,56H23Z" fill="#A9DD7C"/><path d="M34,36H38L41,56H33Z" fill="#83C255"/><circle cx="18" cy="28" r="12" fill="#5FBF4A"/><circle cx="46" cy="28" r="12" fill="#3F9E33"/><circle cx="32" cy="19" r="14" fill="#6FD058"/><circle cx="32" cy="32" r="11" fill="#4FB03F"/><circle cx="26" cy="15" r="3.500" fill="#A5EB8C"/><circle cx="14" cy="25" r="3" fill="#97E07E"/>',
 "carrot": '<path d="M32,60C20,46 18,26 24,22C29,18 36,18 40,22C46,26 44,46 32,60Z" fill="#FF9A2E"/><path d="M40,22C46,26 44,46 32,60C36,46 38,32 34,20C36,20 38,20.500 40,22Z" fill="#E57A12"/><path d="M32,20C24,14 22,8 24,4C30,6 32,12 32,20ZM32,20C32,10 34,4 40,2C42,10 38,16 32,20Z" fill="#54AE38"/><path d="M25,32h6M27,42h5" stroke="#E57A12" stroke-width="2.600" stroke-linecap="round"/>',
 "apple": '<path d="M32,20C24,12 8,16 8,34C8,48 18,58 26,58C29,58 30,56.500 32,56.500S35,58 38,58C46,58 56,48 56,34C56,16 40,12 32,20Z" fill="#FF5E57"/><path d="M48,17C54,20 56,27 56,34C56,48 46,58 38,58C35,58 34,56.500 32,56.500C30,56.500 29,58 26,58C24,58 22,57 20,56C44,56 52,36 48,17Z" fill="#D93E3C"/><path d="M32,20C32,13 33,9 36,6" stroke="#7A4B2A" stroke-width="4" stroke-linecap="round" fill="none"/><path d="M36,13C40,6 48,5 53,7C50,14 43,16 36,13Z" fill="#6CC644"/><ellipse cx="18" cy="28" rx="4.500" ry="7" transform="rotate(24 18 28)" fill="#FFA29C"/>',
 "milk": '<path d="M20,22L26,12H38L44,22V54a4,4 0 0 1 -4,4H24a4,4 0 0 1 -4,-4Z" fill="#fff"/><path d="M36,12H38L44,22V54a4,4 0 0 1 -4,4H32C38,46 38,28 36,12Z" fill="#DDE6F2"/><rect x="25" y="5" width="14" height="8" rx="3" fill="#56A8F5"/><path d="M20,32H44V46H20Z" fill="#56A8F5"/><path d="M37,32H44V46H36Z" fill="#3486D6"/><circle cx="30" cy="39" r="4" fill="#fff"/>',
 "water": '<path d="M32,6C32,6 12,28 12,41A20,19 0 0 0 52,41C52,28 32,6 32,6Z" fill="#4DB8F0"/><path d="M40,16C46,24 52,34 52,41A20,19 0 0 1 22,56C44,54 46,34 40,16Z" fill="#2A93CF"/><ellipse cx="22" cy="40" rx="4" ry="7" transform="rotate(12 22 40)" fill="#B9E7FF"/>',
 "fish": '<path d="M6,32C16,16 38,16 46,30L58,20C57,28 57,36 58,44L46,34C38,48 16,48 6,32Z" fill="#6FB7F2"/><path d="M46,34C38,48 16,48 6,32C22,40 38,38 46,30L58,20C57,28 57,36 58,44Z" fill="#3F8FD6"/><circle cx="17" cy="29" r="3.400" fill="#2B2145"/><path d="M27,24C31,29 31,36 27,41" stroke="#CDE8FF" stroke-width="3" stroke-linecap="round" fill="none"/>',
 "tomato": '<circle cx="32" cy="36" r="22" fill="#FF6B57"/><path d="M47,20A22,22 0 0 1 16,51A25,25 0 0 0 47,20Z" fill="#DB4433"/><path d="M32,10l4,8 10,-2 -6,8 5,7 -10,-2 -3,7 -3,-7 -10,2 5,-7 -6,-8 10,2Z" fill="#54AE38"/>',
 "potato": '<path d="M8,38C4,22 26,8 42,12C58,16 62,34 52,46C40,58 12,56 8,38Z" fill="#E98A4B"/><path d="M50,16C60,24 60,38 52,46C42,56 22,56 13,48C38,52 54,36 50,16Z" fill="#C76729"/><path d="M18,34h5M30,24h5M34,40h5" stroke="#B4561D" stroke-width="3" stroke-linecap="round"/>',
}
FOOD["sun"] = "".join(f'<path transform="rotate({i*45} 32 32)" d="M27,14L32,3L37,14Z" fill="#FF9A2E"/>' for i in range(8)) + '<circle cx="32" cy="32" r="17" fill="#FFCE4A"/><path d="M44,20A17,17 0 0 1 20,44A20,20 0 0 0 44,20Z" fill="#FBB12C"/>'
FOOD["ball"] = '<circle cx="32" cy="32" r="24" fill="#FF8A3D"/><path d="M49,15A24,24 0 0 1 15,49A28,28 0 0 0 49,15Z" fill="#DB6A20"/><path d="M9,26C24,30 40,30 55,26M32,8C26,24 26,40 32,56" stroke="#7A3510" stroke-width="3.400" fill="none"/>'
FOOD["star"] = '<path d="M32,5L40,23L59,25L45,38L49,57L32,47L15,57L19,38L5,25L24,23Z" fill="#FFCE3D" stroke="#FFCE3D" stroke-width="4" stroke-linejoin="round"/><path d="M32,5L40,23L59,25L45,38L49,57L32,47C44,36 42,20 32,5Z" fill="#F5AE1A"/>'


def tint(body, color):
    return re.sub(r'(fill|stroke)="#[0-9A-Fa-f]+"', rf'\1="{color}"', body)


def sticker(body):
    edge = re.sub(r'stroke-width="[\d.]+"', 'stroke-width="12"', re.sub(r'stroke="#[0-9A-Fa-f]+"', 'stroke="#fff"', body))
    edge = re.sub(r'fill="#[0-9A-Fa-f]+"(?! stroke)', 'fill="#fff" stroke="#fff" stroke-width="9" stroke-linejoin="round"', edge)
    return f'<g transform="translate(0,3)">{edge.replace("#fff", "#E9C9C4")}</g>{edge}{body}'


def rest(css, seconds=9):
    """Loops end after a while: a drawing that never stops keeps the phone redrawing, which costs taps, heat and battery.
    Back-and-forth moves get an even number, so they end where they began. It plays again when the page is opened."""
    def turns(m):
        n = seconds / float(m[1])
        return m[0].replace("infinite", str(max(2, round(n / 2) * 2) if m[2] else max(1, round(n))))
    return re.sub(r"(\d*\.?\d+)s [^;{}]*?infinite( alternate)?", turns, css)


def doc(w, h, body, box=None):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{box or f"0 0 {w} {h}"}">{body}</svg>'


def sprig(level):
    """Plant in a pot, level 0 (seed) to 5 (flower)."""
    h = 8 + 8 * level
    leaves = "".join(f'<path d="M0,{-8-i*10}C{12*s},{-10-i*10} {18*s},{-19-i*10} {17*s},{-24-i*10}C{6*s},{-23-i*10} 0,{-16-i*10} 0,{-8-i*10}Z" fill="{"#7BD05A" if s > 0 else "#54AE38"}"/>'
                     for i, s in enumerate((1, -1, 1, -1)) if i < level)
    top = (f'<g transform="translate(0,{-h-4})">' + "".join(f'<circle cx="{x}" cy="{y}" r="6" fill="#FF9DB7"/>' for x, y in ((0, -7), (7, -1), (4, 7), (-4, 7), (-7, -1))) + '<circle r="5" fill="#FFC23D"/></g>'
           if level >= 5 else f'<circle cx="0" cy="{-h}" r="{6 if level else 0}" fill="#A5E06F"/>')
    soil = '<ellipse cx="0" cy="2" rx="17" ry="4" fill="#8A5A3B"/>' if not level else ""
    return doc(96, 76, (f'<path d="M0,2V{-h}" stroke="#3E9A3A" stroke-width="5" stroke-linecap="round"/>' if level else "") + leaves + top + soil, "-48 -70 96 76")


def pot(a, b):
    return doc(60, 40, f'<rect x="5" y="2" width="50" height="12" rx="5" fill="{a}"/><path d="M9,14H51L46,38H14Z" fill="{a}"/><path d="M38,14H51L46,38H34Z" fill="{b}"/><path d="M40,2H50a5,5 0 0 1 5,5V9a5,5 0 0 1 -5,5H38Z" fill="{b}"/>')


def flower(stage):
    """The garden's big plant: 0 seed, 1 sprout, 2 bud, 3 bloom."""
    soil = '<ellipse cx="0" cy="3" rx="28" ry="7" fill="#8A5A3B"/>'
    leaf = '<path d="M0,-22C24,-22 40,-40 42,-54C20,-56 2,-42 0,-22Z" fill="#7BD05A"/>'
    leaf2 = '<path d="M0,-42C-24,-42 -40,-60 -42,-74C-20,-76 -2,-62 0,-42Z" fill="#54AE38"/>'
    stem = lambda h: f'<path d="M0,0C-3,-{h*.33:.0f} 5,-{h*.6:.0f} 0,-{h}" stroke="#2F8F45" stroke-width="8" stroke-linecap="round" fill="none"/>'
    if stage == 0:
        b = '<path d="M-7,-3C-7,-12 7,-12 7,-3Z" fill="#C98B52"/>'
    elif stage == 1:
        b = stem(34) + '<path d="M0,-32C18,-32 30,-44 31,-55C14,-56 1,-47 0,-32Z" fill="#7BD05A"/><path d="M0,-32C-18,-32 -30,-44 -31,-55C-14,-56 -1,-47 0,-32Z" fill="#54AE38"/>'
    elif stage == 2:
        b = stem(92) + leaf + leaf2 + '<path d="M-13,-96C-16,-116 -6,-128 0,-132C6,-128 16,-116 13,-96C8,-88 -8,-88 -13,-96Z" fill="#FF8FB1"/><path d="M0,-132C6,-128 16,-116 13,-96C10,-91 4,-89 0,-89C8,-104 6,-120 0,-132Z" fill="#E8628B"/><path d="M-14,-97C-8,-104 8,-104 14,-97C8,-86 -8,-86 -14,-97Z" fill="#54AE38"/>'
    else:
        petals = "".join(f'<ellipse transform="rotate({i*45}) translate(0,-21)" rx="11" ry="16" fill="{"#FF8FB1" if i % 2 else "#FFA9C4"}"/>' for i in range(8))
        b = stem(92) + leaf + leaf2 + f'<g transform="translate(0,-104)"><g class="f">{petals}</g><circle r="13" fill="#FFC23D"/><path d="M9,-9A13,13 0 0 1 -9,9A15,15 0 0 0 9,-9Z" fill="#F0A21C"/></g>'
    return doc(120, 160, f'<style>.f{{animation:t 14s linear infinite}}@keyframes t{{to{{transform:rotate(360deg)}}}}{STILL}</style>' + soil + b, "-60 -148 120 160")


def bowl(level):
    """Doudou's bowl: 4 full, 0 empty."""
    y = 34 - level * 6
    kibble = "" if not level else (f'<path d="M22,30C30,{y} 52,{y+4} 58,{y}C70,{y-8} 88,{y-4} 96,{y+3}C110,{y+1} 124,{y+7} 128,30C110,42 40,42 22,30Z" fill="#B8703A"/><g fill="#D9945A">'
             + "".join(f'<circle cx="{x}" cy="{y+d+6}" r="7"/>' for x, d in ((48, 4), (72, 0), (98, 4))) + '</g>')
    return doc(150, 92, f'<g transform="translate(0,6)"><ellipse cx="75" cy="78" rx="68" ry="7" fill="#1E1B4B" opacity=".14"/><ellipse cx="75" cy="26" rx="58" ry="15" fill="#5A2C1C"/>{kibble}'
               '<path d="M17,26C30,46 120,46 133,26L144,70a8,8 0 0 1 -8,9H14a8,8 0 0 1 -8,-9Z" fill="#E4573B"/><path d="M133,26L144,70a8,8 0 0 1 -8,9H100C122,66 128,46 126,32Z" fill="#BF3F28"/>'
               '<path d="M58,54a6,6 0 1 1 5,-9H87a6,6 0 1 1 5,9 6,6 0 1 1 -5,9H63a6,6 0 1 1 -5,-9Z" fill="#fff"/></g>')


W, HGT = 640, 380      # scenes repeat sideways every 640 px and stand on their lower edge


def wave(y, amp, n, color, phase=0.0, base=HGT):
    import math
    pts = [(x, y + amp * math.sin(2 * math.pi * n * x / W + phase)) for x in range(0, W + 1, 16)]
    return f'<path d="M0,{base}L' + "L".join(f"{x},{b:.1f}" for x, b in pts) + f'L{W},{base}Z" fill="{color}"/>'


def cloud(x, y, s=1):
    return f'<path transform="translate({x},{y}) scale({s})" d="M8,0c0,-13 18,-17 24,-7c6,-12 28,-8 27,6c11,0 11,15 0,15H16c-13,0 -16,-12 -8,-14Z" fill="#fff"/>'


def scenes():
    grass = "".join(f'<path d="M{x},{y}l-3,-9M{x},{y}v-12M{x},{y}l3,-9" stroke="#2F9A55" stroke-width="3" stroke-linecap="round"/>' for x, y in ((30, 356), (120, 368), (215, 362), (330, 370), (440, 358), (560, 368)))
    yield "light", '<rect width="640" height="380" fill="#C9F0E6"/><circle cx="470" cy="140" r="34" fill="#FFF3B8"/>' + cloud(40, 130) + cloud(150, 150, .6) + cloud(545, 118, .9) + wave(262, 24, 2, "#9FDEAE") + wave(292, 14, 2, "#74CB8B", 1.4) + wave(326, 6, 1, "#4DB56E") + grass
    beams = "".join(f'<path d="M{x},0L{x-90},330H{x+90}L{x+30},0Z" fill="#2A2359"/>' for x in (100, 305, 510))
    rack = '<g fill="#3B3270"><rect x="16" y="244" width="54" height="8" rx="4"/><circle cx="28" cy="234" r="12"/><circle cx="56" cy="236" r="10"/><rect x="18" y="252" width="6" height="78"/><rect x="62" y="252" width="6" height="78"/><rect x="560" y="262" width="50" height="8" rx="4"/><rect x="566" y="238" width="12" height="24" rx="4"/><rect x="582" y="242" width="22" height="20" rx="6"/><rect x="564" y="270" width="6" height="60"/><rect x="602" y="270" width="6" height="60"/></g>'
    yield "power", f'<rect width="640" height="380" fill="#15112F"/>{beams}{rack}<rect y="326" width="640" height="54" fill="#211B47"/><path d="M0,326H640" stroke="#4A3F94" stroke-width="4"/><ellipse cx="320" cy="356" rx="150" ry="16" fill="#3A3078"/>'
    checks = "".join(f'<rect x="{x}" y="110" width="20" height="270" fill="#BFE0FB" opacity=".55"/>' for x in range(0, 640, 40)) + "".join(f'<rect y="{y}" width="640" height="20" fill="#BFE0FB" opacity=".55"/>' for y in range(120, 380, 40))
    scallop = '<path d="M0,0H640V104' + "".join(f"q-20,16 -40,0" for _ in range(16)) + 'Z" fill="#fff"/>'
    yield "balance", f'<rect width="640" height="380" fill="#F3FAFF"/>{checks}{scallop}'
    yield "nourish", '<rect width="640" height="380" fill="#FFD9A0"/><circle cx="320" cy="250" r="150" fill="#FFE7BE"/><circle cx="320" cy="250" r="112" fill="#FFF1D4"/>' + wave(306, 16, 2, "#F2A66B") + wave(330, 8, 1, "#E08A4F", 1) + '<rect y="356" width="640" height="24" fill="#8A4B2A"/><rect y="356" width="640" height="7" fill="#A8623B"/>'
    yield "kids", '<rect width="640" height="380" fill="#FFD9DF"/>' + "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="#FFC4CE"/>' for i, y in enumerate(range(20, 380, 40)) for x in range(20 + i % 2 * 20, 640, 40))
    fence = "".join(f'<path d="M{x},214l11,-13 11,13V310h-22Z" fill="#fff"/><path d="M{x+14},205l8,9V310h-8Z" fill="#E4E9EE"/>' for x in range(5, 640, 32))
    yield "dog", '<rect width="640" height="380" fill="#CDEBF5"/>' + cloud(60, 120) + cloud(420, 100, .9) + wave(226, 14, 2, "#A9D99A") + fence + '<rect y="236" width="640" height="10" fill="#fff"/><rect y="274" width="640" height="10" fill="#fff"/>' + wave(296, 6, 1, "#7FC47A")


HOUSE = ('<path d="M12,70L74,16L136,70V200H12Z" fill="#E8894A"/><path d="M98,37L136,70V200H98Z" fill="#C96A2E"/><path d="M0,76L74,10L148,76L138,86L74,30L10,86Z" fill="#8C3F2A"/>'
         '<path d="M44,200V136a30,30 0 0 1 60,0V200Z" fill="#5A2C1C"/><circle cx="74" cy="78" r="13" fill="#FFF3DF"/><path d="M68,82a4,4 0 1 1 3,-6h6a4,4 0 1 1 3,6 4,4 0 1 1 -3,5h-6a4,4 0 1 1 -3,-5Z" fill="#C97B3A"/>')
PAW = '<g fill="#000"><ellipse cx="17" cy="23" rx="9" ry="7.500"/><ellipse cx="6.500" cy="15" rx="3.800" ry="4.800"/><ellipse cx="13" cy="8" rx="3.800" ry="5"/><ellipse cx="21" cy="8" rx="3.800" ry="5"/><ellipse cx="27.500" cy="15" rx="3.800" ry="4.800"/></g>'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.svg"):
        f.unlink()
    save = lambda name, text: (OUT / f"{name}.svg").write_text(rest(text), encoding="utf-8")
    for key, who in KEYS.items():
        for pose in POSES:
            css = BASE + (TRAIN[key] if pose == "train" else ACT[pose]) + SHADE + STILL
            svg = mascot(who, pose, 240, anim="a", label=False).replace(' aria-hidden="true"', "", 1)
            save(f"{key}_{pose}", re.sub(r"(<svg[^>]*>)", lambda m: m.group(1) + f"<style>{css}</style>", svg, count=1))
        top = {"light": "38 16 164 164", "power": "24 44 192 192", "balance": "36 40 168 168", "nourish": "40 30 160 160", "kids": "44 34 152 152", "dog": "42 40 156 156"}[key]
        save(f"{key}_face", mascot(who, "wave", 120, label=False, crop=top).replace(' aria-hidden="true"', "", 1))
    for name, body in FOOD.items():
        save("food_" + name, doc(64, 64, body))
        save("ghost_" + name, doc(64, 64, tint(body, "#7F8AA3")))
        save("sticker_" + name, doc(80, 82, sticker(body), "-8 -8 80 82"))
    for i in range(6): save(f"sprig_{i}", sprig(i))
    for i, (a, b) in enumerate((("#F0A04B", "#D07F28"), ("#6CB8F0", "#4695D0"), ("#B79BF2", "#9376D6"))): save(f"pot_{i}", pot(a, b))
    for i in range(4): save(f"flower_{i}", flower(i))
    for i in range(5): save(f"bowl_{i}", bowl(i))
    for key, body in scenes(): save(f"scene_{key}", doc(W, HGT, body))
    save("house", doc(148, 200, HOUSE)); save("paw", doc(34, 34, PAW))
    print(len(list(OUT.glob("*.svg"))), "files", sum(f.stat().st_size for f in OUT.glob("*.svg")) // 1024, "KB")


if __name__ == "__main__":
    main()
