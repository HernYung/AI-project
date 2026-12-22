"""총과 폭발. 가우스 총은 화약이 없다: 코일 방전(탄이 코일을 지날 때마다 한 번씩) + 초음속 탄이 공기를 찢는 소리 + 밀려난 공기 + 반동으로 움직이는 쇠 + 축전지가 다시 차는 소리."""
from dsp import *


# ---------- 재료 ----------
def nwave(ms):
    """초음속 탄의 N자 충격파. 앞에서 솟고 곧게 내려가 다시 솟는다."""
    m = max(6, int(ms * SR / 1000)); return np.r_[.3, np.linspace(1, -1, m), np.linspace(-1, 0, 4)]

def tear(r, sec, top, low, t60, crackle=1.0):
    """공기가 찢어지는 소리: 높은 쪽이 먼저 죽는 잡음에 불규칙한 터짐을 얹는다."""
    n = N(sec); x = tvnoise(n, r, lambda t, f: bump(f, low + (top - low) * np.exp(-t / (t60 * .25)), 1.25) * np.exp(-6.91 * t / (t60 / (1 + (f / 7000) ** 1.1))), 128); rough = np.abs(bp(r.standard_normal(n), 60, 900)); x = x * (1 + crackle * (rough / rough.mean() - 1) * .7)
    return drive(x, 3.2) * np.clip(T(n) / .0004, 0, 1)

def push(r, f0, f1, sec, breath=.5):
    """총구 앞으로 밀려난 공기와 총몸이 어깨를 치는 낮은 소리."""
    n = N(sec * 1.6); t = T(n); f = f1 + (f0 - f1) * np.exp(-t / (sec * .16)); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * decay(n, sec, .0012); return unit(x) + breath * lp(noise(n, r), f0 * 3.2) * decay(n, sec * .5, .001) * .4 + breath * .5 * bp(noise(n, r), 280, 1300, 1) * decay(n, sec * .8, .0008)

def coils(r, count, barrel, speed, f=3200):
    """탄이 코일을 하나씩 지나며 쇠가 줄었다 느는 딱딱거림. 점점 빨라진다. 귀에 걸리게 실제보다 6배 늘인다."""
    span = 2 * barrel / speed * 6; x = np.zeros(N(span + .05))
    for k in range(count):
        m = modes(N(.02), [(f * q * r.uniform(.94, 1.06), .012 / q ** .5, 1 / q) for q in (1, 1.73, 2.61, 3.9)]); i = N(span * np.sqrt(k / count)); x[i:i + len(m)] += m * (.5 + .5 * k / count)
    return unit(x)

def clack(r, f0, t60=.05, touch=.00035, body=300., weight=.5):
    """쇠 부품이 멈춤쇠에 닿는 소리: 부품의 높은 모드 + 총몸통의 낮은 울림."""
    n = N(.22); return strike(n, r, bank(r, f0, 9, t60=t60, damp=5200), touch, .25) + weight * strike(n, r, bank(r, body, 4, t60=.07, damp=900, kind="shell"), touch * 4, 0)

def recharge(r, sec, f0, f1, ripple=100):
    """축전지가 다시 차는 소리. 맑은 음이면 삑 소리가 되므로 변압기 배음마다 조금씩 어긋나게 흔들고 잡음을 섞는다."""
    n = N(sec); t = T(n); f = f0 + (f1 - f0) * (1 - np.exp(-3 * t / sec)); x = np.zeros(n)
    for k, a in ((1, 1), (2.02, .5), (2.98, .35), (4.05, .2)): x += a * np.sin(2 * np.pi * np.cumsum(f * k * (1 + .012 * wander(n, r, 60))) / SR + r.uniform(0, 6)) * (1 + .5 * wander(n, r, 180))
    hiss = tvnoise(n, r, lambda tt, ff: bump(ff, 2.2 * (f0 + (f1 - f0) * (1 - np.exp(-3 * tt / sec))), .35)); x = level(x) * .6 + level(hiss) * .8
    return unit(x * (1 + .35 * np.sin(2 * np.pi * ripple * t)) * np.clip(t / .03, 0, 1) * np.clip((sec - t) / (sec * .6), 0, 1) ** 1.5)

def outdoors(r, sec, t60, dark=3200):
    """트인 황무지: 땅에서 한 번, 먼 바위에서 흩어져 돌아온다."""
    return tail_ir(r, sec, t60, dark, [(r.uniform(.004, .007), .12, 6000), (r.uniform(.05, .08), .05, 2500), (r.uniform(.13, .2), .04, 1500)], .01)


# ---------- 가우스 총 ----------
GUNS = {  # ms 충격파 길이 | tear 위·아래 대역, 잦아드는 시간, 크기 | push 시작·끝 주파수, 길이, 크기 | coil 수, 총열, 탄속 | bolt 뒤·앞 시각, 음높이, 크기 | charge 길이, 음, 크기 | tail 길이, 크기 | hot 눌러 담기
    "pistol": dict(ms=.20, tear=(6500, 1700, .11, .62), push=(210, 95, .07, .75), coil=(5, .12, 520), bolt=(.026, .058, 2100, .30), charge=(.24, 1500, 2700, .05), tail=(.75, .30), hot=2.0),
    "smg": dict(ms=.17, tear=(7200, 2100, .075, .60), push=(230, 110, .05, .62), coil=(6, .18, 480), bolt=(.018, .040, 2600, .32), charge=(.12, 1900, 2900, .04), tail=(.50, .24), hot=2.0),
    "rifle": dict(ms=.26, tear=(6200, 1350, .17, .72), push=(180, 72, .10, .90), coil=(9, .5, 850), bolt=(.024, .056, 1750, .28), charge=(.20, 1200, 2400, .045), tail=(1.05, .36), hot=2.4),
    "carbine": dict(ms=.23, tear=(6800, 1600, .13, .68), push=(195, 84, .075, .75), coil=(8, .4, 780), bolt=(.019, .043, 2050, .28), charge=(.17, 1400, 2600, .045), tail=(.85, .30), hot=2.2),
    "lmg": dict(ms=.27, tear=(5600, 1150, .16, .68), push=(165, 62, .11, 1.0), coil=(10, .55, 850), bolt=(.026, .054, 1350, .40), charge=(.14, 1000, 1900, .04), tail=(.95, .36), hot=2.8),
    "marksman": dict(ms=.36, tear=(5600, 1000, .26, .80), push=(160, 55, .15, 1.0), coil=(12, .7, 950), bolt=(.045, .105, 1300, .28), charge=(.34, 900, 2000, .045), tail=(1.55, .44), hot=2.8),
    "silent": dict(ms=0, tear=(2100, 700, .09, .30), push=(150, 66, .09, .85), coil=(12, .6, 320), bolt=(.040, .11, 1500, .30), charge=(.30, 800, 1500, .05), tail=(.35, .12), hot=1.5),
    "rail": dict(ms=.62, tear=(7500, 700, .48, .95), push=(150, 38, .30, 1.15), coil=(24, 1.1, 2600), bolt=(.09, .24, 850, .26), charge=(.9, 500, 1500, .06), tail=(2.6, .55), hot=3.6),
}

def gauss(r, g):
    ms, (top, low, t60, tg), j = g["ms"], g["tear"], r.uniform(.94, 1.06); parts = []
    if ms > 0: nw = np.r_[nwave(ms * j), np.zeros(N(.03))]; parts += [(hp(nw, 90), .95, .0004), (lp(hp(nw, 90), 7000), .45, r.uniform(.004, .0065))]  # 곧장 온 것, 땅에서 튄 것
    parts += [(tear(r, t60 * 1.6, top * j, low * j, t60, .5 if ms == 0 else 1.0), tg * 1.9, .0006)]; f0, f1, sec, k = g["push"]; parts += [(push(r, f0 * j, f1 * j, sec, 1.1), k * .42, .0008), (coils(r, *g["coil"]), .30, 0)]
    back, home, f, k = g["bolt"]; parts += [(clack(r, f * j, .035), k * .75, back * j), (clack(r, f * 1.25 * j, .05, .0003), k, home * j)]
    sec, k = g["tail"]; y = wet(drive(mix(*parts), g["hot"]), outdoors(r, sec, sec * .8), k); cs, c0, c1, ck = g["charge"]; return mix((y, 1), (recharge(r, cs, c0 * j, c1 * j), ck, home + .01))

def shotgun(r):
    """산탄 열 개: 조금씩 어긋난 충격파 열 겹 + 큰 공기 밀림 + 무거운 급탄 덮개."""
    parts = [(np.r_[nwave(.3 * r.uniform(.8, 1.2)), np.zeros(N(.02))], .34, abs(r.normal(0, .0022))) for _ in range(10)] + [(tear(r, .3, 5200, 900, .2, 1.3), 1.6, .0008), (push(r, 170, 52, .17, .8), .55, .0006), (coils(r, 6, .4, 380, 2400), .3), (clack(r, 1100, .06, .0005, 210, .8), .3, .06)]
    return mix((wet(drive(mix(*parts), 3.4), outdoors(r, 1.5, 1.2, 2600), .42), 1), (recharge(r, .4, 700, 1500), .04, .1))

def launcher(r):
    """유탄: 굵은 관에서 공기가 빠지는 퉁. 한쪽이 막힌 관이라 홀수 배음만 운다."""
    n = N(.45); f = 172 * r.uniform(.95, 1.05); tube = conv(modes(n, [(f * k, .11 / k ** .6, 1 / k) for k in (1, 3, 5, 7)]), contact(.0016))
    parts = [(unit(tube), .9), (push(r, 150, 58, .13, .9), 1.0), (tear(r, .16, 2600, 700, .09, .5), .4), (coils(r, 5, .3, 360, 1900), .25), (clack(r, 950, .06, .0006, 230, .9), .35, .05), (clack(r, 1500, .05), .22, .13)]
    return wet(drive(mix(*parts), 2.2), outdoors(r, .9, .7, 1300), .28)

def rocket(r):
    """로켓: 뒤로 터지는 불길 → 추진제가 타며 멀어지는 거친 굉음(제트 잡음은 넓은 산 모양이고, 충격이 섞여 갈라진다)."""
    n = N(2.3); far = lambda t: 1 / (1 + (t / .22) ** 1.5); x = level(tvnoise(n, r, lambda t, f: far(t) * (bump(f, 520 / (1 + t * 1.2), 1.7) + .35 * bump(f, 2600 / (1 + 2 * t), 1.2)))); rough = np.maximum(bp(r.standard_normal(n), 25, 260), 0); x = x * (1 + .8 * rough / rough.std()) * np.clip(T(n) / .003, 0, 1)
    parts = [(unit(x), 1.0, .004), (push(r, 140, 40, .3, 1.0), 1.0), (tear(r, .25, 4200, 800, .16, 1.4), .6), (clack(r, 800, .07, .0006, 180, .9), .3)]; return wet(drive(mix(*parts), 2.6), outdoors(r, 1.6, 1.3, 1200), .3)

def spark(r, sec, rate, low=900, top=9000, loop=False):
    """방전: 공기 길이 끊겼다 이어지며 아주 짧은 충격이 몰려 터진다. 간격이 고르지 않아야 전자음으로 들리지 않는다."""
    n = N(sec); return unit(grains(n, r, rate * np.clip(wander(n, r, 35) + .4, 0, None) ** 2, low, top, .0022, 1.1, loop))

def arc(r):
    """전기 마비포: 번개의 축소판. 첫 가지의 벼락 + 옮겨붙는 갈래들 + 고르지 않은 웅웅거림."""
    n = N(.55); buzz = np.sign(np.sin(2 * np.pi * np.cumsum(118 * (1 + .12 * wander(n, r, 25))) / SR)) * (.6 + .4 * wander(n, r, 50)); buzz = bp(buzz, 200, 5200) * decay(n, .4, .001)
    parts = [(np.r_[nwave(.35), np.zeros(N(.02))], 1.0), (tear(r, .4, 8500, 1800, .22, 2.0), 1.5, .0004), (spark(r, .55, 1500) * decay(n, .6), .85), (unit(buzz), .22), (push(r, 170, 60, .13), .4)] + [(tear(r, .08, 9000, 2500, .035, 2.0), r.uniform(.25, .6), r.uniform(.04, .28)) for _ in range(5)]
    return wet(drive(mix(*parts), 2.6), outdoors(r, 1.0, .8, 2200), .28)

def charge(r, sec, f0, f1):
    """누르고 있는 동안: 코일의 웅웅거림이 배음을 늘리며 올라가고, 마지막에 접점이 붙는다."""
    n = N(sec); t = T(n) / sec; f = f0 * (f1 / f0) ** (t ** 1.3); x = np.zeros(n)
    for k in range(1, 9): x += np.sin(2 * np.pi * np.cumsum(f * k * (1 + .006 * wander(n, r, 30))) / SR + r.uniform(0, 6)) / k ** (1.7 - .8 * t) * (1 + .3 * wander(n, r, 90))
    x = level(x) + level(tvnoise(n, r, lambda tt, ff: bump(ff, 700 + 3200 * (tt / sec) ** 2, .8))) * .9 * t + spark(r, sec, 220) * t ** 2 * 3; return mix((unit(x * (.12 + .88 * t ** 1.6) * np.clip((1 - t) / .02, 0, 1)), .9), (clack(r, 1500, .03), .35))

def flame_loop(r, sec, size=1.0):
    """분사 불길: 연료가 고르지 않게 타는 낮은 포효 + 노즐의 쉭 + 튀는 불티. 원형."""
    n = N(sec); low = level(cfilt(noise(n, r), lambda f: bump(f, 210 / size, 1.4))); flap = np.clip(1 + .45 * wander(n, r, 14) + .25 * wander(n, r, 5), .1, None); hiss = level(cfilt(noise(n, r), lambda f: bump(f, 3600, .9)))
    return low * flap + .25 * hiss * (1 + .2 * wander(n, r, 9)) + .22 * level(grains(n, r, 45, 300, 2500, .010, 1.0, True))

def flame_edge(r, on):
    n = N(.55); e = env(n, [(0, 0), (.04, 1), (.16, .8), (.5, 0)] if on else [(0, .7), (.06, .4), (.5, 0)]); x = tvnoise(n, r, lambda t, f: bump(f, (260 if on else 200) + 500 * np.exp(-t / .06), 1.4), 256); parts = [(unit(x * e), 1)]
    if on: parts += [(push(r, 120, 55, .16, .8), .7, .01), (spark(r, .06, 900), .3)]
    else: parts += [(clack(r, 1300, .04), .35), (unit(tvnoise(n, r, lambda t, f: bump(f, 4500, .7) * np.exp(-t / .1), 256)), .3)]
    return mix(*parts)


# ---------- 장전과 다루기 ----------
KITS = {  # 부품 음높이, 몸통 음높이, 접촉 시간, 움직이는 시간
    "light": (2500, 420, .00025, .10), "rifle": (1800, 300, .0004, .14), "heavy": (1150, 190, .0006, .20), "tube": (900, 150, .0008, .22), "canister": (1350, 240, .0006, .20)}

def slide(r, sec, f):
    n = N(sec); return scrape(n, r, bank(r, f, 8, t60=.02, damp=4500), np.sin(np.pi * np.clip(T(n) / sec, 0, 1)) ** .7, 1500)

def reload_part(kind, part, r):
    f, body, touch, sec = KITS[kind]; f *= r.uniform(.93, 1.07); sec *= r.uniform(.9, 1.15); hand = unit(bp(noise(N(.09), r), 150, 1400) * decay(N(.09), .07, .012))
    if part == "mag_out": p = [(clack(r, f * 1.5, .025, touch * .7, body, .3), .55), (slide(r, sec, f * .9), .30, .02), (clack(r, f * .8, .04, touch, body, .6), .5, sec + .015), (hand, .18)]
    elif part == "mag_in": p = [(hand, .2), (clack(r, f, .03, touch, body, .4), .35, .02), (slide(r, sec * .8, f), .33, .03), (clack(r, f * .75, .06, touch * 1.3, body * .85, 1.1), 1.0, .03 + sec * .8), (clack(r, f * 1.7, .025, touch * .6, body, .2), .4, .045 + sec * .8)]
    else: p = [(clack(r, f * 1.3, .03, touch, body, .4), .45), (slide(r, sec * .7, f * 1.1), .30, .008), (clack(r, f * .95, .05, touch, body, .7), .75, sec * .7), (slide(r, sec * .4, f * 1.2), .22, sec * .7 + .06), (clack(r, f * 1.1, .07, touch, body, .9), 1.0, sec * 1.1 + .07)]
    if kind == "canister" and part != "bolt": p.append((unit(hp(noise(N(.22), r), 2500) * decay(N(.22), .16, .004)), .3, sec * .8 + (.05 if part == "mag_in" else 0)))  # 이음매에서 새는 김
    return wet(mix(*p), tail_ir(r, .12, .09, 3000), .10)

def empty(r): return wet(mix((clack(r, 2900, .018, .0002, 520, .25), 1), (clack(r, 3800, .012, .0002, 600, .1), .35, .028)), tail_ir(r, .08, .06, 3500), .08)

def equip(r, heavy):
    f, n = 1100 if heavy else 1900, N(.32); cloth = unit(bp(noise(n, r), 250, 3000) * env(n, [(0, 0), (.08, 1), (.2, .3), (.32, 0)]) * (1 + .5 * wander(n, r, 30))); return mix((cloth, .35), (clack(r, f, .04, .0005, 240, .8), .8, .13), (clack(r, f * 1.5, .03), .35, .19), (clack(r, f * 2.1, .02), .2, .25))

def throw(r): n = N(.34); return mix((unit(tvnoise(n, r, lambda t, f: bump(f, 500 + 1300 * np.sin(np.pi * t / .34) ** 2, .7)) * np.sin(np.pi * T(n) / .34) ** 2), 1), (clack(r, 3100, .02, .0002), .28, .01))
def bounce(r): return mix((clack(r, 900 * r.uniform(.85, 1.15), .03, .0004, 340, .9), 1), (unit(grains(N(.12), r, 900 * decay(N(.12), .08), 900, 5000, .005)), .3, .003), (clack(r, 1900, .04), .12, .07))

def armed(r):
    """켜졌다는 신호. 압전 소자가 통 안에서 우는 소리라 음이 둘로 갈라지고 짧다."""
    n = N(.055); t = T(n); y = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1850, 1), (1912, .6), (3700, .3), (5560, .12))) * np.clip(t / .002, 0, 1) * np.clip((.055 - t) / .03, 0, 1); y = unit(lp(y, 4200)); return mix((clack(r, 2600, .02), .6), (y, .45, .02), (y, .45, .12))


# ---------- 폭발 ----------
def boom(r, size, sharp=1.0, sec=2.4, dirt=1.0, metal=0.0):
    """폭풍파(솟았다가 빠지는 압력) + 땅 울림 + 불덩이가 부푸는 낮은 굉음 + 떨어지는 부스러기. size 1 = 수류탄."""
    td = .009 * size ** .6; t = T(N(td * 5)); blast = (1 - t / td) * np.exp(-1.1 * t / td); n = N(sec)
    roar = tvnoise(n, r, lambda tt, f: bump(f, 95 + 520 * np.exp(-tt / (.13 * size)), 1.3) * np.exp(-6.91 * tt / (1.25 * size ** .5 / (1 + (f / 900) ** .8)))); roar = unit(roar) * np.clip(T(n) / .002, 0, 1)
    parts = [(blast, 1.1), (tear(r, .3, 7000 * sharp, 900, .2 * size ** .4, 1.6), 1.3 * sharp, .0003), (roar, 1.9, .002), (push(r, 120 / size ** .3, 44, .3 * size ** .4, .5), .6, .003)]
    y = wet(drive(mix(*parts), 3.6), outdoors(r, 2.2 * size ** .3, 1.8, 900), .42)
    if dirt > 0: y = mix((y, 1), (unit(grains(n, r, 700 * dirt * env(n, [(0, 0), (.12, .2), (.45, 1), (sec * .8, .05), (sec, 0)]), 500, 4200, .006, 1.1)), .13 * dirt, .05))
    for _ in range(int(9 * metal)):  # 파편이 울며 날아간다: 음이 빠르게 내려가는 떨림
        k = N(r.uniform(.12, .3)); tt = T(k); f = r.uniform(1800, 5200) * np.exp(-tt * r.uniform(1.5, 4)); spin = np.sin(2 * np.pi * r.uniform(35, 110) * tt); z = bp(np.sin(2 * np.pi * np.cumsum(f) / SR + 2.5 * spin) * .6 + .8 * r.standard_normal(k) * (.5 + .5 * spin), 1200, 8000) * np.abs(np.sin(np.pi * tt / tt[-1])) ** 1.5; y = mix((y, 1), (unit(z), r.uniform(.03, .10), r.uniform(.02, .3)))
    return y

def ignite(r):
    n = N(1.8); x = flame_loop(r, 1.8, 1.3) * env(n, [(0, 0), (.015, .5), (.12, 1), (.6, .5), (1.8, 0)]); k = N(.12)
    return wet(mix((unit(x), 1), (push(r, 110, 38, .35, .9), 1.1), (unit(grains(k, r, 2500 * decay(k, .1), 2500, 9000, .004)), .5), (tear(r, .2, 2600, 500, .14, .8), .5)), outdoors(r, 1, .9, 1000), .2)

def canister(r):
    n = N(1.6); h = tvnoise(n, r, lambda t, f: bump(f, 3200 + 2500 * np.exp(-t / .08), .75) + .4 * bump(f, 900, .8)) * env(n, [(0, 0), (.006, 1), (.2, .55), (1.0, .35), (1.6, 0)]) * (1 + .15 * wander(n, r, 22)); return mix((unit(h), .8), (push(r, 190, 80, .09), .8), (clack(r, 1500, .08, .0004, 420, .8), .7))

def shock(r): return mix((arc(r), 1), (push(r, 120, 36, .3, .7), .7), (spark(r, .9, 700) * decay(N(.9), .9), .5, .08))
def gas_loop(r, sec): n = N(sec); return level(cfilt(noise(n, r), lambda f: bump(f, 3400, .7) + .5 * bump(f, 800, .8))) * (1 + .18 * wander(n, r, 6) + .08 * wander(n, r, 40))


def build(out):
    def each(key, v, fn, fade=.03):
        for k in range(v): out(key, k, finish(fn(rng(f"{key}{k}")), fade))
    def loops(key, v, fn):
        for k in range(v): out(key, k, finish_loop(fn(rng(f"{key}{k}"))), True)
    for name, g in GUNS.items(): each(f"weapon/{name}_shot", 3 if name == "rail" else 4, lambda r: gauss(r, g), .08)
    each("weapon/shotgun_shot", 4, shotgun, .1); each("weapon/grenade40_shot", 4, launcher, .1); each("weapon/rocket_shot", 3, rocket, .2); each("weapon/arc_shot", 4, arc, .1)
    each("weapon/rail_charge", 3, lambda r: charge(r, .7, 70, 330), .012); each("weapon/arc_charge", 3, lambda r: charge(r, .55, 110, 420), .012)
    each("weapon/flame_start", 3, lambda r: flame_edge(r, True)); each("weapon/flame_stop", 3, lambda r: flame_edge(r, False)); loops("weapon/flame_loop", 3, lambda r: flame_loop(r, 4.0))
    for kind in KITS:
        for part in ("mag_out", "mag_in", "bolt"): each(f"reload/{kind}_{part}", 3, lambda r: reload_part(kind, part, r))
    each("reload/empty", 4, empty); each("reload/equip_light", 3, lambda r: equip(r, False)); each("reload/equip_heavy", 3, lambda r: equip(r, True)); each("grenade/throw", 4, throw); each("grenade/bounce", 4, bounce); each("grenade/armed", 3, armed)
    for name, a in {"frag": (.9, 1.15, 2.2, .8, 1.0), "blast": (1.35, .9, 2.8, 1.0, 0), "sticky": (1.1, 1.1, 2.4, .5, .5), "mine": (1.5, .85, 3.0, 1.8, .2), "round_40": (1.0, 1.0, 2.3, 1.0, .3), "rocket": (1.9, .9, 3.3, 1.2, .4)}.items(): each(f"explosion/{name}", 3, lambda r: boom(r, *a), .3)
    each("explosion/fire", 3, ignite, .2); each("explosion/gas", 3, canister, .2); each("explosion/smoke", 3, canister, .2); each("explosion/shock", 3, shock, .15)
    loops("explosion/fire_loop", 3, lambda r: flame_loop(r, 6.0, 1.6)); loops("explosion/gas_loop", 3, lambda r: gas_loop(r, 5.0))
