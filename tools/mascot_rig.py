"""Original mascot family, drawn as one rig: same eyes, mitten hands and shoes; own silhouette, prop and temper. 240 x 240."""
import itertools, math
_n = itertools.count(1)
INK = "#2B2145"

C = {
 "yaya":  dict(zh="芽芽", limb="#2FA36A", hand="#5BCB8B", shoe="#F4B740", sole="#D8942A", S=(47, 14), H=(20, 48), face=(0, 2), eye=17),
 "lili":  dict(zh="力力", limb="#4B3AC9", hand="#8B7BFA", shoe="#FF8A3D", sole="#DB6A20", S=(36, 30), H=(18, 40), face=(0, 4), eye=15),
 "wanwan":dict(zh="碗碗", limb="#2377CC", hand="#6DB9FF", shoe="#FFD25E", sole="#DDA92F", S=(54, 14), H=(18, 48), face=(0, 14), eye=17),
 "nuan":  dict(zh="暖暖", limb="#E27A17", hand="#FFC23D", shoe="#D9533A", sole="#B23C26", S=(37, 26), H=(16, 42), face=(0, -4), eye=16),
 "taotao":dict(zh="桃桃", limb="#E0668A", hand="#FFA9BF", shoe="#59B8E8", sole="#3492C2", S=(46, 12), H=(18, 46), face=(0, 4), eye=17),
 "doudou":dict(zh="豆豆", limb="#F3DDBD", hand="#FFF6E6", shoe="#FFF6E6", sole="#E7CBA2", S=(24, 40), H=(15, 62), face=(0, -14), eye=19),
}

def _clip(shape, inner):
    k = f"k{next(_n)}"
    return f'<clipPath id="{k}">{shape}</clipPath><g clip-path="url(#{k})">{inner}</g>'

def body(n, anim=""):
    if n == "yaya":
        p = "M0,-52C38,-52 57,-20 57,12C57,44 34,57 0,57C-34,57 -57,44 -57,12C-57,-20 -38,-52 0,-52Z"
        leaf = lambda s, r, sc: (f'<g transform="translate(0,-50) rotate({r}) scale({s*sc},{sc})"><path d="M0,2C-4,-22 8,-44 38,-46C44,-20 28,0 0,2Z" fill="#8ADB4F"/>'
                                 '<path d="M0,2C12,-14 24,-30 38,-46C44,-20 28,0 0,2Z" fill="#5DBB33"/><path d="M4,-4C13,-15 21,-25 29,-35" stroke="#D6F7A8" stroke-width="3" stroke-linecap="round" fill="none"/></g>')
        return (f'<g class="{anim and "lf"}" style="transform-origin:0px -50px">' + leaf(1, 0, 1) + leaf(-1, 4, .82) + '</g>'
                f'<path d="{p}" fill="#5BCB8B"/>' + _clip(f'<path d="{p}"/>', '<path d="M62,-30C52,30 20,52 -50,46L-20,70H70Z" fill="#3DB475"/><ellipse cx="0" cy="40" rx="34" ry="24" fill="#B9F2CC"/>'
                '<ellipse cx="-30" cy="-24" rx="15" ry="9" transform="rotate(-42 -30 -24)" fill="#A5EEC0"/><circle cx="-43" cy="-5" r="4" fill="#A5EEC0"/>'))
    if n == "lili":
        def plate(s):
            return (f'<rect x="{-84 if s<0 else 66}" y="-22" width="18" height="50" rx="8" fill="#3D2DB0"/>'
                    f'<rect x="{-72 if s<0 else 44}" y="-40" width="28" height="86" rx="12" fill="#6F5CF2"/><rect x="{-72 if s<0 else 60}" y="-40" width="12" height="86" rx="6" fill="{"#8F80FF" if s<0 else "#5443D6"}"/>'
                    f'<circle cx="{-55 if s<0 else 55}" cy="3" r="5" fill="#4B3AC9"/>')
        p = '<rect x="-46" y="-42" width="92" height="90" rx="34"/>'
        return (plate(-1) + plate(1) + '<rect x="-46" y="-42" width="92" height="90" rx="34" fill="#F1EEFF"/>' +
                _clip(p, '<path d="M50,-20C44,30 10,44 -40,40L-20,60H60Z" fill="#D6CEFF"/><path d="M-50,-42H50V-20C20,-28 -20,-28 -50,-20Z" fill="#FF8A3D"/><path d="M-50,-25C-20,-33 20,-33 50,-25V-20C20,-28 -20,-28 -50,-20Z" fill="#DB6A20"/>') +
                f'<g class="{anim and "lf"}" style="transform-origin:38px -28px"><path d="M38,-32C54,-44 62,-40 70,-48C70,-36 60,-26 40,-24Z" fill="#FF8A3D"/><path d="M40,-28C54,-30 62,-22 72,-24C66,-14 52,-14 40,-22Z" fill="#DB6A20"/></g>'
                '<path d="M4,-58L-13,-32H-2L-7,-14L13,-39H2L9,-58Z" fill="#FFD84A"/><path d="M9,-58L2,-39H13L-7,-14L4,-36H-4Z" fill="#F5B21E"/>')
    if n == "wanwan":
        p = "M-66,-16C-66,34 -40,56 0,56C40,56 66,34 66,-16Z"
        return ('<path d="M-54,-18C-60,-38 -42,-50 -30,-44C-26,-62 0,-68 8,-52C24,-64 46,-54 42,-40C58,-42 60,-26 54,-18Z" fill="#FFFDF6"/>'
                '<path d="M8,-52C24,-64 46,-54 42,-40C58,-42 60,-26 54,-18H20C34,-28 24,-46 8,-52Z" fill="#EFE7D4"/>'
                '<g><path d="M-46,-26C-62,-44 -56,-62 -40,-66C-26,-54 -28,-36 -36,-24Z" fill="#7BD05A"/><path d="M-46,-26C-46,-42 -44,-54 -40,-66C-26,-54 -28,-36 -36,-24Z" fill="#54AE38"/></g>'
                '<ellipse cx="-8" cy="-45" rx="15" ry="11" fill="#fff"/><ellipse cx="-7" cy="-45" rx="8" ry="6.5" fill="#FFB42E"/>'
                '<circle cx="31" cy="-44" r="13" fill="#FF6B57"/><path d="M42,-50A13,13 0 0 1 24,-33A14,14 0 0 0 42,-50Z" fill="#DE4637"/><path d="M31,-57l3,5 6,-1 -5,4 1,5 -5,-3 -5,3 1,-5 -5,-4 6,1Z" fill="#54AE38"/>'
                f'<path d="{p}" fill="#4DA6F7"/>' + _clip(f'<path d="{p}"/>', '<path d="M70,-20C62,30 24,48 -46,42L-20,70H80Z" fill="#2E86DC"/><path d="M-70,38q10,-9 20,0t20,0 20,0 20,0 20,0 20,0 20,0V70H-70Z" fill="#CFE9FF"/><ellipse cx="-44" cy="8" rx="6" ry="14" transform="rotate(12 -44 8)" fill="#9BD1FF"/>') +
                '<rect x="-73" y="-27" width="146" height="17" rx="8.5" fill="#E8F5FF"/><path d="M20,-27H64.5a8.5,8.5 0 0 1 0,17H-10C10,-12 20,-18 20,-27Z" fill="#BFE0FB"/><rect x="-22" y="52" width="44" height="9" rx="4.5" fill="#2377CC"/>')
    if n == "nuan":
        rays = "".join(f'<g transform="rotate({i*30})"><path d="M-13,-44C-12,-62 -5,-{76 if i%2==0 else 66} 0,-{78 if i%2==0 else 68}C5,-{76 if i%2==0 else 66} 12,-62 13,-44Z" fill="{"#FF9A2E" if i%2==0 else "#FFB347"}"/></g>' for i in range(12))
        return (f'<g transform="translate(0,-6)"><g class="{anim and "ry"}">{rays}</g></g><g transform="translate(0,-6)"><circle r="50" fill="#FFCE4A"/>' + _clip('<circle r="50"/>', '<path d="M54,-24C46,24 10,42 -44,30L-20,60H60Z" fill="#FBB12C"/><ellipse cx="-24" cy="-28" rx="14" ry="8" transform="rotate(-40 -24 -28)" fill="#FFEDB0"/>') + '</g>'
                '<path d="M-41,24C-18,40 18,40 41,24C46,30 45,39 39,43C16,55 -16,55 -39,43C-45,39 -46,30 -41,24Z" fill="#E4573B"/><path d="M-10,51C10,52 28,49 39,43C45,39 46,30 41,24C34,36 14,46 -10,51Z" fill="#BF3F28"/>'
                f'<g class="{anim and "lf"}" style="transform-origin:30px 42px"><path d="M20,42L40,40L46,72L24,76Z" fill="#E4573B"/><path d="M25,60L43,57L44.500,64L26.500,67Z" fill="#FFD9A0"/></g><path d="M-30,33l7,8M-14,38l5,9M4,39l3,9" stroke="#FFD9A0" stroke-width="3.500" stroke-linecap="round"/>')
    if n == "taotao":
        p = "M2,-44C22,-60 58,-46 58,-6C58,32 28,52 0,60C-28,52 -58,32 -58,-6C-58,-46 -20,-60 2,-44Z"
        return ('<path d="M2,-44C0,-54 -4,-60 -11,-64" stroke="#8A5A3B" stroke-width="7" stroke-linecap="round" fill="none"/>'
                f'<g class="{anim and "lf"}" style="transform-origin:2px -48px"><path d="M2,-48C6,-72 30,-80 50,-70C44,-50 24,-40 2,-48Z" fill="#8ADB6A"/><path d="M2,-48C20,-52 36,-60 50,-70C44,-50 24,-40 2,-48Z" fill="#5DBB45"/></g>'
                f'<path d="{p}" fill="#FFA0B7"/>' + _clip(f'<path d="{p}"/>', '<path d="M62,-20C52,24 20,44 -50,34L-20,70H70Z" fill="#F57C9C"/><path d="M2,-46C16,-34 16,-22 8,-12" stroke="#E86A8C" stroke-width="5" stroke-linecap="round" fill="none"/><ellipse cx="-32" cy="-22" rx="14" ry="9" transform="rotate(-44 -32 -22)" fill="#FFD6E0"/><circle cx="-44" cy="-2" r="4" fill="#FFD6E0"/>') +
                '<path d="M37,-37l4,8 9,1 -7,6 2,9 -8,-4 -8,4 2,-9 -7,-6 9,-1Z" fill="#FFE066"/>')
    # doudou
    tail = f'<g class="{anim and "tl"}" style="transform-origin:24px 52px"><path d="M24,52C44,52 54,38 50,22" stroke="#E6A25C" stroke-width="13" stroke-linecap="round" fill="none"/></g>'
    torso = "M-27,24C-32,48 -30,68 -20,72H20C30,68 32,48 27,24Z"
    head = "M0,-62C36,-62 53,-42 53,-14C53,16 32,28 0,28C-32,28 -53,16 -53,-14C-53,-42 -36,-62 0,-62Z"
    ear = lambda s: (f'<g class="{anim and ("el" if s<0 else "er")}" style="transform-origin:{s*36}px -46px"><path transform="scale({s},1)" d="M34,-50C56,-56 74,-34 72,-2C71,16 52,18 47,2C43,-12 44,-32 34,-50Z" fill="#DE8F47"/>'
                     f'<path transform="scale({s},1)" d="M56,-46C70,-34 74,-18 72,-2C71,16 52,18 47,2C62,4 64,-24 56,-46Z" fill="#BC6F2D"/></g>')
    return (tail + f'<path d="{torso}" fill="#FFF6E6"/>' + _clip(f'<path d="{torso}"/>', '<path d="M34,20C30,50 10,64 -20,66V80H40Z" fill="#EFD9B8"/><ellipse cx="0" cy="62" rx="15" ry="14" fill="#fff"/>') +
            f'<path d="{head}" fill="#FFF6E6"/>' + _clip(f'<path d="{head}"/>', '<path d="M58,-30C50,8 20,20 -44,12L-20,40H60Z" fill="#F3E0C2"/><path d="M4,-34C10,-54 44,-48 42,-18C40,4 12,2 6,-10C3,-18 2,-26 4,-34Z" fill="#F0BE85"/><ellipse cx="-26" cy="-44" rx="12" ry="6" transform="rotate(-28 -26 -44)" fill="#fff"/>') + ear(-1) + ear(1) +
            '<path d="M-7,-60C-8,-70 -2,-74 2,-72C0,-68 4,-68 8,-70C9,-64 6,-60 4,-59Z" fill="#DE8F47"/>'
            '<path d="M-31,25C-12,36 12,36 31,25" stroke="#2F9E6E" stroke-width="10" stroke-linecap="round" fill="none"/><path d="M4,34C14,33 24,30 31,25" stroke="#23805A" stroke-width="10" stroke-linecap="round" fill="none"/>'
            '<g transform="translate(0,43) rotate(-14)"><path d="M-10,0C-10,-9 0,-8 1,-5C6,-10 13,-5 11,2C9,9 -9,10 -10,0Z" fill="#C97B3A"/><path d="M-5,-1C-2,2 3,2 6,-1" stroke="#8E4F1E" stroke-width="2.200" stroke-linecap="round" fill="none"/></g>')

def face(n, eyes="open", mouth="smile", look=(0, 0)):
    c = C[n]; fx, fy = c["face"]; e = c["eye"]; lx, ly = look
    dog = n == "doudou"
    out = [f'<g transform="translate({fx},{fy})">']
    blush = {"yaya": "#FF9FA0", "lili": "#FFA6B8", "wanwan": "#FF9DB0", "nuan": "#FF8A5C", "taotao": "#F0577E", "doudou": "#FFB3A0"}[n]
    ch = 9 if not dog else 10
    for s in (-1, 1): out.append(f'<ellipse cx="{s*(e+13)}" cy="{ch}" rx="7.500" ry="4.800" fill="{blush}" opacity=".85"/>')
    def dot(x, r=1.0, ly2=0):
        return (f'<ellipse cx="{x+lx}" cy="{ly}" rx="{7*r}" ry="{9.5*r}" fill="{INK}"/><circle cx="{x+lx-2.2*r}" cy="{ly-3.8*r}" r="{3*r}" fill="#fff"/><circle cx="{x+lx+2.4*r}" cy="{ly+4*r}" r="{1.6*r}" fill="#fff" opacity=".9"/>')
    arc = lambda x, d: f'<path d="M{x-7.5},{2 if d>0 else -1}Q{x},{-10*d if d>0 else 8} {x+7.5},{2 if d>0 else -1}" stroke="{INK}" stroke-width="4.600" stroke-linecap="round" fill="none"/>'
    g = {"open": dot(-e)+dot(e), "wide": dot(-e, 1.16)+dot(e, 1.16), "happy": arc(-e, 1)+arc(e, 1), "shut": arc(-e, -1)+arc(e, -1), "wink": dot(-e)+arc(e, 1),
         "soft": dot(-e, .95)+dot(e, .95), "fierce": dot(-e)+dot(e)}[eyes]
    out.append(f'<g class="ey">{g}</g>')
    if eyes == "soft": out.append(f'<path d="M{-e-7},-12L{-e+6},-16M{e+7},-12L{e-6},-16" stroke="{INK}" stroke-width="3.600" stroke-linecap="round"/>')
    if eyes == "fierce": out.append(f'<path d="M{-e-7},-17L{-e+7},-12M{e+7},-17L{e-7},-12" stroke="{INK}" stroke-width="4.400" stroke-linecap="round"/>')
    if eyes == "wide": out.append(f'<path d="M{-e-6},-17Q{-e},-21 {-e+6},-17M{e-6},-17Q{e},-21 {e+6},-17" stroke="{INK}" stroke-width="3.200" stroke-linecap="round" fill="none"/>')
    my = 11 if not dog else 17
    if dog:
        out.append(f'<ellipse cx="0" cy="14" rx="15" ry="11" fill="#fff"/><path d="M-7,6C-7,2 7,2 7,6C7,11 2,13 0,13C-2,13 -7,11 -7,6Z" fill="{INK}"/><ellipse cx="-2" cy="5.500" rx="2.200" ry="1.300" fill="#fff" opacity=".7"/>')
    st = f'stroke="{INK}" stroke-width="3.800" stroke-linecap="round" stroke-linejoin="round" fill="none"'
    m = {"smile": f'<path d="M-7,{my}Q0,{my+8} 7,{my}" {st}/>',
         "open": f'<path d="M-10,{my-1}H10Q9,{my+14} 0,{my+14}Q-9,{my+14} -10,{my-1}Z" fill="#8E2440"/><path d="M-6,{my+9}Q0,{my+4} 6,{my+9}Q4,{my+14} 0,{my+14}Q-4,{my+14} -6,{my+9}Z" fill="#FF7E8B"/><path d="M-8,{my-1}H8V{my+1}Q0,{my+4} -8,{my+1}Z" fill="#fff"/>',
         "o": f'<ellipse cx="0" cy="{my+4}" rx="6" ry="7" fill="#8E2440"/><ellipse cx="0" cy="{my+8}" rx="4" ry="3" fill="#FF7E8B"/>',
         "chew": f'<path d="M-8,{my+3}Q-3,{my-1} 0,{my+3}T8,{my+3}" {st}/><circle cx="{e+9}" cy="{my-2}" r="7" fill="{blush}"/>',
         "small": f'<path d="M-4,{my+2}Q0,{my+5} 4,{my+2}" {st}/>', "grit": f'<rect x="-10" y="{my-1}" width="20" height="10" rx="4.500" fill="#fff" stroke="{INK}" stroke-width="3"/><path d="M-3.500,{my}V{my+8}M3.500,{my}V{my+8}" stroke="{INK}" stroke-width="2"/>',
         "sip": f'<ellipse cx="0" cy="{my+3}" rx="3.600" ry="3.200" fill="{INK}"/>'}[mouth]
    out.append(m + "</g>")
    return "".join(out)

# ---- props -------------------------------------------------------------
def p_bowl(x, y): return (f'<g transform="translate({x},{y})"><path d="M-19,-2C-16,-12 16,-12 19,-2Z" fill="#7BD05A"/><circle cx="-7" cy="-7" r="5" fill="#FF6B57"/><circle cx="6" cy="-8" r="5.500" fill="#FFD25E"/><path d="M-24,-3H24C23,12 12,18 0,18C-12,18 -23,12 -24,-3Z" fill="#fff"/><path d="M24,-3C23,12 12,18 0,18C-4,18 -8,17.300 -11,16C8,16 16,8 17,-3Z" fill="#DCE3F0"/></g>')
def p_spoon(x, y, r=0): return f'<g transform="translate({x},{y}) rotate({r})"><path d="M0,6V-20" stroke="#C9D1E0" stroke-width="5" stroke-linecap="round"/><ellipse cx="0" cy="-28" rx="8" ry="10" fill="#E9EDF5"/><ellipse cx="0" cy="-30" rx="6" ry="6" fill="#FFB42E"/></g>'
def p_cup(x, y): return f'<g transform="translate({x},{y})"><path d="M2,-16L8,-40L18,-44" stroke="#FF6B57" stroke-width="4.500" stroke-linecap="round" stroke-linejoin="round" fill="none"/><path d="M-14,-18H14L11,16Q0,20 -11,16Z" fill="#DDF3FF"/><path d="M-12.600,-4H12.600L11,16Q0,20 -11,16Z" fill="#56BDF2"/><path d="M4,-4H12.600L11,16Q7,18 2,18.400Z" fill="#2F9ED8"/><rect x="-16" y="-21" width="32" height="6" rx="3" fill="#fff"/></g>'
def p_glass(x, y, r=0): return f'<g transform="translate({x},{y}) rotate({r})"><path d="M0,14V36" stroke="#6B4FE0" stroke-width="9" stroke-linecap="round"/><circle r="19" fill="#BFE8FF" opacity=".75"/><circle r="19" fill="none" stroke="#FFC23D" stroke-width="6.500"/><path d="M-10,-4A11,11 0 0 1 -2,-11" stroke="#fff" stroke-width="4" stroke-linecap="round" fill="none"/></g>'
def p_bar(y): return "".join([f'<g transform="translate(0,{y})"><rect x="-92" y="-4" width="184" height="8" rx="4" fill="#B9C2D6"/><rect x="-92" y="1" width="184" height="3" rx="1.500" fill="#8C97B0"/>'] + [f'<rect x="{x}" y="{-h}" width="13" height="{2*h}" rx="5" fill="{c}"/><rect x="{x+7}" y="{-h}" width="6" height="{2*h}" rx="3" fill="{d}"/>' for x, h, c, d in ((-86, 28, "#FF8A3D", "#DB6A20"), (-71, 21, "#FFD25E", "#DDA92F"), (73, 28, "#FF8A3D", "#DB6A20"), (58, 21, "#FFD25E", "#DDA92F"))] + ["</g>"])
def p_heart(x, y, s=1): return f'<g transform="translate({x},{y}) scale({s})"><path d="M0,20C-34,-2 -22,-26 -8,-22C-3,-20 0,-15 0,-12C0,-15 3,-20 8,-22C22,-26 34,-2 0,20Z" fill="#FF6B81"/><path d="M8,-22C22,-26 34,-2 0,20C16,4 18,-10 8,-22Z" fill="#E0465F"/><ellipse cx="-11" cy="-11" rx="5" ry="3" transform="rotate(-40 -11 -11)" fill="#FFC2CB"/></g>'
def p_can(x, y): return f'<g transform="translate({x},{y})"><path d="M16,0L36,-16" stroke="#3E8FE0" stroke-width="8" stroke-linecap="round"/><path d="M30,-24L43,-11" stroke="#7CC0FF" stroke-width="7" stroke-linecap="round"/><path d="M-18,-12C-34,-12 -34,14 -18,12" stroke="#3E8FE0" stroke-width="6" fill="none"/><rect x="-19" y="-18" width="38" height="36" rx="9" fill="#7CC0FF"/><path d="M8,-18H10a9,9 0 0 1 9,9V9a9,9 0 0 1 -9,9H-8C4,14 8,4 8,-18Z" fill="#4F9FEA"/><path d="M44,-4v7M50,-9v7M38,1v7" stroke="#56BDF2" stroke-width="4" stroke-linecap="round"/></g>'
def p_ball(x, y, r=13): return f'<g transform="translate({x},{y})"><circle r="{r}" fill="#C7E94B"/><path d="M{r*.75},{-r*.66}A{r},{r} 0 0 1 {-r*.4},{r*.92}A{r*1.3},{r*1.3} 0 0 0 {r*.75},{-r*.66}Z" fill="#9CC425"/><path d="M{-r*.9},{-r*.4}Q0,0 {-r*.2},{r}" stroke="#fff" stroke-width="2.600" fill="none"/></g>'
def p_star(x, y, s, c): return f'<path transform="translate({x},{y}) scale({s})" d="M0,-10L3,-3.500L10,-3L4.600,1.600L6.300,8.500L0,4.800L-6.300,8.500L-4.600,1.600L-10,-3L-3,-3.500Z" fill="{c}"/>'
def confetti():
    bits = [(-92,-60,"#FF6B57",20),(-74,-96,"#FFD25E",-30),(-40,-112,"#56BDF2",50),(42,-114,"#FF8AB0",-20),(78,-94,"#8ADB4F",35),(96,-56,"#8F80FF",-50),(-104,-20,"#8ADB4F",70),(104,-14,"#FFD25E",15)]
    return '<g class="cf">' + "".join(f'<rect x="{x-4}" y="{y-7}" width="8" height="14" rx="3" transform="rotate({r} {x} {y})" fill="{c}"/>' for x, y, c, r in bits) + p_star(-60,-74,1,"#FFC23D") + p_star(66,-70,1.1,"#FFC23D") + "</g>"
def zzz(x, y): return f'<g class="zz" fill="none" stroke="#7C86B8" stroke-linecap="round" stroke-linejoin="round"><path d="M{x},{y}h11l-11,13h11" stroke-width="4.500"/><path d="M{x+18},{y-22}h15l-15,17h15" stroke-width="5.500"/></g>'
def nightcap(n):
    y = {"yaya": -46, "lili": -40, "wanwan": -46, "nuan": -50, "taotao": -42, "doudou": -56}[n]
    return f'<g transform="translate(2,{y})"><path d="M-34,6C-30,-26 6,-46 44,-30C54,-25 58,-12 56,-2C48,-12 36,-10 33,6Z" fill="#6C7BD9"/><path d="M12,-35C24,-36 34,-34 44,-30C54,-25 58,-12 56,-2C48,-12 36,-10 33,6H14C22,-8 22,-24 12,-35Z" fill="#4E5CB8"/><rect x="-40" y="0" width="80" height="13" rx="6.500" fill="#F4F6FF"/><circle cx="56" cy="3" r="9" fill="#FFE066"/></g>' + p_star(-6, y-14, .8, "#FFE066")

def limb(p0, c, p1, col, w=15): return f'<path d="M{p0[0]},{p0[1]}Q{c[0]},{c[1]} {p1[0]},{p1[1]}" stroke="{col}" stroke-width="{w}" stroke-linecap="round" fill="none"/>'

# pose: body(dx,dy,rot,sx,sy), feet ((x,y,rot) x2 absolute from center), hands relative to the shoulder ((bend),(hand)), face
POSES = {
 "wave":  dict(zh="打招呼", b=(0,0,-3,1,1), f=((-22,86,0),(22,86,0)), L=((-20,14),(-16,32)), R=((30,-6),(24,-46)), e="open", m="open"),
 "eat":   dict(zh="大口吃", b=(0,2,0,1.03,.98), f=((-24,86,0),(24,86,0)), L=((-10,26),(24,28)), R=((26,8),(2,-14)), e="happy", m="open"),
 "cheer": dict(zh="庆祝", b=(0,-16,4,.97,1.04), f=((-34,64,28),(32,70,-24)), L=((-28,-6),(-30,-46)), R=((28,-6),(30,-48)), e="happy", m="open"),
 "train": dict(zh="运动", b=(0,0,0,1,1), f=((-30,86,0),(30,86,0)), L=((-24,4),(-20,-44)), R=((24,4),(20,-44)), e="fierce", m="grit"),
 "hug":   dict(zh="安慰", b=(0,2,-4,1,1), f=((-20,86,0),(22,86,0)), L=((-8,30),(30,20)), R=((8,30),(-30,20)), e="soft", m="small"),
 "scan":  dict(zh="识别", b=(0,0,5,1,1), f=((-22,86,0),(24,86,0)), L=((-20,18),(-10,34)), R=((26,10),(14,-26)), e="wide", m="o"),
 "sleep": dict(zh="睡觉", b=(0,30,-6,1.06,.93), f=((-40,90,-14),(38,90,14)), L=((-8,24),(16,28)), R=((8,24),(-14,28)), e="shut", m="small"),
 "drink": dict(zh="喝水", b=(0,0,-2,1,1), f=((-22,86,0),(22,86,0)), L=((-6,34),(30,22)), R=((10,34),(-20,22)), e="happy", m="sip"),
}

def mascot(n, pose="wave", size=240, anim="", bg=None, label=True, crop=None):
    c, p = C[n], dict(POSES[pose])
    dx, dy, rot, sx, sy = p["b"]; S, H = c["S"], c["H"]
    back = front = mid = fx = ""
    fl, fr = p["f"]; L, R = p["L"], p["R"]
    sh = lambda s: (s*S[0], S[1])
    hand = lambda s, a: (sh(s)[0]+a[1][0], sh(s)[1]+a[1][1])
    if pose == "train":
        if n == "lili":
            L, R = ((-30,-8),(-18,-88)), ((30,-8),(18,-88)); back = p_bar(S[1]-88)
        elif n == "yaya":       # watering her own garden
            p.update(e="happy", m="smile", b=(0,0,6,1,1)); dx,dy,rot,sx,sy = p["b"]; L, R = ((-20,14),(-14,32)), ((16,18),(14,4)); front = p_can(S[0]+22, S[1]+4)
        elif n == "wanwan":     # juggling vegetables
            p.update(e="happy", m="open"); L, R = ((-22,12),(-16,-16)), ((22,12),(16,-16))
            fx = '<g class="cf"><circle cx="-62" cy="-66" r="12" fill="#FF6B57"/><path d="M-52,-72A12,12 0 0 1 -68,-56A14,14 0 0 0 -52,-72Z" fill="#DE4637"/><g transform="translate(0,-104) rotate(24)"><path d="M0,18C-9,6 -9,-8 0,-12C9,-8 9,6 0,18Z" fill="#FF9A2E"/><path d="M0,-12l-6,-10M0,-12v-12M0,-12l6,-10" stroke="#54AE38" stroke-width="4.500" stroke-linecap="round"/></g><g transform="translate(64,-68)"><circle cx="-7" cy="-3" r="8" fill="#7BD05A"/><circle cx="7" cy="-3" r="8" fill="#54AE38"/><circle cx="0" cy="-9" r="8" fill="#7BD05A"/><rect x="-4" y="2" width="8" height="12" rx="3" fill="#A9DD7C"/></g></g>'
        elif n == "nuan":       # slow stretch
            p.update(e="shut", m="smile", b=(0,0,10,1,1)); dx,dy,rot,sx,sy = p["b"]; L, R = ((-34,2),(-46,-18)), ((30,-10),(22,-56)); fl, fr = (-34,86,0), (34,86,0)
        elif n == "taotao":     # skipping rope
            p.update(e="happy", m="open", b=(0,-14,0,.98,1.03)); dx,dy,rot,sx,sy = p["b"]; L, R = ((-20,14),(-24,24)), ((20,14),(24,24)); fl, fr = (-20,66,10), (20,66,-10)
            x = S[0]+24; back = f'<path class="{anim and "rp"}" d="M{-x},{S[1]+24}C{-x-40},-128 {x+40},-128 {x},{S[1]+24}" stroke="#59B8E8" stroke-width="5" fill="none" stroke-linecap="round"/>'
            front = f'<rect x="{-x-4}" y="{S[1]+16}" width="8" height="20" rx="4" fill="#FFE066"/><rect x="{x-4}" y="{S[1]+16}" width="8" height="20" rx="4" fill="#FFE066"/>'
        else:                   # chasing a ball
            p.update(e="happy", m="open", b=(-4,-8,9,1,1)); dx,dy,rot,sx,sy = p["b"]; L, R = ((-20,4),(-26,14)), ((18,-2),(28,-14)); fl, fr = (-36,78,34), (30,84,-8); fx = p_ball(88, 66, 15) + '<path d="M-96,40H-70M-104,58H-76M-92,76H-72" stroke="#D9C6A6" stroke-width="5" stroke-linecap="round"/>'
    my = c["face"][1] + (17 if n == "doudou" else 11) + 4          # mouth height
    at = lambda sd, x, y, bx, by: ((bx, by), (x - sh(sd)[0], y - sh(sd)[1]))
    if pose == "eat":
        R = at(1, 42, my+15, 30, 16); by = max(my+36, S[1]+26)
        L = at(-1, -30, by, -10, 24); front = p_bowl(-12, by+2) + p_spoon(42, my+15, -60)
    if pose == "drink":
        cy = my + 45; L, R = at(-1, -34, cy+2, -8, 30), at(1, 0, cy+4, 12, 34); front = p_cup(-17, cy)
    if pose == "hug":
        cy = my + 34; L, R = at(-1, -23, cy+4, -10, 28), at(1, 23, cy+4, 10, 28); front = p_heart(0, cy, .86)
    if pose == "scan":
        hx, hy = hand(1, R); front = p_glass(hx+2, hy-30, 0)
    if pose == "cheer": fx = confetti()
    if pose == "sleep": mid = nightcap(n); fx = zzz(62, -52)
    if n == "doudou" and pose in ("wave", "cheer", "scan"): R = ((R[0][0]+16, R[0][1]), (R[1][0]+26, R[1][1]+4))
    if n == "doudou" and pose == "cheer": L = ((-44,-4),(-56,-42))
    if n == "doudou" and pose == "scan": front = p_glass(S[0]+R[1][0]+2, S[1]+R[1][1]-30, 0)
    if n == "lili" and pose in ("wave","cheer"): R = ((44,2),(52,-44)); L = ((-44,2),(-52,-44)) if pose == "cheer" else ((-34,16),(-44,24))
    if n == "nuan" and pose in ("wave","cheer"): R = ((38,-2),(46,-40)); L = ((-38,-2),(-46,-40)) if pose == "cheer" else ((-26,16),(-26,30))
    def leg(s, f):
        hx, hy = s*H[0]+dx, H[1]+dy; x, y, r = f
        return (limb((hx, hy), ((hx+x)/2 + s*3, (hy+y)/2), (x, y-4), c["limb"], 15) +
                f'<g transform="translate({x},{y}) rotate({r})"><path d="M{-13 if s<0 else -9},4C{-15 if s<0 else -11},-9 {9 if s<0 else 11},-10 {9 if s<0 else 13},4Z" fill="{c["shoe"]}" transform="scale(1.250)"/><rect x="{-18 if s<0 else -13}" y="3" width="30" height="6" rx="3" fill="{c["sole"]}"/></g>')
    def arm(s, a, cls):
        x, y = sh(s); b, h = a
        return f'<g class="{anim and cls}" style="transform-origin:{x}px {y}px">' + limb((x, y), (x+b[0], y+b[1]), (x+h[0], y+h[1]), c["limb"], 14) + f'<circle cx="{x+h[0]}" cy="{y+h[1]}" r="11" fill="{c["hand"]}"/><path d="M{x+h[0]+9},{y+h[1]-6}A11,11 0 0 1 {x+h[0]-4},{y+h[1]+10}A13,13 0 0 0 {x+h[0]+9},{y+h[1]-6}Z" fill="{c["limb"]}" opacity=".35"/></g>'
    air = fl[1] < 80 and fr[1] < 80
    shadow = f'<ellipse class="{anim and "sd"}" cx="0" cy="98" rx="{38 if air else 54}" ry="6" fill="#1E1B4B" opacity="{.10 if air else .14}"/>'
    behind = pose in ("train",) and n == "lili"
    front_arms = arm(-1, L, "al") + arm(1, R, "ar")
    inner = (back + (front_arms if behind else "") + body(n, anim) + mid + face(n, p["e"], p["m"]) + ("" if behind else front_arms) + front)
    if pose in ("eat", "drink", "hug", "scan"):   # hands hold the prop: draw hands above it
        inner = back + body(n, anim) + mid + face(n, p["e"], p["m"]) + (front + front_arms if pose in ("drink", "hug") else front_arms + front)
    g = (f'<g transform="translate(120,118)">{shadow}<g class="{anim and "bd"}">{leg(-1, fl)}{leg(1, fr)}<g transform="translate({dx},{dy}) rotate({rot}) scale({sx},{sy})">{inner}</g></g>{fx}</g>')
    vb = crop or "-14 -28 268 268"
    a11y = f'role="img" aria-label="{c["zh"]}：{p["zh"] if "zh" in p else ""}"' if label else 'aria-hidden="true"'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="{vb}" {a11y}>{g}</svg>'

if __name__ == "__main__":
    h = '<body style="margin:0;background:#F6F7F9">'
    for n in C:
        h += '<div style="display:flex">' + "".join(f'<div style="background:#fff;margin:4px;border-radius:16px">{mascot(n, p, 190)}</div>' for p in POSES) + '</div>'
    open("m.html", "w").write(h)
