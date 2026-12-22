"""Render a compact, two-logo Readynaz/GitHub hero (no portrait)."""
import argparse
import io
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cairosvg

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--logo", type=Path, required=True)
parser.add_argument("--github-logo", type=Path, required=True)
parser.add_argument("--font-dir", type=Path, required=True)
parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "assets")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
W,H = 880,234
base = Image.new("RGB", (W,H), "#171715")
draw = ImageDraw.Draw(base)
for y in range(9,H,9):
    for x in range(9,W,9):
        draw.ellipse((x-.65,y-.65,x+.65,y+.65),fill="#30291f")
draw.rounded_rectangle((0,0,W-1,H-1),radius=16,outline="#423627")
f = args.font_dir
heading = ImageFont.truetype(str(f/"dm-sans/DMSans_700Bold.ttf"), 50)
sub = ImageFont.truetype(str(f/"dm-sans/DMSans_400Regular.ttf"), 20)
mono = ImageFont.truetype(str(f/"dm-mono/DMMono_400Regular.ttf"), 14)
draw.text((36,44),"TESTS  /  TOOLS  /  TALES",font=mono,fill="#dca357")
draw.text((34,76),"Hello, I’m Yunaz.",font=heading,fill="#f9f1e1")
draw.text((37,144),"Read today, ready tomorrow.",font=sub,fill="#afa796")
draw.line((37,181,139,181),fill="#cd923f",width=2)
draw.text((151,174),"readynaz",font=mono,fill="#9d8f7b")

# Retain the exact vector silhouettes. A controlled dotted wipe reveals
# each new mark on one stationary grid, without chaotic particle travel.
SIZE, SCALE = 192, 2
CX,CY = 690,116
LEFT,TOP = CX-SIZE//2,CY-SIZE//2
COLORS = ((246,184,92),(240,234,219))
def mask(path):
    raw = Image.open(io.BytesIO(cairosvg.svg2png(url=str(path),
              output_width=SIZE*SCALE,output_height=SIZE*SCALE))).convert("RGBA").getchannel("A")
    raw=raw.crop(raw.getbbox())
    raw.thumbnail((SIZE*SCALE-14,SIZE*SCALE-14),Image.Resampling.LANCZOS)
    out=Image.new("L",(SIZE*SCALE,SIZE*SCALE))
    out.paste(raw,((out.width-raw.width)//2,(out.height-raw.height)//2))
    return out
masks=[mask(args.logo),mask(args.github_logo)]
marks=[]
for m,c in zip(masks,COLORS):
    im=Image.new("RGBA",m.size,c+(255,));im.putalpha(m);marks.append(im)
N=56
samples=[list(m.resize((N,N),Image.Resampling.BOX).getdata()) for m in masks]
def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)
def compose(mark):
    im=base.copy()
    mark=mark.resize((SIZE,SIZE),Image.Resampling.LANCZOS)
    im.paste(mark,(LEFT,TOP),mark)
    return im
def flight(frac,start,end):
    # Clean, readable endpoints. Form a fine halftone briefly, then
    # reveal the destination through a soft diagonal wave.
    if frac<.15:
        blend=ease(frac/.15); progress=0
    elif frac>.85:
        blend=ease((1-frac)/.15);progress=1
    else:
        blend=1;progress=(frac-.15)/.7
    dots=Image.new("RGBA",(SIZE*SCALE,SIZE*SCALE));d=ImageDraw.Draw(dots)
    cell=SIZE*SCALE/N
    for i,(a,b) in enumerate(zip(samples[start],samples[end])):
        x,y=i%N,i//N
        phase=(x+y)/(2*(N-1))
        p=ease((progress-.36*phase)/.64)
        strength=(a*(1-p)+b*p)/255
        if strength<.025:continue
        radius=cell*.43*math.sqrt(strength)
        xx,yy=(x+.5)*cell,(y+.5)*cell
        color=tuple(round(c+(v-c)*p) for c,v in zip(COLORS[start],COLORS[end]))
        d.ellipse((xx-radius,yy-radius,xx+radius,yy+radius),fill=color+(round(255*min(1,strength*1.4)),))
    if blend<1:
        dots=Image.blend(marks[start if progress==0 else end],dots,blend)
    return compose(dots)
first,second=map(compose,marks)
frames=[first]; durations=[3600]
for start,end in ((0,1),(1,0)):
    for i in range(1,36):
        frames.append(flight(i/36,start,end));durations.append(50)
    frames.append(second if end else first);durations.append(3600 if end else 50)
size=(800,213)
frames=[im.resize(size,Image.Resampling.LANCZOS) for im in frames]
frames[0].save(args.output/"hero-readynaz-github.png",optimize=True)
strip=Image.new("RGB",(size[0],size[1]*3))
for i,j in enumerate((0,18,36)):
    strip.paste(frames[j],(0,i*size[1]))
palette=strip.quantize(colors=96)
frames=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in frames]
frames[0].save(args.output/"hero-readynaz-github.gif",save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=True,disposal=1)
print("Rendered",len(frames),"frames")
