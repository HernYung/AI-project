import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
import gear_kit as gk, motion_kit as mk
"""개척단원이 입고 메는 장비 17종(갈래 wear). 1 = 10cm, 앞 = +X, 위 = +Z, 왼쪽 = +Y. 원점 = 몸에 닿는 자리의 가운데.
사용: bash gb.sh wear_build.py 출력폴더 이름[,이름…]|all [텍스처 크기=2048, 0이면 굽지 않고 색만] [보기,…|none] [film|film:동작,…|nofilm] [fit = 사람 모형에 입혀 그리기]
결과: 출력폴더/<이름>/<이름>.fbx .motion.json 등. 기준점 P_Ground = 땅에 놓을 때 바닥에 닿는 가운데."""
sk.PAL.update(white=((186, 184, 172), .5, .02, .8, .7), blue=((52, 88, 112), .5, .03, .9, .8), red=((108, 42, 28), .55, .03, 1, .9), scrn=((9, 13, 17), .30, 0, 0, 0), canvas=((78, 78, 58), .95, 0, 0, .4), canvas2=((56, 58, 46), .95, 0, 0, .4), edge=((160, 160, 154), .32, .8, .3, .3))
PAL0 = dict(sk.PAL); V = Vector; pi = math.pi; sin, cos = math.sin, math.cos

# ---------- 조각 도구 ----------
def loft(secs, m, b=.02, close=True):
    bm = bmesh.new(); R = [[bm.verts.new(p) for p in s] for s in secs]; n = len(R[0])
    if close: bm.faces.new(R[0]); bm.faces.new(R[-1])
    for a, c in zip(R, R[1:] if close else R[1:] + R[:1]):
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("l"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("l", me); bpy.context.collection.objects.link(o)
    with mt(m): return sk._add(o, b)
def lx(rows, m, b=.02, y=0):
    """X로 굵기가 변하는 모 친 덩어리. (x, 반폭, z0, z1, 위 모따기, 아래 모따기)"""
    return loft([[(x, y + p, q) for p, q in ((-w + d, z0), (w - d, z0), (w, z0 + d), (w, z1 - t), (w - t, z1), (-w + t, z1), (-w, z1 - t), (-w, z0 + d))] for x, w, z0, z1, t, d in rows], m, b)
def lz(rows, m, b=.02, at=(0, 0)):
    """Z로 굵기가 변하는 모 친 기둥. (z, 반x, 반y, 모따기)"""
    X, Y = at; return loft([[(X + x, Y + y, z) for x, y in ((-p + c, -q), (p - c, -q), (p, -q + c), (p, q - c), (p - c, q), (-p + c, q), (-p, q - c), (-p, -q + c))] for z, p, q, c in rows], m, b)
def lathe(prof, m, n=28, c=(0, 0, 0), ax=(0, 0, 1), close=True):
    """돌려 깎기. (축 거리, 반지름). close=False면 처음과 끝을 이어 속이 빈 고리가 된다."""
    q = V(ax).to_track_quat("Z", "Y"); return loft([[V(c) + q @ V((r * cos(2 * pi * k / n), r * sin(2 * pi * k / n), t)) for k in range(n)] for t, r in prof], m, 0, close)
def se(a, e): return math.copysign(abs(a) ** (2 / e), a)
def egg(E, off, m="shell", n=40, k=18):
    """앞뒤·위아래 반지름이 다른 둥근 머리통. E = (가운데, 앞, 뒤, 옆, 위, 아래, 각진 정도)"""
    c, rf, rb, ry, rt, rd, e = E; S = []
    for i in range(k + 1):
        a = -pi / 2 + .03 + (pi - .06) * i / k; z, r = sin(a), cos(a); S.append([(c[0] + se(cos(t), e) * r * ((rf if cos(t) > 0 else rb) + off), c[1] + se(sin(t), e) * r * (ry + off), c[2] + z * ((rt if z > 0 else rd) + off)) for t in np.arange(n) * 2 * pi / n])
    return loft(S, m, 0)
def smooth(rows, k):
    """단면 값들을 부드럽게 잇는다(Catmull-Rom)."""
    R = np.array(rows, float); R = np.vstack([2 * R[0] - R[1], R, 2 * R[-1] - R[-2]]); out = []
    for u in np.linspace(0, len(rows) - 1 - 1e-6, k): i = int(u); t = u - i; a, b, c, d = R[i:i + 4]; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)
def tub(rows, off, m="shell", n=40, k=16):
    """몸통처럼 Z로 이어지는 둥근 통. (z, 앞 x, 뒤 x, 반폭, 각진 정도)"""
    S = []
    for z, f, b, w, e in smooth(rows, k): c = (f + b) / 2; S.append([(c + se(cos(t), e) * ((f - b) / 2 + off), se(sin(t), e) * (w + off), z) for t in np.arange(n) * 2 * pi / n])
    return loft(S, m, 0)
def boolean(o, c, op):
    sk.OBJ.remove(c); m = o.modifiers.new("i", "BOOLEAN"); m.operation = op; m.solver = "EXACT"; m.object = c; sk.pick(o); bpy.ops.object.modifier_apply(modifier="i"); bpy.data.objects.remove(c); return o
def isect(o, c): return boolean(o, c, "INTERSECT")
def soft(o, b, seg=1):
    sk.pick(o); m = o.modifiers.new("b", "BEVEL"); m.width = b; m.segments = seg; m.limit_method = "ANGLE"; m.angle_limit = math.radians(42); bpy.ops.object.modifier_apply(modifier="b"); return o
def one(o):
    """불리언이 섞어 넣은 재질을 첫 재질 하나로 되돌린다."""
    o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    while len(o.data.materials) > 1: o.data.materials.pop(index=len(o.data.materials) - 1)
    return o
def skin(f, a, b, keep, m, cuts=(), sb=.02):
    """겉면 f(두께)를 따라 휜 장갑판: a~b 두께의 껍질에서 keep(조각 만드는 함수) 안쪽만 남기고 cuts를 파낸다."""
    o = f(b); o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)); boolean(o, f(a), "DIFFERENCE")
    if keep: isect(o, keep())
    for c in cuts: cut(o, [c()])
    if sb: soft(o, sb)
    return one(o)
def fr(yz, x0=-9, x1=9): return lambda: prism(yz, x0, x1, "dark", 0)                            # 앞에서 본 모양
def sd(xz, y0=-9, y1=9): return lambda: poly(xz, y0, y1, 0, m="dark")                           # 옆에서 본 모양
def sym(yz): return yz + [(-y, z) for y, z in yz[::-1]]                                         # 왼쪽 반만 적은 앞모습을 대칭으로
def bx(x0, x1, y0, y1, z0, z1): return lambda: box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), 0)
def bo(p, n, r=.05):
    p, n = V(p), V(n).normalized(); cyl(p - n * r * .4, p + n * r * .22, r * 1.45, 12, 0, r * 1.25, m="dark"); cyl(p, p + n * r * .75, r, 6, 0, r * .86, m="steel")
def hose(pts, r=.03, m="rubber", n=2):
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = n; c.resolution_u = 5; c.use_fill_caps = True; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 3
    for k, p in enumerate(pts): s.points[k].co = (*p, 1)
    o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o); sk.pick(o); bpy.ops.object.convert(target="MESH")
    with mt(m): return sk._add(bpy.context.object, 0)
def corr(pts, r, m="rubber", gap=.11):
    """주름관: 매끈한 관에 고리를 끼운다."""
    P = smooth(pts, 60); hose(P[::4], r * .8, m); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for s in np.arange(gap, L[-1], gap): i = min(int(np.searchsorted(L, s)), 58); d = V(P[i + 1] - P[i]).normalized(); c = V(P[i]); cyl(c - d * gap * .28, c + d * gap * .28, r, 12, 0, m=m)
def band(pts, w, t, m, wd=(0, 1, 0), k=18):
    """띠: 점들을 부드럽게 지나는 납작한 끈. wd = 폭 방향."""
    P = smooth(pts, k); S = []; wd = V(wd)
    for i, p in enumerate(P): d = V(P[min(i + 1, k - 1)] - P[max(i - 1, 0)]).normalized(); a = (wd - d * wd.dot(d)).normalized(); n = d.cross(a); p = V(p); S.append([p + a * w / 2 * x + n * t / 2 * y for x, y in ((-1, -.4), (-.8, -1), (.8, -1), (1, -.4), (1, .4), (.8, 1), (-.8, 1), (-1, .4))])
    return loft(S, m, 0)
class grp:
    """안에서 만든 조각들을 한꺼번에 옮긴다."""
    def __init__(s, M): s.M = M
    def __enter__(s): s.n = len(sk.OBJ)
    def __exit__(s, *a): [o.data.transform(s.M) for o in sk.OBJ[s.n:]]
def T(x=0, y=0, z=0, rx=0, ry=0, rz=0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
def flip(o):
    c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c); c.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); c.data.flip_normals(); return c
class both:
    """왼쪽(+Y)만 만들면 오른쪽에 거울상을 더한다."""
    def __enter__(s): s.n = len(sk.OBJ)
    def __exit__(s, *a): sk.OBJ.extend([flip(o) for o in sk.OBJ[s.n:]])
def pair(fn, name):
    """왼쪽 부품 fn()을 만들어 이름L, 거울상을 이름R로 묶는다."""
    fn(); a = part(name + "L"); b = flip(a); b.name = b.data.name = name + "R"; return [a, b]
def led(c, s, m="EmitCoil"): box(c, s, 0, m=m)
def buckle(c, w=.34, rot=(0, 0, 0)):
    with grp(T(*c, *rot)): box((0, 0, 0), (.09, w, .26), .02, m="dark"); box((.05, 0, 0), (.04, w * .55, .14), .012, m="steel")
def ribs(c, d, n, gap, s, m="dark"): [box(V(c) + V(d) * gap * (i - (n - 1) / 2), s, .01, m=m) for i in range(n)]
def hollow(m, prof, c=(0, 0, 0), ax=(0, 0, 1), n=32): return lathe(prof, m, n, c, ax, False)

# ---------- 움직임 도구 ----------
v3 = lambda v, k=1.0: tuple(round(a * k, 5) for a in v)
def go(v, a, b, set_=.06):
    """a~b초에 v까지 가서 살짝 지나쳤다가 자리 잡는다."""
    return ([(0, (0, 0, 0))] if a > 0 else []) + [(a, (0, 0, 0)), (b, v3(v, 1 + set_)), (b + .14, v3(v, 1 - set_ * .5)), (b + .28, v3(v))]
def back(v, a, b, set_=.05):
    """접힌 자세 v에서 시작해 a~b초에 쉬는 자세로 온다."""
    return ([(0, v3(v))] if a > 0 else []) + [(a, v3(v)), (b, v3(v, -set_)), (b + .14, v3(v, set_ * .5)), (b + .28, (0, 0, 0))]
def wob(v, T_, ph=0, n=12):
    """부드러운 흔들림(반복)."""
    return [(round(T_ * i / n, 4), v3(v, sin(2 * pi * i / n + ph) - sin(ph))) for i in range(n + 1)]
def spin(ax, T_, turns=1): return dict(rot=[(0, (0, 0, 0)), (T_, tuple(360 * turns * a for a in ax))], ease="linear")
def lin(f, T_, n=16): return [(round(T_ * i / n, 4), v3(f(i / n))) for i in range(n + 1)]
def about(ax, keys, sub=6):
    """비스듬한 축 ax 둘레의 (초, 도) 열을 오일러 각 열로 바꾼다(촘촘히 나눠 linear로 튼다)."""
    out, e = [], None; ax = V(ax).normalized()
    for (a, u), (b, w) in zip(keys, keys[1:]):
        for i in range(sub): k = i / sub; out.append((a + (b - a) * k, u + (w - u) * k * k * (3 - 2 * k)))
    K = []
    for t, d in out + [keys[-1]]: R = Matrix.Rotation(math.radians(d), 3, ax); e = R.to_euler("XYZ", e) if e else R.to_euler("XYZ"); K.append((round(t, 4), tuple(round(math.degrees(v), 4) for v in e)))
    return dict(rot=K, ease="linear")

# ---------- 몸 치수 (가슴 가운데 = 0). 두꺼운 작업복까지 입은 겉면 ----------
BODY = [(-2.7, 1.22, -1.12, 1.72, 2.4), (-1.4, 1.30, -1.20, 1.80, 2.5), (0, 1.48, -1.36, 2.04, 2.5), (.9, 1.52, -1.45, 2.12, 2.5), (1.6, 1.30, -1.40, 2.02, 2.4), (2.15, .95, -1.12, 1.55, 2.2), (2.6, .62, -.76, .85, 2.1)]
def torso(off, m="shell"): return tub(BODY, off, m, 44, 22)
def human(at):
    """입혀 보는 회색 사람. at = 가슴 가운데가 올 자리."""
    n = len(sk.OBJ); M = "HUMAN"; torso(0, M); cyl((0, 0, 2.4), (.1, 0, 3.3), .62, 20, m=M); egg(((.12, 0, 4.1), 1.0, 1.0, .80, 1.18, 1.2, 2.1), 0, M); tub([(-4.6, 1.1, -1.2, 1.7, 2.4), (-3.6, 1.2, -1.25, 1.85, 2.5), (-2.6, 1.22, -1.12, 1.72, 2.4)], 0, M)
    for s in (-1, 1): cyl((0, s * .95, -4.0), (0, s * 1.0, -8.6), .92, 20, r2=.68, m=M); cyl((0, s * 1.0, -8.6), (0, s * 1.0, -12.7), .66, 20, r2=.50, m=M); box((.45, s * 1.0, -12.8), (2.8, 1.0, .8), .2, m=M); cyl((0, s * 2.35, 1.7), (0, s * 2.7, -1.3), .62, 18, r2=.52, m=M); cyl((0, s * 2.7, -1.3), (.5, s * 2.75, -3.9), .52, 18, r2=.40, m=M); ball((0, s * 2.3, 1.7), .72, m=M); ball((.6, s * 2.75, -4.4), .48, (1, .7, 1.2), M)
    L = sk.OBJ[n:]; del sk.OBJ[n:]
    for o in L: o.data.transform(Matrix.Scale(.1, 4) @ Matrix.Translation(at)); o.data.update(); o.name = "HUMAN"
    m = bpy.data.materials["HUMAN"]; m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.32, .27, .24, 1); bpy.context.view_layer.update()

# ====================================================== 투구 ======================================================
EAR = (.12, 0, 1.62)
def neck_ring(z0=-.35, r=1.02, m="gun"):
    hollow(m, [(z0, r - .10), (z0, r), (z0 + .14, r + .04), (z0 + .24, r), (z0 + .24, r - .10)])
    hollow("rubber", [(z0 + .2, r - .14), (z0 + .22, r - .04), (z0 + .30, r + .02), (z0 + .38, r - .06), (z0 + .46, r + .02), (z0 + .54, r - .06), (z0 + .62, r + .02), (z0 + .74, r - .06), (z0 + .74, r - .14)])
def helmet_scout():
    """가벼운 정찰 투구: 얇은 껍데기, 목덜미 천, 크게 열린 얼굴에 한 장짜리 휜 유리."""
    E = (EAR, 1.34, 1.46, 1.16, 1.40, 1.50, 2.25); f = lambda o: egg(E, o)
    face = [(.42, 2.36), (3, 2.62), (3, -2), (.62, -2), (.42, .95)]
    skin(f, 0, .13, sd([(-3, 1.02), (-.55, .62), (.42, .62), (3, .9), (3, 4), (-3, 4)]), "shell", [sd(face)], .025)
    skin(f, -.12, .02, sd([(-3, .80), (-.3, .45), (.7, .45), (3, .45), (3, 4), (-3, 4)]), "fabric", [sd([(.62, 2.22), (3, 2.44), (3, .72), (.9, .72), (.62, 1.1)])], 0)
    skin(f, .11, .25, sd([(-3, 1.5), (-.95, 1.5), (-.2, 2.4), (.95, 2.45), (1.6, 2.9), (0, 4), (-3, 4)]), "paint2", [bx(-3, 3, .44, 3, -1, 5), bx(-3, 3, -3, -.44, -1, 5), bx(-.60, .20, -.16, .16, 2.5, 5)], .03)
    for x in np.linspace(-.5, .1, 4): box((x, 0, 3.10 - .05 * abs(x) ** 2), (.07, .30, .10), .01, m="dark")
    skin(f, .10, .22, sd([(-.95, 1.15), (.10, .78), (.30, 1.0), (.30, 2.15), (-.35, 2.62), (-.95, 2.30)]), "paint", [bx(-3, 3, -.9, .9, -1, 5)], .025)
    skin(f, .06, .30, sd([(.55, .28), (3, .28), (3, .66), (.95, .66), (.55, .95)]), "dark", (), .03); box((1.52, 0, .42), (.20, .52, .30), .05, m="gun"); ribs((1.625, 0, .42), (0, 1, 0), 5, .085, (.02, .04, .20), "rubber")
    skin(f, .02, .12, sd([(-3, .10), (-.5, .10), (-.35, .75), (-.7, .95), (-3, 1.15)]), "canvas2", (), .02)                 # 목덜미 천
    for s in (-1, 1): cyl((.12, s * 1.22, 1.62), (.12, s * 1.40, 1.62), .40, 24, .03, m="dark"); cyl((.12, s * 1.55, 1.62), (.12, s * 1.60, 1.62), .16, 6, .01, m="steel")
    box((-.42, 1.33, 1.42), (.46, .20, .50), .05, m="dark"); hose([(-.52, 1.40, 1.6), (-.62, 1.42, 2.4), (-.86, 1.40, 3.35)], .028, "gun"); cyl((-.52, 1.40, 1.55), (-.55, 1.41, 1.86), .06, 12, m="gun"); led((-.30, 1.44, 1.42), (.05, .02, .22))
    box((-1.62, 0, 1.75), (.16, .55, .50), .05, m="dark"); buckle((-1.70, 0, 1.75), .34, (0, 0, pi))
    F = part("Frame")
    vf = [(.18, 2.10), (.55, 2.42), (3, 2.72), (3, .55), (1.0, .60), (.30, 1.18)]; win = [(.52, 2.06), (.72, 2.26), (3, 2.50), (3, .76), (1.10, .80), (.52, 1.28)]
    skin(f, .20, .24, sd([(.42, 2.12), (.66, 2.34), (3, 2.6), (3, .66), (1.05, .70), (.42, 1.22)]), "Glass", (), 0); skin(f, .17, .29, sd(vf), "gun", [sd(win)], .015)
    for s in (-1, 1): cyl((.12, s * 1.36, 1.62), (.12, s * 1.55, 1.62), .33, 20, .02, m="gun"); cyl((.12, s * 1.54, 1.62), (.12, s * 1.565, 1.62), .24, 8, .01, m="shell")
    box((1.62, 0, .66), (.12, .5, .10), .03, m="dark"); Vi = part("Visor")
    with grp(T(.05, -1.62, 2.25)): lx([(-.45, .16, -.17, .17, .06, .06), (.35, .19, -.20, .20, .07, .07), (.62, .16, -.16, .16, .05, .05)], "shell", .02); lens((.63, 0, 0), .105); cyl((-.1, .06, 0), (-.1, .62, 0), .12, 16, .01, m="gun"); box((-.05, 0, .21), (.36, .10, .04), .01, m="dark"); led((-.05, -.185, .02), (.20, .02, .04))
    O = part("Optic")                                                                                                       # 오른쪽 관자놀이의 거리 측정기
    m = dict(Open=dict(length=1.3, tracks=dict(Visor=dict(rot=[(0, (0, 0, 0)), (.16, (0, 3, 0)), (.75, (0, -68, 0)), (.92, (0, -61, 0)), (1.1, (0, -64, 0))]), Optic=dict(rot=go((0, -16, 0), .5, .9))), events=[(.16, "beep"), (.75, "thud")]),
             Idle=dict(length=4.0, loop=True, tracks=dict(Optic=dict(rot=[(0, (0, 0, 0)), (.8, (0, 0, -9)), (1.7, (0, 0, -9)), (2.2, (0, 7, 4)), (3.2, (0, 7, 4)), (4, (0, 0, 0))]))))
    return [F, Vi, O], dict(pivots=dict(Visor=EAR, Optic=(-.05, -1.4, 2.25)), points=dict(Sight=(1.0, 0, 1.75))), m, (0, 0, -2.5)

def helmet_heavy():
    """중장 투구: 눈구멍 대신 감지기 셋이 박힌 두꺼운 앞판이 통째로 들린다. 속에는 방탄 유리."""
    E = (EAR, 1.34, 1.38, 1.18, 1.36, 1.6, 2.4); hinge = (.10, 0, 2.20)
    s = lx([(-1.72, .82, .80, 2.35, .45, .30), (-1.30, 1.22, .42, 2.98, .58, .34), (-.30, 1.40, .26, 3.26, .62, .34), (.62, 1.38, .22, 3.20, .62, .34), (1.16, 1.20, .22, 2.92, .60, .30)], "shell", .05)
    cut(s, [egg(E, 0), poly([(.62, 2.55), (3, 2.55), (3, -1), (.62, -1)], -1.12, 1.12, 0), box((0, 0, -.2), (2.2, 2.0, 1.4), 0)]); one(soft(s, .02))
    skin(lambda o: egg(E, o), -.14, .0, sd([(-3, .3), (3, .3), (3, 4), (-3, 4)]), "fabric", [bx(.75, 3, -.95, .95, .5, 2.4)], 0)
    skin(lambda o: egg(E, o), -.02, .06, bx(.55, 3, -1.08, 1.08, .55, 2.52), "Glass", (), 0)
    side([(-1.20, .72), (-.35, .52), (-.10, .80), (-.10, 1.62), (-.45, 2.02), (-1.20, 1.90)], 1.30, .14, "paint2", .03); [bo((x, s * 1.44, z), (0, s, 0), .05) for s in (-1, 1) for x, z in ((-1.02, .92), (-1.02, 1.72), (-.28, .86))]
    lx([(-1.42, .36, 2.70, 3.06, .10, .02), (-.30, .46, 3.0, 3.46, .14, .02), (.50, .44, 3.0, 3.42, .14, .02), (1.02, .30, 2.8, 3.10, .08, .02)], "paint2", .03); ribs((-.10, 0, 3.47), (1, 0, 0), 5, .14, (.07, .50, .05), "dark")
    c = lz([(-.42, 1.24, 1.16, .42), (-.18, 1.36, 1.28, .46), (.16, 1.30, 1.22, .44), (.34, 1.12, 1.06, .40)], "gun", .03); cut(c, [cyl((0, 0, -1), (0, 0, 1), .92, 32)]); one(c); hollow("rubber", [(-.62, .86), (-.60, .98), (-.52, 1.04), (-.44, .98), (-.36, 1.02), (-.36, .86)])
    for q in (-1, 1): cyl((.10, q * 1.36, 2.20), (.10, q * 1.44, 2.20), .30, 24, .02, m="gun")
    cyl((-1.05, 0, 1.0), (-1.98, 0, 1.0), .34, 8, .04, m="gun"); [box((-1.985, 0, 1.0 + z), (.03, .40, .05), 0, m="rubber") for z in (-.12, 0, .12)]; led((-1.76, 0, 1.95), (.04, .30, .05), "EmitAmber")
    F = part("Frame")
    pl = [(.70, 1.30, .02, 3.02, .55, .30), (1.42, 1.18, .05, 2.76, .52, .42), (1.80, .86, .30, 2.12, .42, .30), (2.02, .40, .52, 1.44, .22, .20)]
    p = lx(pl, "shell", .045); cut(p, [lx([(x - .26, max(.1, w - .20), z0 - (.6 if i < 2 else -.26), z1 - .2, min(t, .1), .05) for i, (x, w, z0, z1, t, d) in enumerate(pl)], "dark", 0), box((1.9, 0, 1.94), (1.2, 1.34, .24), 0)]); one(soft(p, .02))
    box((1.62, 0, 1.93), (.22, 1.50, .36), .04, m="dark"); [lens((1.72, y, 1.94), .095, m=m) for y, m in ((-.42, "Glass"), (0, "EmitCoil"), (.42, "Glass"))]
    lx([(1.35, .80, 2.22, 2.80, .20, .05), (1.70, .72, 2.18, 2.56, .16, .05), (1.92, .58, 2.12, 2.30, .06, .04)], "paint2", .03)                       # 이마 챙
    for q in (-1, 1):
        for k in range(4): box((1.915, q * .64, .60 + .16 * k), (.05, .20, .07), .01, m="rubber")
        poly([(-.14, 2.06), (.0, 2.46), (.30, 2.48), (.86, 2.30), (1.10, 1.9), (1.10, 1.1), (.80, 1.1), (.72, 1.75), (.30, 2.0), (.10, 1.92)], *sorted((q * 1.42, q * 1.56)), .025, m="gun"); cyl((.10, q * 1.54, 2.20), (.10, q * 1.64, 2.20), .22, 6, .02, m="steel"); bo((.92, q * 1.55, 1.40), (0, q, 0), .06); bo((.92, q * 1.55, 1.85), (0, q, 0), .06)
        box((.95, q * 1.36, 1.5), (.24, .20, .70), .03, m="gun")
    loft([[(x, y, z) for y, z in ((-w, zb), (w, zb), (w * .7, zt), (-w * .7, zt))] for x, w, zb, zt in ((1.70, .40, .20, 1.78), (2.10, .34, .26, 1.70), (2.24, .20, .40, 1.50))], "dark", .035)                # 용골
    for q in (-1, 1): prism([(q * .46, .16), (q * 1.12, .34), (q * 1.24, .95), (q * 1.12, 1.62), (q * .52, 1.70)][::q], 1.42, 1.60, "paint2", .04); prism([(q * .46, .22), (q * .80, .34), (q * .86, .9), (q * .76, 1.56), (q * .50, 1.62)][::q], 1.55, 1.92, "shell", .05)
    box((2.23, 0, .98), (.06, .10, .70), .01, m="hazard"); P = part("Plate")
    def la(): poly([(1.12, .30), (1.40, .34), (1.44, .62), (1.28, .70), (1.08, .56)], 1.24, 1.36, .02, m="dark"); cyl((1.18, 1.16, .46), (1.18, 1.40, .46), .08, 10, m="steel")
    L = pair(la, "Latch")
    m = dict(Open=dict(length=1.9, tracks=dict(LatchL=dict(rot=go((0, 48, 0), .05, .25)), LatchR=dict(rot=go((0, 48, 0), .13, .33)), Plate=dict(pos=[(0, (0, 0, 0)), (.38, (0, 0, 0)), (.55, (.012, 0, 0)), (1.9, (.012, 0, .004))], rot=[(0, (0, 0, 0)), (.55, (0, 0, 0)), (1.35, (0, -84, 0)), (1.52, (0, -77, 0)), (1.72, (0, -80, 0))])), events=[(.2, "thud"), (.5, "steam"), (1.35, "thud")]),
             Idle=dict(length=3.0, loop=True, tracks=dict(Plate=dict(rot=wob((0, .35, 0), 3.0)))))
    return [F, P] + L, dict(pivots=dict(Plate=hinge, LatchL=(1.18, 1.3, .46), LatchR=(1.18, -1.3, .46)), points=dict(Sight=(1.0, 0, 1.7), Fx=(1.3, 0, .6))), m, (0, 0, -2.5)

def helmet_engineer():
    """정비 투구: 챙 달린 흰 안전모, 방독 정화통 둘, 들어 올려 둔 용접 차광판, 옆에 달린 큰 이마등."""
    E = (EAR, 1.32, 1.42, 1.16, 1.36, 1.5, 2.2); f = lambda o: egg(E, o)
    skin(f, 0, .16, sd([(-3, 1.98), (3, 2.14), (3, 5), (-3, 5)]), "white", (), .03)
    skin(f, .02, .30, sd([(-3, 1.86), (3, 2.02), (3, 2.14), (-3, 1.98)]), "dark", (), .02)
    b = egg(((.42, 0, 2.08), 1.75, 1.3, 1.24, .5, .5, 2.1), 0, "white"); isect(b, poly([(-.1, 2.03), (3, 2.10), (3, 2.21), (-.1, 2.14)], -3, 3, 0)); cut(b, [egg(E, 0, "dark")]); one(soft(b, .02))
    for y, w in ((0, .20), (.46, .13), (-.46, .13)): skin(f, .12, .27, bx(-1.15, 1.0, y - w / 2, y + w / 2, 2.3, 4), "white", (), .03)
    skin(f, -.10, .05, sd([(-3, .55), (-.5, .30), (.8, .30), (3, .30), (3, 2.1), (-3, 2.1)]), "fabric", [bx(.55, 3, -.86, .86, .95, 2.0)], .01); skin(f, 0, .06, bx(.5, 3, -.93, .93, .86, 2.05), "Glass", (), 0); skin(f, .02, .12, bx(.45, 3, -1.02, 1.02, .78, 2.02), "rubber", [bx(.3, 3, -.86, .86, .94, 1.95)], .015)
    skin(f, .03, .15, sd([(-1.35, .75), (-.5, .45), (.25, .45), (.25, 1.9), (-1.35, 1.8)]), "shell", (), .025)
    lx([(1.0, .52, .18, .92, .14, .16), (1.50, .40, .24, .82, .12, .12), (1.66, .26, .34, .70, .08, .08)], "dark", .03); cyl((1.62, 0, .52), (1.74, 0, .50), .17, 16, .01, m="gun"); [box((1.75, 0, .51 + z), (.02, .24, .03), 0, m="rubber") for z in (-.07, 0, .07)]
    for q in (-1, 1): cyl((1.10, q * .42, .42), (1.44, q * .92, .22), .30, 20, .03, m="gun"); cyl((1.40, q * .86, .24), (1.58, q * 1.13, .13), .37, 20, .03, m="shell"); cyl((1.575, q * 1.12, .135), (1.60, q * 1.155, .12), .27, 20, m="rubber")
    for q in (-1, 1): cyl((.12, q * 1.10, 1.62), (.12, q * 1.40, 1.62), .36, 20, .03, m="gun")
    box((-1.60, 0, 2.18), (.30, .70, .40), .06, m="dark"); led((-1.76, .16, 2.2), (.02, .10, .10)); led((-1.76, 0, 2.2), (.02, .10, .10)); box((-1.76, -.16, 2.2), (.02, .10, .10), 0, m="rubber"); hose([(-1.5, .34, 2.2), (-1.0, 1.15, 2.30), (-.4, 1.50, 2.40)], .035)
    box((-.10, 1.32, 2.42), (.30, .30, .34), .04, m="dark"); neck_ring(-.28, .98); F = part("Frame")
    # 차광판: 내린 자리에서 만들고 들어 올린 채로 쉰다
    n = len(sk.OBJ); S = lambda o: egg((EAR, 1.62, 1.6, 1.24, 1.62, 1.9, 3.0), o)
    skin(S, 0, .10, bx(.72, 4, -1.10, 1.10, .18, 2.28), "dark", [fr(sym([(.56, 1.28), (.62, 1.34), (.62, 1.82), (.56, 1.88)]), 1, 4), fr([(-3, -1), (-.62, .1), (-1.2, .75), (-3, .75)]), fr([(3, -1), (.62, .1), (1.2, .75), (3, .75)])], .025)
    skin(S, .06, .16, bx(1.0, 4, -.74, .74, 1.16, 2.0), "gun", [bx(1, 4, -.60, .60, 1.30, 1.86)], .02); skin(S, .02, .07, bx(1.0, 4, -.66, .66, 1.24, 1.92), "scrn", (), 0); box((1.83, 0, .75), (.05, .60, .06), .01, m="hazard"); box((1.80, 0, .50), (.05, .60, .06), .01, m="hazard")
    for q in (-1, 1): poly([(-.10, 1.45), (-.06, 1.86), (.95, 2.0), (1.05, 1.2), (.85, 1.12), (.6, 1.42)], *sorted((q * 1.38, q * 1.47)), .02, m="gun"); cyl((.12, q * 1.45, 1.62), (.12, q * 1.58, 1.62), .20, 8, .02, m="steel"); box((.92, q * 1.32, 1.6), (.26, .26, .5), .03, m="gun")
    up = Matrix.Translation(EAR) @ Matrix.Rotation(math.radians(-66), 4, "Y") @ Matrix.Translation(-V(EAR)); [o.data.transform(up) for o in sk.OBJ[n:]]; Sh = part("Shade")
    with grp(T(-.02, 1.72, 2.46)): lathe([(-.42, .16), (-.34, .24), (-.05, .27), (.18, .36), (.42, .38), (.46, .34), (.40, .31)], "shell", 24, ax=(1, 0, 0)); cyl((.36, 0, 0), (.41, 0, 0), .31, 24, m="EmitWhite"); ring((.43, 0, 0), (1, 0, 0), .20, .015, 24, "dark"); [box((-.24 + k * .10, 0, .02), (.045, .60, .60), .02, m="dark") for k in range(3)]; cyl((0, -.42, 0), (0, -.2, 0), .11, 12, m="steel")
    La = part("Lamp"); dn = (0, 66, 0)
    m = dict(Use=dict(length=1.1, tracks=dict(Shade=dict(rot=[(0, (0, 0, 0)), (.12, (0, -5, 0)), (.52, (0, 67, 0)), (.66, (0, 63, 0)), (.8, dn)]), Lamp=dict(rot=go((0, 22, 0), .45, .8))), events=[(.52, "thud"), (.7, "beep")]),
             Open=dict(length=1.0, tracks=dict(Shade=dict(rot=[(0, dn), (.08, dn), (.6, (0, -4, 0)), (.75, (0, 2, 0)), (.9, (0, 0, 0))]))), Idle=dict(length=3.5, loop=True, tracks=dict(Lamp=dict(rot=wob((0, 2.5, 0), 3.5)), Shade=dict(rot=wob((0, .8, 0), 3.5, 1)))))
    return [F, Sh, La], dict(pivots=dict(Shade=EAR, Lamp=(-.02, 1.45, 2.46)), points=dict(Sight=(1.0, 0, 1.6), Lamp=(.45, 1.72, 2.46))), m, (0, 0, -2.5)

# ====================================================== 몸통 ======================================================
def chest_light():
    """가벼운 조끼: 천 바탕에 앞뒤 방탄판 한 장씩, 앞판이 어깨에서 들린다."""
    f = torso
    skin(f, .02, .16, fr(sym([(.62, 2.12), (1.20, 2.0), (1.42, 1.1), (1.75, .1), (1.70, -2.05), (.4, -2.25)]), -4, 0), "canvas", (), .03); skin(f, .14, .38, fr(sym([(.50, 1.72), (.98, 1.60), (1.20, .7), (1.20, -.6), (.86, -1.05), (.3, -1.05)]), -4, 0), "shell", (), .04)
    skin(f, .14, .28, fr(sym([(.9, -1.18), (1.35, -1.18), (1.35, -1.72), (.9, -1.86)]), -4, 0), "paint2", (), .03); box((-1.86, 0, .35), (.12, .60, 1.35), .04, m="dark"); ribs((-1.93, 0, .35), (0, 0, 1), 6, .20, (.04, .42, .08), "rubber"); band([(-1.55, -.34, 2.0), (-1.72, -.2, 2.28), (-1.72, .2, 2.28), (-1.55, .34, 2.0)], .16, .08, "fabric", (0, 0, 1), 8)
    for z in (-.95, -1.50): skin(f, .03, .13, bx(-1.0, .95, -4, 4, z - .20, z + .20), "dark", (), .02)
    with both(): band([(-1.42, 1.06, 1.45), (-1.02, 1.06, 2.28), (-.15, 1.04, 2.66), (.40, 1.04, 2.52)], .60, .14, "canvas2"); band([(-1.0, 1.06, 2.36), (-.35, 1.05, 2.70), (.15, 1.04, 2.70)], .66, .10, "fabric"); cyl((.40, .72, 2.50), (.40, 1.36, 2.50), .09, 12, m="gun")
    F = part("Frame")
    skin(f, .02, .16, fr(sym([(.55, 1.70), (1.18, 1.78), (1.38, 1.0), (1.72, .1), (1.66, -2.05), (.4, -2.25)]), .15, 4), "canvas", (), .03)
    skin(f, .14, .42, fr(sym([(.42, 1.36), (.96, 1.52), (1.22, .7), (1.22, .0), (.92, -.42), (.3, -.52)]), 0, 4), "shell", (), .045); skin(f, .40, .50, fr(sym([(.16, 1.0), (.62, 1.12), (.80, .66), (.50, .52), (.16, .10)]), 0, 4), "paint2", (), .03)
    skin(f, .10, .28, fr(sym([(.66, -.62), (1.14, -.50), (1.28, -1.02), (.5, -1.12)]), 0, 4), "paint2", (), .03)
    with both(): band([(.42, 1.04, 2.46), (.82, 1.05, 2.16), (1.32, 1.06, 1.30)], .56, .12, "canvas2", k=10); buckle((1.12, 1.06, 1.78), .5, (0, -.45, 0))
    for y in (-.98, -.33, .33, .98):                                                                   # 탄창 주머니
        with grp(T(1.42 - .16 * y * y, y, -1.62, 0, 0, y * .32)): lx([(-.10, .28, -.46, .40, .04, .05), (.26, .27, -.42, .40, .06, .06)], "canvas", .03); box((.10, 0, .36), (.42, .60, .16), .05, m="canvas2"); box((.30, 0, .20), (.04, .14, .26), .01, m="dark")
    with grp(T(1.72, .90, 1.10, 0, 0, .42)): box((0, 0, 0), (.30, .42, .66), .05, m="dark"); hose([(0, .12, .3), (0, .14, .7), (-.06, .16, 1.0)], .035, "rubber"); led((.155, 0, .12), (.02, .20, .05)); [box((.155, 0, -.05 - .07 * k), (.02, .24, .03), 0, m="rubber") for k in range(3)]
    Fr = part("Front")
    def bu():
        with grp(T(.98, 1.80, -1.22, 0, 0, .95)): box((0, -.02, 0), (.44, .10, .86), .03, m="gun"); box((.10, .06, 0), (.20, .08, .34), .02, m="steel"); [box((-.02, .05, z), (.36, .05, .10), .01, m="dark") for z in (-.28, .28)]
    B = pair(bu, "Buckle")
    m = dict(Open=dict(length=1.9, tracks=dict(BuckleL=dict(rot=go((0, 0, 75), .05, .28)), BuckleR=dict(rot=go((0, 0, -75), .22, .45)), Front=dict(rot=go((0, -42, 0), .55, 1.45, .07))), events=[(.28, "thud"), (.45, "thud")]),
             Idle=dict(length=3.6, loop=True, tracks=dict(Front=dict(rot=[(0, (0, 0, 0)), (1.6, (0, -1.1, 0)), (3.6, (0, 0, 0))]))))
    return [F, Fr] + B, dict(pivots=dict(Front=(.40, 0, 2.50), BuckleL=(.72, 2.02, -1.22), BuckleR=(.72, -2.02, -1.22))), m, (0, 0, 0)

HB = [(-2.7, 1.36, -1.20, 1.80, 2.6), (-1.5, 1.42, -1.28, 1.90, 2.7), (-.5, 1.62, -1.45, 2.12, 2.8), (.5, 1.86, -1.62, 2.28, 2.9), (1.3, 1.78, -1.62, 2.24, 2.8), (2.0, 1.30, -1.35, 1.80, 2.5), (2.6, .98, -1.05, 1.12, 2.2)]
def chest_heavy():
    """중장 흉갑: 가운데 잠금 바퀴로 물린 두꺼운 앞문 두 짝이 옆 경첩에서 열리고, 배판은 앞으로 눕는다."""
    f = lambda o: tub(HB, o, "shell", 44, 22); arms = [lambda s=s: cyl((0, s * 1.75, 1.0), (0, s * 5, 1.0), 1.12, 28) for s in (-1, 1)]
    skin(f, -.06, .04, bx(-4, .35, -4, 4, -2.5, 2.35), "fabric", arms, 0)
    skin(f, .0, .34, fr(sym([(.70, 2.2), (1.55, 2.05), (1.95, 1.3), (2.6, -.35), (2.6, -1.0), (.5, -1.2)]), -4, -.35), "shell", arms, .05)
    for z0, z1, k in ((-1.72, -1.08, 0), (-2.34, -1.66, .06)): skin(f, .04 + k, .24 + k, bx(-4, .10, -4, 4, z0, z1), "paint2" if k else "shell", (), .04)
    skin(f, .02, .30, bx(-.55, .30, -4, 4, -2.3, -.1), "dark", (), .03)                                      # 옆구리 뼈대
    lz([(-1.9, .20, .36, .10), (-1.0, .30, .46, .12), (.9, .34, .50, .14), (1.9, .20, .40, .10)], "gun", .03, (-1.98, 0)); ribs((-2.30, 0, .15), (0, 0, 1), 7, .22, (.12, .60, .10), "dark"); led((-2.33, 0, 1.28), (.04, .34, .06))
    with both():
        lx([(-2.26, .30, .15, 1.25, .16, .16), (-1.80, .40, .02, 1.45, .16, .16)], "gun", .03, 1.05); [box((-2.27, 1.05, .40 + .2 * k), (.03, .40, .09), 0, m="rubber") for k in range(4)]
        band([(-1.50, 1.30, 1.7), (-1.05, 1.30, 2.36), (-.1, 1.28, 2.72), (.62, 1.30, 2.36)], .86, .24, "shell", k=14); band([(-1.2, 1.30, 2.02), (-.4, 1.30, 2.52), (.3, 1.29, 2.52)], .56, .42, "dark", k=10); bo((-.35, 1.30, 2.84), (0, 0, 1), .08)
        for z in (.10, -.95): cyl((.12, 2.40, z - .22), (.12, 2.40, z + .22), .15, 16, .01, m="gun")
    n = hollow("shell", [(2.20, .98), (2.24, 1.18), (2.86, 1.34), (2.92, 1.28), (2.90, 1.20), (2.30, .92)], (-.10, 0, 0)); cut(n, [box((1.0, 0, 2.6), (1.5, 4, 1.4), 0)]); one(soft(n, .02)); n = hollow("fabric", [(2.12, .90), (2.2, 1.02), (2.75, 1.16), (2.72, 1.05), (2.12, .8)], (-.10, 0, 0)); cut(n, [box((1.2, 0, 2.6), (1.5, 4, 1.4), 0)]); one(n)
    skin(f, .0, .20, bx(-4, 4, -4, 4, -2.69, -2.46), "gun", (), .03); [box((1.42, q * 1.0, -2.52), (.30, .22, .26), .03, m="gun") for q in (-1, 1)]
    band([(-1.55, -.42, 2.10), (-1.80, -.32, 2.45), (-1.80, .32, 2.45), (-1.55, .42, 2.10)], .16, .12, "gun", (1, 0, 0), 12)
    F = part("Frame")
    def door():
        ar = [lambda: cyl((0, 1.78, 1.0), (0, 5, 1.0), 1.10, 28)]
        skin(f, .0, .10, fr([(.03, -.75), (.03, 1.9), (.7, 2.2), (1.7, 2.0), (2.6, .5), (2.6, -.75)], .22, 4), "fabric", ar, 0)
        skin(f, .08, .42, fr([(.03, -.85), (.03, 1.62), (.70, 1.98), (1.60, 1.86), (2.6, .5), (2.6, -.85)], .22, 4), "shell", ar + [lambda: cyl((1, 0, .45), (4, 0, .45), .52, 32)], .05)
        skin(f, .38, .62, fr([(.62, .12), (.62, 1.05), (.92, 1.45), (1.45, 1.32), (1.72, .55), (1.40, -.05)], .5, 4), "paint2", (), .05)                    # 가슴 덧판
        skin(f, .36, .48, fr([(.55, -.70), (.75, -.28), (1.62, -.22), (1.85, -.70)], .5, 4), "dark", (), .03); [bo(p, n, .07) for p, n in (((2.12, .30, 1.42), (1, .1, .3)), ((2.02, .30, -.55), (1, .1, 0)))]
        for z in (.10, -.95): cyl((.12, 2.40, z + .24), (.12, 2.40, z + .62), .15, 16, .01, m="steel"); box((.34, 2.32, z + .43), (.42, .22, .32), .03, m="gun")
        c = hollow("shell", [(1.88, .92), (1.92, 1.20), (2.44, 1.40), (2.50, 1.32), (2.46, 1.24), (2.0, .9)], (.06, 0, 0)); cut(c, [box((-1.2, 0, 2.6), (3.0, 4, 2.4), 0), box((0, -1.97, 2.2), (4, 4, 3), 0)]); one(soft(c, .02))
    D = pair(door, "Front")
    # 잠금 바퀴의 받침은 앞문 R에 붙는다
    lathe([(1.95, .50), (2.20, .50), (2.26, .44), (2.26, .30), (2.10, .28)], "gun", 32, (0, 0, .45), (1, 0, 0)); [bo((2.25, .37 * cos(t), .45 + .37 * sin(t)), (1, 0, 0), .035) for t in np.arange(8) * pi / 4 + pi / 8]; sk.OBJ.insert(0, D[1]); D[1] = part("FrontR")
    cyl((2.12, 0, .45), (2.32, 0, .45), .20, 20, .02, m="steel"); [box((2.33, .20 * cos(t), .45 + .20 * sin(t)), (.10, .34, .11), .025, (t, 0, 0), m="shell") for t in np.arange(3) * 2 * pi / 3 + pi / 2]; cyl((2.30, 0, .45), (2.40, 0, .45), .11, 6, .01, m="gun"); led((2.405, 0, .45), (.01, .07, .07)); W = part("Lock")
    for z0, z1, k, w in ((-1.46, -.94, .10, 1.62), (-2.00, -1.38, .05, 1.52), (-2.50, -1.92, .0, 1.36)): skin(f, .02 + k, .24 + k, fr(sym([(w - .12, z1), (w, z1 - .1), (w - .08, z0 + .12), (.5, z0)]), .30, 4), "shell" if k != .05 else "paint2", (), .04)
    skin(f, -.06, .06, bx(.40, 4, -1.2, 1.2, -2.42, -1.05), "fabric", (), 0); cyl((1.42, -.85, -2.52), (1.42, .85, -2.52), .10, 12, .01, m="gun"); box((1.84, 0, -1.22), (.10, .46, .18), .02, m="hazard"); Be = part("Belly")
    m = dict(Open=dict(length=3.1, tracks=dict(Lock=dict(rot=[(0, (0, 0, 0)), (.12, (-8, 0, 0)), (.60, (124, 0, 0)), (.75, (120, 0, 0))]), Belly=dict(rot=go((0, 74, 0), .75, 1.45, .06)), FrontR=dict(rot=[(0, (0, 0, 0)), (1.05, (0, 0, 0)), (1.25, (0, 0, -5)), (2.15, (0, 0, -98)), (2.32, (0, 0, -91)), (2.5, (0, 0, -94))]), FrontL=dict(rot=[(0, (0, 0, 0)), (1.35, (0, 0, 0)), (1.55, (0, 0, 5)), (2.5, (0, 0, 98)), (2.68, (0, 0, 91)), (2.9, (0, 0, 94))])), events=[(.6, "thud"), (.75, "steam"), (1.45, "thud"), (2.15, "thud"), (2.5, "thud")]),
             Idle=dict(length=3.6, loop=True, tracks=dict(Belly=dict(rot=[(0, (0, 0, 0)), (1.6, (0, 1.4, 0)), (3.6, (0, 0, 0))]))))
    return [F] + D + [W, Be], dict(pivots=dict(FrontL=(.12, 2.40, 0), FrontR=(.12, -2.40, 0), Lock=(2.2, 0, .45), Belly=(1.42, 0, -2.52)), parent=dict(Lock="FrontR"), points=dict(Fx=(2.4, 0, .3))), m, (0, 0, 0)

SHO = 2.28
def shoulder_pair():
    """어깨 장갑 한 쌍: 큰 겉판 아래로 겹판 셋이 접힌다. PadL·PadR이 서로 떨어진 물체다."""
    Z0 = -.12; w3 = lambda r, a: (SHO + r * cos(math.radians(a)), Z0 + r * sin(math.radians(a)))
    def bent(a0, a1, r, w0, w1, m, t=.16, drop=.30, k=5, b=.035, dr=0.0):
        """어깨 둘레를 a0도(위)에서 a1도(바깥 아래)로 감싸는 꺾인 판. 앞뒤 귀가 아래로 접힌다."""
        S = []
        for i in range(k): u = i / (k - 1); w = w0 + (w1 - w0) * u; R_ = r + dr * u; S.append([(x * w, *w3(R_ - d, a0 + (a1 - a0) * u)) for x, d in ((-1, drop), (-.66, 0), (.66, 0), (1, drop), (1, drop + t), (.66 - .04, t), (-.66 + .04, t), (-1, drop + t))])
        return loft(S, m, b)
    def pad():
        bent(118, 34, 1.42, 1.02, 1.30, "shell", .20, .34); bent(104, 50, 1.54, .66, .86, "paint2", .16, .10); bent(112, 20, 1.24, .92, 1.10, "fabric", .12, .30)
        for q in (-1, 1):
            [bo((q * 1.12, *w3(1.27, a)), (q * .7, cos(math.radians(a)), sin(math.radians(a))), .065) for a in (102, 48)]
            cyl((q * .98, SHO, Z0), (q * 1.30, SHO, Z0), .27, 20, .03, m="gun"); cyl((q * 1.29, SHO, Z0), (q * 1.35, SHO, Z0), .14, 6, .01, m="steel"); poly([(q * .99, Z0 + .1), (q * 1.17, Z0 + .1), (q * 1.17, Z0 + 1.0), (q * .99, Z0 + 1.0)], SHO - .20, SHO + .20, .03, m="gun")
        with grp(T(0, *w3(1.50, 118), pi * -.02)): box((0, -.02, .10), (1.70, .14, .52), .05, m="shell"); box((0, -.10, .10), (1.3, .06, .30), .02, m="dark"); led((0, .055, .28), (.5, .02, .06))          # 목을 지키는 턱
        [box((x, *w3(1.625, 78)), (.09, .52, .06), .015, (math.radians(-12), 0, 0), m="dark") for x in (-.36, -.18, 0, .18, .36)]; box((0, *w3(1.62, 55)), (.62, .10, .03), .005, (math.radians(-35), 0, 0), m="hazard")
        band([(-.92, SHO, -.05), (-.90, SHO + .05, -.75), (-.55, SHO + .10, -1.15), (.55, SHO + .10, -1.15), (.90, SHO + .05, -.75), (.92, SHO, -.05)], .30, .07, "canvas2", (0, 1, 0), 20)
    P = pair(pad, "Pad"); L = []; piv, par = {}, {}
    for i, (a0, a1, r, w0, w1, m_) in enumerate(((44, 6, 1.32, 1.22, 1.16, "shell"), (16, -20, 1.24, 1.12, 1.02, "paint2"), (-10, -48, 1.17, 1.00, .80, "shell"))):
        def lame():
            bent(a0, a1, r, w0, w1, m_, .13, .28, 4, .03, .06); bent(a1 + 9, a1 + 3, r + .085, w1 * .60, w1 * .60, "dark", .05, .02, 2, .01)
        L += pair(lame, f"Lame{i}")
    for s, y in (("L", 1), ("R", -1)):
        piv["Pad" + s] = (0, y * SHO, 0); par["Pad" + s] = None
        for i in range(3): piv[f"Lame{i}{s}"] = (0, y * SHO, Z0); par[f"Lame{i}{s}"] = "Pad" + s if i == 0 else f"Lame{i - 1}{s}"
    m = dict(Walk=dict(length=1.1, loop=True, tracks={}), Deploy=dict(length=1.5, tracks={}, events=[(.5, "thud"), (.75, "thud"), (1.0, "thud")]), Idle=dict(length=3.6, loop=True, tracks={}))
    for s, q in (("L", 1), ("R", -1)):
        m["Walk"]["tracks"]["Pad" + s] = dict(rot=wob((1.5, 6 * q, 0), 1.1)); m["Idle"]["tracks"]["Pad" + s] = dict(rot=wob((1.6 * q, 0, 0), 3.6)); m["Deploy"]["tracks"]["Pad" + s] = dict(rot=back((q * 14, 0, 0), .1, .8))
        for i in range(3): m["Walk"]["tracks"][f"Lame{i}{s}"] = dict(rot=lin(lambda u: (q * 2.4 * (cos(i * .7) - cos(4 * pi * u - i * .7)), 0, 0), 1.1)); m["Deploy"]["tracks"][f"Lame{i}{s}"] = dict(rot=back((q * 17, 0, 0), .15 + .22 * (2 - i), .5 + .22 * (2 - i), .1))
    return P + L, dict(pivots=piv, tree=par), m, (0, 0, -1.72)

# ====================================================== 팔 ======================================================
def arm(rows, off, m="shell", n=32, k=14):
    """팔뚝을 감싸는 통(X축). rows = (x, 반폭y, 반높이z, 각진 정도)"""
    return loft([[(x, se(cos(t), e) * (a + off), se(sin(t), e) * (b + off)) for t in np.arange(n) * 2 * pi / n] for x, a, b, e in smooth(rows, k)], m, 0)
FA = [(-2.75, .66, .62, 2.3), (-2.0, .66, .62, 2.3), (-1.0, .58, .54, 2.3), (-.2, .48, .44, 2.3), (.05, .48, .43, 2.3)]
def gauntlet_tool():
    """왼팔 팔뚝 장치: 뚜껑이 젖혀지고 화면이 눈 쪽으로 선다. 팔 안쪽은 천 소매."""
    f = lambda o: arm(FA, o)
    skin(f, .0, .10, bx(-2.7, -.02, -3, 3, -3, 3), "canvas2", (), .02)
    for x in (-2.35, -1.45, -.45): skin(f, .08, .16, bx(x - .11, x + .11, -3, 3, -3, .2), "fabric", (), .015); buckle((x, -.0, -.74 + .08 * (x + 2.3)), .30, (0, pi / 2, 0))
    skin(f, .09, .25, sd([(-2.62, -.22), (-2.3, -.38), (-.6, -.30), (-.18, -.05), (-.18, 2), (-2.62, 2)], -3, 3), "shell", (), .035)
    skin(f, .22, .32, sd([(-2.45, -.10), (-1.9, -.22), (-1.5, .02), (-1.5, .32), (-2.45, .32)], -3, 3), "paint2", (), .03)
    d = lx([(-2.40, .44, .60, .92, .08, .02), (-2.15, .56, .60, 1.02, .08, .02), (-.75, .52, .55, 1.0, .08, .02), (-.50, .40, .50, .86, .08, .02)], "dark", .03); cut(d, [box((-1.45, 0, 1.0), (1.30, .86, .16), 0)]); one(d)
    cyl((-2.10, .50, 1.03), (-.80, .50, 1.03), .055, 12, m="gun")
    # 바깥쪽: 도구 자루 둘, 안쪽: 돌림 손잡이와 꽂개
    for z, c in ((.30, "gun"), (.02, "orange")): cyl((-1.30, .88, z), (-.28, .76, z - .02), .085, 14, .01, m=c); cyl((-.30, .76, z - .02), (-.05, .73, z - .03), .045, 10, r2=.02, m="steel")
    box((-.95, .74, .17), (.22, .34, .56), .04, m="dark"); box((-.50, .66, .17), (.14, .30, .50), .04, m="dark"); box((-1.9, -.86, .30), (.60, .24, .34), .04, m="dark"); [cyl((-2.05 + .28 * k, -.90, .30), (-2.05 + .28 * k, -1.02, .30), .08, 12, m="steel") for k in range(2)]; hose([(-1.62, -.88, .30), (-1.25, -.98, .22), (-.7, -.80, .1), (-.15, -.68, .16)], .045); hose([(-2.28, .5, .8), (-2.62, .62, .95), (-2.95, .66, 1.25)], .03, "gun"); cyl((-2.2, .48, .78), (-2.42, .55, .84), .07, 12, m="gun")
    skin(f, .02, .20, bx(-.22, .0, -3, 3, -3, 3), "gun", (), .025)                                                          # 손목 고리
    loft([[(x, y, z) for y, z in ((-w, h - .10), (-w * .8, h), (w * .8, h), (w, h - .10), (w * .8, h - .08), (-w * .8, h - .08))] for x, w, h in ((-.05, .46, .62), (.35, .52, .58), (.95, .50, .50))], "shell", .02); ribs((.5, 0, .565), (1, 0, 0), 4, .15, (.07, .66, .05), "dark")
    F = part("Frame")
    lx([(-2.14, .44, 1.02, 1.13, .04, .02), (-2.02, .52, 1.02, 1.20, .07, .02), (-.92, .50, 1.02, 1.20, .07, .02), (-.80, .42, 1.02, 1.13, .04, .02)], "shell", .025); lx([(-1.80, .30, 1.17, 1.25, .04, .02), (-1.12, .28, 1.17, 1.25, .04, .02)], "paint2", .02); box((-.88, -.18, 1.185), (.05, .26, .05), 0, m="hazard"); box((-1.45, -.53, 1.09), (.36, .08, .12), .02, m="steel"); led((-1.95, 0, 1.19), (.05, .30, .04)); cyl((-2.0, .50, 1.03), (-1.7, .50, 1.03), .075, 12, m="steel"); cyl((-1.2, .50, 1.03), (-.9, .50, 1.03), .075, 12, m="steel"); L = part("Lid")
    box((-1.45, 0, .955), (1.24, .80, .05), .015, m="gun"); box((-1.45, 0, .983), (1.10, .68, .006), 0, m="scrn"); z = .989
    for R_ in (.28, .18, .09): ring((-1.62, -.02, z), (0, 0, 1), R_, .006, 28, "EmitCoil")
    box((-1.62, -.02, z), (.60, .008, .004), 0, m="EmitCoil"); box((-1.62, -.02, z), (.008, .60, .004), 0, m="EmitCoil"); [box((-1.12, -.24 + .11 * k, z), (.10 + .05 * ((k * 3) % 4), .05, .004), 0, m="EmitCoil" if k != 3 else "EmitAmber") for k in range(5)]; box((-1.55, .12, z), (.05, .05, .006), 0, m="EmitAmber"); Sc = part("Screen")
    cyl((-2.28, 0, .90), (-2.28, 0, 1.06), .13, 16, .02, m="gun"); [box((-2.28 + .11 * cos(t), .11 * sin(t), 1.0), (.05, .03, .10), 0, (0, 0, t), m="dark") for t in np.arange(6) * pi / 3]; Dl = part("Dial")
    m = dict(Open=dict(length=1.5, tracks=dict(Lid=dict(rot=[(0, (0, 0, 0)), (.10, (1.5, 0, 0)), (.6, (-128, 0, 0)), (.75, (-119, 0, 0)), (.9, (-122, 0, 0))]), Screen=dict(pos=[(0, (0, 0, 0)), (.55, (0, 0, 0)), (.9, (0, 0, .012))], rot=go((30, 0, 0), .6, 1.1)), Dial=dict(rot=[(0, (0, 0, 0)), (.9, (0, 0, 0)), (1.4, (0, 0, 60))])), events=[(.1, "beep"), (.6, "thud"), (1.2, "beep")]),
             Idle=dict(length=3.0, loop=True, tracks=dict(Dial=dict(rot=[(0, (0, 0, 0)), (1, (0, 0, 0)), (1.3, (0, 0, 30)), (2.2, (0, 0, 30)), (2.5, (0, 0, 0))]))))
    return [F, L, Sc, Dl], dict(pivots=dict(Lid=(-1.45, .50, 1.03), Screen=(-1.45, -.40, .955), Dial=(-2.28, 0, .9)), points=dict(Screen=(-1.45, 0, .99))), m, None

def gauntlet_power():
    """때리는 유압 장갑(오른손): 주먹 앞의 쇳덩이가 양옆 유압통의 막대에 매달려 뒤로 당겨졌다가 튀어 나간다."""
    f = lambda o: arm([(x, a + .06, b + .06, e) for x, a, b, e in FA], o)
    skin(f, .0, .10, bx(-2.7, -.02, -3, 3, -3, 3), "rubber", (), .02); skin(f, .08, .30, bx(-2.62, -1.42, -3, 3, -3, 3), "shell", [bx(-3, 0, -.42, .42, -3, 0)], .045); skin(f, .08, .28, bx(-1.30, -.10, -3, 3, -3, 3), "shell", [bx(-3, 0, -.34, .34, -3, 0)], .045); skin(f, .05, .20, bx(-1.5, -1.2, -3, 3, -3, 3), "dark", (), .02)
    lx([(-2.55, .34, .85, 1.14, .10, .02), (-2.2, .42, .85, 1.34, .14, .02), (-1.0, .40, .70, 1.28, .14, .02), (-.55, .30, .60, .98, .10, .02)], "gun", .035); cyl((-2.35, 0, 1.36), (-1.55, 0, 1.36), .23, 20, .04, m="shell"); [ring((x, 0, 1.36), (1, 0, 0), .235, .025, 20, "dark") for x in (-2.12, -1.78)]
    for s in (-1, 1):
        cyl((-2.15, s * .98, .05), (-.05, s * .98, .05), .25, 24, .03, m="gun"); [cyl((x, s * .98, .05), (x + .14, s * .98, .05), .285, 24, .02, m="dark") for x in (-2.2, -1.2, -.18)]; cyl((-2.35, s * .98, .05), (-2.15, s * .98, .05), .13, 6, .01, m="steel")
        [box((x, s * .80, .05), (.30, .30, .44), .04, m="dark") for x in (-1.80, -.55)]; hose([(-1.98, s * .98, .30), (-1.95, s * .82, .85), (-1.9, s * .42, 1.1)], .06); hose([(-.42, s * .98, .30), (-.6, s * .85, .75), (-.85, s * .40, 1.0)], .05)
        poly([(-.15, -.18), (.60, -.16), (.80, -.10), (.80, .10), (.60, .16), (-.15, .18)], *sorted((s * .60, s * .68)), .02, m="steel")
    cyl((.70, -.66, 0), (.70, .66, 0), .13, 16, .01, m="rubber"); [ring((.70, y, 0), (0, 1, 0), .13, .02, 14, "fabric") for y in np.linspace(-.45, .45, 7)]; F = part("Frame")
    # 쇳덩이
    lx([(1.08, .92, -.66, .70, .20, .20), (1.30, 1.0, -.74, .80, .22, .22), (1.95, .96, -.70, .76, .24, .24), (2.20, .80, -.54, .60, .20, .20)], "gun", .05); lx([(1.16, 1.06, -.52, .60, .18, .18), (1.36, 1.10, -.56, .66, .2, .2), (1.72, 1.10, -.56, .66, .2, .2), (1.84, 1.04, -.48, .58, .16, .16)], "shell", .04)
    for y in (-.54, -.18, .18, .54): loft([[(x, y + a * w, .03 + b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, w, h in ((2.10, .155, .46), (2.34, .14, .40), (2.48, .085, .26))], "edge", .03)
    poly([(-.35, .66), (.05, .74), (1.15, .82), (1.35, .92), (1.35, .72), (1.10, .62), (.05, .58), (-.35, .52)], -.62, .62, .03, m="shell"); [bo((x, y, .77 + .04 * x), (0, 0, 1), .05) for x in (.35, .95) for y in (-.45, .45)]; box((.65, 0, .79), (.50, .60, .06), .02, (0, -.07, 0), m="dark"); box((1.55, 0, .80), (.34, .9, .03), .01, m="hazard")
    for s in (-1, 1): cyl((-1.5, s * .98, .05), (1.32, s * .98, .05), .105, 16, m="edge"); cyl((1.0, s * .98, .05), (1.24, s * .98, .05), .20, 6, .02, m="dark")
    Rm = part("Ram")
    Ve = pair(lambda: lx([(-2.10, .16, 1.02, 1.10, .03, .02), (-1.15, .16, .99, 1.07, .03, .02)], "paint2", .015, .55), "Vent"); cyl((-1.1, 0, 1.24), (-1.1, 0, 1.345), .17, 20, m="dark"); cyl((-1.1, 0, 1.344), (-1.1, 0, 1.35), .14, 20, m="white"); box((-1.1, .05, 1.356), (.02, .14, .008), 0, m="orange"); G = part("Gauge")
    m = dict(Fire=dict(length=1.2, tracks=dict(Ram=dict(pos=[(0, (0, 0, 0)), (.32, (-.022, 0, 0)), (.40, (-.024, 0, 0)), (.46, (.062, 0, 0)), (.54, (.054, 0, 0)), (.66, (.056, 0, 0)), (1.08, (-.002, 0, 0)), (1.2, (0, 0, 0))]), Gauge=dict(rot=[(0, (0, 0, 0)), (.38, (0, 0, -110)), (.46, (0, 0, 40)), (.8, (0, 0, -15)), (1.1, (0, 0, 0))]), VentL=dict(rot=[(0, (0, 0, 0)), (.46, (0, 0, 0)), (.56, (52, 0, 0)), (.85, (48, 0, 0)), (1.15, (0, 0, 0))]), VentR=dict(rot=[(0, (0, 0, 0)), (.46, (0, 0, 0)), (.56, (-52, 0, 0)), (.85, (-48, 0, 0)), (1.18, (0, 0, 0))])), events=[(.46, "thud"), (.47, "spark"), (.56, "steam")]),
             Idle=dict(length=2.4, loop=True, tracks=dict(Gauge=dict(rot=wob((0, 0, 7), 2.4)), Ram=dict(pos=wob((.0008, 0, 0), 2.4)))))
    return [F, Rm] + Ve + [G], dict(pivots=dict(VentL=(-1.6, .40, 1.05), VentR=(-1.6, -.40, 1.05), Gauge=(-1.1, 0, 1.3)), points=dict(Fx=(2.5, 0, .03), Muzzle=(2.5, 0, .03))), m, None

# ====================================================== 다리 ======================================================
def boots_mag():
    """자석 장화: 두꺼운 밑창 코일이 옆으로 비치고, 네 귀의 집게가 바닥을 문다. BootL·BootR은 서로 떨어진 물체다."""
    Y = 1.15; H_ = [(.75, .98, -.92, .58, 2.6), (1.35, .72, -.86, .60, 2.4), (2.2, .72, -.78, .62, 2.3), (3.3, .80, -.84, .72, 2.3)]
    def boot():
        with grp(T(0, Y, 0)):
            f = lambda o: tub(H_, o, "shell", 32, 12); skin(f, -.10, .02, bx(-3, 3, -3, 3, .80, 3.26), "rubber", (), 0)
            for z in (1.18, 1.36, 1.54): skin(f, .0, .07, bx(-3, 3, -3, 3, z - .06, z + .06), "fabric", (), .02)
            skin(f, .02, .20, sd([(-.05, 1.72), (2, 1.62), (2, 3.35), (.25, 3.12), (-.05, 2.8)], -3, 3), "shell", (), .04); skin(f, .17, .28, fr(sym([(.30, 3.02), (.40, 2.7), (.34, 1.95), (.16, 1.78)]), 0, 3), "paint2", (), .03)
            skin(f, .02, .14, bx(-3, -.15, -3, 3, 1.75, 2.95), "shell", [bx(-3, 0, -.2, .2, 1, 4)], .035); [skin(f, .02, .11, bx(-.75, .3, -3, 3, z - .10, z + .10), "canvas2", (), .015) for z in (2.05, 2.65)]; skin(f, -.06, .10, bx(-3, 3, -3, 3, 3.12, 3.28), "fabric", (), .03)
            # 발등
            lx([(-1.0, .50, .42, 1.12, .20, .04), (-.70, .60, .42, 1.30, .22, .04), (.35, .62, .42, 1.42, .30, .04), (1.05, .64, .42, 1.12, .30, .04), (1.70, .60, .42, .88, .24, .04), (2.02, .44, .42, .70, .16, .04)], "dark", .04)
            lx([(1.02, .67, .46, 1.17, .30, .06), (1.62, .64, .46, .97, .26, .06), (2.02, .50, .46, .82, .18, .06), (2.12, .38, .46, .66, .10, .06)], "shell", .035); [loft([[(x + d, y * w, z + c - d * .3) for y, c in ((-1, -.34), (-.62, .02), (.62, .02), (1, -.34), (1, -.42), (-1, -.42))] for d in (0, .32)], "shell" if i % 2 else "paint2", .025) for i, (x, w, z) in enumerate(((.74, .68, 1.33), (.46, .68, 1.45), (.18, .67, 1.53)))]
            cyl((0, -.72, 1.10), (0, .72, 1.10), .26, 20, .03, m="gun"); [bo((0, q * .72, 1.10), (0, q, 0), .11) for q in (-1, 1)]; box((-1.02, 0, .95), (.22, .56, .62), .05, m="gun"); led((-1.14, 0, 1.08), (.02, .30, .05))
            # 자석 밑창
            lx([(-1.12, .54, .0, .16, .03, .03), (-.9, .66, .0, .16, .03, .03), (1.6, .72, .0, .16, .03, .03), (2.18, .50, .0, .16, .03, .03)], "gun", .02); lx([(-1.08, .52, .32, .46, .03, .03), (-.9, .64, .32, .46, .03, .03), (1.6, .70, .32, .46, .03, .03), (2.14, .48, .32, .46, .03, .03)], "gun", .02)
            lx([(-.96, .46, .14, .34, .02, .02), (1.6, .60, .14, .34, .02, .02), (1.98, .42, .14, .34, .02, .02)], "dark", 0)
            for x in (-.42, .42, 1.26): cyl((x, -.67, .24), (x, .67, .24), .075, 12, m="EmitCoil"); [box((x, q * .58, .24), (.44, .16, .19), .03, m="copper") for q in (-1, 1)]
    B = pair(boot, "Boot"); C = []; piv = dict(BootL=(0, Y, 1.10), BootR=(0, -Y, 1.10)); par = dict(BootL=None, BootR=None); at = dict(A=(1.55, .74, .33, .75), B=(1.55, -.74, .33, -.75), C=(-.72, .66, .33, 2.35), D=(-.72, -.66, .33, -2.35))
    for k, (x, y, z, a) in at.items():
        def claw():
            with grp(T(x, Y + y, z, 0, 0, a) @ Matrix.Diagonal((.64, .9, .66, 1))): poly([(-.14, .12), (.16, .14), (.62, .02), (.80, -.22), (.82, -.50), (.70, -.50), (.60, -.24), (.40, -.10), (-.10, -.14)], -.13, .13, .025, m="shell"); poly([(.64, -.18), (.82, -.20), (.80, -.50), (.70, -.50)], -.09, .09, .01, m="edge"); cyl((0, -.20, 0), (0, .20, 0), .12, 14, .01, m="steel"); box((-.05, 0, 0), (.26, .34, .20), .03, m="gun")
        P = pair(claw, "Claw" + k); C += P; piv[P[0].name] = (x, Y + y, z); piv[P[1].name] = (x, -(Y + y), z); par[P[0].name], par[P[1].name] = "BootL", "BootR"
    def tr(fn): return {f"Claw{k}{s}": about((sin(at[k][3]) * q, -cos(at[k][3]), 0), fn(.04 * i + .1 * (q < 0), i)) for i, k in enumerate("ABCD") for s, q in (("L", 1), ("R", -1))}
    m = dict(Use=dict(length=1.1, tracks=tr(lambda d, i: [(0, 0), (.02 + d, 0), (.32 + d, 58), (.42 + d, 60), (.52 + d, -2), (.62 + d, 3), (.75 + d, 0)]), events=[(.55, "thud"), (.65, "thud")]),
             Deploy=dict(length=1.3, tracks=tr(lambda d, i: [(0, 105), (.1 + d * 2.5, 105), (.5 + d * 2.5, -3), (.62 + d * 2.5, 2), (.72 + d * 2.5, 0)]), events=[(.5, "thud"), (.6, "thud"), (.7, "thud"), (.8, "thud")]))
    return B + C, dict(pivots=piv, tree=par, points=dict(Fx=(.4, 0, 0))), m, (0, 0, 13.2)

HIP, KNEE, ANK = (0, -.10), (.02, -4.55), (0, -8.45)
def exo_legs():
    """다리 외골격: 허리 고리, 바깥으로 지나는 다리뼈, 무릎 뒤 유압 막대, 발판. Walk = 한 걸음 주기."""
    hb = [(-.75, 1.22, -1.32, 1.90, 2.5), (0, 1.26, -1.34, 1.92, 2.5), (.75, 1.24, -1.24, 1.80, 2.5)]; f = lambda o: tub(hb, o, "shell", 44, 8)
    skin(f, .0, .12, bx(-3, 3, -4, 4, -.36, .44), "fabric", (), .02); skin(f, .10, .30, sd([(-3, -.55), (-.7, -.55), (.55, -.30), (.55, .28), (-.7, .62), (-3, .62)], -4, 4), "shell", (), .045); skin(f, .11, .22, bx(.62, 3, -4, 4, -.22, .30), "dark", (), .02); box((1.52, 0, .04), (.16, .80, .60), .05, m="gun"); box((1.61, 0, .04), (.05, .46, .30), .02, m="steel")
    lz([(-.85, .26, .72, .16), (-.55, .40, .95, .18), (.85, .42, 1.0, .18), (1.10, .28, .80, .16)], "gun", .04, (-1.86, 0)); lz([(-.35, .06, .66, .05), (.70, .06, .66, .05)], "shell", .02, (-2.30, 0)); [led((-2.37, -.36 + .24 * k, .18), (.02, .15, .30)) for k in range(4)]
    with both(): hose([(-1.9, .9, -.3), (-1.8, 1.7, -.75), (-1.1, 2.15, -.72), (-.45, 2.2, -.5)], .08); cyl((HIP[0], 1.85, HIP[1]), (HIP[0], 2.16, HIP[1]), .56, 28, .03, m="gun"); [bo((.51 * cos(t), 2.15, HIP[1] + .51 * sin(t)), (0, 1, 0), .035) for t in np.arange(6) * pi / 3 + .5]
    F = part("Frame"); kx, kz = KNEE; az = ANK[1]
    def thigh():
        cyl((0, 2.16, HIP[1]), (0, 2.46, HIP[1]), .46, 28, .03, m="shell"); cyl((0, 2.45, HIP[1]), (0, 2.50, HIP[1]), .22, 8, .01, m="steel"); poly([(-.30, -.35), (.36, -.35), (.46, -1.3), (.40, -2.6), (.26, -4.15), (-.24, -4.15), (-.30, -2.6), (-.40, -1.3)], 2.12, 2.36, .04, m="shell"); poly([(-.16, -1.0), (.24, -1.0), (.26, -2.4), (.12, -3.4), (-.14, -3.4), (-.18, -2.4)], 2.34, 2.42, .02, m="paint2"); led((.04, 2.425, -1.5), (.06, .02, .5))
        cyl((kx, 1.92, kz), (kx, 2.14, kz), .44, 28, .03, m="gun"); poly([(-.26, -3.8), (.28, -3.8), (.42, kz), (.20, kz - .36), (-.18, kz - .36), (-.40, kz)], 2.12, 2.30, .03, m="gun")
        for z, r in ((-1.75, 1.0), (-3.1, .92)): n = hollow("dark" if z < -2 else "shell", [(z - .24, r), (z - .24, r + .10), (z + .24, r + .14), (z + .24, r + .03)], (0, 1.0, 0)); cut(n, [box((-1.4 if z > -2 else 1.4, .8, z), (2.2, 3, 1), 0)]); one(soft(n, .025)); box((.0, 2.05, z), (.44, .26, .40), .04, m="gun")
        band([(-.05, 2.0, -1.75), (-.85, 1.65, -1.75), (-1.06, 1.0, -1.75), (-.8, .28, -1.75), (0, .0, -1.75)], .34, .06, "canvas2", (0, 0, 1)); band([(.05, 1.95, -3.1), (.78, 1.6, -3.1), (.98, 1.0, -3.1), (.75, .32, -3.1), (0, .06, -3.1)], .34, .06, "canvas2", (0, 0, 1))
        box((-.42, 2.24, -1.25), (.30, .20, .30), .04, m="gun")
    Th = pair(thigh, "Thigh")
    def shin():
        cyl((kx, 2.30, kz), (kx, 2.52, kz), .40, 28, .03, m="shell"); cyl((kx, 2.51, kz), (kx, 2.56, kz), .20, 6, .01, m="steel"); s = poly([(kx - .30, kz - .10), (kx + .30, kz - .10), (.38, -5.6), (.28, -7.2), (.20, az + .15), (-.20, az + .15), (-.26, -7.2), (-.36, -5.6)], 2.06, 2.40, .04, m="shell"); cut(s, [poly([(-.14, -5.7), (.18, -5.7), (.14, -7.0), (-.12, -7.0)], 1, 3, 0)]); one(s); cyl((0, 2.22, -5.6), (0, 2.22, -7.1), .07, 12, m="steel")
        cyl((0, 1.80, az), (0, 2.42, az), .28, 24, .03, m="gun"); cyl((0, 2.41, az), (0, 2.46, az), .14, 6, .01, m="steel")
        g = lambda o: tub([(-7.9, .62, -.62, .62, 2.3), (-6.4, .74, -.80, .74, 2.3), (-4.9, .82, -.78, .80, 2.3)], o, "shell", 28, 8)
        with grp(T(0, 1.02, 0)): skin(g, .06, .24, sd([(.1, -7.6), (3, -7.6), (3, -4.95), (.35, -4.95), (.1, -5.5)], -3, 3), "shell", (), .04); skin(g, .22, .34, fr([(-.34, -5.2), (.34, -5.2), (.42, -5.9), (.24, -7.2), (-.24, -7.2), (-.42, -5.9)], .2, 3), "paint2", (), .03); skin(g, .02, .10, bx(-3, .3, -3, 3, -6.1, -5.7), "canvas2", (), .02); skin(g, .02, .10, bx(-3, .3, -3, 3, -7.4, -7.05), "canvas2", (), .02)
        box((.0, 1.95, -5.9), (.40, .30, .40), .04, m="gun"); box((.0, 1.88, -7.2), (.34, .42, .34), .04, m="gun"); box((-.44, 2.22, -5.75), (.34, .20, .30), .04, m="gun")
    Sh = pair(shin, "Shin")
    def foot():
        poly([(-.26, az), (.26, az), (.42, -9.12), (-.42, -9.12)], 1.74, 1.98, .03, m="shell"); lx([(-1.15, .52, -9.42, -9.22, .04, .02), (-.8, .74, -9.42, -9.18, .04, .02), (1.1, .78, -9.42, -9.18, .04, .02)], "gun", .025, 1.05); lx([(1.16, .76, -9.42, -9.18, .04, .02), (1.75, .70, -9.42, -9.20, .04, .02), (2.1, .48, -9.42, -9.26, .03, .02)], "gun", .025, 1.05)
        [box((x, 1.05, -9.45), (.20, 1.30 if x < 1.7 else 1.05, .10), .02, m="rubber") for x in (-.85, -.4, .05, .5, .95, 1.35, 1.75)]; box((-1.12, 1.05, -8.95), (.16, .70, .52), .04, (0, .12, 0), m="shell"); band([(.75, 1.80, -9.2), (.75, 1.68, -8.62), (.75, 1.05, -8.40), (.75, .42, -8.62), (.75, .30, -9.2)], .30, .07, "canvas2", (1, 0, 0), 12); box((0, 1.80, -9.16), (.95, .24, .16), .03, m="dark")
    Fo = pair(foot, "Foot"); A, B = V((-.50, 2.52, -1.25)), V((-.56, 2.52, -5.75)); d = (B - A).normalized(); y = V((0, 1, 0))
    def cy(): cyl(A, A + d * 2.35, .15, 18, .015, m="gun"); cyl(A + d * 2.15, A + d * 2.42, .18, 18, .015, m="dark"); cyl(A - y * .30, A + y * .16, .10, 14, m="steel"); cyl(A - y * .13, A + y * .13, .19, 16, .01, m="dark"); cyl(A + d * .35, A + d * .55, .165, 18, m="hazard")
    def ro(): cyl(A + d * 1.0, B, .085, 16, m="edge"); cyl(B - y * .30, B + y * .16, .10, 14, m="steel"); cyl(B - y * .13, B + y * .13, .17, 16, .01, m="dark")
    Cy, Ro = pair(cy, "Cyl"), pair(ro, "Rod"); piv, par = {}, {}
    for s, q in (("L", 1), ("R", -1)):
        piv.update({"Thigh" + s: (0, q * 2.2, HIP[1]), "Shin" + s: (kx, q * 2.2, kz), "Foot" + s: (0, q * 2.2, az), "Cyl" + s: (A.x, q * A.y, A.z), "Rod" + s: (B.x, q * B.y, B.z)}); par.update({"Shin" + s: "Thigh" + s, "Foot" + s: "Shin" + s, "Cyl" + s: "Thigh" + s, "Rod" + s: "Shin" + s})
    K_ = V((kx, 0, kz)); A0, B0 = V((A.x, 0, A.z)), V((B.x, 0, B.z)); ang = lambda v: math.degrees(math.atan2(-v.z, v.x)); L1, L2 = 4.45, 3.90    # ang: +Y 회전이면 커지는 각
    def leg(tracks, s, fh, fk, fa, T_, n=24):
        """엉덩이·무릎·발목 각도로 다리 하나의 자취를 적고, 유압 막대가 늘 서로를 겨누게 맞춘다."""
        def cyl_(u): b = Matrix.Rotation(math.radians(fk(u)), 3, "Y") @ (B0 - K_) + K_; return (0, ang(b - A0) - ang(B0 - A0), 0)
        for nm, g in (("Thigh", lambda u: (0, fh(u), 0)), ("Shin", lambda u: (0, fk(u), 0)), ("Foot", lambda u: (0, fa(u), 0)), ("Cyl", cyl_), ("Rod", lambda u: (0, cyl_(u)[1] - fk(u), 0))): tracks[nm + s] = dict(rot=lin(g, T_, n), ease="linear")
    drop = lambda h, k: .1 * (L1 * cos(math.radians(h)) + L2 * cos(math.radians(h + k)) - L1 - L2)                                                # 다리가 굽은 만큼 허리가 내려온다
    HK = [(-26, 4), (-19, 16), (-8, 9), (4, 5), (15, 9), (14, 34), (-6, 60), (-24, 42)]                        # 걸음 여덟 자세: (엉덩이, 무릎)
    def per(k, i): a = [h[i] for h in HK]; x = (k % 1) * 8; j = int(x); t = x - j; p, q, r, w = (a[(j + o) % 8] for o in (-1, 0, 1, 2)); return .5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - w) * t * t + (3 * q - p - 3 * r + w) * t ** 3)
    FT = [-14, 0, 0, 0, 10, 30, 22, -8]; foot_ = lambda u: -(per(u, 0) + per(u, 1)) + (lambda x: FT[int(x) % 8] + (FT[(int(x) + 1) % 8] - FT[int(x) % 8]) * (x % 1))((u % 1) * 8)                       # 발바닥의 땅에 대한 각
    T_ = 1.15; w = {}; leg(w, "L", lambda u: per(u, 0), lambda u: per(u, 1), foot_, T_); leg(w, "R", lambda u: per(u + .5, 0), lambda u: per(u + .5, 1), lambda u: foot_(u + .5), T_)
    w["Frame"] = dict(pos=lin(lambda u: (0, -.012 * sin(2 * pi * u), max(drop(per(u, 0), per(u, 1)), drop(per(u + .5, 0), per(u + .5, 1)))), T_, 24), rot=lin(lambda u: (1.2 * sin(2 * pi * u), 0, 2.5 * cos(2 * pi * u) - 2.5), T_, 24), ease="linear")
    def e(u): t = min(1, max(0, (u - .12) / .75)); return 1 - t * t * (3 - 2 * t) + (.03 * sin((u - .87) / .13 * pi) if u > .87 else 0)
    dp = {}; [leg(dp, s, lambda u: -92 * e(u), lambda u: 128 * e(u), lambda u: -36 * e(u), 2.2, 28) for s in "LR"]
    dp["Frame"] = dict(pos=lin(lambda u: (.1 * (L1 * sin(math.radians(-92 * e(u))) + L2 * sin(math.radians(36 * e(u)))), 0, drop(-92 * e(u), 128 * e(u))), 2.2, 28), ease="linear")
    c_ = lambda u: 1 - cos(2 * pi * u); idl = {}; [leg(idl, s, lambda u: -1.6 * c_(u), lambda u: 3.2 * c_(u), lambda u: -1.6 * c_(u), 3.6, 12) for s in "LR"]; idl["Frame"] = dict(pos=lin(lambda u: (0, 0, drop(-1.6 * c_(u), 3.2 * c_(u))), 3.6, 12), ease="linear")
    m = dict(Walk=dict(length=T_, loop=True, tracks=w, events=[(.02, "thud"), (.595, "thud")]), Deploy=dict(length=2.2, tracks=dp, events=[(.25, "steam"), (1.9, "thud")]), Idle=dict(length=3.6, loop=True, tracks=idl))
    return [F] + Th + Sh + Fo + Cy + Ro, dict(pivots=piv, parent=par, points=dict(Fx=(-1.9, 0, -.8)), info=dict(walk_speed=1.35)), m, (0, 0, 3.7)

# ====================================================== 등 ======================================================
def harness(w=1.35, z0=-2.1, z1=1.9, belt=True):
    """모든 배낭이 함께 쓰는 등판: 쿠션, 어깨끈, 허리띠. 등 = x 0."""
    lz([(z0, .10, w - .15, .08), (z0 + .3, .12, w, .10), (z1 - .4, .12, w, .10), (z1, .10, w - .3, .08)], "dark", .03, (-.30, 0))
    with both():
        for a, b in ((z0 + .25, -.55), (-.40, .75), (.90, z1 - .15)): lz([(a, .08, w * .34, .07), (a + .12, .12, w * .38, .10), (b - .12, .12, w * .38, .10), (b, .08, w * .34, .07)], "fabric", .04, (-.12, w * .48))
        band([(-.22, .80, z1 - .35), (.30, .98, z1 + .35), (1.25, 1.08, z1 + .62), (2.25, 1.10, z1 - .15), (2.85, 1.18, z1 - 1.3)], .56, .17, "canvas2"); band([(2.84, 1.18, z1 - 1.25), (2.75, 1.42, .0), (1.9, 1.85, -.75), (.8, 1.70, -1.15), (-.2, 1.25, -1.25)], .20, .07, "fabric", (0, 0, 1)); buckle((2.90, 1.20, z1 - 1.40), .40, (0, .05, .2))
        if belt: band([(-.25, 1.1, z0 + .3), (.4, 1.85, z0 + .22), (1.4, 2.0, z0 + .15), (2.3, 1.5, z0 + .1), (2.72, .30, z0 + .08)], .42, .12, "canvas2", (0, 0, 1)); band([(.25, 1.80, z0 + .24), (.9, 2.02, z0 + .19), (1.6, 1.98, z0 + .14)], .54, .16, "fabric", (0, 0, 1), 8)
    band([(2.92, -.95, .62), (2.98, 0, .60), (2.92, .95, .62)], .16, .06, "fabric", (0, 0, 1), 8)
    if belt: box((2.76, 0, z0 + .08), (.16, .60, .44), .04, m="gun")
BK = (1.40, 0, 0)                                                                                                # 등판에서 본 가슴 가운데
def pack_jet():
    """분사 배낭: 가운데 연료통, 양옆으로 벌어진 분사관. 위에서 빨아들이고 아래 노즐이 기운다."""
    harness(); c = (-1.12, 0, 0); lathe([(-1.75, .30), (-1.55, .58), (-1.2, .70), (1.35, .70), (1.7, .56), (1.88, .30)], "shell", 28, c); [hollow("dark", [(z, .68), (z, .75), (z + .16, .75), (z + .16, .68)], c, n=28) for z in (-1.15, .0, 1.12)]; hollow("hazard", [(.45, .69), (.45, .715), (.62, .715), (.62, .69)], c, n=28)
    cyl((-1.12, 0, 1.8), (-1.12, 0, 2.12), .20, 16, .02, m="gun"); cyl((-1.12, 0, 2.08), (-1.12, 0, 2.22), .32, 8, .02, m="steel"); box((-.55, 0, .1), (.50, 1.1, 3.0), .06, m="gun"); poly([(-1.75, -1.45), (-2.05, -.9), (-2.05, .55), (-1.75, 1.1), (-1.6, 1.1), (-1.6, -1.45)], -.22, .22, .04, m="paint2"); [led((-2.06, 0, -.55 + .22 * k), (.02, .20, .12)) for k in range(5)]
    with both(): [box((-.98, .88, z), (.50, .60, .34), .05, m="dark") for z in (1.05, -.55)]; cyl((-1.0, 1.05, -.85), (-1.0, 1.05, 1.35), .13, 16, .01, m="steel"); hose([(-1.15, .5, -1.5), (-1.3, 1.0, -1.85), (-1.15, 1.3, -1.35), (-1.05, 1.5, -.9)], .09)
    F = part("Frame"); ny, nx = 2.15, -1.05; c = (nx, ny, 0)
    def arm_():
        [cyl((-1.0, 1.05, z - .20), (-1.0, 1.05, z + .20), .22, 18, .02, m="gun") for z in (.55, -.10)]; poly([(-1.22, -.30), (-.80, -.30), (-.80, .75), (-1.22, .75)], 1.10, 1.70, .05, m="gun")
        hollow("shell", [(-.95, .05), (-.95, .50), (-.80, .62), (-.2, .74), (1.1, .78), (1.75, .84), (2.02, .84), (2.12, .76), (2.02, .66), (1.4, .60), (.9, .58), (.9, .05)], c)
        for z, r in ((1.15, .82), (-.12, .77)): hollow("dark", [(z, r - .05), (z, r + .05), (z + .20, r + .06), (z + .20, r - .05)], c)
        cyl((nx, ny, .9), (nx, ny, 1.38), .16, 16, .02, m="gun")
        with grp(T(nx, ny, 0)): poly([(-.65, -.7), (-1.45, -1.05), (-1.60, -.75), (-1.45, .25), (-.70, .75)], -.06, .06, .025, m="paint2"); box((0, .78, .55), (.36, .16, 1.0), .04, m="paint2"); led((0, .865, .75), (.07, .02, .42)); box((0, .86, .22), (.24, .03, .10), .005, m="hazard")
        hollow("gun", [(-1.18, .34), (-1.15, .46), (-.95, .50), (-.95, .34)], c, n=28)
    Ar = pair(arm_, "Arm")
    def fan():
        cyl((nx, ny, 1.42), (nx, ny, 1.62), .18, 16, m="steel"); cyl((nx, ny, 1.62), (nx, ny, 1.80), .18, 16, r2=.03, m="steel")
        for t in np.arange(9) * 2 * pi / 9:
            with grp(T(nx, ny, 1.52, 0, 0, t)): loft([[(x, y * cos(a) * .15 - z * sin(a), y * sin(a) * .15 + z * cos(a)) for y, z in ((-1, -.012), (1, -.012), (1, .012), (-1, .012))] for x, a in ((.14, .9), (.57, .45))], "gun", 0)
    Fa = pair(fan, "Fan")
    def noz():
        hollow("gun", [(-1.05, .05), (-1.05, .40), (-1.20, .52), (-1.34, .52), (-1.42, .44), (-1.60, .47), (-2.20, .70), (-2.24, .66), (-2.20, .62), (-1.62, .38), (-1.5, .05)], c); cyl((nx, ny, -1.66), (nx, ny, -1.60), .37, 24, m="EmitCoil"); lathe([(-1.95, .10), (-1.62, .22)], "dark", 16, c)
        for k in range(10):
            with grp(T(nx, ny, 0, 0, 0, k * pi / 5)): poly([(.50, -1.58), (.58, -1.55), (.78, -2.12), (.76, -2.32), (.70, -2.30)], -.17, .17, .02, m="shell" if k % 2 else "dark")
        for t in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4): cyl((nx + .46 * cos(t), ny + .46 * sin(t), -1.12), (nx + .56 * cos(t), ny + .56 * sin(t), -1.62), .05, 10, m="edge")
    No = pair(noz, "Nozzle"); piv, par = {}, {}
    for s, q in (("L", 1), ("R", -1)): piv.update({"Arm" + s: (-1.0, q * 1.05, .2), "Fan" + s: (nx, q * ny, 1.5), "Nozzle" + s: (nx, q * ny, -1.10)}); par.update({"Fan" + s: "Arm" + s, "Nozzle" + s: "Arm" + s})
    m = dict(Fly=dict(length=1.6, loop=True, tracks=dict(FanL=spin((0, 0, 1), 1.6, 6), FanR=spin((0, 0, -1), 1.6, 6), NozzleL=dict(rot=lin(lambda u: (6 * sin(2 * pi * u), 4.5 * (1 - cos(2 * pi * u)) + 3 * sin(4 * pi * u), 0), 1.6)), NozzleR=dict(rot=lin(lambda u: (-6 * sin(2 * pi * u), 4 * (1 - cos(2 * pi * u)) - 3 * sin(4 * pi * u), 0), 1.6)), ArmL=dict(rot=wob((1.2, 0, 1.0), 1.6)), ArmR=dict(rot=wob((1.2, 0, -1.0), 1.6))), events=[(0, "flash"), (.8, "flash")]),
             Deploy=dict(length=2.4, tracks=dict(ArmL=dict(rot=back((0, 0, 74), .1, 1.0)), ArmR=dict(rot=back((0, 0, -74), .25, 1.15)), NozzleL=dict(rot=[(0, (0, 0, 0)), (1.1, (0, 0, 0)), (1.4, (22, 0, 0)), (1.7, (0, 24, 0)), (2.0, (-14, 0, 0)), (2.3, (0, 0, 0))]), NozzleR=dict(rot=[(0, (0, 0, 0)), (1.25, (0, 0, 0)), (1.5, (-22, 0, 0)), (1.8, (0, 24, 0)), (2.1, (14, 0, 0)), (2.38, (0, 0, 0))]), FanL=dict(rot=[(0, (0, 0, 0)), (1.0, (0, 0, 0)), (2.4, (0, 0, 720))]), FanR=dict(rot=[(0, (0, 0, 0)), (1.15, (0, 0, 0)), (2.4, (0, 0, -720))])), events=[(1.0, "thud"), (1.15, "thud"), (2.1, "steam")]),
             Turn=dict(length=1.2, tracks={k: dict(rot=[(0, (0, 0, 0)), (.4, v), (.8, v), (1.2, (0, 0, 0))]) for k, v in dict(NozzleL=(0, 26, 0), NozzleR=(0, -26, 0)).items()}), Idle=dict(length=3.0, loop=True, tracks=dict(FanL=spin((0, 0, 1), 3, 1), FanR=spin((0, 0, -1), 3, 1), NozzleL=dict(rot=wob((0, 2, 0), 3)), NozzleR=dict(rot=wob((1.5, 0, 0), 3)))))
    return [F] + Ar + Fa + No, dict(pivots=piv, parent=par, points=dict(Fx=(nx, ny, -2.3), Fx2=(nx, -ny, -2.3))), m, BK

def pack_shield():
    """보호막 배낭: 등 뒤에 선 큰 고리가 굴림대 셋에 물려 돌고, 안쪽 고리는 반대로 돈다."""
    harness(1.30); Z = .25; c = (0, 0, Z); ax = (-1, 0, 0); RX = lambda t: Matrix.Translation(c) @ Matrix.Rotation(t, 4, "X")
    lathe([(.30, .98), (.50, 1.12), (.80, 1.12), (.96, .92), (1.0, .60), (.5, .55)], "shell", 8, c, ax); hollow("dark", [(.28, 1.02), (.40, 1.22), (.52, 1.22), (.60, 1.05)], c, ax); cyl((-.9, 0, Z), (-1.22, 0, Z), .42, 28, .03, m="gun"); RA = 2.05
    for t in (pi / 2, pi / 2 + 2 * pi / 3, pi / 2 - 2 * pi / 3):
        with grp(RX(t)):                                                                                        # 굴림대 팔(+Y 방향으로 만든다)
            loft([[(x, y, z) for x, z in ((a, -w), (b, -w), (b, w), (a, w))] for y, a, b, w in ((.85, -.75, -.38, .36), (1.35, -.82, -.40, .26), (1.72, -.95, -.52, .22))], "gun", .04); box((-1.0, 1.72, 0), (.80, .20, .50), .05, m="shell"); [box((x, RA + .02, 0), (.12, .72, .44), .04, m="shell") for x in (-.66, -1.36)]; cyl((-.62, RA + .28, 0), (-1.40, RA + .28, 0), .09, 12, m="steel"); cyl((-.74, RA + .28, 0), (-1.28, RA + .28, 0), .11, 14, m="rubber"); hose([(-.45, .8, .30), (-.42, 1.3, .42), (-.62, 1.7, .32)], .05)
    lz([(-1.95, .30, .62, .14), (-1.6, .42, .78, .16), (-1.0, .42, .74, .16)], "gun", .04, (-.72, 0)); [led((-1.15, -.30 + .2 * k, -1.45), (.02, .12, .26)) for k in range(4)]; F = part("Frame")
    def halo(R_, w, x, n, m1, m2):
        hollow("gun", [(-x - w, R_ - .10), (-x - w, R_ + .06), (-x + w, R_ + .06), (-x + w, R_ - .10)], c, ax, 60); h = pi / n * .72 * R_
        for i in range(n):
            with grp(RX(2 * pi * i / n)): loft([[(x + a, y, z) for a, z in ((-w - .05, -k), (w + .05, -k), (w + .05, k), (-w - .05, k))] for y, k in ((R_ - .16, h * .86), (R_ + .02, h), (R_ + .11, h * .9))], m1 if i % 2 else m2, .02)
            with grp(RX(2 * pi * (i + .5) / n)): box((x, R_ - .02, 0), (w * 1.6, .19, .09), 0, m="EmitCoil")
    halo(RA, .15, -1.0, 12, "shell", "paint2"); Ra = part("RingA"); halo(1.42, .10, -1.30, 9, "dark", "gun")
    for t in np.arange(3) * 2 * pi / 3 + pi / 6:
        with grp(RX(t)): loft([[(-1.30 + a, y, z) for a, z in ((-d, -w), (d, -w), (d, w), (-d, w))] for y, d, w in ((.25, .07, .15), (1.34, .05, .09))], "shell", .02)
    cyl((-1.18, 0, Z), (-1.46, 0, Z), .36, 8, .03, m="shell"); lens((-1.47, 0, Z), .19, -1, "EmitCoil"); Rb = part("RingB")
    m = dict(Work=dict(length=4.0, loop=True, tracks=dict(RingA=spin((1, 0, 0), 4, 1), RingB=spin((-1, 0, 0), 4, 3)), events=[(0, "flash")]), Idle=dict(length=6.0, loop=True, tracks=dict(RingB=spin((-1, 0, 0), 6, 1), RingA=dict(rot=wob((3, 0, 0), 6)))),
             Start=dict(length=2.0, tracks=dict(RingB=dict(pos=go((-.018, 0, 0), .1, .6), rot=[(0, (0, 0, 0)), (.4, (6, 0, 0)), (2.0, (-540, 0, 0))]), RingA=dict(rot=[(0, (0, 0, 0)), (.8, (0, 0, 0)), (1.0, (-4, 0, 0)), (2.0, (90, 0, 0))])), events=[(.6, "thud"), (.8, "beep"), (1.9, "flash")]),
             Break=dict(length=1.6, tracks=dict(RingB=dict(rot=[(0, (0, 0, 0)), (.5, (-200, 0, 0)), (.9, (-230, 9, 6)), (1.3, (-236, 12, 8))], pos=[(0, (0, 0, 0)), (.5, (0, 0, 0)), (.9, (-.035, 0, -.012))]), RingA=dict(rot=[(0, (0, 0, 0)), (.6, (38, 0, 0)), (.75, (34, 0, 0)), (1.1, (36, 0, 0))])), events=[(.4, "spark"), (.6, "thud"), (.9, "spark")]))
    return [F, Ra, Rb], dict(pivots=dict(RingA=(-1.0, 0, Z), RingB=(-1.30, 0, Z)), points=dict(Fx=(-1.5, 0, Z))), m, BK

def pack_oxygen():
    """산소 배낭: 흰 통 둘 사이에서 숨주머니가 오르내린다. 오른쪽 어깨 위로 마스크가 넘어온다."""
    harness(); X = -1.12; c = (X, .92, 0)
    with both():
        lathe([(-1.72, .30), (-1.66, .52), (-1.45, .62), (1.05, .62), (1.40, .52), (1.62, .30), (1.70, .16)], "white", 28, c); hollow("blue", [(.52, .60), (.52, .635), (.86, .635), (.86, .60)], c, n=28); cyl((X, .92, 1.6), (X, .92, 1.98), .15, 14, .01, m="steel"); hollow("rubber", [(-1.95, .44), (-1.95, .68), (-1.35, .70), (-1.35, .60)], c, n=28); cyl((X, .92, -1.95), (X, .92, -1.6), .5, 20, m="dark")
        for z in (-.75, .22): hollow("dark", [(z, .60), (z, .69), (z + .18, .69), (z + .18, .60)], c, n=28); box((X + .62, .92, z + .09), (.40, .44, .26), .03, m="dark"); box((X - .70, .92, z + .09), (.12, .22, .24), .03, m="steel")
        band([(-.36, 1.52, -1.5), (-.9, 1.74, -1.2), (-1.0, 1.76, 0), (-.9, 1.74, 1.2), (-.36, 1.50, 1.75)], .20, .12, "gun", (1, 0, 0)); cyl((X, .92, 1.80), (X, .30, 1.86), .09, 12, m="steel")
    lx([(X - .32, .40, 1.58, 2.08, .10, .08), (X + .30, .44, 1.52, 2.12, .10, .08)], "gun", .04); cyl((X - .30, 0, 1.84), (X - .42, 0, 1.84), .26, 24, .02, m="dark"); cyl((X - .42, 0, 1.84), (X - .43, 0, 1.84), .22, 24, m="white"); [box((X - .432, .17 * cos(t), 1.84 + .17 * sin(t)), (.01, .06, .02), 0, (t, 0, 0), m="red" if t < .3 else "rubber") for t in np.linspace(-.6, pi + .6, 8)]
    b = X - .15; lz([(-1.75, .34, .27, .08), (-1.0, .34, .27, .08)], "gun", .03, (b, 0)); lz([(.92, .34, .27, .08), (1.6, .30, .25, .08)], "gun", .03, (b, 0)); [cyl((b + p, q, -1.05), (b + p, q, .98), .035, 10, m="steel") for p in (-.30, .30) for q in (-.24, .24)]; led((b - .345, 0, -1.4), (.02, .22, .30)); box((-.55, 0, 0), (.24, .60, 2.6), .03, m="dark")
    corr([(X, -.35, 1.95), (-.6, -.75, 2.45), (.3, -1.02, 2.62), (1.3, -1.05, 2.80), (2.4, -.95, 2.25), (3.05, -.72, 1.45), (3.15, -.52, 1.10)], .13, gap=.13); band([(-1.5, -.36, 2.0), (-1.7, -.22, 2.42), (-1.7, .22, 2.42), (-1.5, .36, 2.0)], .18, .10, "gun", (1, 0, 0), 8)
    with grp(T(3.26, -.40, .75, 0, .25, .25)): egg(((0, 0, 0), .36, .16, .40, .50, .46, 2.4), 0, "dark", 24, 10); hollow("rubber", [(-.10, .30), (-.10, .46), (.02, .50), (.08, .42)], (-.05, 0, 0), (1, 0, 0), 24); cyl((.28, 0, -.06), (.46, 0, -.08), .20, 16, .02, m="gun"); [cyl((.10, q * .30, -.12), (.22, q * .48, -.18), .16, 14, .02, m="white") for q in (-1, 1)]; ribs((.465, 0, -.08), (0, 0, 1), 3, .09, (.02, .24, .04), "rubber")
    F = part("Frame"); lathe([(-1.02, .20), (-1.0, .25)] + [(-.95 + 1.86 * k / 16, .28 if k % 2 else .20) for k in range(17)] + [(.93, .24), (.95, .2)], "orange", 20, (b, 0, 0)); Be = part("Bellows")
    box((X - .44, 0, 1.90), (.012, .025, .17), 0, m="orange"); cyl((X - .43, 0, 1.84), (X - .455, 0, 1.84), .035, 10, m="steel"); Ne = part("Needle")
    def va(): hollow("red", [(-.05, .16), (-.05, .24), (.05, .24), (.05, .16)], (X, .92, 2.03), n=20); [box((X + .1 * cos(t), .92 + .1 * sin(t), 2.03), (.20, .06, .06), 0, (0, 0, t), m="red") for t in np.arange(3) * 2 * pi / 3]; cyl((X, .92, 1.95), (X, .92, 2.10), .06, 10, m="steel")
    Va = pair(va, "Valve"); br = [(0, (1, 1, 1)), (1.5, (1.06, 1.06, .52)), (1.8, (1.06, 1.06, .50)), (3.4, (1, 1, 1))]
    m = dict(Work=dict(length=3.4, loop=True, tracks=dict(Bellows=dict(scale=br), Needle=dict(rot=[(0, (0, 0, 0)), (.3, (-14, 0, 0)), (1.6, (9, 0, 0)), (3.4, (0, 0, 0))])), events=[(1.8, "steam")]), Idle=dict(length=5.0, loop=True, tracks=dict(Bellows=dict(scale=[(0, (1, 1, 1)), (2.2, (1.03, 1.03, .80)), (5, (1, 1, 1))]), Needle=dict(rot=wob((3, 0, 0), 5)))),
             Start=dict(length=1.6, tracks=dict(ValveL=dict(rot=[(0, (0, 0, 0)), (.7, (0, 0, 200))]), ValveR=dict(rot=[(0, (0, 0, 0)), (.35, (0, 0, 0)), (1.05, (0, 0, 200))]), Needle=dict(rot=[(0, (105, 0, 0)), (.3, (105, 0, 0)), (1.1, (-12, 0, 0)), (1.35, (5, 0, 0)), (1.55, (0, 0, 0))]), Bellows=dict(scale=[(0, (1.06, 1.06, .5)), (.6, (1.06, 1.06, .5)), (1.4, (1, 1, 1))])), events=[(.7, "steam"), (1.05, "beep")]))
    return [F, Be, Ne] + Va, dict(pivots=dict(Bellows=(b, 0, -1.0), Needle=(X - .43, 0, 1.84), ValveL=(X, .92, 2.03), ValveR=(X, -.92, 2.03)), points=dict(Fx=(X, 0, 2.1))), m, BK

def pack_cargo():
    """짐 지게: 다리 달린 등틀에 받침이 서고, 어깨 위로 넘어온 두 팔이 짐을 붙잡는다. 팔은 뒤로 뻗어 허리 아래에서 짐을 받아 올린다."""
    harness(1.25, -2.1, 1.7)
    with both():
        hose([(-.42, 1.05, -3.75), (-.50, 1.18, -2.6), (-.50, 1.30, 0), (-.45, 1.42, 2.3), (-.62, 1.46, 3.0)], .13, "gun", 3); cyl((-.42, 1.05, -3.75), (-.42, 1.04, -3.95), .20, 14, .02, m="rubber"); cyl((-.48, 1.25, -1.9), (-1.9, 1.05, -3.75), .10, 14, m="gun"); cyl((-1.88, 1.05, -3.72), (-1.96, 1.04, -3.95), .17, 14, .02, m="rubber"); hose([(-1.80, 1.05, -3.60), (-.42, 1.06, -3.45)], .05, "steel"); box((-.62, 1.42, 2.95), (.62, .52, .60), .08, m="shell"); bo((-.62, 1.16, 3.05), (0, -1, 0), .07)
    for z, w in ((2.55, 1.45), (1.55, 1.38), (.45, 1.32), (-.75, 1.28), (-1.9, 1.24)): cyl((-.52, -w, z), (-.52, w, z), .075, 12, m="steel")
    lx([(-.85, .50, 2.05, 2.85, .12, .12), (-.52, .60, 1.95, 2.95, .12, .12)], "gun", .04); led((-.86, 0, 2.62), (.02, .50, .07)); [box((-.86, 0, 2.20 + .11 * k), (.02, .60, .05), 0, m="rubber") for k in range(3)]; F = part("Frame")
    for y in (-.95, -.32, .32, .95): poly([(-.50, -2.02), (-.50, -2.24), (-2.05, -2.20), (-2.30, -1.98), (-2.30, -1.82), (-2.18, -1.84), (-1.98, -2.02)], y - .08, y + .08, .02, m="gun")
    cyl((-.52, -1.12, -2.13), (-.52, 1.12, -2.13), .13, 16, .01, m="steel"); box((-1.55, 0, -2.10), (.20, 2.2, .10), .02, m="shell"); box((-2.02, 0, -2.10), (.16, 2.2, .10), .02, m="hazard"); Sh = part("Shelf")
    lz([(-2.0, .66, 1.02, .10), (-1.9, .70, 1.06, .12), (-.35, .70, 1.06, .12), (-.25, .66, 1.02, .10)], "shell", .03, (-1.36, 0)); [box((-1.36, y, -1.12), (1.48, .16, 1.82), .03, m="dark") for y in (-.70, .70)]; box((-2.08, 0, -1.05), (.06, .70, .60), .02, m="paint2"); box((-2.12, 0, -.75), (.06, .30, .16), .02, m="steel"); box((-2.115, 0, -1.2), (.02, .46, .08), 0, m="hazard")
    lz([(-.26, .52, .92, .16), (-.05, .62, 1.02, .20), (.55, .60, 1.0, .20), (.72, .46, .84, .18)], "canvas", .06, (-1.30, 0)); [band([(-.66, y, -.2), (-.68, y, .55), (-1.0, y, .78), (-1.6, y, .78), (-1.95, y, .5), (-1.98, y, -.25)], .16, .05, "dark", (0, 1, 0), 14) for y in (-.5, .5)]
    cyl((-1.22, -1.15, 1.08), (-1.22, 1.15, 1.08), .38, 20, .05, m="canvas2"); [ring((-1.22, y, 1.08), (0, 1, 0), .385, .03, 20, "dark") for y in (-.6, .6)]; [cyl((-1.22, q * 1.14, 1.08), (-1.22, q * 1.16, 1.08), .22, 16, m="fabric") for q in (-1, 1)]; Lo = part("Load")
    P0, P1, P2 = V((-.62, 1.80, 3.05)), V((-2.35, 1.80, 2.35)), V((-1.62, 1.62, -.75)); y = V((0, 1, 0))
    def bar_(a, b, w, h0, h1, m_):                                                                             # 두 점을 잇는 각진 팔
        L_ = (b - a).length; q = (b - a).to_track_quat("X", "Z").to_matrix().to_4x4()
        with grp(Matrix.Translation(a) @ q): lx([(-.10, w, -h0 * .6, h0 * .6, .05, .05), (.30, w, -h0, h0, .07, .07), (L_ - .35, w, -h1, h1, .06, .06), (L_ + .08, w, -h1 * .7, h1 * .7, .05, .05)], m_, .03)
    def up(): h = (P1 - P0) * .5; bar_(P0, P1, .15, .26, .20, "shell"); cyl(P0 - y * .28, P0 + y * .24, .30, 20, .03, m="gun"); bo(P0 + y * .24, y, .11); cyl(P0 + V((-.25, .22, -.26)), P0 + h + V((0, .22, -.10)), .09, 14, .01, m="gun"); cyl(P0 + h + V((.1, .22, -.10)), P1 + V((.35, .22, .05)), .05, 12, m="edge"); box(P0 + h + V((0, 0, .235)), (.5, .18, .05), .01, (0, -.385, 0), m="hazard")
    def fo(): bar_(P1, P2 + y * .18, .13, .20, .15, "shell"); cyl(P1 - y * .22, P1 + y * .22, .24, 20, .03, m="gun"); bo(P1 + y * .22, y, .09); hose([P1 + V((.1, .2, -.1)), P1 * .5 + P2 * .5 + V((-.32, .25, 0)), P2 + V((-.05, .3, .3))], .05)
    def cl(): cyl(P2 - y * .16, P2 + y * .36, .20, 18, .03, m="gun"); box((P2.x, 1.38, P2.z - .18), (.50, .16, .74), .04, m="shell"); box((P2.x, 1.18, P2.z - .25), (.72, .22, .72), .04, m="rubber"); [poly([(P2.x + q * .10, P2.z - .5), (P2.x + q * .34, P2.z - .62), (P2.x + q * .34, P2.z - .95), (P2.x + q * .16, P2.z - .95)], 1.16, 1.38, .02, m="gun") for q in (-1, 1)]
    U, Fo, C = pair(up, "Upper"), pair(fo, "Fore"), pair(cl, "Clamp"); piv, par = dict(Shelf=(-.52, 0, -2.13), Load=(-1.3, 0, -2.0)), dict(Load="Shelf")
    for s, q in (("L", 1), ("R", -1)): piv.update({n + s: (p.x, q * p.y, p.z) for n, p in (("Upper", P0), ("Fore", P1), ("Clamp", P2))}); par.update({"Fore" + s: "Upper" + s, "Clamp" + s: "Fore" + s})
    w = {}; dp = {}
    for s, q, d in (("L", 1, 0), ("R", -1, .12)):                                                             # 놓고 → 들어 넘겨 → 뒤로 뻗어 내려 → 집어 → 되돌아온다
        w["Clamp" + s] = dict(rot=[(0, (0, 0, 0)), (.05 + d, (0, 0, 0)), (.35 + d, (q * 24, 0, 0)), (.95 + d, (q * 24, -20, 0)), (1.8 + d, (q * 24, -44, 0)), (1.95 + d, (q * 24, -44, 0)), (2.25 + d, (0, -44, 0)), (3.7 + d, (0, 0, 0))])
        w["Upper" + s] = dict(rot=[(0, (0, 0, 0)), (.35 + d, (0, 0, 0)), (.95 + d, (0, 14, 0)), (1.8 + d, (0, -48, 0)), (1.95 + d, (0, -45, 0)), (2.35 + d, (0, -46, 0)), (3.2 + d, (0, 9, 0)), (3.7 + d, (0, 0, 0))]); w["Fore" + s] = dict(rot=[(0, (0, 0, 0)), (.35 + d, (0, 0, 0)), (.95 + d, (0, 26, 0)), (1.8 + d, (0, 94, 0)), (1.95 + d, (0, 89, 0)), (2.35 + d, (0, 91, 0)), (3.1 + d, (0, 30, 0)), (3.7 + d, (0, 0, 0))])
        dp["Upper" + s] = dict(rot=back((0, 74, 0), .2 + d, 1.3 + d)); dp["Fore" + s] = dict(rot=back((0, -118, 0), .6 + d, 1.8 + d)); dp["Clamp" + s] = dict(rot=back((0, 30, 0), 1.5 + d, 2.0 + d))
    m = dict(Work=dict(length=4.0, loop=True, tracks=w, events=[(.35, "steam"), (1.8, "thud"), (2.2, "thud"), (3.7, "thud")]), Deploy=dict(length=2.5, tracks=dp, events=[(1.3, "thud"), (1.8, "thud"), (2.1, "thud")]), Idle=dict(length=3.6, loop=True, tracks={"Fore" + s: dict(rot=wob((0, 1.0, 0), 3.6)) for s in "LR"} | {"Clamp" + s: dict(rot=wob((0, -1.0, 0), 3.6)) for s in "LR"}))
    return [F, Sh, Lo] + U + Fo + C, dict(pivots=piv, parent=par, points=dict(In=(-2.95, 0, -2.1), Fx=(-.6, 0, 3.2))), m, BK

def pack_drone():
    """드론 거치대: 딱정벌레 날개 같은 문 두 짝이 벌어지고, 등에 누워 있던 드론이 받침째 들려 떠오른다."""
    harness(1.30); TZ = 2.05; lx([(-.62, 1.15, -2.0, 1.80, .35, .35), (-.36, 1.30, -2.1, 1.85, .30, .30)], "gun", .04)
    with both(): cyl((-.75, 1.46, -1.55), (-.75, 1.46, 1.65), .13, 16, .01, m="steel"); [box((-.58, 1.36, z), (.40, .36, .30), .05, m="gun") for z in (-1.45, .0, 1.5)]; box((-.70, .82, 1.95), (.60, .30, .50), .05, m="gun")
    lz([(-2.40, .42, .90, .18), (-2.1, .60, 1.05, .20), (-1.78, .56, 1.0, .20)], "shell", .04, (-.92, 0)); [led((-1.53, -.45 + .3 * k, -2.05), (.02, .18, .12), "EmitCoil" if k < 3 else "EmitAmber") for k in range(4)]; cyl((-.85, -.98, TZ), (-.85, .98, TZ), .14, 18, .01, m="steel"); hose([(-.55, .9, 2.1), (-.65, .95, 2.8), (-.75, .96, 3.35)], .03, "gun"); cyl((-.74, .96, 3.3), (-.77, .96, 3.5), .055, 10, m="orange"); F = part("Frame")
    E = ((-.70, 0, -.02), 1.0, .98, 1.50, 2.05, 1.92, 2.7); f = lambda o: egg(E, o, "shell", 44, 20)
    def wing():
        skin(f, 0, .11, fr([(.02, 3), (.02, -3), (3, -3), (3, 3)], -4, -.72), "shell", [bx(-4, 0, -.1, .30, -.55, .75), bx(-4, 0, -3, 3, -3, -1.62), bx(-4, 0, -3, 3, 1.78, 3)], .04); skin(f, .09, .20, fr([(.42, 1.35), (.95, 1.05), (1.18, .1), (.95, -1.0), (.42, -1.35)], -4, -.9), "paint2", [bx(-4, 0, .62, .78, -.7, .8)], .035)
        skin(f, .08, .17, bx(-4, -.9, .04, .20, .85, 1.55), "hazard", (), .01); [box((-.75, 1.50, z), (.30, .30, .34), .04, m="gun") for z in (-.75, .75)]; [cyl((-.75, 1.46, z - .25), (-.75, 1.46, z + .25), .19, 16, .01, m="gun") for z in (-.75, .75)]
    W = pair(wing, "Door")
    # 받침: 위쪽 경첩에 매달린 썰매
    with both(): poly([(-.74, TZ + .1), (-.98, TZ + .1), (-.98, -1.25), (-.90, -1.40), (-.74, -1.40)], .30, .46, .02, m="gun"); box((-1.04, .38, .95), (.16, .22, .30), .03, m="rubber"); box((-1.04, .38, -.75), (.16, .22, .30), .03, m="rubber"); cyl((-.85, .28, TZ), (-.85, .48, TZ), .24, 18, .02, m="gun")
    [box((-.84, 0, z), (.12, .70, .20), .02, m="dark") for z in (1.45, .1, -1.25)]; Cr = part("Cradle")
    # 드론: 윗면이 -X를 본다
    D0 = V((-1.22, 0, .10)); lz([(-.92, .10, .26, .08), (-.60, .20, .38, .12), (.45, .22, .42, .13), (.80, .12, .28, .08)], "shell", .04, (D0.x, 0)); lz([(-.35, .06, .24, .05), (.35, .06, .26, .05)], "paint2", .02, (D0.x - .22, 0)); led((D0.x - .285, 0, .0), (.02, .20, .08)); ball((D0.x, 0, .90), .20, m="dark")
    with grp(T(D0.x, 0, 1.09, 0, -pi / 2, 0)): lens((0, 0, 0), .11)
    H4 = [(q * .82, D0.z + r * .78) for q in (1, -1) for r in (1, -1)]
    for y, z in H4:
        hollow("gun", [(-.13, .48), (-.15, .54), (.13, .56), (.15, .50), (.10, .47)], (D0.x, y, z), (-1, 0, 0), 28); cyl((D0.x + .10, y, z), (D0.x - .04, y, z), .09, 12, m="dark")
        for t in (.4, 2.5, 4.6):
            with grp(Matrix.Translation((D0.x + .06, y, z)) @ Matrix.Rotation(t, 4, "X")): box((0, .24, 0), (.05, .50, .05), 0, m="dark")
        e0, e1 = V((D0.x, y, z)), V((D0.x, 0, D0.z + (z - D0.z) * .35)); a, b = e0.lerp(e1, .52), e0.lerp(e1, .95); cyl(a, b, .09, 8, .01, r2=.12, m="gun")
    Dr = part("Drone"); R4 = []
    for i, (y, z) in enumerate(H4):
        cyl((D0.x - .04, y, z), (D0.x - .11, y, z), .075, 12, m="steel")
        for t in (0, 2 * pi / 3, 4 * pi / 3):
            with grp(Matrix.Translation((D0.x - .07, y, z)) @ Matrix.Rotation(t, 4, "X")): loft([[(a + s_ * .04 * k, u, s_ * .07 * k) for s_, a in ((-1, -.008), (1, -.008), (1, .008), (-1, .008))] for u, k in ((.06, 1), (.44, .75))], "dark", 0)
        R4.append(part(f"Rotor{i}"))
    piv = dict(DoorL=(-.75, 1.46, 0), DoorR=(-.75, -1.46, 0), Cradle=(-.85, 0, TZ), Drone=tuple(D0)) | {f"Rotor{i}": (D0.x - .07, y, z) for i, (y, z) in enumerate(H4)}; par = dict(Drone="Cradle") | {f"Rotor{i}": "Drone" for i in range(4)}
    m = dict(Open=dict(length=4.2, tracks=dict(DoorL=dict(rot=[(0, (0, 0, 0)), (.15, (0, 0, 2)), (1.05, (0, 0, -112)), (1.2, (0, 0, -104)), (1.4, (0, 0, -107))]), DoorR=dict(rot=[(0, (0, 0, 0)), (.3, (0, 0, -2)), (1.2, (0, 0, 112)), (1.35, (0, 0, 104)), (1.55, (0, 0, 107))]), Cradle=dict(rot=[(0, (0, 0, 0)), (1.2, (0, 0, 0)), (2.5, (0, 93, 0)), (2.7, (0, 88, 0)), (2.9, (0, 90, 0))]), Drone=dict(pos=[(0, (0, 0, 0)), (3.2, (0, 0, 0)), (4.2, (-.20, 0, 0))], rot=[(0, (0, 0, 0)), (3.2, (0, 0, 0)), (3.6, (0, 4, 0)), (4.2, (0, 0, 0))])) | {f"Rotor{i}": dict(rot=[(0, (0, 0, 0)), (2.4, (0, 0, 0)), (4.2, ((1 if i in (0, 3) else -1) * 3240, 0, 0))]) for i in range(4)}, events=[(.15, "beep"), (1.05, "thud"), (1.2, "thud"), (2.5, "thud")]),
             Idle=dict(length=4.0, loop=True, tracks=dict(DoorL=dict(rot=[(0, (0, 0, 0)), (1.8, (0, 0, -2.2)), (4, (0, 0, 0))]), DoorR=dict(rot=[(0, (0, 0, 0)), (2.2, (0, 0, 2.2)), (4, (0, 0, 0))]))))
    return [F] + W + [Cr, Dr] + R4, dict(pivots=piv, parent=par, points=dict(Out=(-3.0, 0, 4.4), Fx=(-1.0, 0, 2.2))), m, BK

# ====================================================== 허리·위장 ======================================================
def belt_pouches():
    """허리띠: 주머니 여섯, 물통, 권총집, 고리. 뒤쪽 큰 상자 덮개가 열린다."""
    f = lambda o: tub([(-.5, 1.32, -1.26, 1.86, 2.5), (0, 1.34, -1.28, 1.88, 2.5), (.5, 1.34, -1.26, 1.84, 2.5)], o, "shell", 48, 6)
    skin(f, .0, .10, bx(-3, 3, -3, 3, -.27, .27), "canvas2", (), .03); skin(f, .08, .13, bx(-3, 3, -3, 3, -.10, .10), "fabric", (), .01); box((1.48, 0, 0), (.16, .74, .56), .05, m="gun"); box((1.57, 0, 0), (.06, .44, .28), .02, m="steel"); led((1.605, 0, 0), (.01, .16, .04))
    def at(t, d=.12):
        """허리띠 바깥면 위의 자리(t = 앞에서 왼쪽으로 도는 각). 그 자리의 +X = 바깥."""
        x, y = se(cos(t), 2.5), se(sin(t), 2.5); a = math.atan2(math.copysign(abs(y) ** 1.5, y) / 1.88, math.copysign(abs(x) ** 1.5, x) / 1.31); return Matrix.Translation((.03 + x * 1.31 + cos(a) * d, y * 1.88 + sin(a) * d, 0)) @ Matrix.Rotation(a, 4, "Z")
    def lid(w, h, d, mc): lz([(h * .30, d * .56, w * .53, .07), (h * .44, d * .54, w * .51, .07)], mc, .03, (d * .5, 0)); box((d + .06, 0, h * .14), (.05, w * .96, h * .44), .025, m=mc); box((d + .10, 0, h * .02), (.05, .16, .16), .015, m="dark")
    def pouch(t, w, h, d, flap=True, m_="canvas", mc="canvas2"):
        with grp(at(t)):
            lz([(-h * .62, d * .40, w * .46, .06), (-h * .5, d * .5, w * .5, .07), (h * .28, d * .5, w * .5, .07), (h * .32, d * .44, w * .46, .06)], m_, .03, (d * .5, 0)); box((d + .02, 0, -h * .28), (.06, w * .62, h * .36), .03, m=mc); [box((.0, q * w * .3, 0), (.10, .12, .62), .02, m="dark") for q in (-1, 1)]
            if flap: lid(w, h, d, mc)
    pouch(.80, .62, .80, .34); pouch(-.62, .46, .92, .30); pouch(-.98, .46, .92, .30); pouch(2.42, .80, .84, .44); pouch(-2.36, .70, .74, .40, True, "canvas2", "canvas"); pouch(pi, 1.10, .92, .50, False, "dark", "gun")
    with grp(at(1.45)): lathe([(-.72, .20), (-.66, .27), (.30, .27), (.42, .18), (.44, .12), (.60, .12)], "paint2", 20, (.32, 0, 0)); cyl((.32, 0, .55), (.32, 0, .72), .16, 10, .02, m="dark"); hollow("canvas2", [(-.55, .26), (-.55, .31), (-.10, .31), (-.10, .26)], (.32, 0, 0), n=20); box((.04, 0, -.1), (.10, .40, .70), .03, m="dark")
    with grp(at(-1.52)): lx([(-.0, .22, -1.35, .20, .06, .06), (.30, .24, -1.25, .30, .08, .08), (.40, .18, -1.05, .22, .06, .06)], "dark", .03); lx([(.36, .15, -.95, -.10, .05, .05), (.45, .12, -.85, -.18, .05, .05)], "shell", .02); band([(.02, .26, -.75), (.24, .29, -.75), (.46, .0, -.75), (.24, -.29, -.75), (.02, -.26, -.75)], .14, .05, "canvas2", (0, 0, 1), 12)
    for t in (.40, 1.98, -1.98):
        with grp(at(t)): ring((.10, 0, -.36), (1, 0, 0), .13, .025, 18, "steel"); box((.04, 0, -.16), (.08, .14, .22), .015, m="gun")
    F = part("Frame")
    with grp(at(pi)): lid(1.10, .92, .50, "shell"); led((.625, .30, .13), (.02, .16, .05))
    a = part("FlapBack")
    m = dict(Open=dict(length=1.0, tracks=dict(FlapBack=dict(rot=[(0, (0, 0, 0)), (.12, (0, -2, 0)), (.55, (0, 112, 0)), (.70, (0, 100, 0)), (.85, (0, 104, 0))])), events=[(.1, "thud")]), Walk=dict(length=1.1, loop=True, tracks=dict(FlapBack=dict(rot=lin(lambda u: (0, 2.5 * (1 - cos(4 * pi * u)), 0), 1.1)), Frame=dict(rot=wob((0, 0, 1.5), 1.1)))))
    return [F, a], dict(pivots=dict(FlapBack=tuple(at(pi) @ V((.0, 0, .40))))), m, (0, 0, 2.9)

def cloak_unit():
    """위장 장치: 등허리에 붙이는 납작한 원반. 날개 셋이 벌어져 투사 렌즈를 드러내고 가운데 고리가 돈다."""
    ax = (-1, 0, 0); O_ = (0, 0, 0); RX = lambda t: Matrix.Rotation(t, 4, "X"); H3 = [k * 2 * pi / 3 + pi / 2 for k in range(3)]
    lathe([(.0, .82), (.06, .98), (.26, 1.02), (.34, .90), (.34, .70), (.24, .66)], "shell", 12, O_, ax); hollow("dark", [(.10, .97), (.10, 1.06), (.22, 1.06), (.22, .97)], O_, ax, 36); cyl((-.20, 0, 0), (-.36, 0, 0), .52, 32, .02, m="gun"); hollow("rubber", [(-.06, .6), (-.06, .74), (.02, .78), (.02, .6)], O_, ax, 24)
    for t in H3:
        with grp(RX(t)): box((-.22, 1.02, 0), (.30, .26, .62), .05, m="gun"); box((-.30, .62, 0), (.10, .24, .34), .02, m="dark")
        with grp(RX(t + pi / 3)): box((-.18, 1.02, 0), (.26, .16, .40), .04, m="paint2"); led((-.315, 1.02, 0), (.02, .06, .22))
    [band([(.02, q * .55, .70), (.10, q * .55, 1.0), (.02, q * .55, 1.32), (-.05, q * .55, 1.02)], .20, .06, "canvas2", (0, 1, 0), 10) for q in (-1, 1)]; hose([(-.2, .75, -.75), (-.25, .55, -1.12), (-.15, .0, -1.25), (.0, -.35, -1.1)], .05); F = part("Frame")
    hollow("gun", [(.34, .30), (.34, .50), (.46, .48), (.46, .32)], O_, ax)
    for i in range(9):
        with grp(RX(i * 2 * pi / 9)): box((-.44, .40, 0), (.10, .10, .07), .01, m="copper" if i % 3 == 0 else "dark")
    lens((-.43, 0, 0), .20, -1, "EmitCoil"); R_ = part("Core"); B = []; piv = dict(Core=(-.4, 0, 0))
    for i, t in enumerate(H3):                                                                       # 날개: 닫히면 가운데를 덮는 세 조각
        with grp(RX(t)):
            a = pi / 3 - .03; P = [(.06, 0)] + [(.92 * cos(u), .92 * sin(u)) for u in np.linspace(-a, a, 7)]; loft([[(x, y, z) for y, z in P] for x in (-.50, -.60)], "shell", .025); loft([[(x, .30 + (y - .30) * .68, z * .68) for y, z in P] for x in (-.59, -.66)], "paint2", .02); box((-.67, .62, 0), (.02, .30, .05), 0, m="EmitCoil" if i == 0 else "hazard"); box((-.46, .95, 0), (.16, .20, .40), .03, m="gun"); cyl((-.48, 1.04, -.30), (-.48, 1.04, .30), .07, 12, m="steel")
            for q in (-1, 1): cyl((-.50, .55, q * .20), (-.475, .55, q * .20), .11, 16, m="Glass")
        B.append(part(f"Blade{i}")); piv[f"Blade{i}"] = (-.48, 1.04 * cos(t), 1.04 * sin(t))
    bl = lambda i, keys, n=6: about((0, sin(H3[i]), -cos(H3[i])), keys, n)                            # 접선 축. +각 = 안쪽 끝이 뒤(-X)로 젖혀진다
    m = dict(Open=dict(length=1.7, tracks={f"Blade{i}": bl(i, [(0, 0), (.12 + .14 * i, 0), (.75 + .14 * i, 124), (.9 + .14 * i, 114), (1.05 + .14 * i, 118)]) for i in range(3)} | dict(Core=dict(pos=go((-.012, 0, 0), .9, 1.3), rot=[(0, (0, 0, 0)), (.9, (0, 0, 0)), (1.7, (200, 0, 0))])), events=[(.12, "beep"), (.75, "thud"), (.89, "thud"), (1.03, "thud"), (1.4, "flash")]),
             Work=dict(length=2.0, loop=True, tracks={f"Blade{i}": bl(i, [(round(2 * k / 16, 4), 118 + 4 * sin(2 * pi * k / 16 + i * 2)) for k in range(17)], 1) for i in range(3)} | dict(Core=dict(rot=[(0, (0, 0, 0)), (2, (720, 0, 0))], pos=[(0, (-.012, 0, 0)), (2, (-.012, 0, 0))], ease="linear"))), Idle=dict(length=4.0, loop=True, tracks={f"Blade{i}": bl(i, [(round(4 * k / 12, 4), (1 + .4 * i) * (1 - cos(2 * pi * k / 12))) for k in range(13)], 1) for i in range(3)}))
    return [F, R_] + B, dict(pivots=piv, points=dict(Fx=(-.8, 0, 0))), m, (1.30, 0, 1.9)

# ====================================================== 굽기 ======================================================
ALL = [helmet_scout, helmet_heavy, helmet_engineer, chest_light, chest_heavy, shoulder_pair, gauntlet_tool, gauntlet_power, boots_mag, pack_jet, pack_shield, pack_oxygen, pack_cargo, pack_drone, exo_legs, belt_pouches, cloak_unit]
sk._add.__defaults__ = (.012, 1); box.__defaults__ = (.012, (0, 0, 0), 1, None)                               # 모깎기 한 단. 둥근 느낌은 노멀에 구워진다
ARG = sys.argv[sys.argv.index("--") + 1:]; OUT = ARG[0]; names = [f.__name__ for f in ALL] if len(ARG) < 2 or ARG[1] == "all" else ARG[1].split(","); size = int(ARG[2]) if len(ARG) > 2 else 2048; views = [] if len(ARG) > 3 and ARG[3] == "none" else (ARG[3].split(",") if len(ARG) > 3 else ["front", "rear"]); film = ARG[4] if len(ARG) > 4 else "film"; FIT = "fit" in ARG
_ps = sk.paint_shader
def _ps2(m): bpy.context.scene.render.bake.margin = max(1, int(size * .0012)); return _ps(m)
sk.paint_shader = _ps2
def flat(main, name, out, size_):
    """굽지 않고 재질 색만 칠한다(모양 잡기용)."""
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        if m.name in sk.PAL: c, r, me = sk.PAL[m.name][:3]; b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
        elif m.name in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = 5
        elif m.name == "Glass": b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .55
if not size: gk._bake = flat
def tree(n, out, par):
    """짝으로 된 물건(장화·어깨): 뿌리가 둘이 되도록 부모를 매고 다시 내보낸다."""
    O = bpy.data.objects; at = {k: O[k].location.copy() for k in par}
    for k, p in par.items():
        if p: O[k].parent = O[p]; O[k].matrix_parent_inverse.identity(); O[k].location = at[k] - at[p]
    bpy.context.view_layer.update(); L = [o for o in O if o.name in par or o.name.startswith("P_")]; bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{n}.blend"); sk.pick(L); bpy.ops.export_scene.fbx(filepath=f"{out}/{n}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
for f in ALL:
    n = f.__name__
    if n not in names: continue
    start(); sk.PAL.clear(); sk.PAL.update(PAL0); P, kw, mo, hu = f(); out = f"{OUT}/{n}"; tr = kw.pop("tree", None); info = kw.pop("info", None); v = np.array([w.co for o in P for w in o.data.vertices]); lo, hi = v.min(0), v.max(0)
    kw["points"] = dict(kw.get("points") or {}, Ground=((lo[0] + hi[0]) / 2 if n != "exo_legs" else 0, 0, lo[2])); print("G", n, "아래", lo.round(2), "위", hi.round(2)); kw["parent"] = {} if tr else (kw.get("parent") or {P[1].name: P[0].name})
    finish(n, P, out, size=size, **kw)
    if tr: tree(n, out, tr)
    mk.write(out, n, mo, info)
    if views: preview(out, n, views, res=(900, 800))
    if film.startswith("film"):
        for c in film[5:].split(",") if ":" in film else [next(iter(mo))]:
            if c in mo: mk.film(out, n, mo, c, 5, "rear" if n.startswith(("pack", "cloak", "belt")) else "front", (560, 520))
    if FIT and hu is not None: human(hu); preview(out, n + "_fit", ("front", "rear"), res=(700, 900))
