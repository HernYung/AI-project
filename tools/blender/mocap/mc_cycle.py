# 반복 구간 찾기: 루트 기준 관절 위치 + 속도가 가장 비슷한 두 프레임
import numpy as np, sys
f, pmin, pmax = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
lo = int(sys.argv[4]) if len(sys.argv) > 4 else 0; hi = int(sys.argv[5]) if len(sys.argv) > 5 else 10**9
d = np.load(f); P = d["P"]; nm = list(d["names"])
use = [nm.index(x) for x in ["lfoot","rfoot","ltibia","rtibia","lwrist","rwrist","head","lradius","rradius","ltoes","rtoes"]]
X = P[:, use] - P[:, :1]; X[..., 2] += 0  # 루트 기준
X = np.concatenate([X, P[:, :1, 2:3].repeat(3, 2) * 0 + P[:, :1, 2:3]], 1)
V = np.diff(X, axis=0, prepend=X[:1])
n = len(P); best = []
for i in range(max(lo, 2), min(n, hi)):
    for j in range(i + pmin, min(n - 1, hi, i + pmax + 1)):
        c = np.linalg.norm(X[i] - X[j]) + 3 * np.linalg.norm(V[i] - V[j])
        best.append((c, i, j))
best.sort()
seen = []
for c, i, j in best:
    if all(abs(i - a) > 5 for a, b in seen): seen.append((i, j)); print(f"{i}-{j} len {j-i} cost {c:.3f}")
    if len(seen) >= 6: break
