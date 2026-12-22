"""사람(우주인) 동작을 푸는 도구. numpy만 쓴다(Blender 없이도 시험할 수 있다). 동작 자료는 human_clips.py, 굽고 내보내기는 human_anim.py.
좌표: 앞 +X, 왼쪽 +Y, 위 +Z, m. 동작 M = {G: (T,뼈,3,3) 쉬는 자세에서 세계 기준으로 돌아간 양, hip: (T,3) Hips 뼈 머리 자리, foot: 발 통로}.
- 모캡: 원본 T자를 우리 쉬는 자세에 맞춘 뒤 세계 회전 변화량을 옮긴다. 다리는 발 통로로 다시 푼다.
- 발 통로 (x, y, 들림, 돌림, 까딱, 기울기): 발바닥이 평평할 때 발목 아래 땅의 자리. 뒤꿈치가 들리면 앞꿈치가, 앞이 들리면 뒤꿈치가 축이다. 그래서 x, y를 붙들면 구를 때도 미끄러지지 않는다."""
import os, math
import numpy as np
A = np.asarray; NPZ = os.environ.get("CMU_NPZ", "C:/코딩/게임개발/_참고자료/cmu_mocap/npz30fps"); FPS = 30
F5 = ["Thumb", "Index", "Middle", "Ring", "Little"]; SG = dict(L=1., R=-1.); X, Y, Z = np.eye(3)
def unit(v): v = A(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def dot(a, b): return (a * b).sum(-1, keepdims=True)
def mv(R, v): return np.einsum("...ij,...j->...i", R, v)
def tr(R): return np.swapaxes(R, -1, -2)
def sm(a, b, x): t = np.clip((A(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def aa(ax, ang):
    """축과 각(라디안) → 회전."""
    ax = unit(ax); ang = np.broadcast_to(A(ang, float), ax.shape[:-1]); c, s = np.cos(ang), np.sin(ang); x, y, z = ax[..., 0], ax[..., 1], ax[..., 2]; C = 1 - c
    return np.stack([np.stack([c + x * x * C, x * y * C - z * s, x * z * C + y * s], -1), np.stack([y * x * C + z * s, c + y * y * C, y * z * C - x * s], -1), np.stack([z * x * C - y * s, z * y * C + x * s, c + z * z * C], -1)], -2)
def euler(e):
    """(돌림 yaw, 숙임 pitch, 오른쪽 기울기 roll) 도 → 회전."""
    e = np.radians(A(e, float)); o = np.ones(e.shape[:-1] + (1,)); return aa(o * Z, e[..., 0]) @ aa(o * Y, e[..., 1]) @ aa(o * X, e[..., 2])
def swing(a, b):
    """a를 b로 보내는 가장 짧은 회전."""
    a, b = np.broadcast_arrays(unit(a), unit(b)); c = np.cross(a, b); s = np.linalg.norm(c, axis=-1); alt = np.cross(a, np.where(np.abs(a[..., :1]) < .9, X, Y)); return aa(np.where(s[..., None] > 1e-7, c, alt), np.arctan2(s, (a * b).sum(-1)))
def quat(R):
    """회전 → 사원수(w,x,y,z). 큰 성분에서 푼다."""
    m = R.reshape(-1, 3, 3); t = np.trace(m, axis1=1, axis2=2); a, b, c = m[:, 0, 0], m[:, 1, 1], m[:, 2, 2]; k = np.stack([t, a, b, c], 1).argmax(1); p, q, r = m[:, 2, 1], m[:, 0, 2], m[:, 1, 0]; p_, q_, r_ = m[:, 1, 2], m[:, 2, 0], m[:, 0, 1]
    Q = np.stack([np.stack(v, 1) for v in ((1 + t, p - p_, q - q_, r - r_), (p - p_, 1 + 2 * a - t, r_ + r, q + q_), (q - q_, r_ + r, 1 + 2 * b - t, p_ + p), (r - r_, q + q_, p_ + p, 1 + 2 * c - t))], 1); return unit(Q[np.arange(len(m)), k]).reshape(R.shape[:-2] + (4,))
def mat(q):
    q = unit(q); w, x, y, z = (q[..., i] for i in range(4)); return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1), np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1), np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)
def cont(q):
    """시간축(0)으로 부호를 잇는다."""
    q = q.copy()
    for i in range(1, len(q)): q[i] *= np.where((q[i] * q[i - 1]).sum(-1, keepdims=True) < 0, -1, 1)
    return q
def rlerp(P, Q, w):
    """회전 P→Q를 w만큼(짧은 쪽)."""
    p, q = np.broadcast_arrays(quat(P), quat(Q)); q = np.where(dot(p, q) < 0, -q, q); w = A(w, float); w = w.reshape(w.shape + (1,) * (p.ndim - w.ndim)); return mat(p * (1 - w) + q * w)
def rpow(R, w): return rlerp(np.broadcast_to(np.eye(3), R.shape), R, w)
def pchip(T, V, t, loop=False):
    T, V = A(T, float), A(V, float)
    if len(T) == 1: return np.repeat(V, len(t), 0)
    if loop: L = T[-1] - T[0]; T = np.concatenate([[T[-2] - L], T, [T[1] + L]]); V = np.concatenate([[V[-2]], V, [V[1]]])
    h = np.diff(T)[:, None]; s = np.diff(V, axis=0) / h; d = np.zeros_like(V); a, b = s[:-1], s[1:]; d[1:-1] = np.where(a * b > 0, 2 * a * b / np.where(a + b == 0, 1, a + b), 0)
    i = np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2); u = ((np.clip(t, T[0], T[-1]) - T[i])[:, None]) / h[i]
    return (1 + 2 * u) * (1 - u) ** 2 * V[i] + u * (1 - u) ** 2 * h[i] * d[i] + u * u * (3 - 2 * u) * V[i + 1] + u * u * (u - 1) * h[i] * d[i + 1]
def near(T, k, loop): i = np.arange(T) + k; return i % (T - 1) if loop else np.clip(i, 0, T - 1)
def smooth(v, r, loop=False):
    """시간축 가우스 고르기(r 프레임)."""
    n = int(r * 3) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); k /= k.sum(); return sum(k[j + n] * v[near(len(v), j, loop)] for j in range(-n, n + 1))
def spread(v, n, loop=False): return np.max([v[near(len(v), k, loop)] for k in range(-n, n + 1)], 0)

# ---------- 뼈대 ----------
class Skel:
    """bones: 이름 → dict(p=부모, h=머리, t=꼬리). heel: 발목에서 본 뒤꿈치 끝 x, sole: 바닥 높이."""
    def __init__(s, bones, heel=-.075, sole=0.):
        s.n = []; todo = list(bones)
        while todo:
            for b in list(todo):
                if bones[b]["p"] not in todo: s.n.append(b); todo.remove(b)
        s.i = {b: k for k, b in enumerate(s.n)}; s.par = [s.i.get(bones[b]["p"], -1) for b in s.n]; s.H = A([bones[b]["h"] for b in s.n], float); s.T = A([bones[b]["t"] for b in s.n], float); s.J = len(s.n)
        s.desc = {b: [j for j in range(s.J) if s._under(j, s.i[b])] for b in s.n}; h = s.h = lambda b: s.H[s.i[b]]; s.mid = (h("UpperLeg_L") + h("UpperLeg_R")) / 2; ln = lambda *b: [float(np.linalg.norm(h(q) - h(p))) for p, q in zip(b, b[1:])]
        s.surf = None; s.arm = {d: ln("UpperArm_" + d, "LowerArm_" + d, "Hand_" + d) for d in "LR"}; s.leg = {d: ln("UpperLeg_" + d, "LowerLeg_" + d, "Foot_" + d) for d in "LR"}; s.tri = {}
        for d in "LR":                                                                     # 손 틀(손가락, 엄지 쪽 = 쉬는 자세의 앞, 손등). human_kit의 손 좌표와 같다. 왼손은 거울상이라 왼손잡이 틀이다
            f = unit(s.T[s.i["Hand_" + d]] - h("Hand_" + d)); y = X; y = unit(y - f * dot(y, f)); s.tri[d] = np.stack([f, y, np.cross(f, y) * -SG[d]], 1)
        s.ank = h("Foot_L")[2] - sole; b = h("Toe_L") - h("Foot_L"); s.piv = A([[heel, 0, -s.ank], [b[0], 0, b[2]]])      # 도는 점: 뒤꿈치 끝(땅), 발가락 관절(발가락은 땅에 붙어 있다)
    def _under(s, j, a):
        while j >= 0:
            if j == a: return True
            j = s.par[j]
        return False
def standin():
    """human_kit이 없을 때 시험용 뼈대(wear_build의 human() 치수)."""
    B = {}; add = lambda n, p, h, t: B.__setitem__(n, dict(p=p, h=list(h), t=list(t))); add("Root", None, (0, 0, 0), (.2, 0, 0)); add("Hips", "Root", (0, 0, .96), (0, 0, 1.06)); add("Spine", "Hips", (0, 0, 1.06), (0, 0, 1.18)); add("Chest", "Spine", (0, 0, 1.18), (0, 0, 1.32)); add("UpperChest", "Chest", (0, 0, 1.32), (0, 0, 1.54)); add("Neck", "UpperChest", (0, 0, 1.54), (.01, 0, 1.63)); add("Head", "Neck", (.01, 0, 1.63), (.01, 0, 1.85))
    for d, s in SG.items():
        a = math.radians(50); dv = A([0, s * math.cos(a), -math.sin(a)]); n = np.cross(dv, X) * -s; sh = A([0, s * .22, 1.485]); el = sh + dv * .30; wr = el + dv * .28
        add("Shoulder_" + d, "UpperChest", (0, s * .04, 1.47), sh); add("UpperArm_" + d, "Shoulder_" + d, sh, el); add("LowerArm_" + d, "UpperArm_" + d, el, wr); add("Hand_" + d, "LowerArm_" + d, wr, wr + dv * .095)
        for f, p, L in (("Thumb", (.018, .024, -.010), (.05, .038, .031)), ("Index", (.098, .039, 0), (.047, .029, .025)), ("Middle", (.103, .0125, .003), (.05, .032, .025)), ("Ring", (.098, -.014, .001), (.046, .03, .025)), ("Little", (.088, -.0385, -.004), (.037, .023, .023))):
            q = wr + dv * p[0] + X * p[1] + n * p[2]; e = unit(dv * .72 + X * .6 - n * .34) if f == "Thumb" else dv; pa = "Hand_" + d
            for k in range(3): add(f"{f}_{k + 1}_{d}", pa, q, q + e * L[k]); q = q + e * L[k]; pa = f"{f}_{k + 1}_{d}"
        add("UpperLeg_" + d, "Hips", (0, s * .095, .93), (0, s * .10, .50)); add("LowerLeg_" + d, "UpperLeg_" + d, (0, s * .10, .50), (0, s * .10, .095)); add("Foot_" + d, "LowerLeg_" + d, (0, s * .10, .095), (.15, s * .10, .03)); add("Toe_" + d, "Foot_" + d, (.15, s * .10, .03), (.22, s * .10, .03))
    return Skel(B)
K = None
def use(sk): global K; K = sk

# ---------- 풀기 ----------
class M:
    def __init__(s, T): s.T = T; s.G = np.tile(np.eye(3), (T, K.J, 1, 1)); s.hip = np.tile(K.h("Hips"), (T, 1)); s.foot = {}; s.pole = {}; s.gun = None; s.C = None; s.info = {}
    def g(s, b): return s.G[:, K.i[b]]
    def turn(s, b, D): s.G[:, K.desc[b]] = np.broadcast_to(D, (s.T, 3, 3))[:, None] @ s.G[:, K.desc[b]]
    def fk(s):
        P = np.empty((s.T, K.J, 3))
        for j in range(K.J): p = K.par[j]; P[:, j] = s.hip if K.n[j] == "Hips" else K.H[j] if p < 0 else P[:, p] + mv(s.G[:, p], K.H[j] - K.H[p])
        return P
    def copy(s): m = M(s.T); m.G = s.G.copy(); m.hip = s.hip.copy(); m.foot = {k: v.copy() for k, v in s.foot.items()}; m.pole = dict(s.pole); m.gun = s.gun; m.C = s.C; m.info = dict(s.info); return m
def bend(root, target, pole, l1, l2, lim=.9985):
    """두 마디: (가운데 관절, 끝, 굽힘 축 옆 방향)."""
    v = target - root; d = np.linalg.norm(v, axis=-1, keepdims=True); ax = v / np.maximum(d, 1e-6); d = np.clip(d, abs(l1 - l2) + .01, (l1 + l2) * lim); p = unit(pole - ax * dot(pole, ax)); c = np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1); return root + ax * l1 * c + p * l1 * np.sqrt(1 - c * c), root + ax * d, p
def frame2(d, s): d = unit(d); s = unit(s - d * dot(s, d)); return np.stack(np.broadcast_arrays(d, s, np.cross(d, s)), -1)
def ankle(F):
    """발 통로 → 발목 자리와 발 회전."""
    R = euler(F[:, 3:6]); Rz = euler(F[:, 3:6] * [1, 0, 0]); w = sm(-1., 1., F[:, 4])[:, None]; rp = K.piv[0] * (1 - w) + K.piv[1] * w; return F[:, :3] + mv(Rz, rp * [1, 1, 0]) + (rp[:, 2:] + K.ank) * [0, 0, 1] - mv(R, rp), R
def legs(m, keep=False, reach=.992):
    """발 통로대로 다리를 푼다. 닿지 않으면 엉덩이를 부드럽게 낮춘다. keep: 무릎 방향을 지금 자세에서 가져온다."""
    P = m.fk(); at = {d: ankle(m.foot[d]) for d in "LR"}; need = np.zeros(m.T); lp = m.info.get("loop", False)
    for d in "LR":
        h = P[:, K.i["UpperLeg_" + d]]; a = at[d][0]; L = sum(K.leg[d]) * reach; need = np.maximum(need, h[:, 2] - (a[:, 2] + np.sqrt(np.maximum(L * L - ((h - a)[:, :2] ** 2).sum(1), 1e-4))))
    if need.max() > 1e-4: q = smooth(spread(need, 2, lp), 1.6, lp); m.hip[:, 2] -= q; m.info["drop"] = float(q.max()); P = m.fk()
    for d in "LR":
        u, l, f, t = (b + d for b in ("UpperLeg_", "LowerLeg_", "Foot_", "Toe_")); h, k0 = P[:, K.i[u]], P[:, K.i[l]]; a, R = at[d]; yaw = np.radians(m.foot[d][:, 3])
        if keep: ax = unit(P[:, K.i[f]] - h); po = k0 - h; po = po - ax * dot(po, ax) + .03 * m.g("Hips")[:, :, 0]
        else: po = m.pole.get(d); po = np.stack([np.cos(yaw), np.sin(yaw) + SG[d] * .10, 0 * yaw], 1) if po is None else po
        kn, e, p = bend(h, a, po, *K.leg[d]); m.G[:, K.i[u]] = frame2(kn - h, p) @ frame2(K.h(l) - K.h(u), X).T; m.G[:, K.i[l]] = frame2(e - kn, p) @ frame2(K.h(f) - K.h(l), X).T; m.G[:, K.i[f]] = R
        pt = np.clip(m.foot[d][:, 4], 0, 78) * (1 - sm(.0, .06, m.foot[d][:, 2])); m.G[:, K.i[t]] = R @ euler(np.stack([0 * pt, -pt, 0 * pt], 1))
    return m
def chestpt(m, p):
    """쉬는 자세 좌표로 적은 가슴 앞의 점 → 지금 자리."""
    return m.fk()[:, K.i["UpperChest"]] + mv(m.g("UpperChest"), p - K.h("UpperChest"))
def arm(m, d, wrist, tri, el, w=None):
    """손목 자리와 손 틀(세계)로 팔을 푼다. el = 팔꿈치가 향할 쪽(세계). w = 섞는 세기(지금 자세 위에)."""
    old = m.G.copy(); sh, u, l, h = ("Shoulder_" + d, "UpperArm_" + d, "LowerArm_" + d, "Hand_" + d); P = m.fk(); a = P[:, K.i[u]]; L = sum(K.arm[d]); v = wrist - a; n = np.linalg.norm(v, axis=1, keepdims=True)
    pull = unit(v) * np.clip(n - L * .95, 0, .06) + np.clip((dot(v, m.g("UpperChest")[:, :, 2]) / L + .25) * .055, 0, .05) * m.g("UpperChest")[:, :, 2]; r = a - P[:, K.i[sh]]; m.turn(sh, swing(r, r + pull)); a = m.fk()[:, K.i[u]]      # 멀거나 높으면 어깨가 함께 나간다
    k, e, p = bend(a, wrist, el, *K.arm[d], lim=.995); m.info["miss_" + d] = np.linalg.norm(e - wrist, axis=1) * (1 if w is None else w)
    y0 = K.tri[d][:, 1]; Gu = frame2(k - a, -p) @ frame2(K.h(l) - K.h(u), y0).T; Gl = frame2(e - k, -p) @ frame2(K.h(h) - K.h(l), y0).T; Gh = tri @ K.tri[d].T; fd = unit(e - k); ud = unit(k - a)
    y = tri[:, :, 1]; y = unit(y - fd * dot(y, fd)); y1 = mv(Gl, y0); y1 = unit(y1 - fd * dot(y1, fd)); tw = np.unwrap(np.arctan2((np.cross(y1, y) * fd).sum(1), (y1 * y).sum(1))); tw = (tw + .35 + np.pi) % (2 * np.pi) - np.pi - .35; m.info["twist_" + d] = np.degrees(np.abs(tw).max()); m.info["tw_" + d] = np.degrees(tw)
    m.G[:, K.i[u]] = aa(ud, tw * .25) @ Gu; m.G[:, K.i[l]] = aa(fd, tw * .8) @ Gl; D = Gh @ tr(m.G[:, K.i[h]]); m.G[:, K.desc[h]] = D[:, None] @ m.G[:, K.desc[h]]
    if w is not None:
        for j in K.desc[sh]: m.G[:, j] = rlerp(old[:, j], m.G[:, j], w)
    return m

# ---------- 손가락 (hands_build.py의 자세와 같은 값) ----------
FP = dict(Open=dict(Index=(8, 14, 8, 3), Middle=(10, 16, 10, 0), Ring=(13, 18, 10, -2), Little=(15, 20, 12, -5)), Relax=dict(Index=(22, 28, 14, 2), Middle=(27, 32, 16, 0), Ring=(31, 35, 18, -1), Little=(34, 38, 20, -3)),
          Fist=dict(Index=(80, 98, 55, 3), Middle=(82, 98, 55, 1), Ring=(84, 98, 55, -2), Little=(84, 98, 55, -5), Thumb=[((.55, .28, -.79), (0, .8, -.3)), ((.75, -.15, -.55), (.2, .5, -.8)), ((.55, -.8, -.05), (.1, 0, -1))]),
          Point=dict(Index=(3, 5, 4, 0), Middle=(76, 94, 50, 0), Ring=(80, 96, 52, -2), Little=(82, 96, 52, -4), Thumb=[((.60, .30, -.70), (0, .8, -.3)), ((.75, -.10, -.60), (.2, .5, -.8)), ((.60, -.7, -.2), (.1, 0, -1))]))
H_ = dict(Index=(.98, .39, 0., .07, (.47, .29, .25), .130), Middle=(1.03, .125, .03, .015, (.50, .32, .25), .134), Ring=(.98, -.14, .01, -.04, (.46, .30, .25), .129), Little=(.88, -.385, -.04, -.10, (.37, .23, .23), .118))
def _close(f, sdf, mx):
    x, y, z, dy, L, r = H_[f]; p0 = A([x, y, z]); d = unit(A([1, dy, 0])); r = r * .93 + .012; c = [0, 0, 0]
    for k in range(3):
        while c[k] < mx[k]:
            p, a = p0, 0
            for j in range(k + 1): a += math.radians(c[j]); q = p; p = p + aa(np.cross(Z, d), a) @ d * L[j]
            if min(sdf(q + (p - q) * t) for t in (.35, .55, .75, .9)) - r < -.012: break
            c[k] += 1.5
    return (*c[:2], max(c[2], 16), 0)
GC = A([.99, .42, -.345]); _t = math.atan(.27); WX = A([math.cos(_t), math.sin(_t), 0]); WZ = A([-math.sin(_t), math.cos(_t), 0]); W2H = np.stack([WX, np.cross(WZ, WX), WZ], 1); SUC = A([.74, .06, -.50]); SUD = unit(A([.45, .89, 0]))
def _grip(p): q = aa(Y, -_t) @ (W2H.T @ (p - GC)); q = np.abs(q - [0, 0, -.55]) - [.20, .105, .54]; return np.linalg.norm(np.maximum(q, 0)) + min(0, q.max()) - .06
def _sup(p): a = SUC - SUD * 1.5; b = SUD * 3; t = np.clip((p - a) @ b / (b @ b), 0, 1); return np.linalg.norm(p - a - b * t) - .30
_th = [((.66, .22, -.72), (-.3, .9, 0)), ((.80, -.02, -.58), (0, .85, -.35)), ((.99, -.08, .08), (0, .8, -.6))]; _g = {f: _close(f, _grip, (80, 100, 65)) for f in H_}; _s = {f: _close(f, _sup, (75, 80, 50)) for f in H_}
FP.update(RifleR={**_g, "Index": (12, 30, 18, 3), "Thumb": _th}, Grip={**_g, "Thumb": _th}, RifleL={**_s, "Thumb": [((.25, .50, -.83), (-.8, .6, 0)), ((.50, .2, -.84), (-.7, .5, -.4)), ((.92, .1, -.3), (-.3, .3, -.9))]})
def _tri2(d, n): d = unit(d); n = A(n, float); n = unit(n - d * (n @ d)); return np.stack([d, np.cross(n, d), n], 1)
def fingers(m, d, mix):
    """mix: [(시간별 세기, 자세 이름)]. 세기의 합으로 나눈다."""
    s = SG[d]; W = sum(w for w, _ in mix); Gh = m.g("Hand_" + d); T0 = K.tri[d]; B = lambda v: np.broadcast_to(v, (m.T, 3))
    for f in F5[1:]:
        c = sum(w[:, None] * A(FP[n][f], float) for w, n in mix) / W[:, None]; dr = unit(K.T[K.i[f"{f}_3_{d}"]] - K.h(f"{f}_1_{d}")); n0 = T0[:, 2]; n0 = unit(n0 - dr * (n0 @ dr)); G = aa(B(n0), np.radians(c[:, 3]) * -s); a = 0
        for k in range(3): a = a + np.radians(c[:, k]); m.G[:, K.i[f"{f}_{k + 1}_{d}"]] = Gh @ G @ aa(B(np.cross(n0, dr)), a)
    for k in range(3):                                                                     # 엄지: 마디 방향을 손 틀로 준다. 자세에 없으면 쉬는 방향
        b = f"Thumb_{k + 1}_{d}"; D0 = _tri2(T0.T @ unit(K.T[K.i[b]] - K.h(b)), [-.2, .85, .45]); Q = 0
        for w, n in mix: v = FP[n].get("Thumb"); q = quat((_tri2(*v[k]) @ D0.T)[None])[0] if v else A([1., 0, 0, 0]); Q = Q + w[:, None] * q * (1 if q[0] >= 0 else -1)
        m.G[:, K.i[b]] = Gh @ T0 @ mat(Q) @ T0.T
    return m

# ---------- 모캡 ----------
SRC = {"Hips": "root", "Spine": "lowerback", "Chest": "upperback", "UpperChest": "thorax", "Neck": "lowerneck", "Head": "head"}
for _d in "LR": SRC.update({f"{b}_{_d}": _d.lower() + s for b, s in dict(Shoulder="clavicle", UpperArm="humerus", LowerArm="radius", Hand="hand", UpperLeg="femur", LowerLeg="tibia", Foot="foot", Toe="toes").items()})
TIP = dict(UpperArm=("humerus", "radius", "LowerArm"), LowerArm=("radius", "wrist", "Hand"), Hand=("hand", "fingers_end", "Middle_1"), UpperLeg=("femur", "tibia", "LowerLeg"), LowerLeg=("tibia", "foot", "Foot")); _C = {}; YAW = A([[0., -1, 0], [1, 0, 0], [0, 0, 1]])
def load(name):
    if name not in _C:
        f = next(x for x in os.listdir(NPZ) if x.startswith(name + "-")); d = np.load(f"{NPZ}/{f}", allow_pickle=False); _C[name] = dict(P=d["P"] @ YAW.T, R=YAW @ d["R"], rP=d["restP"] @ YAW.T, rR=YAW @ d["restR"], i={str(n): k for k, n in enumerate(d["names"])})
        D = _C[name]; [mend(D, c + b, c + e) for c in "lr" for b, e in (("femur", "tibia"), ("tibia", "foot"), ("foot", "toes"))]
    return _C[name]
def mend(D, b, e):
    """원본의 다리 회전이 뼈 축으로 반 바퀴 뒤집힌 프레임을 되돌리고, 그사이 튄 프레임은 앞뒤로 잇는다(뼈 자리는 멀쩡하다)."""
    i, j = D["i"][b], D["i"][e]; R = D["R"][:, i]; ax = D["P"][:, j] - D["P"][:, i]; F = aa(unit(ax), np.full(len(R), np.pi)) @ R; an = lambda p, q: math.degrees(math.acos(np.clip((np.trace(p.T @ q) - 1) / 2, -1, 1))); g = 0
    for k in range(1, len(R)):
        lim = 25 + 9 * min(k - g, 8); c = min((R[k], F[k]), key=lambda q: an(R[g], q))
        if an(R[g], c) > lim and k - g < 12: continue
        R[k] = c
        if k - g > 1: w = np.arange(1, k - g) / (k - g); R[g + 1:k] = rlerp(np.repeat(R[g][None], len(w), 0), np.repeat(R[k][None], len(w), 0), w)
        g = k
def cycle(name, lo, hi, a, b):
    """가장 매끈하게 되풀이되는 구간 (어긋남, 시작, 끝). 길이는 a~b 프레임."""
    D = load(name); P = D["P"]; u = [D["i"][x] for x in "lfoot rfoot ltibia rtibia lwrist rwrist head lradius rradius ltoes rtoes".split()]; Q = (P[:, u] - P[:, :1]).reshape(len(P), -1); W = np.gradient(Q, axis=0); hi = min(hi, len(P) - 1); return min((float(np.linalg.norm(Q[i] - Q[j]) + 3 * np.linalg.norm(W[i] - W[j])), i, j) for i in range(lo, hi - a) for j in range(i + a, min(hi, i + b) + 1))
def mocap(name, times, loop=False, travel=False, lock=.9, low=.035, floor=None, yawfix=0., look=0., wrist=.6, back=False):
    """원본 프레임 자리 times(소수 가능) → 동작. travel: 앞으로 가는 동작을 제자리로 바꾸고 속도를 info에 적는다. floor: 바닥 높이를 직접 준다(눕기처럼 발이 기준이 아닐 때)."""
    D = load(name); I = D["i"]; x = np.clip(A(times, float), 0, len(D["P"]) - 1); i = np.floor(x).astype(int); j = np.minimum(i + 1, len(D["P"]) - 1); f = x - i; P = D["P"][i] * (1 - f)[:, None, None] + D["P"][j] * f[:, None, None]; R = rlerp(D["R"][i], D["R"][j], f); T = len(P); m = M(T); r = P[:, I["root"]]; m.info.update(loop=loop, src=name)
    yawfix += 180 * back; side = P[:, I["lfemur"]] - P[:, I["rfemur"]]; side[:, 2] = 0; f = r[-1] - r[0] if travel else np.cross(unit(side), Z)[:min(6, T)].mean(0); Q = aa(Z, -(math.atan2(f[1], f[0]) - math.radians(yawfix))); P = (P - r[0] * [1, 1, 0]) @ Q.T; R = Q @ R
    ln = lambda p, q: np.linalg.norm(D["rP"][I[p]] - D["rP"][I[q]]); k = sum(K.leg["L"]) / (ln("lfemur", "ltibia") + ln("ltibia", "lfoot"))
    for b in K.n:                                                                          # 뼈별 세계 회전 변화량
        base = b[:-2] if b[-2:] in ("_L", "_R") else b; j = K.i[b]
        if b not in SRC: m.G[:, j] = m.G[:, K.par[j]] if K.par[j] >= 0 and b != "Hips" else np.eye(3); continue
        s = I[SRC[b]]; q = np.eye(3)
        if base in TIP: a, y, t = TIP[base]; c = b[-1].lower(); q = swing(D["rP"][I[c + y]] - D["rP"][I[c + a]], K.h(t + b[-2:]) - K.h(b))
        m.G[:, j] = R[:, s] @ D["rR"][s].T @ q.T
        if base == "Hand": m.G[:, j] = rlerp(m.g("LowerArm" + b[-2:]), m.g(b), np.full(T, wrist))              # 원본 손목은 떨림이 크다
    toe = np.minimum(P[:, I["ltoes"], 2], P[:, I["rtoes"], 2]); fl = float(np.percentile(toe, 8)) if floor is None else floor; tm = np.arange(T) / FPS; v = k * float(np.linalg.norm((P[-1, 0] - P[0, 0])[:2])) / tm[-1] * (-1 if back else 1) if travel else 0.
    mid = (P[:, I["lfemur"]] + P[:, I["rfemur"]]) / 2 * k
    for d in "LR":
        c = d.lower(); x, y = m.g("Foot_" + d)[:, :, 0], m.g("Foot_" + d)[:, :, 1]; yr = np.unwrap(np.arctan2(-y[:, 0], y[:, 1])); yaw = np.degrees(yr); pit = np.degrees(np.unwrap(np.arctan2(-x[:, 2], x[:, 0] * np.cos(yr) + x[:, 1] * np.sin(yr)))); an = P[:, I[c + "foot"]] * k; an[:, 2] -= k * fl; still = P[:, I[c + "toes"], 2] - fl < .03
        if floor is None:
            if still.any(): h = np.median(pit[still]); pit = pit - np.median(pit[still & (np.abs(pit - h) < 12)])
            an[:, 2] += K.ank - np.percentile(an[:, 2], 6)
        n0 = np.stack([yaw, pit, 0 * yaw], 1); w = sm(-1, 1, pit)[:, None]; rp = K.piv[0] * (1 - w) + K.piv[1] * w; q = an + mv(euler(n0), rp); q[:, :2] -= mv(euler(n0 * [1, 0, 0]), rp * [1, 1, 0])[:, :2]; q[:, 2] = np.maximum(q[:, 2] - rp[:, 2] - K.ank, 0); q[:, 0] -= v * tm; m.foot[d] = np.concatenate([q, n0], 1)
    m.hip = mid.copy(); m.hip[:, 2] = mid[:, 2] - k * floor if floor is not None else K.mid[2] - .012 + mid[:, 2] - np.percentile(mid[:, 2], 90 if travel else 50); m.hip[:, 0] -= v * tm; c = m.hip[:, :2].mean(0) if loop else m.hip[0, :2].copy(); m.hip[:, :2] -= c
    for d in "LR": m.foot[d][:, :2] -= c
    m.hip += mv(m.g("Hips"), K.h("Hips") - K.mid)
    if loop: close(m)
    if floor is None: plant(m, v, lock, low)
    if travel: m.info["speed"] = v
    if look:                                                                               # 고개가 한쪽으로 치우친 만큼 되돌린다
        for b in ("Neck", "Head"): m.turn(b, rpow(tr(mat(cont(quat(m.g(b))).mean(0)))[None], A([look])))
    return m
def local(m): return np.stack([m.G[:, j] if K.par[j] < 0 else tr(m.G[:, K.par[j]]) @ m.G[:, j] for j in range(K.J)], 1)
def glob(L):
    G = np.empty_like(L)
    for j in range(K.J): G[:, j] = L[:, j] if K.par[j] < 0 else G[:, K.par[j]] @ L[:, j]
    return G
def close(m):
    """끝과 처음의 차이를 전체에 고르게 나눈다."""
    w = np.linspace(0, 1, m.T); L = local(m); D = L[0] @ tr(L[-1])
    for j in range(K.J): L[:, j] = rpow(np.broadcast_to(D[j], (m.T, 3, 3)), w) @ L[:, j]
    m.G = glob(L); m.hip += np.outer(w, m.hip[0] - m.hip[-1])
    for d in m.foot: m.foot[d] = m.foot[d] + np.outer(w, m.foot[d][0] - m.foot[d][-1])
def plant(m, v, lock, low, slack=.045):
    """닿은 발을 (지면 속도로 흐르는) 한 점에 붙든다."""
    lp = m.info["loop"]; n = m.T - 1 if lp else m.T; m.info["steps"] = {}
    for d in "LR":
        F = m.foot[d][:n].copy(); D = (np.roll(F[:, :2], -1, 0) - np.roll(F[:, :2], 1, 0)) * FPS / 2 if lp else np.gradient(F[:, :2], axis=0) * FPS; c = (F[:, 2] < low) & (np.linalg.norm(D + [v, 0], axis=1) < lock)
        for k in range(n):                                                                 # 한 프레임짜리 끊김을 메운다
            if not c[k] and (lp or 0 < k < n - 1) and c[k - 1] and c[(k + 1) % n]: c[k] = True
        if c.all(): F = np.tile(np.median(F, 0) * [1, 1, 0, 1, 0, 0], (n, 1)); runs = [(0, n)]
        else:
            runs = []; done = []; G = F.copy(); ws = np.zeros(n)
            for a in range(n):
                if not c[a] or ((lp or a) and c[a - 1]): continue
                b = a
                while c[(b + 1) % n] and (lp or b + 1 < n): b += 1
                if b - a >= 2: runs.append((a, b))
            for a, b in runs:
                q = np.arange(a, b + 1); W = F[q % n, :2] + np.outer((q - a) / FPS, [v, 0]); a0 = a; p = np.median(W, 0)
                while b - a > 3 and max(e0 := np.linalg.norm(W[a - a0] - p), e1 := np.linalg.norm(W[b - a0] - p)) > slack:        # 끝에서 멀리 끌린 프레임은 뗀 것으로 본다
                    if e0 > e1: a += 1
                    else: b -= 1
                    p = np.median(W[a - a0:b - a0 + 1], 0)
                p = p - A([v, 0]) * (a - a0) / FPS; done.append((a, b)); q = np.arange(a, b + 1); y = np.median(F[q % n, 3])
                for k in range(a - 5, b + 6):
                    w = 1. if a <= k <= b else float(1 - sm(0, 6, a - k if k < a else k - b)); j = k % n
                    if (not lp and not 0 <= k < n) or w <= ws[j]: continue
                    e = min(max(k, a), b); ws[j] = w; t = A([*(p - A([v, 0]) * (e - a) / FPS), 0, y]); G[j, :4] = F[j, :4] + (t - F[e % n, :4]) * w      # 붙은 동안은 못 박고, 떼면 어긋난 만큼을 서서히 푼다
                    if a <= k <= b and abs(F[j, 4]) < 8: G[j, 4] = np.sign(F[j, 4]) * max(0, abs(F[j, 4]) - 4) * 2
            j = ws < 1; G[j, 2] = np.maximum(G[j, 2], .022 * (1 - ws[j]) + .008); F = G; runs = done                       # 흔드는 발은 땅에 스치지 않는다
        m.foot[d] = np.concatenate([F, F[:1]]) if lp else F; m.info["steps"][d] = runs
    return m

# ---------- 손으로 적는 자세 ----------
DEF = dict(hip=(0, 0, -.018), hips=(0, 0, 0), chest=(0, 2, 0), head=(0, 3, 0), ht=(0, 0, 0))
for _d, _s0 in SG.items(): DEF.update({"foot" + _d: (0, _s0 * .125, 0, _s0 * 9, 0, 0), "hand" + _d: (.045, _s0 * .295, .925), "hf" + _d: (.22, _s0 * -.02, -1), "hb" + _d: (.25, _s0, .05), "el" + _d: (-.75, _s0 * .55, -.35), "sp" + _d: (0,), "g" + _d: (0.,)})
def track(keys, T, loop):
    """[(초, {통로: 값})] → {통로: (T, n)}. 통로마다 적힌 열쇠만 잇는다. 첫 열쇠에 없으면 기본값에서 시작한다."""
    t = np.arange(T) / FPS; end = t[-1]; C = {}
    for c in {c for _, k in keys for c in k}:
        L = [(a, np.atleast_1d(A(k[c], float))) for a, k in keys if c in k]
        if L[0][0] > 0: L = [(0., L[0][1] if loop or c not in DEF else np.atleast_1d(A(DEF[c], float)))] + L
        if loop: L = [q for q in L if q[0] < end - 1e-6] + [(end, L[0][1])]
        C[c] = pchip([a for a, _ in L], np.stack([v for _, v in L]), t, loop and len(L) > 2)
    for c, v in DEF.items():
        if c not in C: C[c] = np.tile(np.atleast_1d(A(v, float)), (T, 1))
    return C
def alive(C, T, amp=1., seed=0, breath=None):
    """숨과 잔흔들림. 처음과 끝이 이어지는 주기만 쓴다."""
    t = np.linspace(0, 1, T); r = np.random.default_rng(seed); L = (T - 1) / FPS; b = np.sin(2 * np.pi * (breath or max(1, round(L * .27))) * t)
    def nz(a): return a * amp * sum(np.sin(2 * np.pi * (k * t + r.random())) / k ** .6 for k in range(1, max(2, int(L * .8)) + 1)) / 1.8
    for c, i, a, h in (("chest", 1, .35, -1.1), ("chest", 0, .5, 0), ("chest", 2, .35, 0), ("head", 0, 1.1, 0), ("head", 1, .8, .4), ("head", 2, .5, 0), ("hip", 0, .0035, 0), ("hip", 1, .005, 0), ("hips", 0, .4, 0), ("hips", 2, .35, 0)): C[c][:, i] += nz(a) + h * amp * b
    for d in "LR": C["hand" + d] += np.stack([nz(.003), nz(.002), nz(.002) + .004 * amp * b], 1) * (1 - C["sp" + d])
def torso(m, hips, chest, head, ht=None):
    """골반·가슴·머리의 세계 방향(도)을 주면 사이 척추를 잇는다. ht: 고개를 목 축으로 더 돌리는 각(누웠을 때)."""
    H, Ch, He = euler(hips), euler(chest), euler(head); He = He if ht is None else He @ euler(ht * [1, 0, 0]); f = lambda w: np.full(m.T, float(w))
    for b, w in (("Hips", 0), ("Spine", .30), ("Chest", .66), ("UpperChest", 1)): m.G[:, K.i[b]] = rlerp(H, Ch, f(w))
    m.G[:, K.i["Neck"]] = rlerp(Ch, He, f(.5)); m.G[:, K.i["Head"]] = He
    for d in "LR": m.G[:, K.desc["Shoulder_" + d]] = Ch[:, None]
def handat(m, C, d):
    """손 통로 → 손목 자리와 손 틀(세계). sp = 0이면 가슴 앞(쉬는 자세 좌표), 1이면 세계."""
    ch = m.g("UpperChest"); sp = np.clip(C["sp" + d], 0, 1); p = C["hand" + d]; at = chestpt(m, p) * (1 - sp) + p * sp; f, b = C["hf" + d], C["hb" + d]; f = unit(unit(mv(ch, f)) * (1 - sp) + unit(f) * sp); b = unit(mv(ch, b)) * (1 - sp) + unit(b) * sp; b = unit(b - f * dot(b, f)); return at, np.stack([f, np.cross(b, f) * -SG[d], b], -1)
def hands(m, C, which="LR", w=None, grip={}):
    """손 통로로 팔을 얹는다. g: -1 편 손, 0 힘 뺀 손, 1 주먹. grip: 손 → 잡는 자세(세기는 통로 gwL, gwR)."""
    for d in which:
        at, t = handat(m, C, d); arm(m, d, at, t, mv(m.g("UpperChest"), C["el" + d]), None if w is None else np.broadcast_to(w, (m.T,))); g = np.clip(C["g" + d][:, 0], -1, 1); mix = [(np.maximum(0, g), "Fist"), (1 - np.abs(g), "Relax"), (np.maximum(0, -g), "Open")]
        if d in grip: k = np.clip(C["gw" + d][:, 0], 0, 1) if "gw" + d in C else np.ones(m.T); mix = [(a * (1 - k), n) for a, n in mix] + [(k, grip[d])]
        fingers(m, d, [(a, n) for a, n in mix if a.max() > 0])
    return m
def author(L, keys, loop=False, amp=1., seed=0, grip={}, breath=None, hook=None, arms="LR", feet=None):
    """손으로 적은 동작 하나. L = 길이(초). feet: 발 통로를 따로 줄 때(걸음)."""
    T = int(round(L * FPS)) + 1; C = track(keys, T, loop)
    if amp: alive(C, T, amp, seed, breath)
    if hook: hook(C, np.linspace(0, 1, T))
    m = M(T); m.C = C; m.info["loop"] = loop; m.hip = K.h("Hips") + C["hip"]; torso(m, C["hips"], C["chest"], C["head"], C["ht"]); m.foot = feet or {d: C["foot" + d] for d in "LR"}; m.pole = {d: C.get("kn" + d) for d in "LR"}; legs(m); return hands(m, C, arms, grip=grip)
SUPX = A([.235, 0, .012])
def gunhold(m, gun, sp=0., left=None, C=None, grip="RifleR", gripL="RifleL", w=None, sup=None, elR=(-.35, -.75, -.75), elL=(-.1, .55, -.9), hands_="RL"):
    """총 자리(손잡이 윗면 x,y,z, yaw, pitch(위 -), roll)에 두 손을 붙인다. sp: 0 = 가슴 좌표, 1 = 세계. left: 왼손이 붙어 있는 세기(떼면 C의 왼손 통로로)."""
    T = m.T; ch = m.g("UpperChest"); gun = np.broadcast_to(A(gun, float), (T, 6)); sp = np.broadcast_to(A(sp, float).reshape(-1, 1), (T, 1)); at = chestpt(m, gun[:, :3]) * (1 - sp) + gun[:, :3] * sp; R0 = euler(gun[:, 3:6]); R = rlerp(ch @ R0, R0, sp[:, 0]); m.gun = (at, R); E = lambda e: mv(ch, np.broadcast_to(A(e, float), (T, 3)))
    FR = R @ W2H.T; arm(m, "R", at - mv(FR, GC * .1), FR, E(elR), w); fingers(m, "R", [(np.ones(T), grip)])
    if "L" not in hands_: return m
    z = unit(A([0, -.35, -.94])); F = np.stack([X, np.cross(z, X), z], 1) @ np.stack([SUD, np.cross(Z, SUD), Z], 1).T; fl = np.diag([1, -1, 1.]); tri = R @ fl @ F; pw = at + mv(R, fl @ (-F @ (SUC * .1)) + (SUPX if sup is None else sup)); ln = np.ones(T) if left is None else np.clip(left, 0, 1); el = E(elL); mix = [(ln, gripL)]
    if ln.min() < 1: p, t2 = handat(m, C, "L"); e = np.diag([1, 1, -1.]); pw = p * (1 - ln)[:, None] + pw * ln[:, None]; tri = rlerp(t2 @ e, tri @ e, ln) @ e; g = np.clip(C["gL"][:, 0], 0, 1); mix += [((1 - ln) * (1 - g), "Relax"), ((1 - ln) * g, "Fist")]
    arm(m, "L", pw, tri, el, w); return fingers(m, "L", mix)
def add(m, hips=None, chest=None, head=None):
    """지금 자세 위에 더 숙이거나 돌린다(도, 시간별 또는 하나). 다리는 다시 풀어야 한다."""
    f = lambda e, w: rpow(euler(np.broadcast_to(A(e, float), (m.T, 3))), np.full(m.T, w))
    for e, B in ((hips, ("Hips",)), (chest, ("Spine", "Chest", "UpperChest")), (head, ("Neck", "Head"))):
        if e is not None: [m.turn(b, f(e, 1 / len(B))) for b in B]
    return m
def calm(m, bones, w):
    """평균 자세 쪽으로 w만큼 줄인다(1 = 멈춤)."""
    for b in bones: R = m.g(b).copy(); m.turn(b, rlerp(R, np.broadcast_to(mat(cont(quat(R)).mean(0)), R.shape), np.full(m.T, float(w))) @ tr(R))
    return m
def gait(L, v=(0, 0), yaw=0., duty=(.6, .6), phase=(0., .5), lift=.07, w=.115, cx=0., heel=30, toe=16, turn=9, back=False, hold=(0, 0)):
    """발 통로를 식으로 만든다. L = 한 주기(초), v = 나아가는 속도, yaw = 도는 속도(도/초). 붙은 발은 땅과 똑같이 움직인다. (왼, 오른) 순서."""
    T = int(round(L * FPS)) + 1; t = np.arange(T) / FPS; F = {}; steps = {}; vv = A(v, float)
    for n, d in enumerate("LR"):
        s = SG[d]; st = duty[n] * L; p = ((t / L - phase[n]) % 1 + 1e-9) % 1; q = p * L; c = A([cx + hold[n], s * w])
        def ground(q):
            """착지 뒤 q초의 발 자리(뿌리 기준)."""
            q = A(q, float); r = np.radians(-yaw * (q - st / 2)); o = c - vv * (q - st / 2)[..., None]; return np.stack([np.cos(r) * o[..., 0] - np.sin(r) * o[..., 1], np.sin(r) * o[..., 0] + np.cos(r) * o[..., 1]], -1)
        on = q <= st + 1e-6; e = 1e-3; a, b = ground(st), ground(0.); va, vb = (a - ground(st - e)) / e, (ground(e) - b) / e; sw = L - st; u = np.clip((q - st) / sw, 0, 1); U = u[:, None]; g = q / st
        h = (2 * U ** 3 - 3 * U * U + 1) * a + (U ** 3 - 2 * U * U + U) * sw * va * .6 + (3 * U * U - 2 * U ** 3) * b + (U ** 3 - U * U) * sw * vb * .6; xy = np.where(on[:, None], ground(q), h); y = np.where(on, -yaw * (q - st / 2), yaw * st / 2 * (2 * sm(0, 1, u) - 1)); z = np.where(on, 0, lift * np.sin(np.pi * u) * (1.15 - .3 * u))
        pt = np.where(on, toe * (1 - sm(0, .3, g)) - heel * .3 * sm(.75, 1, g), -heel * .3 * (1 - sm(0, .4, u)) + toe * sm(.4, 1, u)) if back else np.where(on, -toe * (1 - sm(0, .22, g)) + heel * sm(.6, 1, g) ** 1.3, heel * (1 - sm(0, .55, u)) - toe * sm(.5, 1, u))
        F[d] = np.concatenate([xy, np.stack([z, y + s * turn, pt, 0 * z], 1)], 1); steps[d] = [(round(phase[n] * L * FPS), round((phase[n] + duty[n]) * L * FPS))]
    return F, steps
def mirror(m):
    q = m.copy(); fl = np.diag([1, -1, 1.]); sw = lambda b: b[:-1] + dict(L="R", R="L")[b[-1]] if b[-2:] in ("_L", "_R") else b; q.G = np.stack([fl @ m.g(sw(b)) @ fl for b in K.n], 1); q.hip = m.hip * [1, -1, 1]; q.foot = {d: m.foot[e] * [1, -1, 1, -1, 1, -1] for d, e in ("LR", "RL")}
    if "steps" in m.info: q.info["steps"] = dict(L=m.info["steps"]["R"], R=m.info["steps"]["L"])
    return q
def mix(a, b, w):
    """두 동작을 시간별 w로 섞는다(같은 길이)."""
    w = np.broadcast_to(A(w, float), (a.T,)); m = a.copy(); La, Lb = local(a), local(b); m.G = glob(np.stack([rlerp(La[:, j], Lb[:, j], w) for j in range(K.J)], 1)); W = w[:, None]; m.hip = a.hip * (1 - W) + b.hip * W; m.foot = {d: a.foot[d] * (1 - W) + b.foot[d] * W for d in "LR"}; return m
def softrot(m, r, only=""):
    """관절 회전의 떨림을 시간축으로 고른다."""
    q = cont(quat(local(m))); z = smooth(q, r, m.info.get("loop", False)); j = [i for i, b in enumerate(K.n) if any(b.startswith(o) for o in only.split())] if only else slice(None); q[:, j] = z[:, j]; m.G = glob(mat(q)); return m
def still(m, k, T):
    """동작 m의 k번째 프레임에 멈춘 동작(T 프레임)."""
    q = M(T); q.G = np.repeat(m.G[[k]], T, 0); q.hip = np.repeat(m.hip[[k]], T, 0); q.foot = {d: np.repeat(f[[k]], T, 0) for d, f in m.foot.items()}; return q

# ---------- 몸 겉면(wear_build BODY)과 검사 ----------
BODY = A([(-4.6, 1.1, -1.2, 1.7, 2.4), (-3.6, 1.2, -1.25, 1.85, 2.5), (-2.7, 1.22, -1.12, 1.72, 2.4), (-1.4, 1.30, -1.20, 1.80, 2.5), (0, 1.48, -1.36, 2.04, 2.5), (.9, 1.52, -1.45, 2.12, 2.5), (1.6, 1.30, -1.40, 2.02, 2.4), (2.15, .95, -1.12, 1.55, 2.2), (2.6, .62, -.76, .85, 2.1)]) * [.1, .1, .1, .1, 1]; CZ = 1.32
def depth(m, P, p, r):
    """세계 점 p(T,3)가 몸통 속으로 들어간 깊이(m, 0 이하면 밖). 위는 가슴, 아래는 골반을 따른다."""
    o = np.full(m.T, -1.)
    for b, lo, hi in (("UpperChest", 1.22, 1.60), ("Hips", .84, 1.12), ("Chest", 1.05, 1.32)):
        q = mv(tr(m.g(b)), p - P[:, K.i[b]]) + K.h(b); z = q[:, 2]; c = [np.interp(z - CZ, BODY[:, 0], BODY[:, k]) for k in range(1, 5)]; bx = (c[2] - c[1]) / 2; f = ((np.abs(q[:, 1]) / c[0]) ** c[3] + (np.abs(q[:, 0] - (c[2] + c[1]) / 2) / bx) ** c[3]) ** (1 / c[3]); o = np.maximum(o, np.where((z > lo) & (z < hi), (1 - f) * np.minimum(c[0], bx) + r, -1))
    return o
def armpts(P, d):
    a, b, c, e = (P[:, K.i[n + d]] for n in ("UpperArm_", "LowerArm_", "Hand_", "Middle_1_")); return [(a + (b - a) * t, .055) for t in (.65, .85)] + [(b + (c - b) * t, .058 - .014 * t) for t in (0, .25, .5, .75, 1)] + [(c + (e - c) * t, .030) for t in (.5, 1)]
def armclear(m, lim=26, gap=.0):
    """팔이 몸통을 뚫는 프레임에서 어깨를 벌린다."""
    lp = m.info.get("loop", False)
    for d in "LR":
        ang = np.zeros(m.T); base = m.G.copy(); left = np.ones(m.T, bool); ax = base[:, K.i["UpperChest"], :, 0]
        for a in np.arange(0, lim + 1, 2.):
            m.G = base.copy(); m.turn("UpperArm_" + d, aa(ax, np.full(m.T, math.radians(a) * SG[d]))); P = m.fk(); ang[left] = a; left &= np.max([depth(m, P, p, r + gap) for p, r in armpts(P, d)], 0) > 0
            if not left.any(): break
        if ang.max() > 0: ang = smooth(spread(ang, 3, lp), 2.5, lp)
        m.G = base; m.turn("UpperArm_" + d, aa(ax, np.radians(ang) * SG[d])); m.info["out_" + d] = round(float(ang.max()), 1)
    return m
RAD = dict(Hips=.125, Chest=.13, UpperChest=.14, Head=.13, LowerLeg_L=.065, LowerLeg_R=.065, LowerArm_L=.055, LowerArm_R=.055, Hand_L=.045, Hand_R=.045, UpperArm_L=.07, UpperArm_R=.07, UpperLeg_L=.10, UpperLeg_R=.10, Middle_1_L=.03, Middle_1_R=.03)
def lows(m):
    """뼈마다 가장 낮은 높이 (T, 뼈)."""
    P = m.fk(); return np.stack([(P[:, K.i[b], 2:] + np.einsum("tj,nj->tn", m.g(b)[:, 2], A(q) - K.h(b))).min(1) for b, q in K.surf.items()], 1)
def lowest(m):
    """몸의 가장 낮은 점. K.surf(뼈마다 살 표면의 끝점들, human_anim이 몸에서 잰다)가 있으면 그것으로, 없으면 어림."""
    if getattr(K, "surf", None): return lows(m).min(1)
    P = m.fk(); return np.min([P[:, K.i[b], 2] - r for b, r in RAD.items()] + [P[:, K.i["Head"], 2] + m.g("Head")[:, 2, 2] * .12 - .14] + [(P[:, K.i["Foot_" + d]] + mv(m.g("Foot_" + d), q))[:, 2] for d in "LR" for q in K.piv * [1, 1, 0] - [0, 0, K.ank]], 0)
def settle(m, r=2., snap=None):
    """바닥을 뚫지 않게 온몸을 올린다. snap(시간별 0~1): 떠 있으면 내려 붙인다."""
    q = np.maximum(-lowest(m), 0); m.hip[:, 2] += np.maximum(q, smooth(q, r))
    if snap is not None: m.hip[:, 2] -= np.maximum(lowest(m), 0) * snap
    return m
def drape(m, w):
    """누운 몸을 바닥에 눕힌다(살 표면을 재 두었을 때만). w(시간별 0~1): 가슴과 엉덩이가 함께 닿게 기울이고, 다리는 고관절에서, 팔은 어깨와 팔꿈치에서 돌려 바닥에 내려놓는다."""
    if not getattr(K, "surf", None): return m
    N = list(K.surf); w = np.broadcast_to(A(w, float), (m.T,)); up = np.broadcast_to(A([0, 0, 1.]), (m.T, 3)); fg = lambda d: [b for b in N if b.endswith("_" + d) and b.split("_")[0] in ("Hand", "LowerArm", "Thumb", "Index", "Middle", "Ring", "Little")]
    lo = lambda q: lows(m)[:, [N.index(b) for b in q if b in N]].min(1); T1, T2 = ("UpperChest", "Chest", "Shoulder_L", "Shoulder_R"), ("Hips",)
    for _ in range(4):
        P = m.fk(); v = P[:, K.i["UpperChest"]] - P[:, K.i["Hips"]]; v = v * [1, 1, 0]; L = np.maximum(np.linalg.norm(v, axis=1), .15); m.turn("Hips", aa(unit(np.cross(up, v)), np.clip((lo(T1) - lo(T2)) / L, -.3, .3) * w * .8)); m.hip[:, 2] -= lo(T1 + T2) * w
    for _ in range(10):
        for d in "LR":
            for root, q in (("UpperArm_" + d, ["UpperArm_" + d, "LowerArm_" + d]), ("LowerArm_" + d, [b for b in fg(d) if b[:5] != "Lower"]), ("UpperLeg_" + d, [x + d for x in ("LowerLeg_", "Foot_", "Toe_")])):
                P = m.fk(); l = lows(m); e = P[:, K.i[dict(U=("LowerArm_" if "Arm" in root else "Foot_"), L="Hand_")[root[0]] + d]] - P[:, K.i[root]]; e = e * [1, 1, 0]; L = np.maximum(np.linalg.norm(e, axis=1), .2); m.turn(root, aa(unit(np.cross(up, e)), np.clip(l[:, [N.index(b) for b in q if b in N]].min(1) / L, -.25, .25) * w * .8))
    return m
def ground(m, r=2.):
    """늘 땅에 닿아 있는 동작: 떠 있으면 내리고 묻히면 올린다."""
    m.hip[:, 2] -= smooth(lowest(m), r); return settle(m, 1.5)
def check(m):
    """미끄러짐(cm/s 평균·98%), 이음매(mm), 관절 각, 몸통 뚫림(cm, 프레임), 가장 낮은 점(cm), 손이 못 닿은 거리(cm), 비틀림."""
    P = m.fk(); I = m.info; v = I.get("speed", 0.) * A(I.get("dir", (1, 0))); yr = math.radians(I.get("turn", 0.)); sl = [0.]; at = lambda b: P[:, K.i[b]]; R = {}
    for d in "LR":
        for b, q in (("Foot_", K.piv[0]), ("Toe_", A([.02, 0, -K.piv[1][2] - K.ank]))): c = at(b + d) + mv(m.g(b + d), q); on = c[:, 2] < .006; dv = np.diff(c[:, :2], axis=0) * FPS + v + yr * np.stack([-c[:-1, 1], c[:-1, 0]], 1); sl += list(np.linalg.norm(dv[on[1:] & on[:-1]], axis=1))
    ang = lambda p, q, r: np.degrees(np.arccos(np.clip((unit(at(q) - at(p)) * unit(at(r) - at(q))).sum(1), -1, 1))); kn = [ang("UpperLeg_" + d, "LowerLeg_" + d, "Foot_" + d) for d in "LR"]; D = {d: np.max([depth(m, P, p, r) for p, r in armpts(P, d)[2:]], 0) for d in "LR"}; an = [np.degrees(np.arccos(np.clip((unit(at("LowerLeg_" + d) - at("Foot_" + d)) * m.g("Foot_" + d)[:, :, 0]).sum(1), -1, 1))) for d in "LR"]
    R["slip"] = [round(float(np.mean(sl)) * 100, 1), round(float(np.percentile(sl, 98)) * 100, 1)]; R["seam"] = round(float(np.linalg.norm(P[0] - P[-1], axis=1).max() * 1000), 1) if I.get("loop") else None; R["knee"] = [int(np.min(kn)), int(np.max(kn))]; R["ankle"] = [int(np.min(an)), int(np.max(an))]; R["elbow"] = [int(ang("UpperArm_" + d, "LowerArm_" + d, "Hand_" + d).max()) for d in "LR"]; R["wrist"] = [int(ang("LowerArm_" + d, "Hand_" + d, "Middle_1_" + d).max()) for d in "LR"]
    R["in"] = [(round(float(D[d].max() * 100), 1), int(D[d].argmax())) for d in "LR"]; z = lowest(m); R["low"] = [round(float(z.min() * 100), 1), round(float(z.max() * 100), 1)]; R["miss"] = [round(float(np.max(I.get("miss_" + d, 0)) * 100), 1) for d in "LR"]; R["tw"] = [int(I.get("twist_" + d, 0)) for d in "LR"]; R["acc"] = int(np.linalg.norm(np.diff(P, 2, axis=0), axis=2).max() * FPS ** 2); return R
