"""불시착한 우주선(한 덩어리, 길이 43m, 거주 모듈을 떼어 낸 거치대가 등에 있다), 외판 조각, 짐, 중계탑을 Blender로 만든다. 크레딧을 쓰지 않는다.
사용: blender -b --python crash_to_unity.py -- 재질폴더(ambientCG 풀린 곳) 출력폴더 [미리보기 폴더]
앞쪽 +Y, 위 +Z, 단위 m. 재질 이름은 Unity 쪽 RegionBuilder가 이어 붙인다.
ShipPaint(칠 벗겨진 외장), ShipBurnt(그을린 강판), ShipHazard(경고 줄무늬), 나머지는 Prototype 재질 이름."""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix, noise
a = sys.argv[sys.argv.index("--") + 1:]; TEX, out = [os.path.abspath(x) for x in a[:2]]; view = os.path.abspath(a[2]) if len(a) > 2 else None
os.makedirs(out, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene; rnd = random.Random(4)
COL = dict(EmissiveCyan=(.1, .9, 1, 0, .4), DarkMetal=(.07, .072, .078, .85, .45), BareMetal=(.5, .5, .52, 1, .34), Brass=(.62, .44, .19, 1, .36), HullLight=(.25, .255, .25, .1, .55), Rubber=(.018, .018, .02, 0, .8), Glass=(.02, .03, .035, .3, .08), EmissiveAmber=(.9, .4, .05, 0, .4), EmissiveRed=(.9, .05, .03, 0, .4))
SRC = dict(ShipPaint=("PaintedMetal012", (.36, .31, .21)), ShipBurnt=("MetalPlates013", (.75, .72, .70)), ShipHazard=("PaintedMetal016", (.9, .85, .8)))
MAT = {}
def mat(n):
    if n in MAT: return MAT[n]
    m = MAT[n] = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    if n in SRC:
        s, t = SRC[n]
        def img(k, cs):
            x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(f"{TEX}/{s}/{s}_2K-JPG_{k}.jpg", check_existing=True); x.image.colorspace_settings.name = cs; return x.outputs[0]
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1; nt.links.new(img("Color", "sRGB"), mx.inputs[6]); mx.inputs[7].default_value = (*t, 1); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        nt.links.new(img("Roughness", "Non-Color"), b.inputs["Roughness"]); nt.links.new(img("Metalness", "Non-Color"), b.inputs["Metallic"]); nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(img("NormalGL", "Non-Color"), nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    else:
        c = COL[n]; b.inputs["Base Color"].default_value = (*c[:3], 1); b.inputs["Metallic"].default_value = c[3]; b.inputs["Roughness"].default_value = c[4]
        if n.startswith("Emis"): b.inputs["Emission Color"].default_value = (*c[:3], 1); b.inputs["Emission Strength"].default_value = 6
    return m
def obj(me, name="o"): o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); return o
def active(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
def fin(o, m, bevel=.02):
    if m: o.data.materials.clear(); o.data.materials.append(mat(m))
    active(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel: q = o.modifiers.new("b", "BEVEL"); q.width = bevel; q.segments = 1; q.limit_method = "ANGLE"; q.angle_limit = math.radians(40); bpy.ops.object.modifier_apply(modifier="b")
    return o
def box(c, s, m="DarkMetal", bevel=.02, rot=(0, 0, 0)): bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.object; o.scale = s; return fin(o, m, bevel)
def bar(p, q, r, m="BareMetal", n=8):
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(q - p).length, vertices=n, location=(p + q) / 2); o = bpy.context.object; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (q - p).to_track_quat("Z", "Y"); return fin(o, m, 0)
def cable(pts, r=.035, m="Rubber"):
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 1; c.resolution_u = 5; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 3
    for k, p in enumerate(pts): s.points[k].co = (*p, 1)
    o = obj(c); active(o); bpy.ops.object.convert(target="MESH"); return fin(bpy.context.object, m, 0)

# ---------- 선체: 단면을 이어 만든 두꺼운 껍데기. 불시착했지만 한 덩어리다 ----------
# 옛 우주선(29m)을 길이 1.5배, 폭과 높이 1.3배로 키웠다. 바닥은 z=.05에서 평평하다.
SY, SW = 1.5, 1.3
SEC = [(y * SY, w * SW, h * SW, h * SW / 2 + .05) for y, w, h in ((-15, 5.6, 4.6), (-12, 6.8, 5.3), (-6, 7.2, 5.5), (2, 7.2, 5.5), (6, 6.9, 5.3), (9, 6.0, 4.6), (11.5, 4.6, 3.4), (13.2, 2.8, 1.9), (13.8, 1.2, .9))]
Y0, Y1, FZ, DOOR = -22.5, 20.7, 1.1, (6.6, 9.2)                                           # 꼬리, 코, 바닥 높이, 왼쪽(-X) 문 구간
TILT = -math.atan2(1.25, 34.0); DZ = -(-14 * math.sin(TILT) - 1.2 * math.cos(TILT))         # 뒷다리(y=-14, z=-1.2)와 코 밑(y≈20)이 땅에 닿게 기운다. Unity RegionBuilder.ShipPoint와 같은 식
def sec(y): ys = [s[0] for s in SEC]; return [float(np.interp(y, ys, [s[k] for s in SEC])) for k in (1, 2, 3)]
def pt(y, t, off=0.0):
    w, h, z = sec(y); e = .52; c, s = math.cos(t), math.sin(t); x = math.copysign(abs(c) ** e, c) * (w / 2 + off); zz = math.copysign(abs(s) ** e, s) * (h / 2 + off); return Vector((x, y, z + zz))
def hullx(y, z):
    """높이 z에서 왼쪽 외판의 x"""
    best = min((abs(pt(y, t).z - z), pt(y, t).x) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 400)); return best[1]
def door_hole(c): return c.x < -1.5 and DOOR[0] < c.y < DOOR[1] and FZ - .15 < c.z < FZ + 2.5
def shell(y0, y1, n=64, dy=.5):
    ys = np.arange(y0, y1 + 1e-6, dy); bm = bmesh.new(); V = [[bm.verts.new(pt(y, 2 * math.pi * k / n)) for k in range(n)] for y in ys]
    for i in range(len(ys) - 1):
        for k in range(n):
            q = (V[i][k], V[i + 1][k], V[i + 1][(k + 1) % n], V[i][(k + 1) % n]); c = sum((v.co for v in q), Vector()) / 4
            if door_hole(c): continue
            t = 2 * math.pi * (k + .5) / n; f = bm.faces.new(q)
            f.material_index = 1 if math.sin(t) < -.82 + .12 * noise.noise(Vector((c.y * .3, k * .2, 5))) or c.y < -19.5 + 2.2 * noise.noise(Vector((k * .3, 1, 2))) or (c.y > 17 and math.sin(t) < -.3) else 0
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); o = obj(me); [me.materials.append(mat(x)) for x in ("ShipPaint", "ShipBurnt", "DarkMetal")]
    m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .2; m.offset = -1; m.material_offset = 2; m.material_offset_rim = 2; active(o); bpy.ops.object.modifier_apply(modifier="t"); return o
def plate(y, t, ly, lt, h=.07, m="ShipPaint"):
    """선체 곡면에 붙는 덧판"""
    ny, nt = max(2, int(ly / .5)), max(2, int(lt / .12)); bm = bmesh.new()
    G = [[[bm.verts.new(pt(y + ly * (i / ny - .5), t + lt * (k / nt - .5), o)) for k in range(nt + 1)] for i in range(ny + 1)] for o in (-.02, h)]
    for i in range(ny):
        for k in range(nt): bm.faces.new((G[1][i][k], G[1][i + 1][k], G[1][i + 1][k + 1], G[1][i][k + 1]))
    E = [(0, k) for k in range(nt + 1)] + [(i, nt) for i in range(1, ny + 1)] + [(ny, k) for k in range(nt - 1, -1, -1)] + [(i, 0) for i in range(ny - 1, 0, -1)]
    for q in range(len(E)): (i, k), (u, v) = E[q], E[(q + 1) % len(E)]; bm.faces.new((G[0][i][k], G[0][u][v], G[1][u][v], G[1][i][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); return fin(obj(me), m, .02)
def rib(y, depth=.3, m="DarkMetal", t0=0, t1=2 * math.pi, n=48):
    P = [(pt(y - .08, t0 + (t1 - t0) * k / n, -.2), pt(y + .08, t0 + (t1 - t0) * k / n, -.2), pt(y + .08, t0 + (t1 - t0) * k / n, -.2 - depth), pt(y - .08, t0 + (t1 - t0) * k / n, -.2 - depth)) for k in range(n + 1)]; bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in P]
    for k in range(n):
        for j in range(4): bm.faces.new((V[k][j], V[k + 1][j], V[k + 1][(j + 1) % 4], V[k][(j + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("r"); bm.to_mesh(me); bm.free(); return fin(obj(me), m, 0)
def join(L, name, M=None):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = name
    if M is not None: o.data.transform(M)
    bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")                 # 상자 투영 UV(한 장이 3m)
    for f in bm.faces:
        n = f.normal; k = max(range(3), key=lambda i: abs(n[i])); u, v = ((1, 2), (0, 2), (0, 1))[k]
        if k == 0: u, v = 1, 2
        for l in f.loops: l[uv].uv = (l.vert.co[u] / 3, l.vert.co[v] / 3)
    bm.to_mesh(o.data); bm.free(); active(o); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38)); return o
def nozzle(c, r):
    prof = [(0, r * .62), (-.5, r * .7), (-1.3, r * .92), (-2.1, r * 1.05)]; bm = bmesh.new(); n = 28
    V = [[bm.verts.new((c[0] + q * math.cos(2 * math.pi * k / n), c[1] + y, c[2] + q * math.sin(2 * math.pi * k / n))) for k in range(n)] for y, q in prof]
    for i in range(3):
        for k in range(n): bm.faces.new((V[i][k], V[i][(k + 1) % n], V[i + 1][(k + 1) % n], V[i + 1][k]))
    bm.faces.new(V[0]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("n"); bm.to_mesh(me); bm.free(); o = obj(me); m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .1; m.offset = 0; active(o); bpy.ops.object.modifier_apply(modifier="t"); o = fin(o, "ShipBurnt", 0)
    L = [o]
    for k in range(10): t = 2 * math.pi * k / 10; L.append(bar((c[0] + math.cos(t) * r * .8, c[1] + .1, c[2] + math.sin(t) * r * .8), (c[0] + math.cos(t) * r * 1.02, c[1] - 1.7, c[2] + math.sin(t) * r * 1.02), .05, "Brass", 6))
    return L
def dish(c, d, r):
    n = 24; bm = bmesh.new(); R = Vector(d).normalized().to_track_quat("Z", "Y").to_matrix(); V = [[bm.verts.new(R @ Vector((q * r * math.cos(2 * math.pi * k / n), q * r * math.sin(2 * math.pi * k / n), q * q * r * .38)) + Vector(c)) for k in range(n)] for q in (.12, .4, .7, 1)]
    for i in range(3):
        for k in range(n): bm.faces.new((V[i][k], V[i][(k + 1) % n], V[i + 1][(k + 1) % n], V[i + 1][k]))
    bm.faces.new(V[0]); me = bpy.data.meshes.new("d"); bm.to_mesh(me); bm.free(); o = obj(me); m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .07; active(o); bpy.ops.object.modifier_apply(modifier="t"); e = Vector(c) + R @ Vector((0, 0, r * .8)); return [fin(o, "HullLight", 0), bar(c, e, .05)] + [bar(Vector(c) + R @ Vector((r * .9 * math.cos(t), r * .9 * math.sin(t), r * .31)), e, .025, "BareMetal", 5) for t in (0, 2.1, 4.2)]
parts = []

L = [shell(Y0, Y1)]
# 바닥, 늑골, 문틀
L += [box((0, -.5, FZ), (6.0, 33, .14), "DarkMetal")] + [box((s * 1.3, -.5, FZ + .08), (.08, 33, .03), "ShipHazard", 0) for s in (-1, 1)] + [rib(y) for y in range(-16, 17, 3) if not DOOR[0] - .5 < y < DOOR[1] + .5]
dx = hullx((DOOR[0] + DOOR[1]) / 2, FZ + .2); dm = (DOOR[0] + DOOR[1]) / 2; dl = DOOR[1] - DOOR[0]
L += [box(((-2.9 + dx - .35) / 2, dm, FZ), (abs(dx - .35 + 2.9), dl, .14), "DarkMetal"), box((dx - .1, dm, FZ + .09), (.5, dl - .2, .04), "ShipHazard", 0)]
L += [box((dx + .05, y, FZ + 1.25), (.55, .26, 2.7), "ShipHazard", .03) for y in (DOOR[0] - .12, DOOR[1] + .12)] + [box((dx + .05, dm, FZ + 2.62), (.55, dl + .5, .3), "DarkMetal", .03)]
L += [box((dx - .12, DOOR[1] + 1.45, FZ + 1.25), (.14, 2.5, 2.5), "ShipPaint", .03), box((dx - .2, DOOR[1] + .55, FZ + 1.8), (.04, .12, .5), "EmissiveRed", .005)]      # 옆으로 밀려 열린 문짝
# 조종실: 경고가 뜬 화면, 의자 둘, 앞 유리
L += [box((0, 16.1, FZ + .55), (4.6, 1.0, 1.1), "DarkMetal", .05)] + [box((x, 15.75, FZ + 1.3), (1.15, .06, .72), "EmissiveRed", .01, (-.55, 0, 0)) for x in (-1.55, 0, 1.55)] + [box((x, 15.62, FZ + .98), (.5, .04, .12), "EmissiveAmber", .005, (-.55, 0, 0)) for x in (-2.0, .5, 1.9)]
for s in (-1, 1): L += [box((s * 1.0, 13.6, FZ + .5), (.75, .75, .16), "Rubber", .04), box((s * 1.0, 13.2, FZ + 1.05), (.75, .14, 1.1), "Rubber", .05), bar((s * 1.0, 13.6, FZ), (s * 1.0, 13.6, FZ + .45), .07)]
L += [plate(17.6, 1.57 + s * .44, 2.6, .4, .05, "Glass") for s in (-1, 0, 1)] + [plate(y, 1.57, .16, 1.4, .12, "DarkMetal") for y in (16.2, 19.0)]
# 객실: 사물함, 벤치, 비상등, 질량 변환 제작기(뒤쪽)
L += [box((2.55, y, FZ + 1.15), (.8, 1.7, 2.3), "HullLight", .05) for y in (-11, -8, -5, -2, 1, 4)] + [box((2.13, y, FZ + 1.7), (.04, .5, .14), "EmissiveAmber", .005) for y in (-11, -5, 1)]
L += [box((-2.6, y, FZ + .32), (.8, 3.2, .5), "HullLight", .05) for y in (-9, -4.5, .5)] + [box((-2.95, y, FZ + .95), (.14, 3.2, .9), "Rubber", .05) for y in (-9, -4.5, .5)]
L += [box((s * 1.45, y, 6.55), (.16, 1.6, .06), "EmissiveRed", 0) for s in (-1, 1) for y in (-12, -6, 0, 6, 12)]
L += [bar((0, -14, FZ), (0, -14, FZ + 2.6), .95, "DarkMetal", 28), bar((0, -14, FZ + 1.15), (0, -14, FZ + 1.3), 1.0, "EmissiveCyan", 28), bar((0, -14, FZ + 2.6), (0, -14, 6.9), .35, "Brass", 16)]
L += [box((0, -17.3, 3.6), (7.6, .24, 5.6), "HullLight", .04), box((0, -17.15, FZ + 1.2), (1.4, .1, 2.4), "DarkMetal", .04), box((0, -17.08, FZ + 2.5), (1.0, .06, .1), "ShipHazard", 0)]
# 외판 덧판
L += [plate(y, t, ly, lt) for y, t, ly, lt in ((3.3, 1.57, 3.9, .9), (7.8, 1.57, 3.3, .8), (3.6, .35, 3.6, .42), (8.1, .3, 3.9, .45), (3.6, 2.8, 3.6, .42), (8.1, 2.85, 3.9, .45), (12.3, .8, 2.4, .5), (12.3, 2.34, 2.4, .5), (2.0, -.45, 6.3, .3), (-1.5, 3.6, 5.0, .3),
                                          (-10.8, 1.57, 4.2, .9), (-16.2, 1.57, 4.5, .9), (-11.1, .35, 4.5, .42), (-16.5, .3, 4.5, .42), (-11.1, 2.8, 4.5, .42), (-16.5, 2.85, 4.5, .42))]
L += [plate(y, t, ly, lt, .1, "ShipHazard") for y, t, ly, lt in ((11.1, 1.57, .6, 1.5), (1.0, .6, .5, .5), (1.0, 2.54, .5, .5), (-20.0, 1.57, .6, 2.4))]
for s in (-1, 1):
    x = hullx(1.5, 3.4) * -s
    L += [box((x + s * .35, 1.5, 3.4), (.9, 4.6, 1.6), "ShipPaint", .12), box((x + s * .82, 1.5, 3.4), (.1, 3.6, .9), "DarkMetal", .02)] + [box((x + s * .87, -.1 + k * .55, 3.4), (.08, .12, .84), "BareMetal", 0) for k in range(7)]
    L += [bar((s * 4.35, -10, 5.7), (s * 4.25, 9, 5.65), .1, "Brass"), bar((s * 4.4, -10, 6.0), (s * 4.3, 9, 5.95), .07, "BareMetal")]
# 날개: 오른쪽은 멀쩡하고, 왼쪽은 착륙 때 긁혀 아래로 휘었다
L += [box((7.6, -5, 3.0), (5.4, 6.2, .5), "ShipPaint", .08, (0, -.08, 0)), box((10.2, -5, 3.2), (.5, 6.0, .55), "ShipHazard", .06, (0, -.08, 0)), box((10.3, -2.2, 3.25), (.3, .3, .3), "EmissiveAmber", .02)]
L += [box((-6.6, -5.4, 2.55), (3.6, 5.6, .5), "ShipBurnt", .08, (0, -.3, .06)), box((-8.3, -5.6, 2.0), (.5, 4.8, .5), "ShipBurnt", .06, (0, -.3, .06))]
# 엔진: 노즐 셋, 그을린 뒷면, 꼬리 날개
L += [box((0, -22.4, 3.9), (6.4, .4, 5.4), "DarkMetal", .1)] + sum([nozzle((x, Y0, z), r) for x, z, r in ((-2.1, 3.0, 1.5), (2.1, 3.0, 1.5), (0, 5.6, 1.05))], [])
L += [box((0, -20.4, 8.0), (.45, 3.8, 3.2), "ShipPaint", .06, (-.25, 0, 0)), box((0, -21.2, 9.3), (.5, 1.4, .3), "ShipHazard", .05, (-.25, 0, 0)), box((0, -20.8, 9.7), (.2, .2, .2), "EmissiveRed", .02)]
# 등 위 거주 모듈 거치대: 모듈은 떼어 냈고, 고정 집게가 벌어져 있다
L += [box((0, -9, 7.22), (3.4, 14, .12), "HullLight", .03)] + [box((s * 1.7, -9, 7.4), (.5, 14, .4), "DarkMetal", .04) for s in (-1, 1)]
L += [box((s * 2.5, y, 7.45), (1.2, 1.4, .5), "ShipHazard", .04) for s in (-1, 1) for y in (-14, -9, -4)] + [box((s * 3.25, y, 8.2), (.35, .8, 1.9), "BareMetal", .03, (0, s * .65, 0)) for s in (-1, 1) for y in (-14, -9, -4)]
L += [cable([(0, -2.6, 7.3), (.4, -2.2, 7.9), (.9, -1.9, 8.1), (1.4, -2.1, 7.6)], .08), cable([(-.6, -2.6, 7.3), (-.9, -2.1, 7.7), (-1.5, -1.8, 7.5)], .06)]
# 등 앞쪽 통신 장비: 돛대가 꺾이고 접시가 떨어져 걸렸다
L += [bar((-.8, 7, 7.0), (-.8, 7, 9.6), .13), bar((-.8, 7, 9.5), (.6, 8.2, 10.3), .09), box((.6, 8.2, 10.3), (.16, .16, .16), "EmissiveAmber", .01)] + dish((1.8, 8.8, 7.75), (.5, .3, .8), 1.6)
L += [bar((x, y, 6.9), (x + .05, y + .1, 7.7), .045) for x, y in ((1.4, 4.0), (-1.6, 3.2), (.3, 11.0))] + [cable([(-.8, 7.2, 8.8), (-.4, 7.6, 8.2), (.2, 8.1, 7.9)], .04)]
# 착륙 다리: 뒤 두 개는 섰고, 앞 다리는 부러졌다
for s in (-1, 1):
    L += [bar((s * 3.3, -14, 1.4), (s * 3.3, -14, .3), .38, "DarkMetal", 16), bar((s * 3.3, -14, .4), (s * 3.55, -14.3, -1.0), .2), bar((s * 2.6, -12.6, .6), (s * 3.45, -14.2, -.6), .1, "Brass"), box((s * 3.6, -14.3, -1.1), (1.7, 2.1, .2), "DarkMetal", .05), box((s * 3.6, -14.3, -.95), (1.3, 1.6, .12), "ShipHazard", .03)]
    L += [box((s * 4.1, -14, .4), (.1, 2.4, 1.1), "ShipPaint", .02, (0, s * .4, 0))]
L += [bar((0, 15.6, .25), (.2, 18.2, .12), .18), bar((.2, 18.2, .12), (-.3, 19.2, .1), .12), box((.8, 16.5, .3), (.08, 2.0, 1.0), "ShipPaint", .02, (.5, .8, 0))]
L += [box((x, y, z), (.22, .22, .22), m, .02) for x, y, z, m in ((10.4, -7.9, 3.0, "EmissiveAmber"), (0, 20.3, 1.0, "EmissiveRed"))]
M = Matrix.Translation((0, 0, DZ)) @ Matrix.Rotation(TILT, 4, "X")
parts.append(join(L, "Ship", M))
print("C 기울기(도)", round(math.degrees(TILT), 3), "DZ", round(DZ, 3), "문 외판 x", round(dx, 3))

# ---------- 떨어져 나간 외판 조각, 짐 ----------
rnd = random.Random(4)
for k in range(3):
    y, t = rnd.uniform(-12, 6), rnd.uniform(.3, 2.8); o = plate(y, t, rnd.uniform(1.4, 2.6), rnd.uniform(.3, .6), .1, ("ShipBurnt", "ShipPaint")[k % 2]); bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts: v.co += Vector([noise.noise(v.co * .8 + Vector((i * 7, k, 0))) for i in range(3)]) * .3
    bm.to_mesh(o.data); bm.free(); c = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices); nrm = (pt(y, t, 1) - pt(y, t)).normalized(); parts.append(join([o], f"DebrisPanel{k}", nrm.rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4() @ Matrix.Translation(-c)))
L = [box((0, 0, .5), (1.4, 1.0, 1.0), "ShipPaint", .06)] + [box((s * .55, 0, .5), (.12, 1.06, 1.06), "DarkMetal", .02) for s in (-1, 1)] + [box((0, -.52, .6), (.5, .05, .2), "ShipHazard", 0)]
parts.append(join(L, "Crate"))
L = [bar((0, 0, 0), (0, 0, 1.5), .5, "Brass", 20), bar((0, 0, -.06), (0, 0, .08), .54, "DarkMetal", 20), bar((0, 0, 1.42), (0, 0, 1.56), .54, "DarkMetal", 20), bar((0, 0, 1.5), (0, 0, 1.75), .12)]
parts.append(join(L, "Tank"))

# ---------- 중계탑: 48m 철탑, 접시 하나는 매달려 있다 ----------
TH = 46; L = []; W = lambda z: 3.6 * (1 - z / TH) ** 1.15 + .55; lv = [0]
while lv[-1] < TH - 1.5: lv.append(min(TH, lv[-1] + max(1.6, W(lv[-1]) * 1.15)))
C = lambda z: [Vector((sx * W(z), sy * W(z), z)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
for i in range(len(lv) - 1):
    p, q = C(lv[i]), C(lv[i + 1]); r = .16 - .1 * i / len(lv)
    for k in range(4): j = (k + 1) % 4; L += [bar(p[k], q[k], r, "ShipPaint", 6), bar(q[k], q[j], r * .55, "ShipPaint", 5), bar(p[k], q[j], r * .45, "BareMetal", 5), bar(p[j], q[k], r * .45, "BareMetal", 5)]
def dish(c, d, r):
    n = 24; bm = bmesh.new(); R = Vector(d).normalized().to_track_quat("Z", "Y").to_matrix(); V = [[bm.verts.new(R @ Vector((q * r * math.cos(2 * math.pi * k / n), q * r * math.sin(2 * math.pi * k / n), q * q * r * .38)) + Vector(c)) for k in range(n)] for q in (.12, .4, .7, 1)]
    for i in range(3):
        for k in range(n): bm.faces.new((V[i][k], V[i][(k + 1) % n], V[i + 1][(k + 1) % n], V[i + 1][k]))
    bm.faces.new(V[0]); me = bpy.data.meshes.new("d"); bm.to_mesh(me); bm.free(); o = obj(me); m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .07; active(o); bpy.ops.object.modifier_apply(modifier="t"); e = Vector(c) + R @ Vector((0, 0, r * .8)); return [fin(o, "HullLight", 0), bar(c, e, .05)] + [bar(Vector(c) + R @ Vector((r * .9 * math.cos(t), r * .9 * math.sin(t), r * .31)), e, .025, "BareMetal", 5) for t in (0, 2.1, 4.2)]
L += dish((1.5, 1.3, 36), (.6, .75, .12), 2.1) + dish((-1.6, .9, 30), (-.9, .3, -.1), 1.7) + dish((.5, -2.6, 25.5), (.2, -.5, -.85), 1.6) + [bar((.3, -1.4, 28.2), (.5, -2.5, 25.8), .03, "Rubber", 5)]
L += [box((0, 0, 24), (4.6, 4.6, .12), "DarkMetal", 0), bar((0, 0, TH - 2), (0, 0, TH + 5), .07)] + [bar((sx * 2.3, sy * 2.3, 24), (sx * 2.3, sy * 2.3, 25.1), .04) for sx in (-1, 1) for sy in (-1, 1)]
L += [box((0, 0, TH + .25), (.5, .5, .5), "EmissiveRed", .05), box((0, 0, 24.35), (.4, .4, .5), "EmissiveRed", .05)] + [box((sx * 4.15, sy * 4.15, .15), (1.5, 1.5, 1.0), "HullLight", .06) for sx in (-1, 1) for sy in (-1, 1)]
L += [box((7.5, 0, 1.5), (3.4, 4.6, 3.0), "ShipPaint", .12), box((7.5, 0, 3.08), (3.8, 5.0, .16), "DarkMetal", .03), box((7.5, -2.34, 1.15), (1.1, .1, 2.1), "DarkMetal", .03), box((8.6, -2.36, 1.6), (.3, .06, .4), "EmissiveAmber", .01), box((9.5, .8, .7), (.9, 1.6, 1.4), "HullLight", .06)] + [cable([(5.9, .4, 2.8), (4.6, .5, 2.2), (3.6, .8, 3.4), (3.0, 1.4, 5)], .06)]
parts.append(join(L, "RelayTower"))

bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True); print("C", o.name, "삼각형", sum(len(p.vertices) - 2 for p in o.data.polygons), [round(x, 1) for x in o.dimensions], [m.name for m in o.data.materials if m])
bpy.ops.export_scene.fbx(filepath=f"{out}/crash.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
if view:
    os.makedirs(view, exist_ok=True); P = {o.name: o for o in parts}
    for o in parts:
        if o.name != "Ship": o.hide_render = True
    bpy.ops.mesh.primitive_plane_add(size=600); g = bpy.context.object; gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.3, .22, .14, 1); gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; g.data.materials.append(gm)
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 4; sun.data.angle = .01; sun.rotation_euler = (.9, .15, -.7); scn.collection.objects.link(sun); w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .58, .52, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .7; scn.world = w
    scn.render.engine = "BLENDER_EEVEE"; scn.render.resolution_x, scn.render.resolution_y = 1280, 720; scn.render.image_settings.file_format = "JPEG"; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.lens = 26; scn.collection.objects.link(cam); scn.camera = cam
    for n, p, l in (("ship1", (-34, 26, 9), (0, 0, 3)), ("ship2", (-26, -36, 12), (0, -4, 4)), ("ship3", (30, 30, 14), (0, 0, 4)), ("door", (-14, 8, 2.4), (0, 8, 2.4)), ("cockpit", (0, 9, 2.9), (0, 17, 2.6))): cam.location = p; cam.rotation_euler = (Vector(l) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); scn.render.filepath = f"{view}/{n}.jpg"; bpy.ops.render.render(write_still=True)
