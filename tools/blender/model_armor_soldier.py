"""강화복 병사: AI 메시 대신 부품 단위로 직접 만든 하드서피스 모델 + 뼈대.

사용: run.py model_armor_soldier.py <출력.glb>

- 장갑판·관절 원판·피스톤·손가락 마디는 모두 모서리를 깎은(bevel) 단단한 부품이며, 부품마다 뼈 하나에 100% 붙는다.
  그래서 움직일 때 판이 휘지 않고 겹치며 미끄러진다.
- 판 사이 틈으로는 검은 속 슈트(한 장짜리, 자동 가중치로 휘어짐)가 보인다.
- 뼈 이름은 rig_humanoid.py와 같다(Unity Humanoid 이름). 동작은 retarget_mocap.py로 넣는다.
- 앞은 -Y, 왼쪽은 +X, 바닥 z=0, 키 약 2.0m.
"""
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------- 재질 ----------------
def mat(name, col, metal, rough, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m
MATS = {
    "paint": mat("ArmorPaint", (0.085, 0.095, 0.045), 0.3, 0.42),      # 올리브 도장
    "paint2": mat("ArmorPaintLight", (0.26, 0.22, 0.13), 0.3, 0.48),   # 밝은 모래색 판
    "metal": mat("Gunmetal", (0.045, 0.048, 0.052), 0.85, 0.32),       # 관절·골격
    "steel": mat("Steel", (0.42, 0.42, 0.40), 1.0, 0.28),              # 볼트·링
    "rubber": mat("UnderSuit", (0.018, 0.018, 0.02), 0.1, 0.7),         # 속 슈트
    "accent": mat("HazardOrange", (0.85, 0.30, 0.03), 0.2, 0.4),       # 경고 주황
    "glow": mat("VisorGlow", (0.05, 0.3, 0.2), 0.0, 0.3, (0.25, 1.0, 0.6), 12.0),
    "glow2": mat("PackGlow", (0.3, 0.12, 0.02), 0.0, 0.3, (1.0, 0.45, 0.08), 8.0),
    "chrome": mat("PistonRod", (0.8, 0.8, 0.78), 1.0, 0.12),
}
MAT_ORDER = list(MATS)

# ---------------- 관절 위치(m) ----------------
J = {
    "Hips": (0, 0.0, 1.02), "Spine": (0, 0.005, 1.14), "Chest": (0, 0.0, 1.30), "Neck": (0, 0.01, 1.58),
    "Head": (0, 0.0, 1.665), "HeadTop": (0, 0.0, 1.93),
}
A = math.radians(48)   # 팔 내림 각(A자)
for sd, sg in (("Left", 1), ("Right", -1)):
    sh = Vector((sg * 0.27, 0.01, 1.505))
    ua = Vector((sg * math.cos(A), 0.02, -math.sin(A))).normalized()
    el = sh + ua * 0.33
    fa = Vector((sg * math.cos(A + 0.08), -0.05, -math.sin(A + 0.08))).normalized()
    wr = el + fa * 0.30
    tip = wr + fa * 0.20
    J.update({sd + "Shoulder": (sg * 0.07, 0.0, 1.50), sd + "UpperArm": sh[:], sd + "LowerArm": el[:],
              sd + "Hand": wr[:], sd + "HandTip": tip[:],
              sd + "UpperLeg": (sg * 0.125, 0.0, 0.99), sd + "LowerLeg": (sg * 0.14, -0.015, 0.565),
              sd + "Foot": (sg * 0.15, 0.03, 0.12), sd + "Toes": (sg * 0.15, -0.12, 0.045),
              sd + "ToeTip": (sg * 0.15, -0.235, 0.04)})
J = {k: Vector(v) for k, v in J.items()}
H = 2.0

# ---------------- 뼈대 ----------------
arm_d = bpy.data.armatures.new("Armature"); rig = bpy.data.objects.new("Armature", arm_d)
sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT"); eb = arm_d.edit_bones
def bone(name, head, tail, parent=None, connect=False):
    b = eb.new(name); b.head = head; b.tail = tail
    if parent: b.parent = eb[parent]; b.use_connect = connect
    return b
bone("Hips", J["Hips"], J["Spine"])
bone("Spine", J["Spine"], J["Chest"], "Hips", True)
bone("Chest", J["Chest"], J["Neck"], "Spine", True)
bone("Neck", J["Neck"], J["Head"], "Chest", True)
bone("Head", J["Head"], J["HeadTop"], "Neck", True)
for sd in ("Left", "Right"):
    bone(sd + "UpperLeg", J[sd + "UpperLeg"], J[sd + "LowerLeg"], "Hips")
    bone(sd + "LowerLeg", J[sd + "LowerLeg"], J[sd + "Foot"], sd + "UpperLeg", True)
    bone(sd + "Foot", J[sd + "Foot"], J[sd + "Toes"], sd + "LowerLeg", True)
    bone(sd + "Toes", J[sd + "Toes"], J[sd + "ToeTip"], sd + "Foot", True)
    bone(sd + "Shoulder", J[sd + "Shoulder"], J[sd + "UpperArm"], "Chest")
    bone(sd + "UpperArm", J[sd + "UpperArm"], J[sd + "LowerArm"], sd + "Shoulder", True)
    bone(sd + "LowerArm", J[sd + "LowerArm"], J[sd + "Hand"], sd + "UpperArm", True)
    bone(sd + "Hand", J[sd + "Hand"], J[sd + "HandTip"], sd + "LowerArm", True)
for b in eb:
    b.align_roll(Vector((0, -1, 0)) if abs(b.vector.normalized().y) < 0.7 else Vector((0, 0, 1)))

# 손가락: 손등(바깥=+sg X 쪽 위)과 손바닥(몸쪽). 손바닥 너비는 앞뒤(Y) 방향.
FING = ["Thumb", "Index", "Middle", "Ring", "Little"]; SEG = ["Proximal", "Intermediate", "Distal"]
FINGER_PTS = {}
for sd, sg in (("Left", 1), ("Right", -1)):
    w = J[sd + "Hand"]; d = (J[sd + "HandTip"] - w).normalized()
    side = d.cross(Vector((0, -1, 0))).normalized()   # 손바닥 법선 비슷한 축
    for k, nm in enumerate(FING[1:]):
        y = -0.033 + k * 0.022
        base = w + d * 0.095 + Vector((0, y, 0))
        L = (0.045, 0.032, 0.026) if nm != "Little" else (0.036, 0.026, 0.022)
        pts = [base]; dd = d.copy()
        for l in L: pts.append(pts[-1] + dd * l)
        FINGER_PTS[sd + nm] = pts
    tb = w + d * 0.03 + Vector((0, -0.045, 0)) - side * 0.012
    td = (d * 0.55 + Vector((0, -0.8, 0))).normalized()
    FINGER_PTS[sd + "Thumb"] = [tb, tb + td * 0.04, tb + td * 0.072, tb + td * 0.098]
    for nm in FING:
        pts = FINGER_PTS[sd + nm]; par = sd + "Hand"
        for si, s in enumerate(SEG):
            b = bone(sd + nm + s, pts[si], pts[si + 1], par, si > 0); b.align_roll(Vector((-sg, 0, 0))); par = sd + nm + s
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------- 부품 도구 ----------------
PARTS = []   # (bmesh, 뼈 이름)
def frame(bn):
    """뼈 기준 좌표계: a=뼈 방향, f=앞(-Y 쪽 수직), s=a×f"""
    b = arm_d.bones[bn]; h = b.head_local.copy(); t = b.tail_local.copy(); a = (t - h).normalized()
    f = Vector((0, -1, 0)); f = f - a * f.dot(a)
    if f.length < 1e-3: f = Vector((0, 0, 1)) - a * a.z
    f.normalize(); s = a.cross(f)
    return h, (t - h).length, a, f, s

def finish(bm, bevel, segs, m, bn, smooth=True, chamfer=0.0):
    if chamfer > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=chamfer, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
        bevel = min(bevel, 0.006) if bevel > 0 else 0.004; segs = 2
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    mi = MAT_ORDER.index(m)
    for f_ in bm.faces: f_.material_index = mi; f_.smooth = smooth
    for e in bm.edges:   # 꺾인 모서리는 날카롭게(법선 분리)
        if e.is_manifold and e.calc_face_angle(0) > math.radians(28): e.smooth = False
    PARTS.append((bm, bn))
    return bm

def cube_bm(sx, sy, sz, taper=(1, 1), skew=(0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x, y, z = v.co
        if z > 0: x *= taper[0]; y *= taper[1]; x += skew[0]; y += skew[1]
        v.co = Vector((x * sx, y * sy, z * sz))
    return bm

def place(bm, M):
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)

def sbox(bn, t0, t1, w, d, off_s=0.0, off_f=0.0, m="paint", bevel=0.012, segs=2, taper=(1, 1), skew=(0, 0), tilt=0.0, ch=0.0):
    """뼈를 따라 놓는 상자: t0~t1(뼈 길이 비율), 너비 w(s축), 깊이 d(f축)."""
    h, L, a, f, s = frame(bn)
    bm = cube_bm(w, d, (t1 - t0) * L, taper, skew)
    R = Matrix((s, f, a)).transposed()
    if tilt: R = R @ Matrix.Rotation(math.radians(tilt), 3, "X")
    c = h + a * ((t0 + t1) / 2 * L) + s * off_s + f * off_f
    M = R.to_4x4(); M.translation = c; place(bm, M)
    return finish(bm, bevel, segs, m, bn, chamfer=ch)

def wbox(bn, c, size, rot=(0, 0, 0), m="paint", bevel=0.012, segs=2, taper=(1, 1), skew=(0, 0), ch=0.0):
    """세계 축 상자(+z가 taper 쪽)."""
    bm = cube_bm(*size, taper=taper, skew=skew)
    M = Euler([math.radians(r) for r in rot]).to_matrix().to_4x4(); M.translation = Vector(c); place(bm, M)
    return finish(bm, bevel, segs, m, bn, chamfer=ch)

def cyl(bn, c, axis, r, depth, m="metal", segs=16, bevel=0.004, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    M = q.to_matrix().to_4x4(); M.translation = Vector(c); place(bm, M)
    return finish(bm, bevel, 1, m, bn)

def bolts(bn, c, axis, pts, r=0.008):
    for p in pts: cyl(bn, Vector(c) + Vector(p), axis, r, 0.008, "steel", 6, 0.0015)

# ---------------- 몸통 ----------------
X, Yv, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
# 골반: 벨트 + 앞가리개(쐐기) + 엉덩이판 + 고관절 덮개
wbox("Hips", (0, 0.0, 1.00), (0.36, 0.26, 0.08), m="metal", ch=0.02)
wbox("Hips", (0, -0.15, 0.925), (0.16, 0.05, 0.17), rot=(-8, 0, 0), m="paint", taper=(0.55, 1), ch=0.02)
wbox("Hips", (0, -0.172, 0.95), (0.05, 0.015, 0.08), m="accent", bevel=0.004)
wbox("Hips", (0, 0.15, 0.945), (0.28, 0.05, 0.15), rot=(12, 0, 0), m="paint", taper=(0.8, 1), ch=0.02)
for sg in (1, -1):
    cyl("Hips", (sg * 0.19, 0, 1.0), X, 0.052, 0.035, "metal")
    cyl("Hips", (sg * 0.21, 0, 1.0), X, 0.03, 0.01, "steel", 12)
    wbox("Hips", (sg * 0.10, -0.138, 1.0), (0.07, 0.03, 0.06), m="metal", ch=0.01)        # 탄창 주머니
    wbox("Hips", (sg * 0.10, -0.155, 1.012), (0.06, 0.01, 0.02), m="paint2", bevel=0.003)
# 복부: 검은 골격 + 겹친 띠 + 앞 복근판 2×2
wbox("Spine", (0, 0.0, 1.13), (0.27, 0.21, 0.17), m="metal", ch=0.02)
for i, z in enumerate((1.075, 1.12, 1.165, 1.21)):
    wbox("Spine", (0, 0.0, z), (0.30 + i * 0.015, 0.23, 0.022), m="steel" if i % 2 else "metal", bevel=0.006)
for sg in (1, -1):
    for z in (1.095, 1.165):
        wbox("Spine", (sg * 0.048, -0.125, z), (0.075, 0.03, 0.055), m="paint", ch=0.01)
# 흉갑: 골격 + 좌우 가슴판(가운데 능선) + 윗가슴판 + 옆구리 쐐기 + 흉골 띠
wbox("Chest", (0, 0.0, 1.38), (0.44, 0.30, 0.24), m="metal", ch=0.04)
for sg in (1, -1):
    wbox("Chest", (sg * 0.105, -0.155, 1.40), (0.20, 0.07, 0.23), rot=(8, 0, sg * 16), m="paint", taper=(1.15, 1.0), ch=0.03)
    wbox("Chest", (sg * 0.13, -0.19, 1.445), (0.10, 0.025, 0.06), rot=(10, 0, sg * 16), m="metal", ch=0.008)   # 환기구
    for k in range(3): wbox("Chest", (sg * 0.132, -0.204, 1.428 + k * 0.018), (0.085, 0.008, 0.007), rot=(10, 0, sg * 16), m="steel", bevel=0.0)
    wbox("Chest", (sg * 0.215, -0.02, 1.36), (0.06, 0.24, 0.20), rot=(0, sg * -8, 0), m="paint", taper=(0.6, 0.85), ch=0.02)   # 옆구리
    wbox("Chest", (sg * 0.215, -0.15, 1.30), (0.04, 0.02, 0.025), m="accent", bevel=0.003)
    wbox("Chest", (sg * 0.13, -0.02, 1.565), (0.07, 0.21, 0.08), rot=(0, sg * 14, 0), m="paint", ch=0.015)   # 목깃 옆
wbox("Chest", (0, -0.195, 1.38), (0.05, 0.03, 0.19), m="metal", ch=0.01)
wbox("Chest", (0, -0.212, 1.42), (0.022, 0.01, 0.05), m="glow", bevel=0.0)
wbox("Chest", (0, -0.12, 1.535), (0.30, 0.07, 0.06), rot=(-25, 0, 0), m="paint2", ch=0.02)
wbox("Chest", (0, 0.0, 1.55), (0.26, 0.22, 0.05), m="metal", ch=0.015)
# 배낭(동력 장치): 본체 + 덮개 + 옆 원통 + 배기통 + 주황 냉각창
wbox("Chest", (0, 0.245, 1.40), (0.36, 0.17, 0.34), m="metal", ch=0.04)
wbox("Chest", (0, 0.335, 1.43), (0.28, 0.03, 0.24), m="paint", ch=0.03)
for k in range(4): wbox("Chest", (0, 0.352, 1.35 + k * 0.03), (0.17, 0.01, 0.01), m="glow2", bevel=0.0)
for sg in (1, -1):
    cyl("Chest", (sg * 0.21, 0.26, 1.40), Z, 0.05, 0.28, "paint", 16, 0.008)
    for zz in (1.29, 1.40, 1.51): cyl("Chest", (sg * 0.21, 0.26, zz), Z, 0.056, 0.016, "steel", 16, 0.002)
    cyl("Chest", (sg * 0.11, 0.27, 1.615), Z, 0.04, 0.09, "metal", 16, 0.006)
    cyl("Chest", (sg * 0.11, 0.27, 1.665), Z, 0.031, 0.02, "glow2", 16, 0.0)
    cyl("Chest", (sg * 0.11, 0.27, 1.64), Z, 0.046, 0.012, "steel", 16, 0.002)
# 목
cyl("Neck", (0, 0.005, 1.60), Z, 0.068, 0.07, "metal", 16, 0.006)
for zz in (1.58, 1.61): cyl("Neck", (0, 0.005, zz), Z, 0.074, 0.01, "steel", 16, 0.002)

# ---------------- 투구 ----------------
wbox("Head", (0, 0.015, 1.785), (0.24, 0.28, 0.23), m="paint", taper=(0.84, 0.86), ch=0.045)
wbox("Head", (0, -0.112, 1.84), (0.25, 0.06, 0.045), rot=(-12, 0, 0), m="paint2", ch=0.015)   # 이마 능선
wbox("Head", (0, -0.128, 1.745), (0.21, 0.06, 0.12), m="metal", taper=(0.7, 1), ch=0.025)   # 얼굴판
wbox("Head", (0, -0.156, 1.79), (0.17, 0.018, 0.03), rot=(-6, 0, 0), m="glow", bevel=0.005)   # 시야 띠
wbox("Head", (0, -0.163, 1.70), (0.11, 0.06, 0.075), rot=(20, 0, 0), m="paint", taper=(0.55, 0.7), ch=0.016)   # 턱
for k in range(3): wbox("Head", (0, -0.19, 1.685 + k * 0.015), (0.05, 0.008, 0.006), rot=(20, 0, 0), m="steel", bevel=0.0)
wbox("Head", (0, 0.0, 1.905), (0.035, 0.22, 0.03), m="paint2", ch=0.01)     # 정수리 지느러미
wbox("Head", (0, 0.12, 1.72), (0.18, 0.05, 0.10), rot=(18, 0, 0), m="paint", ch=0.015)   # 뒷목 가리개
for sg in (1, -1):
    wbox("Head", (sg * 0.112, -0.075, 1.73), (0.04, 0.13, 0.10), rot=(0, 0, sg * -15), m="paint", ch=0.012)   # 볼판
    cyl("Head", (sg * 0.128, 0.0, 1.78), X, 0.045, 0.03, "metal", 16)
    cyl("Head", (sg * 0.146, 0.0, 1.78), X, 0.024, 0.012, "accent", 12)
cyl("Head", (0.11, 0.06, 1.91), Z, 0.006, 0.12, "steel", 6, 0.0)
cyl("Head", (0.11, 0.06, 1.975), Z, 0.009, 0.012, "glow", 6, 0.0)

# ---------------- 팔 ----------------
for sd, sg in (("Left", 1), ("Right", -1)):
    S = J[sd + "UpperArm"]; o = -sg   # 바깥쪽 = -sg * s
    # 견갑 3겹(쇄골 뼈에 붙음)
    wbox(sd + "Shoulder", S + Vector((sg * 0.025, 0, 0.07)), (0.27, 0.31, 0.11), rot=(0, sg * -20, 0), m="paint", taper=(0.75, 0.85), ch=0.04)
    wbox(sd + "Shoulder", S + Vector((sg * 0.105, 0, 0.0)), (0.12, 0.29, 0.10), rot=(0, sg * -55, 0), m="metal", ch=0.02)
    wbox(sd + "Shoulder", S + Vector((sg * 0.14, 0, -0.065)), (0.06, 0.27, 0.07), rot=(0, sg * -70, 0), m="paint2", ch=0.015)
    wbox(sd + "Shoulder", S + Vector((sg * 0.118, 0, 0.075)), (0.045, 0.27, 0.035), rot=(0, sg * -38, 0), m="accent", bevel=0.006)
    for k in (-1, 0, 1): wbox(sd + "Shoulder", S + Vector((sg * 0.121, k * 0.065, 0.077)), (0.047, 0.028, 0.037), rot=(0, sg * -38, 0), m="metal", bevel=0.004)
    bolts(sd + "Shoulder", S + Vector((sg * 0.02, 0, 0.128)), Z, [(0, -0.1, 0), (0, 0.1, 0)], 0.01)
    # 위팔: 골격 + 바깥 판 + 앞 판
    sbox(sd + "UpperArm", 0.18, 0.88, 0.11, 0.11, m="metal", ch=0.025)
    sbox(sd + "UpperArm", 0.26, 0.84, 0.04, 0.12, off_s=o * 0.06, m="paint", ch=0.012)
    sbox(sd + "UpperArm", 0.32, 0.78, 0.08, 0.03, off_f=0.06, m="paint2", ch=0.008)
    # 팔꿈치 경첩
    e = J[sd + "LowerArm"]; ha, La, aa, fa_, sa = frame(sd + "LowerArm")
    cyl(sd + "LowerArm", e, fa_, 0.058, 0.13, "metal", 20, 0.006)
    for sgn in (1, -1): cyl(sd + "LowerArm", e + fa_ * sgn * 0.068, fa_, 0.032, 0.012, "steel", 16, 0.002)
    # 아래팔 건틀릿: 본체 + 바깥 장갑 + 빛 띠 + 손목 띠 + 장치 상자
    sbox(sd + "LowerArm", 0.12, 0.95, 0.13, 0.135, m="paint", taper=(1.12, 1.1), ch=0.03)
    sbox(sd + "LowerArm", 0.22, 0.86, 0.035, 0.10, off_s=o * 0.072, m="metal", ch=0.01)
    sbox(sd + "LowerArm", 0.32, 0.76, 0.012, 0.03, off_s=o * 0.092, m="glow", bevel=0.0)
    sbox(sd + "LowerArm", 0.30, 0.62, 0.06, 0.05, off_f=-0.08, m="metal", ch=0.01)
    sbox(sd + "LowerArm", 0.88, 0.99, 0.15, 0.15, m="metal", ch=0.012)
    # 손
    sbox(sd + "Hand", 0.0, 0.50, 0.045, 0.10, m="metal", ch=0.01)
    sbox(sd + "Hand", 0.06, 0.46, 0.02, 0.085, off_s=o * 0.028, m="paint", ch=0.007)
    for nm in FING:
        for si, s_ in enumerate(SEG):
            w_ = 0.021 if nm != "Thumb" else 0.026
            sbox(sd + nm + s_, -0.05, 1.0, w_, w_, m="metal" if si != 1 else "paint", bevel=0.004, segs=1, ch=0.004)

# ---------------- 다리 ----------------
for sd, sg in (("Left", 1), ("Right", -1)):
    o = -sg
    # 허벅지: 골격 + 앞판 + 바깥판 + 허리 덮개(태싯)
    sbox(sd + "UpperLeg", 0.10, 0.88, 0.17, 0.18, m="metal", taper=(0.85, 0.85), ch=0.03)
    sbox(sd + "UpperLeg", 0.16, 0.82, 0.15, 0.06, off_f=0.08, m="paint", taper=(0.78, 1), ch=0.025)
    sbox(sd + "UpperLeg", 0.24, 0.66, 0.05, 0.02, off_f=0.115, m="metal", ch=0.004)
    sbox(sd + "UpperLeg", 0.14, 0.70, 0.04, 0.15, off_s=o * 0.09, m="paint", ch=0.012)
    sbox(sd + "UpperLeg", -0.02, 0.32, 0.045, 0.19, off_s=o * 0.115, off_f=0.01, m="paint2", taper=(1, 0.9), ch=0.015)
    sbox(sd + "UpperLeg", 0.02, 0.10, 0.05, 0.12, off_s=o * 0.12, m="accent", bevel=0.004)
    # 무릎
    k = J[sd + "LowerLeg"]; hk, Lk, ak, fk, sk = frame(sd + "LowerLeg")
    cyl(sd + "LowerLeg", k, sk, 0.065, 0.19, "metal", 20, 0.006)
    for sgn in (1, -1): cyl(sd + "LowerLeg", k + sk * sgn * 0.098, sk, 0.04, 0.012, "steel", 16, 0.002)
    sbox(sd + "LowerLeg", -0.07, 0.17, 0.13, 0.06, off_f=0.09, m="paint2", taper=(0.65, 1), tilt=-8, ch=0.02)
    # 정강이: 골격 + 큰 정강이판 + 가운데 띠 + 종아리
    sbox(sd + "LowerLeg", 0.12, 0.88, 0.15, 0.16, m="metal", taper=(0.82, 0.85), ch=0.03)
    sbox(sd + "LowerLeg", 0.17, 0.86, 0.15, 0.06, off_f=0.088, m="paint", taper=(0.7, 1), ch=0.03)
    sbox(sd + "LowerLeg", 0.28, 0.66, 0.04, 0.015, off_f=0.12, m="metal", bevel=0.004)
    sbox(sd + "LowerLeg", 0.18, 0.70, 0.11, 0.06, off_f=-0.085, m="paint", taper=(0.75, 1), ch=0.02)
    sbox(sd + "LowerLeg", 0.86, 0.97, 0.15, 0.15, m="metal", ch=0.012)
    # 장화
    a_ = J[sd + "Foot"]
    cyl(sd + "Foot", a_, X, 0.055, 0.17, "metal", 16, 0.006)
    wbox(sd + "Foot", (a_.x, -0.01, 0.09), (0.16, 0.19, 0.10), m="paint", taper=(0.9, 0.85), ch=0.025)
    wbox(sd + "Foot", (a_.x, -0.03, 0.025), (0.17, 0.28, 0.045), m="metal", ch=0.012)
    wbox(sd + "Foot", (a_.x, 0.085, 0.08), (0.13, 0.05, 0.10), m="metal", ch=0.012)
    wbox(sd + "Toes", (a_.x, -0.165, 0.048), (0.16, 0.065, 0.12), rot=(90, 0, 0), m="paint", taper=(0.85, 0.55), ch=0.02)
    wbox(sd + "Toes", (a_.x, -0.18, 0.012), (0.165, 0.12, 0.022), m="metal", ch=0.006)

# ---------------- 유압 피스톤(무릎 바깥, 팔꿈치 뒤) ----------------
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT"); eb = arm_d.edit_bones
PSPEC = []
for sd, sg in (("Left", 1), ("Right", -1)):
    ul, ll = J[sd + "UpperLeg"], J[sd + "LowerLeg"]; ft = J[sd + "Foot"]
    A_ = ul + (ll - ul) * 0.42 + Vector((sg * 0.12, 0.02, 0)); B_ = ll + (ft - ll) * 0.33 + Vector((sg * 0.11, 0.02, 0))
    PSPEC.append((sd + "KneePiston", sd + "UpperLeg", sd + "LowerLeg", A_, B_))
    ua, la, hd = J[sd + "UpperArm"], J[sd + "LowerArm"], J[sd + "Hand"]
    A_ = ua + (la - ua) * 0.40 + Vector((0, 0.085, 0)); B_ = la + (hd - la) * 0.35 + Vector((0, 0.08, 0))
    PSPEC.append((sd + "ElbowPiston", sd + "UpperArm", sd + "LowerArm", A_, B_))
for nm, pa, pb_, A_, B_ in PSPEC:
    L0 = (B_ - A_).length; d = (B_ - A_).normalized()
    c = eb.new(nm + "Cyl"); c.head = A_; c.tail = A_ + d * 0.62 * L0; c.parent = eb[pa]
    r = eb.new(nm + "Rod"); r.head = B_; r.tail = B_ - d * 0.62 * L0; r.parent = eb[pb_]
    for x in (c, r): x.align_roll(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, -1, 0)))
bpy.ops.object.mode_set(mode="OBJECT")
for nm, pa, pb_, A_, B_ in PSPEC:
    L0 = (B_ - A_).length; d = (B_ - A_).normalized(); rc = 0.022 if "Knee" in nm else 0.016
    cyl(nm + "Cyl", A_ + d * (0.31 * L0 - 0.01), d, rc, 0.62 * L0 + 0.02, "metal", 14, 0.003)
    cyl(nm + "Cyl", A_, d, rc * 1.45, 0.035, "steel", 14, 0.003)
    cyl(nm + "Rod", B_ - d * (0.31 * L0 - 0.01), d, rc * 0.5, 0.62 * L0 + 0.02, "chrome", 12, 0.0)
    cyl(nm + "Rod", B_, d, rc * 1.25, 0.03, "metal", 14, 0.003)

# ---------------- 부품 합치기(조각마다 뼈 하나에 100%) ----------------
me = bpy.data.meshes.new("Armor"); armor = bpy.data.objects.new("Armor", me); sc.collection.objects.link(armor)
for m in MAT_ORDER: me.materials.append(MATS[m])
allbm = bmesh.new(); owner = []
for bm, bn in PARTS:
    n0 = len(allbm.verts)
    tmp = bpy.data.meshes.new("tmp"); bm.to_mesh(tmp); allbm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    owner += [bn] * (len(allbm.verts) - n0); bm.free()
allbm.to_mesh(me); allbm.free()
groups = {}
for i, bn in enumerate(owner):
    if bn not in groups: groups[bn] = armor.vertex_groups.new(name=bn)
    groups[bn].add([i], 1.0, "REPLACE")
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
bpy.context.view_layer.objects.active = armor; armor.select_set(True)
armor.parent = rig; am = armor.modifiers.new("Armature", "ARMATURE"); am.object = rig
print("ARMOR parts", len(PARTS), "verts", len(me.vertices))

# ---------------- 속 슈트(휘는 한 장 메시, 판 틈으로 보임) ----------------
sk_pts = {"pelvis": (0, 0.0, 1.0), "waist": (0, 0.0, 1.14), "chest": (0, 0.0, 1.32), "uchest": (0, 0.0, 1.48),
          "neck": (0, 0.0, 1.60), "head": (0, 0.0, 1.70)}
rad = {"pelvis": 0.15, "waist": 0.14, "chest": 0.17, "uchest": 0.17, "neck": 0.06, "head": 0.08}
edges = [("pelvis", "waist"), ("waist", "chest"), ("chest", "uchest"), ("uchest", "neck"), ("neck", "head")]
for sd, sg in (("Left", 1), ("Right", -1)):
    p = sd[0]
    for k_, (jn, r_) in {"hip": ("UpperLeg", 0.085), "knee": ("LowerLeg", 0.062), "ankle": ("Foot", 0.048),
                         "toe": ("Toes", 0.04), "sh": ("UpperArm", 0.062), "el": ("LowerArm", 0.05),
                         "wr": ("Hand", 0.038), "hand": ("HandTip", 0.03)}.items():
        sk_pts[p + k_] = J[sd + jn][:]; rad[p + k_] = r_
    sk_pts[p + "clav"] = (sg * 0.12, 0, 1.49); rad[p + "clav"] = 0.08
    edges += [("pelvis", p + "hip"), (p + "hip", p + "knee"), (p + "knee", p + "ankle"), (p + "ankle", p + "toe"),
              ("uchest", p + "clav"), (p + "clav", p + "sh"), (p + "sh", p + "el"), (p + "el", p + "wr"), (p + "wr", p + "hand")]
names = list(sk_pts)
um = bpy.data.meshes.new("UnderSuit")
um.from_pydata([sk_pts[n] for n in names], [(names.index(a), names.index(b)) for a, b in edges], [])
under = bpy.data.objects.new("UnderSuit", um); sc.collection.objects.link(under)
skm = under.modifiers.new("skin", "SKIN")
for i, n in enumerate(names):
    um.skin_vertices[0].data[i].radius = (rad[n], rad[n])
um.skin_vertices[0].data[names.index("pelvis")].use_root = True
sub = under.modifiers.new("sub", "SUBSURF"); sub.levels = 2
bpy.ops.object.select_all(action="DESELECT"); under.select_set(True); bpy.context.view_layer.objects.active = under
bpy.ops.object.modifier_apply(modifier="skin"); bpy.ops.object.modifier_apply(modifier="sub")
um.materials.append(MATS["rubber"])
bpy.ops.object.shade_smooth()
# 자동 가중치(손가락·피스톤 뼈 제외: 잠시 변형 끔)
skip = [b for b in arm_d.bones if any(x in b.name for x in ("Piston",) + tuple(FING))]
for b in skip: b.use_deform = False
bpy.ops.object.select_all(action="DESELECT"); under.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
for b in skip: b.use_deform = True
print("UNDER verts", len(um.vertices), "groups", len(under.vertex_groups))

# ---------------- 표면 굽기: 도장 벗겨짐·틈새 때·얼룩 → 텍스처 한 장 ----------------
import os
TEX = int(os.environ.get("TEX", "2048"))
if TEX:
    bpy.ops.object.select_all(action="DESELECT"); armor.select_set(True); bpy.context.view_layer.objects.active = armor
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002)
    bpy.ops.uv.pack_islands(margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(os.environ.get("BAKE_SAMPLES", "24"))
    imgs = {k: bpy.data.images.new("soldier_" + k, TEX, TEX, alpha=False) for k in ("base", "rough", "metal", "emit")}
    for k in ("rough", "metal"): imgs[k].colorspace_settings.name = "Non-Color"
    WEAR = {"paint": 1.0, "paint2": 1.0, "accent": 0.8, "metal": 0.35, "steel": 0.1, "glow": 0, "glow2": 0, "chrome": 0, "rubber": 0}
    orig = {}
    def setup(m, key, which):
        nt = m.node_tree; N = nt.nodes; Lk = nt.links
        b = N["Principled BSDF"]
        col = b.inputs["Base Color"].default_value[:3]; met = b.inputs["Metallic"].default_value; rgh = b.inputs["Roughness"].default_value
        ecol = b.inputs["Emission Color"].default_value[:3]; est = b.inputs["Emission Strength"].default_value
        outn = next(n for n in N if n.type == "OUTPUT_MATERIAL")
        orig.setdefault(m.name, outn.inputs["Surface"].links[0].from_socket)
        for n in [n for n in N if n.label.startswith("bk_")]: N.remove(n)
        def node(t, lab, **kw):
            n = N.new(t); n.label = "bk_" + lab
            for k2, v in kw.items(): setattr(n, k2, v)
            return n
        tc = node("ShaderNodeTexCoord", "tc")
        # 모서리 마스크: 둥근 모서리 법선과 실제 법선 차이
        bev = node("ShaderNodeBevel", "bev"); bev.inputs["Radius"].default_value = 0.006; bev.samples = 8
        geo = node("ShaderNodeNewGeometry", "geo")
        dp = node("ShaderNodeVectorMath", "dp", operation="DOT_PRODUCT"); Lk.new(bev.outputs[0], dp.inputs[0]); Lk.new(geo.outputs["Normal"], dp.inputs[1])
        em = node("ShaderNodeMapRange", "em"); em.inputs[1].default_value = 0.995; em.inputs[2].default_value = 0.93
        Lk.new(dp.outputs["Value"], em.inputs[0])
        # 벗겨짐을 얼룩지게: 노이즈로 깎기
        nz = node("ShaderNodeTexNoise", "nz"); nz.inputs["Scale"].default_value = 38; nz.inputs["Detail"].default_value = 6
        Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
        wm = node("ShaderNodeMath", "wm", operation="MULTIPLY"); Lk.new(em.outputs[0], wm.inputs[0]); Lk.new(nz.outputs["Fac"], wm.inputs[1])
        wr = node("ShaderNodeMapRange", "wr"); wr.inputs[1].default_value = 0.28; wr.inputs[2].default_value = 0.42
        Lk.new(wm.outputs[0], wr.inputs[0])
        wk = node("ShaderNodeMath", "wk", operation="MULTIPLY"); Lk.new(wr.outputs[0], wk.inputs[0]); wk.inputs[1].default_value = WEAR.get(key, 0)
        # 긁힘: 늘인 노이즈 선
        sc_ = node("ShaderNodeMapping", "scm"); sc_.inputs["Scale"].default_value = (1, 1, 14); Lk.new(tc.outputs["Object"], sc_.inputs["Vector"])
        nz2 = node("ShaderNodeTexNoise", "nz2"); nz2.inputs["Scale"].default_value = 60; nz2.inputs["Detail"].default_value = 2
        Lk.new(sc_.outputs[0], nz2.inputs["Vector"])
        sr = node("ShaderNodeMapRange", "sr"); sr.inputs[1].default_value = 0.68; sr.inputs[2].default_value = 0.74; Lk.new(nz2.outputs["Fac"], sr.inputs[0])
        sk = node("ShaderNodeMath", "sk", operation="MULTIPLY"); Lk.new(sr.outputs[0], sk.inputs[0]); sk.inputs[1].default_value = 0.5 * WEAR.get(key, 0)
        wear = node("ShaderNodeMath", "wear", operation="MAXIMUM"); Lk.new(wk.outputs[0], wear.inputs[0]); Lk.new(sk.outputs[0], wear.inputs[1])
        # 틈새 때(AO) + 큰 얼룩
        ao = node("ShaderNodeAmbientOcclusion", "ao"); ao.inputs["Distance"].default_value = 0.05; ao.samples = 12
        aor = node("ShaderNodeMapRange", "aor"); aor.inputs[3].default_value = 0.35; aor.inputs[4].default_value = 1.0; Lk.new(ao.outputs["AO"], aor.inputs[0])
        nz3 = node("ShaderNodeTexNoise", "nz3"); nz3.inputs["Scale"].default_value = 4; nz3.inputs["Detail"].default_value = 4
        Lk.new(tc.outputs["Object"], nz3.inputs["Vector"])
        blot = node("ShaderNodeMapRange", "blot"); blot.inputs[3].default_value = 0.82; blot.inputs[4].default_value = 1.08; Lk.new(nz3.outputs["Fac"], blot.inputs[0])
        dirt = node("ShaderNodeMath", "dirt", operation="MULTIPLY"); Lk.new(aor.outputs[0], dirt.inputs[0]); Lk.new(blot.outputs[0], dirt.inputs[1])
        emi = node("ShaderNodeEmission", "emi"); Lk.new(emi.outputs[0], outn.inputs["Surface"])
        if which == "base":
            base = node("ShaderNodeRGB", "base"); base.outputs[0].default_value = (*col, 1)
            mixw = node("ShaderNodeMix", "mixw", data_type="RGBA"); Lk.new(wear.outputs[0], mixw.inputs["Factor"])
            Lk.new(base.outputs[0], mixw.inputs[6]); mixw.inputs[7].default_value = (0.36, 0.35, 0.33, 1)
            mul = node("ShaderNodeMix", "mul", data_type="RGBA", blend_type="MULTIPLY"); mul.inputs["Factor"].default_value = 1.0
            Lk.new(mixw.outputs[2], mul.inputs[6]); Lk.new(dirt.outputs[0], mul.inputs[7])
            Lk.new(mul.outputs[2], emi.inputs["Color"])
        elif which == "rough":
            # 벗겨진 곳은 매끈, 때 낀 곳은 더 거칠게
            mrg = node("ShaderNodeMapRange", "mrg"); mrg.inputs[3].default_value = rgh + 0.08; mrg.inputs[4].default_value = 0.32
            Lk.new(wear.outputs[0], mrg.inputs[0])
            dd = node("ShaderNodeMath", "dd", operation="MULTIPLY_ADD"); Lk.new(dirt.outputs[0], dd.inputs[0]); dd.inputs[1].default_value = -0.15; dd.inputs[2].default_value = 0.15
            rg2 = node("ShaderNodeMath", "rg2", operation="ADD"); Lk.new(mrg.outputs[0], rg2.inputs[0]); Lk.new(dd.outputs[0], rg2.inputs[1])
            Lk.new(rg2.outputs[0], emi.inputs["Color"])
        elif which == "metal":
            mmb = node("ShaderNodeMapRange", "mmb"); mmb.inputs[3].default_value = met; mmb.inputs[4].default_value = 1.0
            Lk.new(wear.outputs[0], mmb.inputs[0])
            Lk.new(mmb.outputs[0], emi.inputs["Color"])
        else:
            k2 = min(1.0, est / 12.0)
            emi.inputs["Color"].default_value = (ecol[0] * k2, ecol[1] * k2, ecol[2] * k2, 1)
        tex = node("ShaderNodeTexImage", "tex"); tex.image = imgs[which]; N.active = tex
    for which in ("base", "rough", "metal", "emit"):
        for key, m in MATS.items():
            if key == "rubber": continue
            setup(m, key, which)
        bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
        print("BAKED", which)
    # 굽힌 텍스처로 한 장짜리 재질
    am_ = bpy.data.materials.new("SoldierArmor"); am_.use_nodes = True; N = am_.node_tree.nodes; Lk = am_.node_tree.links
    b = N["Principled BSDF"]
    def timg(img, nc=False):
        t = N.new("ShaderNodeTexImage"); t.image = img
        if nc: img.colorspace_settings.name = "Non-Color"
        return t
    tb_ = timg(imgs["base"]); Lk.new(tb_.outputs["Color"], b.inputs["Base Color"])
    import numpy as _np
    rr = _np.array(imgs["rough"].pixels[:]).reshape(-1, 4); mm = _np.array(imgs["metal"].pixels[:]).reshape(-1, 4)
    mrimg = bpy.data.images.new("soldier_mr", TEX, TEX, alpha=False); mrimg.colorspace_settings.name = "Non-Color"
    px = _np.zeros_like(rr); px[:, 1] = rr[:, 0]; px[:, 2] = mm[:, 0]; px[:, 3] = 1; mrimg.pixels = px.ravel().tolist()
    print("MR mean rough", round(float(rr[:, 0].mean()), 3), "metal", round(float(mm[:, 0].mean()), 3))
    imgs = {"base": imgs["base"], "mr": mrimg, "emit": imgs["emit"]}
    tm = timg(imgs["mr"], True); sp = N.new("ShaderNodeSeparateColor"); Lk.new(tm.outputs["Color"], sp.inputs[0])
    Lk.new(sp.outputs[1], b.inputs["Roughness"]); Lk.new(sp.outputs[2], b.inputs["Metallic"])
    te = timg(imgs["emit"]); Lk.new(te.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 12.0
    for img in imgs.values():
        img.file_format = "PNG"; img.filepath_raw = os.path.splitext(out)[0] + "_" + img.name.split("_")[-1] + ".png"; img.save(); img.pack()
    me.materials.clear(); me.materials.append(am_)
    for p_ in me.polygons: p_.material_index = 0

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False)
print("DONE", out)
