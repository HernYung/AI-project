"""개척단 차량 둘째 묶음 5종(갈래 vehicles): hover_bike, hauler, excavator, dropship, crawler_base와 부서진 hauler_wreck, dropship_wreck.
사용: gb.sh vehicles2_build.py 출력뿌리 크기(0 = 굽지 않은 점토, -1 = 구운 것을 두고 동작만 다시) 이름,…|all [보기,…|-] [동작:장수,…|-]
1 = 1m, 앞 = +X, 왼쪽 = +Y, 위 = +Z, 원점 = 땅에 닿는 가운데. 부품은 뼈대 없이 부모-자식 관절이고 HullBody가 첫 부품이다.
똑같은 부품(바퀴, 궤도, 엔진)은 하나만 굽고 나머지는 같은 자리의 텍스처를 나눠 쓴다(twin). 안에 파묻혀 어디서도 안 보이는 면은 cull()이 지운다.
기준점: P_Seat(앉는 면) P_Eye(눈) P_HandL/R(조종간) P_Exit(내려서 서는 땅) P_Wheel_*(바퀴가 땅에 닿는 자리) P_Fx(연기·불꽃). 동작 Drive = 달리기 한 바퀴(json의 wheelRadius, driveSpeed에 맞춰 배속)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robots_build import *
import robots_build as rb
from base_machines_build import _mesh
bt_ = rb.bt; _add0, _cyl0, _lathe0 = sk._add, sk.cyl, rb.lathe; THRIFT = False; LEAN = .0095                        # THRIFT: 큰 차는 작은 모깎기를 굽기(Bevel 노멀)에 맡기고 가는 원통의 각을 줄인다
sk._add = lambda o, bevel=.012, seg=2: _add0(o, 0 if THRIFT and bevel < LEAN else bevel, 1)
def cyl(p, q, r, n=20, b=0, r2=None, m=None):
    R_ = max(r, r2 or 0); return _cyl0(p, q, r, n if not THRIFT or n <= 10 else min(n, 8 if R_ < .035 else 10 if R_ < .07 else 14 if R_ < .16 else 18 if R_ < .30 else 26), 0 if THRIFT and R_ < .25 else b, r2, m)
def lathe(c, ax, prof, m, n=40, b=0):
    R_ = max(p[0] for p in prof); return _lathe0(c, ax, prof, m, min(n, 14 if R_ < .13 else 18 if R_ < .30 else 26 if R_ < .60 else 32) if THRIFT else n, 0 if THRIFT else b)
def bt(p, n, r=.022):
    """볼트 머리: 밑면 없는 육각 뿔대."""
    if not THRIFT: return _bt0(p, n, r)
    p, n = V(p), V(n).normalized(); u = n.orthogonal().normalized(); w = n.cross(u); bm = bmesh.new(); A, B = ([bm.verts.new(p + (u * cos(pi * k / 3) + w * sin(pi * k / 3)) * r * 1.25 * f + n * h) for k in range(6)] for f, h in ((1, -.002), (.8, r * .55))); bm.faces.new(B); [bm.faces.new((A[k], A[(k + 1) % 6], B[(k + 1) % 6], B[k])) for k in range(6)]
    me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("p", me); bpy.context.collection.objects.link(o)
    with sk.mt("steel"): return _add0(o, 0)
_ball0, _hose0, _bt0 = sk.ball, sk.hose, bt_
def ball(c, r, s=(1, 1, 1), m=None):
    if not THRIFT: return _ball0(c, r, s, m)
    if m:
        with sk.mt(m): return ball(c, r, s)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=12, ring_count=7, location=c); o = bpy.context.object; o.scale = s; return _add0(o, 0)
def hose(pts, r=.03, m="rubber"):
    if not THRIFT: return _hose0(pts, r, m)
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 1; c.resolution_u = 4; q = c.splines.new("NURBS"); q.points.add(len(pts) - 1); q.use_endpoint_u = True; q.order_u = 3
    for k, p in enumerate(pts): q.points[k].co = (*p, 1)
    o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.convert(target="MESH")
    with sk.mt(m or sk.CUR): return _add0(bpy.context.object, 0)
import ship_kit as _sk0, base_machines_build as _bm
for _m in (_sk0, gk, _bm, rb):
    for _k, _f in (("cyl", cyl), ("lathe", lathe), ("bt", bt), ("ball", ball), ("hose", hose)):
        if hasattr(_m, _k): setattr(_m, _k, _f)
sk.PAL.update(rock=((92, 78, 64), .92, 0, 0, .5), ore=((86, 108, 122), .38, .35, .3, .3), char=((22, 20, 18), .92, .02, 0, .3), solar=((22, 32, 50), .22, .2, 0, .15))
REAL = getattr(bpy, "app", None) is not None
TW = {}; WRECK = None

# ---------- 모양 보조 ----------
def offset(P, d):
    """볼록 다각형을 안쪽으로 d만큼 줄인다."""
    P = [V((p[0], p[1], 0)) for p in P]; n = len(P); area = sum(P[i].x * P[(i + 1) % n].y - P[(i + 1) % n].x * P[i].y for i in range(n)); s = 1 if area > 0 else -1; out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]; u, w = (b - a).normalized(), (c - b).normalized(); m, k = V((-u.y, u.x, 0)) * s, V((-w.y, w.x, 0)) * s; q = 1 + m.dot(k); out.append(b + (m + k) * (d / max(q, .3)))
    return [(p.x, p.y) for p in out]
def band(c, u, v, line, prof, m, b=.008, cap=False):
    """다각형 테두리 line(u, v 평면)을 따라 도는 띠. prof = [(안쪽으로 들어간 거리, 높이)]. cap이면 띠가 아니라 처음과 끝을 막은 덩어리."""
    c, u, v = V(c), V(u).normalized(), V(v).normalized(); n = u.cross(v); bm = bmesh.new(); R = [[bm.verts.new(c + u * x + v * y + n * h) for x, y in offset(line, d)] for d, h in prof]; k = len(line)
    for j in range(len(R) - (1 if cap else 0)): A, B = R[j], R[(j + 1) % len(R)]; [bm.faces.new((A[i], A[(i + 1) % k], B[(i + 1) % k], B[i])) for i in range(k)]
    if cap: bm.faces.new(R[0]); bm.faces.new(R[-1])
    return _mesh(bm, b, m)
def chop(P, c):
    """꼭짓점마다 모서리를 c만큼 친다."""
    P = [V(p) for p in P]; out = []
    for i, p in enumerate(P):
        for q in (P[i - 1], P[(i + 1) % len(P)]): d = q - p; out.append(p + d * min(.45, c / max(d.length, 1e-6)))
    return out
def pull(P, g):
    """네모의 네 변을 안으로 g만큼 당긴다."""
    P = [V(p) for p in P]; n = len(P); return [p + (P[(i + 1) % n] - p).normalized() * g + (P[i - 1] - p).normalized() * g for i, p in enumerate(P)]
def pan(P, t, m, b=.012, out=Z, bolts=0, inset=.07, lift=0.0):
    """공간의 점들로 만든 판. out 쪽으로 두께 t."""
    P = [V(p) for p in P]; c = sum(P, V((0, 0, 0))) / len(P); n = V((0, 0, 0))
    for p, q in zip(P, P[1:] + P[:1]): n = n + (p - c).cross(q - c)
    n = n.normalized(); n = -n if n.dot(V(out)) < 0 else n; bm = bmesh.new(); A = [bm.verts.new(p + n * lift) for p in P]; B = [bm.verts.new(p + n * (lift + t)) for p in P]; bm.faces.new(A); bm.faces.new(B)
    for k in range(len(A)): j = (k + 1) % len(A); bm.faces.new((A[k], A[j], B[j], B[k]))
    o = _mesh(bm, b, m)
    if bolts: [bt(p + (c - p).normalized() * inset + n * (lift + t), n, bolts) for p in P]
    return o
def bar(p, q, w=.03, h=None, m="dark", side=None, b=.006):
    """각진 막대. w, h는 반폭."""
    p, q = V(p), V(q); h = h or w; d = (q - p).normalized(); s = V(side) if side else (Y if abs(d.y) < .8 else X); s = (s - d * s.dot(d)).normalized(); c = min(w, h) * .3; return taper(p, q, [(0, w, h, c), (1, w, h, c)], m, s, b)
def loop(H): return list(H) + [(-y, z) for y, z in reversed(H)]
class Hull:
    """앞뒤(X)로 이은 속 빈 몸통. secs = [(x, [(y, z)] 아래에서 위로 반쪽)]. 면 (칸 i, 변 k)을 skip으로 뚫는다. floor = 안쪽 바닥 높이."""
    def __init__(s, secs, t=.08, floor=None):
        s.x = [x for x, _ in secs]; s.o = [loop(H) for _, H in secs]; s.i = [offset(L, t) for L in s.o]; s.n = len(s.o[0])
        if floor is not None: s.i = [[(y, max(z, floor)) for y, z in L] for L in s.i]
    def q(s, i, k, u=(0, 1), v=(0, 1), inner=False):
        """면의 일부(u 앞뒤, v 변 방향)의 네 점."""
        L = s.i if inner else s.o; g = lambda j, e: V((s.x[j], *L[j][e % s.n])); a, b, c, d = g(i, k), g(i + 1, k), g(i + 1, k + 1), g(i, k + 1); f = lambda p, r: a.lerp(b, p).lerp(d.lerp(c, p), r); return [f(u[0], v[0]), f(u[1], v[0]), f(u[1], v[1]), f(u[0], v[1])]
    def out(s, i, k): P = s.q(i, k); c = sum(P, V((0, 0, 0))) / 4; L = s.o[i]; z = sum(q[1] for q in L) / s.n; return V((0, c.y, c.z - z))
    def build(s, m="shell", mi="dark", skip=(), lo=0, hi=None):
        hi = len(s.x) - 1 if hi is None else hi; bm = bmesh.new(); A = [[bm.verts.new((x, *p)) for p in L] for x, L in zip(s.x, s.o)]; B = [[bm.verts.new((x, *p)) for p in L] for x, L in zip(s.x, s.i)]; on = lambda i, k: lo <= i < hi and (i, k % s.n) not in skip; mat = []; rim = set(); n = s.n
        def f(*v, m=0, e=0): bm.faces.new(v); rim.add(len(mat)) if e else None; mat.append(m)
        for i in range(lo, hi):
            for k in range(n):
                if not on(i, k): continue
                j = (k + 1) % n; f(A[i][k], A[i + 1][k], A[i + 1][j], A[i][j]); f(B[i][j], B[i + 1][j], B[i + 1][k], B[i][k], m=1)
                if not on(i, k - 1): f(A[i + 1][k], A[i][k], B[i][k], B[i + 1][k], m=1, e=1)
                if not on(i, k + 1): f(A[i][j], A[i + 1][j], B[i + 1][j], B[i][j], m=1, e=1)
                if not on(i - 1, k): f(A[i][k], A[i][j], B[i][j], B[i][k], m=1, e=1)
                if not on(i + 1, k): f(A[i + 1][j], A[i + 1][k], B[i + 1][k], B[i + 1][j], m=1, e=1)
        if REAL: [bm.verts.remove(v) for v in list(bm.verts) if not v.link_faces]
        o = _mesh(bm, 0, m); o.data.materials.append(bpy.data.materials.get(mi) or bpy.data.materials.new(mi)); o.data.polygons.foreach_set("material_index", mat)
        if REAL:                                                                             # 겉은 바깥, 안은 안쪽을 보게 못박는다
            bad = 0
            for p in o.data.polygons:
                if p.index in rim: continue
                i = max(j for j, x in enumerate(s.x[:-1]) if x < p.center.x + 1e-5); L = s.o[i]; w = p.normal.y * p.center.y + p.normal.z * (p.center.z - sum(q[1] for q in L) / n)
                if (w > 0) == bool(mat[p.index]): p.flip(); bad += 1
            if bad: print("G 뒤집힌 면을 바로잡음", bad); o.data.update()
        return o
    def skin(s, i, k, m="shell", t=.03, g=.03, c=.05, u=(0, 1), v=(0, 1), bolts=0, both=True, b=.010, inset=.07, lift=0.0):
        """면 위에 덧댄 장갑판. both면 반대편에도."""
        for kk in ({k % s.n, (s.n - 2 - k) % s.n} if both else {k % s.n}): pan(chop(pull(s.q(i, kk, u, v if kk == k % s.n else (1 - v[1], 1 - v[0])), g), c), t, m, b, s.out(i, kk), bolts, inset, lift)
    def pane(s, i, k, w=.035, m="dark", u=(0, 1), v=(0, 1), both=True, split=0):
        """유리와 그 둘레 틀. split = 가운데 창살 수."""
        for kk in ({k % s.n, (s.n - 2 - k) % s.n} if both else {k % s.n}):
            P = s.q(i, kk, u, v if kk == k % s.n else (1 - v[1], 1 - v[0])); n = s.out(i, kk).normalized(); pan(P, .016, "Glass", 0, n, 0, 0, -.03); [bar(a - n * .015, b - n * .015, w, w * 1.1, m, n) for a, b in zip(P, P[1:] + P[:1])]
            for j in range(split): r = (j + 1) / (split + 1); bar(P[0].lerp(P[1], r), P[3].lerp(P[2], r), w * .7, w, m, n)
def twin(src, name, M, pv, pa=None, up=None):
    """src 부품을 M으로 옮긴 쌍둥이. 텍스처를 나눠 쓴다."""
    c = src.copy(); c.data = src.data.copy(); bpy.context.collection.objects.link(c); c.data.transform(M)
    if M.determinant() < 0: c.data.flip_normals()
    c.name = c.data.name = name; TW[name] = (src.name, M.copy()); pv[name] = M @ V(pv[src.name])
    if up: pa[name] = up
    return c
FLIP = Matrix.Scale(-1, 4, Y)
def at_(x, y, z): return Matrix.Translation((x, y, z))
def cull(o):
    """제 부품의 다른 덩어리 속에 완전히 파묻힌 면을 지운다. 면의 여러 점에서 바깥으로 쏜 선이 하나라도 밖으로 나가거나 다른 겉면에 닿으면 남긴다."""
    if not REAL: return o
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); T = BVHTree.FromBMesh(bm); D = [V((math.cos(a) * r, math.sin(a) * r, z)) for z in (.12, .4, .72, .95) for r in (math.sqrt(1 - z * z),) for a in (2 * pi * (k + z) / 6 for k in range(6))]; dead = []
    for f in bm.faces:
        if f.calc_area() > .25: continue                                                     # 큰 면은 몇 개 안 되니 그냥 둔다
        n = f.normal; q = Z.rotation_difference(n); c = f.calc_center_median(); seen = False
        for p in [c] + [c.lerp(v.co, .92) for v in f.verts]:
            p = p + n * .0006
            for d in D:
                d = q @ d; h = T.ray_cast(p, d, 30)
                if h[0] is None or h[1].dot(d) < 0 and h[3] > .004: seen = True; break
            if seen: break
        if not seen: dead.append(f)
    k = len(bm.faces)
    if dead and len(dead) < k: bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(o.data); o.data.update()
    bm.free(); return o
def piece(name, parts, pv=None, pivot=None, pa=None, up=None):
    """part()로 묶고 가려진 면을 지우고 회전축과 부모를 적는다."""
    if WRECK: WRECK()
    o = cull(part(name)); parts.append(o)
    if pivot is not None: pv[name] = V(pivot)
    if up: pa[name] = up
    return o

# ---------- 되풀이해 쓰는 장치 ----------
def seat(c, w=.50, m="fabric", arm=True):
    """좌석. c = 앉는 면 가운데. 앞 +X."""
    c = V(c); g = lambda x, y, z: c + V((x, y, z)); box(g(0, 0, -.10), (.50, w, .12), .03, m="dark"); box(g(.02, 0, -.035), (.50, w - .06, .07), .03, m=m); [box(g(.02, s * (w / 2 - .03), -.01), (.46, .07, .10), .025, m=m) for s in S1]
    for y in (-.115, .115): taper(g(-.23, y, .02), g(-.36, y, .72), [(0, .10, .05, .02), (.55, .11, .06, .025), (1, .085, .04, .02)], m, Y, .014)
    slab(g(-.33, 0, .30), -Y, Z - X * .19, [(-w / 2 - .01, -.38), (w / 2 + .01, -.38), (w / 2 + .03, .10), (w / 2 - .06, .44), (-w / 2 + .06, .44), (-w / 2 - .03, .10)], .05, "gun", .012); box(g(-.385, 0, .84), (.09, .27, .19), .03, m=m); [cyl(g(-.38, y, .70), g(-.40, y, .80), .012, 8, m="steel") for y in (-.07, .07)]
    for s in S1:
        hose([g(-.36, s * .10, .72), g(-.24, s * .12, .70), g(-.18, s * .13, .35), g(-.10, s * .16, .05)], .016, "hazard" if s < 0 else "dark")
        if arm: box(g(.02, s * (w / 2 + .05), .20), (.40, .07, .06), .016, m="dark"); bar(g(-.20, s * (w / 2 + .05), .16), g(-.26, s * (w / 2 + .02), -.06), .025, .03, "gun")
def screen(c, n, w, h, m="EmitCoil", k=4):
    """작은 화면: 어두운 틀과 빛나는 줄 몇 개. n = 보는 쪽."""
    c, n = V(c), V(n).normalized(); u = Z.cross(n).normalized(); v = n.cross(u); slab(c - n * .02, u, v, rect(w + .05, h + .05, .02), .03, "dark", .006); slab(c + n * .010, u, v, rect(w, h, .01), .004, "rubber", 0); [slab(c + n * .013 + v * h * (.32 - .64 * j / max(1, k - 1)) - u * w * (.10 * (j % 3)), u, v, rect(w * (.70 - .18 * (j % 3)), h * .05, .001), .003, m if j else "EmitWhite", 0) for j in range(k)]
def ladder(p, q, w, n, m="gun", r=.017, rail=.022):
    """사다리: 옆 기둥 둘과 디딤대 n개. 디딤대는 X 방향."""
    p, q = V(p), V(q)
    for e in S1: bar(p + X * e * w / 2, q + X * e * w / 2, rail, rail * 1.6, m, X)
    for k in range(n): c = p.lerp(q, (k + .5) / n); cyl(c - X * w / 2, c + X * w / 2, r, 10, m="steel"); box(c + Z * r, (w * .86, .055, .010), 0, m="rubber")
def tyre(c, R, w, ns=10, nt=16, hub="shell"):
    """공기 없는 바퀴: 두꺼운 고무 테와 엇갈린 무늬, 휘어진 살, 가운데 전동기. 바깥 = +Y."""
    c = V(c); h = w / 2; lathe(c, Y, [(R * .74, -h * .86), (R * .90, -h), (R * .965, -h * .80), (R * .965, h * .80), (R * .90, h), (R * .74, h * .86)], "rubber", 36); lathe(c, Y, [(R * .69, -h * .70), (R * .75, -h * .76), (R * .75, h * .76), (R * .69, h * .70)], "gun", 36); d = lambda a, r, y=0: c + V((r * cos(a), y, r * sin(a)))
    for k in range(ns):
        a = 2 * pi * k / ns; e = .30
        for y0, y1, g in ((-h * .66, -h * .06, 1), (h * .06, h * .66, -1)):
            bm = bmesh.new(); P = [(R * .36, 0), (R * .54, e * .62 * g), (R * .715, e * g)]; q = [[bm.verts.new(d(a + t + s * R * .035 / r, r, y)) for s in (-1, 1) for y in (y0, y1)] for r, t in P]
            for A, B in zip(q, q[1:]): [bm.faces.new((A[i], A[j], B[j], B[i])) for i, j in ((0, 1), (1, 3), (3, 2), (2, 0))]
            bm.faces.new([q[0][i] for i in (0, 1, 3, 2)]); bm.faces.new([q[-1][i] for i in (0, 1, 3, 2)]); _mesh(bm, 0, "dark")
    cyl(c - Y * h * .80, c + Y * h * .72, R * .39, 28, R * .02, m="gun"); lathe(c, Y, [(R * .20, h * .62), (R * .37, h * .62), (R * .33, h * .92), (R * .20, h * 1.00)], hub, 24, .006); cyl(c + Y * h * .7, c + Y * h * 1.02, R * .19, 6, R * .02, m="dark"); [bt(d(2 * pi * j / 8, R * .285, h * .955), Y, R * .024) for j in range(8)]
    for j in range(nt):
        for s in S1: a = 2 * pi * (j + .25 * s) / nt; box(d(a, R * .975, s * h * .47), (R * .075, h * .92, R * .20), .010, (s * .0, -a, s * .22), 1, m="rubber")
def pod_track(name, c, ns, na, r, w, parts, pv, pa, up):
    """궤도 하나를 네 토막(위, 아래, 앞, 뒤)으로. 한 칸씩 갔다 되돌아오면 도는 것처럼 보인다. 돌려주는 값 = (칸 길이, 반 길이)."""
    c = V(c); p = pi * r / na; L = ns * p / 2
    def shoe(q, a):
        """q = 가운데(띠의 중심선), a = 바깥 방향 각(위 = 90도)."""
        n = V((cos(a), 0, sin(a))); t = V((sin(a), 0, -cos(a))); g = lambda x, h: q + t * x + n * h; slab(g(0, .012), t, Y, rect(p * .94, w, .03), .045, "gun", .006, True); [slab(g(e * p * .22, .055), t, Y, rect(.055, w * .94, .012), .06, "dark", .008, True) for e in ((0,) if p < .2 else S1)]; [slab(g(0, -.035) + Y * y, t, n, rect(p * 1.02, .07, .015), .05, "dark", 0, True) for y in (-w * .20, w * .20)]
    for n_, z, a in (("Top", r, pi / 2), ("Low", -r, -pi / 2)): [shoe(c + V((-L + p * (j + .5), 0, z)), a) for j in range(ns)]; piece(f"Track{n_}_{name}", parts, pv, c + V((0, 0, z)), pa, up)
    for n_, s in (("Front", 1), ("Rear", -1)): [shoe(c + V((s * L, 0, 0)) + V((cos(a), 0, sin(a))) * r, a) for a in (pi / 2 - s * pi * (j + .5) / na for j in range(na))]; piece(f"Track{n_}_{name}", parts, pv, c + V((s * L, 0, 0)), pa, up)
    return p, L
def ram2(parts, pv, pa, nm, p, q, r, o1, o2, side=Y, k=.56, rod=.10):
    """피스톤: 몸통(RamA_)은 p에서 o1에, 봉(RamB_)은 q에서 o2에 달린다."""
    p, q, s = V(p), V(q), V(side); cyl(p, p.lerp(q, k), r, 18, .006, m="dark"); cyl(p.lerp(q, k - .05), p.lerp(q, k + .03), r * 1.18, 18, .005, m="gun"); cyl(p - s * r * 1.5, p + s * r * 1.5, r * .8, 14, m="steel"); piece("RamA_" + nm, parts, pv, p, pa, o1); cyl(q, p.lerp(q, rod), r * .56, 14, m="steel"); cyl(q - s * r * 1.6, q + s * r * 1.6, r * .85, 14, m="gun"); piece("RamB_" + nm, parts, pv, q, pa, o2)
def rock(c, r, seed, m="rock"):
    R = random.Random(seed); c = V(c); bm = bmesh.new(); s = [R.uniform(.75, 1.25) for _ in range(3)]; L = []
    for z, k in ((-.62, 5), (.05, 6), (.66, 5)): a0 = R.random() * 6; L.append([bm.verts.new(c + V((cos(a0 + 2 * pi * j / k) * math.sqrt(1 - z * z) * s[0], sin(a0 + 2 * pi * j / k) * math.sqrt(1 - z * z) * s[1], z * s[2])) * r * R.uniform(.82, 1.12)) for j in range(k)])
    a, b = bm.verts.new(c - V((0, 0, r * .85 * s[2]))), bm.verts.new(c + V((0, 0, r * .85 * s[2])))
    for A, B in zip(L, L[1:]):
        i = j = 0; n, k = len(A), len(B)
        while i < n or j < k:
            if j >= k or i < n and (i + .5) / n <= (j + .5) / k: bm.faces.new((A[i % n], A[(i + 1) % n], B[j % k])); i += 1
            else: bm.faces.new((A[i % n], B[(j + 1) % k], B[j % k])); j += 1
    [bm.faces.new((a, L[0][(j + 1) % 5], L[0][j])) for j in range(5)]; [bm.faces.new((b, L[2][j], L[2][(j + 1) % 5])) for j in range(5)]; return _mesh(bm, 0, m)
def man(name, seat_=None, feet=None, stand=None, hands=None, lean=0, yaw=0):
    """회색 사람(투구 포함 1.92m). stand = 두 발 사이 바닥, 또는 seat_ = 앉는 면, feet = 발뒤꿈치 바닥 [왼, 오], hands = 손 [왼, 오]."""
    n = len(sk.OBJ); M = "HUMAN"; f = V((cos(rad(yaw)), sin(rad(yaw)), 0)); l = V((-f.y, f.x, 0))
    hip = V(stand) + Z * .98 if stand else V(seat_) + Z * .13; up = (Z * cos(rad(lean)) + f * sin(rad(lean))); sh = hip + up * .50; hd = sh + up * .17 + Z * .10; ball(hd, .15, (1.05, .95, 1.13), M); cyl(sh, hd, .07, 10, m=M); taper(hip - up * .10, sh + up * .06, [(0, .17, .13, .05), (.5, .17, .13, .05), (.9, .21, .14, .06), (1, .14, .10, .04)], M, l, 0)
    for i, s in enumerate(S1):
        h = hip + l * s * .10; a = V(feet[i]) + Z * .10 if feet else V(stand) + l * s * .13 + Z * .10; d = a - h; D = min(d.length, .895); k = (h + a) / 2; o = f - d.normalized() * f.dot(d.normalized()); k = k + (o.normalized() if o.length > .05 else f) * math.sqrt(max(0, .45 ** 2 - (D / 2) ** 2)); cyl(h, k, .085, 12, r2=.065, m=M); cyl(k, a, .065, 12, r2=.05, m=M); box(a + f * .07 - Z * .05, (.29, .11, .10), .02, (0, 0, rad(yaw)), m=M)
        q = sh + l * s * .20; w = V(hands[i]) if hands else q - Z * .56 + f * .05; d = w - q; D = min(d.length, .575); e = (q + w) / 2 + (-Z * .8 + l * s * .6).normalized() * math.sqrt(max(0, .29 ** 2 - (D / 2) ** 2)); cyl(q, e, .055, 10, r2=.045, m=M); cyl(e, w, .045, 10, r2=.038, m=M); ball(w, .055, m=M)
    L = sk.OBJ[n:]; del sk.OBJ[n:]; print(f"G 사람 {name}: 머리 끝 {hd.z + .17:.2f}m, 눈 ({hd.x + f.x * .1:.2f}, {hd.y + f.y * .1:.2f}, {hd.z:.2f})" + ("" if not hands else f", 어깨-손 {max((V(hands[i]) - sh - l * s * .2).length for i, s in enumerate(S1)):.2f}m(0.60 이하)") + ("" if not feet else f", 엉덩이-발 {max((V(feet[i]) + Z * .1 - hip).length for i in (0, 1)):.2f}m(0.90 이하)"))
    for k, o in enumerate(L): o.name = f"HUMAN_{name}_{k}"
P3 = lambda *k: dict(pos=[(t, a) for t, a in k])
RY = lambda *k: K(*[(t, (0, a, 0)) for t, a in k]); RX = lambda *k: K(*[(t, (a, 0, 0)) for t, a in k]); RZ = lambda *k: K(*[(t, (0, 0, a)) for t, a in k])
bl = lambda k0, t: val(k0, t)[0]
def turn(L, axis, keys, n=24): return dict(rot=dense(L, lambda t: rot(axis, bl(keys, t)), n)["rot"], ease="linear")
def merge(*D):
    o = {}
    for d in D:
        for k, v in d.items(): o.setdefault(k, {}).update(v)
    return o

# ==================== 정찰 호버 ====================
def hover_bike():
    pv, pa, parts = {}, {}, []
    # 등뼈: 어두운 기계가 앞뒤를 잇고, 껍데기는 앞 덮개와 뒤 동력부에만 있다
    loft([(-1.28, .13, .10, .04, 0, .74), (-1.08, .20, .17, .06, 0, .73), (-.45, .165, .15, .05, 0, .66), (.25, .15, .16, .05, 0, .67), (.80, .15, .17, .05, 0, .70), (1.16, .10, .10, .03, 0, .70)], "dark", .012, "x")
    loft([(.20, .13, .08, .04, 0, .90), (.48, .27, .17, .08, 0, .925), (.86, .28, .19, .09, 0, .885), (1.22, .19, .125, .06, 0, .795), (1.50, .085, .05, .025, 0, .735)], "shell", .014, "x")
    for s in S1:                                                                          # 턱 양옆의 칼날 같은 볼과 숨구멍
        slab((0, s * .235, 0), X * -s, Z, [(a * -s, b) for a, b in ((.40, .56), (.92, .52), (1.52, .66), (1.36, .78), (.96, .84), (.46, .80))], .055, "paint2", .014, bolts=.012, inset=.05); grille((.72, s * .295, .675), X * -s, Z, .34, .16, 5, .018)
        slab((0, s * .165, 0), X * -s, Z, [(a * -s, b) for a, b in ((-.42, .52), (.30, .53), (.36, .72), (.20, .84), (-.36, .80))], .03, "gun", .008); hose([(.34, s * .19, .60), (.10, s * .225, .57), (-.30, s * .22, .60), (-.62, s * .22, .70)], .021); hose([(.34, s * .19, .66), (.05, s * .215, .64), (-.34, s * .21, .67), (-.62, s * .20, .78)], .013, "copper")
        bar((-.08, s * .16, .47), (-.10, s * .40, .43), .026, .04, "dark"); box((-.06, s * .345, .455), (.30, .13, .030), .008, m="gun"); [box((-.06 + .055 * k, s * .345, .474), (.018, .12, .012), 0, m="rubber") for k in range(-2, 3)]; pan([(-.23, s * .29, .47), (-.23, s * .40, .47), (-.27, s * .40, .60), (-.27, s * .29, .60)], .014, "dark", .004, -X)
        lamp((1.30, s * .175, .715), .10, .035, "EmitWhite", V((1, s * .25, -.05))); lamp((-1.52, s * .20, .90), .10, .035, "EmitRed", -X)
    loft([(-.66, .185, .035, .03, 0, .950), (-.52, .19, .045, .035, 0, .905), (-.22, .185, .045, .035, 0, .868), (.08, .13, .045, .03, 0, .880), (.27, .10, .035, .025, 0, .955)], "fabric", .016, "x"); loft([(-.64, .15, .06, .03, 0, .86), (.24, .10, .06, .03, 0, .86)], "gun", .01, "x"); slab((-.655, 0, 1.02), Y, Z - X * .3, [(-.18, -.09), (.18, -.09), (.15, .10), (-.15, .10)], .06, "fabric", .02, True)
    # 뒤: 가로로 누운 동력통과 자기 고리, 뒤로 뻗은 짐틀
    q = V((-.94, 0, .92)); cyl(q - Y * .37, q + Y * .37, .185, 28, .01, m="dark")
    for y in (-.27, -.16, .16, .27): lathe(q + Y * y, Y, [(.17, -.034), (.222, -.034), (.222, .034), (.17, .034)], "gun", 28, .004)
    for y in (-.215, .215): lathe(q + Y * y, Y, [(.17, -.022), (.196, -.022), (.196, .022), (.17, .022)], "EmitCoil", 28)
    for s in S1: lathe(q + Y * s * .37, Y * s, [(.0601, -.03), (.212, -.03), (.185, .04), (.0601, .05)], "shell", 28, .006); cyl(q + Y * s * .38, q + Y * s * .425, .05, 6, .004, m="steel")
    loft([(-1.20, .13, .035, .03, 0, 1.075), (-1.02, .12, .05, .03, 0, 1.105), (-.80, .12, .05, .03, 0, 1.085), (-.70, .10, .03, .02, 0, 1.05)], "shell", .012, "x")
    loft([(-1.60, .16, .055, .03, 0, .90), (-1.46, .24, .085, .04, 0, .90), (-1.12, .20, .10, .04, 0, .88)], "paint2", .012, "x"); [bar((-1.10, s * .19, 1.02), (-1.62, s * .19, 1.02), .016, .016, "gun") for s in S1]; [bar((x, -.19, 1.02), (x, .19, 1.02), .013, .013, "gun") for x in (-1.60, -1.40)]; [bar((x, s * .19, 1.02), (x, s * .18, .92), .013, .013, "gun") for s in S1 for x in (-1.58, -1.30)]
    box((-1.42, 0, 1.10), (.34, .33, .15), .03, m="fabric"); [box((x, 0, 1.105), (.03, .345, .165), .006, m="dark") for x in (-1.51, -1.33)]; cyl((-1.61, 0, .90), (-1.68, 0, .90), .05, 20, .006, m="dark"); cyl((-1.66, 0, .90), (-1.684, 0, .90), .036, 20, m="EmitCoil")
    cyl((-1.12, -.17, 1.02), (-1.20, -.19, 1.62), .010, 8, r2=.005, m="gun"); cyl((-1.10, .17, 1.00), (-1.10, .17, 1.20), .018, 12, m="gun"); ball((-1.10, .17, 1.24), .050, m="dark"); lens((-1.055, .17, 1.24), .024)
    # 코: 감지기 뭉치
    loft([(1.18, .075, .055, .02, 0, .64), (1.44, .070, .050, .02, 0, .625), (1.53, .050, .034, .015, 0, .625)], "dark", .008, "x"); lens((1.535, .022, .630), .020); lens((1.535, -.026, .624), .014); box((1.42, 0, .77), (.10, .05, .008), .002, m="hazard")
    # 바람막이와 계기
    for s in S1: bar((1.00, s * .19, .99), (.76, s * .175, 1.32), .016, .022, "dark"); pan([(.99, s * .20, .98), (.99, s * .33, .93), (.80, s * .30, 1.13), (.80, s * .19, 1.24)], .012, "shell", .004, X + Y * s * .3)
    pan([(1.00, -.19, .99), (1.00, .19, .99), (.76, .175, 1.32), (.76, -.175, 1.32)], .010, "Glass", 0, X); bar((.76, -.185, 1.32), (.76, .185, 1.32), .014, .02, "dark")
    slab((.66, 0, 1.085), -Y, Z + X * .9, rect(.27, .15, .03), .04, "dark", .008); slab((.645, 0, 1.10), -Y, Z + X * .9, rect(.21, .10, .01), .006, "rubber", 0); [slab((.640, .01 * k, 1.118 - .020 * k), -Y, Z + X * .9, rect(.16 - .035 * k, .009, .001), .005, "EmitCoil", 0) for k in range(3)]
    FA, RA = V((.98, .50, .66)), V((-1.00, .46, .66))                                     # 추진판 축: 앞, 뒤
    for s in S1:
        for a, x0, w in ((FA, .80, .085), (RA, -.92, .10)):
            e = V((a.x, s * a.y, a.z)); taper((x0, s * .10, .69), e - Y * s * .02, [(0, w * 1.1, .085, .03), (.55, w * .85, .065, .025), (1, w * .8, .060, .02)], "dark", X, .010); taper((x0, s * .16, .705), e - Y * s * .07, [(0, w * 1.25, .045, .02, s * -.055), (1, w * .95, .035, .015, s * -.045)], "shell", X, .010); drum(e, Y, .085, .11, "gun", "dark", 24, .008)
    piece("HullBody", parts)
    # 기울어지는 추진판: 두 겹 테두리 사이로 고리 빛이 새고, 위는 방열 날, 아래는 겹친 발진 고리
    def plate(nm, a, L, W, ox):
        c = V((a.x + ox, a.y + .08 + W / 2, a.z - .02)); k = .30 * W; o = cham(-L / 2, L / 2, -W / 2, W / 2, k); band(c, X, Y, o, [(0, .016), (.018, .075), (.095, .102), (.118, .070), (.118, .016)], "shell", .008); band(c, X, Y, o, [(.014, -.085), (.118, -.065), (.118, -.016), (.0, -.016)], "gun", .008); band(c, X, Y, o, [(.030, -.018), (.10, -.018), (.10, .018), (.030, .018)], "EmitCoil", 0)
        band(c, X, Y, offset(o, .095), [(0, -.030), (0, .022)], "dark", 0, True); n = int((L - .3) / .055)
        for j in range(n): x = -L / 2 + .15 + (L - .30) * (j + .5) / n; h = W / 2 - .11 - max(0, abs(x) - (L / 2 - k)) * .95; slab(c + X * x + Z * .020, Y, Z, [(-h, 0), (h, 0), (h * .92, .042), (-h * .92, .042)], .012, "gun", 0, True)
        band(c, X, Y, offset(o, .13), [(0, -.052), (.045, -.058), (.045, -.028), (0, -.028)], "gun", 0); band(c, X, Y, offset(o, .19), [(0, -.044), (.020, -.044), (.020, -.028), (0, -.028)], "EmitCoil", 0); cyl(c - Z * .066, c - Z * .02, W * .13, 20, .006, m="dark"); cyl(c - Z * .070, c - Z * .060, W * .08, 20, m="EmitCoil")
        bar(c + Y * (-W / 2 + .10) + Z * .052, c + Y * (W / 2 - .10) + Z * .052, .045, .020, "dark"); cyl(c + Z * .04, c + Z * .085, W * .12, 6, .008, m="shell"); taper(a + Y * .03, c + Y * (-W / 2 + .10), [(0, .075, .060, .02), (1, .11, .045, .02)], "dark", X, .008); cyl(a + Y * .04, a + Y * .13, .055, 20, .005, m="steel")
        for x in (-1, 1): slab(c + V((x * L * .30, W / 2 + .004, .036)), X, Z, rect(.11, .022, .004), .008, "hazard", 0, True)
        slab(a + V((-.02, .10, .05)), X, Z, [(-.05, -.03), (.05, -.03), (.03, .10), (-.03, .10)], .030, "gun", .006, True); return piece("Plate_" + nm, parts, pv, a, pa, "HullBody")
    plate("FL", FA, .94, .62, .06); plate("RL", RA, 1.16, .74, -.10)
    for nm, a, x in (("FL", FA, .56), ("RL", RA, -.60)): ram2(parts, pv, pa, nm, (x, .235, .80), a + V((-.02, .10, .14)), .024, "HullBody", "Plate_" + nm, X, .58, .06)
    # 접히는 받침 다리
    for nm, h, f in (("F", V((.62, 0, .56)), V((.74, 0, 0))), ("RL", V((-.80, .15, .60)), V((-.86, .34, 0)))):
        cyl(h - Y * .06, h + Y * .06, .040, 16, m="steel"); taper(h, f + Z * .06, [(0, .032, .045, .012), (.5, .036, .045, .012), (1, .022, .028, .008)], "dark", Y, .006); cyl(h.lerp(f, .45), h.lerp(f, .92), .017, 12, m="steel"); loft([(.0, .11, .075, .03, f.x, f.y), (.025, .11, .075, .03, f.x, f.y), (.055, .05, .04, .015, f.x, f.y)], "gun", .006); piece("Strut_" + nm, parts, pv, h, pa, "HullBody")
    # 조종간: 가운데 기둥에서 갈라진 뿔 손잡이
    cyl((.60, 0, .98), (.53, 0, 1.10), .032, 16, .004, m="dark"); box((.52, 0, 1.115), (.09, .15, .05), .012, m="gun")
    for s in S1: bar((.52, s * .05, 1.115), (.455, s * .27, 1.10), .018, .022, "gun"); cyl((.455, s * .27, 1.10), (.39, s * .40, 1.085), .020, 14, .003, m="rubber"); box((.43, s * .265, 1.125), (.06, .05, .035), .008, m="dark"); box((.41, s * .262, 1.144), (.016, .022, .010), 0, m="hazard" if s < 0 else "EmitCoil"); bar((.505, s * .28, 1.09), (.455, s * .40, 1.075), .006, .012, "steel")
    piece("Yoke", parts, pv, (.60, 0, .99), pa, "HullBody")
    by = {o.name: o for o in parts}
    for n in ("Plate_FL", "Plate_RL", "RamA_FL", "RamA_RL", "RamB_FL", "RamB_RL", "Strut_RL"): parts.append(twin(by[n], n[:-1] + "R", FLIP, pv, pa, "HullBody" if pa[n] == "HullBody" else pa[n][:-1] + "R"))
    PL = ("FL", "FR", "RL", "RR"); H = .36; c0 = (0, 0, .70)
    def motion():
        w = W2; fold = dict(Strut_F=100, Strut_RL=-104, Strut_RR=-104)
        legs = lambda f: {k: RY(*[(t, a * v) for t, v in f(j)]) for j, (k, a) in enumerate(fold.items())}; stow = legs(lambda j: [(0, 1), (.01, 1)])
        plates = lambda L, fn, n: {"Plate_" + k: dense(L, lambda t, k=k: rot(X, fn(k, t)[0]) @ rot(Y, fn(k, t)[1]), n) for k in PL}; sd = lambda k: 1 if k[1] == "L" else -1; ph = dict(FL=0, FR=1.9, RL=3.4, RR=5)
        idle = lambda t: ((.006 * sin(w * t / 4), .010 * sin(w * t / 4 + 1), H + .022 * sin(w * 2 * t / 4)), (.8 * sin(w * t / 4 + 1.6), .9 * sin(w * 2 * t / 4 + .7), .5 * sin(w * t / 4))); ip = lambda k, t: (2.0 * sin(w * t / 4 + ph[k]) + sd(k) * .8, 3.0 * sin(w * 2 * t / 4 + ph[k]))
        work = lambda t: ((.02 * sin(w * t / 3), .022 * sin(w * t / 3), H + .05 + .020 * sin(w * 3 * t / 3 + .5)), (-4 * sin(w * t / 3) + .4 * sin(w * 7 * t / 3), 5.5 + 1.0 * sin(w * 3 * t / 3), 2 * sin(w * t / 3 + .6))); wp = lambda k, t: (-6 * sin(w * t / 3) + sd(k) * 2, (24 if k[0] == "F" else 18) + 4 * sin(w * t / 3 + (0 if sd(k) > 0 else pi)) + 1.2 * sin(w * 5 * t / 3 + ph[k]))
        i0 = idle(0); up = [(0, 0), (.9, 0), (1.05, .03), (1.5, .55), (2.2, 1.16), (2.7, .95), (3.2, 1.0)]
        start = lambda t: (tuple(a * bl(up, t) for a in i0[0]), tuple(a * bl(up, t) + b for a, b in zip(i0[1], (1.5 * bl([(0, 0), (1.05, 0), (1.35, 1), (1.8, -.6), (2.4, 0)], t), -2.2 * bl([(0, 0), (1.0, 0), (1.3, 1), (1.9, -.4), (2.6, 0)], t), 0))))
        t0 = dict(FL=.15, FR=.30, RL=.45, RR=.60); e1 = [(0, 0), (2.4, 0), (3.2, 1)]; sp = lambda k, t: (ip(k, 0)[0] * bl(e1, t), 26 * bl([(0, 0), (t0[k], 0), (t0[k] + .22, 1), (t0[k] + .5, -.7), (t0[k] + .75, 0)], t) + ip(k, 0)[1] * bl(e1, t))
        dn = [(0, 1), (.7, 1), (1.7, .13), (2.0, 0), (3, 0)]; stop = lambda t: (tuple(a * bl(dn, t) for a in i0[0]), tuple(a * bl(dn, t) for a in i0[1])); tp = lambda k, t: tuple(a * bl([(0, 1), (2.2, 1), (2.7, 0)], t) + b for a, b in zip(ip(k, 0), (0, -9 * bl([(0, 0), (.4, 0), (.9, 1), (1.8, .5), (2.2, 0)], t))))
        bP = [(0, O0), (.2, (.0, .02, .16)), (.45, (.02, .05, .10)), (.75, (.03, .10, -.07)), (.9, (.03, .10, -.045)), (1.1, (.03, .11, -.075)), (2.4, (.03, .11, -.075))]; bQ = [(0, O0), (.2, (-9, -7, 3)), (.45, (6, 2, 6)), (.75, (17, 7, 8)), (.9, (14, 5, 8)), (1.1, (16, 6.5, 8)), (2.4, (16, 6.5, 8))]
        bp = lambda k, t: tuple(a * bl([(0, 0), (.15, .3), (.8, 1), (.95, .8), (1.15, 1)], t) for a in dict(FL=(-6, 38), FR=(4, -30), RL=(-10, -14), RR=(8, 52))[k])
        M = dict(Idle=dict(length=4, loop=True, tracks=merge(rolling(4, 48, idle, c0, {}), plates(4, ip, 40), stow, dict(Yoke=RX((0, 0), (1.3, 1.5), (2.8, -1.2), (4, 0)))), events=[]),
            Work=dict(length=3, loop=True, tracks=merge(rolling(3, 60, work, c0, {}), plates(3, wp, 48), stow, dict(Yoke=RX((0, 0), (.75, -9), (2.25, 9), (3, 0)))), events=[]),
            Start=dict(length=3.2, loop=False, tracks=merge(rolling(3.2, 64, start, c0, {}), plates(3.2, sp, 64), legs(lambda j: [(0, 0), (1.55 + .12 * j, 0), (2.3 + .12 * j, 1.05), (2.5 + .12 * j, 1)]), dict(Yoke=RX((0, 0), (.2, 0), (.45, 16), (.75, -16), (1.0, 0)))), events=[(.05, "beep"), (.95, "flash"), (1.1, "steam"), (2.4, "thud")]),
            Stop=dict(length=3, loop=False, tracks=merge(rolling(3, 60, stop, c0, {}), plates(3, tp, 48), legs(lambda j: [(0, 1), (.10 + .1 * j, 1), (.75 + .1 * j, -.06), (.9 + .1 * j, 0)]), dict(Yoke=RX((0, 0), (.8, 4), (1.6, 0)))), events=[(.8, "thud"), (2.0, "thud"), (2.3, "steam"), (2.8, "beep")]),
            Break=dict(length=2.4, loop=False, tracks=merge(rolling(2.4, 48, body(bP, bQ), (0, 0, .30), {}), plates(2.4, bp, 40), dict(Strut_F=RY((0, 0), (.5, 0), (.75, 38), (1.1, 34)), Strut_RR=K((0, O0), (.5, O0), (.75, (20, -30, 0)), (1.1, (18, -26, 0))), Yoke=RX((0, 0), (.2, -20), (.8, 24), (1.1, 19)))), events=[(.02, "flash"), (.05, "spark"), (.75, "thud"), (1.1, "steam"), (1.7, "spark")]))
        rams(M, [("RamA_" + k, "RamB_" + k) for k in PL], 32); return M
    def fit(): man("rider", seat_=(-.24, 0, .915), feet=[(-.13, .345, .48), (-.13, -.345, .48)], hands=[(.42, .335, 1.10), (.42, -.335, 1.10)], lean=30); man("by", stand=(.1, 1.75, 0), yaw=-90)
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Seat=(-.24, 0, .915), Eye=(.16, 0, 1.71), HandL=(.42, .335, 1.09), HandR=(.42, -.335, 1.09), Exit=(-.1, 1.45, 0), Fx=(-1.68, 0, .90), FootL=(-.06, .345, .48), FootR=(-.06, -.345, .48)), move=dict(HandL="Yoke", HandR="Yoke"), motion=motion, info=dict(hover=H, seats=1), size=4096, up=2), fit

#<hauler>
# ==================== 광석 운반차 ====================
def hauler():
    pv, pa, parts = {}, {}, []; R = .92; WW = .66; YW = 1.44; WX = dict(F=1.78, M=-.82, R=-3.42)
    # 차대: 두 줄 굵은 틀, 가로대, 배 밑의 전지통
    for s in S1:
        loft([(-4.05, .10, .13, .03, s * .56, 1.22), (-3.75, .12, .20, .04, s * .56, 1.18), (.90, .12, .20, .04, s * .56, 1.18), (1.4, .12, .17, .04, s * .56, 1.05), (3.6, .11, .14, .04, s * .56, .98)], "dark", .016, "x"); [bt((x, s * .68, 1.18), Y * s, .026) for x in (-2.9, -2.4, -.4, .2)]
        hose([(1.1, s * .70, 1.28), (.2, s * .74, 1.10), (-.9, s * .72, 1.02), (-2.3, s * .72, 1.24)], .034); hose([(1.1, s * .70, 1.20), (.1, s * .72, 1.00), (-1.0, s * .70, .94), (-2.3, s * .70, 1.16)], .022, "copper")
    for x in (-3.9, -2.45, -.55, .75): box((x, 0, 1.16), (.24, 1.05, .26), .03, m="gun")
    loft([(-.35, .34, .20, .08, 0, .88), (-.15, .42, .26, .10, 0, .86), (1.05, .42, .26, .10, 0, .86), (1.25, .34, .20, .08, 0, .88)], "paint2", .018, "x"); [box((x, 0, .86), (.09, .90, .56), .02, m="dark") for x in (.10, .80)]
    # 바퀴를 매단 흔들팔
    for x in (WX["M"], WX["R"]):
        for s in S1: a = V((x + .62, s * .70, 1.18)); b = V((x, s * .98, R)); drum(a, Y, .19, .20, "gun", "dark", 26, .014); taper(a + Y * s * .02, b, [(0, .11, .17, .05), (.5, .13, .15, .05), (1, .12, .19, .06)], "shell", Y, .018); drum(b, Y, .27, .24, "dark", "gun", 28, .014); ram((x - .55, s * .72, 1.36), b + V((-.10, -s * .02, .10)), .065, .5)
    for s in S1: a = V((WX["F"], s * .70, 1.05)); box((WX["F"], s * .62, 1.10), (.62, .22, .52), .05, m="gun"); [taper(a + Z * z, V((WX["F"], s * .92, R + z * .8)), [(0, .16, .07, .025), (1, .11, .06, .02)], "dark", X, .012) for z in (.16, -.16)]
    # 앞 동력부: 앞바퀴를 감싸 안는 어깨와 방열기, 배기통
    P = [(1.36, .62, .80, .16, 0, 2.05), (1.52, .86, .98, .20, 0, 2.12), (2.42, .90, .98, .20, 0, 2.12), (2.66, .76, .82, .16, 0, 2.10)]; loft(P, "dark", .02, "x")
    for s in S1:
        pan(chop([(1.10, s * 1.02, 1.92), (2.60, s * 1.02, 1.92), (2.52, s * 1.02, 2.84), (1.46, s * 1.02, 2.84)], .10), .11, "shell", .020, Y * s, .022, .08); grille((1.98, s * 1.142, 2.42), X * -s, Z, .74, .52, 8, .034); bar((1.50, s * .8, 2.20), (1.50, s * 1.04, 2.20), .08, .3, "gun")
        # 누운 반응통: 자기 고리 사이로 빛이 샌다
        q = V((2.0, s * .47, 3.20)); cyl(q - X * .66, q + X * .56, .25, 26, .01, m="dark"); [lathe(q + X * e, X, [(.24, -.05), (.315, -.05), (.315, .05), (.24, .05)], "gun", 26, .006) for e in (-.46, -.27, -.08, .11, .30)]; [lathe(q + X * e, X, [(.24, -.035), (.272, -.035), (.272, .035), (.24, .035)], "EmitCoil", 26) for e in (-.365, .015)]; lathe(q + X * .44, X, [(.05, -.04), (.33, -.04), (.27, .14), (.05, .20)], "shell", 26, .010); cyl(q - X * .64, q - X * .84, .20, 24, .01, r2=.25, m="steel"); cyl(q - X * .835, q - X * .85, .21, 24, m="rubber"); [box(q + V((e, 0, -.24)), (.12, .40, .22), .03, m="gun") for e in (-.40, .36)]
        hose([(2.55, s * .60, 1.45), (2.70, s * .66, 1.30), (2.86, s * .60, 1.26)], .045)
    box((2.0, 0, 3.12), (.94, .30, .24), .05, m="shell"); grille((1.98, 0, 3.245), X, Y, .66, .18, 7, .03); box((2.62, 0, 2.55), (.10, 1.10, .5), .03, m="gun")
    # 바퀴마다 덮은 갑각: 꺾인 판 셋과 굵은 어깨 팔
    for x in WX.values():
        for s in S1:
            A = [(x - 1.02, 1.36), (x - .84, 1.78), (x - .40, 2.05), (x + .40, 2.05), (x + .84, 1.78), (x + 1.02, 1.36)]
            for k, ((x0, z0), (x1, z1)) in enumerate(zip(A, A[1:])): d = V((x1 - x0, 0, z1 - z0)).normalized() * .012; o = Z + X * ((x0 + x1) / 2 - x) * 1.2; pan(chop([(x0 + d.x, s * 1.04, z0 + d.z), (x1 - d.x, s * 1.04, z1 - d.z), (x1 - d.x, s * 1.86, z1 - d.z - .05), (x0 + d.x, s * 1.86, z0 + d.z - .05)], .05), .055, "shell" if k in (1, 2, 3) else "paint2", .012, o, .017 if k == 2 else 0, .08); pan([(x0 + d.x, s * 1.845, z0 - .06), (x1 - d.x, s * 1.845, z1 - .06), (x1 - d.x, s * 1.845, z1 - .20), (x0 + d.x, s * 1.845, z0 - .20)], .03, "gun", .006, Y * s)
            taper((x, s * .55, 1.42), (x, s * 1.30, 1.98), [(0, .22, .13, .04), (.6, .16, .09, .03), (1, .20, .06, .02)], "dark", X, .014); lamp((x, s * 1.885, 1.88), .30, .03, "EmitCoil", Y * s)
    # 조종실: 앞으로 튀어나온 낮은 고치. 큰 앞 유리가 기울어 있다
    S = [(2.82, [(.84, .88), (1.13, 1.12), (1.18, 2.10), (.92, 3.02)]), (3.02, [(.88, .84), (1.18, 1.10), (1.23, 2.10), (.95, 3.10)]), (3.86, [(.88, .84), (1.18, 1.10), (1.23, 2.08), (.94, 3.06)]), (4.52, [(.34, 1.00), (.56, 1.14), (.60, 1.58), (.44, 1.78)])]
    h = Hull(S, .07, 1.05); door = {(1, 1), (1, 2)}; h.build("shell", "dark", door | {(1, 4), (2, 2), (2, 3), (2, 4)})
    pan([(2.83, y, z) for y, z in h.o[0]], .05, "dark", .012, -X); pan([(4.51, y, z) for y, z in h.o[3]], .06, "shell", .018, X); h.pane(1, 4, .040, both=False); h.pane(2, 2, .040); h.pane(2, 3, .045, split=1)
    h.skin(2, 1, "paint2", .035, .05, .10, bolts=.018); h.skin(1, 5, "paint2", .035, .05, .10, bolts=.018, both=False); h.skin(1, 3, "paint2", .035, .06, .10); h.skin(0, 1, "shell", .03, .02, .02); [h.skin(i, 0, "dark", .03, .03, .04) for i in (1, 2)]
    loft([(4.50, .36, .20, .08, 0, 1.36), (4.62, .30, .15, .07, 0, 1.34)], "dark", .014, "x"); lens((4.62, 0, 1.36), .085); [lens((4.61, s * .19, 1.36), .045) for s in S1]; lamp((4.54, 0, 1.66), .46, .028, "EmitCoil", X + Z * .2)
    for s in S1: n = h.out(2, 1); n = V((.42, s * .9, 0)); c = V((4.24, s * .90, 1.42)); slab(c, X * -s + Y * .45, Z, chop([(-.13, -.24, 0), (.13, -.20, 0), (.13, .24, 0), (-.13, .30, 0)], .0) and [(-.12, -.22), (.12, -.22), (.12, .26), (-.12, .26)], .06, "dark", .012, True); [lamp(c + V((.02, s * .045, z)), .10, .12, "EmitWhite", n) for z in (.13, -.07)]
    for s in S1: slab((3.45, s * .62, 0), X * -s, Z, [(a * -s, b) for a, b in ((2.95 - 3.45, .70), (4.05 - 3.45, .74), (4.40 - 3.45, .92), (3.95 - 3.45, 1.0), (2.95 - 3.45, 1.0))], .16, "gun", .016)
    for s in S1: lamp((3.72, s * .55, 3.22), .24, .09, "EmitWhite", V((1, 0, -.1))); box((3.62, s * .55, 3.17), (.14, .20, .10), .02, m="dark"); slab((3.30, s * .80, 3.10), X * -s, Z + Y * s * .3, [(-.30 * -s, 0), (.26 * -s, 0), (.02 * -s, .30), (-.24 * -s, .34)], .035, "shell", .010, True)
    cyl((3.35, .45, 3.14), (3.35, .45, 3.19), .075, 20, .006, m="dark"); cyl((3.35, .45, 3.18), (3.35, .45, 3.29), .055, 20, .01, m="EmitAmber")
    # 조종실 안
    box((3.55, 0, 1.055), (1.75, 1.96, .03), 0, m="rubber"); seat((3.35, 0, 1.56), .52); cyl((3.35, 0, 1.05), (3.35, 0, 1.44), .13, 20, .01, r2=.09, m="gun"); box((2.95, .62, 1.42), (.16, .46, .70), .03, m="paint2"); box((2.95, -.62, 1.42), (.16, .46, .70), .03, m="paint2"); box((2.93, 0, 2.55), (.12, 1.4, .40), .03, m="dark"); lamp((3.4, 0, 2.965), .30, .05, "EmitWhite", V((0, .001, -1)))
    loft([(3.93, .82, .06, .04, 0, 1.76), (4.10, .86, .20, .06, 0, 1.70), (4.42, .78, .30, .06, 0, 1.55)], "dark", .016, "x"); n = V((-1, 0, .75)); screen((3.985, 0, 1.90), n, .34, .18); [screen((3.985, s * .42, 1.88), n + Y * -s * .35, .26, .16, "EmitGreen" if s > 0 else "EmitCoil", 3) for s in S1]; [box((3.95, s * .20 + .05 * k, 1.745), (.05, .032, .02), .004, m=("hazard", "steel", "rubber")[k % 3]) for s in S1 for k in range(-1, 2)]
    box((3.42, -.44, 1.62), (.52, .16, .10), .02, m="dark"); bar((3.60, -.44, 1.66), (3.63, -.44, 1.80), .012, .012, "steel"); ball((3.635, -.44, 1.82), .030, m="rubber"); [slab((3.98, y, 1.15), Y, Z - X * 1.0, rect(.13, .24, .02), .02, "steel", .003) for y in (-.13, .13)]
    # 문턱 둘레와 손잡이
    for x in (3.00, 3.90): bar((x, 1.27, 1.30), (x, 1.29, 2.05), .014, .014, "steel"); [bar((x, 1.19, z), (x, 1.28, z), .012, .012, "steel") for z in (1.32, 2.03)]
    piece("HullBody", parts)
    # 문(앞쪽 경첩)과 접이 사다리
    h.skin(1, 1, "shell", .055, .012, .03, both=False, lift=-.05); h.skin(1, 1, "paint2", .03, .10, .08, both=False, bolts=.016, v=(.02, .92)); h.pane(1, 2, .036, both=False); bar((3.12, 1.29, 1.86), (3.34, 1.29, 1.86), .016, .02, "steel"); [cyl((3.86, 1.22, z), (3.86, 1.22, z + .16), .032, 14, .004, m="gun") for z in (1.25, 1.85)]; slab((3.44, 1.10, 1.45), -X, Z, rect(.52, .42, .05), .03, "gun", .008); piece("Door", parts, pv, (3.86, 1.22, 1.6), pa, "HullBody")
    ladder((3.44, 1.00, .93), (3.44, .16, .93), .42, 3); piece("Ladder", parts, pv, (3.44, 1.02, .93), pa, "HullBody")
    cyl((3.99, 0, 1.70), (3.80, 0, 1.84), .035, 16, .004, m="dark"); box((3.78, 0, 1.86), (.08, .20, .07), .016, m="gun")
    for s in S1: bar((3.78, s * .08, 1.86), (3.77, s * .19, 1.89), .018, .022, "gun"); taper((3.775, s * .20, 1.82), (3.75, s * .20, 1.98), [(0, .018, .022, .007), (.5, .023, .026, .009), (1, .016, .020, .007)], "rubber", Y, .004); box((3.735, s * .20, 1.975), (.02, .024, .014), .002, m="hazard" if s < 0 else "EmitCoil")
    piece("Yoke", parts, pv, (3.95, 0, 1.73), pa, "HullBody")
    # 짐칸: 속이 빈 깊은 통, 굵은 갈비, 앞으로 솟은 가리개
    H = lambda k, z: [(.62, 1.72), (1.34 * k, 2.28), (1.78 * k, 2.92), (1.78 * k, z)]; b = Hull([(-4.36, H(1, 3.34)), (-2.40, H(1, 3.44)), (-.45, H(1, 3.44)), (.62, H(1, 3.44)), (1.22, H(.80, 3.52))], .07); b.build("paint2", "gun", {(i, 3) for i in range(4)})
    pan([(1.20, y, z) for y, z in b.o[4]], .08, "paint2", .014, X)
    for i, u in ((0, .06), (0, .80), (1, .60), (2, .40), (3, .30)):                          # 갈비: 집게발처럼 광석을 감싸 쥔다
        for s in S1:
            L = [V((b.x[i] + (b.x[i + 1] - b.x[i]) * u, s * y, z)) for y, z in H(1 if i < 3 else .94, 3.44)]; w = .15; L[-1] = L[-1] + Z * .02
            for p, q in zip(L, L[1:]): d = (q - p).normalized(); o = d.cross(X) * (1 if d.cross(X).y * s > 0 else -1); taper(p - d * .03 + o * .04, q + d * .03 + o * .04, [(0, w, .10, .035), (1, w, .10, .035)], "shell", X, .012)
            a = L[-1]; k = V((0, -s, 0)); T_ = [a, a + Z * .34 + k * .06, a + Z * .66 + k * .34, a + Z * .80 + k * .80]
            for j, (p, q) in enumerate(zip(T_, T_[1:])): e = (.13, .115, .09, .035); taper(p - (q - p).normalized() * .03, q, [(0, e[j], e[j] * .95, .03), (1, e[j + 1], e[j + 1] * .9, .02 if j < 2 else .01)], "shell" if j < 2 else "dark", X, .010)
            drum(a + Z * .04 + V((0, s * .05, 0)), X, .10, .34, "gun", "dark", 20, .010)
    for s in S1:
        bar((-4.36, s * 1.80, 3.42), (.62, s * 1.80, 3.48), .085, .065, "shell", Z); [b.skin(i, 2, "shell" if i % 2 else "paint2", .035, .03, .07, (u0, u1), both=False) if s > 0 else b.skin(i, 4, "shell" if i % 2 else "paint2", .035, .03, .07, (u0, u1), both=False) for i, u0, u1 in ((0, .15, .72), (1, .02, .50), (1, .70, .99), (2, .02, .22), (2, .58, .99))]; box((-1.42, s * 1.832, 3.18), (.50, .012, .055), .003, m="hazard"); lamp((-3.55, s * 1.84, 3.20), .24, .035, "EmitCoil", Y * s); lamp((-4.40, s * 1.62, 3.20), .07, .16, "EmitRed", -X)
        box((-1.5, s * .56, 1.66), (5.0, .16, .14), .02, m="dark"); slab((-3.92, s * .56, 1.62), X, Z, [(-.22, -.26), (.16, -.26), (.34, .10), (-.34, .10)], .14, "gun", .012, True)
    cyl((-3.92, -.72, 1.48), (-3.92, .72, 1.48), .085, 22, .008, m="steel"); [box((x, 0, 1.70), (.12, 1.2, .10), .02, m="gun") for x in (-3.0, -1.7, .1)]; piece("Bed", parts, pv, (-3.92, 0, 1.48), pa, "HullBody")
    # 뒷문: 위 경첩으로 매달려 저절로 열린다
    G = offset([(y, z) for y, z in b.o[0]], .03); pan([(-4.38, y, z) for y, z in G], .07, "shell", .014, -X); [bar((-4.47, y, 1.95), (-4.47, y, 3.30), .06, .05, "dark", Y) for y in (-.95, 0, .95)] ; bar((-4.47, -1.50, 2.75), (-4.47, 1.50, 2.75), .05, .06, "dark", X); [slab((-4.46, s * .48, 3.04), -Y, Z, rect(.62, .30, .05), .03, "paint2", .010, bolts=.016, inset=.05) for s in S1]; [cyl((-4.42, y, 3.36), (-4.42, y + .22, 3.36), .055, 16, .006, m="gun") for y in (-1.45, -.11, 1.23)]; [slab((-4.50, y, 2.36), -Y, Z, rect(.30, .08, .02), .012, "hazard", .003) for y in (-.47, .47)]
    piece("Gate", parts, pv, (-4.42, 0, 3.36), pa, "Bed")
    # 실은 광석
    rn = random.Random(4); b2 = [(-4.05, -.9, .9), (-3.3, -1.3, 1.3), (-2.5, -1.4, 1.4), (-1.7, -1.4, 1.4), (-.9, -1.4, 1.4), (-.1, -1.3, 1.3), (.6, -1.0, 1.0)]; loft([(-4.24, 1.52, .20, .18, 0, 3.00), (-3.2, 1.56, .26, .24, 0, 3.05), (-.2, 1.56, .28, .24, 0, 3.07), (.80, 1.16, .24, .20, 0, 3.05)], "soil", 0, "x")
    for x, y0, y1 in b2:
        for j in range(5): y = y0 + (y1 - y0) * (j + rn.uniform(.2, .8)) / 5; e = 1 - (abs(y) / 1.7) ** 2; rock((x + rn.uniform(-.3, .3), y, 3.24 + .46 * e - .10 * abs(x + 1.8) / 2), rn.uniform(.20, .40), rn.randrange(999), "ore" if rn.random() < .30 else "rock")
    piece("Load", parts, pv, (-1.8, 0, 2.3), pa, "Bed")
    [ram2(parts, pv, pa, "L", (-2.72, .28, 1.10), (-.62, .28, 1.66), .095, "HullBody", "Bed", Y, .60, .0)]; by = {o.name: o for o in parts}; parts += [twin(by["RamA_L"], "RamA_R", FLIP, pv, pa, "HullBody"), twin(by["RamB_L"], "RamB_R", FLIP, pv, pa, "Bed")]
    # 바퀴 여섯, 앞바퀴는 조향 마디에 달린다
    c = V((WX["F"], .98, R)); drum(c, Y, .26, .22, "dark", "gun", 26, .014); [box(c + V((0, -.05, z)), (.26, .16, .14), .03, m="gun") for z in (.24, -.24)]; o = piece("Steer_FL", parts, pv, (WX["F"], .98, R), pa, "HullBody"); parts.append(twin(o, "Steer_FR", FLIP, pv, pa, "HullBody"))
    tyre((WX["F"], YW, R), R, WW); w0 = piece("Wheel_FL", parts, pv, (WX["F"], YW, R), pa, "Steer_FL"); parts.append(twin(w0, "Wheel_FR", FLIP, pv, pa, "Steer_FR"))
    for k in "MR": M = at_(WX[k] - WX["F"], 0, 0); parts += [twin(w0, f"Wheel_{k}L", M, pv, pa, "HullBody"), twin(w0, f"Wheel_{k}R", FLIP @ M, pv, pa, "HullBody")]
    WH = {n: tuple(pv[n]) for n in ("Steer_FL", "Steer_FR", "Wheel_ML", "Wheel_MR", "Wheel_RL", "Wheel_RR")}; WN = [n for n in pv if n.startswith("Wheel")]
    def motion():
        w = W2; v = 5.0; T = round(2 * pi * R / v * 2, 4); c0 = (0, 0, 1.2); still = {n: spin(T, 2, 1) for n in WN}
        idle = lambda t: ((0, 0, .003 * sin(w * 6 * t / 3)), (.10 * sin(w * 4 * t / 3), .06 * sin(w * 5 * t / 3), 0)); drive = lambda t: ((0, .015 * sin(w * t / T), .030 * sin(w * 2 * t / T)), (.9 * sin(w * t / T), .7 * sin(w * 2 * t / T + 1), 0))
        tl = [(0, 0), (1.2, 0), (1.5, -1), (4.6, -50), (4.85, -47), (5.1, -49), (7.4, -49), (7.6, -46), (7.8, -49), (10.6, -2), (10.9, 1.2), (11.1, 0), (14, 0)]; wk = lambda t: ((0, 0, 0), (.25 * bl([(0, 0), (4.6, 0), (4.8, 1), (5.1, 0)], t) * sin(20 * t), -1.4 * bl([(0, 0), (1.5, 0), (4.6, 1), (8, 1), (10.6, 0), (10.85, -.6), (11.2, 0)], t) + .5 * bl([(0, 0), (11.6, 0), (11.75, 1), (12.1, 0), (12.6, 0), (12.75, 1), (13.1, 0)], t), 0))
        load = dict(pos=[(0, O0), (3.4, O0), (4.5, (-.7, 0, -.05)), (5.6, (-2.6, 0, -.42)), (6.6, (-3.5, 0, -.40)), (6.7, (0, 0, -.5)), (11.5, (0, 0, -.5)), (11.8, (0, 0, -.30)), (12.5, (0, 0, -.28)), (12.8, (0, 0, .02)), (13, O0), (14, O0)], scale=[(0, (1, 1, 1)), (3.8, (1, 1, 1)), (4.5, (.92, .80, .8)), (5.6, (.62, .55, .45)), (6.6, (.02, .1, .02)), (11.5, (.02, .1, .02)), (11.8, (.8, .85, .45)), (12.5, (.82, .86, .47)), (12.8, (1, 1, 1.02)), (13, (1, 1, 1)), (14, (1, 1, 1))])
        gate = [(0, 0), (.4, 0), (.7, 2), (2.2, 6), (3.6, 34), (4.4, 74), (4.7, 66), (5.0, 78), (5.4, 72), (7.4, 60), (7.7, 48), (8.0, 52), (10.2, 6), (10.7, -.6), (11, 0), (14, 0)]
        bP = [(0, O0), (.12, (.02, 0, .06)), (.5, (.0, -.03, -.05)), (.9, (.02, -.06, -.12)), (1.08, (.02, -.06, -.10)), (1.35, (.02, -.06, -.125)), (3.4, (.02, -.06, -.125))]; bQ = [(0, O0), (.12, (-1.5, -2, .5)), (.5, (1.5, 1, 1)), (.9, (3.8, 2.2, 2)), (1.08, (3.1, 1.8, 2)), (1.35, (3.8, 2.2, 2)), (3.4, (3.8, 2.2, 2))]; e = [(0, 0), (.4, 0), (.9, 1), (1.05, .85), (1.3, 1)]
        flat = lambda s, y, a, z: (lambda t: ((0, s * y * bl(e, t), -z * bl(e, t)), s * a * bl(e, t)))
        M = dict(Idle=dict(length=3, loop=True, tracks=merge(rolling(3, 60, idle, c0, WH), dict(Gate=RY((0, 0), (.8, .25), (1.6, -.1), (3, 0)), Load=P3((0, O0), (1.5, (0, 0, .002)), (3, O0)), Yoke=RX((0, 0), (1.5, .6), (3, 0)))), events=[(.6, "steam", "Fx"), (2.1, "steam", "Fx2")]),
            Drive=dict(length=T, loop=True, tracks=merge(rolling(T, 48, drive, c0, WH), still, dict(Load=P3((0, O0), (T * .3, (0, 0, .015)), (T * .5, O0), (T * .8, (0, 0, .010)), (T, O0)), Gate=RY((0, 0), (T * .3, .5), (T * .6, -.2), (T, 0)), Yoke=RX((0, 0), (T * .35, 5), (T * .8, -4), (T, 0)))), events=[]),
            Work=dict(length=14, loop=True, tracks=merge(rolling(14, 140, wk, c0, WH), dict(Bed=dict(rot=[(t, (0, a, 0)) for t, a in tl]), Gate=RY(*gate), Load=load)), events=[(.1, "beep"), (1.5, "steam", "Fx"), (4.6, "thud"), (5.2, "thud", "Dump"), (5.8, "thud", "Dump"), (7.6, "thud"), (10.9, "thud"), (11.75, "thud", "Dump"), (12.75, "thud", "Dump")]),
            Start=dict(length=2.6, loop=False, tracks=merge(rolling(2.6, 60, lambda t: ((0, 0, .02 * bl([(0, 0), (.9, 0), (1.3, 1), (1.7, 0)], t)), (1.1 * bl([(0, 0), (.6, 0), (.75, 1), (.95, -.6), (1.2, .3), (1.5, 0)], t) + .1 * sin(w * 9 * t) * bl([(0, 0), (.7, 1), (2.6, 0)], t), -.5 * bl([(0, 0), (.9, 0), (1.2, 1), (1.7, 0)], t), 0)), c0, WH), dict(Gate=RY((0, 0), (.7, 0), (.85, 1.2), (1.1, 0)))), events=[(.05, "beep"), (.65, "steam", "Fx"), (.70, "steam", "Fx2"), (.75, "thud")]),
            Stop=dict(length=2, loop=False, tracks=merge(rolling(2, 50, lambda t: ((0, 0, -.012 * bl([(0, 0), (.6, 0), (1.0, 1), (1.4, 0)], t)), (.7 * bl([(0, 0), (.3, 0), (.45, 1), (.65, -.5), (.9, 0)], t), .5 * bl([(0, 0), (.3, 1), (.8, 0)], t), 0)), c0, WH)), events=[(.4, "thud"), (.8, "steam", "Fx"), (1.6, "beep")]),
            Open=dict(length=2.2, loop=False, tracks=dict(Door=dict(rot=[(0, O0), (.35, O0), (.5, (0, 0, -3)), (.7, (0, 0, -3)), (1.6, (0, 0, -80)), (1.8, (0, 0, -75)), (2.0, (0, 0, -77))]), Ladder=RX((0, 0), (.6, 0), (1.35, 108), (1.5, 100), (1.7, 104))), events=[(.05, "beep"), (.4, "steam", "Door"), (1.35, "thud", "Door")]),
            Break=dict(length=3.4, loop=False, tracks=merge(rolling(3.4, 80, body(bP, bQ), c0, WH, 0, dict(Steer_FR=flat(-1, .08, -9, -.02), Wheel_MR=flat(-1, .16, -20, -.03))), dict(Bed=dict(rot=[(0, O0), (.14, (0, -9, 0)), (.55, O0), (.9, (2, 0, 1.5)), (3.4, (2, 0, 1.5))]), Gate=RY((0, 0), (.3, 30), (.9, -4), (1.3, 22), (1.7, 8), (2.1, 13)), Door=K((0, O0), (.6, O0), (1.0, (0, 0, -46)), (1.3, (0, 0, -34)), (1.6, (0, 0, -40))), Load=dict(pos=[(0, O0), (.14, (0, 0, .22)), (.5, O0), (.9, O0)]))), events=[(.02, "flash"), (.08, "spark"), (.9, "thud"), (1.2, "steam", "Fx"), (1.3, "steam", "Fx2"), (2.0, "spark", "Fx")]))
        rams(M, [("RamA_L", "RamB_L"), ("RamA_R", "RamB_R")], 60); return M
    def fit(): man("driver", seat_=(3.35, 0, 1.56), feet=[(3.86, .14, 1.07), (3.86, -.14, 1.07)], hands=[(3.75, .20, 1.90), (3.75, -.20, 1.90)], lean=4); man("by", stand=(3.4, 2.5, 0), yaw=-90)
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Seat=(3.35, 0, 1.56), Eye=(3.42, 0, 2.42), HandL=(3.76, .20, 1.90), HandR=(3.76, -.20, 1.90), Exit=(3.44, 2.1, 0), Door=(3.44, 1.3, 1.1), Fx=(1.15, .47, 3.2), Fx2=(1.15, -.47, 3.2), Dump=(-5.4, 0, .2), Load=(-1.8, 0, 4.2), **{"Wheel_" + n[-2:]: (pv[n].x, pv[n].y, 0) for n in WN}), move=dict(HandL="Yoke", HandR="Yoke"), motion=motion, info=dict(wheelRadius=R, driveSpeed=5.0, seats=1, steer=["Steer_FL", "Steer_FR"], wheels=WN), size=4096), fit
#</hauler>

#<excavator>
# ==================== 굴착차 ====================
def shift(n, M):
    """n번째 뒤로 만든 조각들을 옮긴다."""
    for o in sk.OBJ[n:]: o.data.transform(M)
def excavator():
    pv, pa, parts = {}, {}, []; R = .62; DX = dict(F=1.32, R=-1.78); DY = 1.27; DW = .98
    # 두 줄 차대와 그 위의 좌우 선체. 가운데는 띠가 지나가는 골이다
    for s in S1:
        loft([(-3.00, .10, .16, .04, s * .60, 1.18), (-2.70, .14, .28, .06, s * .60, 1.12), (1.90, .14, .28, .06, s * .60, 1.08), (2.25, .10, .18, .04, s * .60, .98)], "dark", .018, "x")
        for x in DX.values(): drum((x, s * .66, R + .02), Y, .30, .12, "gun", "dark", 28, .014); ram((x - .62 if x > 0 else x + .62, s * .70, 1.42), (x - .12 if x > 0 else x + .12, s * .755, .80), .055, .55); box((x, s * .70, 1.0), (.44, .12, .5), .04, m="gun")
        loft([(-3.02, .40, .18, .08, s * 1.08, 1.64), (-2.72, .60, .30, .12, s * 1.12, 1.66), (.60, .64, .31, .12, s * 1.16, 1.67), (1.75, .58, .28, .12, s * 1.12, 1.66), (2.18, .36, .16, .07, s * 1.00, 1.60)], "shell", .024, "x")
        for x0, x1, m in ((-2.60, -1.02, "paint2"), (.52, 1.66, "paint2")): slab((0, s * (1.755 if x0 < 0 else 1.775), 0), X * -s, Z, [(a * -s, b) for a, b in chop2(((x0, 1.42), (x1, 1.42), (x1 - .08, 1.88), (x0 + .08, 1.88)), .08)], .05, m, .014, bolts=.020, inset=.075)
        # 덮개: 드럼 위로 처진 흙받이 자락
        for x in DX.values(): [pan([(x + a0, s * 1.30, z0), (x + a1, s * 1.30, z1), (x + a1, s * 1.80, z1), (x + a0, s * 1.80, z0)], .05, "paint2", .010, Z * .4 + X * (a0 + a1)) for a0, z0, a1, z1 in ((-.86, 1.02, -.62, 1.40), (.62, 1.40, .86, 1.02))]
        hose([(.55, s * .74, 1.32), (.10, s * .82, 1.10), (-.60, s * .82, 1.06), (-1.05, s * .74, 1.30)], .036); hose([(.55, s * .74, 1.24), (.05, s * .80, .98), (-.55, s * .80, .96), (-1.05, s * .74, 1.22)], .022, "copper")
        lamp((-3.03, s * 1.08, 1.70), .30, .07, "EmitRed", -X); lamp((-.25, s * 1.785, 1.74), .34, .035, "EmitCoil", Y * s)
        # 앞뒤 받침팔이 물리는 굵은 마디
        for x, y in ((1.98, 1.02), (-2.82, 1.00)): drum((x, s * y, 1.60), Z, .23, .44, "gun", "dark", 26, .014)
        # 붐 축받이
        for e in (-1, 1): slab((1.02, s * .42 + e * .13, 1.86), X, Z, [(-.42, -.30), (.42, -.30), (.24, .22), (.12, .34), (-.12, .34), (-.24, .22)], .06, "gun", .012, True, .016, .06)
    box((-2.2, 0, .92), (.30, 1.0, .22), .03, m="gun"); box((-1.2, 0, .90), (.22, 1.0, .18), .03, m="gun")
    # 띠 홈통: 앞의 목구멍에서 뒤 위로 빠져나간다
    a, b = V((2.05, 0, .52)), V((-4.10, 0, 2.62)); d = (b - a).normalized(); n = Y.cross(d); n = n if n.z > 0 else -n; Ln = (b - a).length; mid = (a + b) / 2
    for s in S1: slab(mid + Y * s * .40, d, n, [(-Ln / 2, -.14), (Ln / 2 + .04, -.14), (Ln / 2 + .10, .02), (Ln / 2 - .04, .20), (Ln / 2 - 1.75, .30), (-Ln / 2 + .3, .24), (-Ln / 2, .16)], .055, "shell", .014, True); [box(mid + d * (Ln * (k / 9 - .5)) + Y * s * .442 + n * .04, (.09, .05, .30), .008, (0, math.atan2(d.z, -d.x), 0), m="dark") for k in range(5, 10)]
    slab(mid - n * .07, d, Y, rect(Ln, .76, .01), .035, "dark", 0, True); [cyl(p - Y * .43, p + Y * .43, .105, 20, .006, m="gun") for p in (a, b)]; [bar((-2.75, s * .40, 1.5), (-3.45, s * .40, 2.30), .05, .07, "gun") for s in S1]; pan([(-4.12, -.44, 2.86), (-4.12, .44, 2.86), (-4.48, .36, 2.60), (-4.48, -.36, 2.60)], .04, "paint2", .010, Z - X); lamp((-4.05, 0, 2.98), .34, .05, "EmitAmber", -X)
    # 긁어 모으는 앞치마
    pan(chop([(1.90, -1.02, .46), (1.90, 1.02, .46), (3.02, 1.36, .10), (3.02, -1.36, .10)], .12), .07, "gun", .014, Z); [pan([(1.90, s * 1.00, .48), (3.00, s * 1.36, .14), (2.86, s * 1.42, .46), (1.92, s * 1.08, .90)], .05, "shell", .012, Y * s) for s in S1]; [bar((3.02, y - .10, .12), (3.02, y + .10, .12), .035, .05, "steel", X) for y in (-1.1, -.66, -.22, .22, .66, 1.1)]; [ram((1.95, s * .72, 1.05), (2.45, s * .78, .42), .05, .55) for s in S1]
    # 오른쪽 등: 동력부. 큰 방열판과 자기 고리 통
    loft([(-2.62, .40, .30, .12, -1.14, 2.32), (-2.40, .54, .46, .16, -1.14, 2.44), (.45, .54, .50, .16, -1.14, 2.48), (.95, .42, .36, .14, -1.12, 2.36)], "shell", .024, "x"); grille((-1.75, -1.14, 2.93), X, Y, 1.05, .70, 11, .04); slab((-.45, -1.14, 2.95), X, Y, rect(1.05, .78, .12), .05, "paint2", .014, bolts=.020, inset=.08); grille((-1.2, -1.70, 2.46), X, Z, 1.6, .50, 7, .045); lamp((.15, -1.70, 2.55), .40, .04, "EmitCoil", -Y); q = V((-.45, -1.14, 3.08)); cyl(q - X * .52, q + X * .52, .20, 24, .01, m="dark"); [lathe(q + X * e, X, [(.19, -.05), (.25, -.05), (.25, .05), (.19, .05)], "gun", 24, .005) for e in (-.42, -.14, .14, .42)]; [lathe(q + X * e, X, [(.19, -.04), (.215, -.04), (.215, .04), (.19, .04)], "EmitCoil", 24) for e in (-.28, .28)]
    for x in (-2.15, -1.95): cyl((x, -.80, 2.84), (x, -.80, 3.34), .07, 18, .006, m="dark"); cyl((x, -.80, 3.32), (x - .10, -.80, 3.46), .062, 18, .004, m="steel")
    # 왼쪽 등 뒤: 연장통과 물통
    loft([(-2.62, .38, .24, .08, 1.14, 2.22), (-2.50, .46, .30, .10, 1.14, 2.28), (-1.62, .46, .30, .10, 1.14, 2.28), (-1.50, .38, .24, .08, 1.14, 2.22)], "paint2", .016, "x"); [box((x, 1.14, 2.30), (.07, .98, .62), .02, m="dark") for x in (-2.30, -1.82)]; [cyl((x, 1.14, 2.02), (x, 1.14, 2.88), .17, 22, .03, m="orange" if x < -1.1 else "shell") for x in (-1.22, -.82)]; [lathe((x, 1.14, z), Z, [(.165, -.03), (.19, -.03), (.19, .03), (.165, .03)], "dark", 22) for x in (-1.22, -.82) for z in (2.2, 2.68)]
    # 옆 발판과 사다리, 난간
    box((.72, 2.00, 1.96), (2.55, .44, .06), .014, m="gun"); [box((-.45 + .16 * k, 2.00, 1.994), (.05, .40, .012), 0, m="rubber") for k in range(15)]; [bar((x, 1.70, 1.55), (x, 2.12, 1.92), .035, .05, "dark") for x in (-.42, .70, 1.80)]; ladder((-.25, 2.24, 2.0), (-.25, 2.30, .28), .46, 5); [hose([(x, 2.24, 1.98), (x, 2.25, 2.95), (x, 2.05, 3.02), (x, 1.90, 2.90)] if 0 else [(x, 2.23, 1.95), (x, 2.24, 2.5), (x, 2.22, 2.96), (x, 1.98, 2.98), (x, 1.96, 2.0)], .018, "steel") for x in (-.52, .02)]; hose([(1.92, 2.18, 1.98), (1.92, 2.19, 2.80), (1.80, 2.19, 2.92), (1.30, 2.19, 2.92), (1.18, 2.19, 2.80), (1.18, 2.18, 1.98)], .018, "steel")
    # 조종실: 왼쪽 앞의 각진 유리 고치
    k0 = len(sk.OBJ); S = [(.02, [(.46, 1.98), (.56, 2.12), (.60, 2.78), (.44, 3.50)]), (.22, [(.48, 1.96), (.60, 2.10), (.63, 2.78), (.46, 3.58)]), (1.06, [(.48, 1.96), (.60, 2.10), (.63, 2.72), (.46, 3.54)]), (1.88, [(.34, 2.02), (.44, 2.14), (.46, 2.50), (.32, 2.70)])]; h = Hull(S, .055, 2.06)
    h.build("shell", "dark", {(1, 1), (1, 2), (1, 4), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5)}); pan([(.03, y, z) for y, z in h.o[0]], .05, "dark", .012, -X); pan([(1.87, y, z) for y, z in h.o[3]], .05, "shell", .014, X); h.pane(1, 4, .032, both=False); h.pane(2, 2, .032); h.pane(2, 3, .036, split=1); h.pane(2, 1, .032); h.skin(1, 5, "paint2", .03, .04, .07, bolts=.014, both=False); h.skin(1, 3, "paint2", .03, .05, .07); h.skin(0, 1, "shell", .025, .012, .012); h.skin(0, 2, "shell", .025, .012, .012)
    [lamp((1.02, s * .30, 3.66), .20, .08) for s in S1]; box((.92, 0, 3.61), (.14, .84, .08), .02, m="dark"); cyl((.40, -.20, 3.60), (.40, -.20, 3.66), .065, 18, .005, m="dark"); cyl((.40, -.20, 3.65), (.40, -.20, 3.76), .048, 18, .008, m="EmitAmber"); lamp((1.935, 0, 2.36), .42, .03, "EmitCoil")
    box((.85, 0, 2.065), (1.6, 1.02, .02), 0, m="rubber"); seat((.62, 0, 2.52), .50); cyl((.62, 0, 2.06), (.62, 0, 2.40), .12, 18, .008, r2=.08, m="gun"); lamp((.6, 0, 3.49), .22, .04, "EmitWhite", V((0, .001, -1)))
    loft([(1.32, .34, .05, .03, 0, 2.50), (1.48, .36, .14, .05, 0, 2.42), (1.80, .30, .16, .05, 0, 2.32)], "dark", .012, "x"); screen((1.355, 0, 2.62), V((-1, 0, .7)), .32, .17); screen((1.10, -.50, 2.95), V((-.8, .7, 0)), .18, .26, "EmitGreen", 5); [slab((1.42, y, 2.14), Y, Z - X, rect(.12, .24, .02), .02, "steel", .003) for y in (-.13, .13)]; [box((.78, s * .37, 2.62), (.44, .13, .09), .018, m="dark") for s in S1]
    shift(k0, at_(0, 1.22, 0)); piece("HullBody", parts)
    k0 = len(sk.OBJ); h.skin(1, 1, "shell", .05, .010, .03, both=False, lift=-.045); h.skin(1, 1, "paint2", .025, .08, .06, both=False, bolts=.013); h.pane(1, 2, .030, both=False); bar((.34, .665, 2.60), (.52, .665, 2.60), .014, .018, "steel"); shift(k0, at_(0, 1.22, 0)); piece("Door", parts, pv, (1.06, 1.84, 2.4), pa, "HullBody")
    for s, nm in ((1, "StickL"), (-1, "StickR")): p = V((.96, 1.22 + s * .37, 2.66)); cyl(p, p + V((.03, 0, .13)), .013, 10, m="steel"); taper(p + V((.028, 0, .11)), p + V((.04, 0, .24)), [(0, .018, .021, .007), (.6, .024, .028, .010), (1, .017, .020, .007)], "rubber", Y, .005); box(p + V((.052, 0, .235)), (.02, .022, .014), 0, m="hazard" if s > 0 else "EmitCoil"); piece(nm, parts, pv, p, pa, "HullBody")
    # 띠 위의 광석: 칸마다 같은 것이 놓여 이음매가 없다
    P = .42; nb = int((Ln - .05) / P); th = math.atan2(d.z, -d.x)
    for k in range(nb): q = a + d * (P * (k + .5)); box(q - n * .02, (.05, .68, .07), .006, (0, th, 0), m="steel"); [rock(q + d * dx + Y * y + n * .06, r, sd, m) for dx, y, r, sd, m in ((.17, -.16, .115, 3, "rock"), (.20, .13, .095, 8, "ore"))]
    slab(mid - n * .045, d, Y, rect(Ln - .1, .70, .01), .02, "rubber", 0, True); piece("Belt", parts, pv, a, pa, "HullBody")
    # 별 모양 긁개 둘
    c = V((2.42, .62, .345)); t = V((.32, 0, 1)).normalized(); u = t.cross(Y).normalized() * -1; cyl(c - t * .02, c + t * .12, .16, 20, .01, m="dark"); cyl(c + t * .10, c + t * .16, .10, 6, .01, m="shell")
    for k in range(5): e = Matrix.Rotation(2 * pi * k / 5, 3, t) @ u; f = t.cross(e); slab(c + t * .04, e, f, [(.10, -.10), (.34, -.09), (.47, .04), (.40, .10), (.28, .02), (.10, .08)], .055, "steel", .010, True)
    o = piece("Star_L", parts, pv, c, pa, "HullBody"); parts.append(twin(o, "Star_R", FLIP, pv, pa, "HullBody"))
    # 붐: 골을 사이에 둔 두 팔이 기어통을 문다
    p, g = V((1.02, 0, 2.06)), V((2.86, 0, 1.52))
    for s in S1:
        A = p + Y * s * .42; B = g + V((-.22, s * .40, 0)); drum(A, Y, .20, .20, "dark", "gun", 28, .014); taper(A, B, [(0, .075, .17, .05), (.45, .085, .22, .06), (1, .09, .20, .06)], "dark", Y, .014); taper(A, B, [(.14, .10, .17, .06, .04), (.36, .115, .24, .08, .03), (.80, .12, .24, .08)], "shell", Y, .018); bar(A.lerp(B, .5) + V((0, -s * .10, .16)), A.lerp(B, .5) + V((0, -s * .42, .16)), .06, .09, "gun"); hose([A + V((.1, -s * .05, .24)), A.lerp(B, .5) + V((0, -s * .10, .36)), B + V((0, -s * .06, .42)), B + V((.22, -s * .14, .38))], .034)
    ax = lambda r0, x0, x1, m, n_=36, b_=.014, r2=None: cyl(g + X * x0, g + X * x1, r0, n_, b_, r2, m); ax(.44, -.36, -.16, "gun"); ax(.62, -.20, .10, "dark"); lathe(g, X, [(.60, -.22), (.70, -.18), (.70, .06), (.60, .10)], "shell", 36, .012); ax(.52, .08, .20, "gun"); [bt(g + V((-.225, cos(2 * pi * k / 10) * .64, sin(2 * pi * k / 10) * .64)), -X, .022) for k in range(10)]
    [taper(g + V((-.05, cos(rad(q)) * .60, sin(rad(q)) * .60)), g + V((.02, cos(rad(q)) * .98, sin(rad(q)) * .98)), [(0, .10, .08, .02), (1, .07, .05, .02)], "gun", X, .010) for q in (52, 128)]; [lamp(g + V((.06, cos(rad(q)) * 1.02, sin(rad(q)) * 1.02)), .26, .12) for q in (52, 128)]
    piece("Boom", parts, pv, p, pa, "HullBody"); [ram2(parts, pv, pa, "Boom" + k, (.62, s * .42, 1.34), (1.98, s * .42, 1.62), .075, "HullBody", "Boom", Y, .58, .02) for k, s in (("L", 1),)]; by = {o.name: o for o in parts}; parts += [twin(by["RamA_BoomL"], "RamA_BoomR", FLIP, pv, pa, "HullBody"), twin(by["RamB_BoomL"], "RamB_BoomR", FLIP, pv, pa, "Boom")]
    # 회전 채굴 머리: 세 갈래 운반체에 원뿔 굴림칼 셋이 달려 서로 거슬러 돈다
    c = g + X * .42; HR = .70; CR = .55; lathe(c, X, [(.10, -.22), (.50, -.22), (.56, -.12), (.44, .06), (.10, .10)], "dark", 36, .010); cyl(c + X * .06, c + X * .50, .27, 6, .03, r2=.15, m="shell"); cyl(c + X * .49, c + X * .60, .13, 20, .02, r2=.07, m="steel"); lathe(c, X, [(.27, .08), (.33, .08), (.33, .14), (.27, .14)], "EmitCoil", 30)
    E = [V((0, cos(rad(90 + 120 * k)), sin(rad(90 + 120 * k)))) for k in range(3)]
    for k, e in enumerate(E):
        f = X.cross(e); q = c + e * HR; taper(c - X * .10, q - X * .08, [(.15, .26, .10, .05), (.55, .19, .10, .05), (1, .24, .09, .05)], "shell", f, .016); cyl(q - X * .19, q - X * .01, .27, 28, .016, m="gun"); [bt(q + (e * cos(2 * pi * j / 6) + f * sin(2 * pi * j / 6)) * .22 - X * .19, -X, .018) for j in range(6)]; g2 = (E[(k + 1) % 3] + e).normalized(); m2 = X.cross(g2)
        taper(c + g2 * .40 - X * .06, c + g2 * .98 - X * .02, [(0, .20, .08, .03), (.6, .16, .07, .03), (1, .30, .05, .02)], "dark", m2, .012); [taper(c + g2 * .98 + m2 * y - X * .02, c + g2 * 1.14 + m2 * y * 1.25 + X * .10, [(0, .05, .045, .012), (1, .028, .015, .005)], "steel", m2, .006) for y in (-.22, 0, .22)]; cyl(c + g2 * .62 + X * .0, c + g2 * .62 + X * .10, .06, 12, .006, r2=.03, m="steel")
    piece("Head", parts, pv, c, pa, "Boom")
    q = c + E[0] * HR; cyl(q - X * .02, q + X * .60, .20, 20, .01, r2=.10, m="dark")
    for j, (r, x0, w, np_) in enumerate(((CR, .02, .17, 12), (CR * .82, .21, .16, 10), (CR * .56, .39, .15, 7))):
        lathe(q, X, [(.12, x0), (r * .80, x0), (r * .84, x0 + w * .3), (r * .74, x0 + w), (.10, x0 + w)], "gun" if j % 2 else "dark", 28, .008)
        for k in range(np_): t_ = 2 * pi * (k + j * .37) / np_; e = V((0, cos(t_), sin(t_))); f = X.cross(e); s_ = (e * .82 + X * .45 + f * .35).normalized(); o_ = q + e * r * .78 + X * (x0 + w * .45); taper(o_ - s_ * .03, o_ + s_ * .10, [(0, .046, .040, .012), (1, .038, .034, .010)], "dark", f, .004); cyl(o_ + s_ * .09, o_ + s_ * .19, .026, 7, r2=.005, m="steel")
    cyl(q + X * .53, q + X * .64, .15, 6, .02, r2=.07, m="steel"); o = piece("Cutter_A", parts, pv, q, pa, "Head")
    for k, nm in ((1, "Cutter_B"), (2, "Cutter_C")): parts.append(twin(o, nm, at_(*c) @ Matrix.Rotation(rad(120 * k), 4, "X") @ at_(*(-c)), pv, pa, "Head"))
    # 굴림 드럼: 비스듬한 날이 감긴 넓은 쇠바퀴
    q = V((DX["F"], DY, R)); lathe(q, Y, [(.40, -DW / 2), (.53, -DW / 2), (.55, -DW / 2 + .04), (.55, DW / 2 - .04), (.53, DW / 2), (.40, DW / 2)], "gun", 40, 0); lathe(q, Y, [(.12, DW / 2 - .16), (.42, DW / 2 - .10), (.42, DW / 2 - .16), (.12, DW / 2 - .22)], "dark", 32); cyl(q - Y * (DW / 2 - .02), q + Y * (DW / 2 - .06), .19, 24, .014, m="dark"); cyl(q + Y * (DW / 2 - .08), q + Y * (DW / 2 + .02), .13, 6, .014, m="shell")
    for k in range(5): t_ = 2 * pi * k / 5; e = V((cos(t_), 0, sin(t_))); taper(q + e * .16 + Y * (DW / 2 - .12), q + e * .43 + Y * (DW / 2 - .06), [(0, .07, .045, .015), (1, .05, .04, .015)], "shell", Y.cross(e), .010); bt(q + e * .30 + Y * (DW / 2 - .055), Y, .018)
    for k in range(16):
        for j in range(2): t0, t1 = (2 * pi * (k + .5 * j + o_) / 16 for o_ in (0, .5)); y0, y1 = (-DW / 2 + .03, -.01) if j == 0 else (.01, DW / 2 - .03); t0, t1 = (t0, t1) if j == 0 else (t1, t0); A, B = (q + V((cos(t_) * .575, y, sin(t_) * .575)) for t_, y in ((t0, y0), (t1, y1))); taper(A, B, [(0, .030, .045, .008), (1, .030, .045, .008)], "dark", (A + B) / 2 - q - Y * ((A + B) / 2 - q).y, 0) if 0 else taper(A, B, [(0, .022, .042, .008), (1, .022, .042, .008)], "steel", Y.cross((A + B) / 2 - q).cross(Y) if 0 else (B - A).cross((A + B) / 2 - q - Y * ((A + B) / 2 - q).y), 0)
    w0 = piece("Wheel_FL", parts, pv, q, pa, "HullBody"); parts += [twin(w0, "Wheel_FR", FLIP, pv, pa, "HullBody"), twin(w0, "Wheel_RL", at_(DX["R"] - DX["F"], 0, 0), pv, pa, "HullBody"), twin(w0, "Wheel_RR", FLIP @ at_(DX["R"] - DX["F"], 0, 0), pv, pa, "HullBody")]
    # 접이 지지대 넷: 접으면 팔은 서고 다리는 팔에 붙는다
    AX = {}
    for nm, H_, K_ in (("FL", V((1.98, 1.02, 1.60)), V((2.62, 2.24, 1.42))), ("RL", V((-2.82, 1.00, 1.60)), V((-3.50, 2.18, 1.42)))):
        d2 = K_ - H_; d2.z = 0; d2 = d2.normalized(); u = Z.cross(d2); AX[nm] = u; AX[nm[0] + "R"] = V((u.x * -1, u.y, 0)); E1 = H_ + d2 * .16; drum(E1, u, .15, .42, "dark", "gun", 24, .012); taper(E1, K_, [(0, .11, .13, .04), (.5, .13, .15, .05), (1, .10, .12, .04)], "dark", u, .012); taper(E1, K_, [(.16, .15, .15, .05, .03), (.40, .17, .18, .06, .03), (.84, .14, .15, .05, .01)], "shell", u, .016); slab(E1.lerp(K_, .55) - d2.cross(u) * .175, d2, u, rect(.40, .20, .04), .02, "hazard", .004, True); piece(f"Rig_{nm}_01", parts, pv, E1, pa, "HullBody")
        drum(K_, u, .15, .36, "gun", "dark", 24, .012); F = V((K_.x, K_.y, 0)); taper(K_ + Z * .12, F + Z * .62, [(0, .13, .13, .04), (.3, .15, .15, .05), (1, .13, .13, .04)], "shell", u, .014); cyl(F + Z * .64, F + Z * .54, .125, 22, .008, m="gun"); [cyl(K_ + d2 * .16 + u * y + Z * .05, K_ + d2 * .16 + u * y - Z * .65, .03, 12, m="copper") for y in (-.07, .07)]; piece(f"Rig_{nm}_02", parts, pv, K_, pa, f"Rig_{nm}_01")
        cyl(F + Z * 1.10, F + Z * .12, .085, 20, .004, m="steel"); band(F, d2, u, offset([(cos(2 * pi * (k + .5) / 8) * .40, sin(2 * pi * (k + .5) / 8) * .40) for k in range(8)], 0), [(0, .0), (0, .05), (.10, .09), (.26, .15)], "gun", .008, True); [taper(F + (d2 * cos(q_) + u * sin(q_)) * .33 + Z * .05, F + (d2 * cos(q_) + u * sin(q_)) * .40 - Z * .05, [(0, .05, .04, .01), (1, .02, .015, .004)], "steel", Z.cross(d2 * cos(q_) + u * sin(q_)), .004) for q_ in (pi * j / 2 + pi / 4 for j in range(4))]; ball(F + Z * .14, .11, (1, 1, .7), "dark"); piece(f"Rig_{nm}_03", parts, pv, F, pa, f"Rig_{nm}_02")
    by = {o.name: o for o in parts}
    for nm in ("FL", "RL"): parts += [twin(by[f"Rig_{nm}_0{j}"], f"Rig_{nm[0]}R_0{j}", FLIP, pv, pa, "HullBody" if j == 1 else f"Rig_{nm[0]}R_0{j - 1}") for j in (1, 2, 3)]
    WH = {n_: tuple(pv[n_]) for n_ in pv if n_.startswith("Wheel")}; RG = ("FL", "FR", "RL", "RR")
    def motion():
        w = W2; v = 1.6; T = round(2 * pi * R / v, 4); c0 = (0, 0, 1.2); st = tuple(d * P)
        rig = lambda L, f, n_=36: {k_: x for r in RG for k_, x in ((f"Rig_{r}_01", turn(L, AX[r], [(t, -a_) for t, a_ in f(r)[0]], n_)), (f"Rig_{r}_02", turn(L, AX[r], f(r)[1], n_)), (f"Rig_{r}_03", dict(pos=[(t, (0, 0, z)) for t, z in f(r)[2]])))}
        FOLD = lambda r: ([(0, 86), (.01, 86)], [(0, 84), (.01, 84)], [(0, .40), (.01, .40)]); dl = dict(FL=0, RR=.35, FR=.7, RL=1.05)
        dep = lambda r: ([(0, 86), (.4 + dl[r], 86), (.55 + dl[r], 89), (2.2 + dl[r], -3), (2.45 + dl[r], 1.5), (2.7 + dl[r], 0)], [(0, 84), (.7 + dl[r], 84), (2.3 + dl[r], -5), (2.6 + dl[r], 2), (2.8 + dl[r], 0)], [(0, .40), (2.8 + dl[r], .40), (3.5 + dl[r], -.02), (3.65 + dl[r], 0)])
        spin3 = lambda L, k_, m_: dict(Head=spin(L, k_, 0), **{"Cutter_" + x: spin(L, -m_, 0) for x in "ABC"}); belt = lambda L, m_: dict(Belt=saw(L, st, m_, "pos")); star = lambda L, k_: {"Star_L": turn(L, t_ax, [(0, 0), (L, 0)], 2) if 0 else dict(rot=dense(L, lambda t: rot(T_, -360 * k_ * t / L), int(24 * k_))["rot"], ease="linear"), "Star_R": dict(rot=dense(L, lambda t: rot(T_, 360 * k_ * t / L), int(24 * k_))["rot"], ease="linear")}; T_ = V((.32, 0, 1)).normalized()
        shake = lambda t: ((.010 * sin(w * 11 * t / 6), .006 * sin(w * 13 * t / 6), .005 * sin(w * 17 * t / 6)), (.22 * sin(w * 9 * t / 6), .30 * sin(w * 13 * t / 6), .16 * sin(w * 7 * t / 6)))
        idle = lambda t: ((0, 0, .003 * sin(w * 2 * t / 4)), (.10 * sin(w * t / 4), .12 * sin(w * 2 * t / 4), 0)); drv = lambda t: ((0, .01 * sin(w * t / T), .015 * sin(w * 2 * t / T)), (.8 * sin(w * t / T), .7 * sin(w * 2 * t / T + 1), 0))
        bP = [(0, O0), (.15, (-.06, 0, .03)), (.7, (.02, .03, -.10)), (1.2, (.04, .06, -.11)), (1.4, (.04, .06, -.09)), (1.7, (.04, .06, -.115)), (3.6, (.04, .06, -.115))]; bQ = [(0, O0), (.15, (2, -2, 1)), (.7, (3, 2.5, -1)), (1.2, (4, 1.6, -2)), (1.4, (3.2, 1.3, -2)), (1.7, (4, 1.6, -2)), (3.6, (4, 1.6, -2))]; e = [(0, 0), (.6, 0), (1.2, 1), (1.4, .85), (1.7, 1)]
        M = dict(Idle=dict(length=4, loop=True, tracks=merge(rolling(4, 40, idle, c0, WH), dict(Boom=RY((0, 0), (2, -.8), (4, 0)), Head=RX((0, 0), (1.8, 5), (4, 0)), StickL=RX((0, 0), (2, 1), (4, 0)))), events=[(1.0, "steam", "Fx"), (3.0, "steam", "Fx")]),
            Drive=dict(length=T, loop=True, tracks=merge(rolling(T, 40, drv, c0, WH, 1), rig(T, FOLD, 1), dict(Boom=RY((0, -17), (T * .3, -18.4), (T * .7, -16.2), (T, -17)))), events=[]),
            Work=dict(length=6, loop=True, tracks=merge(rolling(6, 120, shake, c0, WH), spin3(6, 3, 14), belt(6, 14), star(6, 4), dict(Boom=dict(rot=dense(6, lambda t: rot(Y, -4 * cos(w * t / 6) + .35 * sin(w * 15 * t / 6)), 90)["rot"], ease="linear"), StickR=RY((0, 6), (3, -8), (6, 6)))), events=[(.3, "spark"), (.8, "steam", "Fx"), (1.2, "thud"), (1.9, "spark"), (2.7, "spark"), (3.4, "thud"), (3.8, "steam", "Fx"), (4.4, "spark"), (5.3, "spark")]),
            Start=dict(length=4, loop=False, tracks=merge(rolling(4, 80, lambda t: tuple(tuple(x * bl([(0, 0), (.6, 0), (.8, 2.5), (1.2, .4), (4, .5)], t) for x in y) for y in shake(t)), c0, WH), dict(Boom=RY((0, 0), (1.0, 0), (1.4, 1.2), (2.4, -4.4), (2.8, -4)), Head=dict(rot=[(0, O0), (1.6, O0), (4, (270, 0, 0))]), **{"Cutter_" + x: dict(rot=[(0, O0), (1.2, O0), (4, (-1080, 0, 0))]) for x in "ABC"})), events=[(.05, "beep"), (.7, "steam", "Fx"), (.8, "thud"), (1.3, "beep")]),
            Stop=dict(length=3.4, loop=False, tracks=merge(rolling(3.4, 70, lambda t: tuple(tuple(x * bl([(0, .8), (2, .2), (2.6, 0)], t) for x in y) for y in shake(t)), c0, WH), dict(Boom=RY((0, -4), (1.6, -4), (2.8, .8), (3.1, 0)), Head=dict(rot=[(0, O0), (2.6, (240, 0, 0))]), **{"Cutter_" + x: dict(rot=[(0, O0), (2.3, (-720, 0, 0))]) for x in "ABC"})), events=[(2.4, "steam", "Fx"), (2.9, "thud"), (3.2, "beep")]),
            Open=dict(length=1.8, loop=False, tracks=dict(Door=dict(rot=[(0, O0), (.3, O0), (.45, (0, 0, -3)), (.6, (0, 0, -3)), (1.4, (0, 0, -104)), (1.55, (0, 0, -98)), (1.7, (0, 0, -100))])), events=[(.05, "beep"), (.4, "steam", "Door"), (1.45, "thud", "Door")]),
            Deploy=dict(length=5, loop=False, tracks=merge(rolling(5, 100, lambda t: ((0, 0, -.05 + .062 * bl([(0, 0), (3.2, 0), (4.2, 1)], t) - .012 * bl([(0, 0), (4.2, 0), (4.7, 1)], t)), (.5 * bl([(0, 0), (3.2, 0), (3.5, 1), (4.1, -.6), (4.7, 0)], t), .4 * bl([(0, 0), (3.3, 0), (3.7, 1), (4.3, 0)], t), 0)), c0, WH), rig(5, dep, 60), dict(Boom=RY((0, -17), (1.2, -17), (3.2, 1), (3.5, -.5), (3.8, 0)))), events=[(.05, "beep"), (.5, "steam", "Fx"), (2.3, "thud"), (2.7, "thud"), (3.45, "thud", "Foot"), (3.8, "thud", "Foot"), (4.15, "thud", "Foot"), (4.5, "thud", "Foot"), (4.8, "beep")]),
            Break=dict(length=3.6, loop=False, tracks=merge(rolling(3.6, 80, body(bP, bQ), c0, WH, 0, dict(Wheel_FR=lambda t: ((0, -.12 * bl(e, t), .02 * bl(e, t)), 13 * bl(e, t)))), rig(3.6, lambda r: ([(0, 0), (.6, 0), (1.2, dict(FL=9, FR=38, RL=-3, RR=16)[r])], [(0, 0), (.6, 0), (1.2, dict(FL=-6, FR=-16, RL=4, RR=-4)[r])], [(0, 0), (1.2, dict(FL=.05, FR=.30, RL=0, RR=.22)[r])]), 40), dict(Boom=RY((0, 0), (.15, -7), (.9, 2.0), (1.05, 1.2), (1.3, 2.0)), Head=dict(rot=[(0, O0), (.2, (60, 0, 0)), (.9, (96, 0, 0)), (1.6, (90, 0, 0))]), Cutter_A=dict(rot=[(0, O0), (1.4, (-300, 0, 0))]), Door=K((0, O0), (.7, O0), (1.3, (0, 0, -58)), (1.7, (0, 0, -46)), (2, (0, 0, -50))))), events=[(.02, "flash"), (.1, "spark"), (.9, "thud"), (1.2, "thud"), (1.5, "steam", "Fx"), (2.4, "spark")]))
        for r in RG:                                                                       # 접힌 자세에서 반 바퀴쯤 도는 별은 이음매가 없어야 한다
            pass
        rams(M, [("RamA_BoomL", "RamB_BoomL"), ("RamA_BoomR", "RamB_BoomR")], 60); return M
    def fit(): man("driver", seat_=(.62, 1.22, 2.52), feet=[(1.18, 1.36, 2.08), (1.18, 1.08, 2.08)], hands=[(1.0, 1.59, 2.88), (1.0, .85, 2.88)], lean=3); man("by", stand=(-.25, 2.75, 0), yaw=-90)
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Fx=(-2.10, -.80, 3.55), Seat=(.62, 1.22, 2.52), Eye=(.70, 1.22, 3.33), HandL=(1.0, 1.59, 2.86), HandR=(1.0, .85, 2.86), Exit=(-.25, 2.75, 0), Door=(.6, 1.95, 2.05), Bite=(4.0, 0, .9), Out=(-4.6, 0, 0), Foot=(2.62, 2.24, .1), **{"Wheel_" + n_[-2:]: (pv[n_].x, pv[n_].y, 0) for n_ in WH}), move=dict(HandL="StickL", HandR="StickR", Bite="Boom"), motion=motion, info=dict(wheelRadius=R, driveSpeed=1.6, seats=1, wheels=list(WH), startsFolded=True), size=4096), fit
def chop2(P, c): return [(p.x, p.y) for p in chop([(*q, 0) for q in P], c)]
#</excavator>

#<dropship>
# ==================== 수직 이착륙 수송기 ====================
def dropship():
    pv, pa, parts = {}, {}, []; FL = .95                                                  # 짐칸 바닥 높이
    S = [(-4.35, [(1.15, .62), (1.62, .98), (1.72, 2.45), (1.14, 3.36)]), (-2.10, [(1.12, .56), (1.66, .95), (1.76, 2.42), (1.16, 3.44)]), (.20, [(1.12, .56), (1.66, .95), (1.76, 2.42), (1.16, 3.46)]), (2.30, [(1.06, .58), (1.60, .97), (1.70, 2.38), (1.10, 3.46)]), (3.10, [(.96, .64), (1.46, 1.02), (1.56, 2.30), (1.00, 3.42)]),
         (4.20, [(.84, .78), (1.26, 1.10), (1.34, 2.10), (.86, 3.20)]), (5.40, [(.58, .94), (.92, 1.18), (.98, 1.78), (.66, 2.28)]), (6.55, [(.24, 1.10), (.42, 1.22), (.44, 1.46), (.30, 1.60)])]
    h = Hull(S, .13, FL); glass = {(5, 2), (5, 3), (5, 4), (4, 2), (4, 4)}; h.build("shell", "paint2", glass); pan([(6.54, y, z) for y, z in h.o[7]], .06, "dark", .014, X)
    # 덧댄 장갑: 칸마다 크기와 겹침이 다르다
    for i, k, m, u, v, bo in ((0, 1, "paint2", (.04, .46), (.06, .60), .020), (0, 1, "shell", (.50, .97), (.06, .92), 0), (1, 1, "shell", (.03, .62), (.05, .55), 0), (1, 1, "paint2", (.66, .97), (.05, .93), .020), (2, 1, "shell", (.03, .55), (.04, .60), 0), (2, 1, "paint2", (.58, .97), (.06, .92), .020), (3, 1, "shell", (.10, .92), (.06, .94), 0), (4, 1, "paint2", (.05, .95), (.08, .66), .018), (5, 1, "shell", (.06, .72), (.10, .92), 0), (6, 1, "paint2", (.04, .60), (.08, .92), 0), (0, 2, "shell", (.05, .95), (.30, .95), 0), (1, 2, "paint2", (.05, .50), (.42, .95), .020), (2, 2, "shell", (.30, .95), (.42, .95), 0), (3, 2, "paint2", (.06, .94), (.20, .92), .018)): h.skin(i, k, m, .045, .02, .10, u, v, bo)
    for i, u, m in ((0, (.05, .95), "paint2"), (1, (.05, .48), "shell"), (1, (.52, .95), "paint2"), (2, (.05, .95), "shell"), (3, (.08, .92), "paint2")): h.skin(i, 3, m, .04, .05, .14, u, (.06, .94))
    for i in (0, 1, 2, 3): h.skin(i, 0, "dark", .05, .04, .08); h.skin(i, 7, "gun", .04, .10, .15)
    h.pane(5, 2, .045); h.pane(5, 3, .05, split=2); h.pane(4, 2, .045, u=(.10, .97), v=(.05, .90)); [h.skin(4, 2, "dark", .02, 0, .0, u, v) for u, v in (((0, .10), (0, 1)), ((.10, 1), (.90, 1)), ((.97, 1), (0, .9)), ((.10, .97), (0, .05)))]; h.skin(6, 3, "shell", .05, .03, .08); h.skin(6, 2, "shell", .03, .02, .05); h.skin(4, 3, "shell", .06, .04, .12, bolts=.02)
    # 등: 긴 동력 등마루, 공기 구멍, 자기 고리
    loft([(-5.9, .22, .10, .06, 0, 3.52), (-4.9, .42, .20, .10, 0, 3.56), (-3.2, .52, .26, .12, 0, 3.66), (1.2, .52, .26, .12, 0, 3.68), (2.2, .36, .16, .08, 0, 3.58), (2.7, .26, .06, .04, 0, 3.50)], "dark", .02, "x"); loft([(-3.0, .56, .10, .07, 0, 3.90), (-1.3, .58, .12, .08, 0, 3.92), (-1.1, .50, .08, .05, 0, 3.88)], "shell", .02, "x"); loft([(.10, .50, .08, .05, 0, 3.88), (.30, .58, .12, .08, 0, 3.92), (1.7, .44, .10, .06, 0, 3.82), (2.3, .28, .05, .03, 0, 3.72)], "paint2", .02, "x")
    q = V((-.5, 0, 3.80)); cyl(q - X * .62, q + X * .62, .30, 28, .01, m="dark"); [lathe(q + X * e, X, [(.29, -.06), (.37, -.06), (.37, .06), (.29, .06)], "gun", 28, .006) for e in (-.42, -.14, .14, .42)]; [lathe(q + X * e, X, [(.29, -.05), (.325, -.05), (.325, .05), (.29, .05)], "EmitCoil", 28) for e in (-.28, 0, .28)]
    for s in S1: slab((1.95, s * .40, 3.78), Y, Z, [(-.12, -.10), (.12, -.10), (.10, .10), (-.10, .10)], .02, "rubber", 0); hose([(-1.2, s * .45, 3.62), (-.9, s * .62, 3.52), (-.1, s * .62, 3.52), (.25, s * .46, 3.66)], .04); hose([(-3.6, s * .58, 3.50), (-3.9, s * .95, 3.40), (-3.6, s * 1.35, 3.10)], .045, "copper")
    # 꼬리: 경사문 위로 뻗은 보, 옆볼, 벌어진 꼬리날개
    loft([(-4.30, 1.20, .16, .10, 0, 3.24), (-5.6, .95, .16, .10, 0, 3.36), (-6.8, .55, .13, .08, 0, 3.52), (-7.35, .34, .08, .05, 0, 3.60)], "shell", .024, "x"); loft([(-4.34, .98, .05, .03, 0, 3.05), (-5.5, .90, .05, .03, 0, 3.17)], "dark", .010, "x")
    for s in S1:
        slab((0, s * 1.50, 0), X * -s, Z, [(a * -s, b) for a, b in ((-4.33, .92), (-4.33, 3.32), (-5.75, 3.42), (-5.52, 3.02))], .13, "shell", .018, True); slab((0, s * 1.575, 0), X * -s, Z, [(a * -s, b) for a, b in ((-4.44, 1.55), (-4.44, 3.10), (-5.35, 3.18), (-5.22, 2.90))], .035, "paint2", .012, bolts=.018, inset=.08); taper((-5.9, s * .62, 3.44), (-7.15, s * 1.78, 4.42), [(0, .055, .62, .04), (.5, .045, .48, .03, .10), (1, .025, .28, .02, .22)], "shell", V((-.5, s * -.7, .75)).cross(V((-1.25, s * 1.16, .98))), .016) if 0 else None
        P = [(-5.25, s * .70, 3.50), (-6.95, s * .48, 3.58), (-7.45, s * 1.62, 4.62), (-6.75, s * 1.70, 4.66)]; pan(P, .09, "shell", .02, Y * s); P2 = [V(P[0]).lerp(V(P[3]), .12).lerp(V(P[1]), .10), V(P[1]).lerp(V(P[2]), .12).lerp(V(P[0]), .30), V(P[2]).lerp(V(P[1]), .30).lerp(V(P[3]), .4), V(P[3]).lerp(V(P[0]), .28)]; pan(P2, .03, "paint2", .010, Y * s, .018, .08, .09); bar(P[1], P[2], .05, .07, "dark"); lamp(V(P[2]) + V((-.03, 0, .02)), .05, .14, "EmitRed", -X); lamp((-7.36, s * .18, 3.60), .14, .06, "EmitCoil", -X)
    # 어깨보: 앞뒤 엔진을 잇는 굵은 옆구리. 다리가 이 속으로 접힌다
    for s in S1:
        loft([(-4.45, .14, .14, .05, s * 1.98, 2.88), (-4.10, .24, .27, .09, s * 2.02, 2.86), (-2.6, .27, .30, .10, s * 2.05, 2.84), (1.9, .25, .28, .10, s * 2.02, 2.72), (3.05, .20, .22, .08, s * 1.90, 2.60), (3.55, .10, .10, .04, s * 1.76, 2.56)], "shell", .022, "x")
        for x0, x1, m in ((-2.35, -.95, "paint2"), (-.80, .85, "shell"), (1.0, 1.75, "paint2")): slab((0, s * 2.30, 0), X * -s, Z, [(a * -s, b) for a, b in chop2(((x0, 2.62), (x1, 2.60), (x1, 2.96), (x0, 2.98)), .07)], .045, m, .012, bolts=.018, inset=.06)
        for x, w in ((-3.35, .42), (-1.2, .20), (.6, .20), (2.45, .36)): taper((x, s * 1.53, 2.78), (x, s * 1.95, 2.80), [(0, w, .26, .08), (1, w * .9, .22, .07)], "dark", X, .016)
        lamp((.05, s * 2.35, 2.79), .60, .045, "EmitCoil", Y * s); lamp((3.56, s * 1.77, 2.57), .10, .07, "EmitGreen" if s < 0 else "EmitRed", X); [box((x, s * 2.02, 2.60), (.34, .30, .12), .02, m="gun") for x in (1.35, -2.55)]
        # 자세 잡는 작은 분사구
        for x, z in ((5.05, 1.42), (-4.1, 1.30)): y = 1.02 if x > 0 else 1.70; box((x, s * y, z), (.34, .16, .30), .03, m="dark"); [cyl((x + e * .08, s * (y + .06), z), (x + e * .08, s * (y + .12), z), .05, 14, r2=.065, m="gun") for e in (-1, 1)]
    # 코: 감지기 턱과 등
    loft([(4.6, .40, .10, .06, 0, .90), (5.6, .40, .17, .08, 0, .96), (6.25, .28, .14, .07, 0, 1.06), (6.42, .18, .08, .04, 0, 1.08)], "dark", .016, "x"); lens((6.46, 0, 1.08), .075); [lens((6.33, s * .19, 1.06), .040) for s in S1]; [lamp((6.05, s * .55, 1.42), .20, .08, "EmitWhite", V((1, s * .45, 0))) for s in S1]; lamp((6.61, 0, 1.36), .34, .03, "EmitCoil"); cyl((5.9, .30, 1.95), (7.0, .30, 1.92), .018, 8, r2=.010, m="gun"); cyl((5.8, -.32, 1.98), (6.6, -.32, 1.96), .014, 8, r2=.008, m="gun")
    # 짐칸 안: 바닥 굴림판, 벽 갈비, 레일, 등
    box((-.60, 0, FL + .012), (7.3, 2.3, .03), 0, m="gun")
    for y in (-.62, 0, .62): box((-.80, y, FL + .032), (6.7, .16, .016), .003, m="steel"); [box((-4.0 + .52 * k, y, FL + .043), (.05, .13, .010), 0, m="rubber") for k in range(13)]
    for s in S1: box((-.80, s * .97, FL + .03), (6.8, .05, .014), 0, m="hazard"); [ring((x, s * .32, FL + .045), Z, .05, .010, 14, m="steel") for x in (-3.3, -1.6, .1, 1.8)]
    for x in (-4.12, -3.0, -1.88, -.76, .36, 1.48, 2.46):                                 # 안쪽 갈비뼈
        r = [V((x, y * .985, z)) for y, z in h.i[1 if x < 1.6 else 3]][1:7]; [bar(p, q_, .045, .055, "gun", X) for p, q_ in zip(r, r[1:])]
    for s in S1:
        for x0, x1, m in ((-2.95, -1.93, "paint2"), (-1.83, -.81, "paint2"), (-.71, .31, "paint2")): slab((0, s * 1.545, 0), X * s, Z, [(a * s, b) for a, b in chop2(((x0, 1.72), (x1, 1.72), (x1, 2.36), (x0, 2.36)), .06)], .03, m, .006)
        cyl((-4.0, s * .92, 2.98), (2.3, s * .92, 2.98), .035, 12, m="steel"); lamp((-2.4, s * .55, 3.27), 1.3, .06, "EmitWhite", V((0, .001, -1))); lamp((.4, s * .55, 3.27), 1.3, .06, "EmitWhite", V((0, .001, -1))); [hose([(-4.0, s * y, 3.08), (-1.5, s * (y + .02), 3.10), (1.0, s * y, 3.08), (2.3, s * y, 3.10)], r_, m) for y, r_, m in ((1.08, .035, "rubber"), (1.16, .022, "copper"))]
        for k in range(3):                                                                # 벽에 붙은 접이 좌석
            x = -2.45 + 1.12 * k; box((x, s * 1.26, 1.42), (.46, .44, .07), .02, m="fabric"); slab((x, s * 1.50, 1.80), X * s, Z, rect(.46, .66, .06), .07, "fabric", .02, True); box((x, s * 1.46, 2.22), (.26, .10, .16), .03, m="fabric"); bar((x - .19, s * 1.10, 1.40), (x - .19, s * 1.50, 1.14), .014, .02, "gun"); bar((x + .19, s * 1.10, 1.40), (x + .19, s * 1.50, 1.14), .014, .02, "gun"); hose([(x - .14, s * 1.42, 2.12), (x - .10, s * 1.36, 1.8), (x - .04, s * 1.30, 1.47)], .014, "hazard")
        box((1.92, s * 1.34, 1.48), (.70, .42, 1.02), .03, m="paint2"); [slab((1.92, s * 1.125, z), X * s, Z, rect(.60, .28, .03), .02, "dark", .005) for z in (1.22, 1.54, 1.86)]
    # 칸막이와 조종석으로 올라가는 턱
    for s in S1: pan([(2.62, s * .42, FL), (2.62, s * 1.46, FL), (2.62, s * 1.52, 2.30), (2.62, s * 1.0, 3.26), (2.62, s * .42, 3.26)], .08, "paint2", .010, -X); bar((2.60, s * .43, 1.0), (2.60, s * .43, 3.06), .035, .07, "dark")
    pan([(2.62, -.42, 3.04), (2.62, .42, 3.04), (2.62, .42, 3.26), (2.62, -.42, 3.26)], .08, "dark", .008, -X); lamp((2.52, 0, 3.14), .40, .035, "EmitGreen", -X); box((3.95, 0, 1.10), (2.6, 1.9, .30), .01, m="dark"); box((3.95, 0, 1.257), (2.5, 1.7, .012), 0, m="rubber"); box((2.62, 0, 1.03), (.28, .8, .15), .012, m="gun"); screen((2.52, .98, 2.10), -X, .34, .24, "EmitGreen", 5)
    CF = 1.26                                                                              # 조종석 바닥
    for s in S1: seat((4.02, s * .50, CF + .47), .50); cyl((4.02, s * .50, CF), (4.02, s * .50, CF + .36), .12, 18, .008, r2=.08, m="gun"); [slab((4.80, s * .50 + y, CF + .09), Y, Z - X, rect(.13, .24, .02), .02, "steel", .003) for y in (-.13, .13)]
    loft([(4.62, .92, .05, .03, 0, 2.02), (4.80, .92, .18, .06, 0, 1.94), (5.25, .74, .26, .08, 0, 1.78)], "dark", .016, "x"); box((4.35, 0, 1.62), (.95, .24, .72), .03, m="dark"); n = V((-1, 0, .7)); [screen((4.665, s * .50, 2.13), n, .36, .19) for s in S1]; screen((4.655, 0, 2.14), n, .30, .19, "EmitGreen", 5); [screen((4.70, s * .84, 2.12), n + Y * -s * .8, .20, .16, "EmitAmber", 3) for s in S1]
    for k in range(4): bar((4.12 + .12 * k, .0, 1.98), (4.15 + .12 * k, .0, 2.10), .010, .010, "steel"); ball((4.152 + .12 * k, 0, 2.115), .024, m="hazard" if k == 3 else "rubber")
    [box((4.05 + .07 * k, s * .085, 1.985), (.04, .03, .014), .002, m=("steel", "EmitCoil", "hazard", "steel", "rubber")[(k * 2 + (s > 0)) % 5]) for k in range(8) for s in S1]; box((3.75, 0, 3.10), (.80, .62, .12), .03, m="dark"); [box((3.50 + .10 * k, y, 3.03), (.05, .05, .02), .003, m=("steel", "rubber", "EmitAmber")[(k + j) % 3]) for k in range(6) for j, y in enumerate((-.18, 0, .18))]
    # 경사문 축과 안쪽 피스톤 받침
    cyl((-4.42, -1.42, .96), (-4.42, 1.42, .96), .07, 18, .006, m="steel"); box((-4.24, 0, .82), (.26, 2.5, .20), .02, m="gun"); piece("HullBody", parts)
    # 경사문: 닫으면 꼬리 밑을 막고, 열면 21도 비탈
    a, b = V((-4.42, 0, .96)), V((-5.52, 0, 3.04)); d = (b - a).normalized(); n = V((d.z, 0, -d.x)); L_ = (b - a).length; w = 1.40; m_ = a.lerp(b, .5)
    slab(m_ + n * .035, Y, d, chop2(((-w, -L_ / 2), (w, -L_ / 2), (w * .94, L_ / 2), (-w * .94, L_ / 2)), .10), .07, "gun", .012); [slab(m_ + n * .085 + d * (L_ * ((k + .5) / 11 - .5)), Y, d, rect(2.30, .07, .012), .022, "rubber", .003) for k in range(11)]; [slab(m_ + n * .08 + Y * s * 1.28, Y, d, rect(.09, L_ * .95, .02), .07, "dark", .008) for s in S1]
    slab(m_ - n * .0, -Y, d, chop2(((-w * .92, -L_ * .46), (w * .92, -L_ * .46), (w * .86, L_ * .46), (-w * .86, L_ * .46)), .16), .06, "shell", .018, bolts=.022, inset=.12); [slab(m_ - n * .06 + Y * y + d * .1, -Y, d, rect(.95, 1.30, .14), .035, "paint2", .012) for y in (-.62, .62)]; slab(b - d * .10 - n * .07, -Y, d, rect(1.6, .07, .01), .02, "hazard", .003); bar(b + n * .03 - Y * 1.28, b + n * .03 + Y * 1.28, .05, .05, "steel"); piece("Ramp", parts, pv, a, pa, "HullBody")
    ram2(parts, pv, pa, "RampL", (-4.52, 1.34, 2.75), a.lerp(b, .66) + Y * 1.34 + n * .10, .048, "HullBody", "Ramp", Y, .60, .02); by = {o.name: o for o in parts}; parts += [twin(by["RamA_RampL"], "RamA_RampR", FLIP, pv, pa, "HullBody"), twin(by["RamB_RampL"], "RamB_RampR", FLIP, pv, pa, "Ramp")]
    # 조종간
    for s, nm in ((1, "YokeL"), (-1, "YokeR")):
        c = V((4.68, s * .50, 1.86)); cyl(c, c + V((-.18, 0, .12)), .032, 14, .004, m="dark"); box(c + V((-.20, 0, .14)), (.07, .18, .06), .014, m="gun")
        for e in S1: bar(c + V((-.20, e * .07, .14)), c + V((-.21, e * .17, .16)), .016, .02, "gun"); taper(c + V((-.205, e * .18, .09)), c + V((-.23, e * .18, .25)), [(0, .018, .021, .007), (.5, .023, .026, .009), (1, .016, .020, .007)], "rubber", Y, .004); box(c + V((-.245, e * .18, .24)), (.02, .022, .014), 0, m="hazard" if e < 0 else "EmitCoil")
        piece(nm, parts, pv, c, pa, "HullBody")
    # 엔진: 고리 셋이 드러난 굵은 통. 앞은 빨아들이는 날, 뒤는 겹겹이 좁아지는 분사구
    def pod(nm, c, k, y0):
        c = V(c); g = lambda x, r=0: c + X * x * k; r_ = lambda L: [(a_ * k, b_ * k) for a_, b_ in L]
        cyl(g(-.95), g(.95), .44 * k, 32, .01, m="dark"); lathe(c, X, r_([(.45, .98), (.50, .60), (.60, .58), (.66, .72), (.63, 1.10), (.55, 1.20), (.48, 1.12)]), "shell", 36, .012); lathe(c, X, r_([(.42, .60), (.64, .52), (.64, .60), (.42, .68)]), "dark", 36)
        for j in range(11): t_ = 2 * pi * j / 11; e = V((0, cos(t_), sin(t_))); taper(g(.99) + e * .14 * k, g(.90) + e * .49 * k, [(0, .012 * k, .05 * k, .003), (1, .014 * k, .085 * k, .004)], "steel", (X * .8 + X.cross(e) * .7).cross(e), 0)
        cyl(g(.88), g(1.16), .16 * k, 20, .02, r2=.05 * k, m="gun")
        for x in (-.08, .16, .40): lathe(g(x), X, r_([(.42, -.075), (.60, -.075), (.63, -.03), (.63, .03), (.60, .075), (.42, .075)]), "gun", 36, .008)
        for x in (.04, .28): lathe(g(x), X, r_([(.42, -.05), (.515, -.05), (.515, .05), (.42, .05)]), "EmitCoil", 36)
        o_ = [(cos(2 * pi * (j + .5) / 10) * .66 * k, sin(2 * pi * (j + .5) / 10) * .66 * k) for j in range(10)]; band(g(-.62), Y, Z, o_, r_([(.0, .10), (.05, .44), (.20, .46), (.20, -.30), (.06, -.30), (.0, -.12)]), "shell", .014); [pan(chop([V((c.x + x * k, c.y + y * k * .985, c.z + z * k * .985)) for x, y, z in ((-.70, *a_), (-.24, *a_), (-.24, *b_), (-.70, *b_))], .05), .035 * k, "paint2", .010, V((0, a_[0] + b_[0], a_[1] + b_[1])), .015, .06) for a_, b_ in (((cos(2 * pi * (j + .62) / 10) * .655, sin(2 * pi * (j + .62) / 10) * .655), (cos(2 * pi * (j + 1.38) / 10) * .655, sin(2 * pi * (j + 1.38) / 10) * .655)) for j in (0, 2, 5, 7))]
        for j in range(4): R0 = .56 - .055 * j; lathe(g(-.90 - .11 * j), X, r_([(R0 - .06, .06), (R0, .06), (R0 - .025, -.075), (R0 - .075, -.06)]), "gun" if j % 2 else "dark", 32, .005)
        lathe(g(-1.0), X, r_([(.02, -.02), (.36, -.02), (.36, .03), (.02, .03)]), "EmitCoil", 28); [taper(g(-.96) + e * .10 * k, g(-1.10) + e * .36 * k, [(0, .015, .05 * k, .004), (1, .012, .03 * k, .003)], "dark", X.cross(e), 0) for e in (V((0, cos(pi * j / 3), sin(pi * j / 3))) for j in range(6))]
        drum(c - Y * .74 * k, Y, .27 * k, .26 * k, "gun", "dark", 28, .014); [box(g(x) - Y * .60 * k, (.16 * k, .22 * k, .40 * k), .03, m="gun") for x in (-.20, .22)]; slab(g(.80) + Z * .665 * k, X, Y, rect(.24 * k, .10 * k, .02), .014, "hazard", .003); hose([c + V((-.1 * k, -.66 * k, .24 * k)), c + V((-.30 * k, -.62 * k, .42 * k)), c + V((-.50 * k, -.40 * k, .62 * k))], .028 * k); return piece("Pod_" + nm, parts, pv, c, pa, "HullBody")
    PC = dict(FL=(2.45, 3.02, 2.72), RL=(-3.35, 3.22, 2.86)); K2 = 1.18; o = pod("FL", PC["FL"], 1, 0); parts.append(twin(o, "Pod_FR", FLIP, pv, pa, "HullBody")); M = at_(*PC["RL"]) @ Matrix.Scale(K2, 4) @ at_(*(-V(PC["FL"]))); parts += [twin(o, "Pod_RL", M, pv, pa, "HullBody"), twin(o, "Pod_RR", FLIP @ M, pv, pa, "HullBody")]
    # 착륙 다리: 어깨보에서 내려오는 팔과 발. 접으면 어깨보 밑에 눕는다
    q, f = V((1.35, 2.04, 2.58)), V((1.55, 2.30, 0)); drum(q, Y, .15, .30, "gun", "dark", 24, .012); taper(q, q.lerp(f, .62), [(0, .10, .14, .04), (.3, .13, .16, .05), (1, .10, .12, .04)], "shell", Y, .014); cyl(q.lerp(f, .58), q.lerp(f, .93), .062, 18, .004, m="steel"); cyl(q.lerp(f, .58), q.lerp(f, .65), .10, 20, .006, m="gun"); hose([q + V((.13, .06, -.2)), q.lerp(f, .4) + V((.19, .04, 0)), q.lerp(f, .85) + V((.10, 0, 0))], .018); u = V((.2, .26, -2.58)).normalized()
    ball(f + Z * .16, .10, (1, 1, .8), "dark"); loft([(.0, .36, .22, .10, f.x, f.y), (.05, .36, .22, .10, f.x, f.y), (.11, .22, .13, .06, f.x, f.y), (.15, .12, .09, .03, f.x, f.y)], "gun", .010); [taper(f + V((x, 0, .09)), q.lerp(f, .80), [(0, .03, .03, .01), (1, .025, .025, .01)], "dark", Y, .005) for x in (-.26, .26)]; o = piece("Gear_FL", parts, pv, q, pa, "HullBody"); parts.append(twin(o, "Gear_FR", FLIP, pv, pa, "HullBody"))
    M = at_(-1.20, 0, 0) @ Matrix.Diagonal((-1, 1, 1, 1)); parts += [twin(o, "Gear_RL", M, pv, pa, "HullBody"), twin(o, "Gear_RR", FLIP @ M, pv, pa, "HullBody")]
    PD = ("FL", "FR", "RL", "RR")
    def motion():
        w = W2; c0 = (0, 0, 2.0); UP = 90                                                  # 앞(+X)을 위로 세운다 = -90도
        pods = lambda f: {"Pod_" + k: f(k) for k in PD}; dl = dict(FL=0, FR=.18, RL=.42, RR=.62); ph = dict(FL=0, FR=1.7, RL=3.1, RR=4.6)
        idle = lambda t: ((.004 * sin(w * 8 * t / 4), 0, .012 + .006 * sin(w * 2 * t / 4)), (.12 * sin(w * 7 * t / 4), .10 * sin(w * 5 * t / 4 + 1), 0)); H = 3.0
        fly = lambda t: ((.05 * sin(w * t / 6), .08 * sin(w * t / 6 + 1), H + .10 * sin(w * 2 * t / 6)), (1.6 * sin(w * t / 6), -1.2 + .8 * sin(w * 2 * t / 6 + .5), .9 * sin(w * t / 6 + 2)))
        gear = lambda f: {"Gear_" + k: RY(*[(t, a_ * (1 if k[0] == "F" else -1)) for t, a_ in f(k)]) for k in PD}; UPG = 97
        ramp = [(0, 0), (.5, 0), (.62, -3), (.9, -3), (3.0, -85), (3.25, -87.4), (3.5, -86.6), (4, -86.6)]
        bP = [(0, O0), (.18, (-.05, .05, .10)), (.6, (.05, -.05, -.10)), (1.1, (.10, -.14, -.42)), (1.32, (.10, -.14, -.36)), (1.6, (.10, -.15, -.43)), (4, (.10, -.15, -.43))]; bQ = [(0, O0), (.18, (-3, -2, 1)), (.6, (3, 2.0, 0)), (1.1, (8.5, 4.8, -2)), (1.32, (7.2, 4.2, -2)), (1.6, (8.6, 4.9, -2)), (4, (8.6, 4.9, -2))]
        M = dict(Idle=dict(length=4, loop=True, tracks=merge(rolling(4, 80, idle, c0, {}), pods(lambda k: dense(4, lambda t: rot(Y, -UP + 1.4 * sin(w * t / 4 + ph[k])), 24))), events=[(.4, "steam", "Fx"), (2.4, "steam", "Fx2")]),
            Work=dict(length=6, loop=True, tracks=merge(rolling(6, 90, fly, c0, {}), pods(lambda k: dense(6, lambda t: rot(Y, -UP + 9 + (5 * sin(w * t / 6 + ph[k]) + 2.0 * sin(w * 3 * t / 6 + ph[k]))), 48)), gear(lambda k: [(0, UPG), (.01, UPG)]), dict(YokeL=K((0, O0), (1.5, (3, 4, 0)), (4, (-4, -3, 0)), (6, O0)), YokeR=K((0, O0), (1.5, (3, 4, 0)), (4, (-4, -3, 0)), (6, O0)))), events=[]),
            Start=dict(length=5, loop=False, tracks=merge(rolling(5, 100, lambda t: tuple(tuple(x * bl([(0, 0), (3.2, 0), (4.4, 1)], t) + y for x, y in zip(p_, e_)) for p_, e_ in zip(idle(0), ((0, 0, .02 * bl([(0, 0), (3.6, 0), (4.0, 1), (4.6, 0)], t)), (.4 * bl([(0, 0), (.9, 0), (1.3, 1), (1.9, 0)], t), .5 * bl([(0, 0), (3.5, 0), (3.9, 1), (4.5, 0)], t), 0)))), c0, {}), pods(lambda k: turn(5, Y, [(0, 0), (.4 + dl[k], 0), (.65 + dl[k], 4), (2.7 + dl[k], -UP - 5), (3.1 + dl[k], -UP + 2), (3.4 + dl[k], -UP), (4.2, -UP), (5, -UP + 1.4 * sin(ph[k]))], 60)), dict(YokeL=RY((0, 0), (.5, 8), (1, -8), (1.5, 0)))), events=[(.05, "beep"), (.6, "thud"), (3.0, "thud"), (3.6, "flash", "Fx"), (3.8, "steam", "Fx"), (4.0, "steam", "Fx2")]),
            Stop=dict(length=4.4, loop=False, tracks=merge(rolling(4.4, 88, lambda t: tuple(tuple(x * bl([(0, 1), (1.2, 0)], t) + y for x, y in zip(p_, e_)) for p_, e_ in zip(idle(0), ((0, 0, -.03 * bl([(0, 0), (.3, 0), (1.0, 1), (1.6, 0)], t)), (0, .4 * bl([(0, 0), (.4, 0), (.9, 1), (1.6, 0)], t), 0)))), c0, {}), pods(lambda k: turn(4.4, Y, [(0, -UP + 1.4 * sin(ph[k])), (1.0 + dl[k], -UP), (3.2 + dl[k], 4), (3.5 + dl[k], -1), (3.7 + dl[k], 0)], 56))), events=[(.2, "steam", "Fx"), (.9, "thud"), (3.3, "thud"), (3.9, "thud"), (4.2, "beep")]),
            Open=dict(length=4, loop=False, tracks=dict(Ramp=RY(*ramp)), events=[(.05, "beep"), (.55, "thud", "Ramp"), (.7, "steam", "Ramp"), (3.2, "thud", "Ramp"), (3.6, "beep")]),
            Deploy=dict(length=3.4, loop=False, tracks=merge(rolling(3.4, 60, lambda t: ((0, 0, H * (1 - bl([(0, 0), (.0001, 0)], t)) if 0 else .0), (.5 * bl([(0, 0), (1.9, 0), (2.2, 1), (2.7, 0)], t), 0, 0)), c0, {}), gear(lambda k: [(0, UPG), (.3 + dl[k], UPG), (.45 + dl[k], UPG + 2), (1.9 + dl[k], -5), (2.2 + dl[k], 2), (2.5 + dl[k], 0)])), events=[(.05, "beep"), (.35, "steam"), (2.0, "thud"), (2.2, "thud"), (2.45, "thud"), (2.6, "thud")]),
            Break=dict(length=4, loop=False, tracks=merge(rolling(4, 90, body(bP, bQ), c0, {}), dict(Gear_FR=K((0, O0), (.6, O0), (1.1, (-26, 34, 0)), (4, (-26, 34, 0))), Gear_RR=K((0, O0), (.6, O0), (1.1, (-20, -20, 0)), (4, (-20, -20, 0))), Gear_FL=K((0, O0), (.6, O0), (1.1, (-7, 3, 0)), (4, (-7, 3, 0))), Gear_RL=K((0, O0), (.6, O0), (1.1, (-7, 2, 0)), (4, (-7, 2, 0))), Pod_FR=K((0, O0), (.18, (0, 26, 0)), (1.1, (0, 34, 0)), (1.35, (0, 26, 0)), (1.6, (0, 29, 0)), (4, (0, 29, 0))), Pod_RL=RY((0, 0), (.2, -30), (1.1, -10), (1.4, -22), (1.8, -18)), Pod_RR=RY((0, 0), (.3, 8), (1.1, -12), (1.5, -9)), Ramp=RY((0, 0), (.7, 0), (1.2, -34), (1.5, -24), (1.9, -30)))), events=[(.02, "flash", "Fx"), (.10, "spark"), (1.1, "thud"), (1.4, "steam", "Fx"), (1.6, "thud"), (2.2, "steam", "Fx2"), (2.8, "spark")]))
        rams(M, [("RamA_RampL", "RamB_RampL"), ("RamA_RampR", "RamB_RampR")], 50); return M
    def fit(): man("pilot", seat_=(4.02, .50, CF + .47), feet=[(4.62, .64, CF + .02), (4.62, .36, CF + .02)], hands=[(4.46, .68, 2.05), (4.46, .32, 2.05)], lean=3); man("hold", stand=(-1.0, 0, FL + .05)); man("side", seat_=(-.21, -1.26, 1.455), feet=[(.0, -.95, FL + .03), (-.35, -.95, FL + .03)], yaw=90); man("by", stand=(4.6, 2.9, 0), yaw=-90); man("rear", stand=(-7.0, .4, 0))
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Fx=(-3.35, 3.22, 1.4), Fx2=(2.45, -3.02, 1.4), Seat=(4.02, .50, CF + .47), Eye=(4.12, .50, CF + 1.27), HandL=(4.46, .68, 2.03), HandR=(4.46, .32, 2.03), Exit=(-7.2, 0, 0), Ramp=(-4.9, 0, .8), Light1=(-2.4, 0, 3.1), Light2=(.4, 0, 3.1), Light3=(3.75, 0, 2.95), Cabin=(-1.0, 0, FL + .05), Seat2=(4.02, -.50, CF + .47), **{"Seat_" + n_: (-2.45 + 1.12 * k, s * 1.26, 1.455) for s, e in LR for k, n_ in enumerate((e + "1", e + "2", e + "3"))}, **{"Wheel_" + k: (pv["Gear_" + k].x + (.2 if k[0] == "F" else -.2), pv["Gear_" + k].y * 1.127, 0) for k in PD}), move=dict(HandL="YokeL", HandR="YokeL"), motion=motion, info=dict(hover=3.0, landed=True, seats=8, rampAngle=21, interiorHeight=2.2), size=4096), fit
#</dropship>

#<crawler_base>
# ==================== 이동 기지 ====================
def crawler_base():
    pv, pa, parts = {}, {}, []; FL = 1.78; r = .56; TY = 1.98; TX = 3.72
    C = [(1.45, 1.44), (2.14, 1.72), (2.20, 3.70), (1.52, 4.42)]
    S = [(-5.30, [(1.10, 1.62), (1.72, 1.84), (1.76, 3.50), (1.20, 4.10)]), (-4.60, C), (-2.40, C), (-1.00, C), (0.05, C), (1.40, C), (3.30, C), (4.70, [(1.20, 1.52), (1.84, 1.76), (1.90, 2.92), (1.36, 3.48)]), (5.70, [(.80, 1.72), (1.28, 1.88), (1.32, 2.42), (.96, 2.66)])]
    h = Hull(S, .12, FL); door = (3, 1); bay = {(2, 5), (3, 5), (4, 5)}; glass = {(6, 2), (6, 3), (6, 4), (7, 2), (7, 3), (7, 4)}; h.build("shell", "paint2", {door} | bay | glass)
    pan([(-5.29, y, z) for y, z in h.o[0]], .07, "dark", .016, -X); pan([(5.69, y, z) for y, z in h.o[8]], .07, "shell", .018, X)
    # 앞: 두 단으로 꺾인 큰 유리와 턱
    h.pane(6, 3, .06, split=2); h.pane(6, 2, .055); h.pane(7, 3, .055, split=2); h.pane(7, 2, .05); h.skin(7, 1, "paint2", .05, .04, .10, bolts=.022); h.skin(6, 1, "shell", .05, .05, .16, v=(.05, .95)); h.skin(6, 1, "paint2", .04, .18, .12, v=(.05, .62), bolts=.022, lift=.05)
    loft([(5.60, .84, .28, .12, 0, 2.18), (5.92, .70, .20, .10, 0, 2.14)], "dark", .018, "x"); lens((5.93, 0, 2.18), .11); [lens((5.92, s * .24, 2.18), .055) for s in S1]; [lamp((5.88, s * .56, 2.16), .20, .16) for s in S1]; lamp((5.78, 0, 2.48), 1.1, .035, "EmitCoil"); [box((5.80, s * .55, 1.78), (.30, .30, .22), .04, m="gun") for s in S1]; [cyl((5.92, s * .55, 1.78), (6.02, s * .55, 1.78), .09, 16, .01, m="steel") for s in S1]
    # 옆 장갑: 크게 나뉜 판, 문과 옆방 둘레는 어두운 틀
    for i, u, v, m, bo in ((1, (.04, .60), (.05, .62), "paint2", .024), (1, (.04, .60), (.66, .97), "shell", 0), (1, (.64, .97), (.05, .97), "shell", 0), (2, (.05, .92), (.05, .97), "paint2", .024), (4, (.10, .95), (.05, .55), "shell", 0), (4, (.10, .95), (.60, .97), "paint2", .020), (5, (.04, .52), (.05, .97), "shell", 0), (5, (.56, .97), (.05, .62), "paint2", .024), (5, (.56, .97), (.66, .97), "shell", 0)):
        h.skin(i, 1, m, .05, .02, .12, u, v, bo, both=i in (1, 5), inset=.09)
    for i, u, m in ((1, (.05, .95), "shell"), (2, (.05, .95), "paint2"), (4, (.05, .95), "shell"), (5, (.05, .95), "paint2")): h.skin(i, 2, m, .05, .04, .12, u, (.08, .92), .020 if m == "paint2" else 0)
    h.skin(3, 2, "shell", .05, .04, .12, v=(.08, .92)); [h.skin(i, 0, "dark", .05, .04, .10) for i in (1, 2, 3, 4, 5, 6)]; [h.skin(i, 7, "gun", .05, .10, .20) for i in (1, 3, 5)]; h.skin(0, 1, "paint2", .05, .04, .10); h.skin(0, 2, "shell", .05, .04, .10)
    for x0, x1, s in ((-1.00, .05, 1), (-2.40, 1.40, -1)): P = [V((x0, s * 2.14, 1.74)), V((x1, s * 2.14, 1.74)), V((x1, s * 2.20, 3.70)), V((x0, s * 2.20, 3.70))]; [bar(p, q, .075, .08, "dark", X if abs((q - p).x) < .1 else Z, .012) for p, q in zip(P, P[1:] + P[:1])]
    [lamp((-.475, 2.29, 3.86), .55, .05, "EmitGreen", Y)]; [bar((x, 2.30, 1.95), (x, 2.33, 2.95), .018, .018, "steel") for x in (-1.16, .21)]; [bar((x, 2.18, z), (x, 2.31, z), .014, .014, "steel") for x in (-1.16, .21) for z in (1.97, 2.93)]; box((.36, 2.24, 2.55), (.16, .08, .26), .02, m="dark"); lamp((.36, 2.285, 2.60), .07, .05, "EmitCoil", Y)
    # 배 밑과 뒤: 두 줄 뼈대, 물통, 견인 고리, 뒤 방열기
    for s in S1: loft([(-4.9, .16, .16, .04, s * .80, 1.36), (-4.5, .20, .26, .06, s * .80, 1.32), (4.4, .20, .26, .06, s * .80, 1.32), (4.9, .16, .16, .04, s * .80, 1.40)], "dark", .018, "x"); hose([(-2.0, s * .95, 1.25), (-1.0, s * 1.02, 1.10), (.6, s * 1.02, 1.10), (1.9, s * .95, 1.28)], .055); hose([(-2.0, s * 1.08, 1.30), (-.8, s * 1.12, 1.18), (.8, s * 1.12, 1.18), (1.9, s * 1.06, 1.32)], .032, "copper")
    cyl((-1.5, 0, 1.12), (1.5, 0, 1.12), .36, 28, .05, m="paint2"); [lathe((x, 0, 1.12), X, [(.35, -.06), (.41, -.06), (.41, .06), (.35, .06)], "dark", 28) for x in (-1.0, 0, 1.0)]; grille((-5.37, 0, 2.72), -Y, Z, 1.9, 1.05, 9, .05); [lamp((-5.38, s * 1.32, 2.2), .16, .26, "EmitRed", -X) for s in S1]; box((-5.40, 0, 1.80), (.2, .5, .2), .04, m="gun"); lamp((-5.38, 0, 3.45), 1.2, .05, "EmitCoil", -X)
    # 지붕: 감시 돔, 냉각기, 물탱크, 배기통, 안테나 받침, 난간
    dc = V((2.35, .55, 4.44)); band(dc, X, Y, [(cos(2 * pi * (k + .5) / 10) * .82, sin(2 * pi * (k + .5) / 10) * .82) for k in range(10)], [(0, -.05), (0, .22), (.08, .28), (.16, .28), (.16, -.05)], "shell", .012)
    for k in range(10):
        a0, a1 = (2 * pi * (k + e) / 10 for e in (.5, 1.5)); lo = [dc + V((cos(t) * .70, sin(t) * .70, .26)) for t in (a0, a1)]; hi = [dc + V((cos(t) * .50, sin(t) * .50, .78)) for t in (a1, a0)]; pan(lo + hi, .014, "Glass", 0, (lo[0] + lo[1]) / 2 - dc); bar(lo[0], hi[1], .024, .034, "dark", Z.cross(lo[0] - dc)); bar(hi[0], hi[1], .024, .03, "dark", Z)
    band(dc + Z * .77, X, Y, [(cos(2 * pi * (k + .5) / 10) * .54, sin(2 * pi * (k + .5) / 10) * .54) for k in range(10)], [(0, 0), (0, .05), (.12, .11)], "shell", .010, True); cyl(dc + Z * .87, dc + Z * .93, .08, 18, .006, m="dark"); cyl(dc + Z * .92, dc + Z * 1.05, .06, 18, .010, m="EmitAmber")
    loft([(4.40, 1.05, .42, .10, -3.55, -.55), (4.66, 1.05, .42, .10, -3.55, -.55), (4.80, .95, .34, .10, -3.55, -.55)], "paint2", .02); [(cyl((x, -.55, 4.79), (x, -.55, 4.84), .31, 28, .008, m="dark"), [bar((x, -.55, 4.845), (x + cos(t) * .30, -.55 + sin(t) * .30, 4.845), .012, .016, "gun", Z) for t in (pi * j / 3 for j in range(6))]) for x in (-4.05, -3.05)]
    for y in (.32, .86): cyl((-4.5, y, 4.72), (-2.7, y, 4.72), .25, 26, .05, m="shell" if y < .5 else "orange"); [lathe((x, y, 4.72), X, [(.245, -.04), (.28, -.04), (.28, .04), (.245, .04)], "dark", 26) for x in (-4.1, -3.1)]
    [box((x, .59, 4.50), (.14, 1.1, .20), .02, m="dark") for x in (-4.1, -3.1)]; hose([(-2.66, .32, 4.72), (-2.4, .32, 4.72), (-2.3, .30, 4.5)], .04, "copper"); [(cyl((-4.95, s * .70, 3.9), (-4.95, s * .70, 5.00), .11, 20, .01, m="dark"), lathe((-4.95, s * .70, 4.35), Z, [(.11, 0), (.16, .02), (.16, .42), (.11, .44)], "gun", 22), cyl((-4.95, s * .70, 4.98), (-5.14, s * .74, 5.22), .10, 20, .006, m="steel")) for s in S1]
    cyl((-.35, .75, 4.40), (-.35, .75, 4.62), .30, 24, .02, m="dark"); lathe((-.35, .75, 4.52), Z, [(.29, 0), (.36, 0), (.36, .07), (.29, .07)], "gun", 24); box((3.35, -.75, 4.44), (.75, .85, .10), .04, m="shell"); [lamp((3.72, y, 4.49), .22, .10) for y in (-1.0, -.5)]
    for s in S1: hose([(1.45, s * 1.40, 4.44), (1.45, s * 1.42, 4.86), (1.20, s * 1.42, 4.92), (-1.9, s * 1.42, 4.92), (-2.15, s * 1.42, 4.86), (-2.15, s * 1.40, 4.44)], .020, "steel"); [bar((x, s * 1.40, 4.42), (x, s * 1.42, 4.90), .016, .016, "steel") for x in (-1.2, -.3, .6)]
    # 궤도 다리가 물리는 축
    for x in (TX, -TX):
        for s in S1: box((x, s * 1.12, 1.36), (1.0, .46, .52), .06, m="gun"); drum((x, s * 1.40, 1.30), Y, .30, .22, "dark", "gun", 28, .016)
    # 버팀다리 집
    for x in (2.05, -1.95):
        for s in S1: loft([(1.30, .19, .19, .05, x, s * 1.62), (1.76, .22, .22, .06, x, s * 1.62)], "dark", .014)
    # ----- 안 -----
    box((-.35, 0, FL + .012), (8.4, 3.9, .03), 0, m="rubber"); [box((x, 0, FL + .03), (.05, 3.6, .012), 0, m="gun") for x in (-4.0, -2.8, -1.6, -.4, .8, 2.0, 3.2)]
    inn = [V((0, y, z)) for y, z in h.i[2]]
    for x in (-4.5, -2.44, 1.46, 3.26): R_ = [V((x, p.y * .985, p.z)) for p in inn][1:7]; [bar(p, q, .06, .07, "gun", X) for p, q in zip(R_, R_[1:])]
    for y in (-.62, .62): lamp((-.4, y, 4.285), 2.6, .10, "EmitWhite", V((0, .001, -1))); lamp((-3.4, y, 4.285), 1.0, .08, "EmitWhite", V((0, .001, -1)))
    [hose([(-4.4, y, 4.20), (-1.0, y + .02, 4.23), (3.1, y, 4.20)], q, m) for y, q, m in ((1.22, .05, "rubber"), (1.36, .03, "copper"), (-1.22, .05, "paint2"))]
    # 운전석: 넓은 계기대, 좌석 둘
    box((4.15, 0, FL + .10), (1.3, 3.0, .20), .02, m="dark"); [(seat((3.92, s * .62, FL + .68), .54), cyl((3.92, s * .62, FL + .2), (3.92, s * .62, FL + .57), .13, 18, .008, r2=.09, m="gun")) for s in S1]
    loft([(4.50, 1.42, .06, .04, 0, 2.72), (4.72, 1.40, .26, .08, 0, 2.60), (5.30, 1.02, .30, .08, 0, 2.30)], "dark", .02, "x"); n = V((-1, 0, .75)); [screen((4.56, y, 2.86), n, .44, .22, m, k) for y, m, k in ((-.62, "EmitCoil", 4), (.62, "EmitCoil", 4), (0, "EmitGreen", 5))]; [screen((4.56, s * 1.14, 2.86), n + Y * -s * .5, .30, .20, "EmitAmber", 3) for s in S1]; [slab((4.60, .62 + y, FL + .29), Y, Z - X, rect(.13, .24, .02), .02, "steel", .003) for y in (-.13, .13)]
    box((3.95, 0, 2.42), (.80, .30, .62), .03, m="dark"); [box((3.65 + .09 * k, y, 2.74), (.05, .04, .02), .003, m=("steel", "EmitCoil", "hazard", "rubber", "EmitGreen")[(k * 2 + j) % 5]) for k in range(8) for j, y in enumerate((-.09, 0, .09))]
    # 왼쪽: 지휘 탁자와 벽 장비. 뒤: 침상 두 층과 칸막이
    box((2.30, 1.62, 2.50), (1.60, .62, .06), .015, m="steel"); [box((x, 1.70, 2.14), (.42, .50, .68), .02, m="paint2") for x in (1.75, 2.85)]; [screen((x, 1.98, 3.02), V((0, -1, .1)), .56, .36, m, 5) for x, m in ((1.90, "EmitCoil"), (2.62, "EmitGreen"))]; cyl((2.3, 1.05, FL + .02), (2.3, 1.05, 2.18), .05, 14, m="gun"); cyl((2.3, 1.05, 2.18), (2.3, 1.05, 2.25), .20, 20, .02, m="fabric"); [box((2.0 + .22 * k, 1.52, 2.545), (.16, .22, .03), .004, m="dark") for k in (0, 2)]
    for x, m in ((.42, "paint2"), (.92, "shell")): box((x, 1.76, 2.82), (.46, .52, 2.0), .025, m=m); slab((x, 1.49, 2.82), -X, Z, rect(.38, 1.86, .04), .03, "dark", .008); box((x + .12, 1.465, 2.8), (.03, .03, .20), .006, m="steel")
    for z in (2.24, 3.22): box((-3.46, 1.52, z), (1.95, .82, .07), .02, m="gun"); box((-3.46, 1.50, z + .10), (1.88, .74, .14), .04, m="fabric"); box((-4.25, 1.50, z + .20), (.30, .55, .10), .035, m="pillow"); box((-3.0, 1.50, z + .185), (.95, .76, .05), .018, m="blanket")
    [bar((x, 1.10, FL), (x, 1.10, 3.75), .03, .03, "gun") for x in (-4.45, -2.47)]; [cyl((-2.47, 1.10, z), (-2.75, 1.10, z), .014, 8, m="steel") for z in (2.55, 2.85, 3.12)]; bar((-2.75, 1.10, 2.4), (-2.75, 1.10, 3.25), .016, .016, "steel")
    for x, z0, hh, m in ((-4.05, FL, 2.1, "paint2"), (-3.40, FL, 2.1, "shell"), (-2.80, FL, 1.0, "paint2")): box((x, -1.72, z0 + hh / 2 + .02), (.58, .60, hh), .025, m=m); [slab((x, -1.41, z0 + hh * e), X, Z, rect(.48, hh * .26, .03), .025, "dark", .006) for e in (.20, .50, .80)]
    cyl((-2.80, -1.72, 2.8), (-2.80, -1.72, 3.5), .20, 22, .03, m="steel"); lamp((-3.40, -1.395, 3.3), .20, .04, "EmitCoil"); pan([(-4.52, 1.95, FL), (-4.52, -1.95, FL), (-4.52, -1.95, 3.64), (-4.52, -1.42, 4.26), (-4.52, 1.42, 4.26), (-4.52, 1.95, 3.64)], .05, "paint2", .010, X); screen((-4.46, 0, 3.0), X, .8, .45, "EmitCoil", 5); box((-4.40, 0, 2.18), (.16, 1.2, .72), .03, m="dark")
    piece("HullBody", parts)
    # 옆방: 오른쪽으로 1.1m 밀려 나오는 작업칸. 안쪽이 트였다
    x0, x1, y0, y1, z0, z1 = -2.28, 1.28, -1.86, -3.16, 1.86, 3.60; o = -Y
    pan([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], .08, "gun", .012, -Z); pan([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1 - .16), (x0, y1, z1 - .16)], .07, "shell", .014, Z); pan([(x0, y1, z0 - .06), (x1, y1, z0 - .06), (x1, y1, z1 - .12), (x0, y1, z1 - .12)], .07, "shell", .016, -Y)
    for x, n in ((x0, -X), (x1, X)): pan([(x, y0, z0 - .06), (x, y1, z0 - .06), (x, y1, z1 - .12), (x, y0, z1 + .02)], .05, "paint2", .012, n)
    pan([(x0, y1 - .07, z1 - .10), (x1, y1 - .07, z1 - .10), (x1, y1 + .42, z1 + .02), (x0, y1 + .42, z1 + .02)], .05, "paint2", .012, Z)
    for a, b, m, bo in ((-2.20, -1.20, "paint2", .022), (.22, 1.20, "paint2", .022)): slab((0, y1 - .07, 0), X, Z, chop2(((a, 1.92), (b, 1.92), (b, 3.34), (a, 3.34)), .12), .05, m, .014, bolts=bo, inset=.09)
    pan([(-1.05, y1 - .075, 2.45), (.08, y1 - .075, 2.45), (.08, y1 - .075, 3.22), (-1.05, y1 - .075, 3.22)], .02, "Glass", 0, -Y); W_ = [V((x, y1 - .08, z)) for x, z in ((-1.05, 2.45), (.08, 2.45), (.08, 3.22), (-1.05, 3.22))]; [bar(p, q, .05, .06, "dark", Y) for p, q in zip(W_, W_[1:] + W_[:1])]; lamp((-.48, y1 - .09, 2.18), .9, .04, "EmitCoil", -Y); [box((x, y1 - .085, 1.93), (.5, .012, .06), .003, m="hazard") for x in (-1.75, .75)]
    box((-.5, y1 + .36, 2.62), (3.2, .62, .06), .014, m="steel"); [box((x, y1 + .36, 2.24), (.60, .56, .68), .02, m="paint2") for x in (-1.85, .85)]; box((-1.55, y1 + .22, 2.78), (.55, .30, .26), .03, m="dark"); lamp((-1.55, y1 + .38, 2.78), .36, .03, "EmitCoil", Y); cyl((.55, y1 + .30, 2.65), (.55, y1 + .30, 2.95), .11, 20, .01, m="gun"); cyl((.95, y1 + .30, 2.65), (.95, y1 + .30, 3.05), .09, 20, .01, m="steel"); [box((-.7 + .30 * k, y1 + .42, 2.665), (.18, .24, .03), .005, m=("dark", "orange", "steel")[k]) for k in range(3)]; lamp((-.5, y1 + .55, 3.46), 2.2, .05, "EmitWhite", V((0, .3, -1)))
    [box((x, -2.50, z0 - .13), (.14, 1.25, .10), .012, m="steel") for x in (-1.8, .8)]; piece("Bay", parts, pv, (-.5, -2.0, z0), pa, "HullBody")
    # 문: 밖으로 나와 뒤로 미끄러진다
    k_ = (-.96, .01); P = lambda e, a, b: [(k_[0] + .02, 2.14 + e, a), (k_[1] - .02, 2.14 + e, a), (k_[1] - .02, 2.14 + e + .06 * (b - a) / 1.96, b), (k_[0] + .02, 2.14 + e + .06 * (b - a) / 1.96, b)]
    pan(P(.02, 1.76, 3.66), .07, "shell", .014, Y); pan(chop(P(.02, 1.76, 3.66), .02), .03, "dark", .006, -Y); pan(chop(pull(P(.095, 1.76, 2.75), .10), .10), .04, "paint2", .012, Y, .020, .08); pan(pull(P(.105, 2.90, 3.56), .14), .015, "Glass", 0, Y); W_ = [V(p) for p in pull(P(.11, 2.90, 3.56), .14)]; [bar(p, q, .035, .035, "dark", Y) for p, q in zip(W_, W_[1:] + W_[:1])]; bar((-.18, 2.30, 2.2), (-.18, 2.31, 2.62), .018, .022, "steel"); piece("Door", parts, pv, (-.475, 2.2, 1.76), pa, "HullBody")
    # 사다리: 바닥 밑에 접혀 있다가 돌아 내려온다. 땅까지 가파른 계단
    ladder((-.475, 2.10, 1.66), (-.475, .42, 1.66), .74, 6, "gun", .020, .026); box((-.475, 2.10, 1.66), (.80, .10, .08), .014, m="dark"); piece("Ladder", parts, pv, (-.475, 2.12, 1.66), pa, "HullBody")
    # 돛대와 접시, 접히는 태양판
    b = V((-.35, .75, 4.60)); cyl(b, b + Z * 1.25, .10, 20, .006, m="gun"); [lathe(b + Z * z, Z, [(.095, 0), (.125, 0), (.125, .06), (.095, .06)], "dark", 20) for z in (.05, .62, 1.18)]; piece("Mast_01", parts, pv, b, pa, "HullBody"); cyl(b + Z * .20, b + Z * 2.25, .070, 18, .005, m="steel"); box(b + V((0, 0, 2.28)), (.30, .30, .14), .03, m="dark"); cyl(b + V((0, .10, 2.30)), b + V((0, .10, 3.10)), .012, 8, r2=.006, m="gun"); [bar(b + V((0, .10 - w_, z)), b + V((0, .10 + w_, z)), .007, .007, "steel") for z, w_ in ((2.62, .20), (2.76, .15), (2.90, .10))]; cyl(b + V((0, -.10, 2.34)), b + V((0, -.10, 2.46)), .035, 12, m="EmitRed"); piece("Mast_02", parts, pv, b + Z * .5, pa, "Mast_01")
    c = b + V((.20, 0, 2.28)); drum(c, Y, .07, .24, "gun", "dark", 18, .006); lathe(c + X * .16, X, [(.04, -.02), (.30, .05), (.52, .19), (.50, .21), (.29, .085), (.04, .02)], "shell", 28, .004); cyl(c + X * .16, c + X * .46, .018, 10, m="gun"); cyl(c + X * .44, c + X * .52, .045, 14, .006, m="dark"); [bar(c + X * .14, c + V((.24, cos(t) * .34, sin(t) * .34)), .014, .02, "gun", X) for t in (pi / 2, pi * 7 / 6, pi * 11 / 6)]; piece("Dish", parts, pv, c, pa, "Mast_02")
    q = V((-.35, 1.50, 4.52)); W = 1.36
    def sun(c0, m2):
        slab(c0 + Y * W / 2 + Z * .02, X, Y, rect(2.9, W - .04, .06), .045, "gun", .010); [slab(c0 + V((-1.09 + .725 * k, W / 2 + .33 * (2 * j - 1), .066)), X, Y, rect(.68, .60, .02), .008, "solar", 0) for k in range(4) for j in (0, 1)]; [bar(c0 + V((x, .04, -.02)), c0 + V((x, W - .08, -.02)), .03, .035, "dark", X) for x in (-.95, .95)]; [cyl(c0 + V((x - .16, 0, 0)), c0 + V((x + .16, 0, 0)), .045, 14, .004, m="steel") for x in (-.95, .95)]
    sun(q, 0); o1 = piece("Wing_L_01", parts, pv, q, pa, "HullBody"); sun(q + Y * W, 0); o2 = piece("Wing_L_02", parts, pv, q + Y * W, pa, "Wing_L_01"); parts += [twin(o1, "Wing_R_01", FLIP, pv, pa, "HullBody"), twin(o2, "Wing_R_02", FLIP, pv, pa, "Wing_R_01")]
    # 버팀다리: 곧은 기둥과 넓은 발
    p = V((2.05, 1.62, 1.40)); cyl(p + Z * .30, p - Z * .85, .13, 22, .006, m="steel"); [lathe(p - Z * z, Z, [(.128, 0), (.15, 0), (.15, .05), (.128, .05)], "gun", 22) for z in (.05,)]; f = V((2.05, 1.62, 0)); band(f, X, Y, [(cos(2 * pi * (k + .5) / 8) * .42, sin(2 * pi * (k + .5) / 8) * .42) for k in range(8)], [(0, 0), (0, .07), (.08, .12), (.22, .22), (.26, .52)], "gun", .010, True); [bar(f + V((cos(t) * .34, sin(t) * .34, .08)), f + V((cos(t) * .15, sin(t) * .15, .48)), .03, .05, "dark", Z.cross(V((cos(t), sin(t), 0)))) for t in (pi * j / 2 for j in range(4))]; o = piece("Jack_FL", parts, pv, f, pa, "HullBody"); M = at_(-4.0, 0, 0); parts += [twin(o, "Jack_FR", FLIP, pv, pa, "HullBody"), twin(o, "Jack_RL", M, pv, pa, "HullBody"), twin(o, "Jack_RR", FLIP @ M, pv, pa, "HullBody")]
    # 궤도 넷: 굵은 팔에 매달린 틀, 굴림바퀴, 위 덮개
    c = V((TX, TY, r + .085)); ns, na = 6, 6; p_ = pi * r / na; Lh = ns * p_ / 2; WT = .66; ti = r - .07
    slab(c, X, Z, [(-Lh, -.20), (Lh, -.20), (Lh + .16, 0), (Lh - .10, .20), (.40, .34), (-.40, .34), (-Lh + .10, .20), (-Lh - .16, 0)], .22, "dark", .020, True); taper((TX, 1.42, 1.30), c + Y * -.06 + Z * .10, [(0, .30, .20, .07), (.5, .26, .20, .07), (1, .24, .16, .05)], "gun", X, .018)
    for s_ in S1: drum(c + X * Lh * s_, Y, .20, WT * .98, "gun", "shell", 26, .012)
    for x in (-Lh * .42, Lh * .42): [cyl(c + V((x, y - .10, -.26)), c + V((x, y + .10, -.26)), .225, 22, .012, m="gun") for y in (-.20, .20)]
    A = [(-Lh - .52, 1.02), (-Lh - .22, 1.32), (-.40, 1.40), (.40, 1.40), (Lh + .22, 1.32), (Lh + .52, 1.02)]
    for k, ((xa, za), (xb, zb)) in enumerate(zip(A, A[1:])): e = V((xb - xa, 0, zb - za)).normalized() * .012; pan(chop([(TX + xa + e.x, 1.66, za + e.z), (TX + xb - e.x, 1.66, zb - e.z), (TX + xb - e.x, 2.40, zb - e.z - .04), (TX + xa + e.x, 2.40, za + e.z - .04)], .05), .055, "shell" if k % 2 == 0 or k == 2 else "paint2", .012, Z + X * (xa + xb) * .5, .018 if k == 2 else 0, .08); pan([(TX + xa + e.x, 2.385, za - .05), (TX + xb - e.x, 2.385, zb - .05), (TX + xb - e.x, 2.385, zb - .20), (TX + xa + e.x, 2.385, za - .20)], .035, "shell", .008, Y)
    lamp((TX, 2.43, 1.26), .40, .035, "EmitCoil", Y); [bar(c + V((x, -.05, .20)), (TX + x * 1.1, 1.85, 1.36), .05, .07, "dark", X) for x in (-.62, .62)]; o0 = piece("Pod_FL", parts, pv, (TX, 1.42, 1.30), pa, "HullBody")
    for s_, nm in ((1, "Front"), (-1, "Rear")): q = c + X * Lh * s_; lathe(q, Y, [(.20, -.25), (ti - .02, -.25), (ti - .02, -.12), (.26, -.10), (.26, .10), (ti - .02, .12), (ti - .02, .25), (.20, .25)], "dark", 28, .008); [slab(q + V((cos(t) * (ti - .02), 0, sin(t) * (ti - .02))), Y, V((-sin(t), 0, cos(t))), rect(.52, .09, .02), .05, "gun", 0, True) for t in (2 * pi * j / 12 for j in range(12))]; [cyl(q + V((cos(t) * .34, .24, sin(t) * .34)), q + V((cos(t) * .34, .262, sin(t) * .34)), .055, 12, m="steel") for t in (2 * pi * j / 6 for j in range(6))]; piece(f"Wheel_{nm}_FL", parts, pv, q, pa, "Pod_FL")
    n0 = len(parts); pod_track("FL", c, ns, na, r, WT, parts, pv, pa, "Pod_FL"); TN = [q.name for q in parts[n0:]] + ["Wheel_Front_FL", "Wheel_Rear_FL"]; by = {q.name: q for q in parts}
    for nm, M in (("FR", FLIP), ("RL", at_(-2 * TX, 0, 0)), ("RR", FLIP @ at_(-2 * TX, 0, 0))): parts.append(twin(o0, "Pod_" + nm, M, pv, pa, "HullBody")); parts += [twin(by[k], k.replace("FL", nm), M, pv, pa, "Pod_" + nm) for k in TN]
    for s, nm in ((1, "StickL"), (-1, "StickR")): p = V((4.32, .62 + s * .38, 2.62)); box(p - Z * .30 - X * .1, (.36, .10, .52), .02, m="dark"); cyl(p - Z * .05, p + V((.02, 0, .13)), .014, 10, m="steel"); taper(p + V((.018, 0, .10)), p + V((.03, 0, .24)), [(0, .018, .021, .007), (.6, .024, .028, .010), (1, .017, .020, .007)], "rubber", Y, .005); box(p + V((.04, 0, .235)), (.02, .022, .014), 0, m="hazard" if s > 0 else "EmitCoil"); piece(nm, parts, pv, p, pa, "HullBody")
    PDS = ("FL", "FR", "RL", "RR"); PIV = {"Pod_" + k: tuple(pv["Pod_" + k]) for k in PDS}
    def motion():
        w = W2; c0 = (0, 0, 2.2); v = .9; n_ = 12; T = round(n_ * p_ / v, 4); pit = 180 / na
        tr = {f"Track{a_}_{k}": saw(T, st, n_, kd) for k in PDS for a_, st, kd in (("Top", (p_, 0, 0), "pos"), ("Low", (-p_, 0, 0), "pos"), ("Front", (0, pit, 0), "rot"), ("Rear", (0, pit, 0), "rot"))}; tr.update({f"Wheel_{a_}_{k}": spin(T, 1, 1) for k in PDS for a_ in ("Front", "Rear")})
        LOW = -.0; stowW = lambda t0: [(0, 1), (t0, 1)]
        wing = lambda f: {f"Wing_{s}_0{j}": RX(*[(t, (1 if s == "L" else -1) * a_) for t, a_ in f(s, j)]) for s in "LR" for j in (1, 2)}; WF = {1: 176, 2: -176}; jack = lambda f: {"Jack_" + k: P3(*[(t, (0, 0, z)) for t, z in f(k)]) for k in PDS}
        FOLD = merge(wing(lambda s, j: [(0, WF[j] if j == 2 else 180 - 4), (.01, WF[j] if j == 2 else 176)]) if 0 else {}, dict(Bay=P3((0, (0, 1.08, 0)), (.01, (0, 1.08, 0))), Mast_01=P3((0, (0, 0, -.62)), (.01, (0, 0, -.62))), Mast_02=P3((0, (0, 0, -.95)), (.01, (0, 0, -.95)))), jack(lambda k: [(0, .56), (.01, .56)]), {f"Wing_{s}_01": RX((0, (1 if s == "L" else -1) * -92), (.01, (1 if s == "L" else -1) * -92)) for s in "LR"}, {f"Wing_{s}_02": RX((0, (1 if s == "L" else -1) * 180), (.01, (1 if s == "L" else -1) * 180)) for s in "LR"})
        sg = lambda s: 1 if s == "L" else -1; dj = dict(FL=0, RR=.25, FR=.5, RL=.75)
        dep = merge(dict(Bay=P3((0, (0, 1.08, 0)), (2.6, (0, 1.08, 0)), (2.8, (0, 1.05, 0)), (4.9, (0, -.02, 0)), (5.1, (0, .012, 0)), (5.3, O0)), Mast_01=P3((0, (0, 0, -.62)), (4.0, (0, 0, -.62)), (5.2, (0, 0, .02)), (5.4, O0)), Mast_02=P3((0, (0, 0, -.95)), (4.9, (0, 0, -.95)), (6.5, (0, 0, .03)), (6.8, O0)), Dish=K((0, O0), (6.4, O0), (7.2, (0, -28, 0)), (7.4, (0, -24, 0)), (8, (0, 0, 0)))), jack(lambda k: [(0, .56), (.3 + dj[k], .56), (1.6 + dj[k], -.015), (1.8 + dj[k], 0)]), {f"Wing_{s}_01": RX((0, sg(s) * -92), (3.2 + (s == "R") * .5, sg(s) * -92), (5.2 + (s == "R") * .5, sg(s) * 9), (5.5 + (s == "R") * .5, sg(s) * 5), (5.8 + (s == "R") * .5, sg(s) * 6), (7.6, 0)) for s in "LR"}, {f"Wing_{s}_02": RX((0, sg(s) * 180), (4.6 + (s == "R") * .5, sg(s) * 180), (6.6 + (s == "R") * .5, sg(s) * -4), (6.9 + (s == "R") * .5, sg(s) * 2), (7.2 + (s == "R") * .5, 0)) for s in "LR"})
        up = lambda t: ((0, 0, .06 * bl([(0, -1), (1.5, -1), (2.8, .15), (3.0, 0)], t)), (.35 * bl([(0, 0), (1.5, 0), (1.9, 1), (2.5, -.5), (2.9, 0)], t), .25 * bl([(0, 0), (1.7, 0), (2.1, 1), (2.8, 0)], t), 0))
        idle = lambda t: ((0, 0, .002 * sin(w * 4 * t / 8)), (.04 * sin(w * 2 * t / 8), .03 * sin(w * 4 * t / 8), 0)); drv = lambda t: ((0, .012 * sin(w * t / T), -.03 + .020 * sin(w * 2 * t / T)), (.7 * sin(w * t / T), .55 * sin(w * 2 * t / T + 1), 0)); dish = lambda *k: dict(rot=[(t, (0, a_, b_)) for t, a_, b_ in k])
        bP = [(0, O0), (.2, (0, .04, .05)), (.9, (.02, -.06, -.14)), (1.15, (.02, -.06, -.11)), (1.5, (.02, -.07, -.15)), (4, (.02, -.07, -.15))]; bQ = [(0, O0), (.2, (-1.5, -1, 0)), (.9, (4.2, 2.6, .5)), (1.15, (3.5, 2.1, .5)), (1.5, (4.3, 2.7, .5)), (4, (4.3, 2.7, .5))]; e = [(0, 0), (.4, 0), (.9, 1), (1.15, .85), (1.5, 1)]
        M = dict(Idle=dict(length=8, loop=True, tracks=merge(rolling(8, 48, idle, c0, PIV), dict(Dish=dish((0, 0, 0), (2.5, -8, 34), (4, -8, 34), (6.5, -4, -26), (8, 0, 0)))), events=[(1.5, "steam", "Fx"), (5.5, "steam", "Fx2")]),
            Drive=dict(length=T, loop=True, tracks=merge(rolling(T, 48, drv, c0, PIV), tr, FOLD, dict(StickL=RY((0, 6), (T / 2, 9), (T, 6)), StickR=RY((0, 6), (T / 2, 4), (T, 6)))), events=[]),
            Work=dict(length=10, loop=True, tracks=merge(rolling(10, 60, lambda t: ((0, 0, .002 * sin(w * 8 * t / 10)), (.05 * sin(w * 5 * t / 10), 0, 0)), c0, PIV), dict(Dish=dict(rot=[(0, O0), (10, (0, 0, 360))], ease="linear")), {f"Wing_{s}_0{j}": RX((0, 0), (3, sg(s) * (7 if j == 1 else -3)), (6, sg(s) * (-5 if j == 1 else 4)), (10, 0)) for s in "LR" for j in (1, 2)}), events=[(.5, "steam", "Fx"), (3, "beep"), (5, "steam", "Fx2"), (8, "beep")]),
            Start=dict(length=3, loop=False, tracks=merge(rolling(3, 60, lambda t: ((0, 0, .012 * bl([(0, 0), (.9, 0), (1.4, 1), (2, 0)], t)), (.3 * bl([(0, 0), (.6, 0), (.8, 1), (1.1, -.6), (1.5, 0)], t), 0, 0)), c0, PIV), dict(Dish=dish((0, 0, 0), (1.4, 0, 0), (2.0, -10, 18), (3, 0, 0)))), events=[(.05, "beep"), (.7, "steam", "Fx"), (.8, "steam", "Fx2"), (.9, "thud"), (2.8, "beep")]),
            Stop=dict(length=2.4, loop=False, tracks=merge(rolling(2.4, 48, lambda t: ((0, 0, -.008 * bl([(0, 0), (.6, 0), (1.0, 1), (1.6, 0)], t)), (.2 * bl([(0, 0), (.3, 1), (.7, -.4), (1.1, 0)], t), 0, 0)), c0, PIV)), events=[(.3, "thud"), (.8, "steam", "Fx"), (2.2, "beep")]),
            Open=dict(length=3, loop=False, tracks=dict(Door=P3((0, O0), (.35, O0), (.8, (0, .11, 0)), (.95, (0, .11, 0)), (2.0, (-1.02, .11, 0)), (2.12, (-1.0, .11, 0)), (3, (-1.0, .11, 0))), Ladder=RX((0, 0), (1.1, 0), (2.4, 112), (2.55, 105), (2.75, 108))), events=[(.05, "beep"), (.4, "steam", "Door"), (2.05, "thud", "Door"), (2.45, "thud", "Door")]),
            Deploy=dict(length=8, loop=False, tracks=merge(rolling(8, 100, up, c0, PIV), dep), events=[(.05, "beep"), (.35, "steam"), (1.65, "thud", "Jack"), (2.4, "thud", "Jack"), (2.7, "steam"), (4.9, "thud"), (5.3, "thud"), (6.6, "thud"), (7.8, "beep")]),
            Break=dict(length=4, loop=False, tracks=merge(rolling(4, 80, body(bP, bQ), c0, PIV, 0, dict(Pod_FR=lambda t: ((0, -.10 * bl(e, t), .01 * bl(e, t)), 7 * bl(e, t)))), jack(lambda k: [(0, 0), (.4, 0), (.9, dict(FL=.06, FR=.30, RL=0, RR=.10)[k])]), dict(Mast_01=K((0, O0), (.9, O0), (1.8, (24, 0, 0)), (2.0, (21, 0, 0))), Mast_02=P3((0, O0), (.9, O0), (1.4, (0, 0, -.5))), Dish=K((0, O0), (.9, (0, 20, 0)), (1.7, (0, 74, 0)), (2.0, (0, 62, 0)), (2.3, (0, 68, 0))), Wing_R_01=RX((0, 0), (.3, 8), (1.0, 52), (1.3, 42), (1.6, 47)), Wing_R_02=RX((0, 0), (.3, -12), (1.1, 26), (1.4, 12), (1.8, 18)), Wing_L_01=RX((0, 0), (.9, -9), (1.4, -6)), Door=K((0, O0), (.8, O0), (1.1, (3, 0, 0))))), events=[(.02, "flash"), (.1, "spark", "Fx"), (.9, "thud"), (1.3, "steam", "Fx"), (1.6, "thud"), (2.2, "steam", "Fx2"), (3.0, "spark", "Fx2")]))
        return M
    def fit(): man("driver", seat_=(3.92, .62, FL + .68), feet=[(4.44, .76, FL + .22), (4.44, .48, FL + .22)], hands=[(4.35, 1.0, 2.84), (4.35, .24, 2.84)], lean=4); man("inside", stand=(.6, .2, FL + .03)); man("bay", stand=(-.5, -2.15, 1.87), yaw=-90); man("by", stand=(-.475, 3.6, 0), yaw=-90)
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Fx=(-5.14, .74, 5.3), Fx2=(-5.14, -.74, 5.3), Seat=(3.92, .62, FL + .68), Eye=(4.02, .62, FL + 1.48), HandL=(4.35, 1.0, 2.80), HandR=(4.35, .24, 2.80), Exit=(-.475, 3.2, 0), Door=(-.475, 2.3, 1.8), Cabin=(.6, .2, FL + .03), Light1=(-3.0, 0, 4.1), Light2=(.2, 0, 4.1), Light3=(3.0, 0, 4.1), Bench=(-.5, -2.3, 1.87), Bunk=(-3.46, 1.50, 2.42), Jack=(2.05, 1.62, .1), **{"Wheel_" + k: (pv["Pod_" + k].x, pv["Pod_" + k].y * TY / 1.42, 0) for k in PDS}), move=dict(HandL="StickL", HandR="StickR", Bench="Bay"), motion=motion, info=dict(wheelRadius=r + .085, driveSpeed=.9, seats=2, startsFolded=True, interiorHeight=2.4), size=4096), fit
#</crawler_base>

ALL = "hover_bike hauler excavator dropship crawler_base".split()

# ==================== 굽기, LOD1, 잔해 ====================
_bake0 = gk._bake; CLAYMODE = False
def bake_twins(main, name, out, size):
    """쌍둥이는 빼고 굽고, 구운 원본을 옮겨 채운다."""
    k = 1 / bpy.context.scene["gear_scale"]; T = [o for o in main if o.name in TW]; [setattr(o, "hide_render", True) for o in T]; by = {o.name: o for o in main}
    if CLAYMODE: rb.clay(main, name, out, size)
    else: _bake0([o for o in main if o.name not in TW], name, out, size)
    for n, (s, M) in TW.items():
        if n not in by: continue
        M = M.copy(); M.translation *= k; o = by[n]; o.data = by[s].data.copy(); o.data.transform(M); o.data.name = n; o.hide_render = False
        if M.determinant() < 0: o.data.flip_normals()
gk._bake = bake_twins
def lod1(name, out, ratio=.36, tiny=.085):
    """작은 덩어리(볼트, 전선)를 버리고 면을 줄여 {이름}_LOD1.fbx로 낸다. 물체 이름과 텍스처는 그대로다."""
    n = 0; L = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in L:
        o.data = o.data.copy(); bm = bmesh.new(); bm.from_mesh(o.data); seen = set(); dead = []; big = max(o.dimensions); lim = min(tiny, big * .12)
        for f in bm.faces:
            if f in seen: continue
            st, isl = [f], []; seen.add(f)
            while st:
                g = st.pop(); isl.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen: seen.add(h); st.append(h)
            P = np.array([v.co for g in isl for v in g.verts])
            if np.ptp(P, 0).max() < lim: dead += isl
        if dead and len(dead) < len(bm.faces): bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data); bm.free(); m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = True; sk.pick(o); bpy.ops.object.modifier_apply(modifier="d"); n += len(o.data.polygons)
    sk.pick([o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]); bpy.ops.export_scene.fbx(filepath=f"{out}/{name}_LOD1.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); print("G LOD1", name, "삼각형", n)
def snap(out, name, tag, p, d, lens=17, res=(1000, 700)):
    """눈 자리에서 본 그림."""
    s = bpy.context.scene; c = bpy.data.objects.new("e", bpy.data.cameras.new("e")); s.collection.objects.link(c); s.camera = c; c.data.lens = lens; c.data.clip_start = .03; c.location = p; c.rotation_euler = V(d).to_track_quat("-Z", "Y").to_euler(); s.render.resolution_x, s.render.resolution_y = res; l = bpy.data.objects.new("el", bpy.data.lights.new("el", "POINT")); l.data.energy = 60; l.data.shadow_soft_size = .3; s.collection.objects.link(l); l.location = V(p) + V((-.2, 0, .1)); 
    for e in [e for e in bpy.data.objects if e.name.startswith("P_Light")]: k = bpy.data.objects.new("rl", bpy.data.lights.new("rl", "POINT")); k.data.energy = 90; k.data.shadow_soft_size = .3; s.collection.objects.link(k); k.location = e.matrix_world.translation
    s.render.filepath = f"{out}/{name}_{tag}.jpg"; bpy.ops.render.render(write_still=True)
EYES = dict(hauler=[("eye", (3.45, 0, 2.42), (1, 0, -.2))], excavator=[("eye", (.72, 1.22, 3.33), (1, -.15, -.25))], dropship=[("eye", (4.0, .5, 2.55), (1, -.1, -.2)), ("hold", (-3.9, 0, 2.6), (1, 0, -.1))], crawler_base=[("in1", (-3.5, 0, 3.4), (1, -.1, -.15)), ("in2", (2.8, .3, 3.4), (-1, -.2, -.15))])

def soot_shader(m, org=sk.paint_shader):
    """낡은 도장 위에 그을음(정점 값 soot × 노이즈)을 얹는다."""
    use, tx = org(m); nt = m.node_tree; N = nt.nodes; K = nt.links.new; em = next(n for n in N if n.type == "EMISSION"); at = N.new("ShaderNodeAttribute"); at.attribute_name = "soot"; ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 2.6; ns.inputs["Detail"].default_value = 8; ns.inputs["Roughness"].default_value = .7; geo = N.new("ShaderNodeNewGeometry"); K(geo.outputs["Position"], ns.inputs["Vector"])
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; K(ns.outputs[0], a.inputs[0]); a.inputs[1].default_value = 1.6; a.inputs[2].default_value = -.8; b = N.new("ShaderNodeMath"); b.operation = "ADD"; K(at.outputs["Fac"], b.inputs[0]); K(a.outputs[0], b.inputs[1]); r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; K(b.outputs[0], r.inputs[0]); r.inputs[1].default_value = .22; r.inputs[2].default_value = .85; r.inputs[4].default_value = .9; mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; K(r.outputs[0], mx.inputs[0])
    def u2(kind):
        use(kind)
        if kind == "normal": return
        K(em.inputs[0].links[0].from_socket, mx.inputs[6]); mx.inputs[7].default_value = (.016, .0145, .013, 1) if kind == "color" else (.85, .93, .02, 1); K(mx.outputs[2], em.inputs[0])
    return u2, tx
def blast(c, r, seed):
    """찢긴 구멍을 내는 삐죽한 덩어리."""
    rn = random.Random(seed); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    for v in bm.verts: v.co = V(c) + V((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2])) * rn.choice((.62, .8, 1.0, 1.0, 1.22))
    me = bpy.data.meshes.new("cut"); me.materials.append(bpy.data.materials.get("char") or bpy.data.materials.new("char")); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("cut", me); bpy.context.scene.collection.objects.link(o); return o
def torn(hits):
    """묶기 전 조각마다 폭발 구멍을 판다. 다 삼켜진 조각은 버린다."""
    def go():
        C = [(V(c), r, blast(c, r, k + 3)) for k, (c, r) in enumerate(hits)]
        for o in list(sk.OBJ):
            P = np.array([v.co for v in o.data.vertices]); lo, hi = P.min(0), P.max(0)
            for c, r, b in C:
                if any(lo[i] > c[i] + r[i] * 1.22 or hi[i] < c[i] - r[i] * 1.22 for i in range(3)): continue
                if len(sk.OBJ) > 1 and (((P - np.array(c)) / np.array(r)) ** 2).sum(1).max() < .75: sk.OBJ.remove(o); bpy.data.objects.remove(o); break
                m = o.modifiers.new("c", "BOOLEAN"); m.operation = "DIFFERENCE"; m.solver = "EXACT"; m.object = b; sk.pick(o); bpy.ops.object.modifier_apply(modifier="c")
                if not o.data.polygons:
                    if len(sk.OBJ) > 1: sk.OBJ.remove(o); bpy.data.objects.remove(o)
                    break
        for *_, b in C: bpy.data.objects.remove(b)
    return go
WR = dict(hauler=dict(hits=[((1.05, -1.0, 2.7), (.75, .8, .8)), ((-2.6, 1.7, 2.7), (1.0, .7, .75)), ((4.3, .75, 1.9), (.55, .6, .6))], gone=["Ladder", "Door", "Load"], t=3.4,
        put=dict(Wheel_FR=((3.7, -3.1, .30), (82, 0, 25)), Gate=((-6.3, .7, .28), (0, 80, 14))), add=dict(Bed=((0, 0, 0), (0, -9, 0)), Wheel_ML=((0, .10, 0), (-13, 0, 0))), body=((0, 0, -.10), (7.5, 2.5, 0))),
    dropship=dict(hits=[((1.2, -1.6, 2.5), (1.25, .9, 1.0)), ((-3.6, 1.6, 3.2), (.95, .9, .7)), ((5.2, .6, 1.8), (.9, .6, .55))], gone=["YokeR", "RamA_RampR", "RamB_RampR"], t=4,
        put=dict(Pod_FR=((3.6, -5.6, .56), (6, 8, 38)), Gear_FR=((0.4, -4.1, .22), (84, 10, 60))), add=dict(Pod_RR=((0, 0, -.35), (0, 34, -10)), Pod_FL=((0, 0, 0), (0, 16, 0)), Ramp=((0, 0, 0), (0, -20, 0))), body=((0, 0, -.46), (6, 3.0, 0))))
def wreck(n, root, size, views):
    """망가진 모습을 한 물체로 굳힌다: 뚫고, 부서진 자세로 놓고, 떨어진 부품을 땅에 두고, 구기고, 그을린다."""
    global WRECK
    W = WR[n]; name = n + "_wreck"; out = f"{root}/{name}"; os.makedirs(out, exist_ok=True); WRECK = torn(W["hits"]); kw, _ = globals()[n](); WRECK = None; parts = kw["parts"]; pv, pa = kw["pivots"], kw["parent"]; by = {o.name: o for o in parts}; at = {}; TW.clear()
    for o in parts:
        p = V(pv.get(o.name, (0, 0, 0))); o.data = o.data.copy(); o.data.transform(Matrix.Translation(-p)); at[o.name] = p; h = np.array(p)
        S = np.full(len(o.data.vertices), .10)
        for c, r in W["hits"]: d = (np.array([v.co for v in o.data.vertices]) + h - np.array(c)) / (np.array(r) * 1.9); S = np.maximum(S, 1.15 * np.exp(-(d ** 2).sum(1)))
        A = o.data.attributes.new("soot", "FLOAT", "POINT"); A.data.foreach_set("value", S)
    for o in parts[1:]: q = by[pa.get(o.name, "HullBody")]; o.parent = q; o.matrix_parent_inverse.identity(); o.location = at[o.name] - at[q.name]
    parts[0].location = at[parts[0].name]; bpy.context.view_layer.update(); M = kw["motion"](); mk.pose(M, "Break", W["t"]); E = lambda r: Euler([rad(v) for v in r]).to_matrix().to_4x4()
    for k, (p, r) in W["add"].items(): o = by[k]; o.matrix_basis = Matrix.Translation(p) @ o.matrix_basis @ E(r)
    B = by["HullBody"]; w0 = {k: by[k].matrix_basis.copy() for k in by if k.startswith("Wheel")}; B.matrix_basis = Matrix.Translation(W["body"][0]) @ E(W["body"][1]); bpy.context.view_layer.update(); low = {}
    G = {o.name: o.matrix_world.copy() for o in parts}
    for k, (p, r) in W["put"].items(): G[k] = Matrix.Translation(p) @ E(r)
    for o in list(parts):
        if o.name in W["gone"]: parts.remove(o); bpy.data.objects.remove(o); continue
    for o in parts: o.parent = None; g = G[o.name]; o.matrix_basis = Matrix.Identity(4); o.data.transform(g)
    for o in parts:                                                                        # 땅 밑으로 꺼진 부품은 끌어 올린다
        z = min(v.co.z for v in o.data.vertices)
        if o.name in W["put"] or o.name.startswith(("Wheel", "Gear")) and z < -.10: o.data.transform(Matrix.Translation((0, 0, -.05 - z)))
    sk.pick(parts); bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = "HullBody"; me = o.data; bm = bmesh.new(); bm.from_mesh(me); gl = [i for i, s in enumerate(o.material_slots) if s.material and s.material.name == "Glass"]; bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in gl], context="FACES")
    from mathutils import noise
    for v in bm.verts:                                                                     # 전체가 살짝 비틀리고 구겨진다
        q = noise.noise_vector(v.co * .75); f = min(1, max(0, v.co.z / .8)); v.co += q * .07 * f
    bm.to_mesh(me); bm.free(); dk = bpy.data.materials.get("rubber") or bpy.data.materials.new("rubber")
    for s in o.material_slots:
        if s.material is None or s.material.name in sk.EMIT: s.material = dk
    keep = sk.paint_shader; sk.paint_shader = soot_shader; bpy.context.view_layer.update()
    try: gk.finish(name, [o], out, pivots={}, size=size or 1024, scale=1, points={"Fx": W["hits"][0][0], "Fx2": W["hits"][1][0]}, wear=(1.1, .9))
    finally: sk.paint_shader = keep
    if views: gk.preview(out, name, views, res=(1000, 800))
    lod1(name, out)

if __name__ == "__main__" and REAL:
    import traceback
    A = sys.argv[sys.argv.index("--") + 1:]; root, size = A[0], int(A[1]); want = ALL + ["hauler_wreck", "dropship_wreck"] if A[2] == "all" else A[2].split(","); views = A[3].split(",") if len(A) > 3 and A[3] != "-" else []; films = [(c.split(":")[0], int(c.split(":")[1])) for c in A[4].split(",")] if len(A) > 4 and A[4] != "-" else []; CLAYMODE = not size; bad = 0
    for n in want:
        THRIFT = n != "hover_bike"
        try:
            start(); TW.clear(); wk = n.endswith("_wreck")
            if wk: wreck(n[:-6], root, size, views); continue
            kw, fit = globals()[n](); s = kw.pop("size")
            if size < 0: bpy.ops.wm.open_mainfile(filepath=f"{root}/{n}/{n}.blend"); rb.redo(n, f"{root}/{n}", kw["motion"], kw["info"], views, films); continue
            rb.done(n, root=root, size=min(size, s), views=views, films=films, **kw); out = f"{root}/{n}"
            if views: fit(); gk.preview(out, n + "_fit", ["left", "front"], res=(1000, 800))
            if views:
                for o in bpy.data.objects:
                    if o.name.startswith("HUMAN"): o.hide_render = True
                for t, p, d in EYES.get(n, []): snap(out, n, t, p, d)
            bpy.ops.wm.open_mainfile(filepath=f"{out}/{n}.blend"); lod1(n, out)
        except Exception: bad = 1; print("G 실패", n); traceback.print_exc()
    print("G 모두 끝, 실패" if bad else "G 모두 끝"); sys.stdout.flush()
