"""새 동면 크루의 머리카락: 두피에서 난 덩어리마다 한 줄기 흐름을 3차원으로 걸어가며 정하고(가르마 → 옆 → 중력, 얼굴과 어깨는 피한다), 가는 가닥 그림을 입힌 얇은 카드로 만든다.
좌표는 sculpt_loop의 얼굴 좌표(cm: x 왼쪽, y 앞, z 위). Unity URP Lit(알파 클립, 양면)에서 그대로 쓸 수 있는 그물 + 그림 한 장이다."""
import bpy, math, os, numpy as np
from mathutils import Vector as V
import crew_look as L
A = lambda *v: np.array(v, float); unit = L.unit; TEX = os.path.join(os.environ.get("TEMP", "."), "crew_hair_atlas2.png")
def atlas(path, n=2048, seed=5):
    """세로 띠 8칸. 0~3 촘촘, 4~5 보통, 6 성김, 7 잔머리. RGB = 가닥마다 다른 밝기, A = 가닥. 위(v=1)가 뿌리."""
    g = np.random.default_rng(seed); w = n // 8; C = np.full((n, n), .5, np.float32); Al = np.zeros((n, n), np.float32); y = np.linspace(0, 1, n); rows = np.arange(n)
    for b in range(8):
        for i in range((190, 190, 170, 160, 90, 70, 34, 9)[b]):
            x0 = g.uniform(.05, .95) if b > 5 else np.clip(g.normal(.5, .23), .04, .96); end = 1 - abs(g.normal(0, .13)) - (abs(x0 - .5) * .35 if b < 6 else g.uniform(0, .5)); cl = g.uniform(.2, .6) * (b < 6); x = x0 + (.5 + g.normal(0, .12) - x0) * cl * y ** 2.2 + g.normal(0, .012) * np.sin(y * g.uniform(4, 11) + g.uniform(0, 6)) * y; r = g.uniform(.6, 1.3) * np.clip((end - y) * 6, 0, 1) ** .6; v = np.clip(g.normal(.62, .17), .25, 1); px = x * w
            for d in range(-2, 4): q = np.floor(px).astype(int) + d; a = np.clip(r - np.abs(q + .5 - px) + .5, 0, 1); ok = (q > 1) & (q < w - 2) & (a > 0); R, Q = rows[ok], q[ok] + b * w; a = a[ok]; C[R, Q] = C[R, Q] * (1 - a) + v * a; Al[R, Q] = np.maximum(Al[R, Q], a)
    im = bpy.data.images.new("HairAtlas", n, n, alpha=True); im.pixels.foreach_set(np.dstack([C, C, C, Al])[::-1].astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
class Hair:
    def __init__(s, S, line, center=(0, -5.5, 2.5)):
        """line = 머리 선: {방위각(0 앞, 180 뒤): 위 각도}. 앞에서 뒤로 갈수록 낮아진다."""
        s.S, s.b, s.c, s.lz = S, L.surf(S), A(*center), line; s.eye = A(*S.body["eye"])
    def hl(s, az): return np.interp(np.abs(az), list(s.lz), list(s.lz.values())) + 1.3 * np.sin(np.radians(az) * 11 + 1) + .8 * np.sin(np.radians(az) * 29)
    def root(s, az, el):
        d = A(math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))); h = s.b.ray_cast(V(s.c + d * 30), V(-d)); return (A(*h[0]), -A(*h[1])) if h[0] is not None else (None, None)
    def near(s, p): l, n, *_ = s.b.find_nearest(V(p)); return A(*l), -A(*n)
    def scalp(s, k=1., part=None):
        """두피 색 칠 자리(머리 선 안쪽, 가장자리는 흐리게)."""
        D = s.S.P - s.c; el = np.degrees(np.arctan2(D[:, 2], np.hypot(D[:, 0], D[:, 1]))); az = np.degrees(np.arctan2(D[:, 0], D[:, 1])); w = np.clip((el - s.hl(az)) / 5 + .35, 0, 1) * (np.linalg.norm(D, axis=1) < 14); ear = np.clip(1.4 - np.linalg.norm((s.S.P * A(1, 1, 1) - A(0, -5.2, -1.4)) / A(99, 2.6, 3.6), axis=1), 0, 1) * (np.abs(s.S.P[:, 0]) > 6.6); w = w * (1 - np.clip(ear * 3, 0, 1)); w = w if part is None else w * (1 - .75 * np.clip(1.6 - np.abs(s.S.P[:, 0] - np.interp(s.S.P[:, 1], (-9, 3), (part[1], part[0]))) / .16, 0, 1) * (s.S.P[:, 1] > -8) * (s.S.P[:, 2] > 5)); a = s.S.body.data.attributes.get("scalp") or s.S.body.data.attributes.new("scalp", "FLOAT", "POINT"); a.data.foreach_set("value", (w * k).astype(np.float32))
    def walk(s, p, n, length, field, off, ds, stiff=.55, face=None):
        """p에서 시작해 field(점, 법선, 온 비율)가 가리키는 쪽으로 걷는다. off(t) = 겉면에서 뜨는 거리."""
        P = [p + n * .05]; m = max(4, int(length / ds)); v = unit(field(p, n, 0.))
        for i in range(m):
            t = (i + 1) / m; q, nn = s.near(P[-1]); d = field(P[-1], nn, t); v = unit(v * stiff + unit(d) * (1 - stiff)); x = P[-1] + v * ds; q, nn = s.near(x); h = (x - q) @ nn; o = off(t) + 1. * np.clip((-13.5 - x[2]) / 2, 0, 1)
            if h < o: x = x + nn * (o - h)
            if face is not None: x = face(x)
            P.append(x)
        return np.array(P)
    def cards(s, name, G, mat, rows=12, cross=3):
        """G = [(중심선, 겉 방향 점마다 또는 None, 너비, 그림 칸, 층)]. 한 카드 = rows×(cross-1) 네모."""
        P, F, U, K, n = [], [], [], [], 0; g = np.random.default_rng(3); js = np.linspace(-.5, .5, cross)
        for X, O, w, col, lay in G:
            X = X[np.unique((np.linspace(0, 1, min(rows + 1, len(X))) ** 1.35 * (len(X) - 1)).round().astype(int))]; m = len(X); T = unit(np.gradient(X, axis=0)); N = np.array([s.near(x)[1] for x in X]) if O is None else np.broadcast_to(O, X.shape)
            far = np.array([np.linalg.norm(x - s.near(x)[0]) for x in X]); R = X - A(0, -5, 0); R[:, 2] = 0; N = unit(N * np.exp(-far / 2.5)[:, None] + unit(R) * (1 - np.exp(-far / 2.5))[:, None] + 1e-6); B = unit(np.cross(T, N)); N = unit(np.cross(B, T)); tw = g.normal(0, .16); B = B * math.cos(tw) + N * math.sin(tw); t = np.linspace(0, 1, m); W = w * np.clip(.62 + t * 2.4, 0, 1) * np.clip(1.25 - t * .45, 0, 1); idn = g.random()
            for j in js: P.append(X + B * (W * j)[:, None] - N * (W * (2 * abs(j)) ** 2 * .10)[:, None]); U.append(np.stack([np.full(m, (col + .5 + j * .97) / 8), 1 - t], 1)); K.append(np.stack([t, np.full(m, idn), np.full(m, lay)], 1))
            for j in range(cross - 1): i = np.arange(m - 1); F.append(np.stack([n + j * m + i, n + (j + 1) * m + i, n + (j + 1) * m + i + 1, n + j * m + i + 1], 1))
            n += cross * m
        K = np.concatenate(K); F = np.concatenate(F); o = L.obj(s.S, name, np.concatenate(P), F, mat, UV=np.concatenate(U), soft=True, attr=dict(ht=K[:, 0], hid=K[:, 1], hlay=K[:, 2])); print("G", name, "카드", len(G), "삼각형", len(F) * 2, flush=True); return o
def material(color, tip, rough=.42, sheen=.7, name="Hair", fade=.05):
    if not os.path.exists(TEX): atlas(TEX)
    m, nt, b = L.mat(name); n = L.N(nt); im = bpy.data.images.load(TEX, check_existing=True); t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; val, al = t.outputs[0], t.outputs[1]
    c = n.mix(n.step(n.at("ht"), .15, 1.), (*L.lin(color), 1), (*L.lin(tip), 1)); c = n.mix(1., c, n("CombineColor", i_0=n.f("ADD", .35, n.f("MULTIPLY", val, 1.05)), i_1=n.f("ADD", .35, n.f("MULTIPLY", val, 1.05)), i_2=n.f("ADD", .35, n.f("MULTIPLY", val, 1.05))), "MULTIPLY"); c = n.mix(n.f("MULTIPLY", n.at("hid"), .35), c, (*L.lin(tip), 1)); nt.links.new(c, b.inputs["Base Color"]); nt.links.new(n.step(n.f("MULTIPLY", al, n.step(n.f("SUBTRACT", n.at("ht"), n.f("MULTIPLY", n.f("MULTIPLY", val, n.at("hlay")), fade * 1.6)), -.2 * fade, fade * .8, .0, 1)), .30, .62), b.inputs["Alpha"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .55 * sheen; b.inputs["Anisotropic"].default_value = .75; b.inputs["Anisotropic Rotation"].default_value = .25
    tg = nt.nodes.new("ShaderNodeTangent"); tg.direction_type = "UV_MAP"; nt.links.new(tg.outputs[0], b.inputs["Tangent"]); nt.links.new(n("Bump", i_0=.5, i_1=.0003, i_3=val), b.inputs["Normal"]); return m
def spread(n, g):
    """고르게 흩은 (방위각, 위쪽 비율)."""
    i = np.arange(n) + .5; return ((i * .61803398875) % 1) * 360 - 180 + g.normal(0, 2, n), (i / n + g.normal(0, .3 / n, n)).clip(0, 1)
# ---------- 긴 생머리 ----------
def long(S, m, line, part=(1.1, 0), n=430, length=(44, 52), seed=1, wave=(0, 9), vol=.55, facew=((6, 5.6), (2, 6.9), (-2, 7.1), (-6, 6.4), (-10, 5.2), (-16, 6.0)), end=0., tuck=1.3, tz=-6.8, baby=170, crown=.75):
    """part = (앞쪽 가르마의 x, 뒤쪽 x). facew = 높이마다 얼굴 옆선(머리카락은 이보다 바깥으로 흐른다)."""
    H = Hair(S, line); H.scalp(part=part); g = np.random.default_rng(seed); G = []; zz, xx = np.array(facew)[::-1].T
    def face(x): 
        k = np.interp(x[2], zz, xx) - .9 * max(0, -x[1]) ** 1.0 * .5
        if x[1] > -4 and abs(x[0]) < k and x[2] < 5.5: x = x + A(np.sign(x[0] or 1) * (k - abs(x[0])) * .5, 0, 0)
        return x
    for layer, cnt, w0 in ((0, int(n * .62), 1.55), (1, int(n * .80), 1.0), (2, int(n * .40), .55)):
        for az, u in list(zip(*spread(cnt, g))) + ([(a, q * .16) for a, q in zip(g.uniform(-74, 74, 230), g.random(230))] if layer else [(math.degrees(math.atan2(part[0] + g.normal(0, .12), y + 5.5)), None) for y in np.linspace(-9, 2.2, 90)]):
            hl = H.hl(az); lo, hi = math.sin(math.radians(hl)), 1.
            if u is None: q = np.linspace(-9, 2.2, 90)[g.integers(0, 90)]; h_ = H.b.ray_cast(V((np.interp(q, (-9, 3), (part[1], part[0])) + g.choice((-1, 1)) * g.uniform(.10, .30), q, 30)), V((0, 0, -1))); p, nn = A(*h_[0]), -A(*h_[1]); D_ = p - H.c; el = math.degrees(math.atan2(D_[2], math.hypot(D_[0], D_[1])))
            if u is None and el < H.hl(math.degrees(math.atan2(D_[0], D_[1]))) + 2: continue
            if u is None: pass       # 가르마 바로 옆 줄
            else: el = math.degrees(math.asin(np.clip(lo + (hi - lo) * (u ** (1. if layer else 1.25)), -1, .9999))); p, nn = H.root(az, el)
            if p is None: continue
            px = np.interp(p[1], (-9, 3), (part[1], part[0])); sg = 1 if p[0] > px else -1; Ln = g.uniform(*length) * (1 if p[1] < -3 else .92); ph = g.uniform(0, 6.28); lift = (.18, .42, .62)[layer] * vol / .55 + g.uniform(0, .18)
            az_ = abs(math.degrees(math.atan2(p[0] - H.c[0], p[1] - H.c[1]))); tk = tuck * (.12 if 26 < az_ < 62 and p[2] < 8.5 and p[1] > -3 else 1)          # 옆 앞머리 한 다발은 얼굴 옆으로 흘린다
            def field(x, no, t, sg=sg, p0=p, tk=tk):
                top = np.clip(((x - H.c) @ A(0, 0, 1) - 3.2) / 4.5, 0, 1); d = A(sg * (1.15 * top + .10), -.55 * top - .10 * (x[1] > -3), -1. + .55 * top); d = d + A(0, -tk * np.clip((x[1] - tz) / 3, 0, 1) * (1 - .55 * top), 0); d = d - no * (d @ no) * (top > 0.05); q = 6.28 * (t * Ln / wave[1]) + ph
                return unit(d) + wave[0] * A(math.sin(q) * abs(no[1]) + .3 * math.cos(q), math.cos(q) * .8, 0) + A(0, 0, 0)
            X = H.walk(p, nn, Ln, field, lambda t, cr=crown * float(np.clip((p[2] - 6.5) / 3, 0, 1)) * (1 - math.exp(-abs(p[0] - px) / 1.2)): lift * min(1, t * 9 + .25) + cr * min(1, t * 14) * math.exp(-t * 3), .8, face=face); nr = float(np.clip(abs(p[0] - px) / 2.2, .30, 1)); nr = min(nr, float(np.clip((el - hl) / 9, .30, 1))) if abs(az) < 75 else nr; nr = nr * (.62 if abs(az) < 80 and el - hl < 9 else 1); G.append((X, None, w0 * nr * g.uniform(.8, 1.2), int(g.integers(0, 4) if layer < 2 and nr > .6 else g.integers(3, 7)), float(abs(az) < 80 and el - hl < 9)))
    for az, q in zip(g.uniform(-80, 80, baby), g.random(baby)):          # 잔머리: 머리 선에서 난 가늘고 짧은 털
        p, nn = H.root(az, H.hl(az) - 1.5 + 5 * q)
        if p is None: continue
        sg = 1 if p[0] > part[0] else -1; ph = g.normal(0, .35, 3)
        X = H.walk(p, nn, g.uniform(2.5, 7) if abs(az) < 45 else g.uniform(5, 13), lambda x, no, t: unit(A(sg * (.9 - .5 * t) + ph[0], -.7 + ph[1] + .3 * t, .25 - 1.1 * t + ph[2])), lambda t: .06 + .35 * t * abs(ph[1]), .6); G.append((X, None, g.uniform(.25, .5), 7, 0.))
    return H.cards("Hair", G, m, rows=17)
# ---------- 짧은 머리 ----------
def short(S, m, line, n=950, top=(3.4, 5.0), side=1.25, sweep=(-.55, .75), seed=2, up=.75):
    """위는 길게 앞·옆으로 쓸어 넘기고, 옆과 뒤는 짧게 깎아 두피 색으로 이어진다. sweep = (옆, 앞) 흐름."""
    H = Hair(S, line); H.scalp(); g = np.random.default_rng(seed); G = []
    R = list(zip(*spread(n, g))) + [(a, q * .55) for a, q in zip(*spread(int(n * 2.4), g))] + list(zip(g.uniform(-180, 180, n // 4), g.uniform(.80, 1, n // 4)))
    for az, u in R:
        hl = H.hl(az); lo = math.sin(math.radians(hl)); el = math.degrees(math.asin(np.clip(lo + (1 - lo) * u, -1, .9999))); p, nn = H.root(az, el)
        if p is None: continue
        k = float(np.clip((p[2] - 4.3 - .6 * (abs(az) > 120)) / 3.4, 0, 1)); k = k * k * (3 - 2 * k); front = np.clip((p[1] + 3) / 5, 0, 1); Ln = (side + (g.uniform(*top) - side) * k) * g.uniform(.85, 1.1)
        def field(x, no, t, k=k, front=front, ph=g.normal(0, .16)):
            T = A(sweep[0] + ph, sweep[1] * (1 - .4 * front), .1) * k + A(np.sign(x[0]) * .05, -.45, -1.) * (1 - k); T = T - no * (T @ no); return unit(T) + no * (up * (1 - .45 * min(1, abs(p[0]) / 6)) * (1.25 - t) * (.15 + .85 * k) * (1 + .5 * front))
        X = H.walk(p, nn, Ln, field, lambda t: .015 + .11 * k, .28 if k > .2 else .2, stiff=.45); G.append((X, None, (1.2 * k + .38 * (1 - k)) * g.uniform(.8, 1.2), int(g.integers(0, 5)) if k > .3 else int(g.integers(3, 7)), .3))
    return H.cards("Hair", G, m, rows=6)
