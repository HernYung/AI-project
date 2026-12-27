"""개척함 한 척을 완성한다: Tripo 외형 부품을 움직이는 조각으로 자르고(assemble_ship.py 배치 그대로), kit.blend 모듈로 실내를 놓는다. 크레딧을 쓰지 않는다.
사용: blender -b --python ship_build.py -- 부품폴더 kit폴더 출력폴더 [자르기만(cut)]
출력: ship.blend(미리보기용), ship_hull.fbx·ship_kit.fbx(메시만, 원점 = 회전축), ship.json(물체마다 메시, 부모, 자리, 종류)
축: 앞 +Y, 위 +Z, 오른쪽 +X, 땅 z=0. Unity 로컬 = (-x, z, -y), 회전 (x, y, z, w) → (x, -z, y, w), 크기 (x, z, y).
외피는 한 면만 그린다: 밖에서는 원래 모습 그대로고, 함교 안에서는 외피 안쪽 면이 안 보여 창밖이 그대로 보인다."""
import bpy, bmesh, sys, os, math, json, runpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index("--") + 1:]; SRC, KIT, OUT = a[:3]; os.makedirs(OUT, exist_ok=True)
argv = sys.argv; sys.argv = ["x", "--", SRC, OUT + "/tmp"]; G = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(argv[argv.index("--python") + 1])), "assemble_ship.py")); sys.argv = argv
scn = bpy.context.scene; parts, PLAN = G["parts"], G["PLAN"]; rad = math.radians
for o in G["made"]: scn.collection.objects.unlink(o)                                      # 자리는 PLAN으로 다시 놓는다

# ---------- 자르기 ----------
def co(me): x = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", x); return x.reshape(-1, 3)
def centers(me): x = np.empty(len(me.polygons) * 3); me.polygons.foreach_get("center", x); return x.reshape(-1, 3)
def cap_uv(me):
    """자른 단면에 쓸 UV: 색 텍스처에서 어두운 금속색이 고르게 있는 자리."""
    m = me.materials[0]; im = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith("Color")][0]
    if im.name not in cap_uv.c:
        w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., :3]; b = 16; q = px[:h // b * b, :w // b * b].reshape(h // b, b, w // b, b, 3); mean = q.mean((1, 3)); sd = q.std((1, 3)).sum(-1)
        s = np.abs(mean - np.array([.17, .17, .155])).sum(-1) + sd * 2; j, i = np.unravel_index(s.argmin(), s.shape); cap_uv.c[im.name] = ((i + .5) * b / w, (j + .5) * b / h)
    return cap_uv.c[im.name]
cap_uv.c = {}
def box_planes(lo, hi):
    """상자를 이루는 평면들(점, 바깥 법선). None인 쪽은 열어 둔다."""
    L = []
    for i in range(3):
        e = Vector((0, 0, 0)); e[i] = 1
        if lo[i] is not None: p = Vector((0, 0, 0)); p[i] = lo[i]; L.append((p, -e))
        if hi[i] is not None: p = Vector((0, 0, 0)); p[i] = hi[i]; L.append((p, e))
    return L
def carve(me, planes, cap=True, where=None):
    """평면들로 둘러싼 부분을 잘라 (나머지, 조각) 메시로 나눈다. 단면은 어두운 금속으로 막는다."""
    uvc = cap_uv(me); bm = bmesh.new(); bm.from_mesh(me); inside = lambda c, e=1e-5: all((c - p).dot(n) < e for p, n in planes)
    for p, n in planes:
        near = [f for f in bm.faces if any((v.co - p).dot(n) > 0 for v in f.verts) and any((v.co - p).dot(n) <= 0 for v in f.verts) and all(any((v.co - q).dot(m) < 1e-4 for v in f.verts) for q, m in planes if q is not p)]
        if near: bmesh.ops.bisect_plane(bm, geom=near + list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts}), plane_co=p, plane_no=n, dist=1e-5)
    out = []
    sel = {f.index for f in bm.faces if inside(f.calc_center_median())} if not bm.faces.index_update() else set()
    for keep in (False, True):
        b = bm.copy(); b.faces.ensure_lookup_table(); bmesh.ops.delete(b, geom=[f for f in b.faces if (f.index in sel) != keep], context="FACES")
        if cap:
            uv = b.loops.layers.uv.active
            for p, n in planes:
                E = [e for e in b.edges if len(e.link_faces) == 1 and all(abs((v.co - p).dot(n)) < 2e-4 for v in e.verts)]
                if len(E) < 3: continue
                r = bmesh.ops.triangle_fill(b, use_beauty=True, edges=E, normal=n if keep else -n); F = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]
                for f in F:
                    f.smooth = False
                    if f.normal.dot(n if keep else -n) < 0: f.normal_flip()
                    for l in f.loops: l[uv].uv = uvc
        m = bpy.data.meshes.new(me.name + ("_cut" if keep else "_rest")); b.to_mesh(m); b.free(); [m.materials.append(x) for x in me.materials]; out.append(m)
    bm.free(); return out
def drop(me, mask):
    """mask인 면을 지운 새 메시."""
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(mask)[0]], context="FACES"); m = bpy.data.meshes.new(me.name); bm.to_mesh(m); bm.free(); [m.materials.append(x) for x in me.materials]; return m
def slim(me, ratio):
    o = bpy.data.objects.new("t", me); scn.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = ratio; dg = bpy.context.evaluated_depsgraph_get(); m = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); m.name = me.name; bpy.data.objects.remove(o); return m

HULL = {}                                                                                 # 메시 이름 → 메시 (ship_hull.fbx)
def N(name, mesh=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), kind="", pivot=None, data=0.0):
    """물체 하나. pivot을 주면 메시를 그 점이 원점이 되게 옮긴 뒤 같은 자리에 놓는다(부모 좌표)."""
    if pivot is not None: mesh.transform(Matrix.Translation(-Vector(pivot))); loc = Vector(loc) + Vector(pivot)
    o = bpy.data.objects.new(name, mesh); scn.collection.objects.link(o); o.parent = parent; o.location = loc; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = rot if isinstance(rot, Quaternion) else Euler(rot).to_quaternion(); o.scale = scale; o["kind"] = kind; o["data"] = data
    if mesh is not None and mesh.name not in HULL and kind != "kit": HULL[mesh.name] = mesh
    return o
SHIP = N("Ship"); EXT = N("Exterior", parent=SHIP); INT = N("Interior", parent=SHIP); HAB = N("Hab", parent=SHIP, loc=PLAN["hab"][0][0])
def named(me, n): me.name = n; return me

KEEP = dict(bow=.55, mid=.55, stern=.55, tower=.8, hab=.8, pod=.6, leg=.6, turret=.8)
HOLE = (-2.1, 2.1, -5.5, 3.0)                                                             # 배 밑 램프 구멍 x0, x1, y0, y1
FL, FU, FS, FB = 5.6, 9.2, 6.8, 18.9                                                      # 바닥: 아래층, 위층, 뒤쪽 동력 구역, 함교
HX, HY, BL, BU, RX = 5.45, 10.5, 3.6, 3.6, 4.2                                          # 방의 반폭: 격납고, 앞 아래층, 앞 위층, 동력실 (외피까지 재서 정했다)
# 방 안에 남는 외피 면(토막 이음매의 끝면)은 지운다
VOID = [(-HX, HX, -HY - .1, 12.6, FL, 13.2), (-BL, BL, 10.5, 20.0, FL, 8.8), (-BU, BU, 10.5, 22.0, FU, 12.4), (-1.1, 1.1, 15.9, 18.1, 12.0, 19.0), (-2.05, 2.05, 15.3, 20.85, FB, 21.1), (-RX, RX, -19.5, -10.4, FS, 11.8), (-3.6, 3.6, -26.0, -19.5, FS, 10.0), (3.5, 7.35, 15.5, 18.8, FU - .1, 11.75)]
SIDE = (16.2, 18.0, FU + .02, 11.22); SX = 7.85                                             # 옆 에어록 문: y0, y1, z0, z1과 경첩 x
VOID[0] = (-HX, HX, -HY - .1, HY + .1, FL, 13.2)
def world_mesh(name):
    me = parts[name][0].data.copy(); me.transform(Matrix.Translation(PLAN[name][0][0])); return me
for n in ("bow", "mid", "stern"):
    me = slim(world_mesh(n), KEEP[n]); c = centers(me); m = np.zeros(len(c), bool)
    for x0, x1, y0, y1, z0, z1 in VOID: m |= (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] > z0) & (c[:, 2] < z1)
    print("S", n, "면", len(c), "이음매에서 지운 면", int(m.sum())); me = drop(me, m)
    if n == "mid":
        me, skin = carve(me, box_planes((HOLE[0], HOLE[2], None), (HOLE[1], HOLE[3], FL - .02)), cap=False); HATCH = skin
    if n == "bow": me, SKIN2 = carve(me, box_planes((6.9, SIDE[0], SIDE[2]), (9.4, SIDE[1], SIDE[3])), cap=False); q = co(SKIN2); print("S 옆문", q.min(0).round(2), q.max(0).round(2), len(SKIN2.polygons))
    N("Hull_" + n, named(me, "hull_" + n), EXT)
# ----- 지휘탑: 레이더
me = slim(world_mesh("tower"), KEEP["tower"]); c = centers(me); m = np.zeros(len(c), bool)
for x0, x1, y0, y1, z0, z1 in VOID: m |= (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] > z0) & (c[:, 2] < z1)
print("S 탑에서 지운 면", int(m.sum())); me = drop(me, m); tz = PLAN["tower"][0][0][2]; c = co(me)
TOWER = me
RADAR = (-.06, 1.42, 17.3, 18.4, 23.03)                                            # 회전 막대 레이더: x0, x1, y0, y1, 자르는 높이
rest, bar = carve(me, box_planes((RADAR[0], RADAR[2], RADAR[4]), (RADAR[1], RADAR[3], 23.4)))
N("Tower", named(rest, "tower"), EXT)
if len(bar.vertices) > 8: q = co(bar); print("S 레이더", q.min(0).round(2), q.max(0).round(2)); N("Radar", named(bar, "radar"), EXT, pivot=((RADAR[0] + RADAR[1]) / 2, float(np.median(q[:, 1])), RADAR[4]))
# ----- 수직 추진기: 팔은 선체에 고정, 몸통이 팔 축을 중심으로 기운다
o, s = parts["pod"]; me = slim(o.data, KEEP["pod"]); v = co(me); xc = v[:, 0].max() - .474 * s.x; body, arm = carve(me, [(Vector((xc, 0, 0)), Vector((-1, 0, 0)))]); q = co(arm); hub = q[(q[:, 0] < xc + .5)]; piv = (xc, float((hub[:, 1].min() + hub[:, 1].max()) / 2), float((hub[:, 2].min() + hub[:, 2].max()) / 2)); print("S 추진기 축", [round(x, 2) for x in piv])
PODARM, PODBODY = named(arm, "pod_arm"), named(body, "pod_body"); PODBODY.transform(Matrix.Translation(-Vector(piv)))
for i, (p, rz, mir, tilt) in enumerate(PLAN["pod"]): r = N(f"Pod{i}", None, EXT, p, scale=(-1 if mir else 1, 1, 1)); N(f"Pod{i}_Arm", PODARM, r); N(f"Pod{i}_Body", PODBODY, r, piv)
# ----- 포탑: 회전 고리에서 자르고, 포신은 포이축을 중심으로 오르내린다
o, s = parts["turret"]; me = slim(o.data, KEEP["turret"]); v = co(me); zc = .137 * s.z; ymax = v[:, 1].max(); up, base = carve(me, [(Vector((0, 0, zc)), Vector((0, 0, 1)))]); q = co(base); ring = ((q[:, 0].min() + q[:, 0].max()) / 2, (q[:, 1].min() + q[:, 1].max()) / 2, zc)
yb = ymax - .476 * s.y; up, gun = carve(up, box_planes((None, yb, .545 * s.z), (None, None, .80 * s.z))); trun = (0, ymax - .725 * s.y, .665 * s.z); print("S 포탑 고리", [round(x, 2) for x in ring], "포신", co(gun).min(0).round(2), co(gun).max(0).round(2))
TB, TU, TG = named(base, "turret_base"), named(up, "turret_top"), named(gun, "turret_gun"); TU.transform(Matrix.Translation(-Vector(ring))); TG.transform(Matrix.Translation(-Vector(trun)))
for i, (p, rz, mir) in enumerate(PLAN["turret"]): r = N(f"Turret{i}", None, EXT, p, (0, 0, rad(rz))); N(f"Turret{i}_Base", TB, r); t = N(f"Turret{i}_Yaw", TU, r, ring); N(f"Turret{i}_Gun", TG, t, Vector(trun) - Vector(ring))
# ----- 다리: Tripo로 나눈 조각에 원래 4K 텍스처 메시의 면을 가까운 순서로 배정한다
SEG = dict(mount=[2, 20, 24], thigh=[6, 7, 18, 27, 15], link=[1, 10, 21, 16, 11], shin=[22, 25, 19], pcyl=[3, 4, 9, 14], scyl=[5, 26, 23, 8], foot=[0, 12, 13, 17])
raw_leg = parts["leg"][0].data; s = parts["leg"][1]; k = s.z / .981; before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"{SRC}/leg_parts/leg_parts.glb"); segs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
VV, FF, TT = [], [], []; n0 = 0; rot = Matrix.Rotation(math.pi / 2, 4, "Z")
for o in segs:
    i = int(o.name.split("_")[2].split(".")[0]); w = rot @ o.matrix_world; g = [key for key, L in SEG.items() if i in L][0]; VV += [w @ v.co for v in o.data.vertices]; FF += [[n0 + j for j in p.vertices] for p in o.data.polygons]; TT += [g] * len(o.data.polygons); n0 += len(o.data.vertices)
VV = np.array(VV); lo, hi = VV.min(0), VV.max(0); VV = (VV - np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])) * k; tree = BVHTree.FromPolygons([Vector(v) for v in VV], FF)
for o in [o for o in bpy.data.objects if o not in before]: bpy.data.objects.remove(o)
J = {n: Vector((0, (x - 450) * 1.05 / 900 * k, ((450 - y) * 1.05 / 900 + .49) * k)) for n, (x, y) in dict(H=(405, 158), K1=(305, 310), K2=(545, 510), L=(645, 508), A=(450, 760), S1=(462, 512), S2=(368, 765)).items()}   # 옆모습 렌더에서 잰 관절
me = slim(raw_leg, KEEP["leg"]); lab = np.array([TT[tree.find_nearest(Vector(c))[2]] for c in centers(me)])
def take(names): return drop(me, ~np.isin(lab, names))
def along(p, q, t): return (p.lerp(q, t), (q - p).normalized())
LEG = {n: take([n]) for n in ("mount", "thigh", "link", "shin")}
pc, pr = carve(take(["pcyl"]), [(along(J["H"], J["L"], .57)[0], -along(J["H"], J["L"], .5)[1])]); sc, sr = carve(take(["scyl"]), [(along(J["S1"], J["S2"], .55)[0], -along(J["S1"], J["S2"], .5)[1])])
shin, foot = carve(take(["foot"]), [(Vector((0, 0, J["A"].z + .42)), Vector((0, 0, 1)))])
def fuse(*L):
    bm = bmesh.new(); [bm.from_mesh(m) for m in L]; m = bpy.data.meshes.new("f"); bm.to_mesh(m); bm.free(); [m.materials.append(x) for x in L[0].materials]; return m
LEG["shin"] = fuse(LEG["shin"], shin); LEG["foot"] = foot; LEG["pcyl"], LEG["prod"], LEG["scyl"], LEG["srod"] = pc, pr, sc, sr
PIV = dict(mount=Vector((0, 0, 0)), thigh=J["H"], link=J["K1"], shin=J["K2"], foot=J["A"], pcyl=J["H"], prod=J["L"], scyl=J["S1"], srod=J["S2"]); PAR = dict(thigh="mount", link="thigh", shin="link", foot="shin", pcyl="mount", prod="shin", scyl="link", srod="foot")
for n, m in LEG.items(): named(m, "leg_" + n); m.transform(Matrix.Translation(-PIV[n])); print("S 다리", n, len(m.polygons), end=" ")
print()
for i, (p, rz, mir, tilt) in enumerate(PLAN["leg"]):
    r = N(f"Leg{i}", None, EXT, p, Euler((rad(tilt), 0, rad(rz))), (-1 if mir else 1, 1, 1)); made = {}
    for n in ("mount", "thigh", "link", "shin", "foot", "pcyl", "prod", "scyl", "srod"): made[n] = N(f"Leg{i}_{n}", LEG[n], made.get(PAR.get(n), r), PIV[n] - (PIV[PAR[n]] if n in PAR else Vector()))
# ----- 거주 모듈: 앞문과 발판을 떼어 낸다 (모듈 좌표: 바닥 가운데 원점)
o, s = parts["hab"]; me = slim(o.data, KEEP["hab"]); v = co(me); ym = v[:, 1].max(); PX = s.x / 349; hz = lambda y: (1368 - y) * PX; hx = lambda x: -(x - 252.5) * PX   # hab_f 렌더: 앞에서 본 그림이라 좌우가 뒤집힌다
face = v[(abs(v[:, 0]) < .8) & (v[:, 2] > hz(1240)) & (v[:, 2] < hz(1200))][:, 1].max(); HF = hz(1291); print("S 거주 앞면 y", round(float(face), 2), "문턱", round(HF, 2), "앞 끝", round(float(ym), 2))
DOOR = (-1.04, 1.04, HF, hz(1191)); me, plate = carve(me, box_planes((-1.6, face - .05, hz(1346)), (1.6, None, HF - .02))); me, door = carve(me, box_planes((DOOR[0], face - .75, DOOR[2]), (DOOR[1], None, DOOR[3])), cap=False)
q = co(plate); print("S 발판", q.min(0).round(2), q.max(0).round(2), "문", co(door).min(0).round(2), co(door).max(0).round(2))
N("Hab_Body", named(me, "hab_body"), HAB); HD = N("Hab_Door", named(door, "hab_door"), HAB, pivot=(DOOR[0], face - .25, DOOR[2])); HR = N("Hab_Ramp", named(plate, "hab_ramp"), HAB, pivot=(0, face + .02, HF - .05))
if len(a) > 3 and a[3] == "cut":
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/ship.blend"); sys.exit()

# ---------- 실내 ----------
K = {}
for lib in ("kit_tripo", "kit"):                                                          # 다시 구운 세트가 먼저. 같은 이름은 앞의 것을 쓴다
    if not os.path.exists(f"{KIT}/{lib}.blend"): continue
    with bpy.data.libraries.load(f"{KIT}/{lib}.blend") as (src, dst): names = list(src.objects); dst.objects = list(src.objects)
    K.update({n: o.data for n, o in zip(names, dst.objects) if o is not None and n not in K and n not in ("rover", "loader")})
cnt = [0]; DIM = {n: (co(m).min(0), co(m).max(0)) for n, m in K.items()}; v = co(K["table"]); TABLE = float(np.quantile(v[abs(v[:, 1]) < .3][:, 2], .98)); WALLH = dict(window=2.3, wall_low=2.3, strip=.4)
def P(name, loc, rz=0, scale=(1, 1, 1), parent=INT, rot=None, label=None, solid=True):
    """모듈·소품 하나. solid면 크기에 맞는 상자 충돌체도 만든다."""
    cnt[0] += 1; o = N(label or f"{name}.{cnt[0]}", K[name], parent, loc, rot if rot is not None else (0, 0, rad(rz)), scale, "kit")
    if solid: lo, hi = DIM[name]; N(f"Col.{cnt[0]}", None, o, Vector((lo + hi) / 2), scale=Vector(np.maximum(hi - lo, .02)), kind="col")
    return o
def col(x0, x1, y0, y1, z0, z1, parent=INT, rot=(0, 0, 0)): cnt[0] += 1; return N(f"Col.{cnt[0]}", None, parent, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), rot, (x1 - x0, y1 - y0, z1 - z0), "col")
DOORS = []
def run(p, q, z, L, h=3.2, parent=INT):
    """p에서 q까지 벽 모듈을 늘어놓는다. 방 안쪽은 p→q의 오른쪽. 문은 폭 3.0을 지키고 나머지가 늘거나 준다. None은 빈칸(폭 3)."""
    p, q = Vector((*p, z)), Vector((*q, z)); d = (q - p).normalized(); T = (q - p).length; rz = math.degrees(math.atan2(d.y, d.x)); fixed = sum(3.0 for n in L if n in ("door", None)); rest = [n for n in L if n not in ("door", None)]; w = (T - fixed) / len(rest) if rest else 0; at = 0
    for n in L:
        ww = 3.0 if n in ("door", None) else w; c = p + d * (at + ww / 2); at += ww
        if n is None: continue
        o = P(n, c, rz, (ww / 3.0, 1, h / WALLH.get(n, 3.2)), parent, solid=False)
        if n == "door":
            for x0, x1, z0, z1 in ((-1.5, -.78, 0, 3.2), (.78, 1.5, 0, 3.2), (-.78, .78, 2.46, 3.2)): N(f"Col.d{cnt[0]}{x0}{z1}", None, o, ((x0 + x1) / 2, -.05, (z0 + z1) / 2), scale=(x1 - x0, .22, z1 - z0), kind="col")
        else: H = WALLH.get(n, 3.2); dep = .2 if n not in ("wall_tech", "locker") else .32; N(f"Col.w{cnt[0]}", None, o, (0, .06 - dep / 2 - .03, H / 2), scale=(3.0, dep, H), kind="col")
def rects(x0, x1, y0, y1, hole):
    if hole is None: return [(x0, x1, y0, y1)]
    a0, a1, b0, b1 = hole; return [r for r in ((x0, a0, y0, y1), (a1, x1, y0, y1), (a0, a1, y0, b0), (a0, a1, b1, y1)) if r[1] - r[0] > .02 and r[3] - r[2] > .02]
def slab(kind, x0, x1, y0, y1, z, hole=None, parent=INT):
    """바닥(floor)이나 천장(ceiling)을 모듈로 깐다."""
    s = -1 if kind == "floor" else 1
    for a0, a1, b0, b1 in rects(x0, x1, y0, y1, hole):
        nx, ny = max(1, round((a1 - a0) / 3)), max(1, round((b1 - b0) / 3.2)); w, l = (a1 - a0) / nx, (b1 - b0) / ny
        for i in range(nx):
            for j in range(ny): P(kind, (a0 + w * (i + .5), b0 + l * (j if s < 0 else j + 1), z), rot=(s * math.pi / 2, 0, 0), scale=(w / 3, 1, l / 3.2), parent=parent, solid=False)
        col(a0, a1, b0, b1, z - .2 if s < 0 else z - .04, z + .028 if s < 0 else z + .2, parent)
def pads(r):
    """문 양쪽 조작판. 문틀 앞면에 붙는다."""
    v = co(K["door"]); m = (abs(v[:, 0] - 1.14) < .1) & (abs(v[:, 2] - 1.3) < .25); d = -float(v[m][:, 1].min()) if m.any() else .2; [P("doorpad", (1.14 * s, -(.06 + d) * s, 1.3), 0 if s > 0 else 180, parent=r, label=f"{r.name}_Pad{int(s > 0)}") for s in (1, -1)]
def leaves(x, y, z, rz=0):
    """미닫이문 한 짝. 열리면 문짝이 벽 속으로 들어간다."""
    r = N(f"Door{len(DOORS)}", None, INT, (x, y, z), (0, 0, rad(rz)), kind="door"); DOORS.append(r); P("door_leaf", (0, 0, 0), parent=r, label=f"Door{len(DOORS) - 1}_R"); P("door_leaf", (0, 0, 0), 180, parent=r, label=f"Door{len(DOORS) - 1}_L"); pads(r)
LIGHTS = dict(warm=(1, .86, .70), white=(.93, .96, 1), cyan=(.45, .85, 1), red=(1, .12, .07), amber=(1, .6, .25), grow=(1, .72, .92))
def lamp(c, x, y, z, power, rng, parent=INT, mode=""): cnt[0] += 1; return N(f"Light.{c}.{cnt[0]}{mode}", None, parent, (x, y, z), scale=(rng, power, 1), kind="light")
def room(x0, x1, y0, y1, z, n, s, e, w, h=3.1, floor=True, ceil=True, hole=None, chole=None, parent=INT):
    """네모 방. n·s·e·w = 앞(+Y)·뒤·오른쪽(+X)·왼쪽 벽 모듈 목록(왼쪽에서 오른쪽, 뒤에서 앞으로)."""
    run((x0, y1), (x1, y1), z, n, h, parent); run((x1, y0), (x0, y0), z, s[::-1], h, parent); run((x1, y1), (x1, y0), z, e[::-1], h, parent); run((x0, y0), (x0, y1), z, w, h, parent)
    if floor: slab("floor", x0, x1, y0, y1, z, hole, parent)
    if ceil: slab("ceiling", x0, x1, y0, y1, z + h, chole, parent)
hg, pl, pp, te, lk, st, D = "wall_hangar", "wall_plain", "wall_pipe", "wall_tech", "locker", "strip", "door"

# ----- 격납고: 두 층이 뚫린 공간
run((-HX, HY), (HX, HY), FL, [hg, hg, D, hg, hg]); run((-HX, HY), (HX, HY), FU, [hg, pp, D, te, hg])
for z, h in ((FL + 3.2, .4), (12.4, .8)):
    run((-HX, HY), (HX, HY), z, [st] * 4, h); run((HX, HY), (HX, -HY), z, [st] * 7, h); run((-HX, -HY), (-HX, HY), z, [st] * 7, h)
run((HX, HY), (HX, -HY), FL, [hg, te, hg, pp, hg, hg, hg]); run((-HX, -HY), (-HX, HY), FL, [hg, hg, pp, hg, te, hg, hg]); run((HX, HY), (HX, -HY), FU, [hg, pl, hg, hg, pl, hg, hg]); run((-HX, -HY), (-HX, HY), FU, [hg, pl, hg, hg, pl, hg, hg])
for x0, x1 in ((1.5, HX), (-HX, -1.5)): [run((x1, -HY), (x0, -HY), z, L, h) for z, L, h in ((FL, [hg, hg], 3.2), (FL + 3.2, [st] * 2, .4), (FU, [hg, pp], 3.2), (12.4, [st] * 2, .8))]
run((1.5, -HY), (-1.5, -HY), FL, [st], 1.2); run((1.5, -HY), (-1.5, -HY), FS, [D]); run((1.5, -HY), (-1.5, -HY), FS + 3.2, [hg], 3.2)
slab("floor", -HX, HX, -HY, HY, FL, HOLE); slab("ceiling", -HX, HX, -HY, HY, 13.2); [P("truss", (0, y, 12.42), 0, (.905, 1, 1), solid=False) for y in (-7.5, -2.5, 2.5, 7.5)]; P("steps", (0, -HY + 1.5 - .06, FL), 180, solid=False); sl = math.atan2(1.2, 1.5); col(-1.0, 1.0, -HY - .1, -HY + 1.82, FL + .42, FL + .52, rot=(-sl, 0, 0)); [col(x - .05, x + .05, -HY, -HY + 1.5, FL, FL + 2.3) for x in (-1.05, 1.05)]
# 배 밑 구멍 둘레 벽: 외피 바닥까지. 램프의 옆면도 같은 방법으로 떼어 낸 외피까지 막는다
def skirt(V, x0, x1, y0, y1, top, parent, off, out=False, seg=.75):
    """사각 둘레를 따라 top에서 V(외피 꼭짓점) 바닥 바로 위까지 판을 두른다. out이면 바깥을 본다."""
    c4 = [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]; E = [(c4[i], c4[(i + 1) % 4]) for i in range(4)]
    for p, q in E:
        if out: p, q = q, p
        p, q = Vector(p), Vector(q); d = (q - p).normalized(); L = (q - p).length; n = round(L / seg)
        for i in range(n):
            c = p + d * L * (i + .5) / n; m = np.abs(V[:, :2] - np.array(c)).max(1) < L / n / 2 + .1; zb = max(4.62, float(np.quantile(V[m][:, 2], .1)) + .05 if m.any() else 5.2)
            if zb < top - .06: P("strip", Vector((c.x, c.y, zb)) - off, math.degrees(math.atan2(d.y, d.x)), (L / n / 3, .3, (top - zb) / .4), parent=parent, solid=False)
HV = co(HULL["hull_mid"]); skirt(HV[HV[:, 2] < FL], HOLE[0] - .03, HOLE[1] + .03, HOLE[2] - .03, HOLE[3] + .03, FL - .04, INT, Vector())
[P("rail", (x, (HOLE[2] + HOLE[3]) / 2 + d * 2.83, FL + .02), 90, (2.8 / 3, 1, 1)) for x in (HOLE[0] - .12, HOLE[1] + .12) for d in (-1, 0, 1)]; [col(x - .05, x + .05, HOLE[2], HOLE[3], 4.65, FL) for x in (HOLE[0] - .05, HOLE[1] + .05)]
# 위층 통로와 계단
CW = HX - .75
for s in (-1, 1):
    [P("catwalk", (s * CW, -HY + 1.5 + 3 * i, FU), -90 * s, solid=False) for i in range(7)]; col(*sorted((s * (CW - .75), s * HX)), -HY, HY, FU - .18, FU); [P("rail", (s * (CW - .75), -HY + 3.25 * (i + .5), FU), 90, (3.25 / 3, 1, 1)) for i in range(6)]
[P("catwalk", (-2.63 + 2.63 * i, HY - .75, FU), 0, (2.63 / 3, 1, 1), solid=False) for i in range(3)]; col(-3.95, 3.95, 9.0, HY, FU - .18, FU); [P("rail", (-2.52 + 3.23 * (i + .5), 9.0, FU), 0, (3.23 / 3, 1, 1)) for i in range(2)]
P("stair", (-3.2, 4.5, FL), solid=False); sl = math.atan2(3.6, 4.5); L = math.hypot(3.6, 4.5) + .3; N("Col.stair", None, INT, (-3.2, 6.75 - .12 - math.sin(sl) * -.05, FL + 1.8 + .10), (sl, 0, 0), (1.14, L, .1), "col"); [N(f"Col.sr{x}", None, INT, (x, 6.75, FL + 2.5), (sl, 0, 0), (.05, L - .5, 1.0), "col") for x in (-3.8, -2.6)]
[P("strip", (s * (HX - .28), -HY + 3 * (i + .5), 11.2), 90 * -s, (1, .6, 1), solid=False) for s in (-1, 1) for i in range(7)]; P("crane", (0, -3.2, 11.75), 0, (.9, 1, 1), label="Crane", solid=False)
# 차량 자리: 램프 정면 = 출동 대기(1번), 앞쪽 오른편 2번, 뒤 왼편 3번. 모두 앞머리를 나갈 길로 두고 사슬로 묶는다. 가운데 차로와 양옆 통로는 비운다
def tie(name, pts):
    t = N("Tie_" + name, None, INT, (0, 0, FL + .03)); [P("chain", (x, y, 0), rz, parent=t, solid=False) for x, y, rz in pts]; return t
def frame(x0, x1, y0, y1, corner=.9):
    """주차 칸: 모서리만 그린 노란 줄."""
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)): P("line", (x + sx * corner / 2, y, FL + .03), 0, (corner, 1, 1), solid=False); P("line", (x, y + sy * corner / 2, FL + .03), 90, (corner, 1, 1), solid=False)
def veh(name, x, y, rz, x0, x1, y0, y1): N("Bay_" + name, None, INT, (x, y, FL + .03), (0, 0, rad(rz)), kind="veh"); frame(x0, x1, y0, y1)
veh("rover", 0, 6.15, 180, -1.85, 1.85, 4.0, 8.4); veh("scout", 4.02, 5.6, 180, 2.6, 5.4, 4.0, 7.2); veh("strider", -3.5, -7.75, 0, -5.3, -1.75, -9.8, -5.8)
tie("rover", ((-1.2, 3.95, 0), (1.2, 3.95, 0), (-1.2, 8.35, 180), (1.2, 8.35, 180))); tie("scout", ((3.2, 3.75, 0), (4.85, 3.75, 0), (3.2, 7.4, 180), (4.85, 7.4, 180))); tie("strider", ((-4.6, -5.75, 180), (-2.4, -5.75, 180), (-4.5, -9.95, 0), (-2.5, -9.95, 0)))
for s in (-1, 1): [P("line", (s * 2.42, y, FL + .03), 90, (1.35, 1, 1), solid=False) for y in np.arange(-4.8, 3.0, 1.55)]; P("beacon", (s * 2.42, 3.25, FL + .03)); P("beacon", (s * 2.42, -5.72, FL + .03))
P("console", (-2.72, 1.6, FL + .03), -90, (.6, 1, .8), label="RampConsole"); P("charger", (2.2, 9.7, FL + .03), 0); P("winch", (-1.75, 9.75, FL + .03), 0)
# 짐은 오른쪽 벽과 뒤 오른편에 모아 묶는다. 왼쪽 벽은 정비 벽
P("container", (4.2, -7.65, FL + .03), 90, (.56, .8, .8)); P("pallet", (4.55, -4.6, FL + .03), 90); P("pallet", (4.55, -2.9, FL + .03), -90, (1, 1, .85)); P("crate", (4.8, -1.35, FL + .03), -86, (.9, .9, .9)); P("crate", (4.75, -1.35, FL + .93), -96, (.7, .7, .7)); P("tank", (4.65, 1.0, FL + .03), -90, (.85, .85, .9)); [P("line", (3.75, y, FL + .03), 90, (1.6, 1, 1), solid=False) for y in (-4.6, -2.8, -1.0, .8)]
P("toolwall", (-5.16, -.6, FL + 1.0), 90); P("bench", (-5.0, -.6, FL + .03), 90, (1, .85, .9)); P("cart", (-4.7, 1.45, FL + .03), 75); P("cylinders", (-5.2, -3.0, FL + .03), 90); P("extinguisher", (-5.2, -4.35, FL + .9), 90); P("hosereel", (5.2, 2.75, FL + 1.1), -90); P("extinguisher", (5.2, 8.6, FL + .9), -90); P("rack", (4.75, 9.0, FL + .03), -90, (.8, .9, .9)); P("stool", (-4.3, -.88, FL + .03))
[P("tray", (s * 4.55, y, FU - .2), 90, solid=False) for s in (-1, 1) for y in (-9, -6, -3, 0, 3, 6)]
[lamp("white", x, y, 11.9, 26, 13) for x in (-3.2, 3.2) for y in (-7.5, 0, 7.5)]; [lamp("warm", s * 4.4, y, 8.2, 9, 8) for s in (-1, 1) for y in (-6, 4)]; lamp("amber", 0, 0, 4.9, 6, 7, mode=".hatch")
# ----- 앞 아래층: 정비소, 창고
room(-BL, BL, 10.62, 17.0, FL, [te, D, pl], [lk, D, pl], [pl, pp], [te, pl]); room(-BL, BL, 17.12, 20.0, FL, [pl, hg, pl], [pl, D, pl], [hg], [hg])
P("machine", (2.75, 14.8, FL + .03), -90); P("bench", (-2.9, 12.55, FL + .03), 90); P("bench", (-2.9, 15.2, FL + .03), 90); P("crate", (2.8, 12.2, FL + .03), -83); P("crate", (2.75, 12.2, FL + 1.03), -96, (.8, .8, .8)); [P("rack", (x, 19.35, FL + .03), 0) for x in (-2.3, 0, 2.3)]; P("crate", (2.9, 17.65, FL + .03), -85, (.7, .7, .7))
P("monitors", (3.42, 12.2, FL + 1.75), -90, solid=False); P("toolwall", (-3.42, 13.8, FL + 1.25), 90, solid=False); P("cart", (-1.78, 16.68, FL + .03), 0); P("stool", (-2.1, 12.22, FL + .03)); P("extinguisher", (1.75, 10.72, FL + .9), 180); [P("tray", (s * 1.5, y, FL + 3.1), 90, solid=False) for s in (-1, 1) for y in (12.2, 15.2)]; P("pallet", (-2.4, 17.95, FL + .03), 90, (.8, .8, .9)); P("cylinders", (3.42, 18.9, FL + .03), -90, (.9, 1, 1))
[lamp("warm", x, 13.8, FL + 2.7, 11, 7) for x in (-2.2, 2.2)]; lamp("white", 0, 18.6, FL + 2.7, 9, 7)
# ----- 앞 위층: 식당·침상, 승강기 홀, 동면실
LY = 17.0; LH = (-1.1, 1.1, LY - 1.1, LY + 1.1); CEIL = FU + 3.1
room(-BU, BU, 10.62, 15.38, FU, [pl, D, te], [pl, D, pl], [pl, pp], [pl, pl]); room(-BU, BU, 15.5, 18.9, FU, [lk, D, pl], [lk, D, pp], [pl, D, pl], [pl], chole=LH); room(-BU, BU, 19.02, 21.7, FU, [te, pp, te], [te, D, te], [pl], [pp])
P("table", (1.95, 13.0, FU + .03), 0); [P("bunk", (-2.85, y, FU + .03), 90) for y in (11.95, 14.15)]; P("galley", (2.3, 10.74, FU + .03), 180); P("clutter", (1.95, 13.0, FU + .03 + TABLE), 0, solid=False); P("shelf", (3.44, 13.6, FU + 1.55), -90, solid=False); P("shelf", (-1.9, 15.27, FU + 1.6), 0, (.8, 1, 1), solid=False); P("duffel", (1.35, 15.0, FU + .03), 20); P("extinguisher", (1.3, 15.27, FU + .9)); P("monitors", (3.44, 14.75, FU + 1.75), -90, (.6, .8, .8), solid=False); P("tray", (0, 13.0, CEIL), 90, solid=False); P("duffel", (-3.1, 17.2, FU + .03), 80); P("monitors", (-3.42, 17.2, FU + 1.7), 90, solid=False); P("stool", (2.3, 19.9, FU + .03)); [P("cryo", (x, 20.9, FU + .03), 0, (1, 1, .97)) for x in (-2.5, -1.25, 0, 1.25, 2.5)]; P("console", (2.85, 19.6, FU + .03), 180 + 60, (.7, .9, .8), solid=False)
[lamp("warm", x, 13.0, FU + 2.7, 10, 7) for x in (-2.2, 2.2)]; lamp("white", -2.8, 17.2, FU + 2.7, 8, 6); lamp("white", 2.8, 17.2, FU + 2.7, 8, 6); lamp("cyan", 0, 20.2, FU + 2.2, 10, 7)
P("strip", (0, 10.6, CEIL + .02), rot=(-math.pi / 2, 0, 0), scale=(2.38, .4, 4.5), solid=False)              # 앞 토막 이음매 홈 밑을 덮는 판
# ----- 옆 에어록(위층 오른쪽): 우주복을 입고, 외판이 접혀 만든 승강판으로 땅에 내린다
AH, TH = 2.5, 1.95; room(3.72, 6.6, 15.7, 18.7, FU, [pl], [pp], [D], [D], AH); room(6.72, SX - .2, SIDE[0] + .02, SIDE[1] - .02, FU, [pl], [pl], [], [], TH); [P("suit", (x, 18.52, FU + .03), 0, (1, 1, .98)) for x in (4.3, 5.25)]; P("cylinders", (4.7, 15.88, FU + .03), 180, (.9, 1, 1)); P("duffel", (5.9, 16.15, FU + .03), 0); P("extinguisher", (5.95, 15.86, FU + 1.0), 180); lamp("white", 5.1, 17.2, FU + 2.2, 8, 6); lamp("amber", 7.2, 17.1, FU + 1.75, 3, 4, mode=".pulse"); P("tray", (5.1, 17.9, FU + AH), 0, (.9, 1, .6), solid=False)
P("doorpad", (7.2, SIDE[1] - .16, FU + 1.3), 0, (1.3, 1, 1.3), label="SidePad"); P("rail", (SX - .3, 17.1, FU + .02), 90, (.55, 1, 1), label="SideGate"); P("line", (SX - .55, 17.1, FU + .03), 90, (1.6, 1.4, 1), solid=False)
SP = N("Side", None, SHIP, (SX, 17.1, FU + .02), kind="side"); SKIN2.transform(Matrix.Translation(-Vector((SX, 17.1, FU + .02)))); N("Side_Skin", named(SKIN2, "side_skin"), SP); SH = SIDE[3] - SIDE[2]
P("floor", (-.05, 0, 0), -90, (1.76 / 3, 1, SH / 3.2), SP, solid=False)
N("Col.side", None, SP, (0, 0, SH / 2), scale=(.1, 1.76, SH), kind="col"); P("line", (-.06, 0, SH - .1), rot=(Matrix(((0, 0, -1), (1, 0, 0), (0, -1, 0)))).to_quaternion(), scale=(1.7, 1.4, 1), parent=SP, solid=False)
# ----- 승강로와 함교
for (p, q) in (((LH[0], LH[3]), (LH[1], LH[3])), ((LH[1], LH[2]), (LH[0], LH[2])), ((LH[1], LH[3]), (LH[1], LH[2])), ((LH[0], LH[2]), (LH[0], LH[3]))): [run(p, q, CEIL + .2 + i * 3.2, [pl], 3.2) for i in range(2)]
lamp("white", 0, LY, 15.6, 5, 5); LIFT = N("Lift", None, INT, (0, LY, FB), kind="lift", data=FU + .22); P("lift", (0, 0, 0), 180, (1.06, 1.06, 1), parent=LIFT, solid=False, label="Lift_Deck"); col(-1.06, 1.06, -1.06, 1.06, -.18, .015, LIFT); [col(x - .03, x + .03, -.78, .78, 0, 1.05, LIFT) for x in (-1.0, 1.0)]
BX, B0, B1 = 2.0, 15.4, 20.8; room(-BX, BX, B0, B1, FB, ["window", "window"], ["wall_low", "wall_low"], ["wall_low", "window"], ["wall_low", "window"], 2.14, hole=LH)
P("helm", (0, 20.15, FB + .03), 0); [P("chair", (x, 19.05, FB + .03), 180, solid=False) for x in (-.75, .75)]; lamp("white", 0, 18.6, FB + 2.0, 5, 5); lamp("red", 0, 15.6, FB + 2.0, 4, 6, mode=".pulse"); lamp("cyan", 0, 19.6, FB + 1.75, 2, 3.5)
[P("rail", (s * 1.18, LY, FB + .02), 90, (.74, 1, .9)) for s in (-1, 1)]; P("rail", (0, LY - 1.18, FB + .02), 0, (.72, 1, .9))
P("pedestal", (2.05, 15.95, FU + .03), 0, label="CallLow"); P("pedestal", (-1.62, 18.55, FB + .03), 90, label="CallHigh")
P("rail", (0, LY + 1.18, FB + .02), 0, (.72, 1, .9), label="LiftGate")                                    # 승강기가 아래에 있을 때만 올라오는 난간
lo, hi = DIM["helm"]; [N(f"Btn.{n}", None, INT, (x, 20.15 + (lo[1] + hi[1]) / 2, FB + .75), scale=(1.1, hi[1] - lo[1] + .08, .8), kind="btn") for n, x in (("deploy", -.56), ("test", .56))]   # 조종대 왼쪽 = 비상 정착, 오른쪽 = 외부 장비 점검
# ----- 뒤: 동력실(두 층 높이), 재생·수경 구역
R0, R1 = -19.5, -10.62
room(-RX, RX, R0, R1, FS, [te, D, pp], [pp, D, te], [pp, te, pp], [pp, te, pp], 3.2, ceil=False); [run(p, q, FS + 3.2, [st] * 3, .3) or run(p, q, FS + 3.5, [hg] * 3, 1.5) for p, q in (((-RX, R1), (RX, R1)), ((RX, R0), (-RX, R0)), ((RX, R1), (RX, R0)), ((-RX, R0), (-RX, R1)))]; slab("ceiling", -RX, RX, R0, R1, FS + 5.0)
P("reactor", (0, -15.1, FS + .03), 180, (1.0, 1.0, .91), label="Reactor"); lamp("cyan", 0, -12.6, FS + 3.0, 22, 9); lamp("cyan", 0, -17.6, FS + 3.0, 16, 9); [lamp("white", s * 3.2, -15, FS + 4.4, 10, 9) for s in (-1, 1)]; [P("console", (s * 3.55, -17.6, FS + .03), -90 * s, (.8, .8, .9)) for s in (-1, 1)]
room(-3.6, 3.6, -26.0, -19.62, FS, [pl, D, pl], [pp, pp], [pl, pl], [pl, pl]); [P("planter", (3.0, y, FS + .03), -90) for y in (-21.2, -23.7)]; P("planter", (0.0, -23.4, FS + .03), 90); [P("tank", (-2.75, y, FS + .03), 90, (.9, .9, .9)) for y in (-21.2, -23.0, -24.8)]
[lamp("grow", 1.6, y, FS + 2.4, 8, 6) for y in (-21.4, -24.2)]; lamp("white", -1.6, -22.6, FS + 2.8, 8, 6)
# 문짝: 맞붙은 두 문틀 사이
for y, z in ((10.56, FL), (17.06, FL), (10.56, FU), (15.44, FU), (18.96, FU), (-10.56, FS), (-19.56, FS)): leaves(0, y, z)
leaves(3.66, 17.2, FU, 90); leaves(6.66, 17.2, FU, 90); DOORS[-1].scale = (1, 1, AH / 3.2)

# ----- 배 밑 램프: 떼어 낸 외피가 그대로 바깥 면이 된다
hy = HOLE[3] - .02; RAMP = N("Ramp", None, SHIP, (0, hy, FL - .06), kind="ramp"); HATCH.transform(Matrix.Translation(-Vector((0, hy, FL - .06)))); N("Ramp_Skin", named(HATCH, "ramp_skin"), RAMP)
RL, RW = HOLE[3] - HOLE[2] - .05, HOLE[1] - HOLE[0] - .1                                  # 램프 길이와 폭
for i in range(2):
    for j in range(3): P("floor", ((i - .5) * RW / 2, -.02 - RL / 3 * j, .05), parent=RAMP, rot=(-math.pi / 2, 0, math.pi), scale=((RW / 2 - .02) / 3, 1, (RL / 3 - .02) / 3.2), solid=False)
[P("line", (s * (RW / 2 - .08), -RL * (k + .5) / 4, .082), 90, (RL / 4 - .3, 1, 1), parent=RAMP, solid=False) for s in (-1, 1) for k in range(4)]
skirt(co(HATCH) + np.array((0, hy, FL - .06)), HOLE[0] + .09, HOLE[1] - .09, HOLE[2] + .09, HOLE[3] - .09, FL - .02, RAMP, Vector((0, hy, FL - .06)), True)
EXTN = N("Ramp_Ext", None, RAMP, (0, 3.9 - RL, -.06), kind="rampext"); [P("plank", (0, -1.3 * i, 0), 180, (1.25, 1.3 / 1.5, 1), parent=EXTN, solid=False) for i in range(3)]; N("Col.ramp", None, RAMP, (0, -RL / 2 - .02, 0), scale=(RW - .02, RL, .12), kind="col"); N("Col.rext", None, EXTN, (0, -1.95, -.05), scale=(3.8, 3.9, .1), kind="col")
P("hatch_in", (1.04, -.12, .02), 0, parent=HD, solid=False); N("Col.hdoor", None, HD, (1.04, 0, 1.53), scale=(2.0, .2, 3.05), kind="col")
# ----- 거주 모듈 안: 문 앞면부터 뒤까지 한 칸
HB = HF + .06; fy = face - .82; room(-3.0, 3.0, -6.1, fy, HB, [], [te, pl], [pl, pp, pl, pl], [pl, pl, te, pl], parent=HAB); run((-3.0, fy), (3.0, fy), HB, [pl, D, pl], parent=HAB)
[P("bunk", (s * 2.3, y, HB + .03), -90 * s, (1, 1, 1), parent=HAB) for s in (-1, 1) for y in (-4.6, -2.2)]; P("table", (0, 1.2, HB + .03), 90, (.85, .8, 1), parent=HAB); P("rack", (2.45, 3.3, HB + .03), -90, (.9, .8, 1), parent=HAB); P("planter", (-2.45, 3.4, HB + .03), 90, (.9, .8, 1), parent=HAB); [lamp("warm", 0, y, HB + 2.7, 11, 7, HAB) for y in (-3.6, 2.6)]
run((1.5, fy + .12), (-1.5, fy + .12), HB, [D], 3.1, HAB); dy = (face - .16 - fy - .12); [P("jamb", (sx * 1.1, fy + .12 + dy / 2, HB - .03), -90 * sx, (dy / .8, 1, .985), HAB, solid=False) for sx in (-1, 1)]; P("jamb", (-1.12, fy + .12 + dy / 2, HB + 3.1), rot=(Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_quaternion()), scale=(dy / .8, 1, .7), parent=HAB, solid=False)
col(-1.05, 1.05, fy, face, HB - .2, HB + .028, HAB); P("floor", (0, fy - .02, HB), rot=(-math.pi / 2, 0, 0), scale=(.72, 1, (face - fy - .14) / 3.2), parent=HAB, solid=False)
q = co(HR.data); ta = math.atan2(-float(q[:, 2].min()), float(q[:, 1].max())); print("S 발판 처음 기울기", round(math.degrees(ta), 1), "길이", round(math.hypot(q[:, 2].min(), q[:, 1].max()), 2)); E = N("Hab_Slide", None, HR, (0, 0, 0), (-ta, 0, 0), kind="habslide", data=ta)
for i in range(2): E = N(f"Hab_Ext{i}", None, E, (0, .45 if i == 0 else 0, -.1 if i == 0 else -.05), kind="habext"); P("plank", (0, 0, 0), 0, (.95 - .06 * i, .98, 1), parent=E)
q0 = co(HR.data); N("Col.hramp", None, E.parent.parent, (0, .6, -.04), scale=(2.6, 1.2, .1), kind="col")
hb = co(HULL["hab_body"]); sd = hb[(abs(hb[:, 1]) < 4) & (hb[:, 2] > 2.5) & (hb[:, 2] < 5)]; X1 = float(np.quantile(abs(sd[:, 0]), .9)); Y0 = float(hb[(abs(hb[:, 0]) < 2) & (hb[:, 2] > 2.5) & (hb[:, 2] < 5)][:, 1].min()); print("S 거주 바깥 옆", round(X1, 2), "뒤", round(Y0, 2))
for x0, x1, y0, y1 in ((3.2, X1, Y0, face), (-X1, -3.2, Y0, face), (-3.2, 3.2, Y0, -6.3), (1.15, 3.2, fy + .3, face), (-3.2, -1.15, fy + .3, face)): col(x0, x1, y0, y1, 1.3, HB + 3.2, HAB)
lo = co(parts["hab"][0].data); ft = lo[lo[:, 2] < .12]; FEET = [ft[(np.sign(ft[:, 0]) == sx) & (np.sign(ft[:, 1]) == sy)].mean(0) for sx in (-1, 1) for sy in (-1, 1)]; print("S 거주 발", [f.round(2).tolist() for f in FEET])
for i, f in enumerate(FEET): P("anchor", (f[0], f[1], 1.15), parent=HAB, label=f"Hab_Anchor{i}", solid=False)

for i, (sx, y) in enumerate(((-1, -4.2), (-1, 3.6), (1, -4.2), (1, 3.6))): P("jet", (sx * 4.6, y, 1.25), rot=(0, rad(-28 * sx), 0), parent=HAB, label=f"Hab_Jet{i}", solid=False)
# ---------- 내보내기 ----------
bpy.context.view_layer.update(); nodes = []
def walk(o):
    q = o.rotation_quaternion; s = o.scale; l = o.location; nodes.append(dict(name=o.name, mesh=o.data.name if o.data else "", parent=o.parent.name if o.parent else "", kind=o["kind"], data=float(o["data"]), pos=dict(x=-l.x, y=l.z, z=-l.y), rot=dict(x=q.x, y=-q.z, z=q.y, w=q.w), scale=dict(x=s.x, y=s.z, z=s.y))); [walk(c) for c in o.children]
walk(SHIP); json.dump(dict(nodes=nodes, joints=[dict(name=n, y=p.y, z=p.z) for n, p in J.items()], habFloor=HB, meshes=[dict(name=n, mats=[m.materials[i].name.split(".")[0] if m.materials[i] else "" for i in sorted({p.material_index for p in m.polygons})]) for n, m in list(HULL.items()) + list(K.items())], habFace=float(face), rampTilt=ta, rampLen=RL, hatchY=hy), open(f"{OUT}/ship.json", "w", encoding="utf-8"), ensure_ascii=False)
for fn, ms in (("ship_hull", HULL), ("ship_kit", K)):
    bpy.ops.object.select_all(action="DESELECT"); tmp = []
    for n, m in ms.items(): o = bpy.data.objects.new("M_" + n, m); scn.collection.objects.link(o); o.select_set(True); tmp.append(o)
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{fn}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP"); [bpy.data.objects.remove(o) for o in tmp]
print("S 물체", len(nodes), "외형 삼각형", sum(len(m.polygons) for m in HULL.values()), "모듈 삼각형", sum(len(p.vertices) - 2 for m in K.values() for p in m.polygons)); bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/ship.blend")
