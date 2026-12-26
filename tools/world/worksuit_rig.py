"""강화복의 뼈대와 자세. 뼈 이름은 게임의 사람 뼈대(human_kit)와 같고, 쉬는 방향도 같아서 사람 동작의 회전을 그대로 받는다.
더한 뼈: Pauldron_L/R(어깨 덩어리, 위팔을 일부만 따라감) Knee_L/R(무릎판, 정강이의 절반) Visor(바이저) Antenna(안테나).
사용(시스템 파이썬): python worksuit_rig.py 폴더 자세,.. [부위,..]   → {폴더}/pose_<자세>/p_<부위>.npz. 자세 = 동작이름[@몇째비율] 예: Walk@.25
조각의 점은 worksuit_build가 세운 모습에 있다. 뼈마다 '세운 틀'(FR)에서 '쉬는 틀'(bind)로 옮긴 다음 동작을 입힌다."""
import os, sys, json; os.environ.setdefault("OPENBLAS_NUM_THREADS", "2"); import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import human_motion as h, human_clips as hc
from human_motion import unit, aa, swing, rlerp, mv, tr, X, Y, Z, SG, F5
SKEL = os.environ.get("HUMAN_SKEL", "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/astro/anim/final/skeleton.json")
PARTS = "helmet collar chest core back armL armR belt legL legR".split(); FM = np.diag([1., -1, 1])
UPZ = .16; A = np.array
def cols(x, y, z): return np.stack([x, y, z], 1)
def limb(d, out): z = -unit(d); y = unit(A(out, float) - z * (z @ A(out, float))); return cols(np.cross(y, z), y, z)     # 조각 틀: Z = 몸 쪽, Y = 바깥
def stow_(c, frm, to, at):
    """세운 모습의 물건(가운데 c, 축 frm)을 등(가운데 at, 축 to)으로 옮기는 행렬."""
    R = np.stack([unit(A(x)) for x in to], 1) @ np.linalg.pinv(np.stack([unit(A(x)) for x in frm], 1)); u, _, v = np.linalg.svd(R); m = np.eye(4); m[:3, :3] = u @ v; m[:3, 3] = A(at) - u @ v @ A(c); return m
SHIELD = stow_((.054, .508, 1.254), ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), (-.462, 0, 1.47)); DRILL = stow_((.155, -.517, 1.245), ((.739, .041, -.672), (.199, .94, .276), (-.644, .338, -.687)), ((0, 0, -1), (0, 1, 0), (-1, 0, 0)), (-.43, -.27, 1.50))
class Rig:
    def __init__(s, out):
        s.out = out; j = json.load(open(SKEL)); hb = j["bones"]; s.HU = h.Skel(hb, j["heel"], j["sole"]); s.HU.surf = j.get("surf") or None; s.FR = {}
        for p in PARTS:
            f = f"{out}/p_{p}.npz"; d = np.load(f)
            for n, m in zip(d["FRn"], d["FRm"]): n and s.FR.__setitem__(str(n), m)
        F = s.FR; s.rams = [q for p in PARTS for q in json.loads(str(np.load(f"{out}/p_{p}.npz")["rams"]))]; hd = {n: A(b["h"], float) for n, b in hb.items()}; tl = {n: A(b["t"], float) for n, b in hb.items()}; B = {}; s.bind = {}
        def add(n, p, a, b): B[n] = dict(p=p, h=list(map(float, a)), t=list(map(float, b)))
        tz = dict(Hips=1.235, Spine=1.338, Chest=1.451, UpperChest=1.585, Neck=1.820, Head=1.925); add("Root", None, (0, 0, 0), (.15, 0, 0)); k = list(tz)
        for a, b in zip(k, k[1:] + [None]): x = lambda n: -.02 if n in ("Neck", "Head") else 0; add(a, {"Hips": "Root"}.get(a) or k[k.index(a) - 1], (x(a), 0, tz[a]), (x(b), 0, tz[b]) if b else (-.02, 0, 2.20))
        ln = lambda a, b: np.mean([np.linalg.norm(F[a + d][:3, 3] - F[b + d][:3, 3]) for d in ("_L", "_R")])
        for d, sg in (("_L", 1), ("_R", -1)):
            M = np.eye(3) if sg > 0 else FM; m3 = lambda v: M @ A(v, float); dr = lambda a, b: unit(hd[b + "_L"] - hd[a + "_L"])
            sh = F["UpperArm" + d][:3, 3]; add("Shoulder" + d, "UpperChest", m3((-.01, .10, 1.755)), sh); du = dr("UpperArm", "LowerArm"); dl = dr("LowerArm", "Hand"); el = sh + m3(du) * ln("UpperArm", "LowerArm"); wr = el + m3(dl) * ln("LowerArm", "Hand")
            add("UpperArm" + d, "Shoulder" + d, sh, el); add("LowerArm" + d, "UpperArm" + d, el, wr); add("Hand" + d, "LowerArm" + d, wr, wr + m3(dl) * .11)
            s.set("UpperArm" + d, sh, M @ limb(du, (0, 1, 1))); s.set("LowerArm" + d, el, M @ limb(dl, (0, 1, 1))); HR = M @ limb(dl, (0, 1, 1)); s.set("Hand" + d, wr, HR); Hi = np.linalg.inv(F["Hand" + d])
            for f, a in dict(Index=4, Middle=1, Ring=-2, Little=-6, Thumb=None).items():
                q = (Hi @ F[f"{f}_1{d}"])[:3, 3]; r = np.radians(a or 0); v = unit(A((.60, -.34, -.72))) if a is None else A((np.sin(r), 0, -np.cos(r))); R = limb(v, (.85, .45, .2) if a is None else (0, 1, 0)); p = wr + HR @ q; pa = "Hand" + d
                for i in range(3):
                    n = f"{f}_{i + 1}{d}"; L = np.linalg.norm(F[f"{f}_{i + 2}{d}"][:3, 3] - F[n][:3, 3]) if i < 2 else np.linalg.norm(F[n][:3, 3] - F[f"{f}_2{d}"][:3, 3]) * .82; e = p + HR @ v * L; add(n, pa, p, e); s.set(n, p, HR @ R); p, pa = e, n
            hp = F["UpperLeg" + d][:3, 3]; du, dl = dr("UpperLeg", "LowerLeg"), dr("LowerLeg", "Foot"); kn = hp + m3(du) * ln("UpperLeg", "LowerLeg"); an = kn + m3(dl) * ln("LowerLeg", "Foot"); add("UpperLeg" + d, "Hips", hp, kn); add("LowerLeg" + d, "UpperLeg" + d, kn, an)
            s.set("UpperLeg" + d, hp, M @ limb(du, Y)); s.set("LowerLeg" + d, kn, M @ limb(dl, Y)); s.set("Knee" + d, kn, M @ limb(du + dl, Y)); s.set("Foot" + d, an, M); to = np.linalg.inv(F["Foot" + d]) @ F["Toe" + d]; tp = an + M @ to[:3, 3]; add("Foot" + d, "LowerLeg" + d, an, tp); add("Toe" + d, "Foot" + d, tp, tp + (.15, 0, 0)); s.set("Toe" + d, tp, M)
        s.base = min(B["Foot_L"]["h"][2], 9) - float(F["Foot_L"][2, 3]); s.B = B; s.SU = h.Skel(B, -.162, s.base); s.k = sum(s.SU.leg["L"]) / sum(s.HU.leg["L"]); s.add = {"Pauldron_L": "Shoulder_L", "Pauldron_R": "Shoulder_R", "Knee_L": "UpperLeg_L", "Knee_R": "UpperLeg_R", "HipPlate_L": "Hips", "HipPlate_R": "Hips", "AnkleGuard_L": "LowerLeg_L", "AnkleGuard_R": "LowerLeg_R", "Visor": "Head", "Antenna": "UpperChest"}
        s.head = {n: s.SU.h(n) for n in B}; s.head.update({n: (s.bind[n][:3, 3] if n in s.bind else F[n][:3, 3]) for n in s.add}); s.arm0 = {d: unit(F["LowerArm" + d][:3, 3] - F["UpperArm" + d][:3, 3]) for d in ("_L", "_R")}; s.grips()
    def grips(s):
        """큰 장갑으로 총을 쥐는 손가락 각(손 좌표, 1 = 10cm). human_motion의 닫는 셈을 장갑 치수로 다시 돌린다."""
        T0 = s.SU.tri["R"]; w = s.SU.h("Hand_R"); L = {}
        for f, r_ in (("Index", .150), ("Middle", .150), ("Ring", .150), ("Little", .145)):
            b = [s.SU.h(f"{f}_{i}_R") for i in (1, 2, 3)] + [s.SU.T[s.SU.i[f"{f}_3_R"]]]; p = T0.T @ (b[0] - w) * 10; d = T0.T @ unit(b[3] - b[0]); L[f] = (*p, d[1] / d[0], tuple(np.linalg.norm(b[i + 1] - b[i]) * 10 for i in range(3)), r_)
        old = h.H_, h.GC, h.SUC; h.H_ = L; h.GC = s.GC = A([L["Index"][0] + .03, .46, -.43]); h.SUC = s.SUC = A([L["Index"][0] * .76, .06, -.62]); g = {f: h._close(f, h._grip, (80, 100, 65)) for f in L}; q = {f: h._close(f, h._sup, (75, 80, 50)) for f in L}; h.H_, h.GC, h.SUC = old
        h.FP["Relax"] = dict(REST); h.FP["SuitR"] = {**g, **SUITR}; h.FP["SuitL"] = dict(SUITL); h.FP["SuitG"] = {**g, "Thumb": h.FP["RifleR"]["Thumb"]}
    def set(s, n, p, R): m = np.eye(4); m[:3, :3] = R; m[:3, 3] = p; s.bind[n] = m
    def X(s, n):
        n = {"Shield": "LowerArm_L", "Drill": "LowerArm_R"}.get(n, n)
        return s.bind[n] @ np.linalg.inv(s.FR[n]) if n in s.bind else np.eye(4)      # 세운 모습 → 쉬는 모습
    # ----- 동작 옮기기 -----
    def clip(s, name, ind=False):
        if name in ("Walk", "Run"):                                                               # 걷기와 달리기는 강화복 전용 걸음
            import worksuit_gait; q = worksuit_gait.gait(s, name.lower(), ind=ind); ind and s.indoor(q, 1., 1.); return q
        s.now = name; h.use(s.HU); m = hc.make(name); PH = m.fk(); h.use(s.SU); q = h.M(m.T); q.info = {k: v for k, v in m.info.items() if k in ("loop", "speed", "steps", "dir")}; k = s.k; HU, SU = s.HU, s.SU
        for n in SU.n: q.G[:, SU.i[n]] = m.G[:, HU.i[n]]
        q.hip = SU.h("Hips") * [1, 1, 0] + (m.hip - HU.h("Hips") * [1, 1, 0]) * k + [0, 0, SU.h("Hips")[2] - s.base - HU.h("Hips")[2] * k + s.base]
        if not name.startswith("Sit"): dz = SU.h("Hips")[2] - q.hip[:, 2]; q.hip[:, 2] += np.clip(dz - .10, 0, None) * .22        # 정강이와 허벅지 판이 닿기 전에 멈춘다
        else: z = np.clip((SU.h("Hips")[2] - q.hip[:, 2]) / .30, 0, 1); q.hip[:, 2] -= .060 * h.sm(.2, .9, z)
        if m.foot:
            for d in "LR": f = m.foot[d].copy(); f[:, :3] *= k; f[:, 1] += SG[d] * STANCE; f[:, 3] += SG[d] * 5; f[:, 4] *= .78; q.foot[d] = f
            q.pole = dict(m.pole); h.legs(q); lp = q.info.get("loop", False)
            for _ in range(4):                                                                    # 발목이 뒤꿈치 실린더가 견디는 각(위 19, 아래 17도)을 넘으면 뒤꿈치를 들거나 내린다
                for d in "LR":
                    lo = mv(tr(q.g("LowerLeg_" + d)), q.g("Foot_" + d)[:, :, 0]); a = np.degrees(np.arctan2(lo[:, 2], lo[:, 0])); ex = a - np.clip(a, -17, 19); q.foot[d][:, 4] += h.smooth(ex, 1., lp)
                h.legs(q)
        if m.gun: s.rifle(q, m, PH)
        else:
            s.tame(q)
            if name.startswith("Sit"):                                                            # 앉으면 두꺼운 허벅지 위로 아래팔을 얹는다
                w = h.sm(.3, .9, z)
                for d in "LR":
                    for a, b, t in (("UpperArm_", "LowerArm_", (.60, .20 * SG[d], -.78)), ("LowerArm_", "Hand_", (.97, -.16 * SG[d], -.02))): u = mv(q.g(a + d), unit(SU.h(b + d) - SU.h(a + d))); q.turn(a + d, h.rpow(swing(u, mv(q.g("UpperChest"), np.broadcast_to(unit(A(t)), (q.T, 3)))), w))
                    q.turn("Hand_" + d, h.rpow(swing(mv(q.g("Hand_" + d), unit(SU.T[SU.i["Hand_" + d]] - SU.h("Hand_" + d))), mv(q.g("LowerArm_" + d), unit(SU.h("Hand_" + d) - SU.h("LowerArm_" + d)))), w))
            s.indoor(q) if ind else s.clear(q)
            if name == "Idle": q.turn("Hand_L", aa(mv(q.g("LowerArm_L"), unit(SU.h("Hand_L") - SU.h("LowerArm_L"))), np.full(q.T, np.radians(-16))))      # 왼손 엄지가 허벅지 앞판에 닿지 않게
        return q
    def indoor(s, q, sway=.15, yaw=.45):
        """실내: 몸통의 좌우 흔들림과 비틀림을 줄이고 두 팔을 배 앞으로 모은다(전체 폭 1.06m 아래)."""
        SU = s.SU; q.hip[:, 1] *= sway; ch = q.g("UpperChest"); y = np.arctan2(ch[:, 1, 0], ch[:, 0, 0]); y0 = np.arctan2(np.sin(y).mean(), np.cos(y).mean()); q.turn("Spine", aa(np.broadcast_to(Z, (q.T, 3)), -(y - y0) * (1 - yaw) - y0)); ch = q.g("UpperChest")
        sway < 1 and q.foot and h.legs(q); ch = q.g("UpperChest")
        for d in "LR":
            sw = mv(tr(ch), mv(q.g("UpperArm_" + d), unit(SU.h("LowerArm_" + d) - SU.h("UpperArm_" + d))))[:, 0]; sw = np.clip(sw - sw.mean(), -.5, .5)
            for a, b, t in (("UpperArm_", "LowerArm_", np.stack([.34 + .22 * sw, 0 * sw + .015 * SG[d], 0 * sw - .94], 1)), ("LowerArm_", "Hand_", np.stack([.86 + .10 * sw, 0 * sw - .40 * SG[d], .02 + .22 * sw], 1))):
                u = mv(q.g(a + d), unit(SU.h(b + d) - SU.h(a + d))); q.turn(a + d, swing(u, mv(ch, unit(t))))
            q.turn("Hand_" + d, swing(mv(q.g("Hand_" + d), unit(SU.T[SU.i["Hand_" + d]] - SU.h("Hand_" + d))), mv(q.g("LowerArm_" + d), unit(SU.h("Hand_" + d) - SU.h("LowerArm_" + d)))))
    def rifle(s, q, m, PH):
        """총을 가슴 앞으로 밀어 두꺼운 가슴에 맞추고, 큰 장갑의 손바닥이 같은 자리를 쥐게 팔을 다시 푼다."""
        at, R = m.gun; HU, SU = s.HU, s.SU; ch0, ch1 = m.g("UpperChest"), q.g("UpperChest"); lo = mv(tr(ch0), at - PH[:, HU.i["UpperChest"]]); P = q.fk(); a2 = P[:, SU.i["UpperChest"]] + mv(ch1, lo * GUNK + GUNO); dirs = mv(tr(ch0), R[:, :, 0]); a2 = a2 + mv(R, np.broadcast_to(A(AIMO if s.now in ("RifleAim", "RifleFire") else (0, 0, 0)), (m.T, 3)))
        if s.now in ("RifleIdle", "RifleWalk", "RifleReload"): a2 = a2 + mv(ch1, np.broadcast_to(A((.004, .042, .046) if s.now == "RifleWalk" else LOWO), (m.T, 3)))      # 왼손이 총열 덮개에 닿게
        Q = np.broadcast_to(np.eye(3), (m.T, 3, 3))
        if s.now == "RifleReload":                                                                # 짧고 굵은 팔이 탄창에 닿게, 가는 동안 총을 가슴 쪽 위로 당긴다
            t = np.arange(m.T) / 30.; t = h.sm(.05, .45, t) * (1 - h.sm(2.25, 2.65, t)); a2 = a2 + mv(ch1, t[:, None] * A(RPULL[0])); Q = aa(ch1[:, :, 2], np.radians(RPULL[1]) * t); R = Q @ R
        q.gun = (a2, R)
        for d, off, big in (("R", h.GC * .1, s.GC * .1), ("L", h.SUC * .1, s.SUC * .1)):
            Gh = m.g("Hand_" + d) @ HU.tri[d]; w = PH[:, HU.i["Hand_" + d]]; c = w + mv(Gh, off) - at; c, Gh = mv(Q, c), Q @ Gh; yw, sh_ = GRIP[d]; at_ = mv(tr(R), c); on = 1 - h.sm(.02, .09, np.linalg.norm(at_ - at_[0], axis=1)) if d == "L" else np.ones(m.T); c = c + mv(R, on[:, None] * A(sh_));
            for p0, p1 in RELOAD if s.now == "RifleReload" and d == "L" else (): c = c + mv(R, (1 - h.sm(.035, .13, np.linalg.norm(at_ - A(p0), axis=1)))[:, None] * (A(p1) - A(p0)))      # 사람용 총의 탄창·노리쇠 자리 → 새 소총의 자리
            Gh = aa(R[:, :, 2], np.radians(yw) * on) @ Gh; h.arm(q, d, a2 + c - mv(Gh, big), Gh, mv(ch1, np.broadcast_to(A((-.3, -.8 * -SG[d], -.75)), (m.T, 3)))); h.fingers(q, d, [(on, "Suit" + d)] + ([((1 - on) * .6, "Relax"), ((1 - on) * .4, "Fist")] if on.min() < 1 else []))      # 재장전처럼 왼손이 총을 떠나면 쥔 손을 푼다
    def tame(s, m, most=94.):
        """팔꿈치를 판이 닿지 않는 데까지만 굽히고, 아래팔을 몸 안쪽 앞으로 돌려 폭을 줄인다."""
        K = s.SU; ch = m.g("UpperChest")
        for d in "LR":
            u = mv(m.g("UpperArm_" + d), unit(K.h("LowerArm_" + d) - K.h("UpperArm_" + d))); f = mv(m.g("LowerArm_" + d), unit(K.h("Hand_" + d) - K.h("LowerArm_" + d))); a = np.degrees(np.arccos(np.clip((u * f).sum(1), -1, 1))); ov = np.clip(a - most * .8, 0, None); a2 = np.where(a > most * .8, most * .8 + most * .2 * np.tanh(ov / (most * .2)), a); ax = np.cross(f, u); m.turn("LowerArm_" + d, aa(ax, np.radians(a - a2)))
            f = mv(m.g("LowerArm_" + d), unit(K.h("Hand_" + d) - K.h("LowerArm_" + d))); p = f - u * (f * u).sum(1)[:, None]; w = h.sm(.08, .30, np.linalg.norm(p, axis=1)); e1 = ch[:, :, 0] - u * (ch[:, :, 0] * u).sum(1)[:, None]; e1 = unit(e1); e2 = np.cross(u, e1); e2 = e2 * np.sign((e2 * ch[:, :, 1]).sum(1) * SG[d])[:, None]; t = np.degrees(np.arctan2((p * e2).sum(1), (p * e1).sum(1))); t2 = np.clip(t, -40, -12); m.turn("LowerArm_" + d, aa(np.cross(e1, e2), np.radians((t2 - t) * w)))
    def clear(s, m, lim=30):
        """두꺼운 팔이 몸통과 허벅지를 파고들지 않게 위팔을 벌린다."""
        K = s.SU; lp = m.info.get("loop", False)
        def deep(P, d):
            i = K.i; a, b, c = (P[:, i[n + d]] for n in ("UpperArm_", "LowerArm_", "Hand_")); e = P[:, i["Middle_1_" + d]]; o = np.full(m.T, -1.)
            for p, r in [(b + (c - b) * t, .112) for t in (-.05, .2, .45, .7)] + [(c, .07), (e, .07), (P[:, i["Thumb_3_" + d]], .080)]:
                for bn, z0, z1, w, x0, x1 in (("UpperChest", 1.50, 1.74, .272, -.23, .31), ("Chest", 1.36, 1.50, .235, -.20, .22), ("Hips", 1.12, 1.30, .235, -.19, .19)):
                    q = mv(tr(m.g(bn)), p - P[:, i[bn]]) + K.h(bn); zc = np.clip(q[:, 2], z0, z1); xc = np.clip(q[:, 0], x0 + .06, x1 - .06); yc = np.clip(q[:, 1], -w + .06, w - .06); o = np.maximum(o, r + .06 - np.sqrt((q[:, 0] - xc) ** 2 + (q[:, 1] - yc) ** 2 + (q[:, 2] - zc) ** 2))
                for u, v, rr in (("UpperLeg_", "LowerLeg_", .150),): A0, B0 = P[:, i[u + d]], P[:, i[v + d]]; t = np.clip(((p - A0) * (B0 - A0)).sum(1) / ((B0 - A0) ** 2).sum(1), .15, 1)[:, None]; o = np.maximum(o, r + rr - np.linalg.norm(p - A0 - (B0 - A0) * t, axis=1))
            return o
        def seek(d, turn, lo, hi, st):
            ang = np.full(m.T, float(lo)); base = m.G.copy(); left = np.ones(m.T, bool); best = np.full(m.T, 9.)
            for a in np.arange(lo, hi + 1, st):
                m.G = base.copy(); turn(np.full(m.T, float(a))); dp = deep(m.fk(), d); z = left & (dp < best - .002); ang[z] = a; best = np.minimum(best, dp); left &= dp > .004
                if not left.any(): break
            ang = h.smooth(h.spread(ang, 2, lp), 2., lp); m.G = base; turn(ang); return ang, best
        for d in "LR":
            ax = m.g("UpperChest")[:, :, 0].copy(); a1, b1 = seek(d, lambda a: m.turn("UpperArm_" + d, aa(ax, np.radians(a) * SG[d])), -8, 16, 2.); n = "%.0f~%.0f" % (a1.min(), a1.max())
            def elbow(a):
                u = mv(m.g("UpperArm_" + d), unit(K.h("LowerArm_" + d) - K.h("UpperArm_" + d))); e = m.g("UpperChest")[:, :, 0]; e = unit(e - u * (e * u).sum(1)[:, None]); m.turn("LowerArm_" + d, aa(np.cross(u, e), np.radians(a)))
            yy = m.g("UpperChest")[:, :, 1].copy(); fore_ = lambda a: m.turn("UpperArm_" + d, aa(-yy, np.radians(a)))
            for nm, fn, hi, st in (("팔꿈치", elbow, 64, 4.), ("앞으로", fore_, 40, 4.), ("팔꿈치", elbow, 48, 4.), ("앞으로", fore_, 24, 4.)):    # 옆으로 더 벌리는 대신 팔꿈치를 굽히고 팔을 들어 손을 뺀다
                if b1.max() > .006: a2, b1 = seek(d, fn, 0, hi, st); n += f" {nm} {a2.max():.0f}"
            m.info["out_" + d] = n; m.info["in_" + d] = round(float(b1.max()), 3)
    # ----- 한 순간의 뼈 행렬(쉬는 모습 → 자세) -----
    def pose(s, m, k, visor=0., ant=0., stow=False):
        K = s.SU; P = m.fk()[k]; O = {}; late = m.info.get("late"); ant = ant + (late["ant"][k] if late else 0)
        def put(n, G, p): t = np.eye(4); t[:3, :3] = G; t[:3, 3] = p - G @ s.head[n]; O[n] = t
        for n in K.n: put(n, m.G[k, K.i[n]], P[K.i[n]])
        G = lambda n: m.G[k, K.i[n]]; at = lambda n, p: O[n][:3, :3] @ p + O[n][:3, 3]
        for d in ("_L", "_R"):
            put("Knee" + d, rlerp(G("UpperLeg" + d)[None], G("LowerLeg" + d)[None], A([KNEE]))[0], P[K.i["LowerLeg" + d]]); fl = np.degrees(np.arccos(np.clip(unit(P[K.i["LowerLeg" + d]] - P[K.i["UpperLeg" + d]]) @ unit(P[K.i["Foot" + d]] - P[K.i["LowerLeg" + d]]), -1, 1))); O["Knee" + d][:3, 3] += (O["Knee" + d] @ s.X("Knee" + d))[:3, :3] @ A(KIN) * h.sm(15, 80, np.array(fl));      # 굽히면 무릎판이 받침 팔을 따라 안으로 당겨진다
            Gp = s.paul(G("UpperChest"), G("Shoulder" + d), G("UpperArm" + d), d, m.info.get("paul") or PAUL)
            if late:                                                                            # 걷기·달리기: 어깨판이 팔과 몸을 조금 늦게 따라온다
                j = k - late["frames"]; j0 = int(np.floor(j)); q = [m.G[x % m.T] for x in (j0, j0 + 1)]; g_ = [x[K.i["UpperChest"]].T @ s.paul(x[K.i["UpperChest"]], x[K.i["Shoulder" + d]], x[K.i["UpperArm" + d]], d, m.info.get("paul") or PAUL) for x in q]; Gp = G("UpperChest") @ aa(X[None], A([np.radians(late["lift"][k]) * SG[d[1]]]))[0] @ rlerp(g_[0][None], g_[1][None], A([j - j0]))[0]
            put("Pauldron" + d, Gp, P[K.i["UpperArm" + d]])
            up = np.degrees(np.arccos(np.clip((G("UpperChest").T @ G("UpperArm" + d) @ unit(K.h("LowerArm" + d) - K.h("UpperArm" + d)))[2] * -1, -1, 1))); O["Pauldron" + d][:3, 3] += G("UpperChest") @ (A((0, -.012 * SG[d[1]], .055)) * h.sm(35, 110, np.array(up)) + A((0, SLIDE * SG[d[1]], .016)) * h.sm(14, 58, np.degrees(np.arcsin(np.clip(np.array((G("UpperChest").T @ G("UpperArm" + d) @ unit(K.h("LowerArm" + d) - K.h("UpperArm" + d)))[1] * SG[d[1]]), 0, 1)))))      # 팔을 들면 어깨판이 레일을 타고 밀려 올라간다
            for n, a, b, k_ in (("HipPlate", "Hips", "UpperLeg" + d, .42), ("AnkleGuard", "LowerLeg" + d, "Foot" + d, .5)):      # 두 뼈 사이에서 미끄러지는 판(세운 모습 기준으로 섞는다)
                MA, MB = O[a] @ s.X(a), O[b] @ s.X(b); p0 = s.FR[n + d][:3, 3]; Rm = rlerp(MA[None, :3, :3], MB[None, :3, :3], A([k_]))[0]; t = np.eye(4); t[:3, :3] = Rm; t[:3, 3] = MA[:3, :3] @ p0 + MA[:3, 3] - Rm @ p0; O[n + d] = t
        for d in ("_L", "_R"):                                                                  # 아래팔 비틀림은 손목 링이 받는다: 팔꿈치 원판 축을 실제 굽힘 축에 맞춘다
            a, b, c = (P[K.i[n + d]] for n in ("UpperArm", "LowerArm", "Hand")); U, F = unit(b - a), unit(c - b); bd = np.degrees(np.arccos(np.clip(U @ F, -1, 1))); a0, b0, c0 = (s.FR[n + d][:3, 3] for n in ("UpperArm", "LowerArm", "Hand")); sg = np.sign(np.cross(b0 - a0, c0 - b0) @ s.FR["LowerArm" + d][:3, 1]); x_ = np.cross(U, F) * sg
            for n, v in (("UpperArm", U), ("LowerArm", F)):
                y = (O[n + d] @ s.X(n + d))[:3, :3] @ s.FR[n + d][:3, 1]; y = y - v * (y @ v); t = np.arctan2(np.cross(y, x_) @ v, y @ x_) * h.sm(12, 30, np.array(bd)); p = O[n + d][:3, :3] @ s.head[n + d] + O[n + d][:3, 3]; put(n + d, aa(v[None], A([t]))[0] @ O[n + d][:3, :3], p)
        put("Visor", G("Head") @ aa(Y[None], A([-np.radians(visor)]))[0], at("Head", s.head["Visor"])); put("Antenna", G("UpperChest") @ aa(Y[None], A([-np.radians(ant)]))[0], at("UpperChest", s.head["Antenna"]))
        la = lambda d: O["LowerArm" + d]
        for n, d, M in (("Shield", "_L", SHIELD), ("Drill", "_R", DRILL)):
            O[n] = la(d) if not stow else O["UpperChest"] @ M @ np.linalg.inv(s.X("LowerArm" + d))
        s.gap = {}
        for q in s.rams:                                                                         # 실린더: 통은 a 핀, 봉은 b 핀에 서고 서로 바라본다
            MA, MB = (O[q[c]] @ s.X(q[c]) for c in "AB"); a0, b0 = A(q["a"]), A(q["b"]); a, b = MA[:3, :3] @ a0 + MA[:3, 3], MB[:3, :3] @ b0 + MB[:3, 3]; R = swing((MA[:3, :3] @ unit(b0 - a0))[None], unit(b - a)[None])[0] @ MA[:3, :3]
            for e, p, p0 in (("_a", a, a0), ("_b", b, b0)): t = np.eye(4); t[:3, :3] = R; t[:3, 3] = p - R @ p0; O[q["n"] + e] = t
            if q.get("mid"): t = O[q["n"] + "_a"].copy(); t[:3, 3] += unit(b - a) * (np.linalg.norm(b - a) - np.linalg.norm(b0 - a0)) / 2; O[q["n"] + "_m"] = t      # 2단 실린더의 가운데 통
            s.gap[q["n"]] = (np.linalg.norm(b - a), q["rod"], q["bar"], np.linalg.norm(b0 - a0))
        return O
    def fp(s, W=(.47, -.155, -.215), turn=(0, 0, 0), sup=(.235, 0, .012), fdR=(.86, .17, .44), fdL=(.70, -.52, .46), gl="SuitL"):
        """1인칭: 원점 = 눈. 총 원점 W에 두 손을 붙인 팔 행렬. 어깨 덩어리는 화면 밖이라 뺀다."""
        SU = s.SU; h.use(SU); RG = h.euler(A(turn, float)[None])[0]; O = {}; z = unit(A([0, -.35, -.94])); F = np.stack([X, np.cross(z, X), z], 1) @ np.stack([h.SUD, np.cross(Z, h.SUD), Z], 1).T; fl = np.diag([1, -1, 1.])
        for d, tri, wr, fd in (("R", RG @ h.W2H.T, None, fdR), ("L", RG @ fl @ F, 1, fdL)):
            if gl is None and d == "L": continue
            at = A(W) - tri @ (s.GC * .1) if d == "R" else A(W) + RG @ (A(sup) + fl @ (-F @ (s.SUC * .1))); fd = RG @ unit(A(fd)); el = at - fd * SU.arm[d][1]; ud = RG @ unit(A((.42, .10 * -SG[d], -.90))); sh = el - ud * SU.arm[d][0]; m = h.M(1); m.hip = m.hip + sh - SU.h("UpperArm_" + d); a0 = m.fk()[:, SU.i["UpperArm_" + d]]; pole = el - (sh + at) / 2
            for _ in range(4): h.arm(m, d, at[None], tri[None], pole[None]); e = m.fk()[:, SU.i["LowerArm_" + d]][0] - el; m.hip = m.hip - e * .8
            h.fingers(m, d, [(np.ones(1), "SuitR" if d == "R" else gl)]); q = s.pose(m, 0); O.update({n: v for n, v in q.items() if n.endswith("_" + d)}); print("1인칭", d, "비틀림", round(float(m.info["twist_" + d])), "손목 오차(mm)", np.round(np.linalg.norm(m.fk()[0, SU.i["Hand_" + d]] - at) * 1000, 1))
        return O, A(W), RG
    def paul(s, Gc, Gs, Gu, d, amt=.62):
        u = Gc.T @ Gu @ unit(s.SU.h("LowerArm" + d) - s.SU.h("UpperArm" + d)); R = swing(s.arm0[d][None], u[None])[0]; q = h.quat(R[None])[0]; an = 2 * np.arccos(np.clip(abs(q[0]), 0, 1)); ax = unit(q[1:] * np.sign(q[0] or 1)); return Gc @ aa(ax[None], A([an * amt]))[0]
    def apply(s, O, part, src=None):
        d = np.load(f"{src or s.out}/p_{part}.npz"); bn = [str(x) for x in d["bones"]]; V, N, B, W = d["V"].astype(np.float32), d["N"], d["B"], d["W"]; v2 = np.zeros_like(V); n2 = np.zeros_like(N)
        M = np.stack([O[b] @ s.X(b) for b in bn]).astype(np.float32)
        for c, w in ((0, 1 - W), (1, W)):
            for i in range(len(bn)):
                q = (B[:, c] == i) & (w > 0)
                if q.any(): v2[q] += (V[q] @ M[i, :3, :3].T + M[i, :3, 3]) * w[q, None]; n2[q] += (N[q] @ M[i, :3, :3].T) * w[q, None]
        r = {k: d[k] for k in d.files}; r["V"] = v2; r["N"] = n2; return r
LOWO = (-.012, .030, .042); RPULL = ((.017, .030, .048), 25.)      # 재장전 때 총을 당기는 몫(가슴 틀, m)과 총구를 왼쪽으로 돌리는 각
RELOAD = (((.068, .010, -.116), (.160, .044, -.112)), ((.015, .035, .056), (.070, .098, .098)))      # 재장전 때 왼손바닥이 가는 곳(총 좌표): 탄창 왼면, 노리쇠 손잡이
REST = dict(Index=(28, 40, 22, -3), Middle=(34, 46, 25, -1), Ring=(39, 50, 27, 1.5), Little=(42, 52, 28, 4), Thumb=[((.46, -.24, -.85), (-.2, .85, .45)), ((.24, -.16, -.96), (-.2, .85, .45)), ((.04, -.02, -1.), (-.2, .85, .45))])      # 내린 손: 네 손가락을 반쯤 말아 힘을 뺀다(뿌리, 가운데, 끝, 벌림)
SUITL = {'Index': (21.0588, 41.9532, 30.2474, 0.0), 'Middle': (36.194, 37.0479, 30.0104, 0.0), 'Ring': (41.3529, 29.6695, 29.6062, 0.0), 'Little': (40.9856, 32.5379, 24.7909, 0.0), 'Thumb': [((-0.1263, 0.5218, -0.8304), (-0.8, 0.6, 0.0)), ((0.1567, 0.3468, -0.7771), (-0.7, 0.5, -0.4)), ((0.771, 0.4514, -0.5503), (-0.3, 0.3, -0.9))]}
SUITR = {'Index': (-7.1679, 7.4555, 2.7693, 2.0), 'Middle': (34.2076, 57.9667, 20.8014, 0.0), 'Ring': (35.7256, 54.3089, 18.7227, 0.0), 'Little': (38.1735, 46.5259, 12.5088, 0.0), 'Thumb': [((0.1844, -0.1644, -0.4577), (-0.3, 0.9, 0.0)), ((0.3266, 0.0513, -0.5288), (0.0, 0.85, -0.35)), ((1.0556, -0.0928, -0.0808), (0.0, 0.8, -0.6))]}      # 새 소총에 맞춰 푼 오른손(파고듦 5mm 안)
AIMO = (-.052, -.100, -.090); GRIP = dict(R=(-8.13, (0.0254, -0.0731, -0.0557)), L=(-13.73, (0.0349, 0.0459, -0.0136))); SLIDE = .070; KNEE = .80; KIN = (-.040, 0, 0); STANCE = .070; PAUL = .62; GUNK = A((1.05, 1., 1.08)); GUNO = A((.20, -.04, .06))
if __name__ == "__main__":
    out = sys.argv[1]; R = Rig(out); pr = sys.argv[3].split(",") if len(sys.argv) > 3 else PARTS; print("다리 비", round(R.k, 3), "팔", R.SU.arm["L"], "바닥", round(R.base, 4)); C = {}
    if sys.argv[2].startswith("fp"):
        D = f"{out}/pose_{sys.argv[2]}"; os.makedirs(D, exist_ok=True); kw = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}; O, W, G = R.fp(**kw); json.dump(dict(at=W.tolist(), R=G.tolist()), open(D + "/gun.json", "w")); json.dump({b: v.tolist() for b, v in O.items()}, open(D + "/bones.json", "w"))
        for p in ("armL", "armR"):
            if "UpperArm_" + p[-1] not in O: continue
            d = R.apply({**{b: np.eye(4) for b in ("Pauldron_L", "Pauldron_R")}, **O}, p); i = [str(x) for x in d["bones"]].index("Pauldron_" + p[-1]); iu = [str(x) for x in d["bones"]].index("UpperArm_" + p[-1]); k = ~np.isin(d["B"][d["F"][:, 0], 0], (i, iu)); d["F"] = d["F"][k]; d["M"] = d["M"][k]; np.savez(f"{D}/p_{p}.npz", **d)
        sys.exit()
    for q in sys.argv[2].split(","):
        b_, *ex = q.split("+"); ex = {e[0]: float(e[1:] or 1) for e in ex}; n, _, t = b_.partition("@"); ind = "i" in ex; m = C.get((n, ind)) or C.setdefault((n, ind), R.clip(n, ind)); k = int(round(float(t or 0) * (m.T - 1))); O = R.pose(m, k, visor=ex.get("v", 0.), ant=ex.get("a", 0.), stow="s" in ex); D = f"{out}/pose_{q.replace('@', '_')}"; os.makedirs(D, exist_ok=True); lo = 9; hy = [9, -9]
        for p in pr: r = R.apply(O, p); np.savez(f"{D}/p_{p}.npz", **r); lo = min(lo, r["V"][:, 2].min()); hy = [min(hy[0], r["V"][:, 1].min()), max(hy[1], r["V"][:, 1].max())]
        if m.gun: json.dump(dict(at=m.gun[0][k].tolist(), R=m.gun[1][k].tolist()), open(D + "/gun.json", "w"))
        json.dump({b: v.tolist() for b, v in O.items()}, open(D + "/bones.json", "w"))
        print(q, "가장 낮은 z", round(float(lo), 3), "폭", np.round(hy, 3), {k: v for k, v in m.info.items() if k[:3] in ("out", "in_", "dro", "mis")} if 0 else {k: (np.round(v, 3).max() if hasattr(v, "max") else v) for k, v in m.info.items() if k[:3] in ("out", "in_", "dro", "mis")})
