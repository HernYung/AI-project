"""추락 현장(LVL-0008)의 물건을 만들고, 높이 지도와 지금 배를 올려 확인 그림을 낸다. 크레딧을 쓰지 않는다. 화면 색은 Unity와 같은 AgX다.
사용: blender -b --factory-startup --python crash_site.py -- 지역폴더(make_region.py 출력) 출력폴더 [그림이름,…|all] [너비=1280] [export]
물건: Crash_PlateA~D(배 외판을 실제 선체 메시에서 뜯어 휘고 찢은 것, 배 재질 그대로), Crash_SplitA~D(두 쪽 난 바위), 그리고 땅에 맞춰 만드는 것(Crash_Glass 녹은 모래, Crash_Cable 끊긴 전선).
export를 주면 crash_site.fbx로 내보낸다(원점 = 땅에 닿는 가운데, 땅에 맞춘 것은 불시착 자리 base가 원점). 확정 전에는 쓰지 않는다.
좌표: Blender X = 동쪽 - base, Y = 북쪽 - base, Z = 높이 - 배 가운데 땅. 자리표 site.json의 회전은 Unity 쿼터니언."""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion, noise as mn

a = sys.argv[sys.argv.index("--") + 1:]; REG, OUT = a[:2]; ONLY = a[2] if len(a) > 2 else "all"; WID = int(a[3]) if len(a) > 3 else 1280; EXPORT = "export" in a; os.makedirs(OUT, exist_ok=True); T0 = time.time()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W = ROOT + "/game/Assets/World"; P = W + "/Props"; GEAR = P + "/gear"
def log(*x): print("G [%.0fs]" % (time.time() - T0), *x, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene; rnd = np.random.default_rng(5)
info = json.load(open(REG + "/region.json")); SITE = json.load(open(REG + "/site.json", encoding="utf-8")) if os.path.exists(REG + "/site.json") else dict(items=[], fx=[], slots=[])
M, SIZE = info["heightRes"], info["size"]; H = np.fromfile(REG + "/height.r16", "<u2").reshape(M, M).astype(np.float32) / 65535 * info["hmax"]; S = {s["name"]: (s["x"], s["z"]) for s in info["sites"]}
B = np.array(S["base"]); CD = np.array(info["crash"]); RT = np.array([CD[1], -CD[0]]); CRASH = "belly" in info
def hgt(x, z):
    x, z = np.clip(x, 0, SIZE - 1.01), np.clip(z, 0, SIZE - 1.01); i, j = np.floor(x).astype(int), np.floor(z).astype(int); f, g = x - i, z - j
    return (H[j, i] * (1 - f) + H[j, i + 1] * f) * (1 - g) + (H[j + 1, i] * (1 - f) + H[j + 1, i + 1] * f) * g
Z0 = float(hgt(*B)) if not CRASH else info["belly"] + 2.7
def world(u, v, up=0, ground=True): p = B + CD * u + RT * v; return Vector((p[0] - B[0], p[1] - B[1], (float(hgt(*p)) - Z0 if ground else 0) + up))

# ---------- 재질 ----------
HAZE = (.74 ** 2.2, .68 ** 2.2, .60 ** 2.2)
def image(path, cs="sRGB", size=1024):
    im = bpy.data.images.load(path, check_existing=True); im.colorspace_settings.name = cs
    if max(im.size) > size: im.scale(size, max(1, int(size * im.size[1] / im.size[0])))
    return im
def haze(nt, sh, density=.00055):
    """Unity 안개(ExponentialSquared)와 같은 먼 곳 흐림"""
    N, L = nt.nodes.new, nt.links.new; cam = N("ShaderNodeCameraData"); m = N("ShaderNodeMath"); m.operation = "MULTIPLY"; m.inputs[1].default_value = density; L(cam.outputs["View Distance"], m.inputs[0]); sq = N("ShaderNodeMath"); sq.operation = "MULTIPLY"; L(m.outputs[0], sq.inputs[0]); L(m.outputs[0], sq.inputs[1])
    ex = N("ShaderNodeMath"); ex.operation = "POWER"; ex.inputs[0].default_value = math.exp(-1); L(sq.outputs[0], ex.inputs[1]); e = N("ShaderNodeEmission"); e.inputs[0].default_value = (*HAZE, 1); e.inputs[1].default_value = 1.35; mx = N("ShaderNodeMixShader"); L(ex.outputs[0], mx.inputs[0]); L(e.outputs[0], mx.inputs[1]); L(sh, mx.inputs[2]); L(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
MAT = {}
def pbr(name, color=None, normal=None, mask=None, tint=(1, 1, 1), rough=.85, metal=0, alpha=False, size=1024):
    """mask: Unity 방식(R 금속성, G 가림, A 매끈함)"""
    if name in MAT: return MAT[name]
    m = MAT[name] = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if color:
        t = N("ShaderNodeTexImage"); t.image = image(color, "sRGB", size); mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1; mx.inputs[7].default_value = (*tint, 1); L(t.outputs[0], mx.inputs[6]); L(mx.outputs[2], b.inputs["Base Color"])
        if alpha: L(t.outputs[1], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    else: b.inputs["Base Color"].default_value = (*tint, 1)
    if normal: t = N("ShaderNodeTexImage"); t.image = image(normal, "Non-Color", size); n = N("ShaderNodeNormalMap"); L(t.outputs[0], n.inputs["Color"]); L(n.outputs[0], b.inputs["Normal"])
    if mask: t = N("ShaderNodeTexImage"); t.image = image(mask, "Non-Color", size); s = N("ShaderNodeSeparateColor"); L(t.outputs[0], s.inputs[0]); L(s.outputs[0], b.inputs["Metallic"]); r = N("ShaderNodeMath"); r.operation = "SUBTRACT"; r.inputs[0].default_value = 1; L(t.outputs[1], r.inputs[1]); L(r.outputs[0], b.inputs["Roughness"])
    haze(nt, b.outputs[0]); return m
def pset(folder, n, **k): e = lambda s: next((f"{folder}/{n}_{s}.{x}" for x in ("jpg", "png") if os.path.exists(f"{folder}/{n}_{s}.{x}")), None); return pbr("M_" + n, e("color"), e("normal"), e("mask"), **k)
def ship_mat(n): return pset(P + "/ship", n, size=2048 if n in ("bow", "mid", "stern") else 1024)

# ---------- 땅: Unity 지형과 같은 1m 격자, 같은 바닥 재질 여덟 ----------
LAYERS = ["Ground109", "Ground080", "Rock061", "Snow006", "Gravel022", "Ground048", "Ground110", "Ground037"]; TILE = [4, 5, 11, 6, 3, 5, 3, 3.5]
TINT = [(.98, .90, .82), (.80, .74, .67), (1, .93, .87), (1, 1, 1), (.82, .76, .68), (1, .42, .48), (.42, .37, .34), (.70, .68, .52)]
def ground_mat():
    sp = np.fromfile(REG + "/splat.bin", "u1").reshape(1024, 1024, 8).astype(np.float32) / 255; m = bpy.data.materials.new("Ground"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .92; b.inputs["Specular IOR Level"].default_value = .25
    geo = N("ShaderNodeNewGeometry"); add = N("ShaderNodeVectorMath"); add.operation = "ADD"; add.inputs[1].default_value = (B[0], B[1], 0); L(geo.outputs["Position"], add.inputs[0]); wsum = []
    for k in range(2):
        px = np.ones((1024, 1024, 4), np.float32); px[..., :3] = sp[..., k * 4:k * 4 + 3]; px[..., 3] = 1; im = bpy.data.images.new(f"splat{k}", 1024, 1024, float_buffer=False); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_set(px.ravel()); im.update(); im.pack()
        mp = N("ShaderNodeVectorMath"); mp.operation = "SCALE"; mp.inputs[3].default_value = 1 / SIZE; L(add.outputs[0], mp.inputs[0]); t = N("ShaderNodeTexImage"); t.image = im; t.extension = "EXTEND"; L(mp.outputs[0], t.inputs[0]); s = N("ShaderNodeSeparateColor"); L(t.outputs[0], s.inputs[0]); wsum += [s.outputs[0], s.outputs[1], s.outputs[2], None]
    c0 = n0 = None                                                                      # 무게를 곱해 더한다(3 눈은 현장에 없어 뺀다. 7 풀은 넷째 채널이라 0번에 묻힌다)
    for i in (0, 1, 2, 4, 5, 6):
        sc = N("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs[3].default_value = 1 / TILE[i]; L(add.outputs[0], sc.inputs[0]); t = N("ShaderNodeTexImage"); t.image = image(f"{W}/Ground/{LAYERS[i]}_color.jpg"); L(sc.outputs[0], t.inputs[0])
        q = N("ShaderNodeVectorMath"); q.operation = "MULTIPLY"; q.inputs[1].default_value = TINT[i]; L(t.outputs[0], q.inputs[0]); r = N("ShaderNodeVectorMath"); r.operation = "SCALE"; L(q.outputs[0], r.inputs[0]); L(wsum[i], r.inputs[3])
        if c0 is None: c0 = r.outputs[0]
        else: d = N("ShaderNodeVectorMath"); L(c0, d.inputs[0]); L(r.outputs[0], d.inputs[1]); c0 = d.outputs[0]
        if i in (0, 1, 2, 4, 6):
            t = N("ShaderNodeTexImage"); t.image = image(f"{W}/Ground/{LAYERS[i]}_normal.jpg", "Non-Color"); L(sc.outputs[0], t.inputs[0]); r = N("ShaderNodeVectorMath"); r.operation = "SCALE"; L(t.outputs[0], r.inputs[0]); L(wsum[i], r.inputs[3])
            if n0 is None: n0 = r.outputs[0]
            else: d = N("ShaderNodeVectorMath"); L(n0, d.inputs[0]); L(r.outputs[0], d.inputs[1]); n0 = d.outputs[0]
    L(c0, b.inputs["Base Color"]); nm = N("ShaderNodeNormalMap"); nm.inputs[0].default_value = 1.1; nm.uv_map = "UV"; L(n0, nm.inputs["Color"]); L(nm.outputs[0], b.inputs["Normal"]); haze(nt, b.outputs[0]); return m
def grid_mesh(name, x0, x1, y0, y1, st, mat, hole=None):
    xs, ys = np.arange(x0, x1 + .1, st), np.arange(y0, y1 + .1, st); X, Y = np.meshgrid(xs, ys); Z = hgt(X, Y) - Z0; n, m_ = len(ys), len(xs); co = np.stack([X - B[0], Y - B[1], Z], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange((n - 1) * m_).reshape(n - 1, m_)[:, :-1]
    if hole: cx, cy = (X[:-1, :-1] + st / 2), (Y[:-1, :-1] + st / 2); i = i[~((cx > hole[0]) & (cx < hole[1]) & (cy > hole[2]) & (cy < hole[3]))]
    i = i.ravel(); f = np.stack([i, i + 1, i + m_ + 1, i + m_], 1); me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set("co", co.ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32)); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); uv = me.uv_layers.new(name="UV"); uv.data.foreach_set("uv", (co[f.ravel(), :2] / 10).astype(np.float32).ravel()); me.update(); me.materials.append(mat); o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); return o

# ---------- 물건 불러오기 ----------
def fbx(path):
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path); return [o for o in bpy.data.objects if o not in before]
LIB = {}
def library(path, mat=None, pick=None):
    """FBX의 물체마다 (제자리 기준) 메시를 뽑아 둔다"""
    new = fbx(path); bpy.context.view_layer.update()
    for o in new:
        if o.type != "MESH" or (pick and not pick(o.name)): continue
        me = o.data; R = o.matrix_world.to_3x3().to_4x4(); me.transform(R); base = o.name.split(".")[0].removeprefix("M_")
        if mat: [me.materials.clear(), me.materials.append(mat)] if not callable(mat) else [me.materials.__setitem__(i, mat(m.name)) for i, m in enumerate(list(me.materials)) if m]
        LIB[base] = me
    for o in new: bpy.data.objects.remove(o)
def inst(name, me, mw): o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); o.matrix_world = mw; return o
C = Matrix(((1, 0, 0), (0, 0, 1), (0, 1, 0))); LOC = Matrix(((-1, 0, 0), (0, 0, 1), (0, -1, 0)))      # Unity 세계 → Blender 세계, Blender 메시 → Unity 로컬
def umat(q): return C @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix() @ LOC

# ---------- 배 ----------
SHIPJ = json.load(open(P + "/ship/Source~/ship.json"))
HIDE = ("soot_", "scrape_", "dirt_", "pod_flame", "fix_", "M_soot_", "M_scrape_", "M_dirt_", "M_pod_flame", "M_fix_"); SHOW = ("dmg_", "hull_patches", "tower_skirt", "pod", "Turret", "side_", "M_dmg_", "M_hull_patches", "M_tower_skirt", "M_pod", "M_Turret", "M_side_")      # 확인 그림에는 투명 자국을 그리지 않는다
def load_ship():
    sets = {}; [sets.setdefault(m["mats"][0], n) for m in SHIPJ["meshes"] for pre, n in (("hull_bow", "bow"), ("hull_mid", "mid"), ("hull_stern", "stern"), ("tower", "tower"), ("pod_", "pod"), ("turret_", "turret"), ("leg_", "leg"), ("hab_", "hab")) if m["name"].startswith(pre)]
    def skin(n):
        n = n.split(".")[0].removeprefix("L_"); n = next((v for k, v in sets.items() if n.startswith(k) and k.startswith("tripo")), n).removeprefix("M_")
        if n.startswith("Emit"): return pbr("Off", None, None, None, (.05, .05, .05), .5)      # 추락한 배는 불이 꺼졌다
        if n in ("char", "melt"): return pbr("Char", None, None, None, (.012, .011, .010), .75)
        k = "plate" if n in ("bay", "raw") else n
        if not os.path.exists(f"{P}/ship/{k}_color.jpg"): log("모르는 배 재질", n); k = "plate"
        return ship_mat(k)
    library(P + "/ship/ship_hull.fbx", skin, lambda n: not n.startswith(HIDE)); library(P + "/ship/ship_extra.fbx", skin, lambda n: n.startswith(SHOW) and not n.startswith(HIDE))
    pose = json.load(open(REG + "/../../pose.json", encoding="utf-8")) if os.path.exists(REG + "/../../pose.json") else {}
    pitch, roll = (math.radians(pose.get(k, info.get(k, d))) for k, d in (("pitch", 3.0), ("roll", 2.0))); pitch, roll = math.radians(pose.get("pitchNoseDown", math.degrees(pitch))), math.radians(pose.get("rollStarboardDown", math.degrees(roll))); f = Vector((*CD, 0)); r = Vector((*RT, 0)); base = Matrix((r, f, (0, 0, 1))).transposed().to_4x4()
    if CRASH: bury = pose.get("buried", 1.5); piv = Matrix.Translation((0, 0, 4.6 + bury)); A = Matrix.Translation((0, 0, info["belly"] + bury - Z0)) @ base @ Matrix.Rotation(-pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y") @ piv.inverted()
    else: A = base
    tilt = {f"Pod{q['index']}": math.radians(q["tilt"]) for q in pose.get("pods", [])} if CRASH else {}                # 추진기를 뒤로 눕힌 자세
    by = {n["name"]: n for n in SHIPJ["nodes"]}; made = 0
    def mw(n):
        p, q, s = n["pos"], n["rot"], n["scale"]; m = Matrix.LocRotScale(Vector((-p["x"], -p["z"], p["y"])), Quaternion((q["w"], q["x"], q["z"], -q["y"])), Vector((s["x"], s["z"], s["y"]))); m = m @ Matrix.Rotation(-tilt[n["parent"]], 4, "X") if n["mesh"] == "pod_body" and n["parent"] in tilt else m; return mw(by[n["parent"]]) @ m if n["parent"] else m
    def under(n, s): return n["name"].startswith(s) or (n["parent"] and under(by[n["parent"]], s))
    for n in SHIPJ["nodes"]:
        if n["mesh"] in LIB and not (CRASH and under(n, "Leg")): inst("ship_" + n["name"], LIB[n["mesh"]], A @ mw(n)); made += 1
    log("배 물체", made); return A

# ---------- 새 물건 ----------
def sooty(m):
    """배 재질에 그을음, 흙먼지, 벗겨진 자리를 얹은 사본(최종에서는 텍스처로 굽는다)"""
    k = m.name + "_soot"
    if k in MAT: return MAT[k]
    c = MAT[k] = m.copy(); c.name = k; nt = c.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; src = b.inputs["Base Color"].links[0].from_socket; tc = N("ShaderNodeTexCoord"); last = src
    for scale, lo, hi, col, amt in ((.55, .42, .62, (.022, .019, .017), .9), (1.6, .5, .66, (.30, .215, .135), .7), (7, .60, .68, (.16, .10, .06), .55)):
        t = N("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = 8; t.inputs["Roughness"].default_value = .65; L(tc.outputs["Object"], t.inputs["Vector"]); r = N("ShaderNodeMapRange"); r.inputs[1].default_value = lo; r.inputs[2].default_value = hi; r.inputs[4].default_value = amt; L(t.outputs[0], r.inputs[0]); mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; L(r.outputs[0], mx.inputs[0]); L(last, mx.inputs[6]); mx.inputs[7].default_value = (*col, 1); last = mx.outputs[2]
    L(last, b.inputs["Base Color"]); [nt.links.remove(l) for l in list(b.inputs["Roughness"].links) + list(b.inputs["Metallic"].links)]; b.inputs["Roughness"].default_value = .72; b.inputs["Metallic"].default_value = .15; return c
def plate(name, src, lo, hi, seed, bend, thick=.10):
    """배 외판 한 장을 실제 선체 메시에서 뜯는다: 상자 안의 면을 들쭉날쭉하게 자르고, 휘고, 구기고, 두께와 속 골조를 단다"""
    me = LIB[src]; n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); lo, hi = np.array(lo, float), np.array(hi, float); cen, half = (lo + hi) / 2, (hi - lo) / 2
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); keep = []
    for f in bm.faces:
        c = np.array(f.calc_center_median()); q = np.abs((c - cen) / half); ax = [i for i in range(3) if i != 0] if half[0] < min(half[1], half[2]) else [0, 1]
        e = max(q[ax[0]], q[ax[1]]) + .34 * mn.noise(Vector(c * .9) + Vector((seed, 0, 0))) + .14 * mn.noise(Vector(c * 3.1)); keep.append(bool((q < 1.3).all() and e < .86))
    bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, keep) if not k], context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    seen, best = set(), []                                                             # 가장 큰 이어진 조각만
    for v in bm.verts:
        if v in seen: continue
        st, g = [v], []; seen.add(v)
        while st:
            x = st.pop(); g.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in seen: seen.add(y); st.append(y)
        best.append(g)
    if not best: raise RuntimeError(name + " 빈 조각")
    big = max(len(g) for g in best); bmesh.ops.delete(bm, geom=[v for g in best if len(g) < big * .08 for v in g], context="VERTS")
    for _ in range(3): long = [e for e in bm.edges if e.calc_length() > .45]; long and bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); side = half[0] < min(half[1], half[2]); basis = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0))) if side else Matrix.Identity(3)                  # 판을 눕힌다: 바깥 면이 위
    if side and cen[0] < 0: basis = Matrix(((0, -1, 0), (0, 0, 1), (-1, 0, 0)))
    for v in bm.verts:
        p = basis @ (v.co - Vector(cen)); L = max(half[1], half[2] if side else half[0]); s = p.x / L; p.z += bend * s * s * L * .5 + .30 * mn.noise(p * .55 + Vector((seed, 3, 0))) + .13 * mn.noise(p * 1.7) - .16 * max(0, mn.noise(p * .9 + Vector((7, seed, 0))) - .1) + .035 * mn.noise(p * 5); p.y += .12 * bend * math.sin(s * 3) * L; v.co = p
    me2 = bpy.data.meshes.new(name); bm.to_mesh(me2); bm.free(); [me2.materials.append(sooty(m)) for m in me.materials]; me2.materials.append(pbr("Inner", None, None, None, (.055, .05, .043), .62, .55))
    o = bpy.data.objects.new(name, me2); scn.collection.objects.link(o); md = o.modifiers.new("s", "SOLIDIFY"); md.thickness = thick; md.offset = -1; md.material_offset = len(me2.materials) - 1; md.material_offset_rim = len(me2.materials) - 1
    dg = bpy.context.evaluated_depsgraph_get(); me3 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); bpy.data.objects.remove(o); bm = bmesh.new(); bm.from_mesh(me3); vs = np.array([v.co for v in bm.verts]); mi = len(me3.materials) - 1
    r = np.random.default_rng(seed)
    for k in range(int(np.ptp(vs[:, 0]) / 1.1)):                                       # 뒷면 골조: 판을 따라 휜 T자 갈비, 끝은 부러졌다
        x = vs[:, 0].min() + .6 + k * 1.1; near = vs[np.abs(vs[:, 0] - x) < .45]
        if len(near) < 8: continue
        y0, y1 = np.quantile(near[:, 1], [.06, .94]); y0 -= r.uniform(-.3, .35); pts = []
        for y in np.linspace(y0, y1, 9): q = near[np.argmin(np.abs(near[:, 1] - y))]; pts.append(Vector((x, y, np.quantile(near[np.abs(near[:, 1] - y) < .6][:, 2], .1) if (np.abs(near[:, 1] - y) < .6).any() else q[2])))
        rings = []
        for p in pts: rings.append([bm.verts.new(p + Vector(d)) for d in ((-.03, 0, .03), (.03, 0, .03), (.03, 0, -.13), (-.03, 0, -.13))])
        for A_, B_ in zip(rings, rings[1:]):
            for j in range(4): fc = bm.faces.new((A_[j], A_[(j + 1) % 4], B_[(j + 1) % 4], B_[j])); fc.material_index = mi
        for q in (rings[0], rings[-1]): bm.faces.new(q).material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index == mi and len(f.verts) == 4]); bm.to_mesh(me3); bm.free(); me3.name = name; LIB[name] = me3; log(name, "크기", np.round(np.ptp(vs, 0), 1), "면", len(me3.polygons))
def split_rock(name, src, seed, gap):
    """바위를 거친 면으로 두 쪽 내고 벌린다. 깨진 속은 풍화되지 않은 밝은 돌이다"""
    r = np.random.default_rng(seed); me = LIB[src]; out = bmesh.new(); mats = list(me.materials) + [pbr("FreshRock", W + "/Ground/Rock061_color.jpg", W + "/Ground/Rock061_normal.jpg", None, (1.12, 1.02, .92), .95)]; no = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-.25, .25))).normalized(); c = Vector((0, 0, .8))
    for sg in (1, -1):
        bm = bmesh.new(); bm.from_mesh(me); geo = list(bm.verts) + list(bm.edges) + list(bm.faces); g = bmesh.ops.bisect_plane(bm, geom=geo, plane_co=c, plane_no=no * sg, clear_inner=True); E = [e for e in g["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]; f = bmesh.ops.triangle_fill(bm, use_beauty=True, edges=E); F = [x for x in f["geom"] if isinstance(x, bmesh.types.BMFace)]
        if F: s = bmesh.ops.subdivide_edges(bm, edges=list({e for x in F for e in x.edges if all(y in F for y in e.link_faces)}), cuts=3, use_grid_fill=True); F = [x for x in bm.faces if all(abs((v.co - c).dot(no)) < 1e-3 for v in x.verts)]
        uv = bm.loops.layers.uv.active; t1 = no.orthogonal().normalized(); t2 = no.cross(t1); inner = {v for x in F for v in x.verts if all(y in F for y in v.link_faces)}
        for x in F:
            x.material_index = len(mats) - 1; x.smooth = False
            for l in x.loops: l[uv].uv = (l.vert.co.dot(t1) / 2.2, l.vert.co.dot(t2) / 2.2)
        for v in inner: v.co += no * (.16 * mn.noise(v.co * 2.3 + Vector((seed, 0, 0))) + .07 * mn.noise(v.co * 6))
        bm.normal_update(); turn = Matrix.Rotation(sg * r.uniform(.05, .22), 4, no.cross(Vector((0, 0, 1))).normalized()); [setattr(v, "co", turn @ v.co + no * sg * gap + Vector((0, 0, -.05))) for v in bm.verts]; tmp = bpy.data.meshes.new("t"); bm.to_mesh(tmp); bm.free(); out.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    m2 = bpy.data.meshes.new(name); out.to_mesh(m2); out.free(); [m2.materials.append(m) for m in mats]; LIB[name] = m2
def spot(t, v): u = -t; q = float(np.clip((t - 30) / 90, 0, 1)); d = -9 * q * q * (3 - 2 * q) * math.sin(float(np.clip(t - 30, 0, 250)) / 80); return B + CD * u + RT * (v + d)
def glass():
    """엔진 불길에 녹아 굳은 모래: 땅 모양을 따라 얇게 덮인 어두운 유리 껍질. 가장자리는 갈라져 들렸다"""
    from mathutils.bvhtree import BVHTree
    land = bpy.data.objects["near"]; tree = BVHTree.FromObject(land, bpy.context.evaluated_depsgraph_get()); bm = bmesh.new(); col = bm.verts.layers.float_color.new("Fade")
    for t, v, r, sd in ((40, 0, 5.2, 1), (47, -5, 3.4, 2), (50, 6, 2.8, 3), (8.8, -14, 2.6, 4), (-8.8, 14, 2.6, 5), (58, 1, 2.0, 8), (66, -7, 1.5, 9), (285, 3, 2.6, 10)):
        p = spot(t, v); n = int(r * 2.6 / .12); g = {}
        for i in range(n):
            for j in range(n):
                x, y = (i / (n - 1) - .5) * 2.6 * r, (j / (n - 1) - .5) * 2.6 * r; d = math.hypot(x, y) / r + .55 * mn.noise(Vector((x * .5, y * .5, sd))) + .28 * mn.noise(Vector((x * 1.9, y * 1.9, sd))) + .14 * mn.noise(Vector((x * 5, y * 5, sd)))
                if d > 1: continue
                hit = tree.ray_cast(Vector((p[0] + x - B[0], p[1] + y - B[1], 60)), Vector((0, 0, -1)))[0]
                if hit is None: continue
                cr = mn.voronoi(Vector((x * .8, y * .8, sd)))[0]; w = g[i, j] = bm.verts.new((hit.x, hit.y, hit.z + .01)); fade = min(1, (1 - d) / .45) * min(1, max(0, (cr[1] - cr[0] - .02) / .06)); w[col] = (fade, fade, fade, 1)
        for i, j in list(g):
            q = [g.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            if all(q): bm.faces.new(q).smooth = True
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); me = bpy.data.meshes.new("Crash_Glass"); bm.to_mesh(me); bm.free(); m = pbr("FusedSand", None, None, None, (.030, .034, .026), .16, 0); nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; tx = N("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = 1.7; tx.inputs["Detail"].default_value = 6; ge = N("ShaderNodeNewGeometry"); L(ge.outputs["Position"], tx.inputs["Vector"])
    cr = N("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = .30; cr.color_ramp.elements[0].color = (.016, .02, .016, 1); cr.color_ramp.elements[1].position = .68; cr.color_ramp.elements[1].color = (.20, .135, .075, 1); L(tx.outputs[0], cr.inputs[0]); L(cr.outputs[0], b.inputs["Base Color"]); rr = N("ShaderNodeMapRange"); rr.inputs[1].default_value = .4; rr.inputs[2].default_value = .7; rr.inputs[3].default_value = .30; rr.inputs[4].default_value = .92; L(tx.outputs[0], rr.inputs[0]); L(rr.outputs[0], b.inputs["Roughness"])
    bp = N("ShaderNodeBump"); bp.inputs[0].default_value = .35; t2 = N("ShaderNodeTexNoise"); t2.inputs["Scale"].default_value = 9; L(ge.outputs["Position"], t2.inputs["Vector"]); L(t2.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"]); at_ = N("ShaderNodeAttribute"); at_.attribute_name = "Fade"; L(at_.outputs["Fac"], b.inputs["Alpha"]); m.surface_render_method = "BLENDED"; me.materials.append(m); LIB["Crash_Glass"] = me
def cables():
    """끊긴 전선 다발: 흙에서 나와 땅을 기다가 끊겼다. 끝에 구리 심이 벌어졌다"""
    cu = bpy.data.curves.new("Crash_Cable", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = 2; cu.materials.append(pbr("Rubber", None, None, None, (.022, .021, .02), .78)); cu.materials.append(pbr("CableRed", None, None, None, (.30, .055, .02), .7)); cu.materials.append(pbr("Copper", None, None, None, (.52, .22, .09), .38, 1)); r = np.random.default_rng(9)
    def wire(pts, rad, mi): s = cu.splines.new("POLY"); s.points.add(len(pts) - 1); s.material_index = mi; [setattr(s.points[i], "co", (*p, 1)) or setattr(s.points[i], "radius", rad) for i, p in enumerate(pts)]
    for t, v, n in ((37, 9, 5), (39, -7, 4), (62, 21, 4), (95, -27, 4), (130, 26, 3), (206, -24, 3), (52, 22, 3), (-12, 21, 4), (18, -22, 4), (236, 21, 3), (75, 6, 3)):
        head = r.uniform(0, 6.28); st = spot(t, v)
        for k in range(n):
            h, p, L_, pts, rad = head + r.normal() * .35, st + r.normal(size=2) * .25, int(r.uniform(16, 46)), [], r.choice([.022, .03, .045]); curl = r.normal() * .05; sunk = r.random() < .75; hump = r.uniform(0, .10)
            for i in range(L_): h += curl + r.normal() * .13; p = p + .17 * np.array([math.cos(h), math.sin(h)]); f = i / L_; pts.append(Vector((p[0] - B[0], p[1] - B[1], float(hgt(*p)) - Z0 + rad * .35 - .3 * max(0, .12 - f) * 8 - (.3 * max(0, f - .84) * 8 if sunk else 0) + hump * math.sin(min(f * 3.2, 3.14)) * .6)))
            wire(pts, rad, 1 if r.random() < .16 else 0); d = (pts[-1] - pts[-3]).normalized()
            for j in range(0 if sunk else 5): e = pts[-1] + (d + Vector(r.normal(size=3)) * .35) * r.uniform(.08, .2); wire([pts[-1] - d * .02, pts[-1] + d * .06, e], rad * .22, 2)
    o = bpy.data.objects.new("c", cu); scn.collection.objects.link(o); LIB["Crash_Cable"] = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)

# ---------- 불과 연기(확인 그림용 판. 게임에서는 파티클이다) ----------
def card_mat(name, tex, cell, grid, color, strength, flame=False):
    if name in MAT: return MAT[name]
    m = MAT[name] = bpy.data.materials.new(name); m.use_nodes = True; m.surface_render_method = "BLENDED"; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; nt.nodes.remove(nt.nodes["Principled BSDF"]); uv = N("ShaderNodeUVMap"); mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / grid, 1 / grid, 1); mp.inputs["Location"].default_value = (cell[0] / grid, 1 - (cell[1] + 1) / grid, 0); L(uv.outputs[0], mp.inputs[0]); t = N("ShaderNodeTexImage"); t.image = image(tex, "Non-Color"); L(mp.outputs[0], t.inputs[0]); s = N("ShaderNodeSeparateColor"); L(t.outputs[0], s.inputs[0]); tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader"); em = N("ShaderNodeEmission"); oi = N("ShaderNodeObjectInfo")
    if flame:
        rp = N("ShaderNodeValToRGB"); e_ = rp.color_ramp.elements; e_[0].color = (0, 0, 0, 1); e_[1].color = (1, .62, .22, 1); x1 = e_.new(.35); x1.color = (.55, .07, .006, 1); x2 = e_.new(.7); x2.color = (1, .26, .03, 1); L(s.outputs[0], rp.inputs[0]); L(rp.outputs[0], em.inputs[0]); em.inputs[1].default_value = strength; ad = N("ShaderNodeAddShader"); L(em.outputs[0], ad.inputs[0]); L(tr.outputs[0], ad.inputs[1]); L(ad.outputs[0], nt.nodes["Material Output"].inputs[0]); return m
    lum = N("ShaderNodeMath"); lum.operation = "ADD"; L(s.outputs[0], lum.inputs[0]); L(s.outputs[1], lum.inputs[1]); lm = N("ShaderNodeMapRange"); lm.inputs[1].default_value = .1; lm.inputs[2].default_value = 1.6; lm.inputs[3].default_value = .35; lm.inputs[4].default_value = 1.5; L(lum.outputs[0], lm.inputs[0]); v = N("ShaderNodeVectorMath"); v.operation = "SCALE"; L(oi.outputs["Color"], v.inputs[0]); L(lm.outputs[0], v.inputs[3]); L(v.outputs[0], em.inputs[0]); em.inputs[1].default_value = strength
    al = N("ShaderNodeMath"); al.operation = "MULTIPLY"; L(t.outputs[1], al.inputs[0]); L(oi.outputs["Alpha"], al.inputs[1]); L(al.outputs[0], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], nt.nodes["Material Output"].inputs[0]); return m
CARDS = []
def card(mat, p, size, color=(1, 1, 1, 1), up=False):
    me = LIB.get("card") or bpy.data.meshes.new("card")
    if "card" not in LIB: me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(); [setattr(uv.data[i], "uv", c) for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]; LIB["card"] = me
    if mat.name + "_c" not in LIB: LIB[mat.name + "_c"] = me.copy(); LIB[mat.name + "_c"].materials.append(mat)
    o = bpy.data.objects.new("card", LIB[mat.name + "_c"]); scn.collection.objects.link(o); o.location = p; o.scale = (size, size, size); o.color = color; o.visible_shadow = False; CARDS.append((o, up, float(rnd.uniform(0, 6.28)))); return o
WIND = Vector((.16, .07, 0)).normalized()
def plume(p, base, rise, n, dark, alpha=.55, lean=.42, spread=.22):
    """바람에 눕는 연기 기둥. 위로 갈수록 넓고 옅고 밝다"""
    for i in range(n):
        f = (i + rnd.uniform(0, 1)) / n; z = rise * f; w = base * (1 + 5.2 * f ** .9); q = p + Vector((0, 0, z)) + WIND * rise * lean * f ** 1.5 + Vector((*rnd.normal(size=2) * w * spread, rnd.normal() * w * .12)); k = dark + .16 * f; a_ = alpha * (1 - f) ** .75 * min(1, f * 14 + .4)
        card(card_mat(f"smoke{i % 4}", W + "/Fx/Tex/fx_smoke_a.png", (i % 4 * 2, 1 + i % 3), 8, None, 1.0), q, w * 2.1, (k, k * .94, k * .87, a_))

# ---------- 장면 ----------
def light():
    lon, el = (.5 - .5997) * 2 * math.pi, math.radians(37.9); d = Vector((math.cos(lon) * math.cos(el), math.sin(lon) * math.cos(el), math.sin(el))); s = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); s.data.energy = 5.4; s.data.color = (1, .92, .80); s.data.angle = .012; s.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); scn.collection.objects.link(s)
    w = bpy.data.worlds.new("W"); w.use_nodes = True; nt = w.node_tree; N, L = nt.nodes.new, nt.links.new; e = N("ShaderNodeTexEnvironment"); e.image = image(W + "/Sky/region01_sky.hdr", "Linear Rec.709", 2048); mp = N("ShaderNodeMapping"); mp.inputs["Rotation"].default_value[2] = math.pi; tc = N("ShaderNodeTexCoord"); L(tc.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], e.inputs[0]); L(e.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs[1].default_value = .8; scn.world = w
def shoot(name, eye, look, lens=24):
    if ONLY != "all" and name not in ONLY.split(","): return
    cam = scn.camera or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    if not scn.camera: scn.collection.objects.link(cam); scn.camera = cam
    cam.data.lens = lens; cam.data.clip_end = 5000; cam.data.clip_start = .1; cam.location = eye; q = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y"); cam.rotation_euler = q.to_euler()
    for o, up, spin in CARDS:
        d = Vector(eye) - o.location
        if up: o.rotation_euler = (math.pi / 2, 0, math.atan2(d.x, -d.y))
        else: o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q @ Quaternion((0, 0, 1), spin)
    scn.render.filepath = f"{OUT}/{name}.jpg"; bpy.ops.render.render(write_still=True); log("그림", name)

def stones(bm, n, spread, lo, hi, r, mats, top=None):
    """크기가 멱함수로 섞인 모난 돌. 작은 것이 훨씬 많고, 3분의 1쯤 묻힌다"""
    uv = bm.loops.layers.uv.verify()
    for _ in range(n):
        s = lo * (1 - r.random() * (1 - (lo / hi) ** 1.5)) ** (-1 / 1.5); p = np.clip(r.normal(size=2) * spread, -2.2 * spread, 2.2 * spread); t = bmesh.new(); bmesh.ops.create_icosphere(t, subdivisions=1 if s < .05 else 2 if s < .16 else 3, radius=1); sc = Vector((r.uniform(.75, 1.3), r.uniform(.7, 1.1), r.uniform(.45, .85))) * s; sd = Vector(r.uniform(0, 50, 3)); cuts = [(Vector(r.normal(size=3)).normalized(), r.uniform(.42, .74)) for _ in range(9)]; R = Matrix.Rotation(r.uniform(0, 6.28), 3, "Z") @ Matrix.Rotation(r.normal() * .4, 3, "X"); vm = {}
        for v in t.verts:
            c = v.co.copy()
            for no, d in cuts: c -= no * max(0, c.dot(no) - d)                         # 평평하게 깨진 면
            c += c * (.10 * mn.noise(c * 2.1 + sd) + .05 * mn.noise(c * 6 + sd)); c = R @ Vector((c.x * sc.x, c.y * sc.y, c.z * sc.z)); vm[v] = bm.verts.new((c.x + p[0], c.y + p[1], c.z + s * .12 + (top(*p) if top else 0)))
        k = int(r.choice(len(mats), p=mats))
        for f in t.faces:
            g = bm.faces.new([vm[v] for v in f.verts]); g.material_index = k; g.smooth = False
            g.normal_update(); ax = max(range(3), key=lambda i_: abs(g.normal[i_])); u_, v_ = [i_ for i_ in range(3) if i_ != ax]
            for l in g.loops: q = l.vert.co; l[uv].uv = (q[u_] * .42 + sd.x, q[v_] * .42 + sd.y)
        t.free()
def rubble():
    """자갈 무리 Crash_GravelA~D(반지름 약 1.2m)와 물건 밑동의 흙더미 Crash_HeapA~C(반지름 1m, 가장자리는 땅 밑으로 들어간다)"""
    G = W + "/Ground/"; tones = [pbr("Stone" + n, G + "Rock061_color.jpg", G + "Rock061_normal.jpg", None, c, .93) for n, c in (("Tan", (1.0, .90, .76)), ("Grey", (.80, .77, .72)), ("Red", (.86, .66, .53)), ("Dark", (.56, .50, .45)))]; soil = pbr("Soil", G + "Ground109_color.jpg", G + "Ground109_normal.jpg", None, (.58, .53, .48), .95)
    for i, (n, hi) in enumerate(((260, .04), (220, .05), (180, .06), (300, .035))):
        bm = bmesh.new(); stones(bm, n, .27, .008, hi, np.random.default_rng(60 + i), [.42, .28, .18, .12]); me = bpy.data.meshes.new(f"Crash_Gravel{'ABCD'[i]}"); bm.to_mesh(me); bm.free(); [me.materials.append(m) for m in tones]; LIB[me.name] = me
    for i in range(3):
        r = np.random.default_rng(80 + i); bm = bmesh.new(); uv = bm.loops.layers.uv.verify(); N_ = 34; g = {}
        for a_ in range(N_):
            for b_ in range(N_):
                x, y = (a_ / (N_ - 1) - .5) * 2.8, (b_ / (N_ - 1) - .5) * 2.8; d = math.hypot(x, y * 1.15) + .38 * mn.noise(Vector((x * 1.1, y * 1.1, i * 9)))
                if d < 1.25: g[a_, b_] = bm.verts.new((x, y, .46 * max(0, 1 - d) ** 1.35 * (1 + .5 * mn.noise(Vector((x * 2, y * 2, i + 3)))) + .055 * mn.noise(Vector((x * 5, y * 5, i))) * max(0, 1.1 - d) + .03 * mn.noise(Vector((x * 11, y * 11, i))) * max(0, 1 - d) - .16 * max(0, d - .8)))
        for a_, b_ in list(g):
            q = [g.get(k) for k in ((a_, b_), (a_ + 1, b_), (a_ + 1, b_ + 1), (a_, b_ + 1))]
            if all(q): f = bm.faces.new(q); f.smooth = True; f.material_index = 4; [l.__getitem__(uv).__setattr__("uv", (l.vert.co.x * .45, l.vert.co.y * .45)) for l in f.loops]
        stones(bm, 60, .5, .02, .13, r, [.4, .25, .22, .13], lambda x, y: g[k].co.z if (k := (round((x / 2.8 + .5) * (N_ - 1)), round((y / 2.8 + .5) * (N_ - 1)))) in g else -.5); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); me = bpy.data.meshes.new(f"Crash_Heap{'ABC'[i]}"); bm.to_mesh(me); bm.free(); [me.materials.append(m) for m in tones + [soil]]; LIB[me.name] = me
    for i in range(8):                                                                   # 하나씩 놓는 돌: 반지름 1, 3분의 1쯤 묻힌다
        bm = bmesh.new(); stones(bm, 1, 0, .999, 1, np.random.default_rng(120 + i), [1]); me = bpy.data.meshes.new(f"Crash_Stone{'ABCDEFGH'[i]}"); bm.to_mesh(me); bm.free(); me.materials.append(tones[(0, 1, 2, 0, 3, 1, 0, 1)[i]]); LIB[me.name] = me
    log("자갈과 흙더미 면", [len(LIB[k].polygons) for k in LIB if k.startswith(("Crash_Gravel", "Crash_Heap", "Crash_Stone"))])

def new_items():
    if CRASH: rubble()
    plate("Crash_PlateA", "hull_mid", (6.5, 2.0, 6.5), (10.5, 9.0, 12.5), 1, .55); plate("Crash_PlateB", "hull_stern", (5.5, -20, 7), (11, -14, 13), 2, -.4); plate("Crash_PlateC", "hull_bow", (4.5, 14, 6), (10.5, 21, 12), 3, .7); plate("Crash_PlateD", "hull_mid", (-4.5, -9, 12), (4.5, -3, 17), 4, .35)
    for k, (src, sd, gap) in zip("ABCD", (("Rock_LargeA", 3, .32), ("Rock_LargeC", 5, .26), ("Rock_MidA", 8, .16), ("Rock_LargeB", 11, .3))): split_rock(f"Crash_Split{k}", src, sd, gap)
    if CRASH: glass(); cables()
def place():
    miss = {}
    for it in SITE["items"]:
        n, nm = it["kind"], it["name"]; k = {"cargo": "crate" if nm == "crate" else "tank"}.get(n, nm)
        if n == "plant": k = nm + "_LOD0" + ("#burnt" if it["tag"] == "burnt" else "")
        me = LIB.get(k)
        if me is None: miss[nm] = miss.get(nm, 0) + 1; continue
        s = it["s"]; inst(nm, me, Matrix.Translation((it["x"] - B[0], it["z"] - B[1], float(hgt(it["x"], it["z"])) - Z0 + it["y"])) @ umat(it["q"]).to_4x4() @ Matrix.Scale(s, 4))
    if miss: log("없는 물건", miss)
    mids, larges = ["Rock_MidA", "Rock_MidC", "Rock_MidD", "Rock_MidB"], ["Rock_LargeA", "Rock_LargeB", "Rock_LargeC"]; f = np.fromfile(REG + "/rocks.bin", "<f4").reshape(-1, 4); near = np.hypot(f[:, 0] - B[0] - 100, f[:, 1] - B[1] - 40) < 420
    for i in np.flatnonzero(near): x, z, s, r = f[i]; nm, k = (larges[i % 3], .42) if s > 1.9 else (mids[i % 4], .85); inst("r", LIB[nm], Matrix.Translation((x - B[0], z - B[1], float(hgt(x, z)) - Z0 - .5 * s * k)) @ Matrix.Rotation(-math.radians(r), 4, "Z") @ Matrix.Scale(float(s) * k, 4))
    for fl, k in (("quiver", "quiver"), ("dead", "deadtrunk")):
        f = np.fromfile(f"{REG}/{fl}.bin", "<f4").reshape(-1, 4); near = np.hypot(f[:, 0] - B[0] - 100, f[:, 1] - B[1] - 40) < 420
        for x, z, s, r in f[near]: inst(k, LIB[k], Matrix.Translation((x - B[0], z - B[1], float(hgt(x, z)) - Z0)) @ Matrix.Rotation(-math.radians(r), 4, "Z") @ Matrix.Scale(float(s), 4)) if k in LIB else None
    if os.path.exists(REG + "/stones.bin"):
        for i, (x, z, s, r) in enumerate(np.fromfile(REG + "/stones.bin", "<f4").reshape(-1, 4)): inst("s", LIB["Crash_Stone" + "ABCDEFGH"[i % 8]], Matrix.Translation((x - B[0], z - B[1], float(hgt(x, z)) - Z0 - .1 * s)) @ Matrix.Rotation(-math.radians(r), 4, "Z") @ Matrix.Scale(float(s), 4))
    for k in ("Crash_Glass", "Crash_Cable"):
        if k in LIB: inst(k, LIB[k], Matrix.Identity(4))
def smokes(A):
    for f in SITE["fx"]:
        p = Vector((f["x"] - B[0], f["z"] - B[1], float(hgt(f["x"], f["z"])) - Z0 + f["y"])); s = f["size"]
        if f["kind"] == "fire":
            for j in range(4): card(card_mat(f"flame{j}", W + "/Fx/Tex/fx_flame.png", (j * 2, 4 + j % 3), 8, None, 2.4, True), p + Vector((*rnd.normal(size=2) * s * .45, s * .75)), s * rnd.uniform(1.7, 2.6), up=True)
            plume(p + Vector((0, 0, s * 1.1)), s * .55, 16 * s, 16, .035, .5)
        else:
            for j in range(9): card(card_mat(f"smoke{j % 4}", W + "/Fx/Tex/fx_smoke_a.png", (j % 4 * 2, 1 + j % 3), 8, None, 1.0), p + Vector((*rnd.normal(size=2) * s * .5, rnd.uniform(.5, 4))), s * rnd.uniform(.5, .9), (.50, .40, .28, .13))
    for at, b, r, n in (((-13.2, -8.8, 13.5), 1.6, 60, 40), ((0, -29, 12), 2.2, 95, 54), ((6, 16, 13), .7, 22, 14)): plume(A @ Vector(at), b, r, n, .03, .62)
    for sl in SITE["slots"]: plume(Vector((sl["x"] - B[0], sl["z"] - B[1], float(hgt(sl["x"], sl["z"])) - Z0)), 7 * sl["smoke"], 230 * sl["smoke"], 46, .10, .62, .5) if sl["name"] != "Wreck_CargoRow" else None

def main():
    light(); gm = ground_mat(); box = (B[0] - 150, B[0] + 410, B[1] - 190, B[1] + 270); box = tuple(float(round(b / 4) * 4) for b in box); grid_mesh("near", *box[:2], *box[2:], 1, gm); grid_mesh("far", 0, 2044, 0, 2044, 4, gm, box); log("땅")
    A = load_ship(); library(GEAR + "/field/rocks/rocks.fbx", pset(GEAR + "/field/rocks", "rocks", size=4096)); library(GEAR + "/field/wreckage/wreckage.fbx", pset(GEAR + "/field/wreckage", "wreckage"))
    library(GEAR + "/supply/supplies/supplies.fbx", pset(GEAR + "/supply/supplies", "supplies")); library(P + "/ship/ship_kit.fbx", lambda n: ship_mat("prop_tank" if n.startswith("prop_tank") else "kit_prop"), lambda n: n.split(".")[0].removeprefix("M_") in ("crate", "tank"))
    FL = GEAR + "/flora"; leaf = pbr("fleaf", FL + "/_atlas/flora_leaf_color.png", FL + "/_atlas/flora_leaf_normal.jpg", None, (1.1, 1.1, 1.05), .85, alpha=True, size=2048); bark = pbr("fbark", FL + "/_atlas/flora_bark_color.jpg", FL + "/_atlas/flora_bark_normal.jpg", None, (1.1, 1.1, 1.1), .9, size=2048); burn = {"leaf": pbr("bleaf", FL + "/_atlas/flora_leaf_color.png", None, None, (.10, .085, .07), .95, alpha=True, size=2048), "bark": pbr("bbark", FL + "/_atlas/flora_bark_color.jpg", FL + "/_atlas/flora_bark_normal.jpg", None, (.13, .115, .10), .95, size=2048)}
    for n in ("dead_crook", "dead_spear", "scrub_thorn", "scrub_broom", "succ_column"):
        library(f"{FL}/{n}/{n}.fbx", lambda m: leaf if "leaf" in m or "far" in m else bark, lambda o: o.split(".")[0].endswith("LOD0")); me = LIB[n + "_LOD0"].copy(); [me.materials.__setitem__(i, burn["leaf" if m.name.startswith("fleaf") else "bark"]) for i, m in enumerate(list(me.materials))]; LIB[n + "_LOD0#burnt"] = me
    for n in ("quiver", "deadtrunk"): before = set(LIB); library(f"{P}/{n}/{n}.fbx", pbr("M_" + n, f"{P}/{n}/{n}_color.png", f"{P}/{n}/{n}_normal.png", rough=.9, alpha=n == "quiver")); LIB[n] = LIB[next(k for k in LIB if k not in before)]
    log("물건", len(LIB)); new_items(); place(); smokes(A); log("놓음", len(scn.objects))
    if EXPORT:
        bpy.ops.object.select_all(action="DESELECT"); L_ = [inst(k, LIB[k], Matrix.Identity(4)) for k in LIB if k.startswith("Crash_")]; [o.select_set(True) for o in L_]; bpy.ops.export_scene.fbx(filepath=OUT + "/crash_site.fbx", use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", bake_anim=False, add_leaf_bones=False); [bpy.data.objects.remove(o) for o in L_]
    r = scn.render; r.engine = "BLENDER_EEVEE"; r.resolution_x = WID; r.resolution_y = WID * 9 // 16; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 90; scn.eevee.taa_render_samples = 24; scn.eevee.use_raytracing = True; scn.eevee.fast_gi_method = "AMBIENT_OCCLUSION_ONLY"; scn.eevee.shadow_pool_size = "512"; scn.view_settings.view_transform = "AgX"; scn.view_settings.exposure = .25
    ship = A @ Vector((0, 0, 9)); V = lambda x, y, z: A @ Vector((x, y, z))
    shoot("hero", world(52, -60, 14), V(0, 0, 7)); shoot("air", world(-205, 165, 120, False), world(-112, 0, 0), 26); shoot("air2", world(150, -150, 105, False), world(-70, 0, 0), 26)
    shoot("door", world(15, 29, 1.65), V(5, 17.5, 7.2), 20); shoot("door_out", world(17, 11.5, 3.2), world(4, 40, 1), 22); shoot("nose", world(63, -25, 1.7), V(0, 24, 8.5), 24); shoot("nose_top", world(75, 24, 6), V(0, 20, 8), 28)
    shoot("rear", world(-128, 3, 1.75), V(0, -20, 9), 30); shoot("rear_far", world(-345, 34, 42), world(-278, 0, 0), 26); shoot("berm", world(-70, 27, 1.7), V(0, -25, 7), 24); shoot("tail", world(-60, 9, 1.7), V(0, -22, 7), 24)
    shoot("c_plate", world(-53, 32, 1.65), world(-63, 24, 1.2, True), 28); shoot("c_nose", world(47, -20, 1.65), world(36, -4, 1.5), 26); shoot("c_ground", world(-60, 38, 1.5), world(-64, 33, 0), 30)
if __name__ == "__main__": main()
