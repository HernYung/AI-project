"""군체 구조물: 알, 둥지, 교신 첨탑, 생체 포탑, 점막, 갑각 방벽, 둥지 안쪽 조각.
사용: bash gb.sh hive_build.py 출력폴더 단계(look|full|anim) [세트 이름…]   세트: egg nest spire turret creep wall inner
  look = 굽지 않은 재질 그림과 동작 그림, full = 굽기부터 FBX까지, anim = 구운 것으로 조립·동작·FBX만 다시.
짜임: 세트마다 Chunk(한 번만 굽는 조각)를 몇 개 만들고, put()이 그것을 돌리고 뒤집어 여러 번 써서 부품을 짠다. 같은 조각은 텍스처 자리를 나눠 쓴다.
좌표: 1 = 1m, 앞 +X, 위 +Z, 원점 = 땅에 닿는 가운데. 재질과 갑각판은 creature_kit, 동작 json은 motion_kit."""
import sys, os, inspect, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creature_kit as ck, motion_kit as mk
from creature_kit import *
A_ = sys.argv[sys.argv.index("--") + 1:]; ROOT, STEP, ONLY = A_[0], A_[1], A_[2:]
T = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))
Rz = lambda a: Matrix.Rotation(rad(a), 4, "Z")
Rot = lambda a, ax: Matrix.Rotation(rad(a), 4, V(ax))
Sc = lambda x, y=None, z=None: Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1))
about = lambda p, M: Matrix.Translation(V(p)) @ M @ Matrix.Translation(-V(p))
def pol(r, a, z=0.): return V((r * math.cos(rad(a)), r * math.sin(rad(a)), z))
def tang(a): return V((-math.sin(rad(a)), math.cos(rad(a)), 0))                       # 이 축으로 +로 돌리면 위 끝이 바깥(각도 a)으로 눕는다

# ====================================================== 재질 ======================================================
def k_mucus(s, base=(54, 20, 40), alt=(26, 9, 22), web=(112, 60, 78), rough=.26, u=1.):
    """점막: 짙은 자줏빛 막 위로 밝은 그물 핏줄이 돋고, 낮은 곳에 젖은 막이 고인다. 살(muscle)과 달리 결이 없다."""
    e, r, _ = s.cell(.11 * u, .8); e2 = s.cell(.035 * u, .9)[0]; big, mid, fine = s.noise(.22 * u, 5, dist=1.), s.noise(.04 * u, 5), s.noise(.005 * u, 4); v = s.ramp(e, .10, .0); v2 = s.ramp(e2, .07, .0); w = s.attr("web")
    col = s.mix(s.ramp(s.add(big, s.var(mid, .4)), .38, .62), lin(alt), lin(base)); col = s.mix(s.mul(s.clamp(s.add(w, s.mul(v, .45), s.mul(v2, .25))), .62), col, lin(web)); col = s.scale(col, s.add(1., s.var(fine, .45), s.var(mid, .5)))
    return col, s.add(rough, s.mul(w, .20), s.var(big, .34), s.var(fine, .12)), s.add(s.mul(v, .0020 * u), s.mul(v2, .0008 * u), s.var(mid, .0014 * u), s.var(fine, .0003 * u))
def k_sac(s, base=(158, 74, 82), alt=(96, 34, 62), vein=(58, 12, 34), rough=.22, u=1.):
    """얇게 늘어난 주머니: 속이 비치는 분홍 막, 가지 친 핏줄, 높은 곳이 팽팽하게 밝다."""
    e = s.cell(.12 * u, 1.)[0]; e2 = s.cell(.040 * u, 1.)[0]; big, mid, fine = s.noise(.25 * u, 4, dist=.8), s.noise(.05 * u, 5), s.noise(.006 * u, 4); v = s.clamp(s.add(s.ramp(e, .055, .0), s.mul(s.ramp(e2, .05, .0), s.ramp(big, .4, .6), .55)))
    col = s.mix(s.ramp(s.add(big, s.var(mid, .4)), .36, .64), lin(alt), lin(base)); col = s.mix(s.mul(s.ramp(s.attr("hgt"), .2, 1.1), .30), col, lin((206, 132, 116))); col = s.mix(s.mul(v, .72), col, lin(vein)); col = s.scale(col, s.add(1., s.var(fine, .25), s.var(mid, .35)))
    return col, s.add(rough, s.var(mid, .16), s.var(fine, .08)), s.add(s.mul(v, .0016 * u), s.var(mid, .0010 * u), s.var(fine, .0002 * u))
ck.KIND.update(mucus=k_mucus, sac=k_sac)
def materials(u, dz):
    """u = 살 무늬 배율. 갑각은 판 크기에 따라 shell(약 .3m) shell2(약 .8m) shell3(2m 넘음)."""
    MATS.clear(); d = ((104, 78, 62), .42)
    layers("body", [layer("muscle", base=(70, 23, 32), alt=(24, 9, 15), light=(134, 82, 74), rough=.30, u=u, patch=.3), layer("mucus", "creep", u=u), layer("sac", "sac", u=u), layer("flesh", "wet", base=(78, 18, 30), alt=(34, 7, 16), u=u)], dust=((92, 68, 58), .30), dust_z=(.0, dz * .5 + .01), edge=.22)
    for n, k, rb in (("shell", 1.3, 7), ("shell2", 3., 8), ("shell3", 6.5, 9)): layers(n, [layer("carapace", base=(116, 18, 25), alt=(50, 10, 17), edge=(186, 164, 128), rough=.46, wear=.95, u=k, ribs=rb, rim=.84)], dust=d, dust_z=(.0, dz + .01), cavity=.5, edge=.12)
    layers("lining", [layer("flesh", base=(122, 42, 54), alt=(66, 16, 34), u=u * 1.4)], edge=.2)
    layers("bone", [layer("horn", base=(164, 144, 112), tip=(206, 188, 152), rough=.50, u=u * 1.6)], dust=d, dust_z=(.0, dz + .01), cavity=.6, edge=.25)
ck.EMIT.update(EmitTeal=((110, 235, 215), 2.6), EmitViolet=((170, 110, 255), 3.0))

# ====================================================== 조각 ======================================================
RS = 1.
class Relief2(ck.Relief):
    """creature_kit의 붓을 큰 구조물에서도 쓴다: 가까운 뼈의 방향을 크기에 맞는 거리로 섞는다."""
    def __init__(s, o, body):
        s.o, s.P, s.N = o, getP(o), getN(o.data); Tg, _ = body.near(s.P); d = np.min(list(Tg.values()), 0); s.w = {k: np.exp(-np.maximum(v - d, 0) / (2.2 * o["h"])) for k, v in Tg.items()}; t = sum(s.w.values()); s.w = {k: v / t for k, v in s.w.items()}
        wt = np.zeros((len(s.P), 1), F32); ax = np.zeros_like(s.P); c = np.zeros_like(s.P)
        for _, a, b in BONES.values(): a, D = arr(a), arr(b) - arr(a); q = s.P - a; tt = np.clip(q @ D / (D @ D), 0, 1); e = np.exp(-np.linalg.norm(q - D * tt[:, None], axis=1) / (.15 * RS))[:, None] + 1e-9; wt += e; ax += e * unit(D); c += e * a
        s.axis = unit(ax); s.org = c / wt
ck.Relief = Relief2
CH, OBJ, ITEM, CUR = {}, {}, {}, None; CURSOR = 0.
def islands(bm, part=.04):
    """떨어져 나온 부스러기(전체 면의 4%보다 작은 섬)를 지운다."""
    seen, bad, n = set(), [], len(bm.faces)
    for f in bm.faces:
        if f in seen: continue
        L, st = [], [f]; seen.add(f)
        while st:
            x = st.pop(); L.append(x)
            for e in x.edges:
                for y in e.link_faces:
                    if y not in seen: seen.add(y); st.append(y)
        if len(L) < n * part: bad += L
    if bad: bmesh.ops.delete(bm, geom=bad, context="FACES")
class Chunk:
    """한 번 굽는 조각. with Chunk(이름, 삼각형, h, q) as c: c.b.tube(...); 갑각판. q = 살결의 크기(m), bones = 결의 방향 [(점, 점)…], trim = 저해상도에서 지울 면(가운데, 방향) → bool, big = 텍스처 자리 배율."""
    def __init__(s, name, tris=0, h=.01, q=.1, bones=(((0, 0, 0), (0, 0, 1)),), trim=None, big=1.): s.name, s.tris, s.q, s.bones, s.trim, s.big = name, tris, q, bones, trim, big; s.b = Body(h); s.extra = None
    def __enter__(s):
        global CUR; CUR = s.name; s.n0 = len(PARTS); return s
    def __exit__(s, e, *_):
        global CURSOR, RS
        if e: return False
        hi = low = None; P0 = PARTS[s.n0:]
        if s.b.ops:
            BONES.clear(); BONES.update({f"{s.name}_{chr(97 + i)}": (None, V(a), V(b)) for i, (a, b) in enumerate(s.bones)}); RS = s.q / .1; q = s.q; mem_ = {}
            def ridge(R):
                if "r" not in mem_: mem_["r"] = (1 - R.cells(q * 1.7, 3)[0]) ** 3 * (.5 + .5 * sm(-.5, .4, R.fbm(q * 5, 2, 8)))
                return mem_["r"]
            def f(R):
                w = lambda k: R.w.get(k, 0.); d = w("flesh") * (q * .17 * R.fiber(q * .55, 12, 3, 2) + q * .10 * R.fbm(q * 2.5, 2, 5)) + w("creep") * (q * .20 * ridge(R) + q * .16 * R.fbm(q * 3, 3, 6)) + w("sac") * (q * .07 * ridge(R) + q * .05 * R.fbm(q * 4, 2, 7)) + w("wet") * q * .12 * R.fiber(q * .8, 5, 2, 4, True)
                return d + (s.extra(R) if s.extra else 0.)
            hi = s.b.mesh(name="Hi_" + s.name); sculpt(hi, s.b, f, lambda R: dict(fib=sm(-.7, .8, R.fiber(q * .55, 12, 3, 2)), web=ridge(R))); low = lowpoly(hi, s.tris); low.name = "Lo_" + s.name
            if s.trim: bm = bmesh.new(); bm.from_mesh(low.data); bmesh.ops.delete(bm, geom=[x for x in bm.faces if s.trim(x.calc_center_median(), x.normal)], context="FACES"); islands(bm); bm.to_mesh(low.data); bm.free()
            n = list(BONES); p = getP(low); D = np.stack([ck.seg_dist(p, BONES[b][1], BONES[b][2]) for b in n], 1); X = np.eye(len(n), dtype=F32)[D.argmin(1)]; ck.uv_body(low, s.b, X, n); low.vertex_groups.new(name=s.name).add(list(range(len(p))), 1., "REPLACE")
        L = [o for o in (hi, low) if o] + P0; pts = np.concatenate([getP(o) for o in L]); lo, hi_ = pts.min(0), pts.max(0); w = float(hi_[0] - lo[0]); gap = .4 + .2 * float((hi_ - lo).max()); off = V((CURSOR - float(lo[0]) + gap, 0, 0)); CURSOR += w + gap
        for o in L: o.data.transform(Matrix.Translation(off)); o.hide_render = True
        CH[s.name] = dict(off=off, hi=hi, low=low, parts=P0, big=s.big); log("조각", s.name, "살", len(low.data.polygons) if low else 0, "판·뼈", sum(len(tris(o.data)) for o in P0), "크기", (hi_ - lo).round(2)); return False

def S(rows, t=.02, **kw): return ck.shell(rows, CUR, t, **kw)
PROF = ((0, .62), (.28, 1.), (.62, .88), (.88, .48), (1, .09))
def leaf(p, u, n, L, W, R=None, prof=PROF, bow=.05, curl=.0, side=0., t=None, mat="shell2", **kw):
    """잎 모양 갑각: 뿌리 p에서 u 방향으로 길이 L, 가장 넓은 반폭 W, 바깥 n. bow = 가운데가 부푸는 비율, curl = 끝이 바깥으로 말리는 비율, side = 끝이 옆으로 휘는 비율."""
    p, u, n = V(p), V(u).normalized(), V(n); n = (n - u * n.dot(u)).normalized(); v = n.cross(u); R = R or W * 1.45; rows = []
    for a, w in prof: rows.append((p + u * L * a + n * L * (bow * math.sin(math.pi * a) + curl * a * a) + v * L * side * a * a, (n - u * (bow * math.pi * math.cos(math.pi * a) + 2 * curl * a)).normalized(), W * w, max(R * (.35 + .65 * w), W * w / 1.35)))
    return S(rows, t or L * .028, mat=mat, **kw)
def along(prof, W, ang=0., t=.03, mat="shell2", **kw):
    """세로 곡선을 따라가는 갑각. prof = [(r, z, 반폭 배율, 휜 반지름)…], ang = 보는 각도. 바깥 방향은 곡선에서 잰다."""
    q = [V((r, 0, z)) for r, z, *_ in prof]; rows = []; M = Rz(ang).to_3x3()
    for i, (r, z, w, R) in enumerate(prof): d = (q[min(i + 1, len(q) - 1)] - q[max(i - 1, 0)]).normalized(); rows.append((M @ q[i], M @ V((d.z, 0, -d.x)), W * w, R))
    return S(rows, t, mat=mat, **kw)
def bone(pts, r, sides=8, n=3, flat=1., up=(0, 0, 1), ridge=0.): return ck.horn(pts, r, CUR, "bone", sides, n, flat, up, False, ridge)
def vein(sh, a0=-.7, a1=.75, c=(0, 0, 0), w=.012, mat="EmitTeal", both=False, n=14, seed=1): ck.glow_vein(sh, a0, a1, c, w, mat, both, n, w * .22, seed)
def lined(sh):
    """inner=True로 만든 판의 안쪽 면을 속살로."""
    me = sh.o.data; k = len(me.vertices) // 2; me.materials.append(bpy.data.materials.get("lining") or bpy.data.materials.new("lining"))
    for p in me.polygons:
        if min(p.vertices) >= k: p.material_index = 1
    return sh
def orb(c, r, mat, seg=14, s=(1, 1, 1)):
    c, m = V(c), seg // 2; P = [c + V((0, 0, r * s[2]))]
    for i in range(1, m): th = math.pi * i / m; P += [c + V((s[0] * math.sin(th) * math.cos(TAU * k / seg), s[1] * math.sin(th) * math.sin(TAU * k / seg), s[2] * math.cos(th))) * r for k in range(seg)]
    P.append(c - V((0, 0, r * s[2]))); e = len(P) - 1; g = lambda i, k: 1 + (i - 1) * seg + k % seg; F = [(0, g(1, k), g(1, k + 1)) for k in range(seg)] + [(g(i, k), g(i + 1, k), g(i + 1, k + 1), g(i, k + 1)) for i in range(1, m - 1) for k in range(seg)] + [(g(m - 1, k), e, g(m - 1, k + 1)) for k in range(seg)]
    return ck._part(obj("orb", P, F, mat), CUR)
def spot(p, n, r, mat="EmitTeal", k=8, long=1., up=None):
    """살이나 주머니에 박힌 빛점(가운데가 솟은 원판)."""
    p, n = V(p), V(n).normalized(); e = V(up) if up else V((0, 0, 1)) if abs(n.z) < .9 else V((1, 0, 0)); e = (e - n * e.dot(n)).normalized(); f = n.cross(e); P = [p + n * r * .45] + [p - n * r * .3 + e * math.cos(TAU * j / k) * r * long + f * math.sin(TAU * j / k) * r for j in range(k)]
    return ck._part(ck._face(obj("spot", P, [(0, 1 + j, 1 + (j + 1) % k) for j in range(k)], mat), [tuple(n)] * len(P)), CUR)
def snap(sh, keep):
    """inner=True로 만든 판을 부러뜨린다. keep(점들) → 남길 점. 깨진 자리의 두께를 이어 붙인다."""
    o = sh.o; me = o.data; P = getP(o); k = len(P) // 2; K = keep(P[:k]); ok = np.concatenate([K, K]); G = [f for f in (tuple(p.vertices) for p in me.polygons) if all(ok[i] for i in f)]; top = [f for f in G if max(f) < k]; E = {(f[i], f[(i + 1) % len(f)]) for f in top for i in range(len(f))}; had = {frozenset(e) for f in G if max(f) >= k > min(f) for e in zip(f, f[1:] + f[:1])}
    G += [(b, a, a + k, b + k) for a, b in E if (b, a) not in E and frozenset((a, b)) not in had]; at = {}
    for a in me.attributes:
        if a.data_type == "FLOAT" and a.domain == "POINT": x = np.empty(len(P), F32); a.data.foreach_get("value", x); at[a.name] = x
    use = np.unique(np.array([i for f in G for i in f])); new = {int(j): i for i, j in enumerate(use)}; m = me.materials[0]; q = bpy.data.meshes.new("snap"); q.from_pydata([tuple(P[j]) for j in use], [], [tuple(new[i] for i in f) for f in G]); q.materials.append(m); q.polygons.foreach_set("use_smooth", [True] * len(q.polygons)); PARTS.remove(o); bpy.data.objects.remove(o); q = bpy.data.objects.new("shell", q); bpy.context.scene.collection.objects.link(q)
    for n, x in at.items(): setA(q, n, x[use])
    sh.o = ck._part(q, CUR); return sh
# ====================================================== 짜 맞추기 ======================================================
def put(name, chunks, at=(0, 0, 0), parent=None, item=None):
    """부품. chunks = [(조각, 놓는 행렬)…](물건 좌표), at = 회전 중심."""
    OBJ[name] = dict(ch=chunks, at=V(at), parent=parent, item=item)
def item_off(o): return V((*ITEM[o["item"]], 0)) if o["item"] in ITEM else V((0, 0, 0))
def show_hi():
    """굽지 않은 고해상도 조각을 제자리에 늘어놓은 것(그림용)."""
    L = []
    for n, o in OBJ.items():
        for c, M in o["ch"]:
            d = CH[c]
            for x in ([d["hi"]] if d["hi"] else []) + d["parts"]: q = bpy.data.objects.new("pv_" + n, x.data); bpy.context.scene.collection.objects.link(q); q.matrix_world = Matrix.Translation(item_off(o)) @ M @ Matrix.Translation(-d["off"]); L.append(q)
    return L
def source(baked):
    """조각 이름 → 그물 목록(조각 좌표)."""
    if not baked: return {c: [(o.data, d["off"]) for o in ([d["low"]] if d["low"] else []) + d["parts"]] for c, d in CH.items()}
    M = bpy.data.objects["Mesh"]; R = {}
    for c, f in json.loads(bpy.context.scene["off"]).items():
        gi = M.vertex_groups[c].index; bm = bmesh.new(); bm.from_mesh(M.data); dl = bm.verts.layers.deform.verify(); bmesh.ops.delete(bm, geom=[v for v in bm.verts if gi not in v[dl]], context="VERTS"); me = M.data.copy(); bm.to_mesh(me); bm.free(); R[c] = [(me, V(f))]
    return R
def assemble(baked):
    """부품 물체를 만든다. 돌려주는 것: {이름: 물체}."""
    src = source(baked); O = {}
    for n, o in OBJ.items():
        L = []
        for c, M in o["ch"]:
            for me, off in src[c]:
                q = me.copy(); X = Matrix.Translation(-o["at"]) @ M @ Matrix.Translation(-off); q.transform(X)
                if X.determinant() < 0: q.flip_normals()
                x = bpy.data.objects.new("a", q); bpy.context.scene.collection.objects.link(x); x.vertex_groups.clear(); L.append(x)
        pick(L)
        if len(L) > 1: bpy.ops.object.join()
        x = bpy.context.object; x.name = x.data.name = n; pick(x); bpy.ops.object.material_slot_remove_unused(); O[n] = x
    if baked: bpy.data.objects.remove(bpy.data.objects["Mesh"])
    for n, o in OBJ.items():
        if o["parent"]: O[n].parent = O[o["parent"]]; O[n].matrix_parent_inverse.identity(); O[n].location = o["at"] - OBJ[o["parent"]]["at"]
        else: O[n].location = o["at"] + item_off(o)
    bpy.context.view_layer.update(); return O
def finish_set(name, size, ex):
    """creature_kit.finish와 같은 일을 조각 묶음에 한다. 조각 이름을 정점 묶음으로 남겨 구운 뒤 다시 가른다."""
    P = PARTS[:]; PARTS.clear(); ck.gpu(6)
    for o in bpy.data.objects: o.hide_render = False
    for o in P: pick(o); o.data.uv_layers.new(name="UVMap"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    def one(L, n):
        if not L: return None
        pick(L)
        if len(L) > 1: bpy.ops.object.join()
        q = bpy.context.object; q.name = q.data.name = n; return q
    emit = lambda o: o.data.materials[0].name in EMIT; E, H = [o for o in P if emit(o)], [o for o in P if not emit(o)]; one(E, "Glow"); PT = one(H, "Parts"); one([d["hi"] for d in CH.values() if d["hi"]], "High"); LOW = one([d["low"] for d in CH.values() if d["low"]], "Low"); A = [o for o in (LOW, PT) if o]
    pick(A); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
    for o in A:
        k = np.array([CH[g.name]["big"] for g in o.vertex_groups], F32); vk = np.array([k[v.groups[0].group] for v in o.data.vertices], F32); li = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get("vertex_index", li); uv = np.empty(len(li) * 2, F32); u = o.data.uv_layers[0].uv; u.foreach_get("vector", uv); u.foreach_set("vector", (uv.reshape(-1, 2) * vk[li][:, None]).ravel())
    pick(A); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=.0012); bpy.ops.object.mode_set(mode="OBJECT"); [ck.stretch(o) for o in A]
    s = bpy.context.scene; s["bones"] = "{}"; s["cname"] = name; s["ex"] = ex; s["off"] = json.dumps({c: list(d["off"]) for c, d in CH.items()}); s["mats"] = json.dumps(dict(MATS=MATS, EMIT=EMIT, AOS=AOS), default=float); LOW.data.materials.clear(); bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=f"{ck.OUT}/{name}_stage.blend", compress=True, copy=True); json.dump(dict(key=ck.KEY, size=size, done=[]), open(f"{ck.OUT}/{name}_stage.json", "w")); ck.mem("굽기 앞까지"); ck._bake(size)
MARK = []
def export(fn, O): pick(list(O.values()) + MARK); bpy.ops.export_scene.fbx(filepath=f"{ck.OUT}/{fn}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
def lods(name, O, ratios):
    """빛은 그대로 두고 나머지를 줄인 사본을 {이름}_LOD1.fbx…로 따로 쓴다. 부품 이름과 계층이 같아 같은 동작을 쓸 수 있다."""
    keep = {n: o.data for n, o in O.items()}
    for i, r in enumerate(ratios, 1):
        tot = 0
        for n, o in O.items():
            o.data = keep[n].copy(); pick(o); em = {v for p in o.data.polygons if o.data.materials[p.material_index].name in EMIT for v in p.vertices}; o.vertex_groups.new(name="d").add([v for v in range(len(o.data.vertices)) if v not in em], 1., "REPLACE"); m = o.modifiers.new("d", "DECIMATE"); m.ratio = r; m.vertex_group = "d"; bpy.ops.object.modifier_apply(modifier="d"); o.vertex_groups.clear(); tot += len(tris(o.data))
        export(f"{name}_LOD{i}", O); log("LOD", i, "삼각형", tot); ck.gpu(24); c, R = ck.stage(list(O.values())); shot(f"lod{i}", c, (1, -.42, .16), R * 4.3, (700, 1000))
        for n, o in O.items(): q = o.data; o.data = keep[n]; bpy.data.meshes.remove(q)
# ---------- 동작 ----------
TAU = 2 * math.pi
def smooth(a, b, t): return float(sm(a, b, t))
def fall(t, a, b, bounce=.05):
    """a에서 넘어지기 시작해 b에 땅을 치고 조금 튄다. 0 → 1."""
    if t <= a: return 0.
    q = (t - a) / (b - a); return q ** 2.3 if q < 1 else 1 - bounce * abs(math.sin(math.pi * min((q - 1) / .35, 1)))
def tr(L, n=24, rot=None, pos=None, scale=None):
    """함수를 n칸으로 재서 고른 빠르기의 열쇠로. rot(t) → [(각도, 축)…](차례로 곱한다)."""
    ts = [L * i / n for i in range(n + 1)]; q = dict(ease="linear"); r = lambda v: tuple(round(float(x), 5) for x in v)
    if rot:
        K, e0 = [], None
        for t in ts:
            M = Matrix.Identity(4)
            for a, ax in rot(t): M = M @ Rot(a, ax)
            e0 = M.to_euler("XYZ", e0) if e0 else M.to_euler("XYZ"); K.append((round(t, 4), r(math.degrees(v) for v in e0)))
        q["rot"] = K
    if pos: q["pos"] = [(round(t, 4), r(pos(t))) for t in ts]
    if scale: q["scale"] = [(round(t, 4), r((v,) * 3 if np.isscalar(v) else v)) for t in ts for v in [scale(t)]]
    return q
def clip_(M, name, L, tracks, loop=False, ev=()): M[name] = dict(length=L, loop=loop, tracks=tracks, events=list(ev))
def film_(M, clip, only, times, frm, res=(520, 520), zoom=1.):
    """그 물건만, 정한 순간들을 그린다. 카메라는 움직임 전체가 들어오게 잡는다."""
    L = [bpy.data.objects[n] for n in only]; rest = {}; lo, hi = [], []; [setattr(o, "hide_render", o not in L) for o in bpy.data.objects if o.type == "MESH"]
    for t in times: mk.pose(M, clip, t, rest); bpy.context.view_layer.update(); p = np.array([o.matrix_world @ V(c) for o in L for c in o.bound_box]); lo.append(p.min(0)); hi.append(p.max(0))
    lo, hi = np.min(lo, 0), np.max(hi, 0); mk.pose(M, None, 0, rest); ck.gpu(16); ck.stage(L); c = V((lo + hi) / 2); R = float(np.linalg.norm(hi - lo)) / 2
    for i, t in enumerate(times): mk.pose(M, clip, t, rest); bpy.context.view_layer.update(); shot(f"film_{clip}_{i}", c, frm, R * 3.9 / zoom, res)
    mk.pose(M, None, 0, rest)

#SETS ====================================================== 알주머니 1.2m ======================================================
def egg():
    materials(1., .5)
    with Chunk("Foot", 1080, .006, .09, trim=lambda c, n: c.z < -.02) as c:
        b = c.b; b.ball((0, 0, .10), (.33, .33, .17), .05, tag="flesh"); b.ball((0, 0, -.02), (.56, .56, .075), .06, tag="creep"); b.cut_ball((0, 0, .36), (.26, .26, .20), .03, tag="wet")
        for k in range(7): a = k * 360 / 7 + (k % 3) * 5; b.tube([pol(.24, a, .13), pol(.42, a + 7, .07), pol(.60, a + 16, .02), pol(.76, a + 21 + 6 * (k % 2), -.03)], (.075, .056, .036, .016), .05, tag="flesh" if k % 2 else "creep")
        for k in range(6): a = k * 60 + 30; leaf(pol(.335, a, .03), pol(.30, a, 1), pol(1, a, 0), .30 + .05 * (k % 2), .14, curl=.22, bow=.02, t=.014, mat="shell", nu=8, nv=5)
    with Chunk("Sac", 560, .006, .10) as c:
        c.b.ball((0, 0, .60), (.265, .265, .40), .03, tag="sac"); [c.b.ball(pol(.13, a, z), (.17, .17, .22), .05, tag="sac") for a, z in ((20, .46), (140, .72), (250, .55))]
        for i in range(15): a, z = 137.5 * i, .40 + .030 * i; spot(pol(.262 * (1 - ((z - .6) / .44) ** 2) ** .5 + .020, a, z), pol(1, a, (z - .6)), .013 - .0004 * i, "EmitTeal", 6, 1.3)       # 감아 오르는 작은 빛점(둘만 보여 눈이 되지 않게)
    for n, w, k, seed in (("PetalA", 1., 1., 1), ("PetalB", .86, .93, 4)):
        with Chunk(n) as c:
            s = lined(along([(.27 * k, .13, .50, .30), (.385 * k, .36, 1., .40), (.375 * k, .66, .98, .39), (.245 * k, .95, .62, .28), (.10 * k, 1.12, .28, .17), (.02 * k, 1.20, .08, .10)], .335 * w, t=.020, mat="shell", inner=True, nu=12, nv=8, keel=.014)); vein(s, -.55, .55, (.40, -.02, .10), .0055, both=True, seed=seed)
            bone([(.262 * k, 0, .12), (.40 * k, 0, .30), (.423 * k, 0, .52)], (.030, .022, .006), 6, 3)
    with Chunk("Rag", 620, .006, .08) as c:
        b = c.b; b.ball((0, 0, .30), (.25, .24, .20), .02, tag="sac"); b.cut_ball((.02, 0, .40), (.225, .215, .22), .02, tag="wet"); [b.cut_ball(pol(.22, a, .48), (.10, .07, .16), .02, tag="wet") for a in (20, 95, 160, 235, 300)]
        for a in (60, 130, 200, 268, 340): b.tube([pol(.23, a, .38), pol(.30, a + 6, .43), pol(.36, a + 12, .33), pol(.37, a + 14, .20)], (.035, .028, .018, .008), .03, tag="sac")
    P = [("PetalA", 0), ("PetalB", 60), ("PetalA", 120), ("PetalB", 180), ("PetalA", 240), ("PetalB", 300)]; hinge = lambda a: pol(.27, a, .14)
    put("hive_egg", [("Foot", T())], item="hive_egg"); put("Egg_Sac", [("Sac", T())], (0, 0, .2), "hive_egg", "hive_egg"); [put(f"Egg_Petal_{i + 1}", [(c, Rz(a))], hinge(a), "hive_egg", "hive_egg") for i, (c, a) in enumerate(P)]
    put("hive_egg_husk", [("Foot", Rz(25)), ("Rag", T())] + [(c, about(hinge(a), Rot(q, tang(a)) @ Rot(r, pol(1, a))) @ Rz(a)) for (c, a), q, r in zip(P, (88, 60, 104, 78, 0, 96), (4, -8, 6, 10, 0, -5)) if q], item="hive_egg_husk"); ITEM.update(hive_egg=(0, 0), hive_egg_husk=(0, 2.6))
def egg_move():
    M = {}; Q = [(i, i * 60) for i in range(6)]; L = 3.2; br = lambda t, o=0.: .5 - .5 * math.cos(TAU * (t / L - o))
    clip_(M, "Idle", L, {"Egg_Sac": tr(L, 16, scale=lambda t: (1 + .035 * br(t), 1 + .035 * br(t), 1 + .02 * br(t, .06))), **{f"Egg_Petal_{i + 1}": tr(L, 16, rot=lambda t, a=a, i=i: [((1.2 if i % 2 else 2.2) * br(t, .05 + .03 * i), tang(a))]) for i, a in Q}}, True)
    def op(t, i):
        d = .30 + (.0 if i % 2 == 0 else .16) + .025 * ((i * 5) % 6); q = smooth(d, d + .62, t); e = max(0, t - d - .62); return (92 if i % 2 == 0 else 74) * (q + .07 * math.sin(e * 15) * math.exp(-e * 6)) + 2.5 * math.sin(t * 46) * smooth(0, .1, t) * (1 - smooth(.22, .4, t))
    def sac(t): g, d = smooth(.1, .6, t) * (1 - smooth(.75, 1.1, t)), smooth(.78, 1.35, t); return 1 + .10 * g + .16 * d, 1 + .10 * g + .13 * d, 1 + .07 * g - .72 * d
    clip_(M, "Open", 1.7, {"Egg_Sac": tr(1.7, 26, scale=sac), **{f"Egg_Petal_{i + 1}": tr(1.7, 34, rot=lambda t, a=a, i=i: [(op(t, i), tang(a))]) for i, a in Q}}, ev=[(.30, "steam"), (.80, "thud")]); return M
EGG = dict(name="hive_egg", make=egg, move=egg_move, size=2048, ex=.022, marks={"Fx": ((0, 0, .6), "hive_egg"), "Out": ((.9, 0, 0), "hive_egg")}, look=[("near", (0, 1.3, .55), (1, -.55, .35), 1.5), ("top", (0, 1.3, .3), (.5, -.3, 1), 1.6)],
    film=[("Open", ["hive_egg", "Egg_Sac"] + [f"Egg_Petal_{i}" for i in range(1, 7)], (0, .55, .85, 1.7), (1, -.6, .45))])

# ====================================================== 산란 둥지 6m ======================================================
def nest():
    materials(3.2, 1.6); RB = [(3.05, 0), (3.0, .9), (2.66, 2.1), (2.08, 3.3), (1.50, 4.3), (1.26, 5.1), (1.42, 5.75), (1.74, 6.15)]
    with Chunk("Rib", 700, .014, .22, [((3, 0, 0), (2.4, 0, 2.8)), ((2.4, 0, 2.8), (1.3, 0, 5.2))]) as c:
        b = c.b; b.tube([V((r - .16, 0, z)) for r, z in [(3.1, -.15)] + RB[1:]], [(.42, .36), (.34, .33), (.31, .30), (.26, .26), (.21, .22), (.16, .17), (.11, .12), (.05, .05)], .1, tag="flesh")
        for e in (-1, 1): b.tube([(2.95, 0, .55), (3.15, .34 * e, .28), (3.42, .66 * e, .06), (3.6, .84 * e, -.12)], (.24, .19, .12, .05), .10, tag="flesh"); b.tube([(2.7, 0, 1.5), (2.55, .34 * e, .9), (2.6, .62 * e, .3), (2.7, .85 * e, -.1)], (.14, .15, .13, .10), .10, tag="flesh"); bone([(3.36, .60 * e, .13), (3.62, .84 * e, .13), (3.84, 1.0 * e, -.05)], (.10, .075, .012), 6, 3)
        bone([V((r + (.13 if 0 < i < 6 else .02), 0, z)) for i, (r, z) in enumerate(RB)] + [(2.0, 0, 6.32)], (.09, .11, .10, .10, .09, .08, .075, .06, .01), 7, 2, ridge=.10)
        for i, (z, L, W) in enumerate([(.62, 1.05, .46), (1.42, 1.22, .52), (2.24, 1.20, .47), (3.02, 1.05, .41), (3.74, .92, .33), (4.42, .82, .26)]):   # 끝이 아래를 보는 기와: 위 판이 아래 판을 덮는다
            z1, z0 = z + L * .72, max(.12, z - L * .28); r = np.interp([z1, z0], [q[1] for q in RB], [q[0] for q in RB]); p1, p0 = V((r[0] + .12, 0, z1)), V((r[1] + .20, 0, z0)); u = p0 - p1; s = leaf(p1, u, (1, 0, .4), u.length, W, bow=.09, curl=.10, t=.040, mat="shell2", nu=9 if i > 3 else 8, nv=5)
            if i in (1, 3): vein(s, -.5, .7, (.36, .05, .06), .016, both=True, seed=i)
    with Chunk("Skirt", 1500, .02, .26, trim=lambda c, n: c.z < -.06) as c:
        c.b.ball((0, 0, -.12), (3.7, 3.6, .34), .3, tag="creep")
        for k in range(12): a = k * 30 + 9 * math.sin(k * 2.4); c.b.tube([pol(2.0, a, .45), pol(2.8, a + 4, .22), pol(3.6, a + 10, .04), pol(4.15 + .25 * math.sin(k * 1.7), a + 15, -.10)], (.28, .22, .14, .06), .2, tag="creep")
    with Chunk("Mound", 2200, .018, .26, trim=lambda c, n: c.z < -.02) as c:
        b = c.b; b.ball((0, 0, 1.0), (2.25, 2.25, 1.75), .3, tag="flesh"); b.tube([(0, 0, 1.6), (0, 0, 2.8), (.03, 0, 3.8), (0, 0, 4.6), (0, 0, 5.0)], (1.75, 1.25, .92, .84, .98), .3, tag="flesh"); b.cut_tube([(0, 0, 3.7), (0, 0, 4.5), (0, 0, 5.4)], (.30, .56, .86), .10, tag="wet")
        for k in range(6): a = k * 60 + 30; b.tube([pol(1.95, a, 1.9), pol(1.36, a + 10, 2.9), pol(1.0, a + 22, 3.8), pol(.93, a + 34, 4.7)], (.22, .19, .15, .10), .07, tag="flesh")         # 굴뚝을 감아 오르는 힘살
        for k in range(6): a = k * 60; spot(pol(.66, a, 4.62), pol(-1, a, .8), .07, "EmitViolet", 8, 1.8)
    with Chunk("Mouth", 850, .012, .18, [((1.5, 0, .9), (3, 0, .9))]) as c:
        b = c.b; A3 = np.linspace(0, TAU, 13); b.ball((2.05, 0, 1.0), (.62, .92, 1.05), .1, tag="flesh"); b.tube([(2.48 - .30 * math.sin(a), .66 * math.cos(a), .98 + .80 * math.sin(a)) for a in A3], [.21 + .03 * math.sin(3 * a) for a in A3], .07, up=(1, 0, 0), tag="flesh"); b.tube([(2.45, -.75, .12), (2.85, 0, .02), (2.45, .75, .12)], (.2, .26, .2), .15, tag="creep")
        b.cut_tube([(1.75, 0, .95), (2.2, 0, .95), (2.8, 0, .95)], [(.34, .44), (.47, .58), (.52, .66)], .10, tag="wet"); spot((1.80, 0, .98), (1, 0, 0), .24, "EmitViolet", 12, 1.35)
        for a, L in ((90, .52), (52, .44), (128, .44), (14, .36), (166, .36), (-24, .32), (204, .32)): ca, sa = math.cos(rad(a)), math.sin(rad(a)); q = V((2.56 - .30 * sa, .60 * ca, .98 + .72 * sa)); bone([q, q + V((.16, -.12 * ca, -.14 * sa)), q + V((.18, -L * .7 * ca, -L * .8 * sa))], (.065, .05, .008), 6, 3)
        s = lined(leaf((1.72, 0, 2.28), (1, 0, -.42), (.45, 0, 1), 1.32, .72, bow=.13, curl=-.03, t=.05, nu=14, nv=6, keel=.03, inner=True)); vein(s, -.5, .72, (.42, .05, .05), .018, both=True)
        for e in (-1, 1): leaf((1.98, .98 * e, .30), (.18, .02 * e, 1), (.55, e, .1), 1.45, .34, bow=.10, curl=.02, side=.14 * e, t=.04, nu=9, nv=5)
    with Chunk("Sac", 760, .014, .28) as c:
        b = c.b; b.ball((1.95, 0, 1.55), (.92, 1.02, 1.28), .1, (0, -14, 0), tag="sac"); b.ball((2.35, .52, .75), (.52, .55, .62), .12, tag="sac"); b.ball((2.30, -.56, .62), (.46, .48, .52), .12, tag="sac"); b.ball((1.72, .10, 2.65), (.55, .62, .58), .12, tag="sac")
        for y in (-.42, .0, .44): b.cut_tube([(3.1, y * 1.5, .3), (3.05, y * 1.25, 1.5), (2.35, y, 2.8), (1.6, y * .7, 3.3)], (.10, .10, .10, .08), .20, tag="flesh")
        for y, z in ((.24, 1.95), (-.20, 1.45), (.20, 1.05), (-.22, 2.2), (.62, 1.5), (-.62, 1.2)): x = 1.95 + .92 * max(.05, 1 - (y / 1.02) ** 2 - ((z - 1.55) / 1.28) ** 2) ** .5 + (1.55 - z) * .12; spot((x - .02, y, z), (1, y * .8, (z - 1.5) * .6), .055, "EmitTeal", 8, 1.6)
    with Chunk("CrownLeaf") as c: s = lined(leaf((.80, 0, 4.42), (.34, 0, 1), (1, 0, -.2), 1.42, .46, bow=.07, curl=.20, t=.04, inner=True, nu=12, nv=6, keel=.03)); vein(s, -.35, .7, (.0, .0, .0), .020)
    N = "hive_nest"; put(N, [("Skirt", T())]); put("Mound", [("Mound", T())], (0, 0, 0), N)
    for k in range(6): put(f"Rib_{k + 1}", [("Rib", Rz(60 * k + (2, -3, 1, 3, -2, 0)[k]) @ Sc(1, 1 if k % 2 else -1, (1, .95, 1.03, .97, 1, .93)[k]))], pol(3.05, 60 * k, 0), N); put(f"Crown_{k + 1}", [("CrownLeaf", Rz(30 + 60 * k) @ Sc(1, 1, (1, .9)[k % 2]))], pol(.80, 30 + 60 * k, 4.42), "Mound")
    for k in range(3): put(f"Mouth_{k + 1}", [("Mouth", Rz(30 + 120 * k))], pol(2.0, 30 + 120 * k, .9), "Mound"); put(f"Sac_{k + 1}", [("Sac", Rz(90 + 120 * k) @ Sc(1, (1, -1, 1)[k], (1, .94, 1.05)[k]))], pol(1.55, 90 + 120 * k, .5), N)
def nest_move():
    M = {}; L = 4.; br = lambda t, o: .5 - .5 * math.cos(TAU * (t / L - o)); K3, K6 = range(3), range(6)
    clip_(M, "Idle", L, {**{f"Sac_{k + 1}": tr(L, 20, scale=lambda t, k=k: (1 + .09 * br(t, k / 3), 1 + .07 * br(t, k / 3), 1 + .045 * br(t, k / 3 + .06))) for k in K3}, **{f"Mouth_{k + 1}": tr(L, 20, scale=lambda t, k=k: (1 + .02 * br(t, k / 3 + .3), 1 + .035 * br(t, k / 3 + .3), 1 + .02 * br(t, k / 3 + .4))) for k in K3}, **{f"Crown_{k + 1}": tr(L, 20, rot=lambda t, k=k: [(11 * br(t, .10 + .05 * (k % 3)), tang(30 + 60 * k))]) for k in K6}}, True, [(1.9, "steam")])
    B = 3.6; sink = lambda t: 1 - .02 * smooth(0, .3, t) - .60 * smooth(.7, 2.6, t); FA = ((101, .8, 2.0), (34, .9, 1.9), (99, 1.25, 2.5), (103, .55, 1.75), (22, 1.1, 2.0), (97, 1.0, 2.3))
    def pop(t, k): t -= .15 * k; g, d = smooth(.1, .5, t) * (1 - smooth(.55, .7, t)), smooth(.55, 1.0, t); return 1 + .22 * g + .12 * d, 1 + .18 * g + .22 * d, 1 + .16 * g - .74 * d
    clip_(M, "Break", B, {"Mound": tr(B, 36, scale=lambda t: (1 + .16 * (1 - sink(t)), 1 + .13 * (1 - sink(t)), sink(t))), **{f"Sac_{k + 1}": tr(B, 40, scale=lambda t, k=k: pop(t, k)) for k in K3}, **{f"Crown_{k + 1}": tr(B, 36, rot=lambda t, k=k: [((70 + 18 * (k % 3)) * fall(t, .9 + .1 * k, 2.1 + .1 * k), tang(30 + 60 * k))]) for k in K6},
        **{f"Rib_{k + 1}": tr(B, 44, rot=lambda t, g=g, a=a, b=b, k=k: [(g * fall(t, a, b), tang(60 * k)), (8 * (-1) ** k * fall(t, a, b), pol(1, 60 * k))]) for k, (g, a, b) in enumerate(FA)}}, ev=[(.55, "steam"), (.85, "steam"), (1.75, "thud"), (2.0, "thud"), (2.5, "thud")]); return M
NEST = dict(name="hive_nest", make=nest, move=nest_move, size=4096, ex=.055, marks={"Fx": ((0, 0, 4.6), "Mound"), "Out": (pol(3.8, 30), "hive_nest"), "Chest": ((0, 0, 2.2), "Mound")}, look=[("near", pol(2.4, -30, 1.4), pol(1, -30, .12), 2.2), ("sac", pol(2.2, -90, 1.6), pol(1, -80, .2), 2.4), ("top", (0, 0, 3.5), (.5, -.3, .9), 4.5)],
    film=[("Break", None, (0, .5, 1.4, 1.9, 2.4, 3.6), (1, -.7, .4)), ("Idle", None, (0, 1.3, 2.6), (1, -.9, .3))])

# ====================================================== 교신 첨탑 24m ======================================================
TW = 3.2                                                                                  # 높이 1m마다 비트는 각도
def spire():
    materials(6.5, 3.); tw = lambda r, z, a=0.: pol(r, a + z * TW, z)
    LG = [(5.1, -.35), (4.4, .55), (3.2, 1.7), (2.32, 3.3), (1.86, 5.2), (1.62, 7.0), (1.55, 8.6)]; MD = [(1.52, 7.9), (1.36, 9.6), (1.22, 11.4), (1.24, 13.2), (1.50, 14.9)]
    def ribplates(P, spec, mat="shell3"):
        R, Z = [q[0] for q in P], [q[1] for q in P]
        for i, (z, L, W, vn) in enumerate(spec):                                          # 끝이 위를 보는 비늘: 아래 판이 위 판의 뿌리를 덮는다
            p, q = tw(float(np.interp(z, Z, R)) + .30, z), tw(float(np.interp(z + L, Z, R)) + .46, z + L); u = q - p; s = leaf(p, u, pol(1, (z + L / 2) * TW, .15), u.length, W, bow=.05, curl=.07, side=.03, t=.075, mat=mat, nu=11, nv=6, keel=.05)
            if vn: vein(s, -.55, .72, (.34, .06, .08), .034, both=True, seed=i)
    with Chunk("Leg", 1250, .03, .42, [(tw(4.4, .5), tw(2.3, 3.3)), (tw(2.3, 3.3), tw(1.6, 8.6))], big=1.15, trim=lambda c, n: c.z < -.5) as c:
        c.b.tube([tw(r, z) for r, z in LG], [(.40, .34), (.72, .62), (.78, .74), (.66, .68), (.56, .58), (.50, .50), (.42, .42)], .2, tag="flesh")
        for e in (-1, 1): c.b.tube([tw(3.5, 1.5), tw(4.3, .85, 9 * e), tw(5.3, .25, 15 * e), tw(6.0, -.35, 18 * e)], (.40, .36, .24, .12), .2, tag="flesh"); bone([tw(4.9, .50, 13 * e), tw(5.7, .42, 17 * e), tw(6.5, -.25, 19.5 * e)], (.24, .20, .03), 7, 3)
        for e in (-1, 1): c.b.tube([tw(1.9, 5.4), tw(1.95, 3.6, 22 * e), tw(2.0, 1.9, 40 * e), tw(2.1, -.3, 52 * e)], (.24, .28, .30, .34), .25, tag="flesh")      # 다리 사이의 뾰족한 아치
        bone([tw(4.55, .30), tw(5.3, .75), tw(6.5, .55), tw(7.2, -.3)], (.36, .34, .22, .04), 9, 3, ridge=.08); bone([tw(r + .42, z) for r, z in LG[1:]] + [tw(1.95, 9.5), tw(2.35, 10.6)], (.26, .24, .22, .20, .18, .16, .13, .02), 8, 3, ridge=.12)
        ribplates(LG, [(.9, 2.3, 1.05, 0), (2.4, 2.6, .98, 1), (4.2, 2.5, .84, 0), (6.0, 2.4, .72, 1)])
    with Chunk("Root", 1500, .035, .45, trim=lambda c, n: c.z < -.1) as c:
        c.b.ball((0, 0, -.25), (4.4, 4.4, .62), .3, tag="creep"); [c.b.tube([pol(3.0, a, .25), pol(4.9, a + 5, .10), pol(6.4 + .6 * math.sin(k * 2.1), a + 11, -.12)], (.42, .30, .12), .4, tag="creep") for k in range(9) for a in [k * 40 + 24]]
    with Chunk("BaseCore", 1000, .03, .42, trim=lambda c, n: c.z < -.3) as c:
        c.b.tube([(0, 0, -.2), (0, 0, 2.), (0, 0, 4.5), (0, 0, 7.), (0, 0, 8.7)], (1.95, 1.62, 1.38, 1.28, 1.10), .2, tag="flesh")
        for k in range(3): a = 60 + 120 * k; c.b.cut_tube([pol(2.3, a, .9), pol(2.05, a + 3, 1.9), pol(1.8, a + 6, 3.0)], (.52, .56, .18), .25, tag="wet"); spot(pol(1.50, a + 3, 1.6), pol(1, a + 3, .1), .30, "EmitViolet", 16, 1.9)
    with Chunk("Minor", 330, .025, .30, [((1.5, 0, 0), (1.3, 0, 8))]) as c:                # 다리 사이의 가는 기둥
        c.b.tube([tw(1.62, z) for z in (3.4, 4.6, 6.2, 7.8, 8.9)], (.10, .24, .26, .24, .16), .1, tag="flesh"); bone([tw(1.75, 3.5), tw(1.92, 4.8), tw(1.82, 6.6), tw(1.74, 8.4)], (.05, .13, .13, .05), 6, 3)
        for z, L, W in ((3.7, 1.7, .40), (5.1, 1.6, .42), (6.5, 1.5, .40)): p, q = tw(1.80, z), tw(1.86, z + L); leaf(p, q - p, pol(1, z * TW + 4, .1), L, W, bow=.06, curl=.08, t=.05, nu=7, nv=4)
    with Chunk("CollarA") as c: s = lined(leaf((1.50, 0, 7.55), (.62, 0, 1), (1, 0, -.45), 2.35, .74, bow=.06, curl=.13, t=.065, mat="shell3", nu=12, nv=6, keel=.05, inner=True)); vein(s, -.2, .74, (0, 0, 0), .030)
    with Chunk("CollarB") as c: s = lined(leaf((1.42, 0, 14.0), (.80, 0, 1), (1, 0, -.6), 1.75, .60, bow=.06, curl=.10, t=.055, mat="shell3", nu=10, nv=6, keel=.04, inner=True))
    with Chunk("MidCore", 900, .03, .36) as c:
        c.b.tube([(0, 0, 7.7), (0, 0, 9.4), (0, 0, 11.4), (0, 0, 13.4), (0, 0, 15.0)], (1.08, 1.0, .84, .86, 1.02), .2, tag="flesh")
        for k in range(3):                                                                # 안에서 새는 세로 틈: 멀리서 보이는 빛
            for z, L in ((9.7, .85), (11.5, .95), (13.1, .55)): a = 60 + 120 * k + z * TW; r = float(np.interp(z, (7.7, 9.4, 11.4, 13.4), (1.08, 1., .84, .86))); c.b.cut_ball(pol(r + .06, a, z), (.17, .17, L * .72), .12, tag="wet"); spot(pol(r - .06, a, z), pol(1, a, 0), .085, "EmitTeal", 16, L / .085 * .56)
    with Chunk("MidRib", 440, .026, .32, [(tw(1.5, 7.9), tw(1.2, 14))]) as c:
        c.b.tube([tw(r - .12, z) for r, z in MD], (.38, .34, .30, .32, .34), .1, tag="flesh"); bone([tw(r + .28, z) for r, z in MD] + [tw(2.15, 16.2)], (.15, .16, .15, .15, .14, .02), 8, 3, ridge=.12); ribplates(MD, [(8.6, 2.1, .60, 0), (10.0, 2.1, .56, 1), (11.5, 2.0, .54, 0), (12.9, 1.9, .56, 1)])
    with Chunk("TopCore", 850, .03, .36) as c:
        c.b.tube([(0, 0, 14.4), (0, 0, 15.6), (0, 0, 16.8), (0, 0, 18.0), (0, 0, 18.5)], (.95, 1.36, 1.30, .86, .55), .2, tag="flesh"); c.b.cut_ball((0, 0, 18.95), (.66, .66, .62), .15, tag="wet")
        for k in range(3): a = 60 + 120 * k + 16 * TW; c.b.ball(pol(1.02, a, 16.1), (.62, .62, .86), .10, tag="sac"); [spot(pol(1.60 - .10 * abs(j), a + 9 * j, 16.1 + .34 * (abs(j) - .5)), pol(1, a + 9 * j, 0), .075, "EmitTeal", 8, 1.6) for j in (-1, 0, 1)]
    with Chunk("Tine", 520, .022, .28, [(pol(1, 54, 17), pol(3, 54, 20.5)), (pol(3, 54, 20.5), pol(1.9, 54, 24))]) as c:
        TN = [(1.15, 16.6), (1.75, 17.5), (2.62, 18.7), (3.12, 20.2), (3.02, 21.8), (2.42, 23.1), (1.62, 24.0)]; A3 = 17 * TW; q = lambda r, z: pol(r, A3, z); R, Z = [t[0] for t in TN], [t[1] for t in TN]; at = lambda z: float(np.interp(z, Z, R))
        c.b.tube([q(r, z) for r, z in TN[:6]], (.42, .40, .32, .26, .20, .08), .1, tag="flesh"); bone([q(r + .17 * min(1, i / 2), z + (-.12 if i < 3 else 0)) for i, (r, z) in enumerate(TN)], (.26, .28, .27, .25, .21, .15, .015), 9, 3, ridge=.08)
        for i, (z, L, W) in enumerate(((17.1, 1.7, .52), (18.3, 1.9, .50), (19.8, 1.9, .42), (21.2, 1.5, .32))):
            p, e = q(at(z) + .34, z - .18), q(at(z + L) + .40, z + L - .10); u = e - p; k = u.dot(pol(1, A3)); s = leaf(p, u, pol(u.z, A3, -k), u.length, W, bow=.09, curl=.05, t=.055, mat="shell3" if i < 2 else "shell2", nu=9, nv=6, keel=.03)
            if i in (1, 2): vein(s, -.6, .7, (.36, .05, .05), .026, both=True, seed=i)
        for z in np.arange(18.6, 22.9, .62): spot(q(at(z) - .27 + .035 * (z - 18.6), z), pol(-1, A3), .065, "EmitTeal", 8, 1.9)
    with Chunk("Organ", 700, .02, .20) as c:
        c.b.tube([(0, 0, 18.2), (0, 0, 19.0), (0, 0, 19.8), (0, 0, 20.7), (0, 0, 21.5), (0, 0, 22.2), (0, 0, 23.0)], (.42, .22, .22, .20, .20, .16, .05), .05, tag="flesh"); orb((0, 0, 20.72), .47, "EmitTeal", 16, (1, 1, 1.12))
        for k in range(6): a = 60 * k; bone([pol(.20, a, 19.75), pol(.50, a + 8, 20.3), pol(.56, a + 16, 20.8), pol(.40, a + 24, 21.35), pol(.10, a + 32, 21.8)], (.05, .08, .085, .07, .02), 6, 3)
        bone([(0, 0, 22.0), (0, 0, 22.9), (.04, 0, 23.7)], (.13, .09, .01), 7, 3, ridge=.15)
    with Chunk("RingA") as c: [bone([pol(.62, a + k * 30, 19.62) for k in range(5)], (.10,) * 5, 7, 2) for a in (0, 120, 240)]; [spot(pol(.74, a, 19.62), pol(1, a, 0), .05, "EmitViolet", 6) for a in range(20, 380, 40)]
    with Chunk("BladeA") as c: s = leaf((.60, 0, 19.62), (1, 0, .30), (-.25, .55, 1), 1.55, .30, bow=.06, curl=.10, side=.22, t=.030, nu=8, nv=4, inner=True); vein(s, -.5, .75, (0, 0, 0), .018)
    with Chunk("BladeB") as c: s = leaf((.36, 0, 21.72), (1, 0, .75), (-.55, -.5, 1), 1.10, .22, bow=.05, curl=-.10, side=-.22, t=.026, nu=9, nv=5, inner=True); vein(s, -.4, .75, (0, 0, 0), .015, "EmitViolet"); bone([(.10, 0, 21.72), (.42, 0, 21.72)], (.07, .06), 6, 2)
    N3 = (0, 120, 240); put("hive_spire", [("Root", T())]); put("Base", [("BaseCore", T())] + [("Leg", Rz(a)) for a in N3] + [("Minor", Rz(a + 60)) for a in N3], (0, 0, 0), "hive_spire")
    put("Mid", [("MidCore", T())] + [("MidRib", Rz(a)) for a in N3] + [("CollarA", Rz(40 * k + 8) @ about((0, 0, 7.55), Sc((1, .86, .86)[k % 3]))) for k in range(9)], (0, 0, 7.9), "hive_spire")
    put("Top", [("TopCore", T())] + [("CollarB", Rz(40 * k + 28) @ about((0, 0, 14), Sc((1, .84, .84)[k % 3]))) for k in range(9)], (0, 0, 14.4), "Mid")
    [put(f"Tine_{i + 1}", [("Tine", Rz(a) @ about((0, 0, 16.6), Sc(1, 1, (1., .90, .80)[i])))], pol(1.35, a + 17 * TW, 16.9), "Top") for i, a in enumerate(N3)]; put("Organ", [("Organ", T())], (0, 0, 18.4), "Top"); put("Ring_A", [("RingA", T())] + [("BladeA", Rz(40 * k)) for k in range(9)], (0, 0, 19.62), "Organ"); put("Ring_B", [("BladeB", Rz(60 * k)) for k in range(6)], (0, 0, 21.72), "Organ")
def spire_move():
    M = {}; L = 12.; s = lambda t, k, o=0.: math.sin(TAU * (k * t / L + o)); N3 = (0, 120, 240)
    clip_(M, "Idle", L, {"Ring_A": dict(ease="linear", rot=[(0, (0, 0, 0)), (L, (0, 0, 360))]), "Ring_B": dict(ease="linear", rot=[(0, (0, 0, 0)), (L, (0, 0, -720))]), "Organ": tr(L, 48, rot=lambda t: [(1.6 * s(t, 2), (1, 0, 0)), (1.6 * s(t, 2, .25), (0, 1, 0))], pos=lambda t: (0, 0, .09 * s(t, 3))), **{f"Tine_{i + 1}": tr(L, 48, rot=lambda t, a=a, i=i: [(1.7 * s(t, 3, i * .13), tang(a + 17 * TW))]) for i, a in enumerate(N3)}}, True)
    B = 6.4; F = lambda t: fall(t, 1.7, 4.2, .035); sh = lambda t: smooth(0, .3, t) * (1 - smooth(1.8, 2.6, t)) * math.sin(t * 34); w = lambda t: smooth(2., 4.2, t)
    # 허리가 꺾여 +X로 눕는다: 끝에서 가운데 토막은 땅에 놓이고, 밑동은 반쯤 주저앉는다
    D = {"Base": tr(B, 48, rot=lambda t: [(.35 * sh(t) - 5 * w(t), (0, 1, 0))], scale=lambda t: (1 + .05 * w(t), 1 + .05 * w(t), 1 - .30 * w(t))),
         "Mid": tr(B, 64, rot=lambda t: [(.8 * sh(t) + 90 * F(t), (0, 1, 0)), (14 * F(t), (0, 0, 1))], pos=lambda t: (3.6 * F(t) ** 1.2, .5 * F(t), -5.95 * F(t) ** 1.5)), "Top": tr(B, 64, rot=lambda t: [(5 * fall(t, 2.2, 3.4) + 6 * fall(t, 4.2, 4.8), (0, 1, 0)), (9 * fall(t, 4.1, 5.2), (1, 0, 0))]), "Organ": tr(B, 48, rot=lambda t: [(2.5 * sh(t) + 16 * fall(t, 4.2, 4.9), (.4, 1, 0))]),
         "Ring_A": tr(B, 48, rot=lambda t: [(30 * t * (1 - t / 8) if t < 4 else 60., (0, 0, 1)), (17 * fall(t, 1.0, 1.6), (1, 0, 0))]), "Ring_B": tr(B, 48, rot=lambda t: [(-60 * t * (1 - t / 8) if t < 4 else -120., (0, 0, 1)), (-26 * fall(t, .7, 1.2), (0, 1, 0))])}
    for i, (a, g, t0) in enumerate(((0, -16, 4.2), (120, 34, 1.0), (240, 52, 4.15))): D[f"Tine_{i + 1}"] = tr(B, 48, rot=lambda t, a=a, g=g, t0=t0: [(g * fall(t, t0, t0 + .8), tang(a + 17 * TW)), (1.2 * sh(t), (0, 0, 1))])
    clip_(M, "Break", B, D, ev=[(.7, "flash"), (1.0, "spark"), (1.8, "steam"), (4.2, "thud"), (4.25, "steam"), (4.9, "thud")]); return M
SPIRE = dict(name="hive_spire", make=spire, move=spire_move, size=4096, ex=.11, lods=(.36, .11), marks={"Fx": ((0, 0, 20.7), "Organ"), "Head": ((0, 0, 20.7), "Organ"), "Chest": ((0, 0, 11), "Mid")}, res=(900, 1200), look=[("foot", (2.2, -1.5, 2.2), (1, -.75, .10), 4.2), ("crown", (0, 0, 20), (1, -.6, .05), 4.6), ("mid", (0, 0, 9.5), (1, -.5, -.12), 4.4), ("far", (0, 0, 11), (1, -.42, .02), 30.)],
    film=[("Break", None, (0, 1.6, 3.0, 3.8, 4.4, 6.4), (.15, -1, .15)), ("Idle", None, (0, 2.0, 5.0), (1, -.5, .1))])

# ====================================================== 생체 포탑 3.5m ======================================================
def turret():
    materials(1.5, .7)
    with Chunk("Stem", 900, .010, .13, trim=lambda c, n: c.z < -.04) as c:
        b = c.b; b.ball((0, 0, .34), (.62, .62, .46), .1, tag="flesh"); b.ball((0, 0, -.06), (1.05, 1.05, .15), .12, tag="creep"); b.cut_ball((0, 0, .92), (.42, .42, .42), .06, tag="wet")
        for k in range(6): a = 60 * k; b.tube([pol(.40, a, .52), pol(.56, a + 5, .66), pol(.52, a + 10, .86)], (.12, .11, .05), .06, tag="flesh")
    with Chunk("Leg", 420, .009, .11, [((1.3, 0, 0), (.4, 0, .6))]) as c:
        c.b.tube([(.35, 0, .55), (.74, 0, .50), (1.08, 0, .24), (1.34, 0, -.04)], (.20, .19, .14, .08), .06, tag="flesh"); [c.b.tube([(.8, 0, .40), (.96, .24 * e, .20), (1.12, .44 * e, -.04)], (.12, .10, .06), .06, tag="flesh") for e in (-1, 1)]; bone([(1.16, 0, .22), (1.42, 0, .20), (1.62, 0, -.05)], (.085, .065, .01), 7, 3); [bone([(1.0, .32 * e, .13), (1.15, .50 * e, .11), (1.28, .62 * e, -.04)], (.055, .042, .008), 6, 3) for e in (-1, 1)]
        s = leaf((1.30, 0, .24), (-1, 0, .62), (.6, 0, 1), .95, .24, bow=.10, curl=.05, t=.028, mat="shell", nu=11, nv=6); vein(s, -.5, .7, (.38, .04, .05), .008, both=True)
    gp = [(.50, .42, .45, .52), (.74, .85, .92, .72), (.82, 1.35, 1., .78), (.66, 1.95, .82, .66), (.34, 2.45, .46, .42), (.05, 2.70, .10, .2)]; gh = V((.52, 0, .46))
    with Chunk("Guard") as c: s = lined(along(gp, .66, t=.032, mat="shell2", inner=True, nu=15, nv=9, keel=.022)); vein(s, -.45, .62, (.42, .02, .08), .011, both=True)
    with Chunk("Neck", 620, .009, .11, [((0, 0, .5), (0, 0, 2.2))]) as c:
        c.b.tube([(0, 0, .45), (.05, 0, .95), (-.06, 0, 1.50), (-.05, 0, 1.95), (0, 0, 2.18)], (.32, .25, .21, .23, .25), .04, tag="flesh"); [c.b.tube([pol(.26, a, .55), pol(.23, a + 25, 1.1) + V((.03, 0, 0)), pol(.19, a + 50, 1.6) + V((-.06, 0, 0)), pol(.22, a + 70, 2.05)], (.05, .075, .07, .05), .03, tag="flesh") for a in (0, 120, 240)]
        for i, (z, L, W) in enumerate(((.78, .58, .21), (1.18, .56, .20), (1.56, .56, .21))): [leaf(pol(.24 - .02 * i, a, z) + V((-.03 * i, 0, 0)), pol(.10, a, 1), pol(1, a), L, W, bow=.05, curl=.12, t=.022, mat="shell", nu=8, nv=5) for a in ((0, 180) if i % 2 == 0 else (90, 270))]
    with Chunk("Head", 1500, .009, .11, [((-1, 0, 2.4), (1, 0, 2.35))]) as c:
        b = c.b; b.ball((-.02, 0, 2.38), (.58, .36, .33), .08, tag="flesh"); b.tube([(.1, 0, 2.36), (.50, 0, 2.36), (.82, 0, 2.34), (1.0, 0, 2.34)], (.30, .25, .20, .21), .06, tag="flesh"); b.cut_tube([(.80, 0, 2.34), (1.0, 0, 2.34), (1.3, 0, 2.34)], (.05, .13, .19), .03, tag="wet")
        for e in (-1, 1): b.ball((-.52, .26 * e, 2.36), (.36, .24, .27), .05, (0, 12, 14 * e), tag="sac"); b.ball((-.80, .15 * e, 2.20), (.21, .17, .19), .05, tag="sac"); b.tube([(-.3, .30 * e, 2.18), (.2, .34 * e, 2.15), (.62, .22 * e, 2.24)], (.05, .06, .04), .03, tag="flesh")
        orb((.86, 0, 2.34), .085, "EmitViolet", 10)
        s = leaf((.74, 0, 2.55), (-1, 0, .40), (.35, 0, 1), 2.25, .47, prof=((0, .34), (.15, .72), (.38, 1.), (.62, .86), (.84, .48), (1, .10)), bow=.075, curl=.02, t=.045, mat="shell2", nu=19, nv=8, keel=.035, inner=True); vein(s, -.72, .72, (.30, .0, .20), .011, both=True)      # 하늘에 걸리는 볏
        for e in (-1, 1):
            leaf((.66, .20 * e, 2.46), (-1, .10 * e, -.05), (.1, e, .30), 1.15, .22, bow=.12, curl=.05, t=.030, mat="shell", nu=11, nv=6); leaf((.30, .30 * e, 2.20), (-1, .12 * e, -.12), (0, e, -.25), .90, .17, bow=.10, curl=.08, t=.026, mat="shell", nu=9, nv=5)
            for i in range(3): spot((.80 - .13 * i, (.205 + .030 * i) * e, 2.44 - .015 * i), (.5, e, .35), .026 - .004 * i, "EmitTeal", 8)
    with Chunk("Jaw") as c:
        bone([(.84, 0, 2.52), (1.10, 0, 2.63), (1.40, 0, 2.58), (1.66, 0, 2.43)], (.075, .085, .060, .008), 8, 4, 1.3); leaf((.80, 0, 2.55), (1, 0, .20), (-.2, 0, 1), .62, .15, bow=.10, curl=-.10, t=.022, mat="shell", nu=9, nv=5); [spot((x, 0, z - .075), (0, 0, -1), .020, "EmitViolet", 6, 1.6, (1, 0, 0)) for x, z in ((1.12, 2.62), (1.27, 2.61))]
    G3 = (0, 120, 240); put("hive_turret", [("Stem", T())] + [("Leg", Rz(a + 60)) for a in G3]); [put(f"Guard_{i + 1}", [("Guard", about(Rz(a) @ gh, Rot(58, tang(a))) @ Rz(a))], Rz(a) @ gh, "hive_turret") for i, a in enumerate(G3)]
    put("Yaw", [("Neck", T())], (0, 0, .6), "hive_turret"); put("Pitch", [("Head", T())], (0, 0, 2.28), "Yaw"); J = [about((0, 0, 2.34), Rot(a, (1, 0, 0))) for a in G3]; [put(f"Jaw_{i + 1}", [("Jaw", m)], m @ V((.86, 0, 2.54)), "Pitch") for i, m in enumerate(J)]
def turret_move():
    M = {}; L = 6.; s = lambda t, k=1, o=0.: math.sin(TAU * (k * t / L + o)); JA = [Rot(a, (1, 0, 0)).to_3x3() @ V((0, 1, 0)) for a in (0, 120, 240)]          # 이 축으로 -로 돌리면 턱이 벌어진다
    jaws = lambda L, n, f: {f"Jaw_{i + 1}": tr(L, n, rot=lambda t, i=i: [(-f(t, i), JA[i])]) for i in range(3)}; G = lambda L, n, f: {f"Guard_{i + 1}": tr(L, n, rot=lambda t, i=i: [(f(t, i), tang(120 * i))]) for i in range(3)}
    clip_(M, "Idle", L, {"Yaw": tr(L, 36, rot=lambda t: [(1.6 * s(t, 2, .1), (1, 0, 0)), (22 * s(t) + 5 * s(t, 3), (0, 0, 1))]), "Pitch": tr(L, 36, rot=lambda t: [(3.5 * s(t, 2, .2), (0, 1, 0)), (3 * s(t, 1, .1), (1, 0, 0))], scale=lambda t: 1 + .008 * s(t, 3)), **jaws(L, 36, lambda t, i: 5 + 5 * s(t, 3, i * .09)), **G(L, 24, lambda t, i: 2 * s(t, 2, i / 3))}, True)
    ch = lambda t: smooth(0, .24, t) * (1 - smooth(.26, .32, t)); rc = lambda t: math.exp(-max(0, t - .28) * 7) * smooth(.26, .30, t)
    clip_(M, "Fire", .9, {"Pitch": tr(.9, 36, rot=lambda t: [(4 * ch(t) - 11 * rc(t) * math.cos(max(0, t - .28) * 13), (0, 1, 0))], pos=lambda t: (-.10 * ch(t) - .20 * rc(t), 0, .02 * ch(t))), "Yaw": tr(.9, 36, rot=lambda t: [(-3.5 * rc(t), (0, 1, 0))]), **jaws(.9, 36, lambda t, i: 24 * ch(t) + 9 * rc(t) * math.cos(max(0, t - .28) * 20) - 4 * smooth(.27, .29, t) * (1 - smooth(.4, .7, t)))}, ev=[(.28, "flash"), (.30, "thud")])
    H = 1.8; hd = lambda t: smooth(.10, .95, t); gd = lambda t, i: smooth(.62 + .10 * i, 1.45 + .10 * i, t)
    hide = lambda q: {"Pitch": tr(H, 30, rot=lambda t: [(-78 * hd(q(t)), (0, 1, 0))], scale=lambda t: 1 - .20 * hd(q(t))), "Yaw": tr(H, 30, pos=lambda t: (.10 * hd(q(t)), 0, -1.12 * smooth(.25, 1.1, q(t)))), **G(H, 30, lambda t, i: -58 * gd(q(t), i) - 2.5 * math.sin(math.pi * smooth(1.45 + .1 * i, 1.75, q(t))))}
    clip_(M, "Hide", H, hide(lambda t: t), ev=[(1.55, "thud")]); clip_(M, "Deploy", H, hide(lambda t: H - t), ev=[(.25, "steam")])
    clip_(M, "Break", 2.0, {"Yaw": tr(2., 30, rot=lambda t: [(3 * math.sin(t * 40) * smooth(0, .1, t) * (1 - smooth(.3, .5, t)) + 62 * fall(t, .4, 1.3), (-.35, 1, 0))], pos=lambda t: (0, 0, -.35 * fall(t, .4, 1.3))), "Pitch": tr(2., 30, rot=lambda t: [(-20 * smooth(.1, .5, t) * (1 - smooth(.6, 1., t)) + 34 * fall(t, .7, 1.4), (0, 1, 0)), (16 * fall(t, .9, 1.5), (1, 0, 0))]), **jaws(2., 30, lambda t, i: (30, 12, 40)[i] * smooth(.1, .3, t)), **G(2., 24, lambda t, i: (10, 16, 6)[i] * fall(t, .5 + .1 * i, 1.3))}, ev=[(.12, "steam"), (1.35, "thud")]); return M
TURRET = dict(name="hive_turret", make=turret, move=turret_move, size=2048, ex=.040, marks={"Muzzle": ((1.62, 0, 2.34), "Pitch"), "Fire": ((1.62, 0, 2.34), "Pitch"), "Fx": ((1.5, 0, 2.34), "Pitch"), "Head": ((.1, 0, 2.45), "Pitch"), "Chest": ((0, 0, 1.4), "Yaw")}, look=[("near", (.3, 0, 2.4), (1, -.8, .15), 1.7), ("back", (-.2, 0, 2.2), (-1, -.7, .3), 2.1), ("base", (0, 0, .7), (1, -.5, .4), 2.)],
    film=[("Fire", None, (0, .22, .32, .5), (.5, -1, .15)), ("Hide", None, (0, .6, 1.1, 1.8), (1, -.8, .3)), ("Break", None, (0, .8, 1.3, 2.), (.5, -1, .25))])

# ====================================================== 점막 3종 ======================================================
def creep():
    materials(1.6, .0); MATS["body"]["dust"] = None
    def patch(n, tris_, blobs, arms, warts, seed):
        with Chunk(n, tris_, .014, .15, [((-3, 0, 0), (3, 0, 0))], trim=lambda c, nn: nn.z < .1 and c.z < -.012) as c:
            r = np.random.default_rng(seed)
            for x, y, R, e in blobs: c.b.ball((x, y, -.03), (R, R * e, .105), .22, (0, 0, float(r.uniform(-30, 30))), tag="creep")
            for x, y, a, L, w in arms: p = V((x, y, -.01)); c.b.tube([p + pol(L * k, a + 26 * math.sin(k * 3 + a), -.045 * k) for k in (0, .35, .7, 1)], [(w, .070), (w * .8, .060), (w * .45, .045), (w * .12, .02)], .12, tag="creep")
            for x, y, R in warts: c.b.ball((x, y, .02), (R, R, R * .62), .08, tag="sac"); c.b.cut_ball((x, y, .02 + R * .62), (R * .42, R * .42, R * .30), .03, tag="wet"); spot((x, y, .02 + R * .40), (0, 0, 1), R * .20, "EmitTeal", 8)
    patch("Large", 2600, [(0, 0, 1.5, .85), (1.1, .5, .95, .8), (-1.0, -.55, 1.0, .85), (.3, -1.0, .8, .8), (-.5, .95, .8, .75)], [(1.8, .7, 20, 1.0, .26), (1.3, -.7, -35, 1.1, .26), (.2, -1.6, -80, .8, .24), (-1.6, -1.0, 215, 1.0, .28), (-1.7, .3, 170, .9, .24), (-.8, 1.4, 115, .8, .22), (.6, 1.2, 65, 1.0, .24)], [(.55, .15, .17), (.30, .42, .10), (-.85, -.40, .14), (-.30, .85, .11), (.35, -.95, .09)], 1)
    patch("Strip", 1700, [(-1.4, .1, .8, .7), (-.2, -.1, .85, .6), (1.1, .12, .8, .65)], [(1.7, .1, 8, 1.0, .28), (-2.0, .1, 176, .9, .28), (.5, -.5, -70, .6, .2), (-.8, .5, 105, .65, .2), (1.2, .5, 60, .5, .18)], [(-.9, .0, .13), (.65, -.05, .15), (.90, .18, .09)], 2)
    patch("Small", 1000, [(0, 0, .72, .85), (.45, .25, .5, .8)], [(.7, .4, 35, .7, .2), (-.5, .1, 170, .65, .2), (0, -.5, -80, .55, .19), (-.1, .55, 100, .5, .17), (.5, -.3, -35, .5, .17)], [(-.08, .05, .14)], 3)
    for n, y in (("Large", 0), ("Strip", 4.6), ("Small", 7.6)): put(f"hive_creep_{n.lower()}", [(n, T())], item=f"hive_creep_{n.lower()}"); ITEM[f"hive_creep_{n.lower()}"] = (0, y)
CREEP = dict(name="hive_creep", make=creep, move=None, size=2048, ex=.05, marks={}, look=[("near", (0, .6, 0), (1, -.4, .45), 1.6), ("top", (0, 3.6, 0), (.05, -.02, 1), 6.)], film=[])

# ====================================================== 갑각 방벽 4m ======================================================
BLADES = [(k, a, .030 * (k - 2)) for k, a in enumerate((9, 26, 43, 62, 83))]; HY, HZ = 1.34, .16
def wall():
    materials(2.2, .9); FR = [(.30, .08, .80, .62), (.44, .75, 1.02, .74), (.46, 1.5, 1.04, .80), (.38, 2.25, .92, .74), (.27, 2.75, .60, .55), (.20, 3.04, .10, .4)]; BK = [(.28, .15, .8, .6), (.36, .8, 1., .7), (.31, 1.6, .9, .7), (.16, 2.4, .5, .5), (.10, 2.62, .15, .3)]
    under = lambda c, n: c.z < -.06
    def footing(b, top, w=.26): b.tube([(0, -.56, .12), (.02, -.2, .16), (-.02, .2, .14), (0, .56, .12)], [(.40, .26), (.44, .30), (.42, .29), (.40, .26)], .10, tag="creep"); b.tube([(0, 0, 0), (.02, 0, top * .33), (.02, 0, top * .62), (.06, 0, top)], [(.44, .30), (.40, w), (.34, w * .8), (.10, .08)], .12, up=(1, 0, 0), tag="flesh")
    def foot_plates(e=1): leaf((.56, .05 * e, -.04), (-.06, 0, 1), (1, 0, .1), 1.10, .40, bow=.09, curl=.0, t=.045, nu=9, nv=6); [bone([(.40, y, .22), (.66, y * 1.1, .16), (.86, y * 1.2, -.06)], (.085, .065, .012), 6, 3) for y in (-.40, .42)]
    jag = lambda seed, amp: (lambda r: lambda y: np.interp(y, np.linspace(-.7, .7, 40), r))(np.random.default_rng(seed).uniform(-amp, amp, 40))
    with Chunk("StaveA", 760, .012, .16, trim=under, big=1.1) as c:
        footing(c.b, 2.7); s = along(FR, .54, t=.060, mat="shell3", nu=16, nv=8, keel=.045); vein(s, -.42, .60, (.34, .04, .10), .015, both=True); foot_plates()
        along(BK, .42, 180, .045, "shell2", nu=10, nv=6); bone([(.05, .50, .05), (.20, .50, 1.0), (.16, .50, 2.0), (.30, .50, 2.85), (.52, .50, 3.18)], (.11, .115, .10, .07, .01), 7, 3, ridge=.10); bone([(-.05, .5, .3), (-.30, .5, 1.0), (-.26, .5, 1.9), (0, .5, 2.4)], (.06, .085, .075, .03), 6, 3)
    with Chunk("StaveB", 700, .012, .16, trim=under, big=1.1) as c:
        footing(c.b, 2.25); along([(r - .05, z * .80, w, R) for r, z, w, R in FR], .47, t=.055, mat="shell3", nu=14, nv=8, keel=.04)
        for i, z in enumerate((.28, .98)):
            q = leaf((.52 - .03 * i, 0, z), (-.03, 0, 1), (1, 0, .05), .95, .30 - .05 * i, bow=.09, curl=.07, t=.036, nu=9, nv=5)
            if i: vein(q, -.4, .7, (0, 0, 0), .012)
        for z, L, W in ((.10, 1.05, .40), (.85, 1.0, .36)): leaf((-.34, 0, z), (-.02, 0, 1), (-1, 0, .1), L, W, bow=.08, curl=.06, t=.036, nu=8, nv=5)
        bone([(.05, .50, .05), (.17, .50, .9), (.13, .50, 1.7), (.24, .50, 2.35), (.42, .50, 2.62)], (.10, .10, .09, .06, .01), 7, 3, ridge=.10); bone([(-.05, .5, .3), (-.28, .5, .9), (-.22, .5, 1.6), (0, .5, 2.0)], (.055, .075, .065, .03), 6, 3)
    with Chunk("Stump", 700, .012, .16, trim=under) as c:
        j = jag(5, .16); footing(c.b, 1.25); [c.b.tube([(.02, .12 * k, 1.0), (.05 + .05 * k, .20 * k, 1.35), (.14 + .08 * k, .30 * k, 1.42 + .10 * k)], (.10, .055, .012), .05, tag="wet") for k in (-1, .1, 1)]
        snap(along(FR, .54, t=.060, mat="shell3", nu=22, nv=12, keel=.045, inner=True), lambda P: P[:, 2] < 1.55 + .60 * P[:, 1] + j(P[:, 1])); foot_plates(-1)
        snap(along(BK, .42, 180, .045, "shell2", nu=16, nv=9, inner=True), lambda P: P[:, 2] < 1.05 - .4 * P[:, 1] + j(-P[:, 1])); bone([(.05, .50, .05), (.20, .50, .8), (.19, .50, 1.35)], (.11, .115, .06), 7, 3, ridge=.10)
    with Chunk("Shard") as c: j2 = jag(8, .14); snap(along(FR, .54, t=.060, mat="shell3", nu=22, nv=12, keel=.045, inner=True), lambda P: P[:, 2] > 1.75 + .60 * P[:, 1] + j2(P[:, 1]))
    with Chunk("Post", 900, .012, .17, trim=under) as c:
        c.b.tube([(0, 0, -.1), (0, 0, .9), (0, 0, 2.0), (0, 0, 2.9), (0, 0, 3.15)], (.46, .37, .32, .27, .12), .1, tag="flesh"); [c.b.tube([pol(.35, a, .5), pol(.60, a + 8, .16), pol(.92, a + 14, -.08)], (.18, .15, .07), .12, tag="creep") for a in range(15, 375, 60)]
        for i, (z, L, W, a0) in enumerate(((.05, 1.35, .40, 0), (.95, 1.35, .37, 45), (1.85, 1.45, .33, 0))):
            for k in range(4):
                a = a0 + 90 * k; s = leaf(pol(.42 - .035 * i, a, z), pol(.03, a, 1), pol(1, a), L, W, bow=.05, curl=.11, t=.045, nu=9, nv=6)
                if i == 1: vein(s, -.4, .7, (0, 0, 0), .013)
        bone([(0, 0, 3.0), (.03, 0, 3.35), (.10, 0, 3.72)], (.12, .09, .01), 7, 3, ridge=.1)
    with Chunk("Lintel", 700, .012, .16, [((0, -1.7, 2.8), (0, 1.7, 2.8))]) as c:
        az = lambda y: 2.62 + .52 * (1 - (abs(y) / 1.7) ** 2); AR = [(0, y, az(y)) for y in (-1.7, -1.2, -.6, 0, .6, 1.2, 1.7)]; c.b.tube(AR, [(.24, .20), (.22, .18), (.20, .17), (.22, .18), (.20, .17), (.22, .18), (.24, .20)], .08, tag="flesh"); [bone([(x, y, z - .12) for _, y, z in AR], (.05, .075, .085, .09, .085, .075, .05), 7, 2) for x in (-.2, .2)]
        for i, y in enumerate((-1.15, 1.15, -.60, .60, 0)):
            s = leaf((.27, y, az(y) - .20 + (.03 if not y else 0)), (-.10, y * .16, 1), (1, y * .10, .30), .72 + .20 * (y == 0), .30 + .04 * (y == 0), bow=.10, curl=-.06, t=.038, nu=9, nv=6); leaf((-.27, y, az(y) - .18), (.10, y * .16, 1), (-1, y * .10, .30), .62, .29, bow=.10, curl=-.06, t=.034, nu=8, nv=5)
            if y == 0: vein(s, -.45, .6, (0, 0, 0), .014, "EmitViolet")
    with Chunk("Sill", 420, .014, .16, [((0, -1.5, 0), (0, 1.5, 0))], trim=lambda c, n: c.z < -.05) as c: c.b.ball((0, 0, -.06), (.85, 1.9, .13), .1, tag="creep"); [c.b.ball((0, HY * e, .10), (.30, .30, .26), .15, tag="flesh") for e in (-1, 1)]
    with Chunk("Blade") as c: s = S([(V((0, 0, z)), (1, 0, 0), w, R) for z, w, R in ((0, .07, .4), (.35, .15, .5), (1.0, .29, .8), (1.75, .39, 1.1), (2.2, .40, 1.1), (2.5, .27, .8))], .034, mat="shell2", nu=15, nv=8, keel=.022, inner=True); vein(s, -.55, .72, (.0, .0, .0), .010)
    it = "hive_wall_straight"; put(it, [("StaveA", T(0, -1.5)), ("StaveB", T(0, -.5)), ("StaveA", T(0, .5)), ("StaveB", T(0, 1.5))], item=it)
    it = "hive_wall_corner"; put(it, [("StaveB", T(0, -1.5)), ("StaveA", T(0, -.62) @ Sc(1, .9, 1)), ("Post", Sc(1.08, 1.08, 1)), ("StaveA", Rz(90) @ T(0, .62) @ Sc(1, -.9, 1)), ("StaveB", Rz(90) @ T(0, 1.5) @ Sc(1, -1, 1))], item=it)
    it = "hive_wall_broken"; put(it, [("StaveA", T(0, -1.5)), ("Stump", T(0, -.5)), ("Stump", T(0, .5) @ Sc(1, -1, .62)), ("StaveB", T(0, 1.5) @ Rot(-5, (1, 0, 0)) @ Rot(-7, (0, 1, 0))), ("Shard", T(1.35, .1, .43) @ Rz(28) @ Rot(97, (0, 1, 0)) @ Sc(.96) @ T(0, 0, -1.7)), ("Shard", T(-1.0, .62, .62) @ Rz(200) @ Rot(118, (0, 1, 0)) @ Sc(.6, -.6, .6) @ T(0, 0, -2.2))], item=it)
    it = "hive_wall_gate"; put(it, [("Post", T(0, -1.62)), ("Post", T(0, 1.62) @ Sc(1, -1, 1)), ("Lintel", T()), ("Sill", T())], item=it)
    for e, s in (("L", 1), ("R", -1)):
        for k, a, x in BLADES: L = min((HY + .10) / math.sin(rad(a)), 2.80 / math.cos(rad(min(a, 50))) - .12); put(f"Gate_{e}{k + 1}", [("Blade", T(x + (.012 if s < 0 else 0), HY * s, HZ) @ Rot(a * s, (1, 0, 0)) @ Sc(1, 1 if k < 4 else .85, L / 2.5))], (x, HY * s, HZ), it, it)
    ITEM.update(hive_wall_straight=(0, 0), hive_wall_corner=(0, 6), hive_wall_broken=(0, 10.5), hive_wall_gate=(0, 16.5))
def wall_move():
    M = {}; O = 1.9; LR = (("L", 1), ("R", -1))
    def q(t, k): d = .18 + .10 * (4 - k); e = max(0, t - d - 1.); return smooth(d, d + 1.0, t) + .035 * math.sin(e * 14) * math.exp(-e * 6)
    clip_(M, "Open", O, {f"Gate_{e}{k + 1}": tr(O, 30, rot=lambda t, k=k, a=a, s=s: [(s * (-(a + 7) * q(t, k) + 1.2 * math.sin(t * 60) * smooth(0, .08, t) * (1 - smooth(.12, .22, t))), (1, 0, 0))]) for e, s in LR for k, a, _ in BLADES}, ev=[(.15, "steam"), (1.5, "thud")])
    clip_(M, "Idle", 4., {f"Gate_{e}{k + 1}": tr(4., 16, rot=lambda t, k=k, s=s: [(s * -.7 * (.5 - .5 * math.cos(TAU * (t / 4 - k * .05))), (1, 0, 0))]) for e, s in LR for k, _, _ in BLADES}, True); return M
GATE = ["hive_wall_gate"] + [f"Gate_{e}{k}" for e in "LR" for k in range(1, 6)]
WALL = dict(name="hive_wall", make=wall, move=wall_move, size=4096, ex=.05, marks={"Use": ((1.4, 0, 0), "hive_wall_gate"), "Fx": ((0, 0, 1.3), "hive_wall_gate")}, look=[("straight", (0, 0, 1.4), (1, -.5, .12), 2.2), ("rear", (0, 0, 1.4), (-1, -.4, .15), 2.2), ("corner", (0, 5.4, 1.4), (1, .75, .25), 2.2), ("broken", (0, 10.5, 1.2), (1, -.3, .2), 2.2), ("gate", (0, 16.5, 1.6), (1, -.3, .08), 2.4), ("close", (0, 0, 1.2), (1, -.7, .1), .9)], film=[("Open", GATE, (0, .6, 1.0, 1.9), (1, -.35, .1))])

# ====================================================== 둥지 안쪽 조각 ======================================================
def inner():
    materials(2., .9)
    with Chunk("ArchHalf", 1100, .013, .16, [((0, 1.9, 0), (0, 1.75, 2)), ((0, 1.75, 2), (0, 0, 3.5))], trim=lambda c, n: c.z < -.08) as c:
        AR = [(2.02, -.1), (1.98, .9), (1.84, 1.95), (1.36, 2.86), (.70, 3.36), (-.12, 3.52)]; b = c.b
        def q(i, x=0., d=0.): t = (V((0, *AR[min(i + 1, 5)])) - V((0, *AR[max(i - 1, 0)]))).normalized(); return V((x, AR[i][0] + t.z * d, AR[i][1] - t.y * d))
        b.tube([q(i) for i in range(6)], [(.56, .30), (.46, .25), (.42, .22), (.40, .21), (.38, .20), (.38, .20)], .08, up=(0, 1, .4), tag="flesh"); [b.tube([(x, 1.95, .5), (x * 1.5, 2.0, .15), (x * 2.1, 1.92, -.08)], (.18, .16, .08), .12, tag="creep") for x in (-.4, 0, .4)]
        for x in (-.42, .42): bone([q(i, x * (1 if i < 5 else .9), -.20) for i in range(6)], (.13, .12, .115, .105, .10, .10), 8, 2, ridge=.08)
        for i, (y0, z0, d, L, W) in enumerate(((2.28, .05, (-.02, 1), 1.25, .50), (2.26, 1.0, (-.16, 1), 1.25, .47), (2.02, 1.95, (-.62, .82), 1.20, .45), (1.36, 2.92, (-1, .42), 1.05, .42))):
            s = leaf((0, y0, z0), (0, *d), (0, d[1], -d[0]), L, W, bow=.07, curl=.08, t=.042, nu=10, nv=6)
            if i in (1, 3): vein(s, -.5, .7, (.32, .04, .05), .013, both=True)
        for z in (.75, 1.15, 1.55, 1.95): spot((0, float(np.interp(z, [a[1] for a in AR[:4]], [a[0] for a in AR[:4]])) - .225, z), (0, -1, 0), .042, "EmitTeal", 8, 2.0)                       # 안쪽으로 줄지어 난 빛
    with Chunk("Keystone") as c: s = leaf((.42, 0, 3.05), (-.05, 0, 1), (1, 0, 0), .95, .30, bow=.10, curl=-.05, t=.040, nu=10, nv=6); vein(s, -.5, .6, (0, 0, 0), .014, "EmitViolet"); leaf((0, 0, 3.80), (1, 0, 0), (0, 0, 1), .62, .34, bow=.05, t=.035, nu=8, nv=5)
    it = "hive_arch"; put(it, [("ArchHalf", T()), ("ArchHalf", Sc(1, -1, 1)), ("Keystone", T()), ("Keystone", Rz(180))], item=it)
    tw = lambda r, z, a=0.: pol(r, a + z * 22, z)
    with Chunk("PillarCore", 500, .012, .15, trim=lambda c, n: c.z < -.08) as c: c.b.tube([(0, 0, -.1), (0, 0, .4), (0, 0, 1.6), (0, 0, 2.8), (0, 0, 3.45), (0, 0, 3.7)], (.56, .36, .24, .27, .46, .62), .1, tag="flesh")
    with Chunk("PillarRib", 420, .011, .13, [(tw(.3, 0), tw(.3, 3.6))]) as c:
        z_ = (-.05, .35, 1.1, 1.9, 2.7, 3.3, 3.62); R_ = (.78, .46, .31, .29, .33, .52, .78); c.b.tube([tw(r, z) for r, z in zip(R_, z_)], (.15, .15, .125, .115, .12, .13, .08), .06, tag="flesh"); bone([tw(r + .10, z) for r, z in zip(R_, z_)], (.06, .075, .065, .06, .065, .06, .02), 7, 3, ridge=.12); bone([tw(.74, .10), tw(.95, .13), tw(1.12, -.05)], (.075, .055, .01), 6, 3)
        for i, (z, L, W) in enumerate(((.12, .85, .27), (.80, .85, .22), (1.48, .85, .21), (2.16, .85, .23), (2.80, .85, .30))):
            r0, r1 = np.interp((z, z + L), z_, R_); p, e = tw(float(r0) + .12, z, 4), tw(float(r1) + .17, z + L, 4); s = leaf(p, e - p, pol(1, (z + L / 2) * 22 + 4), (e - p).length, W, bow=.06, curl=.07, t=.030, mat="shell", nu=9, nv=5)
            if i in (1, 3): vein(s, -.45, .7, (.1, .1, 0), .008, seed=i)
    it = "hive_pillar"; put(it, [("PillarCore", T())] + [("PillarRib", Rz(a)) for a in (0, 120, 240)], item=it)
    BP = [((.26, .05, 1.02), 14, 1.), ((-.20, .16, .74), 28, .8), ((.02, -.24, .52), 24, .66)]
    with Chunk("LampStalk", 620, .007, .08, trim=lambda c, n: c.z < -.03) as c:
        c.b.ball((0, 0, -.01), (.30, .30, .07), .06, tag="creep"); c.b.ball((0, 0, .06), (.13, .13, .12), .05, tag="flesh"); [c.b.tube([pol(.10, a, .06), pol(.26, a + 8, .02), pol(.42, a + 15, -.03)], (.05, .035, .012), .05, tag="creep") for a in range(0, 360, 60)]
        for (x, y, z), _, s in BP: c.b.tube([(0, 0, .05), (x * -.25, y * -.25, z * .40), (x * .35, y * .35, z * .80), (x, y, z)], (.065, .042 * s + .008, .032 * s + .006, .045 * s), .03, tag="flesh")
        for k in range(5): a = 72 * k; leaf(pol(.14, a, .0), pol(.25, a, 1), pol(1, a), .30, .095, curl=.25, bow=.03, t=.012, mat="shell", nu=7, nv=4)
    with Chunk("Bulb") as c:
        orb((0, 0, .13), .098, "EmitTeal", 14, (1, 1, 1.25)); [bone([pol(.03, a, .0), pol(.105, a, .06), pol(.118, a + 4, .15), pol(.07, a + 8, .25), pol(.015, a + 10, .285)], (.012, .014, .013, .010, .004), 6, 3) for a in range(0, 360, 60)]
        for a in (30, 150, 270): lined(leaf(pol(.045, a, -.02), pol(.55, a, 1), pol(1, a, -.4), .27, .098, curl=.10, bow=.12, t=.011, mat="shell", nu=9, nv=6, inner=True))
    it = "hive_pod_light"; put(it, [("LampStalk", T())], item=it); [put(f"Bulb_{i + 1}", [("Bulb", T(*p) @ Rot(a, tang(math.degrees(math.atan2(p[1], p[0])))) @ Sc(s))], p, it, it) for i, (p, a, s) in enumerate(BP)]
    CELL = [(0, 1.28), (.62, 1.28), (-.62, 1.28), (.31, 1.82), (-.31, 1.82), (.31, .74), (-.31, .74)]
    with Chunk("StoreFrame", 2300, .012, .16, [((-.3, 0, 0), (.5, 0, 0))], trim=lambda c, n: c.z < -.05) as c:
        b = c.b; b.ball((-.12, 0, 1.25), (.44, 1.12, 1.12), .1, tag="flesh"); b.ball((-.05, 0, .1), (.62, 1.15, .34), .2, tag="flesh"); b.ball((0, 0, -.04), (.95, 1.45, .13), .15, tag="creep")
        for y, z in CELL: b.tube([(.26 - .10 * (abs(y) + abs(z - 1.28)), y + .31 * math.cos(a), z + .31 * math.sin(a)) for a in np.linspace(0, TAU, 9)], (.07,) * 9, .05, up=(1, 0, 0), tag="flesh")
        for y, z in CELL: b.cut_ball((.30, y, z), (.42, .235, .235), .04, tag="wet")
        for e in (-1, 1): s = leaf((.02, .98 * e, .0), (-.02, .16 * e, 1), (.35, e, .05), 1.75, .44, bow=.13, curl=-.06, t=.048, nu=12, nv=7); vein(s, -.5, .65, (.34, .04, .06), .012, both=True); leaf((-.10, .88 * e, 1.25), (0, -.42 * e, 1), (.2, e, .4), 1.25, .36, bow=.12, curl=.02, t=.040, nu=10, nv=6); bone([(.30, 1.02 * e, .12), (.62, 1.18 * e, .14), (.85, 1.30 * e, -.05)], (.09, .07, .01), 6, 3)
        s = leaf((.36, 0, 2.18), (-1, 0, .75), (.75, 0, 1), 1.05, .52, bow=.10, curl=.06, t=.045, nu=16, nv=8, inner=True); vein(s, -.5, .7, (.3, 0, .1), .013, both=True)
    with Chunk("StoreSac", 380, .009, .13) as c: c.b.ball((.06, 0, 0), (.27, .215, .22), .03, tag="sac"); c.b.ball((.14, .02, -.07), (.20, .17, .15), .04, tag="sac"); [spot((.335 - .02 * k * k, .05 * k, .05 - .05 * abs(k)), (1, .2 * k, 0), .016, "EmitTeal", 6) for k in (-1, 0, 1)]
    it = "hive_store"; SS = ((1.1, 1, 1), (.95, 1, 1), (1.15, 1.02, 1.02), (.6, .9, .85), (1.05, 1, 1), (1.12, 1, 1)); put(it, [("StoreFrame", T())], item=it); [put(f"Store_Sac_{i + 1}", [("StoreSac", T(.06, y, z) @ Rot(47 * i, (1, 0, 0)) @ Sc(*SS[i]))], (-.05, y, z), it, it) for i, (y, z) in enumerate(CELL[:6])]
    with Chunk("Dais", 1500, .013, .16, trim=lambda c, n: c.z < -.05) as c:
        b = c.b; b.ball((0, 0, -.06), (1.55, 1.55, .22), .12, tag="creep"); b.ball((0, 0, .08), (.98, .98, .18), .06, tag="flesh"); b.tube([(0, 0, .1), (0, 0, .45), (0, 0, .78), (0, 0, .98)], (.52, .27, .30, .56), .10, tag="flesh"); b.cut_ball((0, 0, 1.12), (.46, .46, .24), .05, tag="wet"); b.tube([(-.55, 0, .1), (-.72, 0, .6), (-.80, 0, 1.2)], [(.55, .22), (.42, .18), (.25, .10)], .12, up=(1, 0, 0), tag="flesh")
        for k in range(6):
            a = 60 * k + 30; b.tube([pol(.24, a, .30), pol(.36, a + 10, .60), pol(.50, a + 20, .93)], (.09, .085, .06), .04, tag="flesh")
            if k not in (2, 3): leaf(pol(.98, a, .02), pol(-.85, a, .42), pol(.45, a, 1), .72, .30, bow=.06, curl=.03, t=.032, mat="shell", nu=9, nv=6)
        for k in range(12): a = 30 * k; spot(pol(.44, a, 1.005), pol(-.6, a, 1), .024, "EmitTeal" if k % 2 else "EmitViolet", 6)
    with Chunk("FanMid") as c: s = leaf((-.62, 0, .35), (-.30, 0, 1), (1, 0, .3), 2.95, .46, bow=.05, curl=.02, t=.060, mat="shell2", nu=20, nv=9, keel=.045, inner=True); vein(s, -.62, .78, (.32, .02, .14), .015, "EmitViolet", both=True)
    with Chunk("FanSide") as c: s = leaf((-.66, .10, .35), (-.26, .42, 1), (1, .10, .3), 2.45, .38, bow=.05, curl=.03, side=-.06, t=.050, mat="shell2", nu=18, nv=8, keel=.035, inner=True); vein(s, -.6, .75, (0, .05, 0), .015)
    with Chunk("FanLow") as c: s = leaf((-.62, .22, .30), (-.18, .95, 1), (1, .15, .3), 1.85, .31, bow=.06, curl=.05, side=-.08, t=.045, mat="shell2", nu=15, nv=7, keel=.03, inner=True); vein(s, -.55, .75, (0, .05, 0), .013); bone([(-.45, .55, .15), (-.35, .95, .75), (-.25, 1.25, 1.25), (-.02, 1.38, 1.75)], (.10, .085, .06, .008), 7, 3, ridge=.12)
    with Chunk("Tendril", 260, .008, .07, [((.5, 0, .9), (.4, 0, 1.6))]) as c: c.b.tube([(.50, 0, .90), (.66, 0, 1.15), (.62, 0, 1.48), (.42, 0, 1.72)], (.070, .055, .042, .020), .02, tag="flesh"); bone([(.44, 0, 1.70), (.36, 0, 1.755), (.27, 0, 1.75)], (.024, .018, .003), 6, 3); leaf((.60, 0, 1.0), (.10, 0, 1), (1, 0, 0), .42, .075, bow=.08, curl=-.12, t=.014, mat="shell", nu=8, nv=4)
    with Chunk("Orb", 420, .006, .07) as c:
        c.b.ball((0, 0, 1.62), (.19, .19, .21), .02, tag="sac"); [c.b.tube([pol(.05, a, 1.86), pol(.185, a + 22, 1.72), pol(.20, a + 44, 1.58), pol(.08, a + 66, 1.40)], (.012, .030, .030, .012), .015, tag="flesh") for a in range(0, 360, 60)]; [spot(pol(.192 - .012 * abs(j), a + 4 - 22 * j, 1.63 + .062 * j), pol(1, a + 4 - 22 * j, .5 * j), .014 - .003 * abs(j), "EmitViolet", 6, 1.5) for a in range(0, 360, 60) for j in (-1, 0, 1)]
    it = "hive_altar"; m = Sc(1, -1, 1); put(it, [("Dais", T()), ("FanMid", T()), ("FanSide", T()), ("FanSide", m), ("FanLow", T()), ("FanLow", m)], item=it); [put(f"Tendril_{k + 1}", [("Tendril", Rz(60 * k))], pol(.50, 60 * k, .92), it, it) for k in range(6)]; put("Altar_Orb", [("Orb", T())], (0, 0, 1.62), it, it)
    ITEM.update(hive_arch=(0, 0), hive_pillar=(0, 4.4), hive_pod_light=(0, 6.6), hive_store=(0, 9.2), hive_altar=(0, 13.6))
def inner_move():
    M = {}; L = 4.; b = lambda t, o=0., k=1: .5 - .5 * math.cos(TAU * (k * t / L - o)); s = lambda t, k=1, o=0.: math.sin(TAU * (k * t / L + o)); K6 = range(6)
    clip_(M, "Idle", L, {**{f"Bulb_{i + 1}": tr(L, 16, scale=lambda t, i=i: 1 + .06 * b(t, i * .17), rot=lambda t, i=i: [(3 * s(t, 1, i / 3), (1, 0, 0)), (2.5 * s(t, 1, i / 3 + .2), (0, 1, 0))]) for i in range(3)}, **{f"Store_Sac_{i + 1}": tr(L, 16, scale=lambda t, i=i: (1 + .07 * b(t, i * .16), 1 + .02 * b(t, i * .16), 1 + .02 * b(t, i * .16))) for i in K6},
        **{f"Tendril_{k + 1}": tr(L, 16, rot=lambda t, k=k: [(4 * s(t, 1, k / 6), tang(60 * k)), (3 * s(t, 1, k / 6 + .25), pol(1, 60 * k))]) for k in K6}, "Altar_Orb": tr(L, 24, rot=lambda t: [(360 * t / L, (0, 0, 1))], pos=lambda t: (0, 0, .035 * s(t)), scale=lambda t: 1 + .03 * b(t, 0, 2))}, True)
    U = 2.6; e = lambda t, a, c: smooth(a, c, t) * (1 - smooth(1.9, 2.55, t))                 # 만지면 촉수가 벌어지고 구슬이 떠올라 빠르게 돈다
    clip_(M, "Use", U, {**{f"Tendril_{k + 1}": tr(U, 26, rot=lambda t, k=k: [(30 * e(t, .1 + .06 * k, .7 + .06 * k), tang(60 * k))]) for k in K6}, "Altar_Orb": tr(U, 39, rot=lambda t: [(720 * smooth(.3, 2.5, t), (0, 0, 1))], pos=lambda t: (0, 0, .28 * e(t, .4, 1.1)), scale=lambda t: 1 + .22 * e(t, .4, 1.1))}, ev=[(.9, "flash")]); return M
ALTAR = ["hive_altar", "Altar_Orb"] + [f"Tendril_{k}" for k in range(1, 7)]
INNER = dict(name="hive_inner", make=inner, move=inner_move, size=4096, ex=.05, marks={"Use": ((1.75, 0, 0), "hive_altar"), "Fx": ((0, 0, 1.65), "hive_altar"), "Light": ((0, 0, .95), "hive_pod_light"), "Out": ((1.3, 0, 0), "hive_store")},
    look=[("arch", (0, 0, 1.8), (1, -.45, .1), 2.4), ("pillar", (0, 4.4, 1.8), (1, -.4, .1), 2.1), ("lamp", (0, 6.6, .55), (1, -.5, .3), .85), ("store", (0, 9.2, 1.2), (1, -.45, .15), 1.7), ("altar", (0, 13.6, 1.5), (1, -.45, .15), 2.1), ("orb", (0, 13.6, 1.4), (1, -.6, .35), 1.)], film=[("Use", ALTAR, (0, .7, 1.4, 2.6), (1, -.5, .3))])

# ====================================================== 돌리기 ======================================================
SETS = dict(egg=EGG, nest=NEST, spire=SPIRE, turret=TURRET, creep=CREEP, wall=WALL, inner=INNER)
COMMON = open(__file__, encoding="utf8").read().split("\n#SETS")[0]
class Skip:
    """구운 뒤 부품 짜임(put)만 다시 읽을 때 Chunk 대신 쓴다. 아무것도 만들지 않는다."""
    def __init__(s, *a, **k): s.b = Body(1.); s.extra = None
    def __enter__(s): return s
    def __exit__(s, *a): return False
def layout(make):
    g = globals(); names = ("S", "bone", "vein", "lined", "orb", "spot", "snap"); keep = {k: g[k] for k in names + ("Chunk",)}; g.update({k: lambda *a, **kw: None for k in names}, Chunk=Skip)
    try: make()
    finally: g.update(keep)
def run(key):
    global CURSOR
    q = SETS[key]; name = q["name"]; out = f"{ROOT}/{name}"; os.makedirs(out, exist_ok=True); size = q["size"]; res = q.get("res", (1100, 900)); ck.KEY = hashlib.md5((COMMON + inspect.getsource(q["make"])).encode()).hexdigest(); [d.clear() for d in (CH, OBJ, ITEM, PARTS, MARK)]; CURSOR = 0.; log("=====", name, STEP)
    if STEP == "anim" or STEP == "full" and ck.resume(name, out, size): ck.start(name, out); layout(q["make"]); bpy.ops.wm.open_mainfile(filepath=f"{out}/{name}_low.blend", load_ui=False)
    else:
        ck.start(name, out); q["make"]()
        if STEP == "look": L = show_hi(); look(L, ("front",), extra=q["look"], samples=32, res=res); [bpy.data.objects.remove(o) for o in L]; ck.mem("그림")
        else: finish_set(name, size, q["ex"])
    O = assemble(STEP != "look"); n3 = {n: len(tris(o.data)) for n, o in O.items()}; log(name, "삼각형", sum(n3.values()), n3); P = {}
    for n, o in O.items(): P.setdefault(OBJ[n]["item"], []).append(np.array([o.matrix_world @ v.co for v in o.data.vertices]))
    for i, v in P.items(): v = np.concatenate(v); log(i or name, "크기(m)", (v.max(0) - v.min(0)).round(2), "바닥", round(float(v[:, 2].min()), 2), "삼각형", sum(n3[n] for n in O if OBJ[n]["item"] == i))
    M = q["move"]() if q["move"] else {}
    if STEP != "look":
        for k, (p, par) in q["marks"].items(): e = bpy.data.objects.new("P_" + k, None); bpy.context.scene.collection.objects.link(e); e.empty_display_size = .05; e.parent = O[par]; e.location = V(p) - OBJ[par]["at"]; MARK.append(e)
        info = {}
        if ITEM: info["items"] = {i: dict(parts=[n for n in O if OBJ[n]["item"] == i], clips={c: dict(length=m["length"], loop=m["loop"], events=m["events"], parts=[n for n in m["tracks"] if OBJ[n]["item"] == i]) for c, m in M.items() if any(OBJ[n]["item"] == i for n in m["tracks"])}) for i in ITEM}
        if M or info: mk.write(ck.OUT, name, M, info)
        bpy.context.view_layer.update(); export(name, O); bpy.ops.wm.save_as_mainfile(filepath=f"{ck.OUT}/{name}.blend")
        if q.get("lods"): lods(name, O, q["lods"])
        look(list(O.values()), ("front",), extra=q["look"], samples=40, res=res, tag="low", mats=False)
    for clip, only, times, frm in q["film"]: film_(M, clip, only or list(O), times, frm)
    log("끝", name)
bad = []
for k in ONLY or SETS:
    try: run(k)
    except Exception: traceback.print_exc(); print("G 실패", k, traceback.format_exc()[-900:].replace("\n", "\nG   ")); bad.append(k)
print("G 모두 끝. 실패:", bad)
