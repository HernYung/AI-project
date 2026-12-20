"""불시착한 우주선(앞동강, 뒷동강, 잔해)과 중계탑을 Blender로 만든다. 크레딧을 쓰지 않는다.
사용: blender -b --python crash_to_unity.py -- 재질폴더(ambientCG 풀린 곳) 출력폴더 [미리보기 폴더]
앞쪽 +Y, 위 +Z, 단위 m. 재질 이름은 Unity 쪽 RegionBuilder가 이어 붙인다.
ShipPaint(칠 벗겨진 외장), ShipBurnt(그을린 강판), ShipHazard(경고 줄무늬), 나머지는 Prototype 재질 이름."""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix, noise
a = sys.argv[sys.argv.index("--") + 1:]; TEX, out = [os.path.abspath(x) for x in a[:2]]; view = os.path.abspath(a[2]) if len(a) > 2 else None
os.makedirs(out, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene; rnd = random.Random(4)
COL = dict(DarkMetal=(.07, .072, .078, .85, .45), BareMetal=(.5, .5, .52, 1, .34), Brass=(.62, .44, .19, 1, .36), HullLight=(.25, .255, .25, .1, .55), Rubber=(.018, .018, .02, 0, .8), Glass=(.02, .03, .035, .3, .08), EmissiveAmber=(.9, .4, .05, 0, .4), EmissiveRed=(.9, .05, .03, 0, .4))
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

# ---------- 선체: 단면을 이어 만든 두꺼운 껍데기 ----------
SEC = [(-15, 5.6, 4.6, 2.9), (-12, 6.8, 5.3, 2.85), (-6, 7.2, 5.5, 2.8), (2, 7.2, 5.5, 2.8), (6, 6.9, 5.3, 2.75), (9, 6.0, 4.6, 2.55), (11.5, 4.6, 3.4, 2.15), (13.2, 2.8, 1.9, 1.75), (13.8, 1.2, .9, 1.6)]
def sec(y): ys = [s[0] for s in SEC]; return [float(np.interp(y, ys, [s[k] for s in SEC])) for k in (1, 2, 3)]
def pt(y, t, off=0.0):
    w, h, z = sec(y); e = .52; c, s = math.cos(t), math.sin(t); x = math.copysign(abs(c) ** e, c) * (w / 2 + off); zz = math.copysign(abs(s) ** e, s) * (h / 2 + off); return Vector((x, y, z + zz))
def shell(y0, y1, jag0=None, jag1=None, n=56, dy=.42):
    """jag: 부러진 쪽 가장자리를 들쭉날쭉하게"""
    ys = np.arange(y0, y1 + 1e-6, dy); bm = bmesh.new(); V = [[bm.verts.new(pt(y, 2 * math.pi * k / n)) for k in range(n)] for y in ys]; uv = bm.loops.layers.uv.new("UVMap")
    for i in range(len(ys) - 1):
        for k in range(n):
            t = 2 * math.pi * (k + .5) / n; y = (ys[i] + ys[i + 1]) / 2; j = 1.5 * noise.noise(Vector((math.cos(t) * 2.2, math.sin(t) * 2.2, 3.1))) + 1.1 * noise.noise(Vector((math.cos(t) * 7, math.sin(t) * 7, 9.7)))
            if jag0 is not None and y < jag0 + j: continue
            if jag1 is not None and y > jag1 + j: continue
            f = bm.faces.new((V[i][k], V[i + 1][k], V[i + 1][(k + 1) % n], V[i][(k + 1) % n])); d = min(abs(y - x - j) for x in (jag0, jag1) if x is not None)
            f.material_index = 1 if d < .9 + 1.6 * noise.noise(Vector((k * .23, y * .6, 1))) or (math.sin(t) < -.86 + .1 * noise.noise(Vector((y, k * .2, 5)))) else 0
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # 부러진 가장자리를 바깥·안쪽으로 휘게
    for v in bm.verts:
        for jg in (jag0, jag1):
            if jg is not None and abs(v.co.y - jg) < 2.4: s = (1 - abs(v.co.y - jg) / 2.4) ** 2; v.co += Vector((v.co.x, 0, v.co.z - 2.8)) * .16 * s * noise.noise(v.co * .9) + Vector((0, .5 * s * noise.noise(v.co * 1.7), 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); o = obj(me); [me.materials.append(mat(x)) for x in ("ShipPaint", "ShipBurnt", "DarkMetal")]
    m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .16; m.offset = -1; m.material_offset = 2; m.material_offset_rim = 1; active(o); bpy.ops.object.modifier_apply(modifier="t"); return o
def plate(y, t, ly, lt, h=.07, m="ShipPaint"):
    """선체 곡면에 붙는 덧판"""
    ny, nt = max(2, int(ly / .5)), max(2, int(lt / .12)); bm = bmesh.new()
    G = [[[bm.verts.new(pt(y + ly * (i / ny - .5), t + lt * (k / nt - .5), o)) for k in range(nt + 1)] for i in range(ny + 1)] for o in (-.02, h)]
    for i in range(ny):
        for k in range(nt): bm.faces.new((G[1][i][k], G[1][i + 1][k], G[1][i + 1][k + 1], G[1][i][k + 1]))
    E = [(0, k) for k in range(nt + 1)] + [(i, nt) for i in range(1, ny + 1)] + [(ny, k) for k in range(nt - 1, -1, -1)] + [(i, 0) for i in range(ny - 1, 0, -1)]
    for q in range(len(E)): (i, k), (u, v) = E[q], E[(q + 1) % len(E)]; bm.faces.new((G[0][i][k], G[0][u][v], G[1][u][v], G[1][i][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); return fin(obj(me), m, .02)
def rib(y, depth=.28, m="DarkMetal", t0=0, t1=2 * math.pi, n=40):
    P = [(pt(y - .07, t0 + (t1 - t0) * k / n, -.17), pt(y + .07, t0 + (t1 - t0) * k / n, -.17), pt(y + .07, t0 + (t1 - t0) * k / n, -.17 - depth), pt(y - .07, t0 + (t1 - t0) * k / n, -.17 - depth)) for k in range(n + 1)]; bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in P]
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
def floor(y0, y1, z=.85, w=5.2): return [box((0, (y0 + y1) / 2, z), (w, y1 - y0, .12), "DarkMetal")] + [box((s * .9, (y0 + y1) / 2, z + .07), (.08, y1 - y0, .03), "ShipHazard", 0) for s in (-1, 1)]
parts = []

# ---------- 앞동강: 부러진 면 y≈-1, 코 y=13.8. 안으로 걸어 들어갈 수 있다 ----------
L = [shell(-3.6, 13.8, jag0=-1.2)] + floor(-.6, 8.6) + [rib(y) for y in (-.9, .9, 2.7, 4.5, 6.3)]
L += [rib(-2.0, .2, "BareMetal", .5, 2.2, 18), rib(-2.6, .16, "BareMetal", .9, 1.7, 10)]                             # 껍데기가 뜯겨 드러난 뼈대
L += [plate(y, t, ly, lt) for y, t, ly, lt in ((2.2, 1.57, 2.6, .9), (5.2, 1.57, 2.2, .8), (2.4, .35, 2.4, .42), (5.4, .3, 2.6, .45), (2.4, 2.8, 2.4, .42), (5.4, 2.85, 2.6, .45), (8.2, .8, 1.6, .5), (8.2, 2.34, 1.6, .5), (3.6, -.45, 4.2, .3), (3.6, 3.6, 4.2, .3))]
L += [plate(y, t, ly, lt, .1, "ShipHazard") for y, t, ly, lt in ((7.4, 1.57, .4, 1.5), (.7, .6, .35, .5), (.7, 2.54, .35, .5))]
L += [plate(10.1, 1.57 + s * .42, 1.5, .34, .05, "Glass") for s in (-1, 0, 1)] + [plate(9.2, 1.57, .16, 1.35, .12, "DarkMetal"), plate(11.0, 1.57, .16, 1.35, .12, "DarkMetal")]          # 조종석 창
for s in (-1, 1):
    L += [box((s * 3.75, 4.2, 2.1), (.7, 3.4, 1.3), "ShipPaint", .12), box((s * 4.12, 4.2, 2.1), (.1, 2.6, .7), "DarkMetal", .02)] + [box((s * 4.16, 3.1 + k * .45, 2.1), (.08, .1, .66), "BareMetal", 0) for k in range(6)]      # 옆 흡기구
    L += [bar((s * 3.72, .6, 3.6), (s * 3.66, 5.8, 3.55), .08, "Brass"), bar((s * 3.70, .6, 3.88), (s * 3.66, 5.8, 3.83), .06, "BareMetal")] + [box((s * 3.66, y, 3.74), (.22, .16, .6), "DarkMetal", .02) for y in (.6, 2.3, 4.1, 5.8)]
L += [box((0, 8.7, 2.6), (5.4, .16, 3.4), "HullLight", .04), box((0, 8.58, 2.0), (1.3, .1, 2.2), "DarkMetal", .05), box((0, 8.5, 2.0), (.9, .06, .08), "ShipHazard", 0), box((1.0, 8.56, 2.2), (.25, .06, .34), "EmissiveAmber", .01)]          # 조종실 격벽과 문
L += [box((s * 2.45, 3.4, 1.15), (.7, 3.6, .5), "HullLight", .06) for s in (-1, 1)] + [box((s * 2.62, 3.4, 1.85), (.16, 3.5, .9), "Rubber", .05) for s in (-1, 1)]                      # 벤치 좌석
L += [box((-2.3, 6.9, 1.45), (.9, .9, 1.1), "ShipPaint", .05), box((-2.2, 7.8, 1.3), (.8, .7, .8), "ShipHazard", .05, (0, 0, .3)), box((2.35, 7.0, 1.9), (.7, 1.5, 2.0), "HullLight", .05), box((1.97, 7.0, 2.2), (.04, .9, .5), "EmissiveAmber", 0)]
L += [box((x, y, 5.12), (.16, 1.5, .06), "EmissiveAmber", 0) for x, y in ((-1.1, 2), (1.1, 5.4))]
L += [cable([(x, -.6, 4.9), (x + .2, -1.3, 4.3), (x + dx, -1.6, z), (x + dx * 1.4, -1.9, z - .5)]) for x, dx, z in ((-1.8, .3, 2.6), (-.7, -.3, 3.1), (.5, .2, 2.4), (1.6, .4, 3.3), (2.2, -.2, 2.0))]
L += [bar((.8, 3.2, 5.5), (.8, 3.2, 7.4), .05), bar((.8, 3.2, 7.3), (1.5, 3.9, 8.1), .025), box((-1.2, 4.6, 5.6), (1.2, 1.6, .35), "ShipPaint", .08)]
# 부러진 왼 날개 뿌리
L += [box((-4.3, 1.1, 2.5), (1.7, 3.0, .42), "ShipBurnt", .06, (0, .12, .1)), box((4.9, 1.2, 2.5), (3.4, 3.4, .42), "ShipPaint", .08, (0, -.1, -.25)), box((6.5, .8, 2.75), (.5, 2.8, .5), "ShipHazard", .06, (0, -.1, -.25))]
parts.append(join(L, "ShipFront"))

# ---------- 뒷동강: 엔진부. 부러진 면 y≈-3.5, 노즐 y=-15 ----------
def nozzle(c, r):
    prof = [(0, r * .62), (-.5, r * .7), (-1.3, r * .92), (-2.1, r * 1.05)]; bm = bmesh.new(); n = 28
    V = [[bm.verts.new((c[0] + q * math.cos(2 * math.pi * k / n), c[1] + y, c[2] + q * math.sin(2 * math.pi * k / n))) for k in range(n)] for y, q in prof]
    for i in range(3):
        for k in range(n): bm.faces.new((V[i][k], V[i][(k + 1) % n], V[i + 1][(k + 1) % n], V[i + 1][k]))
    bm.faces.new(V[0]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("n"); bm.to_mesh(me); bm.free(); o = obj(me); m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .09; m.offset = 0; active(o); bpy.ops.object.modifier_apply(modifier="t"); o = fin(o, "ShipBurnt", 0)
    L = [o]
    for k in range(10): t = 2 * math.pi * k / 10; L.append(bar((c[0] + math.cos(t) * r * .8, c[1] + .1, c[2] + math.sin(t) * r * .8), (c[0] + math.cos(t) * r * 1.02, c[1] - 1.7, c[2] + math.sin(t) * r * 1.02), .045, "Brass", 6))
    return L
L = [shell(-15, -2.2, jag1=-4.2)] + [rib(y) for y in (-5.2, -7, -8.8, -10.6, -12.4)] + [rib(-3.3, .2, "BareMetal", 3.6, 5.6, 20)] + floor(-13, -5)
L += [box((0, -14.95, 2.9), (4.9, .3, 3.9), "DarkMetal", .1)] + sum([nozzle((x, -15, z), r) for x, z, r in ((-1.3, 2.2, 1.05), (1.3, 2.2, 1.05), (0, 3.95, .75))], [])
L += [plate(y, t, ly, lt) for y, t, ly, lt in ((-7.2, 1.57, 2.8, .9), (-10.8, 1.57, 3.0, .9), (-7.4, .35, 3, .42), (-11, .3, 3, .42), (-7.4, 2.8, 3, .42), (-11, 2.85, 3, .42))] + [plate(-13.3, 1.57, .45, 2.4, .1, "ShipHazard")]
L += [box((0, -11.5, 6.4), (.34, 3.6, 2.4), "ShipPaint", .06, (-.22, 0, 0)), box((0, -12.6, 7.5), (.4, 1.4, .3), "ShipHazard", .05, (-.22, 0, 0))]                                      # 꼬리 날개
L += [box((s * 2.2, -8, 2.0), (.9, 3.8, 2.0), "HullLight", .08) for s in (-1, 1)] + [bar((x, -5, z), (x, -13.5, z), .16, "Brass", 12) for x, z in ((-1.2, 4.6), (-.7, 4.75), (1.1, 4.65))]
L += [cable([(x, -5.2, 4.7), (x, -4.2, 4.2), (x + dx, -3.6, 2.9), (x + dx, -3.3, 2.0)]) for x, dx in ((-1.4, .2), (.2, -.3), (1.3, .3))]
parts.append(join(L, "ShipRear"))

# ---------- 잔해 ----------
L = [box((0, 0, .2), (5.2, 3.2, .4), "ShipPaint", .08), box((2.3, 0, .28), (.5, 3.1, .5), "ShipHazard", .06), box((-2.5, .3, .2), (.5, 2.6, .3), "ShipBurnt", .03), bar((-2.6, -.8, .2), (-3.8, -1.0, .35), .07), bar((-2.6, .7, .2), (-3.5, .9, .1), .07)]
parts.append(join(L, "DebrisWing"))
for k in range(4):
    y, t = rnd.uniform(-9, 3), rnd.uniform(.2, 2.8); o = plate(y, t, rnd.uniform(1.4, 2.8), rnd.uniform(.35, .7), .1, ("ShipBurnt", "ShipPaint")[k % 2]); bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts: v.co += Vector([noise.noise(v.co * .8 + Vector((i * 7, k, 0))) for i in range(3)]) * .35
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
    P["ShipFront"].rotation_euler = (math.radians(-5), math.radians(7), 0); P["ShipFront"].location = (0, 0, -.5); P["ShipRear"].rotation_euler = (math.radians(3), math.radians(-14), math.radians(32)); P["ShipRear"].location = (9, -17, -.8); P["DebrisWing"].location = (-9, -7, 0); P["DebrisWing"].rotation_euler = (.1, .25, .6)
    for k in range(4): P[f"DebrisPanel{k}"].location = (-5 + k * 3.1, -11 - k * 2.3, .3); P[f"DebrisPanel{k}"].rotation_euler = (.2, .3 * k, k)
    P["Crate"].location = (-4.5, -4, 0); P["Tank"].location = (4.6, -6, .4); P["Tank"].rotation_euler = (1.5, 0, .5); P["RelayTower"].location = (-60, 60, 0)
    bpy.ops.mesh.primitive_plane_add(size=600); g = bpy.context.object; gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.3, .22, .14, 1); gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; g.data.materials.append(gm)
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 4; sun.data.angle = .01; sun.rotation_euler = (.9, .15, -.7); scn.collection.objects.link(sun); w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .58, .52, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .7; scn.world = w
    scn.render.engine = "BLENDER_EEVEE"; scn.render.resolution_x, scn.render.resolution_y = 1280, 720; scn.render.image_settings.file_format = "JPEG"; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.lens = 26; scn.collection.objects.link(cam); scn.camera = cam
    for n, p, l in (("ship1", (-17, -19, 3.2), (1, -3, 2)), ("ship2", (1.5, -11, 1.9), (0, 3, 2.3)), ("ship3", (16, 13, 4), (0, 0, 2.2)), ("tower", (-38, 22, 2), (-60, 60, 24))): cam.location = p; cam.rotation_euler = (Vector(l) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); scn.render.filepath = f"{view}/{n}.jpg"; bpy.ops.render.render(write_still=True)
