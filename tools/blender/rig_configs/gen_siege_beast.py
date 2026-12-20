"""공성 괴수 리깅 설정(siege_beast.json)을 만든다. 사용: python3 gen_siege_beast.py
좌표는 rig_rigid.py가 맞춘 크기(가장 긴 변 6m, 바닥 z=0, 앞 -Y) 기준이다.
회전 규칙: X축 음수 = 다리를 앞으로/앞몸을 들기, 턱 X축 양수 = 입 벌리기.
"""
import json, math, os
X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
B = []
def bone(n, h, t, p=None, deform=True):
    B.append({"name": n, "head": h, "tail": t, **({"parent": p} if p else {}), **({} if deform else {"deform": False})})
bone("Root", [0, 0, 0], [0, 0, 0.5], deform=False)
bone("Hips", [0, -0.6, 1.3], [0, -1.4, 1.6], "Root")
bone("Spine", [0, -1.4, 1.6], [0, -2.1, 1.5], "Hips")
bone("Neck", [0, -2.1, 1.5], [0, -2.45, 1.2], "Spine")
bone("Head", [0, -2.45, 1.2], [0, -2.95, 1.0], "Neck")
bone("Jaw", [0, -2.35, 0.95], [0, -2.95, 0.6], "Head")
for sd, sx in (("L", 1), ("R", -1)):
    bone(sd + "_Mandible", [sx * 0.22, -2.55, 1.05], [sx * 0.32, -3.0, 0.7], "Head")
# 꼬리 6마디
ty = [-0.3, 0.35, 0.95, 1.5, 2.0, 2.5, 3.0]; tz = [1.25, 1.2, 1.1, 1.05, 1.0, 1.0, 1.05]
for i in range(6):
    bone("Tail%d" % (i + 1), [0, ty[i], tz[i]], [0, ty[i + 1], tz[i + 1]], "Hips" if i == 0 else "Tail%d" % i)
for sd, sx in (("L", 1), ("R", -1)):
    bone("F%s_Upper" % sd, [sx * 0.8, -1.9, 1.3], [sx * 1.2, -2.2, 0.8], "Spine")
    bone("F%s_Lower" % sd, [sx * 1.2, -2.2, 0.8], [sx * 1.35, -2.45, 0.2], "F%s_Upper" % sd)
    bone("F%s_Foot" % sd, [sx * 1.35, -2.45, 0.2], [sx * 1.42, -2.9, 0.12], "F%s_Lower" % sd)
    bone("R%s_Upper" % sd, [sx * 0.8, -0.7, 1.1], [sx * 1.3, -0.7, 0.7], "Hips")
    bone("R%s_Lower" % sd, [sx * 1.3, -0.7, 0.7], [sx * 1.5, -0.62, 0.15], "R%s_Upper" % sd)
    bone("R%s_Foot" % sd, [sx * 1.5, -0.62, 0.15], [sx * 1.55, -1.0, 0.06], "R%s_Lower" % sd)
TAILS = ["Tail%d" % i for i in range(1, 7)]

def cyc(n, step, fn):
    keys = []
    for f in range(0, n + 1, step):
        t = f / n
        for k in fn(t): k["f"] = f; keys.append(k)
    return keys
def r(b, *rots, loc=None):
    k = {"bone": b, "rot": [[ax, d] for ax, d in rots]}
    if loc is not None: k["loc"] = loc
    return k
def tail_wave(t, amp, speed=1, ax=Z, lag=0.7):
    return [r(n, (ax, amp * (0.5 + i * 0.15) * math.sin(2 * math.pi * speed * t - i * lag))) for i, n in enumerate(TAILS)]
def ease(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

def leg(prefix, ph, amp, lift):
    # ph: 0~1 걸음 위상. 앞으로 내딛는 동안 아래 마디를 접어 발을 든다.
    s = math.sin(2 * math.pi * ph); up = max(0, math.sin(2 * math.pi * ph - 1.2))
    return [r(prefix + "_Upper", (X, -amp * s)), r(prefix + "_Lower", (X, lift * up)), r(prefix + "_Foot", (X, -0.6 * lift * up + 0.3 * amp * s))]

def walk(t):
    k = []
    for pre, off in (("FL", 0), ("RR", 0), ("FR", 0.5), ("RL", 0.5)): k += leg(pre, t + off, 18, 28)
    k += [r("Spine", (Z, 3 * math.sin(2 * math.pi * t))), r("Hips", (Z, -2 * math.sin(2 * math.pi * t)), loc=[0, 0, -0.04 * abs(math.sin(2 * math.pi * t))]),
          r("Neck", (X, 2 * math.sin(4 * math.pi * t))), r("Head", (Z, 2 * math.sin(2 * math.pi * t + 1))), r("Jaw", (X, 3 + 2 * math.sin(4 * math.pi * t)))]
    return k + tail_wave(t, 6)

def run(t):
    # 뛰기: 앞다리 한 쌍, 뒷다리 한 쌍이 함께 움직이고 척추가 접혔다 펴진다
    k = []
    for pre, off in (("FL", 0), ("FR", 0.08), ("RL", 0.5), ("RR", 0.58)): k += leg(pre, t + off, 34, 55)
    p = 2 * math.pi * t
    k += [r("Spine", (X, 8 * math.sin(p))), r("Hips", (X, -5 * math.sin(p)), loc=[0, 0, 0.12 * max(0, math.sin(p)) - 0.05]),
          r("Neck", (X, -6 * math.sin(p) + 4)), r("Jaw", (X, 10 + 6 * math.sin(2 * p)))]
    return k + tail_wave(t, 10, ax=X, lag=0.5)

def idle(t):
    p = 2 * math.pi * t; b = math.sin(p)
    k = [r("Spine", (X, 1.5 * b)), r("Hips", loc=[0, 0, -0.02 * (b + 1)]), r("Neck", (Z, 4 * math.sin(p + 0.5)), (X, 1.5 * b)),
         r("Jaw", (X, 4 + 3 * max(0, math.sin(2 * p)))),
         r("L_Mandible", (Z, 6 * max(0, math.sin(3 * p)))), r("R_Mandible", (Z, -6 * max(0, math.sin(3 * p + 0.6))))]
    return k + tail_wave(t, 4)

def attack(t):
    # 앞몸을 들고 큰턱을 벌렸다가 내려찍으며 문다
    w = ease(0.0, 0.33, t) * (1 - ease(0.42, 0.5, t)); h = ease(0.42, 0.5, t) * (1 - ease(0.65, 1.0, t))
    return [r("Hips", (X, -16 * w + 6 * h), loc=[0, 0, -0.1 * h]), r("FL_Upper", (X, -45 * w + 12 * h)), r("FR_Upper", (X, -45 * w + 12 * h)),
            r("FL_Lower", (X, 30 * w)), r("FR_Lower", (X, 30 * w)), r("FL_Foot", (X, -20 * w + 10 * h)), r("FR_Foot", (X, -20 * w + 10 * h)),
            r("Neck", (X, -14 * w + 18 * h)), r("Head", (X, -6 * w + 6 * h)), r("Jaw", (X, 28 * w + 5 * h)),
            r("L_Mandible", (Z, 22 * w - 8 * h)), r("R_Mandible", (Z, -22 * w + 8 * h)),
            r("RL_Lower", (X, 12 * w)), r("RR_Lower", (X, 12 * w))] + [r(n, (X, (10 * w - 12 * h) * (0.6 + 0.15 * i))) for i, n in enumerate(TAILS)]

def roar(t):
    a = ease(0.0, 0.25, t) * (1 - ease(0.75, 1.0, t)); sh = math.sin(2 * math.pi * 6 * t) * a
    return [r("Hips", (X, -6 * a)), r("Spine", (X, -5 * a)), r("Neck", (X, -20 * a), (Z, 2 * sh)), r("Head", (X, -12 * a), (Z, 3 * sh)),
            r("Jaw", (X, 38 * a + 3 * sh)), r("L_Mandible", (Z, 30 * a)), r("R_Mandible", (Z, -30 * a)),
            r("FL_Upper", (X, 6 * a)), r("FR_Upper", (X, 6 * a))] + [r(n, (X, 8 * a), (Z, 6 * sh * (i + 1) / 6)) for i, n in enumerate(TAILS)]

def hit(t):
    a = ease(0.0, 0.15, t) * (1 - ease(0.3, 1.0, t))
    return [r("Hips", (Z, 6 * a), loc=[0, 0.15 * a, -0.05 * a]), r("Spine", (Z, -8 * a), (X, 4 * a)), r("Neck", (X, -14 * a), (Z, 12 * a)),
            r("Jaw", (X, 20 * a)), r("FL_Upper", (X, 12 * a)), r("FR_Upper", (X, 8 * a))] + [r(n, (Z, -10 * a)) for n in TAILS]

def death(t):
    # 옆으로 쓰러지며 다리를 오므린다
    a = ease(0.0, 0.3, t); b = ease(0.2, 0.75, t)
    k = [r("Root", (Y, 78 * b), loc=[0.45 * b, 0, 0.55 * b - 0.25 * a * (1 - b)]),
         r("Neck", (X, 12 * a), (Z, -10 * b)), r("Head", (X, 6 * a)), r("Jaw", (X, 22 * b)),
         r("L_Mandible", (Z, 12 * b)), r("R_Mandible", (Z, -12 * b))]
    for pre in ("FL", "FR", "RL", "RR"):
        k += [r(pre + "_Upper", (X, -20 * b if pre[0] == "F" else 15 * b)), r(pre + "_Lower", (X, 35 * a + 15 * b)), r(pre + "_Foot", (X, 25 * b))]
    return k + [r(n, (Z, 8 * b * (i + 1) / 6)) for i, n in enumerate(TAILS)]

def at(n, step, fn):
    return cyc(n, step, fn)
cfg = {"L": 6.0, "weights": "auto", "merge": True, "voxel": 0.006, "proxy_tris": 10000000, "default": "Hips", "bones": B, "actions": [
    {"name": "Walk", "frames": 40, "rest_ends": False, "keys": cyc(40, 4, walk)},
    {"name": "Run", "frames": 24, "rest_ends": False, "keys": cyc(24, 3, run)},
    {"name": "Idle", "frames": 60, "rest_ends": False, "keys": cyc(60, 5, idle)},
    {"name": "Attack", "frames": 36, "rest_ends": False, "keys": cyc(36, 2, attack)},
    {"name": "Roar", "frames": 60, "rest_ends": False, "keys": cyc(60, 2, roar)},
    {"name": "Hit", "frames": 20, "rest_ends": False, "keys": cyc(20, 2, hit)},
    {"name": "Death", "frames": 60, "rest_ends": False, "keys": cyc(60, 3, death)}]}
json.dump(cfg, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "siege_beast.json"), "w"), indent=1)
print("bones", len(B), "actions", [(a["name"], len(a["keys"])) for a in cfg["actions"]])
