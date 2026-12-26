import bpy,sys,math,numpy as np
from mathutils import Vector,Matrix
W='C:/코딩/게임개발/AI-project/game/Assets/World/Props/gear/'; O='C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/surface/hp/'
import os; os.makedirs(O,exist_ok=True)
nz=lambda v:v/np.linalg.norm(v); V=lambda *a:np.array(a,float)
def E(e):
    x,y,z=np.radians(e); c,s=np.cos,np.sin
    X=np.array([[1,0,0],[0,c(x),-s(x)],[0,s(x),c(x)]]); Y=np.array([[c(y),0,s(y)],[0,1,0],[-s(y),0,c(y)]]); Z=np.array([[c(z),-s(z),0],[s(z),c(z),0],[0,0,1]]); return Y@X@Z
B=lambda u:(u[0],u[2],u[1])
def cyl(a,b,r,name):
    a,b=Vector(B(a)),Vector(B(b)); bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=(b-a).length,location=(a+b)/2); o=bpy.context.object; o.rotation_mode='QUATERNION'; o.rotation_quaternion=(b-a).to_track_quat('Z','Y'); o.name=name; return o
def rot(a,b,ang):
    ax=nz(np.cross(a,b)); K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); return a*math.cos(ang)+np.cross(ax,a)*math.sin(ang)
def arm(left,wrist,point):
    a,b=.3,.28; an=V(-.2 if left else .2,-.25,-.1); r=np.linalg.norm(wrist-an); d=(wrist-an)/r; m=(a+b)*.97
    if r>m: an=an+d*(r-m); r=m
    al=(a*a-b*b+r*r)/(2*r); si=math.sqrt(max(0,a*a-al*al)); p=V(math.copysign(.6,an[0]),-1,0)-point*.7; p=nz(p-d*p.dot(d)); el=an+d*al+p*si; f=nz(wrist-el); bend=math.degrees(math.acos(np.clip(f.dot(point),-1,1)))
    if bend>52: f=nz(rot(f,point,math.radians(bend-52))); el=wrist-f*b
    return [cyl(el+f*.05,wrist-f*.02,.062,'arm'),cyl(wrist-f*.02,wrist+point*.10,.045,'hand'),cyl(wrist+point*.10,wrist+point*.17,.03,'hand')],bend
FW,UP,RT=V(0,0,1),V(0,1,0),V(1,0,0)
S=lambda v:V(v[0],v[2],-v[1])  # 창: 눈 축 -> 모델 축
D={ # 파일, 숨길 조각, 오른손(at,toward,fingers), 왼손(at 또는 None, toward, fingers), 후보
 'tool_miner':('supply/tool_miner/tool_miner.fbx',(),(V(0,-.055,0),-RT,FW),[('top',V(0,.2085,.162),-UP,V(1,0,-.25)),('topB',V(0,.2085,.162),V(.5,-.8,0),V(.8,.5,.35))],[((.26,-.31,.30),(3,-40,4)),((.24,-.46,.44),(-14,-26,4)),((.24,-.50,.40),(-20,-30,0)),((.28,-.48,.46),(-10,-38,6))]),
 'melee_chain':('mods/melee_chain/melee_chain.fbx',(),(V(0,-.055,0),-RT,FW),[('L',None,-UP,V(1,0,.25)),('R',None,RT,V(0,.8,.6))],[((.14,-.30,.38),(0,0,0)),((.24,-.44,.36),(-22,-26,0)),((.22,-.42,.44),(-30,-20,8)),((.28,-.40,.40),(-16,-40,10))]),
 'melee_hammer':('mods/melee_hammer/melee_hammer.fbx',(),(V(0,-.055,0),-RT,FW),[('U',None,RT,FW)],[((.19,-.25,.42),(10,-8,10)),((.22,-.38,.32),(46,-24,20)),((.22,-.36,.34),(38,-30,24)),((.20,-.42,.36),(30,-20,28))]),
 'melee_spear':('mods/melee_spear/melee_spear.fbx',(),(S(V(0,-.02,0)),S(V(-.6,.8,0)),S(V(-.85,.1,.35))),[('F',None,S(V(.6,.8,0)),S(V(.85,.1,.35)))],[((.17,-.22,.30),(84,-5,0)),((.20,-.26,.30),(80,-9,0)),((.22,-.30,.24),(76,-12,0)),((.18,-.32,.20),(74,-8,0))]),
 'melee_knife':('mods/melee_knife/melee_knife.fbx',('Sheath',),(V(0,-.055,0),-RT,FW),[],[((.19,-.20,.40),(28,-14,14))]),
}
only=[a for a in sys.argv[sys.argv.index('--')+1:]]
for n,(f,hide,R,L,C) in D.items():
    if only and n not in only: continue
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=W+f); sc=bpy.context.scene; bpy.context.view_layer.update()
    P={}; ob=[]
    for o in list(bpy.data.objects):
        if o.type!='MESH':
            t=o.matrix_world.translation; P[o.name]=V(-t.y,t.z,t.x); continue
        if 'LOD1' in o.name or 'LOD2' in o.name: o.hide_render=True; continue
        m=np.array(o.matrix_world); c=np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get('co',c); c=c.reshape(-1,3)@m[:3,:3].T+m[:3,3]; q=np.c_[-c[:,1],c[:,2],c[:,0]]; ob.append((o,q))
    print('G',n,{k:v.round(3).tolist() for k,v in P.items() if k.startswith('P_')},[(o.name,q.min(0).round(3).tolist(),q.max(0).round(3).tolist()) for o,q in ob])
    for o,q in ob:
        o.parent=None; o.animation_data_clear(); o.matrix_world=Matrix(); o.modifiers.clear(); o.hide_render=any(h in o.name for h in hide)
    sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='OBJECT'; sc.display.shading.show_cavity=True; sc.render.resolution_x,sc.render.resolution_y=640,360
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.sensor_fit='VERTICAL'; cam.data.angle=math.radians(70); cam.data.clip_start=.02; cam.rotation_euler=(math.pi/2,0,0)
    k=0
    for (lab,at,to,fi) in (L or [(None,)*4]):
        if lab and at is None: at=P['P_HandL']
        for a,e in C:
            M=E(e); a_=V(*a)
            for o,q in ob: o.data.vertices.foreach_set('co',((q@M.T+a_)[:,[0,2,1]]).ravel()); o.data.update(); o.color=(.55,.57,.5,1)
            ex=[]; info=''
            for left,h in ((False,R),(True,(at,to,fi) if lab else None)):
                if h is None: continue
                p=nz(M@h[2]); w=M@(h[0]-nz(h[1])*.045)+a_-p*.085; x,bd=arm(left,w,p); info+=f" {'왼' if left else '오'} 꺾임 {bd:.0f} 손목 {w.round(2).tolist()}"
                for y in x: y.color=(.75,.35,.2,1) if left else (.2,.4,.75,1)
                ex+=x
            sc.render.filepath=O+f'{n}_{k}.png'; bpy.ops.render.render(write_still=True); print('G',n,k,lab,a,e,info); k+=1
            for y in ex: bpy.data.objects.remove(y)
