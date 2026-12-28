"""허리에 묶은 작업복. blender -b -P tied.py -- 사람 → under/<사람>_tied.fbx (Mesh_WearTied_LOD1/3 대신 crew_bare가 읽을 이름으로)
속몸(살) + 붙는 윗옷(남 민소매, 여 스포츠 브라) + 허리 아래 작업복 + 허리에 감아 앞에서 묶은 소매 + 뒤로 늘어진 윗도리"""
import bpy,sys,math,json,os,time,numpy as np
from mathutils import Vector,Matrix,noise
from mathutils.bvhtree import BVHTree
S='C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/'; who=sys.argv[sys.argv.index('--')+1]; man=who[0]=='m'; CREW=S+(f'mh/uproj/Assets/World/Characters/Crew/{who}/{who}.fbx' if man else f'under/src/{who}.fbx')
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=CREW); rig=next(o for o in bpy.data.objects if o.type=='ARMATURE'); J={b.name:np.array(rig.matrix_world@b.head_local) for b in rig.data.bones}
Z=np.load(S+f'under/{who}_body.npz',allow_pickle=True); P=Z['P']; F=Z['F']; UV=Z['uv']; W=Z['W'].astype(float); gn=[str(x) for x in Z['gn']]; cls=Z['cls']; C=np.load(S+'mh/body2/m1_n3.npz',allow_pickle=True); C0=C['P'].astype(float) # 선은 모두 주인공 몸(같은 그물)의 자리에서 긋는다
UV=np.array(UV,float); fa=UV[...,0].mean(1)<1; q_=P[F[fa]]; an=np.arctan2(q_[...,0],-(q_[...,1]-J['neck_01'][1])); an=an[:,:1]+(an-an[:,:1]+np.pi)%(2*np.pi)-np.pi; UV[fa]=np.stack([.5+np.clip(an/(2*np.pi)*.24,-.134,.134),.195+np.clip((q_[...,2]-J['neck_01'][2]+.03)*.5,-.07,.07)],2)   # 목 둘레를 펼쳐, 장화에 가려 안 쓰는 발 자리에 둔다
BP={str(a):str(b) for a,b in zip(C['bn'],C['bp'])}
def own(n):
    while n and n not in J: n=BP.get(n)
    return n or 'pelvis'
to=[own(g) for g in gn]; gn=sorted(set(to)); W=np.stack([W[:,[i for i,t in enumerate(to) if t==g]].sum(1) for g in gn],1); zn=float(Z['zneck']); hz=J['pelvis'][2]; zw=hz+(.075 if man else .055); rng=np.random.default_rng(sum(map(ord,who)))
arm=W[:,[i for i,g in enumerate(gn) if g[:8] in('upperarm','lowerarm') or g[:4] in('hand','inde','midd','ring','pink','thum')]].sum(1)
Wn=W/W.sum(1,keepdims=True)
def clip(f,P,F,UV,W):
    """f>0 쪽만 남긴다. 가장자리는 삼각형을 잘라 매끈하게."""
    s=f[F]>0; c=s.sum(1); n=len(P); ed={}; ex=[]; T=[tuple(t) for t in F[c==3]]; U=[u for u in UV[c==3]]
    def e(i,j):
        k=(min(i,j),max(i,j))
        if k not in ed: a,b=k; ed[k]=n+len(ex); ex.append((a,b,f[a]/(f[a]-f[b])))
        return ed[k]
    for t in np.where((c==1)|(c==2))[0]:
        g=s[t]; r=int(np.where(g==(c[t]==1))[0][0]); i,j,k=[int(x) for x in np.roll(F[t],-r)]; a,b,d=np.roll(UV[t],-r,0); x,y=e(i,j),e(i,k); ux=a+(b-a)*(f[i]/(f[i]-f[j])); uy=a+(d-a)*(f[i]/(f[i]-f[k]))
        if c[t]==1: T.append((i,x,y)); U.append(np.array([a,ux,uy]))
        else: T+=[(x,j,k),(x,k,y)]; U+=[np.array([ux,b,d]),np.array([ux,d,uy])]
    ex=np.array(ex) if ex else np.zeros((0,3)); a,b,t=ex[:,0].astype(int),ex[:,1].astype(int),ex[:,2:3]; P2=np.vstack([P,P[a]+(P[b]-P[a])*t]); W2=np.vstack([W,W[a]+(W[b]-W[a])*t]); T=np.array(T); use,inv=np.unique(T.ravel(),return_inverse=True); return P2[use],inv.reshape(-1,3),np.array(U),W2[use]
def vn(P,F):
    q=np.unique(np.round(P,5),axis=0,return_inverse=True)[1].ravel(); n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); o=np.stack([np.bincount(q[F].ravel(),np.repeat(n[:,k],3),q.max()+1) for k in range(3)],1); return (o/(np.linalg.norm(o,axis=1,keepdims=True)+1e-12))[q]
sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
smin=lambda a,b,k:(lambda h:b*(1-h)+a*h-k*h*(1-h))(np.clip(.5+.5*(b-a)/k,0,1))
# ---------- 윗옷 선 (주인공 몸 자리) ----------
def split(k,arrs,F,UV):
    """고른 삼각형을 넷으로 나눈다. 이웃의 틈은 셋/둘로 나눠 메운다."""
    n=len(arrs[0]); ed={}; new=[]; T=[]; U=[]; mark=set()
    for t in np.where(k)[0]:
        for a,b in ((0,1),(1,2),(2,0)): i,j=int(F[t][a]),int(F[t][b]); mark.add((min(i,j),max(i,j)))
    def m(i,j):
        q=(min(i,j),max(i,j))
        if q not in ed: ed[q]=n+len(new); new.append(q)
        return ed[q]
    for t in range(len(F)):
        v=[int(x) for x in F[t]]; u=UV[t]; h=[(min(v[a],v[b]),max(v[a],v[b])) in mark for a,b in((0,1),(1,2),(2,0))]; c=sum(h)
        if c==0: T.append(v); U.append(u); continue
        M=[(u[a]+u[b])/2 for a,b in((0,1),(1,2),(2,0))]; X=[m(v[a],v[b]) if h[e] else None for e,(a,b) in enumerate(((0,1),(1,2),(2,0)))]
        if c==3: T+=[[v[0],X[0],X[2]],[X[0],v[1],X[1]],[X[2],X[1],v[2]],[X[0],X[1],X[2]]]; U+=[[u[0],M[0],M[2]],[M[0],u[1],M[1]],[M[2],M[1],u[2]],[M[0],M[1],M[2]]]; continue
        r_=[e for e in range(3) if h[e]][0] if c==1 else [e for e in range(3) if not h[e]][0]; R=lambda A:[A[(r_+q)%3] for q in range(3)]; vv,uu,XX,MM=R(v),R(list(u)),R(X),R(M)
        if c==1: T+=[[vv[0],XX[0],vv[2]],[XX[0],vv[1],vv[2]]]; U+=[[uu[0],MM[0],uu[2]],[MM[0],uu[1],uu[2]]]
        else: T+=[[vv[0],vv[1],XX[1]],[vv[0],XX[1],XX[2]],[XX[1],vv[2],XX[2]]]; U+=[[uu[0],uu[1],MM[1]],[uu[0],MM[1],MM[2]],[MM[1],uu[2],MM[2]]]
    e=np.array(new); return [np.concatenate([A,(A[e[:,0]]+A[e[:,1]])/2]) for A in arrs],np.array(T),np.array(U,float)
def line(C0,P,arm,cls):
    x,y,z=np.abs(C0[:,0]),C0[:,1],C0[:,2]
    if True: ju=J['upperarm_l']; x=np.abs(P[:,0])*(.195/ju[0]); z=1.491+(P[:,2]-ju[2])*((1.491-1.262)/(ju[2]-zb) if not man else 1.05)   # 여자: 매끈한 선이 나오게 몸 위의 자리를 바로 쓴다
    back=sm(-.03,.05,y); ztop=J['neck_01'][2]-.012
    if man: z0=1.415+.085*back; wide=.094; hole=np.interp(z,[1.0,1.33,1.37,1.42,1.48,1.56],[.40,.30,.185,.152,.140,.140])
    else: z0=1.392+.05*back; wide=.080; hole=np.interp(z,[1.0,1.325,1.36,1.41,1.48,1.56],[.40,.30,.172,.142,.127,.124])
    open_=z0+7*x**2-z; f=-smin(-open_,-(x-wide),.02); f=smin(f,hole-x,.010); f=smin(f,(.22-arm)*.12,.012) if man else smin(f,(.12+.10*sm(zb+.045,zb+.095,P[:,2])-arm)*.16,.030); f=smin(f,(P[:,2]-(zw-.035)) if man else P[:,2]-(0 if man else zb),.006)
    f=np.where((np.abs(P[:,0])<.062),smin(f,ztop+(.045 if man else .02)-P[:,2],.006),f); return np.where(cls>.5,-1,f)
if not man: sel=(np.abs(C0[:,2]-1.262)<.012)&(arm<.1)&(cls==0); zb=np.median(P[sel,2])
GV=lambda P:np.zeros(len(P))
if not man:   # 가슴 사이 골: 옆에서 본 크기는 그대로 두고 안쪽 면만 둥글게 파고든다. 위로 갈수록 얕아져 가슴뼈로 이어진다
    fr=(arm<.1)&(P[:,1]<0)&(np.abs(P[:,0])<.09)&(P[:,2]>J['upperarm_l'][2]-.2)&(P[:,2]<J['upperarm_l'][2]); zp=P[fr][np.argmin(P[fr][:,1]),2]; cf=cls.astype(float)
    for rep in range(2):
        k_=(np.abs(P[F,0]).min(1)<.058)&(P[F,1].max(1)<0)&(P[F,2].min(1)<zp+.10)&(P[F,2].max(1)>zp-.08); (C0,P,Wn,arm,cf),F,UV=split(k_,[C0,P,Wn,arm,cf],F,UV)
    cls=cf>.5
    def GV(P):
        w=.050+.006*sm(zp-.02,zp+.06,P[:,2]); x=np.sqrt(P[:,0]**2+.0022**2); t=np.clip((w-x)/w,0,1); return (1-np.sqrt(1-np.minimum(t,.999)**2))*sm(zp+.092,zp+.012,P[:,2])*sm(zp-.075,zp-.030,P[:,2])*(P[:,1]<0)
g0=GV(P); PS=P.copy(); PS[:,1]+=.036*g0; print('Q 골',who,'깊이',round(float((.036*g0).max())*1000,1),'mm')
B_=dict(P=PS,F=F,UV=UV,Wn=Wn,cls=cls,arm=arm,C0=C0); P=P.copy(); P[:,1]+=.015*g0
f=line(C0,P,arm,cls); ccls=cls.astype(float)
for rep in range(3):
    near=(np.abs(f[F]).min(1)<[.03,.012,.006][rep])|((f[F]>0).any(1)&(f[F]<=0).any(1)); (C0,P,Wn,arm,ccls),F,UV=split(near&(ccls[F].max(1)<.5)&(P[F,2].min(1)>hz),[C0,P,Wn,arm,ccls],F,UV); f=line(C0,P,arm,ccls)
N=vn(P,F); _a=[i for i,g in enumerate(gn) if g[:8] in('upperarm','lowerarm')]; Wt=Wn.copy(); Wt[:,_a]*=1 if man else (.25+.75*sm(J['upperarm_l'][2]-.09,J['upperarm_l'][2]-.03,P[:,2]))[:,None]; Wt/=Wt.sum(1,keepdims=True); PP,FF,UU,WW=clip(f,P,F,UV,Wt); PP0=PP.copy(); n00=vn(PP,FF)
# 가장자리는 도톰한 단, 나머지는 살에서 2.4mm. 여자는 가슴 사이 골을 천이 건너간다
bnd=np.sort(np.concatenate([FF[:,[0,1]],FF[:,[1,2]],FF[:,[2,0]]]),1); from mathutils.kdtree import KDTree as K_; k_=K_(len(PP)); [k_.insert(p,i) for i,p in enumerate(PP)]; k_.balance(); q=np.arange(len(PP))
for i in range(len(PP)):   # 등솔기처럼 살짝 벌어진 이음매도 한 점으로 본다 (0.6mm)
    r=min(q[x[1]] for x in k_.find_range(PP[i],.0006 if abs(PP[i,0])<.002 else .00002)); q[i]=min(q[i],r)
q=np.unique(q,return_inverse=True)[1].ravel(); eq=np.sort(q[bnd],1); eq=eq[eq[:,0]!=eq[:,1]]; ue,ct=np.unique(eq,axis=0,return_counts=True); rimq=np.unique(ue[ct==1]); cq=np.stack([np.bincount(q,PP[:,c])/np.bincount(q) for c in range(3)],1)[rimq]; bz=PP[(np.abs(PP[:,0])<.02)&(PP[:,1]>np.median(PP[:,1])),2]; rimq=rimq[~((np.abs(cq[:,0])<.012)&(cq[:,1]>np.median(PP[:,1]))&(cq[:,2]<bz.max()-.03)&(cq[:,2]>bz.min()+.03))]; from mathutils.kdtree import KDTree
kd=KDTree(len(rimq)); first={}; [first.setdefault(int(a),i) for i,a in enumerate(q)]; [kd.insert(PP[first[int(a)]],i) for i,a in enumerate(rimq)]; kd.balance(); rd=np.array([kd.find(p)[2] for p in PP]); n=vn(PP,FF); nq=q.max()+1
nb=np.concatenate([ue,ue[:,::-1]]); dg=np.bincount(nb[:,0],minlength=nq)[:,None]
def vm(PP):   # 솔기에서 갈라진 점도 같은 쪽으로 밀리게 노멀을 합친다
    a=vn(PP,FF); a=np.stack([np.bincount(q,a[:,c],nq) for c in range(3)],1)[q]; return a/(np.linalg.norm(a,axis=1,keepdims=True)+1e-12)
def upright(PP):   # 등 한가운데에서 안팎이 뒤집힌 면을 바로 세운다
    global FF,UU
    c=PP[FF].mean(1); fn=np.cross(PP[FF[:,1]]-PP[FF[:,0]],PP[FF[:,2]]-PP[FF[:,0]]); ln=np.linalg.norm(fn,axis=1)+1e-15; b=(np.abs(c[:,0])<.03)&(c[:,1]>np.median(PP[:,1]))&(fn[:,1]/ln<-.3)&(c[:,2]<np.percentile(PP[:,2],80)); FF=FF.copy(); UU=np.array(UU).copy(); FF[b]=FF[b][:,::-1]; UU[b]=UU[b][:,::-1]; print('Q 뒤집힌 면',who,int(b.sum()))
if man: upright(PP)
n=vm(PP)
def sq(A,k):
    a=np.stack([np.bincount(q,A[:,c],nq)/np.bincount(q,minlength=nq) for c in range(A.shape[1])],1)
    for _ in range(k): a=.5*a+.5*np.stack([np.bincount(nb[:,0],a[nb[:,1],c],nq) for c in range(A.shape[1])],1)/dg
    return a[q]
if True:
    s_=sq(PP,140)
    if man: b_=np.clip((PP[:,1]-np.median(PP[:,1]))/.04,0,1)[:,None]; s_=s_*(1-b_)+sq(PP,700)*b_   # 등골은 천이 건너간다
    d=((s_-PP)*n).sum(1); on=sm(0,.02,rd); PP=PP+n*(np.clip(d,0,.03)*on)[:,None]; n=vm(PP)
def drape(PP):
    tb=BVHTree.FromPolygons(B_['P'].tolist(),B_['F'][B_['arm'][B_['F']].max(1)<.12].tolist()); y0=np.mean([np.percentile(PP[:,1],2),np.percentile(PP[:,1],98)]); za=J['upperarm_l'][2]-.10; zs=np.arange(zw-.06,za+.04,.006)[::-1]; nt=144; th=np.arange(nt)/nt*2*np.pi; D=np.stack([np.sin(th),-np.cos(th)],1); R0=np.zeros((len(zs),nt))
    for i,z in enumerate(zs):
        for j in range(nt):
            h=tb.ray_cast(Vector((D[j,0]*.5,y0+D[j,1]*.5,z)),Vector((-D[j,0],-D[j,1],0)),.5); R0[i,j]=.5-h[3] if h[0] is not None else np.nan
        k=~np.isnan(R0[i]); R0[i]=np.interp(np.arange(nt),np.arange(nt)[k],R0[i][k],period=nt)
        q=D*R0[i][:,None]; H=q[:,None,:]*0; best=R0[i].copy()   # 볼록 껍질: 이웃한 두 점을 잇는 줄이 더 바깥이면 그 줄을 따른다
        for w_ in range(2,34):
            a,b=np.roll(q,w_,0),np.roll(q,-w_,0); e=b-a; den=D[:,0]*e[:,1]-D[:,1]*e[:,0]; rr=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/np.where(np.abs(den)<1e-6,1e-6,den); best=np.maximum(best,np.where((rr>0)&(rr<.4),rr,0))
        R0[i]=best
    R1=R0.copy()
    for i in range(1,len(zs)): R1[i]=np.maximum(R0[i],R1[i-1]-.006*.16)
    from math import pi
    for _ in range(3): R1=(np.roll(R1,1,1)+2*R1+np.roll(R1,-1,1))/4; R1[1:-1]=(R1[:-2]+2*R1[1:-1]+R1[2:])/4
    tuck=np.exp(-np.maximum(0,zs-(zw+.034))/.030)[:,None]; bl=np.exp(-((zs-(zw+.066))/.022)**2)[:,None]; R1=R1*(1-tuck)+(np.maximum(R0+.004,0))*tuck
    sd=rng.random()*40; Fo=np.array([[noise.noise((math.sin(a)*3.2+sd,math.cos(a)*3.2,(z-zw)*4+a*.0)) for a in th] for z in zs]); Di=np.array([[noise.noise(((math.sin(a)*1.6+(z-zw)*4.5)*2.6+sd*2,math.cos(a)*2.2+(z-zw)*2.5,sd)) for a in th] for z in zs])
    low=np.clip(1-(zs-zw)/.24,0,1)[:,None]; R1=R1+.0045+bl*(.007+.010*np.abs(Fo))+low*(.0075*Fo)*(1-tuck*.6)+(1-low*.4)*.0032*Di
    p=PP.copy(); d=p[:,:2]-[0,y0]; rr=np.hypot(d[:,0],d[:,1]); a=np.mod(np.arctan2(d[:,0],-d[:,1]),2*np.pi)/(2*np.pi)*nt; zi=np.clip((zs[0]-p[:,2])/.006,0,len(zs)-1.001); i=zi.astype(int); j=a.astype(int)%nt; u,v=zi-i,a-a.astype(int); g=lambda A:(A[i,j]*(1-v)+A[i,(j+1)%nt]*v)*(1-u)+(A[i+1,j]*(1-v)+A[i+1,(j+1)%nt]*v)*u
    fade=sm(za+.02,za-.07,p[:,2]) if False else np.clip((za+.02-p[:,2])/.09,0,1); fade=fade*fade*(3-2*fade); fade*=np.clip(rd/.02,0,1)*.7+.3; add=np.maximum(g(R1)-rr,-.001)*fade; p[:,:2]+=d/rr[:,None]*add[:,None]; print('Q 천 띄움',who,'중간',round(float(np.median(add))*1000,1),'최대',round(float(add.max())*1000,1),'mm'); return p
if man: PP=drape(PP); n=vm(PP)
else:   # 가슴 아래 넓은 고무단
    zq=PP[:,2]-zb; band=sm(-.004,.002,zq)*sm(.040,.036,zq); PP=PP+n*(.0021*band-.0011*np.exp(-((zq-.0395)/.0022)**2)+.0009*np.exp(-((zq-.031)/.0016)**2))[:,None]; n=vm(PP)
_w=sm(J['upperarm_l'][2]-.045,J['upperarm_l'][2]+.005,PP0[:,2])[:,None]; PP=PP*(1-_w)+(PP0+n00*.0014)*_w; n=vm(PP)   # 어깨 위는 접히지 않게 살 모양을 그대로 따른다
if man:   # 등골 위 천: 양옆을 곧게 이어 갈라진 이음매와 깊은 골을 없앤다
    wb=np.clip((.075-np.abs(PP0[:,0]))/.03,0,1)[:,None]*(PP0[:,1]>np.median(PP0[:,1]))[:,None]; PP[:,[0,2]]=PP[:,[0,2]]*(1-wb)+PP0[:,[0,2]]*wb   # 골에서 옆으로 밀려 서로 넘어간 점을 제자리로
    ym=np.median(PP[:,1]); bk=(PP[:,1]>ym); sd2=bk&(np.abs(PP[:,0])>.034)&(np.abs(PP[:,0])<.060); zz_=np.arange(PP[:,2].min(),PP[:,2].max(),.01); yy_=np.array([np.average(PP[sd2,1],weights=np.exp(-((PP[sd2,2]-z)/.012)**2)+1e-12) for z in zz_]); w_=np.clip((.050-np.abs(PP[:,0]))/.034,0,1); w_=w_*w_*(3-2*w_)*bk*np.clip((PP0[bk][:,2].max()-PP0[:,2])/.05,0,1); yt=np.interp(PP[:,2],zz_,yy_)+.002; PP[:,1]=PP[:,1]*(1-w_)+np.maximum(yt,PP[:,1]-.02)*w_; upright(PP); n=vm(PP)
thick=.0024+.0013*(np.exp(-((rd-.006)/.0035)**2))+.0006*np.exp(-((rd-.016)/.002)**2); PP=PP+n*thick[:,None]
def obj(name,V,F,mats,uv=None,W=None,groups=None,mi=None):
    me=bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(),[],np.asarray(F).tolist()); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o)
    for m in mats: me.materials.append(m)
    if uv is not None: l=me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv',np.asarray(uv,float).ravel())
    if mi is not None: me.polygons.foreach_set('material_index',np.asarray(mi,int))
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if W is not None:
        for k,g in enumerate(groups):
            on=np.nonzero(W[:,k]>.003)[0]
            if len(on): vg=o.vertex_groups.new(name=g); [vg.add([int(i)],float(W[i,k]),'REPLACE') for i in on]
    me.update(); return o
def mat(n,c): m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); return m
MS,MT,MJ,ML=mat('TiedSkin',(.72,.5,.4)),mat('TiedTop',(.045,.05,.06)),mat('TiedCloth',dict(m1=(.10,.14,.19),m2=(.16,.14,.08),w1=(.09,.11,.07),w2=(.28,.22,.15),a1=(.55,.55,.52))[who]),mat('TiedLining',(.05,.052,.06))
# 살: 허리 위만. 윗옷 안쪽 깊은 곳은 뺀다
P,F,UV,Wn,cls,arm=[B_[k] for k in('P','F','UV','Wn','cls','arm')]; W=Wn; zc=max(zn+.055,J['neck_01'][2]+.02)+(.016 if who=='m1' else 0); cut_=.006 if who=='m1' else .014; c0_=B_['C0']; neckc=(np.hypot(c0_[:,0],c0_[:,1]+.02)<.10)&(c0_[:,2]>1.52); ins=line(B_['C0'],P,arm,cls.astype(float))-.007-(.05*(np.abs(P[:,0])<.05) if not man else 0); k=((P[F,2].max(1)>zw-.05)|(arm[F].max(1)>.2))&(P[F,2].min(1)>.45)&~(ins[F]>0).all(1)&~(cls[F].astype(bool)&(P[F,2]>zc-.01)).all(1)&~(P[F,2].min(1)>zc+.008); hi=(P[F,2].max(1)<zw+.6); hip=W[:,[i for i,g in enumerate(gn) if g[:4] in('thig','calf','foot','ball')]].sum(1); k&=~((P[F,2].max(1)<zw-.03)&(arm[F].max(1)<.2))
_h=bpy.data.objects['Mesh_Head']; 
if who=='m2':   # 목이 너무 가늘다: 턱 아래만 굵게
    a0=np.array([(_h.matrix_world@v.co)[:] for v in _h.data.vertices]); nk=np.abs(a0[:,2]-zc)<.008; cc=a0[nk].mean(0); iw=_h.matrix_world.inverted()
    for v,p in zip(_h.data.vertices,a0):
        t=float(sm(zc+.062,zc+.012,p[2]))
        if t>0: g=1+.24*t; v.co=iw@Vector((cc[0]+(p[0]-cc[0])*g,cc[1]+(p[1]-cc[1])*(1+.16*t),p[2]))
_h.data.calc_loop_triangles(); hv=np.array([_h.matrix_world@v.co for v in _h.data.vertices]); ht=BVHTree.FromPolygons(hv.tolist(),[t.vertices[:] for t in _h.data.loop_triangles]); P=P.copy(); neckv=(np.hypot(c0_[:,0],c0_[:,1]+.02)<.15)&(c0_[:,2]>1.42)&(arm<.05)&(P[:,2]>zc-.17); cy=np.array([0,np.mean(P[(np.hypot(c0_[:,0],c0_[:,1]+.02)<.115)&(np.abs(P[:,2]-zc)<.012),1])]); nb_=BVHTree.FromPolygons(P.tolist(),F[neckv[F].any(1)].tolist())
def rr_(t_,a,z,far=.2):
    d_=Vector((math.sin(a),-math.cos(a),0)); h=t_.ray_cast(Vector((cy[0],cy[1],z)),d_,far); return h[3] if h[0] is not None else None
zs_=[zc+.012-(.012+cut_-.005)/8*q for q in range(9)]; G_=np.zeros((9,72))
for i_,z_ in enumerate(zs_):
    for a_ in range(72):
        A,B=rr_(ht,a_*math.pi/36,z_),rr_(nb_,a_*math.pi/36,z_); G_[i_,a_]=np.nan if A is None or B is None else A-.0003-B
print('Q 목둘레',who,'높이',round(zc,3),'머리',[round(float(np.nanmean([rr_(ht,a_*math.pi/12,zc+.05-.01*q) or np.nan for a_ in range(24)]))*1000) for q in range(10)],'몸',[round(float(np.nanmean([rr_(nb_,a_*math.pi/12,zc+.05-.01*q) or np.nan for a_ in range(24)]))*1000) for q in range(14)]); G_=np.where(np.abs(G_)>.040,np.nan,G_); mid=np.nanmedian(G_,1); G_=np.where(np.isnan(G_),np.where(np.isnan(mid),0,mid)[:,None],G_)
for _ in range(8): G_=(np.roll(G_,1,1)+2*G_+np.roll(G_,-1,1))/4
for i in np.where(neckv)[0]:
    o_=P[i]-[cy[0],cy[1],P[i,2]]; ln_=math.hypot(o_[0],o_[1])
    if ln_<1e-4: continue
    a_=(math.atan2(o_[0],-o_[1])/(math.pi/36))%72; j_=int(a_)%72; w_=a_-int(a_); zi=min(max((zs_[0]-P[i,2])/(zs_[0]-zs_[1]),0),7.999); q_=int(zi); e_=zi-q_; g_=(G_[q_,j_]*(1-w_)+G_[q_,(j_+1)%72]*w_)*(1-e_)+(G_[q_+1,j_]*(1-w_)+G_[q_+1,(j_+1)%72]*w_)*e_
    t=float(sm(zc-.16,zc-cut_+.004,P[i,2])*(1-sm(.078,.108,ln_))); P[i,:2]+=o_[:2]/ln_*(g_*t-.005*float(sm(zc-cut_+.003,zc-cut_+.012,P[i,2])))
print('Q 목 틈',who,round(float(np.median(G_))*1000,1),round(float(np.abs(G_).max())*1000,1),'mm')
use,iv=np.unique(F[k].ravel(),return_inverse=True); skin=obj('skin',P[use],iv.reshape(-1,3),[MS],UV[k],Wn[use],gn); top=obj('top',PP,FF,[MT],UU,WW,gn)
# 허리 아래 작업복
wear=bpy.data.objects['Mesh_Wear_LOD0']; me=wear.data; me.calc_loop_triangles(); WV=np.array([wear.matrix_world@v.co for v in me.vertices]); WF=np.array([t.vertices[:] for t in me.loop_triangles]); WL=np.array([t.loops[:] for t in me.loop_triangles]); wm=np.array([t.material_index for t in me.loop_triangles]); uvl=np.empty(len(me.loops)*2); me.uv_layers[0].data.foreach_get('uv',uvl); uvl=uvl.reshape(-1,2)
wg=[g.name for g in wear.vertex_groups]; WWt=np.zeros((len(WV),len(wg)))
for v in me.vertices:
    for g in v.groups: WWt[v.index,g.group]=g.weight
WWt/=WWt.sum(1,keepdims=True)+1e-9; warm=WWt[:,[i for i,g in enumerate(wg) if g[:8] in('upperarm','lowerarm') or g[:4] in('hand','inde','midd','ring','pink','thum')]].sum(1); wh=(zw+.012)-WV[:,2]-.02*np.clip(-WV[:,1]/.12,-1,1); wh=np.where(warm>.25,-1,wh); isbody=np.array([not any(s in (m.name if m else '').lower() for s in('panel','hand','skin')) for m in me.materials])[wm]
LP,LF,LU,LW=clip(wh,WV,WF[isbody],uvl[WL[isbody]],WWt); legm=bpy.data.materials.get(me.materials[int(wm[isbody][0])].name); low=obj('low',LP,LF,[legm],LU,LW,wg); tree=BVHTree.FromPolygons(LP.tolist(),LF.tolist()); bt=BVHTree.FromPolygons(P.tolist(),F[~cls[F].astype(bool).any(1)&(arm[F].max(1)<.1)].tolist()); ax=np.array([0,np.mean([WV[(np.abs(WV[:,2]-zw)<.02)&(warm<.1),1].min(),WV[(np.abs(WV[:,2]-zw)<.02)&(warm<.1),1].max()])])
def rad(th,z):
    """허리 축에서 겉면까지. th: 앞=0, 사람의 왼쪽(+X)=90도."""
    d=Vector((math.sin(th),-math.cos(th),0)); best=0
    for t in (tree,bt):
        h=t.ray_cast(Vector((ax[0],ax[1],z))+d*.5,-d,.5)
        if h[0] is not None: best=max(best,.5-h[3])
    return best or .12
def at(th,z,out): r=rad(th,z)+out; return np.array([ax[0]+math.sin(th)*r,ax[1]-math.cos(th)*r,z])
def body(th,z):
    d=Vector((math.sin(th),-math.cos(th),0)); h=bt.ray_cast(Vector((ax[0],ax[1],z))+d*.5,-d,.5); return .5-h[3] if h[0] is not None else rad(th,z)
def lean(th,z): return max(-.8,min(.8,(body(th,z+.035)-rad(th,z-.02))/.055))   # 위로 갈수록 안쪽으로 기운 만큼
# ---------- 소매: 길을 따라 납작한 관을 쓸고 간다 ----------
def smooth(A,k):
    for _ in range(k): B=A.copy(); B[1:-1]=.25*A[:-2]+.5*A[1:-1]+.25*A[2:]; A=B
    return A
def resample(A,n):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(A[:,:3],axis=0),axis=1))]; t=np.linspace(0,d[-1],n); return np.stack([np.interp(t,d,A[:,c]) for c in range(A.shape[1])],1),d[-1]
kx=.022*(1 if who in('m1','w2','a1') else -1); tilt=lambda th:-.018*math.cos(th)
def sleeve(side,over,length):
    """점: x,y,z, 바깥 방향 3, 반폭(세로), 반두께"""
    L=[]
    for a in np.linspace(124,16,54): th=math.radians(a)*side; zz=zw+tilt(th)+.004*math.sin(a/17+side); le=lean(th,zz); hid=float(sm(100,120,a)); wide_=-float(sm(35,70,a)); L.append(np.r_[at(th,zz-.012*hid,(.0085+.0025*wide_)*(1-hid)-.006*hid+(.004 if over else 0)),math.sin(th),-math.cos(th),-le,.036*(1-.45*hid),.0115*(1-.5*hid)+.0025*wide_])
    c=at(kx*4,zw+tilt(0),0); o=.030 if over else .018; L.append(np.r_[c+[side*.020,-o,.004],0,-1,0,.026,.0125]); L.append(np.r_[c+[-side*.004,-o-.004,.0],0,-1,0,.020,.014]) # 매듭에서 엇갈려 반대쪽으로 내려간다
    for j,t in enumerate(np.linspace(.12,1,22)):
        zz=zw+tilt(0)-.012-length*t; xx=kx*1.5-side*(.018+.050*t+.012*math.sin(t*4)); r=tree.ray_cast(Vector((xx,-.6,zz)),Vector((0,1,0)),1.2); yy=(r[0].y if r[0] is not None else ax[1]-.1)-.011-(.010 if over else .004)*(1-t)-.022*math.exp(-t*9); L.append(np.r_[xx,yy,zz,0,-1,.12,.021+.017*sm(0,.5,t),.0115-.002*t])
    A=np.array(L); A[:,:3]=smooth(A[:,:3],3); A[:,3:]=smooth(A[:,3:],4); A,ln=resample(A,150); T=np.gradient(A[:,:3],axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); O=A[:,3:6]; O=O-(O*T).sum(1,keepdims=True)*T; O/=np.linalg.norm(O,axis=1,keepdims=True); B=np.cross(T,O); m=40; V=[]; s=np.linspace(0,ln,150); sd=rng.random()*50
    knot=np.exp(-((s-s[int(150*46/70)])/.05)**2)
    for i in range(150):
        for j in range(m):
            a=2*math.pi*j/m; ca,sa=math.cos(a),math.sin(a); h,w=A[i,6],A[i,7]; fold=.0030*math.sin(5*a+s[i]*38+sd)+.0022*math.sin(9*a-s[i]*61+sd*2)+.0035*noise.noise((s[i]*16+sd,ca*1.7,sa*1.7))+.002*noise.noise((s[i]*55+sd,ca*3,sa*3)); fold*=(.7+.6*knot[i]); cuff=s[i]>ln-.035
            if cuff: fold*=.35; h=h*1.03; w=w+.0012
            e=lambda v,p:math.copysign(abs(v)**p,v); V.append(A[i,:3]+B[i]*(e(ca,.85)*h+ca*fold)+O[i]*(e(sa,.8)*w+sa*fold))
    V=np.array(V); Fq=[]; U=[]
    for i in range(149):
        for j in range(m): a,b=i*m+j,i*m+(j+1)%m; Fq.append((a,b,b+m,a+m)); u0,u1=j/m,(j+1)/m; v0,v1=s[i],s[i+1]; U+=[(u0,v0),(u1,v0),(u1,v1),(u0,v1)]
    # 끝은 안으로 말려 들어간 소맷부리
    base=(149)*m; cen=A[-1,:3]; ring=len(V); V=np.vstack([V,cen+(V[base:base+m]-cen)*.80-T[-1]*.002,cen+(V[base:base+m]-cen)*.62-T[-1]*.03]); 
    for r0,r1 in((base,ring),(ring,ring+m)):
        for j in range(m): a,b=j,(j+1)%m; Fq.append((r0+a,r0+b,r1+b,r1+a)); U+=[(j/m,ln),((j+1)/m,ln),((j+1)/m,ln+.01),(j/m,ln+.01)]
    return V,Fq,np.array(U),ln
pieces=[]; Ln=dict(m1=(.27,.24),m2=(.25,.28),w1=(.25,.22),w2=(.22,.25),a1=(.21,.23))[who]; pieces.append(sleeve(1,False,Ln[0])); pieces.append(sleeve(-1,True,Ln[1]))
def loop():
    """매듭을 감는 고리: 위아래로 짧게 돈다."""
    c=at(kx*4,zw+tilt(0),0)+[0,-.023,0]; V=[]; Fq=[]; U=[]; n1,m=36,20; sd=rng.random()*9
    for i in range(n1):
        a=2*math.pi*i/n1; d=np.array([.10*math.sin(a),-math.cos(a),math.sin(a)]); p=c+np.array([.0,-math.cos(a)*.019,math.sin(a)*.029]); d/=np.linalg.norm(d); t=np.array([1.,0,0])
        for j in range(m): b=2*math.pi*j/m; q=.0022*math.sin(4*b+3*a+sd)+.003*noise.noise((math.cos(a)*1.5+sd,math.sin(a)*1.5,b)); V.append(p+t*math.cos(b)*(.019+q)+d*math.sin(b)*(.0075+q))
    for i in range(n1):
        for j in range(m): a,b=i*m+j,i*m+(j+1)%m; e,g=((i+1)%n1)*m+(j+1)%m,((i+1)%n1)*m+j; Fq.append((a,g,e,b)); U+=[(j/m,i/n1*.15),(j/m,(i+1)/n1*.15),((j+1)/m,(i+1)/n1*.15),((j+1)/m,i/n1*.15)]
    return np.array(V),Fq,np.array(U),.15
pieces.append(loop())
sc=bpy.context.scene
# ---------- 허리 뒤에 말린 윗도리: 끊김 없는 두툼한 한 덩어리 ----------
def roll():
    """허리와 바지에 위아래가 이어진 남는 천을 실제로 늘어뜨려 접히게 한다."""
    n1,m=84,30; sd=sum(map(ord,who))*.37; V=[]; Fq=[]; U=[]; pin=[]; s_=0; prev=None; ss=[]; H=.074 if man else .064; sl=.066 if man else .058
    for i in range(n1):
        t=i/(n1-1)*2-1; th=math.pi+math.radians(92)*t; end=float(sm(.72,1.,abs(t))); zz=zw+tilt(th); top=zz+.022*(1-.5*end); bot=zz-H*(1-.45*end)-.008*noise.noise((t*2.7,sd,2)); a0=at(th,top,.006 if man else -.004); a1=at(th,bot,-.003); O=np.array([math.sin(th),-math.cos(th),0])
        if prev is not None: s_+=np.linalg.norm(at(th,zz,.01)-prev)
        prev=at(th,zz,.01); ss.append(s_); k_=sl*(1-.90*end)*(1+.25*noise.noise((t*3.3,sd,7)))
        for j in range(m):
            u=j/(m-1); b=math.sin(math.pi*u); g=.011*b*math.sin(s_*2*math.pi/.075+2.6*noise.noise((s_*7,u*1.2,sd))+u*2.5)+.007*b*noise.noise((s_*16+sd,u*2.5,1)); V.append(a0*(1-u)+a1*u+O*(k_*b**.7+g)); pin.append(j in(0,1,m-1,m-2) or i in(0,n1-1))
    for i in range(n1-1):
        for j in range(m-1): a=i*m+j; Fq.append((a,a+1,a+1+m,a+m)); U+=[(j/(m-1),ss[i]),((j+1)/(m-1),ss[i]),((j+1)/(m-1),ss[i+1]),(j/(m-1),ss[i+1])]
    V=np.array(V); me=bpy.data.meshes.new('sim'); me.from_pydata(V.tolist(),[],Fq); o=bpy.data.objects.new('sim',me); sc.collection.objects.link(o); vg=o.vertex_groups.new(name='pin'); vg.add([k for k,p in enumerate(pin) if p],1,'REPLACE'); cols=[]
    for nm,VV,FF_ in(('c1',LP,LF),*([('c3',PP,FF[(PP[FF,2].max(1)<zw+.16)])] if man else []),('c2',P,F[(arm[F].max(1)<.1)&(P[F,2].max(1)<zw+.14)&(P[F,2].min(1)>zw-.05)])):
        us,iv=np.unique(FF_.ravel(),return_inverse=True); q=bpy.data.meshes.new(nm); q.from_pydata(np.asarray(VV)[us].tolist(),[],iv.reshape(-1,3).tolist()); c=bpy.data.objects.new(nm,q); sc.collection.objects.link(c); c.modifiers.new('k','COLLISION'); c.collision.thickness_outer=.002; c.collision.thickness_inner=.01; c.collision.cloth_friction=25; cols.append(c)
    md=o.modifiers.new('cloth','CLOTH'); k=md.settings; k.quality=7; k.mass=.25; k.tension_stiffness=18; k.compression_stiffness=k.shear_stiffness=9; k.bending_stiffness=16; k.tension_damping=k.compression_damping=8; k.air_damping=2; k.vertex_group_mass='pin'; k.pin_stiffness=5; q=md.collision_settings; q.use_collision=True; q.distance_min=.0025; q.collision_quality=3; q.use_self_collision=True; q.self_distance_min=.004; md.point_cache.frame_start=1; md.point_cache.frame_end=46
    t0=__import__('time').time()
    for f in range(1,47): sc.frame_set(f)
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); X=np.array([v.co[:] for v in e.data.vertices]); print('Q 천 늘어뜨림',who,'움직임',round(float(np.linalg.norm(X-V,axis=1).max())*1000),'mm',round(__import__('time').time()-t0),'초')
    G=X.reshape(n1,m,3)
    for _ in range(3 if man else 4): G[1:-1,1:-1]=.5*G[1:-1,1:-1]+.125*(G[:-2,1:-1]+G[2:,1:-1]+G[1:-1,:-2]+G[1:-1,2:])   # 잔주름은 펴고 굵은 주름만 남긴다
    a_,b_=n1*2,m*2
    def up(A,k):   # 0번 축을 부드러운 곡선으로 두 배 촘촘하게
        x=np.linspace(0,len(A)-1,k); i=np.minimum(x.astype(int),len(A)-2); t=(x-i)[:,None,None]; g=lambda d:A[np.clip(i+d,0,len(A)-1)]; return .5*(2*g(0)+(g(1)-g(-1))*t+(2*g(-1)-5*g(0)+4*g(1)-g(2))*t*t+(3*g(0)-g(-1)-3*g(1)+g(2))*t**3)
    G=up(up(G,a_).transpose(1,0,2),b_).transpose(1,0,2); se=np.interp(np.linspace(0,n1-1,a_),np.arange(n1),ss)
    for _ in range(5): G[1:-1,1:-1]=.6*G[1:-1,1:-1]+.1*(G[:-2,1:-1]+G[2:,1:-1]+G[1:-1,:-2]+G[1:-1,2:])
    Fq=[]; U=[]; vv=np.linspace(0,1,b_)
    for i in range(a_-1):
        for j in range(b_-1): a=i*b_+j; Fq.append((a,a+1,a+1+b_,a+b_)); U+=[(vv[j],se[i]),(vv[j+1],se[i]),(vv[j+1],se[i+1]),(vv[j],se[i+1])]
    for c in cols+[o]: bpy.data.objects.remove(c)
    sc.frame_set(1); return G.reshape(-1,3),Fq,np.array(U),s_
pieces.append(roll())
# ---------- 한 장의 그림으로: 가로 네 칸 ----------
box=[(0,.0,.155,1),(.165,0,.155,1),(.33,0,.10,.3),(.46,0,.54,.62)]; AV=[]; AF=[]; AU=[]; off=0
for (V,Fq,U,ln),(bx,by,bw,bh) in zip(pieces,box): AV.append(V); AF+=[tuple(int(i)+off for i in t) for t in Fq]; off+=len(V); AU.append(np.stack([bx+.004+U[:,0]*(bw-.008),by+.004+U[:,1]/max(U[:,1].max(),1e-6)*(bh-.008)],1))

AV=np.vstack(AV); AU=np.vstack(AU)
kd=KDTree(len(LP)); [kd.insert(p,i) for i,p in enumerate(LP)]; kd.balance(); AW=np.zeros((len(AV),len(wg)))
for i,p in enumerate(AV):
    r=kd.find_n(p,12); w=np.array([1/(x[2]+.01) for x in r]); AW[i]=(LW[[x[1] for x in r]]*w[:,None]).sum(0)/w.sum()
hi_=wg.index('pelvis'); free=np.clip((zw-.03-AV[:,2])/.22,0,1)[:,None]*.72; R=np.zeros_like(AW); R[:,hi_]=1; AW=AW*free+R*(1-free)
tie=obj('tie',AV,AF,[MJ],AU,AW,wg); bm_=__import__('bmesh').new(); bm_.from_mesh(tie.data); __import__('bmesh').ops.recalc_face_normals(bm_,faces=bm_.faces); bm_.to_mesh(tie.data)
hd=bpy.data.objects['Mesh_Head']
if who!='w2':   # 자르기 전에 줄여야 잘린 자리가 톱니가 되지 않는다
    if hd.data.shape_keys: bpy.context.view_layer.objects.active=hd; hd.shape_key_clear()
    n_=sum(len(p.vertices)-2 for p in hd.data.polygons); [hd.modifiers.remove(m) for m in list(hd.modifiers) if m.type!='ARMATURE']; d_=hd.modifiers.new('d','DECIMATE'); d_.ratio=min(1,21000/n_); d_.delimit={'UV'}; bpy.ops.object.select_all(action='DESELECT'); hd.select_set(True); bpy.context.view_layer.objects.active=hd; bpy.ops.object.modifier_move_to_index(modifier='d',index=0); bpy.ops.object.modifier_apply(modifier='d')
b2=__import__('bmesh').new(); b2.from_mesh(hd.data); mw=hd.matrix_world; B2=__import__('bmesh'); iw_=mw.inverted(); B2.ops.bisect_plane(b2,geom=list(b2.verts)+list(b2.edges)+list(b2.faces),plane_co=iw_@Vector((0,0,zc-cut_)),plane_no=(mw.to_3x3().transposed()@Vector((0,0,1))).normalized(),clear_inner=True); b2.to_mesh(hd.data)
for o in (skin,top,low,tie): o.parent=rig; o.matrix_parent_inverse=rig.matrix_world.inverted(); m=o.modifiers.new('Armature','ARMATURE'); m.object=rig
# 손목 단말기: 소매가 없는 만큼 팔에 붙인다
pi_=[i for i,m in enumerate(me.materials) if 'panel' in m.name.lower()][0]; pk=wm==pi_; use,iv=np.unique(WF[pk].ravel(),return_inverse=True); PV=WV[use].copy(); a_=J['lowerarm_r']; b_=J['hand_r']; d_=(b_-a_)/np.linalg.norm(b_-a_); rv=(PV-a_)-((PV-a_)@d_)[:,None]*d_; rl=np.linalg.norm(rv,axis=1); gap=np.median([ (lambda h:h[3] if h[0] is not None else 0)(BVHTree.FromPolygons(P.tolist(),F[(arm[F].min(1)>.5)].tolist()).find_nearest(Vector(p))) for p in PV[rl<np.percentile(rl,12)][:60]]); PV-=rv/rl[:,None]*max(0,gap-.002); pan=obj('panel',PV,iv.reshape(-1,3),[me.materials[pi_]],uvl[WL[pk]],WWt[use],wg); pan.parent=rig; pan.matrix_parent_inverse=rig.matrix_world.inverted(); m=pan.modifiers.new('Armature','ARMATURE'); m.object=rig; print('Q 단말기 틈',round(float(gap)*1000,1),'mm')
# 색을 뽑을 자료: 작업복 천의 자리, 살 점 곁의 머리 피부 자리
c3=LP[LF].mean(1); near=(c3[:,2]<hz+.0)&(c3[:,2]>hz-.32); hme=hd.data; hme.calc_loop_triangles(); hu=np.empty(len(hme.loops)*2); hme.uv_layers[0].data.foreach_get('uv',hu); hu=hu.reshape(-1,2); vu=np.zeros((len(hme.vertices),2)); li=np.empty(len(hme.loops),int); hme.loops.foreach_get('vertex_index',li); vu[li]=hu; HP=np.array([hd.matrix_world@v.co for v in hme.vertices]); kh=KDTree(len(HP)); [kh.insert(p,i) for i,p in enumerate(HP)]; kh.balance()
sk_=np.unique(F[k].ravel()); nn_=[kh.find(P[i]) for i in sk_]; suv=np.zeros((len(P),2)); suv[F[k].ravel()]=UV[k].reshape(-1,2); np.savez(S+f'under/{who}_col.npz',cloth=LU[near].mean(1),suv=suv[sk_],huv=vu[[x[1] for x in nn_]],hd=np.array([x[2] for x in nn_]),skinz=P[sk_],gv=GV(P[sk_]),neckuv=vu[(HP[:,2]<zc+(.024 if who=='m1' else .004))],cheekuv=vu[(np.abs(HP[:,2]-J['head'][2]-.035)<.016)&(np.abs(HP[:,0])>.026)&(np.abs(HP[:,0])<.046)&(HP[:,1]<np.percentile(HP[:,1],25))])
print('Q',who,{o.name:len(o.data.polygons) for o in (skin,top,low,tie)},'허리',round(zw,3)); bpy.ops.wm.save_as_mainfile(filepath=S+f'under/{who}_tied.blend')
# ---------- 확인 그림 ----------
for o in bpy.data.objects:
    if o.type=='MESH' and o.name not in('skin','top','low','tie','panel'): o.hide_render=o.name.split('_LOD')[0]=='Mesh_Wear' or '_LOD' in o.name
legm.diffuse_color=tuple(c*.8 for c in MJ.diffuse_color[:3])+(1,)
s=sc; s.render.engine='BLENDER_WORKBENCH'; s.display.shading.light='STUDIO'; s.display.shading.color_type='MATERIAL'; s.display.shading.show_cavity=True; s.render.resolution_x,s.render.resolution_y=640,900; cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera=cam; cam.data.lens=70; s.world=bpy.data.worlds.new('w'); s.frame_set(1)
while True:
    try: os.mkdir(S+'under/draw.lock'); break
    except FileExistsError: time.sleep(.3)
for i,a in enumerate((-90,-50,0,90)):
    a=math.radians(a); c=Vector((0,0,hz+.24)); cam.location=c+Vector((math.cos(a),math.sin(a),.03))*2.6; cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler(); s.render.filepath=S+f'under/{who}_t{i}.png'; bpy.ops.render.render(write_still=True)
os.rmdir(S+'under/draw.lock')

# ---------- 그늘 굽기, 내보내기 ----------
import addon_utils
for o in bpy.data.objects: o.select_set(False)
s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=24; s.render.bake.margin=12; s.world.light_settings.distance=.07; im=bpy.data.images.new('ao',1024,1024); MJ.use_nodes=True; nt=MJ.node_tree; tx=nt.nodes.new('ShaderNodeTexImage'); tx.image=im; nt.nodes.active=tx
tie.select_set(True); bpy.context.view_layer.objects.active=tie; bpy.ops.object.bake(type='AO'); im.filepath_raw=S+f'under/{who}_ao.png'; im.file_format='PNG'; im.save(); MJ.use_nodes=False
for n in [o.name for o in bpy.data.objects if o.name.startswith('Mesh_Wear')]: bpy.data.objects.remove(bpy.data.objects[n])
def joined(name,want):
    made=[]
    for o in (low,skin,top,tie,pan):
        c=o.copy(); c.data=o.data.copy(); b9=__import__('bmesh').new(); b9.from_mesh(c.data); __import__('bmesh').ops.remove_doubles(b9,verts=b9.verts,dist=2e-5); b9.to_mesh(c.data); b9.free(); bpy.context.collection.objects.link(c); c.data.uv_layers[0].name='UVMap'; t=want.get(o.name)
        if t and len(c.data.polygons)>t:
            tr=c.modifiers.new('t','TRIANGULATE'); d=c.modifiers.new('d','DECIMATE'); n=sum(len(p.vertices)-2 for p in c.data.polygons); d.ratio=t/n; bpy.context.view_layer.objects.active=c; c.select_set(True); [bpy.ops.object.modifier_move_to_index(modifier=x,index=0) for x in('d','t')]; bpy.ops.object.modifier_apply(modifier='t'); bpy.ops.object.modifier_apply(modifier='d'); c.select_set(False)
        made.append(c)
    for o in bpy.data.objects: o.select_set(o in made)
    bpy.context.view_layer.objects.active=made[0]; bpy.ops.object.join(); made[0].name=name; print('Q',who,name,len(made[0].data.polygons)); return made[0]
joined('Mesh_Wear_LOD1',dict(low=16000,skin=24000,top=12000,tie=17000)); joined('Mesh_Wear_LOD3',dict(low=2600,skin=2600,top=900,tie=2200,panel=300)); [bpy.data.objects.remove(o) for o in (low,skin,top,tie,pan)]
for o in bpy.data.objects: o.select_set(o.type in('MESH','ARMATURE'))
bpy.ops.export_scene.fbx(filepath=S+f'under/{who}_tied_mh.fbx',use_selection=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
