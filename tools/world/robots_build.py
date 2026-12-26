"""개척단 로봇과 드론 10종(갈래 robots). 1 = 1m, 앞 = +X, 원점 = 땅에 닿는 가운데(나는 것은 몸 가운데).
사용: gb.sh robots_build.py 출력뿌리 크기(0 = 굽지 않고 색만 입힌 점토) 이름,이름…|all [보기,보기…|-] [동작:장수,동작:장수…]
부품은 뼈대 없이 부모-자식 관절이다. HullBody가 첫 부품, 다리는 Leg_<자리>_01(엉덩이) 02(허벅지) 03(정강이) 04(발).
다리 동작은 Rig가 두 관절 역기구학으로 만들고, check()가 땅 뚫기와 발 미끄러짐을 잰다. info: walkSpeed(m/s), hover(나는 것의 몸 가운데가 땅에서 떨어진 높이. 이 높이에서 Break를 틀면 끝에 땅에 닿는다)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear_kit import *
import gear_kit as gk, motion_kit as mk
from base_machines_build import loft, slab, bt, rect, ram, tube, _mesh
from mathutils import Euler
V = Vector; X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1)); sin, cos, pi, rad = math.sin, math.cos, math.pi, math.radians

# ---------- 모양 보조 ----------
def taper(p, q, secs, m, side=Y, b=.012):
    """p에서 q로 뻗는 팔다리 껍데기. secs = [(0~1 자리, 옆 반폭, 앞 반폭, 모서리[, 앞으로 치우침, 옆으로 치우침])]."""
    p, q, s = V(p), V(q), V(side).normalized(); d = (q - p).normalized(); f = d.cross(s); n = (q - p).length; bm = bmesh.new(); R = []
    for k, w, h, c, *o in secs: o = [*o, 0, 0]; g = p + d * n * k + f * o[0] + s * o[1]; R.append([bm.verts.new(g + s * a + f * e) for a, e in ((w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h), (w - c, -h))])
    for A, B in zip(R, R[1:]):
        for k in range(8): bm.faces.new((A[k], A[(k + 1) % 8], B[(k + 1) % 8], B[k]))
    bm.faces.new(R[0]); bm.faces.new(R[-1]); return _mesh(bm, b, m)
def lathe(c, ax, prof, m, n=40, b=0):
    """닫힌 단면 (반지름, 높이)을 축 둘레로 돌린 고리."""
    c, a = V(c), V(ax).normalized(); u = a.orthogonal().normalized(); v = a.cross(u); bm = bmesh.new(); R = [[bm.verts.new(c + (u * cos(2 * pi * k / n) + v * sin(2 * pi * k / n)) * r + a * h) for r, h in prof] for k in range(n)]
    for k in range(n):
        A, B = R[k], R[(k + 1) % n]
        for j in range(len(prof)): i = (j + 1) % len(prof); bm.faces.new((A[j], A[i], B[i], B[j]))
    return _mesh(bm, b, m)
def drum(c, ax, r, w, m="dark", cap="gun", n=28, b=.01):
    """관절 구동기: 짧고 굵은 통, 양쪽 덮개와 가운데 볼트."""
    c, a = V(c), V(ax).normalized(); cyl(c - a * w / 2, c + a * w / 2, r, n, b, m=m)
    for s in (-1, 1): e = c + a * s * w / 2; cyl(e - a * s * .002, e + a * s * r * .10, r * .74, n, r * .03, m=cap); cyl(e, e + a * s * r * .17, r * .30, 6, m="steel")
def duct(c, R, h, m="shell", n=40, clamps=4, turn=45):
    """덮개 달린 회전날개의 통: 굵은 앞입술, 가운데 어두운 띠, 죔쇠, 밑의 고정 날개와 전동기."""
    c = V(c); lathe(c, Z, [(R * .85, -h / 2), (R * .93, -h / 2), (R * .99, -h * .12), (R * .99, h * .16), (R * .95, h / 2), (R * .89, h * .5), (R * .85, h * .3)], m, n); lathe(c, Z, [(R * .90, -h * .08), (R * 1.02, -h * .08), (R * 1.02, h * .10), (R * .90, h * .10)], "dark", n); lathe(c, Z, [(R * .83, -h * .62), (R * .91, -h * .62), (R * .92, -h * .4), (R * .84, -h * .4)], "gun", n)
    for k in range(clamps): a = rad(turn + 360 * k / clamps); d = V((cos(a), sin(a), 0)); taper(c + d * R * .98 + Z * h * .42, c + d * R * .96 - Z * h * .56, [(0, R * .13, R * .045, R * .02), (.3, R * .15, R * .075, R * .03), (.75, R * .15, R * .075, R * .03), (1, R * .10, R * .04, R * .02)], "paint2", Z.cross(d), R * .015)
    for k in range(3): a = rad(20 + 120 * k); d = V((cos(a), sin(a), 0)); slab(c - Z * h * .36, d, Z, [(R * .1, -h * .13), (R * .88, -h * .10), (R * .88, h * .08), (R * .1, h * .13)], R * .05, "gun", R * .01, True)
    cyl(c - Z * h * .58, c - Z * h * .1, R * .20, 20, R * .03, m="dark"); cyl(c - Z * h * .64, c - Z * h * .56, R * .055, 14, m="EmitCoil")
def rotor(c, R, nb=5, h=.12, d=1):
    """회전날개: 비틀린 넓은 날 nb장과 가운데 덮개. R은 통 안쪽보다 조금 작게."""
    c = V(c); bm = bmesh.new()
    for k in range(nb):
        a = 2 * pi * k / nb; u = V((cos(a), sin(a), 0)); t = Z.cross(u) * d; P = []
        for q, w, an in ((.16, .20, 42), (.55, .26, 27), (.97, .20, 16)): e = t * cos(rad(an)) + Z * sin(rad(an)); g = c + u * R * q; f = e.cross(u); P.append([bm.verts.new(g + e * R * w * s + f * R * .012 * z) for s, z in ((-1, 0), (0, 1), (1, 0), (0, -1))])
        for A, B in zip(P, P[1:]):
            for j in range(4): bm.faces.new((A[j], A[(j + 1) % 4], B[(j + 1) % 4], B[j]))
        bm.faces.new(P[0]); bm.faces.new(P[-1])
    _mesh(bm, 0, "gun"); cyl(c - Z * R * h, c + Z * R * h, R * .21, 20, m="dark"); cyl(c + Z * R * h, c + Z * R * h * 2.1, R * .20, 20, R * .03, r2=R * .08, m="steel")
def lamp(c, w, h, m="EmitWhite", ax=X):
    """작은 등: 어두운 틀 속의 빛나는 면."""
    c = V(c); a = V(ax).normalized(); u = Z.cross(a).normalized(); v = a.cross(u); t = min(w, h); slab(c - a * t * .5, u, v, rect(w + t * .7, h + t * .7, t * .3), t * .6, "dark", t * .1); slab(c + a * t * .1, u, v, rect(w, h, t * .15), t * .06, m, 0)
def grille(c, u, v, w, h, n, t=.02):
    """방열 틈: 검은 바닥과 기운 살 n개. 바깥 = u×v."""
    c, u, v = V(c), V(u).normalized(), V(v).normalized(); a = u.cross(v); slab(c, u, v, rect(w, h, .01), t * .3, "rubber", 0)
    for k in range(n): slab(c + v * h * ((k + .5) / n - .5), u, (v + a * .7).normalized(), rect(w * .96, h / n * .55, .002), t * .5, "gun", 0)
def sleeve2(p, q, w, h, side=Y, m="shell", core="dark", b=.01, k=(.12, .86)):
    """표준 팔다리: 어두운 뼈와 그 위에 씌운 어긋난 장갑."""
    taper(p, q, [(0, w * .62, h * .62, h * .2), (1, w * .5, h * .5, h * .16)], core, side, b * .6); a, z = k; taper(p, q, [(a, w * .72, h * .8, h * .3, h * .15), (a + .16, w, h * 1.05, h * .34, h * .2), (z - .28, w * .92, h * .92, h * .3, h * .2), (z, w * .62, h * .6, h * .2, h * .12)], m, side, b)

# ---------- 관절 계산 ----------
def eul(M, prev=None): return tuple(round(math.degrees(v), 3) for v in (M.to_euler("XYZ", prev) if prev else M.to_euler("XYZ")))
def rot(ax, deg): return Matrix.Rotation(rad(deg), 3, V(ax))
def val(keys, t): return mk.value([(a, (*(v if isinstance(v, tuple) else (v,)), 0, 0)[:3]) for a, v in keys], t, "smooth", (0, 0, 0))
def dense(length, fn, n, kind="rot"):
    """fn(t) → 3×3 회전(또는 위치)을 촘촘한 키로. 비스듬한 축의 회전도 정확하다."""
    K, prev = [], None
    for k in range(n + 1):
        t = length * k / n; M = fn(t)
        if kind == "rot": e = M.to_euler("XYZ", prev) if prev else M.to_euler("XYZ"); prev = e; K.append((round(t, 4), tuple(round(math.degrees(v), 3) for v in e)))
        else: K.append((round(t, 4), tuple(round(v, 5) for v in M)))
    return {kind: K, "ease": "linear"}
def spin(length, revs, ax=2):
    v = [0, 0, 0]; v[ax] = 360 * revs; return dict(rot=[(0, (0, 0, 0)), (length, tuple(v))], ease="linear")
def saw(length, step, n, kind):
    """띠: 한 칸(step)만큼 가고 제자리로 되돌아가기를 n번. 이음매가 보이지 않는다."""
    K = []; T = length / n
    for k in range(n): K += [(round(k * T, 4), (0, 0, 0)), (round((k + 1) * T - .0008, 4), tuple(step))]
    return {kind: K + [(length, (0, 0, 0))], "ease": "linear"}
class Rig:
    """legs {자리: [엉덩이, 허벅지, 무릎, 발목]}(m). kind mammal = 엉덩이가 옆으로 벌어지고(X축) 허벅지·정강이가 앞뒤로, insect = 엉덩이가 수평으로 돌고(Z축) 나머지가 위아래로."""
    def __init__(s, legs, center, kind="mammal", foot=True): s.L = {k: [V(p) for p in v] for k, v in legs.items()}; s.c = V(center); s.kind = kind; s.foot = foot; s.over = 0
    def body(s, off, r): R = Euler([rad(v) for v in r]).to_matrix(); return s.c + V(off) - R @ s.c, R
    def solve(s, leg, pos, R, tgt, F):
        J = s.L[leg]; v = R.transposed() @ (V(tgt) - pos) - J[0]
        if s.kind == "mammal": d = J[1].y - J[0].y; z = -math.sqrt(max(1e-9, v.y ** 2 + v.z ** 2 - d * d)); R0 = Matrix.Rotation(math.atan2(v.z, v.y) - math.atan2(z, d), 3, "X"); u = X
        else: e = J[3] - J[0]; R0 = Matrix.Rotation((math.atan2(v.y, v.x) - math.atan2(e.y, e.x) + pi) % (2 * pi) - pi, 3, "Z"); u = V((e.x, e.y, 0)).normalized()
        n = Z.cross(u); q = J[0] + R0.transposed() @ v - J[1]; f = lambda w: V((w.dot(u), w.z)); a, b, g = f(J[2] - J[1]), f(J[3] - J[2]), f(q); l1, l2 = a.length, b.length; D = g.length; m = min(max(D, abs(l1 - l2) + 1e-4), (l1 + l2) * .9995); s.over = max(s.over, abs(D - m)); an = lambda w: math.atan2(w.x, w.y)
        rest = f(J[3] - J[1]); side = 1 if (an(a) - an(rest) + pi) % (2 * pi) - pi > 0 else -1; h1 = an(g) + side * math.acos(max(-1, min(1, (l1 * l1 + m * m - l2 * l2) / (2 * l1 * m)))); kn = V((sin(h1), cos(h1))) * l1; h2 = an(g * (m / D) - kn); t1 = h1 - an(a); t2 = h2 - an(b) - t1
        R1, R2 = Matrix.Rotation(t1, 3, n), Matrix.Rotation(t2, 3, n); return [R0, R1, R2] + ([(R @ R0 @ R1 @ R2).transposed() @ F] if s.foot else [])
    def clip(s, length, n, body, foot=None, loop=False, events=(), **extra):
        """body(t) → (옮김 3, 돌림 3), foot(자리, t) → 발목이 쉬는 자리에서 떨어진 (x, y, z[, 발끝 숙임 도])."""
        T = {}; prev = {}; foot = foot or (lambda k, t: (0, 0, 0))
        def put(p, kind, t, v): T.setdefault(p, dict(ease="linear")).setdefault(kind, []).append((round(t, 4), v))
        for i in range(n + 1):
            t = length * i / n; pos, R = s.body(*body(t)); put("HullBody", "pos", t, tuple(round(v, 5) for v in pos)); put("HullBody", "rot", t, eul(R))
            for k, J in s.L.items():
                d = [*foot(k, t), 0][:4]
                for j, M in enumerate(s.solve(k, pos, R, J[3] + V(d[:3]), rot(Y, d[3]))): p = f"Leg_{k}_{j + 1:02d}"; e = M.to_euler("XYZ", prev[p]) if p in prev else M.to_euler("XYZ"); prev[p] = e; put(p, "rot", t, tuple(round(math.degrees(v), 3) for v in e))
        if loop:
            for tr in T.values():
                for kind in ("pos", "rot"):
                    if kind in tr: tr[kind][-1] = (tr[kind][-1][0], tr[kind][0][1])
        return dict(length=length, loop=loop, tracks={**T, **extra}, events=list(events))
def gait(phase, speed, T, duty, lift, toe=0):
    """걸음: 발이 땅에 붙은 동안 몸 기준 뒤로 speed로 밀리고, 뜬 동안 앞으로 간다. 뜰 때와 닿을 때 속도도 이어진다. phase {자리: 0~1}."""
    S = speed * T * duty
    def f(k, t):
        u = (t / T + phase[k]) % 1
        if u < duty: return (S / 2 - S * u / duty, 0, 0, 0)
        w = (u - duty) / (1 - duty); m = -speed * T * (1 - duty); x = -S / 2 + S * (3 * w * w - 2 * w ** 3) + m * (w ** 3 - 2 * w * w + w) + m * (w ** 3 - w * w); z = lift * sin(pi * w) ** 2 * (1.25 - .5 * w); return (x, 0, z, toe * z / lift * (1 - w * 1.6))
    return f
def rams(motion, pairs, n=24):
    """유압 실린더: (몸통 부품, 봉 부품) 두 끝이 늘 마주 보게 돌림을 채운다. 다른 동작을 다 적은 뒤에 부른다."""
    O = bpy.data.objects; mk.pose(motion, None, 0); bpy.context.view_layer.update(); loc = lambda a, b: (O[a].parent.matrix_world.to_3x3().inverted() @ (O[b].matrix_world.translation - O[a].matrix_world.translation)).normalized(); R = {(a, b): loc(a, b) for p in pairs for a, b in (p, p[::-1])}
    for c, M in motion.items():
        K = {k: [] for k in R}; ts = [M["length"] * i / n for i in range(n + 1)]
        for t in ts:
            mk.pose(motion, c, t); bpy.context.view_layer.update()
            for (a, b), r0 in R.items(): K[a, b].append((round(t, 4), eul(r0.rotation_difference(loc(a, b)).to_matrix())))
        for (a, b), k in K.items(): M["tracks"][a] = dict(rot=k, ease="linear")
    mk.pose(motion, None, 0)
def check(name, motion, info, floor=True):
    """숫자 검사: 동작마다 가장 낮은 점, 걷는 동안 땅에 붙은 발의 미끄러짐(mm)."""
    O = bpy.data.objects; L = [o for o in O if o.type == "MESH"]; C = {o: np.array([v.co for v in o.data.vertices]) for o in L}; feet = info.get("_feet", [])
    for c, M in motion.items():
        n = 61; low = (9, "", 0); P = {f: [] for f in feet}
        for i in range(n):
            t = M["length"] * i / (n - 1); mk.pose(motion, c, t); bpy.context.view_layer.update()
            for o in L:
                W = np.array(o.matrix_world); q = C[o] @ W[:3, :3].T + W[:3, 3]; z = q[:, 2].min(); low = min(low, (z, o.name, t))
                if o.name in P: P[o.name].append((t, z, *q[C[o][:, 2] < C[o][:, 2].min() + .012 * max(1, info.get("_big", 1))].mean(0)[:2]))
        s = f"G 검사 {name}/{c}: 가장 낮은 점 {low[0] * 1000:.0f}mm({low[1]}, {low[2]:.2f}초)" if floor else f"G 검사 {name}/{c}"
        if c == "Walk" and feet:
            v = info["walkSpeed"]; slip = 0; on = []
            for f, q in P.items():
                run = []
                for t, z, x, y in q + [(9, 9, 0, 0)]:
                    if z < .0025: run.append((x + v * t, y))
                    else:
                        if len(run) > 2: r = np.array(run); slip = max(slip, np.ptp(r, 0).max()); on.append(len(run))
                        run = []
            s += f", 발 미끄러짐 최대 {slip * 1000:.1f}mm(닿은 구간 {len(on)}개)"
        print(s)
    mk.pose(motion, None, 0); bpy.context.view_layer.update()

# ---------- 마무리 ----------
CLAY = False
def clay(main, name, out, size):
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c, r, me = (sk.EMIT[m.name][0], .5, 0) if m.name in sk.EMIT else sk.PAL.get(m.name, ((20, 28, 32), .1, 0))[:3]; q = (*sk.lin(c), 1); b.inputs["Base Color"].default_value = q; b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
        if m.name in sk.EMIT: b.inputs["Emission Color"].default_value = q; b.inputs["Emission Strength"].default_value = 5
def done(name, parts, root, size, pivots, parent, points, move, motion, info, views, films, up=1):
    """finish → 기준점을 움직이는 부품에 매달기 → 동작 쓰기 → 검사 → 그림. up = 작은 것은 10배로 구워 무늬 크기를 맞춘다. motion은 함수(굽고 난 물체를 보고 만든다)."""
    out = f"{root}/{name}"; O = bpy.data.objects; pv = {o.name: pivots.get(o.name, (0, 0, 0)) for o in parts}
    if up != 1: [o.data.transform(Matrix.Scale(up, 4)) for o in parts]
    far = max(max(o.dimensions) for o in parts) * 1.2 * up; finish(name, parts, out, pivots={k: V(p) * up for k, p in pv.items()}, parent=parent, apart={o.name: (far * (k % 8), far * (k // 8), 0) for k, o in enumerate(parts) if k}, size=size or 1024, scale=1 / up, points={k: V(p) * up for k, p in points.items()}, wear=(.7, .55))
    for k, q in move.items(): e = O["P_" + k]; w = e.matrix_world.translation.copy(); e.parent = O[q]; e.matrix_parent_inverse.identity(); e.location = w - O[q].matrix_world.translation
    bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}.blend"); sk.pick([o for o in O if o.type in ("MESH", "EMPTY")]); bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
    redo(name, out, motion, info, views, films)
def crash(name, M):
    """떨어지는 Break를 땅에 맞춘다: 끝에는 무게중심을 받치는 면으로 주저앉히고(한 점으로 서지 않게), 도중에 땅을 뚫으면 들어 올린다. 짐(Cargo)도 따로 한다. 돌려주는 값 = 떠 있던 높이(hover)."""
    import bmesh, numpy as np
    from mathutils import Quaternion
    O = [o for o in bpy.data.objects if o.type == "MESH"]; tr = M["Break"]["tracks"]; L = M["Break"]["length"]; T = [round(L * i / 84, 4) for i in range(85)]; C, F = {}, {}
    for o in O: a = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", a); C[o.name] = a.reshape(-1, 3); o.data.calc_loop_triangles(); F[o.name] = np.array([t.vertices[:] for t in o.data.loop_triangles])
    def at(t): mk.pose(M, "Break", t); bpy.context.view_layer.update()
    def pts(o): m = np.array(o.matrix_world); return C[o.name] @ m[:3, :3].T + m[:3, 3]
    low = lambda G: min(float(pts(o)[:, 2].min()) for o in G); ss = lambda a, b, t: (lambda k: k * k * (3 - 2 * k))(min(1, max(0, (t - a) / (b - a))))
    def settle(G):
        """지금 자세에서 가장 조금 돌려 눕는 회전(세계 기준)과 그때 닿는 점의 수."""
        A = {o.name: pts(o) for o in G}; w, c = 0, np.zeros(3)
        for n, p in A.items(): t = p[F[n]]; a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1); w += a.sum(); c += (t.mean(1) * a[:, None]).sum(0)
        c = V(c / w); bm = bmesh.new(); [bm.verts.new(p) for p in np.unique(np.concatenate(list(A.values())).round(3), axis=0)]; bmesh.ops.convex_hull(bm, input=bm.verts[:]); best = None
        for f in bm.faces:
            f.normal_update(); n = f.normal.copy(); v = [k.co for k in f.verts]
            if f.calc_area() < 1e-9: continue
            if n.dot(c - v[0]) > 0: n.negate()
            h = c - n * n.dot(c - v[0]); s = [(b - a).cross(h - a).dot(n) for a, b in zip(v, v[1:] + v[:1])]
            if all(k >= -1e-9 for k in s) or all(k <= 1e-9 for k in s):                      # 무게중심이 이 면 안에 떨어진다
                g = n.angle(V((0, 0, -1)))
                if best is None or g < best[0]: best = (g, n)
        bm.free(); assert best, name + " 눕는 면이 없다"; return best[1].rotation_difference(V((0, 0, -1))), math.degrees(best[0])
    def fit(part, G, t0, te, floor):
        """part의 자취를 다시 쓴다. t0 = 처음 부딪힌 때, te = 멎는 때."""
        k = tr[part]; e = k.get("ease", "smooth"); P, Q = k["pos"], k["rot"]; o = bpy.data.objects[part]; at(L); D, g = settle(G); pos, rt = [], []
        old = [(mk.value(P, t, e, (0, 0, 0)), Euler([math.radians(v) for v in mk.value(Q, t, e, (0, 0, 0))])) for t in T]; pr = None
        for t, (p, r) in zip(T, old):
            at(t); B = o.parent.matrix_world.to_quaternion() if o.parent else Quaternion(); z = Quaternion().slerp(D, ss(t0, te + .25, t)); r = (B.inverted() @ z @ B @ r.to_quaternion()).to_euler("XYZ", pr or r); pr = r; rt.append((t, tuple(round(math.degrees(v), 3) for v in r))); pos.append((t, tuple(p)))
        tr[part] = dict(ease="linear", pos=pos, rot=rt); at(L); floor = low(G) if floor is None else floor; new = []
        for t, p in pos: at(t); d = low(G) - floor; d = max(0, -d) - max(0, d) * ss(t0, te, t); B = o.parent.matrix_world.to_3x3().inverted() if o.parent else Matrix.Identity(3); new.append((t, tuple(round(v, 5) for v in V(p) + B @ V((0, 0, d)))))
        tr[part]["pos"] = new; W = []
        for t in T: at(t); W.append((round((low(G) - floor) * 1000, 1), t))
        at(L); Z = np.concatenate([pts(o) for o in G]); Z = Z[Z[:, 2] < floor + .004]; print("G Break", name, part, f"눕히느라 돌린 각 {g:.0f}도, 땅에서 가장 낮은 점 {min(W)[0]}mm({min(W)[1]}초), 끝에 {W[-1][0]}mm, 닿은 넓이(m)", np.ptp(Z[:, :2], axis=0).round(2)); return floor
    P = tr["HullBody"]["pos"]; f = fit("HullBody", [o for o in O if o.name != "Cargo"], P[-4][0], P[-2][0], None)
    if "Cargo" in tr: P = tr["Cargo"]["pos"]; fit("Cargo", [bpy.data.objects["Cargo"]], P[-3][0], P[-1][0], f)
    mk.pose(M, None, 0); return round(-f, 3)
def redo(name, out, motion, info, views, films):
    """동작을 쓰고 검사하고 그린다. films = [(동작, 장수)]."""
    M = motion()
    if "hover" in info: info["hover"] = crash(name, M)
    mk.write(out, name, M, {k: v for k, v in info.items() if k[0] != "_"}); check(name, M, info, "hover" not in info)
    if views: preview(out, name, views, res=(1000, 800))
    for c, n in films:
        if c in M: mk.film(out, name, M, c, n, "front", (640, 520))
def cp(o, name):
    """방금 묶은 부품을 옆에서도 쓰려고 좌우로 뒤집어 복사한다."""
    c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c); c.data.transform(Matrix.Scale(-1, 4, Y)); c.data.flip_normals(); c.name = c.data.name = name; return c
S1 = (1, -1); LR = ((1, "L"), (-1, "R"))

# ==================== 드론 ====================
W2 = 2 * pi
def bobber(L, a, p, r, base=0, n=24, side=.4):
    """떠 있는 몸의 흔들림."""
    return {"pos": dense(L, lambda t: (0, a * side * sin(W2 * t / L), a * sin(W2 * t / L + 1)), n, "pos")["pos"], "rot": dense(L, lambda t: rot(Y, base + p * sin(W2 * t / L + .6)) @ rot(X, r * sin(W2 * t / L)), n)["rot"], "ease": "linear"}

def drone_scout():
    B = .004; D = [("FL", .17, .245), ("FR", .17, -.245), ("RL", -.17, .245), ("RR", -.17, -.245)]
    loft([(-.215, .034, .020, .010, 0, -.006), (-.17, .060, .036, .018), (-.02, .078, .046, .022), (.11, .064, .040, .020), (.205, .036, .020, .010, 0, -.010)], "dark", B, "x")
    loft([(-.19, .040, .012, .008, 0, .034), (-.15, .062, .020, .012, 0, .038), (-.02, .080, .026, .014, 0, .044), (.10, .066, .022, .012, 0, .036), (.225, .026, .008, .005, 0, .010)], "shell", B, "x"); loft([(-.13, .022, .010, .005, 0, .068), (-.05, .030, .012, .006, 0, .078), (.055, .020, .008, .004, 0, .064)], "paint2", .003, "x")
    for s in S1:
        slab((0, s * .070, .002), X * -s, Z, [(a * -s, b) for a, b in ((-.15, -.030), (.07, -.030), (.13, -.004), (.07, .022), (-.13, .022))], .016, "shell", B, bolts=.004, inset=.016); grille((-.06, s * .0875, -.004), X * -s, Z, .07, .024, 4, .006)
        cyl((-.19, s * .036, .03), (-.255, s * .058, .150), .0032, 8, r2=.0018, m="rubber"); cyl((-.186, s * .035, .022), (-.200, s * .040, .052), .008, 12, .002, m="gun")
    box((-.215, 0, -.004), (.05, .062, .046), .006, m="gun"); lamp((-.243, 0, .006), .034, .008, "EmitCoil", -X); lamp((-.243, 0, -.014), .010, .006, "EmitRed", -X); lamp((.207, 0, .016), .030, .006, "EmitWhite", V((1, 0, .2)))
    for n, x, y in D:                                                                      # 팔: 몸에서 통 안쪽 회전축까지, 밑에 착륙 다리
        s = 1 if y > 0 else -1; e = V((x, s * (abs(y) - .118), 0)); a = V((x * .62, s * .055, .006)); taper(a, e, [(0, .024, .016, .006), (.6, .020, .013, .005), (1, .024, .018, .006)], "dark", Z, .003); taper(a, e, [(.1, .010, .022, .006), (.8, .008, .017, .005)], "paint2", Z, .003); drum(e, Y, .021, .018, "gun", "dark", 20, .003)
        cyl(e + V((0, -s * .012, 0)), e + V((x * .10, s * .004, -.105)), .007, 10, r2=.005, m="gun"); ball(e + V((x * .10, s * .004, -.108)), .011, m="rubber")
    for s in S1: box((.150, s * .034, -.044), (.030, .010, .034), .003, m="gun")
    parts = [part("HullBody")]; pv, pa = {}, {}
    for n, x, y in D:
        duct((x, y, 0), .118, .062, turn=0); lamp((x + (.121 if x > 0 else -.121), y, .004), .022, .006, "EmitCoil" if x > 0 else "EmitRed", X if x > 0 else -X); parts.append(part("Nacelle_" + n)); rotor((x, y, .008), .097, 5, .10, 1 if x * y > 0 else -1); parts.append(part("Rotor_" + n)); pv["Nacelle_" + n] = pv["Rotor_" + n] = (x, y, 0); pa["Rotor_" + n] = "Nacelle_" + n
    c = V((.155, 0, -.066)); ball(c, .036, m="dark"); lathe(c, X, [(.030, -.020), (.038, -.020), (.039, .016), (.030, .020)], "shell", 28, 0); lens(c + X * .034, .021); lens(c + V((.026, .020, .016)), .006, m="EmitCoil"); box(c + V((.020, -.022, .014)), (.022, .010, .010), .002, m="gun"); [drum(c + Y * s * .034, Y, .014, .010, "gun", "dark", 16, .002) for s in S1]; parts.append(part("Head")); pv["Head"] = c
    def motion():
        R = lambda L, r: {f"Rotor_{n}": spin(L, r if x * y > 0 else -r) for n, x, y in D}; tilt = lambda L, f, n=24: {f"Nacelle_{k}": dense(L, lambda t, x=x, y=y: rot(Y, f(t, x, y)[0]) @ rot(X, f(t, x, y)[1]), n) for k, x, y in D}; w = W2
        fly = lambda t, x, y: (24 + 3 * sin(w * t / 1.5 + x * 9), 5 * sin(w * t / 1.5) * (1 if y > 0 else -1)); idle = lambda t, x, y: (3.5 * sin(w * t / 4 + x * 8) + 2 * sin(w * t / 2 + y * 9), 3 * sin(w * t / 4 + y * 7)); yaw = [(0, 0), (.5, -34), (1.1, -30), (1.9, 38), (2.4, 34), (3.2, 0)]
        use = lambda t, x, y: ((8 if y > 0 else -8) * (val(yaw, t + .1)[0] - val(yaw, t - .1)[0]) / 16, 0)
        return dict(Idle=dict(length=4, loop=True, tracks=dict(R(4, 24), HullBody=bobber(4, .022, 1.6, 1.8), Head=dict(rot=[(0, (0, 0, 0)), (.7, (0, 14, 32)), (1.6, (0, 14, 32)), (2.3, (0, 6, -26)), (3.2, (0, 6, -26)), (4, (0, 0, 0))]), **tilt(4, idle))),
            Fly=dict(length=1.5, loop=True, tracks=dict(R(1.5, 15), HullBody=bobber(1.5, .008, 1.5, 2.5, 13, 16), Head=dict(rot=[(0, (0, -11, 0)), (.75, (0, -14, 0)), (1.5, (0, -11, 0))]), **tilt(1.5, fly))),
            Use=dict(length=3.2, loop=False, tracks=dict(R(3.2, 21), HullBody=dict(rot=[(a, (0, 0, v * .45)) for a, v in yaw], pos=[(0, (0, 0, 0)), (.5, (0, 0, .05)), (2.6, (0, 0, .05)), (3.2, (0, 0, 0))]), Head=dict(rot=[(0, (0, 0, 0)), (.35, (0, 36, -40)), (.9, (0, 20, -46)), (1.7, (0, 38, 40)), (2.2, (0, 18, 46)), (2.5, (0, 24, 40)), (3.2, (0, 0, 0))]), **tilt(3.2, use)), events=[(.4, "beep"), (1.1, "flash"), (2.3, "flash"), (2.9, "beep")]),
            Break=dict(length=2.2, loop=False, tracks={"HullBody": dict(pos=[(0, (0, 0, 0)), (.18, (.03, -.05, .05)), (.5, (.10, -.12, .0)), (1.0, (.28, -.26, -1.10)), (1.16, (.33, -.29, -1.02)), (1.32, (.37, -.31, -1.10)), (2.2, (.37, -.31, -1.10))], rot=[(0, (0, 0, 0)), (.18, (22, -8, -10)), (.5, (38, 10, -70)), (1.0, (14, 12, -200)), (1.16, (22, 4, -225)), (1.32, (17, 7, -236)), (2.2, (17, 7, -236))]), "Head": dict(rot=[(0, (0, 0, 0)), (.4, (0, -30, 30)), (1.0, (0, 20, 10)), (1.2, (0, 52, -18)), (1.4, (0, 40, -14))]),
                **{f"Rotor_{n}": dict(rot=[(0, (0, 0, 0)), (1.0, (0, 0, v)), (1.9, (0, 0, v * 1.18))]) for n, v in (("FL", 2600), ("FR", -300), ("RL", -2300), ("RR", 2500))}, "Nacelle_FR": dict(rot=[(0, (0, 0, 0)), (.15, (0, 50, 0)), (1.0, (0, 62, 0)), (1.16, (0, 88, 0)), (1.4, (0, 78, 0))]), "Nacelle_RL": dict(rot=[(0, (0, 0, 0)), (1.0, (0, -14, 0)), (1.2, (0, -34, 0)), (1.4, (0, -28, 0))])}, events=[(.1, "spark"), (.5, "steam"), (1.0, "thud"), (1.3, "spark")]))
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Sensor=c + X * .05, Fx=(.17, -.245, .05)), move=dict(Sensor="Head", Fx="Nacelle_FR"), motion=motion, info=dict(hover=1.2), size=2048, up=8)

def drone_cargo():
    D = [("FL", .46, .66), ("FR", .46, -.66), ("RL", -.46, .66), ("RR", -.46, -.66)]
    # 등뼈와 가운데 승강탑
    loft([(-.72, .10, .07, .03), (-.62, .15, .11, .04), (.62, .15, .11, .04), (.74, .10, .07, .03)], "dark", .012, "x"); o = loft([(.06, .24, .21, .07), (.17, .24, .21, .07), (.34, .17, .16, .05), (.40, .13, .12, .04)], "shell", .012); cut(o, [cyl((0, 0, .3), (0, 0, .5), .085, 24)]); cyl((0, 0, .2), (0, 0, .385), .084, 24, m="rubber"); [bt((x, s * .15, .335), V((0, s, .8)), .010) for x in (-.10, .10) for s in S1]
    for s in S1:                                                                          # 등뼈 위 기운 판: 앞은 감지기, 뒤는 전지
        loft(sorted([(s * .27, .16, .06, .03, 0, .10), (s * .42, .17, .07, .035, 0, .10), (s * .60, .15, .055, .03, 0, .09), (s * .77, .08, .03, .015, 0, .055)]), "shell" if s > 0 else "paint2", .010, "x"); box((s * .55, 0, -.12), (.26, .20, .05), .012, m="gun")
        for x in (.46, -.46):                                                               # 가로 보와 죔쇠, 착륙 다리
            taper((x, 0, .02), (x, s * .315, .02), [(0, .075, .055, .02), (.55, .07, .05, .02), (1, .055, .045, .015)], "dark", X, .010); taper((x, s * .10, .035), (x, s * .315, .03), [(0, .088, .055, .025), (.8, .070, .050, .02), (1, .05, .04, .015)], "paint2", X, .010); drum((x, s * .32, .02), Y, .058, .05, "gun", "dark", 24, .008); bt((x, s * .20, .085), Z, .012)
            k = V((x + (.05 if x > 0 else -.05), s * .27, 0)); q = k + V((.06 if x > 0 else -.06, s * .09, -.86)); taper(k, q, [(0, .030, .045, .012), (.45, .022, .030, .010), (1, .016, .020, .006)], "gun", Y, .006); taper(k + (q - k) * .12, q, [(0, .036, .030, .012, .02), (.42, .028, .022, .010, .018)], "shell", Y, .006); box(q, (.15, .09, .035), .010, m="rubber")
        hose([(.30, s * .16, .06), (.40, s * .24, .12), (.46, s * .30, .07)], .012)
    grille((-.78, 0, .05), -Y, Z, .12, .05, 4, .012); lamp((.775, .05, .055), .045, .020); lamp((.775, -.05, .055), .045, .020); lens((.735, 0, -.005), .034); lamp((-.745, 0, -.03), .10, .014, "EmitRed", -X); lamp((0, .173, .27), .10, .016, "EmitCoil", V((0, 1, .5))); lamp((0, -.173, .27), .10, .016, "EmitCoil", V((0, -1, .5))); [box((x, s * .152, .0), (.10, .012, .05), .003, m="hazard") for x in (-.25, .25) for s in S1]
    parts = [part("HullBody")]; pv, pa = {}, {}
    for n, x, y in D:
        duct((x, y, .02), .33, .17, turn=0); lamp((x, y + (.345 if y > 0 else -.345), .03), .07, .018, "EmitCoil" if x > 0 else "EmitRed", Y if y > 0 else -Y); parts.append(part("Nacelle_" + n)); rotor((x, y, .04), .275, 6, .11, 1 if x * y > 0 else -1); parts.append(part("Rotor_" + n)); pv["Nacelle_" + n] = pv["Rotor_" + n] = (x, y, .02); pa["Rotor_" + n] = "Nacelle_" + n
    cyl((0, 0, -.42), (0, 0, .36), .064, 24, .006, m="gun"); [cyl((0, 0, z), (0, 0, z + .03), .071, 24, .005, m="dark") for z in (-.42, -.30)]; parts.append(part("Mast")); pv["Mast"] = (0, 0, 0)
    # 집게 틀: 넓은 판, 양옆에 두 손가락씩
    cyl((0, 0, -.40), (0, 0, .30), .046, 20, m="steel"); loft([(-.455, .30, .20, .05), (-.40, .30, .20, .05), (-.36, .14, .12, .04)], "dark", .010); box((0, 0, -.425), (.20, .54, .050), .012, m="gun"); [box((x, 0, -.462), (.10, .30, .016), .004, m="rubber") for x in (-.2, .2)]
    for s in S1: cyl((-.27, s * .275, -.425), (.27, s * .275, -.425), .026, 16, .004, m="steel"); box((s * .305, 0, -.425), (.02, .14, .03), .004, m="hazard"); [box((x, s * .235, -.42), (.05, .08, .07), .010, m="dark") for x in (-.09, .09)]
    lamp((.312, .12, -.425), .04, .018); lamp((.312, -.12, -.425), .04, .018); parts.append(part("Hoist")); pv["Hoist"] = (0, 0, -.42); pa["Hoist"] = "Mast"
    for s, n in LR:
        for x in (-.19, .19):
            slab((x, 0, 0), Y * s, Z, [(.235, -.40), (.30, -.375), (.365, -.42), (.385, -.60), (.370, -.80), (.305, -.905), (.215, -.905), (.215, -.880), (.285, -.865), (.325, -.78), (.332, -.60), (.31, -.47), (.25, -.455)], .075, "dark", .008, True); slab((x, 0, 0), Y * s, Z, [(.352, -.43), (.385, -.44), (.415, -.60), (.398, -.76), (.352, -.83), (.36, -.76), (.372, -.60)], .10, "shell", .008, True); drum((x, s * .275, -.425), X, .046, .095, "gun", "dark", 20, .006); [box((x, s * .328, z), (.06, .016, .05), .004, m="rubber") for z in (-.56, -.64, -.72)]
        cyl((-.19, s * .365, -.70), (.19, s * .365, -.70), .020, 14, m="steel"); parts.append(part("Claw_" + n)); pv["Claw_" + n] = (0, s * .275, -.425); pa["Claw_" + n] = "Hoist"
    # 짐: 모서리 보호대를 댄 화물 상자
    c = V((0, 0, -.67)); box(c, (.70, .56, .36), .03, m="paint"); [box(c + V((x * .335, y * .265, 0)), (.07, .07, .40), .014, m="dark") for x in S1 for y in S1]; [box(c + V((0, y * .283, z * .10)), (.40, .012, .10), .006, m="paint2") for y in S1 for z in S1]; [box(c + V((x * .19, 0, .185)), (.10, .50, .016), .005, m="dark") for x in S1]; [box(c + V((x * .352, 0, 0)), (.014, .30, .20), .008, m="shell") for x in S1]; lamp(c + V((.362, 0, .05)), .10, .018, "EmitCoil"); box(c + V((.364, 0, -.05)), (.008, .16, .03), .002, m="hazard"); parts.append(part("Cargo")); pv["Cargo"] = c
    def motion():
        w = W2; R = lambda L, r: {f"Rotor_{n}": spin(L, r if x * y > 0 else -r) for n, x, y in D}; tl = lambda L, f, n=20: {f"Nacelle_{k}": dense(L, lambda t, x=x, y=y: rot(Y, f(t, x, y)), n) for k, x, y in D}; sw = lambda t: rot(Y, .9 * sin(w * t / 5 - .5)) @ rot(X, .72 * sin(w * t / 5 - .9))
        J = [(0, 0), (.5, 0), (1.7, -1), (1.85, -.97), (2.0, -1), (2.9, -1), (4.2, 0), (4.4, -.02), (4.6, 0)]; H = lambda k: [(t, (0, 0, v * k)) for t, v in J]
        return dict(Idle=dict(length=5, loop=True, tracks=dict(R(5, 20), HullBody=bobber(5, .035, .8, 1.0), Hoist=dense(5, sw, 20), Cargo=dict(ease="linear", rot=dense(5, sw, 20)["rot"], pos=dense(5, lambda t: sw(t) @ V((0, 0, -.25)) + V((0, 0, .25)), 20, "pos")["pos"]), **tl(5, lambda t, x, y: 3 * sin(w * t / 5 + x * 4 + y * 2)))),
            Fly=dict(length=2, loop=True, tracks=dict(R(2, 11), HullBody=bobber(2, .02, .8, 1.0, 9), **tl(2, lambda t, x, y: 20 + 2 * sin(w * t / 2 + x * 4)))),
            Use=dict(length=4.6, loop=False, tracks=dict(R(4.6, 20), HullBody=dict(pos=[(0, (0, 0, 0)), (1.7, (0, 0, -.03)), (2.35, (0, 0, -.02)), (2.8, (0, 0, .07)), (4.6, (0, 0, 0))]), Mast=dict(pos=H(.24)), Hoist=dict(pos=H(.30)), Claw_L=dict(rot=[(0, (0, 0, 0)), (2.1, (0, 0, 0)), (2.7, (46, 0, 0)), (2.85, (42, 0, 0)), (3.6, (42, 0, 0)), (4.3, (0, 0, 0))]), Claw_R=dict(rot=[(0, (0, 0, 0)), (2.15, (0, 0, 0)), (2.75, (-46, 0, 0)), (2.9, (-42, 0, 0)), (3.7, (-42, 0, 0)), (4.4, (0, 0, 0))]),
                Cargo=dict(pos=[(t, (0, 0, v * .54)) for t, v in J[:5]] + [(2.35, (0, 0, -.55)), (2.8, (0, 0, -.64)), (4.6, (0, 0, -.57))])), events=[(.4, "beep"), (1.7, "thud"), (2.15, "beep"), (2.3, "thud"), (4.4, "thud")]),
            Break=dict(length=2.8, loop=False, tracks={"HullBody": dict(pos=[(0, (0, 0, 0)), (.3, (0, .04, .03)), (.8, (.05, .10, -.10)), (1.35, (.12, .20, -1.12)), (1.55, (.13, .21, -1.05)), (1.75, (.14, .22, -1.15)), (2.8, (.14, .22, -1.15))], rot=[(0, (0, 0, 0)), (.3, (-9, 3, 2)), (.8, (-15, 8, 10)), (1.35, (-10, 5, 20)), (1.55, (-19, 9, 22)), (1.75, (-17, 8, 23)), (2.8, (-17, 8, 23))]),
                "Mast": dict(pos=[(0, (0, 0, 0)), (1.3, (0, 0, 0)), (1.45, (0, 0, .13)), (1.7, (0, 0, .12))]), "Hoist": dict(pos=[(0, (0, 0, 0)), (1.3, (0, 0, 0)), (1.45, (0, 0, .16)), (1.7, (0, 0, .15))]), "Cargo": dict(pos=[(0, (0, 0, 0)), (.35, (0, 0, 0)), (.95, (.05, -.05, -.92)), (1.1, (.1, -.12, -.60)), (1.4, (.55, -.75, -.10)), (1.7, (.62, -.86, -.215)), (2.0, (.62, -.86, -.218))], rot=[(0, (0, 0, 0)), (.35, (0, 0, 0)), (.95, (20, -8, -10)), (1.4, (60, -10, -30)), (1.7, (108, -6, -36)), (2.0, (106, -6, -36))]), "Claw_L": dict(rot=[(0, (0, 0, 0)), (.3, (0, 0, 0)), (.6, (50, 0, 0)), (1.35, (40, 0, 0)), (1.6, (66, 0, 0))]), "Claw_R": dict(rot=[(0, (0, 0, 0)), (.25, (0, 0, 0)), (.5, (-55, 0, 0)), (1.35, (-44, 0, 0)), (1.6, (-72, 0, 0))]),
                **{f"Rotor_{n}": dict(rot=[(0, (0, 0, 0)), (1.35, (0, 0, v)), (2.6, (0, 0, v * 1.15))]) for n, v in (("FL", 400), ("FR", -2300), ("RL", -1700), ("RR", 2400))}, "Nacelle_FL": dict(rot=[(0, (0, 0, 0)), (.3, (0, 24, 0)), (1.35, (0, 30, 0)), (1.6, (0, 58, 0)), (1.8, (0, 52, 0))])}, events=[(.1, "spark"), (.3, "steam"), (.95, "thud"), (1.35, "thud"), (1.8, "spark")]))
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Grab=(0, 0, -.49), Out=(0, 0, -1.4), Fx=(.46, .66, .10)), move=dict(Grab="Hoist", Fx="Nacelle_FL"), motion=motion, info=dict(hover=2.0), size=2048, up=4)

def drone_combat():
    N = [("F", .50, 1), ("R", -.50, -1)]
    # 길고 좁은 틀: 앞뒤로 통 두 개를 품고, 가운데가 두꺼운 장갑 몸통
    for s in S1:
        slab((0, s * .305, 0), X * -s, Z, [(a * -s, b) for a, b in ((-.80, -.045), (-.20, -.105), (.20, -.105), (.82, -.045), (.90, .0), (.80, .045), (-.80, .045), (-.86, 0))], .045, "dark", .010, True)
        for x0, x1 in ((-.80, -.24), (.26, .80)): slab((0, s * .335, .01), X * -s, Z - Y * s * .30, [(a * -s, b) for a, b in cham(x0, x1, -.075, .085, .035)], .022, "shell", .008, bolts=.009, inset=.035)
        slab((0, s * .325, -.01), X * -s, Z, [(a * -s, b) for a, b in ((-.21, -.11), (.23, -.11), (.23, .04), (.16, .12), (-.16, .12), (-.21, .04))], .035, "paint2", .010, bolts=.011, inset=.04); lamp((-.55, s * .370, .025), .08, .012, "EmitCoil", V((0, s, .3)))
    prism([(-.33, -.04), (.33, -.04), (.33, .035), (.24, .07), (-.24, .07), (-.33, .035)], .80, .90, "dark", .01); slab((.90, 0, 0), Y, Z - X * .55, [(-.30, -.06), (.30, -.06), (.34, 0), (.24, .10), (-.24, .10), (-.34, 0)], .035, "shell", .012, bolts=.011, inset=.05); lamp((.935, .17, .0), .08, .016, "EmitWhite", V((1, 0, .4))); lamp((.935, -.17, .0), .08, .016, "EmitWhite", V((1, 0, .4)))
    prism([(-.30, -.05), (.30, -.05), (.30, .04), (.20, .06), (-.20, .06), (-.30, .04)], -.88, -.79, "dark", .01); slab((0, 0, 0), X, Z, [(-.93, -.02), (-.80, .04), (-.86, .25), (-.97, .30), (-1.0, .27)], .035, "shell", .008, True); lamp((-.885, .15, 0), .10, .018, "EmitRed", -X); lamp((-.885, -.15, 0), .10, .018, "EmitRed", -X)
    loft([(-.24, .27, .10, .05), (-.17, .29, .14, .06), (.17, .29, .14, .06), (.24, .27, .10, .05)], "dark", .012, "x"); loft([(.09, .20, .27, .06), (.17, .19, .24, .06), (.235, .12, .15, .05)], "shell", .014)
    for s in S1:                                                                          # 총을 매단 짧은 날개와 급탄통
        taper((0, s * .30, -.02), (0, s * .475, -.05), [(0, .11, .060, .025), (1, .070, .045, .02)], "gun", X, .008); taper((0, s * .32, .02), (0, s * .45, -.01), [(0, .125, .035, .015), (1, .085, .028, .012)], "shell", X, .008)
    cyl((-.06, -.17, -.17), (-.06, .17, -.17), .095, 28, .012, m="gun"); [cyl((-.06, s * .10, -.17), (-.06, s * .135, -.17), .104, 28, .006, m="dark") for s in S1]; box((-.06, 0, -.11), (.14, .30, .08), .012, m="dark")
    for s in S1: hose([(-.06, s * .16, -.19), (-.05, s * .30, -.22), (-.10, s * .46, -.20), (-.12, s * .545, -.11)], .022)
    parts = [part("HullBody")]; pv, pa = {}, {}
    for n, x, d in N:
        duct((x, 0, 0), .262, .15, "paint2", 44, 4, 45); [cyl((x, s * .25, 0), (x, s * .30, 0), .032, 18, .004, m="steel") for s in S1]; parts.append(part("Nacelle_" + n)); rotor((x, 0, .018), .218, 6, .11, d); parts.append(part("Rotor_" + n)); pv["Nacelle_" + n] = pv["Rotor_" + n] = (x, 0, 0); pa["Rotor_" + n] = "Nacelle_" + n
    cyl((0, 0, .225), (0, 0, .262), .085, 24, .006, m="gun"); loft([(.255, .10, .10, .035, 0, 0), (.30, .115, .125, .04, .005, 0), (.355, .075, .085, .03, -.015, 0)], "shell", .010); slab((.098, 0, .305), Y, Z, rect(.17, .045, .012), .022, "rubber", .003); [lens((.120, y, .305), r) for y, r in ((.045, .017), (-.012, .013))]; lens((.120, -.055, .305), .009, m="EmitRed"); cyl((-.07, .06, .33), (-.10, .06, .47), .004, 8, m="rubber"); parts.append(part("Head")); pv["Head"] = (0, 0, .25)
    for s, n in LR:                                                                       # 가우스 기관포 두 문
        y = s * .55; loft([(-.27, .045, .055, .02, y, -.05), (-.20, .065, .085, .025, y, -.05), (.10, .065, .085, .025, y, -.05), (.24, .045, .055, .02, y, -.045)], "dark", .008, "x"); slab((0, y + s * .062, -.045), X * -s, Z, [(a * -s, b) for a, b in ((-.19, -.055), (.08, -.055), (.19, -.01), (.10, .055), (-.15, .055))], .022, "shell", .008, bolts=.009, inset=.03); loft([(-.16, .045, .020, .012, y, .045), (.12, .050, .022, .012, y, .045), (.30, .028, .014, .008, y, .015)], "shell", .006, "x")
        drum((0, y - s * .068, -.05), Y, .062, .03, "gun", "dark", 22, .006); lathe((.23, y, -.045), X, [(.032, 0), (.052, 0), (.052, .05), (.032, .05)], "gun", 24); parts.append(part("Gun_" + n)); pv["Gun_" + n] = (0, s * .48, -.05)
        cyl((.18, y, -.045), (.70, y, -.045), .021, 20, m="gun"); [cyl((x, y, -.045), (x + .035, y, -.045), .037, 22, .004, m="dark") for x in (.30, .355, .41, .465)]; cyl((.29, y, -.045), (.50, y, -.045), .028, 20, m="EmitCoil"); lathe((.66, y, -.045), X, [(.013, 0), (.036, 0), (.036, .075), (.026, .085), (.013, .085)], "dark", 20); cyl((.66, y, -.045), (.705, y, -.045), .014, 16, m="rubber"); cyl((.18, y, -.092), (.40, y, -.092), .010, 10, m="steel"); parts.append(part("Barrel_" + n)); pv["Barrel_" + n] = (.18, y, -.045); pa["Barrel_" + n] = "Gun_" + n
    def motion():
        w = W2; R = lambda L, r: dict(Rotor_F=spin(L, r), Rotor_R=spin(L, -r)); tl = lambda L, f, n=20: {f"Nacelle_{k}": dense(L, lambda t, x=x: rot(Y, f(t, x)), n) for k, x, _ in N}
        shots = [.35 + .16 * k for k in range(6)]; F = lambda o: [(0, (0, 0, 0))] + [q for t in shots[o::2] for q in ((t, (0, 0, 0)), (t + .03, (-.075, 0, 0)), (t + .22, (0, 0, 0)))]
        kick = dense(1.8, lambda t: rot(Y, 3 * val([(0, 0), (.3, 1), (1.4, 1), (1.8, 0)], t)[0] - sum(1.1 * max(0, 1 - abs(t - q - .04) / .08) for q in shots)), 60); push = dense(1.8, lambda t: (-.035 * val([(0, 0), (.35, 0), (1.25, 1), (1.8, 0)], t)[0] - sum(.012 * max(0, 1 - abs(t - q - .04) / .07) for q in shots), 0, 0), 60, "pos")
        nod = lambda g: dict(rot=[(0, (0, 0, 0)), (.5 + g, (0, 18, 0)), (.75 + g, (0, 15, 0)), (1.2 + g, (0, 16, 0)), (1.6 + g, (0, -13, 0)), (1.8 + g, (0, -10, 0)), (2.5, (0, 0, 0))])
        return dict(Idle=dict(length=4, loop=True, tracks=dict(R(4, 24), HullBody=bobber(4, .02, 1.2, 2.2, 0, 24, 1), Head=dict(rot=[(0, (0, 0, 0)), (.5, (0, 0, 40)), (1.5, (0, 0, 40)), (2.2, (0, 0, -48)), (3.2, (0, 0, -48)), (4, (0, 0, 0))]), Gun_L=dict(rot=[(0, (0, 0, 0)), (1, (0, 5, 0)), (2, (0, 2, 0)), (3, (0, 6, 0)), (4, (0, 0, 0))]), Gun_R=dict(rot=[(0, (0, 0, 0)), (1.3, (0, 2, 0)), (2.4, (0, 6, 0)), (4, (0, 0, 0))]), **tl(4, lambda t, x: 4 * sin(w * t / 4 + x * 3)))),
            Fly=dict(length=1.5, loop=True, tracks=dict(R(1.5, 13), HullBody=bobber(1.5, .010, 1, 2, 11, 16, 1), Gun_L=dict(rot=[(0, (0, -8, 0)), (.75, (0, -10, 0)), (1.5, (0, -8, 0))]), Gun_R=dict(rot=[(0, (0, -8, 0)), (.75, (0, -10, 0)), (1.5, (0, -8, 0))]), Head=dict(rot=[(0, (0, -10, 0)), (1.5, (0, -10, 0))]), **tl(1.5, lambda t, x: 22 + 2 * sin(w * t / 1.5 + x * 3)))),
            Use=dict(length=2.5, loop=False, tracks=dict(R(2.5, 17), Gun_L=nod(0), Gun_R=nod(.08), Head=dict(rot=[(0, (0, 0, 0)), (.4, (0, 10, 24)), (1.1, (0, 10, 24)), (1.6, (0, -6, -20)), (2.5, (0, 0, 0))])), events=[(.1, "beep"), (.5, "thud"), (1.6, "thud")]),
            Fire=dict(length=1.8, loop=False, tracks=dict(R(1.8, 14), HullBody=dict(rot=kick["rot"], pos=push["pos"], ease="linear"), Barrel_L=dict(pos=F(0)), Barrel_R=dict(pos=F(1)), **tl(1.8, lambda t, x: 7 * val([(0, 0), (.4, 1), (1.3, 1), (1.8, 0)], t)[0])), events=[(t, "flash") for t in shots] + [(1.5, "steam")]),
            Break=dict(length=2.5, loop=False, tracks={"HullBody": dict(pos=[(0, (0, 0, 0)), (.15, (-.06, 0, .06)), (.55, (.05, 0, .02)), (1.1, (.45, .06, -1.22)), (1.27, (.56, .07, -1.14)), (1.45, (.62, .08, -1.20)), (2.5, (.62, .08, -1.20))], rot=[(0, (0, 0, 0)), (.15, (4, -13, 3)), (.55, (-10, 22, -8)), (1.1, (-15, 15, -20)), (1.27, (-3, -3, -24)), (1.45, (-7, 3, -26)), (2.5, (-7, 3, -26))]), "Gun_L": dict(rot=[(0, (0, 0, 0)), (1.1, (0, -8, 0)), (1.3, (0, 20, 0)), (1.5, (0, 14, 0))]), "Gun_R": dict(rot=[(0, (0, 0, 0)), (1.1, (0, 4, 0)), (1.25, (0, -24, 0)), (1.5, (0, -16, 0))]), "Head": dict(rot=[(0, (0, 0, 0)), (.5, (0, 0, 70)), (1.2, (0, 8, 96)), (1.4, (0, 5, 88))]),
                "Nacelle_F": dict(rot=[(0, (0, 0, 0)), (.2, (0, -20, 0)), (1.1, (0, -26, 0)), (1.35, (0, 6, 0))]), "Rotor_F": dict(rot=[(0, (0, 0, 0)), (.6, (0, 0, 700)), (1.5, (0, 0, 860))]), "Rotor_R": dict(rot=[(0, (0, 0, 0)), (1.1, (0, 0, -3000)), (2.4, (0, 0, -3700))])}, events=[(.1, "spark"), (.15, "flash"), (.5, "steam"), (1.1, "thud"), (1.6, "spark")]))
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(MuzzleL=(.75, .55, -.045), MuzzleR=(.75, -.55, -.045), Sensor=(.14, 0, .305), Fx=(.5, 0, .10)), move=dict(MuzzleL="Barrel_L", MuzzleR="Barrel_R", Sensor="Head", Fx="Nacelle_F"), motion=motion, info=dict(hover=1.4), size=2048, up=4)

def drone_repair():
    A = [("A", 0), ("B", 120), ("C", 240)]; n = 48
    # 도넛 몸통: 가운데로 바람이 지나고, 둘레에 세 조각 장갑
    lathe((0, 0, 0), Z, [(.235, -.09), (.33, -.105), (.375, -.06), (.375, .035), (.33, .075), (.255, .085), (.232, .05)], "dark", n); d3 = lambda a, r, z: V((r * cos(rad(a)), r * sin(rad(a)), z))
    for k in range(3):
        a0 = 60 + 120 * k; bm = bmesh.new(); P = [(.262, .092), (.335, .086), (.392, .040), (.392, -.035), (.372, -.035), (.372, .030), (.328, .068), (.262, .074)]; R = [[bm.verts.new(d3(a0 - 50 + 100 * j / 14, r, z)) for r, z in P] for j in range(15)]
        for a, b in zip(R, R[1:]): [bm.faces.new((a[j], a[(j + 1) % 8], b[(j + 1) % 8], b[j])) for j in range(8)]
        bm.faces.new(R[0]); bm.faces.new(R[-1]); _mesh(bm, .005, "shell")
        [bt(d3(a0 + e, .392, .0), d3(a0 + e, 1, 0), .007) for e in (-44, -15, 15, 44)]; slab(d3(a0, .390, .004), Z.cross(d3(a0, 1, 0)), Z, rect(.13, .045, .012), .012, "paint2", .004); lamp(d3(a0, .408, .004), .07, .010, "EmitCoil", d3(a0, 1, 0))
        d0 = d3(120 * k, 1, 0); t = Z.cross(d0); slab(d0 * .335 + Z * .01, t, Z, rect(.13, .15, .03), .075, "gun", .008); slab(d0 * .408, t, Z, rect(.10, .10, .02), .012, "dark", .004)
        for e in S1: slab(d0 * .345 + t * e * .042 - Z * .10, d0, Z, [(-.045, .05), (.045, .05), (.035, -.045), (-.025, -.045)], .018, "gun", .004, True)
    for z in (-.075, .060): [slab(Z * z, d3(30 + 60 * k, 1, 0), Z, [(.03, -.012), (.245, -.010), (.245, .010), (.03, .012)], .012, "gun", .002, True) for k in range(6)]
    lathe((0, 0, .068), Z, [(.150, -.004), (.160, -.004), (.160, .006), (.150, .006)], "gun", 36); cyl((0, 0, -.115), (0, 0, -.06), .055, 24, .008, m="dark"); cyl((0, 0, -.122), (0, 0, -.112), .034, 20, m="EmitCoil"); cyl((0, 0, .055), (0, 0, .092), .050, 24, .010, m="shell"); lens((.424, .022, .028), .017); lens((.424, -.026, .028), .010, m="EmitWhite"); [cyl((-.30, s * .12, .07), (-.33, s * .13, .20), .0035, 8, m="rubber") for s in S1]
    parts = [part("HullBody")]; pv, pa = {}, {}
    for nm, z, d in (("Rotor_T", .026, 1), ("Rotor_B", -.032, -1)): rotor((0, 0, z), .222, 7, .055, d); parts.append(part(nm)); pv[nm] = (0, 0, z)
    G = {}
    for nm, a in A:
        d = d3(a, 1, 0); t = Z.cross(d); p0, p1, p2 = (d * r + Z * z for r, z in ((.345, -.135), (.475, -.315), (.395, -.530)))
        drum(p0, t, .036, .058, "dark", "gun", 22, .005); sleeve2(p0, p1, .026, .026, t, "shell", "gun", .005, (.16, .84)); cyl(p0 + d * .034 - Z * .012, p1 + d * .022 + Z * .03, .007, 10, m="steel"); parts.append(part(f"Arm_{nm}_01")); drum(p1, t, .031, .060, "dark", "gun", 22, .005); sleeve2(p1, p2, .021, .022, t, "paint2", "gun", .004, (.18, .80)); hose([p1 + t * .034, p1 + t * .045 - Z * .07 - d * .02, p2 + t * .032 + Z * .04], .006); parts.append(part(f"Arm_{nm}_02")); drum(p2, t, .024, .050, "dark", "gun", 20, .004)
        u = (p2 - p1).normalized(); f = u.cross(t); e = p2 + u * .13; G[nm] = (t, u, p2)
        if nm == "A": cyl(p2 + u * .015, p2 + u * .075, .017, 18, .003, m="gun"); cyl(p2 + u * .07, e, .013, 16, r2=.007, m="copper"); cyl(e - u * .004, e + u * .014, .0035, 10, r2=.0015, m="EmitCoil"); hose([p2 + f * .02, p2 + f * .035 + u * .035, p2 + f * .012 + u * .07], .005); lamp(p2 - f * .022 + u * .045, .014, .010, "EmitWhite", u)
        elif nm == "B": cyl(p2 + u * .015, p2 + u * .05, .022, 18, .004, m="gun"); [slab(p2 + f * s * .012 + u * .045, u, f * s, [(0, 0), (.035, .022), (.085, .012), (.085, .002), (.040, .008), (0, -.008)], .022, "dark", .003, True) for s in S1]
        else: cyl(p2 + u * .012, p2 + u * .06, .023, 20, .004, m="shell"); cyl(p2 + u * .058, p2 + u * .085, .015, 16, .002, m="steel"); cyl(p2 + u * .08, e, .007, 6, m="steel"); cyl(p2 + u * .035, p2 + u * .041, .0238, 20, m="hazard")
        parts.append(part(f"Arm_{nm}_03")); [pv.__setitem__(f"Arm_{nm}_0{j + 1}", q) for j, q in enumerate((p0, p1, p2))]; pa[f"Arm_{nm}_02"] = f"Arm_{nm}_01"; pa[f"Arm_{nm}_03"] = f"Arm_{nm}_02"
    tip = G["A"][2] + G["A"][1] * .15
    def motion():
        w = W2; R = lambda L, r: dict(Rotor_T=spin(L, r), Rotor_B=spin(L, -r)); ph = dict(A=0, B=2.1, C=4.2)
        # 팔의 각도(어깨, 팔꿈치, 손목, 어깨 옆돌림): +면 바깥·위로 들린다
        def arms(L, f, n): return {f"Arm_{k}_0{j + 1}": dense(L, lambda t, k=k, j=j: (rot(Z, f(k, t)[3]) if j == 0 else Matrix.Identity(3)) @ rot(G[k][0], -f(k, t)[j]), n) for k, _ in A for j in range(3)}
        idle = lambda k, t: (4 * sin(w * t / 4 + ph[k]), 6 * sin(w * t / 4 + ph[k] - .7), 9 * sin(w * t / 4 + ph[k] - 1.3), 0)
        fly = lambda k, t: ((-34 if k == "A" else -8) + 2 * sin(w * t + ph[k]), (-46 if k == "A" else -34) + 3 * sin(w * t + ph[k]), -10, 0)
        U = dict(A=[(0, (0, 0, 0)), (.9, (62, 38, 8)), (1.05, (58, 34, 4)), (1.5, (54, 24, -8)), (3.3, (56, 28, -4)), (4.2, (0, 0, 0))], B=[(0, (0, 0, 0)), (.25, (0, 0, 0)), (1.1, (66, 44, 0)), (1.25, (62, 40, -4)), (3.2, (62, 38, -6)), (4.1, (0, 0, 0))], C=[(0, (0, 0, 0)), (.4, (0, 0, 0)), (1.3, (64, 40, 6)), (1.45, (60, 36, 0)), (3.1, (60, 38, 0)), (4.0, (0, 0, 0))]); yw = dict(A=0, B=-62, C=62)
        def use(k, t): v = val(U[k], t); on = val([(0, 0), (1.3, 0), (1.6, 1), (3.0, 1), (3.3, 0)], t)[0]; q = val([(0, 0), (.3, 0), (1.3, 1), (3.1, 1), (4.0, 0)], t)[0]; j = on * (2.5 * sin(t * 9) if k == "A" else 2 * sin(t * 5 + ph[k])); return (v[0] + j, v[1] - j * 1.4, v[2] + (on * 4 * sin(t * 17) if k == "A" else 0), yw[k] * q)
        def brk(k, t): b, c = 8 * (k == "B"), 10 * (k == "C"); v = val([(0, (0, 0, 0)), (.3, (18, 20, 10)), (.95, (30, 34, 0)), (1.15, (58 + b, 24 + c, -20)), (1.35, (54 + b, 20 + c, -16)), (2.3, (54 + b, 20 + c, -16))], t); return (v[0], v[1], v[2], val([(0, 0), (.95, 0), (1.2, 16 if k != "C" else -20)], t)[0])
        return dict(Idle=dict(length=4, loop=True, tracks=dict(R(4, 24), HullBody=bobber(4, .022, 1.5, 1.5), **arms(4, idle, 20))), Fly=dict(length=1, loop=True, tracks=dict(R(1, 9), HullBody=bobber(1, .006, .8, .8, 15, 14), **arms(1, fly, 12))),
            Use=dict(length=4.2, loop=False, tracks=dict(R(4.2, 26), HullBody=dict(pos=[(0, (0, 0, 0)), (1.2, (.03, 0, .02)), (3.2, (.03, 0, .01)), (4.2, (0, 0, 0))], rot=[(0, (0, 0, 0)), (1.2, (0, 7, 0)), (3.2, (0, 6, 0)), (4.2, (0, 0, 0))]), **arms(4.2, use, 84)), events=[(.1, "beep")] + [(round(1.7 + .22 * k, 2), "spark") for k in range(7)] + [(3.4, "steam")]),
            Break=dict(length=2.3, loop=False, tracks=dict(HullBody=dict(pos=[(0, (0, 0, 0)), (.2, (.02, .03, .05)), (.45, (.03, .05, .02)), (.95, (.12, .12, -1.05)), (1.12, (.15, .14, -1.00)), (1.3, (.17, .15, -1.07)), (2.3, (.17, .15, -1.07))], rot=[(0, (0, 0, 0)), (.2, (10, 8, 20)), (.45, (-14, 14, 60)), (.95, (-10, 8, 130)), (1.12, (4, -8, 146)), (1.3, (2, -5, 152)), (2.3, (2, -5, 152))]), Rotor_T=dict(rot=[(0, (0, 0, 0)), (.3, (0, 0, 500)), (1.2, (0, 0, 640))]), Rotor_B=dict(rot=[(0, (0, 0, 0)), (.95, (0, 0, -2600)), (2.1, (0, 0, -3200))]), **arms(2.3, brk, 46)), events=[(.05, "spark"), (.4, "steam"), (.95, "thud"), (1.4, "spark")]))
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Tool=tip, Fx=tip, Sensor=(.45, 0, .03)), move=dict(Tool="Arm_A_03", Fx="Arm_A_03"), motion=motion, info=dict(hover=1.2), size=2048, up=6)

# ==================== 걷는 것 ====================
def mirror(parts, pv, pa, names, L="L", R="R"):
    """왼쪽 부품들을 오른쪽으로 뒤집어 복사한다. 이름 속 _L(또는 _FL, _RL)을 바꾼다."""
    out = []
    for o in [o for o in parts if o.name in names]:
        import re; sw = lambda k: re.sub(r"_L(?=_|$)", "_R", re.sub(r"_([FMR])L(?=_|$)", r"_\1R", k))
        n = sw(o.name); out.append(cp(o, n)); p = V(pv[o.name]); pv[n] = V((p.x, -p.y, p.z)); q = pa.get(o.name); pa.update({n: sw(q)} if q else {})
    return out
def legset(J):
    """왼쪽 관절 자리에서 오른쪽 것까지."""
    out = {}
    for k, v in J.items(): out[k] = [V(p) for p in v]; out[k.replace("L", "R") if len(k) == 1 else k[0] + "R"] = [V((p[0], -p[1], p[2])) for p in v]
    return out
body = lambda P, Q: (lambda t: (val(P, t), val(Q, t)))

def bot_mule():
    J = dict(FL=[(.58, .20, .98), (.58, .34, .98), (.36, .34, .56), (.60, .34, .075)], RL=[(-.58, .20, .98), (-.58, .34, .98), (-.36, .34, .56), (-.60, .34, .075)]); pv, pa = {}, {}
    # 몸통: 낮고 긴 차대, 배 밑 전지, 네 귀퉁이의 구동기 받침
    loft([(-.80, .11, .07, .03, 0, 1.00), (-.70, .16, .12, .04, 0, .99), (.70, .16, .12, .04, 0, .99), (.84, .12, .08, .03, 0, 1.02)], "dark", .014, "x"); loft([(-.34, .13, .06, .03, 0, .86), (-.28, .17, .09, .04, 0, .85), (.28, .17, .09, .04, 0, .85), (.34, .13, .06, .03, 0, .86)], "gun", .012, "x")
    for s in S1:
        slab((0, s * .165, .99), X * -s, Z, [(a * -s, b) for a, b in ((-.40, -.11), (.40, -.11), (.46, -.02), (.40, .12), (-.40, .12), (-.46, -.02))], .05, "shell", .014, bolts=.014, inset=.05); grille((-.12, s * .217, .99), X * -s, Z, .30, .11, 5, .016); lamp((.20, s * .222, 1.01), .09, .018, "EmitCoil", Y * s); lamp((0, s * .175, .85), .30, .014, "EmitCoil", Y * s)
        for x in (-.58, .58): slab((x, s * .165, .98), X * -s, Z, rect(.25, .25, .06), .05, "gun", .010)
        hose([(.42, s * .19, .90), (.36, s * .26, .84), (.18, s * .24, .82), (.10, s * .17, .84)], .016); hose([(-.42, s * .19, .90), (-.36, s * .26, .84), (-.18, s * .24, .82), (-.10, s * .17, .84)], .016)
    # 짐칸
    box((0, 0, 1.165), (1.40, .62, .05), .012, m="dark"); [box((x, 0, 1.197), (.075, .60, .016), .003, m="gun") for x in np.linspace(-.62, .62, 11)]; [box((x, 0, 1.125), (.10, .50, .05), .01, m="gun") for x in (-.62, 0, .62)]
    for s in S1: box((0, s * .325, 1.19), (1.42, .035, .06), .008, m="shell"); [cyl((x, s * .345, 1.215), (x + .10, s * .345, 1.215), .018, 12, m="steel") for x in (-.55, -.05, .45)]
    slab((.735, 0, 1.18), Y, Z - X * .18, [(-.35, 0), (.35, 0), (.35, .16), (.24, .30), (-.24, .30), (-.35, .16)], .045, "shell", .014, bolts=.013, inset=.05); slab((-.70, 0, 1.18), -Y, Z, [(-.33, 0), (.33, 0), (.33, .10), (.26, .15), (-.26, .15), (-.33, .10)], .035, "dark", .01); lamp((-.812, .07, 1.01), .06, .02, "EmitRed", -X); lamp((-.812, -.07, 1.01), .06, .02, "EmitRed", -X); [box((-.745, s * .24, 1.23), (.014, .10, .035), .004, m="hazard") for s in S1]
    for s in S1: bar((.80, s * .20, 1.00), (.80, s * .20, 1.16), .014) if False else hose([(.80, s * .10, .94), (.90, s * .12, .93), (.93, s * .16, 1.02), (.88, s * .18, 1.14), (.77, s * .18, 1.17)], .014, "steel")
    parts = [part("HullBody")]
    # 앞 감지기: 넓고 낮은 눈썹 모양
    c = V((.90, 0, 1.03)); cyl(c - Y * .06, c + Y * .06, .045, 20, .006, m="gun"); loft([(.89, .10, .035, .015, 0, 1.04), (.94, .145, .048, .02, 0, 1.035), (1.00, .13, .040, .018, 0, 1.03)], "shell", .010, "x"); slab((.995, 0, 1.028), Y, Z, rect(.22, .050, .012), .012, "rubber", .003); [lens((1.012, y, 1.028), r) for y, r in ((.065, .019), (.015, .013))]; lamp((1.012, -.055, 1.028), .055, .022); parts.append(part("Head")); pv["Head"] = c
    for s, n in LR:                                                                       # 바깥으로 눕는 옆 울타리
        y = s * .345; [box((x, y, 1.36), (.045, .028, .30), .006, m="gun") for x in (-.60, -.20, .20, .60)]; [box((0, y + s * .012, z), (1.34, .018, .055), .006, m="shell") for z in (1.31, 1.40)]; cyl((-.66, y, 1.51), (.66, y, 1.51), .019, 14, m="steel"); parts.append(part("Rack_" + n)); pv["Rack_" + n] = (0, y, 1.215)
    box((.40, .0, 1.355), (.46, .56, .29), .022, m="paint2"); [box((.40 + x, 0, 1.36), (.05, .585, .31), .008, m="dark") for x in (-.14, .14)]; box((.40, 0, 1.51), (.26, .16, .012), .003, m="gun")
    for y in (-.15, .15): cyl((-.02, y, 1.215), (-.02, y, 1.60), .115, 24, .025, m="shell"); cyl((-.02, y, 1.60), (-.02, y, 1.65), .045, 16, .006, m="steel"); [cyl((-.02, y, z), (-.02, y, z + .03), .119, 24, .004, m="dark") for z in (1.27, 1.50)]
    box((-.42, .02, 1.30), (.44, .54, .18), .018, m="dark"); box((-.42, .02, 1.31), (.38, .56, .08), .008, m="paint"); cyl((-.42, -.26, 1.465), (-.42, .29, 1.465), .078, 20, .02, m="fabric"); [cyl((-.42, y, 1.465), (-.42, y + .03, 1.465), .083, 20, .004, m="rubber") for y in (-.16, .15)]
    parts.append(part("Cargo")); pv["Cargo"] = (0, 0, 1.21); L = []
    for k, (j0, j1, kn, an) in ((k, [V(p) for p in v]) for k, v in J.items()):
        d = 1 if k[0] == "F" else -1; o = V((0, .055, 0)); q = V((0, .02, 0))
        drum(j0 + V((0, .02, 0)), X, .105, .25, "dark", "gun", 28, .012); taper(j0, j1 + V((0, -.02, 0)), [(0, .10, .10, .03), (1, .085, .10, .03)], "gun", X, .010); drum(j1 - q * 1.5, Y, .138, .09, "shell", "dark", 32, .014); L.append(part(f"Leg_{k}_01"))
        drum(j1 + o, Y, .122, .085, "dark", "gun", 32, .012); taper(j1 + o, kn + o, [(0, .038, .095, .03), (.45, .040, .078, .03), (1, .034, .055, .02)], "dark", Y, .010); taper(j1 + o * 1.25, kn + o * 1.25, [(.20, .040, .075, .03), (.36, .052, .098, .035), (.70, .046, .076, .03), (.86, .034, .048, .02)], "shell", Y, .012); bt(j1.lerp(kn, .5) + o * 1.25 + Y * .050, Y, .013); drum(kn + q, Y, .068, .15, "gun", "dark", 24, .010); L.append(part(f"Leg_{k}_02"))
        ax = (an - kn).normalized(); f = ax.cross(Y); taper(kn - ax * .02, an - ax * .02, [(0, .030, .058, .02), (.3, .028, .044, .018), (1, .022, .028, .012)], "dark", Y, .008); taper(kn, an, [(.10, .036, .030, .015, f.x * 0 + .035 * d), (.22, .044, .042, .018, .040 * d), (.55, .038, .034, .016, .030 * d), (.72, .026, .020, .01, .022 * d)], "paint2", Y, .010); cyl(kn.lerp(an, .30) - f * .045 * d, kn.lerp(an, .92) - f * .030 * d, .013, 12, m="steel"); cyl(kn.lerp(an, .12) - f * .052 * d, kn.lerp(an, .50) - f * .040 * d, .022, 14, .004, m="gun"); ball(an, .040, m="gun"); L.append(part(f"Leg_{k}_03"))
        loft([(0, .085, .070, .030, an.x, an.y), (.028, .092, .076, .032, an.x, an.y)], "rubber", .006); loft([(.026, .080, .066, .028, an.x, an.y), (.060, .050, .046, .018, an.x, an.y), (.085, .034, .034, .012, an.x, an.y)], "gun", .006); L.append(part(f"Leg_{k}_04"))
        for i, p in enumerate((j0, j1, kn, an)): n = f"Leg_{k}_0{i + 1}"; pv[n] = p; pa.update({n: f"Leg_{k}_0{i}"} if i else {})
    parts += L; parts += mirror(L, pv, pa, [o.name for o in L]); LG = legset(J)
    def motion():
        w = W2; r = Rig(LG, (0, 0, .98)); v, T = 1.0, .92; g = gait(dict(FL=0, RR=.03, FR=.5, RL=.53), v, T, .6, .11, 0); slow = lambda t: ((.012 * sin(w * t / 4), .015 * sin(w * t / 4 + 1), -.012 + .010 * sin(w * t / 2)), (.7 * sin(w * t / 4 + .6), .5 * sin(w * t / 2), 1.0 * sin(w * t / 4)))
        kP = [(0, (0, 0, 0)), (.5, (0, 0, .015)), (1.35, (0, 0, -.45)), (1.5, (0, 0, -.43)), (1.65, (0, 0, -.44)), (3.6, (0, 0, -.44)), (4.6, (0, 0, .02)), (4.85, (0, 0, -.01)), (5, (0, 0, 0))]; kQ = [(0, (0, 0, 0)), (.9, (0, 4, 0)), (1.4, (0, -1, 0)), (1.65, (0, 0, 0)), (3.6, (0, 0, 0)), (4.0, (0, -4, 0)), (4.6, (0, 1, 0)), (5, (0, 0, 0))]
        dP = [(0, (0, 0, -.72)), (.5, (0, 0, -.72)), (.7, (0, 0, -.69)), (.8, (0, 0, -.70)), (1.7, (.02, 0, -.20)), (2.3, (0, 0, .025)), (2.5, (0, 0, -.015)), (2.7, (0, 0, .004)), (2.9, (0, 0, 0))]; dQ = [(0, (0, 0, 0)), (.75, (0, 0, 0)), (1.25, (1.5, -9, 0)), (1.8, (-1.5, 4, 0)), (2.3, (0, -1.2, 0)), (2.9, (0, 0, 0))]
        bP = [(0, (0, 0, 0)), (.2, (-.04, .02, .02)), (.55, (.05, .02, -.12)), (1.0, (.10, .06, -.56)), (1.15, (.11, .06, -.53)), (1.35, (.11, .07, -.58)), (2.4, (.11, .07, -.585))]; bQ = [(0, (0, 0, 0)), (.2, (4, -4, 0)), (.55, (-5, 10, 4)), (1.0, (-10, 7, 7)), (1.15, (-6, 3, 8)), (1.35, (-9, 6, 8)), (2.4, (-9.5, 6, 8))]
        def bf(k, t): u = val([(0, 0), (.3, 0), (1.0, 1), (1.3, 1)], t)[0]; return dict(FL=(.16, .20, 0), FR=(.05, -.26, 0), RL=(-.12, .20, 0), RR=(-.04, -.28, 0))[k][0] * u, dict(FL=.20, FR=-.26, RL=.20, RR=-.28)[k] * u, 0
        rk = lambda s, a: dict(rot=[(0, (0, 0, 0)), (1.6 + a, (0, 0, 0)), (2.2 + a, (s * -128, 0, 0)), (2.35 + a, (s * -118, 0, 0)), (2.5 + a, (s * -124, 0, 0)), (3.0, (s * -124, 0, 0)), (3.6 + a, (0, 0, 0))])
        M = dict(Idle=r.clip(4, 24, slow, None, True, [], Head=dict(rot=[(0, (0, 0, 0)), (.6, (0, 4, 24)), (1.6, (0, 4, 24)), (2.2, (0, -3, -20)), (3.2, (0, -3, -20)), (4, (0, 0, 0))])),
            Walk=r.clip(T, 28, lambda t: ((0, .014 * sin(w * t / T + .6), -.030 + .012 * cos(2 * w * t / T + .6)), (1.4 * sin(w * t / T + .4), .9 * sin(2 * w * t / T), 1.2 * sin(w * t / T))), g, True, [(.02, "thud"), (.48, "thud")], Head=dict(rot=[(0, (0, 0, 0)), (T / 4, (0, 1.5, 0)), (T / 2, (0, 0, 0)), (T * .75, (0, 1.5, 0)), (T, (0, 0, 0))]), Cargo=dict(rot=[(0, (0, 0, 0)), (T * .25, (.5, 0, 0)), (T * .75, (-.5, 0, 0)), (T, (0, 0, 0))])),
            Use=r.clip(5, 60, body(kP, kQ), None, False, [(.1, "beep"), (1.4, "thud"), (1.65, "beep"), (2.25, "thud"), (3.65, "thud"), (4.9, "beep")], Rack_L=rk(1, 0), Rack_R=rk(-1, .12), Head=dict(rot=[(0, (0, 0, 0)), (1.2, (0, -12, 0)), (3.8, (0, -12, 0)), (4.8, (0, 0, 0))])),
            Open=dict(length=.9, loop=False, tracks=dict(Rack_L=dict(rot=[(0, (0, 0, 0)), (.55, (-128, 0, 0)), (.7, (-118, 0, 0)), (.85, (-124, 0, 0))]), Rack_R=dict(rot=[(0, (0, 0, 0)), (.08, (0, 0, 0)), (.62, (128, 0, 0)), (.76, (118, 0, 0)), (.9, (124, 0, 0))])), events=[(.55, "thud"), (.62, "thud")]),
            Deploy=r.clip(2.9, 48, body(dP, dQ), None, False, [(.05, "beep"), (.6, "steam"), (2.3, "thud")], Head=dict(rot=[(0, (0, 40, 0)), (.35, (0, 40, 0)), (.7, (0, -8, 0)), (1.0, (0, 0, 0)), (1.8, (0, 0, 18)), (2.4, (0, 0, -8)), (2.9, (0, 0, 0))])),
            Break=r.clip(2.4, 48, body(bP, bQ), bf, False, [(.05, "spark"), (.2, "flash"), (1.0, "thud"), (1.4, "steam"), (1.8, "spark")], Head=dict(rot=[(0, (0, 0, 0)), (.3, (0, -14, 20)), (1.0, (0, 10, 5)), (1.2, (0, 34, -6)), (1.4, (0, 27, -5))]), Rack_L=dict(rot=[(0, (0, 0, 0)), (.9, (0, 0, 0)), (1.25, (-70, 0, 0)), (1.4, (-62, 0, 0))]), Cargo=dict(rot=[(0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.15, (0, 0, 2.5))])))
        print("G 다리 닿지 못한 거리(mm)", round(r.over * 1000, 1)); return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Use=(0, .95, 0), Cargo=(0, 0, 1.22), Sensor=(1.03, 0, 1.03), Fx=(.2, 0, 1.0)), move=dict(Sensor="Head"), motion=motion, info=dict(walkSpeed=1.0, _feet=[f"Leg_{k}_04" for k in ("FL", "FR", "RL", "RR")]), size=4096, up=2)

def bot_crawler():
    J = {}; pv, pa = {}, {}; B = .003
    for k, x, a in (("FL", .135, 38), ("ML", 0, 92), ("RL", -.135, 146)): u = V((cos(rad(a)), sin(rad(a)), 0)); j0 = V((x, .066, .118)); j1 = j0 + u * .034 + Z * .004; J[k] = [j0, j1, j1 + u * .056 + Z * .058, j1 + u * .118 - Z * (j1.z - .010)]
    # 마디진 등딱지 세 장과 낮은 배
    loft([(-.215, .038, .020, .010, 0, .115), (-.18, .058, .034, .016, 0, .116), (.15, .058, .034, .016, 0, .116), (.20, .036, .022, .010, 0, .120)], "dark", B, "x")
    for x0, x1, h, m in ((.055, .205, .000, "shell"), (-.075, .070, .005, "paint2"), (-.205, -.060, .001, "shell")): loft([(x0, .066, .012, .008, 0, .152 + h), (x0 + .02, .072, .017, .010, 0, .156 + h), (x1 - .03, .068, .015, .009, 0, .152 + h), (x1, .050, .008, .006, 0, .143 + h)], m, B, "x"); [bt((x0 + .028, s * .052, .172 + h), Z, .0035) for s in S1]
    box((-.004, 0, .181), (.060, .026, .008), .002, m="gun"); lamp((-.004, 0, .186), .040, .007, "EmitCoil", V((.01, 0, 1)))
    for s in S1: slab((0, s * .0585, .112), X * -s, Z, rect(.30, .026, .008), .004, "gun", .001); lamp((-.216, s * .022, .118), .012, .006, "EmitRed", -X); [slab((x, s * .050, .118), X * -s, Z, rect(.050, .050, .014), .020, "gun", B) for x in (-.135, 0, .135)]
    for s in S1: slab((0, s * .046, 0), X, Z, [(-.19, .10), (-.19, .150), (-.225, .172), (-.262, .165), (-.262, .135), (-.225, .10)], .007, "gun", .002, True)            # 전선 감개
    cyl((-.232, -.041, .140), (-.232, .041, .140), .018, 16, m="steel"); cyl((-.232, -.036, .140), (-.232, .036, .140), .032, 26, m="orange"); [cyl((-.232, s * .037, .140), (-.232, s * .042, .140), .040, 26, .001, m="dark") for s in S1]; [ring((-.232, y, .140), Y, .032, .0032, 26, "orange") for y in np.linspace(-.028, .028, 5)]; hose([(-.232, .01, .108), (-.262, .012, .100), (-.282, .012, .108), (-.296, .012, .128)], .0035, "orange")
    parts = [part("HullBody")]; a, b = V((.190, 0, .146)), V((.262, 0, .222))
    drum(a, Y, .017, .046, "gun", "dark", 18, .002); taper(a, b, [(0, .013, .012, .004), (1, .010, .010, .003)], "dark", Y, .002); taper(a, b, [(.18, .016, .010, .004, .007), (.8, .012, .008, .003, .006)], "shell", Y, .002); hose([a + V((-.01, .016, .01)), a + V((.012, .02, .045)), b + V((-.02, .014, .0))], .003); parts.append(part("Neck")); pv["Neck"] = a
    drum(b, Y, .013, .034, "gun", "dark", 16, .002); loft([(.250, .020, .016, .006, 0, .226), (.272, .034, .026, .009, 0, .228), (.306, .030, .023, .008, 0, .226)], "shell", B, "x"); lens((.309, .010, .228), .013); [lamp((.309, -.016, z), .014, .010) for z in (.236, .219)]; slab((.262, 0, .250), X, Y, rect(.030, .030, .006), .004, "gun", .001); parts.append(part("Head")); pv["Head"] = b; pa["Head"] = "Neck"; L = []
    for k, (j0, j1, kn, an) in J.items():
        u = (an - j0); u.z = 0; u.normalize(); t = Z.cross(u)
        cyl(j0 - Z * .020, j0 + Z * .020, .017, 18, .002, m="dark"); cyl(j0 + Z * .018, j0 + Z * .024, .011, 14, m="gun"); taper(j0, j1, [(0, .012, .013, .004), (1, .012, .012, .004)], "gun", t, .002); L.append(part(f"Leg_{k}_01"))
        drum(j1, t, .0145, .036, "dark", "gun", 18, .002); taper(j1, kn, [(0, .009, .012, .004), (1, .008, .009, .003)], "dark", t, .002); taper(j1, kn, [(.18, .013, .013, .005, -.002), (.4, .0155, .016, .006, -.003), (.85, .011, .010, .004, -.002)], "shell", t, .002); L.append(part(f"Leg_{k}_02"))
        drum(kn, t, .0115, .030, "dark", "gun", 16, .0015); taper(kn, an, [(0, .009, .012, .004), (.35, .0085, .0105, .004), (.93, .0055, .0055, .002)], "dark", t, .0015); taper(kn, an, [(.10, .009, .007, .003, -.007), (.24, .011, .009, .004, -.008), (.55, .007, .005, .002, -.005)], "paint2", t, .0015); ball(an, .010, m="rubber"); L.append(part(f"Leg_{k}_03"))
        for i, p in enumerate((j0, j1, kn)): n = f"Leg_{k}_0{i + 1}"; pv[n] = p; pa.update({n: f"Leg_{k}_0{i}"} if i else {})
    parts += L; parts += mirror(L, pv, pa, [o.name for o in L]); LG = legset(J)
    def motion():
        w = W2; r = Rig(LG, (0, 0, .12), "insect", False); v, T = .24, .56; tri = dict(FL=0, MR=0, RL=0, FR=.5, ML=.5, RR=.5); g = gait(tri, v, T, .54, .034); out = {k: (j[3] - j[0]) * V((1, 1, 0)) if False else V((j[3].x - j[0].x, j[3].y - j[0].y, 0)).normalized() for k, j in LG.items()}
        uP = [(0, (0, 0, 0)), (.7, (-.012, 0, .010)), (1.0, (-.012, 0, .006)), (3.2, (-.012, 0, .008)), (4, (0, 0, 0))]; uQ = [(0, (0, 0, 0)), (.7, (0, -13, 0)), (1.0, (0, -11, 0)), (1.7, (0, -11, 7)), (2.6, (0, -11, -8)), (3.2, (0, -11, 0)), (4, (0, 0, 0))]
        tap = lambda k, t: (0, 0, 0) if k != "FL" else (.045 * val([(0, 0), (1.0, 0), (1.25, 1), (2.5, 1), (2.8, 0)], t)[0], 0, .05 * val([(0, 0), (1.0, 0), (1.2, 1), (1.4, .55), (1.55, .9), (1.75, .5), (2.4, .9), (2.85, 0)], t)[0])
        dP = [(0, (0, 0, -.068)), (.4, (0, 0, -.068)), (1.1, (0, 0, .008)), (1.25, (0, 0, -.004)), (1.4, (0, 0, 0)), (1.9, (0, 0, 0))]
        def df(k, t): i = ["FL", "MR", "RL", "FR", "ML", "RR"].index(k); s = val([(0, 0), (.08 + .05 * i, 0), (.36 + .05 * i, 1)], t)[0]; return (*(out[k] * .008 * (1 - s))[:2], .012 * (1 - s) + .02 * sin(pi * s))
        bP = [(0, (0, 0, 0)), (.12, (0, 0, .015)), (.55, (.01, .01, -.067)), (.65, (.01, .012, -.055)), (.78, (.01, .012, -.066)), (1.8, (.01, .012, -.066))]; bQ = [(0, (0, 0, 0)), (.12, (6, -6, 8)), (.55, (-3, 3, 14)), (.65, (4, -3, 16)), (.78, (2, 1, 16)), (1.8, (2, 1, 16))]
        def bf(k, t): s = val([(0, 0), (.15, 0), (.55, 1)], t)[0]; c = val([(0, 0), (.8, 0), (1.5, 1)], t)[0] * (k in ("FR", "ML", "RR")); return (*(out[k] * (.035 * s - .040 * c))[:2], .070 * c)
        M = dict(Idle=r.clip(3, 20, lambda t: ((.002 * sin(w * t / 3), .002 * cos(w * t / 3) - .002, .003 * sin(w * t / 1.5)), (1.0 * sin(w * t / 3), .8 * sin(w * t / 1.5), 0)), None, True, [], Neck=dict(rot=[(0, (0, 0, 0)), (.5, (0, 8, 22)), (1.2, (0, 8, 22)), (1.7, (0, -5, -24)), (2.4, (0, -5, -24)), (3, (0, 0, 0))]), Head=dict(rot=[(0, (0, 0, 0)), (.6, (0, -8, 10)), (1.3, (0, 5, 10)), (1.8, (0, 8, -10)), (3, (0, 0, 0))])),
            Walk=r.clip(T, 28, lambda t: ((0, .002 * sin(w * t / T), .002 * cos(2 * w * t / T)), (1.6 * sin(w * t / T), .8 * sin(2 * w * t / T), 1.5 * sin(w * t / T + 1))), g, True, [(.02, "thud"), (.30, "thud")], Neck=dict(rot=[(0, (0, 3, 0)), (T / 2, (0, 6, 0)), (T, (0, 3, 0))]), Head=dict(rot=[(0, (0, -3, 3)), (T / 2, (0, -5, -3)), (T, (0, -3, 3))])),
            Use=r.clip(4, 56, body(uP, uQ), tap, False, [(.1, "beep"), (.9, "flash"), (1.38, "thud"), (1.75, "thud"), (3.3, "beep")], Neck=dict(rot=[(0, (0, 0, 0)), (.8, (0, 34, 0)), (.95, (0, 30, 0)), (1.6, (0, 38, 24)), (2.6, (0, 26, -26)), (3.2, (0, 30, 0)), (4, (0, 0, 0))]), Head=dict(rot=[(0, (0, 0, 0)), (.9, (0, -20, 0)), (1.5, (0, -6, 20)), (2.0, (0, -34, 6)), (2.7, (0, 4, -22)), (3.2, (0, -20, 0)), (4, (0, 0, 0))])),
            Deploy=r.clip(1.9, 38, body(dP, [(0, (0, 0, 0)), (.5, (0, 0, 0)), (.8, (0, -5, 0)), (1.2, (0, 1.5, 0)), (1.5, (0, 0, 0))]), df, False, [(.05, "beep"), (.5, "thud"), (1.8, "beep")], Neck=dict(rot=[(0, (0, 52, 0)), (.9, (0, 52, 0)), (1.4, (0, -10, 0)), (1.6, (0, 3, 0)), (1.75, (0, 0, 0))]), Head=dict(rot=[(0, (0, -46, 0)), (1.0, (0, -46, 0)), (1.55, (0, 8, 0)), (1.8, (0, 0, 0))])),
            Break=r.clip(1.8, 44, body(bP, bQ), bf, False, [(.02, "spark"), (.55, "thud"), (.9, "steam"), (1.2, "spark")], Neck=dict(rot=[(0, (0, 0, 0)), (.12, (0, -20, 0)), (.6, (0, 40, 14)), (.75, (0, 30, 18)), (.9, (0, 34, 18))]), Head=dict(rot=[(0, (0, 0, 0)), (.6, (0, -10, 0)), (.8, (0, 24, 10)), (1.0, (0, 18, 10))])))
        print("G 다리 닿지 못한 거리(mm)", round(r.over * 1000, 1)); return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Sensor=(.32, 0, .228), Fx=(0, 0, .19)), move=dict(Sensor="Head"), motion=motion, info=dict(walkSpeed=.24, _feet=[f"Leg_{k}_03" for k in LG]), size=2048, up=8)

def biped_gait(J, v, T, duty, lift, toe): return gait(dict(L=0, R=.5), v, T, duty, lift, toe)

def bot_sentry():
    J = dict(L=[(0, .14, 1.12), (0, .26, 1.12), (.16, .26, .66), (-.06, .26, .16)]); pv, pa = {}, {}
    loft([(.96, .10, .10, .04), (1.04, .17, .13, .05), (1.20, .18, .17, .06), (1.26, .15, .15, .05)], "dark", .012); slab((.165, 0, 1.12), Y, Z - X * .15, [(-.10, .10), (-.13, .02), (-.07, -.20), (.07, -.20), (.13, .02), (.10, .10)], .045, "shell", .014, bolts=.012, inset=.04); slab((-.175, 0, 1.12), -Y, Z + X * .10, [(-.12, .09), (-.12, -.10), (.12, -.10), (.12, .09)], .04, "paint2", .012, bolts=.012, inset=.04); cyl((0, 0, 1.24), (0, 0, 1.29), .15, 32, .008, m="gun")
    parts = [part("HullBody")]
    # 윗몸: 목 없는 두꺼운 가슴, 앞으로 숙인 등딱지, 등에 동력통
    loft([(1.28, .16, .18, .06, -.02, 0), (1.42, .21, .27, .08, -.01, 0), (1.62, .27, .40, .10, .02, 0), (1.92, .28, .44, .12, .01, 0), (2.10, .20, .34, .10, -.05, 0)], "dark", .016)
    for s in S1:
        slab((.285, s * .215, 1.76), Y, Z - X * .10, [(a * s, b) for a, b in ((-.18, -.12), (-.08, -.23), (.12, -.17), (.20, .02), (.17, .17), (-.18, .17))][::s], .075, "shell", .020, bolts=.015, inset=.05); slab((.222, s * .13, 1.44), Y, Z + X * -.35, [(a * s, b) for a, b in ((-.11, .09), (-.11, -.10), (.04, -.10), (.13, .03), (.13, .09))][::-s], .05, "paint2", .012, bolts=.011, inset=.035)
        loft([(1.36, .10, .05, .02, -.02, s * .265), (1.60, .15, .05, .03, 0, s * .395), (1.70, .14, .04, .02, 0, s * .43)], "shell", .012); hose([(-.14, s * .16, 1.20), (-.26, s * .22, 1.24), (-.30, s * .20, 1.42), (-.26, s * .14, 1.52)], .022)
    box((.355, 0, 1.68), (.03, .05, .22), .006, m="gun"); lamp((.374, 0, 1.70), .022, .13, "EmitCoil")
    o = loft([(1.98, .27, .43, .12, -.03, 0), (2.09, .30, .44, .13, -.03, 0), (2.21, .22, .32, .11, -.09, 0), (2.27, .13, .20, .07, -.13, 0)], "shell", .018); cut(o, [box((.17, 0, 2.17), (.30, .36, .24), 0)]); box((.09, 0, 2.06), (.32, .35, .04), .008, m="dark")
    loft([(1.36, .10, .24, .06, -.34, 0), (1.46, .14, .29, .08, -.35, 0), (1.98, .14, .29, .08, -.36, 0), (2.10, .08, .22, .05, -.33, 0)], "gun", .016); slab((-.49, 0, 1.70), -Y, Z, rect(.36, .46, .08), .035, "shell", .014, bolts=.014, inset=.05); grille((-.528, 0, 1.78), -Y, Z, .22, .18, 6, .02); lamp((-.530, 0, 1.56), .20, .020, "EmitCoil", -X)
    for s in S1: cyl((-.36, s * .20, 2.04), (-.40, s * .20, 2.24), .050, 20, .006, m="dark"); lathe((-.40, s * .20, 2.24), V((-.2, 0, 1)), [(.034, -.01), (.058, -.01), (.058, .035), (.034, .035)], "gun", 20); slab((-.36, s * .29, 1.70), X * -s, Z, rect(.15, .40, .04), .025, "paint2", .010)
    cyl((-.22, -.30, 2.14), (-.26, -.33, 2.52), .006, 8, m="rubber"); lamp((-.13, 0, 2.285), .05, .05, "EmitAmber", V((.01, 0, 1))); parts.append(part("Torso")); pv["Torso"] = (0, 0, 1.27)
    # 감지기: 어깨 사이 홈에서 도는 낮은 쐐기
    cyl((.10, 0, 2.07), (.10, 0, 2.12), .09, 24, .005, m="gun"); loft([(-.02, .10, .045, .02, 0, 2.165), (.10, .135, .062, .03, 0, 2.165), (.22, .125, .045, .02, 0, 2.15)], "paint2", .010, "x"); slab((.215, 0, 2.15), Y, Z, rect(.20, .050, .012), .014, "rubber", .003); lens((.233, .050, 2.15), .019); lens((.233, -.005, 2.15), .013); lamp((.232, -.062, 2.15), .040, .016, "EmitCoil"); parts.append(part("Head")); pv["Head"] = (.10, 0, 2.10); pa["Head"] = "Torso"
    for s, n in LR:
        a, b = V((0, s * .56, 1.86)), V((-.04, s * .64, 1.45)); drum(a - Y * s * .03, Y, .135, .20, "dark", "gun", 32, .014); taper(V((-.01, s * .52, 2.13)), V((.0, s * .84, 1.78)), [(0, .16, .030, .02), (.22, .24, .045, .03), (.75, .23, .045, .03), (1, .15, .028, .015)], "shell", X, .016); taper(V((-.01, s * .60, 2.105)), V((.0, s * .79, 1.895)), [(0, .13, .02, .012, -.035 * s), (1, .12, .02, .012, -.035 * s)], "paint2", X, .008); sleeve2(a + Y * s * .07, b, .085, .10, Y, "shell", "dark", .012, (.34, .84)); drum(b, Y, .092, .19, "gun", "dark", 28, .010); parts.append(part(f"Arm_{n}_01")); pv[f"Arm_{n}_01"] = a; pv[f"Arm_{n}_02"] = b; pa[f"Arm_{n}_01"] = "Torso"; pa[f"Arm_{n}_02"] = f"Arm_{n}_01"
        if s < 0:                                                                          # 오른팔: 가우스 중포
            y = b.y; loft([(-.30, .075, .085, .03, y, 1.42), (-.22, .105, .125, .04, y, 1.41), (.22, .105, .125, .04, y, 1.41), (.36, .075, .085, .03, y, 1.41)], "dark", .012, "x"); loft([(-.26, .085, .03, .02, y, 1.545), (.18, .095, .04, .025, y, 1.54), (.42, .06, .025, .015, y, 1.505)], "shell", .010, "x"); slab((0, y - .10, 1.41), X, Z, [(-.22, -.09), (.12, -.09), (.26, 0), (.14, .09), (-.18, .09)], .035, "shell", .012, bolts=.012, inset=.04)
            box((-.02, y, 1.24), (.22, .15, .14), .018, m="gun"); box((-.02, y, 1.165), (.18, .16, .03), .008, m="hazard"); hose([(-.28, y + .02, 1.40), (-.44, y + .04, 1.42), (-.42, y + .14, 1.62), (-.30, y + .28, 1.70)], .026); lathe((.35, y, 1.41), X, [(.06, 0), (.095, 0), (.095, .05), (.06, .05)], "gun", 28); parts.append(part("Arm_R_02"))
            cyl((.25, y, 1.41), (1.0, y, 1.41), .038, 24, m="gun"); cyl((.41, y, 1.41), (.660, y, 1.41), .050, 24, m="EmitCoil"); [cyl((x, y, 1.41), (x + .046, y, 1.41), .070, 26, .006, m="dark") for x in (.42, .49, .56, .63)]; [box((.55, y, 1.41 + k * .075), (.34, .030, .022), .005, m="gun") for k in S1]; lathe((.92, y, 1.41), X, [(.026, 0), (.062, 0), (.062, .11), (.046, .13), (.026, .13)], "dark", 26); [box((.975, y + k * .055, 1.41), (.06, .02, .035), .003, m="rubber") for k in S1]; cyl((.92, y, 1.41), (1.02, y, 1.41), .028, 16, m="rubber"); parts.append(part("Barrel")); pv["Barrel"] = (.30, y, 1.41); pa["Barrel"] = "Arm_R_02"
        else:                                                                              # 왼팔: 방패와 집게
            w = V((.30, .64, 1.36)); sleeve2(b, w, .075, .085, Y, "paint2", "dark", .012, (.18, .86)); drum(w, X, .070, .08, "gun", "dark", 24, .008)
            for k in (0, 120, 240): d = V((0, sin(rad(k)), cos(rad(k)))); t = X.cross(d); slab(w + X * .03, X, d, [(0, .03), (.05, .075), (.13, .07), (.19, .025), (.18, .012), (.11, .040), (.05, .035), (.02, .01)], .035, "dark", .006, True)
            P = [(-.20, -.44), (.20, -.50), (.42, -.28), (.42, .22), (.22, .44), (-.12, .44), (-.28, .22), (-.28, -.24)]; c = V((.08, .775, 1.42)); [box((x, .72, 1.42), (.07, .12, .10), .010, m="gun") for x in (-.02, .20)]; slab(c, -X, Z, [(-a, d) for a, d in P], .035, "dark", .010); slab(c + Y * .034, -X, Z, [(-a, d) for a, d in ((-.24, .02), (.38, .02), (.38, .20), (.20, .40), (-.10, .40), (-.24, .20))], .040, "shell", .016, bolts=.015, inset=.05); slab(c + Y * .034, -X, Z, [(-a, d) for a, d in ((-.24, -.02), (.38, -.02), (.38, -.26), (.18, -.46), (-.17, -.40), (-.24, -.22))], .040, "shell", .016, bolts=.015, inset=.05); slab(c + Y * .072 + X * .07, -X, Z, rect(.30, .34, .08), .025, "paint2", .010); box(c + V((.07, .10, -.12)), (.16, .006, .035), .002, m="hazard"); parts.append(part("Arm_L_02"))
    j0, j1, kn, an = (V(p) for p in J["L"]); o = Y * .03; L = []
    drum(j0 + Y * .02, X, .095, .24, "dark", "gun", 28, .010); taper(j0, j1, [(0, .09, .09, .03), (1, .08, .09, .03)], "gun", X, .010); drum(j1 - Y * .02, Y, .115, .07, "gun", "dark", 28, .010); L.append(part("Leg_L_01"))
    drum(j1 + o, Y, .125, .10, "dark", "gun", 32, .012); taper(j1 + o, kn, [(0, .055, .10, .03), (1, .05, .07, .025)], "dark", Y, .010); taper(j1 + o, kn, [(.10, .085, .11, .04, .02, .01), (.30, .105, .125, .045, .025, .01), (.68, .095, .10, .04, .02, .01), (.86, .065, .07, .025, .015)], "shell", Y, .016); drum(kn, Y, .078, .19, "gun", "dark", 28, .010); L.append(part("Leg_L_02"))
    taper(kn, an, [(0, .050, .065, .02), (1, .045, .050, .018)], "dark", Y, .010); taper(kn, an, [(-.10, .060, .030, .015, .085), (.06, .085, .055, .025, .075), (.40, .100, .075, .03, .045), (.80, .085, .055, .025, .020), (.90, .070, .040, .02, .012)], "shell", Y, .016); taper(kn, an, [(.18, .070, .040, .02, -.075), (.40, .080, .055, .02, -.075), (.72, .055, .030, .015, -.05)], "paint2", Y, .012); ax = (an - kn).normalized(); f = ax.cross(Y); [cyl(kn.lerp(an, .55) - f * .075 + Y * s * .03, an - f * .045 + Y * s * .03, .013, 12, m="steel") for s in S1]; drum(an, Y, .055, .15, "gun", "dark", 24, .008); L.append(part("Leg_L_03"))
    y = .26; loft([(-.21, .085, .035, .02, y, .036), (-.15, .115, .045, .025, y, .046), (.10, .125, .050, .025, y, .051), (.17, .12, .034, .02, y, .035)], "dark", .010, "x"); loft([(-.13, .085, .025, .02, y, .098), (.02, .105, .040, .025, y, .105), (.16, .09, .018, .012, y, .075)], "shell", .010, "x"); [loft([(.14, .050, .030, .015, y + s * .066, .031), (.24, .050, .024, .012, y + s * .066, .025), (.285, .038, .014, .008, y + s * .066, .015)], "gun", .008, "x") for s in S1]; [box((x, y, .004), (.05, .20, .008), .002, m="rubber") for x in (-.12, -.03, .06)]; [slab((an.x, y + s * .092, an.z), X, Z, [(-.07, -.08), (.07, -.08), (.045, .045), (-.045, .045)], .03, "gun", .006, True) for s in S1]; L.append(part("Leg_L_04"))
    for i, p in enumerate((j0, j1, kn, an)): n = f"Leg_L_0{i + 1}"; pv[n] = p; pa.update({n: f"Leg_L_0{i}"} if i else {})
    parts += L; parts += mirror(L, pv, pa, [o.name for o in L]); LG = legset(J)
    def motion():
        w = W2; r = Rig(LG, (0, 0, 1.12)); v, T = 1.0, 1.16; duty = .6; g = biped_gait(J, v, T, duty, .13, 14); c0 = duty / 2                    # 왼발이 땅에 붙은 가운데 = c0*T. 몸은 그때 왼쪽으로
        sway = lambda t: cos(w * (t / T - c0)); walk = lambda t: ((0, .055 * sway(t), -.055 + .018 * cos(2 * w * (t / T - c0))), (-1.6 * sway(t), 2.5, 5 * sin(w * (t / T - c0))))
        tw = dense(T, lambda t: rot(Z, -8 * sin(w * (t / T - c0))) @ rot(X, 1.2 * sway(t)), 20); sw = lambda A, a=0: [(round(T * k / 16, 4), (0, a + A * sin(w * (k / 16 - c0)), 0)) for k in range(17)]
        idle = lambda t: ((.004 * sin(w * t / 4), .012 * sin(w * t / 4), -.015 + .006 * sin(w * t / 2)), (-.4 * sin(w * t / 4), .5 * sin(w * t / 2 + 1), 0)); sh = [.75, 1.15, 1.55, 1.95]; rec = lambda a, d: [(0, (0, 0, 0))] + [q for t in sh for q in ((t, (0, 0, 0)), (t + .04, a), (t + d, (0, 0, 0)))]
        kick = lambda t: sum(max(0, min((t - q) / .05, 1 - (t - q - .05) / .28)) for q in sh if t > q); on = [(0, 0), (.5, 1), (2.35, 1), (2.9, 0)]
        fb = lambda t: ((-.045 * kick(t), 0, -.10 * val(on, t)[0]), (0, 2 * val(on, t)[0] - 2.2 * kick(t), 0)); ff = lambda k, t: ((.16 if k == "R" else -.16) * -1 * val([(0, 0), (.12, 0), (.42, 1), (2.45, 1), (2.8, 0)], t)[0] * (1 if k == "L" else 0), 0, .07 * sum(sin(pi * (t - a) / b) for a, b in ((.12, .30), (2.45, .35)) if a < t < a + b) * (k == "L"))
        dP = [(0, (-.05, 0, -.52)), (.5, (-.05, 0, -.52)), (.7, (-.04, 0, -.49)), (.85, (-.045, 0, -.50)), (1.8, (0, 0, -.06)), (2.3, (0, 0, .012)), (2.5, (0, 0, -.012)), (2.8, (0, 0, 0))]; dQ = [(0, (0, 12, 0)), (.9, (0, 12, 0)), (1.6, (0, 5, 0)), (2.3, (0, -1, 0)), (2.8, (0, 0, 0))]
        bP = [(0, (0, 0, 0)), (.18, (-.05, .02, 0)), (.6, (.0, .04, -.16)), (1.15, (.10, .06, -.52)), (1.3, (.10, .06, -.49)), (1.5, (.11, .06, -.53)), (2.8, (.11, .06, -.53))]; bQ = [(0, (0, 0, 0)), (.18, (2, -6, 6)), (.6, (-3, 6, 4)), (1.15, (-5, 16, 8)), (1.3, (-3, 11, 8)), (1.5, (-5, 14, 8)), (2.8, (-5, 14, 8))]
        bf = lambda k, t: (dict(L=.16, R=-.24)[k] * val([(0, 0), (.3, 0), (1.05, 1)], t)[0], dict(L=.05, R=-.08)[k] * val([(0, 0), (.3, 0), (1.05, 1)], t)[0], 0); K = lambda *k: dict(rot=[(t, a) for t, a in k]); O0 = (0, 0, 0)
        M = dict(Idle=r.clip(4, 20, idle, None, True, [], Torso=K((0, O0), (1, (0, 1, 6)), (2, (0, 0, 2)), (3, (0, 1, -7)), (4, O0)), Head=K((0, O0), (.5, (0, 3, 30)), (1.4, (0, 3, 30)), (2.0, (0, 0, -34)), (3.2, (0, 0, -34)), (4, O0)), Arm_R_01=K((0, O0), (2, (0, 3, 0)), (4, O0)), Arm_R_02=K((0, O0), (2.2, (0, 5, 0)), (4, O0)), Arm_L_01=K((0, O0), (1.8, (0, -2, 0)), (4, O0))),
            Walk=r.clip(T, 32, walk, g, True, [(.02, "thud"), (round(T / 2 + .02, 3), "thud")], Torso=tw, Arm_R_01=dict(rot=sw(9, 3), ease="linear"), Arm_L_01=dict(rot=sw(-10, 0), ease="linear"), Arm_R_02=dict(rot=sw(-5, 4), ease="linear"), Head=dict(rot=[(round(T * k / 16, 4), (0, -2, 5 * sin(w * (k / 16 - c0)))) for k in range(17)], ease="linear")),
            Fire=r.clip(2.9, 88, fb, ff, False, [(.42, "thud")] + [(t, "flash") for t in sh] + [(2.2, "steam"), (2.8, "thud")], Barrel=dict(pos=rec((-.13, 0, 0), .32)), Torso=K((0, O0), (.5, (0, 0, 10)), (2.4, (0, 0, 10)), (2.9, O0)), Arm_R_01=K((0, O0), (.5, (0, -42, 0)), (.62, (0, -39, 0)), (2.4, (0, -40, 0)), (2.9, O0)), Arm_R_02=dict(rot=dense(2.9, lambda t: rot(Z, -10 * val(on, t)[0]) @ rot(Y, 38 * val(on, t)[0] - 7 * kick(t)), 88)["rot"], ease="linear"), Arm_L_01=K((0, O0), (.45, (0, -20, 0)), (2.4, (0, -18, 0)), (2.9, O0)), Arm_L_02=K((0, O0), (.5, (0, -12, -14)), (2.4, (0, -12, -14)), (2.9, O0)), Head=K((0, O0), (.3, (0, 0, -10)), (2.5, (0, 0, -10)), (2.9, O0))),
            Deploy=r.clip(2.8, 48, body(dP, dQ), None, False, [(.05, "beep"), (.6, "steam"), (2.3, "thud"), (2.6, "beep")], Torso=K((0, (0, 24, 0)), (.9, (0, 24, 0)), (1.9, (0, -4, 0)), (2.4, (0, 1, 0)), (2.8, O0)), Head=K((0, (0, 14, 0)), (.3, (0, 14, 0)), (.6, (0, -10, 20)), (1.0, (0, -10, -20)), (1.6, O0)), Arm_R_01=K((0, (0, 22, 0)), (1.1, (0, 22, 0)), (2.1, (0, -6, 0)), (2.6, O0)), Arm_R_02=K((0, (0, -20, 0)), (1.2, (0, -20, 0)), (2.2, (0, 5, 0)), (2.7, O0)), Arm_L_01=K((0, (0, 10, 0)), (1.0, (0, 10, 0)), (1.9, (0, -8, 0)), (2.5, O0)), Arm_L_02=K((0, (0, -34, 0)), (1.0, (0, -34, 0)), (2.0, (0, 6, 0)), (2.6, O0))),
            Break=r.clip(2.8, 56, body(bP, bQ), bf, False, [(.03, "flash"), (.05, "spark"), (.6, "steam"), (1.15, "thud"), (1.7, "spark")], Torso=K((0, O0), (.18, (0, -8, -14)), (1.15, (0, 14, 6)), (1.35, (0, 24, 10)), (1.6, (3, 20, 10)), (2.0, (4, 21, 10))), Head=K((0, O0), (.2, (0, -10, 40)), (1.2, (0, 8, 10)), (1.4, (0, 14, 16))), Arm_R_01=K((0, O0), (.2, (0, -30, 0)), (.9, (0, -10, 0)), (1.3, (0, -34, 0)), (1.6, (0, -30, 0))), Arm_R_02=K((0, O0), (.2, (0, -20, 0)), (1.2, (0, 6, 0)), (1.4, (0, -4, 0)), (1.6, O0)), Arm_L_01=K((0, O0), (.2, (0, 16, 0)), (1.2, (0, -46, 0)), (1.4, (0, -38, 0)), (1.6, (0, -40, 0))), Arm_L_02=K((0, O0), (1.2, (0, 12, 0)), (1.45, (0, 20, 0)))))
        print("G 다리 닿지 못한 거리(mm)", round(r.over * 1000, 1)); return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Muzzle=(1.06, -.64, 1.41), Sensor=(.26, 0, 2.15), Fx=(0, 0, 1.7)), move=dict(Muzzle="Barrel", Sensor="Head", Fx="Torso"), motion=motion, info=dict(walkSpeed=1.0, _feet=["Leg_L_04", "Leg_R_04"]), size=4096, up=2)

def mech_loader():
    J = dict(L=[(0, .30, 1.45), (0, .56, 1.45), (.27, .56, .88), (-.06, .56, .27)]); pv, pa = {}, {}
    loft([(1.24, .20, .20, .07), (1.34, .32, .28, .10), (1.56, .32, .30, .10), (1.62, .26, .26, .09)], "dark", .016); slab((.30, 0, 1.44), Y, Z - X * .2, [(-.18, .12), (-.22, 0), (-.12, -.22), (.12, -.22), (.22, 0), (.18, .12)], .06, "shell", .018, bolts=.018, inset=.05); slab((-.31, 0, 1.44), -Y, Z, rect(.42, .24, .06), .05, "paint2", .014, bolts=.018, inset=.05); cyl((0, 0, 1.60), (0, 0, 1.67), .30, 40, .010, m="gun")
    parts = [part("HullBody")]
    # 조종칸: 바닥, 기운 앞장갑, 옆턱, 뒤벽. 속이 비어 좌석이 보인다
    slab((.10, 0, 1.66), X, Y, [(-.62, -.50), (.46, -.50), (.60, -.34), (.60, .34), (.46, .50), (-.62, .50)], .10, "dark", .014)
    slab((.66, 0, 1.70), Y, Z + X * .22, [(-.36, 0), (.36, 0), (.48, .16), (.48, .50), (-.48, .50), (-.48, .16)], .07, "shell", .020, bolts=.020, inset=.06); slab((.76, 0, 1.92), Y, Z + X * .22, rect(.52, .22, .06), .04, "paint2", .012); [lamp((.81, s * .37, 2.06), .13, .06) for s in S1]; lamp((.825, 0, 1.93), .26, .025, "EmitCoil", V((1, 0, -.2)))
    for s in S1:
        slab((0, s * .50, 0), X * -s, Z, [(a * -s, b) for a, b in ((-.50, 1.72), (.55, 1.72), (.74, 1.88), (.78, 2.20), (-.50, 2.20))], .07, "shell", .018, bolts=.018, inset=.07); slab((0, s * .57, 0), X * -s, Z, [(a * -s, b) for a, b in ((-.34, 1.80), (.30, 1.80), (.46, 1.94), (.40, 2.10), (-.34, 2.10))], .025, "paint2", .010); [box((x, s * .60, 1.76), (.30, .10, .035), .008, m="gun") for x in (.18,)]; hose([(.0, s * .60, 2.02), (.0, s * .66, 2.03), (.30, s * .66, 2.03), (.30, s * .60, 2.02)], .014, "steel"); box((.30, s * .586, 1.84), (.16, .012, .035), .002, m="hazard")
    loft([(1.70, .09, .52, .06, -.54, 0), (3.10, .09, .50, .06, -.50, 0), (3.22, .07, .40, .05, -.50, 0)], "dark", .014)
    for s in S1: drum((-.46, s * .40, 3.22), Y, .065, .12, "gun", "dark", 22, .008)
    # 좌석, 조종간, 화면
    box((-.10, 0, 1.95), (.44, .44, .12), .03, m="dark"); box((-.08, 0, 2.03), (.46, .42, .09), .035, m="fabric"); [taper(V((-.30, y, 2.04)), V((-.40, y, 2.78)), [(0, .085, .045, .02), (.5, .095, .055, .025), (1, .075, .040, .02)], "fabric", Y, .016) for y in (-.10, .10)]; box((-.41, 0, 2.90), (.09, .26, .17), .03, m="fabric"); box((-.42, 0, 2.40), (.05, .50, .80), .02, m="gun"); [hose([(-.36, s * .11, 2.80), (-.24, s * .12, 2.62), (-.20, s * .10, 2.30), (-.18, s * .03, 2.12)], .014, "orange") for s in S1]
    for s in S1: box((-.02, s * .33, 2.18), (.50, .11, .08), .018, m="dark"); cyl((.17, s * .33, 2.20), (.21, s * .33, 2.36), .016, 12, m="steel"); taper((.21, s * .33, 2.34), (.225, s * .33, 2.47), [(0, .022, .025, .008), (.6, .026, .030, .010), (1, .018, .022, .008)], "rubber", Y, .006); box((.06, s * .33, 2.225), (.10, .07, .012), .003, m="EmitCoil" if s > 0 else "hazard"); slab((.52, s * .13, 1.78), Y, Z - X * 1.2, rect(.14, .24, .02), .025, "gun", .006)
    slab((.60, 0, 2.14), -Y, Z + X * .7, rect(.62, .20, .04), .06, "dark", .012); slab((.555, 0, 2.18), -Y, Z + X * .7, rect(.34, .13, .015), .012, "rubber", 0); [slab((.545, .02 * k, 2.20 - .03 * k), -Y, Z + X * .7, rect(.24 - .05 * k, .010, .002), .008, "EmitCoil", 0) for k in range(3)]
    # 등의 동력부와 배기통, 어깨 보
    o = loft([(1.72, .16, .34, .07, -.80, 0), (1.90, .24, .44, .10, -.84, 0), (2.70, .24, .44, .10, -.84, 0), (2.98, .15, .34, .07, -.76, 0)], "shell", .020); slab((-1.075, 0, 2.30), -Y, Z, rect(.62, .62, .10), .03, "dark", .012, bolts=.018, inset=.05); grille((-1.106, 0, 2.38), -Y, Z, .42, .34, 8, .03); lamp((-1.11, 0, 2.08), .30, .025, "EmitCoil", -X); [lamp((-1.08, s * .37, 1.98), .07, .05, "EmitRed", -X) for s in S1]
    for s in S1:
        cyl((-.80, s * .22, 2.90), (-.80, s * .22, 3.38), .062, 22, .006, m="dark"); lathe((-.80, s * .22, 3.02), Z, [(.064, 0), (.085, 0), (.085, .26), (.064, .26)], "gun", 24); cyl((-.80, s * .22, 3.36), (-.86, s * .22, 3.55), .055, 20, .005, m="steel"); cyl((-.855, s * .22, 3.54), (-.862, s * .22, 3.56), .044, 18, m="rubber")
        taper((-.50, s * .36, 2.78), (-.36, s * .82, 2.78), [(0, .17, .20, .06), (.6, .16, .17, .05), (1, .13, .14, .04)], "dark", Z, .014); taper((-.50, s * .42, 2.88), (-.38, s * .78, 2.90), [(0, .07, .20, .04), (1, .06, .17, .04)], "shell", Z, .016); hose([(-.72, s * .44, 2.50), (-.70, s * .66, 2.46), (-.52, s * .80, 2.54), (-.40, s * .84, 2.70)], .034)
    cyl((-.50, 0, 3.22), (-.50, 0, 3.28), .06, 20, .006, m="dark"); cyl((-.50, 0, 3.27), (-.50, 0, 3.36), .042, 20, .008, m="EmitAmber"); parts.append(part("Torso")); pv["Torso"] = (0, 0, 1.64)
    # 여닫는 틀: 굵은 보호대와 유리
    P = [(.80, 2.23), (.68, 2.74), (.26, 3.16), (-.40, 3.22)]
    for s in S1:
        y = s * .47
        for a, b in zip(P, P[1:]): taper((a[0], y, a[1]), (b[0], y, b[1]), [(-.04, .035, .038, .014), (1.04, .035, .038, .014)], "shell", Y, .010)
        taper((.76, y, 2.24), (-.34, y, 2.24), [(0, .030, .030, .010), (1, .030, .030, .010)], "dark", Y, .008); taper((.24, y, 3.13), (.10, y, 2.26), [(0, .026, .030, .010), (1, .026, .030, .010)], "dark", Y, .008); taper((-.36, y, 3.18), (-.40, y, 2.28), [(0, .026, .030, .010), (1, .026, .030, .010)], "dark", Y, .008); slab((0, y, 0), X, Z, [(.74, 2.26), (.64, 2.72), (.24, 3.11), (-.36, 3.16), (-.36, 2.27)], .012, "Glass", 0, True); [bt((q[0], y + s * .034, q[1]), Y * s, .014) for q in P[:3]]
    for (x0, z0), (x1, z1), m in ((P[0], P[1], "Glass"), (P[1], P[2], "Glass"), (P[2], P[3], "shell")): d = V((x1 - x0, 0, z1 - z0)); slab(((x0 + x1) / 2, 0, (z0 + z1) / 2), Y, d, rect(.90, d.length * .96, .03), .014 if m == "Glass" else .045, m, 0 if m == "Glass" else .010, True)
    for q in P[:3]: taper((q[0], -.46, q[1]), (q[0], .46, q[1]), [(0, .030, .030, .010), (1, .030, .030, .010)], "dark", X, .008)
    taper((.76, 0, 2.27), (.68, 0, 2.72), [(0, .018, .022, .006), (1, .018, .022, .006)], "dark", Y, .006); [lamp((.30, s * .28, 3.21), .15, .055, "EmitWhite", V((1, 0, .25))) for s in S1]; box((.815, 0, 2.27), (.05, .20, .05), .010, m="gun"); parts.append(part("Canopy")); pv["Canopy"] = (-.46, 0, 3.22); pa["Canopy"] = "Torso"
    a, b, w = V((-.34, .92, 2.75)), V((-.16, 1.02, 1.95)), V((.84, 1.02, 1.70)); A = []
    drum(a + Y * .04, Y, .215, .24, "dark", "gun", 36, .018); taper(V((-.36, .78, 3.13)), V((-.34, 1.32, 2.76)), [(0, .20, .04, .025), (.2, .27, .055, .03), (.8, .26, .055, .03), (1, .18, .035, .02)], "shell", X, .018); sleeve2(a + Y * .10, b, .115, .15, Y, "shell", "dark", .016, (.26, .84)); drum(b, Y, .145, .25, "gun", "dark", 32, .014); [slab((-.44, 1.02 + s * .055, 2.52), X, Z, [(-.09, -.05), (.10, -.10), (.10, .10), (-.09, .05)], .03, "gun", .006, True) for s in S1]; A.append(part("Arm_L_01"))
    f = (w - b).normalized(); taper(b - f * .34, w, [(0, .055, .075, .03), (.25, .10, .13, .04), (1, .09, .11, .035)], "dark", Y, .014); taper(b, w, [(.12, .13, .15, .05, .02), (.30, .155, .185, .06, .03), (.68, .145, .165, .05, .025), (.86, .11, .12, .04, .015)], "shell", Y, .018); slab(b.lerp(w, .48) + Y * .155, -X, Z, rect(.36, .16, .04), .025, "paint2", .010, bolts=.014, inset=.04); box(b.lerp(w, .48) + V((.0, .184, -.0)), (.20, .008, .04), .002, m="hazard"); drum(w, f, .13, .10, "gun", "dark", 30, .010); loft([(.86, .13, .19, .05, 1.02, 1.69), (.99, .13, .19, .05, 1.02, 1.69)], "dark", .014, "x"); hose([b + V((.12, .16, .12)), b + V((.40, .19, .08)), w + V((-.14, .16, .10)), w + V((.06, .12, .10))], .024); A.append(part("Arm_L_02"))
    for up_, n in ((1, "A"), (-1, "B")):
        c = V((.97, 1.02, 1.69 + up_ * .125)); drum(c, Y, .060, .28, "gun", "dark", 24, .008)
        for y in (.94, 1.10): slab((0, y, 1.69), X, Z * up_, [(p, q) if up_ > 0 else (p, q) for p, q in ((.93, .08), (.98, .20), (1.20, .29), (1.44, .24), (1.50, .10), (1.47, .06), (1.37, .15), (1.18, .19), (1.03, .10))], .065, "dark", .010, True)
        slab((0, 1.02, 1.69), X, Z * up_, [(1.02, .215), (1.20, .30), (1.42, .255), (1.40, .215), (1.20, .25), (1.06, .18)], .26, "shell", .010, True); box((1.27, 1.02, 1.69 + up_ * .185), (.22, .22, .035), .008, (0, up_ * .18, 0), m="rubber"); A.append(part("Claw_L_" + n)); pv["Claw_L_" + n] = c; pa["Claw_L_" + n] = "Arm_L_02"
    p, q = V((-.46, 1.02, 2.52)), V((-.455, 1.02, 2.025)); cyl(p, p + (q - p) * .56, .050, 20, .006, m="dark"); cyl(p + (q - p) * .50, p + (q - p) * .59, .058, 20, .005, m="gun"); cyl(p - Y * .06, p + Y * .06, .04, 16, m="steel"); A.append(part("RamA_L")); pv["RamA_L"] = p; pa["RamA_L"] = "Arm_L_01"
    cyl(q, p + (q - p) * .16, .027, 16, m="steel"); cyl(q - Y * .07, q + Y * .07, .038, 16, m="gun"); A.append(part("RamB_L")); pv["RamB_L"] = q; pa["RamB_L"] = "Arm_L_02"
    pv.update(Arm_L_01=a, Arm_L_02=b); pa.update(Arm_L_01="Torso", Arm_L_02="Arm_L_01"); parts += A
    j0, j1, kn, an = (V(p) for p in J["L"]); o = Y * .04; L = []
    drum(j0 + Y * .04, X, .15, .34, "dark", "gun", 32, .014); taper(j0, j1, [(0, .14, .14, .05), (1, .12, .14, .05)], "gun", X, .014); drum(j1 - Y * .04, Y, .18, .10, "gun", "dark", 32, .014); L.append(part("Leg_L_01"))
    drum(j1 + o, Y, .19, .15, "dark", "gun", 36, .016); taper(j1 + o, kn, [(0, .08, .15, .05), (1, .08, .10, .04)], "dark", Y, .014); taper(j1 + o, kn, [(.14, .13, .15, .05, .03, .01), (.32, .155, .17, .06, .04, .01), (.70, .145, .14, .05, .03, .01), (.88, .10, .09, .04, .02)], "shell", Y, .020); slab(j1.lerp(kn, .52) + Y * .20, -X, Z + X * -.45, rect(.20, .22, .05), .03, "paint2", .010, bolts=.013, inset=.035); drum(kn, Y, .118, .29, "gun", "dark", 32, .014); L.append(part("Leg_L_02"))
    taper(kn, an, [(0, .08, .095, .03), (1, .07, .08, .03)], "dark", Y, .014); taper(kn, an, [(-.12, .09, .04, .02, .13), (.05, .13, .08, .035, .115), (.38, .15, .11, .045, .07), (.76, .13, .08, .035, .035), (.86, .10, .06, .03, .02)], "shell", Y, .020); [slab((-.055, .56 + s * .06, .56), X, Z, [(-.10, -.05), (.12, -.09), (.12, .09), (-.10, .05)], .03, "gun", .006, True) for s in S1]; drum(an, Y, .09, .24, "gun", "dark", 28, .012); L.append(part("Leg_L_03"))
    y = .56; loft([(-.33, .13, .045, .03, y, .050), (-.24, .19, .065, .04, y, .070), (.20, .21, .070, .04, y, .075), (.30, .20, .050, .03, y, .055)], "dark", .014, "x"); loft([(-.22, .15, .035, .03, y, .155), (.04, .18, .055, .04, y, .165), (.27, .15, .025, .02, y, .115)], "shell", .014, "x"); [loft([(.27, .085, .045, .02, y + s * .11, .048), (.42, .085, .036, .018, y + s * .11, .039), (.49, .065, .020, .012, y + s * .11, .023)], "gun", .010, "x") for s in S1]; [box((x, y, .006), (.07, .36, .012), .003, m="rubber") for x in (-.20, -.07, .06, .19)]; [slab((an.x, y + s * .145, an.z), X, Z, [(-.12, -.13), (.12, -.13), (.075, .075), (-.075, .075)], .045, "gun", .008, True) for s in S1]; box((.02, y + .185, .10), (.16, .02, .04), .004, m="hazard"); L.append(part("Leg_L_04"))
    p, q = V((-.11, .56, 1.16)), V((-.13, .56, .56)); cyl(p, p + (q - p) * .56, .046, 20, .006, m="dark"); cyl(p + (q - p) * .50, p + (q - p) * .59, .054, 20, .005, m="gun"); taper(p, p + V((.16, 0, .06)), [(0, .05, .04, .015), (1, .05, .06, .015)], "gun", Y, .006) if False else cyl(p - Y * .07, p + Y * .07, .038, 16, m="steel"); L.append(part("RamA_Leg_L_0")); pv["RamA_Leg_L_0"] = p; pa["RamA_Leg_L_0"] = "Leg_L_02"
    cyl(q, p + (q - p) * .16, .025, 16, m="steel"); cyl(q - Y * .075, q + Y * .075, .036, 16, m="gun"); L.append(part("RamB_Leg_L_0")); pv["RamB_Leg_L_0"] = q; pa["RamB_Leg_L_0"] = "Leg_L_03"
    for i, p in enumerate((j0, j1, kn, an)): n = f"Leg_L_0{i + 1}"; pv[n] = p; pa.update({n: f"Leg_L_0{i}"} if i else {})
    parts += L; parts += mirror(A + L, pv, pa, [o.name for o in A + L]); LG = legset(J)
    def motion():
        w = W2; r = Rig(LG, (0, 0, 1.45)); v, T = .85, 1.55; duty = .62; g = biped_gait(J, v, T, duty, .19, 10); c0 = duty / 2; sway = lambda t: cos(w * (t / T - c0)); K = lambda *k: dict(rot=[(t, a) for t, a in k]); O0 = (0, 0, 0)
        walk = lambda t: ((0, .11 * sway(t), -.075 + .025 * cos(2 * w * (t / T - c0))), (-1.8 * sway(t), 2, 4 * sin(w * (t / T - c0)))); sw = lambda A, a=0: dict(rot=[(round(T * k / 16, 4), (0, a + A * sin(w * (k / 16 - c0)), 0)) for k in range(17)], ease="linear")
        idle = lambda t: ((.003 * sin(w * t / 4), .014 * sin(w * t / 4), -.018 + .006 * sin(w * t / 2)), (-.35 * sin(w * t / 4), .4 * sin(w * t / 2 + 1), 0))
        uP = [(0, O0), (1.1, (.06, 0, -.42)), (1.25, (.06, 0, -.40)), (2.2, (.06, 0, -.41)), (3.6, (0, 0, .0)), (3.8, (0, 0, -.025)), (4.2, (0, 0, -.015)), (5, (0, 0, -.015)), (6.0, O0)]; uQ = [(0, O0), (1.1, (0, 11, 0)), (2.2, (0, 11, 0)), (3.2, (0, -3, 0)), (3.8, (0, -1, 0)), (6.0, O0)]
        claw = lambda s: {f"Claw_{n}_A": K((0, O0), (.9 + d, (0, -30, 0)), (1.5, (0, -30, 0)), (2.0 + d, (0, 13, 0)), (2.1 + d, (0, 10, 0)), (5.0, (0, 10, 0)), (5.5, (0, -20, 0)), (6.0, O0)) for n, d in (("L", 0), ("R", .1))} | {f"Claw_{n}_B": K((0, O0), (.95 + d, (0, 30, 0)), (1.5, (0, 30, 0)), (2.02 + d, (0, -13, 0)), (2.12 + d, (0, -10, 0)), (5.0, (0, -10, 0)), (5.5, (0, 20, 0)), (6.0, O0)) for n, d in (("L", 0), ("R", .1))}
        dP = [(0, (-.04, 0, -.66)), (.6, (-.04, 0, -.66)), (.8, (-.03, 0, -.62)), (.95, (-.035, 0, -.635)), (2.2, (0, 0, -.10)), (2.9, (0, 0, .015)), (3.15, (0, 0, -.015)), (3.5, O0)]; dQ = [(0, (0, 8, 0)), (1.0, (0, 8, 0)), (2.0, (0, 5, 0)), (2.9, (0, -1, 0)), (3.5, O0)]
        bP = [(0, O0), (.25, (-.06, .03, 0)), (.8, (.02, .06, -.20)), (1.5, (.10, .10, -.72)), (1.68, (.10, .10, -.68)), (1.9, (.11, .10, -.73)), (3.2, (.11, .10, -.73))]; bQ = [(0, O0), (.25, (2, -4, 3)), (.8, (-3, 5, 3)), (1.5, (-5, 13, 6)), (1.68, (-3, 9, 6)), (1.9, (-4.5, 12, 6)), (3.2, (-4.5, 12, 6))]
        bf = lambda k, t: (dict(L=.20, R=-.26)[k] * val([(0, 0), (.4, 0), (1.4, 1)], t)[0], dict(L=.06, R=-.10)[k] * val([(0, 0), (.4, 0), (1.4, 1)], t)[0], 0); opn = [(0, O0), (.25, (0, 0, 0)), (.4, (0, -3, 0)), (.55, (0, -3, 0)), (1.6, (0, -68, 0)), (1.8, (0, -63, 0)), (2.0, (0, -65, 0))]
        both = lambda p, *k: {p.replace("*", "L"): K(*k), p.replace("*", "R"): K(*[(t + (.07 if 0 < t < k[-1][0] - .1 else 0), (-a[0], a[1], -a[2])) for t, a in k])}
        M = dict(Idle=r.clip(4, 20, idle, None, True, [], Torso=K((0, O0), (1.2, (0, .6, 2)), (3, (0, .4, -2)), (4, O0)), **both("Arm_*_01", (0, O0), (2, (0, 2, 0)), (4, O0)), **both("Arm_*_02", (0, O0), (1.8, (0, -3, 0)), (4, O0)), **both("Claw_*_A", (0, O0), (.7, (0, -7, 0)), (1.2, O0), (4, O0))),
            Walk=r.clip(T, 36, walk, g, True, [(.02, "thud"), (round(T / 2 + .02, 3), "thud")], Torso=dense(T, lambda t: rot(Z, -6 * sin(w * (t / T - c0))) @ rot(X, 1.2 * sway(t)), 20), Arm_L_01=sw(-7), Arm_R_01=sw(7), Arm_L_02=sw(-3, -3), Arm_R_02=sw(3, -3)),
            Use=r.clip(6, 72, body(uP, uQ), None, False, [(.1, "beep"), (1.15, "thud"), (2.05, "thud"), (2.3, "steam"), (3.6, "thud"), (5.2, "beep")], Torso=K((0, O0), (1.2, (0, 8, 0)), (2.2, (0, 8, 0)), (3.5, (0, -3, 0)), (6, O0)), **both("Arm_*_01", (0, O0), (1.1, (0, -4, 6)), (1.6, (0, -4, 6)), (2.0, (0, -4, -3)), (2.3, (0, -4, -3)), (3.7, (0, -58, -3)), (3.9, (0, -55, -3)), (5.0, (0, -55, -3)), (6, O0)), **both("Arm_*_02", (0, O0), (1.1, (0, -8, 0)), (2.3, (0, -8, 0)), (3.7, (0, 32, 0)), (3.95, (0, 29, 0)), (5.0, (0, 29, 0)), (6, O0)), **claw(0)),
            Open=dict(length=2.0, loop=False, tracks=dict(Canopy=dict(rot=opn), Torso=K((0, O0), (1.65, O0), (1.8, (0, -.7, 0)), (2.0, O0))), events=[(.02, "beep"), (.35, "steam"), (1.65, "thud")]),
            Deploy=r.clip(3.5, 56, body(dP, dQ), None, False, [(.05, "beep"), (.75, "steam"), (2.9, "thud"), (3.3, "beep")], Torso=K((0, (0, 10, 0)), (1.1, (0, 10, 0)), (2.5, (0, -2, 0)), (3.2, O0)), **both("Arm_*_01", (0, (0, 26, 0)), (1.2, (0, 26, 0)), (2.7, (0, -5, 0)), (3.3, O0)), **both("Arm_*_02", (0, (0, -42, 0)), (1.3, (0, -42, 0)), (2.8, (0, 6, 0)), (3.4, O0)), **both("Claw_*_A", (0, (0, 12, 0)), (2.4, (0, 12, 0)), (2.8, (0, -22, 0)), (3.2, O0)), **both("Claw_*_B", (0, (0, -12, 0)), (2.4, (0, -12, 0)), (2.8, (0, 22, 0)), (3.2, O0))),
            Break=r.clip(3.2, 60, body(bP, bQ), bf, False, [(.03, "flash"), (.05, "spark"), (.8, "steam"), (1.5, "thud"), (2.0, "steam"), (2.4, "spark")], Torso=K((0, O0), (.25, (0, -5, 6)), (1.5, (0, 7, -3)), (1.75, (0, 13, -4)), (2.0, (0, 11, -4))), Canopy=dict(rot=[(0, O0), (1.5, O0), (1.75, (0, -30, 0)), (2.1, (0, -16, 0)), (2.4, (0, -22, 0))]), Arm_L_01=K((0, O0), (.3, (0, 14, 0)), (1.6, (0, -20, 0)), (1.85, (0, -12, 0)), (2.1, (0, -14, 0))), Arm_R_01=K((0, O0), (.3, (0, -22, 0)), (1.6, (0, 6, 0)), (1.85, (0, -4, 0)), (2.1, O0)), Arm_L_02=K((0, O0), (1.6, (0, 16, 0)), (1.85, (0, 6, 0)), (2.1, (0, 9, 0))), Arm_R_02=K((0, O0), (.3, (0, -20, 0)), (1.6, (0, -4, 0)), (1.85, (0, -14, 0)), (2.1, (0, -11, 0))), Claw_L_A=K((0, O0), (1.7, (0, -26, 0)), (2.0, (0, -20, 0)))))
        rams(M, [("RamA_L", "RamB_L"), ("RamA_R", "RamB_R"), ("RamA_Leg_L_0", "RamB_Leg_L_0"), ("RamA_Leg_R_0", "RamB_Leg_R_0")], 32); print("G 다리 닿지 못한 거리(mm)", round(r.over * 1000, 1)); return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Seat=(-.08, 0, 2.08), Use=(1.25, .0, 0), GrabL=(1.27, 1.02, 1.69), GrabR=(1.27, -1.02, 1.69), Fx=(-.80, .22, 3.6)), move=dict(Seat="Torso", GrabL="Arm_L_02", GrabR="Arm_R_02", Fx="Torso"), motion=motion, info=dict(walkSpeed=.85, _feet=["Leg_L_04", "Leg_R_04"]), size=4096, up=2)

# ==================== 바퀴와 궤도 ====================
K = lambda *k: dict(rot=[(t, a) for t, a in k]); O0 = (0, 0, 0)
def rolling(length, n, bf, c, wheels, turn=0, tilt={}):
    """몸이 흔들려도 바퀴는 땅에 남는다. bf(t) → (옮김, 돌림), wheels {이름: 가운데}, turn = 동작 동안 도는 바퀴 수, tilt {이름: fn(t) → (옮김, 옆으로 눕는 각)}."""
    T = {}; r = Rig({}, c); f = lambda t: r.body(*bf(t)); T["HullBody"] = dict(ease="linear", pos=dense(length, lambda t: f(t)[0], n, "pos")["pos"], rot=dense(length, lambda t: f(t)[1], n)["rot"])
    for w, p in wheels.items():
        p = V(p); g = tilt.get(w, lambda t: (O0, 0)); T[w] = dict(ease="linear", pos=dense(length, lambda t: f(t)[1].transposed() @ (p + V(g(t)[0]) - f(t)[0]) - p, n, "pos")["pos"])
        if turn: T[w]["rot"] = [(0, O0), (length, (0, 360 * turn, 0))]
        elif w in tilt: T[w]["rot"] = dense(length, lambda t: rot(X, g(t)[1]), n)["rot"]
    return T

def bot_miner():
    pv, pa = {}, {}; R = .34; W = {"FL": (.60, .66, R), "ML": (-.23, .66, R), "RL": (-1.06, .66, R)}
    # 낮은 쐐기 몸통
    loft([(-1.42, .30, .20, .08, 0, .74), (-1.30, .44, .32, .10, 0, .74), (.05, .44, .34, .10, 0, .78), (.52, .40, .24, .08, 0, .72), (.74, .30, .14, .05, 0, .66)], "dark", .018, "x")
    loft([(-1.36, .34, .10, .05, 0, 1.03), (-1.22, .47, .15, .07, 0, 1.04), (.0, .47, .16, .07, 0, 1.08), (.40, .38, .07, .04, 0, 1.00)], "shell", .020, "x")
    for s in S1:
        for x0, x1, m in ((-1.24, -.68, "paint2"), (-.62, .02, "shell")): slab((0, s * .47, 0), X * -s, Z, [(a * -s, b) for a, b in cham(x0, x1, .96, 1.17, .05)], .035, m, .012, bolts=.015, inset=.045)
        slab((0, s * .44, 0), X * -s, Z, [(a * -s, b) for a, b in ((-1.22, .52), (.52, .52), (.64, .66), (.50, .88), (-1.22, .88))], .045, "gun", .012)
        # 바퀴 셋을 잇는 굵은 흔들대
        slab((0, s * .505, 0), X * -s, Z, [(a * -s, b) for a, b in ((-1.16, .26), (-.96, .26), (-.60, .50), (-.33, .28), (-.13, .28), (.18, .52), (.50, .26), (.70, .26), (.70, .42), (.26, .72), (-.70, .72), (-1.16, .44))], .055, "dark", .012); [drum((x, s * .50, .60), Y, .085, .16, "gun", "dark", 24, .010) for x in (-.63, .21)]
        lamp((-.30, s * .512, 1.07), .16, .026, "EmitCoil", Y * s); hose([(-.95, s * .46, .84), (-.92, s * .56, .82), (-.70, s * .57, .78), (-.63, s * .54, .68)], .022); box((.52, s * .36, 1.03), (.12, .10, .10), .015, m="dark"); lamp((.585, s * .36, 1.035), .075, .06)
        grille((-1.0, s * .30, 1.195), X * s, Y * s, .34, .20, 6, .022)
    lamp((-1.425, .18, .84), .10, .04, "EmitRed", -X); lamp((-1.425, -.18, .84), .10, .04, "EmitRed", -X); [box((-1.43, y, .66), (.03, .12, .05), .006, m="hazard") for y in (-.22, .22)]
    # 등을 타고 뒤로 올라가는 배출 띠의 홈통
    a, b = V((.42, 0, 1.13)), V((-1.62, 0, 1.52)); d = (b - a).normalized(); n = Y.cross(d) if Y.cross(d).z > 0 else -Y.cross(d); mid = (a + b) / 2; Ln = (b - a).length
    for s in S1: slab(mid + Y * s * .205, d, n, [(-Ln / 2 - .02, -.09), (Ln / 2 + .06, -.09), (Ln / 2 + .10, .02), (Ln / 2 + .02, .11), (-Ln / 2 + .10, .11), (-Ln / 2 - .02, .04)], .045, "shell", .012, True, .013, .04)
    slab(mid - n * .06, d, Y, rect(Ln, .38, .01), .03, "dark", 0, True); cyl(b - Y * .17, b + Y * .17, .055, 20, m="gun"); [slab((x, 0, 0), Y, Z, [(-.17, .9), (.17, .9), (.10, z), (-.10, z)], .06, "gun", .010, True) for x, z in ((-1.15, 1.36), (-.45, 1.22))]; [taper((-1.32, s * .14, 1.06), (-1.55, s * .17, 1.44), [(0, .03, .04, .01), (1, .025, .03, .01)], "gun", Y, .006) for s in S1]
    cyl((-.12, .36, 1.22), (-.12, .36, 1.27), .055, 20, .006, m="dark"); cyl((-.12, .36, 1.265), (-.12, .36, 1.35), .040, 20, .008, m="EmitAmber"); parts = [part("HullBody")]
    np_ = int(Ln / .14); [box(a + d * (.14 * (k + .5)) - n * .036, (.030, .35, .045), .004, (0, math.atan2(-d.z, d.x) if d.x > 0 else math.atan2(d.z, -d.x), 0), m="steel") for k in range(np_)]; [ball(a + d * (.14 * k + .07) - n * .025 + Y * y, .052, (1, 1.2, .7), m="soil") for k, y in ((2, .05), (4, -.07), (5, .08), (8, -.03), (10, .06), (11, -.08)) if k < np_]; parts.append(part("Belt")); pv["Belt"] = a
    # 붐과 원반 덮개
    p = V((.42, 0, .80)); c = V((1.26, 0, .74)); drum(p, Y, .16, .74, "gun", "dark", 32, .014)
    for s in S1: taper(p + Y * s * .27, c + V((-.22, -s * .05, .0)), [(0, .06, .15, .04), (.5, .055, .13, .04), (1, .05, .15, .04)], "dark", Y, .012); slab(p.lerp(c, .42) + Y * s * .31, X * -s, Z, rect(.34, .20, .05), .03, "paint2", .010, bolts=.013, inset=.035); cyl(p + V((-.0, s * .15, .16)), c + V((-.28, s * .15, .20)), .045, 18, .006, m="gun")
    cyl(c - X * .34, c - X * .14, .27, 36, .02, m="gun"); cyl(c - X * .20, c - X * .08, .34, 36, .02, m="dark"); lathe(c - X * .30, X, [(.20, 0), (.30, 0), (.30, .06), (.20, .06)], "shell", 36); hose([p + V((.05, .1, .16)), p + V((.25, .14, .34)), c + V((-.32, .10, .34)), c + V((-.24, .06, .24))], .032)
    bm = bmesh.new(); P = [(.665, -.17), (.700, -.13), (.700, .06), (.665, .08), (.650, .05), (.650, -.14)]; rr = [[bm.verts.new(c + V((h, r * sin(rad(t)), r * cos(rad(t))))) for r, h in P] for t in np.linspace(-78, 78, 27)]
    for q, e in zip(rr, rr[1:]): [bm.faces.new((q[j], q[(j + 1) % 6], e[(j + 1) % 6], e[j])) for j in range(6)]
    bm.faces.new(rr[0]); bm.faces.new(rr[-1]); _mesh(bm, .008, "shell"); [taper(c + V((-.14, sin(rad(t)) * .30, cos(rad(t)) * .30)), c + V((-.12, sin(rad(t)) * .67, cos(rad(t)) * .67)), [(0, .06, .035, .012), (1, .045, .028, .010)], "gun", X.cross(V((0, sin(rad(t)), cos(rad(t))))), .008) for t in (-66, -22, 22, 66)]; [bt(c + V((-.03, sin(rad(t)) * .70, cos(rad(t)) * .70)), V((0, sin(rad(t)), cos(rad(t)))), .014) for t in (-70, -42, -14, 14, 42, 70)]
    [lamp(c + V((-.02, s * .44, .625)), .09, .05) for s in S1]; parts.append(part("Boom")); pv["Boom"] = p
    # 돌아가는 원반: 바퀴살 여섯, 굴림칼과 이빨
    lathe(c, X, [(.52, -.07), (.625, -.07), (.625, .03), (.60, .06), (.54, .06), (.52, .03)], "steel", 48); cyl(c - X * .10, c + X * .05, .22, 36, .02, m="dark"); cyl(c + X * .04, c + X * .16, .17, 6, .012, r2=.08, m="steel")
    lathe(c, X, [(.14, -.13), (.53, -.055), (.53, -.03), (.14, -.09)], "dark", 40)
    for k in range(6):
        t = 60 * k; e = V((0, sin(rad(t)), cos(rad(t)))); f = X.cross(e); slab(c - X * .05, e, f, [(.15, -.085), (.55, -.055), (.55, .055), (.15, .085)], .085, "dark" if k % 2 else "gun", .010)
        q = c + e * (.30 if k % 2 else .43) + X * .065; cyl(q - e * .055, q + e * .055, .062, 22, .004, m="gun"); lathe(q, e, [(.05, -.022), (.108, -.005), (.108, .005), (.05, .022)], "steel", 26)
        for j in range(2): g = rad(t + 18 + 24 * j); e2 = V((0, sin(g), cos(g))); taper(c + e2 * .565 + X * .02, c + e2 * .60 + X * .15, [(0, .040, .034, .010), (.5, .034, .026, .008), (1, .010, .008, .003)], "steel", X.cross(e2), .004)
        e3 = V((0, sin(rad(t)), cos(rad(t)))); taper(c + e3 * .56 + X * .03, c + e3 * .575 + X * .16, [(0, .045, .034, .010), (1, .012, .008, .003)], "steel", X.cross(e3), .004)
    parts.append(part("DrillDisc")); pv["DrillDisc"] = c; pa["DrillDisc"] = "Boom"
    # 바퀴
    L = []
    for k, q in W.items():
        q = V(q); lathe(q, Y, [(.20, -.13), (.30, -.145), (.322, -.11), (.322, .11), (.30, .145), (.20, .13)], "rubber", 36); lathe(q, Y, [(.10, -.10), (.21, -.12), (.225, 0), (.21, .13), (.17, .12), (.10, .07)], "dark", 32); cyl(q - Y * .16, q + Y * .10, .11, 24, .01, m="gun"); cyl(q + Y * .08, q + Y * .15, .085, 6, .010, m="shell"); [bt(q + V((cos(2 * pi * j / 6) * .155, .108, sin(2 * pi * j / 6) * .155)), Y, .012) for j in range(6)]
        for j in range(14):
            for s in S1: a_ = 2 * pi * (j + .25 * s) / 14; box(q + V((cos(a_) * .322, s * .068, sin(a_) * .322)), (.036, .125, .060), .006, (0, -a_, 0), 1, m="rubber")
        L.append(part("Wheel_" + k)); pv["Wheel_" + k] = q
    parts += L; parts += mirror(L, pv, pa, [o.name for o in L]); bs = d * .14; WH = {n: tuple(pv[n]) for n in pv if n.startswith("Wheel")}
    def motion():
        w = W2; v = .75; T = round(2 * pi * R / v, 4); c0 = (0, 0, .70); belt = lambda L, m: dict(Belt=saw(L, tuple(bs), m, "pos"))
        shake = lambda t, a: (.006 * a * sin(31 * t), .004 * a * sin(37 * t + 1), .003 * a * sin(43 * t)); idle = lambda t: ((0, 0, .003 * sin(w * t * 2 / 3)), (.15 * sin(w * t / 1.5), .2 * sin(w * t / 3), 0))
        wk = lambda t: ((-.02 + .012 * sin(w * t) * sin(w * t / 2), 0, .004 * sin(w * 5 * t / 2)), (.35 * sin(w * 4 * t / 2), .5 * sin(w * 3 * t / 2), .3 * sin(w * t))); wd = lambda t: ((0, 0, .008 * sin(2 * w * t / T)), (.9 * sin(w * t / T), .7 * sin(2 * w * t / T + 1), 0)); on = lambda t: val([(0, 0), (.9, 0), (1.5, 1), (3.8, 1), (4.4, 0)], t)[0]
        use = lambda t: ((.05 * val([(0, 0), (1.2, 0), (2, 1), (3.8, .8), (5, 0)], t)[0] + .005 * on(t) * sin(31 * t), .003 * on(t) * sin(37 * t), .002 * on(t) * sin(43 * t)), (.3 * on(t) * sin(29 * t), .4 * on(t) * sin(23 * t), .2 * on(t) * sin(17 * t)))
        bp = [(0, O0), (.15, (-.05, 0, .01)), (.5, (.02, .02, -.02)), (.9, (.04, .05, -.13)), (1.05, (.04, .05, -.11)), (1.25, (.04, .05, -.135)), (2.6, (.04, .05, -.135))]; bq = [(0, O0), (.15, (3, -2, 2)), (.5, (-3, 2, 3)), (.9, (-7, 6, 4)), (1.05, (-5, 4.5, 4)), (1.25, (-6.5, 5.5, 4)), (2.6, (-6.5, 5.5, 4))]
        fl = lambda s, a: (lambda t: ((0, s * .13 * val([(0, 0), (.4, 0), (.9, 1)], t)[0], 0 - a * val([(0, 0), (.4, 0), (.9, 1)], t)[0]), s * -24 * val([(0, 0), (.4, 0), (.9, 1), (1.05, .8), (1.25, 1)], t)[0]))
        M = dict(Idle=dict(length=3, loop=True, tracks=dict(rolling(3, 30, idle, c0, WH), Boom=K((0, O0), (1.5, (0, -1.2, 0)), (3, O0)), DrillDisc=dict(rot=[(0, O0), (1.4, (4, 0, 0)), (3, O0)])), events=[]),
            Walk=dict(length=T, loop=True, tracks=dict(rolling(T, 30, wd, c0, WH, 1), Boom=K((0, (0, -8, 0)), (T * .3, (0, -9.2, 0)), (T * .7, (0, -7.4, 0)), (T, (0, -8, 0)))), events=[]),
            Work=dict(length=2, loop=True, tracks=dict(rolling(2, 60, wk, c0, WH), Boom=dict(rot=dense(2, lambda t: rot(Y, 1.4 * sin(w * t / 2) + .5 * sin(w * 4 * t / 2)), 40)["rot"], ease="linear"), DrillDisc=spin(2, 3, 0), **belt(2, 8)), events=[(.2, "spark"), (.7, "steam"), (1.1, "spark"), (1.6, "spark")]),
            Use=dict(length=5, loop=False, tracks=dict(rolling(5, 130, use, c0, WH), Boom=K((0, O0), (.8, (0, -13, 0)), (1.6, (0, -9, 0)), (3.6, (0, 7, 0)), (3.9, (0, 5, 0)), (4.7, (0, -1.5, 0)), (5, O0)), DrillDisc=dict(rot=[(0, O0), (.9, (420, 0, 0)), (1.0, (500, 0, 0)), (3.8, (2900, 0, 0)), (5, (3240, 0, 0))]), **belt(5, 18)), events=[(.05, "beep"), (1.6, "thud"), (1.8, "spark"), (2.3, "steam"), (2.8, "spark"), (3.3, "spark"), (4.7, "thud")]),
            Deploy=dict(length=3, loop=False, tracks=dict(rolling(3, 45, lambda t: ((0, 0, val([(0, -.09), (.4, -.09), (1.2, .012), (1.45, -.006), (1.7, 0)], t)[0]), (0, val([(0, 0), (.4, 0), (.9, -1.5), (1.5, .4), (2.2, 0), (2.4, .9), (2.7, 0)], t)[0], 0)), c0, WH), Boom=K((0, (0, -54, 0)), (1.0, (0, -54, 0)), (1.15, (0, -57, 0)), (2.3, (0, 3.5, 0)), (2.55, (0, -1.5, 0)), (2.8, O0)), DrillDisc=K((0, O0), (2.1, O0), (3, (60, 0, 0)))), events=[(.05, "beep"), (.5, "steam"), (1.05, "thud"), (2.3, "thud"), (2.8, "beep")]),
            Break=dict(length=2.6, loop=False, tracks=dict(rolling(2.6, 52, body(bp, bq), c0, WH, 0, dict(Wheel_FL=fl(1, -.022))), Boom=K((0, O0), (.15, (0, -14, 0)), (.8, (0, -8.5, 0)), (.95, (0, -13, 0)), (1.2, (0, -10.5, 0))), DrillDisc=dict(rot=[(0, O0), (.12, (150, 0, 0)), (.2, (140, 0, 0)), (.9, (172, 0, 0)), (1.4, (168, 0, 0))])), events=[(.02, "flash"), (.12, "thud"), (.2, "spark"), (.9, "thud"), (1.3, "steam"), (1.9, "spark")]))
        return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Fx=(1.45, 0, .74), Out=(-1.75, 0, 0), Use=(-.6, 1.4, 0)), move=dict(Fx="Boom"), motion=motion, info=dict(walkSpeed=.75), size=4096, up=2)

def bot_builder():
    pv, pa = {}, {}; Nc = 14; Rw = .27; al = 360 / Nc; p = 2 * pi * Rw / Nc; hl = 5 * p; zc = .318; yt = .64
    # 하부: 두 궤도 사이의 낮은 차대와 궤도 틀
    loft([(.20, .56, .40, .10), (.32, .66, .46, .12), (.60, .60, .46, .12), (.70, .42, .42, .12)], "dark", .018); cyl((0, 0, .66), (0, 0, .76), .40, 44, .012, m="gun")
    for s in S1:
        y = s * yt; slab((0, y, 0), X, Z, cham(-.62, .62, .19, .48, .10), .20, "dark", .012, True); [cyl((x, y - .13, .175), (x, y + .13, .175), .105, 26, .010, m="gun") for x in np.linspace(-.42, .42, 4)]; [cyl((x, s * (yt + .13), .175), (x, s * (yt + .15), .175), .055, 18, .004, m="dark") for x in np.linspace(-.42, .42, 4)]
        slab((0, s * (yt + .105), 0), X * -s, Z, [(a * -s, b) for a, b in ((-.46, .27), (.46, .27), (.52, .36), (.44, .46), (-.44, .46), (-.52, .36))], .055, "shell", .014, bolts=.015, inset=.045)
        slab((0, y, 0), X, Z, [(-.90, .60), (-.84, .665), (.84, .665), (.98, .56), (1.0, .50), (.97, .49), (.82, .625), (-.82, .625), (-.88, .57)], .40, "shell", .010, True); [box((x, y, .675), (.26, .30, .015), .004, m="gun") for x in (-.5, 0, .5)]; box((.90, s * (yt + .0), .625), (.02, .20, .03), .003, (0, .7, 0), m="hazard"); box((-.66, s * .46, .44), (.20, .16, .16), .02, m="gun")
    lamp((-.67, .14, .46), .10, .035, "EmitRed", -X); lamp((-.67, -.14, .46), .10, .035, "EmitRed", -X); parts = [part("HullBody")]
    def link(c, ang, y): f = V((cos(ang), 0, -sin(ang))); n = V((sin(ang), 0, cos(ang))); c = V(c); r = (0, ang, 0); box(c + Y * y, (p * .90, .34, .040), 0, r, m="tread"); box(c + Y * y + n * .030 - f * p * .1, (.026, .33, .036), 0, r, m="dark"); box(c + Y * y - n * .035, (p * .45, .06, .05), 0, r, m="gun")
    A = []; y = yt
    for k in range(-1, 10): link((-hl + (k + .5) * p, 0, zc + Rw), 0, y)
    A.append(part("TrackTop_L")); pv["TrackTop_L"] = (0, y, zc + Rw)
    for k in range(0, 11): link((-hl + (k + .5) * p, 0, zc - Rw), pi, y)
    A.append(part("TrackLow_L")); pv["TrackLow_L"] = (0, y, zc - Rw)
    for nm, x, a0 in (("TrackFront_L", hl, 0), ("TrackRear_L", -hl, 180)):
        for k in range(-1, 7): a = rad(a0 + (k + .5) * al); link((x + sin(a) * Rw, 0, zc + cos(a) * Rw), a, y)
        q = V((x, y, zc)); cyl(q - Y * .07, q + Y * .07, .205, 28, .006, m="gun"); lathe(q, Y, [(.12, .06), (.19, .06), (.19, .10), (.12, .10)], "dark", 28); cyl(q - Y * .16, q + Y * .13, .085, 20, .008, m="dark")
        for j in range(Nc): a = rad(al * j); e = V((sin(a), 0, cos(a))); box(q + e * .215, (.034, .10, .045), 0, (0, a, 0), m="steel"); cyl(q + e * .155 + Y * .098, q + e * .155 + Y * .112, .012, 6, m="steel")
        A.append(part(nm)); pv[nm] = q
    # 앞 흙밀이판
    for s in S1: taper((.56, s * .36, .36), (1.12, s * .36, .24), [(0, .045, .07, .02), (1, .04, .055, .02)], "dark", Y, .010)
    slab((1.14, 0, 0), Y, Z, cham(-.88, .88, .06, .44, .03), .05, "paint2", .010); slab((1.185, 0, 0), Y, Z - X * .25, [(-.88, .03), (.88, .03), (.88, .10), (-.88, .10)], .03, "steel", .006); [slab((1.12, k, 0), X, Z, [(-.06, .10), (.02, .08), (.02, .42), (-.03, .42)], .04, "gun", .006, True) for k in (-.6, -.36, .36, .6)]; [box((1.194, k, .33), (.008, .16, .06), .002, m="hazard") for k in (-.68, .68)]; B = part("Blade"); pv["Blade"] = (.56, 0, .36)
    # 윗몸: 앞이 좁고 뒤가 무거운 회전대, 뒤에 자재 꽂이
    loft([(.76, .42, .40, .12, -.08, 0), (.94, .48, .46, .14, -.10, 0), (1.52, .42, .46, .14, -.08, 0), (1.76, .28, .34, .11, -.10, 0)], "dark", .018); slab((.36, 0, 1.30), Y, Z - X * .22, [(-.22, -.40), (.22, -.40), (.32, -.20), (.32, .18), (.20, .36), (-.20, .36), (-.32, .18), (-.32, -.20)], .08, "shell", .020, bolts=.018, inset=.06); slab((.435, 0, 1.18), Y, Z - X * .22, rect(.34, .24, .06), .025, "paint2", .010); lamp((.44, 0, 1.43), .24, .026, "EmitCoil", V((1, 0, .22)))
    loft([(.88, .20, .44, .08, -.72, 0), (1.0, .26, .54, .10, -.74, 0), (1.42, .26, .54, .10, -.74, 0), (1.56, .18, .44, .08, -.70, 0)], "shell", .020); slab((-1.0, 0, 1.21), -Y, Z, rect(.70, .32, .07), .035, "paint2", .012, bolts=.017, inset=.05); [box((-1.04, s * .22, 1.21), (.01, .14, .05), .002, m="hazard") for s in S1]
    for s in S1: grille((-.10, s * .462, 1.18), X * -s, Z, .34, .30, 7, .028); lamp((-.10, s * .455, 1.42), .16, .024, "EmitCoil", Y * s)
    box((-.80, 0, 1.60), (.30, .96, .08), .014, m="gun"); [slab((-.80 + x, 0, 1.98), Y, Z, [(-.48, -.40), (-.42, -.40), (-.42, .0), (.42, .0), (.42, -.40), (.48, -.40), (.48, .06), (-.48, .06)], .04, "dark", .008, True) for x in (-.12, .12)]
    for yy, h, r in ((-.34, 2.52, .055), (-.21, 2.40, .055), (-.08, 2.58, .055)): tube((-.80, yy, 1.62), (-.80, yy, h), r, r * .78, "steel", 20, 0)
    [box((-.80 + e, .22, 2.02), (.018, .20, .86), .003, m="gun") for e in (-.075, .075)]; box((-.80, .22, 2.02), (.15, .018, .86), .003, m="gun"); [cyl((-.42, s * .20, 1.70), (-.44, s * .20, 1.98), .045, 20, .006, m="dark") for s in S1]
    for s in S1: drum((.10, s * .46, 1.50), Y, .20, .10, "gun", "dark", 32, .012); [slab((.40, s * .62 + e * .05, 1.14), X, Z, [(-.30, .16), (-.30, -.12), (.03, -.05), (.05, .05)], .03, "gun", .006, True) for e in S1]; box((.10, s * .53, 1.12), (.22, .20, .20), .02, m="dark")
    parts.append(part("Torso")); pv["Torso"] = (0, 0, .76)
    cyl((.10, 0, 1.72), (.10, 0, 1.92), .06, 22, .006, m="gun"); loft([(-.02, .14, .06, .03, 0, 1.99), (.10, .24, .085, .04, 0, 1.99), (.22, .22, .070, .03, 0, 1.98)], "paint2", .012, "x"); slab((.215, 0, 1.985), Y, Z, rect(.22, .085, .02), .018, "rubber", .004); [lens((.238, y_, 1.985), r) for y_, r in ((.055, .030), (-.025, .018))]; lamp((.238, -.080, 1.985), .024, .05, "EmitCoil"); [lamp((.226, s * .165, 1.985), .07, .08) for s in S1]; cyl((.02, 0, 2.06), (.02, 0, 2.10), .045, 20, .005, m="dark"); cyl((.02, 0, 2.095), (.02, 0, 2.17), .032, 20, .006, m="EmitAmber"); parts.append(part("Head")); pv["Head"] = (.10, 0, 1.90); pa["Head"] = "Torso"
    a, b, w = V((.10, .64, 1.50)), V((.72, .66, 2.10)), V((1.38, .66, 1.40)); f = (w - b).normalized(); g = (b - a).normalized(); h = f.cross(Y)
    drum(a, Y, .20, .24, "dark", "gun", 36, .016); taper(a, b, [(0, .08, .15, .05), (1, .07, .11, .04)], "dark", Y, .014); taper(a, b, [(.16, .115, .17, .06), (.40, .125, .165, .06), (.76, .11, .13, .05), (.86, .09, .10, .04)], "shell", Y, .018); slab(a.lerp(b, .5) + Y * .122, -X, Z - X * -1, rect(.18, .24, .05), .024, "paint2", .010, bolts=.012, inset=.035); drum(b, Y, .135, .25, "gun", "dark", 32, .012); P1 = V((.03, .66, 1.77)); [slab(P1 + Y * e * .055, X, Z, [(-.05, .05), (.05, .05), (.20, -.16), (-.03, -.18)], .028, "gun", .006, True) for e in S1]; Q2 = V((.53, .66, 1.75)); [slab(Q2 + Y * e * .055, X, Z, [(-.05, -.05), (.05, -.04), (.04, .12), (-.08, .10)], .028, "gun", .006, True) for e in S1]; A.append(part("Arm_L_01"))
    taper(b - f * .28, w, [(0, .05, .06, .025), (.22, .075, .11, .04), (1, .065, .085, .03)], "dark", Y, .012); taper(b, w, [(.16, .10, .125, .045), (.34, .115, .14, .05), (.74, .10, .11, .04), (.86, .08, .08, .03)], "shell", Y, .016); drum(w, Y, .095, .21, "gun", "dark", 28, .010); hose([b + V((.10, .13, .0)), b + V((.30, .16, -.10)), w + V((-.14, .14, .16)), w + V((0, .11, .02))], .022); A.append(part("Arm_L_02")); q1 = b - f * .24
    def ram2(p0, q0, r, nm, o1, o2): cyl(p0, p0.lerp(q0, .56), r, 20, .006, m="dark"); cyl(p0.lerp(q0, .50), p0.lerp(q0, .59), r * 1.16, 20, .005, m="gun"); cyl(p0 - Y * .065, p0 + Y * .065, r * .8, 16, m="steel"); A.append(part("RamA_L_" + nm)); pv["RamA_L_" + nm] = p0; pa["RamA_L_" + nm] = o1; cyl(q0, p0.lerp(q0, .16), r * .55, 16, m="steel"); cyl(q0 - Y * .075, q0 + Y * .075, r * .75, 16, m="gun"); A.append(part("RamB_L_" + nm)); pv["RamB_L_" + nm] = q0; pa["RamB_L_" + nm] = o2
    ram2(P1, q1, .046, "0", "Arm_L_01", "Arm_L_02"); ram2(V((.40, .66, 1.14)), Q2, .048, "1", "Torso", "Arm_L_01")
    for k in ("TrackTop_L", "TrackLow_L", "TrackFront_L", "TrackRear_L"): pa[k] = "HullBody"
    pv.update(Arm_L_01=a, Arm_L_02=b); pa.update(Arm_L_01="Torso", Arm_L_02="Arm_L_01", Torso="HullBody"); parts += [B] + A; parts += mirror(A, pv, pa, [o.name for o in A])
    # 왼손: 큰 집게, 오른손: 박는 망치
    drum(w, Y, .075, .14, "dark", "gun", 24, .008); cyl(w - Z * .04, w - Z * .16, .085, 26, .008, m="gun"); cyl(w - Z * .15, w - Z * .20, .115, 28, .008, m="dark"); box(w - Z * .23, (.26, .24, .09), .02, m="shell"); lamp(w + V((0, .123, -.23)), .10, .020, "EmitCoil", Y); parts.append(part("Tool_L")); pv["Tool_L"] = w; pa["Tool_L"] = "Arm_L_02"
    for e, n in ((1, "A"), (-1, "B")):
        c = w + V((e * .10, 0, -.26)); drum(c, Y, .045, .30, "gun", "dark", 20, .006)
        for y_ in (-.09, .09): slab(c + Y * y_, X * e, Z, [(-.03, .03), (.06, .02), (.17, -.12), (.18, -.26), (.07, -.42), (-.07, -.47), (-.085, -.44), (.0, -.36), (.075, -.25), (.07, -.14), (-.01, -.04)], .055, "dark", .009, True)
        slab(c, X * e, Z, [(.10, -.02), (.20, -.12), (.21, -.27), (.12, -.38), (.09, -.36), (.165, -.255), (.155, -.135), (.07, -.03)], .25, "shell", .010, True); parts.append(part("Grab_" + n)); pv["Grab_" + n] = c; pa["Grab_" + n] = "Tool_L"
    m = V((w.x, -w.y, w.z)); drum(m, Y, .075, .14, "dark", "gun", 24, .008); loft([(m.z - .46, .10, .10, .04, m.x, m.y), (m.z - .40, .125, .125, .045, m.x, m.y), (m.z - .14, .125, .125, .045, m.x, m.y), (m.z - .06, .08, .09, .03, m.x, m.y)], "shell", .014); cyl(m - Z * .44, m - Z * .54, .085, 26, .008, m="gun"); [cyl(m + V((0, e * .145, -.12)), m + V((0, e * .145, -.42)), .030, 16, .005, m="dark") for e in S1]; lamp(m + V((.128, 0, -.24)), .07, .030, "EmitCoil"); box(m + V((.128, 0, -.36)), (.006, .14, .04), .002, m="hazard"); parts.append(part("Tool_R")); pv["Tool_R"] = m; pa["Tool_R"] = "Arm_R_02"
    cyl(m - Z * .30, m - Z * .72, .050, 22, .004, m="steel"); cyl(m - Z * .70, m - Z * .78, .095, 24, .012, m="dark"); cyl(m - Z * .57, m - Z * .60, .062, 22, .004, m="gun"); parts.append(part("Bit")); pv["Bit"] = m - Z * .50; pa["Bit"] = "Tool_R"
    def motion():
        w_ = W2; pit = al; tr = lambda L, n: {k + s: v for s in ("L", "R") for k, v in (("TrackTop_", saw(L, (p, 0, 0), n, "pos")), ("TrackLow_", saw(L, (-p, 0, 0), n, "pos")), ("TrackFront_", saw(L, (0, pit, 0), n, "rot")), ("TrackRear_", saw(L, (0, pit, 0), n, "rot")))}
        arm = lambda s, k1, k2, k3: {f"Arm_{s}_01": K(*[(t, (0, v, 0)) for t, v in k1]), f"Arm_{s}_02": K(*[(t, (0, v, 0)) for t, v in k2]), f"Tool_{s}": K(*[(t, (0, v, 0)) for t, v in k3])}; grab = lambda *k: dict(Grab_A=K(*[(t, (0, -v, 0)) for t, v in k]), Grab_B=K(*[(t, (0, v, 0)) for t, v in k])); hit = lambda ts: dict(Bit=dict(pos=[(0, O0)] + [q for t in ts for q in ((round(t - .10, 3), (0, 0, .11)), (round(t, 3), (0, 0, -.05)), (round(t + .08, 3), O0))]))
        hs = [round(.25 * k + .15, 3) for k in range(12)]; v = .5; T = round(10 * p / v, 4); f_ = lambda t, L, n, a: a * sin(w_ * n * t / L); us = [2.6, 2.9, 3.2, 3.5, 3.8]
        shut = [(0, 0), (.4, 26), (.8, 26), (1.05, -11), (1.15, -8), (3, 0)]
        M = dict(Idle=dict(length=4, loop=True, tracks=dict(Torso=K((0, O0), (1.4, (0, 0, 3)), (3, (0, 0, -2.5)), (4, O0)), Head=K((0, O0), (.6, (0, 6, 32)), (1.5, (0, 6, 32)), (2.1, (0, 2, -36)), (3.2, (0, 2, -36)), (4, O0)), **arm("L", [(0, 0), (2, 2), (4, 0)], [(0, 0), (1.7, -3), (4, 0)], [(0, 0), (2.4, 4), (4, 0)]), **arm("R", [(0, 0), (2.3, 1.5), (4, 0)], [(0, 0), (1.9, -2), (4, 0)], [(0, 0), (4, 0)]), **grab((0, 0), (.8, 9), (1.3, 0), (4, 0))), events=[]),
            Walk=dict(length=T, loop=True, tracks=dict(tr(T, 10), Torso=dict(rot=dense(T, lambda t: rot(X, f_(t, T, 2, .5)) @ rot(Y, f_(t, T, 3, .5)), 30)["rot"], ease="linear"), Blade=K((0, (0, -9, 0)), (T / 2, (0, -10, 0)), (T, (0, -9, 0))), **arm("L", [(0, -10), (T / 2, -8.5), (T, -10)], [(0, 20), (T / 2, 18), (T, 20)], [(0, -10), (T, -10)]), **arm("R", [(0, -10), (T / 2, -11), (T, -10)], [(0, 20), (T / 2, 21), (T, 20)], [(0, -10), (T, -10)])), events=[]),
            Work=dict(length=3, loop=True, tracks=dict(Torso=dict(rot=dense(3, lambda t: rot(Z, 4 * sin(w_ * t / 3)) @ rot(Y, .5 * sin(w_ * 12 * t / 3)), 72)["rot"], ease="linear"), Head=K((0, (0, 14, -14)), (1.5, (0, 14, 12)), (3, (0, 14, -14))), **arm("R", [(0, 14), (1.5, 17), (3, 14)], [(0, -8), (1.5, -6), (3, -8)], [(0, -6), (1.5, -11), (3, -6)]), **hit(hs), **arm("L", [(0, 10), (.9, 16), (1.2, 15), (2.1, -16), (2.3, -13), (3, 10)], [(0, -4), (.9, -8), (1.2, -8), (2.1, -4), (2.3, -6), (3, -4)], [(0, -6), (.9, -8), (1.2, -7), (2.1, 20), (3, -6)]), **grab((0, 20), (.8, 24), (1.1, -10), (1.2, -7), (2.2, -7), (2.6, 24), (3, 20))), events=[(t, "thud") for t in hs[::2]] + [(1.15, "spark"), (2.0, "steam")]),
            Use=dict(length=5, loop=False, tracks=dict(Torso=K((0, O0), (.9, (0, 4, -10)), (1.5, (0, 4, -10)), (2.4, (0, -1, 8)), (4.0, (0, -1, 8)), (5, O0)), Head=K((0, O0), (.6, (0, 16, 14)), (1.6, (0, 16, 14)), (2.4, (0, 14, -18)), (4, (0, 14, -18)), (5, O0)), **arm("L", [(0, 0), (.9, 18), (1.05, 16), (1.5, 16), (2.6, -20), (2.8, -17), (4.1, -17), (5, 0)], [(0, 0), (.9, -6), (1.5, -6), (2.6, -2), (4.1, -2), (5, 0)], [(0, 0), (.9, -12), (1.5, -12), (2.6, 19), (4.1, 19), (5, 0)]), **grab((0, 0), (.6, 28), (1.1, 28), (1.4, -11), (1.5, -8), (4.2, -8), (4.7, 16), (5, 0)), **arm("R", [(0, 0), (1.4, -8), (2.3, 15), (2.4, 14), (3.9, 15), (5, 0)], [(0, 0), (1.4, 6), (2.3, -7), (3.9, -6), (5, 0)], [(0, 0), (1.4, 2), (2.3, -8), (3.9, -9), (5, 0)]), **hit(us)), events=[(.05, "beep"), (1.4, "thud")] + [(t, "thud") for t in us] + [(2.9, "spark"), (3.5, "spark"), (4.1, "steam")]),
            Deploy=dict(length=3.6, loop=False, tracks=dict(Torso=K((0, O0), (.7, O0), (1.5, (0, 0, 9)), (2.4, (0, 0, -3)), (3.2, O0)), Head=dict(pos=[(0, (0, 0, -.16)), (.3, (0, 0, -.16)), (.9, (0, 0, .01)), (1.1, O0)], rot=[(0, O0), (1.1, O0), (1.5, (0, 0, 30)), (2.2, (0, 0, -30)), (3, O0)]), Blade=K((0, (0, -38, 0)), (.5, (0, -38, 0)), (1.0, (0, 1, 0)), (1.15, (0, -3, 0)), (1.3, O0)), **arm("L", [(0, -34), (1.0, -34), (2.2, 5), (2.45, -2), (2.7, 0)], [(0, 62), (1.2, 62), (2.6, -6), (2.85, 2), (3.1, 0)], [(0, -26), (1.6, -26), (2.9, 4), (3.2, 0)]), **arm("R", [(0, -34), (1.25, -34), (2.5, 5), (2.75, -2), (3.0, 0)], [(0, 62), (1.45, 62), (2.9, -6), (3.15, 2), (3.4, 0)], [(0, -26), (1.9, -26), (3.2, 4), (3.5, 0)]), **grab((0, -9), (2.4, -9), (2.9, 24), (3.4, 0))), events=[(.05, "beep"), (.4, "steam"), (1.0, "thud"), (2.2, "thud"), (2.5, "thud"), (3.5, "beep")]),
            Break=dict(length=3, loop=False, tracks=dict(HullBody=dict(rot=[(0, O0), (.12, (0, -1.0, 0)), (.3, O0), (1.4, O0), (1.5, (0, .5, 0)), (1.7, O0)]), Torso=K((0, O0), (.12, (0, -4, 6)), (1.35, (0, 6, 16)), (1.55, (0, 3.5, 18)), (1.8, (0, 5, 18))), Head=dict(rot=[(0, O0), (.2, (0, -14, 30)), (1.4, (0, 18, 4)), (1.6, (0, 30, -6)), (1.8, (0, 25, -4))]), **arm("L", [(0, 0), (.2, -12), (1.3, 21), (1.5, 16), (1.7, 19)], [(0, 0), (.2, -8), (1.35, 8), (1.6, 2), (1.8, 4)], [(0, 0), (1.3, -14), (1.6, -24), (1.9, -18)]), **arm("R", [(0, 0), (.3, 6), (1.5, 24), (1.7, 19), (1.9, 21)], [(0, 0), (.3, -10), (1.6, 6), (1.9, 3)], [(0, 0), (1.5, -20), (1.8, -34), (2.1, -28)]), **grab((0, 0), (.3, 20), (1.4, 8), (1.6, 30), (1.8, 26)), Bit=dict(pos=[(0, O0), (.15, (0, 0, .11)), (.25, (0, 0, -.05)), (1.5, (0, 0, .04))]), Blade=K((0, O0), (.6, O0), (.9, (0, 4, 0)))), events=[(.02, "flash"), (.05, "spark"), (.6, "steam"), (1.35, "thud"), (1.5, "thud"), (2.0, "spark")]))
        rams(M, [(f"RamA_{s}_{k}", f"RamB_{s}_{k}") for s in ("L", "R") for k in "01"], 30); return M
    return dict(parts=parts, pivots=pv, parent=pa, points=dict(Grab=w - Z * .55, Fx=m - Z * .80, Use=(0, 1.5, 0), Sensor=(.28, 0, 1.985)), move=dict(Grab="Tool_L", Fx="Tool_R", Sensor="Head"), motion=motion, info=dict(walkSpeed=.5), size=4096, up=2)

ALL = "drone_scout drone_cargo drone_combat drone_repair bot_mule bot_crawler bot_sentry mech_loader bot_miner bot_builder".split()
if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]; root, size = A[0], int(A[1]); want = A[2].split(",") if len(A) > 2 and A[2] != "all" else ALL; views = A[3].split(",") if len(A) > 3 and A[3] != "-" else []; films = [(c.split(":")[0], int(c.split(":")[1])) for c in A[4].split(",")] if len(A) > 4 else []
    if not size: gk._bake = clay
    for n in want:
        start(); kw = globals()[n](); s = kw.pop("size")
        if size < 0:                                                                      # 이미 구운 것을 열어 동작만 다시 쓰고 그린다
            bpy.ops.wm.open_mainfile(filepath=f"{root}/{n}/{n}.blend"); redo(n, f"{root}/{n}", kw["motion"], kw["info"], views, films); continue
        done(n, root=root, size=min(size, s), views=views, films=films, **kw)
