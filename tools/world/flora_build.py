"""외계 행성 식물과 자연물 42종. 모양과 그림은 flora_kit.py(Blender 없이), Blender는 FBX와 확인 그림에만 쓴다(flora_blender.py).
1) python flora_kit.py 폴더/_atlas bark earth leaf     텍스처 아틀라스
2) python flora_build.py 폴더 mesh [이름…]             모양 LOD 0·1을 만들고 {폴더}/<이름>/mesh.npz와 점 그림(preview.jpg)을 쓴다
3) python flora_build.py 폴더 far                      멀리 보는 그림판(LOD2)과 far 아틀라스
4) blender -b --python flora_blender.py -- 폴더 fbx sheet scene     <이름>.fbx(물체 <이름>_LOD0..2, 재질 flora_bark|earth|leaf|far), 그림 모음, 정글 장면
5) python flora_build.py 폴더 unity                    game/Assets/World/Props/gear/flora/ 로 복사하고 flora.json을 쓴다
좌표: Blender 위 +Z, 벽에 붙는 것(wall)은 벽이 y = 0, 앞이 -Y. 매달리는 것(hang)은 원점이 위."""
import sys, os, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from flora_kit import *
PLANTS = {}
def plant(**k):
    def d(f): PLANTS[f.__name__] = (f, k); return f
    return d
TAU = 2 * math.pi

# ---------- 여러 식물이 나눠 쓰는 조각 ----------
def ring_dir(a, el=0.): return V3(math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
def leaves(m, r, cell, p, d, size, k=3, ctr=None, spread=.7, asp=1., mix_=.65, droop=.35, up=.3, nv=2, ao=(.7, 1)):
    """가지 끝에 잎 카드 k장. ctr = 잎더미 가운데(둥근 법선)."""
    for _ in range(k):
        q = unit(unit(d) + r.normal(size=3) * spread * .6 + UP * up * .3); s = size * r.uniform(.75, 1.2)
        m.blade(cell, np.asarray(p) - q * s * .18, q, UP * .8 + r.normal(size=3) * .75, s, s * asp, droop + r.normal() * .2, .08, nv, 1, g=.8, g0=.15, ao=ao, nrm=None if ctr is None else (ctr, mix_), keep=True)
def branch(m, r, p, d, L, rad, strip, depth, kids=3, up=.35, wob=.25, tips=None, fork=.75, shrink=.62, sides=8, n=7, minor=0, vs=None, g=0.):
    """갈라지는 가지. tips에 (끝, 방향, 길)을 모은다. minor = 이 깊이보다 얕은 잔가지는 LOD1에서 뺀다."""
    P = walk(p, d, L, n, r, up, wob); R = rad * np.linspace(1, .5 if depth else .18, n + 1)
    m.tube(P, R, strip, max(3, sides), 1, vs, r.random(), g=np.linspace(g, g + .1, n + 1), b=.1, minor=depth < minor); e = unit(P[-1] - P[-2])
    if not depth:
        if tips is not None: tips.append((P[-1], e, P))
        return
    for k in range(kids):
        i = n if k == 0 else int(n * r.uniform(.45, .92)); t = unit(P[min(i, n)] - P[min(i, n) - 1]); sd = unit(np.cross(t, r.normal(size=3))); q = unit(t + sd * (fork * (.45 if k == 0 else 1) * r.uniform(.75, 1.25)))
        branch(m, r, P[i], q, L * shrink * r.uniform(.8, 1.2), R[i] * (.86 if k == 0 else .62), strip, depth - 1, kids, up, wob, tips, fork, shrink, max(3, sides - 2), max(3, n - 1), minor, vs, g + .1)
def crown_ao(ctr, R, lo=.45): return lambda P: lo + (1 - lo) * np.clip(np.linalg.norm((P - ctr) / R, axis=1), 0, 1) ** 1.5
def spots(r, n, R, gap):
    """겹치지 않게 흩은 자리."""
    out = []
    for _ in range(n * 40):
        p = r.uniform(-R, R, 2)
        if np.hypot(*p) < R and all(np.hypot(*(p - q)) > gap for q in out): out.append(p)
        if len(out) == n: break
    return np.array(out)
def bracket(m, r, c, R, fwd, n=16, thick=.22, tilt=.12):
    """선반 버섯 하나: 위는 띠무늬 갓, 아래는 주름."""
    fwd = unit(fwd); z = unit(UP - fwd * tilt); a0 = r.random() * 9; rim = lambda t: 1 + .09 * np.sin(t * 5 + a0) + .06 * np.sin(t * 9 + a0 * 2); arc = (-math.pi / 2 - .15, math.pi / 2 + .15)
    m.disc(c, R, "cap", [(0, thick * .75), (.35, thick * .72), (.7, thick * .45), (.93, thick * .16), (1, .0)], arc, n, z, fwd, rim, wraps=2)
    m.disc(c, R, "gill", [(0, -thick * 1.1), (.5, -thick * .55), (1, 0)], arc, n, z, fwd, rim, (0, .4), 2, True, ao=np.array([.45, .7, .95]))
def seam_u(strip, n, wraps):
    """칸 n개를 wraps번 되풀이할 때의 U(칸마다 왼쪽 값, 오른쪽 값)와 이음 칸."""
    _, u0, u1 = where(strip); per = n // wraps; j = np.arange(n + 1); return np.stack([u0 + (u1 - u0) * np.where((j % per == 0) & (j > 0), 1, j % per / per), u0 + (u1 - u0) * (j % per / per)], -1), tuple(range(per, n, per))

# ---------- 정글: 큰 나무 ----------
@plant(ko="판근 거목", biome="jungle", H=27, spacing=15, slope=22, scale=(.8, 1.25), weight=.35, far=512, view=2, collider=(1.3, 14))
def tree_buttress(m, r):
    N = 7; z = np.array([-.8, 0, .35, .8, 1.4, 2.2, 3.2, 4.6, 6.5, 9, 12, 15, 18, 20.5]); P = np.c_[.35 * np.sin(z * .16), .3 * np.sin(z * .11 + 1), z]; R = 1.02 * (1 - z.clip(0) / 20.5 * .52)
    ang = np.arange(N) / N * TAU + r.normal(size=N) * .13; am = r.uniform(.65, 1.25, N); tw = r.normal(size=N) * .05; off = np.array([-.5, -.27, -.09, 0, .09, .27]) * TAU / N; th = np.r_[(ang[:, None] + off).ravel(), ang[0] + off[0] + TAU]
    def rf(t, i):
        h = max(z[i], 0); o = np.ones(len(t))
        for a, k, w in zip(ang, am, tw): d = np.abs((t - a - w * h * .3 + math.pi) % TAU - math.pi); o += k * 2.7 * math.exp(-h / 2.0) * np.exp(-(d / (.085 + .035 * h)) ** 1.25) + .10 * k * math.exp(-h / 9) * np.exp(-(d / .2) ** 2)
        return o
    m.tube(P, R, "giant", len(th) - 1, N, .30, 0, rf, th, ao=np.interp(z, [-1, 0, 3], [.35, .55, 1])); T = []; ctr = V3(0, 0, 17.5)
    for a in ang[::2]: m.tube(walk(ring_dir(a) * 3.0 + V3(0, 0, .12), ring_dir(a + .2, -.05), 3.2, 6, r, 0, .5) * V3(1, 1, .6), np.linspace(.17, .03, 7), "root", 6)
    for k in range(9): i = min(13, 9 + k // 2); a = k * 2.4 + r.normal() * .2; branch(m, r, P[i], ring_dir(a, .30 + .075 * k), 7.0 - .33 * k, .42 - .018 * k, "giant", 2, 3, .30, .3, T, .85, .66, 8, 6, 0, .45)
    for p, d, _ in T: leaves(m, r, "twigA", p, d, 3.0, 4, ctr, .95, 1.05, .6)
    for p, d, q in T[::2]: leaves(m, r, "twigA", q[1], d, 2.6, 2, ctr, 1.2, 1.05, .6)
    for p, d, q in T[::9]: m.blade("moss", q[0], V3(0, 0, -1), ring_dir(r.random() * 6), 3.2, 1.5, .1, .1, 3, 1, ao=(.6, .9))
    for k in range(3): a = ang[k * 2 + 1] + .45; bracket(m, r, P[5 + k] + ring_dir(a) * R[5 + k] * .98, .42 + .1 * k, ring_dir(a), 12)
    return m.done(27, .35, aofn=lambda P: np.where(P[:, 2] > 11, crown_ao(ctr, V3(12, 12, 8), .4)(P), 1))
@plant(ko="넓은갓나무", biome="jungle", H=20, spacing=12, slope=25, scale=(.75, 1.2), weight=.45, far=512, view=2, collider=(.7, 10))
def tree_canopy(m, r):
    z = np.array([-.6, 0, .4, 1.1, 2.4, 4.5, 7, 9.5, 11.5]); P = np.c_[.5 * np.sin(z * .28), .45 * np.sin(z * .22 + .7) - .29, z]; rf = lambda t, i: 1 + .55 * math.exp(-max(z[i], 0) / .55) * (.5 + .5 * np.cos(t * 5 + 1)) + .07 * np.cos(t * 3 + z[i] * .5)
    m.tube(P, .56 * (1 - z.clip(0) / 11.5 * .38), "smooth", 20, 2, None, 0, rf, ao=np.interp(z, [-1, 0, 2], [.4, .6, 1])); T = []
    for k in range(6): branch(m, r, P[-1] - V3(0, 0, .15 * k), ring_dir(k * TAU / 6 + r.normal() * .15, .72 + .12 * (k % 2)), 4.6, .27, "smooth", 2, 3, -.12, .22, T, .62, .78, 8, 6)
    top = lambda p: V3(p[0], p[1], 18.8 - .024 * (p[0] ** 2 + p[1] ** 2))
    for p, d, _ in T:
        q = top(p) * V3(1.05, 1.05, 1); m.tube(np.array([p, (p + q) / 2 + r.normal(size=3) * .15, q]), [.045, .035, .02], "smooth", 4, minor=True); c = q - UP * 9
        for k in range(5): e = ring_dir(r.random() * TAU, r.uniform(-.05, .3)); m.blade("twigB", q - e * .6 + r.normal(size=3) * V3(.9, .9, .18), e, UP + r.normal(size=3) * .28, 2.9 * r.uniform(.8, 1.15), 2.9, .55, .06, 2, 1, .8, .15, nrm=(c, .75), ao=(.8, 1), keep=True)
        if r.random() < .28: m.blade("moss", p, V3(0, 0, -1), ring_dir(r.random() * 6), r.uniform(1.6, 3), 1.0, .1, .1, 3, 1, ao=(.5, .8))
    return m.done(20, .4, aofn=lambda P: np.where(P[:, 2] > 14, np.interp(P[:, 2], [14, 17.8], [.5, 1]), 1))
@plant(ko="뿌리드리운나무", biome="jungle", H=17, spacing=13, slope=20, scale=(.75, 1.2), weight=.3, far=512, view=2, collider=(1.2, 8))
def tree_hangroot(m, r):
    z = np.array([-.6, 0, .5, 1.3, 2.6, 4.2, 6, 7.8, 9]); K = 8; T = []; ctr = V3(0, 0, 11.5); drop = []
    for k in range(K):
        w = k / K * TAU + z * .16 * (1 if k % 3 else -1); q = .62 * (1 + 1.6 * np.exp(-z.clip(0) / .9) * (.6 + .6 * (k % 2))) - z * .028
        m.tube(np.c_[np.cos(w) * q, np.sin(w) * q, z], .36 * (1 + .25 * (k % 2)) * (1 - z.clip(0) / 9 * .35), "root", 8, 1, ao=np.interp(z, [-1, 0, 2.5], [.35, .55, .95]))
    m.tube(np.c_[z * 0, z * 0, z], .55, "root", 8, 1, ao=.3)
    for k in range(8): a = k * TAU / 8 + r.normal() * .2; branch(m, r, V3(math.cos(a) * .35, math.sin(a) * .35, 6.4 + .32 * k), ring_dir(a, .42), 4.9, .33, "root", 2, 3, .05, .28, T, .7, .66, 8, 6)
    for p, d, q in T: leaves(m, r, "twigC", p, d, 2.7, 4, ctr, 1.0, 1., .6, .5); drop.append(q)
    for k in range(34):                                                                # 공중뿌리: 15가닥은 땅에 닿아 기둥이 된다
        q = drop[int(r.integers(len(drop)))]; p = q[int(r.integers(1, 4))]; low = k < 15; L = p[2] + .3 if low else r.uniform(2, max(2.5, p[2] - 1.2)); n = 7; t = np.linspace(0, 1, n + 1); w = r.normal(size=2) * .35; c = p + np.c_[np.sin(t * 5 + k) * .12 + w[0] * t, np.cos(t * 4 + k) * .12 + w[1] * t, -L * t]
        m.tube(c, np.linspace(.055, .075, n + 1) * r.uniform(.6, 1.6) if low else np.linspace(.035, .012, n + 1), "root", 5, 1, .5, g=0 if low else np.linspace(0, .5, n + 1), ao=.75)
        if low:
            for j in range(3): m.tube(walk(c[-2], unit(V3(*r.normal(size=2), -.9)), L / 7 * 1.15, 3, r), [.05, .04, .03, .01], "root", 4, minor=True)
    for q in drop[::4]: m.blade("moss", q[2], V3(0, 0, -1), ring_dir(r.random() * 6), r.uniform(2, 3.6), 1.3, .1, .1, 3, 1, ao=(.5, .85))
    return m.done(17, .3, aofn=lambda P: np.where(P[:, 2] > 8, crown_ao(ctr, V3(8.5, 8.5, 5.5), .42)(P), 1))
# ---------- 정글: 중간 나무 ----------
@plant(ko="나무양치", biome="jungle", H=6.5, spacing=5, slope=32, scale=(.7, 1.3), weight=.8, far=320, view=2, collider=(.2, 4))
def tree_fern(m, r):
    z = np.linspace(-.3, 4.6, 13); P = np.c_[.5 * (z.clip(0) / 4.6) ** 2, .16 * np.sin(z), z]; m.tube(P, .13 + .12 * np.exp(-z.clip(0) / .5) + .035 * (z > 4), "scar", 12, 1, .32, 0, lambda t, i: 1 + .08 * np.cos(t * 4 + i * 1.7), ao=np.interp(z, [-.3, .6], [.5, 1])); c = P[-1]
    for k in range(17): L = 2.7 * r.uniform(.85, 1.1); m.blade("fern", c - UP * .02 * k, ring_dir(k * 2.4, .95 - .055 * k), UP, L, L * .52, 1.25 + .3 * r.random(), .14, 7, 2, 1, .05, nrm=(c - UP * 2.5, .3), ao=(.45, 1))
    for k in range(9): m.blade("fern", c - UP * .3, ring_dir(k * .7 + .3, -.7), UP, 1.9, .55, .75, .2, 4, 1, .6, .05, ao=(.3, .5))
    for k in range(4):
        a = k * 1.7; t = np.linspace(0, 1, 12); q = c + np.outer(t.clip(0, .5) * 2, ring_dir(a, 1.2)) * .8; rr = .17 * (1 - t) ** .8; q = q + np.outer(np.where(t > .5, (1 - np.cos((t - .5) * 13)) * rr, 0), ring_dir(a)) + np.outer(np.where(t > .5, np.sin((t - .5) * 13) * rr, 0), UP); m.tube(q, np.linspace(.03, .012, 12), "scar", 5, 1, 1., g=t * .6)
    return m.done(6.5, .3)
@plant(ko="노잎나무", biome="jungle", H=7.5, spacing=6, slope=28, scale=(.7, 1.2), weight=.6, far=320, view=2, collider=(.25, 4))
def tree_paddle(m, r):
    z = np.linspace(-.3, 3.6, 10); P = np.c_[-.25 * np.sin(z * .5), .2 * (z / 3.6).clip(0) ** 2, z]; m.tube(P, np.interp(z, [-.3, 0, .5, 3, 3.6], [.42, .36, .24, .21, .27]), "scar", 14, 1, .3, 0, lambda t, i: 1 + .05 * np.cos(t * 5 + i * 2), ao=np.interp(z, [-.3, .6], [.5, 1])); c = P[-1]
    for k in range(12):
        a = k * 2.4 + r.normal() * .1; q = walk(c - UP * .05 * k, ring_dir(a, 1.38 - .085 * k), r.uniform(1.5, 2.0), 5, r, -.25, .06); m.tube(q, np.linspace(.085, .035, 6), "succ", 6, 1, .4, g=np.linspace(0, .25, 6), ao=.85); d = unit(q[-1] - q[-2]); S = r.uniform(2.3, 3.0)
        m.blade("big" if k % 4 else "lobe", q[-1] - d * .05, d, UP + ring_dir(a) * -.4, S, S * .46, 1.15 + .4 * r.random(), .17, 8, 4, .9, .2, wave=.03, ao=(.7, 1))
    for k in range(6): m.blade("big", c - UP * (.15 + .1 * k), ring_dir(k * 1.3 + .5, -.75), UP, 1.7, .7, .7, .3, 4, 2, .4, .05, ao=(.35, .5))
    return m.done(7.5, .35)
@plant(ko="비틀나무", biome="jungle", H=8, spacing=7, slope=35, scale=(.7, 1.25), weight=.7, far=320, view=2, collider=(.35, 3))
def tree_twist(m, r):
    t = np.linspace(0, 1, 15); P = np.c_[.75 * np.sin(t * 6.2) * t ** .5, .6 * np.cos(t * 5.1 + .5) * t ** .5, -.4 + 4.6 * t]; R = .34 * (1 - .5 * t) + .2 * np.exp(-t * 14)
    m.tube(P, R, "smooth", 16, 1, None, 0, lambda q, i: 1 + .16 * np.cos(q * 3 + i * .75) + .07 * np.cos(q * 5 - i * .5), ao=np.interp(t, [0, .2], [.5, 1])); T = []
    for i, a in ((7, 2.6), (9, 5.4), (11, .9), (12, 3.6), (14, 5.9), (14, 2.2)): branch(m, r, P[i], ring_dir(a, .55), 2.3, R[i] * .62, "smooth", 1, 4, .35, .55, T, .8, .62, 8, 7)
    for p, d, _ in T:
        for k in range(5): e = ring_dir(r.random() * TAU, r.uniform(.05, .5)); m.blade("twigA", p - e * .3 + r.normal(size=3) * V3(.35, .35, .1), e, UP + r.normal(size=3) * .4, 1.55 * r.uniform(.8, 1.2), 1.55, .5, .08, 2, 1, .8, .15, nrm=(p - UP * 1.3, .65), ao=(.65, 1), keep=True)
    for p, d, _ in T[::4]: m.blade("moss", p, V3(0, 0, -1), ring_dir(r.random() * 6), r.uniform(.9, 1.6), .55, .1, .1, 3, 1, ao=(.5, .8))
    return m.done(8, .3)
# ---------- 정글: 덤불 ----------
@plant(ko="큰귀덤불", biome="jungle", H=2.2, spacing=2.6, slope=35, scale=(.65, 1.3), weight=1.5, far=224, view=1)
def shrub_elephant(m, r):
    for k in range(16):
        a = k * 2.4; q = walk(ring_dir(a) * .10 - UP * .06, ring_dir(a, 1.42 - .045 * k), r.uniform(1.1, 1.8) * (1.1 - .035 * k), 5, r, -.22, .08); m.tube(q, np.linspace(.032, .014, 6), "succ", 5, 1, .8, g=np.linspace(0, .3, 6), ao=np.linspace(.45, .9, 6)); S = r.uniform(.7, 1.1)
        m.blade("big", q[-1], ring_dir(a, -.05), UP + ring_dir(a) * .3, S, S * .66, .95 + .3 * r.random(), .10, 6, 4, .9, .3, wave=.035, ao=(.75, 1))
    return m.done(2.2, .22)
@plant(ko="찢잎덤불", biome="jungle", H=2.6, spacing=3, slope=35, scale=(.6, 1.2), weight=1.1, far=224, view=1)
def shrub_lobed(m, r):
    for s_ in range(3):
        a0 = s_ * 2.1; st = walk(ring_dir(a0) * .12 - UP * .1, ring_dir(a0, 1.15), .7 + .25 * s_, 4, r, .3, .15); m.tube(st, np.linspace(.055, .04, 5), "scar", 7, 1, .9, ao=.7)
        for k in range(6): a = a0 + k * 2.4; q = walk(st[-1] - UP * .03 * k, ring_dir(a, 1.0 - .12 * k), r.uniform(.45, .8), 4, r, -.3, .05); m.tube(q, np.linspace(.02, .011, 5), "succ", 4, 1, 1., g=np.linspace(0, .3, 5)); S = r.uniform(.8, 1.2); m.blade("lobe", q[-1], unit(q[-1] - q[-2]), UP, S, S * .72, 1.0 + .4 * r.random(), .10, 6, 4, 1, .3, ao=(.7, 1))
    return m.done(2.6, .25)
@plant(ko="칼잎덤불", biome="jungle", H=1.5, spacing=2.4, slope=40, scale=(.6, 1.4), weight=1.2, far=224, view=1)
def shrub_strap(m, r):
    for k in range(38): a = k * 2.4 + r.normal() * .1; f = k / 38; L = r.uniform(1.1, 1.75) * (.72 + .28 * f); m.blade("strap", ring_dir(a) * (.03 + .08 * f) - UP * .04, ring_dir(a, 1.42 - 1.05 * f), UP, L, .125, .55 + 1.0 * f * r.uniform(.7, 1.3), .28, 6, 2, .9, 0, ao=(.35, 1), keep=True)
    return m.done(1.5, .15)
@plant(ko="붉은맥덤불", biome="jungle", H=1.8, spacing=2.2, slope=38, scale=(.6, 1.35), weight=1.6, far=224, view=1)
def shrub_round(m, r):
    T = []
    for k in range(6): a = k * TAU / 6 + r.normal() * .2; branch(m, r, ring_dir(a) * .08 - UP * .08, ring_dir(a, 1.05), .85, .028, "root", 1, 3, .3, .25, T, .75, .7, 5, 4, 1, 1.)
    for p, d, q in T:
        for j in range(4): e = unit(ring_dir(r.random() * TAU, .25) + d * .4); S = r.uniform(.30, .46); m.blade("round", q[-1 - j % 3], e, UP, S, S * .72, .75, .12, 3, 2, 1, .3, nrm=(V3(0, 0, .3), .35), ao=(.6, 1), keep=True)
    return m.done(1.8, .22, aofn=crown_ao(V3(0, 0, .8), V3(1, 1, 1), .5))
# ---------- 정글: 바닥 ----------
@plant(ko="낮은양치", biome="jungle", H=.7, spacing=.9, slope=45, scale=(.6, 1.5), weight=6, far=160, view=1, detail=True)
def ground_fern(m, r):
    for k in range(13): L = r.uniform(.55, .85); m.blade("fern", -UP * .03, ring_dir(k * 2.4, 1.05 - .055 * k), UP, L, L * .36, .95 + .4 * r.random(), .12, 5, 2, 1, 0, ao=(.4, 1), keep=True)
    return m.done(.7, .08)
@plant(ko="말린순", biome="jungle", H=.8, spacing=1.6, slope=40, scale=(.7, 1.5), weight=2, far=160, view=1, detail=True)
def ground_curl(m, r):
    for k in range(4):
        a = k * 2.4; t = np.r_[0, .2, .42, np.linspace(.47, 1, 14)]; n = len(t); H_ = r.uniform(.35, .7); R0 = .085; ph = ((t - .42) / .58).clip(0) * 9; rr = R0 * (1 - ph / 12); o = ring_dir(a); on = t > .42
        P = o * .05 + np.outer(np.minimum(t / .42, 1) * H_, UP) + np.outer(t * .12 + np.where(on, R0 - np.cos(ph) * rr, 0), o) + np.outer(np.where(on, np.sin(ph) * rr, 0), UP); m.tube(P, np.linspace(.019, .007, n), "scar" if k % 2 else "succ", 3, 1, 1.2, g=t * .5, ao=np.linspace(.5, 1, n))
    for k in range(5): m.blade("fern", -UP * .02, ring_dir(k * 1.26 + .6, .6), UP, .5, .24, 1.0, .1, 3, 1, 1, 0, ao=(.4, 1))
    return m.done(.8, .10)
@plant(ko="땅방패잎", biome="jungle", H=.35, spacing=1.1, slope=40, scale=(.6, 1.6), weight=4, far=160, view=1, detail=True)
def ground_pads(m, r):
    for k in range(13):
        a = k * 2.4; q = .06 + .42 * math.sqrt(k / 13); p = ring_dir(a) * q + UP * r.uniform(.12, .3) * (1.15 - k / 20); m.tube(np.array([ring_dir(a) * q * .3 - UP * .03, ring_dir(a) * q * .75 + p * V3(.3, .3, .6), p]), .007, "succ", 3, 1, 1., minor=True); S = r.uniform(.26, .4)
        m.blade("round" if k % 5 else "leafD", p - ring_dir(a) * .05, ring_dir(a + r.normal() * .3, .05), UP, S, S * .85, .7, .09, 4, 2, .8, .3, wave=.03, ao=(.7, 1))
    return m.done(.35, .05)
@plant(ko="검은칼풀", biome="jungle", H=.75, spacing=.6, slope=45, scale=(.6, 1.5), weight=9, far=160, view=1, detail=True)
def ground_blades(m, r):
    for k in range(34): a = r.random() * TAU; m.blade("strap" if k % 6 else "blade", ring_dir(a) * .2 * math.sqrt(r.random()) - UP * .03, ring_dir(a + r.normal() * .5, r.uniform(1.0, 1.5)), UP, r.uniform(.4, .85), r.uniform(.022, .04), r.uniform(.3, 1.3), .2, 4, 1, 1, 0, ao=(.4, 1), keep=True)
    return m.done(.75, .12)
# ---------- 덩굴과 이끼 ----------
@plant(ko="늘어진덩굴", biome="jungle", H=7, spacing=6, slope=90, scale=(.6, 1.3), weight=.8, far=320, view=1, attach="hang")
def vine_hang(m, r):
    for k in range(8):
        L = r.uniform(3.8, 6.9); x = (k - 3.5) * .42; n = 9; t = np.linspace(0, 1, n + 1); c = np.c_[x + .16 * np.sin(t * 6 + k) * t ** .5, .3 * math.sin(k * 2) * t + .10 * np.cos(t * 5 + k), .1 - L * t]; m.tube(c, np.linspace(.028, .01, n + 1), "root", 5, 1, .8, g=t * .3, ao=.8)
        for j in range(1, n, 2 if k % 2 else 3): S = r.uniform(1.3, 2.0); m.blade("vine", c[j], V3(0, 0, -1), ring_dir(-math.pi / 2 + r.normal() * .9), S, S * .5, .12 * r.normal(), .12, 4, 2, .6, .2, ao=(.7, 1), keep=True, tv=(1, 0))
    return m.done(7, .7, True, power=1.3)
@plant(ko="늘어진이끼", biome="jungle", H=2.8, spacing=4, slope=90, scale=(.6, 1.6), weight=1.2, far=224, view=1, attach="hang")
def moss_hang(m, r):
    for k in range(9): S = r.uniform(1.0, 2.7); m.blade("moss", V3((k - 4) * .2, r.normal() * .14, .08), V3(0, 0, -1), ring_dir(-math.pi / 2 + r.normal() * .8), S, S * .30 + .15, .1 * r.normal(), .15, 4, 2, .8, 0, ao=(.6, 1), keep=True, tv=(1, 0))
    return m.done(2.8, .6, True, power=1.3)
# ---------- 균류 ----------
@plant(ko="선반균", biome="jungle", H=1.6, spacing=5, slope=90, scale=(.6, 1.5), weight=.8, far=224, view=1, attach="wall")
def fungus_shelf(m, r):
    for k in range(7): bracket(m, r, V3(.28 * math.sin(k * 2.3), .05, .14 + .2 * k), .26 + .24 * abs(math.sin(k * 1.9 + .6)), V3(.25 * math.sin(k * 3), -1, 0), 16, .2)
    return m.done(1.6, 0)
@plant(ko="먹갓균", biome="jungle", H=2.3, spacing=8, slope=25, scale=(.5, 1.25), weight=.35, far=224, view=1, collider=(.15, 1.6))
def fungus_tall(m, r):
    for x, y, h, R in ((0, 0, 2.15, .82), (.62, .3, 1.2, .42), (-.42, .48, .72, .26)):
        q = walk((x, y, -.08), V3(x * .3, y * .2, 1), h, 8, r, .5, .12); t = np.linspace(0, 1, 9); m.tube(q, R * (.15 + .10 * np.exp(-t * 9) + .035 * t), "gill", 12, 1, .5, .1, lambda a, i: 1 + .08 * np.cos(a * 3 + i), ao=np.linspace(.5, .75, 9)); z = unit(UP + r.normal(size=3) * .10); a0 = r.random() * 9; rim = lambda a: 1 + .06 * np.sin(a * 5 + a0) + .045 * np.sin(a * 8 + a0); c = q[-1]
        m.disc(c, R, "cap", [(0, .34), (.18, .33), (.45, .22), (.75, .0), (.95, -.2), (1, -.28)], n=24, tilt=z, rim=rim, wraps=3); m.disc(c, R, "gill", [(.12, -.06), (.55, -.10), (.9, -.22), (1, -.28)], n=24, tilt=z, rim=rim, vr=(0, .3), wraps=3, flip=True, ao=np.array([.5, .7, .85, .95]))
        m.disc(q[5], R * .3, "gill", [(.4, .12), (.75, 0), (1, -.35)], n=12, tilt=z, rim=lambda a: 1 + .12 * np.sin(a * 6), vr=(0, .1), wraps=1)
    return m.done(2.3, .03)
@plant(ko="잔균", biome="jungle", H=.9, spacing=5, slope=35, scale=(.6, 1.5), weight=.6, far=160, view=1)
def fungus_cup(m, r):
    for x, y in spots(r, 8, .5, .22):
        h = r.uniform(.3, .85); R = h * .33; z = unit(V3(x * .5, y * .5, 1)); a0 = r.random() * 9; rim = lambda a: 1 + .10 * np.sin(a * 4 + a0) + .06 * np.sin(a * 7 + a0)
        m.disc((x, y, -.03), R, "cap", [(.22, 0), (.16, .5), (.22, 1.2), (.55, 2.0), (.92, 2.6), (1.06, 2.75)], n=16, tilt=z, rim=rim, wraps=1, flip=True, ao=np.linspace(.45, 1, 6)); m.disc((x, y, -.03), R, "gill", [(1.06, 2.75), (.86, 2.56), (.48, 2.05), (0, 1.55)], n=16, tilt=z, rim=rim, wraps=1, vr=(0, .22), flip=True, ao=np.array([1, .8, .55, .35]))
    return m.done(.9, .03)
@plant(ko="손가락균", biome="jungle", H=.75, spacing=4, slope=40, scale=(.6, 1.6), weight=.7, far=160, view=1)
def fungus_finger(m, r):
    for x, y in spots(r, 15, .42, .13):
        h = r.uniform(.2, .72) * (1.15 - np.hypot(x, y)); q = walk((x, y, -.05), V3(x * .8, y * .8, 1), h, 7, r, .5, .35); t = np.linspace(0, 1, 8); m.tube(q, np.interp(t, [0, .2, .7, .92, 1], [.030, .024, .034, .022, .006]) * r.uniform(.8, 1.5), "cap", 7, 1, .215 / h, .012, lambda a, i: 1 + .12 * np.cos(a * 2 + i * 1.3), ao=np.linspace(.4, 1, 8))
    return m.done(.75, .02)
# ---------- 꽃 ----------
@plant(ko="두건꽃", biome="jungle", H=1.3, spacing=5, slope=35, scale=(.6, 1.3), weight=.6, far=160, view=1)
def flower_hood(m, r):
    for x, y, h, a in ((0, 0, .75, -1.1), (.28, .2, .48, -2.3)):
        q = walk((x, y, -.04), V3(0, 0, 1), h, 5, r, .3, .08); m.tube(q, np.linspace(.028, .02, 6), "succ", 6, 1, 1., g=np.linspace(0, .2, 6)); S = h * .72; c = q[-1]; nv, nu = 9, 12; v = np.linspace(0, 1, nv + 1); u = np.linspace(-1, 1, nu + 1); I = lambda *k: np.interp(v, *k)[:, None]
        th = u * I([0, .35, .6, 1], [3.3, 2.9, 1.75, .5]); R = S * I([0, .12, .35, .6, .85, 1], [.05, .16, .22, .30, .20, .02]); fw = S * I([0, .55, .8, 1], [0, 0, .12, .42]); z = S * (v * 1.15)[:, None] - S * I([0, .75, 1], [0, 0, .22]) + 0 * th
        P = c + (-np.cos(th) * R + fw)[..., None] * ring_dir(a) + (np.sin(th) * R)[..., None] * ring_dir(a + math.pi / 2) + z[..., None] * UP; X, Y, w, h_ = CELL["petal"]; m.grid(P, (X + w * (.5 + u * .275)) / LW, 1 - (Y + h_ * (1 - v * .92 - .02)) / LH, "leaf", v * .3, .3, np.interp(v, [0, .3, 1], [.6, .75, 1]))
        m.tube(np.array([c, c + UP * S * .35, c + UP * S * .7 + ring_dir(a) * .02]), [.022, .032, .012], "gill", 6, 1, .6)
    for k in range(6): a = k * 1.05; q = walk(-UP * .03, ring_dir(a, .95), .4, 3, r, -.3); m.tube(q, .009, "succ", 4, 1, 1., minor=True); m.blade("leafD", q[-1], ring_dir(a, .3), UP, .55, .3, .9, .12, 4, 2, .9, .2, ao=(.6, 1))
    return m.done(1.3, .12)
@plant(ko="탑꽃", biome="jungle", H=2.0, spacing=4, slope=40, scale=(.6, 1.3), weight=.6, far=160, view=1)
def flower_spire(m, r):
    q = walk(-UP * .05, V3(.05, 0, 1), 2.0, 12, r, .3, .1); m.tube(q, np.linspace(.035, .008, 13), "succ", 7, 1, .8, g=np.linspace(0, .3, 13))
    for k in range(54): f = k / 54; S = .24 * (1 - .75 * f); m.blade("petal" if f < .7 else "petalB", q[4] + (q[-1] - q[4]) * f, ring_dir(k * 2.4, .15 + .7 * f), UP, S, S * .55, -.35 + .9 * (1 - f), .25, 3, 2, .7, .3, ao=(.5, 1), keep=True)
    for k in range(12): m.blade("strap", -UP * .03, ring_dir(k * 2.4, .85 - .04 * k), UP, .7, .11, 1.0, .25, 4, 2, .8, 0, ao=(.4, 1))
    return m.done(2.0, .2)
@plant(ko="시체별꽃", biome="jungle", H=.45, spacing=9, slope=25, scale=(.7, 1.6), weight=.25, far=160, view=1, flat=True)
def flower_star(m, r):
    for k in range(7): a = k * TAU / 7 + .12 * r.normal(); m.blade("petalB", ring_dir(a) * .12 + UP * .09, ring_dir(a, .55), UP, .66 * r.uniform(.8, 1.15), .25, 1.15, .10, 6, 4, .2, 0, wave=.03, ao=(.55, 1))
    for k in range(7): a = (k + .5) * TAU / 7; m.blade("petal", ring_dir(a) * .10 + UP * .06, ring_dir(a, .25), UP, .52, .2, .75, .10, 5, 2, .2, 0, ao=(.4, .9))
    m.disc((0, 0, .02), .24, "cap", [(1.0, .25), (.95, .62), (.75, .74), (.6, .62), (.5, .2)], n=20, rim=lambda a: 1 + .04 * np.sin(a * 7), vr=(.05, .22), wraps=1, flip=True); m.disc((0, 0, .02), .24, "gill", [(.5, .2), (.3, .1), (0, .12)], n=20, wraps=1, vr=(0, .1), flip=True, ao=.4)
    for k in range(9): a = k * .7; m.tube(np.array([ring_dir(a) * .05, ring_dir(a) * .06 + UP * .08, ring_dir(a) * .04 + UP * .13]), [.012, .008, .012], "gill", 4, minor=True)
    return m.done(.45, .02)
# ---------- 쓰러진 나무 ----------
@plant(ko="쓰러진거목", biome="jungle", H=2.6, spacing=28, slope=14, scale=(.75, 1.2), weight=.12, far=384, view=2, collider="mesh")
def log_fallen(m, r):
    x = np.linspace(0, 11, 14); P = np.c_[x - 5.2, .28 * np.sin(x * .45), .52 + .10 * np.sin(x * .5)]; R = np.interp(x, [0, .7, 2, 11], [1.05, .86, .74, .5]); n = 28; Y = V3(0, 1, 0); rad = lambda a: Y * math.cos(a) + UP * math.sin(a)
    fr = lambda t, i: 1 + .07 * np.cos(t * 3 + i * .4) + .05 * np.cos(t * 7 - i * .3) - .10 * np.exp(-((t - 4.7) / .5) ** 2); m.tube(P, R, "giant", n, 4, .3, 0, fr, ao=.95); e = P[-1]
    m.tube(np.array([e + V3(.02, 0, 0), e - V3(.5, 0, 0), e - V3(2.4, 0, 0)]), [R[-1] * .97, R[-1] * .78, R[-1] * .5], "dead", n, 2, .3, 0, lambda t, i: fr(-t + math.pi, 13) * 0 + 1, ao=np.array([.75, .35, .08]))   # 썩어 빈 속
    for k in range(16): o = rad(r.random() * TAU); m.tube(np.array([e + o * R[-1] * .95 - V3(.1, 0, 0), e + o * R[-1] * .97 + V3(r.uniform(.15, .55), 0, 0)]), [.07, .005], "dead", 4, minor=True)
    for k in range(15): o = rad(k * 2.4); q = walk(P[0] + o * .55, o - V3(.55, 0, 0), r.uniform(.9, 1.9), 6, r, -.1, .5); q[:, 2] = np.maximum(q[:, 2], -.15); m.tube(q, np.linspace(.23, .03, 7), "root", 7, 1, None, ao=np.linspace(.5, 1, 7))
    m.disc(P[0], 1.05, "clay", [(0, .35), (.4, .30), (.8, .12), (1.05, -.1)], n=16, tilt=(-1, 0, 0), fwd=(0, 0, 1), rim=lambda a: 1 + .13 * np.sin(a * 5) + .1 * np.sin(a * 9), vr=(0, .35), wraps=2, ao=.65)
    for i, a, L in ((7, 1.0, 1.3), (10, 2.3, .9), (5, 1.9, .5)): o = rad(a); m.tube(walk(P[i] + o * R[i] * .7, o + V3(.5, 0, 0), L, 4, r, .1, .3), np.linspace(.19, .11, 5), "giant", 8, 1, None, cap=True)
    for i, a in ((4, 2.7), (5, 2.95), (6, 2.6), (6, 3.0), (9, .35), (10, .15)): o = rad(a); bracket(m, r, P[i] + o * R[i] * .95 + V3(r.normal() * .2, 0, 0), r.uniform(.2, .36), o * V3(1, 1, .2), 10)
    for k in range(12): i = int(r.integers(2, 12)); o = rad(r.uniform(.5, 2.6)); m.blade("moss", P[i] + o * R[i] * 1.03, unit(V3(0, math.copysign(.7, o[1]), -.75)), o, r.uniform(.6, 1.1), .6, .5, .1, 3, 2, .3, 0, ao=(.7, .8), tv=(1, 0))
    for i, a in ((3, 1.5), (8, 1.3), (11, 1.7)):
        for k in range(6): m.blade("fern", P[i] + rad(a) * R[i] * .97, ring_dir(k * 1.05, .8), UP, r.uniform(.4, .6), .24, 1.1, .1, 4, 2, 1, 0, ao=(.5, 1))
    return m.done(30, 0)
@plant(ko="그루터기", biome="jungle", H=1.5, spacing=16, slope=24, scale=(.6, 1.3), weight=.25, far=224, view=1, collider="mesh")
def stump(m, r):
    z = np.array([-.4, 0, .2, .45, .75, 1.0, 1.2]); n = 36; th = np.linspace(0, TAU, n + 1); q = r.uniform(-.35, .4, 12); j = np.interp(th, np.linspace(0, TAU, 13), np.r_[q, q[0]]) + np.tile([0, .10, -.05], 13)[:n + 1]; j[-1] = j[0]; ang = np.arange(6) / 6 * TAU + r.normal(size=6) * .15
    bf = lambda h: 1 + sum(1.3 * math.exp(-max(h, 0) / .32) * np.exp(-(np.abs((th - a + math.pi) % TAU - math.pi) / .17) ** 1.4) for a in ang) + .05 * np.cos(th * 5); rr = np.array([.78 * (1 - .06 * h) * bf(h) for h in z]); P = np.stack([np.cos(th) * rr, np.sin(th) * rr, z[:, None] + j * (np.maximum(0, z - .45) / .75)[:, None]], -1)
    U, sm_ = seam_u("giant", n, 4); m.grid(P, U[None].repeat(7, 0), z * .3, "bark", 0, 0, np.interp(z, [-.4, 0, .5], [.4, .6, 1]), True, sm_); Q = np.stack([P[-1], P[-1] * V3(.86, .86, 1) - UP * .05, P[-1] * V3(.62, .62, .55) + UP * .1, P[-1] * V3(.35, .35, 0) + UP * .38, P[-1] * 0 + UP * .34])
    U, sm_ = seam_u("dead", n, 2); m.grid(Q, U[None].repeat(5, 0), np.array([0, .04, .2, .34, .42]), "bark", 0, 0, np.array([1, .8, .5, .32, .3]), True, sm_)
    for k in range(3): a = ang[k] + .5; bracket(m, r, ring_dir(a) * .74 + UP * (.45 + .16 * k), .22 + .05 * k, ring_dir(a), 10)
    for k in range(7): m.blade("fern", ring_dir(4.2) * .5 + UP * .55, ring_dir(k * .9, .95), UP, .5, .24, 1.1, .1, 4, 2, 1, 0, ao=(.5, 1))
    return m.done(20, 0)
# ---------- 물가 ----------
@plant(ko="마디갈대", biome="water", H=2.6, spacing=1.6, slope=20, scale=(.6, 1.3), weight=4, far=224, view=1)
def reed_joint(m, r):
    for k, (x, y) in enumerate(spots(r, 17, .55, .13)):
        h = r.uniform(1.2, 2.6); n = 11; t = np.linspace(0, 1, n); q = np.c_[x + x * .35 * t ** 2 + .04 * np.sin(t * 5 + k), y + y * .35 * t ** 2, -.2 + h * t]; m.tube(q, .021 * (1 - .55 * t) * np.where(np.arange(n) % 2, 1.35, .9), "succ", 5, 1, .9, r.random(), g=t * .5, ao=np.interp(t, [0, .3], [.5, 1]))
        for j in (5, 7, 9): m.blade("strap" if j != 5 else "blade", q[j], ring_dir(r.random() * TAU, 1.0), UP, r.uniform(.35, .7), .035, .9, .2, 3, 1, 1, .4, keep=True)
        if k % 3 == 0: m.tube(q[-1] + np.outer([0, .09, .2, .3], UP), [.014, .03, .026, .004], "cap", 6, 1, .7, .02, g=.5)
    return m.done(2.6, .4)
@plant(ko="물방석", biome="water", H=.7, spacing=2.2, slope=8, scale=(.6, 1.5), weight=2, far=224, view=1, attach="water")
def water_pads(m, r):
    for x, y in spots(r, 11, 1.05, .52):
        S = r.uniform(.24, .40); a0 = r.random() * TAU; X, Y, w, h = CELL["round"]; th = np.linspace(.22, TAU - .22, 15) + a0; rr = np.array([0, .5, .92, 1.0])[:, None]; zz = np.array([.0, .004, .012, .075])[:, None]
        P = V3(x, y, .015) + np.stack([rr * np.cos(th) * S, rr * np.sin(th) * S, zz + .006 * np.sin(th * 5)], -1); m.grid(P, (X + w * (.5 + rr * np.sin(th - a0) * .33)) / LW, 1 - (Y + h * (.58 + rr * np.cos(th - a0) * .30)) / LH, "leaf", 0, .2, np.array([.9, 1, .95, .8]))
    for k in range(4): a = k * 1.8; q = walk((ring_dir(a) * .15) - UP * .25, ring_dir(a, 1.2), .75, 5, r, -.1); m.tube(q, .012, "succ", 5, 1, 1., g=np.linspace(0, .3, 6)); m.blade("leafD", q[-1], ring_dir(a, .6), UP, .42, .26, .7, .2, 4, 2, .8, .3)
    for k in range(2):
        c = ring_dir(k * 3 + 1) * .45; m.tube(np.array([c - UP * .2, c + UP * .2]), .012, "succ", 5)
        for j in range(8): m.blade("petalB", c + UP * .19, ring_dir(j * 2.4, .3 + .09 * j), UP, .17, .08, -.4, .3, 3, 2, .2, 0)
    return m.done(.7, .05)
# ---------- 황무지 ----------
@plant(ko="가시덤불", biome="waste", H=1.3, spacing=5, slope=35, scale=(.6, 1.5), weight=1.5, far=224, view=1)
def scrub_thorn(m, r):
    T = []
    for k in range(7): a = k * .9; branch(m, r, ring_dir(a) * .06 - UP * .06, ring_dir(a, r.uniform(.5, 1.2)), .55, .024, "dead", 2, 3, .2, .7, T, .9, .7, 4, 4, 1, 1.)
    for p, d, q in T: m.blade("dry", q[0], unit(d + UP * .2), r.normal(size=3), .55 * r.uniform(.8, 1.2), .6, .2, .1, 1, 1, .5, .1, ao=(.6, 1), keep=True)
    return m.done(1.3, .08)
@plant(ko="빗자루덤불", biome="waste", H=.9, spacing=3.5, slope=38, scale=(.6, 1.5), weight=2.2, far=160, view=1)
def scrub_broom(m, r):
    for k in range(46): a = k * 2.4; f = k / 46; m.blade("blade", ring_dir(a) * .14 * f - UP * .03, ring_dir(a, 1.5 - .85 * f), UP, r.uniform(.5, .95), .024, .35 * r.random() + .5 * f, .2, 3, 1, 1, 0, ao=(.35, 1), keep=True)
    for k in range(9): a = k * .7; m.blade("dry", -UP * .04, ring_dir(a, .9), ring_dir(a + 1.5), .75, .75, .2, .1, 1, 1, .7, 0, ao=(.4, 1))
    return m.done(.9, .10)
@plant(ko="가죽잎덤불", biome="waste", H=1.2, spacing=5, slope=35, scale=(.6, 1.5), weight=1.6, far=224, view=1)
def scrub_leather(m, r):
    T = []
    for k in range(6): a = k * TAU / 6; branch(m, r, ring_dir(a) * .05 - UP * .06, ring_dir(a, .8), .5, .026, "dead", 1, 4, .4, .5, T, .8, .8, 5, 4, 1, 1.)
    for p, d, q in T:
        for j in range(2): m.blade("dryleaf", q[1 + j], unit(d + UP * .5 + r.normal(size=3) * .4), r.normal(size=3), .62 * r.uniform(.8, 1.2), .66, .2, .1, 2, 1, .8, .1, nrm=(V3(0, 0, .1), .4), ao=(.55, 1), keep=True)
    return m.done(1.2, .10)
@plant(ko="꼬인곤봉다육", biome="waste", H=4.2, spacing=14, slope=28, scale=(.55, 1.25), weight=.5, far=320, view=2, collider=(.35, 3.6))
def succ_column(m, r):
    """꼬인 마루가 있는 곤봉 넷이 한 밑동에서 벌어진다. 위로 갈수록 굵고 꼭대기가 옴폭하다."""
    for a, h, R, k in ((.4, 4.2, .33, 9), (2.7, 3.1, .27, 8), (4.5, 2.2, .24, 7), (5.6, 1.1, .20, 6)):
        t = np.r_[0, .06, np.linspace(.14, .92, 11), .97, 1, .985, .95]; o = ring_dir(a); q = np.c_[np.outer(.10 + .55 * np.sin(np.minimum(t, 1) * 1.7) * (h / 4.2) ** .5 * (1.25 - .12 * h), o[:2]) + np.outer(.12 * np.sin(t * 5 + a), ring_dir(a + 1.6)[:2]), -.3 + (h + .3) * t]
        q[-3:, 2] = q[-3, 2] + np.array([0, -.02, -.08]) * R * 2; w = R * np.r_[np.interp(t[:-3], [0, .06, .2, .7, .92, .97], [.75, .62, .60, .95, 1.05, .90]), .62, .35, .02]; path = q.copy(); path[-3:, 2] = path[-4, 2] + np.array([.03, .045, .05]) * R * 3
        m.tube(path, w, "succ", k * 4, k, .28, r.random(), lambda x, i, k=k: 1 + .17 * np.cos(x * k + math.pi), ao=np.r_[np.interp(t[:-3], [0, .12], [.45, 1]), .8, .6, .45], twist=.11)
        for j in range(7): m.blade("petal", path[-2], ring_dir(j * .9, .8), UP, .16, .07, -.3, .3, 2, 1, .1, 0)
    return m.done(4.2, .03)
@plant(ko="오르간다육", biome="waste", H=2.4, spacing=9, slope=32, scale=(.5, 1.3), weight=.8, far=224, view=1, collider=(.6, 1.6))
def succ_organ(m, r):
    for k, (x, y) in enumerate(spots(r, 13, .72, .27)):
        h = r.uniform(.5, 1.2) + 1.25 * (1 - np.hypot(x, y) / .8); n = 9; t = np.linspace(0, 1, n); q = np.c_[x * (1 + .3 * t), y * (1 + .3 * t), -.12 + h * t]; seg = 1 + .10 * np.cos(t * TAU * round(h / .42))
        m.tube(q, .125 * r.uniform(.8, 1.2) * seg * np.interp(t, [0, .85, .95, 1], [.85, 1, .7, .04]), "succ", 15, 5, .5, r.random(), lambda a, i: 1 + .14 * np.cos(a * 5 + math.pi), ao=np.interp(t, [0, .35], [.35, 1]))
        if k % 4 == 0:
            for j in range(6): m.blade("petal", q[-1] - UP * .02, ring_dir(j * 1.05, .7), UP, .12, .06, -.3, .3, 2, 1, .1, 0)
    return m.done(2.4, .02)
@plant(ko="구름덩이풀", biome="waste", H=.9, spacing=18, slope=15, scale=(.6, 1.3), weight=.5, far=160, view=1, attach="roll")
def tumbleweed(m, r):
    c = V3(0, 0, .44)
    for k in range(48): z = 1 - 2 * (k + .5) / 48; w = math.sqrt(1 - z * z); d = V3(w * math.cos(k * 2.4), w * math.sin(k * 2.4), z); e = unit(np.cross(d, r.normal(size=3))); m.blade("dry", c + d * .30 - e * .30, e, d, .66, .62, 1.55, .18, 3, 2, .1, .1, ao=(.65, 1), nrm=(c, .4), keep=True)
    for k in range(7): d = unit(r.normal(size=3)); t = np.linspace(0, TAU * .7, 9); a = unit(np.cross(d, UP)); b = np.cross(d, a); m.tube(c + (np.outer(np.cos(t), a) + np.outer(np.sin(t), b)) * .36, .009, "dead", 4, 1, 1., minor=True)
    return m.done(.9, 0)
@plant(ko="지의류판", biome="waste", H=.05, spacing=3, slope=50, scale=(.5, 1.8), weight=3, far=160, view=1, flat=True, detail=True)
def lichen_mat(m, r):
    for k, (x, y) in enumerate(spots(r, 11, .75, .26)): S = r.uniform(.24, .55); d = ring_dir(r.random() * TAU); m.blade("lichen", V3(x, y, .012 + .005 * k) - d * S / 2 - UP * .01, unit(d + UP * .12), UP, S, S, .24, -.02, 3, 2, 0, 0, ao=(.85, .85))
    return m.done(1, 0)
@plant(ko="마른나무", biome="waste", H=5.5, spacing=16, slope=30, scale=(.6, 1.25), weight=.5, far=320, view=2, collider=(.22, 3))
def dead_crook(m, r):
    t = np.linspace(0, 1, 11); P = np.c_[.9 * np.sin(t * 2.6) * t, .4 * np.sin(t * 4), -.35 + 3.1 * t]; R = .23 * (1 - .5 * t) + .2 * np.exp(-t * 16); m.tube(P, R, "dead", 14, 1, None, 0, lambda a, i: 1 + .17 * np.cos(a * 3 + i * .5) + .07 * np.cos(a * 5 - i * .4), ao=np.interp(t, [0, .15], [.55, 1]), cap=True)
    for k in range(6): m.tube(walk(P[1] + ring_dir(k * 1.05) * .2, ring_dir(k * 1.05, -.25), .9, 4, r, -.1, .4), np.linspace(.09, .02, 5), "dead", 6)
    for i, a, e in ((10, .3, .8), (10, 3.3, .9), (8, 5.2, .45), (6, 2.2, .35)): branch(m, r, P[i] - UP * (.16 if i == 10 else 0), ring_dir(a, e), 1.45, R[i] * (.82 if i == 10 else .7), "dead", 3, 3, .1, .75, None, .85, .66, 7, 5, 1)
    return m.done(5.5, .06)
@plant(ko="벼락나무", biome="waste", H=8, spacing=26, slope=26, scale=(.6, 1.15), weight=.25, far=320, view=2, collider=(.35, 5))
def dead_spear(m, r):
    z = np.array([-.4, 0, .3, .8, 1.6, 2.6, 3.8, 5, 6.2, 7.2, 8]); P = np.c_[.18 * np.sin(z * .7), .05 * z, z]; R = np.interp(z, [-.4, 0, .4, 5, 7.2, 8], [.62, .5, .36, .24, .13, .01])
    m.tube(P, R, "dead", 16, 2, None, 0, lambda a, i: 1 + .12 * np.cos(a * 4 + i * .25) - (.45 if 4 <= i <= 8 else .15) * np.exp(-(((a - 1.6 - i * .12 + math.pi) % TAU - math.pi) / .35) ** 2), ao=np.interp(z, [-.4, 1], [.5, 1]))
    for i, a, e, L in ((5, .5, .5, 1.7), (6, 2.9, .3, 1.5), (7, 4.6, .55, 1.4), (8, 1.4, .6, .9), (4, 3.9, .15, .7)): branch(m, r, P[i], ring_dir(a, e), L, R[i] * .5, "dead", 2, 3, -.15, .6, None, .9, .55, 6, 5, 1)
    for k in range(7): m.tube(walk(P[1] + ring_dir(k * .9) * .38, ring_dir(k * .9, -.2), 1.1, 4, r, -.1, .4), np.linspace(.13, .02, 5), "dead", 6)
    for k in range(5): a = 1.6 + r.normal() * .3; m.tube(np.array([P[8] + ring_dir(a) * .12, P[8] + ring_dir(a) * .16 + UP * r.uniform(.4, .9)]), [.05, .004], "dead", 4, minor=True)
    return m.done(8, .04)
# ---------- 자연물 ----------
@plant(ko="갈비뼈아치", biome="waste", H=4.2, spacing=120, slope=12, scale=(.7, 1.3), weight=.03, far=384, view=2, collider="mesh")
def bone_ribs(m, r):
    short = {(0, 1): .45, (6, -1): .45, (2, 1): .72, (8, -1): .72}                       # 부러진 갈비
    for i in range(9):
        x = (i - 4) * 1.0; s_ = 1 - .055 * abs(i - 3.4) ** 1.5; zc = .35 - .05 * abs(i - 4); c = V3(x, .12 * math.sin(i), zc); m.tube(c + np.outer([-.42, -.36, -.1, .2, .36, .42], V3(1, 0, 0)), .36 * s_ * np.array([.7, 1.05, .78, .8, 1.05, .7]), "bone", 14, 2, None, r.random(), lambda a, k: 1 + .06 * np.cos(a * 3), cap=True)
        m.tube(walk(c + UP * .2, V3(-.5, r.normal() * .1, 1), .8 * s_, 4, r, 0, .1), np.array([.2, .15, .12, .12, .05]) * s_, "bone", 8, 1, None, squash=((0, 1, 0), .45), cap=True)
        for sd in (-1, 1):
            t = np.linspace(0, short.get((i, sd), 1.), 13); W_, H_ = 1.95 * s_, 3.7 * s_; q = np.c_[x - .35 * np.sin(t * 3) - .25 * t + r.normal() * .1, c[1] + sd * (.25 + W_ * np.sin(np.minimum(t * 2.75, 2.75)) * (1 - .12 * t)), zc + H_ * (1 - np.cos(t * 2.55)) / 1.83]
            m.tube(q, .135 * s_ * np.interp(t, [0, .06, .3, .8, 1], [1.35, .9, 1, .8, .3]), "bone", 9, 1, None, r.random(), cap=True, ao=np.interp(t, [0, .2], [.7, 1]))
    for k in range(5): p = V3(r.uniform(-4, 4), r.choice([-1, 1]) * r.uniform(1.2, 2.6), .0); m.tube(walk(p, V3(*r.normal(size=2), .08), r.uniform(.7, 1.5), 6, r, -.12, .25), np.linspace(.10, .06, 7), "bone", 8, 1, None, cap=True)
    return m.done(99, 0)
@plant(ko="거수머리뼈", biome="waste", H=1.7, spacing=140, slope=12, scale=(.6, 1.3), weight=.02, far=320, view=2, collider="mesh")
def bone_skull(m, r):
    def sph(P, c, R): R = V3(*R); return (np.linalg.norm((P - V3(*c)) / R, axis=1) - 1) * R.min()
    def rod(P, a, b, r0, r1): a, b = V3(*a), V3(*b); d = b - a; t = np.clip((P - a) @ d / (d @ d), 0, 1); return np.linalg.norm(P - a - t[:, None] * d, axis=1) - (r0 + (r1 - r0) * t)
    def su(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
    def f(P):
        P = P.copy(); y = P[:, 1].copy(); P[:, 1] = np.abs(y); D = sph(P, (-.75, 0, .95), (.62, .52, .50))
        for a, b, r0, r1, k in (((-.4, 0, .95), (1.35, 0, .52), .40, .19, .22), ((-.2, .30, .72), (1.25, .17, .36), .17, .13, .12), ((0, .34, 1.12), (-.62, .58, 1.12), .10, .13, .10), ((.08, .52, .62), (-.85, .62, .60), .07, .10, .09), ((-.8, .30, 1.28), (-1.45, .55, 1.62), .15, .035, .10), ((-1.0, 0, 1.35), (.35, 0, 1.12), .09, .05, .10)): D = su(D, rod(P, a, b, r0, r1), k)
        for h, k in ((sph(P, (-.02, .52, .92), (.26, .24, .20)), .05), (sph(P, (-.62, .66, .86), (.26, .22, .20)), .06), (sph(P, (1.18, .13, .70), (.21, .07, .11)), .03), (rod(P, (-.3, 0, .30), (1.3, 0, .16), .22, .10), .06), (rod(P, (.35, .36, .86), (.85, .25, .70), .06, .035), .04)): D = -su(-D, h, k)
        return D + .010 * np.sin(P[:, 0] * 23) * np.sin(P[:, 2] * 19 + y * 7)
    ao = lambda P: np.clip(1 - 2.2 * np.clip(.10 - f(P + V3(0, 0, .08) + np.sign(P) * V3(0, .08, 0)), 0, .3), .3, 1)                          # 파인 곳은 어둡게
    m.surface(f, (-1.6, -.85, .05), (1.65, .85, 1.75), 52, "bone", 3.4, ao)
    for sd in (-1, 1):
        for k in range(8): x = .12 + k * .165; y = sd * (.29 - .016 * k); L = .15 + .12 * math.sin(k * 1.7) ** 2 + (.16 if k == 6 else 0); m.tube(np.array([(x, y, .42 - .012 * k), (x + .01, y * 1.03, .42 - L * .5), (x - .03, y * 1.0, .42 - L)]), [.055, .045, .004], "bone", 6, 1, .8, .3)
        m.tube(np.array([(-.85, sd * .58, .50), (-.80, sd * .57, .22), (-.45, sd * .50, .05), (.2, sd * .36, .02), (.8, sd * .22, .05), (1.2, sd * .07, .10)]), [.10, .15, .15, .12, .10, .08], "bone", 9, 1, None, .2, squash=((0, 1, 0), .6), cap=True, ao=.8)
    return m.done(99, 0)
@plant(ko="흙기둥집", biome="waste", H=3.8, spacing=30, slope=18, scale=(.45, 1.3), weight=.25, far=320, view=2, collider="mesh")
def mound_spire(m, r):
    for k, (x, y, h, R) in enumerate(((0, 0, 3.8, .62), (.55, .25, 2.7, .42), (-.5, .35, 2.1, .40), (.1, -.6, 1.6, .38), (-.55, -.35, 1.0, .34), (.75, -.4, .8, .30))):
        t = np.linspace(0, 1, 15); q = np.c_[x * (1 - .35 * t) + .07 * np.sin(t * 7 + k), y * (1 - .35 * t) + .07 * np.cos(t * 6 + k), -.3 + (h + .3) * t]; ph = r.random(4) * 6
        m.tube(q, R * np.interp(t, [0, .08, .3, .7, .92, 1], [1.7, 1.25, .95, .6, .34, .05]), "clay", 24, 2, None, r.random(), lambda a, i: 1 + .13 * np.cos(a * 5 + ph[0] + i * .12) + .08 * np.cos(a * 8 + ph[1] - i * .2) + .06 * np.sin(i * 1.9 + ph[2] + np.cos(a * 2)), ao=np.interp(t, [0, .15, .5], [.5, .75, 1]))
    m.disc((0, 0, -.06), 1.6, "clay", [(.3, .14), (.6, .09), (1, 0)], n=20, rim=lambda a: 1 + .1 * np.sin(a * 5) + .06 * np.sin(a * 8), vr=(0, .8), wraps=4)
    return m.done(99, 0)
@plant(ko="간헐천구멍", biome="waste", H=.9, spacing=60, slope=8, scale=(.6, 1.5), weight=.06, far=320, view=1, flat=True, collider="mesh")
def geyser_vent(m, r):
    a0, a1 = r.random(2) * 6; rim = lambda a: 1 + .10 * np.sin(a * 3 + a0) + .07 * np.sin(a * 7 + a1) + .03 * np.sin(a * 13); pr = [(.10, -.35), (.13, -.10), (.15, .12), (.19, .235), (.235, .24), (.28, .19), (.33, .185), (.38, .125), (.47, .12), (.52, .07), (.63, .065), (.68, .03), (.83, .028), (.88, .005), (1, -.03)]
    m.disc((0, 0, 0), 2.6, "sinter", [(x, y * 1.15) for x, y in pr], n=48, rim=rim, vr=(0, 1.3), wraps=6, ao=np.array([.08, .2, .45, .8, 1, .85, .95, .8, .95, .8, .95, .85, .95, .85, .95]), dec=(0, 1)); m.disc((0, 0, -.9), .5, "sinter", [(0, 0), (1, .4)], n=12, wraps=2, ao=.04)
    for k in range(16): a = r.random() * TAU; q = r.uniform(.6, 2.2); m.disc((math.cos(a) * q, math.sin(a) * q, np.interp(q, [.6, 1, 1.4, 2.2], [.62, .34, .2, .06])), r.uniform(.07, .2), "sinter", [(0, .55), (.6, .42), (1, -.2)], n=8, wraps=1, vr=(0, .08), rim=lambda t: 1 + .15 * np.sin(t * 3 + a))
    return m.done(99, 0)
@plant(ko="소금결정", biome="waste", H=1.5, spacing=35, slope=25, scale=(.4, 1.5), weight=.2, far=224, view=1, collider="mesh")
def salt_cluster(m, r):
    for k in range(34): a = k * 2.4; q = .85 * (k / 34) ** .7; el = 1.45 - q * 1.05 + r.normal() * .12; L = (1.45 - 1.15 * q / .85) * r.uniform(.6, 1.1) + .16; m.crystal(ring_dir(a) * q * .75 - UP * .12, ring_dir(a + r.normal() * .4, el), L, L * r.uniform(.10, .17) + .02, 6 if k % 3 else 4, r.uniform(.12, .32), roll=r.random() * 6, sq=r.uniform(.6, 1))
    m.disc((0, 0, -.08), 1.0, "sinter", [(0, .2), (.5, .16), (.85, .07), (1, 0)], n=20, rim=lambda a: 1 + .12 * np.sin(a * 5) + .08 * np.sin(a * 8), vr=(0, .5), wraps=2)
    for k in range(0 if m.lod else 26): s_ = r.uniform(.03, .08); m.crystal(ring_dir(r.random() * TAU) * r.uniform(.5, 1.0) - UP * .02, unit(UP + r.normal(size=3) * .5), s_ * 2, s_, 4, .02, roll=r.random())
    return m.done(99, 0)
@plant(ko="절벽덩굴", biome="cliff", H=8, spacing=7, slope=90, scale=(.6, 1.3), weight=1, far=384, view=1, attach="wall_hang")
def cliff_vine(m, r):
    c = V3(0, 6, -3)
    for k in range(10):
        x = (k - 4.5) * .55; L = r.uniform(4, 7.8); n = 10; q = [V3(x, -.05, .15)]; dx = r.normal() * .1
        for i in range(n): dx = dx * .7 + r.normal() * .22; q.append(q[-1] + V3(dx, 0, -L / n)); q[-1][1] = -.07 - .06 * abs(math.sin(i * 1.7 + k))
        q = np.array(q); m.tube(q, np.linspace(.055, .012, n + 1) * r.uniform(.6, 1.2), "root", 5, 1, .8, ao=.75)
        for j in range(n): S = r.uniform(.8, 1.4); a = r.normal() * .75; tw = j % 2 == 1; m.blade(("twigA" if k % 3 else "twigC") if tw else "vine", q[j] - V3(0, .03, 0), unit(V3(math.sin(a), -.28, -math.cos(a) * .9)), V3(r.normal() * .35, -1, .3), S, S * (.95 if tw else .55), .35, .12, 3, 2, .5, .1, nrm=(c, .3), ao=(.65, 1), keep=True, tv=(0, 1) if tw else (1, 0))
    return m.done(8, .12, True, power=1.2)

# ---------- 만들기 ----------
def build(name, lod): f, k = PLANTS[name]; return f(Mesh(lod, k.get("keep", .42), hash_(name)), np.random.default_rng(hash_(name)))
def box_of(ms): P = np.concatenate([d["P"] for d in ms.values()]); return P.min(0), P.max(0)
def load(out, n):
    z = np.load(f"{out}/{n}/mesh.npz"); L = {}
    for k in z.files: i, m, a = k.split("_"); L.setdefault(int(i), {}).setdefault(m, {})[a] = z[k]
    return L
def do_mesh(out, names):
    tex = Tex(f"{out}/_atlas"); json.dump({n: k for n, (_, k) in PLANTS.items()}, open(f"{out}/plants.json", "w", encoding="utf8"))
    for n in names:
        L = [build(n, i) for i in (0, 1)]; os.makedirs(f"{out}/{n}", exist_ok=True); np.savez_compressed(f"{out}/{n}/mesh.npz", **{f"{i}_{k}_{a}": v.astype("i4" if a == "F" else "f4") for i, m in enumerate(L) for k, d in m.items() for a, v in d.items()})
        lo, hi = box_of(L[0]); print(f"{n:15s} LOD0 {tris(L[0]):6d}  LOD1 {tris(L[1]):5d}  크기 {(hi - lo).round(2)}  바닥 {lo[2]:.2f}", {k: len(d['F']) for k, d in L[0].items()}, flush=True)
        S = max(hi[2] - lo[2], np.hypot(hi[0] - lo[0], hi[1] - lo[1]) * .8) * 1.12; bg = np.linspace(.62, .42, 440)[:, None, None] * np.ones((440, 440, 3)); ims = []
        for m in L: v = view(m, tex, .5, .7 if PLANTS[n][1].get("flat") else .16, 440, 440, (0, (hi[2] + lo[2]) / 2, S), cap=2.5e6); ims.append(bg * (1 - v[..., 3:]) + v[..., :3] * v[..., 3:])
        im = Image.fromarray(u8(np.concatenate(ims, 1))); ImageDraw.Draw(im).text((6, 6), f"{n} {tris(L[0])} / {tris(L[1])}  {hi[2]:.1f}m", fill=(0, 0, 0)); im.save(f"{out}/{n}/preview.jpg", quality=90)
def do_far(out):
    """각 물건을 옆(또는 위)에서 찍어 판 1~2장으로 만든다. 색에는 가림만 들어 있고 빛은 없다."""
    J = []
    for n, (_, k) in PLANTS.items():                                                   # 크기만 먼저 재고 자리를 잡는다. 넘치면 모두 조금씩 줄인다
        lo, hi = box_of(load(out, n)[0]); lo[2] = lo[2] if "hang" in k.get("attach", "") else max(lo[2], -.1)
        for v in range(k["view"]):
            if k.get("flat"): J.append((n, v, hi[0] - lo[0], hi[1] - lo[1], 0, math.pi / 2, ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)))
            else: J.append((n, v, hi[v] - lo[v], hi[2] - lo[2], v * math.pi / 2, 0, ((lo[v] + hi[v]) / 2, (lo[2] + hi[2]) / 2)))
    f = 1.
    while True:
        Q, x, y, rowh = [], 0, 0, 0; sz = lambda j: [max(24, int(d * PLANTS[j[0]][1]["far"] * f / max(j[2], j[3]))) for d in j[2:4]]
        for j in sorted(J, key=lambda j: -sz(j)[1]):
            w, h = sz(j)
            if x + w + 8 > 2048: x, y, rowh = 0, y + rowh + 8, 0
            Q.append((j, x, y, w, h)); x += w + 8; rowh = max(rowh, h)
        if y + rowh <= 2048: break
        f *= .97
    tex = Tex(f"{out}/_atlas"); G = {}; print("far 배율", round(f, 2), flush=True)
    for (n, v, bw, bh, az, el, box), x, y, w, h in Q:
        s = h / bh if bh > bw else w / bw; G.setdefault(n, []).append((v, x, y, w, h, box, w / s, h / s, bool(PLANTS[n][1].get("flat")))); c = f"{out}/{n}/far{v}.png"; new = max(os.path.getmtime(q) for q in (f"{out}/{n}/mesh.npz", f"{out}/_atlas/flora_leaf_color.png"))
        if os.path.exists(c) and os.path.getmtime(c) > new and Image.open(c).size == (w, h): continue                   # 한 장마다 저장해 두고, 끊기면 이어서 한다
        im = view(load(out, n)[0], tex, az, el, w, h, (*box, h / s), 3, False, cap=5e6); al = np.clip(im[..., 3] * 1.55, 0, 1); al[0] = al[:, 0] = al[:, -1] = 0; Image.fromarray(u8(np.dstack([bleed(im[..., :3], np.where(al > .3, 1., 0.).astype("f4"), 5), al]))).save(c + ".tmp", "PNG"); os.replace(c + ".tmp", c); print(n, v, flush=True)
    del tex; A = Image.new("RGBA", (2048, 2048), (74, 68, 64, 0)); [A.paste(Image.open(f"{out}/{n}/far{v}.png"), (x, y)) for n, L in G.items() for v, x, y, *_ in L]; A.save(f"{out}/_atlas/flora_far_color.png")
    Z = V3(0, 0, 1)
    for n, L in G.items():
        at = PLANTS[n][1].get("attach", ""); wall, hang = at.startswith("wall"), "hang" in at; L.sort(key=lambda q: q[0]); L = L if len(L) > 1 or L[0][-1] or wall else L * 2; P, N, U, F, W = [], [], [], [], []; R1 = max(d["W"][:, 0].max() for d in load(out, n)[0].values()); K = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        for i, (v, x, y, w, h, box, bw, bh, flat) in enumerate(L):
            if flat: P += [(box[0] + a * bw / 2, box[1] + b * bh / 2, .03) for a, b in K]; N += [Z] * 4
            else: ax = V3(1, 0, 0) if i == 0 else V3(0, 1, 0); P += [ax * (box[0] + a * bw / 2) + Z * (box[1] + b * bh / 2) - V3(0, .15 * wall, 0) for a, b in K]; N += [unit(ax * a * .5 + Z * (.9 + .2 * b) - V3(0, .8 * wall, 0)) for a, b in K]
            U += [((x + (a > 0) * w) / 2048, 1 - (y + (b < 0) * h) / 2048) for a, b in K]; F += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]]; W += [[R1 * ((b > 0) != hang), 0, .5, 1] for a, b in K]
        np.savez(f"{out}/{n}/far.npz", P=np.array(P, "f4"), N=np.array(N, "f4"), UV=np.array(U, "f4"), F=np.array(F), W=np.array(W, "f4"))
def do_unity(out):
    import shutil
    D = os.path.join(HERE, "../../game/Assets/World/Props/gear/flora"); os.makedirs(f"{D}/_atlas", exist_ok=True); J = []; [shutil.copy(f"{out}/_atlas/{f}", f"{D}/_atlas") for f in os.listdir(f"{out}/_atlas")]
    for n, (_, k) in PLANTS.items():
        os.makedirs(f"{D}/{n}", exist_ok=True); shutil.copy(f"{out}/{n}/{n}.fbx", f"{D}/{n}"); L = load(out, n); lo, hi = box_of(L[0]); c = k.get("collider"); cap = c if isinstance(c, tuple) else (0, 0)
        J.append(dict(name=n, ko=k["ko"], biome=k["biome"], attach=k.get("attach", "ground"), spacing=k["spacing"], slopeMax=k["slope"], scaleMin=k["scale"][0], scaleMax=k["scale"][1], weight=k["weight"], detail=bool(k.get("detail")), height=round(float(hi[2] if hi[2] > .5 else hi[2] - lo[2]), 2), width=round(float(max(hi[:2] - lo[:2])), 2), tris=[tris(L[0]), tris(L[1]), len(np.load(f"{out}/{n}/far.npz")["F"])], lodScreen=[.30, .08, .006] if k["far"] >= 320 else [.18, .05, .008], collider="capsule" if isinstance(c, tuple) else c or "none", colliderRadius=cap[0], colliderHeight=cap[1]))
    note = "biome: jungle 정글, waste 황무지, water 물가, cliff 절벽. attach: ground 땅, hang 원점이 위(가지나 바위 턱에 매단다), wall 벽에 붙는다(앞 = Unity +Z, 벽은 -Z 쪽), wall_hang 원점이 절벽 위 턱이고 벽을 따라 내려온다(앞은 wall과 같다), water 원점이 물 표면, roll 바람에 구른다. spacing 같은 종 사이 최소 거리 m, slopeMax 도, weight 같은 곳에서 고르는 비율, detail 지형 디테일(풀)로도 심을 수 있는 것, lodScreen LODGroup 전환 높이, tris LOD 0·1·2"
    json.dump(dict(note=note, materials=dict(flora_bark="opaque", flora_earth="opaque", flora_leaf="cutout", flora_far="cutout"), plants=J), open(f"{D}/flora.json", "w", encoding="utf8"), ensure_ascii=False, indent=1); print(len(J), "종", round(sum(os.path.getsize(os.path.join(a, f)) for a, _, b in os.walk(D) for f in b if not f.endswith(".meta")) / 1e6, 1), "MB")
if __name__ == "__main__":
    out, what = sys.argv[1], sys.argv[2]
    if what == "mesh": do_mesh(out, sys.argv[3:] or list(PLANTS))
    elif what == "far": do_far(out)
    elif what == "unity": do_unity(out)
