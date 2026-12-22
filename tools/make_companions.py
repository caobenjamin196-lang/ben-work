"""Build original, 120-unit SVG companions in the same scale as Doudou."""
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'static'/'companions'
out.mkdir(exist_ok=True)
MOODS=("happy","eat","full","cheer","worry","sleep")
def face(x,y,dist=13,mood="happy"):
    if mood!="happy":
        return moody(x,y,dist,mood)
    return f'''<g transform="translate({x} {y})"><g stroke="none">
    <ellipse cx="-{dist+6}" cy="8" rx="6" ry="3.8" fill="#ff9392"/>
    <ellipse cx="{dist+6}" cy="8" rx="6" ry="3.8" fill="#ff9392"/>
    {''.join(f'<ellipse cx="{i}" rx="4.3" ry="5.5" fill="#292443"/><circle cx="{i-1}" cy="-2" r="1.55" fill="white"/>' for i in (-dist,dist))}
    </g><path d="M-5 6Q0 13 5 6" fill="none" stroke="#292443" stroke-width="3.5"/></g>'''
def moody(x,y,dist,mood):
    ink='#292443'
    blush=''.join(f'<ellipse cx="{i}" cy="8" rx="{6.8 if mood in ("full","cheer") else 6}" ry="3.8" fill="#ff9392"/>' for i in (-dist-6,dist+6))
    def line(d,w=3.5): return f'<path d="{d}" fill="none" stroke="{ink}" stroke-width="{w}"/>'
    dots=''.join(f'<ellipse cx="{i}" rx="4.3" ry="5.5" fill="{ink}"/><circle cx="{i-1}" cy="-2" r="1.55" fill="white"/>' for i in (-dist,dist))
    smile=''.join(line(f'M{i-5} 1Q{i} -6 {i+5} 1') for i in (-dist,dist))
    shut=''.join(line(f'M{i-5} -1Q{i} 5 {i+5} -1') for i in (-dist,dist))
    eyes={'eat':f'<g stroke="none">{dots}</g>','worry':f'<g stroke="none">{dots}</g>'+line(f'M{-dist-5} -8L{-dist+4} -10.5M{dist+5} -8L{dist-4} -10.5',2.6),
          'full':smile,'cheer':smile,'sleep':shut}[mood]
    mouth={'eat':f'<ellipse cx="0" cy="10" rx="6" ry="5.5" fill="#e8636b" stroke="{ink}" stroke-width="2.8"/>',
           'cheer':f'<path d="M-7 5H7Q6 16 0 16T-7 5Z" fill="#e8636b" stroke="{ink}" stroke-width="2.8"/>',
           'full':line('M-6 6Q0 14 6 6'),'worry':line('M-4 11Q0 7 4 11'),'sleep':line('M-3 9Q0 11 3 9')}[mood]
    extra={'sleep':f'<g stroke="{ink}" stroke-width="2.4" fill="none"><path d="M34 -32H42L34 -23H42"/><path d="M45 -45H51L45 -38H51"/></g>',
           'cheer':'<g stroke="#ffc53d" stroke-width="3.4"><path d="M-48 -34V-24M-53 -29H-43M48 -36V-26M43 -31H53"/></g>'}.get(mood,'')
    return f'<g transform="translate({x} {y})"><g stroke="none">{blush}</g>{eyes}{mouth}{extra}</g>'
def draw(key,name,ink,a,b,body,eyes):
    for mood in MOODS:
        one(key,name,ink,a,b,body,eyes,mood)
def one(key,name,ink,a,b,body,eyes,mood):
    content=f'''<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120" role="img" aria-label="{name}">
    <defs><linearGradient id="coat" x2="0.2" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>
    <ellipse cx="60" cy="106" rx="30" ry="4" fill="{ink}" opacity=".13"/>
    <g stroke="{ink}" stroke-width="3.6" stroke-linejoin="round" stroke-linecap="round" fill="url(#coat)">
    <path d="M42 79Q42 86 34 92C21 107 54 109 54 92V80M66 80V92C66 109 99 107 86 92Q78 86 78 79"/>
    {body}{face(*eyes,mood)}
    </g></svg>'''
    (out/(key+('' if mood=='happy' else '_'+mood)+'.svg')).write_text(content.replace(chr(10)+'    '+chr(10), chr(10)*2), encoding='utf8')
draw('power','力力 · Pesa','#35285f','#c9c1ff','#8476f9','''
<g transform="rotate(-8 60 57)">
<rect x="5" y="38" width="110" height="40" rx="13" fill="#7964df"/>
<rect x="14" y="26" width="22" height="63" rx="10"/><rect x="84" y="26" width="22" height="63" rx="10"/>
<rect x="29" y="35" width="62" height="49" rx="19" fill="#eeeaff"/>
<path d="M33 44Q60 39 87 44L87 34Q60 28 33 34Z" fill="#ff965a"/>
<path d="M21 45V37M92 44V36" stroke="white" stroke-width="4"/>
<path d="M59 9L50 24H60L56 37L73 18H63L69 9Z" fill="#ffdf56" stroke-width="3"/>
</g>''',(60,59,11))
draw('light','芽芽 · Brote','#145547','#d6ffb5','#55d9a1','''
<path d="M59 39Q28 40 29 13Q57 10 59 39M59 39Q59 5 91 9Q89 36 59 39" fill="#79da78"/>
<path d="M60 31C96 28 106 54 96 77S28 103 21 74Q13 32 60 31Z"/>
<path d="M24 65C7 53 4 71 24 79M95 62C110 44 120 61 99 73" fill="#b4f8ad"/>
<path d="M34 48Q39 42 46 42" fill="none" stroke="#fff" stroke-width="5"/>''',(60,59,14))
draw('balance','碗碗 · Tazón','#214971','#b6ebff','#54acfc','''
<path d="M21 48Q17 33 33 32Q37 18 51 27Q65 10 77 28Q97 23 99 49" fill="#fffdf0"/>
<path d="M15 48C13 113 107 113 105 48Z"/>
<path d="M17 43H103Q115 48 103 54H17Q5 48 17 43Z" fill="#ebfaff"/>
<path d="M18 63C2 56 6 78 26 79M102 63C118 56 114 78 94 79"/>
<path d="M33 42Q30 23 17 24Q12 40 33 42Z" fill="#74db92"/>
<circle cx="85" cy="34" r="9" fill="#ff8569"/><path d="M80 25L86 29L91 23" fill="none" stroke="#247551"/>''',(60,66,13))
draw('nourish','暖暖 · Sol','#80431d','#fff6b3','#ffbf42','''
<path d="M60 6L72 22L91 15L93 35L111 41L101 58L112 74L93 80L89 98L71 89L60 99L48 89L30 97L27 80L8 74L18 57L8 41L27 35L29 15L48 22Z" fill="#ffab48"/>
<circle cx="60" cy="56" r="36"/>
<path d="M36 44Q40 35 49 34" stroke="#fff" stroke-width="5" fill="none"/>
<path d="M42 86Q60 94 78 86" stroke="#f57642" stroke-width="7" fill="none"/>''',(60,55,14))
draw('kids','桃桃 · Durazno','#883753','#ffe1dd','#ff8bad','''
<path d="M58 38Q54 4 92 12Q91 37 58 38" fill="#8dde99"/>
<path d="M60 37Q55 24 46 19" fill="none"/>
<path d="M60 36C25 13 0 58 29 82Q41 91 60 96C126 80 99 13 60 36Z"/>
<path d="M60 36Q70 40 70 46" stroke="#cd5c76" fill="none"/>
<path d="M30 49Q32 42 40 41" stroke="white" stroke-width="5"/>
<path d="M92 13L96 23L106 27L96 31L92 41L88 31L78 27L88 23Z" fill="#ffe468" stroke-width="2.5"/>''',(60,62,14))
