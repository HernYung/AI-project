"""탄착과 발소리. 같은 힘이라도 재료가 무르면 접촉이 길어 높은 소리가 죽고, 굳으면 짧게 부딪혀 높은 모드까지 깨운다."""
from dsp import *
from weapons import push, tear, clack


# ---------- 탄착 ----------
def dirt(r):
    n = N(.6); spray = tvnoise(n, r, lambda t, f: bump(f, 700 + 1800 * np.exp(-t / .02), 1.1) * np.exp(-6.91 * t / .16), 256); fall = grains(n, r, 1600 * env(n, [(0, 0), (.05, .4), (.14, 1), (.5, 0)]), 900, 5000, .004)
    return drive(mix((push(r, 150, 70, .06, .8), .8), (unit(spray), .9, .001), (unit(fall), .22, .02)), 1.6)

def rock(r, whine):
    n = N(.5); chips = grains(n, r, 1500 * env(n, [(0, 1), (.03, .6), (.1, .35), (.45, 0)]), 1800, 9000, .004)
    parts = [(strike(N(.12), r, bank(r, r.uniform(1300, 1900), 14, t60=.022, damp=5000), .00012, .8), 1.0), (unit(tear(r, .12, 6500, 1500, .07, 1.5)), .8), (push(r, 210, 110, .035, .6), .5), (unit(chips), .35, .004)]
    if whine:  # 튕겨 나간 탄: 뒤집히며 도는 쇳조각이 공기를 가른다. 음은 멀어지며 내려간다
        k = N(.45); t = T(k); f = r.uniform(2300, 3300) * (1 - .55 * t / .45) ; flip = .5 + .5 * np.sin(2 * np.pi * np.cumsum(70 - 60 * t) / SR); z = bp(r.standard_normal(k), 1200, 6000) * .35; c = np.sin(2 * np.pi * np.cumsum(f * (1 + .01 * wander(k, r, 80))) / SR); parts.append((unit((c * .6 + z) * (.25 + .75 * flip) * np.exp(-t / .13) * np.clip(t / .01, 0, 1)), .28, .012))
    return drive(mix(*parts), 1.6)

def metal(r):
    n = N(.8); f = r.uniform(330, 560); plate = conv(modes(n, [(q, d * r.uniform(.6, 1.2), a * r.uniform(.3, 1) * (1 + (q / 1200))) for q, d, a in bank(r, f, 34, t60=.11, damp=6000)]), contact(.00015)); hiss = grains(N(.2), r, 1800 * decay(N(.2), .15), 3000, 11000, .003)
    return drive(mix((unit(plate), 1), (unit(tear(r, .08, 9000, 3000, .035, 1.2)), 1.5), (push(r, 230, 120, .04, .5), .6), (unit(hiss), .45, .003)), 1.8)

def flesh(r):
    n = N(.35); slap = tvnoise(n, r, lambda t, f: bump(f, 380 + 1300 * np.exp(-t / .012), 1.0) * np.exp(-6.91 * t / .09), 256); wetness = bubbles(n, r, 260 * env(n, [(0, 1), (.08, .5), (.25, 0)]), 350, 1800)
    return drive(mix((push(r, 170, 75, .07, .9), 1), (unit(slap), .9), (unit(wetness), .4, .008)), 1.8)

def shell(r):
    n = N(.4); f = r.uniform(620, 900); knock = conv(modes(n, bank(r, f, 9, t60=.045, damp=2200, kind="shell")), contact(.0003)); bits = grains(n, r, 900 * env(n, [(0, 1), (.05, .5), (.3, 0)]), 900, 3800, .006)
    return drive(mix((unit(knock), 1), (unit(tear(r, .09, 4200, 1000, .045, 1.8)), .45), (push(r, 190, 90, .05, .7), .7), (unit(bits), .3, .004)), 1.8)

def bubbles(n, r, rate, lo, hi):
    """물방울 울림: 거품이 닫히며 음이 올라간다. 젖은 소리의 정체."""
    out = np.zeros(n)
    for i in np.flatnonzero(r.random(n) < np.broadcast_to(np.asarray(rate, float) / SR, n)):
        d = r.uniform(.008, .03); m = min(n - i, N(d)); t = T(m); f = np.exp(r.uniform(np.log(lo), np.log(hi))) * (1 + r.uniform(5, 25) * t); out[i:i + m] += r.lognormal(0, .7) * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-5 * t / d) * np.clip(t / .0008, 0, 1)
    return out


# ---------- 발소리 ----------
def cloth(r, sec, g=1.0):
    n = N(sec); return unit(bp(noise(n, r), 500, 4500, 1) * (1 + .6 * wander(n, r, 35)) * np.sin(np.pi * T(n) / sec) ** 1.5) * g

def press(r, ground, power):
    """발의 한 부분(뒤꿈치나 앞꿈치)이 땅을 누른다."""
    n = N(.28); thud = conv(push(r, 125, 62, .045, .35), contact(.0025))
    if ground == "sand": x = unit(grains(n, r, 9000 * env(n, [(0, .1), (.014, 1), (.05, .5), (.13, .08), (.2, 0)]), 1100, 6500, .0016, .8)); y = unit(tvnoise(n, r, lambda t, f: bump(f, 1100, 1.1) * np.exp(-6.91 * t / .14), 256) * np.clip(T(n) / .008, 0, 1)); return mix((thud, .95 * power), (x, .7), (y, .5))
    if ground == "rock": x = strike(n, r, bank(r, r.uniform(420, 640), 10, t60=.03, damp=1800), .0011, .5); g = unit(grains(n, r, 1500 * env(n, [(0, 1), (.03, .6), (.12, 0)]), 1500, 7000, .003)); return mix((thud, .7 * power), (x, .85), (g, .28, .002))
    if ground == "grass": e = env(n, [(0, .15), (.02, 1), (.07, .5), (.2, 0)]); x = unit(tvnoise(n, r, lambda t, f: bump(f, 3200, .9) + .3 * bump(f, 900, .8), 256) * e * np.clip(1 + .8 * wander(n, r, 70), 0, None)); g = unit(grains(n, r, 500 * e, 1500, 5500, .006)); return mix((thud, 1.1 * power), (x, .5), (g, .25))
    x = conv(modes(n + N(.2), bank(r, r.uniform(170, 220), 30, t60=.15, damp=1500)), contact(.0007)); g = strike(N(.1), r, bank(r, r.uniform(1500, 2100), 8, t60=.03, damp=4000), .0004, .3); return mix((thud, .35 * power), (unit(x), .8), (g, .65), (unit(g), .10, r.uniform(.03, .06)))

def step(r, ground, how):
    if how == "land": return drive(mix((press(r, ground, 1.8), 1), (press(r, ground, 1.5), .85, r.uniform(.018, .035)), (cloth(r, .3), .22, .01), (clack(r, 1700, .03), .12, .05), (push(r, 120, 60, .07, .4), .3 if ground in ("rock", "metal") else .7)), 1.8)
    run = how == "run"; roll = r.uniform(.045, .06) if run else r.uniform(.085, .115); return drive(mix((press(r, ground, 1.35 if run else 1.0), 1), (press(r, ground, .4), .6 if run else .42, roll), (cloth(r, .2 if run else .26), .13 if run else .08, 0)), 1.5 if run else 1.2)


def pane(r, sec, count, f0):
    """유리 조각들: 저마다 다른 높은 음이 짧게 울린다."""
    n = N(sec); x = np.zeros(n)
    for _ in range(count):
        at = int(n * .75 * r.random() ** 1.8); m = N(r.uniform(.05, .16)); y = modes(m, [(f0 * q * r.uniform(.7, 1.6), r.uniform(.02, .09), r.uniform(.3, 1)) for q in (1, 1.73, 2.62, 3.9)]) * r.uniform(.15, 1) ** 2; m = min(m, n - at); x[at:at + m] += y[:m]
    return x

def glass(r):  # 접합 유리: 둔한 때림, 짧게 퍼지는 금
    n = N(.4); return drive(mix((push(r, 260, 140, .03, .7), .55), (unit(tear(r, .09, 9000, 2600, .05, 1.4)), .9), (unit(grains(n, r, 2600 * env(n, [(0, 1), (.04, .7), (.16, .15), (.4, 0)]), 3200, 13000, .003)), .7, .002), (unit(pane(r, .3, 9, 2900)), .28, .004)), 1.5)

def glass_burst(r):  # 강화 유리: 한 번에 터지고 알갱이가 쏟아진다
    n = N(1.9); pour = grains(n, r, 5200 * env(n, [(0, .4), (.03, 1), (.25, .7), (.7, .35), (1.3, .08), (1.9, 0)]), 3800, 14500, .006)
    return drive(mix((push(r, 190, 80, .05, .9), .6), (unit(tear(r, .16, 10000, 2200, .1, 1.3)), 1), (unit(pour), .75, .01), (unit(pane(r, 1.6, 90, 3300)), .5, .03)), 1.5)

def tire(r, big):  # 바퀴: 고무가 뚫리고 바람이 뿜는다
    n = N(1.1 if big else .5); air = unit(bp(r.standard_normal(n), 900, 7500) * env(n, [(0, 0), (.006, 1), (.12, .55), (.5, .14 if big else 0), (n / SR, 0)])); return drive(mix((push(r, 130 if big else 210, 42 if big else 95, .11 if big else .05, 1), 1.2 if big else .8), (air, .8), (unit(tear(r, .1, 3500, 700, .06, 1.5)), .7 if big else .35)), 2 if big else 1.4)

def collapse(r):  # 벽이 무너진다: 갈라짐, 덩이가 부딪침, 자갈과 먼지
    n = N(3.2); x = unit(grains(n, r, 1900 * env(n, [(0, .1), (.35, .5), (.7, 1), (1.4, .5), (3.2, 0)]), 500, 5200, .008)); parts = [(x, .6), (unit(lp(r.standard_normal(n), 170) * env(n, [(0, 0), (.5, .4), (.8, 1), (3.2, 0)])), .8)]
    for _ in range(11): t = float(np.clip(r.normal(.85, .32), .05, 2.3)); parts.append((unit(rock(r, False)), r.uniform(.2, .7), t)); parts.append((push(r, r.uniform(70, 130), 38, .1, .9), r.uniform(.4, 1), t))
    return drive(mix(*parts), 1.9)

def build(out):
    def each(key, v, fn):
        for k in range(v): out(key, k, finish(fn(rng(f"{key}{k}"), k)))
    for name, fn in (("dirt", dirt), ("metal", metal), ("flesh", flesh), ("shell", shell)): each(f"impact/{name}", 5, lambda r, k: fn(r))
    each("impact/rock", 6, lambda r, k: rock(r, k in (1, 4)))
    for ground in ("sand", "rock", "grass", "metal"):
        for how, v in (("walk", 6), ("run", 6), ("land", 3)): each(f"step/{ground}_{how}", v, lambda r, k: step(r, ground, how))
    each("impact/glass", 5, lambda r, k: glass(r)); each("impact/glass_burst", 3, lambda r, k: glass_burst(r)); each("impact/tire", 3, lambda r, k: tire(r, False)); each("impact/tire_burst", 2, lambda r, k: tire(r, True)); each("impact/collapse", 3, lambda r, k: collapse(r))
    n = N(2.4); q = rng("tire_leak"); out("machine/tire_leak_loop", 0, finish_loop(bp(q.standard_normal(n), 2200, 8800)), True)
