"""강화복 관절 시험: 관절 하나씩 굽힌 자세를 만들고 실린더의 봉이 통 안에 남는지 잰다.  python worksuit_bend.py 폴더 이름[:각],...  → 폴더/bend_이름_각/"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import worksuit_rig as w
from worksuit_rig import A, X, Y, Z, aa, h
T_ = {"shoulder": [("UpperArm_L", X, 1)], "raise": [("UpperArm_L", Y, -1)], "elbow": [("LowerArm_L", None, 1)], "hip": [("UpperLeg_L", Y, -1)], "knee": [("LowerLeg_L", Y, 1)], "ankle": [("Foot_L", Y, -1)], "squat": [("UpperLeg_L", Y, -1), ("LowerLeg_L", Y, 1)], "twist": [("Spine", Z, .5), ("Chest", Z, .5)], "bow": [("Spine", Y, .5), ("Chest", Y, .5)], "neck": [("Head", Z, 1)]}
PART = dict(shoulder=["armL", "chest", "collar", "back"], raise_=[], elbow=["armL"], hip=["legL", "belt", "core"], knee=["legL"], ankle=["legL"])
def limits(R):
    """봉이 통에서 빠지거나 통 밑을 뚫는 실린더: (이름, 핀 사이, 남은 물림 mm, 바닥 여유 mm)."""
    return {n: (round(d * 1000), round((bar + rod - d) * 1000), round((d - rod) * 1000)) for n, (d, rod, bar, d0) in R.gap.items()}
def stand(R):
    """세운 모습(만든 자세)의 뼈 각. G = 쉬는 모습에서 세운 모습으로의 회전."""
    h.use(R.SU); m = h.M(1); K = R.SU
    for n in K.n:
        if n in R.bind and n in R.FR: m.G[0, K.i[n]] = R.FR[n][:3, :3] @ R.bind[n][:3, :3].T
    return m
if __name__ == "__main__":
    out = sys.argv[1]; R = w.Rig(out); KEEP = sys.argv[3].split(",") if len(sys.argv) > 3 else []      # 셋째 인자 = 저장할 부위. 없으면 재기만 한다(자세 사본은 그린 뒤 버린다)
    for q in sys.argv[2].split(","):
        n, _, a = q.partition(":"); a = float(a or 0); m = stand(R); K = R.SU
        for b, ax, g in T_[n]:
            d = b[-2:]
            if ax is None: u, l = (R.FR[x + d][:3, 3] for x in ("UpperArm", "LowerArm")); f = R.FR["Hand" + d][:3, 3] - l; ax = w.unit(np.cross(u - l, f)); base = np.degrees(np.arccos(np.clip(w.unit(l - u) @ w.unit(f), -1, 1))); r = np.radians(base - a) if g else 0
            else: r = np.radians(a * g)
            m.turn(b, aa(A(ax, float)[None], A([r])))
        O = R.pose(m, 0); L = limits(R); print(q, {k[4:]: v for k, v in L.items() if v[1] < 8 or v[2] < 4} or "실린더 정상")
        if not KEEP: continue
        D = f"{out}/bend_{n}_{int(a)}"; os.makedirs(D, exist_ok=True)
        for p in KEEP: np.savez(f"{D}/p_{p}.npz", **R.apply(O, p))
        json.dump({b: v.tolist() for b, v in O.items()}, open(D + "/bones.json", "w"))
