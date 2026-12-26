"""주인공 함선의 실제 외형 메시와 텍스처를 잘라 부서진 개척함 세 척(A 세 토막, B 코부터 박힌 뒷부분, C 옆구리가 뚫린 배)을 만든다. 크레딧을 쓰지 않는다.
사용(빠른 줄): blender -b --python wreck_ship.py -- src            배에서 재료를 줄여 뽑아 둔다(한 번만)
              blender -b --python wreck_ship.py -- build A [그림 이름들]   한 척을 짓고 저장한 뒤 그린다
              blender -b --python wreck_ship.py -- shot A [그림 이름들]    저장한 것을 다시 그리기만 한다
축: 앞 +Y, 위 +Z, 오른쪽 +X (ship_build.py와 같다). 자르기와 휘기는 삼각형 묶음(numpy)에서 한다: 같은 자리의 점은 같은 식으로 움직이므로 틈이 생기지 않는다.
꼭짓점 색 Wear: R 그을림, G 모래 먼지, B 도장 바램, A 1=도장 칠한 번호. 재질은 함선 텍스처를 그대로 쓰고 이 값만 셰이더에서 얹는다(새 텍스처 없음)."""
import bpy, bmesh, sys, os, math, json, time, traceback
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

S = "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad"; OUT = S + "/astro/wrecks"; SRC = OUT + "/src7"; REPO = "C:/코딩/게임개발/AI-project"; TEX = REPO + "/game/Assets/World/Props/ship"; BURNT = REPO + "/game/Assets/World/Props/crash"; GND = REPO + "/game/Assets/World/Ground"
rad = math.radians

# ================= 재료 뽑기 =================
HULLS = dict(hull_bow=(18000, "bow"), hull_mid=(18000, "mid"), hull_stern=(19000, "stern"), tower=(10000, "tower"), hab_body=(9000, "hab"), hab_door=(400, "hab"), pod_arm=(2300, "pod"), pod_body=(5600, "pod"), turret_base=(700, "turret"), turret_top=(2700, "turret"), turret_gun=(1200, "turret"),
             leg_foot=(1700, "leg"), leg_link=(1100, "leg"), leg_mount=(700, "leg"), leg_pcyl=(800, "leg"), leg_prod=(400, "leg"), leg_scyl=(450, "leg"), leg_shin=(900, "leg"), leg_srod=(100, "leg"), leg_thigh=(750, "leg"))
KITS = dict(wall_hangar=420, wall_plain=340, wall_pipe=560, wall_tech=1150, floor=110, ceiling=190, door=340, door_leaf=200, locker=1200, strip=50, truss=260, catwalk=180, rail=110, stair=420, tray=130, reactor=2600, crate=320, container=700, tank=520, bunk=560, bench=560, table=300, rack=520, console=800, chair=500, crane=800, cylinders=600, toolwall=640, monitors=480, galley=700, planter=520, hosereel=350, machine=700, pallet=380, plank=80, helm=800, window=700, wall_low=500, steps=180)

def arrays(me):
    """메시를 삼각형 묶음으로: 자리(T,3,3), 법선(T,3,3), UV(T,3,2), 재질 번호(T)."""
    me.calc_loop_triangles(); T = len(me.loop_triangles); nv = len(me.vertices)
    v = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    a = np.empty(T * 3, np.int32); me.loop_triangles.foreach_get("vertices", a); l = np.empty(T * 3, np.int32); me.loop_triangles.foreach_get("loops", l); m = np.empty(T, np.int32); me.loop_triangles.foreach_get("material_index", m)
    n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); n = n.reshape(-1, 3)
    u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", u); u = u.reshape(-1, 2)
    return v[a].reshape(-1, 3, 3), n[l].reshape(-1, 3, 3), u[l].reshape(-1, 3, 2), m

def islands(me, tiny):
    """tiny보다 작은 떨어진 조각(볼트, 살)을 지운다."""
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.faces.index_update(); seen = set(); kill = []
    for f0 in bm.faces:
        if f0.index in seen: continue
        st, isl = [f0], []; seen.add(f0.index)
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g)
        P = np.array([v.co for f in isl for v in f.verts])
        if np.linalg.norm(np.ptp(P, 0)) < tiny: kill += isl
    if len(kill) < len(bm.faces): bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me); bm.free()

def boxy(me, want, tiny, name=""):
    """모따기 든 상자 덩어리를 12면 상자로 다시 세운다(합쳐 줄이면 얇은 판이 모래시계 꼴로 접힌다). 상자가 아닌 덩어리만 모양을 지키며 줄인다. 반환: P, N, U, 재질 번호."""
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.faces.index_update(); ul = bm.loops.layers.uv.active; seen = set(); rest = []; P, N, U, M = [], [], [], []; nb = 0
    for f0 in list(bm.faces):
        if f0.index in seen: continue
        st, isl = [f0], []; seen.add(f0.index)
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g)
        V = np.array([v.co for f in isl for v in f.verts]); size = np.linalg.norm(np.ptp(V, 0))
        if size < tiny: continue
        ar = np.array([f.calc_area() for f in isl]); nn = np.array([f.normal for f in isl]); a = nn[ar.argmax()]; k = np.abs(nn @ a) < .05
        if not k.any(): rest.append(isl); continue
        b = nn[np.nonzero(k)[0][ar[k].argmax()]]; b = b - a * (a @ b); b /= np.linalg.norm(b); F = np.array([a, b, np.cross(a, b)]); Q = V @ F.T; lo, hi = Q.min(0), Q.max(0); d = hi - lo; box = 2 * (d[0] * d[1] + d[1] * d[2] + d[2] * d[0])
        sides = [(i, s_, nn @ F[i] * s_ > .97) for i in range(3) for s_ in (1, -1)]; on = sum(ar[m].sum() for *_, m in sides)
        if on < .72 * ar.sum() or not .62 < ar.sum() / box < 1.12 or any(m.any() and ar[m].sum() < .78 * d[(i + 1) % 3] * d[(i + 2) % 3] for i, _, m in sides if i == d.argmin()): rest.append(isl); continue
        nb += 1
        for i, s_, m in sides:
            u, v = (i + 1) % 3, (i + 2) % 3; full = d[u] * d[v]
            if not m.any() or ar[m].sum() < .25 * full: continue
            ix = np.nonzero(m)[0]; best = isl[ix[ar[ix].argmax()]]; L = list(best.loops); A_ = np.array([[*(F[[u, v]] @ np.array(l.vert.co)), 1] for l in L]); B_ = np.array([l[ul].uv for l in L]); X = np.linalg.lstsq(A_, B_, rcond=1e-5)[0]; c = np.zeros((4, 3)); c[:, i] = hi[i] if s_ > 0 else lo[i]; c[:, u] = [lo[u], hi[u], hi[u], lo[u]]; c[:, v] = [lo[v], lo[v], hi[v], hi[v]]
            if s_ < 0: c = c[::-1]
            uv = np.c_[c[:, [u, v]], np.ones(4)] @ X; w = c @ F
            for t in ((0, 1, 2), (0, 2, 3)): P.append(w[list(t)]); U.append(uv[list(t)]); N.append([F[i] * s_] * 3); M.append(best.material_index)
    nr = sum(len(f.verts) - 2 for i in rest for f in i); out = [np.array(x).reshape(-1, 3, k) for x, k in ((P, 3), (N, 3), (U, 2))] + [np.array(M, np.int32)]
    if rest:
        keep = {f for i in rest for f in i}; bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES"); m2 = bpy.data.meshes.new("t"); bm.to_mesh(m2); [m2.materials.append(x) for x in me.materials]; o = bpy.data.objects.new("t", m2); bpy.context.scene.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, max(.10, max(want * .9, (24 if name.startswith(("wall", "locker", "door")) else 12) * len(rest)) / nr)); d.use_collapse_triangulate = True; r = arrays(bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))); bpy.data.objects.remove(o); out = [np.concatenate([x, y]) for x, y in zip(out, r)]
    bm.free(); return out, (nb, len(rest), nr)
def cull(me, rays=22):
    """밖에서 절대 보이지 않는 속 면을 지운다: 면마다 바깥 반구로 빛줄기를 쏴 모두 막히면 속 면이다."""
    bm = bmesh.new(); bm.from_mesh(me); t = BVHTree.FromBMesh(bm); rng = np.random.default_rng(3); D = rng.normal(size=(rays * 2, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; D = [Vector(d) for d in D]; kill = []
    for f in bm.faces:
        c = f.calc_center_median() + f.normal * .004; free = False
        for d in D:
            k = d.dot(f.normal)
            if k < 0: d = -d; k = -k
            if k > .05 and t.ray_cast(c, d, 60)[0] is None: free = True; break
        if not free: kill.append(f)
    n = len(bm.faces); bmesh.ops.delete(bm, geom=kill, context="FACES"); bm.to_mesh(me); bm.free(); return n, len(kill)

def src():
    os.makedirs(SRC, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=S + "/ship/ship.blend"); scn = bpy.context.scene; T0 = time.time()
    for name, (want, mat) in list(HULLS.items()) + [(k, (v, None)) for k, v in KITS.items()]:
        if os.path.exists(f"{SRC}/{name}.npz"): continue
        me = bpy.data.meshes[name].copy()
        if not mat:
            (P, N, U, M), info = boxy(me, want, name=name, tiny=dict(strip=.32, ceiling=.32, catwalk=.25, tray=.25, truss=.2, rail=.15, floor=.13, door=.13).get(name, .13 if name in ("wall_plain", "wall_hangar", "wall_pipe", "wall_tech") else .10)); names = [x.name.split(".")[0] for x in me.materials]; np.savez(f"{SRC}/{name}.npz", P=P, N=N, U=U, M=M, mats=np.array(names)); print("G", name, "→", len(P), "상자·나머지·나머지 면", info); continue
        info = cull(me); o = bpy.data.objects.new("t", me); scn.collection.objects.link(o); n = sum(len(p.vertices) - 2 for p in me.polygons); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, want / n); d.use_collapse_triangulate = True
        m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); P, N, U, M = arrays(m); np.savez(f"{SRC}/{name}.npz", P=P, N=N, U=U, M=M, mats=np.array([mat])); print("G", name, n, "→", len(P), "속 면", info, round(time.time() - T0)); bpy.data.objects.remove(o)

def layout():
    """배 안 모듈과 바깥 부품이 실제로 놓인 자리를 적어 둔다."""
    bpy.ops.wm.open_mainfile(filepath=S + "/ship/ship.blend"); L = [dict(name=o.name, mesh=o.data.name, m=[list(r) for r in o.matrix_world]) for o in bpy.data.objects if o.type == "MESH"]
    json.dump(L, open(SRC + "/layout.json", "w")); print("G 자리", len(L))

# ================= 삼각형 묶음 =================
# X (T,3,16): 자리 0:3, 법선 3:6, UV 6:8, Wear 8:12, 자른 변 표시 12, 원래 자리 13:16
MATS = ["bow", "mid", "stern", "tower", "hab", "pod", "turret", "leg", "kit_wall", "kit_deck", "kit_prop", "kit_heavy", "kit_deco", "prop_tank", "prop_console", "burnt", "melt", "insul", "cable", "dead", "stencil", "kit_detail", "primer", "tower_dead", "bow_dead"]
MI = {n: i for i, n in enumerate(MATS)}; HULLM = [MI[n] for n in MATS[:8] + ["tower_dead", "bow_dead"]]
class Soup:
    def __init__(s, X, M): s.X, s.M = X, M
    def __len__(s): return len(s.M)
    P = property(lambda s: s.X[..., 0:3]); N = property(lambda s: s.X[..., 3:6]); U = property(lambda s: s.X[..., 6:8]); W = property(lambda s: s.X[..., 8:12])
    def take(s, m): return Soup(s.X[m].copy(), s.M[m].copy())
    def copy(s): return Soup(s.X.copy(), s.M.copy())
def cat(L): L = [g for g in L if g is not None and len(g)]; return Soup(np.concatenate([g.X for g in L]), np.concatenate([g.M for g in L])) if L else Soup(np.zeros((0, 3, 16)), np.zeros(0, int))
def soup(P, N=None, U=None, mat="burnt", w=(0, 0, 0, 0)):
    P = np.asarray(P, float).reshape(-1, 3, 3); X = np.zeros((len(P), 3, 16)); X[..., 0:3] = X[..., 13:16] = P
    if N is None: n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; N = np.repeat(n[:, None], 3, 1)
    X[..., 3:6] = N; X[..., 6:8] = boxuv(P, X[..., 3:6]) if U is None else U; X[..., 8:12] = w; return Soup(X, np.full(len(P), MI[mat]))
def boxuv(P, N, k=2.4):
    a = np.abs(N.mean(1)).argmax(1); U = np.empty(P.shape[:2] + (2,))
    for i, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))): m = a == i; U[m, :, 0] = P[m][..., u] / k; U[m, :, 1] = P[m][..., v] / k
    return U
_c = {}
def load(name):
    if name not in _c:
        d = np.load(f"{SRC}/{name}.npz"); X = np.zeros((len(d["P"]), 3, 16)); X[..., 0:3] = X[..., 13:16] = d["P"]; X[..., 3:6] = d["N"]; X[..., 6:8] = d["U"]
        ids = [MI.get(str(n), MI["dead"] if str(n) not in ("Glass", "Frost") else -1) for n in d["mats"]]; M = np.array(ids)[np.minimum(d["M"], len(ids) - 1)]; k = M >= 0; _c[name] = Soup(X[k], M[k])
    return _c[name].copy()
def mov(g, m, base=False):
    """행렬로 옮긴다. 거울 대칭이면 면 방향도 뒤집는다."""
    m = np.array(m, float); R = m[:3, :3]; g = g.copy(); g.X[..., 0:3] = g.P @ R.T + m[:3, 3]; n = g.N @ np.linalg.inv(R); g.X[..., 3:6] = n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12)
    if np.linalg.det(R) < 0: g.X = g.X[:, ::-1].copy()
    if not base: g.X[..., 13:16] = g.P
    return g
def clip(g, F):
    """F(자리) < 0인 쪽만 남긴다. 새로 생긴 변에는 표시(12번)를 남긴다."""
    if not len(g): return g
    f = F(g.P.reshape(-1, 3)).reshape(-1, 3); f = np.where(np.abs(f) < 1e-6, 1e-6, f); ins = f < 0; c = ins.sum(1); out = [g.take(c == 3)]
    def roll(m, k):                                                                       # k번 꼭짓점이 0번으로 오게 돌린다
        i = (np.arange(3)[None] + k[:, None]) % 3; r = np.arange(m.sum())[:, None]; return g.X[m][r, i], f[m][r, i], g.M[m]
    def cutpt(a, b, fa, fb): t = (fa / (fa - fb))[:, None]; q = a + (b - a) * t; q[:, 12] = 1; return q
    m = c == 1
    if m.any(): X, h, M = roll(m, ins[m].argmax(1)); ab = cutpt(X[:, 0], X[:, 1], h[:, 0], h[:, 1]); ac = cutpt(X[:, 0], X[:, 2], h[:, 0], h[:, 2]); out.append(Soup(np.stack([X[:, 0], ab, ac], 1), M))
    m = c == 2
    if m.any():
        X, h, M = roll(m, (~ins[m]).argmax(1)); ab = cutpt(X[:, 0], X[:, 1], h[:, 0], h[:, 1]); ac = cutpt(X[:, 0], X[:, 2], h[:, 0], h[:, 2])
        out += [Soup(np.stack([ab, X[:, 1], X[:, 2]], 1), M), Soup(np.stack([ab, X[:, 2], ac], 1), M)]
    return cat(out)
def refine(g, F, band, L, it=6):
    """F가 0에 가까운 띠 안의 긴 변을 반으로 나눈다. 변마다 따로 정하므로 이웃과 어긋나지 않는다."""
    for _ in range(it):
        A = g.X; B = np.roll(A, -1, 1); mid = (A + B) / 2; ln = np.linalg.norm(A[..., :3] - B[..., :3], axis=-1); k = ln > L; f = np.full(ln.shape, 9e9)
        if k.any(): f[k] = F(mid[k][:, :3])
        k &= (np.abs(f) < band + ln * .5); c = k.sum(1)
        if not c.any(): break
        out = [g.take(c == 0)]
        def roll(m, s): i = (np.arange(3)[None] + s[:, None]) % 3; r = np.arange(m.sum())[:, None]; return A[m][r, i], mid[m][r, i], g.M[m]
        T = lambda *v: np.stack(v, 1)
        m = c == 1
        if m.any(): X, q, M = roll(m, k[m].argmax(1)); out += [Soup(T(X[:, 0], q[:, 0], X[:, 2]), M), Soup(T(q[:, 0], X[:, 1], X[:, 2]), M)]
        m = c == 2
        if m.any(): X, q, M = roll(m, ((~k[m]).argmax(1) + 1) % 3); out += [Soup(T(q[:, 0], X[:, 1], q[:, 1]), M), Soup(T(X[:, 0], q[:, 0], q[:, 1]), M), Soup(T(X[:, 0], q[:, 1], X[:, 2]), M)]
        m = c == 3
        if m.any(): X, q, M = A[m], mid[m], g.M[m]; out += [Soup(T(X[:, 0], q[:, 0], q[:, 2]), M), Soup(T(q[:, 0], X[:, 1], q[:, 1]), M), Soup(T(q[:, 2], q[:, 1], X[:, 2]), M), Soup(T(q[:, 0], q[:, 1], q[:, 2]), M)]
        g = cat(out)
    return g
def warp(g, fn):
    """점마다 fn으로 옮기고 법선은 둘레 두 점을 함께 옮겨 다시 구한다."""
    p = g.P.reshape(-1, 3).copy(); n = g.N.reshape(-1, 3); a = np.where(np.abs(n[:, :1]) < .8, [[1., 0, 0]], [[0, 1., 0]]); t = np.cross(n, a); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-12; b = np.cross(n, t); e = .03
    q = fn(p); u, v = fn(p + t * e) - q, fn(p + b * e) - q; m = np.cross(u, v); ln = np.linalg.norm(m, axis=1); lu, lv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1); ok = (ln > e * e * .15) & (lu < 3 * e) & (lv < 3 * e)
    r = np.where(ok[:, None], m / (ln[:, None] + 1e-12), n); g = g.copy(); g.X[..., :3] = q.reshape(-1, 3, 3); g.X[..., 3:6] = r.reshape(-1, 3, 3); return g
def weld(P, d=1e-3):
    k = np.round(P.reshape(-1, 3) / d).astype(np.int64); k -= k.min(0); r = k.max(0) + 1; h = (k[:, 0] * r[1] + k[:, 1]) * r[2] + k[:, 2]; _, first, inv = np.unique(h, return_index=True, return_inverse=True); return first, inv
EDGE = 1.0                                                                                # 찢긴 외판 가장자리 두께의 배수(걸어 들어가는 앞머리는 wreck_bow.py가 키운다)
def rim(g, t=.08, soot=.3, depth=None, calm=None):
    """자른 변에 판 두께를 세우고, 찢긴 자리 둘레에는 안쪽 판을 덧대 두께가 보이게 한다(안으로 갈수록 외피에 붙어 사라진다)."""
    if not len(g): return g
    _, inv = weld(g.P); I = inv.reshape(-1, 3); fn = np.cross(g.P[:, 1] - g.P[:, 0], g.P[:, 2] - g.P[:, 0]); vn = np.zeros((I.max() + 1, 3)); [np.add.at(vn, I[:, k], fn) for k in range(3)]; vn /= np.linalg.norm(vn, axis=1)[:, None] + 1e-12; AN = vn[I]
    J = np.roll(I, -1, 1); lo, hi = np.minimum(I, J), np.maximum(I, J); key = lo.astype(np.int64) * (I.max() + 1) + hi; _, ix, cn = np.unique(key.ravel(), return_inverse=True, return_counts=True); single = (cn[ix] == 1).reshape(-1, 3)
    E = g.X[..., 12] > .999; T, e = np.nonzero(single & E & np.roll(E, -1, 1)); out = []
    if len(T):
        a, b = g.P[T, e], g.P[T, (e + 1) % 3]; an, bn = AN[T, e], AN[T, (e + 1) % 3]; c = g.P[T].mean(1); tk = lambda p: np.clip(.030 + .030 * n3(p * 2.7, 71) + .010 * (n3(p * 11, 72) - .5), .03, .06) * (EDGE if t > .045 else t / .045); pi, qi = a - an * tk(a)[:, None], b - bn * tk(b)[:, None]; n = np.cross(b - a, pi - a); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; sg = np.where((((a + b) / 2 - c) * n).sum(1) >= 0, 1, -1); n *= sg[:, None]; ln = np.linalg.norm(b - a, axis=1); u0 = a @ [.31, .37, .29]; u1 = u0 + ln * np.sign((b - a) @ [.31, .37, .29]) * .5; z = np.zeros(len(T))
        q = np.concatenate([np.stack([a, b, qi], 1), np.stack([a, qi, pi], 1)]); uv = np.concatenate([np.stack([np.stack([u0, z], 1), np.stack([u1, z], 1), np.stack([u1, z + t], 1)], 1), np.stack([np.stack([u0, z], 1), np.stack([u1, z + t], 1), np.stack([u0, z + t], 1)], 1)]); fl = np.concatenate([sg, sg]) < 0; q[fl] = q[fl][:, ::-1]; uv[fl] = uv[fl][:, ::-1]
        out.append(soup(q, np.repeat(np.concatenate([n, n])[:, None], 3, 1), None, "kit_detail", (soot, .05, 0, 0))); m_ = (a + b) / 2; pk = np.tile(np.minimum(n3(m_ * 1.9, 73), 9 if calm is None else np.where(calm(m_) < 2.2, .45, 9)), 2); e_ = out[-1]; e_.X[..., 6:8] = np.where((pk > .56)[:, None, None], banduv(uv[..., 0], uv[..., 1], "steel"), np.where((pk > .40)[:, None, None], banduv(uv[..., 0], uv[..., 1], "edged"), banduv(uv[..., 0], uv[..., 1], "edge"))); sv = np.concatenate([g.X[T, e, 8], g.X[T, e, 8]]); e_.X[..., 8] = np.clip(np.maximum(soot * .6, sv[:, None]) + (np.tile(n3(m_ * 3.1, 74), 2) - .5)[:, None] * .5 + (0 if calm is None else .30 * (calm(m_) < 1.2)[np.tile(np.arange(len(m_)), 2)][:, None]), .05, .95)
        hem = (n3(m_ * .85, 75) > .645) & (True if calm is None else calm(g.X[T, e, 13:16]) > 1.2)                                                       # 군데군데 판이 바깥이나 안으로 접혀 겹친다
        if hem.any():
            a, b, c, an, bn, T_, e1 = a[hem], b[hem], c[hem], an[hem], bn[hem], T[hem], e[hem]; w_ = (a + b) / 2 - c; ed = b - a; ed /= np.linalg.norm(ed, axis=1)[:, None] + 1e-9; w_ -= ed * (w_ * ed).sum(1)[:, None]; w_ /= np.linalg.norm(w_, axis=1)[:, None] + 1e-9; sd = np.where(n3((a + b) * .3, 76) > .42, 1., -1.)[:, None]; H = lambda p, nn: (lambda k: (p + w_ * (.05 + .05 * k)[:, None] + nn * sd * (.05 + .06 * k)[:, None], p - w_ * (.06 + .34 * k * hsh(np.floor((p @ [3.1, 3.7, 2.9])), 5))[:, None] + nn * sd * (.07 + .20 * k)[:, None]))(n3(p * 3.3, 77))
            a1, a2 = H(a, an); b1, b2 = H(b, bn); q = np.concatenate([np.stack([a, b, b1], 1), np.stack([a, b1, a1], 1), np.stack([a1, b1, b2], 1), np.stack([a1, b2, a2], 1)]); ua, ub = g.X[T_, e1, 6:8], g.X[T_, (e1 + 1) % 3, 6:8]; uv = np.concatenate([np.stack([ua, ub, ub], 1), np.stack([ua, ub, ua], 1), np.stack([ua, ub, ub], 1), np.stack([ua, ub, ua], 1)]); h = soup(q, None, uv, "burnt", (.3, .05, 0, 0)); h.M[:] = np.tile(g.M[T_], 4); h.X[..., 8:12] = np.tile(g.X[T_, e1, 8:12], (4, 1))[:, None]; h.X[..., 11] = .9; out.append(h)
    if depth is not None:
        k = (depth < .95).all(1)
        if k.any(): h = g.take(k); w = (.045 * (1 - sst(.4, .95, depth[k])))[..., None]; h.X[..., :3] -= AN[k] * w; h.X[..., 3:6] *= -1; h.X[..., 6:8] = boxuv(h.P, h.N); h.M[:] = MI["primer"]; h.X[..., 8] *= .8; h.X = h.X[:, ::-1].copy(); out.append(h)
    return cat(out)

# ================= 잡음 =================
def hsh(i, s): v = np.sin(i * 127.1 + s * 311.7) * 43758.5453; return v - np.floor(v)
def n1(x, s): i = np.floor(x); f = x - i; f = f * f * (3 - 2 * f); return hsh(i, s) * (1 - f) + hsh(i + 1, s) * f
def n3(P, s=0):
    i = np.floor(P); f = P - i; f = f * f * (3 - 2 * f); r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): v = np.sin((i[..., 0] + a) * 127.1 + (i[..., 1] + b) * 311.7 + (i[..., 2] + c) * 74.7 + s * 53.3) * 43758.5453; r = r + (v - np.floor(v)) * (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
    return r
def fbm(P, s=0): return n3(P, s) * .55 + n3(P * 2.1, s + 7) * .3 + n3(P * 4.3, s + 13) * .15
def sst(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def saw(u, s, w): i = np.floor(u / w); f = u / w - i; c = .25 + .5 * hsh(i, s + 3); return hsh(i, s) * np.where(f < c, f / c, (1 - f) / (1 - c))
def rip(u, s):
    """뜯긴 가장자리: 큰 굽이, 둥글게 베어 물린 자리, 잔 톱니를 크기별로 섞는다."""
    r = (n1(u / 1.15, s) - .5) * 1.1
    for w, a in ((.95, .62), (.37, .24)): i = np.floor(u / w + .4 * n1(u / 2, s + 1)); f = u / w + .4 * n1(u / 2, s + 1) - i; r = r + a * hsh(i, s + 2 + w) ** 2 * np.sqrt(np.maximum(0, 4 * f * (1 - f))) - a * .2
    return r + (n1(u / .15, s + 9) - .5) * .10
AX = 10.0                                                                                 # 선체 축 높이
def arc(P): return np.arctan2(P[:, 2] - AX, P[:, 0]) * 7.5
def out_dir(P): r = np.stack([P[:, 0], np.zeros(len(P)), P[:, 2] - AX], 1); return r / (np.linalg.norm(r, axis=1)[:, None] + 1e-6)

# ================= 부서진 자리 =================
class Cut:
    """배를 가로지르는 찢긴 단면. s=1이면 y < y0 쪽이 남는다. eat: 외피가 골조보다 더 뜯겨 나간 정도."""
    def __init__(c, y0, s, seed, amp=1.0, eat=2.2, petal=1.0): c.y0, c.s, c.seed, c.amp, c.eat, c.pt = y0, s, seed, amp, eat, petal
    def low(c, u): return (n1(u / 5.2, c.seed) - .5) * 2.6 * c.amp - c.eat * sst(.45, .75, n1(u / 3.7 + 9, c.seed + 1))
    def J(c, u): w = 1.7; return c.low(u) + (hsh(np.floor(u / w + .3 * n1(u, c.seed)), c.seed + 2) - .5) * 1.5 * c.amp + rip(u, c.seed + 4) * c.amp
    def f(c, P): return c.s * (P[:, 1] - c.y0) - c.J(arc(P))
    def inner(c, P): return c.s * (P[:, 1] - c.y0) - .1 - (fbm(P * np.array([.55, 0, .7]) + 3, c.seed + 8) - .5) * 3.8 * c.amp - (hsh(np.floor(arc(P) / 2.6 + .5 * n1(P[:, 2] * 1.3, c.seed)), c.seed + 9) - .62) * 3.0 * np.where(P[:, 2] > 6.2, 1, .25) - (saw(P[:, 0] + P[:, 2] * .7, c.seed, .43) - .5) * .4
    def frame(c, P): return c.s * (P[:, 1] - c.y0) - .7 - (n1(arc(P) / 1.3, c.seed + 11) - .5) * 3.4 * c.amp - (hsh(np.floor(arc(P) / 3.1), c.seed + 12) - .5) * 1.6
    def depth(c, P): return np.maximum(0, -(c.s * (P[:, 1] - c.y0) - c.low(arc(P))))
    def push(c, P):
        u = arc(P); a = (n1(u / 2.6, c.seed + 20) - .42) * 2.4 * c.pt; d = c.depth(P); e = np.exp(-(d / 1.15) ** 1.3); o = out_dir(P); r = o * (a * e)[:, None]; r[:, 1] = -c.s * np.abs(a) * e * .35; r += (o * (((fbm(P * .9, c.seed) - .5) * .75) * np.exp(-d / 2.6))[:, None]); return r
    def soot(c, P): return (np.exp(-c.depth(P) / 1.6) * .55 + np.exp(-c.depth(P) / 5) * .25 * n1(arc(P) / 2, c.seed + 30)) * getattr(c, "sk", 1)
class Breach:
    """옆구리가 크게 뚫린 자리. side=+1 오른쪽. 가운데(y, z)와 반폭(a, b)."""
    def __init__(c, y, z, a, b, side, seed, petal=1.0, eat=1.0, deep=3.0): c.y, c.z, c.a, c.b, c.side, c.seed, c.pt, c.eat, c.deep = y, z, a, b, side, seed, petal, eat, deep
    def e(c, P): u, v = (P[:, 1] - c.y) / c.a, (P[:, 2] - c.z) / c.b; r = (np.abs(u) ** 2.6 + np.abs(v) ** 2.6) ** (1 / 2.6); return (1 - r) * min(c.a, c.b), np.arctan2(v, u) * (c.a + c.b) / 2
    way = None                                                                               # 걸어 들어가는 길 (y, 반폭, 바닥 z, 위 z)
    def win(c, d, P, x, low=0.):
        if c.way: y, h, z0, z1 = c.way; d = np.maximum(d, np.minimum(np.minimum(h - np.abs(P[:, 1] - y), z1 - P[:, 2]), (P[:, 2] - z0 + low) * 3) + (n3(P * 1.3, c.seed + 5) - .5) * .5)
        return np.minimum(d, P[:, 0] * c.side - x)
    def f(c, P): d, u = c.e(P); return c.win(d + (n1(u / 3.1, c.seed) - .5) * 2.0 * c.eat + (hsh(np.floor(u / 1.6), c.seed + 2) - .5) * 1.3 + rip(u, c.seed + 4), P, c.deep, 1.6)
    def inner(c, P): d, u = c.e(P); return c.win(d - .9 + (fbm(P * .6, c.seed + 8) - .5) * 2.6, P, c.deep - .5)
    def frame(c, P): d, u = c.e(P); return c.win(d - 1.3 + (n1(u / 1.2, c.seed + 11) - .5) * 2.4, P, c.deep, 1.6)
    def depth(c, P): d, u = c.e(P); return np.where(P[:, 0] * c.side > c.deep - 1, np.maximum(0, -d), 99.)
    def push(c, P):
        d, u = c.e(P); dp = c.depth(P); a = (n1(u / 2.4, c.seed + 20) - .35) * 2.2 * c.pt; e = np.exp(-(dp / 1.2) ** 1.3); r = np.zeros_like(P); r[:, 0] = c.side * (a * e + (fbm(P * .8, c.seed) - .5) * .9 * np.exp(-dp / 3)); return r
    def soot(c, P): dp = c.depth(P); return np.exp(-dp / 1.8) * .6
class Wound:
    """정체 모를 공격의 상처. 세 척 모두 같은 방식: 큰 구멍 하나와 그 옆의 작은 구멍. 밖에서 맞아 철판이 갈래로 찢기고 안으로 꺾였다. 갈래 수와 모양은 구멍마다 다르다."""
    R = 1.15
    def __init__(c, at, d, roll=0.0, seed=1):
        c.at = np.array(at, float); c.d = np.array(d, float); c.d /= np.linalg.norm(c.d); up = np.array([0, 1., 0]); a = up - c.d * up.dot(c.d); a /= np.linalg.norm(a); b = np.cross(c.d, a); q = rad(roll); c.a, c.b = a * math.cos(q) + b * math.sin(q), b * math.cos(q) - a * math.sin(q); c.seed = seed; q = np.random.default_rng(seed); c.H = []
        L = [(0., 0., c.R)]; th = q.uniform(-.5, 1.2)
        for i in range(int(q.integers(1, 4))): r = q.uniform(.2, .42); k = 2.0 + .75 * i + q.uniform(0, .3); L.append((k * math.cos(th), k * math.sin(th), r)); th += q.uniform(-.35, .35)
        for i, (x, y, r) in enumerate(L):
            n = int(q.integers(5, 8)) if i == 0 else int(q.integers(3, 6)); w = q.uniform(.55, 1.5, n); e = np.r_[0, np.cumsum(w)] / w.sum() * 2 * np.pi + q.uniform(0, 6.28); half = np.diff(e) / 2; hg = r * q.uniform(.80, 1.12, n) * (1 + .20 * np.cos(2 * (e[:-1] + half) + q.uniform(0, 6)))   # 갈래마다 접히는 선까지의 거리
            th_ = np.radians(q.uniform(62, 150, n)); out = q.uniform(size=n) < .22; th_[out] = -np.radians(q.uniform(35, 75, out.sum())); reach = np.maximum(hg / np.cos(np.minimum(half, 1.0)), 0); c.H.append(dict(x=x, y=y, r=r, n=n, e=e, mid=e[:-1] + half, half=half, h=hg, th=th_, rc=r * q.uniform(.10, .42, n), tip=r * q.uniform(.05, .52, n), slit=np.maximum(reach, np.roll(reach, 1)) * q.uniform(1.04, 1.30, n), i=i))
    def uvw(c, P): q = P - c.at; return q @ c.a, q @ c.b, q @ c.d
    def sect(c, o, u, v): ph = np.arctan2(v - o["y"], u - o["x"]); r = np.hypot(u - o["x"], v - o["y"]); f = (ph - o["e"][0]) % (2 * np.pi) + o["e"][0]; k = np.clip(np.searchsorted(o["e"], f, "right") - 1, 0, o["n"] - 1); return r, f, k
    def cut(c, u, v):
        """잘려 나간 자리: 가운데 들쭉날쭉한 구멍과 갈래 사이의 틈. 안쪽이 +."""
        D = np.full(len(u), -99.)
        for o in c.H:
            r, f, k = c.sect(o, u, v); z = r * (f - o["mid"][k]) / o["r"]; D = np.maximum(D, o["tip"][k] + o["r"] * (.20 * (saw(z * o["r"] + k * 3.1, c.seed + 5, .42 * o["r"] + .05) - .4) + .30 * (n1(z * 2.3 + k * 7, c.seed) - .5)) - r)
            for m, a in enumerate(o["e"][:-1]): dx, dy = u - o["x"], v - o["y"]; al = dx * math.cos(a) + dy * math.sin(a); ac = -dx * math.sin(a) + dy * math.cos(a) + (n1(al * 5 / o["r"] + m * 9, c.seed + 3) - .5) * .16 * o["r"]; L = o["slit"][m]; D = np.maximum(D, np.minimum((.10 * o["r"] + .015) * (1 - al / L) - np.abs(ac), al))
        return D
    def dist(c, P, k=1.0):
        """접히는 선을 이은 바깥 테두리까지: 안쪽이 +."""
        u, v, w = c.uvw(P); D = np.full(len(u), -99.)
        for o in c.H: r, f, m = c.sect(o, u, v); D = np.maximum(D, o["h"][m] * k - r * np.cos(f - o["mid"][m]))
        return D, w
    def f(c, P): u, v, w = c.uvw(P); return np.minimum(c.cut(u, v), 1.7 - np.abs(w))
    def inner(c, P): d, w = c.dist(P, .9); return np.minimum(d + (n3(P * 1.9, c.seed) - .5) * .5, np.minimum(w + 2, 7.5 - w))
    def frame(c, P): d, w = c.dist(P, 1.0); return np.minimum(d - .25 + (n3(P * 2.3, c.seed + 1) - .5) * .9, np.minimum(w + 2, 7.5 - w))
    def dish(c, P): d, w = c.dist(P); return c.d[None] * (np.where(np.abs(w) < 1.7, .26 * np.exp(-np.maximum(0, -d) / .5), 0) * (.5 + n3(P * 1.7, c.seed + 8)))[:, None]
    def push(c, P):
        """갈래를 접히는 선에서 꺾는다: 대부분 안으로, 몇 갈래는 밖으로."""
        u, v, w = c.uvw(P); R_ = c.dish(P); ok = np.abs(w) < 1.7
        for o in c.H:
            r, f, k = c.sect(o, u, v); s = o["h"][k] - r * np.cos(f - o["mid"][k]); m = ok & (s > 0) & (r < o["r"] * 1.6)
            if not m.any(): continue
            k, s, t = k[m], s[m], (r * np.sin(f - o["mid"][k]))[m]; T_, rc = o["th"][k], o["rc"][k]; sg = np.sign(T_); T_ = np.abs(T_) * (1 + .35 * t / o["r"]); L = rc * T_; ph = np.minimum(s / rc, T_); x = rc * np.sin(ph) + np.maximum(0, s - L) * np.cos(T_); z = rc * (1 - np.cos(ph)) + np.maximum(0, s - L) * np.sin(T_); z = z + (saw(s + t * .6, c.seed + 2, .47) - .5) * .05 * o["r"] * np.minimum(1, s / .2); mi = o["mid"][k]; e = c.a[None] * np.cos(mi)[:, None] + c.b[None] * np.sin(mi)[:, None]; R_[m] += e * (s - x)[:, None] + c.d[None] * (sg * z)[:, None]
        return R_
    def depth(c, P): d, w = c.dist(P); return np.where(np.abs(w) < 2.0, np.maximum(0, -d), 99.)
    def sat(c, P):
        """갈래와 틈의 거리(잘게 나눌 자리)."""
        u, v, w = c.uvw(P); d, _ = c.dist(P); return np.where(np.abs(w) < 1.7, d, -99)
    def soot(c, P): d, w = c.dist(P); d = np.maximum(0, -d); u, v, _ = c.uvw(P); ph = np.arctan2(v, u); return (np.exp(-d / .28) * .60 + np.exp(-d / (.55 + 1.9 * n1(ph * 3.2 + 20, c.seed) ** 2)) * .30) * (1 - sst(.9, 2.6, np.abs(w)))
    def core(c, skin):
        """구멍 속 한 벌(세 척이 함께 쓴다). 밖에서 안으로: 세로 보와 그 사이 단열재 → 갈비 → 관과 전선 받침 → 설비 벽. 모두 둘레로 이어지고 구멍 앞에서만 끊겨 안으로 휜다."""
        t = tree(skin); q = np.random.default_rng(c.seed + 90); L = []; E = 2.5
        g_ = np.linspace(-2.3, 2.3, 11); S_ = []
        for u in g_:
            for v in g_:
                h = t.ray_cast(Vector(c.at + c.a * u + c.b * v - c.d * 2.2), Vector(c.d), 4.5)[0]
                if h is not None: S_.append((u, v, float((np.array(h) - c.at) @ c.d)))
        if len(S_) < 12: return cat([])
        S_ = np.array(S_); md = np.median(S_[:, 2]); S_ = S_[np.abs(S_[:, 2] - md) < .9]; B_ = lambda u, v: np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1); co = np.linalg.lstsq(B_(S_[:, 0], S_[:, 1]), S_[:, 2], rcond=None)[0]; co[0] += np.quantile(S_[:, 2] - B_(S_[:, 0], S_[:, 1]) @ co, .85) + .05      # 외피 뒤를 따라가는 매끈한 면
        def pt(u, v, k): u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float)); return c.at + u[..., None] * c.a + v[..., None] * c.b + (B_(u, v) @ co + k)[..., None] * c.d
        rr = lambda P: np.hypot((P - c.at) @ c.a, (P - c.at) @ c.b) / c.R
        def snap(g, k, sd):                                                                # 구멍 앞에서 부러뜨린다
            F = lambda P: k - rr(P) + (n3(P * 2.3, c.seed + sd) - .5) * .55 + (n3(P * 9, c.seed + sd + 1) - .5) * .12; return clip(refine(g, F, .08, .30, 2), F)
        so = (.10, .04, 0, 0); us = np.linspace(-E, E, 11)
        for i, v in enumerate(np.arange(-2.25, 2.3, .56)): L.append(snap(bar(pt(us, v, .07), .09, .12, "edge", c.d, W=so, dent=.03, seed=i, holes=False), .80 + .16 * q.uniform(), 10 + i))       # 세로 보
        rb = [-2.35, -1.45, -.52 + q.uniform(-.1, .1), .52 + q.uniform(-.1, .1), 1.45, 2.35]
        for i, u in enumerate(rb):                                                         # 갈비: 구멍 난 복판과 안팎 날개판
            g = rib(pt(u, us, .13), pt(u, us, .42), c.a, c.seed + i, so); L.append(snap(g, .62 + .22 * q.uniform(), 30 + i) if abs(u) < 1 else g)
        vb = np.arange(-2.25, 2.3, .56)                                                    # 단열재: 외피 바로 뒤, 보 사이. 구멍 앞은 뜯겨 나가고 둘레 장은 안으로 늘어진다
        for u0, u1 in zip(rb[:-1], rb[1:]):
            for u_, w_ in ((u0 + .05, (u1 - u0) / 2 - .06), ((u0 + u1) / 2 + .01, (u1 - u0) / 2 - .06)):
                for y in vb[:-1]:
                    r = math.hypot(u_ + w_ / 2, y + .28) / c.R
                    if r < .78 + .2 * q.uniform(): continue
                    L.append(pad(*(pt(u_ + a * w_, y + .05 + b * .46, .06) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))), c.d * .7, q, r < 1.15 and q.uniform() < .6))
        vp = [(-.62, .66, .085, "insul"), (-.38, .62, .045, "burnt"), (.74, .68, .11, "burnt"), (.98, .60, .035, "burnt")]; hit = int(q.integers(0, 3))
        for i, (v, k, r_, m_) in enumerate(vp):                                            # 관: 갈비마다 걸이, 이음매마다 테. 하나는 끊겼다
            sag = .10 * np.exp(-us ** 2) * q.uniform(.3, 1.6); g = beam(pt(us, v, k + r_ + sag), r_, 0, m_, c.d, W=so, n=8)
            for u in (-1.0, 0., 1.0): g = cat([g, beam(pt(np.array([u - .035, u + .035]), v, k + r_ + .10 * math.exp(-u * u) * .9), r_ * 1.45, 0, "burnt", c.d, W=so, n=8)])
            L.append(snap(g, .42, 50 + i) if i == hit else g)
            for u in rb: L.append(beam(pt(np.array([u, u]), np.array([v, v]), np.array([.40, k + r_ * 1.6])), .05, .02, "burnt", c.a, W=so)); L.append(beam(pt(np.array([u - .02, u + .02]), v, k + r_), r_ * 1.18, 0, "burnt", c.d, W=so, n=8))
        tv = .16                                                                           # 전선 받침과 그 위의 전선 다발: 받침이 끊긴 데서 늘어진다
        for sg in (-1, 1): L.append(snap(bar(pt(us, tv + sg * .17, .60), .03, .09, "steel", c.d, W=so, box=True, seed=7), .52, 61))
        for u in np.arange(-2.3, 2.31, .33): L.append(snap(beam(pt(u, np.array([tv - .17, tv + .17]), .63), .05, .015, "burnt", c.d, W=so), .52, 61))
        for i in range(12):
            sg = 1 if i % 2 else -1; e = sg * q.uniform(.30, .66) * c.R; v = tv + (i // 2 - 2.5) * .05; s_ = np.linspace(sg * E, e, 6); A_ = pt(s_, v + .012 * np.sin(s_ * 3 + i), .58); ln = q.uniform(.25, .95); z = np.linspace(0, 1, 6)[1:]; B2 = A_[-1] - np.outer(z * ln * .34, c.a * sg) + np.outer(z ** 1.3 * ln, np.array([0, 0, -1.]) * .75 + c.d * .30) + np.outer(z ** 2 * q.normal() * .16, c.b)
            L.append(beam(np.concatenate([A_, B2]), q.uniform(.012, .022), 0, "cable" if i % 4 else "insul", W=(.10, .02, 0, 0), n=5))
        G_ = np.linspace(-E, E, 9); U_, V_ = np.meshgrid(G_, G_, indexing="ij"); F1 = lambda P: .36 - rr(P) + (n3(P * 2.1, c.seed + 71) - .5) * .5 + (n3(P * 7, c.seed + 72) - .5) * .12
        for u in (-1.5, 1.5):                                                              # 설비 벽: 배 안과 같은 벽 부품. 가운데가 뚫렸다
            o_ = pt(u, -1.6, 0) * 0 + c.at + c.a * u - c.b * 1.6 + c.d * (float(np.quantile(B_(U_, V_) @ co, .9)) + 1.12); M_ = np.eye(4); sx = 1 if np.dot(np.cross(c.a, c.d), c.b) > 0 else -1; M_[:3, 0], M_[:3, 1], M_[:3, 2], M_[:3, 3] = c.a * sx, c.d, c.b, o_; w1 = mov(load("wall_pipe" if (u > 0) == (c.seed % 2 > 0) else "wall_plain"), M_); w1 = clip(refine(refine(w1, F1, .1, .4, 2), F1, .02, .14, 2), F1); L += [w1, rim(w1, .05, .5)]
        w2 = loft(pt(U_ * .62, V_ * .62, 1.70), False, "primer", so, False); L.append(w2.take(np.array([not (abs(p[1]) < 18 and hall(p[None])[0] > .8) for p in w2.P.mean(1)])))
        for v in (-.7, .1, .8): L.append(bar(pt(us * .6, v, 1.6), .09, .14, "edge", c.d, W=so, seed=5, holes=False))
        g = cat(L); P = g.P.reshape(-1, 3); r = rr(P); k = ((P - c.at) @ c.d - B_((P - c.at) @ c.a, (P - c.at) @ c.b) @ co); g.X[..., 8] = np.clip(.04 + .20 * np.clip(k, 0, 2) ** 1.2 + .30 * np.exp(-(r / .62) ** 2) + (n3(P * 2.7, c.seed + 80) - .5) * .30, .02, .95).reshape(-1, 3)
        cave = lambda P: P + np.outer(.34 * np.maximum(0, 1 - rr(P) / 1.25) ** 1.4, c.d); g = warp(g, cave); m = g.P.mean(1); out = np.zeros(len(g), bool)
        for i in range(len(g)):
            if c.dist(m[i][None])[0][0] > .05: continue
            h = t.ray_cast(Vector(m[i] - c.d * 3.0), Vector(c.d), 6)[0]
            if h is None or -1.2 < (np.array(h) - m[i]) @ c.d > -.02: out[i] = True      # 구멍 밖에서는 외피 뒤에 있는 것만 남긴다
        return warp(g.take(~out), lambda P: P + c.dish(P))
def tree(g): return BVHTree.FromPolygons([Vector(p) for p in g.P.reshape(-1, 3)], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(g))])
def loft(R, closed, mat, w=(0, 0, 0, 0), smooth=True, flip=None, caps=False):
    """고리 여러 개(K, n, 3)를 이어 면을 만든다."""
    K, n = R.shape[:2]; j = np.arange(n if closed else n - 1); j1 = (j + 1) % n; T = []; Q = []
    for k in range(K - 1): a, b, c, d = R[k][j], R[k][j1], R[k + 1][j1], R[k + 1][j]; T += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    P = np.concatenate(T); g = soup(P, mat=mat, w=w)
    if smooth:
        gu = np.gradient(R, axis=0); gv = (np.roll(R, -1, 1) - np.roll(R, 1, 1)) if closed else np.gradient(R, axis=1); nn = np.cross(gv, gu); nn /= np.linalg.norm(nn, axis=-1, keepdims=True) + 1e-12; T = []
        for k in range(K - 1): a, b, c, d = nn[k][j], nn[k][j1], nn[k + 1][j1], nn[k + 1][j]; T += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
        g.X[..., 3:6] = np.concatenate(T)
    if caps:
        for r, s in ((R[0], -1), (R[-1], 1)): c = r.mean(0); g = cat([g, soup(np.stack([np.broadcast_to(c, (n, 3)), r, np.roll(r, -1, 0)][::s], 1), mat=mat, w=w)])
    if flip is not None and (g.X[: 2 * len(j), 0, 3:6] @ np.asarray(flip)).mean() > 0: g.X = g.X[:, ::-1].copy(); g.X[..., 3:6] *= -1
    return g
def beam(pts, w, h, mat="burnt", up=(0, 0, 1), W=(.3, .1, 0, 0), n=0):
    """점들을 따라가는 네모 막대(n=0)나 관(n각)."""
    P = np.array(pts, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9; u = np.broadcast_to(np.array(up, float), P.shape) if np.ndim(up) == 1 else np.asarray(up); a = np.cross(t, u); bad = np.linalg.norm(a, axis=1) < .05
    if bad.any(): a[bad] = np.cross(t[bad], [1, .1, 0])
    a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(t, a)
    if n: q = np.arange(n) * 2 * np.pi / n; R = P[:, None] + a[:, None] * (np.cos(q) * w)[None, :, None] + b[:, None] * (np.sin(q) * w)[None, :, None]; return loft(R, True, mat, W, True, caps=True)
    c = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) / 2; R = P[:, None] + a[:, None] * (c[:, 0] * w)[None, :, None] + b[:, None] * (c[:, 1] * h)[None, :, None]; g = loft(R, True, mat, W, False, caps=True); return g
BAND = dict(paint=(0, 320), dark=(576, 256), steel=(832, 160), wrap=(1440, 160), braid=(2048, 96), edge=(2336, 64), edged=(2400, 64))  # kit_detail 띠(4096 기준 y, 높이). 1m = 2048픽셀
def banduv(S_, T_, band, off=.0):
    """길이 S, 폭 T(m)를 띠 안의 UV로."""
    y, h = BAND[band]; k = min(1, (h - 8) / max(1e-6, float(np.max(T_)) * 2048)); return np.stack([np.asarray(S_) / 2 + off, 1 - (y + 4 + np.asarray(T_) * 2048 * k) / 4096], -1)
def axes(P, up):
    t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9; u = np.broadcast_to(np.array(up, float), P.shape) if np.ndim(up) == 1 else np.asarray(up); a = np.cross(t, u); bad = np.linalg.norm(a, axis=1) < .05
    if bad.any(): a[bad] = np.cross(t[bad], [1, .1, 0])
    a /= np.linalg.norm(a, axis=1)[:, None]; return t, a, np.cross(t, a)
def bar(pts, w, h, band="edged", up=(0, 0, 1), W=(.25, .1, 0, 0), dent=0.0, seed=0, box=False, holes=True, tf=.024):
    """H형강(또는 네모 관). dent: 비틀리고 눌린 정도. 복판에 볼트 구멍을 낸다."""
    P = np.array(pts, float); q = np.random.default_rng(seed + int(abs(P[0]).sum() * 97)); t, a, b = axes(P, up); K = len(P); x, y = w / 2, h / 2; k = tf / 2 * .8
    c = np.array([(-x, -y), (x, -y), (x, y), (-x, y)] if box else [(-x, -y), (x, -y), (x, tf - y), (k, tf - y), (k, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf), (-k, y - tf), (-k, tf - y), (-x, tf - y)]); n = len(c); an = q.normal(size=K) * dent; sq = 1 - np.abs(q.normal(size=K)) * dent * .7; sk = q.normal(size=K) * dent * .6
    R_ = np.stack([P + a * ((c[j, 0] + c[j, 1] * sk) * np.cos(an) - c[j, 1] * sq * np.sin(an))[:, None] + b * (c[j, 0] * np.sin(an) + c[j, 1] * sq * np.cos(an))[:, None] for j in range(n)], 1); S_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; off = q.uniform(); T_, U_ = [], []
    for j in range(n):
        j1 = (j + 1) % n; e = np.linalg.norm(c[j1] - c[j]); A_, B_, C_, D_ = R_[:-1, j], R_[:-1, j1], R_[1:, j1], R_[1:, j]; T_ += [np.stack([A_, B_, C_], 1), np.stack([A_, C_, D_], 1)]; z = np.zeros(K - 1); o_ = z + e
        for tri in (((S_[:-1], z), (S_[:-1], o_), (S_[1:], o_)), ((S_[:-1], z), (S_[1:], o_), (S_[1:], z))): U_.append(np.stack([banduv(s_, np.where(v_ > 0, e, 0) if e > 0 else v_, band, off) if e * 2048 <= BAND[band][1] - 8 else np.stack([s_ / 2 + off, 1 - (BAND[band][0] + 4 + (v_ > 0) * (BAND[band][1] - 8)) / 4096], -1) for s_, v_ in tri], 1))
    caps = [(0, 1, 2, 3)] if box else [(0, 1, 2, 11), (3, 4, 9, 10), (5, 6, 7, 8)]
    for r, rev in ((R_[0], 1), (R_[-1], 0)):
        for i0, i1, i2, i3 in caps:
            for tr in ((i0, i1, i2), (i0, i2, i3)): tr = tr[::-1] if rev else tr; T_.append(r[list(tr)][None]); U_.append(banduv(c[list(tr), 0] - c[:, 0].min(), np.clip(c[list(tr), 1] - c[:, 1].min(), 0, .07), "steel")[None])
    g = soup(np.concatenate(T_), None, np.concatenate(U_), "kit_detail", W)
    if holes and not box and S_[-1] > .5:
        H = []; hx = np.arange(5) * np.pi / 2.5
        for s_ in np.arange(.16, S_[-1] - .1, .8):
            i = min(K - 2, np.searchsorted(S_, s_, "right") - 1); f = (s_ - S_[i]) / (S_[i + 1] - S_[i]); m = P[i] * (1 - f) + P[i + 1] * f
            for sg in (-1, 1): r = m + a[i] * sg * (k + .003) + (t[i] * np.cos(hx)[:, None] + b[i] * np.sin(hx)[:, None]) * min(.03, h * .2); H.append(np.stack([np.broadcast_to(m + a[i] * sg * (k + .003), (5, 3)), r, np.roll(r, -1, 0)][::sg], 1) if sg > 0 else np.stack([np.broadcast_to(m - a[i] * (k + .003), (5, 3)), np.roll(r, -1, 0), r], 1))
        g = cat([g, soup(np.concatenate(H), mat="dead")])
    return g
def strip(P, Q, band="edged", W=(.25, .1, 0, 0), off=.0):
    """두 줄 사이를 잇는 판(양면 재질)."""
    S_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; w = float(np.linalg.norm(P - Q, axis=1).mean()); z = np.zeros(len(P) - 1); o = z + w; uv = lambda s_, v_: banduv(s_, v_, band, off) if w * 2048 < BAND[band][1] - 8 else np.stack([s_ / 2 + off, 1 - (BAND[band][0] + 4 + (v_ > 0) * (BAND[band][1] - 8)) / 4096], -1)
    return soup(np.concatenate([np.stack([P[:-1], P[1:], Q[1:]], 1), np.stack([P[:-1], Q[1:], Q[:-1]], 1)]), None, np.concatenate([np.stack([uv(S_[:-1], z), uv(S_[1:], z), uv(S_[1:], o)], 1), np.stack([uv(S_[:-1], z), uv(S_[1:], o), uv(S_[:-1], o)], 1)]), "kit_detail", W)
def web(P, Q, band="dark", W=(.25, .1, 0, 0), off=.0):
    """무게를 던 둥근 구멍이 줄지어 난 갈비 복판."""
    m = (P[:-1] + P[1:]) / 2; k = (Q[:-1] + Q[1:]) / 2; P = np.insert(P, np.arange(1, len(P)), m, 0); Q = np.insert(Q, np.arange(1, len(Q)), k, 0); A_, B_, C_, D_ = P[:-1], P[1:], Q[1:], Q[:-1]; c = (A_ + B_ + C_ + D_) / 4; e1 = B_ - A_; l1 = np.linalg.norm(e1, axis=1); e1 = e1 / (l1[:, None] + 1e-9); e2 = (D_ - A_ + C_ - B_) / 2; l2 = np.linalg.norm(e2, axis=1); e2 = e2 / (l2[:, None] + 1e-9); r = np.minimum(l1, l2) * .31
    h = np.radians(22.5 + 45 * np.arange(8)); O = [c + (e1 * np.cos(x) + e2 * np.sin(x)) * r[:, None] for x in h]; L = [(C_, O[1], O[0]), (C_, O[2], O[1]), (C_, D_, O[2]), (D_, O[3], O[2]), (D_, O[4], O[3]), (D_, A_, O[4]), (A_, O[5], O[4]), (A_, O[6], O[5]), (A_, B_, O[6]), (B_, O[7], O[6]), (B_, O[0], O[7]), (B_, C_, O[0])]
    s0 = np.r_[0, np.cumsum(l1)][:-1]; T_ = np.concatenate([np.stack(x, 1) for x in L]); y, hh = BAND[band]; n = len(c); I = np.tile(np.arange(n), 12); d = T_ - A_[I][:, None]; u = (d * e1[I][:, None]).sum(-1) + s0[I][:, None]; v = np.clip((d * e2[I][:, None]).sum(-1) / l2[I][:, None], 0, 1); return soup(T_, None, np.stack([u / 2 + off, 1 - (y + 4 + v * (hh - 8)) / 4096], -1), "kit_detail", W)
def rib(P, Q, ax, seed=0, W=(.25, .1, 0, 0)):
    """갈비 하나: 바깥 날개판, 구멍 난 복판, 두꺼운 안쪽 날개판, 볼트."""
    ax = np.array(ax, float); q = np.random.default_rng(seed); o = q.uniform(); up = P - Q; g = [strip(P - ax * .08, P + ax * .08, "edge", W, o), web(P, Q, "paint", W, o), bar(Q, .15, .03, "edge", up, W, box=True, seed=seed)]; m = np.concatenate([Q[:-1] * (1 - f) + Q[1:] * f for f in (.5,)]); nn = np.concatenate([up[:-1]]); nn = -nn / np.linalg.norm(nn, axis=1)[:, None]; tt = np.cross(nn, ax); hx = np.arange(5) * 2 * np.pi / 5; B = []
    for sg in (-1, 1):
        c = m + ax * sg * .045 + nn * .016; r = [c + (ax * math.cos(x) + tt * math.sin(x)) * .02 for x in hx]; top = c + nn * .014; B += [np.stack([top, r[i], r[(i + 1) % 5]], 1) for i in range(5)]
    B = np.concatenate(B); f = (np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0]) * np.concatenate([nn] * 10)).sum(1) < 0; B[f] = B[f][:, ::-1]; g.append(soup(B, None, banduv(B[..., 0] * .1, np.abs(B[..., 1]) % .05, "steel"), "kit_detail", W)); return cat(g)
def pad(P00, P10, P11, P01, inn, q, torn=False):
    """누빈 단열재 한 장: 가운데가 부풀고, 뜯긴 것은 한쪽이 늘어진다."""
    u, v = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 4), indexing="ij"); u, v = u[..., None], v[..., None]; G = P00 * (1 - u) * (1 - v) + P10 * u * (1 - v) + P11 * u * v + P01 * (1 - u) * v; b = (np.sin(np.pi * u) * np.sin(np.pi * v)) ** .5; G = G + inn * (b * .10 + (q.uniform(size=u.shape) - .3) * .05)
    if torn: d = u * u * q.uniform(.5, 1.1); G = G + inn * d * .5 - np.array([0, 0, 1]) * d * .7
    return loft(G, False, "insul", (.2, .1, 0, 0))
def blk(x0, x1, y0, y1, z0, z1, mat="burnt", W=(.2, .1, 0, 0)):
    m = np.array([[x0, y0, z0], [x1, y1, z1]]); return beam([((x0 + x1) / 2, y0, (z0 + z1) / 2), ((x0 + x1) / 2, y1, (z0 + z1) / 2)], x1 - x0, z1 - z0, mat, W=W)
class Tear:
    """부품 하나를 부러뜨린 자리. n 쪽이 떨어져 나간다."""
    def __init__(c, p, n, seed, amp=.6, petal=.5): c.p = np.array(p, float); c.n = np.array(n, float); c.n /= np.linalg.norm(c.n); c.seed, c.amp, c.pt = seed, amp, petal
    def lin(c, P): return (P - c.p) @ c.n
    def f(c, P): u = P[:, 0] * 1.3 + P[:, 1] * 1.1 + P[:, 2] * .9; return c.lin(P) + (n3(P * .8, c.seed) - .5) * 2.4 * c.amp + rip(u, c.seed) * .8 * c.amp
    inner = frame = f
    def depth(c, P): return np.maximum(0, -c.lin(P))
    def push(c, P): e = np.exp(-(c.depth(P) / .8) ** 1.2)[:, None]; return np.stack([n3(P * .9, c.seed + i) - .5 for i in (1, 2, 3)], 1) * e * 1.1 * c.pt
    def soot(c, P): return np.exp(-c.depth(P) / 1.3) * .7
class Crack(Tear):
    """꺾인 밑동의 갈라진 틈: 뒤쪽(-y)이 넓게 벌어지고 앞으로 갈수록 닫힌다."""
    def __init__(c, p, seed): Tear.__init__(c, p, (0, 0, 1), seed, 1, .35)
    def f(c, P): q = P - c.p; u = np.arctan2(q[:, 1], q[:, 0]) * 2.6; return .34 * sst(1.6, -2.2, q[:, 1]) - .10 - np.abs(q[:, 2] - (n1(u / 1.1, c.seed) - .5) * .9 - (saw(u, c.seed + 1, .37) - .5) * .34)
    inner = frame = f
    def depth(c, P): return np.maximum(0, -c.f(P))
    def soot(c, P): return np.exp(-c.depth(P) / .5) * .45
class Blob(Tear):
    """외피에서 찢어 낸 판 한 장: 가운데 p, 바깥 법선 n, 반폭 a, b."""
    def __init__(c, p, n, a, b, seed, petal=.8, deep=1.3): Tear.__init__(c, p, n, seed, 1, petal); up = np.array([0, 1., 0]) if abs(c.n[1]) < .9 else np.array([0, 0, 1.]); c.a = up - c.n * up.dot(c.n); c.a /= np.linalg.norm(c.a); c.b = np.cross(c.n, c.a); c.r = a, b; c.deep = deep
    def rd(c, P): q = P - c.p; u, v = q @ c.a / c.r[0], q @ c.b / c.r[1]; return ((np.abs(u) ** 3 + np.abs(v) ** 3) ** (1 / 3) - 1) * min(c.r), np.arctan2(v, u) * sum(c.r) / 2
    def f(c, P): d, u = c.rd(P); return np.maximum(d + (hsh(np.floor(u / 1.3), c.seed) - .5) * 1.0 + rip(u, c.seed + 4) * .9, np.abs(c.lin(P)) - c.deep)
    inner = frame = f
    def depth(c, P): return np.maximum(0, -c.rd(P)[0])

# ================= 배 자리표와 조립 =================
LAY = {}
def lay():
    if not LAY: LAY.update({d["name"]: d for d in json.load(open(SRC + "/layout.json"))})
    return LAY
def obj(name, live=False):
    d = lay()[name]; g = mov(load(d["mesh"]), d["m"])
    if not live: g.M = np.where(g.M == MI["tower"], MI["tower_dead"], np.where(g.M == MI["bow"], MI["bow_dead"], g.M))      # 전원이 나간 배: 등불은 꺼지고 창은 깨졌다
    return g
def objs(*pre): return cat([obj(n) for n, d in lay().items() if n.startswith(pre) and os.path.exists(f"{SRC}/{d['mesh']}.npz")])
def T(x, y, z): return np.array(Matrix.Translation((x, y, z)))
def E3(rx=0, ry=0, rz=0): return np.array(Euler((rad(rx), rad(ry), rad(rz))).to_matrix().to_4x4())
def stand(piv, at, yaw=0, pitch=0, roll=0): return T(*at) @ E3(0, 0, yaw) @ E3(pitch, 0, 0) @ E3(0, roll, 0) @ T(-piv[0], -piv[1], -piv[2])
def bits(g, size):
    """잘리면서 생긴 작은 외딴 조각을 지운다(공중에 뜬 부스러기)."""
    _, inv = weld(g.P); I = inv.reshape(-1, 3); lab = np.arange(I.max() + 1)
    for _ in range(400):
        m = lab[I].min(1); new = lab.copy(); np.minimum.at(new, I.ravel(), np.repeat(m, 3)); new = new[new]
        if (new == lab).all(): break
        lab = new
    c = lab[I[:, 0]]; u, k = np.unique(c, return_inverse=True); lo = np.full((len(u), 3), 9e9); hi = -lo; np.minimum.at(lo, k, g.P.min(1)); np.maximum.at(hi, k, g.P.max(1)); e = np.zeros(len(u)); np.maximum.at(e, k, g.X[..., 12].max(1)); d = np.linalg.norm(hi - lo, axis=1); return g.take(~((d < size) & (d < d.max()) & (e > .999))[k])
def fresh(g, lo=0.0):
    """Wear B: 원본 무늬를 믿을 수 없는 정도. 휘거나 접혀 늘어난 면일수록 1. lo는 새로 만든 판의 바닥값."""
    if not len(g): return g
    k = np.isin(g.M, HULLM); a, b = g.X[..., 13:16], g.P; r = np.abs(np.log((np.linalg.norm(b - np.roll(b, -1, 1), axis=2) + 1e-4) / (np.linalg.norm(a - np.roll(a, -1, 1), axis=2) + 1e-4))).max(1); r = np.where(k, sst(.24, .62, r) * np.where(np.isin(g.M, (MI["tower"], MI["tower_dead"])), .35, .85), 0); _, inv = weld(a, 2e-3); m = np.zeros(inv.max() + 1); np.maximum.at(m, inv, np.repeat(r, 3)); g.X[..., 10] = np.where(k[:, None], np.maximum(np.maximum(g.X[..., 10], lo), m[inv].reshape(-1, 3)), g.X[..., 10]); return g
def poke(skin, g, opens, mask=False):
    """휜 외피보다 밖으로 삐져나온 속 부재를 지운다. 구멍과 단면 둘레는 둔다."""
    if not len(g): return g
    t = tree(skin.take(np.isin(skin.M, HULLM))); W_ = np.array([(i, j, 3 - i - j) for i in range(4) for j in range(4 - i)]) / 3; o_ = g.X[..., 13:16].mean(1); near = np.zeros(len(g), bool)
    for o in opens: near |= o.depth(o_) < .55
    bad = np.zeros(len(g), bool)
    for i in np.nonzero(~near)[0]:
        Q = W_ @ g.P[i]; d = out_dir(Q)
        for p, n in zip(Q, d):
            h = t.ray_cast(Vector(p + n), Vector(-n), 2.0)
            if h[0] is not None and h[3] > .965: bad[i] = True; break
    print("G 삐져나온 속 부재", int(bad.sum()), "/", len(g)); return ~bad if mask else g.take(~bad)
def unflip(g, opens):
    """면 줄이기에서 접혀 뒤집힌 외피 면을 둘레 면과 같은 쪽으로 돌린다. 찢긴 자리 둘레는 둔다."""
    a = g.X[..., 13:16]; I = weld(a)[1].reshape(-1, 3); f = np.cross(g.P[:, 1] - g.P[:, 0], g.P[:, 2] - g.P[:, 0]); v = np.zeros((I.max() + 1, 3)); [np.add.at(v, I[:, k], f) for k in range(3)]; s_ = v[I].sum(1) - 3 * f; c = (s_ * f).sum(1) / (np.linalg.norm(s_, axis=1) * np.linalg.norm(f, axis=1) + 1e-12); m = a.mean(1); far = np.min([o.depth(m) for o in opens], 0) > .8
    k = (c < -.2) & far & np.isin(g.M, HULLM) & (np.linalg.norm(f, axis=1) < .6); ha = np.linalg.norm(f, axis=1) + 1e-12; fo = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); fo /= np.linalg.norm(fo, axis=1)[:, None] + 1e-12; od = out_dir(m); cand = np.nonzero(~k & far & np.isin(g.M, HULLM) & (ha < .6) & ((fo * od).sum(1) < -.2))[0]; t = BVHTree.FromPolygons([Vector(p) for p in a.reshape(-1, 3)], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(a))]); n = s_ / (np.linalg.norm(s_, axis=1)[:, None] + 1e-12); ex = np.array([i for i in cand if t.ray_cast(Vector(m[i] + od[i] * .015), Vector(od[i]), 12)[0] is None], int); k[ex] = True; n[ex] = -f[ex] / ha[ex][:, None]; g.X[k] = g.X[k][:, ::-1].copy(); g.X[k, :, 3:6] = n[k][:, None]; print("G 뒤집힌 외피 면", int(k.sum())); return g
def seal(g, opens):
    """단면 둘레의 큰 외판 뒤에 조금 더 큰 덧판을 붙인다: 판과 판 사이 실틈으로 하늘이 비치지 않게."""
    cu = [o for o in opens if isinstance(o, (Cut, Breach))]
    if not cu: return Soup(g.X[:0], g.M[:0])
    f = np.cross(g.P[:, 1] - g.P[:, 0], g.P[:, 2] - g.P[:, 0]); ar = np.linalg.norm(f, axis=1) / 2; b = g.X[..., 13:16]; m = b.mean(1); k = (np.min([o.depth(m) for o in cu], 0) < 5) & (ar > .03) & np.isin(g.M, HULLM) & (np.max([o.f(b.reshape(-1, 3)) for o in opens], 0).reshape(-1, 3).max(1) < -.2); h = g.take(k); c = h.P.mean(1, keepdims=True); d = h.P - c; h.X[..., :3] = c + d * (1 + .05 / (np.linalg.norm(d, axis=2, keepdims=True) + .05)) - (f[k] / (2 * ar[k][:, None]))[:, None] * .045; h.X[..., 12] = 0; print("G 틈 덧판", len(h)); return h
def dress(ln, raw):
    """속판에 바로 바깥 외피의 색(UV 한 점)을 입힌다. 판 사이 실틈이 둘레와 같은 색이 된다."""
    t = tree(raw); m = ln.X[..., 13:16].mean(1); hit = 0
    for i, (p, d) in enumerate(zip(m, out_dir(m))):
        h = t.ray_cast(Vector(p - d * .02), Vector(d), 2.5)
        if h[0] is None: h = t.find_nearest(Vector(p), 2.5)
        if h[0] is None: continue
        j = h[2]; A, B, C = raw.X[j, :, 13:16]; q = np.array(h[0]) - A; e, f = B - A, C - A; ee, ef, ff, qe, qf = e @ e, e @ f, f @ f, q @ e, q @ f; z = ee * ff - ef * ef + 1e-12; v = np.clip((ff * qe - ef * qf) / z, 0, 1); w = np.clip((ee * qf - ef * qe) / z, 0, 1 - v); ln.X[i, :, 6:8] = raw.X[j, 0, 6:8] * (1 - v - w) + raw.X[j, 1, 6:8] * v + raw.X[j, 2, 6:8] * w; ln.M[i] = raw.M[j]; ln.X[i, :, 10] = 0; hit += 1
    print("G 속판 색", hit, "/", len(ln)); return ln
def mover(opens, extra=None, k=1.0):
    def w(P):
        q = P.copy()
        for o in opens: q += (o.dish(P) if isinstance(o, Wound) and k != 1 else o.push(P)) * k
        return extra(q) if extra else q
    return w
FIRE = []                                                                                  # 불이 난 엔진: (자리, 반지름)
def trail(f, p):
    """불길과 연기는 날아가던 배의 뒤쪽 위로 쓸려 간다: 앞쪽에 있는 원천의 그을음을 끌어온다."""
    k = n1(np.arctan2(p[:, 2] - AX, p[:, 0]) * 7.5 / 1.15, 91); r = np.zeros(len(p))
    for t in (1.2, 2.6, 4.4, 6.8): r = np.maximum(r, f(p + np.array([0, t, -t * .28])) * np.exp(-t / (1.2 + 6.5 * k ** 2)))
    return r
def sooty(g, opens, base=0.0):
    p = g.X[..., 13:16].reshape(-1, 3); s = np.full(len(p), base)
    if not len(p): return g
    for o in opens: s = np.maximum(s, trail(o.soot, p))
    for q_, r_ in FIRE: f_ = lambda P: np.exp(-(np.linalg.norm(P - np.array(q_), axis=1) / r_) ** 2) * 1.0; s = np.maximum(s, np.maximum(f_(p), trail(f_, p) * 1.2))
    for o in opens: s = np.maximum(s, o.soot(p)) + np.minimum(s, o.soot(p)) * .4
    g.X[..., 8] = np.maximum(g.X[..., 8], np.clip(s, 0, 1).reshape(-1, 3)); dp = np.min([o.depth(p) for o in opens] or [np.full(len(p), 99.)], 0); g.X[..., 11] = np.maximum(g.X[..., 11], np.exp(-dp / .32).reshape(-1, 3)); return g
def lined(raw, c=None, na=44, step=.95, flat=False):
    """원본 외피는 겹친 판 사이가 벌어져 속에서 보면 빛이 샌다. 외피 바로 안에 속판을 한 겹 댄다."""
    t = tree(raw); c = (0, AX) if c is None else c; y = raw.P[..., 1]; Y = np.arange(y.min() + .3, y.max() - .3, step); A = np.linspace(0, 2 * np.pi, na + 1)[:-1]; R_ = np.array([section(t, v, A, c) for v in Y]); f = R_.copy()
    for ax, k in ((1, 1), (1, -1)): f = np.minimum(f, np.roll(R_, k, ax))
    f[1:] = np.minimum(f[1:], R_[:-1]); f[:-1] = np.minimum(f[:-1], R_[1:]); f = f - .05
    if flat:
        Y = np.maximum(Y, -28.2); f[Y <= -28.2] = f[Y > -28.2][0] if (Y > -28.2).any() else f[Y <= -28.2]
        for _ in range(5): h = (np.roll(f, 1, 1) + np.roll(f, -1, 1) + 2 * f) / 4; h[1:-1] = (h[:-2] + h[2:] + 2 * h[1:-1]) / 4; f = np.minimum(h, f + .02)
    d = np.stack([np.cos(A), 0 * A, np.sin(A)], 1); G = d[None] * f[..., None] + np.array([c[0], 0, c[1]]) + Y[:, None, None] * np.array([0, 1., 0]); g = loft(G, True, "primer", (.05, .05, 0, 0), not flat); g.X = g.X[:, ::-1].copy(); g.X[..., 3:6] *= -1; m = g.P.mean(1); o = m - np.array([c[0], 0, c[1]]) * 1.0; o[:, 1] = 0; o /= np.linalg.norm(o, axis=1)[:, None]; J_ = [np.zeros(3)] + [np.array(x) * .33 for x in ((0, 1, 0), (0, -1, 0), (.7, 0, .7), (-.7, 0, -.7), (.7, 0, -.7), (-.7, 0, .7))]; k = np.array([sum(t.ray_cast(Vector(p + j_), Vector(q), 1.9)[0] is not None for j_ in J_) >= 2 for p, q in zip(m, o)]); g = g.take(k); return cat([raw, under(raw, g, t, True)])      # 틈 바로 뒤도 막는다
def backed(raw, y0=18.0):
    """탑처럼 선 부품: 판 틈으로 하늘이 비치지 않게 속에 어두운 속판을 한 겹 댄다."""
    Q = T(0, 0, AX + y0) @ np.array([[1., 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]]); loc = mov(raw, Q); l = lined(loc, None, 44, .5); l = mov(l.take(np.arange(len(l)) >= len(raw)), np.linalg.inv(Q)); l.X[..., 8] = .62; print("G 탑 속판", len(l)); return cat([raw, l])
def broken(g, opens, extra=None, t=.08, L=1.0, small=2.2, soot=.05, crump=1.0):
    """외피나 부품을 실제로 찢는다: 잘게 나누고, 자르고, 휘고, 두께와 안쪽 판을 붙인다. 찢긴 선 둘레만 촘촘히 나눈다."""
    raw_ = g
    for o in opens:
        if isinstance(o, Wound): g = refine(g, lambda P: np.where(o.depth(P) < 90, np.maximum(0, o.depth(P) - 1.9), 9), .05, 1.25, 4); g = refine(g, lambda P: np.minimum(0, o.sat(P) + .10), .02, .42, 6); g = refine(refine(g, o.f, .06, .24, 3), o.f, .01, .13, 2); g = clip(g, o.f); continue
        g = refine(g, o.f, .8, L); g = clip(refine(g, o.f, .08, .34, 3), o.f)
    dp = lambda P: np.min([o.depth(P) for o in opens if not isinstance(o, Wound)] or [np.full(len(P), 99.)], 0); mv = mover(opens)
    def curl(P): e = np.exp(-(dp(P) / .30) ** 1.2)[:, None]; return mv(P) + (np.stack([n3(P * 1.5, i) - .5 for i in (31, 32, 33)], 1) * .85 + np.stack([n3(P * 4.5, i) - .5 for i in (34, 35, 36)], 1) * .22) * e * crump
    lips = cat([o.core(raw_) for o in opens if isinstance(o, Wound)]); g = warp(bits(g, small), curl)                      # 구멍 속은 배가 휘기 전 자리에서 만들고 함께 휜다
    if extra: g = warp(g, extra); lips = warp(lips, extra) if len(lips) else lips
    g = fresh(sooty(g, opens, soot)); return g, cat([rim(g, t, .3, None if (g.M == MI["primer"]).any() else dp(g.X[..., 13:16].reshape(-1, 3)).reshape(-1, 3), lambda P: np.min([o.depth(P) for o in opens if isinstance(o, Wound)] or [np.full(len(P), 99.)], 0)), lips])

def guts(c, n, r, seed, count=14, length=1.6, sock=False):
    """부러진 자리에서 삐져나온 관, 전선, 휜 뼈대."""
    q = np.random.default_rng(seed); c, n = np.array(c, float), np.array(n, float) / np.linalg.norm(n); a = np.cross(n, [0, 0, 1] if abs(n[2]) < .9 else [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(n, a); L = []
    if sock:                                                                              # 부러진 밑동: 통, 볼트 테, 그 속에서 나온 심
        h_ = np.arange(10) * 2 * np.pi / 10; R0 = lambda k, z: c + n * z + (a * np.cos(h_)[:, None] + b * np.sin(h_)[:, None]) * r * k; j_ = hsh(np.arange(10) * 1., seed); L += [loft(np.array([R0(.80, -1.0), R0(.80, .02), R0(.80, .02) + n * (j_ * .42)[:, None]]), True, "kit_heavy", (.35, .05, 0, 0), False), loft(np.array([R0(.98, -.18), R0(.98, -.06), R0(.80, -.06)]), True, "burnt", (.3, .05, 0, 0), False), loft(np.array([R0(.72, .02) + n * (j_ * .42)[:, None], R0(.70, -.7), R0(.05, -.72)]), True, "burnt", (.6, .05, 0, 0), False)]; r = r * .52
    for i in range(count):
        h, k = q.uniform(0, 6.28), r * math.sqrt(q.uniform(.02, .8)); p = c + (a * math.cos(h) + b * math.sin(h)) * k; ln = length * q.uniform(.4, 1.2); d = q.normal(size=3) * .35; s = np.linspace(-.9, 1, 5)[:, None]; pts = p + n * s * ln + d * np.maximum(0, s) ** 2 * ln
        if i % 3 == 0: L.append(beam(pts, q.uniform(.05, .13), 0, "burnt", n=5))
        elif i % 3 == 1: pts = pts + np.array([0, 0, -1]) * np.maximum(0, s) ** 2 * ln * .8; L.append(beam(pts, q.uniform(.02, .04), 0, "cable", n=3))
        else: L.append(bar(pts, .13, .2, q.choice(["edged", "edge", "steel"]), dent=.28, seed=seed + i))
    return cat(L)

def section(t, y, ang, c=(0, AX)):
    """단면에서 외피까지 거리: 밖에서 안으로 쏜 첫 자리. 안테나 같은 돌출은 가운데 값으로 누른다."""
    r = []
    for q in ang: d = Vector((math.cos(q), 0, math.sin(q))); h = t.ray_cast(Vector((c[0], y, c[1])) + d * 16, -d, 16); r.append(16 - h[3] if h[0] is not None else np.nan)
    r = np.array(r); g = np.isfinite(r); r = np.interp(np.arange(len(r)), np.nonzero(g)[0], r[g], period=len(r)) if g.any() else np.full(len(r), 6.0); return np.min([r, np.median([np.roll(r, s) for s in (-2, -1, 0, 1, 2)], 0)], 0)
def hall(P):
    """사람이 다니는 방 안쪽이면 +: 뼈대가 바닥과 통로를 가로막지 않게 한다."""
    y = P[:, 1]; w = np.where(np.abs(y) < 11.5, 5.5, np.where(y > 0, 3.85, 4.45)); lo = np.where(y < -11.5, 6.65, 5.45); hi = np.where(np.abs(y) < 11.5, 13.3, np.where(y > 0, 12.4, 12.1)); return np.min([w - np.abs(P[:, 0]), P[:, 2] - lo, hi - P[:, 2]], 0)
def frames(raw, ys, opens, extra, seed, bare=()):
    """골조: 둘레 뼈대, 세로 보, 외피와 방 사이의 갑판과 버팀대."""
    t = tree(raw); q = np.random.default_rng(seed); A = np.linspace(0, 2 * np.pi, 21); L = []; mv = mover(opens, extra, .3)                                             # 뼈대는 외판보다 덜 휜다
    for y in ys:
        r = section(t, y, A[:-1]); r = r - .16; r = np.min([r, np.roll(r, 1), np.roll(r, -1)], 0); r = np.min([r, (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4], 0); r = np.append(r, r[0]); pt = lambda k: np.stack([np.cos(A) * (r - k), np.full(21, y), AX + np.sin(A) * (r - k)], 1); P = pt(0); g = rib(P, pt(.32), (0, 1, 0), seed + int(y * 10) % 97)
        for o in opens:
            if y not in bare or isinstance(o, Wound): g = clip(refine(g, o.frame, .1, .6, 2), o.frame)
            elif isinstance(o, Breach): F = lambda P: np.minimum(o.frame(P), o.z + .9 + 1.3 * hsh(y, seed) + (n3(P * 2.1, seed) - .5) * 1.2 - P[:, 2]); g = clip(refine(g, F, .06, .35, 3), F)      # 천장에 매달린 채 끊긴 토막
        L.append(g)
        for s in (-1, 1):                                                                 # 방 옆면에서 외피까지 버팀대
            for z in (6.4, 8.8, 9.6, 12.0):
                k = np.argmin(np.abs(np.angle(np.exp(1j * (A - math.atan2(z - AX, s * 7)))))); x = abs(P[k][0]) - .1
                if x > 5.9: g = bar(np.linspace((s * 5.6, y, z), (s * x, y, P[k][2]), 3), .12, .16, "edged", dent=.08)
                else: continue
                for o in opens: g = clip(g, o.frame)
                L.append(g)
    g = cat(L); g = under(raw, bits(clip(refine(g, hall, .05, 1.2, 1), hall), .8), t); return sooty(warp(g, mv), opens, .25)
def inside(raw, ax, c, ys, opens, decks=(), seed=1, soot=.3, ribs=True):
    """떨어져 나온 큰 조각의 속: 둘레 뼈대, 세로 보, 갑판이나 칸막이. ax: 길이 방향(1=y, 2=z), c: 단면 가운데."""
    Q = np.eye(4) if ax == 1 else np.array([[1., 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]]); loc = mov(raw, Q, True); t = tree(loc); A = np.linspace(0, 2 * np.pi, 33)[:-1]; A2 = np.append(A, A[0] + 2 * np.pi); L = []; q = np.random.default_rng(seed); R = {}
    if ax == 2: c = (c[0], -c[1])
    for y in ys:
        if not ribs: break
        r = section(t, y, A, c); r = np.min([r, np.roll(r, 1), np.roll(r, -1)], 0) - .1; R[y] = r; r = np.append(r, r[0]) - .16; pt = lambda k: np.stack([c[0] + np.cos(A2) * (r - k), np.full(33, y), c[1] + np.sin(A2) * (r - k)], 1); L.append(rib(pt(0), pt(.24), (0, 1, 0), seed + int(y * 10) % 97))
    Y = np.array(sorted(ys)); K = np.array([R[y] for y in Y]) if ribs else None
    for j in range(32 if ribs else 0):
        dj = np.array([math.cos(A[j]), 0, math.sin(A[j])]); p = np.stack([c[0] + dj[0] * (K[:, j] - .02), Y, c[1] + dj[2] * (K[:, j] - .02)], 1); tn = np.array([-dj[2], 0, dj[0]]); L += [strip(p, p - dj * .08, "edge"), strip(p - dj * .08, p - dj * .08 + tn * .05, "edge")]
        for i in range(len(Y) - 1):
            j1 = (j + 1) % 32; d1 = np.array([math.cos(A[j1]), 0, math.sin(A[j1])]); f = lambda i_, dd, jj: np.array([c[0], Y[i_], c[1]]) + dd * (K[i_, jj] - .02)
            if q.uniform() < .38: L.append(pad(f(i, dj, j), f(i + 1, dj, j), f(i + 1, d1, j1), f(i, d1, j1), -dj, q, q.uniform() < .2))
    for z in decks:                                                                       # 갑판: 양옆 외피까지, 아래에 보
        X = []
        for y in Y:
            e = []
            for sg in (-1, 1): h = t.ray_cast(Vector((c[0], y, c[1] + z)) + Vector((sg * 16, 0, 0)), Vector((-sg, 0, 0)), 16); e.append(c[0] + sg * (16 - h[3] - .2) if h[0] is not None else c[0])
            X.append(e)
        X = np.array(X); u = np.linspace(0, 1, 6); top = np.stack([X[:, :1] * (1 - u) + X[:, 1:] * u, np.repeat(Y[:, None], 6, 1), np.full((len(Y), 6), c[1] + z)], -1); g = loft(top, False, "primer", (.15, .1, 0, 0), False); L.append(g); lo = top.copy(); lo[..., 2] -= .16; g = loft(lo, False, "primer", (.3, 0, 0, 0), False); g.X = g.X[:, ::-1].copy(); g.X[..., 3:6] *= -1; L.append(g)
        for k in range(0, 6, 1): L.append(bar(lo[:, k] - [0, 0, .1], .12, .2, "edged", dent=.05, seed=k))
        for i in range(5): x = X.mean() + q.uniform(-.4, .4) * np.ptp(X.mean(0)); L.append(beam(np.stack([np.full(len(Y), x), Y, np.full(len(Y), c[1] + z - .36 - .12 * (i % 2))], 1), q.choice([.05, .08, .035]), 0, q.choice(["burnt", "insul", "cable"]), n=6))
    g = mov(cat(L), np.linalg.inv(Q), True); g.X[..., 13:16] = g.P
    for o in opens: g = clip(refine(g, o.f, .3, .8, 2), lambda P: o.f(P) - .35 + .8 * (n3(P * 1.7, seed) - .5))
    return sooty(warp(bits(g, .7), mover(opens)), opens, soot)
def anchor(o, P, s):
    """매달릴 자리: 뜯기고 남은 구조가 있는 데까지 물러난다."""
    P = np.array(P, float)
    for _ in range(40):
        if o.inner(P[None])[0] < -.05: break
        P = P - s * .15
    return P
def under(raw, g, t=None, slit=False):
    """성한 외피보다 밖에 나온 면을 지운다."""
    if not len(g): return g
    t = t or tree(raw); P = g.P.reshape(-1, 3); d = out_dir(P); out = np.zeros(len(P), bool)
    for i, (p, n) in enumerate(zip(P, d)): h = t.ray_cast(Vector(p + n * 14), Vector(-n), 28)[0]; out[i] = (not slit) if h is None else (-1. if slit else -99) < (np.array(h) - p) @ n < .025
    W_ = np.array([(1, 1, 1), (1.5, 1.5, 0), (0, 1.5, 1.5), (1.5, 0, 1.5), (2, .5, .5), (.5, 2, .5), (.5, .5, 2)]) / 3; bad = out.reshape(-1, 3).any(1); big = np.nonzero(~bad & (np.linalg.norm(g.P - np.roll(g.P, -1, 1), axis=2).max(1) > .3))[0]
    for i in big:
        Q = W_ @ g.P[i]; d = out_dir(Q); bad[i] = any((not slit) if h is None else (-1. if slit else -99) < (np.array(h) - p) @ n < .01 for p, n, h in ((p, n, t.ray_cast(Vector(p + n * 14), Vector(-n), 28)[0]) for p, n in zip(Q, d)))
    return g.take(~bad)
def stringers(raw, y0, y1, opens, extra, seed, n=26, pads=.42):
    """외피 안쪽의 촘촘한 세로 보와 그 사이 단열재."""
    t = tree(raw); q = np.random.default_rng(seed); A = np.linspace(0, 2 * np.pi, n + 1)[:-1]; Y = np.linspace(y0, y1, max(3, int(abs(y1 - y0) / 1.1) + 1)); R_ = np.array([section(t, y, A) for y in Y]) - .05; d = np.stack([np.cos(A), 0 * A, np.sin(A)], 1); tn = np.stack([-np.sin(A), 0 * A, np.cos(A)], 1); L, M_ = [], []; at = lambda i, j, k=0: d[j] * (R_[i, j] - k) + np.array([0, Y[i], AX])
    for j in range(n): p = np.array([at(i, j) for i in range(len(Y))]); o = q.uniform(); L += [strip(p, p - d[j] * .09, "edge", (.2, .1, 0, 0), o), strip(p - d[j] * .09, p - d[j] * .09 + tn[j] * .06, "edge", (.2, .1, 0, 0), o)]
    for i in range(len(Y) - 1):
        for j in range(n):
            j1 = (j + 1) % n
            if q.uniform() < pads and abs(R_[i, j] - R_[i, j1]) < .8: M_.append(pad(at(i, j, .03), at(i + 1, j, .03), at(i + 1, j1, .03), at(i, j1, .03), -d[j], q, q.uniform() < .22))
    g, m = cat(L), cat(M_)
    for o in opens: g = clip(refine(g, o.f, .1, .5, 2), lambda P: o.f(P) - .15 + .5 * (n3(P * 2.3, seed) - .5) - 2.4 * (hsh(np.floor(arc(P) / 1.05), seed + 3) - .45) * isinstance(o, Cut)); m = clip(refine(m, o.f, .1, .4, 2), lambda P: o.f(P) + .15)
    return sooty(warp(under(raw, bits(cat([g, m]), .35), t), mover(opens, extra)), opens, .15)
def runs(raw, cut, seed, opens, extra, room, n=20, back=4.5):
    """단면 하나에서 밖으로 삐져나온 세로 보, 관, 늘어진 전선, 갑판 끝."""
    t = tree(raw); q = np.random.default_rng(seed); L = []; s = cut.s; ycut = cut.y0; rx, z0, z1 = room; sy = ycut - s * .6
    A = np.sort(q.uniform(0, 2 * np.pi, n)); R = section(t, sy - s * 1.2, A)
    for a, r in zip(A, R):
        if getattr(cut, "clear", 0) and math.sin(a) > .35: continue                         # 층이 읽히게 위쪽에서 단면을 가로질러 늘어지는 보는 뺀다
        d = np.array([math.cos(a), 0, math.sin(a)]); tip = q.uniform(-1.4, 3.0); y = np.array([-back, -1.2, 0, .5, 1]) ; yy = np.where(y < 0, y, y * tip); bend = np.where(y > 0, y ** 2, 0) * q.uniform(-.5, .9); P = np.stack([d[0] * (r - .3 + bend), ycut + s * yy, AX + d[2] * (r - .3 + bend) - np.where(y > 0, y ** 2, 0) * .2], 1); L.append(bar(P, .12, .18, str(q.choice(["edged", "edge"])), d, dent=.16, seed=seed + len(L)))
    for i in range(n):                                                                    # 외피와 방 사이의 관
        side = q.choice([-1, 1]); top = q.uniform() < .45 and not getattr(cut, "clear", 0); p = np.array([q.uniform(-rx, rx), z1 + q.uniform(.25, .9)]) if top else np.array([side * (rx + q.uniform(.35, 1.3)), q.uniform(z0 - .3, z1)]); tip = q.uniform(-.8, 1.8); y = np.linspace(0, 1, 5); P = np.stack([np.full(5, p[0]) + y ** 3 * q.normal() * .5, ycut + s * (-back + (back + tip) * y), p[1] - y ** 4 * q.uniform(0, 1.0)], 1); r = q.choice([.05, .07, .1, .16]); L.append(beam(P, r, 0, q.choice(["burnt", "burnt", "insul", "cable"]), n=5))
    for i in range(int(n * 1.5)):                                                          # 늘어진 전선
        z = q.choice([z1 + .1, (z0 + z1) / 2 + q.uniform(-.2, .4)]); x = q.uniform(-rx, rx); y0 = float(anchor(cut, (x, ycut + s * .5, z), np.array([0, s, 0.]))[1]); ln = q.uniform(.7, 2.6); w = np.linspace(0, 1, 6); P = np.stack([x + w * q.normal() * .35 + np.sin(w * 5) * .05, y0 + s * np.sqrt(w) * q.uniform(.1, .7), z - ln * w ** 1.4], 1); L.append(beam(P, q.uniform(.016, .036), 0, "cable", n=3))
    g = cat(L)
    for o in opens:
        if o is not cut: g = clip(g, o.frame)
    return sooty(warp(g, lambda P: extra(P) if extra else P), opens, .3)
def flaps(raw, cut, seed, n=6):
    """찢긴 끝에 매달린 채 말려 올라간 외판."""
    q = np.random.default_rng(seed); L = []; c0 = raw.P.mean(1); an = np.linspace(0, 2 * np.pi, n, endpoint=False) + q.uniform(0, .6, n); t = tree(raw); s = cut.s
    for i, a in enumerate(an):
        if math.sin(a) < -.4: continue                                                    # 바닥 쪽 말린 판은 드나드는 길을 막는다
        d = np.array([math.cos(a), 0, math.sin(a)]); u = arc(np.array([[d[0], 0, AX + d[2]]])); yh = cut.y0 + s * (float(cut.low(u)[0]) - .5); ln, wd = q.uniform(.9, 1.9), q.uniform(.45, 1.1); yc = yh + s * ln * .85; r = section(t, yh + s * .4, np.array([a, a + .05, a - .05]))[0]; c = d * r + np.array([0, yc, AX]); near = raw.take(np.linalg.norm(c0 - c, axis=1) < ln + wd + 3)
        if len(near) < 8: continue
        b = Blob(c, d, ln, wd, seed + i, .3, 1.2); g, r_ = broken(near, [b], None, .08, .75, 9, .2); g = cat([g, r_])
        if not len(g): continue
        g = clip(g, lambda P: -.3 - s * (P[:, 1] - yh))
        g = bits(g, 9)
        if not len(g) or (s * (g.P[..., 1] - yh)).min() > -.15: continue                   # 배에 붙어 있지 않은 판은 버린다
        Rc = q.uniform(.8, 2.4); sg = 1 if q.uniform() < .72 else -1; tw = q.normal() * .25
        def bend(P): k = np.maximum(0, s * (P[:, 1] - yh)); ph = np.minimum(k / Rc, 2.3); Q = P.copy(); Q[:, 1] = np.where(k > 0, yh + s * Rc * np.sin(ph), P[:, 1]); return Q + d * (sg * Rc * (1 - np.cos(ph)))[:, None] + np.cross(d, [0, 1, 0]) * (tw * k ** 1.5)[:, None] - d * .02
        L.append(warp(g, bend))
    return sooty(cat(L), [cut], .2)
STRUCT = ("wall_hangar", "wall_plain", "wall_pipe", "wall_tech", "locker", "floor", "ceiling", "strip", "door", "truss", "catwalk", "stair", "steps", "rail", "tray", "door_leaf", "wall_low", "window")
SOLID = ("wall_hangar", "wall_plain", "wall_pipe", "wall_tech", "locker", "floor", "ceiling", "door", "catwalk", "stair", "reactor", "container", "tank")
REUSE = ("rail", "strip", "catwalk", "stair", "steps", "tray", "truss", "door_leaf")      # 여기와 세간은 찢기지 않았으면 같은 메시를 되풀이해 쓴다
THIN = ("rail", "strip", "tray", "truss", "steps", "plank", "monitors")                   # 멀리서는 통째로 뺀다
STAIR = None                                                                              # 매달릴 통로를 잃은 계단이 쓰러진 자리: (행렬, 휨)
def zone(c): return "Hangar" if abs(c[1]) < 11.5 else ("Aft" if c[1] < 0 else "FrontUp" if c[2] > 9.1 else "FrontLow")
def rooms(box, opens, extra, seed, lost=.08, skip=(), only=None, more=()):
    """배 안 모듈을 실제 자리에서 가져와 찢는다. 반환: 묶음, 충돌 상자들."""
    x0, x1, y0, y1, z0, z1 = box; q = np.random.default_rng(seed); L, C, I_ = {}, [], []; mv = mover([o for o in opens if isinstance(o, Wound)], extra, .9)
    for name, d in [*lay().items(), *more]:
        m = np.array(d["m"]); k = d["mesh"]
        if k in HULLS or k in skip or name in skip or not os.path.exists(f"{SRC}/{k}.npz"): continue
        g0 = load(k); mm = g0.P.reshape(-1, 3); c = (m @ np.append((mm.min(0) + mm.max(0)) / 2, 1))[:3]
        if not (x0 < c[0] < x1 and y0 < c[1] < y1 and z0 < c[2] < z1): continue
        near = max(o.inner(c[None])[0] for o in opens); r = q.uniform()
        if k not in STRUCT and near > -.7: continue
        if k in STRUCT and r < lost and k not in ("floor", "stair"): continue
        whole = k in REUSE and k != "catwalk"
        if whole and near > (-.2 if k != "stair" else .6) and not (k == "stair" and STAIR): continue
        if k in ("wall_plain", "wall_hangar", "wall_tech", "wall_pipe", "ceiling", "tray", "truss", "rail") and near > -3 and q.uniform() < .35: m = m @ E3(q.uniform(-9, 9), q.uniform(-5, 5), q.uniform(-4, 4))
        elif k not in STRUCT and k != "reactor" and near > -4: m = T(*(q.normal(size=3) * (.3, .4, 0))) @ m @ E3(0, 0, q.uniform(-35, 35))
        if k == "stair" and STAIR: m = STAIR[0]; g = warp(mov(g0, m), STAIR[1]); L.setdefault(zone(c), []).append(sooty(warp(g, mv), [], .15)); p_ = g.P.reshape(-1, 3); C.append(np.array([[(p_[:, 0].min(), p_[:, 0].max())[i & 1], (p_[:, 1].min(), p_[:, 1].max())[i >> 1 & 1], (p_[:, 2].min(), p_[:, 2].max())[i >> 2]] for i in range(8)])); continue
        g = mov(g0, m)
        if k.startswith("wall") or k in ("ceiling", "floor"):                              # 방 바깥쪽 면은 안쪽 도장과 단열재
            e = np.ptp(mm, axis=0); ax = 2 if k in ("ceiling", "floor") else int(np.argmin(e[:2])); u = m[:3, ax] / np.linalg.norm(m[:3, ax]); u = u * (1 if u @ (np.array([c[0], c[1], 0 if k == "floor" else 99]) if ax == 2 else np.array([c[0], c[1], 0]) * np.abs(u)) > 0 else -1); u = -np.abs(u) if k == "floor" else u; b = (g.N.mean(1) @ u > .6)
            if k.startswith("wall") and near > -3.5:
                lo_, hi_ = mm.min(0), mm.max(0); al = 1 - ax; sg = 1 if m[:3, ax] @ u > 0 else -1; fc = (hi_ if sg > 0 else lo_)[ax]; B_ = []; vec = np.zeros(3); vec[ax] = sg; pt = lambda a_, z_, o_=.02: np.eye(3)[al] * a_ + np.array([0, 0, z_]) + np.eye(3)[ax] * (fc + sg * o_)
                xs = np.linspace(lo_[al] + .12, hi_[al] - .12, 3); zs = np.linspace(lo_[2] + .1, hi_[2] - .1, 3)
                for a_ in xs: B_.append(bar([pt(a_, zs[0], .08), pt(a_, zs[-1], .08)], .1, .14, "edge", vec, holes=False, seed=int(a_ * 9) % 7))
                for i_ in range(2):
                    for j_ in range(2):
                        if q.uniform() < .55: B_.append(pad(pt(xs[i_] + .07, zs[j_]), pt(xs[i_ + 1] - .07, zs[j_]), pt(xs[i_ + 1] - .07, zs[j_ + 1]), pt(xs[i_] + .07, zs[j_ + 1]), vec, q, q.uniform() < .25))
                back = mov(cat(B_), m); back.X[..., 13:16] = back.P
            else: back = None
            g.M[b] = MI["primer"]; g.X[b, :, 6:8] = boxuv(g.P[b], g.N[b])
            if back is not None: g = cat([g, back])
        if name.endswith("_b") and k == "floor": g.M[:] = MI["primer"]; g.X[..., 6:8] = boxuv(g.P, g.N)
        for o in opens:
            if len(g) and not whole and o.inner(g.P.reshape(-1, 3)).max() > -.6:
                F = lambda P: o.inner(P) + (n3(P * 1.6, seed) - .5) * 1.1 + (n3(P * 5.5, seed + 1) - .5) * .34
                pl = k.startswith("wall") or k in ("ceiling", "floor"); g = clip(refine(g, F, .06, .6, 3) if pl else refine(g, F, .2, 1.2, 1), F)
                if k.startswith("wall") and len(g): g = bits(g, 1.5); g.M[g.M == MI["dead"]] = MI["primer"]
                if k in STRUCT and len(g): g = warp(g, lambda P: P + (np.stack([n3(P * 1.3, i) - .5 for i in (61, 62, 63)], 1) * .75 + np.stack([n3(P * 2.6, i) - .5 for i in (64, 65, 66)], 1) * .12) * (.3 if k == "floor" else 1) * np.exp(-np.maximum(0, -F(P)) / .32)[:, None]); g = cat([g, rim(g, .045, .3)]) if pl else g
        if not len(g): continue
        g = sooty(warp(g, mv), opens, .12); g.X[..., 8] *= .55; 
        if (whole or (k == "catwalk" or k not in STRUCT) and near < -1.2) and np.linalg.det(m[:3, :3]) > 0: I_.append((zone(c), k, T(*(mv(c[None])[0] - c)) @ m))      # 자리만 옮긴다
        else: L.setdefault(zone(c), []).append(g)
        if k in SOLID:
            loc = lambda P: (np.c_[P, np.ones(len(P))] @ np.linalg.inv(m).T)[:, :3]; h = refine(g, lambda P: np.zeros(len(P)), 9, .8, 5) if (g.X[..., 12] > .999).any() else g; p = loc(h.X[..., 13:16].reshape(-1, 3)); lo, hi = p.min(0), p.max(0); cells = [(lo, hi)]
            if h is not g:                                                                # 뜯긴 모듈은 칸으로 나눠 남은 자리만 막는다
                nb = np.maximum(1, np.round((hi - lo) / .8)).astype(int); nb[np.argmin(hi - lo)] = 1; ce = p.reshape(-1, 3, 3).mean(1); q_ = np.minimum((ce - lo) / (hi - lo + 1e-6) * nb, nb - 1).astype(int); tp = p.reshape(-1, 3, 3); cells = [(tp[(q_ == u).all(1)].min((0, 1)), tp[(q_ == u).all(1)].max((0, 1))) for u in np.unique(q_, axis=0)]
            for lo, hi in cells:
                if np.sort(hi - lo)[1] < .12: continue
                hi = np.maximum(hi, lo + .05); w_ = [o.way for o in opens if getattr(o, "way", None)]; w = np.array([[lo[0] if i & 1 else hi[0], lo[1] if i & 2 else hi[1], lo[2] if i & 4 else hi[2], 1] for i in range(8)]) @ m.T; e0, e1 = w[:, :3].min(0), w[:, :3].max(0)
                if any(e1[0] > -9.5 and e0[0] < -5 and e1[1] > y_ - 1.1 and e0[1] < y_ + 1.1 and e1[2] > z_ + .25 and e0[2] < z_ + 2.2 for y_, _, z_, _ in w_): continue      # 드나드는 자리: 보이는 모양이 비어 있는데 상자만 걸치는 것
                C.append(mv(w[:, :3]))
    return {z: cat(v) for z, v in L.items()}, C, I_
def paint(text, skin, at, d, up, h, mat="stencil", italic=0):
    """번호를 외피에 붙인다: 글자 면을 잘게 나눠 외피로 쏘아 앉힌다."""
    cu = bpy.data.curves.new("t", "FONT"); cu.body = text; cu.size = h * 1.38; cu.align_x = "CENTER"; cu.align_y = "CENTER"; o = bpy.data.objects.new("t", cu); me = bpy.data.meshes.new_from_object(o); me.calc_loop_triangles(); v = np.array([x.co for x in me.vertices]); t = np.array([x.vertices for x in me.loop_triangles]); g = soup(v[t], mat=mat)
    xs = v[:, 0]; w = h * .035                                                            # 스텐실 다리: 글자마다 가는 틈
    g = clip(refine(g, lambda P: np.zeros(len(P)), 9, .28), lambda P: w - np.abs(P[:, 1] - h * .02) - (np.abs(np.sin(P[:, 0] * 2.2 / h)) > .55) * 9); at, d, up = (np.array(x, float) for x in (at, d, up)); d /= np.linalg.norm(d); up -= d * up.dot(d); up /= np.linalg.norm(up); r = np.cross(d, up); tr = tree(skin); P = g.P.reshape(-1, 3); Q = np.full_like(P, np.nan); N = np.zeros_like(P)
    for i, p in enumerate(P):
        s = at + r * p[0] + up * p[1]; hit = tr.ray_cast(Vector(s - d * 5), Vector(d), 9)
        if hit[0] is not None: Q[i] = np.array(hit[0]) - d * .018; N[i] = hit[1]
    Q = Q.reshape(-1, 3, 3); z = Q @ d; k = np.isfinite(z).all(1) & (np.ptp(z, axis=1) < .16); g = soup(Q[k], N.reshape(-1, 3, 3)[k], mat=mat); g.X[..., 11] = 1; return g

# ================= 땅 =================
class Land:
    """파인 자국과 밀려 올라온 흙. 오래 쌓인 모래가 아니라 방금 부딪친 땅이다."""
    def __init__(s, size, step, seed, center=(0, 0)): s.size, s.step, s.seed, s.c = size, step, seed, center; s.feet, s.ruts, s.flat, s.burn, s.ramp, s.taper = [], [], [], [], [], []; s.banks, s.craters, s.clods, s.wind, s.gouges = [], [], [], (-.25, -.97), []
    def rut(s, p, q, w, d): s.ruts.append((np.array(p, float), np.array(q, float), w, d))
    def bank(s, pts, H, w):
        """선체에 붙은 흙둑: 꺾은선을 따라 높이 H, 폭 w."""
        pts = np.array(pts, float); s.banks.append((np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / .5))) for a, b in zip(pts[:-1], pts[1:])]), H, w))
    def foot(s, P, amp=.8, w=1.3):
        """땅에 박힌 부분의 자리(가까운 점들)를 적어 둔다."""
        P = P[(P[:, 2] < .9) & (P[:, 2] > -2.5)]
        if len(P): k = np.unique(np.round(P[:, :2] / .5), axis=0) * .5; s.feet.append((k, amp, w))
    def grid(s):
        n = int(s.size / s.step) + 1; g = np.linspace(-s.size / 2, s.size / 2, n); X, Y = np.meshgrid(g + s.c[0], g + s.c[1], indexing="ij"); s.X, s.Y = X, Y; Q = np.stack([X, Y, 0 * X], -1); h = (n3(Q / 23, s.seed) - .5) * 1.1 + (n3(Q / 7, s.seed + 1) - .5) * .28; h *= sst(10, 60, np.hypot(X - s.c[0], Y - s.c[1])) * .8 + .2; rough = 0 * X; nz = fbm(Q / 1.7, s.seed + 4); nz2 = n3(Q / .8, s.seed + 5)
        for p, q, w, d in s.ruts:
            v = q - p; L = np.linalg.norm(v); la = ((X - p[0]) * v[1] - (Y - p[1]) * v[0]) / L; u = ((X - p[0]) * v[0] + (Y - p[1]) * v[1]) / L; e = np.abs((X - p[0]) * v[1] - (Y - p[1]) * v[0]) / L / w * (1 + (nz - .5) * .5); k = sst(-3, 4, u) * (1 - sst(L - 2, L + 5, u)); sc = (n1(la / .9 + .5 * n1(u / 9, s.seed + 21), s.seed + 22) - .5) * .5 + (n1(la / 2.6 + n1(u / 17, s.seed + 23), s.seed + 24) - .5) * .6; h += k * (np.exp(-e ** 4) * (-d + min(d, 1.) * sc) + d * 1.05 * np.exp(-((e - 1.32 - .16 * (n1(u / 4.3, s.seed + 25) - .5)) / .27) ** 2) * (.25 + 1.5 * nz) * (.55 + .9 * n1(u / 5.2 + 40 * (la > 0), s.seed + 26))) ; rough = np.maximum(rough, k * np.exp(-(e / 1.6) ** 4))
        for a, v, n_, L, w, d in s.gouges:
            u = (X - a[0]) * v[0] + (Y - a[1]) * v[1]; la = (X - a[0]) * n_[0] + (Y - a[1]) * n_[1]; f = np.clip((u + L) / L, 0, 1.2); sd = int(abs(a[0] * 7 + a[1] * 3)); wob = (n1(u / 2.3, sd) - .5) * .5 * w; e = np.abs(la + wob) / (w * (.35 + .65 * f) * (.75 + .5 * n1(u / 1.4, sd + 1))); k = np.where((u > -L) & (u < w), 1, 0) * sst(0, .5, f) * (1 - sst(-.2 * w, w, u)); gr = np.where(n1(la / (w * .42) + 9, sd + 2) > .42, 1, .35) * (.55 + .9 * n1(u / 1.1 + la, sd + 3))
            h += k * (-d * np.exp(-e ** 4) * gr + d * .55 * np.exp(-((e - 1.3) / .3) ** 2) * np.clip(2.6 * n1(u / 1.2 + 30 * (la > 0), sd + 4) - .9, 0, 1.6)); rough = np.maximum(rough, k * np.exp(-(e / 1.5) ** 4) * .9)
        for x, y, r, dp, H, an, sp in s.craters:                                           # 부딪친 구덩이: 앞쪽 테두리로 흙이 높이 밀리고 살처럼 튄다
            rr = np.hypot(X - x, Y - y); a = np.arctan2(Y - y, X - x); f = 1 - sst(sp * .6, sp * 1.25, np.abs(np.angle(np.exp(1j * (a - rad(an)))))); rr = rr * (1 + .30 * (n3(Q / 4.1, s.seed + 31) - .5)); ray = n1(a * 7 + 50, s.seed + 32) ** 2
            h += -dp * np.exp(-(rr / r) ** 4) + H * np.exp(-((rr - 1.3 * r) / (.36 * r)) ** 2) * (.12 + .88 * f) * (.45 + 1.1 * nz) + .75 * H * ray * f * np.exp(-np.maximum(0, rr - 1.4 * r) / (.9 * r)) * sst(1.1 * r, 1.5 * r, rr) * .6; rough = np.maximum(rough, np.exp(-np.maximum(0, rr / r - 1.5) ** 2 * 2.0) * (.35 + .65 * f))
        for pts, H, w in s.banks:
            b = np.full(X.shape, 9e9)
            for p in pts: b = np.minimum(b, np.hypot(X - p[0], Y - p[1]))
            h += H * np.exp(-(b / w) ** 2) * (.35 + 1.25 * nz) * (.65 + .7 * n3(Q / 3.3, s.seed + 41)); rough = np.maximum(rough, np.exp(-(b / (w * 1.5)) ** 2))
        h = settle(h, s.step); s.h0 = h.copy()
        for pts, amp, w in s.feet:
            d = np.full(X.shape, 9e9); lo, hi = pts.min(0) - 8, pts.max(0) + 8; m = (X > lo[0]) & (X < hi[0]) & (Y > lo[1]) & (Y < hi[1]); A = np.stack([X[m], Y[m]], 1); b = np.full(len(A), 9e9)
            for i in range(0, len(pts), 256): b = np.minimum(b, np.sqrt(((A[:, None] - pts[None, i:i + 256]) ** 2).sum(-1)).min(1))
            d[m] = b; h += amp * np.exp(-(d / w) ** 1.5) * (.35 + 1.1 * nz); rough = np.maximum(rough, np.exp(-(d / (w * 2)) ** 2))
        h = settle(h, s.step)
        for _ in range(int(2.2 / s.step ** 2)): e = np.pad(h, 1, mode="edge"); h = h * .5 + (e[:-2, 1:-1] + e[2:, 1:-1] + e[1:-1, :-2] + e[1:-1, 2:]) * .125      # 능선을 둥글게
        h = h + rough * ((nz2 - .5) * .20 + (nz - .5) * .26); s.rough = rough
        for M, (x0, x1, y0, y1), z in s.flat:                                              # 방 바닥 밑: 흙이 바닥을 뚫고 올라오지 않게
            Mi = np.linalg.inv(M); l = np.stack([X, Y, h, np.ones_like(X)], -1) @ Mi.T; m = (l[..., 0] > x0) & (l[..., 0] < x1) & (l[..., 1] > y0) & (l[..., 1] < y1); e = np.minimum(l[..., 1] - y0, y1 - l[..., 1]); lim = z - .10 + .16 * np.exp(-np.maximum(0, e) / 1.0); top = M[2, 2]; h = np.where(m, np.minimum(h, h + (lim - l[..., 2]) * top), h)
        for M, (x0, x1, y0, y1), z, yt, k in s.taper:                                      # 박힌 배 속: 흙은 단면 쪽에만 비탈로 남고 안쪽 갑판은 드러난다
            for _ in range(3): Mi = np.linalg.inv(M); l = np.stack([X, Y, h, np.ones_like(X)], -1) @ Mi.T; m = (l[..., 0] > x0) & (l[..., 0] < x1) & (l[..., 1] > y0) & (l[..., 1] < y1); lim = z - .12 + np.maximum(0, l[..., 1] - yt + (nz - .5) * 1.2) * k; h = np.where(m, np.minimum(h, h + (lim - l[..., 2]) * M[2, 2]), h)
        for M, (x0, x1, y0, y1), z, w in s.ramp:                                           # 미끄러지며 뚫린 자리로 밀려 올라온 흙: 바닥까지 걸어 올라가는 비탈
            Mi = np.linalg.inv(M); l = np.stack([X, Y, h, np.ones_like(X)], -1) @ Mi.T; d = np.hypot(np.maximum(0, np.maximum(x0 - l[..., 0], l[..., 0] - x1)), np.maximum(0, np.maximum(y0 - l[..., 1], l[..., 1] - y1))); h = h + (z - l[..., 2]) * M[2, 2] * (1 - sst(0, 1, d / w)) + (nz - .5) * .12 * np.exp(-((d / w - .5) / .3) ** 2)
        s.h = h; return s
    def at(s, x, y):
        i = np.clip((np.asarray(x) - s.X[0, 0]) / s.step, 0, s.X.shape[0] - 1.001); j = np.clip((np.asarray(y) - s.Y[0, 0]) / s.step, 0, s.X.shape[1] - 1.001); a, b = i.astype(int), j.astype(int); u, v = i - a, j - b; h = s.h; return h[a, b] * (1 - u) * (1 - v) + h[a + 1, b] * u * (1 - v) + h[a, b + 1] * (1 - u) * v + h[a + 1, b + 1] * u * v
    def scorch(s, V):
        b = np.zeros(len(V))
        for x, y, r, k in s.burn: wx, wy = s.wind; al = (V[:, 0] - x) * wx + (V[:, 1] - y) * wy; ac = (V[:, 0] - x) * wy - (V[:, 1] - y) * wx; d = np.hypot(al / np.where(al > 0, 2.1, .7), ac / (.75 + .02 * np.maximum(0, al))); b = np.maximum(b, k * np.exp(-(d / r) ** 2 * (.7 + 2.2 * fbm(V / 1.9, 3))))
        return b
    def mesh(s):
        n = s.X.shape[0]; V = np.stack([s.X, s.Y, s.h], -1).reshape(-1, 3); i = np.arange(n * n).reshape(n, n); F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); me = bpy.data.meshes.new("Ground"); me.from_pydata(V.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); a = me.color_attributes.new("Wear", "FLOAT_COLOR", "POINT")
        b = s.scorch(V)
        a.data.foreach_set("color", np.stack([b, s.rough.ravel(), 0 * b, 0 * b + 1], 1).ravel().astype(np.float32)); return me

def rgi(l, h, a): i, j = int(np.clip((a[0] - l.X[0, 0]) / l.step, 0, len(h) - 1)), int(np.clip((a[1] - l.Y[0, 0]) / l.step, 0, len(h) - 1)); return h[max(0, i - 1):i + 2, max(0, j - 1):j + 2].mean()
def settle(h, step, it=70, tan=.60):
    for _ in range(it):
        d = np.zeros_like(h)
        for ax in (0, 1):
            e = np.diff(h, axis=ax); m = np.sign(e) * np.maximum(0, np.abs(e) - tan * step) * .24; a = [slice(None)] * 2; b = [slice(None)] * 2; a[ax], b[ax] = slice(None, -1), slice(1, None); d[tuple(a)] += m; d[tuple(b)] -= m
        h = h + d
    return h
def rock(q, w):
    """바람에 닳은 돌과 굳은 흙덩이: 매끈한 정다면체로 보이지 않게 크게 이지러뜨린다."""
    if not _ico:
        for n in (1, 2): b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=n, radius=1); _ico.append((np.array([v.co[:] for v in b.verts]), np.array([[v.index for v in f.verts] for f in b.faces]))); b.free()
    V, F = _ico[1 if w > .13 else 0]; o = q.uniform(0, 99, 3); p = V * (.55 + .75 * n3(V * 1.15 + o) + .35 * (n3(V * 2.6 + o) - .5))[:, None]; m = q.normal(size=3); m /= np.linalg.norm(m); p = p - np.maximum(0, p @ m - .45)[:, None] * m * .8; return p @ E3(*q.uniform(0, 360, 3))[:3, :3].T * w * [q.uniform(.9, 1.5), q.uniform(.8, 1.1), q.uniform(.55, .85)], F
_ico = []
def ground_mesh(name, V, F, rough=.8, land=None):
    if not V: return None
    k = np.cumsum([0] + [len(v) for v in V[:-1]]); me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate([f + a for f, a in zip(F, k)]).tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); a = me.color_attributes.new("Wear", "FLOAT_COLOR", "POINT"); W4 = np.tile([0, rough, 0, 1.], (len(me.vertices), 1))
    if land is not None: A_ = np.concatenate(V); h_ = land.h; land.h = land.rough; W4[:, 1] = land.at(A_[:, 0], A_[:, 1]); land.h = h_; W4[:, 0] = land.scorch(A_)
    a.data.foreach_set("color", W4.ravel().astype(np.float32)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); print("G", name, len(me.polygons)); return o
def clods(land, seed=5):
    """부딪쳐 튄 흙덩이와 돌: 반쯤 묻어 흩뿌린다. 땅과 함께 쓰는 것이라 배의 삼각형에는 넣지 않는다."""
    q = np.random.default_rng(seed); V, F = [], []
    for x, y, r, n, an, sp, *big in land.clods:
        for _ in range(n):
            a = rad(an) + q.normal() * sp; k = r * (.55 + .75 * q.uniform() ** 1.4); w = min(.62, float(np.exp(q.normal(-1.75, .55)))) if not big else big[0] * q.uniform(.5, 1.2); cx, cy = x + math.cos(a) * k, y + math.sin(a) * k; cx, cy = np.clip(cx, land.X.min() + 1, land.X.max() - 1), np.clip(cy, land.Y.min() + 1, land.Y.max() - 1)
            for u in range(int(q.integers(1, 4))): w_ = w * (1 if u == 0 else q.uniform(.2, .45)); p, f = rock(q, w_); g = np.array([cx, cy, 0]) + (q.normal(size=3) * w * 1.6 if u else 0); g[2] = float(land.at(g[0], g[1])) + w_ * .04; F.append(f); V.append(p + g)
    return ground_mesh("GroundClods", V, F)
def drifts(land, L, marks, seed=8):
    """선체가 땅에 닿은 선을 따라 낮은 모래 턱과 잔돌을 덮는다. 경계가 칼로 자른 듯 보이지 않게."""
    q = np.random.default_rng(seed); C = []
    for g in L:
        z = g.P[..., 2] - land.at(g.P[..., 0], g.P[..., 1]); k = (z.min(1) < 0) & (z.max(1) > 0); P, z = g.P[k], z[k]
        for e in range(3): a, b, u, v = P[:, e], P[:, (e + 1) % 3], z[:, e], z[:, (e + 1) % 3]; m = u * v < 0; t = (u[m] / (u[m] - v[m]))[:, None]; C.append((a[m] + (b[m] - a[m]) * t)[:, :2])
    C = np.concatenate(C) if C else np.zeros((0, 2)); q.shuffle(C); _, ix = np.unique(np.floor(C / .75).astype(int) @ [1, 100003], return_index=True); C = C[ix]
    for M, (x0, x1, y0, y1), _ in land.flat + [x[:3] for x in land.taper]: l = np.c_[C, land.at(C[:, 0], C[:, 1]), np.ones(len(C))] @ np.linalg.inv(M).T; C = C[~((l[:, 0] > x0 + .3) & (l[:, 0] < x1 - .3) & (l[:, 1] > y0 - .8) & (l[:, 1] < y1 + .8))]
    for _, p in marks: C = C[np.hypot(C[:, 0] - p[0], C[:, 1] - p[1]) > 1.5]
    A = np.arange(13) * 2 * np.pi / 13; R_ = np.array([.3, .6, .85, 1.0]); V, F = [], []; f = [[0, 1 + i, 1 + (i + 1) % 13] for i in range(13)] + [t for k in range(3) for i in range(13) for a, b, c, d in [(1 + k * 13 + i, 1 + k * 13 + 13 + i, 1 + k * 13 + 13 + (i + 1) % 13, 1 + k * 13 + (i + 1) % 13)] for t in ((a, b, c), (a, c, d))]; f = np.array(f)
    for x, y in C:
        r, H, ex, an = q.uniform(.5, 1.25), q.uniform(.07, .24), q.uniform(1, 1.9), q.uniform(0, 6.28); w = r * (1 + .35 * (n1(A * 1.4 + q.uniform(0, 90), 3) - .5)); rr = np.r_[0, np.repeat(R_, 13)]; aa = np.r_[0, np.tile(A, 4)]; ww = np.r_[0, np.tile(w, 4)]; u, v = np.cos(aa) * rr * ww * ex, np.sin(aa) * rr * ww; X, Y = x + u * math.cos(an) - v * math.sin(an), y + u * math.sin(an) + v * math.cos(an); V.append(np.stack([X, Y, land.at(X, Y) + H * (1 - rr ** 2) ** 1.5 * (.6 + .8 * n3(np.stack([X, Y, 0 * X], 1) * 2.1, 4)) - .03 * (rr > .99)], 1)); F.append(f)
        for _ in range(int(q.integers(0, 4))): cx, cy = x + q.normal() * .6, y + q.normal() * .6; w_ = float(np.exp(q.normal(-2.7, .5))); p, f_ = rock(q, min(w_, .2)); V.append(p + [cx, cy, float(land.at(cx, cy)) + H * .4]); F.append(f_)
    return ground_mesh("GroundDrift", V, F, .55, land)

# ================= 메시와 재질 =================
_im = {}
def img(name, data=False):
    if name not in _im:
        for e in (".jpg", ".png"):
            if os.path.exists(f"{OUT}/tex/{name}{e}"): _im[name] = bpy.data.images.load(f"{OUT}/tex/{name}{e}"); break
        if data: _im[name].colorspace_settings.name = "Non-Color"
    return _im[name]
CALM = .40; LUMA = .27; BASE = dict(bow=(.086, .086, .072), mid=(.082, .081, .066), stern=(.080, .079, .067), tower=(.092, .092, .080), hab=(.190, .182, .160), pod=(.082, .081, .069), turret=(.080, .080, .068), leg=(.080, .079, .067)); SAND = (.36, .27, .165); HAZE = (.60, .565, .50)
def material(name, tint=(1, 1, 1), sat=1.0):
    """함선 텍스처 + 꼭짓점 색(그을림, 먼지). 새 텍스처를 만들지 않는다. 같은 식을 게임 셰이더로 옮긴다."""
    m = bpy.data.materials.new("WR_" + name); m.use_nodes = True; nt = m.node_tree; N, K = nt.nodes, nt.links; b = N["Principled BSDF"]
    def nd(t, **k): x = N.new(t); [setattr(x, a, v) for a, v in k.items()]; return x
    def mth(op, a, c=None, d=None, clamp=False):
        x = nd("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, c, d)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    def mix(f, a, c):
        x = nd("ShaderNodeMix", data_type="RGBA"); (setattr(x.inputs[0], "default_value", f) if isinstance(f, (int, float)) else K.new(f, x.inputs[0]))
        for i, v in ((6, a), (7, c)):
            if isinstance(v, tuple): x.inputs[i].default_value = (*v, 1)
            else: K.new(v, x.inputs[i])
        return x.outputs[2]
    wear = nd("ShaderNodeSeparateColor"); att = nd("ShaderNodeVertexColor", layer_name="Wear"); K.new(att.outputs[0], wear.inputs[0]); geo = nd("ShaderNodeNewGeometry"); noi = nd("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = .9; noi.inputs["Detail"].default_value = 7; noi.inputs["Roughness"].default_value = .65; K.new(geo.outputs["Position"], noi.inputs["Vector"]); n = noi.outputs[0]
    def mask(ch, lo, hi, amp): x = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("ADD", ch, mth("MULTIPLY", mth("SUBTRACT", n, .5), amp)), x.inputs[0]); x.inputs[1].default_value, x.inputs[2].default_value = lo, hi; return x.outputs[0]
    def paint_():
        """배 안쪽 도장: 회녹색 단색, 옅은 때, 벗겨져 드러난 금속, 긁힘."""
        n2 = nd("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 11; n2.inputs["Detail"].default_value = 6; n2.inputs["Roughness"].default_value = .7; K.new(geo.outputs["Position"], n2.inputs["Vector"]); ch = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("ADD", n2.outputs[0], mth("MULTIPLY", mth("SUBTRACT", n, .5), .55)), ch.inputs[0]); ch.inputs[1].default_value, ch.inputs[2].default_value = .655, .69
        v = nd("ShaderNodeMapRange"); K.new(mth("ADD", mth("MULTIPLY", n, .75), mth("MULTIPLY", n2.outputs[0], .25)), v.inputs[0]); v.inputs[1].default_value, v.inputs[2].default_value = .30, .62; q = mix(v.outputs[0], (.062, .066, .052), (.122, .129, .098)); q = mix(ch.outputs[0], q, (.205, .195, .175)); return q, mth("SUBTRACT", .72, mth("MULTIPLY", ch.outputs[0], .28)), mth("MULTIPLY", ch.outputs[0], .7)
    HULL = name in MATS[:8] or name.endswith("_dead")
    gu = nd("ShaderNodeUVMap", uv_map="Ground"); gs = nd("ShaderNodeSeparateXYZ"); K.new(gu.outputs[0], gs.inputs[0]); gn = nd("ShaderNodeTexNoise"); gn.inputs["Scale"].default_value = 4.5; gn.inputs["Detail"].default_value = 6; gn.inputs["Roughness"].default_value = .62; K.new(geo.outputs["Position"], gn.inputs["Vector"]); gm = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); nr_ = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(gs.outputs[0], nr_.inputs[0]); nr_.inputs[1].default_value, nr_.inputs[2].default_value, nr_.inputs[3].default_value, nr_.inputs[4].default_value = 3.8, 7.0, 1, .35; nr = nr_.outputs[0]; K.new(mth("ADD", gs.outputs[0], mth("MULTIPLY", mth("SUBTRACT", gn.outputs[0], .5), .40)), gm.inputs[0]); gm.inputs[1].default_value, gm.inputs[2].default_value, gm.inputs[3].default_value, gm.inputs[4].default_value = .04, .20, 1, 0      # 땅에서 15~25cm까지만 들쭉날쭉하게 묻은 모래(픽셀마다 높이로)
    soot = mask(wear.outputs[0], .16, .80, 1.1); dust = mth("MAXIMUM", mask(wear.outputs[1], .25, .85, 1.0), gm.outputs[0]); r = None; met = 0.0; alpha = None
    FLAT = dict(melt=((.020, .019, .021), .30, .55), insul=((.235, .225, .185), .88, 0), primer=((.112, .119, .090), .62, .05), cable=((.012, .012, .013), .55, 0), dead=((.018, .02, .022), .35, .1), stencil=((.50, .485, .44), .75, 0))
    if name in FLAT or name == "burnt":
        if name == "burnt": tx = nd("ShaderNodeTexImage", image=img("burnt_color")); hs = nd("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = .22; hs.inputs["Value"].default_value = .62; K.new(tx.outputs[0], hs.inputs["Color"]); c, r, met = hs.outputs[0], .55, .7
        else: c, r, met = FLAT[name]
        if name in ("burnt", "insul", "melt", "primer"): tn = nd("ShaderNodeTexImage", image=img("burnt_normal", True)); nm = nd("ShaderNodeNormalMap"); nm.inputs[0].default_value = dict(melt=.8, primer=.35).get(name, 1.4); K.new(tn.outputs[0], nm.inputs[1]); K.new(nm.outputs[0], b.inputs["Normal"])
        if name == "insul": k_ = nd("ShaderNodeMapRange"); K.new(n, k_.inputs[0]); k_.inputs[1].default_value, k_.inputs[2].default_value = .34, .66; c = mix(k_.outputs[0], (.110, .104, .086), (.255, .243, .200)); qu = nd("ShaderNodeUVMap", uv_map="Detail"); qs = nd("ShaderNodeSeparateXYZ"); K.new(qu.outputs[0], qs.inputs[0]); ql = [mth("ABSOLUTE", mth("SUBTRACT", mth("FRACT", mth("MULTIPLY", qs.outputs[i_], 12.0)), .5)) for i_ in (0, 1)]; qh = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("MAXIMUM", *ql), qh.inputs[0]); qh.inputs[1].default_value, qh.inputs[2].default_value = .30, .49; c = mix(mth("MULTIPLY", qh.outputs[0], .62), c, (.050, .047, .038)); qb = nd("ShaderNodeBump"); qb.inputs["Distance"].default_value = .03; qb.invert = True; K.new(qh.outputs[0], qb.inputs["Height"]); K.new(nm.outputs[0], qb.inputs["Normal"]); K.new(qb.outputs[0], b.inputs["Normal"])      # 17cm 누빔
        if name == "primer":
            c, r, met = paint_(); pu = nd("ShaderNodeUVMap", uv_map="Detail"); pt_ = nd("ShaderNodeTexImage", image=img("hull_wreck_data", True)); K.new(pu.outputs[0], pt_.inputs[0]); ps = nd("ShaderNodeSeparateColor"); K.new(pt_.outputs[0], ps.inputs[0]); pg = nd("ShaderNodeCombineColor"); pk = mth("POWER", mth("MULTIPLY", ps.outputs[0], 2.0), 1.3); [K.new(pk, pg.inputs[i_]) for i_ in range(3)]; pm_ = nd("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); pm_.inputs[0].default_value = .8; K.new(c, pm_.inputs[6]); K.new(pg.outputs[0], pm_.inputs[7]); c = pm_.outputs[2]
        if name == "stencil": alpha = mth("SUBTRACT", 1, mask(wear.outputs[2], .10, .20, .9))
    else:
        tx = nd("ShaderNodeTexImage", image=img(name + "_color")); mk = nd("ShaderNodeTexImage", image=img(name + "_mask", True)); tn = nd("ShaderNodeTexImage", image=img(name + "_normal", True)); nm = nd("ShaderNodeNormalMap"); K.new(tn.outputs[0], nm.inputs[1]); K.new(nm.outputs[0], b.inputs["Normal"])
        sp = nd("ShaderNodeSeparateColor"); K.new(mk.outputs[0], sp.inputs[0]); hs = nd("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = sat; K.new(tx.outputs[0], hs.inputs["Color"]); tn_ = nd("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); tn_.inputs[0].default_value = 1; K.new(hs.outputs[0], tn_.inputs[6]); tn_.inputs[7].default_value = (*tint, 1); c = tn_.outputs[2]; r = mth("SUBTRACT", 1, mk.outputs[1]); met = sp.outputs[0]
        if HULL:
            lm = nd("ShaderNodeRGBToBW"); K.new(c, lm.inputs[0]); sc_ = nd("ShaderNodeVectorMath", operation="SCALE"); K.new(c, sc_.inputs[0]); K.new(mth("MINIMUM", 1, mth("DIVIDE", LUMA, mth("MAXIMUM", lm.outputs[0], .001))), sc_.inputs[3]); c = sc_.outputs[0]      # 그려 넣은 흰 반사광을 누른다
            v_ = nd("ShaderNodeMapRange"); K.new(n, v_.inputs[0]); v_.inputs[1].default_value, v_.inputs[2].default_value = .32, .66; bc = BASE.get(name.split("_")[0], BASE["mid"]); bp_ = mix(v_.outputs[0], tuple(x * .85 for x in bc), tuple(x * 1.6 for x in bc)); bw = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("ADD", wear.outputs[2], mth("MULTIPLY", mth("SUBTRACT", n, .5), .5)), bw.inputs[0]); bw.inputs[1].default_value, bw.inputs[2].default_value = .25, .70; bw = bw.outputs[0]
            c = mix(bw, c, bp_); r = mth("ADD", mth("MULTIPLY", r, mth("SUBTRACT", 1, bw)), mth("MULTIPLY", bw, .64)); met = mth("ADD", mth("MULTIPLY", met, mth("SUBTRACT", 1, bw)), mth("MULTIPLY", bw, .25)); hv = nd("ShaderNodeSeparateColor", mode="HSV"); K.new(tn_.outputs[2], hv.inputs[0]); ks = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("MULTIPLY", hv.outputs[1], mth("GREATER_THAN", hv.outputs[2], .10)), ks.inputs[0]); ks.inputs[1].default_value, ks.inputs[2].default_value = .45, .68; fl_ = mth("MULTIPLY", mth("MULTIPLY", nr, mth("SUBTRACT", 1, ks.outputs[0])), CALM); lb = nd("ShaderNodeRGBToBW"); K.new(c, lb.inputs[0]); sh_ = nd("ShaderNodeVectorMath", operation="SCALE"); K.new(bp_, sh_.inputs[0]); K.new(mth("MINIMUM", 1.25, mth("ADD", .45, mth("MULTIPLY", lb.outputs[0], 6.0))), sh_.inputs[3]); c = mix(fl_, c, sh_.outputs[0]); K.new(mth("MULTIPLY", mth("SUBTRACT", 1, mth("MULTIPLY", bw, .9)), mth("SUBTRACT", 1, mth("MULTIPLY", fl_, .7))), nm.inputs[0])      # 눈높이에서는 번진 그림 홈을 죽이고 또렷한 세부 무늬를 앞세운다
    if HULL: b.inputs["Specular IOR Level"].default_value = .28
    if name in MATS[:8] or name.endswith("_dead"):                                                                  # 외피의 뒷면: 황록 방청 도장과 단열재
        bf = geo.outputs["Backfacing"]; q_, qr, qm = paint_(); c = mix(bf, c, q_); fr = mth("SUBTRACT", 1, bf); r = mth("ADD", mth("MULTIPLY", mth("MAXIMUM", r, .78), fr), mth("MULTIPLY", qr, bf)); met = mth("ADD", mth("MULTIPLY", mth("MULTIPLY", met, .35), fr), mth("MULTIPLY", qm, bf))
    sv = nd("ShaderNodeVectorMath", operation="MULTIPLY"); K.new(geo.outputs["Position"], sv.inputs[0]); sv.inputs[1].default_value = (6.0, 6.0, 7.5); ns_ = nd("ShaderNodeTexNoise"); ns_.inputs["Detail"].default_value = 8; ns_.inputs["Roughness"].default_value = .68; K.new(sv.outputs[0], ns_.inputs["Vector"]); ws = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("ADD", mth("MULTIPLY", att.outputs[1], .16), ns_.outputs[0]), ws.inputs[0]); ws.inputs[1].default_value, ws.inputs[2].default_value = .70, .73; scr = mth("MULTIPLY", ws.outputs[0], mth("GREATER_THAN", att.outputs[1], .2)); c = mix(mth("MULTIPLY", scr, .26 if HULL else 0.0), c, (.165, .16, .15))      # 찢긴 자리 둘레의 벗겨진 도장
    if name in MATS[:8] or name.endswith("_dead"):                                         # 세부 무늬(hull_detail.py): 가까울수록 살아나고 25m 밖에서 사라진다
        cd = nd("ShaderNodeCameraData"); fd = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); K.new(mth("DIVIDE", cd.outputs["View Distance"], mth("ADD", 1, mth("MULTIPLY", nr, .6))), fd.inputs[0]); fd.inputs[1].default_value, fd.inputs[2].default_value, fd.inputs[3].default_value, fd.inputs[4].default_value = 6, 25, 1, 0; w_ = fd.outputs[0]
        sv = nd("ShaderNodeUVMap", uv_map="Detail"); dt = nd("ShaderNodeTexImage", image=img("hull_wreck_data", True)); su = nd("ShaderNodeVectorMath", operation="SCALE"); su.inputs[3].default_value = .62; K.new(sv.outputs[0], su.inputs[0]); K.new(su.outputs[0], dt.inputs[0]); ds = nd("ShaderNodeSeparateColor"); K.new(dt.outputs[0], ds.inputs[0])
        g2 = nd("ShaderNodeCombineColor"); k2 = mth("POWER", mth("MULTIPLY", ds.outputs[0], 2.0), mth("ADD", 1.4, mth("MULTIPLY", nr, .5))); [K.new(k2, g2.inputs[i]) for i in range(3)]; ml = nd("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); K.new(w_, ml.inputs[0]); K.new(c, ml.inputs[6]); K.new(g2.outputs[0], ml.inputs[7]); c = ml.outputs[2]
        r = mth("ADD", r, mth("MULTIPLY", mth("SUBTRACT", ds.outputs[1], .5), mth("MULTIPLY", w_, .9)), clamp=True); bm = nd("ShaderNodeBump"); bm.inputs["Distance"].default_value = .014; K.new(mth("MULTIPLY", w_, .9), bm.inputs["Strength"]); K.new(ds.outputs[2], bm.inputs["Height"]); K.new(nm.outputs[0], bm.inputs["Normal"]); K.new(bm.outputs[0], b.inputs["Normal"])
    c = mix(mth("MULTIPLY", soot, .80), c, (.017, .016, .015)); c = mix(mth("MULTIPLY", dust, .8), c, SAND); K.new(c, b.inputs["Base Color"])
    rr = nd("ShaderNodeMix"); K.new(mth("MAXIMUM", soot, dust), rr.inputs[0]); rr.inputs[3].default_value = .88 if name != "melt" else .34; (K.new(r, rr.inputs[2]) if not isinstance(r, float) else setattr(rr.inputs[2], "default_value", r)); K.new(rr.outputs[0], b.inputs["Roughness"])
    k = mth("SUBTRACT", 1, mth("MULTIPLY", mth("MAXIMUM", soot, dust), .85)); K.new(mth("MULTIPLY", met, k), b.inputs["Metallic"])
    if alpha: K.new(alpha, b.inputs["Alpha"])
    fog(nt, b); return m
def fog(nt, b, far=620.0):
    """먼 곳이 하늘빛에 묻히는 정도(게임의 안개 대신)."""
    N, K = nt.nodes, nt.links; cd = N.new("ShaderNodeCameraData"); a = N.new("ShaderNodeMath"); a.operation = "DIVIDE"; K.new(cd.outputs["View Distance"], a.inputs[0]); a.inputs[1].default_value = -far; e = N.new("ShaderNodeMath"); e.operation = "EXPONENT"; K.new(a.outputs[0], e.inputs[0]); f = N.new("ShaderNodeMath"); f.operation = "SUBTRACT"; f.inputs[0].default_value = 1; K.new(e.outputs[0], f.inputs[1]); em = N.new("ShaderNodeEmission"); em.inputs[0].default_value = (*HAZE, 1); mx = N.new("ShaderNodeMixShader"); K.new(f.outputs[0], mx.inputs[0]); K.new(b.outputs[0], mx.inputs[1]); K.new(em.outputs[0], mx.inputs[2]); K.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
def sandmat():
    m = bpy.data.materials.new("SandPreview"); m.use_nodes = True; nt = m.node_tree; N, K = nt.nodes, nt.links; b = N["Principled BSDF"]; geo = N.new("ShaderNodeNewGeometry"); sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs[3].default_value = .22; K.new(geo.outputs["Position"], sc.inputs[0]); t = N.new("ShaderNodeTexImage"); t.image = img("Ground080_color"); t.projection = "BOX"; t.projection_blend = .4; K.new(sc.outputs[0], t.inputs[0]); tn = N.new("ShaderNodeTexImage"); tn.image = img("Ground080_normal", True); tn.projection = "BOX"; tn.projection_blend = .4; K.new(sc.outputs[0], tn.inputs[0]); nm = N.new("ShaderNodeNormalMap"); nm.inputs[0].default_value = .8; K.new(tn.outputs[0], nm.inputs[1])
    noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 2.3; noi.inputs["Detail"].default_value = 9; K.new(geo.outputs["Position"], noi.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .35; K.new(noi.outputs[0], bp.inputs["Height"]); K.new(nm.outputs[0], bp.inputs["Normal"]); K.new(bp.outputs[0], b.inputs["Normal"]); at = N.new("ShaderNodeVertexColor"); at.layer_name = "Wear"; sp = N.new("ShaderNodeSeparateColor"); K.new(at.outputs[0], sp.inputs[0]); K.new(sp.outputs[1], bp.inputs["Strength"])
    x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; q = N.new("ShaderNodeMath"); q.operation = "MULTIPLY"; q.inputs[1].default_value = .55; K.new(sp.outputs[1], q.inputs[0]); K.new(q.outputs[0], x.inputs[0]); K.new(t.outputs[0], x.inputs[6]); x.inputs[7].default_value = (.17, .112, .066, 1); y = N.new("ShaderNodeMix"); y.data_type = "RGBA"; ns = N.new("ShaderNodeMath"); ns.operation = "MULTIPLY_ADD"; ns.use_clamp = True; K.new(sp.outputs[0], ns.inputs[0]); mr = N.new("ShaderNodeMath"); mr.operation = "MULTIPLY"; mr.inputs[1].default_value = 1.35; K.new(noi.outputs[0], mr.inputs[0]); K.new(mr.outputs[0], ns.inputs[1]); ns.inputs[2].default_value = 0; K.new(ns.outputs[0], y.inputs[0]); K.new(x.outputs[2], y.inputs[6]); y.inputs[7].default_value = (.060, .046, .034, 1); K.new(y.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .95; fog(nt, b); return m
MAT = {}
def build(name, g, land=None, cullz=.7):
    """삼각형 묶음을 물체로. 땅속 깊이 묻힌 면은 버리고, 땅 가까이 튄 흙먼지를 얹는다."""
    if land is not None:
        p = g.P.reshape(-1, 3); z = (p[:, 2] - land.at(p[:, 0], p[:, 1])).reshape(-1, 3); k = z.max(1) > -cullz; g = g.take(k); z = z[k]; up = np.clip(g.N[..., 2], 0, 1); pl = name.endswith("_Plates"); g.X[..., 9] = np.clip(np.maximum(g.X[..., 9], (.35 if pl else 0) * np.exp(-np.maximum(0, z) / .10)) + .16 * up, 0, 1)
    first, inv = weld(g.P, 5e-4); I = inv.reshape(-1, 3); ok = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2]); g = g.take(ok); I = I[ok]; V = np.zeros((len(first), 3)); V[I.ravel()] = g.P.reshape(-1, 3); me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel().astype(np.float32)); n = len(I); me.loops.add(n * 3); me.loops.foreach_set("vertex_index", I.ravel().astype(np.int32)); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(n, dtype=np.int32) * 3)
    used = np.unique(g.M); re = np.zeros(len(MATS), int); re[used] = np.arange(len(used)); me.polygons.foreach_set("material_index", re[g.M].astype(np.int32)); [me.materials.append(MAT.get(MATS[i]) or MAT.setdefault(MATS[i], bpy.data.materials.new("WR_" + MATS[i]))) for i in used]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", g.U.reshape(-1).astype(np.float32)); oP = g.X[..., 13:16]; oN = np.cross(oP[:, 1] - oP[:, 0], oP[:, 2] - oP[:, 0]); oN /= np.linalg.norm(oN, axis=1)[:, None] + 1e-12; me.uv_layers.new(name="Detail").data.foreach_set("uv", boxuv(oP, np.repeat(oN[:, None], 3, 1), 2.0).reshape(-1).astype(np.float32)); gz = np.full((n, 3), 9.) if land is None else g.P[..., 2] - land.at(g.P[..., 0], g.P[..., 1]); me.uv_layers.new(name="Ground").data.foreach_set("uv", np.stack([gz, 0 * gz], -1).reshape(-1).astype(np.float32)); me.uv_layers.active_index = 0; a = me.color_attributes.new("Wear", "BYTE_COLOR", "CORNER"); w = np.clip(g.W, 0, 1).reshape(-1, 4).copy(); a.data.foreach_set("color_srgb" if False else "color", w.ravel().astype(np.float32)); me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(n, bool)); nr = g.N.reshape(-1, 3); nr = nr / (np.linalg.norm(nr, axis=1)[:, None] + 1e-9); me.normals_split_custom_set(nr.tolist()); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); print("G", name, "삼각형", n, {MATS[i]: int((g.M == i).sum()) for i in used}); return o
def colmesh(name, boxes, extra=None):
    """충돌 상자들(꼭짓점 8개씩)을 한 메시로."""
    V, F = [], []
    for b in boxes: n = len(V); V += [tuple(p) for p in b]; F += [tuple(n + i for i in q) for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.hide_render = True; return o
def hullcol(raw, y0, y1, opens, M, extra=None, step=1.6, n=20):
    """외피 충돌 모양: 단면 고리를 이은 거친 껍데기. 뚫린 자리는 비운다."""
    t = tree(raw); A = np.linspace(0, 2 * np.pi, n + 1)[:-1]; R = []
    for y in np.arange(y0, y1 + .01, step): r = section(t, y, A); R.append(np.stack([np.cos(A) * r, np.full(n, y), AX + np.sin(A) * r], 1))
    g = loft(np.array(R), True, "dead", smooth=False); 
    for o in opens: g = clip(refine(g, o.f, .3, .9, 3), lambda P: o.f(P) + .3)
    g.X[..., :3] = (extra(g.P.reshape(-1, 3)) if extra else g.P.reshape(-1, 3)).reshape(-1, 3, 3); return mov(g, M)
def rawmesh(name, g):
    first, inv = weld(g.P, 1e-3); V = np.zeros((len(first), 3)); V[inv] = g.P.reshape(-1, 3); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], inv.reshape(-1, 3).tolist()); me.validate(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.hide_render = True; return o
def hullbox(name, g):
    """부품 충돌: 볼록 껍질을 줄인 것."""
    bm = bmesh.new(); p = g.P.reshape(-1, 3); q = np.unique(np.round(p / .35), axis=0) * .35; [bm.verts.new(v) for v in q]; r = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS"); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.hide_render = True; return o
def mark(name, p): o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.location = p; o.empty_display_size = .5; return o

# ================= 배 세 척과 파편 =================
def thin(g, k):
    """면을 k배로 줄인다(자르기 전에만)."""
    if k >= 1: return g
    first, inv = weld(g.P, 1e-4); V = np.zeros((len(first), 3)); V[inv] = g.P.reshape(-1, 3); out = []
    for mt in np.unique(g.M):
        m = g.M == mt; I = inv.reshape(-1, 3)[m]; ok = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2]); u, J = np.unique(I[ok], return_inverse=True); me = bpy.data.meshes.new("t"); me.from_pydata(V[u].tolist(), [], J.reshape(-1, 3).tolist()); me.uv_layers.new(name="UVMap").data.foreach_set("uv", g.U[m][ok].reshape(-1).astype(np.float32)) if len(me.polygons) == ok.sum() else None
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = k; d.use_collapse_triangulate = True; e = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); P, N, U, _ = arrays(e); s = soup(P, N, U); s.M[:] = mt; out.append(s); bpy.data.objects.remove(o)
    return cat(out)
def seen(L, land, eyes):
    """사람이 갈 수 있는 자리(바깥 격자, 배 안, 높은 데) 어디서도 보이지 않는 면을 찾는다. 한도 안에서 보이는 면에 삼각형을 쓰려고."""
    P = np.concatenate([g.P for g in L]); t = BVHTree.FromPolygons([Vector(p) for p in P.reshape(-1, 3)], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(P))]); lo, hi = P.min((0, 1)), P.max((0, 1)); q = np.random.default_rng(1); E = []
    for st, zs, m in ((4.5, (1.7, 4.2), 12), (12, (11, 24), 24)):
        for x in np.arange(lo[0] - m, hi[0] + m, st):
            for y in np.arange(lo[1] - m, hi[1] + m, st):
                for z in zs:
                    e = np.array([x + q.uniform(-1, 1), y + q.uniform(-1, 1), 0]); e[2] = float(land.at(e[0], e[1])) + z; v = Vector(e)
                    if all(t.ray_cast(v, Vector(d), 7)[0] is not None for d in ((0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))) or t.find_nearest(v, .25)[0] is not None: continue   # 막힌 틈 속은 뺀다
                    E.append(e)
    E = np.array(E + [np.array(e, float) for e in eyes]); ev = [Vector(e) for e in E]; vis = np.zeros(len(P), bool); ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2; c = P.mean(1); t0 = time.time()
    B = np.array([(.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.48, .48, .04), (.04, .48, .48), (.48, .04, .48)])
    def hit(p, i): v = Vector(p); d = v - ev[i]; n = d.length; h = t.ray_cast(ev[i], d / n, n + .01); return h[0] is None or n - h[3] < .025
    for s0 in range(0, len(P), 4000):
        D = np.linalg.norm(c[s0:s0 + 4000, None] - E[None], axis=2); sd = np.einsum("tek,tk->te", E[None] - c[s0:s0 + 4000, None], np.cross(P[s0:s0 + 4000, 1] - P[s0:s0 + 4000, 0], P[s0:s0 + 4000, 2] - P[s0:s0 + 4000, 0])) > 0; near = np.concatenate([np.argsort(np.where(sd, D, D + 1e4), 1)[:, :20], np.argsort(np.where(sd, D + 1e4, D), 1)[:, :16]], 1)[:, np.argsort(np.r_[np.arange(20), np.arange(16) + .5])]
        for k in range(len(D)):
            i = s0 + k; o = near[k]; ok = any(hit(c[i], j) for j in o)
            if not ok: ok = any(hit(b @ P[i], j) for b in (B if ar[i] > .15 else B[:3]) for j in o[: 16 if ar[i] > .02 else 8])
            vis[i] = ok
    first, inv = weld(P, 1e-3); I = inv.reshape(-1, 3); mt = np.concatenate([g.M for g in L]); skin = np.isin(mt, [MI[n] for n in ("bow", "mid", "stern")]); pv = np.zeros(I.max() + 1, int); np.add.at(pv, I[vis & skin].ravel(), 1); vis |= skin & ((pv[I] > 0).sum(1) >= 2) & (ar < .25)          # 보이는 외피에 붙은 작은 면은 남긴다(틈 막기)
    print("G 보이는 면", int(vis.sum()), "/", len(P), "눈", len(E), round(time.time() - t0), "초"); out = []; k = 0
    for g in L: out.append(vis[k:k + len(g)]); k += len(g)
    return out
def loose(L, land, cell=.22):
    """땅에서부터 이어지지 않은 조각을 찾는다(공중에 뜬 것). 삼각형을 칸에 뿌려 닿은 칸끼리 잇는다."""
    P = np.concatenate([g.P for g in L]); _, inv = weld(P); I = inv.reshape(-1, 3); par = np.arange(I.max() + 1)
    def flood(lab, A):
        for _ in range(600):
            m = lab[A].min(1); new = lab.copy(); np.minimum.at(new, A.ravel(), np.repeat(m, A.shape[1])); new = new[new]
            if (new == lab).all(): break
            lab = new
        return lab
    lab = flood(par, I); isl = lab[I[:, 0]]; S_, K_ = [], []
    ln = np.linalg.norm(P - np.roll(P, -1, 1), axis=2).max(1)
    for lo, hi, n in ((0, .22, 1), (.22, .7, 4), (.7, 2, 11), (2, 99, 34)):
        k = np.nonzero((ln >= lo) & (ln < hi))[0]
        if not len(k): continue
        W_ = np.array([(a, b, n - a - b) for a in range(n + 1) for b in range(n + 1 - a)]) / n; S_.append(np.einsum("wk,tkc->twc", W_, P[k]).reshape(-1, 3)); K_.append(np.repeat(isl[k], len(W_)))
    S_, K_ = np.concatenate(S_), np.concatenate(K_); u, K_ = np.unique(K_, return_inverse=True); n = len(u); E = []
    for off in (0, cell / 2): _, c = np.unique(np.floor((S_ + off) / cell).astype(np.int64) @ np.array([1, 100003, 100003 ** 2]), return_inverse=True); E.append(c + n + (E[0].max() + 1 - n if E else 0))
    g_ = np.array([land.at(x, y) for x, y in S_[:, :2]]) if False else land.at(S_[:, 0], S_[:, 1]); G_ = max(e.max() for e in E) + 1; A = np.concatenate([np.stack([K_, e], 1) for e in E] + [np.stack([K_[S_[:, 2] < g_ + .12], np.full((S_[:, 2] < g_ + .12).sum(), G_)], 1)]); A = np.unique(A, axis=0); lb = flood(np.arange(G_ + 1), A); ok = lb[:n] == lb[G_]; keep = ok[np.searchsorted(u, isl)]; print("G 뜬 조각", int((~ok).sum()), "면", int((~keep).sum())); out = []; k = 0
    for g in L: out.append(keep[k:k + len(g)]); k += len(g)
    return out
def M_4(M):
    from mathutils import Matrix
    return Matrix(np.asarray(M).tolist())
def arms(i):
    """멀리서 쓸 팔 트러스: 굵은 봉 네 개와 빗대."""
    P = obj(f"Pod{i}_Arm").P.reshape(-1, 3); x = np.abs(P[:, 0]); C = []
    for lo, hi in ((.0, .18), (.82, 1.)): m = P[(x >= np.quantile(x, lo)) & (x <= np.quantile(x, hi))]; a, b = np.quantile(m, .12, 0), np.quantile(m, .88, 0); X = np.sign(P[:, 0].mean()) * (x.min() if lo == 0 else x.max()); C.append(np.array([[X, a[1], a[2]], [X, b[1], a[2]], [X, b[1], b[2]], [X, a[1], b[2]]]))
    A, B = C; L = [bar([A[k], (A[k] + B[k]) / 2, B[k]], .20, .20, "edged", W=(.2, .05, 0, 0), box=True, seed=k) for k in range(4)]; M_ = (A + B) / 2
    for k in range(4): j = (k + 1) % 4; L += [bar([A[k], M_[j]], .13, .13, "edge", W=(.2, .05, 0, 0), box=True, seed=k), bar([M_[j], B[k]], .13, .13, "edge", W=(.2, .05, 0, 0), box=True, seed=k), bar([M_[k], M_[j]], .13, .13, "edge", W=(.2, .05, 0, 0), box=True, seed=k)]
    return cat(L)
def near_only(q, o, lim):
    """줄이다 생긴 엉뚱하게 큰 면을 지운다: 원래 모양에서 lim보다 멀어진 것."""
    me = o.data; t = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); bm = bmesh.new(); bm.from_mesh(q.data); kill = []
    for f in bm.faces:
        v = [x.co for x in f.verts]; T_ = [f.calc_center_median()] + [(v[i] + v[(i + 1) % len(v)]) / 2 for i in range(len(v))]
        if any((t.find_nearest(p, lim)[0] is None) for p in T_): kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context="FACES"); bm.to_mesh(q.data); bm.free(); print("G LOD 어긋난 면", q.name, len(kill))
def lod(o, lv, frac, inner, mod):
    """멀리서 쓸 것: 작은 덩어리부터 통째로 빼고(얇은 관, 볼트, 살), 남은 것이 많을 때만 면을 줄인다. 속 부품은 절반 아래로 뭉개지 않는다."""
    me = o.data.copy(); n = len(me.polygons); T_ = np.empty(n * 3, np.int32); me.loops.foreach_get("vertex_index", T_); T_ = T_.reshape(-1, 3); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); lab = np.arange(len(V))
    for _ in range(600):
        m = lab[T_].min(1); new = lab.copy(); np.minimum.at(new, T_.ravel(), np.repeat(m, 3)); new = new[new]
        if (new == lab).all(): break
        lab = new
    u, k = np.unique(lab[T_[:, 0]], return_inverse=True); ar = np.linalg.norm(np.cross(V[T_[:, 1]] - V[T_[:, 0]], V[T_[:, 2]] - V[T_[:, 0]]), axis=1) / 2; A = np.bincount(k, ar); C = np.bincount(k); od = np.argsort(A); cum = np.cumsum(C[od]); lim = n - n * frac if inner else n * (1 - frac) * (.35 if lv == 1 else .22); dr = np.zeros(len(u), bool); dr[od[cum <= lim]] = True; dr &= A < (99 if inner else .5)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); kill = np.nonzero(dr[k])[0]; bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in kill], context="FACES"); bm.to_mesh(me); bm.free(); q = o.copy(); q.data = me; q.name = me.name = f"{o.name}_LOD{lv}"; bpy.context.scene.collection.objects.link(q); q.hide_render = True; n2 = len(me.polygons)
    if not n2: bpy.data.objects.remove(q); return None
    if not inner:                                                                         # 판 사이 틈을 붙여 놓고 줄여야 껍질이 갈라지지 않는다
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.02 if lv == 1 else .05); bm.to_mesh(me); bm.free(); n2 = len(me.polygons)
    r = n * frac / n2
    if r < .95: q.hide_set(False); mod(q, ratio=max(r, .5) if inner else r, use_collapse_triangulate=True)
    if not inner: near_only(q, o, .12 if lv == 1 else .28)
    return q
def shard(q, w, mats=("bow", "mid", "stern", "mid", "primer")):
    """뜯겨 나온 철판 한 조각: 두께 2~4cm, 곧은 꺾임 두 줄, 들쭉날쭉 찢긴 가장자리와 말린 끝."""
    w = min(w, .52); n = 8 if w < .2 else 12 if w < .34 else 17; h = (np.arange(n) + q.uniform(-.28, .28, n)) * 2 * np.pi / n; rr = w * (np.abs(np.cos(h)) ** 5 + np.abs(np.sin(h)) ** 5) ** -.2 * q.uniform(.90, 1.05, n); k = int(q.integers(n)); rr[k] *= .74; rr[(k + 1) % n] *= .80; a = q.uniform(0, 3.14); ex = q.uniform(1.25, 2.3); e = np.stack([np.cos(h) * rr * ex, np.sin(h) * rr], 1); t = q.uniform(.03, .05)
    D = [(np.array([math.cos(x), math.sin(x)]), q.uniform(-.25, .35) * w, math.tan(rad(q.uniform(14, 46))) * (1 if q.uniform() < .65 else -1)) for x in (a, a + q.uniform(.5, 1.6))]; zf = lambda p: sum(k_ * np.maximum(0, p @ d - o) for d, o, k_ in D); mid = e * q.uniform(.55, .72, (n, 1)); curl = w * .22 * np.clip(q.normal(size=n), -1, 1.6)
    T3 = np.c_[e * (1 - .10 * np.abs(curl / w / .2))[:, None], zf(e) + curl]; M3 = np.c_[mid, zf(mid)]; c3 = np.array([[0, 0, float(zf(np.zeros(2)))]]); top = []
    for i in range(n): j = (i + 1) % n; top += [[c3[0], M3[i], M3[j]], [M3[i], T3[i], T3[j]], [M3[i], T3[j], M3[j]]]
    top = np.array(top); m = str(q.choice(mats)); g = soup(top, mat=m, w=(q.uniform(0, .45), .1, 1 if m != "primer" else 0, .5)); lo = top - [0, 0, t]; b = soup(lo[:, ::-1], mat="primer", w=(q.uniform(.1, .5), .1, 0, 0)); L3 = T3 - [0, 0, t]
    if m != "primer": g.X[..., 6:8] = g.P[..., :2] * .07 + q.uniform(.2, .8, 2)
    sd = np.concatenate([np.stack([T3, L3, np.roll(L3, -1, 0)], 1), np.stack([T3, np.roll(L3, -1, 0), np.roll(T3, -1, 0)], 1)]); st = []                                                                               # 뒷면 보강재와 남은 단열재
    if w > .2:
        for k in (-.42, .42): st.append(bar(np.array([[x * w * ex, k * w, float(zf(np.array([x * w * ex, k * w]))) - t - .035] for x in (-.62, -.1, .62)]), .06, .07, str(q.choice(["edge", "edged"])), W=(.3, .05, 0, 0), dent=.05, seed=int(k * 9) + 5, box=True))
        if w > .3: st.append(pad(*(np.array([x * w * ex, y * w, float(zf(np.array([x * w * ex, y * w]))) - t - .01]) for x, y in ((-.5, -.3), (.35, -.3), (.35, .3), (-.5, .3))), np.array([0, 0, -1.]), q, False))
    return cat([g, b, *st, soup(sd, None, banduv(sd[..., 0] + sd[..., 1], np.abs(sd[..., 2]) % .04, str(q.choice(["steel", "edge", "edged"]))), "kit_detail", (.25, .05, 0, 0))])
def steel(raw, b, k, q, big=False):
    """떨어져 나간 외판: 겉은 배의 외판 그대로, 안은 곧게 편 속판과 H형 보강 뼈대. 전체가 곧은 줄을 따라 꺾였다."""
    F = folds(b, k); near = raw.take(np.linalg.norm(raw.P.mean(1) - b.p, axis=1) < sum(b.r) + 3); t = tree(near); a_, b_ = b.r; nu, nv = max(4, int(2 * a_ / .5) + 1), max(4, int(2 * b_ / .5) + 1); U, V = np.meshgrid(np.linspace(-a_ * 1.35, a_ * 1.35, nu + 3), np.linspace(-b_ * 1.35, b_ * 1.35, nv + 3), indexing="ij"); Z = np.full(U.shape, np.nan)
    for i in np.ndindex(U.shape): h = t.ray_cast(Vector(b.p + b.a * U[i] + b.b * V[i] + b.n * 2.2), Vector(-b.n), 4)[0]; Z[i] = np.nan if h is None else (np.array(h) - b.p) @ b.n
    ok = np.isfinite(Z); B_ = lambda u, v: np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1); co = np.linalg.lstsq(B_(U, V)[ok], Z[ok], rcond=None)[0]; co[0] += np.quantile(Z[ok] - B_(U, V)[ok] @ co, .06) - .05; zi = lambda u, v: B_(np.asarray(u, float), np.asarray(v, float)) @ co; pt = lambda u, v, d=0: b.p + np.multiply.outer(np.asarray(u, float), b.a) + np.multiply.outer(np.asarray(v, float), b.b) + np.multiply.outer(zi(u, v) - d, b.n)
    qd = lambda P: (P - b.p) @ b.n - zi((P - b.p) @ b.a, (P - b.p) @ b.b); g = near.take((qd(near.P.reshape(-1, 3)).reshape(-1, 3).max(1) > -.02)); g = bits(clip(refine(refine(g, b.f, .8, .8), b.f, .06, .36, 3), b.f), 2); g = refine(g, F.near, .05, .4, 3); g = cat([g, rim(g, .035, .25)])
    sh = loft(pt(U, V), False, "primer", (.12, .06, 0, 0), False); fi = lambda P: b.f(P) + .10 + (n3(P * 1.9, b.seed) - .5) * .5; sh = clip(refine(refine(sh, fi, .1, .36, 3), F.near, .05, .4, 2), fi); L = [sh, rim(sh, .05, .25)]; ru = np.arange(-a_ + .45, a_ - .2, 1.15 if big else .95); rv = np.arange(-b_ + .4, b_ - .2, .8)
    for u0, u1 in zip(ru[:-1], ru[1:]):                                                   # 뼈대 사이 단열재
        for v0, v1 in zip(rv[:-1], rv[1:]):
            C4 = [pt(np.array([x]), np.array([y]), .06)[0] for x, y in ((u0 + .07, v0 + .05), (u1 - .07, v0 + .05), (u1 - .07, v1 - .05), (u0 + .07, v1 - .05))]
            if b.f(np.array(C4)).max() < -.15 and q.uniform() < .68: L.append(pad(*C4, -b.n, q, q.uniform() < .25))
    cut = lambda sd: (lambda P: b.f(P) + .55 - 1.15 * hsh(np.floor(((P - b.p) @ b.b) / 1.3) * 0 + sd, b.seed))                                                    # 보강재마다 끊긴 길이가 다르다
    for i, u in enumerate(np.arange(-a_ + .45, a_ - .2, 1.15 if big else .95)):
        v = np.linspace(-b_ - .3, b_ + .3, 9 if big else 6); uu = np.full(len(v), u); g_ = rib(pt(uu, v, .02), pt(uu, v, .30), b.a, b.seed + i) if big else bar(pt(uu, v, .13), .12, .22, str(q.choice(["edge", "edged"])), b.n, dent=.04, seed=i, holes=False); f_ = cut(i + .5); L.append(clip(refine(g_, f_, .02, .5, 1), f_))
    for i, v in enumerate(np.arange(-b_ + .4, b_ - .2, .8)): u = np.linspace(-a_ - .2, a_ + .2, 7); f_ = cut(i + 20.5); L.append(clip(bar(pt(u, np.full(7, v), .06), .06, .09, "edge", b.n, dent=.05, seed=i, box=True), f_))
    return fresh(sooty(warp(cat([g, *L]), F), [b], .08), .30 if big else .30)
def folds(b, k, seed=0):
    """두꺼운 판의 뻣뻣한 꺾임: 곧은 접힘 두세 줄. 종이처럼 구겨지지 않는다."""
    q = np.random.default_rng(int(b.seed) + 700 + seed); L = []
    for i in range(3): a = q.uniform(0, 6.28); L.append((b.a * math.cos(a) + b.b * math.sin(a), q.uniform(-.1, .55) * min(b.r), math.tan(rad(k * q.uniform(9, 24))) * (1 if q.uniform() < .6 else -1)))
    fn = lambda P: P + b.n[None] * sum(t * (lambda x: (np.sqrt(x * x + .003) + x) / 2)((P - b.p) @ e - o) for e, o, t in L)[:, None]
    fn.near = lambda P: np.min([np.abs((P - b.p) @ e - o) for e, o, t in L], 0); return fn
class Wreck:
    def __init__(s, name, land): s.proxy = {}; s.name, s.land, s.L, s.cols, s.colm, s.marks, s.people, s.small, s.eyes, s.inst, s.sc, s.holes, s.cr = name, land, [], [], [], [], [], [], [], [], [], [], (0, 0)
    def add(s, part, g, M, amp=.8, w=1.3, foot=None):
        """조각을 세계 자리에 놓는다."""
        g = mov(g, M, True)
        if foot is not False: s.land.foot((g if foot is None else mov(foot, M)).P.reshape(-1, 3), amp, w)
        s.L.append((part, g)); return g
    def scatter(s, part, g, at, rot, sink=.25, amp=.35):
        """떨어진 조각: 돌려서 가장 낮은 곳이 땅에 sink만큼 박히게 놓는다."""
        c = g.P.reshape(-1, 3).mean(0); R = E3(*rot); p = (g.P.reshape(-1, 3) - c) @ R[:3, :3].T; v = np.array(at, float) - s.cr; v = v / (np.linalg.norm(v) + 1e-6) + [0, .9]; v /= np.linalg.norm(v)      # 배가 가던 쪽으로 바깥으로 튄다
        big = part not in ("Plates", "Cargo", "Crates"); ew, ev = np.linalg.eigh(np.cov(p[:, :2].T))
        if big and part != "Leg" and ew[1] > 1.7 * ew[0]: e = ev[:, 1] * np.sign(ev[:, 1] @ v); R = E3(0, 0, math.degrees(math.atan2(v[1], v[0]) - math.atan2(e[1], e[0])) + (hash(part) % 1 if False else (len(s.sc) * 47 % 31 - 15))) @ R; p = (g.P.reshape(-1, 3) - c) @ R[:3, :3].T      # 긴 쪽이 튄 방향을 따른다
        lo, hi = p[:, :2].min(0), p[:, :2].max(0); sz = float(np.min(hi - lo)) / 2; ln = float(np.abs(p[:, :2] @ v).max()); sink = sink * (1.5 if big else 1.7); a = np.array(at, float)
        if big and getattr(s, "each", False):                                                  # 파편: 앞이 얕고 갈수록 깊어지는 긁힌 자국 두세 갈래와 앞쪽 흙더미
            k_ = len(s.sc); an = rad((k_ * 53 % 37) - 18); v = np.array([v[0] * math.cos(an) - v[1] * math.sin(an), v[0] * math.sin(an) + v[1] * math.cos(an)]); sd = 1 if k_ % 2 else -1; n_ = np.array([-v[1], v[0]]) * sd; dr = 5 + 11 * float(hsh(k_ * 1.0, 3)); hi_ = .35 + .75 * float(hsh(k_ * 1.0, 5)); wd = max(.6, sz * .7)
            s.land.gouges.append((a, v, n_, ln * .55 + dr, wd, .34 + .12 * sz)); s.land.bank([a + v * ln * .8 - n_ * sz * .2, a + v * ln * .55 + n_ * sz * .9, a - v * ln * .3 + n_ * (sz + .4), a - v * (ln + dr * .35) + n_ * wd * 1.5], hi_ * (.6 + .35 * sz), .8 + .24 * sz); s.land.clods.append((*(a + v * ln * .7 + n_ * sz * .6), 3 + sz, int(10 + 24 * hi_), math.degrees(math.atan2(v[1] + n_[1] * .6, v[0] + n_[0] * .6)), .6))
        elif big: s.land.rut(a - v * (ln + 5 + 2.5 * sz), a - v * ln * .3, max(.7, sz * .75), .22 + .12 * sz); n_ = np.array([-v[1], v[0]]); s.land.bank([a + v * ln * .75 - n_ * sz * .9 - v * .5, a + v * (ln * .95), a + v * ln * .75 + n_ * sz * .9 - v * .5], .2 + .2 * sz, .8 + .25 * sz); s.land.clods.append((*(a + v * ln), 3 + sz, 9, math.degrees(math.atan2(v[1], v[0])), .6))
        elif part == "Cargo": s.land.rut(a - v * 3.2, a, .55, .16)
        M = T(at[0], at[1], -np.quantile(p[:, 2], .004) - sink) @ R @ T(*-c); g = s.add(part, g, M, amp, .9); s.colm.append((part, g)); s.sc.append((g, a)); s.land.burn.append((at[0], at[1], 2.6, .30)); return M
    def chunk(s, raw, blob, at, rot, bend=.12, sink=.12, extra=None):
        g = steel(raw, blob, bend, np.random.default_rng(int(blob.seed))); al = np.array(Vector(blob.n).rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4()); s.scatter("Plates", mov(g if extra is None else cat([g, extra]), al, True), at, rot, sink, .25)
    def finish(s, final):
        s.land.grid(); by = {}; q = np.random.default_rng(77); rise = lambda a: float(s.land.at(*a)) * 0 + float(rgi(s.land, s.land.h0, a))
        for g, a in s.sc: g.X[..., 2] += rise(a)                                          # 흩어진 조각을 파이고 쌓인 땅 높이에 맞춘다
        s.inst = [(z, k, T(0, 0, rise(M[:2, 3])) @ M if z == "Cargo" else M) for z, k, M in s.inst]; clods(s.land)
        for x, y, r, n in s.small:                                                        # 잔조각: 손바닥에서 의자만 한 휜 판, 부러진 자리 둘레에 몰린다
            for i in range(int(n * .66)):
                k = r * abs(q.normal()) * .75 + .6; a = q.uniform(0, 6.28); cx, cy = x + math.cos(a) * k, y + math.sin(a) * k; u = q.uniform(); w = float(np.exp(q.normal(-1.35, .6)))
                if any(abs(l[0]) < 3.4 and b_[2] < l[1] < b_[3] for l, b_ in ((np.linalg.inv(M_) @ np.array([cx, cy, float(s.land.at(cx, cy)), 1]), b_) for M_, b_, _ in s.land.flat)): continue
                z = float(s.land.at(cx, cy))
                if u < .09: L_ = q.uniform(.5, 1.7); g = bar(np.stack([np.linspace(-L_, L_, 4) / 2, q.normal(size=4) * .05, q.normal(size=4) * .05 + .03], 1), .11, .15, str(q.choice(["edged", "steel"])), dent=.3, seed=i, holes=False)
                elif u < .28: c = [np.array([a_ * w * 1.5, b_ * w * 1.2, 0]) for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; g = pad(*c, np.array([0, 0, 1.]), q)
                else: g = shard(q, w)
                R_ = E3(*(q.normal(size=2) * (30 if u >= .28 else 9) + (np.sign(q.normal(size=2)) * 13 if u >= .28 else 0)), q.uniform(0, 360)); zz = (g.P.reshape(-1, 3) @ R_[:3, :3].T)[:, 2]
                s.L.append(("Plates", mov(g, T(cx, cy, z - (zz.min() + q.uniform(.35, .6) * np.ptp(zz) if u >= .28 else 0)) @ R_)))
        for n, g in s.L: by.setdefault(n, []).append(g)
        by = {n: cat(v) for n, v in by.items()}; by = {n: g.take((g.P[..., 2] - s.land.at(g.P[..., 0], g.P[..., 1])).max(1) > -.35) for n, g in by.items()}; nb = len(by); pl = [mov(load(k), M) for _, k, M in s.inst]
        for fn in (lambda L: loose(L, s.land), lambda L: seen(L, s.land, s.eyes)):                 # 뜬 조각과 안 보이는 면을 뺀다. 되풀이 쓰는 부품은 통째로 남기거나 뺀다
            vs = fn(list(by.values()) + pl); by = {n: g.take(v) for (n, g), v in zip(by.items(), vs)}; ok = [v.mean() > .02 for v in vs[nb:]]; s.inst = [x for x, o in zip(s.inst, ok) if o]; pl = [x for x, o in zip(pl, ok) if o]
        for n, g in by.items():
            if n.startswith(("Pod", "Leg", "Landing", "Engine", "Tower", "Stern", "Bow", "Cargo", "Hull")) and len(g): dz = g.P[..., 2] - s.land.at(g.P[..., 0], g.P[..., 1]); print("G 땅과의 거리", s.name, n, "가장 낮은 곳", round(float(dz.min()), 2), "m, 묻힌 면", int((dz.max(1) < 0).sum()), "걸친 면", int(((dz.min(1) < 0) & (dz.max(1) > 0)).sum()))
        drifts(s.land, [g for n, g in by.items() if "_" not in n and n not in ("Plates",)], s.marks); inner = lambda n: "_" in n.replace(s.name + "_", ""); objs = [build(f"{s.name}_{n}", g, s.land) for n, g in by.items() if len(g)]; gm = bpy.data.objects.new("GroundPreview", s.land.mesh()); bpy.context.scene.collection.objects.link(gm); np.savez(f"{OUT}/{s.name}_ground.npz", x=s.land.X, y=s.land.Y, h=s.land.h, rough=s.land.rough)
        def mod(o, **kw):
            bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); d = o.modifiers.new("d", "DECIMATE"); [setattr(d, a, b) for a, b in kw.items()]; bpy.ops.object.modifier_apply(modifier="d")
            if kw.get("decimate_type"): o.modifiers.new("t", "TRIANGULATE"); bpy.ops.object.modifier_apply(modifier="t")
        nt = lambda o: len(o.data.polygons)
        for o in objs:
            if inner(o.name): n_ = nt(o); mod(o, decimate_type="DISSOLVE", angle_limit=rad(1.2), delimit={"MATERIAL", "UV"}); print("G 평평한 면 합침", o.name, n_, "→", nt(o))      # 찢느라 잘게 나뉜 것만 도로 합친다. 모양은 그대로다
        prt, places = {}, []
        for i, (z, k, M) in enumerate(s.inst):
            if k not in prt: g = load(k); g.X[..., 8:12] = (.14, .14, 0, 0); o = build("PRT_" + k, g); prt[k] = [o]; o.hide_render = True
            o = bpy.data.objects.new(f"{s.name}_{z}_{k}_{i}", prt[k][0].data); bpy.context.scene.collection.objects.link(o); o.matrix_world = M_4(M); places.append((o, k))
        rows = []; row = lambda o, kind, lv, n=1: rows.append((o.name, kind, lv, nt(o), len(o.data.materials), n))
        kind = lambda n: "뼈대" if n.endswith("_Frame") else "방" if inner(n) else "껍질"
        for o in objs: row(o, kind(o.name), 0)
        for k, v in prt.items(): row(v[0], "되풀이 부품", 0, sum(x[1] == k for x in places))
        if final:
            for lv, f in ((1, .5), (2, .175 if s.name == "WreckA" else .25)):
                for o in objs:
                    q = lod(o, lv, .34 if lv == 2 and o.name.endswith("_Module") else .85 if o.name.endswith("_Crates") else f, inner(o.name), mod)
                    part = o.name.replace(s.name + "_", "")
                    if q and lv == 2 and part in s.proxy:                                  # 가는 트러스는 줄이면 사라진다: 굵은 봉으로 대신한다
                        r = build("tmp_proxy", s.proxy[part], s.land); bpy.ops.object.select_all(action="DESELECT"); q.hide_set(False); r.select_set(True); q.select_set(True); bpy.context.view_layer.objects.active = q; bpy.ops.object.join(); q.hide_render = True
                    if q: row(q, kind(o.name), lv)
                for k, v in prt.items():
                    q = None if lv == 2 and k in THIN else lod(v[0], lv, f, True, mod)
                    if q: v.append(q); row(q, "되풀이 부품", lv, sum(x[1] == k for x in places))
                for o, k in places:
                    if len(prt[k]) > lv: q = bpy.data.objects.new(f"{o.name}_LOD{lv}", prt[k][lv].data); bpy.context.scene.collection.objects.link(q); q.matrix_world = o.matrix_world; q.hide_render = True
        with open(f"{OUT}/{s.name}_parts.csv", "w", encoding="utf-8-sig") as fh: fh.write("이름,종류,LOD,삼각형,재질 수,놓인 개수\n" + "".join(",".join(map(str, r)) + "\n" for r in rows))
        for lv in (0, 1, 2): r = [x for x in rows if x[2] == lv]; print("G 최종", s.name, "LOD", lv, "그리는 삼각형", sum(x[3] * x[5] for x in r), "껍질", sum(x[3] for x in r if x[1] == "껍질"), "메시에 담긴 것", sum(x[3] for x in r))
        if s.cols: c = colmesh(f"COL_{s.name}_Rooms", s.cols); print("G 충돌 상자", len(s.cols), len(c.data.polygons) * 2)
        shells = [g for n, g in s.colm if n == "#shell"]
        if shells: c = rawmesh(f"COL_{s.name}_Shell", cat(shells)); print("G 충돌 껍데기", len(c.data.polygons))
        for i, (n, g) in enumerate((n, g) for n, g in s.colm if n != "#shell"): hullbox(f"COL_{s.name}_{n}_{i}", g)
        for n, p in s.marks: mark(f"P_{s.name}_{n}", (p[0], p[1], float(s.land.at(p[0], p[1])) if len(p) < 3 else p[2]))
        return objs
PC = (0, 0, 1)
def hull_piece(w, part, raw, opens, M, ys, extra=None, bare=(), seed=1, room=None, box=None, lost=.08, numbers=(), t=.09, add=(), only_frames=False, skip=(), more=()):
    """선체 토막 하나: 찢은 외피 + 골조 + 삐져나온 것 + 방 + 번호."""
    for o in opens:
        if isinstance(o, Wound): X_ = extra(o.at[None])[0] if extra else o.at; w.holes.append([[*(M @ np.append(X_ + v, 1))[:3]] for v in (o.d * .2, -o.d * 6.0 + o.a * 2.2)])
    g, r = broken(lined(raw, step=1.3), opens, extra, t); k_ = g.M == MI["primer"]; ln_ = g.take(k_); q_ = ln_.X[..., 13:16].reshape(-1, 3); fd = np.min([sst(.3, 1.3, o.depth(q_)) for o in opens], 0); ln_.X[..., :3] -= (out_dir(ln_.P.reshape(-1, 3)) * (.11 * fd)[:, None]).reshape(-1, 3, 3); gs = unflip(g.take(~k_), opens); ok_ = []
    for sh in (0, .12, .14):                                                             # 외피 밖으로 나온 속판은 버리지 않고 안으로 더 민다
        if not len(ln_): break
        ln_.X[..., :3] -= (out_dir(ln_.P.reshape(-1, 3)) * sh).reshape(-1, 3, 3); m_ = poke(gs, ln_, opens, True); m_ |= (sh == .14) & (np.min([o.depth(ln_.X[..., 13:16].mean(1)) for o in opens], 0) < 3); ok_.append(ln_.take(m_)); ln_ = ln_.take(~m_)
    ln_ = cat(ok_); fn_ = np.cross(ln_.P[:, 1] - ln_.P[:, 0], ln_.P[:, 2] - ln_.P[:, 0]); iw = (fn_ * out_dir(ln_.P.mean(1))).sum(1) < 0; ln_.X[iw] = ln_.X[iw][:, ::-1].copy(); od = out_dir(ln_.P.reshape(-1, 3)).reshape(-1, 3, 3); ln_.X[..., 3:6] *= np.where((ln_.N * od).sum(2) < 0, -1, 1)[..., None]; yb = ln_.X[..., 14].mean(1); ln_.M[:] = np.where(yb > 12.9, MI["bow"], np.where(yb < -12.8, MI["stern"], MI["mid"])); ln_.X[..., 10] = 1; ln_ = dress(ln_, raw); g = cat([gs, ln_, seal(gs, opens)]); L = [g, r]; F = [frames(raw, ys, opens, extra, seed, bare)]
    for o in opens:
        if isinstance(o, Cut): F.append(stringers(raw, o.y0 - o.s * 4.4, o.y0 + o.s * .8, opens, extra, o.seed + 50))
        if isinstance(o, Breach): F.append(stringers(raw, o.y - o.a - 2, o.y + o.a + 2, opens, extra, o.seed + 50))
        if isinstance(o, Cut) and room: F.append(runs(raw, o, o.seed, opens, extra, room, getattr(o, "n", 20)))
    if box:
        a, C, I_ = rooms(box, opens, extra, seed, lost, skip, None, more); w.cols += [c @ M[:3, :3].T + M[:3, 3] for c in C]; w.inst += [(f"{part}_{z}", k, M @ m) for z, k, m in I_]
        for z, v in a.items(): w.add(f"{part}_{z}", v, M, foot=False)
    F = [poke(gs, bits(f, .5), opens) for f in F]; w.add(part + "_Frame", cat(F), M, foot=False)
    for tx, at, d, up, h in numbers: p = paint(tx, g, at, d, up, h); p.X[..., 13:16] = p.P; p.X[..., 10] = np.clip(np.max([o.soot(p.P.reshape(-1, 3)) for o in opens], 0), 0, 1).reshape(-1, 3); L.append(p)
    L += [poke(gs, a_, opens) if getattr(a_, "fit", False) else a_ for a_ in add]
    out = cat(L); w.add(part, out, M, foot=cat([out, *F] + (list(a.values()) if box else []))); ys_ = raw.P[..., 1]; w.colm.append(("#shell", hullcol(raw, max(ys_.min() + .3, min(ys) - 2), ys_.max() - .4, opens, M, extra))); return g
def dent(c, r, v):
    c, v = np.array(c, float), np.array(v, float); return lambda P: np.exp(-(np.linalg.norm(P - c, axis=1) / r) ** 2)[:, None] * v * (1 + .7 * (fbm(P * .8, 3) - .5))[:, None]
def dents(*D): return lambda P: P + sum(d(P) for d in D) + (np.stack([n3(P * .45, i) - .5 for i in (4, 5, 6)], 1) * .22)
POD = lambda i: cat([obj(f"Pod{i}_Arm"), obj(f"Pod{i}_Body")])
def pod(i, seed, k=1.0, at_arm=True):
    """팔이 부러진 수직 추진기."""
    s = -1 if i < 2 else 1; g = thin(POD(i), k * .68); lo, hi = g.P.reshape(-1, 3).min(0), g.P.reshape(-1, 3).max(0); x = s * (min(abs(lo[0]), abs(hi[0])) + 1.7); p = (x, (lo[1] + hi[1]) / 2, 9.9); o = Tear(p, (-s, 0, 0), seed, .5); a, b = broken(g, [o], dents(dent((s * 13.5, p[1], 7), 2.2, (-s * .7, .3, .2)), dent((s * 12, p[1] + 1.5, 11.5), 1.6, (0, -.7, 0))), .1, .3, 2.0); return cat([a, b, guts(p, (-s, 0, 0), .7, seed, 12, 1.5)])
def legg(i, k=1.0, cut=None, seed=3):
    g = thin(objs(f"Leg{i}_"), k * .52); lo, hi = g.P.reshape(-1, 3).min(0), g.P.reshape(-1, 3).max(0); c = (lo + hi) / 2; z = 5.6 if cut is None else cut; o = Tear((c[0], c[1], z), (0, .2, 1), seed, .5, .3); a, b = broken(g, [o], None, .08, .3, 1.5); return cat([a, b, guts((c[0], c[1], z), PC, .5, seed, 9, 1.0)])
def plumb(at, seed):
    """추진기 속: 동력로와 탱크, 굵은 관."""
    q = np.random.default_rng(seed); L = []
    for i, p in enumerate(at):
        g = load("reactor" if i % 2 == 0 else "tank"); c = (g.P.reshape(-1, 3).min(0) + g.P.reshape(-1, 3).max(0)) / 2; k = 1.9 / max(np.ptp(g.P.reshape(-1, 3), 0)[:2]); L.append(mov(g, T(*p) @ E3(-90, 0, q.uniform(0, 90)) @ np.diag([k, k, k, 1]) @ T(*-c)))
        for _ in range(5): a = q.uniform(0, 6.28); r = q.uniform(.9, 1.3); u = np.linspace(0, 1, 6); L.append(beam(np.stack([p[0] + np.cos(a + u * .8) * r, p[1] - 1.8 + u * q.uniform(3, 4.6), p[2] + np.sin(a + u * .8) * r], 1), q.uniform(.05, .13), 0, str(q.choice(["insul", "burnt", "cable"])), n=7))
    return cat(L)
def panels(w, seed, n, spots, src=("Hull_mid", "Hull_bow", "Hull_stern")):
    """떨어져 나간 외피 판: 빠진 자리에서 나온 크기와 휨."""
    q = np.random.default_rng(seed); raws = [obj(s) for s in src]
    for i in range(n):
        g = raws[i % len(raws)]; c = g.P.mean(1); nn = g.N.mean(1); ok = np.nonzero((np.abs(nn[:, 1]) < .3) & (np.abs(c[:, 1] - np.median(c[:, 1])) < 6) & (np.linalg.norm(c[:, [0, 2]] - [0, AX], axis=1) > 5))[0]; j = q.choice(ok); a, b = q.uniform(.9, 2.6), q.uniform(.8, 1.9); near = g.take(np.linalg.norm(c - c[j], axis=1) < a + b + 3); nrm = out_dir(c[j][None])[0]; x, y = spots[i]
        w.chunk(near, Blob(c[j], nrm, a, b, seed + i, .15), (x, y), (q.uniform(-14, 14) + (180 if q.uniform() < .4 else 0), q.uniform(-14, 14), q.uniform(0, 360)), q.uniform(.7, 1.5), q.uniform(.18, .42))
def cargo(w, seed, spots, kinds=("crate", "pallet", "tank", "crate", "container", "cylinders", "crate")):
    q = np.random.default_rng(seed)
    for i, (x, y) in enumerate(spots):
        k = kinds[i % len(kinds)]; g = load(k); g.X[..., 8] = q.uniform(.0, .5)
        if k == "pallet": w.land.clods.append((x, y, 1.5, 5, 0, 3.14, .42)); continue        # 상자 더미 대신 튀어나온 돌
        if k == "container":                                                                # 찌그러져 기운 채 셋에 하나쯤 묻힌 컨테이너
            g = refine(g, lambda P: 0 * P[:, 0], .1, 1.5, 3); zt = g.P[..., 2].max(); g = refine(g, lambda P: P[:, 2] - zt, .15, .42, 4); lo, hi = g.P.min((0, 1)), g.P.max((0, 1)); c_ = (lo + hi) / 2; e_ = (hi - lo) / 2; ax = int(np.argmax(e_[:2])); sg = 1 if q.uniform() < .5 else -1; cn = c_ + e_ * [sg, 1, 1]
            def bash(P): d1 = np.exp(-(np.linalg.norm((P - cn) / [1.3, 1.3, 1.1], axis=1) / 1.0) ** 2)[:, None]; m_ = np.exp(-(((P - c_)[:, ax] + .8) / 1.1) ** 2) * np.clip((P - c_)[:, 2] / e_[2], 0, 1); return P - d1 * [sg * .55, .55, .75] - np.outer(m_, [0, 0, .42]) + (np.stack([n3(P * .9, i_) - .5 for i_ in (81, 82, 83)], 1)) * .16
            H = float(2 * e_[2]); M_ = w.scatter("Crates", warp(g, bash), (x, y), (q.uniform(7, 11) * sg, q.uniform(5, 8), q.uniform(0, 360)), (.33 * H + .35) / 1.7, .6); g_ = w.L[-1][1]; B0 = g_.X[..., 13:16].reshape(-1, 3); l0, l1 = B0.min(0), B0.max(0); ed = np.minimum(B0 - l0, l1 - B0)[:, :2].min(1); g_.X[..., 9] = np.maximum(g_.X[..., 9], sst(.5, .85, g_.N[..., 2]) * (.30 + .60 * sst(.05, .40, ed) * sst(.40, .62, n3(B0 * 1.1, seed) + .25 * (n3(B0 * 4, 3) - .5))).reshape(-1, 3)); w.land.bank([(x - 2.2, y + 1.6), (x + .6, y + 2.0), (x + 2.4, y + 1.0)], .55, 1.1); continue
        M_ = w.scatter("Cargo", g, (x, y), (q.choice([0, 0, 90, 180]) + q.uniform(-14, 14), q.uniform(-14, 14), q.uniform(0, 360)), .12, .2); w.L.pop(); w.inst.append(("Cargo", k, M_))

def ship_A():
    """세 토막 난 배: 가운데 토막의 격납고를 걸어서 지나간다."""
    global STAIR
    FIRE[:] = [((-4.6, -20.5, 14.2), 2.2), ((3.5, -25, 12), 1.6)]; fl = T(-2.9, 3.4, 5.78) @ E3(0, 0, 171) @ E3(0, 14, 0) @ E3(-42, 0, 0) @ T(3.2, -4.4, -5.5) @ np.array(lay()["stair.229"]["m"]); STAIR = (fl, lambda P: P + np.stack([.045 * np.maximum(0, 2.2 - P[:, 1]) ** 2 * -.5, 0 * P[:, 0], .035 * np.maximum(0, 1.5 - P[:, 1]) ** 2], 1))
    w = Wreck("WreckA", Land(150, .6, 3)); bow, mid, st = (thin(obj(n), k) for n, k in (("Hull_bow", .52), ("Hull_mid", .66), ("Hull_stern", .48))); tower = thin(obj("Tower"), .6)
    Mm = stand((0, 0, 5.6), (0, 0, .42), 0, .6, 3); Mb = stand((0, 13, 5.6), (-3.4, 17.5, -.25), 17, -4.5, -5); Ms = stand((0, -12.8, 6.8), (2.6, -16.5, .40), -9, 2, 8)
    c1 = Cut(7.4, 1, 11, 1.0, 2.0); c2 = Cut(-7.6, -1, 23, 1.0, 1.6); wm = Wound((-6.6, 2.2, 13.06), (.65, 0, -.76), 8, 3)
    hull_piece(w, "Mid", mid, [c1, c2, wm], Mm, [-7.4, -6.3, -5.2, -4.1, 3.8, 4.9, 6.0, 7.1], dents(dent((-9, 4, 8), 3, (1.1, 0, .2)), dent((7, -3, 15), 3.2, (0, 0, -1.0))), (), 5, (5.6, 5.5, 13.4), (-5.8, 5.8, -10.8, 10.8, 5.2, 13.7), .10, (("T14", (-12, 1.9, 8.2), (1, 0, 0), PC, 1.7),))
    cb = Cut(13.2, -1, 37, 1.0, 1.8); wb = Wound((-1.0, 26.8, 11.7), (.0, -.32, -.95), -15, 14); stump = Tear((0, 18.2, 16.4), (0, .15, 1), 7, .7)
    tower = backed(tower); tg, tr = broken(tower, [stump], None, .08, .65, 2.5)
    hull_piece(w, "Bow", bow, [cb, wb], Mb, [12.9, 13.7, 14.5, 15.4, 16.5], dents(dent((0, 32, 8), 5, (0, -2.0, .8)), dent((-7, 28, 9), 2.6, (1.2, 0, 0)), dent((6, 24, 14), 3, (0, 0, -.8))), (), 9, (3.8, 5.5, 12.4), (-3.8, 3.8, 10.4, 17.3, 5.2, 13.2), .08, (), .13, (tg, tr, guts((0, 18.2, 16.6), PC, 2.4, 4, 26, 1.7), thin(thin(objs("Turret0_"), .85), .65)))
    cs = Cut(-12.9, 1, 53, 1.0, 1.8); hull_piece(w, "Stern", st, [cs], Ms, [-12.6, -13.4, -14.2, -15.2, -16.3], dents(dent((-8, -24, 13), 3.5, (1.0, 0, -.8)), dent((5, -28, 7), 3, (-.8, .8, .5))), (), 13, (4.4, 6.7, 12.0), (-4.5, 4.5, -19.75, -10.4, 6.5, 12.6), .08)
    up = Tear((0, 18.2, 16.4), (0, -.15, -1), 7, .7); a, b = broken(tower, [up], dents(dent((-3, 18, 22), 2, (1, 0, 0))), .08, .65, 2.5); w.scatter("Tower", cat([a, b, inside(tower.take(tower.M != MI["primer"]), 2, (0, 18), np.arange(15.8, 21.5, 1.05), [up], (-.9, 1.1), 20), guts((0, 18.2, 16.2), (0, 0, -1), 2.2, 8, 20, 1.5)]), (-20, -21), (4, -97, 35), .9, .7)
    w.scatter("PodA", pod(0, 61), (-17.5, -3), (78, 12, 38), .8, .8); w.scatter("PodB", pod(2, 62), (17, 13), (-28, 24, -30), 1.6, 1.0)
    w.scatter("Leg", legg(0, 1, None, 71), (-14.5, 10.5), (82, 10, -50), .3); w.scatter("Leg", legg(3, 1, 4.2, 72), (11, -11), (70, 0, 120), .3)
    panels(w, 100, 6, ((-9, 8.5), (-13, 5), (3.5, 12), (-7, -11.5), (-14, -14), (9, -9.5), (-22, 8), (12, 3), (-11, 16))); cargo(w, 7, ((-5.5, 11.2), (-8, 13.5), (2, 10.6), (-4.6, -11.5), (-24, 10), (1.4, -11.6), (-20, -10)))
    ey = lambda M, L_: [(M @ np.array([*p, 1]))[:3] for p in L_]; w.eyes = ey(Mm, [(x, y, z) for x in (-4.4, -1.5, 1.5, 4.4) for y in np.arange(-10, 10.1, 2.5) for z in (7.3, 10.9)]) + ey(Mb, [(x, y, z) for x in (-2.4, 0, 2.4) for y in (13, 15, 16.6) for z in (7.3, 10.9)]) + ey(Ms, [(x, y, 8.5) for x in (-3, 0, 3) for y in (-12, -14.5, -17, -19)])
    w.small += [(-1, 11, 7, 80), (1, -11, 7, 75), (-12, 2, 8, 30), (-18, -20, 5, 20)]
    F = w.land; F.rut((2.5, -66), (0, -4), 8.0, 1.6); F.rut((0, 4), (-6.5, 27), 6.8, 1.05); F.rut((-2.6, 5), (-9.5, 20), 1.3, .55); F.rut((3.2, 6), (1.2, 19), 1.1, .5); F.rut((-7.5, -60), (-7.2, -9), 1.5, .7); F.rut((9.5, -52), (7.5, -8), 1.2, .6)
    nose = [(Mb @ np.array([x, y, 5, 1]))[:2] for x, y in ((-7.6, 24), (-7.2, 30), (-4.6, 33.4), (0, 34), (4.6, 33.4), (7.2, 30), (7.6, 24))]; F.bank(nose, 1.9, 2.1); F.bank([(-9.4, -8), (-9.2, 5)], .9, 1.5); F.bank([(9.4, -7), (9.2, 6)], 1.1, 1.6); F.bank([(-4.5, -40), (-6, -22)], .8, 1.4); F.clods += [(-7, 26, 15, 90, 100, .9), (0, -20, 16, 60, 200, 1.0), (0, -20, 16, 50, -20, 1.0)]
    F.flat += [(Mm, (-5.9, 5.9, -9.5, 9.5), 5.62), (Mb, (-3.9, 3.9, 12, 20), 5.62), (Ms, (-4.5, 4.5, -26, -11.5), 6.82)]; F.burn += [(-1, 11, 8, .9), (1, -11, 8, .9), (-2, 0, 13, .45)]
    w.marks += [("EntryFront", (-.8, 10.5)), ("EntryRear", (.8, -10.5)), ("EntryBow", (-2.4, 13.5)), ("EntryStern", (1.6, -13.5))]; w.people = [(-8.5, 7.3), (.6, 9.6), (-1.2, -9.8), (-13, -15)]
    return w, dict(near=((-1.2, 9.2, 1.9), (-4.8, 6.5, 2.1), 28), hero=((-43, 37, 10.5), (-1, 3, 4.6), 33), side=((-47, -4, 7), (0, 1, 5), 30), front=((-11, 14.2, 2.6), (0, 4.5, 4.9), 24), cutf=((-3.2, 13.6, 1.9), (.4, 3, 4.4), 22), inside=((.8, 5.2, 2.2), (-1, -12, 3.6), 20), bowcut=((-.6, 8.4, 2.6), (-3.8, 19, 5.0), 20), sterncut=((-2.6, -8.6, 2.2), (2.6, -19, 4), 22), wound=((-14.5, 6.5, 14.5), (-5.8, 2.6, 7.6), 38), back=((40, -38, 13), (0, -2, 4), 33), top=((-40, 0, 62), (-2, 1, 0), 32), eye1=((-19, 5.5), (-3, 1, 4.6), 22), eye2=((18.5, -6), (2, 1, 4.6), 22))
LEGB = 72                                                                                 # 배에 붙은 다리: 발이 땅에서 확실히 떨어지게 접혔다
def bulk(raw, y0, y1, k=.66, a0=80, a1=250, straight=None):
    """뚫린 옆구리 안쪽을 막는 속벽: 바깥 모양을 따라가는 판, 갈비, 관."""
    t = tree(raw); Y = np.arange(y0, y1 + .01, 1.1); A = np.radians(np.linspace(a0, a1, 15)); d = np.stack([np.cos(A), 0 * A, np.sin(A)], 1); R_ = np.array([np.clip(section(t, y, A) * k, 4.7, 5.9) for y in Y])
    if straight:                                                                          # 길이 방향으로 곧은 판: 각도마다 직선으로 맞추고 가장 안쪽으로 들인다
        S0 = np.array([section(t, y, A) for y in Y]); B_ = np.stack([np.ones(len(Y)), Y - Y.mean()], 1); co = np.linalg.lstsq(B_, S0, rcond=None)[0]; fit = B_ @ co; R_ = np.maximum(fit + np.maximum(-1.1, (S0 - fit).min(0)) * .8 - .22, .8)
    at = lambda i, off=0: d * (R_[i] + off)[:, None] + [0, Y[i], AX]; g = loft(np.array([at(i) for i in range(len(Y))]), False, "primer", (.30, .08, 0, 0), False); L = [g]; q = np.random.default_rng(5)
    for i in range(0, len(Y), 2): L.append(rib(at(i, .26), at(i, .03), (0, 1, 0), 300 + i, (.28, .08, 0, 0)))
    for i in range(1, len(Y), 2): L.append(bar(at(i, .1), .10, .16, "edged", d, dent=.04, seed=i, box=True))
    for j in range(1, 14, 2): p = np.array([at(i, .10)[j] for i in range(len(Y))]); L.append(bar(p, .08, .12, "edge", d[j], dent=.05, seed=j, box=True))
    for i in range(len(Y) - 1):                                                            # 뼈대 사이를 메운 단열재: 군데군데 뜯겨 속판이 드러났다
        for j in range(1, 13, 2):
            if q.uniform() < .62: L.append(pad(at(i, .07)[j], at(i + 1, .07)[j], at(i + 1, .07)[j + 2], at(i, .07)[j + 2], (d[j] + d[j + 2]) * .8, q, q.uniform() < .3))
    for j in (4, 5, 8, 10): p = np.array([at(i, .42 + .05 * (j % 3))[j] + q.normal(size=3) * .04 for i in range(len(Y))]); L.append(beam(p, q.choice([.05, .08, .11]), 0, str(q.choice(["burnt", "insul", "cable"])), W=(.3, .1, 0, 0), n=6))
    g = cat(L)
    if straight:
        g = under(raw, g, t)
        for o in straight: g = clip(refine(g, o.f, .08, .5, 3), lambda P: o.f(P) + .10 + (n3(P * 1.6, 44) - .5) * .9)
        g = sooty(warp(g, mover(straight, None, .4)), straight, .1)
    return g
def decks_B(c):
    """B의 단면: A와 같은 부품으로 가로 격벽, 위 갑판, 난간을 한 번 더 세워 두 층이 읽히게 한다."""
    N_ = lay(); L = []
    def put(n, dy, dx=0, dz=0, sx=1): L.append((n + "_b", dict(mesh=N_[n]["mesh"], m=np.diag([sx, 1, 1, 1.]) @ T(dx, dy, dz) @ np.array(N_[n]["m"]))))
    for n in ["wall_hangar.%d" % i for i in (75, 76, 79, 83, 84, 87, 93)] + ["wall_pipe.80", "wall_pipe.88", "door.92", "Door5_L", "Door5_R"]: put(n, 8.0)
    for n, dy in (("floor.409", -13.1), ("floor.410", -13.1), ("floor.425", -14.8), ("floor.426", -14.8)): put(n, dy, sx=1.5)
    for n in ("rail.227", "rail.228"): put(n, -8.35)
    put("rail.227", -8.35, -3.2); g = cat([bar([(x, y, 9.02) for y in (-2.4, -.8, .8, 2.6)], .16, .26, "edged", W=(.2, .05, 0, 0), dent=.03, seed=int(x + 9)) for x in (-4.6, -2.3, 0, 2.3, 4.6)] + [bar([(-5.3, y, 8.95), (0, y, 8.95), (5.3, y, 8.95)], .12, .18, "edge", W=(.2, .05, 0, 0), seed=int(y * 3 + 9)) for y in (-2.2, -.4, 1.3)] + [bar([(x, -.4, 5.65), (x, -.4, 8.9)], .16, .16, "edged", (0, 1, 0), W=(.2, .05, 0, 0), seed=int(x + 5)) for x in (-3.4, 3.4)]); g = clip(refine(g, c.inner, .08, .5, 2), c.inner); return L, g
def ship_B():
    """코부터 박혀 비스듬히 선 뒷부분."""
    global STAIR
    STAIR = None; FIRE[:] = [((5.5, -24.5, 13.8), 2.4), ((-4.8, -23, 14), 1.5)]
    w = Wreck("WreckB", Land(130, .6, 9));  mid, st = thin(obj("Hull_mid"), .46), thin(obj("Hull_stern"), .42); M = stand((0, -3.5, 5.6), (0, 0, -.7), 24, -35, -7)
    c = Cut(3.2, 1, 211, 1.15, 1.9, .9); c.n = 9; c.clear = 1; c.sk = .5; br = Breach(-20.5, 10.4, 4.2, 2.9, -1, 217, 1.2, .9, 3.2); wn = Wound((-7.25, -5.6, 12.62), (.67, 0, -.74), 10, 25); w2 = Wound((-.77, -4.6, 14.35), (0, 0, -1.), 40, 58); w2.at = w2.at; eng = Tear((5.5, -27.0, 13.5), (.75, -.8, .45), 219, 1.3, 1.0)
    mr, dk = decks_B(c); D = dents(dent((-9, -2, 9), 3, (1.4, 0, 0)), dent((4, -6, 15.6), 3.4, (0, 0, -1.3)), dent((-8, -28, 8), 2.5, (1, 1, .4)))
    raw = cat([mid, st]); blk_ = warp(bulk(raw, -26.5, -14.2), D); blk_.fit = True; hull_piece(w, "Stern", raw, [c, br, wn, w2, eng], M, [-17.4, -18.5, -19.6, -20.7, -21.8, -22.9], D, (-19.6, -21.8), 21, (5.6, 5.5, 13.4), (-5.8, 5.8, -19.75, 6, 5.2, 13.7), .14, (("T22", (-12, -4.6, 9.0), (1, 0, 0), PC, 1.9),), .09, (guts((5.2, -26.6, 13.2), (.75, -.8, .45), 2.2, 9, 34, 2.4), mov(warp(thin(objs("Turret2_"), .6), lambda P: P), np.eye(4)), blk_, warp(dk, D)), skip=[n for n, d in lay().items() if d["mesh"] in ("ceiling", "truss") and -3.3 < d["m"][1][3] < 9 and d["m"][2][3] > 12], more=mr)     # 단면 쪽 천장은 외판과 함께 뜯겨 나갔다
    p1 = thin(POD(1), .7); q = p1.P.reshape(-1, 3).mean(0); w.add("PodOn", sooty(warp(p1, dents(dent((-13.5, -8.8, 7), 2, (.8, 0, 0)))), [], .1), M @ T(-8.4, -8.8, 10) @ E3(18, -14, 0) @ T(8.4, 8.8, -10)); w.proxy["PodOn"] = mov(arms(1), M @ T(-8.4, -8.8, 10) @ E3(18, -14, 0) @ T(8.4, 8.8, -10)); w.add("PodOn", cat([guts((8.2, -8.8, 10), (1, 0, .1), 1.0, 77, 9, 1.5, True)]), M)
    l1 = thin(objs("Leg1_"), .56); w.add("LegOn", l1, M @ T(-6, -20, 6.5) @ E3(LEGB, 10, 6) @ T(6, 20, -6.5)); w.add("LegOn", guts((6, -20.0, 6.0), (0, 0, -1), .9, 78, 8, 1.3, True), M)
    g = thin(obj("Hab_Body"), .42); o = Tear(g.P.reshape(-1, 3).mean(0) + [0, 2.5, 0], (.25, 1, .1), 231, 1.1, 1.2); g0 = g; a, b = broken(lined(g, g.P.reshape(-1, 3).mean(0)[[0, 2]], 32, .8), [o], dents(dent((4, 0, 18), 3, (-1.4, 0, .3))), .10, .7, 4); a.X[..., 8] = np.maximum(a.X[..., 8], .40 + .35 * (n3(a.P.reshape(-1, 3) * .7, 5).reshape(-1, 3) - .5)); a.X[..., 9] = np.maximum(a.X[..., 9], .22); gc = g.P.reshape(-1, 3).mean(0); w.scatter("Module", cat([a, b, inside(g, 1, gc[[0, 2]], gc[1] + np.arange(-4.2, 3.3, 1.5), [o], (-1.2, .9), 16), guts(o.p, o.n, 2.8, 15, 24, 1.6)]), (5, 20), (8, -62, -28), 1.0, .8)
    w.scatter("PodOff", pod(3, 233), (15, -9), (66, 0, 64), .9, .8); w.scatter("Leg", legg(3, .8, None, 234), (11.5, 9), (84, 0, 30), .3)
    panels(w, 300, 4, ((-9, 12.5), (-12, 5), (-3, 19), (15, 6), (-14, -6), (-20, 3), (-18, 12)), ("Hull_mid", "Hull_stern")); cargo(w, 17, ((-4, 13), (-9.5, 9), (3, 11), (10, 10), (24, 6), (-6, 17)))
    w.eyes = [(M @ np.array([x, y, z, 1]))[:3] for x in (-4, 0, 4) for y in np.arange(-10, 5, 2.5) for z in (7.3, 10.9)] + [(M @ np.array([x, y, 8.5, 1]))[:3] for x in (-3, 3) for y in (-13, -16, -19)]
    w.small += [(-3, 10, 7, 32), (-11, 1, 7, 16), (4, 16, 6, 20), (8, -4, 6, 12)]
    w.land.taper.append((M, (-5.7, 5.7, -13, 3.6), 5.62, -.6, .75)); F = w.land; F.craters.append((-2.6, 7.5, 7.6, 1.0, 3.1, 114, 1.25)); F.bank([(3, 9.5), (8.2, 5), (9.4, -3), (7.4, -9)], 3.7, 2.7); F.bank([(-10.5, -1), (-9.8, -7)], .8, 1.5); F.rut((3.5, -52), (.5, -13), 4.6, 1.5); F.rut((9, -40), (6, -14), 1.4, .7); F.clods += [(-3, 8, 17, 170, 114, .75), (-3, 8, 10, 40, 20, .7)]; F.burn += [(-2, 8, 8, .5), (0, -6, 9, .3), (5, 20, 6, .4)]; F.feet.append((np.array([[x, 9 + .04 * x * x] for x in np.arange(-6, 7, .5)]), .7, 1.8)); w.marks += [("EntryFront", (-3, 8)), ("EntrySide", (-9, 1))]; w.people = [(-9, 8), (-15.5, 8.2), (5, 11)]
    return w, dict(near=((-5.6, 12.6, 2.6), (-1.6, 5, 4.2), 34), hero=((-43, 33, 8), (-1, -5, 9.5), 32), side=((-44, -14, 6), (2, -9, 10), 28), front=((-13, 24, 3.0), (-1, 0, 6.5), 25), cutf=((-6.5, 14.5, 2.4), (-1, 0, 4.4), 21), breach=((-23, -13, 14), (-2, -18, 16), 34), wound=((-16, -15, 20), (-3.6, -8.2, 11.6), 38), back=((38, -30, 9), (0, -9, 9), 30), eye1=((-17, 3.5), (-1.5, .5, 5.0), 20), eye2=((18.5, 1), (0, -4, 7), 20), top=((-34, 30, 46), (-3, 4, 0), 34))
def skirt(raw, tower, c=(0, 18.0), seed=61):
    """탑 받침과 갑판 사이의 뜬 틈을 메우는 찢긴 연결부: 구겨진 막음판과 받침 뼈대."""
    H, Tt = tree(raw), tree(tower); q = np.random.default_rng(seed); ph = np.radians(np.linspace(-35, 215, 41)); R_ = []
    for a in ph:
        r_ = np.nan, np.nan, np.nan
        for r in np.arange(8.5, 1.5, -.1):
            x, y = c[0] + math.cos(a) * r, c[1] + math.sin(a) * r; h = H.ray_cast(Vector((x, y, 22)), Vector((0, 0, -1)))[0]
            if h is None: continue
            u = Tt.ray_cast(Vector((x, y, h.z + .02)), Vector((0, 0, 1)), 2.6)[0]
            if u is not None and u.z - h.z > .15: r_ = r - .22, h.z, u.z; break
        R_.append(r_)
    R_ = np.array(R_); ok = np.isfinite(R_[:, 0]); print("G 탑 받침 틈", int(ok.sum()), "/", len(ok), "높이", np.round(R_[ok, 2] - R_[ok, 1], 2).tolist() if ok.any() else "")
    if ok.sum() < 5: return cat([])
    R_ = np.stack([np.interp(ph, ph[ok], R_[ok, k]) for k in range(3)], 1); R_[:, 0] = np.median([np.roll(R_[:, 0], k) for k in (-1, 0, 1)], 0); K = []
    for t in np.linspace(0, 1, 5): r = R_[:, 0] + (n1(ph * 5.2, seed) - .5) * .30 * math.sin(math.pi * t) + .10 * math.sin(math.pi * t); K.append(np.stack([c[0] + np.cos(ph) * r, c[1] + np.sin(ph) * r, R_[:, 1] - .08 + (R_[:, 2] - R_[:, 1] + .16) * t], 1))
    F0 = lambda P: n3(P * 1.3, seed) - .76; g = loft(np.array(K), False, "bow", (.30, .05, 1, .4), smooth=False); g = clip(refine(g, F0, .05, .25, 2), F0); g = cat([g, rim(g, .05, .3)]); L = [g]
    for i in range(1, len(ph) - 1, 4): r = R_[i, 0] - .22; p = np.array([c[0] + math.cos(ph[i]) * r, c[1] + math.sin(ph[i]) * r, 0]); p2 = np.array([math.cos(ph[i]), math.sin(ph[i]), 0]); f3 = lambda k: np.array([c[0], c[1], 0]) + p2 * (R_[i, 0] + .10 * math.sin(math.pi * k) + .05) + [0, 0, R_[i, 1] - .05 + (R_[i, 2] - R_[i, 1] + .1) * k]; L.append(bar([f3(0), f3(.5), f3(1)], .10, .10, "edge", p2, W=(.3, .05, 0, 0), dent=.05, seed=i, box=True)); L.append(bar(np.stack([p + [0, 0, R_[i, 1] - .1], p + [q.normal() * .06, q.normal() * .06, (R_[i, 1] + R_[i, 2]) / 2], p + [0, 0, R_[i, 2] + .1]]), .12, .16, "edged", dent=.1, seed=i, box=True))
    for k, w_ in ((.06, .14), (.5, .08), (.94, .14)): L.append(bar(np.array([[c[0] + math.cos(a) * (r_[0] + .10 * math.sin(math.pi * k) + .05), c[1] + math.sin(a) * (r_[0] + .10 * math.sin(math.pi * k) + .05), r_[1] + (r_[2] - r_[1]) * k] for a, r_ in zip(ph, R_)]), w_, .08, "edged", W=(.3, .05, 0, 0), dent=.04, seed=int(k * 9), box=True))      # 막음판의 테와 보강재
    return cat(L)
def ship_C():
    """배를 깔고 미끄러져 옆구리가 크게 뚫린 배."""
    global STAIR
    STAIR = None; FIRE[:] = [((-4.8, -20, 14), 2.0)]
    w = Wreck("WreckC", Land(170, .7, 15)); K = .46; raw = cat([thin(obj("Hull_bow"), .48), thin(obj("Hull_mid"), .60), thin(obj("Hull_stern"), .40)]); M = stand((0, 0, 5.6), (0, 0, .05), -4, -.4, 4)
    br = Breach(1.2, 9.2, 7.6, 4.0, -1, 411, 1.5, 1.2, 4.2); br.way = (1.6, 2.6, 5.72, 8.9); w1 = Wound((-.6, 25.2, 12.2), (.05, -.28, -.96), -15, 36); w2 = Wound((-4.4, -20.4, 16.1), (.05, 0, -1.), 25, 47); nose = Tear((-2.5, 30.6, 8), (-.35, 1, -.2), 417, 1.2, 1.4)
    base = dents(dent((-3, 32, 8), 6, (.8, -2.6, .6)), dent((-8, 14, 8), 2.4, (1.3, 0, 0)), dent((2, 9, 15.5), 4, (0, 0, -1.2)), dent((-7, -24, 9), 3, (1.3, 0, 0)))
    def D(P): q = base(P); k = np.maximum(0, q[:, 1] - 10); q[:, 2] -= .0042 * k ** 2; q[:, 0] += .0050 * k ** 2; return q
    top = Tear((0, 17.5, 20.3), (.35, -.5, 1), 419, 1.0, 1.0); crk = Crack((0, 18, 16.75), 423)
    def TT(P):                                                                               # 관성으로 앞으로 꺾인 탑: 앞쪽 밑동은 눌려 구겨지고 뒤쪽은 찢어져 벌어졌다
        c = np.array([0, 19.6, 16.5]); k = sst(16.2, 17.5, P[:, 2])[:, None]; Q = (P - c) @ E3(-8.5, 5.5, 2)[:3, :3].T + c; Q = P * (1 - k) + Q * k; f = sst(17.5, 20.5, P[:, 1]) * np.exp(-((P[:, 2] - 16.9) / .85) ** 2); o = P - [0, 18, 0]; o[:, 2] = 0; o /= np.linalg.norm(o, axis=1)[:, None] + 1e-6; u = np.arctan2(o[:, 1], o[:, 0]) * 2.5; b = (saw(P[:, 2] + .5 * n1(u / .9, 7), 3, .62) - .35) * .62 + (n3(P * 1.5, 9) - .5) * .5; return Q + o * (b * f)[:, None] - np.array([0, 0, .30]) * f[:, None]
    DT = lambda P: D(TT(P)); t0 = thin(obj("Tower"), .85); sk_ = warp(skirt(raw, t0), DT); tower, tr = broken(backed(t0), [top, crk], DT, .08, .65, 3); tr = cat([tr,  warp(guts((0, 15.6, 16.8), (0, -1, 0), 1.3, 49, 12, .9), DT)])
    hull_piece(w, "Hull", raw, [br, w1, w2, nose], M, [-6.6, -5.5, -4.4, -3.3, -2.2, -1.1, 0, 1.1, 2.2, 3.3, 4.4, 5.5, 6.6, 7.7, 8.8], D, (-2.2, 4.4), 41, None, (-5.8, 5.8, -10.8, 10.8, 5.2, 13.7), .08, (("T09", (-13, -8.6, 9.0), (1, 0, 0), PC, 1.8),), .09, (tower, tr, sk_, warp(guts((0, 17.5, 20), PC, 1.8, 44, 14, 1.8), DT), guts((-2, 29.6, 8), (-.3, 1, 0), 2.6, 45, 14, 1.8), warp(thin(objs("Turret1_"), .62), D)))
    q = np.random.default_rng(5); L = []                                                    # 뚫린 자리에서 늘어진 전선과 관
    for i in range(30):
        y = q.uniform(-7.5, 10); z = q.choice([13.2, 9.1, 12.9])
        if br.inner(np.array([[-5.5, y, z + .1]]))[0] > 0: continue
        s = np.linspace(0, 1, 7); ln = q.uniform(.8, 3.0); L.append(beam(np.stack([-5.4 - q.uniform(.2, 1.4) * np.sqrt(s), y + s * q.normal() * .4, z - ln * s ** 1.4], 1), q.uniform(.018, .05), 0, "cable", n=4))
    for z in (5.45, 9.05, 13.35):
        for y in np.arange(-8.5, 11, 1.1):
            if br.inner(np.array([[-5.4, y, z]]))[0] < 0 and not (z < 6 and abs(y - 1.6) < 2.9): L.append(bar([(-5.2, y, z), (-5.9, y, z), (-6.5 - q.uniform(0, 1.6), y, z - q.uniform(0, .5))], .14, .22, "edged", dent=.2, seed=int(y * 7)))
    g = cat(L); g = sooty(warp(g, D), [br], .35); w.add("Hull_Frame", g, M)
    w.add("PodOn", warp(thin(POD(1), .62), lambda P: D(P)), M @ T(-8.4, -8.8, 10) @ E3(-24, 9, 5) @ T(8.4, 8.8, -10)); w.proxy["PodOn"] = mov(warp(arms(1), lambda P: D(P)), M @ T(-8.4, -8.8, 10) @ E3(-24, 9, 5) @ T(8.4, 8.8, -10)); w.scatter("PodOff", pod(0, 433, .7), (-19, 16), (80, 0, 70), .9, .8)
    w.add("Hull", guts((8.3, 8.8, 10), (1, 0, 0), 1.0, 46, 8, 1.4, True), M); w.scatter("PodOff", pod(2, 434, .65), (17, -20), (74, 20, 10), .9, .8)
    w.scatter("Leg", legg(1, .7, None, 435), (-14.5, -19), (80, 0, 160), .3)
    panels(w, 500, 3, ((-14.5, -13), (-16, 6.5), (-11.8, 9), (-19, -3), (-15, -9), (-24, 2), (-13, 24), (-21, 23))); cargo(w, 27, ((-11, -1.2), (-13.6, 4.6), (-10.6, 5.4), (-17, 1), (-19, -7), (-12, -5.2)))
    w.eyes = [(M @ np.array([x, y, z, 1]))[:3] for x in (-6.5, -4.2, -1.5, 1.5, 4.4) for y in np.arange(-10, 10.1, 2.5) for z in (7.3, 10.9)]
    w.small += [(-11, 2, 6, 52), (-3, 32, 7, 20), (-9, -16, 8, 30), (0, -40, 10, 22)]
    F = w.land; F.rut((-3, -82), (0, 24), 9.0, 1.7); F.rut((-9, -70), (-12.5, -9), 1.6, .8); F.rut((9.5, -66), (12, -6), 1.6, .8); F.rut((-3.5, -78), (-3, -30), 1.3, .6)
    F.bank([(-8.2, -31), (-9.4, -20), (-9.6, -11)], 1.7, 1.9); F.bank([(-9.3, 9), (-8.6, 18), (-6.6, 27)], 1.9, 1.9); F.bank([(-12.5, -5), (-15.5, -8.5), (-13.5, -11.5)], 1.5, 1.9); F.bank([(9.0, -31), (9.6, -10), (9.6, 10), (8.8, 20), (7.0, 28)], 2.1, 2.1); F.clods += [(1, 33, 13, 110, 90, .9), (0, 0, 17, 70, 180, .8), (0, 0, 17, 60, 0, .8)]; F.feet.append((np.array([[x + 3.6, 33.5 - .06 * x * x] for x in np.arange(-10, 11, .5)]), 3.3, 3.4)); F.flat += [(M, (-7.5, 5.9, -10.4, 10.4), 5.62)]; F.ramp.append((M, (-7.6, -4.6, .1, 3.3), 5.50, 3.6)); F.burn += [(-9, 1, 9, .85), (-2, 30, 8, .7), (0, -34, 8, .4)]
    w.marks += [("EntrySide", (-10, 1)), ("EntrySide2", (-9.5, 5))]; w.people = [(-10.5, 2.6), (-15, -4), (-9, 25)]
    return w, dict(near=((-10.6, -.4, 2.2), (-5, 6.5, 4.6), 34), hero=((-46, 40, 11), (0, 3, 5), 32), side=((-46, -2, 7), (0, 0, 5.6), 28), breach=((-19, 7, 3.2), (-2, .5, 5.4), 24), cutf=((-11.5, -2.4, 2.0), (-1, 4, 4.8), 20), inside=((.6, -7.5, 2.4), (-5, 6, 4.2), 20), wound=((-14, 27, 13), (-4.4, 21, 7.6), 40), back=((42, -46, 14), (0, -2, 4), 32), top=((-46, 0, 66), (0, 2, 0), 30), eye1=((-19, 8), (-3, 1, 4.6), 22), eye2=((19.5, -8), (2, 2, 4.6), 22), tower=((-15, 31, 14), (0, 18, 15), 40))
def ship_D():
    """땅에 흩어 놓을 큰 파편 여덟."""
    global STAIR
    STAIR = None; FIRE[:] = [((3.4, -25.4, 11.6), 1.8)]
    w = Wreck("Fragment", Land(110, .42, 21)); w.each = True; w.cr = (0, -45)
    def put(name, g, at, rot, sink, amp=.6): w.scatter(name, g, at, rot, sink, amp)
    put("EnginePod", pod(1, 601, 1.0), (-20, 12), (76, 8, 30), .8)
    t = thin(obj("Tower"), .7); o = Tear((0, 18, 18.2), (.2, 0, -1), 611, .9); a, b = broken(backed(t), [o], dents(dent((2, 18, 23), 2, (-1, 0, -.4))), .08, .65, 2.5); put("TowerHead", cat([a, b, inside(t, 2, (0, 18), np.arange(17.6, 22.5, 1.0), [o], (-.9, 1.1), 20), guts((0, 18, 18), (0, 0, -1), 2.2, 12, 26, 1.8)]), (-2, 14), (-14, 62, 20), 1.0)
    st = obj("Hull_stern"); op = [Tear((0, -23.4, 10), (0, 1, .1), 621, 1.4, .4), Tear((-1.0, -26, 10), (-1, 0, .15), 622, 1.2, .35)]; a, b = broken(lined(st, flat=True), op, dents(dent((8, -27, 9), 2.5, (-1, .4, 0))), .06, .7, 4, .05, .35); put("SternEngine", cat([a, b, inside(st, 1, (3.5, 10), np.arange(-28.6, -22, 1.05), op, (-1.5, 1.2), 19, ribs=False), bulk(st, -28.3, -23.0, 1, -115, 100, op), plumb([(3.4, -26.2, 11.4), (3.2, -26.0, 8.6)], 23), guts((4, -23.4, 10), (0, 1, 0), 3, 13, 28, 2.2)]), (18, 13), (-17, 27, 150), 1.75)
    bw = obj("Hull_bow"); op = [Tear((0, 25.2, 9), (.15, -1, 0), 631, 1.4, .35)]; a, b = broken(lined(bw, flat=True), op, dents(dent((-2, 32, 9), 4, (.6, -1.6, .5))), .06, .7, 4, .05, .3); put("BowTip", cat([a, b, bulk(bw, 25.0, 31.6, 1, 0, 360, op), inside(bw, 1, (0, 9), np.arange(24.6, 31, 1.05), op, (-1.6, .8), 18, ribs=False), guts((0, 25.2, 9.5), (0, -1, 0), 3.4, 14, 28, 2.0)]), (17, -9), (-9, 14, 60), 1.1)
    md = obj("Hull_mid")
    def plate(name, raw, p, a, b, seed, at, rot, ribs, num=None):
        n = out_dir(np.array([p], float))[0]; bl = Blob(p, n, a, b, seed, .15, 2.6); L = [steel(raw, bl, 1.25, np.random.default_rng(seed), True)]
        if num: L.append(warp(paint(num, raw, np.array(p) + n * 4, -n, (0, 0, 1), 1.5), folds(bl, 1.25)))
        al = np.array(Vector(n).rotation_difference(Vector(PC)).to_matrix().to_4x4()); put(name, mov(cat(L), al, True), at, rot, .95, .6)
    plate("HullPlateA", md, (-8.4, 0, 9.4), 5.2, 3.3, 641, (-19, -8), (18, -10, 40), (-4, -2.4, -.8, .8, 2.4, 4)); plate("HullPlateB", st, (3.0, -17, 15.4), 4.2, 3.6, 651, (-4, -9), (196, 14, 10), (-20, -18.4, -16.8, -15.2, -13.6))
    put("LandingLeg", legg(2, 1.0, 7.0, 661), (5, 3), (78, 6, 75), .35)
    h = obj("Hab_Body"); o = Tear(h.P.reshape(-1, 3).mean(0) + [0, 1.2, 0], (.2, 1, .25), 671, 1.4, .5); a, b = broken(lined(h, h.P.reshape(-1, 3).mean(0)[[0, 2]], 32, .8), [o], dents(dent((4.5, -3, 18), 2.6, (-1.3, 0, 0))), .07, .7, 4, .05, .4); hc = h.P.reshape(-1, 3).mean(0); a.X[..., 8] = np.maximum(a.X[..., 8], .36 + .35 * (n3(a.P.reshape(-1, 3) * .7, 5).reshape(-1, 3) - .5)); a.X[..., 9] = np.maximum(a.X[..., 9], .20); put("CargoModule", cat([a, b, inside(h, 1, hc[[0, 2]], hc[1] + np.arange(-4.4, 2.3, 1.05), [o], (-1.2, .9), 17), guts(o.p, o.n, 2.8, 15, 24, 1.7)]), (-8, -24), (10, 26, 24), 1.0)
    w.small += [(x, y, 4, 22) for x, y in ((-20, 12), (-2, 14), (18, 13), (17, -9), (-8, -24), (-19, -8), (-4, -9))]
    w.land.burn += [(x, y, 6, .55) for x, y in ((-20, 12), (-2, 14), (18, 13), (17, -9), (-8, -24))]; w.people = [(-14, 7), (3, 8.5), (10, -9), (-13, -10), (-1, -21)]
    return w, dict(hero=((-44, 36, 20), (0, 0, 1.5), 30), other=((42, -42, 18), (0, 0, 1), 32), plate=((-27, -17, 4), (-18, -8, 1), 30), module=((-3, -11.5, 3.6), (-8, -24, 2.6), 28), engine=((30, 3, 5), (18, 13, 3), 30), eye1=((-10, 2), (-19, -8, 1.5), 24), eye2=((-13, -14), (-4, -9, 1.5), 24))

# ================= 그림 =================
def stage(people, land):
    s = bpy.context.scene; sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 4.6; sun.data.color = (1, .93, .82); sun.data.angle = rad(1.2); sun.rotation_euler = Vector((-.35, .62, -.62)).to_track_quat("-Z", "Y").to_euler() if False else Vector((-.30, .55, -.70)).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(sun)
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*HAZE, 1); s.world = w; nt = w.node_tree; b = nt.nodes["Background"]; b2 = nt.nodes.new("ShaderNodeBackground"); b2.inputs[0].default_value = (.66, .60, .52, 1); b2.inputs[1].default_value = 1.6; lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(b2.outputs[0], mx.inputs[1]); nt.links.new(b.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], nt.nodes["World Output"].inputs[0])   # 하늘빛과 모래에서 되비친 빛
    for n in MATS:
        m = MAT.get(n) or bpy.data.materials.get("WR_" + n)
        if m: q = material(n); m.user_remap(q); bpy.data.materials.remove(m); MAT[n] = q
    sm = sandmat(); g = bpy.data.objects["GroundPreview"]; g.data.materials.clear(); g.data.materials.append(sm); [o.data.materials.append(sm) for o in bpy.data.objects if o.name in ("GroundClods", "GroundDrift") and not len(o.data.materials)]
    X, Y, h = land; hw = 1500; edge = float(X.max() - X.min()) / 2; me = bpy.data.meshes.new("far"); c = float((X.max() + X.min()) / 2); ring = [(c - edge, -edge), (c + edge, -edge), (c + edge, edge), (c - edge, edge)]; me.from_pydata([(*p, float(h[0, 0]) - .15) for p in ring] + [(p[0] * 20, p[1] * 20, -.4) for p in ring], [], [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]); me.flip_normals(); f = bpy.data.objects.new("FarPreview", me); a = me.color_attributes.new("Wear", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.tile([0, 0, 0, 1], 8).astype(np.float32)); me.materials.append(sm); s.collection.objects.link(f)
    pm = bpy.data.materials.new("person"); pm.use_nodes = True; pm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.75, .22, .04, 1)
    for x, y in people:
        i = int(round((x - X[0, 0]) / (X[1, 0] - X[0, 0]))); j = int(round((y - Y[0, 0]) / (Y[0, 1] - Y[0, 0]))); z = float(h[i, j]); L = [beam([(x, y, z), (x, y, z + .85), (x, y, z + 1.5)], .17, 0, "dead", n=12), beam([(x, y, z + 1.54), (x, y, z + 1.6), (x, y, z + 1.78), (x, y, z + 1.82)], .12, 0, "dead", n=12)]; o = rawmesh("PersonPreview", cat(L)); o.data.materials.append(pm); o.hide_render = False
    s.render.engine = "BLENDER_EEVEE"; s.eevee.taa_render_samples = 24; s.render.resolution_x, s.render.resolution_y = 1600, 900; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 92; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"
    try: s.eevee.use_raytracing = False; s.eevee.use_fast_gi = False; s.eevee.shadow_ray_count = 2; s.eevee.shadow_resolution_scale = 1.0
    except Exception as e: print("G 렌더 설정", e)
def shoot(ship, cams, names):
    s = bpy.context.scene; cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); s.collection.objects.link(cam); s.camera = cam; cam.data.clip_end = 4000; cam.data.clip_start = .05; lamp = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "POINT")); s.collection.objects.link(lamp); lamp.data.shadow_soft_size = .3
    for n, (p, t, ln) in cams.items():
        if names and n not in names: continue
        ld = bpy.data.objects["GroundPreview"]
        def low(x, y): return ld.ray_cast(Vector((x, y, 60)), Vector((0, 0, -1)))[1].z
        if len(p) == 2: p = (*p, low(*p) + 1.7)                                             # 눈높이
        for o in bpy.data.objects:
            if o.name.startswith("PersonPreview"): o.hide_render = n not in ("side", "other", "breach")
            if o.name == "RefPreview": o.hide_render = n not in ("duo", "ref")
            elif "ref" in cams and o.type == "MESH" and not o.name.startswith(("PRT_", "COL_", "Person", "GroundP", "Far")) and "_LOD" not in o.name: o.hide_render = n == "ref"
        if n not in ("inside", "cutf", "bowcut", "sterncut", "near"): p = (*p[:2], max(p[2], low(*p[:2]) + 1.2))
        cam.location = p; cam.data.lens = ln; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); lamp.data.energy = 900 if n == "inside" else 0; lamp.location = Vector(p) + Vector((0, 0, .5)); s.render.filepath = f"{OUT}/shots/{ship}_{n}.jpg"; bpy.ops.render.render(write_still=True); print("G 그림", ship, n)
def refship(land):
    """견주어 볼 성한 함선: 게임에 든 그대로를 같은 장면, 같은 빛에 세운다. 그림에만 쓰고 저장하지 않는다."""
    n = [k for k, d in lay().items() if d["mesh"] in HULLS and os.path.exists(f"{SRC}/{d['mesh']}.npz")]; g = cat([obj(k, True) for k in n]); g.X[..., 8:12] = 0; X, Y, h = land; i, j = np.unravel_index(np.argmin((X - 27) ** 2 + (Y - 33) ** 2), X.shape); o = build("RefPreview", mov(g, T(27, 33, float(h[i, j]) + .15), True)); return o
def main(a):
    cmd = a[0]
    if cmd in ("all", "allf"):                                                                      # 한 차례에 여러 척: all A,B,C,D [그림 이름들]
        for s in a[1].split(","):
            MAT.clear(); _im.clear()
            try: main(["final" if cmd == "allf" else "build", s] + a[2:])
            except Exception: print("G 실패", s); [print("G", l) for l in traceback.format_exc().splitlines()[-9:]]
        return
    if cmd == "src":
        src()
        if not os.path.exists(SRC + "/layout.json"): layout()
        if len(a) == 1: a = ["build", "A", "hero", "front", "inside", "bowcut", "wound"]; cmd = "build"        # 줄을 한 번만 서게 A 시안까지 잇는다
    if cmd in ("build", "final", "shot"):
        ship = a[1]; names = a[2:]; os.makedirs(OUT + "/shots", exist_ok=True)
        if cmd == "shot":
            bpy.ops.wm.open_mainfile(filepath=f"{OUT}/wreck_{ship}.blend"); info = json.load(open(f"{OUT}/wreck_{ship}.json"))
        else:
            if not os.path.exists(SRC + "/layout.json") or not all(os.path.exists(f"{SRC}/{n}.npz") for n in list(HULLS) + list(KITS)): src()
            t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); w, cams = globals()["ship_" + ship](); w.finish(cmd == "final"); info = dict(holes=w.holes, cams=cams, people=w.people, name=w.name); json.dump(info, open(f"{OUT}/wreck_{ship}.json", "w")); print("G 짓기", round(time.time() - t0), "초"); bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/wreck_{ship}.blend")
        d = np.load(f"{OUT}/{info['name']}_ground.npz"); ld = (d["x"], d["y"], d["h"]); refship(ld) if ship != "D" and (not names or "duo" in names) else None; stage(info["people"], ld); cams = dict(info["cams"]); [cams.update({f"hole{i + 1}": (e, t, 40)}) for i, (t, e) in enumerate(info.get("holes", []))]
        if ship != "D": cams["duo"] = ((-51, 66, 15), (13, 15, 5), 36)
        if ship == "B": cams["ref"] = ((-24, 77, 13), (27, 33, 8.5), 33)
        shoot(ship, cams, names)
        if cmd == "final":                                                                # 멀리서 쓸 것도 같은 자리에서 찍어 본다
            for lv in (1, 2):
                for o in bpy.data.objects:
                    if o.type == "MESH" and o.name.startswith(info["name"]): o.hide_render = not o.name.endswith(f"_LOD{lv}")
                shoot(ship, {f"lod{lv}": info["cams"]["hero"]}, [])
if __name__ == "__main__": main(sys.argv[sys.argv.index("--") + 1:])
