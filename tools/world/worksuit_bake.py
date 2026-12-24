"""강화복 원본(p_*.npz)을 게임용 저폴리(lod<단계>/p_*.npz, worksuit_lod.py)에 굽는다. 원본은 부위 하나씩만 올려 메모리를 아낀다.
1) blender -b --python worksuit_bake.py -- 원본폴더 uv 단계        같은 뼈의 판에 완전히 가린 면을 지우고 펼친다 → bake/L<단계>.blend
2) blender -b --python worksuit_bake.py -- 원본폴더 bake 단계 부위,..  → bake/r<단계>_<부위>.npz (구운 칸 번호와 값만). 있는 부위는 건너뛰고, 7분이 넘으면 그만둔다(다시 부르면 잇는다)
3) python worksuit_bake.py 원본폴더 tex 단계                         → bake/Suit_<묶음>_{color,orm,normal,emit}.png (ORM: R 가림, G 거칠기, B 금속)
묶음: 0단계는 Body(몸통·다리)와 Arms(두 팔, 1인칭도 씀) 4096 한 장씩, 1단계 L1 2048, 2단계 L2 1024."""
import sys, os, time, json, math, ctypes; import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True; T0 = time.time()
PARTS = "helmet collar chest core back armL armR belt legL legR".split(); SETS = {0: dict(Body="helmet collar chest core back belt legL legR".split(), Arms=["armL", "armR"]), 1: dict(L1=PARTS), 2: dict(L2=PARTS)}; SIZE = (4096, 2048, 1024); CAGE = (.006, .011, .022); RAY = (.014, .026, .050); KIND = "normal color rough metal ao emit label".split()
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
        a = A["label"][:, :1] / 255.; A["color"] = (A["color"] * (1 - a) + np.array((188, 186, 170)) * a).astype(np.uint8); g = got.reshape(n, n); near = edt(~g, return_distances=False, return_indices=True).astype(np.int32); j = (near[0] * n + near[1]).ravel(); print(st, "채운 몫 %.3f" % got.mean())
        o = np.concatenate([A["ao"], A["rough"], A["metal"]], 1)
        for k, v in (("color", A["color"]), ("orm", o), ("normal", A["normal"]), ("emit", A["emit"])):
            im = Image.fromarray(v[j].reshape(n, n, 3)[::-1]); k == "emit" and (im := im.resize((n // 2, n // 2), Image.BOX)); im.save(f"{out}/bake/Suit_{st}_{k}.png")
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
def bake(out, L, p):
    t0 = time.time(); S = R.reset(8); S.cycles.use_denoising = False; S.cycles.max_bounces = 1; n = SIZE[L]; src = out; d = np.load(f"{out}/p_{p}.npz"); nm = [str(x) for x in d["names"]]
    if "glass" in nm:                                                                         # 등 덮개 유리는 빼고 등을 그대로 굽는다
        src = out + "/bake"; k = d["M"] != nm.index("glass"); r = {q: d[q] for q in d.files}; r["F"], r["M"] = d["F"][k], d["M"][k]; r["tone"] = d["tone"]; np.savez(f"{src}/p_{p}.npz", **r); del r
    d.close(); R.KRP = os.path.join(os.path.dirname(out), "decals_kr.png"); R.load(src, p); src != out and os.remove(f"{src}/p_{p}.npz"); hi = [o for o in bpy.data.objects if o.type == "MESH"]; vm = bpy.data.materials.get("visor")
    if vm: q = N(vm); q.pos = q("NewGeometry"); q.bsdf(Base_Color=rgb(13, 16, 18), Roughness=q.step(q.noise(14, 6), .3, .8, .05, .12), Metallic=0.); vm["done"] = 1
    R.mats()
    with bpy.data.libraries.load(f"{out}/bake/L{L}.blend") as (a, b): b.objects = ["LOW_" + p]
    lo = b.objects[0]; S.collection.objects.link(lo); lm = lo.data.materials[0]; lm.use_nodes = True; x = lm.node_tree.nodes.new("ShaderNodeTexImage"); lm.node_tree.nodes.active = x; lab = [o for o in hi if o.name.endswith("_label")]; body = [o for o in hi if o not in lab]; log(p, "불러옴", round(time.time() - t0), "초", peak())
    B = S.render.bake; B.use_selected_to_active = True; B.cage_extrusion = CAGE[L]; B.max_ray_distance = RAY[L]; B.margin = 0; HM = {m for o in body for m in o.data.materials if m and m.use_nodes}; LM = {m for o in lab for m in o.data.materials if m and m.use_nodes}; res = {}; glow = any(m.name.split(".")[0] in R.GLOW for m in HM)
    for kind, sp in (("normal", 8), ("color", 12), ("rough", 6), ("metal", 4), ("ao", 16), ("emit", 4), ("label", 8)):
        if (kind == "label" and not lab) or (kind == "emit" and not glow): continue
        im = bpy.data.images.new("B", n, n, alpha=True); im.colorspace_settings.name = "sRGB" if kind in ("color", "emit") else "Non-Color"; im.generated_color = (0, 0, 0, 0); im.pixels.foreach_set(np.zeros(n * n * 4, np.float32)); im.update(); x.image = im; S.cycles.samples = sp; sr = lab if kind == "label" else body
        for o in hi: o.hide_render = o not in sr
        kind == "normal" or [tap(m, kind) for m in (LM if kind == "label" else HM)]; pick(sr + [lo], lo); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=False, use_selected_to_active=True, margin=0)
        a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(-1, 4); q = a[:, 3] > .5; bpy.data.images.remove(im)
        if kind == "normal": idx = np.where(q)[0]; bad = np.linalg.norm(a[idx, :3] * 2 - 1, axis=1) < .5; idx = idx[~bad]
        v = a[idx, :3 if kind in ("normal", "color", "emit") else 1]; v[~q[idx]] = 0; res[kind] = np.clip(v * 255 + .5, 0, 255).astype(np.uint8); del a, v; log(p, kind, round(time.time() - t0), "초, 구운 칸", len(idx), "평균", res[kind].mean(0).round(1).tolist())
    np.savez_compressed(f"{out}/bake/r{L}_{p}.npz", idx=idx.astype(np.uint32), **res); log("==", p, "단계", L, "모두", round(time.time() - t0), "초,", peak())
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    if a[1] == "uv": [unwrap(a[0], int(L)) for L in a[2].split(",")]
    else:
        sz = lambda p: os.path.getsize(f"{a[0]}/p_{p}.npz") / 2**30; big = 0.; peak(); g0 = GB[0]; J = [(L, p) for L in map(int, a[2].split(",")) for p in sorted(a[3].split(",") if len(a) > 3 else PARTS, key=sz)]
        for L, p in J:                                                                          # 작은 부품부터. 다음 것이 7GB를 넘을 것 같으면 굽지 않고 멈춘다
            if os.path.exists(f"{a[0]}/bake/r{L}_{p}.npz"): continue
            if time.time() - T0 > 420: log("시간이 되어 그만둔다"); sys.exit()
            guess = g0 + 1.2 + (GB[0] - g0 - 1.2) * sz(p) / big if big else 0
            if guess > 6.8: log("!! 메모리 어림", round(guess, 1), "GB라 멈춘다:", p); sys.exit()
            bake(a[0], L, p); big = max(big, sz(p))
        log("다 됨")
