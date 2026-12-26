"""강화복 전용 걸음(걷기, 달리기): 발 통로 + 다리 풀기, 팔꿈치와 무릎은 한 축, 발목은 앞뒤 -22~26도, 좌우 10도 안.
python worksuit_gait.py 폴더 walk|run [장 수]  → 재기와 {폴더}/_gait_<이름>.jpg(옆 한 줄, 앞 한 줄)"""
import sys, os, json, shutil, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import worksuit_rig as w
from worksuit_rig import A, X, Y, Z, aa, h, mv, tr
from worksuit_bend import stand, limits
from scipy.interpolate import CubicSpline
ROLL, UP_, DN = 9., 24., 20.
# 한 걸음 주기(0 = 왼발이 닿음). foot: 때, x, 높이, 발 기울기(+ = 뒤꿈치 듦). st = 땅에 닿은 몫, v = 빠르기(m/s), Tc = 주기(초)
G_ = dict(
    walk=dict(heel=13, flat=.11, Tc=1.48, v=1.02, st=.64, x0=.43, lift=.31, off=38, foot=[(.715, -.45, .080, 42), (.80, -.13, .098, 22), (.90, .29, .080, -4), (.965, .452, .028, -12)], drop=.030, hz=[(0, -.010), (.16, -.076), (.32, -.062), (.64, .014), (.85, .010)], bob=.016, bph=.30, lean=8, nod=3.0, roll=3.2, yaw=4, sway=.042, arm=(-12, 9), el=(42, 50), ab=12, y=.205, hand=.5, late=.075),
    run=dict(up=1.1, dn=-1.5, Tc=.80, v=2.15, st=.50, x0=.30, lift=.25, off=30, foot=[(.545, -.590, .085, 38), (.66, -.375, .190, 44), (.77, -.03, .270, 26), (.865, .235, .262, 8), (.935, .345, .178, -2)], drop=.040, hz=[(0, .004), (.16, -.116), (.34, -.130), (.66, -.010), (.86, .036)], bob=.03, bph=.36, lean=29, nod=5.5, hl=.60, roll=4.6, yaw=8, sway=.036, toe=26, late=.05, arm=(-34, 6), wrist=10, el=(62, 76), ab=15, y=.210, paul=.85))
def path(g, p):
    """발 하나의 x, 높이, 기울기. 땅에 있는 동안은 몸에 대해 일정한 빠르기로 뒤로 간다."""
    V = g["v"] * g["Tc"]; st = g["st"]; p = p % 1; k = [(st, g["x0"] - V * st, 0, g["off"])] + g["foot"] + [(1, g["x0"], 0, -g.get("heel", 0))]; q = np.array(k, float)
    c = [CubicSpline(q[:, 0], q[:, i], bc_type=((1, a), (1, b))) for i, a, b in ((1, -V, -V), (2, g.get("up", .3), g.get("dn", -.55)), (3, g["off"] / (st - g["lift"]) * 1.2, 0))]; on = p < st
    f = np.clip((p - g["lift"]) / (st - g["lift"]), 0, 1); return np.where(on, g["x0"] - V * p, c[0](p)), np.where(on, 0, np.maximum(c[1](p), 0)), np.where(on, g["off"] * f * f * (1.6 - .6 * f) - g.get("heel", 0) * (1 - np.clip(p / g.get("flat", .10), 0, 1)) ** 2 * (1 + 2 * np.clip(p / g.get("flat", .10), 0, 1)), c[2](p))      # heel: 뒤꿈치부터 닿아 flat(주기의 몫) 동안 발바닥이 내려앉는다
def gait(R, n, T=48, ind=False):
    g = dict(G_[n]); ind and g.update(sway=g["sway"] * .15, yaw=g["yaw"] * .45); K = R.SU; s0 = stand(R); m = h.M(T); m.G[:] = s0.G; m.hip[:] = K.h("Hips"); t = np.arange(T) / T; c = lambda ph: np.cos(2 * np.pi * (t - ph)); m.info = dict(paul=g.get("paul"), loop=True, speed=g["v"], T=g["Tc"]); hp = K.h("Hips"); rad = np.radians; mid = g["st"] / 2
    hz = np.array(g.get("hz") or [(0, 0)]); m.hip[:, 2] = hp[2] - g["drop"] + (CubicSpline(np.r_[hz[:, 0], 1], np.r_[hz[:, 1], hz[0, 1]], bc_type="periodic")(2 * t % 1) if "hz" in g else g["bob"] * np.cos(4 * np.pi * (t - g["bph"]))); m.hip[:, 1] += g["sway"] * c(mid); m.hip[:, 0] += .012 * np.cos(4 * np.pi * (t - g["bph"] + .1))      # 디딘 다리 위로 무게를 옮긴다
    ty = lambda ax, d: aa(np.broadcast_to(ax, (T, 3)), rad(d) + 0 * t)
    g["lean"] = g["lean"] + g.get("nod", 0) * np.cos(4 * np.pi * (t - .13))                       # 디딜 때 상체가 함께 숙는다
    hl = g.get("hl", .35)                                                                       # 앞숙임 가운데 엉덩이가 맡는 몫(허리 뒤 실린더가 빠지지 않게)
    H = ty(Z, -g["yaw"] * c(0)) @ ty(Y, g["lean"] * hl) @ ty(X, -g["roll"] * c(mid)); leg = [j for d in "LR" for j in K.desc["UpperLeg_" + d]]; m.turn("Hips", H)
    m.turn("Spine", ty(Z, g["yaw"] * 1.0 * c(0)) @ ty(Y, g["lean"] * (1 - hl) * .46)); m.turn("Chest", ty(Z, g["yaw"] * .8 * c(0)) @ ty(Y, g["lean"] * (1 - hl) * .54) @ ty(X, g["roll"] * 1.2 * c(mid))); m.turn("Neck", ty(Y, -g["lean"] * .42) @ ty(Z, -g["yaw"] * .4 * c(0))); m.turn("Head", ty(Y, -g["lean"] * .36) @ ty(Z, -g["yaw"] * .4 * c(0)))
    for d, sg, ph in (("L", 1, 0.), ("R", -1, .5)):
        x, z, pt = path(g, t - ph); F = np.zeros((T, 6)); F[:, 0] = x; F[:, 1] = sg * g["y"]; F[:, 2] = z; F[:, 3] = sg * 6; F[:, 4] = pt; m.foot[d] = F
    h.legs(m); m.info["ankle"] = {}
    for d, sg, ph in (("L", 1, 0.), ("R", -1, .5)):
        S, Fo = m.g("LowerLeg_" + d), m.g("Foot_" + d); fw = mv(Fo, X); lo = mv(tr(S), fw); up = mv(tr(S), mv(Fo, Z)); du = w.unit(K.h("Foot_" + d) - K.h("LowerLeg_" + d)); a = np.degrees(np.arctan2(lo[:, 2], lo[:, 0])) ; r = np.degrees(np.arcsin(np.clip(up[:, 1], -1, 1))); yw = np.degrees(np.arctan2(lo[:, 1], lo[:, 0])); air = ((t - ph) % 1 > g["st"])
        a2 = np.clip(a, -DN, UP_); r2 = np.clip(r, -ROLL, ROLL); y2 = np.clip(yw, -10, 10); m.info["ankle"][d] = dict(a=(a.min(), a.max()), r=(r.min(), r.max()), ground=(a[~air].min(), a[~air].max()))
        D = S @ (aa(np.tile(Z, (T, 1)), rad(y2)) @ aa(np.tile(Y, (T, 1)), rad(-a2)) @ aa(np.tile(X, (T, 1)), rad(-r2))); k = air[:, None, None]; m.G[:, K.i["Foot_" + d]] = np.where(k, D, Fo); Fn = m.g("Foot_" + d); ep = np.arcsin(np.clip(-mv(Fn, X)[:, 2], -1, 1)); zt = m.fk()[:, K.i["Toe_" + d], 2] - K.h("Toe_" + d)[2]
        m.G[:, K.i["Toe_" + d]] = Fn @ aa(np.tile(Y, (T, 1)), -np.clip(ep - np.arcsin(np.clip((zt - .004) / .27, 0, 1)), 0, rad(g.get("toe", 55))))      # 앞코는 땅에 눌린 만큼만 꺾인다
        b = (sg > 0) * .5; q = (c(ph + .5 + .03) + 1) / 2; lo_, hi_ = g["arm"]; an = lo_ + (hi_ - lo_) * q; ch = m.g("UpperChest"); m.turn("UpperArm_" + d, aa(mv(ch, Y), rad(-an)) @ aa(mv(ch, X), rad(sg * g["ab"]) + 0 * t))
        D_ = "_" + d; u, l = (R.FR[q_ + D_][:3, 3] for q_ in ("UpperArm", "LowerArm")); f = R.FR["Hand" + D_][:3, 3] - l; ax = w.unit(np.cross(u - l, f)); base = np.degrees(np.arccos(np.clip(w.unit(l - u) @ w.unit(f), -1, 1))); e = g["el"][0] + (g["el"][1] - g["el"][0]) * q
        loc = R.bind["UpperArm" + D_][:3, :3] @ R.FR["UpperArm" + D_][:3, :3].T @ ax; m.turn("LowerArm_" + d, aa(mv(m.g("UpperArm_" + d), loc), rad(base - e)))                                  # 경첩 축 하나
        if g.get("wrist"): m.turn("Hand_" + d, aa(mv(m.g("Hand_" + d), R.bind["Hand" + D_][:3, :3] @ R.FR["Hand" + D_][:3, :3].T @ R.FR["Hand" + D_][:3, 0]), rad(-sg * g["wrist"] * q)))      # 앞으로 나온 손목을 손바닥 쪽으로
        k_ = g.get("hand", 1. if n == "run" else 0.); h.fingers(m, d, [(np.full(T, k_), "Fist"), (np.full(T, 1 - k_), "Relax")])      # 걷기: 반쯤 쥔 손
    if g.get("late"):                                                                          # 어깨판과 안테나는 몸보다 한 박자 늦다: 내려앉을 때 바깥 끝이 떠 있다가 뒤따라 떨어지고, 안테나는 디딜 때마다 휘청였다 잦아든다
        Tc = g["Tc"]; dl = g["late"] / Tc; f = 2 * np.pi * np.fft.rfftfreq(T, 1. / T); z = m.hip[:, 2]; vz = np.fft.irfft(np.fft.rfft(z) * 1j * f * np.exp(-1j * f * dl), T) / Tc; s_ = (np.arange(T)[:, None] / T - np.arange(-6, 2) * .5) * Tc - .04; w_ = np.where(s_ > 0, np.exp(-np.maximum(s_, 0) * 4.2) * np.sin(2 * np.pi * 2.4 * s_), 0).sum(1)
        m.info["late"] = dict(frames=dl * T, lift=np.clip(-vz * 14, -4.5, 4.5), ant=(7. if n == "walk" else 9.) * (w_ - w_.mean()))
    P = m.fk(); m.info["knee"] = [round(float(np.degrees(np.arccos(np.clip((w.unit(P[:, K.i["LowerLeg_L"]] - P[:, K.i["UpperLeg_L"]]) * w.unit(P[:, K.i["Foot_L"]] - P[:, K.i["LowerLeg_L"]])).sum(1), -1, 1)))[i])) for i in np.arange(0, T, T // 8)]; return m
def check(R, m, n):
    bad = {}
    for k in range(0, m.T, 2):
        R.pose(m, k)
        for a, v in limits(R).items():
            if v[1] < 5 or v[2] < 2: bad.setdefault(a[4:], []).append((k, v[1], v[2]))
    print(n, "내려앉음", round(m.info.get("drop", 0), 3), "무릎(8장)", m.info["knee"]); print("  발목 앞뒤/좌우(자르기 전), 땅에 닿을 때:", {d: {k: tuple(np.round(q).astype(int).tolist()) for k, q in v.items()} for d, v in m.info["ankle"].items()}); print("  실린더", bad or "정상")
if __name__ == "__main__":
    out, n = sys.argv[1:3]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 8; R = w.Rig(out); m = gait(R, n); check(R, m, n); D = f"{out}/pose_g"; os.makedirs(D, exist_ok=True); from PIL import Image; O_ = os.path.dirname(out.rstrip("/")); W = Image.new("RGB", (N * 300, 1080)); hy = [9, -9]; lz = 9
    for i in range(N):
        O = R.pose(m, (i * m.T // N + (2 if n == "run" else 0)) % m.T)
        for p in w.PARTS: r = R.apply(O, p); np.savez(f"{D}/p_{p}.npz", **r); hy = [min(hy[0], r["V"][:, 1].min()), max(hy[1], r["V"][:, 1].max())]; lz = min(lz, r["V"][:, 2].min())
        subprocess.run([sys.executable, O_ + "/pv.py", "../../_t.jpg", ",".join(w.PARTS), "s,f", "1.1", "2.45", "7e5"], env={**os.environ, "PVD": os.path.basename(out) + "/pose_g"}, check=True); im = Image.open(O_ + "/_t.jpg")
        for j in (0, 1): W.paste(im.crop((j * 900 + 200, 0, j * 900 + 700, 900)).resize((300, 540)), (i * 300, j * 540))
    shutil.rmtree(D); W.save(f"{O_}/_gait_{n}.jpg", quality=88); print("  폭", np.round(hy, 3), "가장 낮은 z", round(float(lz), 3))
