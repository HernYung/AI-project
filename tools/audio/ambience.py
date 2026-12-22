"""배경음(스테레오, 36초, 이음매 없음). 바람은 세기 하나가 모든 층을 함께 움직인다: 세질수록 커지고 밝아지고, 바위틈의 휘파람 음이 올라가고, 모래가 구른다."""
from dsp import *
from weapons import clack
from machines import m_generator, m_fan, m_electric, spin
from creatures import rasp, voice, creak, ticks, stalker, hulkback, skyray, watcher, OPEN, SWELL
from impacts import bubbles

SEC = 36.0


def gust(n, r, calm):
    """바람 세기 0~1.6. 몇십 초의 큰 물결 위에 몇 초의 돌풍."""
    return np.clip(calm + .32 * wander(n, r, .07) + .20 * wander(n, r, .3) + .06 * wander(n, r, 1.5), .26, 1.6)

def whistle(n, r, u, f, bw):
    """바위틈 휘파람: 소용돌이가 떨어지는 박자(주파수)는 바람 세기를 따라간다. 음이 아니라 좁은 띠의 잡음이다."""
    k = f * (.55 + .6 * u); k = k * max(1, round(k.mean() * n / SR)) / (k.mean() * n / SR); p = 2 * np.pi * np.cumsum(k) / SR; slow = lambda: cfilt(r.standard_normal(n), lambda q: 1 / (1 + (q / bw) ** 4)); return level(slow() * np.cos(p) - slow() * np.sin(p)) * np.clip(u - .45, 0, None) ** 1.5

def wind(n, r, calm, whistles=((430, .22), (760, .12)), sand=1.0):
    u = gust(n, r, calm); out = []
    for ch in range(2):
        v = np.roll(u, N(.05 * ch)); band = lambda c, w: level(cfilt(noise(n, r), lambda f: bump(f, c, w))); y = 1.0 * band(95, 1.0) * v ** 1.4 + .8 * band(330, .9) * v ** 2 + .38 * band(1100, 1.0) * v ** 2.6 + .15 * band(4200, .9) * v ** 3
        for f, a in whistles: y = y + a * whistle(n, r, v, f * r.uniform(.93, 1.07), 14 + f * .035)
        out.append(y + sand * .05 * level(grains(n, r, 900 * v ** 3, 2500, 9000, .0025, .8, True)))
    common = level(cfilt(noise(n, r), lambda f: bump(f, 70, .8))) * u ** 1.4; return np.stack(out) + .7 * common

def place(bed, r, x, at, pan, gain, far=1.0, room=.5, t60=1.4):
    """소리 하나를 먼 자리에 놓는다: 멀수록 높은 소리가 죽고 울림만 남는다. pan -1~1."""
    n = bed.shape[1]; x = lp(unit(x), 9000 / (1 + far * 2.2)); ir = tail_ir(r, t60, t60 * .9, 1500); y = wet(x, ir, room * far); i = (N(at) + np.arange(len(y))) % n; left = np.cos((pan + 1) * np.pi / 4); right = np.sin((pan + 1) * np.pi / 4); late = N(.0004 * abs(pan)); np.add.at(bed[0], (i + (late if pan > 0 else 0)) % n, y * gain * left); np.add.at(bed[1], (i + (late if pan < 0 else 0)) % n, y * gain * right)

def chorus(bed, r, singers, f, teeth, length, gap, gain):
    """곤충 여럿이 저마다의 자리에서 저마다의 박자로 운다."""
    n = bed.shape[1]
    for _ in range(singers):
        pan, own, q, g, t = r.uniform(-1, 1), gap * r.uniform(.8, 1.3), f * r.uniform(.88, 1.14), gain * r.lognormal(0, .45), r.uniform(0, gap); one = [rasp(r, length * r.uniform(.85, 1.15), teeth * r.uniform(.9, 1.1), q, SWELL) for _ in range(4)]; track = np.zeros(n)
        while t < SEC - own * .3:
            if r.random() > .12: x = one[r.integers(4)]; np.add.at(track, (N(t) + np.arange(len(x))) % n, x)
            t += own * r.uniform(.94, 1.06)
        track = cfilt(track, lambda z: 1 / (1 + (z / 5200) ** 2)); bed[0] += track * g * np.cos((pan + 1) * np.pi / 4); bed[1] += track * g * np.sin((pan + 1) * np.pi / 4)

def times(r, count): return (np.arange(count) + r.uniform(.15, .85, count)) * SEC / count


def wasteland_day(r): return wind(N(SEC), r, .62)

def wasteland_night(r):
    n = N(SEC); y = wind(n, r, .42, ((290, .30), (520, .12)), .4) * .8; chorus(y, r, 3, 2900, 120, .35, 2.7, .05)
    for t in times(r, 2): place(y, r, voice(r, 2.2, [(0, 170), (.3, 330), (.7, 300), (1, 190)], .21, OPEN, SWELL, .2, .15, 0, .02, .65), t, r.uniform(-.9, .9), .16, 2.2, 1.0, 2.2)
    place(y, r, hulkback(r, "idle"), r.uniform(5, 30), r.uniform(-.7, .7), .25, 1.6); return y

def leaves(n, r, u, g=.5): return np.stack([level(cfilt(noise(n, r), lambda f: bump(f, 2600, 1.0) + .5 * bump(f, 600, 1.0))) * u ** 1.5 * np.clip(1 + .25 * wander(n, r, 7), 0, None) for _ in range(2)]) * g

def jungle(r, night):
    n = N(SEC); u = gust(n, r, .45); y = leaves(n, r, u, .42) + .45 * wind(n, r, .35, (), 0)
    if night: chorus(y, r, 7, 2300, 95, .5, 1.3, .16); chorus(y, r, 5, 3900, 170, .22, .62, .07); chorus(y, r, 3, 1250, 60, .8, 3.4, .16)
    else: chorus(y, r, 6, 4300, 230, 1.6, 2.4, .07); chorus(y, r, 4, 2700, 130, .3, 1.1, .08)
    for t in times(r, 7 if night else 11):  # 새 구실을 하는 작은 날짐승과 나무 위 짐승
        f = r.uniform(380, 700) if night else r.uniform(900, 1900); k = r.integers(1, 4); pan, g, far = r.uniform(-1, 1), r.uniform(.12, .3), r.uniform(.6, 2)
        for i in range(k): s = r.uniform(.12, .3); place(y, r, voice(r, s, [(0, f * r.uniform(.8, 1)), (.4, f * r.uniform(1.1, 1.45)), (1, f * r.uniform(.7, 1))], .06 if not night else .14, OPEN, SWELL, .25, .2, 0, .02, .55), t + i * r.uniform(.3, .42), pan, g, far, .8)
    if night: place(y, r, watcher(r, "idle"), r.uniform(4, 30), r.uniform(-.8, .8), .22, 2.4, 1.0, 2.5)
    for t in r.uniform(0, SEC, 26): place(y, r, bubbles(N(.06), r, 40, 700, 2200) + 1e-6 * r.standard_normal(N(.06)), t, r.uniform(-1, 1), r.uniform(.03, .12), .3, .3, .5)
    for t in times(r, 3): place(y, r, creak(r, 1.4, r.uniform(140, 260), SWELL, 14), t, r.uniform(-.8, .8), .12, 1.0)
    return y

def ship(r):
    """부서진 배 안: 비상 전력의 낮은 웅웅거림, 막힌 환기구, 식어 가는 쇠가 뒤틀리는 소리, 새는 물."""
    n = N(SEC); hum = m_generator(r, n); y = np.stack([.55 * hum + .35 * level(cfilt(noise(n, r), lambda f: bump(f, 260, 1.1))) * (1 + .12 * wander(n, r, .5)) + .10 * level(cfilt(noise(n, r), lambda f: bump(f, 1900, .8))) + .12 * m_electric(r, n) for _ in range(2)])
    for t in times(r, 5): place(y, r, creak(r, r.uniform(.8, 1.8), r.uniform(75, 150), SWELL, r.uniform(9, 22)), t, r.uniform(-.8, .8), r.uniform(.3, .7), 1.2, 1.0, 2.2)
    for t in times(r, 4): place(y, r, clack(r, r.uniform(260, 600), .14, .001, 120, 1.0), t, r.uniform(-1, 1), r.uniform(.2, .5), 1.4, 1.0, 2.2)
    drip, k = r.uniform(-.7, .7), 9
    for i in range(k): place(y, r, bubbles(N(.05), r, 60, 900, 1500) + 1e-6 * r.standard_normal(N(.05)), (i + r.uniform(-.1, .1) + .5) * SEC / k, drip, .16, .5, .9, 1.4)
    return y

def hab(r):
    n = N(SEC); y = np.stack([.5 * m_fan(r, n) + .3 * m_generator(r, n) for _ in range(2)]); y = np.stack([cfilt(c, lambda f: 1 / (1 + (f / 1100) ** 2)) for c in y])
    for t in times(r, 3): place(y, r, clack(r, 1500, .03, .0006, 260, .8), t, r.uniform(-.8, .8), .22, .8, .4, .6)
    return y


def rain(r):
    """멀리 깔린 빗소리(수많은 방울이 겹친 잡음) 위에 가까운 잎과 흙에 떨어지는 방울."""
    n = N(SEC); return np.stack([level(cfilt(noise(n, r, -1.5), lambda f: bump(f, 3200, 1.7))) * (1 + .08 * wander(n, r, .4)) + .45 * level(cfilt(noise(n, r), lambda f: bump(f, 420, 1.0))) + .55 * level(grains(n, r, 260, 900, 6000, .006, .7, True)) + .3 * level(grains(n, r, 45, 250, 900, .02, .6, True)) for _ in range(2)])

def sandstorm(r):
    """모래폭풍: 낮게 우는 센 바람과 얼굴에 부딪히는 모래."""
    n = N(SEC); y = wind(n, r, 1.0, ((520, .25), (910, .16)), 5.0); u = np.clip(.8 + .3 * wander(n, r, .5), .3, None); return y / y.std() + np.stack([.35 * level(cfilt(noise(n, r), lambda f: bump(f, 5200, .8))) * u ** 2 for _ in range(2)])

def thunder(r):
    """벼락 줄기는 몇 km라 가까운 끝부터 먼 끝까지 차례로 도착한다: 여러 번 갈라지며 구르고, 뒤로 갈수록 높은 소리가 없다."""
    n = N(7.5); y = np.zeros(n); t = T(n)
    for at in np.r_[0, np.sort(r.exponential(1.5, 16))]:
        if at > 6: continue
        k = N(at); m = n - k; far = 1 + at * 1.5; y[k:] += lp(r.standard_normal(m), 900 / far, 1) * np.exp(-6.91 * t[:m] / r.uniform(.7, 1.8)) * np.clip(t[:m] / (.008 * far), 0, 1) * r.lognormal(0, .5) * far ** -.3
    return drive(wet(y + 1.2 * level(lp(noise(n, r, -3), 130)) * y.std() * np.exp(-t / 2.4) * np.clip(t / .3, 0, 1), tail_ir(r, 2.5, 2.2, 500), .4), 1.8)

def build(out):
    for k in range(3): out("weather/thunder", k, finish(thunder(rng(f"thunder{k}")), 1.0))
    build_beds(out)

def build_beds(out):
    for name, fn, v in (("wasteland_day", wasteland_day, 2), ("wasteland_night", wasteland_night, 1), ("jungle_day", lambda r: jungle(r, False), 1), ("jungle_night", lambda r: jungle(r, True), 1), ("ship", ship, 1), ("hab", hab, 1), ("rain", rain, 1), ("sand", sandstorm, 1)):
        for k in range(v): y = fn(rng(f"{name}{k}")); out(f"ambience/{name}", k, finish_loop(np.tanh(y / y.std() * .28)), True)
