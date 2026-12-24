"""거리 함수로 두꺼운 주조 장갑판을 깎는 도구(numpy + openvdb). Blender를 켜지 않고 Blender에 든 파이썬으로 돌린다.
좌표 1 = 1m, 앞 +X, 왼쪽 +Y, 위 +Z. f(P) < 0 = 속. 조각은 물리적으로 두께가 있고, 가장자리 턱·홈·우묵한 판·찌그러짐까지 실제 형태다."""
import numpy as np, openvdb as vdb
A = lambda *v: np.array(v, np.float32); f32 = np.float32
def unit(v): v = np.asarray(v, float); return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
sm = lambda t: (lambda t: t * t * (3 - 2 * t))(np.clip(t, 0, 1))
def smax(a, b, k): h = np.clip(.5 + .5 * (a - b) / k, 0, 1); return b + (a - b) * h + k * h * (1 - h)
def smin(a, b, k): return -smax(-a, -b, k)
def cham(a, b, c=.012, k=.0015): return smax(smax(a, b, k), (a + b + c) * .70711, k)
def facet(P, n, p, R=0):
    n = unit(n).astype(f32); p = A(*p)
    if not R: return (P - p) @ n
    return np.linalg.norm(P - (p - n * f32(R)), axis=1) - f32(R)
def hull(fs, c=.014, k=.004, R=1.1, sym=False):
    k = k * .5                                                                             # 모따기 줄을 또렷하게
    """fs = [(법선, 지나는 점[, 휜 반지름])]. 면마다 살짝 배가 부르고 사이는 모따기."""
    def f(P):
        if sym: P = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1)
        d = None
        for i, q in enumerate(fs): e = facet(P, q[0], q[1], q[2] if len(q) > 2 else R); d = e if d is None else cham(d, e, c * (.45, 1.35, .22, .8, 1.7, .35, 1.0, .28)[i % 8], k)      # 모서리마다 폭이 다르다
        return d
    return f
def poly(u, v, pts, r=0.):
    """다각형까지의 부호 있는 거리(속이 -). r = 모서리 둥글기(밖으로)."""
    p = np.array(pts, f32); d = np.full(len(u), 9e9, f32); s = np.ones(len(u), bool)
    for i in range(len(p)):
        a, b = p[i], p[i - 1]; e = b - a; wu, wv = u - a[0], v - a[1]; t = np.clip((wu * e[0] + wv * e[1]) / (e @ e), 0, 1); d = np.minimum(d, (wu - e[0] * t) ** 2 + (wv - e[1] * t) ** 2); c = np.stack([v >= a[1], v < b[1], e[0] * wv > e[1] * wu]); s ^= c.all(0) | (~c).all(0)
    return np.where(s, 1, -1) * np.sqrt(d) - f32(r)
def seg2(u, v, a, b): e = A(*b) - A(*a); wu, wv = u - a[0], v - a[1]; t = np.clip((wu * e[0] + wv * e[1]) / (e @ e), 0, 1); return np.hypot(wu - e[0] * t, wv - e[1] * t)
def line(u, v, pts): return np.minimum.reduce([seg2(u, v, a, b) for a, b in zip(pts, pts[1:])])
def wob(P, s, seed=0): Q = P / f32(s) + seed * 3.7; return (np.sin(Q[:, 0] * 1.7 + 1.3 * np.sin(Q[:, 1] * 1.1 + seed)) * np.sin(Q[:, 1] * 1.9 + 1.1 * np.sin(Q[:, 2] * 1.3)) * np.sin(Q[:, 2] * 1.6 + 1.2 * np.sin(Q[:, 0] * .9))).astype(f32)
def plate(h, keep, t=.018, lip=.011, lh=.0035, pans=(), lines=(), ch=.0045, off=0., dent=.0009, seed=1, rim=None, lw=.0030, ld=.0045):
    """덩어리 h의 겉을 두께 t로 뜨고 keep(속 -)만 남긴다. lip 가장자리 턱의 폭, pans = [(구역, 깊이[, 비탈])] 우묵하게(+)나 돋게(-), lines = [거리 함수] 판 사이 홈."""
    g_ = np.random.default_rng(seed * 7 + 3); lip = lip and float(g_.choice([0, 0, 0, .007, .020, .030])); lip = lip if rim is None else rim; ch = min(float(g_.choice([.0032, .0038, .0044, .0050])), t * .42); dent = dent * .45      # 모서리는 3~5mm로 고르게. 흠집은 재질이 맡는다
    def f(P):
        s = h(P) - f32(off); e = keep(P); o = s
        if lip: o = o - f32(lh) * sm((e + lip * .85) / .0042)
        for q in pans: o = o + f32(q[1]) * sm(-q[0](P) / (q[2] * .7 if len(q) > 2 else .0045))
        for l in lines: o = o + f32(ld) * sm((lw * 1.7 - l(P)) / (lw * 1.35))
        if dent: w = wob(P, .055, seed); o = o + f32(dent) * w + f32(dent * 1.8) * np.clip(wob(P, .11, seed + 5) - .55, 0, 1)
        return cham(smax(o, -(s + f32(t)), .003), e, ch, .0014)
    f.inner = lambda P: h(P) - f32(off) < -f32(t) * .93
    return f
XY, XZ, YZ = (lambda P: (P[:, 0], P[:, 1])), (lambda P: (P[:, 0], P[:, 2])), (lambda P: (P[:, 1], P[:, 2])); AYZ = lambda P: (np.abs(P[:, 1]), P[:, 2])
def reg(ax, pts, r=0., *more):
    """평면에서 본 구역. more = 함께 지켜야 할 것(함수, 속 -)."""
    def f(P):
        d = poly(*ax(P), pts, r)
        for m in more: d = np.maximum(d, m(P))
        return d
    return f
half = lambda n, p: lambda P: facet(P, n, p)
both = lambda *fs: lambda P: np.maximum.reduce([f(P) for f in fs])
cut = lambda f, *gs: lambda P: np.maximum.reduce([f(P)] + [-g(P) for g in gs])
def cylf(c, ax, r):
    c, ax = A(*c), unit(ax).astype(f32); return lambda P: (lambda q: np.linalg.norm(q - (q @ ax)[:, None] * ax, axis=1) - f32(r))(P - c)
def mesh(f, lo, hi, h=.0025, n=16):
    """겉면 가까운 칸만 계산해 면으로 만든다. (점, 사각형, 법선, 볼록한 정도)."""
    lo, hi = np.array(lo, float), np.array(hi, float); B = n * h; k = np.ceil((hi - lo) / B).astype(int) + 1; I = np.stack(np.meshgrid(*[np.arange(q) for q in k], indexing="ij"), -1).reshape(-1, 3); c = (lo + (I + .5) * B - h / 2).astype(f32); d = np.concatenate([f(q) for q in np.array_split(c, max(1, len(c) // 200000))]); g = vdb.FloatGrid(3 * h); g.gridClass = vdb.GridClass.LEVEL_SET
    near = np.abs(d) < B * 1.15; o = np.stack(np.meshgrid(*[np.arange(n)] * 3, indexing="ij"), -1).reshape(-1, 3) * h; neg = np.full((n,) * 3, -3 * h, f32); L = I[near]
    for i in I[~near & (d < 0)]: g.copyFromArray(neg, ijk=tuple(int(q) for q in i * n))
    for s in range(0, len(L), 48):
        b = L[s:s + 48]; P = (lo + b[:, None] * B + o[None]).reshape(-1, 3).astype(f32); v = np.clip(f(P), -3 * h, 3 * h).astype(f32).reshape(-1, n, n, n)
        for i, q in zip(b, v): g.copyFromArray(np.ascontiguousarray(q), ijk=tuple(int(x) for x in i * n))
    V, Q = g.convertToQuads(0.0); V = (V * h + lo).astype(f32); Q = Q[:, ::-1].astype(np.int32); e = h * .6
    for _ in range(2):                                                                     # 격자 점을 진짜 겉면 위로 옮긴다(비스듬한 모서리의 계단이 없어진다)
        G = np.stack([f(V + A(*(e * (np.arange(3) == i)))) - f(V - A(*(e * (np.arange(3) == i)))) for i in range(3)], 1) / (2 * e); V = (V - G * np.clip(f(V) / np.maximum((G * G).sum(1), .3), -h * .45, h * .45)[:, None]).astype(f32)
    N = np.stack([f(V + A(*(e * (np.arange(3) == i)))) - f(V - A(*(e * (np.arange(3) == i)))) for i in range(3)], 1); N = unit(N).astype(f32)
    a, b, c_ = V[Q[:, 0]], V[Q[:, 1]], V[Q[:, 2]]
    if len(Q) and (np.cross(b - a, c_ - a) * N[Q[:, 0]]).sum() < 0: Q = Q[:, ::-1]
    D = unit(np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1), (-1, -1, -1), (-1, 1, 1), (1, -1, 1), (1, 1, -1)])).astype(f32); r = .0055; C = np.mean([np.clip(f(V + q * f32(r)), -r, r) for q in D], 0) / r; return V, Q, N, C.astype(f32)
def ray(f, o, d, far=1.):
    """o에서 d로 쏘아 겉면의 자리와 법선."""
    o, d = np.array(o, float), unit(d); t = np.linspace(0, far, 1600); v = f((o + d * t[:, None]).astype(f32)); i = np.where((v[:-1] > 0) & (v[1:] <= 0))[0]
    if not len(i): return None, None
    a, b = t[i[0]], t[i[0] + 1]; p = o + d * (a + (b - a) * v[i[0]] / (v[i[0]] - v[i[0] + 1])); e = .004; n = np.array([f((p + e * (np.arange(3) == k))[None].astype(f32))[0] - f((p - e * (np.arange(3) == k))[None].astype(f32))[0] for k in range(3)]); return p, unit(n)

# ---------- 작은 부품: 점과 면 ----------
def lathe(prof, n=24):
    k = len(prof); t = np.arange(n) * 2 * np.pi / n; V = np.array([(r * np.cos(a), r * np.sin(a), z) for r, z in prof for a in t]); F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)]; c = len(V); V = np.concatenate([V, [(0, 0, prof[0][1]), (0, 0, prof[-1][1])]]); F += [(c, (j + 1) % n, j, c) for j in range(n)] + [(c + 1, (k - 1) * n + j, (k - 1) * n + (j + 1) % n, c + 1) for j in range(n)]; return V, np.array(F)
def slab(w, h, t, c=.002, k=0.):
    """모깎은 판: 바닥 z = 0, 윗면 z = t. k = 네 귀 자르기."""
    def L(x, y, z): q = min(k, x * .9, y * .9); q = max(q, 1e-5); return [(-x + q, -y, z), (x - q, -y, z), (x, -y + q, z), (x, y - q, z), (x - q, y, z), (-x + q, y, z), (-x, y - q, z), (-x, -y + q, z)]
    c = min(c, t * .45, w * .3, h * .3); R = [L(w / 2 - c, h / 2 - c, 0), L(w / 2, h / 2, c), L(w / 2, h / 2, t - c), L(w / 2 - c, h / 2 - c, t)]; V = np.array(sum(R, [])); F = [(i * 8 + j, i * 8 + (j + 1) % 8, (i + 1) * 8 + (j + 1) % 8, (i + 1) * 8 + j) for i in range(3) for j in range(8)]
    for o, s in ((0, -1), (24, 1)): q = [o + j for j in range(8)][::s]; F += [(q[0], q[1], q[2], q[3]), (q[0], q[3], q[4], q[7]), (q[4], q[5], q[6], q[7])]
    return V, np.array(F)
def prism(pts, t, c=.002):
    """평면 다각형(반시계, 볼록)을 두껍게."""
    p = np.array(pts, float); m = p.mean(0); q = p + (m - p) / np.linalg.norm(m - p, axis=1, keepdims=True) * c * 1.3; n = len(p); R = [(q, 0), (p, c), (p, t - c), (q, t)]; V = np.concatenate([np.c_[a, np.full(n, z)] for a, z in R] + [[(*m, 0), (*m, t)]]); F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(3) for j in range(n)]; F += [(4 * n, (j + 1) % n, j, 4 * n) for j in range(n)] + [(4 * n + 1, 3 * n + j, 3 * n + (j + 1) % n, 4 * n + 1) for j in range(n)]; return V, np.array(F)
def curve(pts, step=.006):
    p = np.array(pts, float)
    if len(p) == 2: return p[0] + (p[1] - p[0]) * np.linspace(0, 1, max(2, int(np.linalg.norm(p[1] - p[0]) / step)))[:, None]
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]); C = []
    for i in range(1, len(q) - 2): t = np.linspace(0, 1, 24, endpoint=False)[:, None]; a, b, c, d = q[i - 1:i + 3]; C.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    C = np.concatenate(C + [p[-1:]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; u = np.linspace(0, s[-1], max(3, int(s[-1] / step))); return np.stack([np.interp(u, s, C[:, i]) for i in range(3)], 1)
def tube(C, r, n=12):
    """r = 수 또는 점마다."""
    r = np.broadcast_to(r, len(C)); U = unit(np.gradient(C, axis=0)); X = np.cross(U[0], (.31, .9, .3)); V = []
    for c, u, q in zip(C, U, r): X = X - u * (X @ u); X = unit(X); Y = np.cross(u, X); t = np.arange(n) * 2 * np.pi / n; V.append(c + q * (X * np.cos(t)[:, None] + Y * np.sin(t)[:, None]))
    V = np.concatenate(V); k = len(C); F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)]; c = len(V); V = np.concatenate([V, C[[0, -1]]]); F += [(c, (j + 1) % n, j, c) for j in range(n)] + [(c + 1, (k - 1) * n + j, (k - 1) * n + (j + 1) % n, c + 1) for j in range(n)]; return V, np.array(F)
