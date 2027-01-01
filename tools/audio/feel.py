"""손맛 소리: 명중 확인, 덩이가 떨어질 때의 맑은 울림, 광맥이 깨질 때, 과열, 공명. 게임기 삑 소리가 아니라 바이저 뼈대와 돌·결정이 내는 소리로 만든다."""
from dsp import *
from weapons import clack, push
from machines import hiss

def ring(r, f0, sec, ratios=((1, 1), (2.76, .45), (5.4, .2), (8.9, .08)), t60=.5):
    """쇠나 결정 막대 하나의 울림. 높은 모드가 먼저 죽는다."""
    return unit(modes(N(sec), [(f0 * q * r.uniform(.995, 1.005), t60 / q ** .9, a) for q, a in ratios]))

def hit(r): return mix((clack(r, 2100 * r.uniform(.95, 1.05), .018, body=420, weight=.3), .8), (unit(lp(noise(N(.03), r), 2600) * decay(N(.03), .02, .0004)), .5))
def kill(r): return mix((push(r, 140, 52, .11, .35), .9), (clack(r, 900 * r.uniform(.96, 1.04), .05, body=240, weight=.7), .5), (ring(r, 620, .3, t60=.16), .22, .05))
def low(r): return mix((clack(r, 2900 * r.uniform(.97, 1.03), .012, body=800, weight=.2), 1))
def chip(r):
    crack = unit(grains(N(.09), r, 1400 * decay(N(.09), .07), 900, 5200, .004))
    return mix((crack, .55), (clack(r, 1300, .03, body=210, weight=.9), .6), (ring(r, 784 * r.uniform(.998, 1.002), .7, t60=.55), .5, .004))
def shatter(r):
    fall = unit(grains(N(.9), r, 420 * decay(N(.9), .8), 500, 4200, .012))
    return mix((push(r, 120, 38, .2, .8), 1), (fall, .6, .01), (ring(r, 392, 1.1, t60=.9), .3, .01), (ring(r, 587, 1.1, t60=.8), .22, .05), (ring(r, 784, 1.1, t60=.7), .16, .1))
def overheat(r): return mix((clack(r, 420, .09, body=130, weight=1.2), .9), (hiss(r, 1.5, 2600, .02), .7, .03), (ring(r, 240, .5, t60=.3), .25))
def resonance(r):
    n = N(3.2); t = T(n); x = np.zeros(n)
    for f, a in ((98, 1), (147.3, .6), (196.9, .5), (294.5, .3), (441, .15)): x += a * np.sin(2 * np.pi * f * t + r.uniform(0, 6) + .6 * np.sin(2 * np.pi * r.uniform(3, 6) * t)) * (1 + .5 * np.sin(2 * np.pi * r.uniform(.8, 2.2) * t + r.uniform(0, 6)))
    return unit(x * np.clip(t / .9, 0, 1) ** 1.5 * np.clip((3.2 - t) / 1.6, 0, 1) ** 1.5)

def build(out):
    for name, make, count in (("hit", hit, 4), ("kill", kill, 3), ("low", low, 3), ("chip", chip, 4), ("break", shatter, 3), ("overheat", overheat, 2), ("resonance", resonance, 2)):
        for k in range(count): out(f"feel/{name}", k, finish(make(np.random.default_rng(900 + k * 17 + len(name) * 101 + ord(name[0])))))
