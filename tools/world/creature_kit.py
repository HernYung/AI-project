"""외계 생물을 코드로 만드는 공통 도구: 거리 함수로 살을 빚고 → 고해상도로 조각하고 → 저해상도에 굽고 → 뼈대·동작을 넣어 FBX로 낸다.
좌표: 1 = 1m, 앞 +X, 위 +Z, 왼쪽 +Y. 왼쪽(_L, FL, ML, BL)만 만들면 sym=True가 오른쪽을 만든다.

순서(creature_stalker.py가 본보기)
  start("이름", OUT)                         장면 비우기
  bones({...})                              뼈: 이름: (부모, 머리, 꼬리). 왼쪽만 적는다
  b = Body(h)                               h = 고해상도 한 칸(m). 0.9m 짐승 .003, 5m 짐승 .012 정도(점 60만~120만이 알맞다)
  b.tube / b.ball / b.muscle / b.cut_*      살. k = 이웃과 녹아드는 폭(크면 매끈, 작으면 골이 진다). tag = 재질 구역, bones = 이 살을 움직일 뼈
  HI = b.mesh(); sculpt(HI, 함수)            조각. 함수(R) → 변위(m). R.fbm, R.cells, R.folds, R.line, R.fiber, R.w["구역"]을 쓴다
  horn / eye / plate / membrane             따로 붙는 단단한 조각(뼈 하나에 고정). plate는 몸에 투사해 휘어진다
  layers("body", [...]), layer(kind, ...)   재질. kind: hide scale chitin flesh horn membrane tooth eye
  look(...)                                 굽지 않고 그림부터 본다. 여기서 3~5번 고친다(한 번에 2~3분)
  finish(HI, b, 삼각형, 크기, dense, feet, big)   저해상도·무게·UV·굽기 → {이름}_low.blend. 시험은 2048, 마지막은 4096(굽기만 약 3분)
  load(이름, OUT); rig(); add_leg(...); follow(...); mark(...)      구운 몸을 불러 뼈대를 넣는다. 동작만 고칠 때는 여기부터(1분)
  clip(...) / gait(...); film(...); save()   동작, 동작 그림, FBX+json(다시 불러와 확인한다). 설명은 아래 '동작' 구역
Unity로 옮기기: python creature_to_unity.py <OUT> <이름>

기록에서 볼 숫자: UV 밀도 5%가 50%의 0.6배 이상 / 뒤집혀 맞은 픽셀 1% 아래 / 무게 없는 정점 0 / 발 미끄러짐·땅 밑·닿지 못함 0 근처.
알아 둘 것
  - 입 안, 발가락 사이처럼 살끼리 h의 4배보다 가까운 틈은 굽기가 빗나간다. 빗나간 자리는 둘레 색으로 메우지만 틈은 넓게 벌려 두는 편이 낫다.
  - dense(면을 몰아줄 자리)는 아주 예민하다. 얼굴 하나면 충분하고 DENSE_F는 올리지 않는다.
  - 다리 자세의 발끝(다섯째 값)이 음수면 발톱이 아래를 본다. 발이 땅에 가까울 때 쓰면 땅을 뚫는다.
  - '닿지 못함'이 나오면 보폭(speed*period*duty)을 줄이거나 어깨뼈(Leg_F*_01)를 같이 흔든다.

군체를 만들 때(creature_warrior.py가 본보기)
  - 갑각은 shell / shell_on으로 만든다. 판 하나가 뼈 하나에 단단히 붙어 늘어나지 않는다. 관절을 덮을 판은 위아래 두 장으로 나눠 겹치고, 관절을 넘어가는 한 장으로 만들지 않는다.
  - 재질: layers("shell", [layer("carapace")])가 진홍 판과 뼈색 가장자리를 함께 만든다. 드러난 살은 layer("muscle")이고 조각의 masks에 fib를 넣어야 결이 보인다. 살을 판보다 어둡게 해야 멀리서 둘이 갈린다.
  - 발광 줄은 glow_vein(갑각 틈으로 새는 빛: 둘레의 어두운 틈과 번짐까지 칠한다), 점은 glow_dots. glow_line은 띠처럼 보이니 쓰지 않는다. EmitTeal·EmitViolet은 굽지 않는 따로 된 재질이라 Unity에서 밝기를 정한다. 그림에서 하얗게 타면 EMIT["EmitTeal"]의 세기를 1.5쯤으로 낮춘다. 점은 판마다 6개 아래로: 많으면 리벳처럼 보인다.
  - 삼각형: 판은 줄이지 않고 그대로 들어간다. 조각이 예산의 3분의 2를 넘으면 살이 각진다. 조각 합계를 clay 때 찍어 보고 nu, nv, lip부터 줄인다(안 보이는 가장자리는 lip=False).
  - 팔이 넷이면 위쪽은 Arm_L/R_, 아래쪽은 Arm_BL/BR_로 쓴다. 손에 든 것은 뼈 하나("Weapon")로 두고 hold(이름, 팔 사슬, "Weapon")로 손을 붙인다. 무기를 움직이면 손이 따라온다. 놓을 때는 자세에 "이름~": (0~1,).
  - hold의 '닿지 못함'은 팔이 짧다는 뜻이다. 쉬는 자세에서 팔꿈치가 충분히 굽어 있게 팔을 잡고, 무기를 몸 쪽으로 당긴다.
  - 쓰러진 자세는 lie()로 바닥에 붙이고, 기록의 '누운 자세의 바닥 틈'을 본다. 하늘에 걸리는 큰 판은 nu 18~20, 몸에 붙은 작은 판은 nu 5~7에 nv 4.
  - 굽기는 조각(TILE)으로 나눠 맵마다 저장하고, 죽으면 같은 스크립트로 이어 간다(resume). '메모리(GB)' 기록을 본다: 점 41만 개에서 실제 최대 1.9, 커밋 최대 4.0.
  - 겉날개처럼 큰 판은 무릎, 땅과 부딪치는지 Run과 Death에서 꼭 본다. 키 큰 생물은 세로 그림(900x1200)으로 봐야 잘리지 않는다.
"""
import bpy, bmesh, sys, os, math, random, re, json, time, gc, zlib, struct, hashlib, ctypes
import numpy as np, openvdb
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
V = Vector; rad = math.radians; F32 = np.float32
lin = lambda c: tuple(((v / 255) / 12.92 if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c)
NAME = OUT = None; BONES = {}; PARTS = []; T0 = time.time()

def log(*a): print("G", f"{time.time() - T0:5.0f}s", *a, flush=True)
def arr(p): return np.asarray(p, F32)
def unit(v): v = np.asarray(v, F32); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def flip(n):
    """왼쪽 뼈 이름을 오른쪽 이름으로: Leg_FL_01 → Leg_FR_01, Jaw_L → Jaw_R."""
    return re.sub(r"(?<=_)([FMB]?)L(?=_|$)", r"\1R", n)
def my(p): return (p[0], -p[1], p[2])
def pick(L):
    L = L if isinstance(L, (list, tuple)) else [L]; bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; return L[0]
def start(name, out):
    global NAME, OUT; NAME, OUT = name, out; os.makedirs(out, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); BONES.clear(); PARTS.clear(); random.seed(7)
def bones(d):
    for n, (p, a, b) in d.items():
        BONES[n] = (p, V(a), V(b))
        if flip(n) != n: BONES[flip(n)] = (flip(p) if p else p, V(my(a)), V(my(b)))
def spline(pts, vals, n):
    """점들을 지나는 부드러운 곡선(Catmull-Rom). vals도 같이 보간한다."""
    A = np.hstack([np.asarray(pts, float), np.asarray(vals, float).reshape(len(pts), -1)]); A = np.vstack([2 * A[0] - A[1], A, 2 * A[-1] - A[-2]]); R = []
    for i in range(1, len(A) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = A[i - 1:i + 3]; R.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    R = np.array(R + [A[-2]]); v = R[:, 3:]; lo, hi = np.min(vals, 0), np.max(vals, 0); return R[:, :3], np.clip(v, lo, hi)

def side_of(U, up):
    """곡선의 옆 방향. up과 나란해지는 자리에서는 앞 단면을 그대로 이어 뒤집히지 않게 한다."""
    up = unit(np.asarray(up, float)); X = np.cross(up, U); n = np.linalg.norm(X, axis=1); i0 = int(np.argmax(n)); S = np.zeros_like(U, dtype=float)
    if n[i0] < 1e-3: X[i0] = np.cross((0.31, .9, .3), U[i0])
    S[i0] = X[i0] / np.linalg.norm(X[i0])
    for rng, d in ((range(i0 + 1, len(U)), -1), (range(i0 - 1, -1, -1), 1)):
        for i in rng:
            p = S[i + d] - U[i] * (S[i + d] @ U[i]); p /= max(np.linalg.norm(p), 1e-9); w = float(sm(.25, .6, n[i])); x = X[i] / max(n[i], 1e-9); x = x if x @ p > 0 else -x; q = p * (1 - w) + x * w; S[i] = q / np.linalg.norm(q)
    return S

# ====================================================== 살(거리 함수) ======================================================
class Body:
    def __init__(s, h): s.h = h; s.ops = []
    def _add(s, f, lo, hi, k, cut, tag, bn, sym, half):
        s.ops.append(dict(f=f, lo=arr(lo) - k, hi=arr(hi) + k, k=k, cut=cut, tag=tag, bones=tuple(bn or ()), half=half))
        if sym: s.ops.append(dict(f=lambda P: f(P * arr((1, -1, 1))), lo=arr((lo[0], -hi[1], lo[2])) - k, hi=arr((hi[0], -lo[1], hi[2])) + k, k=k, cut=cut, tag=tag, bones=tuple(flip(b) for b in bn or ()), half=half))
    def tube(s, pts, r, k=.03, up=(0, 0, 1), bones=None, tag="hide", sym=False, cut=False, n=6, half="y"):
        """점들을 따라가는 관. r = 점마다 반지름 또는 (옆 반폭, 위 반높이). up = 단면의 위쪽. half = UV를 가르는 면의 축(다리는 y: 바깥쪽/안쪽)."""
        R = np.array([(q, q) if np.isscalar(q) else q for q in r], float); C, R = spline(pts, R, n); U = np.gradient(C, axis=0); U = unit(U); S = side_of(U, up); W = np.cross(U, S); C, R, U, S, W = map(arr, (C, R, U, S, W)); m = R.max(); L = len(C) - 1
        def f(P):
            D = np.full(len(P), 9., F32); a_all = m + k + 9 * s.h
            for i in range(L):
                a, b = C[i], C[i + 1]; ix = np.nonzero(((P > np.minimum(a, b) - a_all) & (P < np.maximum(a, b) + a_all)).all(1))[0]
                if not len(ix): continue
                q = P[ix] - a; ab = b - a; t = np.clip(q @ ab / max(ab @ ab, 1e-12), 0, 1)[:, None]; q = q - ab * t; r_ = R[i] * (1 - t) + R[i + 1] * t; mn = r_.min(1)
                x, y, z = (q * (S[i] * (1 - t) + S[i + 1] * t)).sum(1), (q * (W[i] * (1 - t) + W[i + 1] * t)).sum(1), (q * (U[i] * (1 - t) + U[i + 1] * t)).sum(1); D[ix] = np.minimum(D[ix], ell(x, y, z, r_[:, 0], r_[:, 1], mn))
            return D
        s._add(f, C.min(0) - m, C.max(0) + m, k, cut, tag, bones, sym, half)
    def ball(s, c, r, k=.02, rot=(0, 0, 0), bones=None, tag="hide", sym=False, cut=False, half="y"):
        """타원체. r = 수 또는 (x, y, z), rot = 도."""
        r = (r,) * 3 if np.isscalar(r) else r; M = arr(__import__("mathutils").Euler([rad(a) for a in rot]).to_matrix()); c = arr(c); m = max(r); s._add(lambda P: ell(*((P - c) @ M).T, *r), c - m, c + m, k, cut, tag, bones, sym, half)
    def muscle(s, a, b, r, bulge=(0, 0, 0), k=.012, flat=1., peak=.4, up=(0, 0, 1), **kw):
        """힘살: 양 끝이 힘줄처럼 가늘고 가운데가 부푼다. bulge = 가운데가 밀려나는 거리, flat = 위아래 반지름 비율, peak = 가장 굵은 자리."""
        a, b, g = V(a), V(b), V(bulge); T = (0, .12, .5 * peak + .1, peak, .5 + .5 * peak, .9, 1); Q = (.18, .42, .9, 1, .72, .30, .16)
        s.tube([a.lerp(b, t) + g * math.sin(math.pi * t) for t in T], [(r * q, r * q * flat) for q in Q], k, up, n=4, **kw)
    def cut_tube(s, pts, r, k=.01, **kw): s.tube(pts, r, k, cut=True, **kw)
    def cut_ball(s, c, r, k=.01, **kw): s.ball(c, r, k, cut=True, **kw)
    def sdf(s, P):
        D = np.full(len(P), 9., F32)
        for o in s.ops:
            m = 9 * s.h; ix = np.nonzero(((P > o["lo"] - m) & (P < o["hi"] + m)).all(1))[0]
            if not len(ix): continue
            d, k = o["f"](P[ix]), max(o["k"], 1e-5); a = D[ix]; e = -1 if o["cut"] else 1; a = a * e; q = np.maximum(k - np.abs(a - d), 0) / k; D[ix] = e * (np.minimum(a, d) - q * q * k * .25)
        return D
    def grid(s, h):
        """겉면 가까운 칸만 계산한다(8칸 덩어리)."""
        lo = np.min([o["lo"] for o in s.ops if not o["cut"]], 0) - 10 * h; hi = np.max([o["hi"] for o in s.ops if not o["cut"]], 0) + 10 * h; H = 8 * h; n = np.ceil((hi - lo) / H).astype(int); I = np.stack(np.meshgrid(*map(np.arange, n), indexing="ij"), -1).reshape(-1, 3)
        d = s.sdf(arr(lo + (I + .5) * H - h / 2)); lim = H * 1.35; bg = 4 * h; g = openvdb.FloatGrid(float(bg))
        for i in I[d < -lim]: a = i * 8; g.fill(tuple(map(int, a)), tuple(map(int, a + 7)), float(-bg), False)
        B = I[np.abs(d) <= lim]; o = np.stack(np.meshgrid(*[np.arange(8)] * 3, indexing="ij"), -1).reshape(-1, 3)
        for c in range(0, len(B), 4000):
            Q = B[c:c + 4000]; d = np.clip(s.sdf(arr(lo + ((Q[:, None] * 8 + o) * h).reshape(-1, 3))), -bg, bg).reshape(-1, 8, 8, 8)
            for i, q in enumerate(Q): g.copyFromArray(d[i].copy(), ijk=tuple(int(x) * 8 for x in q))
        P, F = g.convertToQuads(0.0); return arr(lo) + arr(P) * h, np.asarray(F).astype(np.int32)
    def mesh(s, h=None, name="High", smooth=2):
        """살을 그물로. 재질 이름은 body."""
        P, F = s.grid(h or s.h); o = obj(name, P, F, "body"); o["h"] = h or s.h; E = edges(o); P = relax(P, E, smooth); setP(o, P); log("살", name, "점", len(P)); mem("살"); return o
    def near(s, P):
        """구역(tag)마다, 뼈 묶음마다의 거리. 재질 구역과 무게에 쓴다."""
        T, B = {}, {}
        for o in s.ops:
            m = .3; ix = np.nonzero(((P > o["lo"] - m) & (P < o["hi"] + m)).all(1))[0]; d = np.full(len(P), 9., F32)
            if len(ix): d[ix] = o["f"](P[ix])
            if o["cut"]: d = np.abs(d)
            for D, key in ((T, o["tag"]), (B, (o["bones"], o["half"]))): D[key] = np.minimum(D[key], d) if key in D else d
        return T, B
def ell(x, y, z, a, b, c):
    k0 = np.sqrt((x / a) ** 2 + (y / b) ** 2 + (z / c) ** 2); k1 = np.sqrt((x / a ** 2) ** 2 + (y / b ** 2) ** 2 + (z / c ** 2) ** 2); return np.where(k0 < .05, -np.minimum(np.minimum(a, b), c), k0 * (k0 - 1) / np.maximum(k1, 1e-9)).astype(F32)

# ====================================================== 그물 도우미 ======================================================
def obj(name, P, F, mat=None, attrs=None):
    F = [tuple(f) for f in F] if not isinstance(F, np.ndarray) else F; me = bpy.data.meshes.new(name)
    if isinstance(F, np.ndarray):
        k = F.shape[1]; me.vertices.add(len(P)); me.vertices.foreach_set("co", arr(P).ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32)); me.update(calc_edges=True); me.validate()
    else: me.from_pydata([tuple(p) for p in P], [], F)
    a = getN(me, P); vol = 0
    T = tris(me); q = arr(P)[T]; vol = np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2]))
    if vol < 0: me.flip_normals()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    for n, v in (attrs or {}).items(): setA(o, n, v)
    return o
def tris(me): me.calc_loop_triangles(); T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", T); return T.reshape(-1, 3)
def getP(o): P = np.empty(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get("co", P); return P.reshape(-1, 3)
def setP(o, P): o.data.vertices.foreach_set("co", arr(P).ravel()); o.data.update()
def getN(me, P=None): N = np.empty(len(me.vertices) * 3, F32); me.vertices.foreach_get("normal", N); return N.reshape(-1, 3)
def setA(o, n, v): a = o.data.attributes.get(n) or o.data.attributes.new(n, "FLOAT", "POINT"); a.data.foreach_set("value", np.broadcast_to(arr(v), (len(o.data.vertices),)).copy())
def edges(o): E = np.empty(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get("vertices", E); return E.reshape(-1, 2)
def avg(X, E, n):
    """이웃 평균 한 번. X = (점, 값들)."""
    i = np.concatenate([E[:, 0], E[:, 1]]); j = np.concatenate([E[:, 1], E[:, 0]]); c = np.maximum(np.bincount(i, minlength=n), 1); return np.stack([np.bincount(i, X[j, a], n) / c for a in range(X.shape[1])], 1).astype(F32)
def relax(X, E, it, f=.5):
    for _ in range(it): X = X + (avg(X, E, len(X)) - X) * f
    return X
def bvh(o): return BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())

# ====================================================== 조각 ======================================================
def _hash(I, seed):
    x = (I[..., 0].astype(np.uint32) * np.uint32(73856093)) ^ (I[..., 1].astype(np.uint32) * np.uint32(19349663)) ^ (I[..., 2].astype(np.uint32) * np.uint32(83492791)) ^ np.uint32(seed * 2654435 + 1); x ^= x >> 13; x *= np.uint32(1274126177); x ^= x >> 16; x *= np.uint32(2246822519); x ^= x >> 13; return x
def _r(x): return (x & np.uint32(0xffff)).astype(F32) / 65535
def noise(Q, seed=0):
    """값 잡음 -1~1."""
    I = np.floor(Q).astype(np.int32); f = Q - I; f = (f * f * f * (f * (f * 6 - 15) + 10)).astype(F32); R = 0
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1], np.int32); w = np.where(o, f, 1 - f).prod(1); R = R + w * _r(_hash(I + o, seed))
    return R * 2 - 1
class Relief:
    """조각할 때 쓰는 붓들. P 자리, N 바깥 방향, w[구역] 0~1, axis 가장 가까운 뼈 방향."""
    def __init__(s, o, body):
        s.o, s.P, s.N = o, getP(o), getN(o.data); T, B = body.near(s.P); d = np.min(list(T.values()), 0); s.w = {k: np.exp(-np.maximum(v - d, 0) / (2.2 * o["h"])) for k, v in T.items()}; t = sum(s.w.values()); s.w = {k: v / t for k, v in s.w.items()}
        n = list(BONES); A = arr([BONES[b][1] for b in n]); D = arr([BONES[b][2] for b in n]) - A; L = (D * D).sum(1); wt = np.zeros((len(s.P), 1), F32); ax = np.zeros_like(s.P); c = np.zeros_like(s.P)
        for i in range(len(n)): q = s.P - A[i]; tt = np.clip(q @ D[i] / L[i], 0, 1); e = np.exp(-np.linalg.norm(q - D[i] * tt[:, None], axis=1) / .02)[:, None] + 1e-12; wt += e; ax += e * unit(D[i]); c += e * A[i]
        s.axis = unit(ax); s.org = c / wt
    def fbm(s, size, oct=3, seed=0, warp=0., P=None):
        """덩어리 크기 size(m)의 잡음 -1~1."""
        Q = (s.P if P is None else P) / size; R, a = 0, 1
        if warp: Q = Q + warp * np.stack([noise(Q * .7 + 9, seed + 50 + i) for i in range(3)], 1)
        for i in range(oct): R = R + a * noise(Q * 2 ** i + i * 7.3, seed + i); a *= .5
        return R / 1.5
    def fiber(s, size, stretch=6, oct=3, seed=0, across=False):
        """뼈 방향으로 늘어진 결(across면 가로 주름)."""
        q = s.P - s.org; a = (q * s.axis).sum(1, keepdims=True) * s.axis; q = a + (q - a) / stretch if across else q - a + a / stretch; return s.fbm(size, oct, seed, .35, q + s.org * 3)
    def cells(s, size, seed=0, stretch=1., jit=.9):
        """비늘 조각. (가장자리 0 → 가운데 1, 조각마다 난수 0~1). stretch > 1이면 뼈 방향으로 길다."""
        q = s.P - s.org; a = (q * s.axis).sum(1, keepdims=True) * s.axis; Q = (q - a + a / stretch + s.org) / size; I = np.floor(Q).astype(np.int32); f1 = np.full(len(Q), 9., F32); f2 = f1.copy(); rd = np.zeros(len(Q), F32)
        for i in range(27):
            c = I + np.array([i % 3 - 1, i // 3 % 3 - 1, i // 9 - 1], np.int32); h = _hash(c, seed); j = np.stack([_r(h), _r(h >> np.uint32(8)), _r(h >> np.uint32(16))], 1); d = np.linalg.norm(c + .5 + (j - .5) * jit - Q, axis=1).astype(F32); m = d < f1; f2 = np.where(m, f1, np.minimum(f2, d)); f1 = np.where(m, d, f1); rd = np.where(m, _r(h >> np.uint32(5)), rd)
        return np.clip((f2 - f1) * 1.6, 0, 1), rd
    def folds(s, at, axis, width, step, sym=True, side=None, seed=3):
        """관절 주름 0~-1: at을 지나 axis를 따라 step 간격으로 감기는 골. side = 주름이 깊은 쪽 방향."""
        R = 0
        for e in ((1, -1) if sym else (1,)):
            a, x = arr(at) * (1, e, 1), unit(arr(axis) * (1, e, 1)); q = s.P - a; t = q @ x; r = np.linalg.norm(q - t[:, None] * x, axis=1); w = np.exp(-(t / width) ** 2) * np.exp(-np.maximum(r - width * 1.1, 0) / (.25 * width)); ph = (t + .35 * step * s.fbm(step * 2.5, 2, seed) + .6 * width * .3 * s.fbm(width * 1.4, 2, seed + 4)) / step
            if side is not None: w = w * (.25 + .75 * sm(-.4, .6, s.N @ unit(arr(side) * (1, e, 1))))
            R = R - w * (1 - np.abs(np.sin(math.pi * ph))) ** 2.2
        return R
    def line(s, pts, r, sym=False, n=8):
        """점들을 지나는 선에서의 세기 0~1(힘줄, 핏줄, 상처)."""
        C, _ = spline(pts, [0] * len(pts), n); R = np.zeros(len(s.P), F32)
        for e in ((1, -1) if sym else (1,)):
            D = np.full(len(s.P), 9., F32); c = arr(C) * arr((1, e, 1)); ix = np.nonzero(((s.P > c.min(0) - 4 * r) & (s.P < c.max(0) + 4 * r)).all(1))[0]
            for a, b in zip(c[:-1], c[1:]): q = s.P[ix] - a; ab = b - a; t = np.clip(q @ ab / (ab @ ab), 0, 1); D[ix] = np.minimum(D[ix], np.linalg.norm(q - ab * t[:, None], axis=1))
            R = np.maximum(R, np.exp(-(D / r) ** 2))
        return R
    def at(s, c, r, sym=True):
        """점 c 둘레의 부드러운 구역 0~1."""
        R = np.exp(-(np.linalg.norm(s.P - arr(c), axis=1) / r) ** 2); return np.maximum(R, np.exp(-(np.linalg.norm(s.P - arr(my(c)), axis=1) / r) ** 2)) if sym else R
def sculpt(o, body, f, masks=None):
    """f(R) → 바깥으로 밀 거리(m). masks(R) → {이름: 0~1} 색칠에 쓸 구역을 더한다. 끝나면 오목·볼록(cav), 높이(hgt)를 점에 적는다."""
    R = Relief(o, body); [setA(o, k, v) for k, v in R.w.items()]; [setA(o, k, v) for k, v in (masks(R) if masks else {}).items()]; d = f(R); P = R.P + R.N * d[:, None].astype(F32); setP(o, P); setA(o, "disp", d); E = edges(o); curv(o, P, E); log("조각 끝", "변위(mm)", (np.percentile(d, (1, 50, 99)) * 1000).round(1)); mem("조각"); return R
def curv(o, P, E):
    N = getN(o.data)
    for n, it in (("cav", 3), ("hgt", 40)): q = ((P - relax(P, E, it)) * N).sum(1); q = relax(q[:, None], E, 1)[:, 0]; setA(o, n, np.clip(q / (np.percentile(np.abs(q), 92) + 1e-9), -1.5, 1.5))

# ====================================================== 단단한 조각 ======================================================
def _part(o, bone, w=None):
    """PARTS에 넣는다. bone = 뼈 이름, 또는 w = {뼈: 점마다 무게}."""
    PARTS.append(o); n = len(o.data.vertices)
    for b, x in (w or {bone: np.ones(n)}).items():
        g = o.vertex_groups.new(name=b); [g.add([i], float(q), "REPLACE") for i, q in enumerate(np.broadcast_to(x, n)) if q > .003]
    return o
def horn(pts, r, bone, mat="horn", sides=8, n=3, flat=1., up=(0, 0, 1), sym=False, ridge=0., tip=.06):
    """휘고 뾰족한 관: 발톱, 이빨, 가시, 뿔. r = 점마다 반지름, flat = 단면의 옆 비율, ridge = 고리 마디 깊이. 점마다 t(뿌리 0 → 끝 1)를 적는다."""
    C, R = spline(pts, r, n); C, R = C.astype(float), R[:, 0]; U = unit(np.gradient(C, axis=0)); S = side_of(U, up); W = np.cross(U, S); P, F, A = [], [], []; m = len(C)
    for i in range(m):
        q = max(R[i], R.max() * tip) * (1 + ridge * (i % 2 - .5))
        for k in range(sides): a = 2 * math.pi * k / sides; P.append(C[i] + q * (S[i] * math.cos(a) * flat + W[i] * math.sin(a))); A.append(i / (m - 1))
    F = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(m - 1) for k in range(sides)]; P.append(C[-1] + U[-1] * R[-1] * .6); A.append(1); e = len(P) - 1; F += [((m - 1) * sides + k, (m - 1) * sides + (k + 1) % sides, e) for k in range(sides)]
    o = _part(obj(mat, P, F, mat, {"t": A}), bone)
    if sym: horn([my(p) for p in pts], r, flip(bone), mat, sides, n, flat, my(up), False, ridge, tip)
    return o
def eye(c, r, look, bone, sym=False, seg=20, glow=0., ring="EmitEye"):
    """눈알. t = 눈동자 축에서의 각도(0 가운데 → 1 뒤). glow > 0이면 홍채 둘레에 EmitEye 고리를 따로 둔다."""
    q = V(look).to_track_quat("Z", "Y").to_matrix(); P, F, A, X = [], [], [], []; n = seg // 2; co = []
    for i in range(n + 1):
        th = math.pi * i / n
        for k in range(seg): a = 2 * math.pi * k / seg; d = V((math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th))); P.append(V(c) + q @ d * r); A.append(i / n); co.append(d.x)
    F = [(i * seg + k, (i + 1) * seg + k, (i + 1) * seg + (k + 1) % seg, i * seg + (k + 1) % seg) for i in range(n) for k in range(seg)]; o = obj("eye", P, F, "eye", {"t": A, "ex": co}); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=r * 1e-3); bm.to_mesh(o.data); bm.free(); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); _part(o, bone)
    if glow:
        P = [V(c) + q @ V((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))) * r * 1.012 for t in (glow - .06, glow) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]; _part(obj("ring", P, [(k, (k + 1) % 16, 16 + (k + 1) % 16, 16 + k)[::-1] for k in range(16)], ring), bone)
    if sym: eye(my(c), r, my(look), flip(bone), False, seg, glow, ring)
def plate(tree, c, n, u, L, W, t, bone, mat="chitin", lift=.0, nu=8, nv=8, keel=0., shape=None, sym=False, inn=.35, off=0.):
    """몸을 따라 휘는 갑각판. tree = bvh(몸), c 가운데, n 바깥, u 길이 방향, L·W 길이·폭, t 두께, lift = 뒤 끝(-u)이 들리는 높이(겹침), keel = 가운데 등성이, shape(a) = 길이 자리 a(-1~1)의 폭 비율."""
    c, n = V(c), V(n).normalized(); u = V(u); u = (u - n * u.dot(n)).normalized(); v = n.cross(u); shape = shape or (lambda a: max(.12, 1 - abs(a) ** 2.6) ** .5); O, I_, A = [], [], []
    for i in range(nu + 1):
        a = -math.cos(math.pi * i / nu) * .999; w = shape(a)
        for j in range(nv + 1):
            b = -math.cos(math.pi * j / nv); q = c + u * (a * L / 2) + v * (b * w * W / 2); h, m, *_ = tree.ray_cast(q + n * L, -n, 3 * L); h, m = (h, m) if h else (q - n * W * abs(b) * .5, n); m = (m + n * .6).normalized(); e = max(0, 1 - max(abs(a), abs(b)) ** 6) ** .5; f = off + lift * (.5 - a / 2) ** 1.5
            O.append(h + m * (f + t * (.25 + .75 * e) + keel * max(0, 1 - abs(b) * 2.2) * e)); I_.append(h + m * (f - t * inn)); A.append(min(1., (a ** 4 + b ** 4) ** .25))
    k = (nu + 1) * (nv + 1); g = lambda i, j: i * (nv + 1) + j; F = [q for i in range(nu) for j in range(nv) for q in ((g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)), (k + g(i, j + 1), k + g(i + 1, j + 1), k + g(i + 1, j), k + g(i, j)))]
    rim = [g(i, 0) for i in range(nu)] + [g(nu, j) for j in range(nv)] + [g(i, nv) for i in range(nu, 0, -1)] + [g(0, j) for j in range(nv, 0, -1)]; F += [(a, k + a, k + b, b) for a, b in zip(rim, rim[1:] + rim[:1])]
    o = _part(obj("plate", O + I_, F, mat, {"t": A + [1.] * k}), bone)
    if sym: plate(tree, my(c), my(n), my(u), L, W, t, flip(bone), mat, lift, nu, nv, keel, shape, False, inn, off)
    return o
def membrane(ribs, rb, sag=.12, t=.002, nu=8, nv=4, mat="membrane", edge=.0):
    """갈비살 사이의 막. ribs = [[점들]…] 뿌리에서 끝으로, rb = 갈비마다 뼈 이름(또는 [(뼈, 0~1 자리까지)…]). 두 겹으로 닫힌다. sag = 바깥 가장자리가 파이는 비율."""
    G, A, Wt, E_ = [], [], [], []; m = len(ribs)
    C = [spline(r, [0] * len(r), 8)[0] for r in ribs]; at = lambda c, a: V(c[min(int(a * (len(c) - 1)), len(c) - 2)]).lerp(V(c[min(int(a * (len(c) - 1)), len(c) - 2) + 1]), a * (len(c) - 1) - min(int(a * (len(c) - 1)), len(c) - 2)); cols = [(i, j / nv) for i in range(m - 1) for j in range(nv)] + [(m - 2, 1.)]
    for i, f in cols:
        for k in range(nu + 1): a = k / nu * (1 - sag * 4 * f * (1 - f) * (k / nu)) * (1 - edge); G.append(at(C[i], a).lerp(at(C[i + 1], a), f)); A.append(k / nu); E_.append(abs(2 * f - 1)); Wt.append((i, f))
    q = len(cols); g = lambda c, k: c * (nu + 1) + k; F0 = [(g(c, k), g(c + 1, k), g(c + 1, k + 1), g(c, k + 1)) for c in range(q - 1) for k in range(nu)]; N = [V((0, 0, 0)) for _ in G]
    for f in F0:
        x = (G[f[2]] - G[f[0]]).cross(G[f[3]] - G[f[1]]).normalized()
        for i in f: N[i] += x
    N = [x.normalized() for x in N]; K = len(G); P = [p + n * t / 2 for p, n in zip(G, N)] + [p - n * t / 2 for p, n in zip(G, N)]; F = F0 + [tuple(K + i for i in f[::-1]) for f in F0]; rim = [g(c, 0) for c in range(q - 1)] + [g(q - 1, k) for k in range(nu)] + [g(c, nu) for c in range(q - 1, 0, -1)] + [g(0, k) for k in range(nu, 0, -1)]; F += [(b, a, K + a, K + b) for a, b in zip(rim, rim[1:] + rim[:1])]
    w = {}
    for r in range(m):
        x = np.array([(1 - f) if i == r else f if i + 1 == r else 0 for i, f in Wt] * 2)
        w[rb[r]] = w.get(rb[r], 0) + x
    return _part(obj("membrane", P, F, mat, {"t": A * 2, "rib": E_ * 2}), None, w)

# ---------- 자란 갑각(군체): 몸에 투사하지 않고 제 모양을 가진 단단한 판. 뼈 하나에 고정이라 늘어나지 않는다 ----------
class Shell:
    """shell()이 돌려주는 것. at(a, b) → (겉면 점, 바깥 방향). a = 길이 자리 -1~1, b = 폭 자리 -1~1."""
    def at(s, a, b):
        i = min(max(int(np.searchsorted(s.A, a, "right")) - 1, 0), len(s.A) - 2); j = min(max(int(np.searchsorted(s.B, b, "right")) - 1, 0), len(s.B) - 2); u = (a - s.A[i]) / (s.A[i + 1] - s.A[i]); v = (b - s.B[j]) / (s.B[j + 1] - s.B[j]); G, N = s.G, s.N
        q = lambda X: X[i, j] + (X[i + 1, j] - X[i, j]) * u + (X[i + 1, j + 1] - X[i + 1, j]) * v if u >= v else X[i, j] + (X[i, j + 1] - X[i, j]) * v + (X[i + 1, j + 1] - X[i, j + 1]) * u; return q(G), unit(q(N))
def _face(o, N):
    """열린 조각의 앞면을 바깥 방향 N(점마다)에 맞춘다."""
    me = o.data; T = tris(me); P = getP(o)[T]; f = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    if (f * arr(N)[T].mean(1)).sum() < 0: me.flip_normals()
    return o
def shell(rows, bone, t=.012, nu=8, nv=6, keel=0., lift=0., bead=.25, inner=False, sym=False, mat="shell", tooth=0., pw=5., lip=True):
    """갑각판. rows = [(등줄기 점, 바깥 방향, 반폭 m, 휜 반지름 m)…] 뿌리에서 끝으로. 단면은 반지름만큼 휜 활이라 팔다리를 감싼다.
    t 두께, keel 가운데 등성이, lift 끝이 들리는 높이(다음 판 위에 겹친다), bead 테두리가 도톰한 정도, inner = 안쪽 면까지(등껍질처럼 속이 보이는 판), tooth = 가장자리 톱니, lip=False면 안쪽 입술을 빼 면을 아낀다(몸에 바짝 붙은 판)."""
    C, X = spline([r_[0] for r_ in rows], [(*V(r_[1]).normalized(), r_[2], r_[3]) for r_ in rows], 10); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); L = L / L[-1] * 2 - 1; A = -np.cos(np.pi * np.arange(nu + 1) / nu) * .5 + np.linspace(-1, 1, nu + 1) * .5; B = -np.cos(np.pi * np.arange(nv + 1) / nv) * .4 + np.linspace(-1, 1, nv + 1) * .6; I = lambda Y: np.stack([np.interp(A, L, Y[:, i]) for i in range(Y.shape[1])], 1)
    c, x = I(C), I(X); U = unit(np.gradient(c, axis=0)); n = x[:, :3]; n = unit(n - U * (n * U).sum(1, keepdims=True)); S = np.cross(U, n); w, R = x[:, 3], np.maximum(x[:, 4], x[:, 3] / 2.6); w = w * (1 + tooth * np.cos(np.arange(nu + 1) * np.pi)); th = B[None] * (w / R)[:, None]; rad_ = n[:, None] * np.cos(th)[..., None] + S[:, None] * np.sin(th)[..., None]; G = c[:, None] - n[:, None] * R[:, None, None] + rad_ * R[:, None, None]
    e = (np.abs(A)[:, None] ** pw + np.abs(B)[None] ** pw) ** (1 / pw); h = t * np.clip(1 - np.clip(e, 0, 1) ** 8, 0, 1) ** .5 * .6 + t * bead * np.exp(-((e - .88) / .10) ** 2) + keel * np.clip(1 - np.abs(B)[None] * 2.4, 0, 1) * np.clip(1 - np.abs(A)[:, None] ** 6, 0, 1) + lift * (np.clip(A * .5 + .5, 0, 1) ** 2)[:, None]
    O = G + rad_ * h[..., None]; dn = G + rad_ * (h - t * (.55 + .45 * (1 - np.clip(e, 0, 1) ** 4)))[..., None]; k = (nu + 1) * (nv + 1); g = lambda i, j: i * (nv + 1) + j; F = [q for i in range(nu) for j in range(nv) for q in ((g(i, j), g(i + 1, j), g(i + 1, j + 1)), (g(i, j), g(i + 1, j + 1), g(i, j + 1)))]
    rim = [g(i, 0) for i in range(nu)] + [g(nu, j) for j in range(nv)] + [g(i, nv) for i in range(nu, 0, -1)] + [g(0, j) for j in range(nv, 0, -1)]; F += [q for a, b in zip(rim, rim[1:] + rim[:1]) for q in ((b, a, k + a), (b, k + a, k + b))]; ps, qs = np.repeat(A, nv + 1), np.tile(B, nu + 1); P = np.concatenate([O.reshape(-1, 3), dn.reshape(-1, 3)]); N = np.concatenate([rad_.reshape(-1, 3), rad_.reshape(-1, 3) * .2]); pa, pb = np.concatenate([ps, np.sign(ps) * np.maximum(np.abs(ps), .99)]), np.tile(qs, 2)
    if inner: F += [q for i in range(nu) for j in range(nv) for q in ((k + g(i, j), k + g(i + 1, j + 1), k + g(i + 1, j)), (k + g(i, j), k + g(i, j + 1), k + g(i + 1, j + 1)))]; pa, pb = np.concatenate([ps, ps]), np.tile(qs, 2)
    elif lip:                                                                            # 안쪽으로 접힌 입술만
        P = np.concatenate([P, (c[:, None] * .3 + G * .7 - rad_ * t * 1.6).reshape(-1, 3)]); N = np.concatenate([N, N[k:]]); pa, pb = np.concatenate([pa, pa[k:]]), np.concatenate([pb, pb[k:]]); F += [q for a, b in zip(rim, rim[1:] + rim[:1]) for q in ((k + b, k + a, 2 * k + a), (k + b, 2 * k + a, 2 * k + b))]
    hw = np.tile(np.repeat(w, nv + 1), len(P) // k); use = np.unique(np.array(F)); new = np.full(len(P), -1); new[use] = np.arange(len(use)); F = [tuple(int(new[i]) for i in f) for f in F]; P, N, pa, pb, hw = P[use], N[use], pa[use], pb[use], hw[use]; m = arr((1, -1, 1))
    def one(sg, bn): q = arr(P) * (m if sg < 0 else 1); o = obj("shell", q, [f[::sg] for f in F], mat, {"pu": pa, "pv": pb, "hw": hw, "t": np.clip((np.abs(pa) ** pw + np.abs(pb) ** pw) ** (1 / pw), 0, 1)}); f0 = o.data.polygons[0]; vn = V(f0.normal); (o.data.flip_normals() if vn.dot(V(N[F[0][0]] * (m if sg < 0 else 1))) < 0 else None); return _part(o, bn)
    s = Shell(); s.A, s.B, s.G, s.N, s.bone, s.sym = A, B, O, rad_, bone, sym; s.o = one(1, bone); s.o2 = one(-1, flip(bone)) if sym else None
    return s
def shell_on(bone, rows, out, **kw):
    """뼈를 따라가는 갑각판. rows = [(뼈 위의 자리 0~1(넘어도 된다), 뼈에서 떨어진 거리, 반폭, 휜 반지름)…], out = 판이 보는 방향."""
    a, b = BONES[bone][1], BONES[bone][2]; u = (b - a).normalized(); n = V(out); n = (n - u * n.dot(u)).normalized(); return shell([(a + (b - a) * s + n * d, n, w, r) for s, d, w, r in rows], bone, **kw)
def _glow(sh, P, N, F, mat):
    for sg, bn in ((1, sh.bone),) + (((-1, flip(sh.bone)),) if sh.sym else ()): m = arr((1, sg, 1)); o = _face(obj("glow", arr(P) * m, F, mat), arr(N) * m); _part(o, bn)
def glow_line(sh, pts, w=.004, mat="EmitTeal", n=5, up=.0012):
    """갑각 위의 빛나는 줄. pts = [(a, b)…] 판 위의 자리. 양 끝이 가늘어진다."""
    C = spline([(a, b, 0) for a, b in pts], [0] * len(pts), n)[0]; q = [sh.at(float(a), float(b)) for a, b, _ in C]; P0, N0 = arr([p for p, _ in q]), arr([v for _, v in q]); T = unit(np.gradient(P0, axis=0)); S = unit(np.cross(N0, T)); m = len(C); k = w * np.clip(np.sin(np.pi * (np.arange(m) + .35) / (m - .3)), .15, 1)[:, None] ** .5; P = np.concatenate([P0 + S * k + N0 * up * .5, P0 + N0 * up * 2, P0 - S * k + N0 * up * .5]); F = [f for i in range(m - 1) for c in (0, m) for f in ((c + i, c + i + 1, c + m + i + 1, c + m + i),)]; _glow(sh, P, np.tile(N0, (3, 1)), F, mat)
def glow_vein(sh, a0, a1, c, w=.0035, mat="EmitTeal", both=False, n=16, up=.0016, seed=1):
    """갑각 틈으로 새는 빛. 판 위의 곡선 b = c[0] + c[1]a + c[2]a² (a0~a1)를 따라 굵기가 변하고 양 끝이 사라진다. carapace 재질이 그 둘레를 어두운 틈과 옅은 빛 번짐으로 칠한다. both = 가운데 등성이 양쪽에 하나씩. 판 하나에 한 줄(또는 한 쌍)."""
    for o in (sh.o, sh.o2):
        if o: [setA(o, k, v) for k, v in dict(v0=c[0], v1=c[1], v2=c[2], va=a0, vb=a1, vs=float(both), vm=1., vc=float(mat == "EmitViolet")).items()]
    f = lambda a: c[0] + c[1] * a + c[2] * a * a; r = np.random.default_rng(seed); ph = r.random(3) * 6.283
    for sg in ((1, -1) if both else (1,)):
        u = np.linspace(.04, .96, 400); a = a0 + (a1 - a0) * u; i = np.searchsorted(sh.A, a, "right") - 1; bb = sg * f(a); j = np.searchsorted(sh.B, bb, "right") - 1; i, j = np.clip(i, 0, len(sh.A) - 2), np.clip(j, 0, len(sh.B) - 2); d = (a - sh.A[i]) / (sh.A[i + 1] - sh.A[i]) >= (bb - sh.B[j]) / (sh.B[j + 1] - sh.B[j]); cr = np.nonzero((np.diff(i) != 0) | (np.diff(j) != 0) | (np.diff(d.astype(int)) != 0))[0]      # 판의 면이 꺾이는 자리마다 점을 둬야 빛줄기가 판 속으로 잠기지 않는다
        ix = [0]
        for x in sorted(set(cr.tolist()) | set(np.linspace(0, 399, max(4, n // 2) + 1).astype(int).tolist())):
            if x - ix[-1] >= 6: ix.append(x)
        ix[-1] = 399; u, a = u[ix], a[ix]; q = [sh.at(float(x), float(sg * f(x))) for x in a]; P0, N0 = arr([p for p, _ in q]), arr([v for _, v in q]); T = unit(np.gradient(P0, axis=0)); S = unit(np.cross(N0, T)); k = w * (4 * u * (1 - u)) ** .8 * (.72 + .28 * np.sin(u * 9 + ph[0]) + .20 * np.sin(u * 21 + ph[1])); k = np.maximum(k, w * .06)[:, None]; m = len(u)
        _glow(sh, np.concatenate([P0 + S * k + N0 * up, P0 - S * k + N0 * up]), np.tile(N0, (2, 1)), [(i, i + 1, m + i + 1, m + i) for i in range(m - 1)], mat)
def glow_dots(sh, pts, r=.006, mat="EmitTeal", up=.0012, k=6):
    """갑각 위의 빛점들. pts = [(a, b) 또는 (a, b, 크기 배율)…]."""
    P, N, F = [], [], []
    for q in pts:
        p, n = sh.at(q[0], q[1]); z = q[2] if len(q) > 2 else 1; e = unit(np.cross(n, (.3, .2, .9))); f = np.cross(n, e); i = len(P); P += [p + n * (up + r * z * .35)] + [p + n * up * .4 + (e * math.cos(2 * math.pi * j / k) + f * math.sin(2 * math.pi * j / k)) * r * z for j in range(k)]; N += [n] * (k + 1); F += [(i, i + 1 + j, i + 1 + (j + 1) % k) for j in range(k)]
    _glow(sh, P, N, F, mat)

# ====================================================== 재질 ======================================================
class Sh:
    """셰이더 노드를 식처럼 쓴다. 값은 노드 출력이거나 수."""
    def __init__(s, m): m.use_nodes = True; s.nt = m.node_tree; s.nt.nodes.clear(); g = s.n("ShaderNodeNewGeometry"); s.P, s.N = g.outputs["Position"], g.outputs["Normal"]; s.memo = {}
    def n(s, t, **k):
        x = s.nt.nodes.new(t); [setattr(x, a, b) for a, b in k.items()]; return x
    def l(s, v, i): s.nt.links.new(v, i) if hasattr(v, "node") else setattr(i, "default_value", v)
    def m(s, op, a, b=0.): x = s.n("ShaderNodeMath", operation=op); s.l(a, x.inputs[0]); s.l(b, x.inputs[1]); return x.outputs[0]
    def add(s, *a):
        r = a[0]
        for b in a[1:]: r = s.m("ADD", r, b)
        return r
    def mul(s, *a):
        r = a[0]
        for b in a[1:]: r = s.m("MULTIPLY", r, b)
        return r
    def inv(s, a): return s.m("SUBTRACT", 1., a)
    def clamp(s, a, lo=0., hi=1.): return s.m("MINIMUM", s.m("MAXIMUM", a, lo), hi)
    def ramp(s, v, a, b):
        """a에서 0, b에서 1(a > b면 거꾸로)."""
        x = s.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); s.l(v, x.inputs[0]); x.inputs[1].default_value, x.inputs[2].default_value = min(a, b), max(a, b); x.inputs[3].default_value, x.inputs[4].default_value = (0, 1) if a < b else (1, 0); return x.outputs[0]
    def mix(s, t, a, b):
        x = s.n("ShaderNodeMix", data_type="RGBA"); s.l(t, x.inputs[0]); [s.l(c if hasattr(c, "node") else (*c, 1), x.inputs[i]) for c, i in ((a, 6), (b, 7))]; return x.outputs[2]
    def fmix(s, t, a, b): return s.add(s.mul(a, s.inv(t)), s.mul(b, t))
    def scale(s, c, k): x = s.n("ShaderNodeVectorMath", operation="SCALE"); s.l(c if hasattr(c, "node") else tuple(c), x.inputs[0]); s.l(k, x.inputs["Scale"]); return x.outputs[0]
    def attr(s, n):
        if n not in s.memo: s.memo[n] = s.n("ShaderNodeAttribute", attribute_name=n).outputs["Fac"]
        return s.memo[n]
    def pos(s, st, off=0.): x = s.n("ShaderNodeMapping"); x.inputs["Scale"].default_value = st; x.inputs["Location"].default_value = (off, off * .7, off * 1.3); s.l(s.P, x.inputs[0]); return x.outputs[0]
    def noise(s, size, det=5, st=(1, 1, 1), dist=0., rough=.6, off=0.):
        """덩어리 크기 size(m)의 잡음 0~1(가운데 .5)."""
        x = s.n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = 1; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = rough; x.inputs["Distortion"].default_value = dist; s.l(s.pos(tuple(a / size for a in st), off), x.inputs["Vector"]); return x.outputs[0]
    def cell(s, size, warp=.25, st=(1, 1, 1)):
        """세포 무늬: (가장자리까지 거리 0~.5쯤, 칸 난수, 가운데까지 거리)."""
        q = s.pos(tuple(a / size for a in st)); w = s.n("ShaderNodeTexNoise"); w.inputs["Scale"].default_value = 1.7; s.l(q, w.inputs["Vector"]); v = s.n("ShaderNodeVectorMath", operation="MULTIPLY_ADD"); s.l(w.outputs["Color"], v.inputs[0]); v.inputs[1].default_value = (warp,) * 3; s.l(q, v.inputs[2]); R = []
        for f in ("DISTANCE_TO_EDGE", "F1"): x = s.n("ShaderNodeTexVoronoi", feature=f); x.inputs["Scale"].default_value = 1; s.l(v.outputs[0], x.inputs["Vector"]); R.append(x)
        c = s.n("ShaderNodeSeparateColor"); s.l(R[1].outputs["Color"], c.inputs[0]); return R[0].outputs["Distance"], c.outputs[0], R[1].outputs["Distance"]
    def var(s, t, a): return s.mul(s.m("SUBTRACT", t, .5), a)                              # 잡음(0~1)을 -a/2 ~ a/2로

# 각 재질은 (색, 거칠기, 높이 m)를 돌려준다. u = 무늬 크기 배율(큰 짐승은 키운다). 색은 sRGB 0~255.
def k_hide(s, base, alt, dark=None, light=None, rough=.72, u=1., grain=.006, spots=.5, patch=.16, wet=0.):
    """가죽: 잔 알갱이 비늘, 모공, 엇갈린 잔주름. base·alt가 얼룩으로 섞이고 dark는 반점, light는 밝은 알갱이."""
    b, a = lin(base), lin(alt); d = lin(dark or tuple(v * .4 for v in base)); w = lin(light or tuple(min(255, v * 1.35) for v in base)); e, r, c = s.cell(grain * u); e2, r2, _ = s.cell(grain * 3.3 * u, .5); big, mid, fine, pore = s.noise(patch * u, 5, dist=.8), s.noise(.05 * u, 6, off=3), s.noise(.008 * u, 5), s.noise(.0016 * u, 2)
    col = s.mix(s.ramp(s.add(big, s.var(mid, .5)), .42, .60), b, a); sp = s.mul(s.ramp(s.noise(.045 * u, 4, dist=1.2, off=11), .56, .66), s.ramp(s.noise(.4 * u, 2, off=5), .4, .6), spots); col = s.mix(sp, col, d)
    col = s.mix(s.mul(s.ramp(r, .55, 1.), .30), col, w); col = s.mix(s.mul(s.ramp(e, .11, .02), s.ramp(mid, .35, .65), .42), col, d); col = s.mix(s.mul(s.ramp(e2, .05, .0), .22), col, d); col = s.scale(col, s.add(1., s.var(fine, .55), s.var(mid, .5), s.var(r2, .25)))
    h = s.add(s.mul(s.ramp(e, .0, .22), .00055 * u), s.mul(s.ramp(e2, .0, .10), .0007 * u), s.var(fine, .0009 * u), s.var(pore, .00025 * u)); return col, s.add(rough, s.var(fine, .25), s.var(mid, .2), -.3 * wet), h
def k_scale(s, base, alt, dark=None, light=None, rough=.6, u=1., grain=.016, patch=.16):
    """겹비늘·각질 조각: 조각마다 색이 조금씩 다르고 가장자리가 닳아 밝다."""
    b, a = lin(base), lin(alt); d = lin(dark or tuple(v * .3 for v in base)); w = lin(light or tuple(min(255, v * 1.5) for v in base)); e, r, c = s.cell(grain * u, .35); big, mid, fine = s.noise(patch * u, 5, dist=.8), s.noise(.03 * u, 6), s.noise(.004 * u, 4)
    col = s.mix(s.ramp(s.add(big, s.var(r, .25)), .44, .56), b, a); col = s.scale(col, s.add(1., s.var(r, .6), s.var(mid, .5), s.var(fine, .5))); col = s.mix(s.mul(s.ramp(e, .10, .18), s.ramp(e, .32, .18), s.ramp(mid, .4, .6), .5), col, w); col = s.mix(s.mul(s.ramp(e, .09, .02), .85), col, d)
    h = s.add(s.mul(s.ramp(e, .0, .16), .0016 * u), s.mul(s.ramp(e, .1, .5), .0012 * u), s.var(fine, .0006 * u), s.var(mid, .0010 * u)); return col, s.add(rough, s.var(fine, .3), s.mul(s.ramp(e, .1, .02), .2)), h
def k_chitin(s, base, alt, edge=None, dark=None, rough=.34, u=1., patch=.12, wear=.6):
    """갑각: 자란 줄, 얕은 곰보, 닳은 가장자리(조각의 t가 1인 곳). 젖은 듯 반들거린다."""
    b, a = lin(base), lin(alt); d = lin(dark or tuple(v * .25 for v in base)); w = lin(edge or tuple(min(255, v * 1.6) for v in base)); big, mid, fine = s.noise(patch * u, 6, dist=1.), s.noise(.03 * u, 6), s.noise(.003 * u, 4); t = s.attr("t"); g = s.m("SINE", s.add(s.mul(t, 6.283 * 7), s.var(mid, 7.), s.var(big, 9.))); pit = s.cell(.005 * u, .3)[2]; scr = s.noise(.02 * u, 5, (1, 7, 7), .5)
    col = s.mix(s.ramp(s.add(big, s.var(mid, .6)), .4, .62), b, a); col = s.scale(col, s.add(1., s.mul(g, .10), s.var(fine, .5), s.var(mid, .6))); ed = s.ramp(s.add(t, s.var(mid, .25)), .80, .97); col = s.mix(s.mul(ed, wear), col, w); col = s.mix(s.mul(s.ramp(scr, .62, .70), .35 * wear), col, w); col = s.mix(s.mul(s.ramp(pit, .22, .10), .4), col, d)
    h = s.add(s.mul(g, .00035 * u), s.mul(s.ramp(pit, .08, .30), .0007 * u), s.var(mid, .0022 * u), s.var(fine, .0003 * u), s.mul(s.ramp(scr, .60, .72), -.0005 * u)); return col, s.add(rough, s.var(mid, .35), s.var(fine, .15), s.mul(ed, .18)), h
def k_carapace(s, base=(128, 20, 26), alt=(66, 10, 18), edge=(196, 174, 136), dark=(26, 6, 10), rough=.27, u=1., ribs=7, rings=10, rim=.80, wear=.5):
    """shell()용 갑각: 부챗살 골, 자란 테, 또렷한 뼈색 테두리와 그 안쪽의 가는 골. 뿌리는 어둡고 끝으로 갈수록 진홍. 옻칠처럼 반들거린다."""
    a, b = s.attr("pu"), s.attr("pv"); ab = lambda v: s.m("ABSOLUTE", v); t = s.m("POWER", s.add(s.m("POWER", ab(a), 5.), s.m("POWER", ab(b), 5.)), .2); big, mid, fine = s.noise(.10 * u, 6, dist=1.), s.noise(.022 * u, 6), s.noise(.0028 * u, 4); tn = s.add(t, s.var(mid, .05), s.var(big, .05)); R_ = s.ramp(tn, rim, rim + .035); G_ = s.ramp(ab(s.m("SUBTRACT", tn, rim - .035)), .035, .008); inn = s.inv(R_)
    rb = s.m("SINE", s.add(s.mul(b, math.pi * ribs), s.var(mid, .9))); rg = s.m("SINE", s.add(s.mul(a, math.pi * rings), s.mul(b, b, 5.), s.var(mid, 3.), s.var(big, 4.))); pit = s.cell(.0065 * u, .3)[2]; scr = s.noise(.018 * u, 5, (1, 6, 6), .5, off=4); st = s.noise(.0045 * u, 4, (1, 1, .25), .3)
    col = s.mix(s.ramp(s.add(s.mul(a, -.22), big, s.var(mid, .35)), .38, .66), lin(base), lin(alt)); col = s.scale(col, s.add(1., s.mul(rb, .24), s.mul(rg, .07), s.var(fine, .35), s.var(mid, .5))); col = s.mix(s.mul(s.ramp(pit, .20, .08), .45), col, lin(dark)); col = s.mix(s.mul(s.ramp(scr, .64, .70), .30 * wear), col, lin(edge)); bn = s.scale(s.mix(s.ramp(t, 1., .84), lin(edge), lin(tuple(v * .55 for v in edge))), s.add(1., s.var(st, .7), s.var(fine, .4), s.var(mid, .4))); col = s.mix(R_, col, bn); col = s.mix(s.mul(G_, .85), col, lin(dark))
    h = s.add(s.mul(rb, inn, .0011 * u), s.mul(rg, inn, .00035 * u), s.mul(G_, -.0022 * u), s.mul(R_, .0009 * u), s.mul(s.ramp(pit, .06, .26), .0005 * u), s.var(mid, .0014 * u), s.var(fine, .00022 * u), s.mul(R_, s.var(st, .0007 * u))); y = s.fmix(s.attr("vs"), b, ab(b)); f = s.add(s.attr("v0"), s.mul(s.attr("v1"), a), s.mul(s.attr("v2"), a, a)); q = s.m("DIVIDE", s.m("SUBTRACT", a, s.attr("va")), s.m("SUBTRACT", s.attr("vb"), s.attr("va"))); tp = s.mul(s.clamp(s.mul(q, s.inv(q), 4.)), s.attr("vm")); dv = s.add(s.mul(ab(s.m("SUBTRACT", y, f)), s.attr("hw")), s.var(mid, .010 * u), s.var(fine, .002 * u)); halo = s.mul(s.ramp(dv, .021 * u, .001 * u), s.ramp(tp, .0, .7), s.add(.62, s.var(big, .8))); crk = s.mul(s.ramp(dv, .0085 * u, .0045 * u), s.ramp(tp, .02, .30))      # glow_vein 둘레
    col = s.mix(s.mul(halo, .42), col, s.mix(s.attr("vc"), lin((34, 150, 136)), lin((104, 58, 176)))); col = s.mix(s.mul(crk, .85), col, lin((8, 16, 18))); h = s.add(h, s.mul(crk, -.0024 * u)); w_ = (wear - .5) * 2
    return col, s.add(rough, s.var(mid, .22), s.var(fine, .10), s.mul(R_, .22 - .10 * max(w_, 0)), s.mul(G_, .25), s.var(big, .34 * max(w_, 0)), s.mul(s.ramp(scr, .60, .70), .16 * max(w_, 0))), h
def k_muscle(s, base=(104, 32, 32), alt=(44, 12, 18), light=(158, 92, 78), rough=.34, u=1., patch=.14):
    """드러난 힘살: 조각할 때 masks가 적은 fib(결의 높이 0~1)를 따라 밝은 힘줄과 어두운 골이 갈린다. 젖어 반들거린다. masks 보기: fib=sm(-.7, .8, R.fiber(.012, 14, 2, 3))."""
    f = s.attr("fib"); big, mid, fine = s.noise(patch * u, 4, dist=.7), s.noise(.025 * u, 5), s.noise(.0030 * u, 4); col = s.mix(s.ramp(s.add(f, s.var(mid, .3)), .18, .62), lin(alt), lin(base)); col = s.mix(s.mul(s.ramp(s.add(f, s.var(mid, .5)), .72, 1.02), s.ramp(big, .40, .62), .75), col, lin(light)); col = s.scale(col, s.add(1., s.var(big, .7), s.var(fine, .35)))
    return col, s.add(rough, s.var(mid, .22), s.var(fine, .14)), s.add(s.var(mid, .0007 * u), s.var(fine, .00028 * u))
def k_flesh(s, base=(120, 44, 40), alt=(74, 22, 26), rough=.28, u=1.):
    """젖은 속살: 결, 핏줄, 침 광택."""
    b, a = lin(base), lin(alt); big, fib, fine = s.noise(.04 * u, 5, dist=1.), s.noise(.012 * u, 5, (.35, 1, 1), .6), s.noise(.003 * u, 4); e, r, _ = s.cell(.018 * u, .9); col = s.mix(s.ramp(big, .38, .62), b, a); v = s.ramp(e, .05, .0); col = s.mix(s.mul(v, .5), col, lin((66, 16, 34))); col = s.scale(col, s.add(1., s.var(fib, .8), s.var(fine, .4)))
    return col, s.add(rough, s.var(big, .3), s.var(fine, .2)), s.add(s.var(fib, .0022 * u), s.mul(v, .0006 * u), s.var(fine, .0004 * u))
def k_horn(s, base=(92, 76, 58), tip=(34, 28, 24), rough=.45, u=1., st=(1, 1, 1)):
    """각질·발톱·뿔: 뿌리는 때 끼고 거칠고, 끝은 짙고 닳아 반들거린다."""
    t = s.attr("t"); mid, fine = s.noise(.012 * u, 6, st, .4), s.noise(.0025 * u, 4); g = s.m("SINE", s.add(s.mul(t, 60.), s.var(mid, 9.))); col = s.mix(s.ramp(s.add(t, s.var(mid, .5)), .25, .8), lin(base), lin(tip)); col = s.scale(col, s.add(1., s.var(mid, 1.1), s.var(fine, .6), s.mul(g, .07))); col = s.mix(s.mul(s.ramp(t, .22, .0), .7), col, lin(tuple(v * .35 for v in base))); col = s.mix(s.mul(s.ramp(fine, .62, .72), .3), col, lin((168, 150, 120)))
    return col, s.add(rough, s.var(mid, .35), s.mul(s.ramp(t, .4, .0), .25)), s.add(s.mul(g, .00025 * u), s.var(mid, .0016 * u), s.var(fine, .0004 * u))
def k_tooth(s, base=(196, 178, 140), root=(92, 58, 34), rough=.3, u=1.):
    t = s.attr("t"); mid, fine = s.noise(.008 * u, 5, dist=.5), s.noise(.002 * u, 3); col = s.mix(s.ramp(s.add(t, s.var(mid, .4)), .45, .05), lin(base), lin(root)); col = s.scale(col, s.add(1., s.var(mid, .5), s.var(fine, .3))); return col, s.add(rough, s.var(mid, .3)), s.add(s.var(mid, .0008 * u), s.var(fine, .0002 * u))
def k_membrane(s, base=(120, 74, 52), alt=(70, 40, 34), vein=(56, 20, 22), rough=.5, u=1., bands=None):
    """막: 갈라지는 핏줄, 가장자리는 얇고 어둡다. bands = (색, 줄 수): 경고 무늬."""
    t = s.attr("t"); big, fine, fib = s.noise(.06 * u, 5, dist=.8), s.noise(.004 * u, 4), s.noise(.02 * u, 5, (1, 1, .3), .8); e = s.cell(.035 * u, 1.1)[0]; e2 = s.cell(.012 * u, 1.)[0]; v = s.clamp(s.add(s.ramp(e, .05, .0), s.mul(s.ramp(e2, .05, .0), .5))); col = s.mix(s.ramp(s.add(t, s.var(big, .7)), .3, .9), lin(base), lin(alt))
    if bands: col = s.mix(s.mul(s.ramp(s.m("SINE", s.add(s.mul(t, 6.283 * bands[1]), s.var(big, 5.))), .1, .7), .8), col, lin(bands[0]))
    col = s.scale(s.mix(s.mul(v, .65), col, lin(vein)), s.add(1., s.var(fine, .5), s.var(fib, .6))); return col, s.add(rough, s.var(fine, .3)), s.add(s.mul(v, .0009 * u), s.var(fib, .0014 * u), s.var(fine, .0003 * u))
def k_eye(s, iris=(176, 112, 28), pupil=(6, 5, 5), white=(46, 34, 26), slit=.35, u=1.):
    """눈알: 세로로 찢어진 눈동자, 결이 있는 홍채, 어두운 흰자."""
    t, x = s.attr("t"), s.m("ABSOLUTE", s.attr("ex")); fib = s.noise(.0016 * u, 5, dist=1.); col = s.mix(s.ramp(t, .30, .35), s.scale(s.mix(s.ramp(t, .10, .30), lin(iris), lin(tuple(v * .35 for v in iris))), s.add(1., s.var(fib, 1.6))), lin(white)); p = s.mul(s.ramp(s.add(x, s.mul(t, slit * .5)), slit * .62, slit * .5), s.ramp(t, .27, .24)); return s.mix(p, col, lin(pupil)), .06, s.var(fib, 0.)
KIND = {k[2:]: f for k, f in list(globals().items()) if k.startswith("k_")}; MATS = {}; AOS = [1.]      # AOS: 가림 거리 배율(큰 짐승은 키운다)
def layer(kind, mask=None, **kw):
    """재질 한 겹. mask = 조각할 때 적은 구역 이름(없으면 바닥 겹)."""
    return kind, mask, kw
def layers(mat, L, dust=None, dust_z=(.0, .5), cavity=.75, edge=.35):
    """재질 mat을 겹겹이 쌓는다. dust = (색, 세기): 등과 발치에 앉는 흙먼지, dust_z = 짙은 높이~없어지는 높이. cavity = 골에 끼는 어둠, edge = 솟은 곳이 닳은 정도."""
    MATS[mat] = dict(L=L, dust=dust, dz=dust_z, cavity=cavity, edge=edge)
EMIT = dict(EmitTeal=((110, 235, 215), 6), EmitViolet=((170, 110, 255), 6), EmitEye=((255, 170, 60), 3))
def build_mats():
    """재질 노드를 만든다. {이름: (use(종류), 굽는 칸)}."""
    U = {}
    for m in bpy.data.materials:
        if m.name.startswith("st_") or m.name == "clay": continue
        if m.name in EMIT:
            c, e = EMIT[m.name]; s = Sh(m); b = s.n("ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*lin(c), 1); b.inputs["Emission Strength"].default_value = e; s.l(b.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0]); continue
        q = MATS.get(m.name) or dict(L=[(m.name if m.name in ("tooth", "membrane", "eye", "flesh") else "horn", None, {})], dust=None, dz=(0, .5), cavity=.4, edge=.2); s = Sh(m); col = None
        for kind, mask, kw in q["L"]:
            c, r, h = KIND[kind](s, **kw)
            if col is None: col, ro, he = c, r, h; continue
            k = s.attr(mask); k = s.ramp(s.add(k, s.var(s.noise(.02 * AOS[0], 4, off=9), .5)), .30, .70); col, ro, he = s.mix(k, col, c), s.fmix(k, ro, r), s.fmix(k, he, h)
        ao = s.n("ShaderNodeAmbientOcclusion", samples=12); ao.inputs["Distance"].default_value = .10 * AOS[0]; A = ao.outputs["AO"]; is_eye = q["L"][0][0] == "eye"
        if not is_eye:
            cv, hg, nz = s.attr("cav"), s.attr("hgt"), s.noise(.03 * AOS[0], 5, off=21); low = s.clamp(s.add(s.ramp(cv, -.05, -1.1), s.mul(s.ramp(hg, -.1, -1.2), .6))); up = s.clamp(s.add(s.mul(s.ramp(cv, .2, 1.2), .8), s.mul(s.ramp(hg, .3, 1.3), .5)))
            col = s.mix(s.mul(low, q["cavity"]), col, s.scale(col, .22)); col = s.mix(s.mul(s.ramp(A, .75, .2), .55), col, s.scale(col, .25)); col = s.mix(s.mul(up, s.ramp(nz, .35, .6), q["edge"]), col, s.scale(col, 1.9))
            if q["dust"]:
                dc, da = q["dust"]; sp, pz = s.n("ShaderNodeSeparateXYZ"), s.n("ShaderNodeSeparateXYZ"); s.l(s.N, sp.inputs[0]); s.l(s.P, pz.inputs[0]); k = s.add(s.mul(s.ramp(sp.outputs[2], .15, .95), .55), s.mul(s.ramp(pz.outputs[2], q["dz"][1], q["dz"][0]), .9))
                k = s.clamp(s.mul(k, s.ramp(s.add(nz, s.var(s.noise(.2 * AOS[0], 5, off=2), .8)), .34, .64), da, s.add(.65, s.mul(low, .6))), 0., .9); col = s.mix(k, col, lin(dc)); ro = s.fmix(k, ro, .92)
        ro = s.clamp(ro, .05 if is_eye else .12, .97); orm = s.n("ShaderNodeCombineColor"); s.l(s.add(s.mul(A, .85), .15), orm.inputs[0]); s.l(ro, orm.inputs[1]); orm.inputs[2].default_value = 0
        bp = s.n("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1; bp.inputs["Distance"].default_value = 1; s.l(he, bp.inputs["Height"]); b = s.n("ShaderNodeBsdfPrincipled"); s.l(col, b.inputs["Base Color"]); s.l(ro, b.inputs["Roughness"]); s.l(bp.outputs[0], b.inputs["Normal"]); em, out = s.n("ShaderNodeEmission"), s.n("ShaderNodeOutputMaterial"); s.l(b.outputs[0], out.inputs[0]); tx = s.n("ShaderNodeTexImage"); s.nt.nodes.active = tx
        def use(kind, s=s, b=b, em=em, out=out, col=col, orm=orm):
            if kind == "normal": s.l(b.outputs[0], out.inputs[0])
            else: s.l(col if kind == "color" else orm.outputs[0], em.inputs[0]); s.l(em.outputs[0], out.inputs[0])
        U[m.name] = (use, tx)
    return U

# ====================================================== 그림 ======================================================
def gpu(n):
    S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = n; S.cycles.use_denoising = True; return S
def stage(L, ground=(150, 115, 80), human=True, z=0):
    """빛과 바닥, 1.8m 사람 막대. 돌려주는 것: (가운데, 반지름)."""
    S = bpy.context.scene; O = bpy.data.objects
    for o in list(O):
        if o.type in ("LIGHT", "CAMERA") or o.name.startswith("st_"): O.remove(o)
    bpy.context.view_layer.update(); v = np.array([o.matrix_world @ V(c) for o in L for c in o.bound_box]); lo, hi = V(v.min(0)), V(v.max(0)); c = (lo + hi) / 2; R = (hi - lo).length / 2; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; w = bpy.data.worlds.get("pv") or bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .47, .55, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9; S.world = w
    for d, e, sz, col in (((.55, -.75, 1.25), 85, .35, (1, .92, .80)), ((-1.1, .7, .7), 38, .8, (.72, .84, 1)), ((.9, 1., .25), 14, 1., (1, .86, .7))):
        l = O.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e * R * R; l.data.size = sz * R; l.data.color = col; l.location = c + V(d) * R * 2; l.rotation_euler = (c - l.location).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l)
    def mat(n, k, r):
        m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin(k), 1); b.inputs["Roughness"].default_value = r; return m
    if ground: g = 40 * R; o = obj("st_ground", [(-g, -g, z), (g, -g, z), (g, g, z), (-g, g, z)], [(0, 1, 2, 3)]); o.data.materials.append(mat("st_g", ground, .95))
    if human:
        x, y = lo.x + .15, hi.y + 1.1; P, F = [], []
        for a, b_ in (((x - .12, y - .1, 0), (x + .12, y + .1, 1.55)), ((x - .1, y - .1, 1.57), (x + .1, y + .1, 1.8))): k = len(P); P += [(q, r, t) for t in (a[2], b_[2]) for q, r in ((a[0], a[1]), (b_[0], a[1]), (b_[0], b_[1]), (a[0], b_[1]))]; F += [tuple(k + i for i in f) for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
        o = obj("st_human", P, F); o.data.polygons.foreach_set("use_smooth", [False] * 12); o.data.materials.append(mat("st_h", (120, 130, 140), .8))
    cam = O.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); S.camera = cam; cam.data.clip_start = .005; cam.data.clip_end = 500 * R; S.render.image_settings.file_format = "JPEG"; S.render.image_settings.quality = 90; return c, R
def shot(fn, at, frm, dist, res=(1400, 900), lens=70):
    """at을 frm 방향에서 dist만큼 떨어져 본다."""
    S = bpy.context.scene; c = S.camera; c.data.lens = lens; c.location = V(at) + V(frm).normalized() * dist; c.rotation_euler = (V(at) - c.location).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = res; S.render.filepath = f"{OUT}/{fn}.jpg"; bpy.ops.render.render(write_still=True); return S.render.filepath
VIEWS = dict(side=(.12, -1, .10), front=(1, -.42, .16), rear=(-1, -.62, .35), left=(-.1, 1, .12), top=(-.2, -.3, 1), face=(1, -.05, .02))
def look(L, views=("side", "front", "rear"), head=None, extra=(), clay=False, samples=48, tag="hi", res=(1400, 900), human=True, ground=(150, 115, 80), mats=True):
    """굽지 않은 고해상도 재질(또는 점토)로 그린다. head = (가운데, 거리): 머리 근접. extra = [(이름, 가운데, 방향, 거리)]."""
    gpu(samples); (build_mats() if mats and not clay else None); c, R = stage(L, ground, human); vl = bpy.context.view_layer
    if clay: m = bpy.data.materials.get("clay") or bpy.data.materials.new("clay"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.33, .31, .29, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .55; vl.material_override = m
    for v in views: shot(f"{tag}_{v}", c, VIEWS[v], R * 4.3, res)
    if head: [shot(f"{tag}_head{i}", head[0], d, head[1] * 3.4, res) for i, d in enumerate(((.55, -1, .22), (1, -.3, .12)))]
    for n, at, d, dist in extra: shot(f"{tag}_{n}", at, d, dist * 3.4, res)
    vl.material_override = None; log("그림", tag)

# ====================================================== 저해상도 · 무게 · UV · 굽기 ======================================================
RIGID = set()                                                                            # 살이 따라가지 않는 뼈(볏 가시, 갑각판 전용 뼈). 조각만 붙는다
def weights(o, body, soft=.22):
    """살의 무게: 가까운 살덩이가 정한 뼈 묶음 안에서만 거리로 나눈다. soft = 관절이 섞이는 폭(굵기에 대한 비율)."""
    P = getP(o); _, B = body.near(P); d0 = np.min(list(B.values()), 0); al = [b for b in BONES if b != "Root" and b not in RIGID]; W = {}; tau = 4 * body.h
    for (bs, _h), d in B.items():
        k = np.exp(-(d - d0) / tau); bs = [b for b in (bs or al)]; D = np.stack([seg_dist(P, BONES[b][1], BONES[b][2]) for b in bs]); m = D.min(0); w = np.exp(-(D - m) / (soft * m + 1.5 * body.h)); w /= w.sum(0)
        for b, x in zip(bs, w): W[b] = W.get(b, 0) + k * x
    n = list(W); X = np.stack([W[b] for b in n], 1); X = relax(X / X.sum(1, keepdims=True), edges(o), 5); s4 = np.sort(X, 1)[:, -4][:, None] if X.shape[1] > 4 else 0; X = np.where((X >= s4) & (X > .01), X, 0); X /= X.sum(1, keepdims=True)
    for q in PARTS:                                                                      # 발톱·이빨이 살에서 떨어지지 않게, 뿌리 둘레의 살을 같은 뼈에 묶는다
        if len(q.vertex_groups) != 1 or q.vertex_groups[0].name not in n or q.data.materials[0].name not in ("tooth", "claw", "horn", "eye"): continue
        a = np.empty(len(q.data.vertices), F32); at = q.data.attributes.get("t"); (at.data.foreach_get("value", a) if at else a.fill(0)); p = getP(q); p = p[a < .3] if q.data.materials[0].name != "eye" else p; c = p.mean(0); d = np.linalg.norm(P - c, axis=1); r0 = np.linalg.norm(p - c, axis=1).max(); w = sm(2.6 * r0, 1.3 * r0, d)[:, None]; e = np.zeros(X.shape[1], F32); e[n.index(q.vertex_groups[0].name)] = 1; X = X * (1 - w) + e * w
    s4 = np.sort(X, 1)[:, -4][:, None] if X.shape[1] > 4 else 0; X = np.where((X >= s4) & (X > .01), X, 0); X /= X.sum(1, keepdims=True)
    for j, b in enumerate(n):
        i = np.nonzero(X[:, j])[0]
        if len(i): g = o.vertex_groups.new(name=b); [g.add([int(q)], float(X[q, j]), "REPLACE") for q in i]
    return X, n
def seg_dist(P, a, b): a, b = arr(a), arr(b); q = P - a; ab = b - a; t = np.clip(q @ ab / max(ab @ ab, 1e-9), 0, 1); return np.linalg.norm(q - ab * t[:, None], axis=1)
DENSE_F = .008                                                                           # 면을 몰아주는 세기. 크게 하면 몸통이 텅 빈다
def lowpoly(HI, n, dense=()):
    """HI를 삼각형 n개로 줄인다. dense = [(점, 반지름, 0~1)]: 면을 더 남길 자리(관절, 얼굴). 0에 가까울수록 많이 남긴다."""
    o = HI.copy(); o.data = HI.data.copy(); o.name = o.data.name = "Low"; bpy.context.scene.collection.objects.link(o); P = relax(getP(o), edges(o), 2); setP(o, P); w = np.ones(len(P), F32)
    for c, r, q in dense:
        for e in (1, -1): d = np.linalg.norm(P - arr(c) * arr((1, e, 1)), axis=1) / r; w = np.minimum(w, q + (1 - q) * sm(.6, 1.2, d))
    g = o.vertex_groups.new(name="d"); q = (w * 20).round().astype(int); [g.add(np.nonzero(q == k)[0].tolist(), k / 20, "REPLACE") for k in np.unique(q)]; pick(o); tot = 2 * len(o.data.polygons)
    for k in (.08, None):                                                                # 두 번에 나눠야 빠르고 고르다
        m = o.modifiers.new("d", "DECIMATE"); m.ratio = k or n / max(1, sum(len(p.vertices) - 2 for p in o.data.polygons)); m.vertex_group = "d"; m.vertex_group_factor = DENSE_F; bpy.ops.object.modifier_apply(modifier="d")
    pick(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.mesh.dissolve_degenerate(threshold=1e-5); bpy.ops.mesh.delete_loose(); bpy.ops.object.mode_set(mode="OBJECT"); o.vertex_groups.clear(); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); log("저해상도", len(o.data.polygons), "삼각형 (처음", tot, ")"); return o
def chart(b):
    """뼈 이름 → UV 덩어리 이름."""
    return "trunk" if re.match(r"Hips|Spine|Neck", b) else re.sub(r"_?\d+$", "", b)
def uv_body(o, body, X, names, feet=()):
    """뼈 덩어리마다, 그리고 겉면이 보는 네 방향으로 갈라 편다. feet = 위/아래로 가를 뼈(발바닥이 있는 마지막 뼈)."""
    me = o.data; nf = len(me.polygons); V_ = np.empty(nf * 3, np.int32); me.polygons.foreach_get("vertices", V_); V_ = V_.reshape(-1, 3); P = getP(o); N = np.empty(nf * 3, F32); me.polygons.foreach_get("normal", N); N = N.reshape(-1, 3); C = P[V_].mean(1); dom = X[V_].sum(1).argmax(1); T, _ = body.near(C); d0 = np.min(list(T.values()), 0); inn = (T.get("mouth", d0 + 9) - d0) < body.h * .6; ids = {}; lab = np.zeros(nf, int)
    for f in range(nf):
        b = names[dom[f]]; c = chart(b); a = (BONES[b][2] - BONES[b][1]).normalized()
        if inn[f]: key = ("mouth", c, bool(N[f][2] > 0))
        elif b in feet: key = (b, bool(N[f][2] > -.25))
        else:                                                                            # 뼈에 수직인 네 방향 중 겉면이 보는 쪽
            e = V((0, 1, 0)) if abs(a.y) < .7 else V((1, 0, 0)); e = (e - a * e.dot(a)).normalized(); q = a.cross(e); n = V(N[f]); u, v = n.dot(e), n.dot(q); key = (c, "e" if abs(u) * 1.25 > abs(v) else "q", bool(u > 0) if abs(u) * 1.25 > abs(v) else bool(v > 0))
        lab[f] = ids.setdefault(key, len(ids))
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); nb = np.zeros((nf, 3), int)
    ek = np.zeros((nf, 3), int)
    for i, f in enumerate(bm.faces): nb[i] = [next((g.index for g in e.link_faces if g is not f), i) for e in f.edges]; ek[i] = [e.index for e in f.edges]
    for _ in range(12):
        L = lab[nb]; maj = np.where((L[:, 0] == L[:, 1]) | (L[:, 0] == L[:, 2]), L[:, 0], np.where(L[:, 1] == L[:, 2], L[:, 1], lab)); lab = maj
    def parts():
        seen = np.full(nf, -1); C_ = []
        for s in range(nf):
            if seen[s] >= 0: continue
            st, c = [s], [s]; seen[s] = len(C_)
            while st:
                for g in nb[st.pop()]:
                    if seen[g] < 0 and lab[g] == lab[s]: seen[g] = len(C_); st.append(g); c.append(g)
            C_.append(c)
        return C_
    def tidy(least=30):                                                                  # 부스러기 조각은 이웃에 붙인다
        for _ in range(6):
            sm_ = [c for c in parts() if len(c) < least]
            for c in sm_:
                q = [lab[g] for f in c for g in nb[f] if lab[g] != lab[c[0]]]
                if q: lab[c] = max(set(q), key=q.count)
            if not sm_: break
    tidy(); bm.free(); pick(o); me.uv_layers.new(name="UVMap") if not me.uv_layers else None; cut = 0
    for rnd_ in range(7):                                                                # 펴 보고, 찌그러진 덩어리는 긴 쪽으로 반을 가른다
        comps = parts(); cid = np.zeros(nf, int)
        for a, c in enumerate(comps): cid[c] = a
        seam = np.zeros(len(me.edges), bool)
        for f in range(nf):
            for a in range(3):
                if nb[f, a] == f or cid[nb[f, a]] != cid[f]: seam[ek[f, a]] = True
        me.edges.foreach_set("use_seam", seam); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=True, margin=.002); bpy.ops.object.mode_set(mode="OBJECT"); D = density(o); bad = [c for c in comps if len(c) > 60 and ((D[c] < .62 * np.median(D[c])) | (D[c] > 1.65 * np.median(D[c]))).mean() > .05]
        if not bad or rnd_ == 6: break
        for c in bad: q = C[c] - C[c].mean(0); ax = np.linalg.svd(q, full_matrices=False)[2][0]; h = q @ ax; lab[np.array(c)[h > np.median(h)]] = lab.max() + 1; cut += 1
        tidy(20)
    log("UV 덩어리", len(comps), "가른 횟수", cut, "남은 찌그러진 덩어리", len(bad)); return np.array([names[d] for d in dom])
def density(o, area=False):
    """삼각형마다 UV 길이 / 실제 길이."""
    me = o.data; T = tris(me); L = np.empty(len(T) * 3, np.int32); me.loop_triangles.foreach_get("loops", L); uv = np.empty(len(me.loops) * 2, F32); me.uv_layers[0].uv.foreach_get("vector", uv); q = uv.reshape(-1, 2)[L.reshape(-1, 3)]; p = getP(o)[T]; u, v = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; a = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]); b = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1); d = np.sqrt(a / np.maximum(b, 1e-12)); return (d, float(a.sum() / 2)) if area else d
def stretch(o): d, a = density(o, True); log("UV 밀도 5·50·95%(5%가 50%의 0.6배보다 낮으면 뭉개진 곳이 있다)", np.percentile(d, (5, 50, 95)).round(3), "채움", round(a, 2))
def fill(im, flat=None, ok=None):
    """굽지 못한 검은 픽셀과 빈 바탕을 둘레 색으로 메운다(멀리서 볼 때 이음새가 비치지 않는다). flat = 노멀처럼 정해진 값으로 메울 때."""
    n = im.size[0]; A = np.empty(n * n * 4, F32); im.pixels.foreach_get(A); A = A.reshape(n, n, 4); m = ((A[..., :3].sum(-1) > 1e-4) & (True if ok is None else ok)).astype(F32)[..., None]; L = [(A[..., :3] * m, m)]
    if flat is None:
        while L[-1][0].shape[0] > 1: c, w = L[-1]; s = c.shape[0] // 2; L.append((c.reshape(s, 2, s, 2, 3).sum((1, 3)), w.reshape(s, 2, s, 2, 1).sum((1, 3))))
        c = L[-1][0] / np.maximum(L[-1][1], 1e-6)
        for a, w in L[-2::-1]: c = np.where(w > 0, a / np.maximum(w, 1e-6), c.repeat(2, 0).repeat(2, 1))
    else: c = np.where(m > 0, A[..., :3], arr(flat))
    A[..., :3] = c; A[..., 3] = 1; im.pixels.foreach_set(A.ravel()); im.update()
def finish(HI, body, tris_, size=4096, dense=(), feet=(), big={}, soft=.22, extrude=None, extra=None):
    """저해상도 만들기 → 무게 → UV → 굽기 → 한 물체 'Mesh'로 합쳐 {이름}_low.blend에 저장한다. big = {뼈 이름 앞부분: UV를 키우는 배율}(얼굴은 1.6쯤).
    tris_ = 전체 삼각형 목표(조각 포함). 동작은 저장된 것을 load()로 불러 만든다. 그러면 다시 굽지 않는다."""
    if _stage(size): return
    np_ = sum(len(tris(o.data)) for o in PARTS); log("조각 삼각형", np_, "개수", len(PARTS)); LOW = lowpoly(HI, max(1000, tris_ - np_), dense); X, names = weights(LOW, body, soft); dom = uv_body(LOW, body, X, names, feet); S = gpu(6)
    for o in PARTS: pick(o); o.data.uv_layers.new(name="UVMap"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    glow_ = [o for o in PARTS if o.data.materials[0].name in EMIT]; hard_ = [o for o in PARTS if o.data.materials[0].name not in EMIT]
    def one(L, n):                                                                         # 조각을 한 물체로 모아야 굽기가 물체 수만큼 되풀이되지 않는다
        if L: pick(L); (bpy.ops.object.join() if len(L) > 1 else None); q = bpy.context.object; q.name = q.data.name = n; return [q]
        return []
    G_ = one(glow_, "Glow"); A = [LOW] + one(hard_, "Parts"); PARTS.clear(); HI.name = "High"; LOW.name = "Low"; pick(A); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
    def grow(o, k): uv = np.empty(len(o.data.loops) * 2, F32); u = o.data.uv_layers[0].uv; u.foreach_get("vector", uv); uv *= k; u.foreach_set("vector", uv)
    k = np.ones(len(LOW.data.polygons), F32); lab = np.array([next((q for p, q in big.items() if b.startswith(p)), 1.) for b in dom]); bm = bmesh.new(); bm.from_mesh(LOW.data); ul = bm.loops.layers.uv.active; bm.faces.ensure_lookup_table(); seen = set()
    for f in bm.faces:                                                                   # 섬마다 가장 흔한 배율로
        if f.index in seen: continue
        st, c = [f], [f]; seen.add(f.index)
        while st:
            for e in st.pop().edges:
                if e.seam: continue
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g); c.append(g)
        q = float(np.median([lab[g.index] for g in c]))
        for g in c:
            for l in g.loops: l[ul].uv *= q
    bm.to_mesh(LOW.data); bm.free(); [grow(o, .9) for o in A[1:]]; pick(A); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=.0012); bpy.ops.object.mode_set(mode="OBJECT"); stretch(LOW); log("UV 담기")
    S = bpy.context.scene; S["bones"] = json.dumps({k: (p, list(a), list(b)) for k, (p, a, b) in BONES.items()}); S["cname"] = NAME; S["ex"] = extrude or 3.5 * body.h; S["mats"] = json.dumps(dict(MATS=MATS, EMIT=EMIT, AOS=AOS), default=float)
    LOW.data.materials.clear(); bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}_stage.blend", compress=True, copy=True); json.dump(dict(key=KEY, size=size, done=[]), open(f"{OUT}/{NAME}_stage.json", "w")); mem("굽기 앞까지"); _bake(size)
# 메모리를 아끼는 굽기: UV까지 끝난 장면을 {이름}_stage.blend에 남기고 새로 연 다음, 그림을 TILE 픽셀 조각으로 나눠 굽는다. 맵 하나가 끝날 때마다 PNG로 저장하고 비운다.
# 도중에 죽어도 같은 스크립트(동작 #ANIM~#END는 빼고 비교)로 다시 돌리면 끝난 맵은 건너뛴다. 스크립트나 이 파일을 고치면 처음부터 다시 한다.
TILE = 1024
def _key():
    m = getattr(sys.modules.get("__main__"), "__file__", None); rd = lambda f: open(f, encoding="utf8").read(); t = rd(m) if m and os.path.exists(m) else ""; d = os.path.dirname(os.path.abspath(__file__)); t += "".join(rd(f"{d}/{x}.py") for x in sorted(set(re.findall(r"\b(creature_[a-z0-9]+)\b", t)) - {"creature_kit", "creature_to_unity"}) if os.path.exists(f"{d}/{x}.py") and m and os.path.abspath(m) != os.path.abspath(f"{d}/{x}.py")); return hashlib.md5((re.sub(r"(?s)#ANIM.*?#END", "", t) + open(__file__, encoding="utf8").read()).encode()).hexdigest()
KEY = _key(); bpy.context.preferences.edit.use_global_undo = False
def mem(tag=""):
    """이 프로세스가 쓰는 메모리(GB): 지금, 이제까지 가장 많이. 3GB를 넘지 않아야 한다."""
    class C_(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint32), ("pf", ctypes.c_uint32)] + [(n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "page", "ppage")]
    q = C_(); q.cb = ctypes.sizeof(q); k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p; k.K32GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(q), q.cb); log("메모리(GB)", tag, "지금", round(q.page / 2 ** 30, 2), "최대", round(q.ppage / 2 ** 30, 2), "실제로 올라간 최대", round(q.peak / 2 ** 30, 2)); return q.ppage / 2 ** 30
def png(path, A):
    """uint8 (높이, 폭, 3) 그림을 조금씩 눌러 저장한다. 0번 줄이 아래(블렌더 방식)."""
    h, w = A.shape[:2]; z = zlib.compressobj(6); ck = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path + ".tmp", "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
        for y in range(h, 0, -256):
            R = A[max(0, y - 256):y][::-1]; D = R.copy(); D[:, 1:] -= R[:, :-1]; d = z.compress(np.concatenate([np.ones((len(R), 1), np.uint8), D.reshape(len(R), -1)], 1).tobytes()); f.write(ck(b"IDAT", d) if d else b"")
        f.write(ck(b"IDAT", z.flush()) + ck(b"IEND", b""))
    os.replace(path + ".tmp", path)
def fill8(A, m, flat=None):
    """fill()과 같은 일을 uint8 그림에 적은 메모리로 한다. m = 제대로 구워진 픽셀."""
    if flat is not None:
        for c in range(3): A[..., c][~m] = round(flat[c] * 255)
        return A
    dn = lambda X: X.reshape(X.shape[0] // 2, 2, X.shape[1] // 2, 2).sum((1, 3)); M = [m.astype(F32)]
    while M[-1].shape[0] > 1: M.append(dn(M[-1]))
    for c in range(3):
        L = [A[..., c] * M[0]]
        while L[-1].shape[0] > 1: L.append(dn(L[-1]))
        x = L[-1] / np.maximum(M[-1], 1e-6)
        for q, w in zip(L[-2:0:-1], M[-2:0:-1]): x = np.where(w > 0, q / np.maximum(w, 1e-6), x.repeat(2, 0).repeat(2, 1))
        x = x.repeat(2, 0).repeat(2, 1); A[..., c][~m] = np.clip(x[~m] + .5, 0, 255).astype(np.uint8)
    return A
def _stage(size):
    """같은 스크립트로 굽다 만 것이 있으면 이어 굽고 True."""
    try: J = json.load(open(f"{OUT}/{NAME}_stage.json"))
    except Exception: return False
    if J["key"] != KEY: return False
    if J.get("final") == size and os.path.exists(f"{OUT}/{NAME}_low.blend"): log("이미 다 구웠다: 건너뜀"); PARTS.clear(); bpy.ops.wm.open_mainfile(filepath=f"{OUT}/{NAME}_low.blend", load_ui=False); return True
    if not os.path.exists(f"{OUT}/{NAME}_stage.blend"): return False
    if J["size"] != size: J = dict(key=KEY, size=size, done=[]); json.dump(J, open(f"{OUT}/{NAME}_stage.json", "w"))
    log("이어 굽는다. 끝난 맵", J["done"]); _bake(size); return True
def resume(name, out, size=4096):
    """스크립트 맨 앞(start 앞)에서 부르면, 굽다 만 것이 있을 때 살 빚기부터 건너뛰고 이어 굽는다. 돌려준 값이 True면 finish()가 끝난 상태다."""
    global NAME, OUT; NAME, OUT = name, out; return _stage(size)
def _bake(size):
    """{이름}_stage.blend를 새로 열어 조각조각 굽고 {이름}_low.blend로 끝낸다."""
    js = f"{OUT}/{NAME}_stage.json"; J = json.load(open(js)); PARTS.clear(); gc.collect(); bpy.ops.wm.open_mainfile(filepath=f"{OUT}/{NAME}_stage.blend", load_ui=False); bpy.context.preferences.edit.use_global_undo = False; S = gpu(6); D = json.loads(S["mats"]); MATS.clear(); MATS.update(D["MATS"]); EMIT.clear(); EMIT.update(D["EMIT"]); AOS[:] = D["AOS"]; BONES.clear(); BONES.update({k: (p, V(a), V(b)) for k, (p, a, b) in json.loads(S["bones"]).items()}); O = bpy.data.objects; HI, LOW, PT, GL_ = O["High"], O["Low"], O.get("Parts"), O.get("Glow"); A = [o for o in (LOW, PT) if o]; ex = S["ex"]
    lm = bpy.data.materials.new("lowbake"); lm.use_nodes = True; LOW.data.materials.append(lm); U = build_mats(); U.pop("lowbake", None); lm.node_tree.nodes.clear(); lt = lm.node_tree.nodes.new("ShaderNodeTexImage"); lm.node_tree.nodes.active = lt; q = lm.node_tree.nodes.new("ShaderNodeBsdfPrincipled"); lm.node_tree.links.new(q.outputs[0], lm.node_tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    for a in ("diffuse", "glossy", "transmission", "volume_scatter", "shadow"): setattr(LOW, "visible_" + a, False)
    def guv(o): q = np.empty(len(o.data.loops) * 2, F32); o.data.uv_layers[0].uv.foreach_get("vector", q); return q.reshape(-1, 2)
    UV0 = {o.name: guv(o) for o in A}; ts = min(TILE, size); T = size // ts; S.render.bake.margin = max(4, size // 512); okf = f"{OUT}/{NAME}_stage_ok.npy"; mem("장면을 새로 연 뒤")
    for kind in ("normal", "color", "orm"):
        if kind in J["done"] and os.path.exists(f"{OUT}/{NAME}_{kind}.png") and os.path.exists(okf): log("건너뜀", kind); continue
        N8 = np.zeros((size, size, 3), np.uint8); im = bpy.data.images.new("bk", ts, ts, alpha=True); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"; ty = "NORMAL" if kind == "normal" else "EMIT"; lt.image = im
        for u, tx in U.values(): u(kind); tx.image = im
        for ty_ in range(T):
            for tx_ in range(T):
                for o in A: o.data.uv_layers[0].uv.foreach_set("vector", (UV0[o.name] * T - arr((tx_, ty_))).ravel()); o.data.update()
                bpy.ops.object.select_all(action="DESELECT"); HI.select_set(True); LOW.select_set(True); bpy.context.view_layer.objects.active = LOW; bpy.ops.object.bake(type=ty, use_selected_to_active=True, cage_extrusion=ex, max_ray_distance=ex * 2.5, use_clear=True)
                if PT: LOW.hide_render = True; pick(PT); bpy.ops.object.bake(type=ty, use_selected_to_active=False, use_clear=False); LOW.hide_render = False
                q = np.empty(ts * ts * 4, F32); im.pixels.foreach_get(q); N8[ty_ * ts:(ty_ + 1) * ts, tx_ * ts:(tx_ + 1) * ts] = np.clip(q.reshape(ts, ts, 4)[..., :3] * 255 + .5, 0, 255).astype(np.uint8); del q
        for u, tx in U.values(): tx.image = None
        lt.image = None; bpy.data.images.remove(im); hit = N8.max(-1) > 0
        if kind == "normal": hit = N8.sum(-1, dtype=np.uint16) > 12; ok = hit & (N8[..., 2] > 127); log("뒤집혀 맞은 픽셀 %", round(100 * float((hit & ~ok).mean()), 3)); np.save(okf, np.packbits(ok))   # 옆 살을 잘못 맞히면 노멀이 뒤를 본다
        else: ok = np.unpackbits(np.load(okf))[:size * size].reshape(size, size).astype(bool)
        fill8(N8, hit & ok, (.5, .5, 1) if kind == "normal" else None); png(f"{OUT}/{NAME}_{kind}.png", N8); del N8, hit, ok; gc.collect(); J["done"] = [k for k in J["done"] if k != kind] + [kind]; json.dump(J, open(js, "w")); log("굽기", kind); mem(kind)
    for o in A: o.data.uv_layers[0].uv.foreach_set("vector", UV0[o.name].ravel()); o.data.update()
    bpy.data.objects.remove(HI); g = bpy.data.materials.new(NAME); g.use_nodes = True; nt = g.node_tree; b = nt.nodes["Principled BSDF"]
    def tex(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(f"{OUT}/{NAME}_{k}.png"); x.image.name = f"{NAME}_{k}"; x.image.colorspace_settings.name = "sRGB" if k == "color" else "Non-Color"; return x
    nt.links.new(tex("color").outputs[0], b.inputs["Base Color"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm").outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    for o in A: o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), np.int32)); o.data.materials.clear(); o.data.materials.append(g)
    for a in ("diffuse", "glossy", "transmission", "volume_scatter", "shadow"): setattr(LOW, "visible_" + a, True)
    L = A + ([GL_] if GL_ else []); pick(L); (bpy.ops.object.join() if len(L) > 1 else None); o = bpy.context.object; o.name = o.data.name = "Mesh"; [o.data.attributes.remove(o.data.attributes[n]) for n in [a.name for a in o.data.attributes if a.data_type == "FLOAT" and a.domain == "POINT"]]; bpy.data.orphans_purge(do_recursive=True)
    P = getP(o); log("완성", "크기(m)", (P.max(0) - P.min(0)).round(3), "삼각형", len(tris(o.data)), "재질", [m.name for m in o.data.materials]); bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}_low.blend"); J["final"] = size; json.dump(J, open(js, "w")); [os.remove(f) for f in (f"{OUT}/{NAME}_stage.blend", okf) if os.path.exists(f)]; mem("굽기 끝")
def load(name, out):
    """finish()가 저장한 몸을 불러온다(동작만 다시 만들 때)."""
    global NAME, OUT; NAME, OUT = name, out; bpy.ops.wm.open_mainfile(filepath=f"{out}/{name}_low.blend"); BONES.clear(); BONES.update({k: (p, V(a), V(b)) for k, (p, a, b) in json.loads(bpy.context.scene["bones"]).items()})

# ====================================================== 동작 ======================================================
# 각도는 도, 부모에 대한 회전이고 생물 기준이다: (끄덕임 +위로, 돌리기 +왼쪽, 기울기 +왼쪽이 위로). 뼈의 굴림(roll)을 몰라도 된다.
# 자세 = {"Hips@": (x, y, z) 옮김(m), "뼈": (끄덕임, 돌리기, 기울기), "다리이름": (x, y, z, 뒤꿈치 들기, 발끝 들기, 늘어짐)}. 다리는 발이 땅의 자리를 지키도록 거꾸로 푼다.
# 늘어짐 0 = 발이 땅에 매임, 1 = 몸에 매여 같이 돈다(쓰러짐, 도약). 이때 x, y, z는 몸 기준의 옮김이다.
LEGS = {}; CLIPS = {}; FOLLOW = {}; BASE = {}; MARKS = []; RIG = None; FPS = 30; INFO = {}
def add_leg(name, chain, ik=0, free=False):
    """다리 등록. chain = 뼈들. ik = 거꾸로 푸는 두 뼈의 시작 자리(앞에 어깨판이 있으면 1). 그 뒤 뼈가 발등, 발가락. free = 땅을 안 짚는 다리(팔)."""
    LEGS[name] = dict(c=chain, ik=ik, free=free)
def follow(prefix, lag=.06, gain=1., src="Hips"):
    """늦은 따라옴: prefix로 시작하는 사슬(꼬리, 목, 촉수)이 마디마다 lag초씩 늦게 src의 회전을 좇는다."""
    FOLLOW[prefix] = (lag, gain, src)
HOLDS = {}
NEAR = {}; MOVED = set()                                                                   # NEAR {다리: 너무 가까워 민 거리(m)}, MOVED = 자세의 "뼈@"로 일부러 옮긴 뼈
def _reach(n, d, l1, l2, u0):
    """두 뼈의 길이 차보다 가까운 목표는 닿을 수 없다. 그대로 두면 관절이 벌어지므로 닿는 거리까지 밀고 NEAR에 민 거리를 적는다."""
    mn = abs(l1 - l2) * 1.02; D = d.length
    if D >= mn: return d, D
    NEAR[n] = max(NEAR.get(n, 0), mn - D); return (d if D > 1e-6 else u0).normalized() * mn, mn
def hold(name, chain, prop):
    """물건을 쥔 팔. chain = [위팔, 아래팔, 손], prop = 물건 뼈. 만든 자세에서 손이 물건을 쥐고 있어야 한다. 물건 뼈만 움직이면 손이 따라가고 팔꿈치는 거꾸로 풀린다.
    자세에 "이름~": (0~1,)을 적으면 1에서 손을 놓고 팔 뼈의 각도를 그대로 쓴다."""
    HOLDS[name] = (chain, prop)
def _grip(pose, G, H, miss):
    for n, (c, prop) in HOLDS.items():
        pa = BONES[c[0]][0]; free = float(pose.get(n + "~", (0,))[0])
        r = [BONES[x][1] for x in c]; h = H[pa] + G[pa] @ (r[0] - BONES[pa][1]); e0 = H[prop] + G[prop] @ (r[2] - BONES[prop][1]); Gh = G[prop].copy()
        if free > 0: f1 = G[pa] @ Rq(pose.get(c[0], (0, 0, 0))); f2 = f1 @ Rq(pose.get(c[1], (0, 0, 0))); f3 = f2 @ Rq(pose.get(c[2], (0, 0, 0))); ef = h + f1 @ (r[1] - r[0]) + f2 @ (r[2] - r[1]); e0 = e0.lerp(ef, free); Gh = Gh.to_quaternion().slerp(f3.to_quaternion(), free).to_matrix()
        l1, l2 = (r[1] - r[0]).length, (r[2] - r[1]).length; d = e0 - h; D = d.length; mx = (l1 + l2) * .998
        if D > mx: miss[n] = D - mx; d = d * (mx / D); D = mx
        d, D = _reach(n, d, l1, l2, G[pa] @ (r[2] - r[0])); ax = r[2] - r[0]; pr = r[1] - r[0] - ax * ((r[1] - r[0]).dot(ax) / ax.length_squared); u = d.normalized(); pole = G[pa] @ pr
        if free > 0: k1 = f1 @ (r[1] - r[0]); q = ef - h; pole = pole.normalized().lerp((k1 - q * (k1.dot(q) / q.length_squared)).normalized(), free)
        pole = (pole - u * pole.dot(u)).normalized(); ca = max(-1, min(1, (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D))); k = h + u * (l1 * ca) + pole * (l1 * math.sqrt(1 - ca * ca)); e = h + u * D; nr, nn = ax.cross(pr), u.cross(pole); G[c[0]] = basis_(k - h, nn) @ basis_(r[1] - r[0], nr).transposed(); H[c[0]] = h; G[c[1]] = basis_(e - k, nn) @ basis_(r[2] - r[1], nr).transposed(); H[c[1]] = k; G[c[2]] = Gh; H[c[2]] = e
def Rq(a): p, y, r = a; return Matrix.Rotation(rad(y), 3, "Z") @ Matrix.Rotation(-rad(p), 3, "Y") @ Matrix.Rotation(rad(r), 3, "X")
def basis_(d, n): d = d.normalized(); n = (n - d * n.dot(d)).normalized(); return Matrix((d, n, d.cross(n))).transposed()
def order():
    L = []
    while len(L) < len(BONES): L += [b for b, (p, *_ ) in BONES.items() if b not in L and (p is None or p in L)]
    return L
def solve(pose):
    """자세 → {뼈: (회전 3x3, 머리 자리)} (생물 좌표). 닿지 않으면 뒤꿈치를 들고, 그래도 모자라면 miss에 거리(m)를 적는다."""
    G, H, miss = {}, {}, {}; ikb = {b: n for n, l in LEGS.items() for b in l["c"][l["ik"]:]}; z3 = (0, 0, 0)
    held = {b for c, _ in HOLDS.values() for b in c}
    for b in ORDER:
        if b in held: continue
        if b in ikb:
            n = ikb[b]; l = LEGS[n]; c = l["c"][l["ik"]:]
            if b != c[0]: continue
            pa = BONES[b][0]; Gp, h = G[pa], H[pa] + G[pa] @ (BONES[b][1] - BONES[pa][1]); t = (tuple(pose.get(n, ())) + (0,) * 6)[:6]; r = [BONES[x][1] for x in c] + [BONES[c[-1]][2]]; foot = len(c) > 2; ball = r[3] if len(c) > 3 else r[2]; tgt = ball + V(t[:3]); heel, toe, lo = t[3:]; B0 = BONES[l["c"][0]][0]; Lq = Quaternion().slerp(G[B0].to_quaternion(), lo).to_matrix(); tgt = tgt.lerp(H[B0] + G[B0] @ (tgt - BONES[B0][1]), lo); l1, l2 = (r[1] - r[0]).length, (r[2] - r[1]).length
            lay, roll = (tuple(pose.get(n + "!", ())) + (0, 0))[:2]; od = tgt - h; od.z = 0; Ly = Matrix.Rotation(math.radians(lay), 3, od.normalized().cross(V((0, 0, 1)))) if lay else Matrix.Identity(3)   # 쓰러진 다리: "다리!" = (발등을 바깥으로 눕히는 각, 무릎을 옆으로 넘기는 각)
            for _ in range(30):
                Gm = Ly @ Lq @ Rq((-heel, 0, 0)); ank = tgt - Gm @ (ball - r[2]) if len(c) > 3 else tgt; d = ank - h
                if d.length < (l1 + l2) * .995 or len(c) < 4 or l["free"] or lo > .3: break
                heel += 2.
            D = d.length; mx = (l1 + l2) * .998
            if D > mx: miss[n] = D - mx; d = d * (mx / D); D = mx
            d, D = _reach(n, d, l1, l2, Gp @ (r[2] - r[0])); pole = Gp @ (r[1] - (r[0] + (r[2] - r[0]) * ((r[1] - r[0]).dot(r[2] - r[0]) / (r[2] - r[0]).length_squared))); pr = r[1] - (r[0] + (r[2] - r[0]) * ((r[1] - r[0]).dot(r[2] - r[0]) / (r[2] - r[0]).length_squared)); u = d.normalized(); pole = (pole - u * pole.dot(u)).normalized(); pole = Matrix.Rotation(math.radians(roll), 3, u) @ pole if roll else pole; ca = max(-1, min(1, (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D))); k = h + u * (l1 * ca) + pole * (l1 * math.sqrt(1 - ca * ca)); e = h + d
            nr = (r[2] - r[0]).cross(pr); nn = u.cross(pole); G[c[0]] = basis_(k - h, nn) @ basis_(r[1] - r[0], nr).transposed(); H[c[0]] = h; G[c[1]] = basis_(e - k, nn) @ basis_(r[2] - r[1], nr).transposed(); H[c[1]] = k
            if len(c) > 3: G[c[2]] = Gm; H[c[2]] = e; G[c[3]] = Lq @ Rq((toe, 0, 0)); H[c[3]] = e + Gm @ (ball - r[2])
            elif foot: G[c[2]] = Lq @ Rq((toe - heel, 0, 0)); H[c[2]] = e
            for x in c[4:]: p = BONES[x][0]; G[x] = G[p] @ Rq(pose.get(x, z3)); H[x] = H[p] + G[p] @ (BONES[x][1] - BONES[p][1])
            continue
        pa = BONES[b][0]; R = Rq(pose.get(b, z3)); mv = V(pose.get(b + "@", z3)); G[b], H[b] = (G[pa] @ R, H[pa] + G[pa] @ (BONES[b][1] - BONES[pa][1]) + mv) if pa else (R, BONES[b][1] + mv)
    _grip(pose, G, H, miss); return G, H, miss
def rig():
    """뼈대를 만들고 Mesh에 붙인다."""
    global RIG, ORDER; ad = bpy.data.armatures.new(NAME); RIG = bpy.data.objects.new(NAME, ad); bpy.context.scene.collection.objects.link(RIG); pick(RIG); bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, a, b) in BONES.items(): e = ad.edit_bones.new(n); e.head, e.tail = a, b; e.align_roll(V((0, 0, 1)) if abs((b - a).normalized().z) < .8 else V((1, 0, 0)))
    for n, (p, a, b) in BONES.items():
        if p: ad.edit_bones[n].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT"); o = bpy.data.objects["Mesh"]; o.parent = RIG; m = o.modifiers.new("Armature", "ARMATURE"); m.object = RIG; ORDER = order(); [setattr(b, "rotation_mode", "QUATERNION") for b in RIG.pose.bones]; RIG.animation_data_create()
    pick(o); bpy.ops.object.vertex_group_limit_total(limit=4); bpy.ops.object.vertex_group_normalize_all(lock_active=False); n = sum(1 for v in o.data.vertices if not v.groups); log("뼈", len(BONES), "무게 없는 정점", n); return RIG
def mark(name, bone, at):
    """기준점(빈 물체) P_이름."""
    e = bpy.data.objects.new("P_" + name, None); bpy.context.scene.collection.objects.link(e); e.empty_display_size = .03; e.parent = RIG; e.parent_type = "BONE"; e.parent_bone = bone; bpy.context.view_layer.update(); e.matrix_world = Matrix.Translation(V(at)); MARKS.append(e)
def setpose(G, H, frame=None, last={}):
    for b in ORDER:
        rl = RIG.data.bones[b].matrix_local; M = Matrix.Translation(H[b]) @ G[b].to_4x4() @ rl.to_3x3().to_4x4(); pa = BONES[b][0]
        if pa: rp = RIG.data.bones[pa].matrix_local; Mp = Matrix.Translation(H[pa]) @ G[pa].to_4x4() @ rp.to_3x3().to_4x4(); L = (Mp @ rp.inverted() @ rl).inverted() @ M
        else: L = rl.inverted() @ M
        pb = RIG.pose.bones[b]; q = L.to_quaternion(); q = -q if b in last and last[b].dot(q) < 0 else q; last[b] = q; pb.rotation_quaternion = q; pb.location = L.translation
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=b); pb.keyframe_insert("location", frame=frame, group=b)      # 자리는 늘 찍는다: 어긋난 프레임에만 찍으면 나머지 프레임과 다음 동작까지 끌려간다
def pchip(T, Y, t, loop):
    """열쇠 사이를 넘치지 않게 잇는 곡선."""
    T, Y = np.asarray(T, float), np.asarray(Y, float)
    if len(T) == 1: return np.repeat(Y, len(t), 0)
    if loop: L = T[-1]; T = np.concatenate([[T[-2] - L], T, [L + T[1]]]); Y = np.concatenate([[Y[-2]], Y, [Y[1]]])
    h = np.diff(T)[:, None]; s = np.diff(Y, axis=0) / h; d = np.zeros_like(Y); a, b = s[:-1], s[1:]; d[1:-1] = np.where(a * b > 0, 2 * a * b / np.where(a + b == 0, 1, a + b), 0); i = np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2); u = ((np.clip(t, T[0], T[-1]) - T[i])[:, None]) / h[i]; return (1 + 2 * u) * (1 - u) ** 2 * Y[i] + u * (1 - u) ** 2 * h[i] * d[i] + u * u * (3 - 2 * u) * Y[i + 1] + u * u * (u - 1) * h[i] * d[i + 1]
def lowest():
    """지금 자세에서 그물의 가장 낮은 점(m)."""
    o = bpy.data.objects["Mesh"].evaluated_get(bpy.context.evaluated_depsgraph_get()); return float(getP(o)[:, 2].min())
def bake_clip(name, length, fn, loop, ground=None, speed=0., hit=None, info=None, settle=False):
    """fn(초) → 자세. 프레임마다 풀어 적고, 붙은 발이 미끄러진 거리와 땅 밑으로 들어간 깊이를 잰다. ground(다리, 초) → 붙었나."""
    n = round(length * FPS); up = np.zeros(n + 1); act = bpy.data.actions.new(name); act.use_fake_user = True; RIG.animation_data.action = act; tr = {l: [] for l in LEGS}; mi = {}; low = 9.; last = {}; body = 9.
    def full(f):
        """프레임 f의 자세: 바탕 + 동작 + 사슬의 늦은 따라옴 + 바닥에 앉힌 높이."""
        t = f / FPS; p = {**BASE, **fn(t % length if loop and f == n else t)}
        for pre, (lag, gain, src) in FOLLOW.items():                                      # 사슬의 i번째 마디는 lag*i초 전의 몸을 본다
            def at(u): u = u % length if loop else min(max(u, 0), length); q = fn(u); a = np.array(q.get(src, (0, 0, 0)), float); m = np.array(q.get("Hips@", (0, 0, 0)), float); return a + np.array((m[2], -m[1], 0)) * 90
            for i, b in enumerate([b for b in ORDER if b.startswith(pre)]): d = (at(t - lag * (i + 1)) - at(t - lag * i)) * gain; d[2] = 0 if settle else d[2]; p[b] = tuple(np.array(p.get(b, (0, 0, 0)), float) + d)
        h = p.get("Hips@", (0, 0, 0)); p["Hips@"] = (h[0], h[1], h[2] + up[f]); return p
    if settle:                                                                           # 그물이 바닥을 뚫는 만큼 몸을 들어 올린다. 숫자를 주면 그만큼(m)은 눌려 묻혀도 둔다
        for _ in range(3):
            for f in range(n + 1): setpose(*solve(full(f))[:2]); bpy.context.view_layer.update(); up[f] += max(0, -lowest() - (0 if settle is True else settle))
    NEAR.clear()
    for f in range(n + 1):
        t = f / FPS; p = full(f); MOVED.update(k[:-1] for k in p if k.endswith("@"))
        G, H, miss = solve(p); setpose(G, H, f + 1, last)
        for l, L in LEGS.items():
            if L["free"]: continue
            b = L["c"][-1] if len(L["c"]) - L["ik"] > 2 else None; q = H[b] if b else H[L["c"][-1]] + G[L["c"][-1]] @ (BONES[L["c"][-1]][2] - BONES[L["c"][-1]][1]); r = BONES[b][1] if b else BONES[L["c"][-1]][2]; low = min(low, q.z - r.z)
            if (ground(l, t) if ground else l not in p or max(map(abs, p[l][:3])) + (tuple(p[l]) + (0,) * 6)[5] < 1e-3): tr[l].append((f, q.x + speed * t, q.y, q.z)); mi[l] = max(mi.get(l, 0), miss.get(l, 0))
            elif l in miss: mi[l] = max(mi.get(l, 0), miss[l])
        for l in HOLDS: mi[l] = max(mi.get(l, 0), miss.get(l, 0))
    for c in act.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points: k.interpolation = "LINEAR"
    RIG.animation_data.action_slot = act.slots[0]
    for f in range(n + 1): bpy.context.scene.frame_set(f + 1); body = min(body, lowest())  # 적힌 동작을 다시 틀어 그물로 잰다
    slip = 0.
    for l, q in tr.items():                                                              # 이어진 붙음 구간마다 가장 멀리 벗어난 거리
        run = []
        for a in q + [(1e9, 0, 0, 0)]:
            if run and a[0] != run[-1][0] + 1: e = np.array(run)[:, 1:]; slip = max(slip, float(np.linalg.norm(e - e.mean(0), axis=1).max())); run = []
            run.append(a)
    if settle: G, H, _ = solve(full(n)); z = gaps(G, H); log('누운 자세의 바닥 틈(mm)', {b: round(v * 1000) for b, v in sorted(z.items(), key=lambda q: q[1])[:16]})
    CLIPS[name] = act; INFO[name] = dict(length=round(n / FPS, 3), loop=bool(loop), **({"hit": hit} if hit is not None else {}), **(info or {})); log("동작", name, f"{n}프레임", "발 미끄러짐(mm)", round(slip * 1000, 1), "발·몸이 땅 밑으로(mm)", round(min(0, low) * 1000, 1), round(min(0, body) * 1000, 1), "닿지 못함(mm)", {k: round(v * 1000) for k, v in mi.items() if v > .001} or 0, *(("너무 가까워 민 거리(mm)", {k: round(v * 1000) for k, v in NEAR.items() if v > .001}) if any(v > .001 for v in NEAR.values()) else ()))
_SK = {}
def gaps(G, H):
    """자세(solve 결과)에서 뼈마다 그 뼈가 움직이는 그물의 가장 낮은 높이(m). 누운 몸의 어디가 떠 있는지 본다."""
    o = bpy.data.objects["Mesh"]
    if _SK.get("o") != o.name + NAME:
        n = len(o.data.vertices); Wm = np.zeros((n, len(o.vertex_groups)), F32)
        for v in o.data.vertices:
            for g in v.groups: Wm[v.index, g.group] = g.weight
        _SK.update(o=o.name + NAME, P=getP(o), n=[g.name for g in o.vertex_groups], W=Wm / np.maximum(Wm.sum(1, keepdims=True), 1e-6))
    P, W_, nm = _SK["P"], _SK["W"], _SK["n"]; z = np.zeros(len(P), F32)
    for j, b in enumerate(nm): i = np.nonzero(W_[:, j])[0]; z[i] += W_[i, j] * ((P[i] - arr(BONES[b][1])) @ arr(G[b][2]) + H[b].z)
    d = W_.argmax(1); return {b: float(z[d == j].min()) for j, b in enumerate(nm) if (d == j).any()}
def sprawl(n, hips, ext=.8, roll=50., yaw=0., low=.30):
    """힘이 풀려 옆으로 뻗은 다리. hips = 쓰러진 엉덩이가 움직인 거리, ext = 허벅지와 정강이를 편 정도, roll = 무릎이 옆으로 넘어간 각, yaw = 발이 놓이는 방향을 돌리는 각, low = 발목 높이(발등 길이의 배). 자세에 넣을 두 열쇠를 돌려준다.
    발등이 긴 생물은 이것 없이 몸만 내리면 발등이 선 채로 남아 다리가 몸을 받친 것처럼 보인다."""
    r = [BONES[x][1] for x in LEGS[n]["c"]]; h = r[0] + V(hips); ball = r[3]; d = ball - r[0]; d.z = 0; d = Matrix.Rotation(math.radians(yaw), 3, "Z") @ d.normalized(); v = ball - r[2]; m = v.length; up0 = math.degrees(math.atan2(-v.z, V((v.x, v.y, 0)).length)); lay = up0 - math.degrees(math.asin(low))
    az = ball.z + m * low; D = ((r[1] - r[0]).length + (r[2] - r[1]).length) * ext; out = math.sqrt(max(.01, D * D - (h.z - az) ** 2)) + m * math.sqrt(1 - low * low); p = V((h.x, h.y, 0)) + d * out - V((ball.x, ball.y, 0)); return {n: (p.x, p.y, 0, 0, 0, 0), n + "!": (lay, roll)}
def lie(pose, free, core, n=2500, seed=3, press={}):
    """press = {뼈: 무게에 눌려 묻히는 깊이(m)}: 둥근 배가 한 점만 닿으면 떠 보인다. 쓰러진 자세를 바닥에 붙인다. free = {관절: (각도마다 움직여도 되는 폭)}, core = 땅에 닿아야 하는 뼈들. 살짝씩 바꿔 가며 core의 틈과 땅을 뚫는 깊이를 줄인다. 찾은 값을 기록에 찍고 돌려준다. 그 값을 Death에 적는다."""
    r = np.random.default_rng(seed); K = [(k, i, w) for k, v in free.items() for i, w in enumerate(v) if w]; s = np.array([w for *_, w in K], float); base = {**BASE, **pose}
    def mk(x):
        q = {k: list(v) for k, v in base.items()}
        for (k, i, _), d in zip(K, x * s): q.setdefault(k, [0, 0, 0]); q[k][i] += d
        return {k: tuple(v) for k, v in q.items()}
    def cost(x): G, H, m = solve(mk(x)); z = {b: v + press.get(b, 0) for b, v in gaps(G, H).items()}; lo = min(z.values()); return sum(max(0, z[b]) for b in core) + 8 * max(0, -lo - .004) + sum(max(0, -v - .004) for v in z.values()) + .5 * sum(m.values()) + .015 * float((x * x).mean()) + 3 * float(np.maximum(np.abs(x) - 1, 0).sum())
    x = np.zeros(len(K)); c = cost(x); c0 = c; sg = .4
    for i in range(n):
        y = x + r.normal(size=len(K)) * sg * (r.random(len(K)) < .35); d = cost(y)
        if d < c: x, c, sg = y, d, min(sg * 1.25, .6)
        else: sg = max(sg * .985, .01)
    q = mk(x); G, H, _ = solve(q); z = gaps(G, H); log("눕히기", round(c0, 3), "→", round(c, 3), {k: tuple(round(float(v), 3) for v in q[k]) for k in free}, "틈(mm)", {b: round(z[b] * 1000) for b in core}); return q
def clip(name, length, keys, loop=False, hit=None, settle=False):
    """열쇠 자세로 만드는 동작. keys = [(초, 자세)]. 적지 않은 관절은 앞뒤 열쇠 사이를 그대로 지난다. loop면 처음 자세가 끝에 한 번 더 온다. hit = 맞는 순간(초), settle = 쓰러진 몸을 바닥에 앉힌다.
    무게를 내는 법: 예비(느리게 반대로) → 타격(2~4프레임) → 지나침 → 천천히 돌아옴. 엉덩이가 먼저, 머리가 나중."""
    ch = {}
    for t, p in keys: [ch.setdefault(k, []).append((t, tuple(map(float, v)))) for k, v in p.items()]
    F_ = {}
    for k, L in ch.items():
        if L[0][0] > 0: L.insert(0, (0., (0.,) * len(L[0][1])))
        if loop and L[-1][0] < length: L.append((length, L[0][1]))
        F_[k] = ([a for a, _ in L], [b for _, b in L])
    memo = {}
    def fn(t):
        t = round(t, 4)
        if t not in memo: memo[t] = {k: tuple(pchip(T, Y, np.array([t]), loop)[0]) for k, (T, Y) in F_.items()}
        return memo[t]
    bake_clip(name, length, fn, loop, hit=hit, settle=settle)
def gait(name, period, speed, phase, duty, lift, body, heel=35, fold=55, shift={}, wide={}):
    """걷기·달리기. period 한 걸음 주기(초), speed m/s, phase {다리: 0~1}, duty 땅에 붙은 비율(걷기 .6~.7, 달리기 .3~.4), lift 발 드는 높이.
    body(p) = 위상 p(0~1)의 몸 자세. heel = 밀어낼 때 뒤꿈치 들림, fold = 발을 옮길 때 접힘(도). shift {다리: x} = 발이 놓이는 앞뒤 자리 보정, wide {다리: y}.
    보기: 느린 네발 걸음 BL 0, FL .25, BR .5, FR .75 / 속보 BL=FR 0, BR=FL .5 / 습보 BL 0, BR .12, FL .45, FR .57 / 여섯 다리는 셋씩 .0/.5."""
    period = round(period * FPS) / FPS; S_ = speed * period * duty; g = lambda l, t: ((t / period + phase[l]) % 1) < duty - 1e-6
    def fn(t):
        p = (t / period) % 1; q = dict(body(p))
        for l in phase:
            u = (p + phase[l]) % 1; sx = shift.get(l, 0); sy = wide.get(l, 0)
            if u < duty: a = u / duty; x, z = S_ * (.5 - a), 0; h = heel * float(sm(.55, 1, a)) ** 1.5; toe = 0
            else:
                a = (u - duty) / (1 - duty); v = -min(speed * period * (1 - duty), .5 * S_); x = (2 * a ** 3 - 3 * a * a + 1) * -S_ / 2 + (a ** 3 - 2 * a * a + a) * v + (3 * a * a - 2 * a ** 3) * S_ / 2 + (a ** 3 - a * a) * v; z = lift * math.sin(math.pi * a ** .8) ** 1.3; h = heel * (1 - float(sm(0, .3, a))) + fold * math.sin(math.pi * min(1, a * 1.15)) ** 2 * (1 - a * .4) - 12 * float(sm(.6, .85, a)) * float(sm(1, .9, a)); toe = -45 * math.sin(math.pi * min(1, a * 1.4)) ** 2 + 12 * float(sm(.6, .85, a)) * float(sm(1, .93, a))
            q[l] = (x + sx, sy, z, h, toe)
        return q
    bake_clip(name, period, fn, True, g, speed, info=dict(speed=speed))
def wave(p, a, k=1, ph=0.): return a * math.sin(2 * math.pi * (k * p + ph))

# ====================================================== 동작 그림과 내보내기 ======================================================
def play(name, frame):
    """동작 name의 프레임 자세로 만든다(그림용)."""
    for t in RIG.animation_data.nla_tracks: t.mute = True
    RIG.animation_data.action = CLIPS[name]; RIG.animation_data.action_slot = CLIPS[name].slots[0]; bpy.context.scene.frame_set(int(frame))
def film(names=None, n=8, cols=8, view=(.15, -1, .12), w=400, h=270, zoom=1.1, at=None, tag="film", samples=16):
    """동작마다 프레임 n장을 한 줄로 이은 그림 {tag}.jpg."""
    names = names or list(CLIPS); gpu(samples); play(names[0], 1); c, R = stage([bpy.data.objects["Mesh"]], human=False); c = V(at) if at else V((c.x, c.y, c.z)); rows = []
    for nm in names:
        L = CLIPS[nm].frame_range[1]; row = []
        for i in range(n): play(nm, 1 + (L - 1) * i / (n - (0 if INFO[nm]["loop"] else 1))); f = shot("_f", c, view, R * 4.6 / zoom, (w, h)); im = bpy.data.images.load(f, check_existing=False); px = np.empty(w * h * 4, F32); im.pixels.foreach_get(px); row.append(px.reshape(h, w, 4)); bpy.data.images.remove(im)
        while len(row) % cols: row.append(np.zeros_like(row[0]))
        rows += [np.concatenate(row[i:i + cols], 1) for i in range(0, len(row), cols)]
    A = np.concatenate(rows[::-1], 0); im = bpy.data.images.new("film", A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = f"{OUT}/{NAME}_{tag}.jpg"; im.file_format = "JPEG"; im.save(); os.remove(f"{OUT}/_f.jpg"); log("동작 그림", tag, names)
def save(origin="ground", radius=None, height=None, **extra):
    """blend, fbx, json을 쓰고 FBX를 다시 불러와 배율·뼈·동작·발 자리를 확인한다."""
    ad = RIG.animation_data; ad.action = None; S = bpy.context.scene; [ad.nla_tracks.remove(t) for t in list(ad.nla_tracks)]
    for n, a in CLIPS.items(): t = ad.nla_tracks.new(); t.name = n; s = t.strips.new(n, 1, a); s.name = n; t.mute = True
    for b in RIG.pose.bones: b.rotation_quaternion = (1, 0, 0, 0); b.location = (0, 0, 0)
    bpy.context.view_layer.update(); o = bpy.data.objects["Mesh"]; P = getP(o); mn, mx = P.min(0), P.max(0); sp = {k.lower() + "Speed": round(v["speed"], 3) for k, v in INFO.items() if "speed" in v}
    J = dict(name=NAME, clips=INFO, **sp, height=round(float(height or mx[2]), 3), radius=round(float(radius or (mx[1] - mn[1]) / 2), 3), length=round(float(mx[0] - mn[0]), 3), origin=origin, triangles=len(tris(o.data)), bones=len(BONES), **extra); json.dump(J, open(f"{OUT}/{NAME}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    [O_ for O_ in [bpy.data.objects.remove(x) for x in list(bpy.data.objects) if x.type in ("LIGHT", "CAMERA") or x.name.startswith("st_")]]; bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}.blend"); S.render.fps = FPS; S.frame_start, S.frame_end = 1, 1; [setattr(t, "mute", False) for t in ad.nla_tracks]; pick([RIG, o] + MARKS)
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{NAME}.fbx", use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY"}, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True, bake_anim_simplify_factor=0, apply_scale_options="FBX_SCALE_ALL")
    chk = {}; tip = [l["c"][-1] for l in LEGS.values()] + ["Head"] * ("Head" in BONES); [setattr(t, "mute", True) for t in ad.nla_tracks]
    for n in CLIPS: play(n, 1 + INFO[n]["length"] * FPS * .4 // 1); chk[n] = {b: RIG.matrix_world @ RIG.pose.bones[b].head for b in tip}
    old = set(BONES); BR = {b: V(BONES[b][1]) for b in tip}; clips = {n: INFO[n]["length"] for n in CLIPS}; nm = NAME; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps = FPS; bpy.ops.import_scene.fbx(filepath=f"{OUT}/{nm}.fbx"); r = next(x for x in bpy.data.objects if x.type == "ARMATURE"); m = next(x for x in bpy.data.objects if x.type == "MESH"); v = np.array([m.matrix_world @ V(c) for c in m.bound_box]); worst = 0.; got = []; gap = {}; fcs = lambda a: [c for l in a.layers for st in l.strips for cb in st.channelbags for c in cb.fcurves]
    for a in bpy.data.actions:
        n = a.name.split("|")[-2 if a.name.count("|") > 1 else -1]; n = n if n in clips else next((k for k in clips if k in a.name.split("|")), None)
        if not n or not any(c.data_path.startswith("pose.bones") for c in fcs(a)): continue     # 뼈대의 동작만 본다(붙는 자리 같은 물체의 동작을 뼈대에 걸지 않는다)
        loc = {}                                                                           # 자식 뼈의 머리가 부모 뼈에서 벌어진 거리: 뼈의 자리 곡선이 곧 그 값이다
        for c in fcs(a):
            if c.data_path.startswith("pose.bones") and c.data_path.endswith("location"): co = np.empty(len(c.keyframe_points) * 2, F32); c.keyframe_points.foreach_get("co", co); loc.setdefault(c.data_path.split('"')[1], {})[c.array_index] = co.reshape(-1, 2)
        for b, ax in loc.items():
            if b not in BONES or not BONES[b][0]: continue
            fr = np.unique(np.concatenate([v[:, 0] for v in ax.values()])); e = np.sqrt(sum(np.interp(fr, v[:, 0], v[:, 1]) ** 2 for v in ax.values())); k = int(e.argmax())
            if e[k] > gap.get(b, (0,))[0]: gap[b] = (float(e[k]), n, int(fr[k]))
        r.animation_data.action = a; r.animation_data.action_slot = a.slots[0]; bpy.context.scene.frame_set(int(1 + clips[n] * FPS * .4 // 1)); got.append((a.name, round(float(a.frame_range[1] - a.frame_range[0]) / FPS, 2))); worst = max(worst, max((r.matrix_world @ r.pose.bones[b].head - q).length for b, q in chk[n].items()))
    log("다시 불러옴", "크기(m)", (v.max(0) - v.min(0)).round(3), "뼈대 배율", tuple(round(x, 3) for x in r.scale), "빠진 뼈", sorted(old - set(b.name for b in r.data.bones)), "기준점", sorted(x.name for x in bpy.data.objects if x.type == "EMPTY")); log("테이크", got); log("뼈 자리 가장 큰 차이(mm)", round(worst * 1000, 2), "(이 자세들은 바인드에서", round(max((q - BR[b]).length for c in chk.values() for b, q in c.items()) * 1000), "mm까지 움직임)")
    bad = {b: (round(e * 1000, 1), n, f) for b, (e, n, f) in sorted(gap.items(), key=lambda q: -q[1][0]) if e > .001 and b not in MOVED}; log("관절 벌어짐(mm, 동작, 프레임)", "실패: " + str(bad) if bad else "통과", "일부러 옮긴 뼈", {b: round(gap[b][0] * 1000) for b in sorted(MOVED) if b in gap})
