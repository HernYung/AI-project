"""불시착 자리의 외판 조각과 중계탑을 Blender로 만든다. 크레딧을 쓰지 않는다. 개척함과 짐은 ship_kit.py·ship_build.py에 있다.
사용: blender -b --factory-startup --python crash_to_unity.py -- 재질폴더(ship_textures.py 출력) 출력폴더
축: 위 +Z, 단위 m. 재질 이름은 Unity RegionBuilder.ShipMat이 같은 이름의 재질로 바꾼다."""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix, noise

a = sys.argv[sys.argv.index("--") + 1:]; TEX, out = [os.path.abspath(x) for x in a[:2]]
os.makedirs(out, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene; rnd = random.Random(4)

# ---------- 재질: (텍스처 세트, 색) 또는 (None, 색, 금속성, 거칠기[, 발광[, 불투명도]]) ----------
MATS = dict(
    ShipPaint=("ShipPaint", (.74, .75, .75)), ShipAccent=("ShipPaint", (.12, .17, .3)), ShipInterior=("ShipPaint", (.55, .58, .6)),
    ShipDark=("ShipBurnt", (.24, .25, .27)), ShipBurnt=("ShipBurnt", (.62, .58, .55)), ShipFloor=("ShipBurnt", (.36, .36, .37)), ShipHazard=("ShipHazard", (1, 1, 1)),
    DarkMetal=(None, (.07, .072, .078), .85, .45), BareMetal=(None, (.5, .5, .52), 1, .34), Brass=(None, (.62, .44, .19), 1, .36), Rubber=(None, (.018, .018, .02), 0, .8), HullLight=(None, (.35, .35, .34), .2, .5),
    Fabric=(None, (.16, .2, .22), 0, .9), Glass=(None, (.05, .08, .1), .2, .05, 0, .3), Frost=(None, (.55, .75, .85), 0, .2, 0, .45), Screen=(None, (1, 1, 1), 0, .3, 1.4),
    EmissiveCyan=(None, (.1, .9, 1), 0, .4, 6), EmissiveAmber=(None, (.9, .4, .05), 0, .4, 6), EmissiveRed=(None, (.9, .05, .03), 0, .4, 6), EmissiveGreen=(None, (.1, .9, .2), 0, .4, 6), LightPanel=(None, (.85, .9, 1), 0, .4, 3), MachineYellow=(None, (.72, .5, .07), .15, .5), Plant=(None, (.12, .3, .07), 0, .75))
MAT = {}
def mat(n):
    if n in MAT: return MAT[n]
    m = MAT[n] = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; d = MATS[n]
    def img(f, cs):
        x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(f"{TEX}/{f}", check_existing=True); x.image.colorspace_settings.name = cs; return x
    if d[0]:
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1; nt.links.new(img(f"{d[0]}_color.jpg", "sRGB").outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*d[1], 1); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        mt = img(f"{d[0]}_metallic.png", "Non-Color"); nt.links.new(mt.outputs[0], b.inputs["Metallic"]); iv = nt.nodes.new("ShaderNodeMath"); iv.operation = "SUBTRACT"; iv.inputs[0].default_value = 1; nt.links.new(mt.outputs[1], iv.inputs[1]); nt.links.new(iv.outputs[0], b.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(img(f"{d[0]}_normal.jpg", "Non-Color").outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    else:
        b.inputs["Base Color"].default_value = (*d[1], 1); b.inputs["Metallic"].default_value = d[2]; b.inputs["Roughness"].default_value = d[3]
        if len(d) > 4 and d[4]:
            if n == "Screen": t = img("Screens.png", "sRGB"); nt.links.new(t.outputs[0], b.inputs["Base Color"]); nt.links.new(t.outputs[0], b.inputs["Emission Color"])
            else: b.inputs["Emission Color"].default_value = (*d[1], 1)
            b.inputs["Emission Strength"].default_value = d[4]
        if len(d) > 5: b.inputs["Alpha"].default_value = d[5]; m.surface_render_method = "BLENDED"
    return m

# ---------- 기본 도구 ----------
def obj(me, name="o"): o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); return o
def active(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
def uv_box(o, scale=3.5):
    """상자 투영 UV. 물체마다 시작점과 방향을 흩어 같은 무늬가 줄지어 반복돼 보이지 않게 한다."""
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap"); off = (rnd.random() * 7, rnd.random() * 7); rot = rnd.random() < .5
    for f in bm.faces:
        n = f.normal; k = max(range(3), key=lambda i: abs(n[i])); u, v = ((1, 2), (0, 2), (0, 1))[k]
        for l in f.loops:
            p = (l.vert.co[u] / scale + off[0], l.vert.co[v] / scale + off[1]); l[uv].uv = (p[1], p[0]) if rot else p
    bm.to_mesh(me); bm.free()
def fin(o, m, bevel=.02, uv=True):
    if m: o.data.materials.clear(); o.data.materials.append(mat(m))
    active(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel: q = o.modifiers.new("b", "BEVEL"); q.width = bevel; q.segments = 1; q.limit_method = "ANGLE"; q.angle_limit = math.radians(40); bpy.ops.object.modifier_apply(modifier="b")
    if uv: uv_box(o)
    return o
def box(c, s, m="DarkMetal", bevel=.02, rot=(0, 0, 0)): bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.object; o.scale = s; return fin(o, m, bevel)
def orient(o, p, q): o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (q - p).to_track_quat("Z", "Y")
def bar(p, q, r, m="BareMetal", n=12):
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(q - p).length, vertices=n, location=(p + q) / 2); o = bpy.context.object; orient(o, p, q); return fin(o, m, 0)
def tube(p, q, r, th, m="DarkMetal", n=32):
    """속이 빈 관. 안쪽 반지름 r, 두께 th. 안에서 봐도 면이 보인다."""
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cylinder_add(radius=r + th, depth=(q - p).length, vertices=n, end_fill_type="NOTHING", location=(p + q) / 2); o = bpy.context.object; orient(o, p, q)
    s = o.modifiers.new("t", "SOLIDIFY"); s.thickness = th; s.offset = -1; active(o); bpy.ops.object.modifier_apply(modifier="t"); return fin(o, m, 0)
def cone(p, q, r1, r2, m="DarkMetal", n=24):
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=(q - p).length, vertices=n, location=(p + q) / 2); o = bpy.context.object; orient(o, p, q); return fin(o, m, 0)
def torus(c, axis, R, r, m="BareMetal", n=40, k=10):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=n, minor_segments=k, location=c); o = bpy.context.object; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector(axis).to_track_quat("Z", "Y"); return fin(o, m, 0)
def sphere(c, r, m="DarkMetal", s=(1, 1, 1)): bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=20, ring_count=10, location=c); o = bpy.context.object; o.scale = s; return fin(o, m, 0)
def cable(pts, r=.035, m="Rubber"):
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 1; c.resolution_u = 5; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 3
    for k, p in enumerate(pts): s.points[k].co = (*p, 1)
    o = obj(c); active(o); bpy.ops.object.convert(target="MESH"); return fin(bpy.context.object, m, 0)
def cut_with(o, k):
    active(o); m = o.modifiers.new("x", "BOOLEAN"); m.object = k; m.operation = "DIFFERENCE"; m.solver = "EXACT"; bpy.ops.object.modifier_apply(modifier="x"); bpy.data.objects.remove(k); return o
def cut(o, c, s): bpy.ops.mesh.primitive_cube_add(size=1, location=c); k = bpy.context.object; k.scale = s; return cut_with(o, k)
def screen(c, r, u, w, h, tile):
    """계기판 화면: 중심 c, 오른쪽 r, 위 u 방향 평면(앞면 = r×u). Screens.png 4×2 아틀라스의 tile번 칸."""
    c, r, u = Vector(c), Vector(r).normalized(), Vector(u).normalized(); n = r.cross(u); c = c + n * .012; bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    V = [bm.verts.new(c + r * (sx * w / 2) + u * (sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; f = bm.faces.new(V); col, row = tile % 4, tile // 4
    for l, (x, y) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uvl].uv = ((col + .02 + x * .96) / 4, 1 - (row + 1) / 2 + (.02 + y * .96) / 2)
    me = bpy.data.meshes.new("scr"); bm.to_mesh(me); bm.free(); o = obj(me); o.data.materials.append(mat("Screen")); return o
parts = []
def join(L, name, pivot=(0, 0, 0)):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]
    if len(L) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name; o.data.transform(Matrix.Translation(-Vector(pivot))); o.location = pivot
    active(o); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); parts.append(o); return o

# ---------- 단면(모서리를 깎은 사각형)과 덧판 ----------
def prof(w, zb, zt, cb, ct): return [(-w / 2 + cb, zb), (w / 2 - cb, zb), (w / 2, zb + cb), (w / 2, zt - ct), (w / 2 - ct, zt), (-w / 2 + ct, zt), (-w / 2, zt - ct), (-w / 2, zb + cb)]
def edge_pt(P, k, t, off=0.0):
    (x0, z0), (x1, z1) = P[k], P[(k + 1) % 8]; dx, dz = x1 - x0, z1 - z0; L = math.hypot(dx, dz); return Vector((x0 + dx * t + dz / L * off, 0, z0 + dz * t - dx / L * off))
def plate_on(P, k, t0, t1, y0, y1, h=.06, m="ShipPaint"):
    """단면 P의 변 k 위(변 길이 비율 t0~t1, y0~y1)에 붙는 덧판."""
    a, b = edge_pt(P, k, t0), edge_pt(P, k, t1); a2, b2 = edge_pt(P, k, t0, h), edge_pt(P, k, t1, h); bm = bmesh.new()
    V = [bm.verts.new((p.x, y, p.z)) for y in (y0, y1) for p in (a, b, b2, a2)]
    for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)): bm.faces.new([V[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); return fin(obj(me), m, .015)
def dish(c, d, r):
    n = 24; bm = bmesh.new(); R = Vector(d).normalized().to_track_quat("Z", "Y").to_matrix(); V = [[bm.verts.new(R @ Vector((q * r * math.cos(2 * math.pi * k / n), q * r * math.sin(2 * math.pi * k / n), q * q * r * .38)) + Vector(c)) for k in range(n)] for q in (.12, .4, .7, 1)]
    for i in range(3):
        for k in range(n): bm.faces.new((V[i][k], V[i][(k + 1) % n], V[i + 1][(k + 1) % n], V[i + 1][k]))
    bm.faces.new(V[0]); me = bpy.data.meshes.new("d"); bm.to_mesh(me); bm.free(); o = obj(me); m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = .07; active(o); bpy.ops.object.modifier_apply(modifier="t"); e = Vector(c) + R @ Vector((0, 0, r * .8)); return [fin(o, "HullLight", 0), bar(c, e, .05)] + [bar(Vector(c) + R @ Vector((r * .9 * math.cos(t), r * .9 * math.sin(t), r * .31)), e, .025, "BareMetal", 5) for t in (0, 2.1, 4.2)]

# ---------- 외판 조각, 중계탑 ----------
rnd = random.Random(4)
for k in range(3):
    o = plate_on(prof(10.4, 1.0, 7.8, 1.6, 2.6), rnd.choice((2, 3, 4)), .2, .7, 0, rnd.uniform(1.4, 2.4), .1, ("ShipBurnt", "ShipPaint")[k % 2]); bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts: v.co += Vector([noise.noise(v.co * .8 + Vector((i * 7, k, 0))) for i in range(3)]) * .3
    bm.to_mesh(o.data); bm.free(); c = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices); o.data.transform(Matrix.Translation(-c)); join([o], f"DebrisPanel{k}")
TH = 46; L = []; Wd = lambda z: 3.6 * (1 - z / TH) ** 1.15 + .55; lv = [0]
while lv[-1] < TH - 1.5: lv.append(min(TH, lv[-1] + max(1.6, Wd(lv[-1]) * 1.15)))
C = lambda z: [Vector((sx * Wd(z), sy * Wd(z), z)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
for i in range(len(lv) - 1):
    p, q = C(lv[i]), C(lv[i + 1]); r = .16 - .1 * i / len(lv)
    for k in range(4): j = (k + 1) % 4; L += [bar(p[k], q[k], r, "ShipPaint", 6), bar(q[k], q[j], r * .55, "ShipPaint", 5), bar(p[k], q[j], r * .45, "BareMetal", 5), bar(p[j], q[k], r * .45, "BareMetal", 5)]
L += dish((1.5, 1.3, 36), (.6, .75, .12), 2.1) + dish((-1.6, .9, 30), (-.9, .3, -.1), 1.7) + dish((.5, -2.6, 25.5), (.2, -.5, -.85), 1.6) + [bar((.3, -1.4, 28.2), (.5, -2.5, 25.8), .03, "Rubber", 5)]
L += [box((0, 0, 24), (4.6, 4.6, .12), "DarkMetal", 0), bar((0, 0, TH - 2), (0, 0, TH + 5), .07)] + [bar((sx * 2.3, sy * 2.3, 24), (sx * 2.3, sy * 2.3, 25.1), .04) for sx in (-1, 1) for sy in (-1, 1)]
L += [box((0, 0, TH + .25), (.5, .5, .5), "EmissiveRed", .05), box((0, 0, 24.35), (.4, .4, .5), "EmissiveRed", .05)] + [box((sx * 4.15, sy * 4.15, .15), (1.5, 1.5, 1.0), "HullLight", .06) for sx in (-1, 1) for sy in (-1, 1)]
L += [box((7.5, 0, 1.5), (3.4, 4.6, 3.0), "ShipPaint", .12), box((7.5, 0, 3.08), (3.8, 5.0, .16), "DarkMetal", .03), box((7.5, -2.34, 1.15), (1.1, .1, 2.1), "DarkMetal", .03), box((8.6, -2.36, 1.6), (.3, .06, .4), "EmissiveAmber", .01), box((9.5, .8, .7), (.9, 1.6, 1.4), "HullLight", .06), cable([(5.9, .4, 2.8), (4.6, .5, 2.2), (3.6, .8, 3.4), (3.0, 1.4, 5)], .06)]
join(L, "RelayTower")

# ---------- 내보내기 ----------
bpy.ops.object.select_all(action="DESELECT"); tri = 0
for o in parts: o.select_set(True); t = sum(len(p.vertices) - 2 for p in o.data.polygons); tri += t; bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; print("C", o.name, "삼각형", t, "y", round(min(v.y for v in bb), 1), round(max(v.y for v in bb), 1), "x", round(min(v.x for v in bb), 1), round(max(v.x for v in bb), 1))
print("C 합계 삼각형", tri)
bpy.ops.export_scene.fbx(filepath=f"{out}/crash.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
