import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
import gear_kit as gk, motion_kit as mk
"""줍고 만들고 끼우는 부품과 재료 다섯 세트. 세트마다 텍스처 하나, 물건마다 물체 하나(Part_*), 움직이는 부품은 그 자식(Part_물건_부품).
사용: bash gb.sh parts_build.py 출력폴더 세트[,세트|all] [텍스처크기, 0 = 굽지 않고 색만 칠한 빠른 그림] [보기,보기|none] [볼 물건,…] [film = 움직이는 물건의 Work를 4장씩]
1 = 10cm, 원점 = 물건마다 바닥 가운데. 동작: Idle(천천히) Work(일하는 중), 둘 다 4초 반복, 물체 이름으로 부른다."""
sk.PAL.update(white=((186, 184, 172), .5, .02, .8, .7), red=((108, 42, 28), .55, .03, 1, .9), blue=((52, 88, 112), .5, .03, .9, .8), tan=((132, 112, 80), .8, 0, .3, .6), scrn=((9, 13, 17), .30, 0, 0, 0), edge=((168, 168, 162), .30, .85, .3, .3), canvas=((92, 86, 62), .95, 0, 0, .5),
              cop=((164, 96, 62), .36, .75, .25, .5), iron=((96, 94, 92), .55, .7, .4, .9), alloy=((138, 146, 152), .34, .85, .3, .3), pcb=((26, 58, 46), .5, .05, 0, .2), gold=((176, 138, 70), .32, .8, .1, .2), crys=((112, 178, 214), .16, .05, 0, 0), crysd=((58, 118, 160), .2, .05, 0, .1),
              foil=((172, 172, 166), .38, .7, .3, .4), foam=((164, 132, 84), .95, 0, 0, .3), glassy=((120, 158, 156), .12, .05, 0, .1), rock=((98, 74, 56), .92, 0, 0, .7), dirt=((66, 50, 36), .97, 0, 0, .4), lime=((120, 134, 58), .4, 0, 0, .2), rust=((92, 62, 46), .8, .2, .4, 1))
PAL0 = dict(sk.PAL); L4 = 4.0; X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1); pi = math.pi

# ---------- 보조 함수 ----------
def loft(secs, m, b=0, loop=False):
    """같은 수의 점으로 된 단면들을 이은 덩어리. loop = 끝과 처음도 이어 고리로."""
    bm = bmesh.new(); R = [[bm.verts.new(p) for p in s] for s in secs]; n = len(R[0])
    if not loop: bm.faces.new(R[0]); bm.faces.new(R[-1])
    for a, c in list(zip(R, R[1:])) + ([(R[-1], R[0])] if loop else []):
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("l"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("l", me); bpy.context.collection.objects.link(o)
    with mt(m): return sk._add(o, b)
def lathe(prof, m, n=24, c=(0, 0, 0), ax=Z, loop=False, b=0):
    """돌려 깎은 모양. prof = (축 방향 거리, 반지름). 안쪽으로 되돌아오면 구멍이 된다."""
    q = Vector(ax).to_track_quat("Z", "Y"); return loft([[Vector(c) + q @ Vector((r * math.cos(2 * pi * k / n), r * math.sin(2 * pi * k / n), t)) for k in range(n)] for t, r in prof], m, b, loop)
def lz(rows, m, b=.02, at=(0, 0)):
    """위(Z)로 굵기가 변하는 모 친 기둥. rows = (z, 반x, 반y, 모따기)"""
    U, V = at; return loft([[(U + x, V + y, z) for x, y in ((-p + c, -q), (p - c, -q), (p, -q + c), (p, q - c), (p - c, q), (-p + c, q), (-p, q - c), (-p, -q + c))] for z, p, q, c in rows], m, b)
def slab(pts, z0, z1, m, b=.01): return loft([[(x, y, z) for x, y in pts] for z in (z0, z1)], m, b)
def bo(p, n, r=.05):
    """육각 볼트. n = 바깥 방향."""
    p, n = Vector(p), Vector(n).normalized(); cyl(p - n * r * .5, p + n * r * .22, r * 1.5, 10, 0, r * 1.3, m="dark"); cyl(p, p + n * r * .8, r, 6, 0, r * .86, m="steel")
def around(n, R, c, ax, ph=0):
    q = Vector(ax).to_track_quat("Z", "Y"); return [Vector(c) + q @ Vector((R * math.cos(ph + 2 * pi * k / n), R * math.sin(ph + 2 * pi * k / n), 0)) for k in range(n)]
def bolts(n, R, c, ax, r=.05, ph=0): [bo(p, ax, r) for p in around(n, R, c, ax, ph)]
def T(x=0, y=0, z=0, rx=0, ry=0, rz=0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
class grp:
    """안에서 만든 조각들을 한꺼번에 옮긴다."""
    def __init__(s, *a, **k): s.M = T(*a, **k)
    def __enter__(s): s.n = len(sk.OBJ)
    def __exit__(s, *a): [o.data.transform(s.M) for o in sk.OBJ[s.n:]]
def low(on): n = 1 if on else 2; sk._add.__defaults__ = (.012, n); box.__defaults__ = (.012, (0, 0, 0), n, None)
def spl(P, k=4, closed=False):
    """점들을 부드럽게 잇는다(캣멀롬)."""
    P = [Vector(p) for p in P]; n = len(P); g = (lambda i: P[i % n]) if closed else (lambda i: P[max(0, min(n - 1, i))]); out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for j in range(k): t = j / k; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [P[-1]]
def tube(P, r, m, n=8, closed=False):
    """점들을 따라가는 관. r은 수나 점마다의 목록."""
    P = [Vector(p) for p in P]; N = len(P); u = None; S = []
    for i, p in enumerate(P):
        d = ((P[(i + 1) % N] - P[i - 1]) if closed or 0 < i < N - 1 else (P[1] - P[0] if i == 0 else P[-1] - P[-2])).normalized()
        u = d.orthogonal().normalized() if u is None else (u - d * u.dot(d)).normalized(); w = d.cross(u); q = r[i] if isinstance(r, (list, tuple)) else r
        S.append([p + (u * math.cos(2 * pi * k / n) + w * math.sin(2 * pi * k / n)) * q for k in range(n)])
    o = loft(S, m, 0, closed); a = o.data.attributes.new("tb", "INT", "FACE"); a.data.foreach_set("value", [int(len(p.vertices) == 4) for p in o.data.polygons]); return o
def round_(o, lim=62):
    """관(tb 표시)의 둘레 모서리를 부드럽게 한다."""
    if "tb" not in o.data.attributes: return
    bm = bmesh.new(); bm.from_mesh(o.data); k = bm.faces.layers.int["tb"]
    for e in bm.edges:
        if len(e.link_faces) == 2 and all(f[k] for f in e.link_faces) and e.calc_face_angle(9) < math.radians(lim): e.smooth = True
    bm.to_mesh(o.data); bm.free(); o.data.attributes.remove(o.data.attributes["tb"])
def hose(P, r=.06, m="rubber", n=8, k=5): return tube(spl(P, k), r, m, n)
def ico(c, r, m, s=(1, 1, 1), sub=2, jit=0, sd=0):
    """적은 면의 공. jit = 울퉁불퉁한 정도(돌)."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); R = random.Random(sd)
    for v in bm.verts: k = 1 + R.uniform(-jit, jit); v.co = Vector(c) + Vector([a * b * r * k for a, b in zip(v.co, s)])
    raw(bm, m)
def gear(c, rp, n, w, m, bore, ph=0, inner=False):
    """Z축 톱니바퀴(c = 아랫면 가운데). inner = 안톱니(bore가 바깥 반지름)."""
    mod = 2 * rp / n; tip, root = (rp - .85 * mod, rp + 1.1 * mod) if inner else (rp + .9 * mod, rp - 1.1 * mod); A = []; q = 2 * pi / n
    for k in range(n): a = ph + k * q; A += [(a - .26 * q, root), (a - .12 * q, tip), (a + .12 * q, tip), (a + .26 * q, root)]
    f = lambda z, r=None: [Vector(c) + Vector(((r or R) * math.cos(a), (r or R) * math.sin(a), z)) for a, R in A]; return loft([f(0), f(w), f(w, bore), f(0, bore)], m, 0, True)
def hull(c1, r1, c2, r2, n=40):
    """두 원을 감싸는 윤곽(벨트 모양)."""
    P = sorted({(round(c[0] + r * math.cos(2 * pi * k / n), 4), round(c[1] + r * math.sin(2 * pi * k / n), 4)) for c, r in ((c1, r1), (c2, r2)) for k in range(n)})
    def half(P):
        H = []
        for p in P:
            while len(H) > 1 and (H[-1][0] - H[-2][0]) * (p[1] - H[-2][1]) - (H[-1][1] - H[-2][1]) * (p[0] - H[-2][0]) <= 1e-6: H.pop()
            H.append(p)
        return H[:-1]
    return half(P) + half(P[::-1])
def along(P, n):
    """닫힌 윤곽 위에 같은 간격으로 n점."""
    Q = P + P[:1]; D = [math.dist(a, b) for a, b in zip(Q, Q[1:])]; S = sum(D); out = []
    for k in range(n):
        t = S * k / n
        for a, b, d in zip(Q, Q[1:], D):
            if t <= d: out.append((a[0] + (b[0] - a[0]) * t / d, a[1] + (b[1] - a[1]) * t / d)); break
            t -= d
    return out
def flange(x, r, t=.16, bore=None, m="gun", c=(0, 0), d=1, n=8, rb=.055):
    """X축 관 이음판. d = 볼트가 보이는 쪽, bore = 뚫린 반지름."""
    y, z = c; lathe([(0, r * .97), (.03, r), (t - .03, r), (t, r * .97)] + ([(t, bore), (0, bore)] if bore else []), m, 28, (x, y, z), X, loop=bool(bore)); bolts(n, (r + (bore or r * .6)) / 2 + .03, (x + (t if d > 0 else 0), y, z), (d, 0, 0), rb, pi / n)

# ---------- 물건 묶기 ----------
CUR_, MO = [], {}
def P_(name, pivot=(0, 0, 0), parent=None):
    """지금까지 만든 조각 = Part_name. 물건마다 첫 부품이 몸통(부모)이다."""
    o = part("Part_" + name); round_(o); CUR_.append((o, Vector(pivot), "Part_" + parent if parent else None)); return o
def mv(clip, name, **tr): MO.setdefault(clip, {})["Part_" + name] = tr
def spin(name, ax, idle, work):
    for c, k in (("Idle", idle), ("Work", work)):
        if k: mv(c, name, rot=[(0, (0, 0, 0)), (L4, tuple(360 * k * a for a in ax))], ease="linear")

# ==================== parts_mech ====================
def Motor():
    """전동기: 세로 방열 날개, 앞쪽 틈으로 구리 권선과 코일 빛, 이음 원판이 달린 축."""
    z = 1.45; c = (0, 0, z); lathe([(-1.5, 1.0), (.78, 1.0)], "dark", 28, c, X); lathe([(.7, .98), (1.4, .98)], "cop", 28, c, X); lathe([(1.07, .96), (1.07, 1.02), (1.14, 1.02), (1.14, .96)], "EmitCoil", 28, c, X)
    for k in range(24):
        with grp(0, 0, z, rx=2 * pi * k / 24 + pi / 24): box((-.32, 0, 1.08), (2.16, .07, .26), .012, m="paint")
    for k in range(8):
        with grp(0, 0, z, rx=2 * pi * k / 8 + pi / 8): box((1.03, 0, 1.08), (.72, .20, .20), .02, m="gun")
    lathe([(-2.32, .80), (-2.25, .98), (-1.62, 1.20), (-1.38, 1.22), (-1.34, 1.18)], "shell", 28, c, X); lathe([(.72, 1.14), (.76, 1.20), (.88, 1.20), (.90, 1.0)], "shell", 28, c, X); lathe([(1.30, 1.18), (1.34, 1.24), (1.50, 1.24), (1.80, .95), (1.84, .58), (2.0, .54), (2.0, .32), (1.86, .32)], "shell", 28, c, X); bolts(6, .80, (1.80, 0, z), X, .05, .3)
    for k in range(10):
        with grp(0, 0, z, rx=2 * pi * k / 10): box((-2.30, 0, .55), (.06, .12, .36), .01, m="rubber")
    for x in (-.95, .55): prism([(-1.3, 0), (1.3, 0), (1.3, .16), (.95, .24), (.72, .72), (-.72, .72), (-.95, .24), (-1.3, .16)], x - .2, x + .2, "gun", .02); [bo((x, s * 1.12, .19), Z, .06) for s in (-1, 1)]
    lz([(2.40, .62, .50, .08), (2.78, .62, .50, .08)], "gun", .02, (-.42, 0)); lz([(2.78, .66, .54, .10), (2.90, .66, .54, .10), (2.98, .52, .40, .08)], "orange", .015, (-.42, 0)); cyl((-.42, -.48, 2.6), (-.42, -.72, 2.6), .15, 12, .02, m="steel"); hose([(-.42, -.7, 2.6), (-.42, -1.1, 2.55), (-.55, -1.38, 2.0), (-.8, -1.42, 1.3)], .08); cyl((-.79, -1.42, 1.38), (-.86, -1.43, 1.02), .13, 10, .02, m="dark")
    P_("Motor"); cyl((1.7, 0, z), (2.95, 0, z), .22, 16, .02, m="edge"); lathe([(2.16, .34), (2.18, .62), (2.38, .62), (2.40, .40), (2.72, .40), (2.74, .24)], "gun", 24, c, X); bolts(4, .50, (2.38, 0, z), X, .06); box((2.55, 0, z + .40), (.26, .12, .08), .01, m="steel"); box((2.28, 0, z + .60), (.12, .22, .06), .01, m="hazard")
    P_("Motor_Shaft", (2, 0, z), "Motor"); spin("Motor_Shaft", X, 1, 8)
def Gearbox():
    """감속기: 큰 창으로 물린 톱니 한 쌍이 보인다. 작은 쪽이 앞으로 들어오고 큰 쪽이 뒤로 나간다."""
    a, b = (-.62, 1.78), (1.18, 1.78); In = hull(a, 1.42, b, .84); H = poly(hull(a, 1.66, b, 1.08), -.62, .85, .05, m="paint"); cut(H, [poly(In, -1.5, .30, 0)]); poly(hull(a, 1.40, b, .82), .24, .29, 0, m="dark")
    C = poly(hull(a, 1.74, b, 1.16), -.76, -.60, .03, m="shell"); cut(C, [poly(In, -1.5, .5, 0)]); [bo((x, -.76, z), (0, -1, 0), .05) for x, z in along(hull(a, 1.58, b, 1.0), 14)]
    for (x, z), h, w in ((a, 1.50, .15), (b, .92, .12)):
        [poly([(x - w, z + s * .25), (x + w, z + s * .25), (x + w * 1.5, z + s * h), (x - w * 1.5, z + s * h)][::s], -.80, -.66, .02, m="gun") for s in (-1,)]; lathe([(0, .42), (.03, .46), (.22, .46), (.26, .42), (.26, .26), (.10, .26)], "gun", 24, (x, -.66, z), (0, -1, 0))
    lz([(0, 2.35, 1.15, .15), (.20, 2.35, 1.15, .15), (.26, 2.2, 1.0, .15)], "gun", .02); [bo((x, y, .23), Z, .08) for x in (-2.05, 2.05) for y in (-.85, .85)]
    for x in (-1.3, 1.25): poly([(x - .28, .2), (x + .28, .2), (x + .14, 1.0), (x - .14, 1.0)], -.5, .8, .03, m="paint2")
    cyl((.75, .1, 2.8), (.75, .1, 3.08), .20, 12, .02, m="gun"); cyl((.75, .1, 3.06), (.75, .1, 3.24), .25, 8, .03, m="orange"); lathe([(0, .30), (.35, .30), (.42, .5), (.6, .5)], "gun", 20, (a[0], .84, a[1]), Y)
    ring((-.62, .1, 3.58), X, .20, .055, 16, m="steel"); P_("Gearbox")
    for nm, (x, z), rp, n, ph in (("Gearbox_Out", a, 1.2, 24, 0), ("Gearbox_In", b, .6, 12, pi / 12)):
        with grp(x, .02, z, rx=pi / 2):                                                       # 톱니의 축이 앞(-Y)을 본다
            gear((0, 0, 0), rp, n, .46, "alloy", rp * .80, ph); lathe([(.0, .34), (.0, rp * .24 + .1), (.54, rp * .24 + .1), (.54, .2)], "steel", 20)
            [box((math.cos(t) * rp * .5, math.sin(t) * rp * .5, .22), (rp * .72, rp * .24, .22), .02, (0, 0, t), m="gun") for t in np.arange(5) * 2 * pi / 5]
            if rp < 1: cyl((0, 0, -.1), (0, 0, 1.75), .21, 14, .02, m="edge"); box((0, .20, 1.45), (.09, .08, .5), .01, m="steel"); lathe([(1.05, .3), (1.05, .40), (1.18, .40), (1.18, .3)], "hazard", 6)
            else: cyl((0, 0, -1.75), (0, 0, .80), .24, 14, .02, m="edge"); box((0, .12, .80), (.10, .24, .03), .005, m="hazard")
        P_(nm, (x, 0, z), "Gearbox")
    spin("Gearbox_Out", (0, 1, 0), 1, 3); spin("Gearbox_In", (0, -1, 0), 2, 6)
def HydCyl():
    """유압 실린더: 굵은 통과 네 줄의 당김 봉, 반짝이는 막대가 나온다."""
    z = 1.05; c = (0, 0, z); lathe([(-2.1, .62), (1.6, .62)], "paint", 28, c, X)
    for x in (-2.1, 1.55): box((x, 0, z), (.52, 1.56, 1.56), .10, m="gun"); box((x, 0, .15), (.60, 2.2, .30), .04, m="dark"); [bo((x, s * .95, .30), Z, .07) for s in (-1, 1)]
    for y in (-.6, .6):
        for q in (-.6, .6): cyl((-2.5, y, z + q), (1.98, y, z + q), .075, 8, m="steel"); [cyl((x, y, z + q), (x + .13, y, z + q), .14, 6, m="steel") for x in (-2.47, 1.82)]
    lathe([(1.8, .50), (2.0, .50), (2.05, .46), (2.2, .46), (2.24, .32)], "orange", 24, c, X); [lathe([(x, .6), (x + .02, .66), (x + .14, .66), (x + .16, .6)], "dark", 28, c, X) for x in (-1.2, .7)]
    for s in (-1, 1): poly([(-2.3, z - .42), (-2.95, z - .42), (-3.25, z - .2), (-3.25, z + .2), (-2.95, z + .42), (-2.3, z + .42)], *sorted((s * .28, s * .52)), .03, m="gun")
    cyl((-2.88, -.66, z), (-2.88, .66, z), .20, 14, .02, m="edge")
    for x in (-2.1, 1.55): cyl((x, 0, z + .75), (x, 0, z + 1.02), .20, 6, .02, m="steel")
    hose([(-2.1, 0, 2.0), (-2.1, 0, 2.28), (-1.75, 0, 2.36), (-.6, 0, 2.36), (-.35, 0, 2.2), (-.35, 0, 1.9)], .085, "steel"); hose([(1.55, 0, 2.0), (1.55, 0, 2.28), (1.2, 0, 2.36), (.2, 0, 2.36), (-.02, 0, 2.2), (-.02, 0, 1.9)], .085, "steel"); lz([(1.62, .42, .30, .06), (2.0, .42, .30, .06)], "dark", .02, (-.18, 0)); cyl((-.18, -.28, 1.82), (-.18, -.34, 1.82), .08, 10, m="EmitAmber")
    P_("HydCyl"); cyl((-1.3, 0, z), (2.62, 0, z), .29, 24, m="edge"); lathe([(2.5, .30), (2.52, .40), (2.72, .40), (2.74, .3)], "gun", 6, c, X)
    E = cyl((3.1, -.24, z), (3.1, .24, z), .48, 24, .03, m="gun"); box((2.76, 0, z), (.3, .42, .54), .04, m="gun"); cut(E, [cyl((3.1, -1, z), (3.1, 1, z), .22, 16)]); lathe([(-.26, .20), (-.26, .29), (.26, .29), (.26, .20)], "cop", 16, (3.1, 0, z), Y, True); P_("HydCyl_Rod", (2.2, 0, z), "HydCyl")
    mv("Work", "HydCyl_Rod", pos=[(0, (0, 0, 0)), (1.5, (.102, 0, 0)), (1.75, (.098, 0, 0)), (2.1, (.100, 0, 0)), (3.5, (-.002, 0, 0)), (3.75, (.001, 0, 0)), (4, (0, 0, 0))]); mv("Idle", "HydCyl_Rod", pos=[(0, (0, 0, 0)), (2, (.002, 0, 0)), (4, (0, 0, 0))])
def Pump():
    """원심 펌프: 달팽이 모양 통, 앞이 빨아들이는 구멍, 위가 내보내는 구멍. 가운데 우리 속에서 이음새가 돈다."""
    z = 1.62; c = (0, 0, z); V = [((1 + .42 * t) * math.cos(pi - 2 * pi * t), z + (1 + .42 * t) * math.sin(pi - 2 * pi * t)) for t in np.arange(32) / 31]
    prism(V, .75, 1.65, "blue", .16); cyl((1.2, -1.02, z), (1.2, -1.02, 3.0), .42, 20, .0, .50, m="blue"); lathe([(0, .72), (.03, .76), (.17, .76), (.20, .72), (.20, .40), (-.1, .40)], "gun", 24, (1.2, -1.02, 2.96)); bolts(6, .60, (1.2, -1.02, 3.14), Z, .055)
    lathe([(1.6, .95), (1.72, .92), (1.85, .60), (2.2, .52), (2.2, .74), (2.38, .74), (2.40, .70), (2.40, .42), (1.7, .40)], "gun", 28, c, X); bolts(6, .58, (2.38, 0, z), X, .055, .5); bolts(8, .80, (1.72, 0, z), X, .055); lathe([(1.72, .12), (1.98, .05)], "steel", 12, c, X); [box((1.8, math.cos(t) * .22, z + math.sin(t) * .22), (.05, .10, .36), .01, (t + pi / 2 + .5, 0, 0), m="steel") for t in np.arange(5) * 2 * pi / 5]
    lathe([(.45, .55), (.5, .9), (.76, .95)], "gun", 24, c, X)
    for y, q in ((-.62, .45), (.62, .45), (0, -.72), (0, .74)): box((.0, y, z + q), (1.1, .16, .16), .02, m="gun")
    lathe([(-.62, .95), (-.55, .98), (-.45, .98), (-.42, .5)], "shell", 24, c, X); lathe([(-2.45, .62), (-2.35, .84), (-.62, .84)], "dark", 24, c, X); [lathe([(x, .82), (x, .96), (x + .10, .96), (x + .10, .82)], "paint", 24, c, X) for x in np.arange(-2.25, -.7, .24)]; lz([(2.4, .5, .34, .06), (2.78, .5, .34, .06), (2.84, .42, .28, .06)], "shell", .015, (-1.5, 0)); cyl((-1.5, -.33, 2.62), (-1.5, -.36, 2.62), .07, 10, m="EmitGreen")
    lz([(0, 2.45, 1.05, .12), (.16, 2.45, 1.05, .12)], "gun", .02); [box((x, 0, .45), (.5, 1.2, .72), .06, m="paint2") for x in (-2.0, -1.0, 1.2)]; [bo((x, y, .16), Z, .07) for x in (-2.2, 2.2) for y in (-.82, .82)]
    P_("Pump"); cyl((-.7, 0, z), (.8, 0, z), .16, 12, m="edge"); [lathe([(x, .2), (x, .42), (x + .20, .42), (x + .20, .2)], "steel", 20, c, X) for x in (-.26, .10)]; lathe([(-.08, .37), (.11, .37)], "orange", 8, c, X); bolts(4, .31, (.30, 0, z), X, .05); P_("Pump_Coupling", (0, 0, z), "Pump"); spin("Pump_Coupling", X, 1, 8)
def Valve():
    """밸브: 관 사이의 둥근 몸, 위로 솟은 틀, 붉은 손잡이 바퀴."""
    z = .92; [(lathe([(0, .44), (1.4, .44), (1.4, .30), (.7, .30)], "paint", 24, (0, 0, z), (s, 0, 0)), flange(1.36 if s > 0 else -1.54, .86, .18, .30, "gun", (0, z), s)) for s in (-1, 1)]; lathe([(-.78, .3), (-.74, .52), (-.45, .82), (0, .90), (.45, .82), (.74, .52), (.78, .3)], "paint", 28, (0, 0, z))
    lathe([(1.5, .5), (1.74, .5), (1.74, .78), (2.02, .78), (2.02, .46), (2.2, .36)], "gun", 24); lathe([(1.86, .79), (1.89, .79)], "cop", 24); bolts(6, .63, (0, 0, 2.02), Z, .06); box((0, 0, .06), (1.3, 1.0, .12), .03, m="dark"); [box((x, 0, .16), (.2, .8, .2), .03, m="dark") for x in (-.4, .4)]
    for s in (-1, 1): poly([(s * .28, 2.1), (s * .46, 2.1), (s * .46, 2.7), (s * .26, 3.05), (s * .08, 3.05), (s * .28, 2.6)][::s], -.14, .14, .02, m="paint2")
    lathe([(2.95, .24), (3.0, .28), (3.18, .28), (3.22, .24)], "gun", 16); lathe([(2.2, .20), (2.36, .20)], "cop", 6); cyl((0, 0, 2.1), (0, 0, 3.75), .10, 12, m="edge"); P_("Valve")
    ring((0, 0, 3.42), Z, 1.0, .10, 32, m="red"); lathe([(3.24, .18), (3.27, .24), (3.50, .24), (3.53, .18)], "red", 12); [hose([(math.cos(t) * .15, math.sin(t) * .15, 3.38), (math.cos(t) * .55, math.sin(t) * .55, 3.34), (math.cos(t) * .97, math.sin(t) * .97, 3.42)], .075, "red", 8, 3) for t in np.arange(5) * 2 * pi / 5]; cyl((0, 0, 3.52), (0, 0, 3.64), .17, 6, m="steel"); [box((math.cos(t), math.sin(t), 3.42), (.24, .12, .24), .03, (0, 0, t), m="red") for t in np.arange(10) * 2 * pi / 10]
    P_("Valve_Wheel", (0, 0, 3.4), "Valve"); mv("Work", "Valve_Wheel", rot=[(0, (0, 0, 0)), (.9, (0, 0, 130)), (1.1, (0, 0, 126)), (2.0, (0, 0, 250)), (2.2, (0, 0, 246)), (3.6, (0, 0, 364)), (4, (0, 0, 360))]); mv("Idle", "Valve_Wheel", rot=[(0, (0, 0, 0)), (2, (0, 0, 1.2)), (4, (0, 0, 0))])
def Bearing():
    """베어링: 받침대에 물린 고리 두 겹 사이로 구슬이 구른다."""
    z = 1.62; c = (0, 0, z); H = prism([(-2.05, 0), (2.05, 0), (2.05, .34), (1.62, .44), (1.36, 1.0), (1.36, 2.1), (.80, 2.92), (-.80, 2.92), (-1.36, 2.1), (-1.36, 1.0), (-1.62, .44), (-2.05, .34)], -.42, .42, "paint", .05); cut(H, [cyl((-2, 0, z), (2, 0, z), 1.10, 40)])
    lathe([(-.44, 1.0), (-.44, 1.13), (.44, 1.13), (.44, 1.0), (.20, .98), (.10, .93), (-.10, .93), (-.20, .98)], "edge", 40, c, X, True); [bo((0, s * 1.80, .38), Z, .11) for s in (-1, 1)]; cyl((0, 0, 2.9), (0, 0, 3.05), .10, 6, m="gold"); [bo((.42, s * 1.05, q), X, .06) for s in (-1, 1) for q in (.75, 2.35)]; P_("Bearing")
    lathe([(-.30, .44), (-.30, .60), (-.20, .62), (-.10, .67), (.10, .67), (.20, .62), (.30, .60), (.30, .44)], "edge", 32, c, X, True); [box((x, 0, z + .52), (.03, .10, .10), .01, m="hazard") for x in (-.3, .3)]; P_("Bearing_Inner", c, "Bearing")
    [ico(p, .18, "edge") for p in around(10, .80, c, X)]; lathe([(-.05, .75), (-.05, .85), (.05, .85), (.05, .75)], "gold", 30, c, X, True); P_("Bearing_Balls", c, "Bearing"); spin("Bearing_Inner", X, 1, 5); spin("Bearing_Balls", X, 1, 2)
def Shock():
    """용수철 완충기: 굵은 용수철이 눌렸다 튀어 오른다."""
    lz([(0, 1.05, .85, .12), (.14, 1.05, .85, .12)], "gun", .02); [poly([(-.5, .1), (.5, .1), (.30, .85), (-.30, .85)], *sorted((s * .34, s * .52)), .03, m="gun") for s in (-1, 1)]; cyl((0, -.62, .58), (0, .62, .58), .16, 12, .02, m="edge"); cyl((0, -.30, .58), (0, .30, .58), .34, 20, .03, m="dark"); [bo((x, y, .14), Z, .07) for x in (-.82, .82) for y in (-.62, .62)]
    lathe([(.72, .30), (.86, .46), (2.55, .46), (2.60, .40), (2.72, .40), (2.72, .24)], "shell", 24); lathe([(1.12, .46), (1.20, .98), (1.32, 1.0), (1.36, .90), (1.36, .46)], "orange", 28); lathe([(.96, .52), (1.10, .56), (1.12, .5)], "steel", 8)
    lathe([(.70, .2), (.78, .27), (2.0, .27), (2.08, .2)], "paint2", 16, (-.30, 1.24, 0)); hose([(-.25, .3, .92), (-.3, .75, .66), (-.3, 1.24, .60), (-.3, 1.24, .74)], .07, "steel"); [lathe([(q, .26), (q, .30), (q + .08, .30), (q + .08, .26)], "dark", 16, (-.30, 1.24, 0)) for q in (.95, 1.7)]; P_("Shock")
    n = 6; a, b = 1.42, 3.78; W = [(math.cos(t) * .76, math.sin(t) * .76, a + .07 + (b - a - .14) * min(1, max(0, (t / (2 * pi) - .75) / (n - 1.5)))) for t in np.linspace(0, 2 * pi * n, n * 18 + 1)]; tube(W, .105, "red", 8); P_("Shock_Spring", (0, 0, 1.36), "Shock")
    lathe([(3.82, .46), (3.82, .92), (3.86, 1.0), (3.98, .98), (4.06, .5), (4.2, .40), (4.32, .3)], "orange", 28); cyl((0, 0, 1.7), (0, 0, 4.2), .20, 16, m="edge"); lathe([(3.30, .24), (3.36, .34), (3.5, .28), (3.62, .36), (3.8, .36)], "rubber", 16); E = cyl((0, -.30, 4.58), (0, .30, 4.58), .40, 24, .03, m="gun"); cut(E, [cyl((0, -1, 4.58), (0, 1, 4.58), .18, 16)]); lathe([(-.33, .17), (-.33, .26), (.33, .26), (.33, .17)], "cop", 16, (0, 0, 4.58), Y, True); P_("Shock_Top", (0, 0, 3.8), "Shock")
    K = [(0, 0), (.35, -.062), (.8, .010), (1.15, -.012), (1.5, .003), (1.8, 0), (2.2, 0), (2.5, -.035), (2.9, .006), (3.3, -.004), (4, 0)]; h = .246
    for c, k in (("Work", 1), ("Idle", .06)): mv(c, "Shock_Top", pos=[(t, (0, 0, d * k)) for t, d in K]); mv(c, "Shock_Spring", scale=[(t, (1, 1, 1 + d * k / h)) for t, d in K])
def GearSet():
    """유성 톱니 한 벌: 가운데 톱니가 셋을 굴리고, 셋이 팔을 돌린다."""
    lathe([(0, 2.15), (.05, 2.22), (.22, 2.22), (.28, 2.15)], "gun", 36); gear((0, 0, .28), 1.5, 36, .40, "steel", 1.92, 0, True)
    for k in range(6):
        with grp(rz=2 * pi * k / 6 + pi / 6): lz([(.2, .24, .30, .08), (.70, .24, .30, .08)], "paint", .02, (2.02, 0)); bo((2.08, 0, .70), Z, .10)
    lathe([(.66, 1.74), (.66, 1.98), (.76, 1.98), (.76, 1.74)], "paint", 36, loop=True); P_("GearSet")
    gear((0, 0, .32), .5, 12, .56, "edge", .2, 0); cyl((0, 0, .3), (0, 0, 2.1), .21, 16, .02, m="edge"); [box((math.cos(t) * .21, math.sin(t) * .21, 1.80), (.06, .06, .5), 0, (0, 0, t), m="steel") for t in np.arange(8) * pi / 4]; P_("GearSet_Sun", (0, 0, .3), "GearSet")
    for k in range(3):
        with grp(rz=2 * pi * k / 3): poly([(.30, 1.0), (1.22, 1.0), (1.30, 1.08), (1.30, 1.16), (.30, 1.26)], -.15, .15, .03, m="shell"); cyl((1.0, 0, .3), (1.0, 0, 1.2), .15, 12, .015, m="edge"); bo((1.0, 0, 1.2), Z, .08)
    lathe([(.98, .30), (.98, .52), (1.36, .52), (1.44, .44), (1.44, .30)], "shell", 24, loop=True); box((.42, 0, 1.40), (.14, .12, .10), .02, m="hazard"); P_("GearSet_Carrier", (0, 0, .3), "GearSet")
    for k in range(3): t = 2 * pi * k / 3; q = (math.cos(t), math.sin(t), .32); gear(q, .5, 12, .56, "gold", .17, pi / 12); lathe([(.56, .17), (.56, .27), (.61, .27), (.61, .17)], "steel", 16, q, loop=True); P_(f"GearSet_Planet{k}", q, "GearSet_Carrier"); spin(f"GearSet_Planet{k}", (0, 0, -1), 3, 6)
    spin("GearSet_Sun", Z, 4, 8); spin("GearSet_Carrier", Z, 1, 2)
def Actuator():
    """관절 구동기: 납작한 큰 통이 힘을 내고, 옆에 붙은 팔이 꺾인다."""
    z = 2.0; c = (0, 0, z); poly([(-1.7, 0), (1.7, 0), (1.7, .22), (1.15, .42), (.85, 1.35), (-.85, 1.35), (-1.15, .42), (-1.7, .22)], -.62, .62, .04, m="gun"); [bo((x, y, .24), Z, .09) for x in (-1.45, 1.45) for y in (-.38, .38)]
    lathe([(-.74, 1.02), (-.70, 1.20), (-.42, 1.28), (.42, 1.28), (.70, 1.20), (.74, 1.02)], "shell", 36, c, Y); [box((math.cos(t) * 1.27, 0, z + math.sin(t) * 1.27), (.16, 1.0, .26), .03, (0, -t, 0), m="paint2") for t in np.arange(12) * pi / 6]; lathe([(-.80, .98), (.80, .98)], "EmitCoil", 36, c, Y); [lathe([(s * .76, .8), (s * .76, 1.10), (s * .82, 1.10), (s * .82, .8)], "dark", 36, c, Y) for s in (-1, 1)]
    box((-1.42, 0, z - .1), (.5, .7, .8), .06, m="dark"); hose([(-1.6, .1, z - .3), (-2.0, .1, z - .6), (-2.0, .1, .8), (-1.6, .1, .35)], .09); cyl((-1.68, -.18, z + .1), (-1.72, -.18, z + .1), .07, 10, m="EmitGreen"); P_("Actuator")
    with grp(0, 0, z, ry=-.75):
        for s in (-1, 1): lathe([(.80, .84), (.84, .88), (.96, .88), (1.0, .84)], "steel", 32, (0, 0, 0), (0, s, 0)); poly(hull((0, 0), .74, (2.5, 0), .44, 24), *sorted((s * .98, s * 1.22)), .04, m="paint"); bolts(6, .54, (0, s * 1.22, 0), (0, s, 0), .075); cyl((0, s * 1.2, 0), (0, s * 1.28, 0), .28, 20, .02, m="dark"); cyl((2.5, s * 1.18, 0), (2.5, s * 1.32, 0), .22, 6, .02, m="steel"); poly([(.95, -.18), (1.95, -.12), (1.95, .12), (.95, .18)], *sorted((s * 1.2, s * 1.27)), .02, m="orange")
        cyl((2.5, -1.0, 0), (2.5, 1.0, 0), .30, 20, .02, m="gun"); box((1.62, 0, 0), (.30, 1.98, .42), .04, m="gun")
    P_("Actuator_Arm", c, "Actuator"); mv("Work", "Actuator_Arm", rot=[(0, (0, 0, 0)), (1.2, (0, -52, 0)), (1.4, (0, -49, 0)), (1.8, (0, -50, 0)), (3.0, (0, 32, 0)), (3.2, (0, 29.5, 0)), (3.4, (0, 30, 0)), (4, (0, 0, 0))]); mv("Idle", "Actuator_Arm", rot=[(0, (0, 0, 0)), (2, (0, -2, 0)), (4, (0, 0, 0))])
def Fan():
    """축류 팬: 네모 틀 속 일곱 날개."""
    z = 2.1; c = (0, 0, z); H = prism([(y, q + z) for y, q in cham(-1.85, 1.85, -1.85, 1.85, .45)], -.5, .5, "paint", .05); cut(H, [cyl((-2, 0, z), (2, 0, z), 1.62, 40)]); lathe([(-.56, 1.60), (-.56, 1.72), (.56, 1.72), (.60, 1.68), (.56, 1.60)], "dark", 40, c, X, True)
    for s in (-1, 1): bolts(4, 2.16, (s * .5, 0, z), (s, 0, 0), .09, pi / 4); box((0, s * 1.4, .13), (1.7, .5, .26), .05, m="gun"); [bo((x, s * 1.4, .26), Z, .07) for x in (-.65, .65)]
    [ring((.58, 0, z), X, r, .03, 32, m="steel") for r in (.62, .98, 1.34)]
    for t in np.arange(3) * pi / 3 + pi / 6: d = Vector((0, math.cos(t), math.sin(t))) * 1.66; cyl(Vector((.60, 0, z)) - d, Vector((.60, 0, z)) + d, .035, 8, m="steel")
    lathe([(.56, .3), (.60, .34), (.68, .30)], "orange", 16, c, X); [box((-.42, 0, z), (.12, .2, 3.3), .02, (t, 0, 0), m="gun") for t in (pi / 4, -pi / 4)]; lathe([(-.72, .3), (-.66, .44), (-.22, .44)], "dark", 20, c, X); box((-.05, 1.9, z + .3), (.6, .24, .8), .04, m="dark"); cyl((.26, 1.9, z + .5), (.28, 1.9, z + .5), .06, 10, m="EmitGreen"); P_("Fan")
    lathe([(-.18, .40), (.26, .42), (.40, .30), (.44, .12)], "shell", 20, c, X)
    for k in range(7):
        with grp(0, 0, z, rx=2 * pi * k / 7): loft([[(u * math.sin(a) + e, u * math.cos(a) + sw, r) for e, U in ((.03, (-w, 0, w)), (-.03, (w, 0, -w))) for u in U] for r, w, a, sw in ((.36, .24, .85, 0), (.9, .40, .62, .06), (1.53, .48, .42, .16))], "alloy")
    P_("Fan_Rotor", c, "Fan"); spin("Fan_Rotor", X, 1, 9)

# ==================== parts_elec ====================
def blobs(L, m, sub=1, jit=0, sd=0):
    """알갱이·돌 여러 개를 한 덩어리로. L = [(가운데, 반지름, (비율))]"""
    bm = bmesh.new(); R = random.Random(sd)
    for c, r, s in L:
        M = Matrix.Rotation(R.uniform(0, 6), 4, Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(.1, 1))).normalized()); g = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)["verts"]
        for v in g: k = r * (1 + R.uniform(-jit, jit)); v.co = Vector(c) + M @ Vector([a * b * k for a, b in zip(v.co, s)])
    raw(bm, m)
def Circuit():
    """회로판: 방열판을 얹은 큰 칩, 축전기 숲, 금빛 접점, 뽑는 손잡이."""
    slab([(-2.1, -1.4), (1.5, -1.4), (1.5, -1.05), (1.8, -1.05), (1.8, .2), (1.5, .2), (1.5, .4), (1.8, .4), (1.8, 1.05), (1.5, 1.05), (1.5, 1.4), (-2.1, 1.4)], .24, .33, "pcb", .008); [cyl((x, y, 0), (x, y, .42), .10, 6, .01, m="gold") for x in (-1.9, 1.3) for y in (-1.22, 1.22)]
    [box((1.68, y, .335), (.20, .055, .012), 0, m="gold") for y in np.arange(-.98, .16, .095)]; [box((1.68, y, .335), (.20, .055, .012), 0, m="gold") for y in np.arange(.47, 1.02, .095)]
    lz([(.33, .72, .72, .06), (.48, .72, .72, .06)], "dark", .01, (-.35, -.35)); box((-.35, -.35, .53), (1.2, 1.2, .10), .01, m="alloy"); [box((-.35, -.35 + k * .15, .78), (1.2, .05, .44), .008, m="alloy") for k in range(-4, 5)]; box((-.35, -.35, .74), (.10, 1.46, .30), .02, m="orange")
    for k in range(4): x = -1.0 + k * .44; box((x, .98, .40), (.32, .52, .13), .015, m="rubber"); [box((x + s * .19, .98 + q, .36), (.06, .05, .05), 0, m="steel") for s in (-1, 1) for q in (-.18, -.06, .06, .18)]
    for x, y, r, h, m in ((.75, .55, .20, .62, "blue"), (1.12, .95, .20, .62, "blue"), (.75, 1.05, .15, .45, "dark"), (1.15, .45, .13, .42, "dark"), (.85, -1.05, .20, .62, "blue")): lathe([(.33, r), (.33 + h - .04, r), (.33 + h, r * .85)], m, 16, (x, y, 0)); cyl((x, y, .33 + h - .01), (x, y, .34 + h), r * .7, 12, m="edge")
    lathe([(.36, .16), (.36, .34), (.62, .34), (.62, .16)], "dark", 16, (.88, -.35, 0), loop=True); [box((.88 + .25 * math.cos(t), -.35 + .25 * math.sin(t), .49), (.24, .055, .34), .02, (0, 0, t), m="cop") for t in np.arange(12) * pi / 6]
    box((-1.65, -.35, .53), (.42, 1.5, .42), .03, m="dark"); [box((-1.65, -.95 + k * .2, .75), (.22, .11, .02), 0, m="gold") for k in range(7)]
    for s in (-1, 1): poly([(-2.35, .2), (-1.95, .2), (-1.95, .42), (-2.12, .46), (-2.30, .85), (-2.48, .85), (-2.42, .4)], *sorted((s * 1.12, s * 1.32)), .02, m="orange")
    [box((x, y, .335), (l, .03, .008), 0, m="gold") for x, y, l in ((.45, -.75, .5), (.45, -.85, .5), (.5, .2, .8), (.5, .1, .8), (-1.2, .55, .9), (-1.2, .47, .9), (1.2, -.6, .5))]
    [cyl((1.25, -1.0 + k * .13, .33), (1.25, -1.0 + k * .13, .40), .045, 8, m=m) for k, m in enumerate(("EmitGreen", "EmitGreen", "EmitAmber"))]; P_("Circuit")
def CpuFrame():
    """연산 칩 틀: 열린 틀에 칩 판 넷이 꽂혀 있고 위에서 팬이 식힌다."""
    lz([(0, 1.75, 1.35, .14), (.22, 1.75, 1.35, .14), (.28, 1.65, 1.25, .14)], "dark", .02); H = lz([(2.75, 1.65, 1.25, .14), (2.80, 1.75, 1.35, .14), (3.05, 1.75, 1.35, .14), (3.10, 1.68, 1.28, .14)], "shell", .02); cut(H, [cyl((0, 0, 2), (0, 0, 4), 1.05, 32)])
    [box((x, y, 1.5), (.24, .24, 2.6), .04, m="gun") for x in (-1.5, 1.5) for y in (-1.1, 1.1)]; [bo((x, y, 3.08), Z, .07) for x in (-1.5, 1.5) for y in (-1.1, 1.1)]
    for k in range(4):
        y = -.78 + k * .52; box((0, y, 1.45), (2.7, .06, 2.1), .01, m="pcb"); box((-.1, y - .10, 1.55), (1.5, .14, 1.4), .03, m="alloy"); [box((-.1, y - .185, 1.05 + j * .2), (1.4, .05, .07), .008, m="alloy") for j in range(6)]; box((1.40, y, 1.45), (.12, .26, 2.2), .03, m="dark"); box((1.47, y, 1.75), (.02, .07, 1.0), .005, m="EmitCoil"); box((1.50, y, .75), (.12, .16, .36), .03, m="orange"); box((0, y, .34), (2.8, .22, .16), .02, m="gold" if k % 2 else "dark")
    [tube(spl([(-.7 + j * .3, -.9, .9), (-.7 + j * .3, -1.02, 1.6), (-.7 + j * .3, -.9, 2.45), (-.7 + j * .3, -.2, 2.62)], 4), .05, "cop", 6) for j in range(4)]
    box((0, -1.37, .15), (.9, .06, .16), .02, m="orange"); [cyl((-1.2 + k * .15, -1.35, .15), (-1.2 + k * .15, -1.38, .15), .045, 8, m="EmitGreen") for k in range(3)]; [box((0, 0, 3.02), (2.2, .07, .05), .01, (0, 0, t), m="steel") for t in (pi / 4, -pi / 4)]; P_("CpuFrame")
    lathe([(2.76, .26), (2.78, .32), (2.96, .32), (2.98, .26)], "dark", 16)
    for k in range(9):
        with grp(rz=2 * pi * k / 9): loft([[(r, u * .22, 2.87 + u * h + e) for e, U in ((.018, (-1, 1)), (-.018, (1, -1))) for u in U] for r, h in ((.28, .09), (1.0, .05))], "gun")
    P_("CpuFrame_Fan", (0, 0, 2.87), "CpuFrame"); spin("CpuFrame_Fan", Z, 4, 14)
def DataCore():
    """데이터 심: 기둥 우리 속에 떠 있는 기억 덩이. 조각 사이로 빛이 샌다."""
    hx = lambda r, z, ph=0: [(r * math.cos(t), r * math.sin(t), z) for t in np.arange(6) * pi / 3 + ph]
    loft([hx(1.15, 0), hx(1.25, .08), hx(1.25, .40), hx(1.0, .60), hx(.7, .64)], "shell", .02); loft([hx(.66, .60), hx(.6, .74)], "gun", .01); loft([hx(.7, 2.76), hx(1.0, 2.80), hx(1.25, 3.0), hx(1.25, 3.22), hx(1.05, 3.36)], "shell", .02); loft([hx(.6, 2.66), hx(.66, 2.80)], "gun", .01)
    for k in range(6):
        t = k * pi / 3
        with grp(rz=t):
            if k % 2 == 0: poly([(.98, .3), (1.22, .3), (1.22, 3.1), (.98, 3.1), (.98, 2.7), (1.08, 2.5), (1.08, .9), (.98, .7)], -.13, .13, .02, m="gun"); box((1.23, 0, 1.7), (.05, .12, 1.2), .01, m="orange")
        with grp(rz=t + pi / 6): box((1.08, 0, .22), (.05, .6, .14), .01, m="dark")
    for z in (.65, 2.75): lathe([(z - .02, .30), (z - .02, .42), (z + .02, .42), (z + .02, .30)], "EmitCoil", 24, loop=True)
    hose([(-.62, 0, 3.32), (-.62, 0, 3.72), (-.4, 0, 3.86), (.4, 0, 3.86), (.62, 0, 3.72), (.62, 0, 3.32)], .10, "rubber"); [cyl((x, 0, 3.3), (x, 0, 3.46), .17, 10, .02, m="steel") for x in (-.62, .62)]; P_("DataCore")
    box((0, 0, 1.70), (.86, .86, 1.28), 0, m="EmitCoil")
    for i in range(3):
        for j in range(3):
            for k in range(4):
                if (i, j) != (1, 1) or k in (0, 3): e = .30 + .05 * ((i * 5 + j * 3 + k) % 3 == 0); box(((i - 1) * .33, (j - 1) * .33, 1.70 + (k - 1.5) * .35), (e, e, .315), .03, m=("dark", "alloy", "gun")[(i + 2 * j + k) % 3])
    P_("DataCore_Core", (0, 0, 1.7), "DataCore"); [mv(c, "DataCore_Core", rot=[(0, (0, 0, 0)), (4, (0, 0, 360 * n))], pos=[(t, (0, 0, h * math.sin(t * pi / 2) * .5)) for t in np.arange(0, 4.01, .5)], ease="linear") for c, n, h in (("Idle", .25 * 4, .006), ("Work", 3, .010))]
def Cell():
    """전지 셀: 굵은 원통 셋을 틀에 묶고 구리판으로 이었다."""
    C = around(3, .68, (0, 0, 0), Z, pi / 2)
    for p in C: lathe([(.10, .50), (.16, .56), (.55, .56), (.55, .58), (2.45, .58), (2.45, .56), (2.66, .56), (2.74, .48), (2.74, .30), (2.88, .30), (2.9, .26)], "alloy", 24, p); lathe([(.62, .57), (.63, .59), (2.35, .59), (2.36, .57)], "orange", 24, p); lathe([(1.75, .58), (1.75, .60), (2.1, .60), (2.1, .58)], "white", 24, p)
    ol = [(p.x + .72 * math.cos(t + a), p.y + .72 * math.sin(t + a)) for p, a in zip(C, (pi / 2, pi / 2 + 2 * pi / 3, pi / 2 + 4 * pi / 3)) for t in (-.75, -.25, .25, .75)]
    slab(ol, 0, .30, "dark", .03); b = slab([(x * 1.0, y * 1.0) for x, y in ol], 1.15, 1.45, "gun", .03); cut(b, [cyl(p + Vector((0, 0, .5)), p + Vector((0, 0, 2)), .585, 24) for p in C]); slab([(p.x * 1.0 + .34 * math.cos(t + a), p.y + .34 * math.sin(t + a)) for p, a in zip(C, (pi / 2, pi / 2 + 2 * pi / 3, pi / 2 + 4 * pi / 3)) for t in (-.9, 0, .9)], 2.90, 2.98, "cop", .01); [bo(p + Vector((0, 0, 2.97)), Z, .10) for p in C]; cyl((0, 0, 2.95), (0, 0, 3.3), .20, 6, .02, m="steel"); lathe([(3.04, .24), (3.06, .28), (3.14, .28), (3.16, .24)], "red", 12)
    with grp(rz=-pi / 6): box((1.12, 0, 1.30), (.34, .62, .52), .04, m="shell"); [box((1.295, -.18 + k * .12, 1.30), (.02, .07, .30), 0, m="EmitCoil" if k < 3 else "rubber") for k in range(4)]
    P_("Cell")
def Capacitor():
    """큰 축전기: 푸른 통 하나, 흰 도자기 단자 둘, 조임 고리 발."""
    lathe([(.0, .95), (.05, 1.02), (.3, 1.02), (.34, .98), (3.1, .98), (3.18, 1.04), (3.30, 1.04), (3.36, .98), (3.36, .86), (3.28, .84)], "alloy", 32); lathe([(.42, .98), (.43, 1.0), (3.02, 1.0), (3.03, .98)], "blue", 32); [lathe([(z, .99), (z, 1.012), (z + w, 1.012), (z + w, .99)], m, 32) for z, w, m in ((2.55, .22, "white"), (.62, .10, "hazard"))]
    lathe([(1.02, 1.0), (1.02, 1.12), (1.42, 1.12), (1.42, 1.0)], "dark", 32, loop=True); [(lambda t: [box((1.24 * math.cos(t), 1.24 * math.sin(t), .62), (.10, .34, 1.24), .02, (0, 0, t), m="dark"), box((1.42 * math.cos(t), 1.42 * math.sin(t), .05), (.46, .34, .10), .02, (0, 0, t), m="dark"), bo((1.46 * math.cos(t), 1.46 * math.sin(t), .10), Z, .08)])(t) for t in np.arange(3) * 2 * pi / 3 + .4]; box((1.15, -.0, 1.22), (.18, .3, .3), .02, m="steel"); bo((1.2, -.15, 1.22), (0, -1, 0), .08)
    for x in (-.46, .46): lathe([(3.26, .30), (3.34, .34)] + [q for k in range(3) for q in ((3.36 + k * .16, .22), (3.40 + k * .16, .32), (3.46 + k * .16, .32), (3.50 + k * .16, .22))] + [(3.9, .16)], "white", 20, (x, 0, 0)); cyl((x, 0, 3.85), (x, 0, 4.25), .10, 10, m="cop"); cyl((x, 0, 3.96), (x, 0, 4.08), .20, 6, .01, m="steel")
    box((0, 0, 4.10), (1.16, .18, .05), .01, m="cop"); cyl((-.25, 0, 4.2), (.25, 0, 4.2), .11, 12, .02, m="tan"); cyl((0, .55, 3.26), (0, .55, 3.42), .12, 8, .02, m="red"); P_("Capacitor")
def CoilPack():
    """가속 코일 묶음: 팔각 끝판 사이의 굵은 코일, 구리 급전 막대. 가운데가 뚫렸다."""
    z = 1.35; cyl((-1.9, 0, z), (1.9, 0, z), .84, 28, m="EmitCoil"); [lathe([(x - .23, .80), (x - .23, .96), (x - .20, .99), (x + .20, .99), (x + .23, .96), (x + .23, .80)], "gun" if k % 2 else "cop", 32, (0, 0, z), X, True) for k, x in enumerate(np.arange(7) * .55 - 1.65)]
    for s in (-1, 1):
        H = prism([(y, q + z) for y, q in cham(-1.35, 1.35, -1.35, 1.35, .5)], *sorted((s * 1.88, s * 2.18)), "shell", .03); cut(H, [cyl((-3, 0, z), (3, 0, z), .62, 28)]); lathe([(2.05, .44), (2.05, .64), (2.32, .64), (2.36, .60), (2.36, .46)], "gun", 28, (0, 0, z), (s, 0, 0), True); lathe([(2.10, .452), (2.10, .40), (1.6, .40)], "rubber", 24, (0, 0, z), (s, 0, 0))
        [bo((s * 2.18, y, z + q), (s, 0, 0), .09) for y in (-1.02, 1.02) for q in (-.82, .82)]; box((s * 2.03, 0, .09), (.5, 2.3, .18), .03, m="dark")
    [cyl((-1.9, y, z + q), (1.9, y, z + q), .10, 10, m="steel") for y in (-1.02, 1.02) for q in (-.82, .82)]
    for y in (-.28, .28): box((0, y, z + 1.14), (3.4, .16, .10), .015, m="cop"); [box((x, y, z + 1.03), (.16, .22, .14), .01, m="dark") for x in np.arange(-1.6, 1.7, .533)]; cyl((-1.5, y, z + 1.18), (-1.5, y, z + 1.46), .09, 8, m="cop"); cyl((-1.5, y, z + 1.22), (-1.5, y, z + 1.30), .16, 6, m="steel")
    P_("CoilPack")
def Transformer():
    """변압기: 겹쳐 쌓은 철심 두 기둥에 감긴 구리 권선, 위에 흰 단자."""
    for k in range(9):
        y = -.56 + k * .14; e = .0 if k % 2 else .03
        [box((0, y, q), (3.5 - e * 2, .125, .72 - e), .0, m="iron") for q in (.62, 3.18)]; [box((x, y, 1.9), (.74 - e, .125, 1.9), 0, m="iron") for x in (-1.15, 1.15)]
    for q in (.62, 3.18): [box((0, s * .74, q), (3.7, .16, .50), .03, m="paint") for s in (-1, 1)]; [cyl((x, -.88, q), (x, .88, q), .10, 6, m="steel") for x in (-1.6, 0, 1.6)]
    for x in (-1.15, 1.15):
        lathe([(1.02, .5), (1.02, .98), (1.10, .98), (1.12, .84)] + [p for k in range(9) for p in ((1.14 + k * .17, .86), (1.18 + k * .17, .92), (1.24 + k * .17, .92), (1.28 + k * .17, .86))] + [(2.68, .84), (2.70, .98), (2.78, .98), (2.78, .5)], "cop", 24, (x, 0, 0)); [lathe([(a, .85), (a, 1.0), (a + .09, 1.0), (a + .09, .85)], "tan", 24, (x, 0, 0)) for a in (1.0, 2.70)]
        [box((x, s * .92, 1.9), (.30, .10, 1.62), .02, m="tan") for s in (-1, 1)]
        for y in (-.36, .36): lathe([(3.5, .24), (3.58, .26)] + [p for k in range(3) for p in ((3.60 + k * .15, .15), (3.63 + k * .15, .24), (3.68 + k * .15, .24), (3.72 + k * .15, .15))] + [(4.06, .12)], "white", 16, (x, y, 0)); cyl((x, y, 4.0), (x, y, 4.28), .07, 8, m="cop"); cyl((x, y, 4.08), (x, y, 4.16), .13, 6, m="steel")
    [hose([(x, -.36, 4.12), (x * 1.05, -.8, 4.1), (x * 1.05, -1.02, 3.6), (x, -.98, 2.72)], .06, "red" if x < 0 else "rubber", 8, 4) for x in (-1.15, 1.15)]
    [box((x, 0, .13), (.5, 2.1, .26), .04, m="gun") for x in (-1.4, 1.4)]; [bo((x, s * .92, .26), Z, .09) for x in (-1.4, 1.4) for s in (-1, 1)]; box((0, -.84, 3.18), (.8, .06, .3), .01, m="hazard"); P_("Transformer")
def Sensor():
    """감지기 머리: 발판 위 갈래 틀이 좌우로 돌고, 큰 눈 하나와 작은 눈 둘이 달린 머리가 까딱인다."""
    lathe([(0, 1.12), (.06, 1.2), (.24, 1.2), (.40, .80), (.72, .62), (.9, .62)], "gun", 32); bolts(6, 1.0, (0, 0, .27), Z, .08); lathe([(.70, .66), (.70, .69), (.76, .69), (.76, .66)], "EmitCoil", 28); hose([(-.55, .0, .55), (-1.2, 0, .5), (-1.5, .2, .12), (-1.9, .3, .1)], .09); cyl((-1.85, .29, .11), (-2.2, .36, .11), .11, 10, .02, m="steel"); P_("Sensor")
    lathe([(.90, .70), (.94, .78), (1.14, .78), (1.20, .7)], "shell", 28); box((0, 0, 1.24), (.8, 2.3, .22), .05, m="shell")
    for s in (-1, 1): poly([(-.42, 1.15), (.42, 1.15), (.34, 2.2), (.20, 2.55), (-.20, 2.55), (-.34, 2.2)], *sorted((s * .96, s * 1.16)), .03, m="shell"); cyl((0, s * 1.1, 2.1), (0, s * 1.30, 2.1), .30, 20, .03, m="gun"); bolts(4, .18, (0, s * 1.30, 2.1), (0, s, 0), .045)
    P_("Sensor_Yoke", (0, 0, 1), "Sensor"); c = (0, 0, 2.1)
    loft([[(x, y * w, 2.1 + q * h) for y, q in ((-.7, -1), (.7, -1), (1, -.6), (1, .6), (.7, 1), (-.7, 1), (-1, .6), (-1, -.6))] for x, w, h in ((-1.25, .52, .42), (-1.0, .74, .62), (.35, .82, .74), (.75, .82, .74), (.85, .76, .68))], "paint", .02)
    lathe([(.75, .60), (1.2, .60), (1.25, .56), (1.25, .46), (1.0, .42)], "dark", 28, c, X); lathe([(.98, .43), (1.04, .30), (1.07, .10)], "scrn", 24, c, X); lathe([(1.22, .48), (1.22, .52), (1.27, .52), (1.27, .48)], "EmitCoil", 28, c, X, True); [box((-.75 + k * .2, 0, 2.1 + .70), (.07, .9, .22), .015, m="gun") for k in range(4)]
    for s in (-1, 1): cyl((.45, s * .46, 2.98), (1.02, s * .46, 2.98), .20, 16, .02, m="gun"); cyl((1.0, s * .46, 2.98), (1.035, s * .46, 2.98), .15, 16, m="scrn"); cyl((0, s * .70, 2.1), (0, s * .97, 2.1), .22, 14, m="steel"); box((.6, s * .46, 2.85), (.36, .30, .16), .02, m="dark")
    box((1.0, .0, 2.98), (.04, .22, .10), .01, m="EmitRed"); box((.55, 0, 2.90), (.4, .5, .12), .02, m="orange"); P_("Sensor_Head", c, "Sensor_Yoke")
    mv("Work", "Sensor_Yoke", rot=[(0, (0, 0, 0)), (.9, (0, 0, 48)), (1.1, (0, 0, 45)), (1.7, (0, 0, 45)), (3.0, (0, 0, -47)), (3.2, (0, 0, -45)), (3.5, (0, 0, -45)), (4, (0, 0, 0))]); mv("Work", "Sensor_Head", rot=[(0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.3, (0, -17, 0)), (1.6, (0, -15, 0)), (2.4, (0, 14, 0)), (3.2, (0, 12, 0)), (3.5, (0, -6, 0)), (4, (0, 0, 0))])
    mv("Idle", "Sensor_Yoke", rot=[(0, (0, 0, 0)), (1.3, (0, 0, 6)), (3.0, (0, 0, -6)), (4, (0, 0, 0))]); mv("Idle", "Sensor_Head", rot=[(0, (0, 0, 0)), (.8, (0, 3, 0)), (2.2, (0, -2, 0)), (4, (0, 0, 0))])
def Antenna():
    """안테나 모듈: 반사판 앞에 용수철처럼 감긴 송신선이 솟아 하늘을 겨눈다."""
    lz([(0, 1.25, 1.0, .16), (.10, 1.35, 1.1, .16), (.80, 1.35, 1.1, .16), (.98, 1.1, .85, .16)], "paint", .03); [box((1.36, y, .45), (.06, .22, .32), .02, m="gold") for y in (-.6, -.25)]; box((1.35, .4, .45), (.05, .7, .4), .02, m="dark"); [box((1.38, .18 + k * .15, .45), (.02, .08, .22), 0, m="EmitCoil") for k in range(4)]; [box((x, -1.12, .45), (.08, .08, .5), .01, m="dark") for x in np.arange(-.9, 1, .22)]; [box((x, y, .04), (.4, .4, .08), .02, m="rubber") for x in (-1.05, 1.05) for y in (-.8, .8)]; P_("Antenna")
    lathe([(.95, .55), (1.0, .62), (1.14, .62), (1.2, .5), (1.5, .26)], "gun", 24); [poly([(-.24, 1.15), (.24, 1.15), (.22, 1.95), (-.22, 1.95)], *sorted((s * .26, s * .42)), .02, m="gun") for s in (-1, 1)]; cyl((0, -.5, 1.8), (0, .5, 1.8), .14, 12, .01, m="steel")
    with grp(0, 0, 1.8, ry=.62):
        cyl((0, 0, -.3), (0, 0, .5), .22, 14, .02, m="dark"); lathe([(.42, .3), (.46, 1.42), (.40, 1.50), (.50, 1.56), (.60, 1.50), (.54, 1.40), (.54, .3)], "shell", 32); [box((.85 * math.cos(t), .85 * math.sin(t), .40), (1.1, .07, .12), .01, (0, 0, t), m="gun") for t in np.arange(6) * pi / 3]
        cyl((0, 0, .5), (0, 0, 3.5), .075, 10, m="white"); cyl((0, 0, 3.45), (0, 0, 3.62), .13, 10, .03, m="orange"); n = 5.5; tube([(.46 * math.cos(t), .46 * math.sin(t), .62 + 2.7 * t / (2 * pi * n)) for t in np.linspace(0, 2 * pi * n, int(n * 14) + 1)], .055, "cop", 6)
        [cyl((0, 0, z), (.46 * math.cos(q), .46 * math.sin(q), z), .03, 6, m="white") for k in range(5) for z, q in ((.62 + 2.7 * (k + .75) / n, 2 * pi * .75),)]
    P_("Antenna_Head", (0, 0, 1.1), "Antenna"); spin("Antenna_Head", Z, 0, 1); mv("Idle", "Antenna_Head", rot=[(0, (0, 0, 0)), (1.6, (0, 0, 9)), (3.2, (0, 0, -7)), (4, (0, 0, 0))])
def Cables():
    """배선 묶음: 여러 색 선을 둥글게 사려 띠로 묶었다. 끝마다 꽂개."""
    R = random.Random(4); cols = ("rubber", "red", "rubber", "orange", "blue", "rubber", "white", "rubber", "rubber")
    for k, m in enumerate(cols):
        a = 2 * pi * k / 8; u, w = (.24 * math.cos(a), .24 * math.sin(a)) if k < 8 else (0, 0); tube(spl([((1.45 + u + R.uniform(-.05, .05)) * math.cos(t), (1.3 + u + R.uniform(-.05, .05)) * math.sin(t), .36 + w + R.uniform(-.03, .03)) for t in np.arange(14) * 2 * pi / 14], 3, True), .10, m, 7, True)
    for t in np.arange(5) * 2 * pi / 5 + .35:
        with grp(1.45 * math.cos(t), 1.3 * math.sin(t), .36, rz=t): tube([(.40 * math.cos(q), 0, .38 * math.sin(q)) for q in np.arange(12) * pi / 6], .035, "dark", 4, True); [box((.37, y, 0), (.10, .10, .22), .01, m="canvas") for y in (0,)]
    for P, m, z in (([(-.4, -1.45, .5), (.5, -1.75, .45), (1.5, -1.75, .22), (2.2, -1.5, .20), (2.75, -1.1, .22)], "red", 0), ([(-.5, -1.2, .6), (.4, -1.45, .7), (1.4, -1.1, .75), (2.1, -.6, .30), (2.6, -.2, .22)], "rubber", 1)):
        hose(P, .10, m, 7, 5); a, b = Vector(P[-2]), Vector(P[-1]); d = (b - a); d.z = 0; d.normalize(); lathe([(-.25, .11), (-.15, .17), (.05, .17), (.08, .22), (.42, .22), (.44, .18), (.62, .18), (.62, .13), (.4, .13)], "gun" if z else "orange", 14, b, d); [cyl(b + d * .4 + Vector((-d.y * q, d.x * q, 0)), b + d * .6 + Vector((-d.y * q, d.x * q, 0)), .03, 6, m="gold") for q in (-.06, .06)]
    P_("Cables")
def Display():
    """표시 화면: 차양 달린 두꺼운 틀, 어두운 유리에 파형. 훑는 막대가 지나간다."""
    lz([(0, 1.0, 1.3, .2), (.16, 1.0, 1.3, .2), (.24, .8, 1.1, .2)], "gun", .02); [poly([(-.5, .2), (.35, .2), (.2, 1.2), (-.3, 1.2)], *sorted((s * .5, s * .7)), .03, m="dark") for s in (-1, 1)]; cyl((0, -.85, 1.05), (0, .85, 1.05), .17, 14, .02, m="steel")
    W, H, z = 1.95, 1.25, 2.15
    with grp():
        prism([(y, q + z) for y, q in cham(-W, W, -H, H, .22)], -.30, .16, "paint", .04); F = prism([(y, q + z) for y, q in cham(-W - .05, W + .05, -H - .05, H + .05, .24)], .10, .30, "dark", .03); cut(F, [box((.3, 0, z + .12), (.7, 3.3, 1.8), 0)]); box((.17, 0, z + .12), (.06, 3.32, 1.82), 0, m="scrn"); [box((.33, s * (W - .14), z + s2 * (H - .14)), (.12, .34, .34), .04, m="orange") for s in (-1, 1) for s2 in (-1, 1)]
        poly([(.1, z + H + .02), (.72, z + H - .06), (.72, z + H + .02), (.1, z + H + .14)], -W + .1, W - .1, .015, m="shell"); [box((-.33, 0, z - .7 + k * .24), (.08, 2.6, .10), .01, m="dark") for k in range(7)]
        x = .205; [box((x, -1.5 + k * .1, z + .28), (.008, .05, .06 + .9 * abs(math.sin(k * .9) * math.sin(k * .21 + .3))), 0, m="EmitCoil") for k in range(24)]; [box((x, 0, z + q), (.006, 3.1, .012), 0, m="alloy") for q in (-.32, .88)]; [box((x, -1.5 + k * .28, z - .52), (.008, .20, .12 + .05 * (k % 3)), 0, m="EmitAmber" if k == 4 else "EmitGreen") for k in range(6)]; [box((x, 1.2, z + .75 - k * .2), (.008, (.6, .4, .5, .3)[k], .05), 0, m="EmitCoil") for k in range(4)]
        [cyl((.28, -1.3 + k * .3, z - 1.07), (.36, -1.3 + k * .3, z - 1.07), .09, 10, .01, m="rubber") for k in range(5)]; lathe([(.28, .15), (.42, .15), (.44, .12)], "steel", 14, (0, 1.2, z - 1.07), X)
    P_("Display"); box((.215, -1.5, z + .28), (.008, .03, 1.1), 0, m="EmitWhite"); P_("Display_Sweep", (.215, -1.5, z + .28), "Display"); [mv(c, "Display_Sweep", pos=K, ease="linear") for c, K in (("Idle", [(0, (0, 0, 0)), (3.8, (0, .232, 0)), (4, (0, 0, 0))]), ("Work", [(0, (0, 0, 0)), (1.25, (0, .232, 0)), (1.333, (0, 0, 0)), (2.58, (0, .232, 0)), (2.667, (0, 0, 0)), (3.92, (0, .232, 0)), (4, (0, 0, 0))]))]

# ==================== parts_struct ====================
def ArmorPlate():
    """장갑판: 가운데가 솟은 꺾인 두꺼운 판, 아래에 어두운 속판, 위에 덧판과 들고리."""
    def sec(x, k, t0, t1): O = ((-2.15, 0), (-1.25, .95), (1.25, .95), (2.15, 0)); return [(x, y * k, .10 + q * (.55 + .45 * k) + t1) for y, q in O] + [(x, y * k, .10 + q * (.55 + .45 * k) + t0) for y, q in O[::-1]]
    loft([sec(-3.1, .70, .12, .40), sec(-2.5, 1, .12, .40), sec(2.5, 1, .12, .40), sec(3.1, .70, .12, .40)], "shell", .04); loft([sec(-2.8, .74, -.10, .08), sec(-2.35, .98, -.10, .08), sec(2.35, .98, -.10, .08), sec(2.8, .74, -.10, .08)], "dark", .02)
    slab([(-2.1, -.95), (.9, -.95), (1.5, -.35), (1.5, .95), (-1.5, .95), (-2.1, .35)], 1.40, 1.60, "paint", .04); slab([(1.75, -.95), (2.35, -.95), (2.35, .95), (1.75, .95)], 1.40, 1.52, "paint2", .03)
    [bo((x, y, 1.60), Z, .10) for x, y in ((-1.8, -.7), (.75, -.7), (1.25, -.15), (1.25, .7), (-1.3, .7), (-1.85, .25))]
    n = Vector((0, -.95, .90)).normalized()
    for s in (-1, 1): [bo((x, s * 1.72, .90), (0, s * n.y * -1, n.z), .10) for x in (-2.2, -1.1, 0, 1.1, 2.2)]
    for x in (-2.55, 2.62): ring((x, 0, 1.5), Y, .24, .07, 16, m="steel")
    box((-.3, 0, 1.61), (.9, .12, .02), 0, m="hazard"); P_("ArmorPlate")
def Beam():
    """뼈대 보: 둥근 구멍을 뚫어 무게를 덜어 낸 I형 보, 양 끝 볼트판."""
    w = box((0, 0, 1.0), (7.6, .16, 1.7), 0, m="paint"); cut(w, [cyl((x, -1, 1.0), (x, 1, 1.0), .52, 24) for x in (-2.8, -1.4, 0, 1.4, 2.8)]); [lathe([(-.16, .50), (-.16, .60), (.16, .60), (.16, .50)], "paint2", 24, (x, 0, 1.0), Y, True) for x in (-2.8, -1.4, 0, 1.4, 2.8)]
    [box((0, 0, z), (7.7, 1.4, .18), .03, m="paint") for z in (.09, 1.91)]; [box((x, s * .37, 1.0), (.10, .58, 1.66), .01, m="paint2") for x in (-2.1, -.7, .7, 2.1) for s in (-1, 1)]
    for s in (-1, 1): box((s * 3.9, 0, 1.0), (.2, 1.7, 2.3), .04, m="orange"); [bo((s * 4.0, y, z), (s, 0, 0), .12) for y in (-.6, .6) for z in (.25, 1.0, 1.75)]
    P_("Beam")
def plug(x, c, d): lathe([(-.05, .36), (.0, .36)], "rubber", 20, (x, *c), (d, 0, 0))
def PipeStraight():
    """곧은 배관(지름과 이음판이 밸브·꺾임·갈래와 같다)."""
    z = .92; lathe([(-2.9, .30), (-2.9, .44), (2.9, .44), (2.9, .30)], "paint", 24, (0, 0, z), X, True); flange(2.84, .86, .18, .30, "gun", (0, z), 1); flange(-3.02, .86, .18, .30, "gun", (0, z), -1); [lathe([(x, .43), (x + .05, .49), (x + .10, .43)], "steel", 24, (0, 0, z), (s, 0, 0)) for x in (2.72,) for s in (-1, 1)]
    [lathe([(x, .435), (x, .455), (x + w, .455), (x + w, .435)], m, 24, (0, 0, z), X) for x, w, m in ((-1.9, .5, "blue"), (-1.32, .14, "blue"))]; lathe([(.7, .44), (.7, .56), (1.1, .56), (1.1, .44)], "dark", 24, (0, 0, z), X, True); box((.9, 0, z + .66), (.4, .24, .3), .03, m="dark"); bo((1.1, 0, z + .68), X, .08); P_("PipeStraight")
def PipeElbow():
    """꺾임 배관: 바닥 이음판에서 올라와 앞으로 꺾인다."""
    R = 1.35; tube([(-.6, 0, .1)] + [(-.6 + R * (1 - math.cos(t)), 0, .75 + R * math.sin(t)) for t in np.linspace(0, pi / 2, 9)] + [(1.45, 0, .75 + R)], .44, "paint", 24)
    with grp(-.6, 0, 0, ry=-pi / 2): flange(0, .86, .18, .30, "gun", (0, 0), 1); lathe([(.18, .55), (.26, .44)], "steel", 24, ax=X)
    flange(1.42, .86, .18, .30, "gun", (0, .75 + R), 1); lathe([(1.44, .32), (1.47, .32)], "rubber", 24, (0, 0, .75 + R), X); lathe([(1.30, .43), (1.35, .50), (1.42, .53)], "steel", 24, (0, 0, .75 + R), X)
    for t in (.35, 1.2): d = Vector((math.sin(t), 0, math.cos(t))); p = Vector((-.6 + R * (1 - math.cos(t)), 0, .75 + R * math.sin(t))); lathe([(-.05, .43), (0, .48), (.05, .43)], "steel", 24, p, d)
    poly([(-.45, .15), (.55, .15), (.42, .3), (-.05, 1.0), (-.3, 1.0)], -.07, .07, .01, m="paint2"); P_("PipeElbow")
def PipeTee():
    """갈래 배관: 옆으로 지나는 관에서 위로 하나가 갈라진다."""
    z = .92; lathe([(-1.7, .30), (-1.7, .44), (-.75, .44), (-.6, .52), (.6, .52), (.75, .44), (1.7, .44), (1.7, .30)], "paint", 24, (0, 0, z), X, True); lathe([(z, .50), (z + .62, .50), (z + .72, .44), (z + 1.3, .44)], "paint", 24); flange(1.62, .86, .18, .30, "gun", (0, z), 1); flange(-1.80, .86, .18, .30, "gun", (0, z), -1)
    with grp(0, 0, z, ry=-pi / 2): flange(1.22, .86, .18, .30, "gun", (0, 0), 1); lathe([(1.30, .32), (1.32, .32)], "rubber", 24, ax=X)
    [lathe([(x, .43), (x + .05, .49), (x + .10, .43)], "steel", 24, (0, 0, z), (s, 0, 0)) for x in (.80,) for s in (-1, 1)]; cyl((0, -.45, z), (0, -.74, z), .16, 6, .02, m="steel"); lathe([(.70, .22), (.72, .26), (.80, .26), (.82, .2)], "gold", 12, (0, 0, z), (0, -1, 0)); P_("PipeTee")
def Coupling():
    """이음쇠: 두 이음판 사이의 주름관과 당김 봉 셋. 어긋난 관을 잇는다."""
    z = .98; [lathe([(-1.0, .32), (-1.0, .5)] + [p for k in range(8) for p in ((-.86 + k * .215, .50), (-.80 + k * .215, .72), (-.72 + k * .215, .72), (-.66 + k * .215, .50))] + [(1.0, .5), (1.0, .32)], "alloy", 28, (0, 0, z), X, True)]
    for s in (-1, 1): lathe([(.98, .32), (.98, .86), (1.02, .90), (1.18, .90), (1.22, .86), (1.22, .32)], "gun", 28, (0, 0, z), (s, 0, 0), True); [bo(p, (s, 0, 0), .06) for p in around(6, .66, (s * 1.22, 0, z), X, pi / 6)]
    for k in range(3):
        with grp(0, 0, z, rx=2 * pi * k / 3 + .5): [box((s * 1.1, 0, .92), (.18, .42, .42), .04, m="orange") for s in (-1, 1)]; cyl((-1.5, 0, .98), (1.5, 0, .98), .08, 10, m="steel"); [cyl((x, 0, .98), (x + .14, 0, .98), .16, 6, m="steel") for x in (-1.34, 1.20)]
    P_("Coupling")
def BoltBox():
    """볼트 상자: 칸을 나눈 열린 통에 볼트와 너트가 수북하다."""
    B = loft([[(x * k, y * k, z) for x, y in cham(-1.7, 1.7, -1.15, 1.15, .2)] for z, k in ((0, .88), (.08, .90), (1.05, 1.0))], "orange", .03); cut(B, [loft([[(x * k, y * k, z) for x, y in cham(-1.55, 1.55, -1.0, 1.0, .16)] for z, k in ((.18, .9), (1.3, 1.02))], "orange")])
    [box((s * 1.72, 0, 1.0), (.16, 1.9, .16), .03, m="dark") for s in (-1, 1)]; [box((0, s * 1.17, 1.0), (3.1, .16, .16), .03, m="dark") for s in (-1, 1)]; box((.1, 0, .60), (.07, 1.95, .75), .01, m="dark"); box((.85, .05, .58), (1.4, .07, .70), .01, m="dark"); box((0, 0, .42), (2.6, 1.55, .3), 0, m="rubber")
    R = random.Random(3)
    for k in range(46):
        big = k < 24; x, y = (R.uniform(-1.3, -.1), R.uniform(-.78, .78)) if big else (R.uniform(.3, 1.35), R.uniform(.25, .8)); h = .62 + .28 * (1 - abs(x + .7)) * (1 - abs(y)) if big else .66; s = 1.0 if big else .72
        with grp(x, y, h + (k % 3) * .09, R.uniform(-.5, .5) + (pi / 2 if R.random() < .85 else 0), R.uniform(-.4, .4), R.uniform(0, 6.28)): cyl((0, 0, -.24 * s), (0, 0, .16 * s), .062 * s, 6, m="steel" if k % 4 else "gold"); cyl((0, 0, .14 * s), (0, 0, .24 * s), .125 * s, 6, m="edge" if k % 3 else "steel")
    for k in range(26):
        with grp(R.uniform(.3, 1.35), R.uniform(-.78, -.12), .60 + (k % 4) * .075, R.uniform(-.7, .7), R.uniform(-.7, .7), R.uniform(0, 6)): lathe([(-.05, .06), (-.05, .15), (.05, .15), (.05, .06)], "steel" if k % 3 else "gold", 6, loop=True)
    P_("BoltBox")
def Rods():
    """용접봉 묶음: 여닫는 통에 꽂힌 봉들. 겉은 회색 피복, 끝은 맨쇠."""
    lathe([(0, .74), (.06, .80), (.24, .80), (.28, .72), (2.5, .72), (2.52, .80), (2.72, .80), (2.76, .74), (2.76, .64), (2.2, .64)], "paint", 24); [lathe([(z, .71), (z, .76), (z + .10, .76), (z + .10, .71)], "dark", 24) for z in (.8, 1.9)]; lathe([(1.2, .72), (1.2, .735), (1.6, .735), (1.6, .72)], "orange", 24)
    R = random.Random(5); P = [(0, 0)] + [(.21 * math.cos(t), .21 * math.sin(t)) for t in np.arange(6) * pi / 3] + [(.42 * math.cos(t), .42 * math.sin(t)) for t in np.arange(12) * pi / 6]
    for x, y in P: h = R.uniform(3.9, 4.35); a, b = R.uniform(-.05, .05) + x * .35, R.uniform(-.05, .05) + y * .35; f = lambda z: (x + a * (z - 2.2) / 2, y + b * (z - 2.2) / 2, z); cyl(f(1.9), f(h), .075, 8, m="foil" if R.random() < .7 else "tan"); cyl(f(h), f(h + .32), .042, 6, m="edge")
    with grp(-.80, 0, 2.7, ry=-1.9): lathe([(0, .74), (.04, .80), (.42, .80), (.50, .70), (.50, .3)], "paint", 24, (.86, 0, 0)); lathe([(.0, .7), (-.02, .7)], "rubber", 20, (.86, 0, 0))
    box((-.84, 0, 2.62), (.2, .5, .26), .03, m="dark"); cyl((-.90, -.32, 2.72), (-.90, .32, 2.72), .07, 8, m="steel"); hose([(.70, -.35, 2.3), (.95, -.5, 2.25), (.95, -.5, .8), (.70, -.35, .7)], .05, "canvas"); P_("Rods")
def GlassPane():
    """창유리판: 받침틀에 세운 두꺼운 유리, 모서리 보호대, 붙어 있는 흡착 손잡이 둘."""
    with grp(0, 0, .32, rx=-.14):
        box((0, 0, 1.75), (4.6, .14, 3.4), .02, m="Glass")
        for s in (-1, 1): box((s * 2.32, 0, 1.75), (.06, .17, 3.44), .01, m="glassy"); [box((s * 2.12, 0, z), (.5, .30, .5), .05, m="orange") for z in (.2, 3.28)]
        box((0, 0, 3.47), (4.6, .17, .06), .01, m="glassy")
        for x in (-1.0, 1.0): [lathe([(.07, .42), (.10, .44), (.16, .38), (.22, .2)], "rubber", 24, (x, 0, z), (0, -1, 0)) for z in (1.4, 2.3)]; [cyl((x, -.18, z), (x, -.42, z), .10, 10, m="gun") for z in (1.4, 2.3)]; cyl((x, -.42, 1.2), (x, -.42, 2.5), .10, 12, .03, m="gun"); cyl((x, -.42, 1.62), (x, -.42, 2.08), .13, 12, .02, m="rubber")
        for x in (-1.6, 1.6): box((x, .26, 1.6), (.24, .16, 3.1), .03, m="gun"); [box((x, .14, z), (.30, .10, .4), .02, m="rubber") for z in (.6, 2.8)]
    for x in (-1.6, 1.6): prism([(-.75, 0), (1.7, 0), (1.7, .2), (.25, .2), (.25, .34), (-.30, .34), (-.75, .2)], x - .18, x + .18, "gun", .03); tube([(x, 1.55, .15), (x, .70, 2.35)], .08, "steel", 8); bo((x, 1.5, .2), Z, .09); box((x, -.42, .42), (.36, .14, .36), .03, m="gun")
    [box((0, y, .10), (3.4, .2, .16), .02, m="gun") for y in (1.2, -.1)]; P_("GlassPane")
def Insulation():
    """단열재 두루마리: 은박을 댄 솜 판이 말려 있고 끝자락이 풀려 있다."""
    n = 4; r0, p = .28, .245; th = np.linspace(0, 2 * pi * n, 26 * n + 1); Rm = r0 + p * n; C = lambda t, r: (r * math.cos(t - pi / 2), Rm + r * math.sin(t - pi / 2))
    for a, b, m, w in ((.0, .165, "foam", 1.55), (.165, .20, "foil", 1.60)):
        S = [[(*C(t, r0 + p * t / (2 * pi) - (.2 - q)), y) for q, y in ((a, -w), (b, -w), (b, w), (a, w))] for t in th]
        S = [[(x, y, z) for x, z, y in s] for s in S]; S += [[(x, y, max(0, (.2 - q)) * 1.0 + h * k) for q, y, k in ((a, -w, 1), (b, -w, 1), (b, w, 1), (a, w, 1))] for x, h in ((.5, 0), (1.1, .01), (1.7, .05), (2.2, .16), (2.5, .30))]; loft(S, m)
    lathe([(-1.62, .20), (-1.62, .27), (1.62, .27), (1.62, .20)], "tan", 16, (0, 0, Rm), Y, True)
    P_("Insulation")
def DoorDrive():
    """문 구동부: 톱니 막대가 옆으로 밀리고, 위의 전동기가 작은 톱니로 굴린다."""
    pz = .92; q = 2 * pi * .5 / 14; lz([(0, 3.4, .62, .1), (.16, 3.4, .62, .1)], "gun", .02); [box((0, s * .42, .42), (6.4, .16, .62), .03, m="paint") for s in (-1, 1)]
    [bo((x, s * .50, .48), (0, s, 0), .08) for x in (-2.7, -1.6, 1.6, 2.7) for s in (-1, 1)]; [cyl((x, -.36, .30), (x, .36, .30), .14, 12, m="steel") for x in (-2.4, -.8, .8, 2.4)]
    [poly([(-.95, .3), (.95, .3), (.95, .9), (.60, 2.05), (-.60, 2.05), (-.95, .9)], *sorted((s * .50, s * .66)), .03, m="shell") for s in (-1, 1)]; [cut(o, [cyl((0, -2, pz + .5), (0, 2, pz + .5), .40, 24)]) for o in sk.OBJ[-2:]]
    c = (0, 0, pz + .5); lathe([(.64, .62), (.70, .66), (1.0, .66), (1.05, .60), (2.4, .60), (2.5, .5)], "gun", 24, c, Y); [box((.62 * math.cos(t), 1.7, c[2] + .62 * math.sin(t)), (.10, 1.1, .07), .01, (0, -t, 0), m="paint") for t in np.arange(14) * 2 * pi / 14]; box((-.0, 1.5, 2.18), (.5, .7, .3), .04, m="orange"); box((-1.6, .0, 1.05), (.9, 1.0, .62), .06, m="paint2"); [cyl((-1.75 + k * .2, -.5, 1.12), (-1.75 + k * .2, -.53, 1.12), .06, 8, m=m) for k, m in enumerate(("EmitGreen", "EmitAmber", "EmitCoil"))]; hose([(-1.3, .3, 1.35), (-1.1, .8, 1.8), (-.6, 1.4, 2.2), (-.2, 1.5, 2.2)], .08); box((0, 0, 2.02), (1.0, 1.3, .12), .03, m="shell")
    P_("DoorDrive"); m_ = 1 / 14; P = [(-3.0, .46), (3.0, .46)]
    for k in range(12, -13, -1): x = k * q + q / 2; P += [(x + .26 * q, pz - 1.1 * m_), (x + .12 * q, pz + .85 * m_), (x - .12 * q, pz + .85 * m_), (x - .26 * q, pz - 1.1 * m_)]
    poly([P[0], P[1], (3.0, pz - 1.1 * m_)] + P[2:] + [(-3.0, pz - 1.1 * m_)], -.22, .22, 0, m="edge"); box((3.25, 0, .84), (.5, .5, .8), .05, m="gun"); H = box((3.72, 0, 1.0), (.7, .16, .9), .03, m="orange"); cut(H, [cyl((3.80, -1, 1.08), (3.80, 1, 1.08), .17, 16)]); P_("DoorDrive_Rack", (0, 0, pz), "DoorDrive")
    with grp(0, .24, c[2], rx=pi / 2): gear((0, 0, 0), .5, 14, .48, "gold", .16, -pi / 2); cyl((0, 0, -.6), (0, 0, 1.02), .20, 14, .02, m="edge"); cyl((0, 0, .86), (0, 0, 1.06), .30, 6, .02, m="steel"); box((0, .2, 1.07), (.08, .2, .03), 0, m="hazard")
    P_("DoorDrive_Pinion", c, "DoorDrive"); a = math.degrees(1); K = [(0, 0), (.25, -.006), (1.5, .118), (1.7, .114), (1.9, .115), (2.3, .115), (3.6, -.003), (3.8, .001), (4, 0)]
    mv("Work", "DoorDrive_Rack", pos=[(t, (d, 0, 0)) for t, d in K]); mv("Work", "DoorDrive_Pinion", rot=[(t, (0, -d / .05 * a, 0)) for t, d in K])

# ==================== parts_power ====================
def FusionCore():
    """핵융합 심: 가운데 기둥을 두른 도넛 통, 여덟 자석, 통 사이 틈으로 새는 빛. 바깥 고리와 위 고리가 서로 반대로 돈다."""
    z = 1.75; R0 = 1.75; o8 = lambda r, h: [(r * math.cos(t), r * math.sin(t), h) for t in np.arange(8) * pi / 4 + pi / 8]
    loft([o8(2.3, 0), o8(2.45, .1), o8(2.45, .34), o8(2.1, .52), o8(1.3, .60)], "shell", .03); [box((2.28 * math.cos(t), 2.28 * math.sin(t), .22), (.12, .6, .16), .02, (0, 0, t), m="dark") for t in np.arange(8) * pi / 4]; [bo((2.05 * math.cos(t), 2.05 * math.sin(t), .50), Z, .08) for t in np.arange(8) * pi / 4 + pi / 8]
    ring((0, 0, z), Z, R0, .34, 40, m="EmitCoil")
    for k in range(8):
        a = k * pi / 4; tube([(R0 * math.cos(t), R0 * math.sin(t), z) for t in np.linspace(a - .335, a + .335, 7)], [.50, .56, .56, .56, .56, .56, .50], "gun", 16)
        with grp(rz=a): prism([(-.20, z - .95), (.20, z - .95), (.20, z - .70), (-.20, z - .70)], .9, 2.45, "paint", .03); poly([(.62, z - .9), (.92, z - .9), (.92, z + .9), (.62, z + .9)], -.20, .20, .03, m="paint"); poly([(.75, z + .66), (2.05, z + .66), (2.42, z + .35), (2.42, z - .78), (2.62, z - .78), (2.62, z + .45), (2.15, z + .92), (.75, z + .92)], -.20, .20, .04, m="paint"); box((2.62, 0, z - .1), (.05, .20, .5), .01, m="orange"); box((2.2, 0, .68), (.36, .34, .4), .03, m="dark")
    cyl((0, 0, .5), (0, 0, 3.0), .56, 20, m="dark"); [lathe([(h, .55), (h, .64), (h + .16, .64), (h + .16, .55)], "cop", 24) for h in np.arange(.75, 2.75, .28)]; lathe([(2.82, .60), (2.86, .82), (3.02, .82), (3.10, .70), (3.10, .5), (3.5, .42)], "shell", 24); lathe([(3.5, .30), (3.86, .30), (3.92, .24)], "gun", 16); cyl((0, 0, 3.9), (0, 0, 4.05), .16, 12, m="EmitCoil"); P_("FusionCore")
    lathe([(z - .16, 2.80), (z - .20, 2.95), (z + .20, 2.95), (z + .16, 2.80)], "steel", 48, loop=True); lathe([(z - .05, 2.94), (z - .05, 2.97), (z + .05, 2.97), (z + .05, 2.94)], "EmitCoil", 48, loop=True)
    for k in range(6):
        with grp(rz=k * pi / 3): box((2.96, 0, z), (.34, .85, .70), .08, m="shell"); box((3.13, 0, z), (.06, .36, .26), .02, m="dark"); [bo((3.12, s * .30, z), X, .055) for s in (-1, 1)]
    P_("FusionCore_Ring", (0, 0, z), "FusionCore")
    lathe([(3.18, .86), (3.14, .98), (3.34, .98), (3.30, .86)], "steel", 32, loop=True)
    for k in range(4):
        with grp(rz=k * pi / 2): box((.70, 0, 3.24), (.5, .14, .12), .02, m="gun"); box((1.02, 0, 3.24), (.30, .42, .34), .05, m="orange" if k == 0 else "dark")
    P_("FusionCore_Rotor", (0, 0, 3.24), "FusionCore"); spin("FusionCore_Ring", Z, 1, 4); spin("FusionCore_Rotor", (0, 0, -1), 1, 7)
def FuelRods():
    """연료 막대와 통: 두꺼운 차폐통에 일곱 막대. 가운데 것이 들려 올라온다."""
    lathe([(0, 1.35), (.08, 1.42), (.42, 1.42), (.50, 1.30), (2.5, 1.30), (2.58, 1.42), (2.92, 1.42), (3.0, 1.34), (3.0, 1.0), (.4, .98)], "paint", 32); [lathe([(h, 1.29), (h, 1.36), (h + .14, 1.36), (h + .14, 1.29)], "gun", 32) for h in (.95, 1.95)]; lathe([(1.32, 1.30), (1.32, 1.325), (1.72, 1.325), (1.72, 1.30)], "hazard", 32)
    for k in range(6):
        with grp(rz=k * pi / 3 + pi / 6): box((1.38, 0, 1.5), (.16, .26, 2.1), .03, m="shell"); poly([(1.36, 2.62), (1.60, 2.62), (1.60, 3.06), (1.30, 3.16), (1.18, 3.10), (1.18, 3.02), (1.36, 2.98)], -.13, .13, .02, m="steel")
    G = lathe([(2.62, 1.0), (2.76, 1.0)], "dark", 32); H = [(0, 0)] + [(.62 * math.cos(t), .62 * math.sin(t)) for t in np.arange(6) * pi / 3]; cut(G, [cyl((x, y, 2), (x, y, 3.5), .235, 16) for x, y in H]); lathe([(1.0, .97), (1.02, .97)], "EmitGreen", 24)
    def rod(x, y): lathe([(1.1, .19), (3.05, .19), (3.08, .21), (3.18, .21), (3.21, .19), (3.42, .19), (3.46, .12), (3.62, .10)], "alloy", 14, (x, y, 0)); lathe([(3.22, .19), (3.22, .20), (3.36, .20), (3.36, .19)], "EmitGreen", 14, (x, y, 0)); ring((x, y, 3.74), Y, .11, .035, 12, m="steel")
    [rod(x, y) for x, y in H[1:]]
    for s in (-1, 1): cyl((0, s * 1.3, 2.2), (0, s * 1.62, 2.2), .16, 14, .02, m="steel"); lathe([(1.60, .2), (1.62, .25), (1.74, .25), (1.76, .2)], "gun", 14, (0, 0, 2.2), (0, s, 0))
    P_("FuelRods"); rod(0, 0); [lathe([(h, .19), (h, .20), (h + .22, .20), (h + .22, .19)], "EmitGreen", 14) for h in (2.2, 2.62)]; P_("FuelRods_Rod", (0, 0, 2), "FuelRods")
    mv("Work", "FuelRods_Rod", pos=[(0, (0, 0, 0)), (.25, (0, 0, .004)), (1.5, (0, 0, .122)), (1.75, (0, 0, .118)), (2.3, (0, 0, .120)), (3.4, (0, 0, -.002)), (3.6, (0, 0, .002)), (4, (0, 0, 0))]); mv("Idle", "FuelRods_Rod", rot=[(0, (0, 0, 0)), (4, (0, 0, 360))], ease="linear")
def Coolant():
    """냉각재 통: 눕힌 푸른 통을 냉각관이 감싼다. 앞에 압력 바늘과 잠금쇠."""
    z = 1.55; c = (0, 0, z); lathe([(-2.3, .35), (-2.2, .72), (-1.95, .98), (-1.7, 1.06), (1.7, 1.06), (1.95, .98), (2.2, .72), (2.3, .35)], "blue", 32, c, X); [lathe([(x, 1.05), (x, 1.12), (x + .22, 1.12), (x + .22, 1.05)], "gun", 32, c, X) for x in (-1.6, 1.38)]; lathe([(-.18, 1.05), (-.18, 1.075), (.18, 1.075), (.18, 1.05)], "white", 32, c, X)
    for a, b in ((-1.25, -.32), (.32, 1.25)): n = 4; tube([(a + (b - a) * t / (2 * pi * n), 1.15 * math.cos(t), z + 1.15 * math.sin(t)) for t in np.linspace(0, 2 * pi * n, n * 24 + 1)], .085, "cop", 7)
    for x in (-1.49, 1.49): prism([(-1.35, 0), (1.35, 0), (1.35, .2), (1.18, .9), (1.10, 1.30), (.95, 1.0), (.55, .60), (0, .46), (-.55, .60), (-.95, 1.0), (-1.10, 1.30), (-1.18, .9), (-1.35, .2)], x - .13, x + .13, "gun", .02)
    [box((0, s * 1.15, .12), (3.3, .22, .18), .03, m="gun") for s in (-1, 1)]; hose([(-1.25, 1.15, z), (-1.7, 1.3, z + .4), (-2.0, .9, z + .95), (-2.05, .3, z + .9), (-2.05, 0, z + .78)], .085, "cop", 7)
    cyl((2.2, 0, z), (2.62, 0, z), .22, 16, m="steel"); lathe([(2.36, .22), (2.38, .34), (2.54, .34), (2.56, .22)], "gun", 6, c, X); cyl((2.62, 0, z), (2.80, 0, z), .16, 14, m="gold"); cyl((2.46, 0, z), (2.46, 0, z + .5), .09, 10, m="steel"); box((2.46, 0, z + .52), (.14, .8, .12), .03, m="red")
    cyl((0, 0, z + 1.0), (0, 0, z + 1.35), .14, 12, m="steel"); lathe([(-.16, .40), (-.14, .46), (.12, .46), (.16, .42), (.16, .36), (.08, .36)], "gun", 28, (0, 0, z + 1.72), (0, -1, 0)); cyl((0, -.075, z + 1.72), (0, -.09, z + 1.72), .37, 24, m="white"); [box((.28 * math.sin(t), -.095, z + 1.72 + .28 * math.cos(t)), (.03, .01, .10), 0, (0, t, 0), m="red" if t > 1.4 else "rubber") for t in np.linspace(-2.2, 2.2, 9)]
    P_("Coolant")
    G = (0, -.105, z + 1.72); poly([(-.035, G[2] - .10), (.035, G[2] - .10), (.012, G[2] + .27), (-.012, G[2] + .27)], -.115, -.10, 0, m="orange"); cyl((0, -.09, G[2]), (0, -.135, G[2]), .05, 10, m="steel"); P_("Coolant_Needle", G, "Coolant")
    mv("Work", "Coolant_Needle", rot=[(0, (0, 0, 0)), (.7, (0, 62, 0)), (.95, (0, 54, 0)), (1.6, (0, 58, 0)), (2.1, (0, 51, 0)), (2.8, (0, 60, 0)), (3.4, (0, 6, 0)), (4, (0, 0, 0))]); mv("Idle", "Coolant_Needle", rot=[(0, (0, 0, 0)), (.6, (0, 3, 0)), (1.3, (0, -2, 0)), (2.4, (0, 4, 0)), (4, (0, 0, 0))])
def GasTall():
    """가스통 하나: 가늘고 길다. 주황 어깨, 쇠 보호망 속 꼭지."""
    lathe([(0, .50), (.05, .58), (.30, .58), (.34, .54), (3.7, .54)], "paint", 24); lathe([(3.68, .545), (3.95, .52), (4.2, .40), (4.34, .24), (4.42, .20)], "orange", 24); [lathe([(h, .53), (h, .575), (h + .10, .575), (h + .10, .53)], "rubber", 24) for h in (1.0, 2.9)]; lathe([(4.36, .20), (4.36, .30), (4.48, .30), (4.48, .20)], "gun", 20)
    cyl((0, 0, 4.4), (0, 0, 4.95), .12, 12, m="gold"); cyl((0, 0, 4.68), (.34, 0, 4.68), .08, 10, m="gold"); lathe([(4.95, .1), (4.97, .20), (5.06, .20), (5.08, .1)], "red", 8); [tube([(.29 * math.cos(t), .29 * math.sin(t), 4.44), (.42 * math.cos(t), .42 * math.sin(t), 4.62), (.42 * math.cos(t), .42 * math.sin(t), 5.12), (.3 * math.cos(t), .3 * math.sin(t), 5.28)], .04, "steel", 8) for t in np.arange(4) * pi / 2 + pi / 4]; lathe([(5.24, .22), (5.24, .36), (5.32, .36), (5.32, .22)], "steel", 20, loop=True)
    box((.54, 0, 2.0), (.03, .30, .7), .01, m="hazard"); P_("GasTall")
def GasRound():
    """가스통 둘: 낮고 둥글다. 흰 몸통에 푸른 띠, 손잡이 달린 목 둘레."""
    lathe([(0, .82), (0, .92), (.34, .92), (.34, .82)], "dark", 28, loop=True); lathe([(.16, .55), (.30, .90), (.62, 1.16), (1.05, 1.26), (1.55, 1.26), (1.98, 1.16), (2.30, .90), (2.46, .50), (2.50, .3)], "white", 32); lathe([(1.12, 1.25), (1.12, 1.285), (1.50, 1.285), (1.50, 1.25)], "blue", 32); lathe([(1.285, 1.28), (1.27, 1.31), (1.35, 1.31), (1.335, 1.28)], "steel", 32)
    C = lathe([(2.25, .70), (2.25, .78), (3.10, .78), (3.10, .70)], "blue", 28, loop=True); cut(C, [box((0, s * .75, 2.85), (.8, .5, .24), .05) for s in (-1, 1)] + [box((.8, 0, 2.72), (.5, .72, .9), .05)]); cyl((0, 0, 2.45), (0, 0, 2.95), .15, 12, m="gold"); cyl((0, 0, 2.70), (.42, 0, 2.70), .10, 10, m="gold"); lathe([(2.95, .12), (2.97, .30), (3.06, .30), (3.08, .12)], "red", 10); P_("GasRound")
def crystal(c, r, h, m, tip=.45, n=6, base=.12, ph=0):
    """육각 결정 기둥: 끝이 뾰족하다. c = 아래 끝."""
    f = lambda k, z: [Vector(c) + Vector((r * k * math.cos(t + ph), r * k * math.sin(t + ph), z)) for t in np.arange(n) * 2 * pi / n]
    return loft([f(.3, 0), f(1.0, base * h), f(.92, h * (1 - tip)), f(.06, h)], m)
def CrystalCharger():
    """결정 충전기: 휘어 오른 세 팔 사이에 푸른 결정이 떠서 돈다."""
    lathe([(0, 1.45), (.08, 1.55), (.42, 1.55), (.60, 1.25), (.72, .95), (.72, .62), (.62, .60)], "shell", 32); lathe([(.60, .60), (.66, .60)], "EmitCoil", 28); [lathe([(.62, r), (.62, r + .07), (.76, r + .07), (.76, r)], "gun", 28, loop=True) for r in (.22, .46)]; bolts(9, 1.36, (0, 0, .52), Z, .06, .3)
    for k in range(3):
        with grp(rz=2 * pi * k / 3 + pi / 3):
            poly([(1.10, .35), (1.62, .35), (1.86, 1.2), (1.82, 2.2), (1.45, 3.05), (.92, 3.45), (.80, 3.30), (1.18, 2.85), (1.42, 2.1), (1.42, 1.25)], -.17, .17, .04, m="paint"); poly([(1.86, 1.05), (1.96, 1.2), (1.92, 2.25), (1.62, 2.95), (1.50, 2.95), (1.80, 2.2)], -.10, .10, .02, m="dark"); poly([(1.40, 1.35), (1.36, 1.35), (1.36, 2.05), (1.40, 2.05)], -.08, .08, 0, m="EmitCoil")
            with grp(.86, 0, 3.37, ry=-2.25): lathe([(-.10, .15), (-.06, .20), (.10, .20), (.14, .15)], "gun", 14); cyl((0, 0, .1), (0, 0, .30), .09, 10, .02, m="cop")
            box((1.52, 0, .28), (.30, .56, .5), .05, m="gun")
    box((-1.54, 0, .25), (.12, .5, .24), .02, m="dark"); [box((-1.61, -.15 + k * .1, .25), (.02, .06, .14), 0, m="EmitCoil") for k in range(4)]
    P_("CrystalCharger"); f = lambda r, z, ph=0: [(r * math.cos(t + ph), r * math.sin(t + ph), z) for t in np.arange(6) * pi / 3]
    loft([f(.04, 1.0), f(.52, 1.75), f(.58, 2.1), f(.40, 2.75), f(.03, 3.35)], "crys"); [loft([[(x * .60 + a, y * .6 + b, z) for x, y, z in f(r, h)] for r, h in q], "crysd") for a, b, q in ((.42, .18, ((.03, 1.35), (.28, 1.72), (.26, 2.1), (.02, 2.45))), (-.36, .30, ((.03, 1.6), (.26, 1.9), (.24, 2.3), (.02, 2.65))), (-.10, -.46, ((.03, 1.45), (.26, 1.85), (.22, 2.1), (.02, 2.35))))]
    [loft([[(.585 * math.cos(t) * k + e * -math.sin(t), .585 * math.sin(t) * k + e * math.cos(t), z) for e in (-.014, .014)] + [((.585 * k - .06) * math.cos(t), (.585 * k - .06) * math.sin(t), z)] for z, k in ((1.80, .92), (2.1, 1.01), (2.70, .74))], "EmitCoil") for t in np.arange(6) * pi / 3]; P_("CrystalCharger_Crystal", (0, 0, 2.1), "CrystalCharger")
    [mv(c, "CrystalCharger_Crystal", rot=[(0, (0, 0, 0)), (4, (0, 0, 360 * n))], pos=[(t, (0, 0, h * math.sin(t * pi / 2))) for t in np.arange(0, 4.01, .25)], ease="linear") for c, n, h in (("Idle", 1, .012), ("Work", 5, .007))]
def ShieldCore():
    """보호막 발생 심: 꽃잎처럼 벌어진 여섯 방출판, 가운데에서 두 겹 고리가 엇갈려 돈다."""
    hx = lambda r, z: [(r * math.cos(t), r * math.sin(t), z) for t in np.arange(12) * pi / 6 + pi / 12]
    loft([hx(1.5, 0), hx(1.6, .08), hx(1.6, .40), hx(1.3, .58), hx(1.0, .62)], "gun", .02); lathe([(.60, .92), (.60, 1.0), (.68, 1.0), (.68, .92)], "EmitCoil", 32, loop=True); lathe([(.6, .5), (.78, .42), (1.0, .20), (1.15, .16)], "dark", 20); [cyl((1.35 * math.cos(t), 1.35 * math.sin(t), .40), (1.35 * math.cos(t), 1.35 * math.sin(t), .66), .12, 10, .02, m="cop") for t in np.arange(6) * pi / 3 + pi / 6]
    for k in range(6):
        with grp(rz=k * pi / 3):
            S = [(1.20, .45, .34, .16), (1.62, .80, .50, .16), (2.05, 1.55, .66, .14), (2.18, 2.35, .52, .11), (2.05, 2.95, .26, .08)]
            loft([[(x, -w, z), (x + t, -w * .8, z - .04), (x + t, w * .8, z - .04), (x, w, z)] for x, z, w, t in S], "paint", .02); loft([[(x - .05, -w * .62, z + .02), (x + .02, -w * .62, z), (x + .02, w * .62, z), (x - .05, w * .62, z + .02)] for x, z, w, t in S[1:4]], "dark"); [loft([[(x - .07, y * w - .022, z + .03), (x, y * w - .022, z), (x, y * w + .022, z), (x - .07, y * w + .022, z + .03)] for x, z, w, t in S[1:4]], "EmitCoil") for y in (-.32, .32)]
            box((1.40, 0, .56), (.34, .5, .3), .04, m="dark"); cyl((1.42, -.32, .62), (1.42, .32, .62), .10, 10, m="steel")
    ico((0, 0, 1.75), .36, "EmitCoil"); cyl((0, 0, 1.1), (0, 0, 1.75), .10, 10, m="steel"); P_("ShieldCore")
    c = (0, 0, 1.75); lathe([(-.09, .92), (-.09, 1.04), (.09, 1.04), (.09, .92)], "steel", 36, c, X, True); [cyl((0, 0, 1.75 + s * .88), (0, 0, 1.75 + s * 1.16), .12, 10, .02, m="gun") for s in (-1, 1)]; [box((0, s * 1.03, 1.75), (.30, .16, .34), .04, m="orange") for s in (-1, 1)]; P_("ShieldCore_GyroA", c, "ShieldCore")
    lathe([(-.08, .66), (-.08, .77), (.08, .77), (.08, .66)], "alloy", 32, c, Z, True); [cyl((0, s * .72, 1.75), (0, s * .94, 1.75), .07, 8, m="gun") for s in (-1, 1)]; [box((s * .77, 0, 1.75), (.14, .24, .26), .03, m="dark") for s in (-1, 1)]; P_("ShieldCore_GyroB", c, "ShieldCore_GyroA"); spin("ShieldCore_GyroA", Z, 1, 5); spin("ShieldCore_GyroB", Y, 1, 7)
def Nozzle():
    """분사 노즐: 종 모양 나팔이 앞을 보고, 뒤의 갈래 틀에서 까딱이며 방향을 잡는다."""
    z = 1.95; c = (0, 0, z); lz([(0, 1.7, 1.25, .2), (.18, 1.7, 1.25, .2), (.26, 1.55, 1.1, .2)], "gun", .02, (-1.0, 0)); [bo((x, y, .2), Z, .09) for x in (-2.4, .4) for y in (-1.0, 1.0)]
    for s in (-1, 1): poly([(-1.75, .2), (-.25, .2), (-.62, 1.2), (-.66, z + .30), (-.85, z + .48), (-1.15, z + .48), (-1.34, z + .30), (-1.38, 1.2)], *sorted((s * 1.02, s * 1.24)), .04, m="paint"); cyl((-1, s * .8, z), (-1, s * 1.36, z), .20, 16, .02, m="steel"); bolts(5, .32, (-1, s * 1.24, z), (0, s, 0), .05)
    cyl((-2.35, 0, .5), (-1.9, 0, .5), .26, 14, .02, m="dark"); box((-2.2, 0, .3), (.5, .6, .24), .03, m="dark"); P_("Nozzle")
    B = [(-.02, .50), (.12, .42), (.30, .46), (.65, .72), (1.15, 1.02), (1.75, 1.27), (2.4, 1.45)]; lathe(B + [(2.46, 1.50), (2.54, 1.50), (2.56, 1.42)] + [(x, r - .08) for x, r in B[::-1]], "gun", 40, c, X); lathe([(-.02, .30), (-.04, .30)], "EmitCoil", 20, c, X); [lathe([(x, r - .02), (x, r + .06), (x + .10, r + .09), (x + .10, r + .02)], "steel", 40, c, X, True) for x, r in ((.62, .70), (1.12, 1.0), (1.72, 1.26))]
    for k in range(20):
        t = 2 * pi * k / 20; tube([(x, (r + .02) * math.cos(t), z + (r + .02) * math.sin(t)) for x, r in B[1:]], .045, "cop" if k % 5 == 0 else "dark", 5)
    lathe([(-1.55, .30), (-1.50, .62), (-1.36, .78), (-.30, .78), (-.12, .62), (.0, .50)], "shell", 32, c, X); [lathe([(x, .77), (x, .90), (x + .14, .90), (x + .14, .77)], "gun", 32, c, X) for x in (-1.40, -.42)]; bolts(8, .60, (-1.50, 0, z), (-1, 0, 0), .06); lathe([(1.5, .3), (1.6, .34), (1.95, .34), (2.0, .28)], "steel", 16, c, (-1, 0, 0)); box((-.90, 0, z + .80), (.6, .5, .12), .02, m="orange")
    tube([(2.38, 1.56 * math.cos(t), z + 1.56 * math.sin(t)) for t in np.arange(28) * 2 * pi / 28], .11, "steel", 8, True)
    for s in (-1, 1): hose([(-1.75, s * .2, z + .2), (-1.8, s * .55, z + .75), (-1.0, s * .70, z + 1.12), (.2, s * .74, z + 1.05), (1.2, s * .82, z + 1.15), (2.0, s * .85, z + 1.36), (2.36, s * .85, z + 1.33)], .10, "steel", 8, 4)
    P_("Nozzle_Bell", (-1, 0, z), "Nozzle"); mv("Work", "Nozzle_Bell", rot=[(0, (0, 0, 0)), (.6, (0, -7, 0)), (.8, (0, -6, 0)), (1.4, (0, 5, 0)), (1.6, (0, 4.4, 0)), (2.3, (0, -3, 0)), (3.0, (0, 6, 0)), (3.2, (0, 5.5, 0)), (4, (0, 0, 0))]); mv("Idle", "Nozzle_Bell", rot=[(0, (0, 0, 0)), (1.5, (0, .8, 0)), (3.0, (0, -.6, 0)), (4, (0, 0, 0))])

# ==================== parts_mats ====================
def ground():
    """바닥(z=0) 아래로 내려간 부분을 잘라 낸다."""
    for o in list(sk.OBJ):
        if min(v.co.z for v in o.data.vertices) >= 0: continue
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
        if bm.verts: bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary]); bm.to_mesh(o.data)
        else: sk.OBJ.remove(o); bpy.data.objects.remove(o)
        bm.free()
def lump(o, a, f=2.2, sd=0):
    """천·흙처럼 물결지게 민다."""
    for v in o.data.vertices: p = v.co * f; v.co += Vector((math.sin(p.y * 1.3 + p.z + sd), math.sin(p.x * 1.1 + p.z * .7 + sd * 2), .5 * math.sin(p.x + p.y * 1.4 + sd))) * a
    return o
def IngotIron():
    """철괴: 사다리꼴 덩이 셋을 엇갈려 쌓았다. 거친 검은 쇠."""
    def bar(): B = lz([(0, 1.55, .62, .10), (.10, 1.60, .66, .12), (.74, 1.36, .46, .10), (.80, 1.30, .40, .08)], "iron", .03); cut(B, [lz([(.70, .85, .20, .04), (1.0, .95, .28, .04)], "iron")]); [box((x, 0, .71), (.09, .30, .05), .01, m="iron") for x in (-.5, 0, .5)]
    for y, r in ((-.74, .03), (.74, -.04)):
        with grp(0, y, 0, rz=r): bar()
    with grp(.05, .02, .80, rz=.42): bar()
    P_("IngotIron")
def IngotCopper():
    """구리괴: 긴 막대 다섯을 우물 정 자로 쌓아 쇠띠로 묶었다."""
    def bar(): loft([[(x, y * k, .29 + q * k) for y, q in ((-.27, -.27), (.27, -.27), (.30, .20), (.22, .27), (-.22, .27), (-.30, .20))] for x, k in ((-1.7, .72), (-1.55, 1), (-.95, 1), (-.88, .86), (-.78, .86), (-.71, 1), (.71, 1), (.78, .86), (.88, .86), (.95, 1), (1.55, 1), (1.7, .72))], "cop", .015)
    for M in (dict(y=-.82), dict(y=0), dict(y=.82), dict(x=-.83, z=.56, rz=pi / 2), dict(x=.83, z=.56, rz=pi / 2), dict(y=-.35, z=1.12, rz=.12)):
        with grp(**M): bar()
    P_("IngotCopper")
def AlloySheets():
    """합금판 묶음: 얇은 판 여러 장이 조금씩 어긋나 포개지고 검은 띠 둘로 묶였다."""
    R = random.Random(2); [box((0, y, .10), (3.6, .28, .20), .02, m="tan") for y in (-.95, 0, .95)]
    for k in range(9):
        with grp(R.uniform(-.09, .09), R.uniform(-.09, .09), .24 + k * .095, rz=R.uniform(-.025, .025)): slab(cham(-2.05, 2.05, -1.4, 1.4, .12), -.036, .036, "alloy" if k % 3 else "foil", .008)
    with grp(.1, -.05, 1.10, rz=.10): o = loft([[(x, -1.35, z), (x, 1.35, z), (x, 1.35, z + .06), (x, -1.35, z + .06)] for x, z in ((-2.0, -.03), (-.4, -.03), (.6, .0), (1.2, .08), (1.7, .24), (2.0, .42))], "alloy")
    for x in (-1.1, .35): box((x, 0, 1.17), (.20, 3.0, .04), .01, m="dark"); [box((x, s * 1.5, .62), (.20, .04, 1.14), .01, m="dark") for s in (-1, 1)]; box((x, -.5, 1.22), (.30, .34, .10), .02, m="steel")
    P_("AlloySheets")
def Pellets():
    """플라스틱 알갱이 통: 뚜껑 없는 통에 흰 알갱이가 수북하고 삽이 꽂혔다."""
    lathe([(0, 1.12), (.06, 1.18), (1.9, 1.36), (1.92, 1.46), (2.06, 1.46), (2.08, 1.42), (2.08, 1.30), (1.3, 1.22)], "blue", 32); [lathe([(h, 1.17 + h * .095), (h, 1.23 + h * .095), (h + .10, 1.24 + h * .095), (h + .10, 1.18 + h * .095)], "blue", 32) for h in (.5, 1.45)]; box((1.31, 0, 1.0), (.04, .9, .55), .02, (0, .09, 0), m="white")
    lathe([(1.4, 1.24), (1.82, 1.27), (2.0, .9), (2.14, .4), (2.17, .1)], "white", 28); R = random.Random(8); L = []
    for k in range(190): r = 1.20 * math.sqrt(R.random()); t = R.uniform(0, 6.283); L.append(((r * math.cos(t), r * math.sin(t), 1.86 + .33 * (1 - (r / 1.25) ** 1.6) + R.uniform(-.01, .03)), .085, (1, 1, .62)))
    blobs([q for i, q in enumerate(L) if i % 6], "white"); blobs(L[::6], "blue"); [cyl((0, s * 1.40, 1.62), (0, s * 1.54, 1.62), .13, 12, .02, m="dark") for s in (-1, 1)]; hose([(0, -1.5, 1.62), (.5, -1.62, 1.1), (1.0, -1.45, .8), (1.45, -.85, .72), (1.55, 0, .70), (1.45, .85, .72), (1.0, 1.45, .8), (.5, 1.62, 1.1), (0, 1.5, 1.62)], .045, "steel", 7, 4)
    with grp(-.25, .3, 2.05, rx=-.45, ry=-.35): S = lz([(-.5, .20, .10, .05), (.25, .34, .18, .08), (.35, .34, .18, .08)], "dark", .02); cyl((0, 0, .3), (0, 0, 1.35), .085, 10, .02, m="steel"); cyl((0, 0, .85), (0, 0, 1.45), .13, 10, .03, m="orange")
    P_("Pellets")
def GlassDiscs():
    """유리 원판: 홈 파인 받침에 세워 꽂은 원판 다섯."""
    for s in (-1, 1): poly([(-1.7, .1), (1.7, .1), (1.7, .72), (1.45, .82), (-1.45, .82), (-1.7, .72)], *sorted((s * .78, s * .98)), .03, m="paint"); [box((-1.12 + k * .56, s * .80, .74), (.24, .34, .34), .03, m="rubber") for k in range(5)]
    [box((x, 0, .2), (.26, 1.7, .22), .03, m="gun") for x in (-1.5, 1.5)]; [box((x, s * .88, .05), (.4, .36, .10), .02, m="rubber") for x in (-1.5, 1.5) for s in (-1, 1)]
    for k in range(5): x = -1.12 + k * .56; c = (x, 0, 1.62); lathe([(-.055, 1.20), (.055, 1.20)], "Glass", 40, c, X); lathe([(-.075, 1.17), (-.075, 1.25), (.075, 1.25), (.075, 1.17)], "glassy", 40, c, X, True)
    for s in (-1, 1): cyl((s * 1.62, 0, .3), (s * 1.62, 0, 3.05), .09, 10, m="steel")
    cyl((-1.75, 0, 3.05), (1.75, 0, 3.05), .10, 12, .02, m="steel"); cyl((-.6, 0, 3.05), (.6, 0, 3.05), .16, 12, .03, m="rubber"); P_("GlassDiscs")
def FabricRolls():
    """섬유 두루마리: 빛깔이 다른 천 세 필을 쌓았다. 끝에 감긴 결이 보이고 한 자락이 늘어졌다."""
    def roll(y, z, r, m, L, dx=0):
        P = [(-L, .16), (-L - .10, .16), (-L - .10, .22), (-L, .24)]; k = .24
        while k < r - .05: P += [(-L + .05, k + .02), (-L, k + .07)]; k += .075
        P += [(-L, r - .02), (-L + .04, r)]; Q = P + [(-x, q) for x, q in P[::-1]]; lump(lathe(Q[4:-4], m, 32, (dx, y, z), X), .012, 3, y); lathe([(-L - .10, .15), (-L - .10, .22), (L + .10, .22), (L + .10, .15)], "tan", 16, (dx, y, z), X, True)
    roll(-.74, .73, .72, "canvas", 1.75); roll(.74, .73, .72, "blue", 1.65, .08); roll(.02, 1.96, .70, "tan", 1.7, -.06)
    W = [(-.25, 2.665), (-.55, 2.52), (-.78, 2.25), (-1.0, 1.85), (-1.42, 1.35), (-1.52, .9), (-1.55, .45), (-1.62, .22)]
    S = []                                                                                    # 두께는 자락이 휘는 바깥쪽으로 준다(안쪽으로 주면 면이 뒤집혀 검게 구워진다)
    for i, (y, z) in enumerate(W):
        (y0, z0), (y1, z1) = W[max(0, i - 1)], W[min(len(W) - 1, i + 1)]; d = math.hypot(y1 - y0, z1 - z0); ny, nz = (z1 - z0) / d, -(y1 - y0) / d; f = lambda x, k: (x, y + ny * (k + .02 * math.sin(x * 5 + i)), z + nz * (k + .02 * math.sin(x * 5 + i))); H = np.linspace(-1.5, 1.2, 10)
        S.append([f(x, .03) for x in H] + [f(x, .075) for x in H[::-1]])
    loft(S, "tan")
    for x in (-1.05, 1.05): tube([(x, .74 * math.cos(t) + .74, .73 + .74 * math.sin(t)) for t in np.arange(24) * 2 * pi / 24], .035, "dark", 5, True)
    [box((x, s * 1.32, .10), (.3, .3, .2), .03, m="gun") for x in (-1.2, 1.2) for s in (-1, 1)]; P_("FabricRolls")
def Chemicals():
    """화학 약품 병 셋: 손잡이 달린 들것에 모양이 다른 병. 갈색 긴 병, 흰 네모 통, 초록 둥근 병."""
    lz([(0, 2.05, .85, .12), (.12, 2.1, .9, .12)], "gun", .02); [box((0, s * .86, .55), (4.1, .08, .14), .02, m="gun") for s in (-1, 1)]; [box((s * 2.06, 0, .55), (.08, 1.7, .14), .02, m="gun") for s in (-1, 1)]; [box((x, y, .32), (.10, .10, .55), .01, m="gun") for x in (-2.05, -.68, .68, 2.05) for y in (-.85, .85)]
    for s in (-1, 1): box((s * 2.06, 0, 1.7), (.10, .30, 3.2), .02, m="gun")
    cyl((-2.1, 0, 3.3), (2.1, 0, 3.3), .11, 12, m="steel"); cyl((-.7, 0, 3.3), (.7, 0, 3.3), .17, 12, .03, m="rubber")
    a = (-1.36, 0, 0); lathe([(.12, .50), (.16, .56), (1.6, .56), (1.85, .44), (2.02, .22), (2.35, .20)], "orange", 24, a); lathe([(.60, .555), (.60, .57), (1.25, .57), (1.25, .555)], "white", 24, a); lathe([(2.24, .25), (2.26, .28), (2.60, .28), (2.64, .24)], "rubber", 12, a); lathe([(2.06, .20), (2.06, .27), (2.14, .27), (2.14, .20)], "orange", 16, a)
    lz([(.12, .54, .62, .12), (.18, .58, .66, .14), (1.55, .58, .66, .14), (1.90, .30, .36, .10), (1.98, .24, .24, .08)], "white", .04); lathe([(1.95, .26), (2.0, .30), (2.25, .30), (2.28, .26)], "red", 12); hose([(0, .30, 1.85), (0, .50, 2.12), (0, .72, 1.95), (0, .68, 1.45)], .08, "white", 8, 4); box((.585, 0, .9), (.02, .8, .7), .01, m="hazard"); box((0, -.665, .9), (.7, .02, .7), .01, m="hazard")
    b = (1.36, 0, 0); lathe([(.12, .34), (.18, .42), (.42, .56), (.78, .62), (1.14, .56), (1.40, .38), (1.52, .19), (2.15, .17), (2.20, .24), (2.28, .24), (2.30, .18)], "lime", 28, b); cyl((1.36, 0, 2.25), (1.36, 0, 2.50), .15, 12, 0, .19, m="rubber"); lathe([(.14, .40), (.14, .60), (.30, .64), (.30, .48)], "dark", 24, b, loop=True); lathe([(1.70, .175), (1.70, .20), (1.86, .20), (1.86, .175)], "white", 16, b); P_("Chemicals")
def Crystals():
    """정제 결정: 폭신한 칸 상자에 푸른 결정 셋이 비스듬히 누웠다. 뚜껑은 뒤로 젖혔다."""
    B = lz([(0, 1.75, 1.15, .18), (.08, 1.85, 1.25, .18), (.72, 1.85, 1.25, .18)], "shell", .03); cut(B, [box((0, 0, 1.0), (3.4, 2.2, 1.4), .1)]); F = box((0, 0, .50), (3.42, 2.22, .30), .03, m="rubber"); cut(F, [cyl((x, -.85, .70), (x, .85, .70), .36, 6) for x in (-1.1, 0, 1.1)])
    for x, r, h, m, a in ((-1.1, .33, 1.65, "crys", .30), (0, .36, 1.95, "crysd", .42), (1.1, .30, 1.5, "crys", .26)):
        with grp(x, -.80, .66, rx=-pi / 2 + a): crystal((0, 0, 0), r, h, m, .38); crystal((r * .7, -.06, .1), r * .45, h * .55, "crys", .4, 6, .2, .4)
    [box((x, -1.0, .66), (.5, .08, .04), .01, m="EmitCoil") for x in (-1.1, 0, 1.1)]; [box((x, -1.28, .52), (.36, .12, .34), .03, m="steel") for x in (-1.1, 1.1)]; [cyl((x - .3, 1.30, .74), (x + .3, 1.30, .74), .09, 10, m="steel") for x in (-1.1, 1.1)]
    with grp(0, 1.32, .76, rx=.28): L = box((0, .16, 1.18), (3.7, .34, 2.3), .08, m="shell"); cut(L, [box((0, -.02, 1.18), (3.3, .30, 1.9), .05)]); box((0, .10, 1.18), (3.3, .10, 1.9), .02, m="rubber"); box((0, .34, 1.3), (1.6, .05, .5), .02, m="orange")
    [box((s * 1.88, 0, .40), (.10, .7, .16), .02, m="dark") for s in (-1, 1)]; P_("Crystals")
def Scrap():
    """고철 더미: 찌그러진 외판, 부러진 보, 톱니, 관, 용수철이 뒤엉켰다."""
    R = random.Random(11); lump(lathe([(-.1, 2.0), (.12, 1.85), (.45, 1.35), (.75, .75), (.85, .2)], "rubber", 24), .10, 2.2, 5)
    for k in range(46):                                                                       # 잔 쇳조각이 더미를 메운다
        r = 1.95 * math.sqrt(R.random()); a = R.uniform(0, 2 * pi)
        with grp(r * math.cos(a), r * math.sin(a), .10 + .80 * (1 - r / 2.05), R.uniform(-.7, .7), R.uniform(-.7, .7), R.uniform(0, 6)): box((0, 0, 0), (R.uniform(.25, .8), R.uniform(.12, .5), R.uniform(.05, .2)), 0, m=("iron", "rust", "steel", "paint2", "dark")[k % 5])
    def sheet(w, h, m, k):
        n = 5; return loft([[(x, y * h, .22 * k * math.sin(x * 1.7 + k) + e) for e, V in ((0, (-1, 0, 1)), (.07, (1, 0, -1))) for y in V] for x in np.linspace(-w, w, n)], m)
    for M, w, h, m, k in ((dict(x=-.8, y=-.5, z=.85, rx=.5, ry=-.35, rz=.3), 1.3, .8, "paint", 1.2), (dict(x=1.0, y=-.4, z=.75, rx=.55, ry=.5, rz=-.4), 1.1, .7, "shell", -1.4), (dict(x=.1, y=.9, z=.9, rx=-.7, rz=.1), 1.4, .7, "iron", 1), (dict(x=-1.3, y=.6, z=.6, rx=-.4, ry=-.6, rz=1.0), .9, .6, "orange", 1.6)):
        with grp(**M): sheet(w, h, m, k)
    with grp(.2, .1, 1.35, ry=-.62, rz=.5): box((0, 0, 0), (3.2, .10, .5), 0, m="iron"); [box((0, 0, s * .27), (3.2, .5, .08), .01, m="iron") for s in (-1, 1)]
    with grp(-.55, .25, 1.35, rx=1.0, ry=.2, rz=.3): gear((0, 0, -.12), .78, 16, .24, "steel", .22); lathe([(-.2, .2), (-.2, .34), (.2, .34), (.2, .2)], "gun", 16, loop=True)
    with grp(1.05, .35, .95, ry=1.15, rz=-.9): lathe([(-1.3, .17), (-1.3, .26), (1.2, .26), (1.2, .17)], "paint2", 16, loop=True); lathe([(1.1, .20), (1.1, .48), (1.24, .48), (1.24, .20)], "gun", 20, loop=True)
    with grp(.35, -1.0, .62, rx=.2, ry=pi / 2 - .15, rz=.35): tube([(.26 * math.cos(t), .26 * math.sin(t), -.7 + 1.4 * t / (10 * pi)) for t in np.linspace(0, 10 * pi, 60)], .055, "red", 6)
    hose([(-1.7, -.6, .25), (-1.2, -1.2, .30), (-.4, -1.35, .55), (.2, -.9, 1.15), (.9, -.7, 1.2), (1.5, -1.0, .5), (1.9, -.9, .1)], .07, "rubber"); hose([(-.9, .1, 1.3), (-1.2, -.2, 1.9), (-1.0, -.5, 2.05), (-1.3, -.7, 1.75)], .035, "cop", 6)
    with grp(-1.5, -.2, .75, rx=.6, ry=.5): box((0, 0, 0), (.8, .6, .5), .05, m="dark"); lathe([(.25, .2), (.25, .26), (.3, .26), (.3, .2)], "steel", 14)
    for k in range(9):
        with grp(R.uniform(-1.9, 1.9), R.uniform(-1.5, -.9), .12, R.uniform(0, 6), R.uniform(0, 6)): cyl((0, 0, -.13), (0, 0, .1), .05, 6, m="steel"); cyl((0, 0, .1), (0, 0, .18), .10, 6, m="steel")
    ground(); P_("Scrap")
def OreSacks():
    """흙·광석 자루: 입구를 말아 내린 자루에 붉은 돌이 수북하고, 옆에 묶은 흙자루가 기댔다."""
    lump(lathe([(0, .80), (.10, 1.02), (.45, 1.16), (.95, 1.12), (1.45, 1.0), (1.75, .98), (1.95, 1.08), (2.02, 1.02), (1.95, .90), (1.4, .85)], "canvas", 32, (-.55, 0, 0)), .05, 2.6, 1); lump(lathe([(1.66, .98), (1.62, 1.14), (1.78, 1.20), (1.98, 1.16), (2.02, 1.02), (1.88, .98)], "canvas", 32, (-.55, 0, 0), loop=True), .05, 2.6, 1); lump(lathe([(1.40, 1.01), (1.38, 1.06), (1.46, 1.06), (1.44, 1.0)], "orange", 32, (-.55, 0, 0), loop=True), .05, 2.6, 1)
    R = random.Random(6); L = [((-.55 + r * math.cos(t), r * math.sin(t), 1.78 + .55 * (1 - r) + R.uniform(-.06, .08)), R.uniform(.20, .36), (1, .85, .75)) for r, t in [(.82 * math.sqrt(R.random()), R.uniform(0, 6.283)) for _ in range(26)]]; lathe([(1.5, .84), (1.85, .84), (2.15, .4), (2.2, .1)], "dirt", 20, (-.55, 0, 0)); blobs(L[:19], "rock", 1, .20, 1); blobs(L[19:23], "rust", 1, .2, 2); blobs(L[23:], "crysd", 1, .22, 4)
    with grp(1.02, -.35, .0, rx=.10, ry=.16): lump(lathe([(-.1, .55), (.02, .78), (.35, .92), (.8, .86), (1.15, .60), (1.36, .24), (1.46, .20), (1.62, .36), (1.70, .42), (1.66, .1)], "tan", 28), .05, 3.0, 2); [ring((0, 0, h), Z, .25, .05, 16, m="dark") for h in (1.40, 1.47)]
    blobs([((.35 + R.uniform(-.2, 1.2), -1.35 + R.uniform(-.25, .2), .10), R.uniform(.10, .20), (1, .8, .7)) for _ in range(7)], "rock", 1, .2, 9); ground(); P_("OreSacks")

#--SETS--
SETS = dict(parts_mech=[Motor, Gearbox, HydCyl, Pump, Valve, Bearing, Shock, GearSet, Actuator, Fan],
            parts_elec=[Circuit, CpuFrame, DataCore, Cell, Capacitor, CoilPack, Transformer, Sensor, Antenna, Cables, Display],
            parts_struct=[ArmorPlate, Beam, PipeStraight, PipeElbow, PipeTee, Coupling, BoltBox, Rods, GlassPane, Insulation, DoorDrive],
            parts_power=[FusionCore, FuelRods, Coolant, GasTall, GasRound, CrystalCharger, ShieldCore, Nozzle],
            parts_mats=[IngotIron, IngotCopper, AlloySheets, Pellets, GlassDiscs, FabricRolls, Chemicals, Crystals, Scrap, OreSacks])

# ---------- 만들기 ----------
def build(name, only=None):
    """세트의 물건들을 떨어뜨려 놓고 만든다. (부품 목록, 원점, 부모)"""
    MO.clear(); low(True); parts, piv, par = [], {}, {}
    for k, f in enumerate(SETS[name]):
        if only and f.__name__ not in only: continue
        CUR_.clear(); f(); r = CUR_[0][0]; lo = Vector((0, 0, min(v.co.z for v in r.data.vertices))); d = Vector((k % 4 * 13.0, k // 4 * 13.0, 0)); V = []
        for i, (o, p, q) in enumerate(CUR_): o.data.transform(Matrix.Translation(d - lo)); piv[o.name] = p + d - (lo if i else Vector()); par[o.name] = q; parts.append(o); V += [v.co for v in o.data.vertices]
        v = np.array(V); print("G   ", r.name, "크기(cm)", ((v.max(0) - v.min(0)) * 10).round(1), "바닥", round(v[:, 2].min() * 10, 2), "삼각형", sum(len(p.vertices) - 2 for o, *_ in CUR_ for p in o.data.polygons))
    low(False); return parts, piv, par
def quick(main, name, out, size):
    """굽지 않고 재질 색만 칠한다."""
    S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; n = m.name
        if n in sk.PAL: c, r, me = sk.PAL[n][:3]; b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
        elif n in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[n][0]), 1); b.inputs["Emission Strength"].default_value = 5
        elif n == "Glass": b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .55
        else: print("G !! 모르는 재질", n)
def export(name, out, parts, piv, par):
    """finish()는 세트의 부품을 모두 따로 둔다. 움직이는 부품을 자기 물건의 자식으로 묶어 다시 내보낸다."""
    for o in parts:
        if par[o.name]: q = bpy.data.objects[par[o.name]]; o.parent = q; o.matrix_parent_inverse.identity(); o.location = (piv[o.name] - piv[q.name]) * .1
    bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}.blend"); sk.pick(parts); bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
def shots(out, item, views, motion, film):
    names = [o.name for o in bpy.data.objects if o.type == "MESH" and (o.name == item or o.name.startswith(item + "_"))]; preview(out, item, views, res=(800, 700), only=names); s = bpy.context.scene
    if not film or "Work" not in motion or not any(n in motion["Work"]["tracks"] for n in names): return
    s.camera.data.lens *= .85
    for i in range(4): mk.pose(motion, "Work", (.0, .37, 1.45, 3.0)[i]); bpy.context.view_layer.update(); s.render.filepath = f"{out}/{item}_Work_{i}.jpg"; bpy.ops.render.render(write_still=True)
    mk.pose(motion, None, 0); bpy.context.view_layer.update()

A = sys.argv[sys.argv.index("--") + 1:] + [""] * 6; OUT = A[0]; size = int(A[2] or 0); views = (A[3] or "front").split(","); see = [n for n in A[4].split(",") if n]
for name in SETS if A[1] in ("", "all") else A[1].split(","):
    start(); sk.PAL.clear(); sk.PAL.update(PAL0); out = f"{OUT}/{name}"; os.makedirs(out, exist_ok=True); bake = gk._bake
    if not size: gk._bake = quick
    L, piv, par = build(name, see if not size else None); finish(name, L, out, pivots=piv, parent={}, size=size or 64); gk._bake = bake; export(name, out, L, piv, par)
    motion = {c: dict(length=L4, loop=True, tracks=MO[c]) for c in ("Idle", "Work") if c in MO}
    if motion: mk.write(out, name, motion)
    if views == ["none"]: continue
    for f in SETS[name]:
        if not see or f.__name__ in see: shots(out, "Part_" + f.__name__, views, motion, A[5] == "film")
