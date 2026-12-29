"""트리포 원본 두상(머리카락, 목까지)을 통째로 게임 몸에 심는다. 얼굴 면과 색은 고치지 않고, 몸의 목둘레를 원본 목에 맞춘다.
사용: blender -b --python crew_head.py -- 설정.json
설정: who, glb, old(지금 크루 폴더), out(새로 쓸 폴더), scale, eye[x,z], yaw(도), eyes[[y,z],[y,z]](원본 두 눈), cut[z, x기울기], tris, size
내놓는 것: <who>_bare.fbx, <who>_tied.fbx, <who>_head_{c,n,r}.png, <who>_hairmask.png, <who>_skin2_c.png. 사람 자료는 저장소에 올리지 않는다."""
import bpy, sys, json, math, time, numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
C = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8")); who, OLD, OUT, SZ = C["who"], C["old"], C["out"], C.get("size", 4096); t0 = time.time()
say = lambda *a: print("INFO", f"{time.time() - t0:.0f}s", *a, flush=True); step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
def co(o, name="co"): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get(name, a); return a.reshape(-1, 3)
def world(o): M = np.array(o.matrix_world); return co(o) @ M[:3, :3].T + M[:3, 3]
def put(o, P): M = np.linalg.inv(np.array(o.matrix_world)); o.data.vertices.foreach_set("co", (P @ M[:3, :3].T + M[:3, 3]).astype("f4").ravel()); o.data.update()
def pix(im): a = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)
def at(px, uv): return px[np.clip((uv[:, 1] % 1 * px.shape[0]).astype(int), 0, px.shape[0] - 1), np.clip((uv[:, 0] % 1 * px.shape[1]).astype(int), 0, px.shape[1] - 1)]
def vuv(o): i = np.empty(len(o.data.loops), "i4"); o.data.loops.foreach_get("vertex_index", i); u = np.empty(len(i) * 2, "f4"); o.data.uv_layers[0].data.foreach_get("uv", u); r = np.zeros((len(o.data.vertices), 2), "f4"); r[i] = u.reshape(-1, 2); return r
def tree(o, P): o.data.calc_loop_triangles(); T = np.empty(len(o.data.loop_triangles) * 3, "i4"); o.data.loop_triangles.foreach_get("vertices", T); return BVHTree.FromPolygons(P.tolist(), T.reshape(-1, 3).tolist())
def only(*o): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
def slice_(o, up, face=None):   # 목 평면에서 자른다. up = 위를 남긴다
    only(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="SELECT" if face is None else "DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); face is not None and o.data.polygons.foreach_set("select", face); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.bisect(plane_co=(0, 0, cutz), plane_no=(tilt, 0, 1), clear_inner=up, clear_outer=not up, use_fill=False, threshold=1e-6); bpy.ops.object.mode_set(mode="OBJECT")
def rim(o):   # 자른 테두리의 변
    E, n = {}, 0
    for p in o.data.polygons:
        v = p.vertices
        for i in range(len(v)): k_ = (min(v[i], v[i - 1]), max(v[i], v[i - 1])); E[k_] = E.get(k_, 0) + 1
    Q = world(o); e = np.array([k_ for k_, c in E.items() if c == 1]); d = np.abs(Q[:, 2] - cut(Q)); return e[(d[e] < 2e-5).all(1) & (np.abs(Q[e[:, 0], 1]) < .14)]
def drop(o, bad):   # 점을 지운다
    m = o.modifiers.new("d", "MASK"); g = o.vertex_groups.new(name="_keep"); g.add(np.flatnonzero(~bad).tolist(), 1, "REPLACE"); m.vertex_group = "_keep"; only(o); bpy.ops.object.modifier_move_to_index(modifier="d", index=0); bpy.ops.object.modifier_apply(modifier="d"); o.vertex_groups.remove(o.vertex_groups["_keep"])

# 1. 원본을 제자리에
bpy.ops.wm.read_factory_settings(use_empty=True)
import os; CACHE = f"{OUT}/{who}_near.blend"; key = json.dumps([C[k_] for k_ in ("glb", "scale", "eye", "yaw", "eyes", "front")]); had = os.path.exists(CACHE) and open(CACHE + ".key").read() == key
if had: bpy.ops.wm.open_mainfile(filepath=CACHE); hi, weld, mid_ = (bpy.data.objects[n] for n in ("hi", "weld", "mid"))
else: bpy.ops.import_scene.gltf(filepath=C["glb"]); hi = next(o for o in bpy.data.objects if o.type == "MESH"); hi.name = "hi"
P = world(hi); hi.parent = None; hi.matrix_world.identity()
c, s = math.cos(math.radians(C["yaw"])), math.sin(math.radians(C["yaw"])); P = P @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]).T; ey = np.array(C["eyes"], float); mid = np.array([C["front"], ey[:, 0].mean(), ey[:, 1].mean()]); k = C["scale"]; P = world(hi) if had else (P - mid) * k + [C["eye"][0], 0, C["eye"][1]]
if C.get("fit") and not had:   # 지금 게임에 있는 같은 얼굴에 겹쳐 자리를 맞춘다(크기, 돌림, 옮김)
    keep_ = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{OLD}/{who}_bare.fbx"); fr = [o for o in bpy.data.objects if o not in keep_]; hd = next(o for o in fr if o.name.startswith("Mesh_Head") and o.type == "MESH"); HB_ = tree(hd, world(hd)); [bpy.data.objects.remove(o) for o in fr]; rg = np.random.default_rng(3); best = None; ez_ = C["eye"][1]
    f_ = np.flatnonzero((P[:, 0] > .03) & (P[:, 2] < ez_ + .03) & (P[:, 2] > ez_ - .10) & (np.abs(P[:, 1]) < .07)); f_ = f_[rg.choice(len(f_), 1500, replace=False)]
    for dz in (-.02, 0., .02):
        R_, s_, t_ = np.eye(3), 1., np.array([0, 0, dz])
        for _ in range(50):
            A = P[f_] @ R_.T * s_ + t_; B = np.array([(lambda h: h[0][:] if h[0] else (np.nan,) * 3)(HB_.find_nearest(V(a), .08)) for a in A]); d = np.linalg.norm(A - B, axis=1); ok_ = d <= np.nanpercentile(d, 80); a, b = P[f_][ok_], B[ok_]; ma, mb = a.mean(0), b.mean(0); U_, D_, Vt = np.linalg.svd((b - mb).T @ (a - ma) / len(a)); R_ = U_ @ np.diag([1, 1, np.sign(np.linalg.det(U_ @ Vt))]) @ Vt; s_ = D_.sum() / ((a - ma) ** 2).sum(1).mean(); t_ = mb - s_ * R_ @ ma
        e_ = float(np.nanmedian(d)); best = min(best or (9,), (e_, dz, R_, s_, t_), key=lambda q: q[0])
    say("겹침 오차 mm", round(best[0] * 1000, 2), "배율", round(best[3], 4), "옮김", best[4].round(3)); P = P @ best[2].T * best[3] + best[4]
hi.data.vertices.foreach_set("co", P.astype("f4").ravel()); hi.data.update(); cutz, tilt = C["cut"]; cut = lambda Q: cutz - tilt * Q[..., 0]; say("원본", len(P), P.min(0).round(3), P.max(0).round(3))
nodes = hi.data.materials[0].node_tree.nodes; pics = [n for n in nodes if n.type == "TEX_IMAGE"]; col = next(n for n in pics if any(l.to_socket.name == "Base Color" for l in n.outputs[0].links)); mr = next((n for n in pics if n is not col and not any(l.to_node.type == "NORMAL_MAP" for l in n.outputs[0].links)), None); px = pix(col.image); HU = vuv(hi); HC = lin(at(px, HU)[:, :3])
if not had:
    weld = bpy.data.objects.new("weld", hi.data.copy()); bpy.context.scene.collection.objects.link(weld); only(weld); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.object.mode_set(mode="OBJECT"); weld.data.attributes.get("custom_normal") and weld.data.attributes.remove(weld.data.attributes["custom_normal"]); say("그림 이음새에서 갈라진 점을 붙임", len(hi.data.vertices), "→", len(weld.data.vertices))
    mid_ = bpy.data.objects.new("mid", weld.data.copy()); bpy.context.scene.collection.objects.link(mid_); m = mid_.modifiers.new("d", "DECIMATE"); m.ratio = 220000 / len(hi.data.polygons); only(mid_); bpy.ops.object.modifier_apply(modifier="d"); m = weld.modifiers.new("d", "DECIMATE"); m.ratio = .12; only(weld); bpy.ops.object.modifier_apply(modifier="d"); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=CACHE, compress=False); open(CACHE + ".key", "w").write(key); hi, weld, mid_ = (bpy.data.objects[n] for n in ("hi", "weld", "mid")); nodes = hi.data.materials[0].node_tree.nodes; pics = [n for n in nodes if n.type == "TEX_IMAGE"]; col = next(n for n in pics if any(l.to_socket.name == "Base Color" for l in n.outputs[0].links))
MP = world(mid_); BT = tree(mid_, MP); say("중간 판", len(MP))

# 2. 몸의 목둘레를 원본 목에 맞춘다
def neck(o, Q):
    """몸 점마다 원본 겉면에서 가장 가까운 자리까지 민다. 자르는 선 위는 다, 아래와 어깨 쪽으로 갈수록 덜."""
    rch = C.get("reach", .062); w = step(-rch, -.004, Q[:, 2] - cut(Q)) * (1 - step(.078, .135, np.abs(Q[:, 1]))) * (np.abs(Q[:, 0]) < .14); D = np.zeros_like(Q); ok = np.zeros(len(Q), bool)
    for i in np.flatnonzero((w > 0) & (Q[:, 2] < cut(Q) + .09)):
        h = BT.find_nearest(V(Q[i]), .07)
        if h[0] is not None: D[i] = np.array(h[0]) - Q[i]; ok[i] = True
    return D, w, ok
def earzone(p, low=.085):   # 귀 앞 볼과 관자놀이 아래만. 귀 뒤와 목은 넣지 않는다
    z_ = step(.80, 1.15, ((p[..., 0] - ex + .092) / np.where(p[..., 0] > ex - .092, C.get("earf", .026), .026)) ** 2 + ((p[..., 2] - ez - C["ear"]) / .036) ** 2) * step(ex - .094, ex - .084, p[..., 0]) * (1 - step(ex - .046, ex - .034, p[..., 0])) * step(ez - low, ez - low + .020, p[..., 2]) * (1 - step(ez - .002, ez + .014, p[..., 2]))
    if "brow" in C: b0_, b1_ = C["brow"]; z_ = np.maximum(z_, step(ez + b0_, ez + b0_ + .004, p[..., 2]) * (1 - step(ez + b1_ - .004, ez + b1_, p[..., 2])) * (1 - step(.026, .034, np.abs(p[..., 1]))) * (p[..., 0] > ex - .045))   # 이마 가운데 머리선에 남은 가시
    return z_
def hem(o, Q, n=20, most=.006):   # 윗옷 가장자리의 톱니를 편다
    top_ = [i for i, mm in enumerate(o.data.materials) if "Top" in mm.name]; cn = {}
    for p in o.data.polygons:
        if p.material_index in top_:
            v = p.vertices
            for i in range(len(v)): k_ = (min(v[i], v[i - 1]), max(v[i], v[i - 1])); cn[k_] = cn.get(k_, 0) + 1
    be = np.array([k_ for k_, c_n in cn.items() if c_n == 1])
    if not len(be): return Q
    Qs = Q.copy(); n_a = np.zeros(len(Q)); np.add.at(n_a, be.ravel(), 1); m_ = n_a == 2
    for _ in range(n): a_ = np.zeros_like(Q); np.add.at(a_, be[:, 0], Qs[be[:, 1]]); np.add.at(a_, be[:, 1], Qs[be[:, 0]]); Qs[m_] = Qs[m_] * .5 + a_[m_] * .25
    mv_ = Qs - Q; L_ = np.linalg.norm(mv_, axis=1, keepdims=True); mv_ *= np.minimum(1, most / np.maximum(L_, 1e-9)); ea = np.array([e.vertices[:] for e in o.data.edges]); sm_ = mv_.copy(); isT = np.zeros(len(Q), bool); isT[[v for p in o.data.polygons if p.material_index in top_ for v in p.vertices]] = True
    for _ in range(6): a_ = sm_.copy(); c_a = np.ones(len(Q)); np.add.at(a_, ea[:, 0], sm_[ea[:, 1]]); np.add.at(a_, ea[:, 1], sm_[ea[:, 0]]); np.add.at(c_a, ea.ravel(), 1); sm_ = np.where(m_[:, None], mv_, a_ / c_a[:, None])   # 안쪽 천도 부드럽게 따라온다
    return Q + sm_ * (isT * step(cutz - .15, cutz - .11, Q[:, 2]))[:, None]   # 겨드랑이 쪽 가장자리는 건드리지 않는다
rows = []; fbx = {}
for kind in ("bare", "tied"):
    have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{OLD}/{who}_{kind}.fbx"); new = [o for o in bpy.data.objects if o not in have]; rig = next(o for o in new if o.type == "ARMATURE"); wear = [o for o in new if o.name.startswith("Mesh_Wear")]; [bpy.data.objects.remove(o) for o in new if o.type == "MESH" and not o.name.startswith("Mesh_Wear")]; fbx[kind] = (rig, wear)
    for o in wear:
        if kind == "tied": only(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=2e-5); bpy.ops.object.mode_set(mode="OBJECT")   # 그림 이음새에서 갈라진 점을 붙인다
        Q = world(o); QB = Q.copy(); D, w, ok = neck(o, Q); names = [mm.name.split(".")[0] for mm in o.data.materials]; mi = np.empty(len(o.data.polygons), "i4"); o.data.polygons.foreach_get("material_index", mi); lt = np.empty(len(o.data.polygons), "i4"); o.data.polygons.foreach_get("loop_total", lt); lv = np.empty(len(o.data.loops), "i4"); o.data.loops.foreach_get("vertex_index", lv); lm = np.repeat(mi, lt); skin = np.zeros(len(Q), bool)
        for a, n in enumerate(names): skin[lv[lm == a]] |= "Skin" in n or n.endswith("_skin")
        fade = np.ones(len(Q)); near2 = fade
        if kind == "tied" and (~skin).any():   # 어깨끈 밑의 살은 그대로 둔다. 끈이 따라 움직이면 틈이 생긴다
            cc = np.flatnonzero(~skin & (Q[:, 2] > cutz - .16)); kc = KDTree(len(cc)); [kc.insert(Q[i], int(i)) for i in cc]; kc.balance(); fade = step(.004, .034, np.array([kc.find(q)[2] if q[2] > cutz - .16 else 9. for q in Q])); near2 = step(.004, .015, np.array([kc.find(q)[2] if q[2] > cutz - .16 else 9. for q in Q])); w = w * np.where(Q[:, 2] > cut(Q) - .006, 1., fade)
        if (skin & ok).sum() > 50:   # 천은 바로 밑 살이 움직인 만큼 같이 움직인다
            sk = np.flatnonzero(skin & ok); kd = KDTree(len(sk)); [kd.insert(Q[i], j) for j, i in enumerate(sk)]; kd.balance()
            D0 = D.copy()
            for i in np.flatnonzero(ok): n = kd.find_n(Q[i], 12); a = np.array([1 / (x[2] + .006) for x in n]); D[i] = (D0[sk[[x[1] for x in n]]] * a[:, None]).sum(0) / a.sum()
            Q = Q + D * w[:, None]
        else:   # 깃: 새 목보다 안으로 들어간 만큼만 민다
            r = np.linalg.norm(D, axis=1); out = np.einsum("ij,ij->i", D, Q - np.c_[np.full(len(Q), C.get("axis", [0, .35])[0]), np.zeros(len(Q)), Q[:, 2]]) > 0; sk = np.flatnonzero(ok); kd = KDTree(len(sk)); [kd.insert(Q[i], j) for j, i in enumerate(sk)]; kd.balance(); E = np.where(out[:, None], D, 0) * (1 + .009 / np.maximum(r, 1e-4))[:, None]; E = np.where((r > 0)[:, None] & out[:, None], E, 0); G = E.copy()
            for i in sk: G[i] = E[sk[[x[1] for x in kd.find_n(Q[i], 60)]]].mean(0)
            Q = Q + G
        if (skin & ok).sum() > 50:
            e2 = np.array([e.vertices[:] for e in o.data.edges]); wq = step(-.075, -.03, Q[:, 2] - cut(Q)) * (1 - step(.004, .028, Q[:, 2] - cut(Q))) * (np.abs(Q[:, 1]) < .13) * skin; wq = wq * C.get("smooth", .5) * near2
            tri_ = {}; [tri_.__setitem__(k_, tri_.get(k_, 0) + 1) for p in o.data.polygons for k_ in p.edge_keys]; top_ = np.unique([v for k_, n in tri_.items() if n == 1 for v in k_]).astype(int); top_ = top_[skin[top_]]; ztop = Q[top_, 2].copy()   # 목 윗단은 높이를 지킨다. 내려가면 머리와 벌어져 검은 틈이 된다
            for _ in range(C.get("rounds", 14)): Q[top_, 2] = np.maximum(Q[top_, 2], ztop); a_ = Q.copy(); n_a = np.ones(len(Q)); np.add.at(a_, e2[:, 0], Q[e2[:, 1]]); np.add.at(a_, e2[:, 1], Q[e2[:, 0]]); np.add.at(n_a, e2.ravel(), 1); Q = Q * (1 - wq[:, None]) + a_ / n_a[:, None] * wq[:, None]
            Q[top_, 2] = np.maximum(Q[top_, 2], ztop)
        cl = np.flatnonzero(~skin & (QB[:, 2] > cutz - .16) & (np.abs(QB[:, 1]) < .22)); sk = np.flatnonzero(skin & (QB[:, 2] > cutz - .19) & (np.abs(QB[:, 1]) < .24))
        if kind == "tied" and len(cl) and len(sk):   # 옷은 바로 밑 살이 옮겨간 만큼 따라가고, 살보다 늘 2mm 밖에 있다
            kq = KDTree(len(sk)); [kq.insert(QB[i], j) for j, i in enumerate(sk)]; kq.balance(); dl = Q[sk] - QB[sk]
            for i in cl: n = kq.find_n(QB[i], 10); a = np.array([1 / (x[2] + .003) for x in n]); Q[i] = QB[i] + (dl[[x[1] for x in n]] * a[:, None]).sum(0) / a.sum() * C.get("follow", 0.)
            Q = hem(o, Q); put(o, Q); T_ = np.array([list(p.vertices) for p in o.data.polygons if skin[list(p.vertices)].all() and len(p.vertices) == 3]); BS = BVHTree.FromPolygons(Q.tolist(), T_.tolist())
            for it_ in range(3):   # 밖으로 밀고, 민 만큼을 이웃과 고르게 하기를 되풀이한다(어깨끈 끝이 뿔처럼 서지 않게)
              Qc = Q.copy()
              for i in cl:
                h = BS.find_nearest(V(Q[i]), .02)
                if h[0] is not None: g_ = float((V(Q[i]) - h[0]).dot(h[1])); g_ < .0032 and Q.__setitem__(i, Q[i] + np.array(h[1]) * (.0032 - g_))
              if it_ < 2:
                mv = Q - Qc; e3 = np.array([e.vertices[:] for e in o.data.edges]); cm = np.zeros(len(Q), bool); cm[cl] = True; e3 = e3[cm[e3].all(1)]; dg = np.ones(len(Q)); np.add.at(dg, e3.ravel(), 1)
                for _ in range(8): a_ = mv.copy(); np.add.at(a_, e3[:, 0], mv[e3[:, 1]]); np.add.at(a_, e3[:, 1], mv[e3[:, 0]]); mv = a_ / dg[:, None]
                Q = Qc + mv
        if kind == "tied" and "LOD1" not in o.name:   # 이을 띠만 촘촘하게 나눈다. 모양은 다 정해진 뒤라 그대로다
            put(o, Q); fc = np.array([Q[list(p.vertices)].mean(0) for p in o.data.polygons]); sm = np.array(["Skin" in mm.name for mm in o.data.materials])[[p.material_index for p in o.data.polygons]]; only(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", sm & (fc[:, 2] > cut(fc) - .022) & (fc[:, 2] < cut(fc) + .035)); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.subdivide(number_cuts=3); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode="OBJECT"); Q = world(o); skin = np.zeros(len(Q), bool); skin[[v for p in o.data.polygons if "Skin" in o.data.materials[p.material_index].name for v in p.vertices]] = True
        put(o, Q)
        if skin.any() and kind == "tied":
            up = Q[:, 2] - cut(Q); bnd = np.zeros(len(Q), bool); cnt = {}
            for p in o.data.polygons:
                v = p.vertices
                for i in range(len(v)): k_ = (min(v[i], v[i - 1]), max(v[i], v[i - 1])); cnt[k_] = cnt.get(k_, 0) + 1
            for (i, j), n in cnt.items(): (n == 1) and bnd.__setitem__([i, j], True)
            q = bnd & skin & (np.abs(Q[:, 1]) < .075) & (up > -.03) & (np.abs(Q[:, 0]) < .09); say("몸 목의 위 끝이 자르는 면보다 높은 만큼 mm", (up[q].min() * 1000).round(1) if q.any() else None)
            fc = np.array([Q[list(p.vertices)].mean(0) for p in o.data.polygons]); slice_(o, False, (fc[:, 2] > cutz - .05) & (np.abs(fc[:, 1]) < .20)); R_ = rim(o); say("몸 테두리", len(R_), "둘레 cm", round(float(np.linalg.norm(world(o)[R_[:, 0]] - world(o)[R_[:, 1]], axis=1).sum()) * 100, 1))
        say(kind, o.name, "민 점", int((w > .01).sum()), "가장 많이", round(float(np.linalg.norm(D * (w[:, None] if len(w) == len(D) else 1), axis=1).max()), 4))
body = next(o for o in fbx["tied"][1] if o.name.startswith("Mesh_Wear") and "LOD1" not in o.name); BQ = world(body); names = [mm.name.split(".")[0] for mm in body.data.materials]

# 3. 살 색: 몸을 얼굴에 맞춘다(목 경계의 평균 색 비로)
im = bpy.data.images.load(f"{OLD}/{who}_skin2_c.png"); sp = pix(im); BU = vuv(body); mi = np.empty(len(body.data.polygons), "i4"); body.data.polygons.foreach_get("material_index", mi); sv = np.unique([v for p, a in zip(body.data.polygons, mi) if "Skin" in names[a] for v in p.vertices]); BC = lin(at(sp, BU)[:, :3]); lum = lambda c: c @ [.2126, .7152, .0722]
near = sv[(np.abs(BQ[sv, 2] - cut(BQ[sv])) < .02)]; h = (np.abs(P[:, 2] - cut(P) - .008) < .012) & (P[:, 0] > -.02); a, b = np.median(HC[h], 0), np.median(BC[near], 0); gain = a / b; say("목 색", srgb(a).round(3), "몸 색", srgb(b).round(3), "비", gain.round(3))
sk_ = np.zeros((sp.shape[0], sp.shape[1]), bool); q = (BU[sv] % 1 * [sp.shape[1] - 1, sp.shape[0] - 1]).astype(int); sk_[q[:, 1], q[:, 0]] = True; base = lin(sp[..., :3]); tone_ = np.median(BC[sv], 0); dv = np.log(np.maximum(base, 1e-4) / tone_)
def blur(a, n):   # 세 번 상자 흐림
    for _ in range(3):
        for ax in (0, 1): c_s = np.cumsum(np.concatenate([np.take(a, [0] * (n + 1), ax), a, np.take(a, [-1] * n, ax)], ax), ax); a = (np.take(c_s, range(2 * n + 1, c_s.shape[ax]), ax) - np.take(c_s, range(0, c_s.shape[ax] - 2 * n - 1), ax)) / (2 * n + 1)
    return a
lo_ = blur(dv, 24); gray = (dv - lo_).mean(-1, keepdims=True); base = tone_ * np.exp(np.clip(lo_, -.5, .5) * .45 + gray * .22 + (dv - lo_ - gray) * .06)   # 얼룩덜룩한 색 잡티를 누르고 살결 밝기만 조금 남긴다
g = base * gain * np.array(C.get("tone", [1, 1, 1])); sp[..., :3] = srgb(np.clip(g, 0, 1)); im2 = bpy.data.images.new("skin2", *im.size); im2.pixels.foreach_set(sp.ravel()); im2.filepath_raw = f"{OUT}/{who}_skin2_c.png"; im2.file_format = "PNG"; im2.save(); BC = lin(at(sp, BU)[:, :3]); kd = KDTree(len(sv)); [kd.insert(BQ[v], int(v)) for v in sv]; kd.balance()

# 4. 자르고 줄이기. 얼굴은 촘촘하게
low = weld; low.name = "Mesh_Head"
Q = world(low); slice_(low, True); Q = world(low); ex, ez = C["eye"]
f = step(.02, .06, Q[:, 0]) * step(ez - .125, ez - .10, Q[:, 2]) * (1 - step(ez + .03, ez + .05, Q[:, 2])); f = np.maximum(f * .55, f * (np.exp(-((np.abs(Q[:, 1]) - .033) ** 2 + (Q[:, 2] - ez) ** 2) / .022 ** 2) + np.exp(-(Q[:, 1] ** 2 + (Q[:, 2] - ez + .06) ** 2) / .025 ** 2))); f = np.maximum(f, .75 * (1 - step(.004, .014, Q[:, 2] - cut(Q)))); g = low.vertex_groups.new(name="_d"); [g.add([int(i)], float(1 - .93 * min(1, f[i])), "REPLACE") for i in range(len(Q))]
m = low.modifiers.new("d", "DECIMATE"); m.vertex_group = "_d"; m.vertex_group_factor = 1; m.ratio = C.get("tris", 48000) / len(low.data.polygons); bpy.ops.object.modifier_apply(modifier="d"); low.vertex_groups.clear(); Q = world(low); say("줄인 면", len(low.data.polygons), "얼굴 앞 점", int(((Q[:, 0] > .06) & (Q[:, 2] > ez - .1) & (Q[:, 2] < ez + .03)).sum()))
# 경계: 머리 테두리를 몸 테두리 선 위에 얹고, 그 변위를 위로 3cm에 걸쳐 푼다
slice_(low, True); only(low); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode="OBJECT"); Q = world(low)
if C.get("ear") is not None:   # 살에서 떨어져 떠 있는 머리 조각을 뗀다(눈 둘레는 두지 않는다)
    import bmesh; bm = bmesh.new(); bm.from_mesh(low.data); bm.verts.ensure_lookup_table(); seen = np.zeros(len(Q), bool); kill = []
    for v0 in bm.verts:
        if seen[v0.index]: continue
        seen[v0.index] = True; st = [v0]; grp = [v0]
        while st:
            for e in st.pop().link_edges:
                for w_ in e.verts:
                    if not seen[w_.index]: seen[w_.index] = True; st.append(w_); grp.append(w_)
        c0 = Q[[v.index for v in grp]].mean(0); len(grp) < 600 and c0[0] < ex - .025 and c0[2] < ez + .03 and kill.extend(grp)
    say("뗀 조각 점", len(kill)); bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(low.data); bm.free(); Q = world(low)
HR = rim(low); BR = rim(body); BN_ = co(body, "normal"); BP_ = world(body); A_, B_ = BP_[BR[:, 0]], BP_[BR[:, 1]]; rv = np.unique(HR); mv = np.zeros((len(rv), 3)); tn_ = np.zeros((len(rv), 3))
for i, v in enumerate(rv):
    ab = B_ - A_; u_ = np.clip(((Q[v] - A_) * ab).sum(1) / np.maximum((ab ** 2).sum(1), 1e-12), 0, 1); q = A_ + ab * u_[:, None]; j = np.linalg.norm(q - Q[v], axis=1).argmin(); mv[i] = q[j] - Q[v]; n = BN_[BR[j, 0]] * (1 - u_[j]) + BN_[BR[j, 1]] * u_[j]; tn_[i] = n / np.linalg.norm(n)
say("머리 테두리", len(HR), "맞추려 옮긴 거리 mm 가운데값, 최대", (np.median(np.linalg.norm(mv, axis=1)) * 1000).round(2), (np.linalg.norm(mv, axis=1).max() * 1000).round(2)); d = Q[:, 2] - cut(Q); wb = 1 - step(0, .030, d); rk = KDTree(len(rv)); [rk.insert(Q[v], i) for i, v in enumerate(rv)]; rk.balance(); low.data.polygons.foreach_set("use_smooth", [True] * len(low.data.polygons)); Q0 = Q.copy(); add = np.zeros_like(Q); nn_ = np.zeros_like(Q)
for i in np.flatnonzero(wb > .001): n = rk.find_n(V(Q0[i]), 12); a = np.array([1 / (x[2] + .0004 + d[i] * .3) ** 2 for x in n]); a /= a.sum(); j = [x[1] for x in n]; add[i] = (mv[j] * a[:, None]).sum(0); nn_[i] = (tn_[j] * a[:, None]).sum(0)
add[rv] = mv; nn_[rv] = tn_; QF = Q0 + add * wb[:, None]; SM = np.zeros(len(QF))
if C.get("ear") is not None:   # 귀 앞과 목덜미에 조각된 옛 잔머리는 모양째 펴서 매끈한 살로 만든다(색만 바꾸면 찢어진 살처럼 보인다)
    SM = earzone(QF); e4 = np.array([e.vertices[:] for e in low.data.edges]); dg4 = np.bincount(e4.ravel(), minlength=len(QF)).astype(float)
    for _ in range(500): QF = QF + (np.stack([np.bincount(e4[:, 0], QF[e4[:, 1], a], len(QF)) + np.bincount(e4[:, 1], QF[e4[:, 0], a], len(QF)) for a in range(3)], 1) / dg4[:, None] - QF) * SM[:, None]
    say("편 귀 앞 점", int((SM > .5).sum()))
put(low, QF); LN = co(low, "normal").copy(); wn = 1 - step(0, .012, d); LN = LN * (1 - wn[:, None]) + nn_ * wn[:, None]; LN /= np.linalg.norm(LN, axis=1, keepdims=True) + 1e-9; 
if SM.any():   # 편 자리의 빛 방향은 바깥을 보게 맞추고 고르게 한다
    ref3 = np.where((np.abs(QF[:, 1]) < .034)[:, None], np.array([1., 0, .2]), np.c_[np.full(len(QF), .25), np.sign(QF[:, 1]), np.zeros(len(QF))]); fl_ = (SM > .05) & ((LN * ref3).sum(1) < 0); LN[fl_] *= -1
    for _ in range(80): LN = LN + (np.stack([np.bincount(e4[:, 0], LN[e4[:, 1], a], len(QF)) + np.bincount(e4[:, 1], LN[e4[:, 0], a], len(QF)) for a in range(3)], 1) / dg4[:, None] - LN) * SM[:, None]
    LN /= np.linalg.norm(LN, axis=1, keepdims=True) + 1e-9
put(low, Q0); Q = Q0   # 색은 옮기기 전 자리에서 굽는다
# 5. 펼치기. 얼굴 조각은 크게
for u in list(low.data.uv_layers): low.data.uv_layers.remove(u)
low.data.uv_layers.new(name="UV"); T = np.array([p.vertices[:] for p in low.data.polygons]); E = {}; N = np.array([p.normal[:] for p in low.data.polygons]); A = np.array([p.area for p in low.data.polygons]); pairs = []
for t in range(len(T)):
    for e in range(3):
        x = (min(T[t, e], T[t, (e + 1) % 3]), max(T[t, e], T[t, (e + 1) % 3])); (pairs.append((E[x], t)) if x in E else E.__setitem__(x, t))
pairs = np.array(pairs); M_ = N * A[:, None]
for _ in range(40): D = M_.copy(); np.add.at(D, pairs[:, 0], M_[pairs[:, 1]]); np.add.at(D, pairs[:, 1], M_[pairs[:, 0]]); M_ = D / 4; # 법선을 고르게 해서 조각이 잘게 부서지지 않게 한다
M_ /= np.linalg.norm(M_, axis=1, keepdims=True) + 1e-9; rg = ((N * M_).sum(1) < .80).astype(float)
for _ in range(8): D = rg * 1.; np.add.at(D, pairs[:, 0], rg[pairs[:, 1]]); np.add.at(D, pairs[:, 1], rg[pairs[:, 0]]); rg = D / 4
mess = rg > .16; say("머리카락처럼 거친 면", int(mess.sum())); dirs = np.array([[1, 0, 0], [-1, .55, 0], [-1, -.55, 0], [.0, 1, 0], [.0, -1, 0], [0, 0, 1], [-.5, 0, .9], [.3, 0, -1]], float); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True); score = M_ @ dirs.T; score[:, 0] += .28; lab = score.argmax(1)
for _ in range(30):   # 이웃과 같은 쪽으로 모은다
    vote = np.zeros((len(T), 8)); vote[np.arange(len(T)), lab] += 1.2; np.add.at(vote, (pairs[:, 0], lab[pairs[:, 1]]), 1); np.add.at(vote, (pairs[:, 1], lab[pairs[:, 0]]), 1); lab = vote.argmax(1)
eid = {tuple(sorted(e.vertices)): e.index for e in low.data.edges}; seam = np.zeros(len(low.data.edges), bool)
for x, y in pairs[(lab[pairs[:, 0]] != lab[pairs[:, 1]]) | (mess[pairs[:, 0]] != mess[pairs[:, 1]])]: k2 = tuple(sorted(set(T[x]) & set(T[y]))); (len(k2) == 2) and seam.__setitem__(eid[tuple(int(q) for q in k2)], True)
low.data.edges.foreach_set("use_seam", seam); only(low); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); low.data.polygons.foreach_set("select", ~mess); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.unwrap(method="CONFORMAL", margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
low.data.polygons.foreach_set("select", mess); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=.001); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT"); low.data.normals_split_custom_set_from_vertices(LN.tolist())
li = np.empty(len(low.data.loops), "i4"); low.data.loops.foreach_get("vertex_index", li); uv = np.empty(len(li) * 2, "f4"); low.data.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); T = li.reshape(-1, 3); par = np.arange(len(T)); key = {}
def root(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
for t in range(len(T)):
    for e in range(3):
        x = tuple(sorted(((T[t, e], *uv[3 * t + e].round(6)), (T[t, (e + 1) % 3], *uv[3 * t + (e + 1) % 3].round(6)))))
        if x in key: par[root(t)] = root(key[x])
        else: key[x] = t
isl = np.array([root(i) for i in range(len(T))]); face = np.repeat((Q[T].mean(1)[:, 0] > .055) & (Q[T].mean(1)[:, 2] > ez - .12) & (Q[T].mean(1)[:, 2] < ez + .045), 3).reshape(-1, 3)[:, 0]; big = [i for i in np.unique(isl) if face[isl == i].mean() > .5]; q = np.isin(np.repeat(isl, 3), big); uv[q] *= 1.8; low.data.uv_layers[0].data.foreach_set("uv", uv.ravel()); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.002, rotate=True); bpy.ops.object.mode_set(mode="OBJECT"); say("조각", len(np.unique(isl)), "얼굴 조각", len(big))

# 6. 굽기
def heal(c, n, X, may, low):
    """굽다가 빗나가 검게 빈 텍셀을 실제로 가까운 자리(3차원)의 색으로 메운다. 그림에서 이웃한 조각은 엉뚱한 곳일 수 있다."""
    L = c.mean(-1); ins = np.abs(X).sum(-1) > .01; good = ins & (L > 1e-4); c = c.copy(); n = n.copy(); todo = ins & (L <= 1e-4); vox = lambda q, k: (lambda i: (i[:, 0] + 400) * 1000000 + (i[:, 1] + 400) * 1000 + i[:, 2])((q / k).round().astype(np.int64))
    def table(k, m): u, iv = np.unique(vox(X[m], k), return_inverse=True); w = np.bincount(iv); return u, np.stack([np.bincount(iv, c[m][:, a]) / w for a in range(3)], 1)
    if low: u, t = table(.006, good); j = np.searchsorted(u, vox(X[good], .006)); g2 = good.copy(); g2[good] = L[good] > low * t[j].mean(1); g2 |= good & ~may; todo |= good & ~g2; good = g2
    n[todo | (may & (n[..., 2] < .62))] = (.5, .5, 1)
    for k in (.004, .010, .030):
        if not todo.any(): break
        u, t = table(k, good); v = vox(X[todo], k); j = np.minimum(np.searchsorted(u, v), len(u) - 1); hit = u[j] == v; ii = np.argwhere(todo)[hit]; c[ii[:, 0], ii[:, 1]] = t[j[hit]]; todo[ii[:, 0], ii[:, 1]] = False
    return c, n
s = bpy.context.scene; s.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices(); [setattr(x, "use", x.type != "CPU") for x in pr.devices]; s.cycles.device = "GPU"; s.cycles.samples = 4; s.render.bake.use_selected_to_active = True; s.render.bake.cage_extrusion = .004; s.render.bake.max_ray_distance = .012; s.render.bake.margin = 12
lm = bpy.data.materials.new("Head"); lm.use_nodes = True; low.data.materials.clear(); low.data.materials.append(lm); tn = lm.node_tree.nodes.new("ShaderNodeTexImage"); lm.node_tree.nodes.active = tn; nt = hi.data.materials[0].node_tree; em = nt.nodes.new("ShaderNodeEmission"); outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); keep = outn.inputs[0].links[0].from_socket
def bake(kind, src=None):
    im = bpy.data.images.new(kind, SZ, SZ, float_buffer=True, is_data=kind != "c"); tn.image = im
    if src is not None: nt.links.new(src, em.inputs[0]); nt.links.new(em.outputs[0], outn.inputs[0])
    else: nt.links.new(keep, outn.inputs[0])
    only(low, hi); bpy.context.view_layer.objects.active = low; bpy.ops.object.bake(type="NORMAL" if src is None else "EMIT", use_clear=True); say("구움", kind); return pix(im)
c_ = bake("c", col.outputs[0]); n_ = bake("n"); r_ = bake("r", mr.outputs[0])[..., 1] if mr else np.full((SZ, SZ), .6)
# 텍셀마다의 자리(눈, 경계, 머리카락을 가리는 데 쓴다)
pa = bpy.data.materials.new("p"); pa.use_nodes = True; pn = pa.node_tree.nodes; pg = pn.new("ShaderNodeNewGeometry"); pe = pn.new("ShaderNodeEmission"); pa.node_tree.links.new(pg.outputs["Position"], pe.inputs[0]); pa.node_tree.links.new(pe.outputs[0], next(n for n in pn if n.type == "OUTPUT_MATERIAL").inputs[0]); pt = pn.new("ShaderNodeTexImage"); pt.image = bpy.data.images.new("pos", SZ // 2, SZ // 2, float_buffer=True, is_data=True); pn.active = pt; low.data.materials[0] = pa; s.render.bake.use_selected_to_active = False; only(low); bpy.ops.object.bake(type="EMIT", use_clear=True); X = pix(pt.image)[..., :3].repeat(2, 0).repeat(2, 1); low.data.materials[0] = lm
c_ = c_[..., :3]; has = np.abs(X).sum(-1) > .01; c_, nh = heal(c_, n_[..., :3], X, has & ~((X[..., 0] > ex - .055) & (X[..., 2] > ez - .12) & (X[..., 2] < ez + .045)) & (X[..., 2] > cut(X) + .02), C.get("dark", 0)); n_[..., :3] = nh
if C.get("ear") is not None:   # 귀 둘레와 목덜미의 잔털은 살 위에 옅게 번진 색으로 바꾼다
    e_ = earzone(X) * has; uvl = low.data.uv_layers.active.data; X = X.copy(); has = has.copy(); nr = 0   # 굽기가 빗나간 자리는 검게 남으므로, 편 면의 그림 자리는 면에서 직접 구한다
    for p in low.data.polygons:
        vs_ = list(p.vertices)
        if SM[vs_].max() < .05: continue
        uv3 = np.array([uvl[l].uv[:] for l in p.loop_indices]) * SZ - .5; lo4 = np.maximum(np.floor(uv3.min(0)).astype(int) - 2, 0); hi4 = np.minimum(np.ceil(uv3.max(0)).astype(int) + 3, SZ); gx_, gy_ = np.meshgrid(np.arange(lo4[0], hi4[0]), np.arange(lo4[1], hi4[1])); M3 = np.array([[*uv3[0], 1], [*uv3[1], 1], [*uv3[2], 1]]).T
        if abs(np.linalg.det(M3)) < 1e-6: continue
        bc = np.linalg.inv(M3) @ np.stack([gx_.ravel(), gy_.ravel(), np.ones(gx_.size)]); tol = 1.5 * np.abs(np.linalg.inv(M3)[:, :2]).sum(1); m_ = (bc >= -tol[:, None]).all(0); yy_, xx_ = gy_.ravel()[m_], gx_.ravel()[m_]; bb = np.clip(bc[:, m_], 0, 1); bb /= bb.sum(0); inside = (bc[:, m_] >= 0).all(0); w_ = inside | ~has[yy_, xx_].astype(bool); yy_, xx_, bb = yy_[w_], xx_[w_], bb[:, w_]; X[yy_, xx_] = bb.T @ Q0[vs_]; e_[yy_, xx_] = bb.T @ SM[vs_]; has[yy_, xx_] = 1; nr += len(yy_)
    say("면에서 구한 그림 점", nr); Ls = c_.mean(-1); sm_ = has & (X[..., 0] > ex - .03) & (X[..., 2] < ez - .02) & (X[..., 2] > ez - .09); ref_ = np.median(Ls[sm_]); clean = has & (Ls > .78 * ref_) & (Ls < 1.5 * ref_) & (c_[..., 0] > c_[..., 2] * 1.25) & (X[..., 2] < ez + .02) & (X[..., 2] > ez - .16) & (X[..., 0] < ex - .010) & (e_ < .02) & (((X[..., 0] - ex + .092) / .026) ** 2 + ((X[..., 2] - ez - C["ear"]) / .036) ** 2 > 1.5) & (np.abs(X[..., 1]) > .03) | (has & (e_ < .02) & (Ls > .78 * ref_) & (Ls < 1.5 * ref_) & (np.abs(X[..., 1]) < .04) & (X[..., 2] > ez + .040) & (X[..., 2] < ez + .058) & (X[..., 0] > ex - .03))
    vk = lambda p, k: (lambda i: (i[:, 0] + 400) * 1000000 + (i[:, 1] + 400) * 1000 + i[:, 2])((p / k).round().astype(np.int64)); mean_ = lambda m, k: (lambda iv: (lambda wt: ([np.bincount(iv, X[m][:, a]) / wt for a in range(3)], [np.bincount(iv, c_[m][:, a]) / wt for a in range(3)], wt))(np.bincount(iv)))(np.unique(vk(X[m], k), return_inverse=True)[1].ravel())
    cp, cc_, cw = mean_(clean, .005); cp, cc_ = np.stack(cp, 1)[cw > 30], np.stack(cc_, 1)[cw > 30]; kc4 = KDTree(len(cp)); [kc4.insert(p, i) for i, p in enumerate(cp)]; kc4.balance()   # 둘레의 깨끗한 살색을 거리로 섞어 채운다
    in_ = has & (((X[..., 0] - ex + .092) / .030) ** 2 + ((X[..., 2] - ez - C["ear"]) / .042) ** 2 < 1.) & (Ls < .58 * ref_); nape = has & (X[..., 0] < ex - .100) & (X[..., 2] < ez - .030) & (X[..., 2] > ez - .135) & (Ls < .84 * ref_) & (e_ < .5); spot = has & (np.abs(X[..., 1]) > .030) & (X[..., 0] > ex - .060) & (X[..., 2] < ez - .024) & (X[..., 2] > ez - .125) & (Ls < .92 * ref_) & bool(C.get("spots"))   # 목덜미에 번진 머리색, 볼과 턱의 잔점
    q = (e_ > .01) | in_ | nape | spot; uq4, iv = np.unique((X[q] / .002).round().astype(np.int32), axis=0, return_inverse=True); iv = iv.ravel(); g4 = np.array([(lambda n: (lambda w: (cc_[[x[1] for x in n]] * w[:, None]).sum(0) / w.sum())(np.array([1 / (x[2] + .006) ** 2 for x in n])))(kc4.find_n(p * .002, 40)) for p in uq4]); tgt = g4[iv]
    rat = Ls[q] / np.maximum(tgt.mean(1), 1e-4); a_ = np.maximum.reduce([e_[q], in_[q] * .85, nape[q] * np.clip((.95 - rat) / .12, 0, 1) * .95, spot[q] * np.clip((.90 - rat) / .08, 0, 1)])[:, None]; tgt = tgt * np.where(in_[q] & (e_[q] < .5), .72, 1.)[:, None]; c_[q] = c_[q] * (1 - a_) + tgt * a_; nn2 = n_[..., :3]; eq = e_ > .01; nn2[eq] = nn2[eq] * (1 - e_[eq][:, None]) + np.array([.5, .5, 1]) * e_[eq][:, None]; n_[..., :3] = nn2
if C.get("htone") is not None:   # 밝은 머리: 두피에 남은 어두운 틈을 머리색으로 맞춘다
    ref_ = np.median(c_.mean(-1)[has & (X[..., 0] > ex - .03) & (X[..., 2] < ez - .02) & (X[..., 2] > ez - .09)]); Ls = c_.mean(-1); hz = has * np.maximum(step(ez + .000, ez + .010, X[..., 2]) * (1 - step(ex - .050, ex - .040, X[..., 0])), step(ez + .042, ez + .048, X[..., 2])) * (1 - step(.52, .74, Ls / ref_)); ht = np.array(C["htone"]); c_ = c_ * (1 - hz[..., None]) + ht * np.clip(Ls / ht.mean(), .62, 1.)[..., None] * hz[..., None]
c_ = c_ * (1 + (np.array(C.get("tone", [1, 1, 1])) - 1) * (1 - step(ez - .125, ez - .085, X[..., 2]))[..., None]); Y = X.reshape(-1, 3); L = c_ @ [.2126, .7152, .0722]
# 경계 색은 몸 색으로 넘긴다
band = (1 - step(.002, .024, X[..., 2] - cut(X))) * has; idx = np.argwhere(band > .002); uq, inv = np.unique((X[band > .002] / .004).round().astype(int), axis=0, return_inverse=True); tone = np.array([BC[[n[1] for n in kd.find_n(V(q * .004), 10)]].mean(0) for q in uq]) if len(uq) else np.zeros((0, 3)); B = c_.copy(); B[band > .002] = tone[inv.ravel()]; c_ = c_ * (1 - band[..., None]) + B * band[..., None]; n_[..., :3] = n_[..., :3] * (1 - band[..., None] * .8) + np.array([.5, .5, 1]) * band[..., None] * .8
eye = np.zeros((SZ, SZ))
for y, z in [((ey[i, 0] - mid[1]) * k, (ey[i, 1] - mid[2]) * k + ez) for i in (0, 1)]: eye = np.maximum(eye, (1 - step(.010, .015, np.abs(X[..., 1] - y))) * (1 - step(.0045, .007, np.abs(X[..., 2] - z))) * (X[..., 0] > ex - .03))
white = step(.60, .82, c_[..., 2] / np.maximum(c_[..., 0], .004)); eye = eye * white * has   # 살보다 푸른 곳 = 흰자와 눈동자
hair = np.zeros((SZ, SZ)); rough = np.clip(.60 + (r_ - np.median(r_[has])) * .35, .50, .82) * (1 - eye) + .20 * eye; R = np.dstack([rough, np.ones_like(rough), np.full_like(rough, .5) + .2 * eye, np.zeros_like(rough)])
def save(a, name, mode):
    a = np.clip(a, 0, 1).astype("f4"); im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=mode, is_data=True); im.alpha_mode = "CHANNEL_PACKED"; q = np.ones(a.shape[:2] + (4,), "f4"); q[..., :a.shape[2]] = a; im.pixels.foreach_set(q.ravel()); im.filepath_raw = f"{OUT}/{who}_{name}.png"; im.file_format = "PNG"; im.save()
save(srgb(c_), "head_c", False); save(n_[..., :3], "head_n", False); save(R[::2, ::2], "head_r", True); say("그림", "눈 텍셀", int((eye > .5).sum()))

# 7. 뼈에 붙이고 내보내기
put(low, QF); import bmesh; bm = bmesh.new(); bm.from_mesh(low.data); bm.verts.ensure_lookup_table()
if SM.any():   # 접혀 뒤집힌 면을 없애고, 1mm 안쪽에 매끈한 살을 받친다
    bm.normal_update(); back = [f for f in bm.faces if max(SM[v.index] for v in f.verts) > .05 and float(np.dot(f.normal[:], LN[[v.index for v in f.verts]].mean(0))) < .05]; kb5 = KDTree(max(1, len(back))); [kb5.insert(f.calc_center_median(), i) for i, f in enumerate(back)]; kb5.balance(); bmesh.ops.delete(bm, geom=back, context="FACES_ONLY"); ul0 = bm.loops.layers.uv.active; sk5 = [v.index for v in bm.verts if SM[v.index] > .6 and abs(QF[v.index][1]) > .034 and v.link_loops]; k5 = KDTree(len(sk5)); [k5.insert(QF[i], i) for i in sk5]; k5.balance(); uv5 = {i: bm.verts[i].link_loops[0][ul0].uv.copy() for i in sk5}; np5 = 0
    for sd in (-1, 1):
        gx5 = np.arange(ex - .096, ex - .032, .0025); gz5 = np.arange(ez - .088, ez + .016, .0025); two = [i for i in sk5 if QF[i][1] * sd > 0]; tq = QF[two]; gv = {}
        for a5, x5 in enumerate(gx5):
            for b5, z5 in enumerate(gz5):
                if earzone(np.array([x5, sd * .07, z5])) < .30: continue
                dd5 = (tq[:, 0] - x5) ** 2 + (tq[:, 2] - z5) ** 2; near5 = np.argsort(dd5)[:14]
                if dd5[near5[0]] < .005 ** 2: gv[a5, b5] = bm.verts.new((x5, float(np.median(tq[near5, 1])) - sd * .0011, z5))
        for (a5, b5) in list(gv):
            q5 = [gv.get(k) for k in ((a5, b5), (a5 + 1, b5), (a5 + 1, b5 + 1), (a5, b5 + 1))]
            if None in q5 or not back or kb5.find((q5[0].co + q5[2].co) / 2)[2] > .0045: continue   # 구멍이 난 자리에만
            f5 = bm.faces.new(q5 if sd < 0 else q5[::-1]); f5.smooth = True; f5.material_index = 0; u5 = uv5[k5.find(f5.calc_center_median())[1]]; np5 += 1
            for lp in f5.loops: lp[ul0].uv = u5
    say("뒤집힌 면", len(back), "받친 면", np5); bm.verts.index_update(); bm.verts.ensure_lookup_table()
ee = [e for e in bm.edges if e.is_boundary and all(v.index < len(Q0) and abs(Q0[v.index][2] - cut(Q0[v.index])) < .004 and abs(v.co.y) < .11 for v in e.verts)]; rs = {v.index for e in ee for v in e.verts}; say("머리 밑단 변", len(ee), "테두리 점", len(rv), "띠 단 점", len(rs)); n0 = len(bm.verts); [bm.verts.remove(v) for v in list(bm.verts) if v.index >= len(QF) and not v.link_faces]; bm.verts.index_update(); bm.verts.ensure_lookup_table(); ul = bm.loops.layers.uv.active; ruv = {i: bm.verts[i].link_loops[0][ul].uv.copy() for i in rs}; rk2 = KDTree(len(rs)); [rk2.insert(bm.verts[i].co, i) for i in rs]; rk2.balance(); ge = bmesh.ops.extrude_edge_only(bm, edges=ee)["geom"]; ctr = QF[rv].mean(0)
for fc_ in [q for q in ge if isinstance(q, bmesh.types.BMFace)]:   # 새로 단 면은 그림 자리가 비어 검게 보이므로 테두리의 자리를 물려준다
    for lp in fc_.loops: lp[ul].uv = ruv[rk2.find(lp.vert.co)[1]]
for v in [q for q in ge if isinstance(q, bmesh.types.BMVert)]: dr = v.co - V((ctr[0], ctr[1], v.co.z)); v.co += V((0, 0, -.014)) - dr.normalized() * .0045   # 테두리 안쪽에 짧은 치마를 달아 틈이 비치지 않게 한다
bm.to_mesh(low.data); bm.free(); LN = np.vstack([LN, np.zeros((len(low.data.vertices) - len(LN), 3))]); Qn = world(low); kk = KDTree(len(rv)); [kk.insert(QF[v], int(v)) for v in rv]; kk.balance()
kl = KDTree(len(QF)); [kl.insert(p, i) for i, p in enumerate(QF)]; kl.balance()
for i in range(len(QF), len(Qn)): LN[i] = LN[(kk if Qn[i][2] < cut(Qn[i]) + .012 else kl).find(Qn[i])[1]]
low.data.normals_split_custom_set_from_vertices(LN.tolist())
gn = {g.index: g.name for g in body.vertex_groups}; W = [{gn[g.group]: g.weight for g in v.groups} for v in body.data.vertices]; Q = world(low); hx = C["skull"]; line = hx[0][1] + (Q[:, 0] - hx[0][0]) * (hx[1][1] - hx[0][1]) / (hx[1][0] - hx[0][0]); hw = step(-.045, .012, Q[:, 2] - line); near = 1 - step(.0, .035, Q[:, 2] - cut(Q)); G = {n: low.vertex_groups.new(name=n) for n in ("UpperChest", "Neck", "Head", "Shoulder_L", "Shoulder_R", "UpperArm_L", "UpperArm_R", "Chest", "Spine")}
for i in range(len(Q)):
    w = {"Neck": (1 - hw[i]) * (1 - near[i]), "Head": hw[i] * (1 - near[i])}
    if near[i] > 0:
        for _, v, dd in kd.find_n(V(Q[i]), 4):
            for n, x in W[v].items(): w[n] = w.get(n, 0) + x * near[i] / 4
    t = sum(w.values()); [G[n].add([i], x / t, "REPLACE") for n, x in w.items() if n in G and x / t > .004]
[low.vertex_groups.remove(g) for g in list(low.vertex_groups) if not any(g.index in [x.group for x in v.groups] for v in low.data.vertices)]
bpy.data.objects.remove(hi); bpy.data.objects.remove(mid_)
for kind, (rig, wear) in fbx.items():
    h = bpy.data.objects.new("Mesh_Head_", low.data.copy()); s.collection.objects.link(h); [h.vertex_groups.new(name=g.name) for g in low.vertex_groups]
    for v in low.data.vertices: [h.vertex_groups[low.vertex_groups[g.group].name].add([v.index], g.weight, "REPLACE") for g in v.groups]
    h.parent = rig; h.matrix_parent_inverse = rig.matrix_world.inverted(); m = h.modifiers.new("a", "ARMATURE"); m.object = rig; other = [o for q in fbx.values() for o in [q[0], *q[1]]]
    for i, o in enumerate(list(bpy.data.objects)): o["far"] = o.get("far", "LOD1" in o.name); o.name = f"x_{i}"
    h.name = "Mesh_Head"; rig.name = who
    for o in wear: o.name = "Mesh_Wear_LOD1" if o["far"] else "Mesh_Wear"
    for o in [h, *wear]:
        for i, mm in enumerate(o.data.materials): mm.name = mm.name.split(".")[0]
    for mm in list(bpy.data.materials): mm.name = mm.name
    only(rig, h, *wear); bpy.ops.export_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", use_armature_deform_only=False); say("내보냄", kind, [(o.name, len(o.data.polygons)) for o in [h, *wear]])
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{who}_head.blend"); say("끝")
