import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
import gear_kit as gk, motion_kit as mk, traceback, json, time
"""주인공 시점 물건(갈래 fp)의 공용 도구. fp_visor.py, fp_gear.py, fp_cockpit.py가 쓰고 fp_build.py가 돌린다.
1 = 10cm, 앞 = +X, 왼쪽 = +Y, 위 = +Z. 투구 테두리와 조종석의 원점은 눈, 손에 드는 것의 원점은 손잡이다. 조각 도구는 wear_build.py와 같은 것이다(그 파일은 불러오면 바로 굽기 시작해서 옮겨 적었다)."""
S_ = "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad"
sk.PAL.update(white=((176, 174, 162), .55, .02, .8, .7), blue=((52, 88, 112), .5, .03, .9, .8), red=((108, 42, 28), .55, .03, 1, .9), scrn=((9, 13, 17), .30, 0, 0, 0), canvas=((78, 78, 58), .95, 0, 0, .4), canvas2=((56, 58, 46), .95, 0, 0, .4), edge=((160, 160, 154), .32, .8, .3, .3),
              pad=((70, 71, 63), .90, 0, 0, .35), pad2=((92, 90, 74), .92, 0, 0, .4), foam=((44, 45, 43), .95, 0, 0, .3), tan=((128, 112, 82), .72, 0, .5, .5), foil=((132, 130, 122), .36, .7, .2, .4), food=((104, 74, 44), .85, 0, 0, .3), rock=((74, 62, 52), .88, .02, .3, .8), chip=((26, 44, 38), .5, .05, .2, .3), glove=((58, 57, 50), .85, 0, .2, .4))
sk.EMIT.update(EmitCrystal=((132, 200, 244), 1.5), EmitFlare=((255, 92, 48), 12))
PAL0 = dict(sk.PAL); V = Vector; pi = math.pi; sin, cos, rad = math.sin, math.cos, math.radians
sk._add.__defaults__ = (.012, 1); box.__defaults__ = (.012, (0, 0, 0), 1, None)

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


def cols(x, y, z): return Matrix((x, y, z)).transposed()
def screen(c, u, v, w, h, mat="Screen"):
    """화면 면. u = 오른쪽, v = 위. UV는 화면 하나가 0~1 전부다."""
    c, u, v = V(c), V(u).normalized(), V(v).normalized(); return quad([c - u * w / 2 - v * h / 2, c + u * w / 2 - v * h / 2, c + u * w / 2 + v * h / 2, c - u * w / 2 + v * h / 2], mat)
def quad(P, mat, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
    bm = bmesh.new(); L = bm.loops.layers.uv.new("UVMap"); f = bm.faces.new([bm.verts.new(p) for p in P])
    for l, t in zip(f.loops, uvs): l[L].uv = t
    n = len(sk.OBJ); raw(bm, mat); return sk.OBJ[n] if len(sk.OBJ) > n else None
def grid(P, m, uv=None, eye=None, closed=False):
    """점 격자 P[i][j]를 한 겹 면으로. eye를 주면 면이 그쪽을 본다. closed = j 방향으로 이어진다."""
    bm = bmesh.new(); W = [[bm.verts.new(p) for p in r] for r in P]; L = bm.loops.layers.uv.new("UVMap") if uv else None; J = len(P[0])
    for i in range(len(P) - 1):
        for j in range(J if closed else J - 1):
            k = (j + 1) % J; f = bm.faces.new((W[i][j], W[i][k], W[i + 1][k], W[i + 1][j]))
            if L:
                for l, (a, b) in zip(f.loops, ((i, j), (i, k), (i + 1, k), (i + 1, j))): l[L].uv = uv(a, b)
    bm.normal_update()
    if eye is not None:
        s = sum((V(eye) - f.calc_center_median()).normalized().dot(f.normal) * f.calc_area() for f in bm.faces)
        if s < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new("g"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("g", me); bpy.context.collection.objects.link(o)
    with mt(m): return sk._add(o, 0)
def cap(c, n, r=.03, m="steel"):
    """납작한 육각홈 나사."""
    c, n = V(c), V(n).normalized(); cyl(c - n * r * .6, c + n * r * .45, r, 16, 0, r * .86, m=m); cyl(c + n * r * .40, c + n * r * .47, r * .5, 6, m="rubber")

# ---------- 코앞에서 보는 재질: 천의 올, 고무의 잔결, 쇠의 줄무늬를 더한다 ----------
_ps = sk.paint_shader
def _fine(m):
    r = _ps(m); nt = m.node_tree; N = lambda t: next(x for x in nt.nodes if x.type == t); bp = N("BUMP"); K = nt.links.new
    def n(t, **k):
        x = nt.nodes.new(t); [setattr(x, a, b) for a, b in k.items()]; return x
    geo = N("NEW_GEOMETRY"); cloth = m.name in ("fabric", "canvas", "canvas2", "pad", "pad2", "blanket", "pillow", "glove"); old = bp.inputs["Height"].links[0].from_socket
    if cloth:
        s = n("ShaderNodeSeparateXYZ"); K(geo.outputs["Position"], s.inputs[0])
        def wave(a, b, k):
            x = n("ShaderNodeMath", operation="MULTIPLY_ADD"); K(s.outputs[a], x.inputs[0]); x.inputs[1].default_value = .6; K(s.outputs[b], x.inputs[2]); y = n("ShaderNodeMath", operation="MULTIPLY"); K(x.outputs[0], y.inputs[0]); y.inputs[1].default_value = k; z = n("ShaderNodeMath", operation="SINE"); K(y.outputs[0], z.inputs[0]); return z.outputs[0]
        a, b = wave(0, 1, 330), wave(0, 2, 330); x = n("ShaderNodeMath", operation="MULTIPLY"); K(a, x.inputs[0]); K(b, x.inputs[1]); extra, amp = x.outputs[0], .55
    else:
        v = n("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 90 if m.name in ("rubber", "foam") else 45; K(geo.outputs["Position"], v.inputs["Vector"]); extra, amp = v.outputs[0], .35 if m.name in ("rubber", "foam") else .10
    x = n("ShaderNodeMath", operation="MULTIPLY_ADD"); K(extra, x.inputs[0]); x.inputs[1].default_value = amp; K(old, x.inputs[2]); K(x.outputs[0], bp.inputs["Height"]); return r
sk.paint_shader = _fine

# ---------- 굽지 않고 색만 ----------
def flat(main, name, out, size):
    for m in bpy.data.materials: tint(m)
def tint(m):
    m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
    if not b: return
    if m.name in sk.PAL: c, r, me = sk.PAL[m.name][:3]; b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
    elif m.name in sk.EMIT: b.inputs["Base Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = 3
    elif m.name in ("Glass", "VisorGlass"): b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .3 if m.name == "Glass" else .04; m.surface_render_method = "BLENDED"
    elif m.name == "Screen": screen_look(m)
    elif m.name == "Holo": b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (.25, .65, 1, 1); b.inputs["Emission Strength"].default_value = .8; b.inputs["Alpha"].default_value = .35; m.surface_render_method = "BLENDED"
def screen_look(m):
    """확인 그림에서만 쓰는 화면 무늬(격자와 막대)."""
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; c = nt.nodes.new("ShaderNodeTexBrick"); u = nt.nodes.new("ShaderNodeUVMap"); nt.links.new(u.outputs[0], c.inputs[0]); c.inputs["Scale"].default_value = 6; c.inputs["Color1"].default_value = (.004, .012, .018, 1); c.inputs["Color2"].default_value = (.006, .03, .045, 1); c.inputs["Mortar"].default_value = (.10, .42, .60, 1); c.inputs["Mortar Size"].default_value = .012; b.inputs["Base Color"].default_value = (0, 0, 0, 1); nt.links.new(c.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.6; b.inputs["Roughness"].default_value = .15

# ---------- 1인칭 그림: 세로 시야 70도, 16:9 ----------
def stage(sun=2.2, sky=(.42, .46, .52), fill=.0):
    s = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
    s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 64; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 92
    w = bpy.data.worlds.get("fp") or bpy.data.worlds.new("fp"); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); L = nt.links.new
    tc, sp, rp, bg, ou = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB", "ShaderNodeBackground", "ShaderNodeOutputWorld")); L(tc.outputs["Generated"], sp.inputs[0]); mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -.3; mr.inputs[2].default_value = .5; L(sp.outputs[2], mr.inputs[0]); L(mr.outputs[0], rp.inputs[0]); L(rp.outputs[0], bg.inputs[0]); L(bg.outputs[0], ou.inputs[0])
    e = rp.color_ramp.elements; e[0].position = 0; e[0].color = (.10, .065, .04, 1); e[1].position = 1; e[1].color = (*sky, 1); a = e.new(.36); a.color = (.20, .14, .09, 1); a = e.new(.385); a.color = (.62, .58, .52, 1); s.world = w
    def light(t, e, rot=None, at=(0, 0, 0), size=.1, col=(1, 1, 1)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", t)); l.data.energy = e; l.data.color = col; l.location = at
        if t == "AREA": l.data.size = size; l.rotation_euler = (V(rot) - V(at)).to_track_quat("-Z", "Y").to_euler()
        elif rot: l.rotation_euler = V(rot).to_track_quat("-Z", "Y").to_euler()
        if t == "POINT": l.data.shadow_soft_size = size
        s.collection.objects.link(l)
    if sun: light("SUN", sun, (.55, .45, -.75), col=(1, .93, .84))
    if fill: light("POINT", fill, at=(-.02, .0, .06), size=.05, col=(.9, .95, 1))
    return light
def eye(fn, at=(0, 0, 0), look=(1, 0, 0), res=(1280, 720), fov=70):
    s = bpy.context.scene; c = bpy.data.objects.get("eye") or bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
    if c.name not in s.collection.objects: s.collection.objects.link(c)
    s.camera = c; c.data.sensor_fit = "VERTICAL"; c.data.angle = rad(fov); c.data.clip_start = .01; c.location = at; c.rotation_euler = V(look).to_track_quat("-Z", "Y").to_euler(); s.render.resolution_x, s.render.resolution_y = res; s.render.filepath = fn; bpy.ops.render.render(write_still=True)

# ---------- 1인칭 팔을 불러와 자세를 잡는다 ----------
class Arms:
    def __init__(s):
        with bpy.data.libraries.load(f"{S_}/gear/arms_fp/arms_fp.blend") as (a, b): b.objects = list(a.objects)
        s.O = {o.name.split(".")[0]: o for o in b.objects if o}; [bpy.context.scene.collection.objects.link(o) for o in s.O.values()]; s.rig = s.O["Arms"]; s.hide("RL"); bpy.context.view_layer.update(); s.rest = {k: o.matrix_world.copy() for k, o in s.O.items()}
    def hide(s, side): [setattr(s.O["Mesh_" + k], "hide_render", True) for k in side]
    def pose(s, name, side="R"):
        """손 자세를 놓고 그 손의 기준점 행렬을 돌려준다."""
        pb = s.rig.pose.bones; fc = [t.strips[0].action for t in s.rig.animation_data.nla_tracks if t.name == name][0]
        for c in fc.layers[0].strips[0].channelbags[0].fcurves:
            b = pb[c.data_path.split('"')[1]]
            if b.name[-1] in side: b.rotation_mode = "QUATERNION"; getattr(b, c.data_path.split(".")[-1])[c.array_index] = c.evaluate(1)
        for k in side: s.O["Mesh_" + k].hide_render = False
        bpy.context.view_layer.update()
    def at(s, mark): return s.O[mark].matrix_world.copy()
    def move(s, M): s.rig.matrix_world = M @ s.rig.matrix_world; bpy.context.view_layer.update()
def hold(p, ax, side="R", name="GripPistol"):
    """총 손잡이를 쥔 손을 p에 있는 봉(축 ax, 엄지 쪽이 +)에 돌려 댄다."""
    A = Arms(); A.pose(name, "RL"); A.hide("L" if side == "R" else "R"); W = A.at("P_Weapon_R"); d = W.to_3x3() @ V((.27, 0, 1)).normalized(); c = W @ V((-.015, 0, -.055))
    if side == "L": d.y *= -1; c.y *= -1
    ax = V(ax).normalized(); A.move(Matrix.Translation(p) @ d.rotation_difference(ax).to_matrix().to_4x4() @ Matrix.Translation(-c)); flat_ = lambda v: (v - ax * v.dot(ax)).normalized()
    a = flat_(A.rig.matrix_world @ A.rig.pose.bones["LowerArm_" + side].head - V(p)); b = flat_(V((-1, .45 if side == "L" else -.45, -.55))); A.move(Matrix.Translation(p) @ Matrix.Rotation(math.atan2(ax.dot(a.cross(b)), a.dot(b)), 4, ax) @ Matrix.Translation(-V(p))); return A          # 봉을 축으로 돌려 팔꿈치를 뒤, 아래, 바깥에 둔다
