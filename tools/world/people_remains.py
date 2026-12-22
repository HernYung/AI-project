"""황무지에서 만나는 우주인의 흔적 6종(remains, 1 = 10cm). people_build.py가 부른다. 피도 상처도 없다. 빈 옷과 물건만 남았다."""
from people_kit import *
CURL = dict(Index=(20, 26, 14), Middle=(26, 32, 18), Ring=(32, 38, 22), Pinky=(38, 42, 24), Thumb=(14, 18, 14)); CLAW = dict(Index=(22, 48, 34), Middle=(30, 54, 38), Ring=(40, 58, 40), Pinky=(48, 60, 42), Thumb=(18, 30, 24)); REACH = dict(Index=(4, 24, 18), Middle=(12, 30, 22), Ring=(20, 36, 26), Pinky=(30, 40, 28), Thumb=(4, 10, 14))
SH_R = V((0, -2.32, 1.72)); g2 = lambda x, y, a, b: math.exp(-(x * x / a + y * y / b))

def remain_rest():
    """바위에 기대앉은 빈 우주복. 투구는 무릎 위에 놓였고 목은 비었다."""
    rock((-3.6, -.3, 2.6), (3.6, 5.2, 4.6), 5, 5, rot=.3); rock((-2.2, 4.9, .7), (1.7, 1.4, 1.3), 9, 4); rock((-1.2, -4.6, .3), (.9, 1.1, .7), 12, 3); rock((1.4, -4.2, .1), (.5, .4, .35), 15, 3); R = part("Rest_Rock")
    a = rad(24); Mt = Matrix.Translation((1.55, .1, 5.25)) @ cols(V((cos(a), 0, sin(a))), V((0, 1, 0)), V((-sin(a), 0, cos(a)))).to_4x4() @ Matrix.Rotation(rad(-5), 4, "X"); suit_torso(Mt, 2, True, .55); hp = Mt @ V((.45, 0, -4.3))
    suit_leg(hp + V((.2, .95, .1)), (6.6, 2.15, 3.55), (9.2, 1.75, 1.05), (.96, .15, .12), (-.2, .15, 1), 3); suit_leg(hp + V((.2, -.95, .0)), (6.9, -2.1, 1.15), (10.7, -2.9, .85), (.55, -.72, .42), (0, -.35, 1), 7)
    wl = V((5.0, 1.55, 3.85)); arm(fm(wl, wl - V((3.0, 3.15, 3.35)), (.25, .55, .8)), CLAW, 14, Mt @ SH_L, True); wr = V((3.3, -4.15, .62)); arm(fm(wr, wr - V((1.05, -3.75, 1.45)), (0, -.25, -1)), CURL, -8, Mt @ SH_R)          # 왼손은 투구 위, 오른손은 손바닥을 위로 하고 땅에
    borrow(W.helmet_scout, fm((4.15, .15, 2.05), (.90, .10, .42), (-.42, .08, .9)), None, .55); dune((2.5, 0, 0), 11, 7, lambda x, y: .10 + .55 * g2(x + 3.5, y - 1, 10, 14) + .30 * g2(x - 5, y + 1.2, 14, 5), 24, 60, seed=2); return [part("Remain_Rest"), R]
def remain_buried():
    """반쯤 모래에 묻힌 우주복. 한쪽 어깨와 투구, 뻗은 손, 장화 앞코만 나와 있다."""
    a = rad(17); u = V((-cos(a), 0, sin(a))); f = V((sin(a), 0, cos(a))); Mt = Matrix.Translation((0, 0, .75)) @ cols(f, u.cross(f), u).to_4x4() @ Matrix.Rotation(rad(16), 4, "Z"); suit_torso(Mt, 5, False, .1); borrow(W.helmet_scout, Mt @ T(-.05, 0, 2.55, rad(8), 0, rad(-24)), None, .55)
    left = (Mt @ SH_L).z > (Mt @ SH_R).z; hi = Mt @ (SH_L if left else SH_R); sg = 1 if hi.y > 0 else -1; el = hi + V((-.4, sg * 2.4, 1.1)); wr = el + V((.7, sg * .7, 2.55)); arm(fm(wr, wr - el, (-.8, sg * .5, .2)), REACH, 26, hi, left)
    boot(fm((8.9, 1.1, .35), (.38, .20, .90), (-.9, .1, .3))); boot(fm((9.4, -1.0, -.25), (.62, -.25, .72), (-.75, .1, .5)))
    h = lambda x, y: .72 + 1.85 * g2(x - 3.2, y * sg + 1.0, 11, 7) + 1.15 * g2(x + 1.2, y * sg + 2.9, 9, 3) + .55 * g2(x - 7.5, y, 7, 6) + .75 * g2(x + 4.2, y * sg + 1.4, 2, 2.4)
    dune((2.2, 0, 0), 11.5, 6.8, h, 40, 84, seed=4); rock((-3.0, -sg * 5.0, .2), (.7, .6, .4), 21, 3); rock((6.0, sg * 4.3, .1), (.5, .7, .35), 22, 3); return [part("Remain_Buried")]
def remain_helmet():
    """얼굴 유리가 깨진 투구. 안에 모래가 들어찼다."""
    M = fm((0, 0, .74), (.88, .34, .30), (-.40, .42, .80)) @ T(0, 0, -.6); Q = borrow(W.helmet_scout, Matrix(), ("Frame", "Visor"), .9); vz = min(Q, key=lambda o: len(o.data.vertices)); rr = (.88, .42, .70, .36, .95, .48, .62, .30, .84, .40, .98, .44, .66, .34, .78, .50)
    cut(vz, [prism([(.10 + r * cos(t), 1.52 + r * sin(t) * .62) for t, r in zip(np.arange(16) * pi / 8, rr)], .3, 9, "dark", 0)]); [o.data.transform(M) for o in Q]; b = ck.Body(.07); b.ball(tuple(M @ V((.10, 0, 1.02))), (.92, .84, .46), .2); flesh(b, "sand", 900, lambda P, N: .05 * fbm(P, .5, 3)); rg = random.Random(4)
    for i in range(13): t = rg.uniform(-.7, 1.2); r = rg.uniform(1.75, 3.1); s = rg.uniform(.10, .30); q = T(r * cos(t), r * sin(t), .18 + s * .2) @ Matrix.Rotation(rg.uniform(0, 6), 4, "Z") @ Matrix.Rotation(rg.uniform(-.5, .5), 4, "Y"); loft([[q @ V((x * s, y * s, z)) for x, y in ((-.8, -.5), (.9, -.3), (.35, .8 + .3 * (i % 3)))] for z in (-.02, .02)], "Glass", 0)
    dune((.3, .1, 0), 4.2, 3.6, lambda x, y: .08 + .42 * g2(x + .9, y + .3, 2.2, 2.2), 18, 48, seed=6); return [part("Remain_Helmet")]
def remain_grave():
    """동료가 쌓은 돌무더기. 삽을 꽂고 투구를 걸었다."""
    rg = random.Random(11)
    for lay, (n, rx, ry, z) in enumerate(((26, 9.3, 4.1, .45), (20, 7.4, 2.9, 1.0), (17, 6.4, 1.7, 1.65), (9, 4.4, .55, 2.25))):
        for i in range(n): t = 2 * pi * (i + .5 * (lay % 2)) / n; s = rg.uniform(.75, 1.30) * (1.1 - .06 * lay); rock((rx * cos(t) + rg.uniform(-.25, .25), ry * sin(t) + rg.uniform(-.2, .2), z + rg.uniform(-.1, .12)), (s, s * rg.uniform(.7, 1.0), s * rg.uniform(.48, .72)), 100 + lay * 40 + i, 3, rot=rg.uniform(0, 6))
    dune((0, 0, 0), 12.0, 6.6, lambda x, y: .22 + 1.35 * math.exp(-((x / 7.4) ** 4 + (y / 2.9) ** 4)), 26, 64, seed=8); G = part("Remain_Grave"); B = T(-7.0, 0, 1.2, rad(4), rad(-7), 0)
    with grp(B):                                                                                                      # 머리맡: 땅에 꽂은 접이 삽, 천 조각, 인식표
        cyl((0, 0, 0), (0, 0, 7.6), .16, 14, .02, m="gun"); cyl((0, 0, 3.0), (0, 0, 3.5), .22, 14, .03, m="dark"); cyl((0, 0, 5.2), (0, 0, 7.2), .20, 12, .02, m="rubber"); [cyl((0, 0, 5.4 + .22 * k), (0, 0, 5.48 + .22 * k), .225, 12, m="fabric") for k in range(8)]; cyl((0, -.62, 7.72), (0, .62, 7.72), .15, 12, .04, m="rubber"); [pipe([(0, q * .60, 7.72), (0, q * .52, 7.35), (0, 0, 7.15)], .10, "gun", 8, 8) for q in (-1, 1)]
        box((0, 0, .2), (.22, .60, 1.6), .03, m="gun"); K = np.linspace(-1, 1, 7); loft([[V((x + .16 * (1 - k * k) + dx, k * .85 * w, z)) for x, ks in ((.05, K), (-.02, K[::-1])) for k in ks] for z, w, dx in ((-2.2, .55, 0), (-1.2, .95, 0), (.2, 1.0, 0), (.62, .92, .02))], "steel", .015)
        for k in range(3): pipe([(.20 * cos(t), .20 * sin(t), 4.75 - .05 * k + .02 * sin(3 * t)) for t in np.linspace(0, 2 * pi, 12)], .035, "canvas", 24, 5)
        sheet(lambda a, b: (.22 + .16 * sin(a * 5 + b) * a, .15 + 1.9 * a, 4.95 - .62 * b - .95 * a * a - .10 * sin(a * 7)), 22, 8, .03, "lining", lambda a, b: a < .80 + .16 * sin(b * 9) + .06 * sin(b * 23)); pipe([(.2, -.1, 4.7), (.32, -.22, 4.1), (.30, -.25, 3.55)], .022, "steel", 12, 5); [box((.32 + .03 * k, -.26 + .05 * k, 3.30 - .05 * k), (.035, .30, .46), .012, (.1 * k, 0, .3 - .4 * k), m="edge") for k in (0, 1)]
    borrow(W.helmet_heavy, B @ T(.35, 0, 7.05, rad(-7), rad(16), rad(8)), None, .55)
    with grp(T(-4.6, 1.2, 2.45, .1, -.08, .5)):                                                                       # 양철 컵에 꽂은 마른 꽃
        hollow("steel", [(0, .02), (0, .36), (.74, .40), (.74, .35), (.06, .30), (.06, .02)], n=20)
        for k in range(4): x, y = .42 * cos(k * 2.4), .42 * sin(k * 2.4); pipe([(x * .2, y * .2, .3), (x * .4, y * .4, 1.0), (x, y, 1.45 + .12 * k)], .022, "canvas2", 10, 5); ball((x, y, 1.48 + .12 * k), .10, (1, 1, .7), "petal")
    return [G, part("Grave_Marker")]
def remain_drag():
    """기어간 자국. 끝에 장갑 한 짝이 놓여 있다."""
    path = lambda x: .75 * sin(x * .19) + .30 * sin(x * .43 + 1)
    def h(x, y):
        q = y - path(x); e = ck.sm(-13.5, -8, x) * (1 - ck.sm(9.2, 10.6, x)); w = .18 * sin(x * 1.9) + .12 * sin(x * 3.7)
        g = -.62 * math.exp(-(q / 1.35) ** 4) - .22 * math.exp(-((q + 1.0 + w) / .34) ** 2) - .22 * math.exp(-((q - 1.05 + w) / .34) ** 2) + .52 * math.exp(-((abs(q) - 2.15) / .55) ** 2) + .14 * sin(x * 2.3 + q * .4) * math.exp(-(q / 1.6) ** 2)
        for hx, s in ((-8, 1), (-4.8, -1), (-1.8, 1), (1.6, -1), (4.6, 1), (7.4, -1)): g += -.34 * g2(x - hx, q - s * 2.7, .72, .56) + .24 * g2(x - hx + 1.25, q - s * 2.7, .25, .64)          # 번갈아 짚은 팔꿈치 자국과 밀린 모래
        return max(.18, .78 + g * e + sum(-.16 * math.exp(-((y - path(9.6) - .9 - .27 * k) / .085) ** 2) for k in range(4)) * ck.sm(8.6, 9.2, x) * (1 - ck.sm(11.2, 11.8, x)))
    dune((0, 0, 0), 15.5, 5.2, h, 60, 150, seed=9, rag=.06); w = V((10.9, path(9.6) + 1.2, .90)); arm(fm(w, (1, .10, -.05), (0, .12, 1)), CLAW, 10, None, False, -.55); hollow("rubber", [(-.62, .30), (-.62, .42), (-.44, .43), (-.44, .30)], w, (1, .1, -.05), 22); cyl(w + V((-.52, 0, 0)), w + V((-.50, 0, 0)), .31, 20, m="hole"); rock((3.2, 3.9, .5), (.6, .8, .5), 31, 3); rock((-6.5, -3.6, .5), (.45, .5, .35), 32, 3); return [part("Remain_Drag")]
def remain_pack():
    """찢긴 배낭. 안의 것이 쏟아져 있다."""
    M = T(0, 0, 1.45, 0, rad(-68), rad(12)); b = ck.Body(.07); X = (1, 0, 0); b.tube([(0, 0, -2.0), (.05, 0, -.9), (.0, 0, .6), (-.05, 0, 1.75)], [(1.62, .98), (1.72, 1.10), (1.62, .98), (1.30, .72)], .3, up=X); b.ball((.95, 0, -.95), (.62, 1.15, .85), .22)
    b.cut_tube([(.02, 0, -1.65), (.05, 0, -.6), (.0, 0, 1.3)], [(1.44, .82), (1.52, .92), (1.38, .78)], .08, up=X); b.cut_tube([(.3, -.2, 1.0), (1.6, -.5, 1.9), (2.6, -.6, 2.4)], [.80, .85, .9], .08); b.cut_tube([(.9, -.95, 1.5), (1.15, -.75, .2), (1.0, -.35, -.35)], [.36, .22, .06], .05)
    fo = folds(.8, .10, 13); o = flesh(b, "canvas", 6500, lambda P, N: fo(P, N) + .03 * fbm(P, .2, 3)); repaint(o, "canvas2", lambda c: c.x < -.62 or c.z < -1.55); o.data.transform(M); st = lambda L, n, w, t: strap([V(p) for p in L], [V(n)] * len(L), w, t, "fabric")
    with grp(M):
        [box((-1.02, y, 0), (.16, .22, 3.7), .04, m="gun") for y in (-.85, .85)]; [box((-1.02, 0, z), (.12, 1.9, .20), .03, m="gun") for z in (-1.35, .1, 1.4)]; st([(-1.0, .62, 1.55), (-1.75, .65, 1.3), (-2.05, .68, .2), (-1.7, .68, -1.0), (-1.1, .62, -1.5)], (-1, 0, .4), .42, .12); st([(-1.0, -.62, 1.55), (-1.6, -.75, 1.5), (-1.7, -1.5, 1.0), (-1.45, -2.0, .2)], (-1, -.4, .4), .40, .12)       # 한쪽 어깨끈은 끊겼다
        for y in (-.75, .75): st([(1.55 + .06 * sin(k * 2), y, -1.6 + .5 * k) for k in range(3)], (1, 0, 0), .20, .05); box((1.62, y, -.75), (.10, .30, .26), .03, m="steel")
        sheet(lambda a, c: (.55 + 1.5 * a - .5 * a * a, .55 + .9 * c + .3 * a, 1.55 - .2 * c + .55 * sin(a * 2.6) - .12 * sin(c * 8 + a * 4)), 14, 10, .05, "canvas", lambda a, c: a < .72 + .2 * sin(c * 11) + .08 * sin(c * 29))
    for x, y, r, l, a, m in ((3.1, -.9, .37, .95, .4, "steel"), (3.9, .4, .37, .95, 1.9, "steel"), (4.5, -1.7, .30, .62, 2.6, "orange")): d = V((cos(a), sin(a), 0)); c = V((x, y, r + .16)); cyl(c - d * l / 2, c + d * l / 2, r, 24, .03, m=m); [hollow("gun", [(-.03, r - .05), (-.03, r + .02), (.03, r + .02), (.03, r - .05)], c + d * l / 2 * q, d, 24) for q in (-1, 1)]; cyl(c - d * l * .22, c + d * l * .22, r + .008, 24, m="linen")
    sheet(lambda a, c: (2.3 + 2.4 * a + .3 * sin(c * 5), 1.2 + 1.7 * c + .25 * sin(a * 6), .30 + .16 * abs(sin(a * 9 + c * 3)) + .10 * abs(sin(c * 11))), 26, 20, .05, "wool"); N_ = fm((3.6, 3.4, .32), (.05, -.08, 1), (.6, .8, 0))                          # 목도리, 액자에서 빠진 사진, 물통
    with grp(N_): box((-.03, 0, 0), (.05, .86, 1.06), .01, m="linen")
    quad(N_, .70, .90); lathe([(0, .30), (.1, .36), (1.1, .36), (1.35, .20), (1.55, .20)], "paint", 22, (1.9, -2.6, .50), (.6, -.8, .04)); lathe([(0, .16), (.02, .23), (.28, .23), (.30, .18)], "rubber", 18, (2.95, -3.7, .36), (.3, .5, .8)); [cyl((4.9 + .1 * k, .9 - .55 * k, .20), (5.5 + .1 * k, 1.1 - .75 * k, .20), .055, 8, m=("copper", "steel", "orange")[k]) for k in range(3)]
    dune((1.6, 0, 0), 6.0, 5.0, lambda x, y: .12 + .45 * g2(x + 1.9, y, 4, 6), 22, 56, seed=12); return [part("Remain_Pack")]
def remains():
    COAT.update({"*": ("dust", .95), "sand": (None, 0), "hole": (None, 0), "rock": ("dust", .55), "canvas2": ("dust", 1.05), "rubber": ("dust", .85), "petal": ("dust", .3)}); FOLD.update(canvas2=(1.0, .11), canvas=(1.3, .08), fabric=(2.4, .03), lining=(1.3, .06), wool=(1.6, .05))
    P, piv = spread([(remain_rest, (0, 0)), (remain_buried, (0, 24)), (remain_helmet, (22, 0)), (remain_grave, (32, 22)), (remain_drag, (30, -18)), (remain_pack, (0, -20))])
    G = [["Remain_Rest", "Rest_Rock"], ["Remain_Buried"], ["Remain_Helmet"], ["Remain_Grave", "Grave_Marker"], ["Remain_Drag"], ["Remain_Pack"]]; base = views(P, "remains", 3.1, .38, G, ground=(120, 96, 72), far=9)
    def shots(out):
        base(out); t = ENV["TAG"]; z = lambda i, at, frm, d, g: snap(f"{out}/{t}_zoom{i}.jpg", at, frm, d, 60, (900, 720), lambda n: n in G[g] + ["GROUND"]); z(1, (.3, 0, .55), (1, -.35, .35), 2.6, 0); z(2, (-.1, 2.4, .25), (-.2, -1, .45), 2.6, 1); z(3, (4.0, -1.68, .1), (.7, -.8, .5), 1.5, 4); z(4, (2.2, 0, .12), (.88, .34, .35), 1.3, 2)
    return P, dict(parent={}, scale=.1, pivots=piv), {}, shots
