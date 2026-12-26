"""주인공 동력 작업 장갑(강화복). 밀폐형, 사람이 안에 들어간다. 모양은 여기서 만들고 그림은 worksuit_render.py가 그린다.
사용: <Blender 폴더>/5.3/python/bin/python.exe worksuit_build.py 출력폴더 [부위,...]     부위: helmet chest collar arm back core belt legs
좌표: 1 = 1m, 앞 +X, 왼쪽 +Y, 위 +Z, 바닥 0. 부위마다 {폴더}/p_<부위>.npz. 팔·다리는 왼쪽을 만들고 오른쪽은 거울로 두되 장비를 다르게 단다."""
import sys, os, time, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
from worksuit_sdf import *
T0 = time.time(); H_ = float(os.environ.get("SUIT_H", .0023))
def T(x=0, y=0, z=0): m = np.eye(4); m[:3, 3] = x, y, z; return m
def Rm(ax, d): c, s = np.cos(np.radians(d)), np.sin(np.radians(d)); m = np.eye(4); i, j = dict(X=(1, 2), Y=(2, 0), Z=(0, 1))[ax]; m[i, i] = m[j, j] = c; m[i, j], m[j, i] = -s, s; return m
RX, RY, RZ = (lambda d: Rm("X", d)), (lambda d: Rm("Y", d)), (lambda d: Rm("Z", d)); FL = np.diag([1., -1, 1, 1]); SC = lambda k: np.diag([k, k, k, 1.])
def fr(p, z, up=(0, 0, 1)):
    """p에 놓인 틀: Z = z, Y는 되도록 up."""
    z = unit(z); y = np.array(up, float); y = y - z * (y @ z); y = y if np.linalg.norm(y) > 1e-3 else np.array((1., 0, 0)) - z * z[0]; y = unit(y); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, p; return m
def bone(a, b, out): z = unit(np.array(a) - b); y = np.array(out, float); y = unit(y - z * (y @ z)); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, a; return m
class _Bn:
    def __init__(s, K, b): s.K, s.b = K, b
    def __enter__(s): s.K.BS.append(s.b); return s
    def __exit__(s, *a): s.K.BS.pop()
def ramp(ax, a, b): return lambda P: sm((P[:, ax] - a) / (b - a))                              # 축 값이 a에서 b로 갈 때 0 → 1
LOW = int(os.environ.get("SUIT_LOW", -1))                                                  # 0, 1, 2 = 게임용 단계. 거리 함수 조각은 worksuit_lod.py가 줄이고, 여기서는 나머지 작은 부품을 가볍게 만든다
if LOW >= 0:
    _tol = (.0018, .004, .009)[LOW]; _min = (.032, .060, .11)[LOW]; _q = (.38, .30, .2)[LOW]
    def _rdp(P, e):
        P = np.asarray(P, float)
        if len(P) < 3: return P
        a, b = P[0], P[-1]; d = b - a; L = max(d @ d, 1e-12); t = np.clip(((P - a) @ d) / L, 0, 1); q = np.linalg.norm(P - a - t[:, None] * d, axis=1); i = int(q.argmax()); return np.array([a, b]) if q[i] < e else np.concatenate([_rdp(P[:i + 1], e)[:-1], _rdp(P[i:], e)])
    _lathe, _tube = lathe, tube
    def lathe(prof, n=24): R = max(p[0] for p in prof); return _lathe([tuple(p) for p in _rdp(prof, _tol)], int(np.clip(round(n * _q), 5 if R < .02 else (8, 6, 5)[LOW], (16, 10, 6)[LOW])))
    def tube(C, r, n=12): C = np.asarray(C, float); r = float(np.mean(r)); return _tube(_rdp(C, _tol * 1.3), r, (5, 4, 3)[LOW] if r < .008 else (7, 5, 4)[LOW])
    def _pr(p, t): p = np.array(p, float); n = len(p); V = np.concatenate([np.c_[p, np.zeros(n)], np.c_[p, np.full(n, t)]]); F = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)] + [(n, n + j, n + j + 1, n) for j in range(1, n - 1)]; return V, np.array(F)
    def slab(w, h, t, c=.002, k=0.): x, y = w / 2, h / 2; return _pr([(-x + k, -y), (x - k, -y), (x, -y + k), (x, y - k), (x - k, y), (-x + k, y), (-x, y - k), (-x, -y + k)] if k > (.007, .02, 9)[LOW] and k < min(x, y) else [(-x, -y), (x, -y), (x, y), (-x, y)], t)
    def prism(pts, t, c=.002): return _pr(pts, t)
ONLY = bool(os.environ.get("SUIT_ONLY"))                                                   # 참이면 K.new() 안의 조각만 만든다(고친 부품만 다시 구울 때: worksuit_swap.py)
class _New:
    def __init__(s, K): s.K = K
    def __enter__(s): s.old = s.K.mk; s.K.mk = 1
    def __exit__(s, *a): s.K.mk = s.old
def loft(P):
    """P[둘레, 단면, 3]: 둘레로 닫힌 고리 면."""
    n, k = P.shape[:2]; i, j = np.meshgrid(np.arange(n), np.arange(k - 1), indexing="ij"); i, j = i.ravel(), j.ravel(); e = (i + 1) % n; F = np.stack([i * k + j, e * k + j, e * k + j + 1, i * k + j + 1], 1); V = P.reshape(-1, 3); a, b, c, d = (V[F[:, q]] for q in range(4)); nn = np.cross(c - a, d - b); return V, F
def rim(f, z, a, r0=.02, r1=.24, c=(0., 0.)):
    """세로축 둘레의 각 a마다, 높이가 z(P)인 곳에서 겉면 f = 0까지의 자리 → (점, 바깥 방향)."""
    u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); lo, hi = np.full(len(a), r0), np.full(len(a), r1)
    def at(q): P = u * q[:, None] + (c[0], c[1], 0); P[:, 2] = z(P.astype(f32)); return P
    for _ in range(26): m = (lo + hi) / 2; g = f(at(m).astype(f32)) < 0; lo, hi = np.where(g, m, lo), np.where(g, hi, m)
    return at(lo), u
class Kit:
    sdf = 0; mk = 0
    def new(s): return _New(s)
    def __init__(s): s.V, s.F, s.N, s.C, s.M, s.names, s.tone, s.n, s.X, s.k, s.S = [], [], [], [], [], [], [], 0, [np.eye(4)], 0, []; s.RAMS = []; s.caps = []; s.B, s.W, s.bones, s.BS, s.FR, s.kind = [], [], [], [("Hips", None, None, None)], {}, []
    def at(s, m): s.X.append(s.X[-1] @ m); return s
    def __enter__(s): return s
    def __exit__(s, *a): s.X.pop()
    # ----- 뼈: with K.bn("Hips"): 안의 조각은 그 뼈에 붙는다. 두 뼈를 주면 f(그때 틀의 점) = 둘째 뼈의 몫 -----
    def bn(s, a, b=None, f=None): return _Bn(s, (a, b, f, np.linalg.inv(s.X[-1])))
    def frame(s, bone, M=None): X = s.X[-1] @ (np.eye(4) if M is None else M); X = X.copy(); X[:3, :3] /= np.linalg.norm(X[:3, :3], axis=0); s.FR[bone] = X
    def bi(s, b): b in s.bones or s.bones.append(b); return s.bones.index(b)
    def mi(s, m): m in s.names or s.names.append(m); return s.names.index(m)
    def raw(s, mat, V, F, N=None, C=None, tone=None):
        X = s.X[-1]; s.k += 1
        if ONLY and not s.mk: return
        if LOW >= 0:                                                                            # 굽기로 대신하는 것: 표식, 홈 바닥, 용접, 작은 나사
            m = mat if isinstance(mat, str) else ""; e = np.linalg.norm(np.ptp(V, axis=0) * np.linalg.norm(X[:3, :3], axis=0))
            if m in ("black", "weld", "glass") or m.startswith("label") or e < _min: return
        if X[2, 3] < -50: return
        V = V @ X[:3, :3].T + X[:3, 3]; det = np.linalg.det(X[:3, :3]); F = np.asarray(F); F = F[:, ::-1] if det < 0 else F; n = len(V); s.V.append(V.astype(f32)); s.F.append(F + s.n); s.N.append((unit(N @ X[:3, :3].T) if N is not None else np.zeros((n, 3))).astype(f32)); s.C.append(C if C is not None else np.full(n, 9, f32)); s.M.append(np.full(len(F), s.mi(mat)) if isinstance(mat, str) else mat); q = s.BS[-1]; s.B.append(np.tile(np.int16([s.bi(q[0]), s.bi(q[1]) if q[1] else s.bi(q[0])]), (n, 1))); s.W.append((np.clip(q[2](V @ q[3][:3, :3].T + q[3][:3, 3]), 0, 1) if q[1] else np.zeros(n)).astype(f32)); s.kind.append((n, len(F), s.sdf)); s.tone.append(np.full(n, (s.k * .6180339) % 1 if tone is None else tone, f32)); s.n += n
    def m(s, mat, vf, M=None, tone=None):
        if M is None: s.raw(mat, *vf, tone=tone)
        else:
            with s.at(M): s.raw(mat, *vf, tone=tone)
    def p(s, f, lo, hi, mat="paint", inner="inner", h=None, tone=None, side=None):
        """거리 함수 조각. side(P) → 참인 자리는 다른 재질(이름)."""
        if LOW >= 0: return f
        if ONLY and not s.mk: s.k += 1; return f
        V, Q, N, C = mesh(f, lo, hi, (h or 1) * H_); c = V[Q].mean(1); I = np.full(len(Q), s.mi(mat))
        if hasattr(f, "inner"): I[f.inner(c)] = s.mi(inner)
        if side: I[side[0](c)] = s.mi(side[1])
        s.sdf = 1; s.raw(I, V, Q, N, C, tone); s.sdf = 0; return f
    def save(s, fn):
        if not s.V: return
        F = np.concatenate(s.F); V = np.concatenate(s.V); rr = np.zeros(len(V), f32); g = np.random.default_rng(len(V))
        for M, r in s.caps:                                                                       # 볼트에서 아래로 흐른 녹물의 세기(점마다)
            if r < .0036 or M[2, 3] < -9 or g.random() < .35: continue
            p, n = M[:3, 3], unit(M[:3, 2]); t = np.cross((0, 0, 1), n)
            if np.linalg.norm(t) < .5: continue
            q = V - p; dz = -q[:, 2]; L = g.uniform(.035, .085); i = np.where((dz > .002) & (dz < L) & (np.abs(q @ n) < .014))[0]; lat = q[i] @ unit(t) + .0015 * np.sin(dz[i] * 160); rr[i] = np.maximum(rr[i], np.exp(-(lat / .0036) ** 2) * (1 - dz[i] / L) * g.uniform(.6, 1.))
        np.savez(fn, rr=rr, V=np.concatenate(s.V), F=F.astype(np.int32), N=np.concatenate(s.N), C=np.concatenate(s.C), M=np.concatenate(s.M).astype(np.int16), tone=np.concatenate(s.tone), names=np.array(s.names), B=np.concatenate(s.B), W=np.concatenate(s.W), bones=np.array(s.bones), FRn=np.array(list(s.FR) or [""]), FRm=np.array(list(s.FR.values()) or [np.eye(4)]), kind=np.array(s.kind, np.int32), rams=np.array(json.dumps(s.RAMS))); V = np.concatenate(s.V); print(os.path.basename(fn), "면", len(F), "크기", V.min(0).round(3), V.max(0).round(3), round(time.time() - T0), "초", flush=True)
    # ----- 작은 부품: 틀은 Z = 바깥, Y = 위 -----
    def bolt(s, M, r=.007, m="steel"):
        s.caps.append((s.X[-1] @ M, r))
        with s.at(M): r = min(r, .0065); s.raw("dark", *lathe([(r * 1.32, -.002), (r * 1.32, r * .12), (r * 1.22, r * .18)], 18)); s.raw(m, *lathe([(r, 0), (r, r * .55), (r * .88, r * .66), (.0002, r * .66)], 6))
    def cap(s, M, r=.006, m="steel"):
        if LOW >= 0: return
        """접시머리 나사: 육각 구멍."""
        s.caps.append((s.X[-1] @ M, r))
        with s.at(M): s.raw(m, *lathe([(r * 1.35, -.002), (r * 1.35, .0003), (r * 1.2, .0008), (r * .62, .0008), (r * .55, -.0016)], 16)); s.raw("black", *lathe([(r * .56, -.001), (r * .56, .0004)], 6))
    def boss(s, M, r=.03, h=.012, m="paint2", n=6, core="steel"):
        if LOW >= 0: return s.m(m, lathe([(r * 1.06, 0), (r, h * .8), (r * .93, h), (.0008, h * 1.1)], 36), M)
        """둥근 축 덮개: 테, 볼트, 홈 난 가운데 마개."""
        with s.at(M):
            s.raw("dark", *lathe([(r * 1.12, -.006), (r * 1.12, h * .25), (r * 1.06, h * .38)], 36)); s.raw(m, *lathe([(r, 0), (r, h * .75), (r * .93, h), (r * .60, h), (r * .56, h * .6)], 36)); s.raw(core, *lathe([(r * .54, 0), (r * .54, h * 1.05), (r * .47, h * 1.3), (r * .12, h * 1.3), (r * .1, h * .9)], 28)); s.raw("black", *lathe([(r * .11, h * .9), (r * .11, h * 1.32), (r * .07, h * 1.32)], 6))
            for a in np.arange(n) * 2 * np.pi / n + .3: s.cap(T(r * .77 * np.cos(a), r * .77 * np.sin(a), h), r * .085)
    def latch(s, M, w=.03, h=.055):
        if LOW >= 0: return s.m("dark", slab(w * 1.1, h * 1.05, .013), M)
        with s.at(M): s.raw("dark", *slab(w * 1.25, h * 1.2, .005, .0015, .004)); s.raw("steel", *slab(w, h * .62, .012, .003, .003), ) ; s.m("steel", tube(np.array([(-w * .62, h * .36, .010), (w * .62, h * .36, .010)]), .004, 10)); s.m("dark", slab(w * .8, h * .30, .016, .003, .003), T(0, h * .38, 0)); s.m("orange", slab(w * .5, h * .10, .0135, .001), T(0, -h * .18, 0)); [s.cap(T(i * w * .45, -h * .5, .005), .0028) for i in (-1, 1)]
    def vent(s, M, w, h, n=6, m="dark"):
        if LOW >= 0: return
        with s.at(M):
            s.raw("black", *slab(w, h, .001, 0)); [s.m(m, slab(w * .97, h / n * .34, .009, .001), T(0, -h / 2 + h * (i + .5) / n, -.003) @ RX(-32)) for i in range(n)]
            for a, b, x, y in ((.007, h + .014, w / 2, 0), (.007, h + .014, -w / 2, 0), (w + .014, .007, 0, h / 2), (w + .014, .007, 0, -h / 2)): s.m("dark", slab(a, b, .008, .0018), T(x, y, -.002))
            [s.cap(T(i * w / 2, j * h / 2, .006), .0024) for i in (-1, 1) for j in (-1, 1)]
    def hatch(s, M, w, h, m="paint2", t=.006, k=.008, lab=None):
        if LOW == 0 and lab is not None and w > .06:                                          # 손잡이가 솟아 굽기 껍질을 벗어난다: 모양으로 둔다
            s.m(m, slab(w, h, t, .0018, k), M); s.m("steel", tube(np.array([(-w * .30, 0, t - .004), (-w * .30, 0, t + .011), (-w * .22, 0, t + .015), (w * .22, 0, t + .015), (w * .30, 0, t + .011), (w * .30, 0, t - .004)]), .0036, 10), M); return
        if LOW >= 0: return
        with s.at(M):
            s.raw("black", *slab(w + .005, h + .005, .0012, 0, k)); s.raw(m, *slab(w, h, t, .0018, k)); [s.cap(T(i * (w / 2 - .010), j * (h / 2 - .010), t), .0036) for i in (-1, 1) for j in (-1, 1)]
            if lab is not None:                                                              # 뜻은 글자가 아니라 돌림 손잡이와 색 띠로
                s.raw("black", *slab(w * .74, h * .46, t + .0004, 0, .004)); s.m("steel", tube(curve([(-w * .30, 0, t - .004), (-w * .30, 0, t + .010), (-w * .22, 0, t + .015), (w * .22, 0, t + .015), (w * .30, 0, t + .010), (w * .30, 0, t - .004)]), .0036, 10)); [s.m("dark", slab(.012, .014, .004, .001, .002), T(g * w * .30, 0, t - .001)) for g in (-1, 1)]; s.m("orange", slab(w * .42, .004, .0008, 0), T(0, -h * .34, t))
    def label(s, M, w, h, k=0):
        if LOW >= 0: return
        """k번 표식(surface_kit의 표식 판). 점의 UV는 그릴 때 만든다."""
        if k not in KEEP_: return
        if k in (3, 11): w, h = .026, .013
        nx, ny = 24, 12; j, i = np.meshgrid(np.arange(ny + 1), np.arange(nx + 1), indexing="ij"); x, y = (i.ravel() / nx - .5) * w, (j.ravel() / ny - .5) * h; P = np.stack([x, y, 0 * x + .0007], 1); q = (np.arange(ny)[:, None] * (nx + 1) + np.arange(nx)).ravel(); F = np.stack([q, q + 1, q + nx + 2, q + nx + 1], 1)
        if len(ON) and ON[0] is M:                                                              # 휜 겉면에 붙여 눕힌다
            n = M[:3, 2]; W = (np.stack([x, y, 0 * x + .010], 1) @ M[:3, :3].T + M[:3, 3])
            for _ in range(40): W = W - n * np.clip(ON[1](W.astype(f32)), -.004, .004)[:, None] * .8
            W = (W - M[:3, 3]) @ M[:3, :3]; P = np.stack([x, y, np.clip(W[:, 2], -.02, .02) + .0007], 1)
        with s.at(M): fl = np.linalg.det(s.X[-1][:3, :3]) < 0; u = i.ravel(); s.raw(f"label{k}", P, F, tone=np.float32((nx - u if fl else u) + j.ravel() / ny * .5))
    def lamp(s, M, r=.028, m="lamp", guard=True):
        if LOW >= 0:                                                                            # 전구는 오목한 컵 안에 두어 옆에서는 안 보인다
            s.m("dark", lathe([(r * .9, -.02), (r * 1.28, -.004), (r * 1.26, r * .70), (r * 1.0, r * .70), (r * .97, r * .40), (r * .55, r * .10), (.0008, r * .12)], 36), M)
            if guard and LOW == 0: [s.m("steel", tube(np.array([(q * r * .5, -r * 1.18, r * .5), (q * r * .5, -r * .8, r * .95), (q * r * .5, r * .8, r * .95), (q * r * .5, r * 1.18, r * .5)]), .0026, 8), M) for q in (-1, 1)]
            return
        with s.at(M):
            s.raw("dark", *lathe([(r * .9, -.02), (r * 1.25, -.004), (r * 1.30, r * .55), (r * 1.22, r * .70), (r * 1.06, r * .70), (r * 1.0, r * .40), (r * .97, -.003)], 36)); s.raw("chrome", *lathe([(r * .99, r * .42), (r * .6, r * .10), (r * .3, 0)], 32)[:1], lathe([(r * .99, r * .42), (r * .6, r * .10), (r * .3, 0)], 32)[1][:64]); s.raw(m, *lathe([(r * .34, 0), (r * .34, r * .22), (r * .2, r * .30)], 24)); s.raw("glass", *lathe([(r * .99, r * .46), (r * .7, r * .56), (r * .3, r * .60)], 32))
            if guard: [s.m("steel", tube(curve([(k * r * .5, -r * 1.18, r * .5), (k * r * .5, -r * .8, r * .95), (k * r * .5, r * .8, r * .95), (k * r * .5, r * 1.18, r * .5)]), .0026, 8)) for k in (-1, 1)]
            [s.cap(T(1.14 * r * np.cos(a), 1.14 * r * np.sin(a), r * .7), .0024) for a in np.arange(6) * np.pi / 3 + .26]
    def strip(s, M, w, h, m="cyan"):
        with s.at(M): s.raw("dark", *slab(w + .010, h + .010, .005, .0015, .002)); s.raw("black", *slab(w + .003, h + .003, .0056, 0)); s.raw(m, *slab(w, h, .0066, .001))
    def ring(s, M, r=.026, w=.008, m="steel"):
        """견인 고리: 받침 귀 둘, 핀, 고리."""
        with s.at(M): s.raw("dark", *slab(r * 2.6, r * 1.5, .008, .002, .005)); [s.m("dark", prism([(-r * .5, 0), (r * .5, 0), (r * .32, r * .95), (-r * .32, r * .95)], r * .34), T(x * r * .62 + r * .17, 0, .004) @ RY(-90) @ RZ(-90)) for x in (-1, 1)]; s.m(m, tube(curve([(-r * .95, 0, r * .66), (r * .95, 0, r * .66)]), w * .7, 12)); t = np.linspace(-.35, np.pi + .35, 26); C = np.stack([r * np.cos(t), -r * .55 - r * np.sin(t) * 1.05, r * .72 + 0 * t], 1); s.m(m, tube(np.concatenate([[(r * .80, 0, r * .66)], C, [(-r * .80, 0, r * .66)]]), w, 12)); [s.cap(T(i * r * 1.05, j * r * .5, .008), .0036) for i in (-1, 1) for j in (-1, 1)]
    def rail(s, M, L, w=.021):
        """공구 거치 레일(길이는 Y)."""
        if LOW >= 0: return s.m("steel", slab(w, L, .0135), M)
        with s.at(M): s.raw("dark", *slab(w * .62, L, .008, .001)); n = max(3, int(L / .010)); [s.m("steel", slab(w, L / n * .58, .0065, .0012), T(0, -L / 2 + L * (i + .5) / n, .0075)) for i in range(n)]; [s.cap(T(0, y, .0135), .0032) for y in (-L * .36, L * .36)]
    def handle(s, M, w=.09, d=.034, r=.007, m="orange"):
        with s.at(M): s.m(m, tube(curve([(-w / 2, 0, 0), (-w / 2, 0, d * .7), (-w / 2 + d * .4, 0, d), (0, 0, d * 1.02), (w / 2 - d * .4, 0, d), (w / 2, 0, d * .7), (w / 2, 0, 0)]), r, 12)); [(s.m("dark", lathe([(r * 2.1, 0), (r * 2.1, .004), (r * 1.3, .008)], 18), T(x, 0, 0))) for x in (-w / 2, w / 2)]
    def hose(s, pts, r=.010, m="hose", braid=True, clamp=()):
        """물림쇠와 육각 이음이 달린 호스. 끝이 약간 파묻혀도 된다."""
        if LOW >= 0: s.m(m, tube(curve(pts, r * .5), r * 1.03, 14)); C = curve(pts, .01); [LOW or s.m("steel", lathe([(r * 1.3, -r * .5), (r * 1.3, r * 2.4), (r, r * 2.8)], 20), fr(C[i], (C[1] - C[0]) if i == 0 else (C[-2] - C[-1]))) for i in (0, -1)]; return
        C = curve(pts, max(.0025, r * .34)); R = np.full(len(C), r)
        if braid: R = r * (1 + .055 * np.where(np.arange(len(C)) % 2, 1, -1))
        s.m(m, tube(C, R, 14)); U = unit(np.gradient(C, axis=0))
        for i, g in ((0, 1), (-1, -1)): M = fr(C[i], U[i] * g); s.m("steel", lathe([(r * 1.05, -r * .5), (r * 1.34, -r * .3), (r * 1.34, r * 1.6), (r * 1.18, r * 1.8), (r * 1.26, r * 2.0), (r * 1.26, r * 2.6), (r * 1.0, r * 2.8)], 20), M); s.m("dark", lathe([(r * 1.62, -r * .7), (r * 1.62, r * .5), (r * 1.45, r * .7)], 6), M)
        for t in clamp: i = int(t * (len(C) - 1)); M = fr(C[i], U[i]); s.m("dark", lathe([(r * 1.02, -r * .55), (r * 1.22, -r * .5), (r * 1.22, r * .5), (r * 1.02, r * .55)], 18), M)
    def ram(s, a, b, R=.020, f=.55, m="paint2", side=(1, 0, 0), hosed=True, to=None, rod=None, mid=None, pin=0):
        """유압 실린더: 양 끝 눈과 핀, 통, 조임 너트, 닦인 봉. to = (통이 붙는 뼈, 봉이 붙는 뼈)면 두 끝이 서로 바라보며 봉이 드나든다(worksuit_rig의 rams)."""
        a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); M = fr(a, b - a, side); h = L * f; tip = L * (1 - rod) if rod else h * .30
        if to:
            n = f"Ram_{to[0]}_{to[1]}_{len(s.RAMS)}"; X = s.X[-1]; w = lambda p: (X[:3, :3] @ p + X[:3, 3]).tolist(); s.RAMS.append(dict(n=n, A=to[0], B=to[1], a=w(a), b=w(b), bar=float(np.linalg.norm(X[:3, :3] @ (b - a)) * f), rod=float(np.linalg.norm(X[:3, :3] @ (b - a)) * (1 - tip / L)))); I = np.linalg.inv(X); BA, BB_ = (n + "_a", None, None, I), (n + "_b", None, None, I)
        else: BA = BB_ = s.BS[-1]
        if mid and to:                                                                       # 2단: 가운데 통이 늘어난 길이의 절반만큼 따라 나온다. mid = (안쪽 끝, 바깥 끝, 봉의 안쪽 끝) / 전체 길이
            q_ = s.RAMS[-1]; W_ = float(np.linalg.norm(X[:3, :3] @ (b - a))); q_.update(mid=1, bar=float(W_ * (f + mid[1] - mid[0]) - .030), rod=float(W_ * (1 - mid[2])), bar1=float(W_ * f), m0=float(W_ * mid[0]), m1=float(W_ * mid[1])); tip = L * mid[2]; BM = (n + "_m", None, None, I)
            s.BS.append(BM); s.m("steel", lathe([(R * .70, L * mid[0]), (R * .74, L * mid[0] + .002), (R * .74, L * mid[1] - R * .7), (R * .92, L * mid[1] - R * .6), (R * .92, L * mid[1]), (R * .60, L * mid[1] + R * .2)], 28), M); s.BS.pop()
        def on_(b_, mat, vf, M2=None): s.BS.append(b_); s.m(mat, vf, M if M2 is None else M @ M2); s.BS.pop()
        if LOW >= 0:
            on_(BA, m, lathe([(R * .98, 0 if LOW else R * .6), (R * 1.06, R * .9), (R * 1.04, h), (R * .7, h + R * .3)], 30)); on_(BB_, "chrome", lathe([(R * .56, tip), (R * .56, L)], 24))
            if LOW == 0: [(s.__setattr__("mk", int(pin > 0)), on_(q, "steel" if pin else "dark", lathe([(R * .98, -R * .55), (R * .98, R * .55)], 24), T(0, 0, z) @ RZ(pin) @ RY(90)), s.__setattr__("mk", 0)) for q, z in ((BA, 0), (BB_, L))]
            return
        s.mk = int(pin > 0)
        for q, z in ((BA, 0), (BB_, L)):
            on_(q, "steel" if pin else "dark", lathe([(R * .92, -R * .62), (R * .98, -R * .5), (R * .98, R * .5), (R * .92, R * .62)], 24), T(0, 0, z) @ RZ(pin) @ RY(90))
            if not pin: on_(q, "steel", lathe([(R * .46, -R * 1.25), (R * .5, -R * 1.2), (R * .5, R * 1.2), (R * .46, R * 1.25)], 16), T(0, 0, z) @ RY(90)); [on_(q, "steel", lathe([(R * .72, 0), (R * .72, R * .14)], 6), T(g * R * .95, 0, z) @ RY(90 * g)) for g in (-1, 1)]
        s.mk = 0
        on_(BA, m, lathe([(R * .7, R * .5), (R * .96, R * .75), (R, R * .9), (R, h - R * .7), (R * .97, h - R * .6)], 30)); on_(BA, "dark", lathe([(R * 1.03, R * 1.05), (R * 1.09, R * 1.15), (R * 1.09, R * 1.55), (R * 1.03, R * 1.65)], 30)); on_(BA, "dark", lathe([(R * 1.02, h - R * .8), (R * 1.16, h - R * .7), (R * 1.16, h - R * .15), (R * 1.02, h), (R * .8, h + R * .12), (R * .72, h + R * .3)], 8)); on_(BB_, "chrome", lathe([(R * .46, tip - .002), (R * .50, tip), (R * .50, L - R * 1.35), (R * .70, L - R * 1.3), (R * .70, L - R * .8)], 24))
        if hosed:
            for z in (R * 1.7, h - R * 1.5): on_(BA, "steel", lathe([(R * .30, 0), (R * .30, R * .3), (R * .22, R * .35)], 6), T(0, R * .95, z) @ RX(-90))
            on_(BA, "steel", tube(curve([(0, R * 1.2, h - R * 1.5), (0, R * 1.52, h - R * 1.9), (0, R * 1.52, h * .6), (0, R * 1.52, R * 2.4), (0, R * 1.2, R * 1.7)]), R * .13, 10))
    def bundle(s, pts, n=4, r=.0045, ties=4, seed=1):
        """전선 묶음과 묶음끈."""
        C = curve(pts, .006); U = unit(np.gradient(C, axis=0))
        if LOW >= 0: return s.m("black", tube(C, r * 2.1, 12))
        X = unit(np.cross(U, (.2, .35, .9))); Y = np.cross(U, X); g = np.random.default_rng(seed); q = np.linspace(0, 1, len(C))
        for i in range(n): a = i * 2 * np.pi / n + 1.6 * np.sin(q * 5 + i) * .5; k = r * (1.15 if n > 1 else 0) * (1 + .25 * np.sin(q * 9 + i * 2)); s.m(("black", "hose", "black", "wire")[i % 4], tube(C + (X * np.cos(a)[:, None] + Y * np.sin(a)[:, None]) * k[:, None], r, 8))
        for t in np.linspace(.12, .88, ties): i = int(t * (len(C) - 1)); s.m("dark", lathe([(r * 2.35, -r * .6), (r * 2.55, -r * .5), (r * 2.55, r * .5), (r * 2.35, r * .6)], 14), fr(C[i], U[i]))
    def plug(s, M, r=.012):
        with s.at(M): s.raw("dark", *lathe([(r * 1.5, -.002), (r * 1.5, r * .3), (r * 1.4, r * .4)], 6)); s.raw("steel", *lathe([(r, 0), (r, r * .8), (r * 1.15, r * .9), (r * 1.15, r * 1.7), (r * .95, r * 1.85), (r * .7, r * 1.9)], 20)); [s.m("steel", slab(r * .18, r * .75, r * .10, 0), RZ(a) @ T(0, -r * 1.14, r * 1.3) @ RX(90)) for a in range(0, 360, 24)]
ON = []; KEEP_ = (2, 3, 11, 22)                                                             # 남기는 표식: 어깨 부대 번호, 작은 일련번호 둘, 경고 삼각형
def on(f, o, d, up=(0, 0, 1), roll=0, sink=0.):
    """o에서 d로 본 겉면 위의 틀. 빗나가면 알리고 버린다(z = -99)."""
    p, n = ray(f, o, d)
    if p is None: print("! 겉면을 못 찾음", np.round(o, 3), np.round(d, 2), sys._getframe(1).f_code.co_name, flush=True); return T(0, 0, -99)
    ON[:] = [fr(p - n * sink, n, up) @ RZ(roll), f]; return ON[0]
def row(K, f, a, b, d, n, r=.0036, kind="cap"):
    """a에서 b까지 나사를 줄지어 박는다(d = 겉면으로 보는 방향)."""
    a, b = np.array(a, float), np.array(b, float); LOW >= 0 or [getattr(K, kind)(on(f, a + (b - a) * t, d), r) for t in ((0, 1) if n < 7 else (0, .16, 1))]
def weld(K, f, pts, d, r=.0034):
    """겉면을 따라가는 용접 줄: 비늘처럼 겹친 모양."""
    if LOW >= 0: return
    C = curve(pts, .0022); H = [ray(f, c, d)[0] for c in C[::4]]; H = [h for h in H if h is not None]
    if len(H) < 4: print("! 용접 줄이 빗나감", np.round(pts[0], 3), flush=True); return
    C = curve(H, .0016); g = np.arange(len(C)); K.m("weld", tube(C, r * .82 * (1 + .07 * np.sin(g * 1.9) + .10 * np.sin(g * .23)), 8))
def tag(K, M, w, h, k, m="steel"):
    if k not in KEEP_: return
    """나사로 붙인 얇은 명판."""
    with K.at(M): K.raw(m, *slab(w, h, .0016, .0004, .002)); K.label(T(0, 0, .0014), w * .86, h * .80, k); [K.cap(T(i * (w / 2 - .0035), 0, .0016), .0013) for i in (-1, 1)]
def bolts(K, f, pts, r=.0065, kind="cap"): [getattr(K, kind)(on(f, *q), min(r, .0055) * (.72, 1., .85)[i % 3]) for i, q in enumerate(pts) if len(pts) < 3 or (i * 5 + len(K.V)) % 5 not in (1, 3)]      # 묻힌 나사가 기본. 힘을 받는 자리만 육각 볼트

# ================= 부위 =================
UP = T(0, 0, .16)                                                                          # 상체 전체의 높이
BB = lambda *q: (tuple(q[:3]), tuple(q[3:]))
HM = T(0, 0, 1.832) @ SC(.87)                                                              # 헬멧: 어깨 사이로 내리고 조금 줄였다
def folds(P, ax, cen, wid, seed=0, k=.0050, per=.030):
    """두꺼운 천이 관절에서 접히며 생긴 고르지 않은 주름: 둘레로 길고 축으로 짧은 잡음의 골. cen에서 wid 안쪽이 가장 깊다."""
    ax = A(*unit(ax)); t = P @ ax; c = A(np.cos(seed * 2.1), np.sin(seed * 2.1), 0); q = P * f32(.34) + np.outer(t, ax) * f32(1.) + np.outer(t + 0, c) * 0; q = q + c * (P @ c)[:, None] * f32(.10); w = np.abs(wob(q, per * .95, seed)); w2 = np.abs(wob(q + f32(3.1), per * .55, seed + 5)); e = np.exp(-((t - cen) / wid) ** 2)
    n = lambda w, m: np.exp(-(w / f32(m)) ** 2); return -f32(k * 1.25) * n(w, .16) * (.35 + .65 * e) - f32(k * .55) * n(w2, .14) * (.15 + .85 * e) + f32(k * .5) * w * (.4 + .6 * e) + f32(.0022) * wob(P, .060, seed + 3)
def sleeve(prof, ax=(0, 0, 1), cen=0., wid=.07, seed=0, ey=1., seams=(.9, -2.2), per=.030, k=.0050):
    """prof = [(z, 반지름)]인 천 통. seams = 봉제선이 지나는 각."""
    zz, rr = np.array(prof, float).T; o = np.argsort(zz); zz, rr = zz[o], rr[o]
    def f(P):
        q = np.hypot(P[:, 0], P[:, 1] / ey); a = np.arctan2(P[:, 1] / ey, P[:, 0]); d = q - np.interp(P[:, 2], zz, rr).astype(f32) - folds(P, ax, cen, wid, seed, k, per)
        for t in seams: e = np.abs(np.arctan2(np.sin(a - t), np.cos(a - t))) * q; d = d + f32(.0035) * sm((.0035 - e) / .003) - f32(.0022) * sm((.0055 - np.abs(e - .010)) / .004)
        return np.maximum(d, np.maximum(zz[0] - P[:, 2], P[:, 2] - zz[-1])).astype(f32)
    return f
def quilt(P, u, v, d=.046, k=.0050):
    """마름모 누빔의 도드라짐: 박음선에서 0, 칸 가운데에서 k."""
    a, b = np.abs(np.sin(np.pi * (u + v) / d)), np.abs(np.sin(np.pi * (u - v) / d)); return f32(k) * np.sqrt(np.minimum(a, b)).astype(f32)
def ell(P, c, q): c, q = A(*c), A(*q); return (np.linalg.norm((P - c) / q, axis=1) - 1) * float(min(q))
def pelvis(P):
    """사람 골반과 엉덩이 부피(천 속옷을 입은 겉)."""
    Q = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1); d = smin(ell(Q, (0, 0, 1.045), (.150, .205, .125)), ell(Q, (-.062, .088, .965), (.112, .112, .118)), .05); d = smin(d, ell(Q, (.012, .120, .985), (.125, .105, .120)), .05); return smin(d, ell(Q, (0, 0, .915), (.100, .085, .070)), .05).astype(f32)
def helmet(K):
    """틀 원점 = 눈높이 가운데. 얼굴은 worksuit_render가 넣는다."""
    with K.at(UP @ HM), K.bn("Head"):
        h = hull([((1, 0, -.04), (.176, 0, 0)), ((.80, 0, .60), (.146, 0, .092)), ((.03, 0, 1), (0, 0, .152)), ((-.62, 0, .78), (-.095, 0, .118)), ((-1, 0, .02), (-.152, 0, 0)), ((-.86, 0, -.5), (-.135, 0, -.085)), ((0, 1, .10), (0, .138, 0)), ((0, .70, .71), (0, .104, .114)), ((.74, .67, 0), (.122, .100, 0)), ((-.72, .69, .05), (-.115, .098, 0)), ((.82, 0, -.57), (.160, 0, -.10)), ((.55, .62, .56), (.095, .082, .098))], c=.012, k=.003, R=1.3, sym=True)
        vis = [(-.2, .058), (-.2, -.022), (-.118, -.060), (-.074, -.088), (.074, -.088), (.118, -.060), (.2, -.022), (.2, .058), (.082, .070), (-.082, .070)]
        op = reg(YZ, vis, 0, lambda P: .040 - P[:, 0] + .25 * np.abs(P[:, 2] - .01)); op2 = lambda P: op(P) - .017
        low = both(half((0, 0, -1), (0, 0, -.142)))
        sh = plate(h, both(low, lambda P: -op2(P)), .012, .007, .0025, pans=[(reg(XZ, [(-.10, -.03), (-.02, -.03), (.005, .005), (.005, .055), (-.10, .055)], 0, lambda P: .05 - np.abs(P[:, 1])), .0045), (reg(XY, [(-.115, -.030), (.115, -.022), (.115, .022), (-.115, .030)], 0, lambda P: .08 - P[:, 2]), -.0055)], lines=[lambda P: np.maximum(np.abs(P[:, 0] + .040), .06 - P[:, 2]), lambda P: np.maximum(np.abs(P[:, 2] + .058), P[:, 0] + .02)], seed=3)
        K.p(sh, *BB(-.18, -.17, -.17, .21, .17, .19), "paint", h=.85)
        K.BS.append(("Visor", None, None, None)); K.frame("Visor", T(-.052, 0, .012))
        fr_ = plate(h, both(op2, lambda P: -op(P) + .000), .022, 0, 0, off=.0045, dent=0, ch=.003); K.p(fr_, *BB(-.02, -.17, -.14, .22, .17, .12), "dark", "black", h=.7)
        el_ = lambda P: ((np.abs(P[:, 0] / .171) ** 2.7 + np.abs(P[:, 1] / .131) ** 2.7) ** (1 / 2.7) - 1) * f32(.145) + (P[:, 2] - .01) ** 2 * 1.1 + .001; gl = lambda P: np.maximum(np.maximum(el_(P), -(el_(P) + .004)), op(P) - .008); K.p(gl, *BB(-.02, -.16, -.13, .20, .16, .11), "visor", h=.8, tone=.5)
        # 이마 보호대: 앞으로 튀어나온 두꺼운 판. 왼쪽이 더 길다(비대칭)
        br = plate(h, both(reg(AYZ, [(-.01, .072), (.084, .070), (.106, .078), (.104, .100), (.076, .122), (-.01, .126)]), half((-1, 0, 0), (.020, 0, 0))), .0070, 0, .002, pans=[(reg(YZ, [(-.050, .092), (.050, .092), (.040, .112), (-.040, .112)], .002), .003)], off=.0075, seed=9); K.p(br, *BB(-.06, -.17, .02, .23, .17, .20), "paint2", h=.8)
        for s in (1, -1): bolts(K, br, [((.3, s * .066, .100), (-1, 0, 0)), ((.3, s * .098, .078), (-1, -s * .2, 0))], .0042)
        K.BS.pop()
        for s in (1, -1): weld(K, sh, [(-.115, s * .062, .3), (-.03, s * .066, .3), (.045, s * .060, .3)], (0, 0, -1), .0024); row(K, sh, (-.105, s * .3, .052), (-.105, s * .3, -.028), (0, -s, 0), 4, .0026)
        with K.bn("Visor"): row(K, fr_, (.4, -.060, -.0965), (.4, .060, -.0965), (-1, 0, 0), 5, .0022); [row(K, fr_, (.045, s * .3, -.030), (.045, s * .3, .040), (0, -s, 0), 4, .0024) for s in (1, -1)]
        # 바이저 축과 옆 부품
        for s in (1, -1):
            f_ = lambda y: on(sh, (-.052, s * .3, .012), (0, -s, 0)); K.boss(f_(0), .033, .016, "paint2")
            ck = plate(h, reg(XZ, [(.150, -.075), (.118, -.066), (.050, -.072), (-.045, -.060), (-.060, -.120), (.090, -.150), (.160, -.130)], 0, lambda P, s=s: .035 - s * P[:, 1]), .012, .006, .0025, off=.012, seed=11 + s); K.p(ck, *BB(-.1, -.18, -.18, .2, .18, -.02), "paint", h=.8); K.plug(on(ck, (.075, s * .3, -.108), (0, -s, 0)), .013); bolts(K, ck, [((-.030, s * .3, -.085), (0, -s, 0)), ((.028, s * .3, -.128), (0, -s, 0))], .004)
            K.bolt(on(sh, (-.105, s * .3, -.035), (0, -s, 0)), .004)
        # 턱의 호흡 장치
        ch_ = plate(h, reg(AYZ, [(-.01, -.092), (.052, -.092), (.066, -.112), (.056, -.152), (-.01, -.152)], 0, half((-1, 0, 0), (.05, 0, 0))), .020, .006, .002, off=.014, seed=5); K.p(ch_, *BB(.03, -.09, -.18, .23, .09, -.07), "dark", h=.7); K.vent(on(ch_, (.4, 0, -.122), (-1, 0, 0)), .052, .030, 5)
        K.BS.append(("Visor", None, None, None)); K.lamp(on(sh, (.05, .4, .098), (-.1, -1, -.1)) @ T(0, 0, .022) @ RY(-84), .021); K.m("dark", slab(.040, .034, .024, .004, .006), on(sh, (.035, .4, .098), (-.1, -1, -.1)))
        M = on(sh, (.03, -.4, .100), (0, 1, -.1)); K.m("dark", slab(.070, .036, .020, .004, .006), M); K.m("black", lathe([(.011, 0), (.012, .016), (.009, .016), (.008, .006)], 20), M @ T(.034, 0, .012) @ RY(90)); K.strip(M @ T(-.014, 0, .020), .020, .004); K.BS.pop()
        K.vent(on(sh, (-.4, 0, .015), (1, 0, 0)), .090, .052, 7); K.vent(on(sh, (-.4, 0, -.050), (1, 0, 0)), .070, .026, 4); K.label(on(sh, (-.052, .3, .078), (0, -1, -.5)), .034, .017, 4)
        # 목 링과 호스
        K.m("dark", lathe([(.120, -.165), (.132, -.160), (.132, -.146), (.124, -.142), (.124, -.132)], 48), T(-.004, 0, 0) @ np.diag([1.08, 1.02, 1, 1])); K.m("steel", lathe([(.139, -.186), (.144, -.182), (.144, -.166), (.139, -.162)], 48), T(-.004, 0, 0) @ np.diag([1.06, 1.02, 1, 1]))
        with K.bn("Head", "UpperChest", ramp(2, -.185, -.265)):
          for i in range(5): K.m("rubber", lathe([(.120, -.19 - i * .016), (.128, -.195 - i * .016), (.128, -.200 - i * .016), (.120, -.205 - i * .016)], 40), T(-.004, 0, 0))
def collar(K):
    with K.at(UP), K.bn("UpperChest"):
        h = hull([((1, 0, .28), (.232, 0, 1.75)), ((.70, .71, .12), (.170, .165, 1.78)), ((0, 1, .10), (0, .232, 1.80)), ((-.70, .71, .1), (-.160, .165, 1.8)), ((-1, 0, .08), (-.225, 0, 1.82))], c=.02, k=.005, R=.9, sym=True)
        top = lambda P: P[:, 2] - (1.815 - .30 * np.clip(P[:, 0], -.12, .10) - .20 * sm((P[:, 0] - .06) / .13) * .42) ; k = both(top, half((0, 0, -1), (0, 0, 1.63)))
        c = plate(h, k, .032, .014, .004, pans=[(reg(XZ, [(-.10, 1.71), (.04, 1.71), (.06, 1.765), (-.10, 1.80)], 0, lambda P: .1 - np.abs(P[:, 1])), .005)], lines=[lambda P: np.maximum(np.abs(np.abs(P[:, 1]) - .115), P[:, 0] + .1), lambda P: np.maximum(np.abs(P[:, 0] - .105 + 0 * P[:, 1]), .05 - np.abs(P[:, 1]))], seed=21); K.p(c, *BB(-.27, -.27, 1.60, .28, .27, 1.92), "paint", h=.7)
        pad = plate(h, both(lambda P: top(P) + .016, half((0, 0, -1), (0, 0, 1.65))), .022, 0, 0, off=-.034, dent=0, lines=[lambda P: np.abs((np.arctan2(P[:, 1], P[:, 0]) * 6 / np.pi + .5) % 1 - .5) * .09]); K.p(pad, *BB(-.24, -.24, 1.62, .25, .24, 1.90), "pad", "pad")
        for s in (1, -1): bolts(K, c, [((-.02 + i * .055 - .06, s * .5, 1.69), (0, -s, 0)) for i in range(4)] + [((-.5, s * .07, 1.80), (1, 0, 0)), ((-.5, s * .07, 1.70), (1, 0, 0))], .0055); K.latch(on(c, (.137, s * .5, 1.70), (-.62, -s, 0)), .024, .044)
        [weld(K, c, [(-.13, s * .5, 1.665), (.02, s * .5, 1.665), (.12, s * .5, 1.660)], (0, -s, 0)) for s in (1, -1)]; [row(K, c, (-.12, s * .5, 1.822), (.06, s * .5, 1.772), (0, -s, 0), 6, .0030) for s in (1, -1)]
        K.strip(on(c, (-.5, 0, 1.845), (1, 0, 0)), .060, .007)
        # 목 이음: 두꺼운 잠금 링, 겹 고무, 완충재, 배관
        N_ = T(-.004, 0, 0) @ np.diag([1.05, 1.0, 1, 1]); K.m("dark", lathe([(.150, 1.655), (.206, 1.660), (.212, 1.672), (.212, 1.700), (.204, 1.712), (.186, 1.716), (.180, 1.704), (.150, 1.700)], 56), N_); K.m("steel", lathe([(.186, 1.712), (.192, 1.722), (.186, 1.730), (.176, 1.730), (.170, 1.720), (.172, 1.706)], 56), N_)
        [K.boss(N_ @ T(.190 * np.cos(a), .190 * np.sin(a), 1.712), .012, .007, "steel", 6) for a in np.radians([25, 70, 110, 155, 205, 250, 290, 335])]; [K.latch(N_ @ T(.213 * np.cos(a), .213 * np.sin(a), 1.684) @ RZ(np.degrees(a)) @ RY(90) @ RZ(90), .030, .040) for a in np.radians([48, -48, 180])]
        with K.bn("UpperChest", "Head", ramp(2, 1.700, 1.742)):
            Z_ = [(.176, 1.700)] + [(q, z) for i in range(4) for q, z in ((.180 - .0125 * i, 1.708 + .0125 * i), (.166 - .0125 * i, 1.7145 + .0125 * i))] + [(.118, 1.756), (.080, 1.756)]; K.m("rubber", lathe(Z_, 56), N_)
        for a0 in np.arange(58, 303, 27.):                                                       # 헬멧을 받치는 두툼한 완충재(옆과 뒤)
            a = np.radians(np.linspace(a0 + 1.2, a0 + 25.8, 14)); C = np.stack([-.030 + .176 * np.cos(a), .197 * np.sin(a), 1.772 - .030 * np.cos(a)], 1); K.m("pad", tube(C, np.r_[.012, .021, np.full(10, .025), .021, .012], 16)); K.m("strap", tube(C[6:8] + (C[7] - C[6]) * 0, .0262, 16))
        for s in (1, -1):                                                                        # 공기와 냉각수는 헬멧이 아니라 목 링에 물린다: 고개를 돌려도 호스가 따라 돌지 않는다
            for r_, a0, a1, z_ in ((.0125, 62, 40, 0), (.0095, 74, 56, .032)):
                def p(a, z, o): M = on(c, (.5 * np.cos(np.radians(a)), s * .5 * np.sin(np.radians(a)), z), (-np.cos(np.radians(a)), -s * np.sin(np.radians(a)), 0)); return tuple(M[:3, 3] + M[:3, 2] * o)
                K.hose([p(a0 + 18, 1.690 + z_, -.012), p(a0 + 11, 1.700 + z_, r_ + .008), p((a0 + a1) / 2, 1.700 + z_, r_ + .009), p(a1 - 4, 1.690 + z_, r_ + .008), p(a1 - 11, 1.684 + z_, -.012)], r_)
SH = (-.02, .420, 1.625); EL = (-.040, .470, 1.303); WR = (.086, .492, 1.012)      # 몸 전체 폭 1.25m: 어깨가 가장 넓고 손목으로 갈수록 모인다
BOOT = .108                                                                              # 어깨 부트 반지름(위팔 고무 .097보다 굵다)
def arm_hole(P): return np.linalg.norm(np.stack([P[:, 0] - SH[0], P[:, 2] - SH[2] - .005], 1), axis=1) - f32(.135)
CH = hull([((.74, 0, .67), (.225, 0, 1.690)), ((1, 0, .10), (.322, 0, 1.56)), ((.76, 0, -.65), (.272, 0, 1.415)), ((.80, .60, .06), (.268, .168, 1.55)), ((.60, .62, -.50), (.200, .170, 1.41)), ((.50, .50, .71), (.175, .165, 1.675)), ((.05, .36, .93), (0, .215, 1.725)), ((.10, 1, -.30), (0, .322, 1.56)), ((-.62, .77, -.16), (-.175, .258, 1.55)), ((-1, 0, .02), (-.235, 0, 1.55)), ((-.75, 0, .66), (-.205, 0, 1.70)), ((-.86, 0, -.5), (-.215, 0, 1.40))], c=.016, k=.0035, R=2.6, sym=True)
def chest(K):
    with K.at(UP), K.bn("UpperChest"):
        neck = lambda P: np.hypot(P[:, 0] / 1.06, P[:, 1]) - f32(.205); body = both(lambda P: -arm_hole(P), lambda P: -neck(P), half((0, 0, -1), (0, 0, 1.335)))
        seam = lambda P: np.abs(P[:, 0] + .015 - .10 * (P[:, 2] - 1.5))
        pec = lambda s: reg(YZ, [(s * .088, 1.475), (s * .100, 1.640), (s * .165, 1.668), (s * .262, 1.640), (s * .275, 1.560), (s * .235, 1.468), (s * .150, 1.448)][::s], .004, half((-1, 0, 0), (.02, 0, 0)))
        base = plate(CH, both(body, half((-1, 0, 0), (-.012, 0, 0))), .022, .013, .004, pans=[(reg(AYZ, [(-.01, 1.36), (.074, 1.36), (.082, 1.44), (.076, 1.600), (.058, 1.650), (-.01, 1.650)], .004), .010, .006), (reg(AYZ, [(.120, 1.355), (.205, 1.375), (.215, 1.425), (.140, 1.425)], .003), .007)], lines=[lambda P: np.maximum(np.abs(P[:, 2] - 1.437), .09 - np.abs(P[:, 1]))], seed=31); K.p(base, *BB(-.05, -.35, 1.30, .34, .35, 1.78), "paint")
        # 두 겹째: 가슴 좌우의 두꺼운 판(왼쪽에는 공구 레일, 오른쪽에는 작업등)
        for s in (1, -1):
            q = plate(CH, both(pec(s), lambda P: -neck(P) + .014, lambda P: -arm_hole(P) + .012), .020, .010, .0035, off=.021, pans=[(reg(YZ, [(s * .120, 1.500), (s * .128, 1.560), (s * .240, 1.560), (s * .222, 1.500)][::s], .002), .006)] if s > 0 else [], lines=[lambda P: np.maximum(np.abs(P[:, 2] - 1.600), -9 + 0 * P[:, 0])] if s < 0 else [], seed=40 + s); K.p(q, *BB(.0, -.33, 1.42, .36, .33, 1.72), "paint")
            bolts(K, q, [((.6, s * .112, 1.626), (-1, 0, -.1)), ((.6, s * .246, 1.622), (-1, 0, -.1)), ((.6, s * .158, 1.466), (-1, 0, 0)), ((.6, s * .238, 1.500), (-1, 0, 0))], .0070)
            if s > 0: K.rail(on(q, (.6, .180, 1.530), (-1, 0, 0)) @ RZ(90) @ T(0, 0, -.002), .100, .024); K.label(on(q, (.6, .185, 1.606), (-1, 0, 0)), .058, .029, 3)
            else:
                M = on(q, (.6, -.178, 1.535), (-1, 0, 0)); K.m("dark", slab(.116, .060, .018, .004, .010), M); [K.lamp(M @ T(x, 0, .020), .0225) for x in (-.027, .027)]; K.label(on(q, (.6, -.185, 1.622), (-1, 0, 0)), .044, .022, 1)
        # 가운데 작업 덮개: 경첩 둘, 걸쇠 둘, 상태 표시
        c = plate(CH, reg(AYZ, [(-.01, 1.470), (.062, 1.470), (.070, 1.500), (.064, 1.612), (.050, 1.640), (-.01, 1.640)], .002), .022, .009, .003, off=.010, pans=[(reg(YZ, [(-.036, 1.560), (.036, 1.560), (.036, 1.606), (-.036, 1.606)], .001), .005, .002)], seed=50); K.p(c, *BB(.1, -.10, 1.44, .36, .10, 1.67), "paint2", h=.8); M = on(c, (.6, 0, 1.583), (-1, 0, 0)); K.m("black", slab(.066, .040, .0012, 0), M); [K.m("cyan" if i < 5 else "black", slab(.0065, .022, .002, .0005), M @ T(-.024 + i * .0080, .004, 0)) for i in range(7)]; K.m("steel", slab(.058, .0025, .0022, 0), M @ T(0, -.013, 0)); [K.latch(on(c, (.6, s * .036, 1.500), (-1, 0, 0)), .024, .042) for s in (1, -1)]; bolts(K, c, [((.6, s * .048, 1.548), (-1, 0, 0)) for s in (1, -1)], .0045, "cap")
        b = plate(CH, reg(AYZ, [(-.01, 1.345), (.060, 1.345), (.070, 1.385), (.066, 1.448), (-.01, 1.448)], .002), .022, .008, .003, off=.006, seed=52); K.p(b, *BB(.1, -.10, 1.32, .34, .10, 1.47), "dark", h=.8); K.vent(on(b, (.6, 0, 1.398), (-1, 0, 0)), .088, .060, 7); K.ring(on(base, (.6, .172, 1.392), (-1, -.3, .2), roll=0), .019, .0055)
        K.hose([(.262, -.125, 1.405), (.318, -.150, 1.400), (.300, -.215, 1.395), (.205, -.268, 1.375), (.09, -.300, 1.35)], .0100, clamp=(.35, .7)); K.hatch(on(base, (.6, -.178, 1.398), (-1, .3, .2)) @ T(0, -.004, 0), .045, .034, lab=16)
        for s in (1, -1):
            row(K, base, (.6, s * .088, 1.346), (.6, s * .215, 1.346), (-1, 0, 0), 6, .0034); weld(K, base, [(.6, s * .108, 1.690), (.6, s * .190, 1.690), (.6, s * .245, 1.680)], (-1, 0, -.25)); row(K, base, (.6, s * .083, 1.470), (.6, s * .092, 1.640), (-1, 0, 0), 6, .0028)
            K.vent(on(base, (.10, s * .6, 1.465), (-.2, -s, 0)), .040, .030, 4)
        tag(K, on(base, (.6, .228, 1.398), (-1, -.4, .3)), .040, .020, 30); K.plug(on(base, (.6, -.226, 1.395), (-1, .4, .2)), .010); tag(K, on(c, (.6, 0, 1.630), (-1, 0, -.3)), .046, .013, 14)
        # 등판과 옆 이음
        bk = plate(CH, both(body, half((1, 0, 0), (-.026, 0, 0))), .022, .013, .004, lines=[lambda P: np.maximum(np.abs(np.abs(P[:, 1]) - .19), 0 * P[:, 0])], seed=33); K.p(bk, *BB(-.30, -.35, 1.30, .02, .35, 1.78), "paint")
        for s in (1, -1): [K.latch(on(base, (.02, s * .6, z), (0, -s, 0)), .030, .044) for z in (1.395, 1.445)]; [K.bolt(on(base, (x, s * .6, z), (0, -s, 0)), .0055) for x, z in ((.060, 1.40), (.10, 1.44), (.13, 1.40))]
def yoke(K):
    """승모근 자리: 가슴 틀에서 어깨 축까지 잇는 받침대, 회전 고리, 유압 한 쌍, 덮는 판."""
    for s in (1, -1):
        with K.at(UP @ (np.eye(4) if s > 0 else FL)):
            with K.bn("UpperChest"):
                c = T(SH[0], 0, SH[2]) @ RX(-90); K.m("paint2", lathe([(.060, .235), (.128, .240), (.128, .282), (.118, .288), (.118, .306), (.108, .312), (.060, .312)], 56), c); K.m("steel", lathe([(.1205, .288), (.1245, .291), (.1245, .302), (.1205, .305)], 56), c)
                [K.bolt(c @ RZ(a) @ T(.119, 0, .2895) @ T(0, 0, 0), .0050) for a in (20, 65, 110, 155, 200, 245, 290, 335)]
                K.m("steel", lathe([(.070, .306), (.082, .310), (.082, .324), (.072, .328), (.072, .350), (.086, .354), (.086, .370), (.070, .374), (.070, .420)], 48), c); [K.m("dark", slab(.010, .024, .008, .001), c @ RZ(a) @ T(.072, 0, .339) @ RY(90) @ RZ(90)) for a in range(0, 360, 30)]      # 어깨 회전축(지름 12~14cm)과 물림 이
                # 목 옆에서 어깨 축 위로 내려가는 두꺼운 받침대
                for x, w in ((.054, .056), (-.110, .060)):
                    K.m("dark", prism([(.205, 1.690), (.262, 1.640), (.330, 1.668), (.352, 1.712), (.346, 1.744), (.300, 1.756), (.215, 1.778)], w, .004), T(x + w / 2, 0, 0) @ np.array([[0, 0, -1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.]]))
                    K.m("steel", lathe([(.0140, -.004), (.0140, w + .004), (.0100, w + .008)], 20), T(x - w / 2, .334, 1.722) @ RY(90))
                h = hull([((0, .30, .95), (0, .270, 1.782)), ((0, .80, .60), (0, .340, 1.752)), ((1, 0, .25), (.098, .27, 1.76)), ((-1, 0, .25), (-.150, .27, 1.76)), ((.6, .5, .6), (.076, .325, 1.755)), ((-.6, .5, .6), (-.126, .325, 1.755))], .010, .003, 2.0)
                q = plate(h, both(reg(XY, [(-.140, .212), (.050, .206), (.092, .232), (.088, .318), (.060, .346), (-.110, .346), (-.142, .318)], .002), half((0, 0, -1), (0, 0, 1.728))), .014, .0, .003, seed=301, lines=[lambda P: np.maximum(np.abs(P[:, 0] + .030), .24 - P[:, 1])]); K.p(q, *BB(-.17, .19, 1.70, .12, .37, 1.82), "paint"); bolts(K, q, [((x, y, 2.), (0, 0, -1)) for x, y in ((-.118, .235), (.070, .245), (-.095, .325))], .005)
                K.bundle([(-.150, .205, 1.700), (-.172, .262, 1.735), (-.160, .330, 1.690), (-.110, .355, 1.630)], 4)
            D = "_L" if s > 0 else "_R"
            with K.bn("UpperChest", "Shoulder" + D, lambda P: f32(.40) * ramp(1, .302, .362)(P)):                      # 어깨 부트(몸통 쪽): 회전축을 통째로 감싸는 굵은 겹주름 고무. 팔 쪽 고무 볼을 컵처럼 문다
                c = T(SH[0], 0, SH[2]) @ RX(-90); zz = np.linspace(.284, .372, 89); K.m("rubber", lathe([(.080, .284)] + [(BOOT + .004 + .0062 * np.cos((z - .284) / .0176 * 2 * np.pi), z) for z in zz] + [(BOOT - .012, .378), (.080, .378)], 72), c)
                K.m("dark", lathe([(.100, .270), (.133, .272), (.133, .292), (.124, .296), (.100, .296)], 64), c); K.m("steel", slab(.030, .024, .012, .002, .003), c @ RZ(90) @ T(.134, 0, .282) @ RY(90)); [K.bolt(c @ RZ(a) @ T(.133, 0, .282) @ RY(90), .0045) for a in range(0, 360, 45)]      # 조임 고리와 죔쇠
            K.ram((.134, .200, 1.560), (.096, .348, 1.690), .0300, .60, "paint2", (1, 0, 0), to=("UpperChest", "Pauldron" + D), hosed=False, mid=(.10, .69, .28)); K.ram((-.176, .205, 1.560), (-.160, .348, 1.696), .0280, .57, "paint2", (1, 0, 0), to=("UpperChest", "Pauldron" + D), hosed=False, rod=.73)
            for (a, b, R_) in (((.134, .200, 1.560), (.096, .348, 1.690), .030), ((-.176, .205, 1.560), (-.160, .348, 1.696), .028)):      # 양 끝 받침쇠: 두 귀가 눈을 물고 굵은 핀이 지난다
                a, b = np.array(a), np.array(b); u_ = unit(b - a)
                for p, b_, g_ in ((a, "UpperChest", -1), (b, "Pauldron" + D, 1), (a + (b - a) * .475, "UpperChest", -1)):
                    mid_ = p is not a and g_ < 0; Q_ = R_ * 1.42 if mid_ else R_
                    M = fr(p, u_ * g_, (1, 0, 0))
                    with K.bn(b_), K.at(M):
                        e_ = Q_ * .66 if not mid_ else R_ * 1.13; [K.m("paint2", prism([(-R_ * .80, -R_ * .8), (R_ * .80, -R_ * .8), (R_ * 1.15, R_ * 2.0), (-R_ * 1.15, R_ * 2.0)], .009, .0015), T(0, q, 0) @ RX(90)) for q in (e_ + .0095, -e_)]
                        if not mid_: K.m("dark", slab(R_ * 2.9, R_ * 2.5, .012, .002, .005), T(0, 0, R_ * 1.75))
                        K.m("steel", tube(np.array([(0, -e_ - .017, 0), (0, e_ + .017, 0)]), R_ * .40, 18)) if not mid_ else K.m("dark", lathe([(R_ * 1.02, -R_ * .42), (R_ * 1.14, -R_ * .38), (R_ * 1.14, R_ * .38), (R_ * 1.02, R_ * .42)], 32)); [K.m("steel", lathe([(R_ * .66, 0), (R_ * .66, .006), (R_ * .52, .009), (R_ * .22, .009), (R_ * .20, .005)], 6 if mid_ else 24), T(0, q * (e_ + .0095), 0) @ RX(-90 * q)) for q in (1, -1)]
def core(K):
    yoke(K)
    """몸통 속: 천과 고무로 덮인 배와 허리(사람 부피), 그 위의 배 판, 옆구리 판, 등뼈 판, 허리 뒤 실린더 한 쌍."""
    with K.at(UP), K.bn("Hips", "UpperChest", ramp(2, 1.09, 1.42)):
        t = sleeve([(1.06, .150), (1.12, .150), (1.20, .146), (1.32, .160), (1.44, .188), (1.60, .195)], cen=1.21, wid=.10, seed=2, ey=1.26, seams=(.62, -.62, 2.5, -2.5), per=.036, k=.0065); K.p(t, *BB(-.24, -.29, 1.05, .24, .29, 1.61), "cloth")
        for s in (1, -1): K.hose([(-.10, s * .195, 1.10), (-.125, s * .215, 1.20), (-.115, s * .225, 1.32), (-.10, s * .222, 1.42)], .0125, clamp=(.3, .7))
    with K.at(UP):
        for s in (1, -1):
            K.ram((-.158, s * .150, 1.082), (-.262, s * .150, 1.285), .0300, .55, "paint2", (0, 1, 0), to=("Hips", "UpperChest"), hosed=False, rod=.81); a_, b_ = np.array((-.158, s * .150, 1.082)), np.array((-.262, s * .150, 1.285)); K.BS.append((K.RAMS[-1]["n"] + "_a", K.RAMS[-1]["n"] + "_b", (lambda P, a_=a_, u_=unit(b_ - a_): sm(((P - a_) @ u_ - .128) / .070)), np.linalg.inv(K.X[-1]))); K.m("rubber", tube(np.array([a_ + (b_ - a_) * t for t in np.linspace(.55, .92, 33)]), [.0265 + .0032 * np.cos(i * np.pi / 2) for i in range(33)], 28)); K.BS.pop()
            with K.bn("Hips"): K.m("dark", slab(.066, .060, .022, .003, .008), T(-.158, s * .150, 1.062)); K.m("dark", prism([(-.030, -.012), (.030, -.012), (.024, .040), (-.024, .040)], .012, .002), T(-.158, s * .150 + .036, 1.075) @ RX(90))
        for s in (1, -1):
            for j, (z0, z1) in enumerate(((1.268, 1.338), (1.150, 1.258))):                        # 옆구리의 겹친 판
                g = hull([((0, 1, -.10), (0, .237 - .018 * j, z0)), ((.72, .69, 0), (.110, .194 - .016 * j, z0)), ((-.72, .69, 0), (-.102, .194 - .016 * j, z0))], .012, .003, 1.5); q = plate(g, reg(XZ, [(-.080, z0), (.080, z0), (.112, z0 + .03), (.100, z1), (-.070, z1), (-.095, z0 + .03)], .002, lambda P: .1 - P[:, 1]), .013, .011, .004, seed=40 + j)
                with K.at(np.eye(4) if s > 0 else FL), K.bn("Spine" if j else "Chest"): K.p(q, *BB(-.14, .1, z0 - .02, .15, .28, z1 + .02), "paint2" if j else "paint"); bolts(K, q, [((x, .5, (z0 + z1) / 2), (0, -1, 0)) for x in (-.060, .066)], .0060)
        for i, z in enumerate((1.302, 1.237, 1.172)):                                               # 등뼈 판
            g = hull([((-1, 0, .15), (-.180, 0, z)), ((-.76, .65, 0), (-.152, .066, z))], .010, .003, 1.5, True); q = plate(g, reg(AYZ, [(-.01, z - .029), (.060, z - .029), (.084, z - .008), (.084, z + .029), (-.01, z + .029)], .002, lambda P: P[:, 0] + .05), .022, .010, .004, seed=55 + i)
            with K.bn(("Chest", "Chest", "Spine")[i]): K.p(q, *BB(-.25, -.12, z - .07, 0, .12, z + .07), "paint2" if i % 2 else "paint"); bolts(K, q, [((-.5, s * .060, z + .012), (1, 0, 0)) for s in (1, -1)], .0060)
        g = hull([((1, 0, .02), (.198, 0, 1.26)), ((.86, .50, .02), (.181, .075, 1.26)), ((.62, .78, .01), (.134, .156, 1.26)), ((.10, 1, 0), (.02, .194, 1.26))], .010, .003, 2.5, True)
        for i, (z0, z1) in enumerate(((1.288, 1.352), (1.212, 1.326), (1.134, 1.250))):              # 배: 옆구리까지 두르는 가로 판 셋. 위 판이 아래 판을 3.6cm 덮고 미끄러진다
            w = (.168, .160, .150)[i]; q = plate(g, reg(AYZ, [(-.01, z0), (w - .030, z0), (w, z0 + .022), (w, z1), (-.01, z1)], .002, lambda P: .02 - P[:, 0]), .009, 0, .003, off=-.0125 * i, dent=.0005, seed=60 + i)
            with K.bn(("Chest", "Spine", "Hips")[i]): K.p(q, *BB(.02, -.18, z0 - .02, .27, .18, z1 + .02), ("paint", "paint2", "paint")[i]); i < 2 and [K.cap(on(q, (.5, k * (w - .024), z0 + .040), (-1, 0, 0)), .0048) for k in (1, -1)]
def pauldron(K, s):
    """어깨: 속 틀, 각진 큰 판, 위 덮개, 아래 덧판. 틀 원점 = 어깨 축, 바깥 +Y."""
    h = hull([((0, .20, 1), (0, -.02, .222)), ((0, .66, .75), (0, .128, .172)), ((0, .93, .36), (0, .196, .085)), ((0, 1, -.02), (0, .226, 0)), ((0, .96, -.28), (0, .232, -.06)), ((1, .06, .08), (.186, 0, .03)), ((.66, .20, .72), (.128, 0, .166)), ((.60, .78, .16), (.132, .164, .03)), ((-1, .06, .08), (-.192, 0, .03)), ((-.66, .20, .72), (-.134, 0, .166)), ((-.60, .78, .16), (-.138, .164, .03)), ((.50, .62, .60), (.108, .124, .140)), ((-.50, .62, .60), (-.114, .124, .140))], c=.012, k=.003, R=3.0)
    inn = lambda P: -(P[:, 1] + .066 + .06 * np.clip(P[:, 2], -.1, .3)); hol = lambda P: .070 - np.maximum(np.maximum(np.abs(P[:, 0]), P[:, 1]), P[:, 2]); zz = lambda a, b, k=.28: lambda P: np.maximum(P[:, 2] - b, a + k * np.clip(np.abs(P[:, 0]) - .06, 0, 1) - P[:, 2])
    def edge(k, off, d, w=.009): return lambda P: np.maximum(np.maximum(h(P) - f32(off) + .007, -(h(P) - f32(off) + f32(d))), np.maximum(k(P) + .0012, -(k(P) + f32(w))))       # 판 끝을 안으로 접은 벽
    K.p(edge(both(zz(-.022, 9), inn), 0, .040), *BB(-.24, -.12, -.10, .24, .28, .27), "paint"); K.p(edge(both(zz(-.145, .012, .55), inn), -.024, .034), *BB(-.24, -.12, -.20, .24, .28, .06), "paint")
    lin_ = lambda P: np.maximum(np.maximum(h(P) + .030, np.abs(P[:, 1] + .034) - f32(.0055)), np.maximum(.052 - P[:, 2], .100 - np.hypot(P[:, 0], P[:, 2]))); K.p(lin_, *BB(-.24, -.05, .04, .24, -.02, .26), "paint2"); [K.bolt(T(x, -.040, z) @ RX(90), .0050) for x, z in ((-.105, .075), (.100, .075), (-.055, .140), (.055, .140))]      # 어깨판 안감: 축이 지나는 구멍만 남기고 속을 가린다
    ribs = lambda P: np.maximum(np.maximum(np.minimum(np.abs(np.abs(P[:, 0]) - .072), np.abs(P[:, 2] - .085)) - f32(.0055), np.maximum(h(P) + .022, -(h(P) + .046))), np.maximum(inn(P) + .006, .000 - P[:, 2])); K.p(ribs, *BB(-.24, -.12, -.02, .24, .28, .27), "dark")
    m = plate(h, both(zz(-.022, 9), inn, hol), .026, .015, .005, pans=[(reg(XZ, [(-.090, .020), (.060, .020), (.098, .060), (.080, .112), (-.080, .112), (-.108, .060)], .003, half((0, -1, 0), (0, .10, 0))), .007, .007)], lines=[lambda P: np.maximum(np.abs(P[:, 0] + .118), .10 - P[:, 1])], seed=70 + s); K.p(m, *BB(-.24, -.12, -.10, .24, .28, .27), "paint")
    m2 = plate(h, both(zz(-.145, .012, .55), inn, hol), .022, .013, .0045, off=-.024, lines=[lambda P: np.maximum(np.abs(np.abs(P[:, 0]) - .060), .1 - P[:, 1])], seed=75 + s); K.p(m2, *BB(-.24, -.12, -.20, .24, .28, .06), "paint")
    c = plate(h, both(reg(XY, [(-.088, -.040), (.096, -.040), (.108, -.010), (.108, .058), (.070, .112), (-.074, .112), (-.108, .058), (-.108, -.010)], .002), half((0, 0, -1), (0, 0, .07))), .020, .012, .0045, off=.020, dent=.0003, seed=80 + s, pans=[(reg(XY, [(-.030, -.012), (.070, -.012), (.070, .034), (-.030, .034)], .002), .005)] if s < 0 else []); K.p(c, *BB(-.18, -.09, .05, .18, .24, .28), "paint2" if s > 0 else "paint")
    bolts(K, c, [((x, y, .5), (0, 0, -1)) for x in (-.086, .086) for y in (-.012, .050)], .0072)
    D_ = K.BS[-1][0][-2:]; fol = lambda P: f32(.62) * sm((-.085 - P[:, 2]) / .085)              # 아래로 갈수록 위팔을 따라간다
    with K.bn("Pauldron" + D_, "UpperArm" + D_, fol):
        kb = plate(h, both(reg(XZ, [(-.112, -.226), (.076, -.222), (.112, -.176), (.112, -.092), (-.118, -.092), (-.118, -.215)], .003), half((0, -1, 0), (0, .05, 0))), .009, .006, .002, off=-.056, seed=95 + s); K.p(lambda P: kb(P) - f32(.0018) * np.sin(P[:, 2] * 420).astype(f32), *BB(-.16, .02, -.24, .16, .20, -.08), "rubber", h=.8)      # 틈 뒤를 막는 주름 받침
    with K.bn("Pauldron" + D_, "UpperArm" + D_, lambda P: np.full(len(P), .62, f32)):
        k = plate(h, both(reg(XZ, [(-.070, -.222), (.040, -.216), (.104, -.168), (.128, -.130), (-.140, -.130), (-.140, -.205)], .003), half((0, -1, 0), (0, .06, 0))), .018, .012, .004, off=-.040, seed=90 + s); K.p(k, *BB(-.18, .03, -.29, .18, .22, -.10), "paint2" if s < 0 else "paint"); [K.m("dark", slab(.034, .085, .010, .002, .004), on(k, (x, .5, -.160), (0, -1, 0)) @ T(0, .022, -.030)) for x in (-.075, .075)]; bolts(K, k, [((x, .5, -.185), (0, -1, 0)) for x in (-.098, .060)], .006)
    with K.bn("Pauldron" + D_, "UpperArm" + D_, fol):
        for x in (-.078, .092): K.m("dark", prism([(.100, -.085), (.160, -.085), (.142, -.140), (.122, -.200), (.102, -.200), (.098, -.140)][::-1], .016, .003), T(x, 0, 0) @ np.array([[0, 0, -1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.]])); K.m("steel", tube(np.array([(x - .022, .120, -.140), (x + .006, .120, -.140)]), .0075, 14))      # 맨 아래 판을 위판에 매다는 받침대와 핀
    bolts(K, m2, [((x, .5, -.085), (0, -1, 0)) for x in (-.100, 0, .100)], .0065); [K.boss(on(m, (x, .5, .000), (0, -1, 0)), .011, .004, "dark", 4) for x in (-.110,)]
    for g in (1, -1): row(K, m, (g * .5, -.030, .022), (g * .5, .150, .022), (-g, 0, 0), 6, .0036)
    row(K, m2, (-.060, .5, -.126), (.060, .5, -.126), (0, -1, 0), 8, .0032); K.vent(on(m, (-.4, .055, .065), (1, 0, 0)), .080, .050, 6); K.hatch(on(m2, (-.4, .050, -.065), (1, 0, 0)), .060, .044, "paint2")
    if s > 0: K.hatch(on(m, (.4, .060, .072), (-1, 0, 0)), .086, .056, "paint2", .007, .012, 13); K.plug(on(m, (.4, -.012, .060), (-1, 0, 0)), .012); K.hose([(.205, -.012, .060), (.232, -.020, .035), (.215, -.050, -.02), (.150, -.085, -.05)], .0065)
    # 속 틀과 어깨 축
    K.m("dark", lathe([(.080, -.10), (.098, -.095), (.098, -.04), (.090, -.035), (.090, .02), (.076, .03)], 40), RX(-90)); K.m("steel", lathe([(.100, -.075), (.104, -.072), (.104, -.058), (.100, -.055)], 40), RX(-90)); K.m("dark", slab(.055, .10, .030, .004, .008), T(0, .005, .140) @ RX(90) @ RX(90) @ T(0, 0, -.015)); [K.m("dark", slab(.030, .16, .020, .003, .005), T(x, .080, .06) @ RX(65)) for x in (-.05, .05)]
    K.bundle([(-.080, -.10, .05), (-.125, -.05, .06), (-.125, .02, 0), (-.085, .045, -.09)], 5)
    if s > 0:
        K.ring(on(c, (.010, .060, .5), (0, 0, -1), (1, 0, 0)), .027, .0085); K.label(on(m, (-.005, .5, .066), (0, -1, 0)), .110, .055, 2)
    else:
        M = on(c, (.020, .011, .5), (0, 0, -1), (0, 1, 0)); K.m("dark", slab(.090, .038, .012, .002, .004), M); K.strip(M @ T(-.012, 0, .012), .050, .009, "lampw"); L = on(m, (.4, .070, .075), (-1, 0, -.05)); K.m("dark", slab(.080, .062, .016, .003, .008), L); K.lamp(L @ T(0, 0, .020), .030); K.rail(on(m, (-.010, .5, .066), (0, -1, 0)) @ RZ(90), .130, .028); K.label(on(m2, (.030, .5, -.045), (0, -1, 0)), .050, .025, 15)
ELR = .0985                                                                               # 팔꿈치 주름 볼의 반지름
lathe_ = _lathe if LOW >= 0 else lathe
def upper(K, s, L):
    """위팔: 가운데 뼈대, 앞뒤 유압, 바깥 판. 틀 -Z = 팔꿈치 쪽."""
    D = K.BS[-1][0][-2:]; I = np.linalg.inv(K.X[-1]); up_ = sleeve([(.03, .104), (-.08, .103), (-L * .43, .090), (-L * .51, .085), (-L * .54, .072)], cen=-.10, wid=.08, seed=4, seams=(), k=.0012); ba = np.radians(np.linspace(38, 152, 115)); K.m("rubber", lathe([((BOOT + .002 + .0050 * np.cos((t - ba[0]) / np.radians(9.5) * 2 * np.pi)) * np.sin(t), (BOOT + .002 + .0050 * np.cos((t - ba[0]) / np.radians(9.5) * 2 * np.pi)) * np.cos(t)) for t in ba], 72)); K.m("strap", lathe([(.080, -.098), (.1085, -.100), (.1095, -.108), (.1085, -.120), (.080, -.122)], 56));      # 어깨 부트(팔 쪽): 관절 중심의 고무 볼. 어느 쪽으로 들어도 굵기가 그대로다
    K.p(lambda P: up_(P) - quilt(P, np.arctan2(P[:, 1], P[:, 0]) * .0878, P[:, 2]), *BB(-.12, -.12, -L * .535, .12, .12, .04), "quilt")
    with K.new():                                                                            # 팔꿈치: 어깨 부트처럼 관절 중심의 주름 볼. 위팔에 통째로 붙어 있어 아무리 굽혀도 찢기거나 겹치지 않고, 아래팔 입구의 고무 칼라가 그 위를 미끄러진다
        t = np.linspace(0, 1, 40 if LOW == 0 else 21 if LOW > 0 else 260); zb = -L + ELR * np.sin(np.radians(38)); s_ = np.r_[0, np.cumsum([-L * .50 - zb, ELR * np.radians(38 + 68)])]; q = t * s_[2]; an = np.radians(38) - (q - s_[1]) / ELR; nk = q < s_[1]; w_ = np.cos(q / s_[2] * 2 * np.pi * (20 if LOW < 1 else 10) * .975); am = np.where(nk, .0046, .0034) * sm(q / .01); r_ = np.where(nk, .0765 + (ELR * np.cos(np.radians(38)) - .0765) * sm(q / s_[1]), ELR * np.cos(an)); z_ = np.where(nk, -L * .50 - q, -L + ELR * np.sin(an)); nr, nz = np.where(nk, 1, np.cos(an)), np.where(nk, 0, np.sin(an)); K.m("rubber", lathe_([(a + n * w, b + m * w) for a, b, n, m, w in zip(r_, z_, nr, nz, am * w_)][::-1], {-1: 96, 0: 26, 1: 14, 2: 9}[LOW]))
    K.m("strap", lathe([(.080, -L * .50), (.0965, -L * .505), (.0975, -L * .53), (.0965, -L * .565), (.080, -L * .57)], 48))      # 팔꿈치: 발목과 같은 굵은 주름 고무가 아래팔 입구까지 채운다. 누빔과 만나는 자리는 띠로 덮는다
def fore(K, s, L):
    """아래팔: 팔꿈치 축, 벌어진 두꺼운 통, 덧판, 손목 링."""
    K.m("dark", lathe([(.052, -.098), (.066, -.094), (.066, -.030), (.060, -.026), (.060, .026), (.066, .030), (.066, .094), (.052, .098)], 40), RX(-90)); K.m("steel", lathe([(.0665, .040), (.0700, .044), (.0700, .052), (.0665, .056)], 40), RX(-90)); K.boss(T(0, .094, 0) @ RX(-90), .050, .016, "paint2", 8); K.boss(T(0, -.094, 0) @ RX(90), .046, .012, "paint2", 8); [K.m("dark", slab(.016, .058, .012, .002, .003), RY(a) @ T(.066, .062, 0) @ RY(90)) for a in range(-60, 211, 45)]      # 팔꿈치 회전 구동부
    h = hull([((0, 1, .05), (0, .112, -.10)), ((0, -1, .05), (0, -.108, -.10)), ((1, 0, .06), (.118, 0, -.10)), ((-1, 0, .03), (-.121, 0, -.10)), ((.71, .71, .1), (.084, .080, -.10)), ((-.71, .71, .1), (-.086, .080, -.1)), ((.71, -.71, .1), (.082, -.076, -.1)), ((-.71, -.71, .1), (-.084, -.076, -.1))] + [((np.cos(a), np.sin(a), -.62), (.124 * np.cos(a), .118 * np.sin(a), -L + .098)) for a in np.arange(8) * np.pi / 4], .012, .003, 2.5)
    open_ = lambda P: P[:, 2] - (-.030 - .62 * (P[:, 0] + .02)) * 1.0 ; ends = both(lambda P: np.maximum(open_(P), P[:, 2] + .040), half((0, 0, -1), (0, 0, -L + .035)), lambda P: f32(.074) - np.hypot(P[:, 0], P[:, 2]))
    m = plate(h, ends, .018, .012, .004, pans=[(reg(XZ, [(-.058, -.245), (.058, -.245), (.070, -.120), (-.070, -.120)], .003, lambda P: .05 - P[:, 1]), .006)], lines=[lambda P: np.maximum(np.abs(P[:, 1] + .02), .0 - P[:, 0]), lambda P: np.abs(P[:, 2] + L - .075)], seed=110 + s); K.p(m, *BB(-.16, -.15, -L, .16, .15, .08), "paint")
    with K.new():                                                                            # 입구의 고무 칼라: 껍데기 가장자리를 감싸 넘고, 두 겹으로 접혀 내려가 입술이 팔꿈치 볼에 닿는다
        a = np.arange({-1: 128, 0: 40, 1: 18, 2: 10}[LOW]) * 2 * np.pi / {-1: 128, 0: 40, 1: 18, 2: 10}[LOW]; E, u = rim(h, lambda P: np.minimum(-.040, -.030 - .62 * (P[:, 0] + .02)), a); bk = sm((-E[:, 0] - .035) / .02) * sm((.092 - np.abs(E[:, 1])) / .012); sd = sm((.066 - np.abs(E[:, 0])) / .02); E = E - u * (.007 * bk)[:, None]; E[:, 1] = np.where(sd > 0, np.sign(E[:, 1]) * np.minimum(np.abs(E[:, 1]), .112 - .012 * sd), E[:, 1])
        al = np.radians(20 + 34 * np.clip(np.cos(a), 0, 1) ** 1.2); R_ = ELR + .0036; k3 = np.array((1 / 1.03, 1 / 1.02, 1)); lp = lambda d, r: np.stack([(R_ + r) * np.cos(al + d) * u[:, 0], (R_ + r) * np.cos(al + d) * u[:, 1], -(R_ + r) * np.sin(al + d)], 1) * k3; z1 = np.array((0, 0, 1.)); O_ = lambda o, z: E + u * o + z1 * z; v0, v1 = O_(-.024, -.007), lp(-.02, .012); mx = lambda t, z: v0 + (v1 - v0) * t + z1 * z
        Q = [O_(-.006, -.0195), O_(.0072, -.0175), O_(.0096, -.0135), O_(.0096, -.002), O_(.0062, .0060), O_(-.002, .0098), O_(-.012, .0086), O_(-.020, .0014), v0, mx(.16, .0050), mx(.34, .0085), mx(.52, .0040), mx(.66, -.0020), mx(.84, .0030), v1, lp(-.075, .0085), lp(-.085, .0020), lp(-.05, -.0010), lp(.16, -.0045)]; P = np.stack(Q, 1)
        if LOW < 0:                                                                          # 단면을 촘촘히: 매듭을 잇는 부드러운 곡선
            m_ = P.shape[1]; g = np.linspace(0, m_ - 1, 150); i = np.clip(g.astype(int), 0, m_ - 2); t = (g - i)[None, :, None]; p0, p1, p2, p3 = (P[:, np.clip(i + k, 0, m_ - 1)] for k in (-1, 0, 1, 2)); P = .5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
        elif LOW: P = P[:, [0, 2, 5, 8, 10, 12, 15, 18]]
        K.m("rubber", loft(P))
    for y_, g_, z_ in ((.1215, 1, -.074), (-.1085, -1, -.112)):                               # 팔꿈치 원판과 팔뚝을 잇는 연결판(원판 중심 = 굽힘 축)
        lk = [(.034 * np.cos(a), .034 * np.sin(a)) for a in np.radians(np.arange(-20, 201, 20))] + [(-.030, z_ + .012), (-.026, z_), (.018, z_), (.022, z_ + .012)]; K.p(lambda P, y_=y_, lk=lk: cham(poly(P[:, 0], P[:, 2], lk, .003), np.abs(P[:, 1] - f32(y_)) - f32(.0070), .0025, .001), *BB(-.05, y_ - .012, z_ - .01, .05, y_ + .012, .045), "paint2"); K.boss(T(0, y_ + g_ * .007, 0) @ RX(-90 * g_), .022, .006, "dark", 6); K.m("dark", lathe([(.040, -.012), (.040, .012)], 32), T(0, y_ - g_ * .012, 0) @ RX(90)); [K.bolt(T(x, y_ + g_ * .007, z_ + .016) @ RX(-90 * g_), .0055) for x in (-.017, .010)]
    o = plate(h, reg(XZ, [(-.050, -.232), (.050, -.232), (.060, -.215), (.062, -.080), (.030, -.052), (-.062, -.052)], .002, lambda P: .05 - P[:, 1]), .016, .008, .003, off=.013, seed=120 + s); K.p(o, *BB(-.10, .03, -.27, .10, .16, -.02), "paint2" if s > 0 else "patch"); bolts(K, o, [((x, .4, z), (0, -1, 0)) for x in (-.044, .044) for z in (-.090, -.212)], .0055)
    g = plate(h, reg(YZ, [(-.062, -.255), (.062, -.255), (.078, -.150), (.070, .020), (.030, .050), (-.030, .050), (-.070, .020), (-.078, -.150)], .003, lambda P: P[:, 0] + .04), .018, .011, .004, off=.016, seed=130 + s); K.p(g, *BB(-.17, -.12, -.29, 0, .12, .11), "paint"); bolts(K, g, [((-.5, y, z), (1, 0, 0)) for y in (-.050, .050) for z in (-.215, .015)], .006); K.vent(on(g, (-.5, 0, -.150), (1, 0, 0)), .070, .050, 6)
    K.latch(on(m, (.4, .030, -.215), (-1, 0, 0)), .028, .046); K.latch(on(m, (.4, .030, -.160), (-1, 0, 0)), .028, .046)
    if s > 0: M = on(o, (0, .4, -.145), (0, -1, 0)); K.m("dark", slab(.074, .088, .012, .003, .006), M); K.m("black", slab(.054, .040, .0135, .001), M @ T(0, .016, 0)); K.m("screen", slab(.050, .036, .0140, 0), M @ T(0, .016, 0)); [K.m("steel" if i else "orange", lathe([(.0052, 0), (.0052, .0035), (.004, .0045)], 14), M @ T(-.021 + i * .014, -.022, .012)) for i in range(4)]
    else: K.rail(on(o, (0, .4, -.145), (0, -1, 0)), .125, .028)
    if not os.environ.get("SUIT_FP"): K.hose([(-.050, -.090, .030), (-.110, -.128, -.02), (-.080, -.125, -.12), (-.045, -.098, -.19)], .0085)
    K.label(on(m, (.4, -.045, -.20), (-1, 0, 0)), .040, .020, 11)
    # 손목 입구: 통 안을 완충 링, 잠금 링, 손목으로 좁아지는 겹 고무로 채운다
    K.m("pad", lathe([(.092, -L + .088), (.084, -L + .064), (.078, -L + .052), (.074, -L + .050), (.070, -L + .058), (.070, -L + .088)], 48)); K.m("dark", lathe([(.074, -L + .070), (.074, -L + .045), (.083, -L + .030), (.076, -L + .034), (.072, -L + .040), (.072, -L + .070)], 48)); K.m("steel", lathe([(.0865, -L + .036), (.0855, -L + .029), (.0785, -L + .029), (.0770, -L + .036)], 48)); [K.boss(T(.082 * np.cos(a), .082 * np.sin(a), -L + .030) @ RX(180), .0055, .004, "steel", 6) for a in np.arange(8) * np.pi / 4 + .2]
    K.m("strap", lathe([(.077, -L + .045)] + [(q, z) for i in range(4) for q, z in ((.0790 - .0042 * i, -L + .030 - .0085 * i), (.0715 - .0042 * i, -L + .0258 - .0085 * i))] + [(.058, -L - .004), (.050, -L - .004)], 48)); row(K, m, (-.055, .4, -L + .055), (.055, .4, -L + .055), (0, -1, 0), 5, .0032); row(K, m, (.4, -.060, -L + .055), (.4, .060, -L + .055), (-1, 0, 0), 5, .0032); tag(K, on(m, (.4, -.038, -.135), (-1, 0, 0)), .034, .017, 22)
    K.m("dark", lathe([(.058, -L + .045), (.064, -L + .040), (.064, -L + .022), (.054, -L + .018), (.054, -L + .004), (.060, -L), (.060, -L - .012), (.048, -L - .016)], 40)); K.m("steel", lathe([(.064, -L + .036), (.0665, -L + .034), (.0665, -L + .028), (.064, -L + .026)], 40)); [K.cap(T(.062 * np.cos(a), .062 * np.sin(a), -L + .012) @ RZ(np.degrees(a)) @ RY(90), .003) for a in np.arange(10) * .628]
def shell(r0, r1, za, zb, a, c, n=9):
    """손가락 덧판: +Y 쪽을 감싸는 휜 껍질(반지름 r0~r1, z zb~za, 좌우 a도), 모서리 c를 깎는다."""
    A_ = np.radians(np.r_[-a, np.linspace(-a + np.degrees(c / r1), a - np.degrees(c / r1), n), a]); V = []
    for k, t in enumerate(A_):
        q = c if k in (0, n + 1) else 0; V += [(x * np.sin(t), x * np.cos(t), z) for x, z in ((r0, za - q), (r1 - c - q * .3, za - q), (r1 - q, za - c - q), (r1 - q, zb + c + q), (r1 - c - q * .3, zb + q), (r0, zb + q))]
    F = [(k * 6 + j, k * 6 + (j + 1) % 6, k * 6 + 6 + (j + 1) % 6, k * 6 + 6 + j) for k in range(n + 1) for j in range(6)]; m = (n + 1) * 6; F += [(3, 2, 1, 0), (5, 4, 3, 0), (m, m + 1, m + 2, m + 3), (m, m + 3, m + 4, m + 5)]
    V, F = np.array(V), np.array(F); p = V[F]; vol = np.einsum("ij,ij->", p[:, 0], np.cross(p[:, 1], p[:, 2]) + np.cross(p[:, 2], p[:, 3])); return V, F if vol > 0 else F[:, ::-1]
def gaunt(K, s, curl=(24, 40, 30)):
    """장갑 손: 고무 속손 위에 마디마다 판. 틀 원점 = 손목, 손가락 -Z, 손등 +Y, 엄지 +X."""
    ab = lambda z, v: np.interp(z, (-.114, -.100, -.072, -.038, -.012, .020), v).astype(f32)
    def base(P):                                                                             # 손목이 잘록하고 너클 쪽이 넓은, 단면이 둥근 손바닥
        a, b = ab(P[:, 2], (.0440, .0490, .0455, .0375, .0325, .0345)), ab(P[:, 2], (.0180, .0255, .0295, .0300, .0290, .0330)); n = ((np.abs(P[:, 0]) / a) ** 2.5 + (np.abs(P[:, 1]) / b) ** 2.5) ** .4; return smax((n - 1) * b, np.abs(P[:, 2] + .040) - .074, .012)
    crease = lambda P: (P[:, 1] < 0) * f32(.0024) * (np.exp(-((P[:, 2] + .0865 + .16 * P[:, 0]) / .0021) ** 2) + (P[:, 0] < .030) * np.exp(-((np.hypot(P[:, 0] - .047, P[:, 2] + .046) - .0350) / .0021) ** 2))      # 손바닥 접힘 홈: 가로줄과 엄지 밑 살 둘레
    pal = lambda P: smin(smin(base(P), ell(P, (.035, -.015, -.049), (.0205, .0215, .036)), .012), ell(P, (-.031, -.012, -.055), (.0170, .0190, .040)), .012) + crease(P) - f32(.0010) * wob(P, .022, 3); K.p(pal, *BB(-.075, -.058, -.128, .080, .055, .055), "glove", h=.7)
    for Q_ in ([(-.040, -.105), (-.002, -.105), (-.002, -.0915), (-.040, -.0875)], [(-.040, -.080), (-.018, -.080), (-.011, -.050), (-.018, -.028), (-.034, -.028)], [(.022, -.068), (.044, -.062), (.046, -.036), (.028, -.026), (.019, -.044)]):
        rg_ = reg(XZ, Q_, .0015, lambda P: P[:, 1] + .008); K.p(lambda P, rg_=rg_: cham(np.maximum(pal(P) - f32(.0034), -(pal(P) + f32(.0030))) - f32(.0009) * (np.abs((P[:, 2] / .0085) % 1 - .5) > .20), rg_(P), .0016, .0008), *BB(-.075, -.062, -.125, .080, 0, .020), "rubber", h=.6)      # 손바닥 패드 셋
    K.m("strap", lathe([(.030, -.020), (.0352, -.019), (.0352, -.007), (.030, -.006)], 36), np.diag([1., .93, 1, 1])); K.m("dark", slab(.016, .015, .004, .001, .002), T(0, .0325, -.013) @ RX(-90))      # 손목 조임띠
    h = hull([((0, 1, -.06), (0, .046, -.06)), ((.62, .78, 0), (.031, .037, -.05)), ((-.62, .78, 0), (-.031, .037, -.05)), ((1, 0, 0), (.046, 0, -.05)), ((-1, 0, 0), (-.046, 0, -.05))], .006, .002, .4); q = plate(h, both(reg(XZ, [(-.039, -.116), (.039, -.116), (.042, -.074), (.029, -.026), (-.029, -.026), (-.042, -.074)], .002), half((0, -1, 0), (0, .025, 0))), .017, 0, .0022, seed=140 + s, dent=.0002, lines=[lambda P: np.maximum(np.abs(P[:, 2] + .088), np.abs(P[:, 0]) - .040)]); K.p(q, *BB(-.07, 0, -.13, .07, .06, .02), "paint", h=.7); bolts(K, q, [((x, .2, -.040), (0, -1, 0)) for x in (-.020, .020)], .0036)
    D = K.BS[-1][0][-2:]
    def finger(nm, M, ls, r, cu):
        """장갑 손가락: 통통한 천 마디가 이어지고, 손등 쪽에만 얇은 덧판이 붙는다."""
        for i, (l, c_) in enumerate(zip(ls, cu)):
            M = M @ RX(-c_); e = r * (1 - (.075 if nm in ("Index", "Thumb") else .055) * i); last = i == len(ls) - 1
            with K.at(M), K.bn(f"{nm}_{i + 1}{D}"):
                K.frame(f"{nm}_{i + 1}{D}"); t = np.linspace(0, 1, 61); K.m("glove", tube(np.stack([0 * t, 0 * t, -l * t], 1), e * (.93 + .10 * np.sin(np.pi * t) ** .7 + .035 * np.cos(2 * np.pi * t * l / .0042) * (np.abs(t - .5) > .5 - min(.30, .0090 / l))), 18)); K.m("glove", lathe([(e * .94 * np.cos(a), e * .94 * np.sin(a)) for a in np.linspace(-1.45, 1.45, 11)], 18), RY(90))      # 마디도 천으로 이어진다
                if last: K.m("glove", lathe([(e * .93, 0), (e * .90, e * .35), (e * .70, e * .72), (e * .36, e * .92)], 18), T(0, 0, -l) @ RX(180)); K.m("paint2", shell(e * .88, e * 1.20, -l * .30, -l - e * .30, 98, .0014, 3)); K.m("paint2", lathe([(e * .90, 0), (e * 1.12, .0010), (e * 1.10, e * .34), (e * .80, e * .80), (e * .42, e * .94)], 14), T(0, 0, -l - e * .12) @ RX(180) @ RZ(12.9))      # 끝마디: 각진 덮개
                else:
                    K.m("paint2", shell(e * .90, e * 1.24, -e * (.55 if i else .75), -l + e * .55, 62, .0011))
                zp = -l * (.66 if last else .5); K.m("rubber", slab(e * 1.30, l * .52, .0026, .0008, .002), T(0, -e * .90, zp) @ RX(90)); [K.m("rubber", slab(e * 1.16, l * .055, .0012, .0004), T(0, -e * .90 - .0025, zp + q * l) @ RX(90)) for q in (-.18, -.06, .06, .18)]      # 안쪽 미끄럼 방지 패드
            M = M @ T(0, 0, -l)
    for nm, x, l, a, cu in (("Index", .0360, .92, 2.5, (32, 26, 14)), ("Middle", .0122, 1.0, .8, (33, 28, 15)), ("Ring", -.0118, .95, -1.0, (35, 30, 16)), ("Little", -.0350, .80, -3.0, (37, 33, 17))): finger(nm, T(x, .002, -.100) @ RY(-a), (.046 * l, .033 * l, .026 * l), .0134, cu)
    finger("Thumb", T(.046, -.014, -.040) @ RZ(-62) @ RX(46), (.044, .036, .028), .0162, (8, 24, 24))
HTURN = 12                                                                                # 내린 손: 손등이 바깥을 보게 손목을 돌린다
def arm(K, s=1):
    X = UP @ (np.eye(4) if s > 0 else FL); e2 = np.array(WR) if s > 0 else np.array(WR) + (.030, -.010, .024); U = bone(SH, EL, (0, 1, 0)); Fo = bone(EL, e2, (0, 1, 0)); L1, L2 = np.linalg.norm(np.array(EL) - SH), np.linalg.norm(e2 - EL); D = "_L" if s > 0 else "_R"
    with K.at(X @ T(*SH) @ RX(5)): K.frame("Pauldron" + D)
    with K.at(X @ T(*SH) @ RX(5) @ np.diag([1.07, .905, 1.08, 1.] if s < 0 else [1.03, .895, 1.05, 1.])), K.bn("Pauldron" + D): pauldron(K, s)
    with K.at(X @ U), K.bn("UpperArm" + D): K.frame("UpperArm" + D); upper(K, s, L1)
    with K.at(X @ Fo @ np.diag([1.03, 1.02, 1., 1.])), K.bn("LowerArm" + D): K.frame("LowerArm" + D); fore(K, s, L2)
    with K.at(X @ Fo @ T(0, 0, -L2 - .010) @ RZ(HTURN) @ SC(1.62)), K.bn("Hand" + D): K.frame("Hand" + D); gaunt(K, s)
ANT = .238                                                                                # 안테나 축의 옆 자리: 배터리 통(.205) 바깥이라 뒤로 돌려 접으면 통 옆에 눕는다
def back(K):
    """등: 소형 핵융합 배터리(가운데 원통), 방열 판, 배기구, 견인 고리."""
    with K.at(UP @ T(0, 0, -.09)), K.bn("UpperChest"):
        h = hull([((-1, 0, .06), (-.385, 0, 1.6)), ((-.74, .67, .05), (-.345, .135, 1.6)), ((0, 1, .05), (0, .205, 1.6)), ((-.60, 0, .80), (-.335, 0, 1.80)), ((-.1, 0, 1), (-.26, 0, 1.845)), ((-.8, 0, -.6), (-.36, 0, 1.36)), ((0, .7, .71), (-.3, .165, 1.815))], .02, .005, 1.0, True); m = plate(h, both(half((1, 0, 0), (-.225, 0, 0)), half((-.55, 0, -1), (-.225, 0, 1.300)), lambda P: -reg(YZ, [(-.035, 1.405), (.105, 1.405), (.115, 1.43), (.115, 1.70), (.097, 1.735), (-.027, 1.735), (-.045, 1.70), (-.045, 1.43)])(P)), .020, .012, .004, lines=[lambda P: np.maximum(np.abs(P[:, 2] - 1.50), P[:, 1] + .060)], seed=150); K.p(m, *BB(-.42, -.24, 1.27, -.20, .24, 1.88), "paint"); K.p(lambda P: np.maximum(np.maximum(h(P) + .006, .225 + P[:, 0]), np.abs((P[:, 2] - 1.300 - .55 * (-.225 - P[:, 0])) * .876 - .010) - .006), *BB(-.42, -.24, 1.27, -.20, .24, 1.45), "dark")      # 비스듬한 밑면 뚜껑
        K.m("black", slab(.20, .36, .01, 0), T(-.275, 0, 1.59) @ RZ(-90) @ RX(90)); M = T(-.315, .035, 1.57); r = .062; K.m("paint2", lathe([(.035, -.175), (.055, -.165), (r, -.150), (r, .150), (.055, .165), (.035, .175)], 40), M)
        for i in range(9): z = -.095 + .19 * i / 8; K.m("copper" if i % 2 else "dark", lathe([(r, z - .0065), (r * 1.13, z - .0050), (r * 1.13, z + .0050), (r, z + .0065)], 40), M)
        [K.m("dark", lathe([(r, z - .016), (r * 1.2, z - .013), (r * 1.2, z + .013), (r, z + .016)], 40), M) for z in (-.128, .128)]; K.m("dark", slab(.026, .200, .012, .002, .004), M @ T(-r * 1.10, 0, 0) @ RY(-90) @ RZ(90)); K.m("cyan", slab(.009, .175, .014, .001), M @ T(-r * 1.10, 0, 0) @ RY(-90) @ RZ(90)); [K.bolt(M @ RZ(a) @ T(-r * 1.2, 0, z) @ RY(-90), .005) for a in (-50, 50) for z in (-.128, .128)]
        K.vent(on(m, (-.8, -.120, 1.61), (1, 0, 0)), .090, .150, 12); bolts(K, m, [((-.8, -.075, 1.76), (1, 0, 0)), ((-.8, .150, 1.76), (1, 0, 0)), ((-.8, -.160, 1.440), (1, 0, 0))], .007)
        E = T(-.310, -.105, 1.815) @ RY(-28); K.m("dark", prism([(-.034, -.064), (.034, -.064), (.040, -.050), (.040, .050), (.034, .064), (-.034, .064), (-.040, .050), (-.040, -.050)], .050, .003), E); K.m("black", slab(.060, .108, .0515, 0, .006), E); [K.m("steel", slab(.066, .005, .012, 0), E @ T(0, y, .044)) for y in (-.036, -.012, .012, .036)]      # 배기구는 오른쪽에 넓적한 것 하나
        K.m("paint2", lathe([(.020, -.118), (.040, -.108), (.046, -.092), (.046, .092), (.040, .108), (.020, .118)], 32), T(-.335, .205, 1.46)); [K.m("dark", lathe([(.0465, -.008), (.050, -.006), (.050, .006), (.0465, .008)], 32), T(-.335, .205, 1.46 + z)) for z in (-.060, .060)]; K.m("steel", lathe([(.014, 0), (.014, .020), (.020, .022), (.020, .032)], 16), T(-.335, .205, 1.576)); K.hose([(-.335, .205, 1.60), (-.315, .215, 1.635), (-.27, .225, 1.640), (-.225, .215, 1.60)], .0085)      # 왼쪽에는 예비 산소통
        K.hose([(-.30, -.200, 1.45), (-.30, -.262, 1.47), (-.24, -.292, 1.52), (-.17, -.272, 1.56)], .014)
        for s in (1, -1): row(K, m, (-.245, s * .5, 1.36), (-.245, s * .5, 1.78), (0, -s, 0), 9, .0034)
        tag(K, on(m, (-.8, -.112, 1.470), (1, 0, 0)), .080, .034, 22); K.label(on(m, (-.8, 0, 1.768), (1, 0, 0)), .090, .045, 12)
        for s in (1, -1): K.hose([(-.275, s * .172, 1.79), (-.225, s * .226, 1.850), (-.10, s * .262, 1.915), (.045, s * .252, 1.875), (.135, s * .222, 1.812), (.175, s * .196, 1.780)], .0135, clamp=(.3, .62)); K.m("dark", slab(.040, .022, .024, .003, .004), T(-.03, s * .246, 1.902) @ RX(-90 * s))
        A0 = T(-.335, .190, 1.70); K.m("dark", slab(.046, .070, .034, .004, .006), A0 @ RX(-90)); K.m("dark", lathe([(.012, -.012), (.017, -.010), (.017, .012), (.012, .014)], 18), T(-.335, ANT, 1.70) @ RX(-90)); [K.cap(T(-.335 + .016 * i, .224, 1.70 + .025 * j) @ RX(-90), .003) for i in (-1, 1) for j in (-1, 1)]; K.bundle([(-.30, .205, 1.52), (-.325, .222, 1.58), (-.332, .222, 1.65), (-.335, .222, 1.685)], 3, .0035)
        with K.bn("Antenna"): K.frame("Antenna", T(-.335, ANT, 1.70)); K.m("steel", lathe([(.0125, -.004), (.0145, .000), (.0145, .016), (.0105, .020)], 18), T(-.335, ANT, 1.70) @ RX(-90)); K.m("dark", tube(np.array([(-.335, ANT + .008, 1.70 + .012 * i) for i in range(12)]), [.010 if i % 2 else .0085 for i in range(12)], 12)); [K.m("dark" if i % 2 else "steel", tube(np.array([(-.335, ANT + .008, z0), (-.335, ANT + .008, z1)]), r_, 10)) for i, (z0, z1, r_) in enumerate(((1.83, 1.93, .0060), (1.925, 2.02, .0046), (2.015, 2.10, .0032)))]; K.m("rubber", lathe([(.0055, 0), (.0065, .006), (.004, .014)], 12), T(-.335, ANT + .008, 2.10))
        K.handle(on(m, (-.30, 0, 2.2), (0, 0, -1), (1, 0, 0)), .13, .036, .0085)
HIP = (0, .128, 1.045); LEGS = {1: ((.060, .182, .530), (.026, .212, .045), 9), -1: ((.034, .186, .530), (-.034, .222, .045), 14)}; GROUND = -.16       # 무릎, 발목, 발끝이 벌어진 각
def belt(K):
    """골반: 허리 테, 앞판, 엉덩이 축, 공구 주머니."""
    with K.at(UP):
        pv = lambda P: np.maximum(pelvis(P) - folds(P, (.25, 0, 1), .965, .06, 7, .0016, .034) - quilt(P, np.arctan2(P[:, 1], P[:, 0]) * .175, P[:, 2]), P[:, 2] - 1.135); K.p(pv, *BB(-.24, -.27, .82, .22, .27, 1.15), "quilt")
        w = hull([((1, 0, 0), (.204, 0, 1.09)), ((.74, .67, 0), (.164, .140, 1.09)), ((0, 1, 0), (0, .226, 1.09)), ((-.74, .67, 0), (-.156, .140, 1.09)), ((-1, 0, 0), (-.198, 0, 1.09))], .010, .003, 4., True)
        zb = lambda P: 1.046 + .026 * sm((np.abs(P[:, 1]) - .10) / .05); b = plate(w, both(lambda P: P[:, 2] - f32(1.122), lambda P: zb(P) - P[:, 2]), .034, 0, .004, dent=.0004, seed=200, pans=[(lambda P: np.maximum(np.maximum(np.abs(P[:, 2] - 1.090) - .013, np.abs((np.arctan2(P[:, 1], P[:, 0]) * 8 / np.pi + .5) % 1 - .5) * .078 - .024), .06 - np.abs(P[:, 1])), .009)]); K.p(b, *BB(-.24, -.26, 1.03, .24, .26, 1.14), "paint2", "black")
        bolts(K, b, [((x, k * .5, 1.112), (0, -k, 0)) for k in (1, -1) for x in (-.085, .085)], .006)
        g = hull([((1, 0, .20), (.208, 0, 1.0)), ((.80, .55, .10), (.180, .086, 1.0)), ((.66, 0, -.75), (.168, 0, .885))], .012, .003, 2., True); q = plate(g, reg(AYZ, [(-.01, .838), (.034, .850), (.046, .930), (.074, 1.020), (.070, 1.040), (-.01, 1.040)], .002, lambda P: -P[:, 0]), .028, .013, .005, seed=201, pans=[(reg(AYZ, [(-.01, .945), (.026, .945), (.042, 1.010), (-.01, 1.010)], .001), .005)]); K.p(q, *BB(-.02, -.14, .82, .26, .14, 1.09), "paint"); bolts(K, q, [((.5, s * .056, 1.026), (-1, 0, 0)) for s in (1, -1)], .0068); K.label(on(q, (.5, 0, .984), (-1, 0, 0)), .046, .023, 24)
        M = on(b, (.5, 0, 1.088), (-1, 0, 0)); K.m("dark", slab(.104, .046, .010, .002, .006), M); [K.boss(M @ T(x, 0, .008), .014, .006, "steel", 5) for x in (-.032, .032)]
        sac = plate(pelvis, both(reg(AYZ, [(-.01, .930), (.026, .945), (.044, 1.000), (.062, 1.070), (-.01, 1.070)], .002), half((1, 0, 0), (-.05, 0, 0))), .024, .010, .004, off=.030, dent=.0006, seed=203); K.p(sac, *BB(-.27, -.10, .90, -.03, .10, 1.09), "paint2"); K.ring(on(sac, (-.5, 0, 1.030), (1, 0, 0)), .024, .008)
        for s in (1, -1):
            D = "_L" if s > 0 else "_R"; sd = lambda P, s=s: .030 - s * P[:, 1]
            HB = hull([((-1, 0, .10), (-.196, 0, .98)), ((-.86, .50, .04), (-.182, .130, .98)), ((-.80, 0, -.60), (-.172, 0, .895)), ((-.52, .84, 0), (-.105, .225, .98)), ((-.62, .45, -.62), (-.150, .140, .895))], .012, .002, 5., True); bt = plate(HB, both(lambda P, s=s: poly(s * P[:, 1], P[:, 2], [(.050, .892), (.120, .882), (.176, .915), (.196, .985), (.170, 1.058), (.072, 1.058), (.052, 1.000)], .003), half((1, 0, 0), (-.08, 0, 0))), .024, .012, .0045, off=.0, seed=204 + s, lines=[lambda P: np.maximum(np.abs(P[:, 2] - .955), 0 * P[:, 0])]); K.p(bt, *BB(-.26, -.24, .84, 0, .24, 1.08), "paint"); bolts(K, bt, [((-.5, s * .098, 1.030), (1, 0, 0)), ((-.5, s * .152, 1.020), (1, 0, 0)), ((-.5, s * .118, .905), (1, 0, 0))], .0062)
            with K.at(np.eye(4) if s > 0 else FL), K.bn("HipPlate" + D):                              # 고관절 바깥판: 허리 테의 경첩에 매달려 허벅지를 반쯤 따라간다
                K.frame("HipPlate" + D, T(0, .232, 1.075)); hp = hull([((0, 1, .02), (0, .338, .98)), ((.80, .60, .05), (.142, .304, .98)), ((-.80, .60, .05), (-.112, .294, .98)), ((0, .86, .50), (0, .322, 1.060))], .016, .003, 1.6); q = plate(hp, reg(XZ, [(-.070, .945), (.050, .922), (.092, .958), (.102, 1.050), (.088, 1.082), (-.110, 1.082), (-.132, 1.050), (-.120, .985)], .003, lambda P: .15 - P[:, 1]), .018, .014, .005, seed=207 + s, pans=[(reg(XZ, [(-.060, .972), (.046, .954), (.068, 1.020), (-.080, 1.020)], .002), .006)]); K.p(q, *BB(-.17, .13, .86, .17, .37, 1.10), "paint"); bolts(K, q, [((x, .5, 1.055), (0, -1, 0)) for x in (-.085, .066)], .0068); K.boss(on(q, (0, .5, .975), (0, -1, 0)), .034, .012, "dark", 8); K.m("dark", lathe([(.013, -.10), (.013, .10)], 16), T(0, .280, 1.094) @ RY(90)); [K.m("dark", slab(.034, .034, .066, .003, .004), T(x, .240, 1.090) @ RX(-90)) for x in (-.070, .070)]
def padded(K, f, lo, hi, z0, z1, x0, web):
    """다리 뒤 천의 결: 마름모 누빔 덧댐, 세로 띠 둘과 가로 띠, 띠를 무는 고리. 두께 4mm 안이라 게임용에서는 굽기로만 남는다."""
    if LOW >= 0: return
    an = lambda P: np.arctan2(P[:, 1], -(P[:, 0] - f32(x0))); r_ = f32(.082)
    def pad_(P): b = an(P); u = b * r_; e = np.maximum(np.maximum(np.abs(b) - f32(1.02), f32(z0) - P[:, 2]), P[:, 2] - f32(z1)); q = quilt(P, u, P[:, 2], .030, .0032); st = np.exp(-((e + f32(.006)) / f32(.0012)) ** 2) * f32(.0014); return smax(f(P) - f32(.0012) - q + st, e, .002)
    K.p(pad_, lo, hi, "quilt", h=.7)
    def webs(P): b = an(P); u = np.abs(np.abs(b) - f32(.62)) * r_; z = P[:, 2]; a, c = web or (z0 - .004, z1 + .004); up = np.maximum(u - f32(.0105), np.maximum(a - z, z - c)); g = np.minimum(up, np.maximum(np.abs(z - f32((z0 + z1) / 2)) - f32(.0105), np.abs(b) - f32(1.10))); return smax(f(P) - f32(.0044) + f32(.0009) * (np.abs(np.sin(z * 900)) * (u < .0085)).astype(f32), g, .0012)
    K.p(webs, lo, hi, "strap", h=.7)
    def ladder(P): b = an(P); u = np.abs(np.abs(b) - f32(.62)) * r_; z = P[:, 2] - f32((z0 + z1) / 2); g = np.maximum(np.abs(u) - f32(.0150), np.abs(z) - f32(.0125)); return smax(f(P) - f32(.0056), np.maximum(g, -np.maximum(u - f32(.0100), np.abs(np.abs(z) - f32(.0055)) - f32(.0030))), .0010)
    K.p(ladder, lo, hi, "steel", h=.6)
def clevis(K, h, p, g):
    """무릎 실린더 받침쇠: 껍데기 곡면을 따라 앉은 밑판, 그 위에서 솟은 두 귀와 등살을 한 덩어리로 부은 주물. 옆으로 지르는 핀과 볼트 넷. g = +1 밑판이 핀 위, -1 아래."""
    x, y, z = map(float, p)
    def f(P):
        u, v, w = P[:, 0] - f32(x), P[:, 1] - f32(y), (P[:, 2] - f32(z)) * f32(g); e = smin(np.hypot(u, w) - f32(.0235), poly(u, w, [(-.022, 0), (.022, 0), (.034, .040), (.034, .062), (-.034, .062), (-.034, .040)], .002), .006); ear = cham(e, np.abs(np.abs(v) - f32(.0275)) - f32(.0062), .0028, .0010)
        web = cham(np.maximum(e, f32(.0285) - w), np.abs(v) - f32(.0300), .003, .001); web = smax(web, -(np.maximum(np.hypot(u, w - f32(.0285)) - f32(.0110), np.abs(v) - f32(.0200))), .002)
        s = h(P); fl = cham(np.maximum(s - f32(.0085), -s - f32(.0100)), np.maximum(poly(u, w, [(-.036, .024), (.036, .024), (.050, .040), (.050, .098), (.036, .110), (-.028, .110), (-.040, .098), (-.040, .040)], .002), f32(.045) - P[:, 1]), .0030, .0010); bs = np.maximum(np.minimum(np.hypot(u, w), 9) - f32(.0165), np.abs(v) - f32(.0365)); return smin(smin(smin(ear, web, .004), fl, .007), np.maximum(bs, f32(.0215) - np.abs(v)), .002)
    with K.new():
        K.p(f, *BB(x - .06, y - .055, min(z - g * .03, z + g * .118), x + .06, y + .045, max(z - g * .03, z + g * .118)), "paint")
        K.m("steel", _pin([(.0002, -.0400), (.0078, -.0400), (.0088, -.0390), (.0088, .0390), (.0078, .0400), (.0002, .0400)]), T(x, y, z) @ RX(-90)); K.m("steel", _pin([(.0135, .0360), (.0135, .0410), (.0118, .0428), (.0002, .0428)], 6), T(x, y, z) @ RX(-90))
        for a, b in ((-.026, .094), (.038, .094), (.040, .052)): K.bolt(on(f, (x + a, y + .20, z + g * b), (0, -1, 0)), .0062)
def _pin(prof, n=0): return lathe_(prof, n or (8 if LOW >= 0 else 24))
def gasket(K, h, z, g, c, r):
    """껍데기 끝(높이 z(P))의 빈 속을 두르는 두툼한 고무 테: 안쪽 벽에서 말려 나와 천 통(중심 c, 반지름 r)에 닿는다. g = 껍데기가 끝나는 쪽(+1 위, -1 아래)."""
    n = {-1: 120, 0: 32, 1: 14, 2: 8}[LOW]; a = np.arange(n) * 2 * np.pi / n; E, u = rim(h, z, a, c=c); z1 = np.array((0, 0, float(g))); O_ = lambda o, w: E - u * o + z1 * w; I_ = E * (0, 0, 1) + u * r * .97 + (c[0], c[1], 0); gap = np.linalg.norm((E - I_)[:, :2], axis=1); I_ = np.where((gap < .045)[:, None], E - u * .045, I_); v = O_(.036, -.002); mx = lambda t, w: v + (I_ - v) * t + z1 * w
    P = np.stack([O_(.011, -.022), O_(.0135, -.003), O_(.0160, .0050), O_(.0215, .0075), O_(.0290, .0055), v, mx(.35, .0030), mx(.70, -.0010), mx(1., -.0120), mx(1., -.030)], 1)
    if LOW < 0: m = P.shape[1]; q = np.linspace(0, m - 1, 70); i = np.clip(q.astype(int), 0, m - 2); t = (q - i)[None, :, None]; p0, p1, p2, p3 = (P[:, np.clip(i + k, 0, m - 1)] for k in (-1, 0, 1, 2)); P = .5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
    elif LOW: P = P[:, [0, 2, 4, 6, 9]]
    with K.new(): V, F = loft(P); K.m("rubber", (V, F if g > 0 else F[:, ::-1]))
def leg(K, s=1):
    kn, an, toe = LEGS[s]; X = UP @ (np.eye(4) if s > 0 else FL); o = np.array((-np.sin(np.radians(toe)), np.cos(np.radians(toe)), 0)); A_, B_ = bone(HIP, kn, o), bone(kn, an, o); L1, L2 = np.linalg.norm(np.array(kn) - HIP), np.linalg.norm(np.array(an) - kn); D = "_L" if s > 0 else "_R"
    G_ = np.diag([1.27, 1.27, 1., 1.])
    with K.at(X @ A_ @ G_), K.bn("UpperLeg" + D):
        K.frame("UpperLeg" + D)                                                                         # 허벅지
        I = np.linalg.inv(K.X[-1]); K.BS.append(("Hips", "UpperLeg" + D, ramp(2, .050, -.090), I)); K.p(sleeve([(.050, .088), (.0, .100), (-.07, .104), (-.16, .094), (-L1 * .52, .086)], ax=(.35, 0, 1), cen=-.03, wid=.06, seed=11 + s, seams=(1.35, -2.4), k=.0055), *BB(-.13, -.13, -L1 * .53, .13, .13, .06), "quilt"); K.BS.pop()
        K.BS.append(("UpperLeg" + D, "LowerLeg" + D, ramp(2, -L1 + .060, -L1 - .060), I)); kr_ = sleeve([(-L1 * .48, .086), (-L1 + .08, .078), (-L1, .076), (-L1 - .09, .076)], cen=-L1, wid=.07, seed=13 + s, seams=(1.35, -1.8), k=.0055); krs = lambda P: kr_(P + np.stack([f32(.016) * sm((-L1 * .55 - P[:, 2]) / .08), 0 * P[:, 0], 0 * P[:, 0]], 1)); K.p(krs, *BB(-.14, -.13, -L1 - .10, .13, .13, -L1 * .47), "rubber"); padded(K, krs, *BB(-.14, -.13, -L1 - .10, .13, .13, -L1 * .47), -L1 + .098, -L1 + .235, -.016, (-L1 - .095, -L1 + .235)); [K.m("strap", lathe([(.070, z - .015), (.0835, z - .013), (.0845, z), (.0835, z + .013), (.070, z + .015)], 48), T(-.0165, 0, 0)) for z in (-L1 + .078, -L1 - .066)]; K.BS.pop()
        h = hull([((1, 0, .06), (.122, 0, -.20)), ((.74, .67, .02), (.096, .082, -.2)), ((0, 1, -.10), (0, .112, -.2)), ((-.72, .69, 0), (-.096, .078, -.2)), ((-1, 0, .05), (-.120, 0, -.2)), ((.72, -.69, 0), (.092, -.074, -.2)), ((0, -1, 0), (0, -.100, -.2)), ((-.72, -.69, 0), (-.092, -.074, -.2))], .014, .003, 2.5)
        edge_ = lambda P: P[:, 2] - (-L1 + f32(.128) + f32(1.15) * np.clip(-P[:, 0] - .02, 0, .2)); K.p(lambda P: smax(smax(h(P) + f32(.0125), f32(.005) - f32(.006) * np.clip(-(h(P) + .0125) / .04, 0, 1) - edge_(P), .004), edge_(P) - f32(.050), .004), *BB(-.15, -.13, -L1 + .12, .15, .13, -L1 + .33), "rubber", h=.8)      # 허벅지 판 아래 입구를 막는 고무 마개
        KP = (A(-.071, .112, -L1 + .345), A(-.071, .112, -L1 - .130)); slot = lambda P: np.maximum(np.hypot(P[:, 0] + .071, (P[:, 1] - .124) * .8) - f32(.0265), P[:, 2] + L1 - .385)
        top = lambda P: P[:, 2] + .055 + .95 * np.clip(.060 - P[:, 1], 0, .2) + .85 * np.clip(P[:, 0] - .01, 0, .2) + 1.15 * np.clip(-P[:, 0] - .02, 0, .2); m = plate(h, both(top, lambda P: -L1 + .128 + 1.15 * np.clip(-P[:, 0] - .02, 0, .2) - P[:, 2], lambda P: -slot(P)), .020, .013, .0045, lines=[lambda P: np.maximum(np.abs(P[:, 1] - .012), -9 + 0 * P[:, 0])], seed=210 + s); K.p(m, *BB(-.16, -.14, -L1, .16, .16, .02), "paint")
        q = plate(h, reg(YZ, [(-.062, -L1 + .150), (.060, -L1 + .150), (.080, -L1 + .200), (.070, -.150), (.030, -.120), (-.050, -.170), (-.076, -L1 + .200)], .003, lambda P: .02 - P[:, 0]), .020, .012, .0055, off=.017, seed=214 + s, rim=.017, lines=[lambda P: np.abs(P[:, 2] + .285)]); K.p(q, *BB(0, -.12, -L1, .19, .13, -.08), "paint"); bolts(K, q, [((.4, y, -L1 + .180), (-1, 0, 0)) for y in (-.040, .044)], .0065)
        for y, z in ((-.028, -.186), (.040, -.158)):                                                        # 앞판을 껍데기에 무는 경첩 둘: 밑판, 굵은 핀, 볼트
            with K.at(on(q, (.4, y, z), (-1, 0, 0))): K.m("dark", slab(.034, .056, .009, .002, .005), T(0, .010, 0)); K.m("dark", tube(np.array([(-.020, .014, .010), (.020, .014, .010)]), .0095, 16)); K.m("steel", tube(np.array([(-.0235, .014, .010), (.0235, .014, .010)]), .0052, 12)); K.bolt(T(0, -.010, .009), .0050)
        row(K, m, (.4, -.060, -L1 + .138), (.4, .060, -L1 + .138), (-1, 0, 0), 5, .0034); row(K, m, (-.4, -.055, -L1 + .240), (-.4, .050, -L1 + .240), (1, 0, 0), 5, .0034); weld(K, m, [(-.055, .4, -.105), (-.060, .4, -.2), (-.055, .4, -L1 + .13)], (0, -1, 0))
        O = on(m, (.030, .4, -.265), (0, -1, 0)); K.m("dark", slab(.052, .110, .008, .002, .008), O); K.rail(O @ T(0, 0, .006), .090, .022)
        K.latch(on(m, (-.4, .010, -.235), (1, 0, 0)), .030, .050)
        K.ram(tuple(KP[0]), tuple(KP[1]), .0190, .42, "paint2", (0, 1, 0), to=("UpperLeg" + D, "LowerLeg" + D), mid=(.345, .72, .655), pin=90)      # 무릎 바깥 뒤: 축보다 9cm 뒤, 13cm 아래를 민다
        clevis(K, h, KP[0], 1)
        gasket(K, h, lambda P: -L1 + .128 + 1.15 * np.clip(-P[:, 0] - .02, 0, .2), -1, (-.016, 0), .084)
    with K.at(X @ T(*kn) @ np.block([[bone((0, 0, 0), tuple(np.array(an) - HIP), o)[:3, :3], np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]) @ G_), K.bn("Knee" + D):
        K.frame("Knee" + D)                                  # 무릎
        for g, k_ in ((1, 1.), (-1, .45)): K.m("dark", lathe([(.040, .070), (.066, .072), (.072, .078), (.072, .078 + .026 * k_), (.056, .078 + .030 * k_)], 40), RX(-90 * g)); K.boss(T(0, g * (.078 + .026 * k_), 0) @ RX(-90 * g), .050, .015 * k_, "paint2", 8)
        h = hull([((1, 0, .15), (.139, 0, -.02)), ((.80, 0, .60), (.106, 0, .066)), ((.72, .69, .20), (.124, .086, -.02)), ((.72, -.69, .20), (.124, -.080, -.02)), ((.05, 1, .10), (0, .114, 0)), ((.05, -1, .10), (0, -.106, 0))], .010, .002, 6.)
        q = plate(h, reg(YZ, [(-.034, -.190), (.034, -.190), (.062, -.150), (.086, -.050), (.086, .034), (.054, .106), (-.054, .106), (-.086, .034), (-.086, -.050), (-.062, -.150)], .003, lambda P: .030 - P[:, 0]), .020, .013, .004, seed=220 + s, lines=[lambda P: np.maximum(np.abs(P[:, 2] + .085), np.abs(P[:, 1]) - .058)], pans=[(reg(YZ, [(-.040, -.040), (.040, -.040), (.052, .010), (.036, .050), (-.036, .050), (-.052, .010)], .002), -.006, .004)]); K.p(q, *BB(0, -.12, -.21, .22, .12, .13), "paint"); K.p(lambda P: np.maximum(smax(h(P) + f32(.0125), f32(.046) - P[:, 0], .005), np.maximum(smax(-.062 - P[:, 2], P[:, 2] - f32(.0985) + f32(.10) * np.clip(np.abs(P[:, 1]) - .040, 0, .1), .005), np.abs(P[:, 1]) - .0895)) - f32(.0012) * np.sin(P[:, 0] * 420).astype(f32), *BB(.035, -.11, -.075, .16, .11, .11), "pad", "pad"); K.p(lambda P: np.maximum(smax(h(P) + f32(.0125), -h(P) - f32(.030), .004), np.maximum(reg(YZ, [(-.030, -.182), (.030, -.182), (.056, -.146), (.078, -.050), (-.078, -.050), (-.056, -.146)], .003)(P), f32(.03) - P[:, 0])), *BB(.02, -.11, -.20, .16, .11, -.04), "pad", "pad");      # 판 속 완충재: 옆에서 건너편 테두리가 비쳐 보이지 않게
        bolts(K, q, [((.4, y, z), (-1, 0, 0)) for y, z in ((-.062, .020), (.062, .020), (-.038, -.150), (.038, -.150))], .006)
        for g, y0 in ((1, .122), (-1, .096)):                                                               # 무릎 축 원판 바깥에서 판 옆구리를 붙드는 두꺼운 팔(양쪽)
            t_ = .017 if g > 0 else .009; k_ = .26 if g > 0 else .16; SH_ = np.eye(4); SH_[1, 0] = -g * k_; K.m("paint2", prism([(-.030, -.020), (-.018, -.034), (.052, -.040), (.108, -.072), (.124, -.060), (.120, .022), (.060, .030), (-.018, .034), (-.030, .020)], t_, .003), SH_ @ T(0, g * y0 + (t_ if g > 0 else 0), 0) @ RX(90)); M_ = T(0, g * (y0 + t_), 0) @ RX(-90 * g); K.m("steel", lathe([(.026, -.002), (.026, .004), (.022, .007), (.010, .007)], 28), M_); K.boss(M_ @ T(0, 0, .006), .013, .005, "dark", 6); [K.bolt(T(.098, g * (y0 + t_ - .098 * k_), z) @ RX(-90 * g), .0055) for z in (.004, -.040)]; K.m("dark", slab(.030, .076, .018, .002, .003), T(.104, g * (y0 - .104 * k_ - .016), -.022) @ RX(-90 * g))      # 판을 무릎 축에 잇는 받침 팔
    with K.at(X @ B_ @ np.diag([1.28, 1.26, 1., 1.])), K.bn("LowerLeg" + D):
        K.frame("LowerLeg" + D)                                                                         # 정강이
        z0 = -.150; I = np.linalg.inv(K.X[-1]); K.BS.append(("LowerLeg" + D, "Foot" + D, ramp(2, -L2 + .060, -L2 - .040), I)); K.p(sleeve([(-L2 * .45, .078), (-L2 + .10, .070), (-L2, .066), (-L2 - .060, .058)], cen=-L2 + .01, wid=.06, seed=17 + s, seams=(1.57, -1.57), k=.0060, per=.026), *BB(-.11, -.11, -L2 - .065, .11, .11, -L2 * .44), "rubber"); K.BS.pop()
        cf_ = sleeve([(-L2 * .47, .086), (-.16, .092), (-.085, .090), (-.045, .080)], cen=-.05, wid=.05, seed=19 + s, seams=(1.35, -1.8)); K.p(cf_, *BB(-.12, -.12, -L2 * .48, .12, .12, -.03), "rubber"); padded(K, cf_, *BB(-.12, -.12, -L2 * .48, .12, .12, -.03), -L2 * .46, -.098, 0., None)
        h = hull([((1, 0, .30), (.136, 0, z0)), ((1, 0, -.085), (.136, 0, z0)), ((.74, .67, -.075), (.106, .084, z0)), ((0, 1, .30), (0, .120, z0)), ((0, 1, -.085), (0, .120, z0)), ((-.72, .69, .16), (-.104, .080, z0)), ((-.72, .69, -.16), (-.104, .080, z0)), ((-1, 0, .16), (-.138, 0, z0)), ((-1, 0, -.20), (-.138, 0, z0)), ((.74, -.67, -.07), (.100, -.076, z0)), ((0, -1, .20), (0, -.106, z0)), ((0, -1, -.06), (0, -.106, z0)), ((-.72, -.69, -.12), (-.102, -.076, z0))], .010, .002, 6.)
        cut_ = lambda P: P[:, 2] - (-.075 - 1.85 * np.clip(-P[:, 0] - .01, 0, .2)); low = lambda P: -L2 + .040 + .040 * sm((np.abs(P[:, 1]) - .045) / .030) - P[:, 2]; ks = lambda P: np.maximum(np.maximum(np.abs(P[:, 0] + .071) - f32(.036), .070 - P[:, 1]), -.172 - P[:, 2]); m = plate(h, both(cut_, low, lambda P: -ks(P), lambda P: -reg(XZ, [(-.030, -L2), (.050, -L2), (.030, -L2 + .110), (-.012, -L2 + .110)])(P)), .022, .014, .0045, lines=[lambda P: np.maximum(np.abs(P[:, 0] + .030), -9 + 0 * P[:, 0])], seed=230 + s); K.p(m, *BB(-.19, -.15, -L2, .18, .17, 0), "paint")
        K.p(lambda P: smax(smax(h(P) + f32(.0125), cut_(P) + f32(.007), .004), -cut_(P) - f32(.052), .004), *BB(-.16, -.13, -.44, .16, .13, -.06), "rubber", h=.8)      # 정강이 판 위 입구를 막는 고무 마개
        q = plate(h, reg(YZ, [(-.050, -L2 + .075), (.050, -L2 + .075), (.064, -L2 + .150), (.076, -.232), (.060, -.205), (-.060, -.205), (-.076, -.232), (-.064, -L2 + .150)], .003, lambda P: .03 - P[:, 0]), .022, .013, .005, off=.018, seed=234 + s, lines=[lambda P: np.maximum(np.abs(P[:, 2] + .335), 0 * P[:, 0])]); K.p(q, *BB(.0, -.11, -L2, .20, .11, -.06), "paint"); bolts(K, q, [((.4, y, z), (-1, 0, 0)) for y in (-.046, .046) for z in (-.240, -L2 + .110)], .0060)
        row(K, q, (.4, -.030, -L2 + .090), (.4, .030, -L2 + .090), (-1, 0, 0), 3, .0036); row(K, m, (-.4, -.060, -L2 + .080), (-.4, .060, -L2 + .080), (1, 0, 0), 5, .0036); tag(K, on(q, (.4, 0, -.215), (-1, 0, 0)), .060, .026, 22); K.label(on(q, (.4, 0, -.315), (-1, 0, 0)), .070, .035, 6 if s > 0 else 0)
        K.vent(on(m, (-.4, 0, -.285), (1, 0, 0)), .085, .070, 6); K.hatch(on(m, (.030, .4, -.255), (0, -1, 0)), .050, .040, lab=17); K.strip(on(m, (-.085, .4, -.300), (.5, -1, 0)), .008, .060); [K.latch(on(m, (-.03, -.4, z), (0, 1, 0)), .030, .050) for z in (-.20, -.27)]
        clevis(K, h, (np.linalg.inv(K.X[-1]) @ X @ A_ @ G_ @ np.r_[KP[1], 1])[:3], -1)
        gasket(K, h, lambda P: -.075 - 1.85 * np.clip(-P[:, 0] - .01, 0, .2), 1, (0, 0), .092)
        K.ram((-.092, 0, -L2 + .190), (-.108, 0, -L2 - .030), .0210, .61, "paint2", (0, 1, 0), to=("LowerLeg" + D, "Foot" + D), rod=.75)      # 뒤꿈치 실린더
        q = plate(h, reg(YZ, [(-.050, -L2 + .020), (.050, -L2 + .020), (.066, -L2 + .060), (.060, -L2 + .120), (-.060, -L2 + .120), (-.066, -L2 + .060)], .003, lambda P: .03 - P[:, 0]), .016, .010, .004, off=-.012, seed=260 + s)      # 발목 앞의 미끄럼 판
        with K.bn("AnkleGuard" + D): K.frame("AnkleGuard" + D, T(.09, 0, -L2 + .08)); [K.m("rubber", tube(np.array([(.108 * np.cos(a), .098 * np.sin(a), -L2 + z) for a in np.linspace(-1.1, 1.1, 12)]), .008, 10)) for z in (.040, .058)]
    with K.at(X @ T(*an) @ RZ(toe)): K.frame("Foot" + D)
    with K.at(X @ T(an[0], an[1], GROUND) @ RZ(toe) @ np.diag([1.07, 1.18, 1., 1.])), K.bn("Foot" + D):
        K.frame("Toe" + D, T(.150, 0, .036)); n0 = len(K.V); foot(K, s, an[2] - GROUND); X_ = K.X[-1]; I_ = np.linalg.inv(X_)
        for i in range(n0, len(K.V)):                                                                       # 앞발 폭 11%, 밑창 20% 키우기(위쪽과 발목은 그대로)
            v = K.V[i] @ I_[:3, :3].T + I_[:3, 3]; v[:, 1] = .006 + (v[:, 1] - .006) * (1 + .11 * sm((v[:, 0] - .02) / .09)); v[:, 2] += .0056 * np.clip(v[:, 2] / .026, 0, 1) * (1 - sm((v[:, 2] - .045) / .09)); K.V[i] = (v @ X_[:3, :3].T + X_[:3, 3]).astype(f32)
def foot(K, s, ha):
    """발(실제 크기, 원점 = 발목 아래 땅): 얇은 밑창, 앞코와 뒤꿈치가 나뉜 바닥, 접히는 앞코 판, 발등 겹판, 뒤꿈치 완충기, 발목 멍에."""
    D = K.BS[-1][0][-2:]; TX = .150                                                         # 앞코가 꺾이는 자리
    out = [(-.150, -.062), (-.128, -.086), (-.050, -.088), (.040, -.092), (.110, -.104), (.204, -.102), (.262, -.058), (.268, .060), (.212, .114), (.120, .120), (.040, .104), (-.050, .092), (-.128, .088), (-.150, .064)]
    def tread(P):
        d = poly(P[:, 0], P[:, 1], out, .001); arch = np.maximum(P[:, 0] - .030, -.052 - P[:, 0]); e = np.maximum(np.maximum(d, np.abs(P[:, 2] - .013) - .013), -np.maximum(arch, P[:, 2] - .020)); q = np.abs(P[:, 1] - .006) * .55 * (1 - sm((P[:, 0] - .150) / .004))
        lug = np.maximum(np.abs(((P[:, 0] + q) / .034) % 1 - .5) * .034 - .0042, P[:, 2] - .010); e = np.maximum(e, -np.maximum(np.maximum(lug, .010 - np.abs(P[:, 1] - .006)), P[:, 0] - .240)); nt = np.maximum(np.maximum(np.abs(((P[:, 1] + .001) / .030) % 1 - .5) * .030 - .0042, P[:, 2] - .013), .246 - P[:, 0]); e = np.maximum(e, -nt); return np.maximum(e, -np.maximum(np.abs(P[:, 0] - TX) - .003, P[:, 2] - .030))
    with K.bn("Foot" + D, "Toe" + D, ramp(0, TX - .006, TX + .006)): K.p(tread, *BB(-.17, -.13, -.005, .30, .14, .034), "rubber")
    ins = lambda g: lambda P: poly(P[:, 0], P[:, 1], out, 0) + f32(g)
    K.p(lambda P: np.maximum(np.maximum(ins(.007)(P), np.abs(P[:, 2] - .036) - .011), np.maximum(P[:, 0] - TX + .003, -.060 - P[:, 0])), *BB(-.08, -.13, .02, .16, .14, .05), "dark")      # 가운데 뼈대 판
    with K.bn("Toe" + D): K.p(lambda P: np.maximum(np.maximum(ins(.007)(P), np.abs(P[:, 2] - .035) - .010), TX + .004 - P[:, 0]), *BB(.14, -.13, .02, .30, .14, .05), "dark")
    [K.m("steel", lathe([(.0125, -.006), (.0125, .010), (.0085, .013)], 20), T(TX, y, .040) @ RX(-90 * g)) for y, g in ((.112, 1), (-.098, -1))]
    # 앞코: 낮고 각진 세 조각
    h = hull([((.93, 0, .36), (.256, 0, .062)), ((.34, 0, .94), (.206, 0, .094)), ((.72, .67, .20), (.234, .084, .06)), ((.72, -.67, .20), (.234, -.078, .06)), ((.03, 1, .16), (.16, .109, .06)), ((.03, -1, .16), (.16, -.097, .06)), ((.20, .52, .83), (.18, .070, .092)), ((.20, -.52, .83), (.18, -.060, .092))], .004, .0008, 60.)
    b_ = half((0, 0, -1), (0, 0, .046))
    with K.bn("Toe" + D):
        t = plate(h, both(b_, half((-1, 0, .30), (.190, 0, .09)), lambda P: np.abs(P[:, 1] - .006) - f32(.050)), .014, 0, .002, off=.003, seed=240 + s); K.p(t, *BB(.15, -.13, .04, .30, .14, .13), "paint"); bolts(K, t, [((.205, y, .3), (0, 0, -1)) for y in (-.030, .042)], .0045)
        for g_ in (1, -1): u = plate(h, both(b_, half((-1, 0, .30), (.184, 0, .09)), lambda P, g_=g_: .054 - g_ * (P[:, 1] - .006)), .010, 0, .0015, off=-.003, seed=270 + g_ + s); K.p(u, *BB(.15, -.13, .04, .30, .14, .13), "paint2")
        u = plate(h, both(half((0, 0, -1), (0, 0, .041)), half((0, 0, 1), (0, 0, .062)), half((-1, 0, 0), (.206, 0, 0))), .012, 0, .0015, off=.007, seed=275 + s); K.p(u, *BB(.18, -.14, .03, .30, .14, .08), "steel")
        k = plate(h, both(b_, half((-1, 0, .30), (.158, 0, .09)), half((1, 0, -.30), (.210, 0, .09))), .010, 0, .002, off=-.007, seed=241 + s); K.p(k, *BB(.12, -.13, .04, .24, .14, .13), "paint2")
    # 발등: 앞에서 뒤로 올라가며 겹친 판 셋과 옆 벽
    H = hull([((.62, 0, .78), (.085, 0, .150)), ((.50, .52, .70), (.085, .060, .128)), ((.50, -.52, .70), (.085, -.052, .128)), ((0, 1, .30), (0, .104, .07)), ((0, -1, .30), (0, -.092, .07)), ((.2, 0, .98), (.0, 0, .215))], .010, .002, 2.2)
    for i, (a, b, o) in enumerate(((.108, .160, .000), (.052, .128, .005))):
        q = plate(H, both(b_, half((-1, 0, .75), (a - .05, 0, .10)), half((1, 0, -.75), (b - (.05 if i else .005), 0, .10)), lambda P, i=i: np.abs(P[:, 1] - .006) - f32((.200, .050)[i]), half((0, 0, -1), (0, 0, (.050, .078, .100)[i]))), .010, 0, .002, off=o, seed=244 + i * 3 + s)
        K.p(q, *BB(-.06, -.14, .04, .20, .15, .27), ("paint2", "paint", "paint")[i]); i and bolts(K, q, [(((.084, .046)[i - 1], y, .4), (0, 0, -1)) for y in (-.026, .038)], .0045)
    W = hull([((0, 1, .24), (0, .106, .07)), ((0, -1, .24), (0, -.094, .07)), ((-1, 0, .10), (-.148, 0, .09)), ((-.72, .69, .12), (-.122, .080, .09)), ((-.72, -.69, .12), (-.122, -.070, .09))], .010, .002, 2.2)
    w = plate(W, reg(XZ, [(-.052, .048), (.105, .048), (.098, .086), (.050, .128), (.010, .168), (-.046, .150)], .001), .011, 0, .003, seed=250 + s, lines=[lambda P: np.maximum(np.abs(P[:, 2] - .078 - .1 * P[:, 0]), P[:, 0] - .04)]); K.p(w, *BB(-.07, -.13, .04, .12, .14, .19), "paint2"); bolts(K, w, [((x, y, .064), (0, -np.sign(y), 0)) for x in (-.034, .078) for y in (.4, -.4)], .0045)
    # 뒤꿈치: 땅을 딛는 판, 완충기 셋, 그 위의 컵
    K.p(lambda P: np.maximum(np.maximum(ins(.006)(P), np.abs(P[:, 2] - .034) - .008), P[:, 0] + .058), *BB(-.17, -.11, .02, -.04, .11, .05), "steel")
    for x, y in ((-.122, .046), (-.122, -.042), (-.082, .062), (-.082, -.056)):
        with K.at(T(x, y, .040)): K.m("steel", lathe([(.0105, 0), (.0105, .042), (.004, .042)], 20)); K.m("rubber", lathe([(q, z) for i in range(4) for q, z in ((.0205, .003 + i * .0085), (.0150, .0075 + i * .0085))], 24)); K.m("dark", lathe([(.0225, -.003), (.0225, .0025), (.016, .004)], 24)); K.m("dark", lathe([(.016, .034), (.0225, .036), (.0225, .044), (.014, .044)], 24))
    g = plate(W, both(half((0, 0, -1), (0, 0, .080)), half((1, 0, .22), (-.062, 0, .1)), half((-.35, 0, 1), (-.10, 0, .152))), .016, 0, .003, off=.003, seed=254 + s, lines=[lambda P: np.maximum(np.abs(P[:, 2] - .112), np.abs(P[:, 1]) - .060)]); K.p(g, *BB(-.18, -.12, .07, -.03, .12, .19), "paint"); bolts(K, g, [((-.4, y, .096), (1, 0, 0)) for y in (-.050, .052)], .0048)
    K.p(lambda P: np.maximum(np.maximum(np.maximum(-.104 - P[:, 0], P[:, 0] - .060), np.abs(P[:, 1] - .004) - .066), np.maximum(.044 - P[:, 2], P[:, 2] - .128)), *BB(-.15, -.10, .04, .08, .10, .17), "inner")
    # 발목: 바닥 뼈대에서 축까지 올라가는 멍에, 주름 고무 목, 겹친 목 판, 뒤 받침
    K.p(lambda P: np.hypot(P[:, 0] / 1.06 + .010, P[:, 1] / .92) - (.082 + .0055 * np.sin(P[:, 2] * 290) + .10 * np.clip(.17 - P[:, 2], 0, .1)).astype(f32) if 0 else np.maximum(np.hypot((P[:, 0] + .012) / 1.05, P[:, 1] / .92) - (.082 + .0050 * np.sin(P[:, 2] * 300)).astype(f32), np.abs(P[:, 2] - .145) - .055), *BB(-.12, -.10, .08, .10, .10, .21), "rubber")
    YK = [(-.062, .052), (.074, .052), (.068, .092), (.050, .128), (.050, ha - .012), (.040, ha + .022), (.016, ha + .038), (-.018, ha + .038), (-.044, ha + .022), (-.054, ha - .012), (-.054, .128), (-.062, .092)]
    for g_, y0 in ((1, .108), (-1, -.097)):                                                # 멍에: 짧고 두꺼운 단조 팔. 아래는 밑창 뼈대에 볼트 셋, 위는 발목 축을 문다
        def yk(P, g_=g_, y0=y0):
            d = poly(P[:, 0], P[:, 2], YK, 0); y = (P[:, 1] - y0 + g_ * .10 * np.clip(P[:, 2] - .09, 0, .05)) * g_; e = cham(d, np.abs(y) - .0145, .005, .0006); pan = np.maximum(np.maximum(d + .015, np.abs(P[:, 2] - .112) - .034), .0085 - y); return np.maximum(e, -pan)
        K.p(yk, *BB(-.08, min(y0 * 1.3, y0 * .7), .04, .09, max(y0 * 1.3, y0 * .7), ha + .05), "paint2" if g_ > 0 else "dark"); K.boss(T(-.002, y0 + g_ * .0085, ha) @ RX(-90 * g_), .036, .012, "dark", 6); [K.bolt(T(x, y0 + g_ * .0140, .064) @ RX(-90 * g_), .0060) for x in (-.046, .006, .058)]
    C = hull([((1, 0, .22), (.112, 0, .24)), ((.74, .67, .18), (.086, .066, .24)), ((.74, -.67, .18), (.086, -.066, .24)), ((-1, 0, -.05), (-.108, 0, .24)), ((-.74, .67, 0), (-.080, .062, .24)), ((-.74, -.67, 0), (-.080, -.062, .24)), ((0, 1, 0), (0, .088, .24)), ((0, -1, 0), (0, -.088, .24))], .008, .002, 1.5)
    C = hull([((.80, 0, .60), (.100, 0, .150)), ((.60, .66, .45), (.078, .058, .150)), ((.60, -.66, .45), (.078, -.058, .150)), ((0, 1, .1), (0, .078, .15)), ((0, -1, .1), (0, -.078, .15))], .006, .002, 3.)
    q = plate(C, reg(YZ, [(-.044, .116), (.044, .116), (.062, .136), (.054, .184), (-.054, .184), (-.062, .136)], .001, lambda P: .030 - P[:, 0]), .012, 0, .003, off=.006, seed=264 + s); K.p(q, *BB(0, -.12, .10, .15, .12, .20), "paint"); bolts(K, q, [((.4, y, .150), (-1, 0, 0)) for y in (-.046, .046)], .0048)
    [K.m("dark", prism([(-.112, .100), (-.088, .100), (-.098, .150), (-.118, .186), (-.150, .188), (-.148, .160)], .012, .002), T(0, y + .006, 0) @ RX(90)) for y in (.024, -.024)]
def do(n, out):
    K = Kit(); dict(helmet=helmet, collar=collar, chest=chest, core=core, back=back, armL=lambda K: arm(K, 1), armR=lambda K: arm(K, -1), belt=belt, legL=lambda K: leg(K, 1), legR=lambda K: leg(K, -1))[n](K); K.save(f"{out}/p_{n}.npz")
ALL = "helmet collar chest core back armL armR belt legL legR".split()
if __name__ == "__main__":
    out = sys.argv[1]; L = sys.argv[2].split(",") if len(sys.argv) > 2 else ALL; os.makedirs(out, exist_ok=True)
    if len(L) == 1: do(L[0], out)
    else:
        import subprocess                                                                      # 메모리를 아끼려고 한 번에 하나씩
        for n in L: subprocess.run([sys.executable, __file__, out, n], creationflags=0x4000).returncode and print("!! 실패", n, flush=True)
