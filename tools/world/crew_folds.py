"""민소매(TiedTop)에 눌리고 당겨진 주름을 만든다. 사용: blender -b --python crew_folds.py -- 넣을.fbx 내보낼.fbx [세기]
허리 매듭 위에는 접혀 쌓인 가로 주름, 겨드랑이에서 배로는 비스듬한 당김 주름, 가슴은 거의 매끈하게 둔다. 늘 바깥으로만 부풀린다."""
import bpy, sys, numpy as np
from mathutils import Vector as V, noise
SRC, DST, *K = sys.argv[sys.argv.index("--") + 1:]; K = float(K[0]) if K else 1.; step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=SRC); rig = next(o for o in bpy.data.objects if o.type == "ARMATURE"); ms = [o for o in bpy.data.objects if o.type == "MESH"]
for o in [m for m in ms if m.name.startswith("Mesh_Wear")]:
    me = o.data; M = np.array(o.matrix_world); a = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", a); L = a.reshape(-1, 3).astype(float); P = L @ M[:3, :3].T + M[:3, 3]; top = [i for i, m in enumerate(me.materials) if "Top" in m.name]
    T = np.zeros(len(P), bool); O = np.zeros(len(P), bool)
    for p in me.polygons: (T if p.material_index in top else O)[list(p.vertices)] = True
    ix = np.flatnonzero(T); key = {}; g = np.array([key.setdefault(tuple(np.round(P[i] * 2e4).astype(int)), len(key)) for i in ix]); n = len(key); G = np.zeros((n, 3)); G[g] = P[ix]; loc = {i: k for i, k in zip(ix, g)}
    F = [[loc[v] for v in p.vertices] for p in me.polygons if p.material_index in top]; tr = np.array([(f[0], f[j], f[j + 1]) for f in F for j in range(1, len(f) - 1)])
    def nrm(G): fn = np.cross(G[tr[:, 1]] - G[tr[:, 0]], G[tr[:, 2]] - G[tr[:, 0]]); N = np.zeros((n, 3)); [np.add.at(N, tr[:, j], fn) for j in range(3)]; return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
    ec = {}
    for f in F:
        for j in range(len(f)): e = (min(f[j], f[j - 1]), max(f[j], f[j - 1])); ec[e] = ec.get(e, 0) + 1
    E = np.array(list(ec)); hold = np.zeros(n); hold[[v for e, c in ec.items() if c == 1 for v in e]] = 1; dg = np.zeros(n); np.add.at(dg, E.ravel(), 1)
    for _ in range(10): q = np.zeros(n); np.add.at(q, E[:, 0], hold[E[:, 1]]); np.add.at(q, E[:, 1], hold[E[:, 0]]); hold = np.maximum(hold, q / dg * .97)   # 가장자리는 몸에 붙여 둔다
    z0, z1 = G[:, 2].min(), G[:, 2].max(); h = (G[:, 2] - z0) / (z1 - z0); th = np.arctan2(G[:, 1], G[:, 0] - G[:, 0].mean()); s = np.abs(np.sin(th)); N = nrm(G); d = np.zeros(n); cl = [i for i, m in enumerate(me.materials) if "Cloth" in m.name]; CP = P[sorted({v for p in me.polygons if p.material_index in cl for v in p.vertices})]; ct = np.arctan2(CP[:, 1], CP[:, 0] - G[:, 0].mean()); bins = np.linspace(-np.pi, np.pi, 49); up = np.array([CP[(ct >= a) & (ct < b), 2].max(initial=z0) for a, b in zip(bins[:-1], bins[1:])]); up = np.maximum(np.maximum(up, np.roll(up, 1)), np.roll(up, -1)); zc = up[np.clip(np.digitize(th, bins) - 1, 0, 47)]; free = step(.004, .030, G[:, 2] - zc); h = np.clip((G[:, 2] - zc) / (z1 - zc), 0, 1)   # 허리 천에 덮인 곳은 부풀리지 않는다
    for i in range(n):
        c, sn, z = np.cos(th[i]), np.sin(th[i]), G[i, 2]; wz = .035 * noise.noise(V((c * 1.6, sn * 1.6, z * 5)))
        lo = 1 - abs(noise.noise(V((c * 1.9, sn * 1.9, (z + wz) * 20)))) * 6.5; hi = 1 - abs(noise.noise(V((c * 2.6 + 7, sn * 2.6, (z + .30 * s[i] + wz) * 13)))) * 6.5   # 마루가 둥글고 골이 넓은 주름
        d[i] = max(0, lo) ** 1.3 * .0085 * (1 - step(.08, .50, h[i])) + max(0, hi) ** 1.4 * .0060 * (.25 + .75 * s[i]) * (1 - step(.42, .72, h[i])) + .004 * (1 - step(.05, .5, h[i]))
    d *= (1 - step(.25, 1, hold)) * K * free
    for _ in range(1): q = d.copy(); np.add.at(q, E[:, 0], d[E[:, 1]]); np.add.at(q, E[:, 1], d[E[:, 0]]); d = q / (dg + 1)
    G2 = G + N * d[:, None]; NN = nrm(G2); ln = np.empty(len(me.loops) * 3, "f4"); me.corner_normals.foreach_get("vector", ln); ln = ln.reshape(-1, 3); P[ix] = G2[g]; Mi = np.linalg.inv(M); me.vertices.foreach_set("co", (P @ Mi[:3, :3].T + Mi[:3, 3]).astype("f4").ravel())
    for p in me.polygons:
        if p.material_index in top:
            for li, v in zip(p.loop_indices, p.vertices): q = NN[loc[v]] @ M[:3, :3]; ln[li] = q / np.linalg.norm(q)
    me.normals_split_custom_set(ln.tolist()); me.update(); print("INFO", o.name, "주름 점", n, "가장 많이 mm", round(d.max() * 1000, 1), flush=True)
bpy.ops.object.select_all(action="SELECT"); bpy.context.view_layer.objects.active = rig; bpy.ops.export_scene.fbx(filepath=DST, use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", use_armature_deform_only=False); print("INFO 끝")
