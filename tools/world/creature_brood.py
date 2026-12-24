"""군체 짐승 셋(runner, spitter, siege)이 함께 쓰는 도우미. creature_kit은 고치지 않는다.
  tree(HI)            살의 겉면을 기억한다. 아래 도구가 판을 살 위에 앉힌다
  sheet / limb        살 속의 점과 바깥 방향만 주면 겉면을 찾아 갑각판을 앉힌다(틈 gap)
  toes                굵은 발가락과 발톱 / relief·masks 힘살 결, 주름, 핏줄 / paint 한 종족의 재질
  split               부위 파괴용으로 갑각을 따로 물체로 나눈다 / patch 나눈 뒤 json을 맞춘다"""
from creature_kit import *
from types import SimpleNamespace
import creature_kit as K, creature_swell as SW
clip, gait, swell = SW.clip, SW.gait, SW.swell
save = lambda *a, **k: K.save(*a, **k)
# ---------- 자란 갑각: 뿌리는 두껍게 살에 박히고 끝은 얇고 날카롭다. 가장자리는 닳고 깨졌다 ----------
class Husk(K.Shell):
    def at(s, a, b):
        i = min(max(int(np.searchsorted(s.A, a, "right")) - 1, 0), len(s.A) - 2); j = min(max(int(np.searchsorted(s.B, b, "right")) - 1, 0), len(s.B) - 2); u = (a - s.A[i]) / (s.A[i + 1] - s.A[i]); v = (b - s.B[j]) / (s.B[j + 1] - s.B[j])
        if (i + j) % 2: q = lambda X: X[i, j] + (X[i + 1, j] - X[i, j]) * u + (X[i + 1, j + 1] - X[i + 1, j]) * v if u >= v else X[i, j] + (X[i, j + 1] - X[i, j]) * v + (X[i + 1, j + 1] - X[i, j + 1]) * u
        else: q = lambda X: X[i, j] + (X[i + 1, j] - X[i, j]) * u + (X[i, j + 1] - X[i, j]) * v if u + v <= 1 else X[i + 1, j + 1] + (X[i, j + 1] - X[i + 1, j + 1]) * (1 - u) + (X[i + 1, j] - X[i + 1, j + 1]) * (1 - v)
        return q(s.G), unit(q(s.N))
def _wob(a, ph): return .050 * np.sin(5.1 * a + ph) + .010 * np.sin(12.7 * a + 1.7 * ph)
def shell(rows, bone, t=.012, nu=8, nv=6, keel=0., lift=0., bead=0., inner=False, sym=False, mat="shell", tooth=0., pw=5., lip=True, chip=1., cuff=None):
    """creature_kit.shell과 같은 뜻의 인자를 받는다. chip = 가장자리가 깨진 정도, cuff = 밑동에 살이 말려 올라온 턱을 두를지(없으면 큰 판만)."""
    ST["n"] = ST.get("n", 0) + 1; m = arr((1, -1, 1)); R_ = []
    for sg, bn in ((1, bone),) + (((-1, flip(bone)),) if sym else ()): R_.append(_husk(rows, bn, t, nu, nv, keel, lift, inner, mat, tooth, lip, chip, ST["n"] * 2 + (sg < 0), sg))
    s = R_[0]; s.sym, s.mir = sym, R_[1] if sym else None; s.o2 = s.mir.o if sym else None
    if cuff or (cuff is None and nu >= 14): [_cuff(q, t) for q in R_]
    return s
def _husk(rows, bone, t, nu, nv, keel, lift, inner, mat, tooth, lip, chip, seed, sg):
    nu += nu % 2 if nu >= 9 else 0; rg = np.random.default_rng(seed * 7 + 5); C, X = spline([r_[0] for r_ in rows], [(*V(r_[1]).normalized(), r_[2], r_[3]) for r_ in rows], 10); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); half = L[-1] / 2; L = L / L[-1] * 2 - 1
    A = -np.cos(np.pi * np.arange(nu + 1) / nu) * .35 + np.linspace(-1, 1, nu + 1) * .65; B = -np.cos(np.pi * np.arange(nv + 1) / nv) * .4 + np.linspace(-1, 1, nv + 1) * .6; I = lambda Y: np.stack([np.interp(A, L, Y[:, i]) for i in range(Y.shape[1])], 1); c, x = I(C), I(X); U = unit(np.gradient(c, axis=0)); n = x[:, :3]; n = unit(n - U * (n * U).sum(1, keepdims=True)); Sd = np.cross(U, n); w, R = x[:, 3], np.maximum(x[:, 4], x[:, 3] / 2.6)
    q01 = np.clip(A * .5 + .5, 0, 1); W = np.repeat(w[:, None], nv + 1, 1); free = sm(-.75, -.2, A)
    for k in (0, 1):                                                                      # 양옆 윤곽: 완만한 물결 + 몇 군데 깨진 자리
        ph = rg.random(3) * 6.283; cut = .022 * np.sin(4 * A + ph[0]) + .018 * np.sin(9 * A + ph[1]) + tooth * .8 * np.cos(np.arange(nu + 1) * np.pi)
        if nu >= 9:
            for _ in range(int(rg.integers(1, 4 if nu > 14 else 3))): cut += -rg.uniform(.05, .13) * np.exp(-((A - rg.uniform(-.35, .85)) / rg.uniform(.035, .09)) ** 2)
        W *= 1 + (cut * free * chip)[:, None] * np.clip((B if k else -B)[None], 0, 1) ** 2
    th = B[None] * W / R[:, None]; rd = n[:, None] * np.cos(th)[..., None] + Sd[:, None] * np.sin(th)[..., None]; G = c[:, None] - n[:, None] * R[:, None, None] + rd * R[:, None, None]
    if w[-1] > .3 * w.max(): G = G - U[:, None] * (half * chip * np.maximum(0, A) ** 6)[:, None, None] * (.20 * np.abs(B + rg.uniform(-.25, .25)) ** 1.3 + .13 * rg.random(nv + 1))[None, :, None]      # 뭉툭한 끝은 들쭉날쭉하게
    b, bd = np.abs(B)[None], (.50 * np.clip(1 - np.abs(B)[None] ** 2.3, 0, 1) ** .62 + .50 * (1 - np.abs(B)[None])); T = t * (.26 + .92 * (1 - q01) ** 1.15); sink = sm(-.62, -1., A); K_ = keel * np.clip(1 - b * 2.1, 0, 1) ** 1.25 * (sm(-1, -.45, A) * (1 - .55 * q01 ** 3))[:, None]
    if nu >= 14 and nv >= 7:                                                              # 큰 판: 옆 능선 한 쌍과 자란 층의 턱
        z = rg.uniform(-.04, .04, 2); bd = bd + (.30 * np.exp(-((B[None] - .56 - z[0] + .10 * q01[:, None]) / .11) ** 2) + .30 * np.exp(-((B[None] + .56 + z[1] - .10 * q01[:, None]) / .11) ** 2) - .16 * np.exp(-((b - .33) / .10) ** 2)) * (sm(-.8, -.3, A) * (1 - .6 * q01 ** 2))[:, None]
        T = T * (1 + .16 * (1 - np.mod(q01 * 3.2 + rg.random(), 1)) * free)
    h = T[:, None] * bd + t * .07 + K_ + (lift * q01 ** 2)[:, None] - (sink * t * .85)[:, None]; fine = nu >= 9 and nv >= 4
    if fine: h[1:-1:2, 1:-1] = np.nan; G[1:-1:2, 1:-1] = (G[0:-2:2, 1:-1] + G[2::2, 1:-1]) / 2; h[1:-1:2, 1:-1] = (h[0:-2:2, 1:-1] + h[2::2, 1:-1]) / 2; rd[1:-1:2, 1:-1] = unit(rd[0:-2:2, 1:-1] + rd[2::2, 1:-1])      # 안쪽 칸은 두 줄에 한 번만 면을 쓰고 윤곽에 몰아준다
    O = G + rd * h[..., None]; dn = G + rd * (h - t * .10 - (T * .75)[:, None] * bd - K_ * .5)[..., None]
    k = (nu + 1) * (nv + 1); g = lambda i, j: i * (nv + 1) + j; F = [q for i in range(nu) for j in range(nv) for q in (((g(i, j), g(i + 1, j), g(i + 1, j + 1)), (g(i, j), g(i + 1, j + 1), g(i, j + 1))) if (i + j) % 2 else ((g(i, j), g(i + 1, j), g(i, j + 1)), (g(i + 1, j), g(i + 1, j + 1), g(i, j + 1))))]
    if fine:
        F = []
        for i in range(0, nu, 2):
            F += [q for j in range(1, nv - 1) for q in (((g(i, j), g(i + 2, j), g(i + 2, j + 1)), (g(i, j), g(i + 2, j + 1), g(i, j + 1))) if (i // 2 + j) % 2 else ((g(i, j), g(i + 2, j), g(i, j + 1)), (g(i + 2, j), g(i + 2, j + 1), g(i, j + 1))))]
            F += [(g(i, 0), g(i + 1, 0), g(i, 1)), (g(i + 1, 0), g(i + 2, 1), g(i, 1)), (g(i + 1, 0), g(i + 2, 0), g(i + 2, 1)), (g(i, nv), g(i, nv - 1), g(i + 1, nv)), (g(i + 1, nv), g(i, nv - 1), g(i + 2, nv - 1)), (g(i + 1, nv), g(i + 2, nv - 1), g(i + 2, nv))]
    rim = [g(i, 0) for i in range(nu)] + [g(nu, j) for j in range(nv)] + [g(i, nv) for i in range(nu, 0, -1)] + [g(0, j) for j in range(nv, 0, -1)]; F += [q for a_, b_ in zip(rim, rim[1:] + rim[:1]) for q in ((b_, a_, k + a_), (b_, k + a_, k + b_))]
    ps, qs = np.repeat(A, nv + 1), np.tile(B, nu + 1); P, N = np.concatenate([O.reshape(-1, 3), dn.reshape(-1, 3)]), np.concatenate([rd.reshape(-1, 3), rd.reshape(-1, 3) * .2]); pa, pb = np.tile(ps, 2), np.tile(qs, 2); un = np.concatenate([np.zeros(k), np.ones(k)])
    if inner:                                                                             # 안쪽 면은 거의 안 보인다: 가운데 줄 하나로 성기게 덮는다
        md = nv // 2; Q = lambda i, j: k + g(i, j)
        for i in range(1, nu - 1): F += [(Q(i, 0), Q(i, md), Q(i + 1, md)), (Q(i, 0), Q(i + 1, md), Q(i + 1, 0)), (Q(i, md), Q(i, nv), Q(i + 1, nv)), (Q(i, md), Q(i + 1, nv), Q(i + 1, md))]
        for i, o_ in ((0, 1), (nu, nu - 1)): F += [f for j in range(nv) for f in ((Q(i, j), Q(i, j + 1), Q(o_, md))[::1 if i == 0 else -1],)] + [(Q(i, 0), Q(o_, md), Q(o_, 0))[::1 if i == 0 else -1], (Q(i, nv), Q(o_, nv), Q(o_, md))[::1 if i == 0 else -1]]
    elif lip: P = np.concatenate([P, (c[:, None] * .3 + G * .7 - rd * t * 1.6).reshape(-1, 3)]); N = np.concatenate([N, N[k:]]); pa, pb, un = np.concatenate([pa, ps]), np.concatenate([pb, qs]), np.concatenate([un, np.ones(k)]); F += [q for a_, b_ in zip(rim, rim[1:] + rim[:1]) for q in ((k + b_, k + a_, 2 * k + a_), (k + b_, 2 * k + a_, 2 * k + b_))]
    hw = np.tile(np.repeat(w, nv + 1), len(P) // k); use = np.unique(np.array(F)); new = np.full(len(P), -1); new[use] = np.arange(len(use)); F = [tuple(int(new[i]) for i in f)[::sg] for f in F]; m = arr((1, sg, 1)); q = arr(P[use]) * m
    o = obj("shell", q, F, mat, {"pu": pa[use], "pv": pb[use], "hw": hw[use], "pl": half, "un": un[use], "sd": rg.random(), "t": np.clip((np.abs(pa[use]) ** 5 + np.abs(pb[use]) ** 5) ** .2, 0, 1)}); (o.data.flip_normals() if V(o.data.polygons[0].normal).dot(V(N[use][F[0][0]] * m)) < 0 else None); K._part(o, bone)
    s = Husk(); s.A, s.B, s.G, s.N, s.bone, s.sym, s.o, s.sg, s.base, s.W, s.t = A, B, O, rd, bone, False, o, sg, G, W, t; return s
def _edge(sh, a1, n):
    """판 밑동을 도는 U자 길: (자리, 바깥쪽, 겉 방향)."""
    s = np.linspace(-1, 1, n); a0 = -.93; a = np.where(np.abs(s) > .5, a0 + (a1 - a0) * np.clip((np.abs(s) - .5) * 2, 0, 1) ** 1.2, a0); b = np.clip(s * 2, -1, 1) * .97; G0 = sh.G; ob = SimpleNamespace(A=sh.A, B=sh.B, G=sh.base, N=sh.N); q = [K.Shell.at(ob, float(x), float(y)) for x, y in zip(a, b)]; P, N = arr([p for p, _ in q]), arr([v for _, v in q]); c = K.Shell.at(ob, float(min(a1, 0)), 0.)[0]
    T = unit(np.gradient(P, axis=0)); D = np.cross(N, T); D *= np.where((D * (P - c)).sum(1, keepdims=True) < 0, -1, 1); return P, unit(D), N, s
def _cuff(sh, t, a1=-.30, n=13):
    """밑동에 말려 올라온 살의 턱."""
    rg = np.random.default_rng(len(PARTS)); P, D, N, s = _edge(sh, a1, n); r = t * .52 * (1 - .93 * np.abs(s) ** 2.5) * (1 + .38 * np.sin(5 * s + rg.random() * 6) + .2 * rg.uniform(-1, 1, n)); C = P * 1.
    if ST.get("t") and not sh.bone.startswith("Shield"):
        for i, p in enumerate(P):
            h = ST["t"].find_nearest(V(p)); C[i] = h[0] if h[0] and h[3] < 2.2 * t else p
    dz = ((-1.5, .05, .1), (-.55, .72, .7), (.55, .62, 1.), (2.6, -.75, .55)); Q = np.stack([C + (D * x + N * y) * r[:, None] for x, y, _ in dz], 1); k = len(dz)      # 납작하게 말려 바깥으로 길게 풀리는 턱
    F = [f for i in range(n - 1) for j in range(k - 1) for f in ((i * k + j, i * k + j + 1, i * k + k + j + 1), (i * k + j, i * k + k + j + 1, i * k + k + j))]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); m = arr((1, sh.sg, 1)); nn = np.stack([N + D * (z - .6) for _, _, z in dz], 1).reshape(-1, 3); K._part(K._face(obj("cuff", Q.reshape(-1, 3) * m, F, "cuff", {"cu": np.repeat(L, k) + rg.random() * 9, "t": np.tile(np.linspace(0, 1, k), n)}), nn * m), sh.bone)
def lips(amp=.42):
    """판 밑동 둘레의 살을 밀어 올리고 주름을 잡는다(고해상도 살에만. 저해상도에는 굽기로 옮는다)."""
    HI = ST["hi"]
    if "disp" not in HI.data.attributes: return
    P, N = getP(HI), getN(HI.data); d = np.zeros(len(P), F32)
    for sh in SH.values():
        for q in (sh, sh.mir):
            if q is None or q.bone.startswith("Shield"): continue
            E, *_ = _edge(q, .75, 60); E = E * arr((1, q.sg, 1)); r = q.t * .8; ix = np.nonzero(((P > E.min(0) - 3 * r) & (P < E.max(0) + 3 * r)).all(1))[0]
            if not len(ix): continue
            D2 = np.full(len(ix), 9., F32); at = np.zeros(len(ix), F32); L = 0.
            for a, b in zip(E[:-1], E[1:]): ab = b - a; l = float(np.linalg.norm(ab)); v = P[ix] - a; tt = np.clip(v @ ab / max(l * l, 1e-9), 0, 1); x = np.linalg.norm(v - ab * tt[:, None], axis=1); at = np.where(x < D2, L + tt * l, at); D2 = np.minimum(D2, x); L += l
            wr = np.sin(at / (q.t * .42) + 2.2 * noise(P[ix] / (q.t * 1.1), 3)); d[ix] = np.maximum(d[ix], amp * q.t * np.exp(-((D2 - r) / (.75 * r)) ** 2) * (.72 + .28 * wr))
    P = P + N * d[:, None]; setP(HI, P); K.curv(HI, P, edges(HI)); log("살 턱", round(float(d.max()) * 1000, 1), "mm")
def glow_vein(sh, a0, a1, c, w=.0035, mat="EmitTeal", both=False, n=16, up=.0016, seed=1, cuts_=3):
    """갑각의 갈라진 틈으로 새는 빛. 구불구불하고, 중간중간 끊기고, 굵기가 고르지 않다. cuts_ = 끊기는 횟수."""
    rg = np.random.default_rng(seed * 13); ph = float(rg.random() * 6.283)
    for q in (sh, sh.mir):
        if q is None: continue
        [setA(q.o, k, v) for k, v in dict(v0=c[0], v1=c[1], v2=c[2], va=a0, vb=a1, vs=float(both), vm=1., vp=ph, vc=float(mat == "EmitViolet")).items()]
        for sg in ((1, -1) if both else (1,)):
            f = lambda a: np.clip(c[0] + c[1] * a + c[2] * a * a + _wob(a, ph), -.93, .93); cuts = np.sort(rg.uniform(.12, .92, cuts_)); st = np.concatenate([[0.02], cuts + rg.uniform(.03, .10, cuts_)]); en = np.concatenate([cuts, [.98]]); drop = rg.integers(0, cuts_ + 1)
            for i, (u0, u1) in enumerate(zip(st, en)):
                if u1 - u0 < (.07 if cuts_ < 5 else .03) or (i == drop and u1 - u0 < .45): continue
                u = np.linspace(u0, u1, 200); a = a0 + (a1 - a0) * u; bb = sg * f(a); I = np.clip(np.searchsorted(q.A, a, "right") - 1, 0, len(q.A) - 2); J = np.clip(np.searchsorted(q.B, bb, "right") - 1, 0, len(q.B) - 2); cr = np.nonzero((np.diff(I) != 0) | (np.diff(J) != 0))[0]; ix = [0]
                for x in sorted(set(cr.tolist()) | set(np.linspace(0, 199, max(3, int(n * (u1 - u0))) + 1).astype(int).tolist())):
                    if x - ix[-1] >= 9: ix.append(x)
                ix[-1] = 199; a = a[ix]; p = [q.at(float(x), float(sg * f(x))) for x in a]; P0, N0 = arr([v for v, _ in p]), arr([v for _, v in p]); T = unit(np.gradient(P0, axis=0)); S = unit(np.cross(N0, T)); z = np.linspace(0, 1, len(a)); k = (w * rg.uniform(.28, .62) * (.10 + np.sin(np.pi * z) ** .7) * rg.uniform(.30, 1.35, len(a)))[:, None]; m = arr((1, q.sg, 1)); j = len(a)
                K._part(K._face(obj("glow", np.concatenate([P0 + S * k + N0 * max(up, .03 * q.t), P0 - S * k + N0 * max(up, .03 * q.t)]) * m, [(i, i + 1, j + i + 1, j + i) for i in range(j - 1)], mat), np.tile(N0, (2, 1)) * m), q.bone)
def glow_dots(sh, pts, r=.006, mat="EmitTeal", up=.0012, k=5):
    """드문드문 남은 빛점: 크기와 자리가 고르지 않다."""
    for q in (sh, sh.mir):
        if q is None: continue
        rg = np.random.default_rng(int(q.sg) + 40); m = arr((1, q.sg, 1))
        for p_ in pts:
            z = (p_[2] if len(p_) > 2 else 1) * rg.uniform(.35, 1.1)
            if rg.random() < .30: continue
            p, n = q.at(p_[0] + rg.uniform(-.05, .05), p_[1] + rg.uniform(-.07, .07)); e = unit(np.cross(n, (.3, .2, .9))); f = np.cross(n, e); P = [p + n * up] + [p + n * up * .5 + (e * math.cos(2 * math.pi * j / k) * 1.5 + f * math.sin(2 * math.pi * j / k) * .7) * r * z * rg.uniform(.6, 1.2) for j in range(k)]
            K._part(K._face(obj("glow", arr(P) * m, [(0, 1 + j, 1 + (j + 1) % k) for j in range(k)], mat), np.tile(n, (k + 1, 1)) * m), q.bone)
# ---------- 재질 ----------
def _vec(s, x, y, z): v = s.n("ShaderNodeCombineXYZ"); [s.l(q, v.inputs[i]) for i, q in enumerate((x, y, z))]; return v.outputs[0]
def _ns(s, v, det=4, rough=.6, dist=0.): x = s.n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = 1; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = rough; x.inputs["Distortion"].default_value = dist; s.l(v, x.inputs["Vector"]); return x.outputs[0]
def k_husk(s, base=(74, 22, 21), alt=(30, 11, 14), stain=(86, 50, 34), worn=(158, 126, 94), dark=(11, 5, 6), flesh=(52, 18, 23), rough=.55, u=1.):
    """자란 갑각. 무늬는 모두 밑동에서 퍼지는 방향(r, ang)을 따른다: 부챗살 결, 어긋난 나이테 층, 짧게 끊긴 초승달 능선. 얼룩, 잔금, 긁힘. 뼈색은 닳은 끝과 능선 꼭대기에만 군데군데."""
    a, b, un, sd = s.attr("pu"), s.attr("pv"), s.attr("un"), s.mul(s.attr("sd"), 37.); ab = lambda v: s.m("ABSOLUTE", v); lk = lambda c: K.lin(c); pl = s.attr("pl"); x, y = s.mul(s.add(a, 1.35), pl), s.mul(b, s.attr("hw")); r = s.m("SQRT", s.add(s.mul(x, x), s.mul(y, y, 1.7))); an = s.m("ARCTAN2", y, x); ar = s.mul(an, pl, 1.3)
    big, mid, fine = s.noise(.17 * u, 5, dist=.9), s.noise(.032 * u, 6), s.noise(.0032 * u, 4)
    fib = _ns(s, _vec(s, s.mul(s.add(ar, s.var(mid, .010 * u)), 1 / (.0075 * u)), s.mul(r, 1 / (.11 * u)), sd), 4); fib2 = _ns(s, _vec(s, s.mul(ar, 1 / (.034 * u)), s.mul(r, 1 / (.30 * u)), s.add(sd, 5)), 4)
    ph = s.add(s.mul(r, 1 / (.050 * u)), s.mul(_ns(s, _vec(s, s.mul(r, 1 / (.13 * u)), sd, 3.), 2), 3.2), s.var(big, 2.6), s.var(mid, .75)); fr, fl = s.m("FRACT", ph), s.m("FLOOR", ph)
    lay = s.mul(fr, s.ramp(fr, 1., .955)); gate = s.ramp(s.add(s.noise(.12 * u, 3, off=7), s.var(mid, .25)), .43, .60)                     # 나이테 층: 군데군데만 또렷하다
    arc = s.mul(s.ramp(_ns(s, _vec(s, s.mul(ar, 1 / (.040 * u)), s.mul(fl, 7.31), sd), 2), .55, .66), s.ramp(fr, .45, .88), s.ramp(fr, 1., .90), s.ramp(a, -.80, -.35))      # 짧은 능선
    t = s.m("POWER", s.add(s.m("POWER", ab(a), 5.), s.m("POWER", ab(b), 5.)), .2); ce, cr, _ = s.cell(.105 * u, .75); crk = s.mul(s.ramp(ce, .030, .006), s.ramp(s.add(t, s.var(big, .9), s.var(mid, .3)), .80, 1.02))      # 가장자리에서 파고든 금
    rot = lambda c_, s_, l_, w_, o_: _ns(s, _vec(s, s.mul(s.add(s.mul(x, c_), s.mul(y, s_)), 1 / (l_ * u)), s.mul(s.add(s.mul(y, c_), s.mul(x, -s_)), 1 / (w_ * u)), s.add(sd, o_)), 2); scr = s.mul(s.m("MAXIMUM", s.ramp(rot(.92, .39, .16, .0042, 1.), .69, .73), s.ramp(rot(.70, -.71, .11, .0034, 9.), .70, .74)), s.ramp(s.noise(.14 * u, 3, off=13), .50, .62))
    _, pr, pc = s.cell(.021 * u, .5); pus = s.mul(s.ramp(s.add(pc, s.var(pr, .55), s.var(mid, .35)), .46, .02), s.ramp(s.noise(.20 * u, 3, off=17), .54, .72), s.ramp(a, .35, -.35))                     # 몰려 난 혹
    end = s.mul(s.ramp(s.add(t, s.var(mid, .34), s.var(big, .42), s.var(fib2, .20)), .97, 1.10), s.ramp(a, -.5, .3)); root = s.ramp(s.add(a, s.var(mid, .30), s.var(fib2, .25)), -.52, -.92)
    col = s.mix(s.ramp(s.add(big, s.var(mid, .45), s.mul(a, -.10)), .36, .64), lk(base), lk(alt)); col = s.mix(s.mul(s.ramp(s.add(s.noise(.26 * u, 5, dist=1.4, off=31), s.var(fib2, .30)), .53, .68), .62), col, lk(stain)); col = s.scale(col, s.add(1., s.var(fib, .95), s.var(fib2, .55), s.var(mid, .55), s.var(fine, .30), s.mul(gate, s.add(lay, -.45), .55)))
    col = s.mix(s.mul(arc, s.ramp(s.add(mid, s.var(fib, .6)), .38, .70), .34), col, lk(worn)); col = s.mix(s.mul(pus, .13), col, lk(worn)); col = s.mix(s.mul(scr, .42), col, lk(worn)); col = s.mix(s.mul(end, s.ramp(s.add(fib, s.var(fine, .4)), .36, .60), .72), col, s.scale(lk(worn), s.add(.85, s.var(fib, 1.2)))); col = s.mix(s.mul(root, .85), col, s.scale(lk(flesh), s.add(.8, s.var(fib2, 1.4)))); col = s.mix(s.mul(crk, .85), col, lk(dark)); col = s.mix(s.mul(un, .80), col, s.scale(lk(alt), .55))
    pm = s.add(s.mul(r, 1 / (.185 * u)), s.var(big, 1.1), s.var(mid, .22), sd); fm = s.m("FRACT", pm); mac = s.mul(fm, s.ramp(fm, 1., .93)); col = s.mix(s.mul(s.ramp(fm, .10, .0), .55), col, lk(dark)); col = s.scale(col, s.add(.86, s.mul(mac, .30)))      # 큰 층: 해마다 덧자란 턱과 그 아래 그늘
    h = s.add(s.mul(mac, .0085 * u), s.var(fib, .0010 * u), s.var(fib2, .0034 * u), s.mul(lay, gate, .0030 * u), s.mul(arc, .0034 * u), s.mul(pus, .0024 * u), s.mul(crk, -.0032 * u), s.mul(scr, -.0008 * u), s.var(mid, .0034 * u), s.var(fine, .00030 * u), s.mul(end, s.var(mid, .0050 * u)))
    f = s.add(s.attr("v0"), s.mul(s.attr("v1"), a), s.mul(s.attr("v2"), a, a), s.mul(s.m("SINE", s.add(s.mul(a, 5.1), s.attr("vp"))), .050), s.mul(s.m("SINE", s.add(s.mul(a, 12.7), s.mul(s.attr("vp"), 1.7))), .010)); yy = s.fmix(s.attr("vs"), b, ab(b)); q = s.m("DIVIDE", s.m("SUBTRACT", a, s.attr("va")), s.m("SUBTRACT", s.attr("vb"), s.attr("va"))); tp = s.mul(s.clamp(s.mul(q, s.inv(q), 4.)), s.attr("vm")); dv = s.add(s.mul(ab(s.m("SUBTRACT", yy, f)), s.attr("hw")), s.var(mid, .016 * u), s.var(fine, .003 * u))
    gap = s.mul(s.ramp(dv, .0085 * u, .0030 * u), s.ramp(tp, .02, .30)); halo = s.mul(s.ramp(dv, .017 * u, .002 * u), s.ramp(tp, .0, .7), s.ramp(big, .42, .62)); col = s.mix(s.mul(halo, .22), col, s.mix(s.attr("vc"), lk((30, 118, 106)), lk((84, 48, 140)))); col = s.mix(s.mul(gap, .92), col, lk((7, 9, 10))); h = s.add(h, s.mul(gap, -.0042 * u))
    return col, s.add(rough, s.var(mid, .26), s.var(fib, .16), s.var(big, .30), s.mul(end, .14), s.mul(root, .10), s.mul(gap, .2), s.mul(scr, .10)), h
def k_cuff(s, base=(62, 23, 27), alt=(26, 9, 14), light=(118, 72, 62), rough=.46, u=1.):
    """밑동 살 턱: 가로로 접힌 주름. 판 쪽은 어둡고 마루는 닳아 밝다."""
    c, t = s.attr("cu"), s.attr("t"); mid, fine = s.noise(.03 * u, 5), s.noise(.0035 * u, 4); w = _ns(s, _vec(s, s.mul(s.add(c, s.var(mid, .016 * u)), 1 / (.0095 * u)), s.mul(t, 1.6), 0.), 3, dist=.5); w2 = _ns(s, _vec(s, s.mul(c, 1 / (.030 * u)), s.mul(t, 1.1), 4.), 3); top = s.mul(s.ramp(t, .22, .50), s.ramp(t, .92, .60))
    col = s.mix(s.ramp(s.add(w, s.var(w2, .5)), .36, .60), K.lin(alt), K.lin(base)); col = s.mix(s.mul(top, s.ramp(s.add(w, s.var(mid, .5)), .52, .72), .45), col, K.lin(light)); col = s.mix(s.mul(s.ramp(t, .38, .06), .85), col, K.lin((10, 4, 6))); return s.scale(col, s.add(1., s.var(fine, .4), s.var(mid, .5))), s.add(rough, s.var(mid, .25)), s.add(s.var(w, .0085 * u), s.var(w2, .0090 * u), s.var(fine, .0004 * u))
K.KIND.update(husk=k_husk, cuff=k_cuff)
SH, CL, ST = {}, [], {}
FX = dict(up=(1, 0, 0)); L = dict(sym=True); Z = (0, 0, 0)
def tree(HI): ST["t"], ST["hi"] = bvh(HI), HI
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
        w = R.w; bare = np.clip(sum(w.get(k, 0) for k in smooth) + w.get("mouth", 0), 0, 1); h = 1 - bare; ce, _ = R.cells(.030 * s, 4, 1.6); ck = sm(-.45, .25, R.fbm(.22 * s, 2, 21, .4) + .32) * h; d = .0016 * s * R.fbm(.09 * s, 2, 1) + ck * s * (.0030 * sm(0, .45, ce) - .0018 - .0030 * (1 - np.abs(R.fbm(.05 * s, 2, 31, .5))) ** 6) + h * s * (.0032 * R.fiber(.013 * s, 16, 1, 3) + .0008 * R.fiber(.006 * s, 16, 1, 5))
        for c, d_, r_ in ST.get("eyes", ()): q = np.linalg.norm(R.P - arr(c), axis=1); q = np.minimum(q, np.linalg.norm(R.P - arr(my(c)), axis=1)); d = d + .36 * r_ * np.exp(-((q - r_ * 1.12) / (.30 * r_)) ** 2)
        for at, ax, wd, st, dp in folds: d = d + dp * R.folds(at, ax, wd, st)
        for v in veins: d = d + .0030 * s * R.line(v, .0042 * s, True)
        for k in smooth: d = d + w.get(k, 0) * s * (.0035 * R.fiber(.05 * s, 3, 2, 8) - .0045 * sm(.18, .0, np.abs(R.fbm(.11 * s, 2, 12, .5))))   # 팽팽한 주머니의 핏줄 골
        d = d + w.get("mouth", 0) * .0022 * s * R.fiber(.012 * s, 5, 2, 5, True); return np.clip(d, -.010 * s, .009 * s)
    return f
def masks(s, sinew=(), extra=None):
    def f(R):
        q = sum(R.at(p, r) for p, r in sinew) if sinew else 0; m = dict(fib=np.clip(.5 + .62 * R.fiber(.013 * s, 16, 1, 3) + .2 * R.fiber(.006 * s, 16, 1, 5), 0, 1), sinew=np.clip(.95 * q, 0, 1), skin=sm(-.45, .25, R.fbm(.22 * s, 2, 21, .4) + .32), wet=R.w.get("mouth", 0) * np.ones(len(R.P), F32)); m.update(extra(R) if extra else {}); return m
    return f
def paint(u, dust_z, extra=(), wear=.95, dust=.42):
    """어둡고 탁한 붉은 갑각, 닳은 끝에만 남은 뼈색, 아래쪽의 흙먼지, 어두운 힘살."""
    check(); lips(); K.EMIT["EmitTeal"] = ((38, 178, 158), 1.1); K.EMIT["EmitViolet"] = ((116, 60, 205), 1.3); soil = (92, 72, 56)
    layers("body", [layer("muscle", base=(58, 23, 27), alt=(22, 9, 13), light=(118, 76, 66), rough=.42, u=u), layer("hide", "skin", base=(56, 27, 28), alt=(30, 15, 18), dark=(12, 6, 8), light=(98, 66, 56), rough=.58, u=u, grain=.010, spots=.35), layer("muscle", "sinew", base=(138, 100, 82), alt=(88, 50, 44), light=(172, 142, 114), rough=.34, u=u), *extra, layer("flesh", "wet", base=(82, 24, 36), alt=(40, 9, 18), u=u)], dust=(soil, min(dust * 1.5, .9)), dust_z=dust_z, edge=.25)
    layers("shell", [layer("husk", u=u)], dust=(soil, min(dust * 1.45, .9)), dust_z=dust_z, cavity=.55, edge=.10); layers("cuff", [layer("cuff", u=u)], dust=(soil, dust * .7), dust_z=dust_z, cavity=.6, edge=.15)
    layers("horn", [layer("horn", base=(76, 36, 30), tip=(176, 152, 118), rough=.46, u=u)], edge=.2); layers("claw", [layer("horn", base=(50, 24, 22), tip=(150, 128, 98), rough=.44, u=u)], edge=.2, dust=(soil, .6), dust_z=(0, dust_z[1] * .4)); layers("eye", [layer("eye", iris=(16, 58, 58), pupil=(3, 8, 10), white=(18, 10, 14), slit=.30, u=u)])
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
