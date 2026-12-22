from fp_kit import *
"""투구 안쪽 테두리 4종. 원점 = 눈. 모양은 화면 좌표(u 오른쪽, v 위, 거리 1에서의 크기)로 적는다: 세로 시야 70도면 v = ±.70, 16:9면 u = ±1.245가 화면 끝이다.
부품: Frame(테두리), Glass(재질 VisorGlass. UV 0~1 = u ±1.4, v ±.7875, 네 투구가 같다), ProjL/ProjR(투영기), Warn(경고등), Pip_00~04(산소 막대등)."""
D = 1.10; UV_U, UV_V = 1.4, .7875
def at_(u, v, d):
    d *= 1 - .16 * (u / 1.245) ** 2; return V((d, -u * d, v * d))
class Rim:
    """유리 구멍의 둘레를 따라가는 좌표: t = 둘레(0 위 가운데, .25쯤 오른쪽, .5 아래 가운데), o = 구멍 밖으로(화면 단위), h = 눈 쪽으로(10cm)."""
    N = 168
    def __init__(s, half, r=.10, depth=((-.1, 1.03), (.10, 1.0), (.2, .93), (.5, .68), (1.0, .38))):
        P = half + [(-u, v) for u, v in half[::-1] if u > 1e-6]; C = []; n = len(P); s.dep = np.array(depth)
        for i in range(n):                                                                # 꺾이는 곳마다 둥글린다
            a, b, c = (np.array(P[(i + k) % n]) for k in (-1, 0, 1)); la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b); q = min(r, la * .45, lc * .45); p0, p1 = b + (a - b) / la * q, b + (c - b) / lc * q
            C += [(1 - k) ** 2 * p0 + 2 * k * (1 - k) * b + k * k * p1 for k in np.linspace(0, 1, 7)]
        C = np.array(C); C = np.vstack([C, C[:1]]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; g = np.linspace(0, L[-1], 1025)[:-1]; Q = np.stack([np.interp(g, L, C[:, k]) for k in (0, 1)], 1)
        i0 = int(np.argmin(np.where(Q[:, 1] > 0, abs(Q[:, 0]), 9))); Q = np.roll(Q, -i0, 0); s.Q = Q; d = np.roll(Q, -6, 0) - np.roll(Q, 6, 0); nn = np.stack([-d[:, 1], d[:, 0]], 1)
        nn *= np.sign((nn * Q).sum(1).mean()); k = np.exp(-np.linspace(-2, 2, 41) ** 2); k /= k.sum(); nn = np.stack([np.convolve(np.r_[nn[-20:, j], nn[:, j], nn[:20, j]], k, "valid") for j in (0, 1)], 1); s.nn = nn / np.linalg.norm(nn, axis=1)[:, None]; s.len = L[-1]
    def uv(s, t, o):
        x = (t % 1) * 1024; i = int(x) % 1024; j = (i + 1) % 1024; f = x - int(x); q = s.Q[i] * (1 - f) + s.Q[j] * f; n = s.nn[i] * (1 - f) + s.nn[j] * f; return q + n / np.linalg.norm(n) * o
    def raw(s, t, o): u, v = s.uv(t, o); return at_(u, v, D * float(np.interp(o, s.dep[:, 0], s.dep[:, 1])))
    def fr(s, t, o):
        """(자리, 둘레 방향, 바깥 방향, 눈 쪽 법선)"""
        p = s.raw(t, o); a = (s.raw(t + .002, o) - s.raw(t - .002, o)).normalized(); b = s.raw(t, o + .01) - s.raw(t, o - .01); b = (b - a * b.dot(a)).normalized(); n = a.cross(b); n = n if n.dot(-p) > 0 else -n; return p, a, b, n
    def p(s, t, o, h=0): p, a, b, n = s.fr(t, o); return p + n * h
    def M(s, t, o, h=0, turn=0):
        """그 자리의 틀: X = 화면 시계 방향, Y = 바깥, Z = 눈 쪽."""
        p, a, b, n = s.fr(t, o); y = n.cross(a); sg = 1 if y.dot(b) > 0 else -1; return Matrix.Translation(p + n * h) @ cols(a * sg, b, n).to_4x4() @ Matrix.Rotation(turn, 4, "Z")
    def t(s, u, v): return float(np.argmin(((s.Q - np.array((u, v))) ** 2).sum(1))) / 1024
    def sweep(s, prof, m, n=None, a=0, b=1):
        n = n or s.N; full = b - a >= .999; T_ = [a + (b - a) * k / (n if full else n - 1) for k in range(n)]; return grid([[s.p(t, o, h) for t in T_] for o, h in prof], m, eye=(0, 0, 0), closed=full)
    def pad(s, a, b, o0, o1, h, m="pad", nu=16, nv=9, quilt=2, across=1, back=.03):
        """속을 채운 패드. quilt = 둘레 방향 누빔 수, across = 안팎 방향 누빔 수."""
        nu, nv = max(nu, 14 + 6 * quilt), 13; ch = lambda k, n: .5 - .5 * cos(pi * k / n); R = []
        for i in range(nv + 1):
            y = ch(i, nv); r = []; ky = max(0, 1 - max(0, (.42 - y) / .42) ** 2) ** .8 * max(0, 1 - max(0, (y - .75) / .25) ** 4) ** .5          # 유리 쪽은 완만하게 눕는다
            for j in range(nu + 1):
                x = ch(j, nu); k = ky * max(0, 1 - abs(2 * x - 1) ** 7) ** .5
                for q in range(1, quilt): k *= 1 - .26 * math.exp(-((x - q / quilt) * quilt * 7) ** 2)
                for q in range(1, across): k *= 1 - .26 * math.exp(-((y - q / across) * across * 5) ** 2)
                r.append(s.p(a + (b - a) * (x + .018 * (1 - 2 * x) * (1 - ky)), o0 + (o1 - o0) * y, h * k - back * (1 - min(1, k * 4))))
            R.append(r)
        s.wire(a + .003, b - .003, o0 + .012, -.004, .013, "canvas2", n=10)                         # 가장자리 파이핑
        return grid(R, m, eye=(0, 0, 0))
    def wire(s, a, b, o, h, r=.016, m="rubber", wob=.0, ph=0, n=14): return hose([s.p(a + (b - a) * k / (n - 1), o + wob * sin(k * 1.3 + ph), h) for k in range(n)], r, m, 3)
    def clip(s, t, o, h, w=.12, m="dark"):
        with grp(s.M(t, o, h)): box((0, 0, 0), (.055, w, .05), .012, m=m); cap((0, w * .36, .025), (0, 0, 1), .014)
    def bolts(s, n, o, h, r=.022, skip=()):
        for k in range(n):
            t = (k + .5) / n
            if any(a < t < b for a, b in skip): continue
            with grp(s.M(t, o, h)): cap((0, 0, 0), (0, 0, 1), r)

# ---------- 공용 부품 (틀 안에서: X 둘레, Y 바깥, Z 눈 쪽) ----------
def projector(big=1.0):
    """유리 안쪽에 상을 비추는 투영기: 기운 렌즈통, 냉각 날개, 초점 고리."""
    k = big; box((0, .10 * k, .06), (.34 * k, .16 * k, .13 * k), .02, m="dark"); [box((x * k, .115 * k, .135 * k), (.018, .13 * k, .05), .004, m="gun") for x in np.linspace(-.13, .13, 7)]
    d = V((0, -.72, -.32)).normalized(); c = V((0, .03 * k, .075 * k)); cyl(c - d * .03, c + d * .12 * k, .062 * k, 24, .008, m="gun"); cyl(c + d * .03, c + d * .075 * k, .070 * k, 24, .006, m="steel"); cyl(c + d * .12 * k, c + d * .135 * k, .054 * k, 24, m="dark"); cyl(c + d * .134 * k, c + d * .138 * k, .038 * k, 20, m="EmitCoil")
    box((.13 * k, .02 * k, .10 * k), (.05, .04, .05), .008, m="orange")
def ledrow(n, m=("EmitGreen", "EmitGreen", "EmitAmber", "rubber")):
    box((0, 0, .0), (.06 * n + .06, .085, .035), .012, m="dark"); [box(((i - (n - 1) / 2) * .06, 0, .019), (.034, .030, .008), .003, m=m[i % len(m)]) for i in range(n)]
def plug(r=.055, m="gun"):
    cyl((0, 0, -.02), (0, 0, .05), r, 20, .006, m=m); cyl((0, 0, .045), (0, 0, .085), r * .78, 6, .006, m="dark"); cyl((0, 0, .08), (0, 0, .11), r * .45, 14, .004, m="rubber")
def plateM(w, h, m="shell", t=.03, bolts=True):
    c = min(w, h) * .22; loft([[(x, y, z) for x, y in ((-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c))] for z in (0, t)], m, .010)
    if bolts: [cap((sx * (w / 2 - c * .85), sy * (h / 2 - c * .85), t), (0, 0, 1), .015) for sx in (-1, 1) for sy in (-1, 1)]
def nozzle(n=6, w=.5):
    """김 서림을 막는 바람 구멍."""
    box((0, 0, .0), (w, .10, .06), .018, m="gun"); [box(((i - (n - 1) / 2) * w * .88 / n, -.018, .026), (w * .5 / n, .055, .02), .004, m="rubber") for i in range(n)]
def duct(R, a, b, o, h, r=.055, gap=.045):
    P = [R.p(a + (b - a) * k / 11, o, h) for k in range(12)]; corr(P, r, "rubber", gap)
def glass(R, m="VisorGlass", d=1.05):
    q = R.Q; u0, v0 = q.min(0) - .035; u1, v1 = q.max(0) + .035; nu, nv = 36, 18; g = lambda i, j: (u0 + (u1 - u0) * j / nu, v0 + (v1 - v0) * i / nv)
    grid([[at_(*g(i, j), D * d) for j in range(nu + 1)] for i in range(nv + 1)], m, uv=lambda i, j: ((g(i, j)[0] / UV_U + 1) / 2, (g(i, j)[1] / UV_V + 1) / 2), eye=(0, 0, 0)); return part("Glass")
def base(R, bezel="gun", gasket="rubber", w=.054, h=.022, liner="foam"):
    R.sweep([(-.016, -.10), (-.017, -.03), (-.008, .0), (.006, .010), (.022, .004), (.032, -.02)], gasket); e = .030; R.sweep([(e, -.05), (e, h * .6), (e + .006, h), (e + w - .006, h), (e + w, h * .6), (e + w, -.05)], bezel)
    R.sweep([(e + w - .002, -.045), (e + w + .046, -.045)], "dark"); R.sweep([(e + w + .040, -.06), (e + w + .044, -.004), (.22, 0), (.34, 0), (.5, 0), (.75, 0), (1.0, 0)], liner, 84); return e + w
def pips(R, t, o, h=.03, step=.030):
    out = []
    for k in range(5):
        with grp(R.M(t + (k - 2) * step / R.len, o, h)): box((0, 0, .004), (.026, .055, .012), .003, m="EmitCoil")
        out.append(part(f"Pip_{k:02d}"))
    return out
def warn(R, t, o, h):
    with grp(R.M(t, o, h)): cyl((0, 0, 0), (0, 0, .03), .035, 20, .005, m="dark"); cyl((0, 0, .028), (0, 0, .040), .024, 18, .003, m="EmitAmber")
    return part("Warn")
def done(R, F, G, pr, w, pp, t, extra=None):
    go_ = lambda s: dict(rot=[(0, (0, 0, 0)), (.15, (0, 0, 0)), (.55, (0, 16 * s, 0)), (.7, (0, 13 * s, 0)), (.85, (0, 14 * s, 0))])
    mo = dict(Start=dict(length=1.0, tracks=dict(ProjL=go_(1), ProjR=go_(1)), events=[(.15, "beep"), (.6, "beep")]), Idle=dict(length=4.0, loop=True, tracks=dict(ProjL=dict(rot=wob((0, 1.2, 0), 4.0)), ProjR=dict(rot=wob((0, 1.2, 0), 4.0, 1.3)))))
    pts = dict(Eye=(0, 0, 0), ProjL=R.p(t[0], .05, .1), ProjR=R.p(t[1], .05, .1), Breath=at_(0, -.75, D * .7))
    return [F, G] + pr + [w] + pp, dict(pivots=dict(ProjL=R.p(t[0], .20, .05), ProjR=R.p(t[1], .20, .05)), points=pts, parent=None), mo, dict(glassUV=dict(u=UV_U, v=UV_V, 설명="UV 0~1 = 화면 좌표 u ±1.4, v ±.7875(거리 1에서). 세로 시야 70도 16:9 화면은 가로 .055~.945, 세로 .055~.945"), nearClip=.03, opening=[list(map(float, R.Q.min(0))), list(map(float, R.Q.max(0)))])

def visor_frame_basic():
    """기본 헬멧(Sup_Helmet): 아래 귀가 깎인 육각 창. 두툼한 패드, 왼쪽 아래 마이크 막대."""
    R = Rim([(0, .590), (.60, .590), (1.02, .560), (1.185, .33), (1.185, -.20), (.93, -.50), (.50, -.585), (0, -.585)], .16); e = base(R); tl, tr, bl, br = R.t(-1.05, .52), R.t(1.05, .52), R.t(-1.05, -.36), R.t(1.05, -.36)
    R.bolts(26, .057, .022, .021, [(tl - .02, tl + .02), (tr - .02, tr + .02)])
    for a, b, q in ((.035, tr - .055, 3), (tr - .045, tr + .045, 2), (tr + .055, br - .045, 3), (br - .035, br + .035, 2), (br + .045, .47, 3)):
        for s in (1, -1): x, y = sorted((s * a, s * b)); R.pad(x, y, .165, .62, .16, "pad", 18, 12, q, 2)
    R.pad(-.028, .028, .165, .5, .10, "pad2", 10, 10, 1, 3); R.pad(.476, .524, .165, .6, .11, "pad2", 12, 10, 2, 2)
    for s, a, b in ((1, tr, br), (-1, 1 - tr, 1 - br)):                                             # 옆 골을 따라 내려가는 전선 묶음
        for k, m in enumerate(("rubber", "copper", "blue")): R.wire(s * (a + .016), s * (b - .01), .098 + .017 * k, -.024, .0105, m, .002, k)
        [R.clip(s * (a + (b - a) * q), .114, -.012, .085) for q in (.25, .5, .75)]
    for s in (1, -1):
        R.sweep([(e + .012, -.040), (e + .013, -.020), (e + .022, -.020), (e + .023, -.040)], "EmitCoil", 14, *sorted((s * .05, s * .13)))
    with grp(R.M(.5, .115, .005)): nozzle(8, .62)
    for s in (1, -1): duct(R, .5 + s * .055, .5 + s * .135, .150, .06)
    with grp(R.M(br, .16, .05)): plateM(.30, .20, "shell"); plug(.05)
    with grp(R.M(br + .035, .13, .02)): ledrow(4)
    with grp(R.M(bl, .15, .04)): plateM(.34, .22, "gun"); cyl((0, .0, .03), (0, 0, .09), .07, 24, .01, m="dark"); ring((0, 0, .09), (0, 0, 1), .05, .010, 24, "steel")
    m0 = R.p(bl, .15, .13); m1 = at_(-.80, -.60, D * .74); m2 = at_(-.52, -.625, D * .70); hose([m0, m0 * .5 + m1 * .5 + V((-.03, 0, .02)), m1, m2], .015, "gun", 4); cyl(m2, m2 + (m2 - m1).normalized() * .13, .030, 18, .008, m="foam"); cyl(m2 - (m2 - m1).normalized() * .02, m2 + (m2 - m1).normalized() * .012, .032, 18, .004, m="dark")
    for s in (tr, tl):
        with grp(R.M(s, .19, .03)): plateM(.46, .16, "shell", .035)
    with grp(R.M(tl - .038, .125, .0)): box((0, 0, 0), (.14, .07, .03), .008, m="hazard"); box((0, 0, .016), (.10, .02, .004), 0, m="rubber")
    F = part("Frame"); pr = []
    for n, t in (("ProjL", tl), ("ProjR", tr)):
        with grp(R.M(t, .055, .035)): projector(1.0)
        pr.append(part(n))
    w = warn(R, .06, .057, .022); G = glass(R); pp = pips(R, bl - .040, .128, .012); return done(R, F, G, pr, w, pp, (tl, tr))

def visor_frame_scout():
    """정찰 투구: 크게 휜 한 장 유리. 테두리는 가늘고 양옆은 거의 안 보인다. 오른쪽 관자놀이 밖에 거리 측정기."""
    R = Rim([(0, .635), (.45, .628), (.95, .590), (1.30, .45), (1.40, .05), (1.33, -.30), (1.02, -.545), (.46, -.605), (.25, -.560), (0, -.555)], .2, ((-.1, 1.04), (.10, 1.0), (.2, .92), (.5, .64), (1.0, .34))); e = base(R, "dark", "rubber", .034, .014); R.bolts(18, .047, .014, .015); tl, tr, bl, br = R.t(-1.02, .58), R.t(1.02, .58), R.t(-1.04, -.53), R.t(1.04, -.53)
    for a, b, q in ((.012, tr - .035, 4), (tr - .025, br - .055, 6), (br - .045, .455, 3)):
        for s in (1, -1): R.pad(*sorted((s * a, s * b)), .135, .6, .075, "pad2", 30, 10, q, 3)
    for s in (1, -1): R.wire(s * .03, s * (tr - .03), .092, -.018, .010, "copper", .002); R.wire(s * .03, s * (tr - .03), .106, -.020, .010, "rubber", .002, 2); R.wire(s * (br + .01), s * .445, .095, -.018, .012, "rubber", .003)
    with grp(R.M(0, .14, .05)): lx([(-.34, .05, .0, .05, .015, .01), (-.20, .07, .0, .085, .02, .01), (.20, .07, .0, .085, .02, .01), (.34, .05, .0, .05, .015, .01)], "dark", .01); [box((x, -.03, .088), (.03, .02, .006), 0, m="EmitCoil") for x in (-.05, .05)]; [cap((x, .0, .06), (0, 0, 1), .017) for x in (-.27, .27)]
    with grp(R.M(.5, .10, .0)):                                                                   # 턱의 통풍구
        lx([(-.42, .055, -.01, .05, .02, .01), (-.30, .085, -.01, .09, .03, .01), (.30, .085, -.01, .09, .03, .01), (.42, .055, -.01, .05, .02, .01)], "dark", .012); [box((x, -.01, .092), (.028, .115, .012), .004, m="rubber") for x in np.linspace(-.24, .24, 9)]
    for s, t in ((1, br), (-1, bl)):
        with grp(R.M(t, .12, .02)): plateM(.34, .13, "shell", .03)
        with grp(R.M(t + s * .045, .118, .01)): plug(.040)
    with grp(R.M(br - .040, .115, .01)): ledrow(3, ("EmitGreen", "EmitCoil", "rubber"))
    c = at_(1.10, .33, D * 1.75); d = V((1, -.03, 0)).normalized()                                                                 # 유리 밖의 거리 측정기 끝
    cyl(c - d * .5, c + d * .30, .155, 24, .02, m="shell"); cyl(c + d * .28, c + d * .36, .135, 24, .01, m="gun"); box(c + V((-.1, 0, .16)), (.36, .08, .05), .01, m="dark"); box(c + V((-.12, .155, 0)), (.20, .02, .035), 0, m="EmitCoil"); [ring(c + d * x, d, .156, .010, 28, "dark") for x in (-.02, .06, .14)]
    F = part("Frame"); pr = []
    for n, t in (("ProjL", tl), ("ProjR", tr)):
        with grp(R.M(t, .05, .02)): projector(.74)
        pr.append(part(n))
    w = warn(R, .11, .055, .012); G = glass(R, d=1.045); pp = pips(R, bl + .035, .118, .010, .028); return done(R, F, G, pr, w, pp, (tl, tr))

def visor_frame_heavy():
    """중장 투구: 낮고 넓은 창을 두꺼운 쇠 테가 감싼다. 모서리마다 버팀쇠, 이마에 감지기 셋의 되비침 창."""
    R = Rim([(0, .515), (.40, .515), (.95, .500), (1.13, .335), (1.13, -.30), (.92, -.480), (.34, -.515), (.24, -.480), (0, -.480)], .09, ((-.1, 1.08), (.13, 1.0), (.24, .92), (.5, .68), (1.0, .38))); tl, tr, bl, br = R.t(-1.04, .42), R.t(1.04, .42), R.t(-1.03, -.39), R.t(1.03, -.39)
    R.sweep([(-.016, -.16), (-.018, -.07), (-.008, -.035), (.008, -.030), (.02, -.05)], "rubber"); R.sweep([(.016, -.09), (.018, -.045), (.026, -.030), (.066, .020), (.074, .030), (.150, .030), (.158, .020), (.158, -.05)], "gun"); R.sweep([(.155, -.045), (.205, -.045)], "dark"); R.sweep([(.198, -.06), (.202, -.004), (.3, 0), (.45, 0), (.7, 0), (1.0, 0)], "foam", 84)
    R.bolts(22, .112, .030, .030, [(k - .045, k + .045) for k in (tl, tr, bl, br)] + [(-1, .045), (.955, 2), (.455, .545)])
    for t in (tr, br, bl, tl):                                                                    # 모서리 버팀쇠
        with grp(R.M(t, .13, .030)): lx([(-.30, .075, .0, .04, .02, .0), (-.17, .115, .0, .085, .03, .0), (.17, .115, .0, .085, .03, .0), (.30, .075, .0, .04, .02, .0)], "shell", .014); [cap((x, 0, .085), (0, 0, 1), .034) for x in (-.11, .11)]; box((0, 0, .086), (.07, .13, .012), .004, m="dark")
    for a, b, q in ((.055, tr - .03, 2), (tr + .03, br - .03, 3), (br + .03, .44, 2)):
        for s in (1, -1): x, y = sorted((s * a, s * b)); R.pad(x, y, .235, .7, .20, "pad", 18, 12, q, 2)
    for t in (tr, br, bl, tl): R.pad(t - .026, t + .026, .26, .7, .17, "pad2", 12, 10, 1, 2)
    with grp(R.M(0, .088, .03)):                                                                   # 감지기 되비침 창
        box((0, .01, .03), (.94, .155, .08), .025, m="dark"); [box((x, -.005, .072), (.24, .100, .02), .012, m="gun") for x in (-.29, 0, .29)]; [cap((x, .06, .072), (0, 0, 1), .014) for x in (-.43, -.145, .145, .43)]
        for x in (-.29, 0, .29): quad([(x - .10, -.040, .0835), (x + .10, -.040, .0835), (x + .10, .030, .0835), (x - .10, .030, .0835)], "Screen")
    with grp(R.M(.5, .115, .03)): box((0, .0, .02), (.52, .14, .07), .022, m="shell"); [box((x, -.005, .056), (.036, .09, .012), .004, m="rubber") for x in np.linspace(-.18, .18, 7)]; box((0, .055, .056), (.40, .012, .004), 0, m="hazard")
    for s, a, b in ((1, tr, br), (-1, 1 - tr, 1 - br)):
        for k, m in enumerate(("rubber", "copper")): R.wire(s * (a + .02), s * (b - .02), .172 + .020 * k, -.018, .013, m, .002, k)
        [R.clip(s * (a + (b - a) * q), .182, -.004, .08, "gun") for q in (.3, .5, .7)]; duct(R, s * (b + .035), s * .45, .205, .03, .040, .040)
    with grp(R.M(br - .055, .112, .032)): ledrow(4, ("EmitGreen", "EmitAmber", "EmitGreen", "rubber"))
    F = part("Frame"); pr = []
    for n, t in (("ProjL", tl + .055), ("ProjR", tr - .055)):
        with grp(R.M(t, .105, .045)): projector(1.05)
        pr.append(part(n))
    w = warn(R, tr + .05, .112, .032); G = glass(R, d=1.10); pp = pips(R, bl + .055, .112, .034, .034); return done(R, F, G, pr, w, pp, (tl + .055, tr - .055))

def visor_frame_engineer():
    """정비 투구: 네모난 창에 두꺼운 고무 테. 위로 흰 챙, 아래로 방독 정화통 둘이 유리 너머로 보인다. 양옆에 차광판 레일."""
    R = Rim([(0, .575), (1.13, .575), (1.13, -.545), (.52, -.545), (.36, -.485), (0, -.470)], .17); tl, tr, bl, br = R.t(-1.08, .52), R.t(1.08, .52), R.t(-1.08, -.49), R.t(1.08, -.49)
    R.sweep([(-.020, -.12), (-.022, -.03), (-.010, .008), (.012, .020), (.038, .018), (.056, .0), (.060, -.04)], "rubber"); R.sweep([(.010, .024), (.016, .029), (.024, .024)], "rubber"); e = .056; R.sweep([(e, -.05), (e, .012), (e + .006, .018), (e + .040, .018), (e + .046, .012), (e + .046, -.05)], "gun"); R.sweep([(.10, -.045), (.15, -.045)], "dark"); R.sweep([(.144, -.06), (.148, -.004), (.25, 0), (.4, 0), (.7, 0), (1.0, 0)], "foam", 84); R.bolts(24, .079, .018, .019)
    for a, b, q, m in ((.03, tr - .04, 3, "pad2"), (tr - .03, tr + .03, 1, "pad"), (tr + .04, br - .04, 4, "pad2"), (br - .03, br + .03, 1, "pad"), (br + .04, .47, 3, "pad2")):
        for s in (1, -1): x, y = sorted((s * a, s * b)); R.pad(x, y, .185, .65, .15, m, 20, 11, q, 2)
    R.pad(-.02, .02, .185, .6, .11, "pad", 10, 10, 1, 2)
    for s in (1, -1):                                                                             # 차광판이 오르내리는 톱니 레일
        t0, t1 = R.t(s * 1.13, .33), R.t(s * 1.13, -.30); n = 15
        for k in range(n):
            with grp(R.M(t0 + (t1 - t0) * k / (n - 1), .118, -.030)): box((0, 0, .02), (.040, .040, .045), .006, m="steel")
        with grp(R.M((t0 + t1) / 2 - s * .03, .125, .0)): box((0, .01, .03), (.17, .13, .09), .02, m="shell"); cyl((0, .01, .07), (0, .01, .10), .038, 20, .005, m="orange"); cyl((0, .01, .10), (0, .01, .104), .016, 6, m="rubber")
    brim = [[at_(u, .560 - .05 * (u / 1.25) ** 2 + dv, dd) for u in np.linspace(-1.5, 1.5, 40)] for dv, dd in ((.23, 1.3), (.055, 1.75), (.018, 2.15), (.002, 2.35), (.018, 2.42), (.09, 2.42))]; grid(brim, "white", eye=(0, 0, 0)); grid([[at_(u, .552 - .05 * (u / 1.25) ** 2 + dv, 2.36) for u in np.linspace(-1.5, 1.5, 40)] for dv in (.004, .022)], "dark", eye=(0, 0, 0))
    for s in (1, -1):                                                                             # 정화통
        c = at_(s * .80, -.585, D * 1.55); d = V((.75, -s * .62, -.25)).normalized(); cyl(c - d * .15, c + d * .22, .30, 32, .02, m="shell"); cyl(c + d * .21, c + d * .26, .25, 32, .01, m="rubber"); [ring(c + d * x, d, .302, .012, 32, "dark") for x in (-.02, .06, .14)]; cyl(c - d * .30, c - d * .13, .20, 24, .02, m="gun")
        for k in range(16): a = 2 * pi * k / 16; q = d.to_track_quat("Z", "Y"); box(c + d * .18 + q @ V((.302 * cos(a), .302 * sin(a), 0)), (.045, .045, .045), .008, tuple(q.to_euler()), m="dark")
    with grp(R.M(.5, .118, .0)): lx([(-.40, .05, -.02, .05, .02, .01), (-.26, .09, -.02, .10, .03, .01), (.26, .09, -.02, .10, .03, .01), (.40, .05, -.02, .05, .02, .01)], "dark", .014); cyl((0, 0, .09), (0, 0, .125), .075, 24, .008, m="gun"); [box((0, y, .126), (.10, .012, .006), 0, m="rubber") for y in (-.03, 0, .03)]; [cap((x, 0, .10), (0, 0, 1), .020) for x in (-.18, .18)]
    for s in (1, -1): duct(R, .5 + s * .065, .5 + s * .15, .165, .04, .050)
    for t in (bl, br):
        with grp(R.M(t, .145, .05)): plateM(.36, .19, "white" if t == bl else "shell", .035); plug(.052)
    with grp(R.M(br + .04, .125, .01)): ledrow(4, ("EmitGreen", "EmitGreen", "EmitGreen", "EmitAmber"))
    for t in (tl, tr):
        with grp(R.M(t, .18, .02)): plateM(.40, .15, "shell", .035)
    [R.wire(s * .05, s * (tr - .035), .112 + .018 * k, -.022, .012, m, .002, k) for s in (1, -1) for k, m in enumerate(("rubber", "copper"))]; [R.clip(s * q, .120, -.010, .075) for s in (1, -1) for q in (.05, .085)]
    with grp(R.M(tl + .045, .125, .0)): box((0, 0, 0), (.16, .07, .03), .008, m="hazard"); [box((x, 0, .016), (.022, .07, .004), 0, (0, 0, .5), m="rubber") for x in (-.045, 0, .045)]
    F = part("Frame"); pr = []
    for n, t in (("ProjL", tl), ("ProjR", tr)):
        with grp(R.M(t, .085, .04)): projector(1.0)
        pr.append(part(n))
    w = warn(R, .035, .079, .018); G = glass(R, d=1.06); pp = pips(R, bl - .045, .128, .012); return done(R, F, G, pr, w, pp, (tl, tr))

def views(name, out, mo):
    """맨 화면과, 흐린 날·어두운 곳."""
    stage(2.2, fill=.05); eye(f"{out}/{name}_fp.jpg"); eye(f"{out}/{name}_zoom.jpg", look=(1, .78, -.42), fov=32, res=(1100, 800)); return [f"{out}/{name}_fp.jpg", f"{out}/{name}_zoom.jpg"]
ALL = {f.__name__: (f, views, 4096) for f in (visor_frame_basic, visor_frame_scout, visor_frame_heavy, visor_frame_engineer)}
