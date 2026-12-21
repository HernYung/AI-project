"""첫 지역(2km × 2km) 지형 생성. 선을 그어 파지 않고 물과 사람이 만든 것처럼 계산한다.
 1) 융기 + 하천 침식을 되풀이해 골짜기·능선을 만든다(stream power law, 물은 남쪽 출구 하나로만 나간다)
 2) 분지에 물이 고여 호수가 생기고, 넘친 물이 물목을 깎아 강이 된다. 물가 모양은 골짜기를 따라 정해진다
 3) 물이 모이는 양에 따라 강과 지류의 폭을 정한다
 4) 남쪽은 메마른 황무지다. 작은 물길은 마른 골짜기로 남고, 물과 숲은 북쪽 호수 둘레에만 있다
 5) 불시착 지점: 코로 짧게 미끄러진 자국과 엔진에 그을린 땅. 문 쪽 멀리 외계 정글이 보인다. 언덕 위에 중계탑
 6) 길은 경사·강 건너기 비용이 가장 적은 경로다. 이미 있는 길을 쓰면 싸서 자연히 합쳐지고 갈라진다
사용: python make_region.py <출력 폴더> [미리보기.jpg]   좌표: x=동, y=북(Unity z), m
"""
import sys, os, json, heapq, time
import numpy as np
from scipy import ndimage as ni
from scipy.spatial import cKDTree

out = sys.argv[1]; os.makedirs(out, exist_ok=True); T0 = time.time()
SIZE, HMAX, M = 2048.0, 640.0, 2049
def log(*a): print("[%.0fs]" % (time.time() - T0), *a, flush=True)

def noise(freq, seed, n):
    r = np.random.default_rng(seed); g = int(np.ceil(freq)) + 4; t = np.linspace(0, freq, n) + 1
    return ni.map_coordinates(r.uniform(-1, 1, (g, g)), np.meshgrid(t, t, indexing="ij"), order=3, mode="reflect")
def fbm(f, o, seed, n, ridged=False):
    s = np.zeros((n, n)); a = 1.0; tot = 0
    for i in range(o):
        v = noise(f * 2 ** i, seed + i, n); s += a * ((1 - np.abs(v) * 2) if ridged else v); tot += a; a *= .5
    return s / tot
def smooth(a, b, v): t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def grid(n): a = np.linspace(0, SIZE, n); return np.meshgrid(a, a)
def resize(a, n): return ni.zoom(a, n / a.shape[0], order=3, grid_mode=False)[:n, :n]
def at(F, p, order=1): n = F.shape[0]; p = np.atleast_2d(p); return ni.map_coordinates(F, [p[:, 1] / SIZE * (n - 1), p[:, 0] / SIZE * (n - 1)], order=order, mode="nearest")
def slope_deg(h): gy, gx = np.gradient(h, SIZE / (h.shape[0] - 1)); return np.degrees(np.arctan(np.hypot(gx, gy)))

# ---------- 설계: 어디가 솟고 어디가 낮은가 ----------
OUTLET = 1180.0
def uplift(n):
    X, Y = grid(n); w = fbm(4, 5, 11, n) * 330; w2 = fbm(4, 5, 15, n) * 330; X, Y = X + w, Y + w2
    edge = np.minimum.reduce([X, Y, SIZE - X, SIZE - Y]); mt = smooth(470, -40, edge)
    gap = np.exp(-((X - OUTLET) / 170) ** 2) * smooth(420, 120, Y); mt = mt * (1 - .93 * gap)
    d = np.abs(Y - (980 + .28 * (X - 1000)))                       # 두 분지를 가르는 산줄기
    mt = np.maximum(mt, .8 * smooth(270, 0, d) * (1 - .78 * np.exp(-((X - 1240) / 120) ** 2)))
    mt = np.maximum(mt, .95 * np.exp(-(((X - 420) / 260) ** 2 + ((Y - 1560) / 260) ** 2)))
    mt = np.maximum(mt, .55 * np.exp(-(((X - 1720) / 170) ** 2 + ((Y - 620) / 190) ** 2)))
    hills = np.clip(fbm(5, 4, 43, n) + .25, 0, 1)
    return .05 + .16 * hills + mt ** 1.35 * (.95 + .9 * fbm(7, 4, 19, n)).clip(.25)

DI = [(-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1), (-1, -1, 2 ** .5), (-1, 1, 2 ** .5), (1, -1, 2 ** .5), (1, 1, 2 ** .5)]
def receivers(h, jit, dx):
    n = h.shape[0]; P = np.pad(h, 1, constant_values=1e9); best = np.zeros((n, n)); rec = np.arange(n * n).reshape(n, n); dist = np.full((n, n), dx); base = rec.copy()
    for k, (a, b, d) in enumerate(DI):
        s = (h - P[1 + a:n + 1 + a, 1 + b:n + 1 + b]) / (d * dx) * jit[k]; m = s > best
        best[m] = s[m]; rec[m] = (base + a * n + b)[m]; dist[m] = d * dx
    return rec.ravel(), dist.ravel()
def levels(rec):
    d = (rec != np.arange(rec.size)).astype(np.int64); p = rec.copy()
    while True:
        q = p[p]; d = d + d[p]
        if (q == p).all(): break
        p = q
    o = np.argsort(d, kind="stable"); c = np.searchsorted(d[o], np.arange(d.max() + 2)); return o, c
def accumulate(rec, o, c, a):
    A = np.full(rec.size, float(a))
    for l in range(len(c) - 2, 0, -1): i = o[c[l]:c[l + 1]]; np.add.at(A, rec[i], A[i])
    return A
def evolve(h, U, steps, dt, K=1.0, talus=.95):
    n = h.shape[0]; dx = SIZE / (n - 1); r = np.random.default_rng(n); jit = r.uniform(.72, 1, (8, n, n)); X, _ = grid(n)
    fixed = np.zeros((n, n), bool); fixed[0] = np.abs(X[0] - OUTLET) < 24; fixed = fixed.ravel(); u = U.ravel() * dt
    for s in range(steps):
        rec, dist = receivers(h, jit, dx); rec[fixed] = np.flatnonzero(fixed); o, c = levels(rec); A = accumulate(rec, o, c, dx * dx)
        f = h.ravel() + u; f[fixed] = 46; F = K * dt * np.sqrt(A) / dist; tl = talus * dist
        for l in range(1, len(c) - 1):
            i = o[c[l]:c[l + 1]]; hr = f[rec[i]]; f[i] = np.minimum((f[i] + F[i] * hr) / (1 + F[i]), np.maximum(hr + tl[i], hr))
        h = f.reshape(n, n); h = h + .06 * ni.laplace(h, mode="nearest"); 
    return h

def flood(h, eps=1e-4):
    """priority-flood: 웅덩이를 넘치는 높이까지 채운 면과 물이 흘러가는 방향"""
    n = h.shape[0]; H = h.ravel().tolist(); F = [0.0] * (n * n); rec = list(range(n * n)); seen = bytearray(n * n); q = []
    X = np.linspace(0, SIZE, n)
    for i in np.flatnonzero(np.abs(X - OUTLET) < 24): heapq.heappush(q, (H[i], int(i))); seen[i] = 1; F[i] = H[i]
    while q:
        z, i = heapq.heappop(q); y, x = divmod(i, n)
        for a, b, _ in DI:
            yy, xx = y + a, x + b
            if 0 <= yy < n and 0 <= xx < n:
                j = yy * n + xx
                if not seen[j]: seen[j] = 1; rec[j] = i; F[j] = max(H[j], z + eps); heapq.heappush(q, (F[j], j))
    return np.array(F).reshape(n, n), np.array(rec)

# ---------- 1) 지형 ----------
h = 50 + 6 * (fbm(6, 4, 3, 129) + 1) + grid(129)[1] * .02
h = evolve(h, uplift(129) * 52, 160, .35); log("129 격자", round(h.max()))
h = evolve(resize(h, 257), uplift(257) * 52, 90, .25); log("257 격자", round(h.max()))
h = evolve(resize(h, 513), uplift(513) * 52, 40, .15); log("513 격자", round(h.max()))
N = 513; DX = SIZE / (N - 1)
h = np.where(h > 330, 330 + (h - 330) * .75, h)
idx = np.mgrid[0:N, 0:N].astype(float); q = smooth(0, 120, grid(N)[1])          # 강이 격자 방향으로 꺾이지 않게 살짝 비튼다
h = ni.map_coordinates(h, [idx[0] + q * (fbm(9, 3, 23, N) * 10 + fbm(24, 2, 24, N) * 3.5), idx[1] + q * (fbm(9, 3, 27, N) * 10 + fbm(24, 2, 28, N) * 3.5)], order=3, mode="nearest")
h = ni.gaussian_filter(h, .8)

# ---------- 2) 호수: 산에 둘러싸인 분지에 고인 물 ----------
XN, YN = grid(N); F, rec = flood(h); o, c = levels(rec); A = accumulate(rec, o, c, DX * DX)
def trunk(A, rec, start):
    don = {}; 
    for i in np.flatnonzero(A > 2e4): don.setdefault(int(rec[i]), []).append(int(i))
    p = [start]
    while True:
        d = [j for j in don.get(p[-1], []) if j != p[-1]]
        if not d: return p
        p.append(max(d, key=lambda j: A[j]))
root = int(np.argmax(np.where(np.arange(N * N) < N, A, 0))); tr = trunk(A, rec, root)
dep = F - h; basin = ni.gaussian_filter((dep > 2).astype(float), 5)                  # 분지 바닥의 낮은 언덕: 섬과 반도가 생긴다
h = h + basin * np.clip(fbm(9, 4, 35, N) * 34 + 3, -3, 19)
F, rec = flood(h); o, c = levels(rec); A = accumulate(rec, o, c, DX * DX); dep = F - h
lab, nl = ni.label(dep > .25); sz = ni.sum(np.ones_like(h), lab, range(1, nl + 1)); big = int(np.argmax(sz)) + 1; lake = lab == big; WATER = float(np.median(F[lake]))
h = np.where((dep > 0) & ~lake, F, h)                                              # 작은 웅덩이는 메운다
log("호수 %.0f m², 수면 %.1f, 깊이 %.1f" % (lake.sum() * DX * DX, WATER, dep[lake].max()))

# ---------- 3) 강과 지류 ----------
TH = 1.3e5; A2 = A.reshape(N, N); net = (A2 > TH) & ~lake; ni_ = net.ravel(); cnt = np.zeros(N * N, int); np.add.at(cnt, rec[ni_.nonzero()[0]], 1)
heads = [i for i in np.flatnonzero(ni_) if cnt[i] != 1]; lines = []
def half(A): return .9 + 4.1 * np.sqrt(A / 1e6)
for s in heads:                                                                    # 발원지·합류점에서 다음 합류점·호수·출구까지
    p = [s]
    while True:
        j = int(rec[p[-1]])
        if j == p[-1]: break
        p.append(j)
        if not ni_[j] or cnt[j] != 1: break
    if len(p) > 3: lines.append(np.array(p))
def soften(P, s): 
    Q = ni.gaussian_filter1d(P, s, axis=0, mode="nearest"); w = np.minimum(np.arange(len(P)), np.arange(len(P))[::-1]) / (2.5 * s); w = np.clip(w, 0, 1)[:, None]; return P * (1 - w) + Q * w
def resample(P, step):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]; s = np.linspace(0, d[-1], max(int(d[-1] / step) + 1, 2)); return np.stack([np.interp(s, d, P[:, k]) for k in range(P.shape[1])], 1)
lines.sort(key=lambda p: F.flat[p[-1]]); rivers = []; endh = {}
for p in lines:                                                                    # 하류부터: 합류점의 수면을 이어 받는다
    P = np.c_[p % N * DX, p // N * DX].astype(float); P = soften(P, 4.5); z = F.flat[p] - .5; end = endh.get(int(p[-1]), WATER if lake.flat[p[-1]] else z[-1]); z[-1] = end
    z = np.maximum.accumulate(z[::-1])[::-1]; z = ni.gaussian_filter1d(z, 2.5, mode="nearest"); z = np.maximum(np.maximum.accumulate(z[::-1])[::-1], end); z[-1] = end
    endh[int(p[0])] = z[0]; a_ = np.minimum(A[p], A[p[-2]]); rivers.append(resample(np.c_[P, z, ni.gaussian_filter1d(half(a_), 4, mode="nearest")], 4.0))
log("물줄기", len(rivers), "개, 본류 반폭 %.1fm" % max(r[:, 3].max() for r in rivers))

# ---------- 4) 장소 ----------
sl = slope_deg(ni.gaussian_filter(h, 2)); wet = ni.binary_dilation(net | lake, iterations=5); dw = ni.distance_transform_edt(~(net | lake)) * DX
def site(x, y, r, flat=12, extra=None):
    d = np.hypot(XN - x, YN - y); s = ni.uniform_filter(sl, flat) + (d / r) ** 2 * 14 + 60 * (dw < flat * DX * .75) + 99 * (d > r * 2.2)
    if extra is not None: s = s + extra
    j = int(np.argmin(s)); return (j % N * DX, j // N * DX)
hi = -ni.gaussian_filter(h, 2)
ly, lx = ni.center_of_mass(lake)
S = dict(base=site(330, 520, 200, 26), farm=site(480, 700, 140, 18), mine=site(330, 860, 110, 10), wreck=site(lx * DX + 130, ly * DX + 40, 170, 10),
         relay=site(1600, 800, 170, 8, hi * .16), gate=site(1290, 1130, 130, 8), nest=site(1010, 1420, 190, 12), spire=site(1520, 1530, 200, 30))
def pad(h, p, r):
    d = np.hypot(XN - p[0], YN - p[1]) + 9 * fbm(18, 2, 51, N); z = float(np.median(h[d < r])); t = smooth(r * .7, r * 2.3, d); return h * t + (z + (h - z) * .12) * (1 - t)
def lookout(eye):
    """불시착 지점에서 탑(45m)의 윗부분이 보이는 언덕을 고른다"""
    hs = ni.gaussian_filter(h, 2); e = float(at(hs, np.array(eye))[0]) + 1.7; best = None
    for j in np.flatnonzero((np.hypot(XN - eye[0], YN - eye[1]) > 480) & (np.hypot(XN - eye[0], YN - eye[1]) < 950) & (YN > eye[1] - 60) & (YN < 1150) & (np.minimum.reduce([XN, YN, SIZE - XN]) > 170) & (sl < 16) & (dw > 40))[::3]:
        p = np.array([j % N * DX, j // N * DX]); d = float(np.hypot(*(p - eye))); t = np.linspace(.04, .985, 70); g = at(hs, np.array(eye) + t[:, None] * (p - eye)); up = ((g - e) / (t * d)).max(); seen = hs.flat[j] + 45 - (e + up * d)
        if seen < 24: continue
        q = min(seen, 45) * .5 + (hs.flat[j] - e) * .22 - sl.flat[j] * .6 - abs(d - 680) * .02 - .02 * np.hypot(*(p - S["gate"]))
        if best is None or q > best[0]: best = (q, tuple(p.tolist()), seen, d)
    return best
lo_ = lookout(S["base"]); log("중계탑 자리", lo_[1], "거리 %.0fm, 탑 %.0fm가 보인다" % (lo_[3], min(lo_[2], 45))); S["relay"] = lo_[1]
for k, r in (("base", 48), ("spire", 52), ("farm", 34), ("mine", 18), ("nest", 24), ("relay", 16)): h = pad(h, S[k], r)
def jungle_spot(eye):
    """문을 나서면 지평선에 보이는 비탈을 고른다. 호수 쪽은 피한다"""
    hs = ni.gaussian_filter(h, 2); e = float(at(hs, np.array(eye))[0]) + 3.0; dl = ni.distance_transform_edt(~lake) * DX; best = None
    dd = np.hypot(XN - eye[0], YN - eye[1]); cand = np.flatnonzero((dd > 420) & (dd < 1000) & (np.minimum.reduce([XN, YN, SIZE - XN, SIZE - YN]) > 70) & (dl > 250) & (sl < 40))[::5]
    for j in cand:
        p = np.array([j % N * DX, j // N * DX]); d = float(np.hypot(*(p - eye))); t = np.linspace(.03, .97, 60); g = at(hs, np.array(eye) + t[:, None] * (p - eye)); seen = hs.flat[j] + 25 - (e + ((g - e) / (t * d)).max() * d)
        if seen < 15: continue
        q = min(seen, 80) * .4 + (hs.flat[j] - e) * .05 - abs(d - 650) * .02
        if best is None or q > best[0]: best = (q, p, seen, d)
    return best
_, JP, seen_, jd_ = jungle_spot(S["base"]); DOOR = (JP - np.array(S["base"])) / jd_; CD = np.array([DOOR[1], -DOOR[0]]); log("외계 정글", JP.round(), "거리 %.0fm, 보이는 높이 %.0fm" % (jd_, seen_), "착륙 방향", CD.round(2))
S["hab"] = tuple((np.array(S["base"]) - CD * 16 + DOOR * 27).tolist()); S["jungle"] = tuple(JP.tolist())

# ---------- 5) 길: 비용이 가장 적은 경로 ----------
NB = [(a, b, np.hypot(a, b)) for a in range(-2, 3) for b in range(-2, 3) if (a or b) and np.gcd(a, b) == 1]
hp = ni.gaussian_filter(h, 1.2); used = np.zeros((N, N), bool); wcost = np.where(lake, 1e4, np.where(net, 18 + half(A2) * 9, 0)) ; near = smooth(26, 8, dw) * 1.2; rough = 1 + .5 * np.clip(fbm(26, 3, 57, N), -1, 1)
def route(a, b):
    s = int(round(a[1] / DX)) * N + int(round(a[0] / DX)); g = int(round(b[1] / DX)) * N + int(round(b[0] / DX)); H = hp.ravel().tolist(); W = wcost.ravel().tolist(); R = (rough + near).ravel().tolist(); Uq = used.ravel().tolist()
    D = {s: 0.0}; prev = {}; q = [(0.0, s)]; done = set(); gx, gy = g % N, g // N
    while q:
        _, i = heapq.heappop(q)
        if i == g: break
        if i in done: continue
        done.add(i); y, x = divmod(i, N); di = D[i]
        for aa, bb, d in NB:
            yy, xx = y + aa, x + bb
            if not (3 <= yy < N - 3 and 3 <= xx < N - 3): continue
            j = yy * N + xx; gr = abs(H[j] - H[i]) / (d * DX); cst = d * (R[j] + (gr / .13) ** 2 + (25 * (gr - .42) if gr > .42 else 0)) * (.38 if Uq[j] and Uq[i] else 1) + W[j]; nd = di + cst
            if nd < D.get(j, 1e18): D[j] = nd; prev[j] = i; heapq.heappush(q, (nd + .35 * np.hypot(xx - gx, yy - gy), j))
    p = [g]
    while p[-1] != s: p.append(prev[p[-1]])
    p = np.array(p[::-1]); fresh = ~used.flat[p]; used.flat[p] = True; return p, fresh
roads = []
for name, a, b, w in (("큰길", "base", "gate", 2.6), ("탑 가는 골", "base", "relay", 1.6), ("위험 구역", "gate", "spire", 1.7), ("농장", "base", "farm", 2.0), ("광산", "farm", "mine", 1.7), ("난파선", "base", "wreck", 1.4), ("중계탑", "gate", "relay", 1.3), ("둥지", "gate", "nest", 1.3), ("뒷길", "mine", "nest", 1.0)):
    p, fresh = route(S[a], S[b]); e = np.flatnonzero(fresh)
    if len(e) < 2: continue
    p = p[max(e[0] - 2, 0):e[-1] + 3]; P = resample(np.c_[p % N * DX, p // N * DX].astype(float), 5.0); P = soften(P, 2.6); roads.append((name, P, w))
    log("길", name, "%.0fm" % (np.linalg.norm(np.diff(P, axis=0), axis=1).sum()))

# ---------- 6) 2049로 올리고 세부를 더한다 ----------
X, Y = grid(M); H = resize(h, M); sd = slope_deg(H)
ST = 34; tz = H / ST + .9 * fbm(5, 4, 121, M); fr = tz - np.floor(tz); mesa = smooth(300, 230, H) * smooth(14, 27, sd) * smooth(.02, .3, fbm(4, 3, 123, M)) * smooth(900, 60, np.hypot(X - 900, Y - 500) - 500); H = H + mesa * .5 * ST * (smooth(.36, .64, fr) - fr); sd = slope_deg(H)                # 층층이 깎인 황무지 절벽
def near_lines(L, reach):
    """선 묶음까지의 거리와 가장 가까운 점 번호(먼 곳은 무한대)"""
    P = np.concatenate(L); d = np.full(M * M, 1e6); ix = np.zeros(M * M, int); t = cKDTree(P[:, :2])
    m = np.ones((M, M), bool) if reach is None else ni.zoom(ni.distance_transform_edt(~np.isin(np.arange(N * N), np.unique(np.clip((P[:, 1] / DX).round().astype(int), 0, N - 1) * N + np.clip((P[:, 0] / DX).round().astype(int), 0, N - 1))).reshape(N, N)) * DX < reach + 8, 4, order=0, grid_mode=True, mode="grid-constant")
    if reach is not None: m = np.pad(m, ((0, 1), (0, 1)), mode="edge")[:M, :M]
    q = np.stack([X[m], Y[m]], 1); a, b = t.query(q, workers=-1); d[m.ravel()] = a; ix[m.ravel()] = b; return d.reshape(M, M), ix.reshape(M, M), P
RV, RI, RP = near_lines([resample(r, 1.5) for r in rivers], 90); RDp = [resample(p, 1.5) for _, p, _ in roads]; DP, PI, PP = near_lines(RDp, 60); PW = np.concatenate([np.full(len(p), w) for p, (_, _, w) in zip(RDp, roads)])
VIS = np.concatenate([smooth(.40, .62, np.linspace(0, 1, len(p))) if n == "큰길" else np.full(len(p), 0. if n in ("탑 가는 골", "농장", "광산", "뒷길") else 1.) for p, (n, _, _) in zip(RDp, roads)])   # 불시착 지점 둘레에는 닦인 길이 없다
WET = 5.5; WP = np.concatenate([np.full(len(resample(r, 1.5)), r[:, 3].max() >= WET) for r in rivers])
lk = ni.gaussian_filter(resize(lake.astype(float), M), 3); sites = np.minimum.reduce([np.hypot(X - S[k][0], Y - S[k][1]) / r for k, r in (("base", 60), ("spire", 60), ("farm", 40), ("mine", 22), ("nest", 28))])
calm = smooth(3, 16, DP) * smooth(6, 28, RV) * smooth(.8, 1.4, sites) * (1 - np.clip(lk * 2, 0, 1))
strata = np.sin((H + 9 * fbm(6, 3, 63, M)) * .55) * smooth(32, 46, sd)                # 절벽의 지층 단
H += calm * (fbm(150, 4, 71, M) * (.45 + 3.2 * smooth(22, 46, sd)) + fbm(38, 4, 81, M, True) * 3.2 * smooth(24, 44, sd) + strata * .25 + fbm(60, 3, 85, M) * .9)
w, zr = RP[RI, 3], RP[RI, 2]; ww = w * (1 + .28 * fbm(70, 2, 87, M)); inl = lk > .5
H = np.where(inl, np.minimum(H, WATER - .25), H)
bank = np.minimum(zr + .35 + np.clip(RV - ww, 0, None) * .16, H); floor_ = zr - np.clip(.75 + .2 * w, .95, 2.4) * np.sqrt(np.clip(1 - (RV / (ww * 1.15)) ** 2, 0, 1)) + .3 * smooth(ww * .95, ww * 1.15, RV)
blend = smooth(ww * 1.1, ww * 1.1 + 16 + 3 * w, RV); cut = np.minimum(H, bank * (1 - blend) + H * blend); cut = np.where(RV < ww * 2.0, np.maximum(cut, zr + .3), cut)
H = np.where(inl, H, np.where(RV < ww * 1.15, floor_, np.where(RV < 85, cut, H)))
# 서로 다른 물줄기의 영향권이 만나는 곳에 생긴 턱을 편다
jump = (ni.maximum_filter(zr, 3) - ni.minimum_filter(zr, 3) > 1.2) & (RV < 55) & (RV > ww * 1.3)
jm = np.clip(ni.gaussian_filter(ni.binary_dilation(jump, iterations=9).astype(float), 5) * 1.3, 0, 1) * smooth(ww * 1.3, ww * 1.3 + 8, RV); H = H * (1 - jm) + ni.gaussian_filter(H, 9) * jm
# 길: 결을 따라 부드럽게 깎고 돋운다. 강을 건너는 곳은 얕은 여울
zp = []
for p in RDp: z = at(ni.gaussian_filter(H, 5), p); zp.append(ni.gaussian_filter1d(z, 9, mode="nearest"))
zp = np.concatenate(zp); pw = PW[PI]; kk = 1 - smooth(pw * .8, pw * .8 + 7, DP); dry = smooth(ww * 1.15, ww * 1.15 + 7, RV); H = H * (1 - kk * dry) + (zp[PI] + .12 * fbm(150, 2, 89, M)) * kk * dry
ford = (RV < ww * 1.15) & (DP < pw + 2.5) & ~inl; H = np.where(ford, np.maximum(H, zr - .32), H)
# 불시착 자국: 코 밑이 25m쯤 땅을 밀고 나가 흙이 앞에 쌓였다. 뒷다리는 얕은 두 줄을 남겼다. 엔진 뒤 땅은 그을렸다
bx, by = S["base"]; cu, cv = (X - bx) * CD[0] + (Y - by) * CD[1], (X - bx) * CD[1] - (Y - by) * CD[0]; hw = 2.6 + .4 * fbm(90, 2, 131, M)
cdep = .45 * smooth(-6, 6, cu) * (1 - smooth(19, 22, cu)); H = H - cdep * np.exp(-(np.abs(cv) / hw) ** 3) + .55 * np.exp(-((cu - 23.5) / 2.6) ** 2 - (cv / 4.5) ** 2) * (1 + .4 * fbm(120, 2, 133, M))
H = H - .14 * smooth(-12, -18, cu) * (1 - smooth(-50, -70, cu)) * np.exp(-((np.abs(cv) - 3.6) / .7) ** 2)
scorch = np.maximum(.95 * smooth(1.0, .35, np.hypot((cu + 34) / 15, cv / 8) + .4 * fbm(60, 3, 135, M)), .55 * np.exp(-(np.abs(cv) / (hw * 1.4)) ** 4) * smooth(-6, 2, cu) * (1 - smooth(20, 24, cu)))
# 깨어난 자리에서 중계탑이 보이도록 시야를 가리는 절벽에 골을 낸다
px = lambda x, y: H[int(round(y / SIZE * (M - 1))), int(round(x / SIZE * (M - 1)))]
tv = np.array(S["relay"]) - [bx, by]; td = float(np.hypot(*tv)); tv /= td; tu, tl = (X - bx) * tv[0] + (Y - by) * tv[1], (X - bx) * tv[1] - (Y - by) * tv[0]; eye_, aim = px(bx, by) + 2.4, px(*S["relay"]) + 12
lim = eye_ + (aim - eye_) * tu / td - 1.5 + 9 * (tl / (11 + .05 * np.abs(tu))) ** 2 + 2 * fbm(60, 3, 137, M); cut = np.minimum(H, lim) - 2.5 * np.log1p(np.exp(-np.abs(H - lim) / 2.5)); near = smooth(22, 45, tu) * smooth(td - 25, td - 60, tu) * smooth(0, 6, H - lim + 5); H = H + (np.minimum(cut, H) - H) * near
ts = np.linspace(8, td - 3, 500); gl = np.array([px(bx + tv[0] * t, by + tv[1] * t) for t in ts]); hid = eye_ + ((gl - eye_) / ts).max() * td - px(*S["relay"]); log("깨어난 자리에서 보이는 중계탑: 46m 중 %.0fm" % (46 - max(hid, 0)))
H = np.clip(H, 1, HMAX - 1); sd = slope_deg(H); log("세부 완료")

# ---------- 7) 바닥 재질: 0 마른 흙, 1 모래, 2 바위, 3 눈, 4 자갈, 5 오염된 땅, 6 그을린 땅, 7 풀 ----------
n1 = fbm(44, 4, 91, M); n2 = fbm(11, 4, 101, M); curv = ni.gaussian_filter(H, 10) - H
jungle = smooth(1.0, .7, np.hypot(X - S["jungle"][0], Y - S["jungle"][1]) / 380 + .35 * fbm(5, 3, 151, M)) * smooth(44, 36, sd) * (lk < .05)          # 문 쪽 지평선의 외계 정글
rock = np.maximum(smooth(31, 41, sd + n1 * 9), .8 * smooth(1.2, 3, -curv + n1) * smooth(18, 28, sd)); snow = smooth(375, 430, H + n2 * 60 + n1 * 25 + curv * 6) * smooth(50, 36, sd)
gravel = np.maximum.reduce([smooth(ww * 1.9 + 2, ww * 1.1, RV + n1 * 4) * WP[RI], smooth(WATER + 1.9, WATER + .4, H + n1 * .8) * (ni.gaussian_filter(lk, 14) > .02), .85 * smooth(26, 33, sd + n2 * 4) * smooth(38, 33, sd)])
wetf, vis = WP[RI] & (RV < 90), VIS[PI]; dlk = resize(ni.distance_transform_edt(~lake) * DX, M)
life = np.clip(smooth(230, 50, dlk + n2 * 90) + .9 * wetf * smooth(34, 9, RV + n1 * 8) + jungle, 0, 1) * smooth(35, 25, sd)                  # 물 곁에만 풀이 산다
sand = np.maximum.reduce([smooth(pw * 1.25, pw * .6, DP + n1 * 1.3) * .9 * vis, smooth(.02, .42, n2 + n1 * .5) * smooth(17, 8, sd) * .95, smooth(ww * 2.2, ww, RV + n1 * 3) * ~wetf * .9])
dz = np.minimum(np.hypot(X - S["spire"][0], Y - S["spire"][1]) / 330, np.hypot(X - S["nest"][0], Y - S["nest"][1]) / 120); taint = smooth(1.05, .35, dz + n2 * .45 + n1 * .25) * smooth(46, 34, sd)
W = np.zeros((8, M, M)); left = np.ones((M, M))
for i, a in ((6, scorch * .92), (5, taint * .93), (4, gravel), (3, snow), (2, rock), (7, life * .96), (1, sand)): W[i] = left * a; left = left * (1 - a)
W[0] = left

# ---------- 8) 나무·바위 ----------
def pick(F, p): return F[np.clip((p[:, 1]).round().astype(int), 0, M - 1), np.clip((p[:, 0]).round().astype(int), 0, M - 1)]
def scatter(cell, dens, seed):
    r = np.random.default_rng(seed); c = np.arange(0, SIZE, cell); a, b = np.meshgrid(c, c); p = np.stack([a.ravel(), b.ravel()], 1) + r.uniform(0, cell, (a.size, 2)); p = p[(p < SIZE - 4).all(1) & (p > 4).all(1)]
    return p[r.random(len(p)) < pick(dens, p)], r
open_ = smooth(pw + 2, pw + 7, DP) * smooth(ww * 1.2 + 1, ww * 1.2 + 6, RV) * smooth(1, 1.5, sites) * (H > WATER + .8 * (lk > .01)) * (lk < .05)
moist = .22 * smooth(120, 20, RV) + .12 * smooth(-1.5, 2, curv); forest = open_ * smooth(36, 27, sd) * smooth(330, 250, H + n2 * 40) * (.025 + .92 * smooth(-.2, .06, n2 * .9 + .3 * n1 + moist - .05)) * (1 - .93 * taint) * smooth(330, 60, dlk + n2 * 120)
tp, r = scatter(5.0, forest, 5); trees = np.c_[tp, r.uniform(.62, 1.3, len(tp)) * (1 - .3 * smooth(170, 260, pick(H, tp))), r.uniform(0, 360, len(tp))]
away = smooth(26, 40, np.hypot(cu / 1.5, cv)) * smooth(14, 24, np.hypot(X - S["hab"][0], Y - S["hab"][1])); bare = open_ * away * smooth(24, 15, sd) * smooth(60, 200, dlk) * (1 - taint) * (1 - jungle)
fp, r = scatter(6.5, bare * (.05 + .34 * smooth(-.05, .3, fbm(16, 3, 141, M))), 8); quiver = np.c_[fp, r.uniform(.7, 1.35, len(fp)), r.uniform(0, 360, len(fp))]; fp, r = scatter(12, bare * .09, 9); dead = np.c_[fp, r.uniform(.8, 1.3, len(fp)), r.uniform(0, 360, len(fp))]
open_ = open_ * away
ap, r = scatter(6.0, smooth(pw + 2, pw + 7, DP) * jungle * (.35 + .5 * smooth(-.1, .3, n2)), 12); alien = np.c_[ap, r.uniform(3.4, 6.0, len(ap)), r.uniform(0, 360, len(ap))]; log("외계 정글 나무", len(ap))
rp, r = scatter(7.5, open_ * (.05 + .30 * smooth(24, 36, sd) + .22 * smooth(ww * 4, ww * 1.5, RV)) * smooth(50, 40, sd), 6); rocks = np.c_[rp, r.lognormal(-.1, .6, len(rp)).clip(.3, 4.5), r.uniform(0, 360, len(rp))]

(H / HMAX * 65535).round().astype("<u2").tofile(f"{out}/height.r16")
Z = ni.zoom(W, (1, 1024 / M, 1024 / M), order=1); Z = np.clip(Z, 0, 1); Z /= Z.sum(0, keepdims=True) + 1e-9; (Z.transpose(1, 2, 0) * 255).round().astype("u1").tofile(f"{out}/splat.bin")
trees.astype("<f4").tofile(f"{out}/trees.bin"); rocks.astype("<f4").tofile(f"{out}/rocks.bin"); quiver.astype("<f4").tofile(f"{out}/quiver.bin"); dead.astype("<f4").tofile(f"{out}/dead.bin"); alien.astype("<f4").tofile(f"{out}/alien.bin")
def pack(L, f): np.concatenate([[len(L)]] + [np.r_[len(a), a.ravel()] for a in L]).astype("<f4").tofile(f)
pack([np.c_[r[:, :3], r[:, 3] * 1.45] for r in rivers if r[:, 3].max() >= WET], f"{out}/rivers.bin"); pack([np.c_[p, np.full(len(p), w), p[:, 0] * 0] for _, p, w in roads], f"{out}/roads.bin")
ys, xs = np.nonzero(lake); lb = [float(xs.min() * DX - 12), float(ys.min() * DX - 12), float(xs.max() * DX + 12), float(ys.max() * DX + 12)]
json.dump({"size": SIZE, "hmax": HMAX, "heightRes": M, "splatRes": 1024, "layers": 8, "crash": [float(CD[0]), float(CD[1])], "door": [float(DOOR[0]), float(DOOR[1])], "water": WATER, "lake": lb, "sites": [{"name": k, "x": float(v[0]), "z": float(v[1])} for k, v in S.items()]}, open(f"{out}/region.json", "w"), indent=1)
pr = np.percentile(sd[(DP < 1) & (RV > 12)], [50, 95]); log("높이 %.0f~%.0f, 나무 %d, 바위 %d, 35도 이하 %.0f%%, 길 경사 중간 %.0f도 상위5%% %.0f도, 여울 %d곳" % (H.min(), H.max(), len(trees), len(rocks), (sd < 35).mean() * 100, *pr, ni.label(ford)[1]))
print({k: (round(v[0]), round(v[1]), round(float(at(H, np.array(v))[0]))) for k, v in S.items()})
if len(sys.argv) > 2:
    from PIL import Image, ImageDraw
    col = np.array([[150, 124, 92], [196, 168, 124], [122, 98, 90], [236, 240, 245], [150, 142, 130], [112, 58, 62], [44, 36, 32], [96, 108, 60]], float); img = np.tensordot(W.transpose(1, 2, 0), col, 1); img[((RV < ww * 1.1) & ~ford & WP[RI]) | (lk > .5)] = (44, 88, 106)
    ti = trees[:, :2].astype(int); tm = np.zeros((M, M)); tm[ti[:, 1], ti[:, 0]] = 1; tm = np.clip(ni.gaussian_filter(tm, 1.3) * 11, 0, 1)[..., None]; img = img * (1 - tm) + np.array([32, 62, 50]) * tm
    gy, gx = np.gradient(H); L = (gx * .55 - gy * .55 + .8) / np.sqrt(gx ** 2 + gy ** 2 + 1); L = np.clip(.28 + .95 * L, .2, 1.25); im = Image.fromarray(np.clip(img * L[..., None], 0, 255).astype("u1")[::-1]).resize((1200, 1200), Image.LANCZOS); d = ImageDraw.Draw(im); f = 1200 / SIZE
    for k, (x, y) in S.items(): x, y = x * f, 1200 - y * f; d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(255, 230, 120), width=2); d.text((x + 7, y - 6), k, fill=(255, 240, 170))
    im.save(sys.argv[2], quality=88)
