from PIL import Image, ImageDraw, ImageFont, ImageFilter
import argparse
import io
import cairosvg
from math import sin, cos, pi, sqrt, atan2, hypot, floor
from pathlib import Path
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
d.text((37,143),'Read today, ready tomorrow.',font=sub,fill=(175,167,150))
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
# Same movement model as Readynaz DotField: deterministic Hilbert correspondence,
# a 45% departure stagger, alternating curl, outward bloom and exact landing.
spacing=3.45
cx,cy=690,116
NMAX=N-1
def hash01(x,y):
    value=sin(x*127.1+y*311.7)*43758.5453
    return value-floor(value)
def flights(reverse=False):
    q=[(b,a) for a,b in pairs] if reverse else pairs
    lags=[(a[0]+b[0])*.4+(a[1]+b[1])*.3 for a,b in q]
    low,high=min(lags),max(lags)
    sign=-1 if reverse else 1
    result=[]
    for k,((a,b),lag) in enumerate(zip(q,lags)):
        lag=.75*((lag-low)/max(1,high-low))+.25*hash01(k*.37,2.3 if reverse else 1.3)
        curl=sign*(.14+.22*hash01(k*.71,1.1 if reverse else 3.1))
        mx=(a[0]+b[0])/2-NMAX/2;my=(a[1]+b[1])/2-NMAX/2
        angle=atan2(my,mx) if hypot(mx,my)>1 else hash01(k,5.7)*2*pi
        bloom=1.5+4*hash01(k*1.13,9.1)
        result.append((a,b,lag,curl,cos(angle)*bloom,sin(angle)*bloom))
    return result
forward,back=flights(),flights(True)
def frame(cells=None,progress=None,reverse=False):
    im=base.copy()
    # Supersampling makes subpixel dot motion smoother and avoids one-pixel flicker.
    left=470; factor=2
    overlay=Image.new("RGBA",((W-left)*factor,H*factor))
    draw=ImageDraw.Draw(overlay)
    if cells is not None:
        plotted=[(x,y,t,0) for x,y,t in cells]
    else:
        plotted=[]
        for aa,bb,lag,curl,bx,by in back if reverse else forward:
            p=max(0,min(1,(progress-.45*lag)/.55))
            e=p*p*(3-2*p);arc=sin(pi*e)
            dx=bb[0]-aa[0];dy=bb[1]-aa[1]
            x=aa[0]+dx*e-dy*curl*arc+bx*arc
            y=aa[1]+dy*e+dx*curl*arc+by*arc
            tone=aa[2]+(bb[2]-aa[2])*e
            plotted.append((x,y,tone,arc))
    for x,y,tone,energy in plotted:
        xx=(cx+(x-NMAX/2)*spacing-left)*factor
        yy=(cy+(y-NMAX/2)*spacing)*factor
        radius=min(spacing*.48,spacing*(.08+.4*tone)*(1-.18*energy))*factor
        heat=max(0,min(1,(tone-.20)/.80))
        color=(round(138+112*heat),round(92+104*heat),round(48+61*heat),round(255*(.45+.55*min(1,tone+.20*energy))))
        draw.ellipse((xx-radius,yy-radius,xx+radius,yy+radius),fill=color)
    overlay=overlay.resize((W-left,H),Image.Resampling.LANCZOS)
    im.paste(overlay,(left,0),overlay)
    return im
first=frame(A);second=frame(B)
first.save(args.output/'readynaz-hero.png',optimize=True)
frames=[first];dur=[4000]
# 20fps flight over the actual site's 2.4-second transition.
for i in range(1,48):
    frames.append(frame(progress=i/48));dur.append(50)
frames.append(second);dur.append(4000)
for i in range(1,48):
    frames.append(frame(progress=i/48,reverse=True));dur.append(50)
frames.append(first);dur.append(50)
# A shared limited palette and small downscale keep the GitHub animation
# compact; inverse motion is separately sampled so the loop feels natural.
scale=(800,213)
frames=[f.resize(scale,Image.Resampling.LANCZOS) for f in frames]
frames[0].save(args.output/'readynaz-hero.png',optimize=True)
strip=Image.new('RGB',(scale[0],scale[1]*3))
strip.paste(frames[0],(0,0));strip.paste(frames[len(frames)//2],(0,scale[1]));strip.paste(frames[len(frames)//4],(0,scale[1]*2))
palette=strip.quantize(colors=80)
quantized=[f.quantize(palette=palette,dither=Image.Dither.NONE) for f in frames]
quantized[0].save(args.output/'readynaz-hero.gif',save_all=True,append_images=quantized[1:],duration=dur,loop=0,optimize=True,disposal=1)
print('Frames',len(frames),'dots',len(a),len(b))
