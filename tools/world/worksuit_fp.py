"""강화복 1인칭 팔: 몸통과 따로 놓는다(아래팔과 손만, 통은 가늘게). python worksuit_fp.py 작업폴더 이름 ['{"바꿀 값": ..}']
원점 = 눈, +X 앞, +Y 왼쪽, +Z 위. 손은 (손가락 방향, 손등 방향, 손바닥이 닿는 자리)로 놓고, 손가락은 총 겉면에 닿을 때까지 오므린다.
→ {폴더}/pose_fp_<이름>/p_armL.npz, p_armR.npz, gun.json, 미리보기 {폴더}/fpv_<이름>.jpg"""
import sys, os, json; os.environ["OPENBLAS_NUM_THREADS"] = "1"; import numpy as np
from scipy.spatial import cKDTree
A = lambda *x: np.array(x, float); unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
def rx(d): c, s = np.cos(np.radians(d)), np.sin(np.radians(d)); m = np.eye(4); m[1:3, 1:3] = [[c, -s], [s, c]]; return m
def rot(ax, d):
    x, y, z = unit(ax); c, s = np.cos(np.radians(d)), np.sin(np.radians(d)); K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); return np.eye(3) + s * K + (1 - c) * K @ K
def eul(yaw, pitch, roll): return rot((0, 0, 1), yaw) @ rot((0, 1, 0), -pitch) @ rot((1, 0, 0), roll)
FING = ("Index", "Middle", "Ring", "Little")
# 총마다: W 총 원점, turn (왼쪽으로, 위로, 기울기) 도, 손: f 손가락 방향, d 손등 방향, c 손바닥이 닿는 자리(총 좌표), arm 아래팔이 뻗는 방향(팔꿈치 → 손목, 눈 좌표), max 손가락 마디 한계
CFG = {
    "rifle": dict(mesh="gun", asset="arms/carbine_scout/carbine_scout", W=(.43, -.165, -.235), turn=(8, 6, 12),
        R=dict(f=(.86, -.40, -.25), d=(-.50, -.86, .05), c=(-.058, -.012, -.066), arm=(.70, .25, .65), trig=(8, 22, 14), tip=(-.01, .035, -.045)),
        L=dict(f=(.20, -.55, .80), d=(-.25, .80, -.55), c=(.205, .016, .045), arm=(.46, -.40, .80))),
    "pistol": dict(mesh="pistol", asset="arms/pistol_gauss/pistol_gauss", W=(.43, -.10, -.135), turn=(4, 2, 4), R=dict(f=(.93, .10, -.18), d=(-.30, -.93, .10), c=(-.045, -.017, -.045), arm=(.72, .16, .55), trig=(8, 22, 14)), L=None),
    "drill": dict(mesh="drill", asset="tools/tool_drill/tool_drill", W=(.42, -.150, -.150), turn=(3.5, 1.5, 0), R=dict(f=(.93, .10, -.18), d=(-.30, -.93, .10), c=(-.045, -.017, -.045), arm=(.72, .16, .55), trig=(8, 22, 14)),
        L=dict(f=(.45, -.80, .10), d=(-.05, .45, -.89), c=(.165, .012, .030), arm=(.70, -.46, .54)))}
HS, SLIM, SHORT, TW = .92, .56, 1.0, 50                                                   # 손 크기, 아래팔 굵기와 길이, 손목 비틀림 한계(도)
def surf(V, F, n, rng):
    T = np.concatenate([F[:, :3], F[:, [0, 2, 3]]]); a = V[T[:, 0]]; c = np.cross(V[T[:, 1]] - a, V[T[:, 2]] - a); ar = np.linalg.norm(c, axis=1); i = rng.choice(len(T), n, p=ar / ar.sum()); r = rng.random((n, 2)); m = r.sum(1) > 1; r[m] = 1 - r[m]; t = T[i]; return V[t[:, 0]] + (V[t[:, 1]] - V[t[:, 0]]) * r[:, :1] + (V[t[:, 2]] - V[t[:, 0]]) * r[:, 1:]
def solve(out, side, C, G4, tree):
    """한 팔의 뼈마다 변환(세운 모습 → 눈 좌표)"""
    D = "_" + side; d = dict(np.load(f"{out}/fp/p_arm{side}.npz")); FR = dict(zip([str(x) for x in d["FRn"]], d["FRm"])); bn = [str(x) for x in d["bones"]]; hand = FR["Hand" + D]; sg = np.sign(np.linalg.det(hand[:3, :3])); inv = np.linalg.inv; S = np.diag([HS, HS, HS, 1])
    f = unit(A(*C["f"])); y = A(*C["d"]); y = unit(y - f * (y @ f)); W = np.eye(4); W[:3, :3] = np.stack([sg * np.cross(y, -f), y, -f], 1); W[:3, 3] = A(*C["c"]) + y * .030 * HS + f * -.080 * HS; W = G4 @ W; M = {"Hand" + D: W @ S @ inv(hand)}; cur = {}
    R = .0142 * HS
    for nm in FING + ("Thumb",):
        P = [hand] + [FR[f"{nm}_{i}{D}"] for i in (1, 2, 3)]; rel = [inv(P[i]) @ P[i + 1] for i in range(3)]; L = [np.linalg.norm(P[i + 1][:3, 3] - P[i][:3, 3]) for i in (1, 2)]; L.append(L[1] * .85); th = nm == "Thumb"; k0 = (0, 0, 0) if th else dict(Index=(-32, -26, -14), Middle=(-33, -28, -15), Ring=(-35, -30, -16), Little=(-37, -33, -17))[nm]
        for i in range(3): rel[i] = rel[i].copy(); rel[i][:3, 3] *= HS
        if th and C.get("thumb"): rel[0] = rel[0] @ np.block([[rot((0, 1, 0), C["thumb"][0]) @ rot((0, 0, 1), C["thumb"][1]), np.zeros((3, 1))], [np.zeros((1, 3)), 1]])
        if th and C.get("tip"):                                                                # 엄지 끝이 갈 자리(총 좌표)를 두고, 파고들지 않는 각을 찾는다
            goal = (G4 @ np.r_[C["tip"], 1])[:3]; best = (9, None); P0 = W @ rel[0]
            for a_ in range(-60, 61, 12):
                for b_ in range(-60, 61, 12):
                    for c_ in range(-24, 49, 12):
                        for e_ in range(-10, 51, 15):
                            m0 = P0.copy(); m0[:3, :3] = m0[:3, :3] @ rot((0, 1, 0), a_) @ rot((0, 0, 1), b_); q = []; m = m0
                            for i, cu in enumerate((c_, e_, e_)): m = (m if i == 0 else m @ rel[i]) @ rx(-cu); q.append(m[:3, 3] - m[:3, 2] * (np.linspace(.2, 1, 4)[:, None] * L[i] * HS))
                            q = np.concatenate(q); near = tree.query(q)[0]; ins = (((q - G4[:3, 3]) @ G4[:3, :3])[3:, 1] < 0).sum() if C.get("left", 1) else 0
                            sc = np.linalg.norm(q[-1] - goal) + 3 * np.clip(R * 1.05 - near[2:], 0, None).sum() + .02 * ins + .0002 * (abs(a_) + abs(b_)) - .035 * float(m[:3, 1] @ (G4[:3, :3] @ unit((-.3, .8, .5))))
                            if sc < best[0]: best = (sc, m0, (c_, e_, e_))
            base = best[1]; an = list(best[2])
            for i in range(3): base = (base if i == 0 else base @ rel[i]) @ rx(-an[i]); M[f"{nm}_{i + 1}{D}"] = base @ S @ inv(FR[f"{nm}_{i + 1}{D}"])
            cur[nm] = an + [round(best[0], 3)]; continue
        base = W; lim = (55, 60, 60) if th else (88, 95, 70); an = []
        for i in range(3):
            def hit(c):
                m = base @ rel[i] @ rx(-(k0[i] + c)); q = m[:3, 3] - m[:3, 2] * (np.linspace(.25, 1, 5)[:, None] * L[i] * HS); return tree.query(q)[0].min() < R * (1.12 if th else 1.)
            if nm == "Index" and C.get("trig"): c = C["trig"][i]
            else:
                c = -25. if th else 0.
                while c < lim[i] and not hit(c): c += 2.
            an.append(c); base = base @ rel[i] @ rx(-(k0[i] + c)); M[f"{nm}_{i + 1}{D}"] = base @ S @ inv(FR[f"{nm}_{i + 1}{D}"])
        cur[nm] = [round(float(x)) for x in an]
    # 아래팔: 손목에서 거꾸로 놓고, 손등과 이루는 비틀림을 TW 안에 둔다
    a = unit(A(*C["arm"])); yh = W[:3, 1]; y0 = unit(yh - a * (yh @ a)); up = A(*C.get("top", (0, 0, 1))); up = unit(up - a * (up @ a)); t = np.degrees(np.arctan2(np.cross(y0, up) @ a, y0 @ up)); t = np.clip(t, -TW, TW); y1 = rot(a, t) @ y0
    la = FR["LowerArm" + D]; Lz = np.linalg.norm(hand[:3, 3] - la[:3, 3]) ; E = np.eye(4); E[:3, :3] = np.stack([sg * np.cross(y1, -a), y1, -a], 1); E[:3, 3] = W[:3, 3] - a * Lz * SHORT; M["LowerArm" + D] = E; bend = np.degrees(np.arccos(np.clip(f @ G4[:3, :3].T @ a if 0 else (G4[:3, :3] @ f) @ a, -1, 1)))
    print(side, "비틀림", round(float(t)), "손목 꺾임", round(float(bend)), "팔꿈치", E[:3, 3].round(2).tolist(), cur)
    V, N = d["V"].astype(float), d["N"].astype(float); B = d["B"][:, 0]; v2, n2 = np.zeros_like(V), np.zeros_like(N)
    for i, b in enumerate(bn):
        q = B == i
        if b not in M or not q.any(): continue
        if b.startswith("LowerArm"):
            p = (V[q] - la[:3, 3]) @ la[:3, :3]; n = N[q] @ la[:3, :3]; r = np.hypot(p[:, 0], p[:, 1]); w = np.where((r < .068) & (p[:, 2] < -Lz + .050), .90 * HS, SLIM)[:, None]; p = np.c_[p[:, :2] * w, p[:, 2] * SHORT]; n = np.c_[n[:, :2] / w, n[:, 2] / SHORT]
            v2[q] = p @ E[:3, :3].T + E[:3, 3]; n2[q] = n @ E[:3, :3].T
        else: v2[q] = V[q] @ M[b][:3, :3].T + M[b][:3, 3]; n2[q] = N[q] @ M[b][:3, :3].T
    keep = np.isin(d["B"][d["F"][:, 0], 0], [i for i, b in enumerate(bn) if b in M]); d["V"] = v2.astype(np.float32); d["N"] = (n2 / (np.linalg.norm(n2, axis=1, keepdims=True) + 1e-9)).astype(np.float32); d["F"] = d["F"][keep]; d["M"] = d["M"][keep]; return d
COL = dict(paint=(118, 122, 100), paint2=(98, 100, 88), dark=(52, 52, 54), steel=(120, 120, 122), black=(24, 24, 26), glove=(46, 44, 42), rubber=(36, 36, 38), orange=(200, 96, 30), screen=(120, 200, 220), gun=(70, 78, 66))
def view(fn, parts, H=540, fov=70):
    rng = np.random.default_rng(0); Wd = H * 16 // 9; I = np.zeros((H, Wd, 3)) + 150; Z = np.full((H, Wd), 1e9); k = H / 2 / np.tan(np.radians(fov / 2)); lit = unit((-.35, .55, .85))
    for d, col in parts:
        V, F, N = d["V"].astype(float), d["F"], d["N"]; T = np.concatenate([F[:, :3], F[:, [0, 2, 3]]]); Mt = np.concatenate([d["M"], d["M"]]); c = V[T].mean(1); ok = (c[:, 0] > .02) & (np.abs(c[:, 1] / c[:, 0]) * k < Wd / 2 + 30) & (np.abs(c[:, 2] / c[:, 0]) * k < H / 2 + 30); T, Mt, c = T[ok], Mt[ok], c[ok]; a = V[T[:, 0]]; ar = np.linalg.norm(np.cross(V[T[:, 1]] - a, V[T[:, 2]] - a), axis=1) / c[:, 0] ** 2; i = rng.choice(len(T), 1300000, p=ar / ar.sum()); r = rng.random((len(i), 2)); m = r.sum(1) > 1; r[m] = 1 - r[m]; t = T[i]; P = V[t[:, 0]] * (1 - r.sum(1))[:, None] + V[t[:, 1]] * r[:, :1] + V[t[:, 2]] * r[:, 1:]; n = N[t[:, 0]]
        x = (Wd / 2 - P[:, 1] / P[:, 0] * k).astype(int); y = (H / 2 - P[:, 2] / P[:, 0] * k).astype(int); o = (P[:, 0] > .02) & (x >= 0) & (x < Wd) & (y >= 0) & (y < H); x, y, z, n, mt = x[o], y[o], P[o, 0], n[o], Mt[i][o]; pal = np.array([COL.get(str(q), (90, 90, 84)) if col is None else col for q in d["names"]], float); cc = pal[mt] * (.45 + .75 * np.clip(n @ lit, 0, 1))[:, None]
        s = np.argsort(-z); x, y, z, cc = x[s], y[s], z[s], cc[s]; b = np.full((H, Wd), 1e9); b[y, x] = z; J = np.zeros((H, Wd, 3)); J[y, x] = cc; w = b < Z; Z[w] = b[w]; I[w] = J[w]
    from PIL import Image, ImageFilter; Image.fromarray(I.clip(0, 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)).save(fn, quality=88); arm = (Z < 1e8); print("화면 높이에서 가장 위", round(float(np.where(arm.any(1))[0].min() / H), 2), "덮은 넓이", round(float(arm.mean()), 3))
def main(out, name, over=None):
    c = json.loads(json.dumps(CFG[name.split("-")[0]])); 
    for k, v in (over or {}).items(): c[k] = {**c[k], **v} if isinstance(v, dict) and c.get(k) else v
    g = dict(np.load(f"{out}/g_{c['mesh']}.npz")); G = np.eye(4); G[:3, :3] = eul(*c["turn"]); G[:3, 3] = c["W"]; g["V"] = g["V"].astype(float) @ G[:3, :3].T + G[:3, 3]; g["N"] = g["N"] @ G[:3, :3].T; tree = cKDTree(surf(g["V"], g["F"], 120000, np.random.default_rng(1))); D = f"{out}/pose_fp_{name}"; os.makedirs(D, exist_ok=True); L = [(g, COL["gun"])]
    for s in "LR":
        fn = f"{D}/p_arm{s}.npz"
        if not c.get(s): os.path.exists(fn) and os.remove(fn); continue
        d = solve(out, s, c[s], G, tree); np.savez(fn, **d); L.append((d, None))
    json.dump(dict(at=G[:3, 3].tolist(), R=G[:3, :3].tolist(), asset=c["asset"]), open(D + "/gun.json", "w")); view(f"{out}/fpv_{name}.jpg", L)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)
