from PIL import Image, ImageDraw, ImageFont, ImageFilter
import argparse
import io
import cairosvg
from math import sin, cos, pi, sqrt
from pathlib import Path
import random
parser = argparse.ArgumentParser(description="Recreate the Readynaz dotted profile animation from its public logo and portrait.")
parser.add_argument("--logo", type=Path, required=True, help="Readynaz logo SVG")
parser.add_argument("--portrait", type=Path, required=True, help="Original 1150x1280 portrait WebP")
parser.add_argument("--font-dir", type=Path, required=True, help="Directory holding dm-sans/ and dm-mono/ font folders")
parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "assets")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
W,H=880,234
bg='#171715'
accent=(246,184,92)
base=Image.new('RGB',(W,H),bg)
d=ImageDraw.Draw(base)
# Subtle full-bleed grid, like Readynaz's ambient halftone.
for y in range(9,H,9):
    for x in range(9,W,9):
        strength=.35+.65*(x/W)
        c=tuple(round(a+(b-a)*strength) for a,b in zip((27,26,23),(52,44,32)))
        d.ellipse((x-.75,y-.75,x+.75,y+.75),fill=c)
d.rounded_rectangle((0,0,W-1,H-1),radius=16,outline=(66,54,39),width=1)
f=str(args.font_dir)
heading=ImageFont.truetype(f+'/dm-sans/DMSans_700Bold.ttf',50)
sub=ImageFont.truetype(f+'/dm-sans/DMSans_400Regular.ttf',19)
mono=ImageFont.truetype(f+'/dm-mono/DMMono_400Regular.ttf',13)
d.text((35,46),'TESTS  /  TOOLS  /  TALES',font=mono,fill=(220,163,87))
d.text((34,76),'Hello, I’m Yunaz.',font=heading,fill=(249,241,225))
d.text((37,143),'A curious mind, always learning.',font=sub,fill=(175,167,150))
d.line((37,182,139,182),fill=(205,146,63),width=2)
d.text((151,175),'readynaz',font=mono,fill=(157,143,123))
# Shared halftone grid in the right-hand visual slot.
logo=Image.open(io.BytesIO(cairosvg.svg2png(url=str(args.logo),output_width=256,output_height=256))).convert('RGBA')
logo=logo.crop(logo.getbbox())
portrait=Image.open(args.portrait).convert('RGB')
if portrait.size != (1150,1280):
    raise ValueError('Expected the original public portrait dimensions for its silhouette mask')
# Soft silhouette trimmed from the actual public portrait. No synthesis of face.
mask=Image.new('L',portrait.size,0)
md=ImageDraw.Draw(mask); md.polygon([(367,485),(377,422),(423,360),(482,323),(565,305),(648,315),(714,341),(765,390),(793,448),(785,560),(792,603),(783,673),(762,722),(744,778),(755,805),(806,848),(874,905),(938,977),(1010,1069),(1037,1170),(1053,1279),(228,1279),(226,1173),(263,1080),(302,1000),(349,947),(410,894),(456,853),(462,790),(429,755),(396,713),(374,657),(363,607),(362,556)],fill=255)
mask=mask.filter(ImageFilter.GaussianBlur(10))
portrait.putalpha(mask);portrait=portrait.crop((160,245,1085,1280))
N=55
def contain(im):
    canvas=Image.new('RGBA',(N,N)); copy=im.copy();copy.thumbnail((N-2,N-2),Image.Resampling.LANCZOS);canvas.alpha_composite(copy,((N-copy.width)//2,(N-copy.height)//2));return canvas
L,P=contain(logo),contain(portrait)
def tones(im,photo=False):
    pixels=list(im.getdata()); out=[]
    for i,(r,g,b,a) in enumerate(pixels):
        alpha=a/255
        if alpha<.08:continue
        if photo:
            lum=(.2126*r+.7152*g+.0722*b)/255
            local=[]
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    nx,ny=i%N+dx,i//N+dy
                    if 0<=nx<N and 0<=ny<N:
                        rr,gg,bb,al=pixels[ny*N+nx]
                        if al>64:local.append((.2126*rr+.7152*gg+.0722*bb)/255)
            detail=lum-(sum(local)/len(local) if local else lum)
            u=max(0,min(1,(lum-.07)/.82+1.5*detail))
            tone=alpha*(.25+.75*u**.83)
        else: tone=alpha*.87
        if tone>.05:out.append((i%N,i//N,tone))
    return out
A,B=tones(L),tones(P,True)
def hidx(x,y):
    n=64;d=0;s=n//2
    while s>0:
        rx=int(bool(x&s)); ry=int(bool(y&s)); d+=s*s*((3*rx)^ry)
        if ry==0:
            if rx: x,y=n-1-x,n-1-y
            x,y=y,x
        s//=2
    return d
def ordered(cells):return sorted(cells,key=lambda p:hidx(p[0],p[1]))
a,b=ordered(A),ordered(B)
count=max(len(a),len(b))
pairs=[(a[i*len(a)//count],b[i*len(b)//count]) for i in range(count)]
rng=random.Random(1726);phase=[(rng.uniform(-1,1),rng.uniform(-1,1),rng.random()) for _ in pairs]
spacing=3.65;cx,cy=690,116
def frame(cells=None,progress=None,reverse=False):
    im=base.copy();draw=ImageDraw.Draw(im)
    if cells is not None: plotted=cells
    else:
        plotted=[]
        for i,(aa,bb) in enumerate(pairs):
            if reverse: aa,bb=bb,aa
            fx,fy,fz=phase[i]
            p=max(0,min(1,(progress-.20*fz)/.80));e=p*p*(3-2*p);bloom=sin(pi*e)
            x=aa[0]+(bb[0]-aa[0])*e+fx*3.0*bloom
            y=aa[1]+(bb[1]-aa[1])*e+fy*3.0*bloom
            tone=aa[2]+(bb[2]-aa[2])*e
            plotted.append((x,y,tone))
    for x,y,tone in plotted:
        xx=cx+(x-(N-1)/2)*spacing;yy=cy+(y-(N-1)/2)*spacing
        radius=.32+1.33*sqrt(tone)
        heat=max(0,min(1,(tone-.25)/.75))
        color=(round(124+121*heat),round(85+99*heat),round(47+55*heat))
        draw.ellipse((xx-radius,yy-radius,xx+radius,yy+radius),fill=color)
    return im
first=frame(A);second=frame(B)
first.save(args.output/'readynaz-hero.png',optimize=True)
frames=[first];dur=[3000]
for i in range(1,21):
    frames.append(frame(progress=i/21));dur.append(70)
frames.append(second);dur.append(3000)
for i in range(1,21):
    frames.append(frame(progress=i/21,reverse=True));dur.append(70)
frames.append(first);dur.append(50)
# Optimized palette shared across frames (fixed background and ochre dot ramps).
strip=Image.new('RGB',(W,H*3));strip.paste(first,(0,0));strip.paste(second,(0,H));strip.paste(frames[len(frames)//4],(0,H*2))
palette=strip.quantize(colors=96)
quant=[f.quantize(palette=palette,dither=Image.Dither.NONE) for f in frames]
quant[0].save(args.output/'readynaz-hero.gif',save_all=True,append_images=quant[1:],duration=dur,loop=0,optimize=True,disposal=1)
print('Frames',len(frames),'dots',len(a),len(b))
