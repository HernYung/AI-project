"""개척단 무기·장비·소품을 만드는 공용 도구. 재질과 기본 조각은 ship_kit.py 것을 그대로 쓴다(배와 같은 그림체).
각 *_build.py가 `from gear_kit import *` 하고, 조각을 만들고, part()로 묶고, finish()로 굽고 내보낸다.

좌표: 총구·앞 = +X, 위 = +Z, 오른쪽 = -Y. 무기는 10배로 만든다(1 = 10cm, finish(scale=.1)). 건물처럼 큰 것은 1 = 1m, scale=1.
조각(ship_kit): box(가운데, 크기, 모깎기, 회전, 단, m=재질) cyl(p, q, 반지름, 면수, 모깎기, 끝반지름, m=) ring(가운데, 축, R, r, 면수, m=) ball(c, r, (비율), m) hose([점], r, m)
  poly([(x, z)...], y0, y1, 모깎기, m=) 옆모습을 두껍게   prism([(y, z)...], x0, x1, m, 모깎기) 앞모습을 X로 뽑기   raw(bmesh, m)
재질: paint paint2(올리브 도장) dark(검은 쇠) gun(총몸 합금) shell(장갑 껍데기) steel copper brass rubber fabric orange hazard(표시에만 조금)
빛: EmitCoil(청백색. 개척단 무기 공통 색) EmitWhite EmitAmber EmitGreen EmitRed   투명: Glass   표시창: Screen(글자 없는 어두운 유리는 lens())"""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ship_kit as sk
from ship_kit import box, cyl, poly, prism, raw, ring, ball, hose, cham, mt, tag
sk.PAL.update(gun=((62, 65, 64), .42, .45, .9, .9), shell=((92, 97, 82), .5, .06, 1, 1), brass=((150, 112, 58), .34, .75, .3, .6))
sk.EMIT.update(EmitCoil=((150, 214, 255), 9))


WEAR0 = {k: (v[3], v[4]) for k, v in sk.PAL.items()}                                  # 원래 벗겨짐·때 값. finish()를 여러 번 불러도 겹쳐 곱해지지 않게 따로 둔다

def start():
    bpy.ops.wm.read_factory_settings(use_empty=True); sk.OBJ = []
def cut(o, cutters):
    """o에서 cutters를 파낸다. cutters는 방금 만든 조각들의 목록."""
    for c in cutters:
        sk.OBJ.remove(c); m = o.modifiers.new("c", "BOOLEAN"); m.operation = "DIFFERENCE"; m.solver = "EXACT"; m.object = c; bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="c"); bpy.data.objects.remove(c)
    return o
def part(name):
    """지금까지 만든 조각을 한 물체로 묶는다. 따로 움직일 부품마다 부른다."""
    L = sk.OBJ; sk.OBJ = []; bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]
    if len(L) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); return o
def oct_(w, z0, z1, top=.05, bot=.02):
    """모서리를 친 상자 단면(prism용). w = 반폭."""
    return [(-w + bot, z0), (w - bot, z0), (w, z0 + bot), (w, z1 - top), (w - top, z1), (-w + top, z1), (-w, z1 - top), (-w, z0 + bot)]
def side(pts, w, t, m, b=.012):
    """양옆(y = ±w)에 두께 t로 덧댄 판. pts = (x, z)."""
    for s in (-1, 1): y0, y1 = sorted((s * w, s * (w + t))); poly(pts, y0, y1, b, m=m)
def screw(x, z, w, r=.028, sides=(-1, 1)):
    """옆면에 묻힌 육각 볼트."""
    for s in sides: cyl((x, s * (w - .01), z), (x, s * (w + .012), z), r, 20, .004, m="steel"); cyl((x, s * (w + .010), z), (x, s * (w + .0135), z), r * .55, 6, m="rubber")

# ---------- 개척단 공통 부품: 이것들이 한 회사 제품처럼 보이게 한다 ----------
def coil(x0, x1, z, r=.10, n=6, y=0.0):
    """가우스 가속 코일: 두꺼운 고리 n개 사이로 청백색 빛이 샌다. 속은 총열(반지름 r*.45)."""
    cyl((x0, y, z), (x1, y, z), r * .45, 28, m="gun"); cyl((x0 + .01, y, z), (x1 - .01, y, z), r * .74, 28, m="EmitCoil"); w = (x1 - x0) / n
    for k in range(n): a = x0 + w * k; cyl((a + w * .10, y, z), (a + w * .90, y, z), r, 28, .006, m="gun" if k % 2 else "dark")
def lens(c, r, d=1, m="Glass"):
    """X축을 보는 둥근 유리(조준경, 감지기). d = 1이면 앞(+X)."""
    c = Vector(c); cyl(c - Vector((d * .02, 0, 0)), c + Vector((d * .02, 0, 0)), r * 1.22, 32, .006, m="dark"); cyl(c + Vector((d * .012, 0, 0)), c + Vector((d * .024, 0, 0)), r, 32, m=m)
def counter(x, y, z, w=.16, h=.09, d=-1):
    """잔탄 표시창(X축을 봄, 기본은 사수 쪽 -X). 숫자는 게임이 Screen_Ammo 자리에 그린다."""
    box((x, y, z), (.05, w + .05, h + .05), .012, m="dark"); box((x + d * .026, y, z), (.004, w, h), 0, m="rubber")
def pips(x, y, z, n=8, gap=.034, d=-1, w=.05):
    """잔량 막대등 한 줄(위로). 하나씩 끄고 켤 수 있게 Pip_00.. 물체로 따로 만든다. part()로 앞 부품을 묶은 뒤에 부른다."""
    out = []
    for k in range(n): box((x + d * .004, y, z + gap * k), (.010, w, gap * .55), .002, m="EmitCoil"); out.append(part(f"Pip_{k:02d}"))
    return out
def vents(x0, x1, z, w, n=5, h=.10, slant=.35):
    """양옆의 기운 방열 홈(파낼 조각 목록을 돌려준다. cut(o, vents(...)))."""
    return [box((x0 + (x1 - x0) * (k + .5) / n, s * w, z), ((x1 - x0) / n * .5, .09, h), 0, (0, slant, 0)) for k in range(n) for s in (-1, 1)]
def rail(x0, x1, z, w=.10, up=True):
    """부착물 레일."""
    d = 1 if up else -1; o = box(((x0 + x1) / 2, 0, z + d * .02), (x1 - x0, w * 2, .05), .008, m="gun"); return cut(o, [box((x, 0, z + d * .045), (.042, 1, .035), 0) for x in np.arange(x0 + .08, x1 - .04, .10)])
def grip(x, z, h=1.05, lean=.27, w=.13, d=.27):
    """권총 손잡이. (x, z) = 윗면 가운데. 장갑 낀 손에 맞는 크기."""
    L = lambda k, o: x + o - lean * k * h; Z = lambda k: z - k * h
    poly([(L(0, -d), Z(0)), (L(0, d), Z(0)), (L(.18, d * .92), Z(.18)), (L(1, d * .95), Z(1)), (L(1, -d * 1.02), Z(1)), (L(.16, -d * .94), Z(.16))], -w, w, .035, m="dark")
    side([(L(.10, -d * .70), Z(.10)), (L(.10, d * .66), Z(.10)), (L(.94, d * .70), Z(.94)), (L(.94, -d * .74), Z(.94))], w - .008, .035, "rubber", .02)
    for k in np.linspace(.22, .86, 9):
        for s in (-1, 1): box((L(k, 0), s * (w + .028), Z(k)), (d * 1.15, .016, .026), .006, (0, -lean * .3, 0), m="fabric")
def guard(x0, x1, z, h=.42, w=.07):
    """장갑 낀 손가락이 들어가는 넓은 방아쇠울. 윗면 z."""
    o = poly([(x0, z), (x1, z), (x1, z - h * .35), (x1 - .10, z - h), (x0 + .02, z - h), (x0 - .06, z - h * .8)], -w, w, .016, m="gun"); return cut(o, [poly([(x0 + .05, z - .02), (x1 - .08, z - .02), (x1 - .08, z - h * .35), (x1 - .15, z - h + .08), (x0 + .05, z - h + .08), (x0 + .02, z - h * .7)], -.5, .5, .02)])
def trigger(x, z, h=.27): poly([(x - .05, z + .04), (x + .04, z + .04), (x + .05, z - h * .4), (x + .10, z - h), (x + .05, z - h - .01), (x - .02, z - h * .5)], -.045, .045, .014, m="steel")
def mark(x, z, w, h=.03, s=-1, y=.2): box((x, s * y, z), (w, .006, h), .002, m="hazard")

# ---------- 굽고 내보내기 ----------
def _bake(main, name, out, size):
    S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = 32; S.render.bake.margin = max(2, round(size * .0012))   # 섬 사이 틈보다 넓으면 이웃을 덮어 얼룩이 진다
    rest, only = [], []
    for o in main:
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
        bad = [o.data.materials[p.material_index].name not in sk.PAL for p in o.data.polygons]
        if all(bad): o.hide_render = True; only.append(o); continue
        if any(bad):
            sk.pick(o); S.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
            r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
        sk.pick(o); bpy.ops.object.material_slot_remove_unused()
    L = [o for o in main if o not in only]; sk.pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0015); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=.0015); bpy.ops.object.mode_set(mode="OBJECT")
    wear, dirt = S["gear_wear"]                                                       # 보급받은 제식 장비다: 녹과 기름때를 줄여 고철처럼 보이지 않게 한다
    for k, v in WEAR0.items(): sk.PAL[k] = (*sk.PAL[k][:3], v[0] * wear, v[1] * dirt)
    M = {sl.material for o in L for sl in o.material_slots}; use = [sk.paint_shader(m) for m in M]
    for m in M:
        nt = m.node_tree; bv = next(n for n in nt.nodes if n.type == "BEVEL"); bp = next(n for n in nt.nodes if n.type == "BUMP"); nt.links.new(bv.outputs[0], bp.inputs["Normal"])
        if S["gear_scale"] < 1: next(n for n in nt.nodes if n.type == "TEX_BRICK").inputs["Mortar Size"].default_value = 0       # 손에 드는 것에는 큰 판 이음새가 맞지 않는다
    IM = {}
    for kind in ("color", "orm", "normal"):
        im = IM[kind] = bpy.data.images.new(f"{name}_{kind}", size, size); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
        for u, tx in use: u(kind); tx.image = im
        sk.pick(L); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=True); im.filepath_raw = f"{out}/{name}_{kind}.png"; im.file_format = "PNG"; im.save()
    g = bpy.data.materials.new(name); g.use_nodes = True; nt = g.node_tree; b = nt.nodes["Principled BSDF"]
    def tex(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = IM[k]; return x
    nt.links.new(tex("color").outputs[0], b.inputs["Base Color"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm").outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    for o in L: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    for o in only: o.hide_render = False
    for o, r in rest: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
    for m in bpy.data.materials:
        if m.name in sk.EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 5
        elif m.name == "Glass": m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .55; m.surface_render_method = "BLENDED"

def finish(name, parts, out, pivots=None, parent=None, apart=None, size=4096, scale=.1, origin=(0, 0, 0), points=None, wear=None):
    """parts를 한 텍스처 세트로 굽고 {out}/{name}.blend/.fbx/_color/_orm/_normal.png를 쓴다.
    pivots {부품: 회전·이동 원점(만든 좌표)}, parent {부품: 부모 부품}(없으면 parts[0]의 자식), apart {부품: 굽는 동안 옮겨 둘 거리}(탄창처럼 속에 든 것), origin = 모델 원점(무기는 손잡이 위쪽 가운데).
    points {이름: 만든 좌표} = 빈 물체 P_이름으로 내보내는 기준점(총구, 조준선, 왼손 자리 등). wear = (벗겨짐, 때) 배율. 기본: 손에 드는 것 (.45, .3), 큰 것 (.7, .55).
    여러 물건(수류탄 6종 등)을 한 텍스처에 구울 때는 서로 떨어뜨려 만들고 parent={}, 각 물건의 pivots를 그 물건 바닥 가운데로 준다."""
    os.makedirs(out, exist_ok=True); bpy.context.scene["gear_scale"] = scale; bpy.context.scene["gear_wear"] = wear or ((.45, .3) if scale < 1 else (.7, .55)); pivots, apart = pivots or {}, apart or {}; solo = parent == {}; parent = parent or {}
    for o in parts: o.location = apart.get(o.name, (0, 0, 0))
    bpy.context.view_layer.update(); _bake(parts, name, out, size); og = Vector(origin); by = {o.name: o for o in parts}; at = {}
    for o in parts:
        o.location = (0, 0, 0); p = Vector(pivots.get(o.name, origin)) if not o.name.startswith("Pip") else sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices); o.data.transform(Matrix.Scale(scale, 4) @ Matrix.Translation(-p)); at[o.name] = (p - og) * scale; o.location = at[o.name]
    if not solo:
        for o in parts[1:]: q = by[parent.get(o.name, parts[0].name)]; o.parent = q; o.matrix_parent_inverse.identity(); o.location = at[o.name] - at[q.name]
    marks = []
    for k, p in (points or {}).items(): e = bpy.data.objects.new("P_" + k, None); bpy.context.scene.collection.objects.link(e); e.empty_display_size = .01; e.parent = None if solo else parts[0]; e.location = (Vector(p) - og) * scale; marks.append(e)
    bpy.context.view_layer.update(); tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts if not o.name.startswith("Pip")}; v = np.array([o.matrix_world @ w.co for o in parts for w in o.data.vertices])
    print("G", name, "크기(m)", (v.max(0) - v.min(0)).round(3), "삼각형", sum(tris.values()), tris); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}.blend"); sk.pick(parts + marks); bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); print("G 끝", name)

def preview(out, name, views=("right", "front", "rear", "top"), pose=None, res=(1400, 850), only=None):
    """finish() 뒤에 부른다. {out}/{name}_<보기>.jpg를 그린다. pose = 부품을 옮기는 함수(장전 자세 등), only = 그릴 물체 이름들."""
    s = bpy.context.scene; O = bpy.data.objects
    for o in list(O):
        if o.type in ("LIGHT", "CAMERA"): O.remove(o)
    if pose: pose(O); bpy.context.view_layer.update()
    L = [o for o in O if o.type == "MESH" and (not only or o.name in only)]
    for o in O:
        if o.type == "MESH": o.hide_render = o not in L
    v = np.array([o.matrix_world @ Vector(c) for o in L for c in o.bound_box]); lo, hi = Vector(v.min(0)), Vector(v.max(0)); c = (lo + hi) / 2; R = (hi - lo).length / 2
    s.render.engine = "CYCLES"; s.cycles.samples = 80; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; w = bpy.data.worlds.get("pv") or bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.10, .105, .11, 1); s.world = w
    for d, e, z, col in (((.5, -1, 1.1), 55, 1.0, (1, .94, .85)), ((-1, 1, 1), 55, .9, (.78, .88, 1)), ((.2, -1.3, -.3), 12, 1.6, (1, 1, 1)), ((1.3, .7, .6), 30, .6, (1, .82, .62))):
        l = O.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e * R * R; l.data.size = z * R; l.data.color = col; l.location = c + Vector(d) * R * 1.6; l.rotation_euler = (c - l.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(l)
    cam = O.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.clip_start = R * .02; cam.data.clip_end = R * 50; cam.data.lens = 70; s.render.resolution_x, s.render.resolution_y = res; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 90
    D = dict(right=(0, -1, .04), left=(0, 1, .04), front=(.9, -.75, .32), rear=(-1, -.55, .42), top=(-.12, -.35, 1), low=(.7, -.9, -.35))
    for n in views:
        cam.location = c + Vector(D[n]).normalized() * R * 4.3; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}/{name}_{n}.jpg"; bpy.ops.render.render(write_still=True)
