"""Validated frame-by-frame mathematical animation primitives."""
import math
import subprocess
from functools import lru_cache

KINDS = ("tangent", "gradient_descent", "linear_transform", "network_forward")
RECT = (978, 335, 1810, 950)
PARAMETRIC = ("polynomial_tangent","polynomial_descent","matrix_transform","discrete_cdf")
try:
    from . import mathspec
except ImportError:
    import mathspec

def validate_motion(spec):
    if isinstance(spec,dict) and spec.get("kind") in PARAMETRIC:
        return mathspec.validate(spec)
    if not isinstance(spec, dict) or spec.get("kind") not in KINDS or set(spec)-{"kind"}:
        raise ValueError("Unsupported motion specification")
    return spec

def gradient_steps():
    return [2.7 * .7**k for k in range(7)]

def transformed(x,y,t):
    return x+.65*t*y,y+.25*t*x

def tangent_y(x,a):
    return a*a+2*a*(x-a)

def ease(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)

def panel(spec,p,style,font):
    from PIL import Image,ImageDraw
    try:
        from .dynamic import PALETTES
    except ImportError:
        from dynamic import PALETTES
    validate_motion(spec)
    if spec["kind"] in PARAMETRIC:
        return mathspec.panel(spec,p,style,font)
    bg,fg,accent=PALETTES[style]
    muted="#9DAEB8" if style!="chalkboard" else "#698C80"
    highlight="#B76B29" if style!="chalkboard" else "#F0C987"
    im=Image.new("RGB",(832,615),bg)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,830,613),radius=12,outline=muted,width=2)
    def label(x,y,s,size=25,color=fg,anchor="la"):
        d.text((x,y),s,font=font(size,s),fill=color,anchor=anchor)
    def line(a,b,color=muted,width=2):
        d.line([a,b],fill=color,width=width)
    def dot(x,y,r=8,color=highlight):
        d.ellipse((x-r,y-r,x+r,y+r),fill=color)
    kind=spec["kind"]
    if kind in ("tangent","gradient_descent"):
        def xy(x,y): return (415+106*x,515-44*y)
        label(30,24,"f(x) = x²",35)
        for k in range(-3,4):
            line(xy(k,0),xy(k,9),muted,1)
            label(*xy(k,-.45),str(k),21,fg,"mt")
        for k in (2,4,6,8):
            line(xy(-3.3,k),xy(3.3,k),muted,1)
            label(*xy(-3.48,k),str(k),19,fg,"rm")
        line(xy(-3.35,0),xy(3.35,0),fg,2)
        line(xy(0,0),xy(0,9.6),fg,2)
        d.line([xy(i/100,(i/100)**2) for i in range(-300,301)],fill=accent,width=5)
        if kind=="tangent":
            a=-2+4*p
            pts=[xy(i/100,tangent_y(i/100,a)) for i in range(-310,311) if 0<=tangent_y(i/100,a)<=9.5]
            if len(pts)>1: d.line(pts,fill=highlight,width=4)
            dot(*xy(a,a*a),10)
            label(800,42,f"f′({a:+.2f}) = {2*a:+.2f}",28,highlight,"ra")
        else:
            seq=gradient_steps()
            k=min(len(seq)-2,int(p*(len(seq)-1)))
            q=p*(len(seq)-1)-k
            pos=seq[k]+(seq[k+1]-seq[k])*q
            for j in range(k+1):
                dot(*xy(seq[j],seq[j]**2),5,muted)
            dot(*xy(pos,pos*pos),11)
            label(800,42,f"x = {pos:.2f}   η = 0.15",26,highlight,"ra")
            label(415,585,"x(k+1) = 0.7 x(k)",25,fg,"ms")
    elif kind=="linear_transform":
        label(30,24,"A = [[1, 0.65], [0.25, 1]]",28)
        def xy(x,y): return (415+73*x,310-73*y)
        for k in range(-3,4):
            line(xy(k,-3),xy(k,3),muted,1)
            line(xy(-3,k),xy(3,k),muted,1)
        for k in range(-3,4):
            line(xy(*transformed(k,-3,p)),xy(*transformed(k,3,p)),accent,2)
            line(xy(*transformed(-3,k,p)),xy(*transformed(3,k,p)),accent,2)
        for x,y,c in [(1,0,highlight),(0,1,accent)]:
            end=xy(*transformed(x,y,p))
            line(xy(0,0),end,c,6)
            dot(*end,8,c)
        label(415,585,f"A(t) = (1−t)I + tA    t = {p:.2f}",25,fg,"ms")
    else:
        label(30,24,"Input → Hidden → Output",31)
        layers=[[(130,200),(130,415)],[(415,135),(415,307),(415,480)],[(700,307)]]
        for j in range(2):
            phase=max(0.,min(1.,p*2-j))
            for a in layers[j]:
                for b in layers[j+1]:
                    line(a,b,muted,2)
                    if phase>0:
                        end=(a[0]+(b[0]-a[0])*phase,a[1]+(b[1]-a[1])*phase)
                        line(a,end,accent,4)
        for j,layer in enumerate(layers):
            for x,y in layer:
                d.ellipse((x-31,y-31,x+31,y+31),fill=accent if p>=j/2 else bg,outline=accent,width=4)
        label(415,585,"Schematic signal flow",25,fg,"ms")
    return im

def frame(base,spec,progress,style,font):
    from PIL import Image
    out=base.copy()
    sx,sy=out.width/1920,out.height/1080
    x,y,r,b=RECT
    visual=panel(spec,progress,style,font).resize((round((r-x)*sx),round((b-y)*sy)),Image.Resampling.LANCZOS)
    out.paste(visual,(round(x*sx),round(y*sy)))
    return out

def encode(base_path,spec,style,audio,seconds,segment,width,height,font):
    from PIL import Image
    validate_motion(spec)
    with Image.open(base_path) as source:
        base=source.convert("RGB").resize((width,height),Image.Resampling.LANCZOS)
    count=max(1,math.ceil(seconds*30))
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
         "-video_size",f"{width}x{height}","-framerate","30","-i","pipe:0","-i",str(audio),
         "-t",f"{seconds:.6f}","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",
         "-c:a","aac","-b:a","192k",str(segment)]
    process=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    # Cache by size, not dynamic numeric label.
    @lru_cache(maxsize=32)
    def face(size):
        return font(size,"Mathematical motion η")
    last=None
    try:
        for i in range(count):
            p=ease(i/max(1,(count-1)*.82))
            if p!=last:
                pixels=frame(base,spec,p,style,lambda size,text:face(size)).tobytes()
                last=p
            process.stdin.write(pixels)
        process.stdin.close()
        if process.wait():
            raise RuntimeError("FFmpeg motion encoding failed")
    except BaseException:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        if process.poll() is None:
            process.kill()
        process.wait()
        raise
