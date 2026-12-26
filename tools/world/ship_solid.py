"""배 외판 충돌 조각 3단계(ship_solid_hits.py, ship_solid_air.py 다음) → Source~/ship_solid.json. ShipAssembler.Solid가 붙인다."""
import os
"""보이는 외판 점 → 볼록 조각. 조각 속 어디든 외판에서 DEEP m 안이고, 바깥으로 OUT m 넘게 튀어나오지 않는다(그래서 문이나 경사로 구멍을 덮지 못한다)."""
import numpy as np,json,sys,time
from scipy.spatial import cKDTree,ConvexHull,QhullError
O=(os.environ.get('SHIP_SOLID_TMP','.')+'/'); H=np.load(O+'hits.npz'); rng=np.random.default_rng(1)
TH=.25; DEEP=.65; OUT=.27
i=np.arange(200)+.5; ph=np.arccos(1-2*i/200); th=np.pi*(1+5**.5)*i; DIR=np.stack([np.cos(th)*np.sin(ph),np.sin(th)*np.sin(ph),np.cos(ph)],1)[::2]
def thin(p,n,c):
    k=np.floor(p/c).astype(np.int64)@np.array([1,100003,10000600009]) + (np.argmax(abs(n),1)*2+(n[np.arange(len(n)),np.argmax(abs(n),1)]>0))*7919*10**13; _,u=np.unique(k,return_index=True); return p[u],n[u]
from scipy import ndimage as nd
Q=np.load(O+'free.npz'); AIR=nd.distance_transform_edt(~np.isin(Q['lab'],(48,223,31)))*.1<=.25;   # 짐칸에서 승강기와 함교까지 이어진 방들, 거주 모듈, 옆문 칸(나머지는 벽 뒤 빈 곳)
LO=Q['lo']
for lo,hi in (((-12,9.2,-17.95),(-4,11.25,-16.25)),((-12,8.3,-17.95),(-7.9,9.2,-16.25)),((-1,16.5,-8),(1,19,-4)),((5.5,6.3,1.35),(10,9.6,5.2))):   # 옆문, 거주 모듈 문, 화물 경사로: 바깥에서 들어오는 길. 옆문은 문턱 앞도 비운다(승강판에 선 사람의 발이 문턱에 걸려 혼자 남는다)
    i,j=(np.round((np.array(q)-LO)/.1).astype(int) for q in (lo,hi)); AIR[i[0]:j[0],i[1]:j[1],i[2]:j[2]]=True
SH=np.zeros(3)
def air(q):   # 배 안에서 사람이 서거나 지나는 곳(air.py)
    i=np.floor((q+SH-LO)/.1).astype(int); m=((i>=0)&(i<AIR.shape)).all(1); r=np.zeros(len(q),bool); i=i[m]; r[m]=AIR[i[:,0],i[:,1],i[:,2]]; return r
def hull(p,n,TH=TH):
    m=n.mean(0); L=np.linalg.norm(m); m=m/L if L>.3 else n[0]; a=np.concatenate([p,p-m*TH]); a=a[np.unique(np.argmax(a@DIR.T,0))]
    try: return ConvexHull(a,qhull_options='QJ')
    except QhullError: return None
def ok(p,n,tree,P,Nn):   # 배 안 빈 곳에 걸리면 더 얇게
    for t in (TH,.12,.04):
        h,e,a=test(p,n,tree,P,Nn,t)
        if a<=.004: return h,e
    return None,9
def test(p,n,tree,P,Nn,t):
    h=hull(p,n,t)
    if h is None: return None,9,0
    v=h.points[h.vertices]; tri=h.points[h.simplices]; m=len(tri); A=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1); k=min(500,60+int(A.sum()*20)); f=rng.choice(m,k,p=A/A.sum()); r=rng.random((k,2)); r=np.where(r.sum(1,keepdims=True)>1,1-r,r); q=tri[f,0]+(tri[f,1]-tri[f,0])*r[:,:1]+(tri[f,2]-tri[f,0])*r[:,1:]
    c=v.mean(0); q=np.concatenate([q,c+(q-c)*rng.random((k,1))**(1/3)]); d,j=tree.query(q); s=((q-P[j])*Nn[j]).sum(1); bad=(d>DEEP)|((s>OUT)&(d>OUT)); return h,max(bad.mean(),5*((s>0)&(d>.36)).mean()),air(q).mean()
def split(p,n,W):
    x=np.concatenate([p,n*W],1); x0=x.mean(0); u=np.linalg.svd(x-x0,full_matrices=False)[2][0]; t=(x-x0)@u
    a,b=x[np.argmin(t)],x[np.argmax(t)]
    for _ in range(6):
        g=((x-a)**2).sum(1)<((x-b)**2).sum(1)
        if g.all() or not g.any(): break
        a,b=x[g].mean(0),x[~g].mean(0)
    return g
def run(P,Nn,TOL=.05):
    tree=cKDTree(P); out=[]; st=[np.arange(len(P))]
    while st:
        I=st.pop()
        if len(I)<4: continue
        h,e=ok(P[I],Nn[I],tree,P,Nn); size=np.ptp(P[I],0).max()
        if e<=TOL: out.append(I); continue
        if size<.6 or len(I)<8:
            if h is not None and e<(.6 if size<.6 else .15): out.append(I)   # 자잘한 부품이 엉킨 곳은 0.6m 덩어리째
            continue
        g=split(P[I],Nn[I],min(size*.25,1.2)); 
        if g.all() or not g.any(): continue
        st+= [I[g],I[~g]]
    print('  나눔',len(out),flush=True); pr=tree.query_pairs(.42,output_type='ndarray'); no=set(); key={k:k for k in range(len(out))}; parts=dict(enumerate(out)); nxt=len(out)
    while True:
        lab=-np.ones(len(P),int)
        for k,I in parts.items(): lab[I]=k
        q=np.sort(lab[pr],1); q=q[(q[:,0]>=0)&(q[:,0]!=q[:,1])]; q,cnt=np.unique(q,axis=0,return_counts=True); size=np.array([len(parts[a])+len(parts[b]) for a,b in q]); used=set(); did=0
        for r in np.argsort(size):
            a,b=map(int,q[r])
            if a in used or b in used or (a,b) in no: continue
            I=np.concatenate([parts[a],parts[b]]); h,e=ok(P[I],Nn[I],tree,P,Nn)
            if e<=TOL: used|={a,b}; del parts[a],parts[b]; parts[nxt]=I; nxt+=1; did+=1
            else: no.add((a,b))
        if not did: break
    out=list(parts.values())
    return out
if __name__=='__main__':
    res={}; tot=0
    for g in (sys.argv[1:] or H.files):
        h=H[g]; f=h[:,6]; SH={'Hab_Body':np.array([0,14.1976,0]),'Belly_Skin':np.array([0,5.54,-2.98])}.get(g,np.zeros(3)); h=h[f==0] if g in('Exterior','Bays') or f.mean()<.3 else h; c=.22 if g=='Exterior' else .16; P,Nn=thin(h[:,:3].astype(float),h[:,3:6].astype(float),c); t=time.time(); L=run(P,Nn); hs=[ok(P[I],Nn[I],cKDTree(P),P,Nn)[0] for I in L]; hs=[x for x in hs if x is not None]; In=[(P@x.equations[:,:3].T+x.equations[:,3]).max(1)<.12 for x in hs]; left=np.ones(len(P),bool); keep=[]; curve=[]
        while hs and left.mean()>(.008 if g=='Exterior' else .03 if g=='Bays' else .015):   # 넓은 것부터 고르고, 새로 덮는 것이 거의 없는 조각은 버린다
            gain=[int((i&left).sum()) for i in In]; b=int(np.argmax(gain))
            if gain[b]<max(3,len(P)*.0001): break
            keep.append(hs[b]); left&=~In[b]
            curve.append(round(1-float(left.mean()),3))
        for sh in (0,.5):   # 그래도 남은 곳은 1m 칸마다 한 덩어리로
            q=np.floor(P+sh).astype(int); u,inv,c=np.unique(q[left],axis=0,return_inverse=True,return_counts=True); I0=np.nonzero(left)[0]
            for k in np.nonzero(c>=6)[0]:
                I=I0[inv.ravel()==k]; I=I[left[I]]
                if len(I)<6: continue
                x,e=ok(P[I],Nn[I],cKDTree(P),P,Nn)
                if x is not None and e<.3: keep.append(x); left&=~((P@x.equations[:,:3].T+x.equations[:,3]).max(1)<.12)
        hs=keep; cov=np.zeros(len(P),bool); res[g]=[]
        if g in ('Exterior','Hab_Body'):
            q=np.floor(P[left]/2).astype(int); u,c=np.unique(q,axis=0,return_counts=True); print('  남은 곳',[(*(u[i]*2+1).tolist(),int(c[i])) for i in np.argsort(-c)[:14]])
        # 덮은 넓이: 외판 점이 어떤 조각의 표면에서 0.2m 안
        for x in hs:
            ids={int(q):n for n,q in enumerate(x.vertices)}; res[g].append(dict(v=[round(float(c),3) for q in x.vertices for c in x.points[q]],t=[ids[int(q)] for f in x.simplices for q in f]))
            s=(P@x.equations[:,:3].T+x.equations[:,3]).max(1); cov|=s>-.36 if False else (s<.12)
        print('  곡선',curve[::25]); print(g,'점',len(P),'조각',len(res[g]),'덮음',round(float(cov.mean()),3),'초',round(time.time()-t,1),flush=True); tot+=len(res[g])
    print('모두',tot); json.dump(dict(groups=[dict(node='Exterior' if g=='Bays' else g,pieces=q) for g,q in res.items()]),open((os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../game/Assets/World/Props/ship')).replace(os.sep,'/')+'/'+'Source~/ship_solid.json'),'w'),separators=(',',':')) if len(sys.argv)<2 else None
