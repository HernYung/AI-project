"""헬멧 테를 바깥으로 민다: 눈에서 본 방향마다 창 가(b)를 화면 가 가까이(B)로 옮기고, 그 바깥 두께는 k배로 누른다. 표를 <테>.open.json에 적고 ViewSetup이 메시에 쓴다.
쓰는 법: 작업 폴더에서 mkdir visor; blender -b --python visor_open.py -- visor/d.npz (모델을 꺼낸다); python visor_open.py (표와 미리보기 visor/open.jpg). 표는 game/Assets/Resources/View/visor_open_<테>.json으로 옮긴다."""
import sys
try: import bpy
except ImportError: bpy=None
if bpy:
    import numpy as np
    A="C:/코딩/게임개발/AI-project/game/Assets/World/Props/gear/fp/"
    out=sys.argv[-1]; D={}
    for n in("basic","scout","heavy","engineer"):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f"{A}visor_frame_{n}/visor_frame_{n}.fbx")
        for o in bpy.data.objects:
            if o.type!="MESH" : continue
            me=o.data; me.calc_loop_triangles(); v=np.array([o.matrix_world@x.co for x in me.vertices]); t=np.array([x.vertices[:] for x in me.loop_triangles]); D[f"{n}|{o.name}"]=v[t].astype("f4"); print(n,o.name,len(t),v.min(0).round(3),v.max(0).round(3))
    np.savez(out,**D)
    sys.exit()
import numpy as np,json,sys; from PIL import Image,ImageDraw
D=np.load("visor/d.npz"); N=256; W,H=1600,900; T=np.arange(N)/N*2*np.pi; ct,st=np.cos(T),np.sin(T)
def pj(t): x=np.maximum(t[...,0],.004); return np.stack([-t[...,1]/x/1.24482,t[...,2]/x/.70021],-1)
def ras(P,w=W,h=H,sh=None):
    im=Image.new("RGB",(w,h),(200,205,210)); d=ImageDraw.Draw(im)
    for i,p in enumerate(P): d.polygon([tuple(q) for q in (p*[.5,-.5]+.5)*[w,h]],fill=(0,0,0) if sh is None else (sh[i],)*3)
    return im
def smooth(v,s):
    k=np.exp(-.5*(np.arange(-40,41)/s)**2); k/=k.sum(); return np.convolve(np.r_[v[-40:],v,v[:40]],k,"valid")
CFG=dict(basic=(.968,.938),scout=(.948,.94),heavy=(.966,.948),engineer=(.978,.918)); K=.30; sheet=[]
for n,(ax,ay) in CFG.items():
    part=lambda k:k.split("|")[1]; ks=[k for k in D.files if k.startswith(n+"|") and part(k) not in("Glass","Warn")]
    base=np.array(ras(pj(np.concatenate([D[k] for k in ks if part(k).startswith("Frame")]))).convert("L"))<50
    r=np.linspace(.3,1.6,1301); b=[]
    for c,s in zip(ct,st):
        x=((c*r*.5+.5)*W).astype(int); y=((-s*r*.5+.5)*H).astype(int); ok=(x>=0)&(x<W)&(y>=0)&(y<H); hit=~ok; hit[ok]=base[y[ok],x[ok]]; b.append(r[np.argmax(hit)])
    b=np.array(b); b=smooth(np.array([np.median(np.r_[b,b,b][N+i-6:N+i+7]) for i in range(N)]),3)
    p=8.5 if n in("basic","heavy","engineer") else 6.5; se=(abs(ct/ax)**p+abs(st/ay)**p)**(-1/p)
    e=b/((abs(ct/b[0])**p+abs(st/((b[N//4]+b[3*N//4])/2))**p)**(-1/p)); B=np.maximum(se*np.clip(smooth(e,6),.985,1.0),b)     # 원래 창의 깎인 귀를 조금 남긴다
    if n=="scout": g=np.degrees(T); m=np.clip((g-6)/6,0,1)*np.clip((38.5-g)/3,0,1); B=B*(1-m)+np.maximum(B,1.10/np.maximum(ct,.3))*m     # 오른쪽 위에 따로 매달린 투영기: 테가 보이지 않는 자리라 떠 보인다. 화면 밖으로 뺀다
    def warp(P):
        q=np.linalg.norm(P,axis=-1); a=np.arctan2(P[...,1],P[...,0])/(2*np.pi)*N; i=np.floor(a).astype(int)%N; f=a-np.floor(a); j=(i+1)%N; bb=b[i]*(1-f)+b[j]*f; BB=B[i]*(1-f)+B[j]*f
        q2=np.where(q<bb,BB-(bb-q)*np.where(q<bb*.5,1,0.),BB+(q-bb)*K); return P*(q2/np.maximum(q,1e-6))[...,None]
    t=np.concatenate([D[k] for k in ks]); P=pj(t); nn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); nn/=np.linalg.norm(nn,axis=1)[:,None]+1e-12; o=np.argsort(-t[...,0].mean(1)); sh=(40+110*np.clip(abs(nn@np.array([.6,.3,.74])),0,1)).astype(int)
    Q=warp(P); A=np.array(ras(Q[o]).convert("L"))<50; print(n,"전",round((np.array(ras(P).convert("L"))<50).mean()*100,1),"후",round(A.mean()*100,1),"%  b",b.min().round(2),b.max().round(2))
    for k in D.files:
        if k.startswith(n+"|") and (part(k) in("Pip_00","Pip_04","Warn")): w=warp(pj(D[k])).reshape(-1,2); print("  ",part(k),w.min(0).round(3),w.max(0).round(3))
    im=ras(Q[o],sh=sh[o]); d=ImageDraw.Draw(im)
    for k in D.files:
        if k.startswith(n+"|") and ("Pip" in k or "Warn" in k):
            for p in warp(pj(D[k])): d.polygon([tuple(x) for x in (p*[.5,-.5]+.5)*[W,H]],fill=(90,200,255) if "Pip" in k else (255,150,30))
    sheet.append(im.resize((960,540))); json.dump(dict(k=K,b=b.round(4).tolist(),B=B.round(4).tolist()),open(f"visor/{n}.open.json","w"))
s=Image.new("RGB",(1920,1080)); [s.paste(im,(i%2*960,i//2*540)) for i,im in enumerate(sheet)]; s.save("visor/open.jpg",quality=88)
