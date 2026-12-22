"""개척지 구조물(갈래 base). 1 = 1m, 원점 = 바닥 가운데. 배 외피와 같은 두꺼운 장갑판.
사용: gb.sh base_structures_build.py 출력폴더 크기 [이름…]   이름: outpost_kit light_mast comm_dish solar_array water_condenser storage_crate_large landing_pad
이어 붙이기(outpost_kit): 바깥 = -Y. 벽의 왼끝(-X)은 홈, 오른끝(+X)은 혀라서 +X 쪽으로 이어 가면 맞물린다.
  벽 중심선 = 격자선. Wall_4m·Window_4m·Gate 폭 4, Wall_Half 폭 2, Wall_Corner는 꺾이는 점이 원점이고 -X로 2m, +Y로 2m.
  Gate_L·Gate_R은 Gate와 같은 원점을 쓴다(같은 자리에 놓으면 닫힌 문). L은 -X, R은 +X로 1.3m 밀면 열린다.
  Floor_4m·Roof_4m 4×4. 바닥 두께 .25. Pillar 높이 3. Stairs는 +X로 오르며 0에서 3.25(기둥 위 바닥의 윗면)까지."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *; from mathutils import Quaternion
A = sys.argv[sys.argv.index("--") + 1:]; ROOT = A[0]; SIZE = int(A[1]) if len(A) > 1 else 1024; ONLY = A[2:]
sk.PAL.update(cell=((20, 30, 52), .3, .25, 0, .25), water=((38, 96, 120), .12, 0, 0, .15), white=((150, 150, 138), .6, 0, 1, 1))
X, Y, Z, pi = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), math.pi
rz = lambda d: Matrix.Rotation(math.radians(d), 4, "Z")
ry = lambda d: Matrix.Rotation(math.radians(d), 4, "Y")
mv = lambda *p: Matrix.Translation(p)
XY = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))               # 위(Z)로 쌓은 loft를 +X로 눕힌다

# ---------- 보조 도구 ----------
def xf(n0, M):
    """n0번째 뒤로 만든 조각을 옮긴다."""
    for o in sk.OBJ[n0:]: o.data.transform(M)
def ccw(p): return list(p) if sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) > 0 else list(p)[::-1]
def inset(p, d):
    out = []
    for i in range(len(p)):
        a, b, c = (Vector(p[(i + k) % len(p)][:2]) for k in (-1, 0, 1)); e, f = (b - a).normalized(), (c - b).normalized(); n, m = Vector((-e.y, e.x)), Vector((-f.y, f.x)); out.append(tuple(b + (n + m) * (d / max(.35, 1 + n.dot(m)))))
    return out
def loft(rings, m, caps=(1, 1), M=None):
    """[(z, [(x, y)…]) …] 고리를 차례로 잇는다. 반시계 방향. 안으로 접어 내려가면 속 빈 통이 된다."""
    bm = bmesh.new(); R = [[bm.verts.new((x, y, z)) for x, y in p] for z, p in rings]; n = len(R[0])
    for a, b in zip(R, R[1:]):
        for i in range(n): j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps[0]: bm.faces.new(R[0][::-1])
    if caps[1]: bm.faces.new(R[-1])
    if M: bm.transform(M)
    return raw(bm, m)
def octa(h, c, w=None): w = w or h; return [(-h + c, -w), (h - c, -w), (h, -w + c), (h, w - c), (h - c, w), (-h + c, w), (-h, w - c), (-h, -w + c)]
def ngon(r, n, ph=0): return [(r * math.cos(ph + 2 * pi * k / n), r * math.sin(ph + 2 * pi * k / n)) for k in range(n)]
class F:
    """면 위에 작업하는 틀. o 원점, u 가로, v 세로, n = u×v 바깥."""
    def __init__(s, o, u, v): s.o = Vector(o); s.u = Vector(u).normalized(); s.v = Vector(v).normalized(); s.n = s.u.cross(s.v).normalized()
    def at(s, a, b, h=0): return s.o + s.u * a + s.v * b + s.n * h
    def pan(s, pts, t, m="paint", c=.03, h=0, back=False):
        """모서리를 깎은 장갑판."""
        p = ccw(pts); c = min(c, t); bm = bmesh.new(); L = [(p, h), (p, h + t - c), (inset(p, c), h + t)] if c and t - c > 1e-4 else [(p, h), (inset(p, c), h + t)]
        R = [[bm.verts.new(s.at(a, b, k)) for a, b in q] for q, k in L]; n = len(p)
        for A_, B_ in zip(R, R[1:]):
            for i in range(n): j = (i + 1) % n; bm.faces.new((A_[i], A_[j], B_[j], B_[i]))
        bm.faces.new(R[-1])
        if back: bm.faces.new(R[0][::-1])
        return raw(bm, m)
    def rect(s, a0, a1, b0, b1, t, m="paint", k=.06, c=.03, h=0, back=False): return s.pan(cham(a0, a1, b0, b1, k) if k else [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], t, m, c, h, back)
    def strip(s, p, q, w, t, m="paint", c=.015, h=0):
        p, q = Vector(p), Vector(q); d = (q - p).normalized(); n = Vector((-d.y, d.x)) * w / 2; return s.pan([tuple(p - n), tuple(q - n), tuple(q + n), tuple(p + n)], t, m, c, h)
    def bolts(s, pts, h=0, r=.028, m="steel"):
        bm = bmesh.new()
        for a, b in pts:
            q = [[bm.verts.new(s.at(a + math.cos(k * pi / 3) * r * f, b + math.sin(k * pi / 3) * r * f, h + d)) for k in range(6)] for f, d in ((1, -.004), (1, r * .45), (.75, r * .7))]
            for A_, B_ in zip(q, q[1:]):
                for i in range(6): j = (i + 1) % 6; bm.faces.new((A_[i], A_[j], B_[j], B_[i]))
            bm.faces.new(q[-1])
        return raw(bm, m)
    def louv(s, a0, a1, b0, b1, n, h=0, t=.05):
        s.rect(a0, a1, b0, b1, .006, "rubber", 0, 0, h); w = .04
        for r in ((a0 - w, a1 + w, b0 - w, b0), (a0 - w, a1 + w, b1, b1 + w), (a0 - w, a0, b0, b1), (a1, a1 + w, b0, b1)): s.rect(*r, t + .012, "gun", 0, .01, h)
        g = (b1 - b0) / n
        for k in range(n): F(s.at(0, b0 + g * (k + .25), h + .004), s.u, s.v * .75 + s.n).rect(a0, a1, 0, g * .8, .012, "dark", 0, 0, 0, True)
    def lamp(s, a0, a1, b0, b1, h=0, m="EmitCoil", t=.035): s.rect(a0 - .025, a1 + .025, b0 - .025, b1 + .025, t, "dark", .012, .012, h); s.rect(a0, a1, b0, b1, .006, m, 0, 0, h + t)
    def grab(s, a, b, w, h=0, vert=False, r=.014):
        d = (0, w / 2) if vert else (w / 2, 0); P = [s.at(a + k * d[0], b + k * d[1], h + z) for k, z in ((-1, 0), (-1, .07), (1, .07), (1, 0))]; [cyl(P[i], P[i + 1], r, 8, m="steel") for i in range(3)]
    def hazard(s, a0, a1, b0, b1, n, h):
        """기운 경고 줄무늬."""
        g = (a1 - a0) / n; s.rect(a0, a1, b0, b1, .006, "rubber", 0, 0, h)
        for k in range(n): x = a0 + g * k; s.pan([(x, b0), (x + g * .5, b0), (x + g * .95, b1), (x + g * .45, b1)], .009, "hazard", 0, h)
def tube(pts, r, m="steel", n=10):
    for p, q in zip(pts, pts[1:]): cyl(p, q, r, n, m=m)
    for p in pts[1:-1]:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r * 1.1, location=p)
        with mt(m): sk._add(bpy.context.object, 0)
def frames(lo, hi, idx=None):
    """loft 고리 두 개 사이 면마다 (틀, 아래 폭 반, 위 폭 반, 높이)."""
    out = []
    for i in idx if idx is not None else range(len(lo[1])):
        j = (i + 1) % len(lo[1]); a, b, c, d = Vector((*lo[1][i], lo[0])), Vector((*lo[1][j], lo[0])), Vector((*hi[1][j], hi[0])), Vector((*hi[1][i], hi[0])); u = (b - a).normalized(); o = (a + b) / 2; v = (c + d) / 2 - o; v -= u * v.dot(u); out.append((F(o, u, v), (b - a).length / 2, (c - d).length / 2, v.length))
    return out
def skin(lo, hi, t=.05, m="paint", gap=.03, idx=None, k=0, c=.025, h=0, bolts=True, back=False):
    """loft의 면마다 사다리꼴 장갑판을 덧댄다."""
    for f, a, b, H in frames(lo, hi, idx):
        p = inset([(-a, 0), (a, 0), (b, H), (-b, H)], gap); w = min(p[1][0] - p[0][0], p[2][0] - p[3][0]); q = p
        if k and w > k * 3:
            q = []; V = [Vector(x) for x in p]
            for i in range(4):
                for j in (i - 1, (i + 1) % 4): q.append(tuple(V[i].lerp(V[j], k / (V[i] - V[j]).length)))
        f.pan(q, t, m, c, h, back)
        if bolts and w > .3: f.bolts(inset(p, .075 + k * .35), h + t, .02)
front = lambda y, z=0: F((0, y, z), X, Z)
rear = lambda y, z=0: F((0, y, z), -X, Z)
top = lambda z: F((0, 0, z), X, Y)

# ---------- 벽 ----------
COL = [(-.64, 0), (-.64, .24), (-.45, 1.42), (-.45, 2.32), (-.6, 2.56), (-.6, 2.84), (-.44, 3), (.27, 3), (.36, 2.9), (.36, 0)]
def collar(x, s):
    """이음 기둥 반쪽. s = -1 왼끝(홈), 1 오른끝(혀). x = 끝면."""
    if s < 0:
        prism([(a, b) for a, b in COL if a < -.2] + [(-.11, 3), (-.11, 0)], x, x + .07, "dark", .01); prism([(.11, 0), (.11, 3), (.27, 3), (.36, 2.9), (.36, 0)], x, x + .07, "dark", .01); prism(COL, x + .068, x + .19, "dark", .02)
    else: prism(COL, x - .19, x, "dark", .02); box((x + .024, 0, 1.45), (.05, .19, 2.8), .012, m="steel")
    c = x - s * .1; f = F((c, -.45, 1.42), X, Z); f.rect(-.055, .055, .05, .85, .03, "gun", .02, .012); f.bolts([(0, .14), (0, .76)], .03, .024)
    g = F((c, -.64, .24), X, (0, .19, 1.18)); g.rect(-.06, .06, .08, 1.1, .035, "gun", .02, .012); g.bolts([(0, .18), (0, 1.0)], .035, .026); F((c, -.6, 2.56), X, Z).bolts([(0, .14)], 0, .035)
def seg(x0, x1, L, R, kind="wall"):
    """벽 한 토막. L, R = 양끝에 이음 기둥을 둘지."""
    a, b = x0 + (.18 if L else 0), x1 - (.18 if R else 0); W = b - a; mid = (a + b) / 2; win = kind == "window"
    if L: collar(x0, -1)
    if R: collar(x1, 1)
    if win:
        prism([(-.22, .2), (.2, .2), (.2, 1.5), (-.22, 1.5)], a, b, "dark", 0); prism([(-.22, 2.2), (.2, 2.2), (.2, 2.6), (-.22, 2.6)], a, b, "dark", 0)
        for s in (-1, 1): box((s * (1.28 + b) / 2, -.01, 1.85), (b - 1.28, .42, .72), 0, m="dark")
    else: prism([(-.22, .2), (.2, .2), (.2, 2.6), (-.22, 2.6)], a, b, "dark", 0)
    prism([(.34, 0), (.34, .2), (.27, .28), (-.46, .28), (-.58, .16), (-.58, 0)], a, b, "gun", .01); prism([(-.46, .27), (-.24, 1.42), (0, 1.42), (0, .27)], a, b, "dark", 0)
    prism([(-.26, 2.46), (-.5, 2.64), (-.5, 2.82), (-.38, 2.94), (.22, 2.94), (.32, 2.86), (.32, 2.62), (.2, 2.5)], a, b, "shell", .012)
    lo, up, inn = F((0, -.46, .28), X, (0, .22, 1.14)), front(-.22, 1.42), F((0, .2, 0), -X, Z); H = 1.161; g = .025
    # 갓: 위에 얹은 판과 앞 이마의 두꺼운 토막
    n = max(1, round(W / 1.25)); w = W / n; cap, br = top(2.94), front(-.5, 2.64)
    for k in range(n):
        p = a + w * k; cap.rect(p + .02, p + w - .02, -.33, .19, .035, "paint", .05, .02)
        if k % 2 == 0: br.rect(p + .1, p + w - .1, .015, .17, .05, "paint", .03, .03); br.bolts([(p + .17, .09), (p + w - .17, .09)], .05, .022)
    if W > 3:
        # 아래 장갑: 큰 판(육각 덧테)과 작은 판이 빗금으로 맞물린다
        lo.pan([(a + g, .04), (.52, .04), (.8, H * .55), (.8, H - .03), (a + g + .1, H - .03), (a + g, H - .13)], .1, "paint", .045); lo.pan([(.60, .04), (b - g, .04), (b - g, H - .13), (b - g - .1, H - .03), (.88, H - .03), (.88, H * .53)], .075, "paint2", .035)
        lo.bolts([(a + .12, .13), (a + .12, H - .19), (.42, .13), (.7, H - .13), (-.55, .13), (-.55, H - .12)], .1); lo.bolts([(.76, .13), (b - .11, .13), (b - .11, H - .2), (.98, H - .13)], .075, .024)
        hx = [(-1.32, H * .5), (-1.08, .25), (.02, .25), (.26, H * .5), (.02, H - .25), (-1.08, H - .25)]
        for i in range(6): lo.strip(hx[i - 1], hx[i], .07, .045, "paint", .02, .098)
        for q in (.3, H - .3): lo.strip((a + .16, q), hx[0], .06, .035, "paint", .018, .098)
        lo.louv(1.1, 1.58, .42, .8, 5, .075, .03)
        if win:
            for s in (-1, 1): up.rect(*sorted((s * 1.36, s * (b - g))), .04, 1.0, .13, "paint", .07, .045); up.bolts([(s * 1.45, .15), (s * (b - .12), .15), (s * 1.45, .9), (s * (b - .12), .9)], .13)
            for z0, z1 in ((.0, .1), (.76, .86)): up.rect(-1.36, 1.36, z0, z1, .17, "gun", 0, .03, 0, True)     # 총안: 두꺼운 테, 위 처마, 유리
            for s in (-1, 1): up.rect(*sorted((s * 1.26, s * 1.36)), .08, .8, .17, "gun", 0, .03); box((s * .43, -.16, 1.87), (.09, .26, .74), .015, m="gun"); box((s * 1.29, .1, 1.85), (.06, .34, .7), .01, m="gun")
            prism([(-.2, 2.22), (-.62, 2.12), (-.64, 2.17), (-.5, 2.42), (-.2, 2.46)], -1.4, 1.4, "paint", .015); box((0, -.02, 1.85), (2.56, .03, .72), 0, m="Glass"); box((0, .1, 1.53), (2.6, .34, .06), .01, m="gun"); box((0, .1, 2.17), (2.6, .34, .06), .01, m="gun")
            up.lamp(1.5, 1.68, .48, .53, .13)
        else:
            for s, m in ((-1, "paint"), (1, "paint2")): e = a if s < 0 else b; up.pan([(e - s * g, .05), (s * .82, .05), (s * .62, .3), (s * .62, 1.0), (e - s * g, 1.0)], .14, m, .05); up.bolts([(e - s * .11, .14), (s * .92, .14), (s * .72, .9), (e - s * .11, .9)], .14); up.rect(*sorted((s * .86, s * 1.5)), .36, .78, .04, m, .08, .02, .138)
            up.louv(-.42, -.02, .3, .82, 6, 0, .04); [tube([(x, -.27, 1.5), (x, -.27, 2.5)], .035, m) for x, m in ((.12, "steel"), (.22, "gun"), (.32, "steel"))]; up.rect(.06, .38, .42, .56, .11, "gun", .02, .02); up.lamp(.1, .3, .47, .51, .11, t=.012); up.rect(-.5, .5, .04, .2, .1, "gun", .04, .03); up.bolts([(-.4, .12), (.4, .12)], .1, .024)
            for s in (-1, 1): prism([(-.2, 1.66), (-.42, 1.8), (-.42, 2.3), (-.56, 2.56), (-.56, 2.74), (-.2, 2.74)], s * .56 - .055, s * .56 + .055, "gun", .012)
    else:
        lo.rect(a + g, b - g, .04, H - .03, .1, "paint", .1, .045); lo.bolts([(p, q) for p in (a + .12, b - .12) for q in (.15, H - .15)], .1)
        lo.strip((a + .2, .28), (b - .2, H - .28), .08, .045, "paint", .02, .098); lo.strip((a + .2, H - .28), (mid - .06, H * .5 + .04), .08, .045, "paint", .02, .098); lo.strip((mid + .06, H * .5 - .04), (b - .2, .28), .08, .045, "paint", .02, .098)
        m1 = a + W * .56; up.pan([(a + g, .05), (m1 - .16, .05), (m1, .3), (m1, 1.0), (a + g, 1.0)], .14, "paint2", .05); up.bolts([(a + .12, .14), (a + .12, .9), (m1 - .1, .9)], .14); up.louv(m1 + .09, b - .09, .34, .9, 6, 0, .04); up.rect(m1 + .03, b - g, .04, .22, .1, "gun", .04, .03)
    # 안쪽: 세로 살과 판, 전선관. 문짝이 y = .39에서 지나가므로 .36을 넘지 않는다
    n = max(1, round(W / 1.2)); w = W / n
    for k in range(n + 1): x = min(max(a + w * k, a + .04), b - .04); inn.rect(-x - .05, -x + .05, .26, 1.48 if win and 0 < k < n else 2.52, .11, "gun", 0, .02)
    for k in range(n):
        p, q = a + w * k + .08, a + w * (k + 1) - .08; inn.rect(-q, -p, .36, 1.34, .06, "paint2", .08, .025); inn.bolts([(-q + .09, .46), (-p - .09, .46), (-q + .09, 1.24), (-p - .09, 1.24)], .06, .02)
        if not win: inn.rect(-q, -p, 1.72, 2.44, .045, "paint" if k % 2 else "gun", .05, .02)
    if not win:
        for z, r in ((1.46, .032), (1.58, .045)): cyl((a, .27, z), (b, .27, z), r, 10, m="steel" if r < .04 else "rubber")
    inn.rect(-mid - .16, -mid + .16, .7, 1.05, .10, "gun", .03, .02, .03); inn.lamp(-mid - .09, -mid + .09, .94, .98, .13, t=.008)
def Wall_4m(): seg(-2, 2, 1, 1)
def Wall_Half(): seg(-1, 1, 1, 1)
def Window_4m(): seg(-2, 2, 1, 1, "window")
def Wall_Corner():
    seg(-2, -.5, 1, 0); n0 = len(sk.OBJ); seg(.5, 2, 0, 1); xf(n0, rz(90))
    P = lambda e: [(-.62, -.62 - e), (.12, -.62 - e), (.62 + e, -.12), (.62 + e, .62), (-.37, .62), (-.62, .37)]
    R = [(0, P(.16)), (.3, P(.16)), (.42, P(.08)), (1.5, P(-.06)), (2.35, P(-.06)), (2.62, P(.12)), (3.0, P(.12)), (3.16, P(-.02))]; loft(R, "dark")
    skin(R[2], R[3], .07, "paint", .04, (0, 1, 2), .07, .035); skin(R[3], R[4], .06, "paint2", .05, (0, 2), .05, .03); skin(R[5], R[6], .05, "shell", .03, (0, 1, 2), .04, .025, bolts=False); skin(R[3], R[4], .06, "paint2", .08, (3, 4, 5), 0, .02); skin(R[2], R[3], .06, "paint2", .08, (3, 4, 5), 0, .02)
    f, w, _, H = frames(R[3], R[4], (1,))[0]; f.rect(-w + .06, w - .06, .05, H - .05, .09, "gun", .06, .03); f.lamp(-.03, .03, .2, H - .2, .09, t=.02)
    f = frames(R[2], R[3], (1,))[0][0]
    for z in (.2, .5):
        for s in (-1, 1): f.strip((s * .2, z), (0, z + .22), .07, .04, "paint", .015, .07)
    top(3.16).pan(inset(P(-.02), .1), .05, "paint", .03); cyl((.12, -.12, 3.2), (.12, -.12, 3.3), .15, 8, .015, m="gun"); cyl((.12, -.12, 3.3), (.12, -.12, 3.36), .09, 12, m="EmitCoil"); cyl((.12, -.12, 3.36), (.12, -.12, 3.41), .14, 8, .015, m="dark")

# ---------- 문 ----------
def Gate():
    PO = [(-.86, 0), (-.86, .34), (-.62, 1.5), (-.62, 2.5), (-.8, 2.86), (-.8, 3.4), (-.62, 3.66), (.2, 3.66), (.36, 3.5), (.36, 0)]
    for s in (-1, 1):
        x = s * 1.665; prism(PO, *sorted((s * 1.4, s * 1.93)), "dark", .02)
        s1 = F((x, -.86, .34), X, (0, .24, 1.16)); s1.rect(-.235, .235, .04, 1.14, .08, "paint", .07, .04); s1.bolts([(p, q) for p in (-.15, .15) for q in (.14, 1.04)], .08)
        for z in (.36, .62):
            for q in (-1, 1): s1.strip((q * .13, z), (0, z + .14), .07, .04, "paint", .015, .078)
        s2 = F((x, -.62, 1.5), X, Z); s2.rect(-.235, .235, .03, .97, .06, "gun", .06, .03); s2.lamp(-.035, .035, .2, .8, .06, t=.03); s2.bolts([(p, q) for p in (-.16, .16) for q in (.13, .88)], .06, .022)
        s3 = F((x, -.8, 2.86), X, Z); s3.rect(-.24, .24, .02, .52, .07, "paint", .06, .04); s3.bolts([(p, q) for p in (-.16, .16) for q in (.11, .43)], .07)
        top(3.66).rect(*sorted((s * 1.42, s * 1.91)), -.58, .16, .04, "paint", .07, .025); jm = F((s * 1.4, 0, 0), -Y * s, Z); y = sorted((-s * .24, s * .5)); jm.rect(*y, .1, 1.3, .035, "paint2", .06, .02); jm.rect(*y, 1.45, 2.6, .035, "gun", .06, .02)
        box((s * 1.72, .47, .035), (.56, .3, .07), .01, m="gun"); F((s * 1.68, .36, 0), -X, Z).rect(-.24, .24, 3.12, 3.44, .03, "paint2", .05, .015)
    prism(COL, 1.92, 2, "dark", .01); box((2.024, 0, 1.45), (.05, .19, 2.8), .012, m="steel")            # 이웃 벽과 맞물리는 혀와 홈
    prism([(a, b) for a, b in COL if a < -.2] + [(-.11, 3), (-.11, 0)], -2, -1.92, "dark", .01); prism([(.11, 0), (.11, 3), (.27, 3), (.36, 2.9), (.36, 0)], -2, -1.92, "dark", .01)
    # 상인방: 앞으로 기운 두꺼운 이마
    prism([(-.5, 2.72), (-.86, 2.92), (-.86, 3.3), (-.6, 3.62), (.18, 3.62), (.36, 3.44), (.36, 2.72)], -1.42, 1.42, "dark", .02); b = F((0, -.86, 2.92), X, Z)
    for s in (-1, 1): b.pan([(s * 1.36, .02), (s * .5, .02), (s * .36, .1), (s * .36, .36), (s * 1.36, .36)], .07, "paint", .035)
    b.rect(-.3, .3, -.03, .4, .12, "gun", .08, .04); b.lamp(-.18, .18, .16, .22, .12, t=.03); b.bolts([(s * x, z) for s in (-1, 1) for x in (.5, 1.24) for z in (.11, .27)], .07)
    sl = F((0, -.86, 3.3), X, (0, .26, .32)); [sl.rect(-1.36 + .92 * k, -1.36 + .92 * k + .88, .03, .39, .05, "shell", .05, .025) for k in range(3)]; t = top(3.62); [t.rect(-1.36 + 1.38 * k, -1.36 + 1.38 * k + 1.34, -.52, .12, .04, "paint", .08, .025) for k in range(2)]
    [box((x, -.4, 2.715), (.5, .07, .02), 0, m="EmitWhite") for x in (-.75, .75)]
    # 문턱과 안쪽 문길
    prism([(-.95, 0), (-.8, .07), (.62, .07), (.72, 0)], -1.41, 1.41, "gun", .006); th = top(.07); [th.rect(-1.3 + .54 * k, -1.3 + .54 * k + .46, -.72, .32, .018, "dark", .05, .01) for k in range(5)]
    prism([(.35, 2.74), (.66, 2.74), (.66, 2.98), (.56, 3.1), (.35, 3.1)], -2, 2, "gun", .015); r = F((0, .66, 2.74), -X, Z); [r.rect(-1.9 + .97 * k, -1.9 + .97 * k + .89, .02, .22, .03, "paint2", .04, .015) for k in range(4)]
def leaf(s):
    """문짝. 가운데 이음은 턱이 져서 서로 물린다."""
    T = .13; f = front(.54, .09); E = 1.46; H = 2.64; e = [(0, 0), (0, .8), (.2, .98), (.2, 1.62), (0, 1.8), (0, H)]       # 왼짝의 오른쪽 옆모습. 오른짝은 이 선에서 8mm 띄운다
    f.pan([(-E, 0)] + e + [(-E, H)] if s < 0 else [(E, 0), (E, H)] + [(x + .008, z) for x, z in e[::-1]], T, "dark", .012, 0, True); g = F(f.at(0, 0, T), X, Z); r = F(f.at(0, 0, 0), -X, Z)
    if s < 0: L = [[(-1.4, .06), (-.08, .06), (-.08, .74), (-.3, .92), (-1.4, .92)], [(-1.4, 1.68), (-.3, 1.68), (-.08, 1.86), (-.08, 2.58), (-1.4, 2.58)], [(-1.4, .99), (-.36, .99), (-.36, 1.61), (-1.4, 1.61)]]
    else: L = [[(1.4, .06), (.08, .06), (.08, .8), (.24, .92), (1.4, .92)], [(1.4, 1.68), (.24, 1.68), (.08, 1.8), (.08, 2.58), (1.4, 2.58)], [(1.4, .99), (.76, .99), (.76, 1.61), (1.4, 1.61)]]
    g.pan(L[0], .07, "paint", .035); g.pan(L[1], .07, "paint", .035); g.pan(L[2], .045, "paint2", .025)
    for z0, z1 in ((.2, .78), (2.44, 1.82)): g.strip((s * 1.28, z0), (s * .42, z1), .09, .035, "paint", .018, .068)
    g.bolts([(s * 1.3, z) for z in (.8, 1.8)] + [(s * .2, z) for z in (.17, 2.46)], .07)
    if s < 0: g.rect(-.3, .16, 1.04, 1.56, .09, "gun", .1, .03); g.lamp(-.2, .02, 1.28, 1.32, .09, t=.015); g.bolts([(p, q) for p in (-.2, .06) for q in (1.13, 1.47)], .09, .02)
    else: g.rect(.26, .70, 1.04, 1.56, .09, "gun", .1, .03); g.grab(.48, 1.3, .3, .09, True, .018)
    g.hazard(*sorted((s * .82, s * 1.36)), 1.24, 1.36, 4, .045)
    for z0, z1, x, m in ((.1, .9, .14, "paint2"), (1.02, 1.6, .4, "gun"), (1.72, 2.54, .14, "paint2")): r.rect(*sorted((-s * 1.4, -s * x)), z0, z1, .05, m, .08, .025)
    r.grab(-s * .62, 1.3, .3, .05, True)
def Gate_L(): leaf(-1)
def Gate_R(): leaf(1)

# ---------- 감시탑 ----------
def Tower():
    K = [(0, octa(1.45, .5)), (.3, octa(1.45, .5)), (.42, octa(1.3, .45)), (1.7, octa(.95, .3)), (2.95, octa(.88, .28)), (3.35, octa(1.42, .55)), (3.6, octa(1.42, .55))]; loft(K, "dark"); no4 = (0, 1, 2, 3, 5, 6, 7)
    skin(K[0], K[1], .05, "gun", .04, None, 0, .02, bolts=False); skin(K[2], K[3], .08, "paint", .05, (0, 2, 6), .1, .04); skin(K[2], K[3], .05, "paint2", .06, (1, 3, 5, 7), .05, .03); skin(K[3], K[4], .06, "paint2", .05, (2, 6), .08, .03); skin(K[2], K[3], .05, "paint2", .07, (4,), .1, .03); skin(K[3], K[4], .04, "gun", .07, (4,), .08, .025); skin(K[4], K[5], .05, "paint", .035, no4, 0, .03); skin(K[5], K[6], .04, "gun", .03, no4, 0, .02, bolts=False)
    for a in (45, 135, 225, 315):                                                # 네 귀의 버팀벽
        n0 = len(sk.OBJ); poly([(1.0, 0), (2.05, 0), (2.05, .34), (1.52, 1.5), (1.34, 2.5), (1.5, 3.05), (1.2, 3.1), (.95, 2.9), (.95, .2)], -.14, .14, .02, m="gun"); g = F((2.05, 0, .34), Y, (-.53, 0, 1.16)); g.rect(-.19, .19, .03, 1.22, .07, "paint", .05, .035); g.bolts([(0, .15), (0, 1.1)], .07, .03); g = F((1.52, 0, 1.5), Y, (-.18, 0, 1.0)); g.rect(-.17, .17, .05, .96, .06, "paint2", .05, .03); g.bolts([(0, .15), (0, .86)], .06, .026); box((1.85, 0, .07), (.62, .56, .14), .02, m="dark"); xf(n0, rz(a))
    f = frames(K[2], K[3], (0,))[0][0]; f.rect(-.42, .42, .2, 1.05, .05, "paint", .12, .025, .08); f.louv(-.28, .28, .38, .86, 6, .13, .03); f = frames(K[3], K[4], (0,))[0][0]
    for s in (-1, 1): f.rect(*sorted((s * .2, s * .52)), .06, 1.18, .08, "paint2", .06, .03)
    [tube([f.at(x, .0, .05), f.at(x, 1.25, .05)], .04, m) for x, m in ((-.1, "steel"), (0, "gun"), (.1, "steel"))]; f.rect(-.17, .17, .5, .72, .13, "gun", .03, .03); f.lamp(-.1, .1, .59, .63, .13, t=.015)
    # 망루: 밖으로 기운 두꺼운 난간벽, 귀기둥, 겹지붕
    lo, hi = (3.6, octa(1.36, .55)), (4.6, octa(1.56, .62)); top(3.6).pan(octa(1.3, .52), .03, "gun", .015)
    for i, (f, a, b, H) in enumerate(frames(lo, hi)):
        if i == 4: continue
        q0 = [(-a, 0), (a, 0), (b, H), (-b, H)]; f.pan(q0, .04, "dark", .01, 0, True); q = inset(q0, .045); f.pan(q, .09, "paint" if i % 2 == 0 else "paint2", .04, .035); f.bolts(inset(q, .09), .125, .024); f.pan([(-b - .03, H - .06), (b + .03, H - .06), (b + .03, H + .07), (-b - .03, H + .07)], .2, "gun", .03, -.04, True)
        if i in (0, 2, 6): f.rect(-.44, .44, .3, .74, .04, "paint", .12, .02, .12); f.strip((-.3, .52), (.3, .52), .06, .03, "gun", .012, .155)
    ro = [(5.28, octa(1.45, .55)), (5.34, octa(1.86, .72)), (5.5, octa(1.86, .72)), (5.72, octa(1.2, .45)), (5.78, octa(1.1, .4))]; loft(ro, "dark"); skin(ro[1], ro[2], .04, "gun", .025, None, 0, .02, bolts=False); skin(ro[2], ro[3], .05, "paint", .03, None, 0, .025); top(5.78).pan(octa(1.02, .37), .04, "paint2", .025)
    for sx in (-1, 1):
        for sy in (-1, 1): n0 = len(sk.OBJ); box((0, 0, 0), (.17, .3, .95), .03, m="gun"); box((.09, 0, 0), (.05, .2, .7), .02, m="paint2"); xf(n0, mv(sx * 1.2, sy * 1.2, 4.92) @ rz(math.degrees(math.atan2(sy, sx))))
    un = F((0, 0, 5.28), X, -Y); [un.lamp(x - .3, x + .3, -.05, .05, 0, "EmitWhite") for x in (-.6, .6)]
    cyl((0, 0, 5.76), (0, 0, 5.88), .3, 8, .02, m="gun"); box((.0, 0, 5.94), (.34, .2, .14), .03, m="shell"); front(-.1, 5.94).lamp(-.1, .1, -.02, .02, 0, t=.02); cyl((.62, .5, 5.7), (.62, .5, 6.45), .014, 6, m="steel"); cyl((.62, .5, 5.7), (.62, .5, 5.9), .04, 8, m="dark"); cyl((.48, .6, 5.7), (.48, .6, 6.2), .011, 6, m="steel")
    # 탐조등(앞 난간 위)과 조작대
    cyl((.0, -1.5, 4.6), (0, -1.5, 4.74), .06, 10, m="dark"); n0 = len(sk.OBJ); loft([(-.13, octa(.12, .04)), (.05, octa(.17, .06)), (.15, octa(.17, .06))], "gun"); top(.15).pan(octa(.13, .045), .01, "EmitWhite", 0); xf(n0, mv(0, -1.5, 4.86) @ Matrix.Rotation(math.radians(97), 4, "X")); [box((s * .2, -1.5, 4.8), (.03, .08, .24), .008, m="dark") for s in (-1, 1)]
    box((0, -1.02, 3.95), (.9, .3, .66), .03, m="gun"); k = F((0, -.86, 4.3), -X, (0, -.8, .35)); k.rect(-.42, .42, -.05, .32, .05, "dark", .04, .02); k.lamp(-.3, .1, .06, .2, .05, t=.01)
    # 뒤쪽 사다리
    for s in (-1, 1): tube([(s * .27, 1.7, 0), (s * .27, 1.7, 4.72), (s * .27, 1.42, 4.72), (s * .27, 1.36, 3.62)], .032, "steel", 10)
    for k in range(12): cyl((-.27, 1.7, .3 + .29 * k), (.27, 1.7, .3 + .29 * k), .02, 8, m="steel")
    for z, y in ((.36, 1.4), (1.7, .94), (2.8, .88), (3.45, 1.4)):
        for s in (-1, 1): box((s * .27, (y + 1.7) / 2, z), (.06, 1.7 - y + .02, .09), .01, m="dark")
    b = rear(1.41, 3.36); [b.rect(*sorted((s * .4, s * .75)), .02, .22, .06, "hazard", .03, .02) for s in (-1, 1)]

# ---------- 계단, 바닥, 기둥, 지붕 ----------
def Stairs():
    n = 15; rise, run = 3.25 / 16, 4.0 / 15
    for s in (-1, 1):
        poly([(-2, 0), (-1.45, 0), (2, 2.72), (2, 3.25), (1.78, 3.25), (-2, .22)], *sorted((s * .82, s * 1.0)), .015, m="dark")
        f = F((-1.7, s * 1.0, .11), (-s * 3.5, 0, -s * 2.84), (-2.84, 0, 3.5))
        for k in range(3): p = [(.12 + 1.45 * k, -.15), (1.42 + 1.45 * k, -.15), (1.52 + 1.45 * k, .17), (.22 + 1.45 * k, .17)]; f.pan([(-s * a, b) for a, b in p], .055, "paint" if k != 1 else "paint2", .03); f.bolts([(-s * (.26 + 1.45 * k), -.06), (-s * (1.38 + 1.45 * k), .08)], .055, .024)
        for x in (-1.75, -.6, .55, 1.75): z = .15 + (x + 1.8) * .81; box((x, s * .93, z + .5), (.09, .07, 1.05), .012, m="gun")
        tube([(-1.75, s * .93, 1.18), (1.75, s * .93, 4.03)], .038, "steel", 12); tube([(-1.75, s * .93, .72), (1.75, s * .93, 3.56)], .024, "steel", 8)
        box((1.82, s * .8, 1.3), (.26, .26, 2.6), .03, m="gun"); box((1.82, s * .8, .06), (.42, .42, .12), .02, m="dark"); F((1.95, s * .8, 0), Y, Z).rect(-.09, .09, .3, 2.3, .03, "paint2", .03, .015); cyl((1.75, s * .8, .5), (.15, s * .8, 1.35), .05, 10, m="steel"); box((-1.72, s * .91, .05), (.5, .3, .1), .015, m="gun")
    for k in range(n):
        x, z = -2 + run * (k + .5), rise * (k + 1); prism([(-.82, z - .05), (.82, z - .05), (.82, z), (-.82, z)], x - run * .5, x + run * .56, "gun", .008); box((x - run * .44, 0, z + .004), (.035, 1.6, .014), .003, m="hazard" if k in (0, n - 1) else "steel"); t = top(z); [t.rect(x - .05, x + .1, -.75 + .39 * j, -.75 + .39 * j + .33, .008, "dark", 0, .004) for j in range(4)]
    for s in (-1, 1): cyl((1.82, -.8 * s, .5), (1.82, .8 * s, 2.2), .035, 8, m="steel")
    box((1.94, 0, 3.13), (.12, 1.66, .24), .015, m="dark")
def rimmed(z0, z1, w=.16, m="dark"):
    """4m 칸 둘레 테. 이웃과 맞대면 두 배 폭의 보가 된다."""
    for s in (-1, 1): box((0, s * (2 - w / 2), (z0 + z1) / 2), (4, w, z1 - z0), .012, m=m); box((s * (2 - w / 2), 0, (z0 + z1) / 2), (w, 4 - w * 2, z1 - z0), .012, m=m)
def Floor_4m():
    rimmed(0, .25); box((0, 0, .1), (3.7, 3.7, .12), 0, m="dark"); t = top(.16)
    for sx in (-1, 1):
        for sy in (-1, 1):
            t.pan([(sx * a, sy * b) for a, b in ((.54, .24), (1.81, .24), (1.81, 1.81), (.24, 1.81), (.24, .54))], .085, "paint" if sx * sy > 0 else "paint2", .02); t.bolts([(sx * a, sy * b) for a, b in ((1.72, 1.72), (.34, 1.72), (1.72, .34))], .083, .024)
            for k in range(5): t.strip((sx * (.62 + .22 * k), sy * .62), (sx * (.62 + .22 * k), sy * 1.52), .05, .008, "gun", .004, .084)
    for s in (-1, 1):                                                            # 십자 배수로: 쇠살
        for k in range(8): e = sorted((s * (.62 + .15 * k), s * (.71 + .15 * k))); t.rect(-.17, .17, *e, .07, "gun", 0, .008); t.rect(*e, -.17, .17, .07, "gun", 0, .008)
        t.bolts([(s * 1.92, x) for x in (-1.5, -.5, .5, 1.5)] + [(x, s * 1.92) for x in (-1.5, -.5, .5, 1.5)], .09, .026)
    t.pan(octa(.46, .2), .088, "shell", .02); t.pan(octa(.24, .1), .012, "gun", .008, .086); t.bolts([(.36, 0), (-.36, 0), (0, .36), (0, -.36)], .088, .024)
    b = F((0, 0, .04), X, -Y); [b.strip((-1.8, x), (1.8, x), .14, .04, "gun", .015) for x in (-1, 0, 1)]
def Pillar():
    R = [(0, octa(.36, .1)), (.12, octa(.36, .1)), (.3, octa(.22, .07)), (2.5, octa(.22, .07)), (2.84, octa(.4, .12)), (3.0, octa(.4, .12))]; loft(R, "dark")
    for a in range(4):
        n0 = len(sk.OBJ); f = front(-.22, .3); f.rect(-.13, .13, .06, .9, .06, "paint", .04, .035); f.rect(-.13, .13, 1.32, 2.14, .06, "paint", .04, .035); f.rect(-.1, .1, .95, 1.27, .03, "gun", .02, .015); f.bolts([(0, .15), (0, .8), (0, 1.42), (0, 2.04)], .06, .026)
        if a % 2 == 0: f.lamp(-.02, .02, 1.02, 1.2, .03, t=.02)
        xf(n0, rz(90 * a)); n0 = len(sk.OBJ); poly([(.2, 2.2), (.42, 2.62), (.42, 2.84), (.2, 2.84)], -.05, .05, .012, m="gun"); poly([(.2, .1), (.46, .1), (.46, .16), (.24, .5), (.2, .5)], -.045, .045, .012, m="gun"); xf(n0, rz(90 * a + 45))
    skin(R[4], R[5], .025, "gun", .025, None, 0, .015, bolts=False)
def Roof_4m():
    rimmed(0, .3, .18); L, Q = (.26, octa(1.83, .3)), (.56, octa(.95, .3)); loft([(.1, octa(1.83, .3)), L, Q, (.6, octa(.9, .28))], "dark"); skin(L, Q, .06, "paint", .03, (0, 2, 4, 6), .0, .03); skin(L, Q, .05, "paint2", .03, (1, 3, 5, 7), 0, .025)
    for f, a, b, H in frames(L, Q, (0, 2, 4, 6)): [f.strip((s * .45, .1), (s * .3, H - .06), .1, .05, "gun", .02, .055) for s in (-1, 1)]
    loft([(.58, octa(.62, .2)), (.8, octa(.62, .2)), (.88, octa(.5, .16))], "gun"); top(.88).rect(-.4, .4, -.4, .4, .02, "paint", .12, .015)
    for a in range(4): n0 = len(sk.OBJ); front(-.62, .6).louv(-.32, .32, .04, .16, 2, 0, .02); xf(n0, rz(90 * a))
    c = top(.3)
    for s in (-1, 1):
        c.bolts([(s * 1.91, x) for x in (-1.4, -.5, .5, 1.4)] + [(x, s * 1.91) for x in (-1.4, -.5, .5, 1.4)], 0, .028)
        for q in (-1, 1): c.pan([(s * 1.98, q * 1.98), (s * 1.55, q * 1.98), (s * 1.55, q * 1.84), (s * 1.84, q * 1.55), (s * 1.98, q * 1.55)], .04, "paint", .02, 0, True)
    b = F((0, 0, .1), X, -Y)                                                     # 천장: 보와 등
    for x in (-1.0, 1.0): b.strip((x, -1.8), (x, 1.8), .16, .08, "gun", .03); b.strip((-1.8, x), (1.8, x), .1, .05, "gun", .02)
    b.rect(-.85, .85, -.85, .85, .03, "paint2", .12, .02); [b.lamp(x - .05, x + .05, -.6, .6, .03, "EmitWhite", .03) for x in (-.45, .45)]; [b.rect(x - .3, x + .3, -.85, .85, .025, "paint2", .08, .015) for x in (-1.42, 1.42)]

AT = dict(Wall_4m=(0, 0), Wall_Corner=(17, 0), Wall_Half=(11, 0), Gate=(0, 8), Gate_L=(0, 8), Gate_R=(0, 8), Tower=(7, 8), Stairs=(13, 8), Floor_4m=(0, 16), Pillar=(13, 16), Roof_4m=(7, 16), Window_4m=(6, 0))
def outpost_kit(out, name):
    P = []
    for k in AT: globals()[k](); xf(0, mv(*AT[k], 0)); P.append(part(k))
    finish(name, P, out, {k: (*v, 0) for k, v in AT.items()}, {}, dict(Gate_L=(0, 26, 0), Gate_R=(0, 26, 0)), SIZE, 1); by = {o.name: o for o in P}
    def man(p): cyl((0, 0, 0), (0, 0, .85), .16, 10, r2=.2, m="fabric"); cyl((0, 0, .85), (0, 0, 1.5), .22, 10, .05, r2=.27, m="fabric"); ball((0, 0, 1.66), .14, m="fabric"); o = part("man"); o.location = p; return o
    def show(tag, L, views, res=(1600, 900), men=()):
        new = []
        for k, x, y, z, r in L: q = by[k].copy(); bpy.context.collection.objects.link(q); q.location = (x, y, z); q.rotation_euler = (0, 0, math.radians(r)); new.append(q)
        new += [man(p) for p in men]; bpy.context.view_layer.update(); preview(out, name + "_" + tag, views, None, res, [q.name for q in new]); [bpy.data.objects.remove(q) for q in new]
    fort = [("Wall_Corner", 0, 0, 0, -90), ("Wall_4m", 4, 0, 0, 0), ("Gate", 8, 0, 0, 0), ("Gate_L", 7.35, 0, 0, 0), ("Gate_R", 8.65, 0, 0, 0), ("Window_4m", 12, 0, 0, 0), ("Wall_Corner", 16, 0, 0, 0), ("Wall_4m", 16, 4, 0, 90), ("Wall_4m", 16, 8, 0, 90), ("Wall_4m", 0, 4, 0, -90), ("Wall_4m", 0, 8, 0, -90)]
    show("asm", fort, ("front", "rear"), men=[(6.2, -2, 0)]); show("in", [(k, -x, -y, z, r_ + 180) for k, x, y, z, r_ in fort], ("front",)); show("wallin", [("Wall_4m", 0, 0, 0, 180), ("Window_4m", 4, 0, 0, 180)], ("front",))
    show("seam", [("Wall_4m", 0, 0, 0, 0), ("Wall_4m", 4, 0, 0, 0), ("Wall_Corner", 8, 0, 0, 0), ("Wall_Half", 8, 3, 0, 90)], ("front", "rear"))
    show("gate", [(k, 0, 0, 0, 0) for k in ("Gate", "Gate_L", "Gate_R")], ("front",), men=[(.9, -1.6, 0)]); show("gatein", [("Gate", 0, 0, 0, 180), ("Gate_L", 1.3, 0, 0, 180), ("Gate_R", -1.3, 0, 0, 180), ("Wall_4m", 4, 0, 0, 180), ("Wall_4m", -4, 0, 0, 180)], ("front",)); show("towerback", [("Tower", 0, 0, 0, 180)], ("front",), (900, 1100))
    show("tower", [("Tower", 0, 0, 0, 0)], ("front", "rear", "low"), (900, 1100), men=[(2.2, -1, 0)])
    show("house", [("Floor_4m", 0, 0, 0, 0), ("Floor_4m", 4, 0, 0, 0), ("Roof_4m", 4, 0, 3, 0), ("Floor_4m", 0, 0, 3, 0), ("Stairs", -4, 0, 0, 0)] + [("Pillar", a, b, 0, 0) for a in (-1.6, 2, 5.6) for b in (-1.6, 1.6)], ("front", "low"), men=[(3.4, -.6, .25)])
    show("window", [("Window_4m", 0, 0, 0, 0)], ("front", "rear")); show("wall", [("Wall_4m", 0, 0, 0, 0)], ("front", "rear"))

# ---------- 따로 쓰는 장치 ----------
def outrig(r0, r1, z, m="gun", w=.09):
    """접히는 받침다리 하나(+X 쪽)."""
    poly([(r0, z), (r0, z - .16), (r1 - .06, .1), (r1 + .06, .1), (r1 + .06, .2)], -w / 2, w / 2, .012, m=m); cyl((r1, 0, .05), (r1, 0, .26), .045, 10, m="steel"); loft([(0, octa(.19, .06)), (.04, octa(.19, .06)), (.09, octa(.09, .03))], "dark", M=mv(r1, 0, 0)); cyl((r0, 0, z - .3), ((r0 + r1) / 2, 0, (z + .1) / 2 + .02), .032, 10, m="steel")
def light_mast(out, name):
    B = [(.16, octa(.62, .16, .42)), (.26, octa(.66, .18, .46)), (.66, octa(.66, .18, .46)), (.86, octa(.48, .14, .34))]; loft(B, "dark"); skin(B[1], B[2], .05, "paint", .03, None, .05, .03); skin(B[2], B[3], .045, "shell", .025, None, 0, .025)
    f = front(-.51, .26); f.louv(-.38, .0, .1, .3, 4, 0, .02); f.rect(.12, .46, .08, .32, .03, "gun", .03, .015); f.lamp(.18, .4, .24, .27, .03, t=.01); f.grab(.29, .16, .18, .03); r = rear(.51, .26); r.rect(-.4, .4, .08, .32, .03, "paint2", .05, .015); r.grab(0, .2, .3, .03)
    for a in (40, 140, 220, 320): n0 = len(sk.OBJ); outrig(.5, 1.12, .52); xf(n0, rz(a))
    for s in (-1, 1): box((s * .36, 0, .09), (.16, .8, .16), .02, m="gun"); poly([(-.22, .84), (.22, .84), (.13, 1.2), (.02, 1.27), (-.13, 1.2)], *sorted((s * .21, s * .29)), .012, m="gun")
    cyl((0, -.34, 1.1), (0, .34, 1.1), .07, 14, .01, m="steel"); box((.38, 0, .93), (.2, .36, .14), .02, m="gun"); base = part("LightMast")
    def stage(z0, z1, w, m): loft([(z0, octa(w, w * .35)), (z1, octa(w, w * .35))], m); loft([(z1 - .14, octa(w + .025, w * .4)), (z1, octa(w + .025, w * .4))], "gun")
    stage(.98, 2.5, .175, "dark"); skin((1.32, octa(.175, .06)), (2.32, octa(.175, .06)), .03, "paint", .012, (0, 2, 4, 6), 0, .02, bolts=False); stage(2.44, 3.55, .135, "steel"); skin((2.62, octa(.135, .047)), (3.36, octa(.135, .047)), .022, "paint2", .012, (0, 2, 4, 6), 0, .015, bolts=False); stage(3.5, 4.36, .1, "gun")
    front(-.205, 1.4).bolts([(0, .05), (0, .8)], .0, .025); cyl((.36, 0, .96), (.19, 0, 1.75), .05, 12, m="gun"); box((.2, 0, 1.95), (.1, .13, .12), .015, m="dark"); cyl((.24, 0, 1.5), (.2, 0, 1.95), .03, 10, m="steel")
    hose([(-.26, .1, .95), (-.3, .1, 1.5), (-.23, .06, 2.2), (-.27, .02, 2.9), (-.18, .0, 3.5), (-.22, 0, 4.0), (-.1, 0, 4.4)], .022); [box((-.2, .05, z), (.09, .1, .05), .008, m="dark") for z in (2.2, 3.45)]
    box((0, 0, 4.4), (.2, .4, .1), .02, m="dark"); [poly([(-.12, 4.36), (.12, 4.36), (.08, 4.64), (-.08, 4.64)], *sorted((s * .14, s * .21)), .012, m="gun") for s in (-1, 1)]; cyl((0, -.22, 4.55), (0, .22, 4.55), .045, 12, m="steel"); mast = part("Mast")
    # 조명 머리: 장갑 틀에 든 큰 등 네 개(+X)
    box((-.03, 0, 4.62), (.13, 1.5, .14), .03, m="gun"); box((-.05, 0, 4.62), (.2, .26, .3), .03, m="dark")
    for y in (-.66, -.24, .24, .66):
        n0 = len(sk.OBJ); K = [(-.17, octa(.11, .04, .17)), (.0, octa(.19, .06, .27)), (.17, octa(.2, .06, .28))]; loft(K, "dark"); skin(K[1], K[2], .022, "paint", .012, (0, 2, 4, 6), 0, .015, bolts=False); t = top(.17); t.pan(octa(.165, .05, .245), .012, "EmitWhite", 0)
        for v in (-.12, .0, .12): t.rect(-.18, .18, v - .012, v + .012, .04, "gun", 0, .006)
        for e in ((-.2, .2, .25, .29), (-.2, .2, -.29, -.25), (-.2, -.165, -.25, .25), (.165, .2, -.25, .25)): t.rect(*e, .05, "gun", 0, .012)
        xf(n0, mv(0, y, 4.66) @ XY)
    F((-.02, 0, 4.98), -Y, X).rect(-.8, .8, -.14, .2, .035, "shell", .06, .02, -.03, True); head = part("Head")
    finish(name, [base, mast, head], out, dict(Mast=(0, 0, 1.1), Head=(0, 0, 4.55)), dict(Head="Mast"), None, SIZE, 1); preview(out, name, ("front", "rear"), None, (900, 1200))
def comm_dish(out, name):
    B = [(0, octa(.95, .3)), (.16, octa(.95, .3)), (.5, octa(.6, .2)), (1.2, octa(.46, .15)), (1.36, octa(.56, .18))]; loft(B, "dark"); skin(B[0], B[1], .04, "gun", .03, None, 0, .02, bolts=False); skin(B[1], B[2], .05, "paint", .03, None, .04, .03); skin(B[2], B[3], .05, "paint2", .035, (1, 3, 5, 7), 0, .03); skin(B[2], B[3], .06, "paint", .035, (2, 6), .05, .03)
    for a in (45, 135, 225, 315): n0 = len(sk.OBJ); poly([(.5, 0), (1.52, 0), (1.52, .14), (1.2, .42), (.86, .66), (.72, 1.2), (.45, 1.2)], -.09, .09, .015, m="gun"); g = F((1.52, 0, .14), Y, (-.32, 0, .28)); g.rect(-.13, .13, .02, .41, .05, "paint", .03, .025); g.bolts([(0, .1), (0, .33)], .05, .025); box((1.42, 0, .05), (.42, .38, .1), .02, m="dark"); xf(n0, rz(a))
    f = frames(B[2], B[3], (0,))[0][0]; f.rect(-.28, .28, .08, .64, .04, "gun", .05, .02); f.louv(-.16, .16, .16, .36, 3, .04, .02); f.lamp(-.14, .14, .5, .54, .04, t=.015); hose([(-.3, .62, .1), (-.3, .75, .5), (-.25, .56, .9), (-.2, .5, 1.3)], .03); base = part("CommDish")
    loft([(1.36, ngon(.5, 20)), (1.5, ngon(.5, 20)), (1.56, ngon(.44, 20))], "gun"); top(1.5).bolts(ngon(.47, 12), 0, .02)
    for s in (-1, 1): poly([(-.34, 1.52), (.34, 1.52), (.2, 2.3), (.1, 2.52), (-.1, 2.52), (-.22, 2.3)], *sorted((s * .36, s * .5)), .02, m="dark"); f = F((0, s * .5, 1.52), X * -s, Z); f.pan([(-.27, .08), (.27, .08), (.15, .7), (-.15, .7)], .04, "paint", .025); f.bolts([(-.18, .16), (.18, .16)], .04); cyl((0, s * .34, 2.36), (0, s * .57, 2.36), .13, 16, .015, m="steel"); cyl((0, s * .56, 2.36), (0, s * .59, 2.36), .07, 6, .006, m="dark")
    box((-.36, 0, 1.74), (.4, .5, .36), .04, m="gun"); F((-.56, 0, 1.58), -Y, Z).louv(-.17, .17, .06, .26, 4, 0, .02); yaw = part("Yaw")
    # 접시: 장갑 꽃잎 열 장, 앞은 매끈하고 뒤는 살. +X를 보게 만들고 38도 든다
    N = 10; D = lambda r: .24 * r * r; x0 = .42; rs = (.26, .62, 1.02, 1.42)
    for k in range(N):
        t0, t1 = 2 * pi * (k + .014) / N, 2 * pi * (k + .986) / N; bm = bmesh.new()
        V = [[bm.verts.new((x0 + D(r) - d * (.035 + .03 * (i == 3)), r * math.cos(t), r * math.sin(t))) for t in np.linspace(t0, t1, 4)] for d in (0, 1) for i, r in enumerate(rs)]; Fr, Bk = V[:4], V[4:]
        for i in range(3):
            for j in range(3): bm.faces.new((Fr[i][j], Fr[i][j + 1], Fr[i + 1][j + 1], Fr[i + 1][j])); bm.faces.new((Bk[i][j + 1], Bk[i][j], Bk[i + 1][j], Bk[i + 1][j + 1]))
            bm.faces.new((Fr[i][0], Fr[i + 1][0], Bk[i + 1][0], Bk[i][0])); bm.faces.new((Fr[i + 1][3], Fr[i][3], Bk[i][3], Bk[i + 1][3]))
        for j in range(3): bm.faces.new((Fr[3][j], Fr[3][j + 1], Bk[3][j + 1], Bk[3][j])); bm.faces.new((Fr[0][j + 1], Fr[0][j], Bk[0][j], Bk[0][j + 1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "shell" if k % 2 else "paint2")
        n1 = len(sk.OBJ); poly([(-.02, .2), (x0 + D(.3) - .02, .2), (x0 + D(.62) - .03, .62), (x0 + D(1.02) - .03, 1.02), (x0 + D(1.42) - .04, 1.42), (x0 + D(1.42) - .1, 1.42), (x0 + D(1.0) - .16, 1.0), (.18, .5)], -.03, .03, .008, m="gun"); xf(n1, Matrix.Rotation(-2 * pi * k / N, 4, "X"))
        c0, c1 = 2 * pi * (k + .2) / N, 2 * pi * (k + .8) / N; F((x0 + D(1.42) - .1, 0, 0), Y, Z).pan([(r * math.cos(c), r * math.sin(c)) for r, c in ((1.36, c0), (1.5, c0), (1.5, c1), (1.36, c1))], .14, "gun" if k % 2 else "paint", .03, 0, True)
    loft([(-.3, octa(.24, .08)), (.1, octa(.31, .1)), (.42, octa(.31, .1)), (.48, octa(.27, .09))], "dark", M=XY); n1 = len(sk.OBJ); skin((-.3, octa(.24, .08)), (.1, octa(.31, .1)), .04, "paint", .025, (0, 4), 0, .025); xf(n1, XY); loft([(-.72, octa(.2, .06)), (-.3, octa(.27, .08))], "gun", M=XY); F((-.72, 0, 0), -Y, Z).louv(-.12, .12, -.1, .1, 3, 0, .02)
    for a in (pi / 2, pi * 7 / 6, pi * 11 / 6): cyl((x0 + D(.95), .95 * math.cos(a), .95 * math.sin(a)), (1.5, .1 * math.cos(a), .1 * math.sin(a)), .026, 8, m="steel")
    cyl((.44, 0, 0), (.95, 0, 0), .06, 12, .01, .045, m="gun"); cyl((.95, 0, 0), (1.05, 0, 0), .045, 12, .0, .1, m="dark"); cyl((1.05, 0, 0), (1.056, 0, 0), .08, 12, m="EmitCoil"); cyl((1.38, 0, 0), (1.56, 0, 0), .13, 12, .02, .1, m="paint"); cyl((1.32, 0, 0), (1.38, 0, 0), .19, 16, .01, m="gun"); cyl((1.56, 0, 0), (1.72, 0, 0), .03, 8, m="dark")
    xf(0, mv(0, 0, 2.36) @ ry(-38)); dish = part("Dish"); finish(name, [base, yaw, dish], out, dict(Yaw=(0, 0, 1.36), Dish=(0, 0, 2.36)), dict(Dish="Yaw"), None, SIZE, 1); preview(out, name, ("front", "rear"), None, (1000, 1000))
def solar_array(out, name):
    B = [(.1, octa(.5, .14, .62)), (.22, octa(.56, .16, .68)), (.6, octa(.56, .16, .68)), (.8, octa(.4, .12, .5))]; loft(B, "dark"); skin(B[1], B[2], .05, "paint", .03, None, .05, .03); skin(B[2], B[3], .045, "shell", .025, None, 0, .025)
    f = F((.61, 0, .22), Y, Z); f.rect(-.4, .1, .07, .31, .03, "gun", .04, .015); f.lamp(-.32, -.02, .23, .26, .03, t=.01); f.louv(.2, .42, .1, .28, 3, 0, .02); [box((0, s * .5, .06), (1.3, .2, .12), .02, m="gun") for s in (-1, 1)]; top(.12).bolts([(a * .57, b * .5) for a in (-1, 1) for b in (-1, 1)], 0, .035)
    T = mv(0, 0, 1.42) @ ry(32)                                                  # 판 틀: Z = 해를 보는 면, +X = 낮은 변
    for s in (-1, 1): poly([(-.32, .74), (.32, .74), (.12, 1.26), (-.12, 1.3)], *sorted((s * .28, s * .4)), .015, m="gun"); cyl((0, s * .24, 1.21), (0, s * .45, 1.21), .08, 14, .01, m="steel")
    cyl((.3, 0, .78), (.45, 0, 1.0), .05, 12, m="gun"); cyl((.4, 0, .92), (.5, 0, 1.1), .03, 10, m="steel"); base = part("SolarArray"); Lx = 1.05
    def panel(y0, y1):
        box((0, (y0 + y1) / 2, .0), (Lx * 2 - .06, y1 - y0 - .06, .05), 0, m="dark"); t = top(.025)
        for y in (y0 + .045, y1 - .045): t.rect(-Lx, Lx, y - .045, y + .045, .085, "gun", .02, .015, -.05, True)
        for s in (-1, 1): t.rect(*sorted((s * Lx, s * (Lx - .13))), y0, y1, .1, "paint", .03, .02, -.055, True); t.bolts([(s * (Lx - .065), y0 + .12), (s * (Lx - .065), y1 - .12)], .045, .022)
        n = 3 if y1 - y0 > 1 else 2; w = (y1 - y0 - .18) / n; g = (2 * Lx - .28) / 4
        for i in range(4):
            for j in range(n): a = -Lx + .14 + g * i; b = y0 + .09 + w * j; t.pan(cham(a + .012, a + g - .012, b + .012, b + w - .012, .04), .014, "cell", .006); [t.strip((a + .03, b + w * q), (a + g - .03, b + w * q), .008, .002, "steel", 0, .014) for q in (.36, .64)]
        r = F((0, 0, -.025), X, -Y); [r.strip((x, -y0 - .05), (x, -y1 + .05), .1, .05, "gun", .02) for x in (-.62, 0, .62)]
    def hinge(y, z=.045):                                                        # 축이 윗면에 있어야 위로 접힌다
        for x in (-.72, 0, .72): cyl((x - .13, y, z), (x + .13, y, z), .03, 10, m="steel"); box((x, y, z - .04), (.12, .12, .06), .01, m="dark")
    H0, W1 = .5, 1.3; panel(-H0 + .03, H0 - .03); box((0, 0, -.12), (.5, .9, .14), .02, m="dark"); hinge(-H0); hinge(H0); xf(0, T); parts = [base, part("Panel_C")]; piv = dict(Panel_C=(0, 0, 1.42)); par = {}
    for tag_, s in (("L", 1), ("R", -1)):
        for k in (1, 2):
            a = H0 + W1 * (k - 1); panel(*sorted((s * (a + .03), s * (a + W1 - .03)))); nm = f"Panel_{tag_}{k}"
            if k == 1: hinge(s * (a + W1))
            else: F((0, s * (a + W1 - .03), -.03), X * -s, Z).rect(-.16, .16, -.03, .05, .05, "hazard", .02, .015)
            xf(0, T); parts.append(part(nm)); piv[nm] = tuple(T @ Vector((0, s * a, .045))); par[nm] = f"Panel_{tag_}1" if k == 2 else "Panel_C"
        y = s * (a + 1.1); p, q = T @ Vector((.5, y, -.08)), T @ Vector((-.5, y, -.08)); nm = f"Leg_{tag_}"
        for h, d in ((p, .12), (q, -.1)): cyl(h, (h.x + d * .5, y, h.z * .5), .058, 8, .008, m="gun"); cyl(h, (h.x + d, y, .06), .04, 10, m="steel"); loft([(0, octa(.17, .05)), (.05, octa(.17, .05)), (.12, octa(.08, .02))], "dark", M=mv(h.x + d, y, 0))
        cyl((p.x + .08, y, .4), (q.x - .06, y, .75), .026, 8, m="steel"); parts.append(part(nm)); piv[nm] = tuple((p + q) / 2); par[nm] = f"Panel_{tag_}2"
    finish(name, parts, out, piv, par, None, SIZE, 1); preview(out, name, ("front", "rear"), None, (1500, 800)); ax = T.to_3x3() @ X; print("G 접는 축(만든 좌표):", ax.to_tuple(3))
    def fold(O_):
        """다리 90도, 바깥 판 180도, 안쪽 판 90도를 위로."""
        for t_, s in (("L", 1), ("R", -1)):
            for n_, d in ((f"Leg_{t_}", -86), (f"Panel_{t_}2", 180), (f"Panel_{t_}1", 90)): o = O_[n_]; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Quaternion(ax, math.radians(s * d))
    preview(out, name + "_fold", ("front",), fold, (1500, 800))
def water_condenser(out, name):
    B = [(0, octa(.9, .26)), (.14, octa(.9, .26)), (.22, octa(.82, .24)), (.3, octa(.78, .24))]; loft(B, "dark"); skin(B[0], B[1], .035, "gun", .03, None, 0, .02, bolts=False)
    # 아래: 물통(유리 창으로 수위가 보인다). 가운데: 찬 방열판 탑. 위: 큰 흡기 깔때기
    loft([(.3, ngon(.6, 20)), (.36, ngon(.64, 20)), (.46, ngon(.64, 20))], "steel"); loft([(.46, ngon(.6, 24)), (.8, ngon(.6, 24))], "water", (0, 0)); loft([(.8, ngon(.6, 24)), (.92, ngon(.6, 24))], "rubber", (0, 0)); loft([(.92, ngon(.64, 20)), (1.02, ngon(.64, 20)), (1.12, ngon(.56, 20))], "steel"); [loft([(z, ngon(.67, 20)), (z + .07, ngon(.67, 20))], "gun") for z in (.4, .9)]; [box((.62 * math.cos(a), .62 * math.sin(a), .68), (.045, .045, .46), .008, (0, 0, a), m="gun") for a in np.arange(12) * pi / 6 + .26]
    fr = front(-.63, .3); fr.rect(-.3, .3, .06, .78, .07, "gun", .08, .03); fr.rect(-.2, -.06, .18, .5, .006, "EmitCoil", 0, 0, .07); fr.rect(-.2, -.06, .5, .68, .006, "rubber", .0, 0, .07); [fr.rect(-.21, -.16, .2 + .11 * k, .215 + .11 * k, .02, "steel", 0, .004, .07) for k in range(5)]; [fr.rect(*e, .03, "dark", 0, .01, .07) for e in ((-.24, -.2, .15, .71), (-.06, -.02, .15, .71), (-.24, -.02, .14, .18), (-.24, -.02, .68, .72))]
    cyl((.14, -.68, .72), (.14, -.86, .72), .045, 12, .006, m="steel"); cyl((.14, -.84, .74), (.14, -.84, .6), .034, 12, .005, m="steel"); box((.14, -.76, .8), (.16, .035, .035), .008, m="hazard"); cyl((.14, -.76, .74), (.14, -.76, .8), .016, 8, m="dark"); box((0, -.88, .19), (.7, .34, .1), .02, m="gun"); [box((-.27 + .09 * k, -.88, .245), (.035, .28, .02), .003, m="dark") for k in range(7)]
    loft([(1.1, octa(.42, .13)), (1.95, octa(.42, .13))], "dark"); loft([(1.16, octa(.445, .13)), (1.9, octa(.445, .13))], "EmitCoil", (0, 0))
    for k in range(9): z = 1.14 + .092 * k; loft([(z, octa(.6, .19)), (z + .018, octa(.63, .2)), (z + .036, octa(.63, .2)), (z + .054, octa(.6, .19))], "steel" if k % 4 else "gun")
    U = [(1.93, octa(.66, .2)), (2.02, octa(.7, .21)), (2.3, octa(.92, .28)), (2.62, octa(.92, .28)), (2.68, octa(.86, .27)), (2.68, octa(.74, .23)), (2.42, octa(.66, .2))]; loft(U, "dark"); skin(U[1], U[2], .045, "paint2", .03, None, 0, .025); skin(U[2], U[3], .06, "paint", .025, None, .04, .03)
    frames(U[2], U[3], (0,))[0][0].lamp(-.22, .22, .13, .17, .06, t=.015)
    for a in range(4): n0 = len(sk.OBJ); box((.45, 0, 2.64), (.72, .05, .04), .008, m="gun"); xf(n0, rz(90 * a + 45))
    [ring((0, 0, 2.65), Z, r, .014, 24, "steel") for r in (.36, .6)]
    for a in (45, 135, 225, 315):                                                # 네 귀 장갑 기둥
        n0 = len(sk.OBJ); poly([(.72, .2), (1.02, .2), (1.02, .55), (.86, 1.15), (.8, 1.9), (.92, 2.28), (.78, 2.28), (.68, 1.9), (.68, 1.1), (.72, .9)], -.11, .11, .018, m="gun")
        g = F((1.02, 0, .55), Y, (-.16, 0, .6)); g.rect(-.13, .13, .03, .58, .05, "paint", .04, .03); g.bolts([(0, .12), (0, .5)], .05, .025); g = F((1.02, 0, .2), Y, Z); g.rect(-.13, .13, .02, .33, .05, "paint", .04, .03); g = F((.86, 0, 1.15), Y, (-.06, 0, .75)); g.rect(-.12, .12, .04, .72, .045, "paint2", .04, .025); g.bolts([(0, .12), (0, .63)], .045, .022); xf(n0, rz(a))
    hose([(.5, .58, 2.05), (.62, .74, 1.8), (.6, .72, 1.2), (.48, .5, .9)], .04); hose([(-.62, .3, 2.0), (-.8, .28, 1.7), (-.78, .28, 1.2), (-.6, .25, .85)], .035); box((0, .76, .72), (.62, .3, .76), .04, m="paint"); r = rear(.91, .36); r.louv(-.2, .2, .12, .4, 4, 0, .02); r.rect(-.22, .22, .5, .68, .03, "gun", .03, .015); r.lamp(-.12, .12, .58, .61, .03, t=.01); o = part("WaterCondenser")
    for k in range(7):
        n0 = len(sk.OBJ); bm = bmesh.new(); q = [(.13, -.06, .03), (.64, -.17, .07), (.64, .17, -.04), (.13, .06, -.03)]; v = [bm.verts.new(p) for p in q] + [bm.verts.new((a, b, c - .014)) for a, b, c in q]
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)): bm.faces.new([v[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "shell"); xf(n0, mv(0, 0, 2.52) @ rz(360 / 7 * k))
    cyl((0, 0, 2.41), (0, 0, 2.6), .165, 14, .02, .13, m="dark"); fan = part("Fan"); finish(name, [o, fan], out, dict(Fan=(0, 0, 2.52)), None, None, SIZE, 1); preview(out, name, ("front", "rear", "top"), None, (900, 1000))
def storage_crate_large(out, name):
    O = lambda e, c=.2: octa(1.2 + e, c, .68 + e); R = [(.14, O(-.1)), (.3, O(0)), (.92, O(0)), (.92, O(-.1, .16)), (.2, O(-.16, .14))]; loft(R, "dark"); skin(R[0], R[1], .04, "gun", .02, None, 0, .02, bolts=False)
    for s in (-1, 1):
        f = F((0, s * .68, .3), X * -s, Z)
        for a in (-1, 1): f.pan([(a * .98, .04), (a * .3, .04), (a * .2, .14), (a * .2, .5), (a * .98, .5)], .065, "paint", .035); f.strip((a * .45, .3), (a * .8, .3), .16, .02, "paint2", .01, .064)
        f.rect(-.16, .16, .04, .52, .05, "gun", .04, .02); f.bolts([(a * b, c) for a in (-1, 1) for b in (.34, .9) for c in (.12, .42)], .065, .024)
        e = F((s * 1.2, 0, .3), Y * s, Z); e.rect(-.44, .44, .04, .52, .06, "paint2", .08, .03); e.rect(-.24, .24, .18, .42, .02, "rubber", .04, .01, .06); e.grab(0, .33, .34, .07, False, .02); e.bolts([(a * .36, b) for a in (-1, 1) for b in (.12, .44)], .06, .024); box((s * .78, 0, .07), (.26, 1.2, .14), .02, m="gun")
        box((s * .6, .73, .86), (.22, .09, .1), .015, m="dark"); cyl((s * .6 - .17, .76, .925), (s * .6 + .17, .76, .925), .035, 12, m="steel")
    for a, b, r in ((-1, -1, -45), (1, -1, 45), (1, 1, 135), (-1, 1, 225)): n0 = len(sk.OBJ); poly([(-.13, 0), (.13, 0), (.13, .9), (-.13, .9)], -.06, .06, .02, m="gun"); g = front(-.06); g.rect(-.09, .09, .06, .84, .035, "shell", .04, .02); g.bolts([(0, .16), (0, .74)], .035, .028); xf(n0, mv(a * 1.12, b * .6, 0) @ rz(r))
    f = front(-.68, .3); f.lamp(-.09, .09, .14, .18, .05, t=.012); f.rect(-.11, .11, .28, .5, .04, "dark", .03, .015, .05); [top(.2).rect(-1.0 + .41 * k, -1.0 + .41 * k + .36, -.44, .44, .012, "gun", .04, .008) for k in range(5)]; base = part("StorageCrate")
    K = [(1.1, O(-.18, .14)), (.93, O(-.1, .16)), (.93, O(.03)), (1.08, O(.03)), (1.24, O(-.14, .16)), (1.26, O(-.17, .15))]; loft(K, "dark"); skin(K[2], K[3], .035, "gun", .015, None, 0, .02, bolts=False); skin(K[3], K[4], .035, "paint", .02, None, 0, .02, bolts=False); t = top(1.26); f = front(-.71, .93)
    for s in (-1, 1):
        t.rect(*sorted((s * .16, s * .98)), -.44, .44, .05, "paint", .1, .03); t.bolts([(s * a, b * .34) for a in (.26, .88) for b in (-1, 1)], .05, .024); [t.strip((s * .3, -.2 * q), (s * .84, .2 * q), .07, .025, "paint", .012, .048) for q in (-1, 1)]
        x = s * .72; f.rect(x - .1, x + .1, -.2, .13, .05, "gun", .03, .02, .025, True); f.rect(x - .05, x + .05, -.15, .02, .025, "hazard", .015, .01, .075); box((s * .6, .75, .99), (.13, .1, .11), .015, m="dark")
    t.rect(-.13, .13, -.47, .47, .035, "gun", .03, .02); f.rect(-.1, .1, -.06, .13, .05, "dark", .03, .02, .0, True); F((0, 0, 1.1), X, -Y).lamp(-.5, .5, -.03, .03, 0, "EmitWhite", .02); lid = part("Lid")
    finish(name, [base, lid], out, dict(Lid=(0, .76, .925)), None, dict(Lid=(0, 0, 3)), SIZE, 1); preview(out, name, ("front", "rear"), None, (1300, 900))
    def op(O_): O_["Lid"].rotation_euler.x = math.radians(-105)
    preview(out, name + "_open", ("front",), op, (1300, 900))
def landing_pad(out, name):
    G = lambda r: ngon(r / math.cos(pi / 8), 8, pi / 8 - pi * 3 / 4); K = [(0, G(4)), (.06, G(4)), (.26, G(3.62)), (.3, G(3.58))]; loft(K, "dark"); skin(K[1], K[2], .03, "gun", .02, None, 0, .02, bolts=False); t = top(.3)
    def sector(r0, r1, i, h, m, gap=.03, z=0, c=.02): a, b = G(r0), G(r1); j = (i + 1) % 8; q = inset(ccw([a[i], b[i], b[j], a[j]]), gap); t.pan(q, h, m, c, z); return q
    for i in range(8):
        j = (i + 1) % 8; q = sector(3.0, 3.56, i, .05, "paint2"); t.bolts(inset(q, .1), .05, .035); q = sector(1.5, 2.72, i, .05, "paint"); t.bolts(inset(q, .12), .05, .035); sector(2.76, 2.96, i, .02, "rubber", 0)
        a, b = Vector(G(2.86)[i]), Vector(G(2.86)[j]); u = (b - a).normalized(); d = Vector((u.y, -u.x))
        for k in range(14): c = a.lerp(b, (k + .5) / 14); t.strip(c - d * .09, c + d * .09, .08, .045, "gun", .01)          # 배기 홈 쇠살
        sector(1.92, 2.06, i, .003, "white", 0, .05, 0)                          # 흰 팔각 테
        fa, w, _, H = frames(K[1], K[2], (i,))[0]
        for x in (-.95, .95): fa.rect(x - .16, x + .16, .03, H + .02, .09, "gun", .05, .04); fa.lamp(x - .08, x + .08, H * .5 - .03, H * .5 + .03, .09, "EmitCoil", .02)
        c = d * 3.28; g = F((c.x, c.y, .35), (u.x, u.y, 0), Z.cross(Vector((u.x, u.y, 0)))); g.hazard(-.5, .5, -.12, .12, 7, 0) if i % 2 == 0 else g.louv(-.4, .4, -.1, .1, 3, 0, .015)
        v = Vector(G(3.32)[i]); n0 = len(sk.OBJ); loft([(.3, octa(.17, .05)), (.39, octa(.17, .05)), (.44, octa(.11, .03))], "gun"); cyl((0, 0, .44), (0, 0, .47), .07, 12, m="EmitAmber" if i % 2 else "EmitCoil"); cyl((0, 0, .47), (0, 0, .49), .085, 8, .008, m="dark"); xf(n0, mv(v.x, v.y, 0) @ rz(math.degrees(math.atan2(v.y, v.x))))
    t.pan(G(1.42), .05, "paint2", .02); t.pan(G(1.02), .003, "white", 0, .05); t.pan(G(.86), .006, "paint2", 0, .05); t.pan(G(.34), .03, "gun", .02, .05); t.bolts(ngon(.24, 6), .08, .03); t.bolts(G(1.3), .05, .035); t.lamp(-.06, .06, -.06, .06, .078, t=.012)
    for a in range(4): n0 = len(sk.OBJ); q = top(.35); r = 1.5; q.pan([(0, -r - .02), (.26, -r - .28), (.26, -r - .38), (0, -r - .13), (-.26, -r - .38), (-.26, -r - .28)], .003, "hazard", 0); q.rect(-.13, .13, -2.52, -2.26, .015, "rubber", .04, .008); cyl((-.09, -2.39, .38), (.09, -2.39, .38), .022, 8, m="steel"); xf(n0, rz(90 * a))      # 가운데를 가리키는 화살표, 고정 고리
    finish(name, [part("LandingPad")], out, None, None, None, SIZE, 1); preview(out, name, ("front", "top"), None, (1500, 900))

for fn in (outpost_kit, light_mast, comm_dish, solar_array, water_condenser, storage_crate_large, landing_pad):
    if not ONLY or fn.__name__ in ONLY: start(); d = f"{ROOT}/{fn.__name__}"; os.makedirs(d, exist_ok=True); fn(d, fn.__name__)
