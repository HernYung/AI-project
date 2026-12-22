"""거점 생산 기계 9종(갈래 base). 1 = 1m, 앞 = +X, 원점 = 바닥 가운데. 움직임은 motion_kit json.
사용: gb.sh machines2_build.py 출력뿌리 [크기, 0이면 굽지 않은 색칠 점토, -1이면 구운 것은 두고 동작만 다시 쓰기] [이름,…|all] [보기,…|-] [동작,…(film으로 그릴 것)]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear_kit import *
import gear_kit as gk, motion_kit as mk
from base_machines_build import loft, slab, bt, rect, ram, foot, rad, tube, lug, console, helix, _mesh
from mathutils import Euler
V = Vector; Z = V((0, 0, 1)); X = V((1, 0, 0)); Y = V((0, 1, 0)); TINY = .01
sk.PAL.update(rock=((84, 72, 60), .9, 0, 0, .5), leaf=((128, 172, 78), .65, 0, 0, .06), leaf2=((98, 150, 70), .65, 0, 0, .06))

# ---------- 모양 보조 ----------
def lathe(P, m, n=40, b=.008, c=(0, 0, 0), ax="z"):
    """닫힌 옆모습 [(반지름, 높이)]을 축 둘레로 돌린다."""
    bm = bmesh.new(); c = V(c); R = []
    for k in range(n):
        a = 2 * math.pi * k / n; e = (math.cos(a), math.sin(a)); R.append([bm.verts.new(c + (V((r * e[0], r * e[1], h)) if ax == "z" else V((h, r * e[0], r * e[1])) if ax == "x" else V((r * e[1], h, r * e[0])))) for r, h in P])
    for A, B in zip(R, R[1:] + R[:1]):
        for k in range(len(P)): j = (k + 1) % len(P); bm.faces.new((A[k], A[j], B[j], B[k]))
    return _mesh(bm, b, m)
def xf(i, M):
    """i번째 뒤로 만든 조각들을 옮긴다."""
    for o in sk.OBJ[i:]:
        o.data.transform(M)
        if M.determinant() < 0: o.data.flip_normals()
def about(c, ax, deg): return Matrix.Translation(V(c)) @ Matrix.Rotation(math.radians(deg), 4, V(ax)) @ Matrix.Translation(-V(c))
def chunk(c, r, seed, m="rock", n=1):
    """깨진 돌 덩이."""
    q = random.Random(seed); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=n, radius=r)
    for v in bm.verts: v.co *= q.uniform(.72, 1.15)
    bmesh.ops.scale(bm, vec=(q.uniform(.8, 1.2), q.uniform(.8, 1.2), q.uniform(.7, 1)), verts=bm.verts); bmesh.ops.translate(bm, vec=V(c), verts=bm.verts); return _mesh(bm, 0, m)
def dot(c, r, m):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r); bmesh.ops.translate(bm, vec=V(c), verts=bm.verts); return _mesh(bm, 0, m)
def shrink(i, c):
    """쉴 때 보이지 않아야 하는 것(쇳물 줄기 등): 1/100로 줄여 둔다. 동작에서 scale 100으로 키운다."""
    xf(i, Matrix.Translation(V(c)) @ Matrix.Scale(TINY, 4) @ Matrix.Translation(-V(c)))
def screen(c, u, v, w, h, k=4):
    c, u, v = V(c), V(u).normalized(), V(v).normalized(); n = u.cross(v); slab(c - n * .05, u, v, rect(w + .07, h + .07, .035), .05, "shell", .012); slab(c, u, v, rect(w, h, .015), .006, "rubber", 0); q = random.Random(round(w * 977 + h * 131)); e = c + n * .006
    for j in range(k): l = w * q.uniform(.22, .55); slab(e + v * h * (.36 - .72 * j / max(1, k - 1)) - u * (w * .44 - l / 2), u, v, rect(l, h * .035, .002), .003, "EmitCoil", 0)
    for j in range(5): l = h * q.uniform(.15, .6); slab(e + u * w * (.16 + .065 * j) - v * (h * .38 - l / 2), u, v, rect(w * .035, l, .002), .003, "EmitCoil", 0)

# ---------- 움직임 보조 ----------
def ax(i, K): return [(round(t, 3), tuple(round(v, 4) if j == i else 0 for j in range(3))) for t, v in K]
def RX(*K): return dict(rot=ax(0, K))
def RY(*K): return dict(rot=ax(1, K))
def RZ(*K): return dict(rot=ax(2, K))
def PX(*K): return dict(pos=ax(0, K))
def PY(*K): return dict(pos=ax(1, K))
def PZ(*K): return dict(pos=ax(2, K))
def spin(i, T, turns): return dict(rot=ax(i, [(0, 0), (T, 360 * turns)]), ease="linear")
def SC(*K): return dict(scale=[(t, (s,) * 3 if not isinstance(s, tuple) else s) for t, s in K])
def many(*D): o = {}; [o.update(d) for d in D]; return o
def at(K, t): return mk.value([(a, (b, 0, 0)) for a, b in K], t, "smooth", (0, 0, 0)).x
def dense(L, f, step=.12):
    """f(t)를 촘촘히 떠서 직선으로 잇는 키로. 실린더처럼 다른 부품에 꼭 맞아야 하는 것."""
    n = max(2, round(L / step)); return [(round(L * k / n, 3), f(L * k / n)) for k in range(n + 1)]
def slim(K, e=1e-4):
    """안 변하는 구간의 가운데 키를 뺀다."""
    o = [K[0]]
    for a, b, c in zip(K, K[1:], K[2:]):
        if max(abs(p - q) for p, q in zip(a[1], b[1])) > e or max(abs(p - q) for p, q in zip(c[1], b[1])) > e: o.append(b)
    return o + [K[-1]]
def ramkeys(L, base, tip, fn, axis=1):
    """base에 핀으로 걸린 실린더 몸통(회전)과 그 자식 봉(길이)의 키. fn(t) = 그 순간 봉 끝 자리. axis 1이면 XZ 평면, 0이면 YZ 평면."""
    b, p0 = V(base), V(tip); d0 = (p0 - b).normalized(); l0 = (p0 - b).length; g = lambda d: math.degrees(math.atan2(d.x, d.z) if axis == 1 else math.atan2(-d.y, d.z)); ro, po = [], []
    for t, q in dense(L, lambda t: V(fn(t))): d = q - b; a = (g(d) - g(d0) + 180) % 360 - 180; ro.append((t, tuple(round(a, 3) if j == axis else 0 for j in range(3)))); po.append((t, tuple(round(v, 4) for v in d0 * (d.length - l0))))
    return dict(rot=slim(ro), ease="linear"), dict(pos=slim(po), ease="linear")
class Rig:
    """부품의 그 순간 행렬(만든 좌표)."""
    def __init__(s, piv, par): s.piv, s.par = piv, par
    def M(s, tr, n, t):
        if n is None or n == "Frame": return Matrix()
        q = s.par.get(n); c = tr.get(n, {}); e = c.get("ease", "smooth"); g = lambda k, r: mk.value(c.get(k), t, e, r); o = V(s.piv[n]) - V(s.piv.get(q, (0, 0, 0))); return s.M(tr, q, t) @ Matrix.Translation(o + g("pos", (0, 0, 0))) @ Euler([math.radians(v) for v in g("rot", (0, 0, 0))]).to_matrix().to_4x4() @ Matrix.Diagonal((*g("scale", (1, 1, 1)), 1))
    def P(s, tr, n, t, p): return s.M(tr, n, t) @ (V(p) - V(s.piv[n]))

# ---------- 물건: 각 함수는 (부품들, finish 인자, 동작)을 돌려준다 ----------
def smelter():
    PV = V((-.10, 0, 1.75)); CX = 1.20; LIP = V((.78, 0, 1.09))
    loft([(.08, .98, 1.26, .30, -.42, 0), (.20, .98, 1.26, .30, -.42, 0)], "dark"); o = loft([(.15, .95, 1.30, .30, -.42, 0), (.42, .95, 1.30, .30, -.42, 0), (.58, .78, 1.12, .24, -.42, 0)], "shell", .03); cut(o, [box((-.12, 0, .60), (.95, 1.30, .22), 0)]); [foot(x, y, .2, .2) for x in (-1.2, .3) for y in (-1.0, 1.0)]
    box((-.12, 0, .46), (.93, 1.28, .06), 0, m="rubber"); [box((-.12, y, .55), (.95, .035, .07), .004, m="gun") for y in np.linspace(-.55, .55, 9)]; box((-.12, 0, .50), (.05, 1.28, .05), 0, m="gun")
    for s in (-1, 1):
        y = s * 1.04; slab((0, y, 0), X, Z, [(-1.05, .46), (.42, .46), (.30, .95), (.20, 1.90), (.02, 2.06), (-.30, 2.10), (-.36, 2.60), (-.16, 3.05), (-.06, 3.50), (-.44, 3.55), (-.66, 2.70), (-.70, 1.60), (-.95, .95)], .18, "dark", .025, True)
        slab((0, s * 1.15, 0), X, Z, [(-.88, .56), (.28, .56), (.18, 1.02), (.12, 1.36), (-.32, 1.36), (-.60, 1.10), (-.80, .90)], .07, "shell", .02, True); [bt((x, s * 1.185, z), Y * s, .026) for x, z in ((-.76, .64), (.18, .66), (.06, 1.28), (-.30, 1.27))]; slab((0, s * 1.15, 0), X, Z, [(-.60, 2.10), (-.42, 2.16), (-.42, 2.62), (-.22, 3.06), (-.18, 3.22), (-.42, 3.22), (-.60, 2.70)], .07, "shell", .02, True)
        cyl((PV.x, s * .93, PV.z), (PV.x, s * 1.17, PV.z), .27, 36, .02, m="gun"); [bt(V((PV.x, s * 1.17, PV.z)) + V((math.cos(a), 0, math.sin(a))) * .215, Y * s, .018) for a in np.arange(0, 6.2, math.pi / 4)]
        box((-.62, s * 1.36, .36), (.34, .20, .40), .03, m="dark"); cyl((-.62, s * 1.24, .60), (-.62, s * 1.48, .60), .05, 16, .006, m="steel"); [slab((-.62, s * y1, .52), X, Z, [(-.12, 0), (.12, 0), (.07, .14), (-.07, .14)], .035, "gun", .008, True) for y1 in (1.265, 1.455)]
        hose([(-.85, s * 1.30, .42), (-1.10, s * 1.32, .50), (-1.12, s * 1.12, 1.10), (-.72, s * 1.10, 1.70)], .032)
    poly([(-.48, 3.28), (.24, 3.28), (.34, 3.38), (.34, 3.56), (.14, 3.72), (-.36, 3.72), (-.52, 3.58)], -1.18, 1.18, .035, m="shell"); [poly([(-.52, 3.24), (.28, 3.24), (.39, 3.36), (.39, 3.58), (.16, 3.77), (-.38, 3.77), (-.57, 3.60)], y - .07, y + .07, .02, m="dark") for y in (-1.10, -.52, .52, 1.10)]
    box((.352, 0, 3.47), (.03, .56, .08), .008, m="dark"); box((.370, 0, 3.47), (.012, .46, .035), 0, m="EmitCoil"); [box((-.10, y, 3.26), (.30, .22, .04), .01, m="dark") for y in (-.8, .8)]; [box((-.10, y, 3.238), (.24, .16, .012), 0, m="EmitWhite") for y in (-.8, .8)]
    # 틀 돌림판 받침
    loft([(.05, .46, .46, .18, CX, 0), (.30, .46, .46, .18, CX, 0), (.38, .34, .34, .14, CX, 0)], "shell", .02); box((.62, 0, .18), (.5, .5, .18), .02, m="dark"); cyl((CX, 0, .36), (CX, 0, .46), .28, 32, .01, m="dark")
    console((.98, -1.02, .98), .40, .28, .6); poly([(.70, .02), (1.0, .02), (.98, .94), (.78, .94)], -1.14, -.90, .02, m="dark"); box((.82, -1.02, .04), (.46, .40, .08), .02, m="gun"); hose([(.72, -1.02, .3), (.55, -1.0, .10), (.35, -.95, .20)], .03)
    parts = [part("Frame")]
    # 도가니
    c = (PV.x, 0, 0); lathe([(.02, 1.00), (.40, 1.00), (.50, 1.08), (.60, 1.40), (.66, 1.80), (.70, 2.18), (.70, 2.24), (.60, 2.24), (.585, 2.05), (.52, 1.55), (.40, 1.25), (.02, 1.22)], "dark", 48, .012, c)
    lathe([(.60, 1.60), (.745, 1.60), (.765, 1.64), (.775, 1.86), (.755, 1.90), (.60, 1.90)], "gun", 48, .01, c); cyl((PV.x, 0, .96), (PV.x, 0, 1.04), .26, 24, .02, m="gun")
    for k in range(8):                                                                    # 어깨 장갑 여덟 쪽과 아래 방열 갈비
        a = k * 45 + 22.5; d = rad(a); u = Z.cross(d); n = (d + Z * -.10).normalized(); v = n.cross(u)
        slab(V(c) + d * .672 + Z * 2.075, u, v, cham(-.235, .235, -.135, .135, .05), .085, "shell", .02, bolts=.018, inset=.07)
        for e in (-12, 0, 12): dd = rad(a + e); slab(V(c), dd, Z, [(.40, 1.06), (.54, 1.06), (.66, 1.36), (.70, 1.60), (.60, 1.60), (.50, 1.36)], .032, "gun", 0, True)
        q = rad(k * 45); slab(V(c) + q * .588 + Z * 1.36, Z.cross(q), Z + q * .2, rect(.045, .30, .01), .012, "EmitAmber", 0)
    o = slab((0, 0, 0), X, Z, [(.42, 1.96), (.60, 1.94), (.86, 2.16), (.88, 2.27), (.42, 2.30)], .34, "gun", .015, True); cut(o, [slab((0, 0, 0), X, Z, [(.36, 2.12), (.60, 2.12), (.95, 2.22), (.95, 2.5), (.36, 2.5)], .20, "rubber", 0, True)]); o = slab((0, 0, 0), X, Z, [(.44, 2.09), (.62, 2.10), (.87, 2.205), (.87, 2.235), (.62, 2.15), (.44, 2.14)], .19, "copper", 0, True)
    for s in (-1, 1):
        cyl((PV.x, s * .68, PV.z), (PV.x, s * .94, PV.z), .20, 28, .015, m="dark"); cyl((PV.x, s * .9, PV.z), (PV.x, s * 1.31, PV.z), .11, 24, .008, m="steel"); slab((PV.x, s * 1.255, PV.z), X, Z, [(-.55, -.21), (-.44, -.23), (.10, -.17), (.18, 0), (.10, .17), (-.06, .17), (-.54, -.04)], .07, "shell", .018, True); cyl((PV.x, s * 1.28, PV.z), (PV.x, s * 1.325, PV.z), .085, 6, .006, m="steel"); cyl((PV.x - .46, s * 1.24, PV.z - .12), (PV.x - .46, s * 1.44, PV.z - .12), .045, 16, .005, m="steel")
    parts.append(part("Crucible")); cyl((PV.x, 0, 2.02), (PV.x, 0, 2.05), .57, 40, m="EmitAmber"); [chunk(V(c) + rad(a) * r + Z * 2.045, .07, k, "dark") for k, (a, r) in enumerate(((40, .3), (170, .38), (260, .25), (310, .43)))]; parts.append(part("Melt"))
    B0, T0 = V((-.62, 0, .60)), PV + V((-.46, 0, -.12)); d = (T0 - B0).normalized()
    for s in (-1, 1): e = Y * s * 1.36; cyl(B0 + e - d * .05, B0 + e + d * .60, .082, 24, .008, m="dark"); cyl(B0 + e + d * .56, B0 + e + d * .64, .098, 24, .008, m="gun"); cyl(B0 + e - Y * .06, B0 + e + Y * .06, .085, 20, .006, m="gun"); slab(B0 + e + Y * s * .078 + d * .28, X * -s, d, rect(.10, .30, .02), .015, "shell", .005)
    parts.append(part("RamBody"))
    for s in (-1, 1): e = Y * s * 1.36; cyl(B0 + e + d * .12, T0 + e, .045, 16, m="steel"); cyl(T0 + e - Y * .055, T0 + e + Y * .055, .08, 20, .006, m="gun")
    parts.append(part("RamRod"))
    # 전극 머리
    loft([(3.02, .20, .34, .09, -.10, 0), (3.10, .26, .42, .11, -.10, 0), (3.20, .26, .42, .11, -.10, 0)], "gun", .015); [cyl((-.10, y, 3.12), (-.10, y, 4.02), .042, 16, m="steel") for y in (-.32, .32)]; box((-.10, 0, 4.04), (.16, .80, .08), .02, m="shell")
    for a in (90, 210, 330): e = V(c) + rad(a) * .22; cyl(e + Z * 2.86, e + Z * 3.05, .115, 20, .01, m="shell"); cyl(e + Z * 2.62, e + Z * 2.90, .072, 20, .004, m="dark"); cyl(e + Z * 2.56, e + Z * 2.63, .045, 16, r2=.07, m="EmitAmber"); hose([e + Z * 3.18, e + Z * 3.24 + rad(a) * .1], .04)
    parts.append(part("Electrodes"))
    # 돌림판: 거푸집 여섯
    C = V((CX, 0, 0)); cyl(C + Z * .45, C + Z * .54, .62, 48, .012, m="dark"); lathe([(.57, .44), (.65, .44), (.66, .48), (.66, .54), (.57, .56)], "gun", 48, .008, C); cyl(C + Z * .52, C + Z * .64, .16, 24, .015, m="shell"); [bt(C + rad(a) * .11 + Z * .64, Z, .014) for a in range(30, 390, 60)]
    for k in range(6):
        i = len(sk.OBJ); o = loft([(.53, .16, .145, .035, .42, 0), (.66, .15, .13, .03, .42, 0)], "gun" if k % 3 else "shell", .012); cut(o, [loft([(.60, .10, .075, .02, .42, 0), (.70, .115, .09, .02, .42, 0)], "rubber", 0)])
        if k % 3: loft([(.60, .10, .075, .02, .42, 0), (.645, .105, .08, .02, .42, 0)], "steel", .006)
        else: box((.42, 0, .603), (.19, .14, .004), 0, m="rubber")
        xf(i, Matrix.Translation(C) @ Matrix.Rotation(math.radians(60 * k + 180), 4, "Z"))
    parts.append(part("Moulds"))
    for n, s in (("IngotA", -1), ("IngotB", 1)): loft([(.555, .098, .072, .02, CX + s * .42, 0), (.595, .104, .079, .02, CX + s * .42, 0)], "EmitAmber", 0); parts.append(part(n))
    i = len(sk.OBJ); cyl(LIP - Z * .46, LIP - Z * .20, .030, 14, r2=.033, m="EmitAmber"); cyl(LIP - Z * .20, LIP + Z * .03, .033, 14, r2=.062, m="EmitAmber"); shrink(i, LIP); parts.append(part("Stream"))
    piv = dict(Crucible=PV, Melt=(PV.x, 0, 2.04), RamBody=B0, RamRod=T0, Electrodes=(-.10, 0, 3.1), Moulds=(CX, 0, .5), IngotA=(CX - .42, 0, .555), IngotB=(CX + .42, 0, .555), Stream=LIP); par = dict(Melt="Crucible", RamRod="RamBody", IngotA="Moulds", IngotB="Moulds"); R = Rig(piv, par)
    def clip(L, tilt, **t):
        tr = dict(Crucible=dict(rot=ax(1, tilt)), **t); tr["RamBody"], tr["RamRod"] = ramkeys(L, B0, T0, lambda q: R.P(tr, "Crucible", q, T0)); return tr
    tw = lambda o: [(o, 0), (o + 1.0, 0), (o + 1.3, -3), (o + 2.8, 60), (o + 3.4, 66), (o + 3.9, 63), (o + 5.1, -3), (o + 5.45, 0)]; H = 5.5; T2 = tw(0) + tw(H)
    el = lambda o: [(o, -.60), (o + .3, -.57), (o + .5, -.60), (o + 1.1, .02), (o + 1.25, 0), (o + 4.9, 0), (o + 5.45, -.62)]; st = lambda o: [(o + 2.5, 1), (o + 2.72, (90, 90, 100)), (o + 3.2, (115, 115, 102)), (o + 3.75, (80, 80, 100)), (o + 4.0, (12, 12, 100)), (o + 4.05, 1)]
    ml = [(0, 0), (1.3, 0), (2.8, -30), (3.9, -32), (5.1, 0)]; md = [(0, 0), (1.3, 0), (2.8, -.16), (3.9, -.30), (5.1, -.30), (5.45, 0)]; dbl = lambda K: K + [(t + H, v) for t, v in K[1:]]; msc = [(0, 1), (1.3, 1), (2.8, .97), (3.9, .90), (5.1, .90), (5.45, 1)]
    work = clip(11, T2, Electrodes=PZ(*el(0), *el(H)[0:], (11, -.60)), Melt=many(RY(*dbl(ml)), PZ(*dbl(md)), SC(*dbl(msc))), Stream=SC(*st(0), *st(H)), Moulds=RZ((0, 0), (4.3, 0), (5.2, 183), (5.4, 180), (9.8, 180), (10.7, 363), (10.9, 360)),
                IngotA=PZ((0, 0), (2.7, 0), (3.9, .062), (7.0, .062), (10.0, 0)), IngotB=PZ((0, .062), (1.5, .062), (4.5, 0), (H + 2.7, 0), (H + 3.9, .062)))
    M = dict(Idle=dict(length=4.0, loop=True, tracks=clip(4, [(0, 0), (1.3, .8), (2.7, -.6), (4, 0)], Electrodes=PZ((0, -.60), (.9, -.565), (1.2, -.60), (2.6, -.58), (4, -.60)), Melt=PZ((0, 0), (2, .012), (4, 0))), events=[(.9, "flash"), (2.6, "flash")]),
             Work=dict(length=11.0, loop=True, tracks=work, events=[(.3, "flash"), (2.75, "steam"), (3.0, "spark"), (5.2, "thud"), (H + .3, "flash"), (H + 2.75, "steam"), (H + 3.0, "spark"), (10.7, "thud")]),
             Start=dict(length=3.6, loop=False, tracks=clip(3.6, [(0, 0), (.5, 0), (1.1, 7), (1.7, -4), (2.2, 1), (2.6, 0)], Electrodes=PZ((0, 0), (1.9, 0), (2.8, -.62), (3.0, -.58), (3.2, -.60)), Moulds=RZ((0, 0), (.2, 0), (.6, 14), (1.2, -2), (1.5, 0)), Melt=PZ((0, -.10), (1.8, -.10), (3.6, 0))), events=[(.1, "beep"), (2.8, "flash"), (3.1, "spark")]),
             Break=dict(length=3.2, loop=False, tracks=clip(3.2, [(0, 0), (.25, -6), (.9, 78), (1.15, 66), (1.5, 74), (1.9, 70), (2.3, 71)], Electrodes=many(PZ((0, 0), (.3, .02), (1.0, -.10), (1.1, -.05), (1.25, -.08)), RX((0, 0), (.3, 0), (1.0, 5), (1.2, 3), (1.5, 4))), Melt=many(RY((0, 0), (.9, -30)), PZ((0, 0), (.4, 0), (2.2, -.42)), SC((0, 1), (.9, .95), (2.2, .75))), Stream=SC((0, 1), (.7, 1), (.9, (170, 170, 105)), (1.8, (110, 110, 105)), (2.6, (10, 10, 105)), (2.7, 1)), Moulds=many(RZ((0, 0), (.8, 0), (1.6, 23), (2.2, 25)), RY((0, 0), (.9, 0), (1.05, 1.5), (1.3, 1)))), events=[(.2, "spark"), (.9, "thud"), (1.0, "flash"), (1.1, "steam")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(Melt=(0, 0, 7), Electrodes=(0, 5, 0), Moulds=(6, 0, 0), RamBody=(0, 9, 0), RamRod=(0, 13, 0), Crucible=(-6, 0, 0)), points=dict(Use=(1.35, -1.05, 0), Out=(CX + .42, 0, .68), In=(-.1, 0, 2.3), Fx=(.78, 0, .68))), M

def assembler_arm():
    BX = -.12; SY = -.98; S = V((BX, SY, 1.24)); L1, L2, LT = .62, .56, .32; A0, B0 = 112.0, -8.0; TOP = .90
    pt = lambda a, l: V((0, math.cos(math.radians(a)) * l, math.sin(math.radians(a)) * l)); E = S + pt(A0, L1); W = E + pt(B0, L2)
    # 작업대: 가운데가 앞으로 나온 두꺼운 판, 양 끝 기둥발
    o = slab((0, 0, TOP - .14), X, Y, [(-1.02, -1.42), (-.90, -1.52), (.40, -1.52), (.50, -1.42), (.50, -.62), (.66, -.44), (.66, .44), (.50, .62), (.50, 1.42), (.40, 1.52), (-.72, 1.52), (-.80, 1.42), (-.80, -.46), (-1.02, -.60)], .14, "shell", .025); cut(o, [cyl((BX, 0, .5), (BX, 0, 1.2), .30, 40)])
    tube((BX, 0, .44), (BX, 0, TOP + .012), .345, .285, "dark", 40, .008); cyl((BX, 0, .44), (BX, 0, .50), .30, 32, m="rubber"); box((-.12, 0, .70), (1.05, 2.7, .13), .02, m="dark")
    for s in (-1, 1):
        loft([(.05, .46, .30, .12, -.15, s * 1.10), (.16, .46, .30, .12, -.15, s * 1.10), (.30, .34, .22, .09, -.15, s * 1.10), (.66, .42, .32, .11, -.15, s * 1.10)], "dark", .02); slab((-.15, s * 1.40, .42), X * -s, Z, [(-.26, -.24), (.26, -.24), (.36, .20), (-.36, .20)], .05, "shell", .018, bolts=.02, inset=.08); slab((.24, s * 1.10, .40), Y, Z, [(-.18, -.20), (.18, -.20), (.25, .22), (-.25, .22)], .05, "shell", .018, bolts=.018, inset=.07)
        [foot(x, s * 1.10 + y, .1, .10) for x in (-.5, .2) for y in (-.17, .17)]
    loft([(.10, .34, .52, .14, -.10, 0), (.62, .34, .52, .14, -.10, 0)], "shell", .02); box((.245, 0, .38), (.04, .70, .34), .01, m="rubber"); [box((.262, 0, z), (.05, .68, .03), 0, (0, .5, 0), m="gun") for z in np.linspace(.25, .51, 6)]; box((-.10, 0, .16), (.6, 2.0, .12), .015, m="dark")
    slab((.66, 0, .83), Y, Z, rect(.62, .10, .02), .02, "gun", .006); [box((.684, y, .83), (.012, .10, .035), .002, m="EmitCoil" if abs(y) < .1 else "hazard") for y in (-.2, 0, .2)]
    console((.60, .98, 1.10), .36, .24, .7); poly([(.38, .72), (.58, .72), (.58, 1.02), (.46, 1.06)], .88, 1.08, .02, m="dark")
    # 부품 급송기(뒤 왼쪽): 피스가 솟는 구멍과 비스듬한 재고통
    F = V((BX - .66, SY, 0)); cyl(F + Z * (TOP - .02), F + Z * (TOP + .022), .19, 32, .008, m="dark"); cyl(F + Z * TOP, F + Z * (TOP + .026), .14, 32, m="rubber"); [slab(F + rad(a) * .155 + Z * TOP, rad(a), Z, [(-.03, 0), (.03, 0), (.03, .06), (-.015, .06)], .05, "steel", .004, True) for a in (45, 135, 225, 315)]
    poly([(-1.28, .30), (-1.02, .20), (-1.02, .98), (-1.06, 1.34), (-1.32, 1.34)], SY - .30, SY + .30, .03, m="shell"); slab((-1.33, SY, .86), -Y, Z, rect(.40, .62, .06), .03, "paint2", .012, bolts=.018, inset=.06); box((-1.17, SY, 1.35), (.22, .50, .04), .01, m="dark"); [cyl((-1.17, SY + y, 1.35), (-1.17, SY + y, 1.42), .07, 16, .01, m="steel") for y in (-.14, .14)]; box((-1.016, SY, 1.16), (.012, .30, .035), .002, m="EmitCoil")
    # 뒤 등 막대와 전선
    for s in (-1, 1): slab((0, s * .52, 0), X, Z, [(-.80, .74), (-.66, .74), (-.70, 1.45), (-.60, 1.92), (-.40, 2.06), (-.40, 2.16), (-.66, 2.08), (-.80, 1.50)], .10, "dark", .015, True)
    poly([(-.62, 2.02), (-.28, 2.12), (-.28, 2.18), (-.62, 2.16)], -.66, .66, .015, m="shell"); slab((-.44, 0, 2.062), Y, X + Z * .3, rect(1.0, .10, .02), -.02, "EmitWhite", 0)
    for s in (-1, 1): cyl((BX, s * abs(SY), TOP - .02), (BX, s * abs(SY), TOP + .07), .27, 36, .015, m="dark"); [bt(V((BX, s * abs(SY), TOP + .07)) + rad(a) * .235, Z, .014) for a in range(0, 360, 45)]
    parts = [part("Frame")]
    cyl((BX, 0, TOP - .30), (BX, 0, TOP + .02), .21, 32, .008, m="gun"); cyl((BX, 0, TOP - .02), (BX, 0, TOP + .03), .278, 40, .008, m="steel"); lathe([(.225, TOP + .02), (.25, TOP + .02), (.25, TOP + .036), (.225, TOP + .036)], "EmitCoil", 40, 0, (BX, 0, 0)); [slab(V((BX, 0, TOP + .03)) + rad(a) * .16, rad(a), Z, [(-.04, 0), (.05, 0), (.05, .03), (-.02, .06), (-.04, .06)], .05, "dark", .005, True) for a in (45, 135, 225, 315)]; parts.append(part("Fixture"))
    def robo(p, weld):
        i = len(sk.OBJ); M = about((BX, 0, 0), Z, 180) if weld else Matrix(); out = []
        def end(n): xf(i, M); out.append(part(n))
        c = V((BX, SY, 0)); hub = lambda q, w, r: (cyl(q - X * w, q + X * w, r, 28, .01, m="dark"), [cyl(q + X * s * (w - .004), q + X * s * (w + .018), r * .62, 6, .004, m="steel") for s in (-1, 1)])
        cyl(c + Z * .965, c + Z * 1.06, .215, 36, .012, m="gun"); cyl(c + Z * 1.045, c + Z * 1.055, .219, 36, m="EmitCoil"); [slab(c + X * s * .145, Y, Z, [(-.20, 1.05), (.17, 1.05), (.12, 1.30), (.05, 1.36), (-.07, 1.36), (-.15, 1.28)], .065, "shell", .016, True) for s in (-1, 1)]; loft([(1.05, .10, .14, .03, c.x, c.y - .16), (1.26, .09, .10, .03, c.x, c.y - .20)], "dark", .012); end(p + "Yaw")
        u = pt(A0, 1); v = X.cross(u); hub(S, .19, .09); slab(S, u, v, [(-.09, -.09), (.16, -.12), (L1 - .10, -.085), (L1 - .06, .075), (.14, .12), (-.09, .09)], .13, "dark", .015, True); [slab(S + X * s * .078, u, v, [(.10, -.10), (L1 - .16, -.075), (L1 - .13, .05), (.12, .09)], .045, "shell", .014, True) for s in (-1, 1)]; ram(S + v * .13 + u * .05, S + v * .11 + u * (L1 - .07), .036, .6); end(p + "Upper")
        u = pt(B0, 1); v = X.cross(u); hub(E, .155, .082); slab(E, u, v, [(-.18, -.06), (-.13, .09), (.10, .115), (L2 - .06, .055), (L2 - .02, -.045), (.10, -.085), (-.13, -.09)], .15, "shell", .02, True); slab(E, u, v, [(.12, -.05), (L2 - .10, -.035), (L2 - .10, .03), (.12, .06)], .17, "dark", .006, True); hose([E + u * -.12 + X * .09, E + u * .05 + v * .16 + X * .05, E + u * .32 + v * .11, W + v * .06 - u * .05], .019); cyl(E - u * .24, E - u * .16, .075, 20, .012, m="gun"); end(p + "Fore")
        hub(W, .085, .062); cyl(W - Z * .02, W - Z * .13, .068, 24, .01, m="gun"); cyl(W - Z * .085, W - Z * .095, .071, 24, m="EmitCoil")
        if weld:
            cyl(W - Z * .13, W - Z * .19, .085, 6, .01, m="shell"); q = W - Z * LT; cyl(q + Z * .045, W - Z * .19, .024, 16, r2=.055, m="dark"); cyl(q, q + Z * .05, .007, 10, r2=.02, m="copper"); lens(W + V((.0, 0, -.15)), .001); sk.OBJ.pop(); sk.OBJ.pop(); box(W + V((0, .085, -.17)), (.09, .07, .08), .012, m="dark"); cyl(W + V((0, .085, -.21)), W + V((0, .085, -.216)), .025, 16, m="Glass"); hose([W + V((0, -.06, -.08)), W + V((0, -.12, -.16)), W + V((0, -.05, -.24))], .013); end(p + "Wrist")
        else:
            slab(W - Z * .155, X, Y, cham(-.075, .075, -.15, .15, .03), .05, "shell", .012, True); end(p + "Wrist")
            for n, s in (("FingerA", -1), ("FingerB", 1)): slab(W + X * 0, Y * s, Z, [(.10, -.165), (.155, -.165), (.165, -.25), (.140, -LT), (.112, -LT), (.112, -.26)], .09, "steel", .006, True); slab(W, Y * s, Z, [(.104, -.27), (.116, -.27), (.116, -LT), (.104, -LT)], .075, "rubber", 0, True); end(p + n)
        return out
    parts += robo("A_", False); parts += robo("B_", True)
    p0 = F + Z * (TOP + .026); loft([(p0.z, .085, .085, .025, p0.x, p0.y), (p0.z + .05, .10, .10, .03, p0.x, p0.y)], "gun", .008); loft([(p0.z + .04, .10, .10, .03, p0.x, p0.y), (p0.z + .13, .10, .10, .03, p0.x, p0.y), (p0.z + .16, .07, .07, .02, p0.x, p0.y)], "shell", .01); cyl(p0 + Z * .15, p0 + Z * .19, .045, 20, .005, m="steel"); [slab(p0 + d * .10 + Z * .085, Z.cross(d), Z, rect(.08, .03, .006), .006, "dark", .002) for d in (X, Y, -X, -Y)]; parts.append(part("Piece"))
    r180 = lambda p: about((BX, 0, 0), Z, 180) @ V(p); piv = dict(Fixture=(BX, 0, TOP), Piece=p0); par = {}
    for p, g in (("A_", V), ("B_", r180)): piv.update({p + "Yaw": g((BX, SY, 1.0)), p + "Upper": g(S), p + "Fore": g(E), p + "Wrist": g(W)}); par.update({p + "Upper": p + "Yaw", p + "Fore": p + "Upper", p + "Wrist": p + "Fore"})
    piv.update(A_FingerA=W, A_FingerB=W); par.update(A_FingerA="A_Wrist", A_FingerB="A_Wrist"); R = Rig(piv, par)
    def ik(r, zt, tool=0):
        """공구 끝이 어깨에서 r만큼 앞, 높이 zt에 오게 하는 세 관절 각(쉬는 자세에서의 차이)."""
        h = zt + LT * math.cos(math.radians(tool)) - S.z; r = r - LT * math.sin(math.radians(tool)); D = min(math.hypot(r, h), L1 + L2 - .002); g = math.atan2(h, r); a = math.degrees(g + math.acos((L1 ** 2 + D * D - L2 ** 2) / (2 * L1 * D))); b = math.degrees(math.atan2(h - L1 * math.sin(math.radians(a)), r - L1 * math.cos(math.radians(a)))); return a - A0, (b - B0) - (a - A0), tool - (b - B0)
    HOME = (0, 0, 0)
    def arm(p, K):
        """K = [(시각, 요, 관절 셋)]"""
        s = 1 if p == "A_" else -1; return {p + "Yaw": RZ(*[(t, y) for t, y, _ in K]), p + "Upper": RX(*[(t, s * q[0]) for t, _, q in K]), p + "Fore": RX(*[(t, s * q[1]) for t, _, q in K]), p + "Wrist": RX(*[(t, s * q[2]) for t, _, q in K])}
    g0 = p0.z + .075; f0 = TOP + .03; g1 = f0 + .075; rc = -SY; up = .24
    A = arm("A_", [(0, 0, HOME), (.9, 90, ik(.66, g0 + up)), (1.3, 90, ik(.66, g0)), (1.6, 90, ik(.66, g0)), (1.95, 90, ik(.66, g0 + up)), (2.9, -2, ik(rc, g1 + up)), (3.05, 0, ik(rc, g1 + up)), (3.45, 0, ik(rc, g1)), (3.75, 0, ik(rc, g1)), (4.1, 0, ik(rc, g1 + up)), (4.9, 0, (HOME[0] + 4, -6, 4)), (5.2, 0, HOME)])
    fing = lambda s: PY((0, s * .035), (1.3, s * .035), (1.5, 0), (3.5, 0), (3.7, s * .035)); A.update(A_FingerA=fing(-1), A_FingerB=fing(1))
    wr, wz = rc - .125, g1 + .035; B = arm("B_", [(0, 0, HOME), (3.6, 0, HOME), (4.4, 0, ik(wr - .05, wz + .16, 25)), (4.8, 0, ik(wr, wz, 25)), (5.5, 2, ik(wr - .01, wz + .004, 25)), (6.3, -2, ik(wr, wz, 25)), (7.0, 0, ik(wr, wz, 25)), (7.3, 0, ik(wr - .06, wz + .17, 20)), (8.0, 0, (5, -7, 3)), (8.3, 0, HOME)])
    fz = PZ((0, 0), (7.6, 0), (8.1, -.32), (8.45, -.32), (9.0, .006), (9.15, 0)); fr = RZ((0, 0), (4.8, 0), (7.0, 360)); tr = {**A, **B, "Fixture": many(fz, fr)}
    # 피스: 잡힌 동안 집게를 따라간다 → 받침에서 돌며 용접 → 가라앉아 작업대 속으로 → 급송기에서 다시 솟는다
    pk, rk = [(0, (0, 0, 0)), (1.5, (0, 0, 0))], [(0, (0, 0, 0)), (1.5, (0, 0, 0))]; off = p0 - R.P(tr, "A_Wrist", 1.5, W)
    for t in np.arange(1.6, 3.46, .1): d = R.P(tr, "A_Wrist", t, W) + off - p0; pk.append((round(float(t), 2), tuple(round(v, 4) for v in d))); rk.append((round(float(t), 2), (0, 0, round(at([(q, v[2]) for q, v in tr["A_Yaw"]["rot"]], t) - 90, 2))))
    e = V((BX, 0, f0)) - p0; pk += [(3.55, tuple(e))]; rk += [(3.55, (0, 0, -90))]; pk += [(7.6, tuple(e))] + [(round(7.6 + .5 * k, 3), tuple(e + Z * at([(0, 0), (.5, -.32)], .5 * k))) for k in (.25, .5, .75, 1)] + [(8.15, tuple(e - Z * .32)), (8.4, (0, 0, -.30)), (8.6, (0, 0, -.20)), (9.0, (0, 0, 0))]
    rk += [(4.8, (0, 0, -90))] + [(round(4.8 + 2.2 * k / 10, 3), (0, 0, round(-90 + at([(0, 0), (1, 360)], k / 10), 2))) for k in range(1, 11)] + [(8.15, (0, 0, 270)), (8.4, (0, 0, 360))]; tr["Piece"] = dict(pos=pk, rot=rk, ease="linear")
    sway = lambda p, s, o: arm(p, [(0, 0, HOME), (1.2 + o, 6 * s, (-3, 2, 1)), (2.4 + o, 6 * s, (-3, -3, 6)), (3.6 + o, -5 * s, (2, 1, -3)), (5, 0, HOME)])
    M = dict(Idle=dict(length=5.0, loop=True, tracks={**sway("A_", 1, 0), **sway("B_", 1, .7), "Fixture": RZ((0, 0), (2, 45), (2.3, 43), (4.2, 0))}, events=[]), Work=dict(length=9.4, loop=True, tracks=tr, events=[(1.5, "beep"), (3.5, "thud")] + [(round(4.85 + .35 * k, 2), "spark") for k in range(6)] + [(8.1, "steam")]),
             Start=dict(length=3.0, loop=False, tracks={**arm("A_", [(0, 0, (-22, -62, 60)), (.4, 0, (-22, -62, 60)), (1.4, 0, (6, 4, -6)), (1.7, 25, HOME), (2.2, -12, HOME), (2.6, 0, HOME)]), **arm("B_", [(0, 0, (-22, -62, 60)), (.9, 0, (-22, -62, 60)), (1.9, 0, (6, 4, -6)), (2.2, 20, HOME), (2.8, 0, HOME)]), "Fixture": many(PZ((0, -.3), (.2, -.3), (1.0, .01), (1.2, 0)), RZ((0, 0), (1.3, 0), (2.4, 360))), "A_FingerA": PY((0, 0), (2.4, 0), (2.55, -.035), (2.75, 0)), "A_FingerB": PY((0, 0), (2.4, 0), (2.55, .035), (2.75, 0))}, events=[(.1, "beep"), (2.8, "beep")]),
             Break=dict(length=2.6, loop=False, tracks={**arm("A_", [(0, 0, HOME), (.2, 5, (4, 6, 0)), (.9, 28, (-72, 15, 107)), (1.05, 27, (-66, 14, 88)), (1.25, 28, (-72, 15, 107)), (1.4, 28, (-70, 15, 101)), (1.6, 28, (-72, 15, 107))]), **arm("B_", [(0, 0, HOME), (.5, 3, (3, -8, 5)), (1.4, 34, (-82, 40, 92)), (1.55, 33, (-76, 38, 74)), (1.8, 34, (-82, 40, 92)), (1.95, 34, (-80, 40, 88)), (2.2, 34, (-82, 40, 92))]), "Fixture": many(PZ((0, 0), (1.2, 0), (1.5, -.06)), RY((0, 0), (1.2, 0), (1.5, 5)))}, events=[(.1, "spark"), (.9, "thud"), (1.4, "thud"), (1.5, "spark")]))
    ap = {"Fixture": (0, 0, 5), "Piece": (0, 0, 7)}; [ap.update({p + n: ((3 + k * 2), 5 * s, 0) for k, n in enumerate(("Yaw", "Upper", "Fore", "Wrist"))}) for p, s in (("A_", -1), ("B_", 1))]; ap.update(A_FingerA=(11, -5, 0), A_FingerB=(13, -5, 0))
    return parts, dict(pivots=piv, parent=par, apart=ap, points=dict(Use=(1.25, 0, 0), Out=(BX, 0, TOP + .05), In=tuple(p0), Fx=(BX, .10, g1 + .04))), M

def ore_crusher():
    CZ, CY, Rr = 1.50, .50, .585
    # 다리 넷과 옆 장갑, 앞뒤 베어링 들보
    for s in (-1, 1):
        for x in (-.62, .62):
            slab((x, 0, 0), Y * s, Z, [(.92, .05), (1.42, .05), (1.40, .16), (1.22, .95), (1.24, 2.10), (.98, 2.20), (1.00, 1.0)], .22, "dark", .025, True); box((x, s * 1.18, .05), (.44, .62, .10), .02, m="gun"); [bt((x + e, s * 1.40, .10), Z, .026) for e in (-.15, .15)]
            slab((x, 0, 0), Y * s, Z, [(1.30, .30), (1.42, .30), (1.29, .96), (1.31, 1.60), (1.20, 1.60), (1.18, .96)], .28, "shell", .02, True)
        slab((0, s * 1.14, 1.52), X * -s, Z, cham(-.50, .50, -.56, .56, .14), .08, "shell", .025, bolts=.026, inset=.12); slab((0, s * 1.22, 1.62), X * -s, Z, cham(-.30, .30, -.28, .28, .08), .03, "paint2", .012, bolts=.016, inset=.06); box((0, s * 1.05, 1.52), (1.1, .12, 1.1), .02, m="dark"); slab((0, s * 1.22, 1.16), X * -s, Z, rect(.44, .05, .01), .012, "hazard", .003)
        box((0, s * 1.12, .55), (1.05, .10, .16), .015, m="dark")
    for x, m in ((.76, "shell"), (-.72, "dark")):
        slab((x, 0, 0), Y, Z, [(-1.24, CZ - .16), (-1.0, CZ - .10), (-.66, CZ - .10), (-.50, CZ - .155), (-.34, CZ - .10), (0, CZ - .055), (.34, CZ - .10), (.50, CZ - .155), (.66, CZ - .10), (1.0, CZ - .10), (1.24, CZ - .16), (1.24, CZ + .16), (1.0, CZ + .10), (.66, CZ + .10), (.50, CZ + .155), (.34, CZ + .10), (0, CZ + .055), (-.34, CZ + .10), (-.50, CZ + .155), (-.66, CZ + .10), (-1.0, CZ + .10), (-1.24, CZ + .16)], .13, m, .02, True)
    slab((.85, 0, CZ), Y, Z, rect(.16, .07, .02), .02, "dark", .006); box((.872, 0, CZ), (.01, .11, .025), 0, m="EmitCoil")
    box((-.74, 0, 1.95), (.10, 2.1, .34), .02, m="dark"); box((-.74, 0, 1.05), (.10, 2.1, .34), .02, m="dark"); box((.66, 0, 2.12), (.12, 2.1, .10), .02, m="dark"); [slab((.60, y, 2.066), Y, X, rect(.5, .05, .01), .012, "EmitWhite", 0) for y in (-.5, .5)]
    # 깔때기
    o = loft([(2.08, .66, .92, .14), (2.24, .68, .94, .14), (3.02, 1.12, 1.36, .28), (3.16, 1.12, 1.36, .28)], "shell", .03); cut(o, [loft([(2.0, .54, .80, .08), (2.24, .56, .82, .08), (3.04, 1.01, 1.25, .22), (3.4, 1.01, 1.25, .22)], "rubber", 0)]); o = loft([(3.08, 1.19, 1.43, .30), (3.22, 1.19, 1.43, .30)], "dark", .02); cut(o, [loft([(2.9, 1.0, 1.24, .22), (3.5, 1.0, 1.24, .22)], "rubber", 0)])
    for s in (-1, 1):
        for y in (-.62, .62): slab((0, y, 0), X * s, Z, [(.68, 2.14), (.78, 2.14), (1.22, 2.96), (1.22, 3.08), (1.10, 3.08)], .09, "dark", .015, True)
        for x in (-.42, .42): slab((x, 0, 0), Y * s, Z, [(.92, 2.14), (1.02, 2.14), (1.46, 2.96), (1.46, 3.08), (1.34, 3.08)], .09, "dark", .015, True)
    n = (X * .78 - Z * .44).normalized(); v = n.cross(Y); slab(V((.915, 0, 2.63)), Y, -v, cham(-.42, .42, -.20, .20, .08), .035, "paint2", .012, bolts=.018, inset=.06); [box((1.20, y, 3.15), (.012, .28, .05), .002, m="hazard") for y in (-.8, .8)]
    # 뒤 구동기 둘
    for s in (-1, 1): y = s * CY; cyl((-.78, y, CZ), (-.98, y, CZ), .40, 36, .03, m="shell"); cyl((-.97, y, CZ), (-1.02, y, CZ), .30, 32, .012, m="dark"); cyl((-1.0, y, CZ), (-1.42, y, CZ), .21, 28, .02, m="gun"); [lathe([(.20, -1.08 - k * .07), (.24, -1.08 - k * .07), (.24, -1.10 - k * .07), (.20, -1.10 - k * .07)], "dark", 28, 0, (0, y, CZ), "x") for k in range(4)]; cyl((-1.40, y, CZ), (-1.46, y, CZ), .16, 24, .012, m="dark"); hose([(-1.2, y, CZ - .2), (-1.25, y, .95), (-.95, y * 1.6, .60), (-.70, y * 2.1, .50)], .04)
    # 아래: 모으는 통, 미끄럼판 받침
    o = loft([(.78, .42, .72, .08), (.98, .60, .98, .10)], "dark", .02); cut(o, [loft([(.7, .34, .64, .05), (1.1, .56, .94, .08)], "rubber", 0)]); [slab((0, s * .60, 0), X, Z, [(-.55, .40), (1.30, .12), (1.45, .05), (1.55, .05), (1.55, .14), (.60, .42), (-.55, .62)], .08, "dark", .015, True) for s in (-1, 1)]; [ring((x, s * .60, z), Y, .05, .018, 16, "steel") for x, z in ((-.4, .62), (1.0, .36)) for s in (-1, 1)]
    console((1.10, -1.24, 1.12), .34, .24, .55); poly([(.78, .95), (1.06, .95), (1.12, 1.06), (.86, 1.08)], -1.34, -1.14, .015, m="dark"); slab((.98, -1.24, 0), Y, Z, rect(.16, 0.0, 0), 0.0, "dark", 0) if 0 else cyl((.96, -1.24, .10), (.96, -1.24, 1.0), .05, 16, m="gun")
    parts = [part("Frame")]
    # 분쇄 굴림대: 어긋난 이빨 원판 여섯씩이 서로의 틈에 들어간다
    N = 6; w = 1.14 / (2 * N)
    for nme, s in (("RollerA", 1), ("RollerB", -1)):
        y = s * CY; cyl((-.80, y, CZ), (.90, y, CZ), .12, 24, .008, m="steel"); cyl((-.60, y, CZ), (.46, y, CZ), .40, 32, .01, m="dark"); cyl((.44, y, CZ), (.62, y, CZ), .25, 24, .015, m="shell"); [bt((.62, y + .19 * math.cos(a), CZ + .19 * math.sin(a)), X, .022) for a in np.arange(.3, 6.2, math.pi / 3)]; cyl((.82, y, CZ), (.90, y, CZ), .135, 28, .015, m="gun"); [bt((.90, y + .10 * math.cos(a), CZ + .10 * math.sin(a)), X, .014) for a in np.arange(0, 6.2, math.pi / 3)]; box((.905, y, CZ), (.03, .035, .10), .006, m="hazard")
        for k in range(N):
            x = -.57 + w * (2 * k + (0 if s > 0 else 1)) + w / 2; pts = []
            for j in range(7): b = math.radians(s * j * 360 / 7 + k * 17); [pts.append((r_ * math.cos(b + s * g), r_ * math.sin(b + s * g))) for r_, g in ((.43, 0), (Rr - .02, .10), (Rr, .22), (.50, .36), (.43, .62))]
            slab((x, y, CZ), Y, Z, pts, w * .86, "steel", .008, True)
        parts.append(part(nme))
    # 흔들리는 체(미끄럼판)
    d = V((1.95, 0, -.36)).normalized(); u = V((-.55, 0, .74)); nz = d.cross(Y); nz = nz if nz.z > 0 else -nz
    slab(u + d * .95, d, Y, rect(1.95, 1.02, .06), .04, "gun", .008); [slab(u + d * .95 + Y * s * .50 + nz * .07, d, nz, rect(1.95, .20, .04), .05, "shell", .012, True) for s in (-1, 1)]; [slab(u + d * x + nz * .045, d, Y, rect(.03, .92, .004), .02, "steel", 0) for x in np.linspace(.15, 1.85, 12)]; parts.append(part("Sieve"))
    q = random.Random(4); gl = []
    for g in range(3):
        for k in range(16): chunk(u + d * (.18 + q.uniform(-.13, .13)) + Y * q.uniform(-.40, .40) + nz * q.uniform(.08, .12), q.uniform(.03, .055), 40 + g * 20 + k, n=0) if 0 else chunk(u + d * (.35 + .6 * g + q.uniform(-.22, .22)) + Y * q.uniform(-.38, .38) + nz * q.uniform(.08, .11), q.uniform(.035, .06), 40 + g * 20 + k)
        parts.append(part(f"Gravel{g}")); gl.append(u + d * (.35 + .6 * g) + nz * .06)
    rp = [V((.12, -.16, 2.62)), V((-.22, .22, 2.86)), V((.20, .30, 3.0))]; [(chunk(p, r, k + 3, n=2), parts.append(part(f"Rock{k}"))) for k, (p, r) in enumerate(zip(rp, (.30, .27, .24)))]
    piv = dict(RollerA=(0, CY, CZ), RollerB=(0, -CY, CZ), Sieve=u, **{f"Gravel{g}": gl[g] for g in range(3)}, **{f"Rock{k}": rp[k] for k in range(3)}); par = {f"Gravel{g}": "Sieve" for g in range(3)}; T = 6.0
    def rock(k):
        """돌 하나가 가라앉아 굴림대 사이로 씹혀 들어간다. 세 개가 2초씩 어긋난다."""
        p = rp[k]; nip = V((p.x * .6, 0, CZ + .42)); K, S_, R_ = [], [], []; path = [(0, V((p.x, p.y, 3.02)), .02, 0), (.25, V((p.x, p.y, 3.02)), 1, 0), (1.0, V((p.x, p.y * .8, 2.75)), 1, 20), (2.2, V((p.x * .8, p.y * .4, 2.45)), 1, -25), (3.2, nip + Z * .34, 1, 15), (3.7, nip + Z * .40, .95, 40), (4.2, nip + Z * .16, .80, 20), (4.7, nip + Z * .10, .55, 60), (5.3, nip - Z * .30, .22, 90), (5.5, nip - Z * .5, .02, 90)]; o = 2.0 * k
        L = sorted([((t + o) % T, a - p, s, r) for t, a, s, r in path], key=lambda q: q[0]); f = path[-1] if o == 0 else None
        if L[0][0] > 0:                                                                     # 이음매 자리의 값
            a, b = L[-1], L[0]; g = (T - a[0]) / (T - a[0] + b[0]); m_ = (0, a[1].lerp(b[1], g), a[2] + (b[2] - a[2]) * g, a[3] + (b[3] - a[3]) * g); L = [m_] + L + [(T, *m_[1:])]
        else: L = L + [(T, *L[0][1:])]
        return dict(pos=[(round(t, 3), tuple(round(v, 4) for v in a)) for t, a, _, _ in L], scale=[(round(t, 3), (s,) * 3) for t, _, s, _ in L], rot=[(round(t, 3), (r, 0, r * .6)) for t, _, _, r in L])
    grav = lambda g: dict(pos=[(0, (0, 0, 0)), (2 - .02, tuple(d * .6)), (2, (0, 0, 0)), (4 - .02, tuple(d * .6)), (4, (0, 0, 0)), (6 - .02, tuple(d * .6)), (6, (0, 0, 0))], ease="linear", **({} if g == 1 else dict(scale=[z for c in (0, 2, 4) for z in (((c, (.05,) * 3), (c + .5, (1,) * 3), (c + 1.98, (1,) * 3)) if g == 0 else ((c, (1,) * 3), (c + .8, (1,) * 3), (c + 1.7, (.05,) * 3), (c + 1.98, (.05,) * 3)))] + [(6, (.05,) * 3 if g == 0 else (1,) * 3)])))
    shake = lambda L, a: dict(pos=[(round(k * .1, 2), tuple(round(v, 4) for v in d * (a if k % 2 else -a) + nz * (a * .4 if k % 2 else 0))) for k in range(int(L * 10) + 1)])
    rk = {f"Rock{k}": rock(k) for k in range(3)}; jam = lambda s: dict(rot=ax(0, [(0, 0), (1.0, s * 40), (1.15, s * 34), (1.5, s * 62), (1.62, s * 55), (1.9, s * 58)]))
    M = dict(Idle=dict(length=6.0, loop=True, tracks=dict(RollerA=spin(0, 6, .125 * 8), RollerB=spin(0, 6, -.125 * 8), Sieve=shake(6, .002)), events=[]),
             Work=dict(length=T, loop=True, tracks=dict(RollerA=spin(0, T, 3), RollerB=spin(0, T, -3), Sieve=shake(T, .012), **rk, **{f"Gravel{g}": grav(g) for g in range(3)}), events=[(1.7, "thud"), (2.2, "spark"), (3.7, "thud"), (4.2, "spark"), (5.7, "thud"), (.2, "steam")]),
             Start=dict(length=3.0, loop=False, tracks=dict(RollerA=RX((0, 0), (.4, 0), (.6, -6), (3, 360)), RollerB=RX((0, 0), (.4, 0), (.6, 6), (3, -360)), Rock0=many(PZ((0, 0), (.8, 0), (1.4, -.16), (1.6, -.12), (2.4, -.2)), RX((0, 0), (.8, 0), (2.4, 25))), Rock1=PZ((0, 0), (1.3, 0), (1.8, -.12)), Sieve=PX((0, 0), (1.2, 0), (1.3, .012), (1.4, -.012), (1.5, .012), (1.6, -.012), (1.7, .012), (1.8, 0))), events=[(.1, "beep"), (.6, "thud")]),
             Break=dict(length=2.6, loop=False, tracks=dict(RollerA=many(jam(1), dict(pos=[(0, (0, 0, 0)), (1.5, (0, 0, 0)), (1.65, (.03, .03, -.05))])), RollerB=many(jam(-1)), Sieve=RY((0, 0), (1.5, 0), (1.8, 9), (1.95, 6.5), (2.1, 8)), Rock0=PZ((0, 0), (.8, -.2), (1.0, -.16)), Gravel2=PX((0, 0), (1.8, 0), (2.4, .25))), events=[(1.0, "thud"), (1.1, "spark"), (1.5, "thud"), (1.6, "steam")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(RollerA=(0, 6, 0), RollerB=(0, -6, 0), Sieve=(6, 0, 0), **{f"Gravel{g}": (6, 0, 4 + g) for g in range(3)}, **{f"Rock{k}": (0, 0, 5 + k * 2) for k in range(3)}), points=dict(Use=(1.75, -1.25, 0), In=(0, 0, 3.2), Out=(1.5, 0, .30), Fx=(0, 0, CZ + .3))), M

def recycler():
    Y0, GY = -.45, .80; FZ = .60                                                          # 누름판 앞면, 문 안쪽 면, 바닥
    slab((0, 0, 0), Y, Z, [(-2.10, .10), (1.78, .10), (1.86, .20), (1.86, .40), (1.74, .56), (-1.98, .56), (-2.10, .44)], 1.22, "dark", .025, True); [foot(s * .48, y, .15, .15) for s in (-1, 1) for y in (-1.8, -.65, .55, 1.6)]
    for s in (-1, 1): [slab((s * .62, y, .33), Y * s, Z, cham(-h, h, -.17, .17, .07), .04, "shell", .015, bolts=.018, inset=.06) for y, h in ((-1.45, .50), (-.15, .62), (1.20, .50))]
    box((0, .20, .575), (1.0, 1.5, .05), .004, m="steel")
    # 앞벽(창 셋), 뒷벽
    o = slab((.52, 0, 0), Y, Z, [(-.72, .48), (.86, .48), (.86, 1.40), (.74, 1.50), (-.52, 1.50), (-.72, 1.28)], .13, "shell", .02); cut(o, [slab((.4, .08, 1.025), Y, Z, cham(-.64, .64, -.30, .30, .08), .4, "dark", 0)]); [slab((.55, y, 1.02), Y, Z, [(-.045, -.36), (.045, -.36), (.025, -.24), (.025, .24), (.045, .36), (-.045, .36), (-.025, .24), (-.025, -.24)], .12, "dark", .012) for y in (-.145, .305)]
    slab((.512, .08, 1.345), Y, -X, rect(1.2, .03, .008), .012, "EmitWhite", 0); box((.50, .08, 1.365), (.05, 1.30, .03), .006, m="dark"); [bt((.65, y, z), X, .022) for y in (-.64, .80) for z in (.60, 1.24)]; slab((.65, .08, .61), Y, Z, rect(1.1, .05, .012), .008, "hazard", .003)
    slab((-.52, 0, 0), -Y, Z, [(-.86, .48), (.72, .48), (.72, 1.36), (-.86, 1.36)], .13, "shell", .02); box((0, -.68, .70), (1.0, .05, .2), .01, m="dark")
    # 고철이 미끄러져 내려오는 뒤 투입통
    h = slab((0, .20, 0), X, Z, [(-.52, 1.28), (-.50, 1.46), (-.62, 1.62), (-.56, 2.42), (-.74, 2.66), (-1.52, 2.66), (-1.74, 2.44), (-1.74, 1.98), (-1.24, 1.28)], 1.44, "shell", .03, True); cut(h, [slab((0, .20, 0), X, Z, [(-.2, 1.42), (-.62, 1.42), (-1.06, 1.58), (-1.54, 2.06), (-1.54, 2.38), (-1.44, 2.48), (-.2, 2.48)], 1.20, "rubber", 0, True)])
    [slab((0, .20 + y, 0), X, Z, [(-.54, 1.60), (-.48, 1.62), (-.47, 2.44), (-.70, 2.74), (-1.56, 2.74), (-1.82, 2.48), (-1.82, 1.96), (-1.30, 1.22), (-1.10, 1.22), (-1.70, 1.98), (-1.70, 2.42), (-1.50, 2.62), (-.76, 2.62), (-.58, 2.40)], .10, "dark", .015, True) for y in (-.72, .72)]; slab((-.558, .20, 2.55), Y, Z, rect(.8, .05, .01), .02, "hazard", .004)
    [slab((0, y, 0), X, Z, [(-1.46, .02), (-1.20, .02), (-1.02, .50), (-1.10, 1.45), (-1.38, 1.62), (-1.30, .6)], .16, "dark", .02, True) for y in (-.40, .80)]; [box((-1.33, y, .03), (.42, .30, .06), .015, m="gun") for y in (-.40, .80)]
    slab((-1.74, .20, 2.21), -Y, Z, cham(-.48, .48, -.17, .17, .06), .03, "paint2", .012, bolts=.018, inset=.06); n_ = V((-.70, 0, -.50)).normalized(); v_ = V((-.50, 0, .70)).normalized(); slab(V((-1.49, .20, 1.63)), -Y, v_, cham(-.46, .46, -.28, .28, .08), .035, "dark", .012, bolts=.018, inset=.06); [slab(V((-1.49, .20 + y, 1.63)) + n_ * .03, -Y, v_, rect(.05, .36, .01), .025, "gun", .006) for y in np.linspace(-.28, .28, 5)]
    # 왼쪽: 굵은 실린더 둘과 안장
    for s in (-1, 1):
        x = s * .25; cyl((x, -2.02, .95), (x, -.80, .95), .165, 32, .01, m="gun"); [cyl((x, y - .05, .95), (x, y + .05, .95), .20, 32, .012, m="dark") for y in (-1.97, -1.42, -.84)]; cyl((x, -2.08, .95), (x, -2.02, .95), .12, 6, .01, m="steel"); hose([(x, -1.86, 1.10), (x, -1.86, 1.28), (x * .6, -1.70, 1.34), (x * .5, -1.58, 1.28)], .028); hose([(x, -.92, 1.10), (x, -.94, 1.34), (x * .6, -1.10, 1.38), (x * .5, -1.24, 1.30)], .028)
    [slab((0, y, 0), X, Z, [(-.56, .50), (.56, .50), (.52, .90), (.36, 1.18), (-.36, 1.18), (-.52, .90)], .14, "dark", .02, True) for y in (-1.70, -1.12)]; o = slab((0, -1.41, 0), X, Z, [(-.52, .98), (.52, .98), (.40, 1.20), (.26, 1.34), (-.26, 1.34), (-.40, 1.20)], .74, "shell", .025, True); cut(o, [slab((0, -1.41, 0), X, Z, [(-.60, .8), (.60, .8), (.44, 1.06), (-.44, 1.06)], .9, "dark", 0, True)] + [box((0, -1.60 + k * .09, 1.33), (.30, .04, .08), 0) for k in range(5)]); box((0, -1.42, 1.29), (.4, .5, .02), 0, m="rubber")
    # 문틀과 나가는 굴
    for s in (-1, 1): slab((s * .60, .91, 0), Y, Z, [(-.13, .30), (.13, .30), (.13, 2.28), (.06, 2.38), (-.06, 2.38), (-.13, 2.28)], .18, "dark", .02, True); slab((s * .70, .91, 1.25), Y * s, Z, cham(-.10, .10, -.62, .62, .04), .03, "shell", .012, bolts=.016, inset=.05)
    poly([(-.66, 2.20), (.66, 2.20), (.72, 2.30), (.60, 2.48), (-.60, 2.48), (-.72, 2.30)], .74, 1.08, .025, m="shell"); [cyl((s * .30, .91, 2.44), (s * .30, .91, 2.60), .10, 24, .012, m="gun") for s in (-1, 1)]; slab((.695, .91, 2.34), Y, Z, rect(.14, .04, .008), .01, "EmitAmber", 0)
    o = slab((0, 1.40, 0), X, Z, [(-.62, .52), (.62, .52), (.62, 1.22), (.44, 1.46), (-.44, 1.46), (-.62, 1.22)], .74, "shell", .025, True); cut(o, [slab((0, 1.45, 0), X, Z, [(-.50, .59), (.50, .59), (.50, 1.18), (.36, 1.36), (-.36, 1.36), (-.50, 1.18)], .95, "rubber", 0, True)]); [box((x, 1.72, .96), (.115, .02, .72), .004, m="rubber") for x in np.linspace(-.40, .40, 7)]; [slab((0, y, 0), X, Z, [(-.67, .50), (.67, .50), (.67, 1.24), (.46, 1.52), (-.46, 1.52), (-.67, 1.24), (-.60, 1.22), (-.44, 1.45), (.44, 1.45), (.60, 1.22), (.60, .53), (-.60, .53)], .08, "dark", .01, True) for y in (1.22, 1.62)]
    [cyl((-.50, y, .55), (.50, y, .55), .045, 16, m="steel") for y in (1.15, 1.30, 1.45, 1.60, 1.75)]; console((.80, -1.20, 1.14), .38, .26, .6); poly([(.50, .56), (.78, .60), (.78, 1.08), (.60, 1.10)], -1.30, -1.10, .02, m="dark")
    parts = [part("Frame")]
    slab((0, Y0 - .13, 0), X, Z, cham(-.485, .485, .61, 1.32, .06), .13, "steel", .012); sk.OBJ[-1].data.transform(Matrix.Translation((0, .13, 0))); box((0, Y0 - .19, .95), (.86, .12, .56), .03, m="shell"); [slab((x, Y0 + .0, z), -X, Z, [(-.06, -.09), (.06, -.09), (.06, .09), (-.06, .09)], .035, "gun", .012) for x in (-.36, -.12, .12, .36) for z in (.76, .96, 1.16)]
    for s in (-1, 1): cyl((s * .25, -1.98, .95), (s * .25, Y0 - .22, .95), .10, 28, m="steel"); cyl((s * .25, Y0 - .30, .95), (s * .25, Y0 - .23, .95), .15, 24, .01, m="gun"); box((s * .40, Y0 - .22, .63), (.12, .30, .06), .01, m="gun")
    parts.append(part("Ram"))
    slab((0, .955, 0), -X, Z, cham(-.50, .50, .605, 1.44, .05), .09, "gun", .015); sk.OBJ[-1].data.transform(Matrix.Translation((0, -.09, 0))); [slab((x, .955, 0), -X, Z, [(-.04, .66), (.04, .66), (.04, 1.38), (-.04, 1.38)], .03, "shell", .01) for x in (-.33, 0, .33)]; box((0, .91, 1.47), (.86, .12, .08), .012, m="hazard"); [cyl((s * .30, .91, 1.45), (s * .30, .91, 2.72), .045, 16, m="steel") for s in (-1, 1)]; box((0, .91, 2.76), (.80, .12, .09), .02, m="shell"); parts.append(part("Gate"))
    # 고철 더미: 휜 판, 관, 보, 바퀴
    q = random.Random(11); C = V((0, .20, 0))
    for k in range(9): i = len(sk.OBJ); a, b, c = q.uniform(.14, .26), q.uniform(.10, .20), q.uniform(.03, .09); slab((0, 0, 0), X, Y, [(-a, -b), (a * .7, -b * .8), (a, b * .3), (a * .2, b), (-a * .8, b * .7)], .022, ("hull", "steel", "orange", "paint2", "steel")[k % 5], .003); slab((0, 0, 0), X, Z, [(-a * .8, 0), (a * .6, 0), (a * .5, c), (-a * .7, c)], .03, ("hull", "steel", "orange", "paint2", "steel")[k % 5], .003, True); xf(i, Matrix.Translation(C + V((q.uniform(-.22, .22), q.uniform(-.38, .38), .70 + .055 * k))) @ Euler((q.uniform(-.6, .6), q.uniform(-.5, .5), q.uniform(0, 6))).to_matrix().to_4x4())
    for k in range(6): a = q.uniform(0, 3.1); p = C + V((q.uniform(-.15, .15), q.uniform(-.28, .28), .70 + .085 * k)); d = V((math.cos(a) * .24, math.sin(a) * .26, q.uniform(-.06, .08))); tube(p - d, p + d, .036, .026, ("steel", "copper", "gun")[k % 3], 14, .003) if k % 2 else [box(p + V((0, 0, e)), (.42, .10, .016), .003, (q.uniform(-.1, .1) * 0, .1, a), m="gun") for e in (-.045, .045)] + [box(p, (.42, .014, .09), 0, (0, .1, a), m="gun")]
    ring(C + V((.20, .34, .80)), V((.4, .2, 1)), .15, .045, 24, m="rubber"); ring(C + V((-.18, -.30, .98)), V((1, .3, .5)), .13, .04, 24, m="rubber"); cyl(C + V((-.25, .36, .68)), C + V((-.05, .42, .74)), .085, 20, .01, m="orange"); parts.append(part("Scrap"))
    piv = dict(Ram=(0, Y0, .95), Gate=(0, .91, 1.0), Scrap=(0, GY, FZ)); L0 = GY - Y0; wd = 1.22
    ry = [(0, 0), (.3, -.02), (1.5, .50), (1.8, .47), (2.9, .72), (3.1, .705), (3.9, .705), (5.3, 1.46), (5.6, 1.46), (7.2, -.02), (7.4, 0), (10, 0)]; g = [(0, 0), (3.4, 0), (3.55, -.01), (4.2, .84), (4.35, .81), (4.5, .82), (6.9, .82), (7.4, 0), (7.5, .03), (7.62, 0), (10, 0)]
    sq = lambda t: max(.40, min(1, (L0 - at(ry, t)) / wd)); s0 = sq(3.0); hood = V((-1.06, .20 - GY + .33, 1.42)); K, S_, R_ = [], [], []
    for t in np.arange(0, 3.95, .15): s = min(sq(t), S_[-1][1][1] if S_ else 1); e = 1 + (1 - s) * .10; K.append((round(float(t), 2), (0, 0, 0))); S_.append((round(float(t), 2), (round(min(e, 1.04), 4), round(s, 4), round(1 - (1 - s) * .25, 4))))
    m = S_[-1][1]; tb = .705
    for t in np.arange(4.05, 5.35, .15): K.append((round(float(t), 2), (0, round(max(0, at(ry, t) - tb), 4), 0)))
    K += [(7.45, (0, 1.46 - tb, 0)), (7.5, tuple(hood)), (7.8, tuple(hood)), (8.35, (-.70, .10, 1.02)), (8.8, (-.10, 0, .42)), (9.1, (0, 0, 0)), (9.22, (0, 0, .05)), (9.35, (0, 0, 0)), (10, (0, 0, 0))]; S_ += [(7.35, m), (7.44, (.01,) * 3), (7.5, (.01,) * 3), (7.7, (.52, .56, .5)), (8.35, (.75, .85, .75)), (8.9, (1, 1, 1.06)), (9.15, (1, 1, .9)), (9.4, (1, 1, 1)), (10, (1, 1, 1))]
    R_ = [(0, (0, 0, 0)), (7.5, (0, 0, 0)), (7.7, (0, 35, 0)), (8.4, (0, 30, 0)), (9.1, (0, 0, 0)), (10, (0, 0, 0))]
    M = dict(Idle=dict(length=4.0, loop=True, tracks=dict(Ram=PY((0, 0), (1.4, .012), (2.0, .012), (4, 0)), Gate=PZ((0, 0), (2.2, 0), (2.5, .015), (3.4, 0), (4, 0))), events=[(2.0, "steam")]),
             Work=dict(length=10.0, loop=True, tracks=dict(Ram=PY(*ry), Gate=PZ(*g), Scrap=dict(pos=K, scale=S_, rot=R_)), events=[(.5, "thud"), (1.5, "spark"), (2.9, "thud"), (3.1, "steam"), (3.4, "beep"), (7.4, "thud"), (9.1, "thud")]),
             Start=dict(length=3.0, loop=False, tracks=dict(Ram=PY((0, 0), (.6, 0), (1.3, -.05), (2.0, .06), (2.5, -.01), (2.7, 0)), Gate=PZ((0, 0), (.3, 0), (1.0, .30), (1.2, .30), (1.55, 0), (1.62, .02), (1.7, 0))), events=[(.1, "beep"), (1.55, "thud"), (2.0, "steam")]),
             Break=dict(length=2.4, loop=False, tracks=dict(Ram=many(PY((0, 0), (.2, .10), (.5, .42), (.65, .38), (1.0, .40)), RZ((0, 0), (.4, 0), (.6, 3.2), (.8, 2.4))), Gate=many(PZ((0, 0), (.3, .55), (.7, .55), (1.0, .10), (1.1, .15), (1.2, .12)), RY((0, 0), (.7, 0), (1.0, 4), (1.1, 2.5), (1.2, 3))), Scrap=SC((0, 1), (.25, 1), (.5, (1, .72, 1.05)), (.65, (1, .70, 1.0)))), events=[(.2, "steam"), (.5, "spark"), (1.0, "thud")]))
    return parts, dict(pivots=piv, parent=None, apart=dict(Ram=(5, 0, 0), Gate=(0, 5, 0), Scrap=(0, 0, 6)), points=dict(Use=(1.45, -1.20, 0), In=(-.9, .2, 2.1), Out=(0, 1.95, .60), Fx=(0, .4, 1.1))), M

def press_stamper():
    CZ, e, L, CXX = 3.30, .24, .95, .66; SP = CZ + e - L                                  # 크랭크 축, 편심, 연접봉, 연접봉 자리(x), 쉴 때 아래 핀 높이
    loft([(.05, .86, 1.36, .22), (.22, .86, 1.36, .22), (.34, .72, 1.22, .18)], "dark", .025); o = loft([(.30, .70, 1.16, .16), (.74, .70, 1.16, .16), (.84, .60, 1.02, .14)], "shell", .025); cut(o, [box((.70, 0, .52), (.14, .96, .28), 0)]); box((.64, 0, .52), (.04, .94, .27), 0, m="rubber"); [box((.665, 0, z), (.05, .94, .03), 0, (0, .5, 0), m="gun") for z in np.linspace(.42, .62, 5)]
    [bt((x, y, .22), Z, .035) for x in (-.70, .70) for y in (-1.2, 1.2)]; box((-.05, 0, .88), (.96, 1.36, .10), .012, m="gun"); [box((-.05, y, .932), (.96, .05, .006), 0, m="dark") for y in (-.52, -.44, .44, .52)]
    # 옆기둥: 활처럼 두꺼운 주물 판과 덧댄 장갑
    for s in (-1, 1):
        o = slab((0, s * .98, 0), X, Z, [(-.685, .40), (.62, .40), (.56, .86), (.36, 1.20), (.36, 2.50), (.56, 2.86), (.56, 3.60), (-.62, 3.60), (-.685, 3.2)], .34, "dark", .03, True); cut(o, [slab((0, s * .98, 0), X, Z, cham(-.44, .08, 1.26, 2.30, .10), .6, "dark", 0, True)])
        slab((0, s * 1.18, 0), X, Z, [(-.64, .48), (.54, .48), (.48, .84), (.28, 1.12), (-.64, 1.12)], .08, "shell", .022, True); slab((0, s * 1.18, 0), X, Z, [(-.64, 2.44), (.28, 2.44), (.48, 2.78), (.48, 3.12), (-.64, 3.12)], .08, "shell", .022, True); [bt((x, s * 1.22, z), Y * s, .03) for x, z in ((-.56, .56), (.44, .56), (-.56, 1.04), (.20, 1.04), (-.56, 2.52), (.22, 2.52), (.40, 3.04), (-.56, 3.04))]
        [cyl((x, s * .98, 1.22), (x, s * .98, 2.36), .06, 20, m="steel") for x in (-.34, -.02)]; slab((.363, s * .98, 1.85), Y, Z, cham(-.12, .12, -.55, .55, .04), .03, "shell", .012, bolts=.016, inset=.05); slab((.395, s * .98, 1.85), Y, Z, rect(.035, .62, .01), .008, "EmitCoil", 0); box((.0, s * .79, 1.85), (.62, .06, 1.5), .01, m="gun")
    # 머리(왕관)
    o = poly([(-.66, 2.94), (.50, 2.94), (.58, 3.04), (.58, 3.62), (.36, 3.86), (-.46, 3.86), (-.66, 3.66)], -1.10, 1.10, .04, m="shell"); [poly([(-.725, 2.90), (.54, 2.90), (.62, 3.02), (.62, 3.64), (.38, 3.91), (-.48, 3.91), (-.725, 3.68)], *sorted((s * .92, s * 1.20)), .025, m="dark") for s in (-1, 1)]
    lathe([(.47, .57), (.56, .57), (.56, .68), (.54, .70), (.49, .70), (.47, .68)], "dark", 48, .01, (0, 0, CZ), "x"); [slab((.585, s * .74, 3.32), Y, Z, cham(-.13, .13, -.20, .20, .05), .025, "paint2", .01, bolts=.016, inset=.05) for s in (-1, 1)]; [lug((-.05, s * .6, 3.86), X, .07) for s in (-1, 1)]; [box((-.05, s * .42, 2.90), (.34, .34, .10), .02, m="gun") for s in (-1, 1)]
    [box((-.665, y, 3.3), (.03, .5, .4), .01, m="rubber") for y in (-.4, .4)]; [box((-.68, y, 3.14 + .08 * k), (.05, .5, .025), 0, (0, -.5, 0), m="gun") for y in (-.4, .4) for k in range(5)]
    cyl((-.05, 1.18, 3.30), (-.05, 1.36, 3.30), .26, 32, .02, m="gun"); [cyl((x, 1.36, 2.56), (x, 1.36, 3.10), .09, 20, .03, m="shell") for x in (-.34, -.10)]; [hose([(x, 1.36, 3.08), (x, 1.36, 3.24), (x + .05, 1.26, 3.34)], .025) for x in (-.34, -.10)]; box((-.22, 1.26, 2.70), (.42, .12, .07), .01, m="dark"); box((-.22, 1.26, 2.95), (.42, .12, .07), .01, m="dark")
    # 아래 틀, 뒤 급송대, 앞 미끄럼판과 받는 통
    loft([(.93, .36, .40, .05, -.05, 0), (.99, .34, .38, .05, -.05, 0)], "dark", .01); loft([(.98, .24, .27, .06, -.05, 0), (1.035, .20, .22, .06, -.05, 0)], "steel", .012); [cyl((-.05 + a * .38, b * .46, .92), (-.05 + a * .38, b * .46, 1.24), .035, 16, .004, m="steel") for a in (-1, 1) for b in (-1, 1)]
    box((-1.18, 0, .97), (1.10, .86, .08), .015, m="gun"); [cyl((x, -.36, 1.005), (x, .36, 1.005), .022, 10, m="steel") for x in np.arange(-.80, -.45, .09)]; o = poly([(-1.74, .92), (-.86, .92), (-.86, 1.42), (-1.0, 1.58), (-1.60, 1.58), (-1.74, 1.42)], -.48, .48, .03, m="shell"); cut(o, [box((-1.25, 0, 1.10), (1.3, .72, .20), 0)]); [slab((0, s * .36, 0), X, Z, [(-1.66, .04), (-1.44, .04), (-1.20, .92), (-1.62, .92)], .12, "dark", .015, True) for s in (-1, 1)]; slab((-1.3, 0, 1.585), X, Y, rect(.40, .60, .06), .02, "paint2", .01, bolts=.016, inset=.05); box((-.852, 0, 1.30), (.012, .4, .03), 0, m="EmitCoil")
    [slab((0, s * .40, 0), X, Z, [(.44, .84), (.44, 1.06), (.70, 1.04), (1.16, .74), (1.16, .60), (.70, .84)], .05, "shell", .012, True) for s in (-1, 1)]; slab((0, 0, 0), X, Z, [(.42, .985), (.42, 1.0), (.70, .96), (1.16, .66), (1.16, .64), (.70, .94)], .78, "steel", 0, True)
    o = loft([(.06, .28, .44, .08, 1.36, 0), (.52, .32, .50, .10, 1.36, 0)], "shell", .02); cut(o, [loft([(.14, .22, .38, .05, 1.36, 0), (.7, .27, .45, .07, 1.36, 0)], "rubber", 0)]); [box((1.36, s * .47, .30), (.10, .08, .52), .012, m="dark") for s in (-1, 1)]; box((1.665, 0, .40), (.02, .5, .06), .004, m="hazard")
    console((.88, -1.10, 1.12), .36, .26, .6); poly([(.62, .30), (.88, .30), (.86, 1.06), (.68, 1.06)], -1.20, -1.0, .02, m="dark")
    parts = [part("Frame")]
    # 미끄럼틀(슬라이드)과 위 틀
    o = loft([(1.76, .42, .70, .08), (1.90, .46, .76, .10), (2.44, .46, .76, .10), (2.62, .38, .60, .10)], "shell", .025); [slab((.455, s * .42, 2.16), Y, Z, cham(-.22, .22, -.20, .20, .06), .035, "gun", .012, bolts=.02, inset=.06) for s in (-1, 1)]; slab((0, 0, 0), Y, Z, [(-.20, 1.98), (.20, 1.98), (.17, SP - .02), (.10, SP + .11), (-.10, SP + .11), (-.17, SP - .02)], .12, "dark", .02); sk.OBJ[-1].data.transform(Matrix.Translation((.45, 0, 0))); cyl((.40, 0, SP), (.80, 0, SP), .062, 24, .006, m="steel")
    loft([(1.68, .44, .56, .06, -.05, 0), (1.77, .44, .56, .06, -.05, 0)], "gun", .012); loft([(1.545, .27, .30, .06, -.05, 0), (1.70, .32, .36, .06, -.05, 0)], "steel", .012); [tube((-.05 + a * .38, b * .46, 1.54), (-.05 + a * .38, b * .46, 1.70), .062, .038, "dark", 20, .004) for a in (-1, 1) for b in (-1, 1)]; [cyl((-.05, s * .42, 2.5), (-.05, s * .42, 3.50), .075, 20, m="steel") for s in (-1, 1)]; slab((.462, 0, 1.84), Y, Z, rect(1.0, .055, .01), .01, "hazard", .003)
    parts.append(part("Slide"))
    cyl((.56, 0, CZ), (CXX, 0, CZ), .455, 48, .012, m="gun"); [slab((CXX, .30 * math.sin(math.radians(a)), CZ + .30 * math.cos(math.radians(a))), Y, Z, cham(-.08, .08, -.055, .055, .03), .012, "dark", .005) for a in (90, 135, 225, 270)]; slab((CXX, 0, CZ), Y, Z, [(-.40, -.06), (-.30, -.30), (0, -.42), (.30, -.30), (.40, -.06), (.20, -.02), (-.20, -.02)], .05, "shell", .014); cyl((.6, 0, CZ), (CXX + .06, 0, CZ), .11, 6, .01, m="steel"); cyl((CXX - .02, 0, CZ + e), (CXX + .20, 0, CZ + e), .070, 24, .006, m="steel"); parts.append(part("Crank"))
    slab((CXX + .125, 0, 0), Y, Z, [(-.10, CZ + e - .06), (-.055, SP + .10), (.055, SP + .10), (.10, CZ + e - .06)], .06, "shell", .014, True); slab((CXX + .125, 0, 0), Y, Z, [(-.03, CZ + e - .18), (-.02, SP + .16), (.02, SP + .16), (.03, CZ + e - .18)], .085, "dark", .006, True); [lathe([(.06, h0), (r, h0), (r, h1), (.06, h1)], "gun", 28, .008, (0, 0, z), "x") for z, r, h0, h1 in ((CZ + e, .135, CXX + .08, CXX + .17), (SP, .115, CXX + .08, CXX + .17))]; parts.append(part("Conrod"))
    c = (-.05, 0, 3.30); lathe([(.10, -1.42), (.40, -1.40), (.42, -1.46), (.56, -1.46), (.58, -1.42), (.58, -1.30), (.56, -1.26), (.42, -1.26), (.40, -1.32), (.10, -1.30)], "gun", 48, .008, c, "y"); cyl((-.05, -1.50, 3.3), (-.05, -1.15, 3.3), .12, 24, .012, m="steel"); [slab((-.05, -1.42, 3.30), rad(0) * math.cos(a) + Z * math.sin(a), Y.cross(rad(0) * math.cos(a) + Z * math.sin(a)), rect(.10, .16, .02), .03, "shell", .008) for a in ()]
    for k in range(6): a = k * math.pi / 3; d = V((math.cos(a), 0, math.sin(a))); box(V(c) + d * .27 - Y * 1.41, (.13, .05, .13), .015, (0, -a, 0), m="shell" if k else "hazard")
    parts.append(part("Flywheel"))
    F = V((-1.25, 0, 1.045)); slab(F, X, Y, cham(-.27, .27, -.31, .31, .07), .014, "hull", .002); parts.append(part("Blank"))
    box((-1.60, 0, 1.06), (.10, .60, .05), .01, m="dark"); [cyl((-1.90, s * .2, 1.06), (-1.62, s * .2, 1.06), .025, 12, m="steel") for s in (-1, 1)]; box((-1.90, 0, 1.06), (.05, .56, .07), .012, m="shell"); parts.append(part("Pusher"))
    D = V((-.05, 0, 1.040)); i = len(sk.OBJ); slab(D, X, Y, cham(-.27, .27, -.31, .31, .07), .014, "steel", .002); loft([(D.z + .01, .23, .26, .06, D.x, 0), (D.z + .055, .19, .21, .06, D.x, 0)], "steel", .012); [box(D + V((x, 0, .06)), (.03, .30, .022), .006, m="steel") for x in (-.10, 0, .10)]; shrink(i, D); parts.append(part("Stamped"))
    piv = dict(Slide=(0, 0, SP), Crank=(CXX, 0, CZ), Conrod=(CXX, 0, CZ + e), Flywheel=c, Blank=F, Pusher=(-1.6, 0, 1.06), Stamped=D); par = dict(Conrod="Crank")
    def crank(Ln, K, fly):
        sl, cr = [], []
        for t, a in dense(Ln, lambda t: at(K, t), .05): r = math.radians(a); y = e * math.sin(r); sl.append((t, (0, 0, round(CZ + e * math.cos(r) - math.sqrt(L * L - y * y) - SP, 4)))); cr.append((t, (round(math.degrees(math.asin(y / L)) - a, 3), 0, 0)))
        ck = [(t, (round(at(K, t), 3), 0, 0)) for t, _ in sl]; return dict(Crank=dict(rot=slim(ck), ease="linear"), Slide=dict(pos=slim(sl), ease="linear"), Conrod=dict(rot=slim(cr), ease="linear"), Flywheel=fly)
    T = 6.0; ph = [(0, 0), (1.15, 0), (1.45, -9), (2.05, 180), (2.30, 180), (3.75, 366), (3.95, 360), (6, 360)]; dx = D.x - F.x
    M = dict(Idle=dict(length=4.0, loop=True, tracks=crank(4, [(0, 0), (1.5, 5), (3, -3), (4, 0)], spin(1, 4, 1)), events=[(3.0, "steam")]),
             Work=dict(length=T, loop=True, tracks={**crank(T, ph, spin(1, T, 6)), "Blank": dict(pos=[(0, (0, 0, 0)), (.15, (0, 0, 0)), (.95, (dx, 0, 0)), (2.12, (dx, 0, 0)), (2.4, (dx, 0, -.03)), (2.45, (0, 0, -.03)), (3.0, (0, 0, 0)), (T, (0, 0, 0))], scale=[(0, (1, 1, 1)), (2.03, (1, 1, 1)), (2.08, (.6, .6, .1)), (2.9, (.6, .6, .1)), (3.0, (1, 1, 1)), (T, (1, 1, 1))]), "Pusher": PX((0, 0), (.15, 0), (.95, dx), (1.05, dx), (1.8, 0), (T, 0)),
                       "Stamped": dict(pos=[(0, (0, 0, 0)), (3.5, (0, 0, 0)), (3.7, (0, 0, .03)), (4.3, (.62, 0, 0)), (4.6, (.98, 0, -.18)), (4.8, (1.36, 0, -.55)), (4.95, (1.41, 0, -.86)), (5.05, (1.41, 0, -.83)), (5.15, (1.41, 0, -.86)), (5.55, (1.41, 0, -.86)), (5.7, (1.41, 0, -.86)), (5.75, (0, 0, 0)), (T, (0, 0, 0))], rot=[(0, (0, 0, 0)), (4.2, (0, 0, 0)), (4.5, (0, 33, 0)), (4.8, (0, 38, 0)), (4.95, (0, 4, 0)), (5.7, (0, 0, 0)), (T, (0, 0, 0))], scale=[(0, (1, 1, 1)), (2.03, (1, 1, 1)), (2.08, (100, 100, 100)), (5.5, (100, 100, 100)), (5.65, (1, 1, 1)), (T, (1, 1, 1))])}, events=[(.95, "beep"), (2.05, "thud"), (2.06, "flash"), (2.35, "steam"), (4.95, "thud")]),
             Start=dict(length=3.6, loop=False, tracks={**crank(3.6, [(0, 0), (1.2, 0), (2.3, 70), (2.5, 66), (3.3, -3), (3.5, 0)], dict(rot=ax(1, [(0, 0), (.4, 0), (3.6, 720)]))), "Pusher": PX((0, 0), (.6, 0), (.9, .12), (1.3, 0))}, events=[(.1, "beep"), (1.2, "steam"), (3.4, "thud")]),
             Break=dict(length=2.6, loop=False, tracks={**crank(2.6, [(0, 0), (.2, 0), (.65, 150), (.78, 138), (.95, 148), (1.15, 145)], many(dict(rot=ax(1, [(0, 0), (.7, 300), (1.0, 330), (2.6, 410)])), dict(pos=[(0, (0, 0, 0)), (.65, (0, 0, 0)), (.8, (0, -.05, -.05)), (1.0, (0, -.04, -.04))]))), "Blank": many(RY((0, 0), (.7, 0), (.9, 12), (1.1, 8)), PX((0, 0), (.6, 0), (.9, .3)))}, events=[(.65, "thud"), (.66, "spark"), (.9, "steam")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(Slide=(6, 0, 0), Crank=(9, 0, 0), Conrod=(11, 0, 0), Flywheel=(0, -4, 0), Blank=(-5, 0, 0), Pusher=(-8, 0, 0), Stamped=(0, 6, 0)), points=dict(Use=(1.45, -1.10, 0), In=(-1.9, 0, 1.05), Out=(1.36, 0, .52), Fx=(.25, 0, 1.10))), M

def chem_lab():
    TX, VX = -.22, .16; CC = V((.0, .80, 0)); H = V((-.44, .80, 1.29))
    o = slab((0, 0, .82), X, Y, [(-.56, -1.24), (.36, -1.24), (.46, -1.14), (.46, .30), (.54, .42), (.54, 1.18), (.44, 1.28), (-.56, 1.28)], .11, "shell", .022); slab((0, 0, .925), X, Y, [(-.48, -1.16), (.34, -1.16), (.38, -1.10), (.38, .28), (-.48, .28)], .012, "steel", .003); box((-.04, .02, .77), (.86, 2.36, .12), .015, m="dark")
    loft([(.10, .40, .40, .10, -.06, -.76), (.74, .40, .40, .10, -.06, -.76)], "dark", .02); loft([(.10, .46, .44, .12, -.04, .80), (.74, .46, .44, .12, -.04, .80)], "shell", .02); [foot(x, y, .15, .11) for x in (-.36, .28) for y in (-1.02, -.5, .52, 1.08)]
    [slab((.34, -.76, z), Y, Z, cham(-.32, .32, -h, h, .04), .035, "shell", .014, bolts=.013, inset=.045) for z, h in ((.61, .10), (.34, .14))]; [box((.40, -.76, z), (.03, .24, .028), .008, m="gun") for z in (.61, .36)]; slab((.42, .80, .42), Y, Z, cham(-.30, .30, -.24, .24, .07), .03, "paint2", .012, bolts=.016, inset=.06); [box((.445, .80, .30 + k * .05), (.03, .36, .02), 0, (0, .5, 0), m="gun") for k in range(5)]
    [cyl((-.30 + .0, y, .12), (-.30, y, .66), .10, 24, .03, m=m) for y, m in ((-.16, "hazard"), (.08, "paint2"))]; [cyl((-.30, y, .65), (-.30, y, .74), .04, 12, m="steel") for y in (-.16, .08)]; box((-.30, -.04, .11), (.3, .6, .06), .01, m="dark")
    # 뒤 틀: 비스듬한 두 기둥과 덮개 들보
    for y in (-1.12, .30): slab((0, y, 0), X, Z, [(-.56, .84), (-.38, .84), (-.42, 1.6), (-.34, 2.14), (-.34, 2.30), (-.50, 2.30), (-.56, 2.1)], .09, "dark", .014, True); slab((0, y, 0), X, Z, [(-.42, 1.74), (-.38, 1.62), (VX + .06, 1.66), (VX + .10, 1.71), (VX + .10, 1.78), (-.38, 1.86)], .07, "shell", .012, True)
    poly([(-.56, 2.14), (-.10, 2.10), (-.02, 2.16), (-.02, 2.24), (-.16, 2.34), (-.56, 2.34)], -1.20, .38, .025, m="shell"); box((-.26, -.41, 2.112), (.16, 1.30, .02), .004, (0, .09, 0), m="EmitWhite"); [box((-.30, y, 2.345), (.22, .22, .03), .01, m="dark") for y in (-.85, -.41, .03)]; slab((-.515, -.41, 1.45), Y, Z, cham(-.66, .66, -.42, .42, .08), .02, "gun", .008); [box((-.485, -.41, z), (.03, 1.24, .025), .004, m="dark") for z in (1.20, 1.72)]
    box((VX, -.41, 1.70), (.07, 1.40, .055), .008, m="gun"); [box((VX + .037, -.41, 1.70 + z), (.012, 1.38, .012), 0, m="steel") for z in (-.018, .018)]
    [slab((-.535, y, 1.45), -Y, Z, cham(-.30, .30, -.36, .36, .07), .03, "shell", .012, bolts=.016, inset=.06) for y in (-.75, -.07)]; [box((-.57, -.75 + k * .08, 1.45), (.02, .03, .34), .005, m="dark") for k in range(-2, 3)]; slab((-.565, -.07, 1.45), -Y, Z, rect(.30, .34, .05), .018, "paint2", .008); [slab((-.48, y, .42), -Y, Z, cham(-.28, .28, -.22, .22, .06), .025, "shell", .012, bolts=.014, inset=.05) for y in (-.76,)]
    # 유리관 넷
    TB = [(-.92, .115, 1.96), (-.60, .085, 1.80), (-.29, .115, 1.96)]
    for y, r, t in TB: cyl((TX, y, .92), (TX, y, 1.03), r * 1.28, 32, .012, m="dark"); cyl((TX, y, 1.03), (TX, y, 1.05), r * 1.12, 32, m="steel"); cyl((TX, y, 1.05), (TX, y, t - .10), r, 36, m="Glass"); cyl((TX, y, t - .10), (TX, y, t), r * 1.25, 32, .014, m="shell"); cyl((TX, y, t), (TX, y, t + .05), r * .5, 20, .005, m="steel"); hose([(TX, y, t + .04), (TX, y, t + .12), (TX - .10, y, t + .16), (TX - .20, y, 2.2)], .018); [cyl((TX + r * 1.13 * math.cos(a), y + r * 1.13 * math.sin(a), 1.02), (TX + r * 1.13 * math.cos(a), y + r * 1.13 * math.sin(a), t - .08), .010, 8, m="steel") for a in (.4, 2.5, 4.6)]
    cyl((TX, -.60, 1.05), (TX, -.60, 1.42), .070, 24, m="EmitAmber"); helix(1.12, 1.66, .118, .100, .09, .014, "copper", 28); xf(len(sk.OBJ) - 1, Matrix.Translation((TX, -.60, 0)))
    ball((TX, .08, 1.24), .155, m="Glass"); cyl((TX, .08, 1.38), (TX, .08, 1.60), .045, 20, m="Glass"); cyl((TX, .08, 1.58), (TX, .08, 1.64), .06, 20, .006, m="dark"); cyl((TX, .08, .92), (TX, .08, 1.02), .13, 32, .012, m="dark"); lathe([(.05, 1.02), (.125, 1.02), (.125, 1.09), (.10, 1.10), (.05, 1.07)], "gun", 28, .004, (TX, .08, 0)); hose([(TX, .08, 1.63), (TX, .08, 1.76), (TX - .08, -.06, 1.86), (TX, -.26, 2.06), (TX, -.29, 2.0)], .014, "copper"); lathe([(.002, 1.10), (.06, 1.115), (.115, 1.15), (.138, 1.21), (.139, 1.235), (.002, 1.235)], "EmitGreen", 28, 0, (TX, .08, 0))
    # 시험관 줄
    box((VX, -.45, .965), (.13, 1.22, .055), .01, m="dark"); box((VX, -.45, 1.055), (.11, 1.20, .014), .003, m="gun"); [box((VX, y, 1.0), (.10, .02, .10), .003, m="gun") for y in (-1.05, .15)]
    VY = [-.99 + .18 * k for k in range(7)]
    for k, y in enumerate(VY): cyl((VX, y, .975), (VX, y, 1.125), .026, 16, m="Glass"); cyl((VX, y, .98), (VX, y, 1.04 + .012 * (k % 3)), .019, 12, m=("EmitGreen", "EmitCoil", "EmitAmber")[k % 3]); lathe([(.019, 1.115), (.031, 1.115), (.031, 1.135), (.019, 1.135)], "steel", 16, 0, (VX, y, 0))
    # 원심분리기 통
    lathe([(.02, .93), (.46, .93), (.47, .99), (.43, 1.10), (.43, 1.21), (.41, 1.26), (.33, 1.26), (.32, 1.23), (.32, 1.01), (.02, 1.0)], "shell", 48, .010, CC); lathe([(.425, 1.115), (.445, 1.115), (.445, 1.165), (.425, 1.165)], "dark", 48, .004, CC); cyl(CC + Z * 1.0, CC + Z * 1.012, .315, 40, m="rubber"); box((H.x + .03, .80, 1.16), (.12, .34, .20), .015, m="dark"); cyl(H - Y * .20, H + Y * .20, .035, 16, .004, m="steel"); slab((.415, .80, 1.05), Y, Z + X * -.2, rect(.22, .09, .015), .03, "dark", .006); slab((.446, .80, 1.05), Y, Z + X * -.2, rect(.15, .03, .005), .006, "EmitCoil", 0); console((.36, .20, 1.10), .22, .18, .6); box((.33, .20, .98), (.12, .2, .12), .01, m="dark")
    parts = [part("Frame")]
    for n, y, m in (("SwirlA", -.92, "EmitGreen"), ("SwirlB", -.29, "EmitCoil")): i = len(sk.OBJ); [(helix(1.06, 1.84, .066, .026, .26, .013, m, 20), xf(len(sk.OBJ) - 1, Matrix.Rotation(math.pi * k, 4, "Z"))) for k in (0, 1)]; cyl((0, 0, 1.05), (0, 0, 1.86), .026, 12, m="steel"); xf(i, Matrix.Translation((TX, y, 0))); parts.append(part(n))
    q = random.Random(2); [dot((TX + .055 * math.cos(k * 2.1), -.60 + .055 * math.sin(k * 2.1), 1.44 + (k % 6) * .04), q.uniform(.007, .012), "EmitWhite") for k in range(9)]; parts.append(part("BubblesA")); [dot((TX + .07 * math.cos(k * 2.3), .08 + .07 * math.sin(k * 2.3), 1.245 + (k % 4) * .022), q.uniform(.008, .013), "EmitWhite") for k in range(8)]; parts.append(part("BubblesB"))
    cy = -.45; box((VX, cy, 1.70), (.13, .17, .11), .014, m="shell"); box((VX + .07, cy, 1.71), (.012, .09, .02), .002, m="EmitCoil"); box((VX, cy, 1.625), (.09, .12, .05), .01, m="dark"); parts.append(part("Carriage"))
    cyl((VX, cy, 1.38), (VX, cy, 1.86), .030, 16, .004, m="steel"); cyl((VX, cy, 1.40), (VX, cy, 1.56), .045, 20, .008, m="shell"); cyl((VX, cy, 1.34), (VX, cy, 1.41), .016, 16, r2=.035, m="dark"); cyl((VX, cy, 1.21), (VX, cy, 1.35), .005, 10, r2=.012, m="steel"); cyl((VX, cy, 1.86), (VX, cy, 1.89), .042, 16, .005, m="dark"); parts.append(part("Needle"))
    cyl(CC + Z * 1.0, CC + Z * 1.20, .07, 24, .010, r2=.05, m="gun"); lathe([(.05, 1.10), (.12, 1.12), (.235, 1.17), (.24, 1.19), (.12, 1.155), (.05, 1.14)], "steel", 40, .003, CC); cyl(CC + Z * 1.19, CC + Z * 1.23, .035, 6, .005, m="steel")
    for k in range(8): d = rad(k * 45); p = CC + d * .185 + Z * 1.19; u = (d * .55 - Z).normalized(); cyl(p - u * .05, p + u * .13, .028, 14, .004, m="dark" if k % 2 else "gun"); cyl(p - u * .075, p - u * .045, .022, 14, .004, m="EmitGreen" if k == 0 else "shell")
    parts.append(part("Rotor"))
    i = len(sk.OBJ); lathe([(.24, 1.27), (.42, 1.27), (.44, 1.29), (.42, 1.33), (.34, 1.36), (.25, 1.36)], "shell", 48, .010, CC); cyl(CC + Z * 1.30, CC + Z * 1.32, .255, 40, m="Glass"); [bt(CC + rad(a) * .36 + Z * 1.352, Z, .012) for a in range(20, 380, 45)]; box((H.x + .07, .80, 1.31), (.18, .26, .07), .012, m="dark"); box((.42, .80, 1.31), (.09, .16, .05), .012, m="dark"); xf(i, about(H, Y, -105)); parts.append(part("Lid"))
    piv = dict(SwirlA=(TX, -.92, 1.05), SwirlB=(TX, -.29, 1.05), BubblesA=(TX, -.6, 1.44), BubblesB=(TX, .08, 1.25), Carriage=(VX, cy, 1.7), Needle=(VX, cy, 1.5), Rotor=CC + Z * 1.0, Lid=H); par = dict(Needle="Carriage")
    bub = lambda T, c, d: dict(pos=[k for j in range(int(T / c)) for k in ((round(j * c, 3), (0, 0, 0)), (round((j + 1) * c - .02, 3), (0, 0, d)))] + [(T, (0, 0, 0))], scale=[k for j in range(int(T / c)) for k in ((round(j * c, 3), (.7,) * 3), (round(j * c + c * .2, 3), (1,) * 3), (round((j + 1) * c - .02, 3), (.6, .6, .8)))] + [(T, (.7,) * 3)], ease="linear"); sw = lambda T, a, b: dict(SwirlA=spin(2, T, -a), SwirlB=spin(2, T, -b))
    st = [VY[k] - cy for k in (0, 5, 2, 6)]; ck, nk, t = [(0, 0)], [(0, 0)], .1
    for y in st: ck += [(round(t, 2), ck[-1][1]), (round(t + .8, 2), y + (.012 if y > ck[-1][1] else -.012)), (round(t + .95, 2), y)]; nk += [(round(t + 1.0, 2), 0), (round(t + 1.3, 2), -.145), (round(t + 1.6, 2), -.145), (round(t + 1.9, 2), 0)]; t += 1.95
    ck += [(round(t, 2), st[-1]), (round(t + .8, 2), 0), (9, 0)]; nk += [(9, 0)]
    M = dict(Idle=dict(length=6.0, loop=True, tracks={**sw(6, 1, 1), "BubblesA": bub(6, 2, .10), "BubblesB": bub(6, 1.5, .05), "Carriage": PY((0, 0), (2, 0), (2.8, .18), (4.6, .18), (5.4, 0), (6, 0))}, events=[]),
             Work=dict(length=9.0, loop=True, tracks={**sw(9, 6, 5), "BubblesA": bub(9, .9, .12), "BubblesB": bub(9, .6, .06), "Rotor": spin(2, 9, 36), "Lid": RY((0, 105), (4.5, 105.4), (9, 105)), "Carriage": PY(*ck), "Needle": PZ(*nk)}, events=[(1.4, "beep"), (3.35, "beep"), (5.3, "beep"), (7.25, "beep")]),
             Start=dict(length=3.4, loop=False, tracks={**sw(3.4, 1, 1), "Lid": RY((0, 0), (.3, -4), (1.3, 107), (1.42, 103), (1.55, 105), (3.4, 105)), "Rotor": dict(rot=ax(2, [(0, 0), (1.6, 0), (2.4, 360), (3.4, 1800)])), "Needle": PZ((0, 0), (.4, 0), (.8, -.06), (1.2, 0))}, events=[(1.35, "thud"), (1.6, "beep")]),
             Open=dict(length=1.4, loop=False, tracks=dict(Lid=RY((0, 105), (.2, 106), (1.1, -4), (1.25, 1.5), (1.4, 0))), events=[(.1, "steam"), (1.1, "thud")]),
             Break=dict(length=2.4, loop=False, tracks=dict(Lid=RY((0, 105), (.15, 60), (.3, 78), (.5, 38), (.7, 46), (.9, 40)), Rotor=many(dict(rot=[(0, (0, 0, 0)), (.5, (4, 6, 540)), (1.2, (9, -7, 800)), (2.0, (8, -9, 860))]), PZ((0, 0), (.3, .05), (.6, .01))), Carriage=many(PY((0, 0), (.3, .22), (.45, .19)), RX((0, 0), (.5, 0), (.9, 17), (1.1, 11), (1.3, 14))), Needle=PZ((0, 0), (.5, 0), (.8, -.16), (.9, -.13)), SwirlA=PZ((0, 0), (.4, 0)), SwirlB=dict(scale=[(0, (1, 1, 1)), (.6, (1, 1, 1)), (2.2, (1, 1, .25))])), events=[(.12, "spark"), (.5, "flash"), (.7, "steam")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(SwirlA=(5, 0, 0), SwirlB=(6, 0, 0), BubblesA=(7, 0, 0), BubblesB=(8, 0, 0), Carriage=(4, 0, 0), Needle=(4.6, 0, 0), Rotor=(0, 0, 4), Lid=(0, 4, 0)), points=dict(Use=(1.15, -.35, 0), In=(VX, VY[0], 1.13), Out=(VX, VY[-1], 1.13), Fx=tuple(CC + Z * 1.3))), M

def arc(R, a0, a1, n): return [(R * math.cos(math.radians(a0 + (a1 - a0) * k / n)), R * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
def research_bench():
    C = V((0, 0, 1.58)); RA, RB, RC = .66, .54, .42
    # 받침: 여덟모 기둥, 접시
    loft([(.05, .70, .70, .28), (.16, .70, .70, .28)], "dark", .02); o = loft([(.13, .64, .64, .26), (.30, .64, .64, .26), (.44, .42, .42, .17), (.62, .42, .42, .17), (.78, .56, .56, .23)], "shell", .025); cut(o, [box((0, s * .43, .53), (.40, .07, .12), 0) for s in (-1, 1)]); [foot(d.x, d.y, .12, .13) for d in (rad(a) * .72 for a in (45, 135, 225, 315))]
    lathe([(.02, .76), (.60, .76), (.64, .80), (.64, .85), (.58, .88), (.46, .83), (.02, .83)], "dark", 48, .010); lathe([(.50, .846), (.54, .866), (.54, .872), (.50, .852)], "EmitCoil", 48, 0); [cyl(rad(a) * .30 + Z * .82, rad(a) * .27 + Z * .92, .045, 16, r2=.03, m="gun") for a in range(30, 390, 60)]; [cyl(rad(a) * .27 + Z * .918, rad(a) * .27 + Z * .926, .022, 12, m="EmitCoil") for a in range(30, 390, 60)]
    cyl((0, 0, .82), (0, 0, C.z - RA - .02), .05, 20, .006, m="steel"); cyl((0, 0, .82), (0, 0, .87), .11, 24, .01, m="gun")
    # C자 집게팔: 받침 뒤에서 위로 감아 올라 고리의 위 축을 잡는다
    ap = lambda R, a0, a1, n=16: [(C.x + x, C.z + z) for x, z in arc(R, a0, a1, n)]
    slab((0, 0, 0), X, Z, ap(1.00, 246, 84, 20) + ap(.80, 84, 246, 20), .15, "dark", .014, True)
    for s in (-1, 1): [slab((0, s * .085, 0), X, Z, ap(1.04, a0, a1, 6) + ap(.80, a1, a0, 6), .07, "shell", .014, True) for a0, a1 in ((236, 196), (190, 150), (144, 104))]; [bt((C.x + .92 * math.cos(math.radians(a)), s * .12, C.z + .92 * math.sin(math.radians(a))), Y * s, .018) for a in (230, 202, 184, 156, 138, 110)]
    slab((0, 0, 0), X, Z, ap(.795, 228, 112, 14) + ap(.785, 112, 228, 14), .045, "EmitCoil", 0, True); slab((0, 0, 0), X, Z, [(-.72, .55), (-.40, .55), (-.40, .80), (-.52, .96), (-.72, 1.0)], .34, "shell", .025, True)
    cyl(C + Z * (RA + .02), C + Z * 1.02, .06, 24, .008, m="steel"); loft([(C.z + .76, .13, .13, .05), (C.z + 1.02, .18, .18, .07), (C.z + 1.10, .13, .13, .05)], "shell", .018); [hose([(-.10, s * .06, C.z + 1.06), (-.45, s * .16, C.z + 1.02), (-.90, s * .15, C.z + .62), (-1.06, s * .12, C.z), (-.92, s * .14, 1.0), (-.62, s * .18, .74)], .020) for s in (-1, 1)]
    # 초승달 책상(앞)
    a0, a1 = -72, 72; slab((0, 0, .88), X, Y, arc(1.30, a0, a1, 14) + arc(.80, a1, a0, 14), .07, "shell", .018); slab((0, 0, .80), X, Y, arc(1.22, a0 + 3, a1 - 3, 12) + arc(.84, a1 - 3, a0 + 3, 12), .085, "dark", .012); slab((0, 0, .948), X, Y, arc(1.10, a0 + 5, a1 - 5, 14) + arc(.86, a1 - 5, a0 + 5, 14), .008, "gun", .002)
    for a in (-52, 52): d = rad(a); t = Z.cross(d); slab((0, 0, 0), d, Z, [(.50, .30), (.62, .30), (.98, .62), (1.18, .80), (.88, .80), (.56, .58)], .10, "dark", .015, True); slab(d * 1.04, d, Z, [(-.03, .06), (.06, .06), (.10, .80), (-.06, .80)], .12, "dark", .014, True); cyl(d * 1.05, d * 1.05 + Z * .06, .14, 24, .012, m="gun")
    for a in (-40, 40): d = rad(a); u = Z.cross(d); v = (Z * .86 + d * -.5).normalized(); p = d * 1.20 + Z * .99; slab(p - u.cross(v) * .05, u, v, rect(.50, .22, .03), .05, "dark", .012); slab(p, u, v, rect(.44, .16, .015), .006, "rubber", 0); [slab(p + u.cross(v) * .006 - u * (.10 - .03 * j) + v * (.045 - .04 * j), u, v, rect(.22 - .05 * j, .012, .003), .003, "EmitCoil", 0) for j in range(3)]; [slab(p + u * (.12 + .045 * j) , u, v, rect(.03, .09, .006), .012, ("gun", "gun", "hazard")[j], .003) for j in range(3)]
    slab(rad(0) * 1.305 + Z * .915, Y, Z, rect(.5, .035, .01), .012, "gun", .003)
    for k, a in enumerate((-66, -60, -54)): p = rad(a) * .95 + Z * .955; cyl(p, p + Z * .03, .040, 20, .004, m="dark"); cyl(p + Z * .03, p + Z * .15, .034, 20, m="Glass"); cyl(p + Z * .15, p + Z * .175, .040, 20, .004, m="shell"); chunk(p + Z * .07, .022, k, ("copper", "steel", "rock")[k])
    # 화면 팔 기둥(+Y 뒤)
    P = V((-.46, 1.02, 0)); loft([(.05, .24, .24, .10, P.x, P.y), (.14, .24, .24, .10, P.x, P.y), (.24, .12, .12, .05, P.x, P.y)], "dark", .015); cyl(P + Z * .2, P + Z * 1.42, .065, 24, .006, m="gun"); loft([(.62, .10, .10, .04, P.x, P.y), (1.24, .10, .10, .04, P.x, P.y)], "shell", .014); cyl(P + Z * 1.38, P + Z * 1.45, .11, 28, .01, m="dark"); slab(P + X * .102 + Z * .94, Y, Z, rect(.03, .34, .008), .008, "EmitCoil", 0); hose([(P.x, P.y - .1, .2), (P.x - .05, .75, .06), (-.55, .5, .12)], .025)
    parts = [part("Frame")]
    # 고리 셋: 바깥(세로축) → 가운데(가로축) → 안쪽
    i = len(sk.OBJ); lathe([(RA - .035, -.035), (RA + .02, -.045), (RA + .03, -.03), (RA + .03, .03), (RA + .02, .045), (RA - .035, .035)], "shell", 64, .005, C, "y"); [box(C + V((math.cos(a), 0, math.sin(a))) * RA, (.09, .12, .11), .014, (0, -a, 0), m="dark") for a in (0, math.pi / 2, math.pi, -math.pi / 2)]; [slab(C + V((math.cos(a), 0, math.sin(a))) * RA + Y * s * .042, V((-math.sin(a), 0, math.cos(a))) * s, V((math.cos(a), 0, math.sin(a))), rect(.13, .018, .004), .005, "EmitCoil", 0) for a in (.785, 2.356, 3.927, 5.498) for s in (-1, 1)]; [cyl(C + X * s * (RB + .01), C + X * s * (RA + .01), .022, 14, m="steel") for s in (-1, 1)]; parts.append(part("RingOuter"))
    lathe([(RB - .03, -.028), (RB + .02, -.036), (RB + .02, .036), (RB - .03, .028)], "gun", 56, .005, C); [box(C + rad(a) * RB, (.10, .10, .085), .012, (0, 0, math.radians(a)), m="dark") for a in (0, 90, 180, 270)]; [cyl(C + Y * s * (RC + .01), C + Y * s * (RB + .01), .020, 14, m="steel") for s in (-1, 1)]; [slab(C + rad(a) * RB + Z * s * .033, rad(a + 90) * s, rad(a), rect(.12, .016, .004), .005, "EmitCoil", 0) for a in (45, 135, 225, 315) for s in (-1, 1)]; parts.append(part("RingMid"))
    lathe([(RC - .022, -.05), (RC + .012, -.04), (RC + .012, .04), (RC - .022, .05)], "steel", 48, .004, C, "x"); [(cyl(C + V((0, math.cos(a), math.sin(a))) * (RC - .02), C + V((0, math.cos(a), math.sin(a))) * (RC - .10), .034, 14, r2=.014, m="dark"), cyl(C + V((0, math.cos(a), math.sin(a))) * (RC - .10), C + V((0, math.cos(a), math.sin(a))) * (RC - .112), .012, 10, m="EmitCoil")) for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)]; parts.append(part("RingInner"))
    chunk(C, .165, 5, "rock", 2); q = random.Random(8)
    for k in range(7): d = V((q.uniform(-1, 1), q.uniform(-1, 1), q.uniform(-.7, 1))).normalized(); r = q.uniform(.020, .036); l = q.uniform(.19, .26); cyl(C + d * .06, C + d * (l - .03), r, 6, m="EmitCyan"); cyl(C + d * (l - .03), C + d * (l + .02), r, 6, r2=.003, m="EmitCyan")
    parts.append(part("Sample"))
    J = P + Z * 1.45; K = J + V((.44, .10, .12)); d = (K - J); d.z = 0; d.normalize(); n = Z.cross(d); cyl(J, J + Z * .12, .085, 24, .01, m="gun"); [slab(J + n * s * .05, d, Z, [(-.10, .02), (.02, .02), (.46, .10), (.50, .20), (.40, .22), (-.10, .12)], .035, "shell", .012, True) for s in (-1, 1)]; hose([J + Z * .10 - d * .06, J + Z * .22, K + Z * .10 - d * .1, K + Z * .04], .015); cyl(K - Z * .08, K + Z * .11, .055, 20, .008, m="dark"); parts.append(part("ScreenArm"))
    f = V((.93, -.36, 0)).normalized(); u = Z.cross(f); v = (Z + f * .10).normalized(); cyl(K + f * .02 + Z * .02, K + f * .14 + Z * .02, .04, 16, .005, m="gun"); box(K + f * .13 + Z * .02, (.05, .5, .08), .012, (0, 0, math.atan2(f.y, f.x)), m="dark"); screen(K + f * .20 + Z * .17, u, v, .62, .36); screen(K + f * .20 - Z * .19 + u * .06, u, v, .44, .22, 3); parts.append(part("Screens"))
    M_ = about(C, Z, 28); xk = lambda ps, M: [p.data.transform(M) for p in ps]
    piv = dict(RingOuter=C, RingMid=C, RingInner=C, Sample=C, ScreenArm=J, Screens=K); par = dict(RingMid="RingOuter", RingInner="RingMid", Screens="ScreenArm"); S0 = dict(RingOuter=28, RingMid=35, RingInner=30)
    # 쉬는 자세를 비스듬히: 자식까지 함께 돌려 굽는다
    by = {o.name: o for o in parts}; m1 = about(C, Z, 28); m2 = m1 @ about(C, X, 35); m3 = m2 @ about(C, Y, 30); by["RingOuter"].data.transform(m1); by["RingMid"].data.transform(m2); by["RingInner"].data.transform(m3)
    def turn_keys(T, A, B, D, step=.05):
        """고리 각(바깥 Z, 가운데 X, 안쪽 Y)을 쉬는 자세에서의 회전으로 바꾼다. 부품 축은 모델 축이라 자세 행렬로 풀어야 맞는다."""
        o = dict(RingOuter=[], RingMid=[], RingInner=[]); last = {}
        for t, _ in dense(T, lambda t: 0, step):
            a, b, c = (math.radians(at(K_, t) + z) for K_, z in ((A, 28), (B, 35), (D, 30))); g1 = Matrix.Rotation(a, 3, "Z"); g2 = g1 @ Matrix.Rotation(b, 3, "X"); g3 = g2 @ Matrix.Rotation(c, 3, "Y"); r1, r2, r3 = (m.to_3x3() for m in (m1, m2, m3)); w1, w2, w3 = g1 @ r1.inverted(), g2 @ r2.inverted(), g3 @ r3.inverted()
            for n_, m in (("RingOuter", w1), ("RingMid", w1.inverted() @ w2), ("RingInner", w2.inverted() @ w3)):
                e_ = m.to_euler("XYZ", last[n_]) if n_ in last else m.to_euler("XYZ"); last[n_] = e_; o[n_].append((t, tuple(round(math.degrees(v_), 2) for v_ in e_)))
        return {k_: dict(rot=slim(v_), ease="linear") for k_, v_ in o.items()}
    lin = lambda T, n_: [(T * k / 60, 360 * n_ * k / 60) for k in range(61)]; bob = lambda T, h: [(0, (0, 0, 0)), (T / 4, (0, 0, h)), (T * .75, (0, 0, -h)), (T, (0, 0, 0))]
    M = dict(Idle=dict(length=8.0, loop=True, tracks={**turn_keys(8, lin(8, 1), [(0, 0), (4, 24), (8, 0)], [(0, 0), (3, -20), (8, 0)], .1), "Sample": many(RZ((0, 0), (4, 180), (8, 360)), dict(pos=bob(8, .012))), "ScreenArm": RZ((0, 0), (3, 3), (5, 3), (8, 0))}, events=[]),
             Work=dict(length=8.0, loop=True, tracks={**turn_keys(8, lin(8, 2), lin(8, 3), lin(8, -4)), "Sample": many(dict(rot=[(8 * k / 16, (0, 0, -360 * k / 16)) for k in range(17)]), dict(pos=bob(8, .03))), "ScreenArm": RZ((0, 0), (1.2, 0), (2.4, 22), (2.6, 20), (5.0, 20), (6.4, -5), (6.8, 0), (8, 0)), "Screens": RZ((0, 0), (1.6, 0), (2.8, -26), (3.0, -24), (5.0, -24), (6.6, 4), (7, 0), (8, 0))}, events=[(1.2, "beep"), (2.6, "beep"), (4.0, "flash"), (6.8, "beep")]),
             Start=dict(length=4.0, loop=False, tracks={**turn_keys(4, [(0, 0), (.4, 0), (.7, -8), (4, 360)], [(0, 0), (.9, 0), (1.1, 6), (4, -360)], [(0, 0), (1.4, 0), (4, 360)]), "Sample": PZ((0, -.10), (1.0, -.10), (1.9, .02), (2.3, -.008), (2.7, 0)), "ScreenArm": RZ((0, 0), (.2, 0), (1.0, -14), (1.8, 2), (2.1, 0))}, events=[(.1, "beep"), (1.0, "flash")]),
             Break=dict(length=2.8, loop=False, tracks={**turn_keys(2.8, [(0, 0), (.5, 150), (.6, 140), (.9, 162), (1.1, 158)], [(0, 0), (.7, -170), (.9, -112), (1.15, -140), (1.4, -128), (1.7, -132)], [(0, 0), (.9, 260), (1.3, 215), (1.7, 240), (2.1, 232)]), "Sample": many(PZ((0, 0), (.55, 0), (1.0, -.50), (1.12, -.46), (1.25, -.50)), dict(rot=[(0, (0, 0, 0)), (.55, (0, 0, 90)), (1.0, (70, 20, 160)), (1.3, (80, 25, 170))])), "ScreenArm": RZ((0, 0), (.5, 0), (.9, 40), (1.1, 34), (1.3, 38)), "Screens": dict(rot=[(0, (0, 0, 0)), (.6, (0, 0, 0)), (1.0, (22, 0, -14)), (1.2, (13, 0, -10)), (1.45, (18, 0, -12))])}, events=[(.5, "flash"), (.55, "spark"), (1.0, "thud")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(RingOuter=(0, -5, 0), RingMid=(0, -8, 0), RingInner=(0, -11, 0), Sample=(0, -13, 0), ScreenArm=(5, 5, 0), Screens=(8, 5, 0)), points=dict(Use=(1.75, 0, 0), In=tuple(C), Fx=tuple(C))), M

def weapon_bench():
    GZ = 1.20; yA, yB = -.24, .40; XR = .06; RZ_ = 2.28; tA, tB = -.42, .66                # 총 중심 높이, 집게 둘, 천장 레일, 공구 둘의 쉬는 자리
    slab((0, 0, .84), X, Y, [(-.46, -1.22), (.36, -1.22), (.48, -1.08), (.48, -.42), (.40, -.32), (.40, .56), (.48, .66), (.48, 1.08), (.36, 1.22), (-.46, 1.22)], .11, "shell", .024); box((-.02, 0, .79), (.84, 2.28, .12), .015, m="dark"); slab((0, 0, .945), X, Y, [(-.34, -.86), (.32, -.86), (.32, .92), (-.34, .92)], .014, "rubber", .003)
    [slab((-.51, y, 1.42), -Y, Z, cham(-.44, .44, -.40, .40, .10), .03, "shell", .015, bolts=.02, inset=.08) for y in (-.50, .50)]; [box((-.53, y, 1.42), (.05, .10, .92), .012, m="gun") for y in (0,)]; [box((-.545, -.50 + k * .09, 1.42), (.02, .035, .36), .005, m="dark") for k in range(-3, 4)]; slab((-.54, .50, 1.42), -Y, Z, rect(.42, .34, .05), .02, "paint2", .01); hose([(-.52, .06, .98), (-.60, .08, .80), (-.58, .30, .55), (-.40, .50, .56)], .024)
    # 왼쪽 서랍장, 오른쪽 다리와 공구 갈이
    loft([(.10, .42, .38, .08, -.02, -.80), (.76, .42, .38, .08, -.02, -.80)], "dark", .02); [(slab((.40, -.80, z), Y, Z, cham(-.32, .32, -h, h, .035), .04, "shell", .014), box((.465, -.80, z + h * .4), (.035, .26, .028), .008, m="gun"), [box((.45, -.80 + s * .16, z + h * .4), (.03, .03, .04), .005, m="dark") for s in (-1, 1)]) for z, h in ((.67, .065), (.52, .065), (.29, .14))]
    for x in (-.34, .30): slab((x, 0, 0), Y, Z, [(.72, .05), (1.14, .05), (1.14, .14), (1.06, .78), (.84, .78), (.80, .16)], .12, "dark", .018, True)
    slab((0, 1.13, .44), -X, Z, cham(-.34, .34, -.26, .28, .08), .05, "shell", .018, bolts=.02, inset=.08); box((-.02, .60, .16), (.60, .7, .05), .012, m="gun"); [cyl((x, y, .185), (x, y, .50), .075, 20, .015, m=m) for x, y, m in ((-.15, .45, "paint2"), (-.15, .66, "hazard"), (.08, .50, "gun"))]; [cyl((x, y, .50), (x, y, .56), .03, 12, m="steel") for x, y in ((-.15, .45), (-.15, .66), (.08, .50))]; [foot(x, y, .12, .12) for x in (-.34, .28) for y in (-1.02, -.58)]
    # 뒤 벽: 공구와 갈아 끼울 총열·탄창
    slab((-.46, 0, 0), Y, Z, [(-1.12, .94), (1.12, .94), (1.12, 1.86), (1.00, 1.98), (-1.00, 1.98), (-1.12, 1.86)], .05, "dark", .014); slab((-.408, 0, 0), Y, Z, cham(-1.02, 1.02, 1.24, 1.88, .08), .012, "gun", .004); W0 = -.38
    for k, (y, l, m) in enumerate(((-.90, .44, "gun"), (-.80, .52, "steel"), (-.70, .38, "gun"))): cyl((W0, y, 1.32), (W0, y, 1.32 + l), .020, 16, m=m); [cyl((W0, y, 1.32 + l * e), (W0, y, 1.32 + l * e + .035), .032, 16, .004, m="dark") for e in (.04, .5, .86)]; [box((W0 - .012, y, 1.32 + l * e), (.03, .07, .025), .004, m="shell") for e in (.25, .75)]
    [slab((W0 - .02, y, 1.62), Y, Z, [(-.045, -.15), (.03, -.15), (.05, .10), (-.03, .10)], .045, "dark", .008) for y in (-.52, -.40, -.28)]; [slab((W0 - .02, y, 1.36), Y, Z, cham(-.045, .045, -.05, .05, .012), .05, "shell", .008) for y in (-.52, -.40, -.28)]; lens((W0, -.10, 1.66), .05); cyl((W0 - .0, -.10, 1.36), (W0, -.10, 1.52), .035, 20, .005, m="dark")
    for k, y in enumerate((.10, .20, .30, .40)): cyl((W0, y, 1.72), (W0, y, 1.52), .020, 12, .004, m="rubber"); cyl((W0, y, 1.52), (W0, y, 1.36 + .03 * (k % 2)), .009, 8, m="steel"); box((W0 - .01, y, 1.74), (.03, .05, .03), .005, m="dark")
    slab((W0 - .01, .62, 1.56), Y, Z, [(-.03, -.20), (.03, -.20), (.03, .10), (.08, .15), (.08, .22), (.03, .18), (-.03, .18), (-.08, .22), (-.08, .15), (-.03, .10)], .02, "steel", .004); screen((-.36, .90, 1.56), Y, Z, .24, .34, 5)
    # 천장 레일을 매단 두 팔
    for s in (-1, 1):
        y = s * 1.06; slab((0, y, 0), X, Z, [(-.56, .40), (-.38, .40), (-.38, 1.72), (-.28, 2.10), (-.02, 2.26), (.26, 2.30), (.26, 2.46), (-.10, 2.46), (-.42, 2.28), (-.56, 1.90)], .13, "dark", .02, True); slab((0, y + s * .075, 0), X, Z, [(-.54, 1.30), (-.42, 1.30), (-.41, 1.76), (-.31, 2.14), (-.06, 2.30), (.16, 2.33), (.16, 2.43), (-.09, 2.43), (-.39, 2.26), (-.54, 1.88)], .05, "shell", .014, True); [bt((x, y + s * .10, z), Y * s, .018) for x, z in ((-.48, 1.38), (-.47, 1.82), (-.30, 2.22), (.10, 2.38))]
    box((XR, 0, RZ_ + .07), (.12, 2.30, .10), .014, m="gun"); [box((XR + s * .045, 0, RZ_ + .008), (.022, 2.24, .03), .004, m="steel") for s in (-1, 1)]; slab((0, 0, 0), X, Z, [(-.04, 2.40), (.17, 2.40), (.13, 2.50), (0, 2.50)], 1.5, "shell", .018, True); [box((.215, y, 2.385), (.05, .62, .055), .010, m="dark") for y in (-.42, .42)]; [slab((.205, y, 2.354), Y, X, rect(.56, .035, .006), .006, "EmitWhite", 0) for y in (-.42, .42)]
    console((.44, -.90, 1.04), .26, .18, .7) if 0 else None
    # 집게가 미끄러지는 앞뒤 홈과 받침
    for y in (yA, yB): box((0, y, .975), (.52, .13, .05), .010, m="gun"); [box((0, y + s * .045, 1.003), (.50, .016, .012), .002, m="steel") for s in (-1, 1)]; loft([(.99, .035, .05, .01, 0, y), (1.115, .022, .045, .008, 0, y)], "dark", .006); box((0, y, 1.122), (.04, .085, .014), .003, m="rubber"); cyl((.27, y, .985), (.33, y, .985), .035, 16, .005, m="dark"); cyl((.33, y, .985), (.345, y, .985), .05, 6, .006, m="steel")
    slab((.485, .02 + .10, .885), Y, Z, rect(.30, .05, .01), .010, "gun", .003); slab((.49, -.80, .89), Y, Z, rect(.16, .028, .006), .008, "EmitCoil", 0); box((.10, -.98, .975), (.30, .26, .04), .01, m="dark"); [cyl((.02 + .08 * k, -.98, .99), (.02 + .08 * k, -.98, 1.05), .022, 14, .003, m=("steel", "copper", "steel")[k]) for k in range(3)]; console((.24, .98, 1.10), .24, .18, .6); box((.20, .98, .98), (.12, .16, .10), .01, m="dark")
    parts = [part("Frame")]; piv, par = {}, {}
    for n, y in (("ClampA", yA), ("ClampB", yB)):
        for f, s in (("Front", 1), ("Back", -1)):
            box((s * .165, y, 1.035), (.13, .11, .06), .010, m="dark"); slab((0, y, 0), X * s, Z, [(.115, 1.02), (.225, 1.02), (.225, 1.09), (.165, 1.20), (.155, 1.27), (.120, 1.29), (.098, 1.27), (.098, 1.13), (.115, 1.10)], .085, "shell", .012, True); slab((0, y, 0), X * s, Z, [(.150, 1.04), (.215, 1.04), (.160, 1.17), (.145, 1.17)], .105, "dark", .006, True)
            slab((0, y, 0), X * s, Z, [(.086, 1.135), (.100, 1.13), (.100, 1.268), (.086, 1.262)], .075, "rubber", .003, True); [box((s * .084, y, GZ + e), (.006, .07, .012), 0, m="dark") for e in (-.04, -.01, .02, .05)]; bt((s * .20, y, 1.065), Z, .012); parts.append(part(n + f)); piv[n + f] = (s * .16, y, 1.03)
    # 공구 하나: 깎는 축. 레일 수레 → 내려오는 통 → 도는 날
    def cart(n, y): box((XR, y, RZ_ - .045), (.17, .20, .07), .014, m="shell"); [cyl((XR + s * .072, y + e, RZ_ + .008), (XR + s * .100, y + e, RZ_ + .008), .026, 14, .003, m="dark") for s in (-1, 1) for e in (-.06, .06)]; box((XR + .088, y, RZ_ - .045), (.010, .10, .018), .002, m="EmitCoil"); cyl((XR, y, RZ_ - .30), (XR, y, RZ_ - .07), .058, 24, .008, m="dark"); parts.append(part(n)); piv[n] = (XR, y, RZ_)
    TX = 0.0; cart("DrillCart", tA); cyl((XR, tA, 1.80), (XR, tA, 2.22), .042, 20, .004, m="steel"); loft([(1.62, .065, .065, .025, XR, tA), (1.68, .085, .085, .03, XR, tA), (1.84, .085, .085, .03, XR, tA), (1.90, .055, .055, .02, XR, tA)], "shell", .012); [box((XR, tA + s * .088, 1.76), (.09, .012, .09), .003, m="dark") for s in (-1, 1)]; hose([(XR - .06, tA, 1.86), (XR - .14, tA, 1.96), (XR - .11, tA, 2.12), (XR - .05, tA, 2.2)], .013); parts.append(part("DrillSlide")); piv["DrillSlide"] = (XR, tA, 1.9)
    cyl((XR, tA, 1.55), (XR, tA, 1.63), .040, 20, .005, r2=.052, m="gun"); cyl((XR, tA, 1.50), (XR, tA, 1.555), .026, 6, .003, m="dark"); i = len(sk.OBJ); helix(1.40, 1.50, .013, .006, .035, .008, "steel", 12); cyl((0, 0, 1.385), (0, 0, 1.51), .007, 10, r2=.008, m="steel"); xf(i, Matrix.Translation((XR, tA, 0))); box((XR + .036, tA, 1.59), (.02, .014, .04), .002, m="hazard"); parts.append(part("DrillBit")); piv["DrillBit"] = (XR, tA, 1.55)
    cart("LaserCart", tB); cyl((XR, tB, 1.74), (XR, tB, 2.22), .038, 20, .004, m="steel"); box((XR, tB, 1.72), (.07, .16, .09), .012, m="dark"); parts.append(part("LaserSlide")); piv["LaserSlide"] = (XR, tB, 1.72)
    i = len(sk.OBJ); [slab((XR, tB + s * .066, 1.70), X, Z, [(-.045, -.09), (.045, -.09), (.035, .035), (-.035, .035)], .022, "shell", .006, True) for s in (-1, 1)]; loft([(1.50, .035, .035, .012, XR, tB), (1.55, .052, .052, .018, XR, tB), (1.70, .052, .052, .018, XR, tB)], "gun", .008); cyl((XR, tB, 1.455), (XR, tB, 1.505), .014, 16, r2=.034, m="dark"); cyl((XR, tB, 1.448), (XR, tB, 1.458), .009, 12, m="EmitCoil"); lathe([(.050, 1.57), (.060, 1.57), (.060, 1.585), (.050, 1.585)], "EmitCoil", 24, 0, (XR, tB, 0)); parts.append(part("LaserHead")); piv["LaserHead"] = (XR, tB, 1.70)
    par = dict(DrillSlide="DrillCart", DrillBit="DrillSlide", LaserSlide="LaserCart", LaserHead="LaserSlide"); G = .046                                          # 집게가 다물리는 거리
    grip_ = lambda *K: {n + f: PX(*[(round(t + (.12 if n == "ClampB" else 0), 3), -s * v) for t, v in K]) for n in ("ClampA", "ClampB") for f, s in (("Front", 1), ("Back", -1))}; hold = {n + f: PX((0, -s * G), (4, -s * G)) for n in ("ClampA", "ClampB") for f, s in (("Front", 1), ("Back", -1))}
    M = dict(Idle=dict(length=5.0, loop=True, tracks=dict(DrillCart=PY((0, 0), (2.2, .03), (5, 0)), LaserCart=PY((0, 0), (1.5, 0), (3.2, -.05), (5, 0)), LaserHead=RX((0, 0), (1.2, 8), (2.8, -8), (4.2, 0), (5, 0))), events=[]),
             Work=dict(length=8.0, loop=True, tracks={**hold, "DrillCart": PY((0, 0), (.1, 0), (.9, .30), (1.05, .285), (3.0, .285), (3.5, .285), (4.4, 0), (8, 0)), "DrillSlide": PZ((0, 0), (1.0, 0), (1.5, -.10), (2.6, -.135), (2.8, -.135), (3.2, 0), (8, 0)), "DrillBit": dict(rot=ax(2, [(0, 0), (.9, 0), (1.4, 1080), (2.8, 5040), (3.5, 5760), (8, 5760)]), ease="linear"), "LaserCart": PY((0, 0), (3.6, 0), (4.4, -.12), (4.6, -.11), (6.4, -.50), (6.6, -.50), (7.7, .012), (7.9, 0), (8, 0)), "LaserSlide": PZ((0, 0), (4.0, 0), (4.6, -.17), (6.4, -.17), (6.9, 0), (8, 0)), "LaserHead": RX((0, 0), (4.0, 0), (4.6, 14), (5.5, -12), (6.4, 14), (7.0, 0), (8, 0))}, events=[(1.6, "spark"), (2.1, "spark"), (4.7, "flash"), (5.2, "spark"), (5.8, "spark"), (6.4, "flash")]),
             Open=dict(length=1.2, loop=False, tracks=grip_((0, G), (.15, G + .003), (.8, -.004), (.95, 0)), events=[(.1, "steam"), (.9, "thud")]),
             Start=dict(length=2.6, loop=False, tracks={**grip_((0, 0), (.3, 0), (.85, G), (.95, G - .004), (1.05, G)), "DrillCart": PY((0, 0), (1.1, 0), (1.6, .12), (2.3, 0)), "LaserCart": PY((0, 0), (1.3, 0), (1.8, -.12), (2.5, 0)), "DrillBit": dict(rot=ax(2, [(0, 0), (1.4, 0), (2.4, 720)]))}, events=[(.1, "beep"), (.9, "thud"), (2.5, "beep")]),
             Break=dict(length=2.2, loop=False, tracks=dict(DrillCart=many(PY((0, 0), (.25, -.05), (.5, -.03)), RX((0, 0), (.3, 0), (.6, 9), (.75, 5), (.9, 7))), DrillSlide=PZ((0, 0), (.3, 0), (.65, -.20), (.75, -.17), (.85, -.195)), LaserCart=many(PY((0, 0), (.6, -.25), (.75, -.21)), RY((0, 0), (.4, 0), (.8, -8), (1.0, -5))), LaserHead=dict(rot=[(0, (0, 0, 0)), (.5, (0, 0, 0)), (.9, (62, 0, 0)), (1.1, (38, 0, 0)), (1.35, (52, 0, 0)), (1.6, (46, 0, 0))]), ClampAFront=many(PX((0, 0), (.3, .02)), RY((0, 0), (.3, 0), (.6, 12), (.75, 9))), ClampBBack=RY((0, 0), (.5, 0), (.8, -14), (.95, -10))), events=[(.2, "spark"), (.65, "thud"), (.9, "spark")]))
    return parts, dict(pivots=piv, parent=par, apart=dict(DrillCart=(5, 0, 0), DrillSlide=(6, 0, 0), DrillBit=(7, 0, 0), LaserCart=(5, 2, 0), LaserSlide=(6, 2, 0), LaserHead=(7, 2, 0), ClampAFront=(3, 0, 0), ClampBFront=(3, 0, 0), ClampABack=(-3, 0, 0), ClampBBack=(-3, 0, 0)), points=dict(Use=(1.10, 0, 0), Gun=(0, (yA + yB) / 2, GZ), Fx=(XR, -.13, GZ + .05))), M

def hydroponics():
    C = V((0, 0, 1.50)); R = 1.16; D = .46; N = 12
    # 받침: 배 모양 물받이와 굴림대 받침
    o = slab((0, 0, 0), Y, Z, [(-1.02, .08), (1.02, .08), (1.16, .20), (1.16, .52), (1.00, .66), (.86, .56), (.60, .36), (0, .27), (-.60, .36), (-.86, .56), (-1.00, .66), (-1.16, .52), (-1.16, .20)], .96, "shell", .03, True); [slab((s * .50, 0, 0), Y, Z, [(-1.08, .05), (1.08, .05), (1.22, .18), (1.22, .54), (1.04, .72), (.86, .60), (.60, .40), (0, .31), (-.60, .40), (-.86, .60), (-1.04, .72), (-1.22, .54), (-1.22, .18)], .09, "dark", .02, True) for s in (-1, 1)]; [foot(x, y, .1, .15) for x in (-.4, .4) for y in (-1.0, 1.0)]
    slab((.545, 0, .20), Y, Z, cham(-.42, .42, -.06, .06, .03), .02, "paint2", .008, bolts=.013, inset=.05); box((.57, 0, .20), (.012, .30, .025), 0, m="EmitCoil"); ra = 40; rr = .10
    for s in (-1, 1):
        q = C + V((0, s * math.sin(math.radians(ra)), -math.cos(math.radians(ra)))) * (R + .045 + rr); [slab((x, q.y, q.z), Y, Z, [(-.14, -.22), (.14, -.22), (.09, .06), (-.09, .06)], .07, "gun", .012, True) for x in (-.56, .56)]
    # 뒤 기둥과 가운데 등 축
    slab((-.66, 0, 0), Y, Z, [(-.52, .10), (.52, .10), (.40, .40), (.17, 1.20), (.17, 1.60), (.10, 1.70), (-.10, 1.70), (-.17, 1.60), (-.17, 1.20), (-.40, .40)], .14, "dark", .025, True); slab((-.75, 0, 0), -Y, Z, [(-.40, .20), (.40, .20), (.13, 1.16), (.13, 1.58), (-.13, 1.58), (-.13, 1.16)], .05, "shell", .018); cyl((-.80, 0, C.z), (-.50, 0, C.z), .16, 32, .015, m="gun"); box((-.58, 0, .16), (.24, .9, .20), .02, m="dark")
    cyl((-.55, 0, C.z), (.48, 0, C.z), .045, 20, .005, m="gun")
    for a in range(0, 360, 60): d = V((0, math.cos(math.radians(a)), math.sin(math.radians(a)))); cyl(C + d * .115 - X * .42, C + d * .115 + X * .40, .034, 14, m="EmitGrow")
    [lathe([(.03, x - .025), (.165, x - .025), (.165, x + .025), (.03, x + .025)], "dark", 32, .008, (0, 0, C.z), "x") for x in (-.42, 0, .42)]; cyl((.44, 0, C.z), (.50, 0, C.z), .10, 24, .02, m="shell")
    # 양분 통(+Y)과 관
    T_ = V((-.12, 1.55, 0)); loft([(.05, .30, .30, .12, T_.x, T_.y), (.18, .30, .30, .12, T_.x, T_.y)], "dark", .02); cyl(T_ + Z * .16, T_ + Z * .34, .25, 32, .015, m="shell"); cyl(T_ + Z * .34, T_ + Z * 1.10, .215, 36, m="Glass"); cyl(T_ + Z * .34, T_ + Z * .84, .175, 32, m="EmitGreen"); cyl(T_ + Z * 1.10, T_ + Z * 1.30, .25, 32, .02, m="shell"); [box(T_ + rad(a) * .232 + Z * .72, (.05, .07, .80), .010, (0, 0, math.radians(a)), m="dark") for a in (45, 135, 225, 315)]; cyl(T_ + Z * 1.30, T_ + Z * 1.38, .10, 20, .01, m="gun")
    hose([T_ + Z * 1.36, T_ + Z * 1.50 + V((-.10, 0, 0)), V((-.50, 1.40, 1.62)), V((-.86, .80, 1.62)), V((-.90, .20, C.z)), V((-.78, 0, C.z))], .035); hose([(-.30, 1.36, .22), (-.35, 1.22, .20), (-.35, 1.1, .24)], .045); [slab((.12, 0, 0), Y, Z, [(1.10, .14), (1.50, .10), (1.50, .22), (1.10, .30)], .14, "dark", .012, True)]
    console((.74, -1.10, 1.10), .36, .26, .6); poly([(.40, .30), (.66, .30), (.72, 1.04), (.56, 1.06)], -1.18, -1.02, .02, m="dark")
    parts = [part("Frame")]
    # 재배 바퀴: 앞뒤 테와 안쪽을 보는 화분 열두 줄
    c = (0, 0, C.z)
    for s in (-1, 1): x = s * D; lathe([(R - .10, x - .045), (R + .02, x - .045), (R + .045, x - .025), (R + .045, x + .025), (R + .02, x + .045), (R - .10, x + .045)], "dark", 72, .008, c, "x")
    q = random.Random(21); LF = []
    for k in range(N):
        i = len(sk.OBJ); a = 360 / N * k; hw = R * math.tan(math.pi / N) - .025
        slab((0, 0, 0), Y, Z, [(-hw, -R + .02), (hw, -R + .02), (hw - .03, -R + .16), (hw - .055, -R + .16), (hw - .06, -R + .115), (-hw + .06, -R + .115), (-hw + .055, -R + .16), (-hw + .03, -R + .16)], D * 2 - .10, "shell" if k % 3 else "paint2", .010, True); box((0, 0, -R + .115), (D * 2 - .12, hw * 2 - .12, .03), .004, m="soil"); [box((s * (D - .02), 0, -R + .10), (.035, hw * 1.5, .12), .008, m="gun") for s in (-1, 1)]; box((D + .048, 0, -R - .0), (.012, .10, .028), .002, m="EmitCoil" if k % 3 == 0 else "gun")
        bm = bmesh.new(); kind = k % 3
        for j in range(5):
            p = V((-.32 + .16 * j + q.uniform(-.02, .02), q.uniform(-.05, .05), -R + .125)); g = q.uniform(1.0, 1.4)
            for h in range((11, 10, 9)[kind]):                                              # 잎: 휜 마름모 두 토막, 앞뒤 두 면
                t = h * 2.4 + q.random(); d = rad(math.degrees(t)); e = Z.cross(d); L_ = ((.12 + .010 * h), .10, (.085 + .006 * h))[kind] * g; wd = (.040, .026, .055)[kind] * g; up = ((.10, .06, .14)[kind] + (.012, .032, .004)[kind] * h) * g
                b0, b1, b2 = p + Z * (0 if kind == 0 else up * .55), p + d * L_ * .55 + Z * up, p + d * L_ * 1.05 + Z * up * (.82 if kind != 2 else 1.02)
                for w in (1, -1):
                    v = [bm.verts.new(z + Z * w * .0008) for z in (b0, b1 + e * wd, b1 - Z * .012, b1 - e * wd, b2)]; F_ = [(0, 1, 2), (0, 2, 3), (2, 1, 4), (3, 2, 4)]; [bm.faces.new([v[z] for z in (f_ if w > 0 else f_[::-1])]) for f_ in F_]
            if kind == 1: LF.append((k, j)); cyl(p, p + Z * .27 * g, .007, 6, m="leaf2"); [dot(p + rad(q.uniform(0, 360)) * .05 + Z * z, .024, "orange") for z in (.10, .16, .22)]
        me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("p", me); bpy.context.collection.objects.link(o)
        with mt("leaf" if kind != 1 else "leaf2"): sk._add(o, 0)
        xf(i, Matrix.Translation(C) @ Matrix.Rotation(math.radians(a), 4, "X"))
    parts.append(part("Drum"))
    for n, s in (("RollerL", -1), ("RollerR", 1)):
        p = C + V((0, s * math.sin(math.radians(ra)), -math.cos(math.radians(ra)))) * (R + .045 + rr); cyl(p - X * .62, p + X * .64, .035, 16, m="steel"); [cyl(p + X * (e * D - .05), p + X * (e * D + .05), rr, 28, .010, m="rubber") for e in (-1, 1)]; cyl(p - X * .35, p + X * .35, .06, 20, .006, m="gun"); [box(p + X * .61 + V((0, math.cos(a), math.sin(a))) * .045, (.03, .03, .03), .005, m="hazard" if a == 0 else "gun") for a in (0, 2.09, 4.19)]; cyl(p + X * .59, p + X * .63, .065, 6, .006, m="dark"); parts.append(part(n))
    # 물 뿌리는 팔: 축 둘레를 천천히 돈다
    [lathe([(.05, x - .03), (.125, x - .03), (.125, x + .03), (.05, x + .03)], "steel", 28, .005, c, "x") for x in (.20, -.22)] if 0 else None
    lathe([(.17, .455), (.20, .455), (.20, .505), (.17, .505)], "steel", 32, .005, c, "x"); slab((.48, 0, C.z), Y, Z, [(-.05, .10), (.05, .10), (.035, .56), (-.035, .56)], .035, "shell", .010, True); box((.10, 0, C.z + .56), (.80, .045, .05), .010, m="gun"); [cyl((x, 0, C.z + .58), (x, 0, C.z + .63), .016, 12, r2=.028, m="dark") for x in (-.24, -.08, .08, .24)]; box((.505, 0, C.z + .34), (.010, .02, .22), 0, m="EmitCoil"); slab((.48, 0, C.z), Y, Z, [(-.06, -.10), (.06, -.10), (.09, -.30), (-.09, -.30)], .05, "dark", .012, True); parts.append(part("Sprayer"))
    pr = {n: C + V((0, s * math.sin(math.radians(ra)), -math.cos(math.radians(ra)))) * (R + .045 + rr) for n, s in (("RollerL", -1), ("RollerR", 1))}; piv = dict(Drum=C, Sprayer=C, **pr); g = (R + .045) / rr; rk = lambda K: {n: RX(*[(t, round(-v * g, 2)) for t, v in K]) for n in pr}
    # 굴림대 비율이 정수배가 아니면 이음매가 어긋나므로 반복 동작에서는 가장 가까운 바퀴 수로 맞춘다
    M = dict(Idle=dict(length=24.0, loop=True, tracks=dict(Drum=spin(0, 24, 1), RollerL=spin(0, 24, -12), RollerR=spin(0, 24, -12), Sprayer=RX((0, 0), (8, 18), (16, -14), (24, 0))), events=[]),
             Work=dict(length=12.0, loop=True, tracks=dict(Drum=spin(0, 12, 1), RollerL=spin(0, 12, -12), RollerR=spin(0, 12, -12), Sprayer=RX((0, 0), (1.5, -62), (1.7, -60), (4.0, -60), (6.2, 52), (6.4, 50), (9.0, 50), (11.4, -3), (12, 0))), events=[(1.8, "steam"), (3.0, "steam"), (6.6, "steam"), (8.0, "steam")]),
             Start=dict(length=4.0, loop=False, tracks=dict(Drum=RX((0, 0), (.5, 0), (.8, -1.2), (4, 45)), Sprayer=RX((0, 0), (.3, 0), (1.3, 32), (2.2, -12), (3, 0)), **rk([(0, 0), (.5, 0), (.8, -1.2), (4, 45)])), events=[(.1, "beep"), (.8, "thud")]),
             Break=dict(length=3.4, loop=False, tracks=dict(Drum=many(RX((0, 0), (.6, 14), (1.1, 6), (1.7, 11), (2.3, 8.5), (2.9, 9.4)), dict(pos=[(0, (0, 0, 0)), (.5, (0, 0, 0)), (.75, (.02, .03, -.05)), (.9, (.02, .03, -.035)), (1.05, (.02, .03, -.045))])), Sprayer=RX((0, 0), (.4, 0), (1.0, 172), (1.3, 150), (1.6, 168), (1.9, 160)), RollerR=dict(pos=[(0, (0, 0, 0)), (.5, (0, 0, 0)), (.75, (.03, .05, -.05))]), **{"RollerL": RX((0, 0), (.6, -160), (1.1, -70), (1.7, -125))}), events=[(.5, "spark"), (.75, "thud"), (1.0, "steam")]))
    return parts, dict(pivots=piv, parent=None, apart=dict(RollerL=(5, 0, 0), RollerR=(5, 0, 0), Sprayer=(3, 0, 0), Drum=(-5, 0, 0)), points=dict(Use=(1.45, -1.05, 0), Out=(.75, 0, .6), Fx=(0, 0, C.z + .63))), M

# ---------- 실행 ----------
def _clay(main, name, out, size):
    """굽지 않고 색만 칠한다(모양 잡기용)."""
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        if m.name in sk.EMIT: c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 5
        elif m.name in sk.PAL: p = sk.PAL[m.name]; b.inputs["Base Color"].default_value = (*sk.lin(p[0]), 1); b.inputs["Roughness"].default_value = p[1]
        else: b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .4
def main(ALL):
    A = sys.argv[sys.argv.index("--") + 1:] + [None] * 5; root, size = A[0], int(A[1] or 0); want = [f.__name__ for f in ALL] if A[2] in (None, "all") else A[2].split(","); views = [] if A[3] == "-" else (A[3] or "front").split(","); clips = [] if not A[4] or A[4] == "-" else A[4].split(",")
    if size <= 0: gk._bake = _clay
    for f in ALL:
        n = f.__name__
        if n not in want: continue
        out = f"{root}/{n}"; start(); parts, kw, M = f()
        if size < 0: mk.write(out, n, M); bpy.ops.wm.open_mainfile(filepath=f"{out}/{n}.blend"); [mk.film(out, n, M, c, n=6, res=(620, 560)) for c in clips]; continue      # 구운 것은 두고 동작만 다시
        kw["pivots"] = {k: tuple(v) for k, v in kw["pivots"].items()}; finish(n, parts, out, size=size, scale=1, **kw); mk.write(out, n, M); preview(out, n, views, res=(1100, 1000)); [mk.film(out, n, M, c, n=8 if c == "Work" else 5, res=(620, 560)) for c in clips]
ALL = [smelter, assembler_arm, ore_crusher, recycler, chem_lab, research_bench, weapon_bench, hydroponics, press_stamper]
if __name__ == "__main__": main(ALL)
