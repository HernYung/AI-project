"""개척함 내부 모듈(벽·바닥·천장·문)과 소품, 중장비를 Blender로 만들고 재질을 굽는다. 크레딧을 쓰지 않는다.
사용: blender -b --python ship_kit.py -- 출력폴더 [크기=4096] [구울 세트,…]
      세트를 고르면 그것만 kit_<세트>.blend 하나로 만든다(ship_build.py는 폴더의 kit*.blend를 모두 읽는다)
출력: kit.blend(모듈마다 물체 하나, 원점 = 바닥 가운데, 방 안쪽·앞 = -Y), <세트>_color/normal/orm.png
      세트는 SETS. ORM = 가림, 거칠기, 금속성(glTF 순서). 빛나는 면·유리·화면은 굽지 않고 따로 재질(Emit*, Glass, Screen)로 남긴다.
색과 거칠기는 Tripo로 만든 선체 텍스처에서 잰 값에 맞췄다: 도장 sRGB (95,96,88) 안팎, 금속성 0에 가까움, 거칠기 0.4~0.8.
모듈 규격: 폭 3.0m, 높이 3.2m, 깊이 0.3m 안."""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix

W, H = 3.0, 3.2
SETS = dict(kit_wall=["wall_plain", "wall_pipe", "wall_tech", "wall_hangar", "wall_low"], kit_deck=["floor", "ceiling", "door", "door_leaf", "locker", "strip", "window", "stair", "steps", "rail", "catwalk", "truss", "plank", "anchor", "jamb", "hatch_in", "pedestal", "jet"],
            kit_prop=["helm", "chair", "cryo", "bunk", "bench", "table", "crate", "rack", "planter", "machine", "reactor"], kit_heavy=["container", "lift", "crane", "cab_rover", "cab_strider", "dash_scout"],
            kit_deco=["toolwall", "galley", "cylinders", "extinguisher", "pallet", "charger", "monitors", "tray", "chain", "chock", "line", "hosereel", "beacon", "stool", "clutter", "shelf", "duffel", "cart", "winch"])
# 재질: (sRGB 색, 거칠기, 금속성, 벗겨짐 0~1, 얼룩 0~1)
PAL = dict(paint=((88, 90, 78), .55, .03, 1, 1), paint2=((104, 104, 93), .58, .03, 1, 1), dark=((48, 49, 45), .5, .08, .9, .8), steel=((100, 98, 90), .42, .4, .8, 1), copper=((92, 70, 54), .42, .35, .2, .7),
           rubber=((24, 24, 23), .78, 0, 0, .4), orange=((108, 58, 28), .6, .02, 1, 1), hazard=((112, 80, 34), .6, .02, 1, 1), fabric=((50, 52, 50), .92, 0, 0, .4), blanket=((74, 78, 62), .95, 0, 0, .35),
           pillow=((122, 118, 104), .95, 0, 0, .5), hull=((108, 107, 97), .6, .03, 1, 1), soil=((38, 30, 22), .95, 0, 0, .5), leaf=((96, 134, 60), .7, 0, 0, .5), tread=((72, 72, 68), .48, .15, 1, .9))
EMIT = dict(EmitWhite=((255, 238, 214), 6), EmitAmber=((255, 150, 40), 6), EmitGreen=((90, 255, 130), 4), EmitCyan=((110, 220, 255), 5), EmitRed=((255, 40, 24), 6), EmitGrow=((255, 190, 235), 5))
CUR = "paint"
def tag(n):
    """다음에 만드는 조각의 재질."""
    global CUR; CUR = n
class mt:
    def __init__(s, n): s.n = n
    def __enter__(s): s.o = CUR; tag(s.n)
    def __exit__(s, *a): tag(s.o)

rnd = random.Random(7); OBJ = []
def _add(o, bevel=0.012, seg=2):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel:
        m = o.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = seg; m.limit_method = "ANGLE"; m.angle_limit = math.radians(35); bpy.ops.object.modifier_apply(modifier="b")
    n = CUR; o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n)); OBJ.append(o); return o
def box(c, s, b=.012, rot=(0, 0, 0), seg=2, m=None):
    if m:
        with mt(m): return box(c, s, b, rot, seg)
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.object; o.scale = s; return _add(o, b, seg)
def cyl(p, q, r, n=20, b=0, r2=None, m=None):
    if m:
        with mt(m): return cyl(p, q, r, n, b, r2)
    p, q = Vector(p), Vector(q); bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r if r2 is None else r2, depth=(q - p).length, vertices=n, location=(p + q) / 2); o = bpy.context.object
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (q - p).to_track_quat("Z", "Y"); return _add(o, b)
def ring(c, ax, R, r, n=32, m=None):
    if m:
        with mt(m): return ring(c, ax, R, r, n)
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=n, minor_segments=8, location=c); o = bpy.context.object; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector(ax).to_track_quat("Z", "Y"); return _add(o, 0)
def ball(c, r, s=(1, 1, 1), m=None):
    if m:
        with mt(m): return ball(c, r, s)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=14, location=c); o = bpy.context.object; o.scale = s; return _add(o, 0)
def hose(pts, r=.03, m="rubber"):
    if m and m != CUR:
        with mt(m): return hose(pts, r, None)
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 3; c.resolution_u = 8; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 3
    for k, p in enumerate(pts): s.points[k].co = (*p, 1)
    o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.convert(target="MESH"); return _add(bpy.context.object, 0)
def poly(pts, y0, y1, b=.012, m=None):
    if m:
        with mt(m): return poly(pts, y0, y1, b)
    """XZ 평면 다각형을 y0~y1로 두껍게."""
    bm = bmesh.new(); f = bm.faces.new([bm.verts.new((x, y0, z)) for x, z in pts]); r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in r["geom"]:
        if isinstance(v, bmesh.types.BMVert): v.co.y = y1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("p", me); bpy.context.collection.objects.link(o); return _add(o, b)
def cham(x0, x1, z0, z1, c): return [(x0 + c, z0), (x1 - c, z0), (x1, z0 + c), (x1, z1 - c), (x1 - c, z1), (x0 + c, z1), (x0, z1 - c), (x0, z0 + c)]
def bolt(x, y, z, r=.024):
    with mt("dark"): cyl((x, y + .002, z), (x, y - .007, z), r * 1.5, 14)
    with mt("steel"): cyl((x, y, z), (x, y - .026, z), r, 6, .003)
def rivets(pts, y, r=.0125):
    """벽(-Y 쪽)에 박은 둥근 머리 리벳을 한 물체로."""
    bm = bmesh.new(); ring_ = [(math.cos(k * math.pi / 3), math.sin(k * math.pi / 3)) for k in range(6)]
    for x, z in pts:
        a, b_ = ([bm.verts.new((x + c * r * q, y - d, z + s_ * r * q)) for c, s_ in ring_] for q, d in ((1.0, -.002), (.72, r * .62))); t = bm.verts.new((x, y - r * .85, z))
        for k in range(6): j = (k + 1) % 6; bm.faces.new((a[k], a[j], b_[j], b_[k])); bm.faces.new((b_[k], b_[j], t))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "steel")
def row(p, q, gap=.115):
    n = max(1, round(math.dist(p, q) / gap)); return [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(1, n)]
def plate(x0, x1, z0, z1, y, t=.03, c=.05, bolts=True, b=.015, m=None):
    if m:
        with mt(m): return plate(x0, x1, z0, z1, y, t, c, bolts, b)
    t = t * 1.5 if t < .1 else t; poly(cham(x0, x1, z0, z1, c), y, y - t, b)
    if bolts:
        k = .055
        for x in (x0 + k + .02, x1 - k - .02):
            for z in (z0 + k + .02, z1 - k - .02): bolt(x, y - t, z)
        if min(x1 - x0, z1 - z0) > .42:                                                  # 큰 판은 둘레를 리벳으로 박는다
            e = k + .02; A, B, C_, D_ = (x0 + e, z0 + e), (x1 - e, z0 + e), (x1 - e, z1 - e), (x0 + e, z1 - e); rivets(row(A, B) + row(B, C_) + row(C_, D_) + row(D_, A), y - t)
def louver(x0, x1, z0, z1, y, n):
    with mt("rubber"): box(((x0 + x1) / 2, y - .003, (z0 + z1) / 2), (x1 - x0, .006, z1 - z0), 0)
    for a_ in ((x0, z0, x0 + .035, z1), (x1 - .035, z0, x1, z1), (x0, z0, x1, z0 + .035), (x0, z1 - .035, x1, z1)): box(((a_[0] + a_[2]) / 2, y - .02, (a_[1] + a_[3]) / 2), (a_[2] - a_[0], .04, a_[3] - a_[1]), .006)
    for i in range(n): box(((x0 + x1) / 2, y - .012, z0 + .06 + (z1 - z0 - .12) * (i + .5) / n), (x1 - x0 - .06, .05, .012), 0, (.6, 0, 0), m="dark")
def handle(x, y, z, w=.18, vert=False):
    d = Vector((0, 0, w / 2)) if vert else Vector((w / 2, 0, 0)); p = Vector((x, y, z)); hose([p - d, p - d + Vector((0, -.065, 0)), p + d + Vector((0, -.065, 0)), p + d], .017, "steel")
def hulk(x0, x1, y0, y1, z0, z1, p=.09, m="paint", plinth=.1, front=True):
    """주물 틀에 두꺼운 판을 볼트로 박은 몸통. 앞 = -Y(y0). p = 모서리 기둥 굵기."""
    e = p * .28; box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0 - e * 2, y1 - y0 - e * 2, z1 - z0), .01, m="dark")
    for x in (x0 + p / 2, x1 - p / 2):
        for y in (y0 + p / 2, y1 - p / 2): box((x, y, (z0 + z1) / 2), (p, p, z1 - z0), p * .22, m=m)
    box(((x0 + x1) / 2, (y0 + y1) / 2, z0 + plinth / 2), (x1 - x0 + .05, y1 - y0 + .05, plinth), .02, m="dark"); box(((x0 + x1) / 2, (y0 + y1) / 2, z1 - p * .4), (x1 - x0 + .03, y1 - y0 + .03, p * .8), .02, m=m)
    for x in (x0 + p / 2, x1 - p / 2):
        for z in (z0 + plinth + p * .7, z1 - p * 1.4): bolt(x, y0, z, p * .2)
    for s in (-1, 1):                                                                    # 옆판과 버팀쇠
        x = x0 + e if s < 0 else x1 - e; box((x + s * .012, (y0 + y1) / 2, (z0 + plinth + z1 - p) / 2), (.03, max(.03, y1 - y0 - p * 2.4), (z1 - z0 - plinth - p) * .9), .008, m="paint2")
    if front and x1 - x0 > p * 4: plate(x0 + p * 1.25, x1 - p * 1.25, z0 + plinth + .02, z1 - p - .02, y0 + e, .02, min(.05, (x1 - x0) * .08), True, m="paint2")
def bar(p, q, r=.022, m="steel"):
    """굵은 손잡이 봉: 양 끝에 받침쇠."""
    p, q = Vector(p), Vector(q); cyl(p, q, r, 16, m=m); d = (q - p).normalized() * r; [box(k + Vector((0, r * 1.6, 0)), (r * 3.2, r * 4.4, r * 3.2), .006, m="dark") for k in (p + d, q - d)]
def frame_posts(d=.2):
    """모듈 양 끝 기둥 반쪽(이웃 모듈과 만나 기둥 하나가 된다)과 위아래 턱."""
    with mt("dark"):
        for s in (-1, 1):
            poly([(s * W / 2, 0), (s * (W / 2 - .13), 0), (s * (W / 2 - .13), H - .32), (s * (W / 2 - .3), H), (s * W / 2, H)], 0, -d, .015)
            for z in (.45, 1.25, 2.05, 2.7): bolt(s * (W / 2 - .065), -d, z, .026)
            rivets([(s * (W / 2 - x_), .3 + .1 * k_) for x_ in (.03, .1) for k_ in range(25)], -d)
        poly([(-W / 2 + .1, 0), (W / 2 - .1, 0), (W / 2 - .1, .22), (-W / 2 + .1, .22)], 0, -.13, .015)
        poly([(-W / 2 + .1, H - .14), (W / 2 - .1, H - .14), (W / 2 - .1, H), (-W / 2 + .1, H)], 0, -.17, .015)
def back(m="dark"): box((0, .03, H / 2), (W, .06, H), 0, m=m)

def wall_plain():
    back(); frame_posts()
    with mt("paint"): plate(-1.34, -.03, .27, 1.12, 0, .05, .08); plate(.03, 1.34, .27, 1.12, 0, .05, .08)
    with mt("paint2"): plate(-1.34, .52, 1.18, 2.52, 0, .04, .12); plate(-1.3, 1.3, 2.7, 3.02, 0, .035, .05)
    plate(.58, 1.34, 1.18, 2.52, 0, .06, .09, m="paint"); box((0, -.045, 2.62), (2.64, .09, .1), .015, m="dark"); box((0, -.075, 2.565), (2.5, .03, .014), 0, m="EmitWhite")
    plate(-1.16, -.35, 1.42, 2.28, -.04, .02, .07, m="paint"); louver(.72, 1.2, 1.36, 1.86, -.06, 7); plate(.72, 1.2, 2.0, 2.36, -.06, .025, .03, m="orange")
    handle(.96, -.085, 2.18, .16); handle(-.68, -.05, .92, .22); handle(.68, -.05, .92, .22)
    box((0, -.06, 1.85), (.05, .05, .9), .01, m="steel"); box((.3, -.045, 1.85), (.22, .02, .34), .006, m="dark")
def wall_pipe():
    back(); frame_posts(); plate(-1.34, 1.34, .27, .8, 0, .05, .06, m="paint"); plate(-1.34, -.55, .86, 2.95, 0, .035, .08, m="paint2")
    for x, r, m in ((-.36, .06, "copper"), (-.18, .06, "steel"), (.06, .095, "paint"), (.32, .045, "copper"), (.44, .045, "steel"), (.56, .045, "orange")):
        cyl((x, -.12, .22), (x, -.12, H - .1), r, 24, m=m)
        for z in (.95, 1.75, 2.6): cyl((x, -.12, z - .03), (x, -.12, z + .03), r + .018, 24, .004, m="dark")
    for z in (1.3, 2.25):
        box((.1, -.07, z), (1.15, .12, .07), .01, m="dark"); [bolt(x, -.13, z) for x in (-.27, -.06, .2, .5)]
    with mt("orange"):
        ring((.06, -.27, 1.55), (0, 1, 0), .13, .016, 28); [cyl((.06, -.27, 1.55), (.06 + .13 * math.cos(t), -.27, 1.55 + .13 * math.sin(t)), .01, 8) for t in (0, 2.09, 4.19)]
    cyl((.06, -.27, 1.55), (.06, -.12, 1.55), .022, 12, m="steel")
    plate(.75, 1.34, .86, 1.75, 0, .11, .05, m="paint"); cyl((1.04, -.11, 1.45), (1.04, -.15, 1.45), .13, 28, .008, m="steel"); cyl((1.04, -.15, 1.45), (1.04, -.154, 1.45), .108, 28, m="pillow")
    box((1.06, -.157, 1.47), (.1, .004, .012), 0, (0, .7, 0), m="orange"); plate(.84, 1.25, .95, 1.2, -.11, .02, .02, m="hazard"); louver(.78, 1.32, 1.85, 2.9, 0, 12)
    hose([(-1.0, -.03, 1.0), (-1.0, -.14, 1.3), (-.85, -.14, 1.9), (-1.1, -.12, 2.4), (-1.0, -.03, 2.8)], .028); hose([(-1.12, -.03, 1.0), (-1.15, -.12, 1.4), (-1.0, -.13, 2.0), (-1.2, -.1, 2.5), (-1.14, -.03, 2.8)], .02, "copper")
def wall_tech():
    back(); frame_posts(); plate(-1.34, 1.34, .27, .92, 0, .28, .06, m="paint"); box((0, -.2, .96), (2.7, .42, .05), .01, m="steel")
    for x in (-.9, 0, .9): louver(x - .36, x + .36, .4, .8, -.28, 5)
    plate(-1.34, -.42, 1.08, 2.35, 0, .09, .07, m="paint"); plate(-.36, .62, 1.08, 2.35, 0, .12, .07, m="paint2"); plate(.68, 1.34, 1.08, 2.35, 0, .07, .07, m="dark")
    box((-.88, -.095, 1.86), (.78, .03, .6), .012, m="rubber"); box((.13, -.125, 1.8), (.84, .03, .74), .012, m="rubber"); scr((-.88, -.112, 1.86), .72, .54, 0); scr((.13, -.142, 1.8), .78, .68, 1)
    for r in range(3):
        for c in range(6): box((-1.13 + c * .1, -.1, 1.22 + r * .09), (.06, .03, .05), .006, m="pillow" if (r * 7 + c) % 5 else "orange")
    for r in range(5):
        for c in range(4): cyl((.8 + c * .135, -.07, 1.25 + r * .22), (.8 + c * .135, -.1, 1.25 + r * .22), .03 if (r + c) % 3 else .045, 14, .003, m=("steel", "EmitAmber", "steel", "EmitGreen", "steel", "steel", "EmitCyan")[(r * 3 + c * 5) % 7])
    for c in range(8): box((-.2 + c * .095, -.13, 1.28), (.045, .05, .12), .006, m="steel")
    plate(-1.34, 1.34, 2.42, 3.0, 0, .16, .06, m="paint"); louver(-1.2, -.3, 2.52, 2.9, -.16, 5); plate(.6, 1.24, 2.52, 2.9, -.16, .02, .03, m="hazard")
    for x in (.1, .4): cyl((x, -.16, 2.7), (x, -.2, 2.7), .09, 24, .005, m="steel"); cyl((x, -.2, 2.7), (x, -.203, 2.7), .075, 24, m="pillow")
    for x in (-.39, .65): hose([(x, -.05, 2.42), (x, -.17, 2.2), (x + .02, -.15, 1.5), (x, -.05, 1.05)], .018)
def wall_hangar():
    back()
    with mt("dark"):
        for x in (-1.36, 0, 1.36):
            box((x, -.13, H / 2), (.1, .26, H), .012); box((x, -.27, H / 2), (.27, .03, H), .008); [bolt(x + d, -.285, z, .016) for z in (.3, .95, 1.6, 2.25, 2.9) for d in (-.09, .09)]
        box((0, -.2, 1.55), (3.0, .16, .1), .012); rivets([(x + d, .12 + .1 * k_) for x in (-1.36, 0, 1.36) for d in (-.115, .115) for k_ in range(31)], -.285); rivets([(-1.45 + .1 * k_, 1.55) for k_ in range(30)], -.28)
    for x in (-.68, .68):
        plate(x - .52, x + .52, .12, 1.5, 0, .05, .1, m="paint"); plate(x - .52, x + .52, 1.6, 3.08, 0, .05, .1, m="paint2")
        with mt("dark"): poly([(x - .4, .3), (x - .3, .22), (x + .42, 1.28), (x + .32, 1.38)], -.05, -.075, .006); poly([(x + .4, .3), (x + .3, .22), (x - .42, 1.28), (x - .32, 1.38)], -.05, -.08, .006)
    plate(-1.05, -.31, 2.0, 2.75, -.05, .05, .05, m="paint"); louver(.33, 1.03, 2.0, 2.75, -.05, 8); [ring((x, -.16, .5), (1, 0, 0), .07, .015, 20, m="hazard") for x in (-1.2, 1.2)]
    box((0, -.29, .55), (.27, .008, 1.0), 0, m="hazard")
def floor():
    back("rubber")
    for x in (-.75, .75):
        for z in (.8, 2.4):
            plate(x - .735, x + .735, z - .785, z + .785, 0, .025, .04, True, .006, m="dark")
            for i in range(10):
                for j in range(11): box((x - .54 + i * .12, -.027, z - .6 + j * .12), (.075, .008, .018), 0, (0, math.radians(45 if (i + j) % 2 else -45), 0), m="tread")
def ceiling():
    back()
    with mt("dark"):
        for s in (-1, 1): box((s * 1.43, -.1, H / 2), (.14, .2, H), .015)
        for z in (.08, H / 2, H - .08): box((0, -.08, z), (2.8, .16, .14), .012)
    for z0 in (.2, 1.72):
        with mt("paint2"): plate(-1.3, -.42, z0, z0 + 1.26, 0, .04, .06); plate(.42, 1.3, z0, z0 + 1.26, 0, .04, .06)
        box((0, -.04, z0 + .63), (.5, .08, 1.2), .02, m="dark"); box((0, -.083, z0 + .63), (.3, .012, 1.02), .004, m="EmitWhite")
    cyl((-1.12, -.13, 0), (-1.12, -.13, H), .05, 16, m="copper"); cyl((-.98, -.13, 0), (-.98, -.13, H), .05, 16, m="steel")
    box((.86, -.12, H / 2), (.46, .16, H), .02, m="paint"); [box((.86, -.12, z), (.5, .2, .05), .006, m="dark") for z in (.5, 1.2, 1.95, 2.7)]
def door():
    """가운데 1.5×2.4 문 구멍과 둘레 틀. 문짝은 door_leaf."""
    for s in (-1, 1):
        poly([(s * .78, 0), (s * W / 2, 0), (s * W / 2, H), (s * .3, H), (s * .3, 2.46), (s * .62, 2.46), (s * .78, 2.3)], .06, -.16, .015, m="paint")
        x0, x1 = sorted((s * .92, s * 1.42)); plate(x0, x1, .25, 1.0, -.16, .03, .05, m="paint2"); plate(x0, x1, 1.75, 2.85, -.16, .03, .05, m="paint2")
        box((s * .83, -.2, 1.2), (.11, .13, 2.35), .02, m="dark"); rivets([(s * .83, .15 + .11 * k_) for k_ in range(20)], -.265); box((s * .83, -.262, 1.2), (.06, .01, .3), .003, m="hazard")
    box((0, -.05, 2.82), (.62, .22, .76), .015, m="paint"); box((0, -.2, 2.62), (1.78, .13, .17), .022, m="dark"); rivets([(-.8 + .1 * k_, 2.62) for k_ in range(17) if abs(k_ - 8) > 3], -.265); box((0, -.262, 2.62), (.5, .01, .07), .003, m="hazard"); plate(-.24, .24, 2.75, 3.1, -.16, .03, .03, m="dark"); box((0, -.2, 2.93), (.3, .03, .08), .006, m="EmitAmber")
def door_leaf():
    """오른쪽(+X) 방폭문짝 하나. 왼쪽은 뒤집어 쓴다. 원점 = 문 가운데 바닥."""
    poly([(.005, .02), (.775, .02), (.775, 2.29), (.615, 2.45), (.005, 2.45)], .05, -.05, .014, m="paint")
    for y, f in ((-.05, 1), (.05, -1)):
        for z in (.14, 1.02, 1.56, 2.2): box((.39, y - f * .02, z), (.68, .045, .13), .014, m="dark"); [cyl((x, y - f * .035, z), (x, y - f * .058, z), .024, 6, .003, m="steel") for x in (.13, .39, .65)]
        for x in (.075, .70): box((x, y - f * .018, 1.17), (.1, .04, 2.1), .012, m="dark")
        box((.39, y - f * .012, .58), (.5, .03, .7), .014, m="paint2"); box((.39, y - f * .012, 1.29), (.5, .03, .36), .014, m="paint2"); box((.39, y - f * .03, 1.29), (.4, .012, .07), .004, m="hazard")
        box((.39, y - f * .02, 1.88), (.44, .045, .44), .03, m="steel"); box((.39, y - f * .044, 1.88), (.28, .006, .28), .01, m="Glass"); [box((x, y - f * .05, 1.88), (.022, .02, .32), .005, m="dark") for x in (.33, .45)]
        cyl((.2, y - f * .075, .94), (.2, y - f * .075, 1.24), .022, 14, m="steel"); [box((.2, y - f * .055, z), (.06, .06, .05), .01, m="dark") for z in (.94, 1.24)]
def locker():
    back(); box((0, -.17, .1), (2.96, .36, .2), .02, m="dark"); box((0, -.17, H - .1), (2.96, .36, .2), .02, m="dark"); box((0, -.14, H / 2), (2.94, .28, H - .3), .01, m="dark")
    for x in (-1.46, -.75, 0, .75, 1.46): box((x, -.17, H / 2), (.1, .36, H - .1), .02, m="paint"); [bolt(x, -.35, z) for z in (.35, 1.3, 2.17, 2.85)]
    for i in range(4):
        x = -1.1 + i * .735
        plate(x - .3, x + .3, .25, 2.08, -.27, .04, .06, True, m="paint2"); plate(x - .3, x + .3, 2.24, 2.94, -.27, .04, .06, True, m="paint"); box((x, -.29, 2.16), (.62, .08, .09), .014, m="dark")
        louver(x - .19, x + .19, 1.62, 1.94, -.33, 4); bar((x + .17, -.4, .95), (x + .17, -.4, 1.3)); box((x - .08, -.335, 1.2), (.2, .02, .1), .005, m="steel"); bar((x - .12, -.4, 2.45), (x + .12, -.4, 2.45), .018); [cyl((x - .3, -.33, z), (x - .3, -.33, z + .16), .026, 12, .004, m="steel") for z in (.5, 1.75)]
def strip():
    """층 사이 띠보. 3.0×0.4."""
    box((0, .03, .2), (W, .06, .4), 0, m="dark"); box((0, -.1, .2), (W, .2, .32), .02, m="dark"); box((0, -.2, .04), (W, .28, .06), .008, m="dark"); box((0, -.2, .36), (W, .28, .06), .008, m="dark"); [plate(x - .42, x + .42, .1, .3, -.2, .02, .03, True, m="paint2") for x in (-1, 0, 1)]
def pedestal():
    """호출 조작대. 높이 1.15m."""
    hulk(-.17, .17, -.13, .15, 0, .98, .08); box((0, -.02, 1.05), (.42, .36, .12), .025, (.5, 0, 0), m="dark"); box((0, -.055, 1.105), (.3, .22, .02), .01, (.5, 0, 0), m="rubber"); box((0, -.085, 1.105), (.2, .09, .015), .004, (.5, 0, 0), m="EmitCyan"); [cyl((x, .02, 1.14), (x, -.0, 1.185), .032, 16, .005, m=m) for x, m in ((-.08, "hazard"), (.08, "steel"))]; [box((s * .2, -.03, 1.12), (.035, .36, .1), .012, (.5, 0, 0), m="paint") for s in (-1, 1)]; hose([(.1, .16, .9), (.2, .22, .6), (.16, .18, .08)], .028)
def jet():
    """부양 추진 불꽃. 아래(-Z)로 1.7m."""
    cyl((0, 0, 0), (0, 0, -1.7), .3, 20, r2=.02, m="EmitCyan"); ring((0, 0, .02), (0, 0, 1), .32, .03, 24, m="dark")
def jamb():
    """출입구 옆면 판. 폭 0.8, 높이 3.2."""
    box((0, .03, 1.6), (.8, .06, 3.2), 0, m="dark"); plate(-.36, .36, .08, 1.5, 0, .03, .05, m="paint"); plate(-.36, .36, 1.58, 3.12, 0, .03, .05, m="paint2"); box((0, -.05, 1.2), (.05, .06, 1.6), .012, m="hazard")
def hatch_in():
    """거주 모듈 바깥문의 안쪽 판. 폭 2.0, 높이 3.05, 안쪽 = -Y."""
    box((0, .05, 1.525), (2.0, .1, 3.05), .02, m="dark"); plate(-.92, .92, .1, 1.05, 0, .04, .08, m="paint"); plate(-.92, .92, 1.95, 2.95, 0, .04, .08, m="paint"); plate(-.92, .92, 1.12, 1.88, 0, .05, .06, m="paint2"); ring((0, -.13, 1.5), (0, 1, 0), .24, .022, 32, m="orange"); [cyl((0, -.13, 1.5), (.24 * math.cos(t), -.13, 1.5 + .24 * math.sin(t)), .014, 8, m="steel") for t in (.5, 2.6, 4.7)]; cyl((0, -.14, 1.5), (0, -.04, 1.5), .05, 18, m="steel")
    [cyl((sx * .3, -.07, 1.5), (sx * .98, -.07, 1.5), .028, 12, m="steel") for sx in (-1, 1)]; [cyl((sx * .8, -.06, z), (sx * 1.0, -.06, z), .035, 12, m="steel") for sx in (-1, 1) for z in (.4, 2.6)]; box((0, -.05, 2.45), (.62, .03, .5), .03, m="dark"); box((0, -.067, 2.45), (.5, .006, .38), .01, m="Glass")
LOW = 2.3                                                                                 # 함교 천장 높이
def window():
    """함교 창 모듈. 3.0×2.3, 창은 z 0.85~1.95."""
    poly([(-1.5, 0), (1.5, 0), (1.5, .85), (-1.5, .85)], .06, -.1, .015, m="paint"); poly([(-1.5, 1.95), (1.5, 1.95), (1.5, LOW), (-1.5, LOW)], .06, -.14, .015, m="paint")
    for s in (-1, 1): box((s * 1.43, -.03, LOW / 2), (.14, .18, LOW), .015, m="dark")
    box((0, -.02, 1.4), (.07, .12, 1.12), .01, m="dark"); box((0, -.08, .87), (2.8, .16, .06), .012, m="dark"); box((0, .02, 1.4), (2.8, .012, 1.1), 0, m="Glass"); box((0, -.12, 1.99), (2.6, .05, .015), 0, m="EmitWhite")
    [plate(x - .6, x + .6, .15, .72, -.1, .03, .06, m="paint2") for x in (-.7, .7)]; [cyl((x, -.17, 2.13), (x, -.2, 2.13), .05, 16, .004, m="steel") for x in (-1.1, 1.1)]; plate(-.5, .5, 2.05, 2.22, -.14, .03, .02, m="dark"); [cyl((x, -.17, 2.135), (x, -.19, 2.135), .022, 12, m=n) for x, n in ((-.35, "EmitGreen"), (-.2, "EmitAmber"), (-.05, "steel"), (.1, "EmitGreen"), (.25, "steel"), (.38, "EmitRed"))]
def wall_low():
    """함교 뒷벽. 3.0×2.3."""
    box((0, .03, LOW / 2), (W, .06, LOW), 0, m="dark"); [box((s * 1.44, -.1, LOW / 2), (.12, .2, LOW), .015, m="dark") for s in (-1, 1)]; plate(-1.36, 1.36, .06, .72, 0, .2, .06, m="paint"); [louver(x - .5, x + .5, .18, .6, -.2, 6) for x in (-.65, .65)]
    plate(-1.36, .1, .8, 1.75, 0, .08, .06, m="paint2"); plate(.16, 1.36, .8, 1.75, 0, .06, .06, m="paint"); box((-.63, -.09, 1.3), (1.2, .03, .74), .012, m="rubber"); scr((-.63, -.107, 1.3), 1.12, .66, 7); plate(-1.36, 1.36, 1.83, 2.25, 0, .1, .05, m="paint"); box((0, -.11, 2.04), (2.4, .02, .05), .004, m="EmitWhite")
    for r in range(4):
        for c in range(6): cyl((.32 + c * .17, -.06, .95 + r * .2), (.32 + c * .17, -.09, .95 + r * .2), .035 if (r + c) % 3 else .05, 14, .003, m=("steel", "EmitAmber", "steel", "steel", "EmitGreen", "steel", "steel")[(r * 3 + c * 5) % 7])
def steps():
    """네 단, 높이 1.2m, 길이 1.5m, 폭 2.2m. +Y로 오른다."""
    for i in range(4): box((0, .1875 + i * .375, .3 * (i + 1) - .15), (2.0, .375, .3), .008, m="dark"); box((0, .19 + i * .375, .3 * (i + 1) + .003), (1.9, .3, .012), .003, m="tread"); box((0, .02 + i * .375, .3 * (i + 1) - .03), (2.0, .04, .062), .005, m="hazard")
    for s in (-1, 1): prism([(0, 0), (1.5, 0), (1.5, 1.3), (0, .35)], s * 1.0, s * 1.1, "paint", .012); [cyl((s * 1.05, y, .3 + y * .7), (s * 1.05, y, 1.25 + y * .75), .022, 12, m="steel") for y in (.12, 1.38)]; cyl((s * 1.05, .05, 1.3), (s * 1.05, 1.45, 2.33), .028, 14, m="hazard")
def plank():
    """경사로 연장판 3.0×1.5. 원점 = 위쪽 끝 윗면 가운데, +Y로 뻗는다."""
    box((0, .75, -.05), (3.0, 1.5, .1), .012, m="dark"); [box((0, .1 + i * .13, .004), (2.8, .035, .016), .004, m="tread") for i in range(11)]; [box((s * 1.45, .75, .02), (.1, 1.5, .08), .012, m="hazard") for s in (-1, 1)]; box((0, 1.47, -.04), (3.0, .06, .1), .015, m="hazard")
def anchor():
    """거주 모듈 고정 나사못. 원점 = 발판 윗면, 아래로 1.5m."""
    cyl((0, 0, .5), (0, 0, -1.3), .06, 18, m="steel"); cyl((0, 0, -1.3), (0, 0, -1.55), .06, 18, r2=.005, m="steel"); cyl((0, 0, .5), (0, 0, .62), .12, 6, .01, m="hazard"); cyl((0, 0, .02), (0, 0, .12), .17, 24, .01, m="dark"); bm = bmesh.new(); n = 60; V = [[bm.verts.new((r * math.cos(t), r * math.sin(t), -1.35 + 1.1 * t / (6 * math.pi))) for r in (.05, .17)] for t in np.linspace(0, 6 * math.pi, n)]
    [bm.faces.new((V[i][0], V[i][1], V[i + 1][1], V[i + 1][0])) for i in range(n - 1)]; raw(bm, "steel")

def prism(yz, x0, x1, m, b=.015):
    """YZ 단면을 x0~x1로 뽑는다."""
    bm = bmesh.new(); f = bm.faces.new([bm.verts.new((x0, y, z)) for y, z in yz]); r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in r["geom"]:
        if isinstance(v, bmesh.types.BMVert): v.co.x = x1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("c"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("c", me); bpy.context.collection.objects.link(o)
    with mt(m): return _add(o, b)
def raw(bm, m):
    me = bpy.data.meshes.new("r"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("r", me); bpy.context.collection.objects.link(o)
    with mt(m): return _add(o, 0)
def scr(c, w, h, tile, tilt=0.0):
    """화면: 앞(-Y)을 보는 평면. Screens.png 4×2 칸 중 tile. tilt = 위쪽이 뒤로 눕는 각."""
    c = Vector(c); u = Vector((0, math.sin(tilt), math.cos(tilt))); bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); V = [bm.verts.new(c + Vector((sx * w / 2, 0, 0)) + u * (sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; f = bm.faces.new(V); col, row = tile % 4, tile // 4
    for l, (x, y) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = ((col + .02 + x * .96) / 4, 1 - (row + 1) / 2 + (.02 + y * .96) / 2)
    raw(bm, "Screen")

def stair():
    """12단, 높이 3.6m, 길이 4.5m, 폭 1.2m. 원점 = 첫 단 앞 가운데 바닥, +Y로 오른다."""
    for i in range(12): box((0, .1875 + i * .375, .3 * (i + 1) - .025), (1.14, .36, .05), .006, m="tread"); box((0, .02 + i * .375, .3 * (i + 1) - .025), (1.14, .035, .055), .004, m="steel")
    for s in (-1, 1):
        prism([(-.05, 0), (.35, 0), (4.5, 3.32), (4.5, 3.6), (4.2, 3.6), (-.05, .22)], s * .57, s * .63, "dark", .008)
        for k in range(4): y = .25 + k * 1.33; cyl((s * .6, y, y * .8), (s * .6, y, y * .8 + 1.05), .022, 12, m="steel")
        cyl((s * .6, .1, 1.13), (s * .6, 4.4, 4.57), .028, 14, m="steel"); cyl((s * .6, .2, .7), (s * .6, 4.4, 4.06), .016, 12, m="steel")
def rail():
    for x in (-1.47, -.5, .5, 1.47): cyl((x, 0, 0), (x, 0, 1.05), .03, 12, m="dark"); box((x, 0, .03), (.15, .13, .06), .012, m="dark")
    cyl((-1.5, 0, 1.07), (1.5, 0, 1.07), .034, 14, m="steel"); [cyl((-1.5, 0, z), (1.5, 0, z), .014, 12, m="steel") for z in (.4, .73)]; box((0, 0, .08), (3.0, .02, .14), .004, m="dark")
def catwalk():
    """3.0×1.5m 통로 한 칸. 윗면 z=0, 벽 쪽 +Y."""
    with mt("dark"):
        [box((0, y, -.09), (3.0, .08, .18), .008) for y in (-.71, .71)]; [box((x, 0, -.09), (.08, 1.36, .16), .006) for x in (-1.46, -.5, .5, 1.46)]
    [box((0, -.62 + i * .062, -.012), (2.96, .012, .024), 0, m="tread") for i in range(21)]; [box((x, 0, -.014), (.012, 1.34, .018), 0, m="steel") for x in np.arange(-1.35, 1.4, .3)]
    rivets([(-1.45 + .1 * k_, -.09) for k_ in range(30)], -.75, .014); box((0, -.755, -.09), (.4, .012, .1), 0, m="hazard")
    for x in (-1.0, 1.0): cyl((x, -.6, -.18), (x, .72, -.95), .035, 12, m="dark"); box((x, .73, -.9), (.16, .04, .3), .01, m="dark")
def truss():
    """격납고 천장 트러스 한 줄(폭 12m, X 방향). 아랫면 z=0."""
    with mt("dark"):
        [box((0, 0, z), (12.0, .22, .1), .01) for z in (.05, .6)]; [cyl((x, 0, .08 if k % 2 else .58), (x + .75, 0, .58 if k % 2 else .08), .035, 10) for k, x in enumerate(np.arange(-6, 5.9, .75))]
    for x in (-3.6, 0, 3.6): box((x, 0, -.06), (1.5, .3, .12), .02, m="paint"); box((x, 0, -.125), (1.35, .2, .012), .004, m="EmitWhite")

# ---------- 소품: 원점 바닥 가운데, 앞이 -Y ----------
def helm():
    """함교 조종대: 창을 가리지 않게 낮다. 폭 2.2m, 높이 0.95m."""
    prism([(-.3, 0), (.35, 0), (.35, .95), (.25, .98), (-.42, .76), (-.42, .68), (-.3, .6)], -1.1, 1.1, "paint", .02); a = math.atan2(.22, .67); q = lambda t, h=.012: (-.42 + .67 * t - math.sin(a) * h, .76 + .22 * t + math.cos(a) * h)
    for x, w, t in ((-.66, .74, 0), (.12, .7, 1)):
        y, z = q(.6); box((x, y, z - .005), (w, .46, .02), .008, (a, 0, 0), m="rubber"); y, z = q(.6, .02); scr((x, y, z), w - .06, .4, t, math.pi / 2 - a)
    for r in range(4):
        for c in range(4): y, z = q(.25 + r * .19, .01); box((.62 + c * .11, y, z), (.08, .085, .03), .007, (a, 0, 0), m="EmitAmber" if (r * 3 + c) % 7 == 0 else "EmitGreen" if (r + c * 2) % 9 == 4 else "pillow")
    for x in (-.8, .55): cyl((x, -.36, .8), (x, -.4, .98), .016, 10, m="steel"); box((x, -.41, 1.0), (.24, .05, .05), .018, m="rubber")
    [plate(x - .48, x + .48, .1, .54, -.3, .03, .05, m="paint2") for x in (-.53, .53)]; box((0, -.31, .6), (2.1, .02, .03), 0, m="hazard")
def chair():
    cyl((0, 0, 0), (0, 0, .07), .36, 8, .015, m="dark"); [cyl((.28 * math.cos(t), .28 * math.sin(t), .07), (.28 * math.cos(t), .28 * math.sin(t), .095), .025, 6, .003, m="steel") for t in (.4, 1.45, 2.5, 3.54, 4.6, 5.65)]; cyl((0, 0, .07), (0, 0, .42), .1, 20, m="steel"); cyl((0, 0, .07), (0, 0, .24), .14, 20, .012, m="dark"); box((0, 0, .43), (.62, .58, .1), .02, m="paint"); box((0, -.02, .54), (.54, .56, .14), .045, (0, 0, 0), 3, m="fabric")
    box((0, .3, .98), (.5, .14, .85), .045, (-.16, 0, 0), 3, m="fabric"); box((0, .385, .96), (.66, .1, .92), .02, (-.16, 0, 0), m="paint"); box((0, .4, 1.5), (.36, .15, .24), .04, (-.16, 0, 0), 3, m="fabric"); [box((s * .3, .32, .98), (.08, .2, .9), .018, (-.16, 0, 0), m="dark") for s in (-1, 1)]
    for s in (-1, 1): box((s * .36, .02, .77), (.12, .5, .08), .02, m="rubber"); box((s * .36, .1, .6), (.09, .22, .3), .018, m="dark"); box((s * .2, .21, 1.0), (.09, .05, .6), .02, (-.16, 0, 0), 3, m="blanket")
def cryo():
    """세워 둔 동면 캡슐: 장갑 틀에 물린 압력 용기."""
    box((0, .1, .13), (1.24, 1.16, .26), .035, m="dark"); box((0, .42, 1.25), (1.06, .36, 2.2), .04, m="paint")
    for s in (-1, 1):
        box((s * .5, .08, 1.22), (.2, .78, 1.98), .035, m="paint"); box((s * .395, -.2, 1.25), (.02, .03, 1.5), .004, m="EmitCyan"); cyl((s * .63, .3, .24), (s * .63, .3, 2.1), .06, 16, m="steel"); [cyl((s * .63, .3, z), (s * .63, .3, z + .1), .085, 8, .008, m="dark") for z in (.5, 1.15, 1.8)]
        for z in (.55, 1.22, 1.9): box((s * .52, .04, z), (.24, .84, .13), .02, m="dark"); [bolt(s * .52 + d, -.38, z, .022) for d in (-.06, .06)]
    box((0, .06, 2.32), (1.24, .94, .28), .05, m="paint"); box((0, -.02, .32), (1.08, .7, .24), .04, m="paint2"); [bolt(x, -.41, 2.42, .024) for x in (-.5, -.36, .36, .5)]; box((0, .22, 1.25), (.76, .1, 1.8), .05, (0, 0, 0), 3, m="fabric"); box((0, .15, 1.85), (.4, .08, .26), .035, (0, 0, 0), 3, m="pillow")
    [box((0, .165, z), (.7, .03, .03), .004, m="rubber") for z in (.7, 1.0, 1.3, 1.6)]
    n = 10; pts = [(.41 * math.cos(t), -.12 - .24 * math.sin(t)) for t in np.linspace(math.pi, 0, n)]; bm = bmesh.new(); V = [[bm.verts.new((x, y, z)) for x, y in pts] for z in (.42, 2.18)]; [bm.faces.new((V[0][i], V[0][i + 1], V[1][i + 1], V[1][i])) for i in range(n - 1)]; raw(bm, "Frost")
    for z in (.46, .98, 1.55, 2.14): [box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z), (math.dist(a, b) + .02, .055, .075), .01, (0, 0, math.atan2(b[1] - a[1], b[0] - a[0])), m="steel") for a, b in zip(pts, pts[1:])]
    box((0, -.42, 2.31), (.62, .06, .2), .015, m="dark"); scr((0, -.452, 2.31), .48, .13, 4); box((0, -.47, .16), (.7, .06, .14), .015, m="hazard")
    for s in (-1, 1): hose([(s * .4, .45, 2.35), (s * .4, .5, 2.6), (s * .2, .5, 2.9), (s * .2, .5, 3.15)], .07)
def end_panel(x, sx, y0, y1, z0, z1):
    """가구 옆판에 붙이는 덧판, 볼트, 통풍구, 주의 띠."""
    ym = (y0 + y1) / 2; w = y1 - y0
    for a, b, m in ((z0, z0 + (z1 - z0) * .42, "paint2"), (z0 + (z1 - z0) * .46, z1, "paint")): box((x + sx * .012, ym, (a + b) / 2), (.024, w, b - a), .01, m=m); [cyl((x + sx * .02, y, z), (x + sx * .034, y, z), .016, 6, m="steel") for y in (y0 + .06, y1 - .06) for z in (a + .06, b - .06)]
    box((x + sx * .03, ym, z1 - .3), (.02, w * .55, .09), .004, m="orange"); [box((x + sx * .03, ym, z0 + .18 + k * .055), (.02, w * .5, .025), .003, m="rubber") for k in range(5)]; box((x + sx * .045, ym, z0 + (z1 - z0) * .56), (.03, .22, .03), .01, m="steel")
def bunk():
    [end_panel(s * 1.065, s, -.44, .44, .12, 2.2) for s in (-1, 1)]
    for x in (-1.03, 1.03): box((x, 0, 1.15), (.07, 1.02, 2.3), .015, m="paint"); [box((x, y, 1.16), (.15, .13, 2.32), .025, m="dark") for y in (-.46, .46)]; [bolt(x, -.525, z) for z in (.3, .95, 1.62, 2.2)]
    box((0, .5, 1.15), (2.1, .05, 2.3), .01, m="paint2")
    for z in (.38, 1.5):
        box((0, 0, z), (2.02, .98, .12), .015, m="dark"); box((0, -.01, z + .14), (1.9, .86, .17), .05, (0, 0, 0), 3, m="fabric"); box((-.72, -.01, z + .27), (.36, .6, .12), .05, (0, 0, 0), 3, m="pillow"); box((.25, -.03, z + .19), (1.34, .93, .12), .05, (0, 0, 0), 3, m="blanket")
        box((-.36, -.03, z + .235), (.16, .94, .06), .025, m="pillow"); box((0, -.49, z + .05), (2.0, .07, .17), .018, m="paint2"); [bolt(x, -.525, z + .05, .018) for x in (-.7, 0)]; box((-.8, .44, z + .62), (.3, .06, .08), .012, m="EmitWhite")
    for x in (-.5, .5): box((x, -.47, .17), (.92, .04, .28), .01, m="paint2"); handle(x, -.49, .2, .2)
    for z in (.65, .95, 1.25): cyl((.62, -.56, z), (.98, -.56, z), .024, 12, m="steel")
    for x in (.62, .98): cyl((x, -.56, .45), (x, -.56, 1.85), .03, 12, m="steel")
def bench():
    box((0, 0, .92), (2.24, .9, .11), .018, m="steel"); [hulk(s * .98 - .13, s * .98 + .13, -.4, .4, 0, .88, .09) for s in (-1, 1)]; [bolt(x, -.45, .92) for x in (-.95, -.4, .15, .95)]; box((0, .1, .2), (1.86, .6, .04), .006, m="dark"); box((.55, 0, .62), (.74, .72, .5), .012, m="dark")
    for z in (.46, .62, .78): plate(.21, .89, z - .07, z + .07, -.36, .03, .01, False, m="paint2"); bar((.42, -.45, z), (.68, -.45, z), .015)
    box((0, .41, 1.5), (2.2, .04, 1.1), .008, m="dark"); box((0, .3, 2.08), (2.0, .2, .06), .01, m="paint"); box((0, .3, 2.045), (1.8, .1, .012), 0, m="EmitWhite")
    for i in range(9): L = .18 + rnd.random() * .3; x = -.95 + i * .23; box((x, .37, 1.75 - L / 2), (.035, .025, L), .006, m="steel"); box((x, .36, 1.75 - L), (.05, .035, .12), .01, m=("orange", "rubber", "hazard")[i % 3]); box((x, .36, 1.77), (.075, .035, .07), .01, m="steel")
    box((-.75, 0, 1.03), (.24, .34, .14), .02, m="paint"); cyl((-.75, -.25, 1.06), (-.75, -.12, 1.06), .02, 10, m="steel"); box((-.75, -.12, 1.12), (.22, .06, .1), .01, m="steel"); box((-.1, .1, 1.05), (.4, .28, .17), .03, m="dark"); cyl((-.1, .1, 1.13), (-.1, .1, 1.34), .06, 16, m="dark"); hose([(.1, .1, 1.06), (.3, 0, 1.0), (.5, .15, 1.0), (.7, .3, 1.0)], .014)
def table():
    box((0, 0, .74), (2.4, .95, .1), .02, m="steel"); [box((0, s * .47, .73), (2.46, .07, .14), .018, m="paint") for s in (-1, 1)]; [box((s * 1.2, 0, .73), (.08, .98, .14), .018, m="paint") for s in (-1, 1)]; [bolt(x, -.505, .73, .02) for x in (-1.0, -.5, 0, .5, 1.0)]
    for s in (-1, 1):
        box((s * .78, 0, .36), (.24, .5, .66), .03, m="paint"); box((s * .78, 0, .04), (.46, .84, .08), .02, m="dark"); [prism([(k * .25, .08), (k * .4, .08), (k * .25, .5)], s * .78 - .03, s * .78 + .03, "dark", .008) for k in (-1, 1)]; [cyl((s * .78 + a, b, .08), (s * .78 + a, b, .105), .026, 6, .003, m="steel") for a in (-.17, .17) for b in (-.34, .34)]
        box((0, s * .82, .43), (2.25, .36, .07), .015, m="paint"); box((0, s * .82, .49), (2.15, .32, .07), .03, (0, 0, 0), 3, m="fabric"); [box((x, s * .82, .2), (.16, .28, .4), .02, m="dark") for x in (-.8, .8)]; [box((x, s * .66, .06), (.16, .5, .1), .015, m="dark") for x in (-.8, .8)]
    for k, (x, y) in enumerate(((-.7, .2), (.1, -.25), (.8, .15))): cyl((x, y, .79), (x, y, .89), .046, 18, .006, m=("dark", "steel", "paint")[k]); box((x + .25, y, .805), (.34, .24, .035), .01, m="dark")
def crate():
    hulk(-.65, .65, -.47, .47, 0, 1.0, .15, "paint", .12, False)
    for s in (-1, 1):
        box((0, s * .455, .5), (.95, .04, .62), .015, m="paint2"); [box((x, s * .475, .5), (.09, .05, .7), .014, m="dark") for x in (-.26, .26)]; box((0, s * .485, .32), (.4, .015, .07), .004, m="hazard"); [box((x, s * .5, .84), (.13, .08, .2), .015, m="steel") for x in (-.4, .4)]
    box((0, 0, .985), (.9, .6, .05), .015, m="paint2"); [box((x, 0, 1.0), (.09, .8, .05), .012, m="dark") for x in (-.3, .3)]; bar((-.17, -.55, .62), (.17, -.55, .62))
def rack():
    for x in (-1.05, 1.05):
        for y in (-.36, .36): box((x, y, 1.15), (.13, .13, 2.3), .02, m="paint"); box((x, y, .03), (.24, .2, .06), .012, m="dark")
    for z in (.18, .85, 1.52, 2.2): box((0, 0, z), (2.1, .8, .05), .006, m="dark"); box((0, -.39, z - .02), (2.1, .06, .13), .014, m="paint2"); [bolt(x, -.42, z - .02, .02) for x in (-.88, 0, .88)]
    for z in (.205, .875, 1.545):
        x = -.95
        while x < .7:
            w = min(rnd.uniform(.32, .62), .98 - x); h = rnd.uniform(.3, .55); d = rnd.uniform(.5, .66)
            if rnd.random() < .22: m = rnd.choice(("dark", "steel", "paint2")); [cyl((x + .16, y, z), (x + .16, y, z + h), .13, 18, .012, m=m) for y in (-.18, .16)]; w = .34
            else: box((x + w / 2, 0, z + h / 2), (w - .03, d, h), .018, m=rnd.choice(("paint", "paint2", "dark", "paint", "blanket"))); box((x + w / 2, -d / 2 - .006, z + h * .6), (w * .5, .014, .07), .004, m="pillow"); box((x + w / 2, 0, z + h * .82), (w - .01, d + .02, .03), .005, m="dark")
            x += w + .03
def planter():
    [end_panel(s * 1.14, s, -.34, .34, .1, 2.25) for s in (1,)]
    for x in (-1.1, 1.1): box((x, 0, 1.2), (.08, .8, 2.4), .012, m="paint")
    for z in (.3, 1.0, 1.7):
        box((0, 0, z), (2.14, .74, .2), .025, m="hull"); box((0, 0, z + .085), (2.0, .6, .06), .004, m="soil"); box((0, 0, z + .62), (2.1, .2, .05), .01, m="dark"); box((0, 0, z + .592), (2.0, .12, .01), 0, m="EmitGrow"); bm = bmesh.new()
        for i in range(11):
            for y in (-.16, .16):
                c = Vector((-.92 + i * .184 + rnd.uniform(-.03, .03), y + rnd.uniform(-.03, .03), z + .11)); k = rnd.uniform(.7, 1.2)
                for j in range(9):                                                       # 잎: 바깥으로 휘는 얇은 마름모
                    t = j * 2.4 + rnd.random(); d = Vector((math.cos(t), math.sin(t), 0)); e = Vector((-d.y, d.x, 0)) * .03 * k; up = Vector((0, 0, 1)); L = (.09 + .012 * j) * k; h = (.18 - .012 * j) * k
                    bm.faces.new([bm.verts.new(v) for v in (c, c + d * L * .5 + up * h * .7 + e, c + d * L + up * h * .75, c + d * L * .5 + up * h * .7 - e)])
        raw(bm, "leaf")
    cyl((-1.18, .25, 0), (-1.18, .25, 2.4), .035, 12, m="copper"); [cyl((-1.18, .25, z), (-1.0, .25, z), .025, 10, m="copper") for z in (.3, 1.0, 1.7)]; box((0, 0, 2.38), (2.28, .8, .07), .012, m="paint")
def machine():
    """공작 기계(밀링·프린터 겸용)."""
    box((0, .05, .45), (2.1, 1.2, .9), .03, m="paint"); [box((s * .85, .1, 1.5), (.36, 1.1, 1.3), .03, m="paint2") for s in (-1, 1)]; box((0, .15, 2.15), (2.1, 1.05, .3), .03, m="paint"); box((0, .62, 1.5), (1.5, .1, 1.2), .01, m="dark"); box((0, .05, .96), (1.2, .75, .09), .012, m="steel"); [box((0, y, 1.01), (1.2, .04, .02), .003, m="dark") for y in (-.2, 0, .2)]
    box((.1, .2, 1.72), (.34, .4, .6), .02, m="orange"); cyl((.1, .1, 1.45), (.1, .1, 1.2), .06, 16, m="steel"); cyl((.1, .1, 1.2), (.1, .1, 1.06), .02, 10, m="steel"); box((0, -.2, 1.99), (1.2, .1, .02), 0, m="EmitWhite"); box((.86, -.5, 1.55), (.36, .08, .5), .02, m="rubber"); scr((.86, -.542, 1.62), .3, .28, 6); [box((.76 + k * .1, -.545, 1.39), (.06, .02, .05), .005, m=("EmitGreen", "orange", "EmitRed")[k]) for k in range(3)]
    [plate(x - .42, x + .42, .12, .76, -.55, .03, .06, m="paint2") for x in (-.5, .5)]; box((0, -.56, .84), (2.1, .02, .06), 0, m="hazard"); box((0, 0, 2.38), (.8, .6, .16), .02, m="dark"); hose([(-.7, .4, 2.3), (-.7, .4, 2.7), (-.2, .35, 2.75), (.1, .25, 2.1)], .035)
def reactor():
    """동력로: 높이 5.4m, 받침 지름 3.2m. 가운데가 푸르게 빛난다."""
    cyl((0, 0, 0), (0, 0, .35), 1.6, 40, .04, m="dark"); cyl((0, 0, .35), (0, 0, .5), 1.45, 40, .02, m="hazard"); cyl((0, 0, .5), (0, 0, 1.7), 1.2, 40, .05, m="paint"); cyl((0, 0, 1.7), (0, 0, 3.5), .62, 32, m="EmitCyan"); cyl((0, 0, 3.5), (0, 0, 4.7), 1.2, 40, .05, m="paint"); cyl((0, 0, 4.7), (0, 0, 5.4), .8, 32, .03, r2=.5, m="dark")
    for z in (1.85, 2.2, 2.6, 3.0, 3.35): ring((0, 0, z), (0, 0, 1), .8, .075, 40, m="copper" if z != 2.6 else "steel")
    for k in range(8):
        t = k * math.pi / 4 + .39; c, s = math.cos(t), math.sin(t); r = (0, 0, t); box((c * 1.08, s * 1.08, 2.6), (.24, .2, 2.1), .03, r, m="dark"); box((c * 1.22, s * 1.22, 1.1), (.06, .6, .8), .02, r, m="paint2"); box((c * 1.22, s * 1.22, 4.1), (.06, .6, .8), .02, r, m="paint2"); [cyl((c * 1.2, s * 1.2, z), (c * 1.225, s * 1.225, z), .03, 8, m="steel") for z in (1.8, 2.6, 3.4)]
        hose([(c * 1.1, s * 1.1, 4.6), (c * 1.35, s * 1.35, 4.9), (c * 1.4, s * 1.4, 5.4)], .06, "copper" if k % 2 else "rubber")
    box((0, -1.5, .95), (.9, .3, .9), .03, (-.2, 0, 0), m="dark"); scr((0, -1.665, 1.02), .7, .5, 5, .2)

# ---------- 중장비 ----------
def container():
    """6.0×2.4×2.6 화물 컨테이너. 길이 = X."""
    box((0, 0, 1.3), (5.9, 2.3, 2.5), .02, m="paint"); [box((sx * 2.94, sy * 1.14, 1.3), (.16, .16, 2.6), .015, m="dark") for sx in (-1, 1) for sy in (-1, 1)]; [box((0, sy * 1.14, z), (6.0, .16, .16), .015, m="dark") for sy in (-1, 1) for z in (.08, 2.52)]
    for s in (-1, 1): [box((-2.7 + i * .3, s * 1.165, 1.3), (.14, .05, 2.26), .012, m="paint") for i in range(19)]; box((0, s * 1.2, 1.9), (1.5, .012, .5), 0, m="orange"); [box((s * 2.965, y, 1.3), (.04, 1.06, 2.3), .015, m="paint2") for y in (-.55, .55)]; [cyl((s * 3.0, y, .2), (s * 3.0, y, 2.4), .025, 10, m="steel") for y in (-.8, -.3, .3, .8)]
def lift():
    """승강기 바닥판 2.0×2.0 (윗면 z=0)과 난간, 조작대."""
    box((0, 0, -.09), (2.0, 2.0, .18), .02, m="dark"); [box((x, y, .004), (.44, .44, .012), .004, m="tread") for x in (-.72, -.24, .24, .72) for y in (-.72, -.24, .24, .72)]; [box((s * .97, 0, .006), (.07, 2.0, .014), 0, m="hazard") for s in (-1, 1)]
    for s in (-1, 1): [cyl((s * .95, y, 0), (s * .95, y, 1.0), .022, 12, m="steel") for y in (-.9, 0, .9)]; cyl((s * .95, -.95, 1.02), (s * .95, .95, 1.02), .028, 14, m="hazard"); cyl((s * .95, -.95, .55), (s * .95, .95, .55), .015, 12, m="steel")
    box((.78, .5, .55), (.22, .3, 1.1), .02, m="dark"); box((.74, .5, 1.12), (.3, .34, .06), .012, (0, -.35, 0), m="paint2"); [cyl((.72, .42 + k * .16, 1.13), (.7, .42 + k * .16, 1.18), .045, 16, .004, m=("EmitGreen", "EmitAmber")[k]) for k in (0, 1)]
def crane():
    """격납고 이동 기중기(폭 11.4m, X 방향). 원점 = 레일 윗면 가운데."""
    for y in (-.45, .45): box((0, y, .1), (11.4, .22, .42), .02, m="paint"); [box((x, y, .1), (.03, .24, .44), .004, m="dark") for x in np.arange(-5, 5.1, 1.25)]
    for s in (-1, 1): box((s * 5.65, 0, 0), (.35, 1.8, .4), .03, m="dark"); [cyl((s * 5.65 - .1, y, -.12), (s * 5.65 + .1, y, -.12), .16, 20, .01, m="steel") for y in (-.65, .65)]
    box((1.6, 0, .42), (1.0, 1.2, .35), .04, m="paint"); cyl((1.25, 0, .3), (1.95, 0, .3), .2, 24, m="steel"); [cyl((1.6 + d, 0, .2), (1.6 + d, 0, -1.5), .012, 8, m="steel") for d in (-.12, .12)]; box((1.6, 0, -1.6), (.42, .22, .34), .04, m="dark"); hose([(1.6, 0, -1.75), (1.6, 0, -1.95), (1.75, 0, -2.12), (1.62, 0, -2.28), (1.46, 0, -2.16)], .04, "steel"); box((-3.5, 0, .42), (.8, .7, .4), .04, m="dark")

# ---------- 차량 운전석: 차체 안쪽. 원점 = 차량 원점(땅), 앞 = +Y. 차체는 안에서 보면 비치므로 이 판들이 안벽이 된다 ----------
def flipped(f):
    """앞(-Y)을 보게 만든 조각들을 뒤로 돌려 +Y가 앞인 운전석에서 쓴다."""
    global OBJ
    keep, OBJ = OBJ, []; f(); new = OBJ; OBJ = keep + new; return new
def turn(L, at, rz=0, rx=0, s=1.0):
    M = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Scale(s, 4)
    for o in L: o.data.transform(M)
def dashboard(w, screens, at, tilt=.5):
    """계기판: 운전자(뒤, -Y)를 보는 화면과 스위치 줄, 두 손 조종간."""
    def f():
        box((0, .16, -.17), (w, .34, .34), .03, m="dark"); box((0, -.02, .005), (w, .16, .03), .01, m="paint2"); n = len(screens); sw = min(.4, (w - .1) / n)
        for i, t in enumerate(screens): x = (i - (n - 1) / 2) * sw; box((x, .125, .15), (sw - .03, .05, .27), .012, (-.3, 0, 0), m="dark"); scr((x, .096, .152), sw - .07, .21, t, .3)
        for i in range(int(w / .055)): x = -w / 2 + .04 + i * .055; box((x, -.03, .028), (.032, .032, .016), .004, m=("paint2", "orange", "dark", "paint2", "pillow")[i % 5])
        [box((-w / 2 + .1 + k * .12, -.075, .022), (.03, .012, .01), 0, m=("EmitGreen", "EmitAmber", "EmitCyan")[k % 3]) for k in range(int(w / .13))]
        cyl((0, .02, -.1), (0, -.16, -.02), .028, 14, m="steel"); box((0, -.17, -.015), (.1, .04, .08), .012, m="dark"); hose([(-.17, -.18, .09), (-.17, -.18, -.02), (-.08, -.175, -.05), (.08, -.175, -.05), (.17, -.18, -.02), (.17, -.18, .09)], .016)
    turn(flipped(f), at)
def seat(x, y, z):
    box((x, y, z + .08), (.5, .52, .13), .04, m="fabric"); box((x, y - .27, z + .45), (.48, .13, .68), .04, (.14, 0, 0), m="fabric"); box((x, y - .35, z + .88), (.28, .1, .18), .03, (.14, 0, 0), m="fabric"); box((x, y, z - .08), (.36, .4, .2), .02, m="dark"); [box((x + s * .3, y - .02, z + .26), (.07, .38, .05), .015, m="rubber") for s in (-1, 1)]
def cab(hw, y0, y1, z0, sill, top, roof, front, screens, dash):
    """hw 반폭, y0 뒷벽, y1 앞창 아래 끝, z0 바닥, sill 창턱, top 창 위, roof 천장, front 앞창 위쪽 끝 y."""
    box((0, (y0 + y1) / 2, z0 - .02), (hw * 2, y1 - y0, .04), .005, m="tread"); box((0, y0, (z0 + roof) / 2), (hw * 2, .05, roof - z0), .01, m="paint"); box((0, y0 + .035, (z0 + roof) / 2 - .05), (.7, .03, roof - z0 - .25), .04, m="paint2"); box((.22, y0 + .07, (z0 + roof) / 2), (.05, .05, .2), .01, m="orange")
    for s in (-1, 1):
        box((s * hw, (y0 + y1) / 2, (z0 + sill) / 2), (.05, y1 - y0, sill - z0), .01, m="paint"); b = y0 + (front - y0) * .45; box((s * hw, (y0 + b) / 2, (sill + roof) / 2), (.05, b - y0, roof - sill), .01, m="paint"); box((s * (hw - .035), (y0 + b) / 2, sill + .15), (.03, (b - y0) * .7, .26), .02, m="paint2")
        box((s * (hw - .1), (y0 + y1) / 2 + .05, sill - .22), (.2, (y1 - y0) * .55, .1), .02, m="dark"); [box((s * (hw - .1), (y0 + y1) / 2 - .1 + k * .07, sill - .16), (.05, .035, .02), .004, m=("orange", "paint2", "paint2", "EmitAmber")[k % 4]) for k in range(5)]
        hose([(s * (hw - .04), y0 + .05, roof - .12), (s * (hw - .04), b, roof - .1), (s * (hw - .06), front - .05, roof - .06)], .022)
        p, q = Vector((s * hw * .5, y1 - .02, sill)), Vector((s * hw * .42, front, top)); cyl(p, q, .022, 10, m="dark")
    box((0, (y0 + front) / 2, roof), (hw * 2, front - y0, .05), .01, m="paint"); box((0, front - .22, roof - .06), (hw * 1.1, .3, .08), .02, m="dark"); [box((-hw * .45 + k * .1, front - .3, roof - .105), (.04, .05, .02), .005, m=("paint2", "orange", "EmitGreen")[k % 3]) for k in range(int(hw * .9 / .1))]; box((0, y0 + .3, roof - .035), (hw, .05, .02), 0, m="EmitWhite")
    dashboard(dash, screens, (0, y1 - .24, sill - .08)); seat(0, y0 + .52, z0 + .22)
def cab_rover(): cab(.70, .02, 1.50, 1.20, 1.84, 2.36, 2.46, 1.24, (2, 3, 5), 1.22)
def cab_strider(): cab(.50, -.36, 1.02, 1.12, 1.62, 2.30, 2.40, .80, (4, 5), .84)
def dash_scout():
    """정찰차 왼쪽 자리 앞의 조종대. 기둥은 앞 난간에 붙는다."""
    dashboard(.56, (3,), (-.46, .98, 1.50)); cyl((-.46, 1.22, 1.02), (-.46, 1.16, 1.36), .035, 14, m="steel"); box((-.46, 1.2, 1.04), (.2, .16, .05), .012, m="dark"); hose([(-.4, 1.2, 1.35), (-.2, 1.22, 1.2), (-.1, 1.1, 1.08)], .014)

# ---------- 꾸밈: 격납고 설비와 생활 흔적 ----------
def toolwall():
    """공구 벽판 2.4×1.2. 등이 y=0, 아래가 z=0."""
    plate(-1.2, 1.2, 0, 1.2, 0, .02, .04, m="paint"); [box((x, -.05, .6), (.1, .1, 1.26), .018, m="dark") for x in (-1.2, 1.2)]; [box((0, -.05, z), (2.5, .1, .09), .018, m="dark") for z in (0, 1.2)]; [bolt(x, -.1, z) for x in (-1.2, 1.2) for z in (.12, .6, 1.08)]; [box((0, -.035, z), (2.3, .012, .02), 0, m="dark") for z in (.35, .72, 1.08)]
    for k in range(7): x = -1.08 + k * .13; h = .16 + .03 * (k % 4); cyl((x, -.06, 1.04), (x, -.06, 1.04 - h), .012, 8, m="steel"); box((x, -.06, 1.05), (.045, .02, .05), .008, m="steel"); box((x, -.06, 1.04 - h), (.05, .02, .045), .008, m="steel")
    for k in range(6): x = -.08 + k * .1; cyl((x, -.06, 1.05), (x, -.06, .95), .018, 10, .003, m=("orange", "rubber")[k % 2]); cyl((x, -.06, .95), (x, -.06, .82), .006, 8, m="steel")
    for x in (.72, 1.0): box((x, -.1, .92), (.09, .13, .2), .02, (0, .2, 0), m="orange"); cyl((x - .05, -.1, 1.0), (x - .17, -.1, 1.03), .03, 12, .004, m="dark"); box((x + .03, -.1, .78), (.1, .12, .06), .012, m="dark")
    for k in range(4): x = -1.0 + k * .24; box((x, -.09, .55), (.2, .14, .16), .012, m=("hazard", "paint", "paint", "orange")[k]); box((x, -.165, .56), (.1, .01, .05), .004, m="pillow")
    ring((.35, -.07, .5), (0, 1, 0), .12, .03, m="rubber"); ring((.65, -.07, .5), (0, 1, 0), .1, .022, m="orange"); hose([(.95, -.06, .66), (.88, -.08, .4), (1.02, -.1, .3), (1.1, -.06, .62)], .014)
    box((-.5, -.12, .12), (1.3, .2, .03), .008, m="dark"); [cyl((-1.05 + k * .16, -.12, .135), (-1.05 + k * .16, -.12, .25 + .03 * (k % 3)), .04, 14, .005, m=("steel", "orange", "paint", "pillow")[k % 4]) for k in range(7)]
def galley():
    """조리대: 폭 2.2. 데우는 기계, 물꼭지, 컵, 위 찬장."""
    box((0, -.3, .42), (2.2, .6, .84), .02, m="paint"); box((0, -.31, .87), (2.24, .64, .05), .015, m="steel"); box((0, -.32, .06), (2.26, .66, .12), .02, m="dark"); [box((x, -.6, .45), (.09, .08, .8), .016, m="dark") for x in (-1.08, -.54, 0, .54, 1.08)]; [plate(-1.02 + k * .54, -.6 + k * .54, .15, .78, -.6, .03, .03, True, m="paint2") for k in range(4)]; [bar((-.9 + k * .54, -.7, .68), (-.72 + k * .54, -.7, .68), .016) for k in range(4)]
    box((0, -.02, 1.25), (2.2, .04, .75), .008, m="paint2"); box((0, -.19, 1.82), (2.2, .38, .5), .02, m="paint"); [plate(-1.04 + k * .54, -.58 + k * .54, 1.6, 2.04, -.38, .035, .04, True, m="paint2") for k in range(4)]; [box((0, -.38, z), (2.26, .08, .07), .014, m="dark") for z in (1.57, 2.07)]; box((0, -.3, 1.56), (1.9, .05, .015), 0, m="EmitWhite")
    box((-.72, -.26, 1.08), (.5, .4, .36), .025, m="dark"); box((-.79, -.465, 1.08), (.3, .012, .26), .01, m="rubber"); scr((-.56, -.467, 1.16), .1, .08, 3); [box((-.56, -.468, 1.02 + k * .035), (.06, .01, .02), .003, m="orange") for k in range(3)]
    box((.55, -.3, .885), (.5, .38, .03), .02, m="dark"); hose([(.55, -.08, .9), (.55, -.08, 1.18), (.55, -.2, 1.22), (.55, -.24, 1.12)], .014, "steel")
    for k, (x, y, m) in enumerate(((-.3, -.22, "orange"), (-.2, -.36, "pillow"), (-.1, -.2, "paint"), (.02, -.34, "pillow"))): cyl((x, y, .895), (x, y, .985), .04, 16, .004, m=m); ring((x + .045, y, .94), (0, 1, 0), .026, .006, 14, m)
    cyl((.95, -.2, .895), (.95, -.2, 1.2), .07, 18, .01, m="steel"); box((.9, -.44, .93), (.24, .16, .06), .012, m="blanket"); [box((.2, -.22, .91 + k * .022), (.26, .18, .014), .004, m=("paint2", "hazard")[k % 2]) for k in range(3)]
def cylinders():
    """강철 우리에 가둔 고압 가스통 셋. 폭 1.3."""
    box((0, -.22, .08), (1.32, .5, .16), .025, m="dark"); box((0, -.03, .85), (1.3, .06, 1.5), .015, m="dark"); [box((x, -.22, .9), (.09, .46, 1.6), .02, m="paint") for x in (-.61, .61)]; [bolt(x, -.45, z) for x in (-.61, .61) for z in (.3, .95, 1.6)]
    for k, m in enumerate(("paint2", "paint", "paint2")):
        x = -.38 + k * .38; cyl((x, -.23, .16), (x, -.23, 1.25), .165, 28, .012, m=m); ball((x, -.23, 1.25), .165, (1, 1, .6), m); cyl((x, -.23, 1.3), (x, -.23, 1.5), .05, 14, .006, m="steel"); [box((x + .085 * math.cos(t), -.23 + .085 * math.sin(t), 1.45), (.03, .03, .24), .006, m="dark") for t in (.8, 2.4, 3.9, 5.5)]; ring((x, -.23, 1.57), (0, 0, 1), .09, .018, 20, "dark"); cyl((x, -.23, 1.02), (x, -.23, 1.09), .169, 28, m="hazard"); [ring((x, -.23, z), (0, 0, 1), .166, .013, 28, "dark") for z in (.35, 1.2)]
    for z in (.55, 1.16): box((0, -.425, z), (1.3, .045, .11), .012, m="steel"); [bolt(x, -.447, z, .02) for x in (-.55, -.19, .19, .55)]
def extinguisher():
    plate(-.2, .2, 0, .8, 0, .03, .04, m="dark"); cyl((0, -.14, .12), (0, -.14, .54), .095, 22, .015, m="orange"); [box((0, -.14, z), (.26, .24, .06), .014, m="steel") for z in (.2, .46)]; cyl((0, -.14, .54), (0, -.14, .63), .035, 12, m="dark"); box((0, -.18, .65), (.05, .2, .05), .012, m="steel"); hose([(.02, -.16, .6), (.16, -.19, .5), (.15, -.19, .28), (.12, -.17, .14)], .02)
def pallet():
    """줄로 묶은 짐판 1.4×1.2, 높이 1.35."""
    [box((0, y, .11), (1.4, .12, .05), .006, m="steel") for y in (-.52, -.26, 0, .26, .52)]; [box((x, 0, .045), (.1, 1.2, .09), .008, m="dark") for x in (-.6, 0, .6)]
    for c, s, m in (((-.34, -.27, .38), (.64, .52, .48), "paint2"), ((.34, -.27, .38), (.62, .52, .48), "blanket"), ((-.34, .28, .34), (.64, .5, .4), "orange"), ((.34, .28, .38), (.62, .5, .48), "paint"), ((-.1, -.1, .84), (.8, .7, .4), "paint2"), ((.46, .1, .8), (.3, .6, .34), "dark"), ((-.12, -.05, 1.16), (.5, .42, .22), "blanket")): box(c, s, .025, m=m); box((c[0], c[1], c[2]), (s[0] + .012, .07, s[2] + .012), .004, m="dark")
    for x in (-.4, .3): hose([(x, -.6, .14), (x, -.56, .62), (x, -.44, 1.02), (x, -.2, 1.29), (x, .15, 1.28), (x, .42, 1.0), (x, .55, .62), (x, .6, .14)], .014, "hazard")
def charger():
    """차량 충전기 겸 점검대: 주물 기둥, 화면, 감긴 굵은 줄. 앞 = -Y."""
    hulk(-.3, .3, -.38, .02, 0, 1.68, .1, "paint", .14, False); box((0, -.38, 1.32), (.44, .07, .42), .02, m="dark"); scr((0, -.418, 1.34), .3, .24, 5); [bolt(x, -.41, z, .014) for x in (-.19, .19) for z in (1.15, 1.49)]; louver(-.18, .18, .25, .7, -.36, 6); [cyl((-.12 + k * .12, -.36, .98), (-.12 + k * .12, -.4, .98), .035, 16, .005, m=("EmitGreen", "steel", "EmitAmber")[k]) for k in range(3)]
    for r, z in ((.2, .95), (.18, .9), (.22, 1.0)): ring((.38, -.18, z), (1, 0, 0), r, .04, m="rubber")
    box((.36, -.18, 1.0), (.14, .16, .16), .02, m="steel"); hose([(.39, -.2, .75), (.42, -.4, .3), (.34, -.58, .07), (.05, -.64, .05), (-.25, -.56, .12), (-.38, -.42, .6), (-.36, -.38, .95)], .042); cyl((-.36, -.38, .92), (-.36, -.42, 1.2), .065, 8, .01, m="dark"); box((-.36, -.33, 1.1), (.12, .14, .1), .014, m="steel"); cyl((0, -.18, 1.68), (0, -.18, 1.84), .06, 16, .006, m="EmitAmber"); [cyl((.08 * math.cos(t), -.18 + .08 * math.sin(t), 1.66), (.08 * math.cos(t), -.18 + .08 * math.sin(t), 1.88), .011, 8, m="steel") for t in (0, 1.57, 3.14, 4.71)]
def monitors():
    """벽 화면 묶음 폭 1.7: 두꺼운 틀에 박은 화면. 등 y=0, 가운데 z=0."""
    box((-.02, -.05, 0), (1.5, .1, .5), .02, m="dark")
    for x, z, w, h, t in ((-.42, .02, .8, .5, 2), (.33, .2, .5, .3, 5), (.33, -.18, .5, .26, 7)):
        [box((x, -.15, z + s * (h / 2 + .03)), (w + .14, .14, .07), .018, m="paint") for s in (-1, 1)]; [box((x + s * (w / 2 + .035), -.15, z), (.08, .14, h + .13), .018, m="paint") for s in (-1, 1)]; box((x, -.13, z), (w, .04, h), 0, m="rubber"); scr((x, -.152, z), w, h, t); [bolt(x + a * (w / 2 + .035), -.22, z + b * (h / 2 + .03), .014) for a in (-1, 1) for b in (-1, 1)]
    hose([(-.2, -.08, -.26), (-.1, -.08, -.5), (.1, -.07, -.45), (.2, -.1, -.32)], .024); hulk(.68, .94, -.17, 0, -.27, .27, .05, "paint", .05, False); [cyl((.75 + .06 * (k % 3), -.16, .15 - .1 * (k // 3)), (.75 + .06 * (k % 3), -.195, .15 - .1 * (k // 3)), .02, 12, .003, m=("steel", "dark", "steel", "EmitGreen", "steel", "EmitAmber", "hazard", "steel", "dark")[k % 9]) for k in range(12)]
def tray():
    """천장 케이블 길 3m(X 방향). 원점 = 천장 아랫면."""
    [box((s * 0, y, -.32), (3.0, .02, .08), .004, m="steel") for s in (1,) for y in (-.2, .2)]; [box((-1.4 + k * .35, 0, -.35), (.03, .4, .015), 0, m="steel") for k in range(9)]; [cyl((x, y, -.3), (x, y, 0), .008, 6, m="steel") for x in (-1.1, 1.1) for y in (-.2, .2)]
    for k, (y, r, m) in enumerate(((-.14, .03, "rubber"), (-.07, .022, "orange"), (-.01, .035, "rubber"), (.07, .02, "copper"), (.13, .03, "dark"))): hose([(-1.5, y, -.32 + r), (-.8, y + .02, -.32 + r), (0, y - .02, -.31 + r), (.8, y + .01, -.32 + r), (1.5, y, -.32 + r)], r, m)
    hose([(-.3, -.1, -.33), (-.1, -.12, -.52), (.25, -.1, -.55), (.5, -.08, -.33)], .016)
def chain():
    """고정 사슬: 바닥 고리(원점)에서 +Y 0.95, 높이 0.55까지."""
    cyl((0, 0, 0), (0, 0, .02), .09, 18, .004, m="steel"); ring((0, 0, .05), (1, 0, 0), .04, .011, 16, "steel"); a_ = Vector((0, .04, .07)); b_ = Vector((0, .95, .55)); d = b_ - a_; n = 13
    for k in range(n):
        if k in (5, 6, 7): continue
        p = a_ + d * ((k + .5) / n); ring(p, d.cross(Vector((1, 0, 0))) if k % 2 else (1, 0, 0), .035, .009, 12, "steel")
    p = a_ + d * (5 / n); q = a_ + d * (8 / n); cyl(p, q, .028, 12, .004, m="orange"); m = p.lerp(q, .5); cyl(m, m + Vector((.16, 0, .05)), .01, 8, m="dark")
def chock():
    prism([(-.16, 0), (.16, 0), (.16, .05), (-.02, .2), (-.1, .2), (-.16, .08)], -.14, .14, "hazard", .012); hose([(.14, .1, .08), (.24, .16, .04), (.3, .05, .02)], .012)
def line(): box((0, 0, .003), (1, .09, .006), 0, m="hazard")
def hosereel():
    box((0, -.03, .5), (.5, .06, .6), .015, m="dark"); [ring((0, y, .5), (0, 1, 0), .3, .018, m="orange") for y in (-.1, -.34)]; [ring((0, -.13 - .04 * k, .5), (0, 1, 0), .2 + .02 * (k % 2), .03, m="rubber") for k in range(5)]; cyl((0, -.05, .5), (0, -.4, .5), .06, 16, .006, m="steel"); [cyl((0, -.34, .5), (.3 * math.cos(t), -.34, .5 + .3 * math.sin(t)), .01, 8, m="orange") for t in (.5, 2.6, 4.7)]; hose([(.2, -.2, .5), (.24, -.22, .1), (.2, -.26, -.25), (.12, -.24, -.32)], .028); cyl((.12, -.24, -.3), (.08, -.24, -.44), .03, 12, .004, m="steel")
def beacon(): box((0, 0, .03), (.2, .2, .06), .015, m="dark"); cyl((0, 0, .06), (0, 0, .2), .07, 18, .015, m="EmitAmber"); [cyl((.085 * math.cos(t), .085 * math.sin(t), .05), (.085 * math.cos(t), .085 * math.sin(t), .22), .006, 6, m="steel") for t in (0, 1.57, 3.14, 4.71)]; ring((0, 0, .22), (0, 0, 1), .085, .007, 18, "steel")
def stool():
    cyl((0, 0, .5), (0, 0, .56), .2, 8, .012, m="paint"); cyl((0, 0, .56), (0, 0, .63), .185, 24, .025, m="fabric"); cyl((0, 0, .06), (0, 0, .5), .065, 16, m="steel"); cyl((0, 0, .06), (0, 0, .26), .095, 16, .01, m="dark"); cyl((0, 0, 0), (0, 0, .07), .24, 8, .015, m="dark"); [cyl((.17 * math.cos(t), .17 * math.sin(t), .07), (.17 * math.cos(t), .17 * math.sin(t), .09), .022, 6, .003, m="steel") for t in (.4, 1.97, 3.54, 5.1)]
def clutter():
    """상 위에 흩어진 것: 식판, 컵, 태블릿, 책, 카드."""
    for x, y, r in ((-.4, .05, .15), (.38, -.06, -.3)): box((x, y, .012), (.36, .25, .02), .01, (0, 0, r), m="steel"); cyl((x - .08, y, .022), (x - .08, y, .05), .06, 18, .006, m="pillow"); box((x + .08, y, .035), (.1, .1, .03), .008, (0, 0, r), m="orange"); cyl((x + .02, y + .16, 0), (x + .02, y + .16, .09), .036, 16, .004, m=("pillow", "hazard")[x > 0])
    box((.02, .1, .012), (.26, .18, .018), .008, (0, 0, .4), m="dark"); [box((.0, -.14, .015 + k * .026), (.2, .14, .022), .004, (0, 0, .2 * k), m=("blanket", "orange", "paint2")[k]) for k in range(3)]; [box((.16 + .03 * k, -.2 + .02 * k, .004 + .002 * k), (.06, .09, .002), 0, (0, 0, k * .5), m="pillow") for k in range(4)]
def shelf():
    """개인 선반 폭 1.0: 책, 사진, 작은 화분, 컵. 등 y=0, 판 z=0."""
    box((0, -.13, 0), (1.0, .26, .03), .008, m="dark"); box((0, -.01, .2), (1.0, .02, .4), .005, m="paint2"); [box((-.42 + k * .045, -.12, .11 + .01 * (k % 3)), (.035, .16, .19 + .02 * (k % 3)), .003, (0, .12 if k == 5 else 0, 0), m=("blanket", "orange", "paint", "pillow", "dark", "hazard")[k]) for k in range(6)]
    box((-.02, -.08, .1), (.17, .015, .14), .004, (-.15, 0, 0), m="dark"); box((-.02, -.092, .1), (.13, .004, .1), 0, (-.15, 0, 0), m="pillow"); cyl((.2, -.12, .015), (.2, -.12, .1), .045, 14, .005, .055, m="orange"); cyl((.2, -.12, .1), (.2, -.12, .105), .048, 14, m="soil")
    for k in range(9): t = k * .7; hose([(.2, -.12, .1), (.2 + .04 * math.cos(t), -.12 + .04 * math.sin(t), .18), (.2 + .1 * math.cos(t), -.12 + .08 * math.sin(t), .2 + .02 * (k % 3))], .008, "leaf")
    cyl((.38, -.12, .015), (.38, -.12, .1), .036, 16, .004, m="hazard"); hose([(-.3, -.27, .0), (-.28, -.29, -.2), (-.32, -.28, -.35)], .008, "orange"); box((-.32, -.28, -.4), (.05, .01, .08), .004, m="pillow")
def duffel(): ball((0, 0, .17), .18, (1.9, .95, .95), "blanket"); [ring((x, 0, .17), (1, 0, 0), .172, .012, m="dark") for x in (-.14, .14)]; hose([(-.14, -.05, .34), (-.08, -.03, .44), (.08, -.03, .44), (.14, -.05, .34)], .012); box((0, 0, .345), (.4, .02, .012), 0, m="steel")
def cart():
    """공구 수레: 서랍 넷, 바퀴 넷. 앞 = -Y."""
    hulk(-.44, .44, -.26, .26, .13, .92, .09, "paint", .1, False)
    for k in range(4): z = .29 + k * .155; box((0, -.25, z), (.68, .05, .135), .012, m="orange" if k == 3 else "paint2"); bar((-.2, -.315, z), (.2, -.315, z), .014)
    box((0, 0, .94), (.94, .58, .05), .015, m="steel"); [cyl((x - .035, y, .085), (x + .035, y, .085), .085, 20, .012, m="rubber") for x in (-.36, .36) for y in (-.18, .18)]; [box((x, y, .12), (.12, .1, .1), .012, m="dark") for x in (-.36, .36) for y in (-.18, .18)]; bar((.53, -.2, .86), (.53, .2, .86), .024); [box((.49, y, .86), (.1, .05, .05), .01, m="dark") for y in (-.18, .18)]
    box((-.2, .05, 1.01), (.3, .22, .1), .015, m="dark"); cyl((.1, .1, .985), (.34, -.08, .985), .02, 10, m="steel"); box((.35, -.09, .985), (.08, .08, .04), .01, (0, 0, .6), m="steel"); cyl((.02, -.14, .965), (.02, -.14, 1.1), .045, 14, .004, m="hazard")
def winch():
    """바닥 견인기: 차량을 램프 위로 끄는 장치. 폭 0.9."""
    box((0, 0, .04), (.9, .6, .08), .015, m="hazard"); [box((s * .36, 0, .26), (.06, .44, .4), .015, m="dark") for s in (-1, 1)]; cyl((-.33, 0, .28), (.33, 0, .28), .12, 24, m="steel"); [ring((-.27 + k * .034, 0, .28), (1, 0, 0), .13, .016, 24, "steel") for k in range(17)]; cyl((.4, 0, .28), (.62, 0, .28), .11, 20, .012, m="orange"); hose([(.05, -.12, .3), (.05, -.3, .22), (.03, -.42, .1)], .014, "steel"); hose([(.03, -.42, .12), (.03, -.5, .1), (.07, -.53, .06), (.03, -.56, .04), (-.02, -.52, .06)], .018, "steel")

# ---------- 합치기와 굽기 ----------
def build(name, at=(0, 0, 0)):
    """부품 하나를 만들어 한 물체로 합친다."""
    global OBJ
    OBJ = []; tag("paint"); globals()[name](); L = OBJ; bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32)); o.location = at; return o

lin = lambda c: tuple(((v / 255) / 12.92 if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c)
def paint_shader(m):
    """선체와 같은 낡은 도장: 넓은 얼룩, 세로 흘러내림, 잔 긁힘, 모서리 벗겨짐(밝은 금속), 틈새 때."""
    c, rough, metal, chip, dirt = PAL[m.name]; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); K = nt.links.new
    def n(t, **k):
        x = nt.nodes.new(t); [setattr(x, a, b) for a, b in k.items()]; return x
    link = lambda v, s: K(v, s) if hasattr(v, "node") else setattr(s, "default_value", v)
    def f(op, a, b):
        x = n("ShaderNodeMath", operation=op); link(a, x.inputs[0]); link(b, x.inputs[1]); return x.outputs[0]
    def ramp(v, a, b):
        """a에서 0, b에서 1. a > b면 뒤집힌 경사."""
        x = n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); lo, hi = min(a, b), max(a, b); K(v, x.inputs[0]); x.inputs[1].default_value = lo; x.inputs[2].default_value = hi; x.inputs[3].default_value = 0 if a < b else 1; x.inputs[4].default_value = 1 if a < b else 0; return x.outputs[0]
    def mix(t, a, b):
        x = n("ShaderNodeMix", data_type="RGBA"); link(t, x.inputs[0]); link(a if hasattr(a, "node") else (*a, 1), x.inputs[6]); link(b if hasattr(b, "node") else (*b, 1), x.inputs[7]); return x.outputs[2]
    geo = n("ShaderNodeNewGeometry"); P = geo.outputs["Position"]; mid0 = lambda v, k: f("MULTIPLY", f("SUBTRACT", v, .5), k)
    def noise(sc, det=6, stretch=None, dist=0.0):
        v = P
        if stretch: mp = n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; K(P, mp.inputs[0]); v = mp.outputs[0]
        x = n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = sc; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = .62; x.inputs["Distortion"].default_value = dist; K(v, x.inputs["Vector"]); return x.outputs[0]
    big, mid, fine, grain = noise(1.1), noise(5, 8), noise(34, 8), noise(240, 3); streak = noise(1, 6, (16, 16, .9)); s1, s2 = noise(1, 4, (3, 3, 160), .6), noise(1, 4, (150, 40, 5), .6)
    ao = n("ShaderNodeAmbientOcclusion", samples=16); ao.inputs["Distance"].default_value = .16; cav = ramp(ao.outputs["AO"], .95, .35)
    bev = n("ShaderNodeBevel", samples=8); bev.inputs["Radius"].default_value = .02; dot = n("ShaderNodeVectorMath", operation="DOT_PRODUCT"); K(bev.outputs[0], dot.inputs[0]); K(geo.outputs["Normal"], dot.inputs[1]); edge = ramp(dot.outputs["Value"], .99, .86)
    # 상자 투영한 판 이음새: 배 외피처럼 큰 면이 작은 판들로 나뉘어 보인다
    sp = n("ShaderNodeSeparateXYZ"); K(P, sp.inputs[0]); ng = n("ShaderNodeSeparateXYZ"); K(geo.outputs["True Normal"], ng.inputs[0]); ax = f("GREATER_THAN", f("ABSOLUTE", ng.outputs[0], 0), .7); az = f("GREATER_THAN", f("ABSOLUTE", ng.outputs[2], 0), .7)
    lerp = lambda t, a_, b_: f("ADD", f("MULTIPLY", a_, f("SUBTRACT", 1.0, t)), f("MULTIPLY", b_, t)); uv = n("ShaderNodeCombineXYZ"); K(lerp(ax, sp.outputs[0], sp.outputs[1]), uv.inputs[0]); K(lerp(az, sp.outputs[2], sp.outputs[1]), uv.inputs[1])
    br = n("ShaderNodeTexBrick", offset=0.0, squash=.62, squash_frequency=2); K(uv.outputs[0], br.inputs["Vector"]); br.inputs["Scale"].default_value = 1; br.inputs["Mortar Size"].default_value = .003; br.inputs["Mortar Smooth"].default_value = .3; br.inputs["Brick Width"].default_value = .98; br.inputs["Row Height"].default_value = .71; br.inputs["Color1"].default_value = (0, 0, 0, 1); br.inputs["Color2"].default_value = (1, 1, 1, 1)
    hard = 1.0 if m.name in ("paint", "paint2", "hull") else 0.0; seam = f("MULTIPLY", br.outputs["Fac"], hard); tile = f("MULTIPLY", f("SUBTRACT", br.outputs["Color"], .5), hard)
    base = Vector(lin(c)); isl = n("ShaderNodeTexWhiteNoise", noise_dimensions="1D"); K(geo.outputs["Random Per Island"], isl.inputs["W"])
    tone = f("ADD", 1.0, mid0(mid, .8)); tone = f("ADD", tone, mid0(big, .7)); tone = f("ADD", tone, mid0(isl.outputs[0], .2)); tone = f("ADD", tone, mid0(fine, .5)); tone = f("ADD", tone, mid0(grain, .22)); tone = f("ADD", tone, f("MULTIPLY", tile, .16))
    hv = n("ShaderNodeVectorMath", operation="SCALE"); hv.inputs[0].default_value = base; K(tone, hv.inputs["Scale"]); col = hv.outputs[0]
    col = mix(f("MULTIPLY", f("MULTIPLY", ramp(streak, .5, .72), ramp(mid, .35, .65)), .55 * dirt), col, base * .32)
    sc = f("MULTIPLY", f("MULTIPLY", f("MAXIMUM", ramp(s1, .70, .76), ramp(s2, .71, .77)), ramp(big, .42, .6)), .45 * chip); col = mix(sc, col, base * 1.7 + Vector((.03, .03, .027)))
    col = mix(f("MULTIPLY", f("MULTIPLY", ramp(fine, .56, .7), ramp(big, .55, .7)), .5 * chip), col, lin((92, 58, 36)))
    scuff = f("MULTIPLY", f("MULTIPLY", ramp(noise(3.1, 9, None, .8), .57, .66), ramp(fine, .40, .58)), .5 if chip >= .8 else 0.0); col = mix(scuff, col, base * 1.9 + Vector((.05, .05, .046)))
    pool = f("MULTIPLY", ramp(noise(2.3, 7, None, 1.2), .52, .68), .6 * dirt); col = mix(pool, col, base * .24)
    wear = f("MULTIPLY", f("MULTIPLY", edge, ramp(mid, .34, .52)), chip); col = mix(f("MULTIPLY", wear, .8), col, lin((158, 154, 142))); gr = f("MAXIMUM", f("MULTIPLY", cav, .85), f("MULTIPLY", seam, .55)); col = mix(f("MULTIPLY", f("MULTIPLY", cav, ramp(mid, .45, .65)), .6 * chip), col, lin((86, 52, 32))); col = mix(gr, col, base * .13)
    rg = f("ADD", f("ADD", rough, mid0(fine, .35)), mid0(mid, .3)); rg = f("ADD", f("SUBTRACT", rg, f("MULTIPLY", f("MAXIMUM", wear, scuff), .2)), f("MULTIPLY", gr, .15)); rg = f("SUBTRACT", rg, f("MULTIPLY", pool, .22)); rg = f("MINIMUM", f("MAXIMUM", rg, .28), .97)
    orm = n("ShaderNodeCombineColor"); K(f("ADD", f("MULTIPLY", ao.outputs["AO"], .75), .25), orm.inputs[0]); K(rg, orm.inputs[1]); K(f("ADD", metal, f("MULTIPLY", f("MAXIMUM", wear, scuff), .35)), orm.inputs[2])
    h = f("ADD", f("MULTIPLY", mid, .5), f("ADD", f("MULTIPLY", fine, .35), f("MULTIPLY", grain, .12))); h = f("SUBTRACT", f("SUBTRACT", h, f("MULTIPLY", sc, .6)), f("MULTIPLY", wear, .35)); h = f("SUBTRACT", h, f("MULTIPLY", seam, 1.1))
    bp = n("ShaderNodeBump"); bp.inputs["Strength"].default_value = .6 if m.name in ("fabric", "blanket", "pillow") else .3; bp.inputs["Distance"].default_value = .006; K(h, bp.inputs["Height"])
    out = n("ShaderNodeOutputMaterial"); em = n("ShaderNodeEmission"); bs = n("ShaderNodeBsdfPrincipled"); K(bp.outputs[0], bs.inputs["Normal"]); tx = n("ShaderNodeTexImage"); nt.nodes.active = tx
    def use(kind):
        if kind == "normal": K(bs.outputs[0], out.inputs[0])
        else: K(col if kind == "color" else orm.outputs[0], em.inputs[0]); K(em.outputs[0], out.inputs[0])
    return use, tx

def pick(o):
    bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in (o if isinstance(o, list) else [o])]; bpy.context.view_layer.objects.active = o[0] if isinstance(o, list) else o

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; SIZE = int(a[1]) if len(a) > 1 else 4096; ONLY = a[2].split(",") if len(a) > 2 else list(SETS); os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 24
    s.render.bake.margin = 8
    for tag_, names in SETS.items():
        if tag_ not in ONLY: continue
        L = [build(nm, (i * 14.0, 40.0 * list(SETS).index(tag_), 0)) for i, nm in enumerate(names)]
        for o in L:                                                                      # 벽 속을 보는 뒷면은 지운다
            if o.name.startswith("wall") or o.name in ("floor", "ceiling", "locker"):
                bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .9 and f.calc_center_median().y > -.001], context="FACES"); bm.to_mesh(o.data); bm.free()
        rest = []                                                                        # 빛나는 재질·유리·화면은 굽기에서 떼어 둔다
        for o in L:
            if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
            bad = [o.data.materials[p.material_index].name not in PAL for p in o.data.polygons]
            if any(bad):
                pick(o); s.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad)
                bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
            pick(o); bpy.ops.object.material_slot_remove_unused()
        pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0012); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=.0012); bpy.ops.object.mode_set(mode="OBJECT")
        use = [paint_shader(m) for m in {sl.material for o in L for sl in o.material_slots}]
        for kind in ("color", "orm", "normal"):
            im = bpy.data.images.new(f"{tag_}_{kind}", SIZE, SIZE); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
            for u, tx in use: u(kind); tx.image = im
            pick(L); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=True); im.filepath_raw = f"{OUT}/{tag_}_{kind}.png"; im.file_format = "PNG"; im.save()
        g = bpy.data.materials.new(tag_); g.use_nodes = True; nt = g.node_tree; b = nt.nodes["Principled BSDF"]   # 구운 재질 하나로 바꾸고 떼어 둔 면을 다시 붙인다
        def tex(kind): x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images[f"{tag_}_{kind}"]; return x
        nt.links.new(tex("color").outputs[0], b.inputs["Base Color"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm").outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
        for o in L: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        for o, r in rest: r.hide_render = False; pick([o, r]); bpy.ops.object.join()
        for m in list(bpy.data.materials):
            if m.name in PAL: bpy.data.materials.remove(m)
        uvn = np.empty(len(L[0].data.loops) * 2); L[0].data.uv_layers[0].data.foreach_get("uv", uvn); print("K", tag_, {o.name: len(o.data.polygons) for o in L}, "uv", uvn.min().round(2), uvn.max().round(2), flush=True)
    for m in bpy.data.materials:                                                         # 굽지 않은 재질의 모습(미리보기용. Unity는 ShipAssembler가 같은 값을 쓴다)
        if m.name in EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin(EMIT[m.name][0]), 1); b.inputs["Emission Color"].default_value = (*lin(EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = EMIT[m.name][1]
        elif m.name in ("Glass", "Frost"): m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.03, .045, .05, 1) if m.name == "Glass" else (.45, .62, .68, 1); b.inputs["Roughness"].default_value = .08 if m.name == "Glass" else .25; b.inputs["Alpha"].default_value = .45 if m.name == "Glass" else .35; m.surface_render_method = "BLENDED"
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/kit{'' if ONLY == list(SETS) else ONLY[0][3:]}.blend"); print("K 끝")
