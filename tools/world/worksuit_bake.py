"""강화복 원본(p_*.npz)을 게임용 저폴리(lod<단계>/p_*.npz, worksuit_lod.py)에 굽는다. 원본은 부위 하나씩만 올려 메모리를 아낀다.
1) blender -b --python worksuit_bake.py -- 원본폴더 uv 단계        같은 뼈의 판에 완전히 가린 면을 지우고 펼친다 → bake/L<단계>.blend
2) blender -b --python worksuit_bake.py -- 원본폴더 bake 단계 부위,..  → bake/r<단계>_<부위>.npz (구운 칸 번호와 값만). 있는 부위는 건너뛰고, 7분이 넘으면 그만둔다(다시 부르면 잇는다)
3) python worksuit_bake.py 원본폴더 tex 단계                         → bake/Suit_<묶음>_{color,orm,normal,emit}.png (ORM: R 가림, G 거칠기, B 금속)
묶음: 0단계는 Body(몸통·다리)와 Arms(두 팔, 1인칭도 씀) 4096 한 장씩, 1단계 L1 2048, 2단계 L2 1024."""
import sys, os, time, json, math, ctypes; import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True; T0 = time.time()
PARTS = "helmet collar chest core back armL armR belt legL legR".split(); SETS = {0: dict(Body="helmet collar chest core back belt legL legR".split(), Arms=["armL", "armR"]), 1: dict(L1=PARTS), 2: dict(L2=PARTS)}; SIZE = (4096, 2048, 1024); CAGE = (.006, .011, .022); RAY = (.014, .026, .050); NEAR = (.0016, .0045, .010); KIND = "normal color rough metal ao emit label".split()
GB = [0.]
def log(*a): print("G", f"{time.time() - T0:4.0f}s", *a, flush=True)
def peak():
    class C(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint32), ("f", ctypes.c_uint32)] + [(k, ctypes.c_size_t) for k in "pw w a b c d page ppage".split()]
    c = C(); c.cb = ctypes.sizeof(c); ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p; ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(c), c.cb); GB[0] = c.ppage / 2**30; return "최대 메모리(GB) 실제 %.2f 커밋 %.2f" % (c.pw / 2**30, c.ppage / 2**30)
# ---------- 3) 합치기(시스템 파이썬) ----------
def tex(out, L):
    from PIL import Image; from scipy.ndimage import distance_transform_edt as edt; from scipy.ndimage import binary_dilation; n = SIZE[L]; Image.MAX_IMAGE_PIXELS = None
    for st, P in SETS[L].items():
        A = {k: np.zeros((n * n, 3 if k in ("normal", "color", "emit") else 1), np.uint8) for k in KIND}; got = np.zeros(n * n, bool); A["normal"][:] = (128, 128, 255); A["rough"][:] = 160; A["ao"][:] = 255
        for p in P:
            d = np.load(f"{out}/bake/r{L}_{p}.npz"); i = d["idx"]; got[i] = True
            for k in KIND:
                if k in d.files: A[k][i] = d[k]
        z = np.where(A["label"][:, 0])[0]; a = A["label"][z] / 255.; A["color"][z] = (A["color"][z] * (1 - a) + np.array((188, 186, 170)) * a).astype(np.uint8); g = got.reshape(n, n); del A["label"]; near = edt(~g, return_distances=False, return_indices=True).astype(np.int32); j = (near[0] * n + near[1]).ravel(); print(st, "채운 몫 %.3f" % got.mean())
        o = np.concatenate([A["ao"], A["rough"], A["metal"]], 1)
        for k, v in (("color", A["color"]), ("orm", o), ("normal", A["normal"]), ("emit", A["emit"])):
            im = Image.fromarray(v[j].reshape(n, n, 3)[::-1]); k == "emit" and (im := im.resize((n // 2, n // 2), Image.BOX)); im.save(f"{out}/bake/Suit_{st}_{k}.png", compress_level=4)
if __name__ == "__main__" and "--" not in sys.argv: tex(sys.argv[1], int(sys.argv[3])); sys.exit()
import bpy; from mathutils import Vector as V; from mathutils.bvhtree import BVHTree; import worksuit_render as R; from worksuit_render import N, rgb
def pick(O, act=None):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in O]; bpy.context.view_layer.objects.active = act or O[0]
# ---------- 1) 펼치기 ----------
def buried(V_, F, bone):
    """같은 뼈에 붙은 조각끼리만 보아, 어느 쪽으로도 빠져나갈 수 없는 면."""
    g = (1 + 5 ** .5) / 2; k = np.arange(56) + .5; ph = np.arccos(1 - 2 * k / 56); th = 2 * np.pi * k / g; D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1); bad = np.zeros(len(F), bool); P = V_[F]; nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
    for b in np.unique(bone):
        if b < 0: continue
        J = np.where(bone == b)[0]; t = BVHTree.FromPolygons(V_.tolist(), F[J].tolist())
        for j in J:
            d = D[D @ nn[j] > .08]; hid = True
            for w in ((1 / 3, 1 / 3, 1 / 3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.1, .45, .45), (.45, .1, .45)):
                q = V(np.array(w) @ P[j] + nn[j] * 4e-4)
                if any(t.ray_cast(q, V(x), 1.2)[0] is None for x in d): hid = False; break
            bad[j] = hid
    return bad
def shrink(O, k=.42, few=.10):
    """판 안쪽처럼 거의 안 보이는 조각(25cm 안에서 빛이 드는 방향이 10% 아래)은 텍스처 자리를 줄인다."""
    n = 0; Vs, Fs = [], []
    for o in O: v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); f = np.empty(len(o.data.polygons) * 3, np.int32); o.data.polygons.foreach_get("vertices", f); Vs.append(v.reshape(-1, 3)); Fs.append(f.reshape(-1, 3) + n); n += len(Vs[-1])
    t = BVHTree.FromPolygons(np.concatenate(Vs).tolist(), np.concatenate(Fs).tolist()); q = np.arange(48) + .5; ph = np.arccos(1 - 2 * q / 48); th = np.pi * (1 + 5 ** .5) * q; D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1); n = 0; small = tot = 0
    for o, v, F in zip(O, Vs, Fs):
        F = F - n; n += len(v); P = v[F]; c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(c, axis=1) + 1e-12; nn = c / a[:, None]; op = np.empty(len(F))
        for j in range(len(F)): d = D[D @ nn[j] > .05]; p = V(P[j].mean(0) + nn[j] * 5e-4); op[j] = np.mean([t.ray_cast(p, V(x), .25)[0] is None for x in d])
        uv = np.empty(len(F) * 6, np.float32); L_ = o.data.uv_layers[0].data; L_.foreach_get("uv", uv); uv = uv.reshape(-1, 2); _, g = np.unique(np.c_[F.ravel(), np.round(uv * 1e5)].astype(np.int64), axis=0, return_inverse=True); g = g.reshape(-1, 3); lab = np.arange(g.max() + 1)
        while True:
            m = lab[g].min(1); l2 = lab.copy(); [np.minimum.at(l2, g[:, i], m) for i in range(3)]; l2 = l2[l2]
            if (l2 == lab).all(): break
            lab = l2
        i = np.unique(lab[g[:, 0]], return_inverse=True)[1]; w_ = np.bincount(i, a); o_ = np.bincount(i, a * op) / w_; lo = o_ < few; tot += w_.sum(); small += w_[lo].sum(); I = np.repeat(i, 3); c = np.stack([np.bincount(I, uv[:, j]) / np.bincount(I) for j in (0, 1)], 1); z = lo[I]; uv[z] = c[I[z]] + (uv[z] - c[I[z]]) * k; L_.foreach_set("uv", uv.ravel())
    log("작게 넣은 넓이 몫", round(float(small / tot), 2))
def unwrap(out, L):
    R.reset(1); os.makedirs(out + "/bake", exist_ok=True); mat = {}; tot = cut = 0
    for st, P in SETS[L].items():
        m = bpy.data.materials.new("Suit_" + st); O = []
        for p in P:
            d = np.load(f"{out}/lod{L}/p_{p}.npz"); F, v = d["F"][:, :3], d["V"]; B, W = d["B"], d["W"]; b0 = B[np.arange(len(v)), (W > .5).astype(int)]; rigid = (W[F] < .01).all(1) & (B[F][:, :, 0] == B[F][:, :1, 0]).all(1); bad = buried(v, F, np.where(rigid, b0[F[:, 0]], -1)); cut += bad.sum(); F = F[~bad]; u, q = np.unique(F, return_inverse=True); F = q.reshape(-1, 3); tot += len(F)
            me = bpy.data.meshes.new(p); me.from_pydata(v[u].tolist(), [], F.tolist()); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(F)); me.set_sharp_from_angle(angle=math.radians(44)); o = bpy.data.objects.new("LOW_" + p, me); bpy.context.scene.collection.objects.link(o); o["bones"] = json.dumps([str(x) for x in d["bones"]]); O.append(o)
            for k, x, ty in (("b0", B[u, 0], "INT"), ("b1", B[u, 1], "INT"), ("w1", W[u], "FLOAT")): me.attributes.new(k, ty, "POINT").data.foreach_set("value", x.astype(np.int32 if ty == "INT" else np.float32))
            log(p, len(F), "가려서 지운 면", int(bad.sum()))
        pick(O); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(64), island_margin=1.5 / SIZE[L]); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT"); shrink(O); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, scale=True, shape_method="CONCAVE", margin_method="FRACTION", margin=1.5 / SIZE[L]); bpy.ops.object.mode_set(mode="OBJECT"); a = s = 0
        for o in O:
            uv = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers[0].data.foreach_get("uv", uv); q = uv.reshape(-1, 3, 2); a += np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])).sum() / 2; s += sum(f.area for f in o.data.polygons)
        log(st, "쓴 넓이", round(float(a), 3), "겉넓이", round(s, 2), "m², 1mm에", round(math.sqrt(a / s) * SIZE[L] / 1000, 2), "칸")
    c = bpy.context.scene.camera; c and bpy.data.objects.remove(c); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/bake/L{L}.blend", compress=True); log("단계", L, "삼각형", tot, "지운 면", int(cut), peak())
# ---------- 2) 굽기 ----------
def tap(m, kind):
    """재질의 한 값만 빛으로 내보내게 잇는다."""
    t = m.node_tree; b = [n for n in t.nodes if n.type == "BSDF_PRINCIPLED"]; o = [n for n in t.nodes if n.type == "OUTPUT_MATERIAL"][0]; e = t.nodes.get("TAP") or t.nodes.new("ShaderNodeEmission"); e.name = "TAP"; c = e.inputs[0]; [t.links.remove(l) for l in list(c.links)]; c.default_value = (0, 0, 0, 1); k = m.name.split(".")[0]
    if kind == "ao": a = t.nodes.new("ShaderNodeAmbientOcclusion"); a.samples = 12; a.only_local = True; a.inputs["Distance"].default_value = .06; t.links.new(a.outputs["AO"], c)
    elif kind == "emit":
        if k in R.GLOW: q = min(1., (R.GLOW[k][1] / 7) ** .5); c.default_value = (*[x * q for x in R.lin(R.GLOW[k][0])], 1)
    elif kind == "label":
        mx = [n for n in t.nodes if n.type == "MIX_SHADER"]; k.startswith("label") and t.links.new(mx[0].inputs[0].links[0].from_socket, c)
    elif b:
        i = b[0].inputs[dict(color="Base Color", rough="Roughness", metal="Metallic")[kind]]
        if i.links: t.links.new(i.links[0].from_socket, c)
        else: v = i.default_value; c.default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    t.links.new(e.outputs[0], o.inputs[0])
def cut(out, p):
    """원본을 긴 쪽으로 띠를 나눈다(50만 점마다 하나). 띠마다 둘레 6.5cm까지만 올려 메모리를 아낀다. → [(시작, 끝)], 축"""
    d = np.load(f"{out}/p_{p}.npz"); X = d["V"][::7]; ax = int(np.ptp(X, axis=0).argmax()); m = max(1, int(np.ceil(len(d["V"]) / 5e5))); q = np.quantile(X[:, ax], np.linspace(0, 1, m + 1)); q[0], q[-1] = -9, 9; return list(zip(q[:-1], q[1:])), ax
def tap0(m, kind):
    """0단계 텍스처를 붙인 재질에서 한 값만 내보낸다."""
    t = m.node_tree; e = t.nodes["TAP"]; i = {"color": t.nodes["color"].outputs[0], "emit": t.nodes["emit"].outputs[0], "ao": t.nodes["SEP"].outputs[0], "rough": t.nodes["SEP"].outputs[1], "metal": t.nodes["SEP"].outputs[2]}[kind]; t.links.new(i, e.inputs[0]); t.links.new(e.outputs[0], t.nodes["OUT"].inputs[0])
def from0(out, p):
    """1·2단계는 고밀도 원본 대신 다 구운 0단계(모양과 텍스처)를 옮겨 굽는다."""
    with bpy.data.libraries.load(f"{out}/bake/L0.blend") as (a, b): b.objects = ["LOW_" + p]
    o = b.objects[0]; o.name = "SRC_" + p; bpy.context.scene.collection.objects.link(o); st = [k for k, P in SETS[0].items() if p in P][0]; m = bpy.data.materials.new("SRC"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = lambda ty, name: (lambda x: (setattr(x, "name", name), x)[1])(t.nodes.new(ty)); ou, em, bs, nm, se = n("ShaderNodeOutputMaterial", "OUT"), n("ShaderNodeEmission", "TAP"), n("ShaderNodeBsdfPrincipled", "BS"), n("ShaderNodeNormalMap", "NM"), n("ShaderNodeSeparateColor", "SEP")
    for k in ("color", "orm", "normal", "emit"): x = n("ShaderNodeTexImage", k); x.image = bpy.data.images.load(f"{out}/bake/Suit_{st}_{k}.png"); x.image.colorspace_settings.name = "sRGB" if k in ("color", "emit") else "Non-Color"
    t.links.new(t.nodes["orm"].outputs[0], se.inputs[0]); t.links.new(t.nodes["normal"].outputs[0], nm.inputs["Color"]); t.links.new(nm.outputs[0], bs.inputs["Normal"]); t.links.new(bs.outputs[0], ou.inputs[0]); o.data.materials.clear(); o.data.materials.append(m); return [o]
def lapped(out, L, p, co, fv, uv, on_, n):
    """겹친 판 아래 칸: 겉으로 나간 광선이 껍질 두께 안에서 남의 안쪽 면을 먼저 만나는 곳. 굽히면 드러나므로 가까운 껍질로 따로 굽는다. → 면, 칸 가리개"""
    d = np.load(f"{out}/lod{L}/p_{p}.npz"); t = BVHTree.FromPolygons(d["V"].tolist(), d["F"][:, :3].tolist()); far = CAGE[L] + .002; P = co[fv.reshape(-1, 3)]; Q = uv.reshape(-1, 3, 2) * n; nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12; mask = np.zeros((n, n), bool); T_ = np.zeros(len(P), bool)
    def hit(q, w): h = t.ray_cast(V(q + w * 3e-4), V(w), far); return h[0] is not None and h[1].dot(V(w)) < -.05
    st = 2 if L == 0 else 1
    for f in np.where(on_)[0]:
        a, b, c = Q[f]; D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(D) < 1e-9: continue
        g = np.array([(1 / 3, 1 / 3, 1 / 3)] + [(i / 8, j / 8, 1 - (i + j) / 8) for i in range(9) for j in range(9 - i)]); g = g * .97 + .01
        if not any(hit(w @ P[f], nn[f]) for w in g): continue
        x0, y0 = np.maximum(np.floor(Q[f].min(0)) - 2, 0).astype(int) // st * st; x1, y1 = np.minimum(np.ceil(Q[f].max(0)) + 2, n).astype(int); X, Y = np.meshgrid(np.arange(x0, x1, st), np.arange(y0, y1, st)); X, Y = X.ravel(), Y.ravel(); x, y = X + st / 2 - a[0], Y + st / 2 - a[1]; v = (x * (c[1] - a[1]) - y * (c[0] - a[0])) / D; w = (y * (b[0] - a[0]) - x * (b[1] - a[1])) / D; m = 2. / np.sqrt(abs(D)); k = (v > -m) & (w > -m) & (v + w < 1 + m); X, Y = X[k], Y[k]; W = np.clip(np.stack([1 - v[k] - w[k], v[k], w[k]], 1), 0, 1); W /= W.sum(1, keepdims=True); T_[f] = True
        for px, py, q in zip(X, Y, W @ P[f]):
            if hit(q, nn[f]): mask[py:py + st, px:px + st] = True
    return T_, mask.ravel()
def bake(out, L, p):
    t0 = time.time(); B, ax = ([(-9, 9)], 0) if L else cut(out, p); A_ = [bake1(out, L, p, b, ax) for b in B]; A_ = [a for a in A_ if a]; ks = [k for k in KIND if any(k in r for _, r in A_)]; idx = np.concatenate([i for i, _ in A_]); res = {k: np.concatenate([r.get(k, np.zeros((len(i), 3 if k in ("normal", "color", "emit") else 1), np.uint8)) for i, r in A_]) for k in ks}
    np.savez_compressed(f"{out}/bake/_r.npz", idx=idx.astype(np.uint32), **res); os.replace(f"{out}/bake/_r.npz", f"{out}/bake/r{L}_{p}.npz"); log("==", p, "단계", L, "띠", len(B), "모두", round(time.time() - t0), "초,", peak())
def bake1(out, L, p, band, ax):
    t0 = time.time(); S = R.reset(8); S.cycles.use_denoising = False; S.cycles.max_bounces = 1; n = SIZE[L]; src = out + "/bake"
    if L: hi = from0(out, p)
    else:
        d = np.load(f"{out}/p_{p}.npz"); nm = [str(x) for x in d["names"]]; v, F, M, kd = d["V"], d["F"], d["M"], d["kind"]; k = np.ones(len(F), bool)
        if "glass" in nm: k &= M != nm.index("glass")                                              # 등 덮개 유리는 빼고 등을 그대로 굽는다
        z = v[:, ax][F]; k &= (z.max(1) > band[0] - .065) & (z.min(1) < band[1] + .065); F, M = F[k], M[k]; u = np.zeros(len(v), bool); u[F.ravel()] = True; to = np.cumsum(u) - 1; vo = np.r_[0, np.cumsum(kd[:, 0])]; cu = np.r_[0, np.cumsum(u)]; k2 = kd.copy(); k2[:, 0] = cu[vo[1:]] - cu[vo[:-1]]
        np.savez(f"{src}/p_{p}.npz", V=v[u], F=to[F].astype(np.int32), M=M, N=d["N"][u], C=d["C"][u], tone=d["tone"][u], names=d["names"], kind=k2, rr=d["rr"][u] if "rr" in d.files else np.zeros(u.sum(), np.float32)); del v, F, M, z, k, u, to
        d.close(); R.KRP = os.path.join(os.path.dirname(out), "decals_kr.png"); R.load(src, p); os.remove(f"{src}/p_{p}.npz"); hi = [o for o in bpy.data.objects if o.type == "MESH"]; vm = bpy.data.materials.get("visor")
        if vm: q = N(vm); q.pos = q("NewGeometry"); q.bsdf(Base_Color=rgb(13, 16, 18), Roughness=q.step(q.noise(14, 6), .3, .8, .05, .12), Metallic=0.); vm["done"] = 1
        R.mats()
    with bpy.data.libraries.load(f"{out}/bake/L{L}.blend") as (a, b): b.objects = ["LOW_" + p]
    lo = b.objects[0]; S.collection.objects.link(lo); lm = lo.data.materials[0]; lm.use_nodes = True; x = lm.node_tree.nodes.new("ShaderNodeTexImage"); lm.node_tree.nodes.active = x; lab = [o for o in hi if o.name.endswith("_label")]; body = [o for o in hi if o not in lab]; log(p, "불러옴", round(time.time() - t0), "초", peak())
    B = S.render.bake; B.use_selected_to_active = True; B.cage_extrusion = CAGE[L]; B.max_ray_distance = RAY[L]; B.margin = 0; HM = {m for o in body for m in o.data.materials if m and m.use_nodes}; LM = {m for o in lab for m in o.data.materials if m and m.use_nodes}; res = {}; glow = L > 0 or any(m.name.split(".")[0] in R.GLOW for m in HM)
    c = min(n, 2048); q = n // c; ul = lo.data.uv_layers[0].data; uv = np.empty(len(ul) * 2, np.float32); ul.foreach_get("uv", uv); uv = uv.reshape(-1, 2); co = np.empty(len(lo.data.vertices) * 3, np.float32); lo.data.vertices.foreach_get("co", co); fv = np.empty(len(ul), np.int32); lo.data.loops.foreach_get("vertex_index", fv); c_ = co.reshape(-1, 3)[fv, ax].reshape(-1, 3).mean(1); uv[np.repeat((c_ < band[0]) | (c_ >= band[1]), 3)] -= 9.; tl = [(i, j) for j in range(q) for i in range(q) if ((np.floor(uv * q) == (i, j)).all(1)).any()]; ID = {}
    if not tl: return None
    t1 = time.time(); lt, lm_ = lapped(out, L, p, co.reshape(-1, 3), fv, uv, uv.reshape(-1, 3, 2)[:, 0, 0] > -1, n); u2 = uv.copy(); u2[np.repeat(~lt, 3)] = -9.; tl = [(0, *t) for t in tl] + [(1, i, j) for j in range(q) for i in range(q) if ((np.floor(u2 * q) == (i, j)).all(1)).any()]; UV = (uv, u2); log(p, "겹친 판 아래: 면", int(lt.sum()), "칸", int(lm_.sum()), round(time.time() - t1), "초", peak())
          # 2048 칸씩 나눠 구워 메모리를 1/4로 줄인다
    for kind, sp in (("normal", 8), ("color", 12), ("rough", 6), ("metal", 4), ("ao", 16), ("emit", 4), ("label", 8)):
        if (kind == "label" and not lab) or (kind == "emit" and not glow): continue
        S.cycles.samples = sp; sr = lab if kind == "label" else body; got = []
        for o in hi: o.hide_render = o not in sr
        kind == "normal" or [(tap0 if L else tap)(m, kind) for m in (LM if kind == "label" else HM)]; pick(sr + [lo], lo)
        for z, i, j in tl:
            B.cage_extrusion = NEAR[L] if z else CAGE[L]; B.max_ray_distance = RAY[L] - CAGE[L] + B.cage_extrusion; ul.foreach_set("uv", (UV[z] * q - (i, j)).astype(np.float32).ravel()); lo.data.update(); im = bpy.data.images.new("B", c, c, alpha=True); im.colorspace_settings.name = "sRGB" if kind in ("color", "emit") else "Non-Color"; im.pixels.foreach_set(np.zeros(c * c * 4, np.float32)); im.update(); x.image = im; bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=False, use_selected_to_active=True, margin=0)
            a = np.empty(c * c * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(-1, 4); ok = a[:, 3] > .5; x.image = None; bpy.data.images.remove(im)
            if kind == "normal": k = np.where(ok)[0]; k = k[np.linalg.norm(a[k, :3] * 2 - 1, axis=1) > .5]; ID[z, i, j] = k[lm_[(k // c + j * c) * n + k % c + i * c] == bool(z)]
            k = ID[z, i, j]; v = a[k, :3 if kind in ("normal", "color", "emit") else 1]; v[~ok[k]] = 0; v = np.maximum(v, .6) if z and kind == "ao" else v; got.append(np.clip(v * 255 + .5, 0, 255).astype(np.uint8))
        res[kind] = np.concatenate(got); log(p, kind, round(time.time() - t0), "초, 구운 칸", len(res[kind]), "평균", res[kind].mean(0).round(1).tolist())
    idx = np.concatenate([(k // c + j * c) * n + k % c + i * c for (z, i, j), k in ((t, ID[t]) for t in tl)])
    log(p, "띠", np.round(band, 2).tolist(), peak()); return idx, res
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    if a[1] == "uv": [unwrap(a[0], int(L)) for L in a[2].split(",")]
    else:
        sz = lambda p: os.path.getsize(f"{a[0]}/p_{p}.npz") / 2**30; big = 0.; peak(); g0 = GB[0]; J = [(L, p) for L in map(int, a[2].split(",")) for p in sorted(a[3].split(",") if len(a) > 3 else PARTS, key=sz)]
        for L, p in J:                                                                          # 작은 부품부터. 다음 것이 7GB를 넘을 것 같으면 굽지 않고 멈춘다
            if os.path.exists(f"{a[0]}/bake/r{L}_{p}.npz"): continue
            if time.time() - T0 > 420: log("시간이 되어 그만둔다"); sys.exit()
            if GB[0] > 6.9: log("!! 메모리", round(GB[0], 1), "GB라 멈춘다:", p); sys.exit()
            bake(a[0], L, p); big = max(big, sz(p))
        log("다 됨")
