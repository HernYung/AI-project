"""첫 원정의 목적지: 걸어 들어가는 개척선 앞머리와 신호 증폭기. 찢고 그을리는 방법과 재질은 wreck_ship.py의 것을 그대로 쓴다(그 파일은 고치지 않는다).
사용(빠른 줄): blender -b --python wreck_bow.py -- build E far cutf near amp     시안
              blender -b --python wreck_bow.py -- final E ...                   LOD 포함
원점은 땅 높이의 입구 가운데, 앞(+Y)이 뱃머리, 열린 단면은 -Y를 본다. 증폭기는 Amp(떼어 낼 몸), AmpLight, AmpWireOn(꽂힌 전선) / AmpMount(늘 있는 받침), AmpWireOff(빠진 전선)."""
import sys, os, math, importlib.util
import numpy as np
_s = importlib.util.spec_from_file_location("wreck_ship", os.path.join(os.path.dirname(os.path.abspath(__file__)), "wreck_ship.py")); ws = importlib.util.module_from_spec(_s); sys.modules["wreck_ship"] = ws; _s.loader.exec_module(ws)
import bpy
from wreck_ship import *
FL = 5.66; WALL = 16.80; AMP = np.array([2.02, WALL - .17, FL + 1.32]); LAST = 1e9
ws.EDGE = 1.9
P3 = lambda *a: np.array(a, float)
SIDE = 1                                                                                   # 길에서 먼저 보이는 옆면: 1=오른쪽(+X), -1=왼쪽. 이쪽 외판은 성하게 남긴다
for _n in ("stripe", "bow_tint"): ws.MATS.append(_n); ws.MI[_n] = len(ws.MATS) - 1
STRIPE = (.125, .026, .017); OCHRE, BLUE, RED, WHITE, CANVAS, TEAL, HAZ, ORANGE = range(8)
_mat = ws.material
def material(name, tint=(1, 1, 1), sat=1.0):
    """stripe: 외피에 칠한 줄(번호와 같은 식, 색만 다르다). bow_tint: 짐과 천의 색 한 장."""
    if name == "stripe":
        m = _mat("stencil"); m.name = "WR_stripe"
        for x in m.node_tree.nodes:
            for i in x.inputs:
                if i.type == "RGBA" and not i.is_linked and np.allclose(i.default_value[:3], (.50, .485, .44)): i.default_value = (*STRIPE, 1)
        return m
    if name == "bow_tint":
        m = _mat("kit_prop"); m.name = "WR_bow_tint"; N, K = m.node_tree.nodes, m.node_tree.links; t = [x for x in N if x.type == "TEX_IMAGE"]
        for x in t:
            if x.image.name.startswith("kit_prop_color"): x.image = ws.img("bow_tint_color")
            elif "_mask" in x.image.name: [K.remove(l) for l in list(x.outputs[0].links) + list(x.outputs[1].links)]
            elif "_normal" in x.image.name: [K.remove(l) for l in list(x.outputs[0].links)]
        for x in N:
            if x.type == "HUE_SAT": x.inputs["Saturation"].default_value = .74; x.inputs["Value"].default_value = .50
            if x.type == "NORMAL_MAP": x.inputs[1].default_value = (.5, .5, 1, 1)
            if x.type == "SEPARATE_COLOR" and not x.inputs[0].is_linked: x.inputs[0].default_value = (0, 0, 0, 1)
            if x.type == "MATH" and x.operation == "SUBTRACT" and not x.inputs[1].is_linked and not x.inputs[0].is_linked and x.outputs[0].is_linked and x.inputs[0].default_value == 1: x.inputs[1].default_value = .28
        return m
    return _mat(name, tint, sat)
ws.material = material
class CutS(Cut):
    """찢긴 단면. SIDE 쪽 외판은 덜 뜯기고 덜 휘어 매끈한 옆면이 남는다."""
    def calm(c, u): a = np.where(SIDE > 0, u, np.pi * 7.5 - np.abs(u)); return 1 - .85 * sst(13.0, 8.0, np.abs(a))
    def low(c, u): return Cut.low(c, u) * c.calm(u)
    def J(c, u): return Cut.J(c, u) - Cut.low(c, u) * (1 - c.calm(u)) - (hsh(np.floor(u / 1.7 + .3 * n1(u, c.seed)), c.seed + 2) - .5) * 1.5 * c.amp * (1 - c.calm(u)) * .8
    def push(c, P): return Cut.push(c, P) * c.calm(arc(P))[:, None]
    def soot(c, P): return Cut.soot(c, P) * (.45 + .55 * c.calm(arc(P)))
def onskin(g, F, sel, off, mat, W=None):
    """원래 자리에서 F < 0인 띠만 겉면에서 떠내 살짝 띄운 칠."""
    h = g.take(sel); a = h.X[..., :3].copy(); h.X[..., :3] = h.X[..., 13:16]; h.X[..., 13:16] = a; h = clip(refine(h, F, .02, .6, 3), F)
    if not len(h): return h
    a = h.X[..., :3].copy(); h.X[..., :3] = h.X[..., 13:16]; h.X[..., 13:16] = a; h.X[..., :3] += h.N * off; h.M[:] = MI[mat]; return h
_paint = ws.paint
def paint(text, skin, at, d, up, h, mat="stencil", italic=0):
    """줄무늬(#band)는 띠로 떠내고 번호는 그대로 쏘아 붙인다."""
    if text != "#band": return _paint(text, skin, at, d, up, h, mat, italic)
    o = skin.X[..., 13:16].mean(1); n = np.cross(*(skin.X[:, k, 13:16] - skin.X[:, 0, 13:16] for k in (1, 2))); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; sel = np.isin(skin.M, ws.HULLM) & (np.abs(o[:, 0]) > 3.2) & (np.abs(n[:, 0]) > .55) & (n[:, 0] * o[:, 0] > 0); y0, y1, z0, z1 = at
    F = lambda P: np.max([y0 - P[:, 1] + (P[:, 2] - z0) * .55, P[:, 1] - y1 + (P[:, 2] - z0) * .55, z0 - P[:, 2], P[:, 2] - z1], 0); b = onskin(skin, F, sel, .014, "stripe"); b.X[..., 11] = 1; return bits(b, 1.2) if len(b) else b
ws.paint = paint

# ================= 방: 휘고 떨어진 판, 그을음, 부러진 짐 =================
def boxF(c, e): c, e = P3(*c), P3(*e); return lambda P: np.max(np.abs(P - c) - e, 1)
def hinge(g, c, e, piv, ax, deg):
    """벽판 한 장을 네모나게 뜯어 경첩처럼 젖힌다. 반환: 남은 것, 젖힌 것."""
    F = boxF(c, e); g = refine(g, F, .05, .5, 4); a = clip(g, F); b = clip(g, lambda P: -F(P)); k = P3(*ax) * rad(deg); R = np.array(Matrix.Rotation(rad(deg), 4, Vector(ax))); m = T(*piv) @ R @ T(*(-P3(*piv)))
    a = mov(a, m, True); d = lambda P: P + np.stack([n3(P * 1.7, i) - .5 for i in (91, 92, 93)], 1) * .10
    return cat([b, rim(b, .045, .35)]), warp(cat([a, rim(a, .045, .35)]), d) if len(a) else a
def back(sx, y0, y1, z0, z1, q):
    """뜯긴 벽 뒤: 세로 보, 단열재, 관과 끊긴 전선."""
    x = sx * 3.98; L = []; n = P3(-sx, 0, 0); ys = np.linspace(y0 - .1, y1 + .1, max(2, int((y1 - y0) / .6) + 2))
    for y in ys: L.append(bar([(x - sx * .06, y, z0 - .2), (x - sx * .06, y, z1 + .2)], .10, .12, "edged", n, dent=.05, seed=int(y * 10)))
    zs = np.linspace(z0 - .2, z1 + .2, 3)
    for a, b in zip(ys[:-1], ys[1:]):
        for u, v in zip(zs[:-1], zs[1:]): L.append(pad(P3(x, a, u), P3(x, b, u), P3(x, b, v), P3(x, a, v), n, q, q.uniform() < .3))
    for i in range(3): z = z0 + (z1 - z0) * (.25 + .27 * i); L.append(beam([(x - sx * .16, y0 - .3, z), (x - sx * .16, (y0 + y1) / 2, z + .02), (x - sx * .16, y1 + .3, z)], (.022, .035, .018)[i], 0, ("burnt", "insul", "cable")[i], n=8))
    for i in range(5):
        y, z = q.uniform(y0, y1), q.uniform((z0 + z1) / 2, z1); ln = q.uniform(.5, 1.2); w = np.linspace(0, 1, 7); L.append(beam(np.stack([x - sx * (.14 + .55 * np.sqrt(w) * q.uniform(.4, 1)), y + w * q.normal() * .25, z - ln * w ** 1.6], 1), q.uniform(.008, .016), 0, "cable", n=5))
    return cat(L)
def snapped(k, z, seed):
    """부러진 가구: 밑동과 위쪽을 따로 돌려준다. 모양은 그대로 두고 부러진 자리만 들쭉날쭉하다."""
    g = load(k); c = g.P.mean(1); m = (c[:, 2] > .43) & (np.abs(c[:, 0]) < .33); g = cat([g.take(~m), tint(g.take(m), CANVAS, 1.7)]); f = lambda P: P[:, 2] - z - (n3(P * 9, seed) - .5) * .07; g = refine(g, f, .03, .08, 4); lo, up = clip(g, f), clip(g, lambda P: -f(P)); return cat([lo, rim(lo, .02, .2)]), cat([up, rim(up, .02, .2)])
def onfloor(g, x, y, r, sink=.0):
    c = g.P.reshape(-1, 3); c = (c.min(0) + c.max(0)) / 2; h = mov(g, E3(*r) @ T(*-c)); return mov(h, T(x, y, FL - h.P[..., 2].min() - sink))
def tint(g, sw, k=.95):
    """부품을 색 한 장의 한 칸에 앉힌다. k: 칸 하나가 덮는 길이(m)."""
    a = np.abs(np.cross(g.P[:, 1] - g.P[:, 0], g.P[:, 2] - g.P[:, 0])).argmax(1); lo, hi = g.P.min((0, 1)), g.P.max((0, 1)); e = np.maximum(hi - lo, k); c = (lo + hi) / 2; U = np.empty(g.P.shape[:2] + (2,))
    for i, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))): m = a == i; U[m, :, 0] = .5 + (g.P[m][..., u] - c[u]) / e[u] * .92; U[m, :, 1] = .5 + (g.P[m][..., v] - c[v]) / e[v] * .92
    g.X[..., 6] = (sw % 4 + np.clip(U[..., 0], .03, .97)) / 4; g.X[..., 7] = 1 - (sw // 4 + 1 - np.clip(U[..., 1], .03, .97)) / 2; g.M[:] = MI["bow_tint"]; return g
def case(l, w, h, sw, ribs=2):
    """짐 상자: 몸통과 뚜껑, 틈, 모서리 보강, 잠금쇠, 세로 골, 옆 손잡이."""
    c = min(l, w, h); W = (.12, .12, 0, 0); L = [tint(cbox((0, 0, h * .345), (l, w, h * .69), "paint", c * .05, W), sw), tint(cbox((0, 0, h * .87), (l, w, h * .26), "paint", c * .06, W), sw), cbox((0, 0, h * .715), (l * .97, w * .96, h * .06), "dark", .003, W)]; t = c * .15
    for x in (-1, 1):
        for y in (-1, 1): L += [cbox((x * (l / 2 - t * .42), y * (w / 2 - t * .42), z), (t, t, t * 1.15), "edged", c * .02, W) for z in (t * .56, h - t * .54)]
        L += [cbox((x * l * .27, -w / 2 - .010, h * .715), (.050, .026, min(.13, h * .34)), "steel", .004, W), cbox((x * l * .27, -w / 2 - .024, h * .715 - .012), (.030, .012, .055), "dark", .002, W)]
        y = np.linspace(-1, 1, 5) * w * .19; L.append(tube(np.stack([0 * y + x * l / 2 + x * np.array([.0, .034, .036, .034, .0]), y, 0 * y + h * .50], 1), .009, "cable", 6))
        for i in range(ribs): L += [tint(cbox(((i - (ribs - 1) / 2) * l * .30, x * (w / 2 + .006), h * .345), (l * .07, .024, h * .56), "paint", .005, W), sw)]
    return cat(L)
def sheet(f, nu, nv, sw):
    """천 한 장: f(u, v) -> 자리. 양면 재질."""
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij"); G = f(u, v); g = loft(G, False, "bow_tint", (.10, .18, 0, 0)); k = lambda q: np.concatenate([np.concatenate([np.stack([q[i, :-1], q[i, 1:], q[i + 1, 1:]], 1), np.stack([q[i, :-1], q[i + 1, 1:], q[i + 1, :-1]], 1)]) for i in range(nu - 1)]); a, b = k(u), k(v); g.X[..., 6] = (sw % 4 + .03 + .94 * a) / 4; g.X[..., 7] = 1 - (sw // 4 + .03 + .94 * b) / 2; return g
def duffel(sw):
    A = np.linspace(-1, 1, 9); r = .17 * (1 - np.abs(A) ** 5 * .55); g = lathe([(-.36, 0)] + [(x * .36, k) for x, k in zip(A, r)] + [(.36, 0)], "paint", 14, (.1, .15, 0, 0)); g = warp(g, lambda P: P * [1, 1.1, .78] + np.stack([n3(P * 6, i) - .5 for i in (21, 22, 23)], 1) * .06); return cat([tint(g, sw, .8)] + [tube(curve([(x, -.17, .02), (x, -.10, .15), (x, .05, .165), (x, .17, .03)], 5), .012, "cable", 6) for x in (-.15, .15)])
SUN = P3(.30, -.55, .70) / np.linalg.norm([.30, -.55, .70]); SPOT = P3(.95, 15.2, FL)
def beamF(P):
    """햇빛이 드는 구멍: 위층 바닥과 아래층 천장을 비스듬히 꿰뚫는다."""
    q = P - SPOT; k = q @ SUN; r = np.linalg.norm(q - k[:, None] * SUN, axis=1); return np.where(P[:, 2] > 8.2, .62 + (n3(P * 2.6, 71) - .5) * .55 - r, -1.)
_rooms = ws.rooms
def rooms(box, opens, extra, seed, lost=.08, skip=(), only=None, more=()):
    a, C, I_ = _rooms(box, opens, extra, seed, lost, skip, only, more); q = np.random.default_rng(5); g = a["FrontLow"]; g = refine(refine(g, lambda P: 0 * P[:, 0], .1, .75, 4), lambda P: np.maximum(0, P[:, 1] - 13.4), .1, .38, 2); X = []
    for c, e, piv, ax, deg in (((3.55, 13.75, 7.35), (.45, .62, .85), (3.55, 13.75, 6.50), (0, 1, 0), -27), ((-3.55, 12.9, 7.6), (.45, .70, .75), (-3.55, 12.9, 8.35), (0, 1, 0), -24), ((-3.55, 15.25, 6.9), (.45, .5, .7), (-3.55, 15.25, 6.2), (0, 1, 0), 21), ((-.75, 13.9, 8.78), (.85, .75, .28), (-.75, 14.65, 8.75), (1, 0, 0), 27)): g, b = hinge(g, c, e, piv, ax, deg); X.append(b)
    X += [back(1, 13.1, 14.4, 6.5, 8.2, q), back(-1, 12.2, 13.6, 6.85, 8.35, q), back(-1, 14.75, 15.75, 6.2, 7.6, q)]
    def bend(P):
        d = np.maximum(0, P[:, 1] - 11.4); up = sst(5.75, 6.5, P[:, 2]); near = 1 - np.exp(-(np.linalg.norm(P - AMP, axis=1) / .55) ** 4); A = (.30 * np.exp(-d / 2.4) + .085) * up * near + .028 * (1 - up); nz = [n3(P * .75, i) - .5 + .35 * (n3(P * 2.2, i + 5) - .5) for i in (41, 42, 43)]; Q = P.copy()
        Q[:, 0] += nz[0] * 2 * A; Q[:, 1] += nz[1] * 1.6 * A; Q[:, 2] += nz[2] * 1.2 * A - sst(8.2, 8.7, P[:, 2]) * .30 * np.exp(-d / 1.5) * (.4 + n3(P * .6, 47)); return Q
    g = warp(cat([g] + X), bend)
    # 짐칸과 의자: 떨어질 때 앞으로 쏠려 부러졌다
    rk = warp(load("rack"), lambda P: P + np.stack([.10 * np.sin(P[:, 2] * 1.6), .16 * (P[:, 2] / 2.3) ** 2, 0 * P[:, 0]], 1)); L = [mov(rk, T(-2.72, 14.35, FL - .02) @ E3(0, -19, 0) @ E3(0, 0, 84))]
    lo, up = snapped("chair", .44, 5); L += [mov(lo, T(2.95, 12.6, FL) @ E3(0, 0, 160)), onfloor(up, 2.35, 13.0, (-84, 8, 205), .02)]; lo, up = snapped("chair", .36, 9); L += [mov(lo, T(-.95, 14.5, FL) @ E3(0, 0, 175)), onfloor(up, -1.0, 15.45, (82, -14, 40), .02)]
    for a_, x, y, r, sk in ((case(.92, .58, .50, OCHRE), -1.85, 12.35, (15, -9, 32), .10), (case(.68, .44, .36, BLUE), -1.05, 13.1, (0, 0, 21), .0), (case(.50, .36, .30, RED, 1), -1.75, 13.55, (90, 0, 64), .0), (case(.80, .55, .62, WHITE), -2.55, 16.05, (0, 0, -8), .0), (case(.44, .30, .22, ORANGE, 1), 2.95, 16.25, (0, 0, 38), .0), (case(.42, .30, .26, TEAL, 1), -.62, 12.55, (-22, 12, 70), .03), (duffel(CANVAS), 1.75, 12.5, (8, 0, 28), .04), (duffel(TEAL), -.55, 16.35, (0, 6, 80), .0)): L.append(onfloor(a_, x, y, r, sk))
    L.append(mov(case(.52, .36, .30, OCHRE, 1), T(-2.5, 16.05, FL + .62) @ E3(0, 0, 17)))
    L.append(sheet(lambda u, v: np.stack([-1.92 - .35 * (1 - v) + .15 * np.sin(u * 17 + v * 2.5) * (.15 + v) + .05 * np.sin(u * 41 + 1) * v - .28 * v, 13.75 + 1.25 * u + .06 * np.sin(v * 7), FL + 1.62 - (1.18 + .16 * np.sin(u * 9) + .10 * np.sin(u * 23)) * v + .10 * np.sin(u * 3.1)], -1), 34, 10, CANVAS))      # 선반에 걸려 늘어진 덮개천
    for (x, y, z), ln, k in (((.3, 12.9, 8.62), .62, 1), ((-.5, 15.1, 8.6), .7, 2), ((1.75, 14.3, 8.62), .5, 3), ((-1.9, 15.9, 8.6), .8, 4), ((2.7, 12.7, 8.6), 1.4, 5), ((-2.4, 12.1, 8.5), 1.5, 6)):      # 천장에서 늘어진 전선: 처지고 끝이 말린다
        for j in range(4): w = q.normal(size=2) * .16; l = ln * (1.05 - .24 * j); L.append(tube(curve([(x + j * .04, y, z), (x + j * .04 + w[0] * .5, y + .05, z - l * .35), (x + w[0], y + w[1] * .6, z - l * .75), (x + w[0] * 1.6, y + w[1] * 1.2, z - l), (x + w[0] * 1.6 + .09 * (-1) ** j, y + w[1] * 1.7, z - l * .93)], 4), (.011, .008, .006, .0045)[j], "cable", 6))
    sag = lambda a, b, d, r: L.append(tube(curve([a, (P3(*a) * .75 + P3(*b) * .25) - [0, 0, d * .8], (P3(*a) + P3(*b)) / 2 - [0, 0, d], (P3(*a) * .25 + P3(*b) * .75) - [0, 0, d * .8], b], 5), r, "cable", 7)); sag((-2.9, 16.7, 8.3), (-.9, 16.5, 8.5), .42, .011); sag((.9, 16.6, 8.5), (3.1, 16.3, 8.35), .33, .009); sag((3.3, 13.0, 8.4), (3.35, 15.9, 8.4), .5, .012)
    for i in range(26):                                                                    # 바닥에 떨어진 판 조각과 끊긴 전선 토막
        x, y = q.uniform(-3.1, 3.1), 12.6 + 3.9 * q.uniform() ** 1.3
        if abs(x - 1.1) < .75 and y > 14: continue
        L.append(onfloor(shard(q, float(np.exp(q.normal(-1.9, .45)))), x, y, (q.normal() * 7, q.normal() * 7, q.uniform(0, 360)), .01))
        if i % 4 == 0: a_ = q.uniform(0, 6.28); L.append(tube(curve([(x + .22 * k * math.cos(a_ + .5 * k), y + .22 * k * math.sin(a_ + .5 * k), FL + .012) for k in range(4)], 5), .007, "cable", 6))
    for g_, x, y, r, z in ((load("ceiling"), 0, 0, 0, 0),): pl = clip(refine(g_, boxF((0, 0, 1.0), (.62, 1, .8)), .05, .4, 3), boxF((0, 0, 1.0), (.62, 1, .8))); pl = warp(cat([pl, rim(pl, .045, .3)]), lambda P: P + np.stack([0 * P[:, 0], .10 * np.sin(P[:, 0] * 2.2 + P[:, 2]), 0 * P[:, 0]], 1)); L.append(mov(pl, T(-1.55, 16.50, FL - .28) @ E3(-17, 0, 0) @ E3(0, 6, 0)))      # 천장에서 떨어져 벽에 기댄 판
    m_ = np.array(ws.lay()['machine.376']['m']); L.append(mov(refine(load('machine'), lambda P: 0 * P[:, 0], .1, .5, 3), T(.16, -.72, -.09) @ m_ @ E3(4, -3, 5)))      # 받침이 풀려 기운 공작 기계
    for sx, dg, gap in ((1, 0, .05), (-1, -4, .10)): L.append(mov(load("door_leaf"), T(sx * gap, 17.0, FL + (.03 if dg else 0)) @ E3(0, dg, 0) @ (np.eye(4) if sx > 0 else E3(0, 0, 180))))      # 문 한 짝이 틀에서 빠져 비스듬히 물렸다
    for x, z, r, y1, m in ((3.22, 8.35, .055, 13.6, "burnt"), (3.05, 8.45, .035, 14.9, "insul"), (-3.2, 8.42, .05, 14.2, "burnt")):                                                                    # 벽 위를 지나다 끊긴 배관
        L.append(beam([(x, 16.9, z), (x, y1 + 1, z), (x, y1 + .35, z - .02), (x - np.sign(x) * .10, y1 + .1, z - .12), (x - np.sign(x) * .26, y1 - .10, z - .34)], r, 0, m, n=12)); L.append(bar([(x, 16.0, z - .16), (x, 16.0, z + .3)], .06, .05, "steel", (0, 1, 0), holes=False))
    v_ = loft(np.array([[(x, 17.24, z) for x in np.linspace(-1.7, 1.7, 9)] for z in np.linspace(5.6, 8.6, 9)]), False, 'primer', (1, 0, 0, 0))      # 문틈 너머가 바깥으로 뚫려 보이지 않게
    fr = [tint(cbox((x, 16.80, FL + 1.25), (.13, .03, 2.4), "paint", .004), HAZ, .3) for x in (-1.24, 1.24)]      # 문틀의 빗금
    def dirty(g, soot):
        p = g.P.reshape(-1, 3); d = np.maximum(0, p[:, 1] - 11.3); nz = n3(p * .9, 51) * .65 + n3(p * 2.7, 52) * .35; s = 1.25 * np.exp(-d / 1.75) * np.clip(.15 + 1.5 * nz, 0, 1.2) + .42 * sst(.50, .70, n3(p * [1.1, 1.1, .55], 53) * .7 + n3(p * [4, 4, 1.3], 54) * .3) + .62 * sst(7.4, 8.7, p[:, 2] + (nz - .5) * 1.6) * (.35 + .65 * np.exp(-d / 4)) + .55 * np.exp(-(np.linalg.norm((p - AMP - P3(.5, 0, 1.05)) / [.9, .8, .5], axis=1)) ** 2) * (.35 + .9 * nz) + .4 * np.exp(-np.maximum(0, p[:, 2] - 5.7) / .22) * nz + .95 * np.exp(-(np.linalg.norm((p - P3(3.6, 13.6, 7.7)) / [1.3, .95, 1.4], axis=1)) ** 2)      # 찢긴 쪽에서 번진 그을음, 천장 밑 연기, 배선이 탄 자리
        g.X[..., 8] = np.clip(np.maximum(g.X[..., 8] * .7, (s * soot).reshape(-1, 3)), 0, .95); fl = np.exp(-np.maximum(0, p[:, 2] - FL) / .12) * (.18 + .62 * np.exp(-np.maximum(0, p[:, 1] - 13.4) / 1.2)); g.X[..., 9] = np.maximum(g.X[..., 9], fl.reshape(-1, 3)); return g
    g = cat([g, v_, *fr]); hole = lambda h: (lambda k: cat([k, rim(k, .045, .5)]))(clip(refine(h, beamF, .05, .3, 4), beamF)); a["FrontLow"] = dirty(hole(g), 1.0); a["FrontProps"] = dirty(cat(L), .55)
    if "FrontUp" in a: a["FrontUp"] = clip(refine(a["FrontUp"], beamF, .05, .35, 4), beamF)
    B = lambda x0, x1, y0, y1, z0, z1, m=np.eye(4): (np.array([[(x0, x1)[i & 1], (y0, y1)[i >> 1 & 1], (z0, z1)[i >> 2], 1] for i in range(8)], float) @ m.T)[:, :3]
    C = [B(-3.7, 3.7, 11.6, 17.0, 5.2, FL), B(-3.95, -3.35, 11.9, 17.2, 5.5, 8.7), B(3.35, 3.95, 11.9, 17.2, 5.5, 8.7), B(-3.9, 3.9, 16.78, 17.3, 5.5, 8.7), B(-3.9, 3.9, 12.3, 17.2, 8.62, 9.2), B(-1.17, 1.17, -.46, .46, 0, 2.3, T(-2.72, 14.35, FL) @ E3(0, -19, 0) @ E3(0, 0, 84)), B(-1.05, 1.05, -.6, .6, 0, 2.5, T(.16, -.72, -.09) @ m_ @ E3(4, -3, 5)), B(-.46, .46, -.29, .29, -.08, .5, T(-1.85, 12.35, FL) @ E3(12, -8, 32)), B(-.34, .34, -.22, .22, 0, .36, T(-1.05, 13.1, FL) @ E3(0, 0, 21)), B(-.4, .4, -.28, .28, 0, .92, T(-2.55, 16.05, FL) @ E3(0, 0, -8)), B(-.42, .42, -.42, .42, 0, .6, T(2.35, 13.0, FL)), B(-.42, .42, -.42, .42, 0, .55, T(-1.0, 15.45, FL))]      # 방 안 충돌은 상자 열두 개
    return a, C, [x for x in I_ if x[1] != "bunk"]
ws.rooms = rooms
_runs = ws.runs
def runs(*a, **k):
    """단면에서 늘어진 관과 전선 가운데 드나드는 길을 막는 것은 머리 위에서 끊는다."""
    g = _runs(*a, **k); f = lambda P: np.min([P[:, 0] + 2.6, 3.0 - P[:, 0], 8.25 + .5 * (n3(P * [2, 2, 0], 61) - .5) - P[:, 2], P[:, 2] - 5.3], 0); return clip(refine(g, f, .05, .25, 3), f)
ws.runs = runs

# ================= 신호 증폭기 =================
def lathe(pr, band, n=20, W=(.08, .06, 0, 0), mat="kit_detail"):
    """X축 둘레로 돌린 몸: pr=[(x, r)...]. 마디마다 모서리가 살아 있다."""
    A = np.linspace(0, 2 * np.pi, n + 1); T_, N_, U_ = [], [], []; s = 0
    for (x0, r0), (x1, r1) in zip(pr[:-1], pr[1:]):
        L = math.hypot(x1 - x0, r1 - r0)
        if L < 1e-6: continue
        nx, nr = -(r1 - r0) / L, (x1 - x0) / L
        for i in range(n):
            a, b = A[i], A[i + 1]; q = lambda x, r, t: (x, r * math.cos(t), r * math.sin(t)); m = lambda t: (nx, nr * math.cos(t), nr * math.sin(t)); R = max(r0, r1); f = [(q(x0, r0, a), m(a), (a * R, s)), (q(x1, r1, a), m(a), (a * R, s + L)), (q(x1, r1, b), m(b), (b * R, s + L)), (q(x0, r0, b), m(b), (b * R, s))]
            for t in ((0, 2, 1), (0, 3, 2)):
                v = [f[k] for k in t]
                if np.linalg.norm(np.cross(P3(*v[1][0]) - v[0][0], P3(*v[2][0]) - v[0][0])) < 1e-10: continue
                T_.append([k[0] for k in v]); N_.append([k[1] for k in v]); U_.append([k[2] for k in v])
        s += L
    U_ = np.array(U_); return soup(T_, np.array(N_), banduv(U_[..., 0], U_[..., 1], band), mat, W)
def cbox(c, e, band, ch=.004, W=(.08, .06, 0, 0)):
    """모서리를 깎은 상자."""
    e = P3(*e) / 2; V, T_ = {}, []
    import itertools
    pts = []
    for sg in itertools.product((-1, 1), repeat=3):
        for a in range(3): p = e - ch; p[a] = e[a]; pts.append(p * sg)
    bm = bmesh.new(); [bm.verts.new(p) for p in pts]; bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); T_ = np.array([[v.co[:] for v in f.verts] for f in bm.faces if len(f.verts) == 3]); bm.free(); g = soup(T_ + P3(*c)); a = np.abs(g.N[:, 0]).argmax(1); uv = np.empty(g.P.shape[:2] + (2,))
    for i, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))): m = a == i; q = T_[m]; uv[m] = banduv(q[..., u] + e[u], q[..., v] + e[v], band) if m.any() else uv[m]
    g.X[..., 6:8] = uv; g.M[:] = MI["kit_detail"]; g.X[..., 8:12] = W; return g
def rot(g, *r): return mov(g, E3(*r))
def bolt(p, d=(0, -1, 0), r=.007): g = lathe([(0, r), (.006, r), (.006, 0)], "steel", 6); q = np.array(Vector((1, 0, 0)).rotation_difference(Vector(d)).to_matrix().to_4x4()); return mov(g, T(*p) @ q)
def tube(p, r, mat="cable", n=10): return beam(np.array(p, float), r, 0, mat, n=n, W=(.1, .1, 0, 0))
def curve(P, n=14):
    """점들을 지나는 매끈한 선."""
    P = np.array(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); O = []
    for i in range(1, len(Q) - 2):
        for t in np.linspace(0, 1, n, endpoint=i == len(Q) - 3): O.append(.5 * (2 * Q[i] + (Q[i + 1] - Q[i - 1]) * t + (2 * Q[i - 1] - 5 * Q[i] + 4 * Q[i + 1] - Q[i + 2]) * t * t + (3 * Q[i] - Q[i - 1] - 3 * Q[i + 1] + Q[i + 2]) * t ** 3))
    return np.array(O)
def plug(p, d):
    """전선 끝의 꽂개: 조임 고리와 물림 턱."""
    g = cat([lathe([(-.034, .008), (-.030, .011), (-.012, .011), (-.012, .016), (.012, .016), (.014, .013), (.03, .013), (.03, 0)], "dark", 12), lathe([(-.004, .0175), (.004, .0175)], "steel", 12)]); return mov(g, T(*p) @ np.array(Vector((1, 0, 0)).rotation_difference(Vector(d)).to_matrix().to_4x4()))
SOCK = [((-.225, .012, .03), (-1, 0, 0)), ((-.225, -.016, -.03), (-1, 0, 0)), ((.225, 0, 0), (1, 0, 0))]; LENS = P3(.085, -.112, .0)
def amp_body():
    """팔뚝만 한 증폭기: 방열판을 두른 심, 양 끝 덮개, 앞쪽 회로함, 손잡이."""
    L = [lathe([(-.135, .058), (.135, .058)], "dark", 24)]
    for x in np.linspace(-.125, .02, 13): L.append(lathe([(x - .0022, .056), (x - .0022, .084), (x + .0022, .084), (x + .0022, .056)], "steel", 28, (.34, .10, 0, 0)))
    for s in (-1, 1): c = lathe([(.0, .055), (.0, .082), (.006, .088), (.044, .088), (.054, .078), (.054, .046), (.066, .046), (.070, .042), (.070, 0)], "paint" if s < 0 else "edged", 28); L.append(mov(c, T(s * .135, 0, 0) @ E3(0, 0, 0 if s > 0 else 180))); L += [bolt((s * .189, .066 * math.cos(a), .066 * math.sin(a)), (s, 0, 0), .006) for a in np.arange(6) * math.pi / 3 + .3]
    L.append(lathe([(.034, .056), (.034, .079), (.040, .083), (.128, .083), (.133, .079), (.133, .056)], "paint", 28))
    for a in (35, 145, 215, 325): c, s = math.cos(rad(a)) * .092, math.sin(rad(a)) * .092; L.append(tube([(-.14, c, s), (.0, c, s), (.14, c, s)], .0045, "burnt", 8))
    L += [cbox((.085, -.086, 0), (.086, .036, .092), "paint", .006), cbox((.085, -.106, 0), (.066, .006, .070), "dark", .002)] + [bolt((.085 + a * .037, -.104, b * .040), r=.004) for a in (-1, 1) for b in (-1, 1)] + [cbox((.085 + a, -.110, .026), (.010, .006, .010), "steel", .001) for a in (-.018, 0, .018)]
    r = lathe([(0, .010), (0, .019), (.007, .019), (.010, .016), (.010, .0125), (.004, .0125)], "steel", 20); L.append(mov(r, T(*(LENS + [0, .003, 0])) @ E3(0, 0, -90)))
    L += [tube(curve([(-.105, -.01, .086), (-.10, -.012, .122), (-.05, -.014, .134), (.05, -.014, .134), (.10, -.012, .122), (.105, -.01, .086)], 5), .0085, "cable", 10)] + [cbox((s * .105, -.01, .088), (.022, .026, .012), "steel", .002) for s in (-1, 1)]
    for p, d in SOCK: c = lathe([(-.022, .020), (0, .020), (0, .0165), (-.010, .0165)], "steel", 14); L.append(mov(c, T(*p) @ np.array(Vector((1, 0, 0)).rotation_difference(Vector(d)).to_matrix().to_4x4())))
    L += [tube(curve([(.05, -.075, -.045), (.02, -.09, -.06), (-.05, -.094, -.05), (-.12, -.09, -.03), (-.15, -.082, -.02)], 5), .005, "burnt", 7), tube(curve([(.05, -.075, -.036), (.0, -.093, -.040), (-.08, -.096, -.024), (-.15, -.084, -.008)], 5), .004, "cable", 7)]
    return cat(L)
def mount(open_=False):
    """벽 받침: 벽판, 두 팔, 반고리 물림쇠, 전선 상자. open_이면 물림쇠 위쪽이 젖혀져 있다."""
    L = [cbox((-.05, .169, .03), (.80, .014, .44), "paint", .004)] + [bolt((-.05 + a * .37, .160, .03 + b * .19), r=.009) for a in (-1, 0, 1) for b in (-1, 1)]      # 벽 덧판: 찢긴 벽 구멍을 덮는다
    L += [cbox((0, .158, 0), (.40, .016, .25), "edged", .004), cbox((0, .146, 0), (.30, .012, .10), "paint", .003)] + [bolt((a * .175, .150, b * .10), r=.010) for a in (-1, 1) for b in (-1, 1)]
    for x in (-.165, .165):
        L += [cbox((x, .125, 0), (.030, .055, .075), "paint", .004), cbox((x, .118, -.075), (.022, .075, .012), "edged", .002)]
        def arc_(a0, a1, piv=None, deg=0):
            A = np.radians(np.linspace(a0, a1, 12)); g = bar(np.stack([0 * A + x, np.cos(A) * .0965, np.sin(A) * .0965], 1), .028, .009, "edged", np.stack([0 * A, np.cos(A), np.sin(A)], 1), box=True, W=(.1, .08, 0, 0)); return g if not deg else mov(g, T(x, *piv) @ E3(deg, 0, 0) @ T(-x, -piv[0], -piv[1]))
        L += [arc_(-150, 30), arc_(30, 210, (.0965 * math.cos(rad(30)), .0965 * math.sin(rad(30))), -100) if open_ else arc_(30, 210)]
        L += [cbox((x, .0965 * math.cos(rad(30)), .0965 * math.sin(rad(30)) + .004), (.036, .022, .022), "dark", .003)] + ([] if open_ else [cbox((x, -.092, -.056), (.032, .020, .034), "dark", .003), bolt((x, -.102, -.056), r=.006)])
    return cat(L + [cbox((-.33, .130, -.02), (.11, .07, .15), "paint", .006), cbox((-.33, .092, -.02), (.085, .006, .12), "dark", .002)] + [bolt((-.33 + a * .043, .094, -.02 + b * .064), r=.004) for a in (-1, 1) for b in (-1, 1)])
ORG = [P3(-.33, .125, -.095), P3(-.30, .125, -.095), P3(.215, .15, -.115)]
def wires(on):
    L = []
    for i, ((p, d), o) in enumerate(zip(SOCK, ORG)):
        p, d = P3(*p), P3(*d); r = (.0085, .0065, .010)[i]; L.append(lathe([(-.01, .014), (.012, .014), (.012, .009)], "steel", 10) if False else mov(lathe([(0, .016), (.014, .016), (.014, 0)], "steel", 12), T(*o) @ E3(0, 90, 0)))
        if on: q = p + d * .034; L += [plug(p + d * .012, -d), tube(curve([p + d * .042, p + d * .085 + [0, .01, -.03], (o + p + d * .09) / 2 + [0, -.03, -.13 - .03 * i], o + [0, -.012, -.09], o], 7), r)]
        else: e = o + P3((-.10, .05, .06)[i], -.05 - .03 * i, (-.42, -.30, -.50)[i]); t = P3((-.5, .35, .3)[i], -.25, -1); t /= np.linalg.norm(t); L += [plug(e + t * .034, t), tube(curve([o, o + [0, -.012, -.07], (o + e) / 2 + [(.05, -.05, .03)[i], -.03, -.02], e - t * .03, e], 7), r)]
    return cat(L)

# ================= 배와 흙 =================
def ship_E():
    w = Wreck("WreckBow", Land(130, .5, 4, (0, 8))); bow = cat([thin(obj("Hull_bow"), .72), clip(thin(obj("Hull_mid"), .8), lambda P: 8.4 - P[:, 1])]); tower = thin(obj("Tower"), .66); global Mb, EX
    Mb = stand((0, 11.8, 5.6), (0, 0, .50), 0, -3.0, -4.0); D_ = [dent((-SIDE * 7, 27, 9), 2.4, (SIDE * 1.1, 0, 0)), dent((-SIDE * 5, 21, 14), 2.6, (0, 0, -.7)), dent((SIDE * 1.5, 33, 6), 3.2, (0, -.9, .5))]; EX = lambda P: P + sum(d(P) for d in D_) + np.stack([n3(P * .45, i) - .5 for i in (4, 5, 6)], 1) * .10; cb = CutS(11.6, -1, 37, .85, 1.4); cb.n = 16; cb.clear = 1; stump = Tear((0, 18.2, 16.4), (0, .15, 1), 7, .7); tg, tr = broken(backed(tower), [stump], None, .08, .65, 2.5)
    hull_piece(w, "Bow", bow, [cb], Mb, [11.4, 12.3, 13.2, 14.2, 15.3, 16.5], EX, (), 9, (3.8, 5.5, 12.4), (-3.8, 3.8, 10.0, 17.3, 5.2, 13.2), (.04), (("#band", (18.6, 25.6, 9.45, 10.05), None, None, 0), ("#band", (28.3, 32.0, 9.45, 10.05), None, None, 0), ("K7", (SIDE * 14, 22.6, 8.45), (-SIDE, 0, 0), PC, 1.15)), .13, (tg, tr, guts((0, 18.2, 16.6), PC, 2.4, 4, 26, 1.7), thin(thin(objs("Turret0_"), .85), .65)), skip=("bench", "crate", "toolwall", "monitors.385", "pallet", "locker.347", "door_leaf", "machine"))
    e = lambda L_: [(Mb @ np.array([*p, 1]))[:3] for p in L_]; w.eyes = e([(x, y, z) for x in (-2.6, -.9, .9, 2.6) for y in (11.5, 13, 14.5, 16) for z in (6.4, 7.3)]) + e([(x, 12.6, 10.9) for x in (-2, 2)]) + [(x, y, z) for x in (-5, 0, 5) for y in (-3, -8) for z in (1.7, 3)]
    F = w.land; F.rut((0, -46), (0, 2), 7.0, .55); F.flat += [(Mb, (-4.4, 4.4, 10.5, 20), 5.55)]; F.burn += [(0, -2, 8, .8)]; F.clods += [(-2, -3, 5, 26, 230, .9), (4, -5, 6, 20, 300, .8)]; w.small += [(1.2, -2.6, 1.9, 40), (-2.6, -1.6, 1.4, 22)]      # 평평하게 깎은 네모 안에만 흩는다: 그 밖의 땅 높이는 게임이 정한다
    w.marks += [("Entry", (0, -.6))]
    a = (Mb @ np.append(EX(AMP[None])[0], 1))[:3]; w.amp = a
    return w, dict(far=((-15, -25), (0, 6, 4.6), 30), cutf=((-.9, -4.6, 2.25), (.9, 5, 1.95), 23), near=(tuple(a + [-1.5, -3.3, .33]), tuple(a + [-.45, 0, .12]), 24), edge=((-3.4, -3.2, 2.0), (-5.2, .6, 3.0), 30), amp=(tuple(a + [-.28, -.95, .16]), tuple(a), 38), left=(tuple(a + [-.8, -2.9, .4]), tuple(a + [-5.2, -2.2, -.3]), 20), right=(tuple(a + [-4.2, -3.4, .3]), tuple(a + [1.4, -3.0, -.2]), 20), out=((1.6, -4.2, 2.2), (-3.0, 3, 3.4), 24), hero=((SIDE * 15.5, 18.5, 1.3), (0, 9.5, 3.9), 20), side=((SIDE * 15, -9, 1.9), (0, 7, 3.6), 22), path=((SIDE * 26, 24, 1.0), (0, 9, 4.2), 30), v60=((-SIDE * 15, -9, 1.9), (0, 7, 3.6), 22))
def put(name, g):
    M = T(*AT) @ Mb_R; o = build(name, mov(g, M)); return o
def dirt(land):
    """문턱을 넘어 밀려든 흙과 바깥 비탈: 게임 땅 재질을 입힐 따로 된 메시."""
    st = .14; xs, ys = np.arange(-8.5, 8.51, st), np.arange(-8, 6.01, st); X, Y = np.meshgrid(xs, ys, indexing="ij"); n = Mb[:3, 2]; o = (Mb @ np.array([0, 11.8, FL, 1]))[:3]; Zf = o[2] - ((X - o[0]) * n[0] + (Y - o[1]) * n[1]) / n[2]; Mi = np.linalg.inv(Mb); l = np.stack([X, Y, Zf, 1 + 0 * X], -1) @ Mi.T; lx, ly = l[..., 0], l[..., 1]; Q = np.stack([X, Y, 0 * X], -1); a, b, c = n3(Q * .8, 3), n3(Q * 2.4, 4), fbm(Q * 5, 6)
    end = 13.6 + 1.6 * (a - .5) + 1.0 * sst(1.2, 3.4, np.abs(lx)) + .7 * sst(0, -3, lx); t = .40 * (1 - sst(0, 1, (ly - 11.0) / (end - 11.0))) * (.72 + .55 * b) + .20 * np.exp(-((np.abs(lx) - 3.4) / .45) ** 2) * (1 - sst(end + .2, end + 1.6, ly)) - .05 - .12 * sst(end - .1, end + .5, ly) + (c - .5) * .11 * (ly < end + .3); d = np.hypot(np.maximum(0, np.abs(lx) - 3.45), np.maximum(0, 11.2 - ly)); L_ = land.at(X, Y); w = 1 - sst(0, 1, d / (5.2 + 1.6 * (a - .5))); H = L_ + (Zf + t - L_) * w + (c - .5) * .16 * (d > 0) * w - .05 * (w < .02); ok = (np.where(d > 0, H - L_ > -.03, t > -.12)) & ((np.abs(lx) < 3.55) | (ly < 11.6)) & (ly < 16)
    i = np.arange(X.size).reshape(X.shape); f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1); k = ok[:-1, :-1] & ok[1:, :-1] & ok[1:, 1:] & ok[:-1, 1:]; F = f[k]; u, inv = np.unique(F, return_inverse=True); V = np.stack([X, Y, H], -1).reshape(-1, 3)[u]; F = inv.reshape(-1, 4); T3 = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); q = np.random.default_rng(4); VV, FF = [V], [T3]
    P = mov(obj("Hull_bow"), Mb).P.reshape(-1, 3); yb = np.arange(6.6, P[:, 1].max(), .6); zb = np.array([P[np.abs(P[:, 1] - y) < .8][:, 2].min() for y in yb]); wb_ = np.array([np.abs(P[(np.abs(P[:, 1] - y) < .8) & (P[:, 2] < z + 1.25)][:, 0]).max() for y, z in zip(yb, zb)])      # 코 둘레로 밀려 올라온 흙둑: 게임 땅이 낮은 곳에서도 뱃바닥 밑이 비어 보이지 않게
    ol = np.concatenate([np.stack([sg * wb_, yb], 1) for sg in (-1, 1)] + [np.stack([np.linspace(-wb_[-1], wb_[-1], 14), np.full(14, yb[-1] + .3)], 1)]); gx, gy = np.meshgrid(np.arange(-14, 14.1, .42), np.arange(6.6, yb[-1] + 6.5, .42), indexing="ij"); Q2 = np.stack([gx, gy, 0 * gx], -1); d2 = np.min(np.hypot(gx[..., None] - ol[:, 0], gy[..., None] - ol[:, 1]), -1); ins = (np.abs(gx) < np.interp(gy, yb, wb_)) & (gy < yb[-1] + .3); d2 = np.where(ins, -d2, d2); H2 = np.interp(gy, yb, zb) + (.55 + 1.0 * n3(Q2 * .33, 21)) * sst(6.6, 10, gy) + (n3(Q2 * 1.3, 22) - .5) * .35 - .58 * np.maximum(0, d2 + .25) ** 1.05 - 1.1 * np.maximum(0, -d2 - .5) ** 1.3; H2 = np.minimum(H2, .5 + .5 * np.tanh(H2 - .5)); ok2 = (H2 > -3.8) & (d2 > -3.4)      # 배 밑으로 말려 내려가 끊긴 끝이 보이지 않는다
    i2 = np.arange(gx.size).reshape(gx.shape); f2 = np.stack([i2[:-1, :-1], i2[1:, :-1], i2[1:, 1:], i2[:-1, 1:]], -1); f2 = f2[ok2[:-1, :-1] & ok2[1:, :-1] & ok2[1:, 1:] & ok2[:-1, 1:]]; u2, v2 = np.unique(f2, return_inverse=True); v2 = v2.reshape(-1, 4); VV.append(np.stack([gx, gy, H2], -1).reshape(-1, 3)[u2]); FF.append(np.concatenate([v2[:, [0, 1, 2]], v2[:, [0, 2, 3]]]))
    for j in q.integers(0, len(V), 190):
        r_ = float(np.exp(q.normal(-3.0, .55))); p, g = rock(q, min(r_, .16)); VV.append(p + V[j] + [0, 0, r_ * .1]); FF.append(np.asarray(g))
    o = ground_mesh("WreckBow_Dirt", VV, FF, .85); ly = [o.data.uv_layers.new(name=k) for k in ("UVMap", "Detail", "Ground")]; vi = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get("vertex_index", vi); xy = np.concatenate(VV)[vi][:, :2]; [l.data.foreach_set("uv", u.reshape(-1).astype(np.float32)) for l, u in zip(ly, (xy / 2.5, xy / 2.0, np.tile([9., 0.], (len(vi), 1))))]; at = o.data.color_attributes["Wear"]; W = np.empty(len(o.data.vertices) * 4, np.float32); at.data.foreach_get("color", W); W = W.reshape(-1, 4); co = np.concatenate(VV); W[:, 0] = np.clip(.5 * np.exp(-((co[:, 1] + 1) / 3) ** 2) * n3(co * .9, 8), 0, 1); at.data.foreach_set("color", W.ravel()); return o
def shaft():
    """햇빛 줄기: 구멍에서 바닥까지 비스듬한 통. 게임에서는 더하는 재질을 입히고, Wear A가 위아래 끝의 옅어짐이다."""
    n = 20; A = np.linspace(0, 2 * np.pi, n + 1)[:-1]; a = np.cross(SUN, [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(SUN, a); K = (0, .12, .5, .85, 1); top = (8.75 - FL) / SUN[2]; R_ = np.array([[SPOT + SUN * k * top + (a * math.cos(t) + b * math.sin(t)) * (.60 - .08 * k) * (1 + .18 * (n1(np.array([t * 2.0]), 5)[0] - .5)) for t in A] for k in K]); g = loft(R_, True, "dead"); h = (g.P[..., 2] - FL) / 3.09; g.X[..., 11] = np.interp(h, (0, .15, .6, 1), (0, .6, 1, .8)); o = build("WreckBow_Shaft", mov(warp(g, EX), Mb)); m = bpy.data.materials.new("Shaft"); m.use_nodes = True; nt = m.node_tree; N, K_ = nt.nodes, nt.links; e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (1, .86, .62, 1); e.inputs[1].default_value = .8; tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5; vc = N.new("ShaderNodeVertexColor"); vc.layer_name = "Wear"; q = N.new("ShaderNodeMath"); q.operation = "SUBTRACT"; q.inputs[0].default_value = 1; K_.new(lw.outputs["Facing"], q.inputs[1]); u = N.new("ShaderNodeMath"); u.operation = "MULTIPLY"; K_.new(q.outputs[0], u.inputs[0]); K_.new(vc.outputs[1], u.inputs[1]); w = N.new("ShaderNodeMath"); w.operation = "MULTIPLY"; w.inputs[1].default_value = .06; K_.new(u.outputs[0], w.inputs[0]); K_.new(w.outputs[0], mx.inputs[0]); K_.new(tr.outputs[0], mx.inputs[1]); K_.new(e.outputs[0], mx.inputs[2]); K_.new(mx.outputs[0], N["Material Output"].inputs["Surface"]); m.surface_render_method = "BLENDED"; o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), np.int32)); o.visible_shadow = False; e_ = lambda p: (Mb @ np.append(EX(p[None])[0], 1))[:3]; a_, b_ = e_(SPOT + SUN * 3.75), e_(SPOT); mark('P_WreckBow_Sun', tuple(a_)); mark('P_WreckBow_SunSpot', tuple(b_)); l = bpy.data.objects.new('ShaftLight', bpy.data.lights.new('ShaftLight', 'SPOT')); l.data.energy = 900; l.data.color = (1, .87, .66); l.data.spot_size = .30; l.data.spot_blend = .35; l.data.shadow_soft_size = .03; l.location = a_; l.rotation_euler = Vector(b_ - a_).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(l); return o
_finish = Wreck.finish
def finish(s, final):
    global AT, Mb_R
    for _, g in s.L: m = g.M == MI["stripe"]; g.X[m, :, 10] += .15      # 줄무늬는 번호보다 더 벗겨졌다
    r = _finish(s, final)
    for o in bpy.data.objects:                                                             # 방 안은 땅 높이로 모래가 묻지 않는다: 흙은 Wear G가 맡는다
        if o.type == "MESH" and "_Front" in o.name and "Ground" in o.data.uv_layers: u = np.zeros(len(o.data.loops) * 2, np.float32); u[::2] = 9; o.data.uv_layers["Ground"].data.foreach_set("uv", u)
    AT = s.amp; Mb_R = np.eye(4); Mb_R[:3, :3] = Mb[:3, :3]
    put("WreckBow_Amp", amp_body()); put("WreckBow_AmpMount", mount()); put("WreckBow_AmpMountOpen", mount(True)).hide_render = True; put("WreckBow_AmpWireOn", wires(True)); put("WreckBow_AmpWireOff", wires(False)).hide_render = True
    ln = lathe([(0, .0135), (.004, .012), (.007, .007), (.008, 0)], "steel", 16); o = put("WreckBow_AmpLight", mov(ln, T(*(LENS + [0, -.001, 0])) @ E3(0, 0, -90))); o.data.materials.clear(); m = bpy.data.materials.new("AmpLight"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (.05, .30, 1, 1); b.inputs["Emission Strength"].default_value = 1.25; b.inputs["Base Color"].default_value = (.05, .16, .30, 1); o.data.materials.append(m); o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), np.int32))
    l = bpy.data.objects.new("AmpGlow", bpy.data.lights.new("AmpGlow", "POINT")); l.data.color = (.25, .58, 1); l.data.energy = 1.1; l.data.shadow_soft_size = .02; l.location = (Mb_R @ np.append(LENS + [0, -.05, 0], 1))[:3] + AT; bpy.context.scene.collection.objects.link(l); mark("P_WreckBow_Amp", tuple(AT)); shaft(); dirt(s.land); return r
Wreck.finish = finish
_stage, _shoot = ws.stage, ws.shoot
def stage(people, land):
    _stage(people, land); o = bpy.data.objects["WreckBow_Dirt"]; o.data.materials.clear(); o.data.materials.append(bpy.data.objects["GroundPreview"].data.materials[0])
def shoot(ship, cams, names):
    ws_low = bpy.data.objects["GroundPreview"]
    names = names or list(cams)
    for n in names:
        if n in cams and len(cams[n][0]) == 3 and n not in ("cutf", "near", "hero", "side"): c = cams[n]; _shoot(ship, {"near": c}, ["near"]); os.replace(f"{OUT}/shots/{ship}_near.jpg", f"{OUT}/shots/{ship}_{n}.jpg")
    _shoot(ship, {k: v for k, v in cams.items() if k in ("cutf", "near", "hero", "far", "side")}, [n for n in names if n in ("cutf", "near", "hero", "far", "side")] or ["none"])
    if "after" in names:
        for n, h in (("Amp", 1), ("AmpLight", 1), ("AmpWireOn", 1), ("AmpMount", 1), ("AmpMountOpen", 0), ("AmpWireOff", 0)): bpy.data.objects["WreckBow_" + n].hide_render = bool(h)
        bpy.data.objects["AmpGlow"].data.energy = 0; k_ = f"{OUT}/shots/{ship}_near"; os.path.exists(k_ + ".jpg") and os.replace(k_ + ".jpg", k_ + "0.jpg"); _shoot(ship, {"near": cams["amp"]}, ["near"]); os.replace(f"{OUT}/shots/{ship}_near.jpg", f"{OUT}/shots/{ship}_after.jpg"); os.path.exists(k_ + "0.jpg") and os.replace(k_ + "0.jpg", k_ + ".jpg")
ws.stage, ws.shoot, ws.ship_E = stage, shoot, ship_E
def export(out):
    """final로 지은 것을 게임용 FBX로: LOD0~2, 상자 충돌, 점. 방 안 짐은 LOD2가 없다(멀면 끈다)."""
    os.makedirs(out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=f"{OUT}/wreck_E.blend"); O = bpy.data.objects; scn = bpy.context.scene.collection; far = ("_FrontProps", "_tray_", "_monitors_")
    for o in list(O):
        if not o.name.startswith(("WreckBow_", "COL_", "P_")) or (o.name.endswith("_LOD2") and any(k in o.name for k in far)): O.remove(o)
    def shrink(o, name, k): c = o.copy(); c.data = o.data.copy(); c.name = name; scn.objects.link(c); m = c.modifiers.new("d", "DECIMATE"); m.ratio = k; bpy.context.view_layer.objects.active = c; bpy.ops.object.select_all(action="DESELECT"); c.hide_set(False); c.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); return c
    d = O["WreckBow_Dirt"]; at = d.data.color_attributes["Wear"]; w = np.empty(len(at.data) * 4, np.float32); at.data.foreach_get("color", w); w[1::4] = 0; w[2::4] = 0; at.data.foreach_set("color", w); shrink(d, "WreckBow_Dirt_LOD1", .4); shrink(d, "WreckBow_Dirt_LOD2", .12); c = shrink(d, "COL_WreckBow_Dirt", .16); c.data.materials.clear()
    r = O["COL_WreckBow_Rooms"]; V = np.array([r.matrix_world @ v.co for v in r.data.vertices]).reshape(-1, 8, 3); O.remove(r)
    for i, b in enumerate(V): o = ws.colmesh(f"COL_WreckBow_Box_{i}", [b])
    for o in O:
        o.hide_render = False; o.hide_set(False); o.select_set(True)
        if o.type == "MESH" and not o.name.startswith("COL_") and "_LOD" not in o.name and "Amp" not in o.name and "Shaft" not in o.name: o.name += "_LOD0"
    nt = lambda: {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH"}; a = nt(); f = out + "/wreck_bow.fbx"; bpy.ops.object.select_all(action="SELECT"); bpy.ops.export_scene.fbx(filepath=f, use_selection=True, mesh_smooth_type="OFF", use_tspace=False, path_mode="STRIP", bake_anim=False, colors_type="LINEAR", object_types={"MESH", "EMPTY"})
    mats = sorted({m.name for o in bpy.data.objects if o.type == "MESH" for m in o.data.materials if m}); pts = {o.name: [round(x, 3) for x in o.matrix_world.translation] for o in bpy.data.objects if o.type == "EMPTY"}; json.dump(dict(tris=a, mats=mats, points_blender=pts, base_paint_linear=ws.BASE), open(out + "/wreck_bow.json", "w"), indent=1)
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f, colors_type="LINEAR"); b = nt(); print("G FBX", round(os.path.getsize(f) / 1e6, 1), "MB", "다시 읽어 같음" if a == b else ("다름", {k: (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)})); [print("G", k, sum(v for n, v in a.items() if t(n))) for k, t in (("LOD0", lambda n: n.endswith("_LOD0")), ("LOD1", lambda n: n.endswith("_LOD1")), ("LOD2", lambda n: n.endswith("_LOD2")), ("증폭기", lambda n: "_Amp" in n), ("충돌", lambda n: n.startswith("COL_")))]; print("G 재질", mats); print("G 점", pts)
if __name__ == "__main__": a_ = sys.argv[sys.argv.index("--") + 1:]; export(a_[1]) if a_[0] == "export" else ws.main(a_)
