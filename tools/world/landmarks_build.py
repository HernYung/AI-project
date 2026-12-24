"""지역 명소(갈래 landmarks). 멀리서 보고 찾아가는 큰 물건을 조각으로 만든다. 1 = 1m, 위 = +Z. 세트 하나 = 텍스처 하나.
사용: gb.sh landmarks_build.py 출력폴더 크기 [세트…]     크기 0 = 굽지 않고 점토 그림만. 끝난 세트(done.txt)는 건너뛴다
세트: wrecked_colony_ship rope_and_path (옛 구조물 넷은 STY-0007로 폐기)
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

# ==================== 1. 다른 개척함의 잔해 ====================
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


# ==================== 2. 길과 밧줄 ====================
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

for k in (ONLY or list(KIT)):
    try: run(k)
    except Exception: print("G 실패", k); [print("G", l) for l in traceback.format_exc().splitlines()]
