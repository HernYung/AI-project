"""감시체·지휘체·일꾼체·침투체가 같이 쓰는 군체 부품(creature_kit 위에 얹는다): 겹눈, 길이 방향으로 편 빛, 얇은 막, 자세 도우미."""
from creature_kit import *
import creature_kit as K
_sh, _vein, _dots, _horn = K.shell, K.glow_vein, K.glow_dots, K.horn
def horn(*a, **k):
    """도구의 horn은 뿌리가 열려 있어 원점에서 멀면 앞뒤가 뒤집힐 때가 있다. 제 가운데를 기준으로 다시 맞춘다."""
    i = len(PARTS); _horn(*a, **k)
    for o in PARTS[i:]:
        P = getP(o); q = P[tris(o.data)] - P.mean(0)
        if np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2])) < 0: o.data.flip_normals()

# ---------- 갑각 ----------
def shell(rows, bone, t=.012, nu=8, nv=5, **kw):
    """몸에 붙는 판은 안쪽 입술을 빼 면을 아낀다."""
    kw.setdefault("lip", bool(kw.get("lift"))); return _sh(rows, bone, t, nu, nv, **kw)
def shell_on(bone, rows, out, **kw):
    """뼈를 따라가는 판. rows = [(뼈 위의 자리, 뼈에서 떨어진 거리, 반폭, 휜 반지름)…]."""
    a, b = BONES[bone][1], BONES[bone][2]; u = (b - a).normalized(); n = V(out); n = (n - u * n.dot(u)).normalized(); return shell([(a + (b - a) * s + n * d, n, w, r) for s, d, w, r in rows], bone, **kw)

# ---------- 빛: UV의 가로(U)가 뿌리 0 → 끝 1, 세로(V)가 폭. 무늬가 흐르는 셰이더가 U를 민다 ----------
def _guv(o, uv): a = o.data.attributes.new("guv", "FLOAT2", "POINT"); a.data.foreach_set("vector", np.asarray(uv, F32).ravel())
def vein(sh, a0, a1, c, w=.0035, mat="EmitTeal", both=False, n=16, seed=1, up=.0009):
    k = len(PARTS); _vein(sh, a0, a1, c, w, mat, both, n, up, seed)
    for o in PARTS[k:]:      # 점은 한쪽 가장자리 전부, 이어서 맞은쪽 전부. 마디 수는 판이 꺾이는 자리에 따라 다르므로 점에서 센다
        P = getP(o); m = len(P) // 2; C = (P[:m] + P[m:]) / 2; u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); u = u / u[-1]; _guv(o, np.stack([np.tile(u, 2), np.repeat((0, 1), m)], 1))
def dots(sh, pts, r=.006, mat="EmitTeal", k=6):
    i = len(PARTS); _dots(sh, pts, r, mat, .0012, k); m = len(pts); u = np.repeat((np.arange(m) + .5) / m, k + 1); [_guv(o, np.stack([u, np.full(len(u), .5)], 1)) for o in PARTS[i:]]
def filament(pts, r, bone, mat="EmitViolet", sides=5, n=4):
    """빛나는 가는 신경 한 가닥(양 끝이 가늘다)."""
    C = spline(pts, [0] * len(pts), n)[0]; U = unit(np.gradient(C, axis=0)); S = K.side_of(U, (.2, .1, 1)); W = np.cross(U, S); m = len(C); u = np.linspace(0, 1, m); q = r * np.clip(4 * u * (1 - u), .1, 1) ** .6; P = [C[i] + q[i] * (S[i] * math.cos(a) + W[i] * math.sin(a)) for i in range(m) for a in np.arange(sides) * 2 * math.pi / sides]
    o = obj("glow", P, [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(m - 1) for k in range(sides)], mat); K._part(o, bone); _guv(o, [(a, k / sides) for a in u for k in range(sides)]); return o

# ---------- 겹눈: 육각 렌즈가 촘촘하고, 보는 쪽에 어두운 눈동자 점과 청록 고리가 있다 ----------
def k_facet(s, base=(18, 84, 84), dark=(5, 12, 18), rim=(70, 32, 58), size=.0075, rough=.13):
    e, r, c = s.cell(size, .06); t = s.attr("t"); big = s.noise(size * 6, 4, dist=.8); col = s.mix(s.ramp(t, .16, .62), lin(base), lin(rim)); col = s.scale(col, s.add(1., s.var(r, .45), s.var(big, .7), s.mul(s.ramp(c, .5, .0), .35))); col = s.mix(s.ramp(t, .135, .10), col, lin(dark)); col = s.mix(s.mul(s.ramp(e, .10, .03), .85), col, lin(dark))
    return col, s.add(rough, s.mul(s.ramp(e, .10, .03), .35), s.var(big, .12)), s.mul(s.ramp(e, .0, .30), size * .10)
K.KIND["facet"] = k_facet
def pod(c, r, look, bone, seg=14, glow=.24): eye(c, r, look, bone, False, seg, glow, "EmitTeal")
def hood(c, r, look, bone, up=(0, 0, 1), lo=38, hi=158, w=1.05, t=.010, nu=7, nv=5, off=1.07, **kw):
    """눈 위를 덮는 눈꺼풀 갑각: 앞 위에서 뒤로 넘어간다."""
    l = V(look).normalized(); u = V(up); u = (u - l * u.dot(l)).normalized(); R = []
    for i, q in enumerate((.25, .82, 1., .85, .2)): a = rad(lo + (hi - lo) * i / 4); d = l * math.cos(a) + u * math.sin(a); R.append((V(c) + d * r * off, d, r * w * q, r * 1.06))
    return shell(R, bone, t, nu, nv, **kw)

# ---------- 막(한 겹): Unity에서 양면으로 그린다. 따로 된 재질 Membrane ----------
def sheet(ribs, W, nu=14, nv=6, bulge=0., out=None, holes=(), jag=.30, seed=5, mat="membrane"):
    """헐고 찢긴 막. ribs = [[점들]…](길이가 저마다 달라도 된다), W = 갈비마다 [뼈 이름들](마디 순서). 끝 가장자리는 줄마다 다른 길이로 해진다(jag = 가장 깊이 파인 비율).
    holes = [(칸, 세로줄 2~nv-2, 가로줄, 이어 뜯은 줄 수, 가로 반지름 m, 세로 반지름 m)…] 찢긴 구멍. bulge = 칸 가운데가 안으로 처지는 깊이, out(점) = 바깥 방향."""
    rj = random.Random(seed); C = [spline(r, [0] * len(r), 8)[0] for r in ribs]; m = len(ribs); nc = (m - 1) * nv + 1; P, A, E_, X = [], [], [], []; g = lambda c, k: c * (nu + 1) + k
    def at(i, a): x = a * (len(C[i]) - 1); j = min(int(x), len(C[i]) - 2); return C[i][j] + (C[i][j + 1] - C[i][j]) * (x - j)
    def wt(i, a):
        """마디 경계에서 부드럽게 섞는다."""
        n = len(W[i]); x = a * n - .5; j = int(math.floor(x)); f = float(sm(.15, .85, x - j)); lo, hi = min(max(j, 0), n - 1), min(max(j + 1, 0), n - 1); R = {W[i][lo]: 1 - f}; R[W[i][hi]] = R.get(W[i][hi], 0) + f; return R
    for c in range(nc):
        i, j = min(c // nv, m - 2), c - min(c // nv, m - 2) * nv; f = j / nv; q = 4 * f * (1 - f); cut = 1 - (0 if j in (0, nv) else jag * rj.choice((.12, .3, .45, .75, 1.)) * (.45 + .55 * q))
        for k in range(nu + 1):
            a = k / nu; b = a * (1 - (1 - cut) * a ** 1.5); p = at(i, b) * (1 - f) + at(i + 1, b) * f
            if bulge: p = p - np.asarray(out(p)) * bulge * q * math.sin(math.pi * min(1, a * .9 + .05))
            P.append(p); A.append(a); E_.append(abs(2 * f - 1) ** 6); w0, w1 = wt(i, b), wt(i + 1, b); X.append({z: w0.get(z, 0) * (1 - f) + w1.get(z, 0) * f for z in {*w0, *w1}})
    F = {(c, k): (g(c, k), g(c + 1, k), g(c + 1, k + 1), g(c, k + 1)) for c in range(nc - 1) for k in range(nu)}
    for i, j, k, n, ra, rb in holes:
        c = i * nv + j; mid = np.mean([P[g(c, r)] for r in range(k, k + n)], 0); ac = P[g(c + 1, k)] - P[g(c - 1, k)]; al = P[g(c, k + n)] - P[g(c, k - 1)]; ac, al = ac / np.linalg.norm(ac), al / np.linalg.norm(al); h = (n + 1) / 2
        for dc in (-1, 0):
            for r in range(k - 1, k + n): F.pop((c + dc, r), None)
        for dc in (-1, 0, 1):
            for r in range(k - 1, k + n + 1):
                if dc == 0 and k <= r < k + n: continue
                y = (r - (k + (n - 1) / 2)) / h; s = np.array((dc, y)); s = s / np.linalg.norm(s) * rj.uniform(.72, 1.22); v = g(c + dc, r); P[v] = mid + ac * s[0] * ra + al * s[1] * rb; A[v] = max(A[v], .95)
    use = sorted({v for f in F.values() for v in f}); new = {v: n for n, v in enumerate(use)}; P, A, E_, X = ([L[v] for v in use] for L in (P, A, E_, X)); F = [tuple(new[v] for v in f) for f in F.values()]
    o = obj("membrane", P, F, mat, {"t": A, "rib": E_}); N = getN(o.data)
    if out and float(sum(np.dot(n, out(p)) for n, p in zip(N, P))) < 0: o.data.flip_normals()
    a = o.data.attributes.new("memb", "BOOLEAN", "FACE"); a.data.foreach_set("value", [True] * len(F)); return K._part(o, None, {b: np.array([x.get(b, 0) for x in X]) for b in {b for x in X for b in x}})
def k_veil(s, base=(70, 36, 33), alt=(30, 16, 19), crust=(104, 82, 66), vein=(120, 34, 40), edge=(178, 146, 122), rough=.62):
    """침투체의 막: 마른 고치 껍질 같은 얼룩, 갈비에서 갈라져 나가는 도드라진 혈관, 끝과 찢긴 자리는 얇고 바랬다."""
    t, rb = s.attr("t"), s.attr("rib"); big, mid, fine, fib = s.noise(.13, 5, dist=1.2), s.noise(.030, 5, off=4, dist=.8), s.noise(.005, 4), s.noise(.022, 5, (1, 1, .2), .8); e = s.cell(.085, 1.2, (1, 1, .42))[0]; e2 = s.cell(.030, 1.1, (1, 1, .6))[0]; e3 = s.cell(.011, 1., (1, 1, .8))[0]
    v = s.clamp(s.add(s.ramp(e, .075, .0), s.mul(s.ramp(e2, .060, .0), .55), s.mul(s.ramp(e3, .05, .0), .22))); col = s.mix(s.ramp(big, .38, .62), lin(alt), lin(base)); th = s.ramp(s.add(t, s.var(mid, .16), s.var(fib, .08)), .84, 1.0)
    col = s.mix(s.mul(s.ramp(s.add(mid, s.var(big, .5)), .52, .70), .60), col, lin(crust)); col = s.scale(col, s.add(1., s.var(fib, 1.0), s.var(fine, .5))); col = s.mix(s.mul(v, .72), col, lin(vein)); col = s.mix(s.mul(th, .70), col, lin(edge)); col = s.mix(s.mul(s.ramp(rb, .3, .95), .55), col, lin(alt))
    return col, s.add(rough, s.var(big, .25), s.var(fine, .25), s.mul(v, -.16)), s.add(s.mul(v, .0024), s.var(mid, .0040), s.var(fib, .0024), s.var(fine, .0005))
K.KIND["veil"] = k_veil

# ---------- 재질 ----------
def hive_mats(dust=.30, dz=(.0, .6), base=(112, 18, 25), alt=(50, 10, 17), extra=(), wear=.95, facet=.0075):
    """한 종족의 색: 진홍 갑각과 뼈색 가장자리, 검붉은 살, 보랏빛 주머니."""
    layers("body", [layer("muscle", base=(66, 23, 31), alt=(24, 9, 15), light=(132, 82, 74), rough=.32), layer("muscle", "sinew", base=(150, 104, 88), alt=(96, 50, 46), light=(188, 154, 124), rough=.28), layer("flesh", "sac", base=(112, 44, 82), alt=(62, 18, 56), rough=.25), layer("muscle", "nerve", base=(116, 62, 78), alt=(54, 20, 40), light=(186, 140, 142), rough=.28), layer("flesh", "wet", base=(80, 18, 24), alt=(40, 8, 14)), *extra], edge=.25)
    layers("shell", [layer("carapace", base=base, alt=alt, edge=(182, 160, 124), rough=.47, wear=wear)], dust=((104, 78, 62), dust), dust_z=dz, cavity=.5, edge=.12); layers("eye", [layer("facet", size=facet)], cavity=0, edge=0)
    EMIT["EmitTeal"] = ((60, 225, 200), 1.5); EMIT["EmitViolet"] = ((150, 80, 255), 1.8)
def sockets(R, eyes, d, k=.07):
    """눈 둘레의 살을 도톰하게 세운다. eyes = [(가운데, 반지름)…]."""
    for c, r in eyes: q = np.linalg.norm(R.P - arr(c), axis=1); d = d + k * r * np.exp(-((q - r * 1.10) / (.26 * r)) ** 2)
    return d
def fib(R): return np.clip(.5 + .62 * R.fiber(.013, 16, 1, 3) + .2 * R.fiber(.006, 16, 1, 5), 0, 1)
def bend(a, b, l1, l2, pole):
    """두 마디(길이 l1, l2)가 a에서 b로 갈 때의 관절 자리. pole 쪽으로 굽는다."""
    a, b = V(a), V(b); d = b - a; D = min(d.length, (l1 + l2) * .995); u = d.normalized(); p = V(pole); p = (p - u * p.dot(u)).normalized(); c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D); return a + u * l1 * c + p * l1 * math.sqrt(max(0, 1 - c * c))
def hand(B, w, d, up, sc, bn, curl, thumb=1, nf=3, fl=(.055, .045, .034), r=.0135, spread=.026, sym=True, tag="hide"):
    """손: 손바닥과 긴 손가락 nf개, 맞서는 엄지 하나. d 뻗은 방향, up 손등 방향, curl 마디마다 굽는 각도(도), thumb 엄지가 붙는 쪽(±1). [(발톱 점들, 굵기, 뼈)…]를 돌려준다."""
    w, d, up = V(w), V(d).normalized(), V(up); up = (up - d * up.dot(d)).normalized(); s = d.cross(up); k = dict(bones=[bn], sym=sym, tag=tag); CL = []
    B.tube([tuple(w - d * .01 * sc), tuple(w + d * .036 * sc), tuple(w + d * .080 * sc)], [(.026 * sc, .022 * sc), (.040 * sc, .023 * sc), (.041 * sc, .018 * sc)], .014, tuple(up), **k)
    for i in range(nf + 1):
        if i == nf: p, e, L = w + (d * .022 + s * thumb * .032 - up * .006) * sc, (d * .70 + s * thumb * .80 - up * .20).normalized(), fl[:2]; ax = e.cross(-up * .7 - s * thumb * .7).normalized()
        else: g = i - (nf - 1) / 2; p, e, L = w + (d * .074 + s * g * spread) * sc, (d + s * g * .17).normalized(), fl; ax = -s
        P = [p - e * .012 * sc]; q = r * sc * (1.06 if i == nf else 1)
        for j, l in enumerate(L): P.append(P[-1] + e * (l * (1 - .10 * abs(i - 1 if i < nf else 0)) + (.012 if j == 0 else 0)) * sc); e = Quaternion(ax, rad(curl * (1 if i < nf else .7))) @ e
        B.tube([tuple(x) for x in P], [q * (1.06 - .11 * j) for j in range(len(P))], .006, tuple(up), n=4, **k); [B.ball(tuple(x + up * q * .15), q * (1.12 - .08 * j), .006, **k) for j, x in enumerate(P[1:-1])]; CL.append(([tuple(P[-1] - e * q * .6), tuple(P[-1] + e * q * 1.4 + up * q * .1), tuple(P[-1] + e * q * 3.4 - up * q * .6)], q * .80, bn))
    return CL
def claws(CL, sym=True): [horn(p, [r, r * .8, r * .10], bn, "claw", 6, 2, .8, sym=sym) for p, r, bn in CL]
def piece_count(): log("조각 삼각형", {m: sum(len(tris(o.data)) for o in PARTS if o.data.materials[0].name == m) for m in {o.data.materials[0].name for o in PARTS}})

#ANIM ---------- 동작 도우미 ----------
def after_load():
    """load() 바로 뒤: 빛 조각의 UV를 길이 방향으로 되돌리고, 막 면에 Membrane 재질을 준다."""
    o = bpy.data.objects["Mesh"]; me = o.data; nl = len(me.loops); vi = np.empty(nl, np.int32); me.loops.foreach_get("vertex_index", vi); mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt); lm = np.repeat(mi, lt); a = me.attributes.get("guv")
    if a:
        g = np.empty(len(me.vertices) * 2, F32); a.data.foreach_get("vector", g); g = g.reshape(-1, 2); uv = np.empty(nl * 2, F32); me.uv_layers[0].uv.foreach_get("vector", uv); uv = uv.reshape(-1, 2); em = np.isin(lm, [i for i, m in enumerate(me.materials) if m.name.split(".")[0] in EMIT]); uv[em] = g[vi[em]]; me.uv_layers[0].uv.foreach_set("vector", uv.ravel()); me.attributes.remove(me.attributes["guv"]); log("빛 UV를 길이 방향으로", int(em.sum()), "U 범위", uv[em, 0].min().round(2), uv[em, 0].max().round(2))
    a = me.attributes.get("memb")
    if a:
        v = np.empty(len(me.polygons), bool); a.data.foreach_get("value", v); m = me.materials[0].copy(); m.name = "Membrane"; me.materials.append(m); mi[v] = len(me.materials) - 1; me.polygons.foreach_set("material_index", mi); me.attributes.remove(me.attributes["memb"]); log("막 면", int(v.sum()), [m.name for m in me.materials])
    me.update()
_solve = K.solve
def solve(p):
    """자세를 더하다 보면 다리의 '몸에 매임'(여섯째 값)이 1을 넘을 수 있어 0~1로 자른다."""
    return _solve({k: ((*v[:5], min(1., max(0., v[5]))) if len(v) == 6 else v) for k, v in p.items()})
K.solve = solve
def add(*P):
    """자세들을 더한다."""
    R = {}
    for p in P:
        for k, v in p.items(): n = max(len(v), len(R.get(k, ()))); a = np.zeros(n); a[:len(v)] = v; b = np.zeros(n); b[:len(R.get(k, ()))] = R.get(k, ()); R[k] = tuple(a + b)
    return R
def mir(q):
    """왼쪽 자세 {뼈: (끄덕임, 돌리기, 기울기)} → 오른쪽 거울."""
    return {flip(k): (v[0], -v[1], -v[2]) for k, v in q.items()}
def both(q, r=None): return {**q, **mir(q if r is None else r)}
def track(keys, L=None):
    """[(초, 자세)] → 초의 함수(clip과 같은 곡선). L을 주면 되풀이."""
    ch = {}
    for t, p in keys: [ch.setdefault(k, []).append((t, tuple(map(float, v)))) for k, v in p.items()]
    F_ = {}
    for k, q in ch.items():
        n = max(len(v) for _, v in q); q = [(t, v + (0.,) * (n - len(v))) for t, v in q]
        if q[0][0] > 0: q.insert(0, (0., (0.,) * n))
        if L and q[-1][0] < L: q.append((L, q[0][1]))
        F_[k] = ([a for a, _ in q], [b for _, b in q])
    return lambda t: {k: tuple(K.pchip(T, Y, np.array([t]), bool(L))[0]) for k, (T, Y) in F_.items()}
def offground(fn, limbs, ground=0.):
    """넘어지는 동안 팔다리가 땅을 파고들지 않게 한다. limbs = [(지켜볼 뼈들, [(키, 자리, 재 볼 폭)…])…]: 박힌 깊이만큼 그 값들을 가장 적게 바꿔 땅 위로 올린다."""
    memo = {}
    def f(t):
        k = round(t, 4)
        if k in memo: return dict(memo[k])
        q = dict(fn(t)); gr = ground(t) if callable(ground) else ground
        for it in range(9):
            g = K.gaps(*K.solve(q)[:2]); bad = [(w, p, min(g[b] for b in w if b in g) - gr) for w, p in limbs]; bad = [b for b in bad if b[2] < -.003]
            if not bad: break
            for w, ps, z in bad:
                G_ = []
                for key, i, e in ps: v = list(q.get(key, (0., 0., 0.))); v[i] += e; h = K.gaps(*K.solve({**q, key: tuple(v)})[:2]); G_.append(min(h[b] for b in w if b in h) - gr - z)
                s = sum(x * x for x in G_)
                if s < 1e-9: continue
                for (key, i, e), x in zip(ps, G_): v = list(q.get(key, (0., 0., 0.))); v[i] += e * max(-3., min(3., (.001 - z) * x / s)); q[key] = tuple(v)
        memo[k] = q; return dict(q)
    return f
def ribs_up(R): return [(list(r), [(r[0], 0, 6.), (r[0], 2, 6.), (r[1], 0, 6.), (r[1], 2, 6.), (r[2], 0, 6.)]) for r in R]
def legs_up(L): return [([b for b in K.BONES if b.startswith(f"Leg_{n}_")], [(n, 0, .05), (n, 2, .05), (n, 3, 10.), ("Hips@", 2, .05)]) for n in L]
def hands_up(A): return [([b for b in K.BONES if b.startswith(f"Arm_{n}_")], [("a" + n, 0, .04), ("a" + n, 2, .04), ("a" + n, 4, 10.)]) for n in A]      # 손목이 목표점인 팔
def arms_up(A): return [([b for b in K.BONES if b.startswith(f"Arm_{n}_")], [(f"Arm_{n}_02", 0, 10.), (f"Arm_{n}_03", 0, 10.), (f"Arm_{n}_02", 2, 10.)]) for n in A]
def act(name, length, keys, over=None, loop=False, limbs=None, floor=0., **kw):
    """clip과 같되 over(초) = 프레임마다 덧씌우는 잔동작(더해진다)."""
    f = track(keys, length if loop else None); memo = {}
    if limbs: f = offground(f, limbs, floor)
    def fn(t):
        t = round(t, 4)
        if t not in memo: p = f(t); memo[t] = add(p, over(t)) if over else p
        return dict(memo[t])
    old = dict(K.FOLLOW)
    if limbs and name == "Death": K.FOLLOW.clear()      # 뒤늦게 따라오는 흔들림이 더해지면 땅에 맞춘 것이 어긋난다
    K.bake_clip(name, length, fn, loop, **kw); K.FOLLOW.update(old)
def saccade(t, L, seq, dur=.07):
    """눈의 홱 움직임: seq = [(초, 돌리기, 끄덕임)…]을 붙들고 있다가 dur초에 옮긴다. L초마다 되풀이."""
    n = len(seq); t %= L; i = max([j for j in range(n) if seq[j][0] <= t], default=n - 1); a, b = seq[i - 1], seq[i]; u = float(sm(0, 1, ((t - b[0]) % L) / dur)); return a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u
def settle(q, bones_, axes=(0,), lo=-60, hi=60, step=4):
    """누운 자세의 사슬을 뿌리부터 한 마디씩 바닥에 내려놓는다(각도를 훑어 바닥과의 틈이 가장 작은 값을 고른다)."""
    q = dict(q)
    for b in bones_:
        for ax in axes:
            v0 = (tuple(q.get(b, ())) + (0., 0., 0.))[:3]; best = None
            for d in sorted(range(lo, hi + 1, step), key=abs):
                v = list(v0); v[ax] += d; G, H, _ = K.solve({**q, b: tuple(v)}); g = K.gaps(G, H)[b]; c = abs(g) + 3 * max(0, -g - .003) + abs(d) * .0005
                if best is None or c < best[0]: best = (c, tuple(v), g)
            q[b] = best[1]
    log("내려놓기", {b: round(K.gaps(*K.solve(q)[:2])[b] * 1000) for b in bones_}); return q
def ground(q, chains=(), rounds=2, limbs=()):
    """누운 자세를 땅에 맞춘다: 가장 깊이 박힌 만큼 몸을 들고, chains = [(뼈들, 축들, 폭)]을 다시 바닥에 내려놓는다."""
    q = dict(q); hang = {b for c in chains for b in c[0]}
    def lift(core=False):
        g = K.gaps(*K.solve(q)[:2]); z = min(v for b, v in g.items() if not (core and b in hang)); h = q["Hips@"]; q["Hips@"] = (h[0], h[1], h[2] - (z if core else min(0., z))); return z
    lift(True)      # 늘어진 것(망토, 가닥, 날개)은 빼고 몸이 먼저 땅에 닿는다
    for i in range(rounds):
        for b, ax, w in chains: q = settle(q, b, ax, -w, w, 4 if i == 0 else 2)
        if limbs: q = offground(lambda t: q, limbs)(0)
        z = lift()
    log("땅에 맞춤, 마지막으로 든 높이(mm)", round(max(0, -z) * 1000)); return q
def gait3(name, period, speed, phase, duty, lift, body, fold, foot, **kw):
    """세 마디 다리(발목 아래가 발 하나)의 걷기. 땅에 붙은 동안 발바닥은 평평하고, 옮기는 동안 기운 발끝이 땅을 긁지 않게 발목을 더 든다.
    foot = {다리: (발목에서 뒤로 뻗은 길이 -, 앞으로 뻗은 길이 +, 발목 높이)}."""
    old = K.bake_clip
    def bake(nm, length, fn, loop, *a, **k):
        def f(t):
            q = dict(fn(t))
            for l in phase: x, y, z, h, toe = q[l][:5]; r = rad(toe - h); x0, x1, hh = foot[l]; dip = hh * math.cos(r) - hh - min(x0 * math.sin(r), x1 * math.sin(r)); q[l] = (x, y, max(z, dip), h, toe)
            return q
        old(nm, length, f, loop, *a, **k)
    K.bake_clip = bake
    try: K.gait(name, period, speed, phase, duty, lift, body, 0, fold, **kw)
    finally: K.bake_clip = old
def footx(p, tip, r, spread, hh):
    """발목 p에서 tip 쪽으로 r만큼 뻗은 발가락들(±spread도)의 앞뒤 범위."""
    a = math.atan2(tip[1] - p[1], tip[0] - p[0]); X = [r * math.cos(a + rad(s)) for s in (-spread, 0, spread)]; return min(X + [0]), max(X + [0]), hh
def S1(x): return math.sin(2 * math.pi * x)
#END
