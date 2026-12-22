"""외계 식물·자연물 도구(그림과 모양). numpy·scipy·PIL만 쓴다. Blender 없이 텍스처 아틀라스, 메시, 멀리 보는 그림판, 미리보기를 만든다.
실제 물건은 flora_build.py. 좌표: 1 = 1m, 위 +Z, 원점 = 땅에 닿는 가운데.
아틀라스
  bark  4096x2048  세로로 이어지는 띠 8개(BARK 순서)      earth 2048x2048  띠 4개(EARTH)      leaf 4096x2048  투명 잎 그림(CELL)      far 멀리 보는 그림판(flora_build)
  각각 _color(leaf·far는 알파 포함), _normal(OpenGL, +Y 위), _mask(R 투과, G 가림, B 빛, A 매끈함)
정점 색: R 줄기 휨(1 = _BendMeters), G 잎 떨림, B 위상, A 가림"""
import numpy as np, math, os
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw

BARK = ["giant", "smooth", "scar", "root", "dead", "cap", "gill", "succ"]; EARTH = ["bone", "clay", "sinter", "salt"]
SW, GUT, SH = 512, 24, 2048                                                            # 띠 폭, 좌우 여백(밉맵 번짐 막이), 높이
CELL = dict(big=(0, 0, 512, 1024), lobe=(512, 0, 512, 1024), fern=(1024, 0, 512, 1024), moss=(1536, 0, 512, 1024), twigA=(2048, 0, 1024, 1024), twigB=(3072, 0, 1024, 1024),
            twigC=(0, 1024, 1024, 1024), strap=(1024, 1024, 256, 1024), blade=(1280, 1024, 256, 1024), vine=(1536, 1024, 512, 1024), dry=(2048, 1024, 512, 512), dryleaf=(2048, 1536, 512, 512),
            lichen=(2560, 1024, 512, 512), petal=(2560, 1536, 256, 512), petalB=(2816, 1536, 256, 512), round=(3072, 1024, 512, 1024), leafD=(3584, 1024, 512, 1024))   # 왼쪽 위에서 x, y, w, h
LW, LH = 4096, 2048
C = lambda *c: np.array(c, "f4") / 255
def mix(a, b, t): t = np.asarray(t); t = t[..., None] if np.ndim(a) and np.shape(a)[-1:] == (3,) and t.ndim < 3 else t; return a * (1 - t) + b * t
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ---------- 잡음 ----------
def noise(h, w, scale=64, beta=2.0, ax=1.0, ay=1.0, seed=0):
    """이어지는 잡음(평균 0, 표준편차 1). scale = 가장 큰 무늬 화소, ax·ay = 그 방향으로 늘이는 배율."""
    r = np.random.default_rng(seed); fy = np.fft.fftfreq(h)[:, None] * ay; fx = np.fft.rfftfreq(w)[None] * ax; f = np.sqrt(fx * fx + fy * fy) * scale
    a = 1 / (1 + f ** 2) ** (beta / 2); a[0, 0] = 0; n = np.fft.irfft2(np.fft.rfft2(r.standard_normal((h, w))) * a, (h, w)); return ((n - n.mean()) / n.std()).astype("f4")
def samp(a, y, x): return nd.map_coordinates(a, [y, x], order=1, mode="grid-wrap")
def worley(h, w, n, sx=1.0, sy=1.0, warp=0, seed=0):
    """이어지는 세포 무늬: (가장 가까운 점까지, 둘째 - 첫째, 세포마다 난수). sx·sy = 세포를 늘이는 배율."""
    r = np.random.default_rng(seed); p = r.random((n, 2)) * (h, w); q = np.concatenate([p + (i * h, j * w) for i in (-1, 0, 1) for j in (-1, 0, 1)]) / (sy, sx); y, x = np.mgrid[:h, :w].astype("f4")
    if warp: y = y + noise(h, w, 90, 2.2, seed=seed + 1) * warp * sy; x = x + noise(h, w, 90, 2.2, seed=seed + 2) * warp * sx
    d, i = cKDTree(q).query(np.c_[(y / sy).ravel(), (x / sx).ravel()], k=2, workers=-1); return d[:, 0].reshape(h, w).astype("f4"), (d[:, 1] - d[:, 0]).reshape(h, w).astype("f4"), r.random(n)[i[:, 0] % n].reshape(h, w).astype("f4")
def normal_of(H, k, wrap=True):
    m = "wrap" if wrap else "nearest"; dx = nd.correlate1d(H, [-.5, 0, .5], 1, mode=m) * k; dy = nd.correlate1d(H, [-.5, 0, .5], 0, mode=m) * k; n = np.stack([-dx, dy, np.ones_like(H)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True)
def ao_of(H, k=1.0, wrap=True):
    m = "wrap" if wrap else "nearest"; return np.clip(1 - k * sum(np.clip(nd.gaussian_filter(H, s, mode=m) - H, 0, None) for s in (3, 10, 28)), .25, 1)

# ---------- 띠: 저마다 (색, 높이, 매끈함, 투과, 빛) ----------
def strip(name):
    w, h = SW - 2 * GUT, SH; flip = name not in ("smooth", "cap"); N = lambda s, b=2., ax=1., ay=1., k=0: noise(h, w, s, b, *((ay, ax) if flip else (ax, ay)), hash_(name) + k); big = N(260, 2.6); fine = N(6, 1.2, k=1); z = np.zeros((h, w), "f4"); tr, em = z, z; f3 = fine[..., None]
    y, x = np.mgrid[:h, :w].astype("f4")
    if name == "giant":                                                                # 깊게 갈라진 껍질 판, 틈은 먹색, 군데군데 이끼
        _, e, c = worley(h, w, 95, 1, 4.6, .1, 11); _, e2, c2 = worley(h, w, 520, 1, 2.6, .12, 12); fib = N(30, 1.6, 3.2, .35, 2)
        pl = sm(1, 13, e); H = pl * (.62 + .3 * c) + .10 * sm(0, 5, e2) + .055 * fib + .02 * fine; col = mix(C(34, 28, 30), mix(C(92, 72, 66), C(116, 98, 90), c), np.clip(pl * .85 + fib * .10, 0, 1)); col = mix(col, C(104, 66, 48), sm(.4, 1.5, N(120, 2.2, k=5)) * .45 * pl)
        mo = sm(.35, 1.2, big + .5 * N(24, 1.6, k=6)) * sm(.2, .75, H); col = mix(col, C(72, 80, 58) * (1 + .22 * f3), mo * .85); H = H + mo * (.05 + .03 * fine); sm_ = .16 + .08 * (1 - mo); amp = 26
    elif name == "smooth":                                                             # 매끈한 자회색 껍질, 가로 숨구멍, 벗겨진 자리는 적갈
        st = N(60, 1.8, 2.5, .3, 2); pn = N(200, 2.3, 1.4, .7, 3) + .22 * N(30, 1.8, k=4); pe = sm(.62, .70, pn); lip = np.exp(-((pn - .60) / .07) ** 2)
        d, _, c = worley(h, w, 420, 3.4, .55, .05, 21); le = sm(9, 4, d) * (c > .55); col = mix(C(104, 90, 104), C(134, 122, 130), np.clip(.5 + .3 * st, 0, 1)); col = mix(col, C(76, 82, 74), sm(.5, 1.6, big) * .6); col = mix(col, C(70, 54, 58), le * .7)
        col = mix(col, mix(C(94, 66, 56), C(118, 90, 74), np.clip(.5 + .35 * st, 0, 1)), pe); H = .5 - .22 * pe + .16 * lip + .10 * le * (1 - pe) + .045 * st + .012 * fine; sm_ = .34 - .1 * pe; amp = 20
    elif name == "scar":                                                               # 잎이 떨어진 마름모 자국이 비늘처럼
        R, K = 26, 7; v = (y / h * R + .10 * N(110, 2.6, k=8)) % R; row = np.floor(v); u = x / w * K + .5 * (row % 2) + .09 * N(120, 2.6, k=9); cu = np.floor(u); r = np.random.default_rng(31).random((R, K)); q = r[row.astype(int) % R, cu.astype(int) % K]; fu, fv = u - cu - .5, v - row
        wv = .06 * N(40, 2, k=2); ed = 1 - np.abs(fu) * 1.75 - np.abs(fv - .45 + wv) * .95; pl = sm(0, .28, ed); lip = sm(.95, .55, fv) * pl; fib = N(26, 1.5, 3.4, .3, 3); sc = sm(.12, .05, np.hypot(fu * .8, fv - .42))
        H = pl * (.35 + .4 * (1 - fv)) + .07 * fib + .12 * q * pl - .15 * sc; col = mix(C(32, 26, 28), mix(C(86, 66, 56), C(112, 92, 78), q), np.clip(lip + .12 * fib, 0, 1)); col = mix(col, C(48, 34, 34), sc * .8); col = mix(col, C(74, 82, 60), sm(.6, 1.6, big) * .6); sm_ = .14 + z; amp = 26
    elif name == "root":                                                               # 꼬인 힘줄 같은 뿌리·덩굴
        yy = (y + x * (h / w) * .5) % h; a = N(34, 1.7, 3.2, .16, 2); a = samp(a, (y + 0) % h, (x + 60 * np.sin(y / h * 2 * np.pi)) % w); rg = 1 - np.abs(a); b = N(12, 1.6, 2.2, .25, 3)
        H = .5 + .24 * rg + .08 * b + .02 * fine; col = mix(C(44, 34, 38), mix(C(108, 84, 76), C(86, 78, 82), sm(-.6, .8, big)), np.clip(.45 + .32 * rg + .12 * b, 0, 1)); col = mix(col, C(70, 78, 56), sm(.7, 1.5, N(90, 2, k=5)) * .7); sm_ = .22 + z; amp = 22
    elif name == "dead":                                                               # 바랜 은회색 죽은 나무, 길게 튼 금
        fib = N(50, 1.55, 4, .08, 2); f2 = N(14, 1.4, 2.4, .08, 3); cr = N(90, 2, 5, .13, 4); c = sm(.10, .0, np.abs(cr + .15 * f2)) * sm(-.3, .6, N(200, 2.2, k=6)); H = .6 + .10 * fib + .06 * f2 - .5 * c + .012 * fine
        col = mix(C(98, 84, 74), C(158, 146, 132), np.clip(.5 + .2 * fib + .14 * f2, 0, 1)); col = mix(col, C(118, 86, 62), sm(.3, 1.6, big) * .6); col = mix(col, C(38, 30, 28), c * .92); sm_ = .16 + z; amp = 22
    elif name == "cap":                                                                # 균류 갓: 나이테 띠가 v를 따라 가장자리(0.25 간격)로 갈수록 밝아진다
        v = (y / h * 4 + .020 * N(120, 2.2, 1, 1, 2) + .006 * N(20, 1.6, k=3)) % 1; v = 1 - v; b1 = .5 + .5 * np.sin(v * 2 * np.pi * 7); g = [(0, C(40, 32, 34)), (.35, C(66, 48, 46)), (.7, C(94, 68, 56)), (.88, C(122, 98, 78)), (.96, C(154, 134, 110)), (1, C(136, 114, 94))]
        col = np.stack([np.interp(v, [a for a, _ in g], [c[i] for _, c in g]) for i in range(3)], -1).astype("f4"); col = mix(col, col * .62, b1 * .55); col = mix(col, C(86, 88, 70), sm(.6, 1.7, big) * .45); wr = N(26, 1.8, 1.6, .8, 5); H = .5 + .13 * b1 + .07 * wr + .02 * fine; col = col * (1 + .07 * wr[..., None]); sm_ = .32 + .12 * (1 - b1); amp = 20; tr = .15 + z
    elif name == "gill":                                                               # 주름살: u로 촘촘한 홈. 홈 속이 아주 희미하게 빛난다
        fr = 42; wv = .8 * noise(h, w, 200, 2.2, 1, 1, 5) * 2.2; g = .5 + .5 * np.sin((x / w * fr) * 2 * np.pi + wv * .6); fk = .5 + .5 * np.sin((x / w * fr * 2) * 2 * np.pi + wv * 1.2); rg = np.maximum(g ** .6, .7 * fk * sm(.1, .8, N(160, 2, k=3))); H = rg * .8 + .03 * fine
        col = mix(C(88, 74, 74), mix(C(140, 124, 114), C(118, 100, 106), np.clip(.5 + .4 * big, 0, 1)), rg); em = (1 - rg) ** 1.5 * np.clip(.65 + .35 * N(70, 2, k=7), 0, 1); tr = .45 + z; sm_ = .3 + z; amp = 16
    elif name == "succ":                                                               # 다육 껍질: 한 폭 = 마루 하나. 가운데에 가시자리
        u = x / w - .5; v = (y / h * 14) % 1 - .5; d = np.hypot(u * w / 40, v * h / 14 / 26); ar = sm(1, .45, d); wx = N(80, 2, k=2); H = .5 + .3 * ar + .03 * wx + .015 * fine; col = mix(C(84, 92, 78), C(112, 112, 100), np.clip(.5 + .3 * wx, 0, 1)); col = mix(col, C(104, 72, 88), sm(.10, .5, np.abs(u) + .06 * wx) * .75)
        ck = sm(.5, 1.3, N(150, 2.1, 1, 1, 4) + .3 * N(16, 1.5, k=5)); col = mix(col, mix(C(124, 98, 74), C(92, 72, 58), np.clip(.5 + .4 * N(10, 1.4, .6, 2, 6), 0, 1)), ck); H = H + ck * .08 * N(9, 1.4, .5, 2.4, 6); col = mix(col, C(178, 164, 138), ar * .8); sm_ = .42 * (1 - ck) + .1; tr = .12 + z; amp = 16
    elif name == "bone":
        _, e, c = worley(h, w, 60, 1, 5, .16, 51); cr = sm(1.6, .2, e) * sm(-.2, .7, N(160, 2.2, k=2)); d, _, q = worley(h, w, 1500, 1, 1.5, 0, 52); po = sm(3.4, 1.4, d) * (q > .82) * sm(.0, .9, N(110, 2.2, k=3)); fib = N(36, 1.6, 3, .2, 4); H = .6 + .04 * fib - .3 * cr - .25 * po + .01 * fine
        col = mix(C(150, 132, 106), C(196, 184, 160), np.clip(.55 + .16 * fib + .25 * big, 0, 1)); col = mix(col, C(108, 78, 56), sm(.3, 1.6, N(210, 2.4, k=5)) * .7); col = mix(col, C(58, 46, 40), np.clip(cr + po, 0, 1) * .85); sm_ = .24 + z; amp = 18
    elif name == "clay":                                                               # 흙기둥: 침 섞인 흙 알갱이, 흘러내린 골
        d, e, c = worley(h, w, 2600, 1, 1, .3, 61); gr = sm(15, 2, d); ch = N(80, 2, 2.4, .35, 2); d2, _, q2 = worley(h, w, 70, 1, 1.3, .1, 62); ho = sm(17, 11, d2) * (q2 > .62); H = .35 + .22 * gr * (.5 + c) + .12 * ch + .03 * fine - .5 * ho; col = mix(C(84, 62, 48), mix(C(140, 110, 84), C(120, 90, 68), c), np.clip(.35 + .5 * gr + .16 * ch, 0, 1)); col = mix(col, C(156, 132, 104), sm(.4, 1.6, big) * .5); col = mix(col, C(36, 26, 22), ho * .9); sm_ = .08 + z; amp = 24
    elif name == "sinter":                                                             # 간헐천 침전물: v를 따라 계단진 테, 흰 회색에서 황토·녹빛
        t = y / h * 26 + .5 * N(150, 2.6, k=2) + .05 * N(24, 1.8, k=3); f = t - np.floor(t); rim = sm(0, .16, f) * sm(1, .86, f); H = .3 + .35 * f + .2 * rim + .07 * N(9, 1.5, k=5); q = .5 + .5 * np.sin(y / h * 2 * np.pi * 2 + big * .8); col = mix(C(164, 156, 142), C(140, 112, 82), q); col = mix(col, C(108, 70, 54), sm(.6, 1.6, N(140, 2.2, k=6)) * .65); col = mix(col, col * .7, sm(.22, 0, f)); sm_ = .3 + .2 * rim; amp = 20
    else:                                                                              # salt: 흐린 회백 결정, 속의 금과 분홍빛 띠
        a = N(70, 1.8, 1.2, .5, 2); _, e, c = worley(h, w, 46, 1, 2.2, .1, 71); fr = sm(2.2, .3, e); H = .5 + .05 * a + .06 * c - .10 * fr + .015 * fine; col = mix(C(150, 144, 142), C(200, 196, 190), np.clip(.5 + .3 * a, 0, 1)); col = mix(col, C(172, 132, 122), sm(.1, 1.6, big) * .4); col = mix(col, C(226, 222, 214), fr * .6); col = mix(col, C(140, 116, 100), sm(1.2, 2.2, N(60, 2, k=6)) * .7); sm_ = .62 - .3 * fr + z; tr = .4 + z; amp = 8
    H = H.astype("f4"); ao = ao_of(H, 1.1); col = np.clip(col * (1 + .035 * f3) * (.55 + .45 * ao[..., None]), 0, 1); return col.astype("f4"), normal_of(H, amp), np.stack([tr + z, ao, em + z, np.clip(sm_ + z, 0, 1)], -1).astype("f4")
def hash_(s): return sum(ord(c) * (i + 3) * 7 for i, c in enumerate(s)) % 9973
def strips(names):
    out = []
    for n in names: out.append([np.concatenate([a[:, -GUT:], a, a[:, :GUT]], 1) for a in strip(n)])
    return [np.concatenate([o[k] for o in out], 1) for k in range(3)]

# ---------- 잎 그림 ----------
def leaf(w, h, prof, cols, vein=C(140, 110, 96), nv=11, slope=.55, lobes=0, holes=0, rag=.03, crinkle=1., seed=0, edge=None, glow=0):
    """잎 하나(아래가 밑동). prof(v) = 반폭 0..1, cols = (밑동 색, 끝 색). lobes = 옆맥 사이로 파이는 깊이, holes = 벌레 먹은 구멍. 돌려주는 값 = (RGBA, 높이, 매끈함)"""
    y, x = np.mgrid[:h, :w].astype("f4"); v = 1 - (y + .5) / h; u = (x + .5) / w * 2 - 1; N = lambda s, b=2., ax=1., ay=1., k=0: noise(h, w, s, b, ax, ay, seed * 31 + k); s = w / 512; n1 = N(110 * s + 8, 2.2, k=1)
    u = u + .05 * np.sin(v * 5 + seed) * v; p = np.maximum(prof(v), 1e-4); a = np.abs(u); t = a / p; L = (v - slope * a * .8 * (w / h) * 2 + .02 * n1 * .5) * nv + .37 * (u > 0) * (nv > 4); k = np.floor(L); f = L - k; rr = np.random.default_rng(seed + 5).random(400); q = rr[(k.astype(int) + 200 * (u > 0)) % 400]
    lim = 1 + rag * N(46 * s + 4, 2.1, k=2)
    if lobes: lim = lim - lobes * (.45 + .75 * q) * sm(.36, .03, np.minimum(f, 1 - f)) * sm(.1, .3, v)
    A = sm(0, 2.2 / (w * .5), (lim - t) * p)
    if holes: d, _, c = worley(h, w, 26, 1, 1.5, .18, seed + 9); A = A * (1 - sm(20 * s, 15 * s, d) * (c < holes) * (t > .15))
    mid = np.exp(-(a / (.030 * (1.25 - v))) ** 2); ve = np.exp(-(np.minimum(f, 1 - f) / .055) ** 2) * sm(1.05, .3, t) * (nv > 0); d2, e2, c2 = worley(h, w, int(420 * (h / 1024)), 1, 1, .1, seed + 3); net = sm(3.0 * s + .4, .4, e2)
    H = .34 * mid + .20 * ve + .05 * net + crinkle * .20 * np.sin(np.clip(f, 0, 1) * np.pi) * sm(.05, .5, t) + .04 * n1
    col = mix(cols[0], cols[1], np.clip(v + .14 * n1, 0, 1)); col = col * (1 + .10 * n1[..., None] + .05 * N(5, 1.2, k=4)[..., None]) * (1 - .16 * net[..., None]); col = mix(col, vein, np.clip(mid * .8 + ve * .5, 0, 1)); ec = C(112, 74, 52) if edge is None else edge
    col = mix(col, ec, np.clip(sm(.86, 1.0, t / np.maximum(lim, .2)) * .75 + sm(1.35, 1.9, N(34 * s + 4, 2, k=6)) * .8, 0, 1)); return np.dstack([np.clip(col, 0, 1), A]).astype("f4"), H.astype("f4")
class Canvas:
    def __init__(s, w, h): s.w, s.h = w, h; s.c = np.zeros((h, w, 3), "f4"); s.a = np.zeros((h, w), "f4"); s.H = np.zeros((h, w), "f4"); s.b = np.zeros((h, w), "f4")
    def paste(s, sp, x, y, ang, size, shade=1.0, flat=1.0, lift=.2):
        """그림 sp를 밑동이 (x, y)에 오게 ang(위 = 0, 시계 방향 +)로 돌려 얹는다. size = 길이 화소, flat = 옆으로 눌린 정도."""
        im, h = sp; ih, iw = h.shape; k = ih / size; ca, sa = math.cos(ang), math.sin(ang); ux, uy = sa, -ca; hw = size * iw / ih * .5 * flat; P = [(x + ux * l + uy * -m, y + uy * l + ux * m) for l in (0, size) for m in (-hw, hw)]
        x0, x1 = int(max(0, min(p[0] for p in P) - 2)), int(min(s.w, max(p[0] for p in P) + 3)); y0, y1 = int(max(0, min(p[1] for p in P) - 2)), int(min(s.h, max(p[1] for p in P) + 3))
        if x1 <= x0 or y1 <= y0: return
        Y, X = np.mgrid[y0:y1, x0:x1].astype("f4"); dx, dy = X - x, Y - y; l = dx * ux + dy * uy; m = dx * -uy + dy * ux; co = [ih - 1 - l * k, iw / 2 + m * k / flat]; mip = nd.gaussian_filter(im, (k * .4, k * .4, 0)) if k > 1.5 else im
        g = [nd.map_coordinates(mip[..., i], co, order=1, cval=0) for i in range(4)]; hh = nd.map_coordinates(h, co, order=1, cval=0); a = g[3]; S = np.s_[y0:y1, x0:x1]; sh = nd.gaussian_filter(a, max(1.5, size * .025))
        s.c[S] *= (1 - .45 * np.clip(sh - a, 0, 1))[..., None]; s.c[S] = s.c[S] * (1 - a[..., None]) + np.dstack(g[:3]) * shade * a[..., None]; s.a[S] = np.maximum(s.a[S], a); s.b[S] = s.b[S] + (s.a[S] > .5) * lift * a * .3; s.H[S] = s.H[S] * (1 - a) + (hh * .6 * size / 260 + s.b[S]) * a
    def line(s, pts, w0, w1, c0, c1, lift=.4):
        """굵기가 변하는 가지 하나."""
        P = np.array(pts, "f4"); n = len(P); q = Image.new("L", (s.w * 2, s.h * 2)); d = ImageDraw.Draw(q)
        for i in range(n - 1): w = 2 * (w0 + (w1 - w0) * i / (n - 1)); d.line([tuple(P[i] * 2), tuple(P[i + 1] * 2)], fill=255, width=max(1, round(w))); r = w / 2; d.ellipse([*(P[i] * 2 - r), *(P[i] * 2 + r)], fill=255)
        a = np.asarray(q.resize((s.w, s.h), Image.BOX), "f4") / 255; t = np.clip(np.linspace(0, 1, s.h)[:, None], 0, 1); s.c = s.c * (1 - a[..., None]) + mix(np.broadcast_to(c0, s.c.shape), c1, np.broadcast_to(t, a.shape)) * a[..., None]; s.a = np.maximum(s.a, a); s.H = np.maximum(s.H, a * lift)
    def out(s): return np.dstack([s.c, s.a]), s.H
P_ = lambda *k: (lambda v: np.interp(v, [a for a, _ in k], [b for _, b in k]).astype("f4"))
def curve(p, ang, ln, bend, n=14, wob=0, r=None):
    out = [p]; x, y = p
    for i in range(n): ang += bend / n + (r.normal() * wob if r else 0); x += math.sin(ang) * ln / n; y -= math.cos(ang) * ln / n; out.append((x, y))
    return out
def cluster(sp, seed, n_side=7, spread=.62, size=(190, 260), twig=(C(70, 52, 50), C(92, 70, 66)), main=900, dens=1.0, droop=.0, per=6):
    """잔가지에 잎이 달린 카드(밑동은 아래 가운데). 가지마다 잎을 번갈아 단다."""
    r = np.random.default_rng(seed); cv = Canvas(1024, 1024); st = curve((512, 1020), r.normal() * .03, main * .83, r.normal() * .2, 18, .03, r); br = [(st, 7, 2)]
    for k in range(n_side):
        i = 2 + int(k / n_side * 13); sd = -1 if k % 2 else 1; an = sd * (spread + .5 * r.random()); L = (1 - k / n_side * .55) * 385 * (.8 + .3 * r.random()); br.append((curve(st[i], an, L, sd * droop + r.normal() * .25, 12, .05, r), 4.5, 1.5))
    lv = []
    for c, a, b in br: cv.line(c, a, b, *twig)
    for c, _, _ in br:
        m = len(c); cnt = int(per * dens * (2 if m > 14 else 1))
        for j in range(cnt): i = min(m - 2, 1 + int((j + .5 + r.random() * .4) / cnt * (m - 1))); p, q = c[i], c[i + 1]; ta = math.atan2(q[0] - p[0], p[1] - q[1]); lv.append((p, ta + (-1 if j % 2 else 1) * (.55 + .5 * r.random())))
        p, q = c[-2], c[-1]; lv.append((q, math.atan2(q[0] - p[0], p[1] - q[1])))
    r.shuffle(lv)
    for i, (p, a) in enumerate(lv): cv.paste(sp[i % len(sp)], *p, a, r.uniform(*size), .58 + .5 * i / len(lv) + r.normal() * .06, .72 + .34 * r.random())
    return cv.out()
def cells():
    """CELL마다 (RGBA, 높이, 법선 세기, 매끈함, 투과, 빛)."""
    O = {}; r = np.random.default_rng(77); ov = P_((0, .04), (.06, .30), (.25, .80), (.45, .95), (.7, .74), (.9, .3), (1, 0)); lance = P_((0, .05), (.12, .45), (.4, .92), (.7, .62), (.92, .16), (1, 0))
    O["big"] = (*leaf(512, 1024, P_((0, .05), (.04, .42), (.14, .80), (.35, .96), (.6, .84), (.85, .42), (.96, .12), (1, 0)), (C(66, 78, 60), C(88, 74, 88)), C(150, 112, 116), 13, .5, .10, .10, .03, 1.2, 3), 15, .46, .55, 0)
    O["lobe"] = (*leaf(512, 1024, P_((0, .05), (.05, .5), (.2, .97), (.5, .97), (.8, .66), (1, .02)), (C(58, 56, 70), C(86, 60, 76)), C(142, 96, 86), 8, .9, .78, .16, .03, 1.0, 5), 15, .42, .5, 0)
    O["round"] = (*leaf(512, 1024, P_((0, .04), (.03, .5), (.12, .85), (.3, .98), (.55, .95), (.8, .7), (.95, .3), (1, 0)), (C(84, 48, 56), C(64, 66, 58)), C(168, 84, 78), 9, .8, 0, .06, .03, 1.6, 7), 18, .5, .6, 0)
    O["leafD"] = (*leaf(512, 1024, P_((0, .05), (.1, .34), (.35, .78), (.6, .88), (.8, .6), (.95, .16), (1, 0)), (C(84, 88, 66), C(98, 84, 70)), C(126, 116, 88), 16, .4, 0, .2, .02, .7, 9), 14, .4, .55, 0)
    O["strap"] = (*leaf(256, 1024, P_((0, .5), (.1, .7), (.4, .92), (.7, .7), (.95, .14), (1, 0)), (C(62, 74, 62), C(96, 72, 84)), C(116, 108, 92), 0, 0, 0, 0, .02, 0, 11), 14, .42, .5, 0)
    O["blade"] = (*leaf(256, 1024, P_((0, .3), (.3, .6), (.7, .42), (1, 0)), (C(84, 82, 60), C(142, 118, 82)), C(150, 132, 100), 0, 0, 0, 0, .02, 0, 12), 12, .25, .5, 0)
    s1 = [leaf(110, 260, ov, (C(56, 66, 52) * k, C(82, 78, 74) * k), C(118, 100, 88), 7, .6, 0, .08, .03, .8, 20 + i) for i, k in enumerate((1, 1.12, .9))]; O["twigA"] = (*cluster(s1, 1, 8, .6, (170, 235), per=6), 9, .4, .5, 0)
    s2 = [leaf(70, 300, lance, (C(68, 56, 66) * k, C(92, 78, 86) * k), C(130, 106, 110), 0, 0, 0, 0, .03, .2, 30 + i) for i, k in enumerate((1, 1.15, .88))]; O["twigB"] = (*cluster(s2, 2, 9, .5, (190, 270), per=9, droop=.5), 9, .42, .5, 0)
    s3 = [leaf(190, 280, P_((0, .05), (.08, .55), (.3, .95), (.6, .88), (.9, .4), (1, 0)), (C(72, 48, 56) * k, C(60, 62, 56) * k), C(140, 84, 80), 6, .8, .35, .12, .04, 1, 40 + i) for i, k in enumerate((1, 1.12, .88))]; O["twigC"] = (*cluster(s3, 3, 7, .66, (220, 300), per=4, droop=.3), 10, .45, .5, 0)
    pin = [leaf(96, 320, P_((0, .5), (.1, .8), (.5, .72), (.85, .4), (1, 0)), (C(64, 74, 56) * k, C(84, 84, 66) * k), C(96, 78, 66), 15, .5, .62, 0, .02, .8, 50 + i) for i, k in enumerate((1, 1.1, .92))]; cv = Canvas(512, 1024); st = curve((256, 1022), 0, 1000, .06, 40)
    for i in range(3, 40):
        t = i / 40; L = 250 * min(1, .35 + t * 2.4) * (1 - t ** 2.2) + 12
        for sd in (-1, 1): cv.paste(pin[(i + sd) % 3], *st[i], sd * (1.35 - .55 * t) + r.normal() * .05, L * (.92 + .14 * r.random()), .85 + .25 * r.random(), 1.05)
    cv.line(st, 6, 1.5, C(74, 48, 44), C(108, 76, 62)); O["fern"] = (*cv.out(), 10, .35, .55, 0)
    cv = Canvas(512, 1024)
    for k in range(170):
        x = 256 + r.normal() * 88; L = (980 - abs(x - 256) * 2.2) * r.uniform(.35, 1); g = r.uniform(.6, 1.15); c0 = mix(C(74, 82, 62), C(104, 92, 84), r.random()) * g; c = curve((x, 4), math.pi, L, r.normal() * .10, 22, .055, r); a = np.clip(np.linspace(3.4, 1, 23), 0, 9)
        if k % 5 == 0: cv.line(c, 2.6, 1, c0, c0 * .9, .2 + .5 * r.random())
        else:
            q = Image.new("L", (1024, 2048)); d = ImageDraw.Draw(q); d.line([(p[0] * 2, p[1] * 2) for p in c], fill=255, width=4)
            for j in range(2, 22):
                for _ in range(4): i = r.random(); p = np.array(c[j]) * (1 - i) + np.array(c[min(22, j + 1)]) * i; e = r.normal() * 9; g_ = 14 + r.random() * 22; d.line([p[0] * 2, p[1] * 2, p[0] * 2 + e, p[1] * 2 + g_ * .6, p[0] * 2 + e * 1.3, p[1] * 2 + g_ * 1.5], fill=215, width=2)
            m = np.asarray(q.resize((512, 1024), Image.BOX), "f4") / 255; cv.c = cv.c * (1 - m[..., None]) + c0 * m[..., None]; cv.a = np.maximum(cv.a, m); cv.H = np.maximum(cv.H * (1 - m * .5), m * (.2 + .5 * r.random()))
    O["moss"] = (*cv.out(), 6, .12, .45, 0)
    cv = Canvas(512, 1024); lv = [leaf(150, 230, P_((0, .05), (.06, .6), (.25, .95), (.6, .62), (.9, .14), (1, 0)), (C(66, 76, 56) * k, C(84, 66, 72) * k), C(128, 104, 88), 6, .7, 0, .1, .03, .9, 60 + i) for i, k in enumerate((1, 1.14, .9))]
    for x0 in (256, 190, 330):
        c = curve((x0, 0), math.pi, 1000 if x0 == 256 else 640, r.normal() * .2, 30, .05, r); cv.line(c, 5, 2, C(72, 52, 46), C(80, 62, 52))
        for i in range(1, 30, 1 if x0 == 256 else 2): cv.paste(lv[i % 3], *c[i], math.pi + (-1 if i % 2 else 1) * r.uniform(.5, 1.15), r.uniform(105, 160) * (1 - i / 60), r.uniform(.7, 1.1), r.uniform(.7, 1))
    O["vine"] = (*cv.out(), 9, .4, .5, 0)
    for nm, leafy in (("dry", 0), ("dryleaf", 1)):
        cv = Canvas(512, 512); q = Image.new("L", (2048, 2048)); d = ImageDraw.Draw(q); tips = []
        def go(p, a, L, w, k):
            c = curve(p, a, L, r.normal() * .5, 6, .09, r)
            for i in range(6): d.line([c[i][0] * 4, c[i][1] * 4, c[i + 1][0] * 4, c[i + 1][1] * 4], fill=255, width=max(3, round(w * 4 * (1 - i * .08))))
            tips.append((c[-1], a))
            if k:
                for i in (2, 3, 4, 5, 6): go(c[i], a + (-1 if (i + k) % 2 else 1) * r.uniform(.35, .85), L * r.uniform(.5, .74), w * .6, k - 1)
        for a in (-.42, -.18, .05, .27, .5): go((256 + a * 26, 510), a, 148, 4.2, 3)
        a = np.asarray(q.resize((512, 512), Image.BOX), "f4") / 255; a = np.clip(a * 1.25, 0, 1); n = noise(512, 512, 60, 2, seed=5)[..., None]; cv.a = a; cv.c = mix(C(96, 74, 58), C(150, 126, 98), np.clip(np.linspace(1.1, 0, 512)[:, None, None] + .15 * n, 0, 1)[..., 0]) * np.ones(3); cv.H = nd.gaussian_filter(a, 1.2)
        if leafy:
            dl = [leaf(60, 110, ov, (C(110, 94, 66) * k, C(138, 100, 70) * k), C(150, 124, 92), 0, 0, 0, 0, .05, .3, 80 + i) for i, k in enumerate((1, 1.15, .85))]
            for i, (p, an) in enumerate(tips[::2]): cv.paste(dl[i % 3], *p, an + r.normal() * .7, r.uniform(26, 44), r.uniform(.75, 1.12))
        O[nm] = (*cv.out(), 5, .12, .35, 0)
    y, x = np.mgrid[:512, :512].astype("f4") / 256 - 1; R, th = np.hypot(x, y), np.arctan2(y, x); n1, n2, n3 = noise(512, 512, 90, 2, seed=91), noise(512, 512, 22, 1.7, seed=92), noise(512, 512, 5, 1.2, seed=93); lim = .80 + .07 * n1 + .045 * n2; a = sm(0, .02, lim - R); _, e, c = worley(512, 512, 700, 1, 1, .1, 94); ck = sm(2, .3, e); g = np.clip(R / np.maximum(lim, .1), 0, 1); a = a * (1 - sm(.7, 1.2, noise(512, 512, 40, 2, seed=95)) * sm(.05, .3, g) * sm(.95, .6, g))
    col = mix(C(112, 74, 50), C(134, 128, 104), sm(.25, .75, g + .08 * n2)); col = mix(col, C(166, 156, 126), sm(.86, .97, g)); col = mix(col, C(64, 48, 42), ck * .75) * (1 + .08 * n3[..., None]); d, _, q = worley(512, 512, 160, seed=96); ap = sm(8, 5, d) * (q > .5) * sm(.8, .5, g); col = mix(col, C(74, 40, 34), ap); O["lichen"] = (np.dstack([col, a]), .3 * a + .15 * (1 - ck) + .15 * ap + .03 * n3, 7, .1, .1, 0)
    y, x = np.mgrid[:512, :256].astype("f4")
    for nm, cs, sd in (("petal", (C(100, 54, 56), C(70, 40, 50)), 13), ("petalB", (C(140, 118, 98), C(98, 58, 62)), 14)):
        im, H = leaf(256, 512, P_((0, .22), (.15, .5), (.5, .92), (.75, .78), (.93, .3), (1, 0)), cs, C(70, 30, 40), 0, 0, 0, 0, .02, .4, sd, edge=cs[1] * .7); d, _, q = worley(512, 256, 90, 1, 1.6, .15, sd); sp = sm(9, 5, d) * (q > .35); im[..., :3] = mix(im[..., :3], C(52, 24, 34), sp * .75); O[nm] = (im, H + .1 * sp, 10, .45, .7, 0)
    return O
def bleed(rgb, a, n=9):
    """잎 밖으로 색을 번지게 한다(밉맵 테두리)."""
    w = (a > .5).astype("f4"); c = rgb * w[..., None]; acc, ww = c.copy(), w.copy()
    for k in range(n): s = 2 ** k * .8; gc, gw = nd.gaussian_filter(c, (s, s, 0), truncate=2), nd.gaussian_filter(w, s, truncate=2); m = (ww < .5) & (gw > 1e-3); acc[m] = gc[m] / gw[m][..., None]; ww[m] = 1
    m = ww < .5; acc[m] = rgb[a > .5].mean(0) if (a > .5).any() else 0; return np.where((a > .5)[..., None], rgb, acc)
def leaf_atlas():
    col = np.zeros((LH, LW, 4), "f4"); nor = np.zeros((LH, LW, 3), "f4"); nor[..., 2] = 1; mk = np.zeros((LH, LW, 4), "f4")
    for n, (im, H, k, sm_, tr, em) in cells().items():
        x, y, w, h = CELL[n]; S = np.s_[y:y + h, x:x + w]; a = im[..., 3].copy(); a[:3] = a[-3:] = 0; a[:, :3] = a[:, -3:] = 0
        if n in ("big", "lobe", "round", "leafD", "strap", "blade", "fern", "vine"): pass
        ao = ao_of(H, .9, False); c = bleed(np.clip(im[..., :3], 0, 1), a) * (.6 + .4 * ao[..., None]); col[S] = np.dstack([c, a]); nor[S] = normal_of(H, k, False) * 1; mk[S] = np.dstack([np.full(a.shape, tr) * (1 - .5 * np.clip(H, 0, 1)), ao, np.full(a.shape, em), np.full(a.shape, sm_)])
    return col, nor, mk
# ---------- 메시 ----------
V3 = lambda *a: np.array(a, "f8"); UP = V3(0, 0, 1)
def unit(v): v = np.asarray(v, "f8"); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def walk(p, d, L, n, r, up=0.0, wob=.12):
    """가지 길: 방향 d로 L만큼, up > 0이면 위로 휘고 < 0이면 처진다."""
    P = [np.asarray(p, "f8")]; d = unit(d)
    for _ in range(n): d = unit(d + UP * up / n + r.normal(size=3) * wob / math.sqrt(n)); P.append(P[-1] + d * L / n)
    return np.array(P)
class Mesh:
    """lod 0 = 가까이, 1 = 중간(격자는 한 칸씩 건너뛰고, 카드는 솎고 키운다). 조각은 언제나 lod 0 기준으로 부른다."""
    def __init__(s, lod=0, keep=.42, seed=0): s.lod, s.keep = lod, keep; s.D = {k: [[], [], [], [], [], 0] for k in ("bark", "earth", "leaf")}; s.r = np.random.default_rng(seed + 991); s.up = 1.5
    def add(s, mat, P, N, UV, W, F):
        d = s.D[mat]; [d[i].append(np.asarray(a, "f8")) for i, a in enumerate((P, N, UV, W))]; d[4].append(np.asarray(F) + d[5]); d[5] += len(P)
    def grid(s, P, U, V, mat, g=0., b=0., ao=1., wrap=False, seams=(), flip=False, nrm=None, dec=(1, 1)):
        """P[줄, 칸, 3]. seams = 칸 번호에서 U가 다시 시작한다(U는 [줄, 칸, 2]로 왼쪽 값, 오른쪽 값). nrm = (중심, 섞는 정도) 잎더미를 둥글게 비추는 법선."""
        nv, nu = P.shape[:2]; f = lambda a: np.broadcast_to(np.asarray(a, "f8"), (nv, nu)) if np.ndim(a) != 1 else np.broadcast_to(np.asarray(a, "f8")[:, None], (nv, nu)); g, b, ao, V = f(g), f(b), f(ao), f(V); cuts = [0, *seams, nu - 1]; U = np.asarray(U, "f8"); U = np.broadcast_to(U[None], (nv, *U.shape)) if U.shape[0] != nv or U.ndim == 1 else U
        if U.ndim == 2: U = np.stack([U, U], -1)
        if s.lod:
            row = np.unique(np.r_[np.arange(0, nv, 1 + dec[0]), nv - 1]) if nv > 3 else np.arange(nv); col = np.unique(np.concatenate([np.unique(np.r_[np.arange(a, z, 1 + dec[1]), z]) if z - a > 1 else [a, z] for a, z in zip(cuts, cuts[1:])]).astype(int)); q = np.ix_(row, col); P, U, V, g, b, ao = P[q], U[q], V[q], g[q], b[q], ao[q]; cuts = [int(np.searchsorted(col, c)) for c in cuts]; nv, nu = P.shape[:2]
        a, c1, c2, d = P[:-1, :-1], P[:-1, 1:], P[1:, :-1], P[1:, 1:]; n1, n2 = np.cross(c1 - a, d - a), np.cross(d - a, c2 - a); N = np.zeros_like(P); N[:-1, :-1] += n1 + n2; N[:-1, 1:] += n1; N[1:, 1:] += n1 + n2; N[1:, :-1] += n2
        if wrap: N[:, 0] = N[:, -1] = N[:, 0] + N[:, -1]
        for e in (0, -1):
            if np.linalg.norm(P[e] - P[e][:1], axis=-1).max() < 1e-4: N[e] = N[e].sum(0)
        N = unit(N) * (-1 if flip else 1)
        if nrm: N = unit(N * (1 - nrm[1]) + unit(P - nrm[0]) * nrm[1])
        for x0, x1 in zip(cuts, cuts[1:]):
            q = np.s_[:, x0:x1 + 1]; w = x1 - x0 + 1; u = U[q][..., 1].copy(); u[:, 0] = U[:, x0, 1]; u[:, -1] = U[:, x1, 0]; i = np.arange(nv * w).reshape(nv, w); A, B, C_, D_ = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel(); F = np.r_[np.c_[A, B, C_], np.c_[A, C_, D_]]; F = F[:, ::-1] if flip else F
            p = P[q].reshape(-1, 3); ar = np.linalg.norm(np.cross(p[F[:, 1]] - p[F[:, 0]], p[F[:, 2]] - p[F[:, 0]]), axis=1); s.add(mat, p, N[q].reshape(-1, 3), np.c_[u.ravel(), V[q].ravel()], np.c_[np.zeros(len(p)), g[q].ravel(), b[q].ravel(), ao[q].ravel()], F[ar > 1e-9])
    def tube(s, path, rad, strip, sides=8, wraps=1, vs=None, v0=0., rfn=None, th=None, g=0., b=0., ao=1., minor=False, cap=False, squash=None, twist=0., dec=(1, 1)):
        """껍질 띠를 두른 관. rfn(각도 배열, 줄 번호) = 반지름 배율, th = 고르지 않은 각도 칸, squash = (방향, 비율) 납작하게."""
        if minor and s.lod: return
        path = np.asarray(path, "f8"); n = len(path); rad = np.broadcast_to(np.asarray(rad, "f8"), (n,)); T = unit(np.gradient(path, axis=0)); a = unit(np.cross(T[0], V3(.31, .9, .17) if abs(T[0][2]) > .5 else UP)); A = []
        for t in T: a = unit(a - t * (a @ t)); A.append(a)
        A = np.array(A); B = np.cross(T, A); th = np.linspace(0, 2 * np.pi, sides + 1) if th is None else np.asarray(th); sides = len(th) - 1; m = np.ones((n, sides + 1)) if rfn is None else np.array([rfn(th, i) for i in range(n)]); m[:, -1] = m[:, 0]; ph = th[None] + twist * np.arange(n)[:, None]; q = A[:, None] * np.cos(ph)[..., None] + B[:, None] * np.sin(ph)[..., None]
        if squash is not None: k = unit(squash[0]); q = q - (q @ k)[..., None] * k * (1 - squash[1])
        P = path[:, None] + q * (m * rad[:, None])[..., None]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; mat, u0, u1 = where(strip); per = sides // wraps; j = np.arange(sides + 1); lo = np.where((j % per == 0) & (j > 0), 1., (j % per) / per); hi = (j % per) / per
        if vs is None: vs = (u1 - u0) * (2 if mat == "bark" else 1) / max(2 * np.pi * rad.max() / wraps, .02)       # 화소가 정사각이 되게
        s.grid(P, np.stack([u0 + (u1 - u0) * lo, u0 + (u1 - u0) * hi], -1)[None].repeat(n, 0), v0 + L * vs, mat, g, b, ao, True, tuple(range(per, sides, per)), dec=dec)
        if cap: c = path[-1] + T[-1] * rad[-1] * .3; s.grid(np.stack([P[-1], np.repeat(c[None], sides + 1, 0)]), np.linspace(u0, u1, sides + 1), v0 + L[-1] * vs + np.array([0, .03]), mat, g if np.ndim(g) == 0 else g[-1], b, ao if np.ndim(ao) == 0 else ao[-1], True, dec=(0, 1))
    def blade(s, cell, base, d, face, L, W, droop=.6, fold=.12, nv=5, nu=2, g=1., g0=0., b=None, ao=(.6, 1), roll=0., curl=0., nrm=None, wave=0., keep=False, tv=None):
        """휜 잎 한 장. d = 뻗는 방향, face = 윗면이 보는 쪽, droop = 끝까지 아래로 휘는 각(라디안), fold = 가운데가 접힌 정도."""
        k = 1.
        if s.lod and keep:
            if s.r.random() > s.keep: return
            k = min(1.5, s.keep ** -.5)
        tv = tv or ((1, 0) if cell in ("moss", "vine") else (0, 1)); d = unit(d); f = unit(np.asarray(face, "f8") - d * (np.asarray(face, "f8") @ d)); sd = np.cross(d, f)
        if roll: f, sd = f * math.cos(roll) + sd * math.sin(roll), sd * math.cos(roll) - f * math.sin(roll)
        L, W = L * (k if W > L * .3 else k ** .25), W * k; t = np.linspace(0, 1, nv + 1); an = droop * t ** 1.3; st = np.cos(an)[:, None] * d - np.sin(an)[:, None] * f; nn = np.sin(an)[:, None] * d + np.cos(an)[:, None] * f; c = np.asarray(base, "f8") + np.r_[np.zeros((1, 3)), np.cumsum((st[1:] + st[:-1]) / 2 * L / nv, 0)]; u = np.linspace(-1, 1, nu + 1)
        P = c[:, None] + sd * (u[None, :, None] * W / 2) + nn[:, None] * ((np.abs(u)[None] * fold * W + curl * (u ** 2)[None] * W + wave * W * np.sin(t * 9 + base[0] * 7)[:, None] * np.abs(u)[None] * np.sign(u)[None])[..., None])
        x, y, w, h = CELL[cell]; tt = tv[0] + (tv[1] - tv[0]) * t; s.grid(P, (x + w * (u + 1) / 2) / LW, 1 - (y + h * (1 - tt)) / LH, "leaf", (g0 + (g - g0) * t), s.r.random() if b is None else b, np.interp(t, [0, 1], ao), nrm=nrm, flip=True)
    def disc(s, c, R, strip, prof, arc=(0, 2 * np.pi), n=24, tilt=(0, 0, 1), fwd=(1, 0, 0), rim=None, vr=(.02, .232), wraps=2, flip=False, g=0., b=0., ao=1., dec=(1, 1)):
        """갓·꽃받침·분화구처럼 가운데에서 퍼지는 면. prof = [(반지름 비율, 높이 비율)…], rim(각) = 가장자리 물결 배율(가장자리로 갈수록 세다)."""
        th = np.linspace(*arc, n + 1); z = unit(tilt); x = unit(np.asarray(fwd, "f8") - z * (np.asarray(fwd, "f8") @ z)); y = np.cross(z, x); pr = np.array(prof, "f8"); w = np.ones(n + 1) if rim is None else rim(th); full = abs(arc[1] - arc[0] - 2 * np.pi) < 1e-6
        if full: w = w.copy(); w[-1] = w[0]
        rr = pr[:, :1] * (1 + (w[None] - 1) * np.clip(pr[:, :1] / pr[:, 0].max(), 0, 1) ** 1.5); P = np.asarray(c, "f8") + R * (rr[..., None] * (np.cos(th)[None, :, None] * x + np.sin(th)[None, :, None] * y) + (pr[:, 1:2] + (w[None] - 1) * .35 * np.clip(pr[:, :1], 0, 1) ** 2)[..., None] * z)
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]; mat, u0, u1 = where(strip); per = n // wraps; j = np.arange(n + 1); lo = np.where((j % per == 0) & (j > 0), 1., (j % per) / per); hi = (j % per) / per; s.grid(P, np.stack([u0 + (u1 - u0) * lo, u0 + (u1 - u0) * hi], -1)[None].repeat(len(pr), 0), vr[0] + (vr[1] - vr[0]) * l / l[-1], mat, g, b, ao, full, tuple(range(per, n, per)), flip=not flip, dec=dec)
    def crystal(s, p, d, L, r, n=6, tip=.25, strip="salt", roll=0., ao=(.55, 1), sq=1.):
        """면이 각진 결정 기둥."""
        d = unit(d); a = unit(np.cross(d, V3(.3, .8, .1))); b_ = np.cross(d, a); th = np.arange(n + 1) / n * 2 * np.pi + roll; R = lambda k, h: np.asarray(p) + d * h + (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b_ * sq) * k; mat, u0, u1 = where(strip); v0 = s.r.random(); o = s.r.random() * .3; lod, s.lod = s.lod, 0; tl = tip * L; ap = np.asarray(p) + d * L + (a * .3 + b_ * .2) * r
        for i in range(n):
            u = u0 + (u1 - u0) * (o + np.array([0, .5])); s.grid(np.stack([R(r * 1.04, 0)[i:i + 2], R(r, L - tl)[i:i + 2]]), u, v0 + np.array([0, L * .35]), mat, 0, 0, np.array(ao)); s.grid(np.stack([R(r, L - tl)[i:i + 2], np.stack([ap + (R(r * .25, L)[i] - np.asarray(p) - d * L), ap + (R(r * .25, L)[i + 1] - np.asarray(p) - d * L)])]), u + .1 * (u1 - u0), v0 + L * .35 + np.array([0, .15]), mat, 0, 0, ao[1])
        q = ap + R(r * .25, L)[:-1] - np.asarray(p) - d * L; s.add(mat, q, np.repeat(d[None], n, 0), np.c_[u0 + (u1 - u0) * (.5 + .1 * np.cos(th[:-1])), v0 + .05 * np.sin(th[:-1])], np.tile([0, 0, 0, 1.], (n, 1)), [[0, i, i + 1] for i in range(1, n - 1)]); s.lod = lod
    def surface(s, fn, lo, hi, n, strip, size, ao=None):
        """음함수 fn(P) < 0 덩어리의 겉면(면 그물). 텍스처는 여섯 방향에서 비춘다. size = 띠 한 폭이 덮는 미터."""
        if s.lod: n = int(n * .56)
        lo, hi = V3(*lo), V3(*hi); h = (hi - lo).max() / n; ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]; G = np.stack(np.meshgrid(*ax, indexing="ij"), -1); f = fn(G.reshape(-1, 3)).reshape(G.shape[:3]); S = f < 0; sh = np.array(S.shape) - 1; acc = np.zeros((*sh, 3)); cnt = np.zeros(sh)
        off = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]); sl = lambda o: tuple(slice(o[i], o[i] + sh[i]) for i in range(3))
        for a in range(8):
            for b in range(a + 1, 8):
                if abs(off[a] - off[b]).sum() != 1: continue
                fa, fb = f[sl(off[a])], f[sl(off[b])]; m = (fa < 0) != (fb < 0); t = np.where(m, fa / np.where(m, fa - fb, 1), 0); acc += m[..., None] * (off[a] + t[..., None] * (off[b] - off[a])); cnt += m
        on = cnt > 0; idx = -np.ones(sh, int); idx[on] = np.arange(on.sum()); P = lo + (np.argwhere(on) + acc[on] / cnt[on][:, None]) * h; Q = []
        for a in range(3):
            b, c = (a + 1) % 3, (a + 2) % 3; s0 = [slice(1, sh[i]) for i in range(3)]; s0[a] = slice(0, sh[a]); s1 = list(s0); s1[a] = slice(1, sh[a] + 1); A, B = S[tuple(s0)], S[tuple(s1)]; e = np.argwhere(A != B); st = A[A != B]; e = e + [0 if i == a else 1 for i in range(3)]; eb, ec = np.eye(3, dtype=int)[b], np.eye(3, dtype=int)[c]; q = np.stack([idx[tuple((e - k).T)] for k in (eb + ec, ec, 0 * eb, eb)], 1); q[~st] = q[~st][:, ::-1]; Q.append(q)
        Q = np.concatenate(Q); Q = Q[(Q >= 0).all(1)]; e = h * .5; N = unit(np.stack([fn(P + np.eye(3)[i] * e) - fn(P - np.eye(3)[i] * e) for i in range(3)], -1)); fnm = unit(np.cross(P[Q[:, 1]] - P[Q[:, 0]], P[Q[:, 2]] - P[Q[:, 0]])); T = np.r_[Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]; k3 = np.abs(fnm).argmax(1); k3 = np.r_[k3, k3]; mat, u0, u1 = where(strip); c0 = (lo + hi) / 2
        for a in range(3):
            t = T[k3 == a]; iu, inv = np.unique(t, return_inverse=True); p = P[iu]; u, v = ((1, 2), (2, 0), (1, 0))[a]; U = np.clip(.5 + (p[:, u] - c0[u]) / size, .01, .99); s.add(mat, p, N[iu], np.c_[u0 + (u1 - u0) * U, p[:, v] / size * (u1 - u0) * (2 if mat == "bark" else 1)], np.c_[np.zeros((len(p), 3)), np.ones(len(p)) if ao is None else ao(p)], inv.reshape(-1, 3))
    def done(s, H, flex, hang=False, aofn=None, power=1.6, grow=None):
        """이어 붙이고 줄기 휨(R)을 채운다. H = 높이, flex = 끝에서의 휨 0..1."""
        out = {}
        for k, d in s.D.items():
            if not d[5]: continue
            P, N, UV, W = (np.concatenate(d[i]) for i in range(4)); F = np.concatenate(d[4]); W[:, 0] = flex * np.clip((-P[:, 2] if hang else P[:, 2]) / H, 0, 1.2) ** power; W[:, 3] *= 1 if aofn is None else aofn(P); out[k] = dict(P=P, N=N, UV=UV, W=np.clip(W, 0, 1), F=F)
        return out
def where(strip):
    if strip in BARK: i = BARK.index(strip); return "bark", (i * SW + GUT) / 4096, ((i + 1) * SW - GUT) / 4096
    i = EARTH.index(strip); return "earth", (i * SW + GUT) / 2048, ((i + 1) * SW - GUT) / 2048
def tris(m): return sum(len(d["F"]) for d in m.values())

# ---------- 점으로 찍는 그림(Blender 없이 그림판과 미리보기) ----------
class Tex:
    def __init__(s, d):
        s.T = {}
        for k in ("bark", "earth", "leaf"):
            c = Image.open(f"{d}/flora_{k}_color." + ("png" if k == "leaf" else "jpg")).convert("RGBA"); s.T[k] = np.asarray(c.resize((c.width // 2, c.height // 2), Image.BOX), "f4") / 255
    def at(s, k, uv): t = s.T[k]; h, w = t.shape[:2]; return t[((1 - uv[:, 1]) % 1 * h).astype(int) % h, np.clip(uv[:, 0] * w, 0, w - 1).astype(int)]
def scatter(m, tex, density, r):
    """겉면에 점을 고르게 뿌린다: (자리, 법선, 색×가림)."""
    O = []
    for k, d in m.items():
        P, F = d["P"], d["F"]; a = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2; n = r.poisson(a * density); i = np.repeat(np.arange(len(F)), n); q = r.random((len(i), 2)); q = np.where(q.sum(1, keepdims=True) > 1, 1 - q, q); w = np.c_[1 - q.sum(1), q]; G = lambda x: (x[F[i]] * w[..., None]).sum(1); c = tex.at(k, G(d["UV"])); ok = c[:, 3] > .5; O.append((G(P)[ok], unit(G(d["N"]))[ok], c[ok, :3] * G(d["W"])[ok, 3:4] ** .8))
    return [np.concatenate(x) for x in zip(*O)]
def splat(x, y, z, c, w, h, fill=1):
    """z가 큰 점이 앞. (RGB, 덮음, z)"""
    ok = (x >= 0) & (x < w) & (y >= 0) & (y < h); i = (y[ok].astype(int) * w + x[ok].astype(int)); o = np.argsort(z[ok], kind="stable"); im = np.zeros((h * w, 3), "f4"); zz = np.full(h * w, -1e9); im[i[o]] = c[ok][o]; zz[i[o]] = z[ok][o]; return im.reshape(h, w, 3), (zz > -1e8).reshape(h, w), zz.reshape(h, w)
def view(m, tex, az, el, w, h, box, ss=2, lit=True, seed=0, cap=1.4e7, chunk=5e5):
    """평행 투영 한 장. box = (가로 중심, 세로 중심, 화면 높이 m). 점을 chunk개씩 나눠 찍어 메모리를 작게 쓴다."""
    r = np.random.default_rng(seed); W, H_ = w * ss, h * ss; k = H_ / box[2]; V = np.concatenate([d["P"] for d in m.values()]); area = sum(np.linalg.norm(np.cross(d["P"][d["F"][:, 1]] - d["P"][d["F"][:, 0]], d["P"][d["F"][:, 2]] - d["P"][d["F"][:, 0]]), axis=1).sum() / 2 for d in m.values()); rho = min(3.2 * k * k, cap / max(area, 1e-6)); K = max(1, math.ceil(rho * area / chunk)); ca, sa, ce, se = math.cos(az), math.sin(az), math.cos(el), math.sin(el); X = V3(ca, sa, 0); F = V3(-sa * ce, ca * ce, -se); Y = np.cross(X, F); im = np.zeros((H_, W, 3), "f4"); a = np.zeros((H_, W), bool); Z = np.full((H_, W), -1e9)
    if lit:
        L = unit(V3(-.5, -.65, .95)); L = X * L[0] + V3(-sa, ca, 0) * L[1] + UP * L[2]; A = unit(np.cross(L, V3(.2, .3, .1))); B = np.cross(L, A); s_ = 190 / box[2]; lo = np.array([(V @ A).min(), (V @ B).min()]); n = ((np.array([(V @ A).max(), (V @ B).max()]) - lo) * s_).astype(int) + 2; S = np.full(n, -1e9); ij = lambda P: tuple(np.clip(((P @ q - o) * s_).astype(int), 0, c - 1) for q, o, c in zip((A, B), lo, n)); P, _, _ = scatter(m, tex, rho / K, r); np.maximum.at(S, ij(P), P @ L)
    for _ in range(K):
        P, N, c = scatter(m, tex, rho / K, r)
        if lit: sh = sm(.05 * box[2], .015 * box[2], S[ij(P)] - P @ L); nl = np.abs(N @ L) * .75 + .25; c = c ** 2.2 * ((.34 + .16 * N[:, 2:3]) * V3(.85, .95, 1.1) + (nl * sh)[:, None] * V3(1.5, 1.38, 1.2)); c = np.clip(c * 1.9, 0, 1) ** (1 / 2.2)
        i1, a1, z1 = splat((P @ X - box[0]) * k + W / 2, H_ / 2 - (P @ Y - box[1]) * k, -(P @ F), c.astype("f4"), W, H_); q = z1 > Z; im[q] = i1[q]; Z[q] = z1[q]; a |= a1
    q = nd.uniform_filter(a.astype("f4"), 3); f = (q > .4) & ~a; g = nd.uniform_filter(im, (3, 3, 0)); im = np.where(f[..., None], g / np.maximum(q, .01)[..., None], im); a = a | f; im = im * a[..., None]; R = lambda t: t.reshape(h, ss, w, ss, -1).mean((1, 3)); al = R(a.astype("f4")); return np.dstack([R(im) / np.maximum(al, 1e-3), al])
def u8(a): return (np.clip(a, 0, 1) * 255 + .5).astype("u1")
def save_set(out, name, col, nor, mk, half=True):
    os.makedirs(out, exist_ok=True); im = Image.fromarray(u8(col)); im.save(f"{out}/{name}_color.png" if col.shape[-1] == 4 else f"{out}/{name}_color.jpg", **({} if col.shape[-1] == 4 else dict(quality=92, subsampling=0)))
    Image.fromarray(u8(nor * .5 + .5)).save(f"{out}/{name}_normal.jpg", quality=86); q = Image.fromarray(u8(mk)); q = q.resize((q.width // 2, q.height // 2), Image.BOX) if half else q; q.save(f"{out}/{name}_mask.png")
if __name__ == "__main__":
    import sys, time; o = sys.argv[1]; t = time.time()
    if "bark" in sys.argv: save_set(o, "flora_bark", *strips(BARK)); print("bark", time.time() - t)
    if "earth" in sys.argv: save_set(o, "flora_earth", *strips(EARTH)); print("earth", time.time() - t)
    if "leaf" in sys.argv: save_set(o, "flora_leaf", *leaf_atlas()); print("leaf", time.time() - t)
