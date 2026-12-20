"""동작 품질 수치 검사: 바닥 파고듦, 접지 발 미끄러짐, 반복 이음새, 무릎 각.
사용: blender -b --python motion_check.py -- in.glb [in2.glb ...]"""
import bpy, sys, os
import numpy as np
for src in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ms = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Icosphere")]
    acts = list(bpy.data.actions); ad = rig.animation_data
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    N = {b.name.replace('_', ''): b.name for b in rig.data.bones}; HI = [b.name for b in rig.pose.bones].index(N['Hips'])
    H = max((rig.matrix_world @ b.head_local).z for b in rig.data.bones)
    print(f"== {os.path.basename(src)} 키(뼈) {H:.2f}")
    for act in sorted(acts, key=lambda x: x.name):
        ad.action = act
        if hasattr(ad, "action_slot") and act.slots: ad.action_slot = act.slots[0]
        f0, f1 = map(int, act.frame_range); J = {s: [] for s in "LR"}; zs = []; knee = []; pose = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f); pb = rig.pose.bones; W = rig.matrix_world
            pose.append([list(W @ b.head) for b in pb])
            for s, n in (("L", "Left"), ("R", "Right")):
                J[s].append([list(W @ pb[N[n + "Foot"]].head), list(W @ pb[N[n + "Foot"]].tail)])
                u = pb[N[n + "LowerLeg"]].head - pb[N[n + "UpperLeg"]].head; l = pb[N[n + "Foot"]].head - pb[N[n + "LowerLeg"]].head
                knee.append(np.degrees(u.angle(l)))
            if (f - f0) % 3 == 0:
                dg = bpy.context.evaluated_depsgraph_get(); z = 9
                for o in ms:
                    e = o.evaluated_get(dg); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v)
                    M = np.array(e.matrix_world); z = min(z, (v.reshape(-1, 3) @ M[2, :3] + M[2, 3]).min()); e.to_mesh_clear()
                zs.append(z)
        loop = any(k in act.name.lower() for k in ("idle", "walk", "run")); P = np.array(pose); slips = []
        go = np.linalg.norm(P[-1, HI, :2] - P[0, HI, :2]) > 0.5 * H  # 실제로 앞으로 나아가는 동작(루트 모션)
        for s in "LR":
            A = np.array(J[s]).mean(1); lo = np.percentile(A[:, 2], 5); st = A[:, 2] < lo + 0.02 * H
            v = np.diff(A[:, :2], axis=0) * 30; m = st[1:] & st[:-1]
            if m.sum() > 2: slips.append(np.linalg.norm(v[m] - (np.median(v[m], 0) if loop and not go else 0), axis=1).mean())
        acc = np.linalg.norm(np.diff(P, 2, axis=0), axis=2).mean(1) * 900
        seam = np.linalg.norm(P[0] - P[-1], axis=1).max() if loop and not go else float("nan")
        U = 1.9 / H if H < 1.2 else 1.0  # Tripo는 키 1로 나온다: 1.9m 기준 값으로 보여 준다
        print(f"{act.name:15}{' 전진' if go else ''} {f1-f0:4}f 최저z {min(zs)*100*U:6.1f}..{max(zs)*100*U:5.1f}cm 접지미끄럼 {np.mean(slips)*U if slips else 0:.2f}m/s 이음새 {seam*100:.1f}cm 무릎 {np.min(knee):.0f}-{np.max(knee):.0f} 최대가속 {acc.max()*U:.0f}")
