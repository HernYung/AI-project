"""weapon_build의 총을 강화복 장갑 손이 쥔 1인칭 배치(원점 = 눈). worksuit_fp의 풀이를 그대로 부른다.
python weapon_fp.py 총폴더 강화복폴더 나갈폴더 ['{"바꿀 값": ..}'] → p_armL.npz, p_armR.npz, gun.json, fpv.jpg"""
import sys, os, json, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import worksuit_fp as F, weapon_grip as WG
CFG = dict(W=(.41, -.150, -.205), turn=(8, 4, 12), R=dict(f=(.86, -.40, -.25), d=(-.50, -.86, .05), c=(-.056, -.016, -.056), arm=(.70, .25, .65), aim=(.083, 0, -.028), tip=(-.004, .044, -.060), line=-.058), L=dict(f=(.40, -.88, .10), d=(-.05, .30, -.95), c=(.330, .020, -.030), arm=(.68, -.46, .54)))
PISTOL = dict(W=(.42, -.105, -.150), turn=(6, 3, 6), R=dict(f=(.86, -.36, -.12), d=(-.50, -.86, .05), c=(-.060, -.020, -.074), arm=(.72, .16, .55), aim=(.083, 0, -.043), tip=(-.012, .040, -.052), line=-.062), L=None)
MINER = dict(W=(.40, -.150, -.300), turn=(6, 5, 4), R=dict(f=(.86, -.36, -.25), d=(-.50, -.86, .05), c=(-.060, -.018, -.060), arm=(.72, .22, .62), aim=(.083, 0, -.030), tip=(-.004, .044, -.060), line=-.058), L=dict(f=(.12, -.96, .10), d=(-.05, .12, 1), c=(.162, .040, .2290), arm=(.78, -.48, .34)))
FLASH = dict(W=(.40, -.165, -.115), turn=(3, 0, 0), R=dict(f=(.97, -.20, -.10), d=(-.20, -.97, .0), c=(.004, -.026, -.085), arm=(.74, .20, .55), tip=(.018, .030, -.050), left=0), L=None)
WRIST = dict(wrist=(.36, .015, -.155), f=(.22, -1, .10), up=(-.30, -.05, 1))                    # 단말을 들어 보는 자세(fp_gear.look_wrist와 같다)
g_, s_, o = sys.argv[1:4]; kind = os.path.basename(g_); c = PISTOL if "pis" in kind else MINER if kind == "miner" else FLASH if kind == "flash" else dict(WRIST, W=(0, 0, 0), turn=(0, 0, 0)) if kind == "wrist" else CFG
for k, v in (json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}).items(): c[k] = {**c[k], **v} if isinstance(v, dict) else v
os.makedirs(o, exist_ok=True); G = np.eye(4); G[:3, :3] = F.eul(*c["turn"]); G[:3, 3] = c["W"]; L = []; P = []; Q = []; n = 0
if kind == "wrist": x_ = F.unit(c["f"]); z_ = np.array(c["up"], float); z_ = F.unit(z_ - x_ * (z_ @ x_)); G[:3, :3] = np.stack([x_, np.cross(z_, x_), z_], 1); G[:3, 3] = c["wrist"]
for p in ("Frame", "Trigger", "Magazine", "Bolt", "Bit", "Head", "Lid", "Wing", "Keys", "Knob", "Latch", "Ant"):
    if not os.path.exists(f"{g_}/p_{p}.npz"): continue
    d = dict(np.load(f"{g_}/p_{p}.npz")); d["V"] = d["V"].astype(float) @ G[:3, :3].T + G[:3, 3]; N = d["N"].astype(float); a = np.abs(N).sum(1) < .5; fn = np.zeros_like(N); T = d["F"]; q = np.cross(d["V"][T[:, 1]] - d["V"][T[:, 0]], d["V"][T[:, 2]] - d["V"][T[:, 0]]); [np.add.at(fn, T[:, i], q) for i in range(4)]; fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12; d["N"] = np.where(a[:, None], fn, N @ G[:3, :3].T); L.append((d, None)); P.append(d["V"]); Q.append(d["F"] + n); n += len(d["V"])
tree = F.cKDTree(F.surf(np.concatenate(P), np.concatenate(Q), 160000, np.random.default_rng(1)))
F.COL.update(paint=(112, 114, 102), paint2=(74, 72, 66), steel2=(120, 124, 124), copper=(170, 100, 62), copper2=(140, 92, 70), wrap=(92, 80, 62), burnt=(64, 58, 52), hose=(30, 30, 30), pad=(84, 74, 60), glow=(190, 226, 255), glow2=(150, 206, 255), lens=(16, 26, 34))
if kind == "wrist":                                                                     # 팔에 찬 채 들어 본다: 손은 가볍게 쥔다
    HS = F.HS; f_, d_ = G[:3, 0], G[:3, 2]; at = G[:3, 3] - d_ * .030 * HS + f_ * .080 * HS; far = F.cKDTree(np.array([[9., 9., 9.]])); near = F.cKDTree(at + f_ * .02 - d_ * .030 + np.random.default_rng(2).normal(size=(4000, 3)) * .012); d = F.solve(s_, "L", dict(f=f_, d=d_, c=at, arm=f_, top=d_), np.eye(4), near)
    np.savez(f"{o}/p_armL.npz", **d); L.append((d, None)); json.dump(dict(at=G[:3, 3].tolist(), R=G[:3, :3].tolist()), open(o + "/gun.json", "w")); F.view(o + "/fpv.jpg", L); sys.exit()
ex = np.concatenate([np.load(f"{g_}/p_{p}.npz")["V"] for p in ("Frame", "Head") if os.path.exists(f"{g_}/p_{p}.npz")]); sd = WG.solid(g_) if kind not in ("miner", "flash") else WG.solid(g_, ex.min(0) - .06, ex.max(0) + .06, .0015 if kind == "flash" else .0018)
for s in "LR":
    if not c.get(s): continue
    q = WG.solve(sd, s_, s, c[s], F.HS); C2 = {k: v for k, v in q["C"].items() if k != "tip"}; d = F.solve(s_, s, {**C2, "trig": (0, 0, 0)}, G, tree); d0 = np.load(f"{s_}/fp/p_arm{s}.npz"); bn = [str(x) for x in d0["bones"]]; V, N, B = d0["V"].astype(float), d0["N"].astype(float), d0["B"][:, 0]      # 아래팔은 worksuit_fp가, 손과 손가락은 weapon_grip이 놓는다
    for b, (A, t, o0, k) in q["M"].items(): i = B == bn.index(b); R = G[:3, :3] @ A; d["V"][i] = ((V[i] - o0) * k) @ R.T + G[:3, :3] @ t + G[:3, 3]; d["N"][i] = N[i] @ R.T
    np.savez(f"{o}/p_arm{s}.npz", **d); L.append((d, None)); q = {k: d[k] for k in d}; q["V"] = ((d["V"] - G[:3, 3]) @ G[:3, :3]).astype(np.float32); q["N"] = (d["N"] @ G[:3, :3]).astype(np.float32); np.savez(f"{o}/g_{s}.npz", **{k: q[k] for k in ("V", "N", "F", "M", "names", "C")})      # g_: 총 좌표(근접 확인용)
F.COL.update(paint=(112, 114, 102), paint2=(74, 72, 66), steel2=(120, 124, 124), copper=(170, 100, 62), copper2=(140, 92, 70), wrap=(92, 80, 62), burnt=(64, 58, 52), hose=(30, 30, 30), pad=(84, 74, 60), glow=(190, 226, 255), glow2=(150, 206, 255))
json.dump(dict(at=G[:3, 3].tolist(), R=G[:3, :3].tolist()), open(o + "/gun.json", "w")); F.view(o + "/fpv.jpg", L)
