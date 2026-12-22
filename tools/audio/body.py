"""몸과 능력의 소리: 심장, 시술 캡슐, 먹기·마시기, 염동·강타·가속·피부·조종 빼앗기. 맑은 음 대신 공기, 살, 금속이 움직이는 소리로 만든다."""
from dsp import *
from weapons import push, clack, recharge
from impacts import bubbles, cloth
from machines import clunk, hiss, door


def heart(r):
    """몸속에서 들리는 두 번 뛰는 심장. 낮은 압력 두 번과 핏줄이 눌리는 소리."""
    def beat(f, sec): n = N(sec); return unit(lp(push(r, f, f * .6, sec * .4, .6), 420)) if n else None
    flow = N(.5); rush = unit(bp(r.standard_normal(flow), 60, 260)) * decay(flow, .4, .05); return mix((beat(118, .24), 1), (beat(146, .18), .75, .27), (rush, .07, .02))
def capsule(r, opening): return mix((door(r, opening), .7), (hiss(r, .7, 2400, .03), .55, .1), (clunk(r, 190, .9), .9, .0 if opening else .55))
def surgery(r):
    """팔이 내려와 자리를 잡고, 주입기가 차례로 붙는다."""
    n = N(1.6); t = T(n); arm = unit(tvnoise(n, r, lambda q, f: bump(f, 320 + 260 * np.sin(np.pi * np.clip(q / 1.1, 0, 1)), .5))) * np.clip(t / .1, 0, 1) * np.clip((1.2 - t) / .2, 0, 1)
    return mix((arm, .4), (clack(r, 1500, .035), .7, 1.1), (clack(r, 2100, .03), .55, 1.24), (clack(r, 1800, .03), .55, 1.36), (hiss(r, .5, 4200, .01), .4, 1.4))
def breath(r):
    """참았던 숨을 들이쉬고 내쉰다."""
    def air(sec, f, up): n = N(sec); s = np.sin(np.pi * np.clip(T(n) / sec, 0, 1)) ** 1.3; return unit(tvnoise(n, r, lambda t, q: bump(q, f * (1 + (.5 if up else -.35) * t / sec), .7) + .35 * bump(q, f * 2.7, .4)) * s)
    return mix((air(.65, 1100, True), .9), (air(1.0, 850, False), .7, .75))
def eat(r): return mix(*[(unit(lp(grains(N(.16), r, 900 * decay(N(.16), .14), 300, 2600, .012), 4500)), r.uniform(.6, 1), .06 + .27 * k + r.uniform(-.02, .02)) for k in range(4)], (cloth(r, .3), .5))
def gulp(r):
    n = N(.17); t = T(n); f = 210 + 260 * (t / .17) ** 2; return unit(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / .17) ** 2 + .25 * level(bp(r.standard_normal(n), 200, 900)) * np.sin(np.pi * t / .17))
def drink(r): return mix((clack(r, 1700, .02, body=300), .3), (gulp(r), .8, .25), (gulp(r), .7, .7), (gulp(r), .6, 1.12))
def shove(r):
    """염동: 공기가 안으로 빨렸다가 한꺼번에 밀려 나간다."""
    n = N(.75); suck = tvnoise(n, r, lambda t, f: bump(f, 300 + 900 * np.clip(t / .16, 0, 1), .8) * np.clip(t / .16, 0, 1) ** 2 * (t < .17)); out = tvnoise(n, r, lambda t, f: bump(f, 900 * np.exp(-np.clip(t - .17, 0, 9) / .16) + 110, 1.1) * (t >= .17) * np.exp(-np.clip(t - .17, 0, 9) / .14))
    return wet(mix((unit(suck), .35), (unit(out), .9), (push(r, 105, 38, .24, .5), 1, .17)), tail_ir(r, .5, .4, 900), .2)
def slam(r): return wet(mix((push(r, 88, 30, .32, .7), 1), (clunk(r, 95, 1.2), .6), (unit(grains(N(1.1), r, 1500 * decay(N(1.1), .9), 200, 2800, .012)), .55, .05)), tail_ir(r, .8, .6, 900), .25)
def dash(r): n = N(.55); return mix((unit(tvnoise(n, r, lambda t, f: bump(f, 380 + 1500 * np.exp(-((t - .13) / .09) ** 2), .9)) * np.clip(T(n) / .05, 0, 1) * decay(n, .55)), 1), (push(r, 130, 60, .1, .5), .5), (cloth(r, .3), .4))
def skin(r):
    """살갗이 굳는다: 질긴 것이 조여지고 잔금이 간다."""
    n = N(.9); g = np.clip(T(n) / .5, 0, 1) * np.clip((.9 - T(n)) / .3, 0, 1); return mix((scrape(n, r, bank(r, 210, 9, .05, 900), g, 700, .0012), .8), (unit(grains(n, r, 260 * g, 700, 4200, .006)), .45), (push(r, 110, 70, .15, .4), .6, .45))
def seize(r): return mix((recharge(r, .6, 420, 1100), .4), (unit(grains(N(.5), r, 420 * decay(N(.5), .5), 900, 6000, .004)), .5), (clack(r, 900, .05, body=200), .8, .5), (clack(r, 1400, .03), .5, .6))


def build(out):
    def each(key, v, fn, fade=.05):
        for k in range(v): out(key, k, finish(fn(rng(f"{key}{k}")), fade))
    each("body/heart", 3, heart); each("body/capsule_close", 2, lambda r: capsule(r, False)); each("body/capsule_open", 2, lambda r: capsule(r, True)); each("body/surgery", 2, surgery); each("body/breath", 3, breath); each("body/eat", 3, eat); each("body/drink", 3, drink)
    each("ability/push", 4, shove); each("ability/slam", 4, slam); each("ability/dash", 4, dash); each("ability/skin", 3, skin); each("ability/seize", 3, seize)
