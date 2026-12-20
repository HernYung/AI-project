import numpy as np, sys, os
from PIL import Image, ImageDraw
src, out, step = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv)>3 else 6
d=np.load(src); P=d["P"]; par=d["par"]; names=list(d["names"])
n=len(P); idx=list(range(0,n,step)); cols=16; rows=(len(idx)+cols-1)//cols
pw,ph=90,150; img=Image.new("RGB",(cols*pw,rows*ph*2),(250,250,250)); dr=ImageDraw.Draw(img)
c0=P[0,0].copy()
skip={"lthumb","rthumb","lthumb_end","rthumb_end","lfingers_end","rfingers_end","ltoes_end","rtoes_end","head_end"}
for k,i in enumerate(idx):
    for view in (0,1):
        ox=(k%cols)*pw; oy=((k//cols)*2+view)*ph
        c=P[i,0]
        for j,p in enumerate(par):
            if p<0 or names[j] in skip: continue
            a=P[i,p]; b=P[i,j]
            def pr(q):
                h=(q[0]-c[0]) if view==0 else (q[1]-c[1])
                return (ox+pw/2+h*45, oy+ph-8-q[2]*75)
            col=(200,40,40) if names[j].startswith("l") and names[j]!="lowerback" and names[j]!="lowerneck" else (40,40,200) if names[j].startswith("r") and names[j]!="root" else (30,30,30)
            dr.line([pr(a),pr(b)],fill=col,width=2)
        dr.line([(ox,oy+ph-8),(ox+pw,oy+ph-8)],fill=(180,180,180))
        dr.text((ox+2,oy+2),f"{i}{'F' if view==0 else 'S'}",fill=(0,0,0))
img.save(out)
