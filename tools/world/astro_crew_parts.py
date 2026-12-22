"""개척 선단 우주인 6명의 투구·장비 형태(순수 numpy, Blender 없이도 돈다). astro_crew_build.py가 읽어 메시로 만든다.
좌표: 1 = 10cm, 가슴 가운데 = 원점(wear_build.py의 BODY와 같다), 앞 +X, 왼쪽 +Y, 위 +Z, 땅 z = -13.2. 팔을 내린 표준 몸(REF) 위에서 만들고,
뼈마다의 무게로 실제 뼈대(쉬는 자세, 사람마다 다른 뼈 길이)로 옮긴다. 팔다리 조각은 limb() 안에서 만든다: x = 뼈를 따라 아래로, y = 앞, z = 바깥(오른쪽 몸 기준, 왼쪽은 거울상)."""
import math, zlib
import numpy as np
A = lambda *p: np.array(p, float); pi = math.pi; rad = math.radians; sin, cos = math.sin, math.cos
nrm = lambda v: np.asarray(v, float) / max(1e-9, np.linalg.norm(v))

# ---------- 표준 뼈대(팔 내림) ----------
REF = dict(Hips=A(0, 0, -3.7), Spine=A(0, 0, -2.6), Chest=A(0, 0, -1.2), UpperChest=A(0, 0, .5), Neck=A(0, 0, 2.4), Head=A(.08, 0, 3.1), HeadTop=A(.12, 0, 5.28))
for s_, y_ in (("_L", 1), ("_R", -1)): REF.update({"Shoulder" + s_: A(0, .4 * y_, 1.9), "UpperArm" + s_: A(0, 2.3 * y_, 1.7), "LowerArm" + s_: A(0, 2.7 * y_, -1.3), "Hand" + s_: A(.5, 2.75 * y_, -3.9), "HandEnd" + s_: A(.75, 2.75 * y_, -4.9), "UpperLeg" + s_: A(0, .95 * y_, -4.0), "LowerLeg" + s_: A(0, 1.0 * y_, -8.6), "Foot" + s_: A(0, 1.0 * y_, -12.4), "Toe" + s_: A(1.2, 1.0 * y_, -12.9)})
NEXT = dict(UpperArm="LowerArm", LowerArm="Hand", Hand="HandEnd", UpperLeg="LowerLeg", LowerLeg="Foot")
def limb_frame(J, b, s):
    """팔다리 뼈의 틀(4x4). 오른쪽 기준: x 아래, y 앞, z 바깥. 왼쪽은 y 거울 뒤의 틀이라 det < 0."""
    p, q = J[b + s], J[NEXT[b] + s]; x = nrm(q - p); f = A(1, 0, 0); y = nrm(f - x * f.dot(x)); z = np.cross(x, y) * (1 if s == "_R" else -1); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, p; return M

# ---------- 조각 모으기 ----------
P = []; _X = [np.eye(4)]; _B = ["UpperChest"]; _T = [0]
def add(v, f, m, bone=None, out=None):
    """v (n,3), f 면 목록. 닫힌 덩어리는 부피로, 열린 판은 out(가운데에서 바깥)으로 면 방향을 맞춘다."""
    v = np.asarray(v, float); F = []
    for q in f:
        q = [k for i, k in enumerate(q) if np.linalg.norm(v[k] - v[q[i - 1]]) > 1e-5]
        if len(q) >= 3: F.append(q)
    s = 0
    for q in F:
        for i in range(1, len(q) - 1):
            a, b, c = v[q[0]], v[q[i]], v[q[i + 1]]; n = np.cross(b - a, c - a); s += n.dot(a if out is None else out(a) if callable(out) else out)
    if s < 0: F = [q[::-1] for q in F]
    M = _X[-1]; v = v @ M[:3, :3].T + M[:3, 3]
    if np.linalg.det(M[:3, :3]) < 0: F = [q[::-1] for q in F]
    P.append(dict(v=v, f=F, m=m, bone=bone or _B[-1])); return P[-1]
class grp:
    """안의 조각을 M으로 옮긴다."""
    def __init__(s, M): s.M = M
    def __enter__(s): _X.append(_X[-1] @ s.M)
    def __exit__(s, *a): _X.pop()
class bone:
    def __init__(s, b): s.b = b
    def __enter__(s): _B.append(s.b)
    def __exit__(s, *a): _B.pop()
class limb:
    """팔다리 하나. side = "_R" 또는 "_L"."""
    def __init__(s, b, side): s.b, s.s = b, side
    def __enter__(s): _B.append(s.b + s.s); _X.append(limb_frame(REF, s.b, s.s))
    def __exit__(s, *a): _B.pop(); _X.pop()
class foot:
    def __init__(s, side): s.s = side
    def __enter__(s): _B.append("Foot" + s.s); M = np.eye(4); M[:3, 3] = REF["Foot" + s.s]; M[1, 1] = 1 if s.s == "_L" else -1; _X.append(M)
    def __exit__(s, *a): _B.pop(); _X.pop()
class both:
    """왼쪽(+Y)만 만들면 오른쪽에 거울상을 더한다. 몸통 조각용."""
    def __enter__(s): s.n = len(P)
    def __exit__(s, *a):
        for p in P[s.n:]:
            b = p["bone"]; b = b[:-2] + "_R" if isinstance(b, str) and b.endswith("_L") else b
            if callable(b): g = b; b = lambda v, g=g: {k[:-2] + dict(_L="_R", _R="_L")[k[-2:]] if k[-2:] in ("_L", "_R") else k: w for k, w in g(v * A(1, -1, 1)).items()}
            P.append(dict(v=p["v"] * A(1, -1, 1), f=[q[::-1] for q in p["f"]], m=p["m"], bone=b))
def T(x=0, y=0, z=0, rx=0, ry=0, rz=0):
    c, s = cos, sin; X = np.array([[1, 0, 0], [0, c(rx), -s(rx)], [0, s(rx), c(rx)]]); Y = np.array([[c(ry), 0, s(ry)], [0, 1, 0], [-s(ry), 0, c(ry)]]); Z = np.array([[c(rz), -s(rz), 0], [s(rz), c(rz), 0], [0, 0, 1]]); M = np.eye(4); M[:3, :3] = Z @ Y @ X; M[:3, 3] = (x, y, z); return M
def axis(p, d, up=(0, 0, 1)):
    """+X가 d를 보는 틀."""
    x = nrm(d); u = A(*up); u = A(0, 1, 0) if abs(x.dot(nrm(u))) > .98 else u; y = nrm(np.cross(u, x)); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, np.cross(x, y), p; return M

# ---------- 기본 조각 ----------
def loft(S, m, cap=True, ring=False, **k):
    S = [np.asarray(s, float) for s in S]; n = len(S[0]); F = []; R = len(S)
    for i in range(R if ring else R - 1): a, b = i * n, (i + 1) % R * n; F += [(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    if cap and not ring: F += [tuple(range(n))[::-1], tuple(range((R - 1) * n, R * n))]
    return add(np.vstack(S), F, m, **k)
def oct8(p, q, c): return [(-p + c, -q), (p - c, -q), (p, -q + c), (p, q - c), (p - c, q), (-p + c, q), (-p, q - c), (-p, -q + c)]
def box(c, s, m, b=.04, rot=(0, 0, 0)):
    """모를 친 상자. b = 모따기(0이면 민 상자)."""
    x, y, z = (k / 2 for k in s); b = min(b, x * .6, y * .6, z * .6)
    with grp(T(*c, *rot)):
        if b < .012: return loft([[(a, d, h) for a, d in ((-x, -y), (x, -y), (x, y), (-x, y))] for h in (-z, z)], m)
        return loft([[(a, d, h) for a, d in oct8(x - e, y - e, b)] for h, e in ((-z, b), (-z + b, 0), (z - b, 0), (z, b))], m)
def lx(rows, m):
    """X로 굵기가 변하는 모 친 덩어리. (x, 반폭y, z0, z1, 모따기)"""
    return loft([[(x, a, (z0 + z1) / 2 + b) for a, b in oct8(w, (z1 - z0) / 2, c)] for x, w, z0, z1, c in rows], m)
def lz(rows, m, at=(0, 0)): return loft([[(at[0] + a, at[1] + b, z) for a, b in oct8(p, q, c)] for z, p, q, c in rows], m)
def lathe(prof, m, n=16, c=(0, 0, 0), ax=(0, 0, 1), hollow=False):
    """(축 거리, 반지름)을 돌린다. hollow면 처음과 끝을 이어 고리가 된다."""
    with grp(axis(c, ax)): return loft([[(t, r * cos(2 * pi * k / n), r * sin(2 * pi * k / n)) for k in range(n)] for t, r in prof], m, True, hollow)
def cyl(p, q, r, m, n=14, r2=None, b=0):
    p, q = A(*p), A(*q); L = np.linalg.norm(q - p); r2 = r if r2 is None else r2; pr = [(0, r), (L, r2)] if not b else [(0, r - b), (b, r), (L - b, r2), (L, r2 - b)]; return lathe(pr, m, n, p, q - p)
def torus(c, ax, R, r, m, n=20, k=6): return lathe([(r * sin(2 * pi * i / k), R + r * cos(2 * pi * i / k)) for i in range(k)], m, n, c, ax, True)
def smooth(pts, k):
    R = np.array(pts, float); R = np.vstack([2 * R[0] - R[1], R, 2 * R[-1] - R[-2]]); o = []
    for u in np.linspace(0, len(pts) - 1 - 1e-6, k): i = int(u); t = u - i; a, b, c, d = R[i:i + 4]; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(o)
def sweep(Q, sec, m, up=None, **k):
    """점들 Q를 따라 단면 sec(i) → [(옆, 위)…]을 민다."""
    S = []; u = A(0, 0, 1) if up is None else A(*up)
    for i, p in enumerate(Q):
        d = nrm(Q[min(i + 1, len(Q) - 1)] - Q[max(i - 1, 0)]); a = u - d * u.dot(d)
        if np.linalg.norm(a) < .05: a = A(1, 0, 0) - d * d[0]
        u = nrm(a) if up is None else u; a = nrm(a); s = np.cross(d, a); S.append([p + s * x + a * y for x, y in sec(i)])
    return loft(S, m, **k)
def circ(r, n): return [(r * cos(2 * pi * j / n), r * sin(2 * pi * j / n)) for j in range(n)]
def hose(pts, r, m="rubber", n=7, k=14): Q = smooth(pts, k); return sweep(Q, lambda i: circ(r, n), m)
def corr(pts, r, m="rubber", gap=.15, n=9):
    Q = smooth(pts, 60); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; k = max(4, int(L[-1] / gap)) * 2 + 1; Q = np.stack([np.interp(np.linspace(0, L[-1], k), L, Q[:, j]) for j in range(3)], 1); return sweep(Q, lambda i: circ(r * (1 if i % 2 else .78), n), m)
def strap(Q, w, t, m, up=(0, 1, 0)): return sweep(np.asarray(Q, float), lambda i: [(-t / 2, -w / 2), (t / 2, -w / 2), (t / 2, w / 2), (-t / 2, w / 2)], m, up)
def ball(c, r, m, n=12, s=(1, 1, 1)): return loft([[(c[0] + s[0] * r * cos(a) * cos(t), c[1] + s[1] * r * cos(a) * sin(t), c[2] + s[2] * r * sin(a)) for t in np.arange(n) * 2 * pi / n] for a in np.linspace(-1.35, 1.35, n // 2 + 1)], m)
def bolt(p, d, r=.05): cyl(p, A(*p) + nrm(d) * r * .8, r, "steel", 6, r * .8)
def led(c, s, m="EmitCoil", rot=(0, 0, 0)): return box(c, s, m, 0, rot)

# ---------- 곡면과 그 위의 판 ----------
def se(a, e): return math.copysign(abs(a) ** (2 / e), a)
def tub(rows):
    """몸통·팔다리 겉면 S(각도, t, 띄움). rows = (t, 앞, 뒤, 반폭, 각진 정도). 각도 0 = 앞, 90 = 왼쪽(팔다리는 바깥)."""
    R = np.array(rows, float)
    def raw(a, t, o):
        t = min(max(t, R[0, 0]), R[-1, 0]); i = min(int(np.searchsorted(R[:, 0], t, "right")) - 1, len(R) - 2); u = (t - R[i, 0]) / (R[i + 1, 0] - R[i, 0]); G = np.vstack([R[max(i - 1, 0)], R[i], R[i + 1], R[min(i + 2, len(R) - 1)]]); a_, b, c, d = G; q = .5 * (2 * b + (c - a_) * u + (2 * a_ - 5 * b + 4 * c - d) * u * u + (3 * b - a_ - 3 * c + d) * u ** 3)
        f, k, w, e = q[1:]; c_ = (f + k) / 2; a = rad(a); return c_ + se(cos(a), e) * ((f - k) / 2 + o), se(sin(a), e) * (w + o)
    trunk = R[0, 0] < -1.5 and R[-1, 0] > 1
    def S(a, t, o=0): x, y = raw(a, t, o); return A(x, y, t) if trunk else A(t, x, y)
    return S
def sup(c, rf, rb, ry, rt, rd, e):
    """머리통 겉면 S(방향, 띄움)."""
    c = A(*c)
    def S(d, o=0): d = nrm(d); r = [(rf if d[0] > 0 else rb) + o, ry + o, (rt if d[2] > 0 else rd) + o]; return c + d * sum((abs(d[i]) / r[i]) ** e for i in range(3)) ** (-1 / e)
    return S
def yaw(H): return lambda a, t, o=0: H(A(cos(rad(t)) * cos(rad(a)), cos(rad(t)) * sin(rad(a)), sin(rad(t))), o)          # (좌우 각, 위아래 각)
def up_(S, a, t, o=0): return nrm(S(a, t, o + .1) - S(a, t, o))
def at(S, a, t, o=0, spin=0):
    """겉면 위의 틀: +X 바깥, +Z = t가 커지는 쪽."""
    p = S(a, t, o); n = up_(S, a, t, o); z = S(a, t + .05, o) - S(a, t - .05, o); z = nrm(z - n * n.dot(z)); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = n, np.cross(z, n), z, p; return M @ T(rx=spin)
def plate(S, out, m, t=.16, o=0.0, bev=.06, step=14, crown=0.0, kt=1.0, sym=False):
    """겉면 S를 따라 휜 장갑판. out = [(각, t)…] 둘레(별 모양이면 된다), o = 안쪽 띄움, t = 두께, bev = 모서리 경사 폭, kt = t축 1이 각도 몇 도에 해당하는지(머리는 1, 몸통은 약 25)."""
    if sym: out = out + [(-a, z) for a, z in out[::-1] if abs(a) > 1e-6]
    from scipy.spatial import Delaunay
    K = A(1, kt); O = [A(*q) * K for q in out]; O = O if sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(O, O[1:] + O[:1])) > 0 else O[::-1]; Q = []; I_ = []; w = bev / .028; nO = len(O)          # 각도 단위로 편 평면에서 둘레를 고르게 안으로 들인다
    ins = []
    for i in range(nO): a, b = nrm(O[i] - O[i - 1]), nrm(O[(i + 1) % nO] - O[i]); n1, n2 = A(-a[1], a[0]), A(-b[1], b[0]); ins.append(O[i] + (n1 + n2) / max(.45, 1 + n1.dot(n2)) * w)
    for i in range(nO):
        p, q = O[i], O[(i + 1) % nO]; n = max(1, int(np.linalg.norm(q - p) / step + .5)); Q += [p + (q - p) * k / n for k in range(n)]; I_ += [ins[i] + (ins[(i + 1) % nO] - ins[i]) * k / n for k in range(n)]
    Q, R = np.array(Q), np.array(I_); n = len(Q); c = R.mean(0); E1 = np.roll(R, -1, 0) - R; L2 = (E1 ** 2).sum(1) + 1e-9
    def dist(x): t = np.clip(((x - R) * E1).sum(1) / L2, 0, 1); return np.linalg.norm(R + E1 * t[:, None] - x, axis=1).min()
    def inside(x): y = np.roll(R, -1, 0); k = ((R[:, 1] > x[1]) != (y[:, 1] > x[1])) & (x[0] < (y[:, 0] - R[:, 0]) * (x[1] - R[:, 1]) / np.where(y[:, 1] == R[:, 1], 1e-9, y[:, 1] - R[:, 1]) + R[:, 0]); return k.sum() % 2 == 1
    g = step * 1.45; lo, hi = R.min(0), R.max(0); ax = [np.arange(-math.floor((c[k] - lo[k]) / g), math.floor((hi[k] - c[k]) / g) + 1) * g + c[k] for k in (0, 1)]; G = [A(x, y) for x in ax[0] for y in ax[1] if inside(A(x, y)) and dist(A(x, y)) > g * .42]
    dm = max([dist(x) for x in G] + [1e-6]); V = [S(*(q / K), h) for q, h in [(q, o) for q in Q] + [(q, o + t - bev * .8) for q in Q] + [(q, o + t) for q in R] + [(q, o + t + crown * (1 - (1 - dist(q) / dm) ** 2)) for q in G]]
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(2) for j in range(n)]; X = np.vstack([R] + ([G] if G else [])); X = X + 1e-5 * np.sin(np.arange(X.size) * 12.9).reshape(X.shape)
    for a, b, d in Delaunay(X).simplices:
        if inside((X[a] + X[b] + X[d]) / 3): u, v_ = X[b] - X[a], X[d] - X[a]; F.append(tuple(2 * n + int(k) for k in ((a, b, d) if u[0] * v_[1] - u[1] * v_[0] > 0 else (a, d, b))))
    return add(V, F, m, out=up_(S, *(c / K)))
def hoop(S, t, w, h, m, o=0.0, a0=0, a1=360, n=28):
    """겉면을 두르는 띠(높이 w, 두께 h)."""
    full = a1 - a0 >= 360; A_ = np.linspace(a0, a1, n + 1); A_ = A_[:-1] if full else A_; b = min(h * .5, w * .25); return loft([[S(a, t + d, o + e) for d, e in ((-w / 2, 0), (-w / 2, h - b), (-w / 2 + b, h), (w / 2 - b, h), (w / 2, h - b), (w / 2, 0))] for a in A_], m, True, full)
def belt(S, path, w, h, m, o=0.02, k=20):
    """겉면을 따라 비스듬히 지나는 끈. path = [(각, t)…]"""
    Q = smooth(path, k); L = []
    for i, q in enumerate(Q): a, b = Q[max(i - 1, 0)], Q[min(i + 1, k - 1)]; n = up_(S, *q, o); d = nrm(S(*b, o) - S(*a, o)); s = nrm(np.cross(n, d)); p = S(*q, o); L.append([p - s * w / 2, p + s * w / 2, p + s * w * .42 + n * h, p - s * w * .42 + n * h])
    return loft(L, m)
def sheet(G, t, m, bone=None):
    """점 격자 G[i][j]를 두께 t의 천으로."""
    G = np.asarray(G, float); I, J = G.shape[:2]; du = np.gradient(G, axis=0); dv = np.gradient(G, axis=1); N = np.cross(du, dv); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; V = np.vstack([(G + N * t / 2).reshape(-1, 3), (G - N * t / 2).reshape(-1, 3)]); k = I * J; i_ = lambda i, j: i * J + j; F = []
    for i in range(I - 1):
        for j in range(J - 1): q = (i_(i, j), i_(i + 1, j), i_(i + 1, j + 1), i_(i, j + 1)); F += [q, tuple(k + x for x in q[::-1])]
    for i in range(I - 1): F += [(i_(i + 1, 0), i_(i, 0), k + i_(i, 0), k + i_(i + 1, 0)), (i_(i, J - 1), i_(i + 1, J - 1), k + i_(i + 1, J - 1), k + i_(i, J - 1))]
    for j in range(J - 1): F += [(i_(0, j), i_(0, j + 1), k + i_(0, j + 1), k + i_(0, j)), (i_(I - 1, j + 1), i_(I - 1, j), k + i_(I - 1, j), k + i_(I - 1, j + 1))]
    return add(V, F, m, bone)
def wob(x, s=0): return .5 * sin(1.7 * x + s) + .3 * sin(3.1 * x + 2.1 * s) + .2 * sin(5.3 * x + 1.3 * s)

# ---------- 투구 바탕: 앞(+X) 축 둘레의 극좌표. th = 앞에서 벌어진 각, ph = 위에서 왼쪽으로 도는 각 ----------
def open_(up, side, dn, e=2.6): return lambda ph: rad(1 / ((abs(cos(ph)) / (up if cos(ph) > 0 else dn)) ** e + (abs(sin(ph)) / side) ** e) ** (1 / e))
def pol(th, ph, tilt=0.0): x, z = cos(th), sin(th) * cos(ph); return A(x * cos(tilt) + z * sin(tilt), sin(th) * sin(ph), z * cos(tilt) - x * sin(tilt))
def shell(H, op, m, t=.13, zc=.35, n=32, k=8, tilt=0.0, fn=None, end=.985):
    """앞이 뚫린 투구 껍데기. zc 아래는 평평하게 잘린다(목이 지나가는 면)."""
    S = []; fn = fn or (lambda d, th, ph: 0)
    for i in range(-2, k + 1):
        r = []
        for j in range(n):
            ph = 2 * pi * j / n; a = op(ph); th = a if i <= 0 else a + (pi * end - a) * (i / k) ** 1.15; d = pol(th, ph, tilt); p = H(d, -.10 if i == -2 else t - .04 if i == -1 else t + fn(d, th, ph))
            if i == 0: p = H(pol(th + .035, ph, tilt), t + fn(d, th, ph))
            r.append(A(p[0], p[1], max(p[2], zc)))
        S.append(r)
    c = A(.12, 0, 1.62); add(S[-1], [tuple(range(n))], m, out=lambda a: a - c); return loft(S, m, False, out=lambda a: a - c)
def glass(H, op, o=.02, m="Glass", n=32, k=4, f=1.0, tilt=0.0):
    V = [H(pol(1e-4, 0, tilt), o)]; F = [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)]
    for i in range(1, k + 1): V += [H(pol(op(2 * pi * j / n) * f * i / k, 2 * pi * j / n, tilt), o) for j in range(n)]
    for i in range(k - 1): F += [(1 + i * n + j, 1 + (i + 1) * n + j, 1 + (i + 1) * n + (j + 1) % n, 1 + i * n + (j + 1) % n) for j in range(n)]
    c = A(.12, 0, 1.62); return add(V, F, m, out=lambda a: a - c)
def rim(H, op, w0, w1, t0, t1, m, n=32, tilt=0.0):
    """바이저 둘레 테. 구멍 안쪽 w0도 ~ 바깥 w1도, 띄움 t0 ~ t1."""
    b = (t1 - t0) * .35; sec = [(-w0, t0), (-w0, t1 - b), (-w0 * .4, t1), (w1 * .5, t1), (w1, t1 - b), (w1, t0)]; return loft([[H(pol(op(2 * pi * j / n) + rad(a), 2 * pi * j / n, tilt), o) for a, o in sec] for j in range(n)], m, ring=True)
def head_in(tone="skin", lights="EmitWhite", up=False):
    """바이저 안의 머리: 통신 두건, 어렴풋한 이마·코·턱, 귀덮개, 안쪽 등."""
    c = (.10, 0, 1.58); lathe([(-1.12, .30), (-1.0, .52), (-.65, .72), (-.2, .80), (.25, .82), (.65, .70), (.95, .42), (1.08, .12)], "fabric", 14, (.02, 0, 1.62)); loft([[(.10 + x, y * w, 1.58 + z) for y, x in ((-1, .10), (-.55, a), (0, b), (.55, a), (1, .10))] + [(.0, 0, 1.58 + z)] for z, w, a, b in ((-1.02, .32, .62, .70), (-.80, .46, .74, .84), (-.52, .55, .74, .86), (-.36, .58, .76, .86), (-.22, .60, .74, 1.02), (.08, .62, .66, .88), (.20, .64, .78, .86), (.50, .62, .78, .84), (.66, .52, .66, .72))], tone)
    with both(): cyl((.02, .72, 1.5), (.02, .92, 1.5), .30, "rubber", 10); box((.72, .30, 1.70), (.10, .30, .12), "rubber", .03); hose([(.05, .86, 1.3), (.5, .78, .95), (.86, .30, .84)], .035, "dark", 5, 6) if not up else None
    with both(): led((.62, .82, 1.28), (.34, .03, .06), lights, (0, 0, -.55))
def neck_seal(r=1.02, z0=-.2, m="gun"):
    lathe([(z0, r - .2), (z0, r), (z0 + .16, r + .05), (z0 + .30, r), (z0 + .30, r - .2)], m, 24, hollow=True)
    with bone("Neck"): lathe([(z0 + .2 + .09 * i, r * (.90 if i % 2 else .82)) for i in range(8)], "rubber", 20)

# ---------- 표준 몸 겉면 ----------
BODY = [(-4.6, 1.1, -1.2, 1.7, 2.4), (-3.6, 1.2, -1.25, 1.85, 2.5), (-2.7, 1.22, -1.12, 1.72, 2.4), (-1.4, 1.30, -1.20, 1.80, 2.5), (0, 1.48, -1.36, 2.04, 2.5), (.9, 1.52, -1.45, 2.12, 2.5), (1.6, 1.30, -1.40, 2.02, 2.4), (2.15, .95, -1.12, 1.55, 2.2), (2.6, .62, -.76, .85, 2.1)]
TS = tub(BODY); UA = tub([(-.7, .60, -.60, .55, 2.1), (0, .72, -.72, .66, 2.1), (1, .64, -.64, .60, 2.1), (3.0, .53, -.53, .53, 2.1)]); FA = tub([(-.2, .56, -.56, .54, 2.2), (.5, .66, -.66, .62, 2.4), (1.6, .58, -.58, .52, 2.4), (2.4, .47, -.47, .42, 2.3), (2.7, .46, -.46, .40, 2.3)])
TH = tub([(-.4, .95, -1.0, .95, 2.2), (.6, .96, -1.0, .93, 2.2), (2.4, .84, -.88, .80, 2.2), (4.2, .70, -.72, .68, 2.2), (4.6, .70, -.70, .68, 2.2)]); SH = tub([(-.5, .70, -.70, .66, 2.2), (.2, .72, -.70, .66, 2.2), (1.3, .60, -.86, .66, 2.2), (3.0, .54, -.62, .56, 2.2), (3.9, .56, -.60, .54, 2.2)])
def w_torso(v):
    K = [("Hips", -9), ("Spine", -2.6), ("Chest", -1.2), ("UpperChest", .5)]; W = {}; z = v[2]
    for i, (b, z0) in enumerate(K): a = 1 if i == 0 else min(1, max(0, (z - z0 + .5) / 1.0)); W[b] = a; W[K[i - 1][0]] = W[K[i - 1][0]] * (1 - a) if i else W[b]
    return {b: w for b, w in W.items() if w > .01}
# 옷자락 뼈: 이름 → (부모, 머리, 꼬리). 앞(F)·뒤(B), 왼쪽(L)·오른쪽(R) 넷이 고관절 자리에서 두 마디씩. 덮개천은 앞뒤 하나씩
CLOTH_BONES = {f"Cloth_{f}{s}_{i}": (f"Cloth_{f}{s}_1" if i == 2 else "Hips", A(0, .97 * y, -3.9 if i == 1 else -6.4), A(0, .97 * y, -6.4 if i == 1 else -8.6)) for f in "FB" for s, y in (("L", 1), ("R", -1)) for i in (1, 2)}
CLOTH_BONES.update({f"Cloth_Cape{f}": ("UpperChest", A(x, 0, 1.6), A(x * 1.1, 0, -1.4)) for f, x in (("F", 1.4), ("B", -1.5))})
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
def w_skirt(v):
    """허리에서 내려온 천: 위는 골반, 아래는 옷자락 뼈(앞뒤·좌우로 나뉘어 허벅지를 따라간다)."""
    k = ss(-3.3, -4.7, v[2]); e = ss(-5.7, -7.1, v[2]); l = ss(-.55, .55, v[1]); f = ss(-.7, .7, v[0]); W = {"Hips": 1 - k}
    for n, q in (("FL", f * l), ("FR", f * (1 - l)), ("BL", (1 - f) * l), ("BR", (1 - f) * (1 - l))): W[f"Cloth_{n}_1"] = k * q * (1 - e); W[f"Cloth_{n}_2"] = k * q * e
    return {b: w for b, w in W.items() if w > .01}
def w_cape(v):
    q = .75 * min(1, max(0, (abs(v[1]) - 1.5) / 1.1)) * min(1, max(0, (2.6 - v[2]) / 1.0)); s = "_L" if v[1] > 0 else "_R"; c = (1 - q) * .85 * ss(1.5, -1.2, v[2]); f = ss(-.6, .6, v[0]); return {b: w for b, w in (("UpperChest", 1 - q - c), ("UpperArm" + s, q), ("Cloth_CapeF", c * f), ("Cloth_CapeB", c * (1 - f))) if w > .01}
def mannequin():
    """점토 그림용 우주복 대역. 완성본에는 human_kit의 몸을 쓴다."""
    m = "suit"; loft([[TS(a, z) for a in range(0, 360, 12)] for z in np.linspace(-4.6, 2.6, 26)], m, bone=w_torso); 
    with bone("Neck"): cyl((0, 0, 2.3), (.08, 0, 3.4), .64, m)
    for s in ("_R", "_L"):
        for b, S, z in (("UpperArm", UA, np.linspace(-.7, 3, 9)), ("LowerArm", FA, np.linspace(-.2, 2.7, 8)), ("UpperLeg", TH, np.linspace(-.4, 4.6, 10)), ("LowerLeg", SH, np.linspace(-.5, 3.9, 10))):
            with limb(b, s): loft([[S(a, t) for a in range(0, 360, 20)] for t in z], m)
        with limb("Hand", s):
            lx([(-.1, .30, -.22, .22, .1), (.3, .46, -.22, .22, .1), (.95, .44, -.18, .18, .1)], "glove")
            for k in range(4): hose([(.9, .33 - .22 * k, 0), (1.3, .34 - .22 * k, -.05), (1.75 - .1 * abs(k - 1.4), .32 - .21 * k, -.28)], .115, "glove", 7, 5)
            hose([(.15, .35, -.05), (.55, .66, -.15), (.95, .74, -.3)], .13, "glove", 7, 5)
        with limb("LowerLeg", s): lathe([(2.0, .78), (2.1, .84), (3.0, .74), (3.8, .72)], "glove", 16, (0, -.05, 0), (1, 0, 0))
        with foot(s): lx([(-.95, .42, -.8, .2, .15), (-.6, .52, -.8, .35, .2), (.4, .56, -.8, .25, .25), (1.2, .58, -.8, -.15, .2), (1.75, .44, -.8, -.35, .15)], "glove")

# ---------- 함께 쓰는 작은 것 ----------
def pouch(S, a, t, w, h, d, m="canvas", mc="canvas2", o=.05, spin=0):
    with grp(at(S, a, t, o, spin)):
        lz([(-h * .5, d * .38, w * .44, .06), (-h * .4, d * .5, w * .5, .08), (h * .34, d * .5, w * .5, .08), (h * .38, d * .42, w * .46, .06)], m, (d * .5, 0)); lz([(h * .22, d * .55, w * .53, .07), (h * .46, d * .55, w * .53, .07), (h * .54, d * .44, w * .47, .07)], mc, (d * .5, 0)); box((d * 1.05, 0, h * .12), (.06, w * .28, h * .30), "dark", .02)
def buckle(S, a, t, w=.42, h=.32, o=.12, spin=0):
    with grp(at(S, a, t, o, spin)): box((0, 0, 0), (.14, w, h), "dark", .04); box((.08, 0, 0), (.05, w * .5, h * .5), "steel", .015)
def tally(S, a, t, o, n=4, h=.34, g=.11, m="chalk", spin=0):
    """손으로 그은 셈 표시(글자가 아니다)."""
    with grp(at(S, a, t, o, spin)):
        for i in range(n): box((0, (i - (n - 1) / 2) * g, .02 * (-1) ** i), (.012, .028, h * (1 - .12 * (i % 3))), m, 0, (.10 * (i % 3 - 1), 0, 0))
        box((.002, 0, 0), (.012, .028, g * n * 1.25), m, 0, (1.15, 0, 0))
def charm(p, L, things, m="cord"):
    """끈에 매단 개인 물건. things = [(종류, 재질)…] 아래로 차례로."""
    p = A(*p); hose([p, p + A(.05, .04, -L * .5), p + A(.03, .01, -L)], .022, m, 5, 6); z = p + A(.03, .01, -L)
    for k, (kind, mm) in enumerate(things):
        c = z + A(.02, .05 * (-1) ** k, -.10 - .17 * k)
        if kind == "nut": torus(c, (1, .3 * k - .3, .2), .085, .035, mm, 6, 4)
        elif kind == "bead": ball(c, .07, mm, 8)
        elif kind == "stone": ball(c + A(0, 0, -.06), .13, mm, 6, (.8, 1, 1.3))
        elif kind == "tag": box(c + A(0, 0, -.06), (.02, .16, .26), mm, 0, (.15 * (-1) ** k, 0, .2 * k))
        elif kind == "ribbon": sheet([[c + A(.02 * sin(4 * u) + .05 * u, (v - .5) * .16 + .05 * sin(3 * u), -.55 * u) for v in (0, .5, 1)] for u in np.linspace(0, 1, 6)], .012, mm)
        elif kind == "feather": sheet([[c + A(.06 * u * u, (v - .5) * .20 * sin(pi * min(1, .15 + u * .9)), -.6 * u) for v in (0, .5, 1)] for u in np.linspace(0, 1, 6)], .012, mm)
def patch(S, a, t, w, h, m, o=.03, spin=0, st="cord"):
    """덧대어 꿰맨 천 조각. 둘레 바늘땀."""
    c = [(-.5, -.42), (.42, -.5), (.5, .40), (-.40, .5)]; k = spin; F = at(S, a, t, o, spin); add([(F @ A(.0, x * w, y * h, 1))[:3] for x, y in c] + [(F @ A(.035, x * w * .94, y * h * .94, 1))[:3] for x, y in c], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
    with grp(F):
        for i in range(4):
            p, q = A(*c[i]) * A(w, h), A(*c[(i + 1) % 4]) * A(w, h)
            for u in (.2, .5, .8): x = p + (q - p) * u; box((.04, *(x * .92)), (.02, .10, .022), st, 0, (math.atan2(q[1] - p[1], q[0] - p[0]) + pi / 2, 0, 0))
def pack_straps(S=None, m="canvas2", w=.5, o=.10):
    S = S or TS
    with both(): belt(S, [(142, -.4), (138, 1.3), (118, 2.15), (90, 2.36), (62, 2.15), (45, 1.4), (47, .2), (62, -.9), (95, -1.4), (128, -1.4)], w, .13, m, o, 30)
def ribs(c, d, n, g, s, m="dark", rot=(0, 0, 0)): [box(A(*c) + A(*d) * g * (i - (n - 1) / 2), s, m, .015, rot) for i in range(n)]
def link(p, q, w, h0, h1, m, b=.05):
    """두 점을 잇는 각진 팔."""
    p, q = A(*p), A(*q); L = np.linalg.norm(q - p)
    with grp(axis(p, q - p)): lx([(-.12, w * .8, -h0 * .7, h0 * .7, b), (.15, w, -h0, h0, b), (L - .2, w, -h1, h1, b), (L + .06, w * .8, -h1 * .7, h1 * .7, b * .8)], m)
def lamp(p, d, r, m="shell", e="EmitWhite", L=.5):
    d = nrm(d); lathe([(-L, r * .45), (-L * .8, r * .72), (-.05, r * .85), (.06, r * 1.08), (.14, r * 1.08), (.14, r * .92), (.05, r * .86)], m, 16, p, d); cyl(A(*p) + d * .04, A(*p) + d * .09, r * .88, e, 16); [cyl(A(*p) - d * (L * (.35 + .18 * i)), A(*p) - d * (L * (.35 + .18 * i) - .05), r * .95, "dark", 14) for i in range(3)]
HZ = T(.02, 0, 2.20) @ np.diag([.93, .93, .93, 1])                       # 투구는 목 고리째 어깨에 묻고 7% 줄인다
class helmet:
    """투구 좌표(목 고리 = 0)에서 만들고 Head 뼈에 붙인다."""
    def __enter__(s): _B.append("Head"); _X.append(HZ)
    def __exit__(s, *a): _B.pop(); _X.pop()
EAR = (.12, 0, 1.62)

# ---------- 투구의 기계눈과 표시등, 다리를 채우는 천 ----------
def arc(H, op, a0, a1, off, w, o, m="EmitCoil", n=9, h=.03, tilt=0.0):
    """바이저 둘레를 따라 도는 가는 빛 줄. a = 위에서 왼쪽으로 도는 각(도), off = 테 바깥(+)·안쪽(-) 각도."""
    return loft([[H(pol(op(p) + rad(off + d), p, tilt), o + e) for d, e in ((-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h))] for p in np.linspace(rad(a0), rad(a1), n)], m)
def eyes(S, a, t, L, o=.12, spin=0, m="gun"):
    """겉면에 앉은 감지기 묶음. L = [(옆, 위, 반지름)…]"""
    with grp(at(S, a, t, o, spin)):
        y0, y1, z0, z1 = min(y - r for y, z, r in L) - .06, max(y + r for y, z, r in L) + .06, min(z - r for y, z, r in L) - .06, max(z + r for y, z, r in L) + .06; lx([(-.08, (y1 - y0) / 2, z0, z1, .06), (.10, (y1 - y0) / 2, z0, z1, .06), (.15, (y1 - y0) / 2 - .04, z0 + .04, z1 - .04, .05)], m) if abs(y0 + y1) < .02 else box((.03, (y0 + y1) / 2, (z0 + z1) / 2), (.24, y1 - y0, z1 - z0), m, .05)
        for y, z, r in L: cyl((.13, y, z), (.21, y, z), r, "dark", 12); cyl((.20, y, z), (.225, y, z), r * .72, "lens", 10)
HUD0 = [(-24, 9, .20, .022), (-24, 5, .13, .022), (-24, 1, .17, .022), (23, -8, .05, .12), (27, -8, .05, .12)]
def projector(H, op, m="gun", y=0.0, hud=HUD0):
    """바이저 안쪽 이마의 작은 투영기: 렌즈 둘과 유리에 맺힌 짧은 빛 눈금."""
    d = pol(op(0) * .80, 0); p = H(d, -.16); box(p + A(-.06, y, .02), (.20, .52, .13), m, .03); [cyl(p + A(.02, y + q, -.02), p + A(.09, y + q, -.05), .045, "EmitCoil", 8) for q in (-.15, .15)]
    for a, t, w_, h_ in hud: c = H(A(cos(rad(t)) * cos(rad(a)), cos(rad(t)) * sin(rad(a)), sin(rad(t))), -.03); box(c, (.012, w_, h_), "EmitCoil", 0, (0, 0, rad(a)))
def collar(m="gun", r=1.0, z=2.24):
    """투구가 들어앉는 목 고리. 어깨에 얹혀 앞으로 조금 기운다."""
    with grp(T(.02, 0, z, 0, .10) @ np.diag([r, r, 1, 1])): lathe([(-.16, 1.02), (-.16, 1.30), (-.02, 1.42), (.14, 1.40), (.24, 1.28), (.24, 1.02)], m, 26, hollow=True); [box((1.36 * cos(a), 1.36 * sin(a), .06), (.20, .26, .24), "dark", .04, (0, 0, a)) for a in (rad(50), rad(-50), rad(130), rad(-130))]
def seam(S, a, t0, t1, m="canvas2", w=.10, h=.045): return belt(S, [(a, t0), (a + 2, (t0 + t1) / 2), (a, t1)], w, h, m, .02, 6)
def tucks(S, ts, a0, a1, m="canvas2", h=.09):
    """관절 앞뒤에 접힌 천 고랑: 가운데가 처진 반달꼴 도톰한 주름."""
    for i, t in enumerate(ts): Q = [S(a, t + .10 * sin(pi * u) * (-1) ** i, .02 + h * .35 * sin(pi * u)) for u, a in ((u, a0 + (a1 - a0) * u) for u in np.linspace(0, 1, 9))]; sweep(Q, lambda j: circ(h * (.35 + .65 * sin(pi * j / 8)), 6), m)

# ---------- 장화의 단단한 부분: 두 덩이 밑창, 앞코 판, 뒤꿈치 판, 발등 띠, 목 띠(치수는 human_player.boots와 같은 장화 겉면) ----------
_BT = tub([(.3, .5, -1.14, .47, 2.2), (.9, .55, -1.00, .49, 2.2), (1.5, .60, -.72, .535, 2.2), (2.1, .62, -.74, .575, 2.2), (2.7, .64, -.76, .60, 2.2)])
def boot_s(a, t, o=0): p = _BT(a, t, o); return A(p[1], p[2], p[0])
def boots_(cap="gun", heel="dark", band="canvas2", bucle="gun", cuff=2, lace=False):
    for s in ("_R", "_L"):
        def bend(v, s=s): t = ss(1.08, 1.55, v[0]); return {"Foot" + s: 1 - t, "Toe" + s: t}
        with foot(s), grp(T(0, .02, -.80)):
            with bone(bend):
                r = lambda L, z0, z1: [(x, w, z0, z1, .03) for x, w in L]
                lx(r([(-1.20, .30), (-1.02, .44), (-.60, .48), (.0, .47), (.60, .53), (1.10, .575), (1.30, .58), (1.55, .565), (1.90, .47), (2.16, .28)], .13, .37), "dark"); lx(r([(-1.24, .30), (-1.05, .465), (-.60, .51), (-.26, .51)], .0, .17), "rubber"); lx(r([(.12, .48), (.60, .555), (1.10, .60), (1.30, .605), (1.55, .59), (1.90, .495), (2.20, .28)], .0, .17), "rubber")
                for x, w in ((-.85, .50), (-.55, .52), (.40, .53), (.72, .58), (1.04, .61), (1.36, .615), (1.66, .565)): [box((x, q * w, .10), (.13, .07, .17), "rubber", 0) for q in (-1, 1)]              # 밑창 옆의 돌기
            HT = yaw(sup((1.35, 0, .42), .82, .95, .545, .47, .4, 2.35))
            with bone("Toe" + s): plate(HT, [(-84, -6), (84, -6), (80, 34), (52, 66), (-52, 66), (-80, 34)], cap, .09, .015, bev=.025, step=16)
            plate(boot_s, [(112, .36), (248, .36), (240, .92), (212, 1.20), (148, 1.20), (120, .92)], heel, .09, .01, bev=.025, step=22, kt=45)
            strap([(.50, -.55, .34), (.46, -.58, .78), (.40, -.39, 1.30), (.40, 0, 1.48), (.40, .39, 1.30), (.46, .58, .78), (.50, .55, .34)], .26, .08, band, (1, 0, 0)); box((.44, .62, .80), (.30, .08, .26), bucle, .02)
            if lace: [strap([(.62 + .20 * k, -.40, .98 - .12 * k), (.64 + .20 * k, 0, 1.22 - .14 * k), (.62 + .20 * k, .40, .98 - .12 * k)], .07, .05, "cord", (1, 0, 0)) for k in range(3)]
            with bone("LowerLeg" + s):
                for z in (1.92, 2.42)[:cuff]: loft([[boot_s(a, z + d, o) for d, o in ((-.10, .0), (-.10, .06), (.10, .06), (.10, .0))] for a in range(0, 360, 24)], band, ring=True); box(boot_s(72, z, .09), (.22, .10, .24), bucle, .02, (0, 0, -.3))
