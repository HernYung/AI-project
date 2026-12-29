"""의무관의 검은 단발과 앞머리를 머리카락 다발로 만들어 crew_head.py가 심은 두상에 씌운다.
사용: blender -b --python crew_bob.py -- 설정.json   (bob: end 끝 높이(눈에서), bang 앞머리 끝 높이, bun 떼어 낼 쪽머리)
가르마에서 내려온 다발이 두상 곡면을 타고 가장 넓은 곳부터 곧게 떨어진다. 그림(<who>_hairm_{c,n}.png)도 여기서 그린다."""
import bpy, sys, json, math, numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
C = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8")); B = C["bob"]; who, OUT = C["who"], C["out"]; rng = np.random.default_rng(7); ex, ez = C["eye"]; step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); say = lambda *a: print("INFO", *a, flush=True)
def world(o): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("co", a); M = np.array(o.matrix_world); return a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
def only(*o): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
def drop(o, bad): m = o.modifiers.new("d", "MASK"); g = o.vertex_groups.new(name="_keep"); g.add(np.flatnonzero(~bad).tolist(), 1, "REPLACE"); m.vertex_group = "_keep"; only(o); bpy.ops.object.modifier_move_to_index(modifier="d", index=0); bpy.ops.object.modifier_apply(modifier="d"); o.vertex_groups.remove(o.vertex_groups["_keep"])
bpy.ops.wm.read_factory_settings(use_empty=True); sets = {}
for kind in ("bare", "tied"):
    have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx"); new = [o for o in bpy.data.objects if o not in have]; sets[kind] = (next(o for o in new if o.type == "ARMATURE"), {o.name.split(".")[0]: o for o in new if o.type == "MESH" and not o.name.startswith("Mesh_Hair")})
head = sets["tied"][1]["Mesh_Head"]; HP = world(head); bx, b0, b1 = C["bob"]["bun"]; bun = (HP[:, 0] < bx) & (HP[:, 2] > b0) & (HP[:, 2] < b1)
head.data.calc_loop_triangles(); T = np.array([t.vertices[:] for t in head.data.loop_triangles]); T = T[~bun[T].any(1)]; BV = BVHTree.FromPolygons(HP.tolist(), T.tolist()); ctr = np.array([-.012, 0, ez + .018])
# 두상까지의 거리 지도(방위 5도, 높이 5도). 흐려서 귀와 옛 머리의 굴곡을 고르게 한다
A_, E_ = np.radians(np.arange(-180, 180, 5)), np.radians(np.arange(-60, 91, 5)); R = np.zeros((len(A_), len(E_)))
for i, a in enumerate(A_):
    for j, e in enumerate(E_):
        d = np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)]); h = BV.ray_cast(V(ctr + d * .3), V(-d), .3); R[i, j] = .3 - h[3] if h[0] is not None else np.nan
R[np.isnan(R)] = np.nanmedian(R)
md = np.array([np.median(R[[(i + k) % len(A_) for k in range(-3, 4)]], axis=0) for i in range(len(A_))]); R = np.minimum(R, md + .007)   # 귀는 눌러 덮는다
for _ in range(5): R = (np.roll(R, 1, 0) + np.roll(R, -1, 0) + R * 2) / 4; Q = np.pad(R, ((0, 0), (1, 1)), mode="edge"); R = (Q[:, :-2] + Q[:, 2:] + 2 * R) / 4
def rad(d):
    a, e = np.degrees(math.atan2(d[1], d[0])), np.degrees(math.asin(np.clip(d[2], -1, 1))); x, y = ((a + 180) / 5) % len(A_), np.clip((e + 60) / 5, 0, len(E_) - 1.001); i, j = int(x), int(y); u, v = x - i, y - j; i2 = (i + 1) % len(A_); return (R[i, j] * (1 - u) + R[i2, j] * u) * (1 - v) + (R[i, j + 1] * (1 - u) + R[i2, j + 1] * u) * v
def sl(a, b, t): a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); w = math.acos(np.clip(a @ b, -1, 1)); return a if w < 1e-4 else (math.sin((1 - t) * w) * a + math.sin(t * w) * b) / math.sin(w)
P, F, U, W_ = [], [], [], []
def lock(path, out, width, uc, segs, bulge=.28, tip=.84):
    """길 위의 점들과 바깥 방향으로 다발 하나(가로 네 점)를 만든다."""
    path, out = np.array(path), np.array(out)
    for _ in range(5): path[1:-1] = path[1:-1] * .5 + (path[:-2] + path[2:]) * .25; out[1:-1] = out[1:-1] * .5 + (out[:-2] + out[2:]) * .25
    t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; out = out - t * (out * t).sum(1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9; s = np.cross(t, out); L = np.linspace(0, 1, len(path)); w = width * (.55 + .45 * step(0, .25, L)) * (1 - step(tip, 1.03, L)) + .0002; n0 = len(P)
    for i in range(len(path)):
        for k, x in enumerate((-.5, -.17, .17, .5)): P.append(path[i] + s[i] * w[i] * x + out[i] * w[i] * bulge * (1 - (2 * x) ** 2)); U.append((uc + (x + .5) * .118, .02 + .96 * L[i]))
    for i in range(len(path) - 1):
        for k in range(3): a = n0 + i * 4 + k; F.append((a, a + 1, a + 5, a + 4))
part = lambda x: np.array([x, B.get("part", .004), 0.])   # 가르마: 앞에서 정수리까지
def side(phi, off, width, end, wob, front=False):
    """phi = 정면에서 잰 방위(도, 왼쪽이 +). 앞쪽 다발은 관자놀이를 쓸고 귀 위를 넘어 귀 뒤로 떨어지고(귀와 볼이 드러난다), 뒤쪽 다발은 정수리에서 곧게 내려온다."""
    s_ = np.sign(phi); a = abs(phi); rx = np.interp(a, [30, 60, 100, 180], [.050, .036, .0, -.040]) + rng.normal(0, .004); q = np.array([rx, .0006 * s_, .1]); r0 = q / np.linalg.norm(q); tuck = a < 118 and not front; a1 = 116 + (118 - a) * -.02 + rng.uniform(-2, 14) if tuck else a; u3 = lambda az, el: np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
    r1 = u3(s_ * a1, -8. if a1 > 100 else -4.); rm = u3(s_ * (a * .55 + 42), np.interp(a, [46, 118], [8, 42]) + rng.normal(0, 4)) if tuck else None; path, out = [], []
    for t in np.linspace(.0, 1, 14): d = sl(sl(r0, rm, t), sl(rm, r1, t), t) if tuck else sl(r0, r1, t); lift = off * step(-.05, .30, t) + .0025 * math.sin(math.pi * t); path.append(ctr + d * (rad(d) + lift)); out.append(d)
    b = path[-1]; p = math.radians(s_ * a1); ho = np.array([math.cos(p), math.sin(p), 0]); z1 = ez + end
    # 턱선에서 넓어졌다가 끝이 안으로 말린다
    for t in np.linspace(0, 1, 10)[1:]: z = b[2] + (z1 - b[2]) * t; inn = -.013 * math.sin(math.pi * min(1, t * 1.05)) + .024 * step(.62, 1.05, t); path.append(np.array([b[0], b[1], z]) - ho * inn + np.array([-math.sin(p), math.cos(p), 0]) * (wob * math.sin(t * 2.6) + (.006 * s_ * t if front else 0))); out.append(ho + np.array([0, 0, -.8 * step(.6, 1, t)]))
    lock(path, out, width, rng.integers(0, 8) / 8 + .003, 0, tip=.50 if front else .84)
for off, n, w, dz in ((.0045, 64, .0140, .010), (.0075, 84, .0100, .004), (.0100, 110, .0070, 0.), (.0115, 90, .0040, .001)):   # 속, 가운데, 겉
    for i in range(n): phi = -180 + 360 * (i + rng.uniform(-.35, .35)) / n; phi = (phi + 180) % 360 - 180; abs(phi) > B.get("face", 46) and side(phi, off + rng.normal(0, .0009), w * rng.uniform(.75, 1.2), B["end"] + dz + rng.normal(0, .0018) + .010 * step(110, 180, abs(phi)), rng.normal(0, .002))
for i in range(40): side(rng.choice([-1, 1]) * rng.uniform(B.get("face", 46), 180), .0122 + rng.uniform(-.001, .002), rng.uniform(.0020, .0032), B["end"] + rng.normal(-.002, .006), rng.normal(0, .005))   # 삐져나온 가는 올
for s_ in (-1, 1): [side(s_ * rng.uniform(50, 62), .010, rng.uniform(.0016, .0024), -rng.uniform(.030, .085), rng.normal(0, .003), True) for _ in range(2)]   # 볼 옆으로 내려온 몇 올
for off, n, w in ((.0060, 13, .0056), (.0085, 14, .0036), (.0105, 8, .0024)):   # 1.5mm보다 가는 올은 게임 화면에서 점선으로 부서진다. 앞머리와 옆머리를 잇는 다발: 관자놀이를 덮고 귀 앞으로 내려온다
    for s_ in (-1, 1):
        for i in range(n): a = 45 + 41 * (i + rng.uniform(-.4, .4)) / n; side(s_ * a, off + rng.normal(0, .0006), w * rng.uniform(.7, 1.2), np.interp(a, [45, 60, 86], [-.026, -.046, -.078]) + rng.normal(0, .009), rng.normal(0, .002), True)
def bang(y, off, width, end, lean):
    q = np.array([.050 + rng.normal(0, .003), y * .42, .1]); r0 = q / np.linalg.norm(q); g = np.array([0., 0, 0]); path, out = [], []; ye = y * 1.0 + lean; tgt = None
    for t in np.linspace(0, 1, 13):
        el = math.radians(np.interp(t, [0, 1], [math.degrees(math.asin(r0[2])), math.degrees(math.atan2(end - .018, .105))])); yy = q[1] / .112 * (1 - t) + ye / .112 * t; d = np.array([math.sqrt(max(1e-4, 1 - yy * yy)) * math.cos(el), yy * math.cos(el) ** .0, math.sin(el)]); d /= np.linalg.norm(d); path.append(ctr + d * (rad(d) + off * (.5 + .5 * step(0, .3, t)) + .007 * math.sin(math.pi * min(1, t * 1.15)))); out.append(d)
    lock(path, out, width, rng.integers(0, 8) / 8 + .003, 0, .2, .55 if off < .003 else .45)
wide = B.get("wide", .070)
for off, n, w in ((.0025, 15, .0052), (.0045, 17, .0032), (.0060, 22, .0023)):
    for i in range(n): y = -wide + 2 * wide * (i + rng.uniform(-.4, .4)) / (n - 1); long_ = -.014 * step(.036, .056, abs(y)) - .045 * step(.052, .070, abs(y)); bang(y, off + rng.normal(0, .0006), w * rng.uniform(.6, 1.25), B["bang"] + (.011 if off < .003 else 0) + rng.normal(0, .0090) + .004 * math.cos(y * 60) + .005 * math.sin(y * 210 + 1) + .003 * math.sin(y * 390) + long_, rng.normal(0, .0030) + .10 * y)
P, U = np.array(P), np.array(U); say("다발", len(P), "면", len(F) * 2)
me = bpy.data.meshes.new("bob"); me.from_pydata(P.tolist(), [], F); me.polygons.foreach_set("use_smooth", [True] * len(F)); l = me.uv_layers.new(name="UV"); ix = np.empty(len(me.loops), "i4"); me.loops.foreach_get("vertex_index", ix); l.data.foreach_set("uv", U[ix].astype("f4").ravel()); lm = bpy.data.materials.new("HairM"); me.materials.append(lm)
# 그림: 여덟 가지 다발. 가는 올의 높낮이로 색과 노멀을 만든다
S = 2048; x = (np.arange(S) + .5) / S; hgt = np.zeros((S, S)); yy = np.arange(S) / S
for f, a in ((60, .5), (140, .8), (300, 1.), (520, .7)): ph = rng.uniform(0, 6.28, 40); am = rng.uniform(.3, 1, 40); k = f * rng.uniform(.8, 1.25, 40); base = sum(am[i] * np.sin(6.283 * k[i] * x + ph[i]) for i in range(40)) / 6; hgt += a * base[None, :]
sh = (np.sin(yy * 7 + 1)[:, None] * .5 + np.sin(yy * 17)[:, None] * .3); hgt = hgt + sh * np.roll(hgt, 5, 1) * .35; hgt /= hgt.std(); gx = np.gradient(hgt, axis=1); nx = -gx * .55; nz = np.ones_like(nx); L = np.sqrt(nx ** 2 + 1); N = np.dstack([nx / L, np.zeros_like(nx), nz / L]) * .5 + .5; lum = np.clip(1 + hgt * .20, .35, 1.9)[..., None]; col = np.array([.0082, .0070, .0071]) * lum; root = (1 - .35 * step(.2, 0, yy))[:, None, None]; glow = (1 + 2.2 * np.exp(-((yy - .24) / .085) ** 2) + .9 * np.exp(-((yy - .62) / .12) ** 2))[:, None, None]; each = np.array([1., .62, 1.45, .8, 1.9, .7, 1.2, 1.6])[(np.arange(S) * 8 // S)][None, :, None]; col = np.clip(col * 3.0 * each * root * glow, 0, 1)   # 정수리 아래에 도는 윤기를 색에 넣는다(재질의 윤기는 올 끝에서 튄다); col = np.where(col <= .0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - .055)
for a, name in ((col, "hairm_c"), (N, "hairm_n")): im = bpy.data.images.new(name, S, S, is_data=True); q = np.ones((S, S, 4), "f4"); q[..., :3] = a; im.pixels.foreach_set(q.ravel()); im.filepath_raw = f"{OUT}/{who}_{name}.png"; im.file_format = "PNG"; im.save()
order = []
for kind, (rig, M) in sets.items():
    HX = world(M["Mesh_Head"]); up_ = step(ez + .055, ez + .085, HX[:, 2]); dv = HX - ctr; HX -= dv / np.linalg.norm(dv, axis=1, keepdims=True) * (.005 * up_)[:, None]; MI = np.linalg.inv(np.array(M["Mesh_Head"].matrix_world)); M["Mesh_Head"].data.vertices.foreach_set("co", (HX @ MI[:3, :3].T + MI[:3, 3]).astype("f4").ravel()); bun.any() and drop(M["Mesh_Head"], bun); w = bpy.data.objects.new("wig", me.copy()); bpy.context.scene.collection.objects.link(w); w.vertex_groups.new(name="Head").add(list(range(len(P))), 1, "REPLACE"); w.parent = rig; w.matrix_parent_inverse = rig.matrix_world.inverted(); w.modifiers.new("a", "ARMATURE").object = rig; M["Mesh_Hair"] = w; order.append((kind, rig, M))
for kind, rig, M in order:
    for i, o in enumerate(list(bpy.data.objects)): o.name = f"x_{i}"
    rig.name = who
    for n, o in M.items(): o.name = n; [setattr(mm, "name", mm.name.split(".")[0]) for mm in o.data.materials]
    only(rig, *M.values()); bpy.ops.export_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", use_armature_deform_only=False); say("내보냄", kind, [(n, len(o.data.polygons)) for n, o in M.items()])
