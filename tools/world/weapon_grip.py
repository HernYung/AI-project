"""강화복 손이 총을 쥔 자세를 최소제곱으로 푼다. 총을 속이 찬 부피로 바꿔 재므로 손가락이 겹친 껍질 속에 묻히지 않는다.
solve(총폴더, 강화복폴더, "R"/"L", 처음 값 C, 목표) → 손과 마디의 변환(총 좌표)과 worksuit_fp.solve에 줄 C. weapon_fp.py가 부른다."""
import os, numpy as np; from scipy import ndimage as nd; from scipy.optimize import least_squares; from scipy.spatial.transform import Rotation as Ro
FG = ("Index", "Middle", "Ring", "Little"); K0 = dict(Index=(-32, -26, -14), Middle=(-33, -28, -15), Ring=(-35, -30, -16), Little=(-37, -33, -17)); un = lambda v: np.asarray(v, float) / np.linalg.norm(v)
def surf(V, T, n, seed=1):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]; A = np.linalg.norm(np.cross(b - a, c - a), axis=1); r = np.random.default_rng(seed); i = r.choice(len(T), n, p=A / A.sum()); u = np.sqrt(r.random(n)); v = r.random(n); return a[i] * (1 - u)[:, None] + b[i] * (u * (1 - v))[:, None] + c[i] * (u * v)[:, None]
def solid(gun, lo=(-.32, -.10, -.18), hi=(.50, .11, .17), h=.0015):
    """겉과의 거리(밖 +, 속 -)를 돌려주는 함수"""
    P = []
    for p, n in (("Frame", 6000000), ("Magazine", 600000), ("Trigger", 300000), ("Bolt", 600000), ("Head", 1500000)):
        if not os.path.exists(f"{gun}/p_{p}.npz"): continue
        d = np.load(f"{gun}/p_{p}.npz"); F = d["F"]; P.append(surf(d["V"].astype(float), np.concatenate([F[:, :3], F[:, [0, 2, 3]]]), n))
    P = np.concatenate(P); lo = np.array(lo); S = ((np.array(hi) - lo) / h).astype(int); i = np.floor((P - lo) / h).astype(int); i = i[((i >= 0) & (i < S)).all(1)]; o = np.zeros(S, bool); o[tuple(i.T)] = 1
    L, _ = nd.label(~nd.binary_dilation(o, iterations=3)); k = np.unique(np.concatenate([L[:, 0].ravel(), L[:, -1].ravel()])); s = o | ~nd.binary_dilation(np.isin(L, k[k > 0]), iterations=3); D = ((nd.distance_transform_edt(~s) - nd.distance_transform_edt(s)) * h + h * .45).astype(np.float32)
    return lambda q: nd.map_coordinates(D, ((q - lo) / h - .5).T, order=1, mode="nearest")
def solve(sd, suit, side, C, HS=.92, log=print):
    D = "_" + side; d = np.load(f"{suit}/fp/p_arm{side}.npz"); FR = dict(zip([str(x) for x in d["FRn"]], d["FRm"].astype(float))); bn = [str(x) for x in d["bones"]]; B = d["B"][:, 0]; F = d["F"]; V = d["V"].astype(float); names = ["Hand" + D] + [f"{f}_{i}{D}" for f in FG + ("Thumb",) for i in (1, 2, 3)]; bi = B[F[:, 0]]; P, own = [], []
    for k, b in enumerate(names): f = F[bi == bn.index(b)]; T = np.concatenate([f[:, :3], f[:, [0, 2, 3]]]); P.append(surf(V, T, 1100 if k == 0 else 190)); own += [k] * len(P[-1])
    P = np.concatenate(P); own = np.array(own); hand = FR[names[0]]; sg = np.sign(np.linalg.det(hand[:3, :3])); O = hand[:3, 3]; J = {k: FR[b][:3, 3] for k, b in enumerate(names)}; X = {k: un(FR[b][:3, 0]) for k, b in enumerate(names)}; Y = {k: un(FR[b][:3, 1]) for k, b in enumerate(names)}; Z = {k: un(FR[b][:3, 2]) for k, b in enumerate(names)}
    f = un(C["f"]); y = np.array(C["d"], float); y = un(y - f * (y @ f)); W0 = np.stack([sg * np.cross(y, -f), y, -f], 1); p0 = np.array(C["c"]) + y * .030 * HS - f * .080 * HS; Rh = hand[:3, :3] / np.linalg.norm(hand[:3, :3], axis=0)
    palm = {k: np.where((own == k) & (((P - P[own == k].mean(0)) @ Y[k]) < -.002))[0] for k in range(16)}; cen = {k: np.where(own == k)[0] for k in range(16)}; s_ = sg if side == "R" else sg
    def pose(x):
        M = [None] * 16; M[0] = (Ro.from_rotvec(x[3:6]).as_matrix() @ W0 @ Rh.T, None); M[0] = (M[0][0], p0 + x[:3]); rot = lambda a, t: Ro.from_rotvec(a * t).as_matrix()
        def ch(p, q, R): A, t = M[p]; M[q] = (A @ R, A @ ((J[q] - (O if p == 0 else J[p])) * HS) + t)
        for i in range(4): a = x[6 + 4 * i:10 + 4 * i]; q = 1 + 3 * i; ch(0, q, rot(Y[q], a[3]) @ rot(X[q], -a[0])); ch(q, q + 1, rot(X[q + 1], -a[1])); ch(q + 1, q + 2, rot(X[q + 2], -a[2]))
        a = x[22:26]; ch(0, 13, rot(Y[13], a[0]) @ rot(Z[13], a[1])); ch(13, 14, rot(X[14], -a[2])); ch(14, 15, rot(X[15], -a[3])); return M
    def put(M, P=P, own=own):
        o = np.empty_like(P)
        for k in range(16): q = own == k; o[q] = ((P[q] - (O if k == 0 else J[k])) * HS) @ M[k][0].T + M[k][1]
        return o
    aim, thumb = C.get("aim"), C.get("tip"); lim = C.get("line"); st = dict(ts=1., tw=1., pw=70.); w = np.where(own == 0, .6, 1.2)
    def res(x):
        V = put(pose(x)); s = sd(V); r = [st["pw"] * w * np.minimum(s + .0010, 0) * np.where(own > 12, st["ts"], 1.)]
        if aim is not None: c = V[cen[3]].mean(0); r.append(30 * (c - np.array(aim)) * (1, .5, 1))
        for k in ((6, 9, 12, 5, 8, 11) if aim is not None else (3, 6, 9, 12, 2, 5, 8, 11)): r.append([10 * max(np.sort(s[palm[k]])[:8].mean() - .001, 0)])
        r.append([12 * max(np.sort(s[palm[0]])[:40].mean() - .002, 0), 10 * max(np.sort(s[palm[15]])[:8].mean() - .001, 0)])
        if lim is not None: r.append(12 * np.maximum(V[own == 5][::3, 2] - lim, 0)); r.append(6 * np.maximum(V[own == 4][::3, 2] - lim - .012, 0))
        if aim is not None: r.append([v for k in (6, 9, 12) for v in (9 * max(.026 - V[palm[k]].mean(0)[1], 0), 9 * max(V[palm[k]].mean(0)[0] - C.get("wrap", .030), 0))])       # 손끝은 손잡이 앞을 돌아 왼쪽 면에
        if thumb is not None: r.append(st["tw"] * 5 * (V[palm[15]].mean(0) - np.array(thumb)))
        a = x[6:22].reshape(4, 4); r += [.02 * (a[:, 2] - .6 * a[:, 1]), .10 * a[:, 3], .010 * x[22:26], C.get("keep", .12) * x[3:6], .03 * np.diff(a[1:, 0])]; return np.concatenate([np.ravel(v) for v in r])
    k0 = np.radians([K0[f_] for f_ in FG]); lo = np.r_[-np.ones(3) * .06, -np.ones(3) * .8, np.c_[k0 - .05, np.full(4, -.20)].ravel(), -1.3, -1.3, -.5, -.4]; hi = np.r_[np.ones(3) * .06, np.ones(3) * .8, np.c_[k0 + np.radians([88, 100, 75]), np.full(4, .20)].ravel(), 1.3, 1.3, 1.1, 1.2]; XS = np.r_[np.ones(3) * .01, np.ones(23) * .3]; go = lambda x, n: least_squares(res, np.clip(x, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), max_nfev=n, x_scale=XS); L = []
    for curl in (.45, .8):
        for th in ((0, 0), (.7, 0), (-.7, 0), (0, .7), (0, -.7)):
            x = np.zeros(26); x[6:22] = np.c_[k0 + curl * np.array([1.1, 1.3, .7]), np.zeros(4)].ravel(); x[22:24] = th
            if aim is not None: x[6:9] = k0[0] + (.25, .45, .25)
            st.update(ts=0., tw=4.); s = go(x, 14); L.append((s.cost, len(L), s.x))
    best = None
    for c, _, x in sorted(L)[:4]:
        st.update(ts=.2, tw=2.5); x = go(x, 15).x; st.update(ts=1., tw=.8); s = go(x, 45)
        if best is None or s.cost < best.cost: best = s
    st["pw"] = 160.; best = go(best.x, 60); M = pose(best.x); Q, ow = [], []; g = np.random.default_rng(3)
    for k, b in enumerate(names): f_ = F[bi == bn.index(b)]; Q.append(surf(V, np.concatenate([f_[:, :3], f_[:, [0, 2, 3]]]), 9000 if k == 0 else 2500, 7)); ow += [k] * len(Q[-1])
    Q = put(M, np.concatenate(Q), np.array(ow)); s = sd(Q); ow = np.array(ow); rep = {names[k][:-2]: round(max(0., -float(s[ow == k].min())) * 1000, 1) for k in range(16)}; log(side, "오차", round(best.cost, 4), "파고듦 최대 mm", rep); log("  겉면까지 mm", {names[k][:-2]: round(float(s[ow == k].min()) * 1000, 1) for k in (3, 6, 9, 12, 15)}, "검지 끝 가운데", Q[ow == 3].mean(0).round(3), "각(도)", np.degrees(best.x[3:26]).round().astype(int).tolist())
    Wh = M[0][0] @ Rh; f2, y2 = -Wh[:, 2], Wh[:, 1]; return dict(M={names[k]: (M[k][0], M[k][1], (O if k == 0 else J[k]), HS) for k in range(16)}, C={**C, "f": f2, "d": y2, "c": M[0][1] - y2 * .030 * HS + f2 * .080 * HS}, rep=rep)
