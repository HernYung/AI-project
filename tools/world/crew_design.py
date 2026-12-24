"""새 동면 크루 네 명(IDEA-0040)의 설계값과, 바탕 몸과 상관없이 만들 수 있는 모양: 머리카락 카드, 코 호흡관, 동면복 선, 장치 안 자세.
Blender 없이 numpy만 쓴다. 결과는 (점, 면, UV, 재질) 배열이라 bpy 쪽에서 그대로 그물로 만든다. 이름·직업은 제안이고 확정 설정이 아니다.
머리 좌표(m): 원점 = 두개골 가운데(귀 높이), 앞 -Y, 위 +Z, +X = 그 사람의 왼쪽. 장치 좌표(m): ship_kit.cryo와 같다(바닥 가운데, 앞 -Y).
바탕 머리가 정해지면 Head.surf 하나만 실제 그물에 쏘는 광선으로 바꾼다. 확인 그림: python crew_design.py 출력폴더"""
import sys, os, math; import numpy as np
A_ = lambda *v: np.array(v, float); rad = np.radians; unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)

# girth(cm) = 맨몸 둘레. 동면복이 2cm쯤 더한다. face: 바탕 얼굴을 맞출 비율(eye = 눈 너비/얼굴 너비, tilt = 눈꼬리 각도, jaw = 턱 너비/광대 너비, lip = 입술 두께/얼굴 높이)
CREW = dict(
    Crew_A=dict(people="백인", sex="F", age=31, h=1.73, job="동력로 기술자", mood="침착하고 날렵하다", skin=(236, 194, 174), girth=dict(shoulder=43, chest=91, waist=70, hip=97, thigh=58, calf=37, arm=29, neck=33),
        face=dict(shape="높은 광대, 갸름한 턱", ratio=1.42, eye=.235, tilt=6, jaw=.74, lip=.090, brow="길고 곧은 눈썹"), hair=dict(style="bob", color=(78, 54, 40), tip=(120, 86, 62)), tab=(196, 98, 34), extra="왼 팔뚝에 선량계, 무릎 보호대"),
    Crew_B=dict(people="동아시아인", sex="F", age=29, h=1.67, job="의무관", mood="부드럽고 단정하다", skin=(238, 196, 170), girth=dict(shoulder=40, chest=86, waist=66, hip=93, thigh=55, calf=35.5, arm=27, neck=31.5),
        face=dict(shape="긴 달걀형", ratio=1.46, eye=.245, tilt=3, jaw=.70, lip=.078, brow="완만한 활 눈썹"), hair=dict(style="long", color=(22, 18, 20), tip=(40, 32, 34)), tab=(200, 204, 200), extra="가슴 띠에 끼운 사진(지금 것 유지)"),
    Crew_C=dict(people="백인", sex="M", age=36, h=1.84, job="중장비·구조 기술자", mood="과묵하고 강인하다", skin=(212, 158, 130), girth=dict(shoulder=54, chest=116, waist=90, hip=104, thigh=65, calf=42, arm=42, neck=44),
        face=dict(shape="각지고 넓은 턱, 깊은 눈썹뼈", ratio=1.34, eye=.215, tilt=1, jaw=.92, lip=.060, brow="굵고 낮은 눈썹, 짧은 수염 자국"), hair=dict(style="crop", color=(62, 43, 31), tip=(104, 74, 52)), tab=(186, 150, 40), extra="두꺼운 어깨 덧댐, 넓은 하네스"),
    Crew_D=dict(people="백인", sex="F", age=33, h=1.63, job="항법·통신 기술자", mood="밝고 당차다", skin=(240, 198, 178), girth=dict(shoulder=41.5, chest=95, waist=72, hip=102, thigh=61, calf=37.5, arm=30, neck=33),
        face=dict(shape="하트형, 도톰한 볼", ratio=1.34, eye=.250, tilt=5, jaw=.78, lip=.096, brow="짧고 또렷한 눈썹"), hair=dict(style="wave", color=(98, 48, 30), tip=(150, 84, 52)), tab=(60, 136, 150), extra="손목의 실 팔찌(지금 것 유지)"))
FROST = dict(face=.06, hairline=.25, lash=.35, hair=.30, suit=.60, suit_low=.80)                # 서리 세기. 얼굴은 결정 몇 개만, 피부색과 이목구비가 그대로 보여야 한다

# ====================================================== 머리카락 ======================================================
class Head:
    """임시 머리(타원체). surf(az, el) = 겉면 점. az 0 = 얼굴 앞, + = 왼쪽(도), el = 위(도)."""
    def __init__(s, c): m = c["sex"] == "M"; s.r = A_(.078, .098, .118) * (1.04 if m else 1.)
    def dir(s, az, el): az, el = rad(az), rad(el); return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)
    def surf(s, az, el): d = s.dir(np.asarray(az, float), np.asarray(el, float)); return d / np.linalg.norm(d / s.r, axis=-1, keepdims=True)
    def out(s, p, gap):
        """머리와 목·어깨 안으로 들어간 점을 밖으로 민다."""
        q = np.linalg.norm(p / (s.r + gap)); p = p / q if q < 1 else p
        if p[2] < -.09 and p[2] > -.21: r = np.hypot(p[0], p[1] - .02); k = .062 + gap; p = A_(p[0] * k / r, .02 + (p[1] - .02) * k / r, p[2]) if r < k else p
        return p
def hairline(az): return np.interp(abs((az + 180) % 360 - 180), [0, 30, 55, 72, 90, 115, 145, 180], [50, 49, 38, 18, 12, -4, -20, -26])
def part_el(az, part): return 0
STYLE = dict(                                                                                   # part 가르마(도), n 덩어리 수, L 길이(m), w 너비, lift 부피, wave (폭, 주기 m), sweep 앞머리가 넘어가는 각도, cut 자른 높이, end 끝이 안(-)·밖(+)으로 휘는 정도
    bob=dict(part=24, n=190, L=(.26, .30), w=.021, lift=.016, wave=(.0025, .11), sweep=66, end=-.6, cut=-.118),
    long=dict(part=-14, n=210, L=(.34, .42), w=.022, lift=.012, wave=(.002, .16), sweep=74, end=-.1),
    wave=dict(part=10, n=210, L=(.25, .31), w=.023, lift=.024, wave=(.009, .075), sweep=70, end=.25),
    crop=dict(part=0, n=260, L=(.028, .050), w=.013, lift=.006, wave=(.001, .05), sweep=0, end=0))
def strands(hd, st, seed=1):
    """덩어리마다 가운데 선. 뿌리에서 두피를 따라 흐르다가 귀밑부터 무게로 떨어진다."""
    g = np.random.default_rng(seed); C = []; ds = .008 if st["L"][1] > .1 else .005; k = 0; N = st["n"]
    while len(C) < N and k < N * 12:
        k += 1; u = (k * .61803) % 1; v = ((k * .7548777) % 1); az = u * 360 - 180; hl = hairline(az); el = math.degrees(math.asin(min(.999, math.sin(rad(hl)) + (1 - math.sin(rad(hl))) * v)))
        if st is STYLE["crop"] and el < hl + 14 and abs(az) > 60: continue                      # 옆과 뒤는 짧게 민 자국(두피 그림)
        L = g.uniform(*st["L"]); n = max(5, int(L / ds)); side = 1 if (az - st["part"] + 180) % 360 - 180 > 0 else -1; layer = max(0, (el - hl) / 70); lift = st["lift"] * (.35 + .65 * min(1, layer)); P = [hd.surf(az, el)]; a, e = az, el
        if L < .1:                                                                              # 짧은 머리: 앞으로 넘기며 선다
            nrm = unit(P[0] / hd.r ** 2); f = A_(-.15 * side, -1, .1) if el > 35 else A_(0, .3, -1); f = unit(f - nrm * (f @ nrm)); up = .95 if az < 70 and az > -70 and el > 45 else .55; up = up * np.clip((el - hl) / 22, .15, 1) + g.normal(0, .08)
            for i in range(n): t = (i + 1) / n; P.append(P[-1] + unit(f * (.55 + t) + nrm * up * (1.25 - t) + g.normal(0, .05, 3)) * L / n)
            C.append(dict(P=np.array(P), layer=layer, az=az)); continue
        far = abs((a - st["part"] + 180) % 360 - 180); goal = st["part"] + side * max(far, st["sweep"] + 14 * g.random()) if far < 100 else a; ph = g.uniform(0, 6.28); loose = False; vel = None; s = 0
        for i in range(n):
            s += ds; t = s / L
            if not loose:
                R = np.linalg.norm(hd.surf(a, e)); de = math.degrees(ds / R); w = np.clip((goal - a) / 55, -1, 1); c = max(.25, math.cos(rad(e))); a += de * w * .95 / c; e -= de * math.sqrt(max(.05, 1 - (.95 * w) ** 2)); p = hd.surf(a, e); p = p + unit(p / hd.r ** 2) * lift * min(1, t * 5) ** .7
                if e < (4 if abs(a) < 120 else -14): loose = True; vel = unit(p - P[-1])
            else:
                o = unit(A_(P[-1][0], P[-1][1] - .01, 0)); vel = unit(vel * .72 + A_(0, 0, -.42) + o * st["end"] * .10 * t)
                p = P[-1] + vel * ds
            m, per = st["wave"]; x = unit(np.cross(A_(0, 0, 1), unit(p + 1e-6))); p = p + (x * math.sin(6.283 * s / per + ph) + unit(p * A_(1, 1, 0)) * math.cos(6.283 * s / per + ph)) * m * 6.283 * ds / per * min(1, t * 3); P.append(hd.out(p, .004 + lift * .6))
            if p[2] < st.get("cut", -9) - .010 * math.cos(rad(az)) + .006 * math.sin(ph): break       # 단발: 앞이 뒤보다 조금 길게 자른 선
        C.append(dict(P=np.array(P), layer=layer, az=az))
    return C
def cards(hd, st, seed=1):
    """덩어리마다 휜 카드 두 장(겉, 속). UV: x = 그림 띠(0~5), y = 1 뿌리 → 0 끝. 색: R 뿌리→끝, G 덩어리마다 다른 수, B 층."""
    g = np.random.default_rng(seed + 9); P, F, U, K, n = [], [], [], [], 0
    for c in strands(hd, st, seed):
        X = c["P"]; X = X[np.linspace(0, len(X) - 1, min(len(X), 16 if st["wave"][0] > .005 else 10 if st["L"][1] > .1 else 5)).round().astype(int)]; m = len(X); T = unit(np.gradient(X, axis=0)); O = unit(X / hd.r ** 2); O[X[:, 2] < -.05] = unit(X[X[:, 2] < -.05] * A_(1, 1, 0) + 1e-9); S = unit(np.cross(T, O)); N = unit(np.cross(S, T)); t = np.linspace(0, 1, m); W = st["w"] * g.uniform(.75, 1.25) * np.clip(.55 + 2.2 * t, 0, 1) * np.clip((1.04 - t) * 3.2, .12, 1) ** .6; idn = g.random()
        for j in range(2):
            o = g.integers(0, 6); tw = g.normal(0, .25) + j * .5; s_ = S * math.cos(tw) + N * math.sin(tw); w = W * (1, .8)[j]; ns = (-.5, 0, .5)
            for q in ns: P.append(X + s_ * (q * w)[:, None] + N * ((.18 if q == 0 else 0) * w - j * .003)[:, None]); U.append(np.stack([np.full(m, (o + .5 + q * .94) / 6), 1 - t], 1)); K.append(np.stack([t, np.full(m, idn), np.full(m, min(1, c["layer"]))], 1))
            for q in range(2): i = np.arange(m - 1); F.append(np.stack([n + q * m + i, n + (q + 1) * m + i, n + (q + 1) * m + i + 1, n + q * m + i + 1], 1))
            n += 3 * m
    return np.concatenate(P), np.concatenate(F), np.concatenate(U), np.concatenate(K)
def cap(hd, na=72, ne=16):
    """머리카락 밑의 두피 껍질. 가장자리로 갈수록 K가 0(투명)이라 이마 선이 부드럽다."""
    az = np.linspace(-180, 180, na + 1); P, K = [], []
    for j in range(ne + 1): t = j / ne; el = hairline(az) * (1 - t) + 89.5 * t; p = hd.surf(az, el); P.append(p + unit(p / hd.r ** 2) * .0015); K.append(np.full(na + 1, min(1, t * 5)))
    i, j = np.meshgrid(np.arange(na), np.arange(ne)); q = (j * (na + 1) + i).ravel(); return np.concatenate(P), np.stack([q, q + 1, q + na + 2, q + na + 1], 1), np.concatenate(K)
def atlas(n=1024, seed=3):
    """머리카락 띠 6칸(RGBA). RGB = 가닥 밝기(색은 재질에서 곱한다), A = 가닥 모양. 뿌리는 차 있고 끝에서 갈라진다."""
    g = np.random.default_rng(seed); w = n // 6; A = np.zeros((n, w * 6)); C = np.full((n, w * 6), .35); y = np.linspace(0, 1, n)                 # y 0 = 뿌리(위)
    for b in range(6):
        for i in range(150 - b * 12):
            x0 = g.normal(.5, .24); end = g.uniform(.62, 1.) if b < 4 else g.uniform(.45, 1.); x = (.5 + (x0 - .5) * (1 - .45 * y ** 2) + g.normal(0, .02) * np.sin(y * g.uniform(3, 9) + g.uniform(0, 6)) * y) * w; r = g.uniform(1.0, 2.4) * np.clip((end - y) * 9, 0, 1) ** .5; v = g.uniform(.45, 1.)
            for d in range(-3, 4):
                q = np.round(x + d).astype(int); a = np.clip(r - abs(q - x) + .5, 0, 1) * (y < end); ok = (q > 2) & (q < w - 3); r_, c_ = np.nonzero(ok)[0], q[ok] + b * w; a = a[ok]; C[r_, c_] = C[r_, c_] * (1 - a) + v * a; A[r_, c_] = np.maximum(A[r_, c_], a)
    return np.dstack([C, C, C, A])

# ====================================================== 코 호흡관 ======================================================
def cannula(hd):
    """코 호흡관: 콧구멍 앞 작은 받침에서 두 볼을 지나 귀 위로 넘어가 머리 받침 뒤로 간다. 입과 턱, 눈은 비운다. [(이름, 점들, 반지름, 재질)]"""
    on = lambda az, el, o: (lambda p: p + unit(p / hd.r ** 2) * o)(hd.surf(az, el)); L = [("prong_bar", [on(a, -19, .012) for a in (-9, 0, 9)], .0030, "tape")]
    for s in (-1, 1): L += [("prong", [on(s * 4, -19, .012), on(s * 4, -15.5, .010)], .0022, "tape"), ("line", [on(s * a, e, o) for a, e, o in ((9, -19, .012), (28, -17, .004), (52, -9, .003), (76, 2, .004), (92, 9, .006), (108, 4, .008), (124, -12, .008), (138, -26, .010))], .0024, "tape"), ("cheek_pad", [on(s * 47, -11, .001), on(s * 57, -7, .001)], .0060, "skin_tape")]
    return L + [("temple_sensor", [on(-66, 20, .001), on(-66, 20, .004)], .0085, "tape")]

# ====================================================== 장치 안 자세와 여유 ======================================================
BACK, SIDE, CROWN, FLOOR = .17, .385, 2.115, .46                                                # 등받이 앞면, 옆 등, 머리끝, 바닥판 윗면
def front(x): return -.12 - .24 * math.sqrt(max(0, 1 - (x / .41) ** 2))                        # 유리 안쪽 면
HANDS = dict(Crew_A=("far", "belly"), Crew_B=("belly", "belly2"), Crew_C=("far", "far"), Crew_D=("belly", "chest"))   # 지금 네 사람의 손 자리를 그대로 (왼손, 오른손)
def pose(name):
    c = CREW[name]; H = c["h"]; g = {k: v / 100 for k, v in c["girth"].items()}; f = c["sex"] == "F"; suit = .010; rr = lambda q: g[q] / 2 / math.pi + suit / 2
    def ell(q, k): b = g[q] / (2 * math.pi) / math.sqrt((1 + k * k) / 2); return b * k + suit / 2, b + suit / 2                  # (반너비, 반두께)
    ch, wa, hi = ell("chest", 1.38), ell("waist", 1.32), ell("hip", 1.42); hip_z = CROWN - .474 * H; leg = .491 * H; foot = .039 * H; cosv = (hip_z - FLOOR - foot) / leg; th = math.degrees(math.acos(min(cosv, math.cos(rad(10))))); board = hip_z - leg * math.cos(rad(th)) - foot
    y0 = BACK - hi[1] + .015; J = {}; J["hip"] = A_(0, y0, hip_z); J["waist"] = A_(0, BACK - wa[1] - .02, hip_z + .105 * H); J["chest"] = A_(0, BACK - ch[1] + .01, hip_z + .235 * H); J["neck"] = A_(0, BACK - ch[1] + .005, hip_z + .325 * H); J["head"] = A_(0, BACK - .125, CROWN - .118)
    B = [("torso", J["hip"], J["waist"], hi, wa), ("torso", J["waist"], J["chest"], wa, ch), ("neck", J["neck"], J["head"] + A_(0, .02, -.06), (rr("neck"),) * 2, (rr("neck"),) * 2)]
    for s, q, hand in ((1, "L", HANDS[name][0]), (-1, "R", HANDS[name][1])):
        h = J["hip"] + A_(s * .052 * H, 0, 0); k = h + A_(s * .012, -math.sin(rad(th)), -math.cos(rad(th))) * .245 * H; a = k + A_(0, math.sin(rad(th)), -math.cos(rad(th))) * .246 * H; sh = A_(s * (g["shoulder"] / 2 - g["arm"] / 6.283 - .002), J["chest"][1], hip_z + .288 * H); u, l = .172 * H, .150 * H
        w = dict(far=A_(s * (.052 * H + rr("thigh") + .035), J["hip"][1] - .06, hip_z - .03 * H), belly=A_(s * .045, J["waist"][1] - wa[1] - .035, hip_z + .085 * H), belly2=A_(s * .040, J["waist"][1] - wa[1] - .060, hip_z + .115 * H), chest=A_(s * .045, J["chest"][1] - ch[1] - .035, hip_z + .185 * H))[hand]
        d = w - sh; D = min(np.linalg.norm(d), (u + l) * .995); n = unit(d); w = sh + n * D; po = A_(s * .75, .35, -.45); po = unit(po - n * (po @ n)); x = (u * u - l * l + D * D) / 2 / D; e = sh + n * x + po * math.sqrt(max(0, u * u - x * x)); J.update({"hip" + q: h, "knee" + q: k, "ankle" + q: a, "sh" + q: sh, "elbow" + q: e, "wrist" + q: w}); R = lambda v: (v, v)
        B += [("thigh", h, k, R(rr("thigh")), R(rr("thigh") * .70)), ("calf", k, a, R(rr("calf")), R(rr("calf") * .62)), ("upper", sh, e, R(rr("arm")), R(rr("arm") * .82)), ("fore", e, w, R(rr("arm") * .88), R(rr("arm") * .58)), ("foot", a, a + A_(s * .01, -.135, -foot + .03), R(.036), R(.030))]
    return dict(J=J, bones=B, flex=th, board=board)
def clearance(ps):
    """몸 겉면에서 유리·옆면·등받이까지의 가장 짧은 거리(cm). 등은 쿠션이라 -2까지는 눌린 것으로 본다."""
    m = dict(유리=(9, ""), 옆=(9, ""), 등=(9, ""))
    for n, a, b, r0, r1 in ps["bones"]:
        for t in np.linspace(0, 1, 15):
            p = a + (b - a) * t; rx, ry = r0[0] + (r1[0] - r0[0]) * t, r0[1] + (r1[1] - r0[1]) * t
            for an in np.linspace(0, 6.283, 36, endpoint=False):
                x, y = p[0] + rx * math.cos(an), p[1] + ry * math.sin(an)
                for k, d in (("유리", y - front(x) if abs(x) < .41 else -1), ("옆", SIDE - abs(x)), ("등", BACK - y)):
                    if d < m[k][0]: m[k] = (d, n)
    return {k: (round(v[0] * 100, 1), v[1]) for k, v in m.items()}

# ====================================================== 동면복 ======================================================
PAL = dict(suit=(96, 108, 108), side=(54, 62, 64), rib=(38, 42, 44), pad=(70, 78, 70), web=(48, 46, 40), metal=(120, 122, 120))
def ring(ps, i, t, n=40, off=.004):
    """몸 조각 i의 t 자리를 두른 닫힌 선."""
    _, a, b, r0, r1 = ps["bones"][i]; p = a + (b - a) * t; d = unit(b - a); x = unit(np.cross(d, A_(0, 1, 0))); y = np.cross(d, x); an = np.linspace(0, 2 * math.pi, n, endpoint=False)[:, None]; rx, ry = [r0[k] + (r1[k] - r0[k]) * t + off for k in (0, 1)]; return p + x * np.cos(an) * rx + y * np.sin(an) * ry
def along(ps, i, ang, t0=0., t1=1., n=12, off=.004):
    """몸 조각 i를 따라가는 선. ang 0 = 앞(-Y), + = 그 사람의 왼쪽."""
    _, a, b, r0, r1 = ps["bones"][i]; t = np.linspace(t0, t1, n)[:, None]; r0, r1 = np.array(r0), np.array(r1); r = r0 + (r1 - r0) * t + off; return a + (b - a) * t + np.stack([np.sin(rad(ang)) * r[:, 0], -np.cos(rad(ang)) * r[:, 1], 0 * r[:, 0]], 1)
def suit(name):
    """동면복의 줄. [(이름, 점들, 너비 m, 두께 m, 재질, 닫힘)]. 실제 몸이 오면 점을 겉면에 붙인다(people_kit.hug/around). 몸에 맞되 가슴·엉덩이를 강조하는 선은 넣지 않는다."""
    c, ps = CREW[name], pose(name); m = c["sex"] == "M"; J = ps["J"]; k = 1.25 if m else 1.; L = []; add = lambda *a, closed=False: L.append((*a, closed))
    neck = J["neck"] + A_(0, 0, .0); r = c["girth"]["neck"] / 628 + .012; an = np.linspace(0, 2 * math.pi, 32, endpoint=False); add("목 고리", np.stack([neck[0] + r * 1.12 * np.cos(an), neck[1] + r * np.sin(an), neck[2] - .012 * np.sin(an) * -1], 1), .026, .010, "metal", closed=True)          # 낮은 고리: 턱과 목선이 보인다
    add("앞 여밈", np.concatenate([along(ps, 1, 8, 1, 0), along(ps, 0, 8, .9, .1)]), .018, .004, "rib")
    for s in (-1, 1):
        add("옆 판", np.concatenate([along(ps, 1, s * 82, .95, 0), along(ps, 0, s * 82, .9, 0)]), .070, .002, "side"); add("하네스", np.concatenate([[J["neck"] + A_(s * .085, .06, -.01), J["neck"] + A_(s * .085, -.01, .0)], along(ps, 1, s * 40, 1, .1), along(ps, 0, s * 46, 1, .3)]), .034 * k, .004, "web"); add("직업 색 표시", along(ps, 1, s * 34, .98, .90, 3, .008), .022, .003, "tab")
    for z, w in ((.92, .036), (.05, .040)): add("몸통 띠", ring(ps, 1, z), w * k, .005, "web", closed=True)
    for i, (n, a, b, r0, r1) in enumerate(ps["bones"]):
        if n == "thigh": add("허벅지 냉각 줄", along(ps, i, 14, .12, .80), .006, .004, "rib"); add("허벅지 냉각 줄", along(ps, i, -14, .12, .80), .006, .004, "rib"); add("허벅지 띠", ring(ps, i, .30), .030, .004, "web", closed=True); add("무릎 덧댐", along(ps, i, 0, .88, 1.0, 4, .002), .085 * k, .008, "pad")
        if n == "calf": add("종아리 줄", along(ps, i, 0, .15, .85), .006, .004, "rib"); add("발목 고리", ring(ps, i, .95), .022, .006, "rib", closed=True)
        if n == "upper": add("어깨 덧댐", ring(ps, i, .12, off=.007), .075 * k, .008, "pad", closed=True); add("팔 이음", ring(ps, i, .92), .020, .004, "rib", closed=True)
        if n == "fore": add("손목 고리", ring(ps, i, .96), .024, .006, "rib", closed=True)
    return L

# ====================================================== 확인 ======================================================
def main(out):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection; from PIL import Image
    os.makedirs(out, exist_ok=True); at = atlas(); Image.fromarray((at * 255).astype(np.uint8), "RGBA").save(f"{out}/hair_atlas.png"); fig = plt.figure(figsize=(20, 21), dpi=100); az = np.linspace(-180, 180, 49); el = np.linspace(-89, 89, 25); lit = lambda n: .55 + .45 * np.clip(n @ unit(A_(-.4, -.8, .6)), 0, 1)
    for i, (n, c) in enumerate(CREW.items()):
        hd = Head(c); st = STYLE[c["hair"]["style"]]; P, F, U, K = cards(hd, st, i + 1); ca = cap(hd); ps = pose(n); print(n, "머리카락 삼각형", len(F) * 2, "두피", len(ca[1]) * 2, "무릎 굽힘(도)", round(ps["flex"], 1), "발판 높이(m)", round(ps["board"], 3), "여유(cm)", clearance(ps), "NaN" if np.isnan(P).any() else "")
        E, A = np.meshgrid(el, az, indexing="ij"); G = hd.surf(A, E); q = lambda a: np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], 2).reshape(-1, 4, 3); hf = q(G); hn = unit(hf.mean(1) / hd.r ** 2); sk = np.array(c["skin"]) / 255; co, ti = np.array(c["hair"]["color"]) / 255, np.array(c["hair"]["tip"]) / 255; X = P[F]; t = K[F].mean(1); fn = unit(np.cross(X[:, 1] - X[:, 0], X[:, 3] - X[:, 0])); fn *= np.sign((fn * X.mean(1)).sum(1))[:, None]; hc = (co + (ti - co) * t[:, :1]) * (1.1 + .9 * t[:, 1:2]) * lit(fn)[:, None] ** 1.5
        for j, (a, e) in enumerate(((-90, 4), (-50, 8), (180, 4))):
            ax = fig.add_subplot(4, 5, i * 5 + j + 1, projection="3d"); W = [np.concatenate([hf, X, ca[0][ca[1]]]), np.concatenate([sk * lit(hn)[:, None], hc.clip(0, 1), np.tile(co, (len(ca[1]), 1))])]; ax.add_collection3d(Poly3DCollection(W[0], facecolors=W[1], edgecolors="none"))
            for _, L, r, _m in cannula(hd): L = np.array(L); ax.plot(*(L * 1.02).T, color="#dfe8e4", lw=r * 900, zorder=10) if j < 2 else None
            ax.set_xlim(-.2, .2); ax.set_ylim(-.2, .2); ax.set_zlim(-.32, .16); ax.set_box_aspect((.4, .4, .48), zoom=1.5); ax.view_init(e, a); ax.axis("off")
        ax_ = fig.add_subplot(4, 5, i * 5 + 4); ay_ = fig.add_subplot(4, 5, i * 5 + 5)
        for ax, d in ((ax_, 0), (ay_, 1)):
            for bn, a, b, r0, r1 in ps["bones"]:
                for t in np.linspace(0, 1, 26): p = a + (b - a) * t; r = r0[d] + (r1[d] - r0[d]) * t; ax.add_patch(plt.Circle((p[d], p[2]), r, color="#6f7e80", lw=0))
            ax.add_patch(matplotlib.patches.Ellipse((ps["J"]["head"][d], ps["J"]["head"][2]), .156 if d == 0 else .196, .236, color=sk))
            for sn, L, w, th, mt, cl in suit(n): L = np.asarray(L); L = np.vstack([L, L[:1]]) if cl else L; fr = np.where(L[:, 1:2] <= np.median(L[:, 1]) + .01, 1, np.nan) if cl and d == 0 else 1; L = L * fr; ax.plot(L[:, d], L[:, 2], color=np.array(PAL.get(mt, c["tab"])) / 255, lw=max(1, w * 180), solid_capstyle="butt")
            z = [.44, 2.14]; [ax.plot([v, v], z, color="#5fc0d0", lw=2) for v in ((-.385, .385) if d == 0 else (front(0), BACK))]; ax.plot([-.36, .36], [ps["board"]] * 2, color="k", lw=3); ax.set_aspect("equal"); ax.set_xlim(-.45, .45); ax.set_ylim(.38, 2.2); ax.axis("off")
        ax_.set_title(f"{n}  {c['h']:.2f} m  {c['hair']['style']}")
    fig.subplots_adjust(0, 0, 1, .97, .01, .03); fig.savefig(f"{out}/design.png"); im = Image.open(f"{out}/design.png").convert("RGB"); im.save(f"{out}/design.jpg", quality=88); os.remove(f"{out}/design.png")
if __name__ == "__main__": main(sys.argv[1])
