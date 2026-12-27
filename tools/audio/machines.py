"""문·승강기·램프·추진기·차·기계·도구·경보·화면 조작음. 반복 소리는 원형이고, 도는 것의 주파수는 고리 길이의 정수배로 맞춘다.
모터 소리가 전자음이 되지 않게: 축이 도는 낮은 떨림 → 톱니 맞물림(주변에 곁음) → 겉껍데기 울림 → 베어링 잡음 순서로 쌓고 회전수를 조금씩 흔든다."""
from dsp import *
from weapons import push, tear, clack, spark, flame_loop, recharge
from impacts import bubbles, cloth


# ---------- 도는 것 ----------
def housing(x, b):
    """겉껍데기 공명을 원형으로 입힌다. b = [(주파수, t60, 크기)]."""
    return level(cfilt(x, lambda f: .12 + sum(a / np.sqrt(1 + ((f - c) / (2.2 / d + c * .03)) ** 2) for c, d, a in b)))

def spin(n, r, hz, shaky=.004):
    """회전 위상(바퀴 수). 고리 끝에서 정수로 닫힌다."""
    sec = n / SR; turns = max(1, round(hz * sec)); w = np.cumsum(wander(n, r, 3)) / SR * hz * shaky; return turns * np.arange(n) / n + w - w[0] - (w[-1] - w[0]) * np.arange(n) / n

def gear(n, r, hz, teeth, harm=6, side=.5, rough=.5):
    """톱니 상자: 이가 맞물릴 때마다 한 번. 축이 조금 비뚤어 크기가 바퀴마다 출렁인다."""
    p = spin(n, r, hz); x = np.zeros(n)
    for k in range(1, harm + 1): x += np.sin(2 * np.pi * p * teeth * k + r.uniform(0, 6)) / k ** 1.1 * (1 + side * np.sin(2 * np.pi * p + r.uniform(0, 6)) + .3 * wander(n, r, 40))
    for k in (1, 2, 3): x += .5 / k * np.sin(2 * np.pi * p * k + r.uniform(0, 6))
    return level(x) + rough * level(cfilt(noise(n, r), lambda f: bump(f, 1800, 1.2))) * (1 + .4 * np.sin(2 * np.pi * p))

def pulses(n, r, at, one):
    """고리 위 여러 시각에 one(번호) 소리를 놓는다. 끝을 넘으면 처음으로 이어진다."""
    y = np.zeros(n)
    for i, t in enumerate(at): x = one(i); np.add.at(y, (N(t) + np.arange(len(x))) % n, x)
    return y

def air(n, r, c, w=.8): return level(cfilt(noise(n, r), lambda f: bump(f, c, w)))


# ---------- 기계 갈래(반복) ----------
def m_drill(r, n):
    s = n / SR; hits = np.arange(round(13 * s)) / round(13 * s) * s; bang = lambda i: strike(N(.12), r, bank(r, 330 * r.uniform(.8, 1.25), 18, t60=.045, damp=3500), .0005, .8) * r.uniform(.7, 1); return level(pulses(n, r, hits + r.uniform(0, .004, len(hits)), bang)) + .5 * housing(gear(n, r, 21, 17), bank(r, 260, 8, .05, 1500)) + .5 * level(grains(n, r, 1100, 900, 5000, .004, 1, True))
def m_crusher(r, n):
    s = n / SR; k = round(1.8 * s); beat = .5 + .5 * np.cos(2 * np.pi * k * (np.arange(n) / n)); crunch = level(grains(n, r, 260 * beat ** 3, 220, 2600, .014, 1.2, True)); return .8 * housing(gear(n, r, 9, 13, 5), bank(r, 90, 8, .12, 700)) + crunch * .9 + .8 * level(pulses(n, r, (np.arange(k) + .5) / k * s, lambda i: push(r, 90, 45, .16, .8)))
def m_servo(r, n):
    s = n / SR; go = np.zeros(n); y = np.zeros(n); t = .1
    while t < s - .5: d = r.uniform(.25, .7); a, b = N(t), min(n, N(t + d)); go[a:b] = np.sin(np.pi * np.arange(b - a) / (b - a)) ** .5; y += pulses(n, r, [t + d], lambda i: .8 * clack(r, 1500, .03, body=260)); t += d + r.uniform(.12, .5)
    f = 190 + 260 * cfilt(go, lambda q: 1 / (1 + (q / 6) ** 2)); f *= round(f.mean() * s) / (f.mean() * s); p = np.cumsum(f) / SR; x = sum(np.sin(2 * np.pi * p * k + r.uniform(0, 6)) / k ** .9 * (1 + .3 * wander(n, r, 60)) for k in range(1, 9)); return level((housing(x, bank(r, 420, 8, .03, 2000)) + .9 * air(n, r, 2600, .9)) * go) * .8 + y + .12 * air(n, r, 220, 1)
def m_conveyor(r, n):
    s = n / SR; k = round(9 * s); return .6 * housing(gear(n, r, 12, 11, 5), bank(r, 180, 8, .06, 900)) + level(pulses(n, r, (np.arange(k) + r.uniform(-.12, .12, k)) / k * s % s, lambda i: clack(r, 700 * r.uniform(.8, 1.2), .04, .0007, 170, .9) * r.uniform(.3, 1))) + .4 * level(grains(n, r, 220, 500, 2500, .008, .8, True))
def m_pump(r, n):
    s = n / SR; k = round(1.6 * s); beat = np.clip(np.sin(2 * np.pi * k * np.arange(n) / n), 0, 1); return .5 * housing(gear(n, r, 24, 7, 4, rough=.4), bank(r, 140, 8, .07, 800)) + level(pulses(n, r, (np.arange(k) + .5) / k * s, lambda i: clack(r, 420, .06, .0015, 110, 1.2))) * .7 + .9 * level(np.roll(bubbles(n, r, 45 * beat, 180, 900), N(.1))) + .45 * air(n, r, 1500, .8) * beat
def m_generator(r, n):
    p = spin(n, r, 48, .001); hum = sum(np.sin(2 * np.pi * p * k + r.uniform(0, 6)) * a * (1 + .12 * wander(n, r, 4)) for k, a in ((1, 1), (2, .8), (3, .35), (4, .4), (6, .2), (8, .12), (12, .08))); return level(hum) + .7 * air(n, r, 420, 1.2) * (1 + .1 * wander(n, r, 2)) + .10 * housing(gear(n, r, 31, 29, 3), bank(r, 700, 6, .04, 2500))
def m_fan(r, n):
    p = spin(n, r, 19); blade = np.exp(3 * (np.sin(2 * np.pi * p * 7) - 1)); return air(n, r, 480, 1.3) * (.6 + .5 * blade) + .25 * level(blade - blade.mean()) + .18 * housing(gear(n, r, 19, 5, 3), bank(r, 230, 6, .06, 900))
def m_electric(r, n):
    p = spin(n, r, 60, .0005); hum = sum(np.sin(2 * np.pi * p * k * 2 + r.uniform(0, 6)) / k ** 1.15 * (1 + .2 * wander(n, r, 5)) for k in range(1, 12)); snap = level(grains(n, r, 60 * np.clip(wander(n, r, 3), 0, None) ** 2, 1500, 8000, .0025, 1.0, True)); return housing(hum, bank(r, 210, 10, .05, 1400)) + .25 * air(n, r, 1300, 1) + .22 * snap
def m_dish(r, n): return .7 * housing(gear(n, r, 6, 31, 4, .6), bank(r, 320, 8, .05, 1400)) + .6 * air(n, r, 260, 1.1) + .15 * air(n, r, 3000, .6)
LOOPS = {"drill": m_drill, "crusher": m_crusher, "servo": m_servo, "conveyor": m_conveyor, "pump": m_pump, "generator": m_generator, "fan": m_fan, "electric": m_electric, "dish": m_dish}


# ---------- 문·승강기·램프·추진기 ----------
def hiss(r, sec, f=3800, a=.01): n = N(sec); return unit(tvnoise(n, r, lambda t, q: bump(q, f * (.7 + .3 * np.exp(-t / .1)), .9), 256) * decay(n, sec, a))
def clunk(r, f=170, big=1.0): return unit(mix((strike(N(.5), r, bank(r, f, 16, t60=.22 * big, damp=700), .0016, .3), 1), (push(r, f * .7, f * .33, .11 * big, .6), 1), (clack(r, f * 6, .05), .3, .004)))
def door(r, opening):
    n = N(.42); s = np.sin(np.pi * np.clip(T(n) / .42, 0, 1)) ** .6; run = unit(level(bp(noise(n, r), 250, 2200)) * s * (1 + .3 * wander(n, r, 60)) + .7 * level(scrape(n, r, bank(r, 340, 10, t60=.03, damp=1500), s, 2500)))
    return wet(mix((clunk(r, 260, .5), .45), (hiss(r, .3), .4, .005), (run, .55, .02), (clunk(r, 190, .7), .9 if not opening else .65, .42), (hiss(r, .16, 2800), .25, .43)), tail_ir(r, .5, .4, 1500), .22)
def rattle(r, n, k, f=1900): return pulses(n, r, np.sort(r.uniform(.02, n / SR - .08, k)), lambda i: r.uniform(.3, 1) * clack(r, f * r.uniform(.7, 1.4), .025, body=400))
def locker(r, opening):
    """얇은 철문: 걸쇠가 풀리고 경첩이 돈다 / 문틀에 부딪히고 걸쇠가 물린다."""
    n = N(.5); s = np.sin(np.pi * np.clip(T(n) / .5, 0, 1)); hinge = unit(level(scrape(n, r, bank(r, 520, 9, t60=.05, damp=1800), s, 1600)) + .5 * level(bp(noise(n, r), 300, 1800)) * s)
    if opening: return wet(mix((clack(r, 1300, .05, body=300), .9), (clunk(r, 330, .4), .45, .03), (hinge, .22, .07), (rattle(r, n, 4), .12, .06)), tail_ir(r, .3, .25, 1800), .16)
    return wet(mix((hinge, .16), (clunk(r, 210, .8), 1, .40), (rattle(r, n, 6), .22, .42), (clack(r, 1500, .05, body=320), .6, .47)), tail_ir(r, .35, .3, 1600), .18)
def drawer(r, opening):
    """서랍: 레일 위를 구르다 끝에서 턱 걸린다."""
    n = N(.36); s = np.sin(np.pi * np.clip(T(n) / .36, 0, 1)) ** .7; run = unit(level(bp(noise(n, r), 380, 2600)) * s * (1 + .4 * wander(n, r, 45)) + .6 * level(grains(n, r, 240 * s, 700, 4200, .004)))
    return wet(mix((run, .42), (clunk(r, 260 if opening else 200, .4), .5 if opening else .95, .33), (rattle(r, n, 5, 2300), .2, .08 if opening else .34)), tail_ir(r, .25, .22, 1900), .13)
def door_mode(r): return wet(mix((clack(r, 900, .05, .0007, 230, .9), .8), (clunk(r, 240, .5), .7, .09)), tail_ir(r, .3, .25, 1800), .15)

def heavy_loop(r, n, hz, teeth, f):
    """유압으로 큰 것을 움직이는 소리: 펌프 떨림 + 기름이 밸브를 지나는 쉭 + 쇠가 끌리는 신음."""
    p = spin(n, r, hz, .003); pump = sum(np.sin(2 * np.pi * p * teeth * k + r.uniform(0, 6)) / k * (1 + .25 * wander(n, r, 12)) for k in range(1, 7)); groan = scrape(n, r, bank(r, f, 12, t60=.10, damp=900), np.clip(.5 + .5 * wander(n, r, 5), 0, None), 700, .0012, True); return housing(pump, bank(r, f * 1.4, 9, .08, 800)) + .6 * level(groan) + .4 * air(n, r, 2100, .9) + .5 * air(n, r, 130, .7)
def lift_loop(r, n): return heavy_loop(r, n, 17, 9, 210) * .9 + .35 * m_conveyor(r, n)
def winch_loop(r, n): return .9 * housing(gear(n, r, 15, 13, 6, .6), bank(r, 260, 9, .07, 1100)) + .5 * level(scrape(n, r, bank(r, 700, 10, t60=.05, damp=2000), np.ones(n), 500, .0006, True)) + .4 * air(n, r, 160, .8)

def thruster_loop(r, n):
    """부양 추진기: 제트 잡음은 넓은 산 모양이고 낮게 우르릉거린다. 불안정한 연소가 크기를 출렁이게 한다."""
    core = level(cfilt(noise(n, r), lambda f: bump(f, 105, 1.6) + .12 * bump(f, 1500, 1.3))); beat = np.clip(1 + .22 * wander(n, r, 28) + .15 * wander(n, r, 6), .2, None); crack = np.maximum(level(cfilt(noise(n, r), lambda f: bump(f, 420, 1.0))) - 1.4, 0); return core * beat + .35 * level(crack) + .10 * housing(gear(n, r, 88, 11, 3, .2), bank(r, 900, 6, .03, 2500))
def thruster_start(r): n = N(1.4); x = tvnoise(n, r, lambda t, f: bump(f, 90 + 160 * np.minimum(t / .8, 1), 1.4)) * env(n, [(0, 0), (.05, .5), (.2, .25), (.9, 1), (1.4, 0)]); return mix((hiss(r, .5, 3000, .05), .25), (unit(tear(r, .3, 1800, 300, .2, 1.0)), .6, .08), (push(r, 100, 38, .35, .8), .8, .08), (unit(x), .9, .08))
def hab_land(r): return wet(mix((clunk(r, 150, 1.5), .8), (clunk(r, 340, .9), 1.3, .012), (push(r, 100, 48, .2, .8), .3), (unit(grains(N(.9), r, 1500 * decay(N(.9), .7, .05), 500, 3500, .005)), .25, .03), (clunk(r, 110, 1.5), .5, .16), (hiss(r, .9, 2600, .03), .3, .3)), tail_ir(r, 1.2, 1, 900), .2)
def anchor_loop(r, n): return .8 * m_drill(r, n) + .7 * heavy_loop(r, n, 14, 7, 150)

def alarm(r, sec=3.6):
    """함선 경보: 삑 소리가 아니라 진동판이 떠는 큰 나팔. 거친 배음이 나팔목(450~2600Hz)을 지나 쇠 복도에서 울린다. 한 번 올라가고, 쉬고, 되풀이."""
    n = N(sec); y = np.zeros(n)
    for at in (0, 1.2):
        m = N(.95); t = T(m) / .95; f = 235 + 190 * np.clip(t / .55, 0, 1) ** .8; p = np.cumsum(f * (1 + .004 * wander(m, r, 20))) / SR; reed = np.tanh(6 * (np.sin(2 * np.pi * p) + .35 * np.sin(4 * np.pi * p + 1))) + .15 * r.standard_normal(m); x = sum(g * bp(reed, a, b, 1) for g, a, b in ((1, 420, 700), (.8, 950, 1500), (.45, 2000, 2900))); y[N(at):N(at) + m] += x * np.clip(t / .03, 0, 1) * np.clip((1 - t) / .08, 0, 1)
    return level(y) + .45 * level(conv(y, tail_ir(r, 1.4, 1.2, 1500), True))


# ---------- 차와 로봇 ----------
def veh_idle(r, n): return .8 * m_generator(r, n) + .5 * m_fan(r, n) + .15 * m_pump(r, n)
def veh_drive(r, n): return housing(gear(n, r, 23, 19, 7, .5, .7), bank(r, 240, 12, .05, 1600)) + .6 * housing(gear(n, r, 23, 7, 4, .4), bank(r, 110, 8, .08, 600)) + .5 * air(n, r, 700, 1.2)
def veh_roll(r, n): return air(n, r, 190, 1.1) * (1 + .3 * wander(n, r, 9)) + .8 * level(grains(n, r, 1500, 500, 4200, .005, 1.1, True)) + .4 * level(pulses(n, r, r.uniform(0, n / SR, 12), lambda i: push(r, 95, 50, .08, .8) * r.uniform(.3, 1)))
def board(r): return mix((clunk(r, 230, .7), .8), (cloth(r, .35), .3, .05), (clack(r, 1100, .05, body=260), .6, .28), (hiss(r, .3, 2600), .25, .3))
def robot_step(r): n = N(.16); f = 260 + 240 * np.sin(np.pi * T(n) / .16); w = sum(np.sin(2 * np.pi * np.cumsum(f) / SR * k + k) / k for k in range(1, 8)) * np.sin(np.pi * T(n) / .16); return mix((unit(w + .5 * level(bp(r.standard_normal(n), 800, 3500)) * np.sin(np.pi * T(n) / .16)), .28), (clunk(r, 310, .45), .9, .13))
def drone_loop(r, n): return .8 * air(n, r, 900, 1.0) * (1 + .3 * np.sin(2 * np.pi * spin(n, r, 74) * 1)) + .5 * housing(sum(gear(n, r, h, 2, 6, .3, .2) for h in (71, 74, 76.4)), bank(r, 420, 8, .03, 1800))


# ---------- 켜고 끄기, 부서지기 ----------
def power(r, on):
    n = N(1.3); t = T(n); up = (1 - np.exp(-t / .35)) if on else np.exp(-t / .35); p = np.cumsum(20 + 70 * up) / SR; x = sum(np.sin(2 * np.pi * p * k * 3 + r.uniform(0, 6)) / k ** 1.2 * (1 + .3 * wander(n, r, 30)) for k in range(1, 8)); x = level(x) + .6 * level(tvnoise(n, r, lambda q, f: bump(f, 200 + 700 * ((1 - np.exp(-q / .35)) if on else np.exp(-q / .35)), 1))); e = np.clip(t / .15, 0, 1) * np.clip((1.3 - t) / .7, 0, 1); return mix((clunk(r, 220, .6), 1), (unit(x * e * (1 if on else up ** .5)), .4, .04), (clack(r, 1400, .03), .3, .1))
def broken(r): return wet(mix((clunk(r, 130, 1.4), 1), (tear(r, .3, 6000, 800, .2, 2), .8), (spark(r, .9, 700) * decay(N(.9), .9), .5, .06), (unit(grains(N(.8), r, 120 * decay(N(.8), .7), 500, 3500, .03)), .4, .08), (push(r, 120, 45, .2), .6)), tail_ir(r, .6, .5, 1500), .2)
def steam(r): return hiss(r, .7, 3400, .02)
def sparks(r): return mix((spark(r, .35, 1600) * decay(N(.35), .3), 1), (tear(r, .08, 7000, 1500, .05, 2), .7), (push(r, 180, 90, .04), .3))


# ---------- 도구 ----------
def t_miner(r, n): return m_drill(r, n) * .9 + .5 * housing(gear(n, r, 95, 9, 5, .4, .6), bank(r, 800, 8, .03, 2500))
def t_cutter(r, n): return .8 * housing(gear(n, r, 88, 7, 7, .5, .8), bank(r, 1100, 10, .03, 3500)) + .9 * level(scrape(n, r, bank(r, 1700, 12, t60=.05, damp=4500), np.clip(1 + .4 * wander(n, r, 9), 0, None), 5000, .0002, True))
def t_welder(r, n):
    """용접 불꽃: 녹은 방울이 떨어질 때마다 끊기는 지글거림(초당 60~120번, 고르지 않게)."""
    return level(grains(n, r, 1400 * np.clip(1 + .8 * wander(n, r, 45), 0, None), 700, 7000, .004, 1.0, True)) + .4 * air(n, r, 3800, .8) * np.clip(1 + .6 * wander(n, r, 70), 0, None) + .15 * m_electric(r, n)
def t_foam(r, n): return air(n, r, 2400, 1.2) * (1 + .15 * wander(n, r, 20)) + .4 * air(n, r, 420, .8) * (1 + .3 * wander(n, r, 25))
def inject(r): return mix((clack(r, 2400, .03, .0003, 480, .5), .7), (hiss(r, .28, 4600, .008), .6, .03), (clack(r, 1800, .03), .4, .3))
def swing(r): n = N(.36); return unit(tvnoise(n, r, lambda t, f: bump(f, 260 + 900 * np.sin(np.pi * np.clip(t / .3, 0, 1)) ** 3, .8)) * np.sin(np.pi * T(n) / .36) ** 3)
def scan(r):
    """탐지기: 기계식 셔터가 돌고 축전지가 한 번 도는 소리. 맑은 음 대신 잡음 띠가 훑고 지나간다."""
    n = N(.6); x = tvnoise(n, r, lambda t, f: bump(f, 500 * 6 ** (t / .6), .28)) * np.sin(np.pi * T(n) / .6) ** 1.2; return mix((clack(r, 2100, .025), .6), (unit(x), .5, .02), (recharge(r, .5, 500, 900), .12, .04), (clack(r, 2600, .02), .4, .58))
def take(r): return mix((cloth(r, .22), .5), (clack(r, 1300, .035, .0005, 260, .8), .8, .07))
def drop(r): return mix((clunk(r, 330, .4), 1), (clack(r, 1500, .03), .35, .06), (clack(r, 1900, .03), .15, .11))


# ---------- 화면 조작 ----------
def tick(r, f, t60=.018, soft=.0004, low=.3): n = N(.09); return mix((strike(n, r, bank(r, f, 7, t60=t60, damp=3500, kind="shell"), soft, .12), 1), (push(r, 260, 150, .018, .4), low))
def ui_glass(r, f, sec, bend=0.0, soft=.0015, bright=1.0):
    """헬멧 유리에 뜬 빛을 건드린 소리. 어긋난 배음 넷이 높은 것부터 죽고, 시작에서 음이 살짝 미끄러진다."""
    n = N(sec); t = T(n); y = np.zeros(n); f = f * (1 + r.uniform(-.008, .008))
    for k, (m, g, d) in enumerate(((1, 1, 1), (2.01, .34, .6), (2.76, .20 * bright, .42), (5.40, .09 * bright, .2))): y += g * np.sin(2 * np.pi * f * m * (t + bend * .02 * (1 - np.exp(-t / .02))) + r.uniform(0, 6.28)) * np.exp(-6.91 * t / (sec * d))
    return y * np.clip(t / soft, 0, 1) * np.clip((sec - t) / .01, 0, 1)

def ui_thumb(r, f=95, sec=.06):
    """장갑 끝에 돌아오는 짧은 떨림."""
    t = T(N(sec)); return np.sin(2 * np.pi * (f * t + 30 * .012 * (1 - np.exp(-t / .012)))) * np.exp(-t / (sec / 5)) * np.clip(t / .001, 0, 1)

def ui_air(r, sec, a, b):
    """좁은 바람 띠가 a에서 b로 옮겨 간다."""
    n = N(sec); return unit(tvnoise(n, r, lambda t, f: bump(f, a * (b / a) ** (t / sec), .55))) * np.sin(np.pi * (T(n) / sec) ** .7) ** 2

def ui_near(r, x, amount=.16, sec=.35): return wet(x, tail_ir(r, sec, sec * .8, 5200), amount)

def ui(name, r):
    if name == "hover": return mix((ui_glass(r, 2350, .035, soft=.002, bright=.5), .7), (ui_air(r, .03, 5200, 6800), .3))
    if name == "click": return ui_near(r, mix((ui_thumb(r, 120), .8), (ui_glass(r, 1180, .09, .5), .75), (ui_air(r, .02, 6500, 4200), .35)), .12, .2)
    if name == "deny": return ui_near(r, mix((ui_thumb(r, 82, .09), 1), (lp(drive(ui_glass(r, 233, .11, bright=1.4), 2.2), 1900), .5), (ui_thumb(r, 74, .11), .95, .105), (lp(drive(ui_glass(r, 208, .14, bright=1.4), 2.2), 1700), .5, .105)), .1, .25)
    if name == "confirm": return ui_near(r, mix((ui_thumb(r, 110), .8), (ui_glass(r, 880, .16), .6), (ui_glass(r, 1318.5, .34), .7, .07), (ui_air(r, .16, 2500, 7000), .16)), .2)
    if name == "pickup": return ui_near(r, mix((cloth(r, .15), .32), (ui_thumb(r, 135), .7, .045), (ui_glass(r, 1568, .16, .4, bright=.7), .42, .055)), .14, .25)
    if name == "notice": return ui_near(r, mix((ui_air(r, .3, 1500, 5200), .18), (ui_glass(r, 659.3, .5), .7, .05), (ui_glass(r, 987.8, .8, bright=.8), .62, .17), (ui_thumb(r, 88, .1), .5, .05)), .3, .8)
    up = name == "open"; sweep = ui_air(r, .30, 900 if up else 4200, 4600 if up else 800); tones = ((440, .02), (659.3, .06), (1108.7, .10)) if up else ((880, .0), (587.3, .05), (392, .09))
    return ui_near(r, mix((sweep, .34), (ui_thumb(r, 78, .1), .75, .015 if up else .10), *[(ui_glass(r, f, .30, soft=.012, bright=.6), .30, at) for f, at in tones]), .24, .5)


def build(out):
    def each(key, v, fn, fade=.03):
        for k in range(v): out(key, k, finish(fn(rng(f"{key}{k}")), fade))
    def loops(key, sec, fn, v=3):
        for k in range(v): r = rng(f"{key}{k}"); out(key, k, finish_loop(np.tanh(.42 * level(fn(r, N(sec))))), True)
    for name, fn in LOOPS.items(): loops(f"machine/{name}_loop", 5, fn)
    each("machine/power_on", 3, lambda r: power(r, True)); each("machine/power_off", 3, lambda r: power(r, False)); each("machine/break", 3, broken, .1); each("machine/steam", 3, steam); each("machine/spark", 4, sparks); [each(f"machine/{nm}_{w}", 3, lambda r, fn=fn, o=o: fn(r, o)) for nm, fn in (("locker", locker), ("drawer", drawer)) for w, o in (("open", True), ("close", False))]; each("machine/latch", 4, lambda r: clunk(r, 240, .6))
    each("ship/door_open", 4, lambda r: door(r, True)); each("ship/door_close", 4, lambda r: door(r, False)); each("ship/door_mode", 3, door_mode); each("ship/clunk", 4, lambda r: wet(clunk(r, 250, 1.1), tail_ir(r, .8, .7, 1100), .25), .1)
    loops("ship/lift_loop", 5, lift_loop); loops("ship/ramp_loop", 5, lambda r, n: heavy_loop(r, n, 13, 9, 120)); loops("ship/winch_loop", 5, winch_loop); loops("ship/thruster_loop", 6, thruster_loop); loops("ship/anchor_loop", 5, anchor_loop); loops("ship/alarm_loop", 3.6, lambda r, n: alarm(r), 1)
    each("ship/thruster_start", 3, thruster_start, .2); each("ship/hab_land", 3, hab_land, .2)
    loops("vehicle/idle_loop", 5, veh_idle); loops("vehicle/drive_loop", 5, veh_drive); loops("vehicle/roll_loop", 6, veh_roll); each("vehicle/board", 3, board); each("robot/step", 5, robot_step); loops("robot/hover_loop", 5, drone_loop)
    loops("tool/miner_loop", 4, t_miner); loops("tool/cutter_loop", 4, t_cutter); loops("tool/welder_loop", 4, t_welder); loops("tool/foam_loop", 4, t_foam)
    each("tool/inject", 3, inject); each("tool/swing", 4, swing); each("tool/scan", 3, scan); each("tool/take", 3, take); each("tool/drop", 3, drop)
    for name in ("hover", "click", "open", "close", "deny", "confirm", "pickup", "notice"): each(f"ui/{name}", 3, lambda r: hp(ui(name, r), 140), .01)
