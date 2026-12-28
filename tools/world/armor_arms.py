"""강화복의 1인칭 팔: 강화복 모델(Suit.fbx)의 팔을 1인칭 팔 뼈대(arms_fp)의 쉬는 자세로 옮긴다. crew_arms.py와 같은 방법이다.
손과 손가락은 길이를 뼈에 맞추고 굵기는 THICK배만 둔다(총을 쥔 손가락이 총을 덜 파고든다). 팔은 FORE배로 줄인다. 그대로 두면 눈앞의 아래팔이 총 쥔 손을 다 가린다.
blender -b -P armor_arms.py -- <Suit.fbx> <arms_fp.fbx> <out.fbx> [확인 그림.png]"""
import bpy,sys,bmesh,math,numpy as np
from mathutils import Vector,Matrix,Quaternion
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=a[0],automatic_bone_orientation=False)
o=bpy.data.objects['Suit_Arms_LOD0']; THICK=.86; FORE=.74; sr=next(x for x in bpy.data.objects if x.type=='ARMATURE'); sr.name='src'; SRC={b.name:np.array(sr.matrix_world@b.head_local) for b in sr.data.bones}; before=set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=a[1],automatic_bone_orientation=False); new=[x for x in bpy.data.objects if x not in before]; rig=next(x for x in new if x.type=='ARMATURE'); rig.data.pose_position='REST'; TG={b.name:np.array(rig.matrix_world@b.head_local) for b in rig.data.bones}
name=lambda n:n.replace('Little','Pinky').replace('_1_','1_').replace('_2_','2_').replace('_3_','3_'); SRC={name(k):v for k,v in SRC.items() if name(k) in TG}; print('Q 짝지은 뼈',len(SRC),'/',len(TG))
FIN=('Index','Middle','Ring','Pinky','Thumb'); mats=[m.name for m in o.data.materials]; bad=set()
gi={g.index:name(g.name) for g in o.vertex_groups}; keep={i for i,n in gi.items() if n in TG}; bm=bmesh.new(); bm.from_mesh(o.data); dl=bm.verts.layers.deform.active
bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index in bad or any(sum(w for g,w in v[dl].items() if g in keep)<.5 for v in f.verts)],context='FACES'); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bm.to_mesh(o.data)
me=o.data; V=np.array([o.matrix_world@v.co for v in me.vertices]); order=[n for n in TG if n in SRC]; ids={n:i for i,n in enumerate(order)}; W=np.zeros((len(V),len(order)))
for v in me.vertices:
    for g in v.groups:
        if gi[g.group] in ids: W[v.index,ids[gi[g.group]]]+=g.weight
W/=W.sum(1,keepdims=True)+1e-9
def turn(p,q): return np.array(Vector(p).rotation_difference(Vector(q)).to_matrix())
def frame(p,q): x=p/np.linalg.norm(p); z=np.cross(x,q); z/=np.linalg.norm(z); return np.stack([x,np.cross(z,x),z],1)
Q=np.zeros_like(V)
for s in 'LR':
    k=lambda n:f'{n}_{s}'; R={}; NEXT={k('UpperArm'):k('LowerArm'),k('LowerArm'):k('Hand'),k('Hand'):k('Middle1')}; NEXT.update({k(f'{f}{i}'):k(f'{f}{i+1}') for f in FIN for i in(1,2)})
    d=lambda D,n:D[NEXT[n]]-D[n]
    R[k('Hand')]=frame(d(TG,k('Hand')),TG[k('Index1')]-TG[k('Pinky1')])@frame(d(SRC,k('Hand')),SRC[k('Index1')]-SRC[k('Pinky1')]).T
    for f in FIN:
        up=R[k('Hand')]
        for i in(1,2,3):
            n=k(f'{f}{i}'); R[n]=turn(up@d(SRC,n),d(TG,n))@up if i<3 else up; up=R[n]
    # 아래팔은 손을 기준으로 되돌아 올라가고, 팔꿈치 쪽은 비틀림을 반만 받는다
    lo=k('LowerArm'); R[lo]=turn(R[k('Hand')]@d(SRC,lo),d(TG,lo))@R[k('Hand')]; up=k('UpperArm'); R[up]=turn(R[lo]@d(SRC,up),d(TG,up))@R[lo]
    for n in [x for x in order if x.endswith('_'+s)]:
        w=W[:,ids[n]]; on=w>0
        if n in NEXT: v=d(SRC,n); L=np.linalg.norm(v); x=v/L; g=np.linalg.norm(d(TG,n))/L
        else: x=None; g=1
        q=V[on]-SRC[n]
        b=FORE if n[:5] in('Upper','Lower') else THICK; q=q*b; g=g/b
        if x is not None: q=q+np.outer(q@x,x)*(g-1)
        Q[on]+=w[on,None]*(q@R[n].T+TG[n])
    print('Q',s,'길이 배율',{n:round(float(np.linalg.norm(d(TG,n))/np.linalg.norm(d(SRC,n))),2) for n in NEXT})
o.parent=None; o.matrix_world=Matrix.Identity(4); [o.modifiers.remove(m) for m in list(o.modifiers)]; me.vertices.foreach_set('co',Q.ravel()); o.vertex_groups.clear()
for n,i in ids.items():
    vg=o.vertex_groups.new(name=n); [vg.add([int(j)],float(W[j,i]),'REPLACE') for j in np.nonzero(W[:,i]>.003)[0]]
if 'custom_normal' in me.attributes: me.attributes.remove(me.attributes['custom_normal'])
me.update(); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
old=[x for x in new if x.type=='MESH']; 
if len(a)>3:
    s_=bpy.context.scene; s_.render.engine='BLENDER_WORKBENCH'; s_.display.shading.light='STUDIO'; s_.display.shading.color_type='OBJECT'; s_.render.resolution_x,s_.render.resolution_y=1400,700; c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s_.collection.objects.link(c); s_.camera=c; c.data.type='ORTHO'; c.data.ortho_scale=1.0; c.location=(.35,-3,-.25); c.rotation_euler=(math.pi/2,0,0); o.color=(.8,.55,.42,1)
    for x in old: x.color=(.2,.4,.7,.35); x.hide_render=True
    s_.render.filepath=a[3]; bpy.ops.render.render(write_still=True); [setattr(x,'hide_render',False) for x in old]; o.hide_render=True; s_.render.filepath=a[3].replace('.png','_old.png'); bpy.ops.render.render(write_still=True); o.hide_render=False
for x in list(bpy.data.objects):
    if x not in(o,rig): bpy.data.objects.remove(x)
rig.data.pose_position='POSE'; rig.animation_data_clear(); [bpy.data.actions.remove(x) for x in list(bpy.data.actions)]
for b in rig.pose.bones: b.matrix_basis=Matrix.Identity(4)
o.name='Mesh_Arms'; o.parent=rig; o.matrix_parent_inverse=rig.matrix_world.inverted(); m=o.modifiers.new('Armature','ARMATURE'); m.object=rig; print('Q 팔',len(me.polygons)); bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=a[2],use_selection=True,add_leaf_bones=False,bake_anim=False,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='OFF',path_mode='STRIP',use_armature_deform_only=False)
