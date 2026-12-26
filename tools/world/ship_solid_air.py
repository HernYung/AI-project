"""배 외판 충돌 조각 2단계: 배 안에서 사람이 다니는 빈 곳을 0.1m 칸으로 구한다(free.npz). ship_solid.py가 고르는 덩어리 번호 48, 223, 31은 배 모양이 바뀌면 출력된 목록을 보고 다시 정한다."""
import os
import numpy as np,json
from scipy import ndimage as nd
O=(os.environ.get('SHIP_SOLID_TMP','.')+'/')
J=json.load(open((os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../game/Assets/World/Props/ship')).replace(os.sep,'/')+'/'+'Source~/ship.json'),encoding='utf8')); N={n['name']:n for n in J['nodes']}; Z=dict(np.load(O+'kit.npz')); Z.update(np.load(O+'ship.npz')); low={k[:-2].lower():k[:-2] for k in Z if k.endswith('|v')}
def mat(n):
    x,y,z,w=[n['rot'][k] for k in 'xyzw']; R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]); M=np.eye(4); M[:3,:3]=R*np.array([n['scale'][k] for k in 'xyz']); M[:3,3]=[n['pos'][k] for k in 'xyz']; return M
def up(name):
    while name!='Ship': yield N[name]; name=N[name]['parent']
def world(name):
    M=np.eye(4)
    for n in up(name): M=mat(n)@M
    return M
def pts(V,T,h):
    a,b,c=V[T[:,0]],V[T[:,1]],V[T[:,2]]; out=[a]; L=np.maximum(np.linalg.norm(b-a,axis=1),np.maximum(np.linalg.norm(c-a,axis=1),np.linalg.norm(c-b,axis=1))); k=np.ceil(L/h).astype(int)+1
    for q in np.unique(k):
        s=k==q; i,j=np.meshgrid(np.arange(q+1),np.arange(q+1)); m=i+j<=q; i,j=i[m]/q,j[m]/q
        for part in np.array_split(np.nonzero(s)[0],max(1,s.sum()*len(i)//4000000)): out.append((a[part,None]+(b-a)[part,None]*i[None,:,None]+(c-a)[part,None]*j[None,:,None]).reshape(-1,3))
    return np.concatenate(out)
CUBE=np.array([[x,y,z] for x in(-.5,.5) for y in(-.5,.5) for z in(-.5,.5)])
class Grid:
    def __init__(s,lo,hi,h): s.lo=np.array(lo,float); s.h=h; s.a=np.zeros(np.ceil((np.array(hi)-lo)/h).astype(int),bool)
    def ix(s,p): return np.floor((p-s.lo)/s.h).astype(int)
    def put(s,p): i=s.ix(p); m=((i>=0)&(i<s.a.shape)).all(1); i=i[m]; s.a[i[:,0],i[:,1],i[:,2]]=True
    def box(s,M):
        c=(CUBE@M[:3,:3].T+M[:3,3]); a,b=np.maximum(s.ix(c.min(0)),0),np.minimum(s.ix(c.max(0))+1,s.a.shape)
        if (b<=a).any(): return
        g=np.stack(np.meshgrid(*[np.arange(x,y) for x,y in zip(a,b)],indexing='ij'),-1); q=((g+.5)*s.h+s.lo-M[:3,3])@np.linalg.inv(M[:3,:3]).T; s.a[a[0]:b[0],a[1]:b[1],a[2]:b[2]]|=(abs(q)<=.5+1e-6).all(-1)
if __name__=='__main__':
    lo=np.array([-22,0,-36.]); hi=np.array([22,36,30.]); g=Grid(lo,hi,.1); hull=Grid(lo,hi,.2); lohi=[]
    moving=('door','lift','btn','light','veh'); skip={'strip','line','doorpad','door_leaf','lift','door','hatch_in','crate','duffel','stool','chair','cart'}
    for n in J['nodes']:
        nm=n['name']; U=list(up(nm)); 
        if n['kind']=='col' and not any(u['kind'] in moving or u['name'] in('LiftGate','SideGate') for u in U): g.box(world(nm))
        if not n['mesh'] or n['mesh'].lower() not in low: continue
        k=low[n['mesh'].lower()]; M=world(nm); V=Z[k+'|v']@M[:3,:3].T+M[:3,3]; T=Z[k+'|t']
        if n['kind']=='kit':
            if n['mesh'] in skip or any(u['kind'] in('door','lift') or u['name'] in('LiftGate','SideGate') for u in U): continue
            g.put(pts(V,T,.06))
        elif n['kind']!='veh': p=pts(V,T,.12); hull.put(p); g.put(pts(V,T,.06)) if n['mesh']!='flame' else 0; lohi.append(np.r_[V.min(0),V.max(0)])
    L=np.array(lohi); print('배',L[:,:3].min(0),L[:,3:].max(0)); cnt=np.zeros(hull.a.shape,'u1')
    for dx in(-1,0,1):
        for dy in(-1,0,1):
            for dz in(-1,0,1):
                d=(dx,dy,dz)
                if not any(d): continue
                ax=next(i for i in range(3) if d[i]); b=np.moveaxis(hull.a.copy(),ax,0); o=[d[i] for i in range(3) if i!=ax]; r=range(b.shape[0]) if d[ax]>0 else range(b.shape[0]-1,-1,-1); prev=None
                for i in r:
                    if prev is not None:
                        q=np.zeros_like(prev); sl=lambda v,n:(slice(max(v,0),n+min(v,0)),slice(max(-v,0),n+min(-v,0))); (a0,b0),(a1,b1)=sl(o[0],q.shape[0]),sl(o[1],q.shape[1]); q[a0,a1]=prev[b0,b1]; b[i]|=q
                    prev=b[i]
                cnt+=np.moveaxis(b,0,ax)
    ins=np.kron(cnt>=21,np.ones((2,2,2),bool))[:g.a.shape[0],:g.a.shape[1],:g.a.shape[2]]; far=nd.distance_transform_edt(~g.a)*.1; free=(far>=.32)&ins; lab,k=nd.label(free); size=np.bincount(lab.ravel())[1:]; print('덩어리',[(round(size[i]*.001,1),*(np.argwhere(lab==i+1).mean(0)*.1+lo).round(1)) for i in np.argsort(-size)[:14]])
    np.savez_compressed(O+'free.npz',lab=lab.astype('u2'),lo=lo); 
    for y in(14,16,18.7,20): 
        i=int(y*10); q=lab[::6,i,::6]; print('높이',y); [print(''.join('#' if g.a[a*6,i,b*6] else '.' if q[a,b]==0 else chr(64+min(26,1+int((size>size[q[a,b]-1]).sum()))) for b in range(q.shape[1]))) for a in range(12,q.shape[0]-12)]
