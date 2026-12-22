"""우주인(사람형)을 만드는 공통 도구. 살·굽기·동작은 creature_kit(ck), 단단한 조각은 wear_build(W), 1인칭과 같은 팔은 hands_build(H)를 불러 쓴다.
좌표: 1 = 1m, 앞 +X, 위 +Z, 왼쪽 +Y, 원점 = 두 발 사이 땅. 쉬는 자세 = 팔을 40도 내린 A. 본보기: human_player.py

  from human_kit import *
  begin("crew_medic", OUT)                          장면을 비우고 뼈대 치수를 넣는다(Unity Humanoid 이름)
  b = suit_body(h=.0026); HI = b.mesh(); dress(HI, b)   해부에 맞춘 몸 + 두꺼운 안감(주름, 봉제선, 주름통, 장화 목). 색은 dress(cloth=, panel=)
  arms(12000)                                       arms_fp와 같은 두 팔(삼각형 합계). screen=False면 왼손목 표시창도 덮개
  with at("Chest", "UpperChest", "Chest"): ...      안에서 W.skin, W.lx, W.band, W.box… 로 만든 조각을 (자리, 뼈, 묶음)으로 붙인다. 안쪽 단위는 wear_build와 같은 1 = 10cm
      자리: Chest Back(배낭) Cloak Helmet Belt Hip Ground(그 자리가 0,0,0) ArmR ArmL(손 좌표: 손목 0, 손가락 +X, 손등 +Z). 뼈 자리에 AUTO를 주면 휘는 무게(천, 호스). sym=True면 반대쪽에 거울상
      묶음 이름을 주면 Unity에서 따로 끌 수 있는 메시가 된다(Helmet, Chest, Back, Shoulders, Belt, Boots). None이면 몸에 합친다
  wear("helmet_scout", "Helmet", "Head", "Helmet")  입는 장비 17종을 통째로 입힌다(움직이는 부품은 쉬는 자세로 굳는다)
  look_hi(HI, "a")                                  굽지 않고 그림(재질까지). 여기서 고친다
  bake(HI, b, 45000, 4096)                          저해상도 + 굽기 → {이름}_low.blend. 끊기면 다시 돌리면 이어서 한다
  wake("crew_medic", OUT)                           구운 것을 불러 뼈대·묶음·붙는 자리(S_*)까지 단다. 동작만 할 때는 여기부터(1분)
  clip("Idle", 4, [(0, stand()), ...], loop=True)   creature_kit의 clip·gait·film 그대로. 다리는 "Leg_L": (x, y, z, 뒤꿈치, 발끝), 팔은 arm_pose("L", 앞, 옆, 팔꿈치), 관절 하나는 flex("LowerArm_L", 40), 손은 grip("Fist", "L")
  clip_world("Walk", frames, loop=True)             모캡용: 프레임마다 ({뼈: 쉬는 자세에서 돈 3x3(세계 축)}, 엉덩이 자리). 빠진 뼈는 부모를 따라간다
  poses({"crouch": {**stand(), ...}}, "sheet")      자세 그림. 몸통은 "Spine": (끄덕임 +위, 돌리기 +왼쪽, 기울기 +왼쪽 위) 도
  save_human()                                      blend, fbx, json. Unity로: python human_to_unity.py OUT 이름
붙는 자리 S_Helmet S_Chest S_Back S_ShoulderL/R S_Belt S_Boots S_BootL/R S_ForearmL/R(토시) S_HandR/L(무기 손잡이): Unity에서 그 밑에 장비 프리팹을 위치 0, 회전 0으로 넣는다."""
import sys, os, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creature_kit as ck; from creature_kit import *
_DIR = os.path.dirname(os.path.abspath(__file__)); _TMP = os.environ.get("TEMP", "."); _av = sys.argv
sys.argv = ["x", "--", _TMP, "-", "0"]; import wear_build as W; sk = W.sk                                     # 이름 '-' = 아무것도 만들지 않고 도구만
_s = open(f"{_DIR}/hands_build.py", encoding="utf8").read(); H = types.ModuleType("hands"); H.__file__ = f"{_DIR}/hands_build.py"; sys.argv = ["x", "--", _TMP, "0"]
exec(compile(_s[:_s.index("\nstart(); o = palm()")], "hands_build.py", "exec"), H.__dict__); exec(compile(_s[_s.index("def seg_fk("):_s.index("def basis(x, z)")], "hands_build.py", "exec"), H.__dict__); sys.argv = _av
FLIP = Matrix.Diagonal((1, -1, 1, 1)); AUTO = "auto"; ADOWN = 40.; WEAR = [.55, .40]                         # WEAR: 도장 벗겨짐, 때
def cols(x, y, z): return Matrix((x, y, z)).transposed()
SH = V((0, .240, 1.49)); HIP, KNEE, ANK, BALL = V((0, .097, .93)), V((.012, .102, .495)), V((-.005, .112, .105)), V((.130, .114, .035))
_x = V((0, -math.cos(rad(ADOWN)), -math.sin(rad(ADOWN)))); _hr = cols(_x, V((1, 0, 0)), _x.cross(V((1, 0, 0))))
AR = Matrix.Translation(V(my(SH))) @ _hr.to_4x4() @ Matrix.Scale(.1, 4) @ Matrix.Translation(-H.SHOULDER); AL = FLIP @ AR
FR = dict(Chest=V((0, 0, 1.32)), Back=V((-.14, 0, 1.32)), Cloak=V((-.13, 0, 1.13)), Helmet=V((0, 0, 1.57)), Belt=V((0, 0, 1.03)), Hip=V((0, 0, .95)), Ground=V((0, 0, 0)))
FING = {"Thumb": "Thumb", "Index": "Index", "Middle": "Middle", "Ring": "Ring", "Pinky": "Little"}; TOWARD = {}
HELM = Matrix.Translation((0, 0, 1.54)) @ Matrix.Scale(.0925, 4)                             # 투구 자리: 조금 작게(0.925), 목 고리는 어깨에 3cm 묻는다. 입는 투구도 이 자리와 크기를 따른다
def frame(n): return HELM if n == "Helmet" else AR if n == "ArmR" else AL if n == "ArmL" else Matrix.Translation(FR[n] if isinstance(n, str) else V(n)) @ Matrix.Scale(.1, 4)
def mirror(n): return n[:-2] + {"_L": "_R", "_R": "_L"}[n[-2:]] if n[-2:] in ("_L", "_R") else n

# ---------- 뼈대 ----------
def begin(name, out):
    ck.start(name, out); sk.OBJ = []; w = lambda p: AL @ V(p)
    B = dict(Root=(None, (0, 0, 0), (.15, 0, 0)), Hips=("Root", (0, 0, .96), (0, 0, 1.06)), Spine=("Hips", (0, 0, 1.06), (0, 0, 1.17)), Chest=("Spine", (0, 0, 1.17), (0, 0, 1.30)), UpperChest=("Chest", (0, 0, 1.30), (-.008, 0, 1.52)), Neck=("UpperChest", (-.008, 0, 1.52), (0, 0, 1.63)), Head=("Neck", (0, 0, 1.63), (0, 0, 1.86)),
             Shoulder_L=("UpperChest", (0, .035, 1.475), SH), UpperArm_L=("Shoulder_L", SH, w(H.ELBOW)), LowerArm_L=("UpperArm_L", w(H.ELBOW), w((0, 0, 0))), Hand_L=("LowerArm_L", w((0, 0, 0)), w((.95, 0, 0))), UpperLeg_L=("Hips", HIP, KNEE), LowerLeg_L=("UpperLeg_L", KNEE, ANK), Foot_L=("LowerLeg_L", ANK, BALL), Toe_L=("Foot_L", BALL, (.205, .114, .030)))
    for f, (p, d, n, L, r) in H.FING.items():
        s = 0
        for k in range(3): B[f"{FING[f]}_{k + 1}_L"] = (f"{FING[f]}_{k}_L" if k else "Hand_L", w(p + d * s), w(p + d * (s + L[k]))); s += L[k]
    ck.bones(B); ck.EMIT.update({k: (c, e * .6) for k, (c, e) in sk.EMIT.items()}); ck.EMIT["Visor"] = ((16, 20, 22), 0); _dirs()
def _dirs():
    """뼈마다 굽는 쪽(양의 flex): 팔꿈치 앞, 손가락 손바닥 쪽, 무릎 뒤, 나머지 앞."""
    TOWARD.clear()
    for sd, M in (("_L", AL), ("_R", AR)):
        q = lambda v: (M.to_3x3() @ V(v)).normalized(); TOWARD["LowerArm" + sd] = q((0, 1, 0)); TOWARD["Hand" + sd] = q((0, 0, -1)); TOWARD["LowerLeg" + sd] = V((-1, 0, 0))
        for f, v in H.FING.items():
            for k in (1, 2, 3): TOWARD[f"{FING[f]}_{k}{sd}"] = -q(v[2])

# ---------- 자세 도우미 ----------
def rot3(R): e = Matrix(R).to_euler("XYZ"); return (-math.degrees(e.y), math.degrees(e.z), math.degrees(e.x))
def flex(b, deg, side=0., twist=0.):
    """관절을 해부학 방향으로 굽힌다. deg = 굽힘, side = 벌리기, twist = 뼈 축 비틀기."""
    d = (BONES[b][2] - BONES[b][1]).normalized(); t = TOWARD.get(b, V((1, 0, 0))); t = (t - d * t.dot(d)).normalized(); a = d.cross(t); s = 1 if b.endswith("_R") else -1; return rot3(Matrix.Rotation(rad(side) * s, 3, t) @ Matrix.Rotation(rad(deg), 3, a) @ Matrix.Rotation(rad(twist) * s, 3, d))
def grip(name, sd):
    """hands_build의 손 모양: Open Fist GripPistol GripRifleR GripRifleL HoldGrenade. sd = "L" 또는 "R"."""
    out = {}; M3 = FLIP.to_3x3()
    def put_(b, q): q = _hr @ q @ _hr.inverted(); out[f"{b}_{sd}"] = rot3(q if sd == "R" else M3 @ q @ M3)
    for f, v in H.FP[name].items():
        p, d0, n0, L, r = H.FING[f]; d0 = d0.normalized()
        if f == "Thumb":
            B0 = cols(d0, n0.cross(d0), n0); G = Matrix.Identity(3)
            for k in range(3):
                d, n = v[k] if v else (d0, n0); d = V(d).normalized(); n = V(n); n = (n - d * n.dot(d)).normalized(); g = cols(d, n.cross(d), n) @ B0.inverted(); put_(f"Thumb_{k + 1}", G.inverted() @ g); G = g
        else:
            a = n0.cross(d0)
            for k in range(3): q = Matrix.Rotation(rad(v[0][k]), 3, a); put_(f"{FING[f]}_{k + 1}", (Matrix.Rotation(-rad(v[1]), 3, n0) @ q) if k == 0 else q)
    return out
def arm_pose(sd, fwd=0., out=0., elbow=14., twist=0., hand=0., hands="Open"):
    """팔 하나: fwd = 앞으로 든 각도(0 = 늘어뜨림), out = 옆으로 벌린 각도, elbow = 팔꿈치 굽힘, twist = 안쪽 돌림."""
    s = 1 if sd == "L" else -1; R = Matrix.Rotation(-rad(fwd), 3, "Y") @ Matrix.Rotation(rad((out - 90 + ADOWN) * s), 3, "X") @ Matrix.Rotation(rad(twist) * s, 3, (BONES[f"UpperArm_{sd}"][2] - BONES[f"UpperArm_{sd}"][1]).normalized())
    return {f"UpperArm_{sd}": rot3(R), f"LowerArm_{sd}": flex(f"LowerArm_{sd}", elbow), f"Hand_{sd}": flex(f"Hand_{sd}", hand), **grip(hands, sd)}
def stand(): return {**arm_pose("L", 4, 9, 16), **arm_pose("R", 2, 9, 20), "Hips@": (0, 0, -.006), "Leg_L": (.01, .015, 0, 0, 0), "Leg_R": (-.02, -.015, 0, 0, 0)}

# ---------- 무게: 천과 살이 관절에서 나뉘는 규칙(코트·치마 같은 겉옷에도 그대로 쓴다) ----------
def skinw(P):
    P = arr(P); x, y, z = P.T; ay = np.abs(y); c = [sm(j - w, j + w, z) for j, w in ((1.06, .05), (1.17, .05), (1.30, .06), (1.525, .03), (1.63, .025))]; T = [1 - c[0], c[0] - c[1], c[1] - c[2], c[2] - c[3], c[3] - c[4], c[4]]
    d = arr((BONES["UpperArm_L"][2] - BONES["UpperArm_L"][1]).normalized()); q = np.stack([x, ay, z], 1) - arr(SH); s = q @ d; r = np.linalg.norm(q - s[:, None] * d, axis=1); wa = sm(-.045, .060, s) * np.maximum(sm(.128, .088, r), sm(.12, .16, s) * sm(.2, .15, r)); wsh = .75 * sm(.07, .16, ay) * sm(1.40, 1.47, z); el = sm(.275, .325, s)
    back = sm(.0, .08, -x); zc = .875 + .75 * ay - .035 * back; wl = sm(0, 1, (zc - z + .045) / (.09 + .03 * back)) * (z < 1.12); L = sm(-.015, .015, y); wk = sm(-.545, -.450, -z); wf = sm(-.150, -.080, -z); wt = sm(.108, .155, x) * wf; D = {}
    body_ = (1 - wa) * (1 - wsh) * (1 - wl)
    for n, w in zip(("Hips", "Spine", "Chest", "UpperChest", "Neck", "Head"), T): D[n] = np.clip(w, 0, 1) * body_
    for sd, m in (("_L", L), ("_R", 1 - L)):
        for n, w in (("Shoulder", (1 - wa) * wsh * (1 - wl)), ("UpperArm", wa * (1 - el)), ("LowerArm", wa * el), ("UpperLeg", wl * (1 - wk)), ("LowerLeg", wl * wk * (1 - wf)), ("Foot", wl * wk * wf * (1 - wt)), ("Toe", wl * wk * wt)): D[n + sd] = w * m
    return D
def _groups(o, X, names):
    if X.shape[1] > 4: X = np.where(X >= np.sort(X, 1)[:, -4][:, None], X, 0)
    X = np.where(X > .01, X, 0); X = X / np.maximum(X.sum(1, keepdims=True), 1e-9)
    for j, b in enumerate(names):
        i = np.nonzero(X[:, j])[0]
        if len(i): g = o.vertex_groups.new(name=b); [g.add([int(q)], float(X[q, j]), "REPLACE") for q in i]
    return X
def _stack(D, n): return np.stack([np.broadcast_to(arr(v), (n,)) for v in D.values()], 1), list(D)
def _weights(o, body, soft=.22): X, n = _stack(skinw(getP(o)), len(o.data.vertices)); return _groups(o, relax(X, edges(o), 3), n), n
ck.weights = _weights; ck.chart = lambda b: "trunk" if re.match(r"Hips|Spine|Chest|UpperChest|Neck|Head", b) else "arm" + b[-2:] if "Arm" in b or "Shoulder" in b else b

# ---------- 단단한 조각 붙이기 ----------
def tri(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)
def put(L, bind, M=None, group=None, sym=False, n=0):
    """만든 조각 L(1 = 10cm)을 M으로 옮겨 뼈에 붙인다. n = 삼각형 예산(한쪽)."""
    L = [o for o in L if len(o.data.polygons)]; s_ = sum(map(tri, L))
    if n and s_ > n: f_ = sum(tri(o) for o in L if tri(o) <= 60); r_ = max(.12, (n - f_) / max(1, s_ - f_)); [thin(o, max(36, int(tri(o) * r_))) for o in L if tri(o) > 60]
    for o in L:
        if bind is not None: o.vertex_groups.clear()
        o.parent = None; q = (M or Matrix()) @ o.matrix_basis; o.data.transform(q); (o.data.flip_normals() if q.determinant() < 0 else None); o.matrix_basis = Matrix(); o.data.update(); [o.data.uv_layers.remove(u) for u in list(o.data.uv_layers)]
    pick(L); (bpy.ops.object.join() if len(L) > 1 else None); o = bpy.context.object; bpy.ops.object.shade_smooth_by_angle(angle=rad(38)); n = len(o.data.vertices)
    if bind == AUTO: _groups(o, *_stack(skinw(getP(o)), n))
    elif callable(bind): _groups(o, *_stack(bind(getP(o)), n))
    elif bind: o.vertex_groups.new(name=bind).add(range(n), 1, "REPLACE")
    if group: o.vertex_groups.new(name="#" + group).add(range(n), 1, "REPLACE")
    R = [o]; k = tri(o)
    if sym:
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); c.data.transform(FLIP); c.data.flip_normals(); T_ = [mirror(g.name) for g in c.vertex_groups]
        for g in c.vertex_groups: g.name = "~" + g.name
        for g, t in zip(c.vertex_groups, T_): g.name = t
        R.append(c)
    for q in R:                                                                          # 빛·유리는 굽지 않으니 따로 뗀다
        pick(q); bpy.ops.object.material_slot_remove_unused(); e = [sl.material.name in ck.EMIT for sl in q.material_slots]
        if any(e) and not all(e): bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.separate(type="MATERIAL"); bpy.ops.object.mode_set(mode="OBJECT"); S_ = list(bpy.context.selected_objects)
        else: S_ = [q]
        for x in S_: pick(x); bpy.ops.object.material_slot_remove_unused(); PARTS.append(x)
    return k
class at:
    def __init__(s, where, bind, group=None, sym=False, n=0): s.a = (where, bind, group, sym, n)
    def __enter__(s): s.k = sk.OBJ; sk.OBJ = []
    def __exit__(s, *e):
        L = sk.OBJ; sk.OBJ = s.k
        if e[0] is None and L: w, b, g, m, t_ = s.a; n = put(L, b, frame(w), g, m, t_); log("조각", w, b if isinstance(b, str) else "휘는 무게", g, n * (2 if m else 1))
def wear(name, where, bind, group=None):
    """wear_build의 장비를 입힌다. 짝인 것(shoulder_pair, boots_mag)은 bind를 (왼쪽 뼈, 오른쪽 뼈)로."""
    k = sk.OBJ; sk.OBJ = []; P = getattr(W, name)()[0]; sk.OBJ = k
    if isinstance(bind, str): n = put(P, bind, frame(where), group)
    else: n = sum(put([o for o in P if o.name.endswith(s)], b, frame(where), group) for s, b in zip("LR", bind))
    log("장비", name, n)
class lean:
    """작은 모깎기(b 이하)를 빼고 원기둥 면 수를 줄인다. 모서리 둥근 느낌은 굽기가 넣는다."""
    def __init__(s, b=.013, n=10): s.b, s.n = b, n
    def __enter__(s):
        s.a, s.c, s.w = sk._add, H.cyl, W.cyl; b_, n_, a, c = s.b, s.n, s.a, s.c; sk._add = lambda o, bevel=.012, seg=1: a(o, 0 if bevel <= b_ else bevel, 1); H.cyl = W.cyl = lambda p, q, r, n=20, b=0, r2=None, m=None: c(p, q, r, min(n, n_), 0, r2, m)
    def __exit__(s, *e): sk._add, H.cyl, W.cyl = s.a, s.c, s.w
def thin(o, n):
    k = tri(o)
    if k > n: pick(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = n / k; bpy.ops.object.modifier_apply(modifier="d")
    return o
def arms(tris=12000, screen=True, upper=True):
    """1인칭 arms_fp의 두 팔을 그대로 만들어 붙인다(무게도 같다)."""
    k = sk.OBJ; sk.OBJ = []
    with lean():
        o = H.palm(); H.bind(H.w_palm); H.pads(o); [H.finger(f) for f in H.FING]; H.knuckles(); H.backplate(); H.soft(); H.forearm(); (H.upper() if upper else None); A = sk.OBJ; sk.OBJ = []; H.display(True); SC = sk.OBJ; sk.OBJ = []; H.display(False); CV = sk.OBJ; sk.OBJ = k
    n0 = sum(map(tri, A)); [thin(o, max(24, int(tri(o) * tris / 2 / max(n0, 1)))) for o in A if tri(o) > 60]; ren = {**{f"{f}{i}": f"{g}_{i}" for f, g in FING.items() for i in (1, 2, 3)}, "Hand": "Hand", "LowerArm": "LowerArm", "UpperArm": "UpperArm"}
    def cp(o):
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); return c
    B = [cp(o) for o in A] + (SC if screen else [cp(o) for o in CV]); n = 0
    for L, M, sd in ((A + CV, AR, "_R"), (B, AL, "_L")):
        for o in L:
            for g in o.vertex_groups: g.name = ren[g.name] + sd
        n += put(L, None, M)
    log("팔 두 개 삼각형", n0 * 2, "→", n)

# ---------- 몸과 안감 ----------
def suit_body(h=.0026, bulk=0., boots=True, sleeve=True):
    """어깨 45cm, 키 1.82m인 사람이 두꺼운 안감을 입은 겉면. wear_build BODY보다 5mm쯤 안쪽이라 장비가 위에 앉는다. bulk = 더 두껍게(m)."""
    b = Body(h); g = bulk; up = dict(up=(1, 0, 0)); r = lambda L: [(a + g, c + g) for a, c in L]
    b.tube([(.004, 0, .885), (.002, 0, .96), (.004, 0, 1.06), (.006, 0, 1.18), (.004, 0, 1.31), (.0, 0, 1.40), (-.008, 0, 1.475), (-.012, 0, 1.53), (-.010, 0, 1.575), (-.004, 0, 1.64)], r([(.135, .100), (.164, .112), (.158, .104), (.172, .121), (.199, .143), (.206, .148), (.182, .124), (.112, .086), (.076, .078), (.070, .074)]), .03, **up, tag="suit")
    b.ball((.074, .078, 1.405), (.062, .088, .075), .05, sym=True, tag="suit"); b.ball((-.086, .088, 1.41), (.062, .090, .115), .05, sym=True, tag="suit"); b.muscle((-.04, .196, 1.43), (-.058, .130, 1.13), .052, k=.04, sym=True, tag="suit"); b.ball((.050, 0, 1.12), (.066, .115, .10), .05, tag="suit"); b.ball((-.052, .076, .925), (.078, .084, .092), .045, sym=True, tag="suit")
    b.tube([(-.015, .055, 1.560), (-.012, .125, 1.532), (-.002, .212, 1.506)], [.048, .058, .064], .05, sym=True, tag="suit"); d = (BONES["UpperArm_L"][2] - BONES["UpperArm_L"][1]).normalized(); q = lambda t: tuple(SH + d * t)
    if sleeve: b.ball(q(.004), (.077, .073, .075), .04, sym=True, tag="suit"); b.tube([q(-.02), q(.05), q(.115), q(.160), q(.20)], [.071, .069, .061, .046, .044], .022, sym=True, tag="suit")
    b.tube([(-.002, .096, .955), (.004, .101, .86), (.008, .103, .74), (.012, .103, .62), (.012, .102, .54), (.010, .102, .495)], r([(.080, .094), (.083, .097), (.079, .089), (.069, .077), (.062, .070), (.060, .067)]), .035, **up, sym=True, tag="suit")
    b.muscle((.038, .108, .88), (.030, .102, .555), .060 + g, k=.03, peak=.45, sym=True, tag="suit"); b.muscle((-.030, .102, .87), (-.022, .102, .555), .056 + g, k=.03, sym=True, tag="suit"); b.ball((.022, .102, .498), (.054, .056, .066), .03, sym=True, tag="suit")
    b.tube([(.008, .102, .475), (-.002, .104, .38), (-.004, .107, .28), (-.004, .110, .20), (-.004, .112, .12)], r([(.058, .064), (.057, .064), (.052, .058), (.046, .052), (.042, .048)]), .03, **up, sym=True, tag="suit"); b.muscle((-.028, .103, .46), (-.018, .108, .20), .052 + g, (-.012, 0, 0), .03, peak=.36, sym=True, tag="suit")
    if boots:
        b.tube([(-.072, .112, .062), (-.030, .112, .082), (.030, .113, .078), (.085, .114, .063), (.135, .115, .050), (.176, .114, .043)], [(.040, .046), (.045, .068), (.047, .062), (.050, .046), (.051, .036), (.040, .029)], .03, sym=True, tag="boot"); b.tube([(-.008, .112, .085), (-.006, .112, .15), (-.006, .111, .21), (-.006, .110, .262)], [(.056, .066), (.058, .068), (.062, .071), (.0635, .073)], .025, **up, sym=True, tag="boot")
    return b
SEAMS = [[(0, .19, .985), (0, .19, .86), (0, .18, .70), (0, .166, .56)], [(0, .166, .44), (0, .165, .36), (0, .163, .28)], [(0, .004, .842), (0, .02, .76), (0, .032, .62), (0, .04, .56)], [(-.01, .04, .44), (-.01, .046, .36), (-.01, .052, .28)], [(0, .17, 1.155), (0, .19, 1.28), (0, .20, 1.36)], [(.06, .165, .985), (.105, .13, .86), (.108, .085, .70), (.09, .055, .665)],
         [(-.09, .16, .985), (-.115, .13, .86), (-.10, .12, .72), (-.09, .10, .60)], [(.118, .0, 1.03), (.105, 0, .93), (.05, 0, .85), (-.03, 0, .845), (-.11, 0, .93), (-.112, 0, 1.03)], [(.12, .0, 1.155), (.13, 0, 1.30), (.13, 0, 1.45)], [(-.13, 0, 1.44), (-.13, .09, 1.452), (-.075, .185, 1.455)], [(.125, .02, 1.38), (.12, .10, 1.42), (.06, .19, 1.46)]]
def pleat(t, a, b, step, soft=.008):
    """주름통: t가 a~b인 띠에서 볼록한 고리가 이어진다. (모양 -1~1, 구역 0~1)"""
    w = sm(a - soft, a + soft * .4, t) * sm(-b - soft, -b + soft * .4, -t); return np.abs(np.sin(math.pi * (t - a) / step)) ** .75 * 2 - 1.1, w
def dress(o, body, cloth=(60, 61, 56), cloth2=(46, 47, 45), panel=(80, 83, 64), rubber=(30, 30, 29), folds=1., seams=SEAMS, dust=(116, 100, 80)):
    """안감을 조각하고 칠한다. cloth 바탕천, panel 덧댄 천(허벅지 바깥, 어깨), rubber 주름통."""
    kd = bvh(o); M = {}; dn = lambda a, b, t: sm(-b, -a, -t)                                 # dn: a까지 1, b부터 0
    def shape(R):
        x, y, z = R.P.T; ay = np.abs(y); d = arr((BONES["UpperArm_L"][2] - BONES["UpperArm_L"][1]).normalized()); q = np.stack([x, ay, z], 1) - arr(SH); s = q @ d; r = np.linalg.norm(q - s[:, None] * d, axis=1); arm = dn(.092, .108, r) * (z > 1.25); leg = (z < .9) & (z > .27); boot = R.w.get("boot", np.zeros(len(z), F32)); lx_ = np.where(z > .495, x - .008, x + .002); ph = np.arctan2(ay - .103, lx_)
        L = [(*pleat(z, 1.045, 1.140, .019), 1., .0050), (*pleat(z, .452, .545, .0186), 1., .0048), (*pleat(s, .012, .068, .0187), arm, .0045), (*pleat(z, 1.555, 1.625, .0175), ay < .10, .004)]; B = np.clip(sum(w * m for _, w, m, _ in L), 0, 1); bd = sum(p * w * m * a for p, w, m, a in L)
        # 접힘: 관절 둘레는 크게, 팔다리 가운데는 옅게 끌린 주름
        def rid(u, v, size, st, seed): Q = (np.stack([u, v / st, np.where(y > 0, 3., 7.)], 1) / size).astype(F32); return (1 - np.abs(noise(Q + .35 * noise(Q * .6, seed + 9)[:, None], seed))) ** 3 + .35 * (1 - np.abs(noise(Q * 2.1, seed + 3))) ** 3 - .55
        a_ = np.where(leg, ph * .08, np.arctan2(y, x) * .16); near = lambda c, w: np.exp(-((z - c) / w) ** 2)
        mk = np.where(leg, .34 + .9 * near(.59, .05) * dn(-.05, .02, x) + 1.45 * near(.855, .055) + near(.405, .045) + 1.15 * near(.285, .035), .18 + .85 * near(1.18, .04) * sm(.06, .15, ay) + .9 * near(1.34, .06) * sm(.13, .18, ay) + 1.1 * near(.965, .055)); mk = np.where(arm > .5, .9 * sm(.07, .12, s), mk)
        f = rid(z + .35 * a_, a_, .034, 4.5, 5) * .0040 * mk + rid(z - .55 * a_, a_, .062, 4.0, 21) * .0052 * mk * (.4 + .6 * sm(-.2, .5, R.fbm(.12, 2, 8))) + R.fbm(.055, 3, 4) * .0012; f = f * (1 - B) * (1 - boot) * folds
        acc = dn(.655, .665, z) * sm(.562, .572, z) * sm(.10, .55, np.cos(ph)) * leg; f = f * (1 - .85 * acc) + acc * ((np.abs(np.sin(math.pi * (z - .565) / .0196)) ** .6) * .0050 - .0012)                             # 무릎 위 앞쪽 아코디언 천
        ql = sm(1.158, 1.17, z) * dn(1.35, 1.365, z) * sm(.115, .15, ay) * (1 - arm); f = f * (1 - .7 * ql) + ql * ((np.abs(np.sin(math.pi * (z - 1.16) / .0285)) ** .5) * .0046 - .001)                          # 옆구리 누비
        pan = np.clip(sm(.35, .75, np.sin(ph)) * sm(.655, .67, z) * leg + sm(.45, .55, np.cos(ph)) * sm(.735, .742, z) * dn(.862, .870, z) * leg + (z >= .9) * dn(.97, .985, z) * sm(.13, .16, ay) + sm(1.40, 1.415, z) * sm(.085, .10, ay) * (s < .012), 0, 1) * (1 - B)
        pb, wb = pleat(z, .125, .172, .0155); bt = boot * (R.fbm(.02, 3, 31) * .0006 - .0028 * np.maximum(0, 1 - np.abs(np.sin(math.pi * (x * .8 + z * .6) / .019))) ** 2.5 * np.exp(-((x - .075) / .035) ** 2) * sm(.055, .075, z) + .0022 * np.exp(-((z - .262) / .006) ** 2) + pb * wb * .0026)
        S = np.full(len(z), 9., F32); Ln = np.zeros(len(z), F32)
        for pts in seams:
            C, _ = spline([kd.find_nearest(V(p))[0] for p in pts], [0] * len(pts), 10); C = arr([kd.find_nearest(V(p))[0] for p in C]); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
            for e in (1, -1):
                c = C * arr((1, e, 1)); ix = np.nonzero(((R.P > c.min(0) - .03) & (R.P < c.max(0) + .03)).all(1))[0]
                if not len(ix): continue
                p_, n_ = R.P[ix], R.N[ix]
                for i in range(len(c) - 1):
                    v = p_ - c[i]; ab = c[i + 1] - c[i]; t = np.clip(v @ ab / max(ab @ ab, 1e-12), 0, 1); v = v - ab * t[:, None]; h_ = (v * n_).sum(1); dd = np.where(np.abs(h_) < .03, np.linalg.norm(v - n_ * h_[:, None], axis=1), 9.); m = dd < S[ix]; S[ix[m]] = dd[m]; Ln[ix[m]] = l[i] + t[m] * (l[i + 1] - l[i])
        S = np.where((B > .4) | (boot > .4), 9., S); M.update(bellow=B, panel=pan, sd=np.minimum(S, .05), sl=Ln, boots=boot); return f * (1 - .5 * np.exp(-(S / .008) ** 2)) + .0011 * np.exp(-((S - .0045) / .0035) ** 2) * (1 + .7 * np.sin(Ln * 2 * math.pi / .021)) - .0022 * np.exp(-(S / .0016) ** 2) + bd + bt
    ck.sculpt(o, body, shape); [setA(o, k, v) for k, v in M.items()]
    layers("body", [layer("suit", base=cloth, alt=cloth2), layer("suit", "panel", base=panel, alt=tuple(v * .84 for v in panel)), layer("rub", "bellow", base=rubber), layer("rub", "boots", base=tuple(v * 1.15 for v in rubber), rough=.62)], dust=(dust, .34), dust_z=(.0, .42), cavity=.55, edge=.22); return o
def k_suit(s, base, alt, rough=.86):
    """두꺼운 안감 천: 두 방향 실결, 얼룩, 때, 박음질(sd = 봉제선까지, sl = 선을 따라간 길이)."""
    big, mid, fine = s.noise(.16, 5, dist=.7), s.noise(.03, 6, off=3), s.noise(.0045, 4); t1, t2 = s.noise(.0016, 2, (1, 1, .16)), s.noise(.0016, 2, (.2, .2, 1.4), off=5); th = s.add(s.var(t1, 1.), s.var(t2, 1.)); sd, sl = s.attr("sd"), s.attr("sl")
    st = s.mul(s.ramp(s.m("ABSOLUTE", s.m("SUBTRACT", sd, .0048)), .0011, .0005), s.ramp(s.m("SINE", s.mul(sl, 6.283 / .0062)), -.35, .1)); gr = s.ramp(sd, .0022, .0004); col = s.mix(s.ramp(s.add(big, s.var(mid, .4)), .40, .64), lin(base), lin(alt)); col = s.scale(col, s.add(1., s.var(fine, .35), s.var(mid, .4), s.mul(th, .30))); sc = s.mul(s.ramp(s.noise(.05, 7, dist=1.2, off=17), .60, .70), .35)
    col = s.mix(sc, col, lin(tuple(v * .5 for v in alt))); col = s.mix(s.mul(gr, .75), col, lin(tuple(v * .35 for v in alt))); col = s.mix(s.mul(st, .85), col, lin((128, 126, 108))); return col, s.add(rough, s.var(mid, .16), s.mul(sc, -.25)), s.add(s.mul(th, .00016), s.var(fine, .0005), s.mul(st, .0007), s.mul(gr, -.0006))
def k_rub(s, base=(30, 30, 29), rough=.66):
    """주름통·장화 고무: 무광, 골에 흙, 마루가 닳아 밝다."""
    mid, fine = s.noise(.025, 6), s.noise(.003, 4); pb = s.cell(.0032, .4)[0]; col = s.scale(lin(base), s.add(1., s.var(mid, .7), s.var(fine, .35))); w = s.mul(s.ramp(s.attr("cav"), .3, 1.2), s.ramp(mid, .42, .62), .55); col = s.mix(w, col, lin(tuple(v * 2.3 for v in base))); return col, s.add(rough, s.var(mid, .22), s.var(fine, .1), s.mul(w, -.08)), s.add(s.mul(s.ramp(pb, .0, .14), .00018), s.var(fine, .0003), s.var(mid, .0004))
ck.KIND.update(suit=k_suit, rub=k_rub)

# ---------- 재질: 단단한 조각은 배·무기와 같은 도장(ship_kit.paint_shader)을 1m 단위로 맞춰 쓴다 ----------
_mats0 = ck.build_mats
def _mats():
    U = _mats0(); keep = dict(sk.PAL)
    for k, v in W.gk.WEAR0.items(): sk.PAL[k] = (*sk.PAL[k][:3], v[0] * WEAR[0], v[1] * WEAR[1])
    for m in bpy.data.materials:
        if m.name == "Visor": b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value = .10; b.inputs["Emission Strength"].default_value = 0; b.inputs["Coat Weight"].default_value = 1
        if m.name not in sk.PAL: continue
        use, tx = sk.paint_shader(m); nt = m.node_tree; N = nt.nodes; K = nt.links.new; f = lambda t: [n for n in N if n.type == t]; geo = f("NEW_GEOMETRY")[0]; x = N.new("ShaderNodeVectorMath"); x.operation = "SCALE"; x.inputs["Scale"].default_value = 10
        for q in [l.to_socket for l in geo.outputs["Position"].links]: K(x.outputs[0], q)
        K(geo.outputs["Position"], x.inputs[0]); bp = f("BUMP")[0]; K(f("BEVEL")[0].outputs[0], bp.inputs["Normal"]); f("AMBIENT_OCCLUSION")[0].inputs["Distance"].default_value *= .1; f("BEVEL")[0].inputs["Radius"].default_value = .0018; bp.inputs["Distance"].default_value *= .1; f("TEX_BRICK")[0].inputs["Mortar Size"].default_value = 0
        em, bs = f("EMISSION")[0], f("BSDF_PRINCIPLED")[0]; use("color"); K(em.inputs[0].links[0].from_socket, bs.inputs["Base Color"]); use("orm"); cc = em.inputs[0].links[0].from_node; K(cc.inputs[1].links[0].from_socket, bs.inputs["Roughness"]); K(cc.inputs[2].links[0].from_socket, bs.inputs["Metallic"]); use("normal"); nt.nodes.active = tx; U[m.name] = (use, tx)
    sk.PAL.update(keep); return U
ck.build_mats = _mats

# ---------- 그림 · 굽기 ----------
V4 = dict(front=(1, -.45, .10), back=(-1, .5, .14), side=(.05, -1, .04), top=(.55, .3, 1.1))
def look_hi(HI, tag="hi", views=("front", "back", "side"), extra=(), clay=False, samples=40, res=(760, 1200)):
    """extra = [(이름, 가운데, 방향, 화면에 담을 크기 m)]"""
    gpu(samples); vl = bpy.context.view_layer; (ck.build_mats() if not clay else None); c, R = stage([HI] + PARTS, (150, 115, 80), False)
    if clay: m = bpy.data.materials.get("clay") or bpy.data.materials.new("clay"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.33, .31, .29, 1); vl.material_override = m
    for v in views: shot(f"{ck.NAME}_{tag}_{v}", c, V4[v], R * 4.0, res, 75)
    for n, p, d, s in extra: shot(f"{ck.NAME}_{tag}_{n}", p, d, s * 2.2, (1000, 800), 75)
    vl.material_override = None; log("그림", tag)
def total(): return sum(len(tris(o.data)) for o in PARTS)
def bake(HI, b, n=45000, size=4096, dense=(), extrude=.012):
    log("조각 합계", total(), "몸에 남는 삼각형", n - total()); ck.finish(HI, b, n, size, dense, feet=("Foot_L", "Foot_R", "Toe_L", "Toe_R"), extrude=extrude)

# ---------- 뼈대에 올리기 ----------
UX = Matrix.Rotation(rad(90), 4, "X")                                                      # FBX가 Unity로 갈 때 도는 만큼 미리 돌려, 자리 밑에 프리팹을 0으로 넣게 한다
def slot(name, bone, M):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e.empty_display_size = .03; e.parent = ck.RIG; e.parent_type = "BONE"; e.parent_bone = bone; bpy.context.view_layer.update(); e.matrix_world = M @ UX; ck.MARKS.append(e); return e
def meshes(): return [o for o in bpy.data.objects if o.type == "MESH" and o.parent == ck.RIG]
def attach(o):
    o.parent = ck.RIG; m = o.modifiers.new("Armature", "ARMATURE"); m.object = ck.RIG; pick(o); bpy.ops.object.vertex_group_limit_total(limit=4); bpy.ops.object.vertex_group_normalize_all(lock_active=False); ck.MARKS.append(o)
def wake(name, out, split=True):
    """구운 몸을 불러 묶음으로 나누고 뼈대, 다리, 붙는 자리를 단다."""
    ck.load(name, out); _dirs(); [q.clear() for q in (ck.LEGS, ck.CLIPS, ck.INFO, ck.MARKS, ck.HOLDS, ck.FOLLOW, ck.BASE, ck._SK)]; o = bpy.data.objects["Mesh"]; E = []
    for n in [g.name[1:] for g in o.vertex_groups if g.name.startswith("#")]:
        i = o.vertex_groups["#" + n].index; hit = np.array([any(q.group == i for q in v.groups) for v in o.data.vertices])
        if split and hit.any():
            pick(o); bpy.context.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", [bool(hit[p.vertices[0]]) for p in o.data.polygons]); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
            c = next(x for x in bpy.context.selected_objects if x != o); c.name = c.data.name = n; E.append(c); pick(c); bpy.ops.object.material_slot_remove_unused()
    for x in [o] + E: [x.vertex_groups.remove(x.vertex_groups[g]) for g in [g.name for g in x.vertex_groups if g.name.startswith("#")]]
    pick(o); bpy.ops.object.material_slot_remove_unused(); ck.rig(); [attach(x) for x in E]
    for s in "LR": add_leg(f"Leg_{s}", [f"UpperLeg_{s}", f"LowerLeg_{s}", f"Foot_{s}", f"Toe_{s}"])
    T = lambda *p: Matrix.Translation(V(p)); slot("S_Helmet", "Head", HELM @ Matrix.Scale(10, 4)); slot("S_Chest", "UpperChest", T(0, 0, 1.32)); slot("S_Back", "UpperChest", T(-.14, 0, 1.32)); slot("S_Belt", "Hips", T(0, 0, 1.03)); slot("S_Boots", "Root", T(0, 0, 0)); R3 = _hr.to_4x4(); hw = Matrix.Translation(AR @ H.W2H.translation) @ (_hr @ H.W2H.to_3x3()).to_4x4(); ha = Matrix.Translation(AR @ V((0, 0, 0))) @ R3
    for s, e in (("L", 1), ("R", -1)): slot("S_Shoulder" + s, "Shoulder_" + s, T(0, .243 * e, 1.492)); slot("S_Boot" + s, "Foot_" + s, T(0, .115 * e, 0)); slot("S_Hand" + s, "Hand_" + s, hw if e < 0 else FLIP @ hw @ FLIP); slot("S_Forearm" + s, "LowerArm_" + s, ha if e < 0 else FLIP @ ha @ FLIP)
    log("메시", {x.name: tri(x) for x in [o] + E}, "합계", sum(tri(x) for x in [o] + E))
def clip_world(name, frames, loop=False, fps=30, **info):
    """프레임마다 ({뼈: 3x3 세계 회전(쉬는 자세 기준)}, 엉덩이 자리 또는 None)을 그대로 적는다."""
    act = bpy.data.actions.new(name); act.use_fake_user = True; ck.RIG.animation_data.action = act; last = {}
    for i, (R, hp) in enumerate(frames):
        G, Hd = {}, {}
        for b in ck.ORDER: pa = BONES[b][0]; G[b] = Matrix(R[b]) if b in R else (G[pa].copy() if pa else Matrix.Identity(3)); Hd[b] = V(hp) if b == "Hips" and hp is not None else (Hd[pa] + G[pa] @ (BONES[b][1] - BONES[pa][1]) if pa else BONES[b][1].copy())
        ck.setpose(G, Hd, i + 1, last)
    for c in act.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points: k.interpolation = "LINEAR"
    ck.CLIPS[name] = act; ck.INFO[name] = dict(length=round((len(frames) - 1) / fps, 3), loop=bool(loop), **info)
def pose(p):
    """자세 하나로 세운다. 돌려주는 것: 닿지 못한 거리."""
    ck.RIG.animation_data.action = None; G, Hd, miss = ck.solve(p); ck.setpose(G, Hd); bpy.context.view_layer.update(); return miss
def sheet(files, fn, cols_=4):
    """그림들을 이어 붙이고 낱장은 지운다."""
    R = []
    for f in files: im = bpy.data.images.load(f, check_existing=False); w, h = im.size; a = np.empty(w * h * 4, F32); im.pixels.foreach_get(a); R.append(a.reshape(h, w, 4)); bpy.data.images.remove(im)
    while len(R) % cols_: R.append(np.zeros_like(R[0]))
    A = np.concatenate([np.concatenate(R[i:i + cols_], 1) for i in range(0, len(R), cols_)][::-1], 0); im = bpy.data.images.new("sheet", A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = f"{ck.OUT}/{fn}.jpg"; im.file_format = "JPEG"; im.save(); [os.remove(f) for f in files]; log("모음 그림", fn)
def poses(D, fn="poses", views=((1, -.55, .12), (-1, .6, .25)), res=(500, 640), dist=5.0, at_=(0, 0, .95), samples=20):
    """{이름: 자세}를 여러 방향에서 그린다(자세마다 views 수만큼)."""
    gpu(samples); L = []; pose(next(iter(D.values()))); stage(meshes(), (150, 115, 80), False)
    for n, p in D.items():
        m = pose(p); log("자세", n, "닿지 못함(mm)", {k: round(v * 1000) for k, v in m.items() if v > .001} or 0); [L.append(shot(f"_p{len(L)}", at_, v, dist, res, 75)) for v in views]
    sheet(L, fn, min(len(L), len(views) * 3))
def shadow(n=5000, voxel=.013, inset=.022, name="Shadow"):
    """그림자만 드리우는 온몸 저해상도(또는 먼 거리용). 재질 없음."""
    from mathutils.kdtree import KDTree
    L = []; pose({})
    for o in meshes(): c = o.copy(); c.data = o.data.copy(); c.modifiers.clear(); c.parent = None; bpy.context.scene.collection.objects.link(c); L.append(c)
    pick(L); (bpy.ops.object.join() if len(L) > 1 else None); src = bpy.context.object; o = src.copy(); o.data = src.data.copy(); bpy.context.scene.collection.objects.link(o); o.vertex_groups.clear(); pick(o); m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel; bpy.ops.object.modifier_apply(modifier="r"); m = o.modifiers.new("in", "DISPLACE"); m.strength = -inset; m.mid_level = 0; bpy.ops.object.modifier_apply(modifier="in")   # 보이는 몸 안쪽으로 넣어 스스로 그늘지지 않게
    bm = bmesh.new(); bm.from_mesh(o.data); seen = set(); I = []                             # 속에 갇힌 껍질은 버린다
    for v in bm.verts:
        if v in seen: continue
        st, c = [v], [v]; seen.add(v)
        while st:
            for e in st.pop().link_edges:
                for q in e.verts:
                    if q not in seen: seen.add(q); st.append(q); c.append(q)
        I.append(c)
    big = max(I, key=lambda c: max(q.co.z for q in c) - min(q.co.z for q in c)); bmesh.ops.delete(bm, geom=[v for c in I if c is not big for v in c], context="VERTS"); bm.to_mesh(o.data); bm.free(); thin(o, n)
    kd = KDTree(len(src.data.vertices)); [kd.insert(v.co, v.index) for v in src.data.vertices]; kd.balance(); gn = [g.name for g in src.vertex_groups]; [o.vertex_groups.new(name=g) for g in gn]
    for v in o.data.vertices:
        for q in src.data.vertices[kd.find(v.co)[1]].groups: o.vertex_groups[gn[q.group]].add([v.index], q.weight, "REPLACE")
    bpy.data.objects.remove(src); o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get("ShadowOnly") or bpy.data.materials.new("ShadowOnly")); o.name = o.data.name = name; o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); attach(o); log(name, tri(o)); return o
def save_human(**extra):
    """blend·fbx·json. json에 메시별 삼각형과 붙는 자리를 더한다. 끝나면 장면이 비워진다."""
    pose({}); t = {o.name: tri(o) for o in meshes()}; S = {e.name: [round(v, 4) for v in e.matrix_world.translation] for e in ck.MARKS if e.type == "EMPTY"}; nm, out = ck.NAME, ck.OUT; ck.save(radius=.35, meshes=t, slots=S, armDown=ADOWN, **extra)
    J = json.load(open(f"{out}/{nm}.json", encoding="utf8")); J["triangles"] = sum(v for k, v in t.items() if k != "Shadow"); json.dump(J, open(f"{out}/{nm}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1); log("저장", nm, t)
