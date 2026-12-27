# make_region.py가 끝에서 불러 쓴다: 추락 현장의 물건 자리표 site.json(그리고 잔돌은 rocks.bin에 더한다).
# 자리: x, z(지역 좌표), y = 땅에서 올린 높이(음수면 묻힘), q = Unity 회전(x, y, z, w), s = 크기
Rg = np.random.default_rng(77); B0 = np.array([bx, by]); RT = np.array([CD[1], -CD[0]]); HS = ni.gaussian_filter(H, 1.0)
def spot(t, v): return B0 - CD * t + RT * (v + float(drift(np.array(t))))
def hgt(p): return float(at(H, p)[0])
def nrm(p, e=1.2):
    gx = (at(HS, p + [e, 0])[0] - at(HS, p - [e, 0])[0]) / (2 * e); gz = (at(HS, p + [0, e])[0] - at(HS, p - [0, e])[0]) / (2 * e); n = np.array([-gx, 1, -gz]); return n / np.linalg.norm(n)
def qmul(a, b): ax, ay, az, aw = a; x, y, z, w = b; return np.array([aw * x + ax * w + ay * z - az * y, aw * y - ax * z + ay * w + az * x, aw * z + ax * y - ay * x + az * w, aw * w - ax * x - ay * y - az * z])
def qaxis(ax, deg): a = np.radians(deg) / 2; ax = np.array(ax, float); ax /= np.linalg.norm(ax) + 1e-9; return np.r_[ax * np.sin(a), np.cos(a)]
def qup(n): c = np.cross([0, 1, 0], n); return qaxis(c, np.degrees(np.arctan2(np.linalg.norm(c), n[1]))) if np.linalg.norm(c) > 1e-5 else np.array([0, 0, 0, 1.0])
YAW = float(np.degrees(np.arctan2(CD[0], CD[1])))                                   # 미끄러진 방향의 Unity yaw
items = []
def put(kind, name, p, yaw=0, lean=1.0, pitch=0, roll=0, s=1.0, y=0.0, tag=""):
    n = nrm(p) * lean + np.array([0, 1 - lean, 0]); q = qmul(qup(n / np.linalg.norm(n)), qmul(qaxis([0, 1, 0], yaw), qmul(qaxis([1, 0, 0], pitch), qaxis([0, 0, 1], roll)))); items.append(dict(kind=kind, name=name, x=round(float(p[0]), 3), z=round(float(p[1]), 3), y=round(float(y), 3), q=[round(float(k), 5) for k in q], s=round(float(s), 3), tag=tag))
U = Rg.uniform
ok_way = lambda p: float(at(ways, p)[0]) < .05
# 1) 바위: 바위 턱에 큰 바위, 부딪힌 자리에 쪼개진 바위, 고랑에는 끌려온 바위
for u, v, name, yw, s, y in ((60, -48, "Rock_LargeB", 80, 1.6, -.9), (62, 45, "Rock_LargeA", 200, 1.5, -.9)): put("rock", name, spot(-u, v), YAW + 180 + yw, .4, 0, U(-6, 6), s, y)
for u, v, k, s in ((47.5, -7, 0, 1.5), (50, 4, 1, 1.8), (46, 11, 2, 1.25), (52, -16, 3, 1.35), (49, 20, 0, 1.0), (44, -14.5, 2, .9), (43, 16, 3, .8)): put("split", f"Crash_Split{'ABCD'[k]}", spot(-u, v), U(0, 360), .7, U(-14, 14), U(-14, 14), s, -.4 * s)
for t, v, name, s in ((212, 21, "Rock_LargeB", .55), (164, -21, "Rock_LargeA", .62), (118, 22, "Rock_LargeC", .6), (71, -23, "Rock_LargeB", .7), (238, -12, "Rock_LargeC", .5), (271, 14, "Rock_LargeA", .5)): put("rock", name, spot(t, v), U(0, 360), .8, U(-20, 20), U(-20, 20), s, -.35)
# 램프 앞(배 왼쪽): 흙둑에 밀려 올라온 반석 조각. 매끈한 흙 언덕이 아니라 층지고 모난 바위가 드러난다. 해를 등져 모서리만 빛난다. (u, v, 이름, 돌림, 크기, 묻힘, 기울기)
for u, v, name, yw, s, y, rl in ((-13.5, -20.5, "Rock_LargeB", 30, .62, -.8, 22), (-17.5, -22.5, "Rock_CliffA", 95, .42, -1.3, -16), (-22, -20, "Rock_LargeA", 160, .7, -.8, 28), (-27, -22, "Rock_CliffB", 70, .45, -1.4, 14), (-33, -20.5, "Rock_LargeC", 250, .75, -.8, -20),
    (10.5, -19.5, "Rock_LargeA", 300, .6, -.7, -24), (12.5, -28.5, "Rock_CliffB", 110, .40, -1.2, 18), (18.5, -19.5, "Rock_LargeB", 200, .72, -.8, -18), (21, -22, "Rock_CliffA", 80, .44, -1.4, 12), (27, -20.5, "Rock_LargeC", 10, .7, -.8, 25),
    (-7.2, -17.2, "Rock_LargeC", 40, .24, -.2, 10)): put("rock", name, spot(-u, v), YAW + yw, .5, U(-10, 10), rl, s, y, "ramp")
extra = []; pebble2 = []
def pebble(p, s): extra.append([p[0], p[1], s, U(0, 360)])
for _ in range(520):                                                                # 둑 바깥 비탈과 둑마루에 튀어나온 돌
    t = U(36, SLIDE - 6); sg = Rg.choice([-1, 1]); p = spot(t, sg * (20.5 + Rg.normal() * 2.2 + Rg.exponential(3.2)));  s = float(np.clip(Rg.lognormal(-1.15, .6), .12, 1.25))
    if ok_way(p): pebble(p, s)
for _ in range(130): p = spot(U(50, SLIDE - 10), Rg.normal() * 5.5); s = float(np.clip(Rg.lognormal(-1.5, .5), .1, .6)); pebble(p, s) if ok_way(p) else None
for _ in range(200): r = 14 + Rg.exponential(17); a = Rg.normal() * .75 + (0 if U(0, 1) < .6 else Rg.choice([-1, 1]) * 1.45); pebble(spot(HIT - r * 1.25 * np.cos(a), r * np.sin(a)), float(np.clip(Rg.lognormal(-1.1, .65), .12, 1.5)))      # 첫 충돌에서 앞쪽과 옆으로 튄 돌
for _ in range(170):                                                                 # 바위 턱에서 무너진 돌과 흙더미 속 돌
    u = U(37, 58); v = Rg.normal() * 17; p = spot(-u, v)
    if ok_way(p): pebble(p, float(np.clip(Rg.lognormal(-.75, .6), .15, 1.7)))
for _ in range(75):                                                                 # 둘레 땅: 큰 돌 하나에 작은 돌이 모인 무리
    c = B0 + np.array([U(-100, 190), U(-95, 120)]); m_ = float(np.clip(Rg.lognormal(-.35, .5), .4, 2.4))
    for j in range(int(Rg.integers(5, 16))):
        q = c + Rg.normal(size=2) * (.2 if j == 0 else 1.5 + 1.3 * m_)
        if ok_way(q) and float(at(DP, q)[0]) > 5 and abs(np.dot(q - B0, RT)) > 21 and np.hypot(*(q - np.array(S["hab"]))) > 17: pebble(q, m_ if j == 0 else m_ * U(.12, .5))
for u0, n_ in ((-15, 46), (-24, 40), (-32, 24), (7, 36), (14, 40), (23, 34)):                 # 그 바위 밑으로 무너져 내린 돌 비탈
    for _ in range(n_):
        p = spot(-(u0 + Rg.normal() * 3.2), -20.5 + Rg.choice([-1, 1]) * abs(Rg.normal()) * 3.6)
        if ok_way(p): pebble(p, float(np.clip(Rg.lognormal(-1.35, .65), .1, .95)))
for _ in range(150):                                                                 # 배가 돌며 긁은 자국 바깥 둔덕에 밀려난 돌
    k_ = int(Rg.integers(6, int(len(sweep) * .8))); c_ = sweep[k_]; t_ = sweep[min(k_ + 1, len(sweep) - 1)] - sweep[k_ - 1]; o_ = np.array([t_[1], -t_[0]]) / np.hypot(*t_); o_ = o_ * (1 if o_[1] < 0 else -1); q_ = c_ + o_ * (3.6 + Rg.exponential(1.7)); p = B0 + CD * q_[0] + RT * q_[1]
    if ok_way(p) and np.hypot(*(p - np.array(S["hab"]))) > 11: pebble(p, float(np.clip(Rg.lognormal(-1.5, .6), .08, .7)))
for _n, _t in enumerate(tracks):                                                     # 램프 앞 긁힌 줄: 튄 돌이 줄 양옆에 모이고 끝에는 그 줄을 판 조각이 박혀 있다. 배에서 멀수록 드물다
    _c = resample(_t, .5); _L = len(_c)
    for _ in range((95, 60, 95, 55)[_n]):
        k_ = int(min(_L - 2, (U(0, 1) ** 1.35) * _L)); d_ = _c[min(k_ + 1, _L - 1)] - _c[max(k_ - 1, 0)]; o_ = np.array([-d_[1], d_[0]]) / (np.hypot(*d_) + 1e-6); q_ = _c[k_] + o_ * Rg.choice([-1, 1]) * (1.7 + Rg.exponential(.95)); p = B0 + CD * q_[0] + RT * q_[1]
        if abs(q_[0] + 3) > 4.6 and np.hypot(*(p - np.array(S["hab"]))) > 13: pebble(p, float(np.clip(Rg.lognormal(-1.45, .7), .08, .95)))
CRATE = [(4.5, -29), (-13, -30), (14, -24)]                                          # 지역 담당이 놓는 짐 상자(u, v)
def busy(p):
    """차가 도는 자리와 짐 상자 둘레인가"""
    u_, v_ = float(np.dot(np.asarray(p) - B0, CD)), float(np.dot(np.asarray(p) - B0, RT)); return (-12 < u_ < 6.5 and -28 < v_ < -14) or any(np.hypot(u_ - a, v_ - b) < 3.6 for a, b in CRATE)
extra = [e_ for e_ in extra if e_[2] < .2 or not busy(e_[:2])]; extra = np.array(extra); clear = pick(np.maximum(dug, ways), rocks[:, :2]) < .3; rocks = np.concatenate([rocks[clear], extra]); rocks.astype("<f4").tofile(f"{out}/rocks.bin")
# 2) 배에서 떨어진 것. 앞(배 쪽)으로 갈수록 크고 많다. 큰 외판은 흙에 비스듬히 박혔다
for t, v, k, yw, pt, rl, s, y in ((17.5, -36.5, "A", 95, 72, 16, 1.05, -.7), (236, 25, "A", 30, 52, 8, .85, -.7), (205, -27, "B", 200, 38, -12, .8, -.5), (130, 30, "C", 80, 60, 10, .9, -.8), (96, -31, "A", 150, 46, -14, 1.1, -.9), (62, 24.5, "B", 20, 64, 6, 1.15, -1.0), (54, -21.5, "D", -30, 40, 18, 1.0, -.7), (176, 8, "D", 10, 14, 4, .8, -.25), (HIT - 34, -18, "C", 60, 30, 10, .7, -.4), (-30, 27, "D", 110, 34, 12, .95, -.6), (24, -27, "C", 250, 55, -8, 1.0, -.8), (148, -12, "B", 330, 10, 5, .6, -.2)): put("plate", f"Crash_Plate{k}", spot(t, v), YAW + yw, .5, pt, rl, s, y)
for _n, _t in enumerate(tracks):                                                     # 줄을 따라 떨어진 외판 부스러기: 배 곁은 크고 멀수록 작다. 넷에서 다섯씩 띄엄띄엄 모인다
    _c = resample(_t, .5); _L = len(_c)
    for g_ in (.12, .38, .66, .93)[:4 if _n % 2 == 0 else 2]:
        for j_ in range(int(Rg.integers(2, 5))):
            q_ = _c[int(min(_L - 1, g_ * _L))] + Rg.normal(size=2) * (.5 if j_ == 0 else 1.7); p = B0 + CD * q_[0] + RT * q_[1]; s_ = (.42 if j_ == 0 else U(.10, .24)) * (1.15 - .5 * g_)
            if abs(q_[0] + 3) > 4.8 and np.hypot(*(p - np.array(S["hab"]))) > 13: put("plate", "Crash_Plate" + "ABCD"[int(Rg.integers(4))], p, U(0, 360), .8, U(8, 40), U(-18, 18), s_, -.22 * s_)
# 꼬리 뒤 끌린 흙: 둑마루에 큰 흙덩이와 바위, 비스듬히 박힌 찢긴 외판. 엔진 가까이에 크고 많다
for _ in range(34):
    u_ = -29 - 34 * U(0, 1) ** 1.5; sg = Rg.choice([-1, 1]); p = B0 + CD * u_ + RT * (sg * (10.4 + Rg.normal() * 1.5) if U(0, 1) < .72 else Rg.normal() * 6)
    if ok_way(p) and u_ < -31.5: h_ = float(np.clip(Rg.lognormal(-.15, .5), .4, 2.1)); put("heap", "Crash_Heap" + "ABC"[int(Rg.integers(3))], p, U(0, 360), .8, U(-9, 9), U(-9, 9), h_, -.22 * h_)
for _ in range(110):
    u_ = -30 - 36 * U(0, 1) ** 1.4; p = B0 + CD * u_ + RT * (Rg.choice([-1, 1]) * (10.6 + Rg.normal() * 2.0) if U(0, 1) < .7 else Rg.normal() * 7)
    if ok_way(p): pebble2.append([p[0], p[1], float(np.clip(Rg.lognormal(-1.1, .7), .1, 1.3)), U(0, 360)])
for u_, v_, k, yw, pt, rl, s_ in ((-34.5, -10.6, "A", 75, 58, 14, 1.05), (-41, 12.0, "C", 100, 62, -10, .8), (-33.5, 9.6, "B", 20, 30, 24, .6), (-56, -10.8, "D", 60, 50, 10, .6)): put("plate", f"Crash_Plate{k}", B0 + CD * u_ + RT * v_, YAW + yw, .7, pt, rl, s_, -.75 * s_)
# 가까운 절벽: 비탈에 층진 바위 모형을 박고 밑동에 떨어진 돌을 쌓는다
_ys, _xs = np.nonzero((crag > .5) & (sd > 38) & (np.hypot(X - bx, Y - by) < 260) & (np.hypot(X - bx, Y - by) > 60)); _taken = []
for k_ in Rg.permutation(len(_ys))[:4000]:
    p = np.array([X[_ys[k_], _xs[k_]], Y[_ys[k_], _xs[k_]]])
    if len(_taken) >= 46 or not ok_way(p) or any(np.hypot(*(p - q)) < 13 for q in _taken): continue
    _taken.append(p); s_ = U(.55, 1.25); put("rock", "Rock_Cliff" + "AB"[int(Rg.integers(2))], p, U(0, 360), .35, U(-7, 7), U(-7, 7), s_, -1.9 * s_)
    g_ = np.array([at(HS, p + [2, 0])[0] - at(HS, p - [2, 0])[0], at(HS, p + [0, 2])[0] - at(HS, p - [0, 2])[0]]); g_ = -g_ / (np.hypot(*g_) + 1e-6); q = p.copy()
    for _ in range(40):                                                              # 비탈을 따라 내려가 완만해지는 곳이 밑동
        if float(at(sd, q)[0]) < 25: break
        q = q + g_ * 1.5
    for _ in range(int(Rg.integers(5, 13))):
        w_ = q + np.array([-g_[1], g_[0]]) * Rg.normal() * 5 + g_ * abs(Rg.normal()) * 3.5
        if ok_way(w_) and float(at(DP, w_)[0]) > 4: pebble2.append([w_[0], w_[1], float(np.clip(Rg.lognormal(-.35, .65), .2, 2.6)), U(0, 360)])
_ys, _xs = np.nonzero((np.hypot(X - 655, Y - 705) < 125) & (sd > 23) & (_drt > 7) & (_drt < 75) & (np.hypot(X - bx, Y - by) > 170)); _n1 = 0      # 골짜기 어귀의 둥근 둔덕: 흙 밖으로 드러난 바위 등
for k_ in Rg.permutation(len(_ys))[:4000]:
    p = np.array([X[_ys[k_], _xs[k_]], Y[_ys[k_], _xs[k_]]])
    if _n1 >= 20: break
    if not ok_way(p) or any(np.hypot(*(p - q)) < 11 for q in _taken): continue
    _taken.append(p); _n1 += 1; s_ = U(.55, 1.15); put("rock", ("Rock_CliffA", "Rock_CliffB", "Rock_LargeB")[int(Rg.integers(3))], p, U(0, 360), .45, U(-9, 9), U(-9, 9), s_, -1.5 * s_)
    for _ in range(int(Rg.integers(6, 13))):
        w_ = p + Rg.normal(size=2) * 4.5
        if ok_way(w_): pebble2.append([w_[0], w_[1], float(np.clip(Rg.lognormal(-.5, .65), .15, 2.2)), U(0, 360)])
n0_ = len(_taken); _ys, _xs = np.nonzero((near_rt > .5) & (sd > 33) & (crag > .4) & (_drt > 14) & (_drt < 190))      # 개척선 길에서 보이는 언덕: 큰 바위 턱과 그 밑의 돌
for k_ in Rg.permutation(len(_ys))[:6000]:
    p = np.array([X[_ys[k_], _xs[k_]], Y[_ys[k_], _xs[k_]]])
    if len(_taken) >= n0_ + 58: break
    if not ok_way(p) or any(np.hypot(*(p - q)) < 17 for q in _taken): continue
    _taken.append(p); s_ = U(.8, 1.75); put("rock", "Rock_Cliff" + "AB"[int(Rg.integers(2))], p, U(0, 360), .35, U(-7, 7), U(-7, 7), s_, -2.0 * s_)
    g_ = np.array([at(HS, p + [2, 0])[0] - at(HS, p - [2, 0])[0], at(HS, p + [0, 2])[0] - at(HS, p - [0, 2])[0]]); g_ = -g_ / (np.hypot(*g_) + 1e-6); q = p.copy()
    for _ in range(40):
        if float(at(sd, q)[0]) < 25: break
        q = q + g_ * 1.5
    for _ in range(int(Rg.integers(5, 12))):
        w_ = q + np.array([-g_[1], g_[0]]) * Rg.normal() * 5 + g_ * abs(Rg.normal()) * 3.5
        if ok_way(w_) and float(at(DP, w_)[0]) > 4: pebble2.append([w_[0], w_[1], float(np.clip(Rg.lognormal(-.2, .65), .25, 3.0)), U(0, 360)])
log("절벽 바위", len(_taken), "밑동과 꼬리의 돌", len(pebble2)); rocks = np.concatenate([rocks, np.array(pebble2)]); rocks.astype("<f4").tofile(f"{out}/rocks.bin")
names = ["HullA", "HullB", "FrameB", "HullC", "Cowl", "FrameA", "Door", "Pipes", "HullC", "Pipes", "Console", "Pipes"]      # 배 가까이는 큰 것, 뒤로 갈수록 부스러기
for i in range(14):
    t = 38 + (HIT - 46) * ((i + U(.1, .9)) / 14) ** 1.3; sg = 1 if i % 2 else -1; p = spot(t, sg * (U(17, 23) if U(0, 1) < .6 else U(24, 40)))
    if not ok_way(p) or np.hypot(*(p - np.array(S["hab"]))) < 17: continue
    put("wreck", "Wreck_" + names[i % len(names)], p, U(0, 360), .9, U(-26, 26), U(-26, 26), 1, -U(.12, .45))
for t, v, name, yw in ((8, 27, "Wreck_FrameB", 40), (-14, -25, "Wreck_HullA", 120), (-38, 24, "Wreck_Pipes", 10), (28, 25, "Wreck_Cowl", 200)): put("wreck", name, spot(t, v), yw, .9, U(-15, 15), U(-15, 15), 1, -.3)
# 3) 쏟아진 화물
for i, (t, v) in enumerate(((44, 24), (49, 27.5), (57, 21), (66, 25), (78, 20.5), (88, 27), (41, -24), (60, -25.5), (73, -20), (52, 5), (69, -4))): p = spot(t, v); put("cargo", ("crate", "crate", "tank")[i % 3], p, U(0, 360), .9, Rg.choice([0, 0, 88, -14, 24]), U(-18, 18), 1, -U(.1, .35)) if ok_way(p) else None
for i, k in enumerate(("Sup_Fuel", "Sup_Toolbox", "Sup_CableDrum", "Sup_Water", "Sup_Parts", "Sup_Oxygen", "Sup_Battery", "Sup_CableDrum", "Sup_Parts", "Sup_Water")): p = spot(U(36, 84), Rg.choice([-1, 1]) * U(20, 29)); put("supply", k, p, U(0, 360), 1, Rg.choice([0, 80, -20]), U(-30, 30), 1, -.05) if ok_way(p) else None
# 4) 타 죽거나 꺾인 토종 식물: 미끄러진 쪽으로 눕는다
burnt = ["dead_crook", "dead_spear", "scrub_thorn", "scrub_broom", "succ_column", "dead_crook"]
def fire_lines(): t = U(74, 196); return (t, 23 + 5 * np.sin(t / 21) + Rg.normal() * 5) if t < 156 else (t, -24 - 4 * np.sin(t / 17) + Rg.normal() * 5)
for i in range(46):
    if i < 20: t, v = fire_lines()
    elif i < 34: t, v = U(30, SLIDE), Rg.choice([-1, 1]) * U(26, 46)
    else: a = U(0, 6.28); r = U(20, 44); t, v = HIT - 8 + r * np.cos(a) * 1.3, r * np.sin(a)
    p = spot(t, v); k = burnt[i % 6]; near = float(at(scorch, p)[0]) > .22 or i < 20
    if ok_way(p) and np.hypot(*(p - np.array(S["hab"]))) > 16: put("plant", k, p, YAW + U(-35, 35), .8, U(48, 84) if U(0, 1) < .62 else U(5, 25), U(-12, 12), U(.7, 1.15), -.08, "burnt" if near else "bent")
# 첫 풍경의 검은 윤곽: 램프에서 볼 때 해와 절벽 틈 둘레에 선 마른 나무와 기둥 선인장 몇 그루(방위, 거리, 이름, 크기). 나란하지 않게 거리를 흩는다
for az_, d_, k, s_ in ((-52, 64, "dead_crook", 1.15), (-49.5, 69, "succ_column", .9), (-84, 78, "succ_column", 1.25), (-90, 104, "dead_spear", 1.1), (-61, 118, "succ_column", 1.4), (-76, 138, "dead_crook", 1.4)):
    p = B0 + d_ * np.array([np.cos(np.radians(az_)), np.sin(np.radians(az_))])
    if ok_way(p) and float(at(DP, p)[0]) > 3: put("plant", k, p, U(0, 360), .3, U(-5, 5), U(-5, 5), s_, -.1, "stand")
# 연기 기둥이 오르는 잔해: 첫 풍경의 오른쪽 중간. 바람을 타고 해 쪽으로 눕는다
smoke_ = B0 + 165 * np.array([np.cos(np.radians(-82)), np.sin(np.radians(-82))])
for k, a_, r_, y_ in (("HullA", 40, 0, -.5), ("FrameB", 150, 5, -.4), ("HullC", 260, 7, -.3)): put("wreck", "Wreck_" + k, smoke_ + r_ * np.array([np.cos(a_), np.sin(a_)]), a_, .8, U(-20, 20), U(-20, 20), 1.6, y_)
_yb = float(np.degrees(np.arctan2(BOWD[0], BOWD[1]))); _side = np.array([BOWD[1], -BOWD[0]])
def on(x_, z_, a_=0, b_=0): return np.array([x_, z_], float) + BOWD * a_ + _side * b_
for q_, k, pt, s_ in ((on(484, 578, -7, -4), "dead_spear", 80, 1.25), (on(484, 578, 1, 5), "dead_crook", 74, 1.2), (on(484, 578, 13, -5.5), "succ_column", 66, 1.1), (on(484, 578, -15, 7), "dead_spear", 4, 1.2), (on(556, 622, -6, 5), "dead_crook", 78, 1.3), (on(556, 622, 20, -7), "succ_column", 70, 1.2), (on(654, 703, -9, 7), "dead_spear", 76, 1.3)): put("plant", k, q_, _yb + U(-16, 16), .8, pt, U(-8, 8), s_, -.1, "bent")
for q_, k, yw, pt, rl, s_, y_ in ((on(522, 601, 1, .5), "Cowl", 20, 14, 8, 1.3, -.4), (on(612, 655, 1.5, 0), "HullB", 10, -24, 12, 1.7, -.7), (on(612, 655, -9, 6), "Pipes", 60, 6, 0, 1.2, -.2), (on(612, 655, -26, -6.5), "Door", 130, 12, 10, 1.1, -.2), (on(654, 703, 4, 9), "FrameB", 35, -12, 10, 1.9, -.9), (on(654, 703, -5, 12), "HullA", 100, 8, 6, 1.6, -.7), (on(706, 720, 0, -9), "HullC", 200, 10, -8, 1.2, -.5)): put("wreck", "Wreck_" + k, q_, _yb + yw, .8, pt, rl, s_, y_)
for q_, k, rl in ((on(612, 655, -14, -7), "crate", 14), (on(612, 655, -6, -8.5), "crate", 88), (on(612, 655, -19, 6.5), "tank", 90), (on(654, 703, -14, -6), "crate", -20)): put("cargo", k, q_, U(0, 360), .9, U(-10, 10), rl, 1, -.2)
items[:] = [i for i in items if not (i["kind"] in ("rock", "split", "plate", "wreck", "cargo", "supply", "plant") and busy((i["x"], i["z"])))]
off_land = lambda x_, z_, r_=10.5: (np.hypot(x_ - LAND[0], z_ - LAND[1]) > r_) & (np.hypot(x_ - 796, z_ - 832) > 17)                 # 강하선이 내릴 자리와 개척선 앞머리가 앉는 자리는 비운다
items[:] = [i for i in items if off_land(i["x"], i["z"])]
# 4-2) 크기의 층과 묻힘: 물건 밑동마다 흙더미와 자갈, 둑과 추진기 줄을 따라 자갈밭, 둘레 땅에는 무리 진 자갈 (참고: 사막 활주 자국과 자갈 부채꼴)
big = [i for i in items if i["kind"] in ("rock", "split", "plate", "wreck", "cargo")]; door = lambda q: abs(np.dot(q - B0, CD) - 17.1) < 4 and 6 < np.dot(q - B0, RT) < 30
small = []
def stone(most=.5): return float(np.clip(.042 * (1 - U(0, .99)) ** (-1 / 1.5), .042, most))
def patch(q, s, k=None):
    """잔자갈 한 무리와, 하나씩 땅에 앉히는 돌 몇 개(반지름 5~45cm, 작은 것이 훨씬 많다)"""
    for _ in range(int(Rg.integers(9, 30))):
        w = q + Rg.normal(size=2) * 1.2 * s
        if not door(w): small.append([w[0], w[1], stone(), U(0, 360)])
    put("patch", "Crash_Gravel" + (k or "ABCD"[int(Rg.integers(4))]), q, U(0, 360), 1, 0, 0, min(s, 1.25), -.012)
for i in big:
    p = np.array([i["x"], i["z"]]); r = dict(rock=2.6 if "Cliff" not in i["name"] else 4.5, split=1.7, plate=1.5, wreck=.75, cargo=.6)[i["kind"]] * i["s"]
    for j in range(1 if r < 1 else 3):                                               # 밀려온 쪽(배가 가던 쪽)에 흙이 더 쌓인다
        a = np.arctan2(CD[1], CD[0]) + Rg.normal() * 1.1 if j == 0 else U(0, 6.28); q = p + r * .8 * np.array([np.cos(a), np.sin(a)])
        if not door(q) and float(at(sd, q)[0]) < 27 and float(at(sd, p)[0]) < 34: put("heap", "Crash_Heap" + "ABC"[int(Rg.integers(3))], q, U(0, 360), .9, 0, 0, h_ := float(np.clip(r * U(.55, .9), .5, 1.3 if -48 < np.dot(p - B0, CD) < -24 and abs(np.dot(p - B0, RT)) < 16 else 2.6)), -.10 * h_); patch(p + r * 1.25 * np.array([np.cos(a), np.sin(a)]), U(.8, 1.3))
for _ in range(760):
    t = 30 + (SLIDE - 30) * U(0, 1) ** 1.25; sg = Rg.choice([-1, 1]); q = spot(t, sg * (13 + Rg.normal() * 1.6 if U(0, 1) < .45 else 19 + abs(Rg.normal()) * 5))
    if ok_way(q) and not door(q): patch(q, U(.8, 1.7))
for _ in range(170):                                                                  # 배 둘레와 걸어 나가는 곳: 무리 지어 모인다
    c = B0 + np.array([U(-95, 130), U(-85, 95)])
    for _ in range(int(Rg.integers(2, 7))):
        q = c + Rg.normal(size=2) * 3.2
        if ok_way(q) and not door(q) and np.hypot(*(q - np.array(S["hab"]))) > 14: patch(q, U(.7, 1.5))
for _ in range(90): u = U(34, 50); q = spot(-u, Rg.normal() * 14); put("heap", "Crash_Heap" + "ABC"[int(Rg.integers(3))], q, U(0, 360), 1, 0, 0, (h_ := U(.5, 1.9)), -.10 * h_); patch(q, U(.8, 1.5))      # 코 앞 흙더미의 덩어리
cl = fbm(170, 3, 341, M)
def inside(q): return abs(np.dot(q - B0, CD)) < 33 and abs(np.dot(q - B0, RT)) < 9.5
near = 0
while near < 1500:                                                                   # 사람이 걷는 곳(문 앞, 배 둘레, 거주 모듈로 가는 길): 발밑의 잔자갈과 주먹돌
    q = B0 + CD * (8 + Rg.normal() * 30) + RT * (Rg.normal() * 27 + 9)
    if inside(q) or float(at(DP, q)[0]) < 1.5 and np.hypot(*(q - B0)) > 60: continue
    near += 1; g = float(at(cl, q)[0]); put("patch", "Crash_Gravel" + "ABCD"[int(Rg.integers(4))], q, U(0, 360), 1, 0, 0, U(.7, 1.25), -.012)
    for _ in range(int(Rg.integers(1, 5 if g < 0 else 11))): w = q + Rg.normal(size=2) * .8; inside(w) or small.append([w[0], w[1], stone(.07 if door(w) else .11 if not ok_way(w) else .22), U(0, 360)])
for q, k, a in zip(B0 + np.c_[Rg.uniform(-130, 230, 60000), Rg.uniform(-115, 135, 60000)], Rg.uniform(0, 1, 60000), Rg.uniform(0, 360, 60000)):      # 둘레 땅: 무리 지어 깔린 돌, 고랑 안과 문 앞에는 작은 것만
    if k < .55 * smooth(-.05, .45, float(at(cl, q)[0])) + (.11 if np.hypot(*(q - B0)) < 95 else .05) and float(at(DP, q)[0]) > 2.5 and np.hypot(*(q - np.array(S["hab"]))) > 13 and not (abs(np.dot(q - B0, CD)) < 33 and abs(np.dot(q - B0, RT)) < 9.5): small.append([q[0], q[1], stone(.075 if door(q) or not ok_way(q) else .4 if float(at(cl, q)[0]) > .15 else .11), a])
# 외딴 돌 없애기: 배 둘레 110m 안에서 반지름 22cm 넘는 돌과 둘레의 바위 곁에는 거기서 떨어져 나온 작은 돌이 모인다. 가까울수록 크고 많다
_a = np.array(small); _r = np.fromfile(f"{out}/rocks.bin", "<f4").reshape(-1, 4); _r = _r[np.hypot(_r[:, 0] - B0[0], _r[:, 1] - B0[1]) < 110]; _t = cKDTree(_a[:, :2]); alone = 0
for x, z, s_ in [(x, z, s_) for x, z, s_, _ in _a[(_a[:, 2] > .22) & (np.hypot(_a[:, 0] - B0[0], _a[:, 1] - B0[1]) < 110)]] + [(x, z, .42 * s_) for x, z, s_, _ in _r]:
    if sum(_a[k, 2] > .2 * s_ for k in _t.query_ball_point((x, z), 2.6 * s_ + .3)) > 6: continue
    alone += 1; a0 = U(0, 6.28)
    for _ in range(int(Rg.integers(7, 15))):
        a = a0 + Rg.normal() * 1.1; d = s_ * (.95 + abs(Rg.normal()) * 1.3); w = np.array([x + d * np.cos(a), z + d * np.sin(a)])
        if not door(w): small.append([w[0], w[1], float(np.clip(s_ * U(.16, .55) * (1.25 - .2 * d / s_), .042, .3 if ok_way(w) else .075)), U(0, 360)])
log("곁돌을 붙인 돌", alone)
np.array(small).astype("<f4").tofile(f"{out}/stones.bin")
items[:] = [i for i in items if i["kind"] == "patch" or off_land(i["x"], i["z"])]; rocks = rocks[off_land(rocks[:, 0], rocks[:, 1])]; rocks.astype("<f4").tofile(f"{out}/rocks.bin"); small = [w for w in small if w[2] < .1 or off_land(w[0], w[1])]; np.array(small).astype("<f4").tofile(f"{out}/stones.bin")
# 5) 불과 연기, 먼지. size는 m, 배에 붙은 것은 ship 좌표(오른쪽, 앞, 위)
fx = [dict(kind="fire", x=None, tag=n, at=[round(float(c), 2) for c in np.r_[spot(t, v), y]], size=s) for n, t, v, y, s in (("Plate", 63, 23, .4, 1.3), ("Cargo", 48, 26, .3, .9), ("Berm", 112, 22.5, .3, 1.0), ("Far", 176, -25, .3, .9), ("Impact", HIT - 20, 12, .2, .8), ("Tail", 37, -12.6, .5, 1.5))]
fx = fx + [dict(kind="fire", x=None, tag="Route", at=[round(float(c), 2) for c in np.r_[on(612, 655, 3.5, 2.5), .4]], size=1.0)]; fx = [dict(kind="fire", name=f["tag"], x=f["at"][0], z=f["at"][1], y=f["at"][2], size=f["size"]) for f in fx]
fx.append(dict(kind="fire", name="Column", x=float(smoke_[0]), z=float(smoke_[1]), y=.3, size=1.4)); fx.append(dict(kind="column", name="First", x=float(smoke_[0]), z=float(smoke_[1]), y=.5, size=.62))
for n, t, v, s in (("Impact", HIT - 5, 0, 24),): p = spot(t, v); fx.append(dict(kind="dust", name=n, x=float(p[0]), z=float(p[1]), y=.5, size=s))
items[:] = [i for i in items if not (i["name"] == "Rock_CliffB" and np.hypot(i["x"] - 640, i["z"] - 694) < 3)]      # 길목에 기울어 떠 보이던 바위
slots = []
for name, p, r, note in (("Wreck_CargoRow", S["farm"], 30, "farm: 흩어진 화물 모듈"), ("Wreck_MainHull", S["wreck"], 45, "wreck: 두 동강 난 개척함"), ("Wreck_SternFar", (980.0, 372.0), 30, "연기 길잡이용, 동쪽 능선")):
    p = np.array(p, float); slots.append(dict(name=name, x=float(p[0]), z=float(p[1]), radius=r, yaw=round(YAW + U(-25, 25), 1), smoke=1.0 if name == "Wreck_SternFar" else 0.0, note=note))
json.dump(dict(yaw=YAW, az=AZ, items=items, fx=fx, slots=slots, decals=[dict(x=float(p[0]), z=float(p[1]), size=round(2.3 * r, 1), yaw=round(U(0, 360), 1)) for t, v, r in ((40, 0, 5.2), (47, -5, 3.4), (50, 6, 2.8), (8.8, -14, 2.6), (-8.8, 14, 2.6), (58, 1, 2.0), (66, -7, 1.5), (285, 3, 2.6)) for p in [spot(t, v)]]), open(f"{out}/site.json", "w", encoding="utf-8"), indent=0, ensure_ascii=False); log("현장 물건", len(items), "잔돌", len(extra), "돌", len(small))
