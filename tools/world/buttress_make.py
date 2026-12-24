"""굵은 나무(판근) 전용. 줄기·뿌리·큰 가지는 새 재질 trunk(물체 좌표 3방향 투영), 나머지는 예전 아틀라스.
사용: python buttress_make.py 폴더 [그림]   → 폴더/mesh.npz, view_*.jpg(그림을 그리려면 같은 폴더에 buttress_tex.py의 텍스처가 있어야 한다)"""
import sys, os, math, time
import flora_kit as K, flora_build as B
from flora_kit import *; from PIL import Image
TAU = 2 * math.pi; ring_dir = B.ring_dir; old = K.where
def where(s): return ("trunk", 0., 1.) if s == "giant" else old(s)
K.where = where; HERE = sys.argv[1].replace("\\", "/").rstrip("/") if len(sys.argv) > 1 else "."
def bump(P, seed=3):
    """작은 굴곡: 서로 다른 방향의 물결 여럿(이어진 3차원 잡음)."""
    r = np.random.default_rng(seed); o = np.zeros(P.shape[:-1])
    for f, a in ((.9, 1.), (1.9, .62), (3.7, .36), (6.5, .2)):
        for _ in range(5): d = r.normal(size=3); d /= np.linalg.norm(d); o += a * np.sin(P @ d * f * TAU / 2.2 + r.random() * TAU + .8 * np.sin(P @ np.roll(d, 1) * f * 1.3))
    return o / 3.2
def tree(m, r):
    N = 7; ang = (np.arange(N) + r.uniform(-.24, .24, N)) / N * TAU; L = np.array([3.5, 2.3, 3.0, 1.9, 3.7, 2.5, 2.9]); H = np.array([5.6, 3.4, 4.6, 2.9, 6.2, 3.9, 4.3]); ph = r.random((N, 3)) * TAU
    z = np.r_[-.7, -.25, 0, .16, .34, .55, .8, 1.08, 1.4, 1.75, 2.15, 2.6, 3.1, 3.65, 4.25, 4.9, 5.6, 6.4, 7.4, 8.6, 10, 11.6, 13.4, 15.2, 17, 18.8, 20.5]; ctr0 = np.c_[.35 * np.sin(z * .16), .3 * np.sin(z * .11 + 1), z]; R = 1.0 * (1 - z.clip(0) / 20.5 * .5)
    q = np.array([-1, -.80, -.62, -.46, -.32, -.20, -.10, 0, .10, .20, .32, .46, .62, .80]); prof = np.array([0, .035, .12, .27, .48, .72, .93, 1, .93, .72, .48, .27, .12, .035]); M = len(q); P = np.zeros((len(z), N * M + 1, 3)); ao = np.ones(P.shape[:2])
    for i in range(N):
        gl = (ang[i] - ang[i - 1]) % TAU / 2; gr = (ang[(i + 1) % N] - ang[i]) % TAU / 2; d, sd = ring_dir(ang[i]), ring_dir(ang[i] + math.pi / 2)
        for j in range(M):
            de = q[j] * (gl if q[j] < 0 else gr); h = z.clip(0); t = np.clip(1 - h / H[i], 0, 1); E = L[i] * (.80 * t ** 2.35 + .20 * np.exp(-h / .22)) * (1 + .05 * np.sin(h * 3.1 + ph[i, 0])); k = (E / (E + .45)) * min(1, prof[j] * 3.2)
            along = R * math.cos(de) + E * prof[j]; thick = (.10 + .055 * np.sin(h * 2.3 + ph[i, 1]) + .16 * np.exp(-h / .30) + .20 * (1 - prof[j]) + .05 * t) * np.sign(q[j]) * min(1, abs(q[j]) / .10) * (.55 if abs(q[j]) < .11 else 1)
            fold = .11 * np.exp(-((E * prof[j] - (.35 + .30 * h * (1 if q[j] < 0 else .7))) / .16) ** 2) * np.sign(q[j]) * np.clip(E - .3, 0, 1) * (1 if (i + (q[j] > 0)) % 2 else .45)   # 판 옆에 비스듬히 내려오는 주름 뿌리
            side = R * math.sin(de) * (1 - k) + thick * k + fold + E * prof[j] * (.15 * np.sin(E * prof[j] * 1.7 + ph[i, 2]) + .045 * np.sin(h * 1.9 + E * prof[j] * 2.6 + ph[i, 0]))      # 판이 물결친다
            P[:, i * M + j] = ctr0 + along[:, None] * d + side[:, None] * sd; ao[:, i * M + j] = 1 - .62 * (E / L[i]) ** .5 * (1 - prof[j]) ** 2.2
    P[:, -1] = P[:, 0]; ao[:, -1] = ao[:, 0]; C = P - ctr0[:, None]; C[..., 2] = 0; C /= np.maximum(np.linalg.norm(C, axis=-1), 1e-6)[..., None]
    b = bump(P); amp = np.interp(z, [-1, 0, 4, 9, 20], [.03, .13, .15, .085, .04])[:, None]; P = P + C * (b * amp)[..., None]
    for _ in range(16):                                                                                       # 옹이: 넓게 솟고 가운데가 살짝 들어간다
        a, h, w = r.random() * TAU, r.uniform(4.6, 10), r.uniform(.15, .30); c = V3(np.interp(h, z, ctr0[:, 0]), np.interp(h, z, ctr0[:, 1]), h) + ring_dir(a) * np.interp(h, z, R); D = np.linalg.norm(P - c, axis=-1) / w; P = P + C * (w * .6 * np.exp(-D ** 2) - w * .42 * np.exp(-(D / .45) ** 2))[..., None]
    P[:, -1] = P[:, 0]; ao = ao * np.interp(z, [-1, 0, .5, 3], [.4, .62, .85, 1])[:, None]; u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[8], axis=0), axis=1))]; m.grid(P, u, z, "trunk", 0, 0, ao, True); T = []
    def ground(p, d, n, step, r0, r1, bend, sides=8):                                                         # 땅 위를 기다 잠기는 뿌리: 절반쯤 묻히고 오르내린다
        Q = [np.array(p)]; a = math.atan2(d[1], d[0]); w = 0
        for i in range(n): w = .6 * w + r.normal() * bend; a += w; Q.append(Q[-1] + V3(math.cos(a), math.sin(a), 0) * step)
        Q = np.array(Q); s = np.linspace(0, 1, n + 1); rad = r0 + (r1 - r0) * s ** .8; rad = rad * (1 + .13 * np.sin(np.arange(n + 1) * 2.1 + r.random() * 6)); Q[:, 2] = rad * (.35 - 1.5 * s ** 3) + .05 * np.sin(np.arange(n + 1) * 1.3 + r.random() * 6) * (1 - s); m.tube(Q, rad, "giant", sides, 1, ao=.8 - .15 * s, squash=(UP, .85)); return Q, a
    for i in range(N):
        d = ring_dir(ang[i]); tip = P[3, i * M + 7]; tip = V3(tip[0], tip[1], 0) - d * .55; r0 = .20 + .03 * L[i]; Q, a = ground(tip, d, 9, .42 + .05 * L[i], r0, .045, .16)
        for k, sg in ((3, 1), (5, -1)): ground(Q[k] , ring_dir(math.atan2(*(Q[k + 1] - Q[k])[[1, 0]]) + sg * r.uniform(.5, .85)), 6, .36, r0 * .55, .03, .20, 6)
    for i in range(0, N, 2): a = (ang[i] + ang[(i + 1) % N]) / 2 + (TAU / 2 if ang[(i + 1) % N] < ang[i] else 0); ground(ring_dir(a) * 1.0, ring_dir(a), 8, .40, .14, .03, .2, 6)
    ctr = V3(0, 0, 17.5); at = lambda h: V3(np.interp(h, z, ctr0[:, 0]), np.interp(h, z, ctr0[:, 1]), h); lev = [9, 9, 12, 12, 15, 15, 18, 18, 20.5]
    for k in range(9): a = k * 2.4 + r.normal() * .2; B.branch(m, r, at(lev[k]), ring_dir(a, .30 + .075 * k), 7.0 - .33 * k, .42 - .018 * k, "giant", 2, 3, .30, .3, T, .85, .66, 8, 6, 0, .45)
    lv = B.leaves
    for p, d, _ in T: lv(m, r, "twigA", p, d, 3.0, 4, ctr, .95, 1.05, .6)
    for p, d, q_ in T[::2]: lv(m, r, "twigA", q_[1], d, 2.6, 2, ctr, 1.2, 1.05, .6)
    for p, d, q_ in T[::9]: m.blade("moss", q_[0], V3(0, 0, -1), ring_dir(r.random() * 6), 3.2, 1.5, .1, .1, 3, 1, ao=(.6, .9))
    return m.done(27, .35, aofn=lambda P: np.where(P[:, 2] > 11, B.crown_ao(ctr, V3(12, 12, 8), .4)(P), 1))
def build(lod): m = Mesh(lod, B.PLANTS["tree_buttress"][1].get("keep", .42), hash_("tree_buttress")); m.D["trunk"] = [[], [], [], [], [], 0]; return tree(m, np.random.default_rng(hash_("tree_buttress") + 5))

# ---------- 그림으로 보기: 셰이더와 같은 식의 3방향 투영 ----------
def img(n): return np.asarray(Image.open(f"{HERE}/{n}.png"), "f4") / 255
def samp(T, u, v, px):                                                                                        # px = 화소 하나의 크기(텍스처 칸)로 밉 단계를 고른다
    n = T[0].shape[0]; l = np.clip(np.log2(np.maximum(px * n, 1)), 0, len(T) - 1.01).astype(int); o = np.zeros((len(u), T[0].shape[2]), "f4")
    for k in np.unique(l):
        t = T[k]; n = t.shape[0]; q = l == k; x, y = (u[q] % 1) * n - .5, (-v[q] % 1) * n - .5; i, j = np.floor(x).astype(int), np.floor(y).astype(int); a, b = (x - i)[:, None], (y - j)[:, None]; g = lambda J, I: t[J % n, I % n]; o[q] = (g(j, i) * (1 - a) + g(j, i + 1) * a) * (1 - b) + (g(j + 1, i) * (1 - a) + g(j + 1, i + 1) * a) * b
    return o
def mips(a): o = [a]; [o.append(o[-1].reshape(o[-1].shape[0] // 2, 2, -1, 2, a.shape[2]).mean((1, 3))) for _ in range(8)]; return o
def srgb(a): return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def shade(P, N, A, px, TX):
    lin = lambda c: np.dstack([srgb(c[..., :3]), c[..., 3]]); w = np.abs(N) ** 5; w /= w.sum(1, keepdims=True); S = .5; Sm = 1.0; C = np.zeros((len(P), 4)); G = np.zeros((len(P), 3)); Cm = C * 0; Gm = G * 0
    for k, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):                                                      # 결은 언제나 위아래(z)
        for s, cn, nn, CC, GG in ((S, "tc", "tn", C, G), (Sm, "mc", "mn", Cm, Gm)):
            c = samp(TX[cn], P[:, a] * s, P[:, b] * s, px * s); n = samp(TX[nn], P[:, a] * s, P[:, b] * s, px * s)[:, :3] * 2 - 1; CC += c * w[:, k:k + 1]; GG[:, a] += n[:, 0] * w[:, k]; GG[:, b] += n[:, 1] * w[:, k]
    macro = samp(TX["tc"], (P[:, 0] + P[:, 1]) * .083 + .3, P[:, 2] * .061, px * .08)[:, 3]; patch = samp(TX["mc"], (P[:, 0] - P[:, 1]) * .16, P[:, 2] * .11 + P[:, 1] * .07, px * .16)[:, 3]
    n1 = unit(N + G * 1.0); up = n1[:, 2]; low = np.clip(1 - P[:, 2] / 5.5, 0, 1); m = .85 * np.clip(up * 1.25 - .18, 0, 1) + .55 * (1 - A) * low + .75 * (patch - .5) + .35 * (macro - .5) + .20 * low - .12 - .35 * C[:, 3] + .12; m = np.clip((m - .16) / .16, 0, 1) * np.clip(1.25 - P[:, 2] / 13, 0, 1)
    col = C[:, :3] * (.78 + .5 * macro)[:, None] * 1.12; col = col * (1 - m[:, None]) + Cm[:, :3] * 1.05 * m[:, None]; n = unit(N + G * (1 - m)[:, None] + Gm * m[:, None] * 1.1); return col, n, A * (.55 + .45 * np.where(m > .5, Cm[:, 3], C[:, 3]))
def render(D, eye, to, W, H, fov, TX, sun=(-.45, -.55, .62)):
    eye, to = V3(*eye), V3(*to); f = unit(to - eye); rt = unit(np.cross(f, UP)); up = np.cross(rt, f); sc = H / 2 / math.tan(math.radians(fov) / 2); zb = np.full((H, W), 1e9); G = {}; g = 40.
    D = dict(D); D["floor"] = dict(P=np.array([[-g, -g, 0], [g, -g, 0], [g, g, 0], [-g, g, 0]]), N=np.tile(UP, (4, 1)), W=np.tile([0, 0, 0, 1.], (4, 1)), F=np.array([[0, 1, 2], [0, 2, 3]])); mat = np.full((H, W), -1); pos = np.zeros((H, W, 3)); nor = np.zeros((H, W, 3)); aa = np.zeros((H, W))
    for mi, (k, d) in enumerate(D.items()):
        P, F = d["P"], d["F"]
        if k == "floor": s = np.linspace(-g, g, 81); X, Y = np.meshgrid(s, s); P = np.c_[X.ravel(), Y.ravel(), 0 * X.ravel()]; i = np.arange(81 * 81).reshape(81, 81); F = np.r_[np.c_[i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel()], np.c_[i[:-1, :-1].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()]]; d = dict(N=np.tile(UP, (len(P), 1)), W=np.ones((len(P), 4)))
        c = P - eye; zc = c @ f; x = W / 2 + c @ rt / np.maximum(zc, .05) * sc; y = H / 2 - c @ up / np.maximum(zc, .05) * sc
        for t in F:
            if (zc[t] < .08).any(): continue
            X, Y = x[t], y[t]; x0, x1, y0, y1 = max(int(X.min()), 0), min(int(X.max()) + 2, W), max(int(Y.min()), 0), min(int(Y.max()) + 2, H)
            if x0 >= x1 or y0 >= y1: continue
            de = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
            if abs(de) < 1e-9: continue
            yy, xx = np.mgrid[y0:y1, x0:x1] + .5; a = ((Y[1] - Y[2]) * (xx - X[2]) + (X[2] - X[1]) * (yy - Y[2])) / de; b = ((Y[2] - Y[0]) * (xx - X[2]) + (X[0] - X[2]) * (yy - Y[2])) / de; e = 1 - a - b; q = (a >= 0) & (b >= 0) & (e >= 0)
            if not q.any(): continue
            iz = a / zc[t[0]] + b / zc[t[1]] + e / zc[t[2]]; dz = 1 / np.where(q, iz, 1); q &= dz < zb[y0:y1, x0:x1]
            if not q.any(): continue
            w = np.stack([a / zc[t[0]], b / zc[t[1]], e / zc[t[2]]], -1)[q] * dz[q][:, None]; sl = np.s_[y0:y1, x0:x1]; zb[sl][q] = dz[q]; mat[sl][q] = mi; pos[sl][q] = w @ P[t]; nor[sl][q] = w @ d["N"][t]; aa[sl][q] = w @ d["W"][t][:, 3]
    out = np.tile(srgb(np.array([.55, .60, .58])), (H, W, 1)); keys = list(D); L = unit(V3(*sun)); L = unit(rt * -.55 + up * .55 - f * .62)
    for mi, k in enumerate(keys):
        q = mat == mi
        if not q.any(): continue
        P, N, A = pos[q], unit(nor[q]), aa[q]; px = zb[q] / sc; V = unit(eye - P); fl = (N * V).sum(1) < 0; N[fl & (k != "trunk")] *= -1
        if k == "trunk": col, n, A = shade(P, N, A, px, TX)
        else: col = np.tile(srgb(np.array(dict(floor=[.30, .27, .20], leaf=[.24, .30, .14]).get(k, [.4, .33, .26]))), (len(P), 1)); n = N
        dif = np.clip(n @ L, 0, 1) * np.clip(N @ L * 6 + .2, 0, 1); amb = .42 + .28 * n[:, 2]; out[q] = col * (dif[:, None] * np.array([2.5, 2.3, 2.0]) + amb[:, None] * np.array([.85, .95, 1.05]) * A[:, None])
    out = out * .80; out = np.clip(out * (2.2 * out + .05) / (out * (2.0 * out + .6) + .12), 0, 1); return Image.fromarray(u8(np.where(out <= .0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - .055)))
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); L = [build(0), build(1)]; np.savez_compressed(f"{out}/mesh.npz", **{f"{i}_{k}_{a}": v.astype("i4" if a == "F" else "f4") for i, m in enumerate(L) for k, d in m.items() for a, v in d.items()})
    for i, m in enumerate(L): print("LOD", i, {k: len(d["F"]) for k, d in m.items()}, "합", sum(len(d["F"]) for d in m.values()), "크기", np.round(np.ptp(np.concatenate([d["P"] for d in m.values()]), 0), 1))
    if len(sys.argv) > 2:
        TX = {}
        for k, n in (("tc", "trunk_color"), ("tn", "trunk_normal"), ("mc", "moss_color"), ("mn", "moss_normal")): a = img(n); TX[k] = mips(np.dstack([srgb(a[..., :3]), a[..., 3]]).astype("f4") if k[1] == "c" else a)
        near = {k: d for k, d in L[0].items() if k == "trunk"}
        for n, e, t, fv in (("6m", (7.4, -6.6, 1.65), (0, 0, 2.6), 60), ("2m", (3.0, -3.3, 1.65), (.3, -.2, 1.15), 60), ("far", (15, -13, 1.65), (0, 0, 8), 60)): t0 = time.time(); render(near if n != "far" else L[0], e, t, 1000, 700, fv, TX).save(f"{out}/view_{n}.jpg", quality=92); print(n, round(time.time() - t0, 1), flush=True)
