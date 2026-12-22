"""지역 명소(갈래 landmarks). 멀리서 보고 찾아가는 큰 물건을 조각으로 만든다. 1 = 1m, 위 = +Z. 세트 하나 = 텍스처 하나.
사용: gb.sh landmarks_build.py 출력폴더 크기 [세트…]     크기 0 = 굽지 않고 점토 그림만. 끝난 세트(done.txt)는 건너뛴다
세트: relay_tower wrecked_colony_ship mine_entrance dam_filter rope_and_path jungle_overgrown
결과: 세트.fbx(조각마다 물체 하나 + 움직이는 자식 + 기준점 P_*), 세트_lod.fbx(같은 자리의 <부품>_LOD1, _LOD2, COL_<부품>), 세트.motion.json
json: items = 조각과 동작, layouts = 조각을 이어 놓는 보기 {이름: [[조각, x, y, z, 도(Z), 도(X), 도(Y)]…]} (Blender 좌표, 미터)
같은 판은 lib()로 한 번만 굽고 use()로 여러 조각에 베껴 쓴다(같은 UV). 그래서 큰 물건도 텍스처 하나로 된다."""
import os, sys, traceback
_d = os.path.dirname(os.path.abspath(__file__)); _t = lambda f: open(os.path.join(_d, f), encoding="utf-8").read()
exec(_t("buildings_build.py").split("\nBUILD = [")[0].replace("mk.pose(MO, None, 0)", "None").replace("mk.pose(MO, clip, t)", "None"))   # 판·되풀이(rep)·사다리·장면 도구
_k = _t("kits_build.py"); exec(_k.split("# ---------- 이 파일의 도구 ----------")[1].split("# ---------- 세트 틀 ----------")[0])
exec(_t("base_structures_build.py").split("# ---------- 벽 ----------")[1].split("def outpost_kit(")[0])       # 정글 벽은 전진 기지 조각과 같은 벽이다
F.bolts = _bolts; hulk = sk.hulk
from mathutils import noise as mn
import json
sk.PAL.update(concrete=((118, 114, 102), .88, 0, .25, 1), rock=((104, 88, 72), .95, 0, 0, .6), rubble=((92, 80, 68), .97, 0, 0, .8), burnt=((50, 43, 38), .72, .1, .5, 1), rope=((112, 92, 62), .95, 0, 0, .8), wood=((92, 72, 52), .85, 0, .1, 1), white=((150, 148, 136), .7, 0, .6, .8),
              moss=((52, 57, 44), .96, 0, 0, .7), leafg=((50, 60, 47), .62, 0, 0, .5), leafp=((74, 54, 68), .6, 0, 0, .5), bark=((64, 50, 47), .92, 0, 0, .8), chrome=((150, 152, 150), .28, .85, .3, .5), soil=((58, 46, 38), .97, 0, 0, .7))
gk.WEAR0.update({k: (v[3], v[4]) for k, v in sk.PAL.items()})
rz = lambda d: Matrix.Rotation(math.radians(d), 4, "Z")
cs, sn = lambda d: math.cos(math.radians(d)), lambda d: math.sin(math.radians(d))

# ==================== 틀 ====================
KIT, LIBF, LIBO, USES, PART, PT, MOV, LAY, VIEW, COLS = {}, {}, {}, {}, [], [], {}, {}, {}, []
CUR_, USE, LEAFY = [""], [], set()
def item(kit):
    def d(f): KIT.setdefault(kit, []).append(f); return f
    return d
def lib(f): LIBF[f.__name__] = f; return f
def leafy(f): LEAFY.add(f.__name__); return lib(f)
def use(n, *Ms):
    """한 번 구운 묶음을 Ms 자리마다 놓는다."""
    if n not in LIBO:
        old, sk.OBJ = sk.OBJ, []; LIBF[n](); LIBO[n] = part("L_" + n); sk.OBJ = old
    USE.extend((n, M) for M in (Ms or (I4,)))
def mark(): return len(sk.OBJ), len(USE), len(COLS)
def shift(k, M):
    xf(k[0], M); USE[k[1]:] = [(n, M @ N) for n, N in USE[k[1]:]]; COLS[k[2]:] = [([M @ v for v in V], G if M.determinant() > 0 else [g[::-1] for g in G]) for V, G in COLS[k[2]:]]
def again(k, Ms):
    """k 뒤로 만든 것을 Ms만큼 더 놓는다."""
    u, c = USE[k[1]:], COLS[k[2]:]
    if len(sk.OBJ) > k[0]: rep(k[0], Ms)
    for M in Ms: USE.extend((n, M @ N) for n, N in u); COLS.extend(([M @ v for v in V], G if M.determinant() > 0 else [g[::-1] for g in G]) for V, G in c)
# 콜라이더: 상자와 기둥만
def Cx(P, a, b, f=lambda p, h: Vector((h, *p))):
    P = ccw(P); n = len(P); V = [f(p, h) for h in (a, b) for p in P]; COLS.append((V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]))
def Cz(P, a, b): Cx(P, a, b, lambda p, h: Vector((*p, h)))
def Cy(P, a, b): Cx([(-x, z) for x, z in P], a, b, lambda p, h: Vector((-p[0], h, p[1])))
def C(x0, x1, y0, y1, z0, z1): Cz([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)
def Cb(p, q, w, h=None):
    p, q = Vector(p), Vector(q); d = (q - p).normalized(); s = (Z if abs(d.z) < .95 else X).cross(d).normalized(); u = d.cross(s); h = h or w; k = len(COLS); C(-(q - p).length / 2, (q - p).length / 2, -w / 2, w / 2, -h / 2, h / 2); M = Matrix((d, s, u)).transposed().to_4x4(); M.translation = (p + q) / 2; COLS[k] = ([M @ v for v in COLS[k][0]], COLS[k][1])
def P(suf=None, pivot=(0, 0, 0), parent=None):
    """지금까지 만든 것을 부품으로 묶는다. 이름이 없으면 몸통."""
    n = CUR_[0] + (f"_{suf}" if suf else ""); hollow = not sk.OBJ
    if hollow: o = bpy.data.objects.new(n, bpy.data.meshes.new(n)); bpy.context.collection.objects.link(o)
    else: o = part(n)
    USES[n] = list(USE); USE.clear(); PART.append(dict(o=o, piv=Vector(pivot), par=(CUR_[0] + (f"_{parent}" if parent else "")) if suf else None, it=CUR_[0], hollow=hollow, col=list(COLS))); COLS.clear()
def pt(k, p): PT.append((f"{CUR_[0]}_{k}", Vector(p), CUR_[0]))
def mo(clip, suf, L, ease=None, **tr):
    c = MOV.setdefault(CUR_[0], {}).setdefault(clip, dict(length=L, loop=clip in ("Idle", "Work"), tracks={}, events=[])); c["length"] = max(L, c["length"]); c["tracks"][CUR_[0] + (f"_{suf}" if suf else "")] = dict(tr, **(dict(ease=ease) if ease else {}))
def ev(clip, *E): MOV[CUR_[0]][clip]["events"] += [list(e) for e in E]
hold = lambda v, L: [(0, v), (L, v)]

def _join(o, news):
    L = ([] if not len(o.data.polygons) else [o]) + news
    if not L: return
    if L[0] is not o:                                                                    # 속 빈 몸통: 첫 조각이 몸통이 된다
        o.data = L[0].data; bpy.data.objects.remove(L[0]); L[0] = o
    if len(L) > 1: sk.pick(L); bpy.ops.object.join()
def compose():
    for p in PART:
        o = p["o"]; news = []
        for n, M in USES[o.name]:
            me = LIBO[n].data.copy(); me.transform(M); (M.determinant() < 0) and me.flip_normals(); a = me.attributes.get("leafy") or me.attributes.new("leafy", "INT", "FACE"); a.data.foreach_set("value", [int(n in LEAFY)] * len(me.polygons)); q = bpy.data.objects.new("u", me); bpy.context.collection.objects.link(q); news.append(q)
        _join(o, news); o.name = o.data.name = o.name
    for o in LIBO.values(): bpy.data.objects.remove(o)
def lod(o, name, tiny, ratio, lv):
    """작은 떨어진 조각(볼트, 살)을 버리고 면을 줄인다. 잎은 줄이지 않고 LOD2에서 반만 남겨 키운다."""
    me = o.data.copy(); bm = bmesh.new(); bm.from_mesh(me); lay = bm.faces.layers.int.get("leafy"); bm.verts.index_update(); seen = set(); kill = []; k = 0
    for f0 in bm.faces:
        if f0.index in seen: continue
        st, isl = [f0], []; seen.add(f0.index)
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g)
        V = {v for f in isl for v in f.verts}; lo = [min(v.co[i] for v in V) for i in range(3)]; hi = [max(v.co[i] for v in V) for i in range(3)]; d = math.dist(lo, hi)
        if lay and f0[lay]:
            k += 1
            if lv == 2:
                if k % 2: kill += isl
                else:
                    c = (Vector(lo) + Vector(hi)) / 2
                    for v in V: v.co = c + (v.co - c) * 1.45
        elif d < tiny: kill += isl
    if len(kill) < len(bm.faces): bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me); bm.free(); me.name = name; q = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(q)
    if len(me.polygons) > 60:
        sk.pick(q); m = q.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d")
    q.matrix_world = o.matrix_world.copy(); return q
tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)

def run(kit):
    out = f"{ROOT}/{kit}"; os.makedirs(out, exist_ok=True)
    if SIZE and os.path.exists(f"{out}/done{SIZE}.txt"): print("G 건너뜀", kit); return
    start(); REP[:] = [[]]; TWIN.clear(); [c.clear() for c in (LIBO, USES, PART, PT, MOV, USE, COLS)]; s = bpy.context.scene
    for f in list(KIT[kit]):
        CUR_[0] = f.__name__; n = len(PART), len(PT)
        try:
            f()
            if sk.OBJ or USE: raise Exception("묶지 않은 조각")
        except Exception:
            if SIZE: raise
            print("G 조각 실패", f.__name__); [print("G", l) for l in traceback.format_exc().splitlines()[-7:]]; KIT[kit] = [q for q in KIT[kit] if q is not f]     # 점토에서는 다음 조각으로 넘어간다
            for o in sk.OBJ + [p["o"] for p in PART[n[0]:]]: bpy.data.objects.remove(o)
            del PART[n[0]:], PT[n[1]:]; [c.clear() for c in (sk.OBJ, USE, COLS)]; MOV.pop(f.__name__, None)
    # 굽기: 서로 때가 묻지 않게 떨어뜨려 놓는다
    B = list(LIBO.values()) + [p["o"] for p in PART if not p["hollow"]]; x = 0
    for o in B: v = [w.co.x for w in o.data.vertices]; o.location.x = x - min(v); x += max(v) - min(v) + 3
    s["gear_scale"] = 1; s["gear_wear"] = (.8, .75); bpy.context.view_layer.update(); print("G 굽기", kit, "조각", len(B), "면", sum(tris(o) for o in B)); gk._bake(B, kit, out, SIZE)
    for o in B: o.location.x = 0
    compose(); off = {}; x = y = d = 0; box_ = {}
    for f in KIT[kit]: V = np.array([v.co for p in PART if p["it"] == f.__name__ for v in p["o"].data.vertices]); box_[f.__name__] = V.min(0), V.max(0)
    W = max(1.6 * math.sqrt(sum((b[0] - a[0] + 2) * (b[1] - a[1] + 2) for a, b in box_.values())), max(b[0] - a[0] for a, b in box_.values()))
    for n, (a, b) in box_.items():
        if x and x + b[0] - a[0] > W: x = 0; y += d + 2; d = 0
        off[n] = Vector((x - a[0], y - a[1], 0)); x += b[0] - a[0] + 2; d = max(d, b[1] - a[1])
    by = {p["o"].name: p for p in PART}; lods = []
    for p in PART: o = p["o"]; o.data.transform(Matrix.Translation(-p["piv"])); o.location = p["piv"] + off[p["it"]]
    bpy.context.view_layer.update()
    for p in PART:
        o = p["o"]; big = max(o.dimensions); l1 = lod(o, o.name + "_LOD1", min(.13, big * .03), .5, 1); l2 = lod(o, o.name + "_LOD2", min(.6, big * .07), .14, 2); lods += [l1, l2]; p["tri"] = [tris(o), tris(l1), tris(l2)]
        if p["col"]:
            me = bpy.data.meshes.new("COL_" + o.name); V, G = [], []
            for v, g in p["col"]: n = len(V); V += [w - p["piv"] for w in v]; G += [tuple(i + n for i in q) for q in g]
            me.from_pydata(V, [], G); me.validate(); c = bpy.data.objects.new("COL_" + o.name, me); bpy.context.collection.objects.link(c); c.matrix_world = o.matrix_world.copy(); lods.append(c); p["tri"].append(tris(c))
    for f in KIT[kit]: a, b = box_[f.__name__]; print("G", f.__name__, "크기", (b - a).round(1), "삼각형 LOD0/1/2/COL", {p["o"].name[len(f.__name__):] or "몸통": p["tri"] for p in PART if p["it"] == f.__name__})
    print("G 합계", kit, sum(p["tri"][0] for p in PART), sum(p["tri"][1] for p in PART), sum(p["tri"][2] for p in PART))
    for p in PART:
        if p["par"]: q = by[p["par"]]; o = p["o"]; o.parent = q["o"]; o.matrix_parent_inverse.identity(); o.location = p["piv"] - q["piv"]
    marks = []
    for k, v, it in PT: e = bpy.data.objects.new("P_" + k, None); s.collection.objects.link(e); e.empty_display_size = .1; e.parent = by[it]["o"]; e.location = v - by[it]["piv"]; marks.append(e)
    merged = {}
    for it, cl in MOV.items():
        for c, v in cl.items(): m = merged.setdefault(c, dict(length=v["length"], loop=v["loop"], tracks={}, events=[])); m["length"] = max(m["length"], v["length"]); m["tracks"].update(v["tracks"]); m["events"] += v["events"]
    layouts = LAY[kit](); info = dict(items={f.__name__: dict(parts=[p["o"].name for p in PART if p["it"] == f.__name__], clips={c: dict(length=v["length"], loop=v["loop"], events=v["events"], parts=list(v["tracks"])) for c, v in MOV.get(f.__name__, {}).items()}) for f in KIT[kit]}, layouts=layouts)
    bpy.context.view_layer.update(); mk.write(out, kit, merged, info); L = [p["o"] for p in PART]
    if SIZE:
        bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{kit}.blend")
        for sel, fn in ((L + marks, kit), (lods, kit + "_lod")): sk.pick(sel); bpy.ops.export_scene.fbx(filepath=f"{out}/{fn}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=fn == kit, path_mode="STRIP", bake_anim=False)
    for o in L + lods: o.hide_render = True
    rest = {}
    def put(lay, clip=None, t=0, lv=0):
        for o in list(bpy.data.objects):
            if o.name.startswith("V_"): bpy.data.objects.remove(o)
        mk.pose(merged, clip, t, rest); bpy.context.view_layer.update()
        for n, *q in layouts[lay]:
            if n not in off: continue
            q = q + [0] * (6 - len(q)); M = mv(*q[:3]) @ rz(q[3]) @ ry(q[5]) @ rx(q[4]) @ Matrix.Translation(-off[n])
            for p in PART:
                if p["it"] == n: o = bpy.data.objects.new("V_", bpy.data.objects[p["o"].name + (f"_LOD{lv}" if lv else "")].data if lv != 9 else bpy.data.objects["COL_" + p["o"].name].data if p["col"] else p["o"].data); s.collection.objects.link(o); o.matrix_world = M @ p["o"].matrix_world
    VIEW[kit](put, out, kit); mk.pose(merged, None, 0, rest)
    open(f"{out}/done{SIZE}.txt", "w").write(kit); print("G 완료", kit)
def pics(put, out, kit, V, men=(), sun=3.2, sky=.6, lamps=()):
    """V = [(이름, 배치, 카메라, 볼 곳, 렌즈[, 동작, 때, LOD])]"""
    c = scene(sun, sky, lamps, men); last = None
    for n, lay, cam, to, lens, *k in V:
        key = (lay, *k)
        if key != last: put(lay, *k); last = key
        snap(c, f"{out}/{kit}_{n}.jpg", cam, to, lens, (1200, 780))

# ---------- 돌과 부서진 면 ----------
def _n(p, s, o=0): return mn.fractal(Vector(p) * s + Vector((o, o * 1.7, -o)), 1.0, 2.0, 4)
def rockball(c, r, s=(1, 1, 1), seed=0, m="rock", sub=2, amp=.35):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    for v in bm.verts:
        p = v.co.copy(); q = p * (1 + amp * _n(p, 1.1, seed + 3.1)); 
        for a in range(5): d = Vector((math.sin(seed * 7 + a * 2.4), math.cos(seed * 3 + a * 1.9), math.sin(a * 4.1 + seed))).normalized(); k = q.dot(d) - .82; q -= d * max(0, k) * .9        # 깨진 평면
        v.co = Vector((q.x * s[0], q.y * s[1], q.z * s[2])) * r + Vector(c)
    return raw(bm, m)
def remesh(n0, vox, amp, scale, seed=0, fade=None, m="rock", inward=False, planes=(), strata=0):
    """n0 뒤의 닫힌 덩어리들을 한 바위로 녹이고 울퉁불퉁하게 한다. planes [(점, 바깥 방향)]에서 잘라 열린 면을 만든다."""
    L = sk.OBJ[n0:]; del sk.OBJ[n0:]; sk.pick(L); len(L) > 1 and bpy.ops.object.join(); o = bpy.context.object; q = o.modifiers.new("r", "REMESH"); q.mode = "VOXEL"; q.voxel_size = vox; bpy.ops.object.modifier_apply(modifier="r"); bm = bmesh.new(); bm.from_mesh(o.data)
    for _ in range(2): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update(); mv_ = []
    for v in bm.verts:
        a = amp * (fade(v.co) if fade else 1); mv_.append(v.co + v.normal * a * (_n(v.co, scale, seed) + (.5 if not strata else .3) * abs(_n(v.co, scale * 2.7, seed + 5))) + v.normal * strata * (a / amp) * ((v.co.z * .42 + v.co.y * .05 + .5 * _n(v.co, .12, seed)) % 1))
    for v, c in zip(bm.verts, mv_): v.co = c
    for p, d in planes: bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=p, plane_no=d, clear_outer=True)
    if inward: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bpy.data.objects.remove(o); return raw(bm, m)
def jag(a, b, n, amp, r, d=(1, 0)):
    """a에서 b로 가는 찢긴 선."""
    return [tuple(a[i] + (b[i] - a[i]) * k / n + (d[i] * r.uniform(-amp, amp) if 0 < k < n else 0) for i in (0, 1)) for k in range(n + 1)]
def rebar(c, d, n, r, L=.5, spread=.6):
    for _ in range(n): p = Vector(c) + Vector([r.uniform(-spread, spread) for _ in range(3)]); q = Vector(d).normalized(); e = p + q * L * r.uniform(.5, 1.2) + Vector([r.uniform(-.2, .2) for _ in range(3)]); wire([p, p.lerp(e, .5) + Vector((0, 0, r.uniform(-.05, .08))), e], .016, "burnt", 4)
def cable(pts, r=.035, m="rubber", n=5): wire(pts, r, m, n)
def sag(p, q, d, n=8): p, q = Vector(p), Vector(q); return [p.lerp(q, k / n) - Z * d * 4 * (k / n) * (1 - k / n) for k in range(n + 1)]

# ==================== 1. 중계탑 ====================
# 세모 격자탑. 6m 마디를 120도씩 돌려 쌓아 사다리가 마디마다 다른 벽으로 옮겨 간다. 마디 윗면이 쉬는 바닥이다. 사다리 벽 = -Y, 문 벽 = 30도 쪽.
RT = 2.6; RI = RT / 2; TRI = [rz(120), rz(240)]; VT = lambda r, a: (r * cs(a), r * sn(a))
@lib
def rl_post():
    """꼭짓점 기둥 6m(90도 자리)."""
    loft([(0, octa(.17, .05)), (6, octa(.17, .05))], "dark", M=mv(0, RT, 0)); f = F((0, RT + .16, 0), -X, Z)
    for z0, z1, m in ((.32, 2.9, "paint"), (3.1, 5.68, "paint2")): f.rect(-.2, .2, z0, z1, .06, m, .05, .025, -.02, True); f.bolts([(0, z0 + .16), (0, z1 - .16)], .04, .03)
    for z in (.1, 5.9): box((0, RT, z), (.56, .56, .19), .03, m="gun"); F((0, RT + .28, z), -X, Z).bolts([(-.17, 0), (.17, 0)], 0, .035)
    box((0, RT - .02, 3), (.44, .44, .16), .02, m="gun")
@lib
def rl_brace():
    """벽 하나(-Y)의 버팀살."""
    a, b = Vector((RT * cs(210), RT * sn(210), 0)), Vector((RT * cs(330), RT * sn(330), 0))
    for z in (.12, 3.0): cyl(a + Z * z, b + Z * z, .075, 10, m="dark")
    m_ = (a + b) / 2; cyl(a + Z * .2, b + Z * 2.95, .06, 8, m="paint"); cyl(b + Z * .2, a + Z * 2.95, .06, 8, m="paint"); cyl(a + Z * 3.1, b + Z * 5.8, .06, 8, m="paint2"); cyl(b + Z * 3.1, a + Z * 5.8, .06, 8, m="paint2")
    for z in (1.575, 4.45): box(m_ + Z * z, (.42, .1, .42), .02, (0, pi / 4, 0), m="gun")
def hatch(x0, x1, y0, y1, z): [box(c, s, .012, m="hazard") for c, s in ((((x0 + x1) / 2, y1 + .03, z + .03), (x1 - x0 + .12, .06, .06)), ((x0 - .03, (y0 + y1) / 2, z + .03), (.06, y1 - y0, .06)), ((x1 + .03, (y0 + y1) / 2, z + .03), (.06, y1 - y0, .06)))]
FT = [VT(RT - .1, a) for a in (90, 210, 330)]
def _fl(): return [cut2(FT, 1, 0, -.48), cut2(FT, -1, 0, -.48), cut2(cut2(cut2(FT, 1, 0, .48), -1, 0, .48), 0, -1, .1)]
@lib
def rl_floor():
    """마디 윗바닥(구멍 난)과 그리로 오르는 사다리."""
    t = top(5.93)
    for p in _fl(): t.pan(inset(p, .01), .07, "gun", .01, 0, True); [t.strip((min(q[0] for q in p) + .12 + .3 * k, max(-1.1, min(q[1] for q in p) + .2)), (min(q[0] for q in p) + .12 + .3 * k, max(-1.0, min(q[1] for q in p) + .5)), .05, .008, "tread", .003, .07) for k in range(int((max(q[0] for q in p) - min(q[0] for q in p)) / .3))]
    for a, b in ((90, 210), (210, 330), (330, 90)): beam((*VT(RT - .2, a), 5.84), (*VT(RT - .2, b), 5.84), .1, .16, "dark")
    hatch(-.48, .48, -1.0, -.1, 5.995); ladder(0, -1.06, .05, 7.05, .25); [beam((s * .25, -1.06, z), (s * .25, -1.28, z), .05, .05, "dark") for s in (-1, 1) for z in (.6, 3.0, 5.5)]
def segm(open_=False):
    use("rl_post", I4, *TRI); use("rl_brace", I4, *([TRI[0]] if open_ else TRI)); use("rl_floor")
    for a in (90, 210, 330): Cb((*VT(RT, a), 0), (*VT(RT, a), 6), .45)
    for p in _fl(): Cz(p, 5.9, 6.0)
    for a, b in ((210, 330), (330, 90), (90, 210))[:2 if open_ else 3]: Cb((*VT(RT, a), 1.5), (*VT(RT, b), 1.5), .12, 3.0); Cb((*VT(RT, a), 4.5), (*VT(RT, b), 4.5), .12, 2.9)
    C(-.3, .3, -1.12, -1.02, 0, 7.0); pt("Climb0", (0, -.6, 0)); pt("Climb1", (0, .25, 6))
def lamps_(L=24):
    """접시와 함께 켜지는 띠등: 꺼졌을 때는 갓 속에 들어가 있다."""
    mo("Start", "Lamp", 9, pos=[(0, (0, 0, 0)), (6.2, (0, 0, 0)), (6.8, (0, 0, .26)), (9, (0, 0, .26))]); mo("Idle", "Lamp", L, "linear", pos=hold((0, 0, .26), L)); mo("Break", "Lamp", 4, pos=[(0, (0, 0, .26)), (.4, (0, 0, .26)), (.6, (0, 0, 0)), (4, (0, 0, 0))])
@lib
def rl_cap(): box((0, RT + .30, 5.32), (.3, .12, .34), .025, m="dark"); box((0, RT + .30, 5.78), (.32, .16, .06), .015, m="gun"); [box((s * .13, RT + .30, 5.62), (.025, .05, .3), .005, m="steel") for s in (-1, 1)]
def seglamp(): use("rl_cap", *TRI, I4); P(); [box(rz(a) @ Vector((0, RT + .30, 5.33)), (.2, .07, .22), .01, (0, 0, math.radians(a)), m="EmitRed") for a in (0, 120, 240)]; P("Lamp"); lamps_()
@item("relay_tower")
def Relay_Seg():
    """탑 마디 6m."""
    segm(); a = 226; [cyl((*VT(RT - .32, a + 5 * k), 0), (*VT(RT - .32, a + 5 * k), 6), (.05, .035, .05)[k], 6, m=("rubber", "copper", "rubber")[k]) for k in range(3)]; [box((*VT(RT - .3, a + 5), z), (.5, .34, .08), .01, (0, 0, math.radians(a + 95)), m="dark") for z in (1.0, 3.2, 5.2)]; P()
@item("relay_tower")
def Relay_SegLamp(): """등이 달린 마디. 셋에 하나쯤 쓴다."""; segm(); seglamp()
@item("relay_tower")
def Relay_SegDoor(): """한 벽(30도 쪽)이 트인 마디. 맨 아래와 중간 발판 자리."""; segm(True); P()
@item("relay_tower")
def Relay_SegBroken():
    """버팀살이 부러지고 전선이 늘어진 마디. 사다리는 성하다."""
    segm(True); a, b = Vector((*VT(RT, 330), 0)), Vector((*VT(RT, 90), 0)); cyl(a + Z * .12, b + Z * .12, .075, 10, m="dark"); n = (a + b).normalized(); q = a.lerp(b, .45) + n * .5
    cyl(a + Z * .3, q + Z * 1.5, .06, 8, m="paint"); cyl(b + Z * 2.7, a.lerp(b, .62) + n * .7 + Z * 1.3, .06, 8, m="burnt"); cyl(b + Z * 5.7, a.lerp(b, .4) + n * .25 + Z * 3.9, .06, 8, m="paint2"); cable([b + Z * 5.6 + n * .2, a.lerp(b, .7) + n * .5 + Z * 4.0, a.lerp(b, .5) + n * .9 + Z * 1.2, a.lerp(b, .45) + n * .8 - Z * 1.0], .045); cable([b + Z * 5.6 + n * .2, a.lerp(b, .8) + n * .7 + Z * 3.4, a.lerp(b, .72) + n * .8 + Z * .4], .03, "copper"); P(); pt("Fx", a.lerp(b, .45) + n * .8 - Z * 1.0)
@lib
def rl_leg():
    """벌린 다리(90도 쪽, 땅에서 14m까지)."""
    L = lambda t: (Vector((0, 11.2, .7)).lerp(Vector((0, RT + .35, 14.2)), t)); d = (L(1) - L(0)).normalized()
    for s in (-1, 1): loft([(0, octa(.2, .06)), (1, octa(.13, .04))], "dark", M=Matrix(((1, 0, 0, s * .62), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))) @ mv(*L(0)) @ (Z.rotation_difference(d).to_matrix().to_4x4()) @ Matrix.Diagonal((1, 1, (L(1) - L(0)).length, 1)))
    for k in range(8): a, b = L(k / 8 + .02), L((k + 1) / 8 - .01); s = 1 if k % 2 else -1; cyl(a + X * s * .62, b - X * s * .62, .06, 8, m="steel"); box(a, (1.3, .16, .16), .02, m="gun")
    f = F(L(0) + Vector((0, .2, .12)), -X, d)
    for k, (z0, z1) in enumerate(((.5, 3.6), (3.8, 6.6), (6.8, 9.6), (9.8, 12.4))): w = .8 - .05 * k; f.pan([(-w, z0), (w, z0), (w - .05, z1 - .3), (w - .25, z1), (-w + .25, z1), (-w + .05, z1 - .3)], .1, "paint" if k % 2 == 0 else "paint2", .05, 0, True); f.bolts([(s * (w - .15), z) for s in (-1, 1) for z in (z0 + .18, z1 - .45)], .1, .045)
    f.hazard(-.6, .6, 1.0, 1.35, 6, .102); poly_ = [(10.2, 0), (12.3, 0), (12.3, .7), (11.8, 1.3), (10.6, 1.3), (10.2, .9)]; n0 = len(sk.OBJ); poly(poly_, -1.05, 1.05, .06, m="concrete"); poly([(10.7, 1.2), (11.8, 1.2), (11.5, 2.1), (10.6, 2.0)], -.85, .85, .04, m="gun"); xf(n0, rz(90)); [hexhead((s * .92, 10.75 + .8 * k, 1.3), Z, .09) for s in (-1, 1) for k in (0, 1)]
    cyl((0, 7.4, 6.3), (0, 4.4, 8.3), .16, 12, .02, m="dark"); cyl((0, 4.6, 8.17), (0, RT + .1, 9.5), .1, 10, m="chrome"); box((0, 7.5, 6.35), (.5, .5, .5), .05, m="gun")
    box((0, RT + .25, 14.0), (1.7, .8, .9), .08, m="gun"); F((0, RT + .65, 14.0), -X, Z).rect(-.7, .7, -.35, .35, .06, "orange", .08, .03)
@item("relay_tower")
def Relay_Base():
    """벌린 다리 셋, 콘크리트 바닥, 기계실. 가운데에 Relay_SegDoor부터 쌓는다."""
    use("rl_leg", I4, *TRI)
    for a in (90, 210, 330): c = Vector((cs(a), sn(a), 0)); Cb(c * 11.3 + Z * 1.0, c * (RT + .4) + Z * 14.2, 1.5, .4); k = mark(); C(10.2, 12.3, -1.05, 1.05, 0, 1.3); shift(k, rz(a))
    loft([(-.5, ngon(4.6, 6)), (-.02, ngon(4.6, 6)), (.02, ngon(4.55, 6))], "concrete"); Cz(ngon(4.6, 6), -.5, .02)
    k = mark(); hulk(-1.9, 1.9, -1.1, 1.1, 0, 2.5, .2, front=False); f = F((0, -1.08, 0), X, Z); f.rect(-1.65, -.2, .25, 2.25, .08, "paint", .08, .04); f.bolts([(-1.52, .4), (-1.52, 2.1), (-.34, .4), (-.34, 2.1)], .08, .035); f.louv(-1.4, -.5, 1.3, 1.95, 6, .08); f.hazard(-1.5, -.35, .4, .55, 7, .08); f.rect(-.05, 1.65, .25, 2.25, .1, "gun", .06, .03); f.rect(.12, 1.48, .5, 2.05, .02, "rubber", .04, 0, .1)
    for j in range(3): f.rect(.2, .85, .6 + .45 * j, .98 + .45 * j, .05, "paint2", .03, .015, .12); f.lamp(.3, .42, .76 + .45 * j, .8 + .45 * j, .17, "rubber", .01)
    [cyl(f.at(1.1, .75 + .3 * j, .12), f.at(1.1, .75 + .3 * j, .2), .07, 12, .01, m="steel") for j in range(4)]; cable([f.at(1.3, 1.9, .12), f.at(1.4, 1.5, .4), f.at(1.2, .9, .5), f.at(1.35, .3, .6), f.at(1.6, -.0, .9)], .03); box(f.at(1.78, 1.2, .55), (.06, 1.0, 1.9), .02, (0, 0, .3), m="paint")
    cyl((-1.0, .2, 2.5), (-1.0, .2, 3.3), .22, 14, .02, m="dark"); cyl((-1.0, .2, 3.25), (-1.0, .2, 3.4), .32, 14, .02, m="gun"); box((.7, 0, 2.62), (1.7, 1.5, .3), .05, m="paint2"); [box((.1 + .3 * j, 0, 2.8), (.06, 1.2, .14), .01, m="dark") for j in range(5)]; C(-1.95, 1.95, -1.2, 1.12, 0, 2.6); shift(k, mv(5.6, -5.4, 0) @ rz(40)); Mh = mv(5.6, -5.4, 0) @ rz(40)
    cable([Mh @ Vector((-1.9, 0, .5)), Mh @ Vector((-2.6, 0, .1)), (3.2, -2.4, .08), (1.9, -1.6, .1)], .09, n=6); cable([Mh @ Vector((-1.9, .3, .5)), Mh @ Vector((-2.8, .4, .08)), (3.0, -1.8, .07), (1.8, -1.2, .1)], .06, "copper", 6); P(); pt("Use", Mh @ Vector((.8, -2.2, 0))); pt("Fx", Mh @ Vector((1.1, -1.4, 1.3)))
@lib
def rl_bal():
    """둘레 발판의 여섯째 칸(+X 쪽 면). 윗면 z=0."""
    a, b = [Vector((*VT(r, s * 30), 0)) for r, s in ((1.55, -1), (1.55, 1))], [Vector((*VT(5.0, s * 30), 0)) for s in (-1, 1)]; t = top(-.075); q = lambda k0, k1, g=.03: inset(ccw([tuple(a[i].lerp(b[i], k)[:2]) for i, k in ((0, k0), (0, k1), (1, k1), (1, k0))]), g)
    t.pan(q(0, .42), .06, "gun", .01, 0, True); t.pan(q(.42, .97), .06, "dark", .01, 0, True); [t.strip((2.7 + .32 * j, -(1.2 + .16 * j)), (2.7 + .32 * j, 1.2 + .16 * j), .06, .012, "tread", .004, .06) for j in range(5)]
    c = [Vector((*VT(5.0, s * 30), 0)) for s in (-1, 1)]; beam(c[0] - Z * .14, c[1] - Z * .14, .16, .3, "dark", .02); f = F((5 * cs(30) + .08, 0, -.28), Y, Z); f.rect(-2.3, -.1, .02, .28, .04, "paint", .04, .02); f.rect(.1, 2.3, .02, .28, .04, "paint2", .04, .02); f.bolts([(y, .15) for y in (-2.1, -.3, .3, 2.1)], .04, .03)
    beam(a[1] * 1.6 - Z * .16, b[1] - Z * .16, .14, .2, "dark"); beam(Vector((*VT(RT + .1, 30), -3.6)), Vector((*VT(4.6, 30), -.25)), .12, .16, "paint")
    r0, r1 = c[0] * .985, c[1] * .985
    for h, r in ((1.1, .035), (.72, .018), (.38, .018)): cyl(r0 + Z * h, r1 + Z * h, r, 8, m="steel")
    [beam(r0.lerp(r1, k), r0.lerp(r1, k) + Z * 1.1, .05, .08, "gun") for k in (0, .5)]; beam(r0 + Z * .08, r1 + Z * .08, .02, .14, "hazard", .004)
def balcony():
    use("rl_bal", *[rz(60 * k) for k in range(6)])
    for k in range(6): i = len(COLS); Cz([VT(1.5, 60 * k - 30), VT(5, 60 * k - 30), VT(5, 60 * k + 30), VT(1.5, 60 * k + 30)], -.3, -.015); Cb((*VT(4.95, 60 * k - 30), .55), (*VT(4.95, 60 * k + 30), .55), .08, 1.1)
@item("relay_tower")
def Relay_Balcony():
    """중간 발판. Relay_SegDoor 바닥 높이에 놓는다. 작은 접시 둘이 달렸다."""
    balcony()
    for a in (70, 250): k = mark(); beam((4.6, 0, 0), (4.6, 0, 2.4), .18, .18, "dark", .02); cyl((4.7, 0, 1.8), (5.0, 0, 1.8), .16, 10, m="gun"); cyl((5.0, 0, 1.8), (5.12, 0, 1.8), .85, 18, .03, m="gun"); cyl((5.12, 0, 1.8), (5.55, 0, 1.8), .85, 18, .02, .92, m="paint2"); cyl((5.55, 0, 1.8), (5.57, 0, 1.8), .84, 18, m="fabric"); C(4.5, 5.5, -.8, .8, 0, 2.6); shift(k, rz(a))
    P(); pt("View", (3.6, 0, 0))
DR = 4.6; DZ_ = lambda r: .055 * r * r; HP = Vector((.7, 0, 6.4)); D0 = 38                 # 접시 반지름, 축, 고장 났을 때 처진 각
@lib
def rl_petal():
    """큰 접시의 열여섯째 조각(+Y 쪽, 접시 앞 = +X, 접시 가운데가 원점)."""
    w = pi / 16; rs = (.7, 1.9, 3.2, DR); bm = bmesh.new(); G = [[bm.verts.new((DZ_(r) + d, r * math.cos(a), r * math.sin(a))) for a in (-w * .965, 0, w * .965)] for d in (0, -.09) for r in rs]
    for i in range(3):
        for j in range(2): bm.faces.new((G[i][j], G[i][j + 1], G[i + 1][j + 1], G[i + 1][j])); bm.faces.new((G[i + 4][j + 1], G[i + 4][j], G[i + 5][j], G[i + 5][j + 1]))
        for j in (0, 2): bm.faces.new((G[i][j], G[i + 1][j], G[i + 5][j], G[i + 4][j]))
    for i in (0, 3): [bm.faces.new((G[i][j], G[i][j + 1], G[i + 4][j + 1], G[i + 4][j])) for j in range(2)]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "shell"); poly([(-.5, .5), (-.1, .7), (DZ_(2.4) - .1, 2.4), (DZ_(4.4) - .1, 4.4), (DZ_(4.4) - .2, 4.4), (DZ_(2.2) - .42, 2.2), (-.75, .7)], -.035, .035, .008, m="gun")
    for r in (1.9, 3.2): t = r * math.tan(w); beam((DZ_(r) - .16, r, -t), (DZ_(r) - .16, r, t), .06, .12, "dark")
    box((DZ_(DR) - .04, DR, 0), (.16, .1, 2 * DR * math.tan(w) * .96), .02, m="paint2")
def disc_M(k): return Matrix.Rotation(2 * pi * k / 16, 4, "X")
@item("relay_tower")
def Relay_Head():
    """꼭대기: 둘레 발판, 세 다리 받침, 도는 틀, 큰 접시. 쉬는 자세 = 고장(접시가 처지고 조각 하나가 덜렁거리고 불이 꺼짐). Start로 고쳐지고 Idle로 돈다."""
    balcony(); k = mark(); beam((0, RT - .1, 0), (0, 1.0, 3.6), .26, .32, "dark", .03); beam((0, RT - .1, .1), (0, 1.9, 1.5), .4, .44, "paint", .05); hexhead((0, RT + .1, .3), Y, .08); Cb((0, RT - .1, 0), (0, 1.0, 3.6), .4); again(k, TRI)
    loft([(3.3, ngon(1.25, 18)), (3.45, ngon(1.45, 18)), (3.95, ngon(1.45, 18)), (4.05, ngon(1.3, 18))], "gun"); k = len(sk.OBJ); F((1.42, 0, 3.45), Y, Z).rect(-.2, .2, .06, .44, .06, "paint", .04, .02); rep(k, [rz(45 * j) for j in range(1, 8)]); C(-1.4, 1.4, -1.4, 1.4, 3.3, 4.05); P()
    # 도는 틀
    loft([(4.05, ngon(1.3, 18)), (4.35, ngon(1.3, 18)), (4.6, ngon(1.0, 18))], "dark"); k = mark(); poly([(-1.0, 4.3), (1.0, 4.3), (1.2, 5.6), (1.15, 6.7), (.8, 6.95), (.3, 6.8), (.0, 5.9), (-.9, 5.0)], .95, 1.3, .04, m="gun"); f = F((0, 1.3, 0), -X, Z); f.pan([(.75, 4.5), (-.75, 4.5), (-.95, 5.6), (-.9, 6.1), (-.15, 5.9), (.6, 5.0)], .07, "paint", .035); cyl((HP.x, .9, HP.z), (HP.x, 1.5, HP.z), .3, 16, .03, m="steel"); again(k, [SY])
    poly([(-.6, 4.5), (-5.2, 5.1), (-5.2, 5.5), (-.6, 5.5)], -.3, .3, .05, m="dark"); [poly([(-4.9 + .75 * j, 4.55), (-4.25 + .75 * j, 4.55), (-4.25 + .75 * j, 6.0), (-4.9 + .75 * j, 6.0)], -.85, .85, .07, m=("paint", "orange", "paint2")[j]) for j in range(3)]; box((-1.9, 0, 5.9), (1.2, 1.5, .9), .08, m="shell"); F((-2.5, 0, 5.45), -Y, Z).louv(-.55, .55, .15, .75, 5)
    cyl((-.75, 0, 5.4), (-.75, 0, 9.4), .2, 12, r2=.14, m="gun"); cyl((-.75, 0, 9.4), (-.75, 0, 12.6), .1, 10, r2=.06, m="steel"); [cyl((-.75, 0, 5.6 + .1), (-.75 + 1.0 * cs(a) * 1.2, 1.2 * sn(a), 4.6), .03, 6, m="steel") for a in (90, 270)]
    for z, w in ((8.2, 1.7), (8.75, 1.4), (9.3, 1.1)): cyl((-.75, -w, z), (-.75, w, z), .035, 6, m="steel"); [cyl((-.75, s * w * q, z - .22), (-.75, s * w * q, z + .22), .02, 5, m="steel") for s in (-1, 1) for q in (.5, 1)]
    for x, z in ((-.75, 10.6), (-.75, 12.6)): cyl((x, 0, z), (x, 0, z + .34), .2, 14, .02, m="dark"); cyl((x, 0, z + .75), (x, 0, z + .82), .22, 14, .015, m="gun"); [cyl((x + .17 * cs(a), .17 * sn(a), z + .3), (x + .17 * cs(a), .17 * sn(a), z + .78), .014, 5, m="steel") for a in (45, 135, 225, 315)]
    C(-5.2, -.6, -.85, .85, 4.5, 6.4); C(-1, 1.2, -1.3, 1.3, 4.05, 6.9); P("Yaw", (0, 0, 4.2))
    for z in (10.62, 12.62): cyl((-.75, 0, z), (-.75, 0, z + .3), .13, 14, .02, m="EmitRed")
    for s in (-1, 1): box((-4.8, s * .87, 5.0), (.5, .06, .1), .01, m="EmitCoil")
    P("Lamp", (-.75, 0, 11), "Yaw")
    # 접시
    k = mark(); use("rl_petal", *[disc_M(j) for j in range(16) if j != 9]); cyl((-.95, 0, 0), (.1, 0, 0), .72, 20, .04, m="gun"); cyl((.02, 0, 0), (.2, 0, 0), .5, 20, .03, m="paint"); [cyl((DZ_(3.2), 3.2 * cs(a), 3.2 * sn(a)), (3.4, .1 * cs(a), .1 * sn(a)), .04, 6, m="steel") for a in (90, 210, 330)]; cyl((3.2, 0, 0), (3.95, 0, 0), .3, 14, .04, m="paint2"); cyl((3.1, 0, 0), (3.2, 0, 0), .24, 14, m="dark"); box((-1.0, 0, 0), (.6, 1.8, .7), .06, m="dark"); cyl((-1.0, -1.0, 0), (-1.0, 1.0, 0), .22, 14, m="steel")
    Cx([(DR * cs(a), DR * sn(a)) for a in range(0, 360, 45)], .3, 1.0); Md = mv(*HP) @ ry(D0) @ mv(1.0, 0, 0); shift(k, Md); P("Dish", HP, "Yaw")
    M9 = Md @ disc_M(9); use("rl_petal", M9); hp = M9 @ Vector((0, .7, 0)); P("Petal", hp, "Dish")
    ax = (M9.to_3x3() @ Vector((0, 0, 1))).normalized()                                     # 덜렁거리는 조각: 안쪽 변 둘레로 뒤로 꺾인다
    # 쉬는 자세를 꺾인 채로 둔다: 메시를 돌려 놓고 Start에서 되돌린다
    Q = Matrix.Translation(hp) @ Matrix.Rotation(math.radians(58), 4, ax) @ Matrix.Translation(-hp); n, M = USES["Relay_Head_Petal"][0]; USES["Relay_Head_Petal"] = [(n, Q @ M)]
    L, S0 = 24, D0 + 16; pet = axrot(ax, [(0, 0), (4.2, 0), (5.2, -61), (5.5, -58), (9, -58)], 6)
    mo("Start", "Yaw", 9, rot=[(0, (0, 0, 0)), (.8, (0, 0, 0)), (1.0, (0, 0, 2)), (1.2, (0, 0, -1)), (7.2, (0, 0, 24)), (9, (0, 0, 30))]); mo("Start", "Dish", 9, rot=[(0, (0, 0, 0)), (1.4, (0, 0, 0)), (1.6, (0, -3, 0)), (1.9, (0, -1.5, 0)), (5.6, (0, -S0 - 2, 0)), (6.0, (0, -S0 + 1, 0)), (6.4, (0, -S0, 0)), (9, (0, -S0, 0))]); mo("Start", "Petal", 9, "linear", rot=pet["rot"]); lamps_(L)
    e = pet["rot"][-1][1]; mo("Idle", "Yaw", L, "linear", rot=[(0, (0, 0, 30)), (L, (0, 0, 390))]); mo("Idle", "Dish", L, rot=[(0, (0, -S0, 0)), (L / 2, (0, -S0 - 6, 0)), (L, (0, -S0, 0))]); mo("Idle", "Petal", L, "linear", rot=hold(e, L))
    mo("Break", "Dish", 4, rot=[(0, (0, -S0, 0)), (.5, (0, -S0, 0)), (1.6, (0, 5, 0)), (2.0, (0, -4, 0)), (2.4, (0, 0, 0)), (4, (0, 0, 0))]); mo("Break", "Yaw", 4, rot=[(0, (0, 0, 30)), (4, (0, 0, 0))]); mo("Break", "Petal", 4, "linear", rot=[(0, e), (1.6, e)] + [(t_ + 1.6, r_) for t_, r_ in axrot(ax, [(0, -58), (.6, 8), (1.0, 0)], 6)["rot"][1:]] + [(4, (0, 0, 0))])
    ev("Start", (.2, "beep"), (.8, "spark"), (1.0, "thud"), (6.0, "thud"), (6.3, "beep"), (6.5, "flash")); ev("Break", (.3, "spark"), (1.6, "thud"), (2.0, "spark")); pt("Fx", (0, 1.0, 3.9)); pt("View", (3.6, 0, 0))
def lay_relay():
    seg_ = [("Relay_SegDoor", 0), ("Relay_Seg", 1), ("Relay_SegLamp", 2), ("Relay_Seg", 3), ("Relay_SegDoor", 4), ("Relay_SegLamp", 5), ("Relay_SegBroken", 6), ("Relay_SegLamp", 7)]
    return dict(tower=[["Relay_Base", 0, 0, 0], *[[n, 0, 0, 6 * k, 120 * k] for n, k in seg_], ["Relay_Balcony", 0, 0, 24], ["Relay_Head", 0, 0, 48]])
LAY["relay_tower"] = lay_relay
VIEW["relay_tower"] = lambda put, out, kit: pics(put, out, kit, [("far", "tower", (70, -62, 2), (0, 0, 27), 28), ("fixed", "tower", (52, -46, 20), (0, 0, 32), 26, "Idle", 3), ("base", "tower", (15, -17, 2), (.5, -1, 5.2), 22), ("mid", "tower", (13, -11, 28.5), (0, 0, 25.5), 26), ("head", "tower", (17, -15, 57), (0, 0, 54), 26), ("headon", "tower", (17, -15, 57), (0, 0, 54), 26, "Idle", 0), ("deck", "tower", (-3.6, -.6, 49.7), (2, .4, 51), 17), ("lod2", "tower", (52, -46, 20), (0, 0, 32), 26, "Idle", 3, 2), ("col", "tower", (52, -46, 20), (0, 0, 32), 26, None, 0, 9)], men=[(3.2, -4.4, .02), (3.2, 1.5, 24), (-3, 1, 48)])

# ==================== 2. 다른 개척함의 잔해 ====================
# 주인공 배와 같은 팔각 선체와 고리 추진기 말을 쓰지만 함교가 탑이 아니라 코에 묻혀 있고, 넓고 납작하다. 앞 = +X. 불은 모두 꺼졌다.
HS = [(3.6, -2.4), (6.8, -.2), (7.5, 2.8), (5.7, 6.4), (3.2, 7.6), (0, 7.6)]; HB = 5.0; HF = [(-y, z) for y, z in HS[:5]]; HULL = HS[:5] + HF[::-1]        # 반시계(+Y 아래에서 위를 넘어 -Y 아래)
def hf(i): a, b = Vector((0, *HS[i])), Vector((0, *HS[i + 1])); return F((HB, a.y, a.z), -X, b - a), (b - a).length
def ribh(i):
    """선체 갈비와 세로보만(판이 떨어진 자리)."""
    f, H = hf(i); f.rect(4.72, 5.0, -.05, H + .05, .5, "gun", 0, .02, -.62, True); f.rect(4.66, 5.06, 0, H, .06, "dark", 0, .01, -.14, True); f.rect(2.35, 2.55, 0, H, .25, "dark", 0, .01, -.38, True); [f.rect(0, HB, H * k - .06, H * k + .06, .16, "dark", 0, .01, -.3, True) for k in ((.5,) if H < 3 else (.33, .67))]
def hullp(i, torn=0):
    """선체 한 칸(5m)의 i번째 면. a = 0이 +X 끝. torn = a가 큰 쪽(-X 끝)이 찢겨 나갔다."""
    f, H = hf(i); r = random.Random(i * 7 + torn); g = .04; ribh(i); m0, m1 = ("paint", "paint2") if not torn else ("paint", "burnt")
    if torn: k = 5; e = jag((2.9, 0), (2.7, H), 6, .8, r); f.pan([(0, 0), *e, (0, H)], .16, "burnt", 0, -.16, True)
    else: f.rect(0, HB, 0, H, .16, "dark", 0, 0, -.16, True)
    def pl(a0, a1, b0, b1, t=.09, m="paint", k=.12):
        if torn:
            if a0 > 2.6: return
            if a1 > 2.3: a1 = min(a1, 2.6); p = [(a0 + g, b0 + g), *jag((a1 - .25, b0 + g), (a1 + r.uniform(-.4, .3), b1 - g), 4, .3, r), (a0 + g, b1 - g)]; f.pan(p, t, "burnt" if r.random() < .5 else m, .015, 0, True); return
        f.rect(a0 + g, a1 - g, b0 + g, b1 - g, t, m, k, .04); f.bolts([(a, b) for a in (a0 + .2, a1 - .2) for b in (b0 + .2, b1 - .2)], t, .035)
    if i == 0: pl(0, 2.5, 0, H, .1, "dark"); pl(2.5, 5, 0, H, .07, "burnt")
    elif i == 1:
        pl(0, 1.6, 0, 1.45); pl(1.6, 5, 0, 1.45, .13); pl(0, 3.2, 1.45, H, .11, m1); pl(3.2, 5, 1.45, H, .08)
        if not torn: f.rect(1.9, 3.1, .3, 1.2, .05, "gun", .12, .02, .13); f.grab(2.5, .75, .5, .18, r=.03); f.louv(3.6, 4.6, 1.8, 2.7, 6, .08, .06); f.hazard(1.75, 4.8, .1, .24, 16, .13)
        else: f.louv(.3, 1.2, .35, 1.05, 5, .09, .06)
    elif i == 2:
        pl(0, 5, 0, .75, .16); pl(0, 1.3, .75, H, .1, m1); pl(3.7, 5, .75, H, .1, m1)
        if not torn:
            f.rect(1.36, 3.64, .84, H - .1, .05, "dark", .1, .02); [F(f.at(0, .95 + .27 * k, .05), f.u, f.v * .5 + f.n).rect(1.5, 3.5, 0, .22, .02, "gun", 0, 0, 0, True) for k in range(11)]; f.strip((1.36, .8), (1.36, H - .1), .12, .1, "paint", .02, .05); f.strip((3.64, .8), (3.64, H - .1), .12, .1, "paint", .02, .05); f.rect(.3, 1.0, 2.6, 3.3, .04, "orange", .08, .02, .1)
        else: pl(1.3, 3.0, .75, 2.4, .1); f.rect(1.36, 2.2, 2.5, H - .1, .05, "dark", 0, .01)
    elif i == 3: pl(0, 2.5, 0, H, .12); pl(2.5, 5, 0, H, .09, m1); (not torn) and (f.rect(2.9, 4.6, .6, 1.4, .05, "Glass", .1, 0, .08), [f.rect(a, b, .5, 1.5, .12, "gun", .05, .02, .08) for a, b in ((2.75, 2.95), (4.55, 4.75))])
    else:
        pl(0, 2.5, 0, H, .1, m1); pl(2.5, 5, 0, 1.7, .1); pl(2.5, 5, 1.7, H, .14)
        if not torn: f.rect(.5, 2.0, .6, 2.2, .18, "gun", .2, .06, .1); f.rect(.75, 1.75, .85, 1.95, .02, "rubber", .1, 0, .28); [f.rect(.75, 1.75, .92 + .2 * k, 1.0 + .2 * k, .03, "dark", 0, .01, .3) for k in range(5)]; cyl(f.at(3.6, .8, .1), f.at(3.6, .8, .45), .22, 12, .03, m="dark")
for _i in range(5):
    LIBF[f"hu{_i}"] = lambda i=_i: hullp(i); LIBF[f"ht{_i}"] = lambda i=_i: hullp(i, 1); LIBF[f"hr{_i}"] = lambda i=_i: ribh(i)
MIR = mv(HB, 0, 0) @ SX                                                                   # 한 칸 안에서 앞뒤를 뒤집는다(찢긴 쪽 바꾸기)
def hbay(k, R="uuuuu", L_="uuuuu", flip=False):
    """k번째 칸. R·L_ = 오른(+Y)·왼(-Y) 면 0~4의 상태: u 성함, t 찢김, r 뼈대만, - 없음."""
    M = mv(HB * k, 0, 0) @ (MIR if flip else I4)
    for S_, W_ in ((R, I4), (L_, SY)): [use(f"h{c}{i}", M @ W_) for i, c in enumerate(S_) if c != "-"]
def hcol(x0, x1, skip=()):
    for i, (a, b) in enumerate(zip(HULL, HULL[1:] + HULL[:1])):
        if i not in skip: m = Vector((0, 2.6)); a, b = Vector(a), Vector(b); Cx([tuple(v) for v in (a, b, b.lerp(m, .04), a.lerp(m, .04))], x0, x1)
CW, CZ0, CZ1 = 1.75, .4, 3.4
@lib
def co_floor():
    slab(0, HB, -6.6, 6.6, .12, .26, "dark", 0); [slab(x - .1, x + .1, -6.6, 6.6, -.15, .12, "gun", 0) for x in (.1, 2.5, 4.9)]; t = top(.26); [t.rect(.04 + 1.25 * k, 1.21 + 1.25 * k, *sorted((s * .03, s * 1.6)), .14, ("paint2", "gun")[(k + (s > 0)) % 2], .06, .015) for k in range(4) for s in (-1, 1)]; [t.strip((.25 + 1.25 * k + .17 * j, s * .35), (.25 + 1.25 * k + .17 * j, s * 1.25), .05, .008, "tread", .003, .14) for k in range(4) for s in (-1, 1) for j in range(5)]
@lib
def co_wall():
    """통로 벽 한 칸(+Y 쪽, 안쪽 = -Y)."""
    f = F((0, CW, 0), X, Z); slab(0, HB, CW, CW + .16, .26, 3.5, "dark", 0); [slab(x - .15, x + .15, CW - .16, CW + .3, .26, 3.5, "gun", .03) for x in (.15, 2.5, 4.85)]
    for a, b in ((.34, 2.3), (2.7, 4.66)): f.rect(a, b, .5, 1.35, .09, "paint", .1, .03); f.rect(a, b, 1.45, 2.65, .06, "paint2", .12, .025); f.bolts([(q, z) for q in (a + .13, b - .13) for z in (.63, 1.22)], .09, .025); f.rect(a, b, 2.75, 3.3, .05, "dark", .05, .02)
    f.louv(3.0, 4.3, 1.7, 2.3, 5, .06, .04); f.rect(.7, 1.9, 1.7, 2.4, .05, "gun", .06, .02, .06); f.rect(.8, 1.35, 1.82, 2.28, .012, "rubber", .02, 0, .11); [cyl(f.at(1.55 + .14 * k, 1.95, .11), f.at(1.55 + .14 * k, 1.95, .15), .04, 10, m="steel") for k in range(2)]
    [cyl((0, CW - .1 - .02 * k, 2.82 + .16 * k), (HB, CW - .1 - .02 * k, 2.82 + .16 * k), .055 - .008 * k, 8, m=("copper", "steel", "orange")[k]) for k in range(3)]; g = F((0, CW + .16, 0), -X, Z); [g.rect(-b, -a, .5, 3.2, .03, "gun", .05, .01) for a, b in ((.4, 2.3), (2.7, 4.6))]; cable([(0, CW + .3, 2.6), (1.5, CW + .35, 2.3), (3.2, CW + .3, 2.7), (HB, CW + .3, 2.6)], .05)
@lib
def co_ceil():
    slab(0, HB, -5.75, 5.75, 3.5, 3.66, "dark", 0); [slab(x - .1, x + .1, -5.75, 5.75, 3.66, 3.95, "gun", 0) for x in (.1, 2.5, 4.9)]; f = F((0, 0, 3.5), X, -Y)
    [f.rect(.1 + 2.5 * k, 2.4 + 2.5 * k, *sorted((s * .5, s * 1.55)), .06, "paint2", .06, .02) for k in range(2) for s in (-1, 1)]; [cyl((0, y, 3.32), (HB, y, 3.32), r, 8, m=m) for y, r, m in ((-.25, .09, "paint"), (0, .06, "copper"), (.2, .05, "rubber"))]; [slab(x - .05, x + .05, -.45, .45, 3.22, 3.5, "dark") for x in (1.2, 3.7)]; f.rect(2.0, 3.0, -.42, .42, .22, "gun", .05, .03); f.rect(2.1, 2.9, -.3, .3, .01, "rubber", 0, 0, .22)
@lib
def co_bulk():
    """선체 안 격벽 반쪽(+Y). 통로 자리는 비었다. 두께 .2, x = 0."""
    P_ = [(CW + .2, -2.3), (3.6, -2.3), (6.6, -.2), (7.2, 2.8), (5.5, 6.2), (3.1, 7.3), (0, 7.3), (0, 3.66), (CW + .2, 3.66)]; prism(P_, -.1, .1, "dark", 0)
    for s in (-1, 1): f = F((s * .1, 0, 0), Y * s, Z); [f.pan([(s * a, b) for a, b in q], .05, m, .02) for q, m in (([(2.2, .4), (6.4, .4), (7.0, 2.8), (6.7, 3.3), (2.2, 3.3)], "paint2"), ([(.2, 4.0), (6.4, 4.0), (5.4, 6.0), (3.0, 7.1), (.2, 7.1)], "paint"))]; [f.strip((s * a, 4.2), (s * (a + .6), 6.4), .14, .06, "gun", .02, .05) for a in (.8, 2.4)]; f.strip((s * 2.4, .7), (s * 6.4, 2.9), .16, .06, "gun", .02, .05)
def corr(k, ceil=True, wR=True, wL=True, floor=True):
    M = mv(HB * k, 0, 0); floor and (use("co_floor", M), C(HB * k, HB * (k + 1), -6.6, 6.6, .1, CZ0))
    if ceil: use("co_ceil", M); C(HB * k, HB * (k + 1), -5.7, 5.7, 3.4, 3.66)
    for on, W_, s in ((wR, I4, 1), (wL, SY, -1)): on and (use("co_wall", M @ W_), C(HB * k, HB * (k + 1), *sorted((s * (CW - .1), s * (CW + .2))), .3, 3.5))
def bulk(x): use("co_bulk", mv(x, 0, 0), mv(x, 0, 0) @ SY); [C(x - .1, x + .1, *sorted((s * 1.95, s * 6.6)), .4, 3.5) for s in (-1, 1)]
def guts(x, d, r, n=9):
    """찢긴 끝에서 삐져나온 전선, 관, 보."""
    for _ in range(n): y = r.choice((-1, 1)) * r.uniform(2.3, 5.4); z = r.choice((3.9, 5.2, 6.4, 2.6)); L = r.uniform(.8, 2.6); z = min(z, 9.6 - abs(y) * .75); cable([(x - d * .6, y, z), (x + d * L * .5, y + r.uniform(-.2, .2), z - .1), (x + d * L * .8, y + r.uniform(-.4, .4), z - L * .5), (x + d * L * .75, y + r.uniform(-.5, .5), z - L * r.uniform(.8, 1.3))], r.choice((.03, .045, .07)), r.choice(("rubber", "rubber", "copper")), 5)
    for _ in range(5): y = r.uniform(-5, 5); z = r.choice((3.72, .1)); beam((x - d * .5, y, z), (x + d * r.uniform(.5, 1.7), y + r.uniform(-.4, .4), z - r.uniform(0, .6)), .14, .2, r.choice(("gun", "burnt")))
    for y in (-2.6, 3.1): cyl((x - d, y, 4.6), (x + d * r.uniform(.3, 1.2), y, 4.6), .2, 12, m="paint2"); cyl((x + d * .1, y, 4.6), (x + d * .25, y, 4.6), .26, 12, m="dark")
@item("wrecked_colony_ship")
def Wreck_Mid():
    """부러진 가운데 토막(40m). 양 끝이 트인 통로로 걸어 지나간다. z = 0이 땅. -X 끝에서 들어가 +X 끝의 비탈판으로 나온다."""
    r = random.Random(4); k0 = mark(); hbay(0, "utttt", "utttr"); hbay(1, "uuuru", "uuuuu"); hbay(2); hbay(3, "uuuuu", "urruu"); hbay(4, "uttrr", "uuttr", True); [corr(k, ceil=k != 4, wR=k != 4, wL=k != 3) for k in range(5)]; [bulk(x) for x in (2.6, 10, 15, 22.4)]; guts(1.2, -1, r); guts(24.0, 1, r, 7); hcol(1.5, 15, (0, 9)); hcol(15, 20, (0, 6, 7, 9)); hcol(20, 24, (0, 9)); beam((21, -1.2, 3.5), (24.3, .4, .5), .2, .3, "burnt"); slab(21.4, 24.2, -5.5, -.6, 3.3, 3.45, "burnt", 0); shift(k0, mv(-20.6, 0, 0))
    k1 = mark(); hbay(0, "utttr", "utrtt"); hbay(1, "uuuuu", "uuruu"); hbay(2, "uuttt", "ututr", True); [corr(k, ceil=k != 0, wL=k != 2) for k in range(3)]; [bulk(x) for x in (4.9, 12.2)]; guts(.8, -1, r, 7); guts(13.6, 1, r); hcol(.6, 14, (0, 9)); shift(k1, mv(4.6, .5, -.1) @ rz(-5) @ ry(-4.5) @ rx(4))
    for a in ((3.6, -4.6, 6.6), (4.6, 5.6, 3.5), (4.4, 2.0, 7.4)): v = Vector(a); wire([v - X * 1.1, v + Vector((-.3, .1, .25)), v + Vector((.5, -.1, .1)), v + Vector((1.2, .2, -.3))], .12, "burnt", 6)
    # 끊긴 자리의 바닥판, 양 끝의 비탈판
    n0 = mark(); F((0, 0, 0), X, Y).pan([(-1.1, -1.7), *jag((1.6, -1.7), (1.5, 1.8), 5, .3, r), (-1.2, 1.8)], .1, "gun", .02, 0, True); C(-1.1, 1.5, -1.7, 1.8, 0, .1); shift(n0, mv(4.3, .2, .36) @ rx(2) @ ry(-1))
    for x, w, L, h, s in ((-20.4, 1.5, 3.4, .42, -1), (19.0, 1.6, 7.6, 1.6, 1)): n0 = mark(); g = top(0); g.pan([(0, -w), (L, -w * .9), *jag((L, -w * .9), (L * .97, w), 4, .3, r)[1:], (0, w)], .12, "paint", .03, -.12, True); [g.rect(.3 + .7 * k, .4 + .7 * k, -w * .8, w * .8, .03, "gun", 0, .01) for k in range(int(L / .7))]; C(0, L, -w, w, -.12, 0); shift(n0, (mv(x, 0 if s < 0 else -.75, h) @ (rz(180) if s < 0 else rz(-6)) @ ry(math.degrees(math.asin(min(1, h / L))))))
    P(); pt("In", (-23, 0, 0)); pt("Out", (27, -1.5, 0)); pt("Fx", (4.4, 1.0, 3.2))
def hullloft(St, y0=0):
    """[(x, 배율y, 배율z, 내려앉음)] 단면을 +X로 잇는다."""
    return [(x, [(y * a, (z - 2) * b + 2 - dz) for y, z in HULL]) for x, a, b, dz in St]
@item("wrecked_colony_ship")
def Wreck_Bow():
    """선수(24m). 코가 땅에 박혔다. -X가 부러진 면."""
    r = random.Random(9); K = hullloft([(4.2, 1, 1, 0), (9, 1, 1, 0), (14.5, .9, .86, .5), (19.5, .66, .6, 1.3), (23.5, .34, .3, 2.0)]); hbay(0, "utttt", "uuttt"); corr(0, ceil=True); bulk(3.9); guts(1.2, -1, r); n0 = len(sk.OBJ); loft(K, "dark")
    n1 = len(sk.OBJ); skin(K[0], K[1], .12, "paint", .04, (0, 2), .2, .05); skin(K[0], K[1], .1, "paint2", .04, (1, 3), .2, .05); skin(K[1], K[2], .14, "paint2", .05, (0, 2), .25, .06); skin(K[1], K[2], .11, "paint", .05, (1, 3), .2, .05); skin(K[2], K[3], .12, "paint", .05, (1, 3), .2, .05); skin(K[2], K[3], .09, "dark", .05, (0,), .2, .04); skin(K[3], K[4], .14, "burnt", .05, (0, 1), .15, .05); skin(K[3], K[4], .12, "paint2", .05, (2, 3), .15, .05)
    for f, a, b, H in frames(K[0], K[1], (1, 2)): f.louv(-a * .5, a * .5, 1.0, 2.2, 7, .12, .08); f.rect(-a * .7, a * .7, 3.0, 4.2, .08, "gun", .15, .03, .12)
    # 코에 묻힌 함교: 비스듬한 깨진 창 띠
    f, a, b, H = frames(K[2], K[3], (2,))[0]; f.pan(trap(a, b, H, .1, H - .1, .1), .22, "gun", .06)
    for k in range(4): z0, z1 = .5 + 1.08 * k, 1.42 + 1.08 * k; q = trap(a, b, H, z0, z1, .55); f.pan(q, .02, "rubber", 0, .22); f.pan([q[0], q[1], ((q[1][0] * .2 + q[2][0] * .8), z1 - .3 * (k % 2)), (q[0][0] * .55, z0 + .35 + .2 * (k % 3))], .03, "Glass", 0, .23); f.strip((-a + .5, z0 - .08), (a - .5, z0 - .08), .16, .12, "paint", .03, .22)
    rep(n1, [SX]); f, a, b, H = frames(K[1], K[2], (4,))[0]; f.pan(trap(a, b, H, .2, H - .2, .3), .15, "paint", .06); f.rect(-1.2, 1.2, 1.2, 3.6, .25, "gun", .3, .08, .15); f.rect(-.9, .9, 1.5, 3.3, .02, "rubber", .2, 0, .4); [f.rect(-.9, .9, 1.62 + .3 * k, 1.75 + .3 * k, .05, "dark", 0, .01, .42) for k in range(6)]; f = frames(K[2], K[3], (4,))[0]; f[0].pan(trap(*f[1:], .15, f[3] - .15, .15), .14, "paint2", .05); f = frames(K[0], K[1], (4,))[0]; [f[0].rect(*sorted((s * .05, s * 3.0)), .1, 4.6, .1, m, .2, .05) for s, m in ((-1, "paint"), (1, "burnt"))]; f = frames(K[3], K[4], (4,))[0]; f[0].pan(trap(*f[1:], .1, f[3] - .1, .1), .14, "orange", .05)
    f0 = F((0, 0, 0), X, Y); f0.pan(inset(K[4][1], .12), .25, "gun", .08, 23.5); xf(n0, XY)
    for s in (-1, 1): poly([(12, -1.4), (23.2, .1), (24.6, .5), (24.2, 1.3), (22.6, 1.1), (12, .4)], *sorted((s * 2.2, s * 2.7)), .06, m="dark"); beam((20.5, s * 2.45, .7), (17.5, s * 3.8, 2.4), .22, .3, "gun")
    beam((9.6, 2.2, 7.5), (8.2, 3.4, 11.6), .16, .16, "gun"); beam((8.2, 3.4, 11.6), (9.7, 4.2, 12.4), .1, .1, "burnt"); beam((10.2, -2.4, 7.4), (10.6, -2.6, 9.4), .3, .4, "paint", .04); cyl((10.6, -2.6, 9.4), (11.2, -2.7, 9.9), .5, 14, .03, .7, m="shell")
    hcol(.8, 9, (0, 9))
    for a, b in zip(K[1:], K[2:]):
        V = [Vector((a[0], *q)) for q in a[1]] + [Vector((b[0], *q)) for q in b[1]]; n = 10; COLS.append((V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]))
    C(3.8, 4.0, -7, 7, 0, 7.4); P(); pt("In", (0, 0, .4)); pt("Fx", (1.0, 2.5, 3.2))
@lib
def dr_ring():
    """고리 추진기의 고리 하나(축 X, 반지름 2.3). 빛나던 코일은 꺼져 있다."""
    loft([(-.42, ngon(2.3, 24)), (-.28, ngon(2.5, 24)), (.28, ngon(2.5, 24)), (.42, ngon(2.3, 24)), (.36, ngon(1.95, 24)), (-.36, ngon(1.95, 24)), (-.42, ngon(2.3, 24))], "gun", (0, 0), XY); n0 = len(sk.OBJ); prism([(-.42, 2.36), (.42, 2.36), (.36, 2.66), (-.36, 2.66)], -.34, .34, "paint", .04); prism([(-.2, 2.64), (.2, 2.64), (.2, 2.72), (-.2, 2.72)], -.2, .2, "orange", .02); rep(n0, [Matrix.Rotation(pi / 4 * k, 4, "X") for k in range(1, 8)]); loft([(-.2, ngon(1.94, 24)), (.2, ngon(1.94, 24)), (.2, ngon(1.9, 24)), (-.2, ngon(1.9, 24)), (-.2, ngon(1.94, 24))], "cell", (0, 0), XY)
    n0 = len(sk.OBJ); [cyl((x, 1.98 * cs(7.5), 1.98 * sn(7.5)), (x, 2.2 * cs(7.5), 2.2 * sn(7.5)), .07, 6, m="copper") for x in (-.4, .4)]; rep(n0, [Matrix.Rotation(pi / 12 * k, 4, "X") for k in range(1, 24)])
def drive(n, miss=()):
    """고리 n개를 살로 이은 추진기(-X로 뻗는다)."""
    use("dr_ring", *[mv(-1.4 - 2.3 * k, 0, 0) for k in range(n) if k not in miss]); L = 1.4 + 2.3 * (n - 1) + .7; n0 = len(sk.OBJ); cyl((.3, 0, 2.45), (-L, 0, 2.45), .13, 8, m="steel"); [cyl((-2.55 - 2.3 * k, 0, 2.45), (-2.3 - 2.3 * k, 0, 2.45), .22, 10, .02, m="dark") for k in range(n - 1)]; rep(n0, [Matrix.Rotation(pi / 2 * k + .4, 4, "X") for k in range(1, 4)]); cyl((.5, 0, 0), (-1.0, 0, 0), 1.7, 20, .06, 1.2, m="dark"); cyl((-1.0, 0, 0), (-2.6, 0, 0), 1.0, 16, .05, .25, m="gun"); Cx(ngon(2.6, 8), -L, .4)
@item("wrecked_colony_ship")
def Wreck_Stern():
    """엔진부(24m). +X가 부러진 면, 뒤로 고리 추진기 셋."""
    r = random.Random(12); hbay(0, "uuttt", "ututt", True); corr(0); bulk(.6); guts(3.8, 1, r); K = hullloft([(-10, .86, .84, .1), (-6, 1.04, 1.06, 0), (-.5, 1.04, 1.06, 0), (.6, 1, 1, 0)]); n0 = len(sk.OBJ); loft(K, "dark"); n1 = len(sk.OBJ)
    skin(K[1], K[2], .16, "paint", .05, (1, 3), .25, .06); skin(K[1], K[2], .12, "paint2", .05, (0, 2), .25, .05); skin(K[0], K[1], .14, "burnt", .05, (0, 2), .2, .05); skin(K[0], K[1], .11, "gun", .05, (1, 3), .2, .05)
    for f, a, b, H in frames(K[1], K[2], (1, 2)): [f.rect(-a * .8, a * .8, .7 + .62 * j, 1.05 + .62 * j, .22, "dark", .04, .03, .12) for j in range(7)]
    for f, a, b, H in frames(K[0], K[1], (2,)): f.rect(-a * .6, a * .6, .8, 2.6, .2, "orange", .2, .05, .14)
    rep(n1, [SX]); f = frames(K[1], K[2], (4,))[0]; [f[0].rect(*sorted((s * .1, s * 3.0)), .3 + 1.8 * j, 1.9 + 1.8 * j, .2, ("paint", "paint2")[(j + (s > 0)) % 2], .2, .06) for s in (-1, 1) for j in range(3)]; f = frames(K[0], K[1], (4,))[0]; f[0].pan(trap(*f[1:], .1, f[3] - .1, .1), .14, "paint", .06); xf(n0, XY)
    for s in (-1, 1): poly([(-9.5, 7), (-5.4, 7.8), (-6.2, 11.6), (-8.0, 12.6), (-9.0, 12.2)] if s > 0 else [(-9.5, 7), (-5.4, 7.8), (-5.9, 9.6), (-7.2, 9.2), (-7.9, 10.1), (-9.2, 9.4)], *sorted((s * 3.0, s * 3.5)), .08, m="paint" if s > 0 else "burnt")
    [F((0, s * 3.5 if e == s else s * 3.0, 0), -X * e, Z).pan(inset(ccw([(-e * a, b) for a, b in ([(-9.2, 7.9), (-6.2, 8.2), (-6.7, 11.0), (-8.1, 11.8), (-8.7, 11.4)] if s > 0 else [(-9.1, 7.7), (-6.3, 8.0), (-6.4, 8.9), (-7.4, 8.5), (-8.9, 8.9)])]), .02), .09, "paint2" if s > 0 else "gun", .03) for s in (-1, 1) for e in (-1, 1)]
    for (y, z, n, miss, M) in ((3.7, 1.5, 4, (), I4), (-3.8, 1.3, 4, (3,), rz(5) @ ry(-4)), (0, 5.4, 3, (), ry(-2))): k = mark(); drive(n, miss); shift(k, mv(-10, y, z) @ M)
    [tube([(-9.9, y, 3.4), (-10.6, y * 1.1, 3.6), (-10.9, y * .8, 4.4)], .16, "copper", 8) for y in (-2.0, 2.2)]; hcol(-10, 4, (0, 9)); C(-.2, .5, -7, 7, 0, 7.4); P(); pt("In", (4.6, 0, .4)); pt("Fx", (-10.6, 1, 4.2))
@item("wrecked_colony_ship")
def Wreck_Ring():
    """떨어져 나가 땅에 박힌 추진기 고리. 사이로 걸어 지날 수 있다."""
    k = mark(); use("dr_ring"); cyl((-.2, 0, 2.45), (1.3, .1, 2.6), .13, 8, m="steel"); [Cx([(2.5 * cs(a), 2.5 * sn(a)), (2.5 * cs(a + 30), 2.5 * sn(a + 30)), (1.95 * cs(a + 30), 1.95 * sn(a + 30)), (1.95 * cs(a), 1.95 * sn(a))], -.4, .4) for a in range(0, 360, 30)]; shift(k, mv(0, 0, 1.55) @ rz(12) @ ry(14)); P()
@item("wrecked_colony_ship")
def Wreck_Pod():
    """부러져 떨어진 수직 추진기 통(지름 4.4m)."""
    k = mark(); loft([(-.9, ngon(2.0, 24)), (-.7, ngon(2.2, 24)), (.7, ngon(2.2, 24)), (.95, ngon(1.95, 24)), (.8, ngon(1.8, 24)), (-.8, ngon(1.8, 24)), (-.9, ngon(2.0, 24))], "gun", (0, 0)); n0 = len(sk.OBJ); F((2.2 * cs(7.5), 0, -.55), Y, Z).rect(-.5, .5, 0, 1.1, .08, "paint", .08, .03, .02); rep(n0, [rz(30 * j) for j in range(1, 12) if j not in (2, 3)]); n0 = len(sk.OBJ); fanwheel(1.75, 9, .24, "steel", .4); [box((0, 0, -.45), (3.6, .16, .25), .02, (0, 0, a), m="dark") for a in (.3, .3 + pi / 2)]
    poly([(1.9, -.5), (4.2, -.35), (4.9, .1), (4.4, .45), (1.9, .5)], -.35, .35, .06, m="paint2"); guts_ = random.Random(3); [cable([(4.3, y, 0), (5.0, y * 2, .1), (5.3, y * 3 + guts_.uniform(-.3, .3), -.5)], .045) for y in (-.2, 0, .2)]; Cz(ngon(2.2, 10), -.9, .9); Cb((1.9, 0, 0), (4.6, 0, .05), .7, .9); shift(k, mv(0, 0, 1.0) @ rx(24) @ ry(12)); P()
@item("wrecked_colony_ship")
def Wreck_PlateA():
    """떨어진 옆판 한 칸. 땅에 비스듬히 기댄다."""
    k = mark(); use("hu1", mv(-2.5, -7.0, -1.2)); Cb((0, -.1, 1.0), (0, .55, 4.0), 5.0, .4); shift(k, mv(0, 0, .2) @ rx(58) @ mv(0, 0, -1)); P()
@item("wrecked_colony_ship")
def Wreck_PlateB():
    """찢긴 선체 조각과 갈비."""
    k = mark(); use("ht2", mv(-2.5, -7.5, -2.8)); use("hr3", mv(-2.5, -7.5, -2.8)); Cb((1.0, 0, 0), (1.0, -1.8, 3.6), 3.0, .4); shift(k, mv(0, 0, -.35) @ rz(20) @ rx(12)); P()
LAY["wrecked_colony_ship"] = lambda: dict(crash=[["Wreck_Mid", 0, 0, 0], ["Wreck_Bow", 33, 9, -.6, 24, 6, 7], ["Wreck_Stern", -38, -9, -.7, -14, -9, 12], ["Wreck_Ring", -22, -19, 0, 40], ["Wreck_Pod", 12, -16, 0, 200], ["Wreck_PlateA", 3, -12.5, 0, 12], ["Wreck_PlateB", -14, -12, 0, -30], ["Wreck_PlateA", 27, -10, 0, 110]])
VIEW["wrecked_colony_ship"] = lambda put, out, kit: (pics(put, out, kit, [("far", "crash", (14, -78, 2.2), (-3, 0, 3), 24), ("air", "crash", (22, -52, 26), (-2, -2, 1), 26), ("bow", "crash", (52, -14, 3), (38, 8, 3.5), 24), ("stern", "crash", (-66, -26, 4), (-42, -9, 3.5), 26), ("mouth", "crash", (-31, -5.5, 1.9), (-18, 0, 3.4), 20), ("break", "crash", (9, -17, 3), (4, 0, 3.6), 24), ("out", "crash", (31, -7, 2), (17, 0, 3.6), 22), ("lod2", "crash", (22, -52, 26), (-2, -2, 1), 26, None, 0, 2), ("col", "crash", (22, -52, 26), (-2, -2, 1), 26, None, 0, 9)], men=[(-23.5, -1.2, 0), (5, -9, 0), (23.5, -3, 0), (45, 1, 0), (-22, -15.5, 0)]),
    pics(put, out, kit, [("in1", "crash", (-18.8, .3, 2.05), (0, 0, 2.0), 17), ("in2", "crash", (-.5, .6, 2.05), (12, 0, 2.2), 17), ("in3", "crash", (12, .4, 2.6), (24, -1, 2.4), 17)], men=[(-11, .4, .4), (7.5, .5, .5)], lamps=[((x, 0, 3.1), 220, .8) for x in (-16, -6, 10)]))

# ==================== 3. 버려진 개척 광산 ====================
# 갱도 규격: 폭 5, 높이 4.2. 조각 끝은 모두 같은 단면이고 이음매를 강철 틀이 덮는다. 바닥 z = 0. 선로는 따로 놓는다(Mine_Rail_3m).
TP = [(2.45, -.15), (2.6, 1.0), (2.55, 2.2), (2.05, 3.3), (1.15, 4.0), (0, 4.2)]; TP = TP + [(-y, z) for y, z in TP[:5][::-1]]
def solid(rings):
    """[[점…]…] 고리들을 이은 닫힌 덩어리(remesh용)."""
    bm = bmesh.new(); R = [[bm.verts.new(p) for p in q] for q in rings]; n = len(R[0])
    for a, b in zip(R, R[1:]):
        for i in range(n): j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(R[0][::-1]); bm.faces.new(R[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return raw(bm, "rock")
def bore(path, wk=lambda t: 1, hk=lambda t: 1, prof=TP):
    """path [(x, y)…]를 따라 판 굴."""
    P_ = [Vector((*p, 0)) for p in path]; R = []
    for i, p in enumerate(P_): d = (P_[min(i + 1, len(P_) - 1)] - P_[max(i - 1, 0)]).normalized(); s = Z.cross(d); t = i / (len(P_) - 1); R.append([p + s * (y * wk(t)) + Z * (z * (hk(t) if z > 0 else 1)) for y, z in prof])
    return solid(R)
def rockin(n0, ends, seed, vox=.34, amp=.55):
    """굴 덩어리를 바위 벽으로. ends [(점, 방향)] = 트인 끝."""
    E_ = [(Vector(p), Vector(d).normalized()) for p, d in ends]
    def fade(c): return min([1.0] + [max(.12, min(1, -(c - p).dot(d) / 1.2)) for p, d in E_]) * (.22 if c.z < .25 else 1)
    return remesh(n0, vox, amp, .55, seed, fade, "rock", True, E_)
def tcol(L, x0=0): C(x0, L, -3, 3, -.4, 0); [C(x0, L, *sorted((s * 2.35, s * 2.9)), 0, 3.2) for s in (-1, 1)]; [Cb((x0, s * 1.7, 3.75), (L, s * 1.7, 3.75), 1.6, .3) for s in (-1, 1)]; C(x0, L, -1.3, 1.3, 4.0, 4.3)
@lib
def mn_set():
    """강철 받침 틀(원점 = 바닥 가운데, 두께 X)."""
    A_ = [(2.3, -.1), (2.35, 2.3), (1.5, 3.75), (0, 3.95)]
    for s in (-1, 1):
        for a, b in zip(A_, A_[1:]): beam((0, s * a[0], a[1]), (0, s * b[0], b[1]), .22, .24, "dark", .02)
        for y, z in ((2.36, 2.3), (1.5, 3.72)): box((0, s * y, z), (.34, .36, .36), .03, (s * -.5, 0, 0), m="gun"); [hexhead((e * .17, s * y, z + q), X * e, .04) for e in (-1, 1) for q in (-.09, .09)]
        box((0, s * 2.3, .06), (.5, .5, .14), .02, m="gun"); box((-.13, s * 2.3, 1.2), (.03, .14, .7), .005, m="orange")
    box((0, 0, 3.95), (.3, .5, .3), .03, m="gun")
@lib
def mn_lag():
    """틀 사이 널과 철망(2m 칸, +Y 쪽)."""
    for k, (y, z, a) in enumerate(((2.5, .5, 0), (2.52, .95, 0), (2.5, 1.45, .03), (2.46, 1.95, .05))): box((1.0 + .03 * (k % 2), y, z), (2.1 - .12 * (k % 3), .07, .34), .012, (a * 2, .015 * (-1) ** k, 0), m="wood" if k != 2 else "burnt")
    for a, b in (((2.35, 2.45), (1.65, 3.65)), ((1.45, 3.85), (.25, 4.03))): [cyl((.12 + .29 * k, *a), (.12 + .29 * k, *b), .012, 4, m="steel") for k in range(7)]; [cyl((0, a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q), (2, a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q), .012, 4, m="steel") for q in (.15, .5, .85)]
@lib
def mn_rail():
    """선로 1m(X 방향, 궤간 .9). 침목 윗면 .1, 선로 윗면 .24."""
    for x in (.25, .75): box((x, 0, .05), (.2, 1.5, .12), .015, (0, 0, .03 * (-1 if x < .5 else 1)), m="wood"); [box((x, s * .45, .118), (.16, .22, .02), .003, m="dark") for s in (-1, 1)]; [hexhead((x + e * .05, s * .45 + q, .128), Z, .02) for s in (-1, 1) for q, e in ((-.085, 1), (.085, -1))]
    for s in (-1, 1): prism([(a + s * .45, b) for a, b in RAILSEC], 0, 1, "steel", 0)
RAILSEC = [(-.055, .125), (.055, .125), (.055, .14), (.012, .155), (.012, .2), (.032, .212), (.032, .24), (-.032, .24), (-.032, .212), (-.012, .2), (-.012, .155), (-.055, .14)]
@lib
def mn_lamp(): box((0, 0, .06), (.34, .2, .14), .025, m="dark"); box((0, 0, -.06), (.26, .13, .12), .02, m="Glass"); [ring((x, 0, -.05), X, .1, .01, 10, "steel") for x in (-.09, 0, .09)]; box((0, 0, .18), (.08, .08, .16), .01, m="gun")
for _i in range(3): LIBF[f"rk{_i}"] = lambda i=_i: rockball((0, 0, 0), 1, ((1.15, .85, .7), (.9, 1.0, .85), (1.3, .75, .6))[i], i + 1, "rock", 2, .4)
def rk(c, r, i, a=0, b=0): use(f"rk{i % 3}", mv(*c) @ rz(a) @ rx(b) @ Matrix.Scale(r, 4))
def rubblepile(r, n, f, r0=.12, r1=.5): [rk(f(r), r0 + (r1 - r0) * r.random() ** 2.2, r.randrange(3), r.uniform(0, 360), r.uniform(-30, 30)) for _ in range(n)]
def fit(L, lag=(), step=2):
    use("mn_set", *[mv(x, 0, 0) for x in np.arange(0, L, step)])
    for x, s in lag: use("mn_lag", mv(x, 0, 0) @ (I4 if s > 0 else SY))
    cable([q for k in range(int(L / step)) for q in sag((k * step, 2.0, 3.0), ((k + 1) * step, 2.0, 3.0), .18, 5)[:-1]] + [(L, 2.0, 3.0)], .035); cyl((0, -2.1, 2.9), (L, -2.1, 2.9), .13, 10, m="paint2"); [cyl((x - .05, -2.1, 2.9), (x + .05, -2.1, 2.9), .18, 10, m="dark") for x in np.arange(1, L, 2)]
@item("mine_entrance")
def Mine_Straight():
    """곧은 갱도 6m(X 방향). 틀은 x = 0, 2, 4. 다음 조각의 틀이 끝을 덮는다."""
    bore([(x, 0) for x in np.linspace(-.8, 6.8, 9)]); rockin(0, [((0, 0, 0), -X), ((6, 0, 0), X)], 1); fit(6, ((0, 1), (2, 1), (4, -1))); use("mn_lamp", mv(3, 0, 3.7)); rubblepile(random.Random(1), 16, lambda r: (r.uniform(.2, 5.8), r.choice((-1, 1)) * r.uniform(1.6, 2.3), .02), .06, .28); tcol(6); P()
@item("mine_entrance")
def Mine_Fork():
    """갈림. -X에서 들어와 +X(9m)와 +Y(6m) 쪽으로 나간다."""
    bump = lambda k: lambda t: 1 + k * math.exp(-((t - .5) * 5) ** 2); bore([(x, 0) for x in np.linspace(-.8, 9.8, 12)], bump(.22), bump(.12)); bore([(4.5, y) for y in np.linspace(-.5, 6.8, 9)]); rockin(0, [((0, 0, 0), -X), ((9, 0, 0), X), ((4.5, 6, 0), Y)], 2)
    use("mn_set", I4, mv(1.6, 0, 0), mv(7.4, 0, 0), mv(4.5, 3.0, 0) @ rz(90), mv(4.5, 5.0, 0) @ rz(90)); use("mn_lag", SY, mv(4.5, 3, 0) @ rz(90))
    k = mark(); box((3.3, 2.75, 1.0), (.1, .1, 2.0), .01, m="dark"); box((3.25, 2.68, 1.75), (.9, .05, .5), .015, m="hazard"); poly([(2.92, 1.72), (3.35, 1.72), (3.35, 1.6), (3.6, 1.78), (3.35, 1.96), (3.35, 1.84), (2.92, 1.84)], 2.645, 2.66, .003, m="rubber"); box((3.25, 2.68, 1.2), (.9, .05, .44), .015, (0, .08, 0), m="paint2"); shift(k, mv(-1.2, -.75, 0))
    use("mn_lamp", mv(4.5, 0, 4.25)); rubblepile(random.Random(2), 26, lambda r: r.choice(((r.uniform(.3, 8.7), -r.uniform(1.8, 2.7), .02), (4.5 + r.choice((-1, 1)) * r.uniform(1.7, 2.3), r.uniform(2.8, 5.8), .02))), .06, .35)
    C(0, 9, -3, 6, -.4, 0); C(0, 9, -3.2, -2.5, 0, 4); [C(*x, 2.45, 6, 0, 3.6) for x in ((0, 2.1), (6.9, 9))]; C(0, 9, -3, 6, 4.5, 4.8); P(); pt("Out", (4.5, 6, 0))
@item("mine_entrance")
def Mine_Room():
    """넓은 방(길이 15, 폭 13, 높이 7). 남겨 둔 바위 기둥, 받침 기둥 셋, 버려진 발판과 상자."""
    hump = lambda t: max(0, math.sin(pi * min(1, max(0, (t - .1) / .8)))); w = lambda t: 1 + 1.55 * hump(t) ** .7; bore([(x, 0) for x in np.linspace(-.8, 15.8, 16)], w, lambda t: 1 + .68 * hump(t) ** .8); rockin(0, [((0, 0, 0), -X), ((15, 0, 0), X)], 3, .42, .9)
    n0 = len(sk.OBJ); loft([(-.4, ngon(1.9, 9)), (1.5, ngon(1.25, 9)), (3.6, ngon(1.15, 9)), (7.4, ngon(2.4, 9))], "rock", M=mv(6.2, 2.6, 0)); remesh(n0, .32, .55, .7, 6)
    use("mn_set", I4, mv(1.4, 0, 0), mv(13.6, 0, 0)); k = mark(); beam((0, 0, -.1), (0, 0, 6.6), .3, .3, "dark", .02); box((0, 0, .1), (.7, .7, .2), .03, m="gun"); box((0, 0, 6.55), (1.6, .5, .22), .03, m="gun"); [beam((0, 0, 5.2), (s * .75, 0, 6.45), .16, .16, "gun") for s in (-1, 1)]; [box((0, -.16, 1 + .5 * j), (.2, .02, .2), .004, m="orange") for j in range(2)]; C(-.2, .2, -.2, .2, 0, 6.6); shift(k, mv(8.8, -2.4, 0)); again(k, [mv(-3.4, .3, 0), mv(1.4, 5.2, -.3)])
    k = mark(); slab(0, 3.2, 0, 1.8, 1.6, 1.68, "wood", .01); [beam((x, y, 0), (x, y, 2.6), .1, .1, "steel") for x in (.1, 3.1) for y in (.1, 1.7)]; beam((.1, .1, .2), (3.1, .1, 1.5), .06, .06, "steel"); beam((.1, 1.7, 2.5), (3.1, 1.7, 2.5), .06, .06, "steel"); ladder(3.35, .9, 0, 2.6, .22, (0, 1)); C(0, 3.2, 0, 1.8, 1.5, 1.68); C(3.28, 3.42, .65, 1.15, 0, 2.6); box((1.0, 1.0, 1.95), (.9, .6, .55), .04, m="paint"); box((1.9, .9, 1.85), (.5, .5, .35), .03, m="orange"); shift(k, mv(8.6, -5.4, 0) @ rz(4)); hulk(5.6, 7.0, -5.5, -4.6, 0, 1.3, .1); C(5.6, 7, -5.5, -4.6, 0, 1.3)
    def edge_(r): x = r.uniform(1.5, 13.5); return (x, r.choice((-1, 1)) * (2.2 + 3.4 * math.sin(pi * (x - 1) / 13)) * r.uniform(.8, 1), .05)
    def foot_(r): a = r.uniform(0, 360); return (6.2 + 2.1 * cs(a), 2.6 + 2.1 * sn(a), .05)
    r = random.Random(5); rubblepile(r, 60, edge_, .08, .7); rubblepile(r, 24, foot_, .08, .4); C(0, 15, -7, 7, -.4, 0); C(5.1, 7.3, 1.5, 3.7, 0, 7)
    q = [(x, 2.35 * w((x + .8) / 16.6)) for x in (0, 1.5, 3, 5, 7.5, 10, 12, 13.5, 15)]
    for s in (-1, 1): [Cb((a[0], s * a[1], 3), (b[0], s * b[1], 3), .4, 6.5) for a, b in zip(q, q[1:])]
    P(); pt("Fx", (6.2, 0, 3))
@item("mine_entrance")
def Mine_Collapse():
    """무너진 곳: 4m 들어가면 막힌다. 부러진 틀과 흙더미."""
    bore([(x, 0) for x in np.linspace(-.8, 8, 9)], hk=lambda t: 1 + .35 * t); rockin(0, [((0, 0, 0), -X)], 4, .34, .7); n0 = len(sk.OBJ); solid([[Vector((x, y * k, z)) for y, z in ((3.2, -.5), (3.0, h * .75), (1.2, h), (-1.0, h * .9), (-2.9, h * .6), (-3.2, -.5))] for x, h, k in ((2.6, .15, .8), (4.0, 1.7, 1), (5.4, 3.6, 1.05), (8, 5, 1.1))]); remesh(n0, .32, .7, .8, 7, m="rubble")
    use("mn_set", I4, mv(2, 0, 0), mv(4.1, .3, -.55) @ rx(9) @ ry(16)); beam((3.2, 1.9, .3), (5.2, -.9, 3.1), .22, .24, "burnt", .02); beam((2.9, -2.2, .1), (4.8, -.6, 2.7), .2, .2, "wood", .02); beam((3.4, .2, 1.0), (5.0, 1.8, 2.9), .18, .18, "wood", .02); use("mn_lag", I4, mv(2, 0, 0) @ SY); cable([(0, 2.0, 3.0), (1, 2.0, 2.8), (2, 2.0, 3.0), (2.7, 1.8, 2.2), (3.2, 1.6, 1.3)], .035)
    def heap(r): x = 2.1 + 3.6 * r.random(); return (x, r.uniform(-2.3, 2.3), max(.02, (x - 2.5) * 1.05 + r.uniform(-.1, .15)))
    rubblepile(random.Random(8), 70, heap, .08, .75); C(0, 8, -3, 3, -.4, 0); [C(0, 6, *sorted((s * 2.35, s * 2.9)), 0, 4) for s in (-1, 1)]; Cy([(2.6, 0), (5.6, 3.6), (5.6, 5), (6.2, 5), (6.2, 0)], -2.6, 2.6); P(); pt("Fx", (3.8, 0, 2.6))
@item("mine_entrance")
def Mine_Portal():
    """바위 벼랑에 낸 입구. -X에서 들어가 x = 8에서 갱도와 이어진다. 강철 문틀, 반쯤 내려온 문, 무너진 차양."""
    n0 = len(sk.OBJ); [box(c, s, 0, a, m="rock") for c, s, a in (((5.0, 0, 4.0), (6.5, 19, 9.5), (0, .10, 0)), ((4.2, -6.5, 3.0), (7, 7, 8.6), (.1, .2, .3)), ((4.6, 6.6, 4.6), (6.6, 6, 12), (-.1, .16, -.2)), ((5.8, 1.5, 8.2), (5.5, 11, 4.6), (.15, .1, .1)), ((2.4, 7.9, .8), (4.4, 5, 3.6), (.2, .3, .5)), ((2.2, -8.8, .6), (4.5, 4.4, 3.4), (.2, -.2, .7)))]
    o = remesh(n0, .4, 1.5, .2, 11, lambda c: 1 if abs(c.y) > 3.4 or c.z > 5.2 else .25, strata=.9); bpy.context.view_layer.objects.active = o
    cut(o, [solid([[Vector((x, y * k, z * k - (.3 if z < 0 else 0))) for y, z in TP] for x, k in ((-4, 1.12), (3, 1.12), (12, 1.02))])]); bm = bmesh.new(); bm.from_mesh(o.data); [bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=p, plane_no=d, clear_outer=True) for p, d in (((8, 0, 0), X), ((0, 0, -.6), -Z))]; bm.to_mesh(o.data); bm.free(); slab(-1.5, 8, -2.7, 2.7, -.4, -.02, "rubble", 0); use("mn_set", mv(4.2, 0, 0), mv(6.2, 0, 0)); use("mn_lag", mv(4.2, 0, 0))
    for s in (-1, 1):                                                                    # 문틀 기둥
        k = mark(); prism([(2.55, -.2), (3.75, -.2), (3.75, 4.4), (3.3, 5.3), (2.55, 5.3)], .2, 1.7, "dark", .05); f = F((.2, 3.15, 0), -Y, Z); f.rect(-.52, .52, .2, 2.2, .12, "paint", .12, .05); f.rect(-.52, .52, 2.35, 4.2, .1, "paint2", .12, .05); f.bolts([(a, z) for a in (-.38, .38) for z in (.36, 2.04, 2.5, 4.05)], .12, .045); f.hazard(-.45, .45, .9, 1.25, 5, .122); beam((.1, 3.6, .1), (-1.8, 4.3, .1), .3, .3, "gun", .03); beam((-1.7, 4.25, .0), (.25, 3.6, 3.4), .22, .26, "gun", .03); C(0, 2.2, 2.5, 3.8, 0, 5.3); (s < 0) and shift(k, SY)
    prism([(-3.9, 5.1), (3.9, 5.1), (3.9, 6.0), (3.3, 6.7), (-3.3, 6.7), (-3.9, 6.0)], -.1, 1.8, "dark", .06); f = F((-.1, 0, 5.1), -Y, Z); [f.rect(a, b, .14, 1.42, .14, "paint", .16, .05) for a, b in ((-3.2, -1.1), (1.1, 3.2))]; f.rect(-1.0, 1.0, .1, 1.5, .2, "gun", .2, .05); f.strip((-.6, .4), (0, 1.15), .2, .06, "orange", .03, .2); f.strip((.6, .4), (0, 1.15), .2, .06, "orange", .03, .2); f.strip((-.52, .36), (.52, .36), .16, .06, "orange", .03, .2); f.hazard(-3.7, 3.7, .0, .12, 24, .02)
    for y in (-2.2, 2.2): box((-.35, y, 5.0), (.5, .7, .3), .05, m="gun"); box((-.4, y, 4.86), (.36, .52, .06), .01, m="Glass")
    n0 = len(sk.OBJ); g = F((0, 0, 0), -Y, Z); [g.rect(-2.5, 2.5, .42 * j, .42 * (j + 1) - .03, .08, "paint2" if j % 3 else "burnt", 0, .02, 0, True) for j in range(5)]; g.hazard(-2.4, 2.4, .05, .3, 16, .08); xf(n0, mv(1.2, .1, 3.0) @ rx(5) @ ry(7))
    k = mark(); slab(-6.2, 0, -3.4, 3.4, 5.3, 5.45, "dark"); t = top(5.45); [t.rect(-6.1 + 1.5 * j, -4.68 + 1.5 * j, *sorted((s * .05, s * 3.3)), .06, ("paint", "paint2", "burnt")[(j + (s > 0)) % 3], .08, .02) for j in range(4) for s in (-1, 1)]; [beam((x, -3.3, 5.2), (x, 3.3, 5.2), .16, .24, "gun") for x in (-6.0, -3.0)]; beam((-6.0, -3.2, -.1), (-6.0, -3.2, 5.2), .26, .26, "dark", .03); C(-6.2, 0, -3.4, 3.4, 5.2, 5.5); shift(k, mv(0, -3.2, 5.2) @ rx(-13) @ mv(0, 3.2, -5.2)); beam((-5.8, 3.1, -.1), (-5.9, 3.0, 2.2), .26, .26, "dark", .03); beam((-5.9, 3.0, 2.2), (-5.2, 2.5, 3.6), .24, .24, "burnt", .03)
    rubblepile(random.Random(21), 60, lambda r: (r.uniform(-2.5, 1.5), r.choice((-1, 1)) * r.uniform(3.6, 9.5), r.uniform(0, .3)), .12, 1.0); [Cb((1.6, y, 4.0), (8, y, 4.0), 6.6, 9.5) for y in (-6.6, 6.6)]; C(1.6, 8, -4, 4, 6.0, 11); C(-1.5, 8, -2.9, 2.9, -.4, -.02); [C(2, 8, *sorted((s * 2.4, s * 3.2)), 0, 5) for s in (-1, 1)]; P(); pt("In", (-3, 0, 0)); pt("Fx", (-.4, 2.2, 4.8))
HZ, HT = 17.0, 12.0                                                                       # 도르래 높이, 승강 깊이
@item("mine_entrance")
def Mine_Headframe():
    """수직 갱 위의 승강 탑(약 20m). Work = 승강 칸이 12m 내려갔다 올라온다. 옆 사다리로 도르래 발판까지 오른다. 갱 구멍 3.6m."""
    for s in (-1, 1):
        k = mark(); a, b = Vector((2.7, s * 2.7, 0)), Vector((1.25, s * 1.3, 15)); beam(a, b, .42, .42, "dark", .04); f = F(a + Vector((.21, 0, 0)), Y, b - a); [f.rect(-.26, .26, z, z + 2.3, .08, m, .08, .04) for z, m in ((.5, "paint"), (3.0, "paint2"), (5.5, "paint"), (8.0, "paint2"), (10.5, "paint"), (12.6, "paint2"))]; box(a + Z * .15, (1.3, 1.3, .6), .06, m="concrete"); box(a + Z * .55, (.8, .8, .22), .04, m="gun"); Cb(a, b, .5); again(k, [SX])
        a, b = Vector((-9.8, s * 2.6, 0)), Vector((-1.2, s * 1.35, 15.2)); beam(a, b, .36, .5, "dark", .04); f = F(a + Vector((-.12, 0, .22)), -Y, b - a); [f.rect(-.2, .2, .7 + 2.8 * j, 3.2 + 2.8 * j, .08, "paint" if j % 2 else "paint2", .07, .035) for j in range(6)]; box(a + Z * .15, (1.5, 1.3, .6), .06, m="concrete"); Cb(a, b, .5)
    L = lambda z, sx, sy: Vector((sx * (2.7 - 1.45 * z / 15), sy * (2.7 - 1.4 * z / 15), z)); Z_ = [3.6, 6.6, 9.4, 12.0, 14.4]
    for i, z in enumerate(Z_):
        [beam(L(z, *p), L(z, *q), .16, .2, "gun") for p, q in (((1, 1), (1, -1)), ((-1, 1), (-1, -1)), ((1, 1), (-1, 1)), ((1, -1), (-1, -1)))]
        if i: [(cyl(L(Z_[i - 1], *p), L(z, *q), .055, 8, m="steel"), cyl(L(Z_[i - 1], *q), L(z, *p), .055, 8, m="steel")) for p, q in (((1, 1), (-1, 1)), ((1, -1), (-1, -1)), ((1, 1), (1, -1)))]
    BS = lambda t, s: (-9.8 + 8.6 * t, s * (2.6 - 1.25 * t), 15.2 * t); [beam(BS(t, -1), BS(t, 1), .16, .2, "gun") for t in (.25, .5, .75)]; [cyl(BS(t, -1), BS(t + .25, 1), .05, 8, m="steel") for t in (.25, .5, .75)]
    # 꼭대기 발판과 지붕
    D_ = ((-2.6, 2.8, -2.4, -.75), (-2.6, 2.8, .75, 2.4), (1.7, 2.8, -.75, .75)); [(slab(*d, 15.0, 15.12, "gun"), C(*d, 14.95, 15.12)) for d in D_[::2]]; slab(-2.6, 2.3, .75, 2.4, 15.0, 15.12, "gun"); C(-2.6, 2.3, .75, 2.4, 14.95, 15.12); railing([(2.25, 2.35), (-2.55, 2.35), (-2.55, .8)], 15.12); railing([(-2.55, -.8), (-2.55, -2.35), (2.75, -2.35), (2.75, 1.1)], 15.12); [Cb(a, b, .06, 1.1) for a, b in (((-2.55, 2.35, 15.6), (2.2, 2.35, 15.6)), ((-2.55, -2.35, 15.6), (2.75, -2.35, 15.6)), ((2.75, -2.35, 15.6), (2.75, 1.1, 15.6)))]
    [beam((x, y, 15), (x, y, 19.0), .2, .2, "dark", .02) for x in (-1.9, 1.9) for y in (-.95, .95)]; [beam((-1.9, y, HZ - .35), (1.9, y, HZ - .35), .2, .3, "gun", .02) for y in (-.95, .95)]; poly([(-3.6, 18.6), (3.0, 19.7), (3.0, 19.86), (-3.6, 18.76)], -2.0, 2.0, .02, m="dark"); n = Vector((6.6, 0, 1.1)); t = F((-3.6, 0, 18.76), n, Y); [t.rect(.05 + 1.65 * j, 1.62 + 1.65 * j, *sorted((s * .04, s * 1.95)), .06, "orange" if j == 1 else ("paint", "paint2")[(j + (s > 0)) % 2], .07, .02) for j in range(4) for s in (-1, 1)]
    ladder(2.62, 1.75, 0, 16.1, .24, (0, 1), cage=(1, 0, 0)); [beam((2.7 - 1.45 * z / 15, 1.75, z), (2.62, 1.75, z), .08, .08, "dark") for z in Z_]; C(2.55, 2.69, 1.5, 2.0, 0, 16.1); pt("Climb0", (3.2, 1.75, 0)); pt("Climb1", (1.9, 1.6, 15.12))
    # 갱 어귀, 권양기 집
    for M in (I4, rz(90), rz(180), rz(270)): k = mark(); slab(-2.6, 1.8, 1.8, 2.6, -.4, .06, "concrete", .03); C(-2.6, 1.8, 1.8, 2.6, -.4, .06); shift(k, M)
    [(railing([(-1.9, s * 1.9), (1.9, s * 1.9)], .06), Cb((-1.9, s * 1.9, .6), (1.9, s * 1.9, .6), .06, 1.1)) for s in (-1, 1)]
    k = mark(); slab(-14.6, -10.6, -2.6, 2.6, -.4, .1, "concrete", .04); [(beam((-14.3, s * 2.4, 0), (-14.3, s * 2.4, 3.4), .24, .24, "dark"), beam((-10.9, s * 2.4, 0), (-10.9, s * 2.4, 4.0), .24, .24, "dark")) for s in (-1, 1)]; poly([(-14.8, 3.3), (-10.3, 4.1), (-10.3, 4.24), (-14.8, 3.44)], -2.8, 2.8, .02, m="paint2"); f = F((-14.42, 0, .1), -Y, Z); [f.rect(-2.3 + 1.55 * j, -.8 + 1.55 * j, .05, 3.1, .07, ("paint", "burnt", "paint")[j], .06, .02, 0, True) for j in range(3)]; [prism([(s * .95, .1), (s * 1.5, .1), (s * 1.3, 1.9), (s * 1.0, 1.9)], -12.9, -12.1, "gun", .03) for s in (-1, 1)]
    hulk(-13.4, -11.6, 1.6, 2.3, .1, 1.5, .1); beam((-11.2, -1.9, .1), (-11.2, -1.9, 1.05), .3, .4, "dark", .04); box((-11.15, -1.9, 1.15), (.45, .6, .1), .02, (0, .3, 0), m="paint2"); [cyl((-11.15, -2.05 + .15 * j, 1.2), (-11.3, -2.05 + .15 * j, 1.55), .018, 6, m="steel") for j in range(3)]; C(-14.8, -10.3, -2.8, 2.8, 3.3, 4.2); C(-14.5, -14.3, -2.4, 2.4, 0, 3.3); C(-13.4, -11.6, -1.5, 2.3, 0, 1.9); C(-14.6, -10.6, -2.6, 2.6, -.4, .1); C(-11.4, -11, -2.2, -1.6, 0, 1.2)
    [cyl((-12.7, y, 2.65), (-1.95, y, HZ + .82), .022, 5, m="steel") for y in (-.3, .3)]; P(); pt("Use", (-10.4, -1.9, .1)); pt("Fx", (-12.5, 0, 2.2))
    def sheave(R): loft([(-.1, ngon(R, 28)), (-.03, ngon(R - .09, 28)), (.03, ngon(R - .09, 28)), (.1, ngon(R, 28)), (.1, ngon(R - .16, 28)), (-.1, ngon(R - .16, 28)), (-.1, ngon(R, 28))], "steel", (0, 0), rx(90)); n0 = len(sk.OBJ); beam((.1, 0, 0), (R - .12, 0, 0), .07, .16, "paint"); rep(n0, [ry(60 * j) for j in range(1, 6)]); cyl((0, -.18, 0), (0, .18, 0), .17, 14, .02, m="gun")
    for n_, y in (("SheaveL", -.3), ("SheaveR", .3)): sheave(1.2); cyl((0, min(0, -.65 * (y < 0)), 0), (0, max(0, .65 * (y > 0)), 0), .08, 10, m="steel"); xf(0, mv(-1.12, y, HZ)); P(n_, (-1.12, y, HZ))
    cyl((0, -.8, 0), (0, .8, 0), .85, 24, m="fabric"); [cyl((0, s * .82, 0), (0, s * .92, 0), 1.25, 28, .02, m="paint") for s in (-1, 1)]; [ring((0, -.72 + .16 * j, 0), Y, .87, .045, 24, "steel") for j in range(10)]; [box((.7 * cs(a), s * .93, .7 * sn(a)), (.3, .03, .3), .02, m="orange") for a in (0, 120, 240) for s in (-1, 1)]; xf(0, mv(-12.5, 0, 1.8)); P("Drum", (-12.5, 0, 1.8))
    [cyl((0, y, 3.0), (0, y, HZ), .022, 5, m="steel") for y in (-.3, .3)]; P("Rope", (0, 0, HZ))
    slab(-1.45, 1.45, -1.35, 1.35, -.02, .1, "gun", .02); t = top(.1); [t.strip((-1.2 + .3 * j, -1.2), (-1.2 + .3 * j, 1.2), .06, .012, "tread", .004) for j in range(9)]; [beam((x, y, .1), (x, y, 2.6), .12, .12, "paint", .02) for x in (-1.38, 1.38) for y in (-1.28, 1.28)]; slab(-1.5, 1.5, -1.4, 1.4, 2.55, 2.7, "paint2", .03)
    for s in (-1, 1): f = F((0, s * 1.3, .1), X * -s, Z); f.rect(-1.3, 1.3, .02, 1.05, .05, "paint2", .05, .02, -.02, True); [cyl((-1.3, s * 1.29, z), (1.3, s * 1.29, z), .02, 6, m="steel") for z in (1.5, 2.0)]; f.hazard(-1.2, 1.2, .1, .3, 9, .03)
    beam((0, -.8, 2.85), (0, .8, 2.85), .3, .3, "gun", .04); [cyl((0, y, 2.9), (0, y, 3.15), .08, 10, m="steel") for y in (-.3, .3)]; box((-1.2, 1.1, 1.4), (.12, .24, .4), .02, m="orange"); C(-1.45, 1.45, -1.35, 1.35, -.02, .1); C(-1.45, 1.45, -1.35, 1.35, 2.55, 2.7); [C(-1.45, 1.45, *sorted((s * 1.24, s * 1.35)), .1, 1.2) for s in (-1, 1)]; P("Cage", (0, 0, 0)); pt("Ride", (0, 0, .1))
    W = 20; key = lambda v: [(t_, v(k_)) for t_, k_ in ((0, 0), (1.5, 0), (2.3, .03), (7.6, .97), (8.6, 1), (11.0, 1), (11.8, .97), (17.1, .03), (18.1, 0), (W, 0))]; S0 = HZ - 3.0
    mo("Work", "Cage", W, pos=key(lambda k: (0, 0, -HT * k))); mo("Work", "Rope", W, scale=key(lambda k: (1, 1, (S0 + HT * k) / S0))); mo("Work", "Drum", W, rot=key(lambda k: (0, -round(math.degrees(HT / .87) * k, 3), 0))); [mo("Work", n_, W, rot=key(lambda k: (0, -round(math.degrees(HT / 1.12) * k, 3), 0))) for n_ in ("SheaveL", "SheaveR")]; ev("Work", (.5, "beep"), (1.5, "thud"), (8.6, "thud"), (10.5, "beep"), (18.1, "thud"))
@item("mine_entrance")
def Mine_Shaft():
    """수직 갱 6m(윗면 z = 0). 구멍 3.6m, 강철 틀과 안내 선로."""
    n0 = len(sk.OBJ); box((0, 0, -3), (3.9, 3.9, 7.4), 0, m="rock"); fd = lambda c: max(.1, min(1, min(-c.z, c.z + 6) / 1.0)); remesh(n0, .34, .45, .6, 13, fd, "rock", True, [(Vector((0, 0, 0)), Z), (Vector((0, 0, -6)), -Z)])
    n0 = len(sk.OBJ); [beam((-1.8, s * 1.72, -.15), (1.8, s * 1.72, -.15), .2, .24, "dark", .02) for s in (-1, 1)]; [beam((s * 1.72, -1.8, -.15), (s * 1.72, 1.8, -.15), .2, .24, "dark", .02) for s in (-1, 1)]; rep(n0, [mv(0, 0, -2), mv(0, 0, -4)]); [beam((x, y, 0), (x, y, -6), .1, .1, "steel") for x in (-1.6, 1.6) for y in (-1.13, 1.13)]; [box((x, y, -1), (.14, .2, 1.7), .01, m="wood") for x, y in ((-1.75, .4), (-1.75, -.5), (1.75, .1))]; ladder(1.2, -1.62, -6, 0, .2, (1, 0)); cyl((-1.4, 1.62, -6), (-1.4, 1.62, 0), .12, 10, m="paint2"); [C(*x, -2.2, 2.2, -6, 0) for x in ((-2.2, -1.85), (1.85, 2.2))]; [C(-1.85, 1.85, *y, -6, 0) for y in ((-2.2, -1.85), (1.85, 2.2))]; P()
@item("mine_entrance")
def Mine_Station():
    """갱 밑 정거장(바닥 z = 0, 천장 구멍 z = 6). 승강 칸이 서는 곳이 원점이고 -X로 갱도(x = -6)가 트였다."""
    n0 = len(sk.OBJ); box((0, 0, 4), (3.9, 3.9, 6), 0, m="rock"); wide = lambda k: lambda t: 1 + k * min(1, max(0, (t - .3) * 3)); bore([(x, 0) for x in np.linspace(-6.8, 3.2, 11)], wide(.3), wide(.25)); rockin(n0, [((-6, 0, 0), -X), ((0, 0, 6), Z)], 15); use("mn_set", mv(-6, 0, 0), mv(-4, 0, 0)); use("mn_lag", mv(-6, 0, 0), mv(-6, 0, 0) @ SY); slab(-2.6, -1.5, -1.9, 1.9, -.05, .1, "concrete", .02); [beam((-1.7, s * 1.75, 0), (-1.7, s * 1.75, 5.0), .24, .24, "dark", .02) for s in (-1, 1)]; beam((-1.7, -1.9, 5.0), (-1.7, 1.9, 5.0), .24, .3, "gun", .02); F((-1.83, 0, 4.85), -Y, Z).hazard(-1.6, 1.6, .02, .26, 11, 0); [beam((1.6, y, 0), (1.6, y, 6), .1, .1, "steel") for y in (-1.13, 1.13)]
    k = mark(); beam((0, 0, 0), (0, 0, 1.1), .14, .14, "dark"); box((0, 0, 1.3), (.2, .4, .55), .04, m="orange"); [cyl((-.1, 0, 1.2 + .2 * j), (-.14, 0, 1.2 + .2 * j), .05, 10, m="steel") for j in range(2)]; shift(k, mv(-2.2, 1.6, .1)); rubblepile(random.Random(4), 26, lambda r: (r.uniform(-5.5, 2.6), r.choice((-1, 1)) * r.uniform(2.2, 2.9), .02), .06, .35); C(-6, 3.4, -3.4, 3.4, -.4, 0); [C(-6, 3.4, *sorted((s * 2.6, s * 3.2)), 0, 5) for s in (-1, 1)]; C(2.7, 3.3, -3, 3, 0, 5); P(); pt("Use", (-2.7, 1.6, 0))
@item("mine_entrance")
def Mine_Rail_3m(): use("mn_rail", *[mv(k, 0, 0) for k in range(3)]); P()
@item("mine_entrance")
def Mine_Rail_Curve():
    """90도 굽은 선로(반지름 4.5). 원점에서 +X로 들어가 (4.5, 4.5)에서 +Y로 나간다. 갈림의 가지에 맞는다."""
    R_ = 4.5; c = Vector((0, R_, 0))
    for s in (-1, 1): sweep([((R_ - s * .45) * sn(a), R_ - (R_ - s * .45) * cs(a)) for a in np.linspace(0, 90, 13)], RAILSEC, "steel", True, True)
    n0 = len(sk.OBJ); box((0, 0, .05), (.2, 1.5, .12), .015, m="wood"); [box((0, s * .45, .118), (.16, .22, .02), .003, m="dark") for s in (-1, 1)]; turn = lambda a: mv(*c) @ rz(a) @ mv(*-c); xf(n0, turn(4)); rep(n0, [turn(6.8 * k) for k in range(1, 13)]); P()
@item("mine_entrance")
def Mine_Rail_Stop():
    """선로 끝 멈춤틀."""
    use("mn_rail", mv(-1, 0, 0)); [(beam((-.05, s * .45, .1), (-.05, s * .45, 1.0), .16, .2, "dark", .02), beam((-.9, s * .45, .24), (-.1, s * .45, .8), .1, .14, "gun")) for s in (-1, 1)]; box((-.12, 0, .85), (.24, 1.5, .34), .04, m="orange"); F((-.24, 0, .68), -Y, Z).hazard(-.7, .7, .04, .3, 7, 0); C(-.3, .1, -.75, .75, 0, 1.05); P()
@item("mine_entrance")
def Mine_Cart():
    """광차. Open = 통이 옆으로 기울어 쏟는다, Work = 굴러가는 동안의 바퀴와 흔들림."""
    [beam((-.85, s * .3, .5), (.85, s * .3, .5), .12, .16, "dark", .02) for s in (-1, 1)]; [beam((x, -.45, .5), (x, .45, .5), .14, .14, "gun", .02) for x in (-.78, 0, .78)]; [prism([(-.34, .55), (.34, .55), (.12, .86), (-.12, .86)], x - .05, x + .05, "gun", .012) for x in (-.8, .8)]; [(box((s * 1.0, 0, .5), (.26, .34, .2), .04, m="dark"), ring((s * 1.16, 0, .5), Y, .08, .02, 10, "steel")) for s in (-1, 1)]; [box((x, s * .45, .4), (.24, .1, .22), .02, m="gun") for x in (-.5, .5) for s in (-1, 1)]; C(-.95, .95, -.45, .45, .2, .7); P()
    w, L = .62, .95; Pt = [(-w, 1.5), (-w, 1.05), (-.3, .74), (.3, .74), (w, 1.05), (w, 1.5)]; Pi = [(-w + .05, 1.5), (-w + .05, 1.07), (-.28, .79), (.28, .79), (w - .05, 1.07), (w - .05, 1.5)]; shell(Pt, Pi, -L, L, "paint"); [prism(Pt, *sorted((s * (L - .05), s * L)), "paint", .008) for s in (-1, 1)]
    [beam((-L - .03, s * w, 1.5), (L + .03, s * w, 1.5), .1, .09, "dark", .015) for s in (-1, 1)]; [beam((s * L, -w, 1.5), (s * L, w, 1.5), .1, .09, "dark", .015) for s in (-1, 1)]; [F((x, s * w, 1.05), X * -s, Z).rect(-.05, .05, .02, .42, .05, "gun", 0, .012) for x in (-.6, 0, .6) for s in (-1, 1)]; [F((s * L, 0, .74), Y * s, Z).rect(-.22, .22, .2, .6, .02, "hazard", .04, .008) for s in (-1, 1)]
    r = random.Random(6); [rk((r.uniform(-.7, .7), r.uniform(-.38, .38), r.uniform(1.05, 1.32)), r.uniform(.12, .24), r.randrange(3), r.uniform(0, 360)) for _ in range(26)]; soft((0, 0, 1.05), (1.7, 1.05, .45), "rubble", 6); C(-L, L, -w, w, .8, 1.5); P("Tub", (0, 0, .86))
    for n_, x in (("AxleF", .5), ("AxleB", -.5)):
        cyl((x, -.5, .4), (x, .5, .4), .035, 8, m="steel")
        for s in (-1, 1): cyl((x, s * .415, .4), (x, s * .49, .4), .16, 18, .01, m="steel"); cyl((x, s * .39, .4), (x, s * .42, .4), .2, 18, .008, m="gun"); [box((x + .09 * cs(a), s * .492, .4 + .09 * sn(a)), (.05, .01, .05), .004, m="rubber") for a in (45, 135, 225, 315)]
        P(n_, (x, 0, .4)); mo("Work", n_, 2, "linear", rot=[(0, (0, 0, 0)), (2, (0, 720, 0))])
    mo("Open", "Tub", 2.6, rot=[(0, (0, 0, 0)), (.3, (0, 0, 0)), (.45, (3, 0, 0)), (.55, (2, 0, 0)), (1.6, (62, 0, 0)), (1.8, (56, 0, 0)), (2.0, (59, 0, 0)), (2.6, (58, 0, 0))]); ev("Open", (.3, "thud"), (1.6, "thud")); mo("Work", "Tub", 2, rot=[(0, (0, 0, 0)), (.4, (.8, .3, 0)), (.9, (-.6, -.2, 0)), (1.4, (.5, .2, 0)), (2, (0, 0, 0))]); pt("Use", (0, -1.2, 0)); pt("Fx", (0, -.9, .8))
def lay_mine():
    rail = [["Mine_Rail_3m", x, 0, 0] for x in range(-9, 33, 3)]; T_ = [["Mine_Straight", 8, 0, 0], ["Mine_Fork", 14, 0, 0], ["Mine_Straight", 18.5, 6, 0, 90], ["Mine_Collapse", 18.5, 12, 0, 90], ["Mine_Room", 23, 0, 0]]
    return dict(mine=[["Mine_Portal", 0, 0, 0], *T_, *rail, ["Mine_Rail_Curve", 14, 0, 0], ["Mine_Rail_Stop", 33, 0, 0], ["Mine_Cart", -4.5, 0, 0], ["Mine_Cart", 27.4, 0, 0], ["Mine_Headframe", -8, -17, 0, 200], ["Mine_Shaft", -8, -17, 0, 200], ["Mine_Station", -8, -17, -12, 200]], lift=[["Mine_Headframe", 0, 0, 0], ["Mine_Shaft", 0, 0, 0], ["Mine_Station", 0, 0, -12]], cart=[["Mine_Rail_3m", -3, 0, 0], ["Mine_Rail_3m", 0, 0, 0], ["Mine_Cart", 0, 0, 0]])
LAY["mine_entrance"] = lay_mine
VIEW["mine_entrance"] = lambda put, out, kit: (pics(put, out, kit, [("far", "mine", (-42, -34, 2.5), (-3, -6, 6), 28), ("portal", "mine", (-14, -5, 2), (2, .5, 3.4), 24), ("head", "lift", (17, -17, 5), (-3, 0, 8.5), 24), ("topdeck", "lift", (6, -7, 18), (0, 0, 16.8), 26, "Work", 4), ("winch", "lift", (-8, -7, 3), (-12.5, 0, 1.6), 28), ("cart", "cart", (2.6, -2.8, 1.8), (0, 0, .8), 32), ("dump", "cart", (2.6, -2.8, 1.8), (0, 0, .8), 32, "Open", 2.6), ("lod2", "mine", (-42, -34, 2.5), (-3, -6, 6), 28, None, 0, 2)], men=[(-6, -2.2, 0), (4.5, 3, 0), (-5, -5, 0)]),
    pics(put, out, kit, [("t1", "mine", (9, -.8, 1.7), (20, .2, 1.8), 18), ("fork", "mine", (14.6, -1.4, 1.7), (20, 3.4, 1.6), 17), ("room", "mine", (24.5, -.6, 1.8), (32, 1, 2.6), 16), ("coll", "mine", (18.4, 10.5, 1.7), (18.6, 18, 1.9), 18), ("station", "lift", (-5.4, -1.0, -10.3), (1, .3, -9.6), 16, "Work", 9)], men=[(17, -1.2, 0), (29, 1.0, 0), (19.6, 13.4, 0), (-3.2, 1.0, -12)], sun=0, lamps=[((x, y, z), 500, .8) for x, y, z in ((12, 0, 3.4), (18.5, 1, 3.7), (18.5, 11.5, 3.2), (28, -1, 5.2), (34, 0, 4.4), (-3.5, 0, -8.6), (0, 0, -7))]))

# ==================== 4. 대기 정화 시설의 폐허 ====================
# 둑처럼 길게 선 콘크리트 벽에 지름 7.6m 팬이 줄지어 박혔다. 칸 폭 10(X), 앞(공기를 빨아들이는 쪽) = -Y. 벽 y -3~0, 뒤 복도 y 0~6.6, 지붕 윗면 z = 12.6.
# 길: 계단탑 앞 어귀(땅) → 복도 → 중간 통로(z 6.3) → 지붕(z 12.6). 계단탑은 칸의 +X 옆(x = 5)에 붙인다.
FZ, FR, RZ, WZ = 6.4, 3.8, 12.6, 6.3
def holewall(x0, x1, z0, z1, c, R, y0, y1, m, n=32):
    """둥근 구멍이 난 벽(구멍 가운데 c = (x, z))."""
    bm = bmesh.new(); I, O = [], []
    for k in range(n):
        a = 2 * pi * (k + .5) / n; d = (math.cos(a), math.sin(a)); t = min([(e - c[i]) / d[i] for i, lim in ((0, (x0, x1)), (1, (z0, z1))) for e in lim if (e - c[i]) * d[i] > 1e-6]); I.append((c[0] + d[0] * R, c[1] + d[1] * R)); O.append((c[0] + d[0] * t, c[1] + d[1] * t))
    V = [[[bm.verts.new((x, y, z)) for x, z in L] for L in (I, O)] for y in (y0, y1)]
    for k in range(n):
        j = (k + 1) % n
        for (i, o), flip in ((V[0], 0), (V[1], 1)): bm.faces.new((i[k], i[j], o[j], o[k])[::-1 if flip else 1])
        bm.faces.new((V[0][0][j], V[0][0][k], V[1][0][k], V[1][0][j]))
        corner = [q for q in ((x0, z0), (x1, z0), (x1, z1), (x0, z1)) if abs(O[k][0] - O[j][0]) > 1e-4 and abs(O[k][1] - O[j][1]) > 1e-4 and abs(q[0] - (O[k][0] + O[j][0]) / 2) < abs(x1 - x0) * .3 and abs(q[1] - (O[k][1] + O[j][1]) / 2) < abs(z1 - z0) * .3]
        if corner: cv = [bm.verts.new((corner[0][0], y, corner[0][1])) for y in (y0, y1)]; bm.faces.new((V[0][1][k], V[0][1][j], cv[0])); bm.faces.new((V[1][1][j], V[1][1][k], cv[1])); bm.faces.new((V[0][1][k], cv[0], cv[1], V[1][1][k])); bm.faces.new((cv[0], V[0][1][j], V[1][1][j], cv[1]))
        else: bm.faces.new((V[0][1][k], V[0][1][j], V[1][1][j], V[1][1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return raw(bm, m)
YM = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))                      # 위(Z)로 쌓은 loft를 -Y로 눕힌다
@lib
def dm_bay():
    """팬 칸의 벽: 콘크리트, 강철 테, 띠판."""
    holewall(-5, 5, 0, 12, (0, FZ), FR + .3, -3, 0, "concrete"); M = mv(0, 0, FZ); lp = lambda P_, m: loft([(h, ngon(r, 32, pi / 32)) for r, h in P_], m, (0, 0), M @ YM)
    lp([(FR + .75, 3.0), (FR + .75, 3.35), (FR + .35, 3.55), (FR + .02, 3.3), (FR + .02, -.25), (FR + .5, -.25), (FR + .5, .02), (FR + .75, .02)][:7] + [(FR + .75, 3.0)], "gun"); n0 = len(sk.OBJ); f = F((0, -3.0, FZ), X, Z); f.pan([(-.36, FR + .42), (.36, FR + .42), (.46, FR + 1.15), (-.46, FR + 1.15)], .42, "paint", .06); f.bolts([(-.2, FR + .95), (.2, FR + .95)], .42, .05); T_ = lambda a: M @ ry(a) @ M.inverted(); rep(n0, [T_(30 * k) for k in range(1, 12)])
    f = F((0, -3, 0), X, Z); [f.rect(*sorted((s * 3.2, s * 4.9)), .3, 1.6, .16, "concrete", .1, .06) for s in (-1, 1)]; f.rect(-3.0, 3.0, .3, 1.35, .2, "gun", .15, .05); [f.rect(-2.8 + 1.45 * k, -1.5 + 1.45 * k, .42, 1.22, .06, "paint2" if k % 2 else "paint", .08, .03, .2) for k in range(4)]; f.rect(-5, 5, 11.4, 12.0, .3, "concrete", 0, .08); f.rect(-4.8, 4.8, 11.52, 11.85, .04, "orange", 0, .01, .3); [f.strip((s * 4.75, 1.9), (s * 4.75, 11.2), .1, .1, "steel", .02) for s in (-1, 1)]; f.hazard(-2.6, 2.6, 1.42, 1.62, 18, .02)
    g = F((0, 0, 0), -X, Z); [g.rect(*sorted((s * 4.0, s * 4.9)), .1, 11.5, .25, "concrete", 0, .05) for s in (-1, 1)]; [cyl((s * 4.45, .45, 0), (s * 4.45, .45, 12), .16, 10, m="paint2") for s in (-1, 1)]
@lib
def dm_guard():
    """팬 뒤의 축 받침과 살창."""
    M = mv(0, -.4, FZ); n0 = len(sk.OBJ); beam((.7, 0, 0), (FR + .1, 0, 0), .3, .36, "dark", .03); rep(n0, [ry(60 * k) for k in range(1, 6)]); cyl((0, -.5, 0), (0, .9, 0), .85, 18, .06, m="gun"); cyl((0, .9, 0), (0, 1.15, 0), .6, 16, .05, m="paint"); box((0, .3, 1.0), (.7, .7, .5), .05, m="paint2"); xf(0, M)
    for r in (1.5, 2.3, 3.1): wire([Vector((r * cs(a), .15, FZ + r * sn(a))) for a in range(0, 360, 12)], .035, "steel", 5, True)
@lib
def fan_blade():
    """넓은 날 하나(+Z 쪽, 축 Y)."""
    bm = bmesh.new(); S_ = [(.7, .55, 48, .10), (1.6, .95, 38, .08), (2.6, 1.2, 28, .06), (FR - .12, 1.15, 20, .04)]; R_ = []
    for z, w, tw, t in S_: u = Vector((cs(tw), sn(tw), 0)); n = Vector((-sn(tw), cs(tw), 0)); R_.append([bm.verts.new(Vector((0, 0, z)) + u * a * w + n * (b * t + .10 * (1 - a * a) * w)) for a, b in ((-1, 0), (-.4, -.6), (.5, -.8), (1, 0), (.5, .8), (-.4, .6))])
    for a, b in zip(R_, R_[1:]):
        for i in range(6): bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
    bm.faces.new(R_[0][::-1]); bm.faces.new(R_[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "shell"); cyl((0, 0, .5), (0, 0, .95), .24, 10, .02, m="dark")
@lib
def fan_hub(): loft([(-.45, ngon(.95, 20)), (.35, ngon(.95, 20)), (.8, ngon(.7, 20)), (1.05, ngon(.25, 20))], "gun", M=YM); n0 = len(sk.OBJ); cyl((.62, -.36, 0), (.62, -.46, 0), .07, 6, m="steel"); rep(n0, [ry(45 * k) for k in range(1, 8)]); loft([(.36, ngon(.88, 20)), (.42, ngon(.88, 20))], "orange", (0, 0), YM)
FY = -1.9
def bay_():
    use("dm_bay"); use("dm_guard"); C(-5, 5, -3.2, 0, 0, FZ - FR - .1); C(-5, 5, -3, 0, FZ + FR, 12); [C(*sorted((s * FR, s * 5)), -3, 0, 2, 11) for s in (-1, 1)]; [Cb((s * 2.0, -1.5, FZ + e * 3.95), (s * 4.1, -1.5, FZ + e * 1.8), 3.0, .7) for s in (-1, 1) for e in (-1, 1)]; C(-3.9, 3.9, -.6, -.1, FZ - 3.8, FZ + 3.8)
@item("dam_filter")
def Dam_FanBay():
    """팬이 도는 칸. Start → Work(3초에 한 바퀴) → Stop. Idle = 바람에 천천히 돈다."""
    bay_(); P(); use("fan_hub", mv(0, FY, FZ)); use("fan_blade", *[mv(0, FY, FZ) @ ry(360 / 7 * k) for k in range(7)]); Cx([(FY - .4, FZ - .9), (FY + .4, FZ - .9), (FY + .4, FZ + .9), (FY - .4, FZ + .9)], -.9, .9); P("Fan", (0, FY, FZ))
    mo("Idle", "Fan", 24, "linear", rot=[(0, (0, 0, 0)), (24, (0, 360, 0))]); mo("Work", "Fan", 3, "linear", rot=[(0, (0, 0, 0)), (3, (0, 360, 0))]); q = lambda t: 360 * t * t / 48; mo("Start", "Fan", 8, "linear", rot=[(0, (0, 0, 0)), (.4, (0, -3, 0))] + [(t_, (0, round(q(t_), 2), 0)) for t_ in (1, 2, 3, 4, 5, 6, 7, 8)]); mo("Stop", "Fan", 10, "linear", rot=[(t_, (0, round(600 - 600 * (1 - t_ / 10) ** 2, 2) if t_ < 10 else 600, 0)) for t_ in range(11)]); ev("Start", (0, "beep"), (.4, "thud"), (1, "steam")); ev("Stop", (0, "beep"), (9.6, "thud")); pt("Fx", (0, -3.4, 2.4)); pt("Use", (-4.4, 2, 0))
@item("dam_filter")
def Dam_FanBay_Dead():
    """팬이 부서진 칸. 날 셋이 빠지고 하나가 꺾였다. 떨어진 날이 앞에 박혀 있다."""
    bay_(); M = mv(0, FY, FZ) @ ry(17); use("fan_hub", M); use("fan_blade", *[M @ ry(360 / 7 * k) for k in (0, 1, 3)]); use("fan_blade", M @ ry(360 / 7 * 5) @ mv(0, 0, .8) @ rx(38) @ mv(0, 0, -.8)); use("fan_blade", mv(2.6, -5.2, -1.5) @ rx(24) @ ry(-28)); use("fan_blade", mv(-3.6, -4.6, .25) @ rz(70) @ rx(86)); r = random.Random(2); [cable([(x, -2.4, FZ + 3.7), (x + r.uniform(-.2, .2), -2.6, FZ + 2.2), (x + r.uniform(-.4, .4), -2.5, FZ + r.uniform(-1, 1))], .04) for x in (-1.2, .3, 1.5)]; Cb((2.6, -5.2, -.5), (1.3, -6.0, 2.0), 1.6, .3); P(); pt("Fx", (0, -2.2, FZ))
@item("dam_filter")
def Dam_Buttress():
    """칸 사이의 버팀벽(두께 1.4). x = 0을 칸 이음매에 놓는다. 둑 같은 옆모습을 만든다."""
    pr = [(-7.2, -.3), (-3.0, -.3), (-3.0, 13.4), (-3.9, 13.4), (-4.3, 12.6), (-4.3, 9.5), (-7.2, 2.4)]; prism(pr, -.7, .7, "concrete", .07); Cx(pr, -.7, .7)
    for s in (-1, 1): f = F((s * .7, 0, 0), Y * s, Z); f.pan([(s * a, b) for a, b in inset(ccw([(-6.7, .3), (-3.5, .3), (-3.5, 8.8), (-4.4, 8.8), (-6.7, 2.7)]), .1)], .07, "concrete", .05)
    f = F((0, -4.3, 0), X, Z); f.rect(-.5, .5, 9.8, 12.4, .12, "paint", .12, .05); f.rect(-.3, .3, 10.2, 11.0, .06, "dark", .05, .02, .12); f.rect(-.3, .3, 11.3, 12.0, .06, "orange", .05, .02, .12); d = Vector((0, 2.9, 7.1)); g = F((0, -7.2, 2.4), X, d); [g.rect(-.16, .16, .4 + 1.6 * k, .7 + 1.6 * k, .14, "steel", .03, .02) for k in range(5)]; prism([(-4.0, 13.4), (-3.0, 13.4), (-3.0, 13.7), (-4.0, 13.7)], -.85, .85, "gun", .05); [cyl((-.4 + .4 * k, -3.2, 13.7), (-.4 + .4 * k, -3.2, 14.6 - .5 * (k == 1)), .03, 5, m="burnt") for k in range(3)]; P()
@item("dam_filter")
def Dam_End():
    """무너진 벽 끝. 칸의 -X 옆(x = -5)에 놓으면 -X로 갈수록 낮아진다."""
    r = random.Random(5); top_ = jag((-7.5, 1.0), (0, 11.4), 9, .9, r, (0, 1)); pr = [(-8.4, -.3), (0, -.3), (0, 12), *top_[::-1]]; poly(pr, -2.9, -.1, .05, m="concrete"); Cy([(-8.4, -.3), (0, -.3), (0, 11), (-7.5, 1.0)], -2.9, -.1); [rebar((x, r.uniform(-2.5, -.5), 1.2 + (x + 7.5) * 1.42), (-1, 0, .8), 3, r, 1.2, .5) for x in (-7, -6, -5, -3.6, -2.2, -.8)]; F((0, -2.9, 0), X, Z).rect(-2.6, -.2, .3, 1.6, .16, "concrete", .1, .06)
    for _ in range(30): a = r.uniform(-11, -1.5); use(f"cr{r.randrange(2)}", mv(a, r.uniform(-6, 2.5), r.uniform(-.1, .3)) @ rz(r.uniform(0, 360)) @ rx(r.uniform(-40, 40)) @ Matrix.Scale(r.uniform(.25, 1.0), 4))
    P()
@lib
def cr0(): poly([(-.9, -.35), (.6, -.4), (1.0, .1), (.5, .38), (-.7, .3)], -.7, .55, .04, m="concrete"); [wire([(.7, y, 0), (1.3, y + .05, .1), (1.6, y, .35)], .018, "burnt", 4) for y in (-.4, -.05, .3)]
@lib
def cr1(): poly([(-.6, -.5), (.5, -.45), (.7, .2), (.1, .55), (-.55, .3)], -.5, .6, .05, m="concrete")
@lib
def dm_slab():
    """지붕·바닥판 5 x 6.6 (윗면 z = 0, y 0~6.6)."""
    slab(0, 5, 0, 6.6, -.45, -.02, "concrete", .03); t = top(-.02); [t.rect(.08 + 1.23 * i, 1.23 + 1.23 * i, .08 + 1.62 * j, 1.62 + 1.62 * j, .02, "concrete", 0, .01) for i in range(4) for j in range(4)]; [slab(x - .22, x + .22, 0, 6.6, -.95, -.45, "concrete", .03) for x in (.22, 4.78)]
@item("dam_filter")
def Dam_Gallery():
    """팬 뒤의 복도 한 칸: 바닥, 뒷벽, 기둥, 관. 가운데 문이 트였다."""
    use("dm_slab", I4, mv(-5, 0, 0)); C(-5, 5, 0, 6.6, -.45, 0); r = random.Random(8)
    for a, b, z0, z1 in ((-5, -1.1, 0, 12), (1.1, 5, 0, 5.2), (-1.1, 1.1, 2.9, 5.2)): slab(a, b, 6.2, 6.6, z0, z1, "concrete", .03); C(a, b, 6.2, 6.6, z0, z1)
    poly([(-1.1, 5.2), (5, 5.2), (5, 7.4), (4.2, 7.0), (3.4, 7.9), (2.4, 7.2), (1.6, 8.8), (.8, 9.6), (.3, 11.2), (-.4, 11.0), (-1.1, 12)], 6.2, 6.6, .03, m="concrete"); C(-1.1, 5, 6.2, 6.6, 5.2, 7.2); rebar((2.4, 6.4, 7.5), (.2, 0, 1), 7, r, 1.2, 1.6)
    f = F((0, 6.2, 0), X, Z); [f.rect(*q, .14, "gun", .05, .04) for q in ((-1.35, -1.1, 0, 3.1), (1.1, 1.35, 0, 3.1), (-1.35, 1.35, 2.9, 3.15))]; f.hazard(-1.0, 1.0, 2.96, 3.1, 8, .14); [f.rect(-4.7 + 1.75 * k, -3.1 + 1.75 * k, .3, 1.5, .08, "paint2", .1, .03) for k in range(2)]; f.louv(-4.4, -2.0, 7.6, 9.4, 9, 0, .1)
    f = F((0, 6.6, 0), -X, Z); [f.rect(a, b, .3, 5.0, .12, "concrete", .12, .05) for a, b in ((-4.8, -1.5), (1.5, 4.8))]; f.rect(1.8, 4.5, 6.6, 9.6, .14, "paint", .2, .05)
    n0 = len(sk.OBJ); cyl((-5, 5.7, 3.9), (5, 5.7, 3.9), .42, 16, m="paint"); [cyl((x - .09, 5.7, 3.9), (x + .09, 5.7, 3.9), .52, 16, .02, m="dark") for x in (-4.9, -1.7, 1.7, 4.9)]; [cyl((-5, 5.9, 4.75 + .3 * k), (5, 5.9, 4.75 + .3 * k), .09, 8, m=("copper", "steel")[k]) for k in range(2)]; [beam((x, 5.2, 3.35), (x, 6.2, 3.35), .14, .16, "gun") for x in (-3.4, 0, 3.4)]
    hulk(2.6, 4.4, 4.2, 5.2, 0, 1.9, .14); F((3.5, 4.2, 0), X, Z).louv(-.55, .55, 1.1, 1.55, 4, .06); C(2.6, 4.4, 4.2, 5.2, 0, 1.9); rk_ = [use(f"cr{k % 2}", mv(x, y, .1) @ rz(a) @ Matrix.Scale(s, 4)) for k, (x, y, a, s) in enumerate(((-3.8, 4.4, 20, .6), (-3.0, 3.4, 130, .4), (1.6, 3.0, 220, .35), (-4.2, 5.2, 300, .8)))]; P()
@item("dam_filter")
def Dam_Walk():
    """복도 안 중간 통로(윗면 z = 6.3, y 1.0~3.0). 천장에 매단다. 계단탑 중간 참과 이어진다."""
    k = mark(); [slab(-5, 5, y, y + .14, WZ - .3, WZ, "dark", .01) for y in (1.0, 2.86)]; [slab(-5 + 2 * j - (.0 if j else 0), -4.86 + 2 * j, 1.0, 3.0, WZ - .26, WZ - .06, "gun", .01) for j in range(6) if j < 5]; [grate(-4.96 + 2 * j, -3.04 + 2 * j, 1.14, 2.86, WZ - .005, .035, .11) for j in range(5)]; railing([(-5, 1.07), (5, 1.07)], WZ); railing([(-5, 2.93), (5, 2.93)], WZ); [cyl((x, y, WZ), (x, y, 11.7), .035, 6, m="steel") for x in (-4, 0, 4) for y in (1.07, 2.93)]; f = F((0, 1.0, WZ - .3), X, Z); f.hazard(-4.9, 4.9, .04, .2, 30, 0); C(-5, 5, 1, 3, WZ - .3, WZ); [Cb((-5, y, WZ + .55), (5, y, WZ + .55), .06, 1.1) for y in (1.07, 2.93)]; P()
@item("dam_filter")
def Dam_Roof():
    """지붕 한 칸(윗면 z = 12.6). 앞 난간과 배기 갓 둘."""
    use("dm_slab", mv(0, 0, RZ), mv(-5, 0, RZ)); slab(-5, 5, -3.0, 0, 12.0, RZ, "concrete", .04); C(-5, 5, -3, 6.6, RZ - .5, RZ); prism([(-3.0, RZ), (-2.6, RZ), (-2.6, RZ + .9), (-3.0, RZ + .75)], -5, 5, "concrete", .03); C(-5, 5, -3, -2.6, RZ, RZ + .85); f = F((0, -3.0, RZ), X, Z); [f.rect(-4.8 + 2.4 * j, -2.6 + 2.4 * j, .08, .62, .06, "paint2" if j % 2 else "paint", .08, .025) for j in range(4)]
    for x, y in ((-2.6, 2.6), (2.4, 3.2)): k = mark(); loft([(0, octa(1.0, .3)), (.8, octa(1.0, .3)), (1.0, octa(.85, .25))], "gun"); [F((0, 0, 0), X, Y).rect(-.7, .7, -.7 + .28 * j, -.5 + .28 * j, .05, "dark", 0, .01, 1.0) for j in range(6)]; n0 = len(sk.OBJ); F((0, -1.0, .1), X, Z).louv(-.55, .55, .1, .55, 4, 0, .04); rep(n0, [rz(90), rz(180), rz(270)]); C(-1, 1, -1, 1, 0, 1.05); shift(k, mv(x, y, RZ))
    railing([(-5, 6.45), (5, 6.45)], RZ); Cb((-5, 6.45, RZ + .55), (5, 6.45, RZ + .55), .06, 1.1); P(); pt("View", (0, -2, RZ))
@item("dam_filter")
def Dam_Roof_Broken():
    """무너진 지붕 칸. 반쪽이 복도로 내려앉아 비탈길이 된다."""
    r = random.Random(4); use("dm_slab", mv(0, 0, RZ)); slab(0, 5, -3.0, 0, 12.0, RZ, "concrete", .04); C(0, 5, -3, 6.6, RZ - .5, RZ); prism([(-3.0, RZ), (-2.6, RZ), (-2.6, RZ + .9), (-3.0, RZ + .75)], .4, 5, "concrete", .03); [rebar((-.05, y, RZ - .3), (-1, 0, -.4), 3, r, 1.0, .3) for y in (.6, 2.2, 3.8, 5.6)]
    k = mark(); poly([(0, 0), (13.2, 0), (13.0, -.42), (0, -.42)], .6, 5.2, .04, m="concrete"); t = top(0); [t.rect(.2 + 1.6 * i, 1.7 + 1.6 * i, .8 + 2.15 * j, 2.8 + 2.15 * j, .02, "concrete", 0, .01) for i in range(8) for j in range(2)]; C(0, 13.2, .6, 5.2, -.42, 0); rebar((13.1, 3, -.2), (1, 0, .2), 7, r, .9, 1.4); shift(k, mv(8.0, 0, -.05) @ rz(180) @ mv(0, -5.8, 0) @ ry(-28.4)); [use(f"cr{j % 2}", mv(r.uniform(-4.8, 4.5), r.uniform(.6, 5.8), .1) @ rz(r.uniform(0, 360)) @ rx(r.uniform(-30, 30)) @ Matrix.Scale(r.uniform(.25, .8), 4)) for j in range(16)]; P()
@lib
def dm_flight():
    """계단 한 줄(+Y로 4.8m 가며 3.15m 오른다). 폭 1.7."""
    n = 18; P_ = [(0, 0)]
    for k in range(n): P_ += [(4.8 * k / n, 3.15 * (k + 1) / n), (4.8 * (k + 1) / n, 3.15 * (k + 1) / n)]
    P_ += [(4.8, 2.8), (.4, 0)]; prism(P_, 0, 1.7, "concrete", 0); [box((.85, 4.8 * k / n + .04, 3.15 * (k + 1) / n), (1.7, .07, .035), .005, m="steel") for k in range(n)]
@item("dam_filter")
def Dam_Stairs():
    """계단탑(폭 4.4, x 0~4.4). 앞 어귀에서 들어가 z 6.3, 12.6에서 -X쪽(복도 통로, 지붕)으로 나간다. 바깥벽은 반쯤 헐렸다."""
    slab(0, 4.4, -3, 6.6, -.45, 0, "concrete", .02); C(0, 4.4, -3, 6.6, -.45, 0); r = random.Random(7)
    for j in range(2):
        z = WZ * j; use("dm_flight", mv(2.4, 0, z), mv(2.2, 4.8, z + 3.15) @ rz(180)); Cx([(0, z), (4.8, z + 3.15), (4.8, z + 2.75), (.6, z)], 2.4, 4.1); Cx([(4.8, z + 3.15), (0, z + 6.3), (0, z + 5.9), (4.2, z + 3.15)], .5, 2.2); slab(.3, 4.1, 4.8, 6.6, z + 2.85, z + 3.15, "concrete", .02); C(.3, 4.1, 4.8, 6.6, z + 2.85, z + 3.15); slab(0, 4.1, -1.7, 0, z + 6.0, z + 6.3, "concrete", .02); C(0, 4.1, -1.7, 0, z + 6.0, z + 6.3)
        slab(0, .5, 0, 3.0, z + 6.0, z + 6.3, "concrete", .02); C(0, .5, 0, 3.0, z + 6.0, z + 6.3); [beam((2.3, y0, z0 + .95), (2.3, y1, z1 + .95), .06, .08, "steel") for y0, z0, y1, z1 in ((0, z, 4.8, z + 3.15), (4.8, z + 3.15, 0, z + 6.3))]; [cyl((2.3, 4.8 * q, z + 3.15 * q), (2.3, 4.8 * q, z + 3.15 * q + .95), .025, 6, m="steel") for q in (.1, .35, .6, .85)]; [cyl((2.3, 4.8 * (1 - q), z + 3.15 + 3.15 * q), (2.3, 4.8 * (1 - q), z + 4.1 + 3.15 * q), .025, 6, m="steel") for q in (.1, .35, .6, .85)]; railing([(2.4, -.05), (4.05, -.05)], z + 6.3)
    for x, y, h in ((.2, -2.8, 13.6), (4.2, -2.8, 15.2), (4.2, 6.4, 13.0), (.2, 6.4, 13.4)): beam((x, y, 0), (x, y, h), .42, .42, "concrete", .04); C(x - .21, x + .21, y - .21, y + .21, 0, h); rebar((x, y, h), (0, 0, 1), 4, r, .8, .12)
    poly_ = [(-3, 0), (6.6, 0), (6.6, 12.8), (4.4, 12.3), (3.6, 10.6), (2.2, 9.8), (1.6, 8.0), (.4, 7.8), (-.8, 5.4), (-1.6, 5.8), (-3, 3.4)]; prism(poly_, 4.1, 4.4, "concrete", .02); Cx([(-3, 0), (6.6, 0), (6.6, 12.5), (4, 10.8), (-3, 3.4)], 4.1, 4.4); f = F((4.4, 0, 0), Y, Z); [f.rect(a, b, .3, 3.0, .1, "concrete", .1, .04) for a, b in ((-2.7, .1), (.3, 3.1), (3.3, 6.3))]; f.rect(3.4, 6.2, 5.0, 8.4, .14, "paint", .2, .05); f.rect(1.6, 3.2, 4.0, 5.6, .1, "paint2", .15, .04)
    slab(0, 4.4, 6.3, 6.6, 0, 11.2, "concrete", .02); C(0, 4.4, 6.3, 6.6, 0, 11.2); slab(0, 4.4, -3.0, -2.7, 7.4, 9.8, "concrete", .02); C(0, 4.4, -3, -2.7, 7.4, 9.8); beam((0, -2.85, 3.2), (4.4, -2.85, 3.2), .3, .5, "gun", .04); F((2.2, -3.0, 2.95), X, Z).hazard(-1.9, 1.9, .08, .4, 12, 0); rebar((4.25, 1, 8.4), (0, -.4, 1), 8, r, .9, .8); P(); pt("In", (1.1, -3.6, 0)); pt("Out", (0, -.8, RZ))
@lib
def pp_big():
    """큰 관 4m(X 방향, 반지름 1.1)."""
    loft([(0, ngon(1.1, 24)), (4, ngon(1.1, 24)), (4, ngon(1.02, 24)), (0, ngon(1.02, 24)), (0, ngon(1.1, 24))], "paint2", (0, 0), XY); [loft([(x, ngon(1.1, 24)), (x, ngon(1.3, 24)), (x + .16, ngon(1.3, 24)), (x + .16, ngon(1.1, 24))], "gun", (0, 0), XY) for x in (0, 3.84)]; n0 = len(sk.OBJ); [hexhead((x, 0, 1.2), X * s, .05) for x, s in ((.16, 1), (3.84, -1))]; rep(n0, [Matrix.Rotation(pi / 6 * k, 4, "X") for k in range(1, 12)]); [loft([(x, ngon(1.14, 24)), (x + .3, ngon(1.14, 24))], "paint", (0, 0), XY) for x in (1.2, 2.5)]; n0 = len(sk.OBJ); F((2.0, 0, 1.1), X, Y).rect(-.4, .4, -.25, .25, .08, "orange", .05, .02)
def saddle(x): prism([(-1.1, -1.4), (1.1, -1.4), (.95, -.55), (.55, -.95), (-.55, -.95), (-.95, -.55)], x - .3, x + .3, "concrete", .04)
@item("dam_filter")
def Dam_Pipe():
    """굵은 관 8m(가운데 높이 1.4). 위로 걸어 오를 수 있다."""
    k = mark(); use("pp_big", mv(-4, 0, 0), I4); [saddle(x) for x in (-2, 2)]; Cx(ngon(1.12, 10), -4, 4); shift(k, mv(0, 0, 1.4)); P()
@item("dam_filter")
def Dam_Pipe_Broken():
    """터진 관. 속으로 들어갈 수 있다(지름 2m)."""
    r = random.Random(3); k = mark(); use("pp_big", mv(-4, 0, 0)); saddle(-2)
    for i in range(6): a0, a1 = 60 * i, 60 * i + 56; L = r.uniform(.5, 2.6); bend_ = r.uniform(0, .5); f_ = bmesh.new(); R_ = [[f_.verts.new((x, q * cs(a), q * sn(a))) for a in np.linspace(a0 + 8 * t, a1 - 8 * t, 5)] for x, q, t in ((0, 1.1, 0), (L * .5, 1.1 + bend_ * .3, .4), (L, 1.1 + bend_, 1))]; [f_.faces.new((A_[j], A_[j + 1], B_[j + 1], B_[j])) for A_, B_ in zip(R_, R_[1:]) for j in range(4)]; bmesh.ops.solidify(f_, geom=list(f_.faces), thickness=.07); raw(f_, "burnt")
    [Cx([(1.15 * cs(a), 1.15 * sn(a)), (1.15 * cs(a + 45), 1.15 * sn(a + 45)), (1.0 * cs(a + 45), 1.0 * sn(a + 45)), (1.0 * cs(a), 1.0 * sn(a))], -4, 0) for a in range(0, 360, 45)]; shift(k, mv(0, 0, 1.4)); P()
@item("dam_filter")
def Dam_Pipe_Down():
    """관이 -X에서 들어와(가운데 높이 1.4) 땅속으로 꺾이는 끝."""
    k = mark(); path = [(-1.6, 0)] + [(1.3 * sn(a), -1.3 + 1.3 * cs(a)) for a in (0, 22.5, 45, 67.5, 90)] + [(1.3, -2.0)]; bm = bmesh.new(); R_ = []
    for i, (x, z) in enumerate(path): d = (Vector(path[min(i + 1, len(path) - 1)]) - Vector(path[max(i - 1, 0)])).normalized(); nn = Vector((-d.y, 0, d.x)); R_.append([bm.verts.new(Vector((x, 0, z)) + (nn * cs(a) + Y * sn(a)) * 1.1) for a in np.arange(0, 360, 18)])
    [bm.faces.new((A_[j], A_[(j + 1) % 20], B_[(j + 1) % 20], B_[j])) for A_, B_ in zip(R_, R_[1:]) for j in range(20)]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "paint2"); loft([(-1.6, ngon(1.1, 24)), (-1.6, ngon(1.3, 24)), (-1.44, ngon(1.3, 24)), (-1.44, ngon(1.1, 24))], "gun", (0, 0), XY); loft([(-1.5, ngon(1.9, 8)), (-1.2, ngon(1.9, 8)), (-1.05, ngon(1.6, 8))], "concrete", M=mv(1.3, 0, 0)); C(-1.6, 2.4, -1.1, 1.1, -1.4, 1.1); shift(k, mv(0, 0, 1.4)); P()
@item("dam_filter")
def Dam_Stack():
    """흡기탑(약 27m). 팔각 몸에 거름판 날개가 겹겹이 달렸고 윗부분 한쪽이 무너졌다. 사다리로 14m 발판까지 오른다."""
    K = [(-.4, ngon(4.2, 8, pi / 8)), (.8, ngon(4.2, 8, pi / 8)), (2.2, ngon(3.3, 8, pi / 8)), (13.6, ngon(2.7, 8, pi / 8)), (14.2, ngon(3.1, 8, pi / 8)), (15.0, ngon(3.1, 8, pi / 8)), (15.4, ngon(2.7, 8, pi / 8))]; loft(K, "concrete"); k = len(sk.OBJ); octs(K[2:4], (0,), lambda f, a, b, H: ([f.rect(-.85, .85, .5 + 2.7 * j, 2.9 + 2.7 * j, .14, m, .2, .05) for j, m in enumerate(("concrete", "paint", "concrete", "paint2"))], f.strip((-a + .1, .3), (-b + .1, H - .2), .2, .22, "gun", .03))); rep(k, [rz(45 * j) for j in range(1, 8)])
    # 거름판 층
    R0 = 2.5; loft([(15.3, ngon(1.8, 8, pi / 8)), (26.2, ngon(1.6, 8, pi / 8))], "dark"); k = len(sk.OBJ); f = F((R0 * cs(22.5) + .1, 0, 15.5), Y, Z)
    for j in range(5): q = F((1.75, 0, 15.6 + .46 * j), Y, (1.15, 0, -.62)); q.pan([(-.72, 0), (.72, 0), (1.12, 1.25), (-1.12, 1.25)], .06, "paint2" if j % 2 else "paint", .02, 0, True)
    rep(k, [rz(45 * j) for j in range(1, 8)]); rep(k, [mv(0, 0, 2.6)]); k = len(sk.OBJ)
    for j in range(5): q = F((1.72, 0, 20.8 + .46 * j), Y, (1.15, 0, -.62)); q.pan([(-.72, 0), (.72, 0), (1.12, 1.25), (-1.12, 1.25)], .06, "burnt" if j == 3 else "paint2", .02, 0, True)
    rep(k, [rz(45 * j) for j in (1, 2, 4, 5, 6)]); k = len(sk.OBJ); cyl((2.62, 1.09, 15.2), (2.62, 1.09, 20.6), .09, 8, m="gun"); rep(k, [rz(45 * j) for j in range(1, 8)]); k = len(sk.OBJ); cyl((2.62, 1.09, 20.6), (2.62, 1.09, 25.4), .09, 8, m="gun"); rep(k, [rz(45 * j) for j in (1, 3, 4, 5)]); wire([(2.62 * cs(a) - 1.09 * sn(a), 2.62 * sn(a) + 1.09 * cs(a), 23.2) for a in (135, 180, 225, 270)], .08, "gun", 6); wire([(2.4, 1.6, 20.6), (3.0, 2.2, 22.6), (4.0, 2.6, 23.6)], .09, "burnt", 6)
    loft([(26.0, ngon(2.0, 8, pi / 8)), (26.5, ngon(2.3, 8, pi / 8)), (26.9, ngon(1.9, 8, pi / 8))], "gun"); beam((.6, .6, 26.8), (.9, .9, 29.0), .1, .1, "steel")
    k = mark(); a, b = [Vector((*VT(r, 22.5 * s), 0)) for r, s in ((2.7, -1), (2.7, 1))], [Vector((*VT(4.5, 22.5 * s), 0)) for s in (-1, 1)]; top(-.08).pan([tuple(v[:2]) for v in (a[0], b[0], b[1], a[1])], .08, "gun", .01, 0, True); beam(b[0] - Z * .12, b[1] - Z * .12, .12, .26, "dark"); [cyl(b[0] * .98 + Z * h, b[1] * .98 + Z * h, r_, 6, m="steel") for h, r_ in ((1.1, .035), (.55, .02))]; cyl(b[0] * .98, b[0] * .98 + Z * 1.1, .03, 6, m="steel"); beam((2.75, 0, -1.6), (4.2, 0, -.2), .14, .16, "gun"); Cz([tuple(v[:2]) for v in (a[0], b[0], b[1], a[1])], -.15, 0); Cb(b[0] * .98 + Z * .55, b[1] * .98 + Z * .55, .06, 1.1); shift(k, mv(0, 0, 14.6)); again(k, [rz(45 * j) for j in range(1, 7)])
    ladder(3.35 * cs(-45), 3.35 * sn(-45), 1.0, 15.7, .25, (cs(45), sn(45)), cage=(cs(-45), sn(-45), 0)); [beam((2.7 * cs(-45), 2.7 * sn(-45), z), (3.35 * cs(-45), 3.35 * sn(-45), z), .1, .1, "dark") for z in (3, 6, 9, 12)]; k = mark(); C(3.28, 3.42, -.3, .3, 0, 15.7); shift(k, rz(-45)); [cyl((4.4 * cs(-45) + s * .3 * cs(45), 4.4 * sn(-45) + s * .3 * sn(45), 0), (3.9 * cs(-45) + s * .3 * cs(45), 3.9 * sn(-45) + s * .3 * sn(45), 1.0), .03, 6, m="steel") for s in (-1, 1)]
    Cz(ngon(4.2, 8, pi / 8), -.4, .8); Cz(ngon(3.0, 8, pi / 8), .8, 14.5); Cz(ngon(2.6, 8, pi / 8), 14.5, 27); r = random.Random(1); [use(f"cr{j % 2}", mv(*VT(r.uniform(4.6, 7), r.uniform(-20, 120)), .1) @ rz(r.uniform(0, 360)) @ Matrix.Scale(r.uniform(.3, .9), 4)) for j in range(12)]; P(); pt("Climb0", (*VT(4.2, -45), 0)); pt("Climb1", (*VT(3.8, -10), 14.6))
def lay_dam():
    L = [["Dam_End", -15, 0, 0]] + [["Dam_FanBay_Dead", -10, 0, 0], ["Dam_FanBay", 0, 0, 0], ["Dam_FanBay", 10, 0, 0]] + [["Dam_Buttress", x, 0, 0] for x in (-15, -5, 5, 15)] + [["Dam_Gallery", x, 0, 0] for x in (-10, 0, 10)] + [["Dam_Walk", x, 0, 0] for x in (0, 10)] + [["Dam_Roof_Broken", -10, 0, 0], ["Dam_Roof", 0, 0, 0], ["Dam_Roof", 10, 0, 0], ["Dam_Stairs", 15, 0, 0]]
    return dict(dam=L + [["Dam_Stack", 27, 10, 0], ["Dam_Pipe", 13, 11, 0], ["Dam_Pipe", 5, 11, 0], ["Dam_Pipe_Down", 18.6, 11, 0], ["Dam_Pipe_Broken", -5, 11, 0, 180], ["Dam_Pipe_Down", -10.6, 11, 0, 180]])
LAY["dam_filter"] = lay_dam
VIEW["dam_filter"] = lambda put, out, kit: (pics(put, out, kit, [("far", "dam", (-38, -62, 2.5), (4, 0, 9), 26), ("air", "dam", (-26, -34, 24), (3, 2, 5), 24), ("front", "dam", (-6, -17, 1.9), (1, -2, 6.0), 20), ("back", "dam", (-22, 30, 9), (3, 6, 5), 24), ("stairs", "dam", (24, -13, 3), (17, 0, 6), 22), ("roof", "dam", (12, -1.4, 14.4), (-6, 1, 12.4), 20), ("lod2", "dam", (-26, -34, 24), (3, 2, 5), 24, None, 0, 2), ("col", "dam", (-26, -34, 24), (3, 2, 5), 24, None, 0, 9)], men=[(-3, -8, 0), (16.2, -4.2, 0), (4, -1.8, 12.6), (0, 9, 0), (23, 5, 0)]),
    pics(put, out, kit, [("gal", "dam", (13.5, 1.6, 1.8), (-6, 3.2, 4.4), 16), ("walk", "dam", (14.4, 2.0, 8.0), (-6, 2.2, 6.2), 17)], men=[(4, 3.4, 0), (5, 2, 6.3)], sun=2.0, sky=.4, lamps=[((x, 4, 5.6), 260, 1) for x in (0, 10)]))

# ==================== 5. 길과 밧줄 ====================
def rope(p, q, d=.1, r=.022, n=7, m="rope"): wire(sag(p, q, d, n), r, m, 5)
def knot(p, ax, r=.05, m="rope"): ring(p, ax, r, .022, 10, m); ring(Vector(p) + Vector(ax).normalized() * .04, ax, r, .022, 10, m)
@lib
def st_post():
    """때려 박은 강철 말뚝(높이 1.15)."""
    loft([(-.35, octa(.02, .006)), (.0, octa(.05, .015)), (1.08, octa(.05, .015)), (1.12, octa(.035, .01))], "gun"); loft([(1.0, octa(.075, .02)), (1.17, octa(.075, .02))], "dark"); box((0, 0, .82), (.115, .115, .16), .012, m="orange"); [ring((0, 0, z), Z, .075, .014, 10, "steel") for z in (.98, .55)]; box((0, 0, .03), (.22, .22, .035), .01, m="dark"); F((0, -.05, .12), X, Z).rect(-.028, .028, 0, .35, .01, "steel", 0, .003)
@item("rope_and_path")
def Path_Stakes_4m():
    """말뚝과 밧줄 울 4m(X 방향). 왼쪽(-X) 말뚝만 있다. 끝에 Path_Stake를 놓는다."""
    use("st_post", mv(-2, 0, 0) @ rx(3), mv(0, .05, -.05) @ rx(-4) @ ry(3)); [(rope((-2, 0, z), (0, .05, z - .04), .09), rope((0, .05, z - .04), (2, 0, z), .12)) for z in (.98, .55)]; [knot((x, 0, z), X, .06) for x, z in ((-1.95, .98), (.05, .93))]
    for x in (-1.1, .9): box((x, .02, .80), (.2, .012, .16), .004, (.1, .2, 0), m="orange")
    Cb((-2, 0, .5), (2, 0, .5), .08, 1.1); P()
@item("rope_and_path")
def Path_Stake(): use("st_post"); knot((0, 0, .98), Z, .06); knot((0, 0, .55), Z, .06); C(-.06, .06, -.06, .06, 0, 1.15); P()
@item("rope_and_path")
def Path_Rail_3m():
    """단단한 난간 3m(X 방향, 양 끝 기둥 가운데). 바위에 박는 발."""
    for x in (-1.5, 0, 1.5): beam((x, 0, 0), (x, 0, 1.08), .06, .09, "gun", .01); poly([(x - .14, 0), (x + .14, 0), (x + .06, .3), (x - .06, .3)], -.06, .06, .01, m="dark"); box((x, 0, .02), (.36, .3, .04), .01, m="dark"); [hexhead((x + a * .13, b * .1, .04), Z, .025) for a in (-1, 1) for b in (-1, 1)]; [box((x, 0, z), (.1, .13, .09), .012, m="dark") for z in (1.08, .6)]
    cyl((-1.56, 0, 1.1), (1.56, 0, 1.1), .036, 10, m="steel"); cyl((-1.5, 0, .6), (1.5, 0, .6), .024, 8, m="steel"); [cyl((-1.2 + .8 * k - .1, 0, 1.1), (-1.2 + .8 * k + .22, 0, 1.1), .042, 10, m="orange") for k in (0, 3)]; Cb((-1.5, 0, .55), (1.5, 0, .55), .08, 1.12); P()
@item("rope_and_path")
def Path_Rail_Bent():
    """바위에 맞아 휜 난간 3m."""
    beam((-1.5, 0, 0), (-1.5, 0, 1.08), .06, .09, "gun", .01); beam((0, 0, 0), (.1, .5, .8), .06, .09, "gun", .01); beam((1.5, 0, 0), (1.45, .15, 1.05), .06, .09, "gun", .01); [box((x, 0, .02), (.36, .3, .04), .01, m="dark") for x in (-1.5, 0, 1.5)]; wire([(-1.56, 0, 1.1), (-.8, .06, 1.06), (-.2, .4, .88), (.2, .55, .8), (.8, .32, .95), (1.5, .15, 1.08)], .036, "steel", 8); wire([(-1.5, 0, .6), (-.6, .1, .55), (-.1, .32, .42), (.25, .75, .25), (.55, 1.0, .3)], .024, "steel", 6); Cb((-1.5, 0, .5), (0, .3, .4), .08, 1.0); Cb((0, .3, .4), (1.5, 0, .5), .08, 1.0); P()
def lad(H, top_=True, z0=0.0):
    """벽(y = 0)에 붙는 사다리. 앞 = -Y."""
    for s in (-1, 1): cyl((s * .24, -.2, z0), (s * .24, -.2, H), .026, 8, m="steel"); [(beam((s * .24, -.2, z), (s * .24, .04, z), .05, .05, "dark"), box((s * .24, .0, z), (.16, .04, .16), .01, m="gun")) for z in np.arange(.5, H, 1.45)]; top_ and wire([(s * .24, -.2, H), (s * .24, -.2, H + .75), (s * .26, -.1, H + 1.0), (s * .28, .12, H + 1.02), (s * .28, .3, H + .85), (s * .28, .34, H)], .026, "steel", 8)
    n0 = len(sk.OBJ); cyl((-.24, -.2, z0 + .3), (.24, -.2, z0 + .3), .019, 8, m="steel"); box((0, -.2, z0 + .322), (.36, .034, .012), .003, m="rubber"); rep(n0, [mv(0, 0, .29 * k) for k in range(1, int((H - z0 - .2) / .29))]); C(-.28, .28, -.23, -.17, z0, H)
@item("rope_and_path")
def Path_Ladder_3m(): lad(3); P(); pt("Climb0", (0, -.65, 0)); pt("Climb1", (0, .7, 3))
@item("rope_and_path")
def Path_Ladder_6m():
    """6m 사다리. 등받이 고리와 가운데 주황 표시."""
    lad(6); k = mark(); H_ = [(.24, -.2), (.36, -.55), (.22, -.85), (-.22, -.85), (-.36, -.55), (-.24, -.2)]; [beam((*a, 2.4), (*b, 2.4), .012, .06, "orange") for a, b in zip(H_, H_[1:])]; again(k, [mv(0, 0, 1.2), mv(0, 0, 2.4), mv(0, 0, 3.5)]); [beam((*p, 2.4), (*p, 5.9), .03, .012, "gun") for p in H_[1:5]]; P(); pt("Climb0", (0, -.65, 0)); pt("Climb1", (0, .7, 6))
@lib
def lg_br():
    """절벽에 박은 받침(벽 y = 0, 앞 -Y). 윗면 z = 0 바로 아래."""
    beam((0, .15, -.1), (0, -1.02, -.1), .07, .12, "gun", .01); beam((0, .05, -.85), (0, -.85, -.16), .06, .08, "gun", .01); box((0, .03, -.45), (.22, .08, 1.0), .015, m="dark"); [hexhead((a * .07, -.01, z), -Y, .032) for a in (-1, 1) for z in (-.88, -.02, -.45)]; box((0, -1.02, -.1), (.1, .05, .15), .01, m="orange")
def ledge(x0, x1, skip=()):
    """발판 널: 강철 테에 나무 널."""
    use("lg_br", *[mv(x, 0, 0) for x in np.arange(x0 + .5, x1, 1.0)]); r = random.Random(int(x1 * 7)); n = int((x1 - x0) / .25)
    for y in (-.95, -.08): beam((x0, y, -.03), (x1, y, -.03), .05, .05, "steel")
    for k in range(n):
        if k not in skip: box((x0 + .125 + .25 * k, -.52 + r.uniform(-.02, .02), .02), (.225, 1.02, .045), .008, (r.uniform(-.01, .01), r.uniform(-.02, .02), r.uniform(-.015, .015)), m="wood")
@item("rope_and_path")
def Path_Ledge_2m():
    """절벽 발판 2m(X 방향). 벽 = y 0, 윗면 z = .04. 벽 쪽 손잡이 줄, 바깥 밧줄."""
    ledge(-1, 1); wire(sag((-1, -.06, 1.0), (0, -.06, 1.0), .06) + sag((0, -.06, 1.0), (1, -.06, 1.0), .06)[1:], .02, "steel", 5); [ring((x, -.05, 1.0), X, .04, .012, 8, "gun") for x in (-1, 0)]; use("st_post", mv(-.5, -.98, 0) @ Matrix.Scale(.95, 4)); rope((-1.5, -.98, .9), (-.5, -.98, .93), .06); rope((-.5, -.98, .93), (.5, -.98, .9), .08); C(-1, 1, -1.05, 0, -.05, .04); P()
@item("rope_and_path")
def Path_Ledge_Corner():
    """바깥 모서리를 도는 발판. 벽은 x < 0의 y = 0과 y > 0의 x = 0. 바깥쪽이 -Y와 +X."""
    k = mark(); ledge(-1, 0); C(-1, 0, -1.05, 0, -.05, .04); a = mark(); ledge(0, 1); C(0, 1, -1.05, 0, -.05, .04); shift(a, rz(90)); r = random.Random(3); [box((.5, -.92 + .25 * j, .02), (1.03, .225, .045), .008, (0, 0, r.uniform(-.02, .02)), m="wood") for j in range(4)]; [beam((0, y, -.05), (1.0, y, -.05), .06, .08, "steel") for y in (-.95, -.3)]; beam((-.02, .02, -.75), (.9, -.9, -.12), .08, .1, "gun", .01); C(0, 1.05, -1.05, 0, -.05, .04); use("st_post", mv(.95, -.95, 0) @ Matrix.Scale(.95, 4)); rope((-1, -.98, .9), (.93, -.95, .93), .12); rope((.95, -.93, .93), (.98, 1, .9), .12); P()
@item("rope_and_path")
def Path_Ledge_Broken():
    """널이 빠진 발판 2m. 건너뛰어야 한다."""
    ledge(-1, 1, (3, 4, 5)); box((-.05, -.75, -.25), (.225, 1.0, .045), .008, (.5, .4, .2), m="wood"); rope((-1, -.98, .9), (-.35, -.95, .1), .1); C(-1, -.25, -1.05, 0, -.05, .04); C(.5, 1, -1.05, 0, -.05, .04); P()
@item("rope_and_path")
def Path_Step():
    """바위에 박는 쇠 발디딤 하나(벽 y = 0)."""
    wire([(-.17, .1, 0), (-.17, -.2, 0), (.17, -.2, 0), (.17, .1, 0)], .02, "steel", 8); [cyl((s * .17, .0, 0), (s * .17, -.02, 0), .05, 8, m="dark") for s in (-1, 1)]; cyl((-.13, -.2, 0), (.13, -.2, 0), .026, 8, m="orange"); C(-.18, .18, -.22, 0, -.03, .03); P()
# ---------- 현수교 ----------
BL, BT = 12.0, 3.4                                                                        # 반 길이, 탑 꼭대기 높이
bz = lambda x: -.9 * (1 - (x / BL) ** 2); cz = lambda x: BT - 2.55 * (1 - (x / BL) ** 2)
@item("rope_and_path")
def Path_Bridge_End():
    """현수교 끝 받침(원점 = 다리 끝, 다리는 +X로 간다). 양쪽에 하나씩, 반대쪽은 180도 돌린다."""
    for s in (-1, 1): beam((0, s * .95, -.4), (0, s * .95, BT + .15), .2, .22, "gun", .025); f = F((-.1, s * .95, 0), -Y, Z); f.rect(-.085, .085, .4, 1.7, .04, "paint", .02, .015); f.rect(-.085, .085, 1.8, 3.1, .04, "paint2", .02, .015); box((0, s * .95, BT + .15), (.34, .3, .16), .03, m="dark"); wire([(0, s * .95, BT), (-1.6, s * 1.1, BT * .52), (-3.6, s * 1.35, .1)], .035, "steel", 6); loft([(-.5, octa(.5, .12, .4)), (.18, octa(.5, .12, .4)), (.34, octa(.34, .1, .28))], "concrete", M=mv(-3.7, s * 1.36, 0)); ring((-3.55, s * 1.35, .36), Y, .1, .025, 12, "steel"); beam((-1.3, s * .95, -.1), (-.05, s * .95, 1.7), .1, .12, "dark", .01); C(-.12, .12, *sorted((s * .84, s * 1.06)), -.4, BT + .2); C(-4.2, -3.2, *sorted((s * .95, s * 1.8)), -.5, .3)
    beam((0, -.95, BT - .1), (0, .95, BT - .1), .14, .2, "dark", .02); F((-.08, 0, BT - .2), -Y, Z).hazard(-.8, .8, .03, .17, 7, 0); slab(-1.9, .1, -1.1, 1.1, -.5, -.03, "concrete", .03); [box((-1.75 + .28 * k, 0, 0), (.25, 1.7, .06), .01, m="wood") for k in range(7)]; C(-1.9, .1, -1.1, 1.1, -.5, .03); P()
@item("rope_and_path")
def Path_Bridge_24():
    """현수교 몸(길이 24m, 가운데가 원점, 폭 1.4). 가운데가 .9m 처진다. Idle = 바람에 흔들린다."""
    r = random.Random(11); n = 80; gone = {27, 28, 52}
    for s in (-1, 1):
        wire([(x, s * .95, cz(x)) for x in np.linspace(-BL, BL, 25)], .038, "steel", 6); wire([(x, s * .72, bz(x) - .05) for x in np.linspace(-BL, BL, 25)], .03, "steel", 5); wire([(x, s * .82, bz(x) + .55) for x in np.linspace(-BL, BL, 25)], .018, "rope", 4)
        for x in np.arange(-11.25, 11.3, 1.5): wire([(x, s * .95, cz(x)), (x, s * .72, bz(x) - .05)], .014, "steel", 4); box((x, s * .95, cz(x)), (.1, .08, .11), .01, m="dark"); box((x, s * .72, bz(x) - .05), (.12, .1, .1), .01, m="dark")
    for k in range(n):
        if k in gone: continue
        x = -BL + .15 + .3 * k; box((x, r.uniform(-.02, .02), bz(x) + .0), (.255, 1.56 - .1 * r.random(), .05), .008, (r.uniform(-.02, .02), -math.atan(1.8 * x / BL ** 2) + r.uniform(-.03, .03), r.uniform(-.02, .02)), m="wood" if k % 11 else "steel")
    box((-BL + .15 + .3 * 27.4, .25, bz(3.6) - .45), (.25, 1.4, .05), .008, (.9, .3, .3), m="wood"); X_ = np.linspace(-BL, BL, 13); [Cb((a, 0, bz(a)), (b, 0, bz(b)), 1.5, .07) for a, b in zip(X_, X_[1:])]; [Cb((a, s * .82, bz(a) + .6), (b, s * .82, bz(b) + .6), .05, 1.1) for a, b in zip(X_, X_[1:]) for s in (-1, 1)]; P()
    mo("Idle", None, 8, rot=[(0, (0, 0, 0)), (1.6, (1.5, 0, 0)), (3.6, (-1.1, 0, 0)), (5.4, (.8, 0, 0)), (6.9, (-.4, 0, 0)), (8, (0, 0, 0))])
# ---------- 표지 ----------
def signpost():
    """표지 기둥: 태양판과 등이 달린 강철 기둥(높이 2.6)."""
    loft([(-.3, octa(.16, .05)), (.12, octa(.16, .05)), (.2, octa(.1, .03))], "concrete"); loft([(.15, octa(.055, .015)), (2.55, octa(.05, .015))], "gun"); [box((0, 0, z), (.125, .125, .05), .01, m="dark") for z in (.5, 1.35, 2.4)]; box((0, 0, .95), (.118, .118, .5), .01, m="orange"); box((.02, 0, 2.62), (.34, .3, .03), .008, (0, .3, 0), m="cell"); box((0, 0, 2.56), (.1, .1, .06), .012, m="dark"); C(-.08, .08, -.08, .08, 0, 2.6)
def board(shape, m="hazard", z=1.95, w=.4, tilt=0):
    """그림판(앞 = -Y)과 뒤판."""
    n0 = len(sk.OBJ); f = F((0, -.075, z), X, Z); f.pan(shape, .03, "dark", .008, -.03, True); f.pan(inset(ccw(shape), .035), .012, m, .003); xf(n0, mv(0, 0, z) @ ry(tilt) @ mv(0, 0, -z)); R = ry(tilt); return F((0, -.086, z), R @ X, R @ Z)
SQ = cham(-.38, .38, -.38, .38, .08); TR = [(-.46, -.36), (.46, -.36), (.0, .44)]; HX = [(.44 * cs(a), .44 * sn(a)) for a in range(0, 360, 60)]
def ink(f, pts, m="rubber"): f.pan(pts, .012, m, .002)
def disk(f, a, b, r, m="rubber", n=14): f.pan([(a + r * cs(360 / n * k), b + r * sn(360 / n * k)) for k in range(n)], .012, m, .002)
@item("rope_and_path")
def Path_Sign_Danger():
    """위험: 세모 안의 이빨 난 턱."""
    signpost(); f = board(TR); ink(f, [(-.2, -.02), (.2, -.02), (.16, .1), (0, .18), (-.16, .1)]); [ink(f, [(-.18 + .09 * k, -.02), (-.10 + .09 * k, -.02), (-.14 + .09 * k, -.12)]) for k in range(4)]; ink(f, [(-.2, -.27), (.2, -.27), (.2, -.2), (-.2, -.2)]); [ink(f, [(-.14 + .09 * k, -.2), (-.06 + .09 * k, -.2), (-.10 + .09 * k, -.12)]) for k in range(3)]; P()
@item("rope_and_path")
def Path_Sign_Shelter():
    """쉼터: 지붕 아래 누운 사람."""
    signpost(); f = board(SQ, "paint2"); ink(f, [(-.3, .06), (0, .3), (.3, .06), (.24, .06), (0, .235), (-.24, .06)], "white"); disk(f, -.2, -.07, .05, "white"); ink(f, [(-.13, -.14), (.24, -.14), (.24, -.07), (-.13, -.02)], "white"); ink(f, [(-.29, -.23), (.29, -.23), (.29, -.18), (-.29, -.18)], "white"); P()
@item("rope_and_path")
def Path_Sign_Water():
    """물: 방울과 물결."""
    signpost(); f = board(SQ, "paint2"); ink(f, [(0, .3), (.1, .12), (.12, .04), (.07, -.04), (0, -.07), (-.07, -.04), (-.12, .04), (-.1, .12)], "white"); [ink(f, [(-.28 + .14 * k, -.2 + .05 * (k % 2)), (-.14 + .14 * k, -.2 + .05 * ((k + 1) % 2)), (-.14 + .14 * k, -.14 + .05 * ((k + 1) % 2)), (-.28 + .14 * k, -.14 + .05 * (k % 2))], "white") for k in range(4)]; P()
@item("rope_and_path")
def Path_Sign_Tower():
    """중계탑: 탑과 전파."""
    signpost(); f = board(SQ, "paint2"); ink(f, [(-.14, -.28), (-.08, -.28), (0, .06), (.08, -.28), (.14, -.28), (.03, .16), (-.03, .16)], "white"); ink(f, [(-.08, -.14), (.08, -.14), (.07, -.09), (-.07, -.09)], "white"); [ink(f, [(s * R_ * cs(a), .14 + R_ * sn(a)) for a in (-35, 0, 35)] + [(s * (R_ + .04) * cs(a), .14 + (R_ + .04) * sn(a)) for a in (35, 0, -35)], "white") for s in (-1, 1) for R_ in (.12, .22)]; P()
@item("rope_and_path")
def Path_Sign_Mine():
    """광산: 굴 어귀와 선로."""
    signpost(); f = board(HX, "hazard"); ink(f, [(-.24, -.2), (-.24, .06), (-.13, .22), (.13, .22), (.24, .06), (.24, -.2), (.16, -.2), (.16, .03), (.09, .14), (-.09, .14), (-.16, .03), (-.16, -.2)]); [ink(f, [(s * .02 - .02, .02), (s * .02 + .02, .02), (s * .1 + .025, -.24), (s * .1 - .025, -.24)]) for s in (-1, 1)]; [ink(f, [(-.1, z), (.1, z), (.1, z + .025), (-.1, z + .025)]) for z in (-.2, -.11, -.03)]; P()
@item("rope_and_path")
def Path_Sign_Arrow():
    """길잡이 화살표 둘. 판을 따로 돌려 쓰지 못하므로 통째로 돌린다. 화살표는 +X와 -X."""
    signpost(); ar = [(-.42, -.13), (.34, -.13), (.52, 0), (.34, .13), (-.42, .13)]; f = board(ar, "paint2", 2.12, tilt=-3); ink(f, [(-.1, -.03), (.2, -.03), (.2, -.09), (.36, 0), (.2, .09), (.2, .03), (-.1, .03)], "white"); disk(f, -.26, 0, .05, "white"); f = board([(-a, b) for a, b in ar], "orange", 1.72, tilt=5); ink(f, [(.1, -.03), (-.2, -.03), (-.2, -.09), (-.36, 0), (-.2, .09), (-.2, .03), (.1, .03)]); P()
# ---------- 돌탑 ----------
for _i in range(4): LIBF[f"cn{_i}"] = lambda i=_i: rockball((0, 0, 0), 1, ((1.0, .8, .32), (.85, 1.0, .38), (1.0, .7, .45), (.8, .8, .3))[i], i + 20, "rock", 2, .22)
@item("rope_and_path")
def Path_Cairn():
    """돌탑(약 1.5m). 꼭대기에 주황 천 조각을 묶은 막대."""
    r = random.Random(2); z = 0
    for ring_, (n, R_, s) in enumerate(((7, .5, .3), (6, .4, .27), (5, .28, .24), (3, .15, .22), (1, 0, .2), (1, 0, .15))):
        for k in range(n): a = 360 / n * k + ring_ * 27; use(f"cn{r.randrange(4)}", mv(R_ * cs(a), R_ * sn(a), z + s * .3) @ rz(r.uniform(0, 360)) @ ry(r.uniform(-7, 7)) @ Matrix.Scale(s * r.uniform(.95, 1.15), 4))
        z += s * .78
    cyl((0, 0, z - .3), (.08, .02, z + .65), .02, 6, m="steel"); n0 = len(sk.OBJ); g = F((.07, .02, z + .62), X, Z); g.pan([(0, 0), (.3, -.05), (.42, -.16), (.28, -.17), (.36, -.27), (0, -.18)], .012, "orange", 0, 0, True); Cz(ngon(.7, 8), 0, .35); Cz(ngon(.4, 8), .35, 1.0); P()
@item("rope_and_path")
def Path_Cairn_S():
    """작은 돌탑(.6m). 길가에 여럿 놓는다."""
    r = random.Random(5); z = 0
    for s in (.3, .25, .2, .16, .11): use(f"cn{r.randrange(4)}", mv(r.uniform(-.03, .03), r.uniform(-.03, .03), z + s * .32) @ rz(r.uniform(0, 360)) @ ry(r.uniform(-6, 6)) @ Matrix.Scale(s, 4)); z += s * .62
    Cz(ngon(.25, 6), 0, .6); P()
@item("rope_and_path")
def Path_Anchor():
    """줄을 타고 내려가는 자리: 바위에 박은 고리와 늘어뜨린 밧줄 8m(벽 y = 0, 위가 원점)."""
    box((0, .7, .03), (.5, .5, .06), .015, m="dark"); [hexhead((a * .18, .7 + b * .18, .06), Z, .03) for a in (-1, 1) for b in (-1, 1)]; ring((0, .7, .16), X, .1, .025, 14, "steel"); ring((0, .55, .12), Z, .07, .018, 10, "orange"); wire([(0, .5, .1), (0, .2, .05), (0, -.02, .0), (0, -.1, -.2), (.01, -.12, -2), (-.01, -.1, -5), (0, -.12, -8)], .024, "rope", 6); [knot((0, -.115, -.6 - .8 * k), Z, .035) for k in range(9)]; cyl((0, 0, .06), (0, 0, -.12), .1, 10, m="rubber"); C(-.05, .05, -.17, -.07, -8, 0); P(); pt("Climb0", (0, -.6, -8)); pt("Climb1", (0, 1.4, 0))
def lay_path():
    B = [["Path_Bridge_End", -12, 0, 1.4], ["Path_Bridge_End", 12, 0, 1.4, 180], ["Path_Bridge_24", 0, 0, 1.4]]; Q = [["Path_Stakes_4m", x, -5, 0] for x in (-10, -6)] + [["Path_Stake", -4, -5, 0], ["Path_Rail_3m", -1.5, -5, 0], ["Path_Rail_Bent", 1.8, -5, 0]] + [[f"Path_Sign_{n}", -10 + 1.7 * i, -8, 0] for i, n in enumerate(("Danger", "Shelter", "Water", "Tower", "Mine", "Arrow"))] + [["Path_Cairn", 1.2, -8, 0], ["Path_Cairn_S", 2.6, -8.2, 0]]
    W = [["Path_Ledge_2m", 6, -5, 2.0], ["Path_Ledge_Broken", 8, -5, 2.0], ["Path_Ledge_2m", 10, -5, 2.0], ["Path_Ledge_Corner", 12, -5, 2.0], ["Path_Ladder_3m", 5, -5, 0], ["Path_Ladder_6m", 9, -4.9, 0], ["Path_Anchor", 7, -5, 7]] + [["Path_Step", 11 + .3 * (k % 2), -5, .5 + .35 * k] for k in range(4)]
    return dict(bridge=B, kit=Q + W, signs=Q)
LAY["rope_and_path"] = lay_path
VIEW["rope_and_path"] = lambda put, out, kit: pics(put, out, kit, [("bridge", "bridge", (-19, -17, 5), (0, 0, 1.8), 28), ("walk", "bridge", (-13.4, .2, 3.15), (4, 0, 1.3), 20, "Idle", 1.6), ("sign", "signs", (-5.6, -14.2, 1.7), (-5.4, -7, 1.3), 24), ("path", "signs", (1.8, -12, 1.6), (.4, -6, .7), 24), ("wall", "kit", (10, -13.5, 2.6), (8.7, -5, 2.9), 22), ("lod2", "bridge", (-19, -17, 5), (0, 0, 1.8), 28, None, 0, 2)], men=[(-2, 0, .53), (-7, -6.4, 0), (4.0, -8, 0), (10, -5.5, 2.04)], sky=.8)

# ==================== 6. 정글에 삼켜진 전진 기지 ====================
# 벽은 outpost_kit과 같은 모양·격자(4m, 높이 3m)라 섞어 쓸 수 있다. 풀은 정글 색: 어두운 녹색과 자보라.
@leafy
def lfA():
    """잎 뭉치(원점 = 벽에 붙는 점, 앞 = -Y). 잎 9장."""
    r = random.Random(1)
    for m, idx in (("leafg", range(0, 9, 3)), ("leafp", range(1, 9, 3)), ("leafg", range(2, 9, 3))): bm = bmesh.new(); [leaf_(bm, Vector((r.uniform(-.12, .12), 0, r.uniform(-.12, .12))), Vector((cs(40 * k + 15), -.55 - .4 * r.random(), sn(40 * k + 15) - .25)), .24 + .12 * r.random(), .10 + .04 * r.random(), r) for k in idx]; raw(bm, m)
def leaf_(bm, p, d, L, w, r):
    """접힌 잎 한 장(양면)."""
    d = d.normalized(); s = d.cross(Vector((r.uniform(-.3, .3), -.3, 1))).normalized(); n = s.cross(d).normalized(); c = p + d * L; m0 = p + d * L * .45 - n * w * .35; a, b = m0 + s * w + n * w * .5, m0 - s * w + n * w * .5; tip = c - Z * L * .22
    for flip in (0, 1): v = [bm.verts.new(q - n * .004 * flip) for q in (p, a, tip, b, m0)]; [bm.faces.new(q[::-1] if flip else q) for q in ((v[0], v[1], v[4]), (v[1], v[2], v[4]), (v[2], v[3], v[4]), (v[3], v[0], v[4]))]
@leafy
def lfB():
    """늘어지는 가는 잎(원점 위, 아래로 .9m)."""
    r = random.Random(4); cable([(0, 0, 0), (.03, -.05, -.3), (-.02, -.04, -.6), (.02, -.05, -.92)], .012, "bark", 3)
    for m, o in (("leafp", 0), ("leafg", 1)): bm = bmesh.new(); [leaf_(bm, Vector((0, -.04, -.06 - .1 * k)), Vector(((-1) ** (k // 2) * .8, -.5, -.5)), .2, .06, r) for k in range(o, 9, 2)]; raw(bm, m)
@leafy
def lfC():
    """땅에서 솟는 큰 잎 포기(원점 = 땅)."""
    r = random.Random(7)
    for m, o in (("leafg", 0), ("leafp", 1)):
        bm = bmesh.new()
        for k in range(o, 10, 2):
            a = 137 * k; d = Vector((cs(a), sn(a), 0)); L = r.uniform(.6, 1.1); w = .16; s = Vector((-d.y, d.x, 0)); q = [(0, .02, 0), (.35, .7, .55), (.75, .95, .8), (1.05, .15, .62)]
            for flip in (0, 1):
                V = [[bm.verts.new(d * L * u * .9 + s * w * ww * e + Z * (L * h - (.06 * abs(e) if ww > .1 else 0) * -1 - .005 * flip)) for e in (-1, 0, 1)] for u, ww, h in q]
                for A_, B_ in zip(V, V[1:]):
                    for j in range(2): bm.faces.new((A_[j], A_[j + 1], B_[j + 1], B_[j])[::-1 if flip else 1])
        raw(bm, m)
for _i in range(3): LIBF[f"ms{_i}"] = lambda i=_i: mossmat(i)
def mossmat(i):
    """이끼 방석(원점 가운데, 위 = +Z, 반지름 약 .5)."""
    bm = bmesh.new(); n = 12; R_ = [[bm.verts.new((q * (1 + .35 * mn.noise(Vector((cs(a) * 1.3 + i * 5, sn(a) * 1.3, 0)))) * .5 * cs(a) * (1.5, 1, .8)[i], q * (1 + .35 * mn.noise(Vector((cs(a) * 1.3 + i * 5, sn(a) * 1.3, 0)))) * .5 * sn(a), h * (1 + .7 * mn.noise(Vector((cs(a) * 2, sn(a) * 2, q * 3 + i)))))) for a in np.arange(0, 360, 360 / n)] for q, h in ((1, -.03), (.92, .035), (.6, .075), (.25, .09))]
    for A_, B_ in zip(R_, R_[1:]): [bm.faces.new((A_[k], A_[(k + 1) % n], B_[(k + 1) % n], B_[k])) for k in range(n)]
    bm.faces.new(R_[-1]); raw(bm, "moss")
def onto(p, n, a=0, s=1):
    """점 p, 바깥 방향 n인 면에 붙이는 자리(+Z가 n)."""
    n = Vector(n).normalized(); return mv(*p) @ Z.rotation_difference(n).to_matrix().to_4x4() @ rz(a) @ Matrix.Scale(s, 4)
def moss(L, r): [use(f"ms{r.randrange(3)}", onto(p, n, r.uniform(0, 360), s * r.uniform(.8, 1.3))) for p, n, s in L]
def sprig(p, n, r, s=1, k=None):
    """벽면 점 p(바깥 방향 n)에 잎 뭉치."""
    n = Vector(n).normalized(); a = math.degrees(math.atan2(n.y, n.x)) + 90; use(k or r.choice(("lfA", "lfA", "lfB")), mv(*p) @ rz(a + r.uniform(-25, 25)) @ ry(r.uniform(-40, 40)) @ Matrix.Scale(s * r.uniform(.7, 1.25), 4))
def vine(pts, r, rad=.035, n=(0, -1, 0), gap=.32, leaf_s=1.0, m="bark"):
    """점들을 따라 기는 덩굴과 잎."""
    P_ = [Vector(p) for p in pts]; Q = []
    for i in range(len(P_) - 1):
        a, b, c, d = P_[max(0, i - 1)], P_[i], P_[i + 1], P_[min(len(P_) - 1, i + 2)]; k = max(2, int((c - b).length / .3)); Q += [(2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) / 2 for t in (j / k for j in range(k))]
    Q.append(P_[-1]); wire(Q, rad, m, 5); acc = 0
    for a, b in zip(Q, Q[1:]):
        acc += (b - a).length
        if acc > gap: acc = 0; sprig(b, n, r, leaf_s)
def climbers(x0, x1, y, z1, r, n, face=-1, zmax=3.0):
    """벽 앞을 타고 오르는 덩굴 n줄."""
    for _ in range(n):
        x = r.uniform(x0, x1); h = r.uniform(.6, 1) * z1; pts = [(x, y + face * .12, -.05)]; z = 0
        while z < h: z += r.uniform(.5, .8); x = min(max(x + r.uniform(-.45, .45), x0), x1); pts.append((x, y + face * (.10 + .05 * r.random()) + (.12 if 1.3 < z < 2.4 else 0) * -face, min(z, zmax)))
        vine(pts, r, r.uniform(.02, .05), (0, face, 0), .3)
def wallgreen(x0, x1, seed, n=5):
    r = random.Random(seed); climbers(x0, x1, -.55, 3.0, r, n); climbers(x0, x1, .24, 2.6, r, max(1, n // 2), 1); moss([((r.uniform(x0, x1), r.uniform(-.42, .2), 3.0), Z, .5) for _ in range(int((x1 - x0) * 6))] + [((r.uniform(x0, x1), -.62, r.uniform(.05, .35)), (0, -1, .3), .6) for _ in range(int((x1 - x0) * 2))], r); [sprig((r.uniform(x0, x1), -.62, 2.75), (0, -1, 0), r, 1.1, "lfB") for _ in range(int((x1 - x0) * 3))]; [use("lfC", mv(r.uniform(x0, x1), r.choice((-1.0, -.85, .55)), -.05) @ rz(r.uniform(0, 360)) @ Matrix.Scale(r.uniform(.5, 1.0), 4)) for _ in range(int((x1 - x0) * 1.2))]
@item("jungle_overgrown")
def Jungle_Wall_4m():
    """덩굴과 이끼가 덮은 벽 4m."""
    seg(-2, 2, 1, 1); wallgreen(-1.9, 1.9, 1, 6); C(-2, 2, -.55, .33, 0, 3); P()
@item("jungle_overgrown")
def Jungle_Wall_Half(): """덮인 벽 2m."""; seg(-1, 1, 1, 1); wallgreen(-.9, .9, 5, 3); C(-1, 1, -.55, .33, 0, 3); P()
@item("jungle_overgrown")
def Jungle_Wall_Broken():
    """나무뿌리가 밀어 터뜨린 벽 4m. 가운데로 지나갈 수 있다(폭 1.5)."""
    seg(-2, -.9, 1, 0); r = random.Random(9); k = mark(); seg(.9, 2, 0, 1); C(.9, 2, -.55, .33, 0, 3); shift(k, mv(2, 0, 0) @ ry(5) @ rx(-7) @ mv(-2, 0, 0)); C(-2, -.9, -.55, .33, 0, 3)
    for s, x in ((1, -.9), (-1, .95)): [slab(*sorted((x, x + s * r.uniform(.1, .5))), -.2, .2, z, z + .2, r.choice(("dark", "burnt")), .02) for z in np.arange(.2, 2.6, .42)]; rebar((x, 0, 1.6), (s, 0, 0), 6, r, .5, .7)
    n0 = len(sk.OBJ); F((0, 0, 0), X, Y).pan(inset(ccw([(-.7, -.6), (.6, -.65), (.75, .3), (.2, .6), (-.6, .5)]), .02), .16, "paint", .04, 0, True); xf(n0, mv(-.2, -1.6, .1) @ rz(25) @ rx(-12)); roots = [((-3.0, 1.6, -.2), (-1.4, .9, .35), (-.2, .2, .22), (.8, -.8, .3), (1.7, -1.6, .1), (2.6, -2.4, -.25)), ((-1.0, 2.0, -.2), (-.4, .7, .3), (.5, .1, .55), (1.3, .5, 1.6), (1.6, .45, 2.9), (1.2, -.2, 3.25), (.7, -.8, 2.6))]
    [root(q, r, w) for q, w in zip(roots, (.24, .17))]; wallgreen(-1.9, -1.0, 11, 2); climbers(1.1, 1.9, -.55, 3, r, 2); [use("lfC", mv(x, y, 0) @ rz(a) @ Matrix.Scale(s, 4)) for x, y, a, s in ((-.8, -.9, 10, .9), (.9, 1.0, 80, .8), (1.9, -1.0, 200, 1.0), (-1.7, .8, 140, .7))]; P()
def root(pts, r, w, flat=1.0, taper=.45, m="bark", n=9):
    """굵은 뿌리·줄기. w = 반지름, 끝으로 갈수록 가늘다."""
    P_ = [Vector(p) for p in pts]; Q = []
    for i in range(len(P_) - 1): a, b, c, d = P_[max(0, i - 1)], P_[i], P_[i + 1], P_[min(len(P_) - 1, i + 2)]; k = max(3, int((c - b).length / .35)); Q += [(2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) / 2 for t in (j / k for j in range(k))]
    Q.append(P_[-1]); bm = bmesh.new(); R_ = []; N = len(Q)
    for i, p in enumerate(Q):
        d = (Q[min(i + 1, N - 1)] - Q[max(i - 1, 0)]).normalized(); s = d.cross(Z if abs(d.z) < .85 else X).normalized(); u = s.cross(d); q = w * (1 - taper * i / (N - 1)); R_.append([bm.verts.new(p + (s * cs(a) + u * sn(a) * flat) * q * (1 + .22 * mn.noise(Vector((a * .02, i * .35, w * 9))) + .10 * cs(a * 3 + i * 9))) for a in np.arange(0, 360, 360 / n)])
    for A_, B_ in zip(R_, R_[1:]): [bm.faces.new((A_[k], A_[(k + 1) % n], B_[(k + 1) % n], B_[k])) for k in range(n)]
    bm.faces.new(R_[0]); bm.faces.new(R_[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m); return Q
@item("jungle_overgrown")
def Jungle_Greenhouse():
    """부서진 온실(길이 12, 폭 7, 높이 4.6). 외계 나무가 지붕을 뚫고 자랐다. 양 끝이 트여 걸어 지나간다."""
    r = random.Random(3); A_ = [(3.5, 0), (3.5, 1.7), (2.6, 3.5), (1.0, 4.5), (0, 4.6)]; arch_ = A_ + [(-y, z) for y, z in A_[:4][::-1]]
    slab(-6.2, 6.2, -3.8, 3.8, -.4, .02, "concrete", .04); C(-6.2, 6.2, -3.8, 3.8, -.4, .02); XS = [-6, -3.6, -1.2, 1.2, 3.6, 6]
    for i, x in enumerate(XS):
        k = mark()
        for a, b in zip(arch_, arch_[1:]):
            if i == 4 and a[1] + b[1] > 7 and a[0] >= 0: continue
            beam((x, *a), (x, *b), .13, .18, "paint" if i % 2 else "paint2", .02)
        [box((x, y, z), (.22, .24, .24), .03, m="gun") for y, z in arch_[1:-1] if not (i == 4 and z > 4 and y >= 0)]; (i == 5) and shift(k, mv(6, 0, 0) @ ry(11) @ mv(-6, 0, 0))
    for y, z in A_[1:4] + [(-y, z) for y, z in A_[1:4]] + [(0, 4.6)]:
        for a, b in zip(XS, XS[1:]):
            if (y >= 0 and z > 3.4 and a >= 1.2): continue
            cyl((a, y, z), (b, y, z), .05, 8, m="gun")
    for s in (-1, 1): slab(-6, 6, *sorted((s * 3.35, s * 3.65)), 0, .7, "concrete", .03); f = F((0, s * 3.65, 0), X * -s, Z); [f.rect(-5.8 + 2.4 * j, -3.7 + 2.4 * j, .1, .6, .05, "paint2", .06, .02) for j in range(5)]; C(-6, 6, *sorted((s * 3.35, s * 3.65)), 0, 1.7)
    # 남은 유리: 칸마다 조각
    for a, b in zip(XS, XS[1:]):
        for p, q in zip(arch_, arch_[1:]):
            u = Vector((0, *q)) - Vector((0, *p)); H_ = u.length; f = F(((a + b) / 2, p[0] * .995, p[1]), -X if p[0] > 0 or (p[0] == 0) else -X, u); w = (b - a) / 2 - .08; t = r.random()
            if t < .22 and H_ > .8: f.pan([(-w, .06), (w, .06), (w, H_ - .06), (-w, H_ - .06)], .015, "Glass", 0, 0, True)
            elif t < .75 and H_ > .8: c = r.choice((-1, 1)); f.pan([(c * w, .06), (c * w, H_ * r.uniform(.4, .95)), (c * w * .55, H_ * r.uniform(.2, .6)), (c * w * .2, H_ * .28), (c * w * -.2, .06)], .015, "Glass", 0, 0, True)
    for s in (-1, 1):                                                                    # 재배대
        for x0, x1 in ((-5.4, -2.2), (-1.6, 1.4), (2.2, 5.2)):
            if s > 0 and x0 == -1.6: continue
            slab(x0, x1, *sorted((s * 1.55, s * 2.9)), .45, .85, "paint2", .04); slab(x0 + .08, x1 - .08, *sorted((s * 1.63, s * 2.82)), .84, .87, "soil", 0); [slab(x - .08, x + .08, *sorted((s * 1.7, s * 2.75)), 0, .46, "dark") for x in (x0 + .3, x1 - .3)]; C(x0, x1, *sorted((s * 1.55, s * 2.9)), 0, .87); [use("lfC", mv(r.uniform(x0 + .3, x1 - .3), s * r.uniform(1.8, 2.6), .82) @ rz(r.uniform(0, 360)) @ Matrix.Scale(r.uniform(.5, 1.1), 4)) for _ in range(5)]
    T0 = [(-.1, 2.2, -.3), (.1, 2.1, 1.6), (.5, 1.7, 3.4), (.7, 1.2, 5.2), (.4, .9, 7.0)]; root(T0, r, .42, 1, .5, n=11); C(-.35, .55, 1.75, 2.6, 0, 3); tips = []
    for b in (((.6, 1.3, 4.8), (1.6, 1.9, 6.0), (2.9, 2.2, 6.6)), ((.55, 1.1, 5.6), (-.6, 1.6, 6.8), (-1.9, 1.7, 7.3)), ((.5, 1.0, 6.4), (.9, -.2, 7.4), (1.2, -1.5, 7.7)), ((.45, 1.7, 3.2), (-.7, 1.0, 4.4), (-2.0, .5, 5.2)), ((.4, .9, 6.8), (.3, 1.3, 7.9), (.0, 1.6, 8.7))): root(b, r, .16, 1, .6, n=6); tips.append(b[-1]); tips.append(tuple(Vector(b[1]).lerp(Vector(b[2]), .5)))
    for a in range(0, 360, 60): root([(-.1, 2.2, .5), (-.1 + .8 * cs(a), 2.2 + .8 * sn(a), .1), (-.1 + 1.9 * cs(a + 12), 2.2 + 1.3 * sn(a + 12), -.12)], r, .18, 1, .7, n=6)
    for c in tips: crown(Vector(c), 1.35, 26, r)
    [vine([(x, y, 4.6 - .02 * abs(y) ** 2.2), (x + .1, y - .05, 3.4), (x - .05, y, 2.2 + r.random())], r, .02, (0, -1, 0), .35) for x, y in ((-4.5, .6), (-2.6, -.9), (2.3, -.7), (4.4, -.3), (-.6, -1.1))]
    for s in (-1, 1): climb_ = [(r.uniform(-5.8, 5.8)) for _ in range(6)]; [vine([(x, s * 3.72, 0), (x + .2, s * 3.62, 1.7), (x - .1, s * 2.72, 3.5), (x + .2, s * 1.2, 4.52)], r, .035, (0, s, .4), .3) for x in climb_]; [use("lfC", mv(r.uniform(-6, 6), s * r.uniform(3.9, 4.5), -.03) @ rz(r.uniform(0, 360)) @ Matrix.Scale(r.uniform(.7, 1.2), 4)) for _ in range(10)]
    moss([((r.uniform(-6, 6), r.choice((-1, 1)) * r.uniform(0, 1.5), .02), Z, 1.0) for _ in range(26)] + [((r.uniform(-6, 6), s * 3.5, .7), Z, .6) for s in (-1, 1) for _ in range(12)], r); P(); pt("In", (-7, 0, 0))
def crown(c, R_, n, r):
    """잎더미."""
    for _ in range(n): d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(.25, .8))).normalized(); use("lfA", onto(c + Vector((d.x * R_, d.y * R_, d.z * R_ * .55)) * r.uniform(.45, 1), d, 0, r.uniform(1.6, 2.7)) @ rx(-90))
TL = rz(0) @ ry(9)                                                                        # 탑이 기운 각
@item("jungle_overgrown")
def Jungle_Tower():
    """기운 감시탑(약 15m). 거대한 뿌리가 감아 올라 길이 된다. 뿌리를 밟고 8.6m 전망칸에 오른다."""
    r = random.Random(6); k = mark(); K = [(-1.5, octa(2.0, .6)), (.6, octa(2.0, .6)), (1.2, octa(1.7, .5)), (7.4, octa(1.45, .45)), (8.2, octa(2.5, .75)), (8.6, octa(2.5, .75))]; loft(K, "dark"); skin(K[1], K[2], .08, "gun", .05, None, 0, .03); skin(K[2], K[3], .1, "paint", .06, (0, 2, 4, 6), .16, .05); skin(K[2], K[3], .07, "paint2", .06, (1, 3, 5, 7), .1, .04); skin(K[3], K[4], .07, "gun", .05, None, 0, .03, bolts=False); skin(K[4], K[5], .08, "paint", .05, None, .06, .03)
    for f, a, b, H in frames(K[2], K[3], (0, 2, 4, 6)): f.rect(-a * .5, a * .5, 1.0, 2.6, .06, "gun", .1, .03, .1); f.louv(-a * .4, a * .4, 3.6, 4.4, 5, .1, .05); f.hazard(-a * .5, a * .5, 5.2, 5.5, 6, .102)
    O_ = octa(2.45, .75); Cz(octa(1.75, .5), -1.5, 8.2); Cz(O_, 8.2, 8.6)
    for i in range(8):                                                                   # 난간벽: 오르는 자리(+X 쪽 하나)는 비웠다
        a, b = Vector((*O_[i], 8.6)), Vector((*O_[(i + 1) % 8], 8.6)); u = b - a
        if i != 2: f = F((a + b) / 2, u, Z); w = u.length / 2; h = (1.1, 1.1, 0, 1.0, 1.1, .6, 1.1, 1.05)[i]; f.pan([(-w, 0), (w, 0), (w, h), (-w, h * (.6 if i == 5 else 1))], .1, "paint" if i % 2 else "paint2", .03, 0, True); Cb((a + b) / 2 - u * .5 + Z * .5, (a + b) / 2 + u * .5 + Z * .5, .12, 1.0)
        if i in (0, 2, 3, 5, 7): beam(a, a * .98 + Vector((0, 0, .2)) + Z * 2.4, .15, .15, "dark", .02)
    n0 = len(sk.OBJ); R0 = [(11.1, octa(2.95, .9)), (11.35, octa(2.95, .9)), (12.0, octa(1.0, .3))]; loft(R0, "dark"); skin(R0[1], R0[2], .07, "paint2", .05, (0, 1, 2, 3, 4, 5), 0, .03, bolts=False); skin(R0[1], R0[2], .07, "burnt", .1, (6,), 0, .03, bolts=False); cyl((.3, .2, 11.9), (.5, .3, 14.4), .06, 8, r2=.03, m="steel"); cyl((-.3, -.2, 11.9), (-.3, -.2, 12.5), .25, 10, .03, m="gun"); xf(n0, mv(0, 0, 11) @ rx(6) @ ry(5) @ mv(0, 0, -11)); Cz(octa(2.9, .9), 11.1, 11.4); shift(k, mv(0, 0, -.6) @ TL)
    # 감아 오르는 뿌리: 윗면이 길이다
    T_ = mv(0, 0, -.6) @ TL; H = []; n = 30
    for j in range(n + 1): t = j / n; a = 60 - 395 * t; z = -.35 + 7.7 * t; R_ = (3.3 - .75 * t if t < .8 else 2.7 + (t - .8) * 1.2) + (2.2 * (1 - t / .12) if t < .12 else 0); c = T_ @ Vector((0, 0, z + .6)); H.append(Vector((c.x + R_ * cs(a), c.y + R_ * sn(a), z)))
    H.append(Vector((H[-1].x * .66, H[-1].y * .66, 7.05)))
    Q = root(H, r, .78, .62, .30, n=11); step = max(1, len(Q) // 34); W_ = Q[::step] + [Q[-1]]
    for i, (a, b) in enumerate(zip(W_, W_[1:])): rr = .78 * (1 - .30 * i / len(W_)) * .62; u = Z * (rr * .86 - .1); Cb(a + u, b + u + (b - a) * .08, 1.15, .22)
    for s, w in ((25, .3), (-40, .2), (70, .16)): q = [Vector((T_ @ Vector((0, 0, z + .6))).to_tuple()) + Vector(((2.2 + .25 * sn(z * 60) + (1.6 if z < .2 else 0)) * cs(s * 3 + z * 38), (2.2 + (1.6 if z < .2 else 0)) * sn(s * 3 + z * 38), 0)) for z in np.arange(-.3, 9.4, 1.1)]; root(q, r, w, 1, .5, n=7)
    for a in (200, 255, 310, 20): root([Vector((2.0 * cs(a), 2.0 * sn(a), .6)), Vector((3.4 * cs(a + 8), 3.4 * sn(a + 8), .25)), Vector((5.4 * cs(a - 6), 5.4 * sn(a - 6), -.05)), Vector((7.0 * cs(a + 5), 7.0 * sn(a + 5), -.4))], r, .34, 1, .6, n=8)
    for i, q in enumerate(Q[3:-3:2]): d = Vector((q.x, q.y, 0)).normalized(); moss([(q + d * .1 + Z * .42 * (1 - .3 * i / 20), Z, .9)], r); (i % 2 == 0) and sprig(q + d * .62 - Z * .1, d, r, 1.4)
    for _ in range(46): z = r.uniform(.4, 8.0); a = r.uniform(0, 360); c = T_ @ Vector((1.75 * cs(a), 1.75 * sn(a), z + .6)); sprig(c, (cs(a), sn(a), 0), r, 1.5)
    for i in range(8): p = T_ @ Vector((*O_[i], 8.3)); [vine([p + Vector((r.uniform(-.5, .5), r.uniform(-.5, .5), 0)), p + Vector((.05, .05, -1.2)), p + Vector((-.05, .0, -2.2 - r.random() * 1.5))], r, .022, Vector((p.x, p.y, 0)), .28) for _ in range(2)]
    for i in range(6): q = R0[0][1][i]; p = T_ @ Vector((*q, 11.2)); vine([p, p - Z * .8 + X * .05, p - Z * (1.2 + r.random())], r, .02, Vector((*q, 0)), .25)
    moss([(T_ @ Vector((r.uniform(-2, 2), r.uniform(-2, 2), 8.6)), Z, .8) for _ in range(12)] + [(lambda a, q: (T_ @ Vector((q * cs(a), q * sn(a), 11.98 - .333 * (q - 1))), Vector((.32 * cs(a) + .15, .32 * sn(a), 1)), .75))(r.uniform(0, 360), r.uniform(1.1, 2.6)) for _ in range(20)], r); [use("lfC", mv(*VT(r.uniform(2.8, 6), r.uniform(0, 360)), -.05) @ rz(r.uniform(0, 360)) @ Matrix.Scale(r.uniform(.7, 1.5), 4)) for _ in range(26)]
    P(); pt("Climb0", H[0] + Z * .4); pt("View", T_ @ Vector((0, 0, 8.6)))
@item("jungle_overgrown")
def Jungle_Gate():
    """덩굴에 덮인 문(4m 칸). 문짝은 없어졌고 걸어 지나간다."""
    Gate(); r = random.Random(12); C(-2, -1.35, -.6, .4, 0, 3); C(1.35, 2, -.6, .4, 0, 3); C(-2, 2, -.6, .4, 2.75, 3.4); climbers(-1.95, -1.45, -.62, 3.2, r, 3, -1, 3.2); climbers(1.45, 1.95, -.62, 3.2, r, 3, -1, 3.2); root([(-2.4, -1.0, -.2), (-1.8, -.8, 1.2), (-1.2, -.7, 2.7), (.2, -.72, 3.3), (1.5, -.5, 3.35), (2.3, .3, 2.6), (2.4, .9, .8), (2.8, 1.4, -.2)], r, .2, 1, .4, n=8); [vine([(x, -.78, 3.1), (x + .05, -.8, 2.5), (x, -.76, 2.0 + .5 * r.random())], r, .02, (0, -1, 0), .22) for x in np.linspace(-1.1, 1.2, 7)]; moss([((r.uniform(-1.8, 1.8), r.uniform(-.3, .2), 3.42), Z, .8) for _ in range(9)], r); P()
@item("jungle_overgrown")
def Jungle_Floor():
    """뿌리에 들린 바닥판 4 x 4. 윗면은 대체로 평평하다."""
    r = random.Random(14)
    for i, (x, y, w, h, tx, ty, dz) in enumerate(((-1, -1, 1.9, 1.9, 3, -2, 0), (1, -1, 1.9, 1.9, -5, 3, .05), (-1, 1, 1.9, 1.9, 2, 4, .02), (1, 1, 1.9, 1.9, 6, 7, .1))): k = mark(); slab(-w / 2, w / 2, -h / 2, h / 2, -.2, .1, "dark", .02); t = top(.1); t.rect(-w / 2 + .06, w / 2 - .06, -h / 2 + .06, h / 2 - .06, .05, "paint2" if i % 3 else "gun", .15, .02); [t.strip((-.6 + .3 * j, -.6), (-.6 + .3 * j, .6), .07, .01, "tread", .003, .05) for j in range(5)]; C(-w / 2, w / 2, -h / 2, h / 2, -.2, .15); shift(k, mv(x, y, dz) @ rx(tx) @ ry(ty))
    root([(-2.4, .3, -.2), (-1.0, .1, .12), (.2, .05, .22), (1.2, .4, .3), (2.4, .2, -.1)], r, .17, 1, .4, n=7); moss([((r.uniform(-1.9, 1.9), r.uniform(-1.9, 1.9), .17), Z, .8) for _ in range(12)], r); [use("lfC", mv(x, y, 0) @ rz(a) @ Matrix.Scale(.7, 4)) for x, y, a in ((0, -.1, 0), (-.1, -1.7, 50), (1.9, 0, 120), (-1.95, .1, 200))]; P()
@item("jungle_overgrown")
def Jungle_Crate():
    """삼켜진 보급 상자 더미."""
    r = random.Random(16); k = mark(); hulk(-.9, .9, -.6, .6, 0, 1.2, .1); C(-.9, .9, -.6, .6, 0, 1.2); shift(k, rx(4) @ ry(-6)); k = mark(); hulk(-.6, .6, -.5, .5, 0, .9, .09, "orange"); C(-.6, .6, -.5, .5, 0, .9); shift(k, mv(.2, .05, 1.15) @ rz(20) @ rx(5)); [vine(q, r, .04, (0, -1, 0), .22) for q in (((-1.2, -.8, 0), (-.7, -.75, .7), (-.2, -.68, 1.25), (.3, -.62, 1.9), (.5, 0, 2.12)), ((1.2, -.7, 0), (.9, -.72, .6), (.5, -.72, 1.2), (.9, -.2, 1.8)))]; moss([((r.uniform(-.8, .8), r.uniform(-.5, .5), z), Z, .7) for z in (1.22,) for _ in range(5)] + [((r.uniform(-.2, .6), r.uniform(-.3, .3), 2.1), Z, .7) for _ in range(5)], r); [use("lfC", mv(x, y, 0) @ Matrix.Scale(s, 4)) for x, y, s in ((-1.1, -.9, .8), (1.2, -.6, .9), (.3, .9, 1.0))]; P()
def lay_jungle():
    W_ = [["Jungle_Wall_4m", -8, -4, 0], ["Jungle_Wall_4m", -4, -4, 0], ["Jungle_Gate", 0, -4, 0], ["Jungle_Wall_Broken", 4, -4, 0], ["Jungle_Wall_4m", 8, -4, 0], ["Jungle_Wall_4m", -10, 0, 0, -90], ["Jungle_Wall_Half", -10, 3, 0, -90]]
    return dict(base=W_ + [["Jungle_Floor", 0, 0, 0], ["Jungle_Floor", 4, 0, 0, 90], ["Jungle_Greenhouse", -2, 9, 0], ["Jungle_Tower", 14, 5, 0], ["Jungle_Crate", -6, 0, 0, 30]], row=[["Jungle_Wall_4m", -4, 0, 0], ["Jungle_Wall_Broken", 0, 0, 0], ["Jungle_Gate", 4, 0, 0]])
LAY["jungle_overgrown"] = lay_jungle
VIEW["jungle_overgrown"] = lambda put, out, kit: pics(put, out, kit, [("far", "base", (-14, -34, 2.2), (3, 2, 4.5), 26), ("air", "base", (-6, -22, 13), (3, 4, 3), 24), ("wall", "row", (-2, -8, 1.8), (0, 0, 1.5), 24), ("tower", "base", (27, -8, 3), (14, 5, 6), 22), ("deck", "base", (21, 1.2, 10.4), (14.8, 5, 8.6), 28), ("green", "base", (-12.5, 9.6, 1.8), (0, 9, 2.6), 17), ("lod2", "base", (-6, -22, 13), (3, 4, 3), 24, None, 0, 2), ("col", "base", (-6, -22, 13), (3, 4, 3), 24, None, 0, 9)], men=[(-.3, -5.6, 0), (4, -5.8, 0), (-6, 9, .02), (18.4, 1, 0)], sky=.75)
for k in (ONLY or list(KIT)):
    try: run(k)
    except Exception: print("G 실패", k); [print("G", l) for l in traceback.format_exc().splitlines()]
