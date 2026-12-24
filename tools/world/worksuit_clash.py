"""자세마다 딱딱한 판끼리 파고든 정도. python worksuit_clash.py 폴더 [자세폴더,..]  세운 모습(원본)에서 이미 겹친 만큼은 뺀다. 단위: 파고든 점의 넓이(cm²), 깊이(mm)"""
import sys, os, glob; os.environ["OPENBLAS_NUM_THREADS"] = "1"; import numpy as np; from scipy.spatial import cKDTree as T
PARTS = "helmet collar chest core back armL armR belt legL legR".split(); HARD = {"patch", "paint", "paint2", "dark", "steel", "pad"}
def load(D, src):
    out = {}
    for p in PARTS:
        d = np.load(f"{D}/p_{p}.npz"); k = d["kind"]; vs = np.repeat(k[:, 2], k[:, 0]).astype(bool); nm = [str(x) for x in d["names"]]; ok = np.zeros(len(d["V"]), bool); hm = np.isin(d["M"], [i for i, n in enumerate(nm) if n in HARD]); ok[d["F"][hm].ravel()] = True; ok &= vs & (d["W"] == 0); b = d["B"][:, 0]
        for i, n in enumerate(d["bones"]):
            q = np.where(ok & (b == i))[0]
            if len(q): out[str(n)] = (d["V"][q], d["N"][q])
    return out
def clash(S, rng=np.random.default_rng(0)):
    tr = {n: T(v[::4]) for n, (v, _) in S.items()}; R = {}; key = list(S)
    for a in key:
        va = S[a][0]; g = va[rng.choice(len(va), min(9000, len(va)), False)]; dens = len(va) * 2.3e-3 ** 2 * 1e4 / len(g); lo, hi = va.min(0), va.max(0)
        for b in key:
            if a == b or (S[b][0].min(0) > hi).any() or (S[b][0].max(0) < lo).any(): continue
            d, i = tr[b].query(g, distance_upper_bound=.020); q = d < .020
            if not q.any(): continue
            j = i[q] * 4; dn = ((g[q] - S[b][0][j]) * S[b][1][j]).sum(1); inn = (dn < -.003) & (np.abs(dn) > d[q] * .6)
            if inn.any(): R[(a, b)] = (inn.sum() * dens, -dn[inn].min() * 1000)
    return R
def outer(v, n):
    """겉을 보는 점만: 부위의 긴 축에서 바깥을 향한 법선."""
    c = v.mean(0); w = np.linalg.eigh(np.cov((v[::7] - c).T))[1][:, 2]; q = v - c; q = q - np.outer(q @ w, w); return (q * n).sum(1) > .35 * np.linalg.norm(q, axis=1)
def deep(S0, S, far=.09, rng=np.random.default_rng(1)):
    """속이 찬 덩어리로 보고 잰 깊이: 세운 모습보다 새로 파고든 만큼(mm, 넓이 cm²). 판 두께에 막히지 않아 90mm까지 잰다."""
    R = {}; key = list(S); O_ = {b: np.where(outer(*S0[b]))[0][::3] for b in key}; O_ = {b: i for b, i in O_.items() if len(i) > 50}; t1 = {b: T(S[b][0][i]) for b, i in O_.items()}; t0 = {b: T(S0[b][0][i]) for b, i in O_.items()}
    def dep(tr, V, N, idx, p): d, i = tr.query(p, distance_upper_bound=far); ok = d < far; o = np.full(len(p), -1.); j = idx[i[ok]]; s = ((p[ok] - V[j]) * N[j]).sum(1); o[ok] = np.where(np.abs(s) > d[ok] * .75, -s, -1.); return o
    for a in key:
        va = S[a][0]; ia = O_.get(a)
        if ia is None: continue
        g = rng.choice(ia, min(6000, len(ia)), False); dens = len(ia) * 3 * 2.3e-3 ** 2 * 1e4 / len(g); lo, hi = va.min(0), va.max(0)
        for b in O_:
            if a == b or (S[b][0].min(0) > hi).any() or (S[b][0].max(0) < lo).any(): continue
            e = dep(t1[b], *S[b], O_[b], va[g]) - np.maximum(dep(t0[b], *S0[b], O_[b], S0[a][0][g]), 0); q = e > .005
            if q.sum() * dens > 3: R[(a, b)] = (q.sum() * dens, np.percentile(e[q], 95) * 1000)
    return R
def pieces(D):
    """뼈마다 닫힌 판 조각들(안쪽 면 포함). 쇠붙이 재질이 있는 거리 함수 조각만."""
    out = {}
    for p in PARTS:
        d = np.load(f"{D}/p_{p}.npz"); nm = [str(x) for x in d["names"]]; hm = np.isin(d["M"], [i for i, n in enumerate(nm) if n in HARD]); v0 = f0 = 0
        for n, nf, sdf in d["kind"]:
            if sdf and hm[f0:f0 + nf].any() and (d["W"][v0:v0 + n] == 0).all(): out.setdefault(str(d["bones"][d["B"][v0, 0]]), []).append((d["V"][v0:v0 + n], d["N"][v0:v0 + n]))
            v0 += n; f0 += nf
    return out
def punch(S, rng=np.random.default_rng(2), only=None):
    """쇠 속에 실제로 박힌 깊이(mm). S = {뼈: [(점, 법선), ..]}. A의 점이 B의 닫힌 판 안에 들면, 가장 가까운 겉면까지의 거리. 판을 뚫고 나가면 판 두께의 절반이 나온다. 속이 빈 어깨판의 빈 곳에 든 것은 박힌 것이 아니다."""
    R = {}; key = list(S); L = {a: np.concatenate([v for v, _ in S[a]]) for a in key}; L = {a: v[rng.choice(len(v), min(14000, len(v)), False)] for a, v in L.items()}; den = {a: sum(len(v) for v, _ in S[a]) * 3.0e-3 ** 2 * 1e4 / len(L[a]) for a in key}
    for b in key:
        for vb, nb in S[b]:
            lo, hi = vb.min(0), vb.max(0); t = None
            for a in key:
                if a == b: continue
                g = L[a]; g = g[((g > lo) & (g < hi)).all(1)]
                if len(g) < 4: continue
                t = t or T(vb); d, i = t.query(g, k=4, distance_upper_bound=.030); ok = np.isfinite(d[:, -1]); i = i[ok]; sd = np.einsum("nkj,nkj->nk", g[ok][:, None] - vb[i], nb[i]); inn = (sd < -.0012).all(1); z = inn.sum() * den[a]
                if z > 1: q = (z, np.percentile(d[ok][inn, 0], 98) * 1000); o = R.get((a, b), (0, 0)); R[(a, b)] = (o[0] + z, max(o[1], q[1]))
    return R
def stride(O, name, n=16):
    """한 걸음 전체를 n장으로 재서 짝마다 가장 깊은 값. 세운 모습에서 이미 박힌 짝은 그 깊이도 함께 적는다."""
    import worksuit_rig as w, worksuit_gait as g; R = w.Rig(O); m = g.gait(R, name); S0 = load(O, O); Q0 = pieces(O); b0 = punch(Q0); best, dp = {}, {}
    for k in range(0, m.T, m.T // n):
        B = R.pose(m, k); S = {b: ((v @ (M := (B[b] @ R.X(b)).astype(np.float32))[:3, :3].T + M[:3, 3]), nn @ M[:3, :3].T) for b, (v, nn) in S0.items() if b in B}
        mv_ = lambda b, v, nn: (v @ (M := (B[b] @ R.X(b)).astype(np.float32))[:3, :3].T + M[:3, 3], nn @ M[:3, :3].T)
        for q, v in punch({b: [mv_(b, *x) for x in L] for b, L in Q0.items() if b in B}).items():
            if v[1] > best.get(q, (0, 0, 0))[1]: best[q] = (*v, k)
        for q, v in deep(S0, S).items():
            if v[1] > dp.get(q, (0, 0, 0))[1]: dp[q] = (*v, k)
    return best, b0, dp
if __name__ == "__main__" and sys.argv[1] == "stride":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    for n in sys.argv[3].split(","):
        b, b0, dp = stride(sys.argv[2], n); print(n, "판 속에 박힌 깊이 mm(넓이cm², 장 | 세운 자세 mm):"); [print(f"   {a}→{c} {v[1]:.0f} ({v[0]:.0f}, {v[2]} | {b0.get((a, c), (0, 0))[1]:.0f})") for (a, c), v in sorted(b.items(), key=lambda x: -x[1][1])[:22]]; print("  속이 찬 것으로 볼 때 새 깊이:", "  ".join(f"{a}→{c} {v[1]:.0f}/{v[0]:.0f}@{v[2]}" for (a, c), v in sorted(dp.items(), key=lambda x: -x[1][1])[:14]))
elif __name__ == "__main__":
    O = sys.argv[1]; S0 = load(O, O); base = clash(S0); P = sys.argv[2].split(",") if len(sys.argv) > 2 else sorted(os.path.basename(x) for x in glob.glob(O + "/pose_*"))
    for p in P:
        R = clash(load(f"{O}/{p}", O)); L = {}
        for k, (s, d) in R.items(): e = s - base.get(k, (0, 0))[0]; e > 3 and L.__setitem__(k, (round(e), round(d)))
        Q = deep(S0, load(f"{O}/{p}", O)); print(p, "새로 파고든 깊이(넓이cm²/mm):", "  ".join(f"{a}→{b} {v[0]:.0f}/{v[1]:.0f}" for (a, b), v in sorted(Q.items(), key=lambda x: -x[1][1])[:12]))
        print(p, "합", sum(v[0] for v in L.values()), "|", "  ".join(f"{a}→{b} {v[0]}/{v[1]}" for (a, b), v in sorted(L.items(), key=lambda x: -x[1][0])[:14]), flush=True)
