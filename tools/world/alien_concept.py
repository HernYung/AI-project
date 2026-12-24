"""외계 새 종 6종과 하이브, 낮춘 첨탑의 시안(점토 단계). 뼈대·굽기·FBX는 하지 않는다. 분류는 docs/proposals/06_외계종_갈래.md.
사용: bash gbf.sh alien_concept.py 출력폴더 이름…   이름: molter ripwing onearm gullet mound hanger hive spire compare
  이름 뒤에 :view 를 붙이면(예: molter:view) 저장된 .blend를 열어 그림만 다시 낸다. 끝나면 <출력>/<이름>/<이름>.blend 와 그림이 남는다.
짜임: 살은 creature_kit의 거리 함수(Body)로 빚는다. 갑각은 붙이지 않고 살을 솟게 해 만든다(skin의 crust) → 살과 갑각의 경계가 몸에서 갈라져 나온다.
  maw = 벌어진 입(파낸 속, 입술, 어긋난 이빨, 점액 실), sheet = 구멍 나며 늘어난 막, strand·drip = 늘어지는 점액.
좌표: 1 = 1m, 앞 +X, 위 +Z, 원점 = 땅에 닿는 가운데."""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creature_kit as ck
from creature_kit import *
A_ = sys.argv[sys.argv.index("--") + 1:]; ROOT, ITEMS = A_[0], A_[1:]
TMP = os.path.dirname(os.path.dirname(ROOT.rstrip("/"))); SUIT = TMP + "/astro/human/suit_player/suit_player_low.blend"; SHIP = "C:/코딩/게임개발/AI-project/game/Assets/World/Props/ship/ship_hull.fbx"
SC = 1.; B = None; STR = []; EX = []; rnd = random.Random(3)
def pol(r, a, z=0.): return V((r * math.cos(rad(a)), r * math.sin(rad(a)), z))
def jit(p, a): return V(p) + V((rnd.uniform(-a, a), rnd.uniform(-a, a), rnd.uniform(-a, a)))

# 재질은 alien_skin.py(갈래마다 색·표면·광택이 다르다)
import alien_skin as AS
LINE = dict(native="bare0", early="bare0", molter="shell", ripwing="wing", onearm="bare", gullet="long", mound="root", hanger="voice", hive="hive", spire="hive"); TEAL = dict(native=0., early=1.2, molter=.9, ripwing=.5, onearm=1., gullet=1.5, mound=.9, hanger=.6, hive=.8, spire=.8); DEEP = ("early", "onearm", "molter", "hanger"); MAWS = []; JNT = []; CALM = []; FOLD = []; FINE = []      # FOLD = 굵은 주름(자리, 축, 폭, 간격, 깊이, 깊은 쪽), FINE = 비늘이 잔 자리(얼굴)
KIND = "bare"

# ====================================================== 빚기 ======================================================
class Relief2(ck.Relief):
    """creature_kit의 붓을 큰 몸에서도 쓴다: 가까운 축의 방향을 몸 크기에 맞는 거리로 섞는다."""
    def __init__(s, o, body):
        s.o, s.P, s.N = o, getP(o), getN(o.data); Tg, _ = body.near(s.P); d = np.min(list(Tg.values()), 0); s.w = {k: np.exp(-np.maximum(v - d, 0) / (2.2 * o["h"])) for k, v in Tg.items()}; t = sum(s.w.values()) + 1e-9; s.w = {k: v / t for k, v in s.w.items()}
        n = len(s.P); L = []; dm = np.full(n, 9e9, F32)
        for k, (_, a, b) in BONES.items(): a, D = arr(a), arr(b) - arr(a); q = s.P - a; tt = np.clip(q @ D / (D @ D + 1e-9), 0, 1); dm = np.minimum(dm, np.linalg.norm(q - D * tt[:, None], axis=1))
        wt, ax, rv, u = np.zeros((n, 1), F32), np.zeros_like(s.P), np.zeros_like(s.P), np.zeros((n, 1), F32)
        for k, (_, a, b) in BONES.items():
            a, D = arr(a), arr(b) - arr(a); q = s.P - a; tt = np.clip(q @ D / (D @ D + 1e-9), 0, 1); q = q - D * tt[:, None]; e = np.exp(-(np.linalg.norm(q, axis=1) - dm) / (.03 * SC))[:, None]; l0 = CUM.get(k, 0.); wt += e; ax += e * unit(D); rv += e * q; u += e * (l0 + tt[:, None] * np.linalg.norm(D))
        s.axis = unit(ax); s.rv = rv / wt; s.u = u / wt
    def fiber(s, size, stretch=6, oct=3, seed=0, across=False):
        """축을 따라 길게 흐르는 결. 축이 휘어도 끊기지 않게, 축에서 뻗은 방향과 축을 따라간 길이로 잰다."""
        if KIND in ("root", "hive"): return s.fbm(size * 1.4, oct, seed, .4)      # 줄기가 여럿이면 축 좌표가 경계에서 급히 변해 나이테가 생긴다
        K = arr((.62, .55, .56)); return s.fbm(size, oct, seed, .25, s.rv / stretch + K * s.u if across else s.rv + K * s.u / stretch)
    def plates(s, size, seed=0, warp=.30):
        """갑각 조각: (가장자리 0 → 안쪽 1, 난수, 조각 가운데에서 축을 따라 앞뒤로 -1~1쯤)."""
        Q = s.P / size + warp * np.stack([noise(s.P / size * .9 + 5 * i, seed + i) for i in range(3)], 1); I = np.floor(Q).astype(np.int32); f1 = np.full(len(Q), 9., F32); f2 = f1.copy(); rd = np.zeros(len(Q), F32); off = np.zeros(len(Q), F32)
        for i in range(27):
            c = I + np.array([i % 3 - 1, i // 3 % 3 - 1, i // 9 - 1], np.int32); h = _hash_(c, seed); j = np.stack([_r_(h), _r_(h >> np.uint32(8)), _r_(h >> np.uint32(16))], 1); q = c + .05 + .9 * j - Q; d = np.linalg.norm(q, axis=1).astype(F32); m = d < f1; f2 = np.where(m, f1, np.minimum(f2, d)); f1 = np.where(m, d, f1); rd = np.where(m, _r_(h >> np.uint32(5)), rd); off = np.where(m, -(q * s.axis).sum(1), off)
        return np.clip((f2 - f1) * 1.4, 0, 1), rd, off
_hash_, _r_ = ck._hash, ck._r; CUM = {}
ck.Relief = Relief2
def begin(name, h, S, seed=3):
    global B, SC, rnd; start(name, f"{ROOT}/{name}"); STR.clear(); EX.clear(); CUM.clear(); SC = S; rnd = random.Random(seed); B = Body(h); MAWS.clear(); JNT.clear(); CALM.clear(); FOLD.clear(); FINE.clear(); global KIND; KIND = LINE[name]; AS.materials(KIND, S)
def tb(pts, r, k=None, tag="hide", cut=False, up=(0, 0, 1), n=5, ax=True):
    B.tube([tuple(p) for p in pts], r, SC * .05 if k is None else k, up, tag=tag, cut=cut, n=n)
    if ax and not cut:
        l = rnd.uniform(0, 40) * SC
        for a, b in zip(pts[:-1], pts[1:]): CUM[f"b{len(BONES)}"] = l; BONES[f"b{len(BONES)}"] = (None, V(a), V(b)); l += (V(b) - V(a)).length
def bl(c, r, k=None, tag="hide", rot=(0, 0, 0), cut=False): B.ball(tuple(c), r, SC * .05 if k is None else k, rot, tag=tag, cut=cut)
def basis(d):
    d = V(d).normalized(); s = d.cross(V((0, 0, 1))); s = (s if s.length > .05 else V((0, 1, 0))).normalized(); return d, s, s.cross(d)
def limb(pts, r, toes=3, tl=.2, spread=70, fwd=None, tag="hide", mus=3, claw=1., mat="bone"):
    """마른 팔다리: 뼈대 관 + 힘살 다발 + 불거진 관절 + 힘줄 + 발가락과 발톱. 힘살은 마디마다 무작위로 비틀려 좌우가 같지 않다."""
    P = [V(p) for p in pts]; tb(P, r, .10 * r[0], tag); JNT.extend((tuple(q), w * 1.5) for q, w in zip(P, r))
    for i in range(1, len(P) - 1): a_, b_ = (P[i] - P[i - 1]).normalized(), (P[i + 1] - P[i]).normalized(); FOLD.append((tuple(P[i]), tuple((a_ + b_).normalized()), r[i] * 1.15, r[i] * rnd.uniform(.38, .50), r[i] * .11, tuple((b_ - a_).normalized()) if (b_ - a_).length > .1 else None))      # 굽히는 관절: 굽힘에 직각인 굵은 주름, 안쪽이 깊다
    if len(P) > 2: FOLD.append((tuple(P[0].lerp(P[1], .12)), tuple((P[1] - P[0]).normalized()), r[0] * .9, r[0] * .5, r[0] * .07, None))
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; d, s, u = basis(b - a); q = (r[i] + r[i + 1]) / 2; ph = rnd.uniform(0, 360)
        for j in range(mus): t = rad(ph + 360 * j / mus + rnd.uniform(-25, 25)); o = s * math.cos(t) + u * math.sin(t); B.muscle(tuple(a.lerp(b, rnd.uniform(.0, .12)) + o * q * .55), tuple(a.lerp(b, rnd.uniform(.82, 1.)) + o * r[i + 1] * .5), q * rnd.uniform(.5, .72), tuple(o * q * .38), .12 * q, .85, rnd.uniform(.28, .45), tag=tag)
        if 0 < i: bl(P[i] - (P[i - 1] + P[i + 1] - 2 * P[i]).normalized() * r[i] * .35, r[i] * .95, r[i] * .4, tag)
    feet(P, r, toes, tl, spread, fwd, tag, claw, mat)
def crab(pts, r, toes=2, tl=.2, spread=30, fwd=None, spines=4):
    """갑각류 다리: 마디마다 뿌리가 잘록하고 끝이 나팔처럼 벌어진 통. 다음 마디는 그 안의 젖은 막에서 나온다(게 다리의 이음새). 바깥 등에 가시가 줄지어 있고 끝으로 갈수록 작다."""
    P = [V(p) for p in pts]
    l_ = rnd.uniform(0, 40) * SC
    for a, b in zip(P[:-1], P[1:]): CUM[f"b{len(BONES)}"] = l_; BONES[f"b{len(BONES)}"] = (None, a, b); l_ += (b - a).length
    for i in range(len(P) - 1):
        a, b, r0, r1 = P[i], P[i + 1], r[i], r[i + 1]; d, s, u = basis(b - a); L = (b - a).length; w = rnd.uniform(.03, .08) * L; q = lambda t, o=0.: tuple(a + d * L * t + u * (w * math.sin(math.pi * t) + o)); last = i == len(P) - 2
        B.tube([q(.05), q(.22), q(.60), q(.88), q(.97)], [(r0 * .60, r0 * .66), (r0 * .92, r0 * .98), (r1 * 1.12, r1 * 1.25), ((.8 if last else 1.42) * r1, (.8 if last else 1.55) * r1), ((.7 if last else 1.18) * r1, (.7 if last else 1.3) * r1)], r1 * .10, tuple(u), tag="plate", n=4)
        if not last: bl(b, r1 * .98, r1 * .12, "wet"); [bl(b + s * g * r1 * 1.0, r1 * .42, r1 * .15, "plate") for g in (1, -1)]
        for j in range(spines): t = .18 + .72 * (j + rnd.uniform(-.2, .2)) / spines; z = (r0 * (1 - t) + r1 * t); o = V(q(t)) + u * z * 1.0; l = z * rnd.uniform(.5, 1.1); horn([tuple(o - u * z * .15), tuple(o + u * l * .6 + d * l * .25), tuple(o + u * l + d * l * .75)], [z * .24, z * .15, z * .015], "b0", "bone", 6, 2)
    feet(P, r, toes, tl, spread, fwd, "plate", 1., "bone")
def flute(P, R_, n, q, turn=60, k=None, tag="hide"):
    """줄기 겉을 타고 오르는 가는 줄기들(무화과 공중뿌리처럼 서로 붙었다 떨어졌다 한다). 매끈한 관을 세로 골과 틈으로 쪼갠다."""
    P = [V(p) for p in P]
    for j in range(n):
        a = 360 * j / n + rnd.uniform(-14, 14); tw = rnd.uniform(-1, 1) * turn; L = []; W = []
        for i in range(len(P)):
            d, s, u = basis(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]); s = (V((0, 1, 0)) - d * d.y).normalized(); u = d.cross(s); t = rad(a + tw * i / (len(P) - 1) + rnd.uniform(-7, 7)); L.append(P[i] + (s * math.cos(t) + u * math.sin(t)) * R_[i] * rnd.uniform(.80, 1.10)); W.append(R_[i] * q * rnd.uniform(.65, 1.3))
        i0, i1 = rnd.choice((0, 0, 1)), len(P) - rnd.choice((0, 0, 1)); W[i1 - 1] *= .4; tb(L[i0:i1], W[i0:i1], (k or R_[0] * .10), tag, ax=j % 3 == 0)
def ringed(pts, r, step, w, gap=50, face=None, i0=0., i1=1., tag="plate"):
    """목구멍처럼 마디진 줄기: 축에 직각인 물렁뼈 고리가 차례로 두른다(숨통). 고리마다 기울기와 굵기가 다르고 한쪽이 트였다. face = 트인 쪽."""
    C, Q = spline([tuple(p) for p in pts], [(x, x) for x in r], 10); acc = 0.; n = len(C)
    for i in range(1, n - 1):
        acc += float(np.linalg.norm(C[i] - C[i - 1])); R_ = float(Q[i][0])
        if acc < step * R_ * .5 or not i0 <= i / n <= i1: continue
        if acc < step * R_ * rnd.uniform(.85, 1.15): continue
        acc = 0.; d = V(C[i + 1] - C[i - 1]).normalized(); e = V(face) if face else pol(1, rnd.uniform(0, 360)); e = e - d * e.dot(d); e = (e if e.length > .05 else d.orthogonal()).normalized(); s = d.cross(e); ph, tl = rnd.uniform(0, 6.28), rnd.uniform(.03, .14); g = gap * rnd.uniform(.7, 1.3); A = np.linspace(g / 2, 360 - g / 2, 11)
        tb([V(C[i]) + (e * math.cos(rad(a)) + s * math.sin(rad(a))) * R_ * rnd.uniform(.97, 1.05) + d * tl * R_ * math.sin(rad(a) + ph) for a in A], [w * R_ * rnd.uniform(.8, 1.15) * (.45 if j in (0, 10) else 1.) for j in range(11)], w * R_ * .7, tag, ax=False, n=3)
def feet(P, r, toes, tl, spread, fwd, tag, claw, mat):
    if not toes: return
    e = P[-1]; w = r[-1]; d = V(fwd) if fwd else (P[-1] - P[-2]); d = d.normalized(); up = V((0, 0, 1)) if abs(d.z) < .7 else V((1, 0, 0)); sd = up.cross(d).normalized()
    for j in range(toes):
        t = rad((j / max(toes - 1, 1) - .5) * spread * 2 + rnd.uniform(-8, 8)); q = (d * math.cos(t) + sd * math.sin(t)).normalized(); L = tl * rnd.uniform(.75, 1.2); k = e + q * L * .45 + up * L * .28; f = e + q * L - up * w * .3; tb([e, k, f], [w * .75, w * .5, w * .36], w * .3, tag, ax=False); horn([tuple(k.lerp(f, .7)), tuple(f + q * L * .35 + up * L * .10), tuple(f + q * L * .75 * claw - up * L * .22)], [w * .44, w * .30, w * .03], "b0", mat, 7, 3)
def strand(a, b, sag, r, n=14):
    """두 점 사이에 늘어진 점액 실: 끝은 퍼지고 가운데는 가늘며 방울이 맺힌다."""
    a, b = V(a), V(b); t = np.linspace(0, 1, n); C = np.array([a.lerp(b, x) - V((0, 0, sag * 4 * x * (1 - x))) for x in t]); q = r * (.13 + .87 * np.abs(2 * t - 1) ** 3.2)
    for _ in range(rnd.randint(0, 2)): q += r * rnd.uniform(.2, .45) * np.exp(-((t - rnd.uniform(.25, .75)) / .05) ** 2)
    STR.append((C, q))
def drip(p, L, r, n=12):
    t = np.linspace(0, 1, n); w = rnd.uniform(-1, 1) * L * .07; C = np.array([V(p) + V((w * math.sin(5 * x), w * math.sin(4 * x + 1), r * .6 - L * x)) for x in t]); STR.append((C, r * (1.0 * (1 - t) ** 3.2 + .13) + r * .42 * np.exp(-((t - .93) / .06) ** 2)))
def flush():
    if not STR: return
    P, F = [], []; k = 7
    for C, q in STR:
        U = unit(np.gradient(C, axis=0)); S = side_of(U, (.3, .8, .4)); W = np.cross(U, S); o = len(P); m = len(C); P += [C[i] + q[i] * (S[i] * math.cos(6.2832 * j / k) + W[i] * math.sin(6.2832 * j / k)) for i in range(m) for j in range(k)]; F += [(o + i * k + j, o + i * k + (j + 1) % k, o + (i + 1) * k + (j + 1) % k, o + (i + 1) * k + j) for i in range(m - 1) for j in range(k)] + [tuple(o + j for j in range(k))[::-1], tuple(o + (m - 1) * k + j for j in range(k))]
    EX.append(obj("slime", P, F, "st_slime")); STR.clear()
def drips(L, n, len_, r, nz=-.35, zmin=.0, sel=None, seed=1):
    """아래를 보는 겉면에서 방울져 늘어진다. 한 자리에 굵은 것 하나와 가는 것 몇이 모인다."""
    g = np.random.default_rng(seed); L = L if isinstance(L, list) else [L]
    if not L: return
    P = np.concatenate([getP(o) for o in L]); N = np.concatenate([getN(o.data) for o in L]); ok = (N[:, 2] < nz) & (P[:, 2] > zmin)
    if sel is not None: ok &= sel(P)
    Q = P[ok]
    if not len(Q): return
    for i in g.integers(0, len(Q), n):
        c = Q[i]; l = len_ * g.uniform(.35, 1.3); l = min(l, c[2] * .97); drip(c, l, r * g.uniform(.6, 1.2)); near = Q[np.abs(Q - c).max(1) < .10 * SC]
        for j in g.integers(0, len(near), g.integers(1, 4)): drip(near[j], min(l * g.uniform(.15, .6), near[j][2] * .95), r * g.uniform(.3, .6))
def tusk(pts, r, seed=0, k=56, n=26, mat="bone", name="rib"):
    """큰 뼈 갈비: 길이로 난 얕은 홈, 마디 혹, 이 빠진 자리, 닳고 부러진 끝. 살 속 뿌리에서 시작한다."""
    q = spline([tuple(p) for p in pts], r, n); C, w = arr(q[0]), arr(q[1]).ravel(); m = len(C); U = unit(np.gradient(C, axis=0)); S = side_of(U, (0, 0, 1)); W = np.cross(U, S); a = np.linspace(0, 2 * np.pi, k, endpoint=False); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; r0 = float(w.max())
    aa, ll = np.meshgrid(a, l); X = np.stack([np.cos(aa) * 1.0, np.sin(aa) * 1.0, ll / r0], -1).reshape(-1, 3); nz = lambda s, z, o: noise((X * arr((s, s, z)) + seed * 7.3 + o).astype(F32), seed + o).reshape(aa.shape)
    big, flu, kn, fin = nz(.9, .45, 1), nz(4.2, .22, 2), nz(1.6, 1.5, 3), nz(6., 4., 4); chip = sm(.42, .62, nz(1.7, 1.1, 5)); d = 1 + .13 * big + .055 * flu + .07 * kn + .018 * fin - .085 * chip; rr = w[:, None] * d
    P = C[:, None] + rr[..., None] * (S[:, None] * np.cos(aa)[..., None] * .88 + W[:, None] * np.sin(aa)[..., None]); F = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(m - 1) for j in range(k)] + [tuple(range(k)), tuple((m - 1) * k + j for j in range(k))]
    o = obj(name, P.reshape(-1, 3), F, mat, {"t": np.repeat(np.linspace(0, 1, m), k), "pe": .5 - .40 * chip.ravel()}); EX.append(o); return o
def sheet(A, C, nu=56, nv=26, sag=0., mat="st_slime", th=.006, cells=26, web=.5, tear=0., seed=1, bulge=(0, 0, 0)):
    """선 A와 C 사이에 늘어난 막. 구멍이 숭숭 뚫려 가운데는 실만 남는다. web = 남는 살의 폭(0~1), tear > 0이면 선의 끝(u=1) 쪽이 찢긴다."""
    g = np.random.default_rng(seed); A, C = (spline([tuple(p) for p in q], [0] * len(q), 12)[0] for q in (A, C)); f = lambda q: np.stack([np.interp(np.linspace(0, 1, nu + 1), np.linspace(0, 1, len(q)), q[:, i]) for i in range(3)], 1); A, C = f(A), f(C); v = np.linspace(0, 1, nv + 1)[None, :, None]; G = A[:, None] * (1 - v) + C[:, None] * v; h = 4 * v * (1 - v); G = G + h * arr(bulge) - np.array((0, 0, 1.)) * sag * h
    wid = np.linalg.norm(A - C, axis=1).mean(); le = np.linalg.norm(np.diff(A, axis=0), axis=1).sum(); asp = le / max(wid, 1e-6); uu, vv = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij"); X = np.stack([uu * asp, vv * .55], -1); K = np.stack([g.uniform(0, asp, cells), g.uniform(0, .55, cells)], 1); d = np.sort(np.linalg.norm(X[:, :, None] - K, axis=-1), -1); e = (d[..., 1] - d[..., 0]) / (d.mean() * .35 + 1e-6)
    edge = np.abs(2 * vv - 1); w = web * (.35 + 1.6 * edge ** 2.5); w = w + (tear == 0) * 0 - tear * sm(.45, 1.05, uu + .25 * noise(np.stack([uu * 9, vv * 7, uu * 0 + seed], -1).reshape(-1, 3), seed).reshape(uu.shape)); keep = e < np.maximum(w, 0) if tear == 0 else (e > .12 * tear) & (w > .0) | (e < w)
    G = G + (noise((G / (wid * .22)).reshape(-1, 3), 4).reshape(uu.shape)[..., None]) * wid * .035; I = lambda i, j: i * (nv + 1) + j; F = [(I(i, j), I(i + 1, j), I(i + 1, j + 1), I(i, j + 1)) for i in range(nu) for j in range(nv) if keep[i, j] and keep[i + 1, j] and keep[i + 1, j + 1] and keep[i, j + 1]]
    if not F: return
    fs = {(f_[0] // (nv + 1), f_[0] % (nv + 1)): f_ for f_ in F}; seen = {q for q in fs if q[1] in (0, nv - 1)}; todo = list(seen)          # 양쪽 선에 이어진 것만 남긴다
    while todo:
        i, j = todo.pop()
        for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if q in fs and q not in seen: seen.add(q); todo.append(q)
    F = [fs[q] for q in seen]
    if not F: return
    us = np.unique(np.array(F)); mp = {int(a): i for i, a in enumerate(us)}; o = obj("sheet", G.reshape(-1, 3)[us], [tuple(mp[i] for i in f_) for f_ in F], mat, {"t": uu.ravel()[us], "rib": edge.ravel()[us]}); m = o.modifiers.new("s", "SMOOTH"); m.iterations = 4; m.factor = .5; m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = th; m.offset = 0; m = o.modifiers.new("u", "SUBSURF"); m.levels = m.render_levels = 1; EX.append(o); return o
def maw(c, d, up, a, b, dep, n, L, rows=2, lip=.22, web=6, tag="wet", bite=.15):
    """벌어진 입. c 가운데, d 바깥 방향, up 긴 축, a·b 옆·위 반폭, dep 깊이. 이빨은 크기와 기울기가 제각각이고 몇 개는 빠졌다."""
    MAWS.append((tuple(c), max(a, b), min(a, b))); c, d = V(c), V(d).normalized(); u = V(up); u = (u - d * u.dot(d)).normalized(); s = u.cross(d); g = min(a, b); at = lambda t, k=1., z=0.: c + s * a * k * math.cos(t) + u * b * k * math.sin(t) + d * z
    R = [at(6.2832 * i / 11, rnd.uniform(.98, 1.22), rnd.uniform(-.3, .25) * g) for i in range(11)]; tb(R + R[:2], [g * lip * rnd.uniform(.7, 1.3) for _ in range(13)], g * .22, tag, ax=False, n=3)
    B.tube([tuple(c + d * dep * .6), tuple(c), tuple(c - d * dep * .45), tuple(c - d * dep)], [(a * 1.0, b * 1.0), (a * .95, b * .95), (a * .72, b * .72), (a * .3, b * .3)], g * .12, tuple(u), tag=tag, cut=True, n=4)
    for r in range(rows):
        for i in range(n):
            if rnd.random() < .13: continue
            t = 6.2832 * (i + .5 * (r % 2) + rnd.uniform(-.25, .25)) / n; l = L * rnd.uniform(.45, 1.35) * (1 - .22 * r); q = at(t, 1.04 - .10 * r, -dep * .20 * r); w = (c - at(t)).normalized(); l = min(l, 1.15 * g) if r else l; k = l * .078 + g * .02; lean = V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * l * .10; o_ = rnd.uniform(.35, .75); horn([tuple(q - w * l * .15 - d * l * .12), tuple(q + w * l * .22 + d * l * o_ * .7 + lean * .5), tuple(q + w * l * (.46 + bite) + d * l * o_ + lean), tuple(q + w * l * (.72 + bite) + d * l * o_ * .85 + lean)], [k, k * .80, k * .45, k * .04], "b0", "tooth", 8, 4)
    for _ in range(web): t = rnd.uniform(.25, 2.9); strand(at(t, .9, rnd.uniform(-.2, .2) * dep), at(-t + rnd.uniform(-.5, .5), .9, rnd.uniform(-.2, .2) * dep), g * rnd.uniform(0, .25), g * rnd.uniform(.05, .13))
def socket(c, r, look, lid=1.7, brow=0., tag="hide"):
    """눈: 살두덩을 돋우고 파낸 뒤 눈알을 묻고, 위아래 눈꺼풀이 눈알을 덮는다. brow > 0이면 눈두덩 뼈가 눈 위로 튀어나온다. 눈 둘레는 큰 조각을 잠재우고 잔주름만 둔다."""
    c, d = V(c), V(look).normalized(); bl(c, r * lid, r * .8, tag); bl(c + d * r * 1.15, r * 1.02, r * .25, cut=True); CALM.append((tuple(c), r * 1.8)); E = c + d * r * .42; EYES.append((tuple(E), r, tuple(d))); _, s, u = basis(d)
    if u.z < 0: s, u = -s, -u
    arc = lambda el, k, n=7: [E + (d * math.cos(rad(a)) * math.cos(rad(el * math.cos(rad(a)))) + s * math.sin(rad(a)) + u * math.sin(rad(el * math.cos(rad(a)) + 4))) * r * k for a in np.linspace(-78, 78, n)]
    tb(arc(40, 1.10), [max(.34 * r, 1.25 * B.h)] * 7, r * .10, tag, ax=False, n=3); tb(arc(-46, 1.08), [max(.28 * r, 1.2 * B.h)] * 7, r * .10, tag, ax=False, n=3)
    if brow: tb([c + s * r * g * 1.9 + u * r * (1.42 - .30 * abs(g)) + d * r * (.80 - .75 * abs(g)) for g in (-1, -.4, .3, 1)], [r * .32 * brow, r * .85 * brow, r * .90 * brow, r * .30 * brow], r * 1.2, ax=False, n=3)
    FOLD.append((tuple(c - u * r * 2.2 + d * r * .5), tuple(u), r * 1.4, max(r * .62, 5 * B.h), r * .16, None))
EYES = []
def skin(crust=None, plate=.17, thick=.035, flesh=1., glow=None, glowv=None, smooth=2, miss=.16, big=.022, wound=None, inner=None, lipw=(.060, .015), bare=None):
    """몸을 그물로 만들고 조각한다. crust(R) = 갑각·굳은살이 자라는 세기(0쯤이 경계). glow(R) = 청록 핏줄이 비치는 자리(0~1). wound(R) = 입 말고도 젖어 있는 자리.
    결의 종류와 세기는 갈래마다 다르다(alien_skin.SHAPE). 주름은 관절에 모이고, 젖음(damp)은 입과 상처, 그 둘레의 접힌 골에만 준다."""
    S = SC; o = B.mesh(smooth=smooth); K = {}; H = AS.SHAPE[KIND]
    def masks(R):
        for q_ in B.ops:                                                                                                               # 파낸 속(tag=wet)은 살 겉이 아니라 속살이다
            if not q_["cut"] or q_["tag"] != "wet": continue
            i_ = np.nonzero(((R.P > q_["lo"] - .1 * S) & (R.P < q_["hi"] + .1 * S)).all(1))[0]
            if len(i_): x_ = np.zeros(len(R.P), F32); x_[i_] = sm(lipw[0] * S, lipw[1] * S, np.abs(np.asarray(q_["f"](R.P[i_])).reshape(len(i_), -1)[:, 0])); R.w["wet"] = np.maximum(R.w.get("wet", 0), x_)
        if bare: R.w["raw"] = np.maximum(R.w.get("raw", 0), bare(R)).astype(F32)
        if inner: R.w["wet"] = np.maximum(R.w.get("wet", 0), inner(R))
        w = R.w.get("wet", 0) + R.w.get("sac", 0) + R.w.get("creep", 0) + R.w.get("raw", 0); pl = R.w.get("plate", 0); q = (crust(R) if crust else R.N[:, 2] * .8 - .2) + .55 * R.fbm(.34 * S, 3, 5, .6); e, rd, off = R.plates(plate * S, 11); e2, rd2, _ = R.plates(plate * .30 * S, 17); z = np.zeros(len(R.P), F32)
        c = np.minimum(sm(-.1, .55, q), np.where(rd < 1 - miss, e * 1.7, 0)) - 2 * w; c = np.maximum(c, np.minimum(sm(.05, .6, q - .15), np.where(rd >= 1 - miss, e2 * (rd2 > .45), 0)) * .8 - 2 * w); c = np.maximum(c, sm(.35, .95, pl) * (.62 + .1 * R.fbm(.1 * S, 2, 61))); c = c + .16 * R.fbm(.05 * S, 3, 8) * (c > .02); cr = sm(.10, .20, c); rough = sm(-.35, .25, R.fbm(.12 * S, 2, 44))
        J = z.copy(); calm = z.copy(); near = z.copy()
        for c_, r_ in JNT: J = np.maximum(J, np.exp(-((R.P - arr(c_)) ** 2).sum(1) / r_ ** 2))
        for c_, r_ in CALM: calm = np.maximum(calm, np.exp(-((R.P - arr(c_)) ** 2).sum(1) / r_ ** 2))
        for c_, a_, b_ in MAWS: near = np.maximum(near, sm(a_ * 1.5, a_ * .85, np.linalg.norm(R.P - arr(c_), axis=1)))
        fd = z.copy(); dp = z.copy()
        for c_, ax_, wd_, st_, dp_, sd_ in FOLD:
            i_ = np.nonzero(np.linalg.norm(R.P - arr(c_), axis=1) < 3.2 * wd_)[0]
            if not len(i_) or not H["wr"]: continue
            T = R.__class__.__new__(R.__class__); T.__dict__.update(R.__dict__); T.P, T.N = R.P[i_], R.N[i_]; g_ = -T.folds(c_, ax_, wd_, max(st_, 5 * B.h), False, sd_) * (.35 + .65 * sm(-.45, .15, T.fbm(max(st_, 5 * B.h) * 2.2, 2, 88))); fd[i_] = np.maximum(fd[i_], g_); dp[i_] = np.maximum(dp[i_], g_ * dp_ * H["wr"])
        fine = z.copy()
        for c_, r_ in FINE: fine = np.maximum(fine, np.exp(-((R.P - arr(c_)) ** 2).sum(1) / r_ ** 2))
        crs = np.clip(.45 + 1.3 * R.fbm(.55 * S, 2, 64) + .35 * J + .25 * R.N[:, 2] - 1.1 * fine, 0, 1); pe_, pr_, _ = R.plates(max(.060 * S, 5.5 * B.h), 71, .5); K.update(dp=dp, crs=crs, pe=pe_, pr=pr_); fold = fd; dm = np.clip(R.w.get("wet", 0) * 1.1 + near * (.25 + .5 * fold) + (np.clip(wound(R), 0, 1) if wound else 0) + .35 * R.w.get("raw", 0), 0, 1); K.update(cr=cr, rd=rd, e=e, off=off, pl=pl, J=J, calm=calm); u = R.u[:, 0] if np.ndim(R.u) > 1 else R.u
        return dict(**(dict(raw=np.clip(R.w["raw"], 0, 1)) if bare else {}), wet=np.clip(R.w.get("wet", 0) * np.ones(len(R.P), F32), 0, 1), fib=sm(-.6, .7, R.fiber(.030 * S, 12, 2, 3)), crust=cr, rim=cr * (1 - sm(.18, .30, c + .10 * R.fbm(.05 * S, 2, 4))) * rough, pe=np.where(pl > .4, .5 + .3 * R.fbm(.1 * S, 2, 5), e), jnt=np.clip(J + .5 * sm(.05, .5, R.fbm(.3 * S, 2, 23)), 0, 1), damp=dm, glow=np.clip(glow(R), 0, 1) * (1 - np.clip(w - R.w.get("raw", 0), 0, 1)) if glow else z, fold=np.clip(fd, 0, 1), crs=crs * min(1., H["poly"]), pol=pe_, q0=R.rv[:, 0], q1=R.rv[:, 1], q2=R.rv[:, 2], qu=u)
    def f(R):
        w, sc, cr, J = R.w.get("wet", 0), R.w.get("sac", 0) + .6 * R.w.get("creep", 0), K["cr"], K["J"]; al = R.fiber(.11 * S, 8, 2, 3)
        v = np.clip(1 - np.abs(R.fbm(.20 * S, 2, 21, .7)) * 1.6, 0, 1) ** 9; ew, rw, _ = R.plates(.050 * S, 31); wt = sm(.15, .9, ew) * (rw > .58) * sm(.05, .45, R.fbm(.42 * S, 2, 33))
        d = flesh * S * (H["mus"] * al * (1 - .6 * J) + H["poly"] * K["crs"] * (.0050 * (sm(.0, .24, K["pe"]) - 1) + .0026 * (K["pr"] - .5)) + H["ven"] * v + H["wart"] * wt) * (1 - .8 * sc) * (1 - cr) - K["dp"] * (1 - cr) * (1 - np.clip(w + sc, 0, 1)) + R.w.get("raw", 0) * S * .010 * R.fiber(.060 * S, 7, 2, 41) + big * S * R.fbm(.34 * S, 2, 2, .5) + w * S * .009 * H.get("lip", 1.) * R.fiber(.06 * S, 4, 2, 9, across=True)
        d = d + cr * S * (thick * (.45 + .6 * K["rd"] + .55 * np.clip(K["off"], -.7, .7) * (1 - K["pl"])) + .008 * R.fbm(.09 * S, 3, 14)) - .006 * S * np.exp(-((cr - .12) / .12) ** 2) * (1 - w)
        return d * (1 - .85 * K["calm"])
    sculpt(o, B, f, masks)
    for c, r, d in EYES: eye(c, r, d, "b0")
    EYES.clear(); return o
def row(pts, n, L, d, r=.07, spread=.25):
    """턱을 따라 난 이빨 한 줄: 안쪽에서 길고 끝에서 짧다."""
    C, _ = spline([tuple(p) for p in pts], [0] * len(pts), 12); d = V(d).normalized()
    for i in range(n):
        if rnd.random() < .1: continue
        p = V(C[int((i + .5) / n * (len(C) - 1))]); l = L * rnd.uniform(.55, 1.25) * (.55 + .6 * math.sin(math.pi * (i + .7) / (n + .5))); q = (d + V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * spread).normalized(); b = V((-.25, 0, 0)) * l; horn([tuple(p - q * l * .2), tuple(p + q * l * .45 - b * .3), tuple(p + q * l + b)], [l * r * 1.5, l * r, l * r * .08], "b0", "tooth", 7, 3)
def husk(rows, t=.03, nu=22, nv=12, rough=.05, tooth=0., vein=None, **kw):
    """자란 큰 판. 가장자리가 깨지고 뒤틀려 있다."""
    sh = shell(rows, "b0", t, 60, 32, inner=True, tooth=tooth, **kw); o = sh.o; P = getP(o); A = np.empty(len(P), F32); o.data.attributes["pv"].data.foreach_get("value", A); C_ = np.empty(len(P), F32); o.data.attributes["pu"].data.foreach_get("value", C_); nz = noise(P / (rows[1][2] * .5), 7); P = P + getN(o.data) * (t * (.16 * np.sin(A * 17 + nz * 1.2) * (1 - A * A) + .22 * np.abs(np.sin(C_ * 8 + 2.4 * A * A + nz)) ** 6))[:, None]; w = max(r_[2] for r_ in rows); Q = P / (w * .55); off = np.stack([noise(Q, 40 + i) for i in range(3)], 1) * w * rough + np.stack([noise(Q * 3.7, 50 + i) for i in range(3)], 1) * w * rough * .4; setP(o, P + off); C = np.array([r_[0] for r_ in rows]); q = np.ones(len(P), F32); [setA(o, k, q * v) for k, v in dict(pl=float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum()) / 2, sd=rnd.random(), vm=0., va=0., vb=1.).items()]
    return o
def puddle(c, r, seed=1):
    g = np.random.default_rng(seed); r = r * .62; n = 64; ph = g.random(5) * 6.28; P = [V((c[0], c[1], .012 * SC))]; F = []
    for k, z in ((.5, .012), (.88, .010), (1., .0)): P += [V((c[0], c[1], z * SC)) + pol(r * k * (1 + sum(.16 / (m + 1) * math.sin((m + 2) * a + ph[m]) for m in range(5))), math.degrees(a)) for a in np.linspace(0, 6.2832, n, endpoint=False)]
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + k * n + i, 1 + (k + 1) * n + i, 1 + (k + 1) * n + (i + 1) % n, 1 + k * n + (i + 1) % n) for k in (0, 1) for i in range(n)]; EX.append(obj("puddle", P, F, "st_wet"))

# ====================================================== 그림 ======================================================
def append(fn, want):
    with bpy.data.libraries.load(fn) as (a, b): b.objects = [n for n in a.objects if want(n)]
    L = [o for o in b.objects if o]; [bpy.context.scene.collection.objects.link(o) for o in L if o.name not in bpy.context.scene.collection.objects]; return L
def human(at, yaw=0.):
    """크기 견줄 우주인(만들어 둔 강화복). 없으면 막대."""
    try: L = append(SUIT, lambda n: True); L = [o for o in L if o.type == "MESH" and not o.name.startswith(("st_", "clay"))]
    except Exception as e: log("사람 못 불러옴", e); L = []
    if not L: L = [obj("st_man", *_box(.22, .16, 1.85), None)]
    r = bpy.data.objects.new("st_hum", None); bpy.context.scene.collection.objects.link(r)
    for o in L:
        if o.parent not in L: o.parent = r
        o.name = "st_h_" + o.name
    r.location = at; r.rotation_euler = (0, 0, rad(yaw)); return r
def _box(a, b, h): P = [(x, y, z) for z in (0, h) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]; return P, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def light(c, R, sky=(.60, .565, .52), power=1., sun=3.2, ground=(150, 122, 90), rim=1.):
    """먼지 낀 낮은 해. 뒤에서 찬 빛이 윤곽과 젖은 윤을 살린다."""
    S = bpy.context.scene; O = bpy.data.objects; [O.remove(o) for o in list(O) if o.type in ("LIGHT", "CAMERA") or o.name.startswith("st_ground")]; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; w = bpy.data.worlds.get("pv") or bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*sky, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55 * power; S.world = w
    l = O.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = sun; l.data.angle = .03; l.data.color = (1, .88, .72); l.rotation_euler = (V((0, 0, 0)) - V((.55, -.8, .85))).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l)
    for d, e, sz, col in (((-1.1, .9, .9), 95 * rim, .9, (.66, .82, 1)), ((-.9, -1.1, .35), 22, 1.1, (.75, .85, 1)), ((1.4, -.2, .5), 20, .8, (1, .9, .8))): l = O.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e * R * R; l.data.size = sz * R; l.data.color = col; l.location = V(c) + V(d) * R * 2; l.rotation_euler = (V(c) - l.location).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l)
    if ground:
        g = 60 * R; o = obj("st_ground", [(-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0)], [(0, 1, 2, 3)]); m = bpy.data.materials.get("st_g") or bpy.data.materials.new("st_g"); s = Sh(m); b = s.n("ShaderNodeBsdfPrincipled"); bp = s.n("ShaderNodeBump"); k = R * .35; q = s.noise(k, 8); s.l(s.scale(lin(ground), s.add(1., s.var(q, 1.2))), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .95; bp.inputs["Distance"].default_value = 1.; s.l(s.mul(s.noise(k * .3, 8, off=3), k * .10), bp.inputs["Height"]); s.l(bp.outputs[0], b.inputs["Normal"]); s.l(b.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0]); o.data.materials.append(m)
    cam = O.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); S.camera = cam; cam.data.clip_start = .02; cam.data.clip_end = 400 * R; S.render.image_settings.file_format = "JPEG"; S.render.image_settings.quality = 92
def save(): bpy.ops.wm.save_as_mainfile(filepath=f"{ck.OUT}/{ck.NAME}.blend", compress=True)
def cheap(n):
    """메모리를 아끼는 그리기: OptiX와 그 잡음 지우개는 드라이버가 몇 GB를 잡으므로 CUDA와 OIDN(CPU)을 쓴다."""
    S = gpu(n); pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "CUDA"; pf.get_devices(); [setattr(d, "use", d.type == "CUDA") for d in pf.devices]; S.cycles.denoiser = "OPENIMAGEDENOISE"; S.cycles.denoising_use_gpu = False; S.cycles.denoising_prefilter = "FAST"; S.cycles.use_auto_tile = True; S.cycles.tile_size = 512; S.render.use_persistent_data = False; S.cycles.max_bounces = 6; S.cycles.transmission_bounces = 6; return S
def run(name):
    name, mode, only = (name.split(":") + ["", ""])[:3]; make, c, R, man, shots = SET[name]; shots = [s for s in shots if not only or s[0] in only]; global SC
    if mode == "view" and os.path.getmtime(f"{ROOT}/{name}/{name}.blend") < os.path.getmtime(__file__): mode = ""; log("낡은 모델이라 다시 만든다", name)
    if mode == "view": ck.NAME, ck.OUT = name, f"{ROOT}/{name}"; bpy.ops.wm.open_mainfile(filepath=f"{ck.OUT}/{name}.blend"); SC = bpy.context.scene["sc"]; AS.materials(LINE[name], SC)
    else: make(); flush(); bpy.context.scene["sc"] = SC; log(name, "점", sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH"))
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("st_h")]; mode or save(); cheap(48 if mode == "clay" else 96); AS.finish(SC, TEAL.get(name, 1.), name in DEEP); mode or save(); dark = name == "hanger" and mode != "clay"
    v = np.concatenate([getP(o) for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith(("sheet", "drip", "strand", "tunnel", "puddle", "slab", "core", "print"))]); log("크기", name, "길이·폭·높이(m)", np.ptp(v, axis=0).round(2), "맨 위", float(v[:, 2].max()).__round__(2))
    mem("그리기 전")
    if man: human(*man); shrink(512); mem("사람 불러옴")
    light(c, R, rim=.35 if LINE[name][:4] == "bare" else 1., sun=0. if dark else 3.4, ground=None if name == "hanger" else (150, 122, 90))
    if mode == "clay": clay(shots); return
    if dark:
        S = bpy.context.scene; bpy.data.worlds["pv"].node_tree.nodes["Background"].inputs[1].default_value = .02
        for p, to, e, sz, col in (((3.6, -1.6, 1.5), (0, 0, 2.2), 125, .5, (1, .95, .88)), ((-4.2, 1.2, 2.6), (0, 0, 2.2), 190, 1.4, (.50, .88, .95)), ((-6.5, -1.2, .7), (-4, 0, 3), 70, .8, (.62, .42, 1)), ((1.6, 2.2, 3.0), (0, 0, 2.4), 60, .5, (.7, .85, 1))): l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.visible_camera = l.visible_transmission = False; l.data.energy = e; l.data.size = sz; l.data.color = col; l.location = p; l.rotation_euler = (V(to) - V(p)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l)
    for fn, at, frm, dist, res, lens in shots: shot(fn, at, frm, dist, res, lens); mem(f"{name} {fn}")
    if name == "hive": section()
    mem(name); log("그림", name)
def clay(shots):
    """질감을 보기 전에 모양만 판정한다: 회색 모델(g_*)과 검은 실루엣(k_*). 저장된 .blend는 건드리지 않는다."""
    S = bpy.context.scene; [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith(("tunnel", "slime", "puddle", "print"))]; vl = bpy.context.view_layer
    for tag, em in (("g_", 0), ("k_", 1)):
        m = bpy.data.materials.new("st_" + tag); s = Sh(m); b = s.n("ShaderNodeEmission" if em else "ShaderNodeBsdfPrincipled"); b.inputs[0].default_value = (.0, .0, .0, 1) if em else (.36, .35, .34, 1); s.l(b.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0])
        if em: [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("st_ground")]
        else: b.inputs["Roughness"].default_value = .75
        vl.material_override = m
        for f_, at, frm, dist, res, lens in shots: (em and f_ == "b") or shot(tag + f_, at, frm, dist, (res[0] * 7 // 10, res[1] * 7 // 10), lens)
def section():
    """하이브를 길(입구 → 목길 → 큰 방 → 굴뚝)을 따라 세로로 잘라 본 그림. 카메라의 가까운 면으로 자르고, 뒷면은 단면 색으로 칠한다."""
    for m in bpy.data.materials:
        if m.name.startswith("st_") or not m.use_nodes: continue
        nt = m.node_tree; o = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not o or not o.inputs[0].links: continue
        g, e, x = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixShader"); e.inputs[0].default_value = (.055, .010, .014, 1); s = o.inputs[0].links[0].from_socket; nt.links.new(g.outputs["Backfacing"], x.inputs[0]); nt.links.new(s, x.inputs[1]); nt.links.new(e.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0])
    S = bpy.context.scene
    for p, w, c in (((-2, 1, 26), 5e4, (1, .62, .50)), ((30, -6, 13), 9e3, (1, .7, .55)), ((5, -1, 62), 7e3, (.5, 1, .9)), ((1, 0, 45), 8e3, (.5, 1, .9)), ((8, -1.5, 88), 6e3, (.5, 1, .9)), ((50, -11, 14), 9e3, (1, .8, .65))): l = bpy.data.objects.new("l", bpy.data.lights.new("l", "POINT")); l.data.energy = w; l.data.color = c; l.data.shadow_soft_size = 2; l.location = p; S.collection.objects.link(l)
    d = V((-.207, -.978, 0)).normalized(); D = 340; at = V((14, -3, 50)); S.camera.data.clip_start = D - 1.; shot("s", at, d, D, L9, 50); S.camera.data.clip_start = .02
def bring(fn, at, yaw=0., skip=("st_",)):
    """저장된 것을 통째로 불러 한 자리에 놓는다. 가장 낮은 곳을 땅에 맞춘다(밑이 묻히는 것은 ground=False 대신 그대로 둔다)."""
    L = append(fn, lambda n: not n.startswith(skip)); r = bpy.data.objects.new("grp", None); bpy.context.scene.collection.objects.link(r)
    for o in list(L):
        if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o); L.remove(o); continue
        if o.parent is None: o.parent = r
    bpy.context.view_layer.update(); r.location = at; r.rotation_euler = (0, 0, rad(yaw)); return r, L
def shrink(n):
    """그림을 한 장씩 열어 n 픽셀로 줄인다. 큰 텍스처를 한꺼번에 올리면 메모리를 8GB까지 쓴다(같은 PC에 라이브 서버가 돈다)."""
    for im in list(bpy.data.images):
        if im.source == "FILE" and max(im.size) > n: k = n / max(im.size); im.scale(max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k)))
def ship_proxy(n=60000):
    """지금 함선(ship_hull.fbx)의 저해상도 대용: 면을 줄이고 그림 없이 두 색만 칠해 ship.json의 자리에 놓는다. 비교 그림에만 쓴다. 배를 깔고 추락한 자세(코 3도, 옆 2도, 1.5m 파묻힘)라 착륙 다리는 crash_site.py처럼 뺀다."""
    import json
    r = bpy.data.objects.new("grp", None); bpy.context.scene.collection.objects.link(r); old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=SHIP, use_anim=False, use_image_search=False); bpy.context.view_layer.update(); N = [o for o in bpy.data.objects if o not in old]; mt = mat_ship(); LIB = {}; L = []
    J = json.load(open(os.path.dirname(SHIP) + "/Source~/ship.json", encoding="utf-8")); by = {q["name"]: q for q in J["nodes"]}; nm = {o.name.split(".")[0].removeprefix("M_"): o for o in N if o.type == "MESH"}; tot = sum(len(o.data.polygons) for o in nm.values())
    for k, o in nm.items():
        if k.startswith("leg_"): continue
        if tot > n and len(o.data.polygons) > 200: o.modifiers.new("d", "DECIMATE").ratio = n / tot
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.transform(o.matrix_world); me.materials.clear(); me.materials.append(mt); LIB[k] = me
    for o in N: bpy.data.objects.remove(o)
    def mw(q):
        p, w, s = q["pos"], q["rot"], q["scale"]; m = Matrix.LocRotScale(V((-p["x"], -p["z"], p["y"])), Quaternion((w["w"], w["x"], w["z"], -w["y"])), V((s["x"], s["z"], s["y"]))); return mw(by[q["parent"]]) @ m if q["parent"] else m
    T = Matrix.Rotation(rad(-3), 4, "X") @ Matrix.Rotation(rad(2), 4, "Y") @ Matrix.Translation((0, 0, -4.6 - 1.5))                          # 선체 바닥은 원래 z 4.6
    for q in J["nodes"]:
        if q["mesh"] in LIB: o = bpy.data.objects.new("ship_" + q["name"], LIB[q["mesh"]]); bpy.context.scene.collection.objects.link(o); o.parent = r; o.matrix_basis = T @ mw(q); L.append(o)
    bpy.context.view_layer.update(); log("함선 조각", len(L), sorted(LIB)); mem("함선 대용"); return r, L
def mat_ship():
    m = bpy.data.materials.new("st_ship"); s = Sh(m); b = s.n("ShaderNodeBsdfPrincipled"); s.l(s.mix(s.ramp(s.noise(3., 5), .45, .6), lin((104, 100, 90)), lin((66, 64, 58))), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .7; b.inputs["Metallic"].default_value = .3; s.l(b.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0]); return m
def compare(only="w"):
    """크기 비교. 한 번에 한 장만, 그 그림에 나오는 것만 불러 그린다(물리 3GB를 넘지 않게). w = 하이브·첨탑·함선·사람, m = 첨탑과 사람, g = 하이브 입구와 사람."""
    start("compare", f"{ROOT}/compare"); gpu(64); view = V((1, -.55, 0)).normalized(); side = V((.55, 1, 0)).normalized()                # side = 화면 오른쪽
    if only in "wg": bring(f"{ROOT}/hive/hive.blend", (0, 0, 0)); human((92, 2, 0), 160)
    if only in "wm": bring(f"{ROOT}/spire/spire.blend", side * 128); human(tuple(side * 110 + view * 6), 330)
    if only == "w":
        r, L = ship_proxy(); v = np.array([o.matrix_world @ V(c) for o in L for c in o.bound_box]); lo, hi = v.min(0), v.max(0); log("함선 대용 크기", (hi - lo).round(1), lo.round(1)); c = (lo + hi) / 2; yaw = math.degrees(math.atan2(-side.y, -side.x)) - 90 + 28; M = Matrix.Rotation(rad(yaw), 3, "Z"); r.rotation_euler = (0, 0, rad(yaw)); r.location = side * 184 - M @ V((c[0], c[1], 0))
    light((40, 30, 40), 90, rim=.6); shrink(256); cheap(64); bpy.context.scene.cycles.tile_size = 256; mem("비교 그리기 전")
    if only == "w": shot("wide", side * 60 + V((0, 0, 55)), view + V((0, 0, .03)), 480, (1700, 765), 50)
    if only == "m": shot("man", side * 122 + V((0, 0, 11)), view + V((0, 0, -.02)), 60, (1000, 900), 45)
    if only == "g": shot("gate", (66, -10, 17), (1, -.30, .02), 68, (1000, 900), 32)
    mem("compare " + only)

# ====================================================== 생물 ======================================================
def molter():
    """허물벗이(껍질 갈래): 매미가 허물을 벗듯, 낮고 넓은 여섯 발 짐승의 등이 갈라지고 마디진 물렁한 새 몸이 활처럼 솟아 나오다 멈췄다. 넓적한 새 머리는 아직 빈 옛 얼굴 위로 숙여 있다. 높이 2.8m.
    실루엣: 땅에 깔린 넓은 몸 + 갈라진 껍질 두 쪽 + 그 위로 솟은 둥근 활. 등 가시와 긴 주둥이는 쓰지 않는다."""
    begin("molter", .0088, 1.15)
    tb([(-1.85, .02, .72), (-1.35, 0, .92), (-.55, 0, 1.00), (.25, 0, .98), (.85, 0, .90)], [(.20, .14), (.58, .32), (.80, .38), (.74, .37), (.42, .28)], .12)
    # ---- 다리 여섯: 굵고 낮게 벌려 디딘다. 앞다리 사이는 머리가 내려올 만큼 넓다
    for x, y, L, q in ((.72, .56, .98, 34), (-.30, .74, 1.08, -4), (-1.25, .50, 1.0, -40), (.72, -.56, 1.04, -26), (-.30, -.74, 1.0, 8), (-1.25, -.50, 1.06, 44)):
        d = pol(1, (90 if y > 0 else -90) + q * (1 if y > 0 else 1)); h_ = V((x, y, .92)); k = h_ + d * .46 * L + V((0, 0, .34)); a = h_ + d * .86 * L + V((0, 0, -.38)); f_ = h_ + d * .98 * L; f_.z = .13; limb([h_, k, a, f_], [.27, .185, .125, .135], 3, .26, 42, tuple(d)); sand((f_.x + d.x * .08, f_.y + d.y * .08), .24, h=.03, seed=int(L * 100 + q))
        for i in range(2): c = h_.lerp(k, .45 + .5 * i); bl(c + V((0, 0, .15)), (.17, .17, .09), .06, "plate")                              # 넓적다리를 덮는 갑각
    # ---- 새 몸: 등의 틈에서 솟아 앞으로 숙인 활. 마디마다 부풀었다
    C = [V(q) for q in ((-1.05, 0, 1.00), (-.98, .02, 1.55), (-.66, .05, 2.08), (-.08, .06, 2.38), (.52, .04, 2.32), (.98, .02, 1.98), (1.22, 0, 1.70))]; W = [.44, .42, .40, .38, .34, .29, .25]; tb(C, [(w * 1.08, w) for w in W], .10, "raw", n=7)
    Q, _ = spline([tuple(q) for q in C], [0] * 7, 14); Q = [V(q) for q in Q]; n_ = len(Q)
    for i, z in enumerate((.07, .17, .25, .37, .46, .59, .68, .80)):
        k_ = (.8, .5, 1.0, .55, .9, .45, .8, .5)[i]; j = int(z * (n_ - 2)); c = Q[j]; d = (Q[j + 1] - Q[max(j - 1, 0)]).normalized(); w = float(np.interp(z, np.linspace(0, 1, 7), W)); u = V((0, 1, 0)).cross(d).normalized(); u = u if u.z > 0 or z < .25 else -u; s = V((0, 1, 0))
        out = (c - V((.05, 0, 1.35))).normalized(); out = (out - d * out.dot(d)).normalized(); tb([c + (out * math.cos(rad(a)) + s * math.sin(rad(a)) * 1.08) * w * 1.0 for a in (-105, -72, -38, 0, 38, 72, 105)], [q_ * k_ * rnd.uniform(.8, 1.15) for q_ in (.025, .055, .085, .10, .085, .055, .025)], .085, "raw", ax=False, n=4); FOLD.append((tuple(c + d * .11), tuple(d), w * .95, .07, .020, None))
    # ---- 새 머리: 넓적한 삽. 아래턱은 옆 턱관절에 걸리고 씹는 힘살이 잇는다
    hb = V((1.20, 0, 1.72)); d = V((.70, 0, -.71)).normalized(); u = V((.71, 0, .70)).normalized(); h = lambda a, y, b: hb + d * a + V((0, y, 0)) + u * b
    tb([h(-.18, 0, .02), h(.10, 0, .07), h(.40, 0, .05), h(.64, 0, .0)], [(.27, .25), (.37, .20), (.39, .13), (.30, .065)], .06, "raw", up=tuple(u), ax=False); tb([h(.0, 0, -.15), h(.25, 0, -.235), h(.55, 0, -.275)], [(.25, .10), (.30, .07), (.24, .045)], .05, "raw", up=tuple(u), ax=False)
    for g in (1, -1): bl(h(.05, .29 * g, -.05), (.075, .065, .085), .04, "raw"); B.muscle(tuple(h(-.06, .25 * g, .17)), tuple(h(.24, .285 * g, -.20)), .085, (0, .05 * g, 0), .03, tag="raw"); tb([h(-.05, .24 * g, .20), h(.18, .35 * g, .13), h(.42, .37 * g, .06), h(.60, .27 * g, .015)], [.04, .05, .04, .03], .04, "raw", ax=False)
    B.tube([tuple(h(.78, 0, -.13)), tuple(h(.42, 0, -.125)), tuple(h(.12, 0, -.095))], [(.44, .075), (.335, .060), (.20, .025)], .015, tuple(u), tag="wet", cut=True); MAWS.append((tuple(h(.45, 0, -.13)), .30, .05)); tb([h(.12, 0, -.17), h(.36, .02, -.185), h(.50, .03, -.19)], [(.12, .03), (.10, .028), (.05, .015)], .02, "wet", up=tuple(u), ax=False)
    for g in (1, -1): socket(h(.15, .335 * g, .145), .050, V((0, .9 * g, 0)) + u * .5 + d * .2, lid=1.55, tag="raw"); socket(h(.33, .345 * g, .095), .030, V((0, .85 * g, 0)) + u * .5 + d * .4, lid=1.6, tag="raw"); bl(h(.58, .085 * g, .055), (.03, .022, .02), .02, "raw"); bl(h(.61, .088 * g, .06), .016, .008, cut=True)
    for g, m_ in ((-1, 1), (1, -1)):                                                                                                 # 넓은 턱 둘레를 따라 난 납작한 이. 갓 나와 짧고 드문드문하다
        for y in np.linspace(-.27, .27, 15): rnd.random() < .85 and peg(h(.60 - 1.9 * y * y - .02 * (g < 0), y * (1. if g > 0 else .82), -.13), u, g, rnd.uniform(.028, .055), .015)
    # ---- 새 앞발: 하나는 껍질 앞섶을 밀고, 하나는 아직 팔꿈치까지 껍질 속이다
    limb([(.30, .30, 2.12), (.62, .74, 1.86), (.92, .70, 1.32), (.98, .60, 1.12)], [.15, .105, .085, .075], 3, .20, 40, (.8, -.1, -.6), "raw"); limb([(.28, -.28, 2.10), (.50, -.72, 1.72), (.30, -.66, 1.18)], [.15, .105, .09], 0, tag="raw")
    # ---- 갈라진 옛 껍질 두 쪽. 아랫단은 몸의 두둑이 물고 있다
    A_ = [((-1.62, .52, 1.30), (-.5, .8, -.25), .16, .5), ((-1.10, .96, 1.56), (-.1, .84, -.50), .42, .62), ((-.38, 1.14, 1.68), (0, .84, -.54), .54, .72), ((.34, 1.04, 1.58), (.1, .86, -.45), .46, .66), ((.92, .70, 1.28), (.4, .85, -.2), .16, .4)]; D_ = [((-1.62, -.50, 1.24), (-.5, -.8, -.1), .15, .5), ((-1.10, -.92, 1.40), (-.1, -.93, -.25), .33, .6), ((-.38, -1.06, 1.46), (0, -.95, -.30), .40, .7), ((.34, -.98, 1.42), (.1, -.95, -.22), .36, .65), ((.92, -.66, 1.22), (.4, -.88, 0), .14, .4)]      # 두 쪽이 꼬투리처럼 벌어져 바깥으로 눕는다
    for g, rows in ((1, A_), (-1, D_)): tb([V(c) + V((0, -.52 * w * g, -.74 * w)) for c, _, w, _ in rows], [.07, .10, .12, .11, .07], .08, "plate", ax=False)
    for g in (1, -1): tb([(-1.45, .20 * g, 1.17), (-1.0, .50 * g, 1.28), (-.35, .62 * g, 1.34), (.35, .56 * g, 1.28), (.85, .24 * g, 1.14)], [.05, .07, .08, .07, .05], .06, "wet", ax=False)                              # 껍질이 뜯겨 나간 속살 테
    # ---- 빈 옛 얼굴: 몸 앞에 그대로 붙은 껍데기 머리. 정수리가 갈라져 속이 비었고 눈구멍도 비었다
    tb([(.70, 0, .92), (1.12, 0, .82), (1.55, 0, .62), (1.84, 0, .47)], [(.38, .28), (.42, .24), (.37, .165), (.22, .085)], .08, "plate"); [bl((1.16, .30 * g, .98), (.17, .09, .07), .05, "plate", rot=(0, 24, 0)) for g in (1, -1)]
    B.tube([(.62, .0, 1.18), (1.02, .02, 1.08), (1.36, -.02, .90), (1.62, .01, .74)], [(.17, .22), (.21, .25), (.13, .20), (.02, .08)], .025, tag="wet", cut=True); B.tube([(1.98, 0, .43), (1.66, 0, .47), (1.34, 0, .56)], [(.30, .030), (.32, .028), (.20, .012)], .012, tag="wet", cut=True)
    for g in (1, -1): bl((1.32, .385 * g, .78), (.075, .085, .055), .015, "wet", cut=True); bl((1.54, .35 * g, .66), (.045, .06, .035), .012, "wet", cut=True)
    HI = skin(lambda R: .55 * R.N[:, 2] + .30 - 2.2 * np.clip(R.w.get("raw", 0), 0, 1), .20, .034, miss=.12, glow=lambda R: np.clip(R.w.get("raw", 0), 0, 1) * sm(1.2, 1.6, R.P[:, 2]) * sm(1.0, .3, R.P[:, 0]), lipw=(.020, .005))
    [husk(rows, .042, rough=.16) for rows in (A_, D_)]
    for g in (1, -1):                                                                                                                 # 새 몸과 껍질 사이에 늘어진 점액
        for i in range(9): x = rnd.uniform(-1.1, .5); strand(hit((x, .1 * g, 1.75), (0, g, .1), .6), (x + rnd.uniform(-.15, .15), (1.10 if g > 0 else 1.0) * g, rnd.uniform(1.55, 1.95 if g > 0 else 1.65)), rnd.uniform(.05, .16), .022)
    sheet([(-1.25, .62, 1.30), (-.7, .84, 1.42), (-.1, .92, 1.46), (.35, .84, 1.40)], [(-1.2, .34, 1.52), (-.92, .43, 1.75), (-.35, .44, 1.95), (.2, .40, 1.98)], sag=.10, web=.26, seed=4, cells=34, th=.007)
    for i in range(10): y = rnd.uniform(-.28, .28); strand(h(.35 + rnd.uniform(-.1, .2), y, -.30), (rnd.uniform(1.15, 1.6), y * 1.1, 1.0 - .25 * rnd.random()), .02, .018)
    drips(HI, 14, .35, .016, seed=2, zmin=.6, sel=lambda P: (P[:, 0] > .2) & (np.abs(P[:, 1]) < .5))
def ripwing():
    """찢날개(막날개 갈래): 머리가 없다. 가슴이 통째로 입이고 눈은 어깨 마루에 줄지어 있다. 날개는 왼쪽 하나, 오른쪽 둘로 짝이 맞지 않는다. 폭 약 6m."""
    begin("ripwing", .0082, 1.05, 5); z = 2.7
    tb([(-1.0, .05, z - .55), (-.55, 0, z - .15), (0, 0, z + .08), (.45, 0, z + .10), (.75, 0, z - .15)], [(.12, .14), (.26, .26), (.38, .36), (.40, .40), (.24, .30)], .08); tb([(.1, .40, z + .22), (.3, .15, z + .42), (.32, -.12, z + .42), (.1, -.42, z + .22)], [.16, .17, .15, .17], .08); bl((.12, 0, z - .36), (.40, .34, .42), .12)
    maw((.62, 0, z - .22), (.86, 0, -.5), (.5, 0, .86), .20, .50, .55, 21, .24, 3, .24, 10, bite=.05)
    for i in range(6): a = V((-.55 + .09 * i, rnd.uniform(-.15, .15), z - .45)); L = rnd.uniform(.9, 1.9); tb([a, a + V((-.12, rnd.uniform(-.1, .1), -.35 * L)), a + V((-.30, rnd.uniform(-.25, .25), -.72 * L)), a + V((-.22, rnd.uniform(-.3, .3), -L))], [.075, .05, .034, .014], .05)
    for s in (1, -1): limb([(-.45, .18 * s, z - .3), (-.25, .42 * s, z - .75), (-.62, .40 * s, z - 1.1), (-.55, .36 * s, z - 1.32)], [.12, .075, .045, .035], 3, .20, 45, (.4, 0, -.9))
    W = [[(.25, .42, z + .28), (.05, 1.15, z + .92), (.45, 1.95, z + .72)], [(.30, -.42, z + .28), (.25, -1.0, z + .80), (.70, -1.62, z + .55)], [(-.35, -.28, z + .02), (-.75, -.85, z + .30), (-.75, -1.45, z + .05)]]
    T = [[(1.05, 3.15, z + .35), (.10, 3.35, z - .05), (-.85, 2.75, z - .35), (-1.25, 1.75, z - .45)], [(1.35, -2.55, z + .15), (.45, -2.85, z - .25), (-.35, -2.25, z - .30)], [(-.80, -2.35, z - .50), (-1.55, -1.95, z - .55), (-1.7, -1.15, z - .45)]]; F_ = []
    for w, t in zip(W, T):
        k = .13 if w is not W[2] else .085; limb(w, [k, k * .75, k * .55], 0); F_.append([]); wr = V(w[2])
        for i, e in enumerate(t): e = V(e); m1, m2 = wr.lerp(e, .33) + V((.05, 0, .16)), wr.lerp(e, .68) + V((.02, 0, .12)); p = [wr, m1, m2, e]; tb(p, [k * .42, k * .33, k * .22, k * .09], .02); F_[-1].append(p); bl(m1, k * .42, .02); horn([tuple(e.lerp(m2, .12)), tuple(e.lerp(m2, -.12)), tuple(e.lerp(m2, -.30) - V((0, 0, .06)))], [k * .16, k * .11, .002], "b0", "bone", 6, 2)
        horn([tuple(wr), tuple(wr + V((.18, 0, .12))), tuple(wr + V((.34, 0, -.02)))], [k * .4, k * .26, .003], "b0", "bone", 7, 3)
    HI = skin(lambda R: R.N[:, 2] * .8 - .05, .15, .030, glow=lambda R: sm(.6, .1, np.abs(R.P[:, 1])) * (R.P[:, 2] > z))
    for j, (w, f) in enumerate(zip(W, F_)):
        for i in range(len(f) - 1): sheet(f[i], f[i + 1], 60, 30, .02, "membrane", .007, 30, .5, .9 if i else .7, 7 * j + i, (0, 0, .10))
        b = [V(w[2]), V(w[1]).lerp(V(w[2]), .3) - V((.1, 0, .1)), V(w[0]) - V((.25, 0, .15)), V((-.7, .16 * (1 if j == 0 else -1), z - .3))]; sheet(f[-1], b, 60, 34, .05, "membrane", .007, 34, .5, .75, 40 + j, (0, 0, .12))
        for q in range(7): p = V(f[rnd.randrange(len(f))][rnd.choice((2, 3))]); drip(p, rnd.uniform(.15, .6), .015)
    for i in range(7): y = .36 - .12 * i; eye((.42 + .05 * (1 - (y / .4) ** 2), y, z + .42 + .03 * math.sin(i * 2)), rnd.uniform(.030, .058), (.8, y * .8, .5), "b0")
    drips(HI, 26, .65, .018, zmin=1.5, seed=3)
def onearm(): beast("onearm", 2)
def native(): beast("native", 0)
def early(): beast("early", 1)
def plates_on(P, R_, L, t=.04, sink=-.022):
    """줄기 겉에 박힌 껍질. L = [(시작, 끝, 바깥 방향, 반폭)…]. 밑의 살을 돋워 판과 몸 사이가 뜨지 않는다. 반환: skin 뒤에 부를 것들."""
    P = [V(p) for p in P]; Q = []
    for a, b, n_, w in L:
        rows = []
        for x in (a, (a + b) / 2, b): c, _, d, r = surf(P, R_, x, 0); o = V(n_); o = (o - d * o.dot(d)).normalized(); rows.append((tuple(c + o * (r - sink - .11 * (x == a))), tuple(o), w * (.72 if x != (a + b) / 2 else 1.), r * 1.02))
        Q.append((rows, t))
    return Q
def peg(p, u, g, L, w, tilt=.25, far=.17):
    """입 속 빈 자리 p에서 g*u 쪽으로 나아가 처음 만나는 살에 이를 박는다. 살이 없으면 두지 않는다."""
    p, u = V(p), V(u).normalized(); T = np.linspace(0, far, 60); i = np.nonzero(B.sdf(arr([tuple(p + u * g * float(a)) for a in T])) < -.003)[0]
    if not len(i): return
    b = p + u * g * float(T[i[0]]); e = (u * -g + V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * tilt).normalized(); horn([tuple(b - e * w * 2), tuple(b + e * L * .5), tuple(b + e * L)], [w * 1.05, w, w * .5], "b0", "tooth", 12, 5); return b
def hit(p, o, far=.7):
    """p를 지나는 o 방향에서 살 겉의 자리."""
    p, o = V(p), V(o).normalized(); T = np.linspace(far, -far, 160); d = B.sdf(arr([tuple(p + o * float(x)) for x in T])); i = np.nonzero(d < 0)[0]; return p + o * float(T[i[0]]) if len(i) else p
def collar(rows, r=.042):
    """판의 뿌리를 살에 묻는다: 판 둘레를 따라 살이 밀려 올라와 가장자리를 문다. 반환: 각질을 돋울 자리."""
    C = [V(q[0]) for q in rows]; E = [[], []]
    for i, (c, n, w, r_) in enumerate(rows):
        d = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); n = V(n).normalized(); s = n.cross(d).normalized(); dz = r_ - math.sqrt(max(r_ * r_ - w * w * .92, 0)); [E[g].append(V(c) + s * (w * .97 * (1 - 2 * g)) - n * (dz + .012)) for g in (0, 1)]
    e0, e1 = (C[0] - C[1]).normalized(), (C[-1] - C[-2]).normalized(); Q = E[0] + [C[-1] + e1 * .02 - V(rows[-1][1]).normalized() * .03] + E[1][::-1] + [C[0] + e0 * .02 - V(rows[0][1]).normalized() * .03]; Q = Q + Q[:2]; tb(Q, [r * rnd.uniform(.75, 1.3) for _ in Q], r * 1.3, ax=False, n=5); return [tuple(q) for q in spline([tuple(q) for q in Q], [0] * len(Q), 8)[0]]
def sore(c, o, r):
    """헌데: 살갗이 패어 속살이 드러나고, 가장자리가 말려 들리고, 둘레가 벌겋다."""
    o = V(o).normalized(); c = hit(c, o); d, s, u = basis(o); at = lambda a, k, z=0.: hit(c + (s * math.cos(rad(a)) * .85 + u * math.sin(rad(a)) * 1.45) * r * k, o, .2) + o * z; ph = rnd.uniform(0, 360); W_ = [rnd.uniform(.72, 1.2) for _ in range(12)]
    L_ = [at(30 * i + ph, W_[i % 12], .006 + .016 * (i % 12 in (2, 3, 4, 8))) for i in range(13)]; tb(L_, [.017 + .011 * (i % 12 in (2, 3, 4, 8)) for i in range(13)], .016, ax=False, n=3); H_ = [(at(rnd.uniform(0, 360), rnd.uniform(.15, .74)), rnd.uniform(.20, .34)) for _ in range(20)] + [(c, .42)]
    for q, w in H_: bl(q + o * r * w * rnd.uniform(.35, .75), r * w, .010, "wet", cut=True)
    for i in range(6): a = rnd.uniform(0, 360); b = a + rnd.uniform(140, 220); tb([at(a, .62) - o * .004, c - o * .016 + s * rnd.uniform(-.3, .3) * r, at(b, .62) - o * .004], [.013, .016, .013], .010, "raw", ax=False, n=4)      # 바닥에 드러난 살결
    JNT.append((tuple(c), r * 2.0)); return c, o, r
def creases(c, r, look):
    """눈꺼풀 바깥의 겹주름과 눈가 잔주름."""
    c, d = V(c), V(look).normalized(); _, s, u = basis(d); s, u = (s, u) if u.z > 0 else (-s, -u); E = c + d * r * .3
    for el, k, w in ((58, 1.50, .30), (74, 1.95, .26), (-60, 1.42, .28), (-78, 1.85, .22)): tb([E + (d * math.cos(rad(a)) * math.cos(rad(el)) * .8 + s * math.sin(rad(a)) * 1.12 + u * math.sin(rad(el)) * (1 - .45 * abs(a) / 72)) * r * k for a in (-72, -40, 0, 40, 72)], [r * w * .6, r * w, r * w * 1.1, r * w, r * w * .5], r * .16, ax=False, n=4)
def sand(c, r, lobes=(), h=.075, seed=1):
    """무거운 발이 눌러 밀려 올라온 모래 둔덕."""
    k, m = 120, 26; a = np.linspace(0, 2 * np.pi, k, endpoint=False); g = np.linspace(.35, 1.9, m); rr = r * (1 + .10 * noise(np.stack([np.cos(a) * 2, np.sin(a) * 2, a * 0 + seed], 1).astype(F32), seed)); rr = rr + sum(l * np.exp(-((np.angle(np.exp(1j * (a - rad(b))))) / .20) ** 2) for b, l in lobes); A, G = np.meshgrid(a, g, indexing="ij"); X = c[0] + np.cos(A) * rr[:, None] * G; Y = c[1] + np.sin(A) * rr[:, None] * G; q = np.stack([X, Y, X * 0], -1).reshape(-1, 3).astype(F32); nz = noise(q / .16, seed).reshape(X.shape); n2 = noise(q / .05, seed + 1).reshape(X.shape); Z = h * np.exp(-((G - 1.06) / np.where(G < 1.06, .16, .30)) ** 2) * (1 + .55 * nz + .22 * n2) - .012
    EX.append(obj("print", np.stack([X, Y, Z], -1).reshape(-1, 3), [(i * m + j, ((i + 1) % k) * m + j, ((i + 1) % k) * m + j + 1, i * m + j + 1) for i in range(k) for j in range(m - 1)], "st_g"))
def beast(name, st):
    """외팔이와 그 원래 짐승. 앞다리가 길고 등이 비탈진 네발 초식 짐승: 긴 주둥이, 옆을 보는 눈, 뒤로 뻗은 머리 방패, 등뼈를 덮은 껍질.
    st 0 = 토착. 1 = 감염 초기: 왼 앞다리가 붓고 뒤틀려 들렸고, 벌어진 상처 속 뼈가 이미 가시로 자랐다(되돌릴 수 없다). 발가락은 발톱으로 굵어지는 중이고 오른 앞다리는 마르기 시작했다. 2 = 흡수됨(외팔이): 왼 앞다리가 거대해지고 오른 앞다리는 말라붙어, 세 다리로 큰 팔에 기대 선다. 머리 방패와 등 껍질은 그대로 남았다."""
    begin(name, .0112, 1.35, 8); f = lambda a, b, c: (a, b, c)[st]; low = f(0, .03, .09)
    SP = f([(-1.15, 0, 1.55), (-.65, 0, 1.76), (.02, 0, 2.02), (.46, 0, 2.30)], [(-1.15, 0, 1.50), (-.65, .02, 1.73), (.02, .03, 2.02), (.44, .04, 2.32)], [(-1.15, .02, 1.50), (-.66, .03, 1.82), (-.02, .06, 2.20), (.40, .10, 2.50)]); SR = f([(.40, .46), (.53, .58), (.56, .70), (.44, .54)], [(.40, .46), (.52, .58), (.56, .70), (.46, .54)], [(.40, .45), (.50, .56), (.58, .74), (.52, .60)])
    tb(SP, SR, .15); bl((-.34, .02, 1.60 + .10 * (st == 2)), (.66, .50, .43), .15); off = V((0, -.05 * (st == 2), .16 * (st == 2))); tb([(.40, -.50, 2.18 + .10 * (st == 2)), (.36, .0, 2.42 + .14 * (st == 2)), (.40, f(.50, .58, .82), f(2.18, 2.28, 2.58))], [.33, .36, f(.33, .40, .47)], .15)
    for s in (1, -1):
        for i in range(6): x = -.78 + .21 * i; B.muscle((x + .08, .40 * s, 2.26 + .10 * i * .6), (x - .10, .46 * s, 1.42 + .04 * i), .055, (0, .10 * s, 0), .06, tag="hide")                              # 갈비가 비치는 옆구리
        z = -low * s; K = V((-.62, .50 * s, .98 + z * .5)); H = V((-1.20, .50 * s, .52)); limb([(-1.08, .36 * s, 1.52 + z), K, H, (-1.02, .50 * s, .11)], [.39, .22, .12, .125], 3, .34, 40, (1, .12 * s, 0)); B.muscle((-1.18, .40 * s, 1.72 + z), (-.72, .56 * s, 1.10), .20, (.05, .10 * s, .02), .05, tag="hide"); bl(K + V((.17, 0, .01)), (.085, .10, .12), .03); tb([K + V((.10, 0, .30)), K + V((.20, 0, .13)), K + V((.20, 0, -.09)), K.lerp(H, .45) + V((.10, 0, 0))], [.05, .035, .03, .02], .03, ax=False); tb([K.lerp(H, .35) + V((-.12, 0, -.02)), H + V((-.10, 0, .12)), H + V((-.10, 0, -.02))], [.05, .030, .045], .03, ax=False); bl(H + V((-.07, 0, .02)), (.09, .08, .09), .04)                              # 무릎뼈, 무릎 힘줄, 뒤꿈치 힘줄
    tb([(-1.48, .02, 1.72), (-1.78, .04, 1.42), (-1.86, .02, 1.02)], [.13, .065, .025], .10)
    def hand(e, D, k, nail=1., curl=1.):
        for q_ in D:
            d = V(q_[0]).normalized(); G = q_[1] if len(q_) > 1 else 0.; L = rnd.uniform(.92, 1.08); a = e + d * .20 * L + V((0, 0, .06)); b = e + d * .36 * L + V((0, 0, -.10 * curl)); tb([e, a, b], [.16 * k, .125 * k * (1 + .25 * G), .095 * k * (1 + .35 * G)], .08, ax=False); FOLD.append((tuple(a), tuple((b - e).normalized()), .13, .055, .012, None)); q = (b - a).normalized(); w = .088 * k * (1 + .30 * G); G and tb([b - q * .05, b + q * .03], [w * 1.12, w * .95], .03, "raw", ax=False); l = nail * (1.7 + 1.0 * G); w *= 1.12
            horn([tuple(b - q * .07), tuple(b + q * .10 * l + V((0, 0, -.02 * curl))), tuple(b + q * .17 * l + V((0, 0, -.09 * curl * (1 + G))))], [w, w * .72, w * (.30 if not G else .06)], "b0", "bone", 12, 5, ridge=.05)
    gd = lambda s: [(pol(1, a * s),) for a in (-34, 2, 38)]
    AL = f([(.36, .50, 2.12), (.10, .64, 1.34), (.46, .62, .64), (.54, .62, .20)], [(.38, .60, 2.26), (.36, 1.22, 1.66), (1.02, 1.42, 1.30), (1.22, 1.36, 1.02)], [(.40, .82, 2.54), (.42, 1.46, 1.78), (1.02, 1.46, .98), (1.22, 1.38, .50)]); RL = f([.37, .24, .19, .165], [.42, .33, .31, .23], [.48, .345, .355, .36])
    limb(AL, RL, 0, mus=f(4, 5, 5))
    if st == 0: hand(V((.56, .62, .14)), gd(1), 1.); sand((.66, .62), .27, h=.035, seed=3)
    elif st == 1: hand(V((1.26, 1.33, .95)), [((.9, -.62, .10), .35), ((1, .05, -.28), 1.), ((.62, .85, .12), .7)], 1.12, 1., .4)                                                                       # 하나는 아직 제 발가락, 둘은 발톱이 되어 간다
    else:
        PALM = V((1.26, 1.38, .20)); bl(PALM + V((.02, 0, -.03)), (.44, .41, .20), .12)
        for a, L in ((-55, .85), (-8, 1.08), (40, .92), (128, .62)):
            d = pol(1, a); tb([PALM + V((0, 0, .08)), PALM + d * .38 * L + V((0, 0, .06)), PALM + d * .64 * L + V((0, 0, -.06))], [.24, .185, .140], .09, ax=False); q = PALM + d * .38 * L; FOLD.append((tuple(q), tuple(d), .16, .07, .020, None)); horn([tuple(PALM + d * .54 * L + V((0, 0, -.03))), tuple(PALM + d * .86 * L + V((0, 0, -.05))), tuple(PALM + d * 1.10 * L + V((0, 0, -.25)))], [.135, .092, .010], "b0", "bone", 16, 6, ridge=.05)
        for i in (1, 2):                                                                                                               # 팔꿈치와 손목: 갑각이 끊긴 자리에 겹겹이 접힌 속살
            c = V(AL[i]); d = (V(AL[i + 1]) - V(AL[i - 1])).normalized(); _, s, u = basis(d); w = RL[i]
            for j in range(4): z = (j - 1.5) * .105; tb([c + d * (z + .02 * math.sin(a * 2 + j)) + (s * math.cos(a) + u * math.sin(a)) * w * rnd.uniform(1.0, 1.10) for a in np.linspace(0, 2 * math.pi, 13)], [rnd.uniform(.034, .060) for _ in range(13)], .022, "hide", ax=False, n=3)
            if i == 1:
                for a0, a1, z in ((-1.2, .1, -.05), (.5, 1.3, .06), (2.2, 3.7, -.02)): tb([c + d * (z + .025 * math.sin(a * 5)) + (s * math.cos(a) + u * math.sin(a)) * w * 1.035 for a in np.linspace(a0, a1, 6)], [.010, .024, .030, .022, .028, .010], .014, "raw", ax=False, n=3)
            FOLD.append((tuple(c), tuple(d), .20, .060, .022, None))
        sand((1.28, 1.38), .52, ((-55, .14), (-8, .24), (40, .18), (128, .05)), .10, 5)
    if st < 2: AR = [(.36, -.50, 2.10), (.12, -.62, 1.34), (.46, -.58, .64), (.54, -.58, .20)]; limb(AR, f([.37, .25, .19, .165], [.31, .165, .125, .125], 0), 0, mus=4); hand(V((.56, -.58, .14)), gd(-1), f(1., .80, 0)); sand((.66, -.58), .27, h=.035, seed=4)
    for A_, q in ((AL, 1.), (AR, f(1., .72, 0))) if st == 0 else ((AR, .72),) if st == 1 else ():                                     # 팔꿈치 머리와 손목뼈가 살갗 밑에서 불거진다. 위팔 힘살은 아래팔까지 이어져 단이 지지 않는다
        a, b, c = V(A_[0]), V(A_[1]), V(A_[2]); B.muscle(tuple(a.lerp(b, .45)), tuple(b.lerp(c, .55)), .22 * q, (.02, 0, 0), .10, tag="hide"); bl(b + V((-.20 * q, 0, .05)), (.085 * q, .075 * q, .13 * q), .05); tb([b + V((-.21 * q, 0, .02)), b.lerp(c, .4) + V((-.13 * q, 0, 0)), b.lerp(c, .85) + V((-.09 * q, 0, 0))], [.055 * q, .032, .022], .04, ax=False); bl(c + V((.12 * q, .06, .02)), (.055, .06, .075), .035); bl(c + V((.12 * q, -.06, .02)), (.055, .06, .075), .035); bl(c + V((-.12 * q, 0, -.02)), (.05, .06, .06), .04)
        for i, F_ in enumerate(FOLD):
            if (V(F_[0]) - b).length < .02: FOLD[i] = F_[:4] + (F_[4] * .35,) + F_[5:]
    if st == 2: limb([(.46, -.50, 2.38), (.84, -.74, 2.08), (1.10, -.60, 2.22), (1.20, -.56, 2.10)], [.17, .075, .052, .042], 3, .17, 40, (.5, .3, -.8))
    # ---- 머리: 목 뿌리를 축으로 돌린다
    pv = V((.95, 0, 2.34)); M = Matrix.Rotation(rad(f(-6, -50, -20)), 3, "Z") @ Matrix.Rotation(rad(f(0, -7, 9)), 3, "Y") @ Matrix.Rotation(rad(f(0, 6, 10)), 3, "X"); h = lambda *p: pv + off + M @ (V(p) - pv); hd = lambda *p: M @ V(p); jw = f(.012, .13, .17)
    tb([V(SP[3]) + V((-.02, 0, .02)), pv + off, h(1.40, 0, 2.32), h(1.66, 0, 2.26)], [(.42, .50), (.32, .39), (.25, .28), (.22, .23)], .12); tb([h(1.52, 0, 2.27), h(1.86, 0, 2.14), h(2.18, 0, 1.98), h(2.42, 0, 1.862)], [(.215, .22), (.155, .175), (.112, .122), (.074, .066)], .05); bl(h(1.98, 0, 2.17), (.20, .075, .075), .07, rot=tuple(math.degrees(v) for v in M.to_euler()))
    jz = lambda x: jw * (x - 1.55) / .85; tb([h(1.48, 0, 2.04), h(1.80, 0, 1.915 - jz(1.80)), h(2.12, 0, 1.80 - jz(2.12)), h(2.36, 0, 1.700 - jz(2.36))], [(.15, .13), (.115, .09), (.085, .062), (.075, .045)], .05, ax=False)
    for s in (1, -1): B.muscle(tuple(h(1.50, .15 * s, 2.30)), tuple(h(1.74, .125 * s, 1.93 - jz(1.74))), .10, tuple(hd(0, .035 * s, 0)), .04, tag="hide"); tb([h(1.90, .13 * s, 2.13), h(1.70, .19 * s, 2.24), h(1.50, .20 * s, 2.28)], [.035, .045, .04], .05, ax=False)            # 씹는 근육과 광대뼈
    zs = lambda x: float(np.interp(x, (1.85, 2.2, 2.36, 2.60), (1.965, 1.850, 1.752, 1.690))); B.tube([tuple(h(x, 0, zs(x) - jz(x) * .5)) for x in (2.60, 2.38, 2.12, 1.84)], [(.20, .020 + jz(2.60) * .46), (.18, .016 + jz(2.38) * .46), (.17, .007 + jz(2.12) * .44), (.10, .004 + jz(1.84) * .30)], .010, tuple(hd(0, 0, 1)), tag="wet", cut=True); MAWS.append((tuple(h(2.25, 0, zs(2.25))), .20, .03))
    for s in (1, -1):
        socket(h(1.72, .185 * s, 2.255), .050, hd(.28, .95 * s, .10), lid=1.40, brow=.55); n_ = h(2.385, .066 * s, 1.895); bl(n_, (.060, .026, .034), .035); B.tube([tuple(n_ + hd(.030, .050 * s, -.004)), tuple(n_ + hd(.0, .016 * s, .004)), tuple(n_ + hd(-.050, -.022 * s, .012))], [(.013, .020), (.015, .021), .013], .010, cut=True); FOLD.append((tuple(h(1.92, .12 * s, 1.98)), tuple(hd(.9, 0, -.35)), .10, .045, .012, None)); FOLD.append((tuple(h(2.36, .08 * s, 1.93)), tuple(hd(.85, 0, -.4)), .08, .045, .008, None)); e_ = h(1.44, .245 * s, 2.36); bl(e_, (.060, .035, .050), .03); bl(e_ + hd(.01, .030 * s, 0), (.030, .022, .026), .012, cut=True)
    for x in np.linspace(1.98, 2.36, 7): x = x + rnd.uniform(-.015, .015); w_ = float(np.interp(x, (1.9, 2.18, 2.42), (.150, .118, .098))); z_ = float(np.interp(x, (1.86, 2.18, 2.42), (2.14, 1.98, 1.862))); q = float(np.interp(x, (1.86, 2.18, 2.42), (.172, .126, .086))); tb([h(x + .03 * math.cos(rad(a)) ** 2, w_ * math.sin(rad(a)), z_ + q * math.cos(rad(a))) for a in np.linspace(-78, 78, 7) * rnd.uniform(.6, 1.)], [.009, .013, .016, .017, .016, .013, .009], .016, ax=False, n=3)                              # 콧등을 가로지르는 주름
    for s in (1, -1): B.ball(tuple(h(2.60, .175 * s, 1.88)), (.17, .105, .20), .025, tuple(math.degrees(v) for v in (M @ Matrix.Rotation(rad(-28 * s), 3, "Z")).to_euler()), tag="hide", cut=True)                              # 코끝 옆을 비스듬히 깎는다
    for s in (1, -1): tb([h(1.90, .085 * s, 2.255), h(2.08, .062 * s, 2.135), h(2.26, .048 * s, 2.035), h(2.40, .040 * s, 1.945), h(2.47, .022 * s, 1.885)], [.020, .026, .024, .024, .014], .022, ax=False, n=4)                              # 콧등 양쪽의 뼈 능선
    tb([h(2.36, -.082, 1.826), h(2.455, -.046, 1.806), h(2.485, 0, 1.800), h(2.455, .046, 1.806), h(2.36, .082, 1.826)], [.016, .020, .018, .020, .016], .025, ax=False)                              # 얇은 윗입술
    for s in (1, -1):
        creases(h(1.72, .185 * s, 2.255), .050, hd(.28, .95 * s, .10))
        for x, y, z, r_, lk in ((1.92, .150, 2.175, .030, (.4, .9, .2)), (1.575, .230, 2.350, .026, (.1, .95, .3))): socket(h(x, y * s, z), r_ * (1.12 if st == 2 else 1.), hd(lk[0], lk[1] * s, lk[2]), lid=1.9)                              # 작은 곁눈: 토착 때부터 양옆에 둘씩 있다
        for i in range(4): o = hd(0, s, .12); c = hit(h(1.30 - .125 * i, .30 * s, 2.24 + .015 * i), o, .5); d_, s2, u2 = basis(o); tb([c + (s2 * .042 * math.cos(a) + u2 * .075 * math.sin(a)) for a in np.linspace(0, 6.2832, 9)], [.020] * 9, .02, ax=False, n=3); B.tube([tuple(c + o * .03 + u2 * .045), tuple(c + o * .02), tuple(c + o * .03 - u2 * .045)], [.012, .026, .012], .01, tag="wet", cut=True, n=4)                              # 목 옆의 숨구멍 줄
    lo_ = lambda x: zs(x) - jz(x) * .95 - f(.022, .030, .030); up_ = lambda x: zs(x) + .016 - jz(x) * .04; X_ = np.linspace(1.96, 2.36, 7)
    def root(x, y, g):
        z0 = zs(x) - jz(x) * .5
        for k in (1., .85, .7, .5):
            T = np.linspace(0, .17, 60); i = np.nonzero(B.sdf(arr([tuple(h(x, y * k, z0 - g * a)) for a in T])) < -.003)[0]
            if len(i): return h(x, y * k, z0 - g * float(T[i[0]]))
    gum = lambda Q, r_: len(Q) > 2 and tb(Q, [r_ * rnd.uniform(.8, 1.2) for _ in Q], .014, "wet", ax=False, n=3)
    TE = [(x, y * s, 1) for s in (1, -1) for x, y in zip(np.linspace(1.98, 2.34, 8), [.062] * 8)] + [(2.375, -.036, 1), (2.385, 0, 1), (2.375, .036, 1)] + [(x, float(np.interp(x, (2.0, 2.2, 2.38), (.092, .080, .058))) * s, -1) for s in (1, -1) for x in np.linspace(1.98, 2.36, 8)] + [(2.42, -.028, -1), (2.42, .028, -1)]
    TE = [(x, y, g, root(x, y, g)) for x, y, g in TE]; TE = [q for q in TE if q[3] is not None]
    GU = [[q for q in (root(x, y * s, g) for x in X_) if q is not None] for s in (1, -1) for y, g in ((.066, 1), (.078, -1))]
    for q in GU: gum(q, .022 if st else .013)
    if st:                                                                                                                             # 잇몸: 이뿌리마다 볼록한 젖은 살
        tb([h(2.36, -.068, lo_(2.36) - .012), h(2.415, 0, lo_(2.40) - .012), h(2.36, .068, lo_(2.36) - .012)], [.024] * 3, .014, "wet", ax=False)
        B.tube([tuple(h(1.86, 0, lo_(1.9) - .01)), tuple(h(2.10, .01, lo_(2.1) + .02)), tuple(h(2.30, .015, lo_(2.3) + .012))], [(.050, .024), (.044, .020), (.022, .010)], .015, tuple(hd(0, 0, 1)), tag="wet")                              # 혀
    for x, y, g, b in TE:                                                                                                                 # 이: 크기와 기울기가 저마다 다르고 몇은 빠졌다
        if rnd.random() < .12: continue
        k = rnd.choice((.6, .8, 1., 1.35)) * f(.50, .80, .85); sharp = st == 2 and rnd.random() < .65; l = (rnd.uniform(.06, .13) if sharp else rnd.uniform(.030, .050) * k); w = .0165 * k ** .7; e = hd(rnd.uniform(-.25, .35), rnd.uniform(-.25, .25) + .15 * np.sign(y), g); horn([tuple(b - e * .030), tuple(b + e * l * .5 + e * .008), tuple(b + e * l + hd(-l * .15, 0, 0))], [w * 1.05, w, w * (.10 if sharp else .55)], "b0", "tooth", 12, 5)
    FINE.append((tuple(h(1.95, 0, 2.05)), .40)); FOLD.append((tuple(pv + off + V((.12, 0, -.20))), tuple(hd(1, 0, -.1)), .34, .115, .032, tuple(hd(0, 0, -1)))); [FOLD.append(((.42, .52 * s, 1.80), (0, .3 * s, 1), .26, .10, .026, None)) for s in (1, -1)]; FOLD.append(((-.86, 0, 1.40), (1, 0, .3), .22, .12, .022, (0, 0, -1)))
    # ---- 껍질: 머리 방패, 등
    hs = [(h(1.00, 0, 2.560), hd(-.05, 0, 1), .200, .40), (h(1.30, 0, 2.640), hd(.05, 0, 1), .275, .36), (h(1.56, 0, 2.555), hd(.28, 0, 1), .265, .30), (h(1.84, 0, 2.385), hd(.45, 0, .9), .165, .22), (h(2.07, 0, 2.225), hd(.50, 0, .85), .075, .15)]; tb([h(1.80, 0, 2.31), h(1.48, 0, 2.43), h(1.20, 0, 2.52)], [(.13, .05), (.20, .07), (.17, .08)], .08, ax=False); SH_ = [([(tuple(a - V(b).normalized() * .006), tuple(b), c, d) for a, b, c, d in hs], .05)]
    zr = [q[1] for q in SR]; tb([surf([V(q) for q in SP], zr, x, 0)[0] + V((-.30, 0, .95)) * (surf([V(q) for q in SP], zr, x, 0)[3] - .035) for x in (.02, .25, .5, .75, 1.)], [(.19, .11), (.29, .13), (.33, .13), (.31, .13), (.22, .11)], .10, ax=False); SH_ += plates_on(SP, zr, [(.72, 1.0, (-.15, 0, 1), .30), (.44, .76, (-.35, 0, 1), .39), (.18, .48, (-.4, 0, 1), .36), (.0, .22, (-.6, 0, 1), .24)], .045)
    if st == 2: SH_ += plates_on(AL, RL, [(.0, .20, (.1, .75, .7), .38), (.44, .58, (.1, 1, .1), .27), (.77, .92, (.25, 1, .2), .25)], .045)
    if st == 2: maw((.06, -.575, 1.80), (.56, -.82, .02), (-.66, -.40, -.64), .145, .50, .42, 23, .21, 3, .24, 9, bite=.0); [bl((rnd.uniform(-1.0, -.4), -rnd.uniform(.38, .52), rnd.uniform(1.5, 2.2)), rnd.uniform(.06, .14), .05, "sac") for _ in range(8)]
    BN = []
    if st == 1:
        a_, b_ = V(AL[1]), V(AL[2]); d_ = (b_ - a_).normalized(); o_ = V((.42, -.72, .55)); o_ = (o_ - d_ * o_.dot(d_)).normalized(); s_ = d_.cross(o_); W_ = lambda x, k, y=0.: a_.lerp(b_, x) + o_ * k + s_ * y                              # 아래팔 앞쪽에 길게 벌어진 상처: 속의 뼈가 굵어지고 가시로 자랐다
        ED = [(-.04, 0), (.10, .10), (.24, .145), (.40, .15), (.56, .165), (.72, .12), (.88, .06), (.97, 0), (.86, -.075), (.70, -.12), (.54, -.15), (.36, -.165), (.20, -.13), (.08, -.08), (-.04, 0)]; EP = [hit(W_(x, .25, y), o_, .3) for x, y in ED]; tb([q + o_ * rnd.uniform(-.006, .022) for q in EP], [rnd.uniform(.022, .040) for _ in EP], .022, ax=False, n=3)
        B.tube([tuple(W_(x, k_)) for x, k_ in ((-.02, .35), (.22, .335), (.55, .335), (.80, .335), (.95, .35))], [(.03, .05), (.115, .145), (.13, .165), (.09, .12), (.02, .04)], .018, tuple(o_), tag="wet", cut=True)
        for x, y in ED[1:-1]: rnd.random() < .7 and bl(W_(x + rnd.uniform(-.03, .03), .29, y * rnd.uniform(1.0, 1.18)), (rnd.uniform(.022, .042),) * 3, .012, "wet", cut=True)                              # 찢긴 가장자리
        for y, k_, r_, tg in [(y, .195 + 1.6 * y * y + rnd.uniform(.0, .035), rnd.uniform(.022, .038), "wet") for y in np.linspace(-.165, .165, 13)] + [(y, .262, .017, "raw") for y in (-.145, -.10, .095, .14)]:                              # 뼈 양옆에 남은 힘살 가닥: 길이로 달리고 몇은 끊겼다
            x0, x1 = (-.10, 1.05) if rnd.random() < .6 else ((-.10, rnd.uniform(.45, .7)) if rnd.random() < .5 else (rnd.uniform(.3, .5), 1.05)); Q = [W_(x0 + (x1 - x0) * u, k_ + .012 * math.sin(7 * u + y * 40) - .10 * (abs(2 * u - 1) ** 4) * (1 if x0 < 0 and x1 > 1 else .4), y * (1 - .35 * abs(2 * u - 1) ** 2) + .010 * math.sin(9 * u + y * 30)) for u in np.linspace(0, 1, 7)]; tb(Q, [r_ * rnd.uniform(.75, 1.15) for _ in Q], .012, tg, ax=False, n=3)
        for x, y in ((.18, .13), (.47, -.155), (.66, .13), (.30, -.14)): tb([W_(x, .265, y), W_(x + .05, .250, y * .62), W_(x + .09, .215, y * .22)], [.024, .015, .022], .012, "raw", ax=False, n=4)                              # 뼈와 가장자리를 잇는 힘줄
        BN.append(([W_(-.16, .06), W_(.06, .150, .008), W_(.28, .195, -.012), W_(.46, .188, .012), W_(.64, .195, 0), W_(.84, .165, -.006), W_(1.06, .06)], [.080, .072, .098, .074, .092, .076, .085]))
        for x, y, l, u_, w in ((.16, .02, .20, .3, .030), (.33, -.03, .30, -.45, .040), (.40, .045, .17, .6, .026), (.60, -.02, .25, -.1, .036), (.76, .03, .16, .5, .026)): a = W_(x, .205, y); e = (o_ + s_ * u_ - d_ * .35).normalized(); BN.append(([a, a + e * l * .5, a + e * l - d_ * l * .25], [w * 1.25, w * .7, w * .1]))
        for a, e, l, w in ((V((.30, 1.16, 1.92)), V((-.2, .5, .9)), .30, .042), (V((.26, .86, 2.36)), V((-.3, .3, 1)), .26, .040), (W_(.55, -.1, .22), V((.1, .9, .5)), .30, .038)): BN.append(([a, a + e * l * .8, a + e * l * 1.5], [w * 1.3, w, w * .12]))                              # 살갗을 뚫고 나온 가시
        for i in range(9): q = rnd.uniform(.15, 1.9); a, b = V(AL[int(q)]), V(AL[int(q) + 1]); c = a.lerp(b, q % 1); o = V((rnd.uniform(.1, 1), rnd.uniform(-.4, 1), rnd.uniform(-.7, .9))); d = (b - a).normalized(); o = (o - d * o.dot(d)).normalized(); bl(c + o * .31, rnd.uniform(.045, .09), .05, "sac")
        PE = [((.60, 1.42, 1.62), (.35, .9, .3), .16), ((-.12, -.60, 1.95), (.15, -1, .15), .14), ((.30, -.70, 1.62), (.55, -.8, .1), .13), ((.42, -.70, .92), (.5, -.85, 0), .10)]
        PE = [sore(*q) for q in PE]
    near_w = lambda R: np.exp(-(((R.P - arr(tuple(W_(.45, .25)))) ** 2).sum(1) / .36 ** 2) ** 2)
    def peel(R):                                                                                                                       # 살갗이 벗겨진 자리: 가장자리가 들쭉날쭉하다
        x = np.zeros(len(R.P), F32); n = .55 * R.fbm(.10, 3, 71)
        for c, o, r_ in PE: x = np.maximum(x, sm(1.15, .75, np.linalg.norm(R.P - arr(c), axis=1) / (r_ * .95) + n))
        return x
    RM = [q for i, (rows, _) in enumerate(SH_) for q in collar(rows, .024 if i == 0 else .034)]
    def rim(R):
        i_ = np.nonzero(R.P[:, 2] > .5)[0]; m = np.full(len(R.P), 9., F32); P_ = R.P[i_]; q_ = np.full(len(i_), 9., F32)
        for c in RM[::2]: q_ = np.minimum(q_, ((P_ - arr(c)) ** 2).sum(1))
        m[i_] = q_; return np.exp(-m / .055 ** 2)
    gap = lambda R: sum(np.exp(-(((R.P - arr(AL[i])) ** 2).sum(1) / .42 ** 2) ** 2) for i in (1, 2))
    HI = skin(lambda R: 1.05 * rim(R) * (1 - .8 * np.exp(-((R.P - arr(tuple(h(1.55, 0, 2.45)))) ** 2).sum(1) / .45 ** 2)) * sm(-.35, .25, R.fbm(.10, 2, 47)) - (2.6 * gap(R) if st == 2 else 0) + (1.25 * sm(.80, 1.25, R.P[:, 1]) * sm(-.02, .30, R.fbm(.42, 2, 66)) * (1 - near_w(R)) if st == 1 else 0) - .74 + 1.0 * sm(.25, .9, R.N[:, 2]) * sm(1.9, 2.5, R.P[:, 2]) * sm(1.0, .6, R.P[:, 0]) + (.45 * sm(.9, .5, R.P[:, 2]) * sm(.25, .45, R.P[:, 2]) * (np.abs(R.P[:, 1]) > .3)) * (R.P[:, 0] > -.2) + (1.75 * sm(.80, 1.20, R.P[:, 1]) * sm(-.10, .38, R.N @ arr((-.42, .82, .40))) - .30 * sm(.80, 1.20, R.P[:, 1]) if st == 2 else 0), .17, f(.026, .032, .038), miss=f(.16, .10, .0), glow=(lambda R: sm(.62, .95, R.P[:, 1]) * sm(.5, .9, R.P[:, 2]) * (1 - .6 * sm(2.5, 2.9, R.P[:, 2]))) if st else None, lipw=(.014, .003) if st < 2 else (.03, .008), bare=peel if st == 1 else None)
    if st == 1:                                                                                                                        # 뼈를 싸던 붉은 힘살: 길이로 달리는 다발, 몇은 끊겨 말렸다
        for i, (y, k_, x0, x1, w) in enumerate(((-.118, .305, .02, .92, .017), (-.100, .280, -.02, .60, .018), (-.084, .262, .30, .96, .016), (-.108, .325, .40, .90, .011), (.084, .262, -.02, .95, .016), (.100, .282, .0, .50, .018), (.102, .284, .55, .95, .017), (.118, .308, .04, .92, .017), (.108, .330, .10, .60, .010), (-.030, .272, .62, .95, .011), (.022, .268, .66, .96, .010), (.045, .268, .58, .94, .011))):
            Q = [W_(x0 + (x1 - x0) * u, k_ - .05 * abs(2 * u - 1) ** 3, y * (1 - .30 * abs(2 * (x0 + (x1 - x0) * u) - 1) ** 2) + .010 * math.sin(8 * u + i)) for u in (0, .25, .5, .75, 1)]; tusk(Q, [w * .8, w * 1.1, w * 1.2, w, w * (.8 if x1 > .9 else .35)], 60 + i, 24, 14, "muscle", "flesh")
    [husk(rows, th, rough=.035) for rows, th in SH_]; [tusk(P, w, 30 + i, 60, 16, "rawbone") for i, (P, w) in enumerate(BN)]
    if st == 1:
        drips(HI, 4, .22, .011, seed=6, zmin=.5, sel=lambda P: np.linalg.norm(P - arr(tuple(W_(.5, .2))), axis=1) < .3); [drip(c - V((0, 0, r_ * .7)) + o * .012, rnd.uniform(.05, .13), .010) for c, o, r_ in PE]
    if st == 2: drips(HI, 6, .34, .017, seed=6, zmin=.5, sel=lambda P: np.linalg.norm(P - arr((.10, -.5, 1.7)), axis=1) < .65)
def gullet():
    """배열림뱀(긴몸 갈래): 길이 약 9m. 팔이 없다. 윗몸을 세우면 목에서 배까지 외투처럼 벌어지고 갈비뼈가 이빨 노릇을 한다."""
    begin("gullet", .0098, 1.25, 4)
    C = [(-4.7, -.35, .05), (-4.35, .75, .13), (-3.45, 1.15, .20), (-2.75, .30, .27), (-2.35, -.90, .32), (-1.35, -1.45, .37), (-.35, -.85, .41), (-.10, .35, .44), (.42, .62, .80), (.62, .02, 1.30), (.48, -.05, 1.95), (.62, -.02, 2.60), (1.05, .03, 3.02), (1.48, .04, 2.98)]; r = [.03, .11, .19, .26, .32, .36, .40, .43, .44, .46, .46, .36, .25, .17]; tb(C, [(q, q * .92) for q in r], .10, n=7)
    sl = [(1.10, .20, .80), (1.10, .0, 1.35), (.98, -.05, 1.95), (1.04, -.02, 2.45), (1.30, .03, 2.66)]; B.tube(sl, [(.08, .20), (.23, .42), (.25, .44), (.19, .32), (.06, .14)], .05, (1, 0, 0), tag="wet", cut=True)
    for s in (1, -1): tb([(sl[0][0] - .30, s * .02 + .2, .66)] + [(sl[i][0] - .10 - .06 * (i in (0, 4)) + rnd.uniform(-.02, .02), sl[i][1] + s * ((.13, .30, .33, .26, .10)[i] + rnd.uniform(-.02, .02)), sl[i][2]) for i in range(5)] + [(sl[4][0] - .24, s * .01 + .03, 2.78)], [.03, .045, .075, .09, .07, .045, .02], .09, "wet", ax=False)      # 벌어진 입술: 위아래 끝이 몸속으로 스며들며 모인다
    for i in range(5): z = .98 + .33 * i; bl((.62 + .05 * math.sin(i * 2), .06 * math.sin(i * 3), z), rnd.uniform(.10, .15), .05, "sac")
    bl((1.62, .04, 2.98), (.32, .22, .13), .08, rot=(0, 12, 0)); bl((1.35, .04, 3.12), (.30, .26, .12), .08); maw((1.80, .04, 2.84), (.8, 0, -.6), (0, 1, 0), .075, .13, .18, 11, .09, 2, .2, 3)
    H = []
    for i in range(12):
        t = (i + .4) / 12; q = V((np.interp(t, [0, .25, .55, .8, 1], [p[0] for p in sl]), np.interp(t, [0, .25, .55, .8, 1], [p[1] for p in sl]), .82 + 1.85 * t)); L = (.34 + .52 * math.sin(math.pi * min(1, t * 1.02 + .02))); w = np.interp(t, [0, .3, .6, .85, 1], [.14, .33, .36, .28, .12])
        for s in (1, -1):
            l = L * rnd.uniform(.62, 1.32); q_ = q + V((0, 0, rnd.uniform(-.05, .05))); sp = rnd.uniform(.20, .46); dz = rnd.uniform(-.30, .12); a, b, c, e = q_ + V((-.22, s * w * .9, 0)), q_ + V((l * .28, s * (w + sp * l), .03)), q_ + V((l * .75, s * (w + (sp + .04) * l), dz * .4 * l)), q_ + V((l * rnd.uniform(1.0, 1.25), s * (w - rnd.uniform(-.12, .12) * l), dz * l)); H.append((s, i, a, b, c, e))
            if rnd.random() > .08: horn([tuple(p) for p in (a, b, c, e)], [.050, .045, .032, .004], "b0", "bone", 8, 4, .7)
    n = V((0, 0, 1))
    for i in range(1, 15):
        k = i / 15 * 8; j = int(k); p = V(C[j]).lerp(V(C[j + 1]), k - j); d = (V(C[j + 1]) - V(C[j])).normalized(); s_ = d.cross(n).normalized(); R_ = r[j] + (r[j + 1] - r[j]) * (k - j)
        for s in (1, -1):
            if rnd.random() < .15: continue
            o = p + s_ * s * R_ * .85 - n * R_ * .25; horn([tuple(o), tuple(o + s_ * s * R_ * .55 + n * R_ * .12 - d * .06), tuple(V((*(o + s_ * s * R_ * .95 - d * .22).xy, .02)))], [R_ * .20, R_ * .14, .004], "b0", "bone", 7, 3)
    back = lambda R: (np.where(R.P[:, 2] > .85, -R.N[:, 0] * .9 + .2, R.N[:, 2] * .9 - .05)) + .8 * (R.P[:, 2] > 2.85) * (R.N[:, 2] > 0)
    SL = np.array(sl)
    def slot(R):                                                                                                                   # 열린 배 안쪽: 가운데를 바라보는 겉면은 속살이다
        z = np.clip(R.P[:, 2], .8, 2.66); c = np.stack([np.interp(z, SL[:, 2], SL[:, 0]) + .10, np.interp(z, SL[:, 2], SL[:, 1]), z], 1); q = c - R.P; l = np.linalg.norm(q, axis=1) + 1e-6; return sm(.05, .35, (q * R.N).sum(1) / l) * sm(.62, .50, l) * (R.P[:, 2] > .7)
    HI = skin(back, .17, .040, glow=lambda R: sm(.9, 1.6, R.P[:, 2]) * sm(.75, .2, R.N[:, 0]), inner=slot, wound=lambda R: .55 * np.where(R.P[:, 2] < .85, sm(-.1, -.7, R.N[:, 2]), sm(.3, .8, R.N[:, 0])))
    for s in (1, -1):
        L = [h for h in H if h[0] == s]
        for a, b in zip(L[:-1], L[1:]): sheet([a[2], a[3], a[4]], [b[2], b[3], b[4]], 22, 10, .0, "membrane", .009, 9, .6, .85, a[1] + (s > 0) * 20)
    for i in range(16): a, b = rnd.choice([h for h in H if h[0] > 0]), rnd.choice([h for h in H if h[0] < 0]); (abs(a[1] - b[1]) < 3) and strand(a[rnd.choice((3, 4))], b[rnd.choice((3, 4))], rnd.uniform(.02, .16), .022)
    sheet([(sl[i][0] - .16, sl[i][1] + (.10, .26, .29, .22, .08)[i], sl[i][2]) for i in range(1, 4)], [(sl[i][0] - .16, sl[i][1] - (.10, .26, .29, .22, .08)[i], sl[i][2]) for i in range(1, 4)], sag=.06, web=.16, cells=24, seed=9, th=.008, bulge=(-.05, 0, 0), mat="membrane")
    for h in H: rnd.random() < .5 and drip(h[4], rnd.uniform(.12, .55), .015)
    for i in range(5):
        for s in (1, -1): eye((1.72 - .09 * i, .04 + s * (.15 + .022 * i), 3.03 + .02 * i), .026 - .002 * i, (.4, s, .3), "b0")
    drips(HI, 26, .6, .022, seed=8, zmin=1.2)
def mound():
    """걷는 살언덕(뿌리 갈래): 높이 약 11m, 길이 14m. 뿌리 같은 기둥 여럿으로 끌며 걷는 산란체. 옆구리에 무너진 입, 배 밑에 알주머니."""
    begin("mound", .042, 4.6, 6)
    for c, r, rt in (((0, 0, 6.2), (4.0, 3.1, 2.3), (0, 8, 0)), ((-2.9, .7, 7.0), (2.7, 2.4, 2.3), (0, -15, 10)), ((2.9, -.3, 5.2), (2.5, 2.3, 2.0), (0, 25, 0)), ((-1.4, .5, 9.0), (1.7, 1.5, 1.9), (10, -20, 0))): bl(c, r, 1.0, rot=rt)
    for i in range(9): a = rnd.uniform(-150, 30); z = rnd.uniform(4.6, 8.2); q = V((0, 0, z)); tb([q + V((-3.8 + .8 * i, -1.8 + .15 * i, .9)), q + V((-3.0 + .8 * i, -3.0 + .12 * i, -.2)), q + V((-2.1 + .8 * i, -2.5, -1.3))], [.35, rnd.uniform(.5, .85), .25], .35, ax=False)
    BONES.update({f"m{i}": (None, V(a), V(b)) for i, (a, b) in enumerate((((-5, .5, 7), (-1, .3, 6.6)), ((-1, .3, 6.6), (4.5, -.3, 5)), ((-1.8, .5, 6.5), (-1.3, .5, 10.5))))})
    for i, (a, d, L) in enumerate(((20, 5.8, 1), (-28, 6.6, 1.1), (-66, 4.9, .95), (-112, 5.2, 1), (-152, 6.6, 1), (165, 7.0, 1.15), (118, 5.2, 1), (68, 5.0, 1))):
        h = pol(d * .42, a, 5.3 + rnd.uniform(-.4, .4)); k = pol(d * .86, a + rnd.uniform(-8, 8), 4.3 * rnd.uniform(.75, 1.05)); m = pol(d * .88, a, 1.8); f = pol(d, a + rnd.uniform(-6, 6), .25); r = rnd.uniform(.62, .95); limb([h, k, m, f], [r * 1.25, r * .72, r * .46, r * .62], 0, mus=3); flute([h, k, m, f], [r * 1.25, r * .80, r * .56, r * .75], 7, .30, 60, .16)
        for j in range(7): b = a + (j - 3) * 32 + rnd.uniform(-12, 12); L_ = rnd.uniform(1.4, 3.6); e = f + pol(L_, b + rnd.uniform(-25, 25)); m_ = f + pol(L_ * .5, b); tb([f + V((0, 0, .45)), f + pol(L_ * .22, b, .22), V((m_.x, m_.y, .16)), V((e.x, e.y, -.03))], [r * .42, r * .30, r * .19, .03], .2, ax=j % 2 == 0)
    maw((3.55, -1.95, 5.5), (.78, -.62, -.12), (.10, .30, 1), 1.15, 1.75, 2.4, 23, 1.05, 3, .26, 14, bite=.1)
    for i in range(3): a = V((3.2, -1.7, 5.0)); tb([a, a + V((1.3 + .3 * i, -1.1 - .3 * i, -.5)), a + V((1.9 + .4 * i, -1.5 + .5 * i, -2.0)), a + V((2.4 + .2 * i, -1.3 + .7 * i, -3.4 + .5 * i))], [.30, .24, .18, .06], .2, "wet")
    for i, (x, y, z, L) in enumerate(((-3.6, .6, 8.6, 1.5), (-2.5, -.6, 9.2, 1.1), (-.6, 1.3, 9.6, 1.0), (-1.3, .2, 10.2, 1.0), (.8, .3, 8.2, 1.2), (2.2, .6, 6.9, 1.0))): p = V((x, y, z)); L *= 1.5; q = p + V((-.7, rnd.uniform(-.5, .5), L)); w = rnd.uniform(.26, .46); tb([p - V((0, 0, .9)), p, q], [w * 1.7, w * 1.15, w], .4, ax=False); B.tube([tuple(p.lerp(q, .2)), tuple(q.lerp(p, -.3))], [w * .5, w * .78], .06, tag="wet", cut=True)
    for i in range(13): bl((rnd.uniform(-3.4, 2.2), rnd.uniform(-2.0, 1.2), rnd.uniform(3.3, 4.5)), rnd.uniform(.5, 1.0) * arr((1, 1, 1.35)), .25, "sac")
    HI = skin(lambda R: R.N[:, 2] * 1.1 - .25 + .5 * sm(6, 9, R.P[:, 2]), .20, .045, big=.045, glow=lambda R: sm(6.0, 7.5, R.P[:, 2]))
    for i, (x, y, z, w, n) in enumerate(((-4.2, -1.0, 8.6, 1.3, (-.5, -.5, .7)), (-2.4, -1.4, 9.4, 1.1, (-.1, -.8, .6)), (-.2, -1.6, 8.7, 1.4, (.2, -.7, .7)), (1.9, -1.4, 7.6, 1.2, (.3, -.6, .8)), (-1.0, 1.9, 9.3, 1.3, (0, .8, .6)), (-3.8, 1.9, 8.6, 1.2, (-.4, .7, .6)))): p = V((x, y, z)); n = V(n).normalized(); u = (V((1, 0, -.35)) - n * n.x).normalized(); husk([(p - u * w * 1.2 - n * .55, n, w * .3, w), (p - u * w * .3 + n * .1, n, w * .85, w * 1.1), (p + u * w * .8 + n * .3, n, w * .6, w), (p + u * w * 1.5 + n * .35, n, w * .10, w * .5)], .14, rough=.12)
    for i, (a, b) in enumerate((((-1.6, -2.6, 3.9), (1.6, -2.7, 4.0)), ((-4.3, -1.8, 4.2), (-2.4, -2.5, 3.7)), ((1.8, 2.4, 3.9), (-1.4, 2.4, 4.0)))): a, b = V(a), V(b); sheet([a, a.lerp(b, .5) - V((0, 0, .3)), b], [V((a.x * 1.05, a.y * 1.25, .1)), V(((a.x + b.x) / 2, a.y * 1.2, .1)), V((b.x * 1.05, b.y * 1.25, .1))], 60, 40, web=.42, cells=46, seed=11 + i, th=.035)
    drips(HI, 90, 2.4, .075, seed=9, zmin=2.)
def tunnel(L=15., W=3.1, H=4.35, nu=300, nv=240):
    """하이브 속 복도: 갈비처럼 마디진 점막 벽. 매달린 것이 있는 자리를 보여 주는 배경."""
    x = np.linspace(-L * .72, L * .5, nu + 1); a = np.linspace(0, 2 * np.pi, nv, endpoint=False); X, A = np.meshgrid(x, a, indexing="ij"); s, c = np.sin(A), np.cos(A); Y = W * np.sign(s) * np.abs(s) ** .85; Z = np.where(c > 0, H * .42 + H * .58 * np.abs(c) ** .9, H * .42 * (1 - np.minimum(1, np.abs(c) * 1.55))); P = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(F32); ph = (X + .35 * noise(P / 1.3, 3).reshape(X.shape)) / 1.55 * 2 * np.pi
    rib = np.maximum(0, np.cos(ph)) ** 5 * (Z > .15) * .34; bump = .16 * noise(P / .8, 5).reshape(X.shape) + .05 * noise(P / .2, 6).reshape(X.shape) + .06 * (1 - np.abs(noise(P / np.array((1.6, .35, .35)), 9).reshape(X.shape))) ** 6; n = np.stack([X * 0, -Y, H * .45 - Z], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9; k = (Z > .1) + (Z <= .1) * .25; P = (np.stack([X, Y, Z], -1) + n * ((rib + bump) * k)[..., None]).reshape(-1, 3); g = lambda i, j: i * nv + j % nv
    F = np.array([(g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)) for i in range(nu) for j in range(nv)], np.int32); q = np.clip(rib * 3.2, 0, 1).ravel(); EX.append(obj("tunnel", P, F, "wall", {"creep": 1. - .95 * (q > .35), "pe": q, "damp": sm(.25, .0, P[:, 2]) * .36 * sm(.0, .4, noise(P / .9, 8))}))
    for i in range(46): x_, y_ = rnd.uniform(-7, 3.2), rnd.uniform(-1.6, 1.6); drip((x_, y_, H - .12 - .25 * abs(y_) ** 1.6), rnd.uniform(.15, 1.1), rnd.uniform(.012, .03))
def hanger():
    """매달린목소리(목소리 갈래): 동굴 천장에 납작하게 달라붙은 갓. 갓 밑에서 굵기와 길이가 다른 목이 한 다발로 꼬여 늘어지고, 끝마다 다른 목소리를 낸다. 몸통도 머리도 두 팔도 없다. 늘어진 길이 약 3.4m.
    실루엣: 천장을 덮은 넓은 갓과 짧은 갈고리 다리 아홉 + 한 줄로 꼬여 내려온 목 다발. 목은 저마다 다른 쪽으로 휜다(다리처럼 나란히 서지 않는다)."""
    begin("hanger", .0100, .92, 12); top = lambda x, y: 4.10 - .20 * abs(y)
    bl((-.10, .02, 3.66), (1.06, .86, .27), .1); bl((.18, -.10, 3.52), (.62, .56, .26), .14); bl((-.34, .16, 3.50), (.46, .44, .24), .14)
    for i in range(11): a = 360 * i / 11 + rnd.uniform(-9, 9); d = pol(1, a); tb([V((-.05, 0, 3.52)) + d * .25, V((-.08, 0, 3.53)) + d * .62, V((-.10, .02, 3.58)) + V((d.x * 1.02, d.y * .84, 0))], [.05, .062, .035], .06, ax=False)                              # 갓 밑면을 받치는 살기둥
    ARM = []
    for i, (a, L) in enumerate(((8, .95), (47, .72), (84, 1.12), (121, .80), (160, 1.0), (199, .74), (236, 1.15), (281, .82), (327, 1.06))):      # 갈고리 다리: 손이 없다. 세 번 꺾인 마른 마디 끝이 통째로 굽은 갈고리다
        d = pol(1, a); b = V((-.10 + d.x * .90, d.y * .74, 3.62)); k = b + d * .26 * L + V((0, 0, -.16 - .07 * (i % 3))); k2 = b + d * .52 * L + V((0, 0, .02)); f_ = b + d * .60 * L; f_.z = top(f_.x, f_.y) - .20; P = [b, k, k2, f_]; ARM.append(P); limb(P, [.115, .062, .048, .040], 0, mus=2)
        horn([tuple(f_ - V((0, 0, .06))), tuple(f_ + V((0, 0, .12)) + d * .03), tuple(f_ + V((0, 0, .24)) - d * .06), tuple(f_ + V((0, 0, .25)) - d * .19)], [.044, .038, .026, .004], "b0", "bone", 12, 6, ridge=.05)
    for _ in range(34):                                                                                                                # 울림주머니: 한쪽에 몰려 난 크고 작은 물집 떼
        a = rnd.gauss(205, 42); r = rnd.choice((.045, .06, .06, .08, .11)); q = pol(rnd.uniform(.34, .74), a, 3.42 - .14 * rnd.random()); bl(q, (r, r * rnd.uniform(.8, 1.1), r * rnd.uniform(1., 1.5)), .025, "sac")
    # ---- 목 다발: 굵은 목 하나를 두 목이 감고 내려오다 저마다 다른 높이에서 갈라진다
    TH = (([(.02, 0, 3.42), (-.06, .04, 2.95), (.06, -.05, 2.45), (-.05, .02, 1.95), (.10, .06, 1.45), (.34, .02, 1.08), (.62, -.03, .96)], [.27, .180, .150, .130, .115, .110, .175], (.93, -.05, -.30), .148),
          ([(.20, .22, 3.40), (.20, .22, 2.98), (-.08, .27, 2.55), (-.26, .05, 2.20), (-.30, -.10, 1.86), (-.46, -.14, 1.62)], [.20, .125, .100, .090, .085, .130], (-.55, -.12, -.83), .106),
          ([(-.10, -.26, 3.40), (.04, -.27, 2.92), (.26, -.18, 2.55), (.46, .02, 2.30), (.62, .22, 2.32), (.70, .34, 2.50)], [.19, .115, .092, .082, .085, .140], (.42, .50, .76), .114))
    for P, r, d, m_ in TH:
        tb(P, r, .05, n=7)
        C_, Q_ = spline([tuple(q) for q in P], [(x, x) for x in r], 10); m0, m1 = int(len(C_) * .26), int(len(C_) * .90); G_ = []                          # 목 앞이 길게 찢어져 숨통이 드러났다: 젖은 골과 그 안을 가로지르는 물렁뼈 마디
        for i in range(m0, m1): dd = V(C_[i + 1] - C_[i - 1]).normalized(); o = V((1, -.35, .15)); o = (o - dd * o.dot(dd)).normalized(); G_.append((V(C_[i]), o, dd.cross(o), float(Q_[i][0])))
        S_ = [G_[int(x)] for x in np.linspace(0, len(G_) - 1, 14)]; g0 = rnd.randint(5, 8); WD = [.08 if j in (0, 13) else .07 if j == g0 else rnd.uniform(.20, .34) if j in (1, 12, g0 - 1, g0 + 1) else rnd.uniform(.34, .66) for j in range(14)]; sh_ = [.22 * math.sin(1.1 * j + len(P)) + rnd.uniform(-.08, .08) for j in range(14)]; wd = lambda j: float(np.interp(j / (len(G_) - 1) * 13, range(14), WD)); so = lambda j: float(np.interp(j / (len(G_) - 1) * 13, range(14), sh_)); B.tube([tuple(c + o * w * 1.02 + s * w * sh_[j]) for j, (c, o, s, w) in enumerate(S_)], [w * WD[j] for j, (_, _, _, w) in enumerate(S_)], .015, tag="wet", cut=True)
        tb([c + o * w * .92 + s * w * (sh_[j] + WD[j] * rnd.uniform(.95, 1.2)) for j, (c, o, s, w) in enumerate(S_)], [w * rnd.uniform(.06, .20) for *_, w in S_], .02, ax=False); tb([c + o * w * .92 + s * w * (sh_[j] - WD[j] * rnd.uniform(.95, 1.2)) for j, (c, o, s, w) in enumerate(S_)], [w * rnd.uniform(.06, .20) for *_, w in S_], .02, ax=False)
        acc = 0.
        for j in range(1, len(G_)):
            acc += (G_[j][0] - G_[j - 1][0]).length; c, o, s, w = G_[j]
            if acc > w * rnd.uniform(.36, .62) and wd(j) > .26:
                acc = 0.; dd = o.cross(s); tl = rnd.uniform(-.22, .22); a0, a1 = rnd.choice(((-1, 1), (-1, 1), (-1, 1), (-1, -.05), (.1, 1), (0, 0)))
                if a0 == a1: continue                                                                                                 # 빠진 마디
                k_ = rnd.uniform(.08, .15); tb([c + o * w * (.74 - .10 * (1 - x * x)) + s * w * (so(j) + x * wd(j) * 1.05) + dd * w * tl * x for x in np.linspace(a0, a1, 5)], [w * k_, w * k_ * rnd.uniform(.9, 1.4), w * k_ * 1.3, w * k_ * rnd.uniform(.9, 1.3), w * k_ * (1 if a1 == 1 else .5)], .012, "raw", ax=False, n=3)
        ringed(P, r, 1.15, .11, 150, (1, -.35, .15), .22, .90, "hide")
        for i in range(1, len(P) - 1): FOLD.append((P[i], tuple((V(P[i + 1]) - V(P[i - 1])).normalized()), r[i] * 1.3, .045, .012, None))
    for a, z, l, r in ((40, 3.36, .34, .055), (200, 3.34, .46, .060), (295, 3.38, .28, .045), (120, 3.38, .40, .05)): b = pol(.36, a, z); tb([b, b + V((.03, .02, -l * .6)), b + V((.0, .05, -l))], [r * 1.5, r, r * 1.25], .05, ax=False)                              # 아직 벌어지지 않은 목의 싹
    for P, r, d, m_ in TH: e = V(P[-1]); d = V(d).normalized(); maw(tuple(e + d * r[-1] * .62), tuple(d), (0, .15, 1) if abs(d.z) < .8 else (1, 0, .1), m_, m_ * .74, m_ * 2.6, 13, m_ * .42, 2, .34, 4)
    tunnel()
    HI = skin(lambda R: -1.25 + 2.0 * sm(.15, .7, R.N[:, 2]) * sm(1.02, .85, np.hypot((R.P[:, 0] + .1) / 1.06, R.P[:, 1] / .86)) * sm(3.5, 3.65, R.P[:, 2]), .15, .020, glow=lambda R: sm(3.1, 2.7, R.P[:, 2]) * .8 + .5 * sm(3.55, 3.4, R.P[:, 2]), lipw=(.022, .006))
    for i in range(9):                                                                                                                # 다리 사이에 처진 막
        P, Q = ARM[i], ARM[(i + 1) % 9]; i in (2, 5) or sheet([P[0].lerp(P[1], .35), P[1], P[2]], [Q[0].lerp(Q[1], .35), Q[1], Q[2]], sag=.10, web=.5, cells=26, seed=5 + i, th=.006, nu=34, nv=34, mat="membrane")
    for i in range(12): x, y = rnd.uniform(-1.8, 1.8), rnd.uniform(-1., 1.); drip((x, y, 4.12 - .2 * abs(y)), rnd.uniform(.2, 1.0), .020)
    drips(HI, 9, .35, .012, seed=5, zmin=.5, sel=lambda P: P[:, 2] < 2.2)

# ====================================================== 하이브와 첨탑 ======================================================
RIBS = []; PORES = []; SACS = []
def surf(P, R_, t, a):
    """줄기 겉의 자리와 바깥 방향. t = 길이(0~1), a = 둘레 각도(0 = +x, 90 = +y)."""
    x = t * (len(P) - 1); i = min(int(x), len(P) - 2); f = x - i; d = (P[i + 1] - P[i]).normalized(); s = V((1, 0, 0)) - d * d.x; s = (s if s.length > .05 else V((0, 1, 0))).normalized(); u = d.cross(s); o = s * math.cos(rad(a)) + u * math.sin(rad(a)); return P[i].lerp(P[i + 1], f), o, d, R_[i] + (R_[i + 1] - R_[i]) * f
def ribs(P, R_, step, w, i0=.1, i1=.9, miss=.2):
    """살 밑에서 밀고 올라온 갈비뼈: 길이와 굵기와 기울기가 저마다 다르고, 두 끝은 살 속으로 사라진다. 살 두둑을 먼저 돋우고 뼈는 skin 뒤에 grow()가 심는다."""
    P = [V(p) for p in P]; L = sum((b - a).length for a, b in zip(P[:-1], P[1:])); z = i0; a0 = rnd.uniform(0, 360)
    while z < i1:
        _, _, _, r = surf(P, R_, z, 0); z += step * r / L * rnd.uniform(.45, 1.7); a0 += rnd.uniform(-50, 50) + 180 * (rnd.random() < .5)
        if rnd.random() < miss or z >= i1: continue
        g = rnd.uniform(70, 190); q = w * r * rnd.choice((.45, .7, 1., 1.5)) * rnd.uniform(.85, 1.15); tl = rnd.uniform(-.35, .35); br = rnd.uniform(.35, .65); L_ = []
        for j in range(9): x = j / 8; c, o, d, rr = surf(P, R_, min(max(z, 0), 1), a0 + g * (x - .5)); L_.append((c + o * rr * (.76 + .33 * math.sin(math.pi * x) ** .5) + d * rr * (tl * (x - .5) + .07 * math.sin(3 * x + br * 9)), q * (.55 + .45 * math.sin(math.pi * x))))
        tb([c - (c - surf(P, R_, min(z, 1), 0)[0]).normalized() * q * .85 for c, _ in L_], [e * 1.15 for _, e in L_], q * 1.2, ax=False, n=3); RIBS.append(L_)
def pore(c, o, r, dep=2.4):
    """숨구멍: 입술처럼 돋은 테 가운데가 파였다. 파내기는 살을 다 붙인 뒤 dig()가 한다."""
    bl(c - o * r * .35, r * 1.55, r * .9); PORES.append((c, o, r, dep))
def sac(c, o, r):
    """살에 묻힌 반투명 알주머니 자리: 굴을 파고 테를 두른다. 막과 속의 웅크린 것은 grow()가 넣는다."""
    d, s, u = basis(o); tb([c + o * r * .30 + (s * math.cos(rad(a)) + u * math.sin(rad(a))) * r * rnd.uniform(.98, 1.12) for a in range(0, 361, 40)], [r * rnd.uniform(.20, .38) for _ in range(10)], r * .35, ax=False, n=3); SACS.append((c, o, r))
def dig():
    for c, o, r in SACS: bl(c + o * r * .15, r * 1.02, r * .12, "wet", cut=True)
    for c, o, r, dep in PORES: B.tube([tuple(c + o * r), tuple(c), tuple(c - o * r * dep + V((0, 0, -.3 * r)))], [r * 1.05, r * .8, r * .4], r * .25, tag="wet", cut=True, n=3)
def grow():
    """갈비뼈, 알주머니의 막과 속."""
    for i, L_ in enumerate(RIBS):
        if any((p - c).length < r * 1.45 for p, _ in L_ for c, _, r in SACS) or any(r > .3 * SC / 5 and (p - c).length < r * 1.3 for p, _ in L_ for c, _, r, _ in PORES): continue
        tusk([c for c, _ in L_], [q for _, q in L_], i * 3 + 1, 22, 4)
    for i, (c, o, r) in enumerate(SACS):
        d, s, u = basis(o); m, k = 40, 64; th, ph = np.meshgrid(np.linspace(0, np.pi, m), np.linspace(0, 2 * np.pi, k, endpoint=False), indexing="ij"); X = np.stack([np.cos(th), np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph)], -1).reshape(-1, 3); q = 1 + .10 * noise((X * 1.6 + i * 5).astype(F32), i) + .035 * noise((X * 5 + i).astype(F32), i + 9) - .10 * np.clip(X[:, 0], 0, 1); W = np.array([tuple(d), tuple(s), tuple(u)])
        F = [(a * k + b, a * k + (b + 1) % k, (a + 1) * k + (b + 1) % k, (a + 1) * k + b) for a in range(m - 1) for b in range(k)]; EX.append(obj("sac", arr(tuple(c)) + (X * q[:, None] * r * (.97, .99, .99)) @ W, F, "sacskin", {"t": np.repeat(np.linspace(0, 1, m), k)}))
        EX.append(obj("core", arr(tuple(c - o * r * .62)) + (X * r * (.30, .80, .80)) @ W, F, "sacglow"))                              # 뒤에서 비치는 속살
        A = [c + (d * (.12 + .30 * math.cos(x)) + s * .52 * math.cos(x * 1.1 + i) + u * .55 * math.sin(x * 1.1 + i)) * r for x in np.linspace(0, 4.4, 7)]; tusk(A, [r * v for v in (.10, .30, .34, .24, .19, .12, .04)], 70 + i, 24, 5, "horn", "fetus")      # 웅크린 것: 머리 쪽이 굵고 꼬리로 갈수록 가늘다
    RIBS.clear(); SACS.clear(); PORES.clear()
def slab(c, r, th, tilt, az, seed):
    """밀려 올라온 땅판: 부서진 다각형 윗면과 거친 옆면. az = 들린 쪽 방향."""
    g = np.random.default_rng(seed); k = 56; a = np.linspace(0, 2 * np.pi, k, endpoint=False); m = g.integers(5, 9); va = np.sort((np.arange(m) + g.uniform(-.3, .3, m)) * 2 * np.pi / m); Vx = np.stack([np.cos(va), np.sin(va)], 1) * g.uniform(.65, 1.15, m)[:, None]; R_ = np.full(k, 9.); D = np.stack([np.cos(a), np.sin(a)], 1)
    for i in range(m): p, e = Vx[i], Vx[(i + 1) % m] - Vx[i]; n = np.array((e[1], -e[0])); h = (p @ n); q = D @ n * np.sign(h); R_ = np.minimum(R_, np.where(q > 1e-3, abs(h) / np.maximum(q, 1e-3), 9.))
    R_ = R_ * (1 + .05 * noise(np.stack([a * 3, a * 0 + seed, a * 0], 1).astype(F32), seed)); lay = [(.0, 0, 0), (.3, 0, 0), (.6, 0, 0), (.85, 0, 0), (.96, -.03, 0), (1., -.12, .3), (1.02, -.35, 1), (.96, -.62, 1), (.99, -.85, 1), (.80, -1., 1), (.3, -1.05, .5)]
    P = np.concatenate([np.stack([D[:, 0] * R_ * r * f, D[:, 1] * R_ * r * f, np.full(k, z * th)], 1) for f, z, _ in lay]); s_ = np.repeat([q for *_, q in lay], k); nz = lambda f, o: noise((P / (r * f)).astype(F32) + o + seed, seed + o); P[:, 2] += r * (.05 * nz(.5, 1) + .025 * nz(.13, 2)); P[:, :2] *= (1 + s_ * (.06 * nz(.22, 3) + .03 * nz(.07, 4)))[:, None]
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(rad(az), 4, "Z") @ Matrix.Rotation(rad(-tilt), 4, "Y") @ Matrix.Rotation(rad(g.uniform(0, 360)), 4, "Z"); M = np.array(M); P = P @ M[:3, :3].T + M[:3, 3]; F = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(lay) - 1) for j in range(k)] + [tuple((len(lay) - 1) * k + j for j in range(k))]
    EX.append(obj("slab", P, F, "soil", {"pe": np.repeat([.5, .5, .5, .4, .2, .1, .4, .5, .3, .5, .5], k)}))
def rift(P, r, n, size, seed):
    """갈라진 땅: 꺾이며 뻗은 틈을 따라 살이 비집고 나오고, 양옆 땅판이 바깥으로 들려 넘어갔다."""
    P = [V(p) for p in P]; tb([p - V((0, 0, r * .62)) for p in P], [r * v for v in np.linspace(1, .3, len(P))], r * .4, "raw", ax=False)
    for i in range(n):
        t = (i + rnd.uniform(.1, .9)) / n; x = t * (len(P) - 1); j = min(int(x), len(P) - 2); c = P[j].lerp(P[j + 1], x - j); d = (P[j + 1] - P[j]).normalized(); s = V((-d.y, d.x, 0)) * (1 if i % 2 else -1); w = r * (1 - .78 * t); q = size * rnd.uniform(.45, 1.2) * (1 - .55 * t); az = math.degrees(math.atan2(-s.y, -s.x)); tl = rnd.uniform(16, 50); SLABS.append((c + s * (w * .45 + q * .62) + V((0, 0, q * .34 * math.sin(rad(tl)))), q, q * rnd.uniform(.25, .45), tl, az + rnd.uniform(-22, 22), seed + i)); rnd.random() < .7 and SLABS.append((c + s * rnd.uniform(-1, 3) * q * .8 + V((0, 0, q * .04)), q * rnd.uniform(.14, .32), q * .14, rnd.uniform(0, 60), rnd.uniform(0, 360), seed + 50 + i))
SLABS = []
HOPEN = (58, -13)
def hive():
    """하이브: 땅이 길게 갈라진 틈에서 숨통 굴뚝 다발이 밀고 올라왔다. 굵기와 높이가 다른 열네 줄기가 서로 기대어 한쪽으로 물결치듯 높아지고, 겉에는 숨구멍이 숭숭하다. 앞의 세로로 찢긴 틈이 큰길 입구 → 굽은 목길 → 큰 방(지름 44m) → 가운데 굴뚝으로 이어진다."""
    begin("hive", .50, 15., 9); [q.clear() for q in (RIBS, PORES, SACS, SLABS)]; T = []
    ST = [(-8, 14, 122, 13, 7.6, 2, 20), (-4, -7, 103, 12.5, 7.4, 5, 10), (-20, -16, 80, 11, 6.6, -4, 4), (9, 25, 93, 11, 6.2, 7, 24), (4, 0, 76, 12, 6.6, 19, -4), (-6, 40, 70, 10, 5.8, 1, 30), (14, -24, 66, 10.5, 6.2, 7, -2), (-12, -36, 58, 9.5, 5.6, -3, -6), (14, 42, 45, 9, 5.2, 9, 22), (28, 21, 57, 9, 5., 8, 13), (-2, -50, 34, 8.5, 4.8, 3, -9), (33, -35, 47, 9.5, 5.4, 8, -4), (-30, 4, 62, 10, 5.8, -9, 8), (-26, 29, 52, 9.5, 5.4, -7, 20), (40, 5, 41, 9.5, 5., 7, 9), (24, -46, 25, 7.5, 4.2, 6, -8), (30, 40, 28, 7.5, 4., 8, 12), (-34, -30, 36, 8.5, 5., -10, -6)]
    bl((30, -13, 8), (34, 27, 34), 10.); bl((-2, 0, 6), (36, 50, 26), 6.); bl((22, -8, 4), (30, 26, 27), 6.); bl((4, -34, 2), (28, 24, 16), 6.); bl((6, 38, 2), (26, 24, 17), 6.)
    for n, (x, y, H, r0, r1, lx, ly) in enumerate(ST):
        P, W = [], []; b = rnd.uniform(-1, 1) * (n != 4); r1 *= rnd.uniform(.72, 1.0); fl = rnd.choice((.25, .4, .6)); sp = V((lx, ly, 0)).normalized() * rnd.uniform(1, 9) * (n != 4)
        for t in (0, .16, .34, .52, .70, .86, 1.): e = t ** 1.7; P.append(V((x + lx * e + b * 3.2 * math.sin(5.2 * t), y + ly * e + b * 2.6 * math.cos(4.1 * t + 1), -4 + (H + 4) * t)) + sp * max(0, t - .72) / .28); W.append((r0 + (r1 - r0) * t ** .7) * (1 + .10 * math.sin(7 * t + n * 2)) + (r1 * fl if t == 1. else 0) + 3.6 * (1 - t) ** 3)
        tb(P, W, 3.4); T.append((P, W)); flute(P, W, 6, .15, 40, 1.4); ringed(P, W, .34, .085, 70, None, .2, .96, "hide"); flute(P[1:], W[1:], 4, .08, 80, .7, "raw"); ribs(P, W, .8, .13, .22, .86, .3); d = (P[-1] - P[-2]).normalized(); L = [surf(P, W, 1., a) for a in range(0, 361, 30)]; j_ = [rnd.uniform(.05, .55) for _ in L]; tb([c + o * r * rnd.uniform(.90, 1.02) + d * r * (j - .1) for (c, o, _, r), j in zip(L, j_)], [W[-1] * rnd.uniform(.16, .27) for _ in L], W[-1] * .30, "hide", ax=False, n=3)
        for _ in range(int(7 + H / 9)):                                                                                             # 숨구멍: 큰 것 몇과 작은 것 여럿이 모인다
            t, a = rnd.uniform(.18, .92), rnd.uniform(0, 360)
            for j in range(rnd.choice((1, 1, 2, 4))): c, o, d, r = surf(P, W, min(.95, max(.12, t + rnd.uniform(-.045, .045) * (j > 0))), a + rnd.uniform(-30, 30) * (j > 0)); pore(c + o * r * .97, o, rnd.choice((.55, .7, .9, 1.3, 1.9)) * (1 if j == 0 else .7))
    for i in range(16):                                                                                                              # 낮은 숨대: 치마 살에서 돋은 작은 굴뚝
        a = rnd.uniform(0, 360); c = V((4 + 42 * math.cos(rad(a)), 2 + 56 * math.sin(rad(a)), 0))
        if c.x > 25 and -34 < c.y < 10: continue
        h, r = rnd.uniform(9, 25), rnd.uniform(1.6, 3.4); o = pol(1, a); P = [c - V((0, 0, 4)), c + o * h * .10 + V((0, 0, h * .5)), c + o * h * rnd.uniform(.2, .5) + V((0, 0, h))]; tb(P, [r * 1.9, r * 1.05, r * 1.15], 2.4, ax=False); d = (P[2] - P[1]).normalized(); PORES.append((P[2] + d * r * .9, d, r * .82, 5.))
    for i, (n, t, a, r) in enumerate(((0, .52, -20, 4.6), (4, .46, 30, 4.0), (6, .55, -40, 4.2), (3, .42, 20, 4.8), (8, .55, 0, 3.2), (1, .74, -10, 3.4), (12, .5, 170, 4.4), (7, .5, -120, 3.8), (9, .4, -20, 3.4), (11, .5, -40, 2.8))): c, o, d, q = surf(*T[n], t, a); sac(c + o * (q - r * .05), o, r)
    for i in range(11):                                                                                                              # 갈라진 틈과 비집고 나온 살
        a = 360 * i / 11 + rnd.uniform(-13, 13); a = a if abs((a + 13 + 180) % 360 - 180) > 24 else a + 34; r0, L = rnd.uniform(40, 50), rnd.uniform(72, 118); P = []; b = a
        for j in range(6): q = r0 + (L - r0) * j / 5; b += rnd.uniform(-7, 7); P.append(pol(q, b, .2 - .5 * j / 5) * 1.)
        rift(P, rnd.uniform(2.2, 4.2), 9, rnd.uniform(6, 11), 100 * i + 7)
    for i in range(20):                                                                                                              # 팽팽한 힘줄: 땅판 밑에서 몸통으로 당겨 붙었다
        a = rnd.uniform(0, 360)
        if abs((a + 13 + 180) % 360 - 180) < 22: continue
        e = pol(rnd.uniform(56, 82), a, -1.5); s = pol(rnd.uniform(26, 36), a + rnd.uniform(-9, 9), rnd.uniform(15, 34)); w = rnd.uniform(.8, 1.7); tb([e, e.lerp(s, .12), e.lerp(s, .5) - V((0, 0, rnd.uniform(0, 1.5))), e.lerp(s, .9), s], [w * 2.6, w * 1.1, w * .72, w * 1.2, w * 2.4], 1.6, "raw", ax=False); SLABS.append((V((e.x, e.y, .3)) + pol(4, a + rnd.uniform(-60, 60)), rnd.uniform(3, 6), rnd.uniform(1, 2), rnd.uniform(12, 38), a + 180, 900 + i))
    ed = [((63, -3, -3), (64, -2, 10), (61, -4, 23), (54, -8, 36), (46, -11, 46)), ((63, -23, -3), (64, -24, 10), (61, -22, 23), (54, -18, 36), (46, -13, 46))]      # 세로로 찢긴 입구의 두 입술: 몸통 살에 붙어 있다
    for s, L in zip((1, -1), ed): L = [V(p) for p in L]; tb(L, [2.8, 2.7, 2.4, 2.0, 1.5], 5., "hide", ax=False); [tb([p + V((-3.5 - .5 * q + rnd.uniform(-2, 2), s * (2 + 1.7 * q + 2.2 * math.sin(q * 2 + k)), rnd.uniform(-3, 3))) for k, p in enumerate(L[q % 2:len(L) - (q % 3 == 0)])], [rnd.uniform(.6, 2.) for _ in L[q % 2:len(L) - (q % 3 == 0)]], 1.6, "raw" if q == 4 else "hide", ax=False) for q in range(9)]
    E = [(76, -13.5, 7.5), (60, -13, 9.5), (44, -9, 11), (30, -6, 10.5), (14, -3, 14), (0, 0, 20)]; Q4 = T[4][0]; CH = [(-1, .3, 30), Q4[3], Q4[4], Q4[5], Q4[6], Q4[6] + (Q4[6] - Q4[5]).normalized() * 9]
    B.tube(E, [(8.5, 7.4), (8., 10.5), (9., 10), (8, 9), (8, 8.5), (9, 9)], 1.5, tag="wet", cut=True); B.tube([(66, -13, 12), (62, -13, 20), (57, -12.6, 30), (50, -12, 41)], [(7.4, 7), (6., 7), (4., 7), (.8, 3)], 1.2, tag="wet", cut=True)
    bl((-2, 1, 21), (22, 20, 14), 2., "wet", cut=True); B.tube([tuple(p) for p in CH], [8.5, 6., 5., 4.4, 4.6, 5.6], 1.5, tag="wet", cut=True); B.tube([(-14, -8, 22), (-26, -26, 26), (-32, -46, 30)], [5, 4.2, 5], 1.2, tag="wet", cut=True); bl((-3, 0, 10.5), (7, 6, 7), 2.5, "sac")
    for n, (P, W) in enumerate(T):
        if n == 4: continue
        d = (P[-1] - P[-2]).normalized(); B.tube([tuple(P[-3].lerp(P[-2], .5)), tuple(P[-2]), tuple(P[-1]), tuple(P[-1] + d * W[-1] * .5), tuple(P[-1] + d * W[-1] * 1.4)], [W[-1] * .25, W[-1] * .48, W[-1] * .68, W[-1] * .82, W[-1] * 1.05], .8, tag="wet", cut=True)
        for _ in range(3): a = rnd.uniform(0, 360); c, o, e, r = surf(P, W, 1., a); c = c + o * r * .92 + d * W[-1] * 1.2; l = r * rnd.uniform(.7, 1.5); B.tube([tuple(c), tuple(c - d * l * .5), tuple(c - d * l)], [r * .20, r * .12, r * .03], .6, tag="wet", cut=True, n=3)      # 길게 찢긴 가장자리
    dig()
    for i in range(7):                                                                                                               # 입구 위쪽을 가로지르는 힘줄 발
        z = 21 + 3.1 * i + rnd.uniform(-1, 1); x = 66 - .52 * (z - 12) + rnd.uniform(-1, 1); y = max(2.0, 8. - .24 * (z - 14)); a, b = V((x, -13 - y - 1, z + rnd.uniform(-3, 3))), V((x + rnd.uniform(-2, 2), -13 + y + 1, z + rnd.uniform(-3, 3))); w = rnd.uniform(.55, 1.); tb([a, a.lerp(b, .3), a.lerp(b, .7), b], [w * 1.9, w, w * .9, w * 1.8], .8, "raw", ax=False)
    HI = skin(lambda R: R.N[:, 2] * .5 - .62 + .3 * sm(12, 0, R.P[:, 2]), .20, .016, big=.075, miss=.3, lipw=(.045, .010), bare=lambda R: .85 * sm(.10, .50, R.fbm(13, 3, 91, .6)) * sm(.0, .35, R.fbm(3.5, 3, 92) + .25), glow=lambda R: sm(18, 40, R.P[:, 2]) * sm(.05, .4, R.fbm(16, 2, 77)))
    grow(); [slab(*q) for q in SLABS]
    for a, b, i in ((0, 1, 3), (3, 0, 4), (4, 6, 5), (2, 12, 6)): p, q = T[a][0], T[b][0]; sheet([p[4], p[4].lerp(p[3], .8), p[3].lerp(p[2], .6)], [q[4], q[4].lerp(q[3], .9), q[3].lerp(q[2], .8)], 90, 60, 4, "membrane", .28, 60, .46, .0, i)
    for i in range(9): y = rnd.uniform(-7, 7); z = 37 - abs(y) * 1.6; strand((60, -13 + y, z), (60 + rnd.uniform(-1, 1), -13 + y + rnd.uniform(-1, 1), z - rnd.uniform(8, 16)), 0., rnd.uniform(.25, .5), 20)
    drips(HI, 90, 9, .38, seed=3, zmin=14, sel=lambda P: np.hypot(P[:, 0], P[:, 1]) > 24)
def spire():
    """첨탑: 높이 23m. 땅을 찢고 휘어 올라온 척추. 뒤로는 등뼈 마디가 줄지어 돋고, 앞은 갈비째 벌어져 울림 기관이 매달려 떤다. 꼭대기의 큰 숨구멍이 울림 기관까지 통한다."""
    begin("spire", .062, 6.2, 5); [q.clear() for q in (RIBS, PORES, SACS, SLABS)]
    o = V((.7, -.7, 0)); s = V((.7, .7, 0)); C = [s * a + o * b + V((0, 0, z)) for a, b, z in ((-3.0, -1.2, -1.2), (-1.9, -.8, 2.6), (.6, .1, 6.8), (2.0, .7, 11.2), (1.2, .4, 15.6), (-1.6, -.1, 19.2), (-3.4, 2.5, 21.2))]; r = [2.5, 2.1, 1.75, 1.95, 1.6, 1.30, 1.45]; tb(C, r, .5); flute(C, r, 7, .13, 45, .16); flute(C[1:], r[1:], 4, .09, 60, .12, "raw"); BS = V((*C[1].xy, 0)); cz = lambda z: V((np.interp(z, [q.z for q in C], [q.x for q in C]), np.interp(z, [q.z for q in C], [q.y for q in C]), z)); D, W = spline([tuple(p) for p in C], [(x, x) for x in r], 10); D = [V(p) for p in D]; acc = 9.; SP = []
    for i in range(6, len(D) - 5):                                                                                                    # 등뼈 마디: 몸통 두둑, 양옆 돌기, 뒤로 뻗은 뭉툭한 가시돌기
        acc += (D[i] - D[i - 1]).length; q = float(W[i][0])
        if acc < 1.15 * rnd.uniform(.85, 1.2): continue
        acc = 0.; d = (D[i + 1] - D[i - 1]).normalized(); b = (-o - d * (-o).dot(d)).normalized(); e = d.cross(b); c = D[i]; tb([c + e * q * .95 + b * q * .2, c + b * q * 1.02 + e * q * .4, c + b * q * 1.02 - e * q * .4, c - e * q * .95 + b * q * .2], [.20, .34, .34, .20], .16, ax=False)
        l = rnd.choice((.35, .7, 1.1, 1.9)) * rnd.uniform(.8, 1.2); w = rnd.uniform(.18, .32); SP.append(([c + b * q * .8, c + b * (q + l * .55) - d * l * .15, c + b * (q + l * .85) - d * l * rnd.uniform(.3, .9)], [w, w * .8, w * rnd.uniform(.25, .7)]))
        for g in (1, -1):
            if rnd.random() < .5: l = rnd.uniform(.2, .8); SP.append(([c + e * g * q * .75 + b * q * .3, c + e * g * (q + l * .5) + b * (q * .5), c + e * g * (q + l * .9) + b * (q * .55 + l * .3)], [.20, .15, .11]))
    for i in range(34): c, n_, d, q = surf(C, r, rnd.uniform(.14, .9), rnd.uniform(0, 360)); n_.dot(o) < .55 and pore(c + n_ * q * .97, n_, rnd.choice((.09, .12, .17, .26)))
    for i in range(5): a = 72 * i + rnd.uniform(-20, 20); b = a; P = []; [P.append(BS + pol(1.8 + 1.5 * j, a + rnd.uniform(-12, 12), .05 - .05 * j)) for j in range(5)]; rift(P, rnd.uniform(.45, .8), 7, rnd.uniform(1.1, 1.9), 40 * i)
    for i in range(7):                                                                                                               # 땅에서 당겨 붙은 힘줄
        a = 51 * i + rnd.uniform(-16, 16); e = BS + pol(rnd.uniform(4.2, 6.6), a, -.3); c, n_, d, q = surf(C, r, rnd.uniform(.2, .36), 0); u = V((*(e - c).xy, 0)).normalized(); s0 = c + u * q * .8; w = rnd.uniform(.09, .18); tb([e, e.lerp(s0, .12), e.lerp(s0, .5), e.lerp(s0, .9), s0], [w * 2.6, w * 1.1, w * .75, w * 1.3, w * 2.6], .18, "raw", ax=False); SLABS.append((V((e.x, e.y, .05)), rnd.uniform(.6, 1.2), rnd.uniform(.25, .45), rnd.uniform(12, 34), a + 180, 300 + i))
    for i in range(2): c, n_, d, q = surf(C, r, (.27, .82)[i], (-75, -15)[i]); sac(c + n_ * (q - .25), n_, (.72, .55)[i])
    L = [surf(C, r, 1., a) for a in range(0, 361, 30)]; tb([c + n_ * q * .95 + d * q * rnd.uniform(-.1, .45) for c, n_, d, q in L], [rnd.uniform(.22, .38) for _ in L], .35, ax=False, n=3); B.tube([tuple(cz(z) + o * k) for z, k in ((8.0, 1.75), (10.4, 1.65), (13.4, 1.55), (15.8, 1.0))], [(.5, .8), (1.2, 1.6), (1.15, 1.6), (.7, 1.)], .25, tuple(o), tag="wet", cut=True); e = (C[-1] - C[-2]).normalized(); B.tube([tuple(cz(13.6) + o * .8), tuple(cz(16.) + o * .2), tuple(C[5]), tuple(C[6]), tuple(C[6] + e * 2.2)], [.75, .72, .78, 1.05, 1.40], .2, tag="wet", cut=True); OG = cz(11.9) + o * .95
    for i in range(5): a = 72 * i + rnd.uniform(-20, 20); c, n_, d, q = surf(C, r, 1., a); bl(c + n_ * q * .9 + e * 1.35, (rnd.uniform(.3, .6),) * 2 + (rnd.uniform(.6, 1.1),), .15, "wet", cut=True)
    dig(); bl(OG, (.55, .55, 1.15), .15, "wet"); [bl(OG + V((rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), rnd.uniform(-.9, .9))), rnd.uniform(.25, .42), .12, "wet") for _ in range(5)]; [tb([OG + V((0, 0, z)), (OG + V((0, 0, z * 1.6))).lerp(cz(11.9 + z * 2.2) + o * .9 + s * g * 1.75, .5), cz(11.9 + z * 2.2) + o * .9 + s * g * 1.8], [.18, .13, .18], .1, "raw", ax=False) for z in (-.7, 0, .75) for g in (1, -1)]
    HI = skin(lambda R: R.N[:, 2] * .4 - .70, .17, .014, big=.045, lipw=(.03, .008), inner=lambda R: sm(1.75, 1.45, np.linalg.norm((R.P - arr(tuple(OG))) * arr((1., 1., .8)), axis=1)), bare=lambda R: .85 * sm(.10, .50, R.fbm(3.2, 3, 91, .6)) * sm(.0, .35, R.fbm(.9, 3, 92) + .25), glow=lambda R: sm(6, 12, R.P[:, 2]) * sm(.0, .4, R.fbm(4, 2, 9))); grow(); [tusk(P, w, 200 + i, 24, 6) for i, (P, w) in enumerate(SP)]; [slab(*q) for q in SLABS]
    for i in range(9):                                                                                                               # 벌어진 앞 갈비: 짝이 맞지 않고, 길이와 방향이 흩어지고, 몇은 부러졌다
        for g in (1, -1):
            if rnd.random() < .24: continue
            z = 8.9 + .72 * i + rnd.uniform(-.3, .3); k = .6 + .55 * math.sin(math.pi * (i + 1) / 10); c = cz(z) + o * 1.15; l = k * rnd.choice((.9, 1.6, 2.2, 3.0)) * rnd.uniform(.8, 1.2); br = rnd.random() < .35; out = rnd.uniform(.25, 1.1); up = rnd.uniform(-.8, .5); w = rnd.uniform(.07, .15); p = c + s * g * 1.25 * k
            tusk([p - o * .2, p + s * g * .30 * k + o * l * .45, p + s * g * (.35 + out * .3) * k + o * l * .9 + V((0, 0, up * l * .4)), p + s * g * out * k + o * l * 1.3 + V((0, 0, up * l))], [w, w * .92, w * .72, w * (.6 if br else .12)], 400 + 2 * i + g, 24, 8)
    for _ in range(12): z = rnd.uniform(9.6, 14); g = rnd.choice((1, -1)); strand(cz(z) + o * 1.3 + s * g * rnd.uniform(.7, 1.2), OG + V((0, 0, rnd.uniform(-.9, .9))) + o * .3, .25, .05)
    drips(HI, 50, 1.6, .075, seed=4, zmin=3.)
P9, L9 = (1000, 1100), (1500, 1000)
SET = dict(
    molter=(molter, (0, 0, 1.3), 1.9, ((2.1, 1.5, 0), -50), [("a", (.5, .55, 1.40), (.95, -1, .12), 11.4, P9, 60), ("b", (1.25, .0, 1.35), (1, -.62, .06), 5.0, P9, 60), ("c", (-.1, 0, 1.35), (-1, -.9, .55), 8.6, P9, 60)]),
    ripwing=(ripwing, (0, 0, 2.4), 2.4, ((-1.2, -1.6, 0), 0), [("a", (0, .1, 2.15), (1, -.42, .06), 11.6, P9, 60), ("b", (.5, 0, 2.55), (1, -.5, -.12), 3.9, P9, 60), ("c", (0, .1, 2.2), (-1, -.6, .45), 11.6, P9, 60)]),
    native=(native, (.3, .2, 1.5), 2.4, ((-.75, -2.5, 0), -20), [("s", (.45, .12, 1.50), (1, -.72, .05), 12.2, P9, 60), ("a", (.55, .22, 1.50), (1, -.72, .05), 11.2, P9, 60), ("b", (1.35, .12, 2.02), (1, -.85, .04), 5.4, P9, 60), ("c", (.1, .2, 1.45), (-.75, 1, .30), 11.4, P9, 60)]),
    early=(early, (.3, .2, 1.5), 2.4, ((-.75, -2.5, 0), -20), [("s", (.45, .12, 1.50), (1, -.72, .05), 12.2, P9, 60), ("a", (.55, .22, 1.50), (1, -.72, .05), 11.2, P9, 60), ("b", (1.35, .12, 2.02), (1, -.85, .04), 5.4, P9, 60), ("c", (.1, .2, 1.45), (-.75, 1, .30), 11.4, P9, 60)]),
    onearm=(onearm, (.3, .2, 1.5), 2.4, ((-.75, -2.5, 0), -20), [("s", (.45, .12, 1.50), (1, -.72, .05), 12.2, P9, 60), ("a", (.55, .22, 1.50), (1, -.72, .05), 11.2, P9, 60), ("b", (1.35, .12, 2.02), (1, -.85, .04), 5.4, P9, 60), ("c", (.1, .2, 1.45), (-.75, 1, .30), 11.4, P9, 60)]),
    gullet=(gullet, (-.6, .2, 1.4), 2.6, ((3.0, 1.2, 0), -60), [("a", (.0, .5, 1.45), (.55, -1, .20), 14.4, P9, 60), ("b", (1.0, 0, 1.95), (1, -.45, .02), 4.6, P9, 60), ("c", (-.9, .2, 1.45), (-.7, -1, .45), 12., P9, 60)]),
    mound=(mound, (0, 0, 5.4), 7.5, ((9.3, -4.1, 0), 30), [("a", (.7, .2, 5.3), (.72, -1, .02), 35, P9, 60), ("b", (3.6, -2.2, 4.9), (.9, -.9, -.12), 14, P9, 60), ("c", (0, 0, 5.3), (-1, -.55, .28), 35, P9, 60)]),
    hanger=(hanger, (.1, 0, 2.4), 2.1, ((-1.1, 1.5, .02), -30), [("a", (.0, .15, 2.18), (1, -.42, -.06), 6.6, P9, 34), ("b", (.12, .0, 1.95), (1, -.62, -.10), 3.6, P9, 42), ("c", (.0, 0, 2.2), (-1, -.22, -.05), 5.8, P9, 34)]),
    hive=(hive, (5, 0, 55), 75, ((88, -30, 0), 160), [("a", (8, 0, 56), (1, -.55, .05), 355, L9, 50), ("b", (58, -13, 21), (1, -.30, .02), 98, L9, 50), ("c", (0, 0, 52), (-.8, -1, .35), 350, L9, 50), ("d", (4, 0, 98), (1, -.6, .1), 110, L9, 50)]),
    spire=(spire, (0, 0, 11), 13, ((1.5, -8., 0), 120), [("a", (0, 0, 11), (1, -.8, .02), 52, P9, 60), ("b", (1.0, -1., 12), (1, -.9, .0), 16, P9, 60), ("c", (0, 0, 11), (-1, .5, .1), 52, P9, 60)]))
if __name__ == "__main__":
    for it in ITEMS:
        try: G_ = {"__name__": "item", "__file__": __file__}; exec(compile(open(__file__, encoding="utf-8").read(), __file__, "exec"), G_); G_["compare"](it.split(":")[-1]) if it.startswith("compare") else G_["run"](it)      # 하나 끝날 때마다 스크립트를 다시 읽는다(도는 동안 고친 것이 다음 것부터 먹는다)
        except Exception: log("실패", it); traceback.print_exc(file=sys.stdout); print("G", traceback.format_exc().replace("\n", "\nG "))
