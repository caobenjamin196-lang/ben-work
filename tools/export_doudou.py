import re, io, cairosvg, pathlib
from PIL import Image
P="/mnt/user-data/outputs/artifacts/a165ffcc-7e86-4399-8dd9-9b806710732f/project/"
src=open(P+"DoudouFace.dc.html").read()
svg=re.search(r"<svg.*?</svg>", src, re.S).group(0)
js=re.search(r"renderVals\(\) \{(.*?)\n  \}\n\}", src, re.S).group(1)
earUpL='M31 40 C17 41 10 60 15 77 C18 87 31 85 33 74 C35 63 36 50 31 40 Z'; earUpR='M89 40 C103 41 110 60 105 77 C102 87 89 85 87 74 C85 63 84 50 89 40 Z'
earDnL='M31 42 C19 46 13 66 18 83 C21 92 32 89 33 78 C34 66 35 52 31 42 Z'; earDnR='M89 42 C101 46 107 66 102 83 C99 92 88 89 87 78 C86 66 85 52 89 42 Z'
arcUp='M41 59 Q47 52 53 59 M67 59 Q73 52 79 59'; arcDown='M41 58 Q47 62 53 58 M67 58 Q73 62 79 58'
mouths={'happy':'M52 75 Q56 80 60 75 Q64 80 68 75','eat':'M55.5 77.5 C55.5 73.5 64.5 73.5 64.5 77.5 C64.5 81.5 55.5 81.5 55.5 77.5 Z','full':'M50 75 Q60 84 70 75','sleep':'M55 76.5 Q60 79.5 65 76.5','cheer':'M51 74 Q60 88 69 74 Z','worry':'M52 79 Q56 75.5 60 79 Q64 82.5 68 79'}
def vals(m):
    on=lambda b:'inline' if b else 'none'; d=m in('sleep','worry')
    return dict(px='',label='豆豆',tilt='rotate(-8 60 62)' if m=='sleep' else 'rotate(5 60 62)' if m=='cheer' else 'rotate(0 60 62)',
      earL=earDnL if d else earUpL, earR=earDnR if d else earUpR, frontEars='inline', cheekRx=7.5 if m=='eat' else 5.5,
      dotEyes=on(m in('happy','cheer','worry')), arcEyes=arcDown if m=='sleep' else arcUp, arcEyesD=on(m in('eat','full','sleep')),
      brows=on(m=='worry'), mouth=mouths[m], mouthFill='#3B2A1E' if m in('eat','cheer') else 'none', tongue=on(m in('happy','cheer')),
      bowl=on(m=='eat'), tagD=on(m!='eat'), heart=on(m=='full'), zz=on(m=='sleep'), cheer=on(m=='cheer'), sweat=on(m=='worry'))
out=pathlib.Path("/home/claude/ben-work/static/icons"); svgdir=pathlib.Path("/home/claude/ben-work/static/doudou"); svgdir.mkdir(exist_ok=True)
def save(svgtext, name, size=192):
    png=cairosvg.svg2png(bytestring=svgtext.encode(), output_width=size, output_height=size)
    Image.open(io.BytesIO(png)).save(out/name)
for m in mouths:
    t=re.sub(r"\{\{(\w+)\}\}", lambda x: str(vals(m)[x.group(1)]), svg).replace('width="100%" height="100%"','width="120" height="120" xmlns="http://www.w3.org/2000/svg"')
    (svgdir/f"doudou_{m}.svg").write_text(t, encoding="utf-8")
    save(t, f"dog_mascot_{m}.png")
save((svgdir/"doudou_happy.svg").read_text(), "dog_logo.png")
# meal icons from the Doudou board
b=open(P+"Doudou.dc.html").read()
icons=re.findall(r'<svg width="40" height="40" viewBox="0 0 48 48" aria-hidden="true">(.*?)</svg>', b, re.S)
for name, body in zip(["breakfast","lunch","dinner","snacks","exercise"], icons):
    t=f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">{body}</svg>'
    (svgdir/f"meal_{name}.svg").write_text(t, encoding="utf-8")
    save(t, f"dog_{name}.png")
print(sorted(p.name for p in svgdir.iterdir()))
