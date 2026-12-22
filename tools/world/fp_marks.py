"""투구 유리 위의 그림 4장(visor_marks): 입김, 빗방울, 먼지와 모래, 금 3단계. 1024×1024 PNG, 알파 있음. 크레딧을 쓰지 않는다.
사용: python fp_marks.py 출력폴더
유리 UV(fp_visor.py)는 화면 좌표 u ±1.4, v ±.7875를 0~1로 편 것이라, 16:9로 그린 뒤 정사각형으로 눌러 저장한다(유리에 입히면 원이 다시 둥글다).
채널: breath, dust = 색 RGB + 진하기 A.   rain = RG 기울기(0.5가 평평, 굴절용) B 물 두께 A 덮임.   crack = R 1단계 G 2단계 B 3단계(앞 단계를 포함) A = 3단계 덮임."""
import sys, os, math, json
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter as G, zoom
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); W, H = 1820, 1024; rng = np.random.default_rng(11)
x, y = np.meshgrid(np.linspace(-1.4, 1.4, W, dtype=np.float32), np.linspace(.7875, -.7875, H, dtype=np.float32)); sm = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
def fbm(cell, oct_=5, gain=.55):
    o, a, t = np.zeros((H, W), np.float32), 1.0, 0
    for k in range(oct_):
        c = max(2, cell / 2 ** k); g = rng.random((int(H / c) + 4, int(W / c) + 4), dtype=np.float32); z = zoom(g, (H / (g.shape[0] - 3), W / (g.shape[1] - 3)), order=3 if c > 6 else 1)[:H, :W]; o += a * z; t += a; a *= gain
    return o / t
def save(n, *ch):
    im = Image.fromarray((np.clip(np.stack(ch, -1), 0, 1) * 255 + .5).astype(np.uint8), "RGBA"); r = [c.resize((1024, 1024), Image.LANCZOS) for c in im.split()]; Image.merge("RGBA", r).save(f"{OUT}/mark_{n}.png", optimize=True); print(n, "덮은 넓이", round(float((ch[3] > .1).mean()), 3), "가운데", round(float(ch[3][abs(y) < .2][:].mean()), 3))

# ---------- 입김: 입 앞(아래 가운데)에서 번져 오르고, 가장자리가 결로 알갱이로 부서진다 ----------
n1, n2, n3 = fbm(260), fbm(60, 4), fbm(5, 2); d = np.hypot(x / 1.05, (y + .80) / .82) + (n1 - .5) * .40 + (n2 - .5) * .10; den = 1 - sm(.10, 1.12, d); grain = np.clip((n3 - .5) * 2.0 + .5, 0, 1)
fog = den * (.55 + .45 * den) * (.80 + .20 * n2) ; fog *= 1 - (1 - sm(.10, .60, den)) * (1 - grain) * .7
beads = np.zeros((H, W), np.float32); im = Image.new("L", (W, H)); dr = ImageDraw.Draw(im)
for _ in range(5200):
    a, b = rng.integers(W), rng.integers(H)
    if rng.random() < den[b, a] * 1.3 * (1 - den[b, a] * .6): r = .7 + rng.pareto(3.2) * 1.1; r = min(r, 4.5); dr.ellipse((a - r, b - r, a + r, b + r), fill=int(120 + 120 * rng.random()))
beads = G(np.asarray(im, np.float32) / 255, .6); runs = Image.new("L", (W, H)); dr = ImageDraw.Draw(runs)
for _ in range(9):                                                                                      # 맺혀 흘러내린 자국은 맑게 뚫린다
    a, b = W * (.5 + rng.normal() * .17), H * (.62 + .16 * rng.random()); w = 2 + 2.5 * rng.random()
    while b < H: q = b + 7; a2 = a + rng.normal() * 1.1; dr.line((a, b, a2, q), fill=235, width=int(w)); a, b = a2, q
fog *= 1 - G(np.asarray(runs, np.float32) / 255, 1.1) * .8; al = np.clip(fog * .86 + beads * .22 * (den > .02), 0, .92); c = .86 + .10 * n2 + beads * .1; save("breath", c * .97, c * .99, c, al)

# ---------- 빗방울: 높이에서 기울기를 구한다 ----------
hgt = np.zeros((H, W), np.float32); occ = np.zeros((H, W), bool)
def drop(cx, cy, r, sx=1.0, sy=1.0, tail=0.0, k=1.0):
    R = int(r * max(sx, sy) * (1.4 + tail)) + 3; x0, x1, y0, y1 = max(0, int(cx) - R), min(W, int(cx) + R), max(0, int(cy) - R), min(H, int(cy) + R)
    if x1 <= x0 or y1 <= y0: return
    X, Y = np.meshgrid(np.arange(x0, x1) - cx, np.arange(y0, y1) - cy); a = np.arctan2(Y, X); ph = rng.random(3) * 6.3; wob = 1 + .09 * np.sin(2 * a + ph[0]) + .06 * np.sin(3 * a + ph[1]) + .035 * np.sin(5 * a + ph[2]); Yq = np.where(Y < 0, Y / (1 + tail), Y); q = np.hypot(X / sx * (1 + .35 * tail * np.clip(-Y / r, 0, 1.6)), Yq / sy) / (r * wob); h = np.sqrt(np.clip(1 - q * q, 0, 1)) * r * k; v = hgt[y0:y1, x0:x1]; np.maximum(v, h, out=v); occ[y0:y1, x0:x1] |= q < 1.25
def path(a, b, n, w0):
    """흘러내린 물길과 그 끝의 큰 방울, 길 위에 남은 잔방울."""
    for k in range(n):
        if rng.random() < .8: drop(a + rng.normal() * w0 * .3, b, w0 * (.35 + .5 * rng.random()), 1, 1.6, 0, .7)
        a += rng.normal() * 1.9 + math.sin(k * .23) * .8; b += w0 * 1.3
        if b > H + 20: return
    drop(a, b, w0 * 1.9, .92, 1.1, .55)
for _ in range(17): path(rng.random() * W, rng.random() * H * .8 - 60, int(12 + rng.random() * 42), 4.5 + 3.5 * rng.random())
for r0, cnt in ((17, 22), (10, 110), (6, 420), (3.2, 1500), (1.7, 3600)):
    for _ in range(cnt):
        cx, cy = rng.random() * W, rng.random() * H; r = r0 * (.7 + .6 * rng.random())
        if not occ[min(H - 1, int(cy)), min(W - 1, int(cx))]: drop(cx, cy, r, 1, 1 + .18 * rng.random() * (r > 5), .25 * (r > 9))
h = G(hgt, .8); gy, gx = np.gradient(h); mask = np.clip(h / 1.1, 0, 1); save("rain", .5 + np.clip(gx, -1.6, 1.6) / 3.2, .5 - np.clip(gy, -1.6, 1.6) / 3.2, np.clip(h / 18, 0, 1) ** .7, mask)

# ---------- 먼지와 모래: 가장자리에 쌓이고, 장갑으로 닦은 자국이 남는다 ----------
edge = sm(.50, 1.15, np.maximum(abs(x) / 1.4 * 1.05, abs(y) / .7875 * 1.05) + (fbm(180) - .5) * .7); low = sm(.15, -.75, y) * .35; film = np.clip(edge * .62 + low * fbm(120) + .07 * fbm(300), 0, 1) * (.55 + .75 * fbm(22, 4)) * (.7 + .6 * fbm(3, 2))
r_ = np.hypot(x + .55, (y + 1.75)); ang = np.arctan2(y + 1.75, x + .55); band = np.exp(-((r_ - 1.78 - .05 * np.sin(ang * 3)) / .20) ** 4); st = fbm(3, 1); st = G(np.repeat(rng.random((1, 900), dtype=np.float32), 2, 0), (0, 1.2)); stripes = np.interp(r_.ravel(), np.linspace(1.4, 2.2, 900), st[0]).reshape(H, W); swipe = band * sm(.2, .5, ang) * sm(2.75, 2.35, ang); film = film * (1 - swipe * .86) + swipe * np.clip(stripes - .52, 0, 1) * 1.1 * .5
im = Image.new("L", (W * 2, H * 2)); dr = ImageDraw.Draw(im); clump = fbm(140, 4)
for _ in range(26000):
    a, b = rng.integers(W), rng.integers(H); p = .10 + 1.1 * edge[b, a] + .8 * max(0, clump[b, a] - .55) * 3
    if swipe[b, a] > .4: p *= .15
    if rng.random() > p: continue
    r = min(.8 + rng.pareto(2.6) * 1.2, 9); n = 7; t0 = rng.random() * 6.3; dr.polygon([(a * 2 + r * math.cos(t0 + k * 6.283 / n) * (.6 + .6 * rng.random()), b * 2 + r * math.sin(t0 + k * 6.283 / n) * (.6 + .6 * rng.random())) for k in range(n)], fill=int(130 + 125 * rng.random()))
sand = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255; al = np.clip(film * .85 + sand * .95, 0, 1); t = .72 + .5 * (fbm(40, 4) - .5) + .30 * (fbm(2, 1) - .5); t = t * (1 - sand * .25) + sand * .10; save("dust", t * .86, t * .68, t * .49, al)

# ---------- 금: 맞은 자리에서 뻗는 갈래와 고리. 화면 가운데는 피한다 ----------
S = 2; L = [Image.new("L", (W * S, H * S)) for _ in range(3)]; D = [ImageDraw.Draw(i) for i in L]; px = lambda u, v: ((u / 1.4 + 1) / 2 * W * S, (1 - v / .7875) / 2 * H * S)
def line(st, P, w0, w1, val=255):
    n = len(P)
    for k in range(n - 1):
        w = max(1, round(w0 + (w1 - w0) * k / n + rng.normal() * .4)); q = int(val * (1 - .45 * k / n) * (.75 + .25 * rng.random()))
        for s in range(st, 3): D[s].line((*px(*P[k]), *px(*P[k + 1])), fill=q, width=w)
def star(u, v, st, n, reach, w, rings, avoid=True, chip=.022):
    A = np.sort((np.arange(n) + rng.random(n) * .75) / n * 2 * math.pi); rays = []
    for a in A:
        l = reach * (.45 + .75 * rng.random()); toward = math.cos(a - math.atan2(-v, -u))
        if avoid and toward > .55: l *= .42
        P = [(u, v)]; b = a; m = max(5, int(l / .022))
        for k in range(m):
            b += rng.normal() * .085; b += (a - b) * .12
            if rng.random() < .05: b += rng.choice((-1, 1)) * .38
            P.append((P[-1][0] + .022 * math.cos(b), P[-1][1] + .022 * math.sin(b)))
            if k > 3 and rng.random() < .10 * (st > 0 or reach > .2):
                c = b + rng.choice((-1, 1)) * (.45 + .5 * rng.random()); Q = [P[-1]]; [Q.append((Q[-1][0] + .018 * math.cos(c + rng.normal() * .15), Q[-1][1] + .018 * math.sin(c + rng.normal() * .15))) for _ in range(int(4 + (m - k) * .5 * rng.random()))]; line(st, Q, w * .6, 1, 190)
        line(st, P, w, 1); rays.append(P)
    for r in rings:                                                                                    # 고리는 갈래와 갈래 사이를 끊어 가며 잇는다
        for a, b in zip(rays, rays[1:] + rays[:1]):
            k = int(r / .022)
            if k < len(a) and k < len(b) and rng.random() < .68:
                p, q = np.array(a[k]), np.array(b[k])
                if np.linalg.norm(p - q) < r * 1.7: m = (p + q) / 2; o = m - (u, v); m = m + o * (.10 + .15 * rng.random()); line(st, [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * m + t * t * q) for t in np.linspace(0, 1, 9)], w * .6, w * .5, 200)
    for _ in range(int(26 * chip / .022)):                                                               # 으스러진 자리의 조각 면
        a, r = rng.random() * 6.283, chip * rng.random() ** .6; c = (u + r * math.cos(a), v + r * math.sin(a)); s = chip * (.12 + .3 * rng.random()); t0 = rng.random() * 6.3; T = [px(c[0] + s * math.cos(t0 + k * 2.1 + rng.random() * .6), c[1] + s * math.sin(t0 + k * 2.1 + rng.random() * .6)) for k in range(3)]
        for i in range(st, 3): D[i].polygon(T, fill=int(70 + 160 * rng.random()))
star(.80, .34, 0, 9, .15, 4, (.044,)); star(.80, .34, 1, 13, .50, 5, (.066, .154, .286), chip=.032); star(.80, .34, 2, 12, 1.05, 6, (.22, .40, .66), chip=.045); star(-.92, -.30, 2, 13, .62, 6, (.066, .176, .33), chip=.04)
R = [np.asarray(i.resize((W, H), Image.LANCZOS), np.float32) / 255 for i in L]; R = [np.clip(r + G(r, 2.2) * .35, 0, 1) for r in R]; save("crack", *R, R[2])
json.dump(dict(uv="유리 UV 0~1 = 화면 좌표 u ±1.4, v ±.7875 (fp_visor.py의 Glass). 색 공간: breath·dust = sRGB, rain·crack = 선형(Non-Color)", breath="RGB 색, A 진하기", rain="RG 기울기(.5 평평, G는 위가 +), B 두께, A 덮임", dust="RGB 색, A 진하기", crack="R 1단계, G 2단계, B 3단계(앞 단계 포함), A = 3단계"), open(f"{OUT}/visor_marks.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# 확인 그림: 풍경 위에 16:9로
bg = np.stack([np.where(y > .02, a + .1 * y, b + .15 * y + .05 * (fbm(50) - .5)) for a, b in ((.62, .42), (.66, .33), (.70, .25))], -1); sh = []
for n in ("breath", "rain", "dust"):
    m = np.asarray(Image.open(f"{OUT}/mark_{n}.png").resize((W, H)), np.float32) / 255
    if n == "rain": dx, dy = ((m[..., 0] - .5) * 260 * m[..., 3]).astype(int), ((m[..., 1] - .5) * 260 * m[..., 3]).astype(int); I, J = np.mgrid[0:H, 0:W]; o = bg[np.clip(I - dy, 0, H - 1), np.clip(J + dx, 0, W - 1)] + np.clip((m[..., 0] - .5) * -.5 + (m[..., 1] - .5) * .9, -.25, .5)[..., None] * m[..., 3:]
    else: o = bg * (1 - m[..., 3:]) + m[..., :3] * m[..., 3:]
    sh.append(o)
m = np.asarray(Image.open(f"{OUT}/mark_crack.png").resize((W, H)), np.float32) / 255; sh += [bg * (1 - m[..., k:k + 1] * .55) + m[..., k:k + 1] * .75 for k in range(3)]
sheet = np.vstack([np.hstack(sh[:3]), np.hstack(sh[3:])]); Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8)).resize((2000, 750), Image.LANCZOS).save(f"{OUT}/marks_sheet.jpg", quality=90)
