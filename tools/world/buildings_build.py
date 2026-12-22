"""개척지 큰 건물(갈래 build). 궤도에서 낙하산으로 떨어뜨려 펴는 조립 건물. 1 = 1m, 원점 = 바닥 가운데, 앞 = +X.
사용: gb.sh buildings_build.py 출력폴더 크기 [이름…]   크기 0 = 굽지 않고 점토색으로 모양만 본다.
큰 면이 흐려지지 않게: 되풀이하는 칸은 rep()으로 하나만 굽고 베끼며(같은 UV를 함께 쓴다), 같은 부품은 twin()으로 만든다. 안 보이는 속은 low()로 텍스처를 아낀다.
문 규격: 너비 1.4 이상, 높이 2.3 이상, 문턱 .25 이하. 기준점: P_Use 조작 자리, P_Door 문 앞, P_In 안쪽 가운데, P_Fx* 불꽃·연기 자리."""
import os, inspect
_h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "base_structures_build.py"), encoding="utf-8").read().split("# ---------- 벽 ----------")[0]; exec(_h)      # 판·볼트·겹판 도구는 구조물 것을 그대로 쓴다
import gear_kit as gk, motion_kit as mk
CLAY = SIZE == 0; I4 = Matrix.Identity(4); SX, SY = Matrix.Scale(-1, 4, X), Matrix.Scale(-1, 4, Y); SXY = SX @ SY; QUAD = [SX, SY, SXY]
_box = box
def box(c, s, b=.012, rot=(0, 0, 0), seg=1, m=None): return _box(c, s, b, rot, seg, m)      # 큰 건물이라 모깎기는 한 단이면 된다
rx = lambda d: Matrix.Rotation(math.radians(d), 4, "X")

def _bolts(s, pts, h=0, r=.028, m="steel"):
    """볼트 하나에 삼각형 16개(원래 28개). 큰 건물은 볼트가 많다."""
    bm = bmesh.new()
    for a, b in pts:
        q = [[bm.verts.new(s.at(a + math.cos(k * pi / 3) * r * f, b + math.sin(k * pi / 3) * r * f, h + d)) for k in range(6)] for f, d in ((1, -.004), (.88, r * .65))]
        for i in range(6): j = (i + 1) % 6; bm.faces.new((q[0][i], q[0][j], q[1][j], q[1][i]))
        bm.faces.new(q[1])
    return raw(bm, m)
F.bolts = _bolts

# ---------- 되풀이와 쌍둥이 ----------
REP, TWIN = [[]], {}
def _attr(o, k, typ): return o.data.attributes.get(k) or o.data.attributes.new(k, typ, "FACE")
def _tag(o, k, typ, v): a = _attr(o, k, typ); a.data.foreach_set("value", [v] * len(o.data.polygons))
def _rid(o): a = o.data.attributes.get("rep"); return a.data[0].value if a and len(a.data) else 0
def rep(n0, Ms):
    """n0번째 뒤 조각을 Ms만큼 더 놓는다(굽기는 한 번). 겹쳐 불러도 된다."""
    new = {}
    for o in sk.OBJ[n0:]:
        j = _rid(o)
        if j not in new: REP.append(list(REP[j]) + [M @ N for M in Ms for N in [I4, *REP[j]]]); new[j] = len(REP) - 1
        _tag(o, "rep", "INT", new[j])
def low(n0, f=.4):
    """텍스처를 f배만 쓴다(안 보이는 속, 지붕 속)."""
    for o in sk.OBJ[n0:]: _tag(o, "tx", "FLOAT", f)
def xf(n0, M):
    new = {}; Mi = M.inverted()
    for o in sk.OBJ[n0:]:
        j = _rid(o); o.data.transform(M)
        if M.determinant() < 0: o.data.flip_normals()
        if j:
            if j not in new: REP.append([M @ N @ Mi for N in REP[j]]); new[j] = len(REP) - 1
            _tag(o, "rep", "INT", new[j])
def _dup(me, M, sel=None):
    bm = bmesh.new(); bm.from_mesh(me); lay = bm.faces.layers.int.get("rep"); fs = [f for f in bm.faces if sel is None or f[lay] == sel]; return bm, fs
def grow(o):
    if not o.data.attributes.get("rep"): return
    bm = bmesh.new(); bm.from_mesh(o.data); lay = bm.faces.layers.int["rep"]; by = {}
    for f in bm.faces: by.setdefault(f[lay], []).append(f)
    for j, fs in by.items():
        g = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
        for M in REP[j]:
            r = bmesh.ops.duplicate(bm, geom=g)["geom"]; [v.co.__init__(M @ v.co) if 0 else setattr(v, "co", M @ v.co) for v in r if isinstance(v, bmesh.types.BMVert)]
            if M.determinant() < 0: bmesh.ops.reverse_faces(bm, faces=[f for f in r if isinstance(f, bmesh.types.BMFace)])
    bm.to_mesh(o.data); bm.free()
def twin(name, src, M):
    """src 부품과 똑같은 부품(텍스처를 함께 쓴다). finish의 parts에 넣는다."""
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); bpy.context.collection.objects.link(o); TWIN[name] = (src.name, M); return o
def _lowuv(L):
    for o in L:
        if not o.data.attributes.get("tx"): continue
        bm = bmesh.from_edit_mesh(o.data); t = bm.faces.layers.float["tx"]; uv = bm.loops.layers.uv.active
        for f in bm.faces:
            if f[t]:
                for l in f.loops: l[uv].uv *= f[t]
        bmesh.update_edit_mesh(o.data)
gk._lowuv = _lowuv; exec(inspect.getsource(gk._bake).replace("bpy.ops.uv.pack_islands(", "_lowuv(L); bpy.ops.uv.pack_islands("), gk.__dict__); _raw = gk._bake
def _clay():
    S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF"); q = sk.PAL.get(m.name); e = sk.EMIT.get(m.name)
        if q: b.inputs["Base Color"].default_value = (*sk.lin(q[0]), 1); b.inputs["Roughness"].default_value = q[1]
        elif e: c = (*sk.lin(e[0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 5
        elif m.name == "Glass": b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Alpha"].default_value = .45; b.inputs["Roughness"].default_value = .1
def _bake2(main, name, out, size):
    real = [o for o in main if o.name not in TWIN]; _clay() if CLAY else _raw(real, name, out, size); [grow(o) for o in real]
    for o in main:
        if o.name in TWIN:
            s, M = TWIN[o.name]; me = bpy.data.objects[s].data.copy(); me.transform(M); o.data = me
            if M.determinant() < 0: me.flip_normals()
gk._bake = _bake2

# ---------- 보기 ----------
MO = {}
def scene(sun=3.0, sky=.5, lamps=(), men=(), ground=True):
    s = bpy.context.scene; O = bpy.data.objects; mk.pose(MO, None, 0)
    for o in list(O):
        if o.type in ("LIGHT", "CAMERA") or o.name.startswith(("ground", "man")): O.remove(o)
    s.cycles.samples = 56; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; w = bpy.data.worlds.get("pv") or bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.36 * sky, .42 * sky, .5 * sky, 1); s.world = w
    def lt(kind, e, loc, d, size=1, col=(1, 1, 1)):
        l = O.new("l", bpy.data.lights.new("l", kind)); l.data.energy = e; l.data.color = col; l.location = loc; l.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(l)
        if kind == "AREA": l.data.size = size
        else: l.data.angle = .03
    if sun: lt("SUN", sun, (0, 0, 50), (-.62, .5, -.75), col=(1, .92, .8)); lt("SUN", sun * .18, (0, 0, 50), (.5, -.6, -.4), col=(.75, .85, 1))
    for p, e, z in lamps: lt("AREA", e, p, (0, 0, -1), z, (1, .95, .88))
    def flat(n, c): m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9; return m
    if ground: bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -.005)); g = bpy.context.object; g.name = "ground"; g.data.materials.append(flat("ground", (.16, .14, .12)))
    for p in men:
        old, sk.OBJ = sk.OBJ, []; cyl((0, 0, 0), (0, 0, .85), .16, 10, r2=.2); cyl((0, 0, .85), (0, 0, 1.5), .22, 10, .05, r2=.27); ball((0, 0, 1.66), .14); o = part("man"); sk.OBJ = old; o.location = p; o.data.materials.clear(); o.data.materials.append(flat("man", (.75, .72, .66)))
    c = O.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.clip_start = .05; c.data.clip_end = 900; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 90; return c
def snap(c, fn, cam, to, lens=30, res=(1100, 720), clip=None, t=0):
    s = bpy.context.scene; mk.pose(MO, clip, t); bpy.context.view_layer.update(); cam, to = Vector(cam), Vector(to); c.data.lens = lens; c.location = cam; c.rotation_euler = (to - cam).to_track_quat("-Z", "Y").to_euler(); s.render.resolution_x, s.render.resolution_y = res; s.render.filepath = fn; bpy.ops.render.render(write_still=True)
def show(out, name, motion, outs=(), ins=(), film=(), men=(), lamps=()):
    """outs [(표, 카메라, 볼 곳, 렌즈, 동작, 때)] 바깥 그림, ins 안쪽 그림, film [(동작, 장수, 카메라, 볼 곳, 렌즈, 안쪽인가)]"""
    MO.clear(); MO.update(motion); mk.write(out, name, motion)
    if SIZE > 2048: film = ()                                                             # 동작은 점토색 단계에서 본다
    if outs or any(not f[5] for f in film):
        c = scene(men=men)
        for t_, cam, to, lens, *k in outs: snap(c, f"{out}/{name}_{t_}.jpg", cam, to, lens, clip=k[0] if k else None, t=k[1] if k else 0)
        for cl, n, cam, to, lens, inn in film:
            if not inn: [snap(c, f"{out}/{name}_{cl}_{i}.jpg", cam, to, lens, (760, 560), cl, motion[cl]["length"] * i / (n - 1)) for i in range(n)]
    if ins or any(f[5] for f in film):
        c = scene(1.2, .15, lamps)
        for t_, cam, to, lens, *k in ins: snap(c, f"{out}/{name}_{t_}.jpg", cam, to, lens, clip=k[0] if k else None, t=k[1] if k else 0)
        for cl, n, cam, to, lens, inn in film:
            if inn: [snap(c, f"{out}/{name}_{cl}_{i}.jpg", cam, to, lens, (760, 560), cl, motion[cl]["length"] * i / (n - 1)) for i in range(n)]
    mk.pose(MO, None, 0)

# ---------- 동작 도우미 ----------
def axrot(ax, keys, n=8):
    """임의의 축 둘레 회전을 잘게 나눈 오일러 열쇠로 바꾼다."""
    out, e = [], None; ax = Vector(ax).normalized()
    for (a, u), (b, v) in zip(keys, keys[1:]):
        for i in range(n if u != v else 1):
            k = i / n if u != v else 0; q = Quaternion(ax, math.radians(u + (v - u) * k * k * (3 - 2 * k))); e = q.to_euler("XYZ", e) if e else q.to_euler("XYZ"); out.append((round(a + (b - a) * k, 4), tuple(round(math.degrees(w), 3) for w in e)))
    q = Quaternion(ax, math.radians(keys[-1][1])); e = q.to_euler("XYZ", e) if e else q.to_euler("XYZ"); out.append((keys[-1][0], tuple(round(math.degrees(w), 3) for w in e))); return dict(rot=out, ease="linear")
def R(axis, *k): i = "xyz".index(axis); return dict(rot=[(t, tuple(v if j == i else 0 for j in range(3))) for t, v in k])
def T(axis, *k): i = "xyz".index(axis); return dict(pos=[(t, tuple(v if j == i else 0 for j in range(3))) for t, v in k])
def spin(axis, L, turns): d = R(axis, (0, 0), (L, 360 * turns)); d["ease"] = "linear"; return d
def clip(length, tracks, loop=False, events=()): return dict(length=length, loop=loop, tracks=tracks, events=list(events))

# ---------- 껍데기 ----------
def cut2(p, a, b, c):
    """볼록 다각형에서 a·x + b·y <= c 쪽만 남긴다."""
    out = []; p = ccw(p); d = lambda q: a * q[0] + b * q[1] - c
    for q, r in zip(p, p[1:] + p[:1]):
        if d(q) <= 1e-9: out.append(tuple(q[:2]))
        if d(q) * d(r) < -1e-12: k = d(q) / (d(q) - d(r)); out.append((q[0] + (r[0] - q[0]) * k, q[1] + (r[1] - q[1]) * k))
    return [q for i, q in enumerate(out) if math.dist(q, out[i - 1]) > 1e-4]
def sym(P): return list(P) + [(-y, z) for y, z in P[::-1]]
def grown(P, d, z0=None): q = inset(P, -d); return [(y, max(z, z0) if z0 is not None else z) for y, z in q]
def shell(Po, Pi, x0, x1, m="dark"):
    """단면 바깥선 Po와 안선 Pi 사이를 채운 통(아래가 열림). (y, z)를 +Y 아래에서 위로 넘어 -Y 아래로 적는다."""
    bm = bmesh.new(); V = [[[bm.verts.new((x, y, z)) for y, z in P] for P in (Po, Pi)] for x in (x0, x1)]; n = len(Po); (a, b), (c, d) = V
    for i in range(n - 1): bm.faces.new((a[i], a[i + 1], c[i + 1], c[i])); bm.faces.new((b[i + 1], b[i], d[i], d[i + 1])); bm.faces.new((a[i + 1], a[i], b[i], b[i + 1])); bm.faces.new((c[i], c[i + 1], d[i + 1], d[i]))
    for i in (0, n - 1): bm.faces.new((a[i], c[i], d[i], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return raw(bm, m)
def fac(P, i, x, inside=False):
    """단면의 i번째 변 위의 틀(가로 = X축, 세로 = 변 방향)과 변 길이."""
    a, b = Vector((0, *P[i])), Vector((0, *P[i + 1])); return F((x, a.y, a.z), X if inside else -X, b - a), (b - a).length
def endwall(x, s, P, hole, thick, t=.07, outm="paint", inm="paint2", parts_in=True, zs=(1.45,)):
    """끝벽. hole = (문 반폭, 문 윗높이). 문 둘레의 틀까지."""
    w, h = hole; f = F((x, 0, 0), Y * s, Z); g = F((x - s * thick, 0, 0), -Y * s, Z); L = [cut2(P, 1, 0, -w), cut2(P, -1, 0, -w), cut2(cut2(cut2(P, 1, 0, w), -1, 0, w), 0, -1, -h)]
    n0 = len(sk.OBJ); [f.pan(p, thick, "dark", 0, -thick, True) for p in L if len(p) > 2]; low(n0, .5)
    for p in L:
        if len(p) > 2 and min(max(q[k] for q in p) - min(q[k] for q in p) for k in (0, 1)) > .25:
            sp = [p]
            for z in zs: sp = [c for q in sp for c in (cut2(q, 0, 1, z), cut2(q, 0, -1, -z)) if len(c) > 2]
            for j, c in enumerate(sp):
                if min(max(q[k] for q in c) - min(q[k] for q in c) for k in (0, 1)) < .2: continue
                q = inset(ccw(c), .05); f.pan(q, t + .025 * (j % 2 == 0), outm if j % 2 == 0 else "paint2", .035); f.bolts(inset(q, .1), t + .025 * (j % 2 == 0), .026); a0, a1 = min(q_[0] for q_ in q), max(q_[0] for q_ in q); b0, b1 = min(q_[1] for q_ in q), max(q_[1] for q_ in q)
                if a1 - a0 > 1.2 and b1 - b0 > .8 and j % 2 == 0: m_ = (a0 + a1) / 2; [f.strip((m_ - e * .55, b0 + .25), (m_, b1 - .25), .09, .035, outm, .018, t + .023) for e in (-1, 1)]
            if parts_in:
                for lo_, hi_, m_ in ((-9, 1.3, inm), (1.36, 2.62, "paint"), (2.68, 99, inm)):
                    c = cut2(cut2(p, 0, 1, hi_), 0, -1, -lo_)
                    if len(c) > 2 and min(max(q[k] for q in c) - min(q[k] for q in c) for k in (0, 1)) > .15: g.pan(inset(ccw([(-a, b) for a, b in c]), .04), .04 if m_ == inm else .025, m_, .02)
    return f, g
def jamb(f, w, z0, h, d, thick, m="gun", k=.16):
    """문 둘레의 두꺼운 틀. f 면에서 d만큼 나오고 thick만큼 벽 속으로."""
    for s in (-1, 1): f.rect(*sorted((s * w, s * (w + k))), z0, h + k, thick + d, m, 0, .025, -thick, True)
    f.rect(-w, w, h, h + k, thick + d, m, 0, .025, -thick, True)
def lug(x, y, z):
    """운반 고리: 상자 귀에 붙는 주물."""
    box((x, y, z), (.26, .26, .2), .03, m="gun"); ring((x, y, z + .16), Y, .09, .025, 12, "steel")
def retro(h=.55):
    """낙하 때 쓴 역추진 노즐 한 쌍(원점 = 붙는 자리, +X로 튀어나옴)."""
    poly([(0, -h * .5), (.34, -h * .3), (.42, 0), (.34, h * .5), (0, h * .62)], -.34, .34, .035, m="gun"); g = F((.42, 0, 0), Y, (-.08, 0, h * .5)); g.rect(-.26, .26, .02, h * .44, .03, "paint", .04, .02)
    for y in (-.17, .17): cyl((.2, y, -h * .42), (.26, y, -h * .86), .075, 12, r2=.14, m="dark"); cyl((.2595, y, -h * .855), (.26, y, -h * .862), .115, 12, m="rubber")
HJ = .85                                                                                  # 받침다리 축 높이
def jack():
    """접히는 받침다리(+X 쪽, 축 = (0, 0, HJ))."""
    poly([(-.1, HJ + .12), (.12, HJ + .17), (.98, .66), (1.12, .4), (1.12, .22), (.8, .22), (.72, .42), (-.1, HJ - .22)], -.12, .12, .025, m="gun"); g = F((.12, 0, HJ + .17), Y, (.86, 0, -.36)); g.rect(-.15, .15, .08, .84, .05, "paint", .04, .03); g.bolts([(0, .16), (0, .76)], .05, .024)
    cyl((.96, 0, .06), (.96, 0, .4), .075, 12, .01, m="steel"); loft([(0, octa(.27, .08)), (.05, octa(.27, .08)), (.12, octa(.12, .04))], "dark", M=mv(.96, 0, 0)); cyl((0, -.17, HJ), (0, .17, HJ), .075, 12, .012, m="steel"); F((1.12, 0, .22), Y, Z).hazard(-.1, .1, .01, .17, 2, 0)
def jacks(L):
    """L [(x, y, 방향각)] → 부품 목록, 축, 접는 회전. 벽 쪽 받침쇠는 앞 부품에 미리 붙여 둔다(jackbase)."""
    P, piv, ax = [], {}, {}
    for k, (x, y, a) in enumerate(L):
        M = mv(x, y, 0) @ rz(a); n = f"Jack_{k + 1}"
        if k == 0: jack(); xf(0, M); M0 = M; P.append(part(n))
        else: P.append(twin(n, P[0], M @ M0.inverted()))
        piv[n] = tuple(M @ Vector((0, 0, HJ))); ax[n] = (M.to_3x3() @ Vector((0, -1, 0))).normalized()
    return P, piv, ax
def jackbase(L, d=.0):
    for x, y, a in L[:1]:
        n0 = len(sk.OBJ); [poly([(-.2 - d, HJ - .4), (.02, HJ - .25), (.12, HJ), (.02, HJ + .28), (-.2 - d, HJ + .42)], *sorted((s * .16, s * .22)), .012, m="dark") for s in (-1, 1)]; M0 = mv(x, y, 0) @ rz(a); xf(n0, M0)
    rep(n0, [mv(x, y, 0) @ rz(a) @ M0.inverted() for x, y, a in L[1:]])
def jackdrop(ax, t0=0, gap=.18, up=94): return {n: axrot(a, ([(0, up)] if t0 + gap * i > 0 else []) + [(t0 + gap * i, up), (t0 + gap * i + .75, -3), (t0 + gap * i + .95, 1.5), (t0 + gap * i + 1.1, 0)], 5) for i, (n, a) in enumerate(ax.items())}
def fanwheel(r, n=7, hub=.22, m="shell", tilt=.35):
    """Z축 팬(원점 가운데)."""
    for k in range(n):
        n0 = len(sk.OBJ); bm = bmesh.new(); w, t = r * .3, .02; q = [(r * hub * .8, -w * .45, w * tilt * .6), (r * .97, -w, w * tilt), (r * .97, w * .7, -w * tilt), (r * hub * .8, w * .45, -w * tilt * .6)]; v = [bm.verts.new(p) for p in q] + [bm.verts.new((a, b, c - t)) for a, b, c in q]
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)): bm.faces.new([v[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m); xf(n0, rz(360 / n * k)); (k == 0) and rep(n0, [rz(360 / n * j) for j in range(1, n)])
        if k == 0: break
    cyl((0, 0, -r * .12), (0, 0, r * .1), r * hub, 14, .012, r * hub * .8, m="dark")
def pad(P): return [Vector(p) for p in P]
def go(name, out, parts, piv, par, motion, pts, **k): finish(name, parts, out, piv, par, None, SIZE, 1, points=pts); show(out, name, motion, **k)

# ---------- 막사 ----------
def bld_barracks(out, name):
    """접이식 주름 막사: 갈비뼈 여섯 사이에 장갑판. 안에 2층 침대 열여섯, 사물함, 탁자."""
    PO = sym([(3.3, .2), (3.3, 1.35), (2.7, 2.95), (1.3, 3.75)]); PI = sym([(2.98, .2), (2.98, 1.42), (2.44, 2.76), (1.15, 3.42)]); BX = [mv(2 * k, 0, 0) for k in range(1, 5)]
    n0 = len(sk.OBJ); shell(PO, PI, -5, 5); box((0, 0, .1), (10.1, 6.5, .2), 0, m="dark"); low(n0, .35)
    # 바깥 한 칸
    n0 = len(sk.OBJ); f, H = fac(PO, 0, -4); f.rect(-.84, .84, .06, H - .04, .09, "paint", .1, .045); f.strip((-.62, .26), (-.1, H - .24), .07, .04, "paint", .02, .088); f.strip((-.1, H - .24), (.42, .26), .07, .04, "paint", .02, .088); f.bolts([(a, b) for a in (-.74, .74) for b in (.16, H - .14)], .09)
    f, H = fac(PO, 1, -4); f.rect(-.84, .84, .05, .42, .08, "paint2", .05, .035); f.rect(-.84, .84, 1.12, H - .04, .08, "paint2", .06, .035); f.rect(-.84, -.62, .46, 1.08, .08, "gun", .03, .03); f.rect(.62, .84, .46, 1.08, .08, "gun", .03, .03); f.rect(-.62, .62, .46, 1.08, .02, "rubber", 0, 0); f.rect(-.5, .5, .72, .79, .008, "EmitWhite", 0, 0, .02); [f.rect(-.62, .62, .5 + .2 * k, .62 + .2 * k + (.02 if k else 0), .09, "gun", 0, .03, .0) for k in (0, 2)]; [f.rect(a - .03, a + .03, .46, 1.08, .075, "dark", 0, .01, .0) for a in (-.3, .3)]; f.bolts([(a, b) for a in (-.73, .73) for b in (.55, .99, 1.22, H - .15)], .08, .022)
    f, H = fac(PO, 2, -4); f.rect(-.84, .84, .04, H - .04, .07, "shell", .08, .03); f.louv(-.5, .5, .5, 1.05, 5, .07, .03); f.bolts([(a, b) for a in (-.73, .73) for b in (.15, H - .15)], .07); rep(n0, [SY])
    f, H = fac(PO, 3, -4); f.rect(-.84, .84, .05, .82, .06, "paint", .08, .03); f.rect(-.84, .84, H - .82, H - .05, .06, "paint", .08, .03); f.rect(-.84, .84, .86, H - .86, .16, "gun", .06, .04); [f.rect(a - .3, a + .3, .98, H - .98, .03, "dark", .04, .015, .16) for a in (-.42, .42)]; xf(n0, mv(4, 0, 0)); rep(n0, [mv(d, 0, 0) for d in (-4, -2, 2, 4)])      # 굽는 칸은 옆에 붙는 것이 없는 가운데 칸(그늘 얼룩이 번지지 않게)
    # 갈비뼈
    n0 = len(sk.OBJ); shell(grown(PO, .17, 0), PO, -5.15, -4.85, "gun")
    for i in range(3): f, H = fac(grown(PO, .17, 0), i, -5); f.rect(-.09, .09, .12, H - .12, .03, "dark", .02, .012); f.bolts([(0, .22), (0, H - .22)], .03, .03); rep(len(sk.OBJ) - 2, [SY])
    rep(n0, [mv(2 * k, 0, 0) for k in range(1, 6)]); n0 = len(sk.OBJ); lug(-5, 2.05, 3.62); rep(n0, QUAD)
    n0 = len(sk.OBJ); retro(); xf(n0, mv(-4, 3.4, 2.05) @ rz(90)); rep(n0, QUAD)
    # 안쪽 한 칸: 바닥판, 벽판, 등
    n0 = len(sk.OBJ); t = top(.2)
    for a in (0, 1): t.rect(-4.96 + .98 * a, -4.02 + .98 * a, .02, 1.15, .02, "gun", .04, .01); [t.strip((-4.86 + .98 * a + .15 * k, .2), (-4.76 + .98 * a + .15 * k, .3), .03, .006, "steel", .002, .02) for k in range(5)]; t.rect(-4.96 + .98 * a, -4.02 + .98 * a, 1.19, 2.9, .02, "dark", .04, .01)
    f, H = fac(PI, 0, -4, True); f.rect(-.93, .93, .08, H - .06, .04, "paint2", .06, .02); f, H = fac(PI, 1, -4, True); f.rect(-.93, .93, .05, H - .05, .035, "paint", .08, .02); f.rect(-.55, .55, .5, .98, .03, "gun", .05, .015, .03); f.lamp(-.4, .4, .84, .89, .06, "EmitWhite", .015); f, H = fac(PI, 2, -4, True); f.rect(-.93, .93, .05, H - .05, .035, "paint2", .06, .02); rep(n0, [SY])
    f, H = fac(PI, 3, -4, True); f.rect(-.93, .93, .05, H - .05, .03, "gun", .05, .015); f.lamp(-.75, .75, H / 2 - .1, H / 2 + .1, .03, "EmitWhite", .05); cyl((-5, .75, 3.3), (-3, .75, 3.3), .07, 10, m="steel"); cyl((-5, .92, 3.31), (-3, .92, 3.31), .045, 8, m="copper"); rep(n0, BX)
    n0 = len(sk.OBJ); shell(PI, grown(PI, -.09), -5.06, -4.94, "gun"); rep(n0, [mv(2 * k, 0, 0) for k in range(1, 6)])
    # 침대: 2층
    n0 = len(sk.OBJ); y0, y1 = 1.95, 2.86
    for z in (.62, 1.62):
        box((-4, (y0 + y1) / 2, z), (1.86, y1 - y0, .09), .015, m="gun"); box((-4, (y0 + y1) / 2, z + .1), (1.78, y1 - y0 - .1, .13), .04, m="fabric"); box((-3.72, (y0 + y1) / 2 - .01, z + .13), (1.2, y1 - y0 - .06, .12), .05, m="blanket"); box((-4.66, (y0 + y1) / 2, z + .2), (.34, .6, .11), .045, m="pillow"); box((-4, y0 - .01, z + .02), (1.86, .04, .16), .012, m="paint")
    for x in (-4.95, -3.05): [box((x, y, 1.06), (.07, .07, 1.72), .012, m="gun") for y in (y0 + .02, y1 - .06)]
    cyl((-3.14, y0 - .05, .3), (-3.14, y0 - .05, 2.0), .02, 8, m="steel"); cyl((-3.44, y0 - .05, .3), (-3.44, y0 - .05, 2.0), .02, 8, m="steel"); [cyl((-3.14, y0 - .05, z), (-3.44, y0 - .05, z), .015, 6, m="steel") for z in (.5, .8, 1.1, 1.4)]; box((-4.3, 2.4, .38), (.8, .7, .3), .03, m="shell"); box((-4.3, 2.04, .38), (.2, .02, .06), .006, m="dark"); rep(n0, [SY]); rep(n0, BX[:3])
    # 문 쪽 칸: 사물함, 탁자
    n0 = len(sk.OBJ)
    for k in range(3): x = 3.42 + .56 * k; box((x, 2.62, 1.18), (.53, .6, 1.95), .02, m="gun"); f = F((x, 2.32, .2), X, Z); f.rect(-.23, .23, .06, 1.9, .03, "paint", .04, .015); f.louv(-.12, .12, 1.45, 1.7, 3, .03, .01); f.grab(.15, .95, .2, .03, True, .012); rep(n0, [mv(.56, 0, 0), mv(1.12, 0, 0)]); break
    n0 = len(sk.OBJ); box((4.0, -2.35, .95), (1.5, .85, .06), .015, m="gun"); [box((x, -2.35, .56), (.08, .7, .74), .012, m="dark") for x in (3.4, 4.6)]; box((4.0, -2.75, 1.5), (1.0, .06, .55), .02, m="dark"); F((4, -2.72, 1.5), -X, Z).rect(-.44, .44, -.22, .22, .006, "EmitCoil", .02, 0); box((3.75, -2.3, 1.0), (.4, .26, .05), .012, m="paint2"); cyl((4.4, -2.2, .98), (4.4, -2.2, 1.1), .045, 10, m="steel"); cyl((4.0, -1.62, .2), (4.0, -1.62, .62), .05, 10, m="steel"); cyl((4.0, -1.62, .62), (4.0, -1.62, .7), .2, 14, .015, m="fabric")
    # 끝벽: 앞문, 뒤 공조기
    f, g = endwall(5.0, 1, inset(ccw(PO), .02), (.8, 2.6), .22); jamb(f, .8, .2, 2.6, .1, .24); f, g = endwall(-5.0, -1, inset(ccw(PO), .02), (.0001, 5), .22)
    f = F((5, 0, 0), Y, Z); f.rect(-1.0, 2.65, 2.74, 3.02, .3, "gun", .04, .04); f.rect(-.95, 2.6, .1, .24, .22, "gun", .02, .02); f.lamp(-.45, .45, 2.86, 2.91, .3, "EmitWhite", .02); box((5.5, 0, 3.16), (1.15, 2.3, .1), .03, m="paint"); [poly([(5.05, 3.1), (5.95, 3.1), (5.05, 2.75)], *sorted((s * 1.05, s * 1.12)), .01, m="dark") for s in (-1, 1)]; F((6.08, 0, 3.16), Y, Z).hazard(-1.1, 1.1, -.045, .045, 12, 0)
    f.rect(-1.45, -1.1, 1.25, 1.75, .12, "gun", .04, .02, .06); f.lamp(-1.38, -1.17, 1.6, 1.65, .18, t=.01); f.rect(-1.38, -1.17, 1.32, 1.54, .01, "rubber", .01, 0, .18); box((5.35, 0, .12), (.72, 2.1, .16), .02, m="gun"); top(.2).rect(5.03, 5.68, -.95, .95, .012, "dark", .04, .006)
    r = F((-5, 0, 0), -Y, Z); r.rect(-1.5, 1.5, .5, 2.7, .55, "gun", .15, .06); r.rect(-1.4, -.15, .65, 1.1, .05, "paint", .05, .03, .55); r.rect(.15, 1.4, .65, 1.1, .05, "paint", .05, .03, .55); r.louv(.2, 1.3, 1.3, 2.5, 8, .55, .04); hose([(-5.4, 1.3, .9), (-5.8, 1.7, .7), (-5.6, 2.3, .4), (-5.1, 2.4, .35)], .07); hose([(-5.4, 1.4, 1.4), (-5.7, 2.0, 1.3), (-5.5, 2.6, .8), (-5.1, 2.7, .7)], .045)
    n0 = len(sk.OBJ); loft([(0, ngon(.62, 20)), (.12, ngon(.62, 20)), (.12, ngon(.52, 20)), (.0, ngon(.52, 20))], "dark", (0, 0)); loft([(.0, ngon(.53, 16)), (.002, ngon(.5, 16))], "rubber"); [box((0, 0, .1), (1.1, .035, .03), .006, (0, 0, a), m="steel") for a in (0, pi / 2)]; xf(n0, mv(-5.55, .72, 1.9) @ ry(-90))
    JL = [(-4, -3.42, -90), (4, -3.42, -90), (-4, 3.42, 90), (4, 3.42, 90)]; jackbase(JL); body = part("Barracks")
    d = F((5.12, 0, 0), Y, Z); d.rect(-.92, .92, .21, 2.72, .12, "dark", .05, .02, 0, True); d.pan([(-.86, .3), (.86, .3), (.86, 1.0), (.5, 1.3), (-.86, 1.3)], .07, "paint", .03, .12); d.pan([(-.86, 1.38), (.46, 1.38), (.86, 1.06), (.86, 2.66), (-.86, 2.66)], .07, "paint2", .03, .12); d.rect(-.3, .3, 1.95, 2.3, .03, "gun", .05, .015, .19); d.rect(-.24, .24, 2.0, 2.25, .006, "Glass", .03, 0, .22); d.hazard(-.8, .8, .36, .46, 9, .19); F((5.12, 0, 0), -Y, Z).rect(-.8, .8, .35, 2.6, .03, "paint2", .06, .015); door = part("Door")
    cyl((5.3, .1, 1.62), (5.38, .1, 1.62), .2, 16, .015, m="gun"); box((5.42, .1, 1.62), (.05, .5, .09), .015, m="steel"); box((5.42, .1, 1.62), (.07, .12, .12), .015, m="dark"); lock = part("Lock")
    prism([(-.95, .02), (.95, .02), (.95, .18), (-.95, .18)], 5.72, 5.8, "gun", .01); poly([(5.74, .19), (6.55, .035), (6.55, .0), (5.74, .1)], -.95, .95, .008, m="gun"); g = F((5.78, 0, .185), Y, (.77, 0, -.15)); [g.rect(-.85, .85, .06 + .15 * k, .12 + .15 * k, .015, "steel", 0, .004) for k in range(5)]; ramp = part("Ramp")
    fanwheel(.48, 7); xf(0, mv(-5.6, .72, 1.9) @ ry(-90)); fan = part("Fan"); J, piv, ax = jacks(JL)
    piv.update(Door=(5.12, 0, .2), Lock=(5.3, .1, 1.62), Ramp=(5.74, 0, .12), Fan=(-5.6, .72, 1.9))
    M = dict(Idle=clip(4, dict(Fan=spin("x", 4, 3)), True), Open=clip(1.9, dict(Lock=R("x", (0, 0), (.45, 100), (.55, 90)), Door=dict(pos=[(0, (0, 0, 0)), (.55, (0, 0, 0)), (.75, (.05, 0, 0)), (1.65, (.05, 1.76, 0)), (1.8, (.05, 1.72, 0)), (1.9, (.05, 1.73, 0))])), events=[(.5, "beep"), (.6, "steam"), (1.65, "thud")]),
             Deploy=clip(3.4, {**jackdrop(ax, .1), "Ramp": R("y", (0, -100), (1.7, -100), (2.6, 4), (2.85, -2), (3.0, 0)), "Fan": R("x", (0, 0), (2.2, 0), (3.4, 360))}, events=[(.85, "thud"), (1.4, "thud"), (2.6, "thud"), (.1, "steam")]))
    go(name, out, [body, door, lock, ramp, fan, *J], piv, dict(Lock="Door"), M, dict(Use=(6.2, -.6, 0), Door=(6.4, 0, 0), In=(3.8, 0, .22), Fx=(5.3, 0, .4)), men=[(7.2, -1.2, 0)],
       outs=[("front", (15, -12, 6), (0, 0, 1.6), 34), ("rear", (-15, -9, 7), (0, 0, 1.6), 34), ("open", (11, -3.5, 1.8), (4.5, .4, 1.6), 30, "Open", 1.9)], ins=[("in1", (4.6, .3, 1.85), (-3, -.1, 1.5), 20), ("in2", (-4.4, 0, 1.85), (4, 0, 1.5), 20, "Open", 1.9)], lamps=[((x, 0, 3.2), 45, .8) for x in (-4, 0, 4)], film=[("Deploy", 4, (15, -12, 6), (0, 0, 1.6), 34, False)])

# ---------- 정비 격납고 ----------
def bld_workshop(out, name):
    """안팎으로 접혀 올라가는 두 단 문, 천장 크레인(다리·대차·갈고리), 작업대와 승강대."""
    PO = sym([(6, .12), (6, 3.3), (4.7, 5.9), (2.2, 7.1)]); PI = sym([(5.62, .12), (5.62, 3.22), (4.45, 5.6), (2.05, 6.72)]); B = 3.5; x0 = -7 + B / 2; BX = [mv(B * k, 0, 0) for k in range(1, 4)]; w = B / 2 - .3
    n0 = len(sk.OBJ); shell(PO, PI, -7, 7); box((0, 0, .06), (14.2, 12, .12), 0, m="dark"); low(n0, .3)
    n0 = len(sk.OBJ); f, H = fac(PO, 0, x0); f.rect(-w, w, .1, 1.5, .14, "paint", .16, .06); f.strip((-w + .25, .35), (0, 1.25), .13, .05, "paint", .025, .138); f.strip((0, 1.25), (w - .25, .35), .13, .05, "paint", .025, .138); f.bolts([(a, b) for a in (-w + .16, w - .16) for b in (.27, 1.33)], .14, .036)
    f.rect(-w, -.1, 1.58, H - .06, .1, "paint2", .1, .04); f.louv(.12, w - .08, 1.72, H - .2, 7, 0, .08); f.bolts([(a, b) for a in (-w + .13, -.24) for b in (1.72, H - .2)], .1, .03)
    f, H = fac(PO, 1, x0); f.rect(-w, w, .06, .95, .1, "paint", .1, .045); f.rect(-w, w, 1.75, H - .06, .1, "paint", .1, .045); f.rect(-w, w, 1.0, 1.7, .03, "rubber", 0, 0); [f.rect(a - .06, a + .06, 1.0, 1.7, .12, "gun", 0, .025) for a in np.linspace(-w + .06, w - .06, 5)]; f.rect(-w, w, 1.31, 1.39, .04, "EmitWhite", 0, 0); f.bolts([(a, b) for a in (-w + .14, w - .14) for b in (.2, H - .2)], .1, .032)
    f, H = fac(PO, 2, x0); f.rect(-w, -.05, .06, H - .06, .09, "shell", .1, .04); f.rect(.05, w, .06, H - .06, .09, "shell", .1, .04); rep(n0, [SY])
    f, H = fac(PO, 3, x0); [f.rect(-w, w, *e, .08, "paint2", .1, .04) for e in ((.06, 1.2), (H - 1.2, H - .06))]; f.rect(-w, w, 1.3, H - 1.3, .5, "gun", .08, .08); [f.rect(a - .6, a + .6, 1.42, H - 1.42, .05, "dark", .08, .025, .5) for a in (-.7, .7)]
    for s in (-1, 1): F((x0, s * .9, 7.13), X * -s, Z).louv(-w + .1, w - .1, .08, .36, 3, 0, .02)
    xf(n0, mv(B, 0, 0)); rep(n0, [mv(B * k, 0, 0) for k in (-1, 1, 2)])
    # 갈비뼈
    G = grown(PO, .24, 0); n0 = len(sk.OBJ); shell(G, PO, -7.22, -6.78, "gun")
    for i in range(3): n1 = len(sk.OBJ); f, H = fac(G, i, -7); f.rect(-.13, .13, .3, H - .25, .05, "dark" if i else "paint", .04, .02); f.bolts([(0, .45), (0, H - .4)], .05, .045); rep(n1, [SY])
    rep(n0, [mv(B * k, 0, 0) for k in range(1, 5)]); n0 = len(sk.OBJ); lug(-7, 3.4, 6.75); rep(n0, QUAD); n0 = len(sk.OBJ); retro(.8); xf(n0, mv(-5.25, 5.55, 4.5) @ rz(90)); rep(n0, QUAD)
    # 안쪽 한 칸
    n0 = len(sk.OBJ); t = top(.12); a0 = x0 - B / 2
    for i in range(2):
        for j in range(3): t.rect(a0 + .03 + B / 2 * i, a0 - .03 + B / 2 * (i + 1), .03 + 1.86 * j, 1.83 + 1.86 * j, .03, "gun" if (i + j) % 2 else "dark", .06, .01)
    f, H = fac(PI, 0, x0, True); f.rect(-w - .1, -.04, .1, 1.5, .06, "paint2", .1, .03); f.rect(.04, w + .1, .1, 1.5, .06, "paint2", .1, .03); f.rect(-w - .1, w + .1, 1.6, H - .08, .05, "paint", .1, .025); f.rect(-.5, .5, 1.95, 2.6, .05, "gun", .06, .02, .05)
    f, H = fac(PI, 1, x0, True); f.rect(-w - .1, w + .1, .1, .95, .04, "paint2", .08, .02); f.rect(-w - .1, w + .1, 1.75, H - .08, .04, "paint2", .08, .02); f.lamp(-1.1, 1.1, 1.24, 1.44, .02, "EmitWhite", .08); f, H = fac(PI, 2, x0, True); f.rect(-w - .1, w + .1, .1, H - .08, .04, "paint", .08, .02); cyl((x0 - B / 2, 5.45, 3.0), (x0 + B / 2, 5.45, 3.0), .07, 10, m="copper"); cyl((x0 - B / 2, 5.42, 2.8), (x0 + B / 2, 5.42, 2.8), .045, 8, m="steel")
    # 크레인 레일과 받침
    box((x0, 4.5, 4.42), (B, .16, .2), .01, m="steel"); box((x0, 4.5, 4.3), (B, .34, .06), .01, m="gun"); rep(n0, [SY]); f, H = fac(PI, 3, x0, True); f.rect(-w - .1, w + .1, .1, H - .1, .04, "gun", .08, .02); f.lamp(-1.2, 1.2, H / 2 - .16, H / 2 + .16, .04, "EmitWhite", .08); rep(n0, BX)
    n0 = len(sk.OBJ); shell(PI, grown(PI, -.2), -7.02, -6.8, "gun"); prism([(4.3, 4.27), (4.72, 4.27), (5.35, 3.4), (5.5, 2.9), (5.62, 2.9), (5.62, 3.4), (4.9, 4.75), (4.72, 4.75), (4.72, 4.27)][:4] + [(5.62, 2.9), (5.62, 3.4), (4.95, 4.7), (4.66, 4.7), (4.66, 4.27)], -7.0, -6.82, "gun", .012); rep(n0, []); q = _rid(sk.OBJ[-1]); rep(len(sk.OBJ) - 1, [SY]); rep(n0, [mv(B * k, 0, 0) for k in range(1, 4)] + [mv(13.82, 0, 0)])
    # 작업대, 공구 걸이, 선반
    n0 = len(sk.OBJ); x = -1.75; box((x, 5.05, .98), (3.0, .95, .08), .015, m="steel"); box((x, 5.1, .5), (2.9, .75, .72), .03, m="gun"); f = F((x, 4.72, .15), X, Z); [f.rect(-1.4 + .94 * k, -1.4 + .94 * k + .88, .06, .32, .03, "paint", .03, .012) or f.rect(-1.4 + .94 * k, -1.4 + .94 * k + .88, .37, .66, .03, "paint", .03, .012) or f.grab(-.96 + .94 * k, .56, .3, .03) for k in range(3)]
    f = F((x, 5.5, 1.1), X, Z); f.rect(-1.4, 1.4, .1, 1.2, .05, "dark", .05, .02); [f.rect(-1.2 + .3 * k, -1.13 + .3 * k, .3 + .1 * (k % 3), .95, .06, ("steel", "gun", "orange")[k % 3], .01, .012, .05) for k in range(6)]; [f.rect(-1.25 + .3 * k, -1.08 + .3 * k, .9, 1.02, .07, "steel", .03, .012, .05) for k in range(6)]; f.lamp(-1.3, 1.3, 1.28, 1.33, .05, "EmitWhite", .08); box((x + .9, 5.0, 1.15), (.34, .3, .26), .04, m="paint"); cyl((x + .9, 4.7, 1.16), (x + .9, 5.1, 1.16), .05, 10, m="steel"); box((x - .6, 5.0, 1.06), (.7, .4, .08), .015, m="shell")
    n0 = len(sk.OBJ); x = 1.75
    for z in (.35, 1.15, 1.95): box((x, -5.15, z), (3.0, .75, .07), .01, m="gun")
    [box((x + a, -5.15 + b, 1.25), (.09, .09, 2.3), 0, m="paint") for a in (-1.45, 0, 1.45) for b in (-.33, .33)]; n1 = len(sk.OBJ); box((x - 1.05, -5.15, .62), (.62, .6, .44), .04, m="shell"); F((x - 1.05, -4.85, .4), -X, Z).rect(-.2, .2, .1, .3, .02, "dark", .03, .01); rep(n1, [mv(.72, 0, 0), mv(1.5, 0, .8), mv(2.15, 0, .8), mv(0, 0, 1.6), mv(1.45, 0, 1.6)]); cyl((x + .65, -5.15, .58), (x + 1.35, -5.15, .58), .2, 14, .02, m="orange"); rep(n0, [mv(-3.5, 0, 0)])
    # 승강대
    t = top(.15); n0 = len(sk.OBJ); t.rect(-3.2, 3.2, 2.0, 2.24, .02, "gun", .02, .008); t.hazard(-3.1, 3.1, 2.06, 2.18, 22, .02); rep(n0, [SY]); n0 = len(sk.OBJ); t.rect(-.6, .6, -1.9, 1.9, .12, "paint", .1, .03); [t.strip((-.45 + .3 * k, -1.7), (-.45 + .3 * k, 1.7), .07, .012, "steel", 0, .12) for k in range(4)]; xf(n0, mv(-1.6, 0, 0)); rep(n0, [mv(3.2, 0, 0)])
    # 앞벽과 뒷벽
    C = inset(ccw(PO), .02); f, g = endwall(7.0, 1, C, (4.0, 5.55), .3, .1, zs=(1.7, 3.6)); jamb(f, 4.0, .12, 5.55, .06, .34, k=.24); f.rect(-4.3, 4.3, 5.98, 6.5, .55, "gun", .08, .06); [f.rect(-4.2 + 2.12 * k, -4.2 + 2.12 * k + 2.04, 6.04, 6.44, .06, "paint" if k % 3 else "paint2", .06, .03, .55) for k in range(4)]; [f.lamp(a - .5, a + .5, 5.82, 5.9, .12, "EmitWhite", .08) for a in (-2.4, 0, 2.4)]
    for s in (-1, 1): box((7.42, s * 4.2, 2.8), (.5, .16, 5.6), .02, m="gun"); F((7.67, s * 4.2, 0), Y, Z).hazard(-.07, .07, .3, 2.0, 1, 0); box((7.6, s * 4.55, .5), (.34, .34, 1.0), .05, m="hazard"); box((7.6, s * 4.55, .06), (.5, .5, .12), .03, m="dark")
    f.rect(4.65, 5.05, 1.1, 1.7, .16, "gun", .04, .025, .1); f.lamp(4.73, 4.97, 1.52, 1.58, .26, t=.01); [f.bolts([(4.76 + .16 * k, 1.27)], .26, .05, "orange" if k else "steel") for k in range(2)]
    f, g = endwall(-7.0, -1, C, (.0001, 9), .3, .1, zs=(1.7, 3.6)); f.rect(-3.4, 3.4, .5, 1.5, .5, "gun", .12, .05); [f.rect(-3.2 + 1.65 * k, -1.7 + 1.65 * k, .62, 1.38, .05, "paint", .06, .03, .5) for k in range(4)]; [cyl((-7.4, s * 2.2, 1.5), (-7.4, s * 2.2, 5.4), .22, 14, m="gun") for s in (-1, 1)]; [cyl((-7.4, s * 2.2, z), (-7.4, s * 2.2, z + .14), .28, 14, .02, m="dark") for s in (-1, 1) for z in (1.9, 3.4, 4.9)]; [cyl((-7.4, s * 2.2, 5.4), (-7.9, s * 2.2, 5.85), .22, 14, .0, .3, m="dark") for s in (-1, 1)]; F((-7, 0, 0), -Y, Z).louv(-1.4, 1.4, 2.4, 3.9, 9, .1, .08)
    JL = [(-3.5, -6.24, -90), (3.5, -6.24, -90), (-3.5, 6.24, 90), (3.5, 6.24, 90)]; jackbase(JL); body = part("Workshop")
    # 두 단 문. 축은 안쪽 면에 있어 접혀도 뚫지 않는다
    L = 2.7; zt = 5.54; xd = 7.1
    def leaf(z0, z1, low_):
        f = F((xd, 0, z0), Y, Z); H = z1 - z0; f.rect(-3.98, 3.98, .015, H - .015, .1, "dark", .03, .015, 0, True); n0 = len(sk.OBJ); f.rect(-3.92, -2.0, .07, H - .07, .08, "paint" if low_ else "paint2", .12, .04, .1); f.strip((-3.7, .3), (-2.96, H - .3), .12, .04, "paint", .02, .178); f.strip((-2.96, H - .3), (-2.2, .3), .12, .04, "paint", .02, .178); f.bolts([(a, b) for a in (-3.78, -2.14) for b in (.22, H - .22)], .18, .034); rep(n0, [mv(0, 1.97, 0), mv(0, 3.94, 0), mv(0, 5.91, 0)])
        [cyl((xd, a - .22, H + z0), (xd, a + .22, H + z0), .06, 10, m="steel") for a in (-3, -1, 1, 3)]; F((xd, 0, z0), -Y, Z).rect(-3.9, 3.9, .1, H - .1, .02, "paint2", .06, .01)
        if low_: f.hazard(-3.9, 3.9, .1, .28, 26, .19); [f.rect(s * 1.0 - .35, s * 1.0 + .35, 1.75, 2.05, .02, "Glass", .05, 0, .182) for s in (-3, -1, 1, 3)]
    leaf(zt - L, zt, False); up = part("Door_Up"); leaf(.14, zt - L, True); lo = part("Door_Low"); box((xd + .3, -3.4, .55), (.2, .16, .8), .02, m="steel"); box((xd + .32, -3.4, .8), (.22, .34, .3), .03, m="dark"); pin = part("Pin_L"); pr = twin("Pin_R", pin, SY)
    # 크레인
    for x in (-.55, .55): box((x, 0, 5.02), (.26, 8.6, .52), .03, m="paint"); [F((x + .13 * (1 if x > 0 else -1), s * 2, 5.02), Y * (1 if x > 0 else -1), Z).hazard(-.6, .6, -.12, .12, 6, 0) for s in (-1, 1)]; box((x, 0, 5.3), (.12, 8.6, .05), .006, m="steel")
    n0 = len(sk.OBJ); box((0, 4.5, 4.75), (2.1, .3, .4), .04, m="gun"); [cyl((x, 4.4, 4.62), (x, 4.6, 4.62), .13, 14, .01, m="steel") for x in (-.75, .75)]; box((.95, 4.2, 4.95), (.3, .5, .3), .03, m="dark"); rep(n0, [SY]); bridge = part("Bridge")
    box((0, 0, 5.4), (1.5, 1.0, .1), .02, m="gun"); [cyl((x, y - .07, 5.38), (x, y + .07, 5.38), .09, 12, m="steel") for x in (-.55, .55) for y in (-.4, .4)]; cyl((0, -.36, 5.22), (0, .36, 5.22), .24, 18, .02, m="steel"); [cyl((0, s * .4, 5.22), (0, s * .46, 5.22), .32, 16, .01, m="dark") for s in (-1, 1)]; box((0, .72, 5.24), (.4, .42, .4), .04, m="shell"); box((.0, -.62, 5.2), (.36, .24, .34), .03, m="dark"); trol = part("Trolley")
    [cyl((0, y, 3.42), (0, y, 5.1), .016, 6, m="steel") for y in (-.12, .12)]; cab = part("Cable")
    box((0, 0, 3.3), (.3, .42, .36), .05, m="hazard"); cyl((0, -.24, 3.34), (0, .24, 3.34), .1, 12, m="steel"); cyl((0, 0, 3.0), (0, 0, 3.14), .06, 10, m="steel"); ring((0, 0, 2.9), Y, .12, .035, 14, "steel"); [cyl((0, 0, 2.82), (s * .62, 0, 2.36), .014, 6, m="steel") for s in (-1, 1)]
    cyl((-.75, 0, 2.0), (.75, 0, 2.0), .36, 16, .03, m="shell"); cyl((-.9, 0, 2.0), (-.75, 0, 2.0), .26, 16, .02, m="dark"); cyl((.75, 0, 2.0), (1.05, 0, 2.0), .3, 16, .01, .22, m="gun"); cyl((1.045, 0, 2.0), (1.055, 0, 2.0), .17, 16, m="EmitCoil"); [cyl((x, 0, 2.0), (x + .1, 0, 2.0), .4, 16, .015, m="gun") for x in (-.6, -.1, .42)]; hook = part("Hook")
    n0 = len(sk.OBJ); cyl((7.4, 0, 6.5), (7.4, 0, 6.58), .16, 14, m="dark"); body2 = part("BeaconBase"); cyl((7.4, 0, 6.58), (7.4, 0, 6.74), .08, 12, m="EmitAmber"); box((7.33, 0, 6.66), (.04, .2, .16), .005, m="dark"); cyl((7.4, 0, 6.74), (7.4, 0, 6.78), .12, 12, .01, m="dark"); bea = part("Beacon"); J, piv, ax = jacks(JL)
    piv.update(Door_Up=(xd, 0, zt), Door_Low=(xd, 0, zt - L), Pin_L=(xd, -3.4, .5), Pin_R=(xd, 3.4, .5), Bridge=(0, 0, 4.6), Trolley=(0, 0, 5.3), Cable=(0, 0, 5.1), Hook=(0, 0, 3.4), Beacon=(7.4, 0, 6.6))
    k0 = [(0, 0), (.7, 0), (3.6, 1), (3.85, .965), (4.1, .98), (4.2, .975)]; C1 = lambda k: 1 + k / 1.68
    hk = [(0, 0), (3, 0), (4.6, 1.15), (5.4, 1.15), (7, 0), (14, 0)]; dn = lambda s: [(t, (0, 0, -v * s)) for t, v in hk]
    M = dict(Open=clip(4.2, dict(Pin_L=T("z", (0, 0), (.45, .3)), Pin_R=T("z", (0, 0), (.15, 0), (.6, .3)), Door_Up=R("y", *[(t, -80 * v) for t, v in k0]), Door_Low=R("y", *[(t, 160 * v) for t, v in k0]), Beacon=spin("z", 4.2, 4)), events=[(0, "beep"), (.6, "thud"), (3.6, "thud")]),
             Work=clip(14, dict(Bridge=T("x", (0, 0), (3, -3.6), (7, -3.6), (10.5, 3.2), (12, 3.2), (14, 0)), Trolley=T("y", (0, 0), (.6, 0), (3, 2.2), (7, 2.2), (10, -1.8), (12, -1.8), (14, 0)), Hook=dict(pos=dn(1), rot=[(0, (0, 0, 0)), (1.5, (3, 0, 0)), (3.2, (-3, 0, 0)), (4.4, (0, 0, 0)), (7.6, (0, 0, 0)), (9, (-3, 0, 0)), (10.6, (3, 0, 0)), (12, (0, 0, 0)), (14, (0, 0, 0))]), Cable=dict(scale=[(t, (1, 1, C1(v))) for t, v in hk])), True, [(4.6, "thud"), (10.5, "beep")]),
             Deploy=clip(1.9, jackdrop(ax, .1), events=[(.85, "thud"), (1.2, "thud"), (.1, "steam")]))
    go(name, out, [body, body2, up, lo, pin, pr, bridge, trol, cab, hook, bea, *J], piv, dict(Door_Low="Door_Up", Pin_L="Door_Low", Pin_R="Door_Low", Trolley="Bridge", Cable="Trolley", Hook="Trolley"), M, dict(Use=(8.4, 4.9, 0), Door=(9, 0, 0), In=(4.5, 0, .15), Fx=(0, 0, 1.0), Hook=(0, 0, 2.0)), men=[(9.5, -3.5, 0)],
       outs=[("front", (22, -17, 7), (0, 0, 3), 32), ("rear", (-22, -13, 10), (0, 0, 3), 32), ("open", (18, -7, 2.2), (4, 0, 3.0), 28, "Open", 4.2)], ins=[("in1", (6.6, -2.2, 1.77), (-4, .8, 2.6), 18), ("in2", (-6.2, 3.4, 1.77), (5, -1.5, 2.4), 18, "Open", 4.2)], lamps=[((x, 0, 6.5), 260, 2) for x in (-5, 0, 5)], film=[("Open", 4, (18, -9, 3), (6, 0, 3), 32, False), ("Work", 6, (6.4, -3.6, 2.2), (-3, 1, 3), 18, True)])

# ---------- 온실 ----------
def leafs(n0c, k0, n, m="leaf", h=.5, w=.07, seed=0):
    """한 포기: 가운데서 밖으로 휘는 잎."""
    r = random.Random(seed); bm = bmesh.new()
    for c in n0c:
        c = Vector(c); k = k0 * r.uniform(.8, 1.2)
        for j in range(n):
            a = j * 2.4 + r.random(); d = Vector((math.cos(a), math.sin(a), 0)); e = Vector((-d.y, d.x, 0)) * w * k; L = (.12 + .3 * j / n) * k; hh = h * (1.1 - .75 * j / n) * k
            v = [c, c + d * L * .5 + Z * hh * .8 + e, c + d * L + Z * hh * .8, c + d * L * .5 + Z * hh * .8 - e]; up = [bm.verts.new(p) for p in v]; dn = [bm.verts.new(p - Z * .006) for p in v]; bm.faces.new((up[0], up[1], up[2], up[3])[::-1]); bm.faces.new(dn)
    return raw(bm, m)
def bld_greenhouse(out, name):
    """유리 돔 위에 장갑 꽃잎 여덟 장. 열리면 뒤로 누워 빛을 받는다. 안에 재배대 고리와 도는 물뿌리개."""
    P = [(5.0, 1.15), (4.62, 2.85), (3.4, 4.35), (1.5, 5.25)]; tn = math.tan(pi / 12); cs = math.cos(pi / 12); S = lambda ks: [rz(30 * k) for k in ks]; V = lambda a, z, s=1: Vector((a, s * a * tn, z))
    # 받침 한 칸(30도)과 돌려 베끼기
    n0 = len(sk.OBJ); f = F((5.12, 0, 0), Y, Z); h = 5.12 * tn; f.rect(-h, h, 0, 1.1, .3, "dark", 0, 0, -.3, True); f.rect(-h + .1, h - .1, .12, .98, .12, "paint", .1, .05); f.rect(-.7, .7, .3, .8, .04, "paint2", .1, .025, .12); f.bolts([(a, b) for a in (-h + .24, h - .24) for b in (.25, .85)], .12, .032); prism([(-h - .05, 1.08), (h + .05, 1.08), (h + .02, 1.2), (-h - .02, 1.2)], 4.7, 5.2, "gun", .0)
    g = F((4.82, 0, 0), -Y, Z); h = 4.82 * tn; g.rect(-h + .06, h - .06, .16, 1.04, .03, "paint2", .05, .015); xf(n0, rz(30)); rep(n0, S(range(1, 11)))
    n0 = len(sk.OBJ); box((5.02, 0, .56), (.62, .34, 1.24), .04, m="gun"); box((5.36, 0, .2), (.3, .44, .4), .04, m="dark"); F((5.33, 0, 0), Y, Z).rect(-.1, .1, .5, 1.05, .03, "paint", .02, .015); xf(n0, rz(15)); rep(n0, S(range(1, 12)))
    # 유리와 갈비
    for i in range(3):
        (a, z), (b, y) = P[i], P[i + 1]; n0 = len(sk.OBJ); fr = F((a, 0, z), Y, (b - a, 0, y - z)); H = math.hypot(b - a, y - z); fr.pan([(-a * tn + .04, 0), (a * tn - .04, 0), (b * tn - .04, H), (-b * tn + .04, H)], .03, "Glass", 0, -.02, True); fr.rect(-a * tn, a * tn, -.05, .05, .09, "gun", 0, .015, -.05, True)
        if i < 2: q = (a + b) / 2 * tn; fr.rect(-q, q, H / 2 - .02, H / 2 + .02, .05, "steel", 0, .008, -.03, True)
        if i == 0: xf(n0, rz(30)); rep(n0, S(range(1, 11)))
        else: rep(n0, S(range(1, 12)))
    n0 = len(sk.OBJ); O_ = [(p / cs + .1, q + .03) for p, q in P]; I_ = [(p / cs - .16, q - .1) for p, q in P]; poly([(5.38, 1.1), *O_[1:], (1.2, 5.4), (1.2, 5.12), *I_[:0:-1], (5.0, 1.1)], -.09, .09, .015, m="gun"); f = F((I_[1][0] - .0, 0, I_[1][1]), -Y, (I_[2][0] - I_[1][0], 0, I_[2][1] - I_[1][1])); f.lamp(-.03, .03, .25, 1.45, -.0, "EmitGrow", .03); xf(n0, rz(15)); rep(n0, S(range(1, 12)))
    # 꼭대기 왕관
    loft([(5.12, ngon(1.75, 12, pi / 12)), (5.45, ngon(1.75, 12, pi / 12)), (5.62, ngon(1.5, 12, pi / 12)), (5.62, ngon(1.0, 12, pi / 12)), (5.12, ngon(1.0, 12, pi / 12)), (5.12, ngon(1.75, 12, pi / 12))], "dark", (0, 0)); n0 = len(sk.OBJ); f = F((1.75 * cs, 0, 5.14), Y, Z); f.rect(-.4, .4, .03, .28, .06, "paint", .04, .03); poly([(.98, 5.62), (1.5, 5.6), (1.5, 5.66), (1.3, 5.86), (.98, 5.86)], -.24, .24, .02, m="paint2"); rep(n0, S(range(1, 12))); [box((0, 0, 5.75), (2.1, .05, .05), .008, (0, 0, a), m="steel") for a in (0, pi / 3, pi * 2 / 3)]; ring((0, 0, 5.75), Z, .55, .02, 20, "steel"); cyl((0, 0, 4.95), (0, 0, 5.2), .3, 12, .02, m="gun"); n0 = len(sk.OBJ); box((.65, 0, 5.16), (.8, .06, .06), .008, m="gun"); rep(n0, S((4, 8)))
    # 바닥
    loft([(0, ngon(4.85 / cs, 12, pi / 12)), (.12, ngon(4.85 / cs, 12, pi / 12))], "dark"); n0 = len(sk.OBJ); t = top(.12); W = lambda a, b, g: [(a, -a * tn + g), (b, -b * tn + g), (b, b * tn - g), (a, a * tn - g)]; t.pan(W(3.3, 4.75, .03), .03, "gun", .01); t.pan(W(1.75, 3.24, .03), .03, "dark", .01); [t.strip((2.0 + .2 * k, -(1.9 + .2 * k) * tn), (2.0 + .2 * k, (1.9 + .2 * k) * tn), .06, .012, "steel", .004, .03) for k in range(6)]; t.pan(W(.4, 1.69, .03), .03, "gun", .01); rep(n0, S(range(1, 12)))
    # 재배대 한 칸
    n0 = len(sk.OBJ); a0, a1 = 3.35, 4.62; prism([(-a0 * tn + .06, .2), (a0 * tn - .06, .2), (a0 * tn - .06, .95), (-a0 * tn + .06, .95)], a0, a0 + .07, "paint", .015); t = top(.0); t.pan(W(a0, a1, .06), .8, "gun", .02, .14); t.pan(W(a0 + .12, a1 - .1, .14), .03, "soil", 0, .93); [box(((a0 + a1) / 2, s * ((a0 + a1) / 2 * tn - .06), .95), (a1 - a0, .06, .14), .01, (0, 0, s * pi / 12), m="shell") for s in (-1, 1)]; box((a1 - .03, 0, .95), (.07, 2 * a1 * tn - .16, .14), .01, m="shell"); f = F((a0, 0, .2), -Y, Z); f.rect(-.5, .5, .15, .5, .02, "dark", .05, .01); f.lamp(-.3, .3, .58, .61, .0, "EmitGreen", .015); cyl((a0 + .25, -.8, 1.08), (a0 + .25, .8, 1.08), .022, 6, m="copper")
    leafs([(3.62, -.55, .95), (3.6, 0, .95), (3.62, .52, .95), (4.0, -.75, .95), (4.02, -.25, .95), (4.0, .28, .95), (4.02, .78, .95)], 1.0, 11, h=.5, w=.085, seed=1); leafs([(4.36, -.8, .95), (4.38, -.28, .95), (4.36, .3, .95), (4.38, .82, .95)], 1.5, 12, h=.75, w=.07, seed=2); xf(n0, rz(60)); rep(n0, S(range(1, 9)))
    # 가운데 기둥: 층층이 심은 재배탑
    cyl((0, 0, .12), (0, 0, .5), .62, 16, .04, m="gun"); cyl((0, 0, .5), (0, 0, 2.9), .2, 14, m="paint"); cyl((0, 0, 2.9), (0, 0, 3.1), .34, 14, .03, m="dark")
    n0 = len(sk.OBJ); cyl((0, 0, .75), (0, 0, .92), .4, 14, .02, .5, m="shell"); cyl((0, 0, .915), (0, 0, .93), .44, 14, m="soil"); cyl((0, 0, 1.3), (0, 0, 1.33), .4, 14, m="dark"); cyl((0, 0, 1.285), (0, 0, 1.3), .36, 14, m="EmitGrow"); leafs([(.33 * math.cos(k * pi / 3), .33 * math.sin(k * pi / 3), .92) for k in range(6)], .62, 8, h=.42, w=.1, seed=5); rep(n0, [mv(0, 0, .68), mv(0, 0, 1.36)])
    # 현관
    PV = sym([(1.42, 0), (1.42, 2.55), (1.05, 2.95)]); PJ = sym([(1.12, 0), (1.12, 2.45), (.95, 2.62)]); shell(PV, PJ, 4.45, 6.6); box((5.6, 0, .06), (2.3, 2.7, .12), 0, m="dark"); top(.12).rect(4.75, 6.6, -1.05, 1.05, .015, "gun", .04, .006)
    for i in (0, 1): n0 = len(sk.OBJ); f, H = fac(PV, i, 5.85); f.rect(-.7, .66, .1, H - .05, .08, "paint" if i == 0 else "shell", .08, .035); (i == 0) and (f.louv(-.4, .4, 1.5, 2.2, 6, .08, .03), f.bolts([(a, b) for a in (-.58, .54) for b in (.24, H - .2)], .08)); rep(n0, [SY])
    f, H = fac(PV, 2, 5.85); f.rect(-.7, .66, .06, H - .06, .08, "paint2", .08, .03); box((5.9, 0, 3.14), (.8, 1.0, .24), .04, m="gun"); n0 = len(sk.OBJ); f, H = fac(PJ, 0, 5.5, True); f.rect(-1.0, .95, .2, 2.3, .03, "paint2", .08, .015); rep(n0, [SY]); F((5.5, 0, 2.62), X, -Y).lamp(-.6, .6, -.08, .08, 0, "EmitWhite", .04)
    f = F((6.6, 0, 0), Y, Z); n0 = len(sk.OBJ); f.rect(.8, 1.62, 0, 3.0, .12, "gun", .06, .04, -.1, True); f.rect(.95, 1.52, .25, 1.2, .06, "paint", .05, .03, .02); f.rect(.95, 1.52, 1.3, 2.35, .06, "paint2", .05, .03, .02); f.lamp(1.2, 1.27, 1.5, 2.1, .08, "EmitCoil", .02); rep(n0, [SY]); f.rect(-.82, .82, 2.5, 3.0, .16, "gun", .04, .04, -.1, True); f.lamp(-.4, .4, 2.72, 2.77, .06, "EmitWhite", .03); poly([(6.55, 0), (7.3, 0), (6.7, .12), (6.55, .12)], -1.1, 1.1, .006, m="gun"); prism([(-1.3, 2.4), (1.3, 2.4), (1.12, 2.94), (-1.12, 2.94)], 4.4, 4.62, "gun", .01)
    # 물통과 관(옆)
    n0 = len(sk.OBJ); cyl((0, -6.35, .25), (0, -6.35, 1.9), .62, 18, .05, m="paint"); cyl((0, -6.35, 1.9), (0, -6.35, 2.15), .62, 18, 0, .3, m="gun"); [cyl((0, -6.35, z), (0, -6.35, z + .1), .66, 18, .01, m="dark") for z in (.35, 1.0, 1.65)]; cyl((0, -6.35, 0), (0, -6.35, .25), .7, 12, .03, m="dark"); hose([(0, -5.9, .5), (0, -5.5, .45), (0, -5.2, .6)], .08, "copper"); F((0, -6.97, 0), X, Z).rect(-.06, .06, .5, 1.55, .02, "EmitCoil", .01, 0); xf(n0, rz(-20)); rep(n0, [rz(-35)]); JL = []; body = part("Greenhouse")
    # 꽃잎
    a5 = 5.22; prof = [(5.3, 1.24), (4.86, 2.95), (3.58, 4.55), (1.72, 5.42)]; n0 = len(sk.OBJ)
    for i in range(3):
        (a, z), (b, y) = prof[i], prof[i + 1]; fr = F((a, 0, z), Y, (b - a, 0, y - z)); H = math.hypot(b - a, y - z); g = .1; q = [(-a * tn + g, .015), (a * tn - g, .015), (b * tn - g, H - .015), (-b * tn + g, H - .015)]; fr.pan(q, .05, "dark", .01, 0, True); fr.pan(inset(q, .05), .06, ("paint", "paint", "paint2")[i], .035, .05); fr.bolts(inset(q, .16), .11, .028)
        if i < 2: fr.strip((0, .2), (0, H - .2), .22, .05, "shell", .025, .108)
        F((a, 0, z), -Y, (b - a, 0, y - z)).pan(inset([(-a * tn + g, .015), (a * tn - g, .015), (b * tn - g, H - .015), (-b * tn + g, H - .015)], .1), .012, "steel", .006, .0)
    [box((5.3, s * .8, 1.24), (.26, .3, .2), .03, m="gun") for s in (-1, 1)]; cyl((5.3, -1.1, 1.22), (5.3, 1.1, 1.22), .06, 10, m="steel"); xf(n0, rz(30)); K = [1, 2, 4, 5, 7, 8, 10, 11]; p1 = part("Petal_1"); PP = [p1] + [twin(f"Petal_{i + 1}", p1, rz(30 * (k - 1))) for i, k in enumerate(K) if i]; piv = {f"Petal_{i + 1}": tuple(rz(30 * k) @ Vector((5.3, 0, 1.22))) for i, k in enumerate(K)}
    # 도는 물뿌리개
    cyl((0, 0, 3.1), (0, 0, 3.26), .28, 14, .02, m="gun"); n0 = len(sk.OBJ); box((2.1, 0, 3.18), (4.0, .09, .09), .012, m="steel"); cyl((.1, 0, 3.5), (3.0, 0, 3.22), .02, 6, m="steel"); [cyl((x, 0, 2.95), (x, 0, 3.16), .05, 8, 0, .025, m="copper") for x in (1.4, 2.2, 3.0, 3.7)]; box((3.95, 0, 3.12), (.14, .2, .2), .03, m="hazard"); rep(n0, [SXY]); cyl((0, 0, 3.26), (0, 0, 3.55), .06, 10, m="dark"); boom = part("Boom")
    d = F((6.42, 0, 0), Y, Z); d.rect(.01, .84, .13, 2.5, .1, "dark", .03, .015, 0, True); d.rect(.06, .8, .22, 1.2, .05, "paint", .05, .025, .1); d.rect(.06, .8, 1.28, 2.42, .05, "paint2", .05, .025, .1); d.rect(.22, .64, 1.5, 2.2, .01, "Glass", .05, 0, .15); d.hazard(.1, .76, .3, .4, 4, .15); dl = part("Door_L"); dr = twin("Door_R", dl, SY); fanwheel(.95, 7); xf(0, mv(0, 0, 5.4)); fan = part("Fan"); piv.update(Boom=(0, 0, 3.18), Door_L=(6.42, 0, 0), Door_R=(6.42, 0, 0), Fan=(0, 0, 5.4))
    tr = {}
    for i, k in enumerate(K): a = math.radians(30 * k); t0 = .35 + .22 * ((i * 3) % 8); tr[f"Petal_{i + 1}"] = axrot((-math.sin(a), math.cos(a), 0), [(0, 0), (t0, 0), (t0 + .3, 3), (t0 + 2.6, 74), (t0 + 2.9, 70), (t0 + 3.2, 72)], 6)
    dt = lambda s: T("y", (0, 0), (.4, 0), (1.3, s * .76), (1.45, s * .74)); tr.update(Door_L=dt(1), Door_R=dt(-1))
    M = dict(Idle=clip(12, dict(Fan=spin("z", 12, 4), Boom=spin("z", 12, 1)), True), Open=clip(5.2, tr, events=[(.3, "steam"), (1.3, "thud"), (3.2, "thud"), (5.0, "thud")]), Work=clip(8, dict(Fan=spin("z", 8, 6), Boom=spin("z", 8, 1)), True, [(1, "steam"), (5, "steam")]), Start=clip(1.45, dict(Door_L=dt(1), Door_R=dt(-1)), events=[(.3, "beep"), (1.3, "thud")]))
    M["Idle"]["tracks"]["Boom"]["ease"] = "linear"
    go(name, out, [body, *PP, boom, dl, dr, fan], piv, None, M, dict(Use=(7.6, 0, 0), Door=(8, 0, 0), In=(2.6, 0, .15), Fx=(0, 0, 3.0)), men=[(8.2, -2.2, 0)], outs=[("front", (16, -11, 6.5), (0, 0, 2.3), 34), ("rear", (-14, -13, 8), (0, 0, 2.2), 34), ("open", (17, -12, 8), (0, 0, 2), 28, "Open", 5.2)], ins=[("in1", (2.9, -.6, 1.8), (-3, 1.2, 1.9), 18, "Open", 5.2), ("in2", (-2.6, 1.4, 1.8), (5, -.4, 1.6), 18, "Open", 5.2)], lamps=[((0, 0, 4.7), 500, 2.5)], film=[("Open", 6, (17, -12, 8), (0, 0, 2), 28, False)])

# ---------- 지휘소 ----------
def octs(R_, idx, fn):
    """층(고리 둘) R_의 면 idx마다 fn(틀, 아래 반폭, 위 반폭, 높이)."""
    for f, a, b, H in frames(R_[0], R_[1], idx): fn(f, a, b, H)
def trap(a, b, H, z0, z1, g=.05):
    """사다리꼴 면에서 z0~z1 높이의 조각."""
    w = lambda z: a + (b - a) * z / H - g; return [(-w(z0), z0), (w(z0), z0), (w(z1), z1), (-w(z1), z1)]
def split(a, b, H, n, g=.03, z0=.02):
    """사다리꼴 면을 세로로 n칸 나눈다."""
    return [inset([(-a + 2 * a / n * k, z0), (-a + 2 * a / n * (k + 1), z0), (-b + 2 * b / n * (k + 1), H - .02), (-b + 2 * b / n * k, H - .02)], g) for k in range(n)]
def ladder(x, y, z0, z1, w=.24, d=(1, 0), r=.028, cage=None, m="steel"):
    """세로 사다리. d = 옆으로 벌어지는 방향(수평), cage = 등받이 고리 방향."""
    u = Vector((d[0], d[1], 0)); c = Vector((x, y, 0)); [cyl(c + u * s * w + Z * z0, c + u * s * w + Z * z1, r, 8, m=m) for s in (-1, 1)]; n = int((z1 - z0) / .3); n0 = len(sk.OBJ); cyl(c - u * w + Z * (z0 + .15), c + u * w + Z * (z0 + .15), .018, 6, m=m); rep(n0, [mv(0, 0, .3 * k) for k in range(1, n)])
    if cage:
        zc = z0 + 2.2; n0 = len(sk.OBJ); o = Vector(cage); P_ = [c + u * q + o * e + Z * zc for q, e in ((w, 0), (w + .1, .45), (w * .6, .75), (-w * .6, .75), (-w - .1, .45), (-w, 0))]; [cyl(a, b, .018, 6, m="hazard") for a, b in zip(P_, P_[1:])]; k = max(1, round((z1 - zc) / 1.1)); rep(n0, [mv(0, 0, (z1 - zc - .1) * j / k) for j in range(1, k + 1)]); [cyl(P_[i], P_[i] + Z * (z1 - zc - .1), .014, 6, m="hazard") for i in (1, 2, 3, 4)]
def railing(L, z, h=1.05, m="steel"):
    """꺾은선을 따라가는 난간."""
    for a, b in zip(L, L[1:]):
        a, b = Vector((*a, z)), Vector((*b, z)); [cyl(a + Z * k, b + Z * k, r, 6, m=m) for k, r in ((h, .03), (h * .55, .018))]; n = max(1, round((b - a).length / 1.3)); [cyl(a.lerp(b, k / n), a.lerp(b, k / n) + Z * h, .025, 6, m=m) for k in range(n)]
    cyl(Vector((*L[-1], z)), Vector((*L[-1], z + h)), .025, 6, m=m)
Q3 = [rz(90), rz(180), rz(270)]
def bld_command(out, name):
    """2층 지휘소: 비탈 장갑 아래층 위에 앞으로 내민 관제실, 옥상에 도는 탐지 안테나."""
    K = [(0, octa(4.6, 1.3, 4.0)), (.35, octa(4.6, 1.3, 4.0)), (3.3, octa(3.9, 1.1, 3.3)), (3.75, octa(4.5, 1.4, 3.9)), (4.7, octa(4.5, 1.4, 3.9)), (5.95, octa(4.85, 1.55, 4.25)), (6.35, octa(4.95, 1.6, 4.35)), (6.9, octa(3.7, 1.2, 3.1))]
    n0 = len(sk.OBJ); loft(K[:5], "dark"); loft([(4.7, octa(4.3, 1.3, 3.7)), (4.72, octa(2.4, .7, 1.8)), (5.95, octa(2.4, .7, 1.8))], "dark", (0, 0)); loft(K[5:], "dark"); low(n0, .35)
    def corner(f, a, b, H): p, q = inset(trap(a, b, H, .03, 1.5), .02), inset(trap(a, b, H, 1.56, H - .04), .02); f.pan(p, .13, "paint", .06); f.pan(q, .09, "paint2", .045); f.bolts(inset(p, .16), .13, .038); f.bolts(inset(q, .14), .09, .032); [f.strip((s * .5, .45), (0, 1.2), .12, .05, "paint", .02, .128) for s in (-1, 1)]
    n0 = len(sk.OBJ); octs(K[1:3], (3,), corner)
    for R_, m, t, bo in ((K[3:5], "paint", .12, 1), (K[2:4], "gun", .06, 0), (K[6:8], "shell", .08, 0)):
        def one(f, a, b, H): p = inset(trap(a, b, H, .01, H - .01), .03); f.pan(p, t, m, min(.05, t * .6)); bo and f.bolts(inset(p, .13), t, .034)
        octs(R_, (3,), one)
    rep(n0, QUAD)
    def side_(f, a, b, H):
        for k in range(3):
            e = lambda z, j: (-1 + 2 / 3 * (k + j)) * (a + (b - a) * z / H) + (.04 if j == 0 else -.04); p = [(e(.03, 0), .03), (e(.03, 1), .03), (e(1.5, 1), 1.5), (e(1.5, 0), 1.5)]; f.pan(p, .13, "paint", .06); f.bolts(inset(p, .16), .13, .038); f.pan([(e(1.56, 0), 1.56), (e(1.56, 1), 1.56), (e(H - .05, 1), H - .05), (e(H - .05, 0), H - .05)], .09, "paint2" if k != 1 else "gun", .045)
            if k == 1: f.louv(-.65, .65, 1.8, H - .3, 6, .09, .06)
    n0 = len(sk.OBJ); octs(K[1:3], (4,), side_); octs(K[2:4], (4,), lambda f, a, b, H: [f.pan(p, .06, "gun", .03) for p in split(a, b, H, 2)]); octs(K[3:5], (4,), lambda f, a, b, H: [(f.pan(p, .12, "paint", .05), f.bolts(inset(p, .14), .12, .034)) for p in split(a, b, H, 3)]); octs(K[6:8], (4,), lambda f, a, b, H: [f.pan(p, .08, "paint", .04) for p in split(a, b, H, 2)]); rep(n0, [SY])
    # 관제실: 밖으로 기운 유리, 굵은 살, 속에 화면 빛
    def win(n): return lambda f, a, b, H: ([f.pan([(-a, -.02), (a, -.02), (b, H + .02), (-b, H + .02)], .02, "Glass", 0, -.06, True)], [f.strip((-a + 2 * a / n * k, 0), (-b + 2 * b / n * k, H), .14, .16, "gun", .03, -.08) for k in range(n + 1)], f.rect(-a, a, -.06, .1, .12, "gun", 0, .03, -.04), f.rect(-b, b, H - .1, H + .05, .12, "gun", 0, .03, -.04))
    n0 = len(sk.OBJ); octs(K[4:6], (3,), win(1)); rep(n0, QUAD); n0 = len(sk.OBJ); octs(K[4:6], (4,), win(4)); rep(n0, [SY]); octs(K[4:6], (2,), win(4)); octs(K[4:6], (6,), win(3))
    n0 = len(sk.OBJ); q = F((2.41, 0, 4.72), Y, Z); [q.rect(-1.0 + .7 * k, -.4 + .7 * k, .45, .95, .02, "EmitCoil", .03, 0) for k in range(3)]; q = F((0, 1.81, 4.72), -X, Z); [q.rect(-1.5 + .8 * k, -.85 + .8 * k, .45, .95, .02, "EmitCoil", .03, 0) for k in (0, 1, 3)]; box((3.6, 0, 4.95), (.6, 4.6, .5), .05, m="gun"); [box((3.5, y, 5.28), (.06, .7, .36), .02, m="dark") for y in (-1.6, -.5, .7, 1.7)]; low(n0, .6)
    skin(K[0], K[1], .08, "gun", .03, None, 0, .03, bolts=False); octs(K[5:7], None, lambda f, a, b, H: f.pan(inset(trap(a, b, H, 0, H), .02), .1, "paint2", .04))
    for i in (2, 6): octs(K[2:4], (i,), lambda f, a, b, H: f.pan(inset(trap(a, b, H, .0, H), .02), .06, "gun", .03)); octs(K[6:8], (i,), lambda f, a, b, H: f.pan(inset(trap(a, b, H, .0, H), .04), .08, "paint", .04))
    octs(K[3:5], (2,), lambda f, a, b, H: ([f.rect(*sorted((s * .05, s * (a - .04))), .04, H - .04, .12, "paint", .12, .05) for s in (-1, 1)], [f.lamp(s * 1.25 - .5, s * 1.25 + .5, .42, .49, .12, "EmitCoil", .03) for s in (-1, 1)])); octs(K[3:5], (6,), lambda f, a, b, H: [f.pan(p, .12, "paint", .05) for p in split(a, b, H, 2)])
    # 앞문과 처마
    def fr_(f, a, b, H):
        for s in (-1, 1): f.pan(inset(ccw([(s * 1.1, .03), (s * (a - .05), .03), (s * (b - .05), H - .05), (s * 1.1, H - .05)]), .02), .13, "paint", .06); f.bolts([(s * x, z) for x in (1.28, 2.25) for z in (.25, 2.6)], .13, .038); f.rect(s * 1.75 - .35, s * 1.75 + .35, 1.2, 1.9, .05, "paint2", .1, .03, .12)
    octs(K[1:3], (2,), fr_); octs(K[1:3], (6,), side_)
    box((4.55, 0, 1.45), (.7, 2.2, 2.9), .05, m="gun"); f = F((4.9, 0, 0), Y, Z); jamb(f, .78, .2, 2.55, .12, .05, "dark", .2); [f.rect(*sorted((s * .02, s * .76)), .2, 2.52, .05, "paint2", .06, .03) for s in (-1, 1)]; [f.rect(*sorted((s * .12, s * .66)), 1.45, 2.3, .03, "paint", .06, .02, .05) for s in (-1, 1)]; f.hazard(-.7, .7, .3, .42, 8, .05); f.lamp(-.3, .3, 2.62, 2.67, .12, "EmitWhite", .03); poly([(4.6, 2.9), (5.7, 2.75), (5.75, 2.85), (4.6, 3.15)], -1.3, 1.3, .03, m="paint"); [cyl((4.75, s * 1.15, 2.3), (5.6, s * 1.15, 2.78), .04, 8, m="steel") for s in (-1, 1)]; poly([(4.8, 0), (5.9, 0), (5.3, .2), (4.8, .2)], -1.2, 1.2, .01, m="gun")
    # 뒤 발전 장치, 지붕
    f = F((-4.45, 0, 0), -Y, Z); f.rect(-1.5, 1.5, .2, 2.3, .75, "gun", .15, .06, -.1); f.louv(-1.25, -.1, .6, 1.9, 7, .65, .05); f.rect(.1, 1.3, .5, 2.0, .06, "paint", .08, .035, .65); [hose([(-5.0, s * 1.2, 2.2), (-5.1, s * 1.3, 2.9), (-4.6, s * 1.3, 3.5), (-4.4, s * 1.3, 3.9)], .08) for s in (-1, 1)]
    t = top(6.9); t.pan(octa(3.6, 1.15, 3.0), .05, "gun", .02); n0 = len(sk.OBJ); t.rect(-3.0, -1.6, .3, 2.7, .06, "paint2", .1, .025, .05); rep(n0, [mv(1.5 * k, 0, 0) for k in (1, 2, 3)]); rep(n0, [SY]); loft([(6.95, octa(.95, .3)), (7.35, octa(.95, .3)), (7.5, octa(.7, .22))], "gun"); cyl((0, 0, 7.5), (0, 0, 7.75), .42, 18, .03, m="dark"); railing([(3.4, 2.0), (3.4, -2.0), (2.5, -2.9), (-2.5, -2.9), (-3.4, -2.0), (-3.4, 2.0), (-2.5, 2.9), (2.5, 2.9), (3.4, 2.0)], 6.93, .95); box((-2.2, 1.6, 7.25), (1.3, 1.2, .6), .06, m="shell"); F((-1.55, 1.6, 6.95), Y, Z).louv(-.45, .45, .12, .48, 4, 0, .03)
    for k in range(3): cyl((-2.5, -1.8 + .5 * k, 6.95), (-2.5, -1.8 + .5 * k, 9.6 - .7 * k), .025, 6, r2=.01, m="steel"); cyl((-2.5, -1.8 + .5 * k, 6.95), (-2.5, -1.8 + .5 * k, 7.25), .06, 8, m="dark")
    n0 = len(sk.OBJ); retro(.75); xf(n0, mv(2.0, 4.0, 4.2) @ rz(90)); rep(n0, QUAD)
    JL = [(-2.2, -4.35, -90), (2.2, -4.35, -90), (-2.2, 4.35, 90), (2.2, 4.35, 90)]; jackbase(JL, .3); body = part("Command")
    # 탐지 안테나: 넓게 휜 격자판
    cyl((0, 0, 7.75), (0, 0, 8.5), .2, 14, .02, m="gun"); box((0, 0, 8.55), (.6, .7, .34), .05, m="dark"); n0 = len(sk.OBJ); C_ = [Vector((.55 - .09 * (k / 6 * 2.3) ** 2, 2.3 * k / 6, 0)) for k in range(7)]
    for z0 in (8.3, 8.75, 9.2, 9.65): [cyl(a + Z * z0, b + Z * z0, .03, 6, m="steel") for a, b in zip(C_, C_[1:])]
    [cyl(p + Z * 8.3, p + Z * 9.65, .022, 6, m="steel") for p in C_[1:]]; [F((p.x - .02, p.y, 8.36), (q - p), Z).rect(.03, (q - p).length - .03, .02, 1.2, .02, "shell", 0, .006, 0, True) for p, q in zip(C_, C_[1:])]; [cyl((.1, y * .1, 8.6), C_[y] + Z * z, .03, 6, m="gun") for y, z in ((3, 8.35), (3, 9.6), (5, 9.0))]; rep(n0, [SY]); cyl((.2, 0, 8.6), (1.5, 0, 8.75), .035, 8, m="gun"); box((1.55, 0, 8.85), (.2, .7, .24), .04, m="dark"); box((-.55, 0, 8.65), (.7, .5, .4), .05, m="paint"); radar = part("Radar")
    cyl((2.1, -1.3, 6.95), (2.1, -1.3, 7.7), .1, 12, .01, m="gun"); box((2.1, -1.3, 7.75), (.3, .3, .2), .04, m="dark"); stand = part("DishStand"); loft([(0, ngon(.12, 16)), (.06, ngon(.4, 16)), (.24, ngon(.72, 16)), (.27, ngon(.74, 16)), (.24, ngon(.7, 16)), (.09, ngon(.38, 16)), (.04, ngon(.1, 16))], "shell"); cyl((0, 0, .04), (0, 0, .55), .025, 8, m="steel"); cyl((0, 0, .5), (0, 0, .62), .07, 10, m="dark"); cyl((0, 0, -.2), (0, 0, .04), .14, 10, .01, m="gun"); xf(0, mv(2.1, -1.3, 8.0) @ ry(50)); dish = part("Dish")
    J, piv, ax = jacks(JL); piv.update(Radar=(0, 0, 7.75), Dish=(2.1, -1.3, 7.85))
    M = dict(Idle=clip(12, dict(Radar=spin("z", 12, 2), Dish=R("z", (0, 0), (3, 40), (4, 40), (7.5, -55), (9, -55), (12, 0))), True, [(3, "beep"), (7.5, "beep")]), Deploy=clip(4, {**jackdrop(ax, .1), "Radar": dict(pos=[(0, (0, 0, -.74)), (1.6, (0, 0, -.74)), (2.8, (0, 0, .04)), (3.0, (0, 0, 0))], rot=[(0, (0, 0, -90)), (2.9, (0, 0, -90)), (4, (0, 0, 0))]), "Dish": R("y", (0, 40), (2.4, 40), (3.4, -4), (3.7, 0))}, events=[(.1, "steam"), (.85, "thud"), (1.4, "thud"), (2.8, "thud"), (3.7, "beep")]))
    go(name, out, [body, stand, radar, dish, *J], piv, None, M, dict(Use=(6.2, 0, 0), Door=(6.4, 0, 0), Fx=(0, 0, 7.8)), men=[(6.8, -2.2, 0)], outs=[("front", (17, -12, 6.5), (0, 0, 4.2), 34), ("rear", (-16, -13, 11), (0, 0, 4), 34), ("near", (10, -4, 1.8), (2, 0, 3.6), 24)], film=[("Deploy", 4, (17, -12, 9), (0, 0, 4.6), 34, False)])

# ---------- 원자로 ----------
def bld_reactor(out, name):
    """가운데 격납 용기, 네 귀의 냉각 팬 탑, 꼭대기 틀에서 오르내리는 제어봉."""
    n0 = len(sk.OBJ); loft([(0, octa(6, 2.0)), (.25, octa(6, 2.0))], "dark"); low(n0, .35); O8 = [rz(45 * k) for k in range(1, 8)]
    n0 = len(sk.OBJ); t = top(.25); t.pan([(2.6, -1.9), (5.9, -1.9), (5.9, 1.9), (2.6, 1.9)], .04, "gun", .015); t.pan([(2.7, 2.1), (5.85, 2.1), (5.85, 3.95), (3.95, 5.85), (2.1, 5.85), (2.1, 2.7)], .04, "paint2", .02); F((6, 0, 0), Y, Z).rect(-3.9, 3.9, .02, .23, .08, "gun", .03, .03); F((5, 5, 0), (-1, 1, 0), Z).rect(-1.3, 1.3, .02, .23, .08, "paint", .03, .03); top(.29).hazard(3.0, 5.7, -1.85, -1.72, 12, 0); xf(n0, rz(180)); rep(n0, Q3)
    # 격납 용기
    c8 = lambda r: ngon(r, 16, pi / 16); loft([(.25, c8(2.45)), (.7, c8(2.45)), (.7, c8(2.1)), (3.5, c8(2.1)), (3.5, c8(2.5)), (3.95, c8(2.5)), (4.9, c8(1.75)), (5.3, c8(1.3)), (5.3, c8(.95)), (4.7, c8(.95))], "dark"); loft([(1.55, c8(2.13)), (2.5, c8(2.13))], "EmitCoil", (0, 0)); [loft([(z, c8(2.16)), (z + .03, c8(2.26)), (z + .16, c8(2.26)), (z + .19, c8(2.16))], "steel", (0, 0)) for z in (1.6, 1.84, 2.08, 2.32)]
    n0 = len(sk.OBJ); poly([(2.0, .3), (3.0, .3), (3.0, .75), (2.62, 1.2), (2.62, 2.9), (2.86, 3.3), (2.86, 3.8), (2.0, 4.75), (1.85, 4.6), (2.0, 3.4)], -.24, .24, .035, m="gun"); g = F((2.62, 0, 1.2), Y, Z); g.rect(-.3, .3, .05, 1.65, .1, "paint", .06, .04); g.bolts([(0, .22), (0, 1.48)], .1, .04); g = F((2.86, 0, 3.3), Y, Z); g.rect(-.3, .3, .02, .5, .08, "paint2", .05, .035); g = F((2.86, 0, 3.8), Y, (-.86, 0, .95)); g.rect(-.28, .28, .06, 1.2, .08, "paint", .06, .04); g.bolts([(0, .2), (0, 1.06)], .08, .035); xf(n0, rz(67.5)); rep(n0, O8)
    n0 = len(sk.OBJ); fr = F((2.5 * math.cos(pi / 16), 0, 3.52), Y, Z); fr.rect(-.45, .45, .04, .4, .07, "shell", .05, .03); fr = F((2.12, 0, .7), Y, Z); fr.rect(-.62, .62, .05, .7, .16, "paint", .08, .04); fr.rect(-.62, .62, 2.0, 2.7, .16, "paint", .08, .04); fr = F((2.48, 0, 3.98), Y, (-.75, 0, .95)); fr.pan([(-.5, 0), (.5, 0), (.34, 1.1), (-.34, 1.1)], .06, "paint2", .03); xf(n0, rz(90)); rep(n0, O8)
    # 냉각탑: 허리가 잘록한 통 위에 큰 팬
    cx = 4.0; B_ = [(.29, octa(1.45, .4)), (.9, octa(1.45, .4)), (2.3, octa(1.15, .32)), (2.8, octa(1.5, .45)), (3.3, octa(1.5, .45))]; n0 = len(sk.OBJ); loft(B_, "dark"); low(n0, .5); n1 = len(sk.OBJ)
    octs(B_[:2], (2,), lambda f, a, b, H: (f.rect(-a + .04, a - .04, .04, H - .03, .08, "paint", .08, .04), f.bolts([(-a + .2, .3), (a - .2, .3)], .08, .035))); octs(B_[1:3], (2,), lambda f, a, b, H: ([f.strip((s * (a - .12), .02), (s * (b - .12), H - .02), .2, .09, "gun", .03) for s in (-1, 1)], f.louv(-b + .32, b - .32, .14, H - .14, 7, .0, .07))); octs(B_[3:5], (2,), lambda f, a, b, H: (f.rect(-a + .03, a - .03, .03, H - .03, .08, "paint", .06, .04), f.lamp(-.2, .2, .22, .27, .08, t=.02)))
    for R_, i, m in ((B_[2:4], 2, "paint2"), (B_[1:3], 3, "paint2"), (B_[2:4], 3, "gun"), (B_[3:5], 3, "paint"), (B_[:2], 3, "gun")): octs(R_, (i,), lambda f, a, b, H: f.pan(inset(trap(a, b, H, .01, H - .01), .0), .06, m, .03))
    rep(n1, Q3)
    loft([(3.3, ngon(1.42, 24)), (3.62, ngon(1.42, 24)), (3.66, ngon(1.36, 24)), (3.62, ngon(1.3, 24)), (3.31, ngon(1.26, 24))], "gun", (0, 0)); cyl((0, 0, 3.295), (0, 0, 3.305), 1.29, 24, m="rubber"); n1 = len(sk.OBJ); box((.68, 0, 3.6), (1.36, .07, .06), .01, m="steel"); rep(n1, [rz(60 * k) for k in range(1, 6)]); [ring((0, 0, 3.6), Z, r, .022, 24, "steel") for r in (.45, .9)]; cyl((0, 0, 3.55), (0, 0, 3.68), .2, 12, .02, m="dark"); xf(n0, mv(cx, cx, 0))
    v = Vector((1, 1, 0)).normalized(); w = Vector((1, -1, 0)).normalized(); [hose([v * 2.0 + w * s + Z * 1.45, v * 3.0 + w * s + Z * 1.5, v * 3.6 + w * s + Z * 1.25, v * 4.6 + w * s + Z * 1.1], .17, m) for s, m in ((.42, "steel"), (-.42, "copper"))]; [box(v * 3.35 + w * s + Z * .85, (.18, .5, 1.1), .03, (0, 0, pi / 4), m="gun") for s in (.42, -.42)]; rep(n0, Q3)
    # 제어봉 틀
    n0 = len(sk.OBJ); poly([(1.18, 5.1), (1.5, 5.0), (1.5, 5.3), (1.14, 6.4), (1.14, 8.1), (.92, 8.1), (.92, 6.3)], -.11, .11, .02, m="paint"); f = F((1.2, 0, 7.95), Y, Z); f.rect(-.7, .7, .03, .27, .06, "paint", .05, .03); f.hazard(-.6, .6, .09, .21, 8, .06); rep(n0, Q3); loft([(7.95, octa(1.2, .4)), (8.25, octa(1.2, .4)), (8.42, octa(.95, .3))], "gun"); [cyl((x, y, 8.4), (x, y, 8.85), .16, 12, .02, m="shell") for x, y in ((.45, .45), (-.45, -.45))]; loft([(4.7, c8(.94)), (4.705, c8(.9))], "EmitCoil"); ring((0, 0, 5.32), Z, 1.12, .07, 24, "steel")
    # 앞쪽 출입구와 조작대
    box((3.05, 0, 1.55), (1.5, 1.9, 2.6), .06, m="gun"); f = F((3.8, 0, 0), Y, Z); jamb(f, .72, .29, 2.6, .1, .02, "dark", .18); f.rect(-.7, .7, .3, 2.58, .05, "paint2", .06, .03); f.pan([(-.62, .45), (.62, .45), (.62, 1.2), (.3, 1.5), (-.62, 1.5)], .05, "paint", .03, .05); f.hazard(-.6, .6, .5, .62, 7, .1); f.rect(-.2, .2, 1.8, 2.2, .02, "hazard", .06, .01, .05); f.lamp(-.3, .3, 2.68, 2.74, .1, "EmitAmber", .03); poly([(3.7, 2.85), (4.5, 2.75), (4.5, 2.88), (3.7, 3.1)], -1.1, 1.1, .02, m="paint"); box((4.7, 1.5, .75), (.4, .8, .95), .04, m="gun"); k = F((4.86, 1.5, 1.22), Y, (-.3, 0, .16)); k.rect(-.38, .38, 0, .36, .04, "dark", .03, .02); k.lamp(-.3, .1, .1, .28, .04, t=.01); [k.bolts([(.2 + .08 * i, .12)], .04, .03, "orange") for i in range(2)]; poly([(5.95, 0), (6.7, 0), (5.95, .27)], -1.2, 1.2, .01, m="gun")
    railing([(5.75, 2.2), (5.75, 3.6)], .25); railing([(5.75, -2.2), (5.75, -3.6)], .25); n0 = len(sk.OBJ); lug(5.5, 3.7, .4); rep(n0, QUAD); body = part("Reactor")
    fanwheel(1.22, 9, .2); cyl((0, 0, -.1), (0, 0, .14), .26, 12, .02, m="dark"); xf(0, mv(cx, cx, 3.46)); f1 = part("Fan_1"); F_ = [f1] + [twin(f"Fan_{k + 1}", f1, rz(90 * k)) for k in (1, 2, 3)]; piv = {f"Fan_{k + 1}": tuple(rz(90 * k) @ Vector((cx, cx, 3.46))) for k in range(4)}
    def rods(L, z):
        for x, y in L: cyl((x, y, 4.75), (x, y, z), .075, 10, m="steel"); cyl((x, y, 5.35), (x, y, 5.7), .09, 10, m="EmitCoil"); cyl((x, y, z - .02), (x, y, z + .14), .12, 10, .01, m="dark")
    rods([(0, 0)] + ngon(.62, 4, pi / 4), 6.55); loft([(6.6, octa(.82, .3)), (6.78, octa(.82, .3))], "paint"); [cyl((s * .3, 0, 6.78), (s * .3, 0, 8.1), .05, 10, m="steel") for s in (-1, 1)]; ra = part("Rods_A"); rods(ngon(.6, 4), 5.95); [box((0, 0, 6.05), (1.5, .14, .1), .015, (0, 0, a), m="gun") for a in (0, pi / 2)]; rb = part("Rods_B"); piv.update(Rods_A=(0, 0, 6.6), Rods_B=(0, 0, 6.05))
    sp = lambda L, n: {f"Fan_{k + 1}": spin("z", L, n * (1 if k % 2 else -1)) for k in range(4)}; up = {f"Fan_{k + 1}": R("z", (0, 0), (1 + .4 * k, 0), (5, 1080 * (1 if k % 2 else -1))) for k in range(4)}
    M = dict(Idle=clip(6, sp(6, 2), True), Work=clip(8, {**sp(8, 8), "Rods_A": T("z", (0, .9), (2.5, .35), (4, .35), (6.5, 1.1), (8, .9)), "Rods_B": T("z", (0, .2), (1.2, .2), (3.5, .3), (5, .3), (7.4, .1), (8, .2))}, True, [(2.5, "steam"), (6.5, "steam")]),
             Start=clip(5, {**up, "Rods_A": T("z", (0, 0), (.6, 0), (3.2, 1.0), (3.5, .88), (3.8, .9)), "Rods_B": T("z", (0, 0), (1.4, 0), (3.8, .24), (4.1, .18), (4.4, .2))}, events=[(.1, "beep"), (.6, "steam"), (3.2, "thud"), (4.8, "flash")]), Stop=clip(2.6, {"Rods_A": T("z", (0, .9), (.8, .9), (1.4, .0), (1.6, .06), (1.8, 0)), "Rods_B": T("z", (0, .2), (.4, .2), (.8, 0))}, events=[(0, "beep"), (1.4, "thud"), (1.6, "steam")]))
    go(name, out, [body, *F_, ra, rb], piv, None, M, dict(Use=(5.5, 1.5, .29), Door=(7, 0, 0), Fx=(0, 0, 5.4)), men=[(6.9, -2.4, 0)], outs=[("front", (17, -12, 8), (0, 0, 3.4), 32), ("rear", (-15, -14, 12), (0, 0, 3.2), 32), ("near", (9.5, -4, 1.8), (0, .3, 3.4), 24)], film=[("Start", 4, (13, -9, 9), (0, 0, 4.6), 34, False)])

# ---------- 사일로 ----------
def bld_silo(out, name):
    """원통 저장탑 셋과 가운데 승강관. 꼭대기 주둥이가 탑마다 돌아가며 붓고, 앞(+X) 배출구로 뺀다."""
    n0 = len(sk.OBJ); loft([(0, octa(4.4, 1.3)), (.25, octa(4.4, 1.3))], "dark"); low(n0, .35); skin((.02, octa(4.4, 1.3)), (.24, octa(4.4, 1.3)), .07, "gun", .03, None, 0, .03, bolts=False); t = top(.25); [t.rect(-4.1 + 2.08 * k, -2.1 + 2.08 * k, -4.1 + 2.08 * j, -2.1 + 2.08 * j, .02, "gun" if (j + k) % 2 else "dark", .06, .008) for k in range(4) for j in range(4) if not (k in (0, 3) and j in (0, 3))]
    PS = [(2.25 * math.cos(a), 2.25 * math.sin(a)) for a in (pi / 3, pi, -pi / 3)]; r = 1.62; N = 16; g = lambda q: ngon(q, N, pi / N); n0 = len(sk.OBJ); loft([(1.25, g(.45)), (2.6, g(r)), (7.6, g(r)), (8.35, g(.62)), (8.55, g(.62))], "dark"); low(n0, .5)
    n1 = len(sk.OBJ); a_ = r * math.cos(pi / N); h = a_ * math.tan(pi / N); f = F((a_, 0, 2.6), Y, Z); [f.rect(-h + .015, h - .015, 1.66 * k + .1, 1.66 * k + 1.6, .05, m, .0, .02) for k, m in enumerate(("paint", "paint2", "paint"))]; [f.rect(-h - .02, h + .02, 1.66 * k - .07, 1.66 * k + .08, .1, "gun", 0, .03) for k in range(4)]; f.bolts([(0, 1.66 * k) for k in range(4)], .1, .035); f = F((a_, 0, 7.6), Y, (.6 - a_, 0, .75)); f.pan([(-h + .01, .1), (h - .01, .1), (.13, 1.15), (-.13, 1.15)], .04, "shell", .02); f = F((.45, 0, 1.25), Y, (a_ - .45, 0, 1.35)); f.pan([(-.1, .25), (.1, .25), (h - .02, 1.62), (-h + .02, 1.62)], .04, "paint2", .015); rep(n1, [rz(360 / N * k) for k in range(1, N)])
    n1 = len(sk.OBJ); poly([(1.35, .25), (1.8, .25), (1.8, 2.5), (1.35, 2.75), (1.2, 2.45), (1.45, 2.2)], -.12, .12, .02, m="gun"); box((1.6, 0, .31), (.6, .5, .12), .02, m="dark"); F((1.8, 0, .4), Y, Z).rect(-.15, .15, .1, 1.9, .05, "paint", .04, .03); xf(n1, rz(45)); rep(n1, Q3); cyl((0, 0, 8.55), (0, 0, 8.75), .7, 16, .02, m="gun"); cyl((0, 0, 8.74), (0, 0, 8.755), .5, 16, m="rubber"); cyl((0, 0, .95), (0, 0, 1.3), .36, 14, .02, m="gun"); n1 = len(sk.OBJ); f = F((1.62, 0, 2.6), Y, Z); f.rect(-.12, .12, .3, 4.5, .1, "dark", .03, .02); [f.rect(-.07, .07, .4 + .45 * k, .72 + .45 * k, .02, "EmitCoil" if k < 6 else "rubber", .01, 0, .1) for k in range(9)]; xf(n1, rz(22.5))
    xf(n0, mv(*PS[1], 0) @ rz(180)); rep(n0, [rz(-120), rz(120)])
    # 가운데 승강관과 사다리
    box((0, 0, 4.7), (.62, .62, 9.0), .06, m="gun"); n0 = len(sk.OBJ); f = F((.31, 0, .3), Y, Z); [f.rect(-.24, .24, .1 + 1.45 * k, 1.45 + 1.45 * k, .05, "paint" if k % 2 else "paint2", .05, .025) for k in range(6)]; rep(n0, Q3); cyl((0, 0, 9.2), (0, 0, 9.75), .42, 16, .03, m="dark"); loft([(8.5, octa(1.2, .4)), (8.6, octa(1.2, .4))], "gun"); railing([(1.15, -.45), (1.15, -.7), (.7, -1.15), (-.7, -1.15), (-1.15, -.7), (-1.15, .7), (-.7, 1.15), (.7, 1.15), (1.15, .7), (1.15, .45)], 8.6); ladder(1.3, 0, .25, 9.6, d=(0, 1), cage=(1, 0, 0)); [box((.8, s * .24, z), (1.0, .05, .06), .008, m="dark") for s in (-1, 1) for z in (2.2, 4.6, 7.0)]
    # 앞 배출관: 세 탑의 바닥에서 앞으로
    [cyl((x, y, 1.05), (x * .25, y * .25, .75), .24, 12, m="steel") for x, y in PS]; box((0, 0, .7), (1.0, 1.0, .7), .06, m="gun"); prism([(-.36, .3), (.36, .3), (.36, .8), (-.36, .8)], .4, 4.15, "gun", .03); [top(.8).rect(1.7 + .72 * k, 2.36 + .72 * k, -.3, .3, .04, "paint" if k % 2 else "paint2", .05, .02) for k in range(3)]; box((4.3, 0, .85), (.7, 1.1, 1.15), .06, m="gun"); f = F((4.65, 0, .3), Y, Z); f.rect(-.48, .48, .3, 1.0, .06, "paint", .06, .03); f.lamp(-.42, -.3, .6, .86, .06, t=.02)
    box((-.1, -3.75, .8), (1.3, .9, 1.1), .06, m="paint"); F((-.1, -4.2, .3), X, Z).louv(-.45, .45, .2, .8, 5, 0, .04); hose([(.4, -3.6, 1.2), (1.2, -3.2, 1.4), (1.1, -2.2, 1.0), (.4, -.6, .8)], .11); n0 = len(sk.OBJ); lug(4.1, 2.9, .4); rep(n0, QUAD); body = part("Silo")
    # 도는 주둥이, 배출 팔, 배출문
    cyl((0, 0, 9.75), (0, 0, 9.98), .5, 16, .03, m="gun"); poly([(-.75, 9.98), (.3, 9.98), (1.95, 9.25), (2.55, 9.25), (2.55, 9.5), (.45, 10.45), (-.75, 10.45)], -.28, .28, .04, m="paint"); cyl((2.25, 0, 9.3), (2.25, 0, 8.86), .33, 14, .02, .38, m="dark"); g_ = F((.45, 0, 10.45), Y, (2.1, 0, -.95)); [g_.rect(-.24, .24, .1 + .75 * k, .75 + .75 * k, .04, "paint2", .05, .02) for k in range(3)]; box((-.85, 0, 10.2), (.3, .7, .6), .05, m="dark"); cyl((.0, 0, 10.45), (0, 0, 10.6), .1, 10, m="dark"); cyl((0, 0, 10.6), (0, 0, 10.72), .07, 10, m="EmitAmber"); xf(0, rz(60)); spout = part("Spout")
    poly([(4.55, .9), (5.0, .95), (6.0, .62), (6.12, .4), (5.95, .32), (4.55, .5)], -.36, .36, .035, m="gun"); g_ = F((5.0, 0, .955), Y, (1.0, 0, -.33)); g_.rect(-.28, .28, .06, .75, .04, "paint", .05, .02); g_.hazard(-.28, .28, .82, .96, 5, .0); cyl((4.6, -.42, .8), (4.6, .42, .8), .08, 10, m="steel"); chute = part("Chute"); box((4.76, 0, 1.12), (.06, .7, .42), .02, m="hazard"); box((4.76, 0, 1.36), (.1, .3, .08), .015, m="steel"); gate = part("Gate")
    seq = [(0, 0), (1.2, 0), (2.6, 122), (2.8, 119), (3, 120), (5.4, 120), (6.8, 242), (7, 239), (7.2, 240), (9.6, 240), (11, 362), (11.2, 359), (11.4, 360), (12, 360)]
    M = dict(Idle=clip(6, dict(Spout=R("z", (0, 0), (2, 1.5), (4, -1.5), (6, 0))), True), Work=clip(12, dict(Spout=R("z", *seq), Chute=R("y", (0, 0), (.8, 14), (1.0, 12), (10, 12), (11, 0), (12, 0)), Gate=T("z", (0, 0), (1.1, 0), (1.7, .42), (1.9, .4), (9.2, .4), (9.7, -.02), (9.9, 0), (12, 0))), True, [(2.8, "thud"), (3.2, "steam"), (7, "thud"), (7.4, "steam"), (11.2, "thud")]))
    go(name, out, [body, spout, chute, gate], dict(Spout=(0, 0, 9.75), Chute=(4.6, 0, .8), Gate=(4.76, 0, 1.12)), None, M, dict(Use=(5.4, 1.2, 0), Out=(6.3, 0, 0), Fx=(6.05, 0, .4), Ladder=(2.6, 0, .25), Top=(.9, -.6, 8.6)), men=[(6.4, -1.8, 0)], outs=[("front", (17, -13, 7), (0, 0, 4.9), 30), ("rear", (-17, -11, 9), (0, 0, 4.9), 30), ("near", (9, -5, 1.8), (0, 0, 4), 22)], film=[("Work", 4, (13, -11, 13), (0, 0, 6.5), 32, False)])

# ---------- 감시탑 ----------
def bld_watchtower(out, name):
    """세 단으로 솟는 기둥, 벌어진 다리 넷, 팔각 망루. 접으면 키가 준다. 뒤쪽(-X) 사다리, 지붕 앞에 탐조등."""
    K = [(0, octa(1.15, .34)), (.3, octa(1.15, .34)), (1.0, octa(1.05, .3)), (1.35, octa(.8, .24))]; loft(K, "dark"); n0 = len(sk.OBJ)
    for R_, m, t, bo in ((K[:2], "gun", .07, 0), (K[1:3], "paint", .09, 1), (K[2:4], "shell", .05, 0)):
        def one(f, a, b, H): p = trap(a, b, H, .015, H - .015); f.pan(p, t, m, .03); bo and a > .5 and f.bolts(inset(p, .12), t, .03)
        octs(R_, (2, 3), one)
    rep(n0, Q3)
    def stage(z0, z1, w, m, m2):
        n0 = len(sk.OBJ); loft([(z0, octa(w, w * .3)), (z1, octa(w, w * .3))], "dark"); low(n0, .5); n0 = len(sk.OBJ); f = F((w, 0, z0), Y, Z); H = z1 - z0; q = w * .7 - .05; n = max(1, round(H / 1.35)); [f.rect(-q, q, .08 + (H - .4) / n * j, .02 + (H - .4) / n * (j + 1), .05, m if j % 2 else m2, .06, .025) for j in range(n)]; f.rect(-w * .72, w * .72, H - .3, H, .12, "gun", 0, .03); f.bolts([(-q + .06, H - .15), (q - .06, H - .15)], .12, .03); rep(n0, Q3); loft([(z1 - .3, octa(w + .11, w * .36)), (z1, octa(w + .11, w * .36))], "gun")
    def rungs(x, z0, z1, w, face, zs): ladder(x, 0, z0, z1, d=(0, 1), w=w); [box(((x - face) / 2, s * w, z), (abs(x + face), .05, .07), .01, m="dark") for s in (-1, 1) for z in zs]
    stage(1.3, 4.3, .72, "paint", "paint2"); rungs(-1.32, .1, 4.2, .24, .72, (1.6, 4.0)); f = F((1.14, 0, .3), Y, Z); f.rect(-.4, .4, .1, .6, .14, "gun", .05, .03); f.lamp(-.3, .0, .42, .48, .14, t=.015); f.rect(.1, .32, .2, .5, .03, "dark", .03, .01, .14); base = part("Watchtower")
    # 길게 벌어지는 버팀다리(대각선)
    poly([(.0, 1.0), (.18, 1.18), (2.45, .42), (2.6, .2), (2.3, .16), (.0, .66)], -.13, .13, .025, m="gun"); g = F((.18, 0, 1.18), Y, (2.27, 0, -.76)); g.rect(-.17, .17, .1, 1.2, .06, "paint", .05, .03); g.rect(-.15, .15, 1.28, 2.2, .05, "paint2", .05, .03); g.bolts([(0, .22), (0, 1.08), (0, 2.08)], .06, .028); loft([(0, octa(.36, .11)), (.06, octa(.36, .11)), (.17, octa(.15, .04))], "dark", M=mv(2.4, 0, 0)); cyl((2.4, 0, .08), (2.4, 0, .4), .08, 10, m="steel"); cyl((0, -.2, .85), (0, .2, .85), .1, 12, .01, m="steel"); M1 = rz(45) @ mv(1.12, 0, 0); xf(0, M1); l1 = part("Leg_1"); LG = [l1] + [twin(f"Leg_{k + 1}", l1, rz(90 * k)) for k in (1, 2, 3)]; piv = {f"Leg_{k + 1}": tuple(rz(90 * k) @ M1 @ Vector((0, 0, .85))) for k in range(4)}
    stage(1.7, 6.6, .56, "shell", "paint2"); rungs(-1.2, 3.6, 6.5, .2, .56, (4.6, 6.3)); s2 = part("Stage_2"); zf = 9.4; stage(4.4, 8.9, .42, "paint", "paint2"); rungs(-1.08, 5.9, zf + 1.0, .24, .42, (7.0, 8.4))
    # 망루: 사다리 구멍이 있는 바닥, 기운 난간벽, 겹지붕
    O = lambda e, c=.62: octa(1.75 + e, c); B0 = O(-.1); W_ = cut2(B0, 1, 0, -.55); fl = [cut2(B0, -1, 0, .55), cut2(W_, 0, -1, -.36), cut2(W_, 0, 1, -.36), cut2(cut2(cut2(W_, 1, 0, -1.45), 0, 1, .36), 0, -1, .36)]; [F((0, 0, zf - .15), X, Y).pan(p, .15, "gun", .012, 0, True) for p in fl if len(p) > 2]
    n0 = len(sk.OBJ); poly([(.4, zf - .65), (.5, zf - .7), (1.6, zf - .22), (1.6, zf - .14), (.4, zf - .14)], -.07, .07, .015, m="gun"); rep(n0, [rz(90), rz(-90)]); t = top(zf); [t.strip((-.35 + .3 * k, -1.2), (-.35 + .3 * k, 1.2), .06, .01, "steel", .003) for k in range(6)]; [box((-1.0, s * .4, zf + .02), (.95, .05, .05), .008, m="hazard") for s in (-1, 1)]; lo, hi = (zf - .05, O(-.06)), (zf + 1.05, O(.14))
    def wall(f, a, b, H): f.pan([(-a, 0), (a, 0), (b, H), (-b, H)], .05, "dark", .01, 0, True); p = trap(a, b, H, .03, H - .06); f.pan(p, .09, "paint", .045, .05); f.bolts(inset(p, .13), .14, .03); f.rect(-b - .02, b + .02, H - .07, H + .06, .22, "gun", 0, .03, -.05, True); a > .9 and f.rect(-.55, .55, .3, .8, .05, "paint2", .12, .025, .14); F(f.at(0, 0, 0), -f.u, f.v).pan(trap(a, b, H, .1, H - .1, .08), .03, "paint2", .015)
    n0 = len(sk.OBJ); octs((lo, hi), (2, 3), wall); rep(n0, Q3); n0 = len(sk.OBJ); box((0, 0, 0), (.15, .24, 1.3), .025, m="gun"); xf(n0, mv(1.42, 1.42, zf + 1.65) @ rz(45)); rep(n0, QUAD); ro = [(zf + 2.25, O(.0)), (zf + 2.32, O(.42, .78)), (zf + 2.5, O(.42, .78)), (zf + 2.85, O(-.5, .45))]; loft(ro, "dark"); n0 = len(sk.OBJ); octs(ro[1:3], (2, 3), lambda f, a, b, H: f.pan(trap(a, b, H, 0, H), .05, "gun", .02)); octs(ro[2:4], (2, 3), lambda f, a, b, H: f.pan(trap(a, b, H, 0, H), .06, "paint", .03)); rep(n0, Q3); top(ro[3][0]).pan(O(-.6, .42), .05, "paint2", .02)
    F((0, 0, zf + 2.25), X, -Y).lamp(-.7, .7, -.08, .08, 0, "EmitWhite", .04); box((1.25, .0, zf + .95), (.5, 1.0, .5), .04, m="gun"); k = F((1.0, 0, zf + 1.21), -Y, (.45, 0, .1)); k.rect(-.42, .42, 0, .45, .05, "dark", .04, .02); k.lamp(-.34, .1, .1, .36, .05, t=.01); cyl((-.7, .7, ro[3][0]), (-.7, .7, ro[3][0] + 1.6), .02, 6, m="steel"); cyl((-.4, .9, ro[3][0]), (-.4, .9, ro[3][0] + 1.1), .015, 6, m="steel"); zl = ro[2][0] + .16; cyl((1.75, 0, zl - .18), (1.75, 0, zl), .24, 14, .02, m="gun"); s3 = part("Stage_3")
    cyl((1.75, 0, zl), (1.75, 0, zl + .1), .2, 14, .015, m="dark"); [box((1.75, s * .34, zl + .32), (.16, .06, .56), .02, m="gun") for s in (-1, 1)]; box((1.75, 0, zl + .1), (.22, .74, .08), .02, m="gun"); yaw = part("Yaw")
    loft([(-.3, octa(.17, .05)), (-.1, octa(.27, .08)), (.3, octa(.29, .09))], "gun", M=XY); ring((.3, 0, 0), X, .27, .03, 18, "dark"); cyl((.29, 0, 0), (.31, 0, 0), .24, 18, m="EmitWhite"); [box((.33, y, 0), (.02, .02, .48), 0, m="dark") for y in (-.1, .1)]; [box((-.02 + .1 * k, 0, .28), (.03, .3, .08), .005, m="dark") for k in range(3)]; cyl((0, -.37, 0), (0, .37, 0), .05, 10, m="steel"); xf(0, mv(1.75, 0, zl + .48) @ ry(16)); lamp = part("Lamp")
    piv.update(Stage_2=(0, 0, 1.7), Stage_3=(0, 0, 4.4), Yaw=(1.75, 0, zl), Lamp=(1.75, 0, zl + .48)); ax = {f"Leg_{k + 1}": (rz(90 * k + 45).to_3x3() @ Vector((0, -1, 0))) for k in range(4)}; D2, D3 = -2.0, -2.0
    M = dict(Idle=clip(12, dict(Yaw=R("z", (0, 0), (2.4, 52), (3.4, 52), (7.6, -52), (8.8, -52), (12, 0)), Lamp=R("y", (0, 0), (2.4, 5), (3.4, -4), (7.6, 5), (8.8, -2), (12, 0))), True), Deploy=clip(6.2, {**jackdrop(ax, .1, .15, 88), "Stage_2": T("z", (0, D2), (1.6, D2), (3.2, .05), (3.4, 0)), "Stage_3": T("z", (0, D3), (3.0, D3), (5.0, .06), (5.25, 0)), "Yaw": R("z", (0, 0), (5.3, 0), (5.8, 14), (6.2, 0)), "Lamp": R("y", (0, 60), (5.0, 60), (5.8, -3), (6.2, 0))}, events=[(.1, "steam"), (.85, "thud"), (1.3, "thud"), (3.2, "thud"), (5.0, "thud"), (5.8, "flash")]))
    go(name, out, [base, *LG, s2, s3, yaw, lamp], piv, dict(Stage_3="Stage_2", Yaw="Stage_3", Lamp="Yaw"), M, dict(Use=(-1.9, 0, 0), Ladder=(-1.7, 0, 0), Top=(0, 0, zf), Lamp=(2.1, 0, zl + .4), Fx=(0, 0, .5)), men=[(2.6, -1.8, 0)], outs=[("front", (18, -15, 5), (0, 0, 7), 32), ("rear", (-17, -13, 11), (0, 0, 6.8), 32), ("cab", (-1.0, -.6, zf + 1.65), (1.6, .3, zf + 1.1), 16)], film=[("Deploy", 5, (18, -15, 5), (0, 0, 7), 32, False)])

# ---------- 방어 진지 ----------
def bld_bunker(out, name):
    """낮고 넓은 쐐기꼴 진지. 앞 세 면(+X와 양 빗면)에 총안, 덮개가 위로 열린다. 드나드는 문은 뒤(-X)."""
    P = lambda e: [(-3.6 - e, -3.2 - e), (1.2 + e * .4, -4.0 - e), (3.7 + e, -1.7 - e * .4), (3.7 + e, 1.7 + e * .4), (1.2 + e * .4, 4.0 + e), (-3.6 - e, 3.2 + e)]; G = [(0, P(.9)), (.35, P(.85)), (1.22, P(.25)), (1.72, P(.18)), (1.95, P(.32)), (2.35, P(.05)), (2.62, P(-1.0))]
    n0 = len(sk.OBJ); loft(G[:3], "dark"); loft(G[4:], "dark"); loft([(1.22, P(-.7)), (1.95, P(-.7))], "dark", (0, 0)); low(n0, .4); sl, br, roof, band = G[1:3], G[4:6], G[5:7], (G[2], G[4])
    def plates(n, m, t, bo=1): return lambda f, a, b, H: [(f.pan(p, t, m if k != 1 or n < 3 else "paint2", min(.06, t * .5)), bo and f.bolts(inset(p, .15), t, .038)) for k, p in enumerate(split(a, b, H, n))]
    n0 = len(sk.OBJ); octs(sl, (3,), plates(2, "paint", .14)); octs(sl, (3,), lambda f, a, b, H: [f.strip((s * a * .85, .25), (s * a * .2, H - .25), .12, .05, "paint2", .02, .138) for s in (-1, 1)]); octs(br, (3,), plates(1, "paint", .1, 0)); octs(roof, (3,), plates(1, "shell", .08)); octs(sl, (4,), plates(3, "paint", .14)); octs(band, (4,), lambda f, a, b, H: ([f.pan(p, .12, "gun", .04, -.02, True) for p in split(a, b, H, 3)], f.louv(-.55, .55, .14, H - .14, 4, .1, .04))); octs(br, (4,), plates(2, "paint", .1, 0)); octs(roof, (4,), plates(2, "paint2", .08)); rep(n0, [SY])
    octs(sl, (2,), plates(2, "paint", .14)); octs(sl, (2,), lambda f, a, b, H: f.hazard(-1.3, 1.3, .1, .24, 16, .14)); octs(br, (2,), plates(2, "paint", .1, 0)); octs(roof, (2, 5), plates(1, "shell", .08)); octs(br, (5,), plates(2, "paint2", .1, 0)); skin(G[0], G[1], .06, "gun", .03, None, 0, .03, bolts=False); top(2.62).pan(inset(P(-1.0), .12), .06, "gun", .03)
    # 총안 사이 기둥과 안쪽
    n0 = len(sk.OBJ)
    for i in (3, 4): v = Vector(P(.1)[i]); a = math.atan2(v.y, v.x + 1.5); box((v.x - .16 * math.cos(a), v.y - .16 * math.sin(a), 1.585), (.42, .42, .74), .05, (0, 0, a), m="gun")
    rep(n0, [SY]); q = F((3.01, 0, 1.22), Y, Z); q.lamp(-1.0, 1.0, .55, .59, 0, "EmitRed", .02); [box((3.35, y, 1.33), (.4, .5, .2), .03, m="shell") for y in (-.9, .8)]; cyl((3.3, 0, 1.24), (3.3, 0, 1.45), .07, 10, m="steel"); box((3.4, 0, 1.55), (.62, .2, .22), .03, m="gun"); cyl((3.65, 0, 1.56), (3.98, 0, 1.56), .04, 10, m="dark")
    # 뒤 출입구: 옹벽 사이의 두꺼운 문
    box((-4.2, 0, 1.3), (1.3, 2.5, 2.6), .08, m="gun"); f = F((-4.85, 0, 0), -Y, Z); jamb(f, .75, .1, 2.42, .16, .02, "dark", .2); [f.rect(*sorted((s * .98, s * 1.24)), .2, 2.4, .08, "paint", .05, .035) for s in (-1, 1)]; f.lamp(-.25, .25, 2.48, 2.53, .16, "EmitRed", .02); n0 = len(sk.OBJ); poly([(-6.3, 0), (-4.4, 0), (-4.4, 1.7), (-4.9, 1.7), (-6.3, .7)], 1.3, 1.6, .03, m="paint2"); poly([(-6.36, .7), (-4.9, 1.74), (-4.4, 1.74), (-4.4, 1.86), (-4.95, 1.86), (-6.36, .84)], 1.24, 1.66, .02, m="gun"); rep(n0, [SY]); poly([(-4.85, .1), (-4.85, 0), (-5.7, 0)], -1.2, 1.2, 0, m="gun")
    octs(sl, (5,), lambda f, a, b, H: [f.pan(inset(ccw([(s * 1.35, .02), (s * a, .02), (s * b, H - .02), (s * 1.35, H - .02)]), .03), .14, "paint", .06) for s in (-1, 1)]); octs(band, (5,), lambda f, a, b, H: f.pan([(-a, 0), (a, 0), (b, H), (-b, H)], .08, "gun", .03, -.02, True)); box((-4.2, 0, 2.64), (1.1, 2.0, .1), .03, m="paint")
    n0 = len(sk.OBJ); cyl((-1.6, 1.4, 2.6), (-1.6, 1.4, 2.95), .3, 12, .03, m="gun"); cyl((-1.6, 1.4, 2.95), (-1.6, 1.4, 3.05), .42, 12, .03, .3, m="paint"); rep(n0, [SY]); cyl((.6, 0, 2.6), (.6, 0, 2.86), .5, 16, .04, m="gun"); n0 = len(sk.OBJ); lug(1.0, 2.7, 2.62); rep(n0, [SY, mv(-3.4, -.4, 0), SY @ mv(-3.4, -.4, 0)]); body = part("Bunker")
    parts, piv, axs = [body], {}, {}
    for k, i in enumerate((2, 1, 3)):
        (f, a, b, H), = frames((1.24, P(.40)), (1.93, P(.44)), (i,)); w = min(a, b) - .28
        if k < 2:
            f.rect(-w, w, .0, H, .1, "dark", .04, .02, 0, True); [f.rect(s * w / 2 - w / 2 + .06, s * w / 2 + w / 2 - .06, .07, H - .1, .07, "paint2", .08, .035, .1) for s in (-1, 1)]; f.rect(-w * .45, w * .45, .3, .38, .02, "rubber", 0, .0, .165); f.bolts([(s * w * q, z) for s in (-1, 1) for q in (.12, .9) for z in (.17, H - .2)], .17, .03); [cyl(f.at(s * w * .6 - .2, H, .04), f.at(s * w * .6 + .2, H, .04), .06, 10, m="steel") for s in (-1, 1)]; o = part(f"Shutter_{k + 1}")
        else: o = twin("Shutter_3", parts[-1], SY)
        parts.append(o); piv[f"Shutter_{k + 1}"] = tuple(f.at(0, H, .04)); axs[k] = -f.u
    cyl((.6, 0, 2.7), (.6, 0, 3.35), .16, 12, .01, m="steel"); loft([(3.3, octa(.24, .07)), (3.62, octa(.24, .07)), (3.7, octa(.18, .05))], "paint", M=mv(.6, 0, 0)); f = F((.84, 0, 3.3), Y, Z); f.rect(-.17, .17, .06, .26, .04, "dark", .03, .015); f.rect(-.13, .13, .1, .22, .01, "Glass", .02, 0, .04); f.rect(-.04, .04, .14, .18, .012, "EmitCoil", 0, 0, .04); parts.append(part("Periscope")); piv["Periscope"] = (.6, 0, 2.86)
    f = F((-4.86, 0, 0), -Y, Z); f.rect(-.73, .73, .12, 2.4, .08, "dark", .04, .015, 0, True); f.pan([(-.66, .2), (.66, .2), (.66, 1.0), (.3, 1.25), (-.66, 1.25)], .05, "paint", .03, .08); f.pan([(-.66, 1.33), (.34, 1.33), (.66, 1.08), (.66, 2.3), (-.66, 2.3)], .05, "paint2", .03, .08); f.grab(.45, 1.7, .4, .13, True, .02); [cyl(f.at(-.72, z - .15, .1), f.at(-.72, z + .15, .1), .05, 10, m="steel") for z in (.5, 2.0)]; parts.append(part("Door")); piv["Door"] = tuple(f.at(-.72, .12, .1))
    ang = lambda t0: ([(0, 0)] if t0 else []) + [(t0, 0), (t0 + .25, 6), (t0 + .4, 6), (t0 + 1.2, 98), (t0 + 1.4, 92), (t0 + 1.55, 94)]; tr = {f"Shutter_{k + 1}": axrot(axs[k], ang(t0), 6) for k, t0 in ((0, .3), (1, .0), (2, .65))}
    M = dict(Idle=clip(10, dict(Periscope=R("z", (0, 0), (2, 70), (3, 70), (5.5, -40), (6.2, -40), (8, -110), (8.6, -110), (10, 0))), True), Open=clip(2.4, {**tr, "Periscope": T("z", (0, 0), (.9, 0), (1.7, .27), (1.9, .25))}, events=[(.1, "steam"), (1.2, "thud"), (1.5, "thud"), (1.85, "thud")]), Start=clip(1.6, dict(Door=R("z", (0, 0), (.25, 0), (1.4, -104), (1.6, -100))), events=[(.1, "beep"), (1.4, "thud")]))
    go(name, out, parts, piv, None, M, dict(Use=(-6.2, 0, 0), Door=(-6.4, 0, 0), Fire_1=(4.1, 0, 1.58), Fire_2=(2.6, -3.1, 1.58), Fire_3=(2.6, 3.1, 1.58), Fx=(4.2, 0, 1.6)), men=[(5.4, -2.6, 0)], outs=[("front", (13, -10, 4.4), (0, 0, 1.2), 32), ("rear", (-14, -8, 6), (-.6, 0, 1.2), 32), ("open", (9, -4.5, 1.8), (1.5, -.4, 1.5), 28, "Open", 2.4)], film=[("Open", 4, (11, -9, 3), (1, -.4, 1.4), 34, False)])

# ---------- 교신탑 ----------
def bld_comm_tower(out, name):
    """30m 격자탑. 세 단이 솟고, 큰 접시가 탑 둘레를 돌며, 꼭대기 표시등이 깜박인다."""
    K = [(0, octa(1.7, .5)), (.35, octa(1.7, .5)), (2.3, octa(1.4, .4)), (2.7, octa(1.15, .34))]; loft(K, "dark"); P1 = lambda m, t: lambda f, a, b, H: f.pan(trap(a, b, H, .02, H - .02), t, m, .03)
    n0 = len(sk.OBJ); octs(K[:2], (2, 3), P1("gun", .08)); octs(K[1:3], (3,), P1("paint2", .08)); octs(K[2:4], (2, 3), P1("shell", .06)); rep(n0, Q3); n0 = len(sk.OBJ); octs(K[1:3], (4,), lambda f, a, b, H: ([f.pan(trap(a, b, H, *e), .1, "paint", .05) for e in ((.03, .95), (1.0, H - .03))], f.bolts([(s * (a - .2), z) for s in (-1, 1) for z in (.2, .8)], .1, .034), f.louv(-.6, .6, 1.15, 1.7, 5, .1, .04))); rep(n0, [SY]); octs(K[1:3], (6,), P1("paint", .1)); octs(K[1:3], (2,), lambda f, a, b, H: (f.rect(-.62, .62, .05, H - .06, .12, "gun", .06, .04), f.rect(-.5, .5, .15, 1.75, .04, "paint", .06, .02, .12), f.grab(.32, 1.0, .25, .16, True, .016), f.lamp(-.3, .1, 1.45, 1.52, .16, t=.015)))
    n0 = len(sk.OBJ); poly([(1.0, 2.5), (1.35, 2.85), (3.9, .5), (4.05, .2), (3.6, .16), (1.1, 2.1)], -.15, .15, .03, m="gun"); g = F((1.35, 0, 2.85), Y, (2.55, 0, -2.35)); [g.rect(-.2, .2, .15 + 1.1 * k, 1.17 + 1.1 * k, .07, "paint" if k != 1 else "paint2", .06, .035) for k in range(3)]; loft([(0, octa(.5, .15)), (.1, octa(.5, .15)), (.24, octa(.22, .07))], "dark", M=mv(3.8, 0, 0)); cyl((1.3, 0, .9), (2.9, 0, 1.3), .07, 8, m="steel"); xf(n0, rz(45)); rep(n0, Q3)
    def lattice(w, z0, n, h, r, m):
        """한 층(높이 h)을 만들고 n층 쌓는다."""
        n0 = len(sk.OBJ); cyl((w, w, z0), (w, w, z0 + h), r, 8, m=m); cyl((w, -w, z0 + .06), (w, w, z0 + h - .06), r * .5, 6, m="steel"); cyl((w, w, z0 + .06), (w, -w, z0 + h - .06), r * .5, 6, m="steel"); cyl((w, -w, z0), (w, w, z0), r * .6, 6, m="steel"); box((w, w, z0 + .03), (r * 3, r * 3, .12), .015, m="dark"); rep(n0, Q3); rep(n0, [mv(0, 0, h * k) for k in range(1, n)])
    def cap(w, z, r): n0 = len(sk.OBJ); box((w, 0, z), (r * 3, w * 2 + r * 3, .3), .03, m="gun"); F((w + r * 1.5, 0, z - .15), Y, Z).rect(-w * .7, w * .7, .04, .26, .04, "hazard", .04, .02); rep(n0, Q3)
    lattice(.95, 2.6, 4, 2.3, .085, "paint"); cap(.95, 11.85, .085); ladder(0, 1.12, .4, 11.6, d=(1, 0)); [cyl((-.7 + .12 * k, -.8, 2.4), (-.7 + .12 * k, -.8, 11.7), .035, 6, m=("rubber", "copper")[k]) for k in range(2)]; base = part("CommTower")
    lattice(.7, 11.2, 4, 2.1, .07, "paint2"); cap(.7, 19.65, .07); n0 = len(sk.OBJ); cyl((.5, -.5, 16.7), (.98, -.98, 16.7), .12, 10, m="dark"); cyl((.95, -.95, 16.7), (1.05, -1.05, 16.7), .62, 18, .03, m="gun"); cyl((1.05, -1.05, 16.7), (1.4, -1.4, 16.7), .62, 18, .02, .66, m="shell"); cyl((1.4, -1.4, 16.7), (1.41, -1.41, 16.7), .58, 18, m="fabric"); rep(n0, [rz(180)]); loft([(18.7, ngon(1.14, 20)), (19.05, ngon(1.14, 20)), (19.05, ngon(1.0, 20)), (18.7, ngon(1.0, 20)), (18.7, ngon(1.14, 20))], "gun", (0, 0)); n0 = len(sk.OBJ); box((.88, .0, 18.87), (.3, 1.0, .3), .03, m="dark"); rep(n0, Q3); s2 = part("Stage_2")
    lattice(.48, 19.3, 4, 1.8, .055, "paint"); cap(.48, 26.5, .055); n0 = len(sk.OBJ); box((.86, 0, 24.6), (.16, .42, 2.0), .04, m="shell"); [box((.6, 0, z), (.4, .1, .1), .01, m="dark") for z in (24.0, 25.2)]; F((.94, 0, 23.6), Y, Z).rect(-.15, .15, .15, 1.85, .02, "paint2", .04, .01); rep(n0, Q3); cyl((0, 0, 26.4), (0, 0, 28.0), .1, 10, r2=.06, m="gun"); n0 = len(sk.OBJ); box((.25, 0, 26.5), (.5, .08, .1), .01, m="dark"); rep(n0, Q3); cyl((0, 0, 28.0), (0, 0, 29.4), .045, 8, m="steel"); n0 = len(sk.OBJ); cyl((-.45, 0, 27.4), (.45, 0, 27.4), .02, 6, m="steel"); rep(n0, [mv(0, 0, .35) @ rz(90), mv(0, 0, .7)]); cyl((0, 0, 29.4), (0, 0, 29.5), .16, 12, .015, m="dark"); cyl((0, 0, 29.92), (0, 0, 30.0), .16, 12, .02, m="dark"); n0 = len(sk.OBJ); cyl((.14, 0, 29.48), (.14, 0, 29.94), .012, 6, m="steel"); rep(n0, Q3); s3 = part("Stage_3"); cyl((0, 0, 29.5), (0, 0, 29.9), .1, 12, .03, m="EmitRed"); bea = part("Beacon")
    n0 = len(sk.OBJ); box((.7, .7, 19.84), (.16, .16, .1), .02, m="dark"); cyl((.7, .7, 19.88), (.7, .7, 20.05), .06, 10, m="EmitRed"); rep(n0, [SXY]); bm_ = part("Beacon_Mid")
    # 도는 큰 접시(+X)
    loft([(18.6, ngon(1.42, 20)), (19.15, ngon(1.42, 20)), (19.15, ngon(1.17, 20)), (18.6, ngon(1.17, 20)), (18.6, ngon(1.42, 20))], "paint", (0, 0)); n0 = len(sk.OBJ); F((1.4, 0, 18.6), Y, Z).rect(-.18, .18, .08, .46, .05, "gun", .03, .02); rep(n0, [rz(60 * k) for k in range(1, 6)]); [poly([(1.2, 18.65), (2.0, 18.5), (2.2, 18.9), (2.0, 19.25), (1.2, 19.1)], *sorted((s * .3, s * .42)), .02, m="gun") for s in (-1, 1)]; box((-1.7, 0, 18.88), (.7, .9, .6), .06, m="shell"); yaw = part("Yaw")
    D = lambda r: .2 * r * r; rs = (.2, .7, 1.25, 1.8); bm = bmesh.new(); t0, t1 = pi / 6 * .03, pi / 6 * .97; Fr = [[bm.verts.new((D(r_) + d, r_ * math.cos(t_), r_ * math.sin(t_))) for t_ in (t0, (t0 + t1) / 2, t1)] for d in (0, -.07) for r_ in rs]
    for i in range(3):
        for j in range(2): bm.faces.new((Fr[i][j], Fr[i][j + 1], Fr[i + 1][j + 1], Fr[i + 1][j])); bm.faces.new((Fr[i + 4][j + 1], Fr[i + 4][j], Fr[i + 5][j], Fr[i + 5][j + 1]))
        for j in (0, 2): bm.faces.new((Fr[i][j], Fr[i + 1][j], Fr[i + 5][j], Fr[i + 4][j]))
    for i in (0, 3): [bm.faces.new((Fr[i][j], Fr[i][j + 1], Fr[i + 4][j + 1], Fr[i + 4][j])) for j in range(2)]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "shell"); poly([(-.25, .15), (.0, .2), (D(1.0) - .08, 1.0), (D(1.75) - .08, 1.75), (D(1.75) - .16, 1.75), (D(.9) - .3, .9)], -.03, .03, .008, m="gun"); rep(0, [Matrix.Rotation(pi / 6 * k, 4, "X") for k in range(1, 12)]); cyl((-.5, 0, 0), (.08, 0, 0), .26, 14, .03, m="gun"); n0 = len(sk.OBJ); cyl((D(1.3), 1.3, 0), (1.35, .06, 0), .025, 6, m="steel"); rep(n0, [Matrix.Rotation(pi * 2 / 3 * k, 4, "X") for k in (1, 2)]); cyl((1.25, 0, 0), (1.55, 0, 0), .12, 12, .02, m="paint"); cyl((1.22, 0, 0), (1.25, 0, 0), .1, 12, m="EmitCoil"); cyl((-.3, -.45, 0), (-.3, .45, 0), .1, 12, .01, m="steel"); xf(0, mv(2.35, 0, 18.9) @ ry(-14)); dish = part("Dish")
    S3 = lambda L: [(t_, (v,) * 3) for t_, v in L]; bk = [q for k in range(4) for q in ((2 * k, 1), (2 * k + .9, 1), (2 * k + 1, .02), (2 * k + 1.9, .02))]; bl = dict(scale=S3(bk + [(8, 1)]), ease="linear"); b2 = dict(scale=S3([(t_, 1.02 - v) for t_, v in bk + [(8, 1)]]), ease="linear"); D2, D3 = -3.7, -3.6
    piv = dict(Stage_2=(0, 0, 11.2), Stage_3=(0, 0, 19.3), Yaw=(0, 0, 18.88), Dish=(2.06, 0, 18.83), Beacon=(0, 0, 29.7), Beacon_Mid=(0, 0, 19.95)); M = dict(Idle=clip(8, dict(Beacon=bl, Dish=R("y", (0, 0), (4, 2), (8, 0))), True), Work=clip(16, dict(Yaw=R("z", (0, 0), (5, 150), (6.5, 150), (12, 300), (13, 300), (16, 360)), Dish=R("y", (0, 0), (5, -8), (6.5, 6), (12, -5), (13, 3), (16, 0)), Beacon=dict(scale=S3(bk + [(t_ + 8, v) for t_, v in bk] + [(16, 1)]), ease="linear")), True, [(5, "beep"), (12, "beep")]),
             Deploy=clip(9, dict(Stage_2=T("z", (0, D2), (.6, D2), (4.0, .1), (4.3, 0)), Stage_3=T("z", (0, D3), (4.0, D3), (7.4, .1), (7.7, 0)), Yaw=R("z", (0, -120), (4.4, -120), (7.6, 3), (8.0, 0)), Dish=R("y", (0, 40), (4.6, 40), (7, -3), (7.4, 0)), Beacon=dict(scale=S3([(0, .02), (8.0, .02), (8.1, 1), (8.4, 1), (8.5, .02), (8.8, .02), (8.9, 1)]), ease="linear")), events=[(.1, "steam"), (4.0, "thud"), (7.4, "thud"), (8.1, "flash")]))
    go(name, out, [base, s2, s3, bea, bm_, yaw, dish], piv, dict(Stage_3="Stage_2", Beacon="Stage_3", Beacon_Mid="Stage_2", Yaw="Stage_2", Dish="Yaw"), M, dict(Use=(2.8, 0, 0), Beacon=(0, 0, 29.7), Fx=(0, 0, 2.8)), men=[(4.2, -2.2, 0)], outs=[("front", (34, -26, 8), (0, 0, 14.5), 30), ("base", (10, -7.5, 1.8), (0, 0, 3.6), 24), ("mid", (11, -9, 15), (.4, 0, 18.3), 32), ("top", (5, -4, 27), (0, 0, 27), 28)], film=[("Deploy", 4, (34, -26, 8), (0, 0, 14.5), 30, False)])

# ---------- 연료 저장소 ----------
def bld_fuel_depot(out, name):
    """눕힌 장갑 탱크 셋(아래 둘, 위 하나), 펌프, 앞(+X)으로 뻗는 급유 팔."""
    SK = octa(5.2, .8, 4.2); n0 = len(sk.OBJ); loft([(0, SK), (.25, SK)], "dark"); low(n0, .35); skin((.02, SK), (.24, SK), .08, "gun", .03, None, 0, .03, bolts=False); t = top(.25); [t.rect(.65 + 1.5 * k, 2.1 + 1.5 * k, -3.9 + 1.97 * j, -1.97 + 1.97 * j, .025, "gun" if (j + k) % 2 else "dark", .06, .01) for k in range(3) for j in range(4)]; [t.hazard(.7, 5.0, s * 4.05 - .07, s * 4.05 + .07, 18, 0) for s in (-1, 1)]
    # 탱크(축 = Y): 하나 굽고 둘 베낀다
    r = 1.22; N = 16; g = lambda q: ngon(q, N, pi / N); YL = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))); n0 = len(sk.OBJ); loft([(-3.55, g(.45)), (-3.45, g(.8)), (-3.2, g(1.1)), (-2.9, g(r)), (2.9, g(r)), (3.2, g(1.1)), (3.45, g(.8)), (3.55, g(.45))], "paint2", M=YL); a_ = r * math.cos(pi / N); h = a_ * math.tan(pi / N); n1 = len(sk.OBJ); f = F((a_, 0, 0), Y, Z); [f.rect(-2.85 + 1.44 * k, -1.47 + 1.44 * k, -h + .012, h - .012, .05, "paint" if k % 3 else "shell", 0, .018) for k in range(4)]; rep(n1, [Matrix.Rotation(2 * pi / N * k, 4, "Y") for k in range(1, N)])
    n1 = len(sk.OBJ); loft([(-.09, g(r + .03)), (-.09, g(r + .13)), (.09, g(r + .13)), (.09, g(r + .03))], "gun", (0, 0), M=YL); rep(n1, [mv(0, y, 0) for y in (-2.85, -1.44, 1.44, 2.85)]); n1 = len(sk.OBJ); cyl((0, -3.5, 0), (0, -3.72, 0), .34, 14, .03, m="gun"); ring((0, -3.8, 0), Y, .26, .03, 16, "hazard"); cyl((0, -3.72, 0), (0, -3.84, 0), .05, 8, m="steel"); box((0, -3.8, 0), (.5, .03, .04), .006, m="hazard"); [box((.72 * math.cos(q), -3.42, .72 * math.sin(q)), (.34, .12, .34), .04, (0, -q, 0), m="paint") for q in (pi / 4, pi * 3 / 4, pi * 5 / 4, pi * 7 / 4)]; rep(n1, [SY]); cyl((0, .7, r), (0, .7, r + .28), .3, 14, .02, m="gun"); cyl((0, .7, r + .28), (0, .7, r + .36), .36, 14, .02, m="paint2"); xf(n0, mv(-3.6, 0, 1.75)); rep(n0, [mv(2.72, 0, 0), mv(1.36, 0, 2.28)])
    n0 = len(sk.OBJ); box((-2.25, 0, .5), (5.6, .36, .5), .03, m="gun"); [poly([(x + 1.2, .3), (x + 1.5, .3), (x + 1.5, 2.3), (x + 1.36, 2.6), (x + 1.22, 2.3)], -.16, .16, .025, m="gun") for x in (-6.32, -3.6, -.88)]; [poly(L if s > 0 else L[::-1], -.14, .14, .025, m="gun") for s in (-1, 1) for L in ([(-2.24 + s * .3, 2.35), (-2.24 + s * 1.9, 2.35), (-2.24 + s * 1.5, 3.9), (-2.24 + s * 1.28, 3.9)],)]; rep(n0, [mv(0, 2.1, 0), mv(0, -2.1, 0)])
    # 펌프, 관, 조작대
    box((1.7, 2.6, .85), (1.5, 1.7, 1.15), .07, m="gun"); f = F((2.45, 2.6, .28), Y, Z); f.rect(-.75, .75, .12, 1.05, .06, "paint", .08, .035); f.louv(-.6, .05, .3, .85, 5, .06, .03); f.lamp(.2, .6, .74, .8, .06, "EmitAmber", .02); top(1.43).rect(1.1, 2.3, 1.9, 3.3, .05, "paint2", .08, .025); cyl((1.7, 1.75, .85), (1.7, .55, .85), .3, 14, .03, m="shell"); [cyl((1.7, y, .85), (1.7, y + .08, .85), .37, 14, .01, m="steel") for y in (.6, 1.4)]; hose([(-.88, 3.6, 1.75), (-.6, 4.0, 1.6), (.4, 3.9, .9), (1.0, 3.0, .8)], .11, "steel"); hose([(-2.2, 3.6, 4.0), (-1.0, 4.0, 3.4), (.2, 3.7, 1.6), (1.1, 3.2, 1.2)], .11, "copper"); hose([(1.7, .6, .85), (1.7, .0, .8), (2.2, -.4, .7), (2.8, -.7, .6)], .12, "steel"); box((3.9, 1.35, .85), (.5, .8, 1.2), .05, m="gun"); k = F((4.12, 1.35, 1.45), Y, (-.4, 0, .22)); k.rect(-.36, .36, 0, .44, .05, "dark", .03, .02); k.lamp(-.28, .12, .12, .34, .05, t=.01); k.bolts([(.24, .15), (.24, .3)], .05, .035, "orange")
    for y in (-3.2, -2.75): cyl((1.6, y, .25), (1.6, y, 1.7), .19, 12, .05, m="orange"); cyl((1.6, y, 1.7), (1.6, y, 1.86), .06, 8, m="steel")
    box((1.6, -2.97, 1.1), (.46, 1.0, .1), .015, m="dark"); railing([(.75, -4.0), (4.6, -4.0)], .25); railing([(.75, 4.0), (4.6, 4.0)], .25); n0 = len(sk.OBJ); lug(4.75, 3.6, .38); rep(n0, [mv(-9.7, 0, 0), SY @ mv(-9.7, 0, 0), SY]); n0 = len(sk.OBJ); box((5.0, 2.6, .8), (.24, .24, 1.1), .04, m="hazard"); rep(n0, [mv(0, -5.2, 0)]); cyl((3.0, -.8, .25), (3.0, -.8, .75), .62, 18, .04, m="gun"); top(.75).bolts([(3 + a, -.8 + b) for a, b in ngon(.56, 8)], 0, .03); cyl((-2.24, 0, 5.3), (-2.24, 0, 5.75), .08, 10, m="dark"); cyl((-2.24, 0, 5.75), (-2.24, 0, 5.87), .07, 10, m="EmitAmber"); poly([(5.2, .0), (5.9, 0), (5.2, .25)], -1.6, 1.6, .008, m="gun"); body = part("FuelDepot")
    # 급유 팔: 돌림대 - 큰 팔 - 뻗는 팔 - 노즐
    ox, oy = 3.0, -.8; cyl((ox, oy, .75), (ox, oy, 1.0), .5, 18, .03, m="dark"); poly([(ox - .5, 1.0), (ox + .42, 1.0), (ox + .3, 2.6), (ox + .1, 2.95), (ox - .2, 2.95), (ox - .5, 2.3)], oy - .3, oy + .3, .05, m="paint"); [F((ox, oy + s * .3, 1.0), X * -s, Z).rect(-.24, .3, .25, 1.2, .05, "shell", .06, .025) for s in (-1, 1)]; cyl((ox, oy - .42, 2.65), (ox, oy + .42, 2.65), .17, 14, .015, m="steel"); box((ox - .62, oy, 1.6), (.3, .5, .8), .05, m="dark"); arm = part("Arm_Base"); AM = mv(ox, oy, 2.65) @ ry(-12)
    # 큰 팔은 두 갈래 판이라 돌림대 머리를 감싼다
    prism([(-.2, -.2), (.2, -.2), (.24, .0), (.2, .22), (-.2, .22), (-.24, .0)], .5, 3.0, "gun", .025); [poly([(-.55, -.24), (.8, -.2), (.8, .22), (-.55, .24)], *sorted((s * .31, s * .4)), .02, m="gun") for s in (-1, 1)]; box((.72, 0, 0), (.3, .8, .4), .04, m="gun"); [box((1.4 + 1.1 * k, 0, .24), (1.0, .34, .05), .015, m="paint" if k else "paint2") for k in range(2)]; [F((1.9, s * .235, 0), X * -s, Z).rect(-.95, .95, -.07, .09, .03, "paint", .04, .015) for s in (-1, 1)]; box((-.72, 0, 0), (.45, .82, .55), .05, m="shell"); hose([(.75, .0, .2), (1.0, 0, .4), (1.9, 0, .34), (2.8, 0, .42), (3.0, 0, .3)], .06); [box((x, 0, .32), (.08, .22, .16), .01, m="dark") for x in (1.3, 2.4)]; xf(0, AM); boom = part("Boom")
    prism([(-.13, -.13), (.13, -.13), (.13, .13), (-.13, .13)], 1.2, 3.75, "steel", .015); box((3.75, 0, 0), (.36, .4, .36), .04, m="gun"); cyl((3.75, -.26, 0), (3.75, .26, 0), .1, 12, .01, m="steel"); xf(0, AM); ext = part("Extender"); tip = AM @ Vector((3.75, 0, 0))
    cyl(tip - Z * .12, tip - Z * .75, .085, 12, m="rubber"); box(tip - Z * .2, (.24, .26, .24), .03, m="dark"); cyl(tip - Z * .75, tip - Z * 1.0, .16, 14, .02, m="hazard"); cyl(tip - Z * 1.0, tip - Z * 1.22, .12, 14, .01, .09, m="steel"); cyl(tip - Z * .98, tip - Z * 1.0, .165, 14, m="EmitAmber"); [cyl(tip + Vector((s * .1, 0, -.8)), tip + Vector((s * .34, 0, -.8)), .02, 6, m="steel") for s in (-1, 1)]; ring(tip - Z * .8, Z, .34, .022, 16, "steel"); noz = part("Nozzle")
    ring((0, 0, 0), Y, .24, .028, 18, "hazard"); [box((0, 0, 0), (.46, .03, .04), .006, (0, a, 0), m="hazard") for a in (0, pi / 3, -pi / 3)]; cyl((0, -.2, 0), (0, .05, 0), .035, 8, m="steel"); xf(0, mv(1.7, 3.62, .95)); val = part("Valve")
    piv = dict(Arm_Base=(ox, oy, .75), Boom=(ox, oy, 2.65), Extender=tuple(AM @ Vector((3, 0, 0))), Nozzle=tuple(tip), Valve=(1.7, 3.62, .95)); d = AM.to_3x3() @ X; E = lambda k: tuple(round(v * k, 4) for v in d); by = [(0, 0), (1.0, 0), (2.6, 15), (2.8, 13), (7.5, 13), (9.0, -1), (9.3, 0), (12, 0)]
    M = dict(Work=clip(12, dict(Valve=R("y", (0, 0), (.9, 360), (8.2, 360), (9.2, 0), (12, 0)), Arm_Base=R("z", (0, 0), (.4, 0), (2.2, -34), (2.5, -32), (8.6, -32), (10.8, 1.5), (11.2, 0), (12, 0)), Boom=R("y", *by), Nozzle=R("y", *[(t_, -v) for t_, v in by]), Extender=dict(pos=[(0, (0, 0, 0)), (2.4, (0, 0, 0)), (3.8, E(.95)), (4.0, E(.92)), (7.0, E(.92)), (8.2, (0, 0, 0)), (12, (0, 0, 0))])), True, [(.2, "beep"), (3.9, "thud"), (4.4, "steam"), (7.0, "steam"), (11, "thud")]), Idle=clip(5, dict(Nozzle=R("x", (0, 0), (1.25, 1.6), (3.75, -1.6), (5, 0))), True),
             Deploy=clip(3.6, dict(Boom=R("y", (0, 14), (.3, 14), (1.8, -4), (2.1, 0)), Nozzle=R("y", (0, -14), (.3, -14), (1.8, 4), (2.1, 0)), Arm_Base=R("z", (0, -80), (1.2, -80), (2.8, 4), (3.2, 0)), Extender=dict(pos=[(0, E(-.55)), (1.6, E(-.55)), (2.9, E(.04)), (3.2, (0, 0, 0))])), events=[(.2, "steam"), (2.8, "thud")]))
    go(name, out, [body, arm, boom, ext, noz, val], piv, dict(Boom="Arm_Base", Extender="Boom", Nozzle="Extender"), M, dict(Use=(4.9, 1.35, .25), Out=(7.0, -.8, 0), Fx=tuple(tip - Z * 1.25)), men=[(6.0, 2.4, 0)], outs=[("front", (16, -11, 6), (0, 0, 2.2), 32), ("rear", (-14, -12, 9), (0, 0, 2.2), 32), ("near", (9.5, 5, 1.8), (0, 0, 2.2), 24)], film=[("Work", 6, (13, -10, 5), (2, 0, 2), 34, False)])

# ---------- 기밀실 ----------
def bld_airlock(out, name):
    """짧은 터널. 바깥문(+X)이 닫혀야 안문(-X)이 열린다. 뒤끝은 다른 건물에 붙이는 주름 고리."""
    PO = sym([(1.95, .1), (1.95, 2.3), (1.35, 3.1)]); PI = sym([(1.4, .1), (1.4, 2.25), (.98, 2.72)]); n0 = len(sk.OBJ); shell(PO, PI, -2.2, 2.2); box((0, 0, .08), (5.4, 3.7, .13), 0, m="dark"); low(n0, .4); HB = [mv(2.2, 0, 0)]
    n0 = len(sk.OBJ); f, H = fac(PO, 0, -1.1); f.rect(-.94, .94, .06, 1.05, .12, "paint", .12, .05); f.rect(-.94, .94, 1.12, H - .05, .08, "paint2", .1, .04); f.bolts([(a, b) for a in (-.8, .8) for b in (.2, .9)], .12, .032); f.louv(-.55, .55, 1.3, 1.95, 5, .08, .04); f, H = fac(PO, 1, -1.1); f.rect(-.94, .94, .05, H - .05, .08, "paint", .1, .04); f.bolts([(a, b) for a in (-.8, .8) for b in (.18, H - .18)], .08, .03); rep(n0, [SY]); f, H = fac(PO, 2, -1.1); f.rect(-.94, .94, .05, H - .05, .08, "shell", .1, .04); rep(n0, HB); G = grown(PO, .16, 0); shell(G, PO, -.14, .14, "gun"); n0 = len(sk.OBJ); fac(G, 0, 0)[0].lamp(-.04, .04, 1.2, 1.9, .0, "EmitCoil", .03); rep(n0, [SY])
    # 안: 분사구, 난간, 등
    n0 = len(sk.OBJ); t = top(.145); [t.rect(-2.15 + 1.08 * k, -1.13 + 1.08 * k, .02, 1.36, .02, "gun", .05, .008) for k in (0, 1)]; [t.strip((-2.05 + .16 * k, .2), (-2.05 + .16 * k, 1.15), .07, .012, "steel", .003, .02) for k in range(13)]; f, H = fac(PI, 0, -1.1, True); f.rect(-1.02, 1.02, .1, 1.0, .05, "paint2", .08, .02); f.rect(-1.02, 1.02, 1.08, H - .06, .04, "paint", .08, .02); [f.rect(a - .16, a + .16, 1.4, 1.95, .05, "gun", .04, .02, .04) for a in (-.6, .6)]; [cyl(f.at(a, z, .08), f.at(a, z, .14), .055, 10, .0, .035, m="steel") for a in (-.6, .6) for z in (1.55, 1.8)]; f.lamp(-.2, .2, 1.65, 1.7, .04, "EmitAmber", .02); f, H = fac(PI, 1, -1.1, True); f.rect(-1.02, 1.02, .05, H - .05, .03, "paint2", .06, .015); f.lamp(-.8, .8, H / 2 - .06, H / 2 + .06, .03, "EmitWhite", .03); rep(n0, [SY]); f, H = fac(PI, 2, -1.1, True); f.rect(-1.02, 1.02, .05, H - .05, .04, "gun", .05, .015); f.louv(-.7, .7, .5, H - .5, 5, .04, .02); rep(n0, HB)
    n0 = len(sk.OBJ); cyl((-2.1, 1.26, 1.12), (2.1, 1.26, 1.12), .025, 8, m="steel"); [cyl((x, 1.26, 1.12), (x, 1.38, 1.12), .02, 6, m="steel") for x in (-2, 0, 2)]; rep(n0, [SY]); g = F((0, 1.4, 1.2), X, Z); g.rect(-.2, .2, .1, .65, .1, "gun", .04, .02); g.rect(-.15, .15, .35, .58, .006, "EmitCoil", .02, 0, .1); g.bolts([(-.08, .22)], .1, .035, "EmitGreen"); g.bolts([(.08, .22)], .1, .035, "EmitRed")
    # 문틀 둘: 속이 빈 겹벽에 문짝이 숨는다
    n0 = len(sk.OBJ); C = [(-2.1, .05), (2.1, .05), (2.1, 2.45), (1.5, 3.25), (-1.5, 3.25), (-2.1, 2.45)]; CS = [cut2(C, 1, 0, -.78), cut2(C, -1, 0, -.78), cut2(cut2(cut2(C, 1, 0, .78), -1, 0, .78), 0, -1, -2.5)]
    for x0, x1 in ((2.2, 2.42), (2.66, 2.86)): [F((x0, 0, 0), Y, Z).pan(p, x1 - x0, "gun", .02, 0, True) for p in CS]
    [box((2.54, s * 2.0, 1.3), (.26, .2, 2.4), .0, m="dark") for s in (-1, 1)]; box((2.54, 0, 2.88), (.26, 2.8, .66), .0, m="dark"); box((2.54, 0, .08), (.7, 1.56, .13), .0, m="dark"); f = F((2.86, 0, 0), Y, Z)
    for s in (-1, 1): sq = lambda L: inset(ccw([(s * a, b) for a, b in L]), .04); f.pan(sq([(.9, .15), (2.02, .15), (2.02, 1.3), (.9, 1.3)]), .1, "paint", .05); f.pan(sq([(.9, 1.36), (2.02, 1.36), (2.02, 2.4), (1.48, 3.12), (.9, 3.12)]), .08, "paint2", .045); f.bolts([(s * a, z) for a in (1.04, 1.86) for z in (.32, 1.14)], .1, .034); f.rect(*sorted((s * .78, s * .88)), .15, 2.55, .14, "gun", 0, .025, -.2)
    f.rect(-.84, .84, 2.58, 3.15, .12, "paint", .08, .05); f.lamp(-.45, -.1, 2.84, 2.9, .12, "EmitRed", .03); f.lamp(.1, .45, 2.84, 2.9, .12, "EmitGreen", .03); g = F((2.2, 0, 0), -Y, Z); g.rect(-.3, .3, 2.53, 2.65, .03, "gun", .02, .01); g.lamp(-.2, -.04, 2.57, 2.61, .03, "EmitRed", .01); g.lamp(.04, .2, 2.57, 2.61, .03, "EmitGreen", .01); rep(n0, [SXY]); poly([(2.86, 0), (3.9, 0), (3.2, .145), (2.86, .145)], -1.0, 1.0, .006, m="gun"); f = F((2.96, 1.45, 0), Y, Z); f.rect(-.16, .16, 1.55, 2.0, .1, "gun", .03, .02); f.lamp(-.1, .1, 1.84, 1.89, .1, t=.01); [shell(grown(PO, .1 + .12 * (k % 2), 0), PI, -2.98 - .12 * k, -2.87 - .12 * k, "rubber" if k < 3 else "gun") for k in range(4)]
    # 바깥 옆: 공기통, 관, 지붕 송풍기
    n0 = len(sk.OBJ); box((-1.1, 2.4, .5), (1.8, .7, .3), .04, m="gun")
    for k in range(4): x = -1.8 + .47 * k; cyl((x, 2.42, .6), (x, 2.42, 1.75), .2, 12, .06, m="paint" if k % 2 else "shell"); cyl((x, 2.42, 1.75), (x, 2.42, 1.92), .07, 8, m="steel")
    box((-1.1, 2.62, 1.2), (1.85, .06, .1), .01, m="dark"); cyl((-1.9, 2.42, 1.9), (-.3, 2.42, 1.9), .035, 8, m="copper"); hose([(-.3, 2.42, 1.9), (0.1, 2.4, 1.95), (.3, 2.2, 2.2), (.4, 1.95, 2.25)], .05); [box((-1.9 + 1.6 * k, 2.4, .18), (.14, .7, .36), .02, m="dark") for k in (0, 1)]; xf(n0, SXY); rep(n0, [SXY])
    box((1.1, 0, 3.32), (1.5, 1.5, .4), .06, m="gun"); F((1.85, 0, 3.12), Y, Z).louv(-.5, .5, .1, .32, 3, 0, .03); loft([(3.5, ngon(.6, 20)), (3.66, ngon(.6, 20)), (3.66, ngon(.52, 20)), (3.5, ngon(.52, 20))], "dark", (0, 0), M=mv(1.1, 0, 0)); cyl((1.1, 0, 3.515), (1.1, 0, 3.525), .52, 16, m="rubber"); [box((1.1, 0, 3.66), (1.1, .04, .03), .005, (0, 0, a), m="steel") for a in (0, pi / 2)]; n0 = len(sk.OBJ); lug(-2.5, 1.3, 3.3); rep(n0, QUAD); body = part("Airlock")
    F((2.47, 0, 0), Y, Z).pan([(.005, .15), (.8, .15), (.8, 2.52), (.005, 2.52)], .13, "dark", .012, 0, True)
    for e, s_ in ((F((2.6, 0, 0), Y, Z), 1), (F((2.47, 0, 0), -Y, Z), -1)): e.rect(*sorted((s_ * .05, s_ * .76)), .24, 1.0, .025, "paint", .07, .015); e.rect(*sorted((s_ * .05, s_ * .76)), 1.06, 2.44, .025, "paint2", .07, .015); e.rect(*sorted((s_ * .2, s_ * .6)), 1.45, 2.1, .008, "Glass", .06, 0, .025); e.hazard(*sorted((s_ * .1, s_ * .7)), .32, .44, 4, .025)
    ol = part("Outer_L"); or_ = twin("Outer_R", ol, SY); il = twin("Inner_L", ol, SX); ir = twin("Inner_R", ol, SXY); fanwheel(.48, 7); xf(0, mv(1.1, 0, 3.58)); fan = part("Fan"); piv = dict(Outer_L=(2.53, 0, .15), Outer_R=(2.53, 0, .15), Inner_L=(-2.53, 0, .15), Inner_R=(-2.53, 0, .15), Fan=(1.1, 0, 3.58))
    op = lambda t0, s, d=.77: [(t0, 0), (t0 + .25, s * .04), (t0 + .4, s * .04), (t0 + 1.2, s * d * 1.02), (t0 + 1.35, s * d)]; cl = lambda t0, s, d=.77: [(t0, s * d), (t0 + .9, 0), (t0 + 1.0, s * .012), (t0 + 1.1, 0)]
    def k_(*L): L = [q for l in L for q in l]; return T("y", *([(0, L[0][1])] if L[0][0] > 0 else []), *L)
    M = dict(Idle=clip(4, dict(Fan=spin("z", 4, 3)), True), Open=clip(1.6, dict(Outer_L=k_(op(.2, 1)), Outer_R=k_(op(.25, -1))), events=[(0, "beep"), (.2, "steam"), (1.4, "thud")]),
             Start=clip(8, dict(Outer_L=k_(op(.2, 1), cl(3, 1)), Outer_R=k_(op(.25, -1), cl(3.05, -1)), Inner_L=k_(op(6.2, 1)), Inner_R=k_(op(6.25, -1)), Fan=R("z", (0, 0), (3.9, 180), (6.2, 2160), (8, 2520))), events=[(0, "beep"), (1.4, "thud"), (3.9, "thud"), (4.2, "steam"), (5.2, "steam"), (6.1, "beep"), (7.4, "thud")]),
             Stop=clip(8, dict(Inner_L=k_(cl(.2, 1)), Inner_R=k_(cl(.25, -1)), Outer_L=k_(op(3.4, 1), cl(6.2, 1)), Outer_R=k_(op(3.45, -1), cl(6.25, -1)), Fan=R("z", (0, 0), (1.2, 60), (3.4, 2040), (8, 2520))), events=[(0, "beep"), (1.1, "thud"), (1.4, "steam"), (2.4, "steam"), (3.3, "beep"), (4.6, "thud"), (7.1, "thud")]))
    go(name, out, [body, ol, or_, il, ir, fan], piv, None, M, dict(Use=(3.9, 1.45, 0), Door=(4.2, 0, 0), In=(0, 0, .15), Back=(-3.4, 0, .15), Fx=(0, 0, 1.6)), men=[(4.6, -1.6, 0)], outs=[("front", (9, -6.5, 3.4), (0, 0, 1.5), 32), ("rear", (-9, -6, 4.5), (0, 0, 1.5), 32), ("open", (6.6, -.8, 1.7), (0, 0, 1.4), 28, "Open", 1.6)], ins=[("in1", (2.0, -.35, 1.8), (-2.6, .1, 1.4), 18, "Start", 2), ("in2", (-2.0, -.3, 1.8), (2.6, .1, 1.4), 18, "Start", 2)], lamps=[((x, 0, 2.55), 25, .6) for x in (-1.1, 1.1)], film=[("Start", 6, (9, -5, 3.4), (0, 0, 1.4), 32, False)])

BUILD = [bld_barracks, bld_workshop, bld_greenhouse, bld_command, bld_reactor, bld_silo, bld_watchtower, bld_bunker, bld_comm_tower, bld_fuel_depot, bld_airlock]
for fn in BUILD:
    if not ONLY or fn.__name__ in ONLY: start(); REP[:] = [[]]; TWIN.clear(); d = f"{ROOT}/{fn.__name__}"; os.makedirs(d, exist_ok=True); fn(d, fn.__name__)
