"""군체 짐승 셋(runner, spitter, siege)이 함께 쓰는 도우미. creature_kit은 고치지 않는다.
  tree(HI)            살의 겉면을 기억한다. 아래 도구가 판을 살 위에 앉힌다
  sheet / limb        살 속의 점과 바깥 방향만 주면 겉면을 찾아 갑각판을 앉힌다(틈 gap)
  toes                굵은 발가락과 발톱 / relief·masks 힘살 결, 주름, 핏줄 / paint 한 종족의 재질
  split               부위 파괴용으로 갑각을 따로 물체로 나눈다 / patch 나눈 뒤 json을 맞춘다"""
from creature_kit import *
import creature_kit as K, creature_swell as SW
clip, gait, swell = SW.clip, SW.gait, SW.swell
save = lambda *a, **k: K.save(*a, **k)
SH, CL, ST = {}, [], {}
FX = dict(up=(1, 0, 0)); L = dict(sym=True); Z = (0, 0, 0)
def tree(HI): ST["t"] = bvh(HI)
def on(p, n, gap=0., far=2.5, back=.05):
    """살 속의 점 p에서 n 쪽 겉면 + gap."""
    n = V(n).normalized(); h = ST["t"].ray_cast(V(p), n, far)[0]; return (h if h else V(p) + n * back) + n * gap
_horn = K.horn
def horn(*a, **k):
    """도구의 horn은 뿌리가 열려 원점에서 멀면 앞뒤가 뒤집힐 때가 있어 다시 맞춘다."""
    i = len(PARTS); _horn(*a, **k)
    for o in PARTS[i:]:
        P = getP(o); q = P[tris(o.data)] - P.mean(0)
        if np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2])) < 0: o.data.flip_normals()
def sheet(key, bone, rows, t, nu, nv, **kw):
    """rows = [(살 속의 점, 바깥 방향, 반폭, 휜 반지름, 틈)…]."""
    kw.setdefault("lip", bool(kw.get("lift"))); up = all(abs(p[1]) + abs(n[1]) < 1e-6 and n[2] > 0 for p, n, *_ in rows)
    SH[key] = shell([(tuple(on(p, n, g + (ridge_(p, n, w, r) if up else 0))), n, w, r) for p, n, w, r, g in rows], bone, t, nu, nv, **kw); return SH[key]
def ridge_(p, n, w, r):
    """등 가운데 판: 양옆 힘살이 가운데보다 높으면 그만큼 판을 올린다. 살이 판을 뚫고 나오지 않게."""
    n = V(n).normalized(); d0 = (on(p, n) - V(p)).dot(n); m = 0.
    for s in (.15, .3, .42, .55):
        y = w * s; h = ST["t"].ray_cast(V((p[0], y, p[2])) + n * (d0 + .6 * w), -n, 1.2 * w)[0]
        if h: m = max(m, (h - V(p)).dot(n) + r - math.sqrt(max(r * r - y * y, 0)) - d0)
    return min(m, .20 * w)
def check():
    """굽기 전 검사: 땅 밑으로 내려간 판, 살에 묻힌 판, 살에서 뜬 판."""
    s = max(o.location.z + getP(o)[:, 2].max() for o in PARTS); bad = [(o.name, round(float(getP(o)[:, 2].min()) * 1000)) for o in PARTS if getP(o)[:, 2].min() < -.004]; log("땅 밑 조각(mm)", bad)
    for k, sh in SH.items():
        P = getP(sh.o); N = getN(sh.o.data); T = ST["t"]; q = [T.find_nearest(V(p)) for p in P]; far = np.array([x[3] for x in q]); bur = np.mean([(V(p) - x[0]).dot(x[1]) < -.004 * s for p, x in zip(P, q)])
        if bur > .45 or far.max() > .10 * s: log("판", k, "묻힘", round(float(bur), 2), "가장 뜬 곳(mm)", round(float(far.max()) * 1000))
def limb(key, bone, rows, out, t, nu, nv, fit=1.1, to=None, **kw):
    """뼈를 감싸는 판. rows = [(뼈 위의 자리, 틈, 반폭)…]. 휜 정도는 살의 굵기를 따른다. to = 판이 붙을 뼈(부위 파괴용 갑각 뼈)."""
    a, b = BONES[bone][1], BONES[bone][2]; u = (b - a).normalized(); n = V(out); n = (n - u * n.dot(u)).normalized(); R = []
    D = [(on(a + (b - a) * s, n, 0, (b - a).length) - a - (b - a) * s).length for s, _, _ in rows]; md = float(np.median(D))
    for (s, g, w), d in zip(rows, D): d = min(max(d, .6 * md), 1.22 * md) + g; R.append((tuple(a + (b - a) * s + n * d), tuple(n), w, max(d * fit, w / 2.3)))      # 관절 둘레에서 이웃 살을 맞혀 판이 뜨지 않게 한다
    kw.setdefault("lip", bool(kw.get("lift"))); SH[key] = shell(R, to or bone, t, nu, nv, **kw); return SH[key]
def toes(B, at, spec, bone, sym=True, nail=1.):
    """spec = [(각도, 길이, 굵기)…]. 발톱은 CL에 모은다."""
    for a, l, r in spec:
        d = V((math.cos(rad(a)), math.sin(rad(a)), 0)); p = V((at[0], at[1], 0)); q = lambda t, z: tuple(p + d * l * t + V((0, 0, z * r))); k = dict(bones=[bone], sym=sym)
        B.tube([q(.05, 1.75), q(.42, 1.80), q(.78, 1.25), q(1.05, .95)], [r * 1.05, r * .98, r * .92, r * .72], r * .4, **k); B.ball(q(.72, .70), (r * 1.15, r * 1.08, r * .70), r * .3, **k); B.ball(q(.40, 2.15), r * .80, r * .5, **k); CL.append(([q(.86, 1.32), q(.86 + .36 * nail, 1.36), q(.86 + .72 * nail, .16)], r * .90, bone, sym))
def claws(sides=6):
    for p, r, bn, sy in CL: horn(p, [r, r * .8, r * .12], bn, "claw", sides, 1, .8, sym=sy)
def eyes(L_, bone="Head", seg=8):
    """L_ = [(대강의 자리, 반지름, 보는 방향)…]. 살에 반쯤 묻는다."""
    E = []
    for c, r, d in L_: d = V(d).normalized(); h = ST["t"].ray_cast(V(c) + d * 6 * r, -d, 14 * r)[0] or V(c); E.append((tuple(h - d * r * .30), tuple(d), r))
    ST["eyes"] = E; return E
def relief(s, folds=(), veins=(), smooth=()):
    """s = 크기 배율(전사체 1). folds = [(자리, 축, 폭, 간격, 깊이)…], veins = [점들…], smooth = 결을 넣지 않을 구역."""
    def f(R):
        w = R.w; bare = np.clip(sum(w.get(k, 0) for k in smooth) + w.get("mouth", 0), 0, 1); h = 1 - bare; d = .0016 * s * R.fbm(.09 * s, 2, 1) + h * s * (.0032 * R.fiber(.013 * s, 16, 1, 3) + .0008 * R.fiber(.006 * s, 16, 1, 5))
        for c, d_, r_ in ST.get("eyes", ()): q = np.linalg.norm(R.P - arr(c), axis=1); q = np.minimum(q, np.linalg.norm(R.P - arr(my(c)), axis=1)); d = d + .36 * r_ * np.exp(-((q - r_ * 1.12) / (.30 * r_)) ** 2)
        for at, ax, wd, st, dp in folds: d = d + dp * R.folds(at, ax, wd, st)
        for v in veins: d = d + .0030 * s * R.line(v, .0042 * s, True)
        for k in smooth: d = d + w.get(k, 0) * s * (.0035 * R.fiber(.05 * s, 3, 2, 8) - .0045 * sm(.18, .0, np.abs(R.fbm(.11 * s, 2, 12, .5))))   # 팽팽한 주머니의 핏줄 골
        d = d + w.get("mouth", 0) * .0022 * s * R.fiber(.012 * s, 5, 2, 5, True); return np.clip(d, -.010 * s, .009 * s)
    return f
def masks(s, sinew=(), extra=None):
    def f(R):
        q = sum(R.at(p, r) for p, r in sinew) if sinew else 0; m = dict(fib=np.clip(.5 + .62 * R.fiber(.013 * s, 16, 1, 3) + .2 * R.fiber(.006 * s, 16, 1, 5), 0, 1), sinew=np.clip(.95 * q, 0, 1), wet=R.w.get("mouth", 0) * np.ones(len(R.P), F32)); m.update(extra(R) if extra else {}); return m
    return f
def paint(u, dust_z, extra=(), wear=.95, dust=.42):
    """전사체와 같은 진홍 갑각, 뼈색 가장자리, 어두운 힘살."""
    check(); K.EMIT["EmitTeal"] = ((60, 225, 200), 1.5); K.EMIT["EmitViolet"] = ((150, 80, 255), 1.8)
    layers("body", [layer("muscle", base=(66, 23, 31), alt=(24, 9, 15), light=(132, 82, 74), rough=.38, u=u), layer("muscle", "sinew", base=(164, 118, 98), alt=(110, 60, 52), light=(196, 164, 132), rough=.26, u=u), *extra, layer("flesh", "wet", base=(92, 24, 40), alt=(44, 9, 20), u=u)], edge=.25)
    layers("shell", [layer("carapace", base=(112, 18, 25), alt=(50, 10, 17), edge=(182, 160, 124), rough=.46, wear=wear, u=u)], dust=((104, 78, 62), dust), dust_z=dust_z, cavity=.5, edge=.12)
    layers("horn", [layer("horn", base=(104, 40, 34), tip=(206, 186, 150), rough=.42, u=u)], edge=.2); layers("claw", [layer("horn", base=(70, 26, 26), tip=(196, 176, 140), rough=.38, u=u)], edge=.2, dust=((104, 78, 62), .3), dust_z=(0, dust_z[1] * .3)); layers("eye", [layer("eye", iris=(16, 58, 58), pupil=(3, 8, 10), white=(18, 10, 14), slit=.30, u=u)])
def count(): log("조각 삼각형", {m: sum(len(tris(o.data)) for o in PARTS if o.data.materials[0].name == m) for m in {o.data.materials[0].name for o in PARTS}})
def turn(d0, n0, d1, n1):
    """방향 d0·앞면 n0을 d1·n1로 보내는 자세 각도(끄덕임, 돌리기, 기울기)."""
    e = (basis_(V(d1), V(n1)) @ basis_(V(d0), V(n0)).transposed()).to_euler("XYZ"); return (-math.degrees(e.y), math.degrees(e.z), math.degrees(e.x))
def plus(a, b): return tuple(np.add(a, b))
def split(groups):
    """Mesh에서 뼈 묶음에 붙은 갑각을 떼어 따로 물체로 만든다. groups = {물체 이름: [뼈…]}. 부르는 때: 동작과 그림이 다 끝난 뒤, save 앞."""
    o = bpy.data.objects["Mesh"]; P = K.getP(o); tot = len(tris(o.data)); out = {}
    for n, bs in groups.items():
        ids = {o.vertex_groups[b].index for b in bs if b in o.vertex_groups}; pick(o); me = o.data; me.polygons.foreach_set("select", np.zeros(len(me.polygons), bool)); me.edges.foreach_set("select", np.zeros(len(me.edges), bool)); s = np.array([any(g.group in ids and g.weight > .5 for g in v.groups) for v in me.vertices]); me.vertices.foreach_set("select", s); fs = np.array([all(s[i] for i in p.vertices) for p in me.polygons]); me.polygons.foreach_set("select", fs)
        bpy.context.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); q = next(x for x in bpy.context.selected_objects if x is not o); q.name = q.data.name = n; bpy.context.view_layer.objects.active = q; bpy.ops.object.select_all(action="DESELECT"); q.select_set(True); bpy.ops.object.material_slot_remove_unused(); K.MARKS.append(q); out[n] = dict(triangles=len(tris(q.data)), bones=[b for b in bs if b in o.vertex_groups]); log("나눔", n, out[n]["triangles"])
    ST["split"] = dict(parts=out, triangles=tot, length=round(float(P[:, 0].max() - P[:, 0].min()), 3)); return out
def patch():
    f = f"{K.OUT}/{K.NAME}.json"; J = json.load(open(f, encoding="utf8")); J.update(ST["split"]); json.dump(J, open(f, "w", encoding="utf8"), ensure_ascii=False, indent=1)
