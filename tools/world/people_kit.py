"""people_build.py가 쓰는 도구: 거리 함수로 살·천을 빚기, 몸에 붙는 띠와 관, 서리·모래 덮기, 자세 잡은 장갑, 모래와 바위, 확인 그림.
wear_build.py(입는 장비)와 hands_build.py(1인칭 팔)의 조각 함수를 그대로 빌려 쓴다. 그 파일들은 고치지 않는다."""
import sys, os, types; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from gear_kit import *
import gear_kit as gk, motion_kit as mk, creature_kit as ck
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree
V = Vector; pi = math.pi; sin, cos = math.sin, math.cos; rad = math.radians; TMP = os.environ.get("TEMP", ".")
def _load(fn, stop):
    """다른 만들기 스크립트에서 조각 함수만 불러온다(실행 부분 앞까지)."""
    src = open(f"{HERE}/{fn}", encoding="utf-8").read(); ns = {"__file__": f"{HERE}/{fn}", "__name__": fn}; a = sys.argv; sys.argv = ["x", "--", f"{TMP}/people_tmp", "0"]
    exec(compile(src[:src.index(stop)], fn, "exec"), ns); sys.argv = a; return ns
WN = _load("wear_build.py", "# ====================================================== 굽기"); W = types.SimpleNamespace(**WN); HN = _load("hands_build.py", "start(); o = palm()"); H = types.SimpleNamespace(**HN)
from types import SimpleNamespace as NS
loft, lx, lz, lathe, hollow, tub, egg, skin, fr, sd, sym, bx, grp, both, T, corr, bo, buckle, led = (WN[k] for k in "loft lx lz lathe hollow tub egg skin fr sd sym bx grp both T corr bo buckle led".split())
sk._add.__defaults__ = (.012, 1); box.__defaults__ = (.012, (0, 0, 0), 1, None)
sk.PAL.update(sand=((150, 115, 80), .95, 0, 0, .25), rock=((130, 96, 70), .92, 0, 0, .6), cloth=((96, 92, 78), .96, 0, 0, .4), lining=((116, 66, 36), .95, 0, 0, .4), wool=((84, 60, 52), .97, 0, 0, .4), linen=((150, 146, 132), .96, 0, 0, .4), denim=((58, 68, 78), .95, 0, 0, .4), wood=((104, 78, 54), .8, 0, .2, .4), ash=((44, 40, 36), .95, 0, 0, .5),
              suitc=((94, 106, 108), .82, 0, 0, .25), suitd=((44, 52, 56), .84, 0, 0, .25), skinA=((150, 122, 108), .56, 0, 0, .1), skinB=((112, 82, 66), .56, 0, 0, .1), skinC=((82, 58, 46), .56, 0, 0, .1), skinD=((158, 134, 120), .56, 0, 0, .1), lash=((34, 26, 22), .8, 0, 0, 0), tape=((168, 166, 156), .8, 0, 0, .2), petal=((158, 116, 62), .85, 0, 0, .1), leaf=((66, 84, 46), .8, 0, 0, .15), hole=((9, 9, 9), .95, 0, 0, 0), char=((30, 28, 26), .92, 0, .2, .4))
PAL0 = dict(sk.PAL)
def cols(x, y, z): return Matrix((x, y, z)).transposed()
def fm(p, x, z):
    """틀: 원점 p, X = x 쪽, Z = z에 가까운 쪽."""
    x = V(x).normalized(); z = V(z); z = (z - x * z.dot(x)).normalized(); return Matrix.Translation(V(p)) @ cols(x, z.cross(x), z).to_4x4()

# ---------- 덮개: 서리, 모래 먼지, 그을음 ----------
ENV = {}; COAT, FOLD = {}, {}                                                                    # 재질: (종류, 세기), 재질: (주름 크기, 깊이)
_ps = sk.paint_shader
def _shader(m):
    use, tx = _ps(m); nt = m.node_tree; K = nt.links.new; kind, amt = COAT.get(m.name, COAT.get("*", (None, 0))); em = next(n for n in nt.nodes if n.type == "EMISSION"); bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); bp = next(n for n in nt.nodes if n.type == "BUMP"); geo = next(n for n in nt.nodes if n.type == "NEW_GEOMETRY"); ao = next(n for n in nt.nodes if n.type == "AMBIENT_OCCLUSION"); u = 1 if bpy.context.scene["gear_scale"] < 1 else 10
    def f(op, a, b=0.):
        x = nt.nodes.new("ShaderNodeMath"); x.operation = op
        for i, v in enumerate((a, b)): K(v, x.inputs[i]) if hasattr(v, "node") else setattr(x.inputs[i], "default_value", v)
        return x.outputs[0]
    def noise(sc, det, dist=0., st=None):
        x = nt.nodes.new("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = sc * u; x.inputs["Detail"].default_value = det; x.inputs["Distortion"].default_value = dist; x.inputs["Roughness"].default_value = .65
        if st: mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = st; K(geo.outputs["Position"], mp.inputs[0]); K(mp.outputs[0], x.inputs["Vector"])
        else: K(geo.outputs["Position"], x.inputs["Vector"])
        return x.outputs[0]
    def step(v, a, b): x = nt.nodes.new("ShaderNodeMapRange"); x.interpolation_type = "SMOOTHSTEP"; K(v, x.inputs[0]); x.inputs[1].default_value = a; x.inputs[2].default_value = b; return x.outputs[0]
    if m.name in FOLD:                                                                  # 천 주름과 올
        s, d = FOLD[m.name]; r = f("ABSOLUTE", f("SUBTRACT", noise(s, 3, 1.6), .5)); b2 = nt.nodes.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = .75; b2.inputs["Distance"].default_value = d / u; K(f("ADD", f("MULTIPLY", r, 2.2), f("MULTIPLY", noise(14, 2, 0, (1, 1, .25)), .10)), b2.inputs["Height"]); K(bp.outputs[0], b2.inputs["Normal"]); K(b2.outputs[0], bs.inputs["Normal"])
    if not kind: return use, tx
    sp = nt.nodes.new("ShaderNodeSeparateXYZ"); K(geo.outputs["Normal"], sp.inputs[0]); nz = sp.outputs[2]; ps = nt.nodes.new("ShaderNodeSeparateXYZ"); K(geo.outputs["Position"], ps.inputs[0]); cav = f("SUBTRACT", 1., ao.outputs["AO"])
    if kind == "frost":
        a = f("ADD", f("MULTIPLY", noise(.55, 5, .8), 1.5), f("ADD", f("MULTIPLY", nz, .16), f("MULTIPLY", cav, .35))); q = f("ADD", f("MULTIPLY", step(a, .72, 1.12), .62), f("MULTIPLY", step(noise(9, 6, 2.), .50, .72), .42)); k = f("MULTIPLY", f("MULTIPLY", q, step(a, .45, .95)), amt); C, R = (192, 212, 222), .82
    elif kind == "soot": k = f("MULTIPLY", step(f("ADD", f("MULTIPLY", noise(.10, 6, 1.), 1.4), f("MULTIPLY", ps.outputs[0], .11 * u / 10)), .62, 1.05), amt); C, R = (24, 21, 19), .93
    else:                                                                              # dust: 위를 보는 면, 틈, 땅 가까이에 쌓인 모래
        low = step(f("MULTIPLY", ps.outputs[2], -u), -2.2, .0); a = f("ADD", f("ADD", f("MULTIPLY", nz, .55), f("MULTIPLY", low, .55)), f("ADD", f("MULTIPLY", noise(.7, 6, .6), .9), f("MULTIPLY", cav, .45))); k = f("MULTIPLY", f("ADD", f("MULTIPLY", step(a, .62, 1.15), .80), f("MULTIPLY", step(noise(5, 5), .45, .65), .16)), amt); C, R = (154, 120, 86), .95
    k = f("MINIMUM", k, .97); base = {"color": (*sk.lin(C), 1), "orm": (.92, R, 0, 1)}
    def use2(kd):
        use(kd)
        if kd == "normal": return
        s = em.inputs[0].links[0].from_socket; x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; K(k, x.inputs[0]); K(s, x.inputs[6]); x.inputs[7].default_value = base[kd]; K(x.outputs[2], em.inputs[0])
    return use2, tx
sk.paint_shader = _shader
def extra_mats():
    """굽지 않는 재질(유리, 화면)의 확인용 모습."""
    for m in bpy.data.materials:
        if m.name in ("Glass", "Frost", "FrostLight", "FrostHeavy", "Screen"):
            m.use_nodes = True; nt = m.node_tree; b = nt.nodes.get("Principled BSDF"); c, r, a = dict(Glass=((.03, .045, .05), .08, .5), Frost=((.45, .62, .68), .25, .35), Screen=((.05, .07, .08), .2, 1)).get(m.name, ((.6, .75, .8), .5, .5)); b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Alpha"].default_value = a
            if m.name.startswith("Frost") and len(m.name) > 5 and os.path.exists(FROST.format(m.name)): t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(FROST.format(m.name)); nt.links.new(t.outputs[0], b.inputs["Base Color"]); nt.links.new(t.outputs[1], b.inputs["Alpha"])
            if m.name == "Screen": b.inputs["Emission Color"].default_value = (.12, .3, .36, 1); b.inputs["Emission Strength"].default_value = .6
FROST = ""
def flat(main, name, out, size):
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
        if not b: continue
        if m.name in sk.PAL: c, r, me = sk.PAL[m.name][:3]; b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
        elif m.name in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = 5

# ---------- 그물 ----------
def deci(o, n):
    t = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if t > n: sk.pick(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = n / t; bpy.ops.object.modifier_apply(modifier="d")
    return o
def flesh(b, m, n, disp=None, smooth=2):
    """거리 함수 몸(ck.Body)을 삼각형 n개 안팎의 그물로. disp(P, N) = 겉면을 밀어내는 거리."""
    P, F = b.grid(b.h); o = ck.obj("flesh", P, F, m); E = ck.edges(o); ck.setP(o, ck.relax(P, E, smooth))
    if disp: P = ck.getP(o); N = ck.getN(o.data); ck.setP(o, P + N * np.asarray(disp(P, N), np.float32)[:, None])
    deci(o, n); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); sk.OBJ.append(o); return o
def fbm(P, size, seed=0, oct=3): return sum(ck.noise(P / size * 2 ** i + i * 7.3, seed + i) * .5 ** i for i in range(oct)) / 1.5
def folds(size, amp, seed=0, st=(1, 1, 1)):
    """천이 접힌 자국: 뾰족한 골과 둥근 마루."""
    return lambda P, N: amp * (np.abs(fbm(P * np.array(st, np.float32) + .6 * size * fbm(P, size * 2, seed + 40)[:, None], size, seed)) * 2.2 - .55)
def repaint(o, m, test):
    """면 가운데가 test(점)를 통과하면 재질 m."""
    o.data.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)); i = len(o.data.materials) - 1
    for p in o.data.polygons:
        if test(p.center): p.material_index = i
    return o
def cutline(o, *planes):
    """(점, 방향) 평면마다 모서리를 넣어 재질 경계가 곧게 나뉘게 한다."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    for c, n in planes: bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=c, plane_no=n)
    bm.to_mesh(o.data); bm.free(); return o
def even(P, it=6, closed=False):
    """점 줄의 잔떨림을 고른다(열린 줄은 양 끝을 그대로 둔다)."""
    X = np.array([tuple(p) for p in P], float)
    for _ in range(it): Y = (np.roll(X, 1, 0) + np.roll(X, -1, 0)) / 2; Y = X * .5 + Y * .5; X = Y if closed else np.concatenate([X[:1], Y[1:-1], X[-1:]])
    return [V(p) for p in X]
def split(o, L=.25, k=5):
    """긴 모서리를 잘라 구부릴 수 있게 한다."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(k):
        e = [e for e in bm.edges if e.calc_length() > L]
        if not e: break
        bmesh.ops.subdivide_edges(bm, edges=e, cuts=1); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(o.data); bm.free(); return o
def borrow(fn, M, keep=None, ratio=.6):
    """입는 장비 하나를 만들어 M 자리에 놓는다."""
    old = sk.OBJ; sk.OBJ = []; P = fn()[0]; sk.OBJ = old; out = []
    for o in P:
        if keep and o.name not in keep: bpy.data.objects.remove(o); continue
        t = sum(len(p.vertices) - 2 for p in o.data.polygons); deci(o, int(t * ratio)); o.data.transform(M); o.name = "b"; sk.OBJ.append(o); out.append(o)
    return out

# ---------- 관과 띠 ----------
def pipe(pts, r, m="rubber", k=None, s=6, r2=None):
    P = W.smooth(pts, k or max(6, len(pts) * 4)); U = ck.unit(np.gradient(P, axis=0)); S = ck.side_of(U, (.13, .2, 1)); B = np.cross(U, S); n = len(P)
    return loft([[V(P[i] + (S[i] * cos(2 * pi * j / s) + B[i] * sin(2 * pi * j / s)) * (r + ((r2 or r) - r) * i / (n - 1))) for j in range(s)] for i in range(n)], m, 0)
def strap(P, N, w, t, m, closed=False):
    """겉면 점 P와 바깥 방향 N을 따라가는 납작한 띠. 점이 적으면 곡선으로 잇는다."""
    if not closed and 3 <= len(P) <= 8: k = len(P) * 4; N = W.smooth([tuple(n) for n in N], k); P = W.smooth([tuple(p) for p in P], k)
    S = []; n = len(P)
    for i in range(n):
        a, b = (P[(i - 1) % n], P[(i + 1) % n]) if closed else (P[max(i - 1, 0)], P[min(i + 1, n - 1)]); d = (V(b) - V(a)).normalized(); nn = V(N[i]); nn = (nn - d * nn.dot(d)).normalized(); s = d.cross(nn); S.append([V(P[i]) + s * x * w / 2 + nn * z * t for x, z in ((-1, -.4), (-1, .6), (-.8, 1), (.8, 1), (1, .6), (1, -.4))])
    return loft(S, m, 0, not closed)
def bvh(*L): return BVHTree.FromPolygons([v.co.copy() for o in L for v in o.data.vertices], [tuple(i + b for i in p.vertices) for o, b in zip(L, np.cumsum([0] + [len(o.data.vertices) for o in L])) for p in o.data.polygons])
def around(bv, c, ax, n=24, off=.03, R=6, a=(0, 2 * pi), ref=(1, 0, 0)):
    """축 ax 둘레로 바깥에서 쏘아 겉면을 한 바퀴 두른 점과 방향."""
    ax = V(ax).normalized(); x = V(ref); x = (x - ax * x.dot(ax)).normalized(); y = ax.cross(x); c = V(c); P, N = [], []; full = abs(a[1] - a[0] - 2 * pi) < 1e-6
    for i in range(n):
        t = a[0] + (a[1] - a[0]) * i / (n if full else n - 1); d = x * cos(t) + y * sin(t); h = bv.ray_cast(c + d * R, -d, R); p = h[0] if h[0] is not None else (P[-1] if P else c + d); P.append(p + d * off if h[0] is not None else p); N.append(d)
    P = even(P, 3, full)                                                                # 고른 뒤 파묻힌 점은 다시 겉면으로 올린다
    for i, d in enumerate(N): h = bv.ray_cast(P[i] + d * R, -d, R); P[i] = P[i] + d * min(.35, max(0., (h[0] - P[i]).dot(d) + off)) if h[0] is not None else P[i]
    return even(P, 1, full), N
def hug(bv, pts, off=.03, k=None):
    """점들을 가까운 겉면에 붙인다. (점, 방향)"""
    P, N = [], []
    for p in (W.smooth(pts, k) if k else pts): l, n, *_ = bv.find_nearest(V(p)); P.append(l + n * off); N.append(n)
    P, N = even(P, 8), [n.normalized() for n in even(N, 4)]
    for i, n in enumerate(N): l = bv.find_nearest(P[i])[0]; P[i] = P[i] + n * max(0., off - (P[i] - l).dot(n))          # 고르다 파묻힌 점은 다시 겉면으로 올린다
    return even(P, 1), N
def ik(a, c, l1, l2, pole):
    a, c, pole = V(a), V(c), V(pole); d = c - a; L = min(d.length, (l1 + l2) * .998); u = d.normalized(); p = (pole - u * pole.dot(u)).normalized(); x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); return a + u * x + p * math.sqrt(max(l1 * l1 - x * x, 0))
def quad(M, w, h, m="Screen", bend=None):
    """UV가 0~1인 네모(사진, 화면). M의 X가 보는 쪽, Z가 위, 보는 사람 왼쪽이 u = 0."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); v = [bm.verts.new(M @ V((0, y * w / 2, z * h / 2))) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; f = bm.faces.new(v)
    for l, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = q
    return sk.raw(bm, m)

# ---------- 천, 모래, 바위 ----------
def sheet(f, nu, nv, t, m, mask=None, mat=None):
    """얇은 천. f(u, v) → 점, mask(u, v)가 거짓이면 찢어진 자리, mat(u, v) → 다른 재질 이름."""
    P = np.array([[f(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)], float); kd = np.array([[0 if mask is not None and not mask((i + .5) / nu, (j + .5) / nv) else 1 + hash((mat and mat((i + .5) / nu, (j + .5) / nv)) or m) % 9973 for j in range(nv)] for i in range(nu)]); nb = {}
    for i, j in np.argwhere(kd[1:] != kd[:-1]): nb.setdefault((i + 1, j), []).append((i + 1, j + 1)); nb.setdefault((i + 1, j + 1), []).append((i + 1, j))          # 오려낸 선과 무늬 경계의 계단을 편다
    for i, j in np.argwhere(kd[:, 1:] != kd[:, :-1]): nb.setdefault((i, j + 1), []).append((i + 1, j + 1)); nb.setdefault((i + 1, j + 1), []).append((i, j + 1))
    for _ in range(4): Q = P.copy(); [Q.__setitem__(k, P[k] * .5 + np.mean([P[q] for q in L], 0) * .5) for k, L in nb.items() if len(L) > 1]; P = Q
    a, b = np.gradient(P, axis=0), np.gradient(P, axis=1); N = np.cross(a, b); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    keep = np.array([[mask is None or bool(mask((i + .5) / nu, (j + .5) / nv)) for j in range(nv)] for i in range(nu)]); k = (nu + 1) * (nv + 1); X = np.concatenate([(P - N * t / 2).reshape(-1, 3), (P + N * t / 2).reshape(-1, 3)]); I = lambda i, j: i * (nv + 1) + j; F, C = [], []
    for i in range(nu):
        for j in range(nv):
            if not keep[i, j]: continue
            q = [I(i, j), I(i + 1, j), I(i + 1, j + 1), I(i, j + 1)]; c = mat((i + .5) / nu, (j + .5) / nv) if mat else None; F += [tuple(q[::-1]), tuple(x + k for x in q)]; C += [c, c]
            for (di, dj), (p, r) in (((-1, 0), (q[3], q[0])), ((1, 0), (q[1], q[2])), ((0, -1), (q[0], q[1])), ((0, 1), (q[2], q[3]))):
                a_, b_ = i + di, j + dj
                if not (0 <= a_ < nu and 0 <= b_ < nv and keep[a_, b_]): F.append((p, r, r + k, p + k)); C.append(c)
    us = sorted({x for q in F for x in q}); re = {x: i for i, x in enumerate(us)}; o = ck.obj("sheet", X[us], [tuple(re[x] for x in q) for q in F], m); ms = [m] + sorted({c for c in C if c and c != m})
    for n in ms[1:]: o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
    o.data.polygons.foreach_set("material_index", [ms.index(c or m) for c in C]); sk.OBJ.append(o); return o
def dune(c, rx, ry, f, nr=22, na=56, m="sand", edge=-.35, rag=.12, seed=3, grain=1.):
    """모래 바닥 조각. f(x, y) = 높이. 가장자리는 땅 아래로 묻힌다."""
    P = []
    for i in range(nr + 1):
        for j in range(na): t = 2 * pi * j / na; q = i / nr; r = q * (1 + rag * math.sin(3 * t + seed) * math.sin(2 * t + 1.7 * seed)); P.append((rx * r * cos(t), ry * r * sin(t), q))
    P = np.array(P); X = np.stack([P[:, 0] + c[0], P[:, 1] + c[1], np.zeros(len(P))], 1).astype(np.float32); e = 1 - ck.sm(.55, 1., P[:, 2]); X[:, 2] = np.array([f(a, b) for a, b in P[:, :2]]) * e + edge * (1 - e) + .10 * grain * fbm(X, 1.6 * grain, seed) + .035 * grain * fbm(X, .4 * grain, seed + 5)
    F = [(i * na + j, (i + 1) * na + j, (i + 1) * na + (j + 1) % na, i * na + (j + 1) % na) for i in range(nr) for j in range(na)]; o = ck.obj("dune", X, F, m)
    if o.data.polygons[na * 3].normal.z < 0: o.data.flip_normals()
    sk.OBJ.append(o); return o
def rock(c, s, seed=0, sub=4, m="rock", sink=0, rot=0):
    """평평한 면으로 깎인 돌. s = 반지름 (x, y, z)."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1); o = bpy.context.object; P = ck.getP(o); rg = np.random.default_rng(seed); n = rg.normal(size=(15, 3)); n /= np.linalg.norm(n, axis=1, keepdims=True); d = rg.uniform(.70, 1.0, 15); k = P @ n.T; r = np.min(np.where(k > .05, d / np.maximum(k, .05), 9), 1); r = np.minimum(r, 1.15)
    P = P * r[:, None]; P = P * (1 + .05 * fbm(P + seed, .5, seed) + .022 * fbm(P + seed, .14, seed))[:, None] * np.array(s); R = np.array(Matrix.Rotation(rot, 3, "Z")); P = P @ R.T + np.array(c); P[:, 2] = np.maximum(P[:, 2], -.4 if not sink else -9); ck.setP(o, P.astype(np.float32)); o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)); sk.OBJ.append(o); return o

# ---------- 우주복 조각(1인칭 팔과 같은 팔, 같은 그림체의 다리와 장화) ----------
_ARM = {}
def arm_src():
    """hands_build의 오른팔 하나(무게 포함). 한 장면에 한 번만 만든다."""
    old = sk.OBJ; sk.OBJ = []; o = H.palm(); H.bind(H.w_palm); H.pads(o); [H.finger(f) for f in H.FING]; H.knuckles(); H.backplate(); H.soft(); H.forearm(); H.upper(); H.display(False); a = part("ArmSrc"); sk.OBJ = old; deci(a, 9000)
    P = ck.getP(a); g = {x.index: x.name for x in a.vertex_groups}; Wt = {n: np.zeros(len(P)) for n in g.values()}
    for v in a.data.vertices:
        for e in v.groups: Wt[g[e.group]][v.index] = e.weight
    t = sum(Wt.values()); Wt = {k: v / np.maximum(t, 1e-6) for k, v in Wt.items()}; a.hide_render = True; _ARM.update(o=a, P=P, W=Wt, t=t); a.vertex_groups.clear(); print("G 팔", len(P), "무게 없는 점", int((t < .01).sum())); return a
def about_(p, ax, a): return Matrix.Translation(p) @ Matrix.Rotation(a, 4, ax) @ Matrix.Translation(-V(p))
def arm(M, curl, bend=0, shoulder=None, left=False, only_hand=False):
    """M = 손 좌표(손목 원점, 손가락 +X, 엄지 +Y, 손등 +Z)가 놓일 자리. curl = 손가락마다 굽힘 3개(도). shoulder = 어깨 자리(위팔이 그쪽을 본다). left면 거울상."""
    if "o" not in _ARM: arm_src()
    MM = M @ Matrix.Diagonal((1, -1, 1, 1)) if left else M; I4 = Matrix(); G = {"LowerArm": I4, "Hand": about_(V((0, 0, 0)), V((0, 1, 0)), rad(bend))}; u = Matrix()
    if shoulder is not None: d = (MM.inverted() @ V(shoulder) - H.ELBOW).normalized(); u = Matrix.Translation(H.ELBOW) @ V((-1, 0, 0)).rotation_difference(d).to_matrix().to_4x4() @ Matrix.Translation(-H.ELBOW)
    G["UpperArm"] = u
    for f, (p, d, n, L, r) in H.FING.items():
        g = G["Hand"]; q = p.copy()
        for k, a in enumerate(curl[f] if isinstance(curl, dict) else curl): g = g @ about_(q, n.cross(d), rad(a * (.55 if f == "Thumb" else 1))); G[f"{f}{k + 1}"] = g; q = q + d * L[k]
    P = np.c_[_ARM["P"], np.ones(len(_ARM["P"]))]; X = sum(w[:, None] * (P @ np.array(MM @ G[k]).T) for k, w in _ARM["W"].items())[:, :3]; o = _ARM["o"].copy(); o.data = o.data.copy(); o.hide_render = False; bpy.context.scene.collection.objects.link(o); ck.setP(o, X.astype(np.float32))
    if left: o.data.flip_normals()
    if only_hand:                                                                       # 장갑만: 토시 뒤를 버린다
        bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[v for v in bm.verts if _ARM["P"][v.index][0] < only_hand], context="VERTS"); bm.to_mesh(o.data); bm.free()
    sk.OBJ.append(o)
    if shoulder is not None:                                                            # 어깨에서 팔뚝까지 이어지는 우주복 소매
        s, e, f = V(shoulder), MM @ H.ELBOW, MM @ V((-2.25, 0, 0)); b = ck.Body(.09); b.tube([s, s.lerp(e, .3), s.lerp(e, .72), e, f], [(.74, .70), (.68, .64), (.57, .56), (.53, .53), (.46, .46)], .15); flesh(b, "canvas2", 2200, folds(.75, .12, 17))
    return o
def limb_plate(a, b, up, ry, rz, t0, t1, a0, a1, t, m, trim=(.12, .12), crown=.02, inn=-.02, n=6):
    """팔다리 한 마디를 감싸는 판. a→b가 마디, up = 판이 보는 쪽, ry·rz = 옆·위 반지름."""
    L = (V(b) - V(a)).length; return H.wrap(fm(a, V(b) - V(a), up), H.ell(ry, rz), L * t0, L * t1, H.ang(a0, a1, n), t, m, 2, trim, .02, inn, crown)
def boot(M):
    """장화. 발목 = 원점, 앞코 +X."""
    with grp(M):
        lx([(-.78, .34, -.98, -.66, .04, .10), (-.2, .42, -.98, -.66, .04, .08), (.9, .53, -.98, -.68, .04, .08), (1.7, .44, -.92, -.66, .04, .10), (1.98, .30, -.82, -.66, .04, .08)], "rubber", .03); [box((x, 0, -1.0), (.10, .80, .07), .01, m="rubber") for x in np.arange(-.6, 1.7, .22)]
        lx([(-.70, .32, -.70, .30, .12, .02), (-.1, .42, -.70, .70, .16, .02), (.45, .44, -.70, .22, .18, .02), (1.2, .48, -.70, -.16, .18, .02), (1.85, .34, -.70, -.34, .14, .02)], "canvas2", .05); lx([(1.05, .52, -.72, -.10, .20, .02), (1.70, .43, -.72, -.22, .18, .02), (1.96, .30, -.70, -.38, .12, .02)], "shell", .04); lx([(-.84, .30, -.72, .02, .10, .02), (-.30, .46, -.72, .10, .12, .02)], "gun", .04)
        hollow("dark", [(.30, .46), (.30, .60), (.62, .64), (1.0, .60), (1.0, .46)], (-.08, 0, 0), (-.05, 0, 1), 20); lx([(.10, .47, -.30, .46, .16, .04), (.80, .50, -.42, .10, .16, .04)], "paint", .04); [box((x, 0, z), (.16, 1.02, .10), .02, (0, .5, 0), m="rubber") for x, z in ((.34, .22), (.72, .0))]; [box((.34, s * .50, .16), (.18, .06, .20), .02, (0, .5, 0), m="steel") for s in (-1, 1)]
def suit_leg(hip, knee, ankle, toe, front, seed=0, fat=1., plates=True):
    """우주복 다리 하나: 공기 빠진 천, 허벅지·무릎·정강이 판, 장화. front = 무릎이 보는 쪽."""
    hip, knee, ankle = V(hip), V(knee), V(ankle); fr_ = V(front); b = ck.Body(.09); q = lambda a, c, t: tuple(a.lerp(c, t))
    b.tube([hip, q(hip, knee, .5), knee, q(knee, ankle, .45), ankle], [(1.02 * fat, .86 * fat), (.94 * fat, .74 * fat), (.68, .66), (.66 * fat, .58 * fat), (.50, .50)], .2, up=tuple(fr_)); flesh(b, "canvas2", 3600, folds(.95, .15, seed))
    if plates:
        limb_plate(hip, knee, fr_, 1.0, .86, .22, .80, -62, 62, .10, "shell", (.30, .25)); limb_plate(hip, knee, fr_, 1.0, .86, .36, .66, -30, 30, .17, "paint", (.12, .12), inn=.04); s = (knee - hip).cross(fr_).normalized()
        P = [hip.lerp(knee, .5) + (s * cos(t) * 1.03 + fr_.normalized() * sin(t) * .90) for t in np.linspace(pi, 2 * pi, 12)]; strap(P, [(p - hip.lerp(knee, .5)) for p in P], .30, .07, "fabric")
        limb_plate(knee, ankle, fr_, .72, .68, .14, .86, -72, 72, lambda k: .12 - .03 * k, "paint", (.20, .25)); limb_plate(knee, ankle, fr_, .72, .68, .26, .70, -34, 34, .19, "shell", (.12, .16), inn=.05); d = ((knee - hip).normalized() + (ankle - knee).normalized()).normalized(); M = fm(knee, d, fr_); H.dome(M, H.ell(.70, .62), [(-.46, .06), (-.22, .20), (.22, .22), (.50, .07)], H.ang(-70, 70, 6), "gun", .0, .06, .10, .03); H.wrap(M, H.ell(.70, .62), -.16, .20, H.ang(-40, 40, 4), .30, "rubber", 1, (.05, .05), .02, .15)
    boot(fm(ankle, toe, V(knee) - ankle))
SH_L = V((0, 2.32, 1.72))
def suit_torso(M, seed=0, collar=True, slump=.35, armor=True):
    """우주복 몸통: M의 원점 = 가슴 가운데. collar면 투구 없는 빈 목이 보인다."""
    b = ck.Body(.10); b.tube([(-.05 + slump, 0, -4.7), (slump * .6, 0, -3.6), (.02, 0, -2.2), (.04, 0, -.4), (.02, 0, 1.0), (-.1, 0, 1.75)], [(1.55, 1.05), (1.72, 1.08), (1.55, .96), (1.92, 1.28), (1.98, 1.35), (1.55, 1.12)], .3, up=(1, 0, 0)); b.tube([(0, 1.3, 1.45), (0, 2.45, 1.70), (0, 2.75, 1.0)], [(.70, .66), (.72, .66), (.60, .56)], .35, up=(1, 0, 0), sym=True)
    if collar: b.cut_tube([(-.10, 0, .7), (-.08, 0, 3.4)], [.80, .84], .12)
    o = flesh(b, "canvas2", 6000, folds(1.1, .15, seed))
    if collar: repaint(o, "hole", lambda c: (c.x + .1) ** 2 + c.y ** 2 < .92 ** 2 and c.z > .2)
    o.data.transform(M)
    with grp(M @ T(-.08, 0, 2.55)): W.neck_ring(); hollow("rubber", [(-.65, .84), (-.65, 1.10), (-.30, 1.0), (-.30, .84)], n=28)
    if armor: borrow(W.chest_light, M, None, .75)
    with grp(M):                                                                       # 허리띠와 엉덩이 고리
        P = [V((1.18 * cos(t) + slump * .5, 1.86 * sin(t), -3.3)) for t in np.arange(28) * 2 * pi / 28]; strap(P, [V((p.x, p.y * .5, 0)) for p in P], .46, .10, "fabric", True); buckle((1.33 + slump * .5, 0, -3.3), .5); [box((.95, s * 1.25, -3.75), (.42, .62, .78), .06, (0, 0, s * .55), m="canvas") for s in (-1, 1)]; [box((1.10, s * 1.33, -3.48), (.24, .66, .26), .05, (0, 0, s * .55), m="canvas2") for s in (-1, 1)]

# ---------- 묶고, 굽고, 그리기 ----------
def spread(L):
    """물건들을 따로 만들어 서로 떨어뜨려 놓는다. L = [(함수, (x, y))]. 물건마다 자기 바닥 가운데가 원점이 된다."""
    P, piv = [], {}
    for f, (x, y) in L:
        Q = f(); [o.data.transform(Matrix.Translation((x, y, 0))) for o in Q]; P += Q; piv.update({o.name: (x, y, 0) for o in Q}); print("G  -", f.__name__, {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in Q}, flush=True)
    return P, piv
def views(P, name, zoom=3.6, el=.42, G=None, side=(.85, -1), ground=(70, 70, 68), far=6, noground=()):
    """물건마다 한 장씩, 그리고 모두 한 장."""
    def shots(out):
        stage(out, name, ground=ground); t = ENV["TAG"]
        for g in G:
            O = [bpy.data.objects[n] for n in g]; v = np.array([o.matrix_world @ V(c) for o in O for c in o.bound_box]); lo, hi = v.min(0), v.max(0); snap(f"{out}/{t}_{g[0]}.jpg", (lo + hi) / 2, (*side, el), np.linalg.norm(hi - lo) / 2 * zoom, 60, (900, 720), lambda n: n in g or (n == "GROUND" and g[0] not in noground))
        snap(f"{out}/{t}_all.jpg", np.mean([o.location for o in P], 0), (.6, -1, .7), far, 40, (1500, 900), lambda n: True)
    return shots
def snap(path, at, frm, dist, lens=60, res=(1000, 800), only=None):
    s = bpy.context.scene; cam = s.camera; at = V(at); cam.location = at + V(frm).normalized() * dist; cam.rotation_euler = (at - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; cam.data.clip_start = .005; cam.data.clip_end = 500; s.render.resolution_x, s.render.resolution_y = res
    if only is not None:
        for o in bpy.data.objects:
            if o.type == "MESH": o.hide_render = not only(o.name)
    s.render.filepath = path; bpy.ops.render.render(write_still=True)
def stage(out, name, only=None, ground=None):
    """빛과 카메라만 놓는다. ground = 바닥 색(sRGB)."""
    extra_mats(); gk.preview(out, name, (), only=only); [setattr(m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'], 'default_value', 1.6) for m in bpy.data.materials if m.name in ('EmitAmber', 'EmitRed', 'EmitGreen') and m.node_tree and m.node_tree.nodes.get('Principled BSDF')]; s = bpy.context.scene; s.cycles.samples = 48
    if ground:
        g = bpy.data.objects.get("GROUND")
        if not g: bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -.002)); g = bpy.context.object; g.name = "GROUND"; m = bpy.data.materials.new("GROUND"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (*sk.lin(ground), 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; g.data.materials.append(m)
        g.hide_render = False
def fresh():
    start(); _ARM.clear(); sk.PAL.clear(); sk.PAL.update(PAL0); COAT.clear(); FOLD.clear()
def drop_src():
    if "o" in _ARM: bpy.data.objects.remove(_ARM["o"]); _ARM.clear()
