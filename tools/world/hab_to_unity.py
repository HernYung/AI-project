"""거주 모듈: Tripo 부품 분리 모델의 몸통 + Blender로 만든 움직이는 부품(문, 잠금 빗장, 손잡이 바퀴, 경사로, 접는 다리, 유압 실린더).
각 부품은 자기 회전축이 원점이다. 움직임 계산은 Unity의 HabModule.cs가 한다.
사용: blender -b --python hab_to_unity.py -- outpost_parts.glb 원본outpost.glb 출력폴더 [미리보기.jpg]
분리 모델은 부품마다 작은 텍스처가 따로라서, 분리 전 원본의 텍스처를 새 UV에 구워 한 장으로 합친다.
축: 문은 +Y쪽, 위는 +Z. 단위 m. 치수를 바꾸면 HabModule.cs의 상수도 바꾼다."""
import bpy, sys, os, math, bmesh
import numpy as np
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]; src, orig, out = [os.path.abspath(x) for x in a[:3]]; os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src); scn = bpy.context.scene
K = 11.2; CX, CZ = -.008 * K, -.128 * K; RO = 1.25                                     # 문 중심과 반지름
BELLY = -3.25; HIPZ = -3.02; HIPX, HIPY = 2.2, 3.45; LINK = 1.05; FRONT = .4997 * K
MAT = {}
def mat(n):
    if n not in MAT: MAT[n] = bpy.data.materials.new(n); MAT[n].diffuse_color = dict(DarkMetal=(.09, .09, .1, 1), BareMetal=(.55, .55, .58, 1), Brass=(.6, .42, .18, 1), HullLight=(.33, .31, .24, 1), HazardYellow=(.75, .5, .03, 1), Rubber=(.03, .03, .03, 1), EmissiveAmber=(1, .55, .1, 1), EmissiveCyan=(.1, .9, 1, 1)).get(n, (.5, .5, .5, 1))
    return MAT[n]
# ---- 몸통: 원래 발과 앞 문 장식을 걷어 내고 문 구멍을 낸다 ----
hull = []
for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("tripo")]:
    m = o.data; m.transform(Matrix.Scale(K, 4) @ o.matrix_world); o.parent = None; o.matrix_world = Matrix.Identity(4); v = np.array([x.co for x in m.vertices]); lo, hi = v.min(0), v.max(0); c = (lo + hi) / 2
    if hi[2] < -.255 * K or (c[1] > .36 * K and math.hypot(c[0] - CX, c[2] - CZ) < .15 * K and max(hi - lo) < 3.2 and o.name != "tripo_part_1"): bpy.data.objects.remove(o); continue
    b = bmesh.new(); b.from_mesh(m)
    if hi[1] > FRONT - 4 and max(hi - lo) > 1.2:
        for _ in range(4):
            e = [e for e in b.edges if e.calc_length() > .28 and any(abs(math.hypot(w.co.x - CX, w.co.z - CZ) - RO) < .9 and w.co.y > FRONT - 4 for w in e.verts)]
            if not e: break
            bmesh.ops.subdivide_edges(b, edges=e, cuts=1); bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
        bmesh.ops.delete(b, geom=[f for f in b.faces if (lambda q: q.y > FRONT - 3.6 and math.hypot(q.x - CX, q.z - CZ) < RO + .12)(f.calc_center_median())], context="FACES")
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().z < BELLY - .05], context="FACES")
    b.to_mesh(m); b.free(); hull.append(o)
def join(L, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in L: o.select_set(True)
    bpy.context.view_layer.objects.active = L[0]
    if len(L) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name; return o
hm = hull[0].data.materials[0]
for o in hull:
    o.data.materials.clear(); o.data.materials.append(hm)
hull = join(hull, "Hull"); low = min(v.co.z for v in hull.data.vertices)
# ---- 원본 텍스처를 몸통의 새 UV에 굽는다 ----
before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=orig); new = [o for o in bpy.data.objects if o not in before]; O = join([o for o in new if o.type == "MESH" and not o.name.startswith("Ico")], "orig"); O.data.transform(Matrix.Scale(K, 4) @ O.matrix_world); O.parent = None; O.matrix_world = Matrix.Identity(4)
v = np.array([x.co for x in O.data.vertices]); O.data.transform(Matrix.Translation((0, 0, -.35620 * K - v[:, 2].min()))); print("H 원본 범위", v.min(0).round(2), v.max(0).round(2))
while hull.data.uv_layers: hull.data.uv_layers.remove(hull.data.uv_layers[0])
hull.data.uv_layers.new(name="UVMap"); bpy.ops.object.select_all(action="DESELECT"); hull.select_set(True); bpy.context.view_layer.objects.active = hull
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
hm = bpy.data.materials.new("HullPaint"); hm.use_nodes = True; hull.data.materials.clear(); hull.data.materials.append(hm); tn = hm.node_tree.nodes.new("ShaderNodeTexImage"); hm.node_tree.nodes.active = tn
scn.render.engine = "CYCLES"; scn.cycles.samples = 4; scn.cycles.device = "CPU"; bk = scn.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = .06; bk.max_ray_distance = .15; bk.margin = 12
om = O.data.materials[0]; nt = om.node_tree; bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); mo = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); em = nt.nodes.new("ShaderNodeEmission"); surf = mo.inputs["Surface"].links[0].from_socket
def bake(key, sock, kind="EMIT"):
    im = bpy.data.images.new(key, 2048, 2048, alpha=False, float_buffer=False); im.colorspace_settings.name = "sRGB" if key == "color" else "Non-Color"; tn.image = im
    if sock: nt.links.new(bs.inputs[sock].links[0].from_socket, em.inputs["Color"]); nt.links.new(em.outputs[0], mo.inputs["Surface"])
    else: nt.links.new(surf, mo.inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT"); O.select_set(True); hull.select_set(True); bpy.context.view_layer.objects.active = hull; bpy.ops.object.bake(type=kind); return im
def wr(im, name): im.filepath_raw = f"{out}/hab_{name}.png"; im.file_format = "PNG"; im.save()
wr(bake("color", "Base Color"), "color"); wr(bake("normal", None, "NORMAL"), "normal"); me_, ro = bake("metal", "Metallic"), bake("rough", "Roughness")
x, y = np.empty(2048 * 2048 * 4, "f4"), np.empty(2048 * 2048 * 4, "f4"); me_.pixels.foreach_get(x); ro.pixels.foreach_get(y); x = x.reshape(-1, 4); x[:, 3] = 1 - y.reshape(-1, 4)[:, 0]; mm = bpy.data.images.new("mm", 2048, 2048, alpha=True); mm.colorspace_settings.name = "Non-Color"; mm.pixels.foreach_set(x.ravel()); wr(mm, "metallic"); bpy.data.objects.remove(O)
# ---- 부품 만들기 도구 ----
def fin(o, m, bevel=.015, seg=2):
    o.data.materials.clear(); o.data.materials.append(mat(m)); bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel: q = o.modifiers.new("b", "BEVEL"); q.width = bevel; q.segments = seg; q.limit_method = "ANGLE"; q.angle_limit = math.radians(40); bpy.ops.object.modifier_apply(modifier="b")
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); return o
def box(c, s, m="DarkMetal", bevel=.02, rot=(0, 0, 0)): bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.object; o.scale = s; return fin(o, m, bevel)
def cyl(c, r, d, axis="z", m="BareMetal", n=32, bevel=.012): bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, vertices=n, location=c, rotation=dict(x=(0, math.pi / 2, 0), y=(math.pi / 2, 0, 0), z=(0, 0, 0))[axis]); return fin(bpy.context.object, m, bevel)
def ring(c, r1, r2, d, axis="y", m="DarkMetal", n=64, bevel=.015):
    v, f = [], []
    for i in range(n):
        t = 2 * math.pi * i / n; x, y = math.cos(t), math.sin(t); v += [(r1 * x, r1 * y, -d / 2), (r2 * x, r2 * y, -d / 2), (r2 * x, r2 * y, d / 2), (r1 * x, r1 * y, d / 2)]
    for i in range(n):
        p, q = i * 4, (i + 1) % n * 4
        for k in range(4): f.append((p + k, q + k, q + (k + 1) % 4, p + (k + 1) % 4))
    me = bpy.data.meshes.new("r"); me.from_pydata(v, [], f); o = bpy.data.objects.new("r", me); scn.collection.objects.link(o); o.rotation_euler = dict(x=(0, math.pi / 2, 0), y=(math.pi / 2, 0, 0), z=(0, 0, 0))[axis]; o.location = c
    b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free(); return fin(o, m, bevel)
def bar(p, q, r, m="BareMetal", n=16):
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(q - p).length, vertices=n, location=(p + q) / 2); o = bpy.context.object; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (q - p).to_track_quat("Z", "Y"); return fin(o, m, .006)
def place(L, name, pivot):
    o = join(L, name); o.data.transform(Matrix.Translation(-Vector(pivot))); o.location = pivot; return o
parts = []
# ---- 문틀과 에어록 내부 ----
F0 = FRONT + .02; L = [ring((CX, F0, CZ), RO - .02, RO + .42, .26), ring((CX, F0 + .15, CZ), RO + .02, RO + .12, .06, m="HazardYellow"), ring((CX, F0 - 1.75, CZ), RO - .02, RO + .06, 3.4, m="HullLight", bevel=0)]
for i in range(16): t = math.pi * 2 * (i + .5) / 16; L.append(cyl((CX + math.cos(t) * (RO + .28), F0 + .15, CZ + math.sin(t) * (RO + .28)), .05, .06, "y", "BareMetal", 6))
for k in range(5): L.append(ring((CX, F0 - .5 - k * .65, CZ), RO - .12, RO, .12, m="DarkMetal"))
FL = CZ - 1.0; L += [box((CX, F0 - 1.7, FL - .04), (1.5, 3.3, .08), "DarkMetal"), cyl((CX, F0 - 3.4, CZ), RO + .04, .12, "y", "DarkMetal", 64), ring((CX, F0 - 3.3, CZ + .05), .62, .78, .12, m="BareMetal"), box((CX, F0 - 3.3, CZ + .05), (.9, .1, .12), "HazardYellow")]
for s in (-1, 1): L += [box((CX + s * .78, F0 - 1.7, CZ + .82), (.07, 2.9, .07), "EmissiveAmber", .01), bar((CX + s * 1.08, F0 - .4, CZ + .1), (CX + s * 1.08, F0 - 3.1, CZ + .1), .03, "Brass")]
L += [box((CX + RO + .75, F0 - .02, CZ + .1), (.34, .16, .5), "DarkMetal"), box((CX + RO + .75, F0 + .07, CZ + .2), (.22, .02, .12), "EmissiveCyan", .004), cyl((CX + RO + .75, F0 + .09, CZ - .02), .055, .05, "y", "HazardYellow", 24)]
# 다리 고정대와 유압 실린더 받침
for sx in (-1, 1):
    for sy in (-1, 1):
        x, y = sx * HIPX, sy * HIPY; L += [box((x - sx * .12, y, HIPZ + .22), (.55, .62, .5), "DarkMetal", .04), cyl((x, y, HIPZ), .15, .62, "x", "BareMetal"), box((x + sx * .36, y + sy * .1, HIPZ + .62), (.34, .34, .3), "DarkMetal", .03), cyl((x + sx * .42, y + sy * .1, HIPZ + .45), .07, .26, "x", "Brass")]
parts.append(place(L, "Frame", (0, 0, 0)))
# ---- 문짝: 원판, 리브, 경첩 팔 ----
HX = CX - RO - .3; D = F0 + .2; L = [cyl((CX, D, CZ), RO + .1, .2, "y", "HullLight", 64, .04), cyl((CX, D - .16, CZ), RO - .07, .2, "y", "BareMetal", 64, .02), ring((CX, D + .11, CZ), .82, .95, .08, m="DarkMetal"), cyl((CX, D + .13, CZ), .24, .12, "y", "DarkMetal", 32)]
for i in range(8): t = math.pi / 4 * i; L.append(box((CX + math.cos(t) * .56, D + .12, CZ + math.sin(t) * .56), (.56, .07, .11), "DarkMetal", .015, (0, -t, 0)))
for z in (-.55, .55): L += [box(((HX + CX - .5) / 2, D + .16, CZ + z), (CX - .5 - HX + .1, .12, .2), "HazardYellow"), cyl((HX, D + .05, CZ + z), .12, .34, "z", "BareMetal")]
parts.append(place(L, "Door", (HX, D, CZ)))
L = [ring((CX, D + .34, CZ), .3, .36, .06, m="HazardYellow", bevel=.02), cyl((CX, D + .27, CZ), .05, .24, "y", "BareMetal")] + [bar((CX, D + .34, CZ), (CX + math.cos(t) * .33, D + .34, CZ + math.sin(t) * .33), .022) for t in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)]
parts.append(place(L, "Wheel", (CX, D, CZ)))
for i in range(8): t = math.pi / 4 * (i + .5); d = Vector((math.cos(t), 0, math.sin(t))); c = Vector((CX, D - .17, CZ)); parts.append(place([bar(c + d * .8, c + d * 1.3, .055, "Brass", 20)], f"Bolt{i}", c))
# ---- 경사로: 바닥 밑에서 밀려 나와 기운다 ----
RZ = CZ - RO - .12; W = 1.7; RL = 4.2; L = [box((CX, F0 + .25 + RL / 2, RZ), (W, RL, .09), "DarkMetal"), box((CX, F0 + .25 + RL, RZ), (W, .14, .11), "HazardYellow")]
for k in range(14): L.append(box((CX, F0 + .5 + k * .27, RZ + .055), (W - .24, .05, .03), "BareMetal", .008))
for s in (-1, 1): L.append(box((CX + s * (W / 2 - .05), F0 + .25 + RL / 2, RZ + .06), (.07, RL, .1), "HazardYellow", .012))
parts.append(place(L, "Ramp", (CX, F0 + .25, RZ)))
parts.append(place([box((CX, F0 + .1, RZ), (W + .3, .4, .24), "DarkMetal", .03), cyl((CX, F0 + .25, RZ), .07, W + .36, "x", "BareMetal")], "RampSlot", (CX, F0 + .1, RZ)))
# ---- 다리 한 벌(원점에서 +Y로 뻗은 자세, x축 회전) ----
def link(name, r, w, m):
    L = []
    for s in (-1, 1): L += [box((s * w, LINK / 2, 0), (.09, LINK, .2), m, .03), cyl((s * w, 0, 0), .16, .1, "x", m, 32), cyl((s * w, LINK, 0), .16, .1, "x", m, 32)]
    L += [cyl((0, LINK, 0), .075, 2 * w + .22, "x", "BareMetal"), box((0, LINK * .5, 0), (2 * w, .16, .1), "DarkMetal")]; return L
parts.append(place(link("u", 0, .27, "HazardYellow") + [cyl((0, LINK * .62, .12), .06, 1.0, "x", "Brass")], "LegUpper", (0, 0, 0)))
parts.append(place(link("l", 0, .16, "HullLight"), "LegLower", (0, 0, 0)))
parts.append(place([cyl((0, 0, 0), .1, .5, "x", "BareMetal"), box((0, 0, -.06), (.2, .3, .16), "DarkMetal"), cyl((0, 0, -.15), .42, .07, "z", "DarkMetal", 12, .02), cyl((0, 0, -.2), .46, .05, "z", "Rubber", 12, .01)], "LegFoot", (0, 0, 0)))
parts.append(place([cyl((0, .31, 0), .085, .58, "y", "DarkMetal"), cyl((0, 0, 0), .09, .16, "x", "BareMetal"), cyl((0, .6, 0), .1, .06, "y", "Brass")], "PistonBody", (0, 0, 0)))
parts.append(place([cyl((0, -.3, 0), .048, .6, "y", "BareMetal"), cyl((0, 0, 0), .08, .16, "x", "BareMetal")], "PistonRod", (0, 0, 0)))
# ---- 문 앞 조작대(땅에 선다) ----
parts.append(place([box((0, 0, .5), (.16, .16, 1.0), "DarkMetal"), box((0, 0, .03), (.5, .5, .06), "DarkMetal"), box((0, .02, 1.08), (.62, .2, .4), "HullLight", .03), box((0, .13, 1.2), (.4, .03, .08), "EmissiveCyan", .005)], "Console", (0, 0, 0)))
parts.append(place([cyl((0, 0, 0), .07, .08, "y", "HazardYellow", 24)], "Button", (0, 0, 0)))
# ---- 몸통 LOD와 내보내기 ----
hull.name = "Hull_LOD0"; lods = [hull]
for i, r in ((1, .45), (2, .15)): c = hull.copy(); c.data = hull.data.copy(); c.name = f"Hull_LOD{i}"; scn.collection.objects.link(c); d = c.modifiers.new("d", "DECIMATE"); d.ratio = r; bpy.context.view_layer.objects.active = c; bpy.ops.object.select_all(action="DESELECT"); c.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); lods.append(c)
bpy.ops.object.select_all(action="DESELECT")
for o in lods + parts: o.select_set(True); print("H", o.name, [round(x, 3) for x in o.location], "삼각형", sum(len(p.vertices) - 2 for p in o.data.polygons), [x.name for x in o.data.materials])
print("H 바닥", low, "앞", FRONT)
bpy.ops.export_scene.fbx(filepath=f"{out}/hab.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
if len(a) > 3:
    for o in lods[1:]: o.hide_render = True
    for o in parts:
        if o.name.startswith(("Leg", "Piston")): o.location = (5 + 1.2 * ["LegUpper", "LegLower", "LegFoot", "PistonBody", "PistonRod"].index(o.name), 5, -2)
    scn.render.engine = "BLENDER_WORKBENCH"; scn.display.shading.color_type = "MATERIAL"; scn.display.shading.show_cavity = True; scn.render.resolution_x, scn.render.resolution_y = 1400, 800; scn.render.image_settings.file_format = "JPEG"; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); scn.collection.objects.link(cam); scn.camera = cam; cam.location = (8, 17, 2); cam.rotation_euler = (Vector((2, 4, -1.5)) - cam.location).to_track_quat("-Z", "Y").to_euler(); scn.render.filepath = os.path.abspath(a[3]); bpy.ops.render.render(write_still=True)
