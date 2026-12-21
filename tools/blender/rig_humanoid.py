"""AI 3D 사람형 모델에 Unity Humanoid 규격 뼈대를 심고 기본 애니메이션을 만든다.

사용(Blender 또는 bpy):
  run.py rig_humanoid.py <입력.glb> <출력 접두어> <키(m)> [설정 json]

하는 일:
  1. 모델을 불러와 키를 맞추고 발을 z=0에 둔다. 앞은 -Y다.
  2. 메시 모양에서 관절 위치를 찾는다(발, 무릎, 손, 어깨, 척추 높이).
  3. Unity Humanoid 이름(Hips, Spine, Chest, Neck, Head, LeftUpperArm ...)으로 뼈대를 만든다.
  4. 복셀로 다시 만든 대리 메시에 자동 가중치를 준 뒤 원래 메시로 옮긴다.
     (AI 메시는 구멍·겹침이 많아 바로 자동 가중치를 주면 실패하기 쉽다.)
  5. Idle, Walk, Attack 동작을 만든다(제자리 동작, 30fps).
  6. <접두어>.glb(웹 미리보기), <접두어>.fbx(Unity), <접두어>_joints.png(관절 확인용)를 쓴다.

설정 json(선택): {"hand_z": [0.3, 0.7], "shoulder_k": 0.62, "attack": "punch" | "swing"}
"""
import sys, os, json, math
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy
import numpy as np
from mathutils import Vector, Quaternion, Matrix

src, out, height = sys.argv[1], sys.argv[2], float(sys.argv[3])
cfg = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
assert len(meshes) == 1, "메시가 하나여야 한다"
body = meshes[0]
# 부모(빈 객체)를 떼고 변환을 메시에 굽는다
mw = body.matrix_world.copy()
body.parent = None
body.matrix_world = mw
for o in list(bpy.data.objects):
    if o is not body: bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# glTF는 UV 이음매마다 점을 갈라 놓는다. 같은 자리의 점을 합쳐야 한 장의 피부로 이어진다
# (UV는 면 모서리마다 따로 저장되므로 합쳐도 텍스처는 그대로다).
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=1e-6, use_sharp_edge_from_normals=False)
bpy.ops.object.mode_set(mode="OBJECT")

V = np.array([v.co[:] for v in body.data.vertices])
mn, mx = V.min(0), V.max(0)
s = height / (mx[2] - mn[2]); SCALE = s; CENTER = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
V = (V - np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])) * s
body.data.vertices.foreach_set("co", V.ravel())
body.data.update()
H = height
W = V[:, 0].max() - V[:, 0].min()

def band(z0, z1, cond=None):
    m = (V[:, 2] >= z0 * H) & (V[:, 2] <= z1 * H)
    if cond is not None: m &= cond(V)
    return V[m]

# --- 관절 찾기 ---
core = lambda P: np.abs(P[:, 0]) < 0.12 * W
def yc(z):
    b = band(z - 0.02, z + 0.02, core)
    return float(np.median(b[:, 1])) if len(b) else 0.0

J = {}
for side, sg in (("Left", 1), ("Right", -1)):
    sidec = (lambda P, sg=sg: P[:, 0] * sg > 0.02 * W)
    foot = band(0.0, 0.06, sidec)
    fx, fy = float(np.median(foot[:, 0])), float(np.median(foot[:, 1]))
    toe_y = float(np.percentile(foot[:, 1], 3))
    knee = band(0.26, 0.30, sidec)
    kx, ky = float(np.median(knee[:, 0])), float(np.median(knee[:, 1]))
    J[side + "Foot"] = Vector((fx, fy + 0.02 * H, 0.075 * H))
    J[side + "Toes"] = Vector((fx, (fy + toe_y) / 2, 0.025 * H))
    J[side + "ToeTip"] = Vector((fx, toe_y, 0.02 * H))
    J[side + "LowerLeg"] = Vector((kx, ky, 0.28 * H))
    J[side + "UpperLeg"] = Vector((kx * 0.85, yc(0.5), cfg.get("hip_z", 0.50) * H))
    # 팔 추적: 아래에서 위로 얇게 잘라, 몸통·다리와 떨어진 바깥 덩어리(팔)를 찾는다
    sh_z = cfg.get("shoulder_z", 0.80) * H
    trace = []
    for zz in np.arange(cfg.get("trace_from", 0.22), 0.74, 0.01):
        sl = V[(np.abs(V[:, 2] - zz * H) < 0.006 * H) & (V[:, 0] * sg > 0)]
        if len(sl) < 10: continue
        xs = np.sort(sl[:, 0] * sg); bw = 0.008 * H
        segs = []; a = xs[0]; prev = xs[0]
        for x in xs[1:]:
            if x - prev > bw: segs.append((a, prev)); a = x
            prev = x
        segs.append((a, prev))
        segs = [g for g in segs if ((xs >= g[0]) & (xs <= g[1])).sum() >= 8]
        if len(segs) >= 2:
            g = segs[-1]; m = (sl[:, 0] * sg >= g[0]) & (sl[:, 0] * sg <= g[1])
            if np.mean(sl[m, 0]) * sg < kx * sg + cfg.get("arm_gap", 0.07) * H: continue
            trace.append((zz * H, float(np.mean(sl[m, 0])), float(np.mean(sl[m, 1]))))
    # 가장 긴 연속 구간만 쓴다
    runs = []; cur = []
    for t in trace:
        if cur and t[0] - cur[-1][0] > 0.025 * H: runs.append(cur); cur = []
        cur.append(t)
    if cur: runs.append(cur)
    if not runs:  # 팔이 몸에 붙어 못 찾으면 기본 비율로 둔다(설정 override로 보정)
        runs = [[(z * H, sg * 0.22 * H, 0.0) for z in np.arange(0.42, 0.66, 0.01)]]
    run = max(runs, key=len)
    tip_z = run[0][0]
    def at(z):
        return min(run, key=lambda t: abs(t[0] - z))
    hc = at(tip_z + 0.045 * H); wr = at(tip_z + 0.09 * H)
    top = band(sh_z / H - 0.04, sh_z / H + 0.02, lambda P, sg=sg: P[:, 0] * sg > 0)
    sx = float(np.percentile(top[:, 0] * sg, 98)) * sg * cfg.get("shoulder_k", 0.62)
    shoulder = Vector((sx, yc(0.8), sh_z))
    wrist = Vector((wr[1], wr[2], wr[0]))
    hand = Vector((hc[1], hc[2], hc[0]))
    ez = (shoulder.z + wrist.z) / 2
    eb_ = at(ez)
    elbow = Vector((eb_[1], eb_[2] + 0.015 * H, ez)) if abs(eb_[0] - ez) < 0.03 * H else (shoulder + wrist) / 2 + Vector((0, 0.02 * H, 0))
    d = (hand - wrist).normalized()
    print("ARM", side, "tip", round(tip_z / H, 3), "run", round(run[0][0] / H, 2), round(run[-1][0] / H, 2))
    J[side + "Shoulder"] = Vector((sg * 0.04 * H, yc(0.8), sh_z - 0.01 * H))
    J[side + "UpperArm"] = shoulder
    J[side + "LowerArm"] = elbow
    J[side + "Hand"] = wrist
    J[side + "HandTip"] = Vector((hand.x, hand.y, tip_z))
J["Hips"] = Vector((0, yc(0.53), 0.53 * H))
J["Spine"] = Vector((0, yc(0.6), 0.6 * H))
J["Chest"] = Vector((0, yc(0.7), 0.7 * H))
J["Neck"] = Vector((0, yc(0.83), 0.83 * H))
J["Head"] = Vector((0, yc(0.88), 0.88 * H))
J["HeadTop"] = Vector((0, yc(0.88), 1.0 * H))
for k2, v2 in cfg.get("override", {}).items():
    J[k2] = Vector([c * H for c in v2])

# --- 뼈대 ---
arm_d = bpy.data.armatures.new("Armature")
rig = bpy.data.objects.new("Armature", arm_d)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_d.edit_bones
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
# 굴림(roll): 팔다리 로컬 X축이 세계 X축에 가깝게
for b in eb:
    b.align_roll(Vector((0, -1, 0)) if abs(b.vector.normalized().y) < 0.7 else Vector((0, 0, 1)))
bpy.ops.object.mode_set(mode="OBJECT")

# --- 가중치: 복셀 대리 메시 → 원래 메시 ---
proxy = body.copy(); proxy.data = body.data.copy(); sc.collection.objects.link(proxy)
rm = proxy.modifiers.new("vox", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = cfg.get("voxel", 0.012) * H
bpy.context.view_layer.objects.active = proxy
bpy.ops.object.select_all(action="DESELECT"); proxy.select_set(True)
bpy.ops.object.modifier_apply(modifier="vox")
dec = proxy.modifiers.new("dec", "DECIMATE"); dec.ratio = min(1.0, 60000 / max(1, len(proxy.data.polygons)))
bpy.ops.object.modifier_apply(modifier="dec")
bpy.ops.object.select_all(action="DESELECT")
proxy.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
groups_ok = sum(1 for g in proxy.vertex_groups)
print("PROXY verts", len(proxy.data.vertices), "groups", groups_ok)

bpy.ops.object.select_all(action="DESELECT")
body.select_set(True); bpy.context.view_layer.objects.active = body
for b in arm_d.bones: body.vertex_groups.new(name=b.name)
dt = body.modifiers.new("dt", "DATA_TRANSFER")
dt.object = proxy; dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}
dt.vert_mapping = "POLYINTERP_NEAREST"
dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
bpy.ops.object.datalayout_transfer(modifier="dt")
bpy.ops.object.modifier_apply(modifier="dt")
# 관절 경계를 부드럽게: 가중치가 칼같이 끊기면 접힐 때 주름이 꺾인다
if cfg.get("smooth_w", 3):
    body.vertex_groups.active_index = 0
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=cfg.get("smooth_w", 3))
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.data.objects.remove(proxy)

# --- 조각 단위 보정 ---
# AI 메시는 작은 조각(장갑판, 공구, 무기)이 수백 개다. 조각 하나가 두 뼈 사이에 걸쳐
# 정점마다 가중치가 다르면 늘어나 찢어진다. 작은 조각은 조각 평균 가중치로 통일한다.
import bmesh
bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
seen = np.zeros(len(bm.verts), bool); islands = []
for v in bm.verts:
    if seen[v.index]: continue
    st = [v]; comp = []; seen[v.index] = True
    while st:
        x = st.pop(); comp.append(x.index)
        for e in x.link_edges:
            y = e.other_vert(x)
            if not seen[y.index]: seen[y.index] = True; st.append(y)
    islands.append(comp)
bm.free()
gnames = [g.name for g in body.vertex_groups]
Wt = np.zeros((len(body.data.vertices), len(gnames)))
for v in body.data.vertices:
    for g in v.groups: Wt[v.index, g.group] = g.weight
Vc = np.array([v.co[:] for v in body.data.vertices])
nrig = 0
limit = cfg.get("rigid_frac", 0.03) * len(Vc)
boxes = cfg.get("rigid_boxes", [])
for comp in islands:
    c = Vc[comp].mean(0) / H
    hit = None
    for bx in boxes:
        if all(bx["min"][i] <= c[i] <= bx["max"][i] for i in range(3)): hit = bx; break
    if hit:
        Wt[comp] = 0; Wt[comp, gnames.index(hit["bone"])] = 1.0; nrig += 1
    elif len(comp) < limit:
        if cfg.get("rigid_mode") == "argmax":
            # 강화복: 조각을 가장 센 뼈 하나에만 붙인다. 이웃 조각끼리 같이 움직여 판 안에 금이 가지 않는다.
            bi = int(Wt[comp].sum(0).argmax()); Wt[comp] = 0; Wt[comp, bi] = 1.0
        else:
            Wt[comp] = Wt[comp].mean(0)
        nrig += 1
    else:
        # 큰 한 장 메시(리토폴로지 뒤)는 조각이 없으므로 상자 안 정점을 직접 묶는다(무기 등)
        P = Vc[comp] / H
        for bx in boxes:
            m = np.all((P >= np.array(bx["min"])) & (P <= np.array(bx["max"])), axis=1)
            ids = np.array(comp)[m]
            Wt[ids] = 0; Wt[ids, gnames.index(bx["bone"])] = 1.0
# 정점당 4개로 자르고 정규화
for i in range(len(Wt)):
    row = Wt[i]; idx = np.argsort(row)[::-1]; row[idx[4:]] = 0
    sm = row.sum(); Wt[i] = row / sm if sm > 0 else row
for gi, gname in enumerate(gnames):
    g = body.vertex_groups[gname]
    g.remove(list(range(len(Wt))))
    nz = np.nonzero(Wt[:, gi] > 1e-4)[0]
    for i in nz: g.add([int(i)], float(Wt[i, gi]), "REPLACE")
print("ISLANDS", len(islands), "rigidified", nrig)

# --- 장갑판 방식(설정 "plates") ---
# 강화복은 고무처럼 휘면 안 된다. 텍스처 색으로 도장된 장갑판과 검은·회색 관절 기계부를 가른 뒤,
# 장갑판은 판 하나를 뼈 하나에 단단히 붙이고(겹치며 미끄러진다), 휘는 것은 관절 기계부만 맡긴다.
# 관절부 가중치는 둘레 장갑판 값을 경계로 고르게 이어 준다(조화 보간).
PL = cfg.get("plates") if "plates" in cfg else None
if PL is not None:
    me = body.data; nV = len(me.vertices)
    img = None
    for n in me.materials[0].node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and any(l.to_socket.name == "Base Color" for l in n.outputs["Color"].links):
            img = n.image
    iw, ih = img.size
    pix = np.array(img.pixels[:], dtype=np.float32).reshape(ih, iw, 4)[..., :3]
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    lv = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", lv)
    px_ = np.clip((uv[:, 0] % 1) * iw, 0, iw - 1).astype(int); py_ = np.clip((uv[:, 1] % 1) * ih, 0, ih - 1).astype(int)
    col = np.zeros((nV, 3)); cnt = np.zeros(nV)
    np.add.at(col, lv, pix[py_, px_]); np.add.at(cnt, lv, 1); col /= np.maximum(cnt, 1)[:, None]
    mxc = col.max(1); mnc = col.min(1); sat = (mxc - mnc) / np.maximum(mxc, 1e-6)
    plate = (mxc > PL.get("v_min", 0.22)) & (sat > PL.get("s_min", 0.22))
    # 이웃 목록
    ev = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ev); ev = ev.reshape(-1, 2)
    # 작은 얼룩 정리: 이웃 다수결 두 번(도장 벗겨짐 점 때문에 판이 쪼개지지 않게)
    deg = np.bincount(ev.ravel(), minlength=nV).astype(float)
    for _ in range(2):
        votes = np.zeros(nV); np.add.at(votes, ev[:, 0], plate[ev[:, 1]]); np.add.at(votes, ev[:, 1], plate[ev[:, 0]])
        plate = votes / np.maximum(deg, 1) > 0.5
    # 판 덩어리(장갑판끼리 이어진 묶음)
    parent = np.arange(nV)
    def find(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for a, b in ev[plate[ev[:, 0]] & plate[ev[:, 1]]]:
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    roots = np.array([find(i) for i in range(nV)])
    fixed = np.zeros(nV, bool); nreg = 0
    for r in np.unique(roots[plate]):
        ids = np.nonzero((roots == r) & plate)[0]
        if len(ids) < PL.get("min_verts", 25): continue
        tot = Wt[ids].sum(0); bi = int(tot.argmax())
        if tot.max() / tot.sum() > PL.get("one_bone", 0.7):
            Wt[ids] = 0; Wt[ids, bi] = 1.0
        else:
            # 관절을 가로지르는 큰 판: 정점마다 가장 센 뼈로 나눈다(판 안에 이음매가 생긴다)
            am_ = Wt[ids].argmax(1); Wt[ids] = 0; Wt[ids, am_] = 1.0
        fixed[ids] = True; nreg += 1
    # 관절 기계부: 고정된 판 값을 경계로 이웃 평균을 반복(조화 보간)
    free = ~fixed
    for _ in range(PL.get("iters", 60)):
        acc = np.zeros_like(Wt); np.add.at(acc, ev[:, 0], Wt[ev[:, 1]]); np.add.at(acc, ev[:, 1], Wt[ev[:, 0]])
        Wt[free] = acc[free] / np.maximum(deg[free], 1)[:, None]
    print("PLATES regions", nreg, "plate verts %.0f%%" % (100 * fixed.mean()))
    for i in range(len(Wt)):
        row = Wt[i]; idx = np.argsort(row)[::-1]; row[idx[4:]] = 0
        sm = row.sum(); Wt[i] = row / sm if sm > 0 else row
    for gi, gname in enumerate(gnames):
        g = body.vertex_groups[gname]; g.remove(list(range(len(Wt))))
        nz = np.nonzero(Wt[:, gi] > 1e-4)[0]
        for i in nz: g.add([int(i)], float(Wt[i, gi]), "REPLACE")

# --- 손가락 ---
# 엄지와 네 손가락을 3마디씩 심는다(Unity Humanoid 손가락 이름). AI 메시 손가락은 서로 붙어 있는
# 경우가 많아 자동 가중치 대신 손 모양을 재서 손 가중치를 손가락으로 나눠 준다.
FING = ["Thumb", "Index", "Middle", "Ring", "Little"]
SEG = ["Proximal", "Intermediate", "Distal"]
FINGER_DIR = {}
if cfg.get("fingers", True):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones
    plan = {}
    for sd, sg in (("Left", 1), ("Right", -1)):
        hw = Wt[:, gnames.index(sd + "Hand")]
        W0 = J[sd + "Hand"]; T0 = J[sd + "HandTip"]
        d = (T0 - W0); l = d.length; d = d.normalized()
        ids = np.nonzero(hw > 0.3)[0]
        if len(ids) < 30: print("FINGERS skip", sd); continue
        P = Vc[ids]; rel = P - np.array(W0[:]); s = rel @ np.array(d[:])
        # 손바닥이 몸쪽(-sg X)을 본다. 앞(-Y)이 엄지·검지 쪽이다.
        knuck = 0.45 * l
        far = ids[s > knuck]; Pf = Vc[far]
        y0, y1 = np.percentile(Pf[:, 1], 4), np.percentile(Pf[:, 1], 96)
        xc = float(np.median(Pf[:, 0]))
        lines = {}
        for k, nm in enumerate(FING[1:]):
            yk = y0 + (k + 0.5) / 4 * (y1 - y0)
            base = W0 + d * knuck; base = Vector((xc, yk, base.z))
            lines[nm] = [base + d * (l * f) for f in (0.0, 0.22, 0.40, 0.55)]
        tb = W0 + d * (0.18 * l); tb = Vector((xc - sg * 0.01 * H, y0 - 0.1 * (y1 - y0), tb.z))
        tdir = (d * 0.6 + Vector((0, -1, 0)) * 0.8).normalized()
        lines["Thumb"] = [tb + tdir * (l * f) for f in (0.0, 0.2, 0.36, 0.5)]
        for nm, pts in lines.items():
            par = sd + "Hand"
            for si, sname in enumerate(SEG):
                bn = sd + nm + sname
                b = eb.new(bn); b.head = pts[si]; b.tail = pts[si + 1]; b.parent = eb[par]
                b.use_connect = si > 0; b.align_roll(Vector((-sg, 0, 0)))
                par = bn
            FINGER_DIR[sd + nm] = (pts[3] - pts[0]).normalized()
        plan[sd] = (ids, lines, d, l, W0)
    bpy.ops.object.mode_set(mode="OBJECT")
    # 가중치: 손 가중치를 손가락 마디로 나눈다
    for sd, (ids, lines, d, l, W0) in plan.items():
        hi_ = gnames.index(sd + "Hand")
        names = list(lines.keys())
        P = Vc[ids]
        # 각 정점에서 손가락 선분까지 거리
        dist = []; segi = []; along = []
        for nm in names:
            pts = [np.array(p[:]) for p in lines[nm]]
            best = np.full(len(P), 1e9); bs = np.zeros(len(P), int); ba = np.zeros(len(P))
            for si in range(3):
                a_, b_ = pts[si], pts[si + 1]; ab = b_ - a_
                t = np.clip(((P - a_) @ ab) / (ab @ ab), 0, 1)
                dd = np.linalg.norm(P - (a_ + t[:, None] * ab), axis=1)
                m = dd < best; best[m] = dd[m]; bs[m] = si; ba[m] = t[m]
            # 첫 마디 시작 전(손바닥 쪽)은 거리를 늘려 손에 남긴다
            dist.append(best); segi.append(bs); along.append(ba)
        dist = np.array(dist); segi = np.array(segi); along = np.array(along)
        s = (P - np.array(W0[:])) @ np.array(d[:])
        sigma = 0.035 * l + 0.004 * H
        aff = np.exp(-(dist / sigma) ** 2)            # 손가락별 친화도
        aff_sum = aff.sum(0) + 1e-9
        # 손가락이 될 정도: 손가락 뿌리 근처에서 0→1
        gate_f = np.clip((s - 0.38 * l) / (0.12 * l), 0, 1)
        gate_t = np.clip((np.min(dist[names.index("Thumb")][None], axis=0) < 0.09 * l) * 1.0, 0, 1)
        hw = Wt[ids, hi_].copy()
        newcols = {}
        for k, nm in enumerate(names):
            share = aff[k] / aff_sum
            g = gate_t if nm == "Thumb" else gate_f
            wf = hw * share * g
            for si, sname in enumerate(SEG):
                # 마디 경계에서 앞뒤 마디가 겹치게
                ws = wf * (segi[k] == si)
                newcols[sd + nm + sname] = newcols.get(sd + nm + sname, 0) + ws
        tot = sum(newcols.values())
        Wt[ids, hi_] = hw - tot
        for bn, col in newcols.items():
            if bn not in gnames:
                body.vertex_groups.new(name=bn); gnames.append(bn)
                Wt = np.concatenate([Wt, np.zeros((len(Wt), 1))], 1)
            Wt[ids, gnames.index(bn)] = col
        print("FINGERS", sd, "verts", int((tot > 0.05).sum()))
    # 다시 4개 제한·정규화하고 그룹에 쓴다
    for i in range(len(Wt)):
        row = Wt[i]; idx = np.argsort(row)[::-1]; row[idx[4:]] = 0
        sm = row.sum(); Wt[i] = row / sm if sm > 0 else row
    for gi, gname in enumerate(gnames):
        g = body.vertex_groups[gname]
        g.remove(list(range(len(Wt))))
        nz = np.nonzero(Wt[:, gi] > 1e-4)[0]
        for i in nz: g.add([int(i)], float(Wt[i, gi]), "REPLACE")
# 가중치가 빠진 정점은 가장 가까운 정점의 가중치를 빌린다(안 그러면 제자리에 남아 늘어난다)
from mathutils.kdtree import KDTree
vs = body.data.vertices
okv = [v.index for v in vs if any(g.weight > 1e-4 for g in v.groups)]
okset = set(okv); bad = [v.index for v in vs if v.index not in okset]
if bad:
    kd = KDTree(len(okv))
    for i in okv: kd.insert(vs[i].co, i)
    kd.balance()
    for i in bad:
        _, j, _ = kd.find(vs[i].co)
        for g in vs[j].groups: body.vertex_groups[g.group].add([i], g.weight, "REPLACE")
    print("FILLED", len(bad))
am = body.modifiers.new("Armature", "ARMATURE"); am.object = rig
body.parent = rig
# 무게가 하나도 없는 정점 수(0이면 좋다)
unw = sum(1 for v in body.data.vertices if not any(g.weight > 1e-4 for g in v.groups))
print("UNWEIGHTED", unw, "of", len(body.data.vertices))

# --- 강화복 방식(설정 "under"): 단단한 장갑판 + 검은 기계식 속 슈트 ---
# 겉 메시(원래 AI 조각)는 조각마다 단단하게 움직여 판끼리 겹치고 미끄러진다.
# 판 사이가 벌어지면 빈 구멍 대신 안쪽으로 줄인 한 장짜리 속 슈트가 보인다.
under = None
if cfg.get("under"):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=cfg["under"])
    new = [o for o in bpy.data.objects if o not in before]
    under = [o for o in new if o.type == "MESH"][0]
    umw = under.matrix_world.copy(); under.parent = None; under.matrix_world = umw
    for o in new:
        if o is not under: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT"); under.select_set(True); bpy.context.view_layer.objects.active = under
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.object.mode_set(mode="OBJECT")
    under.name = "UnderSuit"
    U0 = np.array([v.co[:] for v in under.data.vertices])
    U0 = (U0 - CENTER) * SCALE   # 겉 메시와 같은 변환
    Nrm = np.array([v.normal[:] for v in under.data.vertices])
    U0 = U0 - Nrm * cfg.get("shrink", 0.004) * H
    under.data.vertices.foreach_set("co", U0.ravel()); under.data.update()
    # 가중치: 겉 메시의 최종 가중치를 가까운 면에서 받아 여러 번 부드럽게(손가락 포함)
    for g in body.vertex_groups: under.vertex_groups.new(name=g.name)
    dt = under.modifiers.new("dt", "DATA_TRANSFER"); dt.object = body; dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier="dt")
    under.vertex_groups.active_index = 0
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=cfg.get("under_smooth", 8))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    # 색: 어둡고 채도 낮은 건메탈로(장갑 도장이 아니라 관절 기계처럼 보이게)
    mat = under.data.materials[0]; mat.name = "UnderSuit"
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.outputs["Color"].links and \
           any(l.to_socket.name == "Base Color" for l in n.outputs["Color"].links):
            im = n.image; px = np.array(im.pixels[:]).reshape(-1, 4)
            gray = px[:, :3].mean(1, keepdims=True)
            px[:, :3] = (gray * 0.7 + px[:, :3] * 0.3) * cfg.get("under_dark", 0.32)
            dark = bpy.data.images.new("under_base", im.size[0], im.size[1]); dark.pixels = px.ravel().tolist()
            dark.file_format = "JPEG"; dark.pack(); n.image = dark
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for k, val in (("Metallic", cfg.get("under_metal", 0.6)), ("Roughness", cfg.get("under_rough", 0.55))):
        s_ = bsdf.inputs[k]
        for l in list(s_.links): mat.node_tree.links.remove(l)
        s_.default_value = val
    am2 = under.modifiers.new("Armature", "ARMATURE"); am2.object = rig; under.parent = rig
    print("UNDER", len(under.data.vertices), "verts")

# --- 유압 피스톤(설정 "pistons") ---
# 겉모습용 장치. 무릎·팔꿈치 바깥에 실린더(윗마디에 붙음)와 막대(아랫마디에 붙음)를 달고,
# 매 프레임 서로를 겨누게 해서 관절이 접히면 막대가 실린더 안으로 미끄러져 들어간다.
PISTONS = []
if cfg.get("pistons"):
    import bmesh as _bm
    def surf(bone_a, bone_b, frac, side_vec, push):
        """뼈 선분 위 frac 지점에서 side_vec 방향으로 가장 바깥 표면점(+push)."""
        a = J[bone_a]; b = J[bone_b]; p = a + (b - a) * frac
        d = (b - a).normalized(); sv = Vector(side_vec).normalized()
        rel = Vc - np.array(p[:]); along = rel @ np.array(d[:])
        perp = rel - along[:, None] * np.array(d[:])
        near = (np.abs(along) < 0.03 * H) & (np.linalg.norm(perp, axis=1) < 0.12 * H)
        near &= Wt[:, gnames.index(bone_a)] > 0.4   # 그 마디에 붙은 표면만(옆에 늘어진 손 등 제외)
        if not near.any(): return p + sv * 0.06 * H
        out = (perp[near] @ np.array(sv[:])).max()
        return p + sv * (out + push * H)
    specs = []
    for sd, sg in (("Left", 1), ("Right", -1)):
        # 무릎: 허벅지 바깥 → 정강이 바깥
        A = surf(sd + "UpperLeg", sd + "LowerLeg", 0.45, (sg, 0, 0), 0.008)
        B = surf(sd + "LowerLeg", sd + "Foot", 0.35, (sg, 0, 0), 0.008)
        specs.append((sd + "KneePiston", sd + "UpperLeg", sd + "LowerLeg", A, B))
        # 팔꿈치: 위팔 뒤 → 아래팔 뒤
        A = surf(sd + "UpperArm", sd + "LowerArm", 0.45, (0, 1, 0), 0.006)
        B = surf(sd + "LowerArm", sd + "Hand", 0.35, (0, 1, 0), 0.006)
        specs.append((sd + "ElbowPiston", sd + "UpperArm", sd + "LowerArm", A, B))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones
    for nm, pa, pb_, A, B in specs:
        L0 = (B - A).length; d = (B - A).normalized()
        c = eb.new(nm + "Cyl"); c.head = A; c.tail = A + d * 0.62 * L0; c.parent = eb[pa]
        r = eb.new(nm + "Rod"); r.head = B; r.tail = B - d * 0.62 * L0; r.parent = eb[pb_]
        for x in (c, r): x.align_roll(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, -1, 0)))
    bpy.ops.object.mode_set(mode="OBJECT")
    # 모양: 굵은 실린더 + 가는 크롬 막대, 끝에 고리
    pm = bpy.data.meshes.new("Pistons"); pist = bpy.data.objects.new("Pistons", pm); sc.collection.objects.link(pist)
    bmx = _bm.new()
    m_cyl = bpy.data.materials.new("PistonBody"); m_cyl.use_nodes = True
    bs = m_cyl.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = (0.05, 0.05, 0.048, 1)
    bs.inputs["Metallic"].default_value = 0.8; bs.inputs["Roughness"].default_value = 0.5
    m_rod = bpy.data.materials.new("PistonRod"); m_rod.use_nodes = True
    br = m_rod.node_tree.nodes["Principled BSDF"]; br.inputs["Base Color"].default_value = (0.75, 0.74, 0.7, 1)
    br.inputs["Metallic"].default_value = 1.0; br.inputs["Roughness"].default_value = 0.18
    pm.materials.append(m_cyl); pm.materials.append(m_rod)
    vgroups = []
    def tube(p0, p1, rad, mat_i, group):
        d = (p1 - p0); ln = d.length; q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        res = _bm.ops.create_cone(bmx, cap_ends=True, segments=12, radius1=rad, radius2=rad, depth=ln,
                                  matrix=Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4())
        for v in res["verts"]: vgroups.append((v, group))
        for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mat_i
    for nm, pa, pb_, A, B in specs:
        L0 = (B - A).length; d = (B - A).normalized(); rc = 0.011 * H
        tube(A - d * 0.02 * H, A + d * 0.62 * L0, rc, 0, nm + "Cyl")              # 실린더
        tube(A - d * 0.035 * H, A + d * 0.005 * H, rc * 1.35, 0, nm + "Cyl")       # 뒤쪽 고리
        tube(B - d * 0.62 * L0, B + d * 0.02 * H, rc * 0.55, 1, nm + "Rod")         # 막대
        tube(B - d * 0.004 * H, B + d * 0.03 * H, rc * 1.2, 0, nm + "Rod")         # 막대 끝 고리
    bmx.verts.index_update(); bmx.to_mesh(pm)
    for f in pm.polygons: f.use_smooth = True
    gidx = {}
    for v, gname in vgroups:
        if gname not in gidx: gidx[gname] = pist.vertex_groups.new(name=gname)
        gidx[gname].add([v.index], 1.0, "REPLACE")
    bmx.free()
    pa_ = pist.modifiers.new("Armature", "ARMATURE"); pa_.object = rig; pist.parent = rig
    PISTONS = [(nm + "Cyl", nm + "Rod") for nm, *_ in specs]
    print("PISTONS", len(PISTONS))

def aim_pistons():
    if not PISTONS: return
    bpy.context.view_layer.update()
    for cyl, rod in PISTONS:
        for me_, other in ((cyl, rod), (rod, cyl)):
            pb = rig.pose.bones[me_]; bpy.context.view_layer.update()
            h = pb.head.copy(); t = rig.pose.bones[other].head.copy()
            y = (t - h).normalized(); x0 = pb.matrix.to_3x3().col[0]
            x = (x0 - y * x0.dot(y)).normalized(); z = x.cross(y)
            M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = h
            pb.matrix = M

# --- 애니메이션 ---
rig.animation_data_create()
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
REST = {b.name: b.matrix_local.to_quaternion() for b in arm_d.bones}
def wq(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))
def setrot(name, q_world):
    R = REST[name]
    rig.pose.bones[name].rotation_quaternion = R.inverted() @ q_world @ R
def key_all(f):
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=f)
    rig.pose.bones["Hips"].keyframe_insert("location", frame=f)
def reset():
    for pb in rig.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
def hips_up(dz):
    # Hips 로컬 Y가 위(+Z)를 향하므로 로컬 Y 이동 = 위아래
    rig.pose.bones["Hips"].location = (0, dz, 0)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# A자 자세 팔을 조금 내려 자연스럽게
arm_down = cfg.get("arm_down", 12)
def arms_base(swing_l=0.0, swing_r=0.0, elbow_l=12.0, elbow_r=12.0):
    setrot("LeftUpperArm", wq(X, -swing_l) @ wq(Y, arm_down))
    setrot("RightUpperArm", wq(X, -swing_r) @ wq(Y, -arm_down))
    setrot("LeftLowerArm", wq(X, -elbow_l))
    setrot("RightLowerArm", wq(X, -elbow_r))

def fingers(sd, curl, thumb=None):
    """손가락 오므리기(도). 각 마디가 손바닥 쪽으로 같은 각만큼 더 굽는다."""
    sg = 1 if sd == "Left" else -1
    for nm in FING:
        key = sd + nm
        if key not in FINGER_DIR: continue
        fd = FINGER_DIR[key]
        ax = fd.cross(Vector((-sg, 0, 0)) if nm != "Thumb" else Vector((0, 1, 0)))
        if ax.length < 1e-6: continue
        ang = curl if nm != "Thumb" else (thumb if thumb is not None else curl * 0.6)
        for i, sname in enumerate(SEG):
            setrot(key + sname, Quaternion(ax.normalized(), math.radians(ang * (1.0, 1.1, 0.8)[i])))

def hips_move(world):
    """엉덩이를 세계 좌표 방향으로 옮긴다."""
    R = REST["Hips"].to_matrix()
    rig.pose.bones["Hips"].location = R.inverted() @ Vector(world)

def make(name, frames, fn):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    for f in range(0, frames + 1, cfg.get("key_step", 2)):
        reset(); fn(f / frames); aim_pistons(); key_all(f + 1)
    for fc in getattr(act, "fcurves", []):
        for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
    return act

def idle(t):
    b = math.sin(t * 2 * math.pi)
    setrot("Chest", wq(X, -1.5 * b)); setrot("Spine", wq(X, -0.8 * b))
    setrot("Head", wq(Z, 3 * math.sin(t * 2 * math.pi + 1)) @ wq(X, 1.0 * b))
    arms_base(2 * b, 2 * b, 14 + 2 * b, 14 + 2 * b)
    hips_up(-0.004 * H * (b + 1) / 2)
    fingers("Left", 18 + 4 * b); fingers("Right", 18 + 4 * b)

def walk(t):
    p = t * 2 * math.pi
    sw = 24 * math.sin(p)
    setrot("LeftUpperLeg", wq(X, -sw)); setrot("RightUpperLeg", wq(X, sw))
    kl = 8 + 40 * max(0, math.sin(p - 1.9)); kr = 8 + 40 * max(0, math.sin(p + math.pi - 1.9))
    setrot("LeftLowerLeg", wq(X, kl)); setrot("RightLowerLeg", wq(X, kr))
    setrot("LeftFoot", wq(X, -0.5 * kl + 0.4 * sw)); setrot("RightFoot", wq(X, -0.5 * kr - 0.4 * sw))
    arms_base(-16 * math.sin(p), 16 * math.sin(p), 18 + 10 * max(0, -math.sin(p)), 18 + 10 * max(0, math.sin(p)))
    setrot("Chest", wq(Z, 5 * math.sin(p)) @ wq(X, -3))
    setrot("Hips", wq(Z, -4 * math.sin(p)))
    hips_up(0.015 * H * (math.cos(2 * p) - 1) / 2)
    fingers("Left", 22); fingers("Right", 22)

def attack(t):
    # 0~0.35 뒤로 젖힘, 0.35~0.55 내려치기/찌르기, 0.55~1 복귀
    def ease(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
    wind = ease(0.0, 0.35, t) * (1 - ease(0.35, 0.5, t))
    hit = ease(0.35, 0.5, t) * (1 - ease(0.6, 1.0, t))
    style = cfg.get("attack", "punch")
    if style == "swing":
        setrot("RightUpperArm", wq(X, -(-70 * wind + 50 * hit + 10)) @ wq(Y, -arm_down))
        setrot("RightLowerArm", wq(X, -(40 * wind + 10)))
        setrot("Chest", wq(Z, -25 * wind + 30 * hit) @ wq(X, -10 * hit))
    else:
        setrot("RightUpperArm", wq(X, -(-25 * wind + 80 * hit + 10)) @ wq(Y, -arm_down * (1 - hit)))
        setrot("RightLowerArm", wq(X, -(100 * wind + 10 * (1 - hit) + 5)))
        setrot("Chest", wq(Z, 20 * wind - 25 * hit))
    setrot("LeftUpperArm", wq(X, -(20 * wind + 10)) @ wq(Y, arm_down))
    setrot("LeftLowerArm", wq(X, -50))
    setrot("LeftUpperLeg", wq(X, -15 * (wind + hit))); setrot("LeftLowerLeg", wq(X, 15 * (wind + hit)))
    setrot("RightUpperLeg", wq(X, 10 * hit)); setrot("RightLowerLeg", wq(X, 10 * (wind + hit)))
    hips_up(-0.02 * H * (wind + hit))
    # 주먹 쥐기(무기를 든 경우 쥔 채 유지)
    fingers("Right", 85 if style == "punch" else 70, 40)
    fingers("Left", 25 + 40 * wind)

def ease(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

def run(t):
    p = t * 2 * math.pi
    sw = 42 * math.sin(p)
    setrot("LeftUpperLeg", wq(X, -sw - 8)); setrot("RightUpperLeg", wq(X, sw - 8))
    kl = 15 + 85 * max(0, math.sin(p - 1.6)); kr = 15 + 85 * max(0, math.sin(p + math.pi - 1.6))
    setrot("LeftLowerLeg", wq(X, kl)); setrot("RightLowerLeg", wq(X, kr))
    setrot("LeftFoot", wq(X, -0.4 * kl + 0.3 * sw)); setrot("RightFoot", wq(X, -0.4 * kr - 0.3 * sw))
    arms_base(-38 * math.sin(p), 38 * math.sin(p), 75 + 15 * math.sin(p), 75 - 15 * math.sin(p))
    setrot("Spine", wq(X, -10)); setrot("Chest", wq(Z, 9 * math.sin(p)) @ wq(X, -4))
    setrot("Hips", wq(Z, -7 * math.sin(p)))
    setrot("Head", wq(X, 8))
    hips_up(0.035 * H * (abs(math.cos(p)) - 0.8))
    fingers("Left", 55); fingers("Right", 55)

def hit(t):
    # 가슴에 맞고 뒤로 휘청였다가 돌아온다
    k = ease(0.0, 0.12, t) * (1 - ease(0.25, 1.0, t))
    setrot("Spine", wq(X, 12 * k)); setrot("Chest", wq(X, 14 * k) @ wq(Z, 10 * k))
    setrot("Head", wq(X, 18 * k) @ wq(Z, -8 * k))
    arms_base(-25 * k, -35 * k, 30 + 30 * k, 30 + 45 * k)
    setrot("LeftUpperLeg", wq(X, -10 * k)); setrot("LeftLowerLeg", wq(X, 20 * k))
    setrot("RightUpperLeg", wq(X, 12 * k)); setrot("RightLowerLeg", wq(X, 8 * k))
    hips_move((0, 0.06 * H * k, -0.015 * H * k))
    fingers("Left", 20 + 30 * k); fingers("Right", 20 + 30 * k)

def death(t):
    # 무릎이 꺾이며 뒤로 쓰러져 눕는다
    a = ease(0.0, 0.35, t); b = ease(0.25, 0.75, t); c = ease(0.7, 0.85, t) * (1 - ease(0.85, 1.0, t))
    setrot("Hips", wq(X, -84 * b))
    hips_move((0, 0.22 * H * b, -(0.12 * a + 0.30 * b) * H + 0.01 * H * c))
    setrot("LeftUpperLeg", wq(X, -30 * a + 22 * b)); setrot("RightUpperLeg", wq(X, -15 * a + 10 * b) @ wq(Y, -8 * b))
    setrot("LeftLowerLeg", wq(X, 70 * a - 45 * b)); setrot("RightLowerLeg", wq(X, 50 * a - 30 * b))
    setrot("Spine", wq(X, 8 * a - 6 * b)); setrot("Chest", wq(X, 10 * a - 8 * b) @ wq(Z, 10 * b))
    setrot("Head", wq(X, 25 * a - 10 * b) @ wq(Z, 25 * b))
    setrot("LeftUpperArm", wq(X, -(40 * a - 30 * b)) @ wq(Y, arm_down + 45 * b))
    setrot("RightUpperArm", wq(X, -(30 * a - 20 * b)) @ wq(Y, -arm_down - 55 * b))
    setrot("LeftLowerArm", wq(X, -(30 - 15 * b))); setrot("RightLowerArm", wq(X, -(25 - 10 * b)))
    fingers("Left", 30 - 20 * b); fingers("Right", 30 - 20 * b)

acts = [make("Idle", 60, idle), make("Walk", 32, walk), make("Run", 20, run), make("Attack", 30, attack),
        make("Hit", 24, hit), make("Death", 50, death)]
# 각 동작을 NLA 트랙으로 넣어 내보낼 때 모두 나가게 한다
rig.animation_data.action = None
for a in acts:
    tr = rig.animation_data.nla_tracks.new(); tr.name = a.name
    st = tr.strips.new(a.name, 1, a); st.name = a.name
    tr.mute = True
sc.frame_start, sc.frame_end = 1, 61

# --- 관절 확인 그림(정면, 직교) ---
if not os.environ.get("NO_PREVIEW"):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 1.1 * H
    cam.location = (0, -10, H / 2); cam.rotation_euler = (math.pi / 2, 0, 0)
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "SUN")); L.data.energy = 3; L.rotation_euler = (0.9, 0, -0.4)
    sc.collection.objects.link(L)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.3, 0.32, 1)
    sc.render.engine = "CYCLES"; sc.cycles.samples = 8; sc.cycles.device = "CPU"
    sc.render.resolution_x = sc.render.resolution_y = 512
    arm_d.pose_position = "REST"
    sc.render.filepath = out + "_joints_bg.png"; bpy.ops.render.render(write_still=True)
    with open(out + "_joints.json", "w") as f:
        json.dump({"H": H, "scale": 1.1 * H, "joints": {k: list(v) for k, v in J.items()}}, f)
    arm_d.pose_position = "POSE"

# --- 내보내기 ---
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True); rig.select_set(True)
if under: under.select_set(True)
if PISTONS: bpy.data.objects["Pistons"].select_set(True)
bpy.ops.export_scene.gltf(filepath=out + ".glb", export_format="GLB", use_selection=True,
                          export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_image_format="JPEG", export_jpeg_quality=88)
bpy.ops.export_scene.fbx(filepath=out + ".fbx", use_selection=True, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True,
                         path_mode="COPY", embed_textures=True, armature_nodetype="NULL",
                         axis_forward="-Z", axis_up="Y")
print("DONE", out)
