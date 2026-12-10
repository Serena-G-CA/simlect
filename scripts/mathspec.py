"""Bounded declarative mathematics: no eval, executable code or arbitrary imports."""
import math

def number(v,lo,hi):
    if type(v) not in (float,int) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Numeric parameter outside allowed bounds")
    return float(v)

def vector(v,nmin,nmax,lo,hi):
    if not isinstance(v,list) or not nmin<=len(v)<=nmax:
        raise ValueError("Invalid vector length")
    return [number(x,lo,hi) for x in v]

def polynomial(coeff,x):
    value=0.
    for c in reversed(coeff):
        value=value*x+c
    return value

def derivative(coeff,x):
    return polynomial([i*c for i,c in enumerate(coeff) if i],x)

def validate(spec):
    kind=spec.get("kind")
    schemas={
        "polynomial_tangent":{"kind","coefficients","domain","sweep"},
        "polynomial_descent":{"kind","coefficients","domain","x0","learning_rate","steps"},
        "matrix_transform":{"kind","matrix"},
        "discrete_cdf":{"kind","support","probabilities"},
    }
    if kind not in schemas or set(spec)!=schemas[kind]:
        raise ValueError("Invalid parameterized motion fields")
    if kind.startswith("polynomial"):
        coeff=vector(spec["coefficients"],2,5,-20,20)
        lo,hi=vector(spec["domain"],2,2,-10,10)
        if hi-lo<.2:
            raise ValueError("Domain must be ascending and nondegenerate")
        if kind=="polynomial_tangent":
            a,b=vector(spec["sweep"],2,2,lo,hi)
            if a==b:
                raise ValueError("Tangent sweep must move")
        else:
            x=number(spec["x0"],lo,hi)
            eta=number(spec["learning_rate"],.0001,1)
            steps=spec["steps"]
            if type(steps)!=int or not 1<=steps<=40:
                raise ValueError("Invalid descent step count")
            for _ in range(steps):
                x=x-eta*derivative(coeff,x)
                if not math.isfinite(x) or not lo<=x<=hi:
                    raise ValueError("Gradient trajectory exits declared domain")
    elif kind=="matrix_transform":
        m=spec["matrix"]
        if not isinstance(m,list) or len(m)!=2:
            raise ValueError("Expected 2×2 matrix")
        for row in m:
            vector(row,2,2,-4,4)
    else:
        support=vector(spec["support"],2,12,-100,100)
        probs=vector(spec["probabilities"],len(support),len(support),0,1)
        if any(a>=b for a,b in zip(support,support[1:])) or abs(sum(probs)-1)>1e-8:
            raise ValueError("Support must increase; probabilities must sum to one")
    return spec

def trajectory(spec):
    x=spec["x0"]
    result=[x]
    for _ in range(spec["steps"]):
        x=x-spec["learning_rate"]*derivative(spec["coefficients"],x)
        result.append(x)
    return result

def matrix_point(matrix,x,y,t):
    return ((1-t)*x+t*(matrix[0][0]*x+matrix[0][1]*y),
            (1-t)*y+t*(matrix[1][0]*x+matrix[1][1]*y))

def cumulative(spec):
    total=0.
    values=[]
    for p in spec["probabilities"]:
        total+=p
        values.append(total)
    return values

def panel(spec,p,style,font):
    from PIL import Image,ImageDraw
    try:
        from .dynamic import PALETTES
    except ImportError:
        from dynamic import PALETTES
    validate(spec)
    bg,fg,accent=PALETTES[style]
    muted="#82949D" if style!="chalkboard" else "#698C80"
    orange="#A65A19" if style!="chalkboard" else "#F0C987"
    im=Image.new("RGB",(832,615),bg)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,830,613),radius=12,outline=muted,width=2)
    def label(x,y,s,size=25,color=fg,anchor="la"):
        d.text((x,y),s,font=font(size,s),fill=color,anchor=anchor)
    def line(a,b,color=muted,width=2):
        d.line([a,b],fill=color,width=width)
    def dot(pt,r=8,color=orange):
        x,y=pt
        d.ellipse((x-r,y-r,x+r,y+r),fill=color)
    kind=spec["kind"]
    if kind.startswith("polynomial"):
        c=spec["coefficients"]
        lo,hi=spec["domain"]
        samples=[lo+(hi-lo)*i/240 for i in range(241)]
        ys=[polynomial(c,x) for x in samples]
        bottom,top=min(ys),max(ys)
        pad=max(.1,(top-bottom)*.12)
        bottom,top=bottom-pad,top+pad
        def xy(x,y):
            return (82+700*(x-lo)/(hi-lo),520-410*(y-bottom)/(top-bottom))
        title="f(x) = "+" + ".join(f"({v:g})x^{i}" for i,v in enumerate(c) if v)
        label(30,22,title,23)
        for j in range(5):
            x=lo+(hi-lo)*j/4
            y=bottom+(top-bottom)*j/4
            line(xy(x,bottom),xy(x,top),muted,1)
            line(xy(lo,y),xy(hi,y),muted,1)
            label(*xy(x,bottom),f"{x:.2g}",20,fg,"mt")
            label(*xy(lo,y),f"{y:.2g}",20,fg,"rm")
        if lo<=0<=hi: line(xy(0,bottom),xy(0,top),fg,2)
        if bottom<=0<=top: line(xy(lo,0),xy(hi,0),fg,2)
        d.line([xy(x,y) for x,y in zip(samples,ys)],fill=accent,width=5)
        if kind=="polynomial_tangent":
            a,b=spec["sweep"]
            x=a+(b-a)*p
            y=polynomial(c,x)
            slope=derivative(c,x)
            # Clip the straight tangent analytically to the chart bounds.
            left,right=lo,hi
            if slope:
                z1,z2=sorted((x+(bottom-y)/slope,x+(top-y)/slope))
                left,right=max(left,z1),min(right,z2)
            if left<=right:
                line(xy(left,y+slope*(left-x)),xy(right,y+slope*(right-x)),orange,4)
            dot(xy(x,y),10)
            label(415,580,f"x = {x:.3g}     f′(x) = {slope:.3g}",27,orange,"ms")
        else:
            seq=trajectory(spec)
            q=p*(len(seq)-1)
            j=min(len(seq)-2,int(q))
            x=seq[j]+(seq[j+1]-seq[j])*(q-j)
            for v in seq[:j+1]: dot(xy(v,polynomial(c,v)),5,muted)
            dot(xy(x,polynomial(c,x)),10)
            label(415,580,f"Step {min(int(q),len(seq)-1)} / {len(seq)-1}    η = {spec['learning_rate']:g}",26,orange,"ms")
    elif kind=="matrix_transform":
        m=spec["matrix"]
        scale=max(1.,max(sum(abs(v) for v in row) for row in m))
        def xy(x,y): return (416+68*x/scale,310-68*y/scale)
        label(30,24,f"A = [{m[0][0]:g}, {m[0][1]:g}; {m[1][0]:g}, {m[1][1]:g}]",29)
        for k in range(-3,4):
            for a,b in [((k,-3),(k,3)),((-3,k),(3,k))]:
                line(xy(*a),xy(*b),muted,1)
                line(xy(*matrix_point(m,*a,p)),xy(*matrix_point(m,*b,p)),accent,3)
        for x,y,color in [(1,0,orange),(0,1,accent)]:
            end=xy(*matrix_point(m,x,y,p))
            line(xy(0,0),end,color,6)
            dot(end,8,color)
        label(416,580,f"A(t) = (1−t)I + tA     t = {p:.2f}",26,fg,"ms")
    else:
        xs=spec["support"]
        ys=cumulative(spec)
        span=xs[-1]-xs[0]
        lo,hi=xs[0]-.15*span,xs[-1]+.15*span
        def xy(x,y): return (82+700*(x-lo)/(hi-lo),520-410*y)
        label(30,24,"Cumulative distribution  F(x)",29)
        for q in (0,.25,.5,.75,1):
            line(xy(lo,q),xy(hi,q),muted,1)
            label(*xy(lo,q),f"{q:g}",20,fg,"rm")
        for j,x in enumerate(xs):
            if len(xs)<=6 or j in (0,len(xs)-1):
                label(*xy(x,0),f"{x:g}",20,fg,"mt")
        cursor=lo+(hi-lo)*p
        prev_x,prev_y=lo,0.
        for x,y in list(zip(xs,ys))+[(hi,ys[-1])]:
            end=min(x,cursor)
            if end>=prev_x: line(xy(prev_x,prev_y),xy(end,prev_y),accent,5)
            if cursor<x: break
            if x<hi:
                line(xy(x,prev_y),xy(x,y),muted,1)
                dot(xy(x,y),6,accent)
                px,py=xy(x,prev_y)
                d.ellipse((px-5,py-5,px+5,py+5),fill=bg,outline=accent,width=2)
            prev_x,prev_y=x,y
        value=sum(v for x,v in zip(xs,spec["probabilities"]) if x<=cursor)
        line(xy(cursor,0),xy(cursor,value),orange,3)
        dot(xy(cursor,value),8)
        label(416,580,f"x = {cursor:.3g}     F(x) = {value:.3g}",26,orange,"ms")
    return im
