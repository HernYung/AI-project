"""속몸 뜨기. blender -b -P fit.py -- 사람  → under/<사람>_body.npz (MetaHuman 자리, m)
남자는 고른 새 몸 그대로, 여자는 같은 그물을 그 사람 관절로 옮긴 뒤 지금 작업복 겉면 안쪽 3mm에 맞춘다(몸매는 작업복 그대로)."""
import bpy,sys,numpy as np,math
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
S='C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/'; who=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=S+(f'under/src/{who}.fbx' if who[0]!='m' else f'mh/uproj/Assets/World/Characters/Crew/{who}/{who}.fbx')); rig=next(o for o in bpy.data.objects if o.type=='ARMATURE'); M=rig.matrix_world
JN={b.name:np.array(M@b.head_local) for b in rig.data.bones}
def mesh(n,keep=None):
    o=bpy.data.objects[n]; me=o.data; V=np.array([o.matrix_world@v.co for v in me.vertices]); names=[m.name if m else '' for m in me.materials]; P=[tuple(p.vertices) for p in me.polygons if keep is None or keep(names[p.material_index])]; return V,P
src=np.load(S+f'mh/body2/{who if who[0]=="m" else "m1"}_n3.npz',allow_pickle=True); P=src['P'].astype(float); F=src['F']; W=src['W'].astype(float); gn=[str(x) for x in src['gn']]; bn=[str(x) for x in src['bn']]; JB={b:src['bh'][i].astype(float) for i,b in enumerate(bn)}; cls=src['headcls']; UV=np.load(S+'mh/body2/uv.npz')['uv']
E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); N=len(P)
# 같은 자리에 겹친 점은 함께 움직인다
u,inv=np.unique(np.round(P,5),axis=0,return_inverse=True); inv=inv.ravel(); nu=len(u)
def merge(D): return np.stack([np.bincount(inv,D[:,k],nu)/np.bincount(inv,minlength=nu) for k in range(D.shape[1])],1)[inv]
Eu=np.unique(np.sort(inv[E],1),axis=0); Eu=Eu[Eu[:,0]!=Eu[:,1]]; deg=np.bincount(Eu.ravel(),minlength=nu)[:,None]+1e-9
def lap(D,k):
    d=np.stack([np.bincount(inv,D[:,c],nu)/np.bincount(inv,minlength=nu) for c in range(D.shape[1])],1)
    for _ in range(k): s=np.stack([np.bincount(Eu[:,0],d[Eu[:,1],c],nu)+np.bincount(Eu[:,1],d[Eu[:,0],c],nu) for c in range(D.shape[1])],1)/deg; d=.5*d+.5*s
    return d[inv]
def normal(P):
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); o=np.stack([np.bincount(inv[F].ravel(),np.repeat(n[:,k],3),nu) for k in range(3)],1); return (o/(np.linalg.norm(o,axis=1,keepdims=True)+1e-12))[inv]
if who[0]!='m':
    NEXT={'pelvis':'spine_01','spine_01':'spine_02','spine_02':'spine_03','spine_03':'spine_04','spine_04':'spine_05','spine_05':'neck_01','neck_01':'neck_02','neck_02':'head'}
    for s in 'lr':
        NEXT.update({f'clavicle_{s}':f'upperarm_{s}',f'upperarm_{s}':f'lowerarm_{s}',f'lowerarm_{s}':f'hand_{s}',f'hand_{s}':f'middle_01_{s}',f'thigh_{s}':f'calf_{s}',f'calf_{s}':f'foot_{s}',f'foot_{s}':f'ball_{s}'})
        for f in ('index','middle','ring','pinky','thumb'): NEXT.update({f'{f}_01_{s}':f'{f}_02_{s}',f'{f}_02_{s}':f'{f}_03_{s}'})
    par={b:(str(src['bp'][i]) if str(src['bp'][i]) in bn else None) for i,b in enumerate(bn)}
    def main(b):
        while b and not (b in NEXT and b in JN): b=par.get(b)
        return b or 'pelvis'
    T={}
    for b in set(main(g) for g in gn):
        c=NEXT[b]; a=JB[c]-JB[b]; d=JN[c]-JN[b]; la,ld=np.linalg.norm(a),np.linalg.norm(d); R=np.array(Vector(a).rotation_difference(Vector(d)).to_matrix()); x=a/la; side=.8 if b[:5] in('thigh','calf_','upper','lower') else .84; L=side*np.eye(3)+(ld/la-side)*np.outer(x,x); T[b]=(R@L,JB[b],JN[b])
    Q=np.zeros_like(P)
    for i,g in enumerate(gn):
        w=W[:,i]; k=w>0
        if k.any(): A,a,b=T[main(g)]; Q[k]+=w[k,None]*((P[k]-a)@A.T+b)
    P=Q/W.sum(1,keepdims=True); P=lap(P,2); BASE=P.copy()
V,FP=mesh('Mesh_Wear_LOD0',lambda m:'panel' not in m.lower()); suit=BVHTree.FromPolygons(V.tolist(),FP); HV,HF=mesh('Mesh_Head'); head=BVHTree.FromPolygons(HV.tolist(),HF)
zneck=HV[:,2].min(); hand=np.isin([g[:4] for g in gn],['hand','inde','midd','ring','pink','thum','wris'])@W.T if False else W[:,[i for i,g in enumerate(gn) if g[:4] in('hand','inde','midd','ring','pink','thum')]].sum(1)
if who[0]!='m':
    neckz=JN['neck_01'][2]
    for it in range(14):
        n=normal(P); D=np.zeros((N,3)); ok=np.zeros(N); far=.10 if it<4 else .045
        for i in range(N):
            if cls[i]: continue
            if P[i,2]>neckz-.01: continue
            p=Vector(P[i]); d=Vector(n[i]); best=None
            for s in (1,-1):
                h=suit.ray_cast(p-d*s*.004,d*s,far)
                if h[0] is not None and h[1].dot(d)>.2 and (best is None or h[3]<best[1]): best=(h[0],h[3])
            if best is None:
                h=suit.find_nearest(p,far*.6)
                if h[0] is None or h[1].dot(d)<.3: continue
                best=(h[0],h[3])
            D[i]=np.array(best[0])-P[i]-n[i]*(.0006 if hand[i]>.5 else .003); ok[i]=1
        w=lap(ok[:,None],6 if it<8 else 3); D=lap(D*ok[:,None],6 if it<8 else 3)/(w+1e-3)*np.clip(w*1.5,0,1); P=P+D*(.8 if it<10 else .6); P=.6*P+.4*lap(P,1) if it<11 else P
    P=merge(P)
    # 팔과 어깨: 소매의 띠와 손목 장치 자국을 지운다. 굵기만 남기고 결은 원래 몸 것을 쓴다
    cz=src['P']; ch=np.clip((cz[:,2]-1.25)/.03,0,1)*np.clip((1.46-cz[:,2])/.04,0,1)*(cz[:,1]<.0)*np.clip(1-W[:,[i for i,g in enumerate(gn) if g[:8]=='upperarm']].sum(1)*3,0,1)   # 가슴: 옷 솔기 골을 바깥으로만 메운다
    q_=lap(P,70); nn=lap(normal(q_),8); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-9; d=np.zeros(N); g_=np.zeros(N)   # 겹쳐 접힌 자리는 통째로 펴고, 겉면까지의 거리를 고르게 해서 다시 붙인다
    for i in np.where(ch>0)[0]:
        h=suit.ray_cast(Vector(q_[i]-nn[i]*.012),Vector(nn[i]),.06)
        if h[0] is not None: d[i]=h[3]-.012-.003; g_[i]=1
    d=lap((d*g_)[:,None],26)/(lap(g_[:,None],26)+1e-3); cb=lap(ch[:,None],14); P=merge(P*(1-cb)+(q_+nn*d)*cb)
    aw=lap(W[:,[i for i,g in enumerate(gn) if g[:8] in('upperarm','lowerarm','clavicle')]].sum(1)[:,None],4); T=P-BASE; soft=lap(T,60); n0=normal(BASE); k=np.clip(aw*1.6,0,1)*np.clip(1-hand[:,None]*2,0,1); wr=np.clip(lap((hand>.5).astype(float)[:,None],14)*3,0,1); T=T*(1-k)+soft*k; hs=lap(T,8); T=T*(1-wr)+hs*wr; P=merge(BASE+T); ka=np.clip(aw*1.4,0,1)*np.clip(1-lap((hand>.3).astype(float)[:,None],10)*4,0,1); q_=lap(P,26); nn=normal(P); vol=lap(np.abs(((P-q_)*nn).sum(1))[:,None],20); P=merge(P*(1-ka)+(q_+nn*vol*.7)*ka)
    for sd in 'lr':   # 여자 팔은 한 겹 가늘게(소매 두께가 남아 있다). 어깨 끝과 손목에서는 0으로
        for b0,b1,g0 in((f'upperarm_{sd}',f'lowerarm_{sd}',.20),(f'lowerarm_{sd}',f'hand_{sd}',.11)):
            a_,b_=JN[b0],JN[b1]; L_=np.linalg.norm(b_-a_); d_=(b_-a_)/L_; ww=lap(W[:,[i for i,g in enumerate(gn) if g.startswith(b0[:8]) and g.endswith('_'+sd)]].sum(1)[:,None],6)[:,0]; t_=(P-a_)@d_/L_; e_=np.clip((t_+.12)/.4,0,1)*(np.clip((1.02-t_)/.25,0,1) if b0[0]=='l' else 1); r_=(P-a_)-((P-a_)@d_)[:,None]*d_; P=P-r_*(g0*ww*e_)[:,None]
    P=merge(P)
    c0=src['P']; k=(np.exp(-(c0[:,0]/.03)**2)*np.clip((c0[:,2]-1.27)/.04,0,1)*np.clip((1.47-c0[:,2])/.04,0,1)*(c0[:,1]<0))[:,None]; P=merge(P*(1-k)+lap(P,25)*k)
if who[0]!='m':   # 확정한 몸매로 되돌린다: 가슴과 몸통을 옷 겉면 3mm 안쪽에 다시 붙인다. 솔기 골만 고르게
    c0=src['P']; am_=W[:,[i for i,g in enumerate(gn) if g[:8] in('upperarm','lowerarm') or g[:4] in('hand','inde','midd','ring','pink','thum')]].sum(1); tm=np.clip((.12-am_)/.10,0,1)*np.clip((c0[:,2]-1.02)/.05,0,1)*np.clip((1.45-c0[:,2])/.05,0,1); tm=lap(tm[:,None],5)
    for it in range(8):
        n=lap(normal(P),3); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-9; d=np.zeros(N); g_=np.zeros(N)
        for i in np.where(tm[:,0]>.01)[0]:
            b_=None
            for q in (1,-1):
                h=suit.ray_cast(Vector(P[i]-n[i]*q*.002),Vector(n[i]*q),.05)
                if h[0] is not None and h[1].dot(Vector(n[i]))>.2 and (b_ is None or abs(h[3]-.002)<abs(b_)): b_=q*(h[3]-.002)
            if b_ is not None: d[i]=b_-.003; g_[i]=1
        k=7 if it<5 else 4; d=lap((d*g_)[:,None],k)/(lap(g_[:,None],k)+1e-3)*np.clip(lap(g_[:,None],k)*2,0,1); P=merge(P+n*d*tm*.9)
# 목: 머리 그물의 목 겉면에 붙인다
n=normal(P); D=np.zeros((N,3)); ok=np.zeros(N)
good=[f for f in HF if min(HV[i][2] for i in f)>zneck+.028]; head=BVHTree.FromPolygons(HV.tolist(),good)
for i in np.where((P[:,2]>zneck+.024)&(P[:,2]<zneck+.12)&(np.abs(P[:,0])<.14)&(hand<.1))[0]:
    h=head.find_nearest(Vector(P[i]),.06)
    if h[0] is not None and h[1].dot(Vector(n[i]))>.3: D[i]=np.array(h[0])-P[i]-n[i]*.0008; ok[i]=1
if ok.any(): w=lap(ok[:,None],10); D=lap(D*ok[:,None],10)/(w+1e-3)*np.clip(w*2,0,1)*(ok[:,None]*.0+1)*np.clip((P[:,2:3]-zneck+.045)/.07,0,1); P=P+D
np.savez(S+f'under/{who}_body.npz',P=P,F=F,uv=UV,W=W,gn=np.array(gn),cls=cls,zneck=zneck,jn=np.array(list(JN)),jp=np.array(list(JN.values())),HV=HV)
d=[suit.find_nearest(Vector(p))[3] for p in P[::20]]; print('Q',who,'옷까지 거리 가운데/95%',np.round(np.percentile(d,[50,95])*1000,1),'mm, 목 이음',round(float(zneck),3),'머리점',int(cls.sum()))
# 확인 그림(민소매/스포츠 브라 자리를 칠해서)
me=bpy.data.meshes.new('b'); keep=[tuple(int(x) for x in f) for f in F if P[f,2].max()<zneck+.05]; me.from_pydata(P.tolist(),[],keep); ob=bpy.data.objects.new('b',me); bpy.context.collection.objects.link(ob)
for m,c in (('skin',(.75,.52,.42,1)),('cloth',(.05,.055,.065,1))): x=bpy.data.materials.new(m); x.diffuse_color=c; me.materials.append(x)
ch=JN['spine_04'][2]; hz=JN['pelvis'][2]
for p in me.polygons:
    c=p.center; arm=abs(c.x)>JN['upperarm_l'][0]*.86 and c.z>hz-.2; p.material_index=1 if (c.z<hz+.06 and not (hand[p.vertices[0]]>.01 or arm)) or (not arm and c.z<JN['neck_01'][2]-.09 and (who[0]=='m' or c.z>JN['spine_03'][2]+.03)) else 0; p.use_smooth=True
for o in bpy.data.objects:
    if o.type=='MESH' and o.name!='b': o.hide_render=o.name.split('_LOD')[0]=='Mesh_Wear' or '_LOD' in o.name
s=bpy.context.scene; s.render.engine='BLENDER_WORKBENCH'; s.display.shading.light='STUDIO'; s.display.shading.color_type='MATERIAL'; s.render.resolution_x,s.render.resolution_y=640,900; cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam; cam.data.lens=70; s.world=bpy.data.worlds.new('w')
import os,time,atexit
while True:   # 그림은 한 번에 하나만 그린다(그래픽 드라이버가 겹치면 죽는다)
    try: os.mkdir(S+'under/draw.lock'); break
    except FileExistsError: time.sleep(.3)
atexit.register(lambda: os.path.isdir(S+'under/draw.lock_') and os.rmdir(S+'under/draw.lock'))
for i,a in enumerate((-90,-50,0,90)):
    a=math.radians(a); c=Vector((0,0,hz+.27)); cam.location=c+Vector((math.cos(a),math.sin(a),.03))*2.6; cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler(); s.render.filepath=S+f'under/{who}_f{i}.png'; bpy.ops.render.render(write_still=True)

os.rmdir(S+'under/draw.lock')
