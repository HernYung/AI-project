"""배 외판 충돌 조각 1단계: 배 모형을 읽어 바깥 26방향에서 광선으로 보이는 겉면의 점을 뽑는다.
순서: SHIP_SOLID_TMP=임시폴더 를 두고 blender -b --python ship_solid_hits.py → python ship_solid_air.py → python ship_solid.py"""
import os
import bpy,numpy as np,sys
D=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../game/Assets/World/Props/ship')).replace(os.sep,'/')+'/'); O=(os.environ.get('SHIP_SOLID_TMP','.')+'/')
out={}
for f in('ship_hull','ship_extra'):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=D+f+'.fbx')
    for o in bpy.data.objects:
        if o.type!='MESH': continue
        me=o.data; me.calc_loop_triangles(); M=np.array(o.matrix_world); v=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',v); v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3]; t=np.empty(len(me.loop_triangles)*3,'i4'); me.loop_triangles.foreach_get('vertices',t); t=t.reshape(-1,3)
        n=o.name[2:] if o.name.startswith('M_') else o.name; out[n+'|v']=np.stack([-v[:,0],v[:,2],-v[:,1]],1).astype('f4'); out[n+'|t']=t if np.linalg.det(M[:3,:3])>0 else t[:,::-1]
np.savez_compressed(O+'ship.npz',**out)

D=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../game/Assets/World/Props/ship')).replace(os.sep,'/')+'/'); O=(os.environ.get('SHIP_SOLID_TMP','.')+'/'); out={}
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=D+'ship_kit.fbx')
for o in bpy.data.objects:
    if o.type!='MESH': continue
    me=o.data; me.calc_loop_triangles(); M=np.array(o.matrix_world); v=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',v); v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3]; t=np.empty(len(me.loop_triangles)*3,'i4'); me.loop_triangles.foreach_get('vertices',t); n=o.name[2:]; out[n+'|v']=np.stack([-v[:,0],v[:,2],-v[:,1]],1).astype('f4'); out[n+'|t']=t.reshape(-1,3)
np.savez_compressed(O+'kit.npz',**out); print('KIT',len(out)//2)

"""보이는 외판을 바깥 사방에서 광선으로 훑어 점과 법선을 뽑는다. blender -b --python hits.py"""
import json,numpy as np,math,itertools
from mathutils import Vector
from mathutils.bvhtree import BVHTree
O=(os.environ.get('SHIP_SOLID_TMP','.')+'/'); Z=np.load(O+'ship.npz'); J=json.load(open((os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../game/Assets/World/Props/ship')).replace(os.sep,'/')+'/'+'Source~/ship.json'),encoding='utf8')); N={n['name']:n for n in J['nodes']}
def mat(n):
    q=[n['rot'][k] for k in 'xyzw']; x,y,z,w=q; R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]); M=np.eye(4); M[:3,:3]=R*np.array([n['scale'][k] for k in 'xyz']); M[:3,3]=[n['pos'][k] for k in 'xyz']; return M
def world(name,stop):
    M=np.eye(4)
    while name!=stop: n=N[name]; M=mat(n)@M; name=n['parent']
    return M
def soup(names,stop):
    V,T,c=[],[],0
    for name in names:
        n=N[name]; m=n['mesh']; m=m if m+'|v' in Z.files else next(k[:-2] for k in Z.files if k[:-2].lower()==m.lower() and k.endswith('|v')); v=Z[m+'|v']; t=Z[m+'|t']; M=world(name,stop); v=v@M[:3,:3].T+M[:3,3]; t=t if np.linalg.det(M[:3,:3])>0 else t[:,::-1]; V.append(v); T.append(t+c); c+=len(v)
    return np.concatenate(V),np.concatenate(T)
def shoot(names,stop,step,lids=()):
    V,T=soup(list(names)+list(lids),stop); own=len(soup(names,stop)[1]); tree=BVHTree.FromPolygons(V.tolist(),T.tolist(),all_triangles=True); lo,hi=V.min(0),V.max(0); mid=(lo+hi)/2; r=np.linalg.norm(hi-lo)/2+1; out=[]
    a=V[T]; fn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
    dirs=[Vector(d).normalized() for d in itertools.product((-1,0,1),repeat=3) if any(d)]
    for d in dirs:
        u=d.orthogonal().normalized(); w=d.cross(u); P=(V-mid); au,aw=P@np.array(u),P@np.array(w)
        for x in np.arange(au.min(),au.max(),step):
            for y in np.arange(aw.min(),aw.max(),step):
                o=Vector(mid)+u*float(x)+w*float(y)-d*float(r); h,n,i,dist=tree.ray_cast(o,d)
                if h is None or i>=own: continue
                f=fn[i]; k=float(f@np.array(d)); out.append((*h,*(-np.sign(k)*f/ (np.linalg.norm(f)+1e-12)),1 if k<0 else 0))  # Unity는 왼손 좌표라 앞면 부호는 뒤에서 정한다
    return np.array(out,'f4')
ex=[n for n in N if N[n]['mesh']]; still=[n for n in ex if n in('Hull_bow','Hull_mid','Hull_stern','Tower','Hull_Patches','Tower_Skirt') or n.startswith('LegSponson') or n.endswith('_Plinth')]
G={'Exterior':(still,.14),'Bays':([n for n in ex if n.startswith(('LegBay','LegFrame')) or n in('Side_Frame','Cargo_Frame')],.12)}
for k in ('Nose','Wound_Aft','Wound_Fore','Panel_FL','Panel_AR','Panel_ML'): G['Dmg_'+k]=(['Dmg_'+k,'Dmg_'+k+'_In'],.12); G['Fix_'+k]=(['Fix_'+k],.12)
G['Pod0_Body']=(['Pod0_Body','Pod0_Collar','Pod0_Louvers'],.12)
for n in('LegFlap_L','LegFlap_R','LegDoor_FL','LegDoor_FR','LegDoor_AL','LegDoor_AR','Turret0_Base','Turret0_Yaw','Turret0_Gun'): G[n]=([n],.08)
G['Hab_Body']=(['Hab_Body'],.12); G['Belly_Skin']=(['Belly_Skin'],.12); G['Pod0_Arm']=(['Pod0_Arm'],.08); LID={'Hab_Body':['Hab_Door']}
res={}
for g,(names,step) in G.items():
    h=shoot(names,'Hab' if g=='Hab_Body' else g if g in N and g not in('Exterior','Bays') and not g.startswith(('Dmg','Fix')) else 'Exterior',step,LID.get(g,())); res[g]=h; print('G',g,len(h),'앞면 비율',round(float(h[:,6].mean()),3) if len(h) else 0,flush=True)
np.savez_compressed(O+'hits.npz',**res)
