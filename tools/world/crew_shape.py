"""여자 셋의 몸매를 게임풍으로 다듬은 작업복 원본을 만든다. blender -b -P src.py -- 사람 → under/src/<사람>.fbx
옷을 다 입은 차림과 허리에 묶은 차림이 모두 이 파일에서 나오므로 둘의 몸매가 같다."""
import bpy,sys,math,numpy as np
S='C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/'; w=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=S+f'mh/uproj/Assets/World/Characters/Crew/{w}/{w}.fbx')
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE'); J={b.name:np.array(rig.matrix_world@b.head_local) for b in rig.data.bones}
sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); arm=lambda g:g[:8] in('upperarm','lowerarm') or g[:4] in('hand','inde','midd','ring','pink','thum')
def pts(o):
    ar={g.index for g in o.vertex_groups if arm(g.name)}; me=o.data; A=np.zeros(len(me.vertices)); c=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',c); M=np.array(o.matrix_world)
    for v in me.vertices: A[v.index]=sum(g.weight for g in v.groups if g.group in ar)
    return c.reshape(-1,3)@M[:3,:3].T+M[:3,3],A,M
W0=next(o for o in bpy.data.objects if o.name.startswith('Mesh_Wear_LOD0')); P,A,_=pts(W0); T=A<.1; sh=J['upperarm_l'][2]; hz=J['pelvis'][2]
f=T&(P[:,1]<0)&(np.abs(P[:,0])<.1)&(P[:,2]>sh-.19)&(P[:,2]<sh-.03); zp=P[f][np.argmin(P[f][:,1]),2]
zs=np.arange(hz+.08,zp-.06,.01); wd=[np.ptp(P[T&(np.abs(P[:,2]-z)<.008),0]) for z in zs]; zw=zs[int(np.argmin(wd))]; b=T&(P[:,1]>0)&(P[:,2]<hz+.06)&(P[:,2]>hz-.16); zb=P[b][np.argmax(P[b][:,1]),2]; c0=np.mean([P[T&(np.abs(P[:,2]-zw)<.01),1].min(),P[T&(np.abs(P[:,2]-zw)<.01),1].max()])
K=dict(w1=(.017,.008),w2=(.017,.008),a1=(.016,.008))[w]; print('Q',w,'가슴 높이',round(zp,3),'허리',round(zw,3),'폭',round(min(wd),3),'엉덩이',round(zb,3))
def shape(P,A):
    P=P.copy(); t=1-sm(.05,.35,A); x,y,z=P.T
    k=np.exp(-((z-zw)/.062)**2)*t; P[:,0]*=1-.055*k; P[:,1]=c0+(y-c0)*(1-.035*k)   # 허리
    dz=z-(zp+.004); r=np.sqrt(((np.abs(x)-.066)/.068)**2+(dz/np.where(dz>0,.088,.060))**2); P[:,1]-=K[0]*np.clip(1-r*r,0,1)**.85*t*(y<c0)   # 가슴: 앞으로만, 둥글게
    P[:,1]+=.005*np.exp(-((z-(zp-.078))/.018)**2)*np.exp(-(x/.10)**4)*t*(y<c0)   # 밑가슴 선
    dz=z-(zb+.018); r=np.sqrt(((np.abs(x)-.072)/.085)**2+(dz/np.where(dz>0,.085,.080))**2); P[:,1]+=K[1]*np.clip(1-r*r,0,1)*t*(y>c0)   # 엉덩이: 위쪽을 채워 올라붙게
    return P
for o in bpy.data.objects:
    if o.type=='MESH' and o.name.startswith('Mesh_Wear'):
        P,A,M=pts(o); I=np.linalg.inv(M); Q=shape(P,A); o.data.vertices.foreach_set('co',(Q@I[:3,:3].T+I[:3,3]).ravel()); o.data.update()
        if 'custom_normal' in o.data.attributes and False: pass
bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=S+f'under/src/{w}.fbx',use_selection=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
