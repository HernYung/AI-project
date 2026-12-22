"""들판에 놓는 것: 추락 잔해(wreckage), 바위(rocks), 광물(ores). 1 = 1m, 원점 = 땅에 닿는 가운데(땅속으로 조금 더 내려간다).
사용: blender -b --python field_build.py -- 출력폴더 세트[,세트] [크기=4096] [물건,…(시험용)] [보기=q|n]
출력: 출력폴더/<세트>/<세트>.blend .fbx _color/_orm/_normal.png, 물건마다 v_<이름>.jpg
잔해는 배 재질(ship_kit)에 그을음을 얹고, 바위와 광물은 거리장(SDF)으로 조각한 고해상도에서 색·가림·법선을 굽는다.
광물의 약한 빛은 재질 EmitCrystal(청백색, 세기 1.5 안팎)로 따로 남는다."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear_kit import *
import gear_kit as gk
from ship_kit import bar
from mathutils import noise as mn, geometry as mg
sk.EMIT.update(EmitCrystal=((132, 200, 244), 1.5))
sk.PAL.update(char=((27, 25, 23), .9, .02, .25, .3), bare=((112, 110, 104), .42, .6, .5, .9), liner=((86, 82, 72), .8, 0, .3, 1), inner=((88, 93, 80), .6, .05, .9, 1))
rng = lambda s: np.random.default_rng(s)
def lin3(c): return np.array(sk.lin(c))
def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ====================================================== 바위·광물 조각(SDF) ======================================================
_r = rng(3); PERM = np.tile(_r.permutation(1024), 3).astype(np.int32); GR = _r.normal(size=(1024, 3)).astype(np.float32); GR /= np.linalg.norm(GR, axis=1)[:, None]; RV = _r.random((1024, 3)).astype(np.float32)
def hsh(i): return PERM[PERM[PERM[i[..., 0] & 1023] + (i[..., 1] & 1023)] + (i[..., 2] & 1023)]
def gn(p):
    """기울기 노이즈, 대략 -1~1."""
    i = np.floor(p).astype(np.int32); f = (p - i).astype(np.float32); u = f * f * f * (f * (f * 6 - 15) + 10); out = 0
    for k in range(8):
        o = np.array([k & 1, k >> 1 & 1, k >> 2 & 1]); w = np.prod(np.where(o, u, 1 - u), axis=1); out = out + w * np.einsum("ij,ij->i", GR[hsh(i + o)], f - o)
    return out * 1.6
def fbm(p, o=4, g=.5):
    a, s = 1.0, 0
    for k in range(o): s = s + a * gn(p * 2 ** k + 17.3 * k); a *= g
    return s
def facet(p):
    """깨진 면: 칸마다 다른 기울기의 평면. 대략 -.5~.5."""
    i = np.floor(p).astype(np.int32); best = np.full(len(p), 9e9, np.float32); val = np.zeros(len(p), np.float32)
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                c = i + np.array([x, y, z]); h = hsh(c); d = (p - c - RV[h]).astype(np.float32); q = np.einsum("ij,ij->i", d, d); w = q < best; best = np.where(w, q, best); val = np.where(w, np.einsum("ij,ij->i", d, GR[h]) + (RV[h][:, 0] - .5) * .5, val)
    return val
def stone(P, c, r, seed, n=16, lo=.72, tilt=0.0):
    """평면으로 깎인 덩어리. r = 반지름 셋."""
    R = rng(seed); k = np.arange(n) + .5; ph = np.arccos(1 - 2 * k / n); th = math.pi * (1 + 5 ** .5) * k; N = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1) + R.normal(size=(n, 3)) * .28; N /= np.linalg.norm(N, axis=1)[:, None]; M = np.array(Matrix.Rotation(R.random() * 6.28, 3, "Z") @ Matrix.Rotation(tilt, 3, "X"))
    q = ((P - np.array(c)) @ M / np.array(r)).astype(np.float32); d = np.full(len(P), -9e9, np.float32)
    for a, o in zip(N, R.uniform(lo, 1, n)): d = np.maximum(d, q @ a.astype(np.float32) - o)
    a = R.normal(size=(n * 3, 3)); a /= np.linalg.norm(a, axis=1)[:, None]                       # 모서리를 쳐낸 작은 면들
    for a, o in zip(a, R.uniform(.90, 1.08, n * 3)): d = np.maximum(d, q @ a.astype(np.float32) - o)
    return d * min(r)
def strata(P, gap, amp, seed, tilt=(.08, .05), groove=.5, blocks=0):
    """층마다 들고 나는 정도. blocks > 0이면 세로 금으로 나뉜 덩이마다 또 다르다."""
    R = rng(seed).uniform(-1, 1, (64, 64)); h = P[:, 2] + P[:, 0] * tilt[0] + P[:, 1] * tilt[1] + .16 * gap * gn(P * .55); h = h / gap + .32 * np.sin(h / gap * 2.1 + seed); k = np.floor(h).astype(int); f = h - k; s = sm(f, .86, 1.0); j = 0
    g = np.exp(-((f - .93) / .06) ** 2) * groove
    if blocks: u = P[:, 0] / blocks + .25 * gn(P * .7 + 5) + .37 * (k % 3); j = np.floor(u).astype(int); fu = u - j; g = np.maximum(g, np.exp(-((fu - .5) / .035) ** 2) * groove * .9); j = np.floor(u + .5).astype(int)
    return amp * (R[k % 64, j % 64] * (1 - s) + R[(k + 1) % 64, j % 64] * s + g)
def mesh_sdf(fn, lo, hi, N=170, detail=None, keep=.12):
    """fn(P) = 거친 거리, detail(P, d) = 겉 가까이에서만 셈하는 (거리, 광물 섞임). 물체와 정점 섞임을 돌려준다."""
    import openvdb
    lo, hi = np.array(lo, float), np.array(hi, float); h = (hi - lo).max() / N; n = np.ceil((hi - lo) / h).astype(int) + 1; ax = [np.arange(m) * h + l for m, l in zip(n, lo)]; P = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    d = np.concatenate([fn(P[i:i + 400000]) for i in range(0, len(P), 400000)]).astype(np.float32); ore = np.zeros(len(P), np.float32); band = np.nonzero(np.abs(d) < max((hi - lo).max() * .11, h * 4))[0]
    for i in range(0, len(band), 400000): b = band[i:i + 400000]; d[b], ore[b] = detail(P[b], d[b])
    d = d.reshape(n); ore = ore.reshape(n); d[0], d[-1], d[:, 0], d[:, -1], d[:, :, 0], d[:, :, -1] = (np.maximum(x, h * .5) for x in (d[0], d[-1], d[:, 0], d[:, -1], d[:, :, 0], d[:, :, -1]))
    g = openvdb.FloatGrid(9.0); g.copyFromArray(d); pts, tr, q = g.convertToPolygons(0.0, 0.0); me = bpy.data.meshes.new("hi"); F = [tuple(map(int, x[::-1])) for x in np.concatenate([tr.reshape(-1, 3), np.zeros((0, 3), int)])] + [tuple(map(int, x[::-1])) for x in q]; me.from_pydata((pts * h + lo).tolist(), [], F); me.validate()
    ix = tuple(np.clip(np.rint(pts).astype(int), 0, n - 1).T); at = me.attributes.new("ore", "FLOAT", "POINT"); at.data.foreach_set("value", ore[ix][:len(me.vertices)].astype(np.float32)); o = bpy.data.objects.new("hi", me); bpy.context.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me); isl = islands(bm); big = max(len(i) for i in isl); bmesh.ops.delete(bm, geom=[v for i in isl if len(i) < big * keep for v in i], context="VERTS"); 
    if bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); return o
def islands(bm):
    seen, out = set(), []
    for v in bm.verts:
        if v in seen: continue
        st, L = [v], []; seen.add(v)
        while st:
            a = st.pop(); L.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen: seen.add(b); st.append(b)
        out.append(L)
    return out
def rough(P, d, s, seed, fac=1.0, chip=1.0):
    """공통 겉살: 큰 결손, 깨진 면, 잔 요철. s = 물건 크기(m)."""
    p = P + seed * 7.7; w = p + .08 * s * np.stack([gn(p / s * 2.2), gn(p / s * 2.2 + 9), gn(p / s * 2.2 + 21)], 1); d = d + s * .013 * fac * facet(w / s * 4.0) * 2 + s * .0035 * chip * facet(w / s * 13) * 2; d = d + s * .0075 * fbm(p / s * 7, 5, .5); c = np.abs(gn(w / s * 1.7 + 40)); return d + s * .016 * np.exp(-(c / .016) ** 2)
def join(L, name):
    sk.pick(L); 
    if len(L) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name; return o
def lowpoly(hi, tris):
    lo = hi.copy(); lo.data = hi.data.copy(); bpy.context.collection.objects.link(lo); sk.pick(lo); m = lo.modifiers.new("d", "DECIMATE"); m.ratio = min(1, tris / (len(lo.data.polygons) * 2)); m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d"); return lo
HI = {}
def done(name, hi, lo, x):
    """고해상도와 저면을 짝지어 x만큼 옆으로 옮긴다."""
    H, L = join(hi, "HI_" + name), join(lo, name); [o.data.transform(Matrix.Translation((x, 0, 0))) for o in (H, L)]; H.data.materials.clear(); H.data.materials.append(bpy.data.materials.get("sculpt") or bpy.data.materials.new("sculpt")); HI[name] = H; L["pivot"] = (x, 0, 0); return L
def one(name, x, fn, lo, hi, s, seed, tris=2900, N=190, strat=None, fac=1.0, chip=1.0):
    def det(P, d):
        if strat: d = d + strata(P, **strat)
        return rough(P, d, s, seed, fac, chip), 0
    h = mesh_sdf(fn, lo, hi, N, det); return done(name, [h], [lowpoly(h, tris)], x)
U = lambda *a: np.minimum.reduce(a)
def su(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)

def Rock_LargeA(x): return one("Rock_LargeA", x, lambda P: U(stone(P, (-.3, .1, 1.1), (1.9, 1.5, 1.75), 5, 15), stone(P, (1.35, -.35, .55), (1.25, 1.1, 1.05), 12, 14), stone(P, (-1.55, -.8, .3), (.8, .75, .62), 9, 13)), (-2.7, -2, -.55), (2.8, 2, 3.1), 4.2, 1, strat=dict(gap=.62, amp=.07, seed=4, tilt=(.35, .2), groove=.4))
def Rock_LargeB(x):
    def f(P): q = P.copy(); q[:, 0] -= .26 * P[:, 2]; return U(np.maximum(stone(q, (0, 0, 2.0), (1.25, 1.05, 3.6), 21, 18, .7), P[:, 2] - 4.05 + .45 * q[:, 0]), stone(q, (.95, -.3, .8), (.8, .85, 1.75), 28, 15), stone(P, (-1.1, .35, .25), (.85, .8, .75), 31, 14))
    return one("Rock_LargeB", x, f, (-2.1, -1.5, -.6), (3, 1.5, 5.4), 4.2, 2, strat=dict(gap=.8, amp=.07, seed=9, tilt=(-.45, .1), groove=.6), N=210)
def Rock_LargeC(x):
    def f(P):                                                                             # 바람에 밑이 깎인 층진 바위
        q = P.copy(); z = P[:, 2]; k = 1 - .36 * np.exp(-((z - .75) / .42) ** 2); q[:, :2] /= k[:, None]; return U(stone(q, (0, 0, 1.2), (2.3, 1.6, 1.75), 41, 16, .76), stone(P, (1.7, -.7, .1), (.9, .7, .5), 44, 13))
    return one("Rock_LargeC", x, f, (-2.7, -2, -.5), (2.8, 2, 3), 4, 3, strat=dict(gap=.42, amp=.17, seed=15, tilt=(.05, .08), groove=.7), fac=.7)
def Rock_MidA(x): return one("Rock_MidA", x, lambda P: stone(P, (0, 0, .55), (1.05, .85, .95), 51, 13, .7), (-1.2, -1.1, -.3), (1.2, 1.1, 1.6), 2, 4, 1800, 150)
def Rock_MidB(x): return one("Rock_MidB", x, lambda P: stone(P, (0, 0, .42), (1.35, .95, .42), 57, 14, .74, .38), (-1.5, -1.3, -.35), (1.5, 1.3, 1.25), 2.2, 5, 1800, 160, dict(gap=.17, amp=.05, seed=3, tilt=(.1, -.38), groove=.7), .7)
def Rock_MidC(x):
    def f(P): a = stone(P, (0, 0, .7), (1.05, .95, 1.15), 63, 15, .74); g = P[:, 0] * .95 + P[:, 2] * .22 - .1 + .07 * gn(P * 1.5); return np.maximum(a, .07 + .07 * np.clip(P[:, 2], 0, 2) - np.abs(g))
    return one("Rock_MidC", x, f, (-1.2, -1.15, -.35), (1.3, 1.15, 1.95), 2.1, 6, 2200, 160)
def Rock_MidD(x): return one("Rock_MidD", x, lambda P: U(stone(P, (-.45, .1, .4), (.72, .62, .66), 71, 13), stone(P, (.5, .3, .28), (.55, .5, .48), 77, 13), stone(P, (.22, -.55, .16), (.42, .36, .3), 78, 12), stone(P, (-.15, .0, .95), (.45, .4, .3), 82, 13, .72, .3)), (-1.3, -1.1, -.3), (1.25, 1, 1.4), 1.7, 7, 2400, 170)
def pebbles(name, x, seed, n, area, r0, r1, tris):
    R = rng(seed); H, L, used = [], [], []; rs = np.sort(R.uniform(0, 1, n) ** 2.2)[::-1] * (r1 - r0) + r0
    for k, r in enumerate(rs):
        for _ in range(200):
            c = R.normal(size=2).clip(-1.8, 1.8) * np.array(area) * (.35 + .65 * k / n) * (1 + _ / 120)
            if all(np.hypot(*(c - u[0])) > (r + u[1]) * .9 for u in used): break
        used.append((c, r)); rr = r * R.uniform(.7, 1.05, 3); rr[2] *= .75; s = r * 2; o = np.array([*c, rr[2] * .5]); h = mesh_sdf(lambda P: stone(P, o, rr, seed * 50 + k, 12, .72, R.uniform(-.3, .3) * 0 + .2), o - r * 1.15, o + r * 1.15, 60 if k < 6 else 40, lambda P, d: (rough(P, d, s, k + seed, .9, .8), 0)); H.append(h); L.append(lowpoly(h, max(60, int(tris * (r / r1) ** .8))))
    o = done(name, H, L, x); o["shrink"] = .25; return o
def Rock_GravelA(x): return pebbles("Rock_GravelA", x, 5, 17, (2.3, 1.9), .24, 1.2, 300)
def Rock_GravelB(x): return pebbles("Rock_GravelB", x, 8, 26, (3.2, 1.1), .15, .62, 200)
def Rock_CliffA(x):
    def f(P): q = P.copy(); q[:, 1] -= .22 * P[:, 2]; return U(stone(q, (-1.3, .3, 1.9), (3.1, 1.75, 2.9), 91, 18, .78), stone(q, (2.2, .2, 1.3), (2.2, 1.7, 2.1), 96, 17, .78), stone(P, (.6, -1.5, .1), (1.2, .7, .6), 99, 13))
    return one("Rock_CliffA", x, f, (-4.6, -2.4, -.8), (4.6, 2.9, 5.1), 5.5, 8, 3000, 230, dict(gap=.62, amp=.24, seed=22, tilt=(.10, .04), groove=.6, blocks=1.5), .7)
def Rock_CliffB(x):
    def f(P): z = np.clip(P[:, 2], 0, 9); q = P.copy(); q[:, 1] -= .12 * z + .4 * sm(z, 2.2, 2.7) + .3 * sm(z, 4.6, 5.0); return U(stone(q, (0, .2, 2.9), (2.5, 1.9, 4.2), 105, 18, .76), stone(P, (-1.9, -.5, .7), (1.2, 1.1, 1.5), 108, 14), stone(P, (1.7, -1.1, .2), (1, .8, .7), 111, 13))
    return one("Rock_CliffB", x, f, (-3.4, -2.7, -.8), (3.4, 4, 7.4), 5.5, 9, 3000, 230, dict(gap=.75, amp=.24, seed=31, tilt=(-.12, .06), groove=.6, blocks=1.3), .7)
def Rock_Arch(x):
    def f(P):
        a = np.arctan2(np.clip(P[:, 2] + .3, 0, 99) / 4.1, (P[:, 0] + .10 * P[:, 2]) / 3.5); cx, cz = np.cos(a) * 3.5 - .10 * np.sin(a) * 4.1, np.sin(a) * 4.1 - .3; t = np.sin(a); r = 1.35 - .5 * t + .30 * np.cos(a) + .25 * gn(np.stack([a * 2.2, a * 0 + 3, a * 0], 1)); dz = np.where(P[:, 2] < -.3, 0, P[:, 2] - cz)
        q = np.stack([P[:, 0] - cx, (P[:, 1] - .35 * np.sin(a * 2)) * (1.0 + .1 * t), dz], 1); d = np.abs(q); body = np.maximum(np.sqrt((q ** 2).sum(1)) - r, (d[:, 0] * .72 + d[:, 1] * .72 + d[:, 2] * .55) - r * 1.12); return U(body, stone(P, (3.6, -.7, .2), (1.7, 1.4, 1.0), 121, 14), stone(P, (-3.4, .5, .2), (1.6, 1.5, 1.2), 124, 14))
    return one("Rock_Arch", x, f, (-5.6, -2.4, -.8), (5.7, 2.4, 5.6), 5, 10, 3000, 250, dict(gap=.55, amp=.17, seed=37, tilt=(.12, .05), groove=.6), .8)
ROCKS = [Rock_LargeA, Rock_LargeB, Rock_LargeC, Rock_MidA, Rock_MidB, Rock_MidC, Rock_MidD, Rock_GravelA, Rock_GravelB, Rock_CliffA, Rock_CliffB, Rock_Arch]

def sculpt_shader(size, ore=None):
    """바위 색: 회갈색 바탕, 층 색 띠, 쇳물 든 적갈색, 밝은 모서리, 위에 앉은 흙먼지. ore = 광물 종류별 색은 정점 색 'tint'와 'pr'(거칠기, 금속성)이 준다."""
    m = bpy.data.materials["sculpt"]; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); K = nt.links.new
    def n(t, **k):
        x = nt.nodes.new(t); [setattr(x, a, b) for a, b in k.items()]; return x
    lk = lambda v, s: K(v, s) if hasattr(v, "node") else setattr(s, "default_value", v)
    def f(op, a, b=0.0): x = n("ShaderNodeMath", operation=op); lk(a, x.inputs[0]); lk(b, x.inputs[1]); return x.outputs[0]
    def ramp(v, a, b): x = n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); lk(v, x.inputs[0]); x.inputs[1].default_value = min(a, b); x.inputs[2].default_value = max(a, b); x.inputs[3].default_value = float(a > b); x.inputs[4].default_value = float(a < b); return x.outputs[0]
    def mix(t, a, b): x = n("ShaderNodeMix", data_type="RGBA"); lk(t, x.inputs[0]); lk(a if hasattr(a, "node") else (*a, 1), x.inputs[6]); lk(b if hasattr(b, "node") else (*b, 1), x.inputs[7]); return x.outputs[2]
    geo = n("ShaderNodeNewGeometry"); P = geo.outputs["Position"]
    def ns(sc, det=6, st=None, dist=0.0):
        v = P
        if st: mp = n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = st; K(P, mp.inputs[0]); v = mp.outputs[0]
        x = n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = sc; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = .65; x.inputs["Distortion"].default_value = dist; K(v, x.inputs["Vector"]); return x.outputs[0]
    big, mid, fine, grain = ns(.55, 4), ns(2.6, 8), ns(15, 8), ns(90, 5); band = ns(1, 5, (.35, .3, 4.2), .5); band2 = ns(1, 4, (.8, .8, 13), .4)
    ao = n("ShaderNodeAmbientOcclusion", samples=16); ao.inputs["Distance"].default_value = .5; A = ao.outputs["AO"]; ao2 = n("ShaderNodeAmbientOcclusion", samples=12); ao2.inputs["Distance"].default_value = .06; A2 = ao2.outputs["AO"]
    bev = n("ShaderNodeBevel", samples=8); bev.inputs["Radius"].default_value = .03; dt = n("ShaderNodeVectorMath", operation="DOT_PRODUCT"); K(bev.outputs[0], dt.inputs[0]); K(geo.outputs["Normal"], dt.inputs[1]); edge = f("MULTIPLY", ramp(dt.outputs["Value"], .995, .93), ramp(A2, .72, .9)); sp = n("ShaderNodeSeparateXYZ"); K(geo.outputs["Normal"], sp.inputs[0]); up = sp.outputs[2]
    col = mix(ramp(mid, .3, .72), lin3((84, 71, 62)), lin3((122, 102, 85))); col = mix(f("MULTIPLY", ramp(band, .46, .62), .65), col, lin3((132, 90, 66))); col = mix(f("MULTIPLY", ramp(band2, .56, .7), .5), col, lin3((72, 60, 55))); col = mix(f("MULTIPLY", ramp(big, .5, .66), .4), col, lin3((104, 97, 90)))
    vein = f("ABSOLUTE", f("SUBTRACT", ns(1.3, 7, (1, 1, 3.2), .7), .5)); col = mix(f("MULTIPLY", f("MULTIPLY", ramp(vein, .012, .0), ramp(big, .4, .6)), .7), col, lin3((176, 122, 82)))
    col = mix(f("MULTIPLY", ramp(fine, .5, .72), .45), col, lin3((62, 53, 48))); col = mix(f("MULTIPLY", ramp(grain, .56, .72), .35), col, lin3((158, 138, 118))); col = mix(f("MULTIPLY", f("MULTIPLY", edge, ramp(fine, .3, .55)), .6), col, lin3((168, 144, 120)))
    col = mix(f("MULTIPLY", ramp(A2, .8, .35), .6), col, lin3((44, 35, 30))); dust = f("MULTIPLY", f("MULTIPLY", ramp(up, .45, .92), ramp(f("ADD", mid, f("MULTIPLY", fine, .5)), .55, .85)), .8); rg = f("ADD", .86, f("MULTIPLY", f("SUBTRACT", fine, .5), .3)); mt_ = 0.0
    if ore:
        at = n("ShaderNodeAttribute", attribute_name="ore"); w = ramp(f("ADD", at.outputs["Fac"], f("MULTIPLY", f("SUBTRACT", fine, .5), .5)), .42, .58); dust = f("MULTIPLY", dust, f("SUBTRACT", 1.0, f("MULTIPLY", w, .75)))
    col = mix(dust, col, lin3((150, 122, 88)))
    if ore:
        t1, t2, t3, pr = (n("ShaderNodeAttribute", attribute_name=k) for k in ("tint", "tint2", "tint3", "pr")); c = mix(ramp(mid, .35, .65), t1.outputs["Color"], t2.outputs["Color"]); c = mix(f("MULTIPLY", ramp(fine, .5, .64), .8), c, t3.outputs["Color"]); c = mix(f("MULTIPLY", ramp(A2, .85, .4), .55), c, t2.outputs["Color"]); hv = n("ShaderNodeVectorMath", operation="SCALE"); K(c, hv.inputs[0]); K(f("ADD", .72, f("MULTIPLY", grain, .56)), hv.inputs["Scale"]); hl = mix(f("MULTIPLY", edge, .55), hv.outputs[0], (.9, .9, .9)) ; col = mix(w, col, hl)
        ps = n("ShaderNodeSeparateColor"); K(pr.outputs["Color"], ps.inputs[0]); L = lambda a, b: f("ADD", f("MULTIPLY", a, f("SUBTRACT", 1.0, w)), f("MULTIPLY", b, w)); pat = ramp(fine, .64, .5); mt_ = f("MULTIPLY", f("MULTIPLY", ps.outputs[1], w), pat); rg = L(rg, f("ADD", ps.outputs[0], f("MULTIPLY", ramp(fine, .5, .64), f("MULTIPLY", ps.outputs[2], 1.0))))
    orm = n("ShaderNodeCombineColor"); K(f("MULTIPLY", f("ADD", f("MULTIPLY", A, .85), .15), f("ADD", f("MULTIPLY", A2, .5), .5)), orm.inputs[0]); K(f("MINIMUM", f("MAXIMUM", rg, .12), .97), orm.inputs[1]); lk(mt_, orm.inputs[2])
    h = f("ADD", f("MULTIPLY", fine, .7), f("MULTIPLY", grain, .3)); bp = n("ShaderNodeBump"); bp.inputs["Distance"].default_value = .02; bp.inputs["Strength"].default_value = .55; K(h, bp.inputs["Height"])
    if ore: lk(f("SUBTRACT", .55, f("MULTIPLY", w, .4)), bp.inputs["Strength"])
    bs = n("ShaderNodeBsdfPrincipled"); K(bp.outputs[0], bs.inputs["Normal"]); em = n("ShaderNodeEmission"); out = n("ShaderNodeOutputMaterial")
    def use(k):
        if k == "normal": K(bs.outputs[0], out.inputs[0])
        else: K(col if k == "color" else orm.outputs[0], em.inputs[0]); K(em.outputs[0], out.inputs[0])
    return use
def sculpt_bake(main, name, out, size):
    """고해상도 조각(HI) → 저면. 물건 크기의 0.45제곱에 맞춰 텍스처를 나눠 작은 것이 흐려지지 않게 한다."""
    S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = 24; S.render.bake.margin = 8
    glow = []
    for o in main:                                                                         # 빛나는 결정은 굽지 않는다
        if any(m and m.name in sk.EMIT for m in o.data.materials):
            sk.pick(o); bad = [bool(o.data.materials[p.material_index]) and o.data.materials[p.material_index].name in sk.EMIT for p in o.data.polygons]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
            r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); glow.append((o, r))
    g = bpy.data.materials.new(name); g.use_nodes = True; nt = g.node_tree; b = nt.nodes["Principled BSDF"]; tx = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = tx
    for o in main:
        o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        for u in list(o.data.uv_layers): o.data.uv_layers.remove(u)
        o.data.uv_layers.new(name="UVMap")
    for o in main: sk.pick(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=.002); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
    for o in main:
        uv = np.zeros(len(o.data.loops) * 2); L = o.data.uv_layers[0].data; L.foreach_get("uv", uv); uv = uv.reshape(-1, 2); o.data.calc_loop_triangles(); t = np.array([x.loops for x in o.data.loop_triangles]); a = uv[t]; e, f_ = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]; ua = np.abs(e[:, 0] * f_[:, 1] - e[:, 1] * f_[:, 0]).sum() / 2; wa = sum(p.area for p in o.data.polygons); L.foreach_set("uv", (uv * math.sqrt(wa / ua) * (wa ** .5) ** (-.55 if "shrink" not in o else -.75)).ravel())
    sk.pick(main); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, margin=.0016); bpy.ops.object.mode_set(mode="OBJECT")
    use = sculpt_shader(size, name == "ores"); IM = {}
    for o in bpy.data.objects: o.hide_render = True
    for kind in ("color", "orm", "normal"):
        im = IM[kind] = bpy.data.images.new(f"{name}_{kind}", size, size); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"; use(kind); tx.image = im
        for k, o in enumerate(main):
            h = HI[o.name]; h.hide_render = o.hide_render = False; bpy.ops.object.select_all(action="DESELECT"); h.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = o; R = max(o.dimensions); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_selected_to_active=True, cage_extrusion=R * .025, max_ray_distance=R * .08, use_clear=k == 0); h.hide_render = o.hide_render = True
        im.filepath_raw = f"{out}/{name}_{kind}.png"; im.file_format = "PNG"; im.save()
    def tex(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = IM[k]; return x
    nt.links.new(tex("color").outputs[0], b.inputs["Base Color"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm").outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    for o, r in glow: sk.pick([o, r]); bpy.ops.object.join()
    for h in HI.values(): bpy.data.objects.remove(h)
    for o in main:                                                                         # 크게 조각한 것을 제 크기로
        if "shrink" in o: p = T3(*o["pivot"]); o.data.transform(p @ Matrix.Scale(o["shrink"], 4) @ p.inverted())
    for o in main: o.hide_render = False
    for m in bpy.data.materials:
        if m.name in sk.EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Roughness"].default_value = .25; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = .8

# ====================================================== 광물 ======================================================
# 종류: (색1, 색2, 색3(얼룩·녹), 거칠기, 금속성, 얼룩 자리의 거칠기 더하기)
KIND = dict(iron=((132, 126, 122), (78, 70, 68), (138, 66, 44), .54, .7, .35), copper=((196, 122, 84), (128, 70, 48), (78, 140, 116), .36, .9, .45), crystal=((158, 206, 230), (70, 128, 176), (216, 238, 248), .14, 0, .12), ice=((190, 212, 218), (92, 138, 154), (232, 238, 240), .16, 0, .45))
def paint_kind(o, kind, full=False, axis=None):
    """axis = (뿌리, 방향, 길이): 결정은 뿌리가 짙고 끝이 옅다."""
    k = KIND[kind]; n = len(o.data.vertices)
    for nm, c in zip(("tint", "tint2", "tint3"), k): a = o.data.attributes.new(nm, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.tile([*lin3(c), 1.0], n).astype(np.float32))
    if axis:
        t = np.array([sm(((v.co - Vector(axis[0])).dot(Vector(axis[1]).normalized())) / axis[2], .05, .95) for v in o.data.vertices])[:, None]
        for nm, c0, c1 in (("tint", (52, 104, 156), (186, 224, 240)), ("tint2", (34, 76, 124), (128, 184, 214)), ("tint3", (88, 146, 190), (232, 244, 250))): o.data.attributes[nm].data.foreach_set("color", np.concatenate([lin3(c0) * (1 - t) + lin3(c1) * t, t * 0 + 1], 1).astype(np.float32).ravel())
    a = o.data.attributes.new("pr", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.tile([*k[3:6], 1.0], n).astype(np.float32))
    if full: a = o.data.attributes.new("ore", "FLOAT", "POINT"); a.data.foreach_set("value", np.ones(n, np.float32))
    return o
def shard(c, d, r, h, seed, n=6, glow=False):
    """뾰족한 육각 결정 (고해상도, 저면). 빛나는 것은 저면만."""
    R = rng(seed); bm = bmesh.new(); rr = r * R.uniform(.82, 1.12, n); an = np.arange(n) * 2 * math.pi / n + R.uniform(-.14, .14, n); rings = []; tip = Vector((*(R.normal(size=2) * r * .16), h))
    for z, k in ((0, .82), (h * .12, .96), (h * R.uniform(.68, .8), 1.0)): rings.append([bm.verts.new((math.cos(a) * q * k, math.sin(a) * q * k, z + (0 if z < h * .5 else R.uniform(-.09, .09) * h))) for a, q in zip(an, rr)])
    t = bm.verts.new(tip)
    for a, b in zip(rings, rings[1:]): [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]
    [bm.faces.new((rings[-1][i], rings[-1][(i + 1) % n], t)) for i in range(n)]; bm.faces.new(rings[0][::-1]); me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); me.transform(Matrix.Translation(c) @ Vector(d).to_track_quat("Z", "Y").to_matrix().to_4x4()); lo = bpy.data.objects.new("s", me); bpy.context.collection.objects.link(lo)
    if glow: me.materials.append(bpy.data.materials.get("EmitCrystal") or bpy.data.materials.new("EmitCrystal")); return None, lo
    me.materials.append(bpy.data.materials.get("sculpt") or bpy.data.materials.new("sculpt")); hi = lo.copy(); hi.data = me.copy(); bpy.context.collection.objects.link(hi); sk.pick(hi); m = hi.modifiers.new("b", "BEVEL"); m.width = r * .07; m.segments = 2; m.limit_method = "ANGLE"; bpy.ops.object.modifier_apply(modifier="b"); hi.data.polygons.foreach_set("use_smooth", [False] * len(hi.data.polygons)); return hi, lo
def ore_rock(name, x, kind, rock, vein, lo, hi, s, seed, tris=2900, N=190, shards=(), smooth=.0, orough=.25):
    """바위 rock과 광맥 vein(둘 다 거리 함수)을 합친다. vein 쪽은 겉살을 덜 거칠게."""
    def det(P, d):
        a = rough(P, rock(P), s, seed); b = vein(P) if vein else np.full(len(P), 9., np.float32); b = b + (rough(P, b * 0, s, seed + 3) * orough); m = sm(a - b, -.010 * s, .010 * s); return (su(a, b, smooth) if smooth else np.minimum(a, b)), m
    h = mesh_sdf(lambda P: np.minimum(rock(P), vein(P)) if vein else rock(P), lo, hi, N, det); n = sum(1 for q in shards if not q[-1]); H, L = [paint_kind(h, kind)], [lowpoly(h, tris - 34 * len(shards))]; L[0].data.materials.append(bpy.data.materials.get("sculpt") or bpy.data.materials.new("sculpt"))
    for k, (c, d, r, l, glow) in enumerate(shards):
        a, b = shard(c, d, r, l, seed * 100 + k, glow=glow); L.append(b)
        if a: H.append(paint_kind(a, kind, True, (c, d, l)))
    o = done(name, H, L, x)
    if shards: sk.pick(o); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32)) if False else None
    return o
def blobs(P, pts, k=.05):
    d = np.full(len(P), 9., np.float32)
    for x, y, z, r in pts: d = su(d, np.linalg.norm(P - np.array([x, y, z], np.float32), axis=1) - r, k)
    return d
def blocks(P, pts, seed):
    """각진 광석 덩이들."""
    d = np.full(len(P), 9., np.float32)
    for k, (x, y, z, r) in enumerate(pts): d = np.minimum(d, stone(P, (x, y, z), (r, r * .8, r * .9), seed + k, 9, .66))
    return d
def vein_pts(seed, path, n, r0, r1, spread):
    """꺾은선을 따라 흩뿌린 방울."""
    R = rng(seed); path = np.array(path, float); t = R.uniform(0, len(path) - 1.001, n); i = t.astype(int); p = path[i] + (path[i + 1] - path[i]) * (t - i)[:, None] + R.normal(size=(n, 3)) * spread; return np.concatenate([p, R.uniform(r0, r1, (n, 1))], 1)
def fan(seed, c, d, n, r, h, spread, glow=0):
    """한 뿌리에서 부챗살로 뻗은 결정 무리. 뒤쪽 glow개는 작고 빛난다."""
    R = rng(seed); out = []; d = Vector(d).normalized()
    for k in range(n + glow):
        g = k >= n; q = 1 if k == 0 else R.uniform(.35, .8); j = Vector(R.normal(size=3)); j -= j.project(d); j = j.normalized() * R.uniform(.35, 1) * (0 if k == 0 else 1); q = R.uniform(.2, .34) if g else q; out.append((Vector(c) + j * spread * (1.15 if g else .7), d + j * (.75 if g else .55), r * (q ** .8), h * q, g))
    return out
def seam(P, r, n, c, bands, lift, k):
    """층으로 박힌 광석 띠. 바위 겉보다 lift만큼 솟고 모난 덩이로 쪼개진다. bands = (층 자리, 반두께)."""
    n = np.array(n) / np.linalg.norm(n); q = P @ n - c + .05 * k * gn(P * 1.6 / k + 4); d = np.min([np.abs(q - a * k) - b * k * (1 + .45 * gn(P * 2.6 / k + 9 * a)) for a, b in bands], 0); return np.maximum(d, r - lift * k * (1 + .9 * np.clip(facet(P * 3.2 / k), -.6, .6)))
def Ore_IronVein(x):
    rock = lambda P: U(stone(P, (0, 0, .6), (1.0, .8, 1.0), 201, 14, .72), stone(P, (.8, -.3, .2), (.6, .5, .45), 204, 13))
    return ore_rock("Ore_IronVein", x, "iron", rock, lambda P: seam(P, rock(P), (.42, -.12, .9), .60, ((0, .13), (.34, .045), (-.36, .035)), .055, 1), (-1.3, -1.15, -.3), (1.6, 1.1, 1.85), 2, 21, orough=.5)
def Ore_CopperVein(x):
    rock = lambda P: U(stone(P, (0, .1, .7), (.8, .75, 1.15), 211, 15, .72), stone(P, (-.75, -.1, .2), (.55, .55, .5), 214, 13))
    def vein(P):                                                                          # 바위를 가르는 비스듬한 판 두 장에 가지친 자연동
        r = rock(P); w = .10 * gn(P * 2.3 + 3); a = np.abs(P[:, 0] * .8 + P[:, 2] * .45 - .42 + w) - .055 - .05 * gn(P * 5); b = np.abs(P[:, 0] * -.55 + P[:, 2] * .8 - .62 + w) - .035 - .04 * gn(P * 6 + 8); return np.maximum(np.minimum(a, b), r - .055 - .06 * gn(P * 7 + 31))
    return ore_rock("Ore_CopperVein", x, "copper", rock, vein, (-1.4, -1, -.35), (1.1, 1.1, 1.95), 1.9, 22, orough=.5)
def Ore_CrystalVein(x):
    rock = lambda P: U(stone(P, (0, .1, .28), (1.0, .8, .55), 221, 14, .72), stone(P, (-.65, .3, .5), (.5, .45, .6), 224, 13)); S_ = fan(3, (.12, -.05, .45), (.10, -.18, 1), 9, .155, 1.25, .26, 5) + fan(4, (-.38, -.42, .3), (-.55, -.7, .8), 5, .10, .62, .16, 3) + fan(6, (.68, -.1, .3), (.8, -.35, .7), 5, .095, .55, .15, 2)
    return ore_rock("Ore_CrystalVein", x, "crystal", rock, None, (-1.35, -1, -.3), (1.25, 1.1, 1.25), 1.9, 23, 2900, 170, S_)
def Ore_IceVein(x):
    rock = lambda P: U(stone(P, (-.35, .25, .5), (.8, .7, .85), 231, 14, .72), stone(P, (.7, .2, .2), (.65, .6, .42), 234, 13)); ice = lambda P: U(stone(P, (.25, -.2, .62), (.38, .34, .95), 241, 11, .72, .22), stone(P, (-.25, -.5, .35), (.42, .32, .55), 243, 11, .72, -.3), stone(P, (.72, -.35, .3), (.36, .3, .45), 246, 10, .72, .3), stone(P, (.1, -.6, .08), (.8, .42, .2), 248, 12, .74))
    return ore_rock("Ore_IceVein", x, "ice", rock, ice, (-1.35, -1.2, -.3), (1.5, 1.1, 1.75), 1.9, 24, orough=.32)
def chunk(name, x, kind, rock, vein, seed, shards=(), **k):
    """손에 드는 덩어리. 6배로 조각해 굽고(무늬 크기를 맞추려고) 나중에 줄인다."""
    o = ore_rock(name, x, kind, rock, vein, (-1.2, -1.2, -.05), (1.2, 1.2, 1.8), 1.7, seed, 900, 110, shards, **k); o["shrink"] = 1 / 6; return o
def Ore_IronChunk(x): rock = lambda P: stone(P, (0, .02, .5), (.85, .68, .62), 301, 13, .72); return chunk("Ore_IronChunk", x, "iron", rock, lambda P: seam(P, rock(P), (.5, -.2, .85), .46, ((.06, .22), (.50, .07), (-.42, .05)), .065, .9), 31, orough=.7)
def Ore_CopperChunk(x):
    rock = lambda P: stone(P, (0, 0, .5), (.82, .66, .60), 305, 13, .72)
    def vein(P): w = .12 * gn(P * 2 + 3); a = np.abs(P[:, 0] * .8 + P[:, 2] * .5 - .28 + w) - .10 - .08 * gn(P * 4); b = np.abs(P[:, 0] * -.6 + P[:, 2] * .7 + P[:, 1] * .4 - .42 + w) - .075 - .07 * gn(P * 5 + 8); return np.maximum(np.minimum(a, b), rock(P) - .09 - .10 * gn(P * 5 + 31))
    return chunk("Ore_CopperChunk", x, "copper", rock, vein, 32, orough=.5)
def Ore_CrystalChunk(x): return chunk("Ore_CrystalChunk", x, "crystal", lambda P: stone(P, (0, .06, .21), (.68, .55, .3), 309, 13, .72), None, 33, fan(8, (0, 0, .3), (.15, -.1, 1), 6, .18, 1.25, .30, 2) + fan(9, (.3, -.12, .24), (1, -.3, .5), 3, .13, .72, .18))
def Ore_IceChunk(x): return chunk("Ore_IceChunk", x, "ice", lambda P: stone(P, (.38, .28, .2), (.42, .36, .27), 313, 12, .72), lambda P: U(stone(P, (0, 0, .5), (.72, .50, .56), 315, 11, .68), stone(P, (-.45, -.2, .3), (.42, .38, .4), 317, 10, .68)), 34, orough=.4)
ORES = [Ore_IronVein, Ore_CopperVein, Ore_CrystalVein, Ore_IceVein, Ore_IronChunk, Ore_CopperChunk, Ore_CrystalChunk, Ore_IceChunk]

# ====================================================== 추락 잔해 ======================================================
# 조각은 펼친 좌표(u 길이, v 둘레, n 바깥)에서 만들고 warp()로 휘고 구긴다. 뼈대와 외피가 같이 휘므로 떨어지거나 뚫지 않는다.
def soot_shader(m, org=sk.paint_shader):
    """배 도장에 그을음(정점 값 soot × 노이즈)을 얹는다."""
    use, tx = org(m); nt = m.node_tree; N = nt.nodes; K = nt.links.new; em = next(n for n in N if n.type == "EMISSION"); at = N.new("ShaderNodeAttribute"); at.attribute_name = "soot"; ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 3.4; ns.inputs["Detail"].default_value = 8; ns.inputs["Roughness"].default_value = .7; geo = N.new("ShaderNodeNewGeometry"); K(geo.outputs["Position"], ns.inputs["Vector"])
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; K(ns.outputs[0], a.inputs[0]); a.inputs[1].default_value = 1.5; a.inputs[2].default_value = -.75; b = N.new("ShaderNodeMath"); b.operation = "ADD"; K(at.outputs["Fac"], b.inputs[0]); K(a.outputs[0], b.inputs[1]); r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; K(b.outputs[0], r.inputs[0]); r.inputs[1].default_value = .22; r.inputs[2].default_value = .85; r.inputs[4].default_value = .9
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; K(r.outputs[0], mx.inputs[0])
    def u2(kind):
        use(kind)
        if kind == "normal": return
        K(em.inputs[0].links[0].from_socket, mx.inputs[6]); mx.inputs[7].default_value = (.016, .0145, .013, 1) if kind == "color" else (.85, .93, .02, 1); K(mx.outputs[2], em.inputs[0])
    return u2, tx
def jag(C, seed=0, amp=.16, step=.13):
    """꼭짓점 (u, v, 찢김?) 목록 → (윤곽, 찢긴 점들). 찢긴 변은 크고 작은 톱니."""
    R = rng(seed); out, torn = [], []
    for k, (x, y, t) in enumerate(C):
        p, q = np.array([x, y], float), np.array(C[(k + 1) % len(C)][:2], float); out.append(tuple(p)); L = np.linalg.norm(q - p); d = (q - p) / L; nn = np.array([d[1], -d[0]])
        if not t: continue
        g = np.cumsum(R.choice([.35, .8, 1.5, 2.6], int(L / step) * 3 + 4, p=[.35, .3, .22, .13]) * step * R.uniform(.7, 1.3, int(L / step) * 3 + 4)) / L; g = g[g < 1 - step * .3 / L]; lo = np.interp(g, np.linspace(0, 1, 6), [0, *R.uniform(-1, 1, 4), 0])
        for a, b in zip(g, lo): w = min(1, 5 * min(a, 1 - a)); c = p + d * L * a + nn * amp * w * (b + R.choice([.10, .35, .95], p=[.5, .33, .17]) * R.choice([-1, 1])); out.append(tuple(c)); torn.append(tuple(c))      # 대개는 조금씩, 가끔 깊은 혀와 틈
    return out, torn
def inside(P, ring_):
    P = np.atleast_2d(P); r = np.zeros(len(P), bool); q = np.array(ring_)
    for a, b in zip(q, np.roll(q, -1, 0)): c = (a[1] > P[:, 1]) != (b[1] > P[:, 1]); r ^= c & (P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return r
def disc(u, v, r, n=12): return [(u + r * math.cos(2 * math.pi * k / n), v + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
def rect(u0, u1, v0, v1, c=.05): return [(u0 + c, v0), (u1 - c, v0), (u1, v0 + c), (u1, v1 - c), (u1 - c, v1), (u0 + c, v1), (u0, v1 - c), (u0, v0 + c)]
RIB = lambda u: Matrix(((0, 0, 1, u), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))                  # 판을 u = 일정한 면에 세운다: (a, b) → (v, n)
def mesh_obj(bm, name, mats): me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); [me.materials.append(bpy.data.materials.get(x) or bpy.data.materials.new(x)) for x in mats]; sk.OBJ.append(o); return o
def split(r, step):
    """긴 변을 나눈다(휘었을 때 가장자리도 같이 휘게)."""
    r = np.array(r, float); out = []
    for p, q in zip(r, np.roll(r, -1, 0)): n = max(1, math.ceil(np.linalg.norm(q - p) / step)); out += [p + (q - p) * k / n for k in range(n)]
    return np.array(out)
def sheet(out, n0, n1, m="paint", back=None, edge=None, step=.2, holes=(), b=0, curl=0, M=None, seed=0):
    """구멍 뚫린 두꺼운 판. out = 윤곽 또는 jag() 결과. b = 앞면 모따기, curl = 찢긴 가장자리가 말리는 크기."""
    out, torn = out if isinstance(out, tuple) else (out, []); B = [split(r, step) for r in (out, *holes)]; lo, hi = B[0].min(0), B[0].max(0); gx = np.arange(lo[0] + step * .5, hi[0], step); gy = np.arange(lo[1] + step * .5, hi[1], step * .87); G = np.array([(x + (j % 2) * step * .5, y) for j, y in enumerate(gy) for x in gx] or [(9e9, 0)])
    def ok(p):
        k = inside(p, B[0])
        for h in B[1:]: k &= ~inside(p, h)
        return k
    G = G[ok(G)]; seg = [(p, q) for r in B for p, q in zip(r, np.roll(r, -1, 0))]
    if len(G): D = np.min([np.linalg.norm(G - (p + np.clip(((G - p) @ (q - p)) / max(1e-9, (q - p) @ (q - p)), 0, 1)[:, None] * (q - p)), axis=1) for p, q in seg], 0); G = G[D > step * .45]
    V, E = [], []
    for r in B: s = len(V); V += [Vector(p) for p in r]; E += [(s + i, s + (i + 1) % len(r)) for i in range(len(r))]
    V += [Vector(p) for p in G]; res = mg.delaunay_2d_cdt(V, E, [], 0, 1e-5); v = np.array([tuple(p) for p in res[0]]); f = np.array([t for t in res[2] if len(t) == 3]); f = f[ok(v[f].mean(1))]
    a = v[f]; e0, e1 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]; sg = e0[:, 0] * e1[:, 1] - e0[:, 1] * e1[:, 0]; f = np.where((sg < 0)[:, None], f[:, ::-1], f)[np.abs(sg) > 1e-9]; cnt = {(t[i], t[(i + 1) % 3]) for t in f.tolist() for i in range(3)}; rim = [e for e in cnt if (e[1], e[0]) not in cnt]; nr = np.zeros_like(v)
    for p, q in rim: d = v[q] - v[p]; w = np.array([d[1], -d[0]]) / (np.linalg.norm(d) + 1e-9); nr[p] += w; nr[q] += w
    nr /= np.maximum(np.linalg.norm(nr, axis=1), .6)[:, None]; dz = np.zeros(len(v))
    if torn and curl: d = np.min(np.linalg.norm(v[:, None] - np.array(torn)[None], axis=2), 1); dz = curl * np.exp(-(d / (abs(curl) * .9 + .05)) ** 1.5) * np.array([.45 + 1.1 * mn.noise(Vector((p[0] * 1.9 + seed * 5, p[1] * 1.9, seed))) for p in v])
    bm = bmesh.new(); z = lambda p, h: (M or Matrix()) @ Vector((p[0], p[1], h)); lo_ = [bm.verts.new(z(p, n0 + e)) for p, e in zip(v, dz)]; hi_ = [bm.verts.new(z(p - b * w, n1 + e)) for p, e, w in zip(v, dz, nr)]; mid = {i: bm.verts.new(z(v[i], n1 - b + dz[i])) for i in {x for e in rim for x in e}} if b else {i: hi_[i] for e in rim for i in e}
    for t in f.tolist(): bm.faces.new([hi_[i] for i in t]).material_index = 0; bm.faces.new([lo_[i] for i in t[::-1]]).material_index = 1
    for p, q in rim:
        bm.faces.new((lo_[p], lo_[q], mid[q], mid[p])).material_index = 2
        if b: bm.faces.new((mid[p], mid[q], hi_[q], hi_[p])).material_index = 0
    [bm.verts.remove(x) for x in list(bm.verts) if not x.link_faces]; return mesh_obj(bm, "sheet", (m, back or m, edge or m))
def sweep(path, r, m="rubber", n=8, open_=(1, 1), smooth=True, wire=0, seed=0):
    """길을 따라가는 관. open_ = 끝이 잘려 속이 보이는가. wire = 끝에서 삐져나온 구리선 수."""
    P = [Vector(p) for p in path]
    if smooth and len(P) > 2:
        Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; P = [.5 * ((2 * Q[i + 1]) + (Q[i + 2] - Q[i]) * t + (2 * Q[i] - 5 * Q[i + 1] + 4 * Q[i + 2] - Q[i + 3]) * t * t + (3 * Q[i + 1] - Q[i] - 3 * Q[i + 2] + Q[i + 3]) * t ** 3) for i in range(len(Q) - 3) for t in (0, .25, .5, .75)] + [P[-1]]
    R = rng(seed + 11); bm = bmesh.new(); T = [(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized() for i in range(len(P))]; x = T[0].orthogonal().normalized(); rg = []
    for p, t in zip(P, T): x = (x - t * x.dot(t)).normalized(); y = t.cross(x); rg.append([p + (x * math.cos(a) + y * math.sin(a)) * r for a in (2 * math.pi * k / n for k in range(n))])
    for e, s in ((0, -1), (-1, 1)):
        if open_[e]: rg[e] = [q + T[e] * s * r * R.uniform(-.1, .9) for q in rg[e]]
    V = [[bm.verts.new(q) for q in g] for g in rg]; [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(V, V[1:]) for i in range(n)]
    for e, s in ((0, -1), (-1, 1)):
        o = V[e]; c = P[e]
        if not open_[e]: bm.faces.new(o); continue
        a = [bm.verts.new(c + (q - c) * .74) for q in rg[e]]; b = [bm.verts.new(c + ((q - c) - T[e] * (q - c).dot(T[e])) * .74 - T[e] * s * r * 1.6) for q in rg[e]]
        for i in range(n): j = (i + 1) % n; bm.faces.new((o[i], a[i], a[j], o[j])); bm.faces.new((a[i], b[i], b[j], a[j])).material_index = 1
        bm.faces.new(b).material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, "tube", (m, "char"))
    for k in range(wire): a = P[-1] - T[-1] * r; d = (T[-1] + Vector(R.normal(size=3)) * .45).normalized(); sweep([a, a + d * r * 3, a + d * r * 5 + Vector(R.normal(size=3)) * r * 2], r * .2, "copper", 4, (0, 0), False)
    return o
def studs(pts, n, r=.022, h=.018, m="steel"):
    """n 높이에 박은 육각 볼트 머리(펼친 좌표)."""
    bm = bmesh.new()
    for u, v in pts:
        a, b = ([bm.verts.new((u + math.cos(k * math.pi / 3) * r * q, v + math.sin(k * math.pi / 3) * r * q, n + z)) for k in range(6)] for q, z in ((1, -.004), (.86, h))); [bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k])) for k in range(6)]; bm.faces.new(b)
    return mesh_obj(bm, "stud", (m,))
def ring_pts(u0, u1, v0, v1, gap, e=.06):
    u0, u1, v0, v1 = u0 + e, u1 - e, v0 + e, v1 - e; nu, nv = max(1, round((u1 - u0) / gap)), max(1, round((v1 - v0) / gap)); return [(u0 + (u1 - u0) * k / nu, v) for k in range(nu + 1) for v in (v0, v1)] + [(u, v0 + (v1 - v0) * k / nv) for k in range(1, nv) for u in (u0, u1)]
def warp(fn, L=None, step=.24):
    for o in L or sk.OBJ:
        me = o.data; bm = bmesh.new(); bm.from_mesh(me)
        if o.name.split(".")[0] not in ("sheet", "tube", "stud"):
            for _ in range(7):
                E = [e for e in bm.edges if e.calc_length() > step]
                if not E: break
                bmesh.ops.subdivide_edges(bm, edges=E, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free(); v = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", v); me.vertices.foreach_set("co", np.asarray(fn(v.reshape(-1, 3))).ravel()); me.update()
def dent(P, amp, fr, seed):
    """구김: 접힌 주름(절댓값 노이즈)과 완만한 물결. n 방향으로 더할 값."""
    q = P * [fr, fr, 0] + seed * 3.1; return amp * (np.abs(gn(q)) * 1.6 - .4 + .7 * gn(q * .5 + 9))
V3 = lambda x, y, z: np.stack([x, y, z], 1)
def roll_(P, R): a = P[:, 1] / R; return V3(P[:, 0], (R + P[:, 2]) * np.sin(a), (R + P[:, 2]) * np.cos(a) - R)
def pose(rx=0, ry=0, rz=0): return Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
def xform(M, L=None): [o.data.transform(M) for o in (sk.OBJ if L is None else L)]
def T3(x, y, z): return Matrix.Translation((x, y, z))
def wreck(name, x, sink, soot):
    """묶어서 땅에 앉힌다. sink = 땅속 깊이, soot(P: 땅 기준 좌표) → 0~1."""
    o = part(name); n = len(o.data.vertices); v = np.zeros(n * 3); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); g = v[v[:, 2] < v[:, 2].min() + sink + .25]; c = (v.max(0) + v.min(0)) / 2 * .6 + g.mean(0) * .4; v = v - [c[0], c[1], v[:, 2].min() + sink]; o.data.vertices.foreach_set("co", (v + [x, 0, 0]).ravel())
    a = o.data.attributes.new("soot", "FLOAT", "POINT"); a.data.foreach_set("value", np.clip(soot(v), 0, 1).astype(np.float32)); o.data.update(); o["pivot"] = (x, 0, 0); return o
def frame(u, v0, v1, seed, depth=.2, holes=True, m="inner", over=.12):
    """둘레 뼈대: 구멍 뚫린 웹과 안쪽 날개. 양 끝은 찢겨 있다."""
    sheet(jag([(v0 - over, -depth, False), (v1 + over, -depth, True), (v1, -.012, False), (v0, -.012, True)], seed, .07, .05), -.012, .012, m, edge="bare", M=RIB(u), step=.16, holes=[disc(v, -depth * .52, depth * .27, 8) for v in np.arange(v0 + .22, v1 - .15, .36)] if holes else ())
    box((u, (v0 + v1) / 2, -depth), (.11, v1 - v0 + over, .026), 0, m=m)
def stringer(v, u0, u1, d=.075, m="inner"): box(((u0 + u1) / 2, v, -d / 2 - .012), (u1 - u0, .05, d), .008, seg=1, m=m)
def panel(u0, u1, v0, v1, n0=.0, t=.045, m="paint", torn=(0, 0, 0, 0), seed=0, curl=.0, bolts=.34, c=.05, amp=.12):
    """덧댄 외피판. torn = (아래, 오른쪽, 위, 왼쪽) 변의 찢김."""
    o = jag([(u0, v0, torn[0]), (u1, v0, torn[1]), (u1, v1, torn[2]), (u0, v1, torn[3])], seed, amp, .11) if any(torn) else (rect(u0, u1, v0, v1, c), []); sheet(o, n0, n0 + t, m, "inner", "bare" if any(torn) else None, b=0 if any(torn) else .014, curl=curl, seed=seed)
    k = [p for p in ring_pts(u0, u1, v0, v1, bolts) if not any(math.dist(p, q) < .16 for q in o[1])]; k = [p for p, i in zip(k, inside(np.array(k or [(9e9, 0)]), o[0])) if i]
    if k: studs(k, n0 + t)

def Wreck_HullA(x):                                                                       # 크게 휜 선체 옆구리. 땅에 박혀 기대 선다
    sheet(jag([(-2.1, -1.45, True), (2.0, -1.3, True), (2.25, .9, True), (.7, 1.7, True), (-1.9, 1.25, True)], 1, .34, .17), -.012, .016, "paint2", "inner", "bare", curl=.22, seed=1)
    panel(-1.72, -.62, -1.0, .08, .016, torn=(1, 0, 0, 1), seed=2, curl=.05); panel(-.58, .72, -1.12, .08, .016, m="paint2", torn=(1, 0, 0, 0), seed=3); panel(.76, 1.78, -.96, .3, .016, torn=(0, 1, 0, 0), seed=4, curl=.16); panel(-1.5, -.3, .13, 1.02, .016, torn=(0, 0, 1, 0), seed=5, curl=.14); panel(-.26, .72, .13, 1.2, .016); panel(.8, 1.7, .36, .9, .016, m="paint2", torn=(0, 0, 1, 0), seed=6, curl=.1)
    box((.23, .66, .085), (.5, .62, .05), .02, m="dark"); [box((.23, .42 + .12 * k, .115), (.42, .05, .03), .008, (.5, 0, 0), m="inner") for k in range(5)]; box((-1.1, -.46, .068), (.7, .07, .012), .004, m="hazard")
    for k, u in enumerate((-1.5, -.6, .3, 1.2, 1.85)): frame(u, *((-1.25, .95), (-1.42, 1.3), (-1.3, 1.62), (-1.45, 1.05), (-.75, .55))[k], 20 + k, .24)
    [stringer(v, *r) for v, r in ((-1.05, (-1.8, 1.6)), (-.55, (-2.15, 1.95)), (0, (-1.8, 2.45)), (.5, (-2.1, 2.0)), (.95, (-1.5, 1.7)))]
    sheet(jag([(-1.35, -.9, True), (.25, -.95, False), (.25, .35, True), (-1.0, .5, True)], 9, .2), -.29, -.262, "liner", "liner", "bare", curl=-.15, seed=9)
    [sweep([(-1.9 + .1 * k, .62 + .07 * k, -.12), (-.6, .66 + .06 * k, -.12), (.8, .68 + .06 * k, -.13), (1.9, .60 + .1 * k, -.17), (2.3 + .12 * k, .45 - .1 * k, -.42 - .1 * k)], .024 - .004 * k, ("copper", "rubber", "orange")[k], wire=2 * (k > 0), seed=k) for k in range(3)]
    warp(lambda P: roll_(P + V3(P[:, 0] * 0, P[:, 0] * 0, dent(P, .10, .8, 1) + .16 * sm(P[:, 0], .6, 2.3) * (P[:, 0] - .6)), 2.2)); xform(pose(1.02, .16, .1)); return wreck("Wreck_HullA", x, .42, lambda P: .95 * sm(P[:, 0], .1, 2.0) + .5 * sm(P[:, 2], .5, 0))
def Wreck_HullB(x):                                                                       # 깡통 뚜껑처럼 말려 올라간 띠
    sheet(jag([(-2.0, -.62, False), (1.9, -.55, True), (2.1, .5, False), (-1.8, .66, True)], 11, .3, .15), -.012, .016, "paint", "inner", "bare", curl=.12, seed=11)
    panel(-1.55, -.35, -.52, .5, .016, m="paint2"); panel(-.3, .75, -.5, .02, .016); panel(-.3, .75, .07, .5, .016, m="paint2"); panel(.8, 1.75, -.46, .44, .016, torn=(0, 1, 0, 0), seed=13, curl=.1); box((-.95, 0, .07), (.62, .5, .03), .012, m="dark"); box((.22, .285, .066), (.8, .06, .012), .004, m="orange")
    [frame(u, -.6, .58, 30 + k, .17) for k, u in enumerate((-1.5, -.75, 0, .72, 1.4))]; [stringer(v, a, b) for v, a, b in ((-.38, -2.1, 1.75), (0, -1.7, 2.3), (.38, -1.95, 1.9))]; sweep([(-1.9, .2, -.12), (-.6, .18, -.12), (.6, .2, -.12), (1.7, .2, -.14), (2.35, .1, -.3)], .035, "copper", seed=3)
    s = np.linspace(-3, 3, 601); th = np.cumsum(.10 + 1.55 * sm(s, -.6, 1.5)) * .01; th -= np.interp(-1.0, s, th); X, Z = np.cumsum(np.cos(th)) * .01, np.cumsum(np.sin(th)) * .01
    def f(P): u, v, n = P[:, 0], P[:, 1], P[:, 2] + dent(P, .06, 1.1, 4); t = np.interp(u, s, th); w = .16 * (u + 2); v, n = v * np.cos(w) - n * np.sin(w), v * np.sin(w) + n * np.cos(w); return V3(np.interp(u, s, X) + n * np.sin(t), -(v + .05 * u * u), np.interp(u, s, Z) - n * np.cos(t))
    warp(f); xform(pose(.06, .02, 0)); return wreck("Wreck_HullB", x, .10, lambda P: .8 * sm(P[:, 2], .5, 1.5) + .45 * sm(P[:, 0], -.6, -1.8))
def Wreck_HullC(x):                                                                       # 창이 달린 판. 가운데가 접혀 천막처럼 선다
    W_ = disc(-.62, .05, .30, 16); sheet(jag([(-1.5, -1.0, True), (1.4, -1.1, True), (1.6, .8, True), (-1.3, 1.05, True)], 21, .28, .15), -.012, .016, "paint2", "inner", "bare", holes=[W_], curl=.15, seed=21, step=.16); sheet(rect(-1.18, -.10, -.6, .68, .16), .016, .065, "paint", b=.016, holes=[disc(-.62, .05, .31, 16)]); studs(ring_pts(-1.18, -.10, -.6, .68, .28, .085)[2:], .065)
    sheet(disc(-.62, .05, .43, 20), .06, .115, "dark", holes=[disc(-.62, .05, .285, 16)], b=.018); studs([(-.62 + .36 * math.cos(a), .05 + .36 * math.sin(a)) for a in np.arange(12) * math.pi / 6], .115, .018)
    for a, b, c in ((0, 1.0, .3), (1.5, 2.6, .5), (3.2, 3.9, .25), (4.4, 6.0, .4)): sheet([(-.62 + .30 * math.cos(t), .05 + .30 * math.sin(t)) for t in np.linspace(a, b, 5)] + [(-.62 + .30 * c * math.cos((a + b) / 2 + .15), .05 + .30 * c * math.sin((a + b) / 2 + .15))], .03, .045, "Glass", step=9)
    panel(.10, 1.2, -.86, -.1, .016, torn=(1, 1, 0, 0), seed=23, curl=.12); panel(.10, 1.3, -.05, .68, .016, m="paint2", torn=(0, 1, 1, 0), seed=24, curl=.12); box((.6, .3, .07), (.6, .2, .03), .01, m="orange")
    [frame(u, a, b, 40 + k, .2) for k, (u, a, b) in enumerate(((-1.2, -.85, .95), (.62, -.95, .9), (1.2, -.7, .5)))]; [stringer(v, a, b) for v, a, b in ((-.72, -1.7, 1.3), (.55, -1.4, 1.8), (-.2, .1, 1.7))]
    def f(P): v, n = P[:, 1], P[:, 2] + dent(P, .07, 1.0, 8); q = P[:, 0] + .18 * v; t = .72 * np.tanh(q * 7); return V3(q * math.cos(.72) + n * np.sin(t), v + .05 * q, -np.sqrt(q * q + .004) * math.sin(.72) + n * np.cos(t))
    warp(f, step=.14); xform(pose(.12, -.10, .2)); return wreck("Wreck_HullC", x, .32, lambda P: .85 * sm(P[:, 0], .2, 1.3) + .3 * sm(P[:, 2], .4, 0))
def Wreck_FrameA(x):                                                                      # 부러진 둥근 선체 뼈대. 갈비뼈처럼 솟는다
    R = 2.9
    for u, a0, a1, s in ((0, -2.6, 3.35, 1), (1.05, -2.5, 1.7, 2)):
        sheet(jag([(a0, -.40, False), (a1 + .15, -.40, True), (a1, 0, False), (a0, 0, False)], 50 + s, .16, .07), -.022, .022, "inner", edge="bare", M=RIB(u), holes=[disc(v, -.2, .105, 10) for v in np.arange(a0 + .3, a1 - .2, .46)], step=.2)
        for n, q, e in ((-.40, .20, .22), (0, .24, -.1)): sheet(jag([(u - q / 2, a0, False), (u + q / 2, a0, False), (u + q / 2, a1 + e, True), (u - q / 2, a1 + e, False)], 55 + s, .12, .05), n - .02, n + .02, "paint2" if n == 0 else "inner", edge="bare", step=.24)
        [box((u + t * .045, v, -.2), (.05, .035, .34), .006, seg=1, m="dark") for v in np.arange(a0 + .53, a1 - .1, .92) for t in (-1, 1)]; studs([(u + t * .08, v) for v in np.arange(a0 + .2, a1 - .1, .3) for t in (-1, 1)], .02, .02)
    for v, u0, u1 in ((-1.7, -.35, 1.35), (-.7, -.6, 1.5), (.35, -.28, 1.22), (1.3, -.75, 1.45)): box(((u0 + u1) / 2, v, -.07), (u1 - u0, .13, .11), .014, m="inner"); [box((u, v, -.07), (.3, .21, .02), .006, m="dark") for u in (0, 1.05)]
    box((-.28, 2.3, -.07), (.62, .13, .11), .014, m="inner"); sheet(jag([(-.45, -1.65, True), (1.15, -1.8, True), (1.1, -.6, True), (-.2, -.5, True)], 58, .22), .02, .05, "paint", "inner", "bare", curl=.2, seed=6); sweep([(.5, -1.9, -.2), (.3, -.6, -.25), (.15, .6, -.27), (.12, 1.9, -.3), (.2, 2.7, -.55), (.3, 2.9, -.95)], .04, "rubber", wire=4, seed=4); sweep([(1.2, -1.2, -.12), (.6, -.9, -.2), (.4, 0, -.3), (.5, .5, -.7), (.45, .55, -1.2)], .026, "orange", wire=3, seed=9)
    warp(lambda P: roll_(P + V3(.24 * sm(P[:, 1], 1.0, 3.6) * (P[:, 1] - 1.0) + .05 * gn(P * .8), P[:, 0] * 0, .22 * sm(P[:, 1], 1.6, 3.6) * np.sin(P[:, 1] * 3)), R), step=.2); xform(pose(0, .14, -.35) @ pose(.98)); return wreck("Wreck_FrameA", x, .55, lambda P: .75 * sm(P[:, 2], 1.0, 2.6) + .3)
def Wreck_FrameB(x):                                                                      # 꺾인 격자 들보
    h = .27; U_ = np.linspace(-1.6, 1.5, 6)
    for (s, t), (a, b) in {(-1, -1): (-2.1, 1.9), (1, -1): (-1.85, 2.25), (-1, 1): (-2.3, 1.55), (1, 1): (-1.95, 2.05)}.items():
        box(((a + b) / 2, s * h, t * h), (b - a, .11, .11), .014, m="paint2" if t > 0 else "inner"); sweep([(a + .06, s * h, t * h), (a - .08, s * h, t * h)], .058, "bare", 6, (0, 1), False, seed=1); sweep([(b - .06, s * h, t * h), (b + .08, s * h, t * h)], .058, "bare", 6, (0, 1), False, seed=2)
    for k, u in enumerate(U_):
        for s in (-1, 1): box((u, s * h, 0), (.07, .06, h * 2), .008, seg=1, m="inner"); box((u, 0, s * h), (.07, h * 2, .06), .008, seg=1, m="inner"); [box((u, s * (h + .058), t * h), (.3, .014, .2), .005, seg=1, m="dark") for t in (-1, 1)]
        if k < 5:
            for s in (-1, 1): a, b = (-h, h) if (k + (s > 0)) % 2 else (h, -h); (k, s) != (2, 1) and cyl((u, s * h, a), (U_[k + 1], s * h, b), .032, 8, m="inner"); (k, s) != (3, 1) and cyl((u, a, s * h), (U_[k + 1], b, s * h), .032, 8, m="inner")
    [cyl((u + d, s * (h + .06), t * h + z), (u + d, s * (h + .085), t * h + z), .02, 6, m="steel") for u in U_ for d in (-.10, .10) for z in (-.055, .055) for s in (-1, 1) for t in (-1, 1)]
    sheet(jag([(-1.65, -.36, False), (-.4, -.38, True), (-.2, .36, False), (-1.7, .36, True)], 61, .2), .33, .36, "paint", "inner", "bare", curl=.18, seed=2); sweep([(-2.2, .05, -.1), (-1, .1, -.08), (0, 0, .02), (1.1, .05, -.1), (2.2, -.1, 0), (2.7, -.2, -.3)], .045, "rubber", wire=5, seed=7); sweep([(-1.5, -.1, .1), (0, -.08, .1), (1.4, -.12, .12), (2.0, .1, .3), (2.3, .2, .62)], .028, "copper", seed=8)
    def f(P): q = P.copy(); u, b, c = P[:, 0], .62, .15; t = b * sm(u, -.25, .55); q[:, 0] = np.where(u > c, c + (u - c) * math.cos(b), u) - P[:, 2] * np.sin(t); q[:, 2] = P[:, 2] * np.cos(t) + np.where(u > c, (u - c) * math.sin(b), 0) + .05 * gn(P * 1.1 + 4) - .12 * np.exp(-((u - .15) / .3) ** 2) * (P[:, 2] > 0); q[:, 1] += .10 * u ** 2 * (u < 0) + .10 * gn(P * .9); return q
    warp(f, step=.22); xform(pose(.35, -.06, .1)); return wreck("Wreck_FrameB", x, .16, lambda P: .9 * sm(P[:, 0], .3, 1.7) + .15)
def Wreck_Cowl(x):                                                                        # 엔진 덮개: 반 넘게 감긴 통, 앞에 두꺼운 테
    R = 1.05; v0, v1 = -1.95, 1.85; vt = [rect(-.35 + .30 * k, -.17 + .30 * k, .55, 1.25, .04) for k in range(4)]; sheet(jag([(-1.0, v0, False), (1.05, v0, True), (1.15, v1, True), (-1.0, v1, False)], 71, .26, .14), -.012, .018, "paint", "inner", "bare", holes=vt, curl=.16, seed=71)
    for k in range(4): box((-.26 + .30 * k, .9, .055), (.20, .72, .022), .006, (0, -.42, 0), m="dark")
    sheet(rect(-.44, .86, .44, 1.36, .10), .018, .05, "paint2", b=.012, holes=vt); studs(ring_pts(-.44, .86, .44, 1.36, .3, .05), .05); panel(-.72, .1, -1.55, -.45, .018, m="paint2"); panel(.15, .95, -1.6, -.5, .018, torn=(0, 1, 0, 0), seed=73, curl=.1); panel(-.72, .9, -.38, .36, .018, torn=(0, 1, 0, 0), seed=74, curl=.08)
    lip = [(-1.22, -.10), (-1.24, .03), (-1.16, .115), (-1.02, .13), (-.80, .10), (-.78, .018), (-.95, -.03), (-1.0, -.12)]; bm = bmesh.new(); rg = [[bm.verts.new((u, v0 + (v1 - v0) * k / 34, n)) for u, n in lip] for k in range(35)]; [bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i])) for a, b in zip(rg, rg[1:]) for i in range(8)]; bm.faces.new(rg[0]); bm.faces.new(rg[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "gun")
    studs([(-.87, v) for v in np.arange(v0 + .12, v1, .24)], .113, .022); [frame(u, v0 + .05, v1 - .05, 75 + k, .13, over=.0) for k, u in enumerate((-.45, .12, .7))]; [stringer(v, -.95, 1.2, .05) for v in (-1.3, -.4, .42, 1.42)]
    for s, v in ((-1, v0), (1, v1)): box((-.05, v, -.03), (1.7, .07, .12), .012, m="dark"); [box((u, v + s * .03, .035), (.2, .16, .09), .02, m="steel") for u in (-.6, .1, .75)]
    box((-.3, -1.0, .072), (.62, .09, .014), .004, m="hazard"); box((-.3, -.82, .072), (.62, .035, .014), .004, m="hazard")
    def f(P): n = P[:, 2] + dent(P, .05, 1.2, 12) - .34 * np.exp(-(((P[:, 0] - .75) / .6) ** 2 + ((P[:, 1] + .35) / .55) ** 2)) + .12 * sm(P[:, 0], .3, 1.2); return roll_(V3(P[:, 0], P[:, 1], n), R)
    warp(f, step=.2); xform(pose(0, .10, .35) @ pose(.95)); return wreck("Wreck_Cowl", x, .16, lambda P: .95 * sm(P[:, 0], -.1, 1.1) + .1)
def Wreck_Door(x):                                                                        # 찌그러져 접힌 기밀문
    c = lambda e: rect(-1.03 + e, 1.03 - e, -.6 + e, .6 - e, .2); win = rect(.38, .72, -.22, .22, .06); sheet(c(0), -.09, .07, "dark", b=.03, holes=[win], step=.13); sheet(c(.05), .07, .12, "paint", b=.02, holes=[rect(.32, .78, -.28, .28, .06), rect(-.72, .16, -.36, .36, .09)], step=.13); sheet(c(.05), -.13, -.09, "paint2", "paint2", holes=[win], step=.13); sheet(rect(-.70, .14, -.34, .34, .08), .07, .092, "paint2", step=.13, b=.01); sheet(rect(.33, .77, -.27, .27, .05), .11, .15, "dark", holes=[win], b=.014, step=.13)
    sheet([(.38, -.22), (.72, -.22), (.72, -.02), (.6, .06), (.52, -.05), (.38, .10)], -.01, .01, "Glass", step=9); studs([p for p in ring_pts(-.98, .98, -.55, .55, .27, .065) if abs(p[0]) < .85 or abs(p[1]) < .4], .12, .024)
    ring((-.3, 0, .2), (0, 0, 1), .19, .022, 20, "orange"); [cyl((-.3, 0, .2), (-.3 + .19 * math.cos(t), .19 * math.sin(t), .2), .014, 6, m="orange") for t in (.3, 2.4, 4.5)]; cyl((-.3, 0, .08), (-.3, 0, .22), .04, 10, m="steel"); box((-.3, 0, .1), (.72, .10, .03), .01, m="gun"); box((-.6, -.25, .1), (.22, .07, .02), .005, m="hazard")
    for u in (-.75, 0, .75): cyl((u, .55, -.02), (u, .72, -.02), .042, 10, .008, m="steel")
    for u in (-.62, .62): box((u, -.66, .02), (.30, .16, .13), .02, m="gun"); cyl((u - .18, -.74, .02), (u + .18, -.74, .02), .05, 10, .006, m="steel"); sheet(jag([(u - .13, -.97, True), (u + .13, -.94, False), (u + .13, -.76, False), (u - .13, -.76, False)], 81, .08, .05), -.01, .04, "gun", edge="bare", step=.1)
    [sheet(rect(a, b, -.45, .45, .05), -.165, -.13, "inner", "inner", step=.13) for a, b in ((-.9, -.5), (-.4, .2))]; sweep([(-.9, .3, -.14), (-1.05, .35, -.12), (-1.3, .3, .08), (-1.45, .1, .10)], .022, "rubber", wire=3, seed=2)
    def f(P): q, w = P[:, 0] * .92 + P[:, 1] * .39 - .22, P[:, 1] * .92 - P[:, 0] * .39; b = .72; t = b * sm(q, -.10, .10); n = P[:, 2] + dent(P, .035, 1.7, 5); s = np.maximum(q, 0); r = q - s + s * math.cos(b) - n * np.sin(t); return V3(r * .92 - w * .39, r * .39 + w * .92, n * np.cos(t) + s * math.sin(b))
    warp(f, step=.1); xform(pose(.10, -.16, 0)); return wreck("Wreck_Door", x, .10, lambda P: .75 * sm(P[:, 2], .25, .8) + .1)
def Wreck_Pipes(x):                                                                       # 끊긴 배관과 케이블 묶음
    sheet(jag([(-1.35, -.55, True), (-.1, -.6, True), (.15, .5, True), (-1.3, .55, True)], 90, .22), -.03, .0, "paint2", "inner", "bare", curl=.16, seed=90); stringer(-.35, -1.5, .2, .1); stringer(.35, -1.45, .35, .1)
    for k, (y, z, r, m, e) in enumerate([(-.34, .16, .105, "paint", 1.3), (-.08, .13, .075, "copper", 1.75), (.12, .13, .075, "steel", .9), (.31, .11, .055, "orange", 1.5), (-.2, .36, .055, "steel", 1.45), (.04, .32, .085, "paint2", 1.1)]):
        s = (-1) ** k; sweep([(-1.7 + .12 * k, y, z), (-1.1, y, z), (-.5, y, z), (0, y, z), (e * .45, y * 1.05, z + .03), (e * .75, y * 1.3 + .04 * s, z + .16 + .05 * k), (e, y * 1.7 + .12 * s, z + (.5 if k in (1, 4) else .2) + .04 * k)], r, m, 12, seed=k); cyl((-1.35 + .1 * k, y, z), (-1.28 + .1 * k, y, z), r * 1.22, 12, .006, m="dark")
    for u in (-1.0, -.12): box((u, -.02, .035), (.12, .98, .07), .012, m="gun"); box((u, -.02, .235), (.11, .96, .035), .01, m="gun"); box((u, -.09, .455), (.10, .5, .035), .01, m="gun"); [box((u, y, .13), (.10, .05, .2), .01, m="gun") for y in (-.48, .44)]; [box((u, y, .34), (.09, .045, .22), .01, m="gun") for y in (-.32, .15)]; [cyl((u, y, .25), (u, y, .285), .026, 6, m="steel") for y in (-.48, .44)]; [cyl((u, y, .47), (u, y, .50), .024, 6, m="steel") for y in (-.32, .15)]
    R = rng(4)
    for k in range(6): e = R.uniform(.7, 1.6); sweep([(-1.6 - .1 * R.random(), .5 + .02 * k, .05), (-1, .52 + .02 * k, .09), (-.2, .5 + .03 * k, .12), (.25, .55 + .06 * k, .2 - .03 * k), (e * .7, .6 + .12 * k, .10), (e, .5 + .2 * k, .02 + R.random() * .12)], R.uniform(.016, .03), ("rubber", "rubber", "copper", "orange", "rubber", "fabric")[k], 6, wire=3, seed=k + 20)
    ring((-.75, -.34, .33), (0, 0, 1), .10, .016, 14, "orange"); cyl((-.75, -.34, .2), (-.75, -.34, .34), .024, 8, m="steel"); [cyl((-.75, -.34, .33), (-.75 + .1 * math.cos(t), -.34 + .1 * math.sin(t), .33), .009, 5, m="orange") for t in (0, 2.1, 4.2)]
    warp(lambda P: P + V3(P[:, 0] * 0, .10 * gn(P * .7), .05 * gn(P * .9 + 7) + .04 * P[:, 0] ** 2 * (P[:, 0] < 0)), step=.3); xform(pose(.12, -.05, .15)); return wreck("Wreck_Pipes", x, .10, lambda P: 1.0 * sm(P[:, 0], .2, 1.5) + .1)
def seat_():
    """승무원 의자(앉는 곳 앞 = +X, 바닥 z = 0)."""
    poly([(-.28, .36), (.30, .40), (.36, .46), (.30, .52), (-.24, .48), (-.34, .46)], -.29, .29, .025, m="gun"); poly([(-.20, .49), (.26, .53), (.31, .57), (.26, .62), (-.18, .58)], -.215, .215, .035, m="fabric"); [poly([(-.24, .47), (.27, .51), (.24, .67), (-.24, .64)], s * .26 - .04, s * .26 + .04, .028, m="paint2") for s in (-1, 1)]
    poly([(-.24, .46), (-.42, 1.12), (-.52, 1.12), (-.40, .42)], -.27, .27, .03, m="paint"); poly([(-.19, .60), (-.335, 1.10), (-.43, 1.10), (-.28, .56)], -.18, .18, .035, m="fabric"); [poly([(-.10, .62), (-.27, 1.08), (-.43, 1.10), (-.30, .56)], s * .245 - .045, s * .245 + .045, .028, m="paint2") for s in (-1, 1)]; poly([(-.37, 1.15), (-.42, 1.36), (-.53, 1.38), (-.55, 1.14)], -.15, .15, .035, m="fabric"); [poly([(-.34, 1.13), (-.39, 1.36), (-.55, 1.40), (-.56, 1.10)], s * .19 - .035, s * .19 + .035, .022, m="paint") for s in (-1, 1)]
    [box((-.44, s * .15, .82), (.05, .06, .62), .012, (0, -.26, 0), m="dark") for s in (-1, 1)]; [sweep([(-.40, s * .10, 1.10), (-.33, s * .10, 1.03), (-.24, s * .09, .82), (-.13, s * .05, .66), (-.04, s * .02, .64)], .019, "orange", 5, (0, 0)) for s in (-1, 1)]; box((-.03, 0, .635), (.09, .10, .03), .01, m="steel")
def Wreck_Seat(x):                                                                        # 넘어진 의자. 받침이 바닥판째 뜯겼다
    seat_(); cyl((-.02, 0, .12), (-.02, 0, .38), .075, 12, m="steel"); cyl((-.02, 0, .05), (-.02, 0, .17), .13, 12, .015, m="dark"); sheet(jag([(-.42, -.36, True), (.34, -.40, True), (.42, .33, True), (-.36, .38, True)], 101, .13, .09), .0, .035, "dark", "inner", "bare", curl=-.10, seed=3, step=.13); studs([(-.02 + .2 * math.cos(a), .2 * math.sin(a)) for a in np.arange(6) * 1.047], .035, .022)
    poly([(-.30, .74), (.14, .74), (.18, .78), (.14, .82), (-.32, .82)], .31, .40, .02, m="dark"); box((-.22, .33, .68), (.07, .05, .26), .01, m="steel"); box((.08, .355, .835), (.12, .06, .03), .008, m="gun"); sweep([(-.24, -.32, .60), (-.18, -.37, .74), (-.04, -.46, .80)], .032, "steel", 8, (0, 1)); sweep([(-.05, .05, .04), (-.1, .1, -.12), (-.25, .22, -.2), (-.42, .2, -.12)], .02, "rubber", wire=4, seed=5); sweep([(.0, .2, .62), (.2, .27, .66), (.36, .34, .52), (.42, .37, .3)], .017, "orange", 5, (0, 0))
    warp(lambda P: P + V3(.03 * gn(P * 2), .16 * sm(P[:, 2], .5, 1.4) * (P[:, 2] - .5), .025 * gn(P * 2.3 + 5)), step=.16); xform(pose(.20, 0, .5) @ pose(0, -1.45)); return wreck("Wreck_Seat", x, .10, lambda P: .75 * sm(P[:, 0], .0, -.7) + .1)
def Wreck_Console(x):                                                                     # 깨진 조종판. 앞 = -Y
    prof = [(-.42, 0), (-.40, .52), (-.58, .72), (-.10, 1.02), (.06, 1.42), (.24, 1.42), (.40, 1.0), (.40, 0)]
    for s in (-1, 1): prism(prof, *sorted((s * .92, s * .84)), "paint", .018)
    box((0, .36, .52), (1.7, .05, 1.0), .008, m="paint2"); box((0, .305, 1.20), (1.7, .04, .46), .008, (.364, 0, 0), m="inner"); [box((q, .39, .55), (.62, .04, .78), .02, m="paint") for q in (-.42, .42)]; [box((-.42, .415, .42 + .07 * k), (.46, .03, .03), .006, (-.5, 0, 0), m="dark") for k in range(5)]; [cyl((q + t * .25, .40, z), (q + t * .25, .425, z), .022, 6, m="steel") for q in (-.42, .42) for t in (-1, 1) for z in (.22, .88)]; box((.42, .42, .36), (.30, .06, .2), .014, m="gun"); [cyl((.34 + .16 * k, .44, .36), (.34 + .16 * k, .50, .36), .045, 10, .006, m="dark") for k in range(2)]; sweep([(.34, .46, .36), (.33, .62, .33), (.25, .72, .12), (.05, .85, .05)], .026, "rubber", wire=3, seed=12)
    box((0, .32, 1.41), (1.72, .16, .05), .012, m="dark"); sheet(jag([(-.84, .02, False), (-.05, .02, True), (.12, .56, False), (-.84, .56, False)], 111, .12, .08), 0, .03, "paint2", "inner", "bare", M=T3(0, -.40, 0) @ pose(math.pi / 2), curl=.09, seed=3); box((.4, .0, .10), (.88, .6, .04), .01, m="dark"); [box((.30 + .24 * k, .06, .33), (.15, .3, .36), .012, m="gun") for k in range(3)]; [box((.30 + .24 * k, -.095, .28 + .1 * j), (.10, .01, .035), .003, m=("EmitAmber" if (k, j) == (1, 2) else "copper" if j else "steel")) for k in range(3) for j in range(3)]
    A = T3(0, -.34, .87) @ pose(math.atan2(.30, .48)); B_ = T3(0, -.02, 1.22) @ pose(math.atan2(.40, .16)); sheet(rect(-.86, .86, -.285, .285, .03), -.03, .0, "paint2", M=A); sheet(rect(-.62, -.02, -.22, .22, .03), 0, .02, "dark", M=A, holes=[rect(-.58, -.06, -.18, .18, .015)], b=.006); L0 = len(sk.OBJ)
    [box((.14 + .085 * i, -.17 + .075 * j, .012), (.06, .05, .028), .008, seg=1, m="pillow" if (i * 5 + j * 3) % 7 else "orange") for i in range(8) for j in range(4) if (i, j) not in ((3, 1), (4, 1), (4, 2), (7, 3))]; [cyl((.18 + .16 * i, .2, 0), (.18 + .16 * i, .2, .045), .035, 10, .006, m="steel") for i in range(4)]; box((-.74, .0, .02), (.12, .34, .03), .01, m="gun"); [cyl((-.74, y, .02), (-.72, y, .15), .014, 6, m="steel") for y in (-.1, .06)]; [box((-.72, y, .155), (.05, .05, .05), .014, m="rubber") for y in (-.1, .06)]; xform(A, sk.OBJ[L0:])
    def crack(cx, cy, w, h, M, seed):
        R = rng(seed); sheet(rect(cx - w, cx + w, cy - h, cy + h, .01), .0, .007, "rubber", M=M, step=.3); L1 = len(sk.OBJ)
        for a in np.arange(9) * .698 + R.uniform(-.2, .2, 9):
            p = np.array([cx + w * .3, cy + h * .15])
            for j in range(4):
                q = p + np.array([math.cos(a), math.sin(a)]) * w * R.uniform(.2, .4); a += R.uniform(-.4, .4)
                if abs(q[0] - cx) > w * .97 or abs(q[1] - cy) > h * .97: break
                box((*(p + q) / 2, .0085), (np.linalg.norm(q - p), .0045, .002), 0, (0, 0, math.atan2(*(q - p)[::-1])), m="pillow"); p = q
        xform(M, sk.OBJ[L1:]); sheet([(cx + w * .3 + w * .16 * math.cos(t) * R.uniform(.6, 1.2), cy + h * .15 + w * .16 * math.sin(t) * R.uniform(.6, 1.2)) for t in np.arange(8) * .785], .007, .0095, "char", M=M, step=.3)
    crack(-.32, 0, .26, .18, A, 1); sheet(rect(-.86, .86, -.215, .215, .03), -.03, 0, "dark", M=B_)
    for c, w, s in ((-.46, .30, 2), (.42, .34, 3)): sheet(rect(c - w - .04, c + w + .04, -.20, .20, .03), 0, .03, "gun", M=B_, holes=[rect(c - w, c + w, -.165, .165, .012)], b=.008); crack(c, 0, w, .165, B_, s)
    [sweep([(.15 + .12 * k, .05, .5), (.2 + .12 * k, -.15, .52 - .05 * k), (.15 + .16 * k, -.42, .3), (.1 + .2 * k, -.58, .08), (-.1 + .25 * k, -.78 - .06 * k, .03)], .02 - .003 * (k % 3), ("rubber", "orange", "copper", "rubber")[k], 6, wire=3, seed=k + 3) for k in range(4)]; [box((s * .86, y, .02), (.24, .12, .04), .01, m="dark") for s in (-1, 1) for y in (-.3, .3)]; box((-.45, -.435, .47), (.5, .012, .05), .003, m="hazard")
    def f(P): k = sm(P[:, 0] + P[:, 2] * .5, .75, 1.65); return P + V3(-.16 * k + .02 * gn(P * 1.5), .12 * k + .02 * gn(P * 1.6 + 3), -.26 * k + .02 * gn(P * 1.4 + 8))
    warp(f, step=.18); xform(pose(-.10, .13, .1)); return wreck("Wreck_Console", x, .12, lambda P: .85 * sm(P[:, 0] + P[:, 2] * .3, .3, 1.3) + .08)
def Wreck_Crate(x):                                                                       # 반쯤 묻힌 화물 상자. 뚜껑이 밀려났다
    X, Y, Z = .85, .6, .56
    for s in (-1, 1):
        a = len(sk.OBJ); sheet(rect(-X, X, -Z, Z, .02), -.03, .0, "paint", "inner"); [sheet(rect(u - .33, u + .33, -Z + .16, Z - .16, .09), .0, .032, "paint2", b=.012) for u in (-.40, .40)]; box((-.02, 0, .03), (.09, Z * 2 - .04, .08), .014, m="dark"); box((-.40, .0, .035), (.34, .10, .012), .003, m="hazard"); [studs([(u + p * .27, q * (Z - .22)) for p in (-1, 1) for q in (-1, 1)], .032, .018) for u in (-.4, .4)]; xform(T3(0, s * Y, 0) @ (pose(math.pi / 2) if s < 0 else pose(math.pi / 2, 0, math.pi)), sk.OBJ[a:])
        a = len(sk.OBJ); sheet(rect(-Y, Y, -Z, Z, .02), -.03, .0, "paint", "inner"); sheet(rect(-Y + .16, Y - .16, -Z + .16, Z - .16, .08), 0, .03, "paint2", b=.012); xform(T3(s * X, 0, 0) @ pose(math.pi / 2, 0, s * math.pi / 2), sk.OBJ[a:]); bar((s * (X + .07), -.17, .16), (s * (X + .07), .17, .16), .02); [box((s * (X + .035), y, .16), (.09, .05, .06), .01, m="dark") for y in (-.17, .17)]
        for t in (-1, 1): box((s * X, t * Y, 0), (.15, .15, Z * 2), .03, m="dark"); [box((s * X, t * Y, q * Z), (.21, .21, .19), .035, m="gun") for q in (-1, 1)]; [cyl((s * X, t * (Y + .10), q * Z), (s * X, t * (Y + .125), q * Z), .045, 8, .008, m="steel") for q in (-1, 1)]
        box((0, s * Y, Z), (X * 2, .09, .09), .016, m="dark"); box((s * X, 0, Z), (.09, Y * 2, .09), .016, m="dark")
    box((0, 0, -Z), (X * 2, Y * 2, .06), 0, m="dark"); [cyl((-.5 + .33 * k, -.18 + .1 * (k % 2), -.35), (-.48 + .33 * k, -.2 + .12 * (k % 2), .40 - .07 * k), .145, 14, .02, m=("orange", "paint2", "steel", "paint2")[k]) for k in range(4)]; box((-.1, .33, .1), (1.3, .34, .5), .03, (0, .06, 0), m="fabric")
    a = len(sk.OBJ); sheet(rect(-X - .05, X + .05, -Y - .05, Y + .05, .09), .0, .07, "paint", "inner", b=.02, step=.16); [box((u, 0, .085), (.12, Y * 2 - .1, .05), .014, m="paint2") for u in (-.52, 0, .52)]; [box((u, s * (Y + .05), -.01), (.16, .05, .16), .012, m="steel") for u in (-.45, .45) for s in (-1, 1)]; studs(ring_pts(-X, X, -Y, Y, .4, .06), .07, .02); L = sk.OBJ[a:]; body = sk.OBJ[:a]; warp(lambda P: P + V3(P[:, 0] * 0, P[:, 0] * 0, .13 * sm(P[:, 0], .1, 1.0) * (1 + P[:, 1]) + dent(P, .02, 2, 3)), L, .2); xform(T3(.34, .26, Z + .10) @ pose(-.10, .13, .22), L)
    def f(P): k = sm(P[:, 0] - P[:, 1] + P[:, 2], 1.1, 2.0); return P + V3(-.17 * k, .13 * k, -.10 * k) + .012 * gn(P * 2)[:, None]
    warp(f, body, .22); xform(pose(.28, .36, .25)); return wreck("Wreck_Crate", x, .72, lambda P: .8 * sm(P[:, 0], .1, 1.1) * sm(P[:, 2], -.1, .4) + .05)
def Wreck_Pod(x):                                                                         # 탈출 캡슐. 문이 열린 채 기울어 박혀 있다. 문 = -Y
    H = 2.75; RB = 1.28; rad = lambda z: np.interp(z, [-.3, 0, .55, 1.75, 2.35, H], [.55, RB - .06, RB, 1.08, .74, .60]); C = 2 * math.pi * RB; h2 = C / 2; dw, d0, d1 = .52, .42, 1.98; dr = lambda e: rect(-dw - e, dw + e, d0 - e, d1 + e, .20)
    # 펼친 좌표: u = 둘레(문 가운데 0), v = 높이, n = 바깥
    sheet(rect(-h2, h2, 0, H, .001), -.02, .02, "paint2", "liner", holes=[dr(0)] + [disc(s * 1.55, 1.45, .19, 12) for s in (-1, 1)]); sheet(rect(-h2, h2, .05, H - .75, .001), -.17, -.15, "liner", "liner", holes=[dr(.03)] + [disc(s * 1.55, 1.45, .21, 12) for s in (-1, 1)], step=.24)
    sheet(dr(.15), -.17, .11, "dark", holes=[dr(0)], b=.03); studs([p for p in ring_pts(-dw - .15, dw + .15, d0 - .15, d1 + .15, .3, .075) if abs(p[0]) < .5 or .5 < p[1] < 1.9], .11, .024); [box((s * (dw + .07), 1.2, .125), (.05, .9, .02), .006, m="hazard") for s in (-1, 1)]
    for s in (-1, 1): sheet(disc(s * 1.55, 1.45, .32, 14), .02, .10, "dark", holes=[disc(s * 1.55, 1.45, .185, 12)], b=.02); sheet(disc(s * 1.55, 1.45, .2, 12), .0, .015, "Glass", step=.5); studs([(s * 1.55 + .255 * math.cos(a), 1.45 + .255 * math.sin(a)) for a in np.arange(8) * .785], .10, .02)
    for a, b in ((-2.62, -1.02), (1.02, 2.62), (2.72, h2 - .04), (-h2 + .04, -2.72)):
        for z0, z1 in ((.62, .98), (1.86, 2.28)) if b - a > 1.5 else ((.62, 2.28),): sheet(rect(a, b, z0, z1, .09), .02, .075, "paint", b=.02); studs(ring_pts(a, b, z0, z1, .5, .08), .075, .022)
    sheet(rect(-.62, .62, 2.17, 2.42, .06), .02, .07, "paint", b=.018)
    for k in range(6): u = -h2 + C * (k + .5) / 6 + (-.14 if k == 2 else .14 if k == 3 else 0); box((u, 1.32, .085), (.14, 1.95, .13), .035, m="paint2"); [box((u, z, .16), (.19, .17, .05), .018, m="gun") for z in (.62, 1.95)]
    box((0, .28, .05), (C, .20, .14), .03, m="gun"); [box((-h2 + C * (k + .5) / 16, .28, .13), (.20, .13, .05), .015, seg=1, m="dark") for k in range(16)]; box((0, 2.42, .03), (C, .10, .10), .02, m="dark")
    for s in (-1, 1): box((s * 2.05, 1.42, .06), (.34, .54, .10), .02, m="dark"); [box((s * 2.05, 1.26 + .08 * k, .115), (.26, .035, .03), .006, (.5, 0, 0), m="gun") for k in range(5)]; hose([(s * .86, .75, .03), (s * .86, .75, .14), (s * .86, 1.55, .14), (s * .86, 1.55, .03)], .02, "steel"); box((s * 1.0, .80, .09), (.3, .07, .012), .004, m="orange")
    def f(P): r = rad(P[:, 1]) + P[:, 2] - .10 * np.exp(-(((P[:, 0] - 2.3) / .7) ** 2 + ((P[:, 1] - 1.9) / .5) ** 2)); a = P[:, 0] / RB; return V3(r * np.sin(a), -r * np.cos(a), P[:, 1])
    warp(f, step=.2)
    def lathe(prof, m, n=32): bm = bmesh.new(); rg = [[bm.verts.new((r * math.sin(2 * math.pi * k / n), -r * math.cos(2 * math.pi * k / n), z)) for k in range(n)] for r, z in prof]; [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(rg, rg[1:]) for i in range(n)]; bm.faces.new(rg[0]); bm.faces.new(rg[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m)
    lathe([(.35, -.44), (.85, -.36), (1.2, -.20), (1.36, .02), (1.38, .14), (1.27, .17), (1.0, .17)], "char"); lathe([(1.13, .20), (1.13, .30), (.2, .30)], "dark"); [box((0, y, .31), (1.7, .05, .025), .004, m="steel") for y in np.arange(-.75, .8, .25)]; lathe([(.62, H - .06), (.68, H), (.66, H + .10), (.52, H + .10), (.50, H - .16), (.1, H - .16)], "gun"); [cyl((.59 * math.cos(a), .59 * math.sin(a), H + .10), (.59 * math.cos(a), .59 * math.sin(a), H + .125), .028, 6, m="steel") for a in np.arange(10) * .628]; lathe([(.1, 2.02), (.72, 2.0), (.72, 2.05), (.1, 2.07)], "liner", 24)
    for k in range(5): a = 2.2 + .28 * k; c, s = math.cos(a), math.sin(a); sweep([(.3 * c, .3 * s, H - .1), (.58 * c, .58 * s, H + .16), (.86 * c, .86 * s, H - .08), (1.24 * c, 1.24 * s, 2.0), (1.5 * c, 1.5 * s, 1.2), (1.75 * c, 1.75 * s, .45 + .1 * k)], .014, "orange", 5, (0, 0))   # 낙하산 줄
    a = len(sk.OBJ); sheet(jag([(-.75, 0, False), (.75, 0, True), (.62, 1.65, True), (-.6, 1.75, True)], 120, .22, .16), 0, .015, "pillow", step=.10); K_ = [0, .3, .6, 1.2, 1.8]; warp(lambda P: V3(P[:, 0] * (.55 + .28 * P[:, 1]) + .05 * gn(P * 2), .09 * np.sin(P[:, 0] * 9) * (.3 + .5 * P[:, 1]) + np.interp(P[:, 1], K_, [.45, .76, 1.10, 1.42, 1.58]) + P[:, 2], np.interp(P[:, 1], K_, [H + .02, H + .16, 2.42, 1.78, 1.2])), sk.OBJ[a:]); sk.OBJ[-1].data.flip_normals(); xform(pose(0, 0, -1.9), sk.OBJ[a:])
    for k in range(4):                                                                     # 역분사 노즐
        a = len(sk.OBJ); box((1.36, 0, .52), (.30, .40, .46), .06, (0, .12, 0), m="paint"); cyl((1.42, 0, .30), (1.50, 0, .06), .10, 14, 0, .17, m="gun"); cyl((1.50, 0, .058), (1.502, 0, .052), .145, 14, m="char"); box((1.50, 0, .56), (.06, .22, .2), .02, m="dark"); xform(pose(0, 0, .785 + k * 1.571), sk.OBJ[a:])
    a = len(sk.OBJ); seat_(); box((-.02, 0, .33), (.34, .34, .12), .02, m="dark"); xform(T3(0, .30, .30) @ pose(0, 0, -math.pi / 2) @ Matrix.Diagonal((.95, .95, .95, 1)), sk.OBJ[a:])
    for s in (-1, 1): box((s * .80, .15, 1.05), (.18, .66, .42), .03, m="gun"); box((s * .705, .15, 1.12), (.012, .46, .2), .004, m="rubber"); [box((s * .70, -.05 + .1 * j, .93), (.02, .05, .04), .006, m=("EmitAmber", "EmitRed", "pillow", "pillow", "EmitGreen")[j]) for j in range(5)]
    [box((s * .40, .0, 1.985), (.08, .6, .03), .008, m="EmitWhite") for s in (-1, 1)]; cyl((.42, -.45, H + .08), (.42, -.45, H + .30), .035, 8, m="dark"); cyl((.42, -.45, H + .30), (.42, -.45, H + .38), .05, 10, .012, m="EmitRed"); sweep([(-.52, -.2, H + .05), (-.53, -.22, H + .5), (-.60, -.28, H + .95)], .012, "steel", 5, (0, 0))
    a = len(sk.OBJ); sheet(dr(-.02), -.06, .06, "dark", "paint2", b=.02); sheet(dr(-.09), .06, .10, "paint", b=.016); sheet(dr(-.12), -.10, -.06, "inner", "inner"); studs([p for p in ring_pts(-dw + .09, dw - .09, d0 + .09, d1 - .09, .32, .065) if abs(p[0]) < .3 or .7 < p[1] < 1.7], .10, .022); box((-.2, 1.2, .13), (.09, .4, .05), .014, m="gun"); box((.1, .85, .105), (.35, .07, .012), .003, m="hazard"); L = sk.OBJ[a:]
    warp(lambda P: P + V3(P[:, 0] * 0, P[:, 0] * 0, -P[:, 0] ** 2 * .35 + dent(P, .03, 1.6, 3)), L, .2); xform(T3(0, -1.32, .36) @ pose(math.pi / 2 + 1.9, .05, .06) @ T3(0, -d0, 0), L); [cyl((q - .06, -1.40, .37), (q + .06, -1.40, .37), .055, 10, .008, m="steel") for q in (-.3, .3)]; sweep([(.50, -1.22, 1.55), (.56, -1.6, .95), (.52, -2.0, .35), (.46, -2.3, .06)], .018, "steel", 6, (0, 0))
    xform(pose(-.17, .20, .12)); return wreck("Wreck_Pod", x, .62, lambda P: 1.05 * sm(P[:, 2], 1.0, .05) + .75 * sm(P[:, 0], .5, 1.5) * sm(P[:, 2], 3.0, 1.2))
WRECKS = [Wreck_HullA, Wreck_HullB, Wreck_HullC, Wreck_FrameA, Wreck_FrameB, Wreck_Cowl, Wreck_Door, Wreck_Pipes, Wreck_Seat, Wreck_Console, Wreck_Crate, Wreck_Pod]

# ====================================================== 보기 ======================================================
def shots(out, names, az=(.55,), res=(900, 640), man=True):
    """땅 위에 하나씩 세워 그린다. 옆의 흰 막대 = 1.8m(작은 것은 0.3m)."""
    s = bpy.context.scene; O = bpy.data.objects; s.render.engine = "CYCLES"; s.cycles.samples = 48; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .45, .5, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8; s.world = w; s.render.resolution_x, s.render.resolution_y = res; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 90
    bpy.ops.mesh.primitive_plane_add(size=300); g = bpy.context.object; m = bpy.data.materials.new("gr"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*lin3((138, 114, 84)), 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; g.data.materials.append(m)
    l = O.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = 3.6; l.data.angle = .02; l.data.color = (1, .93, .82); l.rotation_euler = (.75, .25, .55); s.collection.objects.link(l); cam = O.new("cam", bpy.data.cameras.new("cam")); s.collection.objects.link(cam); s.camera = cam; cam.data.lens = 50; cam.data.clip_end = 500; L = [o for o in O if o.type == "MESH" and o != g]
    bpy.ops.mesh.primitive_cylinder_add(radius=.5, depth=1); pole = bpy.context.object
    for nm in names:
        for o in L: o.hide_render = o.name != nm
        o = O[nm]; at = o.location.copy(); o.location = (0, 0, 0); bpy.context.view_layer.update(); b = [Vector(v) for v in o.bound_box]; lo = Vector([min(v[i] for v in b) for i in range(3)]); hi = Vector([max(v[i] for v in b) for i in range(3)]); c = (lo + hi) / 2; c.z = max(0, hi.z) * .45; R = max((hi - lo).length / 2, .1); ph = 1.8 if R > .6 else .3; pole.scale = (ph * .03, ph * .03, ph); pole.hide_render = not man
        for k, a in enumerate(az):
            d = Vector((math.sin(a), -math.cos(a), .32)); pole.location = Vector((c.x, c.y, ph / 2)) + Vector((math.cos(a), math.sin(a), 0)) * R * 1.12; cam.location = c + d.normalized() * R * 3.5; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}/v_{nm}{k or ''}.jpg"; bpy.ops.render.render(write_still=True)
        o.location = at

SETS = dict(rocks=ROCKS, ores=ORES, wreckage=WRECKS)
def build(set_, out, size, only, view):
    global HI
    start(); HI = {}; out = f"{out}/{set_}"; F = [f for f in SETS[set_] if not only or f.__name__ in only]; L, x = [], 0.0
    for f in F: L.append(f(x)); x += 14
    wreck = set_ == "wreckage"; gk._bake = BAKE if wreck else sculpt_bake; finish(set_, L, out, pivots={o.name: tuple(o["pivot"]) for o in L}, parent={}, size=size, scale=1, wear=(1, 1)); print("G", {o.name: (tuple(round(v, 2) for v in o.dimensions), sum(len(p.vertices) - 2 for p in o.data.polygons)) for o in L})
    if view: shots(out, [o.name for o in L], (.55, .55 + math.pi) if wreck else (.55,))
BAKE = gk._bake; sk.paint_shader = soot_shader
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    for s_ in a[1].split(","): build(s_, a[0], int(a[2]) if len(a) > 2 else 4096, a[3].split(",") if len(a) > 3 and a[3] != "all" else None, len(a) < 5 or a[4] != "n")
