"""주인공 작업용 강화복 시안 셋(CHR-0005). 방향을 고르기 위한 것이라 굽지 않고 재질까지 그림만 낸다. 크레딧을 쓰지 않는다.
사용: blender -b --python worksuit_concept.py -- 출력폴더 할일,... [표본=48] [크기 비율=1]
  할일: A B C(만들고 앞·옆·뒤·근접 그림, {안}.blend 저장)  cmp(함선 옆 비교)  door(문 앞 비교)  roles(직업 실루엣)  pose(앉기·걷기 자세와 간섭 숫자)
좌표: 1 = 1m, 앞 +X, 위 +Z, 왼쪽 +Y, 원점 = 두 발 사이 땅. 자세가 인자라서(FK) 같은 코드로 서기, 걷기, 앉기를 다시 만든다.
  A 입는 틀형   작업복을 입은 사람 + 바깥 유압 골격
  B 중장 작업복형 잠수복처럼 상체가 크고 헬멧이 어깨 틀 안에 앉는다. role=로 직업 여섯
  C 올라타는 형 앞을 열고 들어가 선다. 팔은 사람 팔 바깥에 있다
뼈 틀(F["thighL"] 등)의 안쪽 좌표: 원점 = 관절, 몸쪽 → 끝 = -Z, 앞 = +X, 바깥 = +Y(오른쪽도 바깥이 +Y)."""
import bpy, bmesh, sys, os, math, json, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import ship_kit as sk, creature_kit as ck
V = Vector; rad = math.radians; pi = math.pi; sin, cos = math.sin, math.cos
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT = a_[0]; TODO = a_[1].split(","); SPP = int(a_[2]) if len(a_) > 2 else 48; RS = float(a_[3]) if len(a_) > 3 else 1.; os.makedirs(OUT, exist_ok=True); T0 = time.time()
def log(*a): print("G", f"{time.time() - T0:4.0f}s", *a, flush=True)
T = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z)); RX, RY, RZ = (lambda ax: lambda d: Matrix.Rotation(rad(d), 4, ax))("X"), (lambda ax: lambda d: Matrix.Rotation(rad(d), 4, ax))("Y"), (lambda ax: lambda d: Matrix.Rotation(rad(d), 4, ax))("Z")
FLIP = Matrix.Diagonal((1, -1, 1, 1))

# ---------- 재질 ----------
sk.PAL.update(paint=((97, 95, 83), .50, .12, 1.5, 1.3), paint2=((115, 111, 98), .54, .12, 1.5, 1.3), glove=((52, 50, 45), .85, 0, 0, .6), gun=((62, 65, 64), .42, .45, .9, .9), canvas=((104, 90, 66), .95, 0, 0, .7), canvas2=((62, 60, 50), .95, 0, 0, .7), leather=((66, 50, 38), .8, 0, 0, .8), pad=((40, 41, 39), .9, 0, 0, .5), skin=((184, 142, 118), .5, 0, 0, .05), cap=((120, 116, 102), .95, 0, 0, .3), hair=((34, 26, 22), .8, 0, 0, 0), eyew=((190, 184, 174), .25, 0, 0, 0), iris=((38, 28, 22), .15, 0, 0, 0),
              tape=((176, 172, 150), .6, 0, 0, .6), orange=((168, 82, 26), .6, .02, 1, .8), hazard=((178, 118, 34), .6, .02, 1, .8), black=((22, 22, 21), .6, 0, .4, .5), hole=((8, 8, 8), .95, 0, 0, 0), brass=((150, 112, 58), .34, .75, .3, .6))
EMIT = {**sk.EMIT, "EmitCoil": ((150, 214, 255), 9), "EmitLamp": ((255, 236, 205), 14), "EmitFace": ((255, 232, 206), 7)}
K_ = 4.5                                                                                  # 배 재질의 무늬를 사람 크기로 줄이는 배수
def mats(dust=True):
    for m in bpy.data.materials:
        if m.get("done"): continue
        n = m.name.split(".")[0]
        if n in sk.PAL:
            nm = m.name; m.name = n
            if m.name not in sk.PAL: sk.PAL[m.name] = sk.PAL[n]
            use, tx = sk.paint_shader(m); nt = m.node_tree; N = nt.nodes; L = nt.links.new; f = lambda t: [q for q in N if q.type == t]; geo = f("NEW_GEOMETRY")[0]; x = N.new("ShaderNodeVectorMath"); x.operation = "SCALE"; x.inputs["Scale"].default_value = K_
            for q in [l.to_socket for l in geo.outputs["Position"].links]: L(x.outputs[0], q)
            L(geo.outputs["Position"], x.inputs[0]); bp = f("BUMP")[0]; f("AMBIENT_OCCLUSION")[0].inputs["Distance"].default_value = .035; f("BEVEL")[0].inputs["Radius"].default_value = .008; bp.inputs["Distance"].default_value = .0014; f("TEX_BRICK")[0].inputs["Mortar Size"].default_value = 0; L(f("BEVEL")[0].outputs[0], bp.inputs["Normal"])
            em, bs = f("EMISSION")[0], f("BSDF_PRINCIPLED")[0]; use("color"); col = em.inputs[0].links[0].from_socket; use("orm"); cc = em.inputs[0].links[0].from_node; L(cc.inputs[1].links[0].from_socket, bs.inputs["Roughness"]); L(cc.inputs[2].links[0].from_socket, bs.inputs["Metallic"]); use("normal"); nt.nodes.active = tx
            if dust and n not in ("skin", "eyew", "iris", "hair", "cap"):                       # 발과 정강이에 앉은 모래 먼지
                sp = N.new("ShaderNodeSeparateXYZ"); L(geo.outputs["Position"], sp.inputs[0]); r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; L(sp.outputs[2], r.inputs[0]); r.inputs[1].default_value = 0; r.inputs[2].default_value = .85; r.inputs[3].default_value = .62; r.inputs[4].default_value = .05
                ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 3; ns.inputs["Detail"].default_value = 7; L(x.outputs[0], ns.inputs["Vector"]); q = N.new("ShaderNodeMapRange"); L(ns.outputs[0], q.inputs[0]); q.inputs[1].default_value = .32; q.inputs[2].default_value = .66
                mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L(r.outputs[0], mu.inputs[0]); L(q.outputs[0], mu.inputs[1]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L(mu.outputs[0], mx.inputs[0]); L(col, mx.inputs[6]); mx.inputs[7].default_value = (*sk.lin((142, 112, 80)), 1); col = mx.outputs[2]
            L(col, bs.inputs["Base Color"])
            if n == "skin": bs.inputs["Subsurface Weight"].default_value = .15; bs.inputs["Subsurface Radius"].default_value = (.01, .004, .002)
            m.name = nm
        elif n in EMIT:
            m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(EMIT[n][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = EMIT[n][1]
        elif n == "Visor":                                                                   # 맑은 유리: 비치고, 비스듬하면 반사
            m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new; tr, gl, mx, fr_, o = (nt.nodes.new("ShaderNode" + t) for t in ("BsdfTransparent", "BsdfGlossy", "MixShader", "Fresnel", "OutputMaterial")); tr.inputs[0].default_value = (.80, .86, .84, 1); gl.inputs["Roughness"].default_value = .06; gl.inputs[0].default_value = (.8, .85, .9, 1); fr_.inputs[0].default_value = 1.32; L(fr_.outputs[0], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(gl.outputs[0], mx.inputs[2]); L(mx.outputs[0], o.inputs[0])
        else: continue
        m["done"] = 1

# ---------- 조각 ----------
M = [Matrix()]; GRP = ["body"]; CH = [1.]; P_ = []                                                    # P_ = (묶음, 재질, 점 Nx3, 면 목록)
class fr:
    """안쪽 좌표 틀. g = 단단한 묶음 이름(간섭 검사용)."""
    def __init__(s, m, g=None): s.m, s.g = m, g
    def __enter__(s): M.append(M[-1] @ s.m); GRP.append(s.g or GRP[-1])
    def __exit__(s, *a): M.pop(); GRP.pop()
class world(fr):
    def __enter__(s): M.append(s.m.copy()); GRP.append(s.g or GRP[-1])
def emit(bm, m, b=.004, seg=2, ang=28):
    b *= .7                                                                             # 모서리를 날카롭게: 둥글면 장난감처럼 보인다
    if b:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); E = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > rad(ang)]
        if E: bmesh.ops.bevel(bm, geom=E, offset=b, segments=seg, affect="EDGES", clamp_overlap=True, profile=.6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.verts.index_update(); A = np.array([v.co for v in bm.verts]); F = [[v.index for v in f.verts] for f in bm.faces]; bm.free(); add(A, F, m)
def add(A, F, m):
    X = M[-1]; R = np.array(X.to_3x3()); A = np.asarray(A, float) @ R.T + np.array(X.translation); F = [f[::-1] for f in F] if X.determinant() < 0 else F; P_.append((GRP[-1], m, A, F))
def mesh_(A, F, m, b=.004, seg=2):
    bm = bmesh.new(); W = [bm.verts.new(tuple(p)) for p in A]
    for f in F:
        try: bm.faces.new([W[i] for i in f])
        except ValueError: pass
    emit(bm, m, b, seg)
def loft(L, m, b=.004, cap=True):
    """같은 점 수의 고리들을 잇는다."""
    n = len(L[0]); A = np.concatenate([np.asarray(q, float) for q in L]); F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(L) - 1) for j in range(n)]
    if cap: F += [tuple(range(n))[::-1], tuple((len(L) - 1) * n + j for j in range(n))]
    mesh_(A, F, m, b)
def sec(z, x0, x1, y0, y1, c):
    """모 깎은 사각 단면(위에서 보아 반시계). c = 수, (cx, cy), 또는 (앞 cx, cy, 뒤 cx, cy). 변: 0 앞 1 앞왼 2 왼(바깥) 3 뒤왼 4 뒤 5 뒤오 6 오(안쪽) 7 앞오"""
    c = (c, c, c, c) if np.isscalar(c) else tuple(c) * 2 if len(c) == 2 else c; a, b, d, e = (q * CH[0] for q in c)
    return np.array([(x1, y0 + b, z), (x1, y1 - b, z), (x1 - a, y1, z), (x0 + d, y1, z), (x0, y1 - e, z), (x0, y0 + e, z), (x0 + d, y0, z), (x1 - a, y0, z)])
def S8(rows): return [sec(*r) for r in rows]
def at_row(L, r): i = min(int(r), len(L) - 2); return L[i] + (L[i + 1] - L[i]) * (r - i)
def wrap(L, r0, r1, sides, t=.014, m="paint", ins=.008, insz=None, bolts=.007, b=.004, base=-.003, ends=None):
    """고리 L의 몇 변(sides, 이어진 순서)을 덮는 두꺼운 판. r0~r1 = 줄 번호(소수 가능). ends = 양 끝 변을 어디까지 덮나(0~1)."""
    insz = ins if insz is None else insz; R = [r0] + [i for i in range(len(L)) if r0 + 1e-6 < i < r1 - 1e-6] + [r1]; n = len(L[0]); G = [at_row(L, r) for r in R]; C = [s % n for s in sides] + [(sides[-1] + 1) % n]; Q = np.array([[g[c] for c in C] for g in G]); up = np.gradient(Q, axis=0) if len(R) > 1 else None
    if ends: Q[:, 0] = Q[:, 1] + (Q[:, 0] - Q[:, 1]) * ends[0]; Q[:, -1] = Q[:, -2] + (Q[:, -1] - Q[:, -2]) * ends[1]
    e = np.diff(Q, axis=1); fn = ck.unit(np.cross(e, (up[:, 1:] + up[:, :-1]) / 2)).astype(float); N = np.zeros_like(Q); N[:, :-1] += fn; N[:, 1:] += fn; ln = np.linalg.norm(N, axis=2, keepdims=True); k = np.ones_like(ln); k[:, 1:-1] = np.clip(2 / np.maximum(ln[:, 1:-1], .5), 1, 1.35); N = N / np.maximum(ln, 1e-6) * k
    Q[:, 0] += ck.unit(e[:, 0]) * ins; Q[:, -1] -= ck.unit(e[:, -1]) * ins; u = ck.unit(up); Q[0] += u[0] * insz; Q[-1] -= u[-1] * insz; O, I = Q + N * t, Q + N * base; r, c = len(R), len(C); A = np.concatenate([O.reshape(-1, 3), I.reshape(-1, 3)]); o = r * c; F = []
    for i in range(r - 1):
        for j in range(c - 1): q = (i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j); F += [q, tuple(x + o for x in q[::-1])]
        for j in (0, c - 1): F.append((i * c + j, (i + 1) * c + j, (i + 1) * c + j + o, i * c + j + o))
    for i in (0, r - 1): F += [(i * c + j, i * c + j + 1, i * c + j + 1 + o, i * c + j + o) for j in range(c - 1)]
    mesh_(A, F, m, b)
    if bolts:
        for i, si in ((0, 1), (-1, -1)):
            for j, sj, fj in ((0, 1, 0), (-1, -1, -1)): bolt(O[i, j] + u[i, j] * si * bolts * 2.6 + ck.unit(e[i, fj]) * sj * bolts * 2.6, fn[i, fj], bolts)
    return O
def bolt(p, n, r=.007, m="steel"): p, n = V(p), V(n).normalized(); cyl(p - n * .002, p + n * r * .8, r, None, 6, m, 0)
def surf(L, side, u, r):
    """고리 몸의 한 변 위 자리: X = 변을 따라, Y = 위, Z = 바깥."""
    n = len(L[0]); g, g2 = at_row(L, max(0, r - .05)), at_row(L, min(len(L) - 1, r + .05)); a, b = at_row(L, r)[side], at_row(L, r)[(side + 1) % n]; x = V(b - a).normalized(); up = V((g2[side] + g2[(side + 1) % n] - g[side] - g[(side + 1) % n])); z = x.cross(up).normalized(); y = z.cross(x); return Matrix.Translation(V(a + (b - a) * u)) @ Matrix((x, y, z)).transposed().to_4x4()
def box(c, s, m, b=.004, rot=None):
    x, y, z = (q / 2 for q in s); A = [(i * x, j * y, k * z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]; F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    with fr(T(*c) @ (rot or Matrix())): mesh_(A, F, m, min(b, min(s) * .3))
def ext(pts, ax, a, b_, m, b=.004):
    """평면 다각형을 두껍게. ax: y = 옆모습(x, z), x = 앞모습(y, z), z = 윗모습(x, y)."""
    f = dict(y=lambda p, q: (p[0], q, p[1]), x=lambda p, q: (q, p[0], p[1]), z=lambda p, q: (p[0], p[1], q))[ax]; n = len(pts); mesh_([f(p, a) for p in pts] + [f(p, b_) for p in pts], [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], m, b)
def frame(p, d, ref=(1, 0, 0)):
    z = V(d).normalized(); x = V(ref); x = x - z * x.dot(z); x = x if x.length > 1e-3 else V((0, 1, 0)) - z * z.y; x.normalize(); return Matrix.Translation(V(p)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()
def lathe(prof, m, n=24, b=0, close=False):
    """(반지름, z) 윤곽을 Z 둘레로 돌린다. close = 윤곽이 닫힌 고리."""
    k = len(prof); A = [(r * cos(2 * pi * j / n), r * sin(2 * pi * j / n), z) for r, z in prof for j in range(n)]; F = [(i % k * n + j, i % k * n + (j + 1) % n, (i + 1) % k * n + (j + 1) % n, (i + 1) % k * n + j) for i in range(k if close else k - 1) for j in range(n)]
    if not close: F += [tuple(range(n))[::-1], tuple((k - 1) * n + j for j in range(n))]
    mesh_(A, F, m, b)
def cyl(p, q, r, r2=None, n=20, m="steel", b=.002):
    d = V(q) - V(p); r2 = r if r2 is None else r2; b = min(b, r * .3)
    with fr(frame(p, d)): lathe([(r - b, 0), (r, b), (r2, d.length - b), (r2 - b, d.length)] if b else [(r, 0), (r2, d.length)], m, n)
def drum(c, ax, r, w, m="gun", cap="paint", n=28, bolts=6):
    """관절 구동기: 두꺼운 원통 + 테 + 앞마개 + 볼트. c = 가운데, ax = 바깥쪽 축."""
    with fr(frame(c, ax)):
        lathe([(r * .9, -w / 2), (r, -w / 2 + .006), (r, w * .18), (r * .93, w * .22), (r * .93, w * .32), (r * .86, w / 2)], m, n); lathe([(r * .74, w / 2 - .004), (r * .74, w / 2 + .010), (r * .66, w / 2 + .015), (r * .30, w / 2 + .015), (r * .27, w / 2 + .008)], cap, n); lathe([(r * .2, w / 2), (r * .2, w / 2 + .018), (r * .15, w / 2 + .022)], "steel", 6)
        [bolt((r * .52 * cos(t), r * .52 * sin(t), w / 2 + .014), (0, 0, 1), max(.0045, r * .075)) for t in np.arange(bolts) * 2 * pi / bolts]; lathe([(r * 1.03, -w * .28), (r * 1.03, -w * .12), (r, -w * .12), (r, -w * .28)], "dark", n, close=True)
def tube(pts, r, m="rubber", n=10, corr=0, k=6, fit=True):
    """호스. corr = 주름 간격(0이면 매끈). fit = 양 끝 쇠 이음."""
    pts = [V(p) for p in pts]; C, _ = ck.spline([tuple(p) for p in pts], [1.] * len(pts), k) if len(pts) > 2 else (np.array(pts, float), 0); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    if corr: q = np.linspace(0, s[-1], max(4, int(s[-1] / corr) * 2 + 1)); rr = [r * (1 if i % 2 else .82) for i in range(len(q))]
    else: q = np.linspace(0, s[-1], max(2, len(C))); rr = [r] * len(q)
    C = np.stack([np.interp(q, s, C[:, i]) for i in range(3)], 1); U = ck.unit(np.gradient(C, axis=0)).astype(float); X = np.cross(U[0], (.3, .9, .31)); L = []
    for c, u, r_ in zip(C, U, rr): X = X - u * (X @ u); X /= np.linalg.norm(X); Y = np.cross(u, X); L.append([c + r_ * (X * cos(t) + Y * sin(t)) for t in np.arange(n) * 2 * pi / n])
    loft(L, m, 0)
    if fit: [cyl(V(C[i]) - V(U[i]) * .012, V(C[i]) + V(U[i]) * .012, r * 1.28, n=8, m="steel") for i in (0, -1)]
def bar(p, q, r=.012, m="steel", feet=True):
    cyl(p, q, r, n=12, m=m); d = (V(q) - V(p)).normalized(); feet and [cyl(V(k) - d * r, V(k) + d * r, r * 1.5, n=12, m="dark") for k in (p, q)]
def piston(p, q, R=.02, f=.56, m="paint2", hosed=True):
    """유압 실린더: 통, 목, 닦인 봉, 양 끝 고리와 핀."""
    p, q = V(p), V(q); d = q - p; L = d.length; d.normalize(); a = p + d * R * .9; h = p + d * L * f; s = V((0, 1, 0)); s = (s - d * s.dot(d)); s = s.normalized() if s.length > .05 else V((1, 0, 0))
    cyl(a, h, R, n=18, m=m, b=.003); cyl(h - d * R * .1, h + d * R * .55, R * 1.18, n=18, m="dark"); cyl(a - d * .001, a + d * R * .5, R * 1.14, n=18, m="dark"); cyl(h, q - d * R * .4, R * .52, n=14, m="chrome", b=0)
    for c in (p, q): cyl(c - s * R * .75, c + s * R * .75, R * .82, n=16, m="gun"); cyl(c - s * R * 1.15, c + s * R * 1.15, R * .36, n=8, m="steel")
    if hosed: o = d.cross(s).normalized() * R * 1.35; o = o if (M[-1].to_3x3() @ o).x > 0 else -o; tube([a + d * R + o * .7, a + d * R * 2 + o * 1.25, h - d * R * 2 + o * 1.25, h - d * R + o * .7], R * .22, "rubber", 8, fit=False)
def stripes(w, h, n=5, t=.0016, m=("hazard", "black")):
    """빗금 경고 띠(표면 틀 안: XY 평면, 가운데 0)."""
    s = h * .8; W_ = w + s; k = 2 * n
    ext([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], "z", -.002, t, m[0], 0)
    for i in range(n):
        a = -w / 2 - s + W_ * (2 * i + .5) / k; b = a + W_ / k; P = [(a, -h / 2), (b, -h / 2), (b + s, h / 2), (a + s, h / 2)]; Q = []
        for x, y in P: Q.append((min(max(x, -w / 2), w / 2), y))
        if max(q[0] for q in Q) - min(q[0] for q in Q) > .004: ext(Q, "z", -.002, t + .0012, m[1], 0)
def vent(w, h, n=5): box((0, 0, 0), (w, h, .006), "hole", 0); [box((0, -h / 2 + h * (i + .5) / n, .006), (w * .96, h / n * .42, .012), "dark", .0015, RX(-28)) for i in range(n)]; [box((s * w / 2, 0, .006), (.008, h + .012, .016), "gun", .002) for s in (-1, 1)]; [box((0, s * (h / 2 + .002), .006), (w + .008, .008, .016), "gun", .002) for s in (-1, 1)]
def hatch(w, h, m="paint2", t=.008): box((0, 0, 0), (w + .010, h + .010, .004), "hole", 0); box((0, 0, t / 2), (w, h, t), m, .003); [bolt((i * (w / 2 - .012), j * (h / 2 - .012), t), (0, 0, 1), .0045) for i in (-1, 1) for j in (-1, 1)]
def grab(w, d=.045, r=.009, m="orange"): tube([(-w / 2, 0, 0), (-w / 2, 0, d * .7), (-w / 2 + d * .35, 0, d), (w / 2 - d * .35, 0, d), (w / 2, 0, d * .7), (w / 2, 0, 0)], r, m, 10, fit=False); [cyl((s * w / 2, 0, -.002), (s * w / 2, 0, .010), r * 1.9, n=12, m="dark") for s in (-1, 1)]
def lamp(r=.03, d=.03, m="EmitLamp"): lathe([(r * .8, -.01), (r * 1.12, .0), (r * 1.18, d), (r * .98, d), (r * .9, d * .55)], "gun", 20); lathe([(r * .88, d * .3), (r * .88, d * .62), (r * .5, d * .75)], m, 18); [box((0, k * r * .55, d + .002), (r * 2.1, .004, .004), "dark", 0) for k in (-1, 1)]
def latch(w=.045, h=.10): box((0, 0, .008), (w, h, .016), "gun"); box((0, h * .05, .022), (w * .62, h * .7, .014), "orange", .004); cyl((-w * .55, -h * .30, .020), (w * .55, -h * .30, .020), .007, n=10, m="steel"); box((0, h * .62, .010), (w * .8, h * .22, .020), "steel")

# ---------- 천과 살 ----------
def fbm(P, s, seed=0, o=3): return sum(ck.noise(P / s * 2 ** i + i * 7.3, seed + i) * .5 ** i for i in range(o)) / 1.6
def cloth(b, m, J=(), amp=.0035, size=.10, seed=1, cut=None):
    """거리 함수 몸을 천으로. J = [(가운데, 축, 폭, 간격, 깊이)] 관절에 몰리는 주름. m = 이름 또는 함수(점 → 이름)."""
    P, F = b.grid(b.h); P, F = np.asarray(P, np.float32), np.asarray(F); o = ck.obj("c", P, F, "canvas"); E = ck.edges(o); P = ck.relax(P, E, 2); ck.setP(o, P); N = ck.getN(o.data); F = np.array([p.vertices[:] for p in o.data.polygons]); wn = fbm(P, .16, seed + 9); d = amp * (np.abs(fbm(P + .05 * wn[:, None], size, seed)) * 2.4 - .5)
    for c, ax, w, st, a in J:
        q = P - ck.arr(c); ax = ck.unit(ck.arr(ax)); s = q @ ax; rr = np.linalg.norm(q - s[:, None] * ax, axis=1); w_ = np.exp(-(s / w) ** 2) * (rr < .19); ph = s / st + .55 * fbm(P, .07, seed + 3) + .25 * fbm(P, .03, seed + 5); d = d + a * w_ * (1.6 * np.abs(2 * (ph - np.floor(ph)) - 1) ** 1.5 - .6)
    P = P + N * d[:, None].astype(np.float32); P = ck.relax(P, E, 1, .35); bpy.data.objects.remove(o); w = M; M.append(Matrix())
    if callable(m):
        c = P[F].mean(1); mm = np.array([m(q) for q in c]); [add(P, [list(map(int, f)) for f in F[mm == k]], k) for k in dict.fromkeys(mm)]
    else: add(P, F.tolist(), m)
    M.pop(); return BVHTree.FromPolygons([V(p) for p in P.astype(float)], F.tolist())
def ribbon(bv, pts, w, t=.006, m="pad", k=8, off=.001, ref=None):
    """몸 겉에 붙는 띠. pts = 세계 좌표 어림점(가장 가까운 겉면으로 붙인다)."""
    C, _ = ck.spline([tuple(p) for p in pts], [1.] * len(pts), k); H = [bv.find_nearest(V(p)) for p in C]; Q = np.array([h[0] for h in H], float); N = np.array([h[1] for h in H], float); N = ck.unit(ck.relax(N.astype(np.float32), np.array([(i, i + 1) for i in range(len(N) - 1)]), 4)).astype(float); Q = ck.relax(Q.astype(np.float32), np.array([(i, i + 1) for i in range(len(Q) - 1)]), 2).astype(float); U = ck.unit(np.gradient(Q, axis=0)).astype(float); S = ck.unit(np.cross(N, U)).astype(float); L = []
    for q, n, s in zip(Q, N, S):
        e = []
        for a in (-1, 1): h = bv.find_nearest(V(q + s * a * w / 2)); e.append(np.array(h[0], float) + n * off)
        L.append([e[0], e[1], e[1] + n * t, (e[0] + e[1]) / 2 + n * t * 1.4, e[0] + n * t])
    with world(Matrix()): loft(L, m, .0015)
def around(bv, c, ax, w, t=.006, m="pad", R=.4, a0=0, a1=360, n=28, off=.002, ref=(1, 0, 0)):
    """축 둘레를 도는 띠."""
    X = frame(c, ax, ref); L = []; full = a1 - a0 >= 360
    for a in np.linspace(rad(a0), rad(a1), n, endpoint=not full):
        d = (X.to_3x3() @ V((cos(a), sin(a), 0))); z = X.to_3x3() @ V((0, 0, 1)); r = []
        for s in (-1, 1): h = bv.ray_cast(V(c) + z * s * w / 2, d); r.append(np.array((V(c) + d * .1) if h[0] is None or (h[0] - V(c)).length > R else h[0], float))
        d = np.array(d); q = max((r[0] - np.array(c)) @ d, (r[1] - np.array(c)) @ d); z = np.array(z); e = [np.array(c) + d * (q + off) + z * s * w / 2 for s in (-1, 1)]; L.append([e[0] - d * .012, e[1] - d * .012, e[1] + d * t, e[0] + d * t])
    if full: L.append(L[0])
    with world(Matrix()): loft(L, m, .0015, not full)
def patch(bv, c, n, up, w, h, t=.012, m="canvas2", b=.004, k=5):
    """몸 겉에 붙는 네모판(주머니, 무릎 받침)."""
    X = frame(c, n, V(up).cross(V(n))); R = X.to_3x3(); O, I = [], []
    for j in range(k):
        for i in range(k):
            p = X @ V(((i / (k - 1) - .5) * w, (j / (k - 1) - .5) * h, .2)); q = bv.ray_cast(p, -(R @ V((0, 0, 1)))); q = q[0] if q[0] is not None else X @ V(((i / (k - 1) - .5) * w, (j / (k - 1) - .5) * h, -.02)); nn = R @ V((0, 0, 1)); O.append(q + nn * t); I.append(q - nn * .006)
    F = []; o = k * k
    for j in range(k - 1):
        for i in range(k - 1): q = (j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i); F += [q, tuple(x + o for x in q[::-1])]
    ed = [i for i in range(k)] + [j * k + k - 1 for j in range(1, k)] + [(k - 1) * k + i for i in range(k - 2, -1, -1)] + [j * k for j in range(k - 2, 0, -1)]; F += [(ed[i], ed[(i + 1) % len(ed)], ed[(i + 1) % len(ed)] + o, ed[i] + o) for i in range(len(ed))]
    with world(Matrix()): mesh_(O + I, F, m, b)
def hand(X, sc=1., m="leather", curl=26, plate=None, th=1.):
    """장갑 손. X = 손목 틀(손가락 -Z, 손바닥 안쪽 -Y, 엄지 앞 +X). th = 두께."""
    b = ck.Body(.0034); u = lambda *p: tuple(X @ V([q * sc for q in p])); r = .0112 * sc * th
    b.tube([u(0, 0, .035), u(0, 0, -.01), u(.002, 0, -.05), u(.002, -.002, -.088)], [(.031 * sc * th, .026 * sc * th), (.036 * sc, .022 * sc * th), (.043 * sc, .018 * sc * th), (.041 * sc, .016 * sc * th)], .012, up=tuple(X.to_3x3() @ V((0, 1, 0)))); K = []
    for x, l, c in ((.031, .074, .9), (.0105, .082, 1), (-.0105, .077, 1.1), (-.031, .062, 1.25)):
        p = V((x, 0, -.090)); P = [p.copy()]; a = 0
        for s, q in ((.44, .8), (.31, 1.3), (.25, 1.0)): a += rad(curl * c * q); p = p + V((x * .06, -sin(a), -cos(a))) * l * s; P.append(p.copy())
        b.tube([u(*q) for q in P], [r * 1.06, r, r * .96, r * .84], .006, n=4); K.append(P)
    b.tube([u(.022, -.006, -.022), u(.050, -.020, -.050), u(.060, -.034, -.082), u(.058, -.044, -.106)], [r * 1.5, r * 1.2, r * 1.08, r * .92], .014, n=4); bv = cloth(b, m, amp=.0012, size=.03)
    if plate:
        with world(X @ Matrix.Scale(sc, 4), GRP[-1]):
            y = .023 * th; loft([sec(z, -w, w, y - .004, y + .010, (.006, .004)) for z, w in ((-.012, .030), (-.045, .038), (-.080, .040))], plate, .002); [bolt((x, y + .010, -.028), (0, 1, 0), .004) for x in (-.02, .02)]
            for P in K:
                for i in (0, 1): a, c = P[i], P[i + 1]; o = V((0, 1, 0)); d = (c - a).normalized(); o = (o - d * o.dot(d)).normalized() * .0125 * th; cyl_ = a.lerp(c, .5) + o; box(cyl_, (.0165, .007, (c - a).length * .72), plate, .002, (frame((0, 0, 0), -d, (1, 0, 0))))
    return bv
def head(X, turn=0):
    """헬멧 안의 사람 얼굴: 눈을 뜬 사람, 통신 두건. X = 머리 가운데 틀. 1 = 10cm로 빚는다."""
    b = ck.Body(.026); b.ball((-.10, 0, .20), (.98, .78, .94), .02); b.ball((.20, 0, -.42), (.68, .63, .76), .30); b.ball((.66, 0, -.94), (.21, .27, .18), .20); b.tube([(.08, .55, -.40), (.50, .36, -.88)], [.15, .14], .2, sym=True); b.tube([(.86, 0, .22), (.985, 0, .0), (1.05, 0, -.22)], [.080, .092, .112], .10); b.ball((.92, .115, -.27), (.10, .078, .075), .05, sym=True)
    b.tube([(.87, .10, .27), (.83, .36, .31), (.62, .60, .22)], [.09, .09, .07], .14, sym=True); b.ball((.63, .46, -.17), (.20, .19, .16), .22, sym=True); b.ball((.93, .31, .04), (.16, .20, .12), .12, sym=True, cut=True); b.ball((.735, .31, .035), (.165, .185, .145), .03, sym=True); b.ball((.93, .31, .030), (.13, .130, .055), .015, sym=True, cut=True)
    b.tube([(.84, .17, -.625), (.905, .05, -.585), (.905, -.05, -.585), (.84, -.17, -.625)], [.045, .062, .062, .045], .05); b.tube([(.84, .15, -.665), (.89, 0, -.685), (.84, -.15, -.665)], [.048, .068, .048], .05); b.tube([(.87, .19, -.640), (.955, 0, -.632), (.87, -.19, -.640)], [.012, .013, .012], .02, cut=True); b.tube([(-.10, 0, -.3), (-.20, 0, -1.7)], [.60, .64], .25)
    P, F = b.grid(b.h); o = ck.obj("h", P, F, "skin"); P = ck.relax(np.asarray(P, np.float32), ck.edges(o), 2); ck.setP(o, P); N = ck.getN(o.data); F = np.array([p.vertices[:] for p in o.data.polygons]); bpy.data.objects.remove(o); ov = (P[:, 1] / .64) ** 2 + ((P[:, 2] + .16) / .86) ** 2 + 9 * (P[:, 0] < .10); P = P + N * np.where(ov < 1, 0, .07 + .02 * fbm(P, .4, 4))[:, None]; k = ov[F].mean(1) < 1.02
    hv = BVHTree.FromPolygons([V(p) for p in P.astype(float)], F.tolist()); ray = lambda y, z, o_=.0: (lambda h: h[0] + V((o_, 0, 0)) if h[0] is not None else V((.3, y, z)))(hv.ray_cast(V((3, y, z)), V((-1, 0, 0))))
    with world(X @ RZ(turn) @ Matrix.Scale(.1, 4), "head"):
        add(P, F[k].tolist(), "skin"); add(P, F[~k].tolist(), "cap")
        for s in (-1, 1):
            with fr(T(.735, s * .31, .030)): lathe([(.137 * sin(t), -.137 * cos(t)) for t in np.linspace(.05, pi - .05, 14)], "eyew", 20)
            with fr(T(.735, s * .31, .030) @ RY(90)): lathe([(.062, .118), (.060, .130), (.02, .142)], "iris", 16)
            tube([ray(s * y, z, .012) for y, z in ((.14, .20), (.28, .262), (.42, .25), (.56, .17))], .034, "hair", 6, fit=False); tube([ray(s * y, z, .004) for y, z in ((.17, .055), (.25, .095), (.34, .098), (.45, .050))], .012, "hair", 5, fit=False)
            with fr(T(-.05, s * .80, -.05) @ RX(-90 * s)): lathe([(.30, -.06), (.32, .06), (.24, .16), (.10, .18)], "pad", 20)
        tube([(.10, .90, -.12), (.55, .82, -.52), (.92, .42, -.76), (1.0, .22, -.74)], .026, "dark", 8, fit=False); cyl((1.0, .24, -.74), (.99, .10, -.72), .055, n=10, m="pad")
        rim = [ray(.62 * cos(t), -.16 + .84 * sin(t)) for t in np.arange(30) * 2 * pi / 30]; tube(rim + rim[:1], .05, "pad", 8, k=2, fit=False)

# ---------- 뼈 틀 ----------
def rig(hy, L1, L2, ank, tz, sh, A1, A2, head_, pose=None):
    """서 있는 자세의 틀. hy 엉덩이 반폭, L1 L2 허벅지·정강이, ank 발목 높이, tz 몸통이 도는 자리, sh 어깨(몸통 좌표), A1 A2 팔, head_ 머리 가운데(몸통 좌표)."""
    p = dict(hip=(8, 8), knee=(12, 12), abd=(5, 5), toe=(9, 9), arm=(6, 6), out=(12, 12), tw=(20, 20), elbow=(30, 30), wrist=(0, 0), lean=0, sit=0); p.update(pose or {}); F = {}; loc = {}
    for i, s in enumerate("LR"):
        S = Matrix() if s == "L" else FLIP; th = S @ T(0, hy, 0) @ RZ(p["toe"][i]) @ RX(p["abd"][i]) @ RY(-p["hip"][i]); sn = th @ T(0, 0, -L1) @ RY(p["knee"][i]); loc[s] = (th, sn, sn @ V((0, 0, -L2)))
    z = ank - min(loc[s][2].z for s in "LR"); PZ = T(0, 0, z); F["pelvis"] = PZ; F["torso"] = PZ @ T(0, 0, tz) @ RY(p["lean"]) @ T(0, 0, -tz)
    for i, s in enumerate("LR"):
        S = Matrix() if s == "L" else FLIP; th, sn, an = loc[s]; F["thigh" + s] = PZ @ th; F["shin" + s] = PZ @ sn; F["knee" + s] = PZ @ th @ T(0, 0, -L1) @ RY(p["knee"][i] / 2); up = max(0, an.z + z - ank); F["foot" + s] = T(*(PZ @ an)) @ S @ RZ(p["toe"][i]) @ RY(p.get("heel", (0, 0))[i])
        u = F["torso"] @ S @ T(*sh) @ RY(-p["arm"][i]) @ RX(p["out"][i]) @ RZ(-p["tw"][i]); f = u @ T(0, 0, -A1) @ RY(-p["elbow"][i]); F["up" + s] = u; F["fore" + s] = f; F["elb" + s] = u @ T(0, 0, -A1) @ RY(-p["elbow"][i] / 2); F["hand" + s] = f @ T(0, 0, -A2) @ RX(-p["wrist"][i]); F["cap" + s] = F["torso"] @ S @ T(*sh) @ RY(-p["arm"][i] / 2) @ RX(p["out"][i] / 2)
    F["head"] = F["torso"] @ T(*head_); return F
def j(F, n, *p): return tuple(F[n] @ V(p))
POSES = dict(stand={}, sit=dict(hip=(88, 88), knee=(88, 88), abd=(7, 7), arm=(12, 12), elbow=(70, 70), lean=0), step=dict(hip=(42, -14), knee=(52, 30), abd=(3, 3), arm=(-18, 26), elbow=(38, 62), heel=(0, 22), lean=5), kneel=dict(hip=(95, 5), knee=(100, 92), abd=(8, 6), arm=(30, 30), elbow=(70, 70), heel=(0, 80), lean=12))
def limbs(b, F, L1, L2, A1, A2, leg, arm, sleeve=1.):
    for s in "LR":
        t, k, u, f = "thigh" + s, "shin" + s, "up" + s, "fore" + s; b.tube([j(F, t, 0, -.01, .03), j(F, t, 0, 0, -L1 * .35), j(F, t, 0, 0, -L1 * .75), j(F, t, 0, 0, -L1), j(F, k, -.008, 0, -L2 * .30), j(F, k, 0, 0, -L2 * .75), j(F, k, 0, 0, -L2 * 1.0)], leg, .04, up=tuple(F[t].to_3x3() @ V((1, 0, 0)))); b.tube([j(F, u, 0, -.03, .01), j(F, u, 0, 0, -A1 * .3), j(F, u, 0, 0, -A1 * .8), j(F, u, 0, 0, -A1), j(F, f, 0, 0, -A2 * .3), j(F, f, 0, 0, -A2 * .9)], arm, .035)
def creases(F, L1, L2, A1, A2, a=.007, st=.034):
    J = []
    for s in "LR": J += [(j(F, "knee" + s, -.02, 0, 0), F["knee" + s].to_3x3() @ V((0, 0, 1)), .085, st, a), (j(F, "elb" + s, 0, 0, 0), F["elb" + s].to_3x3() @ V((0, 0, 1)), .065, st * .8, a * .9), (j(F, "shin" + s, 0, 0, -L2 * .88), F["shin" + s].to_3x3() @ V((0, 0, 1)), .06, st * .8, a), (j(F, "thigh" + s, 0, 0, -.03), F["thigh" + s].to_3x3() @ V((.35, .25, 1)), .07, st * 1.1, a * .8), (j(F, "fore" + s, 0, 0, -A2 * .85), F["fore" + s].to_3x3() @ V((0, 0, 1)), .045, st * .7, a * .7)]
    return J
def battery(h=.42, r=.085, m="paint2", win=True):
    """소형 핵융합 배터리: 압력 원통, 감긴 코일 테, 방열 핀, 청백색 확인창. 틀: Z 위, 뒤쪽 = -X. 가운데 0."""
    lathe([(r * .55, -h / 2 - .03), (r * .85, -h / 2), (r, -h / 2 + .02), (r, h / 2 - .02), (r * .85, h / 2), (r * .55, h / 2 + .03)], m, 28)
    for z in (-h * .36, h * .36): lathe([(r * 1.0, z - .022), (r * 1.13, z - .018), (r * 1.13, z + .018), (r * 1.0, z + .022)], "gun", 28, close=True); [bolt((-r * 1.12 * cos(t), r * 1.12 * sin(t), z), (-cos(t), sin(t), 0), .006) for t in np.linspace(-1.3, 1.3, 5)]
    for i in range(7): z = -h * .22 + h * .44 * i / 6; lathe([(r, z - .006), (r * 1.10, z - .005), (r * 1.10, z + .005), (r, z + .006)], "copper" if i % 2 else "dark", 28, close=True)
    if win: box((-r * 1.02, 0, 0), (.05, .034, h * .40), "gun", .004); box((-r * 1.02 - .024, 0, 0), (.006, .016, h * .32), "EmitCoil", .001)
    lathe([(r * .42, h / 2 + .02), (r * .42, h / 2 + .055), (r * .30, h / 2 + .06)], "orange", 6)
def seat_glass(L, r0, r1, sides, m="Visor", t=.006, off=.012):
    """유리: 판 하나로 얇게."""
    Q = [at_row(L, r) for r in [r0] + [i for i in range(len(L)) if r0 < i < r1] + [r1]]; C = [s % 8 for s in sides] + [(sides[-1] + 1) % 8]; c = np.mean([q.mean(0) for q in Q], 0); A = np.array([[q[k] for k in C] for q in Q]); d = A - c; d[..., 2] = 0; A = A + ck.unit(d) * off; n = len(C); add(A.reshape(-1, 3), [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(len(Q) - 1) for k in range(n - 1)], m)
sk.PAL.update(chrome=((158, 156, 148), .24, .9, 0, .35))
SIDES = (("L", 1), ("R", -1)); Z3 = lambda F, n: F[n].to_3x3() @ V((0, 0, 1))
def helmet(L, g0, g1, m="paint", glass=(7, 0, 1), t=.018, face=.0):
    """각진 헬멧: L = 8각 고리 줄. g0~g1 줄이 앞 유리. 나머지는 두꺼운 철판."""
    n = len(L) - 1; bk = (2, 3, 4, 5, 6); wrap(L, 0, n - .02, (3, 4, 5), t, m, .004, 0, .006); wrap(L, 0, g0, (7, 0, 1), t * 1.5, "gun", -.002, 0, .006); wrap(L, g1, n - .02, (7, 0, 1), t * 1.7, m, -.004, 0, .006)
    wrap(L, 0, n - .02, (2,), t, m, .002, 0, .006); wrap(L, 0, n - .02, (6,), t, m, .002, 0, .006); T_ = [at_row(L, n - .05), at_row(L, n)]; c = T_[1].mean(0); loft([T_[0] + (T_[0] - T_[0].mean(0)) * .10, T_[1] + (T_[1] - c) * .06 + (0, 0, t), c + (T_[1] - c) * .55 + (0, 0, t * 1.7)], m, .005); seat_glass(L, g0, g1, glass)
    a, b = at_row(L, g0), at_row(L, g1)
    for k in (0, 1, 7, 2): bar(a[k] + (0, 0, -.004), b[k] + (0, 0, .004), .009, "gun", False)
    A_ = np.concatenate([q[[2, 3, 4, 5, 6, 7]] * (.94, .94, 1) for q in (at_row(L, .1), at_row(L, n * .5), at_row(L, n - .1))]); add(A_, [(i * 6 + k, i * 6 + k + 1, i * 6 + k + 7, i * 6 + k + 6) for i in range(2) for k in range(5)], "pad")
    p = (at_row(L, g1)[0] + at_row(L, g1)[1]) / 2; box((p[0] - .030, 0, p[2] + .008), (.020, .13, .008), "EmitFace", 0)

# ====================================================== A 입는 틀형 ======================================================
def suit_A(pose=None):
    """작업복 입은 사람 + 바깥 유압 골격. 사람 몸은 바닥에서 5cm 뜬다(발판 두께)."""
    hy, L1, L2, ank, tz, A1, A2 = .105, .435, .39, .160, .08, .29, .262; F = rig(hy, L1, L2, ank, tz, (-.01, .235, .575), A1, A2, (.012, 0, .775), pose); X = F["torso"]
    # ----- 사람: 두꺼운 작업복 바지와 윗옷
    b = ck.Body(.0068); limbs(b, F, L1, L2, A1, A2, [(.105, .115), (.103, .108), (.086, .090), (.080, .084), (.086, .086), (.082, .080), (.084, .080)], [(.082, .085), (.080, .080), (.070, .070), (.064, .064), (.068, .066), (.058, .056)]); q = lambda *p: j(F, "torso", *p); up = tuple(X.to_3x3() @ V((1, 0, 0)))
    b.tube([j(F, "pelvis", .0, 0, -.05), j(F, "pelvis", 0, 0, .06), q(.005, 0, .20), q(.005, 0, .36), q(-.005, 0, .50), q(-.012, 0, .60)], [(.170, .125), (.185, .135), (.182, .135), (.205, .150), (.215, .150), (.150, .105)], .05, up=up); b.tube([q(-.015, 0, .56), q(-.012, 0, .68)], [.085, .075], .04); [b.tube([q(-.015, s * .06, .635), q(-.012, s * .225, .585)], [.060, .078], .05) for _, s in SIDES]; b.ball(q(.07, 0, .18), (.09, .13, .11), .05); [b.ball(j(F, "pelvis", -.06, s * .07, -.03), (.09, .09, .10), .04) for _, s in SIDES]
    zc = (X @ V((0, 0, .10))).z; J = creases(F, L1, L2, A1, A2) + [(q(0, 0, .17), Z3(F, "torso"), .10, .045, .006)]; lim = X.inverted(); fi = {s: F["fore" + s].inverted() for s in "LR"}; ui = {s: F["up" + s].inverted() for s in "LR"}
    def m(p): l = lim @ V(p); return "canvas" if l.z > .105 or any((lambda c: -.31 < c.z < .06 and abs(c.x) < .1 and abs(c.y) < .1)(ui[s] @ V(p)) or (lambda c: -.3 < c.z < .06 and abs(c.x) < .1 and abs(c.y) < .1)(fi[s] @ V(p)) for s in "LR") else "canvas2"
    bv = cloth(b, m, J, .0075, .12)
    for s, sg in SIDES:                                                                      # 반사 띠, 무릎 받침, 허벅지 주머니, 어깨 덧댐
        k, t, f, u = "shin" + s, "thigh" + s, "fore" + s, "up" + s; around(bv, j(F, f, 0, 0, -.225), Z3(F, f), .036, .004, "tape", R=.10); around(bv, j(F, k, 0, 0, -.265), Z3(F, k), .034, .004, "tape", R=.115)
        K = F["knee" + s].to_3x3(); patch(bv, j(F, "knee" + s, 0, 0, -.01), K @ V((1, 0, 0)), K @ V((0, 0, 1)), .135, .19, .016, "pad", .006); patch(bv, j(F, "knee" + s, 0, 0, -.01), K @ V((1, 0, 0)), K @ V((0, 0, 1)), .10, .12, .027, "gun", .006); H = F[t].to_3x3(); patch(bv, j(F, t, .02, 0, -.20), H @ V((.9, .55, 0)), H @ V((0, 0, 1)), .10, .13, .020, "canvas2", .006)
    [ribbon(bv, [q(.13, s * .09, .12), q(.18, s * .10, .30), q(.17, s * .115, .46), q(.08, s * .12, .62), q(-.08, s * .11, .62), q(-.17, s * .09, .46)], .052, .008, "pad") for _, s in SIDES]; ribbon(bv, [q(.18, 0, .10), q(.19, 0, .26), q(.18, 0, .42), q(.13, 0, .56)], .042, .006, "canvas2")
    XR = X.to_3x3(); [(patch(bv, q(.15, sg * .155, .43), XR @ V((1, sg * .30, .05)), XR @ V((0, 0, 1)), .105, .12, .014, "canvas2", .006), patch(bv, q(.15, sg * .155, .475), XR @ V((1, sg * .30, .05)), XR @ V((0, 0, 1)), .110, .040, .020, "canvas", .005), patch(bv, q(-.01, sg * .13, .64), XR @ V((.05, sg * .30, 1)), XR @ V((1, 0, 0)), .12, .19, .018, "pad", .008)) for _, sg in SIDES]; tube([q(.10 * cos(t) - .012, .112 * sin(t), .615 + .012 * cos(t)) for t in np.linspace(0, 2 * pi, 17)], .032, "canvas2", 10, k=2, fit=False); around(bv, q(0, 0, .33), Z3(F, "torso"), .045, .004, "tape", R=.235, a0=62, a1=298)
    head(F["head"] @ RZ(-6))
    for s, _ in SIDES: hand(F["hand" + s], 1.10, "glove", 24, "orange" if s == "R" else "gun", 1.16)
    # ----- 장화와 발판
    for s, sg in SIDES:
        with world(F["foot" + s], "foot" + s):
            z0 = -ank; loft(S8([(z0 + .045, -.105, .180, -.050, .056, .03), (z0 + .085, -.108, .182, -.052, .058, .035), (z0 + .120, -.105, .120, -.050, .054, .03), (z0 + .165, -.090, .070, -.052, .054, .03), (z0 + .26, -.085, .070, -.056, .058, .03)]), "leather", .010); [tube([(x, -.045, z), (x + .015, 0, z + .018), (x, .050, z)], .0055, "pad", 6, fit=False) for x, z in ((.10, z0 + .128), (.075, z0 + .152), (.066, z0 + .185), (.066, z0 + .215))]
            sole = [(-.135, .012), (-.12, 0), (.17, 0), (.225, .030), (.225, .048), (-.135, .048)]; ext([(x, z + z0) for x, z in sole], "y", -.068, .078, "gun", .005); [box((x, .005, z0 + .003), (.022, .150, .014), "rubber", .002) for x in np.arange(-.10, .17, .042)]; L = S8([(z0 + .045, .10, .232, -.068, .078, .035), (z0 + .105, .11, .212, -.060, .070, .035)]); wrap(L, 0, 1, (7, 0, 1), .009, "paint2", 0, 0, .005)          # 발판과 발등 굽
            ext([(-.06, z0 + .04), (.06, z0 + .04), (.035, .03), (-.035, .03)], "y", .078, .100, "paint", .004); drum((0, .100, 0), (0, 1, 0), .044, .05, "gun", "paint2", 22, 5); ext([(-.13, z0 + .04), (-.105, z0 + .04), (-.10, z0 + .15), (-.13, z0 + .15)], "y", -.05, .06, "paint2", .004); bar((.02, .085, z0 + .07), (.13, .085, z0 + .07), .008, "steel")
    # ----- 다리 골격: 바깥 상자 거더, 구동기, 실린더, 띠
    oy = .150
    for s, sg in SIDES:
        with world(F["thigh" + s], "thigh" + s):
            G = [(-.040, -.015), (.040, -.015), (.040, -L1 + .10), (.026, -L1 + .03), (-.026, -L1 + .03), (-.040, -L1 + .10)]; ext(G, "y", oy - .026, oy + .026, "paint", .006); [ext([(-.018, a), (.018, a), (.018, a - .055), (-.018, a - .055)], "y", oy - .028, oy + .0275, "hole", .001) for a in (-.115, -.205)]; ext([(-.030, -.05), (.030, -.05), (.030, -.29), (-.030, -.29)], "y", oy + .026, oy + .030, "paint2", .003); [ext([(-.016, a), (.016, a), (.016, a - .05), (-.016, a - .05)], "y", oy + .024, oy + .0315, "hole", .001) for a in (-.118, -.208)]
            drum((0, oy, 0), (0, 1, 0), .078, .085, "gun", "paint", 30, 8); L = S8([(-.26, -.108, .118, -.100, oy - .02, .045), (-.165, -.114, .124, -.106, oy - .02, .045)]); wrap(L, 0, 1, (0, 1, 2), .012, "paint2", 0, 0, .005, ends=(.75, .9)); wrap(L, .2, .8, (3, 4, 5, 6, 7), .006, "pad", 0, 0, 0, ends=(.9, .2)); piston((-.062, oy + .01, -.045), (-.058, oy + .01, -L1 + .035), .019, .55, "gun")
        with world(F["shin" + s], "shin" + s):
            drum((0, oy, 0), (0, 1, 0), .064, .092, "gun", "orange" if s == "L" else "paint2", 28, 6); ext([(-.034, -.02), (.034, -.02), (.036, -.10), (.026, -L2 + .045), (-.026, -L2 + .045), (-.036, -.10)], "y", oy - .024, oy + .024, "paint", .006); ext([(-.016, -.12), (.016, -.12), (.012, -.22), (-.012, -.22)], "y", oy - .025, oy + .0255, "hole", .001); L = S8([(-.235, -.098, .100, -.088, oy - .02, .04), (-.13, -.104, .104, -.092, oy - .02, .04)]); wrap(L, 0, 1, (0, 1, 2), .011, "paint2", 0, 0, .005, ends=(.7, .9)); wrap(L, .2, .8, (3, 4, 5, 6, 7), .006, "pad", 0, 0, 0, ends=(.9, .2)); piston((.052, oy, -.07), (.044, oy - .02, -L2 + .03), .014, .5, "gun", False)
            drum((0, oy - .035, -L2), (0, 1, 0), .036, .06, "dark", "steel", 20, 4)
        with world(F["pelvis"] @ (Matrix() if sg > 0 else FLIP), "pelvis"):                    # 엉덩이 테: 등에서 옆으로 도는 거더
            ext([(-.225, .02), (-.225, .10), (-.215, .125), (.0, .29), (.055, .29), (.055, .225), (.01, .225), (-.165, .09), (-.165, .02)], "z", .045, .125, "paint", .007); drum((0, hy + oy + .015, 0), (0, 1, 0), .058, .05, "dark", "paint2", 24, 5); ext([(-.045, .06), (.045, .06), (.03, -.02), (-.03, -.02)], "y", hy + oy - .075, hy + oy - .045, "gun", .004)
            with fr(T(.012, .293, .085) @ RX(-90) @ RZ(0)): stripes(.075, .045, 3)
    with world(F["pelvis"], "pelvis"):
        L = S8([(.04, -.155, .150, -.200, .200, .06), (.115, -.155, .152, -.200, .200, .06)]); wrap(L, 0, 1, (7, 0, 1), .014, "pad", 0, 0, 0); box((.168, 0, .078), (.022, .10, .085), "gun", .006); [box((.176, s * .032, .078), (.022, .020, .060), "orange", .004) for s in (-1, 1)]; [box((.150, s * .115, .055), (.05, .072, .105), "canvas2", .010) for s in (-1, 1)]; [box((.177, s * .115, .085), (.012, .074, .045), "canvas", .004) for s in (-1, 1)]
        box((-.20, 0, .085), (.07, .20, .11), "gun", .010)
    # ----- 등뼈, 배터리, 어깨 틀, 머리 위 보호대
    with world(X, "torso"):
        ext([(-.185, .06), (-.235, .06), (-.262, .20), (-.262, .62), (-.225, .70), (-.185, .68), (-.205, .58), (-.205, .20)], "y", -.050, .050, "paint", .007); [box((-.200, 0, z), (.03, .22, .045), "dark", .006) for z in (.22, .36, .50)]; [box((-.182, s * .085, .36), (.022, .06, .34), "pad", .010) for s in (-1, 1)]
        with fr(T(-.345, 0, .385)):
            [ext([(-.09, z), (.085, z), (.085, z + .035), (-.09, z + .035)], "y", -.135, .135, "paint", .007) for z in (-.235, .20)]; [ext([(-.085, -.22), (-.045, -.22), (-.045, .22), (-.085, .22)], "y", s * .118, s * .138, "paint", .005) for s in (-1, 1)]; battery(.36, .088); [bar((-.07, s * .128, -.20), (.07, s * .128, .20), .008, "steel", False) for s in (-1, 1)]
        for _, s in SIDES:                                                                       # 어깨를 넘는 아치
            with fr(Matrix() if s > 0 else FLIP):
                ext([(.03, .60), (.03, .70), (.16, .70), (.30, .665), (.375, .60), (.375, .525), (.325, .525), (.318, .590), (.275, .625), (.15, .655), (.10, .60)], "x", -.225, -.150, "paint", .007); ext([(-.19, .640), (-.19, .690), (.05, .690), (.05, .655)], "y", .30, .355, "paint2", .006)
                with fr(T(-.07, .3275, .691)): stripes(.15, .038, 5)
                drum((-.01, .345, .575), (0, 1, 0), .066, .075, "gun", "paint", 28, 7); tube([(-.30, .11, .28), (-.30, .21, .34), (-.24, .28, .48), (-.13, .335, .50), (-.06, .36, .56)], .012, "rubber", 10, .010); tube([(-.27, .09, .20), (-.20, .16, .14), (-.13, .22, .10)], .011, "rubber", 10, .010)
                tube([(-.215, .085, .66), (-.235, .125, .82), (-.215, .135, .955), (-.12, .135, 1.00), (.05, .130, 1.00), (.135, .115, .985)], .021, "orange", 14, fit=False); cyl((-.215, .085, .63), (-.217, .087, .69), .028, n=16, m="gun")
                with fr(T(.128, .105, .975) @ RY(90)): lamp(.028, .032)
        for x in (-.19, -.04, .125): bar((x, -.133, .985 if x < -.1 else 1.0 if x < .1 else .987), (x, .133, .985 if x < -.1 else 1.0 if x < .1 else .987), .013, "orange", False)
        L = S8([(.625, -.105, .105, -.115, .115, .05), (.665, -.125, .135, -.130, .130, .055)]); loft(L, "gun", .006); lathe([(.150, .655), (.150, .672), (.138, .676)], "steel", 32)          # 목 고리
        with fr(T(.205, 0, .315) @ RY(90) @ RZ(90)): hatch(.115, .085, "paint2", .02)
        with fr(T(.226, 0, .325) @ RY(90) @ RZ(90)): lathe([(.030, 0), (.030, .010), (.020, .016)], "orange", 8)
        [tube([(.215, s * .05, .29), (.235, s * .10, .22), (.20, s * .17, .20), (.05, s * .215, .22), (-.12, s * .20, .24), (-.21, s * .12, .27)], .010, "rubber", 10, .009) for s in (-1, 1)]
    with world(F["torso"] @ T(.012, 0, 0), "head"):
        L = S8([(.672, -.125, .115, -.120, .120, (.06, .055, .05, .05)), (.720, -.135, .150, -.128, .128, (.065, .055, .05, .05)), (.860, -.140, .155, -.130, .130, (.065, .060, .055, .055)), (.915, -.125, .130, -.115, .115, (.05, .05, .05, .05)), (.945, -.085, .080, -.080, .080, .035)]); helmet(L, .75, 2.1); [lathe_at((-.02, s * .140, .800), (0, s, 0), [(.040, 0), (.040, .016), (.028, .022)], "gun") for s in (-1, 1)]; tube([(.11, .09, .69), (.15, .13, .66), (.12, .19, .62), (-.02, .21, .66), (-.15, .15, .62)], .013, "rubber", 10, .010)
    # ----- 팔 골격
    oa = .108
    for s, sg in SIDES:
        with world(F["up" + s], "up" + s):
            ext([(-.030, .02), (.030, .02), (.030, -A1 + .05), (-.030, -A1 + .05)], "y", oa - .020, oa + .022, "paint", .006); ext([(-.013, -.09), (.013, -.09), (.013, -.18), (-.013, -.18)], "y", oa - .022, oa + .0235, "hole", .001); L = S8([(-.205, -.080, .086, -.072, oa - .012, .035), (-.12, -.084, .092, -.076, oa - .012, .035)]); wrap(L, 0, 1, (0, 1, 2), .010, "paint2", 0, 0, .0045, ends=(.7, .9)); wrap(L, .2, .8, (3, 4, 5, 6, 7), .005, "pad", 0, 0, 0, ends=(.9, .2)); drum((0, oa, 0), (0, 1, 0), .050, .058, "dark", "paint2", 24, 5)
        with world(F["fore" + s], "fore" + s):
            drum((0, oa - .004, 0), (0, 1, 0), .050, .070, "gun", "paint", 26, 6); ext([(-.028, -.02), (.028, -.02), (.036, -.09), (.036, -A2 + .02), (-.036, -A2 + .02), (-.036, -.09)], "y", oa - .028, oa + .018, "paint", .006); L = S8([(-A2 + .010, -.078, .078, -.068, oa - .02, .034), (-.09, -.086, .088, -.076, oa - .02, .036)]); wrap(L, 0, 1, (0, 1, 2, 3, 4), .013, "paint2", 0, 0, .005, ends=(.75, .75)); wrap(L, .25, .75, (5, 6, 7), .006, "pad", 0, 0, 0)
            piston((.052, oa + .004, -.035), (.050, oa + .002, -A2 + .03), .012, .5, "gun", False)
            if s == "R":                                                                       # 오른팔: 접힌 유압 집게(손을 비우고 팔뚝 바깥에서 내려온다)
                box((0, oa + .038, -.13), (.062, .040, .15), "gun", .007); [ext([(k * .010, -.20), (k * .036, -.215), (k * .040, -.275), (k * .012, -.325), (k * .008, -.312), (k * .024, -.272), (k * .020, -.232), (k * .006, -.222)], "y", oa + .022, oa + .052, "orange", .003) for k in (-1, 1)]; cyl((0, oa + .015, -.212), (0, oa + .060, -.212), .012, n=12, m="steel")
            else:                                                                               # 왼팔: 작은 권양기와 고리
                cyl((-.036, oa + .046, -.12), (.036, oa + .046, -.12), .030, n=24, m="steel"); [cyl((k * .036, oa + .046, -.12), (k * .046, oa + .046, -.12), .038, n=24, m="gun") for k in (-1, 1)]; [lathe_at((-.030 + i * .0067, oa + .046, -.12), (1, 0, 0), [(.030, -.003), (.0335, 0), (.030, .003)], "dark") for i in range(10)]; tube([(0, oa + .077, -.125), (0, oa + .070, -.19), (0, oa + .055, -.225)], .004, "steel", 6, fit=False); tube([(0, oa + .055, -.225), (.016, oa + .055, -.245), (0, oa + .055, -.268), (-.016, oa + .055, -.252)], .006, "orange", 8, fit=False)
    # ----- 걸린 공구: 왼쪽 엉덩이 지렛대, 오른쪽 충격 렌치
    with world(F["thighR"], "thighR"): tool_wrench(T(-.075, oy + .052, -.15) @ RX(4) @ RZ(180) @ RY(62))
    with world(F["thighL"], "thighL"): tool_bar(T(-.075, oy + .050, -.10) @ RX(3))
    return F, dict(eye=(F["head"] @ V((.08, 0, .003)))[2])
def lathe_at(c, ax, prof, m, n=24, b=.002):
    with fr(frame(c, ax)): lathe(prof, m, n)
def tool_wrench(X):
    """충격 렌치: 손잡이, 몸통, 소켓, 걸쇠."""
    with fr(X): cyl((0, 0, .07), (0, 0, -.06), .028, n=20, m="gun", b=.004); cyl((0, 0, -.06), (0, 0, -.10), .020, .016, 16, "steel"); cyl((0, 0, -.10), (0, 0, -.135), .015, n=6, m="steel"); ext([(-.012, .05), (-.022, .015), (-.125, -.010), (-.130, .030)], "y", -.015, .015, "orange", .005); box((-.128, 0, .010), (.03, .036, .055), "dark", .005); box((0, -.028, 0), (.05, .024, .08), "dark", .005)
def tool_bar(X):
    with fr(X): cyl((0, 0, .10), (0, 0, -.36), .0095, n=8, m="orange"); ext([(-.008, .10), (.010, .10), (.028, .135), (.050, .140), (.050, .150), (.018, .150), (-.008, .115)], "y", -.010, .010, "steel", .002); ext([(-.012, -.355), (.012, -.355), (.007, -.40), (-.009, -.40)], "y", -.004, .004, "steel", .001); [box((0, -.018, z), (.04, .035, .028), "dark", .004) for z in (.02, -.20)]

# ====================================================== B 중장 작업복형 ======================================================
def suit_B(pose=None, role=None):
    """상체가 큰 압력복. 사람은 바닥에서 10cm 뜬다. 등판이 문이다."""
    hy, L1, L2, ank, tz, A1, A2 = .158, .430, .400, .235, .10, .295, .285; SH = (-.005, .375, .575); F = rig(hy, L1, L2, ank, tz, SH, A1, A2, (.040, 0, .795), pose); X = F["torso"]; q = lambda *p: j(F, "torso", *p); R_ = role or ""
    # ----- 두꺼운 압력천(관절만 드러난다)
    b = ck.Body(.0072); limbs(b, F, L1, L2, A1, A2, [(.128, .128), (.124, .126), (.108, .112), (.104, .106), (.108, .108), (.104, .104), (.100, .100)], [(.108, .108), (.104, .104), (.092, .092), (.086, .086), (.088, .088), (.074, .072)]); b.tube([j(F, "pelvis", 0, 0, -.06), j(F, "pelvis", 0, 0, .05), q(0, 0, .16), q(0, 0, .26)], [(.22, .155), (.232, .170), (.225, .178), (.24, .19)], .05, up=tuple(X.to_3x3() @ V((1, 0, 0)))); [b.tube([q(-.005, s * .24, .575), q(-.005, s * .37, .575)], [.10, .11], .03) for _, s in SIDES]
    cloth(b, "canvas2", creases(F, L1, L2, A1, A2, .012, .040) + [(q(0, 0, .13), Z3(F, "torso"), .09, .040, .012)], .004, .12); head(F["head"] @ RZ(-7))
    CH[0] = .62
    # ----- 골반
    with world(F["pelvis"], "pelvis"):
        L = S8([(-.075, -.110, .100, -.085, .085, .035), (-.02, -.150, .140, -.140, .140, .05), (.035, -.190, .185, -.250, .250, .07), (.095, -.190, .185, -.250, .250, .07)]); loft(L, "gun", .008); wrap(L, 1.7, 3, (7, 0, 1), .016, "paint", .004, 0, .006); wrap(L, 1.7, 3, (3, 4, 5), .016, "paint", .004, 0, .006); wrap(L, .1, 1.6, (0,), .018, "paint2", .006, .004, .006); wrap(L, .1, 1.6, (4,), .018, "paint2", .006, .004, .006); box((.207, 0, .060), (.026, .090, .062), "gun", .006); box((.223, 0, .060), (.014, .050, .036), "orange", .004)
        for s in (-1, 1): box((.200, s * .155, .030), (.075, .085, .110), "canvas", .012); box((.236, s * .155, .060), (.014, .088, .050), "canvas2", .005); box((.245, s * .155, .046), (.008, .022, .018), "steel", .002)
        for _, s in SIDES:
            with fr(Matrix() if s > 0 else FLIP): drum((.0, .262, .020), (0, 1, 0), .062, .056, "gun", "paint", 26, 7)
    # ----- 몸통 껍데기
    L = S8([(.175, -.200, .195, -.225, .225, .07), (.235, -.235, .255, -.265, .265, (.10, .09, .07, .07)), (.360, -.250, .315, -.292, .292, (.12, .11, .08, .08)), (.500, -.250, .325, -.300, .300, (.12, .11, .08, .08)), (.610, -.245, .285, -.285, .285, (.12, .11, .08, .08)), (.690, -.225, .215, -.235, .235, (.09, .09, .07, .07))])
    with world(X, "torso"):
        loft(L, "gun", .010); [loft([sec(z, -.200 - d, .195 + d, -.225 - d, .225 + d, .07) for z in (z0, z0 + .020)], m, .004) for z0, d, m in ((.160, .026, "steel"), (.186, .020, "dark"))]          # 허리 이음 고리
        for u, sd in ((.5, 0), (.5, 1), (.5, 7), (.5, 3), (.5, 5), (.3, 2), (.3, 6)):
            with fr(surf(L, sd, u, .35) @ T(0, -.035, .018)): box((0, 0, .004), (.026, .044, .020), "orange" if sd in (1, 7) else "steel", .003)
        wrap(L, 1.15, 2.95, (7, 0, 1), .024, "paint", .010, .006, .009); wrap(L, 3.08, 4.35, (0, 1), .030, "paint2", .006, .004, .009, ends=(.48, 1)); wrap(L, 3.08, 4.35, (7, 0), .030, "paint2", .006, .004, .009, ends=(1, .48)); wrap(L, 1.1, 2.6, (2,), .018, "paint", .008, .006, .008); wrap(L, 1.1, 2.6, (6,), .018, "paint", .008, .006, .008); wrap(L, 1.05, 4.6, (3,), .018, "paint2", .006, .006, .008); wrap(L, 1.05, 4.6, (5,), .018, "paint2", .006, .006, .008)
        with fr(surf(L, 0, .5, 2.05) @ T(0, 0, .024)):                                          # 가슴 조작판
            box((0, 0, .010), (.150, .100, .030), "gun", .006); box((-.028, .012, .026), (.070, .052, .004), "black", .002); [box((-.050 + .015 * k, -.002 + .008 * (k % 3), .029), (.009, .010 + .008 * (k % 3), .002), "EmitCoil" if k < 3 else "EmitAmber", 0) for k in range(4)]; [cyl((.040, y, .022), (.040, y, .040), .011, n=14, m=m) for y, m in ((.028, "orange"), (.0, "steel"), (-.028, "steel"))]; [box((s * .066, 0, .032), (.008, .096, .014), "steel", .002) for s in (-1, 1)]
        with fr(surf(L, 0, .5, 1.42) @ T(0, 0, .024)): stripes(.165, .030, 6)
        for sd, u in ((1, .5), (7, .5)):
            with fr(surf(L, sd, u, 3.65) @ T(0, 0, .030)): latch(.040, .085)
            with fr(surf(L, sd, u, 2.0) @ T(0, 0, .024)): vent(.082, .085, 5)
        for sd in (2, 6):
            with fr(surf(L, sd, .45, 1.85) @ T(0, 0, .018)): grab(.12, .04, .009, "steel")
        # 어깨 틀(요크): 헬멧을 옆과 뒤에서 감싸는 두꺼운 벽
        CH[0] = 1.; Y = S8([(.655, -.220, .240, -.240, .240, (.115, .09, .085, .085)), (.750, -.236, .262, -.250, .250, (.12, .09, .09, .09)), (.850, -.230, .16, -.245, .245, (.05, .05, .085, .085))]); wrap(Y, 0, 2, (2, 3, 4, 5, 6), .036, "paint", 0, 0, .008, .007, ends=(1, 1)) if not R_ == "scout" else wrap(Y, 0, 1, (2, 3, 4, 5, 6), .030, "paint", 0, 0, .008); wrap(Y, 0, .50, (7, 0, 1), .034, "paint2", -.004, 0, .008, .006); wrap(Y, .06, .9 if R_ == "scout" else 1.9, (2, 3, 4, 5, 6), -.012, "pad", .01, .004, 0, .004, base=.0); loft([at_row(Y, 0) * (1.06, 1.06, 1) + (0, 0, z) for z in (-.022, .012)], "gun", .006)
        if R_ != "scout": wrap(Y, 1.70, 2.0, (2, 3, 4, 5, 6), .044, "dark", -.004, 0, .006, .004)
        for s in (-1, 1):
            if R_ != "scout":
                with fr(T(.150, s * .282, .800) @ RY(90)): lamp(.032, .040); box((0, 0, -.035), (.050, .044, .070), "gun", .006)
            with fr(T(-.060, s * .280, .790) @ RX(-90 * s)): grab(.13, .04, .010)
        if R_ not in ("scout", "mech", "pilot"):                                                             # 매다는 틀: 기중기가 옷째로 들어 올리는 고리와 경광등
            tube([(-.262, -.185, .62), (-.290, -.185, .82), (-.285, -.165, 1.02), (-.255, -.10, 1.065), (-.255, .10, 1.065), (-.285, .165, 1.02), (-.290, .185, .82), (-.262, .185, .62)], .019, "orange", 14, fit=False); [box((-.272, s * .185, z), (.050, .060, .045), "gun", .006) for s in (-1, 1) for z in (.68, .84)]; box((-.255, 0, 1.070), (.05, .09, .035), "gun", .006); lathe_at((-.255, 0, 1.105), (1, 0, 0), [(.022, -.009), (.036, -.009), (.036, .009), (.022, .009)], "steel", 24)
            cyl((-.270, .135, 1.055), (-.270, .135, 1.080), .028, n=16, m="dark"); cyl((-.270, .135, 1.080), (-.270, .135, 1.125), .021, n=16, m="EmitAmber", b=.007)
        # 어깨 회전 고리
        for _, s in SIDES:
            with fr(Matrix() if s > 0 else FLIP): lathe_at((-.005, .262, .575), (0, 1, 0), [(.148, 0), (.158, .010), (.158, .036), (.146, .044), (.122, .044)], "paint2", 36); lathe_at((-.005, .300, .575), (0, 1, 0), [(.134, 0), (.140, .008), (.134, .020), (.112, .020)], "steel", 36); [bolt((-.005 + .152 * cos(t), .306, .575 + .152 * sin(t)), (0, 1, 0), .0065) for t in np.arange(12) * pi / 6]
        # 호스: 등에서 가슴으로
        for s in (-1, 1): tube([(-.27, s * .17, .30), (-.20, s * .305, .27), (.05, s * .335, .29), (.22, s * .28, .33), (.315, s * .15, .37)], .0145, "rubber", 12, .012)
        tube([(-.22, .20, .67), (-.10, .275, .715), (.10, .275, .70), (.235, .17, .675), (.27, .13, .64)], .012, "rubber", 10, .010)
        back_door(R_)
    for _, s in SIDES:                                                                              # 허리를 세우는 실린더: 골반 틀에서 등 옆으로
        with world(Matrix(), "torso"): piston(F["pelvis"] @ V((-.150, s * .270, .060)), X @ V((-.175, s * .300, .400)), .026, .5, "orange"); piston(F["pelvis"] @ V((.125, s * .268, .070)), X @ V((.150, s * .300, .330)), .021, .5, "paint2", False)
    with world(X @ T(.018, 0, 0), "head"):
        H = S8([(.660, -.155, .185, -.165, .165, (.100, .080, .06, .06)), (.720, -.170, .225, -.180, .180, (.115, .085, .06, .06)), (.910, -.175, .230, -.182, .182, (.115, .085, .065, .065)), (.975, -.160, .185, -.165, .165, (.090, .075, .06, .06)), (1.015, -.110, .105, -.110, .110, .045)]); helmet(H, .45, 2.12, "paint" if R_ != "medic" else "tape", t=.020); lathe([(.195, .648), (.200, .655), (.200, .672), (.188, .680)], "steel", 40)
        with fr(T(-.02, 0, 1.040)): box((0, 0, 0), (.16, .035, .018), "orange", .005)
        head_role(R_)
    CH[0] = .55
    # ----- 다리
    for s, sg in SIDES:
        with world(F["thigh" + s], "thigh" + s):
            lathe([(.136, -.088), (.143, -.094), (.143, -.112), (.134, -.118), (.12, -.118), (.12, -.088)], "steel", 36, close=True); L = S8([(-L1 + .105, -.112, .118, -.100, .118, .045), (-.24, -.124, .132, -.112, .132, .05), (-.115, -.128, .136, -.112, .138, .052)]); loft(L, "gun", .006); wrap(L, .05, 1.95, (7, 0, 1), .018, "paint", .008, .004, .007); wrap(L, .05, 1.95, (2,), .018, "paint2", .008, .004, .007); wrap(L, .3, 1.8, (3, 4, 5), .012, "paint2", .008, .004, .006)
            with fr(surf(L, 2, .5, 1.1) @ T(0, 0, .018)):
                if s == "L": hatch(.105, .10, "canvas2", .030); box((0, .028, .032), (.108, .040, .012), "canvas", .004); box((0, .008, .038), (.022, .022, .008), "steel", .002)
            drum((0, .128, -L1), (0, 1, 0), .066, .050, "gun", "paint2", 28, 6); piston((.055, .158, -.055), (.050, .158, -L1 + .02), .019, .52, "paint2") if s == "R" else piston((-.055, .158, -.055), (-.050, .158, -L1 + .02), .019, .52, "paint2")
        if s == "R":
            with world(F["thighR"], "thighR"): tool_wrench(T(-.055, .178, -.20) @ RX(3))
        with world(F["knee" + s], "knee" + s):                                                      # 무릎 덮개: 허벅지와 정강이의 가운데 각도로 따라 돈다
            L = S8([(-.080, -.05, .122, -.075, .075, .035), (-.035, -.05, .148, -.092, .092, .04), (.040, -.05, .150, -.094, .094, .04), (.085, -.05, .128, -.078, .078, .035)]); wrap(L, 0, 3, (7, 0, 1), .018, "paint", 0, 0, .006, .006); wrap(L, .7, 2.3, (0,), .028, "pad", .012, 0, 0, .006); [ext([(-.02, -.03), (.115, -.045), (.115, .045), (-.02, .03)], "y", k * .092, k * .104, "gun", .004) for k in (-1, 1)]
        with world(F["shin" + s], "shin" + s):
            L = S8([(-L2 + .055, -.120, .126, -.112, .126, .045), (-.22, -.138, .136, -.120, .136, .052), (-.105, -.120, .124, -.106, .122, .045)]); loft(L, "gun", .006); wrap(L, .05, 1.95, (7, 0, 1), .020, "paint", .008, .004, .007); wrap(L, .05, 1.95, (3, 4, 5), .016, "paint", .008, .004, .007); wrap(L, .05, 1.9, (2,), .016, "paint2", .008, .004, .007); wrap(L, .05, 1.9, (6,), .010, "paint2", .008, .004, .007); lathe([(.112, -.080), (.118, -.086), (.118, -.100), (.110, -.104), (.10, -.104), (.10, -.080)], "steel", 32, close=True)
            with fr(surf(L, 0, .5, .55) @ T(0, 0, .020)): stripes(.13, .034, 4)
            with fr(surf(L, 4, .5, 1.0) @ T(0, 0, .016)): vent(.09, .10, 5)
            with fr(surf(L, 2, .5, 1.05) @ T(0, 0, .016)): latch(.036, .085)
        with world(F["foot" + s], "foot" + s):
            z0 = -ank; L = S8([(z0 + .040, -.165, .245, -.108, .122, (.055, .05, .04, .04)), (z0 + .125, -.168, .240, -.110, .126, (.06, .05, .04, .04)), (z0 + .190, -.150, .155, -.106, .120, .05), (z0 + .255, -.138, .135, -.108, .122, .05)]); loft(L, "gun", .010); loft([sec(z, -.172, .255, -.116, .130, (.06, .055, .04, .04)) for z in (z0 + .012, z0 + .046)], "rubber", .006); [box((x, .007, z0 + .008), (.034, .236, .020), "rubber", .004) for x in np.arange(-.14, .22, .060)]
            wrap(L, .1, 1.15, (7, 0, 1), .018, "steel", 0, 0, .006); wrap(L, .1, 1.7, (3, 4, 5), .016, "paint", .004, 0, .006); wrap(L, 1.12, 1.92, (7, 0, 1), .020, "paint", .004, 0, .006); wrap(L, .1, 1.0, (2,), .012, "paint2", .02, 0, .006); wrap(L, .1, 1.0, (6,), .010, "paint2", .02, 0, .006); lathe([(.124, .012), (.130, .018), (.130, .034), (.12, .040), (.11, .040), (.11, .012)], "steel", 32, close=True)
            drum((0, .128, .0), (0, 1, 0), .046, .036, "gun", "paint2", 22, 5)
    # ----- 팔
    for s, sg in SIDES:
        big = 1.30 if R_ == "guard" else .62 if R_ == "scout" else .5 if R_ == "pilot" else 1.
        with world(F["cap" + s], "cap" + s):                                                         # 어깨 덮개: 팔이 도는 각의 반만 따라간다
            L = S8([(-.115 * big, -.120 * big, .120 * big, .03, .134 * big, .022), (.020, -.146 * big, .146 * big, -.01, .152 * big, .026), (.095, -.142 * big, .142 * big, -.05, .138 * big, .026), (.130 * big, -.118 * big, .118 * big, -.06, .098, .026)]); wrap(L, 0, 3, (1, 2, 3), .022, "paint", 0, 0, .009, .006); T_ = at_row(L, 3); loft([T_, T_ * (.9, .9, 1) + (0, 0, .020)], "paint", .005)
            with fr(surf(L, 2, .5, 1.45) @ T(0, 0, .020)): stripes(.17, .050, 5) if s == "R" else hatch(.20, .085, "orange", .005)
        with world(F["up" + s], "up" + s):
            L = S8([(-A1 + .075, -.096, .100, -.088, .098, .038), (-.115, -.108, .112, -.094, .108, .042)]); loft(L, "gun", .006); wrap(L, 0, 1, (7, 0, 1), .015, "paint2", .006, .002, .006); wrap(L, 0, 1, (3, 4, 5), .012, "paint2", .006, .002, .006); drum((0, .104, -A1), (0, 1, 0), .056, .048, "gun", "paint", 26, 6); piston((-.040, .128, -.090), (-.050, .128, -A1 - .01), .015, .5, "paint2", False)
        with world(F["fore" + s], "fore" + s):
            L = S8([(-A2 + .018, -.092, .094, -.084, .090, .036), (-A2 + .06, -.108, .112, -.094, .104, .042), (-.12, -.110, .114, -.096, .106, .042), (-.060, -.092, .096, -.084, .092, .036)]); loft(L, "gun", .006); wrap(L, 1.05, 2.95, (7, 0, 1), .018, "paint", .006, .003, .006); wrap(L, 1.05, 2.95, (3, 4, 5), .016, "paint", .006, .003, .006); wrap(L, 1.05, 2.6, (2,), .014, "paint2", .006, .003, .006); lathe([(.092, -A2 + .020), (.098, -A2 + .014), (.098, -A2 - .004), (.088, -A2 - .010), (.07, -A2 - .010), (.07, -A2 + .020)], "steel", 32, close=True)
            if s == "L":                                                                             # 왼팔 표시창
                with fr(surf(L, 1, .55, 1.6) @ T(0, 0, .018)): box((0, 0, .010), (.085, .120, .024), "gun", .005); box((0, .006, .022), (.066, .080, .004), "black", .001); [box((-.018 + .012 * k, -.012, .025), (.007, .012 + .012 * (k % 3), .002), "EmitCoil", 0) for k in range(4)]; box((0, -.046, .024), (.05, .010, .006), "orange", .001)
            arm_role(R_, s, L, A2)
        hand(F["hand" + s] @ T(0, 0, -.008), 1.18, "glove", 24, "paint2", 1.24)
    return F, dict(eye=(F["head"] @ V((.08, 0, .003)))[2])
def back_door(R_):
    """등: 몸이 드나드는 문. 왼쪽 경첩, 오른쪽 손잡이. 배터리가 문에 달려 함께 열린다."""
    D = S8([(.215, -.262, .0, -.205, .205, .05), (.635, -.262, .0, -.205, .205, .05)]); wrap(D, 0, 1, (3, 4, 5), .026, "paint", .0, 0, .010, .008); [cyl((-.245, .218, z), (-.245, .218, z + .085), .020, n=16, m="steel") for z in (.24, .38, .52)]; [box((-.262, -.200, z), (.040, .045, .060), "orange", .006) for z in (.27, .57)]
    with fr(T(-.292, -.165, .42) @ RY(-90) @ RZ(90) @ RZ(90)): grab(.16, .045, .010)
    if R_ in ("scout", "pilot"):                                                                       # 작은 배터리
        with fr(T(-.345, 0, .42)): battery(.24, .070); [box((0, 0, z), (.12, .20, .028), "paint", .006) for z in (-.15, .15)]
    else:
        with fr(T(-.385, 0, .425)):
            [ext([(-.095, z), (.085, z), (.105, z + .022), (.105, z + .046), (-.095, z + .046), (-.110, z + .023)], "y", -.185, .185, "paint", .008) for z in (-.255, .205)]; battery(.36, .098); [ext([(-.095, -.22), (-.050, -.22), (-.050, .22), (-.095, .22)], "y", s * .165, s * .185, "paint", .006) for s in (-1, 1)]
            for s in (-1, 1): cyl((.02, s * .140, -.185), (.02, s * .140, .150), .040, n=20, m="paint2", b=.010); cyl((.02, s * .140, .150), (.02, s * .140, .185), .015, n=10, m="steel"); [lathe_at((.02, s * .140, z), (0, 0, 1), [(.040, 0), (.044, .002), (.044, .014), (.040, .016)], "dark", 20) for z in (-.12, .06)]
            with fr(T(-.112, 0, .228) @ RY(-90) @ RZ(90)): stripes(.26, .030, 8)
            tube([(-.03, -.10, .235), (-.05, -.10, .29), (.06, -.13, .30), (.10, -.16, .25)], .013, "rubber", 10, .011); tube([(-.03, .10, .235), (-.05, .10, .29), (.06, .13, .30), (.10, .16, .25)], .013, "rubber", 10, .011)
    if R_ == "mech":                                                                                    # 정비: 어깨 너머 작은 기중기 팔 + 공구 상자
        cyl((-.40, -.24, .60), (-.40, -.24, .84), .048, n=18, m="gun"); drum((-.40, -.24, .88), (0, 1, 0), .075, .10, "gun", "orange", 26, 6); ext([(-.44, .86), (-.36, .86), (-.16, 1.36), (-.18, 1.43), (-.24, 1.41)], "y", -.275, -.205, "paint", .007); drum((-.20, -.24, 1.38), (0, 1, 0), .058, .10, "gun", "paint", 22, 5); ext([(-.22, 1.42), (-.20, 1.34), (.40, 1.19), (.42, 1.25)], "y", -.270, -.210, "paint", .007); piston((-.35, -.24, .94), (.06, -.24, 1.29), .024, .5, "gun", False); cyl((.38, -.24, 1.22), (.38, -.24, 1.04), .014, n=10); tube([(.38, -.24, 1.04), (.43, -.24, .98), (.38, -.24, .92), (.33, -.24, .97)], .017, "orange", 8, fit=False); box((-.40, .02, .76), (.17, .34, .13), "orange", .010); box((-.40, .02, .83), (.05, .16, .03), "dark", .008)
    if R_ == "medic":                                                                                   # 의무: 접힌 들것과 구급 상자
        for s in (-1, 1): cyl((-.545, s * .20, .05), (-.545, s * .20, 1.55), .017, n=12, m="steel"); [cyl((-.545, s * .20, z), (-.545, s * .20, z + .12), .025, n=12, m="rubber") for z in (.04, 1.45)]
        [box((-.545, 0, z), (.020, .385, .235), "tape", .006) for z in (.20, .45, .70, .95, 1.20)]; box((-.40, 0, .79), (.19, .42, .20), "tape", .014); [box(c, s_, "orange", .002) for c, s_ in (((-.40, .213, .79), (.05, .008, .13)), ((-.40, .213, .79), (.13, .008, .05)), ((-.40, -.213, .79), (.05, .008, .13)), ((-.40, -.213, .79), (.13, .008, .05)))]
    if R_ == "mine":                                                                                    # 채광: 광석 통
        ext([(-.30, .66), (-.30, 1.02), (-.62, 1.10), (-.66, .74), (-.58, .66)], "y", -.27, .27, "paint", .012); ext([(-.33, 1.0), (-.33, 1.032), (-.62, 1.112), (-.62, 1.08)], "y", -.24, .24, "hole", .004); [ck_rock((-.40 - .11 * (k % 3), -.16 + .08 * k, 1.05 + .02 * (k % 3)), .065) for k in range(5)]; [box((-.47, s * .275, .88), (.05, .02, .30), "gun", .004) for s in (-1, 1)]
    if R_ == "scout":                                                                                   # 정찰: 긴 안테나 둘, 접시, 감지 기둥
        tube([(-.32, .19, .55), (-.38, .22, .95), (-.55, .27, 1.55)], .010, "dark", 8, fit=False); tube([(-.32, -.13, .55), (-.33, -.14, .85), (-.40, -.15, 1.12)], .006, "dark", 8, fit=False); cyl((-.33, -.22, .58), (-.33, -.22, 1.16), .020, n=12, m="gun"); lathe_at((-.30, -.22, 1.20), (.6, -.35, .55), [(.02, 0), (.13, .016), (.20, .065), (.194, .070), (.12, .026), (.02, .012)], "paint", 28); box((-.36, 0, .13), (.16, .40, .12), "canvas", .030)
    if R_ == "pilot":                                                                                    # 조종: 좌석에 꽂는 등 연결구와 낙하산
        box((-.40, 0, .42), (.16, .30, .34), "canvas", .035); [box((-.48, s * .10, .42), (.02, .035, .36), "pad", .004) for s in (-1, 1)]; [tube([(-.36, s * .14, .60), (-.40, s * .26, .85), (-.26, s * .37, 1.02), (-.08, s * .32, .98), (-.02, s * .20, .84)], .032, "rubber", 14, .020) for s in (-1, 1)]; [cyl((-.30, s * .20, .19), (-.40, s * .20, .13), .030, n=16, m="orange") for s in (-1, 1)]
    if R_ == "guard": ext([(-.30, .60), (-.52, .60), (-.52, .66), (-.30, .70)], "y", -.20, .20, "gun", .006); [cyl((-.46, y, .35), (-.46, y, 1.16), .018, n=12, m="gun") for y in (-.12,)]; box((-.46, -.12, .72), (.055, .05, .34), "black", .008); ext([(-.50, .40), (-.42, .40), (-.43, .56), (-.49, .56)], "y", -.145, -.095, "black", .006)
def ck_rock(c, r):
    rng = np.random.default_rng(int(abs(c[1]) * 1000)); A = ck.unit(rng.normal(size=(18, 3))) * r * rng.uniform(.8, 1.15, (18, 1)); bm = bmesh.new(); [bm.verts.new(tuple(np.array(c) + p)) for p in A]; bmesh.ops.convex_hull(bm, input=bm.verts); [bm.verts.remove(v) for v in list(bm.verts) if not v.link_faces]; emit(bm, "copper", .004)
def head_role(R_):
    if R_ == "mech": ext([(-.05, .93), (.19, .985), (.245, .955), (.245, .925), (.19, .95), (-.05, .90)], "y", -.17, .17, "dark", .006); [drum((-.03, s * .185, .90), (0, s, 0), .035, .03, "gun", "steel", 18, 4) for s in (-1, 1)]
    if R_ == "mine":
        for y in (-.085, 0, .085):
            with fr(T(.13, y, 1.035) @ RY(80)): lamp(.036, .045)
        box((.10, 0, 1.015), (.08, .28, .03), "gun", .006)
    if R_ == "scout": cyl((-.02, -.185, .90), (-.02, -.185, 1.10), .014, n=12, m="gun"); box((.0, -.185, 1.13), (.09, .055, .065), "gun", .008); cyl((.045, -.185, 1.13), (.065, -.185, 1.13), .020, n=16, m="black")
    if R_ == "pilot": box((.225, 0, .955), (.075, .24, .055), "gun", .012); [cyl((.255, s * .065, .955), (.295, s * .065, .955), .030, n=18, m="gun") for s in (-1, 1)]; [cyl((-.02, s * .165, .83), (-.02, s * .205, .83), .060, n=24, m="orange") for s in (-1, 1)]
    if R_ == "guard": ext([(-.20, .98), (.12, 1.04), (.12, 1.075), (-.02, 1.12), (-.22, 1.07)], "y", -.030, .030, "paint", .006)
def arm_role(R_, s, L, A2):
    if R_ == "mine" and s == "R":                                                                       # 드릴: 손 바깥에 붙어 손은 남는다
        drum((.0, .150, -.12), (0, 1, 0), .075, .10, "gun", "orange", 26, 6); cyl((0, .165, -.10), (0, .165, -.36), .072, .080, 24, "paint", .008); cyl((0, .165, -.36), (0, .165, -.42), .055, n=20, m="gun"); lathe_at((0, .165, -.42), (0, 0, -1), [(.070, 0), (.074, .02), (.050, .12), (.022, .24), (.004, .30)], "steel", 7); [lathe_at((0, .165, -.43 - .055 * k), (0, 0, -1), [(.072 - .013 * k, 0), (.086 - .015 * k, .008), (.070 - .013 * k, .022)], "dark", 9) for k in range(4)]
    if R_ == "mine" and s == "L": ext([(-.11, -.06), (.11, -.06), (.13, -.40), (.06, -.47), (-.06, -.47), (-.13, -.40)], "y", .125, .150, "steel", .006)
    if R_ == "guard" and s == "L": L2_ = [sec(z, -w, w, .150, .150 + .05, (.05, .02, .05, .02)) for z, w in ((-.56, .13), (-.46, .235), (.20, .250), (.36, .19))]; loft(L2_, "paint", .008); loft([np.array(l) + (0, .012, 0) for l in [sec(z, -w, w, .165, .200, (.04, .015, .04, .015)) for z, w in ((-.36, .15), (.18, .17))]], "paint2", .006); box((0, .212, .26), (.22, .012, .045), "Visor", 0); box((0, .125, -.12), (.10, .06, .12), "gun", .006)
    if R_ == "medic" and s == "R": box((.0, .135, -.14), (.13, .055, .16), "tape", .010); box((0, .165, -.14), (.03, .006, .09), "orange", .001); box((0, .165, -.14), (.09, .006, .03), "orange", .001)
    if R_ == "mech" and s == "L": cyl((-.05, .135, -.05), (-.05, .135, -.30), .028, n=16, m="orange"); cyl((-.05, .135, -.30), (-.02, .135, -.37), .009, n=10, m="brass"); cyl((.03, .135, -.06), (.03, .135, -.26), .024, n=16, m="steel")

# ====================================================== C 올라타는 형 ======================================================
def suit_C(pose=None):
    """앞 덮개를 열고 들어가 선다. 사람 발은 정강이 안 발판 위(바닥에서 30cm). 팔은 사람 팔 바깥의 기계 팔이고 사람은 조종대를 쥔다."""
    hy, L1, L2, ank, tz, A1, A2 = .205, .46, .56, .20, .06, .45, .47; F = rig(hy, L1, L2, ank, tz, (-.05, .490, .700), A1, A2, (.10, 0, .875), {**dict(out=(5, 5), elbow=(26, 26), arm=(2, 2), tw=(8, 8), abd=(3, 3), toe=(8, 8), hip=(9, 9), knee=(16, 16)), **(pose or {})}); X = F["torso"]; HO = T(.075, 0, .10); q = lambda *p: tuple(X @ HO @ V(p)); PV = lambda *p: tuple(F["pelvis"] @ HO @ V(p)); up = tuple(X.to_3x3() @ V((1, 0, 0)))
    # ----- 안의 사람: 작업복, 조종대를 쥔 팔, 다리통 속의 다리
    b = ck.Body(.0075); b.tube([PV(0, 0, -.05), PV(0, 0, .06), q(.005, 0, .20), q(.005, 0, .36), q(-.005, 0, .50), q(-.012, 0, .60)], [(.165, .125), (.182, .135), (.180, .135), (.205, .150), (.215, .150), (.150, .105)], .05, up=up); b.tube([q(-.015, 0, .56), q(-.012, 0, .68)], [.085, .075], .04); [b.tube([q(-.015, s * .06, .635), q(-.012, s * .225, .585)], [.060, .078], .05) for _, s in SIDES]; J = [(q(0, 0, .17), Z3(F, "torso"), .10, .045, .006)]; HN = {}
    for s, sg in SIDES:
        t, k = "thigh" + s, "shin" + s; b.tube([PV(0, sg * .11, -.01), j(F, t, 0, -.02, -.16), j(F, t, 0, -.01, -L1 * .9), j(F, k, 0, 0, -.12), j(F, k, 0, 0, -.36)], [.108, .104, .084, .086, .078], .04); sh, el, wr = V((-.01, sg * .235, .570)), V((.005, sg * .262, .310)), V((.235, sg * .175, .435)); b.tube([q(*sh), q(*sh.lerp(el, .5)), q(*el), q(*el.lerp(wr, .5)), q(*wr)], [.080, .074, .064, .064, .054], .035); d = (V(q(*wr)) - V(q(*el))).normalized(); J.append((q(*el), d, .07, .03, .007)); up_ = X.to_3x3() @ V((0, 0, 1)); z = -d; x = (up_ - z * up_.dot(z)).normalized(); y = z.cross(x); HN[s] = Matrix.Translation(V(q(*wr)) + d * .02) @ (Matrix((x, y, z)).transposed().to_4x4() if sg > 0 else Matrix((x, -y, z)).transposed().to_4x4())
    li = X.inverted(); cloth(b, lambda p: "canvas" if (li @ V(p)).z > .205 else "canvas2", J, .0075, .12); head(F["head"] @ RZ(-5)); [hand(HN[s], 1.05, "glove", 42, None, 1.1) for s, _ in SIDES]
    with world(X @ HO, "torso"):
        for s in (-1, 1): tube([(.20, s * .19, .16), (.27, s * .175, .30), (.285, s * .165, .40)], .018, "gun", 12, fit=False); cyl((.285, s * .165, .38), (.280, s * .165, .50), .019, n=14, m="rubber"); cyl((.280, s * .165, .50), (.280, s * .165, .512), .012, n=10, m="orange"); box((.16, s * .24, .245), (.26, .07, .05), "pad", .012)
        for s in (-1, 1): box((.128, s * .085, .47), (.030, .055, .26), "pad", .010, RY(-6)); box((.140, s * .085, .40), (.03, .06, .035), "steel", .004)
        box((.150, 0, .33), (.034, .11, .10), "gun", .010); cyl((.166, 0, .33), (.180, 0, .33), .030, n=20, m="orange"); L = S8([(.625, -.105, .105, -.115, .115, .05), (.665, -.125, .135, -.130, .130, .055)]); loft(L, "gun", .006)
    CH[0] = .7
    # ----- 골반: 다리 사이의 굵은 보
    with world(F["pelvis"], "pelvis"):
        L = S8([(-.11, -.13, .10, -.080, .080, .035), (-.04, -.19, .16, -.120, .120, .05), (.06, -.23, .20, -.215, .215, .07), (.12, -.23, .20, -.215, .215, .07)]); loft(L, "gun", .010); wrap(L, .1, 1.7, (7, 0, 1), .022, "paint", .004, .004, .008); wrap(L, .1, 1.7, (3, 4, 5), .022, "paint", .004, .004, .008)
        with fr(surf(L, 0, .5, 1.45) @ T(0, 0, .022)): stripes(.13, .045, 4)
        for _, s in SIDES:
            with fr(Matrix() if s > 0 else FLIP): cyl((0, .10, 0), (0, .235, 0), .075, n=24, m="gun", b=.006); box((.17, .175, .075), (.09, .08, .06), "gun", .008)
    CH[0] = .9
    # ----- 조종 칸
    L = S8([(.135, -.27, .24, -.250, .250, .08), (.225, -.32, .36, -.325, .325, (.12, .12, .08, .08)), (.455, -.33, .425, -.345, .345, (.15, .13, .08, .08)), (.820, -.33, .400, -.345, .345, (.15, .13, .08, .08)), (1.030, -.31, .300, -.325, .325, (.14, .12, .08, .08)), (1.120, -.25, .170, -.250, .250, (.10, .10, .07, .07))])
    with world(X, "torso"):
        wrap(L, 0, 4.98, (2, 3, 4, 5, 6), .012, "gun", 0, 0, 0, .006); loft([L[0] * (.97, .97, 1), L[0] * (.97, .97, 1) + (0, 0, .03)], "dark", .004); [loft([sec(z, -.25, .22, -.23, .23, .07) for z in (z0, z0 + .022)], m, .004) for z0, m in ((.085, "rubber"), (.110, "steel"))]
        wrap([l * (.95, .95, 1) for l in L], .4, 4.8, (3, 4, 5), -.030, "pad", .02, 0, 0, .010, base=0); [box((-.255, y, z), (.05, .115, .17), "canvas2", .020) for y in (-.07, .07) for z in (.30, .50)]; box((-.235, 0, .79), (.06, .22, .16), "canvas2", .022)
        wrap(L, 1.0, 2.6, (3, 4, 5), .034, "paint", .008, .006, .009, .008); wrap(L, 2.7, 3.95, (3, 4, 5), .030, "paint2", .008, .006, .009, .008); wrap(L, .1, 1.95, (2,), .034, "paint", .010, .006, .009, .008); wrap(L, .1, 1.95, (6,), .034, "paint", .010, .006, .009, .008)
        wrap(L, .08, .95, (7, 0, 1), .030, "gun", .0, .004, .008); wrap(L, 1.03, 2.0, (7, 0, 1), .040, "paint", .004, .002, .011, .009)               # 앞문 아래쪽
        C_ = L[4:]; wrap(L, 4.0, 4.98, (7, 0, 1), .034, "paint", 0, 0, .010); wrap(L, 4.0, 4.98, (2, 3, 4, 5, 6), .032, "paint", 0, 0, .010); c = L[5].mean(0); loft([L[5] * (1.02, 1.05, 1) + (0, 0, -.01), c + (L[5] - c) * (1.03, 1.03, 1) + (0, 0, .028), c + (L[5] - c) * (.72, .72, 1) + (0, 0, .045)], "paint", .008)
        seat_glass(L, 2.05, 4.0, (7, 0, 1), off=.010)
        for k in (0, 1, 2, 7): p, p1, p2 = (at_row(L, r)[k] for r in (2.0, 3.0, 4.05)); tube([p * (1.03, 1.03, 1), p1 * (1.035, 1.035, 1), p2 * (1.04, 1.04, 1)], .020 if k in (2, 7) else .016, "orange" if k in (2, 7) else "gun", 12, k=3, fit=False)       # 굴러도 버티는 기둥
        for r in (2.5,): g = at_row(L, r) * (1.045, 1.045, 1); tube([g[7], g[0], g[1], g[2]], .0125, "gun", 10, k=1, fit=False)
        for k in range(3):                                                                    # 왼쪽 경첩, 오른쪽 걸쇠
            z = (.27, .44, .84)[k]; g = at_row(L, 1 + (z - .225) / .23 if z < .455 else 3.05); a = g[2] * (1.06, 1.06, 1); cyl((a[0], a[1], z - .035), (a[0], a[1], z + .035), .020, n=14, m="steel")
        with fr(surf(L, 7, .35, 1.62) @ T(0, 0, .040)): latch(.050, .11)
        with fr(surf(L, 0, .5, 1.62) @ T(0, 0, .040)): grab(.20, .05, .012)
        with fr(surf(L, 0, .5, 1.22) @ T(0, 0, .040)): stripes(.225, .038, 7)
        with fr(surf(L, 1, .5, 1.5) @ T(0, 0, .040)): hatch(.10, .13, "paint2", .010)
        for sd in (2, 6):
            with fr(surf(L, sd, .50, 1.5) @ T(0, 0, .034)): vent(.20, .11, 6)
        for s in (-1, 1): tube([(.235, s * .385, .50), (.265, s * .425, .56), (.265, s * .425, .80), (.215, s * .385, .87)], .0135, "orange", 12, k=4, fit=False)       # 오를 때 잡는 봉
        box((.135, 0, 1.165), (.06, .50, .045), "gun", .008)
        for y in (-.19, -.065, .065, .19):
            with fr(T(.165, y, 1.172) @ RY(82)): lamp(.036, .035)
        cyl((-.16, .17, 1.14), (-.16, .17, 1.175), .040, n=18, m="dark"); cyl((-.16, .17, 1.175), (-.16, .17, 1.235), .030, n=18, m="EmitAmber", b=.010); tube([(-.18, -.18, 1.14), (-.20, -.18, 1.19), (-.20, -.10, 1.225), (-.20, .02, 1.225), (-.20, .08, 1.19), (-.18, .08, 1.14)], .014, "orange", 12, k=4, fit=False)
        ext([(-.36, .60), (-.36, .80), (-.17, .80), (-.13, .76), (-.13, .64), (-.17, .60)], "y", -.42, .42, "paint2", .012)                                             # 어깨 보
        for _, s in SIDES:
            with fr(Matrix() if s > 0 else FLIP): drum((-.05, .405, .700), (0, 1, 0), .135, .10, "gun", "paint", 36, 9); tube([(-.40, .20, .50), (-.38, .34, .52), (-.28, .42, .56), (-.12, .47, .58)], .018, "rubber", 12, .014); tube([(-.40, .18, .44), (-.36, .33, .44), (-.24, .41, .50), (-.10, .46, .55)], .015, "rubber", 10, .012)
        with fr(T(-.505, 0, .475)):                                                           # 배터리: 등에 멘 원통 + 보호 틀 + 방열판
            battery(.46, .125); [ext([(-.13, z), (.13, z), (.15, z + .03), (.15, z + .06), (-.13, z + .06), (-.155, z + .03)], "y", -.24, .24, "paint", .010) for z in (-.33, .27)]; [ext([(-.13, -.28), (-.07, -.28), (-.07, .28), (-.13, .28)], "y", s * .200, s * .225, "paint", .006) for s in (-1, 1)]
            for s in (-1, 1): [box((.02, s * (.150 + .011 * k), 0), (.16, .0035, .48), "steel", 0) for k in range(5)]; box((.02, s * .222, 0), (.17, .010, .50), "dark", .003)
            with fr(T(-.157, 0, .30) @ RY(-90) @ RZ(90)): stripes(.34, .040, 9)
    CH[0] = .62
    # ----- 다리
    for s, sg in SIDES:
        with world(F["thigh" + s], "thigh" + s):
            drum((0, .135, 0), (0, 1, 0), .110, .085, "gun", "paint", 34, 9); L = S8([(-L1 + .10, -.120, .120, -.115, .125, .045), (-.22, -.140, .135, -.125, .140, .05), (-.075, -.145, .125, -.115, .140, .05)]); wrap(L, 0, 2, (2, 3, 4, 5, 6), .010, "gun", 0, 0, 0, .006); wrap(L, .05, 1.95, (2,), .030, "paint", .006, .004, .008); wrap(L, .05, 1.95, (3, 4, 5), .028, "paint2", .008, .004, .008); wrap(L, .05, 1.95, (6,), .014, "paint2", .008, .004, .006)
            for r in (.35, 1.35): wrap(L, r - .16, r + .16, (7, 0, 1), .014, "pad", -.006, 0, 0, .005); wrap(L, r - .10, r + .10, (0,), .024, "orange", .03, 0, 0, .004)                          # 앞은 띠 두 줄: 사람 다리가 보인다
            piston((.105, .165, -.075), (.080, .165, -L1 + .015), .026, .54, "paint2")
        with world(F["shin" + s], "shin" + s):
            for y in (-.125, .130): drum((0, y, 0), (0, 1 if y > 0 else -1, 0), .082, .055, "gun", "orange" if y > 0 else "paint2", 30, 7)
            L = S8([(-L2 + .085, -.105, .110, -.100, .110, .04), (-L2 + .19, -.150, .150, -.125, .140, .05), (-.24, -.165, .155, -.130, .145, .05), (-.080, -.140, .125, -.115, .125, .05)]); wrap(L, 0, 3, (2, 3, 4, 5, 6), .010, "gun", 0, 0, 0, .006); wrap(L, 0, 1.3, (7, 0, 1), .010, "gun", 0, 0, 0, .006); loft(S8([(-L2 + .085, -.10, .105, -.095, .105, .04), (-L2 + .15, -.13, .13, -.11, .12, .05)]), "gun", .006)
            wrap(L, .05, 2.0, (7, 0, 1), .034, "paint", .004, .004, .010, .008); wrap(L, 2.3, 2.6, (7, 0, 1), .014, "pad", -.006, 0, 0, .005); wrap(L, .05, 2.95, (2,), .028, "paint", .008, .004, .008); wrap(L, .05, 2.95, (3, 4, 5), .028, "paint2", .008, .004, .008); wrap(L, .05, 2.95, (6,), .014, "paint2", .008, .004, .006)
            with fr(surf(L, 0, .5, .95) @ T(0, 0, .034)): grab(.13, .055, .013)                       # 오르는 발디딤
            with fr(surf(L, 0, .5, 1.6) @ T(0, 0, .034)): stripes(.15, .036, 5)
            with fr(surf(L, 4, .5, 1.5) @ T(0, 0, .028)): vent(.13, .13, 6)
            piston((-.155, .175, -.10), (-.085, .150, -L2 - .015), .022, .55, "paint2")
        with world(F["foot" + s], "foot" + s):
            z0 = -ank; drum((0, .095, 0), (0, 1, 0), .058, .06, "gun", "steel", 24, 5); cyl((0, -.10, 0), (0, .10, 0), .048, n=20, m="gun"); loft(S8([(z0 + .075, -.130, .150, -.110, .120, .05), (z0 + .150, -.075, .080, -.080, .090, .035), (z0 + .205, -.050, .050, -.070, .080, .025)]), "gun", .008)
            loft(S8([(z0 + .022, -.175, .160, -.135, .145, .05), (z0 + .090, -.160, .150, -.125, .135, .055)]), "paint2", .008); loft(S8([(z0, -.17, .155, -.13, .14, .05), (z0 + .024, -.18, .165, -.14, .15, .05)]), "rubber", .005)
            for y in (-.072, .082):                                                            # 앞 발가락 둘: 따로 꺾이는 두꺼운 판
                with fr(T(.150, y, z0 + .045) @ RZ(6 if y > 0 else -6)): ext([(-.02, .045), (.05, .045), (.135, .0), (.150, -.030), (.145, -.045), (-.02, -.045)], "y", -.062, .062, "paint", .009); ext([(.0, -.044), (.145, -.044), (.145, -.022), (.0, -.028)], "y", -.066, .066, "rubber", .004); cyl((-.005, -.068, .005), (-.005, .068, .005), .026, n=16, m="steel")
            piston((.055, .02, z0 + .19), (.150, .005, z0 + .092), .014, .5, "gun", False)
    # ----- 팔
    for s, sg in SIDES:
        with world(F["cap" + s], "cap" + s):
            L = S8([(-.13, -.125, .125, .075, .150, .04), (-.02, -.165, .165, .045, .165, .05), (.10, -.155, .155, .00, .150, .05), (.165, -.110, .110, -.02, .105, .05)]); wrap(L, 0, 3, (1, 2, 3), .024, "paint", 0, 0, .009, .008); t_ = at_row(L, 3); loft([t_, t_ * (.9, .96, 1) + (0, 0, .024)], "paint", .006)
            with fr(surf(L, 2, .5, 1.5) @ T(0, 0, .024)): stripes(.19, .050, 6)
        with world(F["up" + s], "up" + s):
            cyl((0, -.045, 0), (0, .07, 0), .095, n=30, m="gun", b=.006); L = S8([(-A1 + .06, -.075, .080, -.070, .070, .028), (-A1 * .5, -.095, .100, -.075, .078, .034), (-.075, -.090, .092, -.070, .074, .03)]); loft(L, "gun", .007); wrap(L, .05, 1.95, (7, 0, 1), .018, "paint2", .004, .004, .007, .007); wrap(L, .05, 1.95, (3, 4, 5), .018, "paint2", .004, .004, .007, .007); drum((0, .050, -A1), (0, 1, 0), .082, .080, "gun", "paint", 30, 7); drum((0, -.050, -A1), (0, -1, 0), .078, .06, "gun", "paint2", 26, 6); piston((.110, .0, -.10), (.105, 0, -A1 - .035), .025, .55, "paint2")
        with world(F["fore" + s], "fore" + s):
            L = S8([(-A2 + .035, -.095, .100, -.085, .090, .035), (-A2 + .10, -.120, .125, -.095, .100, .042), (-.18, -.125, .130, -.098, .105, .042), (-.055, -.085, .090, -.080, .085, .034)]); loft(L, "gun", .008); wrap(L, .1, 1.9, (7, 0, 1), .024, "paint", .006, .004, .009, .008); wrap(L, .1, 2.8, (3, 4, 5), .022, "paint", .006, .004, .009, .008); wrap(L, .1, 1.9, (2,), .020, "paint2", .010, .004, .008, .007); wrap(L, 2.0, 2.9, (7, 0, 1), .014, "paint2", .006, .004, .007)
            with fr(surf(L, 2, .5, 1.0) @ T(0, 0, .020)): stripes(.13, .040, 4) if s == "R" else vent(.11, .12, 6)
            tube([(-.10, .06, .02), (-.150, .085, -.05), (-.160, .09, -.18), (-.150, .08, -.32), (-.105, .06, -A2 + .02)], .013, "rubber", 10, .011); drum((0, 0, -A2 + .012), (0, 0, -1), .092, .055, "steel", "dark", 34, 0)
        with world(F["hand" + s] , "hand" + s):
            box((0, 0, -.030), (.190, .120, .070), "gun", .012); [cyl((k * .080, -.070, -.045), (k * .080, .070, -.045), .026, n=18, m="steel") for k in (-1, 1)]
            for k in (1, -1):                                                                  # 작업 집게: 오른손은 벌려 쓰는 중, 왼손은 팔뚝 쪽으로 접어 사람 손을 꺼냈다
                with fr(T(k * .080, 0, -.045) @ Matrix.Diagonal((k, 1, 1, 1)) @ RY(-20 if s == "R" else -158)):
                    ext([(-.026, .026), (.030, .026), (.074, -.085), (.066, -.200), (.012, -.290), (-.008, -.262), (.026, -.190), (.030, -.100), (-.020, -.030)], "y", -.050, .050, "paint", .008); ext([(.026, -.190), (.010, -.262), (-.006, -.270), (.012, -.290), (.040, -.250), (.040, -.190)], "y", -.056, .056, "steel", .003); [box((.024 - .010 * i, 0, -.175 - .032 * i), (.016, .096, .010), "dark", .002) for i in range(3)]; ext([(.006, .01), (.040, -.02), (.066, -.09), (.050, -.10), (.02, -.04)], "y", -.058, .058, "gun", .004); ext([(.040, -.105), (.070, -.105), (.064, -.150), (.036, -.150)], "y", -.053, .053, "hazard", .002)
            hand(F["hand" + s] @ T(0, 0, -.070 if s == "L" else -.045), 1.30 if s == "L" else 1.12, "rubber", 22 if s == "L" else 62, "steel", 1.12)
    return F, dict(eye=(F["head"] @ V((.08, 0, .003)))[2])

def person():
    """비교용 1.82m 사람: 작업복, 장화, 헬멧 없음."""
    F = rig(.097, .442, .396, .105, .08, (-.01, .220, .565), .285, .255, (.01, 0, .768), {}); X = F["torso"]; q = lambda *p: j(F, "torso", *p); b = ck.Body(.0075); limbs(b, F, .435, .39, .285, .255, [(.100, .108), (.098, .100), (.080, .084), (.074, .078), (.078, .080), (.070, .070), (.074, .070)], [(.074, .078), (.070, .070), (.060, .060), (.054, .054), (.056, .054), (.046, .044)]); up = tuple(X.to_3x3() @ V((1, 0, 0)))
    b.tube([j(F, "pelvis", .0, 0, -.05), j(F, "pelvis", 0, 0, .06), q(.005, 0, .20), q(.005, 0, .36), q(-.005, 0, .50), q(-.012, 0, .60)], [(.165, .120), (.178, .128), (.172, .126), (.195, .140), (.203, .140), (.140, .095)], .05, up=up); b.tube([q(-.015, 0, .56), q(-.012, 0, .67)], [.078, .070], .04); [b.tube([q(-.015, s * .06, .630), q(-.012, s * .215, .580)], [.055, .070], .05) for _, s in SIDES]; bv = cloth(b, "canvas2", creases(F, .435, .39, .285, .255) + [(q(0, 0, .17), Z3(F, "torso"), .10, .045, .006)], .0045, .11); head(F["head"]); around(bv, j(F, "pelvis", 0, 0, .09), (0, 0, 1), .045, .006, "leather"); [hand(F["hand" + s], 1., "glove", 24) for s in "LR"]
    for s in "LR":
        with world(F["foot" + s], "foot" + s): z0 = -.105; loft(S8([(z0, -.085, .185, -.046, .050, .03), (z0 + .04, -.088, .185, -.048, .054, .035), (z0 + .080, -.085, .110, -.046, .050, .03), (z0 + .13, -.080, .060, -.050, .052, .03), (z0 + .24, -.080, .066, -.054, .056, .03)]), "leather", .010)
    return F, {}

# ====================================================== 무대와 실행 ======================================================
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); P_.clear(); S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = SPP; S.cycles.use_denoising = True; S.cycles.max_bounces = 6; S.cycles.transparent_max_bounces = 12; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.render.image_settings.file_format = "JPEG"; S.render.image_settings.quality = 91; return S
def bake_out(name):
    """모은 조각을 물체 하나로."""
    A, F, I, ms, n = [], [], [], [], 0
    for g, m, a, f in P_:
        if m not in ms: ms.append(m)
        A.append(a); F += [tuple(i + n for i in q) for q in f]; I += [ms.index(m)] * len(f); n += len(a)
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(A).tolist(), [], F); [me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in ms]; me.polygons.foreach_set("material_index", I); me.polygons.foreach_set("use_smooth", [True] * len(F)); me.update(); me.set_sharp_from_angle(angle=rad(34)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def size(skip=("handX",)):
    a = np.concatenate([q[2] for q in P_]); return a.min(0), a.max(0)
def build(name, pose=None, **k):
    P_.clear(); CH[0] = 1.; F, info = dict(A=suit_A, B=suit_B, C=suit_C, H=person)[name](POSES[pose] if isinstance(pose, str) else pose, **k) if name != "H" else person(); lo, hi = size(); T_ = sum(len(f) - 2 for q in P_ for f in q[3]); log(name, pose or "stand", k or "", "키 %.2f 폭 %.2f 앞뒤 %.2f" % (hi[2] - lo[2], hi[1] - lo[1], hi[0] - lo[0]), "바닥 %.3f" % lo[2], "눈높이 %.2f" % info.get("eye", 0), "조각", len(P_), "삼각형", T_); return F
def stage(ground=True, R=2.):
    S = bpy.context.scene; w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.60, .585, .55, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .85; S.world = w
    l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = 4.2; l.data.angle = rad(2.5); l.data.color = (1, .93, .82); l.rotation_euler = V((-.62, .55, -1.0)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l)
    r = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); r.data.energy = 1.8; r.data.angle = rad(20); r.data.color = (.78, .88, 1); r.rotation_euler = V((.9, -.5, -.45)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(r)
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=600); g = bpy.context.object; g.name = "GROUND"; m = bpy.data.materials.new("GROUND"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links.new; b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 1; n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 5; n1.inputs["Detail"].default_value = 12; ge = N.new("ShaderNodeNewGeometry"); L(ge.outputs["Position"], n1.inputs["Vector"]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L(n1.outputs[0], mx.inputs[0]); mx.inputs[6].default_value = (*sk.lin((118, 92, 64)), 1); mx.inputs[7].default_value = (*sk.lin((172, 142, 104)), 1); L(mx.outputs[2], b.inputs["Base Color"]); bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .02; L(n1.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"]); g.data.materials.append(m)
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(c); S.camera = c; c.data.clip_start = .02; c.data.clip_end = 800; return c
def shot(fn, at, frm, dist, res, lens=70):
    S = bpy.context.scene; c = S.camera; c.data.type = "PERSP"; c.data.lens = lens; c.location = V(at) + V(frm).normalized() * dist; c.rotation_euler = (V(at) - c.location).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = int(res[0] * RS), int(res[1] * RS); S.render.filepath = f"{OUT}/{fn}.jpg"; bpy.ops.render.render(write_still=True)
def do_suit(n):
    reset(); F = build(n); o = bake_out(n); json.dump(dict(head=[list(q) for q in F["head"]]), open(f"{OUT}/{n}.json", "w")); bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{n}.blend", compress=True); stage(); mats(); glow(o, F); h = size()[1][2]; d = h * 2.42; r = (760, 1100); e = F["head"].translation
    for v, a in (("front", (1, -.36, .07)), ("side", (.10, -1, .05)), ("back", (-1, .48, .16))): shot(f"{n}_{v}", (0, 0, h * .50), a, d, r)
    shot(f"{n}_close", (.05, 0, e.z - .17), (1, -.42, .10), h * 1.38, (1000, 1100)); log(n, "그림 끝")
def glow(o, F):
    """헬멧·조종 칸 안의 불빛(물체에 붙어 다닌다)."""
    h = F["head"]; c = "C" in o.name
    for p, e in ((((.17, 0, .13), 1.6), ((.17, .0, -.10), .5)) if not c else (((.22, .10, .20), 4.), ((.22, -.12, -.12), 2.), ((.12, 0, .22), 2.))): l = bpy.data.objects.new("g", bpy.data.lights.new("g", "POINT")); l.data.energy = e; l.data.shadow_soft_size = .03; l.visible_camera = False; l.data.color = (1, .92, .82); l.location = h @ V(p); l.parent = o; bpy.context.scene.collection.objects.link(l)
def get(fn, names=None):
    with bpy.data.libraries.load(fn) as (a, b): b.objects = [x for x in a.objects if names is None or x in names]
    L = [o for o in b.objects if o]; [bpy.context.scene.collection.objects.link(o) for o in L]; return L
S_ = "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad"
def trio(gap=1.55, y0=0., order="HABC"):
    L = {}
    for i, n in enumerate(order):
        if n == "H": build("H"); o = bake_out("H")
        else: o = get(f"{OUT}/{n}.blend", [n])[0]; glow(o, dict(head=Matrix(json.load(open(f"{OUT}/{n}.json"))["head"])))
        L[n] = o
    return L
def do_cmp():
    S = reset(); S.render.use_simplify = True; S.cycles.texture_limit_render = "2048"; L = trio(); x = dict(H=2.75, A=1.25, B=-.45, C=-2.35); Y0 = 35.
    for n, o in L.items(): o.matrix_world = Matrix.Translation((x[n], Y0, 0)) @ RZ(80)
    stage(); mats(); bpy.data.objects["sun"].rotation_euler = V((-.55, -.75, -.80)).to_track_quat("-Z", "Y").to_euler()
    with bpy.data.libraries.load(S_ + "/ship/ship.blend") as (a, b): b.objects = [q for q in a.objects if q.startswith(("Hull", "Leg", "Tower", "Exterior", "Ship", "Pod"))]
    O = [o for o in b.objects if o]; [bpy.context.scene.collection.objects.link(o) for o in O if o.name not in bpy.context.scene.collection.objects]; bpy.context.view_layer.update(); vis = [o for o in O if o.type == "MESH"]
    for o in vis: q = np.array([o.matrix_world @ V(w) for w in o.bound_box]); o.name.startswith(("Hull", "Leg0_foot", "Leg1_foot")) and log(o.name, q.min(0).round(1), q.max(0).round(1), [m.name for m in o.data.materials])
    shot("cmp_ship", (.1, Y0, 1.75), (.16, 1, .02), 9.2, (2000, 1000), 42); shot("cmp_wide", (1.5, Y0 - 6, 4.6), (.62, 1, -.06), 25, (2000, 1000), 34)
def parents(o):
    while o.parent: o = o.parent; yield o
def do_door():
    S = reset(); L = trio(order="HABC"); stage(False); mats(False); get_ = get(S_ + "/kit5/kit.blend", ["door", "door_leaf", "floor", "wall_plain", "wall_pipe"]); K = {o.name.split(".")[0]: o for o in get_}
    def put(n, *p, s=1):
        o = K[n].copy(); bpy.context.scene.collection.objects.link(o); o.hide_render = False; o.matrix_world = Matrix.Translation(p) @ Matrix.Diagonal((s, 1, 1, 1)); return o
    [setattr(o, "hide_render", True) for o in get_]
    X_ = dict(H=-4.5, A=-1.5, B=1.5, C=4.5); [put("door", x, 0, 0) for x in X_.values()]; [put("door_leaf", x + s_ * .74, .06, 0, s=s_) for x in X_.values() for s_ in (-1, 1)]; [put("floor", x + d, -1.5 - 3 * k, 0) for x in X_.values() for k in range(5) for d in (0,)]; [put("floor", x, 1.5, 0) for x in X_.values()]; [put("wall_plain", x, 3., 0) for x in X_.values()]
    for n, o in L.items(): o.matrix_world = Matrix.Translation((X_[n], -.55, .02)) @ RZ(-90)
    for x in (-4, 0, 4): l = bpy.data.objects.new("a", bpy.data.lights.new("a", "AREA")); l.data.energy = 170; l.data.size = 3; l.location = (x, -4.5, 3.8); l.rotation_euler = (rad(38), 0, 0); bpy.context.scene.collection.objects.link(l)
    shot("cmp_door", (0, -.55, 1.45), (0, -1, .02), 14.6, (2000, 620), 42)
def do_roles():
    S = reset(); S.cycles.samples = 16; X = 0; c = stage(False); m = bpy.data.materials.new("SIL"); m.use_nodes = True; m.node_tree.nodes.clear(); e, o_ = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial"); e.inputs[0].default_value = (.012, .013, .014, 1); m.node_tree.links.new(e.outputs[0], o_.inputs[0]); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.8, .79, .76, 1); bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1; L = []
    for i, r in enumerate(("mech", "medic", "mine", "scout", "pilot", "guard")):
        F = build("B", None, role=r); o = bake_out(r); glow(o, F); L.append(o); o.matrix_world = Matrix.Translation((0, i * 1.75, 0))
    S.view_settings.view_transform = "Standard"; S.view_settings.look = "None"; cd = c.data; cd.type = "ORTHO"; cd.ortho_scale = 10.6; S.render.resolution_x, S.render.resolution_y = 2000, 580
    def go(fn, ang):
        for i, o in enumerate(L): o.matrix_world = Matrix.Translation((0, (i - 2.5) * 1.75, 0)) @ RZ(ang)
        c.location = (12, 0, 1.42); c.rotation_euler = V((-1, 0, 0)).to_track_quat("-Z", "Y").to_euler(); S.render.filepath = f"{OUT}/{fn}.jpg"; bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override = m; go("roles_front", -18); go("roles_side", -90); bpy.context.view_layer.material_override = None; mats(False); S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.cycles.samples = SPP; go("roles_color", -24)
def clash():
    """단단한 묶음끼리 파고든 면의 수와 크기."""
    G = {}
    for g, m, a, f in P_:
        if m in ("canvas", "canvas2", "leather", "pad", "rubber", "skin", "cap", "Visor", "hair", "eyew", "iris", "tape") or g == "body": continue
        A, F, n = G.setdefault(g, ([], [], [0])); A += a.tolist(); F += [tuple(i + n[0] for i in q) for q in f]; n[0] += len(a)
    B = {g: (BVHTree.FromPolygons(A, F), np.array(A), F) for g, (A, F, n) in G.items()}; K = sorted(B); R = {}
    for i, a in enumerate(K):
        for b in K[i + 1:]:
            h = B[a][0].overlap(B[b][0])
            if h: c = np.array([B[a][1][list(B[a][2][q[0]])].mean(0) for q in h]); R[a, b] = (len(h), (c.max(0) - c.min(0)).max())
    return R
def do_pose():
    L = []
    for n in "ABC":
        base = None
        for ps in ("stand", "step", "kneel", "sit"):
            S = reset(); F = build(n, ps); R = clash()
            if ps == "stand": base = R
            else: log("  새로 닿는 묶음", {"-".join(k): f"{v[0]}면 {v[1] * 100:.0f}cm" for k, v in R.items() if v[0] > base.get(k, (0, 0))[0] * 1.6 + 25}); o = bake_out(n); lo, hi = size(); stage(); S.cycles.samples = 24; mats(); shot(f"pose_{n}_{ps}", (0, 0, 1.1), (.55, -1, .10), 6.6, (640, 760)); L.append(ps)
if __name__ == "__main__":
    for t in TODO:
        try: do_suit(t) if t in "ABC" else dict(cmp=do_cmp, door=do_door, roles=do_roles, pose=do_pose)[t]()
        except Exception:
            import traceback; [print("G !!", x, flush=True) for x in traceback.format_exc().splitlines()[-7:]]
    log("끝")
