"""첫 지역(2km × 2km) 지형 생성. 선을 그어 파지 않고 물과 사람이 만든 것처럼 계산한다.
 1) 융기 + 하천 침식을 되풀이해 골짜기·능선을 만든다(stream power law, 물은 남쪽 출구 하나로만 나간다)
 2) 분지에 물이 고여 호수가 생기고, 넘친 물이 물목을 깎아 강이 된다. 물가 모양은 골짜기를 따라 정해진다
 3) 물이 모이는 양에 따라 강과 지류의 폭을 정한다
 4) 남쪽은 메마른 황무지다. 작은 물길은 마른 골짜기로 남고, 물과 숲은 북쪽 호수 둘레에만 있다
 5) 불시착 지점(LVL-0008): 추락에 가깝다. 첫 충돌 구덩이 → 튄 자국 → 길게 판 고랑과 흙 둑 → 뱃머리 앞 흙더미와 바위 턱. 둘레는 낮은 언덕과 바위 능선, 골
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

# ---------- 추락 현장의 치수(m, 도). 배의 앞이 +u, 오른쪽이 +v, 뒤로 잰 거리가 t = -u ----------
AZ = 17.0                                                                          # 날아온 쪽의 방위(동쪽에서 북으로)
BURY, PITCH, ROLL = 1.5, 3.0, 2.0                                                  # 파묻힌 깊이, 코 숙임, 기울기. $S/crash/pose.json이 있으면 그것을 쓴다
_pose = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pose.json")
if os.path.exists(_pose):
    _p = json.load(open(_pose, encoding="utf-8")); BURY, PITCH, ROLL = (float(_p.get(k, d)) for k, d in (("buried", BURY), ("pitchNoseDown", PITCH), ("rollStarboardDown", ROLL)))
HIT, SLIDE = 292.0, 246.0                                                          # 첫 충돌 자리, 고랑이 시작되는 자리까지의 거리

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
lo_ = lookout(S["base"]); log("relay 자리(떨어진 개척선 조각)", lo_[1], "거리 %.0fm, 탑 %.0fm가 보인다" % (lo_[3], min(lo_[2], 45))); S["relay"] = lo_[1]
for k, r in (("base", 66), ("spire", 52), ("farm", 34), ("mine", 18), ("nest", 24), ("relay", 16)): h = pad(h, S[k], r)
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
CD = np.array([-np.cos(np.radians(AZ)), -np.sin(np.radians(AZ))]); LEFT = np.array([-CD[1], CD[0]])          # 추락 방향: 동북동에서 들어와 서남서로 멈췄다. 이 방향이라야 고원 위에 300m 고랑이 이어진다
S["hab"] = tuple((np.array(S["base"]) - CD * 6 + LEFT * 50).tolist()); S["jungle"] = tuple(JP.tolist())   # 거주 모듈이 내려앉을 자리: 배 왼쪽, 흙 둑 바깥 평지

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
# 추락 현장 둘레: 평지를 낮은 언덕, 바위 능선, 골로 바꾼다. 길과 자리는 낮게 두어 경로가 그대로 통한다
bx, by = S["base"]; cu, cv0 = (X - bx) * CD[0] + (Y - by) * CD[1], (X - bx) * CD[1] - (Y - by) * CD[0]; ct = -cu
def drift(t): return -9 * smooth(30, 120, t) * np.sin(np.clip(t - 30, 0, 250) / 80)              # 미끄러지며 길 반대쪽으로 조금 휘었다
cv = cv0 - drift(ct); av = np.abs(cv)
flat = smooth(6, 27, DP) * smooth(19, 42, np.hypot(X - S["hab"][0], Y - S["hab"][1])) * smooth(27, 52, np.hypot(X - S["farm"][0], Y - S["farm"][1])) * smooth(20, 45, RV) * smooth(500, 340, np.hypot(X - bx, Y - by)) * np.where(ct < -36, smooth(20, 48, np.hypot(cu - 36, cv)), smooth(27, 45, np.hypot(np.clip(ct - HIT, 0, None), av))) * smooth(34, 20, sd)
lump0 = fbm(70, 3, 219, M); rib = .12 * lump0 + fbm(17, 3, 211, M, True); hill = np.clip(fbm(26, 4, 201, M) + .2, 0, 1) * 17 + (8.5 + 5 * lump0) * smooth(.40, .66, rib) * smooth(-.3, .15, fbm(9, 2, 215, M)) - 6 * smooth(.45, .72, fbm(21, 3, 221, M, True)) * smooth(18, 34, DP)
hill = hill + 7 * np.clip(fbm(44, 4, 223, M) + .12, 0, 1); H = H + flat * hill + 5.5 * smooth(-20, 115, ct) * smooth(110, 45, av) * smooth(HIT + 90, HIT, ct)      # 날아온 쪽이 높다: 배는 내리막을 미끄러져 바위 턱에 박혔다
# 길: 결을 따라 부드럽게 깎고 돋운다. 강을 건너는 곳은 얕은 여울
zp = []
for p in RDp: z = at(ni.gaussian_filter(H, 5), p); zp.append(ni.gaussian_filter1d(z, 9, mode="nearest"))
zp = np.concatenate(zp); pw = PW[PI]; kk = 1 - smooth(pw * .8, pw * .8 + 7, DP); dry = smooth(ww * 1.15, ww * 1.15 + 7, RV); H = H * (1 - kk * dry) + (zp[PI] + .12 * fbm(150, 2, 89, M)) * kk * dry
ford = (RV < ww * 1.15) & (DP < pw + 2.5) & ~inl; H = np.where(ford, np.maximum(H, zr - .32), H)
# ---------- 6-2) 추락 자국 ----------
def along(P, st, sv, seed):
    """미끄러진 방향으로 길게 늘인 잡음(t 쪽 st m, v 쪽 sv m)"""
    r = np.random.default_rng(seed); g = r.uniform(-1, 1, (96, 96)); return ni.map_coordinates(g, [(ct / st) % 95, (cv / sv) % 95], order=3, mode="wrap")
G = H.copy(); clod = fbm(300, 3, 231, M); lump = fbm(95, 3, 235, M); wig = fbm(60, 2, 237, M) * 1.8 + clod * .9; w_ = av + wig; sgn = np.sign(cv)
line = np.arange(-60, 420.0); cen = np.array([bx, by]) - CD * line[:, None] + np.array([CD[1], -CD[0]]) * drift(line)[:, None]; g1 = ni.gaussian_filter1d(at(ni.gaussian_filter(G, 3), cen), 9, mode="nearest"); GC = np.interp(ct, line, g1); g0 = float(np.interp(0, line, g1))
cap = GC + 1.2 + 2.2 * lump + .8 * clod + 40 * smooth(70, 135, av + 9 * lump) ; kc = smooth(48, 80, ct) * smooth(HIT + 20, SLIDE, ct) * smooth(135, 95, av); G = np.where((cv < 0) & (kc > 0), G + (np.minimum(G, cap) - G) * kc, G); H = G.copy()      # 고랑 바로 남쪽의 협곡 테두리 언덕은 낮춘다: 둑이 벽에 기대지 않고 골짜기로 흘러내린다
BELLY = g0 - 2.7; keel = BELLY + np.tan(np.radians(PITCH)) * ct                              # 선체 아랫면: 코 쪽으로 숙였다
# 고랑: 바닥은 배 너비, 양옆에 추진기 둘이 판 얕은 고랑, 그 바깥에 밀려난 흙 둑
deep = (2.9 + .7 * along(cv, 46, 400, 241)) * smooth(SLIDE + 6, SLIDE - 55, ct); deep = deep * (1 - .35 * np.exp(-((ct - 168) / 13) ** 2))     # 한 번 떠올랐다 다시 박힌 자리
wvar = 1 + .13 * along(cv, 34, 900, 239) + .07 * sgn * along(cv, 19, 900, 240); w_ = np.where(ct > 44, w_ / wvar, w_); podl = np.where(cv < 0, .95, .62) + .25 * along(cv, 28, 900, 242); side = np.interp(w_, [0, 7.4, 9.6], [-1, -.96, -.45]) * smooth(17.6, 9.6, w_) * smooth(SLIDE - 14, SLIDE - 88, ct) - podl * np.exp(-((w_ - 13) / 1.9) ** 2) * .62; groove = (.42 * along(cv + 1.5 * np.sin(ct / 23), 38, 3.1, 243) + .28 * along(cv, 13, 2.3, 247) + .55 * lump * smooth(-.1, .5, along(cv, 30, 9, 249))) * smooth(17, 14, w_)
fat = .35 + .65 * smooth(SLIDE - 10, SLIDE - 95, ct); ridge = np.exp(-((w_ - 20.8) / 3.1) ** 2) + .42 * smooth(18, 21, w_) * smooth(37, 23, w_)                                                     # 안쪽은 가파르고 바깥은 길게 흘러내린다
heave = np.clip(2.5 + 1.5 * along(cv, 23, 900, 251) * 1.3 + sgn * -.45 + 1.3 * lump, .5, 4.6) * smooth(SLIDE + 2, SLIDE - 45, ct) * fat * np.where(cv > 0, smooth(3, 11, DP), 1)
wl = smooth(12, 24, av); base_ = GC * (1 - wl) + G * wl
cutT = base_ + deep * side + groove * np.clip(deep / 2.5, 0, 1) + heave * ridge * (1 + .30 * clod)
# 배가 박힌 자리: 배 밑은 선체 아랫면, 옆은 BURY만큼 올라온 흙, 바깥은 둑
P0 = BELLY + BURY; soil0 = np.maximum(P0, keel + .35); k2 = smooth(20, 31, cu); under = P0 + 0 * keel; bed = under * (1 - smooth(7.0, 9.2, w_)) + (soil0 + np.interp(w_, [9, 13, 17], [0, .15, .8])) * smooth(7.0, 9.2, w_) + .25 * clod * smooth(8, 11, w_)
cutS = np.where(w_ < 17, bed, (soil0 + .8) * (1 - smooth(17, 21, w_)) + G * smooth(17, 21, w_) + heave * ridge * smooth(17, 20, w_) * (1 + .3 * clod))
k = smooth(30, 47, ct); prof = cutS * (1 - k) + cutT * k
reach = smooth(41, 34, w_) * smooth(SLIDE + 10, SLIDE - 4, ct) * smooth(47, 36, cu); H = G * (1 - reach) + prof * reach
# 뱃머리 앞에 밀려 쌓인 흙더미: 코를 감싸고 양옆으로 흘러내린다
prow = 1.5 * np.exp(-((cu - 45.5 + .010 * cv ** 2) / 5.0) ** 2) * np.exp(-(cv / 20) ** 4) + 1.5 * np.exp(-((av - 15.5) / 3.2) ** 2) * smooth(24, 31, cu) * smooth(46, 36, cu); prow = prow * (1 + .28 * lump + .22 * clod) + .4 * clod * smooth(.6, 1.5, prow)      # 부서진 코가 보이게 낮다. 코에 바로 붙은 둔덕은 게임의 BowMound가 더한다
snout = smooth(27, 31, cu) * smooth(8.5, 6, av) * smooth(37, 33, cu); H = H + prow * smooth(24, 30, cu + 9 * smooth(8.5, 10.5, av))
# 배를 멈춘 바위 턱: 층진 절벽이 비스듬히 막아섰고, 부딪힌 가운데는 깨져 내려앉았다
ru = cu - 54 - .22 * cv - 7 * fbm(34, 3, 261, M); rv = cv + 4; tall = (11.5 + 7 * fbm(22, 3, 263, M)) * smooth(72, 40, np.abs(rv)) * smooth(78, 40, ru) * (1 - .38 * np.exp(-(cv / 9) ** 2))
steps = ni.gaussian_filter(tall * (.52 * smooth(0, 7.5, ru + 1.5 * lump) + .30 * smooth(10, 16, ru + 2.5 * lump) + .18 * smooth(20, 27, ru)), 1.3); keep = smooth(8, 26, DP) * smooth(18, 32, np.hypot(X - S["hab"][0], Y - S["hab"][1])); ledge = steps * keep; H = H + ledge * (1 + .10 * clod)
# 첫 충돌: 낮은 각으로 부딪힌 길쭉한 구덩이. 앞(날아가는 쪽) 테두리가 높고 뒤는 낮다. 옆으로 나비 모양으로 흙이 튀었다
def pit(t0, v0, a, b, d, rim, seed):
    p, q = (t0 - ct) / a, (cv - v0) / b; r = np.hypot(p, q) + .14 * fbm(110, 3, seed, M); fwd = p / np.maximum(np.hypot(p, q), .05)
    return -d * smooth(1.02, .35, r) + rim * np.exp(-((r - 1.22) / .20) ** 2) * (.45 + .75 * np.clip(fwd, 0, 1) + .35 * (1 - fwd ** 2)) * (1 + .4 * clod)
H = H + pit(HIT, 1.5, 21, 12.5, 4.4, 2.5, 271) + pit(HIT - 6, -14, 9, 3.4, 1.7, .8, 273) + pit(HIT - 9, 15, 10, 3.2, 1.5, .8, 275) + pit(SLIDE + 9, 5, 9, 5.5, 1.1, .7, 277)      # 추진기 자국 둘, 한 번 튄 자국
for t0, v0, a, d in ((236, 25, 5, 1.0), (205, -27, 4, .9), (130, 30, 3.5, .8), (96, -31, 4.5, 1.0), (275, -30, 3, .7)): H = H + pit(t0, v0, a, a * .7, d, .45, int(280 + t0))              # 떨어져 나간 조각이 박힌 자리
# 배가 돌며 남긴 자국: 코가 바위 턱에 걸린 채 꼬리가 왼쪽에서 제자리로 돌아왔다. 땅에 박힌 왼쪽 뒤 추진기(u -9, v -14)가 코(u 28)를 축으로 둥글게 긁었고, 그 앞은 큰 고랑과 나란하다.
# 흙은 휩쓴 바깥쪽(배에서 먼 쪽)에만 밀려 쌓인다
_s = np.arange(0, 135, 1.0); _th = np.radians(33 * smooth(0, 17, _s) * smooth(118, 34, _s)); _px, _pv = -37.0, -14.0
sweep = np.stack([28 - _s + _px * np.cos(_th) - _pv * np.sin(_th), _px * np.sin(_th) + _pv * np.cos(_th)], 1); _w = np.array([bx, by]) + CD * sweep[:, :1] + np.array([CD[1], -CD[0]]) * sweep[:, 1:]; _w = resample(_w, .5)
_m = np.hypot(X - _w[:, 0].mean(), Y - _w[:, 1].mean()) < 110; _d, _i = cKDTree(_w).query(np.stack([X[_m], Y[_m]], 1)); _tan = np.gradient(_w, axis=0); _tan /= np.linalg.norm(_tan, axis=1, keepdims=True); _rel = np.stack([X[_m], Y[_m]], 1) - _w[_i]; _sd = _rel[:, 0] * _tan[_i, 1] - _rel[:, 1] * _tan[_i, 0]; _out = np.array([CD[1], -CD[0]]) * -1; _k = len(_w) // 3; _nn = np.array([_tan[_k, 1], -_tan[_k, 0]]); _sd = _sd * np.sign(_nn @ _out)      # 양수 = 바깥
_run = _i / len(_w); _mid = ni.gaussian_filter1d(at(ni.gaussian_filter(H, 1.5), _w), 14, mode="nearest"); _pvv = (_w - np.array([bx, by])) @ np.array([CD[1], -CD[0]]); _mid = np.where(_pvv > -29, np.minimum(_mid, P0 + np.interp(-_pvv, [13, 22, 29], [0, .5, 1.3])), _mid); _hk = (.22 + .78 * smooth(-26.5, -30.5, _pvv))[_i]; _jit = (.7 * lump + .5 * clod)[_m]; _x = _sd + _jit; _fade = smooth(.995, .72, _run) * smooth(-.01, .05, _run)
_cut = np.clip(1 - np.abs(_x / 2.5) ** 2.6, 0, 1); _heap = np.where(_x > 0, np.exp(-((_x - 4.1) / 1.25) ** 2) + .45 * np.exp(-((_x - 6.3) / 2.0) ** 2), 0); _wide = smooth(np.where(_pvv[_i] > -28, 6.4, 3.6), 2.2, np.abs(_x))
_h = H[_m]; _bot = np.minimum(_h, _mid[_i] + .35) ; _h = _h * (1 - _wide * _fade) + _bot * _wide * _fade - _fade * _cut * (1.25 + .35 * clod[_m]) + _fade * _hk * _heap * (1.35 + 1.0 * lump[_m] + .5 * clod[_m]); H[_m] = _h
_gap = smooth(-15, -11, cu) * smooth(9.5, 5.5, cu) * smooth(-13, -15, cv) * smooth(-38, -33, cv); H = H + (np.minimum(H, P0 + np.interp(-cv, [14, 24, 33], [.15, .7, 1.5]) + .25 * lump + .18 * clod) - H) * _gap      # 자국과 길 사이에 남은 둑 토막은 배가 돌며 쓸어 냈다: 낮은 해가 램프까지 들어온다
swing = np.zeros((M, M)); swing[_m] = _fade * np.clip(_wide + _heap * 1.1, 0, 1); swing_in = np.zeros((M, M)); swing_in[_m] = _fade * smooth(2.9, 1.2, np.abs(_x))
# 드나드는 길: 옆문(오른쪽 u 17) 앞의 둑을 헐고, 꼬리 뒤에서 고랑을 건너 거주 모듈로 간다
def lane(pts, half, soft, even=6):
    """점 (u, v)들을 잇는 길. 높이는 흙을 편 매끈한 면을 따른다"""
    global H
    P = np.array([np.array([bx, by]) + CD * u + np.array([CD[1], -CD[0]]) * v for u, v in pts]); P = resample(P, 1.0); z = ni.gaussian_filter1d(at(ni.gaussian_filter(H, 2), P), even, mode="nearest"); m = np.hypot(X - P[:, 0].mean(), Y - P[:, 1].mean()) < 90; d, i = cKDTree(P).query(np.stack([X[m], Y[m]], 1)); f = np.zeros((M, M)); z2 = np.zeros((M, M)); f[m] = smooth(half + soft, half, d); z2[m] = z[i]; H = H * (1 - f) + (z2 + .1 * clod) * f; return f
gate_v = 60; ways = np.maximum.reduce([lane([(17, 13), (15, 22), (8, 32), (-4, 44)], 3.6, 5), lane([(17, 13), (-10, 19), (-34, 21), (-47, 12), (-50, 0), (-47, -14), (-36, -26), (-16, -38)], 2.6, 4), lane([(-3, 15), (-3, 32), (-4, 60)], 4.2, 6, 14), lane([(-3, -15), (-3, -31), (-5, -46)], 4.2, 4, 14)])      # 뒤 둘: 가운데 승강판에서 차가 나가는 길
apron = smooth(8.5, .3, np.hypot(np.maximum(np.abs(cu - 17.1) - 3.1, 0) * np.where(cv < 9, 5, 1.3), np.maximum(np.abs(cv - 13) - 5, 0))); H = H * (1 - apron) + (P0 + .06 * clod) * apron      # 옆문 판이 닿는 자리(pose.json keepClear)
feet = np.maximum(smooth(4.6, 2.9, np.hypot(av - 5.8, cu - 21.45)), smooth(4.6, 2.9, np.hypot(av - 6.05, cu + 20.9))); lift = smooth(6.5, .3, np.hypot(np.maximum(np.abs(cu + 3) - 4.5, 0), np.maximum(np.abs(av - 12) - 5, 0))); flat_ = np.maximum(feet, lift); H = H * (1 - flat_) + (P0 + .04 * clod) * flat_      # 네 발이 디딜 곳과 가운데 옆문의 승강판, 경사판 앞
hz = float(np.median(H[np.hypot(X - S["hab"][0], Y - S["hab"][1]) < 12])); hk = smooth(24, 13, np.hypot(X - S["hab"][0], Y - S["hab"][1])); H = H * (1 - hk) + (hz + (H - hz) * .15) * hk
mq = np.array(S["mine"]) + [-15, 10]; mu, mv = (X - mq[0]) * .5 + (Y - mq[1]) * .866, (X - mq[0]) * .866 - (Y - mq[1]) * .5 + 5 * fbm(60, 3, 311, M); rift = smooth(30, 16, np.abs(mu)); H = H - 5.5 * rift * smooth(4.4, 2.0, np.abs(mv)) + 1.3 * rift * np.exp(-((np.abs(mv) - 6.2) / 1.8) ** 2)      # mine 자리: 땅이 갈라져 광맥이 드러난 틈
# 램프 앞 길 양옆의 긁힌 줄: 배가 돌 때 떨어져 나간 조각이 끌리며 판 얕은 골. 길을 사이에 두고 해와 절벽 틈으로 벌어지며 나간다
tracks = [np.array(p_, float) for p_ in (((-9.5, -18), (-10.5, -28), (-17, -40), (-28, -56), (-46, -80)), ((-14, -21), (-17, -32), (-25, -44), (-36, -58)), ((3.2, -18), (3.4, -30), (7, -42), (10, -56), (9, -84)), ((9, -24), (12, -36), (16, -50)))]
rut = np.zeros((M, M)); spoil = np.zeros((M, M))
for _n, _t in enumerate(tracks):
    _c = resample(np.array([[bx, by]]) + _t[:, :1] * CD + _t[:, 1:] * np.array([CD[1], -CD[0]]), .5); _m = np.hypot(X - _c[:, 0].mean(), Y - _c[:, 1].mean()) < 75; _d, _i = cKDTree(_c).query(np.stack([X[_m], Y[_m]], 1)); _d = _d + (.5 * lump + .35 * clod)[_m]; _f = smooth(0, .06, _i / len(_c)) * smooth(1, .55, _i / len(_c)) * (.9 + .5 * (_n % 2 == 0)) * np.clip(.9 + 1.0 * lump[_m], .45, 1.25)
    rut[_m] = np.maximum(rut[_m], _f * smooth(2.7, .9, np.abs(_d))); spoil[_m] = np.maximum(spoil[_m], _f * np.exp(-((np.abs(_d) - 3.0) / 1.0) ** 2))
_clr = (1 - np.maximum(apron, flat_)) * smooth(13, 17, np.hypot(X - S["hab"][0], Y - S["hab"][1])) * smooth(4.0, 5.2, np.abs(cu + 3)); rut = np.clip(rut * _clr, 0, 1); spoil = np.clip(spoil * _clr, 0, 1); _turn = smooth(-14, -11, cu) * smooth(8, 5, cu) * smooth(-30, -27, cv); H = H - (.42 * rut - .30 * spoil * (1 + .7 * clod)) * (1 - .85 * _turn)      # 차가 도는 자리(옆 18~26m)에서는 색으로만 남기고 얕게 한다
# 꼬리 밑: 끌려온 흙이 뜬 틈을 메운다. 높이는 선체를 아래에서 재어 둔 표(under.npy)를 따른다
_g = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "under.npy")); _g = np.where(np.isnan(_g) | (_g > P0 + 4.6), -999.0, _g); _g[np.arange(-45, 45.1, .5) > -24.5] = -999; _k = np.arange(-12, 13) * .5; _d = np.hypot(*np.meshgrid(_k, _k, indexing="ij")); _g = ni.grey_dilation(np.pad(_g, 14, constant_values=-999.0), structure=-.95 * _d); _g = ni.gaussian_filter(np.maximum(_g, P0 - 5), 2.4) + .15; pack = ni.map_coordinates(_g, [(cu + 45) * 2 + 14, (cv + 12) * 2 + 14], order=1, mode="constant", cval=P0 - 5)
_tv = cv + 1.1 * np.sin(ct / 11.0) + .5 * lump; _run = smooth(-68, -31, cu) * smooth(-24.4, -27.5, cu); _hgt = 5.1 * _run ** 1.25 * (1 + .16 * along(cv, 17, 6, 371))      # 배가 지나온 쪽으로 30m 넘게 낮아지는 끌린 흙
_plow = sum(a_ * np.exp(-((_tv - v_) / s_) ** 2) for v_, a_, s_ in ((-5.6, .95, 1.1), (-1.9, .55, .8), (2.6, .8, 1.0), (6.3, 1.0, 1.2))) * smooth(-31, -36, cu) * smooth(-72, -50, cu)                                   # 엔진 넷이 끌며 판 골
_bank = (1.5 * np.exp(-((_tv + 10.2) / 1.7) ** 2) + 1.15 * np.exp(-((_tv - 10.8) / 1.9) ** 2)) * smooth(-74, -42, cu) * smooth(-25.5, -31, cu) * np.clip(1 + .9 * along(cv, 9, 400, 373) + .5 * lump, .25, 1.9)          # 양옆으로 밀린 둑: 높이가 들쭉날쭉하고 군데군데 끊긴다
_drag = P0 + (_hgt - _plow * (.35 + .65 * _run)) * smooth(17, 9.5, np.abs(_tv)) + _bank + (.30 * clod + .22 * lump) * smooth(.15, .8, _hgt + _bank); _dm = np.clip(smooth(.05, .5, _hgt * smooth(17, 9.5, np.abs(_tv)) + _bank), 0, 1); H = H + np.maximum(_drag - H, -.5) * _dm
tail_ = np.maximum(smooth(P0 - .4, P0 + 1.0, pack), .55 * _dm * smooth(-52, -32, cu)); H = np.where(pack > P0 - 3, np.maximum(H, pack + .28 + .16 * clod + .12 * lump), H); H = H * (1 - feet) + (P0 + .04 * clod) * feet      # 뒷발 자리는 다시 평평하게
ways = np.maximum(ways, lane([(-34, 21), (-46, 15), (-52, 0), (-47, -14), (-36, -26)], 1.5, 4.5, 4))      # 끌린 흙을 넘어 거주 모듈로 가는 길을 다시 다진다
# 옆 추진기 넷의 밑: 땅을 긁으며 밀어 올린 흙에 반쯤 박혀 있다. 승강판과 문 앞, 발 자리는 비워 둔다
_g = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "under_wide.npy")); _g[:, np.abs(np.arange(-20, 20.1, .5)) < 11.2] = np.nan; _g[np.abs(np.arange(-45, 45.1, .5)) > 14.5] = np.nan; _g = np.where(np.isnan(_g) | (_g > P0 + 3.0), -999.0, _g); _k = np.arange(-12, 13) * .5; _d = np.hypot(*np.meshgrid(_k, _k, indexing="ij")); _g = ni.grey_dilation(np.pad(_g, 14, constant_values=-999.0), structure=-.55 * _d); _g = ni.gaussian_filter(np.maximum(_g, P0 - 5), 2.0) + .15; pods = ni.map_coordinates(_g, [(cu + 45) * 2 + 14, (cv + 20) * 2 + 14], order=1, mode="constant", cval=P0 - 5)
_free = 1 - np.maximum.reduce([apron, feet, smooth(-9.0, -7.9, cu) * smooth(5.5, 2.4, cu) * smooth(5, 7, av)]); H = H + (np.maximum(H, pods + .30 + .14 * clod + .10 * lump) - H) * _free * (pods > P0 - 2); pod_ = smooth(P0 - .6, P0 + .8, pods) * _free
grit = fbm(820, 2, 321, M); chop = fbm(420, 3, 323, M, True); near_ = smooth(330, 200, np.hypot(X - bx - 90, Y - by - 25)) * (1 - ways) * smooth(2, 7, DP) * smooth(6.8, 9.5, np.where(np.abs(cu) < 34, av, 99)) * (1 - np.maximum(apron, flat_)) * smooth(12, 18, np.hypot(X - S["hab"][0], Y - S["hab"][1]))
spill = np.interp(ct, line, ni.gaussian_filter1d(np.array([at(H, cen[k] + np.array([CD[1], -CD[0]]) * -21.5)[0] for k in range(len(line))]), 4)) - (.60 + .10 * lump) * np.clip(-cv - 21.5, 0, None) + .8 * clod + .5 * grit; sp_ = (cv < -21.5) & (-cv < 85) & (ct > 45) & (ct < SLIDE)
H = np.where(sp_, H + np.clip(spill - H, 0, None) * smooth(ww * 1.25, ww * 1.25 + 12, RV) * smooth(45, 70, ct) * smooth(SLIDE, SLIDE - 25, ct), H)      # 남쪽 둑의 흙이 골짜기로 쏟아져 비탈을 이룬다
dug = np.maximum.reduce([smooth(33, 22, w_) * smooth(SLIDE + 4, SLIDE - 18, ct) * smooth(48, 40, cu), smooth(.35, 1.4, prow), smooth(1.75, 1.2, np.hypot((ct - HIT) / 21, (cv - 1.5) / 14) + .3 * lump), swing])   # 뒤집힌 새 흙
H = H + near_ * (.08 * grit + .22 * np.clip(chop, -.3, 1) * smooth(-.2, .4, lump0)) + near_ * dug * (.15 * grit + .42 * np.clip(chop - .1, 0, 1))
bfly = smooth(.15, .8, along(cv, 400, 7, 291) * .6 + .55) * smooth(3.4, 1.2, np.hypot((ct - HIT + 16) / 24, cv / 19)) * smooth(-1.1, .1, (HIT - ct) / 22)                                                 # 튄 흙의 나비꼴 줄기
floor = smooth(17, 13, w_) * smooth(SLIDE, SLIDE - 25, ct) * smooth(26, 34, ct)
n6 = fbm(60, 3, 135, M); streak = smooth(.05, .75, along(cv, 85, 3.2, 293) * .7 + .35 * n6 + .12)
scorch = np.maximum.reduce([.9 * tail_, .8 * pod_, .62 * swing_in * (.55 + .6 * smooth(-.4, .5, n6)), .8 * floor * streak * smooth(215, 60, ct) + .25 * floor, .92 * smooth(1.05, .3, np.hypot((ct - 43) / 20, cv / 14) + .45 * n6) * smooth(22, 32, ct), .8 * smooth(1.0, .3, np.hypot((np.abs(cu) - 8.8) / 7, (av - 13.5) / 6) + .4 * n6),
    .7 * smooth(1.0, .25, np.hypot((ct - HIT + 8) / 27, cv / 15) + .5 * n6), .75 * smooth(4.0, 1.2, np.abs(cv - 23 - 5 * np.sin(ct / 21)) + 3 * n6) * smooth(74, 92, ct) * smooth(158, 138, ct), .6 * smooth(3.4, 1.0, np.abs(cv + 24 + 4 * np.sin(ct / 17)) + 3 * n6) * smooth(118, 130, ct) * smooth(196, 180, ct), .55 * smooth(1.0, .2, np.hypot((cu - 30) / 20, cv / 17) + .55 * fbm(40, 3, 138, M))])   # 흘러 탄 연료 띠 둘
# 배 둘레와 꼬리 밑의 흙은 걸어 다닐 만큼만 가파르다(31도 안쪽). 솟은 쪽을 깎아 맞추므로 네 발 자리와 배 안 바닥은 그대로다
_k = np.arange(-9, 10) * (X[0, 1] - X[0, 0]); _soft = ni.grey_erosion(H, structure=-.56 * np.hypot(*np.meshgrid(_k, _k, indexing="ij")), mode="nearest"); _in = smooth(23, 19, av) * smooth(-29.0, -27.3, cu) * smooth(36, 30, cu); H = H * (1 - _in) + _soft * _in
VEIN = np.array([bx, by]) + CD * 34 + LEFT * 52; _dv = np.hypot(X - VEIN[0], Y - VEIN[1]); _hv = float(np.median(H[_dv < 5])); _kv = smooth(11, 5, _dv); H = H * (1 - _kv) + (_hv + .06 * clod) * _kv      # 배 가까운 결정 광맥 자리: 지름 10m 평지, 나무 없음
LAND = np.array([bx + 80 * .7071, by - 80 * .7071]); _dv = np.hypot(X - LAND[0], Y - LAND[1]); _hv = float(np.median(H[_dv < 8])); _kv = smooth(26, 9.5, _dv); H = H * (1 - _kv) + (_hv + .07 * clod) * _kv      # 강하선이 내릴 자리: 배에서 동남쪽 80m, 반지름 9.5m
# 떨어진 개척선 앞머리로 가는 길: 함께 떨어진 조각이 평지를 긁고 튀어 골짜기로 들어갔다. 끌린 골이 가는 쪽을 가리키고, 골짜기를 따라 걸어 오를 길이 난다
BOW = np.array([(452, 562), (520, 604), (580, 640), (620, 664), (640, 680), (654, 703), (682, 716), (706, 720), (718, 732), (721, 747), (742, 752), (768, 764), (778, 782), (787, 799), (792, 814)], float); BOWD = (BOW[2] - BOW[0]) / np.hypot(*(BOW[2] - BOW[0]))
gouge = np.zeros((M, M)); _t = resample(BOW, 1.0); _t = np.c_[ni.gaussian_filter1d(_t[:, 0], 5, mode="nearest"), ni.gaussian_filter1d(_t[:, 1], 5, mode="nearest")]; ROUTE = _t
for _a, _b, _w, _dep in (((484, 578), (522, 601), 2.6, .8), ((556, 622), (612, 655), 3.6, 1.25)):
    _p = resample(np.array([_a, ((_a[0] + _b[0]) / 2 + 1.5, (_a[1] + _b[1]) / 2 - 1.5), _b], float), .5); _m = np.hypot(X - _p[:, 0].mean(), Y - _p[:, 1].mean()) < 60; _d, _i = cKDTree(_p).query(np.stack([X[_m], Y[_m]], 1)); _d = _d + (.6 * lump + .4 * clod)[_m]; _u = _i / len(_p); _f = smooth(0, .12, _u) * smooth(1.0, .93, _u)
    H[_m] = H[_m] - _dep * _f * smooth(_w, _w * .35, _d) + _dep * .75 * _f * np.exp(-((_d - _w * 1.35) / (_w * .35)) ** 2) * (1 + .8 * lump[_m]) + 1.7 * _dep * np.exp(-((_u - .985) / .03) ** 2) * smooth(_w * 1.5, _w * .4, _d); gouge[_m] = np.maximum(gouge[_m], _f * smooth(_w * 1.9, _w * .7, _d))
_drt = np.full((M, M), 1e3); _m = (np.abs(X - 640) < 330) & (np.abs(Y - 690) < 300); _drt[_m] = cKDTree(ROUTE).query(np.stack([X[_m], Y[_m]], 1))[0]; near_rt = smooth(230, 150, _drt) * smooth(45, 90, np.hypot(cu, cv))
# ---------- 6-3) 산과 절벽의 바위 결: 비탈을 따라 흘러내린 골, 층마다 튀어나온 턱, 그 밑의 돌 ----------
_hs = ni.gaussian_filter(H, 7).astype("f4"); _gy, _gx = np.gradient(_hs); _gl = np.hypot(_gx, _gy) + 1e-4; _gx = (_gx / _gl).astype("f4"); _gy = (_gy / _gl).astype("f4"); sd0 = slope_deg(H); _sl7 = slope_deg(_hs); crag = calm * (smooth(23, 33, _sl7) * (1 - near_rt) + smooth(17, 27, _sl7) * near_rt) * smooth(30, 75, np.hypot(cu, cv)); _pt = np.nonzero(crag > .01); _cw = crag[_pt].astype("f4")
def runnel(sig, reach, seed):
    """비탈 방향으로 늘인 잡음: 등고선을 따라서는 잘게, 물길을 따라서는 길게 이어진다. 평균 0, 편차 1"""
    g = ni.gaussian_filter(np.random.default_rng(seed).normal(size=(M, M)).astype("f4"), sig); g /= g.std(); s_ = np.zeros(len(_pt[0]), "f4")
    for way in (-1, 1):
        y_, x_ = _pt[0].astype("f4"), _pt[1].astype("f4")
        for _ in range(int(reach / 1.5)):
            iy, ix_ = np.clip(y_.round().astype(int), 0, M - 1), np.clip(x_.round().astype(int), 0, M - 1); s_ += g[iy, ix_]; y_ = y_ + way * 1.5 * _gy[iy, ix_]; x_ = x_ + way * 1.5 * _gx[iy, ix_]
    return s_ / (s_.std() + 1e-6)
_big, _fine = runnel(4.2, 60, 351), runnel(1.3, 24, 353); hard = np.clip(.62 + 1.3 * fbm(13, 3, 355, M)[_pt], .12, 1.25)
_z = H[_pt]; _cut = -4.6 * smooth(.15, 1.7, _big) + 1.8 * smooth(-.2, -1.5, _big) - 1.25 * smooth(.1, 1.5, _fine) + .5 * smooth(-.2, -1.4, _fine); _z = _z + _cw * _cut
_band = np.random.default_rng(363).random(4096); _wob = fbm(7, 3, 357, M)[_pt]; _tz = _z / 9.5 + .55 * np.sin(_z / 13.0 + 2.2 * _wob) + .30 * np.sin(_z / 5.3 + 1.1) + 1.5 * _wob + .06 * _fine; _k = np.floor(_tz).astype(int); _fr = _tz - _k; _z = _z + _cw * hard * 9.5 * .60 * np.clip(1.7 * _band[_k % 4096] - .35, 0, 1.15) * (smooth(.34, .60, _fr) - _fr)                       # 큰 층
_tz = _z / 2.6 + 1.3 * fbm(16, 3, 359, M)[_pt] + .10 * _fine; _k = np.floor(_tz).astype(int); _fr = _tz - _k; _z = _z + _cw * hard * 2.6 * .50 * np.clip(1.6 * _band[(_k * 7 + 5) % 4096] - .4, 0, 1) * (smooth(.30, .55, _fr) - _fr) + _cw * .35 * fbm(520, 2, 361, M, True)[_pt]
H[_pt] = _z
for _ in range(2): _st = slope_deg(H); _m1 = ni.gaussian_filter(smooth(44, 58, _st), 1.2) * np.clip(calm + smooth(200, 150, np.hypot(cu, cv)) * smooth(26, 34, np.hypot(cu, cv)), 0, 1); H = H * (1 - _m1) + ni.gaussian_filter(H, 1.5) * _m1
_c = ROUTE[np.hypot(*(ROUTE - [620, 664]).T).argmin():]; _z = at(ni.gaussian_filter(H, 2.5), _c); _end = float(np.median(H[np.hypot(X - 793.5, Y - 816) < 2.5])); _z = np.maximum(ni.gaussian_filter1d(_z, 15, mode="nearest"), _end - .47 * np.arange(len(_z))[::-1]); _z = np.minimum(_z, _end); _z = ni.gaussian_filter1d(_z, 4, mode="nearest"); _hi = smooth(-45, -20, np.arange(len(_z)) - len(_z)); _m = np.hypot(X - 715, Y - 745) < 150; _d, _i = cKDTree(_c).query(np.stack([X[_m], Y[_m]], 1)); _f = smooth(7.5 + 6 * _hi[_i], 2.4, _d + .7 * lump[_m]); H[_m] = H[_m] * (1 - _f) + (_z[_i] + .14 * clod[_m]) * _f; climb = np.zeros((M, M)); climb[_m] = _f; ways = np.maximum(ways, climb); log("오르는 길", len(_c), "가장 급한 곳 %.0f도" % np.degrees(np.arctan(np.abs(np.gradient(_z)).max())))
# 개척선 앞머리가 앉는 자리: 입구와 방 밑 9x13m는 평평하게, 몸통 밑은 배를 뚫지 않게 낮추고, 길 끝에서 서쪽으로 돌아 드는 길을 낸다
WB = np.array([790.0, 838.0]); _wa, _wb = (X - WB[0]) * .7071 - (Y - WB[1]) * .7071, (X - WB[0]) * .7071 + (Y - WB[1]) * .7071; _box = np.hypot(np.maximum(np.abs(_wa) - 6.5, 0), np.maximum(np.abs(_wb) - 4.5, 0)); WBH = float(H[_box == 0].mean())
_f = smooth(16, 2, np.hypot(np.maximum(np.abs(_wa - 12.5) - 8.5, 0), np.maximum(np.abs(_wb) - 7, 0)) * 2.4); H = H + np.minimum(WBH + .15 - H, 0) * _f; _f = smooth(6, .3, _box); H = H * (1 - _f) + WBH * _f
_c = np.array([(792, 814), (788.5, 819), (786, 825), (784.5, 831), (782.5, 837), (781.5, 842), (783.5, 844.5)], float); _c = resample(_c, .5); _c = np.c_[ni.gaussian_filter1d(_c[:, 0], 3, mode="nearest"), ni.gaussian_filter1d(_c[:, 1], 3, mode="nearest")]; _z = ni.gaussian_filter1d(at(ni.gaussian_filter(H, 1.5), _c), 8, mode="nearest"); _u = np.arange(len(_z)) / len(_z); _z = _z * (1 - smooth(.55, .85, _u)) + WBH * smooth(.55, .85, _u)
_m = np.hypot(X - 787, Y - 830) < 34; _d, _i = cKDTree(_c).query(np.stack([X[_m], Y[_m]], 1)); _f = smooth(6.5, 1.9, _d) * smooth(0, .8, _box[_m]); H[_m] = H[_m] * (1 - _f) + (_z[_i] + .06 * clod[_m]) * _f; _w = np.zeros((M, M)); _w[_m] = smooth(3.5, 1.5, _d); ways = np.maximum.reduce([ways, _w, smooth(4, 1, _box)]); log("앞머리 자리 높이 %.2f" % WBH)
log("바위 결", len(_pt[0]))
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
fresh = dug * (1 - .8 * ways); gravel = np.maximum(gravel, smooth(620, 420, np.hypot(X - bx - 60, Y - by)) * smooth(2, 7, DP) * smooth(.02, .38, n1 + .5 * lump0 + .5 * grit) * .42); gravel = np.maximum(gravel, fresh * smooth(-.15, .5, clod + .4 * lump) * .62); _nr = smooth(380, 240, np.hypot(X - bx, Y - by)) * smooth(38, 28, sd); _front = smooth(-48, -34, cu) * smooth(40, 28, cu) * smooth(-9, -13, cv) * smooth(-85, -65, cv); _b1 = fbm(105, 3, 401, M) + .25 * clod; _b2 = .6 * fbm(120, 3, 403, M) + .55 * fbm(38, 2, 405, M) + .2 * clod      # 한낮에도 땅이 한 장으로 보이지 않게: 짙은 자갈밭과 젖은 흙빛의 큰 얼룩
gravel = np.maximum.reduce([gravel, _nr * smooth(.03, .17, _b1) * .62 * (1 - .72 * _front), .8 * spoil, .5 * gouge]); soil = np.maximum(fresh * (.52 + .24 * smooth(-.3, .4, lump)), bfly * .42 * (1 - fresh)); soil = np.maximum.reduce([soil, _nr * smooth(.05, .20, _b2) * .58, .92 * rut * (.85 + .3 * clod), .85 * gouge * (.85 + .3 * clod), .38 * climb]); sand = sand * (1 - .85 * fresh); rock = np.maximum(rock, crag * smooth(24, 33, sd + n1 * 6) * .95); rock = np.maximum(rock * (1 - .75 * fresh * (ledge < 1)), smooth(.8, 2.5, ledge) * smooth(24, 34, sd))   # 갓 뒤집힌 흙은 젖은 듯 어둡고 돌이 섞였다
for i, a in ((6, np.maximum(scorch * .92, soil)), (5, taint * .93), (4, gravel), (3, snow), (2, rock), (7, life * .96), (1, sand)): W[i] = left * a; left = left * (1 - a)
W[0] = left

# ---------- 8) 나무·바위 ----------
def pick(F, p): return F[np.clip((p[:, 1]).round().astype(int), 0, M - 1), np.clip((p[:, 0]).round().astype(int), 0, M - 1)]
def scatter(cell, dens, seed):
    r = np.random.default_rng(seed); c = np.arange(0, SIZE, cell); a, b = np.meshgrid(c, c); p = np.stack([a.ravel(), b.ravel()], 1) + r.uniform(0, cell, (a.size, 2)); p = p[(p < SIZE - 4).all(1) & (p > 4).all(1)]
    return p[r.random(len(p)) < pick(dens, p)], r
open_ = smooth(pw + 2, pw + 7, DP) * smooth(ww * 1.2 + 1, ww * 1.2 + 6, RV) * smooth(1, 1.5, sites) * (H > WATER + .8 * (lk > .01)) * (lk < .05)
moist = .22 * smooth(120, 20, RV) + .12 * smooth(-1.5, 2, curv); forest = open_ * smooth(36, 27, sd) * smooth(330, 250, H + n2 * 40) * (.025 + .92 * smooth(-.2, .06, n2 * .9 + .3 * n1 + moist - .05)) * (1 - .93 * taint) * smooth(330, 60, dlk + n2 * 120)
hollow = 1 - smooth(330, 240, np.hypot(X - bx, Y - by)) * (1 - .9 * smooth(.1, 1.3, curv)); hollow = hollow * smooth(7, 11, np.hypot(X - VEIN[0], Y - VEIN[1])) * smooth(12, 17, np.hypot(X - LAND[0], Y - LAND[1])) * smooth(3, 6, _drt) * smooth(17, 20, np.hypot(X - 796, Y - 832)); forest = forest * hollow; tp, r = scatter(5.0, forest, 5); trees = np.c_[tp, r.uniform(.62, 1.3, len(tp)) * (1 - .3 * smooth(170, 260, pick(H, tp))), r.uniform(0, 360, len(tp))]
away = np.minimum(smooth(40, 58, np.hypot(cu / 1.3, cv * 1.15)), 1 - smooth(.02, .2, dug)) * (1 - ways) * smooth(14, 24, np.hypot(X - S["hab"][0], Y - S["hab"][1])); bare = open_ * away * hollow * smooth(24, 15, sd) * smooth(60, 200, dlk) * (1 - taint) * (1 - jungle)
fp, r = scatter(6.5, bare * (.05 + .34 * smooth(-.05, .3, fbm(16, 3, 141, M))), 8); quiver = np.c_[fp, r.uniform(.7, 1.35, len(fp)), r.uniform(0, 360, len(fp))]; fp, r = scatter(12, bare * .09, 9); dead = np.c_[fp, r.uniform(.8, 1.3, len(fp)), r.uniform(0, 360, len(fp))]
open_ = open_ * away
ap, r = scatter(6.0, smooth(pw + 2, pw + 7, DP) * jungle * (.35 + .5 * smooth(-.1, .3, n2)), 12); alien = np.c_[ap, r.uniform(3.4, 6.0, len(ap)), r.uniform(0, 360, len(ap))]; log("외계 정글 나무", len(ap))
rp, r = scatter(7.5, open_ * (.05 + .30 * smooth(24, 36, sd) + .22 * smooth(ww * 4, ww * 1.5, RV)) * smooth(50, 40, sd), 6); rocks = np.c_[rp, r.lognormal(-.1, .6, len(rp)).clip(.3, 4.5), r.uniform(0, 360, len(rp))]
foot = open_ * smooth(14, 20, sd) * smooth(33, 27, sd) * smooth(.05, .5, ni.maximum_filter(crag, 25)) * smooth(620, 420, np.hypot(X - bx, Y - by)); rp, r = scatter(8.0, np.clip(foot * .75, 0, 1), 16); rocks = np.concatenate([rocks, np.c_[rp, r.lognormal(.25, .65, len(rp)).clip(.5, 5.0), r.uniform(0, 360, len(rp))]]); log("무너진 돌", len(rp))

(H / HMAX * 65535).round().astype("<u2").tofile(f"{out}/height.r16")
Z = ni.zoom(W, (1, 1024 / M, 1024 / M), order=1); Z = np.clip(Z, 0, 1); Z /= Z.sum(0, keepdims=True) + 1e-9; (Z.transpose(1, 2, 0) * 255).round().astype("u1").tofile(f"{out}/splat.bin")
trees.astype("<f4").tofile(f"{out}/trees.bin"); rocks.astype("<f4").tofile(f"{out}/rocks.bin"); quiver.astype("<f4").tofile(f"{out}/quiver.bin"); dead.astype("<f4").tofile(f"{out}/dead.bin"); alien.astype("<f4").tofile(f"{out}/alien.bin")
def pack(L, f): np.concatenate([[len(L)]] + [np.r_[len(a), a.ravel()] for a in L]).astype("<f4").tofile(f)
pack([np.c_[r[:, :3], r[:, 3] * 1.45] for r in rivers if r[:, 3].max() >= WET], f"{out}/rivers.bin"); pack([np.c_[p, np.full(len(p), w), p[:, 0] * 0] for _, p, w in roads], f"{out}/roads.bin")
ys, xs = np.nonzero(lake); lb = [float(xs.min() * DX - 12), float(ys.min() * DX - 12), float(xs.max() * DX + 12), float(ys.max() * DX + 12)]
json.dump({"size": SIZE, "hmax": HMAX, "heightRes": M, "splatRes": 1024, "layers": 8, "crash": [float(CD[0]), float(CD[1])], "door": [float(LEFT[0]), float(LEFT[1])], "belly": BELLY, "bury": BURY, "pitch": PITCH, "roll": ROLL, "slide": [HIT, SLIDE], "water": WATER, "lake": lb, "sites": [{"name": k, "x": float(v[0]), "z": float(v[1])} for k, v in S.items()]}, open(f"{out}/region.json", "w"), indent=1)
pr = np.percentile(sd[(DP < 1) & (RV > 12)], [50, 95]); log("높이 %.0f~%.0f, 나무 %d, 바위 %d, 35도 이하 %.0f%%, 길 경사 중간 %.0f도 상위5%% %.0f도, 여울 %d곳" % (H.min(), H.max(), len(trees), len(rocks), (sd < 35).mean() * 100, *pr, ni.label(ford)[1]))
print({k: (round(v[0]), round(v[1]), round(float(at(H, np.array(v))[0]))) for k, v in S.items()})
np.savez_compressed(f"{out}/site.npz", dug=dug.astype("f2"), ways=ways.astype("f2"), scorch=scorch.astype("f2"), ledge=ledge.astype("f2"))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scatter_site.py"), encoding="utf-8").read())
if len(sys.argv) > 2:
    from PIL import Image, ImageDraw
    col = np.array([[150, 124, 92], [196, 168, 124], [122, 98, 90], [236, 240, 245], [150, 142, 130], [112, 58, 62], [44, 36, 32], [96, 108, 60]], float); img = np.tensordot(W.transpose(1, 2, 0), col, 1); img[((RV < ww * 1.1) & ~ford & WP[RI]) | (lk > .5)] = (44, 88, 106)
    ti = trees[:, :2].astype(int); tm = np.zeros((M, M)); tm[ti[:, 1], ti[:, 0]] = 1; tm = np.clip(ni.gaussian_filter(tm, 1.3) * 11, 0, 1)[..., None]; img = img * (1 - tm) + np.array([32, 62, 50]) * tm
    gy, gx = np.gradient(H); L = (gx * .55 - gy * .55 + .8) / np.sqrt(gx ** 2 + gy ** 2 + 1); L = np.clip(.28 + .95 * L, .2, 1.25); im = Image.fromarray(np.clip(img * L[..., None], 0, 255).astype("u1")[::-1]).resize((1200, 1200), Image.LANCZOS); d = ImageDraw.Draw(im); f = 1200 / SIZE
    for k, (x, y) in S.items(): x, y = x * f, 1200 - y * f; d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(255, 230, 120), width=2); d.text((x + 7, y - 6), k, fill=(255, 240, 170))
    im.save(sys.argv[2], quality=88)
