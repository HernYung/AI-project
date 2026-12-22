"""Tripo로 만든 개척함 부품(GLB)을 크기와 위치를 숫자로 고정해 한 척으로 조립한다. 크레딧을 쓰지 않는다.
사용: blender -b --python assemble_ship.py -- 부품폴더 출력폴더 [미리보기폴더]
부품폴더/<이름>/<이름>.glb. 기준은 A 설계도(길이 65m)다. 축: 앞 +Y, 위 +Z, 오른쪽 +X, 땅 z=0.
부품은 모두 '맞출 크기'(길이·폭·높이 중 하나)로 균일 비율 조정한 뒤 놓는다. 같은 부품을 여러 번 쓰면 복제한다(메시 공유)."""
import bpy, sys, os, math
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index("--") + 1:]; SRC, OUT = a[0], a[1]; VIEW = a[2] if len(a) > 2 else None
os.makedirs(OUT, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene

def bbox(o):
    """메시 꼭짓점에서 직접 잰 경계(bound_box는 data.transform 뒤에 갱신되지 않는다)."""
    import numpy as np
    a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
    return Vector(a.min(0)), Vector(a.max(0))

def load(name):
    """GLB를 불러 하나로 합치고, 원래 축(Tripo: 앞 -Y 쪽 정면)을 이 스크립트 축으로 맞춘다. 반환: 물체, 크기(x, y, z)."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"{SRC}/{name}/{name}.glb")
    new = [o for o in bpy.data.objects if o not in before]; ms = [o for o in new if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.parent = None; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for e in new:
        if e != o and e.name in bpy.data.objects: bpy.data.objects.remove(e)
    o.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))                          # Tripo 정면(가져오면 +X)을 앞(+Y)으로
    mn, mx = bbox(o)
    o.data.transform(Matrix.Translation(-Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))))   # 원점: 바닥 가운데
    o.name = name; mn, mx = bbox(o); return o, mx - mn

def fit(o, size, axis, value):
    """axis가 'box'면 value=(폭, 길이, 높이)로 축마다 따로 맞춘다(선체 토막의 단면을 서로 맞추려고)."""
    if axis == "box":
        k = Vector([value[i] / size[i] for i in range(3)]); o.data.transform(Matrix.Diagonal((*k, 1))); return Vector(value)
    k = value / size["xyz".index(axis)]; o.data.transform(Matrix.Scale(k, 4)); return size * k

# 배치표: (부품, 맞출 축, 맞출 값 m, [(위치, z회전 도, 좌우 뒤집기)])
#   선체 세 토막은 앞뒤로 이어 붙인다. 지휘탑은 앞 토막 뒤쪽 위, 거주 모듈은 가운데 토막 위 받침.
#   수직 추진기는 앞뒤 두 쌍, 팔이 선체 쪽을 향하게. 다리 넷, 포탑 셋.
PLAN = {}
parts = {}
def place(name, axis, value, spots):
    o, s = load(name); s = fit(o, s, axis, value); parts[name] = (o, s); PLAN[name] = spots; return s

import numpy as np
def verts(o, at=(0, 0, 0), rz=0):
    a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
    if rz: c, s_ = math.cos(math.radians(rz)), math.sin(math.radians(rz)); a = a @ np.array([[c, s_, 0], [-s_, c, 0], [0, 0, 1]])
    return a + np.array(at)

s_bow = place("bow", "box", (18.0, 21.0, 11.0), [])
s_mid = place("mid", "box", (18.0, 24.0, 11.0), [])
s_st = place("stern", "box", (19.0, 19.0, 12.0), [])
H0 = 4.6                                                                            # 선체 바닥 높이(다리 위, 배 밑 램프가 열릴 높이)
y_mid = 0.0; y_bow = y_mid + s_mid.y / 2 + s_bow.y / 2 - .4; y_st = y_mid - s_mid.y / 2 - s_st.y / 2 + .4
PLAN["bow"] = [((0, y_bow, H0), 0, False)]; PLAN["mid"] = [((0, y_mid, H0), 0, False)]; PLAN["stern"] = [((0, y_st, H0), 0, False)]
HULL = np.vstack([verts(parts["bow"][0], (0, y_bow, H0)), verts(parts["mid"][0], (0, y_mid, H0)), verts(parts["stern"][0], (0, y_st, H0))])

def deck(x, y, rx, ry, q=.92):
    """(x, y) 둘레 rx×ry 안의 선체 윗면 높이. 안테나·고리 같은 돌출을 빼려고 높이 분포의 q 분위수를 쓴다."""
    m = (np.abs(HULL[:, 0] - x) < rx) & (np.abs(HULL[:, 1] - y) < ry)
    return float(np.quantile(HULL[m, 2], q))
def side(y, z, sx, ry=1.5, rz=1.5):
    """y, z 근처 선체 옆면의 바깥 x(sx 쪽)."""
    m = (np.abs(HULL[:, 1] - y) < ry) & (np.abs(HULL[:, 2] - z) < rz) & (HULL[:, 0] * sx > 0)
    return float(np.quantile(np.abs(HULL[m, 0]), .97))

# 지휘탑: 앞 토막 뒤쪽 윗면. 거주 모듈: 가운데 토막 받침 위(바닥이 갑판에 닿게).
yt = y_bow - s_bow.y * .18
s_tw = place("tower", "z", 12.0, [((0, yt, deck(0, yt, 3, 3) - .3), 0, False)])
s_hab = place("hab", "y", 14.5, [])
PLAN["hab"] = [((0, y_mid, deck(0, y_mid, 3.5, 5, .80) - .15), 0, False)]

# 수직 추진기: 팔 끝판이 선체 옆면에 붙게. 팔은 메시에서 +x로 뻗는다(진단 렌더로 확인).
#   왼쪽(-x)은 그대로, 오른쪽(+x)은 회전이 아니라 x 거울 대칭으로 둔다(회전하면 추진기 앞면이 뒤를 본다).
#   자리는 가운데 토막의 앞뒤 끝 옆면: 평평한 상자 옆면이라 끝판이 빈틈 없이 붙는다.
s_pod = place("pod", "z", 9.5, [])
pv = verts(parts["pod"][0])
xmax = pv[:, 0].max(); plate = pv[pv[:, 0] > xmax - .35]                              # 팔 끝 고정판
zc = float(np.median(plate[:, 2])); ph = float(np.ptp(plate[:, 1])) / 2
zp = H0 + s_mid.z * .5 - zc                                                            # 고정판 가운데를 선체 높이 가운데에
ypods = (y_mid + s_mid.y / 2 - 3.2, y_mid - s_mid.y / 2 + 3.2)
PLAN["pod"] = []
for sx in (-1, 1):
    for y in ypods:
        xs = side(y, H0 + s_mid.z * .5, sx, ry=max(ph, 1.0), rz=1.2)
        PLAN["pod"].append(((sx * (xs + xmax - .12), y, zp), 0, sx > 0, 0))
print("A 고정판 z", round(zc, 2), "폭", round(ph * 2, 2), "옆면", [round(abs(p[0][0]) - xmax, 2) for p in PLAN["pod"]])

# 다리: 배 길이를 고루 받치게 앞 토막과 뒤 토막 밑(추진기는 가운데 토막이라 겹치지 않는다). 앞다리는 그대로(무릎이 앞), 뒷다리는 180° 돌려 무릎이 뒤를 보게.
#   발을 바깥(앞다리는 앞, 뒷다리는 뒤)으로 6° 벌려 서로 반대쪽을 보는 게 눈에 띄게 한다.
s_leg = place("leg", "z", H0 + 3.6, [])
PLAN["leg"] = [((sx * 6.0, y, 0), rz, sx > 0, tilt) for sx in (-1, 1) for y, rz, tilt in ((y_bow - 2.5, 0, 6), (y_st + 1.5, 180, 6))]

# 포탑: 앞 토막 윗면 하나, 가운데 토막 뒤 끝 좌우 둘(엔진과 거주 모듈 사이).
s_tu = place("turret", "x", 4.0, [])
tu = [(-4.6, y_bow + s_bow.y * .05, 0), (5.0, y_mid - s_mid.y * .5 + 2.6, 180), (-5.0, y_mid - s_mid.y * .5 + 2.6, 180)]
PLAN["turret"] = [((x, y, deck(x, y, 1.6, 1.6, .85) - .1), rz, False) for x, y, rz in tu]
print("거주 z", round(PLAN["hab"][0][0][2], 2), "탑 z", round(PLAN["tower"][0][0][2], 2), "포탑", [round(p[0][2], 1) for p in PLAN["turret"]])

made = []; mirrored = {}
def mesh_for(o, mirror):
    """거울 대칭 메시는 부품마다 한 번만 만들어 공유한다(면 방향도 뒤집어 안팎이 맞게)."""
    if not mirror: return o.data
    if o.name not in mirrored:
        m = o.data.copy(); m.transform(Matrix.Diagonal((-1, 1, 1, 1))); m.flip_normals(); mirrored[o.name] = m
    return mirrored[o.name]
for name, spots in PLAN.items():
    o, s = parts[name]
    for i, sp in enumerate(spots):
        p, rz, mirror = sp[:3]; tilt = sp[3] if len(sp) > 3 else 0
        c = o if i == 0 else o.copy()
        if i: scn.collection.objects.link(c)
        c.data = mesh_for(o, mirror)
        # 기울기: x축 양의 회전은 윗부분을 뒤(-y)로 눕혀 발이 앞으로 나온다. 180° 돈 뒷다리는 같은 값으로 발이 뒤로 나온다.
        c.location = p; c.rotation_mode = "XYZ"; c.rotation_euler = (math.radians(tilt), 0, math.radians(rz))
        c.name = f"{name}_{i}"; made.append(c)
    if not spots: o.hide_render = True
L = [o for o in made]; bpy.context.view_layer.update(); ext = [o.matrix_world @ v for o in L for v in bbox(o)]
mn = Vector([min(p[i] for p in ext) for i in range(3)]); mx = Vector([max(p[i] for p in ext) for i in range(3)])
print("A 전체 크기", [round(x, 1) for x in mx - mn], "삼각형", sum(len(p.vertices) - 2 for o in L for p in o.data.polygons))
for n, (o, s) in parts.items(): print("A", n, [round(x, 1) for x in s])
bpy.ops.object.select_all(action="DESELECT")
for o in L: o.select_set(True)
if __name__ == "__main__": bpy.ops.export_scene.gltf(filepath=f"{OUT}/ship_assembled.glb", use_selection=True, export_format="GLB")

if VIEW and __name__ == "__main__":
    os.makedirs(VIEW, exist_ok=True)
    for im in bpy.data.images:                                                       # 미리보기만: 4K 텍스처 8벌은 GPU 메모리를 넘어 EEVEE가 죽는다
        if im.size[0] > 1024: im.scale(1024, 1024)
    for x, y in ((-6, y_mid + 2), (7, y_bow), (-12, y_st)):
        bpy.ops.mesh.primitive_cylinder_add(radius=.22, depth=1.45, location=(x, y, .72)); b = bpy.context.object; bpy.ops.mesh.primitive_uv_sphere_add(radius=.14, location=(x, y, 1.66)); h = bpy.context.object
        m = bpy.data.materials.new("p"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.9, .4, .05, 1); b.data.materials.append(m); h.data.materials.append(m)
    bpy.ops.mesh.primitive_plane_add(size=1000); g = bpy.context.object; gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.3, .22, .14, 1); g.data.materials.append(gm)
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 4; sun.rotation_euler = (.9, .15, -.7); scn.collection.objects.link(sun)
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .58, .52, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8; scn.world = w
    scn.render.engine = "BLENDER_EEVEE"; scn.render.resolution_x, scn.render.resolution_y = 1280, 720; scn.render.image_settings.file_format = "JPEG"
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.lens = 30; scn.collection.objects.link(cam); scn.camera = cam
    for n, p, t in (("a1", (-70, 62, 22), (0, 0, 8)), ("a2", (64, -60, 20), (0, -4, 8)), ("a3", (-80, 0, 6), (0, 0, 8)), ("a4", (-34, y_mid + 6, 19), (0, y_mid - 4, 13)), ("a5", (-42, 0, 4), (0, 0, 4)), ("a6", (0, 0.1, 95), (0, 0, 0)), ("a7", (-30, ypods[0] + 14, 8), (-9, ypods[0], 7)), ("a8", (24, ypods[1] - 14, 6), (9, ypods[1], 6)), ("a9", (0, ypods[0] + 30, 9), (0, 0, 6))):
        cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); scn.render.filepath = f"{VIEW}/{n}.jpg"; bpy.ops.render.render(write_still=True)
