"""무기와 생물의 균형표. C# 표(WeaponAssembler, CreatureCatalog)와 장전 동작 시간(HandClips)을 그대로 읽어 계산한다. 표준 라이브러리만 쓴다.
사용: python tools/design/balance.py            화면에 출력
      python tools/design/balance.py --write    docs/proposals/03_전투_균형표.md의 자동 표를 새로 쓴다
      python tools/design/balance.py --distance 30
C# 코드에서 옮긴 규칙(코드가 바뀌면 여기도 고친다): Gun.TickFire/TickReload, Ballistics.Step(거리 감쇠), Creature.TakeDamage(정면 갑각, 급소), StatusEffects(0.5초마다), Area.Explode, AreaZones.
가정: 모두 몸통에 맞고, 단추를 가장 빠르게 누르고, 탄이 나는 시간은 0이다. 그래서 시간은 '가장 빠를 때'다."""
import argparse, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CS = ROOT / "game/Assets/Scripts"
DOC = ROOT / "docs/proposals/03_전투_균형표.md"
NUM = r"-?\d*\.?\d+"

# 손을 대 볼 값(Claude 제안, 확정 아님). 게임은 바꾸지 않고 전후만 견준다.
TRY_WEAPONS = {
    "pistol_gauss": {"rpm": 300},
    "lmg_support": {"damage": 22},
    "sniper_silent": {"damage": 60},
    "sniper_rail": {"ammoPerShot": 2},      # 새 항목이라 코드가 필요하다
    "flamethrower": {"statusSeconds": 1.5},
    "cannon_arc": {"statusSeconds": 1.0},
}
TRY_CREATURES = {"wild_apex": {"health": 5000}}


def read(path):
    return (CS / path).read_text(encoding="utf-8-sig")


def nums(text):
    return [float(x) for x in re.findall(NUM + r"(?=f?\s*(?:,|$))", text)]


def fields(text, who):
    """'d.fire = 1.3f' 꼴의 숫자. 'd.poison = d.shock = .3f' 같은 이어 쓰기도 읽는다."""
    out = {}
    for m in re.finditer(rf"((?:\b{who}\.\w+\s*=\s*)+)({NUM})f?\b", text):
        for name in re.findall(rf"{who}\.(\w+)", m[1]):
            out[name] = float(m[2])
    return out


# ---------- 읽기 ----------
def reload_ratios():
    """탄창을 다 비웠을 때의 장전이 보통 장전의 몇 배인가. HandClips.MagSwap의 시간표와 같다."""
    text, out = read("Weapons/HandClips.cs"), {}
    for m in re.finditer(r'\["(\w+)"\] = new Mag \{(.*?)\}', text):
        f = {k: float(v) for k, v in re.findall(rf"\b(slow|lift|lockTurn|bolt) = ({NUM})f?", m[2])}
        slap, drop = "slap = false" not in m[2], "drop = false" not in m[2]
        lift, twist, bolt = f.get("lift", 0), f.get("lockTurn", 0), f.get("bolt", 1)

        def length(empty):
            t = (.50 if empty and drop else .84) + .10 + .34 + .20 + (.30 if slap else .24 if twist > 0 else .10)
            if empty and bolt > 0:
                t += .32 + .17 + .12 + .05 + (.20 if lift else 0)
            return t + .48
        out[m[1]] = length(True) / length(False)
    return out


def weapons():
    styles = dict(re.findall(r'"(\w+)" => \("(\w+)"', read("Editor/HandGripBaker.cs")))
    ratio, out = reload_ratios(), {}
    src = read("Editor/WeaponAssembler.cs")
    rounds = re.search(r"d\.radius = rocket \? ([\d.]+)f : ([\d.]+)f; d\.damage = rocket \? (\d+) : (\d+)", src)
    for m in re.finditer(r'^\s*\("(\w+)", "([^"]+)", d => \{ (Base\(.*)\}\),\s*$', src, re.M):
        base = re.search(r"Base\(d, (\d+), FireMode\.(\w+), AmmoType\.(\w+), (.*?)\)", m[3])
        shape = re.search(r"Shape\(d, (.*?)\)", m[3])
        damage, rpm, mag, rel = nums(base[4])
        s = nums(shape[1])
        w = dict(id=m[1], name=m[2], mode=base[2], ammo=base[3], damage=damage, rpm=rpm, magazine=int(mag), reload=rel, range=s[1], aim=s[3],
                 pellets=1, pelletSpread=0, type="pierce", burstCount=3, burstPause=.25, chargeTime=.6, statusSeconds=0, statusPerSecond=0, ammoPerShot=1, loudness=1, blastRadius=0)
        w.update(fields(m[3], "d"))
        t = re.search(r"DamageType\.(\w+)", m[3])
        if t: w["type"] = t[1].lower()
        if "ShotKind.Launch" in m[3]:
            rocket = m[1] == "launcher_rocket"
            w["damage"], w["blastRadius"] = float(rounds[3 if rocket else 4]), float(rounds[1 if rocket else 2])
        style = styles.get(m[1], "Rifle")
        if style == "Shotgun": w["emptyReload"] = .46 + rel + 1.0          # 열기 + 한 발씩 + 펌프까지 닫기
        elif style == "Launcher": w["emptyReload"] = .80 + rel + .78
        else: w["emptyReload"] = rel * ratio.get(style, 1)
        out[m[1]] = w
    names = re.search(r"enum AmmoType \{(.*?)\}", read("Weapons/WeaponData.cs"))[1].replace(" ", "").split(",")
    have = nums(re.search(r"int\[\] reserve = \{(.*?)\}", read("Weapons/WeaponArsenal.cs"))[1].strip())
    return out, dict(zip(names, map(int, have)))


def attacks(text):
    out = []
    for m in re.finditer(rf"A\(AttackKind\.(\w+), (\d), ({NUM})f?, ({NUM})f?, ({NUM})f?(.*?)(?=, A\(AttackKind|\}};)", text):
        a = dict(kind=m[1], clip=int(m[2]), damage=float(m[3]), range=float(m[4]), cooldown=float(m[5]), shots=1, statusSeconds=0, statusPerSecond=0, radius=0)
        a.update(fields(m[6], "a")); out.append(a)
    return out


def creatures():
    src, out = read("Editor/CreatureCatalog.cs"), {}
    src = src[src.index("public static readonly Entry[] All"):src.index("장식 조각")]
    for part in re.split(r"\n\s*(?=(?:Of|Structure)\()", src)[1:]:
        head = re.match(rf'(Of|Structure)\("(\w+)", "([^"]+)", Plan\.\w+, (.*?)(?:, d =>|, HiveStructure)', part)
        size = nums(head[4])
        c = dict(id=head[2], name=head[3], structure=head[1] == "Structure", pierce=1, blast=1, fire=1, poison=1, shock=1, headMultiplier=2, frontArmor=0, frontAngle=50, attackers=2, fleeBelow=0, pack=(1, 1))
        if c["structure"]:
            c.update(height=size[0], radius=size[1], health=size[2], hive=True, walk=1, run=1, fire=1.3, poison=.3, shock=.3, headMultiplier=1)
        else:
            c.update(height=size[0], radius=size[2])
            m = re.search(r"(Wild|Hive)\(d, (.*?), Temper\.(\w+)\)", part)
            c["health"], c["walk"], c["run"] = nums(m[2]); c["hive"] = m[1] == "Hive"; c["temper"] = m[3]
            if c["hive"]: c.update(fire=1.3, poison=.5)
        h = re.search(r"\bHide\(d, (.*?)\)", part)
        if h: c.update(zip(("pierce", "blast", "fire", "poison", "shock"), nums(h[1])))
        p = re.search(r"pack = new Vector2Int\((\d+), (\d+)\)", part)
        if p: c["pack"] = (int(p[1]), int(p[2]))
        body = part.split("d.attacks")[0]
        c.update({k: v for k, v in fields(body, "d").items() if k != "pack"})
        tail = re.search(r"\}; d\.attackers = (\d)", part)
        if tail: c["attackers"] = float(tail[1])
        c["attacks"] = attacks(part); out[c["id"]] = c
    return out


def grenades():
    out = {}
    for m in re.finditer(r'\("(\w+)", "([^"]+)", new\[\] \{[^}]*\}, d => \{(.*?)\}\),', read("Editor/WeaponAssembler.cs")):
        g = dict(id=m[1], name=m[2], type="blast", carry=4, damage=0, radius=6, statusSeconds=0, statusPerSecond=0, zoneSeconds=0, zonePerSecond=0)
        g.update(fields(m[3], "d"))
        t = re.search(r"DamageType\.(\w+)", m[3])
        if t: g["type"] = t[1].lower()
        s = re.search(r"Status\(d, StatusKind\.\w+, (.*?)\)", m[3]); z = re.search(r"Zone\(d, (.*?)\)", m[3])
        if s: g["statusSeconds"], g["statusPerSecond"] = nums(s[1])
        if z: g["zoneRadius"], g["zoneSeconds"], g["zonePerSecond"] = nums(z[1])
        out[m[1]] = g
    return out


def drift(ws, cs):
    """표와 이미 만들어진 에셋이 다르면 알린다. 게임은 에셋을 쓴다."""
    out, data = [], ROOT / "game/Assets/World"
    jobs = [(data / f"Props/gear/data/W_{i}.asset", w, {"damage": "damage", "rpm": "rpm", "magazine": "magazine", "reload": "reloadTime", "range": "range"}) for i, w in ws.items()]
    jobs += [(data / f"Creatures/data/C_{i}.asset", c, {k: k for k in ("health", "pierce", "blast", "fire", "poison", "shock", "headMultiplier", "frontArmor")}) for i, c in cs.items()]
    for path, mine, keys in jobs:
        if not path.exists(): out.append(f"{path.name}: 에셋 없음"); continue
        text = path.read_text(encoding="utf-8-sig")
        for a, b in keys.items():
            m = re.search(rf"^  {b}: ({NUM})\s*$", text, re.M)
            if a == "damage" and mine["blastRadius"]: continue
            if m and abs(float(m[1]) - mine[a]) > .001: out.append(f"{mine['name']} {b}: 표 {mine[a]:g}, 에셋 {float(m[1]):g}")
    return out


# ---------- 계산 ----------
def on_target(w, c, distance):
    """산탄이 몸에 닿는 비율. 몸은 너비 2×반지름, 높이 그대로인 네모로 본다."""
    if w["pellets"] <= 1: return 1.0
    spread, n, hit, all_ = distance * math.tan(math.radians((w["aim"] + w["pelletSpread"]) / 2)), 60, 0, 0
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i / n * spread, j / n * spread
            if x * x + y * y > spread * spread: continue
            all_ += 1; hit += abs(x) <= c["radius"] and abs(y) <= c["height"] / 2
    return hit / all_


def shot(w, c, distance, head=False, front=False):
    far = min(1, max(0, (distance - w["range"] * .4) / (w["range"] * .6)))
    fall = 1 - .5 * far if w["type"] == "pierce" else 1
    m = c[w["type"]] * fall
    if front and c["frontArmor"] > 0: m *= 1 - c["frontArmor"]      # 정면이면 급소 배율은 붙지 않는다
    elif head and w["type"] == "pierce": m *= c["headMultiplier"]
    return w["damage"] * w["pellets"] * on_target(w, c, distance) * m


def cycle(w):
    """한 발(점사는 한 묶음)이 나가는 평균 간격(초)."""
    step = 60 / w["rpm"]
    if w["mode"] == "Burst": return ((w["burstCount"] - 1) * step + w["burstPause"]) / w["burstCount"]
    return step + (w["chargeTime"] if w["mode"] == "Charge" else 0)


def kill(w, c, reserve, distance=15, head=False, front=False):
    """(발수, 초, 처음 가진 탄약으로 되는가). 첫 발이 나가는 순간부터 잰다. 충전 무기는 충전부터 잰다."""
    distance = min(distance, w["range"] * .7); hit, hp = shot(w, c, distance, head, front), c["health"]
    burn = w["statusPerSecond"] * .5 * c["fire" if w["type"] == "fire" else "poison"] if w["statusPerSecond"] else 0
    if hit <= 0: return None
    have = w["magazine"] + reserve[w["ammo"]] // w["ammoPerShot"]
    step = 60 / w["rpm"]; t = w["chargeTime"] if w["mode"] == "Charge" else 0.0; shots = mag = 0; until = tick = -1.0
    while shots < 20000:
        while burn and tick >= 0 and tick <= t and tick < until:      # 쏘는 사이에 도는 불
            hp -= burn
            if hp <= 1e-6: return shots, tick, shots <= have
            tick += .5
        hp -= hit; shots += 1; mag += 1
        if burn:
            if tick < 0 or t >= until: tick = t + .5
            until = t + w["statusSeconds"]
        if hp <= 1e-6:
            return shots, t, shots <= have
        if mag == w["magazine"]: mag = 0; t += w["emptyReload"] + (w["chargeTime"] if w["mode"] == "Charge" else 0)
        elif w["mode"] == "Burst": t += w["burstPause"] if shots % w["burstCount"] == 0 else step
        else: t += cycle(w)
    return None


def spray_once(w, c):
    """연료 하나만 뿜었을 때 끝까지 들어가는 피해(불이 다 탈 때까지, 0.5초마다. 마지막 박자는 시간이 지나 빠진다)."""
    ticks = math.ceil(w["statusSeconds"] / .5) - 1
    return (w["damage"] + ticks * .5 * w["statusPerSecond"]) * c["fire"]


def bomb(g, c):
    """가운데에서 맞았을 때. 불과 가스는 (바로 드는 피해, 끝까지 안에 서 있을 때)."""
    now = g["damage"] * c[g["type"]]; kind = "fire" if g["type"] == "fire" else "poison"
    stay = now + (g["zonePerSecond"] * g["zoneSeconds"] + g["statusPerSecond"] * (g["zoneSeconds"] + g["statusSeconds"])) * c[kind] if g["zonePerSecond"] else now
    return stay


# ---------- 표 ----------
SHORT = {"pistol_gauss": "권총", "smg_gauss": "기관단총", "shotgun_breach": "산탄총", "rifle_gauss": "소총", "carbine_scout": "정찰", "lmg_support": "기관총", "sniper_marksman": "지정사수",
         "sniper_rail": "레일", "sniper_silent": "소음", "launcher_grenade": "유탄", "launcher_rocket": "로켓", "flamethrower": "화염", "cannon_arc": "마비포"}
GROUPS = [("가벼운 총", ["pistol_gauss", "smg_gauss", "shotgun_breach"]), ("소총 탄", ["rifle_gauss", "carbine_scout", "lmg_support"]), ("저격", ["sniper_marksman", "sniper_rail", "sniper_silent"]), ("특수", ["launcher_grenade", "launcher_rocket", "flamethrower", "cannon_arc"])]


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows])


def cell(k):
    if k is None: return "안 됨"
    shots, sec, enough = k
    return f"{shots}발 {sec:.1f}초" + ("" if enough else " ✕")


def report(distance):
    ws, reserve = weapons(); cs = creatures(); gs = grenades(); out = []
    if len(ws) != 13 or len(cs) != 23 or len(gs) != 8: sys.exit(f"표를 다 읽지 못했다: 무기 {len(ws)}/13, 생물 {len(cs)}/23, 수류탄 {len(gs)}/8. C# 표의 꼴이 바뀌었는지 본다")
    changed = drift(ws, cs)
    out.append("표와 실제 에셋: " + ("같다." if not changed else "다른 값이 있다. 게임은 에셋을 쓴다.\n" + "\n".join("- " + x for x in changed)))

    out.append("### A. 무기: 초당 피해와 탄약 효율\n\n방어가 없는 몸통, 모두 맞을 때. 총피해 = 처음 가진 탄약을 다 썼을 때.\n")
    rows = []
    for i, w in ws.items():
        hit = w["damage"] * w["pellets"]; dps = hit / cycle(w) + w["statusPerSecond"]; mag = w["magazine"] * cycle(w)
        long = (w["magazine"] * hit + w["statusPerSecond"] * mag) / (mag + w["emptyReload"]); n = w["magazine"] + reserve[w["ammo"]] // w["ammoPerShot"]
        rows.append([SHORT[i], f"{hit:g}", f"{dps:.0f}", f"{long:.0f}", f"{n}발", f"{hit * n + w['statusPerSecond'] * n * cycle(w):,.0f}"])
    out.append(table(["무기", "한 발", "초당", "장전 포함", "가진 탄", "총피해"], rows))

    out.append(f"### B. 처치에 드는 발수와 시간\n\n{distance:g}m(화염 방사기는 {min(distance, 11 * .7):.1f}m), 갑각이 없는 옆이나 뒤 몸통. ✕ = 처음 가진 탄약으로 모자란다.")
    for title, ids in GROUPS:
        out.append(f"**{title}**\n\n" + table(["상대"] + [SHORT[i] for i in ids], [[c["name"]] + [cell(kill(ws[i], c, reserve, distance)) for i in ids] for c in cs.values()]))

    out.append("### C. 머리와 정면\n\n제식 소총 기준. 정면 갑각에 맞으면 급소 배율이 붙지 않는다(`Creature.TakeDamage`).\n")
    rows = []
    for c in cs.values():
        if c["structure"]: continue
        front = cell(kill(ws["rifle_gauss"], c, reserve, distance, front=True)) if c["frontArmor"] else "갑각 없음"
        rows.append([c["name"], cell(kill(ws["rifle_gauss"], c, reserve, distance)), cell(kill(ws["rifle_gauss"], c, reserve, distance, head=True)), front])
    out.append(table(["상대", "옆 몸통", "옆 머리", "정면"], rows))

    out.append("### D. 생물이 플레이어(체력 100)에게\n\n쓰러질 때까지 맞는 횟수(효과 피해는 뺐다). 초당 피해는 쉬는 시간만 센 위쪽 끝이고 실제는 더 낮다.\n")
    rows = []
    for c in cs.values():
        hits = [a for a in c["attacks"] if a["damage"] > 0]
        if not hits: continue
        big = max(hits, key=lambda a: a["damage"]); dps = sum(a["damage"] * a["shots"] / a["cooldown"] for a in hits)
        rows.append([c["name"], f"{big['damage']:g}×{big['shots']:g}", f"{math.ceil(100 / big['damage'])}번", f"{dps:.0f}", f"{c['pack'][0]}~{c['pack'][1]}", f"{c['run']:g}"])
    out.append(table(["생물", "가장 센 한 방", "맞는 횟수", "초당(위쪽 끝)", "무리", "달리기 m/s"], rows))

    out.append("### E. 수류탄: 가운데에서 맞을 때 필요한 개수\n\n화염과 가스는 상대가 끝까지 그 안에 서 있을 때다. 연막은 피해가 없어 뺐다.\n")
    ids = ["frag", "blast", "sticky", "fire", "gas"]
    need = lambda g, c: "안 됨" if bomb(g, c) <= 0 else f"{math.ceil(c['health'] / bomb(g, c) - 1e-9)}개"
    out.append(table(["상대"] + [gs[i]["name"].replace(" 수류탄", "") for i in ids], [[c["name"]] + [need(gs[i], c) for i in ids] for c in cs.values()]))

    out.append("### F. 제안 값으로 바꿔 보면\n\n게임 값은 그대로다. `balance.py`의 `TRY_WEAPONS`, `TRY_CREATURES`를 고쳐 다시 돌리면 된다.\n")
    ws2 = {i: {**w, **TRY_WEAPONS.get(i, {})} for i, w in ws.items()}; cs2 = {i: {**c, **TRY_CREATURES.get(i, {})} for i, c in cs.items()}; rows = []
    dps = lambda w: w["damage"] * w["pellets"] / cycle(w) + w["statusPerSecond"]
    total = lambda w: w["damage"] * w["pellets"] * (w["magazine"] + reserve[w["ammo"]] // w["ammoPerShot"])
    def add(what, a, b): rows.append([what, a, b])
    add("권총 초당 피해", f"{dps(ws['pistol_gauss']):.0f}", f"{dps(ws2['pistol_gauss']):.0f}")
    add("권총 → 먼지추적자", cell(kill(ws["pistol_gauss"], cs["wild_stalker"], reserve, distance)), cell(kill(ws2["pistol_gauss"], cs["wild_stalker"], reserve, distance)))
    add("기관총 초당 피해(소총은 " + f"{dps(ws['rifle_gauss']):.0f})", f"{dps(ws['lmg_support']):.0f}", f"{dps(ws2['lmg_support']):.0f}")
    for k in ("wild_stalker", "hive_runner", "hive_watcher"):
        add(f"소음 저격총 → {cs[k]['name']} 몸통/머리", *["/".join(f"{kill(x['sniper_silent'], cs[k], reserve, distance, head=h)[0]}발" for h in (False, True)) for x in (ws, ws2)])
    add("레일 총피해(지정사수는 " + f"{total(ws['sniper_marksman']):,.0f})", f"{total(ws['sniper_rail']):,.0f}", f"{total(ws2['sniper_rail']):,.0f}")
    add(f"연료 1로 돌격체(체력 {cs['hive_runner']['health']:g})에 드는 피해", f"{spray_once(ws['flamethrower'], cs['hive_runner']):.0f}", f"{spray_once(ws2['flamethrower'], cs['hive_runner']):.0f}")
    gap = lambda w: w["statusSeconds"] - cycle(w)
    add("마비포: 다음 발까지 남는 마비", f"{gap(ws['cannon_arc']):+.2f}초", f"{gap(ws2['cannon_arc']):+.2f}초")
    add("소총 → 정글폭군 몸통", cell(kill(ws["rifle_gauss"], cs["wild_apex"], reserve, distance)), cell(kill(ws["rifle_gauss"], cs2["wild_apex"], reserve, distance)))
    out.append(table(["무엇", "지금", "제안"], rows))
    return "\n\n".join(out).replace("\n\n\n", "\n\n")


def check():
    """손으로 셈한 값과 맞는지."""
    ws, reserve = weapons(); cs = creatures()
    assert kill(ws["pistol_gauss"], cs["wild_stalker"], reserve)[0] == 4          # 110 / 28
    assert kill(ws["rifle_gauss"], cs["wild_apex"], reserve)[::2] == (334, False) # 6500 / (26×.75), 가진 탄 332
    assert abs(shot(ws["rifle_gauss"], cs["hive_siege"], 15, front=True) - 26 * .6 * .15) < 1e-6
    assert abs(shot(ws["rifle_gauss"], cs["wild_apex"], 260) - 26 * .75 * .5) < 1e-6      # 사거리 끝은 절반
    assert abs(shot(ws["shotgun_breach"], cs["wild_apex"], 0) - 130 * .75) < 1e-6         # 코앞은 다 맞는다
    assert kill(ws["flamethrower"], cs["hive_siege"], reserve)[2] is False                # 연료 400으로 모자란다
    assert cs["hive_warrior"]["attackers"] == 0 and cs["hive_spire"]["poison"] == .3 and cs["hive_nest"]["blast"] == 1.4


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--write", action="store_true"); p.add_argument("--distance", type=float, default=15); a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8"); check(); text = report(a.distance)
    if not a.write: print(text); sys.exit()
    old, begin, end = DOC.read_text(encoding="utf-8"), "<!-- 자동 표 시작 -->", "<!-- 자동 표 끝 -->"
    if begin not in old or end not in old: sys.exit(f"{DOC}에 자동 표 자리가 없다")
    DOC.write_text(old[:old.index(begin) + len(begin)] + "\n\n" + text + "\n\n" + old[old.index(end):], encoding="utf-8", newline="\n"); print(f"다시 씀: {DOC}")
