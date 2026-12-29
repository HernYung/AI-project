"""머리카락 원본(마네킹에 씌운 트리포 모델)에서 머리카락만 떼어 crew_head.py가 심은 두상에 씌운다.
사용: blender -b --python crew_wig.py -- 설정.json   (설정의 hair: glb, color(dark|blond), start[scale,x,y,z], tris / bun: [x,z0,z1] 원본 두상에서 떼어 낼 쪽머리)
마네킹 얼굴을 두상 얼굴에 겹쳐 크기와 자리를 맞추고, 가려지는 옛 머리 면은 안으로 숨긴다. <who>_hairm_{c,n}.png를 굽는다."""
import bpy, sys, json, math, time, numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
C = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8")); H = C["hair"]; who, OUT = C["who"], C["out"]; SZ = 4096; t0 = time.time()
say = lambda *a: print("INFO", f"{time.time() - t0:.0f}s", *a, flush=True); step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
def world(o): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("co", a); M = np.array(o.matrix_world); return a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
def put(o, P): M = np.linalg.inv(np.array(o.matrix_world)); o.data.vertices.foreach_set("co", (P @ M[:3, :3].T + M[:3, 3]).astype("f4").ravel()); o.data.update()
def nor(o): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("normal", a); n = a.reshape(-1, 3) @ np.linalg.inv(np.array(o.matrix_world)[:3, :3]); return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
def pix(im): a = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)
def tris(o): o.data.calc_loop_triangles(); T = np.empty(len(o.data.loop_triangles) * 3, "i4"); o.data.loop_triangles.foreach_get("vertices", T); return T.reshape(-1, 3)
def only(*o): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
def drop(o, bad): m = o.modifiers.new("d", "MASK"); g = o.vertex_groups.new(name="_keep"); g.add(np.flatnonzero(~bad).tolist(), 1, "REPLACE"); m.vertex_group = "_keep"; only(o); bpy.ops.object.modifier_move_to_index(modifier="d", index=0); bpy.ops.object.modifier_apply(modifier="d"); o.vertex_groups.remove(o.vertex_groups["_keep"])
bpy.ops.wm.read_factory_settings(use_empty=True); sets = {}
for kind in ("bare", "tied"):
    have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx"); new = [o for o in bpy.data.objects if o not in have]; sets[kind] = (next(o for o in new if o.type == "ARMATURE"), {o.name.split(".")[0]: o for o in new if o.type == "MESH"})
head = sets["tied"][1]["Mesh_Head"]; HP = world(head); HB = BVHTree.FromPolygons(HP.tolist(), tris(head).tolist()); ex, ez = C["eye"]

# 1. 마네킹에서 머리카락 가리기(색으로)
have = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=H["glb"]); hi = next(o for o in bpy.data.objects if o not in have and o.type == "MESH"); P = world(hi); hi.parent = None; hi.matrix_world.identity(); nodes = hi.data.materials[0].node_tree.nodes; col = next(n for n in nodes if n.type == "TEX_IMAGE" and any(l.to_socket.name == "Base Color" for l in n.outputs[0].links)); px = pix(col.image)
li = np.empty(len(hi.data.loops), "i4"); hi.data.loops.foreach_get("vertex_index", li); u = np.empty(len(li) * 2, "f4"); hi.data.uv_layers[0].data.foreach_get("uv", u); U = np.zeros((len(P), 2), "f4"); U[li] = u.reshape(-1, 2); K = px[np.clip((U[:, 1] % 1 * px.shape[0]).astype(int), 0, px.shape[0] - 1), np.clip((U[:, 0] % 1 * px.shape[1]).astype(int), 0, px.shape[1] - 1), :3]
sat = (K.max(1) - K.min(1)) / (K.max(1) + 1e-4); isH = (K.mean(1) < .5) if H["color"] == "dark" else (sat > .115); Tm = tris(hi)
for _ in range(6): ac = np.zeros(len(P)); nc = np.zeros(len(P)); mt = isH[Tm].mean(1); [np.add.at(ac, Tm[:, j], mt) for j in range(3)]; [np.add.at(nc, Tm[:, j], 1) for j in range(3)]; isH = ac / np.maximum(nc, 1) > .5   # 잡티를 이웃 다수로 고른다
say("머리카락 점", int(isH.sum()), "전체", len(P))
# 2. 얼굴끼리 겹치기
s0, x0, y0, z0 = H["start"]; T_ = P * s0 + [x0, y0, z0]; f = np.flatnonzero(~isH & (T_[:, 0] > .035) & (T_[:, 2] < ez + .035) & (T_[:, 2] > ez - .095) & (np.abs(T_[:, 1]) < .07)); f = f[np.random.default_rng(1).choice(len(f), 2500, replace=False)]; R, s, t = np.eye(3), s0, np.array([x0, y0, z0], float)
for it in range(60):
    A = P[f] @ R.T * s + t; B = np.array([(lambda h: h[0][:] if h[0] else (np.nan,) * 3)(HB.find_nearest(V(a), .08)) for a in A]); d = np.linalg.norm(A - B, axis=1); ok = d < np.nanpercentile(d, 80); a, b = P[f][ok], B[ok]; ma, mb = a.mean(0), b.mean(0); U_, D_, Vt = np.linalg.svd((b - mb).T @ (a - ma) / len(a)); R = U_ @ np.diag([1, 1, np.sign(np.linalg.det(U_ @ Vt))]) @ Vt; s = D_.sum() / ((a - ma) ** 2).sum(1).mean(); t = mb - s * R @ ma
s *= H.get("grow", 1.0); t = mb - s * R @ ma + np.array(H.get("move", [0, 0, 0])); P = P @ R.T * s + t; say("겹침 오차 mm", round(float(np.nanmedian(d)) * 1000, 2), "배율", round(s, 4), "자리", t.round(3), "기움", [round(math.degrees(x), 1) for x in (math.atan2(R[1, 0], R[0, 0]), math.asin(-R[2, 0]))]); hi.data.vertices.foreach_set("co", P.astype("f4").ravel()); hi.data.update()
# 3. 머리카락만 남기고 줄이기
mi = hi.data.copy(); low = bpy.data.objects.new("Mesh_Hair", mi); bpy.context.scene.collection.objects.link(low); only(low); keep = isH.copy(); T = tris(low)
for _ in range(2): keep[T[keep[T].sum(1) >= 1].ravel()] = True   # 가장자리는 조금 넓게
drop(low, ~keep); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.object.mode_set(mode="OBJECT"); "custom_normal" in low.data.attributes and low.data.attributes.remove(low.data.attributes["custom_normal"])
E = np.array([e.vertices[:] for e in low.data.edges]); n = len(low.data.vertices); lab = np.arange(n)   # 작은 부스러기(눈썹, 콧구멍 얼룩)는 뺀다
while True:
    m = np.minimum(lab[E[:, 0]], lab[E[:, 1]]); nw = lab.copy(); np.minimum.at(nw, E[:, 0], m); np.minimum.at(nw, E[:, 1], m); nw = nw[nw]
    if (nw == lab).all(): break
    lab = nw
cnt = np.bincount(lab, minlength=n)[lab]; Q = world(low); face = (Q[:, 0] > ex - .035) & (np.abs(Q[:, 1]) < .052) & (Q[:, 2] < ez + .03) & (Q[:, 2] > ez - .12); bad = (cnt < 400) | ((cnt < n * .02) & (Q[:, 2] < ez - .15)) | (face & (cnt < n * .2)); drop(low, bad); m = low.modifiers.new("d", "DECIMATE"); m.ratio = H.get("tris", 42000) / len(low.data.polygons); only(low); bpy.ops.object.modifier_apply(modifier="d"); say("머리카락 면", len(low.data.polygons)); Q = world(low); low.data.polygons.foreach_set("use_smooth", [True] * len(low.data.polygons))
for x in list(low.data.uv_layers): low.data.uv_layers.remove(x)
low.data.uv_layers.new(name="UV"); only(low); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=.001); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.0015); bpy.ops.object.mode_set(mode="OBJECT")
sc = bpy.context.scene; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices(); [setattr(x, "use", x.type != "CPU") for x in pr.devices]; sc.cycles.device = "GPU"; sc.cycles.samples = 4; sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = .003; sc.render.bake.max_ray_distance = .010; sc.render.bake.margin = 12
lm = bpy.data.materials.new("HairM"); lm.use_nodes = True; low.data.materials.clear(); low.data.materials.append(lm); tn = lm.node_tree.nodes.new("ShaderNodeTexImage"); lm.node_tree.nodes.active = tn; nt = hi.data.materials[0].node_tree; em = nt.nodes.new("ShaderNodeEmission"); on = next(q for q in nt.nodes if q.type == "OUTPUT_MATERIAL"); old = on.inputs[0].links[0].from_socket
def bake(kind):
    im = bpy.data.images.new(kind, SZ, SZ, float_buffer=True, is_data=kind != "c"); tn.image = im
    if kind == "c": nt.links.new(col.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], on.inputs[0])
    else: nt.links.new(old, on.inputs[0])
    only(low, hi); bpy.ops.object.bake(type="EMIT" if kind == "c" else "NORMAL", use_clear=True); say("구움", kind); return pix(im)
c = bake("c")[..., :3]; n_ = bake("n")[..., :3]; lum_ = c.mean(-1); good = lum_ > 1e-4; h_, w_ = lum_.shape; bl = lambda v: v.reshape(h_ // 32, 32, w_ // 32, 32).sum((1, 3)); loc = (bl(lum_ * good) / np.maximum(bl(good.astype("f4")), 1)).repeat(32, 0).repeat(32, 1); bad = ~good | (lum_ < .55 * loc); g = (c.max(-1) - c.min(-1)) / (c.max(-1) + 1e-5); gray = step(.24, .10, g) if H["color"] != "dark" else step(.10, .3, c.mean(-1)); ok = c.sum(-1) > .001; tone = np.median(c[ok & (gray < .1)], 0); c = c * (1 - gray[..., None]) + tone * gray[..., None]; n_[bad | (n_[..., 2] < .62)] = (.5, .5, 1);   # 뒤집힌 방향은 빛을 못 받아 검은 구멍으로 보인다
c[bad] = tone * np.clip(loc[bad] / tone.mean(), .6, 1.1)[:, None] * .8   # 굽다가 빗나간 곳과 가닥 사이의 검은 틈은 머리색으로 메운다
lu = np.maximum(c.mean(-1, keepdims=True), H.get("floor", .42) * tone.mean());  c = c * .25 + lu * (tone / tone.mean()) * .75; c = c * np.array(H.get("tint", [1, 1, 1])); c[:8, :8] = tone * np.array(H.get("tint", [1, 1, 1])) * 1.1; n_[:8, :8] = (.5, .5, 1)   # 마네킹 색이 묻은 가장자리는 머리색으로
for a, name in ((srgb(np.clip(c, 0, 1)), "hairm_c"), (n_, "hairm_n")): im = bpy.data.images.new(name, SZ, SZ, is_data=True); q = np.ones((SZ, SZ, 4), "f4"); q[..., :3] = a; im.pixels.foreach_set(q.ravel()); im.filepath_raw = f"{OUT}/{who}_{name}.png"; im.file_format = "PNG"; im.save()
# 4. 두상: 쪽머리를 떼고, 새 머리에 가려지는 옛 머리 면은 안으로 숨긴다
WB = BVHTree.FromPolygons(Q.tolist(), tris(low).tolist()); N = nor(head); cov = np.zeros(len(HP))
for i in np.flatnonzero((HP[:, 2] > ez - .11)):
    h = WB.ray_cast(V(HP[i] - N[i] * .012), V(N[i]), .06); cov[i] = 1. if h[0] is not None else 0.
E = np.array([e.vertices[:] for e in head.data.edges]); kd = KDTree(len(HP)); [kd.insert(p, i) for i, p in enumerate(HP)]; kd.balance(); cv = cov.copy()
for i in np.flatnonzero(HP[:, 2] > ez - .12): cv[i] = np.mean([cov[x[1]] for x in kd.find_n(HP[i], 60)])
cv = cv * (1 - step(ex - .050, ex - .022, HP[:, 0]) * (HP[:, 2] > ez)); push = step(.80, 1., cv) * H.get("hide", .008); bx, b0, b1 = C.get("bun", [-9, 0, 0]); bun = (HP[:, 0] < bx) & (HP[:, 2] > b0) & (HP[:, 2] < b1); say("숨긴 점", int((push > .001).sum()), "쪽머리 점", int(bun.sum())); EA = np.array([e.vertices[:] for e in sets["tied"][1]["Mesh_Head"].data.edges]); fr = N.copy(); ed = lambda v: (lambda q: (np.add.at(q, EA[:, 0], v[EA[:, 1]]), np.add.at(q, EA[:, 1], v[EA[:, 0]]), q)[2])(v.copy())
for _ in range(25): fr = ed(fr); fr /= np.linalg.norm(fr, axis=1, keepdims=True) + 1e-9
fray = 1 - (N * fr).sum(1); dq = ed(np.ones(len(HP)))
for _ in range(6): fray = ed(fray) / dq
ear = step(.75, 1.25, ((HP[:, 0] - ex + .092) / .026) ** 2 + ((HP[:, 2] - ez - H.get("ear", -.012)) / .036) ** 2); ring = 1 - step(.7, 1.1, ((HP[:, 0] - ex + .088) / .058) ** 2 + ((HP[:, 2] - ez - H.get("ear", -.012)) / .062) ** 2); fray = np.maximum(step(.015, .07, fray), ring) * ear * (1 - np.where(HP[:, 2] > ez + .02, step(ex - .058, ex - .040, HP[:, 0]), step(ex - .046, ex - .030, HP[:, 0]))) * (HP[:, 2] > ez - .13); say("편 잔털 점", int((fray > .5).sum())); soft = np.maximum(step(.62, .95, cv), fray)[:, None]; dg = np.ones(len(HP)); np.add.at(dg, EA.ravel(), 1); NP = HP.copy(); NN = N.copy()   # 옛 머리 결을 매끈한 두피로 편 다음 안으로 넣는다(그냥 밀면 구겨져 새 머리 사이로 비친다)
for _ in range(120): q = NP.copy(); np.add.at(q, EA[:, 0], NP[EA[:, 1]]); np.add.at(q, EA[:, 1], NP[EA[:, 0]]); NP += (q / dg[:, None] - NP) * soft; q = NN.copy(); np.add.at(q, EA[:, 0], NN[EA[:, 1]]); np.add.at(q, EA[:, 1], NN[EA[:, 0]]); NN = q / dg[:, None]
NN /= np.linalg.norm(NN, axis=1, keepdims=True) + 1e-9; NP -= NN * push[:, None]
wr = next(o for n, o in sets["tied"][1].items() if n.startswith("Mesh_Wear") and "LOD1" not in n); wp = world(wr); BW = BVHTree.FromPolygons(wp.tolist(), tris(wr).tolist()); ins = np.zeros(len(Q), bool); Q = world(low)   # 어깨를 뚫고 들어간 머리카락은 없애고, 스친 것은 겉으로 민다
for i in np.flatnonzero(Q[:, 2] < ez - .11):
    h = BW.find_nearest(V(Q[i]), .045)
    if h[0] is not None: g_ = float((V(Q[i]) - h[0]).dot(h[1])); ins[i] = g_ < -.006; g_ < .003 and Q.__setitem__(i, Q[i] + np.array(h[1]) * (.003 - g_))
put(low, Q); drop(low, ins); say("몸속 머리카락 점", int(ins.sum())); Q = world(low); E = np.array([e.vertices[:] for e in low.data.edges]); lab = np.arange(len(Q))   # 잘리고 남은 조각을 치운다
for _ in range(400):
    m = np.minimum(lab[E[:, 0]], lab[E[:, 1]]); nw = lab.copy(); np.minimum.at(nw, E[:, 0], m); np.minimum.at(nw, E[:, 1], m); nw = nw[nw]
    if (nw == lab).all(): break
    lab = nw
cnt = np.bincount(lab, minlength=len(Q))[lab]; bit = (cnt < 160) & (Q[:, 2] < ez - .14); drop(low, bit); say("치운 조각 점", int(bit.sum())); Q = world(low)
nb = np.zeros(len(Q), bool); near_ = (Q[:, 0] > ex - .105) & (Q[:, 0] < ex - .030) & (Q[:, 2] < ez + .010) & (Q[:, 2] > ez - .06)   # 귀 앞에 붙은 마네킹 살 조각을 뗀다
for i in np.flatnonzero(near_): h = HB.find_nearest(V(Q[i]), .006); nb[i] = h[0] is not None
"line" in H and nb.__ior__((np.abs(Q[:, 1]) < .024) & (Q[:, 0] > ex - .040) & (Q[:, 2] < ez + H["line"])); drop(low, nb); say("귀 앞 조각 점", int(nb.sum())); Q = world(low)
if "wisp" in H:   # 얼굴 옆의 굵은 잔머리를 짧게 자르고 가는 올로 바꾼다
    W_ = H["wisp"]; rg = np.random.default_rng(5); drop(low, (Q[:, 0] > ex - .092) & (Q[:, 2] < ez + np.where(Q[:, 0] < ex - .030, W_["cut"], W_.get("front", -.030))) & (np.abs(Q[:, 1]) < .10)); HB2 = BVHTree.FromPolygons(HP.tolist(), tris(head).tolist()); vs, fs = [], []
    for sd in (-1, 1):
        for i in range(W_["n"]):
            x0 = ex - .030 - .045 * rg.random(); zt = ez + W_["cut"] + rg.uniform(.004, .016); zb = ez - rg.uniform(.035, .115); lean = rg.uniform(-.022, .012); wd = rg.uniform(.0004, .0011); ph = rg.uniform(0, 6); b0 = len(vs); pts = []
            for t in np.linspace(0, 1, 12): z = zt + (zb - zt) * t; h = HB2.ray_cast(V((x0 + lean * t, sd * .2, z)), V((0, -sd, 0)), .3); y = h[0][1] if h[0] is not None else sd * .06; pts.append([x0 + lean * t + .0045 * math.sin(ph + 5 * t), y + sd * (.0035 + .006 * math.sin(math.pi * min(1, t * 1.1))), z])
            pts = np.array(pts)
            for _ in range(4): pts[1:-1] = pts[1:-1] * .5 + (pts[:-2] + pts[2:]) * .25
            for q, t in zip(pts, np.linspace(0, 1, 12)): w_ = wd * (1 - t ** 3) + .0001; vs += [q + [-w_, 0, 0], q + [0, sd * w_ * .7, 0], q + [w_, 0, 0]]
            fs += [(b0 + 3 * a + k, b0 + 3 * a + k + 1, b0 + 3 * a + k + 4, b0 + 3 * a + k + 3)[::sd] for a in range(11) for k in (0, 1)]
    wm = bpy.data.meshes.new("wisp"); wm.from_pydata([tuple(map(float, v)) for v in vs], [], fs); wm.uv_layers.new(name=low.data.uv_layers[0].name).data.foreach_set("uv", np.full(len(wm.loops) * 2, 4.5 / SZ, "f4")); wm.materials.append(low.data.materials[0]); wm.polygons.foreach_set("use_smooth", [True] * len(fs)); wo = bpy.data.objects.new("wisp", wm); bpy.context.scene.collection.objects.link(wo); only(low, wo); bpy.ops.object.join(); Q = world(low)
import bmesh; bm = bmesh.new(); bm.from_mesh(low.data); ul = bm.loops.layers.uv.active; have_ = set(bm.faces); bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0); nf = [f for f in bm.faces if f not in have_]; big_ = [f for f in nf if max(max(v.co[a] for v in f.verts) - min(v.co[a] for v in f.verts) for a in range(3)) > .070]; bmesh.ops.delete(bm, geom=big_, context="FACES_ONLY"); nf = [f for f in nf if f.is_valid]   # 다발 사이에 뚫린 작은 구멍을 막는다
for f_ in nf:
    f_.smooth = True
    for lp in f_.loops: lp[ul].uv = (4.5 / SZ, 4.5 / SZ)
bmesh.ops.triangulate(bm, faces=nf); bm.to_mesh(low.data); bm.free(); say("막은 구멍", len(nf)); Q = world(low)
if "core" in H:   # 묶은 머리 속을 채운다. 다발 틈으로 빈 속이 검게 비치지 않게
    co_ = bpy.data.objects.new("core", low.data.copy()); bpy.context.scene.collection.objects.link(co_); k0 = np.array(H["core"]); inb = lambda p, g: ((p > k0[0] - g) & (p < k0[1] + g)).all(1); LB = BVHTree.FromPolygons(Q.tolist(), tris(low).tolist()); drop(co_, ~inb(Q - [ex, 0, ez], .025)); m = co_.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = .007; only(co_); bpy.ops.object.modifier_apply(modifier="r"); m = co_.modifiers.new("s", "SMOOTH"); m.iterations = 12; m.factor = .5; bpy.ops.object.modifier_apply(modifier="s"); m = co_.modifiers.new("p", "DISPLACE"); m.strength = -.0025; m.mid_level = 0; bpy.ops.object.modifier_apply(modifier="p"); m = co_.modifiers.new("d", "DECIMATE"); m.ratio = min(1., 9000 / max(1, len(co_.data.polygons))); bpy.ops.object.modifier_apply(modifier="d")
    cq = world(co_)   # 밖으로 비어져 나온 점은 속으로 넣고, 필요한 자리만 남긴다
    for i in range(len(cq)):
        h = LB.find_nearest(V(cq[i])); g_ = float((V(cq[i]) - h[0]).dot(h[1])); g_ > -.0015 and cq.__setitem__(i, cq[i] - np.array(h[1]) * (g_ + .0015))
    put(co_, cq); drop(co_, ~inb(cq - [ex, 0, ez], .0))
    while co_.data.uv_layers: co_.data.uv_layers.remove(co_.data.uv_layers[0])
    co_.data.uv_layers.new(name=low.data.uv_layers[0].name).data.foreach_set("uv", np.full(len(co_.data.loops) * 2, 4.5 / SZ, "f4")); co_.data.materials.clear(); co_.data.materials.append(low.data.materials[0]); co_.data.polygons.foreach_set("use_smooth", [True] * len(co_.data.polygons)); say("속 면", len(co_.data.polygons)); only(low, co_); bpy.ops.object.join(); Q = world(low)
if "cover" in H:   # 뒤에서 보이는 실틈 위로 가는 가닥을 덮는다: [왼오른 자리들, 위, 아래(눈에서)]
    ys_, zt, zb = H["cover"]; LB = BVHTree.FromPolygons(Q.tolist(), tris(low).tolist()); vs, fs = [], []; rg = np.random.default_rng(9)
    for y0 in ys_:
        pts = []; b0 = len(vs); wd = rg.uniform(.0022, .0032); ph = rg.uniform(0, 6)
        for t in np.linspace(0, 1, 16):
            y = y0 + .0015 * math.sin(ph + 4 * t) - .004 * t; hs = [LB.ray_cast(V((-.6, y + d, ez + zt + (zb - zt) * t)), V((1, 0, 0)), .7) for d in (-.004, 0, .004)]; xs = [h[0][0] for h in hs if h[0] is not None]
            if xs: pts.append([min(xs), y, ez + zt + (zb - zt) * t])
        pts = np.array(pts); n_p = len(pts)
        for _ in range(6): pts[1:-1, 0] = pts[1:-1, 0] * .5 + (pts[:-2, 0] + pts[2:, 0]) * .25
        for q, t in zip(pts, np.linspace(0, 1, n_p)): w_ = wd * math.sin(math.pi * min(1, .12 + t * .88)) ** .5 + .0002; lift = .0008 * math.sin(math.pi * t) - .0025 * (1 - math.sin(math.pi * t)) ** 3; vs += [q + [.0012, w_, 0], q + [-.0014 - lift, 0, 0], q + [.0012, -w_, 0]]
        fs += [(b0 + 3 * a + k, b0 + 3 * a + k + 1, b0 + 3 * a + k + 4, b0 + 3 * a + k + 3) for a in range(n_p - 1) for k in (0, 1)]
    wm = bpy.data.meshes.new("cover"); wm.from_pydata([tuple(map(float, v)) for v in vs], [], fs); wm.uv_layers.new(name=low.data.uv_layers[0].name).data.foreach_set("uv", np.full(len(wm.loops) * 2, 4.5 / SZ, "f4")); wm.materials.append(low.data.materials[0]); wm.polygons.foreach_set("use_smooth", [True] * len(fs)); wo = bpy.data.objects.new("cover", wm); bpy.context.scene.collection.objects.link(wo); only(low, wo); bpy.ops.object.join(); Q = world(low); say("덮은 가닥 면", len(fs))
lo_, hi_ = H.get("fall", [ez - .22, ez - .10]); wt = step(lo_, hi_, Q[:, 2]); bpy.data.objects.remove(hi)
for kind, (rig, M) in sets.items():
    h = M["Mesh_Head"]; ln = np.empty(len(h.data.loops) * 3, "f4"); h.data.corner_normals.foreach_get("vector", ln); ln = ln.reshape(-1, 3); vi = np.empty(len(h.data.loops), "i4"); h.data.loops.foreach_get("vertex_index", vi); put(h, NP); Mi = np.array(h.matrix_world)[:3, :3]; nn = NN @ Mi; nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9; k_ = soft[vi]; ln = ln * (1 - k_) + nn[vi] * k_; h.data.normals_split_custom_set((ln / (np.linalg.norm(ln, axis=1, keepdims=True) + 1e-9)).tolist()); drop(h, bun); w = bpy.data.objects.new("wig", low.data.copy()); sc.collection.objects.link(w); a, b = w.vertex_groups.new(name="Head"), w.vertex_groups.new(name="UpperChest")
    for i in range(len(Q)): wt[i] > .004 and a.add([i], float(wt[i]), "REPLACE"); wt[i] < .996 and b.add([i], float(1 - wt[i]), "REPLACE")
    w.parent = rig; w.matrix_parent_inverse = rig.matrix_world.inverted(); w.modifiers.new("a", "ARMATURE").object = rig; M["Mesh_Hair"] = w
bpy.data.objects.remove(low); order = [(rig, dict(M)) for rig, M in sets.values()]
for kind, (rig, M) in zip(sets, order):
    for i, o in enumerate(list(bpy.data.objects)): o.name = f"x_{i}"
    rig.name = who
    for n, o in M.items(): o.name = n
    for q in M.values():
        for mm in q.data.materials: mm.name = mm.name.split(".")[0]
    only(rig, *M.values()); bpy.ops.export_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", use_armature_deform_only=False); say("내보냄", kind, [(n, len(o.data.polygons)) for n, o in M.items()])
say("끝")
