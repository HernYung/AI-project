"""소리마다 크기를 재서 게임이 쓸 표(sounds.json)를 만든다. 갈래마다 정한 목표 음량(가까이서 들을 때)에 맞춰 volume을 정하고, 거리·동시 수·음높이 흔들림을 함께 적는다.
사용: python table.py   그 뒤 Unity에서 메뉴 RPG/소리 표 만들기(SoundBankBuilder)."""
import os, re, glob, json, shutil
import numpy as np
from check import load, loudness
from build import ROOT

# 무늬: (목표 LUFS, 가까운 거리 m, 들리는 끝 m, 동시 수, 음높이 흔들림). 위에서부터 처음 맞는 것
RULES = [
    (r"feel/hit", (-31, 1, 0, 3, .03)), (r"feel/kill", (-25, 1, 0, 2, .02)), (r"feel/low", (-37, 1.5, 20, 2, 0)), (r"feel/chip", (-25, 2.5, 60, 3, 0)), (r"feel/break", (-20, 4, 110, 2, .02)), (r"feel/overheat", (-24, 2.5, 50, 1, .02)), (r"feel/resonance", (-21, 12, 260, 2, 0)),
    (r"weapon/silent_shot", (-24, 2, 90, 4, .04)), (r"weapon/(rail|marksman|rocket)_shot", (-12, 9, 1300, 3, .03)), (r"weapon/.*_shot", (-14, 7, 900, 6, .035)), (r"weapon/.*charge", (-24, 2, 60, 2, .02)), (r"weapon/flame_loop", (-19, 5, 160, 4, 0)), (r"weapon/", (-20, 5, 160, 4, .03)),
    (r"reload/", (-28, 1.2, 25, 4, .04)), (r"grenade/armed", (-32, 1.5, 30, 3, .01)), (r"grenade/", (-29, 1.5, 35, 4, .08)), (r"explosion/.*_loop", (-24, 4, 90, 3, 0)), (r"explosion/(gas|smoke)", (-22, 4, 120, 3, .04)), (r"explosion/", (-11, 14, 1600, 4, .05)),
    (r"impact/(collapse|tire_burst)", (-17, 7, 420, 3, .06)), (r"impact/glass_burst", (-21, 4, 200, 3, .05)), (r"impact/", (-26, 2.5, 110, 8, .08)), (r"step/.*_land", (-29, 1.5, 40, 2, .05)), (r"step/.*_run", (-33, 1.5, 35, 4, .06)), (r"step/", (-38, 1.2, 25, 4, .06)),
    (r"machine/(locker|drawer)_", (-31, 1.5, 30, 3, .05)), (r"machine/.*_loop", (-33, 2.5, 50, 3, .03)), (r"machine/", (-28, 2.5, 60, 4, .05)), (r"ship/thruster_loop", (-17, 14, 900, 4, .03)), (r"ship/(thruster_start|hab_land)", (-17, 14, 900, 2, .03)), (r"ship/alarm", (-28, 5, 120, 1, 0)), (r"ship/door", (-31, 2, 40, 4, .04)), (r"ship/", (-26, 5, 130, 3, .04)),
    (r"vehicle/board", (-30, 2, 30, 1, .03)), (r"vehicle/", (-25, 4, 200, 3, 0)), (r"robot/", (-34, 1.5, 40, 4, .05)), (r"hero/(pant|recover)", (-30, 1, 0, 1, .02)), (r"hero/", (-23, 1, 0, 1, .02)), (r"body/heart", (-30, 1, 0, 2, .02)), (r"body/(eat|drink)", (-34, 1, 0, 1, .04)), (r"body/", (-27, 1.5, 30, 2, .03)), (r"ability/slam", (-17, 5, 260, 2, .04)), (r"ability/", (-22, 3, 90, 2, .04)), (r"tool/.*_loop", (-25, 1.5, 70, 2, 0)), (r"tool/", (-31, 1.5, 30, 3, .05)), (r"ui/hover", (-44, 1, 0, 1, .03)), (r"ui/", (-36, 1, 0, 2, .02)),
    (r"weather/", (-14, 60, 3000, 2, .06)), (r"ambience/(rain|sand)", (-25, 1, 0, 1, 0)), (r"ambience/(ship|hab)", (-36, 1, 0, 1, 0)), (r"ambience/", (-31, 1, 0, 1, 0)),
]
# 몸 크기(가까운 거리 배율, 크기 dB)
BODY = {"wild_apex": (4, 6), "wild_hulkback": (3.5, 3), "hive_siege": (3.2, 4), "hive_watcher": (3, 1), "wild_brachiator": (2, 2), "hive_overseer": (2, 1), "wild_skyray": (2, 0), "wild_burrower": (1.6, 0), "wild_crystalback": (1.4, -1), "hive_spitter": (1.5, 0), "wild_scuttler": (.6, -8), "hive_builder": (.7, -5), "hive_mimic": (.7, -4), "wild_longarm": (2.2, 1), "wild_sheller": (1.6, 0), "wild_basker": (1.4, -1), "hive_onearm": (2.6, 2), "hive_molter": (1.8, 1), "hive_gullet": (2.2, 2)}
VOICE = {"idle": (-32, 1.6, 55), "threat": (-21, 3.5, 190), "attack": (-19, 3.5, 170), "hurt": (-23, 3, 120), "death": (-20, 3.5, 170)}

def rule(key):
    if key.startswith("creature/"): name, state = key[9:].rsplit("_", 1); lufs, near, far = VOICE[state]; k, more = BODY.get(name, (1, 0)); return lufs + more, near * k, far * k ** .8, 3, .06
    return next(v for p, v in RULES if re.match(p, key))

if __name__ == "__main__":
    group = {}
    for p in sorted(glob.glob(f"{ROOT}/*/*")):
        if p.endswith((".wav", ".ogg")): p = p.replace("\\", "/"); key = "/".join(p.split("/")[-2:]); group.setdefault(key[:key.rfind("_")], []).append(p)
    rows = []; top = -99
    for key, files in group.items(): lufs = 10 * np.log10(np.mean([10 ** (loudness(load(f)) / 10) for f in files])); want, near, far, limit, vary = rule(key); rows.append([key, want - lufs, near, far, limit, vary, lufs]); top = max(top, want - lufs)
    loud = [r for r in rows if r[1] > 0]  # 최대 크기로도 목표에 못 미치는 것: 1로 자른다
    json.dump({"sounds": [dict(key=k, volume=round(float(min(1, 10 ** (g / 20))), 3), near=round(float(a), 1), far=round(float(b), 0), limit=n, vary=v, loop=k.endswith("_loop") or k.startswith("ambience/")) for k, g, a, b, n, v, _ in rows]}, open(f"{ROOT}/sounds.json", "w", encoding="utf-8"), indent=0)
    print(len(rows), "종류", sum(map(len, group.values())), "파일", round(sum(os.path.getsize(f) for fs in group.values() for f in fs) / 1e6, 1), "MB")
    for r in sorted(loud, key=lambda r: -r[1]): print(f"  목표에 못 미침 {r[0]} {r[1]:.1f}dB")
