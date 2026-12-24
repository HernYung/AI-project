"""새 동면 크루의 겉모습: 바탕 몸 놓기, 피부 재질, 눈(공막·홍채·각막), 속눈썹, 눈썹. sculpt_loop.py의 단계 파일에서 부른다. 얼굴 좌표 cm(x 왼쪽, y 앞, z 위)."""
import bpy, math, os, sys, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh_base as mb
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
A = lambda *v: np.array(v, float); unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
def lin(c): return tuple(((x / 255) / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4) for x in c)
def obj(S, name, P, F, mat, UV=None, smooth=True, soft=False, attr=None):
    """얼굴 좌표 점으로 물체를 새로 만든다(같은 이름은 지운다)."""
    o = bpy.data.objects.get(name)
    if o: m = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(m)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in S.w(np.asarray(P))], [], [tuple(int(i) for i in f) for f in F]); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if UV is not None: l = me.uv_layers.new(name="UVMap"); i = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", i); l.data.foreach_set("uv", np.asarray(UV, np.float32)[i].ravel())
    for k, v in (attr or {}).items(): a = me.attributes.new(k, "FLOAT", "POINT"); a.data.foreach_set("value", np.asarray(v, np.float32))
    if soft: o["soft"] = 1
    return o
def mat(name):
    m = bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name); m.use_nodes = True; return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]
class N:
    """짧게 쓰는 노드 잇기."""
    def __init__(s, nt): s.t = nt
    def __call__(s, kind, out=0, **k):
        n = s.t.nodes.new("ShaderNode" + kind)
        for q, v in k.items():
            if q.startswith("i_"): q = int(q[2:]); s.t.links.new(v, n.inputs[q]) if hasattr(v, "node") else setattr(n.inputs[q], "default_value", v)
            else: setattr(n, q, v)
        return n.outputs[out]
    def f(s, op, a, b=0.): return s("Math", operation=op, i_0=a, i_1=b)
    def mix(s, f, a, b, t="MIX"): return s("Mix", 2, data_type="RGBA", blend_type=t, i_0=f, i_6=a, i_7=b)
    def step(s, v, a, b, c=0., d=1.): return s("MapRange", interpolation_type="SMOOTHSTEP", i_0=v, i_1=a, i_2=b, i_3=c, i_4=d)
    def at(s, k): return s("Attribute", 2, attribute_name=k)
# ---------- 바탕 몸 ----------
def base(S, T, H, race, expr=("eye-left-closure", "eye-right-closure")):
    m = mb.make(T, H, race, expr); k = mb.marks(m); P, F = m["P"][:13380], m["F"]; me = bpy.data.meshes.new("Body"); me.from_pydata(P.tolist(), [], F.tolist()); l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", m["UV"].reshape(-1).astype(np.float32)); me.polygons.foreach_set("use_smooth", [True] * len(F))
    im = bpy.data.images.load(mb.D + "/textures/mpfb_lips.jpg"); n = im.size[0]; px = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(n, n, 4)[..., 0]; bpy.data.images.remove(im); uv = m["UV"].reshape(-1, 2); q = px[(uv[:, 1] * (n - 1)).round().astype(int) % n, (uv[:, 0] * (n - 1)).round().astype(int) % n]; lip = np.zeros(13380); np.maximum.at(lip, F.ravel(), q); C = sum(m["expr"].values())[:13380] if m["expr"] else P * 0
    for nm, v in (("lip0", lip), ("cx", C[:, 0]), ("cy", C[:, 1]), ("cz", C[:, 2])): a = me.attributes.new(nm, "FLOAT", "POINT"); a.data.foreach_set("value", v.astype(np.float32))
    o = bpy.data.objects.new("Body", me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; d = o.modifiers.new("s", "SUBSURF"); d.levels = 1; bpy.ops.object.modifier_apply(modifier="s"); d = o.modifiers.new("Fine", "SUBSURF"); d.levels = 0; d.render_levels = 1
    S.body = o; S.frame((0, k["eye"][1], k["eye"][2])); e = k["eye"]; o["eye"] = [float(e[0] * 100), 0., 0.]; o["eye_r"] = float(k["eye_r"][2] * 100); np.set_printoptions(precision=2, suppress=True)
    print("G 눈", list(o["eye"]), o["eye_r"], "코끝", S.f(k["tip"]).round(2), "머리끝", round((k["top"] - S.o[2]) * 100, 2), "옆얼굴", S.f(k["prof"])[::4, 1:].round(2).tolist(), flush=True)
def lids(S, gap=.035):
    """눈꺼풀이 눈알을 파고들지 않게 밖으로 민다."""
    c, r = A(*S.body["eye"]), S.body["eye_r"]
    for g in (1, -1): D = S.P - c * A(g, 1, 1); d = np.linalg.norm(D, axis=1); q = (d < r + gap) & (D[:, 1] > .2) & (d > r * .55); S.P[q] = (c * A(g, 1, 1) + D[q] / d[q, None] * (r + gap))
def attr(S, k): a = np.empty(len(S.P), np.float32); S.body.data.attributes[k].data.foreach_get("value", a); return a.astype(float)
def surf(S): S.store(); return BVHTree.FromPolygons([tuple(p) for p in S.P], [tuple(p.vertices) for p in S.body.data.polygons])
def hit(b, x, z, y=20.): h = b.ray_cast(V((x, y, z)), V((0, -1, 0))); return (A(*h[0]), -A(*h[1])) if h[0] is not None else (None, None)
def eye_to(S, x=None, y=0., z=0., r=None):
    """눈알과 둘레 살을 함께 옮긴다. x = 눈 가운데의 새 x(cm), r = 새 눈알 반지름."""
    e = A(*S.body["eye"]); d = A((x if x is not None else e[0]) - e[0], y, z); S.grab(tuple(e + A(0, 1, 0)), (2.9, 4, 2.3), tuple(d), hard=.45); S.body["eye"] = [float(v) for v in e + d]
    if r: S.body["eye_r"] = float(r)
def ball(S, r):
    """눈알을 앞면 자리는 그대로 두고 크게 해서 눈구석의 빈틈을 메운다."""
    e = list(S.body["eye"]); e[1] -= r - S.body["eye_r"]; S.body["eye"] = e; S.body["eye_r"] = float(r); lids(S)
def fissure(S, w=1., h=1., tilt=0., up=0.):
    """눈 틈을 넓히고(w), 높이고(h), 눈꼬리를 올리고(tilt cm), 위 눈꺼풀만 더 연다(up cm). 눈알을 따라 미끄러진다."""
    e = A(*S.body["eye"]); r = S.body["eye_r"] + e[1]; c = (e[0], r, 0); S.scale(c, (2.3, 2.2, 1.55), (w, 1, h), hard=.45)
    if tilt: S.grab((e[0] + 1.3, r * .5, 0), (1.3, 1.8, 1.0), (0, 0, tilt)); S.grab((e[0] - 1.3, r * .5, 0), (.9, 1.5, .8), (0, 0, -tilt * .25))
    if up: S.grab((e[0], r, .75), (1.5, 1.6, .75), (0, 0, up))
    lids(S)
def lid_edge(S, b, n=44):
    """왼눈의 위·아래 눈꺼풀 끝선. 앞에서 쏜 광선이 눈알보다 앞의 살에 닿기 시작하는 높이를 찾는다."""
    c, r = A(*S.body["eye"]), S.body["eye_r"]; U, L = [], []
    def skin(x, z): p, _ = hit(b, x, z); d2 = r * r - (x - c[0]) ** 2 - (z - c[2]) ** 2; return p is not None and p[1] > c[1] + (math.sqrt(d2) if d2 > 0 else -9)
    for x in np.linspace(c[0] - r * 1.15, c[0] + r * 1.15, n * 2):
        zz = [z for z in np.arange(-1.1, 1.1, .02) if not skin(x, c[2] + z)]
        if len(zz) < 2: continue
        for lst, z, s in ((U, max(zz), 1), (L, min(zz), -1)): p, _ = hit(b, x, c[2] + z + s * .03); lst.append(p) if p is not None else None
    return np.array(U), np.array(L)
# ---------- 피부 ----------
def skin(S, tone, lipc, red=(196, 104, 88), blush=.24, stubble=0., pore=1., gloss=.42, lid=(182, 108, 96), hair=None, lipmix=.85, lidk=.30):
    P = S.P; g = lambda c, r: np.minimum(1, sum(S.fall(q, r) for q, _ in S.both(c, True))); e = S.body["eye"]; me = S.body.data
    M = dict(under=np.clip(g((e[0] - .1, 2.4, -1.45), (1.9, 2.2, .75)), 0, 1), fold=np.clip(g((1.75, 2.8, -4.7), (.8, 1.8, 1.0)), 0, 1), ez=np.clip(1.6 * g((e[0], 1.2, 0), (2.3, 3, 1.7)), 0, 1), red=np.clip(g((4.3, 4.4, -3.6), (2.6, 4, 1.9)) + .55 * g((0, 7, -4.), (1.3, 3, 1.2)) + .35 * g((0, 5, -10.5), (2, 3, 1.4)) + .8 * g((7.6, -4, -2), (1.6, 3.5, 4)), 0, 1), lidm=np.clip(g((e[0], 2.5, .55), (2.1, 2.2, .75)) + .55 * g((e[0], 2.5, -.75), (1.9, 2.2, .55)), 0, 1), oil=np.clip(g((0, 6, 4), (3, 4, 3)) + g((0, 7, -2.6), (1, 3, 3)) + .5 * g((0, 5, -9.8), (1.6, 3, 1)), 0, 1), beard=np.clip(g((0, 5, -8.6), (4.4, 6, 3.6)) + g((4.6, 0, -8.5), (3.6, 6, 3.6)) + g((0, 6, -5.6), (2.8, 3, 1.1)) + g((2.6, 3, -7), (2.2, 3, 2.6)), 0, .95) / .95)
    for k, v in M.items(): a = me.attributes.get(k) or me.attributes.new(k, "FLOAT", "POINT"); a.data.foreach_set("value", v.astype(np.float32))
    m, nt, b = mat("Skin"); n = N(nt); ps = n("TexCoord", 3); ns = lambda s, d=4, r=.55: n("TexNoise", i_0=ps, i_2=s, i_3=d, i_4=r); t = lin(tone); col = lambda c: (*lin(c), 1)
    im = bpy.data.images.load(mb.D + "/textures/mpfb_lips.jpg", check_existing=True); im.colorspace_settings.name = "Non-Color"; lp = n.step(n.f("ADD", n("TexImage", image=im), n.step(ns(300, 2), .3, .7, -.12, .12)), .12, .95); blot = ns(35); c = n.mix(n.step(blot, .30, .72), (*[x * k for x, k in zip(t, (.96, .92, .90))], 1), (*[min(1, x * 1.05) for x in t], 1)); c = n.mix(n.step(ns(140, 3), .52, .72, 0, .14), c, col(red)); c = n.mix(n.step(ns(520, 5, .7), .55, .75, 0, .16 * pore), c, (*[x * .62 for x in t], 1)); c = n.mix(n.step(ns(210, 2), .66, .74, 0, .22 * pore), c, (*[x * .60 for x in t], 1))
    c = n.mix(n.f("MULTIPLY", n.at("red"), n.f("MULTIPLY", n.step(blot, .25, .7, .6, 1), blush)), c, col(red)); c = n.mix(n.f("MULTIPLY", n.at("ez"), .75), c, (*[a * b for a, b in zip(t, (.94, .78, .74))], 1)); c = n.mix(n.f("MULTIPLY", n.at("lidm"), lidk), c, col(lid))
    c = n.mix(n.f("MULTIPLY", n.at("under"), .34), c, (*[a * b for a, b in zip(t, (.74, .60, .62))], 1)); c = n.mix(n.f("MULTIPLY", n.at("fold"), .30), c, col(red))
    if stubble: c = n.mix(n.f("MULTIPLY", n.f("MULTIPLY", n.at("beard"), n.step(ns(75, 4, .65), .34, .66, .35, 1.15)), n.step(n("TexVoronoi", i_0=ps, i_2=900), .20, .42, stubble, stubble * .35)), c, col((70, 62, 60)))
    c = n.mix(n.f("MULTIPLY", lp, n.step(ns(260, 2), .3, .7, lipmix - .1, lipmix + .06)), c, col(lipc))
    if hair: c = n.mix(n.f("MULTIPLY", n.at("scalp"), n.step(ns(420, 3, .7), .30, .62, .86, 1.)), c, col(hair))
    nt.links.new(c, b.inputs["Base Color"])
    ro = n.f("ADD", gloss, n.step(ns(90, 4), .3, .7, -.05, .07)); ro = n.f("SUBTRACT", ro, n.f("MULTIPLY", n.at("oil"), .13)); ro = n.f("SUBTRACT", ro, n.f("MULTIPLY", lp, .13)); ro = n.f("SUBTRACT", ro, n.f("MULTIPLY", n.at("lidm"), .05)); ro = n.f("ADD", ro, n.f("MULTIPLY", n.at("scalp"), .45 if hair else 0.)); nt.links.new(ro, b.inputs["Roughness"])
    nt.links.new(n.f("SUBTRACT", 1., n.f("MULTIPLY", n.at("ez"), .88)), b.inputs["Subsurface Weight"]); b.inputs["Subsurface Radius"].default_value = (1, .42, .27); nt.links.new(n.f("MULTIPLY", .0017, n.f("SUBTRACT", 1., n.f("MULTIPLY", n.at("ez"), .0))), b.inputs["Subsurface Scale"]); b.inputs["Specular IOR Level"].default_value = .42; b.inputs["Coat Roughness"].default_value = .25; nt.links.new(n.f("MULTIPLY", lp, .22), b.inputs["Coat Weight"])
    po = n.step(n("TexVoronoi", i_0=ps, i_2=1150, i_8=1.), .0, .45); st = n("TexNoise", i_0=n("Mapping", i_0=ps, i_3=(1, .4, .16)), i_2=900, i_3=2); h = n.f("ADD", n.f("MULTIPLY", po, .55 * pore), n.f("MULTIPLY", ns(1600, 3), .35 * pore)); h = n("Mix", data_type="FLOAT", i_0=lp, i_2=h, i_3=n.f("MULTIPLY", st, 1.5)); nt.links.new(n("Bump", i_0=.75, i_1=.00036, i_3=h), b.inputs["Normal"]); S.body.data.materials.clear(); S.body.data.materials.append(m)
# ---------- 동면복 깃 ----------
def suit(S, z0=-16.2, tilt=.22, tab=(196, 200, 196), cloth=(46, 56, 64)):
    """얼굴 검수용 동면복 윗부분: 몸 겉면을 띄워 만든 천과 도톰한 깃. 깃 위 선은 z0 + 뒤로 갈수록 tilt만큼 오른다."""
    P = S.P; pl = z0 - tilt * (P[:, 1] + 5); F = np.array([p.vertices[:] for p in S.body.data.polygons]); hi = P[:, 2] - pl; F = F[(hi[F] < 0).any(1) & (P[F][..., 2] > -48).all(1) & (hi[F] < 3).all(1)]; u, F = np.unique(F, return_inverse=True); F = F.reshape(-1, 4); Q = P[u].copy(); n = S.normals()[u]; h = hi[u]; e = np.concatenate([F[:, [i, (i + 1) % 4]] for i in range(4)]); e = np.concatenate([e, e[:, ::-1]]); e = e[(h[e[:, 0]] < 0) & (h[e[:, 1]] >= 0)]; t = -h[e[:, 0]] / (h[e[:, 1]] - h[e[:, 0]]); X = Q[e[:, 0]] + (Q[e[:, 1]] - Q[e[:, 0]]) * t[:, None]; c_ = np.bincount(e[:, 1], minlength=len(Q)); up_ = h >= 0; Q[:, 2] -= np.maximum(h, 0)          # 깃 선을 지나는 모서리 위의 점으로 옮겨 매끈하게 자른다
    for j in range(3): Q[c_ > 0, j] = (np.bincount(e[:, 1], X[:, j], len(Q)) / np.maximum(c_, 1))[c_ > 0]
    F = F[~(up_[F] & (c_[F] == 0)).any(1)]; h = np.minimum(h, 0)
    rad_ = np.hypot(Q[:, 0], Q[:, 1] + 5.5); band = np.clip((h + 2.6) / .25, 0, 1) * np.clip((9.5 - rad_) / .3, 0, 1); off = .28 + .30 * band * np.clip(-h / .35 + .35, 0, 1) - .10 * np.exp(-((h + 2.75) / .12) ** 2); Q = Q + n * off[:, None]
    e = np.sort(np.concatenate([F[:, [i, (i + 1) % 4]] for i in range(4)]), 1); q, c = np.unique(e, axis=0, return_counts=True); rim = q[(c == 1) & (h[q] > -.01).all(1)]; r_, inv = np.unique(rim, return_inverse=True); inv = inv.reshape(-1, 2); k = len(Q); R_ = Q[r_]; c2 = np.maximum(np.bincount(inv.ravel(), minlength=len(r_)), 1)[:, None]
    for _ in range(25): Z = np.zeros_like(R_); np.add.at(Z, inv[:, 0], R_[inv[:, 1]]); np.add.at(Z, inv[:, 1], R_[inv[:, 0]]); R_ = R_ * .5 + Z / c2 * .5
    Q[r_] = R_
    
    m, nt, b = mat("Suit"); n_ = N(nt); ps = n_("TexCoord", 3); w = n_.f("MULTIPLY", n_("TexWave", i_0=ps, i_1=520.), n_("TexWave", i_0=ps, i_1=520., bands_direction="Z")); c = n_.mix(n_.step(n_("TexNoise", i_0=ps, i_2=30, i_3=5), .35, .7), (*lin(cloth), 1), (*[x * 1.35 for x in lin(cloth)], 1)); c = n_.mix(n_.f("MULTIPLY", n_.step(n_.at("hh"), -2.72, -2.66), n_.step(n_.at("rd"), 9.4, 9.5, 1, 0)), c, (*[x * .8 for x in lin(tab)], 1)); nt.links.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .78; nt.links.new(n_("Bump", i_0=.4, i_1=.0004, i_3=w), b.inputs["Normal"])
    return obj(S, "SuitTop", Q, F, m, attr=dict(hh=h, rd=rad_))
# ---------- 눈 ----------
def disc(c, R, th, n=48):
    """앞(+y)을 축으로 한 구면 조각. th = 각도 목록(라디안), R = 수 또는 각도마다 반지름."""
    a = np.arange(n) / n * 2 * np.pi; P, F = [], []; R = np.broadcast_to(R, len(th))
    for t, r in zip(th, R): P.append(np.stack([np.cos(a) * math.sin(t) * r, np.full(n, math.cos(t) * r), np.sin(a) * math.sin(t) * r], 1))
    for i in range(len(th) - 1): j = np.arange(n); k = (j + 1) % n; F.append(np.stack([i * n + j, i * n + k, i * n + n + k, i * n + n + j], 1))
    return np.concatenate(P) + c, np.concatenate(F)
def iris_image(col, ring, seed=1, n=512):
    g = np.random.default_rng(seed); y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1; r = np.hypot(x, y); a = np.arctan2(y, x); f = sum(np.sin(a * k + g.uniform(0, 6.28) + 2.0 * np.sin(r * g.uniform(3, 9))) * w for k, w in ((37, .5), (61, .6), (97, .5), (23, .4), (150, .4))) / 1.2; C = A(*col) / 255; D = A(*ring) / 255; s = lambda a_, b_, v: np.clip((v - a_) / (b_ - a_), 0, 1) ** 2 * (3 - 2 * np.clip((v - a_) / (b_ - a_), 0, 1)); q = C * (1 + .28 * f * s(.3, .5, r) * (1 - s(.85, 1, r)))[..., None] * (1 + .35 * (1 - s(.38, .62, r)))[..., None]; q = q + (D - q) * s(.76, .96, r)[..., None]; q = q * (1 - s(.40, .34, r) * 0 - (1 - s(.35, .39, r)))[..., None]
    im = bpy.data.images.get("Iris") or bpy.data.images.new("Iris", n, n); im.pixels.foreach_set(np.dstack([q.clip(0, 1), np.ones((n, n))]).astype(np.float32).ravel()); im.pack(); return im
def eyes(S, col, ring, iris=.60, look=(0, 0), white=(226, 220, 214)):
    """공막 구, 그 앞의 볼록한 각막, 안쪽 홍채. iris = 홍채 반지름(cm). look = (왼쪽, 위)로 보는 각도."""
    c, r = A(*S.body["eye"]), S.body["eye_r"]; t0 = math.asin(iris / r); th = np.r_[np.linspace(t0, .9, 10), np.linspace(1., math.pi - .01, 12)]
    m, nt, b = mat("Sclera"); n = N(nt); d = n.at("rim"); w = n.mix(n.step(n("TexNoise", i_0=n("Mapping", i_0=n("TexCoord", 3), i_3=(1, 1, 3)), i_2=420, i_3=5, i_4=.7, i_8=1.2), .57, .66, 0, .22), (*lin(white), 1), (*lin((190, 92, 80)), 1)); sh = n.at("sh"); w = n.mix(sh, w, (*lin((150, 118, 108)), 1)); nt.links.new(n.mix(n.step(d, .0, .10, 1, 0), w, (*lin(ring), 1)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .18; b.inputs["Subsurface Weight"].default_value = .4; b.inputs["Subsurface Scale"].default_value = .002
    mi, nt, b = mat("Iris"); n = N(nt); nt.links.new(n("TexImage", image=iris_image(col, ring)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .6; b.inputs["Specular IOR Level"].default_value = .08
    mc, nt, b = mat("Cornea"); n = N(nt); g = nt.nodes.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .02; tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(n.f("MULTIPLY", n("Fresnel", i_0=1.38), .9), mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(g.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs[0])
    mw, nt, b = mat("Tear"); b.inputs["Base Color"].default_value = (*lin((216, 172, 160)), 1); b.inputs["Roughness"].default_value = .06; b.inputs["Subsurface Weight"].default_value = .5; b.inputs["Subsurface Scale"].default_value = .002
    U, D_ = lid_edge(S, surf(S)); ic = U[0] if len(U) else A(c[0] - 1.3, 1, 0); th_ = np.linspace(.01, math.pi - .01, 9); P0, F0 = disc(A(0, 0, 0), 1, th_, 16)          # 눈구석 살(누호)
    for g in (1, -1): obj(S, "Caruncle" + "LR"[g < 0], (P0 * A(.15, .20, .09) + ic + A(.07, -.28, -.03)) * A(g, 1, 1), F0, mw)
    if len(U) > 6:                                                              # 눈꺼풀 끝에서 눈알까지 잇는 결막: 3/4에서 빈틈이 보이지 않는다
        E = np.concatenate([U, D_[::-1]]); E = np.stack([np.convolve(np.r_[E[-2:, j], E[:, j], E[:2, j]], np.ones(5) / 5, "valid") for j in range(3)], 1); K = E - c; K /= np.linalg.norm(K, axis=1, keepdims=True); mid = E.mean(0) - c; mid /= np.linalg.norm(mid); n_ = len(E); j = np.arange(n_); rows = []
        for t, o in ((0, -.03), (.33, 0), (.66, 0), (1, 0)): q = K + mid * .035 * t; q /= np.linalg.norm(q, axis=1, keepdims=True); tgt = c + q * (r + .008 - .03 * (t == 1)); X_ = E * (1 - t) + tgt * t + K * o; D3 = X_ - c; l_ = np.linalg.norm(D3, axis=1, keepdims=True); rows.append(c + D3 / l_ * np.maximum(l_, r + (.014 if t < 1 else -.03)))
        P1 = np.concatenate(rows); F1 = np.concatenate([np.stack([i * n_ + j, i * n_ + (j + 1) % n_, (i + 1) * n_ + (j + 1) % n_, (i + 1) * n_ + j], 1) for i in range(3)]); mj, nt, b = mat("Conjunctiva"); n = N(nt); nt.links.new(n.mix(n.step(n.at("ht"), .1, .9), (*lin((186, 120, 108)), 1), (*lin((200, 182, 174)), 1)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .15
        for g in (1, -1): obj(S, "Conj" + "LR"[g < 0], P1 * A(g, 1, 1), F1, mj, attr=dict(ht=np.repeat([0, .33, .66, 1], n_)))
        n2 = len(D_); T1 = D_ - c; T1 /= np.linalg.norm(T1, axis=1, keepdims=True); T2 = T1 + A(0, 0, .035); T2 /= np.linalg.norm(T2, axis=1, keepdims=True); P2 = np.concatenate([D_ + A(0, .005, .005), c + T2 * (r + .03), c + (T2 + (T2 - T1)) / np.linalg.norm(T2 + (T2 - T1), axis=1, keepdims=True) * (r + .004)]); j = np.arange(n2 - 1); F2 = np.concatenate([np.stack([i * n2 + j, i * n2 + j + 1, (i + 1) * n2 + j + 1, (i + 1) * n2 + j], 1) for i in (0, 1)])          # 아래 눈꺼풀의 눈물선
        for g in (1, -1): obj(S, "TearLine" + "LR"[g < 0], P2 * A(g, 1, 1), F2, mc)
    a, e = np.radians(look); R = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(e), -math.sin(e)], [0, math.sin(e), math.cos(e)]])
    for g in (1, -1):
        C = c * A(g, 1, 1); q = "LR"[g < 0]; P, F = disc(0, r, th); obj(S, "Eye" + q, P @ R.T + C, F, m, attr=dict(rim=np.repeat(th - t0, 48), sh=np.clip(.75 * np.clip((P @ R.T)[:, 2] / .55, 0, 1) ** 2 + .7 * np.clip((np.abs((P @ R.T)[:, 0]) - .75) / .7, 0, 1), 0, .8))); rr = np.linspace(.0005, 1, 14); y = r * math.cos(t0) - .06 - .05 * (1 - rr ** 2); an = np.arange(48) / 48 * 2 * np.pi; P = np.concatenate([np.stack([np.cos(an) * iris * 1.01 * k, np.full(48, h), np.sin(an) * iris * 1.01 * k], 1) for k, h in zip(rr, y)]); F = disc(0, 1, rr)[1]; obj(S, "Iris" + q, P @ R.T + C, F, mi, UV=np.stack([P[:, 0], P[:, 2]], 1) / (iris * 2.02) + .5)
        tc = np.linspace(.001, t0 * 1.22, 14); P, F = disc(0, r + .012 + .085 * np.clip(1 - (tc / (t0 * 1.2)) ** 2, 0, 1), tc); obj(S, "Cornea" + q, P @ R.T + C, F, mc)
def ribbon(L, w, up):
    """점 줄을 끝이 가는 납작한 털로. (점, 면)"""
    n = len(L); T = unit(np.gradient(L, axis=0)); B = unit(np.cross(T, up)); k = (w * (1 - np.linspace(0, 1, n) ** 1.6 * .92))[:, None]; i = np.arange(n - 1); return np.concatenate([L - B * k / 2, L + B * k / 2]), np.stack([i, i + 1, n + i + 1, n + i], 1)
def bunch(S, name, L, m, sym=True, **k):
    P, F, n = [], [], 0
    for p, f in L:
        for g in (1, -1) if sym else (1,): P.append(p * A(g, 1, 1)); F.append(f + n); n += len(p)
    return obj(S, name, np.concatenate(P), np.concatenate(F), m, soft=True, **k)
def lashes(S, up=.56, low=.20, n=(150, 60), w=.019, seed=2, color=(18, 14, 14), line=.075):
    """눈꺼풀 끝선에서 난 속눈썹과, 끝선의 얇은 물기 띠."""
    g = np.random.default_rng(seed); b = surf(S); U, D = lid_edge(S, b); L = []; m, nt, bs = mat("Lash"); bs.inputs["Base Color"].default_value = (*lin(color), 1); bs.inputs["Roughness"].default_value = .6; bs.inputs["Specular IOR Level"].default_value = .12
    if len(U) < 6: print("# 눈꺼풀 선을 못 찾음", len(U)); return
    x0, x1 = U[0, 0], U[-1, 0]; print("G 눈 틈(cm) 너비", round(x1 - x0, 2), "높이", round(float((U[:, 2] - D[:, 2]).max()), 2), "눈꼬리 높이 차", round(float(U[-1, 2] - U[0, 2]), 2), flush=True)
    P = S.P; mid = P[(np.abs(P[:, 0]) < .12) & (P[:, 1] > -1)]; li = attr(S, "lip0") > .5; nb = P[(P[:, 1] > 2.4) & (np.abs(P[:, 0]) < 2.6) & (P[:, 2] < -3) & (P[:, 2] > -5.2)]; lo = mid[mid[:, 2] > -13]; wd = lambda z: P[(np.abs(P[:, 2] - z) < .3) & (P[:, 1] > -4) & (P[:, 1] < 8)][:, 0].max() * 2
    print("G 비율: 눈 사이/눈 너비", round(2 * x0 / (x1 - x0), 2), "코 너비", round(float(np.ptp(nb[:, 0])), 2), "입 너비", round(float(np.ptp(P[li][:, 0])), 2), "입술 z", P[li][:, 2].min().round(2), P[li][:, 2].max().round(2), "얼굴 폭(눈·입·턱)", [round(float(wd(z)), 1) for z in (0, -6.5, -9)], flush=True)
    for E, s, ln, k in ((U, 1, up, n[0]), (D, -1, low, n[1])):
        E = np.stack([np.convolve(np.pad(E[:, j], 2, "edge"), np.ones(5) / 5, "valid") for j in range(3)], 1); T = np.linspace(0, len(E) - 1, 400); C = np.stack([np.interp(T, np.arange(len(E)), E[:, j]) for j in range(3)], 1)
        for i in range(k):
            t = .05 + .93 * (i + g.uniform(-.3, .3)) / k; t = min(.99, max(.04, t)); p = C[int(t * 399)]; l = ln * (.45 + .75 * math.sin(math.pi * (.15 + .62 * t))) * g.uniform(.62, 1.15); fan = (t - .42) * 1.25 + g.normal(0, .13); d = unit(A(fan, 1., -.25 if s > 0 else -.45)); q = np.linspace(0, 1, 7)[:, None]; curl = A(0, -.15, s * (.95 if s > 0 else .30)); L.append(ribbon(p + A(0, -.01, -.02 * s) + d * l * .72 * q + curl * l * q ** 2, w * (1 if s > 0 else .7), A(0, -.3, 1) if s > 0 else A(0, .3, 1)))
    bunch(S, "Lashes", L, m)
    if line: q = C * 0; E = U; T = unit(np.gradient(E, axis=0)); k = np.linspace(0, 1, len(E)); h = line * (.35 + .9 * k)[:, None]; P = np.concatenate([E + A(0, .012, -.045), E + A(0, .02, 0) + A(0, 0, 1) * h]); j = np.arange(len(E) - 1); F = np.stack([j, j + 1, len(E) + j + 1, len(E) + j], 1); bunch(S, "LidLine", [(P, F)], m)
def brows(S, path, w=(.42, .50, .30, .08), n=420, ln=.62, color=(34, 26, 24), seed=4, thick=.012, lift=.35):
    """눈썹. path = 왼 눈썹의 (x, z) 점들(안 → 밖), w = 그 자리의 폭."""
    g = np.random.default_rng(seed); b = surf(S); m, nt, bs = mat("Brow"); bs.inputs["Base Color"].default_value = (*lin(color), 1); bs.inputs["Roughness"].default_value = .7; bs.inputs["Specular IOR Level"].default_value = .12; Q = np.array(path, float); s = np.linspace(0, 1, len(Q)); W = np.interp(np.linspace(0, 1, 50), np.linspace(0, 1, len(w)), w); C = np.stack([np.poly1d(np.polyfit(s, Q[:, j], min(3, len(Q) - 1)))(np.linspace(0, 1, 50)) for j in (0, 1)], 1); T = unit(np.gradient(C, axis=0)); L = []
    for i in range(n):
        t = g.uniform(0, 1) ** .9
        if t < .14 and g.random() > .35 + t * 4: continue
        k = min(49, int(t * 49)); v = g.uniform(-1, 1); nr = A(-T[k][1], T[k][0]); p = C[k] + nr * v * W[k] / 2 + T[k] * g.normal(0, .10) * (t < .2); a = lift * 3.2 * max(0, .30 - t) + (-v) * .42 * min(1, t * 3) + g.normal(0, .07); d = unit(T[k] + nr * a); l = ln * g.uniform(.65, 1.1) * (.72 + .28 * math.sin(math.pi * min(1, t + .1))); pts = []
        for q in np.linspace(0, 1, 5):
            h, nn = hit(b, *(p + d * l * q)); 
            if h is None: break
            pts.append(h + nn * (.012 + .035 * math.sin(math.pi * q * .8)))
        if len(pts) == 5: L.append(ribbon(np.array(pts), thick * g.uniform(.7, 1.2), nn))
    bunch(S, "Brows", L, m)
