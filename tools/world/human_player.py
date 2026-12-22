"""주인공의 온몸 우주복(suit_player)과 1인칭에서 내려다보는 몸(suit_player_fp). 다른 우주인은 여기 있는 기본 조각(helmet, chest, back, shoulders, belt, thighs, knees, boots)을 불러 쓰고 바꿔 끼운다.
사용: bash gb.sh human_player.py 출력폴더 할일[,할일…] [텍스처 크기=4096]
  look = 굽지 않은 그림, clay = 점토 그림, bake = 굽기, pose = 관절 시험 그림, save = blend/fbx/json, fp = 1인칭 몸과 그 그림. 출력은 출력폴더/suit_player, 출력폴더/suit_player_fp
조각의 단위는 1 = 10cm이고 원점은 붙는 자리다(human_kit의 at)."""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from human_kit import *
box, cyl, T, bx, fr, sd, sym, skin = sk.box, sk.cyl, W.T, W.bx, W.fr, W.sd, W.sym, W.skin
def grow(L, d): c = np.mean(L + [(-y, z) for y, z in L], 0); return [(y + d * (1 if y > .3 else .6), z + d * (1 if z > c[1] else -1) * min(1, abs(z - c[1]) / .6)) for y, z in L]

# ---------- 투구: 넓은 유리와 턱의 호흡기, 왼쪽 관자놀이 등 하나 ----------
FACE = [(.36, 2.66), (.74, 2.52), (.98, 2.22), (1.05, 1.78), (.98, 1.30), (.76, .96), (.40, .82)]
FACE = [tuple(a[i] * k + b[i] * (1 - k) for i in (0, 1)) for a, b in zip([(-.36, 2.66)] + FACE, FACE + [(-.40, .82)]) for k in (.75, .25)][1:-1]                     # 유리 테두리를 한 번 둥글린다
def helmet():
    f = lambda o: W.egg((W.EAR, 1.36, 1.44, 1.17, 1.36, 1.5, 2.25), o)
    with at("Helmet", "Head", "Helmet", n=6000):
        skin(f, .0, .13, bx(-3, 3, -3, 3, .36, 4), "shell", [fr(sym(FACE), .2)], .02); skin(f, -.05, .03, fr(sym(grow(FACE, .10)), .15), "Visor", (), 0); skin(f, .02, .17, fr(sym(grow(FACE, .09)), .22), "rubber", [fr(sym(grow(FACE, -.03)), .1)], .015)
        skin(f, .11, .24, fr(sym([(.16, 2.80), (.80, 2.66), (1.08, 2.36), (1.30, 2.50), (1.0, 3.2), (.42, 3.02), (.16, 3.02)]), .05), "paint2", (), .03)                                    # 이마 덧판 둘
        skin(f, .10, .25, fr(sym([(.50, .70), (.86, .86), (1.10, 1.22), (1.40, 1.20), (1.40, .42), (.50, .42)]), .15), "paint", (), .03)                                       # 턱선
        skin(f, .10, .20, bx(-1.25, .75, -.19, .19, 2.4, 5), "paint", (), .025); [box((x, 0, z), (.10, .26, .05), .01, m="dark") for x, z in ((-.62, 3.02), (-.40, 3.10), (-.18, 3.15))]
        W.lx([(1.02, .50, .24, .76, .14, .10), (1.44, .40, .28, .72, .12, .10), (1.60, .26, .34, .64, .08, .08)], "dark", .025); W.ribs((1.615, 0, .49), (0, 1, 0), 5, .085, (.02, .035, .20), "rubber")
        for s in (-1, 1): cyl((1.20, s * .46, .46), (1.42, s * .74, .34), .20, 18, .02, m="gun"); cyl((1.40, s * .72, .35), (1.50, s * .84, .30), .24, 18, .02, m="shell"); cyl((1.495, s * .835, .302), (1.515, s * .86, .292), .17, 14, m="rubber")
        for s in (-1, 1): cyl((.02, s * 1.16, 1.56), (.02, s * 1.40, 1.56), .40, 24, .03, m="gun"); cyl((.02, s * 1.39, 1.56), (.02, s * 1.45, 1.56), .29, 8, .015, m="paint2"); W.bo((.02, s * 1.45, 1.56), (0, s, 0), .07); W.led((-.40, s * 1.315, 1.62), (.05, .02, .30))
        with W.grp(T(.36, 1.36, 2.26)): W.lx([(-.34, .10, -.13, .13, .05, .05), (.20, .14, -.16, .16, .06, .06), (.42, .12, -.14, .14, .04, .04)], "dark", .02); cyl((.41, 0, 0), (.44, 0, 0), .095, 18, m="EmitWhite")                  # 이마등
        box((-.52, -1.26, 2.12), (.44, .16, .34), .04, m="dark"); W.hose([(-.60, -1.32, 2.2), (-.70, -1.34, 2.7), (-.86, -1.30, 3.30)], .024, "gun")
        W.lx([(-1.66, .30, 1.0, 1.9, .10, .10), (-1.36, .46, .86, 2.05, .14, .12)], "dark", .03); [box((-1.665, 0, 1.18 + .16 * k), (.03, .40, .07), 0, m="rubber") for k in range(4)]; box((-1.67, 0, 1.80), (.03, .26, .04), 0, m="hazard")
        W.neck_ring(-.30, 1.06, "gun"); [W.bo((1.09 * math.cos(t), 1.09 * math.sin(t), -.18), (math.cos(t), math.sin(t), 0), .035) for t in np.arange(10) * math.pi / 5 + .3]

# ---------- 가슴: 양쪽 얇은 판, 가운데 생명 유지 조절기, 옆으로 도는 호스 ----------
def collar():
    with at("Chest", "UpperChest"): W.hollow("gun", [(1.98, .92), (1.98, 1.18), (2.10, 1.24), (2.24, 1.20), (2.27, 1.12), (2.27, .92)], (-.08, 0, 0), n=36); W.hollow("rubber", [(1.86, .9), (1.86, 1.24), (1.99, 1.21), (1.99, .9)], (-.08, 0, 0), n=36)
def chest():
    f = W.torso; g = lambda o: W.tub(W.BODY, o + .05, "shell", 12, 6)                           # g = 면이 꺾인 흉판 겉면
    with at("Chest", "UpperChest", "Chest", n=2800):
        with W.both():
            skin(f, -.02, .15, fr([(.12, 1.72), (.95, 1.62), (1.42, 1.05), (1.30, .25), (.80, -.10), (.12, -.10)], -4, -.3), "shell", (), .035)
            skin(f, -.01, .08, fr([(.62, .22), (.92, .26), (.92, -2.5), (.62, -2.5)], .3), "canvas2", (), .015); W.buckle((1.50, .77, -.62), .34); skin(f, -.01, .08, fr([(.62, .0), (.92, .0), (.92, -2.5), (.62, -2.5)], -4, -.3), "canvas2", (), .015)
            W.band([(1.36, 1.0, 1.52), (1.14, 1.02, 2.04), (.62, 1.03, 2.50), (-.08, 1.04, 2.74), (-.80, 1.03, 2.50), (-1.32, 1.01, 1.95), (-1.44, 1.0, 1.40)], .44, .10, "canvas2", k=16); W.buckle((1.16, 1.02, 2.10), .46, (0, -.62, 0))
        skin(g, -.08, .15, fr(sym([(.34, 1.86), (1.04, 1.82), (1.54, 1.40), (1.62, 1.02), (1.42, .30), (1.00, -.34), (.50, -.58)]), .3), "shell", (), .04)
        skin(g, .13, .24, fr(sym([(.30, 1.64), (.92, 1.60), (1.32, 1.28), (1.38, 1.00), (.30, .66)]), .3), "paint2", (), .03); skin(g, .13, .20, fr(sym([(.30, .50), (1.34, .83), (1.20, .34), (.86, -.18), (.42, -.40)]), .3), "paint", (), .025)
        skin(f, -.02, .33, fr(sym([(.30, 1.66), (.42, 1.45), (.42, .22), (.30, .02)]), .3), "gun", (), .03); box((1.86, 0, 1.12), (.14, .60, .52), .04, m="dark"); box((1.935, 0, 1.12), (.012, .46, .36), 0, m="scrn")
        [box((1.944, .02 - (.34 - w) / 2, 1.24 - .075 * k), (.006, w, .022), 0, m="EmitCoil" if k != 2 else "EmitAmber") for k, w in enumerate((.30, .18, .24, .10))]
        for y in (-.17, .17): cyl((1.74, y, .62), (1.90, y, .62), .115, 18, .015, m="steel"); box((1.91, y, .62), (.03, .035, .19), .006, (.6 if y > 0 else -.3, 0, 0), m="orange" if y > 0 else "dark")
        box((1.81, 0, .32), (.10, .50, .12), .02, m="dark"); [cyl((1.50, s * .34, .30), (1.68, s * .56, .20), .15, 16, .02, m="gun") for s in (-1, 1)]
    with at("Chest", AUTO, "Chest", n=1700):
        for s in (-1, 1): W.corr([(1.72, s * .52, .21), (1.74, s * .88, -.04), (1.36, s * 1.54, -.28), (.50, s * 1.98, -.34), (-.50, s * 1.98, -.22), (-1.20, s * 1.52, .02), (-1.55, s * .95, .18)], .095, "rubber", .24)
def back():
    """납작한 재호흡 장치. 배낭을 메면 끈다."""
    with at("Chest", "UpperChest", "Back", n=1500):
        W.lz([(-1.45, .16, .56, .12), (-1.15, .28, .74, .16), (1.05, .32, .80, .18), (1.48, .20, .58, .14)], "shell", .035, (-1.68, 0)); W.lz([(-.95, .10, .46, .08), (.70, .10, .50, .08)], "paint2", .025, (-1.98, 0)); [box((-2.09, 0, -.62 + .15 * k), (.04, .62, .07), .01, m="rubber") for k in range(5)]; box((-2.09, 0, .42), (.03, .34, .06), 0, m="EmitCoil"); box((-2.085, .30, -.80), (.03, .10, .10), 0, m="hazard")
        for s in (-1, 1): W.lathe([(-1.10, .10), (-1.02, .24), (-.90, .28), (.72, .28), (.86, .22), (.90, .12), (1.06, .12), (1.06, .05)], "paint", 18, (-1.66, s * 1.04, 0)); [W.hollow("dark", [(z, .27), (z, .32), (z + .14, .32), (z + .14, .27)], (-1.66, s * 1.04, 0), n=18) for z in (-.72, .40)]; W.hose([(-1.62, s * .34, 1.42), (-1.78, s * .52, 1.88), (-1.50, s * .74, 2.18), (-.98, s * .62, 2.16)], .075); cyl((-1.10, s * .66, 2.12), (-.90, s * .56, 2.14), .115, 14, .01, m="gun")
def shoulders():
    with at("ArmL", "UpperArm_L", "Shoulders", True):
        s = H.ell(.76, .76); H.dome(H.I4, s, [(-6.30, .02), (-6.12, .10), (-5.35, .14), (-4.86, .07)], H.ang(-80, 80, 10), "shell", -.02, .03, .10, .025); H.wrap(H.I4, s, -6.0, -5.30, H.ang(-40, 40, 6), .20, "paint2", 2, (.10, .10), .02, inn=.05, crown=.02); H.wrap(H.I4, H.ell(.65, .65), -4.98, -4.62, H.ang(-70, 70, 8), .09, "paint2", 1, (.03, .08), .015, crown=.02); [H.bolt_((-5.0, .82 * math.sin(a), .82 * math.cos(a)), (0, math.sin(a), math.cos(a)), .045) for a in (rad(-62), rad(62))]
def cuffs():
    """소매와 장갑 팔을 잇는 고리."""
    with at("ArmL", "UpperArm_L", None, True): W.hollow("gun", [(-4.62, .48), (-4.62, .61), (-4.56, .64), (-4.46, .64), (-4.46, .48)], (0, 0, 0), (1, 0, 0), 24)
HB = [(-1.05, 1.28, -1.42, 1.84, 2.3), (-.55, 1.27, -1.34, 1.80, 2.3), (0, 1.24, -1.17, 1.73, 2.35), (.5, 1.22, -1.12, 1.70, 2.4)]
def belt():
    f = lambda o: W.tub(HB, o, "shell", 44, 10)
    with at("Belt", "Hips", "Belt", n=2500):
        skin(f, -.04, .11, bx(-3, 3, -4, 4, -.17, .17), "dark", (), .02); skin(f, .06, .13, bx(-3, 3, -4, 4, -.05, .05), "canvas2", [bx(.9, 3, -.5, .5, -1, 1)], 0); box((1.36, 0, 0), (.14, .56, .40), .05, m="gun"); box((1.44, 0, 0), (.04, .34, .20), .02, m="shell"); box((1.465, 0, 0), (.01, .10, .05), 0, m="hazard")
        with W.both():
            skin(f, .02, .20, sd([(-.52, .26), (.42, .26), (.60, -.10), (.34, -.78), (-.34, -.86), (-.70, -.20)], 1.0, 4), "shell", (), .035); skin(f, .18, .26, sd([(-.30, .10), (.24, .10), (.34, -.12), (.18, -.52), (-.20, -.56), (-.42, -.18)], 1.0, 4), "paint2", (), .025); W.bo((-.05, 2.02, .16), (0, 1, .1), .05); skin(f, -.02, .09, fr([(.52, -.26), (1.22, -.26), (1.30, -.62), (1.12, -.86), (.58, -.80)], 0), "canvas", (), .025); skin(f, .05, .14, fr([(.48, -.22), (1.26, -.22), (1.28, -.44), (.88, -.54), (.48, -.44)], 0), "canvas2", (), .02)
        with W.grp(T(-1.22, -.62, -.10, 0, 0, math.pi + .22)): W.lx([(-.06, .40, -.44, .30, .05, .06), (.30, .37, -.40, .28, .08, .10)], "canvas", .03); box((.15, 0, .28), (.40, .82, .14), .04, m="canvas2"); box((.34, 0, .16), (.03, .12, .20), .01, m="dark")
        with W.grp(T(-1.22, .62, -.10, 0, 0, math.pi - .22)): box((.12, 0, -.05), (.34, .62, .52), .05, m="gun"); [box((.295, 0, -.18 + .12 * k), (.02, .46, .05), 0, m="rubber") for k in range(3)]; cyl((.12, .20, .20), (.12, .20, .34), .08, 12, m="steel")
LEG = [(8.9, 1.02, -.96, .85, 2.1), (7.6, 1.02, -.93, .84, 2.1), (6.4, .93, -.80, .76, 2.1), (5.6, .82, -.66, .66, 2.1)]; SHN = [(5.7, .84, -.60, .60, 2.1), (5.0, .80, -.62, .62, 2.1), (4.4, .72, -.74, .60, 2.1), (3.6, .59, -.82, .585, 2.1), (2.8, .52, -.72, .55, 2.1), (1.9, .52, -.66, .54, 2.1)]
def thighs():
    with at("Ground", "UpperLeg_L", None, True, 1300), W.grp(T(0, 1.03, 0)):
        f = lambda o: W.tub(LEG, o, "shell", 36, 10); skin(f, -.02, .15, sd([(-.45, 8.30), (.40, 8.45), (.74, 8.05), (.66, 7.10), (.30, 6.72), (-.30, 6.86), (-.60, 7.45)], .15, 3), "shell", (), .035); skin(f, .13, .22, sd([(-.22, 8.02), (.26, 8.10), (.46, 7.85), (.40, 7.26), (.12, 7.04), (-.20, 7.16), (-.36, 7.55)], .15, 3), "paint2", (), .025)
        skin(f, -.02, .13, fr([(-.50, 7.86), (.46, 7.86), (.46, 6.86), (.34, 6.74), (-.38, 6.74), (-.50, 6.86)], 0), "canvas", (), .03); skin(f, .09, .18, fr([(-.55, 7.92), (.51, 7.92), (.51, 7.56), (-.02, 7.42), (-.55, 7.56)], 0), "canvas2", (), .025); box((1.12, -.02, 7.55), (.10, .20, .12), .02, m="gun")
        [skin(f, -.02, .06, bx(-3, 3, -3, 3, z - .11, z + .11), "canvas2", (), .015) for z in (8.10, 7.12)]; box((.30, -.86, 8.10), (.34, .10, .30), .02, (0, 0, .30), m="gun"); box((.30, -.84, 7.12), (.30, .10, .28), .02, (0, 0, .30), m="gun")
def knees():
    with at("Ground", "LowerLeg_L", None, True, 700), W.grp(T(0, 1.02, 0)):
        f = lambda o: W.tub(SHN, o, "shell", 36, 14); skin(f, -.02, .11, fr(sym([(.26, 5.62), (.54, 5.30), (.56, 4.70), (.30, 4.28)]), .05), "rubber", (), .025); skin(f, .06, .23, fr(sym([(.22, 5.48), (.44, 5.22), (.46, 4.80), (.24, 4.48)]), .05), "shell", (), .04); skin(f, .20, .30, fr(sym([(.12, 5.24), (.24, 5.08), (.24, 4.90), (.12, 4.74)]), .05), "paint2", (), .025)
        skin(f, -.02, .05, bx(-3, .4, -3, 3, 4.42, 4.60), "canvas2", (), .012)
def bootw(P): t = sm(.108, .155, P[:, 0]); return dict(Foot_L=1 - t, Toe_L=t)
def boots():
    """고무 장화의 단단한 부분: 두 덩이 밑창, 앞코, 뒤꿈치, 끈, 정강이 판."""
    c = T(0, 1.14, 0)
    with at("Ground", bootw, "Boots", True), W.grp(c):
        r = lambda L, z0, z1, d=.03: [(x, w, z0, z1, d, d) for x, w in L]; W.lx(r([(-1.20, .30), (-1.02, .44), (-.60, .48), (.0, .47), (.60, .53), (1.10, .575), (1.30, .58), (1.55, .565), (1.90, .47), (2.16, .28)], .13, .37), "dark", .02); h = W.lx(r([(-1.22, .30), (-1.03, .455), (-.60, .50), (-.28, .50)], .0, .16), "rubber", .02); s = W.lx(r([(.12, .47), (.60, .545), (1.10, .59), (1.30, .595), (1.55, .58), (1.90, .485), (2.18, .28)], .0, .16), "rubber", .02)
        W.cut(h, [box((x, 0, .0), (.07, 2, .13), 0) for x in (-.92, -.62)]); W.cut(s, [box((x, 0, .0), (.07, 2, .13), 0) for x in (.45, .75, 1.05, 1.35, 1.65, 1.92)])
    with at("Ground", "Toe_L", "Boots", True), W.grp(c): W.lx([(1.34, .61, .34, 1.00, .28, .02), (1.60, .60, .34, .92, .28, .02), (1.94, .50, .34, .71, .20, .02), (2.19, .31, .34, .55, .12, .02)], "shell", .03); W.lx([(1.26, .63, .33, 1.04, .29, .02), (1.40, .63, .33, 1.02, .29, .02)], "rubber", .02); W.lx([(1.52, .34, .80, .985, .05, .02), (1.90, .27, .64, .775, .05, .02)], "paint2", .02)
    g = lambda o: W.tub([(.3, .5, -1.14, .47, 2.2), (.9, .55, -1.00, .49, 2.2), (1.5, .66, -.78, .60, 2.2), (2.1, .68, -.80, .64, 2.2), (2.7, .70, -.82, .665, 2.2)], o, "shell", 32, 12)
    with at("Ground", "Foot_L", "Boots", True, 650), W.grp(c): skin(g, .0, .10, sd([(-3, .34), (-.10, .34), (-.42, .80), (-.62, 1.16), (-3, 1.20)], -3, 3), "shell", (), .025); W.band([(.50, -.52, .34), (.46, -.55, .78), (.40, -.36, 1.27), (.40, 0, 1.44), (.40, .36, 1.27), (.46, .55, .78), (.50, .52, .34)], .26, .08, "canvas2", (1, 0, 0), 14); box((.44, .57, .80), (.30, .08, .26), .02, (.12, 0, 0), m="gun")
    with at("Ground", "LowerLeg_L", "Boots", True, 1100):
        with W.grp(T(0, 1.10, 0)): [skin(g, -.02, .06, bx(-3, 3, -3, 3, z - .10, z + .10), "canvas2", (), .012) for z in (1.92, 2.42)]; [box((.18, .69, z), (.30, .10, .26), .02, (0, 0, -.15), m="gun") for z in (1.92, 2.42)]
        with W.grp(T(0, 1.05, 0)): f = lambda o: W.tub(SHN, o, "shell", 36, 14); skin(f, .02, .18, fr(sym([(.20, 4.16), (.42, 3.92), (.44, 3.02), (.28, 2.40), (.16, 2.28)]), .05), "shell", (), .035); skin(f, .16, .25, fr(sym([(.12, 3.86), (.22, 3.70), (.22, 3.05), (.12, 2.76)]), .05), "paint2", (), .025); skin(f, -.02, .05, bx(-3, .5, -3, 3, 3.50, 3.68), "canvas2", (), .012)

PIECES = [helmet, collar, chest, back, shoulders, cuffs, belt, thighs, knees, boots]; BAD = []
def guard(f, *a, **k):
    """하나가 실패해도 다음으로 간다(줄을 다시 서지 않게 오류를 한 번에 모은다)."""
    try: return f(*a, **k)
    except Exception: BAD.append(getattr(f, "__name__", "?")); log("실패", BAD[-1], "Error", traceback.format_exc()[-900:].replace("\n", " | "))
def build(h=.0026, arm=9000):
    begin("suit_player", OUT); b = suit_body(h); HI = b.mesh(); dress(HI, b); arms(arm)
    with lean(.02, 16):
        for f in PIECES: guard(f)
    log("조각 합계", total()); return b, HI

# ---------- 시험 자세 ----------
#ANIM
def tests():
    S = stand(); return dict(stand=S, crouch={**S, **arm_pose("L", 48, 8, 60, 20), **arm_pose("R", 48, 8, 60, 20), "Hips@": (-.10, 0, -.40), "Hips": (-22, 0, 0), "Spine": (-8, 0, 0), "Chest": (-6, 0, 0), "Neck": (12, 0, 0), "Head": (12, 0, 0), "Leg_L": (.10, .04, 0, 0, 0), "Leg_R": (-.14, -.03, 0, 32, 0)},
        run={**S, **arm_pose("L", -48, 10, 82, hands="Fist"), **arm_pose("R", 42, 8, 92, 15, hands="Fist"), "Hips@": (0, 0, -.05), "Hips": (-10, 6, 0), "Chest": (-4, -10, 0), "Head": (8, 4, 0), "Leg_L": (.36, .0, .20, -8, 10), "Leg_R": (-.52, .0, .20, 72, 0)}, reach={**S, **arm_pose("L", 172, 14, 18), **arm_pose("R", 90, 4, 30, hands="Fist"), "Shoulder_L": (0, 0, 14), "Leg_R": (-.15, 0, 0, 18, 0)})

# ---------- 1인칭 몸: 같은 텍스처를 쓰고, 머리·목·팔을 잘라 구멍을 막는다 ----------
CUT = re.compile(r"(Head|Neck|UpperArm|LowerArm|Hand|Thumb|Index|Middle|Ring|Little)")
def behead(o):
    gn = [g.name for g in o.vertex_groups]; bm = bmesh.new(); bm.from_mesh(o.data); dl = bm.verts.layers.deform.active; uv = bm.loops.layers.uv.active; hit = {}
    for v in bm.verts: w = dict(v[dl].items()); hit[v] = sum(k for i, k in w.items() if CUT.match(gn[i])) > .55
    neck = next(f for f in bm.faces if all(gn[max(v[dl].items(), key=lambda q: q[1])[0]] == "Shoulder_L" and v.co.z > 1.49 for v in f.verts)); u0 = sum((l[uv].uv for l in neck.loops), Vector((0, 0))) / 3; old = {e for e in bm.edges if e.is_boundary}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(hit[v] for v in f.verts)], context="FACES"); E = [e for e in bm.edges if e.is_boundary and e not in old]; mid = V((0, 0, 1.36)); n0 = set(bm.faces); r = bmesh.ops.extrude_edge_only(bm, edges=E); vs = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in vs: v.co += (mid - v.co).normalized() * .028
    for _ in range(2): bmesh.ops.smooth_vert(bm, verts=vs, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.holes_fill(bm, edges=[g for g in r["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary], sides=0); new = [f for f in bm.faces if f not in n0]; bmesh.ops.triangulate(bm, faces=new); new = [f for f in bm.faces if f not in n0]
    for f in new:
        f.normal_update(); f.material_index = 0; f.smooth = True
        if f.normal.dot(f.calc_center_median() - mid) < 0: f.normal_flip()
        for l in f.loops: l[uv].uv = u0 + Vector((l.vert.co.x + l.vert.co.z, l.vert.co.y)) * .006
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(o.data); bm.free(); log("막은 면", len(new), "남은 삼각형", tri(o))
def eye_views(fn, shift, pitches=(40, 55, 70, 80), res=(960, 600), P=None, eye=1.65):
    """눈 1.65m에서 내려다본 그림. shift = 몸을 눈보다 뒤로 미는 거리(m)."""
    gpu(32); stage(meshes(), (150, 115, 80), False); c = bpy.context.scene.camera; c.data.clip_start = .03; L = []; sh = bpy.data.objects.get("Shadow"); sh.visible_camera = False
    for o in meshes(): (setattr(o, "visible_shadow", False) if o != sh else None)
    pose(P or stand())
    for p in pitches: c.data.sensor_fit = "HORIZONTAL"; c.data.angle = 2 * math.atan(math.tan(rad(35)) * res[0] / res[1]); f = f"{ck.OUT}/_e{p}.jpg"; c.location = (shift, 0, eye); c.rotation_euler = V((math.cos(rad(p)), 0, -math.sin(rad(p)))).to_track_quat("-Z", "Y").to_euler(); S = bpy.context.scene; S.render.resolution_x, S.render.resolution_y = res; S.render.filepath = f; bpy.ops.render.render(write_still=True); L.append(f)
    sheet(L, fn, 2); [setattr(o, "visible_shadow", True) for o in meshes()]; sh.visible_camera = True

SHIFT = .24                                                                              # 1인칭 몸을 눈(플레이어 원점)보다 뒤로 미는 거리
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; ROOT = a[0]; DO = a[1].split(","); SIZE = int(a[2]) if len(a) > 2 else 4096; OUT = f"{ROOT}/suit_player"; os.makedirs(OUT, exist_ok=True); ck.VIEWS.update(V4); ck.EMIT["Visor"] = ((16, 20, 22), 0)
    if {"look", "clay", "bake"} & set(DO) and not ("bake" in DO and "look" not in DO and ck.resume("suit_player", OUT, SIZE)):
        b, HI = build(); X = [("head", (0, 0, 1.70), (1, -.5, .1), .55), ("torso", (0, 0, 1.28), (1, -.35, .15), .75), ("rear", (0, 0, 1.28), (-1, .45, .2), .75), ("legs", (0, 0, .62), (1, -.5, .1), .75), ("boot", (.03, 0, .18), (.7, 1, .35), .5), ("down", (.05, 0, 1.0), (-.25, 0, 1), .9)]
        if "clay" in DO: look_hi(HI, "clay", ("front", "back"), X, clay=True, samples=24)
        if "look" in DO: look_hi(HI, "hi", ("front", "back", "side"), X)
        if "bake" in DO and not BAD: bake(HI, b, 44800, SIZE)
    if {"pose", "save"} & set(DO) and not BAD:
        wake("suit_player", OUT); D = tests()
        if "pose" in DO: guard(poses, D, "suit_player_poses", samples=28); guard(poses, {k: D[k] for k in ("stand", "run", "reach")}, "suit_player_shoulders", ((1, -.5, .35), (-1, .7, .4)), (700, 560), 2.7, (0, 0, 1.42), 28); pose(D["stand"]); gpu(48); stage(meshes(), (150, 115, 80), False); sheet([shot(f"_s{i}", (0, 0, .96), v, 5.6, (760, 1200), 80) for i, v in enumerate(((1, -.55, .10), (.02, -1, .03), (-1, .55, .14)))], "suit_player_stand", 3)
        if "save" in DO: clip("Stand", 1 / 3, [(0, D["stand"])], loop=True); save_human(eye=1.65, visor=dict(color=[16, 20, 22], smoothness=.9))
    if "fp" in DO and not BAD:
        wake("suit_player", OUT); pose({}); shadow(5000); [(ck.MARKS.remove(bpy.data.objects[n]), bpy.data.objects.remove(bpy.data.objects[n])) for n in ("Helmet", "Shoulders") if n in bpy.data.objects]; behead(bpy.data.objects["Mesh"]); ck.NAME = "suit_player_fp"; ck.OUT = f"{ROOT}/suit_player_fp"; os.makedirs(ck.OUT, exist_ok=True); ck.RIG.name = ck.RIG.data.name = ck.NAME
        for e in [m for m in ck.MARKS if m.name in ("S_Helmet", "S_HandL", "S_HandR", "S_ForearmL", "S_ForearmR")]: ck.MARKS.remove(e); bpy.data.objects.remove(e)
        eye_views("fp_eye_near", .16); eye_views("fp_eye", SHIFT); eye_views("fp_eye_crouch", SHIFT, (55, 75), P={**tests()["crouch"], "Hips": (-8, 0, 0), "Spine": (0, 0, 0), "Chest": (0, 0, 0)}, eye=1.25); clip("Stand", 1 / 3, [(0, stand())], loop=True); save_human(eye=1.65, bodyShift=-SHIFT)
    if "check" in DO:
        for n in ("suit_player", "suit_player_fp"):                                           # FBX를 새로 불러 뼈가 동작대로 서는지 본다(이름이 같은 뼈끼리)
            bpy.ops.wm.open_mainfile(filepath=f"{ROOT}/{n}/{n}.blend"); r = next(o for o in bpy.data.objects if o.type == "ARMATURE"); r.animation_data.action = bpy.data.actions["Stand"]; [setattr(q, "mute", True) for q in r.animation_data.nla_tracks]; bpy.context.scene.frame_set(4); A = {b.name: r.matrix_world @ b.head for b in r.pose.bones}
            bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps = ck.FPS; bpy.ops.import_scene.fbx(filepath=f"{ROOT}/{n}/{n}.fbx"); r = next(o for o in bpy.data.objects if o.type == "ARMATURE"); r.animation_data.action = next(a for a in bpy.data.actions if a.name.startswith(n + "|")); bpy.context.scene.frame_set(4); B = {b.name: r.matrix_world @ b.head for b in r.pose.bones}; log("FBX 확인", n, "뼈", len(B), "가장 큰 차이(mm)", round(max((A[k] - B[k]).length for k in A) * 1000, 2), "액션", len(bpy.data.actions))
        wake("suit_player", OUT); pose(stand()); WD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/gear/wear"); L = [o for o in meshes() if o.name not in ("Back", "Boots", "Helmet")]; [bpy.data.objects.remove(o) for o in meshes() if o not in L]
        for w, sl in (("pack_cargo", "S_Back"), ("boots_mag", "S_Boots"), ("helmet_scout", "S_Helmet"), ("helmet_engineer", "S_Helmet")):
            f = f"{WD}/{w}/{w}.fbx"
            if not os.path.exists(f): log("없음", w); continue
            old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f, use_anim=False); N = [o for o in bpy.data.objects if o not in old]; M = bpy.data.objects[sl].matrix_world @ UX.inverted(); bpy.context.view_layer.update()
            for o in N:
                if o.parent is None: o.matrix_world = M @ o.matrix_world
            L += [o for o in N if o.type == "MESH"]
        bpy.context.view_layer.update(); gpu(32); stage(L, (150, 115, 80), False); sheet([shot(f"_f{i}", (0, 0, .96), v, 5.0, (700, 1000), 80) for i, v in enumerate(((1, -.55, .10), (.02, -1, .03), (-1, .55, .14)))], "suit_player_wear", 3)
