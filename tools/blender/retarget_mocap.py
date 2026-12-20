"""공개 모션캡처(CMU) → 우리 인간형 뼈대로 옮겨 심기(리타깃).

사용: run.py retarget_mocap.py <리깅된.glb> <모션.npz 폴더> <설정.json> <출력.glb>

- 입력 GLB: rig_humanoid.py로 만든 뼈대(+손가락·피스톤)와 메시. 기존 동작은 지우고 새로 굽는다.
- 모션 npz: CMU 뼈대 GLB를 30fps 관절 위치/회전으로 뽑은 것(tools 밖 임시 데이터, 저장소에 넣지 않는다).
- 방식
  1) 원본 T자 자세를 우리 뼈대의 쉬는 자세(A자) 방향에 맞춘 "맞춤 자세 P0"를 계산한다.
  2) 매 프레임 원본 뼈의 세계 회전 변화량 D = S(t)·S(P0)⁻¹ 를 우리 뼈 쉬는 회전에 곱한다(비틀림 보존).
  3) 엉덩이 이동은 다리 길이 비율로 줄이고, 바닥 높이를 맞춘다.
  4) 발: 원본 발목 위치(비율 보정)를 목표로 두 마디 IK를 풀고, 땅에 닿은 구간은 발을 한 점에 고정한다.
  5) 반복 동작은 가장 비슷한 두 프레임을 찾아 한 주기만 쓰고, 끝과 처음의 차이를 주기 전체에 고르게 나눠 이음매를 없앤다.
  6) 손가락은 원본에 없으므로 동작별 쥠 정도를 설정에서 받아 절차적으로 굽힌다. 피스톤은 매 프레임 다시 겨눈다.
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector, Quaternion, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
src_glb, npz_dir, cfg_path, out = argv[:4]
cfg = json.load(open(cfg_path))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=src_glb)
rig = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
arm_d = rig.data
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
if rig.animation_data:
    for t in list(rig.animation_data.nla_tracks): rig.animation_data.nla_tracks.remove(t)
else:
    rig.animation_data_create()
rig.animation_data.action = None
MW = rig.matrix_world.copy(); MWi = MW.inverted()
for pb in rig.pose.bones:
    pb.rotation_mode = "QUATERNION"; pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()

BONES = [b.name for b in arm_d.bones]
BI = {n: i for i, n in enumerate(BONES)}
PAR = [BI[b.parent.name] if b.parent else -1 for b in arm_d.bones]
REST = [b.matrix_local.copy() for b in arm_d.bones]          # 뼈대 공간
RESTR = [m.to_quaternion() for m in REST]
HEAD = [m.translation.copy() for m in REST]
TAIL = [b.tail_local.copy() for b in arm_d.bones]
CHILDREN = {i: [j for j in range(len(BONES)) if PAR[j] == i] for i in range(len(BONES))}
ORDER = []
def _walk(i):
    ORDER.append(i)
    for c in CHILDREN[i]: _walk(c)
for i in range(len(BONES)):
    if PAR[i] < 0: _walk(i)
H = max(h.z for h in HEAD) - min(0.0, min(h.z for h in HEAD))
print("TARGET bones", len(BONES), "H~", round(H, 3))

# 우리 뼈 ← CMU 뼈, (원본 방향 끝 관절, 우리 방향 끝 관절 또는 None=뼈 꼬리)
MAP = {
    "Hips": ("root", "thorax", "Chest"),
    "Spine": ("upperback", "thorax", "Chest"),
    "Chest": ("thorax", "lowerneck", "Neck"),
    "Neck": ("upperneck", "head", "Head"),
    "Head": ("head", "head_end", None),
}
for sd, s in (("Left", "l"), ("Right", "r")):
    MAP.update({
        sd + "UpperLeg": (s + "femur", s + "tibia", sd + "LowerLeg"),
        sd + "LowerLeg": (s + "tibia", s + "foot", sd + "Foot"),
        sd + "Foot": (s + "foot", s + "toes", sd + "Toes"),
        sd + "Toes": (s + "toes", s + "toes_end", None),
        sd + "Shoulder": (s + "clavicle", s + "humerus", sd + "UpperArm"),
        sd + "UpperArm": (s + "humerus", s + "radius", sd + "LowerArm"),
        sd + "LowerArm": (s + "radius", s + "wrist", sd + "Hand"),
        sd + "Hand": (s + "hand", s + "fingers_end", sd + "MiddleProximal"),
    })
MAP = {k: (v[0], v[1], v[2] if (v[2] is None or v[2] in BI) else None) for k, v in MAP.items() if k in BI}
print("MW", [round(x, 3) for r in MW for x in r])

def q_of(M3):
    return Matrix(M3.tolist()).to_quaternion()

def qarr(R):
    """(n,J,3,3) → (n,J,4) 부호를 이어 붙인 사원수"""
    n, J = R.shape[:2]; Q = np.zeros((n, J, 4))
    for i in range(n):
        for j in range(J):
            q = q_of(R[i, j]); Q[i, j] = (q.w, q.x, q.y, q.z)
            if i and np.dot(Q[i, j], Q[i - 1, j]) < 0: Q[i, j] *= -1
    return Q

def slerp_np(a, b, t):
    qa = Quaternion(a); qb = Quaternion(b)
    if qa.dot(qb) < 0: qb.negate()
    q = qa.slerp(qb, t); return np.array((q.w, q.x, q.y, q.z))

# --- 목표 뼈대 치수 ---
def tdir(tb):
    _, _, tc = MAP[tb]
    tip = HEAD[BI[tc]] if tc else TAIL[BI[tb]]
    return (tip - HEAD[BI[tb]]).normalized()
legL = {sd: (HEAD[BI[sd + "LowerLeg"]] - HEAD[BI[sd + "UpperLeg"]]).length for sd in ("Left", "Right")}
shinL = {sd: (HEAD[BI[sd + "Foot"]] - HEAD[BI[sd + "LowerLeg"]]).length for sd in ("Left", "Right")}
T_leg = (HEAD[BI["LeftUpperLeg"]].z - HEAD[BI["LeftFoot"]].z)
T_ankle = HEAD[BI["LeftFoot"]].z
MID_UL = (HEAD[BI["LeftUpperLeg"]] + HEAD[BI["RightUpperLeg"]]) / 2

# --- 손가락 ---
FING = ["Thumb", "Index", "Middle", "Ring", "Little"]; SEG = ["Proximal", "Intermediate", "Distal"]
FDIR = {}
for sd in ("Left", "Right"):
    for nm in FING:
        a, b = sd + nm + "Proximal", sd + nm + "Distal"
        if a in BI and b in BI: FDIR[sd + nm] = (TAIL[BI[b]] - HEAD[BI[a]]).normalized()
def finger_basis(sd, curl, thumb=None):
    sg = 1 if sd == "Left" else -1; outq = {}
    for nm in FING:
        key = sd + nm
        if key not in FDIR: continue
        ax = FDIR[key].cross(Vector((-sg, 0, 0)) if nm != "Thumb" else Vector((0, 1, 0)))
        if ax.length < 1e-6: continue
        ang = curl if nm != "Thumb" else (thumb if thumb is not None else curl * 0.6)
        for i, s in enumerate(SEG):
            bn = key + s; R = RESTR[BI[bn]]
            outq[bn] = R.inverted() @ Quaternion(ax.normalized(), math.radians(ang * (1.0, 1.1, 0.8)[i])) @ R
    return outq

PISTONS = [(n, n[:-3] + "Rod") for n in BONES if n.endswith("PistonCyl") and n[:-3] + "Rod" in BI]

# --- 원본 읽기 ---
_cache = {}
def load(name):
    if name in _cache: return _cache[name]
    d = np.load(os.path.join(npz_dir, name + ".npz"), allow_pickle=False)
    names = [str(x) for x in d["names"]]
    D = {"P": d["P"], "Q": qarr(d["R"]), "restP": d["restP"], "restR": d["restR"], "names": names,
         "I": {n: i for i, n in enumerate(names)}}
    _cache[name] = D; return D

def sample(D, x):
    """소수 프레임 x에서 위치(선형)·회전(구면) 보간"""
    n = len(D["P"]); x = min(max(x, 0), n - 1); i = int(math.floor(x)); f = x - i; j = min(i + 1, n - 1)
    P = D["P"][i] * (1 - f) + D["P"][j] * f
    Q = np.array([slerp_np(D["Q"][i, k], D["Q"][j, k], f) for k in range(D["Q"].shape[1])]) if f > 1e-6 else D["Q"][i].copy()
    return P, Q

# 몸통·쇄골·발은 방향을 맞추지 않고 "쉬는 자세 대비 회전"만 옮긴다.
# (CMU 쇄골은 위로 비스듬하고 발·척추 기울기도 모델마다 달라서, 방향을 맞추면 어깨가 움츠러들고 허리가 굽는다)
RELATIVE = {"Hips", "Spine", "Chest", "Neck", "Head", "LeftShoulder", "RightShoulder",
            "LeftFoot", "RightFoot", "LeftToes", "RightToes"}

def p0_swings(D):
    """원본 T자 → 우리 쉬는 자세 방향 맞춤. 뼈별 누적 회전(세계)."""
    I = D["I"]; rp = D["restP"]; tot = {}
    for bi in ORDER:
        tb = BONES[bi]
        if tb not in MAP: continue
        if tb in RELATIVE: tot[tb] = Quaternion(); continue
        sb, sc_, _ = MAP[tb]
        p = PAR[bi]
        while p >= 0 and BONES[p] not in MAP: p = PAR[p]
        qp = tot.get(BONES[p], Quaternion()) if p >= 0 else Quaternion()
        us = Vector((rp[I[sc_]] - rp[I[sb]]).tolist())
        if us.length < 1e-6: tot[tb] = qp; continue
        us = qp @ us.normalized()
        tot[tb] = us.rotation_difference(tdir(tb)) @ qp
    return tot

def facing(P, I):
    L = Vector((P[I["lfemur"]] - P[I["rfemur"]]).tolist()); L.z = 0
    f = L.normalized().cross(Vector((0, 0, 1)))
    return f

# --- 한 동작 만들기 ---
def build(spec):
    D = load(spec["src"]); I = D["I"]
    # 샘플 시간표(원본 30fps 프레임 단위, 구간별 빠르기 조절 가능)
    if "segments" in spec:
        xs = []
        for s0, s1, nf in spec["segments"]:
            xs += [s0 + (s1 - s0) * k / nf for k in range(nf)]
        xs.append(spec["segments"][-1][1])
    else:
        s0, s1 = spec["range"]
        sp = spec.get("speed", 1.0)
        nf = max(2, int(round((s1 - s0) / sp)))
        xs = [s0 + (s1 - s0) * k / nf for k in range(nf + 1)]
    frames = [sample(D, x) for x in xs]
    n = len(frames)
    Ps = np.array([f[0] for f in frames]); Qs = np.array([f[1] for f in frames])
    # 방향: 반복 이동은 진행 방향, 나머지는 처음 몇 프레임의 몸 방향을 -Y로
    if spec.get("loop") and spec.get("travel", True):
        r_ = I["root"]; dv = Vector((Ps[-1, r_, 0] - Ps[0, r_, 0], Ps[-1, r_, 1] - Ps[0, r_, 1], 0))
        fwd = dv.normalized() if dv.length > 0.2 else facing(Ps[0], I)
    else:
        fs = sum((facing(Ps[k], I) for k in range(min(6, n))), Vector()); fs.z = 0; fwd = fs.normalized()
    yaw = Vector((fwd.x, fwd.y, 0)).normalized().rotation_difference(Vector((0, -1, 0)))
    yaw = Quaternion((0, 0, 1), yaw.to_euler().z + math.radians(spec.get("yaw", 0)))
    Ym = np.array(yaw.to_matrix())
    org = Ps[0, I["root"]].copy(); org[2] = 0
    Ps = (Ps - org) @ Ym.T
    # 높이: 바닥 = 발가락 최저의 5백분위
    toes = np.minimum(Ps[:, I["ltoes"], 2], Ps[:, I["rtoes"], 2])
    floor = float(np.percentile(toes, 5)) if spec.get("floor") is None else spec["floor"]
    src_leg = float(np.linalg.norm(D["restP"][I["lfemur"]] - D["restP"][I["ltibia"]]) +
                    np.linalg.norm(D["restP"][I["ltibia"]] - D["restP"][I["lfoot"]]))
    k = (legL["Left"] + shinL["Left"]) / src_leg
    if spec.get("loop") and spec.get("travel", True):  # Unity에서 이동 속도와 맞출 값
        dv = Ps[-1, I["root"], :2] - Ps[0, I["root"], :2]
        print("SPEED", spec["name"], "%.2f m/s" % (k * float(np.hypot(*dv)) / ((n - 1) / 30)))
    print("SCALE", spec["name"], "k", round(k, 3), "src_leg", round(src_leg, 3), "tgt_leg", round(legL["Left"] + shinL["Left"], 3))
    ank = np.minimum(Ps[:, I["lfoot"], 2], Ps[:, I["rfoot"], 2])
    a_s = float(np.percentile(ank, 5)) - floor
    c = T_ankle - k * a_s
    def mapP(p):
        q = p * k; q[..., 2] = k * (p[..., 2] - floor) + c; return q
    Pt = mapP(Ps)
    # 반복 이동은 제자리로: 엉덩이 수평 이동을 직선으로 빼 준다(앞뒤만; 좌우 흔들림은 남김)
    drift = np.zeros((n, 3))
    if spec.get("loop") and spec.get("inplace", True):
        tot = Pt[-1, I["root"]] - Pt[0, I["root"]]; tot[2] = 0
        drift = np.outer(np.linspace(0, 1, n), tot)
    elif spec.get("inplace_all"):
        drift[:, :2] = Pt[:, I["root"], :2] - Pt[0, I["root"], :2]
    swing = p0_swings(D)
    S_P0 = {tb: swing[tb] @ q_of(D["restR"][I[MAP[tb][0]]]) for tb in MAP}
    yawq = yaw
    # 고개: 클립 내내 옆을 보는 평균 치우침을 덜어 앞을 보게 한다(look_fwd 0~1)
    lf = spec.get("look_fwd", 0.8 if spec.get("loop") else 0.0); LOOK = {}
    if lf:
        for tb in ("Neck", "Head"):
            j = I[MAP[tb][0]]; ds = []
            for t in range(n):
                q = yawq @ Quaternion(Qs[t, j]) @ S_P0[tb].inverted()
                if ds and q.dot(ds[0]) < 0: q.negate()
                ds.append(q)
            m = Quaternion([sum(q[c_] for q in ds) / n for c_ in range(4)]).normalized()
            LOOK[tb] = Quaternion().slerp(m.inverted() if m.w >= 0 else (-m).inverted(), lf)
    # 발 목표(세계, 제자리 보정 전) + 접지 고정
    goals = {}
    for sd, s in (("Left", "l"), ("Right", "r")):
        G = Pt[:, I[s + "foot"]].copy()
        if spec.get("footlock", True):
            v = np.r_[0, np.linalg.norm(np.diff(G[:, :2], axis=0), axis=1) * 30]
            low = G[:, 2] < T_ankle + 0.035 * H
            cont = (v < spec.get("lock_speed", 0.35) * k) & low
            # 짧은 끊김 메우기
            idx = np.nonzero(cont)[0]
            runs = []
            for i in idx:
                if runs and i - runs[-1][1] <= 2: runs[-1][1] = i
                else: runs.append([i, i])
            G2 = G.copy(); wsum = np.zeros(n)
            for a, b in runs:
                if b - a < 2: continue
                pin = G[a:b + 1].mean(0); pin[2] = max(G[a:b + 1, 2].min(), T_ankle * 0.98)
                for i in range(max(0, a - 3), min(n, b + 4)):
                    w = 1.0 if a <= i <= b else max(0.0, 1 - (a - i if i < a else i - b) / 4)
                    if w > wsum[i]:
                        G2[i, :2] = G[i, :2] * (1 - w) + pin[:2] * w
                        G2[i, 2] = G[i, 2] * (1 - w) + pin[2] * w if a <= i <= b else G2[i, 2]
                        wsum[i] = w
            G = G2
        if spec.get("ground_clamp", True): G[:, 2] = np.maximum(G[:, 2], T_ankle * 0.96)
        goals[sd] = G - drift
    # 엉덩이: 원본 두 고관절 가운데 ↔ 우리 두 UpperLeg 머리 가운데
    root_t = (Pt[:, I["lfemur"]] + Pt[:, I["rfemur"]]) / 2 - drift
    print("HEIGHT", spec["name"], "floor", round(floor, 3), "a_s", round(a_s, 3), "c", round(c, 3), "midhip z med", round(float(np.median(root_t[:, 2])), 3),
          "tgt midUL z", round(MID_UL.z, 3), "ankle goal z med", round(float(np.median(goals["Left"][:, 2])), 3), "T_ankle", round(T_ankle, 3),
          "src midfemur-ankle", round(float(np.median((Ps[:, I["lfemur"], 2] - Ps[:, I["lfoot"], 2]))), 3))
    fing = spec.get("fingers", [20, 20])
    weight = spec.get("weight", 1.0)
    base_basis = None
    keys = []
    for t in range(n):
        Q = Qs[t]
        W = {}
        for bi in ORDER:
            tb = BONES[bi]
            if tb in MAP:
                sq = Quaternion(Q[I[MAP[tb][0]]])
                W[tb] = LOOK.get(tb, Quaternion()) @ yawq @ sq @ S_P0[tb].inverted() @ RESTR[bi]
            else:
                p = PAR[bi]
                W[tb] = (W[BONES[p]] @ RESTR[p].inverted() @ RESTR[bi]) if p >= 0 else RESTR[bi]
        # 팔 벌리기(두꺼운 몸통 관통 방지): 팔이 내려와 있을수록 더 벌린다
        ao = spec.get("arm_out", cfg.get("arm_out", 0))
        if ao:
            for sd, sg in (("Left", 1), ("Right", -1)):
                ua = BI[sd + "UpperArm"]
                d = (W[sd + "UpperArm"] @ RESTR[ua].inverted() @ tdir(sd + "UpperArm"))
                down = max(0.0, -d.z)
                fw = W["Chest"] @ RESTR[BI["Chest"]].inverted() @ Vector((0, -1, 0))
                q = Quaternion(fw.normalized(), math.radians(-sg * ao * down))
                for bn in [sd + "UpperArm"] + [BONES[j] for j in ORDER if BONES[j] != sd + "UpperArm" and is_desc(BI[BONES[j]], ua)]:
                    W[bn] = q @ W[bn]
        # 위치(FK)
        Hd = {}
        def fk():
            for bi in ORDER:
                tb = BONES[bi]; p = PAR[bi]
                if p < 0:
                    Hd[tb] = (Vector(root_t[t].tolist()) + W[tb] @ (RESTR[bi].inverted() @ (HEAD[bi] - MID_UL))) if tb == "Hips" else HEAD[bi].copy()
                else:
                    off = RESTR[p].inverted() @ (HEAD[bi] - HEAD[p])
                    Hd[tb] = Hd[BONES[p]] + W[BONES[p]] @ off
        fk()
        # 다리 IK
        if spec.get("leg_ik", True):
            for sd in ("Left", "Right"):
                ul, ll = sd + "UpperLeg", sd + "LowerLeg"
                hip = Hd[ul]; K0 = Hd[ll]; A0 = Hd[sd + "Foot"]
                G = Vector(goals[sd][t].tolist())
                l1, l2 = legL[sd], shinL[sd]
                dv = G - hip; d = dv.length
                d = min(max(d, abs(l1 - l2) + 1e-3), (l1 + l2) * 0.9995)
                ax = dv.normalized()
                pole = (K0 - hip) - ax * (K0 - hip).dot(ax)
                if pole.length < 1e-4:
                    pole = W["Hips"] @ RESTR[BI["Hips"]].inverted() @ Vector((0, -1, 0)); pole = pole - ax * pole.dot(ax)
                pole.normalize()
                ca = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d); ca = max(-1, min(1, ca))
                K = hip + ax * l1 * ca + pole * l1 * math.sqrt(1 - ca * ca)
                Gc = hip + ax * d
                s1 = (K0 - hip).normalized().rotation_difference((K - hip).normalized())
                W[ul] = s1 @ W[ul]; W[ll] = s1 @ W[ll]
                shin_old = (s1 @ (A0 - K0)).normalized()
                s2 = shin_old.rotation_difference((Gc - K).normalized())
                W[ll] = s2 @ W[ll]
            fk()
        # 뼈 기본행렬로
        basis = {}
        for bi in ORDER:
            tb = BONES[bi]; p = PAR[bi]
            Mb = W[tb].to_matrix().to_4x4(); Mb.translation = Hd[tb]
            if p < 0: B = REST[bi].inverted() @ Mb
            else:
                Mp = W[BONES[p]].to_matrix().to_4x4(); Mp.translation = Hd[BONES[p]]
                B = (REST[p].inverted() @ REST[bi]).inverted() @ (Mp.inverted() @ Mb)
            basis[tb] = B
        # 손가락
        fl = fing[0] if not isinstance(fing[0], list) else np.interp(t / max(1, n - 1), *zip(*fing[0]))
        fr = fing[1] if not isinstance(fing[1], list) else np.interp(t / max(1, n - 1), *zip(*fing[1]))
        for sd, cv in (("Left", fl), ("Right", fr)):
            for bn, q in finger_basis(sd, float(cv), spec.get("thumb")).items():
                basis[bn] = q.to_matrix().to_4x4()
        if weight < 1.0:
            if base_basis is None: base_basis = {k2: v.copy() for k2, v in basis.items()}
            for tb, B in basis.items():
                b0 = base_basis[tb]
                q = b0.to_quaternion().slerp(B.to_quaternion(), weight)
                tr = b0.translation.lerp(B.translation, weight)
                M = q.to_matrix().to_4x4(); M.translation = tr; basis[tb] = M
        keys.append(basis)
    # 반복: 끝과 처음 차이를 주기 전체에 고르게 나눈다
    if spec.get("loop"):
        last = keys[-1]; first = keys[0]
        for tb in first:
            q0 = first[tb].to_quaternion(); q1 = last[tb].to_quaternion()
            if q0.dot(q1) < 0: q1.negate()
            r = q0 @ q1.inverted()
            dt_ = first[tb].translation - last[tb].translation
            for t in range(n):
                a = t / (n - 1)
                qq = Quaternion().slerp(r, a) @ keys[t][tb].to_quaternion()
                M = qq.to_matrix().to_4x4(); M.translation = keys[t][tb].translation + dt_ * a
                keys[t][tb] = M
    return keys

def is_desc(j, a):
    p = PAR[j]
    while p >= 0:
        if p == a: return True
        p = PAR[p]
    return False

def aim_pistons():
    if not PISTONS: return
    for cyl, rod in PISTONS:
        for me_, other in ((cyl, rod), (rod, cyl)):
            bpy.context.view_layer.update()
            pb = rig.pose.bones[me_]
            h = pb.head.copy(); t = rig.pose.bones[other].head.copy()
            y = (t - h).normalized(); x0 = pb.matrix.to_3x3().col[0]
            x = (x0 - y * x0.dot(y)).normalized(); z = x.cross(y)
            M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = h
            pb.matrix = M

acts = []
for spec in cfg["clips"]:
    keys = build(spec)
    act = bpy.data.actions.new(spec["name"]); act.use_fake_user = True
    rig.animation_data.action = act
    for f, basis in enumerate(keys):
        for pb in rig.pose.bones:
            pb.matrix_basis = basis.get(pb.name, Matrix.Identity(4))
        aim_pistons()
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
        rig.pose.bones["Hips"].keyframe_insert("location", frame=f + 1)
    acts.append(act)
    print("CLIP", spec["name"], "frames", len(keys), "src", spec["src"])

rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis = Matrix.Identity(4)
for a in acts:
    tr = rig.animation_data.nla_tracks.new(); tr.name = a.name
    st = tr.strips.new(a.name, 1, a); st.name = a.name
    tr.mute = True
sc.frame_start, sc.frame_end = 1, 61
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True,
                          export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_image_format="AUTO")
print("DONE", out)
