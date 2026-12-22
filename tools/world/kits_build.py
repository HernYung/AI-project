"""이어 붙이는 구조물 조각(갈래 build)과 생활 가구(갈래 living). 1 = 1m, 앞·바깥 = -Y. 세트 하나 = 텍스처 하나 = FBX 하나.
사용: gb.sh kits_build.py 출력폴더 크기 [세트…]        크기 0 = 굽지 않고 점토 그림과 동작 그림만
      gb.sh kits_build.py 출력폴더 scene              구워 둔 세트들을 이어 붙인 장면 두 장
세트마다 조각이 여럿이고, 조각의 움직이는 부품은 `조각_부품` 이름의 자식이다. 기준점은 `P_조각_Use`처럼 조각 이름이 들어간다.
격자는 outpost_kit과 같다: 4m 칸, 높이 3m, 바닥판 윗면 .25. 길 조각은 칸 가운데가 원점이고 -X에서 들어온다. 벽·문은 격자선 위 가운데가 원점.
  Catwalk_*: z=3(기둥 위)에 놓으면 윗면 3.25로 Floor_4m과 같다. Catwalk_Ladder는 Catwalk_End와 같은 자리(땅)에 놓는다. Catwalk_Stairs는 0에서 3.25까지 +X로 오른다.
  Pipe_*: 굵은 관 가운데 높이 .7, 가는 관 .48. Fence_4m은 왼쪽 기둥만 있다. 마지막에 Fence_Post를 놓는다. Tunnel_Joint의 +X 끝은 x=2 격자선에 세운 Gate(바깥이 -X)에 닿는다.
  벽에 붙는 가구는 등이 y=0. 벽등은 등이 y=0, 천장등은 윗면이 z=0.
동작 json: clips = 세트 전체를 합친 것, items = 조각마다 따로 떼어 놓은 부품 목록과 동작(길이, 소리·불꽃 사건)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *; import gear_kit as gk, motion_kit as mk
A = sys.argv[sys.argv.index("--") + 1:]; ROOT = A[0]; SCENE = A[1:2] == ["scene"]; SIZE = 0 if SCENE or len(A) < 2 else int(A[1]); ONLY = A[2:]
sk.PAL.update(white=((150, 150, 138), .6, 0, .8, .8), concrete=((122, 119, 108), .85, 0, .35, 1), sand=((116, 103, 78), .95, 0, 0, .7), red=((122, 42, 32), .6, 0, .6, .6), blue=((52, 78, 96), .7, 0, .3, .5), wood=((112, 78, 50), .6, 0, .3, .6), chalk=((44, 58, 50), .85, 0, 0, 1), water=((38, 96, 120), .2, 0, 0, .2), chrome=((150, 152, 150), .28, .85, .3, .5))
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

COL = [(-.64, 0), (-.64, .24), (-.45, 1.42), (-.45, 2.32), (-.6, 2.56), (-.6, 2.84), (-.44, 3), (.27, 3), (.36, 2.9), (.36, 0)]
def collar(x, s):
    """이음 기둥 반쪽. s = -1 왼끝(홈), 1 오른끝(혀). x = 끝면."""
    if s < 0:
        prism([(a, b) for a, b in COL if a < -.2] + [(-.11, 3), (-.11, 0)], x, x + .07, "dark", .01); prism([(.11, 0), (.11, 3), (.27, 3), (.36, 2.9), (.36, 0)], x, x + .07, "dark", .01); prism(COL, x + .068, x + .19, "dark", .02)
    else: prism(COL, x - .19, x, "dark", .02); box((x + .024, 0, 1.45), (.05, .19, 2.8), .012, m="steel")
    c = x - s * .1; f = F((c, -.45, 1.42), X, Z); f.rect(-.055, .055, .05, .85, .03, "gun", .02, .012); f.bolts([(0, .14), (0, .76)], .03, .024)
    g = F((c, -.64, .24), X, (0, .19, 1.18)); g.rect(-.06, .06, .08, 1.1, .035, "gun", .02, .012); g.bolts([(0, .18), (0, 1.0)], .035, .026); F((c, -.6, 2.56), X, Z).bolts([(0, .14)], 0, .035)

# ---------- 이 파일의 도구 ----------
def slab(x0, x1, y0, y1, z0, z1, m="dark", b=.012): return box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), b, seg=1, m=m)
def beam(p, q, w, h=None, m="dark", b=.008):
    """p에서 q까지 네모 막대. w = 가로, h = 위아래."""
    p, q = Vector(p), Vector(q); d = (q - p).normalized(); s = (Z if abs(d.z) < .95 else X).cross(d).normalized(); u = d.cross(s); o = box((0, 0, 0), ((q - p).length, w, h or w), b, seg=1, m=m); M = Matrix((d, s, u)).transposed().to_4x4(); M.translation = (p + q) / 2; o.data.transform(M); return o
def wire(pts, r, m="steel", n=3, close=False):
    """점들을 잇는 관. 면 수를 정할 수 있다."""
    P_ = [Vector(p) for p in pts]; bm = bmesh.new(); R = []; N = len(P_); u = None
    for i, p in enumerate(P_):
        a, b = (P_[i - 1], P_[(i + 1) % N]) if close else (P_[max(0, i - 1)], P_[min(N - 1, i + 1)]); d = (b - a).normalized(); u = (u - d * u.dot(d)) if u else d.cross(Z if abs(d.z) < .9 else X); u.normalize(); v = d.cross(u); R.append([bm.verts.new(p + (u * math.cos(2 * pi * k / n) + v * math.sin(2 * pi * k / n)) * r) for k in range(n)])
    for a, b in zip(R, R[1:] + (R[:1] if close else [])):
        for k in range(n): j = (k + 1) % n; bm.faces.new((a[k], a[j], b[j], b[k]))
    if not close: bm.faces.new(R[0][::-1]); bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return raw(bm, m)
def arc(c, r, a0, a1, n, u=X, v=Y): c = Vector(c); return [c + (u * math.cos(math.radians(a0 + (a1 - a0) * k / n)) + v * math.sin(math.radians(a0 + (a1 - a0) * k / n))) * r for k in range(n + 1)]
def lathe(prof, m, n=20, M=None, ph=0): return loft([(z, ngon(max(r, .0005), n, ph)) for r, z in prof], m, (1, 1), M)
def soft(c, s, m, k=3, n=4, M=None, seed=0, wob=0.0):
    """푹신한 덩어리(방석, 자루). s = 전체 크기, k = 모남(2면 공, 클수록 상자)."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=n - 1, use_grid_fill=True); ph = [random.Random(seed + i).uniform(0, 6) for i in range(3)]
    for v in bm.verts:
        p = v.co.copy(); v.co = p / sum(abs(a) ** k for a in p) ** (1 / k)
        if wob: v.co *= 1 + wob * math.sin(p.x * 3 + ph[0]) * math.cos(p.y * 2.6 + ph[1]) + wob * .6 * math.sin(p.z * 4 + p.x * 2 + ph[2])
        v.co = Vector((v.co.x * s[0] / 2, v.co.y * s[1] / 2, v.co.z * s[2] / 2))
    bm.transform(Matrix.Translation(c) @ (M or Matrix())); return raw(bm, m)
def grate(x0, x1, y0, y1, z, t=.035, gap=.075, m="gun"):
    """철망 발판: 세로 살과 받치는 가로 살."""
    bm = bmesh.new()
    def bar_(a0, a1, b0, b1, z0, z1): v = [bm.verts.new(p) for p in ((a0, b0, z0), (a1, b0, z0), (a1, b1, z0), (a0, b1, z0), (a0, b0, z1), (a1, b0, z1), (a1, b1, z1), (a0, b1, z1))]; [bm.faces.new([v[i] for i in q]) for q in ((4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
    n = max(1, round((x1 - x0) / gap)); [bar_(x0 + (x1 - x0) * (k + .5) / n - .011, x0 + (x1 - x0) * (k + .5) / n + .011, y0, y1, z - t, z) for k in range(n)]; n = max(1, round((y1 - y0) / .22)); [bar_(x0, x1, y0 + (y1 - y0) * (k + .5) / n - .01, y0 + (y1 - y0) * (k + .5) / n + .01, z - t, z - .012) for k in range(n)]
    return raw(bm, m)
def sweep(path, sec, m, closed=True, caps=False):
    """평면 길(path = [(x, y)…])을 따라 단면 sec = [(왼쪽으로, 위로)…](반시계)를 민다. 꺾이는 곳은 연귀로 맞춘다. 단면을 시계 방향으로 주면 안쪽을 보는 면이 된다."""
    P_ = [Vector((*p, 0)) for p in path]; bm = bmesh.new(); R = []
    for i, p in enumerate(P_):
        d0 = (P_[i] - P_[i - 1]).normalized() if i else (P_[1] - P_[0]).normalized(); d1 = (P_[i + 1] - P_[i]).normalized() if i < len(P_) - 1 else d0; s0, s1 = Z.cross(d0), Z.cross(d1); s = (s0 + s1).normalized(); k = 1 / s.dot(s0); R.append([bm.verts.new(p + s * (a * k) + Z * b) for a, b in sec])
    n = len(sec)
    for a, b in zip(R, R[1:]):
        for i in range(n if closed else n - 1): j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps: bm.faces.new(R[0][::-1]); bm.faces.new(R[-1])
    return raw(bm, m)
def hexhead(p, d, r=.03, m="steel"): p, d = Vector(p), Vector(d).normalized(); cyl(p, p + d * r * .7, r, 6, r2=r * .8, m=m)
def wheel(c, ax, R, r=.02, spokes=4, m="orange"):
    """손으로 돌리는 바퀴."""
    c, ax = Vector(c), Vector(ax).normalized(); u = ax.cross(Z if abs(ax.z) < .9 else X).normalized(); v = ax.cross(u); wire(arc(c, R, 0, 345, 23, u, v), r, m, 7, True); cyl(c - ax * r * 1.8, c + ax * r * 1.8, r * 2.4, 10, m="dark"); [wire([c + (u * math.cos(t) + v * math.sin(t)) * q for q in (r * 2, R)], r * .75, m, 6) for t in (2 * pi * k / spokes for k in range(spokes))]

# ---------- 세트 틀 ----------
KIT, PART, PT, MO = {}, [], [], {}; CURI = [""]; LOOP = ("Idle", "Work", "Walk", "Fly")
def item(kit):
    def d(f): KIT.setdefault(kit, []).append(f); return f
    return d
def P(suf=None, pivot=(0, 0, 0), parent=None):
    """지금까지 만든 조각을 이 물건의 부품으로 묶는다. 이름이 없으면 몸통. parent = 부모 부품의 뒷이름."""
    o = part(CURI[0] + (f"_{suf}" if suf else "")); PART.append((o, Vector(pivot), (CURI[0] + (f"_{parent}" if parent else "")) if suf else None, CURI[0]))
def pt(k, p): PT.append((f"{CURI[0]}_{k}", Vector(p), CURI[0]))
def mo(clip, suf, L, ease=None, **tr):
    c = MO.setdefault(CURI[0], {}).setdefault(clip, dict(length=L, loop=clip in LOOP, tracks={}, events=[])); c["length"] = max(L, c["length"]); c["tracks"][CURI[0] + (f"_{suf}" if suf else "")] = dict(tr, **(dict(ease=ease) if ease else {}))
def ev(clip, *E): MO[CURI[0]][clip]["events"] += [list(e) for e in E]
def ram(clip, L, a, b, f, bar, rod, n=20):
    """유압 막대: 몸통(bar)은 a에 달려 상대를 보고, 막대(rod)는 f(t)가 주는 자리(쉬는 자리 b)를 따라간다. xz 평면."""
    a, b = Vector(a), Vector(b); ang = lambda v: -math.degrees(math.atan2(v.z, v.x)); r, p = [], []; w = 0; q0 = Vector(f(0)); r0 = ang(q0 - a) - ang(b - a); w = (r0 + 180) % 360 - 180; pr = ang(q0 - a)
    for k in range(n + 1): t = L * k / n; q = Vector(f(t)); c = ang(q - a); w += (c - pr + 180) % 360 - 180; pr = c; r.append((round(t, 4), (0, round(w, 3), 0))); p.append((round(t, 4), tuple(round(v, 4) for v in q - b)))
    mo(clip, bar, L, "linear", rot=r); mo(clip, rod, L, "linear", rot=r, pos=p)
def clay():
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
        if m.name in sk.PAL: v = sk.PAL[m.name]; b.inputs["Base Color"].default_value = (*sk.lin(v[0]), 1); b.inputs["Roughness"].default_value = v[1]; b.inputs["Metallic"].default_value = v[2]
        elif m.name in sk.EMIT: c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 4
        else: b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .1; b.inputs["Alpha"].default_value = .5
FILM = {}                                                                            # 세트: [(조각, 동작, 장수, 보기)…]
def run(kit, gap=.7):
    out = f"{ROOT}/{kit}"; os.makedirs(out, exist_ok=True); start(); PART.clear(); PT.clear(); MO.clear(); off = {}; box_ = {}; total = 0
    for f in KIT[kit]:
        CURI[0] = f.__name__; n = len(PART); f()
        if sk.OBJ: raise Exception(f"{f.__name__}: 묶지 않은 조각")
        V = np.array([v.co for o, *_ in PART[n:] for v in o.data.vertices]); box_[f.__name__] = (V.min(0), V.max(0)); T = {o.name[len(f.__name__):]: sum(len(p.vertices) - 2 for p in o.data.polygons) for o, *_ in PART[n:]}; total += sum(T.values()); print("G", f.__name__, (V.max(0) - V.min(0)).round(2), T)
    print("G 합계", kit, total); area = sum((b[1][0] - b[0][0] + gap) * (b[1][1] - b[0][1] + gap) for b in box_.values()); W = max(math.sqrt(area) * 1.6, max(b[1][0] - b[0][0] for b in box_.values())); x = y = d = 0
    for k in sorted(box_, key=lambda k: box_[k][1][2] - box_[k][0][2]):                 # 낮은 것이 앞줄
        a, b = box_[k]
        if x and x + b[0] - a[0] > W: x = 0; y += d + gap; d = 0
        off[k] = Vector((x - a[0], y - a[1], 0)); x += b[0] - a[0] + gap; d = max(d, b[1] - a[1])
    for o, _, _, it in PART: o.data.transform(Matrix.Translation(off[it]))
    merged = {}
    for it, cl in MO.items():
        for c, v in cl.items():
            m = merged.setdefault(c, dict(length=v["length"], loop=v["loop"], tracks={}, events=[])); assert not v["loop"] or m["length"] == v["length"], f"{it}/{c}: 세트 안의 반복 길이가 다르다"; m["length"] = max(m["length"], v["length"]); m["tracks"].update(v["tracks"]); m["events"] += v["events"]
    info = dict(items={f.__name__: dict(parts=[o.name for o, _, _, it in PART if it == f.__name__], clips={c: dict(length=v["length"], loop=v["loop"], events=v["events"], parts=list(v["tracks"])) for c, v in MO.get(f.__name__, {}).items()}) for f in KIT[kit]})
    L = [o for o, *_ in PART]; piv = {o.name: tuple(p + off[it]) for o, p, _, it in PART}; par = {o.name: q for o, _, q, _ in PART if q}
    if SIZE: finish(kit, L, out, piv, {}, {n: (0, 0, 14 * (i + 1)) for i, n in enumerate(par)}, SIZE, 1, points={k: p + off[it] for k, p, it in PT})
    else:
        clay()
        for o in L: p = Vector(piv[o.name]); o.data.transform(Matrix.Translation(-p)); o.location = p
    for o in L: p = Vector(piv[o.name]); o.data.transform(Matrix.Translation(o.location - p)); o.location = p   # gear_kit은 이름이 Pip으로 시작하면(총의 표시등) 원점을 가운데로 옮긴다. Pipe_…도 걸리므로 되돌린다
    by = {o.name: o for o in L}; at = {o.name: o.location.copy() for o in L}
    def tie(o, q): d = o.location - at[q.name]; o.parent = q; o.matrix_parent_inverse.identity(); o.location = d
    [tie(by[a], by[b]) for a, b in par.items()]
    if SIZE:                                                                         # finish()는 모두 따로 내보낸다. 부품을 제 물건에 달아 다시 쓴다
        marks = []
        for k, p, it in PT: e = bpy.data.objects["P_" + k]; tie(e, by[it]); marks.append(e)
        bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{kit}.blend"); sk.pick(L + marks); bpy.ops.export_scene.fbx(filepath=f"{out}/{kit}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
    bpy.context.view_layer.update()
    if merged: mk.write(out, kit, merged, info)
    preview(out, kit, ("front",), None, (2000, 1250))
    open(f"{out}/done.txt", "w").write(kit); print("G 완료", kit)
    if not SIZE:
        for it, clip, n, view in FILM.get(kit, []): film(out, it, merged, clip, n, view, [o.name for o, _, _, i in PART if i == it])
def film(out, it, merged, clip, n, view, names):
    """조각 하나의 동작을 n장. 카메라는 쉬는 자세에 맞추고 조금 물러선다."""
    rest = {}; mk.pose(merged, None, 0, rest); preview(out, it, (view,), None, (620, 520), names); s = bpy.context.scene; s.camera.data.lens *= .62; L = MO[it][clip]["length"]; s.cycles.samples = 24
    for i in range(n): mk.pose(merged, clip, L * i / (n - 1), rest); bpy.context.view_layer.update(); s.render.filepath = f"{out}/film_{it}_{clip}_{i}.jpg"; bpy.ops.render.render(write_still=True)
    mk.pose(merged, None, 0, rest); bpy.context.view_layer.update()

# ==================== 철망 통로 ====================
DZ = .25                                                                             # 발판 윗면(바닥판과 같다)
def tread(x0, x1, y0, y1):
    """1m 남짓한 발판 칸들: 테두리 보 사이에 철망."""
    nx = max(1, round((x1 - x0) / 1.0)); w = (x1 - x0) / nx
    for k in range(nx): grate(x0 + w * k + .035, x0 + w * (k + 1) - .035, y0, y1, DZ - .004)
    for k in range(nx + 1): c = min(max(x0 + w * k, x0 + .035), x1 - .035); slab(c - .035, c + .035, y0, y1, .1, DZ, "dark", .008)
def sill(p, q, s=1):
    """발판 옆 세로 보: 어두운 보에 도장판을 볼트로 댔다. s = 바깥쪽(p→q의 왼쪽이 +1)."""
    p, q = Vector((*p, 0)), Vector((*q, 0)); L = (q - p).length; d = (q - p) / L; n = Z.cross(d) * s; a = n * -.05; beam(p + a + Z * .12, q + a + Z * .12, .1, .26, "dark", .012); f = F(p, d, Z) if s < 0 else F(q, -d, Z); k = max(1, round(L / 1.0)); w = L / k
    for i in range(k): f.rect(w * i + .02, w * (i + 1) - .02, .03, .215, .03, "paint" if i % 3 != 1 else "paint2", .03, .014); f.bolts([(w * i + .1, .12), (w * (i + 1) - .1, .12)], .03, .02)
def fence(p, q, ends=(0, 0), h=1.1, z=DZ, gap=1.0):
    """난간. 기둥은 이음매에서 반 칸 들어간 자리라 이어 붙이면 간격이 고르다."""
    p, q = Vector((*p, z)), Vector((*q, z)); L = (q - p).length; d = (q - p) / L; n = max(1, round(L / gap)); XS = [L * (k + .5) / n for k in range(n)] + ([.03] if ends[0] else []) + ([L - .03] if ends[1] else [])
    for x in XS: a = p + d * x; beam(a - Z * .1, a + Z * (h - .02), .045, .075, "gun", .008); beam(a + Z * .015, a + Z * .05, .10, .14, "dark", .008); beam(a + Z * .3, a + Z * .72, .062, .05, "paint", .008)
    cyl(p + Z * h, q + Z * h, .034, 10, m="steel"); [cyl(p + Z * h * k, q + Z * h * k, .018, 6, m="steel") for k in (.42, .71)]; beam(p + Z * .065, q + Z * .065, .016, .13, "paint2", .004)
@item("kit_catwalk")
def Catwalk_4m():
    tread(-2, 2, -.95, .95)
    for s in (-1, 1): sill((-2, s), (2, s), s); fence((-2, s * .95), (2, s * .95))
    beam((-1.9, -.9, .07), (1.9, .9, .07), .06, .05, "gun"); beam((-1.9, .9, .06), (1.9, -.9, .06), .06, .05, "gun"); P()
@item("kit_catwalk")
def Catwalk_2m():
    tread(-1, 1, -.95, .95)
    for s in (-1, 1): sill((-1, s), (1, s), s); fence((-1, s * .95), (1, s * .95))
    P()
def arm_y(): n0 = len(sk.OBJ); tread(0, 1.0, -.95, .95); xf(n0, mv(0, 1, 0) @ rz(90))
@item("kit_catwalk")
def Catwalk_Corner():
    """-X에서 들어와 +Y로 나간다."""
    tread(-2, 1, -.95, .95); arm_y(); sill((-2, -1), (1, -1), -1); sill((1, -1), (1, 2), -1); sill((-2, 1), (-1, 1), 1); sill((-1, 1), (-1, 2), 1); fence((-2, -.95), (.95, -.95), (0, 1)); fence((.95, -.95), (.95, 2)); fence((-2, .95), (-.95, .95), (0, 1)); fence((-.95, .95), (-.95, 2)); P()
@item("kit_catwalk")
def Catwalk_Tee():
    """-X, +X, +Y 세 갈래."""
    tread(-2, 2, -.95, .95); arm_y(); sill((-2, -1), (2, -1), -1); fence((-2, -.95), (2, -.95))
    for s in (-1, 1): sill((s, 1), (s * 2, 1), s); sill((s, 1), (s, 2), -s); fence((s * .95, .95), (s * 2, .95), (1, 0)); fence((s * .95, .95), (s * .95, 2))
    P()
@item("kit_catwalk")
def Catwalk_End():
    """-X에서 들어와 x=0에서 끝난다. 끝의 여닫이 난간 앞에 사다리가 온다."""
    tread(-2, 0, -.95, .95)
    for s in (-1, 1): sill((-2, s), (0, s), s); fence((-2, s * .95), (-.05, s * .95), (0, 1)); fence((-.05, s * .95), (-.05, s * .42), (0, 1), gap=2)
    sill((0, -1), (0, 1), -1); F((0, 0, DZ), X, Y).hazard(-.16, -.04, -.4, .4, 4, 0); P()
    x, y = -.05, .36; cyl((x, y, .5), (x, y, 1.3), .03, 10, m="dark"); [cyl((x, y, z), (x, -.36, z), .026, 8, m="orange") for z in (.56, 1.24)]; cyl((x, -.36, .56), (x, -.36, 1.24), .026, 8, m="orange"); beam((x, y, .9), (x, -.34, .9), .02, .16, "hazard", .006); box((x, -.39, .9), (.05, .07, .12), .01, seg=1, m="dark"); P("Gate", (x, y, .9))
    mo("Open", "Gate", 1.2, rot=[(0, (0, 0, 0)), (.15, (0, 0, 3)), (.95, (0, 0, -97)), (1.07, (0, 0, -92)), (1.2, (0, 0, -94))]); ev("Open", (.1, "beep"), (.95, "thud")); pt("Use", (-.7, 0, DZ))
@item("kit_catwalk")
def Catwalk_Rail_4m(): fence((-2, 0), (2, 0), z=0); P()
@item("kit_catwalk")
def Catwalk_Rail_2m(): fence((-1, 0), (1, 0), z=0); P()
@item("kit_catwalk")
def Catwalk_Leg():
    """통로 밑 다리. 원점 = 땅, 높이 3m. 통로 길 방향 = X."""
    for s in (-1, 1):
        beam((0, s * 1.15, .1), (0, s * .82, 2.8), .16, .2, "dark", .02); [F((e * .1, s * 1.15, .1), Y * e, (0, -s * .33, 2.7)).rect(-.065, .065, *z, .025, "paint", .02, .012) for e in (-1, 1) for z in ((.35, 1.2), (1.35, 2.3))]
        loft([(0, octa(.3, .1)), (.07, octa(.3, .1)), (.2, octa(.15, .05))], "gun", M=mv(0, s * 1.15, 0)); [hexhead((a * .2, s * 1.15 + b * .2, .07), Z, .032) for a in (-1, 1) for b in (-1, 1)]; poly([(.08, 2.3), (.42, 2.82), (-.42, 2.82), (-.08, 2.3)], *sorted((s * .78, s * .86)), .01, m="gun")
    beam((0, -.98, 2.9), (0, .98, 2.9), .26, .2, "gun", .02); beam((0, -1.08, .7), (0, .9, 2.25), .05, .07, "steel"); beam((0, 1.08, .7), (0, -.9, 2.25), .05, .07, "steel"); beam((0, -1.06, .65), (0, 1.06, .65), .08, .1, "dark"); cyl((-.05, 0, 1.5), (.05, 0, 1.5), .11, 8, .01, m="gun"); P()
@item("kit_catwalk")
def Catwalk_Stairs():
    """0에서 3.25까지 +X로 오른다. 폭은 통로와 같다."""
    n = 16; run_ = 4 / n; r = 3.25 / n; d = Vector((4, 0, 3.25)).normalized(); nn = Vector((-d.z, 0, d.x))
    for s in (-1, 1):
        poly([(-2, 0), (-1.72, 0), (2, 3.02), (2, 3.25), (1.9, 3.25), (-2, .2)], *sorted((s * .9, s * 1.0)), .01, m="dark")
        for k in range(4): g = F((-1.8 + k * .93, s * 1.0, .08 + k * .93 * .8125), d * -s, nn); g.rect(*sorted((-s * .06, -s * 1.14)), -.075, .075, .03, "paint" if k % 2 == 0 else "paint2", .03, .014); g.bolts([(-s * .14, 0), (-s * 1.06, 0)], .03, .02)
        for x in (-1.75, -.58, .58, 1.75): z = (x + 2) * .8125; beam((x, s * .95, z + .05), (x, s * .95, z + 1.18), .045, .075, "gun")
        for h, w, k in ((1.18, .034, 10), (.8, .018, 6), (.48, .018, 6)): cyl((-1.75, s * .95, .203 + h), (1.75, s * .95, 3.047 + h), w, k, m="steel")
        wire([(-1.75, s * .95, 1.383), (-1.95, s * .95, 1.3), (-1.95, s * .95, .75), (-1.75, s * .95, .7)], .03, "steel", 8); cyl((1.75, s * .95, 4.227), (2, s * .95, 4.35), .034, 10, m="steel")
    for k in range(n):
        x, z = -2 + run_ * k, r * (k + 1); grate(x + .02, x + run_ + (.04 if k < n - 1 else 0), -.9, .9, z, .03, .07); slab(x, x + .035, -.9, .9, z - .06, z + .003, "hazard" if k in (0, n - 1) else "gun", .005)
    for s in (-1, 1): beam((1.8, s * .85, 0), (1.8, s * .85, 2.85), .12, .12, "gun", .015); slab(1.62, 1.98, s * .85 - .16, s * .85 + .16, 0, .05, "dark"); beam((1.75, s * .85, .4), (.3, s * .92, 1.72), .06, .06, "gun")
    P()
@item("kit_catwalk")
def Catwalk_Ladder():
    """Catwalk_End와 같은 자리에 놓는다(땅). 오르는 쪽 = +X에서 -X를 본다."""
    x = .16
    for s in (-1, 1): wire([(x, s * .27, .02), (x, s * .27, 4.1), (x - .05, s * .27, 4.28), (x - .18, s * .3, 4.33), (x - .24, s * .33, 4.2), (x - .24, s * .33, 3.26)], .028, "steel", 8); slab(0, x + .03, s * .27 - .035, s * .27 + .035, 3.03, 3.13, "dark"); slab(x - .12, x + .12, s * .27 - .07, s * .27 + .07, 0, .035, "dark")
    for k in range(11): z = .3 + k * .287; cyl((x, -.27, z), (x, .27, z), .018, 6, m="steel"); slab(x - .022, x + .022, -.2, .2, z + .008, z + .024, "rubber", .003)
    hoop = lambda z: [Vector((x, -.27, z))] + arc((x + .3, 0, z), .4, -100, 100, 10) + [Vector((x, .27, z))]
    for z in (2.2, 2.9, 3.6, 4.2): h = hoop(z); [beam(a, b, .012, .05, "orange" if z == 2.2 else "gun", 0) for a, b in zip(h, h[1:])]
    for i in (2, 4, 6, 8, 10): beam(hoop(2.2)[i], hoop(4.2)[i], .035, .01, "gun", 0)
    P(); pt("Use", (.75, 0, 0))

# ==================== 관 ====================
PZ, R1 = .7, .3                                                                      # 굵은 관 높이와 반지름
def flange(p, d, r=R1, t=.06):
    """이음테 반쪽: p에서 끝나고 d의 반대쪽으로 두껍다. 이웃 반쪽과 만나 하나가 된다."""
    p, d = Vector(p), Vector(d).normalized(); cyl(p - d * t, p, r * 1.33, 16, .008, m="dark"); u = d.cross(Z if abs(d.z) < .9 else X).normalized(); v = d.cross(u); [hexhead(p - d * t + (u * math.cos(a) + v * math.sin(a)) * r * 1.19, -d, .028) for a in (pi / 8 + k * pi / 4 for k in range(8))]
def big(a, b, skin_=True):
    """굵은 관 곧은 토막: 어두운 관에 도장한 단열 통을 씌우고 띠로 조였다."""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); L = (b - a).length; cyl(a, b, R1 * .86, 18, m="gun")
    if skin_ and L > .5:
        n = max(1, round(L / 1.6)); w = (L - .28) / n
        for k in range(n): s = .14 + w * k; cyl(a + d * (s + .04), a + d * (s + w - .04), R1, 20, .02, m="paint" if k % 2 == 0 else "paint2"); [cyl(a + d * (s + t - .022), a + d * (s + t + .022), R1 * 1.05, 20, m="dark") for t in (.2, w - .2)]
def sleeve(a, b, m="paint"): cyl(a, b, R1, 20, .02, m=m)
def bend(pts, L=None):
    wire(pts, R1 * .98, "paint", 20); N = len(pts) - 1
    for i in L or (0, N // 2, N): t = (pts[min(i + 1, N)] - pts[max(i - 1, 0)]).normalized(); cyl(pts[i] - t * .025, pts[i] + t * .025, R1 * 1.06, 20, m="dark")
@item("kit_pipes")
def Pipe_Big_4m():
    big((-2, 0, PZ), (2, 0, PZ)); flange((-2, 0, PZ), -X); flange((2, 0, PZ), X); [hexhead((x, 0, PZ + R1 - .01), Z, .035) for x in (-.55, .55)]; f = front(-R1 + .01, PZ); f.rect(-.16, .16, -.07, .07, .035, "gun", .03, .01); f.lamp(-.09, .09, -.012, .012, .035, "EmitGreen", .012); P()
@item("kit_pipes")
def Pipe_Big_2m(): big((-1, 0, PZ), (1, 0, PZ)); flange((-1, 0, PZ), -X); flange((1, 0, PZ), X); P()
@item("kit_pipes")
def Pipe_Big_Elbow():
    """-X에서 +Y로."""
    big((-2, 0, PZ), (-1, 0, PZ), False); big((0, 1, PZ), (0, 2, PZ), False); sleeve((-1.9, 0, PZ), (-1.03, 0, PZ), "paint2"); sleeve((0, 1.03, PZ), (0, 1.9, PZ), "paint2"); bend(arc((-1, 1, PZ), 1, -90, 0, 9), (0, 3, 6, 9)); flange((-2, 0, PZ), -X); flange((0, 2, PZ), Y); P()
@item("kit_pipes")
def Pipe_Big_Riser():
    """-X에서 들어와 위(z=3)로."""
    big((-2, 0, PZ), (-.8, 0, PZ), False); sleeve((-1.9, 0, PZ), (-.83, 0, PZ)); bend(arc((-.8, 0, PZ + .8), .8, -90, 0, 8, X, Z)); big((0, 0, 1.5), (0, 0, 3)); flange((-2, 0, PZ), -X); flange((0, 0, 3), Z); beam((-.3, 0, 0), (-.3, 0, .5), .2, .2, "dark", .02); slab(-.58, -.02, -.28, .28, 0, .06, "gun"); P()
@item("kit_pipes")
def Pipe_Big_Tee():
    """-X, +X, +Y."""
    big((-2, 0, PZ), (2, 0, PZ), False); [sleeve((s * 1.9, 0, PZ), (s * .5, 0, PZ)) for s in (-1, 1)]; big((0, 0, PZ), (0, 2, PZ), False); sleeve((0, .5, PZ), (0, 1.9, PZ), "paint2"); lathe([(.2, -.42), (.36, -.34), (.42, -.12), (.42, .12), (.36, .34), (.2, .42)], "gun", 8, mv(0, 0, PZ), pi / 8)
    [cyl(Vector((0, 0, PZ)) + d * .3, Vector((0, 0, PZ)) + d * .48, .37, 16, .015, m="dark") for d in (-X, X, Y)]; cyl((0, 0, PZ + .4), (0, 0, PZ + .5), .13, 8, .01, m="orange"); flange((-2, 0, PZ), -X); flange((2, 0, PZ), X); flange((0, 2, PZ), Y); P()
@item("kit_pipes")
def Pipe_Valve():
    """굵은 관 2m 가운데의 개폐기. 바퀴가 돌며 축이 솟고, 압력 바늘이 넘어간다."""
    big((-1, 0, PZ), (1, 0, PZ), False); [sleeve((s * .9, 0, PZ), (s * .52, 0, PZ), "paint2") for s in (-1, 1)]; flange((-1, 0, PZ), -X); flange((1, 0, PZ), X); [cyl((s * .36, 0, PZ), (s * .5, 0, PZ), .39, 16, .01, m="dark") for s in (-1, 1)]
    loft([(.28, octa(.3, .1, .3)), (.46, octa(.37, .12, .34)), (.92, octa(.37, .12, .34)), (1.1, octa(.2, .06, .2)), (1.16, octa(.27, .08, .27)), (1.24, octa(.27, .08, .27))], "paint"); [hexhead((a * .2, b * .2, 1.24), Z, .03) for a in (-1, 1) for b in (-1, 1)]
    for s in (-1, 1): beam((s * .13, 0, 1.22), (s * .1, 0, 1.62), .07, .05, "gun")
    slab(-.15, .15, -.06, .06, 1.6, 1.68, "dark"); beam((0, 0, 0), (0, 0, .3), .26, .26, "dark", .02); slab(-.34, .34, -.3, .3, 0, .05, "gun")
    cyl((0, -.42, .78), (0, -.33, .78), .15, 20, .01, m="dark"); cyl((0, -.4215, .78), (0, -.424, .78), .125, 20, m="white"); [box((.1 * math.cos(a), -.426, .78 + .1 * math.sin(a)), (.028, .003, .008), 0, (0, -a, 0), m="rubber" if a > .3 else "red") for a in np.linspace(-.6, pi + .6, 9)]; P()
    cyl((0, 0, 1.2), (0, 0, 1.86), .03, 8, m="steel"); wheel((0, 0, 1.8), Z, .27, .022, 5); P("Wheel", (0, 0, 1.8))
    beam((0, -.43, .76), (0, -.43, .87), .005, .014, "red", 0); cyl((0, -.434, .78), (0, -.424, .78), .016, 8, m="dark"); P("Needle", (0, -.43, .78))
    mo("Open", "Wheel", 2.6, rot=[(0, (0, 0, 0)), (.25, (0, 0, -12)), (.9, (0, 0, 250)), (1.1, (0, 0, 262)), (1.9, (0, 0, 560)), (2.6, (0, 0, 720))], pos=[(0, (0, 0, 0)), (2.6, (0, 0, .12))]); mo("Open", "Needle", 2.6, rot=[(0, (0, 0, 0)), (.8, (0, 0, 0)), (2.0, (0, 78, 0)), (2.25, (0, 66, 0)), (2.6, (0, 70, 0))]); ev("Open", (.9, "steam"), (2.5, "thud"))
    mo("Idle", "Needle", 3.0, rot=[(0, (0, 0, 0)), (.4, (0, 3, 0)), (.7, (0, -1, 0)), (1.6, (0, 2, 0)), (2.0, (0, -3, 0)), (3.0, (0, 0, 0))]); pt("Use", (0, -.9, 0)); pt("Fx", (.37, 0, 1.15))
@item("kit_pipes")
def Pipe_Ground():
    """-X에서 들어와 땅속으로."""
    big((-2, 0, PZ), (-1, 0, PZ), False); sleeve((-1.9, 0, PZ), (-1.03, 0, PZ)); bend(arc((-1, 0, -.3), 1, 90, 0, 10, X, Z), (0, 4)); flange((-2, 0, PZ), -X); loft([(-.25, octa(.72, .22)), (.12, octa(.72, .22)), (.2, octa(.64, .2))], "concrete"); cyl((0, 0, .18), (0, 0, .3), .42, 16, .02, m="dark"); [hexhead((.5 * a, .5 * b, .2), Z, .04) for a in (-1, 1) for b in (-1, 1)]; P()
@item("kit_pipes")
def Pipe_Support():
    """굵은 관 받침."""
    for s in (-1, 1): beam((0, s * .42, .04), (0, s * .3, .5), .14, .1, "dark", .012); slab(-.17, .17, s * .42 - .13, s * .42 + .13, 0, .05, "gun")
    n0 = len(sk.OBJ); poly([(-.37, .28), (.37, .28), (.37, .52), (.33, .7), (.29, .56), (.18, .42), (0, .36), (-.18, .42), (-.29, .56), (-.33, .7), (-.37, .52)], -.09, .09, .008, m="paint"); xf(n0, rz(90)); h = [Vector((0, math.cos(a) * .335, PZ + math.sin(a) * .335)) for a in np.linspace(0, pi, 9)]; [beam(a, b, .1, .02, "steel", 0) for a, b in zip(h, h[1:])]; P()
THIN = [(-.17, .48), (0, .48), (.17, .48)]; TR = .06; TM = ("paint2", "gun", "copper")
def clampz(x, ax=X, z=.48):
    c = Vector(x); s = Z.cross(ax); beam(c - s * .27 + Z * z, c + s * .27 + Z * z, .07, .15, "dark", .012); [hexhead(c + s * k + Z * (z + .075), Z, .022) for k in (-.24, .24)]
@item("kit_pipes")
def Pipe_Thin_4m():
    """가는 관 셋 묶음. 높이 .48."""
    [cyl((-2, y, z), (2, y, z), TR, 10, m=m) for (y, z), m in zip(THIN, TM)]; [clampz((x, 0, 0)) for x in (-1.96, -.66, .66, 1.96)]; [(beam((x, 0, .4), (x, 0, .05), .08, .1, "gun"), slab(x - .14, x + .14, -.2, .2, 0, .05, "dark")) for x in (-.66, .66)]; P()
@item("kit_pipes")
def Pipe_Thin_Elbow():
    """-X에서 +Y로."""
    for (y, z), m in zip(THIN, TM): wire([(-2, y, z)] + arc((-.7, .7, z), .7 - y, -90, 0, 6) + [(-y, 2, z)], TR, m, 10)
    clampz((-1.96, 0, 0)); clampz((0, 1.96, 0), Y); clampz((-.9, 0, 0)); clampz((0, .9, 0), Y); beam((-.9, 0, .4), (-.9, 0, .05), .08, .1, "gun"); slab(-1.04, -.76, -.2, .2, 0, .05, "dark"); P()
@item("kit_pipes")
def Pipe_Thin_Box():
    """가는 관이 모이는 갈래 상자: -X, +X, +Y."""
    [cyl((s * 2, y, z), (s * .3, y, z), TR, 10, m=m) for s in (-1, 1) for (y, z), m in zip(THIN, TM)]; [cyl((-y, 2, z), (-y, .3, z), TR, 10, m=m) for (y, z), m in zip(THIN, TM)]; clampz((-1.96, 0, 0)); clampz((1.96, 0, 0)); clampz((0, 1.96, 0), Y)
    loft([(0, octa(.3, .08)), (.1, octa(.3, .08)), (.2, octa(.42, .1)), (.95, octa(.42, .1)), (1.05, octa(.34, .08))], "dark"); f = front(-.42, .2); f.rect(-.33, .33, .06, .72, .05, "paint", .07, .025); f.bolts([(a, b) for a in (-.26, .26) for b in (.13, .65)], .05, .02); f.lamp(-.12, .12, .56, .59, .05, "EmitAmber", .012); f.grab(0, .4, .22, .05); top(1.05).rect(-.26, .26, -.26, .26, .03, "paint", .06, .015); [cyl(d * .4 + Z * .48 + Z.cross(d) * k, d * .5 + Z * .48 + Z.cross(d) * k, .08, 10, m="steel") for d in (-X, X, Y) for k in (-.17, 0, .17)]; P()
@item("kit_pipes")
def Pipe_Thin_Ground():
    """-X에서 들어와 땅속으로."""
    for (y, z), m in zip(THIN, TM): wire([(-2, y, z)] + arc((-.35, y, z - .35), .35, 90, 0, 5, X, Z) + [(0, y, -.2)], TR, m, 10)
    clampz((-1.96, 0, 0)); clampz((-.9, 0, 0)); beam((-.9, 0, .4), (-.9, 0, 0), .08, .1, "gun"); loft([(-.2, octa(.3, .08, .4)), (.08, octa(.3, .08, .4)), (.13, octa(.25, .07, .35))], "concrete"); [cyl((0, y, .1), (0, y, .19), .082, 10, m="dark") for y, _ in THIN]; P()

# ==================== 막는 것 ====================
def post(x=0):
    loft([(0, octa(.2, .06)), (.06, octa(.2, .06)), (.12, octa(.09, .03))], "dark", M=mv(x, 0, 0)); beam((x, 0, .05), (x, 0, 2.3), .12, .12, "gun", .015); [slab(x - .075, x + .075, -.075, .075, z, z + .3, "paint", .01) for z in (.35, 1.5)]
    for s in (-1, 1): beam((x, 0, 2.24), (x, s * .3, 2.62), .06, .05, "gun"); hexhead((x + s * .14, -.14, .06), Z, .028)
@item("kit_barrier")
def Fence_4m():
    """바깥 = -Y. 기둥은 왼쪽 끝(-X)에만 있다."""
    post(-2); x0, x1, z0, z1 = -1.93, 1.93, .12, 2.16; [cyl((x0 - .06, 0, z), (x1 + .06, 0, z), .028, 8, m="steel") for z in (z0, 1.14, z1)]; bm = bmesh.new(); g = .13; H = z1 - z0; T = []
    for s in (-1, 1):                                                                # 마름모 철망: 두 방향 철사
        for k in range(int((x1 - x0 + H) / g) + 1):
            c = x0 - H + g * k if s > 0 else x0 + g * k; a = max(0, x0 - c) if s > 0 else max(0, c - x1); b = min(H, x1 - c) if s > 0 else min(H, c - x0)
            if b - a > .05: T.append(((c + s * a, s * .004, z0 + a), (c + s * b, s * .004, z0 + b)))
    for p, q in T: p, q = Vector(p), Vector(q); d = (q - p).normalized(); u = d.cross(Y) * .006; v = Y * .006; R_ = [[bm.verts.new(e + w) for w in (u, -u * .5 + v, -u * .5 - v)] for e in (p, q)]; [bm.faces.new((R_[0][i], R_[0][(i + 1) % 3], R_[1][(i + 1) % 3], R_[1][i])) for i in range(3)]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "steel")
    [cyl((-2, s * .3, 2.6), (2, s * .3, 2.6), .008, 4, m="steel") for s in (-1, 1)]; n = 20; wire([(-2 + 4 * k / (n * 9), .23 * math.cos(2 * pi * k / 9), 2.62 + .23 * math.sin(2 * pi * k / 9)) for k in range(n * 9 + 1)], .009, "steel", 3); bm = bmesh.new()
    for k in range(0, n * 9, 3):                                                     # 가시: 앞뒤로 보이게 납작한 세모 두 장씩
        a = 2 * pi * k / 9; c = Vector((-2 + 4 * k / (n * 9), .23 * math.cos(a), 2.62 + .23 * math.sin(a))); t = Vector((0, -math.sin(a), math.cos(a))); r = Vector((0, math.cos(a), math.sin(a))); [bm.faces.new([bm.verts.new(c + v) for v in q]) for q in ((t * .035, r * .014, -t * .035), (-t * .035, r * .014, t * .035))]
    raw(bm, "steel"); f = front(-.03, 0); f.rect(-.3, .3, 1.25, 1.6, .02, "paint2", .04, .008); f.hazard(-.24, .24, 1.3, 1.38, 5, .02); f.pan([(-.09, 1.42), (.09, 1.42), (0, 1.56)], .008, "hazard", 0, .02); P()
@item("kit_barrier")
def Fence_Post(): post(0); P()
JER = [(-.4, 0), (-.4, .14), (-.2, .42), (-.13, 1.1), (.13, 1.1), (.2, .42), (.4, .14), (.4, 0)]
def jersey(L):
    """콘크리트 방벽: 양 끝을 쇠 틀로 감싸고 위에 쇠 덮개를 씌웠다. 오른끝의 혀가 이웃 속으로 들어간다."""
    h = L / 2; prism(JER, -h + .16, h - .16, "concrete", .02); big_ = [(a * 1.1, b * (1.04 if b > 1 else 1)) for a, b in JER]; prism(big_, -h, -h + .17, "dark", .015); prism(big_, h - .17, h, "dark", .015); slab(h - .01, h + .045, -.07, .07, .2, .95, "steel"); prism([(-.17, 1.02), (-.16, 1.16), (-.1, 1.2), (.1, 1.2), (.16, 1.16), (.17, 1.02)], -h + .15, h - .15, "paint", .012)
    for s in (-1, 1):
        f = F((0, s * .2, .42), X * -s, (0, -s * .07, .68)); f.bolts([(q * (h - .085), z) for z in (.12, .55) for q in (-1, 1)], .02, .03); f.hazard(-.42, .42, .3, .46, 6, .002)
        for x in ([-1.15, 1.15] if L > 3 else []): f.rect(x - .42, x + .42, .1, .58, .035, "paint2", .08, .018); f.bolts([(x + a, b) for a in (-.34, .34) for b in (.18, .5)], .035, .022)
        for x in ([-1.0, 1.0] if L > 3 else [0]): slab(x - .16, x + .16, *sorted((s * .3, s * .403)), 0, .09, "rubber", 0)
    for x in ([-1.2, 1.2] if L > 3 else [0]): wire([(x - .12, 0, 1.18), (x - .1, 0, 1.3), (x + .1, 0, 1.3), (x + .12, 0, 1.18)], .022, "steel", 6)
@item("kit_barrier")
def Barrier_4m(): jersey(4); P()
@item("kit_barrier")
def Barrier_2m(): jersey(2); P()
def bags(rows, at, seed=1, L=.6):
    """rows = [(앞뒤 줄들, 벽을 따라 간 자리들)…] 아래층부터. at(s, y) → (자리, 각도)."""
    R = random.Random(seed)
    for i, (ys, S) in enumerate(rows):
        for y in ys:
            for s in S: p, a = at(s, y); soft((p[0], p[1], .11 + .185 * i), (L * R.uniform(1.0, 1.1), .42, .25), "sand" if R.random() > .25 else "blanket", 3.2, 4, rz(a + R.uniform(-5, 5)) @ Matrix.Rotation(R.uniform(-.05, .05), 4, "X"), R.randrange(999), .05)
@item("kit_barrier")
def Sandbag_4m():
    g = 4 / 7; full = [-2 + g * (k + .5) for k in range(7)]; half = [-2 + g * k for k in range(1, 7)]; bags([((-.18, .18), full), ((-.17, .17), half), ((-.16, .16), full), ((0,), half), ((0,), full[1:-1])], lambda s, y: ((s, y), 0), 3); P()
@item("kit_barrier")
def Sandbag_Curve():
    """반지름 2m 원호. -X에서 +Y로 이어진다(모서리)."""
    def at(s, y): a = math.radians(-90 + s); r = 2 - y; return ((-2 + r * math.cos(a), 2 + r * math.sin(a)), s)
    f, h = [9 + 18 * k for k in range(5)], [18 * k for k in range(1, 5)]; bags([((-.18, .18), f), ((-.17, .17), h), ((-.16, .16), f), ((0,), h), ((0,), f[1:-1])], at, 5); P()
@item("kit_barrier")
def Boom():
    """차단기: 팔이 x=-1.7의 축에서 +X로 4m를 막는다. 받는 기둥까지 한 물건."""
    x = -1.7; loft([(0, octa(.36, .1, .34)), (.1, octa(.36, .1, .34)), (.18, octa(.26, .07, .24)), (.78, octa(.22, .06, .2)), (.9, octa(.28, .08, .13)), (1.12, octa(.28, .08, .13))], "dark", M=mv(x, .16, 0)); f = F((x, -.075, .2), X, (0, .035, .6)); f.rect(-.17, .17, .03, .52, .05, "paint", .05, .025); f.lamp(-.03, .03, .16, .4, .05, "EmitAmber", .015); f.bolts([(a, b) for a in (-.12, .12) for b in (.08, .47)], .05, .02)
    cyl((x, -.02, 1.0), (x, .06, 1.0), .16, 16, .01, m="steel"); cyl((x, .16, 1.12), (x, .16, 1.17), .1, 10, m="gun"); cyl((x, .16, 1.17), (x, .16, 1.27), .07, 12, .015, m="EmitAmber"); F((x, .4, .2), -X, Z).louv(-.12, .12, .12, .42, 5, -.02, .03)
    loft([(0, octa(.24, .07)), (.08, octa(.24, .07)), (.16, octa(.11, .03)), (.88, octa(.11, .03))], "dark", M=mv(2.35, -.1, 0)); [slab(2.29, 2.41, -.1 + s * .1 - .025, -.1 + s * .1 + .025, .8, 1.16, "paint") for s in (-1, 1)]; slab(2.27, 2.43, -.2, 0, .84, .92, "rubber"); P()
    cyl((x, -.2, 1), (x, .02, 1), .13, 16, .015, m="gun"); poly([(x - .75, .82), (x - .3, .86), (x + .1, .91), (x + .1, 1.09), (x - .3, 1.14), (x - .75, 1.18)], -.18, -.04, .015, m="dark"); [slab(x - .92 + .2 * k, x - .75 + .2 * k, -.24, .02, .8, 1.2, "paint2", .02) for k in range(2)]; poly([(x + .1, .91), (2.42, .95), (2.42, 1.05), (x + .1, 1.09)], -.145, -.055, .01, m="white")
    for k in range(6): q = x + .35 + .62 * k; poly([(q, .925), (q + .26, .925), (q + .36, 1.045), (q + .1, 1.045)], -.15, -.05, .004, m="red")
    [slab(q - .05, q + .05, -.14, -.06, 1.03, 1.1, "EmitRed", .004) for q in (-.2, 1.3)]; P("Arm", (x, -.1, 1))
    mo("Open", "Arm", 2.6, rot=[(0, (0, 0, 0)), (.3, (0, 1.2, 0)), (1.9, (0, -80, 0)), (2.15, (0, -75, 0)), (2.4, (0, -78.5, 0)), (2.6, (0, -78, 0))]); ev("Open", (0, "beep"), (.3, "beep"), (1.95, "thud")); pt("Use", (x, -.8, 0)); pt("Fx", (x, .16, 1.22))
@item("kit_barrier")
def Bollard():
    """땅에 묻힌 고리에서 솟는 말뚝. 쉬는 자세 = 솟은 상태."""
    loft([(-.3, ngon(.34, 8, pi / 8)), (0, ngon(.38, 8, pi / 8)), (.05, ngon(.33, 8, pi / 8)), (.05, ngon(.2, 8, pi / 8)), (-.3, ngon(.2, 8, pi / 8))], "dark", (0, 0)); top(.05).bolts([(.26 * math.cos(k * pi / 4), .26 * math.sin(k * pi / 4)) for k in range(8)], 0, .026); P()
    lathe([(.18, -.25), (.18, .78), (.165, .82)], "gun", 8, None, pi / 8); [lathe([(.182, z), (.194, z + .012), (.194, z + .15), (.182, z + .162)], "hazard", 8, None, pi / 8) for z in (.12, .4)]; lathe([(.155, .8), (.155, .87)], "EmitRed", 8, None, pi / 8); lathe([(.19, .86), (.19, .92), (.12, .97)], "dark", 8, None, pi / 8); P("Post")
    mo("Deploy", "Post", 1.7, pos=[(0, (0, 0, -.93)), (.35, (0, 0, -.93)), (.5, (0, 0, -.88)), (.7, (0, 0, -.88)), (1.3, (0, 0, .03)), (1.5, (0, 0, -.012)), (1.7, (0, 0, 0))]); ev("Deploy", (.1, "beep"), (.5, "steam"), (1.32, "thud")); pt("Fx", (0, 0, .06))
@item("kit_barrier")
def Road_Light():
    """길 가장자리에 박는 낮은 표시등. 앞뒤로 빛난다."""
    loft([(0, octa(.2, .06)), (.03, octa(.2, .06)), (.11, octa(.12, .035)), (.13, octa(.1, .03))], "dark"); [F((0, -s * .2, .03), X * s, (0, s * .08, .08)).rect(-.07, .07, .02, .09, .012, "EmitAmber", 0, .003) for s in (-1, 1)]; top(.13).rect(-.07, .07, -.07, .07, .015, "paint", .02, .006); [hexhead((a * .15, b * .15, .035), Z, .016) for a in (-1, 1) for b in (-1, 1)]; P()
@item("kit_barrier")
def Road_Post():
    """갈매기 화살이 든 길 안내 기둥. 높이 1.1."""
    loft([(0, octa(.2, .06)), (.06, octa(.2, .06)), (.1, octa(.07, .02))], "dark"); poly([(-.09, .05), (.09, .05), (.12, 1.0), (.06, 1.12), (-.06, 1.12), (-.12, 1.0)], -.045, .045, .012, m="paint")
    for s in (-1, 1): f = F((0, -s * .045, 0), X * s, Z); f.rect(-.08, .08, .5, 1.0, .012, "dark", .02, .004); [f.strip(a, b, .03, .006, "EmitAmber", 0, .012) for z in (.6, .74, .88) for a, b in (((-.055, z - .035), (.005, z + .03)), ((.055, z - .035), (-.005, z + .03)))]
    P()
FILM.update(kit_catwalk=[("Catwalk_End", "Open", 3, "front")], kit_pipes=[("Pipe_Valve", "Open", 3, "front")], kit_barrier=[("Boom", "Open", 4, "front"), ("Bollard", "Deploy", 4, "front")])

# ==================== 다리 ====================
def plank_deck(x0, x1, w=1.18, z=DZ):
    """다리 바닥: 어두운 상자 보 위에 미끄럼 막이 판. 가운데 줄은 철망."""
    slab(x0, x1, -w, w, z - .2, z - .035, "dark", .015); n = max(1, round((x1 - x0) / 1.0)); L = (x1 - x0) / n; t = top(z - .036)
    for k in range(n):
        a, b = x0 + L * k + .02, x0 + L * (k + 1) - .02
        for s in (-1, 1): t.rect(a, b, *sorted((s * .3, s * (w - .02))), .036, "paint" if (k + (s > 0)) % 2 else "paint2", .05, .01); [t.strip((a + .12 + (b - a - .24) * j / 5, s * .42), (a + .12 + (b - a - .24) * j / 5, s * (w - .16)), .04, .007, "gun", .003, .036) for j in range(6)]
        grate(a, b, -.28, .28, z - .003, .03)
def side_truss(x0, x1, y, h=.62, z=0, n=None, m="paint"):
    """옆 버팀: 아래위 보와 빗살. 난간을 겸한다."""
    s = 1 if y > 0 else -1; beam((x0, y, z + .1), (x1, y, z + .1), .14, .2, "dark", .015); beam((x0 + .12, y, z + h), (x1 - .12, y, z + h), .14, .12, m, .02); n = n or max(1, round((x1 - x0) / 1.0)); w = (x1 - x0 - .3) / n
    for k in range(n): a = x0 + .15 + w * k; beam((a, y, z + .18), (a + w / 2, y, z + h - .04), .07, .08, "gun"); beam((a + w / 2, y, z + h - .04), (a + w, y, z + .18), .07, .08, "gun")
    for x in (x0 + .07, x1 - .07): beam((x, y, z + .02), (x, y, z + h + .05), .13, .13, "dark", .015)
    f = F((0, y + s * .07, 0), X * -s, Z); [f.rect(*sorted((-s * (x0 + .16 + w * k), -s * (x0 + .1 + w * (k + 1)))), z + .04, z + .16, .025, "paint2", .02, .01) for k in range(n)]
BZ = 1.25                                                                            # 옆 버팀 가운데
@item("kit_bridge")
def Bridge_Fold():
    """접이 다리: x=0 가장자리의 받침에서 +X로 두 마디(4m씩)가 펴진다. 쉬는 자세 = 펴짐. 끝 50cm는 건너편 땅에 얹힌다."""
    poly([(-3.0, 0), (-3.0, .03), (-1.9, DZ), (-.03, DZ), (-.03, 0)], -1.15, 1.15, .01, m="dark"); t = top(DZ); [t.rect(-1.85 + .6 * k, -1.3 + .6 * k, -1.08, 1.08, .012, "paint2" if k % 2 else "paint", .05, .005) for k in range(3)]; F((-3, 0, .03), -Y, (1.1, 0, .22)).hazard(-1.0, 1.0, .08, .3, 12, .004)
    for s in (-1, 1):                                                                # 옆 기둥: 유압 막대를 문다
        slab(-2.2, .25, s * 1.72 - .2, s * 1.72 + .2, 0, .14, "gun", .02); poly([(-1.95, .1), (-1.1, .1), (-1.25, .55), (-1.7, .62), (-1.95, .4)], *sorted((s * 1.6, s * 1.86)), .02, m="dark"); F((-1.9, s * 1.86, .1), X * -s, Z).rect(*sorted((s * -.08, s * -.68)), .06, .3, .03, "paint", .05, .015); cyl((-1.5, s * 1.55, .42), (-1.5, s * 1.9, .42), .08, 12, .01, m="steel"); [hexhead((x, s * 1.84, .14), Z, .035) for x in (-2.1, -.4, .15)]
        poly([(-.6, .1), (.18, .1), (.1, .34), (-.3, .34)], *sorted((s * 1.44, s * 1.56)), .012, m="dark"); beam((-1.9, s * 1.72, .5), (-1.9, s * 1.72, 1.15), .09, .09, "gun"); slab(-1.96, -1.84, s * 1.72 - .06, s * 1.72 + .06, 1.13, 1.24, "EmitAmber")
    cyl((0, -1.56, .1), (0, 1.56, .1), .05, 12, m="steel"); slab(-2.25, -1.95, -1.98, -1.62, .14, .95, "dark", .02); f = F((-2.25, -1.8, .5), -Y, (.12, 0, .4)); f.rect(-.14, .14, .02, .4, .03, "gun", .02, .01); f.lamp(-.08, .08, .24, .32, .03, "EmitCoil", .008); P()
    plank_deck(.02, 3.98); [side_truss(.02, 3.98, s * BZ) for s in (-1, 1)]; [(beam((1.2, s * 1.32, .1), (1.2, s * 1.62, .1), .12, .12, "gun"), cyl((1.2, s * 1.5, .1), (1.2, s * 1.86, .1), .05, 10, m="steel"), cyl((3.9, s * .7, -.02), (3.9, s * 1.1, -.02), .06, 10, m="steel")) for s in (-1, 1)]; P("Span1", (0, 0, .1))
    plank_deck(4.02, 7.7); [side_truss(4.02, 7.75, s * BZ) for s in (-1, 1)]; poly([(7.68, .03), (7.68, DZ), (8.3, .04), (8.3, 0)], -1.15, 1.15, .008, m="gun"); [slab(7.3, 7.7, s * .95 - .2, s * .95 + .2, 0, .06, "rubber") for s in (-1, 1)]; top(DZ).hazard(7.45, 7.65, -1.1, 1.1, 1, .001); P("Span2", (4, 0, 0), "Span1")
    for s, n in ((-1, "R"), (1, "L")):
        y = s * 1.76; c, e = Vector((-1.5, y, .42)), Vector((1.2, y, .1)); d = (e - c).normalized(); cyl(c - d * .12, c + d * 1.35, .085, 14, .01, m="paint"); cyl(c + d * 1.28, c + d * 1.38, .1, 14, .01, m="dark"); cyl(c - Y * .09, c + Y * .09, .1, 12, m="dark"); P("Ram" + n, c); cyl(e - d * 1.45, e, .05, 12, m="chrome"); cyl(e - Y * .08, e + Y * .08, .09, 12, .01, m="dark"); P("Rod" + n, e)
    a1 = [(0, (0, -88, 0)), (.5, (0, -88, 0)), (2.8, (0, -34, 0)), (3.4, (0, -34, 0)), (5.3, (0, 1.2, 0)), (5.6, (0, -.7, 0)), (6.0, (0, 0, 0))]; L = 6.0
    mo("Deploy", "Span1", L, rot=a1); mo("Deploy", "Span2", L, rot=[(0, (0, 179, 0)), (1.2, (0, 179, 0)), (4.2, (0, 6, 0)), (4.5, (0, 9, 0)), (4.9, (0, 0, 0)), (6.0, (0, 0, 0))]); ev("Deploy", (.1, "beep"), (.5, "steam"), (4.25, "thud"), (5.3, "thud"))
    def tip(s):
        def g(t): a = math.radians(mk.value(a1, t, "smooth", (0, 0, 0)).y); v = Vector((1.2, 0, 0)); return Vector((v.x * math.cos(a), s * 1.76, .1 - v.x * math.sin(a)))
        return g
    for s, n in ((-1, "R"), (1, "L")): ram("Deploy", L, (-1.5, s * 1.76, .42), (1.2, s * 1.76, .1), tip(s), "Ram" + n, "Rod" + n)
    pt("Use", (-2.7, -1.8, 0)); pt("Fx", (0, -1.5, .1)); pt("Out", (8.3, 0, 0))
@item("kit_bridge")
def Bridge_4m():
    """고정 다리 한 칸(4m, X 방향). 윗면 .25, 난간 1.1m."""
    plank_deck(-2, 2); [side_truss(-2, 2, s * BZ, 1.2) for s in (-1, 1)]; [cyl((-2, s * BZ, 1.42), (2, s * BZ, 1.42), .032, 10, m="steel") for s in (-1, 1)]; [beam((x, s * BZ, 1.2), (x, s * BZ, 1.41), .04, .06, "gun") for x in (-1.5, -.5, .5, 1.5) for s in (-1, 1)]; [beam((x, -1.2, 0), (x, 1.2, 0), .16, .16, "gun") for x in (-1.9, 0, 1.9)]; P()
@item("kit_bridge")
def Bridge_Girder():
    """다리 밑 들보 4m. 윗면 z=0에 맞춰 매단다(다리와 같은 원점)."""
    for s in (-1, 1):
        y = s * .85; beam((-2, y, -.14), (2, y, -.14), .24, .12, "dark", .012); beam((-2, y, -.92), (2, y, -.92), .24, .1, "dark", .012)
        for k in range(4): a = -2 + k; beam((a + .06, y, -.2), (a + .5, y, -.88), .1, .1, "paint2"); beam((a + .5, y, -.88), (a + .94, y, -.2), .1, .1, "paint2"); slab(a + .36, a + .64, y - .13, y + .13, -.9, -.72, "gun")
        for x in (-1.93, 1.93): beam((x, y, -.15), (x, y, -.92), .14, .2, "dark")
    for x in (-1.93, 0, 1.93): beam((x, -.8, -.9), (x, .8, -.9), .1, .1, "gun"); beam((x, -.8, -.85), (x, .8, -.2), .06, .06, "steel")
    P()
@item("kit_bridge")
def Bridge_Pier():
    """다리 기둥 3m. 원점 = 땅. 콘크리트 발 위의 쇠 기둥 둘과 머리 보."""
    loft([(-.3, octa(.7, .2, 1.5)), (.3, octa(.7, .2, 1.5)), (.45, octa(.55, .16, 1.35))], "concrete")
    for s in (-1, 1):
        loft([(.44, octa(.34, .1)), (.56, octa(.34, .1)), (.7, octa(.22, .07)), (2.4, octa(.2, .06)), (2.6, octa(.3, .1))], "dark", M=mv(0, s * .85, 0))
        for a in range(4): n0 = len(sk.OBJ); f = front(-.215, .8); f.rect(-.12, .12, .05, .7, .05, "paint", .04, .025); f.rect(-.12, .12, .8, 1.5, .05, "paint2", .04, .025); xf(n0, mv(0, s * .85, 0) @ rz(90 * a))
    loft([(2.58, octa(.3, .08, 1.3)), (2.7, octa(.36, .1, 1.45)), (2.9, octa(.36, .1, 1.45)), (3.0, octa(.3, .08, 1.4))], "gun"); beam((0, -.7, .9), (0, .7, 2.2), .08, .1, "steel"); beam((0, .7, .9), (0, -.7, 2.2), .08, .1, "steel"); f = F((-0, -1.45, 2.7), X, Z); f.hazard(-.25, .25, .04, .16, 4, .002); P()

# ==================== 화물 승강기와 문 ====================
@item("kit_lift")
def Lift():
    """화물 승강기(4m 칸). -X로 타서 위층에서 +X나 -X로 내린다. 판 윗면 .25 → 3.25(Floor_4m 두 층). 쉬는 자세 = 아래."""
    slab(-1.7, 1.7, -1.5, 1.5, 0, .06, "dark"); [slab(-2, 2, *sorted((s * 1.55, s * 2)), 0, .2, "dark", .02) for s in (-1, 1)]; poly([(-2.0, 0), (-1.72, .23), (-1.62, .23), (-1.62, 0)], -1.5, 1.5, .006, m="gun")
    for s in (-1, 1):
        for x in (-1.0, 1.0):                                                        # 옆마다 기둥 둘: ㄷ자 레일
            beam((x, s * 1.82, .15), (x, s * 1.82, 5.2), .28, .1, "dark", .015); [beam((x + e * .11, s * 1.68, .15), (x + e * .11, s * 1.68, 5.1), .06, .24, "gun") for e in (-1, 1)]; f = F((x, s * 1.87, 0), X * s * -1, Z) if s > 0 else F((x, s * 1.87, 0), X, Z); [f.rect(-.12, .12, z, z + .95, .04, "paint" if i % 2 == 0 else "paint2", .04, .02) for i, z in enumerate((.35, 1.42, 2.49, 3.56))]
            poly([(x - .3, .2), (x + .3, .2), (x + .13, .7), (x - .13, .7)], *sorted((s * 1.86, s * 1.96)), .01, m="gun")
        beam((-1, s * 1.8, 1.4), (1, s * 1.8, 2.9), .05, .08, "steel"); beam((1, s * 1.8, 1.4), (-1, s * 1.8, 2.9), .05, .08, "steel"); beam((-1.25, s * 1.8, 3.25), (1.25, s * 1.8, 3.25), .12, .16, "dark"); beam((-1.4, s * 1.78, 5.2), (1.4, s * 1.78, 5.2), .26, .26, "dark", .02); f = F((0, s * 1.92, 5.08), X * -s, Z); f.rect(-1.2, 1.2, .03, .23, .03, "paint", .05, .015)
        beam((0, s * 1.86, 3.3), (0, s * 1.86, 5.1), .3, .1, "gun")
    [beam((x, -1.8, 5.22), (x, 1.8, 5.22), .24, .24, "dark", .02) for x in (-1.1, 1.1)]; slab(-.62, .62, -.75, .75, 5.3, 5.36, "gun"); [slab(x - .1, x + .1, -.35, .35, 5.34, 5.78, "dark") for x in (-.52, .52)]; loft([(-.0, octa(.24, .07)), (.5, octa(.24, .07)), (.56, octa(.18, .05))], "paint", M=mv(0, .62, 5.6) @ Matrix.Rotation(-pi / 2, 4, "X")); slab(-.3, .3, .4, 1.1, 5.34, 5.4, "dark"); [beam((-1.1, s * .72, 5.33), (1.1, s * .72, 5.33), .14, .1, "gun") for s in (-1, 1)]
    beam((-1.95, -1.78, .1), (-1.95, -1.78, 1.25), .12, .16, "dark"); f = F((-2.02, -1.78, 1.0), -Y, (.1, 0, .3)); f.rect(-.12, .12, 0, .32, .06, "gun", .02, .015); f.lamp(-.05, .05, .19, .24, .06, "EmitGreen", .01); f.lamp(-.05, .05, .08, .13, .06, "EmitAmber", .01); P()
    slab(-1.6, 1.6, -1.5, 1.5, .09, .21, "dark", .015); t = top(.205)                 # 판
    for sx in (-1, 1):
        for sy in (-1, 1): t.rect(*sorted((sx * .05, sx * 1.56)), *sorted((sy * .05, sy * 1.46)), .045, "paint" if sx * sy > 0 else "paint2", .12, .012); [t.strip((sx * (.3 + .25 * k), sy * .3), (sx * (.3 + .25 * k), sy * 1.2), .05, .008, "gun", .003, .044) for k in range(5)]
    [F((s * 1.6, 0, .09), Y * s, Z).hazard(-1.4, 1.4, .01, .11, 20, .002) for s in (-1, 1)]
    [slab(-.14, .14, *sorted((s * 1.44, s * 1.66)), .84, .96, "dark") for s in (-1, 1)]
    for s in (-1, 1):
        fence((-1.55, s * 1.42), (1.55, s * 1.42), (1, 1), 1.05); [(slab(x - .07, x + .07, *sorted((s * 1.45, s * 1.66)), z, z + .16, "steel"), slab(x - .2, x + .2, *sorted((s * 1.4, s * 1.5)), .1, .95, "dark")) for x in (-1.0, 1.0) for z in (.3, .75)]
    P("Deck", (0, 0, 0)); [cyl((-.42, 0, 5.62), (.42, 0, 5.62), .17, 16, m="steel")]; [cyl((x - .02, 0, 5.62), (x + .02, 0, 5.62), .24, 16, m="dark") for x in (-.4, 0, .4)]; [cyl((.42, .14 * math.cos(a), 5.62 + .14 * math.sin(a)), (.44, .14 * math.cos(a), 5.62 + .14 * math.sin(a)), .03, 6, m="orange") for a in (0, 2.09, 4.19)]; P("Drum", (0, 0, 5.62))
    slab(-.38, .38, -1.99, -1.9, 3.9, 4.8, "gun"); [slab(-.42, .42, -2.02, -1.88, 3.92 + .3 * k, 4.18 + .3 * k, "dark", .02) for k in range(3)]; P("Weight", (0, -1.95, 4.35)); H = 3.0; T = 4.2
    for s, n in ((-1, "R"), (1, "L")): [cyl((x, s * 1.6, .95), (x, s * 1.6, 5.1), .014, 6, m="steel") for x in (-.06, .06)]; P("Rope" + n, (0, s * 1.6, 5.1))      # 판을 매단 줄, 추를 매단 줄: 위 끝을 축으로 늘고 준다
    [cyl((x, -1.95, 4.78), (x, -1.95, 5.1), .014, 6, m="steel") for x in (-.06, .06)]; P("RopeW", (0, -1.95, 5.1))
    def ropes(clip, L, K): [mo(clip, "Rope" + n, L, scale=[(t, (1, 1, 1 - v / 4.15)) for t, v in K]) for n in "LR"]; mo(clip, "RopeW", L, scale=[(t, (1, 1, 1 + v / .32)) for t, v in K])
    up = [(0, 0), (.35, 0), (3.6, H + .015), (3.85, H - .008), (T, H)]; vec = lambda K, k=1, dz=0: [(t, (0, 0, v * k + dz)) for t, v in K]; rot = lambda K, dz=0: [(t, (v / .24 / pi * 180, 0, 0)) for t, v in K]
    ropes("Start", T, up); mo("Start", "Deck", T, pos=vec(up)); mo("Start", "Weight", T, pos=vec(up, -1)); mo("Start", "Drum", T, rot=rot(up)); ev("Start", (0, "beep"), (.35, "thud"), (3.6, "thud"))
    dn = [(0, H), (.35, H), (3.6, -.0), (3.8, .02), (T, 0)]; ropes("Stop", T, dn); mo("Stop", "Deck", T, pos=vec(dn)); mo("Stop", "Weight", T, pos=vec(dn, -1)); mo("Stop", "Drum", T, rot=rot(dn)); ev("Stop", (0, "beep"), (.35, "thud"), (3.6, "thud"))
    lp = [(0, 0), (1.0, 0), (4.6, H), (6.4, H), (10.0, 0), (11.0, 0)]; ropes("Work", 11.0, lp); mo("Work", "Deck", 11.0, pos=vec(lp)); mo("Work", "Weight", 11.0, pos=vec(lp, -1)); mo("Work", "Drum", 11.0, rot=rot(lp)); ev("Work", (.8, "beep"), (4.6, "thud"), (6.2, "beep"), (10.0, "thud")); pt("Use", (-2.6, -1.78, 0)); pt("Fx", (0, 0, 5.4))
def bulkhead(w, h, head=0):
    """문이 뚫린 벽 한 칸(폭 4, 높이 3). w = 문 반폭, h = 문 높이. 양 끝은 outpost_kit 벽과 맞물린다."""
    collar(-2, -1); collar(2, 1); W = 1.82
    for s in (-1, 1):
        a, b = sorted((s * w, s * W)); slab(a, b, -.2, .2, 0, 3, "dark", .02)
        for y in (-1, 1):
            f = F((0, y * .2, 0), X * -y, Z); lo, hi = sorted((-y * s * (w + .2), -y * s * (W - .02))); f.rect(lo, hi, .1, 1.12, .07, "paint", .09, .035); f.rect(lo, hi, 1.2, 2.2, .055, "paint2", .09, .03); f.bolts([(p, q) for p in (lo + .08, hi - .08) for q in (.2, 1.02)], .07, .022); e = sorted((-y * s * w, -y * s * (w + .17))); f.rect(*e, .02, h + .16, .13, "gun", .05, .04)
            f.rect(lo, hi, 2.3, 2.92, .045, "paint", .08, .025)
    slab(-w, w, -.2, .2, h, 3, "dark", .02)
    for y in (-1, 1): f = F((0, y * .2, h), X * -y, Z); f.rect(-w - .1, w + .1, .0, .2, .13, "gun", .05, .04); f.rect(-w + .05, w - .05, .24, 2.92 - h, .07, "paint", .06, .03) if 2.92 - h > .4 else None; f.lamp(-.3, .3, .08, .12, .13, "EmitCoil", .015); f.bolts([(p, .1) for p in (-w + .1, w - .1)], .13, .024)
    slab(-w, w, -.3, .3, 0, .03, "gun"); top(.03).hazard(-w, w, -.27, -.17, round(w * 12), .001)
@item("kit_lift")
def Door_Side():
    """옆으로 열리는 자동문(4m 벽 칸). 두 짝이 서로 물렸다가 벽 속으로 들어간다. 문 구멍 1.6×2.3."""
    w, h = .8, 2.3; bulkhead(w, h)
    for s in (-1, 1): f = F((s * 1.0, -.33, 1.35), X, Z); f.rect(-.07, .07, -.12, .14, .02, "dark", .02, .01) if s > 0 else None; f.lamp(-.03, .03, .02, .07, .02, "EmitCoil", .01) if s > 0 else None
    P(); e = [(0, 0), (0, .75), (.18, .95), (.18, 1.5), (0, 1.7), (0, h - .03)]                        # 가운데 이음선
    for s, n in ((-1, "L"), (1, "R")):
        E = [(x + (.006 if s > 0 else 0), z + .03) for x, z in e]; pts = [(s * w, .03)] + E + [(s * w, h)]; poly(pts if s < 0 else pts[::-1], -.06, .06, .01, m="dark")
        for y in (-1, 1):
            f = F((0, y * .06, 0), X * -y, Z); q = -y; g = .06; lx = lambda x: q * x
            for P_, m in (([(s * (w - .04), .1), (s * g, .1), (s * g, .72), ((.18 + g if s > 0 else .18 - g - .02), .98), (s * (w - .04), .98)] if s > 0 else [(-(w - .04), .1), (-g, .1), (-g, .78), (.06, .98), (-(w - .04), .98)], "paint"), ([(s * (w - .04), 1.56), ((.26 if s > 0 else .06), 1.56), (s * g, 1.78), (s * g, 2.2), (s * (w - .04), 2.2)], "paint")): f.pan([(lx(a), b) for a, b in P_], .035, m, .02)
            c = (s * .52 if s > 0 else -.4); f.rect(*sorted((lx(c - .14), lx(c + .14))), 1.07, 1.47, .03, "gun", .05, .012); f.lamp(*sorted((lx(c - .06), lx(c + .06))), 1.25, 1.29, .03, "EmitCoil", .01); f.bolts([(lx(s * (w - .12)), z) for z in (.2, .86, 1.68, 2.1)], .035, .018)
        P(n, (s * .4, 0, 0))
    for s, n in ((-1, "L"), (1, "R")): d = .012 * (s < 0); mo("Open", n, 1.5, pos=[(0, (0, 0, 0)), (.2 + d, (0, 0, 0)), (.32 + d, (s * .05, 0, 0)), (.45 + d, (s * .05, 0, 0)), (1.2 + d * 5, (s * .78, 0, 0)), (1.35 + d, (s * .755, 0, 0)), (1.5, (s * .765, 0, 0))])
    ev("Open", (.05, "beep"), (.25, "steam"), (1.2, "thud")); pt("Use", (0, -1.1, 0)); pt("Fx", (0, -.1, h))
@item("kit_lift")
def Door_Up():
    """위로 열리는 자동문. 세 겹 판이 아래부터 차례로 포개지며 머리 속으로 들어간다. 문 구멍 2.2×2.2."""
    w, h = 1.1, 2.22; bulkhead(w, h); P(); H = h / 3
    for k in range(3):
        y = (.09, .0, -.09)[k]; z0 = .03 + (H - .01) * k; z1 = z0 + H; slab(-w, w, y - .04, y + .04, z0, z1, "dark", .01)
        for q in (-1, 1): f = F((0, y + q * .04, z0), X * -q, Z); [f.rect(*sorted((s * .04, s * (w - .05))), .09, H - .06, .012, "paint" if (k + (s > 0)) % 2 else "paint2", .07, .008) for s in (-1, 1)]; f.rect(-w, w, .01, .07, .012, "gun", 0, .005)
        f = F((0, y - .052, z0), X, Z); f.hazard(-w + .05, w - .05, .015, .065, 24, .002) if k == 0 else f.lamp(-.12, .12, H / 2 - .015, H / 2 + .015, 0, "EmitCoil", .006) if k == 1 else None
        P(("Low", "Mid", "Top")[k], (0, y, z0))
    for n, lift, t0, t1 in (("Low", 2.12, .25, 1.75), ("Mid", 1.41, .72, 1.75), ("Top", .70, 1.22, 1.75)):
        mo("Open", n, 2.1, pos=[(0, (0, 0, 0)), (t0, (0, 0, 0)), (t1, (0, 0, lift)), (t1 + .12, (0, 0, lift - .02)), (2.1, (0, 0, lift - .01))])
    ev("Open", (.05, "beep"), (.25, "steam"), (1.75, "thud")); pt("Use", (0, -1.1, 0)); pt("Fx", (0, -.1, .05))
@item("kit_lift")
def Door_Hatch():
    """비상 문: 바퀴 손잡이가 돌고, 빗장이 빠지고, 두꺼운 문짝이 바깥(-Y)으로 열린다. 문 구멍 1.0×2.0, 문턱 20cm."""
    w, h = .5, 2.2; bulkhead(w, h); slab(-w, w, -.28, .28, 0, .2, "gun", .03); [slab(*sorted((s * .5, s * .55)), -.36, -.2, .2, 2.2, "rubber", .01) for s in (-1, 1)]; [cyl((-.66, -.4, z - .12), (-.66, -.4, z + .12), .045, 10, .008, m="steel") for z in (.55, 1.85)]; [slab(-.72, -.6, -.42, -.3, z - .16, z + .16, "dark") for z in (.55, 1.85)]; P()
    d = F((0, -.36, 0), X, Z); d.pan(cham(-.58, .58, .16, 2.26, .16), .1, "dark", .025, 0, True); d.pan(cham(-.5, .5, .24, 1.0, .12), .06, "orange", .03, .1); d.pan(cham(-.5, .5, 1.62, 2.18, .12), .06, "orange", .03, .1); d.rect(-.52, .52, 1.06, 1.56, .05, "gun", .06, .02, .1); [d.strip((s * .4, .34), (-s * .4, .9), .08, .03, "dark", .012, .158) for s in (-1, 1)]; d.lamp(-.12, .12, 1.94, 2.02, .16, "EmitRed", .012); d.bolts([(a * .42, b) for a in (-1, 1) for b in (1.12, 1.5, .9, 1.72)], .15, .022)
    [slab(-.74, -.5, -.48, -.38, z - .08, z + .08, "steel") for z in (.55, 1.85)]; b = F((0, -.36, 0), -X, Z); b.pan(cham(-.42, .42, .3, 2.12, .1), .04, "paint2", .02); b.grab(-.2, 1.3, .3, .04, True); cyl((0, -.5, 1.31), (0, -.56, 1.31), .1, 12, m="dark"); P("Door", (-.66, -.4, 0))
    wheel((0, -.6, 1.31), Y, .2, .018, 3, "hazard"); P("Wheel", (0, -.6, 1.31), "Door"); [cyl((.4, -.41, z), (.62, -.41, z), .03, 10, .006, m="chrome") for z in (.62, 1.31, 1.9)]; P("Bolts", (.5, -.41, 1.31), "Door")
    mo("Open", "Wheel", 3.0, rot=[(0, (0, 0, 0)), (.2, (0, -10, 0)), (.75, (0, 200, 0)), (.9, (0, 200, 0)), (1.35, (0, 400, 0)), (1.5, (0, 392, 0))]); mo("Open", "Bolts", 3.0, pos=[(0, (0, 0, 0)), (.35, (0, 0, 0)), (1.3, (-.11, 0, 0))]); mo("Open", "Door", 3.0, rot=[(0, (0, 0, 0)), (1.45, (0, 0, 0)), (1.7, (0, 0, -4)), (1.85, (0, 0, -4)), (2.7, (0, 0, -112)), (2.85, (0, 0, -107)), (3.0, (0, 0, -108))]); ev("Open", (.2, "thud"), (1.3, "thud"), (1.5, "steam"), (2.7, "thud")); pt("Use", (.2, -1.2, 0)); pt("Fx", (.5, -.35, 1.3))

# ==================== 등 ====================
@item("kit_lights")
def Light_Wall():
    """벽등: 우리에 든 막대등 둘. 등이 y=0, 원점 = 가운데."""
    f = front(0, 0); f.rect(-.17, .17, -.3, .3, .05, "dark", .05, .015); f.rect(-.13, .13, .22, .28, .05, "paint", .02, .015, .05); f.rect(-.13, .13, -.28, -.22, .05, "paint", .02, .015, .05); [cyl((s * .055, -.1, -.21), (s * .055, -.1, .21), .026, 10, m="EmitWhite") for s in (-1, 1)]; f.rect(-.1, .1, -.21, .21, .008, "chrome", 0, 0, .05)
    [wire([(x, -.05, -.24), (x, -.15, -.2), (x, -.15, .2), (x, -.05, .24)], .008, "steel", 5) for x in (-.11, 0, .11)]; [cyl((-.12, -.15, z), (.12, -.15, z), .007, 5, m="steel") for z in (-.1, .1)]; f.bolts([(a * .145, b * .25) for a in (-1, 1) for b in (-1, 1)], .05, .014); P()
@item("kit_lights")
def Light_Ceiling():
    """천장등 1.4m: 기운 갓 사이의 넓은 빛판. 윗면 z=0, 길이 X."""
    prism([(-.2, 0), (-.26, -.09), (-.2, -.13), (-.13, -.07), (.13, -.07), (.2, -.13), (.26, -.09), (.2, 0)], -.64, .64, "paint", .008); [prism([(-.22, 0), (-.29, -.09), (-.21, -.15), (.21, -.15), (.29, -.09), (.22, 0)], *sorted((s * .62, s * .72)), "dark", .015) for s in (-1, 1)]; slab(-.62, .62, -.12, .12, -.085, -.07, "EmitWhite", 0); [slab(x - .008, x + .008, -.13, .13, -.13, -.075, "dark", 0) for x in np.linspace(-.5, .5, 9)]; [cyl((s * .4, 0, -.01), (s * .4, 0, .0), .05, 8, m="steel") for s in (-1, 1)]; P()
@item("kit_lights")
def Light_Path():
    """바닥등: 길가에 세우는 무릎 높이 등. 갓이 빛을 아래로 내린다. 높이 .75."""
    loft([(0, octa(.17, .05)), (.05, octa(.17, .05)), (.1, octa(.08, .025)), (.5, octa(.07, .02))], "dark"); [F((0, 0, 0), u, Z).rect(-.045, .045, .16, .46, .02, "paint", .015, .01, .068) for u in (X, Y, -X, -Y)]; lathe([(.075, .5), (.075, .63)], "EmitWhite", 10); [beam((.09 * math.cos(a), .09 * math.sin(a), .49), (.09 * math.cos(a), .09 * math.sin(a), .65), .022, .022, "gun", .003) for a in (pi / 4 + k * pi / 2 for k in range(4))]; lathe([(.17, .62), (.18, .64), (.13, .71), (.06, .74)], "paint", 8, None, pi / 8); P()
@item("kit_lights")
def Light_Floor():
    """바닥에 묻는 등 줄 1m(X). 밟고 지나간다. 높이 2cm."""
    slab(-.5, .5, -.09, .09, -.04, .018, "dark", .008); slab(-.42, .42, -.035, .035, .012, .0215, "EmitCoil", 0); [slab(x - .012, x + .012, -.05, .05, .014, .027, "gun", .003) for x in np.linspace(-.42, .42, 5)]; [hexhead((a * .46, b * .06, .014), Z, .013) for a in (-1, 1) for b in (-1, 1)]; P()
@item("kit_lights")
def Light_Work():
    """작업등: 세발 받침 위 넓적한 머리 둘. 접힌 머리가 벌어지며 켜진다. 높이 1.75."""
    for k in range(3): a = pi / 2 + k * 2 * pi / 3; d = Vector((math.cos(a), math.sin(a), 0)); beam(d * .06 + Z * .62, d * .55 + Z * .03, .05, .04, "dark"); beam(d * .05 + Z * .3, d * .36 + Z * .26, .025, .025, "steel"); slab(-.05, .05, -.05, .05, 0, .03, "rubber"); xf(len(sk.OBJ) - 1, mv(*(d * .56)))
    cyl((0, 0, .25), (0, 0, .9), .045, 12, m="gun"); cyl((0, 0, .85), (0, 0, 1.5), .03, 12, m="steel"); cyl((0, 0, .82), (0, 0, .92), .065, 10, .008, m="orange"); loft([(.52, octa(.13, .04)), (.76, octa(.13, .04))], "paint"); front(-.13, .52).lamp(-.05, .05, .09, .13, 0, "EmitGreen", .012); beam((-.36, 0, 1.5), (.36, 0, 1.5), .07, .07, "dark"); P()
    for s, n in ((-1, "L"), (1, "R")):
        x = s * .3; [beam((x + e * .19, 0, 1.48), (x + e * .19, 0, 1.66), .03, .05, "gun") for e in (-1, 1)]; n0 = len(sk.OBJ); prism([(.1, -.09), (-.05, -.15), (-.09, -.15), (-.09, .15), (-.05, .15), (.1, .09)], x - .17, x + .17, "paint", .012); F((x, -.09, 0), X, Z).rect(-.145, .145, -.125, .125, .008, "EmitWhite", .03, 0); [slab(x + e * .05 - .006, x + e * .05 + .006, -.115, -.09, -.13, .13, "dark", 0) for e in (-1, 1)]; [slab(x - .15, x + .15, -.1, -.13, z - .006, z + .006, "dark", 0) for z in (0,)]; [slab(x - .13 + .065 * k, x - .11 + .065 * k, .09, .14, -.07, .07, "gun", .004) for k in range(5)]; [cyl((x + e * .165, 0, 0), (x + e * .215, 0, 0), .035, 10, m="orange") for e in (-1, 1)]; xf(n0, mv(0, 0, 1.64)); P(n, (x, 0, 1.64))
        mo("Deploy", n, 1.6, rot=[(0, (100, 0, 0)), (.15 + .25 * (s > 0), (100, 0, 0)), (1.0 + .3 * (s > 0), (-4, 0, 0)), (1.6, (0, 0, 0))])
    ev("Deploy", (.2, "beep"), (1.0, "flash"), (1.3, "flash")); pt("Use", (0, .8, 0)); pt("Fx", (0, -.12, 1.64))
@item("kit_lights")
def Light_Warn():
    """경고등: 유리 갓 속 반사판이 돈다. 바닥이나 벽에 단다. 높이 .3."""
    lathe([(.14, 0), (.14, .035), (.115, .06)], "dark", 8, None, pi / 8); lathe([(.1, .055), (.1, .2), (.085, .24), (.04, .26)], "Glass", 14); [wire([(.105 * math.cos(a), .105 * math.sin(a), .05), (.115 * math.cos(a), .115 * math.sin(a), .19), (.07 * math.cos(a), .07 * math.sin(a), .275), (0, 0, .285)], .006, "steel", 5) for a in (pi / 4 + k * pi / 2 for k in range(4))]; ring((0, 0, .14), Z, .114, .006, 16, "steel"); cyl((0, 0, .05), (0, 0, .08), .05, 10, m="gun"); [hexhead((.12 * math.cos(k * pi / 2), .12 * math.sin(k * pi / 2), .035), Z, .013) for k in range(4)]; P()
    cyl((0, 0, .08), (0, 0, .2), .022, 8, m="EmitAmber"); [loft([(.09, [(s * .03, -.05), (s * .062, -.045), (s * .062, .045), (s * .03, .05)][::s]), (.2, [(s * .03, -.05), (s * .062, -.045), (s * .062, .045), (s * .03, .05)][::s])], "EmitAmber" if s > 0 else "chrome") for s in (1, -1)]; P("Rotor", (0, 0, .08)); mo("Work", "Rotor", 1.0, "linear", rot=[(0, (0, 0, 0)), (1.0, (0, 0, 360))]); pt("Fx", (0, 0, .15))

# ==================== 기밀 통로 ====================
def osec(w, z0, z1, c): return [(-w + c, z0), (w - c, z0), (w, z0 + c), (w, z1 - c), (w - c, z1), (-w + c, z1), (-w, z1 - c), (-w, z0 + c)]
OUT_, IN_ = osec(1.45, 0, 2.95, .6), osec(1.24, .25, 2.7, .42)
def in_floor(x0, x1):
    t = top(.25); n = max(1, round((x1 - x0) / 1.0)); w = (x1 - x0) / n
    for k in range(n): a = x0 + w * k; t.rect(a + .02, a + w - .02, -.5, .5, .015, "paint2", .06, .006); [t.rect(a + .02, a + w - .02, *sorted((s * .53, s * .8)), .012, "gun", 0, .004) for s in (-1, 1)]
def out_panels(x0, x1, m0="paint", window=False):
    """바깥 여섯 면의 장갑판(곧은 토막)."""
    c = (x0 + x1) / 2; h = (x1 - x0) / 2 - .03
    for s in (-1, 1):
        f = F((c, s * 1.45, 0), X * -s, Z)
        if window: f.rect(-h, h, .64, .98, .05, "paint2", .06, .025); f.rect(-h, h, 1.94, 2.31, .05, "paint2", .06, .025); [f.rect(*sorted((q * .72, q * h)), 1.02, 1.9, .05, "paint", .06, .025) for q in (-1, 1)]
        else: f.rect(-h, h, .64, 2.31, .05, m0, .1, .025); f.rect(-h + .16, h - .16, .84, 2.1, .035, "paint2" if m0 == "paint" else "paint", .1, .018, .048); f.bolts([(a * (h - .08), b) for a in (-1, 1) for b in (.74, 2.21)], .05, .022)
        g = F((c, s * 1.45, 2.35), X * -s, (0, -s, 1)); g.rect(-h, h, .02, .83, .05, "paint", .08, .025); k = F((c, s * .85, 0), X * -s, (0, s, 1)); k.rect(-h, h, .06, .82, .04, "gun", .05, .02)
    top(2.95).rect(c - h, c + h, -.8, .8, .05, "paint2", .1, .025)
@item("kit_tunnel")
def Tunnel_4m():
    """기밀 통로 곧은 칸(X). 안쪽 폭 2.5, 바닥 .25, 양옆 창."""
    n0 = len(sk.OBJ); sweep([(-2, 0), (2, 0)], OUT_, "dark"); sweep([(-2, 0), (2, 0)], IN_[::-1], "white"); W = sk.OBJ[n0:]
    for o in W:                                                                      # 창 구멍: 옆면에서 네모를 뺀다
        bm = bmesh.new(); bm.from_mesh(o.data)
        for v, nn in ((-.62, X), (.62, X), (1.06, Z), (1.86, Z)): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=nn * v, plane_no=nn)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.y) > .9 and abs(f.calc_center_median().x) < .6 and 1.06 < f.calc_center_median().z < 1.86], context="FACES"); bm.to_mesh(o.data); bm.free()
    for s in (-1, 1):
        ya, yb = s * 1.22, s * 1.54; [slab(q * .62 - .06, q * .62 + .06, *sorted((ya, yb)), 1.0, 1.92, "gun", .015) for q in (-1, 1)]; [slab(-.68, .68, *sorted((ya, yb)), z - .06, z + .06, "gun", .015) for z in (1.06, 1.86)]; slab(-.58, .58, s * 1.36 - .012, s * 1.36 + .012, 1.1, 1.82, "Glass", 0); slab(-.03, .03, s * 1.36 - .04, s * 1.36 + .04, 1.1, 1.82, "gun", .008); f = F((0, s * 1.24, 0), X * s, Z)
        [f.rect(*sorted((q * .76, q * 1.72)), .72, 1.22, .03, "paint2", .06, .012) for q in (-1, 1)]; [f.rect(*sorted((q * .76, q * 1.72)), 1.3, 2.2, .02, "white", .06, .01) for q in (-1, 1)]; cyl((-1.8, s * 1.15, 1.0), (-.72, s * 1.15, 1.0), .022, 8, m="steel"); cyl((.72, s * 1.15, 1.0), (1.8, s * 1.15, 1.0), .022, 8, m="steel")
    [out_panels(a, b, "paint", w) for a, b, w in ((-1.8, -.95, 0), (-.9, .9, 1), (.95, 1.8, 0))]; tube_ribs([(-2, -1.82), (1.82, 2)]); in_floor(-1.8, 1.8); slab(-1.6, 1.6, -.1, .1, 2.655, 2.7, "dark"); slab(-1.5, 1.5, -.06, .06, 2.645, 2.66, "EmitWhite", 0); [cyl((-1.82, s * .95, 2.42), (1.82, s * .95, 2.42), .035, 8, m=m) for s, m in ((-1, "copper"), (1, "gun"))]
    for x in (-1.3, 1.3): slab(x - .2, x + .2, -1.2, 1.2, -.02, .06, "dark")
    P()
def tube_ribs(L): tube_shell_ribs([((a, 0), (b, 0)) for a, b in L])
def tube_shell_ribs(R):
    big_, sm = osec(1.56, 0, 3.06, .64), osec(1.18, .25, 2.64, .40)
    for a, b in R:
        sweep([a, b], big_, "gun"); sweep([a, b], sm[::-1], "dark"); d = (Vector((*b, 0)) - Vector((*a, 0))).normalized(); s = Z.cross(d)
        for p, want in ((a, -d), (b, d)):
            bm = bmesh.new(); A_, B_ = ([bm.verts.new(Vector((*p, 0)) + s * u + Z * v) for u, v in q] for q in (big_, sm)); [bm.faces.new((A_[i], A_[(i + 1) % 8], B_[(i + 1) % 8], B_[i])) for i in range(8)]; bm.normal_update(); [f_.normal_flip() for f_ in bm.faces if f_.normal.dot(want) < 0]; raw(bm, "gun")
@item("kit_tunnel")
def Tunnel_Elbow():
    """기밀 통로 꺾임: -X에서 +Y로."""
    path = [(-2, 0), (-.95, 0), (0, .95), (0, 2)]; sweep(path, OUT_, "dark"); sweep(path, IN_[::-1], "white"); tube_shell_ribs([((-2, 0), (-1.82, 0)), ((0, 1.82), (0, 2))]); r2 = .7071
    # 바깥으로 굽은 면(오른쪽 = -Y, +X 쪽) 장갑판
    for o, u, h in ((Vector((-1.12, -1.45, 0)), X, .66), (Vector((-.475 + 1.45 * r2, .475 - 1.45 * r2, 0)), Vector((1, 1, 0)), 1.18), (Vector((1.45, 1.12, 0)), Y, .66)):
        f = F(o, u, Z); f.rect(-h, h, .64, 2.31, .05, "paint", .1, .025); f.rect(-h + .16, h - .16, .84, 2.1, .035, "paint2", .1, .018, .048); f.bolts([(a * (h - .08), b) for a in (-1, 1) for b in (.74, 2.21)], .05, .022); n = f.n; g = F(o + Z * 2.35, u, Z - n); hh = h - .12; g.pan([(-h, .02), (h, .02), (hh, .82), (-hh, .82)], .05, "paint", .025); k = F(o - n * .6, u, Z + n); k.rect(-hh, hh, .06, .8, .04, "gun", .05, .02)
        i = F(o - n * .21, -f.u, Z); i.rect(-h + .15, h - .15, .74, 1.3, .03, "paint2", .06, .012); cyl(o - n * .32 - f.u * (h - .12) + Z * 1.42, o - n * .32 + f.u * (h - .12) + Z * 1.42, .022, 8, m="steel")
    for a, b in (((-1.8, 0), (-.95, 0)), ((-.95, 0), (0, .95)), ((0, .95), (0, 1.8))): d = Vector((b[0] - a[0], b[1] - a[1], 0)); L = d.length; d.normalize(); m = Vector(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0)); s = Z.cross(d); T = F(m + Z * 2.95, d, s); w = L / 2 - .03; T.pan([(-w, -.75), (w, -.75), (w, .3), (-w, .3)], .05, "paint2", .025); fl = F(m + Z * .25, d, s); fl.pan([(-w, -.5), (w, -.5), (w, .5), (-w, .5)], .015, "paint2", .006); beam(m - d * (w - .1) + Z * 2.67, m + d * (w - .1) + Z * 2.67, .2, .05, "dark"); beam(m - d * (w - .18) + Z * 2.645, m + d * (w - .18) + Z * 2.645, .12, .02, "EmitWhite", 0)
    P()
@item("kit_tunnel")
def Tunnel_Joint():
    """연결구: -X 끝은 통로에, +X의 주름관이 뻗어 나와 x=2에 세운 Gate의 바깥 면에 붙고 걸쇠가 잠긴다. 쉬는 자세 = 붙은 상태."""
    a = [(-2, 0), (-.5, 0)]; sweep(a, OUT_, "dark"); sweep(a, IN_[::-1], "white"); tube_ribs([(-2, -1.82), (-.68, -.5)]); out_panels(-1.8, -.72); in_floor(-1.8, -.5); slab(-1.6, -.8, -.1, .1, 2.655, 2.7, "dark"); slab(-1.5, -.9, -.06, .06, 2.645, 2.66, "EmitWhite", 0)
    for s in (-1, 1): f = F((-.59, s * 1.56, 0), X * -s, Z); f.rect(-.08, .08, 1.0, 1.9, .06, "hazard", .03, .02); cyl((-1.5, s * 1.63, 1.45), (-.4, s * 1.63, 1.45), .07, 12, .01, m="gun"); [slab(x - .05, x + .05, *sorted((s * 1.46, s * 1.7)), 1.36, 1.54, "dark") for x in (-1.4, -.5)]
    P(); n = 9                                                                       # 주름관: 줄어들 때 X로 눌린다
    big_, sm = osec(1.47, .03, 2.97, .6), osec(1.36, .12, 2.86, .55); inn = osec(1.27, .22, 2.73, .44); xs = [-.5 + 1.45 * k / (n * 2) for k in range(n * 2 + 1)]; bm = bmesh.new(); R = [[bm.verts.new((x, u, v)) for u, v in (big_ if i % 2 else sm)] for i, x in enumerate(xs)]; [bm.faces.new((p[i], p[(i + 1) % 8], q[(i + 1) % 8], q[i])) for p, q in zip(R, R[1:]) for i in range(8)]; raw(bm, "rubber"); sweep([(-.5, 0), (.95, 0)], inn[::-1], "rubber"); slab(-.5, .95, -.6, .6, .2, .262, "gun", .006); P("Bellows", (-.5, 0, 0))
    ro, ri = [(-1.75, 0), (1.75, 0), (1.75, 2.9), (1.45, 3.2), (-1.45, 3.2), (-1.75, 2.9)], [(-1.2, .27), (1.2, .27), (1.2, 2.3), (.86, 2.64), (-.86, 2.64), (-1.2, 2.3)]
    def frame(x0, x1, A_, B_, m):
        bm = bmesh.new(); V = [[bm.verts.new((x, u, v)) for u, v in q] for x, q in ((x0, A_), (x1, A_), (x1, B_), (x0, B_))]; [bm.faces.new((V[j][i], V[j][(i + 1) % 6], V[(j + 1) % 4][(i + 1) % 6], V[(j + 1) % 4][i])) for j in range(4) for i in range(6)]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m)
    frame(.92, 1.14, ro, ri, "dark"); sm2 = [(a * .985, b * .985 + .02) for a, b in ro]; frame(1.12, 1.32, sm2, [(a * 1.12, b * 1.02 + (.0 if b < 1 else .02)) for a, b in ri], "rubber")
    for s in (-1, 1): f = F((.92, 0, 0), -Y, Z); f.rect(*sorted((s * 1.28, s * 1.7)), .3, 1.3, .05, "paint", .06, .025); f.rect(*sorted((s * 1.28, s * 1.7)), 1.6, 2.6, .05, "paint", .06, .025); f.bolts([(s * 1.49, z) for z in (.42, 1.18, 1.72, 2.48)], .05, .03); cyl((-.4, s * 1.63, 1.45), (.95, s * 1.63, 1.45), .045, 12, m="chrome")
    F((.92, 0, 2.72), -Y, Z).rect(-.8, .8, .04, .4, .05, "paint2", .08, .025); F((.92, 0, 2.72), -Y, Z).lamp(-.25, .25, .2, .25, .05, "EmitGreen", .015); P("Ring", (.92, 0, 0))
    for i, (s, z) in enumerate(((-1, .75), (1, .75), (-1, 2.1), (1, 2.1))): slab(.98, 1.1, *sorted((s * 1.72, s * 1.86)), z - .09, z + .09, "gun"); poly([(.96, z - .06), (1.5, z - .05), (1.56, z - .02), (1.56, z + .02), (1.5, z + .05), (.96, z + .06)], *sorted((s * 1.8, s * 1.95)), .012, m="orange"); P(f"Clamp{i}", (1.03, s * 1.86, z), "Ring")
    D = .85; k = [(0, 0), (.3, 0), (1.9, 1.0), (2.1, .985), (2.3, 1.0)]; L = 3.2; mo("Deploy", "Ring", L, pos=[(t, (-D * (1 - v), 0, 0)) for t, v in k]); mo("Deploy", "Bellows", L, scale=[(t, (1 - D / 1.45 * (1 - v), 1, 1)) for t, v in k])
    for i in range(4): s = -1 if i % 2 == 0 else 1; t = 2.3 + .12 * i; mo("Deploy", f"Clamp{i}", L, rot=[(0, (0, 0, s * 75)), (t, (0, 0, s * 75)), (t + .3, (0, 0, -s * 3)), (min(t + .45, L), (0, 0, 0))])
    ev("Deploy", (.1, "beep"), (1.9, "thud"), (2.6, "thud"), (2.95, "thud"), (3.1, "steam")); pt("Use", (-1.3, 0, .25)); pt("Fx", (1.3, 0, .3))
FILM.update(kit_bridge=[("Bridge_Fold", "Deploy", 6, "front")], kit_lift=[("Lift", "Start", 4, "front"), ("Door_Side", "Open", 3, "front"), ("Door_Up", "Open", 4, "front"), ("Door_Hatch", "Open", 5, "front")], kit_lights=[("Light_Work", "Deploy", 4, "right"), ("Light_Warn", "Work", 3, "front")], kit_tunnel=[("Tunnel_Joint", "Deploy", 5, "front")])

# ==================== 잠자리 ====================
def ell(ry, rz_, n=16, cy=0, cz=0, flat=0): return [(cy + ry * math.cos(2 * pi * k / n), max(cz + rz_ * math.sin(2 * pi * k / n), flat) if flat is not None else cz + rz_ * math.sin(2 * pi * k / n)) for k in range(n)]
def bedding(z, x0=-.98, x1=.98, y0=-.88, y1=-.1, m="blanket", seed=0):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; soft((cx, cy, z + .075), (x1 - x0, y1 - y0, .16), "pillow", 9, 6); soft((x0 + .24, cy, z + .2), (.36, .6, .13), "white", 2.6, 6, rz(4), seed, .05); a = x0 + .55
    soft(((a + x1) / 2, cy - .01, z + .1), (x1 - a + .05, y1 - y0 + .05, .2), m, 6, 9, None, seed + 3, .035); soft((a + .06, cy, z + .195), (.2, y1 - y0 + .04, .07), "pillow", 4, 6, None, seed + 5, .04)
@item("living_quarters")
def Bunk():
    """2층 침대: 등뼈 기둥 둘에 배 모양 침상 두 개가 매달렸다. 폭 2.2, 깊이 1.0, 높이 2.05. 등 = y 0."""
    for s in (-1, 1):
        x = s * 1.02; poly([(x - .09, 0), (x + .09, 0), (x + .09, 2.05), (x - .09, 2.05)], -.16, -.01, .02, m="dark"); slab(x - .12, x + .12, -.62, 0, 0, .08, "gun", .015); F((x, -.16, 0), X, Z).rect(-.06, .06, .95, 1.35, .02, "paint", .02, .01)
        for z in (.42, 1.45): n0 = len(sk.OBJ); prism([(-.05, z - .24), (-.12, z - .24), (-.72, z - .03), (-.72, z + .02), (-.05, z + .02)], x - .035, x + .035, "gun", .01)
    for z in (.42, 1.45):                                                            # 침상: 앞이 둥글게 말린 껍데기
        prism([(-.06, z), (-.78, z - .02), (-.95, z + .05), (-1.0, z + .16), (-.985, z + .22), (-.95, z + .2), (-.93, z + .1), (-.8, z + .05), (-.06, z + .05)], -1.06, 1.06, "paint", .008); [poly([(s * 1.06, z - .01), (s * 1.12, z + .04), (s * 1.12, z + .36), (s * 1.06, z + .4)][::s], -.94, -.06, .015, m="paint2") for s in (-1, 1)]; bedding(z + .05, -1.03, 1.03, -.9, -.09, "blanket" if z < 1 else "blue", int(z * 10))
        f = F((0, -1.0, z + .04), X, (0, -.05, .12)); f.rect(-.98, .98, .02, .1, .012, "gun", .02, .004); slab(-1.05, 1.05, -.06, -.02, z + .05, z + .5, "dark"); front(-.06, z + .3).lamp(-.86, -.5, -.02, .02, 0, "EmitWhite", .02)
    slab(-1.05, 1.05, -.07, -.02, 2.0, 2.05, "dark"); [cyl((x, -1.03, 1.52), (x, -1.03, 1.86), .016, 8, m="steel") for x in (-.2, .4)]; cyl((-.2, -1.03, 1.86), (.4, -1.03, 1.86), .016, 8, m="steel")     # 떨어짐 막이
    for x in (.55, .9): wire([(x, -1.08, .02), (x, -1.08, 1.62), (x, -.98, 1.72)], .018, "steel", 7)
    [cyl((.55, -1.08, z), (.9, -1.08, z), .015, 6, m="steel") for z in (.3, .58, .86, 1.14, 1.42)]
    for x in (-.5, .02): slab(x - .24, x + .24, -.86, -.12, 0, .3, "dark", .02); f = front(-.86, .06); f.rect(x - .22, x + .22, .02, .22, .03, "paint2", .04, .015); f.grab(x, .13, .16, .03, r=.01)       # 밑 서랍
    P()
@item("living_quarters")
def Locker():
    """사물함: 문이 열리면 옷과 장화, 선반이 보인다. 폭 .62, 깊이 .55, 높이 2.0."""
    w, d, h = .31, .55, 2.0; [slab(*sorted((s * w, s * (w - .03))), -d + .05, 0, .08, h, "paint", .008) for s in (-1, 1)]; slab(-w + .004, w - .004, -.03, -.002, .08, h - .004, "dark"); slab(-w + .004, w - .004, -d + .053, -.003, h - .04, h - .004, "paint"); slab(-w + .004, w - .004, -d + .053, -.003, .084, .12, "dark"); slab(-w + .03, w - .03, -d + .08, 0, 0, .08, "dark"); prism([(-d + .02, h), (-.0, h + .1), (0, h), ], -w, w, "paint2", .008)
    slab(-w + .03, w - .03, -d + .09, -.03, 1.6, 1.625, "steel", .003); cyl((-w + .03, -.26, 1.52), (w - .03, -.26, 1.52), .014, 8, m="steel"); slab(-w + .04, w - .04, -d + .055, -d + .065, 1.88, 1.9, "EmitWhite", 0)
    for x, m, s in ((-.12, "blanket", 1), (.02, "blue", 2), (.14, "blanket", 3)): soft((x, -.26, 1.08), (.13, .36, .8), m, 3.4, 6, None, s, .09); wire([(x, -.26, 1.46), (x, -.26, 1.54)], .006, "steel", 5)
    for s in (-1, 1): soft((s * .09, -.3, .18), (.12, .3, .12), "rubber", 3, 4); soft((s * .09, -.21, .3), (.13, .14, .3), "rubber", 4, 4)
    soft((-.1, -.27, 1.72), (.24, .28, .18), "sand", 3, 4, None, 4, .05); slab(.08, .2, -.36, -.14, 1.625, 1.8, "red", .006); P()
    f = front(-d + .05, 0); f.rect(-w + .005, w - .005, .1, h - .02, .025, "dark", .03, .006, 0, True); f.rect(-w + .03, w - .03, .13, .88, .028, "paint", .07, .015, .024); f.rect(-w + .03, w - .03, .96, 1.94, .028, "paint", .07, .015, .024); f.louv(-.14, .14, 1.62, 1.82, 5, .05, .012); f.rect(-.1, .1, 1.36, 1.5, .012, "white", .02, .004, .05); f.louv(-.14, .14, .2, .36, 4, .05, .012); f.rect(.12, .25, .9, 1.26, .05, "gun", .03, .012, .03); f.lamp(.17, .2, 1.18, 1.21, .08, "EmitGreen", .006); g = F((0, -d + .05, 0), -X, Z); slab(-.12, .12, -d + .05, -d + .056, 1.3, 1.5, "white", .002); [slab(-w - .012, -w + .02, -d + .012, -d + .05, z - .05, z + .05, "steel") for z in (.3, 1.0, 1.75)]; P("Door", (-w, -d + .03, 0))
    y = -d - .035; cyl((.185, y + .02, 1.04), (.185, y - .02, 1.04), .03, 12, m="steel"); beam((.185, y - .02, 1.06), (.185, y - .02, .92), .03, .018, "orange"); P("Latch", (.185, y, 1.04), "Door")
    mo("Open", "Latch", 1.8, rot=[(0, (0, 0, 0)), (.3, (0, -85, 0)), (.9, (0, -85, 0)), (1.2, (0, 0, 0))]); mo("Open", "Door", 1.8, rot=[(0, (0, 0, 0)), (.35, (0, 0, 0)), (1.35, (0, 0, -112)), (1.55, (0, 0, -106)), (1.8, (0, 0, -108))]); ev("Open", (.25, "thud"), (1.35, "thud")); pt("Use", (0, -1.2, 0))
@item("living_quarters")
def Desk():
    """책상: 벽에서 뻗은 상판, 기운 화면, 관절등, 서랍. 폭 1.4, 깊이 .7, 높이 .76. 등 = y 0."""
    poly([(-.7, .7), (.7, .7), (.7, .755), (-.7, .755)], -.7, 0, .012, m="dark"); top(.755).pan([(-.68, -.62), (-.6, -.69), (.6, -.69), (.68, -.62), (.68, -.02), (-.68, -.02)], .016, "wood", .008); prism([(-.72, .7), (-.7, .775), (-.66, .775), (-.66, .69)], -.66, .66, "rubber", .01)
    prism([(-.02, 0), (-.5, 0), (-.5, .05), (-.16, .16), (-.14, .7), (-.02, .7)], -.68, -.6, "paint", .012); slab(.22, .68, -.62, -.02, .0, .7, "dark", .015); f = front(-.62, 0); f.rect(.24, .66, .04, .42, .025, "paint", .04, .012); f.grab(.45, .34, .16, .025, r=.01); slab(-.68, .3, -.05, -.01, .3, .7, "paint2")
    slab(-.45, .25, -.18, -.1, .77, .8, "dark"); beam((-.1, -.12, .78), (-.1, -.08, 1.0), .08, .05, "gun"); n0 = len(sk.OBJ); s = F((0, 0, 0), X, Z); s.pan(cham(-.34, .34, -.2, .22, .05), .05, "dark", .015, 0, True); s.pan(cham(-.3, .3, -.15, .18, .02), .004, "rubber", 0, .05); [s.rect(-.26, -.26 + L, z, z + .012, .002, "EmitCoil", 0, 0, .054) for z, L in ((.12, .22), (.09, .3), (.06, .16), (.0, .27), (-.03, .2))]; s.rect(.1, .26, -.1, .13, .002, "EmitAmber", 0, 0, .054); s.rect(.11, .25, -.09, .12, .002, "rubber", 0, 0, .0565); [s.strip((.12, -.08 + .05 * k), (.24, -.05 + .05 * k), .008, .001, "EmitAmber", 0, .0585) for k in range(4)]; xf(n0, mv(-.1, -.1, 1.08) @ Matrix.Rotation(math.radians(-12), 4, "X"))
    n0 = len(sk.OBJ); slab(-.24, .24, -.08, .08, 0, .022, "gun"); [slab(-.225 + .038 * i, -.193 + .038 * i, -.065 + .034 * j, -.037 + .034 * j, .02, .03, "white" if (i + j) % 5 else "orange", 0) for i in range(12) for j in range(4)]; xf(n0, mv(-.12, -.44, .772))
    x = .52; cyl((x, -.1, .77), (x, -.1, .8), .07, 14, .006, m="dark"); beam((x, -.1, .79), (x + .02, -.08, 1.16), .02, .02, "steel"); beam((x + .02, -.08, 1.16), (x - .16, -.32, 1.3), .02, .02, "steel"); [ball(p, .02, m="orange") for p in ((x + .02, -.08, 1.16), (x - .16, -.32, 1.3))]; n0 = len(sk.OBJ); lathe([(.03, .05), (.075, -.03), (.08, -.05), (.07, -.05), (.025, .02)], "paint", 14); lathe([(.045, -.02), (.05, -.035)], "EmitAmber", 10); xf(n0, mv(x - .18, -.35, 1.28) @ Matrix.Rotation(math.radians(20), 4, "X"))
    n0 = len(sk.OBJ); slab(-.1, .1, -.07, .07, 0, .03, "blue", .004); slab(-.09, .1, -.065, .065, .03, .055, "red", .004); xf(n0, mv(.42, -.45, .772) @ rz(18)); P()
    f = front(-.62, 0); f.rect(.24, .66, .46, .66, .025, "paint", .04, .012); f.grab(.45, .56, .16, .025, r=.01); slab(.26, .64, -.61, -.12, .47, .49, "steel", .003); [slab(x_ - .008, x_ + .008, -.61, -.12, .48, .62, "steel", .003) for x_ in (.268, .632)]; slab(.3, .44, -.55, -.35, .49, .52, "white", .003); slab(.47, .6, -.5, -.28, .49, .54, "sand", .004); P("Drawer", (.45, -.62, .56)); mo("Open", "Drawer", 1.0, pos=[(0, (0, 0, 0)), (.7, (0, -.37, 0)), (.85, (0, -.355, 0)), (1.0, (0, -.36, 0))]); ev("Open", (.7, "thud")); pt("Use", (0, -1.1, 0))
@item("living_quarters")
def Chair():
    """도는 의자. 원점 = 바닥 가운데, 앞 = -Y. 앉는 높이 .47."""
    for k in range(5): a = k * 2 * pi / 5 + .3; d = Vector((math.cos(a), math.sin(a), 0)); beam(d * .03 + Z * .1, d * .27 + Z * .06, .05, .035, "dark"); cyl(d * .27 + Z * .03 - Z.cross(d) * .014, d * .27 + Z * .03 + Z.cross(d) * .014, .03, 10, m="rubber")
    cyl((0, 0, .07), (0, 0, .22), .04, 12, m="gun"); cyl((0, 0, .2), (0, 0, .4), .024, 10, m="chrome"); P()
    slab(-.16, .16, -.14, .16, .37, .41, "dark"); poly(cham(-.23, .23, .4, .435, .012), -.23, .21, .012, m="paint"); soft((0, -.01, .455), (.45, .44, .09), "fabric", 5, 6); beam((0, .17, .39), (0, .28, .5), .1, .03, "dark"); beam((0, .28, .49), (0, .27, .86), .1, .03, "dark"); n0 = len(sk.OBJ); front(0, 0).pan([(-.17, -.2), (.17, -.2), (.22, -.05), (.2, .2), (.12, .25), (-.12, .25), (-.2, .2), (-.22, -.05)], .03, "paint", .012, 0, True); soft((0, -.045, .02), (.36, .07, .36), "fabric", 4, 6); xf(n0, mv(0, .245, .8) @ Matrix.Rotation(math.radians(-8), 4, "X"))
    for s in (-1, 1): wire([(s * .15, .05, .39), (s * .27, .05, .42), (s * .28, .05, .62)], .014, "steel", 7); slab(s * .28 - .025, s * .28 + .025, -.12, .12, .62, .65, "rubber")
    P("Seat", (0, 0, .4)); mo("Use", "Seat", 1.6, rot=[(0, (0, 0, 0)), (.9, (0, 0, 62)), (1.25, (0, 0, 56)), (1.6, (0, 0, 58))])
@item("living_quarters")
def SleepingBag():
    """침낭: 깔개 위에 편 자루, 머리 쪽(-X)이 젖혀 있다. 2.0×.75."""
    slab(-1.0, 1.0, -.37, .37, 0, .025, "rubber", .008); R = []
    for k in range(29): x = -.62 + 1.55 * k / 28; t = k / 28; w = .33 - .1 * t ** 2; h = .105 * (1 - .15 * t) * (1 if k % 4 else .72); w *= 1 if k % 4 else .97; e = 1 if k < 28 else .4; R.append((x, [(math.copysign(abs(math.cos(a)) ** .7, math.cos(a)) * w * e, max(.02, .1 + h * e * math.copysign(abs(math.sin(a)) ** .8, math.sin(a)))) for a in (2 * pi * i / 18 for i in range(18))]))
    loft(R, "blanket", (1, 1), XY); soft((-.72, 0, .06), (.55, .66, .07), "fabric", 4, 6, None, 1, .04); soft((-.5, .06, .16), (.3, .62, .13), "orange", 3, 8, rz(7), 2, .1); soft((-.78, 0, .13), (.28, .46, .13), "pillow", 2.8, 6, rz(-5), 3, .05); wire([(-.45, -.3, .13), (.2, -.31, .12), (.85, -.2, .11)], .008, "steel", 5); P()
@item("living_quarters")
def Footlocker():
    """개인 상자: 걸쇠 둘이 풀리고 뚜껑이 뒤로 열린다. .9×.5×.48."""
    w, d = .45, .25; loft([(.03, octa(w - .02, .05, d - .02)), (.3, octa(w, .05, d)), (.3, octa(w - .025, .04, d - .025)), (.06, octa(w - .045, .04, d - .045))], "paint", (1, 0)); q = octa(w - .045, .04, d - .045); top(.06).pan(q, .004, "fabric", 0); loft([(.26, octa(w + .012, .05, d + .012)), (.3, octa(w + .012, .05, d + .012)), (.3, octa(w - .02, .04, d - .02)), (.26, octa(w - .02, .04, d - .02))], "dark", (0, 0))
    [slab(s * w - .07 * (s > 0), s * w + .07 * (s < 0), t * d - .07 * (t > 0), t * d + .07 * (t < 0), 0, .1, "dark", .012) for s in (-1, 1) for t in (-1, 1)]; [F((s * (w - .004), 0, .16), Y * s, Z).grab(0, .03, .16, 0, r=.012) for s in (-1, 1)]; f = front(-d + .004, 0); f.rect(-.12, .12, .1, .2, .012, "white", .02, .004)
    soft((-.2, -.03, .16), (.36, .34, .15), "blanket", 3.4, 5, rz(5), 1, .05); soft((-.2, .0, .25), (.3, .3, .08), "blue", 3.4, 5, rz(-6), 2, .05); slab(.04, .2, -.16, .05, .06, .24, "red", .006); slab(.05, .19, -.15, .04, .24, .27, "white", .004); cyl((.3, -.05, .06), (.3, -.05, .27), .05, 12, .01, m="gun"); lathe([(.045, .06), (.05, .2), (.02, .24), (.02, .28)], "blue", 10, mv(.32, .1, 0)); P()
    loft([(.302, octa(w + .012, .05, d + .012)), (.34, octa(w + .012, .05, d + .012)), (.46, octa(w - .05, .05, d - .06)), (.48, octa(w - .08, .05, d - .09)), ], "paint", (0, 1)); loft([(.302, octa(w + .012, .05, d + .012)), (.302, octa(w - .015, .04, d - .015)), (.33, octa(w - .03, .04, d - .03)), (.445, octa(w - .07, .04, d - .08))], "dark", (0, 1)); sk.OBJ[-1].data.flip_normals()
    loft([(.3015, octa(w + .012, .05, d + .012)), (.3016, octa(w - .02, .04, d - .02))], "dark", (0, 0)); sk.OBJ[-1].data.flip_normals(); t = top(.48); t.rect(-.3, .3, -.12, .12, .012, "paint2", .05, .006); [slab(s * .24 - .03, s * .24 + .03, -d - .02, d + .02, .3, .335, "dark") for s in (-1, 1)]; [cyl((s * .24 - .05, d + .02, .3), (s * .24 + .05, d + .02, .3), .016, 8, m="steel") for s in (-1, 1)]; P("Lid", (0, d + .02, .3))
    for s, n in ((-1, "L"), (1, "R")): slab(s * .24 - .035, s * .24 + .035, -d - .036, -d - .018, .2, .335, "orange", .006); P("Latch" + n, (s * .24, -d - .02, .2)); mo("Open", "Latch" + n, 1.7, rot=[(0, (0, 0, 0)), (.05 + .16 * (s > 0), (0, 0, 0)), (.25 + .16 * (s > 0), (145, 0, 0)), (.35 + .16 * (s > 0), (135, 0, 0))])
    mo("Open", "Lid", 1.7, rot=[(0, (0, 0, 0)), (.5, (0, 0, 0)), (1.35, (-108, 0, 0)), (1.5, (-103, 0, 0)), (1.7, (-105, 0, 0))]); ev("Open", (.2, "thud"), (.36, "thud"), (1.35, "thud")); pt("Use", (0, -.9, 0))

# ==================== 먹는 곳 ====================
@item("living_mess")
def Mess_Table():
    """긴 식탁 2.4×.8, 높이 .76. 길이 X."""
    top(.71).pan(cham(-1.2, 1.2, -.4, .4, .1), .05, "wood", .01, 0, True); loft([(.69, octa(1.215, .11, .415)), (.745, octa(1.215, .11, .415)), (.745, octa(1.19, .1, .39)), (.69, octa(1.19, .1, .39))], "dark", (0, 0)); [top(.76).rect(x - .006, x + .006, -.39, .39, .0015, "dark", 0, 0) for x in (-.4, .4)]
    for s in (-1, 1): x = s * .82; prism([(-.3, 0), (.3, 0), (.3, .05), (.1, .12), (.07, .58), (.3, .66), (.3, .7), (-.3, .7), (-.3, .66), (-.07, .58), (-.1, .12), (-.3, .05)], x - .05, x + .05, "paint", .012); [slab(x - .08, x + .08, q * .3 - .06, q * .3 + .06, 0, .03, "rubber") for q in (-1, 1)]
    beam((-.8, 0, .3), (.8, 0, .3), .05, .1, "gun"); P()
@item("living_mess")
def Mess_Bench():
    """걸상(긴 것) 2.2×.36, 높이 .46."""
    top(.42).pan(cham(-1.1, 1.1, -.18, .18, .05), .04, "wood", .01, 0, True); beam((-1.0, 0, .4), (1.0, 0, .4), .12, .05, "dark"); [(prism([(-.17, 0), (-.11, 0), (-.05, .39), (.05, .39), (.11, 0), (.17, 0), (.09, .42), (-.09, .42)], s * .8 - .03, s * .8 + .03, "paint", .008), slab(s * .8 - .05, s * .8 + .05, -.18, -.1, 0, .02, "rubber"), slab(s * .8 - .05, s * .8 + .05, .1, .18, 0, .02, "rubber")) for s in (-1, 1)]; P()
@item("living_mess")
def Mess_Stool():
    """둥근 걸상, 높이 .46."""
    lathe([(.19, 0), (.19, .02), (.1, .05), (.045, .08), (.045, .36), (.12, .4)], "dark", 16); lathe([(.17, .39), (.185, .41), (.185, .43)], "paint", 18); lathe([(.175, .43), (.18, .45), (.15, .468)], "fabric", 18); ring((0, 0, .2), Z, .13, .011, 16, "steel"); [beam((0, 0, .2), (.13 * math.cos(a), .13 * math.sin(a), .2), .015, .015, "steel") for a in (0, 2.09, 4.19)]; P()
@item("living_mess")
def Kitchen():
    """조리대 2.4: 화구 둘(달아오름), 개수대와 물꼭지, 뒷벽 걸이와 후드. 깊이 .7, 상판 .92. 등 = y 0."""
    slab(-1.2, 1.2, -.64, 0, .1, .86, "dark"); slab(-1.16, 1.16, -.56, 0, 0, .1, "rubber"); f = front(-.64, 0)
    for k, m in enumerate(("paint", "paint2", "paint")): a = -1.18 + .8 * k; f.rect(a, a + .76, .14, .62, .03, m, .06, .015); f.rect(a, a + .76, .66, .84, .03, "gun", .03, .012); f.grab(a + .38, .55, .24, .03, r=.011)
    [cyl((x, -.67, .75), (x, -.7, .75), .028, 12, .004, m="orange") for x in (-1.05, -.93, -.69, -.57)]; f.lamp(-.84, -.78, .74, .76, .03, "EmitRed", .006)
    t = top(.86); t.rect(-1.22, .12, -.69, 0, .05, "chrome", .02, .01); t.rect(.68, 1.22, -.69, 0, .05, "chrome", .02, .01); slab(.1, .7, -.69, -.56, .86, .91, "chrome", .008); slab(.1, .7, -.12, 0, .86, .91, "chrome", .008); loft([(.905, [(.12, -.56), (.68, -.56), (.68, -.12), (.12, -.12)]), (.7, [(.15, -.53), (.65, -.53), (.65, -.15), (.15, -.15)]), ], "steel", (0, 0)); sk.OBJ[-1].data.flip_normals(); top(.7).pan([(.15, -.53), (.65, -.53), (.65, -.15), (.15, -.15)], .003, "steel", 0); cyl((.4, -.34, .7), (.4, -.34, .708), .03, 10, m="dark")
    wire([(.4, -.07, .9), (.4, -.07, 1.16)] + arc((.4, -.15, 1.16), .08, 0, 180, 6, Y, Z) + [(.4, -.23, 1.08)], .016, "steel", 8); [cyl((.4 + s * .09, -.07, .91), (.4 + s * .09, -.07, .96), .022, 10, m="red" if s < 0 else "blue") for s in (-1, 1)]
    for x in (-.99, -.63): lathe([(.15, .91), (.15, .918), (.14, .922)], "dark", 20, mv(x, -.34, 0)); [ring((x, -.34, .924), Z, r, .009, 20, "EmitRed") for r in (.045, .08, .115)]
    slab(-1.2, 1.2, -.04, 0, .9, 1.5, "paint2"); fr = front(-.04, 0); fr.rect(-.3, 1.16, 1.0, 1.44, .012, "steel", .03, .004); cyl((-.2, -.1, 1.34), (1.1, -.1, 1.34), .011, 8, m="steel"); [slab(x - .01, x + .01, -.11, -.05, 1.33, 1.35, "steel", .002) for x in (-.18, .45, 1.08)]
    for k, x in enumerate((-.1, .04, .18, .84, .98)):                                # 걸어 둔 조리 도구
        wire([(x, -.1, 1.355), (x, -.115, 1.33), (x, -.11, 1.1)], .007, "steel", 5); slab(x - .035, x + .035, -.118, -.108, 1.0, 1.1, "steel" if k % 2 else "wood", .003)
    prism([(-.0, 1.62), (-.6, 1.62), (-.6, 1.7), (-.3, 1.98), (0, 1.98)], -1.18, -.44, "paint", .012); slab(-1.1, -.52, -.55, -.05, 1.612, 1.625, "dark", 0); slab(-1.0, -.62, -.33, -.27, 1.604, 1.614, "EmitWhite", 0); slab(-.95, -.67, -.24, 0, 1.96, 2.3, "gun"); slab(-.36, 1.18, -.34, 0, 1.62, 1.66, "dark"); [slab(x, x + .22, -.3, -.06, 1.66, 1.66 + h, m, .012) for x, h, m in ((-.3, .2, "white"), (-.02, .26, "blue"), (.27, .17, "sand"), (.88, .24, "red"))]; [lathe([(.06, 1.66), (.06, 1.8), (.045, 1.83)], "Glass", 12, mv(x, -.18, 0)) for x in (.6, .76)]; [lathe([(.05, 1.665), (.05, 1.74)], m, 10, mv(x, -.18, 0)) for x, m in ((.6, "copper"), (.76, "sand"))]; P(); pt("Use", (-.4, -1.1, 0)); pt("Fx", (-.81, -.34, 1.0))
@item("living_mess")
def Drink_Machine():
    """음료 기계: 유리통 둘 속에서 젓개가 돌고, 꼭지가 내려와 컵에 따른다. 폭 .7, 깊이 .5, 높이 1.72."""
    slab(-.345, .345, -.46, -.004, .08, .92, "dark", .02); slab(-.31, .31, -.42, 0, 0, .08, "rubber"); f = front(-.46, 0); f.rect(-.33, .33, .13, .82, .035, "paint", .08, .02); f.rect(-.2, .2, .24, .6, .02, "paint2", .06, .01, .033); f.louv(-.14, .14, .3, .52, 5, .05, .012)
    slab(-.35, .35, -.52, 0, .9, .96, "gun", .015); grate(-.28, .28, -.49, -.26, .968, .01, .05); slab(-.343, .343, -.2, -.004, .95, 1.3, "dark"); slab(-.35, .35, -.46, 0, 1.24, 1.34, "paint", .02); f = front(-.46, 1.24); f.lamp(-.28, -.1, .035, .065, 0, "EmitAmber", .01); f.lamp(.1, .28, .035, .065, 0, "EmitCoil", .01)
    for s, m in ((-1, "copper"), (1, "water")): lathe([(.15, 1.34), (.15, 1.38)], "dark", 16, mv(s * .17, -.22, 0)); lathe([(.14, 1.375), (.14, 1.64), (.13, 1.66)], "Glass", 18, mv(s * .17, -.22, 0)); lathe([(.128, 1.38), (.128, 1.57)], "red" if s < 0 else "blue", 16, mv(s * .17, -.22, 0)); lathe([(.152, 1.65), (.152, 1.69), (.1, 1.72)], "paint2", 16, mv(s * .17, -.22, 0))
    lathe([(.028, .97), (.036, 1.06)], "white", 12, mv(-.17, -.37, 0)); P()
    for s, n in ((-1, "L"), (1, "R")): x = s * .17; cyl((x, -.22, 1.57), (x, -.22, 1.65), .012, 8, m="steel"); slab(x - .1, x + .1, -.232, -.208, 1.565, 1.6, "steel", .004); P("Stir" + n, (x, -.22, 1.6)); mo("Work", "Stir" + n, 4.0, "linear", rot=[(0, (0, 0, 0)), (4.0, (0, 0, s * 720))])
    cyl((-.17, -.37, 1.12), (-.17, -.37, 1.26), .026, 10, m="steel"); cyl((-.17, -.37, 1.1), (-.17, -.37, 1.14), .014, 8, m="rubber"); slab(-.2, -.14, -.42, -.32, 1.17, 1.2, "orange"); P("Tap", (-.17, -.37, 1.2)); cyl((-.17, -.37, 1.0), (-.17, -.37, 1.14), .005, 6, m="EmitAmber"); P("Pour", (-.17, -.37, 1.14), "Tap")
    mo("Work", "Tap", 4.0, pos=[(0, (0, 0, 0)), (.4, (0, 0, 0)), (.9, (0, 0, -.045)), (3.0, (0, 0, -.045)), (3.4, (0, 0, .005)), (4.0, (0, 0, 0))]); mo("Work", "Pour", 4.0, scale=[(0, (.01, .01, .01)), (1.0, (.01, .01, .01)), (1.15, (1, 1, .75)), (2.7, (1, 1, .6)), (2.85, (.01, .01, .01)), (4.0, (.01, .01, .01))]); ev("Work", (.3, "beep"), (1.1, "steam"), (3.2, "beep")); pt("Use", (0, -1.1, 0)); pt("Fx", (-.17, -.37, 1.05))
@item("living_mess")
def Fridge():
    """냉장고: 두꺼운 문이 열리면 불 켜진 칸에 식량이 보인다. 폭 .8, 깊이 .72, 높이 1.95."""
    w, d, h = .4, .62, 1.95; [slab(*sorted((s * w, s * (w - .06))), -d, 0, .1, h, "paint", .015) for s in (-1, 1)]; slab(-w + .004, w - .004, -.06, -.002, .1, h - .01, "white"); slab(-w + .004, w - .004, -d + .003, -.003, h - .24, h - .003, "paint", .008); slab(-w + .004, w - .004, -d + .003, -.003, .104, .2, "dark"); slab(-w + .03, w - .03, -d + .04, 0, 0, .1, "rubber"); front(-d, 0).louv(-.28, .28, h - .19, h - .06, 4, 0, .015)
    slab(-w + .06, w - .06, -d + .03, -.05, .2, .22, "white", 0); [slab(*sorted((s * (w - .06), s * (w - .066))), -d + .02, -.05, .2, h - .24, "white", 0) for s in (-1, 1)]; slab(-.3, .3, -.4, -.34, h - .25, h - .235, "EmitWhite", 0); [slab(-w + .066, w - .066, -d + .05, -.06, z, z + .015, "steel", .003) for z in (.62, 1.0, 1.36)]; R = random.Random(4)
    for z, H in ((.22, .3), (.635, .28), (1.015, .26), (1.375, .22)):
        x = -.31
        while x < .24:
            v = R.uniform(.1, .17); k = R.random(); hh = H * R.uniform(.6, .95); m = R.choice(("red", "blue", "white", "sand", "orange", "leaf"))
            lathe([(v * .48, z), (v * .48, z + hh * .75), (v * .2, z + hh * .9), (v * .2, z + hh)], m, 10, mv(x + v / 2, -.3 + R.uniform(-.08, .08), 0)) if k > .5 else slab(x, x + v * .92, -.45, -.14, z, z + hh * .8, m, .008); x += v + .015
    P(); f = front(-d, 0); f.rect(-w, w, .2, h - .26, .09, "dark", .04, .015, .004, True); f.rect(-w + .04, w - .04, .24, .82, .035, "paint", .08, .02, .09); f.rect(-w + .04, w - .04, .9, h - .3, .035, "paint", .08, .02, .09); f.rect(-.14, .14, 1.3, 1.5, .012, "white", .04, .004, .123); b = F((0, -d - .004, 0), -X, Z); b.rect(-w + .05, w - .05, .26, h - .32, .02, "white", .04, .01); [slab(-w + .08, w - .08, -d + .015, -d + .1, z, z + .07, "steel", .005) for z in (.4, .9)]; [lathe([(.03, z), (.03, z + .16), (.014, z + .2), (.014, z + .23)], m, 8, mv(x, -d + .055, 0)) for z, x, m in ((.42, -.2, "leaf"), (.42, -.08, "red"), (.42, .1, "blue"), (.92, -.12, "orange"), (.92, .15, "white"))]
    [slab(-w - .02, -w + .04, -d - .06, -d, z - .05, z + .05, "steel") for z in (.32, 1.58)]; P("Door", (-w, -d - .03, 0))
    x = .3; y = -d - .13; [slab(x - .02, x + .02, y - .05, y + .01, z - .03, z + .03, "dark") for z in (.96, 1.24)]; cyl((x, y - .05, .92), (x, y - .05, 1.28), .018, 10, m="chrome"); P("Handle", (x, y, 1.1), "Door"); mo("Open", "Handle", 1.8, pos=[(0, (0, 0, 0)), (.2, (0, -.025, 0)), (.5, (0, -.025, 0)), (.7, (0, 0, 0))]); mo("Open", "Door", 1.8, rot=[(0, (0, 0, 0)), (.2, (0, 0, 0)), (.35, (0, 0, -5)), (1.35, (0, 0, -114)), (1.55, (0, 0, -108)), (1.8, (0, 0, -110))]); ev("Open", (.25, "steam"), (1.35, "thud")); pt("Use", (0, -1.3, 0))
@item("living_mess")
def Food_Tray():
    """식판: 칸마다 배급식. .4×.28."""
    loft([(0, octa(.18, .03, .12)), (.018, octa(.2, .035, .14)), (.022, octa(.2, .035, .14)), (.022, octa(.188, .03, .128)), (.006, octa(.172, .03, .112))], "gun", (1, 1)); [slab(*b, .006, .02, "gun", .003) for b in ((-.18, .18, .0, .008), (-.03, -.022, -.12, 0), (.06, .068, 0, .12))]; soft((-.1, -.055, .02), (.12, .08, .04), "sand", 2.6, 4, None, 1, .08); soft((.08, -.058, .018), (.16, .08, .03), "red", 2.6, 4, None, 2, .1); [ball((-.12 + .03 * k, .05 + .02 * (k % 3), .02), .013, m="leaf") for k in range(5)]; slab(.09, .16, .03, .1, .008, .035, "wood", .01); beam((-.175, .025, .024), (-.05, .1, .024), .012, .003, "chrome", 0); P()
@item("living_mess")
def Cup(): lathe([(.032, 0), (.04, .01), (.042, .09), (.038, .09), (.034, .02)], "paint", 16); lathe([(.0365, .06), (.0365, .066)], "rubber", 14); lathe([(.0425, .03), (.0425, .045)], "orange", 16); wire([(.038, 0, .075), (.068, 0, .072), (.072, 0, .045), (.062, 0, .022), (.038, 0, .02)], .006, "steel", 6); P()
@item("living_mess")
def Pot():
    """냄비: 끓으면 뚜껑이 달그락거린다. 지름 .3."""
    lathe([(.12, 0), (.14, .015), (.145, .15), (.152, .155), (.152, .16), (.138, .16), (.132, .03)], "steel", 22); lathe([(.137, .11), (.137, .115)], "copper", 18); [wire([(s * .14, -.05, .125), (s * .185, -.045, .13), (s * .185, .045, .13), (s * .14, .05, .125)], .009, "rubber", 6) for s in (-1, 1)]; P(); lathe([(.15, .162), (.15, .168), (.08, .188), (.02, .194)], "steel", 22); lathe([(.012, .19), (.012, .21), (.028, .215), (.024, .232)], "rubber", 12); P("Lid", (.14, 0, .165))
    K = [(0, (0, 0, 0))]; [K.extend([(t, (0, a, 0)), (t + .09, (0, 0, 0))]) for t, a in ((.3, 4), (.52, 2.5), (.8, 5), (1.0, 2), (1.9, 3.5), (2.1, 5), (2.3, 2), (3.1, 4), (3.35, 3))]; mo("Work", "Lid", 4.0, rot=K + [(4.0, (0, 0, 0))]); ev("Work", (.8, "steam"), (2.1, "steam"), (3.1, "steam")); pt("Fx", (-.1, 0, .2))
FILM.update(living_quarters=[("Locker", "Open", 3, "front"), ("Footlocker", "Open", 4, "front")], living_mess=[("Drink_Machine", "Work", 3, "front"), ("Fridge", "Open", 3, "front")])

# ==================== 씻는 곳 ====================
def basin(x, y, z, a, b, dep, m="white"):
    """둥근 대야: 겉과 속을 한 번에."""
    e = lambda p, q, k=2.6: [(math.copysign(abs(math.cos(t)) ** (2 / k), math.cos(t)) * p, math.copysign(abs(math.sin(t)) ** (2 / k), math.sin(t)) * q) for t in (2 * pi * i / 24 for i in range(24))]; return loft([(z - dep * 1.25, e(a * .5, b * .5)), (z - dep * .6, e(a * .88, b * .88)), (z - .02, e(a, b)), (z, e(a * .985, b * .985)), (z, e(a * .88, b * .86)), (z - dep * .55, e(a * .74, b * .72)), (z - dep, e(a * .3, b * .3))], m, (1, 1), mv(x, y, 0))
def tap(x, y, z, m="chrome"): cyl((x, y, z), (x, y, z + .05), .03, 12, .004, m=m); wire([(x, y, z + .04), (x, y, z + .17), (x, y - .03, z + .21), (x, y - .1, z + .21), (x, y - .13, z + .17)], .014, m, 8); beam((x, y, z + .08), (x + .09, y, z + .11), .02, .014, m)
@item("living_wash")
def Sink():
    """세면대: 벽 기둥에서 내민 대야, 빛 테두리 거울, 선반, 수건. 폭 .7, 깊이 .52, 대야 .86. 등 = y 0."""
    slab(-.35, .35, -.06, 0, .3, 2.0, "dark", .015); f = front(-.06, 0); f.rect(-.33, .33, .95, 1.98, .02, "paint", .06, .01); f.rect(-.27, .27, 1.18, 1.9, .012, "dark", .05, .004, .02); f.rect(-.215, .215, 1.24, 1.84, .006, "chrome", .04, 0, .032); [f.rect(*sorted((s * .235, s * .255)), 1.28, 1.8, .006, "EmitWhite", 0, 0, .032) for s in (-1, 1)]
    prism([(-.05, .32), (-.14, .32), (-.4, .66), (-.42, .76), (-.05, .78)], -.12, .12, "paint", .02); basin(0, -.29, .87, .31, .23, .14); tap(0, -.1, .87); cyl((0, -.3, .731), (0, -.3, .737), .025, 10, m="dark"); slab(-.3, .3, -.17, -.06, 1.08, 1.095, "steel", .003)
    lathe([(.028, 1.095), (.032, 1.18), (.02, 1.185)], "blue", 12, mv(-.2, -.115, 0)); [beam((-.2 + a, -.115, 1.13), (-.2 + 2.4 * a, -.105, 1.27), .008, .008, m) for a, m in ((-.012, "orange"), (.01, "white"))]; lathe([(.025, 1.095), (.03, 1.1), (.03, 1.17), (.012, 1.185), (.012, 1.2)], "leaf", 12, mv(.18, -.115, 0)); wire([(.33, -.08, .8), (.42, -.08, .8), (.42, -.36, .8), (.33, -.36, .8)], .009, "steel", 6); soft((.42, -.22, .66), (.05, .24, .34), "sand", 5, 6, None, 3, .05); [wire([(x, -.2, .5), (x, -.2, .2), (x, -.03, .14)], .018, "steel", 7) for x in (-.06, .06)]; P(); pt("Use", (0, -.9, 0)); pt("Fx", (0, -.23, .9))
@item("living_wash")
def Shower():
    """샤워 칸 1.0×1.0×2.25: 모서리를 친 앞, 유리문이 앞으로 열린다. 등 = y 0."""
    q = [(-.5, 0), (-.5, -.72), (-.24, -1.0), (.5, -1.0), (.5, 0)]; q = q[::-1] if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(5)) < 0 else q; loft([(0, q), (.12, q), (.12, inset(q, .07)), (.06, inset(q, .1))], "dark"); grate(-.3, .3, -.62, -.2, .075, .012, .06, "steel"); loft([(2.1, q), (2.25, q)], "paint"); loft([(2.249, inset(q, .1)), (2.3, inset(q, .16))], "paint2")
    slab(-.5, .5, -.05, 0, .12, 2.1, "white"); slab(.45, .5, -1.0, 0, .12, 2.1, "white"); g = F((.5, 0, 0), Y, Z); g.rect(-.94, -.04, .3, 1.98, .03, "paint2", .08, .015); slab(-.5, -.46, -.72, 0, .12, 2.1, "white"); g = F((-.5, 0, 0), -Y, Z); g.rect(.04, .68, .3, 1.98, .03, "paint2", .08, .015); [slab(x - .03, x + .03, y - .03, y + .03, .1, 2.12, "gun") for x, y in ((-.47, -.72), (-.23, -.97), (.47, -.97))]
    F((-.485, -.735, .12), (.25, -.255, 0), Z).rect(.01, .35, 0, 1.98, .012, "Glass", 0, 0); [slab(.03 + .11 * k, .034 + .11 * k, -.052, -.05, .2, 2.0, "dark", 0) for k in range(-4, 4)]
    wire([(0, -.06, 1.0), (0, -.09, 1.0), (0, -.09, 1.98), (0, -.2, 2.03), (0, -.36, 2.03)], .015, "chrome", 8); lathe([(.02, 2.03), (.1, 2.0), (.11, 1.985)][::-1], "chrome", 18, mv(0, -.38, 0)); [cyl((x, -.05, 1.05), (x, -.12, 1.05), .032, 10, .005, m=m) for x, m in ((-.1, "blue"), (.1, "red"))]; slab(.28, .44, -.2, -.05, 1.15, 1.17, "steel"); lathe([(.03, 1.17), (.03, 1.3), (.012, 1.32), (.012, 1.35)], "leaf", 10, mv(.37, -.12, 0)); slab(-.2, .2, -.5, -.42, 2.09, 2.102, "EmitWhite", 0); slab(-.24, .5, -1.0, -.95, 2.02, 2.1, "gun"); front(-1.0, 2.1).lamp(.1, .3, .06, .08, 0, "EmitCoil", .01); P()
    x0, x1, y = -.2, .44, -.975; slab(x0 + .02, x1 - .02, y - .006, y + .006, .14, 2.0, "Glass", 0); [slab(x - .02, x + .02, y - .018, y + .018, .125, 2.02, "gun", .004) for x in (x0 + .02, x1 - .02)]; [slab(x0, x1, y - .018, y + .018, z, z + .04, "gun", .004) for z in (.125, 1.98)]; slab(x0 + .04, x1 - .04, y - .01, y + .01, .75, 1.3, "white", 0); cyl((x0 + .08, y - .05, .9), (x0 + .08, y - .05, 1.2), .012, 8, m="chrome"); [cyl((x0 + .08, y, z), (x0 + .08, y - .05, z), .01, 6, m="chrome") for z in (.92, 1.18)]; P("Door", (x1, y, .125))
    mo("Open", "Door", 1.3, rot=[(0, (0, 0, 0)), (.12, (0, 0, 2)), (.22, (0, 0, 2)), (1.0, (0, 0, 98)), (1.13, (0, 0, 93)), (1.3, (0, 0, 95))]); ev("Open", (1.0, "thud")); pt("Use", (0, -1.5, 0)); pt("Fx", (0, -.38, 1.95))
@item("living_wash")
def Toilet():
    """변기 칸 1.0×1.5×2.1: 문이 앞으로 열리고 안에 변기가 있다. 여러 칸을 1.0 간격으로 늘어세운다. 등 = y 0."""
    [slab(*sorted((s * .497, s * .47)), -1.42, -.004, .15, 2.05, "paint2", .006) for s in (-1, 1)]; slab(-.5, .5, -.03, 0, 0, 2.1, "white"); [slab(s * .5 - .035 * (s > 0), s * .5 + .035 * (s < 0), -1.5, -1.42, 0, 2.1, "dark") for s in (-1, 1)]; slab(-.5, .5, -1.5, -1.43, 2.05, 2.12, "dark"); slab(.33, .47, -1.49, -1.45, .15, 2.05, "paint", .008); [slab(s * .47 - .02, s * .47 + .02, -.25, -.2, 0, .16, "steel") for s in (-1, 1)]
    e = lambda a, b, cy: [(a * math.cos(2 * pi * i / 20), cy + b * math.sin(2 * pi * i / 20) * (1.18 if math.sin(2 * pi * i / 20) < 0 else .9)) for i in range(20)]; loft([(.0, e(.13, .2, -.36)), (.05, e(.12, .18, -.36)), (.2, e(.12, .18, -.36)), (.36, e(.19, .24, -.4)), (.4, e(.195, .25, -.4)), (.4, e(.13, .17, -.41)), (.3, e(.1, .13, -.4)), (.22, e(.04, .05, -.36))], "white"); loft([(.402, e(.2, .255, -.4)), (.425, e(.2, .255, -.4)), (.425, e(.125, .165, -.42)), (.402, e(.125, .165, -.42))], "dark", (0, 0)); n0 = len(sk.OBJ); poly([(-.19, 0), (.19, 0), (.17, .34), (.1, .42), (-.1, .42), (-.17, .34)], 0, .025, .008, m="white"); xf(n0, mv(0, -.19, .43) @ Matrix.Rotation(math.radians(-10), 4, "X"))
    slab(-.24, .24, -.15, -.03, .4, .92, "paint", .025); front(-.15, .6).rect(-.15, .15, .0, .2, .012, "paint2", .03, .006); slab(-.05, .05, -.165, -.15, .82, .87, "chrome", .006); wire([(.46, -.45, .78), (.41, -.45, .78), (.41, -.95, .78), (.46, -.95, .78)], .016, "steel", 8); cyl((-.41, -.62, .72), (-.41, -.5, .72), .055, 14, m="white"); slab(-.47, -.4, -.64, -.48, .78, .8, "steel", .004); P()
    slab(-.45, .325, -1.495, -1.455, .15, 2.03, "dark", .006); f = front(-1.495, 0); f.rect(-.42, .3, .2, .95, .016, "paint", .07, .01); f.rect(-.42, .3, 1.02, 1.98, .016, "paint", .07, .01); f.louv(-.24, .12, .3, .52, 4, .016, .012); f.rect(.2, .28, 1.02, 1.16, .012, "gun", .015, .004, .016); f.lamp(-.1, -.02, 1.6, 1.63, .016, "EmitGreen", .006); F((0, -1.455, 0), -X, Z).rect(-.28, .4, .22, 1.96, .01, "white", .06, .005); beam((.24, -1.54, 1.08), (.13, -1.54, 1.08), .015, .022, "chrome"); P("Door", (-.455, -1.475, 0)); mo("Open", "Door", 1.3, rot=[(0, (0, 0, 0)), (.1, (0, 0, 0)), (1.0, (0, 0, -96)), (1.13, (0, 0, -89)), (1.3, (0, 0, -92))]); ev("Open", (.05, "beep"), (1.0, "thud")); pt("Use", (0, -2.0, 0))
@item("living_wash")
def Washer():
    """세탁기: 통 속 빨래가 돌고, 둥근 유리문이 옆으로 열린다. .68×.65×.95, 위로 포갤 수 있다. 등 = y 0."""
    w, d = .34, .6; cz = .47; slab(-w + .004, w - .004, -.05, -.002, .064, .945, "dark"); [slab(*sorted((s * w, s * (w - .03))), -d, 0, .06, .95, "paint", .012) for s in (-1, 1)]; slab(-w - .003, w + .003, -d - .003, .0, .925, .955, "paint", .01); slab(-w + .004, w - .004, -d + .004, -.004, .064, .1, "dark"); [slab(s * .27 - .04, s * .27 + .04, y - .04, y + .04, 0, .06, "rubber") for s in (-1, 1) for y in (-.08, -.52)]
    M = mv(0, 0, cz) @ Matrix.Rotation(pi / 2, 4, "X"); sq = [(-w, -.4), (w, -.4), (w, .46), (-w, .46)]; N = 32; C = [(.225 * math.cos(2 * pi * k / N), .225 * math.sin(2 * pi * k / N)) for k in range(N)]                    # 앞판: 둥근 구멍
    def edge(p): a = max(abs(p[0]) / w, p[1] / .44 if p[1] > 0 else -p[1] / .37); return (p[0] / a, p[1] / a)
    O = [edge(p) for p in C]; loft([(d - .03, O), (d, O), (d, C), (d - .06, C), (d - .06, [(x * .93, y * .93) for x, y in C]), (d - .1, [(x * .93, y * .93) for x, y in C])], "paint2", (0, 0), M); loft([(d - .001, ngon(.255, N)), (d + .025, ngon(.25, N)), (d + .025, ngon(.215, N)), (d - .04, ngon(.205, N))], "dark", (0, 0), M)
    f = front(-d, 0); f.rect(-.31, .31, .79, .9, .03, "dark", .02, .01); f.lamp(-.06, .2, .83, .865, .03, "EmitCoil", .004); cyl((-.22, -d - .03, .845), (-.22, -d - .06, .845), .032, 16, .005, m="chrome"); f.rect(-.3, -.1, .09, .16, .015, "paint", .015, .005); P()
    loft([(d - .06, ngon(.205, 24)), (.1, ngon(.2, 24)), ], "steel", (0, 1), M); sk.OBJ[-1].data.flip_normals()
    for k in range(3): slab(-.02, .02, -.5, -.12, -.2, -.16, "chrome", .008); xf(len(sk.OBJ) - 1, mv(0, 0, cz) @ Matrix.Rotation(2 * pi * k / 3, 4, "Y"))
    for a, r, m, s in ((200, .1, "blue", 1), (255, .12, "blanket", 2), (310, .11, "white", 3), (20, .13, "red", 4), (120, .13, "sand", 5)): t = math.radians(a); soft((r * math.cos(t), -.33 + .04 * (s % 3), cz + r * math.sin(t)), (.17, .28, .12), m, 2.4, 6, Matrix.Rotation(-t, 4, "Y"), s, .16)
    P("Drum", (0, -.3, cz)); L2 = d + .025; loft([(L2, ngon(.235, N)), (L2 + .035, ngon(.225, N)), (L2 + .035, ngon(.17, N)), (L2, ngon(.165, N))], "chrome", (0, 0), M); loft([(L2 - .02, ngon(.12, 24)), (L2 + .005, ngon(.168, 24)), (L2 + .02, ngon(.168, 24)), (L2 + .035, ngon(.12, 24))], "Glass", (1, 1), M); slab(-.27, -.2, -L2 - .03, -L2, cz - .05, cz + .05, "gun"); slab(.19, .245, -L2 - .055, -L2 - .02, cz - .06, cz + .06, "dark", .008); P("Door", (-.25, -L2 - .005, cz))
    mo("Work", "Drum", 4.0, "linear", rot=[(0, (0, 0, 0)), (.2, (0, 12, 0)), (.5, (0, 90, 0)), (3.2, (0, 1260, 0)), (3.6, (0, 1390, 0)), (3.85, (0, 1436, 0)), (4.0, (0, 1440, 0))]); mo("Work", None, 4.0, pos=[(0, (0, 0, 0))] + [(.5 + .15 * k, (.003 * (-1) ** k, 0, 0)) for k in range(18)] + [(4.0, (0, 0, 0))]); mo("Open", "Door", 1.3, rot=[(0, (0, 0, 0)), (.15, (0, 0, 0)), (1.0, (0, 0, -125)), (1.15, (0, 0, -118)), (1.3, (0, 0, -120))]); ev("Open", (.1, "thud"), (1.0, "thud")); pt("Use", (0, -1.2, 0))

# ==================== 함께 쓰는 방 ====================
def height(x, y): return .16 * math.exp(-((x + .3) ** 2 + (y - .08) ** 2) * 9) + .22 * math.exp(-((x - .32) ** 2 + (y + .06) ** 2) * 14) + .03 * math.sin(x * 9 + 1) * math.cos(y * 11) + .02 * math.sin(x * 23) * math.sin(y * 19) + .035
@item("living_office")
def Map_Table():
    """지도 탁자: 팔각 테 안에서 빛으로 된 지형이 떠오르고 훑는 줄이 지나간다. 2.0×1.4, 높이 .9."""
    loft([(0, octa(.62, .18, .4)), (.08, octa(.62, .18, .4)), (.16, octa(.46, .14, .27)), (.62, octa(.5, .14, .3)), (.76, octa(.98, .3, .68)), (.9, octa(1.0, .3, .7)), (.92, octa(.97, .29, .67)), (.92, octa(.8, .22, .5)), (.87, octa(.78, .22, .48))], "dark"); K = [(.76, octa(.98, .3, .68)), (.9, octa(1.0, .3, .7))]; skin((.16, octa(.46, .14, .27)), (.62, octa(.5, .14, .3)), .035, "paint", .03, None, 0, .015); skin((.62, octa(.5, .14, .3)), (.76, octa(.98, .3, .68)), .03, "paint2", .03, None, 0, .012, bolts=False); skin(*K, .025, "paint", .012, None, 0, .01, bolts=False); top(.87).pan(octa(.78, .22, .48), .004, "rubber", 0)
    for k in range(4): a = math.radians(90 * k); d = Vector((round(math.cos(a)), round(math.sin(a)), 0)); f = F(d * (.9 if k % 2 == 0 else .6) + Z * .92, Z.cross(d), -d); f.rect(-.16, .16, -.06, .06, .012, "gun", .02, .004); [f.rect(-.13 + .05 * i, -.095 + .05 * i, -.03, .03, .008, ("EmitCoil", "white", "white", "EmitAmber", "white")[i], 0, 0, .012) for i in range(5)]
    [cyl((x, y, .87), (x, y, .89), .03, 10, m="EmitCoil") for x in (-.68, .68) for y in (-.38, .38)]; lathe([(.03, .92), (.037, .93), (.038, 1.01), (.034, 1.01), (.03, .94)], "orange", 14, mv(.87, .33, 0)); P()
    bm = bmesh.new(); nx, ny = 34, 15                                                # 지형: 등고 느낌의 가는 빛줄기
    def rib(L, w=.0035):
        for (x0, y0), (x1, y1) in zip(L, L[1:]): p, q = (Vector((x, y, .9 + height(x, y))) for x, y in ((x0, y0), (x1, y1))); u = Z * w; v = [bm.verts.new(c) for c in (p - u, q - u, q + u, p + u)]; bm.faces.new(v); bm.faces.new([bm.verts.new(c.co) for c in v[::-1]])
    [rib([(-.7 + 1.4 * i / nx, -.42 + .84 * j / ny) for i in range(nx + 1)]) for j in range(ny + 1)]; [rib([(-.7 + 1.4 * i / 12, -.42 + .84 * j / 20) for j in range(21)], .002) for i in range(13)]; raw(bm, "EmitCoil")
    for x, y, m in ((.05, .2, "EmitAmber"), (-.5, -.2, "EmitGreen"), (.5, .22, "EmitRed")): z = .9 + height(x, y); beam((x, y, z), (x, y, z + .12), .004, .004, m, 0); lathe([(.001, z + .1), (.018, z + .135), (.001, z + .17)], m, 4, mv(x, y, 0))
    P("Holo", (0, 0, .885)); slab(-.003, .003, -.44, .44, .9, .905, "EmitWhite", 0); [slab(-.002, .002, s * .44 - .003, s * .44 + .003, .9, 1.16, "EmitWhite", 0) for s in (-1, 1)]; slab(-.002, .002, -.44, .44, 1.157, 1.16, "EmitWhite", 0); P("Scan", (0, 0, .885))
    mo("Idle", "Scan", 6.0, pos=[(0, (-.7, 0, 0)), (3.0, (.7, 0, 0)), (6.0, (-.7, 0, 0))]); mo("Idle", "Holo", 6.0, scale=[(0, (1, 1, 1)), (1.5, (1, 1, 1.03)), (3.1, (1, 1, .985)), (6.0, (1, 1, 1))]); mo("Start", "Holo", 1.8, scale=[(0, (.02, .02, .02)), (.3, (.02, 1, .02)), (.75, (1, 1, .02)), (1.5, (1, 1, 1.12)), (1.65, (1, 1, .97)), (1.8, (1, 1, 1))]); mo("Start", "Scan", 1.8, pos=[(0, (0, 0, 0)), (.3, (0, 0, 0)), (.75, (.7, 0, 0)), (1.8, (-.7, 0, 0))], scale=[(0, (1, .02, .02)), (.3, (1, 1, .02)), (.75, (1, 1, 1))]); ev("Start", (.05, "beep"), (.75, "beep")); pt("Use", (0, -1.2, 0))
@item("living_office")
def Wall_Screen():
    """벽 화면 2.2×1.2. 등 = y 0, 원점 = 가운데."""
    f = front(0, 0); f.pan(cham(-1.08, 1.08, -.58, .58, .1), .07, "dark", .02, 0, True); f.pan(cham(-1.0, 1.0, -.48, .5, .06), .004, "rubber", 0, .07); [f.pan(q, .03, "paint", .012, .07) for q in ([(-1.09, .3), (-1.02, .3), (-1.02, .46), (-.96, .52), (-.6, .52), (-.6, .59), (-1.0, .59), (-1.09, .5)], [(1.09, -.3), (1.02, -.3), (1.02, -.44), (.96, -.5), (.6, -.5), (.6, -.59), (1.0, -.59), (1.09, -.5)])]; h = .0745; E = "EmitCoil"
    c = (-.42, .02)
    for r in (.14, .25, .36): P_ = [(c[0] + r * math.cos(2 * pi * k / 28), c[1] + r * math.sin(2 * pi * k / 28)) for k in range(29)]; [f.strip(a, b, .006, .001, E, 0, h) for a, b in zip(P_, P_[1:])]
    f.strip((c[0] - .4, c[1]), (c[0] + .4, c[1]), .003, .001, E, 0, h); f.strip((c[0], c[1] - .4), (c[0], c[1] + .4), .003, .001, E, 0, h); [f.rect(c[0] + x - .012, c[0] + x + .012, c[1] + y - .012, c[1] + y + .012, .0015, m, 0, 0, h) for x, y, m in ((.1, .16, "EmitAmber"), (-.2, .08, "EmitAmber"), (.05, -.22, "EmitGreen"), (0, 0, "EmitWhite"))]
    R = random.Random(2); [f.rect(.2 + .075 * k, .245 + .075 * k, -.4, -.4 + R.uniform(.08, .3), .001, "EmitGreen" if k != 6 else "EmitRed", 0, 0, h) for k in range(10)]; L = [(.2 + .072 * k, .17 + .09 * math.sin(k * 1.1) + .04 * math.sin(k * 2.7)) for k in range(11)]; [f.strip(a, b, .008, .001, E, 0, h) for a, b in zip(L, L[1:])]; [f.rect(.2, .2 + w, z, z + .012, .001, "EmitWhite", 0, 0, h) for w, z in ((.42, .42), (.3, .385), (.36, .35))]; f.bolts([(s * .9, -.53) for s in (-1, 1)], .07, .018); f.lamp(-.05, .05, -.545, -.53, .07, "EmitGreen", .004); P()
@item("living_office")
def File_Cabinet():
    """서류함 네 칸: 둘째 서랍이 나온다. .5×.6×1.35. 등 = y 0."""
    slab(-.25, .25, -.56, 0, .05, 1.35, "dark"); slab(-.23, .23, -.5, 0, 0, .05, "rubber"); [slab(*sorted((s * .25, s * .265)), -.57, 0, .04, 1.36, "paint", .005) for s in (-1, 1)]; slab(-.265, .265, -.57, 0, 1.35, 1.375, "paint", .006); f = front(-.56, 0)
    def face(z): f.rect(-.235, .235, z, z + .3, .022, "paint2", .02, .008); f.grab(0, z + .2, .16, .02, r=.009); f.rect(-.07, .07, z + .07, z + .12, .006, "white", .005, 0, .022)
    [face(z) for z in (.07, .39, 1.03)]; front(-.561, 0).rect(-.235, .235, .71, 1.01, .002, "rubber", 0, 0); cyl((.2, -.58, 1.3), (.2, -.592, 1.3), .012, 10, m="chrome"); n0 = len(sk.OBJ); slab(-.12, .12, -.1, .08, 0, .05, "sand", .004); slab(-.11, .12, -.09, .09, .05, .075, "white", .003); xf(n0, mv(-.05, -.28, 1.375) @ rz(12)); P()
    face(.71); slab(-.22, .22, -.56, -.05, .73, .74, "steel", .002); [slab(s * .22 - .005, s * .22 + .005, -.56, -.05, .74, .9, "steel", .002) for s in (-1, 1)]; [slab(-.2, .2, y, y + .012, .74, .955 + .012 * (k % 3), ("sand", "white", "blue", "sand", "red")[k % 5], .002) for k, y in enumerate(np.linspace(-.5, -.1, 13))]; P("Drawer", (0, -.56, .86)); mo("Open", "Drawer", 1.1, pos=[(0, (0, 0, 0)), (.12, (0, .003, 0)), (.8, (0, -.43, 0)), (.95, (0, -.41, 0)), (1.1, (0, -.415, 0))]); ev("Open", (.05, "thud"), (.8, "thud")); pt("Use", (0, -1.2, 0))
@item("living_office")
def Blackboard():
    """바퀴 달린 칠판 1.7×1.0, 높이 1.95. 분필 그림(언덕, 화살표, 표). 앞 = -Y."""
    for s in (-1, 1): beam((s * .9, 0, .1), (s * .9, 0, 1.9), .05, .05, "dark"); beam((s * .9, -.3, .1), (s * .9, .3, .1), .06, .06, "dark"); [cyl((s * .9 - .015, y, .035), (s * .9 + .015, y, .035), .035, 10, m="rubber") for y in (-.27, .27)]; cyl((s * .84, 0, 1.4), (s * .95, 0, 1.4), .035, 10, m="orange")
    beam((-.9, 0, .3), (.9, 0, .3), .04, .05, "gun"); slab(-.86, .86, -.025, .025, .88, 1.92, "wood", .008); f = front(-.0255, 1.4); f.rect(-.81, .81, -.47, .47, .003, "chalk", 0, 0); slab(-.7, .7, -.09, -.02, .855, .875, "wood", .004); [slab(x, x + .07, -.07, -.055, .875, .888, m, .003) for x, m in ((-.5, "white"), (-.38, "hazard"), (-.25, "white"))]; slab(.3, .45, -.085, -.035, .875, .91, "fabric", .008); h = .0032
    def ln(P_, m="white", w=.009): [f.strip(a, b, w, .0008, m, 0, h) for a, b in zip(P_, P_[1:])]
    ln([(-.72, -.2), (-.55, -.02), (-.45, -.1), (-.28, .22), (-.12, -.05), (0, -.2)]); ln([(-.72, -.2), (.02, -.2)]); ln([(-.62, .32), (-.4, .34), (-.31, .27)], "hazard"); ln([(-.36, .32), (-.31, .27), (-.38, .25)], "hazard"); ln([(-.33, -.12), (-.23, -.12), (-.23, -.02), (-.33, -.02), (-.33, -.12)], "hazard"); ln([(-.33, -.02), (-.28, .05), (-.23, -.02)], "hazard")
    [ln([(.18, z), (.7, z)], "white", .005) for z in (.34, .2, .06, -.08)]; [ln([(x, .34), (x, -.08)], "white", .005) for x in (.18, .36, .53, .7)]; R = random.Random(9); [ln([(x + .03 + .02 * k, z - .07 + R.uniform(-.02, .02)) for k in range(6)], "white", .006) for x in (.18, .36, .53) for z in (.34, .2, .06)]; ln([(.2 + .02 * k, -.28 + .05 * math.sin(k * .7)) for k in range(24)], "hazard", .007); P()
@item("living_office")
def Exercise():
    """운동 기구: 봉을 당기면 줄이 추 더미를 들어 올린다. 1.5×1.0×2.2, 앞 = -Y."""
    slab(-.32, .32, -.05, .32, 0, .06, "dark"); beam((0, -1.1, .04), (0, .1, .04), .12, .08, "dark"); slab(-.35, .35, -1.15, -1.03, 0, .06, "dark"); [beam((s * .24, .2, .05), (s * .24, .2, 2.1), .08, .08, "dark", .012) for s in (-1, 1)]; [cyl((s * .1, .2, .06), (s * .1, .2, 2.05), .012, 8, m="chrome") for s in (-1, 1)]; slab(-.3, .3, .14, .26, 2.05, 2.15, "paint", .02); poly([(-.05, 2.06), (.05, 2.06), (.05, 2.16), (-.05, 2.16)], -.62, .2, .012, m="paint"); beam((0, .1, 1.72), (0, -.4, 2.06), .05, .06, "gun")
    [(cyl((-.02, y, 2.0), (.02, y, 2.0), .07, 18, .006, m="orange"), [slab(s * .035 - .006, s * .035 + .006, y - .035, y + .035, 1.96, 2.1, "gun", .003) for s in (-1, 1)]) for y in (-.55, .13)]; cyl((0, -.55, 2.07), (0, .13, 2.07), .006, 6, m="steel"); [slab(-.19, .19, .13, .27, .1 + .056 * k, .15 + .056 * k, "gun", .006) for k in range(5)]
    beam((0, -.72, .06), (0, -.72, .44), .08, .08, "dark"); slab(-.2, .2, -.95, -.5, .42, .45, "gun"); soft((0, -.72, .485), (.42, .46, .09), "fabric", 5, 6); beam((0, -.52, .2), (0, -.36, .66), .05, .05, "dark"); [cyl((s * .03, -.36, .66), (s * .25, -.36, .66), .055, 14, .015, m="fabric") for s in (-1, 1)]; [F((s * .28, .2, 0), Y * s, Z).rect(-.035, .035, .5, 1.7, .014, "paint", .01, .006) for s in (-1, 1)]; P()
    [slab(-.19, .19, .13, .27, .385 + .056 * k, .435 + .056 * k, "steel" if k % 2 else "gun", .006) for k in range(6)]; cyl((0, .13, .7), (0, .13, .78), .015, 8, m="steel"); slab(-.06, .06, .1, .128, .56, .585, "orange", .004); P("Stack", (0, .2, .385))
    Bz = 1.72; pts = [(-.52, -.55, Bz - .14), (-.42, -.55, Bz - .02), (0, -.55, Bz), (.42, -.55, Bz - .02), (.52, -.55, Bz - .14)]; wire(pts, .015, "chrome", 8); [wire([Vector(a).lerp(Vector(b), t) for t in (.0, 1)], .022, "rubber", 8) for a, b in ((pts[0], pts[1]), (pts[4], pts[3]))]; ring((0, -.55, Bz + .03), Y, .022, .006, 12, "steel"); P("Bar", (0, -.55, Bz))
    cyl((0, -.55, Bz + .05), (0, -.55, 2.0), .006, 6, m="steel"); P("RopeF", (0, -.55, 2.0)); cyl((0, .13, .78), (0, .13, 2.0), .006, 6, m="steel"); P("RopeB", (0, .13, 2.0)); K = [(0, 0), (.25, 0), (1.3, .62), (1.6, .6), (3.0, 0), (3.2, .015), (3.4, 0), (3.6, 0)]
    mo("Work", "Bar", 3.6, pos=[(t, (0, 0, -v)) for t, v in K]); mo("Work", "Stack", 3.6, pos=[(t, (0, 0, v)) for t, v in K]); mo("Work", "RopeF", 3.6, scale=[(t, (1, 1, 1 + v / .23)) for t, v in K]); mo("Work", "RopeB", 3.6, scale=[(t, (1, 1, 1 - v / 1.22)) for t, v in K]); ev("Work", (3.0, "thud")); pt("Use", (0, -1.4, 0))
@item("living_office")
def Notice_Board():
    """게시판 1.3×.9: 쪽지, 사진, 지도, 끈. 등 = y 0, 원점 = 가운데."""
    f = front(0, 0); f.pan(cham(-.65, .65, -.45, .45, .03), .03, "gun", .01, 0, True); f.rect(-.61, .61, -.41, .41, .003, "sand", 0, 0, .03); R = random.Random(6)
    for x, y, w, h, m, a in ((-.42, .2, .2, .27, "white", 4), (-.18, .24, .16, .12, "blue", -5), (-.2, .06, .15, .19, "white", 3), (.12, .16, .34, .26, "leaf", -2), (.45, .2, .17, .22, "white", 6), (-.44, -.18, .16, .13, "red", -7), (-.2, -.21, .2, .25, "white", -3), (.06, -.2, .15, .11, "blue", 5), (.27, -.17, .13, .17, "hazard", -6), (.47, -.18, .16, .22, "white", 2)):
        q = [Vector((sx * w / 2, sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); tr = lambda p: (x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c); f.pan([tr(p) for p in q], .003, m, 0, .034); cyl(f.at(*tr((0, h * .42)), .037), f.at(*tr((0, h * .42)), .048), .009, 8, m="red")
        if m == "white": [f.strip(tr((-w * .38, h * (.25 - .13 * k))), tr((w * R.uniform(.05, .38), h * (.25 - .13 * k))), .006, .0008, "rubber", 0, .037) for k in range(5)]
        elif m in ("blue", "red"): f.pan([tr((p[0] * .86, p[1] * .82)) for p in q], .0008, "copper" if m == "red" else "sand", 0, .037); f.pan([tr(p) for p in ((-w * .3, -h * .38), (w * .3, -h * .38), (w * .12, h * .15), (0, h * .28), (-w * .12, h * .15))], .0008, "fabric", 0, .0378)
        elif m == "leaf": [f.strip(tr((-w * .4, h * (.3 - .2 * k))), tr((w * .4, h * (.36 - .22 * k + .1 * (k % 2)))), .005, .0008, "sand", 0, .037) for k in range(4)]
    wire([f.at(-.18, .29, .05), f.at(.0, .23, .053), f.at(.12, .27, .05), f.at(.45, .29, .05)], .003, "red", 5); P()
@item("living_office")
def Plant():
    """탄약통을 잘라 만든 화분의 잎 큰 풀. 높이 1.1."""
    loft([(0, octa(.15, .04)), (.03, octa(.17, .04)), (.3, octa(.19, .05)), (.33, octa(.2, .05)), (.33, octa(.175, .045)), (.28, octa(.17, .045))], "paint"); front(-.186, 0).rect(-.09, .09, .1, .2, .012, "hazard", .02, .003); top(.281).pan(octa(.17, .045), .008, "soil", 0); R = random.Random(12)
    for k in range(15):                                                              # 잎: 가운데가 접힌 긴 잎
        a = k * 2.4; L = R.uniform(.45, .8); up = R.uniform(.55, 1.0) * (1.15 if k < 5 else .75); d = Vector((math.cos(a), math.sin(a), 0)); s = Z.cross(d); bm = bmesh.new(); V = []; n = 7
        for i in range(n + 1): t = i / n; c = Z * .29 + d * (.02 + L * .62 * t ** 1.3) + Z * (up * L * 1.35 * (t - .55 * t ** 2.6)); w = .065 * math.sin(pi * min(1, t * .93 + .07)) ** .8 * (1 if t < 1 else 0) + .003; V.append([bm.verts.new(c + s * w + Z * w * .4), bm.verts.new(c), bm.verts.new(c - s * w + Z * w * .4)])
        [bm.faces.new((p[j], p[j + 1], q[j + 1], q[j])) for p, q in zip(V, V[1:]) for j in (0, 1)]; bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.004); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "leaf")
    P()
@item("living_office")
def Guitar():
    """받침에 세운 기타. 개척단원이 우주선 판자로 만든 것. 높이 1.05."""
    n0 = len(sk.OBJ); H = [(0, .155), (.03, .185), (.11, .195), (.19, .165), (.25, .125), (.31, .125), (.37, .145), (.43, .135), (.47, .09), (.485, .035)]; O = [(w, z) for z, w in H] + [(-w, z) for z, w in H[::-1]]; poly(O, -.045, .045, .012, m="wood"); f = front(-.045, 0); q = inset(ccw(O), .012); f.pan(q, .003, "sand", 0); cyl((0, -.048, .3), (0, -.0495, .3), .05, 20, m="copper"); cyl((0, -.0495, .3), (0, -.051, .3), .042, 20, m="rubber"); slab(-.06, .06, -.062, -.047, .125, .15, "dark", .004)
    poly([(-.026, .44), (.026, .44), (.021, .86), (-.021, .86)], -.066, -.035, .005, m="dark"); [slab(-.024, .024, -.0685, -.065, z, z + .003, "steel", 0) for z in (.47, .505, .543, .585, .63, .68, .735, .795)]; poly([(-.022, .855), (.022, .855), (.036, .9), (.03, 1.0), (-.03, 1.0), (-.036, .9)], -.058, -.036, .005, m="paint"); [(cyl((s * .03, -.047, z), (s * .055, -.047, z), .004, 6, m="steel"), slab(*sorted((s * .052, s * .066)), -.052, -.042, z - .009, z + .009, "white", .002)) for s in (-1, 1) for z in (.905, .935, .965)]; [cyl((-.0125 + .005 * k, -.0645, .138), (-.0125 + .005 * k, -.0705, .87), .0009, 3, m="steel") for k in range(6)]
    xf(n0, mv(0, 0, .1) @ Matrix.Rotation(math.radians(-12), 4, "X")); [wire([(s * .02, .26, .5), (s * .14, -.12, .02)], .009, "steel", 6) for s in (-1, 1)]; wire([(0, .26, .5), (0, .36, .02)], .009, "steel", 6); wire([(-.115, -.04, .1), (-.12, -.12, .09), (-.12, -.135, .13)], .009, "rubber", 6); wire([(.115, -.04, .1), (.12, -.12, .09), (.12, -.135, .13)], .009, "rubber", 6); beam((-.12, -.03, .1), (.12, -.03, .1), .014, .014, "steel"); beam((-.05, .2, .5), (.05, .2, .5), .03, .03, "rubber"); P()
@item("living_office")
def Radio():
    """손때 묻은 휴대 무전기 겸 음악 틀개. .34×.12×.2."""
    slab(-.17, .17, -.06, .06, .008, .19, "paint", .018); f = front(-.06, 0); [(f.pan([(x + .055 * math.cos(2 * pi * k / 14), .085 + .055 * math.sin(2 * pi * k / 14)) for k in range(14)], .008, "dark", .003), [f.rect(x - .042, x + .042, .055 + .015 * j, .061 + .015 * j, .003, "gun", 0, 0, .008) for j in range(5)]) for x in (-.105, .105)]; f.rect(-.04, .04, .05, .12, .006, "gun", .006, .002); f.lamp(-.12, .06, .155, .172, 0, "EmitAmber", .003); [cyl((x, -.06, .163), (x, -.073, .163), .011, 10, m="chrome") for x in (.09, .125)]; cyl((.13, .03, .18), (.21, .03, .46), .0025, 5, m="chrome"); wire([(-.15, 0, .18), (-.15, 0, .235), (.1, 0, .235), (.1, 0, .18)], .008, "rubber", 6); [slab(s * .12 - .02, s * .12 + .02, -.05, .05, 0, .01, "rubber", 0) for s in (-1, 1)]; P()
@item("living_office")
def Keepsakes():
    """책 더미, 가족 사진틀, 공. 선반이나 책상 위에 둔다. 폭 .55."""
    z = 0
    for k, (w, d, h, m, a) in enumerate(((.24, .17, .035, "blue", 3), (.22, .16, .028, "red", -6), (.2, .14, .04, "sand", 8), (.17, .12, .022, "leaf", -12))): n0 = len(sk.OBJ); slab(-w / 2, w / 2, -d / 2, d / 2, 0, .004, m, 0); slab(-w / 2, w / 2, -d / 2, d / 2, h - .004, h, m, 0); slab(-w / 2, -w / 2 + .006, -d / 2, d / 2, 0, h, m, 0); slab(-w / 2 + .004, w / 2 - .006, -d / 2 + .005, d / 2 - .005, .004, h - .004, "white", 0); xf(n0, mv(-.14, 0, z) @ rz(a)); z += h
    n0 = len(sk.OBJ); f = front(0, 0); f.pan(cham(-.075, .075, 0, .19, .008), .015, "wood", .004, 0, True); f.rect(-.058, .058, .02, .17, .001, "white", 0, 0, .015); f.rect(-.05, .05, .03, .16, .001, "blue", 0, 0, .016); [(f.pan([(x - w, .03), (x + w, .03), (x + w * .8, .03 + h * .6), (x - w * .8, .03 + h * .6)], .001, m, 0, .017), cyl(f.at(x, .03 + h * .78, .017), f.at(x, .03 + h * .78, .0185), w * .62, 10, m="sand")) for x, w, h, m in ((-.022, .018, .1, "fabric"), (.02, .016, .085, "red"), (.002, .011, .05, "orange"))]; xf(n0, mv(.08, .02, 0) @ rz(-14) @ Matrix.Rotation(math.radians(-12), 4, "X")); beam((.08, .1, 0), (.083, .055, .12), .02, .006, "dark", 0)
    ball((.23, -.03, .05), .05, m="orange"); ring((.23, -.03, .05), (.3, .2, 1), .0495, .002, 20, "rubber"); ring((.23, -.03, .05), (1, .2, -.2), .0495, .002, 20, "rubber"); P()
FILM.update(living_wash=[("Washer", "Open", 2, "front"), ("Washer", "Work", 3, "front"), ("Toilet", "Open", 3, "front"), ("Shower", "Open", 2, "front")], living_office=[("Exercise", "Work", 4, "front"), ("Map_Table", "Start", 4, "front")])

# ==================== 이어 붙인 장면 ====================
def scene():
    """구워 둔 blend에서 조각을 가져와 실제 격자에 놓고 그린다: scene_out.jpg(바깥), scene_in.jpg(안쪽 방)."""
    bpy.ops.wm.read_factory_settings(use_empty=True); src = {}; base = os.path.join(ROOT, "../gear/outpost_kit/outpost_kit.blend"); lib = bpy.data.collections.new("lib")
    for p in [base] + [f"{ROOT}/{k}/{k}.blend" for k in KIT]:
        if not os.path.exists(p): print("G 없음", p); continue
        have = set(bpy.data.objects)
        with bpy.data.libraries.load(p) as (a, b): b.objects = [n for n in a.objects if not n.startswith("P_")]
        for o in b.objects:
            if o and o.type == "MESH": src[o.name] = o
    new = []
    def put(n, x=0, y=0, z=0, r=0):
        o = src[n]; q = o.copy(); bpy.context.scene.collection.objects.link(q); q.parent = None; q.matrix_basis = mv(x, y, z) @ rz(r); new.append(q)
        for c in o.children:
            if c.type == "MESH": kid(c, q)
    def kid(c, q):
        k = c.copy(); bpy.context.scene.collection.objects.link(k); k.parent = q; k.matrix_parent_inverse.identity(); k.matrix_basis = c.matrix_basis; new.append(k); [kid(d, k) for d in c.children if d.type == "MESH"]
    def man(x, y, z=0): cyl((x, y, z), (x, y, z + .85), .16, 10, r2=.2, m="man"); cyl((x, y, z + .85), (x, y, z + 1.5), .22, 10, .05, r2=.27, m="man"); ball((x, y, z + 1.66), .14, m="man"); new.extend(sk.OBJ[-3:])
    def shoot(name, cam, look, lens=32, floor=None, sun=2.6, sky=.55):
        s = bpy.context.scene; O = bpy.data.objects; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 160; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"
        w = bpy.data.worlds.get("w") or bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.32, .36, .42, 1); w.node_tree.nodes["Background"].inputs[1].default_value = sky; l = O.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = sun; l.data.angle = .02; l.data.color = (1, .92, .8); l.rotation_euler = (math.radians(48), 0, math.radians(38)); s.collection.objects.link(l)
        c = O.new("cam", bpy.data.cameras.new("cam")); s.collection.objects.link(c); s.camera = c; c.location = cam; c.rotation_euler = (Vector(look) - Vector(cam)).to_track_quat("-Z", "Y").to_euler(); c.data.lens = lens; s.render.resolution_x, s.render.resolution_y = 2000, 1125; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 90; s.render.filepath = f"{ROOT}/{name}.jpg"; bpy.ops.render.render(write_still=True); O.remove(l); O.remove(c)
    m = bpy.data.materials.new("man"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.6, .6, .58, 1); g = bpy.data.materials.new("ground"); g.use_nodes = True; g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.11, .095, .078, 1); g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .95
    OUTSIDE(put, man); new.append(slab(-60, 60, -60, 60, -.4, 0, "ground", 0)); shoot("scene_out", (-10.5, -23, 9.5), (6.0, -4.2, .8), 27)
    for q in new: bpy.data.objects.remove(q)
    new.clear(); INSIDE(put, man); [setattr(q, "rotation_euler", (0, 0, math.radians(95))) for q in new if q.name.startswith("Shower_Door")]; new.append(slab(-60, 60, -60, 60, -.4, 0, "ground", 0)); shoot("scene_in", (13.5, -9.5, 8.6), (3.9, 2.4, .5), 30, sun=1.6, sky=.8)
def OUTSIDE(put, man):
    """성벽과 문, 기밀 통로, 2층 통로, 관, 울타리와 차단기."""
    put("Wall_Corner", 0, 4, 0, -90); put("Wall_4m", 4, 4); put("Gate", 8, 4); put("Gate_L", 6.75, 4); put("Gate_R", 9.25, 4); put("Wall_4m", 12, 4); put("Door_Side", 16, 4); put("Wall_4m", 0, 8, 0, -90); put("Tunnel_Joint", 8, 2, 0, 90); put("Tunnel_Elbow", 8, -2); put("Tunnel_4m", 4, -2)
    put("Catwalk_Stairs", 12, -2); put("Catwalk_4m", 16, -2, 3); put("Catwalk_Corner", 20, -2, 3); put("Catwalk_4m", 20, 2, 3, 90); put("Catwalk_End", 20, 6, 3, 90); put("Catwalk_Ladder", 20, 6, 0, 90); [put("Catwalk_Leg", x, y, 0, r) for x, y, r in ((14.4, -2, 0), (18, -2, 0), (20, 0, 90), (20, 4, 90))]
    put("Pipe_Ground", -4, -6, 0, 180); put("Pipe_Big_4m", 0, -6); put("Pipe_Valve", 3, -6); put("Pipe_Big_Tee", 6, -6, 0, 180); put("Pipe_Ground", 6, -10, 0, -90); put("Pipe_Big_4m", 10, -6); put("Pipe_Big_Elbow", 14, -6, 0, 90); put("Pipe_Ground", 14, -10, 0, -90); [put("Pipe_Support", x, -6) for x in (-1.2, 1.2, 8.8, 11.2)]
    put("Pipe_Thin_Ground", 0, -4.7, 0, 180); [put("Pipe_Thin_4m", x, -4.7) for x in (4, 8, 12)]; put("Pipe_Thin_Box", 16, -4.7, 0, 180); put("Pipe_Thin_Ground", 20, -4.7); put("Pipe_Thin_Ground", 16, -8.7, 0, -90)
    [put("Fence_4m", x, -11) for x in (6, 10, 14, 18)]; put("Fence_Post", 20, -11); put("Boom", 1.4, -11); [put("Bollard", x, -10.0) for x in (0, 1.4, 2.8)]; put("Barrier_4m", -4, -11.2); put("Barrier_4m", -8, -11.2); put("Sandbag_4m", -4, -8.8); [put("Road_Light", x, y) for x in (-.9, 3.9) for y in (-13.2, -15.2)]; put("Road_Post", -1.2, -12.4); put("Light_Work", 11, -8.6, 0, -30); [put("Light_Path", x, -3.9) for x in (-1.5, 1.2)]; man(1.6, -12.8); man(17, -2.2, 3.25); man(9.6, -8.6)
def INSIDE(put, man):
    """4m 칸 3×2짜리 방. 앞쪽(-Y)과 오른쪽(+X) 벽, 지붕은 뗐다."""
    z = .25; [put("Floor_4m", x, y) for x in (0, 4, 8) for y in (0, 4)]; put("Wall_Corner", -2, 6, z, 180); put("Wall_Corner", 10, 6, z, 90); put("Wall_4m", 2, 6, z, 180); put("Door_Side", 6, 6, z, 180); put("Wall_4m", -2, 2, z, -90); put("Wall_Half", -2, -1, z, -90)
    b = 5.62; [put(n, x, b, z) for n, x in (("Bunk", -.15), ("Locker", 1.35), ("Locker", 1.99), ("Sink", 2.75), ("Washer", 3.5), ("Toilet", 7.6), ("Shower", 8.65))]; put("Footlocker", -.6, 4.25, z); put("Keepsakes", 3.45, 5.3, z + .95); put("Notice_Board", 4.6, 5.7, z + 1.65); [put(n, -1.62, y, z, 90) for n, y in (("Kitchen", 2.4), ("Fridge", .75), ("Drink_Machine", -.02))]; put("Wall_Screen", -1.7, -1.1, z + 1.8, 90); put("Pot", -1.28, 3.21, z + .925)
    put("Mess_Table", 1.7, 1.7, z); [put("Mess_Bench", 1.7, 1.7 + s * .72, z) for s in (-1, 1)]; [put("Food_Tray", x, 1.5, z + .76) for x in (1.0, 1.9)]; [put("Cup", x, y, z + .76, 40) for x, y in ((1.33, 1.6), (2.25, 1.62), (1.5, 1.95))]; put("Radio", 2.4, 1.9, z + .76, 200); put("Mess_Stool", 3.4, 1.7, z)
    put("Map_Table", 6.3, 2.4, z); put("Blackboard", 9.2, 2.2, z, -60); put("Exercise", 8.7, .3, z, 20); put("Desk", 5.0, -.4, z); put("Chair", 5.0, -1.35, z, 160); put("File_Cabinet", 6.1, -.4, z); put("Guitar", 6.8, -.7, z); put("Plant", 3.95, -.65, z); put("SleepingBag", 1.6, -1.1, z); put("Light_Wall", 4.6, 5.72, z + 2.45); man(6.1, 3.7, z); man(.2, -.6, z)

if __name__ == "__main__":
    if SCENE: scene()
    else: [run(k) for k in KIT if not ONLY or k in ONLY]
    if "scene" in ONLY: scene()
