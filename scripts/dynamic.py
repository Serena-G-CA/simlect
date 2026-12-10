"""Declarative visual beats: persistent equation steps and bar charts."""
import io
import math
from pathlib import Path
try:
    from .motion import validate_motion, frame
except ImportError:
    from motion import validate_motion, frame

PALETTES = {"academic": ("#F7F8FA","#182B41","#2B6F83"),
            "chalkboard": ("#17352F","#F2F4E9","#A8D5BA"),
            "minimal": ("#FFFFFF","#202124","#626A75")}


def validate_beats(beats):
    if not isinstance(beats,list) or not 2 <= len(beats) <= 8:
        raise ValueError("Dynamic scenes need 2–8 spoken visual beats")
    for b in beats:
        for key,limit in (("narration",1200),("caption",100)):
            v=b.get(key)
            if not isinstance(v,str) or not v.strip() or len(v)>limit:
                raise ValueError("Invalid beat "+key)
        if not isinstance(b.get("equation",""),str) or len(b.get("equation",""))>140:
            raise ValueError("Invalid equation")
        if b.get("motion") is not None:
            validate_motion(b["motion"])
            if b.get("chart") is not None:
                raise ValueError("Choose one visual per beat")
        chart=b.get("chart")
        if chart is not None:
            if not isinstance(chart,dict):
                raise ValueError("Invalid chart")
            labels,values=chart.get("labels"),chart.get("values")
            if not isinstance(labels,list) or not isinstance(values,list) or not 1<=len(labels)==len(values)<=6:
                raise ValueError("Charts require 1–6 paired labels and values")
            if any(not isinstance(x,str) or not x or len(x)>14 for x in labels):
                raise ValueError("Invalid bar labels")
            if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 or x>1e9 for x in values):
                raise ValueError("Bars require finite nonnegative values")
            if not any(values):
                raise ValueError("Chart scale must be positive")
            if not isinstance(chart.get("title"),str) or not chart["title"].strip() or len(chart["title"])>55:
                raise ValueError("Chart needs a short title")
    return beats


def board(scene, beats, path, style, font, wrap, *, motion_background=False):
    from PIL import Image,ImageDraw,ImageChops,ImageColor
    from matplotlib.mathtext import math_to_image
    bg,fg,accent=PALETTES[style]
    im=Image.new("RGB",(1920,1080),bg)
    d=ImageDraw.Draw(im)
    d.text((106,48),"SIMLECT  /  VISUAL LECTURE",font=font(26,"SIMLECT"),fill=accent)
    d.line((106,98,1814,98),fill=accent,width=3)
    y=135
    for line in wrap(d,scene["title"],font(64,scene["title"]),1700):
        d.text((106,y),line,font=font(64,line),fill=fg)
        y+=80
    top=y+32
    if top>330:
        raise ValueError("Dynamic board title too long")
    visual=next((b for b in reversed(beats) if b.get("chart") or b.get("motion")), {})
    chart=visual.get("chart")
    motion=visual.get("motion")
    width=800 if chart or motion else 1650
    # Keep prior content visible; cap at three most recent teaching steps.
    for b in beats[-3:]:
        d.ellipse((110,y+54,125,y+69),fill=accent)
        y+=36
        for line in wrap(d,b["caption"],font(38,b["caption"]),width-60):
            d.text((150,y),line,font=font(38,line),fill=fg)
            y+=49
        if b.get("equation"):
            buf=io.BytesIO()
            math_to_image("$"+b["equation"]+"$",buf,dpi=210,format="png",color="black")
            buf.seek(0)
            eq=Image.open(buf).convert("RGB")
            mask=ImageChops.invert(eq.convert("L"))
            ink=Image.new("RGBA",eq.size,ImageColor.getrgb(fg)+(255,))
            ink.putalpha(mask)
            ink.thumbnail((width-70,105))
            im.paste(ink,(150,y+9),ink)
            y+=ink.height+20
        if y>930:
            raise ValueError("Dynamic board exceeds available space; shorten teaching beats")
    if chart:
        left,right=1000,1790
        baseline=830
        d.line((left-22,top,right,top),fill=accent,width=2)
        ty=top+15
        for line in wrap(d,chart["title"],font(31,chart["title"]),right-left):
            d.text((left,ty),line,font=font(31,line),fill=fg)
            ty+=40
        height=baseline-ty-65
        if height<130:
            raise ValueError("Chart does not fit")
        labels,values=chart["labels"],chart["values"]
        step=(right-left)/len(labels)
        d.line((left,baseline,right,baseline),fill=fg,width=2)
        for i,(label,v) in enumerate(zip(labels,values)):
            x=left+(i+.5)*step
            h=height*v/max(values)
            bw=min(110,step*.48)
            d.rectangle((int(x-bw/2),int(baseline-h),int(x+bw/2),baseline-2),fill=accent) if h>2 else None
            number=f"{v:.4g}"
            d.text((x,baseline-h-12),number,font=font(27,number),fill=fg,anchor="mb")
            face=font(24,label)
            if d.textlength(label,font=face)>step-8:
                raise ValueError("Chart labels overlap")
            d.text((x,baseline+18),label,font=face,fill=fg,anchor="mt")
    d.line((106,979,1814,979),fill=accent,width=2)
    footer="Sources: "+", ".join(scene["sources"])+("  |  Illustrative example" if scene.get("added_example") else "")
    face=font(24,footer)
    if d.textlength(footer,font=face)>1700:
        raise ValueError("Source footer overflows")
    d.text((106,1005),footer,font=face,fill=accent)
    if motion and not motion_background:
        im=frame(im,motion,1.,style,font)
    im.save(path)


def compile_beats(scene,out,index,style,font,wrap):
    beats=validate_beats(scene["beats"])
    result=[]
    previous=f"scene-{index:04d}-beat-00.png"
    board(scene,[],out/previous,style,font,wrap)
    for j,b in enumerate(beats,1):
        name=f"scene-{index:04d}-beat-{j:02d}.png"
        board(scene,beats[:j],out/name,style,font,wrap)
        item=dict(title=scene["title"],narration=b["narration"],image=name,
                  previous_image=previous,transition="wipeup" if b.get("chart") else "wipeleft",
                  visual_caption=b["caption"],sources=scene["sources"],beat=j,scene_index=index)
        if b.get("motion"):
            background=f"scene-{index:04d}-beat-{j:02d}-background.png"
            board(scene,beats[:j],out/background,style,font,wrap,motion_background=True)
            item.update(motion=b["motion"],motion_background=background,motion_style=style,transition="continuous")
        if b.get("audio"):
            item["audio"]=b["audio"]
        result.append(item)
        previous=name
    return result
