"""생물 소리. 척추동물 같은 종은 성대(떨리는 근육) → 성도(목·입의 관 울림)로 만들고, 몸이 크면 성대가 느리고 관이 길어 공명이 낮고 촘촘하다.
목이 없는 종은 몸 구조대로: 곤충은 비비는 이빨, 게는 집게와 아가미 거품, 벌레는 근육과 모래, 덩굴은 섬유가 걸렸다 풀리는 소리, 풍선은 막과 새는 기체.
군체는 한 혈통이다: 목이 둘(두 음이 어긋나 떤다)이고 갑각 딱딱임이 늘 섞인다."""
from dsp import *
from weapons import push, tear, clack
from impacts import bubbles

STATES = ("idle", "threat", "attack", "hurt", "death")
C = 350.0  # 따뜻하고 젖은 공기 속 소리 빠르기


# ---------- 성대와 성도 ----------
def glottis(r, f, oq=.6, sub=0.0, jitter=.02, shimmer=.08):
    """성대가 여닫히는 공기 흐름의 기울기. sub = 두 번에 한 번 약하게 닫히는 정도(으르렁), jitter = 박자가 흐트러지는 정도(갈라진 비명)."""
    n = len(f); m = 2 * n; ff = np.interp(np.arange(m) / 2, np.arange(n), f) * (1 + jitter * np.clip(wander(m, r, np.clip(f.mean() * 1.4, 8, 900)), -2.2, 2.2)); p = np.cumsum(np.maximum(ff, 4)) / (2 * SR); k = np.floor(p).astype(int); u = p - k
    amp = np.clip(1 + shimmer * r.standard_normal(k[-1] + 2), .1, 2) * (1 - sub * (np.arange(k[-1] + 2) % 2) * r.uniform(.6, 1, k[-1] + 2)); a = oq * .68
    g = np.where(u < a, .5 - .5 * np.cos(np.pi * u / a), np.where(u < oq, np.cos(.5 * np.pi * (u - a) / (oq - a)), 0)) * amp[k]; d = np.diff(g, prepend=g[0]) / np.maximum(ff, 20) * 2 * SR; return sg.resample_poly(d, 1, 2)[:n], sg.resample_poly(g, 1, 2)[:n]

def tract(x, vtl, mouth, damp=1.0, count=6):
    """길이 vtl(m)의 목관. mouth 0(다문 입)~1(벌린 입)에 따라 첫째·둘째 공명이 움직인다. 큰 몸은 벽이 물러 공명이 넓다."""
    base, src, top = C / (4 * vtl), x, 0
    for k in range(count):
        f = base * (2 * k + 1) * ((.55 + .85 * mouth) if k == 0 else (.8 + .28 * mouth) if k == 1 else np.ones_like(mouth))
        if f.max() > 15000: break
        x = resonate(x, f, (45 + .06 * f + 18 / vtl ** .5) * damp); top = f.max()
    if top > 4500: return x
    high = lp(bp(src, top * .75, 7000, 1), top * 2.5, 1)  # 큰 몸은 공명이 수십 개라 여섯 위로는 하나로 뭉뚱그린다. 이것이 없으면 포효가 이불 속 소리가 된다
    return level(x) + .42 * level(high) * np.sqrt(np.convolve(level(x) ** 2, np.ones(2400) / 2400, "same"))

def voice(r, sec, f0, vtl, mouth, loud, breath=.15, rough=0.0, sub=0.0, jitter=.02, oq=.6, hot=1.0, damp=1.0, twin=0.0, bright=0.0):
    """f0·mouth·loud = [(초 비율 0~1, 값)]. rough = 목 안쪽이 함께 떨며 거칠어지는 정도(사자·악어). twin = 둘째 성대가 어긋난 비율(군체)."""
    n = N(sec); at = lambda pts: curve(n, [(t * sec, v) for t, v in pts]); f = at(f0) * (1 + .012 * wander(n, r, 6)); m = at(mouth); e = np.maximum(at(loud), 0); d, g = glottis(r, f, oq, sub, jitter); x = level(d); flow = g / (g.std() + 1e-9)
    if twin: d2, _ = glottis(r, f * (1 + twin) * (1 + .02 * wander(n, r, 4)), oq * .85, sub, jitter * 1.3); x = x + .8 * level(d2)
    if rough: x = x * np.clip(1 + rough * wander(n, r, 48) + .5 * rough * np.sin(2 * np.pi * np.cumsum(r.uniform(24, 34) * (1 + .2 * wander(n, r, 5))) / SR), 0, None)
    x = x + breath * hp(r.standard_normal(n), 250 + .15 * C / vtl) * (.35 + np.clip(flow, 0, None)) * 1.5; x = x + bright * np.diff(x, prepend=0) * 2; y = tract(x, vtl, m, damp)
    return drive(level(y) * e, hot) if hot > 1 else unit(y * e)

def pant(r, sec, vtl, count, mouth=.4, deep=1.0):
    """숨: 들이쉴 때와 내쉴 때 목 모양이 달라 음색이 번갈아 바뀐다."""
    n = N(sec); y = np.zeros(n); step = sec / count
    for i in range(count):
        for k, (g, mo) in enumerate(((.55, mouth * .5), (1.0, mouth))):
            m = N(step * r.uniform(.36, .46)); e = np.sin(np.pi * np.linspace(0, 1, m)) ** (1.3 if k else .9); x = tract(noise(m, r, -2) * e, vtl, np.full(m, mo), 2.2); a = N(i * step + k * step * .5 + r.uniform(0, .04) * step); x = level(x) * e * g; b = min(n, a + m); y[a:b] += x[:b - a]
    return unit(y) * deep

def snort(r, vtl, sec=.3): n = N(sec); f = level(tract(noise(n, r, -1), vtl, np.full(n, .15), 2.0)) * (1 + .7 * np.sin(2 * np.pi * np.cumsum(38 * (1 + .3 * wander(n, r, 8))) / SR)); return unit(f * decay(n, sec, .02))


# ---------- 목이 아닌 소리 ----------
def ticks(r, sec, rate, f, t60=.006, group=0.0, loud=None):
    """갑각 딱딱임. group = 몰려서 나는 정도."""
    n = N(sec); w = rate * (np.clip(1 + group * 2.5 * wander(n, r, 7), 0, None) if group else 1); w = w * (1 if loud is None else curve(n, [(t * sec, v) for t, v in loud])); y = np.zeros(n)
    for i in np.flatnonzero(r.random(n) < w / SR): x = strike(N(.04), r, bank(r, f * r.uniform(.62, 1.5), 7, t60=t60, damp=f * 2.5, kind="shell"), .00018, .3) * r.lognormal(-.3, .5); b = min(n, i + len(x)); y[i:b] += x[:b - i]
    return unit(y) if y.any() else y

def rasp(r, sec, teeth, f, loud, chirp=0, width=.35):
    """비비기(귀뚜라미·매미식): 빗살 이빨이 하나씩 걸리며 얇은 판을 울린다. chirp = 초당 몇 번 끊어 비비는가."""
    n = N(sec); t = T(n); e = curve(n, [(a * sec, v) for a, v in loud]); s = np.clip(np.sin(2 * np.pi * np.cumsum(chirp * (1 + .1 * wander(n, r, 3))) / SR), 0, 1) ** .6 if chirp else np.ones(n); p = np.cumsum(teeth * (.75 + .4 * s) * (1 + .05 * wander(n, r, 40))) / SR; k = np.floor(p).astype(int); hit = np.diff(k, prepend=0) * r.lognormal(0, .35, n); y = np.zeros(n)
    for c, a in ((f, 1), (f * 1.47, .55), (f * 2.2, .3)): y += a * conv(hit, modes(N(.02), [(c * r.uniform(.97, 1.03), .010, 1), (c * (1 + width * .3), .006, .6)]))
    return unit(y * s * e)

def hush(r, sec, f, loud, width=.8, flutter=0.0): n = N(sec); x = tvnoise(n, r, lambda t, q: bump(q, f, width)); return unit(x * curve(n, [(a * sec, v) for a, v in loud]) * np.clip(1 + flutter * wander(n, r, 26), 0, None))
def thud(r, big): return push(r, 95 / big ** .4, 38 / big ** .3, .16 * big ** .5, .9)
def wetness(r, sec, rate, lo, hi, loud): n = N(sec); return unit(bubbles(n, r, rate * curve(n, [(a * sec, v) for a, v in loud]), lo, hi) + 1e-9 * r.standard_normal(n))
def flap(r, sec, hz, f): n = N(sec); p = np.cumsum(hz * (1 + .08 * wander(n, r, 2))) / SR; s = np.clip(np.sin(2 * np.pi * p), 0, 1) ** 2.2; return unit(tvnoise(n, r, lambda t, q: bump(q, f, 1.0)) * s + .8 * level(bp(noise(n, r), 40, 140)) * s * .5)
def creak(r, sec, f, loud, rate=38):
    """섬유가 걸렸다 풀리는 소리: 느린 톱니 박자마다 나무 몸통이 운다."""
    n = N(sec); e = curve(n, [(a * sec, v) for a, v in loud]); p = np.cumsum(rate * (.4 + e) * (1 + .35 * wander(n, r, 6))) / SR; hit = np.diff(np.floor(p), prepend=0) * r.lognormal(0, .5, n); return unit(conv(conv(hit, contact(.0009)), modes(N(.2), bank(r, f, 10, t60=.06, damp=1500, kind="bar") + bank(r, f * 1.7, 6, t60=.04, damp=1500, kind="shell"))) * e)

SWELL, BURST, FALL = [(0, 0), (.12, .7), (.45, 1), (.75, .7), (1, 0)], [(0, 0), (.05, 1), (.4, .7), (1, 0)], [(0, 0), (.04, 1), (.35, .6), (.7, .3), (1, 0)]
OPEN = [(0, .1), (.2, .9), (.6, 1), (1, .15)]


# ---------- 야생 ----------
def stalker(r, s):  # 늑대만 한 네발 사냥꾼. 목관 20cm
    v, j = .20, r.uniform(.92, 1.08)
    if s == "idle": return mix((pant(r, 1.7, v, 4, .35), .7), (voice(r, .5, [(0, 95 * j), (1, 78 * j)], v, [(0, .05), (1, .1)], SWELL, .3, .5, .3, .04), .35, r.uniform(.3, .8)))
    if s == "threat": return voice(r, 1.7, [(0, 68 * j), (.3, 88 * j), (.7, 104 * j), (1, 80 * j)], v, [(0, .15), (.5, .45), (.8, .6), (1, .2)], [(0, 0), (.15, .6), (.6, 1), (.85, .8), (1, 0)], .35, .9, .5, .05, hot=1.8)
    if s == "attack": return mix((voice(r, .42, [(0, 210 * j), (.18, 430 * j), (.6, 300 * j), (1, 150 * j)], v, [(0, .2), (.2, 1), (1, .3)], BURST, .3, .6, .35, .06, hot=2.4), 1), (ticks(r, .06, 60, 1500), .4, .34))
    if s == "hurt": return voice(r, r.uniform(.28, .42), [(0, 480 * j), (.15, 900 * j), (.5, 760 * j), (1, 380 * j)], v, [(0, .3), (.2, .9), (1, .4)], FALL, .18, .2, .15, .05, hot=1.5)
    return mix((voice(r, 1.5, [(0, 620 * j), (.1, 760 * j), (.4, 420 * j), (1, 130 * j)], v, [(0, .8), (.4, .6), (1, .1)], [(0, 0), (.04, 1), (.3, .7), (.55, .3), (.7, .35), (1, 0)], .4, .4, .4, .07, hot=1.4), 1), (pant(r, .9, v, 1, .2), .25, 1.2), (thud(r, .7), .5, .9))

def hulkback(r, s):  # 코끼리보다 큰 초식수. 목관 1.1m, 성대가 아주 느리다
    v, j = 1.1, r.uniform(.93, 1.07)
    if s == "idle": return mix((voice(r, 2.4, [(0, 21 * j), (.4, 27 * j), (1, 19 * j)], v, [(0, .05), (.5, .2), (1, .05)], SWELL, .25, .15, 0, .03, .7), 1), (snort(r, .7, .5), .35, 1.7))
    if s == "threat": return mix((voice(r, 2.5, [(0, 48 * j), (.25, 82 * j), (.6, 96 * j), (1, 45 * j)], v, OPEN, SWELL, .3, .7, .35, .04, hot=2.0), 1), (snort(r, .8, .5), .4, 2.1))
    if s == "attack": return mix((snort(r, .7, .45), .6), (voice(r, .9, [(0, 60 * j), (.2, 118 * j), (1, 58 * j)], v, [(0, .2), (.2, 1), (1, .3)], BURST, .35, .9, .4, .06, hot=2.6), 1, .1))
    if s == "hurt": return voice(r, .85, [(0, 90 * j), (.2, 150 * j), (1, 70 * j)], v, [(0, .4), (.3, 1), (1, .2)], FALL, .3, .5, .3, .05, hot=1.8)
    return mix((voice(r, 2.9, [(0, 110 * j), (.15, 125 * j), (.6, 52 * j), (1, 18 * j)], v, [(0, .9), (.5, .5), (1, .05)], [(0, 0), (.05, 1), (.4, .75), (.75, .4), (1, 0)], .45, .6, .4, .06, hot=1.8), 1), (thud(r, 3.5), 1.1, 2.2), (unit(grains(N(.6), r, 1500 * decay(N(.6), .5, .03), 500, 3500, .005)), .2, 2.22))

def burrower(r, s):  # 목이 없는 긴 근육 관. 모래와 이빨 고리, 뱃속 기체
    sand = lambda sec, loud: unit(grains(N(sec), r, 4500 * np.maximum(curve(N(sec), [(a * sec, v) for a, v in loud]), 0), 600, 4500, .003, .9))
    if s == "idle": return mix((sand(1.8, SWELL), .7), (unit(lp(noise(N(1.8), r, -5), 160) * curve(N(1.8), [(0, 0), (.9, 1), (1.8, 0)])), .7), (wetness(r, 1.4, 14, 90, 300, SWELL), .3, .2))
    if s == "threat": return mix((hush(r, 1.6, 1500, SWELL, 1.0, .5), .9), (ticks(r, 1.5, 34, 900, .012, .8, SWELL), .8, .05), (voice(r, 1.5, [(0, 30), (.5, 42), (1, 28)], .75, [(0, .2), (.5, .7), (1, .2)], SWELL, .8, .8, .3, .15, .8, damp=1.8), .7))
    if s == "attack": return mix((sand(.5, BURST), .6), (tear(r, .3, 2200, 350, .2, 1.2), .8), (thud(r, 1.8), .9), (hush(r, .55, 900, BURST, 1.1, .8), .8), (ticks(r, .12, 80, 800, .014), .8, .28))
    if s == "hurt": return mix((hush(r, .5, 1200, FALL, .9, 1.2), .9), (wetness(r, .4, 120, 150, 700, FALL), .7), (thud(r, .8), .4))
    return mix((hush(r, 2.4, 800, [(0, 0), (.05, 1), (.3, .6), (.6, .35), (1, 0)], 1.1, 1.0), .9), (wetness(r, 2.2, 45, 80, 500, FALL), .7, .1), (thud(r, 2.2), 1, .7), (sand(1.2, FALL), .5, .72))

def skyray(r, s):  # 날개폭 3m의 썩은 고기 먹는 새 자리. 울대가 작고 목관 10cm, 매·갈매기처럼 갈라진 외침
    v, j = .10, r.uniform(.93, 1.07); cry = lambda sec, a, b, c, hot=1.7, rough=.35: voice(r, sec, [(0, a * j), (.12, b * j), (.45, b * .93 * j), (1, c * j)], v, [(0, .3), (.2, 1), (.7, .8), (1, .3)], [(0, 0), (.06, 1), (.5, .85), (.85, .45), (1, 0)], .3, rough, .2, .035, .5, hot)
    if s == "idle": return mix((flap(r, 1.6, 2.2, 420), .8), (cry(.35, 620, 780, 560, 1.2), .3, r.uniform(.3, .9)))
    if s == "threat": return mix((cry(.95, 900, 1480, 760), 1), (cry(.55, 850, 1300, 700), .7, 1.02))
    if s == "attack": return mix((cry(.55, 1100, 1750, 820, 2.4, .7), 1), (hush(r, .7, 900, SWELL, .9), .5))
    if s == "hurt": return cry(.26, 1300, 1900, 900, 2.0, .8)
    return mix((cry(1.1, 1350, 1600, 380, 1.8, .8), 1), (flap(r, 1.1, 6, 500), .5, .4), (thud(r, .5), .4, 1.45))

def scuttler(r, s):  # 고양이보다 작은 벌레. 비비기와 다리 끝
    if s == "idle": return mix((ticks(r, 1.3, 26, 3600, .003, .9), .8), (rasp(r, 1.0, 210, 4300, SWELL, 5), .25, .2))
    if s == "threat": return rasp(r, 1.1, 330, 4000, [(0, 0), (.1, .7), (.8, 1), (1, 0)], 13)
    if s == "attack": return mix((rasp(r, .28, 420, 4600, BURST), .8), (ticks(r, .1, 110, 2600, .004), .7, .16))
    if s == "hurt": return rasp(r, .2, 560, 5200, FALL, 0)
    return mix((rasp(r, .7, 380, 4700, FALL, 17), .7), (ticks(r, .08, 90, 1900, .008), .9, .1), (wetness(r, .4, 60, 500, 1800, FALL), .5, .12), (ticks(r, .6, 14, 3400, .003), .4, .5))

def crystalback(r, s):  # 등에 광물이 자란 게. 수정 조각이 부딪히고, 집게가 물리고, 아가미가 거품을 낸다
    gem = lambda sec, rate, loud: ticks_gem(r, sec, rate, loud); claw = lambda: mix((clack(r, 760 * r.uniform(.9, 1.1), .035, .0006, 210, 1.1), 1), (thud(r, .5), .5))
    if s == "idle": return mix((wetness(r, 1.6, 38, 500, 1600, SWELL), .5), (gem(1.6, 5, SWELL), .4), (ticks(r, 1.5, 7, 900, .012), .5))
    if s == "threat": return mix((claw(), 1, .05), (claw(), .9, .33), (claw(), 1, .58), (gem(1.4, 26, SWELL), .5), (rasp(r, 1.3, 85, 1100, SWELL, 6), .6, .05))
    if s == "attack": return mix((rasp(r, .25, 120, 1000, BURST), .5), (claw(), 1.2, .2), (gem(.6, 40, FALL), .45, .2))
    if s == "hurt": return mix((rasp(r, .4, 150, 1300, FALL), .8), (gem(.5, 45, FALL), .6), (thud(r, .5), .4))
    return mix((rasp(r, 1.3, 95, 900, FALL, 9), .8), (wetness(r, 1.6, 90, 250, 1300, FALL), .6, .2), (thud(r, 1.4), .9, .95), (gem(1.2, 60, FALL), .7, .95))

def ticks_gem(r, sec, rate, loud):
    n = N(sec); w = rate * np.maximum(curve(n, [(a * sec, v) for a, v in loud]), 0); y = np.zeros(n)
    for i in np.flatnonzero(r.random(n) < w / SR): f = r.uniform(1700, 4200); x = strike(N(.18), r, [(f * k, .14 / k * r.uniform(.6, 1.2), a) for k, a in ((1, 1), (1.62, .7), (2.37, .5), (3.4, .35))], .00012, .2) * r.lognormal(-.4, .6); b = min(n, i + len(x)); y[i:b] += x[:b - i]
    return unit(y + 1e-9 * r.standard_normal(n))

def lurker(r, s):  # 식물 닮은 붙박이. 줄기의 삐걱임과 잎, 젖은 입
    leaf = lambda sec, loud: hush(r, sec, 3400, loud, .9, 1.3)
    if s == "idle": return mix((creak(r, 2.0, 210, SWELL, 11), .6), (leaf(1.8, SWELL), .35, .1))
    if s == "threat": return mix((creak(r, 1.4, 170, [(0, 0), (.3, .5), (.9, 1), (1, 0)], 34), 1), (leaf(1.4, SWELL), .6), (wetness(r, 1.1, 26, 180, 700, SWELL), .4, .2))
    if s == "attack": return mix((hush(r, .3, 1100, SWELL, .7), .8), (leaf(.5, BURST), .6, .05), (tear(r, .1, 4500, 1200, .05, 1), .8, .2), (thud(r, .7), .7, .2), (wetness(r, .3, 120, 250, 1100, FALL), .5, .22))
    if s == "hurt": return mix((creak(r, .45, 300, FALL, 70), .9), (wetness(r, .4, 110, 300, 1200, FALL), .5), (leaf(.4, FALL), .5))
    return mix((creak(r, 2.0, 150, FALL, 42), 1), (leaf(1.8, FALL), .6, .3), (wetness(r, 1.6, 55, 120, 700, FALL), .5, .3), (thud(r, 1.5), .8, 1.5))

def sporebag(r, s):  # 기체 주머니. 얇은 막이 떨리며 구멍으로 샌다
    leak = lambda sec, f, loud, rough=.5: voice(r, sec, f, .33, [(0, .1), (.5, .35), (1, .1)], loud, .7, rough, .5, .10, .85, damp=2.5)
    if s == "idle": return mix((hush(r, 2.0, 700, SWELL, .9, .35), .5), (leak(1.4, [(0, 58), (.5, 70), (1, 52)], SWELL, .3), .5, .3))
    if s == "threat": return mix((leak(1.3, [(0, 70), (.6, 125), (1, 105)], SWELL), .8), (hush(r, 1.4, 2400, [(0, 0), (.8, 1), (1, 0)], .7, .4), .6))
    if s == "attack": return mix((leak(.5, [(0, 110), (.8, 260), (1, 280)], [(0, 0), (.7, 1), (1, .3)]), .7), (hush(r, .5, 3000, [(0, .1), (.8, 1), (1, 0)], .7), .6))
    if s == "hurt": return mix((leak(.35, [(0, 210), (.2, 260), (1, 90)], FALL, .8), .8), (hush(r, .4, 2800, FALL, .8), .5))
    return mix((tear(r, .15, 3200, 500, .08, 1), 1), (push(r, 190, 70, .1, .9), .9), (hush(r, 1.3, 2000, FALL, 1.1, .8), .6, .01), (leak(.9, [(0, 240), (.3, 130), (1, 45)], FALL, .9), .5, .02), (wetness(r, .7, 80, 300, 1400, FALL), .4, .04))

def brachiator(r, s):  # 큰 유인원 몸집. 목관 17cm에 목주머니
    v, j = .17, r.uniform(.93, 1.07); hoot = lambda sec, a, b, hot=1.2: voice(r, sec, [(0, a * j), (.4, b * j), (1, a * .85 * j)], v, [(0, .1), (.5, .35), (1, .1)], [(0, 0), (.15, 1), (.6, .8), (1, 0)], .25, .1, 0, .015, .65, hot)
    if s == "idle": return mix((pant(r, 1.0, v, 3, .3), .4), (hoot(.2, 170, 210), .6, .9), (hoot(.22, 160, 230), .8, 1.25))
    if s == "threat": return mix(*[(hoot(.16 + .02 * i, 190 + 45 * i, 260 + 70 * i, 1.2 + .2 * i), .4 + .12 * i, .24 * i) for i in range(5)], (voice(r, .75, [(0, 520 * j), (.2, 880 * j), (.7, 760 * j), (1, 420 * j)], v, OPEN, BURST, .3, .6, .4, .07, hot=2.2), 1, 1.2))
    if s == "attack": return voice(r, .6, [(0, 420 * j), (.15, 980 * j), (.6, 820 * j), (1, 400 * j)], v, OPEN, BURST, .35, .7, .45, .09, hot=2.8)
    if s == "hurt": return voice(r, .34, [(0, 700 * j), (.2, 1150 * j), (1, 520 * j)], v, [(0, .4), (.2, 1), (1, .4)], FALL, .25, .4, .25, .06, hot=1.8)
    return mix((voice(r, 1.3, [(0, 900 * j), (.1, 1050 * j), (.45, 480 * j), (1, 150 * j)], v, [(0, 1), (.5, .6), (1, .1)], FALL, .4, .5, .4, .08, hot=1.7), 1), (pant(r, .9, v, 1, .3), .3, 1.15), (thud(r, .8), .6, 1.3))

def apex(r, s):  # 11m 포식자. 목관 1.5m, 악어처럼 물이 떨리는 낮은 울림에 사자의 거친 겹울림
    v, j = 1.45, r.uniform(.94, 1.06); chest = lambda sec, loud: voice(r, sec, [(0, 22), (.5, 30), (1, 20)], 1.9, [(0, .1), (.5, .3), (1, .1)], loud, .3, .3, .2, .05, .75)
    if s == "idle": return mix((chest(2.2, SWELL), 1), (pant(r, 2.2, .95, 1, .3), .5, .2))
    if s == "threat": return mix((voice(r, 3.0, [(0, 42 * j), (.2, 88 * j), (.55, 104 * j), (1, 36 * j)], v, OPEN, [(0, 0), (.12, .7), (.4, 1), (.7, .85), (1, 0)], .5, 1.1, .5, .08, hot=3.2, bright=.15), 1), (voice(r, 2.6, [(0, 150 * j), (.4, 230 * j), (1, 110 * j)], .62, OPEN, SWELL, .5, .9, .5, .13, hot=1.8), .35, .15), (chest(3.0, SWELL), .5))
    if s == "attack": return mix((voice(r, 1.0, [(0, 70 * j), (.18, 150 * j), (1, 62 * j)], v, [(0, .3), (.2, 1), (1, .2)], BURST, .5, 1.1, .5, .1, hot=3.2, bright=.15), 1), (clack(r, 420, .06, .0012, 130, 1.3), .5, .62), (thud(r, 2), .5, .62))
    if s == "hurt": return voice(r, .9, [(0, 95 * j), (.15, 185 * j), (1, 70 * j)], v, [(0, .5), (.2, 1), (1, .3)], FALL, .4, .8, .4, .08, hot=2.4)
    return mix((voice(r, 3.4, [(0, 150 * j), (.08, 170 * j), (.5, 62 * j), (1, 17 * j)], v, [(0, 1), (.5, .6), (1, .05)], [(0, 0), (.03, 1), (.35, .8), (.7, .45), (1, 0)], .55, .9, .5, .1, hot=2.4), 1), (thud(r, 5), 1.2, 2.6), (pant(r, 1.4, 1.2, 1, .2), .35, 2.7))


# ---------- 군체: 목이 둘, 갑각이 늘 따라 운다 ----------
def hive(r, sec, f0, vtl, mouth, loud, **k): k.setdefault("twin", r.uniform(.08, .14)); return voice(r, sec, f0, vtl, mouth, loud, **k)

def runner(r, s):  # 개만 한 돌격체. 빠르고 높게 갈라진다
    v, j = .13, r.uniform(.93, 1.07)
    if s == "idle": return mix((ticks(r, 1.2, 17, 1700, .008, .9), .8), (hive(r, .6, [(0, 120 * j), (1, 95 * j)], v, [(0, .1), (1, .2)], SWELL, breath=.4, rough=.5, sub=.5, jitter=.06), .4, .3))
    if s == "threat": return mix((hive(r, .95, [(0, 230 * j), (.4, 380 * j), (.8, 440 * j), (1, 260 * j)], v, OPEN, SWELL, breath=.4, rough=1.0, sub=.5, jitter=.08, hot=2.0), 1), (ticks(r, .95, 32, 1900, .007, .5), .5))
    if s == "attack": return mix((hive(r, .32, [(0, 360 * j), (.2, 690 * j), (1, 300 * j)], v, [(0, .3), (.2, 1), (1, .4)], BURST, breath=.4, rough=.8, sub=.45, jitter=.09, hot=2.6), 1), (ticks(r, .07, 90, 1500, .01), .6, .22))
    if s == "hurt": return hive(r, .24, [(0, 620 * j), (.2, 860 * j), (1, 420 * j)], v, [(0, .5), (1, .6)], FALL, breath=.35, rough=.6, sub=.4, jitter=.1, hot=2.0)
    return mix((hive(r, .8, [(0, 700 * j), (.2, 560 * j), (1, 110 * j)], v, [(0, .9), (1, .1)], FALL, breath=.5, rough=.9, sub=.5, jitter=.12, hot=1.8), 1), (ticks(r, .7, 45, 1500, .01, .4, FALL), .6, .3), (wetness(r, .7, 60, 250, 1200, FALL), .4, .3), (thud(r, .5), .4, .55))

def warrior(r, s):  # 사람보다 큰 두 발. 목 안쪽에서 낮게 말하듯 끊는다
    v, j = .24, r.uniform(.94, 1.06); word = lambda sec, f, m0, m1: hive(r, sec, [(0, f * 1.1 * j), (.5, f * j), (1, f * .85 * j)], v, [(0, m0), (1, m1)], [(0, 0), (.15, 1), (.7, .8), (1, 0)], breath=.3, rough=.5, sub=.3, jitter=.03, hot=1.4)
    if s == "idle": return mix((word(.28, 82, .1, .4), .8), (word(.2, 92, .5, .15), .6, .36), (ticks(r, .4, 22, 1250, .010, .5), .7, .65), (word(.34, 74, .3, .1), .7, 1.1))
    if s == "threat": return mix((hive(r, 1.35, [(0, 88 * j), (.4, 128 * j), (.8, 142 * j), (1, 84 * j)], v, OPEN, SWELL, breath=.35, rough=.9, sub=.45, jitter=.05, hot=2.2), 1), (ticks(r, .5, 28, 1200, .011, .3), .5, 1.2))
    if s == "attack": return hive(r, .5, [(0, 130 * j), (.2, 220 * j), (1, 105 * j)], v, [(0, .3), (.25, 1), (1, .3)], BURST, breath=.35, rough=.8, sub=.4, jitter=.06, hot=2.5)
    if s == "hurt": return mix((hive(r, .36, [(0, 180 * j), (.2, 265 * j), (1, 120 * j)], v, [(0, .4), (.3, .9), (1, .3)], FALL, breath=.35, rough=.6, sub=.4, jitter=.07, hot=1.9), 1), (ticks(r, .1, 70, 1300, .01), .4, .02))
    return mix((hive(r, 1.7, [(0, 230 * j), (.12, 250 * j), (.5, 120 * j), (1, 48 * j)], v, [(0, 1), (.5, .5), (1, .05)], FALL, breath=.5, rough=.9, sub=.5, jitter=.09, hot=1.8), 1), (wetness(r, 1.2, 50, 180, 800, FALL), .4, .5), (thud(r, 1), .8, 1.35), (ticks(r, .4, 25, 1100, .012, .2, FALL), .5, 1.36))

def spitter(r, s):  # 산을 채운 주머니가 출렁이는 포격수
    v = .5
    if s == "idle": return mix((wetness(r, 1.9, 30, 110, 520, SWELL), 1), (hive(r, 1.2, [(0, 44), (1, 38)], v, [(0, .1), (1, .1)], SWELL, breath=.4, rough=.4, sub=.3), .4, .3))
    if s == "threat": return mix((hive(r, 1.5, [(0, 52), (.6, 80), (1, 60)], v, [(0, .1), (.6, .7), (1, .3)], SWELL, breath=.5, rough=.9, sub=.4, jitter=.07, hot=1.8), .9), (wetness(r, 1.5, 85, 160, 800, SWELL), .7))
    if s == "attack": return mix((hive(r, .4, [(0, 60), (.7, 125), (1, 90)], v, [(0, .05), (.7, .9), (1, 1)], [(0, 0), (.6, 1), (1, 0)], breath=.8, rough=.9, sub=.4, jitter=.1, hot=1.8), .8), (tear(r, .3, 2400, 500, .16, 1.0), .9, .28), (wetness(r, .5, 170, 220, 1200, FALL), .7, .28), (push(r, 160, 70, .09, .8), .7, .28))
    if s == "hurt": return mix((hive(r, .5, [(0, 110), (.2, 165), (1, 70)], v, [(0, .4), (.3, .9), (1, .2)], FALL, breath=.5, rough=.8, sub=.4, jitter=.08, hot=1.8), 1), (wetness(r, .5, 110, 200, 900, FALL), .6))
    return mix((hive(r, 1.8, [(0, 150), (.3, 90), (1, 32)], v, [(0, .9), (1, .1)], FALL, breath=.6, rough=1.0, sub=.5, jitter=.1, hot=1.7), .8), (wetness(r, 2.2, 120, 90, 700, FALL), .9, .3), (thud(r, 2.2), .9, 1.1), (hush(r, 1.6, 2600, FALL, .8, .4), .35, 1.1))

def watcher(r, s):  # 떠 있는 정찰체. 빈 몸통이 나팔이 되어 멀리 가는 부름
    v = .62; call = lambda sec, a, b, c, hot=1.3: hive(r, sec, [(0, a), (.3, b), (.7, b * 1.04), (1, c)], v, [(0, .05), (.4, .5), (.8, .4), (1, .05)], [(0, 0), (.2, .8), (.6, 1), (1, 0)], breath=.6, rough=.35, sub=.2, jitter=.03, oq=.6, hot=hot, twin=.07)
    if s == "idle": return mix((call(1.7, 105, 128, 98), .8), (hush(r, 1.9, 600, SWELL, .8, .4), .3))
    if s == "threat": return mix((call(1.0, 150, 215, 190, 1.6), .9), (call(1.3, 190, 300, 205, 1.8), 1, .9))
    if s == "attack": return mix((call(2.2, 180, 390, 320, 2.2), 1), (call(1.9, 240, 520, 300, 1.8), .45, .25), (ticks(r, 1.6, 20, 1500, .009, .6, SWELL), .25, .2))
    if s == "hurt": return hive(r, .4, [(0, 380), (.2, 520), (1, 230)], v * .7, [(0, .3), (.3, .7), (1, .2)], FALL, breath=.3, rough=.5, sub=.3, jitter=.06, hot=1.6)
    return mix((call(1.8, 420, 330, 70, 1.6), 1), (hush(r, 1.6, 1100, FALL, 1.0, .8), .5, .2), (wetness(r, .8, 60, 200, 900, FALL), .4, 1.2), (thud(r, .8), .6, 1.7))

def siege(r, s):  # 7m 돌파체. 갑옷판이 갈리고, 두 목이 아주 낮게 어긋난다
    v, j = 1.05, r.uniform(.94, 1.06); plates = lambda sec, loud: unit(scrape(N(sec), r, bank(r, 230, 12, t60=.07, damp=900, kind="shell"), np.maximum(curve(N(sec), [(a * sec, b) for a, b in loud]), 0), 260, .0015))
    if s == "idle": return mix((hive(r, 2.2, [(0, 26 * j), (.5, 33 * j), (1, 24 * j)], v, [(0, .05), (.5, .2), (1, .05)], SWELL, breath=.35, rough=.4, sub=.3, jitter=.04), 1), (plates(1.6, SWELL), .5, .4))
    if s == "threat": return mix((hive(r, 2.5, [(0, 46 * j), (.35, 74 * j), (.7, 84 * j), (1, 40 * j)], v, OPEN, SWELL, breath=.5, rough=1.1, sub=.5, jitter=.08, hot=3.0, bright=.1), 1), (plates(2.2, SWELL), .45, .1))
    if s == "attack": return mix((hive(r, 1.0, [(0, 62 * j), (.2, 112 * j), (1, 54 * j)], v, [(0, .3), (.2, 1), (1, .2)], BURST, breath=.5, rough=1.0, sub=.5, jitter=.09, hot=3.0, bright=.1), 1), (plates(.8, BURST), .5), (thud(r, 2.5), .7, .35))
    if s == "hurt": return mix((hive(r, .8, [(0, 80 * j), (.2, 130 * j), (1, 58 * j)], v, [(0, .4), (.3, .9), (1, .2)], FALL, breath=.4, rough=.9, sub=.5, jitter=.08, hot=2.2), 1), (plates(.4, FALL), .5))
    return mix((hive(r, 2.9, [(0, 120 * j), (.1, 130 * j), (.5, 55 * j), (1, 18 * j)], v, [(0, 1), (.5, .5), (1, .05)], FALL, breath=.6, rough=1.0, sub=.5, jitter=.1, hot=2.2), 1), (thud(r, 4.5), 1.2, 2.1), (plates(1.2, FALL), .7, 2.1), (ticks(r, 1.0, 30, 700, .02, .3, FALL), .5, 2.2))

def overseer(r, s):  # 말하는 지성. 여러 목이 화음처럼 겹치고 공명이 말소리처럼 움직인다
    v = .30
    def speak(sec, f, shape, hot=1.3):
        k = len(shape); mouth = [(i / (k - 1), m) for i, m in enumerate(shape)]; loud = [(0, 0)] + [((i + .5) / k, .55 + .45 * ((i * 7) % 3) / 2) for i in range(k)] + [(1, 0)]; line = [(0, f * 1.04), (.3, f * .96), (.6, f * 1.1), (1, f * .8)]; return mix(*[(voice(r, sec, [(t, q * m) for t, q in line], v * (1 + .1 * i), mouth, loud, .45, .4, .25, .035, .6, hot, twin=.05), g, .012 * i) for i, (m, g) in enumerate(((1, 1), (1.5, .55), (.5, .8)))])
    if s == "idle": return mix((speak(1.1, 96, (.2, .7, .3, .9, .2)), .9), (speak(.8, 90, (.5, .2, .8, .1)), .8, 1.3))
    if s == "threat": return mix((speak(1.7, 122, (.3, 1, .4, 1, .7, .2), 1.8), 1), (hush(r, 1.7, 2600, SWELL, .8, .5), .15))
    if s == "attack": return speak(.6, 165, (.2, 1, .8, .3), 2.4)
    if s == "hurt": return mix((speak(.45, 200, (.6, 1, .4), 1.8), 1), (ticks(r, .1, 60, 1000, .014), .4))
    return mix((speak(2.4, 185, (1, .8, .9, .4, .5, .2, .05), 1.7), 1), (hush(r, 1.8, 1500, FALL, 1.2, .6), .3, .8), (thud(r, 1.8), .9, 2.0), (ticks(r, .7, 32, 900, .015, .3, FALL), .5, 2.02))

def builder(r, s):  # 순한 일꾼. 부드러운 딱딱임과 작은 떨림
    v = .11; trill = lambda sec, f, loud: unit(voice(r, sec, [(0, f), (.5, f * 1.12), (1, f * .92)], v, [(0, .1), (.5, .3), (1, .1)], loud, .9, .7, .35, .07, .55, twin=.11) * (.6 + .4 * np.sin(2 * np.pi * 23 * T(N(sec)))))
    if s == "idle": return mix((ticks(r, 1.4, 13, 1150, .012, .8), .8), (trill(.5, 270, SWELL), .35, r.uniform(.3, .8)))
    if s == "threat": return mix((ticks(r, .9, 40, 1300, .010, .4), .8), (trill(.7, 420, SWELL), .6, .1))
    if s == "attack": return mix((ticks(r, .12, 80, 1000, .014), .9), (trill(.25, 480, BURST), .6))
    if s == "hurt": return hive(r, .3, [(0, 520), (.2, 780), (1, 430)], v, [(0, .2), (.3, .6), (1, .2)], FALL, breath=.3, rough=.3, sub=.2, jitter=.05, hot=1.4)
    return mix((hive(r, .9, [(0, 640), (.3, 480), (1, 170)], v, [(0, .6), (1, .1)], FALL, breath=.45, rough=.5, sub=.3, jitter=.07, hot=1.4), 1), (ticks(r, .8, 26, 1050, .014, .4, FALL), .6, .4), (thud(r, .5), .35, .7))

def mimic(r, s):  # 숨어 다니는 침투체. 떨림 없는 속삭임, 사람 숨과 닮았는데 박자가 틀렸다
    v = .175
    if s == "idle":
        n = N(1.5); m = curve(n, [(0, .2), (.3, .8), (.6, .1), (.9, .9), (1.2, .3), (1.5, .5)]); x = tract(noise(n, r, -2), v, m, 1.1); return mix((unit(level(x) * np.clip(curve(n, [(0, 0), (.15, 1), (.42, .2), (.55, .9), (.95, .5), (1.1, 1), (1.5, 0)]), 0, 1)), 1), (ticks(r, 1.3, 8, 2100, .006), .3, .1))
    if s == "threat": return mix((hush(r, 1.1, 2300, SWELL, .7, .7), .7), (hive(r, 1.1, [(0, 105), (.6, 165), (1, 120)], v, [(0, .3), (.5, .9), (1, .3)], SWELL, breath=1.0, rough=.8, sub=.5, jitter=.08, hot=1.5), .8), (ticks(r, 1, 24, 2000, .007, .7), .4))
    if s == "attack": return mix((hive(r, .38, [(0, 260), (.2, 540), (1, 240)], v, [(0, .3), (.2, 1), (1, .4)], BURST, breath=.9, rough=.8, sub=.45, jitter=.1, hot=2.2), 1), (hush(r, .3, 1300, SWELL, .6), .5))
    if s == "hurt": return hive(r, .32, [(0, 400), (.2, 620), (1, 280)], v, [(0, .4), (.3, .9), (1, .4)], FALL, breath=.7, rough=.6, sub=.4, jitter=.09, hot=1.7)
    return mix((hive(r, 1.2, [(0, 520), (.2, 430), (1, 95)], v, [(0, 1), (.5, .5), (1, .1)], FALL, breath=1.0, rough=.8, sub=.5, jitter=.1, hot=1.5), 1), (pant(r, 1.0, v, 1, .5), .4, 1.0), (thud(r, .7), .5, .95), (ticks(r, .5, 20, 1700, .008, .3, FALL), .4, 1.0))


def longarm(r, s):  # 비탈등: 말보다 큰 순한 초식수. 긴 주둥이가 콧소리를 낸다. 낮은 콧노래와 놀란 나팔
    v, j = .72, r.uniform(.93, 1.07)
    if s == "idle": return mix((voice(r, 2.0, [(0, 44 * j), (.35, 58 * j), (.7, 52 * j), (1, 40 * j)], v, [(0, .02), (.5, .08), (1, .02)], SWELL, .2, .08, 0, .02, .7), 1), (snort(r, .5, .4), .3, 1.5))
    if s == "threat": return mix((voice(r, 1.7, [(0, 90 * j), (.2, 190 * j), (.55, 230 * j), (1, 120 * j)], v, OPEN, SWELL, .3, .35, .15, .03, hot=1.8), 1), (snort(r, .5, .35), .5, 1.45))
    if s == "attack": return mix((voice(r, .7, [(0, 130 * j), (.2, 260 * j), (1, 120 * j)], v, [(0, .3), (.2, 1), (1, .3)], BURST, .3, .6, .3, .05, hot=2.2), 1), (thud(r, 1.6), .6, .3))
    if s == "hurt": return voice(r, .6, [(0, 220 * j), (.25, 330 * j), (1, 150 * j)], v, [(0, .5), (.3, 1), (1, .3)], FALL, .3, .4, .2, .04, hot=1.7)
    return mix((voice(r, 2.2, [(0, 240 * j), (.15, 210 * j), (.6, 95 * j), (1, 34 * j)], v, [(0, .9), (.5, .4), (1, .05)], FALL, .45, .4, .3, .05, hot=1.5), 1), (thud(r, 2.6), 1, 1.6))

def sheller(r, s):  # 껍질지기: 성대가 없다. 등딱지 밑 빈 방을 배로 두드려 북처럼 울린다. 무리가 이 박자로 모인다
    v, j = .55, r.uniform(.94, 1.06); drum = lambda big, f: mix((push(r, f * j, f * .62 * j, .22, .9), 1), (strike(N(.4), r, [(f * 2.3 * j, .16, 1), (f * 3.7 * j, .1, .6), (f * 5.2 * j, .06, .35)], .0008, .15), .35 * big))
    if s == "idle": return mix((drum(.5, 78), .8), (drum(.4, 70), .5, .5), (ticks(r, 1.6, 9, 800, .012, .7, SWELL), .35, .2))
    if s == "threat": return mix(*[(drum(1, 92 + 5 * i), .7 + .07 * i, .05 + .26 * i - .012 * i * i) for i in range(6)], (creak(r, 1.5, 420, SWELL), .35))
    if s == "attack": return mix((drum(1.2, 120), 1), (hush(r, .5, 700, BURST, .9), .6), (creak(r, .3, 600, BURST), .5, .1))
    if s == "hurt": return mix((hush(r, .55, 1100, FALL, .8, .9), .9), (creak(r, .4, 700, FALL), .6), (drum(.7, 105), .5))
    return mix((hush(r, 1.9, 620, FALL, 1.0, .8), .9), (drum(1, 82), .7), (drum(.7, 62), .6, .7), (thud(r, 2), .9, 1.3), (creak(r, 1.0, 380, FALL), .4, .9))

def basker(r, s):  # 볕뱀: 7m 뱀. 긴 허파 하나로 끊지 않고 내뿜는다. 펼친 갈비가 딱딱 맞부딪힌다
    ribs = lambda sec, rate, loud: ticks(r, sec, rate, 1250, .009, .5, loud)
    if s == "idle": return mix((hush(r, 1.8, 1700, SWELL, .6, .3), .5), (unit(lp(noise(N(1.8), r, -5), 220) * curve(N(1.8), [(0, 0), (.8, 1), (1.8, 0)])), .4))
    if s == "threat": return mix((hush(r, 2.1, 2600, [(0, 0), (.15, .8), (.8, 1), (1, 0)], .75, .45), 1), (hush(r, 2.0, 900, SWELL, .6, .3), .5), (ribs(1.8, 24, SWELL), .6, .15))
    if s == "attack": return mix((hush(r, .45, 3200, BURST, .9, .3), 1), (tear(r, .2, 1900, 500, .15, 1.0), .5, .12), (thud(r, .9), .6, .2), (ribs(.15, 70, BURST), .5, .2))
    if s == "hurt": return mix((hush(r, .4, 2800, FALL, .7, 1.1), 1), (ribs(.3, 50, FALL), .5))
    return mix((hush(r, 2.0, 1900, FALL, .9, .9), 1), (ribs(1.4, 30, FALL), .6, .2), (thud(r, 1.4), .8, 1.1), (wetness(r, 1.0, 24, 150, 600, FALL), .4, .9))

def onearm(r, s):  # 외팔이: 비탈등의 목이 남아 있다. 콧노래가 두 목으로 갈라지고, 옆구리의 입이 따로 헐떡인다
    v, j = .82, r.uniform(.93, 1.07); side = lambda sec, n: pant(r, sec, .3, n, .8)
    if s == "idle": return mix((hive(r, 2.0, [(0, 38 * j), (.35, 50 * j), (1, 33 * j)], v, [(0, .02), (.5, .15), (1, .03)], SWELL, breath=.35, rough=.4, sub=.4, jitter=.05), 1), (side(1.8, 3), .45, .15), (wetness(r, 1.6, 26, 180, 800, SWELL), .3, .2))
    if s == "threat": return mix((hive(r, 2.1, [(0, 62 * j), (.25, 140 * j), (.6, 165 * j), (1, 70 * j)], v, OPEN, SWELL, breath=.45, rough=1.0, sub=.5, jitter=.07, hot=2.8, bright=.1), 1), (hive(r, 1.2, [(0, 210 * j), (.5, 300 * j), (1, 190 * j)], .28, OPEN, SWELL, breath=.7, rough=.9, sub=.5, jitter=.1, hot=1.8), .4, .55))
    if s == "attack": return mix((hive(r, .95, [(0, 90 * j), (.2, 175 * j), (1, 75 * j)], v, [(0, .3), (.2, 1), (1, .3)], BURST, breath=.4, rough=1.0, sub=.5, jitter=.08, hot=3.0, bright=.1), 1), (hush(r, .5, 500, SWELL, 1.0), .5, .1), (thud(r, 3), .8, .5))
    if s == "hurt": return mix((hive(r, .65, [(0, 150 * j), (.2, 250 * j), (1, 100 * j)], v, [(0, .5), (.3, 1), (1, .2)], FALL, breath=.45, rough=.8, sub=.5, jitter=.09, hot=2.2), 1), (wetness(r, .5, 80, 200, 900, FALL), .5))
    return mix((hive(r, 2.4, [(0, 210 * j), (.15, 180 * j), (.55, 80 * j), (1, 24 * j)], v, [(0, 1), (.5, .5), (1, .05)], FALL, breath=.6, rough=1.0, sub=.5, jitter=.1, hot=2.2), 1), (side(1.8, 2), .5, 1.2), (thud(r, 3.6), 1.1, 1.6), (wetness(r, 1.4, 50, 120, 600, FALL), .5, 1.0))

def molter(r, s):  # 허물벗이: 빈 껍질 속에서 젖은 새 목이 울린다. 껍질이 쪼개지는 소리가 늘 섞인다
    v, j = .4, r.uniform(.93, 1.07); split = lambda sec, loud, f=520: creak(r, sec, f, loud)
    if s == "idle": return mix((split(1.6, SWELL, 360), .5), (hive(r, 1.2, [(0, 70 * j), (1, 58 * j)], v, [(0, .1), (.5, .3), (1, .1)], SWELL, breath=.6, rough=.5, sub=.5, jitter=.08), .7, .3), (wetness(r, 1.6, 34, 220, 1100, SWELL), .45))
    if s == "threat": return mix((hive(r, 1.6, [(0, 120 * j), (.35, 240 * j), (.7, 290 * j), (1, 130 * j)], v, OPEN, SWELL, breath=.6, rough=1.0, sub=.5, jitter=.1, hot=2.4), 1), (split(1.5, SWELL), .55, .05), (ticks(r, 1.4, 28, 1100, .012, .5, SWELL), .4, .1))
    if s == "attack": return mix((hive(r, .5, [(0, 230 * j), (.2, 430 * j), (1, 190 * j)], v, [(0, .3), (.2, 1), (1, .4)], BURST, breath=.5, rough=.9, sub=.5, jitter=.1, hot=2.6), 1), (split(.35, BURST, 800), .5, .05), (wetness(r, .4, 90, 300, 1300, FALL), .5, .15))
    if s == "hurt": return mix((split(.45, FALL, 900), .9), (hive(r, .4, [(0, 380 * j), (.2, 520 * j), (1, 240 * j)], v, [(0, .5), (1, .4)], FALL, breath=.5, rough=.7, sub=.5, jitter=.1, hot=2.0), .7))
    return mix((hive(r, 1.8, [(0, 420 * j), (.2, 330 * j), (.6, 120 * j), (1, 40 * j)], v, [(0, .9), (.5, .4), (1, .05)], FALL, breath=.8, rough=.9, sub=.5, jitter=.12, hot=1.9), 1), (split(1.3, FALL, 480), .7, .5), (wetness(r, 1.6, 80, 120, 700, FALL), .6, .4), (thud(r, 2), .9, 1.3))

def gullet(r, s):  # 배열림뱀: 9m. 배가 열리면 갈비가 하나씩 떨어지며 젖은 큰 방이 울린다
    v, j = 1.3, r.uniform(.94, 1.06); ribs = lambda sec, rate, loud: ticks(r, sec, rate, 620, .02, .4, loud)
    if s == "idle": return mix((hush(r, 2.0, 700, SWELL, .8, .3), .7), (hive(r, 1.8, [(0, 27 * j), (1, 22 * j)], v, [(0, .1), (.5, .25), (1, .1)], SWELL, breath=.5, rough=.4, sub=.4, jitter=.06), .7), (wetness(r, 1.6, 20, 100, 420, SWELL), .4))
    if s == "threat": return mix((ribs(1.5, 16, [(0, .3), (.6, 1), (1, .2)]), .8), (wetness(r, 2.0, 60, 90, 500, SWELL), .7, .1), (hive(r, 2.1, [(0, 34 * j), (.4, 62 * j), (.75, 74 * j), (1, 36 * j)], v, OPEN, SWELL, breath=1.0, rough=1.0, sub=.5, jitter=.1, hot=2.6, bright=.1), 1, .15))
    if s == "attack": return mix((hush(r, .6, 600, BURST, 1.1, .7), .8), (hive(r, .7, [(0, 60 * j), (.2, 120 * j), (1, 50 * j)], v, [(0, .4), (.2, 1), (1, .2)], BURST, breath=.8, rough=1.0, sub=.5, jitter=.1, hot=2.8), 1), (ribs(.2, 90, BURST), .9, .35), (thud(r, 2.4), .8, .38))
    if s == "hurt": return mix((hush(r, .6, 1000, FALL, 1.0, 1.1), .9), (ribs(.4, 45, FALL), .6), (wetness(r, .5, 100, 100, 500, FALL), .6))
    return mix((hush(r, 2.4, 520, FALL, 1.1, .8), .9), (hive(r, 2.0, [(0, 110 * j), (.2, 80 * j), (1, 18 * j)], v, [(0, 1), (.5, .5), (1, .05)], FALL, breath=1.0, rough=.9, sub=.5, jitter=.1, hot=1.8), .9), (ribs(1.6, 18, FALL), .6, .5), (thud(r, 3), 1, 1.4), (wetness(r, 1.8, 45, 70, 380, FALL), .6, .5))


ALL = {"wild_stalker": stalker, "wild_hulkback": hulkback, "wild_burrower": burrower, "wild_skyray": skyray, "wild_scuttler": scuttler, "wild_crystalback": crystalback, "wild_lurker": lurker, "wild_sporebag": sporebag, "wild_brachiator": brachiator, "wild_apex": apex, "wild_longarm": longarm, "wild_sheller": sheller, "wild_basker": basker,
       "hive_runner": runner, "hive_warrior": warrior, "hive_spitter": spitter, "hive_watcher": watcher, "hive_siege": siege, "hive_overseer": overseer, "hive_builder": builder, "hive_mimic": mimic, "hive_onearm": onearm, "hive_molter": molter, "hive_gullet": gullet}

def build(out):
    for name, fn in ALL.items():
        for s in STATES:
            for k in range(3): key = f"creature/{name}_{s}"; out(key, k, finish(fn(rng(f"{key}{k}"), s), .05))
