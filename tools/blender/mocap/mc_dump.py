# CMU 뼈대 GLB → 30fps 관절 위치/회전 배열(npz)
import bpy, sys, numpy as np, os
argv=sys.argv[sys.argv.index("--")+1:]
outdir=argv[0]; files=argv[1:]
for fp in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=fp)
    sc=bpy.context.scene
    arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
    act=arm.animation_data.action
    f0,f1=act.frame_range; fps_in=sc.render.fps/sc.render.fps_base
    dur=(f1-f0)/fps_in; n=int(dur*30)+1
    names=[b.name for b in arm.data.bones]
    par=[names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]
    P=np.zeros((n,len(names),3)); R=np.zeros((n,len(names),3,3))
    for i in range(n):
        fr=f0+i/30*fps_in; fi=int(np.floor(fr)); sc.frame_set(fi,subframe=fr-fi)
        for j,pb in enumerate(arm.pose.bones):
            M=arm.matrix_world@pb.matrix
            P[i,j]=M.translation[:]; R[i,j]=np.array(M.to_3x3())
    restP=np.array([(arm.matrix_world@b.matrix_local).translation[:] for b in arm.data.bones])
    restR=np.array([np.array((arm.matrix_world@b.matrix_local).to_3x3()) for b in arm.data.bones])
    nm=os.path.basename(fp).replace("_skeleton.glb","")
    np.savez(os.path.join(outdir,nm+".npz"),P=P,R=R,restP=restP,restR=restR,names=np.array(names),par=np.array(par))
    print("DUMP",nm,n,"frames")
