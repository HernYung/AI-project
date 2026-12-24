"""개척함 실내의 실제 크기 세부(전선, 배관, 등, 조작부, 점검 덮개)를 만든다. 크레딧을 쓰지 않는다.
사용:
  python ship_detail.py tex 출력폴더                          공용 텍스처 kit_detail 한 묶음(색, 노멀, 마스크, 발광)과 atlas.json
  blender -b --python ship_detail.py -- view 텍스처폴더 그림폴더 [컷,컷…] [가로=1600] [표본=96]
  blender -b --python ship_detail.py -- export 텍스처폴더 출력폴더   ship_detail.fbx + ship_detail.json
단위 1 = 1m. 좌표는 ship_build.py와 같다(앞 +Y, 위 +Z, 오른쪽 +X, 배 좌표). Unity 로컬 = (-x, z, -y).
텍스처 방식: 가로로 끝없이 이어지는 재질 띠(BANDS) + 글자·계기·표시등 칸. 조각은 모두 같은 재질 하나(kit_detail)를 쓴다."""
import sys, os, json, math, random
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); GAME = HERE + "/../../game/Assets/World/Props"
SURF = os.environ.get("SURF_TEX", "C:/코딩/게임개발/_참고자료/downloads/surface")           # ambientCG CC0
A = 4096; PXM = 2048.0                                                                      # 띠: 1m = 2048픽셀
# 띠: 이름 → (높이 픽셀, sRGB 색, 거칠기, 금속성, 벗겨짐, 무늬)
BANDS = dict(paint=(320, (92, 95, 82), .56, .03, .5, ""), paint2=(256, (112, 113, 101), .58, .03, .5, ""), dark=(256, (45, 47, 44), .55, .06, .4, ""), steel=(160, (118, 119, 117), .42, .62, 0, "brush"),
             black=(96, (24, 24, 23), .62, 0, 0, "cable"), cgrey=(64, (92, 92, 86), .62, 0, 0, "cable"), cred=(64, (92, 40, 30), .6, 0, 0, "cable"), cyel=(64, (128, 98, 44), .6, 0, 0, "cable"), cblue=(64, (52, 66, 76), .6, 0, 0, "cable"),
             brass=(96, (126, 106, 68), .42, .55, 0, "brush"), wrap=(160, (124, 121, 108), .85, 0, 0, "wrap"), plast=(96, (30, 31, 30), .5, 0, 0, ""), key=(96, (126, 124, 112), .55, 0, 0, ""), hazard=(128, (142, 88, 32), .58, .02, .6, ""),
             red=(128, (112, 32, 24), .55, .02, .6, ""), braid=(96, (98, 96, 90), .45, .5, 0, "braid"), fabric=(128, (62, 64, 54), .93, 0, 0, "weave"), web=(64, (104, 99, 80), .88, 0, 0, "web"), edge=(64, (92, 95, 82), .5, .1, 3, "edge"), edged=(64, (45, 47, 44), .5, .1, 3, "edge"), stripe=(96, (150, 104, 36), .6, .02, .7, "stripe"), glass=(64, (14, 17, 18), .12, 0, 0, "flat"))
WHITE, AMBER, RED_, DIM = (226, 238, 255), (255, 150, 44), (255, 52, 34), (120, 132, 140)


# 물리적인 표지는 짧은 영어 표기로 그린다(열쇠 이름은 그대로). 화면 속 문장만 한글이다.
EN = dict(zip("주전원 보조 축전지 항전1 항전2 펌프1 펌프2 환기 난방 제빙 항법등 착륙등 계기등 실내등 선외등 와이퍼 음량 주파수 밝기 대비 온도 유량 모드 감도 추력1 추력2 추력3 추력4 시험 재설정 송신 수신 확인 자동 수동 개방 잠금 점화 냉각 역추진 균형 고도 자세 방위 켬 끔 호출 압력 전압 전류 산소 습도 무전 내선 기록 정지 가동 조명 차단 접지 예열 순환 배출 통신 항법 추진 전력 비상 경보 연료 배터리 동력로 선체 기압 화재 에어록 다리 화물문 회전".split(),
    "MAIN|AUX|BATT|AVNX 1|AVNX 2|PUMP 1|PUMP 2|VENT|HEAT|DE-ICE|NAV LT|LDG LT|INST LT|CABIN|EXT LT|WIPER|VOL|FREQ|BRT|CONT|TEMP|FLOW|MODE|SENS|THR 1|THR 2|THR 3|THR 4|TEST|RESET|XMIT|RCV|ACK|AUTO|MAN|OPEN|LOCK|IGN|COOL|REV|TRIM|ALT|ATT|HDG|ON|OFF|CALL|PRESS|VOLT|AMP|O2|HUMID|RADIO|INTCOM|REC|STOP|RUN|LIGHT|CUT|GND|PREHT|CIRC|PURGE|COMM|NAV|PROP|PWR|EMER|ALARM|FUEL|BATT|REACTOR|HULL|CABIN P|FIRE|AIRLOCK|GEAR|CARGO|RPM".split("|")))
EN.update({"생명 유지": "LIFE SUPPORT", "착륙 장치": "LDG GEAR", "외부 등": "EXT LIGHTS", "실내 등": "INT LIGHTS", "비상 정착": "EMER GEAR", "이륙 준비": "T/O ARM", "외부 점검": "EXT CHECK", "연료 차단": "FUEL CUT", "소화 1": "FIRE 1", "소화 2": "FIRE 2", "추진 1": "ENG 1", "추진 2": "ENG 2", "추진 3": "ENG 3", "추진 4": "ENG 4", "냉각수 →": "COOLANT \u2192", "난방 →": "HEATING \u2192", "← 회수": "\u2190 RETURN", "공기 →": "AIR SUP \u2192"})
DP = dict(bridge=["BRIDGE"], lobby=["UPPER PASSAGE"], reactor=["MAIN BUS A", "MAIN BUS B"], hangar=["HANGAR AFT", "HANGAR FWD"], fore=["WORKSHOP"], aft=["LIFE SUPPORT"], hab=["HAB MODULE"])
VP = dict(lobby=["HEAT / COOLANT"], reactor=["COOLANT AFT", "COOLANT FWD"], hangar=["HYD RETURN AFT", "HYD RETURN FWD"], fore=["SHOP AIR"], aft=["WATER RETURN"])
def tagno(T, room, i): return sum(len(v) for v in list(T.values())[:list(T).index(room)]) + i + 1


# =====================================================================  텍스처
def pack(sizes, y):
    """높은 칸부터 줄에 놓되, 앞 칸 아래 남은 틈이 있으면 거기에 먼저 쌓는다. 자리와 끝 y를 돌려준다."""
    pos = []; gaps = []; x = A; row = 0
    for w, h in sizes:
        w, h = w + 8, h + 8; g = min((g for g in gaps if g[2] >= w and g[3] >= h), key=lambda g: g[3], default=None)
        if g: gaps.remove(g); gx, gy, gw, gh = g; pos.append((gx, gy)); gaps += [(gx + w, gy, gw - w, h), (gx, gy + h, gw, gh - h)]; continue
        if x + w > A:
            if row: gaps.append((x, y, A - x, row))
            y += row; x = 0; row = h
        pos.append((x, y)); gaps.append((x, y + h, w, row - h)); x += w
    return pos, y + row
def make_tex(out):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    os.makedirs(out, exist_ok=True); rng = np.random.default_rng(5); FONT = "C:/Windows/Fonts/NotoSansKR-VF.ttf"; cache = {}
    def F(n, w=600):
        if (n, w) not in cache: f = ImageFont.truetype(FONT, n); f.set_variation_by_axes([w]); cache[n, w] = f
        return cache[n, w]
    def noise(h, sx, sy, seed):
        """가로로 이어지는 얼룩(-1~1). sx·sy = 얼룩 크기(픽셀)."""
        r = np.random.default_rng(seed); n = np.fft.rfft2(r.standard_normal((h * 2, A)).astype(np.float32)); fy = np.fft.fftfreq(h * 2)[:, None]; fx = np.fft.rfftfreq(A)[None]
        n *= np.exp(-2 * (math.pi ** 2) * ((fx * sx) ** 2 + (fy * sy) ** 2) * .25); q = np.fft.irfft2(n, (h * 2, A))[:h].astype(np.float32); return q / (q.std() * 2.2 + 1e-9)
    def photo(name, key="Color"):
        im = Image.open(f"{SURF}/{name}/" + [f for f in os.listdir(f"{SURF}/{name}") if key in f and f.endswith(".jpg")][0]).convert("L").resize((2048, 2048)); a = np.asarray(im, np.float32) / 255; return np.tile(a, (1, 2))
    scr, imp = photo("Scratches002"), photo("SurfaceImperfections018"); scr = np.clip((scr - np.median(scr)) * 3, 0, 1); imp = (imp - imp.mean()) / (imp.std() * 2.5)
    col = np.zeros((A, A, 3), np.uint8); orm = np.zeros((A, A, 3), np.uint8); hgt = np.zeros((A, A), np.float32); emi = np.zeros((A, A, 3), np.uint8); at = {}; y = 0
    X = np.arange(A, dtype=np.float32)[None]
    for k, (name, (h, c, ro, me, chip, pat)) in enumerate(BANDS.items()):
        c = np.array(c, np.float32); Y = np.arange(h, dtype=np.float32)[:, None]; big, mid, fine = noise(h, 420, 180, k), noise(h, 46, 30, k + 50), noise(h, 2.2, 2.2, k + 90); oy = (k * 331) % (2048 - h); sc, im = scr[oy:oy + h], imp[oy:oy + h]
        soft = pat == "" ; tone = 1 + big * .07 + mid * (.018 if soft else .05) + fine * .045; r = ro + im * .10 + mid * .05; m = np.full((h, A), me, np.float32); met = pat == "brush"; z = fine * (.04 if met else .09 if soft else .15) + mid * (.015 if met else .05 if soft else .25); rgb = c[None, None] * tone[..., None]
        if pat != "flat": rgb *= (1 - np.clip(im * (.07 if soft else .16) + mid * (.02 if soft else .08), 0, .3))[..., None]                 # 때
        if pat == "cable": rgb = c[None, None] * (1 + big * .10 + fine * .05 + mid * .08)[..., None]; rgb += np.clip(im, 0, 1)[..., None] * np.array((16, 14, 10))
        if pat == "brush": s = noise(h, 160, .8, k + 130); rgb *= (1 + s * .035)[..., None]; r += s * .05; z += s * .05
        if pat == "edge": chipv = noise(h, 90, 30, k + 170) * .75 + noise(h, 9, 6, k + 172) * .45 + noise(h, 2.2, 2, k + 171) * .40 - .62
        elif chip: chipv = noise(h, 40, 26, k + 170) * .70 + noise(h, 2.6, 2.2, k + 171) * .60 - 1.68 + chip * .22
        if chip:
            a = np.clip(chipv * (2.6 if pat == "edge" else 7), 0, .8 if pat == "edge" else 1); rim = (np.clip(chipv * 7 + 1.2, 0, 1) - a) * (0 if pat == "edge" else .6); bare = np.array((116, 112, 103), np.float32) * (1 + fine * .12 + mid * .12)[..., None]; rgb = rgb * (1 - rim * .45)[..., None]; rgb = rgb * (1 - a[..., None]) + bare * a[..., None]; r = r * (1 - a) + .38 * a; m = m * (1 - a) + .45 * a; z -= a * (.35 if pat == "edge" else .9)
            t = noise(h, 18, 60, k + 210); rgb += (np.clip(t - .75, 0, .6) * .5)[..., None] * np.array((54, 26, 4), np.float32)   # 옅은 녹물
        if pat not in ("cable", "flat", "weave", "web"): sc = np.clip(sc * 1.6 - .75, 0, 1); rgb += (sc * 15)[..., None]; r -= sc * .05; z -= sc * .15
        if pat == "stripe": s = np.clip((((X + Y * 1.0) % 128) - 64) / 1.5, -.5, .5) + .5; s = s * (1 - np.clip(((X + Y) % 128 - 126) / 1.5, 0, 1)); rgb = rgb * s[..., None] + np.array((30, 30, 28), np.float32) * tone[..., None] * (1 - s[..., None])
        if pat == "wrap":                                                                     # 60mm 폭 천 테이프를 비스듬히 감음 + 올 무늬
            p = (X + Y * .5) % 128; s = p / 128; rgb *= (1 - .42 * np.exp(-p / 5) + s * .07)[..., None]; z += s * 3.2; w = np.sin(X * 1.57) * np.sin(Y * 1.57); rgb *= (1 + w * .05)[..., None]; z += w * .35
        if pat == "weave": w = np.sin(X * math.pi / 2) * np.sin(Y * math.pi / 2 + .6); rgb *= (1 + w * .03 + mid * .06)[..., None]; z = z * .25 + w * .05
        if pat == "web": w = np.sin(Y * math.pi / 5); e = np.minimum(Y, h - 1 - Y); st = ((e > 7) & (e < 10) & (X % 14 < 9)).astype(np.float32); rgb = rgb * (1 + w * .14)[..., None] * (1 - st * .45)[..., None]; z += w * .7 - st
        if pat == "braid": w = np.sin((X + Y) * math.pi / 8) * np.sin((X - Y) * math.pi / 8); rgb *= (1 + w * .35)[..., None]; z += w * 1.5
        col[y:y + h] = np.clip(rgb, 0, 255); orm[y:y + h] = np.clip(np.stack([np.ones_like(r), np.broadcast_to(r, (h, A)), m], -1), .05, 1) * 255; orm[y:y + h, :, 2] = np.clip(m, 0, 1) * 255; hgt[y:y + h] = z; at[name] = [0, y, A, h]; y += h

    # ---------- 칸: (이름, 폭, 높이, 그리는 함수) 그리는 함수는 (색 그림, 발광 그림, 거칠기)를 돌려준다
    items = []
    def new(w, h, bg): im = Image.new("RGB", (w, h), bg); e = Image.new("RGB", (w, h), 0); return im, e, ImageDraw.Draw(im), ImageDraw.Draw(e)
    def fit(t, w, n, wt=600):
        while F(n, wt).getlength(t) > w and n > 10: n -= 1
        return F(n, wt)
    def label(key, t, mm=None, h=6.0, bg=(45, 47, 44), fg=(206, 206, 192), px=8, wt=600, frame=False):
        n = int(h * px * .70); w = int((F(n, wt).getlength(t) + h * px * .55)) if mm is None else int(mm * px); im, e, d, _ = new(w, int(h * px), bg); d.text((w / 2, h * px / 2 - n * .02), t, font=fit(t, w - 8, n, wt), fill=fg, anchor="mm")
        if frame: d.rectangle([3, 3, w - 4, int(h * px) - 4], outline=fg, width=3)
        items.append((key, im, e, .55, w / px / 1000, h / 1000))
    small = "주전원 보조 축전지 항전1 항전2 펌프1 펌프2 환기 난방 제빙 항법등 착륙등 계기등 실내등 선외등 와이퍼 음량 주파수 밝기 대비 온도 유량 모드 감도 추력1 추력2 추력3 추력4 시험 재설정 송신 수신 확인 자동 수동 개방 잠금 점화 냉각 역추진 균형 고도 자세 방위 켬 끔 호출 압력 전압 전류 산소 습도 무전 내선 기록 정지 가동 조명 차단 접지 예열 순환 배출".split()
    for t in small: label("t." + t, EN[t], h=5.2)
    for t in ("통신", "항법", "추진", "전력", "생명 유지", "비상", "착륙 장치", "경보", "외부 등", "실내 등", "연료", "배터리"): label("h." + t, EN[t], h=7.5, fg=(226, 226, 212), wt=800)
    for t in ("비상 정착", "이륙 준비", "외부 점검", "연료 차단", "소화 1", "소화 2"): label("g." + t, EN[t], h=7.5, bg=(132, 34, 24), fg=(236, 228, 210), wt=800)
    for t in ("OFF", "ON", "0", "1", "2", "5", "10", "MAX", "MIN", "P1", "P2", "CB-1", "CB-2", "CB-3", "15A", "30A"): label("n." + t, t, h=4.4)
    for t in ("W-204", "W-117", "P-08", "H-31", "O2-3", "A-12"): label("w." + t, t, h=9, px=7, bg=(176, 172, 152), fg=(28, 28, 26), wt=700)
    for t in ("냉각수 →", "난방 →", "← 회수", "공기 →"): label("p." + t, EN[t], h=26, px=5, bg=(168, 164, 146), fg=(34, 36, 34), wt=800)
    plates = [(f"plate.{k}{tagno(T, r, i)}", f"{pre}-{tagno(T, r, i):02d}", f"{t}{tail}") for k, pre, T, tail in (("dp", "DIST PNL DP", DP, " \u00b7 28V / 115V"), ("vp", "VALVE PNL VP", VP, "")) for r, L in T.items() for i, t in enumerate(L)] + [("plate.에어록", "AIRLOCK 1", "CHECK PRESS BEFORE OPENING")]
    for key, t, s in plates:
        im, e, d, _ = new(480, 173, (32, 34, 33)); d.rectangle([7, 7, 472, 165], outline=(190, 188, 172), width=3); d.text((24, 58), t, font=fit(t, 416, 56, 800), fill=(214, 212, 196), anchor="lm"); d.text((24, 124), s, font=fit(s, 420, 34, 500), fill=(170, 168, 152), anchor="lm"); [d.ellipse([x - 6, v - 6, x + 6, v + 6], fill=(120, 116, 104)) for x in (458,) for v in (20, 152)]; items.append((key, im, e, .5, .12, .0433))
    for key, t, s, q in (("warn.volt", "CAUTION", "HIGH VOLTAGE", "DE-ENERGIZE BEFORE OPENING"), ("warn.valve", "NOTICE", "LOCK OUT VALVE", "CHECK PRESS BEFORE WORK"), ("warn.airlock", "WARNING", "DECOMPRESSION", "KEEP OUT WHEN LIGHT IS ON"), ("warn.fire", "FIRE EXT", "PULL PIN", "AIM AND SQUEEZE LEVER")):
        im, e, d, _ = new(640, 300, (164, 152, 120)); d.rectangle([0, 0, 639, 299], outline=(30, 30, 28), width=10); d.rectangle([0, 0, 190, 299], fill=(136, 42, 28) if "fire" in key or "airlock" in key else (150, 98, 30))
        d.polygon([(95, 70), (165, 200), (25, 200)], outline=(24, 24, 22), fill=(200, 190, 160)); d.line([(95, 70), (165, 200), (25, 200), (95, 70)], fill=(24, 24, 22), width=9); d.line([(95, 112), (95, 158)], fill=(24, 24, 22), width=13); d.ellipse([87, 172, 103, 188], fill=(24, 24, 22))
        d.text((210, 74), t, font=fit(t, 408, 84, 850), fill=(28, 28, 26), anchor="lm"); d.text((210, 162), s, font=fit(s, 408, 62, 750), fill=(28, 28, 26), anchor="lm"); d.text((210, 236), q, font=fit(q, 408, 40, 600), fill=(48, 46, 40), anchor="lm"); items.append((key, im, e, .6, .128, .060))
    def dial(key, name, unit, lo, hi, step, val, bad):
        n = 340; im, e, d, g = new(n, n, (18, 20, 20)); c = n / 2; ang = lambda v: math.radians(225 - 270 * (v - lo) / (hi - lo)); P = lambda v, r: (c + math.cos(ang(v)) * r, c - math.sin(ang(v)) * r)
        a0, a1 = [-math.degrees(ang(v)) for v in bad]; d.arc([18, 18, n - 18, n - 18], a0, a1, fill=(170, 46, 30), width=12); fg = (218, 218, 204); v = lo; i = 0
        while v <= hi + 1e-6:
            big = i % 5 == 0; d.line([P(v, 152), P(v, 124 if big else 138)], fill=fg, width=6 if big else 3)
            if big: d.text(P(v, 97), f"{v:g}", font=F(32, 600), fill=fg, anchor="mm")
            v += step; i += 1
        d.text((c, c - 38), name, font=F(32, 700), fill=fg, anchor="mm"); d.text((c, c + 64), unit, font=F(25, 500), fill=(170, 170, 158), anchor="mm"); e.paste(im.point(lambda q: int(q * .13)))
        items.append((key, im, e, .35, .062, .062)); at_val[key] = math.degrees(ang(val))
    at_val = {}
    for a_ in (("d.압력", "PRESS", "bar", 0, 10, .4, 6.2, (8, 10)), ("d.온도", "TEMP", "°C", 0, 100, 4, 41, (80, 100)), ("d.전압", "VOLT", "V", 0, 40, 1.6, 21, (0, 16)), ("d.유량", "FLOW", "L/min", 0, 50, 2, 18, (0, 8)), ("d.회전", "RPM", "×100", 0, 60, 2.4, 0, (48, 60)), ("d.산소", "O2", "%", 10, 30, .8, 20.8, (10, 18))): dial(*a_)
    # 경보 표시창 28×14mm: 켜짐은 발광, 꺼짐은 어두운 글자
    for t, c in (("추진 1", None), ("추진 2", None), ("추진 3", RED_), ("추진 4", None), ("주전원", AMBER), ("보조", WHITE), ("동력로", RED_), ("냉각", None), ("선체", AMBER), ("기압", WHITE), ("산소", WHITE), ("화재", None), ("통신", AMBER), ("항법", WHITE), ("연료", None), ("에어록", WHITE), ("다리", None), ("화물문", None), ("제빙", None), ("시험", None)):
        im, e, d, g = new(264, 132, (22, 24, 25)); k_, t = t, EN[t]; f = fit(t, 236, 58, 800)
        if c: im.paste(tuple(int(v * .62) for v in c), [0, 0, 264, 132]); e.paste(tuple(int(v * .62) for v in c), [0, 0, 264, 132]); d.text((132, 64), t, font=f, fill=(20, 18, 18), anchor="mm"); g.text((132, 64), t, font=f, fill=(4, 4, 4), anchor="mm")
        else: d.text((132, 64), t, font=f, fill=(84, 88, 88), anchor="mm")
        items.append(("a." + k_, im, e, .3, .028, .014))
    for t in "1 2 3 4 5 6 7 8 9 0 * #".split(): im, e, d, g = new(112, 112, (120, 118, 106)); d.text((56, 52), t, font=F(70, 700), fill=(26, 26, 24), anchor="mm"); items.append(("k." + t, im, e, .5, .014, .014))
    # 작은 화면 네 개(98×62mm)
    def panel(key, title, body):
        im, e, d, g = new(588, 372, (6, 9, 11)); g.rectangle([0, 0, 587, 371], fill=(3, 6, 8)); g.rectangle([0, 0, 587, 52], fill=(34, 48, 58)); g.text((16, 26), title, font=F(34, 700), fill=WHITE, anchor="lm"); body(g); items.append((key, im, e, .15, .098, .062))
    def s_radio(g):
        g.text((24, 122), "121.500", font=F(92, 500), fill=WHITE, anchor="lm"); g.text((440, 130), "MHz", font=F(36, 500), fill=DIM, anchor="lm"); g.text((24, 212), "예비 243.000", font=F(40, 500), fill=DIM, anchor="lm"); g.text((24, 326), "장거리 어레이 응답 없음", font=F(36, 700), fill=AMBER, anchor="lm"); xs = np.arange(24, 564, 3); r = np.random.default_rng(3); g.line([(int(x), int(270 + 16 * r.standard_normal() * math.exp(-((x - 290) / 180) ** 2))) for x in xs], fill=(150, 176, 196), width=2)
    def s_power(g):
        for i, (t, v, c) in enumerate((("주 모선", 0, RED_), ("보조", .31, AMBER), ("축전지", .74, WHITE), ("비상", .98, WHITE))): Y_ = 96 + i * 70; g.text((20, Y_), t, font=F(38, 600), fill=DIM, anchor="lm"); g.rectangle([190, Y_ - 18, 470, Y_ + 18], outline=DIM, width=2); g.rectangle([190, Y_ - 18, 190 + int(280 * v), Y_ + 18], fill=c); g.text((566, Y_), f"{int(v * 100)}%", font=F(38, 600), fill=c, anchor="rm")
    def s_att(g):
        g.line([(60, 236), (528, 208)], fill=WHITE, width=4); [g.line([(294 - w, 222 + k * 34 + w * .03), (294 + w, 222 + k * 34 - w * .03)], fill=DIM, width=2) for k, w in ((-3, 40), (-2, 70), (-1, 40), (1, 40), (2, 70), (3, 40))]; g.line([(200, 222), (262, 222), (294, 246), (326, 222), (388, 222)], fill=AMBER, width=6); g.text((22, 340), "숙임 3.0°", font=F(36, 600), fill=WHITE, anchor="lm"); g.text((566, 340), "기욺 2.0°", font=F(36, 600), fill=WHITE, anchor="rm")
    def s_lock(g):
        g.text((24, 118), "이쪽 101 kPa", font=F(50, 600), fill=WHITE, anchor="lm"); g.text((24, 190), "건너 101 kPa", font=F(50, 600), fill=WHITE, anchor="lm"); g.rectangle([24, 246, 564, 276], outline=DIM, width=2); g.rectangle([24, 246, 564, 276], fill=(160, 190, 210)); g.text((24, 330), "기밀 정상 · 문 사용 가능", font=F(36, 600), fill=DIM, anchor="lm")
    panel("s.radio", "통신 1", s_radio); panel("s.power", "전력 배분", s_power); panel("s.att", "자세", s_att); panel("s.lock", "기밀문", s_lock)
    def s_lift(top):
        def body(g):
            g.text((24, 118), "현재 층", font=F(38, 600), fill=DIM, anchor="lm"); g.text((180, 118), "함교" if top else "거주층", font=F(62, 700), fill=WHITE, anchor="lm"); g.line([(500, 84), (500, 330)], fill=DIM, width=4); [g.rectangle([478, y, 522, y + 26], outline=DIM, width=3) for y in (84, 304)]; y = 80 if top else 300; g.rectangle([470, y, 530, y + 34], fill=(160, 190, 210)); g.text((24, 200), "승강기 호출 가능", font=F(38, 600), fill=DIM, anchor="lm"); g.text((24, 326), "보조 전원으로 운전", font=F(38, 700), fill=AMBER, anchor="lm")
        return body
    panel("s.lift", "승강기", s_lift(True)); panel("s.lift_low", "승강기", s_lift(False))
    # 빛나는 면: 등 유리(골 무늬), 표시등
    def lens(key, w, h, c, k=1.0, rib=14):
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); fall = np.clip(np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / (min(w, h) * .32), 0, 1) ** .6; v = (.45 + .55 * fall) * (.86 + .14 * np.cos(xx * 2 * math.pi / rib)) * k; a = np.clip(v[..., None] * np.array(c), 0, 255).astype(np.uint8); im = Image.fromarray(a); items.append((key, im.point(lambda q: int(q * .8)), im, .25, w / PXM, h / PXM))
    lens("glow.white", 480, 150, (236, 242, 255)); lens("glow.warn", 200, 100, (255, 70, 36)); lens("glow.w", 60, 60, WHITE, .9, 60); lens("glow.a", 60, 60, AMBER, .9, 60); lens("glow.r", 60, 60, RED_, .9, 60); lens("glow.off", 60, 60, (40, 44, 46), .5, 60); lens("glow.foot", 300, 60, (214, 228, 250), .75)
    dead = [i for i in items if i[0] == "glow.off"][0]; dead[2].paste((0, 0, 0), [0, 0, 60, 60])
    for i, (key, im, e, *q) in enumerate(items):                                              # 실물보다 촘촘한 칸은 줄인다
        k = .8 if key.startswith(("warn.", "plate.")) else .74 if key.startswith("a.") else 1
        if k < 1: g = (round(im.size[0] * k), round(im.size[1] * k)); items[i] = (key, im.resize(g, Image.LANCZOS), e.resize(g, Image.LANCZOS), *q)
    items.sort(key=lambda i: (-i[1].size[1], -i[1].size[0])); size = {}; pos, y = pack([i[1].size for i in items], y); print("칸 끝", y, "/", A); assert y <= A, "칸이 모자란다"
    for (key, im, e, ro, wm, hm), (x, y) in zip(items, pos):
        w, h = im.size
        q = np.asarray(im, np.float32); eq = np.asarray(e); n = noise(h, 9, 9, w + h)[:, :w]; dirt = 0 if eq.any() else 1
        def put(dst, src): dst[y + 4 - 4:y + h + 8, x:x + w + 8] = np.pad(src, ((4, 4), (4, 4)) + (((0, 0),) if src.ndim == 3 else ()), mode="edge")
        put(col, np.clip(q * (1 + n * .06 * dirt)[..., None] * (1 - np.clip(imp[200:200 + h, x % 2000:x % 2000 + w] * .14 * dirt, 0, .4))[..., None], 0, 255).astype(np.uint8)); put(emi, eq); put(orm, np.stack([np.full((h, w), 255.), np.clip((ro + n * .06) * 255, 8, 255), np.zeros((h, w))], -1).astype(np.uint8)); put(hgt, np.zeros((h, w), np.float32))
        at[key] = [x + 4, y + 4, w, h]; size[key] = [wm, hm]
    gx = np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1); gy = np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0); nz = 1 / np.sqrt((gx * .5) ** 2 + (gy * .5) ** 2 + 1); nrm = np.stack([-gx * .5 * nz, gy * .5 * nz, nz], -1)
    Image.fromarray(col).save(f"{out}/kit_detail_color.jpg", quality=95, subsampling=0); Image.fromarray(((nrm + 1) * 127.5).clip(0, 255).astype(np.uint8)).save(f"{out}/kit_detail_normal.jpg", quality=95, subsampling=0)
    o, r, m = Image.fromarray(orm).resize((2048, 2048), Image.BOX).split(); Image.merge("RGBA", (m, o, m, r.point(lambda v: 255 - v))).save(f"{out}/kit_detail_mask.png"); Image.fromarray(emi).save(f"{out}/kit_detail_emission.png")
    json.dump(dict(at=at, size=size, dial=at_val), open(f"{out}/atlas.json", "w", encoding="utf8"), ensure_ascii=False)


if "bpy" not in sys.modules and len(sys.argv) > 1 and sys.argv[1] == "tex": make_tex(sys.argv[2]); sys.exit()


# =====================================================================  조각 만들기
import bpy
from contextlib import contextmanager
from mathutils import Vector, Matrix, Quaternion
V = lambda *a: Vector(a); X_, Y_, Z_ = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
ATL = {}; DIST_Z = .185                                                       # 분전함 앞판 높이
OPEN = {x for x in os.environ.get("DETAIL_OPEN", "").split(",") if x}                       # 비울 격납고 옆벽 칸(시안 확인용). 게임에서는 ShipDetail.Open
EDGE = dict(paint="edge", paint2="edge", dark="edged", hazard="edge", red="edge", steel="steel", plast="plast")


def frame(o, u, v):
    """원점 o, 오른쪽 u, 위 v인 판 좌표. 판 앞쪽(보는 사람 쪽)이 +z."""
    u, v = Vector(u).normalized(), Vector(v).normalized(); n = u.cross(v); return Matrix(((u.x, v.x, n.x, o[0]), (u.y, v.y, n.y, o[1]), (u.z, v.z, n.z, o[2]), (0, 0, 0, 1)))


class B:
    """메시 하나를 모은다. 길이는 미터. at(행렬) 안에서는 그 좌표로 만든다."""
    def __init__(s, seed=1): s.v, s.f, s.uv, s.mi, s.fl = [], [], [], [], []; s.soft = []; s.M = Matrix.Identity(4); s.r = random.Random(seed); s.mats = ["kit_detail"]
    @contextmanager
    def at(s, m): o = s.M; s.M = o @ m; yield s; s.M = o
    def verts(s, P): k = len(s.v); s.v += [(s.M @ Vector(p)).to_tuple() for p in P]; return k
    def face(s, idx, uv, mat=0, flat=False): s.f.append(tuple(idx)); s.uv += uv; s.mi.append(mat); s.fl.append(flat)
    def band(s, m, S, T, s0=None):
        _, y, _, h = ATL["at"][m]; S, T = np.asarray(S, float), np.asarray(T, float); T = T - T.min(); e = T.max() * PXM; lim = h - 8
        k = min(1, lim / max(e, 1e-6)); off = 4 + (lim - e * k) * s.r.random(); s0 = s.r.random() * 2 if s0 is None else s0
        q = k ** .75                                                  # 띠보다 넓은 면은 가로도 함께 늘려 무늬가 한쪽으로 늘어지지 않게 한다
        return [((s0 * PXM + a * PXM * q) / A, 1 - (y + off + b * PXM * k) / A) for a, b in zip(S, T)]
    # --- 기본꼴
    def box(s, c, d, m="dark", ch=0, rot=None, skip=""):
        """c 가운데, d 크기, ch 모서리 깎기. skip에 적은 면(xXyYzZ, 소문자가 -)은 만들지 않는다."""
        hx, hy, hz = d[0] / 2, d[1] / 2, d[2] / 2; ch = min(ch, hx * .9, hy * .9, hz * .9); T = Matrix.Translation(Vector(c)) @ (rot.to_4x4() if rot is not None else Matrix.Identity(4))
        with s.at(T):
            if ch <= 0:
                for ax in range(3):
                    for sg in (-1, 1):
                        if ("xyz"[ax] if sg < 0 else "XYZ"[ax]) in skip: continue
                        a, b = (ax + 1) % 3, (ax + 2) % 3; H = (hx, hy, hz); P = []
                        for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)): v = [0, 0, 0]; v[ax] = sg * H[ax]; v[a] = p * H[a]; v[b] = q * H[b]; P.append(v)
                        if sg < 0: P.reverse()
                        k = s.verts(P); L = (a, b) if H[a] >= H[b] else (b, a); s.face((k, k + 1, k + 2, k + 3), s.band(m, [p[L[0]] for p in P], [p[L[1]] for p in P]), flat=True)
                return
            H = (hx, hy, hz); idx = {}; P = []; off = lambda i, g: ("xyz"[i] if g < 0 else "XYZ"[i]) in skip
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        for ax in range(3): sg = (sx, sy, sz); idx[sg, ax] = len(P); P.append([sg[i] * (H[i] if i == ax or off(i, sg[i]) else H[i] - ch) for i in range(3)])
            k = s.verts(P)
            for ax in range(3):
                a, b = (ax + 1) % 3, (ax + 2) % 3
                for sg in (-1, 1):
                    if ("xyz"[ax] if sg < 0 else "XYZ"[ax]) in skip: continue
                    I = []
                    for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)): g = [0, 0, 0]; g[ax] = sg; g[a] = p; g[b] = q; I.append(idx[tuple(g), ax])
                    if sg < 0: I.reverse()
                    L = (a, b) if H[a] >= H[b] else (b, a); s.face([k + i for i in I], s.band(m, [P[i][L[0]] for i in I], [P[i][L[1]] for i in I]), flat=True)
            em = EDGE.get(m, m)
            for ax in range(3):                                                             # ax와 나란한 모서리 넷
                a, b = (ax + 1) % 3, (ax + 2) % 3
                for p in (-1, 1):
                    for q in (-1, 1):
                        if off(a, p) or off(b, q): continue
                        def G(e, w): g = [0, 0, 0]; g[ax] = e; g[a] = p; g[b] = q; return idx[tuple(g), w]
                        I = [G(-1, a), G(1, a), G(1, b), G(-1, b)]; ps = [P[i] for i in I]; n = (Vector(ps[1]) - Vector(ps[0])).cross(Vector(ps[2]) - Vector(ps[0])); out = [0, 0, 0]; out[a] = p; out[b] = q
                        if n.dot(Vector(out)) < 0: I.reverse()
                        s.face([k + i for i in I], s.band(em, [P[i][ax] for i in I], [abs(P[i][a]) for i in I]))
            for sg in sorted({g for g, _ in idx}):
                if any(off(i, sg[i]) for i in range(3)): continue
                I = [idx[sg, i] for i in range(3)]; n = (Vector(P[I[1]]) - Vector(P[I[0]])).cross(Vector(P[I[2]]) - Vector(P[I[0]]))
                if n.dot(Vector(sg)) < 0: I.reverse()
                s.face([k + i for i in I], s.band(em, [0, ch, ch], [0, 0, ch]))
    def rings(s, R, m, caps=(0, 0), closed=False, S=None, T=None, flat=False, capm=None):
        """같은 점 수의 고리들을 잇는다. R = 고리마다 점 목록(축 방향으로 볼 때 반시계)."""
        n = len(R[0]); k = s.verts([p for r in R for p in r]); L = [0.0]
        for a, b in zip(R, R[1:]): L.append(L[-1] + sum((Vector(p) - Vector(q)).length for p, q in zip(a, b)) / n)
        c = [0.0]
        for i in range(n): c.append(c[-1] + max((Vector(r[i]) - Vector(r[(i + 1) % n])).length for r in R))
        if S is not None: L = [x * S for x in L]
        grid = np.array(s.band(m, [x for x in L for _ in range(n + 1)], [c[i] for _ in L for i in range(n + 1)])).reshape(len(L), n + 1, 2)
        for j in range(len(R) - 1):
            for i in range(n): i2 = (i + 1) % n; s.face((k + j * n + i, k + j * n + i2, k + (j + 1) * n + i2, k + (j + 1) * n + i), [tuple(grid[j, i]), tuple(grid[j, i + 1]), tuple(grid[j + 1, i + 1]), tuple(grid[j + 1, i])], flat=flat)
        for e, j in ((0, 0), (1, len(R) - 1)):
            if not caps[e]: continue
            P = [Vector(p) for p in R[j]]; o = sum(P, Vector()) / n; u = (P[0] - o).normalized(); w = (P[1] - o); w = (w - u * w.dot(u)).normalized(); I = list(range(n)); I = I[::-1] if e == 0 else I
            s.face([k + j * n + i for i in I], s.band(capm or m, [(P[i] - o).dot(u) for i in I], [(P[i] - o).dot(w) for i in I]), flat=True)
    def lathe(s, p, ax, prof, n=16, m="steel", caps=(0, 1), up=None, capm=None):
        """축 ax를 따라 (반지름, 높이) 윤곽을 돌린다."""
        ax = Vector(ax).normalized(); u = (ax.orthogonal() if up is None else Vector(up) - ax * ax.dot(Vector(up))).normalized(); w = ax.cross(u); p = Vector(p)
        s.rings([[p + ax * h + (u * math.cos(2 * math.pi * i / n) + w * math.sin(2 * math.pi * i / n)) * r for i in range(n)] for r, h in prof], m, caps, capm=capm)
    def cyl(s, p, q, r, n=12, m="steel", ch=0, caps=(1, 1), r2=None, up=None):
        d = (Vector(q) - Vector(p)).length; r2 = r if r2 is None else r2; pr = [(r, 0), (r2, d)]
        if ch: pr = ([(r - ch, 0), (r, ch)] if caps[0] else [(r, 0)]) + ([(r2, d - ch), (r2 - ch, d)] if caps[1] else [(r2, d)])
        s.lathe(p, Vector(q) - Vector(p), pr, n, m, caps, up)
    def tube(s, pts, r, n=8, m="black", caps=(1, 1)):
        P = [Vector(p) for p in pts]; T = [((P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])).normalized() for i in range(len(P))]; u = T[0].orthogonal().normalized(); R = []
        for p, t in zip(P, T): u = (u - t * u.dot(t)).normalized(); w = t.cross(u); R.append([p + (u * math.cos(2 * math.pi * i / n) + w * math.sin(2 * math.pi * i / n)) * r for i in range(n)])
        i0 = len(s.f); s.rings(R, m, caps); s.soft += [i for i in range(i0, len(s.f)) if not s.fl[i]]
    def torus(s, c, ax, R, r, n=20, k=6, m="steel", a0=0, a1=2 * math.pi):
        ax = Vector(ax).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u); full = a1 - a0 > 6.28; N = n + 1
        s.tube([Vector(c) + (u * math.cos(a0 + (a1 - a0) * i / n) + w * math.sin(a0 + (a1 - a0) * i / n)) * R for i in range(N)], r, k, m, (0, 0) if full else (1, 1))
    def prism(s, prof, x0, x1, m="paint", caps=True, mats=None):
        """(y, z) 윤곽을 x0→x1로 밀어낸다. 윤곽은 +x에서 볼 때 반시계. mats = 면마다 재질."""
        n = len(prof); k = s.verts([(x, a, b) for x in (x0, x1) for a, b in prof])
        for i in range(n):
            j = (i + 1) % n; mm = mats[i] if mats else m
            if mm is None: continue
            e = math.dist(prof[i], prof[j]); W = abs(x1 - x0); I = (k + i, k + j, k + n + j, k + n + i); q = ([0, 0, W, W], [0, e, e, 0]) if W >= e else ([0, e, e, 0], [0, 0, W, W]); s.face(I, s.band(mm, *q), flat=True)
        if caps:
            for e, o in ((0, 1), (n, 0)): I = [k + e + i for i in range(n)]; uv = s.band(m, [p[0] for p in prof], [p[1] for p in prof]); s.face(I if not o else I[::-1], uv if not o else uv[::-1], flat=True)
    def decal(s, key, c, w=None, h=None, u=X_, v=Y_, k=1.0, crop=None, mat=None):
        """칸 하나를 붙인 네모. 크기를 안 주면 실제 크기."""
        c, u, v = Vector(c), Vector(u), Vector(v); q = [c - u * w / 2 - v * h / 2, c + u * w / 2 - v * h / 2, c + u * w / 2 + v * h / 2, c - u * w / 2 + v * h / 2] if w else None
        if mat is not None:                                                                 # 다른 재질(Screen): key = 칸 번호
            if mat not in s.mats: s.mats.append(mat)
            col, row = key % 4, key // 4; uv = [((col + .012 + x * .976) / 4, 1 - (row + 1) / 2 + (.012 + y * .976) / 2) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
            if crop: uv = [((col + .012 + x * .976) / 4, 1 - (row + 1) / 2 + (crop + y * (.988 - crop)) / 2) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
            i = s.verts(q); s.face((i, i + 1, i + 2, i + 3), uv, s.mats.index(mat), True); return
        x, y, pw, ph = ATL["at"][key]
        if not w: W, H = ATL["size"][key]; w, h = W * k, H * k; q = [c - u * w / 2 - v * h / 2, c + u * w / 2 - v * h / 2, c + u * w / 2 + v * h / 2, c - u * w / 2 + v * h / 2]
        i = s.verts(q); s.face((i, i + 1, i + 2, i + 3), [((x + .5) / A, 1 - (y + ph - .5) / A), ((x + pw - .5) / A, 1 - (y + ph - .5) / A), ((x + pw - .5) / A, 1 - (y + .5) / A), ((x + .5) / A, 1 - (y + .5) / A)], 0, True)
    def tris(s): return sum(len(f) - 2 for f in s.f)
    def mesh(s, name):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", np.array(s.uv, np.float32).ravel()); me.polygons.foreach_set("material_index", s.mi)
        [me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in s.mats]; me.polygons.foreach_set("use_smooth", [not x for x in s.fl]); me.set_sharp_from_angle(angle=math.radians(42))
        if s.soft:                                                                            # 관과 전선은 각 수가 적어도 둥글게 음영을 준다
            n = len(me.loops); e = np.zeros(n, np.int32); me.loops.foreach_get("edge_index", e); t = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", t); hard = np.ones(len(me.polygons), bool); hard[s.soft] = False; bad = np.zeros(len(me.edges), bool); bad[e[np.repeat(hard, t)]] = True
            at = me.attributes.get("sharp_edge")
            if at: q = np.zeros(len(me.edges), bool); at.data.foreach_get("value", q); at.data.foreach_set("value", q & bad)
        me.validate(); me.update(); return me

    # ---------- 판에 다는 것들(판 좌표: x 오른쪽, y 위, z 앞)
    def text(s, key, x, y, z=.0004, k=1.0): s.decal(key, (x, y, z), k=k)
    def screw(s, x, y, z=0, r=.0045):
        """점검판의 반 바퀴 나사."""
        s.lathe((x, y, z), Z_, [(r * 1.25, -.0004), (r, .0018)], 7, "steel"); a = s.r.random() * 3.14; s.box((x, y, z + .0018), (r * 1.7, r * .34, .0006), "black", rot=Matrix.Rotation(a, 3, "Z"), skip="z")
    def hexbolt(s, x, y, z=0, r=.006): s.lathe((x, y, z), Z_, [(r * 1.5, 0), (r * 1.5, r * .3)], 8, "steel"); s.lathe((x, y, z + r * .3), Z_, [(r, 0), (r, r * .7), (r * .82, r * .95)], 6, "steel")
    def plate(s, x0, x1, y0, y1, t=.0025, m="dark", ch=.0014, screws=True, z=0, gap=0):
        """따로 떼어 낼 수 있는 조작판 하나."""
        s.box(((x0 + x1) / 2, (y0 + y1) / 2, z + t / 2 - .002), (x1 - x0 - .003, y1 - y0 - .003, t + .004), m, ch, skip="z")
        if screws:
            nx = max(2, round((x1 - x0) / .16) + 1); ny = max(2, round((y1 - y0) / .16) + 1); q = {(x0 + .009 + (x1 - x0 - .018) * i / (nx - 1), y0 + .009 + (y1 - y0 - .018) * j / (ny - 1)) for i in range(nx) for j in range(ny) if i in (0, nx - 1) or j in (0, ny - 1)}
            for x, y in sorted(q):
                if not (gap and y > y1 - .012 and abs(x - (x0 + x1) / 2) < gap): s.screw(x, y, z + t, .0036)
    def line(s, x0, y0, x1, y1, z=.0003, w=.0009, m="key"):
        d = Vector((x1 - x0, y1 - y0, 0)); L = d.length; d /= L; n = V(-d.y, d.x, 0) * w / 2; a, b = V(x0, y0, z), V(x1, y1, z); k = s.verts([a - n, b - n, b + n, a + n]); s.face((k, k + 1, k + 2, k + 3), s.band(m, [0, L, L, 0], [0, 0, w, w]), flat=True)
    def title(s, key, x0, x1, y, z=.0004):
        """구역 이름과 양쪽으로 내려오는 묶음 줄."""
        w = ATL["size"][key][0]; c = (x0 + x1) / 2; s.decal(key, (c, y, z)); [(s.line(a, y, b, y, z), s.line(e, y, e, y - .006, z)) for a, b, e in ((x0, c - w / 2, x0), (c + w / 2, x1, x1)) if b - a > .004]
    def push(s, x, y, w=.014, h=None, m="key", key=None, up=.0065, z=0):
        h = h or w; s.box((x, y, z + .0015), (w + .006, h + .006, .003), "plast", .0008, skip="z"); s.box((x, y, z + up / 2), (w, h, up), m, .0011, skip="z")
        if key: s.decal(key, (x, y, z + up + .0002), w - .0026, h - .0026)
    def toggle(s, x, y, up=None, z=0, k=1.0, tip="steel"):
        up = s.r.random() < .6 if up is None else up; s.lathe((x, y, z), Z_, [(.0074 * k, 0), (.0074 * k, .0022 * k)], 6, "steel"); s.lathe((x, y, z + .0022 * k), Z_, [(.0050 * k, 0), (.0040 * k, .0046 * k)], 6, "steel")
        a = math.radians(24 if up else -24); d = V(0, math.sin(a), math.cos(a)); p = V(x, y, z + .004 * k); s.lathe(p, d, [(.0017 * k, 0), (.0033 * k, .0165 * k), (.0020 * k, .0195 * k)], 6, tip)
    def guard(s, x, y, m="red", z=0, open_=False):
        """덮개 달린 위험 스위치. 24×44mm."""
        s.box((x, y, z + .001), (.030, .054, .002), "stripe", skip="z"); s.toggle(x, y - .004, False, z + .002)
        T = Matrix.Translation((x, y + .021, z + .006)) @ Matrix.Rotation(math.radians(-78 if open_ else 0), 4, "X"); s.cyl((x - .0135, y + .021, z + .006), (x + .0135, y + .021, z + .006), .0032, 8, "steel")
        with s.at(T):
            for sx in (-1, 1): s.box((sx * .0112, -.020, .008), (.0016, .040, .020), m, .0005)
            s.box((0, -.017, .0185), (.024, .034, .0018), m, .0007); s.box((0, -.036, .0150), (.024, .0018, .0085), m, .0006, Matrix.Rotation(.5, 3, "X")); s.box((0, -.0415, .0125), (.016, .008, .0016), m, .0005)
    def knob(s, x, y, r=.011, a=None, z=0, m="plast", h=.015):
        a = s.r.uniform(-2.2, 2.2) if a is None else a; s.lathe((x, y, z), Z_, [(r * 1.28, 0), (r * 1.28, .002), (r * 1.1, .0035)], 14, m, (0, 0)); n = 16
        R = [[(x + math.cos(2 * math.pi * i / n) * q * (1 if i % 2 else .93), y + math.sin(2 * math.pi * i / n) * q * (1 if i % 2 else .93), z + h_) for i in range(n)] for q, h_ in ((r, .0025), (r * .96, h - .0015), (r * .84, h))]; s.rings(R, m, (0, 1))
        d = V(-math.sin(a), math.cos(a), 0); s.line(x + d.x * r * .1, y + d.y * r * .1, x + d.x * r * .82, y + d.y * r * .82, z + h + .0003, .0016, "key")
        for k in range(-3, 4): e = V(-math.sin(k * .75), math.cos(k * .75), 0); s.line(x + e.x * r * 1.42, y + e.y * r * 1.42, x + e.x * r * 1.68, y + e.y * r * 1.68, z + .0003, .0007)
    def rotary(s, x, y, a=None, z=0):
        """막대 손잡이 선택 스위치."""
        a = s.r.choice((-.8, 0, .8)) if a is None else a; s.lathe((x, y, z), Z_, [(.0135, 0), (.0135, .003), (.011, .0055)], 18, "plast"); s.box((x, y, z + .010), (.0072, .029, .013), "key", .0022, Matrix.Rotation(a, 3, "Z")); d = V(-math.sin(a), math.cos(a), 0); s.line(x + d.x * .004, y + d.y * .004, x + d.x * .013, y + d.y * .013, z + .0168, .0014, "black")
        for k in (-.8, 0, .8): e = V(-math.sin(k), math.cos(k), 0); s.line(x + e.x * .0165, y + e.y * .0165, x + e.x * .0195, y + e.y * .0195, z + .0003, .0008)
    def lamp(s, x, y, c="off", r=.0042, z=0): s.lathe((x, y, z), Z_, [(r * 1.7, 0), (r * 1.7, .002), (r * 1.25, .0034), (r * 1.1, .003)], 12, "steel", (0, 0)); s.decal("glow." + c, (x, y, z + .0038), r * 1.7, r * 1.7); s.lathe((x, y, z + .001), Z_, [(r * 1.12, 0), (r * .9, .0030)], 8, "glass")
    def breaker(s, x, y, out=False, key="n.5", z=0): h = .014 if out else .009; s.lathe((x, y, z), Z_, [(.0064, 0), (.0058, .0036)], 6, "steel", (0, 1)); s.lathe((x, y, z + .003), Z_, [(.0048, 0), (.0050, h - .002)], 6, "plast"); s.decal(key, (x, y, z + h + .0013), .0070, .0048)
    def gauge(s, x, y, key, D=.062, z=0, val=None, f=None):
        """바늘 계기. 네모 테 안에 유리 테두리, 나사 넷."""
        r = D / 2; s.box((x, y, z + .002), (D + .006, D + .006, .004), "plast", .0015, skip="z"); s.lathe((x, y, z + .004), Z_, [(r, 0), (r, .0035), (r * .955, .0055), (r * .90, .0048), (r * .88, .0004)], 18, "plast", (0, 0)); s.decal(key, (x, y, z + .0044), D * .885, D * .885)
        val = 225 - 270 * f if f is not None else val; a = math.radians(ATL["dial"][key] if val is None else val); d = V(math.cos(a), math.sin(a), 0); n = V(-d.y, d.x, 0); o = V(x, y, z + .0062); k = s.verts([o - d * r * .2 - n * .0014, o + d * r * .64 - n * .0004, o + d * r * .64 + n * .0004, o - d * r * .2 + n * .0014]); s.face((k, k + 1, k + 2, k + 3), s.band("key", [0, r, r, 0], [0, 0, .002, .002]), flat=True); s.lathe((x, y, z + .0045), Z_, [(r * .13, 0), (r * .13, .0024), (r * .09, .003)], 10, "plast"); [s.screw(x + i * (r - .001), y + j * (r - .001), z + .004, .0022) for i in (-1, 1) for j in (-1, 1)]
    def annun(s, x, y, keys, cols=5, z=0, k=1.0):
        w, h = .031 * k, .017 * k; rows = -(-len(keys) // cols); s.box((x, y, z + .003), (cols * w + .010, rows * h + .010, .006), "plast", .0018, skip="z")
        for i, t in enumerate(keys): s.decal("a." + t, (x + (i % cols - (cols - 1) / 2) * w, y - (i // cols - (rows - 1) / 2) * h, z + .0066), .028 * k, .014 * k)
    def screen(s, x, y, w, h, key, mat=None, z=0, keys=0, crop=None):
        """화면: 두꺼운 테, 깊이 들어간 유리, 아래 누름 단추."""
        b = .014; yb = .016 if keys else 0; H = h + b * 2 + yb; yc = y - yb / 2
        for cx, cy, dx, dy in ((x, y + h / 2 + b / 2, w + 2 * b, b), (x, y - h / 2 - (b + yb) / 2, w + 2 * b, b + yb), (x - w / 2 - b / 2, y, b, h), (x + w / 2 + b / 2, y, b, h)): s.box((cx, cy, z + .007), (dx, dy, .014), "plast", .0022, skip="z")
        s.decal(key, (x, y, z + .005), w, h, mat=mat, crop=crop); [s.screw(x + i * (w / 2 + b / 2), yc + j * (H / 2 - b / 2), z + .014, .003) for i in (-1, 1) for j in (-1, 1)]
        for i in range(keys): s.push(x + (i - (keys - 1) / 2) * w / keys, y - h / 2 - b / 2 - .008, .016, .009, "key", z=z + .0135, up=.004)
    def keypad(s, x, y, p=.0185, z=0): s.box((x, y, z + .001), (p * 3 + .006, p * 4 + .006, .002), "plast", .0007, skip="z"); [s.push(x + (i % 3 - 1) * p, y + (1.5 - i // 3) * p, .0132, key="k." + t, z=z + .001) for i, t in enumerate("1 2 3 4 5 6 7 8 9 * 0 #".split())]
    def slider(s, x, y, L=.06, t=None, z=0): t = s.r.random() if t is None else t; s.box((x, y, z + .0005), (.004, L, .001), "black", skip="z"); s.box((x, y + (t - .5) * (L - .012), z + .006), (.014, .009, .011), "key", .0018); [s.line(x + .010, y + (k / 6 - .5) * (L - .012), x + (.0165 if k % 3 == 0 else .0135), y + (k / 6 - .5) * (L - .012)) for k in range(7)]

    # ---------- 배관과 전선(배 좌표나 벽 좌표 아무 데서나)
    @staticmethod
    def bend(pts, R, n=6):
        """꺾이는 곳을 반지름 R로 둥글린다."""
        P = [Vector(p) for p in pts]; out = [P[0]]
        for a, b, c in zip(P, P[1:], P[2:]):
            u, w = (a - b), (c - b); ang = u.angle(w); t = min(R / math.tan(ang / 2), u.length * .49, w.length * .49); r = t * math.tan(ang / 2)
            if ang > 3.10: out.append(b); continue
            u.normalize(); w.normalize(); o = b + (u + w).normalized() * (r / math.sin(ang / 2)); p0, p1 = b + u * t - o, b + w * t - o; th = p0.angle(p1); ax = p0.cross(p1).normalized(); out += [o + Quaternion(ax, th * i / n) @ p0 for i in range(n + 1)]
        return out + [P[-1]]
    def pipe(s, pts, r, m="paint", R=None, n=None): s.tube(s.bend(pts, R or r * 2.6), r, n or (14 if r > .035 else 10 if r > .015 else 8), m)
    def flange(s, p, ax, r, m="steel", n=6, up=None):
        """마주 댄 플랜지 한 쌍: 원판 둘, 개스킷, 관통 볼트."""
        ax = Vector(ax).normalized(); p = Vector(p); t = .012 if r > .035 else .008; Rf = r + .036 if r > .035 else r + .020
        for sg in (-1, 1): s.lathe(p + ax * sg * .0015, ax * sg, [(Rf - .002, 0), (Rf, .002), (Rf, t - .002), (Rf - .003, t), (r + .008, t + .001), (r + .002, t + .014)], 20, m, (0, 0), up)
        s.lathe(p - ax * .0016, ax, [(Rf - .004, 0), (Rf - .004, .0032)], 16, "black", (0, 0)); u = ax.orthogonal().normalized(); w = ax.cross(u); b = .0065 if r > .035 else .0042
        for i in range(n):
            a = 2 * math.pi * (i + .5) / n; q = p + (u * math.cos(a) + w * math.sin(a)) * (Rf - b * 1.6)
            s.cyl(q - ax * (t + .007 + b), q + ax * (t + .007 + b), b * .55, 6, "steel"); [s.lathe(q + ax * sg * t, ax * sg, [(b, 0), (b, b * .9), (b * .8, b * 1.1)], 6, "steel") for sg in (-1, 1)]
    def ring(s, p, ax, r, foot=None, m="dark"):
        """관 고리(두 쪽 물림)와 벽 받침. foot = 벽에 닿는 점."""
        ax = Vector(ax).normalized(); p = Vector(p); w = .016 if r > .03 else .011; t = .004; s.lathe(p - ax * w / 2, ax, [(r + .0005, 0), (r + t, 0), (r + t, w), (r + .0005, w)], 16, m, (0, 0))
        d = (Vector(foot) - p) if foot is not None else -ax.orthogonal(); L = d.length; d.normalize(); e = ax.cross(d).normalized(); R3 = Matrix((e, ax, d)).transposed()
        for sg in (-1, 1): s.box(p + e * sg * (r + .010), (.016, w, .010), m, .0012, R3); s.lathe(p + e * sg * (r + .011) - d * .005, -d, [(.0045, 0), (.0045, .004)], 6, "steel")
        if foot is not None and L > r + .012: s.box(p + d * (r + L) / 2, (.022, w + .006, L - r), m, .0015, R3); s.box(Vector(foot) - d * .003, (.07, w + .020, .006), m, .0015, R3); [s.lathe(Vector(foot) - d * .006 + e * sg * .025, -d, [(.0055, 0), (.0055, .005)], 6, "steel") for sg in (-1, 1)]
    def wall_ring(s, p, ax, r, m="dark"):
        """벽을 지나는 자리의 막음 판(그로밋)."""
        s.lathe(Vector(p), ax, [(r + .030, 0), (r + .030, .005), (r + .028, .007), (r + .010, .007), (r + .008, .014), (r, .014)], 18, m, (0, 0)); ax = Vector(ax).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u); [s.lathe(Vector(p) + ax * .007 + (u * math.cos(a) + w * math.sin(a)) * (r + .020), ax, [(.004, 0), (.004, .003)], 6, "steel") for a in (.5, 2.07, 3.64, 5.21)]
    def gland(s, p, ax, r, m="brass"):
        """전선이 함에 들어가는 조임 너트. ax = 함에서 나오는 쪽."""
        s.lathe(p, ax, [(r + .007, 0), (r + .007, .007)], 6, m, (0, 1)); s.lathe(Vector(p) + Vector(ax).normalized() * .007, ax, [(r + .004, 0), (r + .005, .003), (r + .005, .013), (r + .0015, .019)], 6, m, (0, 1))
    def cable(s, pts, r=.006, m="black", sag=.01, n=5, jit=.0, steps=3):
        """받침점을 차례로 지나며 사이가 조금 처지는 전선."""
        P = [Vector(p) for p in pts]; Q = []
        for i, (a, b) in enumerate(zip(P, P[1:])):
            p0, p3 = P[max(i - 1, 0)], P[min(i + 2, len(P) - 1)]; g = sag * s.r.uniform(.5, 1.4) * min(1, (b - a).length / .3); j = V(s.r.uniform(-1, 1), s.r.uniform(-1, 1), s.r.uniform(-.4, .4)) * jit; hz = 1 - abs((b - a).normalized().z)
            for k in range(steps): t = k / steps; q = .5 * (2 * a + (b - p0) * t + (2 * p0 - 5 * a + 4 * b - p3) * t * t + (3 * a - p0 - 3 * b + p3) * t ** 3); q = q + (V(0, 0, -g * hz) + j) * 4 * t * (1 - t); Q.append(q)
        s.tube(Q + [P[-1]], r, n, m)
    def bundle(s, pts, side, out, specs, sag=.012, ends=True, tie=True, saddle=True):
        """나란한 전선 여러 가닥을 안장쇠로 고정한 묶음. pts = 고정 자리(벽 면), side = 가닥이 늘어서는 쪽, out = 벽에서 나오는 쪽, specs = [(반지름, 재질)…]"""
        side, out = Vector(side).normalized(), Vector(out).normalized(); W = sum(2 * r + .002 for r, _ in specs); at_ = -W / 2; mx = max(r for r, _ in specs)
        for r, m in specs: c = at_ + r + .001; at_ += 2 * r + .002; s.cable([Vector(p) + side * c + out * (r + .003) for p in pts], r, m, sag, 6, .0025)
        if saddle:
            for i, p in enumerate(pts):
                if not ends and i in (0, len(pts) - 1): continue
                p = Vector(p); t = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized(); t = (t - out * t.dot(out)).normalized(); e = out.cross(t); R3 = Matrix((e, t, out)).transposed(); h = 2 * mx + .004
                s.box(p + out * (h + .001), (W + .010, .014, .0025), "steel", .0008, R3); [(s.box(p + e * sg * (W / 2 + .004) + out * h / 2, (.0025, .014, h), "steel", 0, R3), s.box(p + e * sg * (W / 2 + .013) + out * .0015, (.018, .014, .003), "steel", .0008, R3), s.lathe(p + e * sg * (W / 2 + .014) + out * .003, out, [(.0045, 0), (.0045, .0035)], 6, "steel")) for sg in (-1, 1)]


# =====================================================================  함교
@contextmanager
def module(b, x0, x1, y0, y1, title=None, m="dark", t=.0025, screws=True):
    b.plate(x0, x1, y0, y1, t, m, screws=screws, gap=ATL["size"]["h." + title][0] / 2 + .012 if title else 0)
    with b.at(Matrix.Translation((0, 0, t))):
        if title: b.title("h." + title, x0 + .016, x1 - .016, y1 - .012)
        yield
def lin(a, c, n): return [a + (c - a) * i / max(1, n - 1) for i in range(n)]
def toggles(b, xs, y, names, k=1.0, ups=None, onoff=True):
    for i, (x, t) in enumerate(zip(xs, names)):
        b.toggle(x, y, None if ups is None else ups[i], k=k); b.text("t." + t, x, y - .0165 if getattr(b, "under", False) else y + .0215)
        if onoff and not getattr(b, "under", False): b.text("n.OFF", x, y - .0185, k=.8)


def helm():
    """함교 조작반. 폭 2.2m, 원점 = 바닥 가운데(옛 helm과 같다), 조종사는 -Y 쪽에 선다. 왼쪽 반 = 비상 정착, 오른쪽 안 = 이륙 준비, 오른쪽 밖 = 외부 점검(단추 상자 자리와 같다)."""
    b = B(11); b.under = True; W = 1.07
    b.prism([(-.30, 0), (.35, 0), (.35, 1.06), (.149, 1.097), (-.012, .843), (-.42, .740), (-.42, .668), (-.30, .585)], -W, W, "dark", True, ["dark", None, None, "dark", "dark", "paint", "paint", "dark"])
    for sg in (-1, 1):                                                                       # 옆 볼판: 두꺼운 주물
        x0, x1 = sorted((sg * W, sg * (W + .030))); b.prism([(-.315, 0), (.36, 0), (.36, 1.085), (.145, 1.128), (.120, 1.105), (-.030, .868), (-.438, .762), (-.438, .650), (-.315, .565)], x0, x1, "paint")
        with b.at(frame((sg * (W + .030), 0, 0), (0, sg, 0), Z_)): [b.hexbolt(sg * y, z, 0, .008) for y, z in ((-.28, .06), (.32, .06), (.32, 1.03), (.32, .55), (-.28, .5), (-.38, .70), (.10, 1.05))]; b.plate(*sorted((sg * -.20, sg * .26)), .12, .48, .004, "paint2"); b.plate(*sorted((sg * -.10, sg * .28)), .56, .80, .004, "paint2")
    b.tube([(-W, -.424, .704), (W, -.424, .704)], .024, 12, "black"); [b.box((x, -.424, .704), (.012, .056, .056), "steel", .002) for x in lin(-.9, .9, 5)]   # 손을 얹는 완충대와 죔쇠
    # 차양: 조작면 위로 나온 덮개. 밑면에 조명 띠
    b.prism([(.070, 1.106), (.150, 1.092), (.37, 1.058), (.37, 1.095), (.155, 1.140), (.078, 1.130)], -W - .035, W + .035, "black"); b.tube([(-W - .035, .074, 1.118), (W + .035, .074, 1.118)], .0135, 10, "black")
    for x in lin(-.88, .88, 6): b.box((x, .112, 1.0955), (.27, .020, .010), "steel", .002); b.decal("glow.foot", (x, .112, 1.0898), .24, .012, X_, V(0, -1, 0))
    for x in lin(-.98, .98, 9): b.lathe((x, .22, 1.126), (0, .19, .98), [(.006, 0), (.005, .003)], 8, "steel")

    # ----- 세운 계기판(높이 0.30)
    with b.at(frame((0, -.012, .843), X_, (0, .161, .254))):
        with module(b, -1.065, -.835, .004, .296, "추진"):
            for j in range(3):
                for i in range(3): b.gauge(-1.022 + i * .072, .044 + j * .0765, ("d.회전", "d.온도", "d.압력")[j], .058, f=((0, 0, 0), (.21, .27, .93), (0, .05, 0))[j][i])   # 주 추진기 출력 없음: 회전 0, 3번만 과열
        for x, tile, k in ((-.60, 0, 1), (.60, 1, 1)):
            with module(b, x - .230, x + .230, .004, .296): b.screen(x, .1585, .385, .218, tile, "Screen", keys=9, crop=.24)
        with module(b, -.365, -.130, .004, .296, "연료"):
            for j in range(3):
                for i in range(3): b.gauge(-.319 + i * .072, .044 + j * .0765, ("d.유량", "d.압력", "d.온도")[(i + j) % 3], .058, f=((0, .63, .30), (.57, .34, 0), (.26, .05, .13))[j][i])
        with module(b, -.125, .125, .004, .296, "경보"):
            b.annun(0, .222, ["추진 1", "추진 2", "추진 3", "추진 4", "동력로", "주전원", "보조", "냉각", "연료", "선체", "기압", "산소", "에어록", "화재", "다리", "통신", "항법", "화물문", "제빙", "시험"], 5, k=1.12)
            b.screen(-.040, .098, .098, .062, "s.att", keys=0); b.push(.072, .134, .026, .016, "red", up=.008); b.text("t.확인", .072, .1505); b.push(.072, .098, .026, .016, "hazard", up=.008); b.text("t.시험", .072, .1145); b.knob(.072, .060, .009); b.text("t.밝기", .072, .080)
            for i, x in enumerate(lin(-.095, .095, 8)): b.lamp(x, .026, ("w", "w", "r", "w", "a", "off", "off", "w")[i], .0036)
        with module(b, .130, .365, .004, .296, "전력"):
            for j in range(3):
                for i in range(3): b.gauge(.175 + i * .072, .044 + j * .0765, ("d.전압", "d.전압", "d.온도")[(i * 2 + j) % 3], .058, f=((0, .36, .65), (.60, 0, .39), (.45, .70, .30))[j][i])
        with module(b, .835, 1.065, .004, .296, "통신"):
            b.screen(.905, .226, .098, .062, "s.radio"); b.keypad(.898, .112, .0195); b.knob(1.015, .232, .013); b.text("t.음량", 1.015, .260); b.knob(1.015, .176, .013); b.text("t.주파수", 1.015, .204); b.rotary(1.015, .110); b.text("t.모드", 1.015, .138); b.slider(.968, .102, .07)
            [(b.push(x, .040, .017, .012), b.text("t." + t, x, .0535)) for x, t in zip(lin(.862, 1.030, 6), "송신 수신 호출 내선 무전 기록".split())]; [b.lamp(x, .020, c, .0034) for x, c in zip(lin(.862, 1.030, 6), "w off a off off w".split())]
    # ----- 눕힌 조작대(깊이 0.42)
    with b.at(frame((0, -.42, .740), X_, (0, .408, .103))):
        with module(b, -1.065, -.700, .014, .205, "비상", "dark"):
            b.guard(-1.020, .130); b.text("g.비상 정착", -.995, .087, k=1.0); b.guard(-.965, .130); b.push(-.985, .050, .040, .024, "red", up=.012); b.text("t.가동", -.985, .0715)
            [(b.guard(x, .130), b.text("g." + t, x, .087, k=.62)) for x, t in ((-.900, "연료 차단"), (-.835, "소화 1"), (-.770, "소화 2"))]; [b.lamp(x, .168, c, .0042) for x, c in ((-1.02, "off"), (-.965, "a"), (-.90, "r"), (-.835, "w"), (-.77, "w"))]; toggles(b, lin(-.905, -.735, 4), .045, "잠금 개방 자동 수동".split())
        with module(b, -1.065, -.700, .209, .412, "생명 유지"):
            for j, L in enumerate(("환기 난방 순환 배출 산소 습도 예열 냉각".split(), "펌프1 펌프2 제빙 조명 접지 균형 시험 재설정".split())): toggles(b, lin(-1.035, -.730, 8), .352 - j * .062, L)
            [(b.knob(x, .236, .0105), b.text("t." + t, x, .262)) for x, t in zip(lin(-1.03, -.735, 6), "온도 유량 감도 밝기 대비 음량".split())]
        with module(b, -.696, -.365, .209, .412, "외부 등"):
            b.line(-.67, .331, -.39, .331, w=.0014); [b.line(x, .331, x, .342, w=.0014) for x in lin(-.665, -.395, 7)]; toggles(b, lin(-.665, -.395, 7), .362, "항법등 착륙등 계기등 실내등 선외등 와이퍼 제빙".split(), onoff=False)
            for j in range(2): [(b.push(x, .300 - j * .040, .018), b.text("t." + t, x, .3165 - j * .040), b.lamp(x + .0155, .300 - j * .040, "w" if (i * 3 + j) % 4 == 0 else "off", .0024)) for i, (x, t) in enumerate(zip(lin(-.662, -.400, 7), ("자동 수동 켬 끔 확인 정지 가동" if j == 0 else "기록 호출 시험 잠금 개방 순환 배출").split()))]
            [b.line(x, .232, x, .240, w=.0012) for x in lin(-.662, -.400, 7)]; b.line(-.662, .232, -.400, .232, w=.0012)
        with module(b, -.696, -.365, .014, .205, "항법"):
            b.screen(-.612, .116, .118, .100, 7, "Screen", crop=.0); [(b.rotary(x, .140), b.text("t." + t, x, .170)) for x, t in ((-.505, "방위"), (-.450, "고도"), (-.395, "자세"))]; toggles(b, lin(-.515, -.390, 5), .072, "항전1 항전2 균형 자동 수동".split()); [b.push(x, .032, .013) for x in lin(-.655, -.570, 5)]
        # 가운데: 추력 손잡이 넷. 둥근 덮개의 홈을 따라 앞뒤로 민다
        with module(b, -.361, -.205, .014, .412, None):
            [(b.knob(x, y, .012), b.text("t." + t, x, y + .030)) for (x, y), t in zip(((-.322, .345), (-.245, .345), (-.322, .275), (-.245, .275)), "균형 감도 고도 방위".split())]; [b.breaker(x, y, (i * 5 + j) % 11 == 0, ("n.5", "n.10", "n.2")[(i + j) % 3]) for i, x in enumerate(lin(-.335, -.231, 6)) for j, y in enumerate(lin(.045, .205, 7))]; b.text("n.CB-1", -.283, .232, k=1.5)
        b.plate(-.201, .201, .014, .412, .0025, "dark"); q = .19; cy = .215; Rq = .22
        arc = [(cy + math.sin(a) * Rq, -.115 + math.cos(a) * Rq) for a in lin(-.95, .95, 11)]
        with b.at(Matrix.Identity(4)):
            prof = [(y, z) for y, z in arc[::-1] if z > .001]; prof = [(prof[0][0], 0)] + prof + [(prof[-1][0], 0)]; prof = [(y, z) for y, z in prof]
            lev = lin(-.111, .111, 4); edges = [-.150] + [e for x in lev for e in (x - .0045, x + .0045)] + [.150]
            for x0, x1 in zip(edges[::2], edges[1::2]): b.prism(prof[1:-1] + [(prof[-1][0], -.01), (prof[0][0], -.01)], x0, x1, "paint2")
            b.prism([(cy + (y - cy) * .95, z - .012) for y, z in prof[1:-1]] + [(cy - .15, -.01), (cy + .15, -.01)], -.149, .149, "black")
            for sg in (-1, 1): b.prism([(cy + (y - cy) * 1.06, z + .010) for y, z in prof[1:-1]] + [(prof[-1][0] - .012, -.004), (prof[0][0] + .012, -.004)], *sorted((sg * .150, sg * .162)), "paint")
            for i, x in enumerate(lev):
                a = (-.42, -.42, .30, -.42)[i]; d = V(0, math.sin(a), math.cos(a)); o = V(x, cy, -.115); b.box(o + d * (Rq + .030), (.006, .016, .085), "steel", .001, Matrix.Rotation(-a, 3, "X")); p = o + d * (Rq + .078); b.cyl(p - X_ * .021, p + X_ * .021, .0125, 14, ("key", "key", "red", "key")[i], .003); b.cyl(p + X_ * .0205, p + X_ * .024, .005, 8, "steel")
                an = -.80; e = V(0, math.sin(an), math.cos(an)); b.decal("t.추력%d" % (i + 1), o + e * (Rq + .0008), None, None, X_, V(0, e.z, -e.y), k=1.1)
                for k in range(9): an = -.58 + k * .145; e = V(0, math.sin(an), math.cos(an)); c = o + e * (Rq + .0007) + X_ * .012; b.decal("n.MAX", c, None, None, X_, V(0, e.z, -e.y), k=.7) if k == 8 else b.box(c, (.010 if k % 2 else .015, .0012, .0006), "key", 0, Matrix.Rotation(-an, 3, "X"), skip="z")
        [(b.toggle(x, .030, True), b.lamp(x + .014, .030, "off", .0026)) for x in lin(-.16, .16, 5)]
        with module(b, .205, .361, .014, .412, "착륙 장치"):
            b.guard(.283, .335); b.text("g.이륙 준비", .283, .292); [b.lamp(x, y, c, .006) for x, y, c in ((.258, .262, "off"), (.308, .262, "off"), (.258, .238, "off"), (.308, .238, "a"))]
            b.box((.283, .150, .001), (.020, .110, .002), "black", skip="z"); b.box((.283, .115, .030), (.008, .012, .060), "steel", .001, Matrix.Rotation(.35, 3, "X")); b.lathe((.270, .094, .066), X_, [(.020, 0), (.022, .004), (.022, .022), (.020, .026)], 18, "key", (1, 1)); b.text("t.잠금", .322, .200); b.text("t.개방", .322, .105); toggles(b, (.235, .331), .048, ("예열", "점화"))
        with module(b, .365, .696, .209, .412, "전력"):
            b.screen(.440, .305, .098, .066, "s.power"); L = lin(.525, .670, 4); b.line(L[0], .372, L[3], .372, w=.0016); [(b.line(x, .300, x, .372, w=.0016), b.guard(x, .336, "hazard" if i else "red", open_=i == 1)) for i, x in enumerate(L)]; [b.text("t." + t, x, .302, .0006) for x, t in zip(L, "주전원 보조 축전지 접지".split())]; toggles(b, lin(.390, .670, 7), .246, "펌프1 펌프2 환기 난방 항전1 항전2 조명".split())
        with module(b, .365, .696, .014, .205, "배터리"):
            for j in range(2): b.gauge(.408 + j * .070, .135, ("d.전압", "d.온도")[j], .056, f=(.67, .43)[j])
            [(b.rotary(x, .140), b.text("t." + t, x, .170)) for x, t in ((.560, "전압"), (.612, "전류"), (.664, "모드"))]; toggles(b, lin(.390, .670, 7), .060, "가동 정지 예열 순환 자동 수동 시험".split())
        with module(b, .700, 1.065, .209, .412, "전력"):
            for j in range(4): [b.breaker(x, .368 - j * .040, (i * 7 + j * 3) % 17 == 0, ("n.5", "n.10", "n.5", "n.2")[(i + j) % 4]) for i, x in enumerate(lin(.725, 1.040, 15))]; b.line(.72, .348 - j * .040, 1.045, .348 - j * .040)
        with module(b, .700, 1.065, .014, .205, "비상"):
            b.guard(1.020, .130); b.text("g.외부 점검", .995, .087); b.guard(.965, .130, "hazard"); b.push(.985, .050, .040, .024, "hazard", up=.012); b.text("t.시험", .985, .0715); b.gauge(.752, .130, "d.산소", .060, f=.52); b.gauge(.826, .130, "d.압력", .060, f=.10); b.rotary(.905, .135); b.text("t.차단", .905, .166); toggles(b, lin(.735, .905, 5), .045, "잠금 개방 자동 수동 확인".split())
    # 조종 손잡이 둘: 주름 고무 밑동, 손에 쥐는 자루
    for sg in (-1, 1):
        with b.at(Matrix.Translation((sg * .76, -.505, .690))):
            b.box((0, .045, -.030), (.13, .150, .075), "paint", .008); b.box((0, .06, -.085), (.08, .11, .045), "dark", .004); [b.hexbolt(sx * .052, y, .0075, .0045) for sx in (-1, 1) for y in (-.018, .105)]
            for k in range(5): r = .036 - k * .0052; b.lathe((0, .03, .006 + k * .011), Z_, [(r - .004, 0), (r, .004), (r, .007), (r - .004, .011)], 16, "black", (0, 0))
            d = V(0, .12, 1).normalized(); o = V(0, .032, .055); b.cyl(o, o + d * .045, .008, 10, "steel"); q = o + d * .040; b.lathe(q, d, [(.014, 0), (.021, .006), (.0185, .022), (.0175, .045), (.0195, .070), (.021, .092), (.0245, .104), (.0235, .122), (.016, .132)], 14, "black"); b.lathe(q, d, [(.024, .003), (.026, .006), (.024, .010)], 16, "steel", (0, 0))
            t = q + d * .1325; b.lathe(t + X_ * -.007, d, [(.0052, 0), (.0052, .005)], 10, "red"); b.lathe(t + X_ * .008, d, [(.0045, 0), (.0062, .006), (.0055, .008)], 8, "steel"); b.box(q + d * .085 + V(0, .022, 0), (.010, .012, .026), "hazard", .002)
    # ----- 앞면(무릎 쪽): 점검 덮개, 환기구, 배선
    with b.at(frame((0, -.302, 0), X_, Z_)):
        for i, (x0, x1) in enumerate(((-1.05, -.56), (-.53, -.17), (.17, .53), (.56, 1.05))):
            b.plate(x0, x1, .10, .555, .005, "paint2", .003); n = 9
            if i in (0, 3): vents(b, x0 + .06, x1 - .06, .34, .49, n); b.decal("warn.volt", ((x0 + x1) / 2, .20, .0056))
            else: latch(b, x1 - .05, .33, .005); [b.cyl((x0 + .004, z - .03, .006), (x0 + .004, z + .03, .006), .006, 8, "steel") for z in (.17, .48)]; b.decal("w.W-204" if i == 1 else "w.W-117", ((x0 + x1) / 2, .51, .0056), k=1.6)
        b.box((0, .33, .004), (.30, .46, .008), "dark", .002, skip="z")
    fr = [(-.12, "cgrey"), (-.085, "black"), (-.055, "black"), (-.02, "cred"), (.012, "black"), (.045, "cgrey"), (.08, "black"), (.115, "cblue")]
    for x, m in fr: r = .0095 if m == "black" else .008; b.cable([(x, -.330, .52), (x * 1.02, -.336, .42), (x * .95, -.330, .22), (x, -.334, .07), (x, -.332, .0)], r, m, 0, 8, .004); b.gland((x, -.311, .535), (0, -.5, -1), r)
    b.box((0, -.332, .30), (.29, .003, .018), "steel", .001); b.box((0, -.332, .14), (.29, .003, .018), "steel", .001); [b.box((sg * .142, -.322, z), (.004, .024, .018), "steel") for sg in (-1, 1) for z in (.30, .14)]; b.box((0, -.332, .006), (.31, .062, .012), "dark", .003)
    return b


def vents(b, x0, x1, y0, y1, n):
    """환기 살(판 좌표)."""
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, .0056), (x1 - x0, y1 - y0, .001), "black", skip="z"); [b.box(((x0 + x1) / 2, y0 + (y1 - y0) * (i + .5) / n, .0085), (x1 - x0, (y1 - y0) / n * .62, .0022), "dark", 0, Matrix.Rotation(-.55, 3, "X")) for i in range(n)]
    for a in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)): b.box(((a[0] + a[2]) / 2, (a[1] + a[3]) / 2, .0085), (abs(a[2] - a[0]) + .012, abs(a[3] - a[1]) + .012, .007), "paint", .0015, skip="z")
def latch(b, x, y, z=0):
    b.box((x, y, z + .002), (.034, .060, .004), "steel", .001, skip="z"); b.box((x, y, z + .0045), (.022, .044, .001), "black", skip="z"); b.box((x, y + .004, z + .0085), (.015, .038, .005), "steel", .0015, Matrix.Rotation(-.14, 3, "X"))


OV = ((0, 20.52, 20.62), (0, -.92, .18))                                                    # 머리 위 조작반: 앞쪽 아래 모서리와 위 방향
def overhead():
    """함교 머리 위 조작반(배 좌표). 앞유리 위에서 뒤로 0.94m. 조작대 위라 사람이 지나지 않는다."""
    b = B(21); W = .63; o, v = OV; y0, z0 = o[1], o[2]; y1, z1 = y0 - .92, z0 + .18
    b.prism([(y1 - .02, z1 + .008), (y0 + .03, z0 - .002), (y0 + .06, z0 + .05), (y0 + .06, 20.98), (y1 - .06, 20.98), (y1 - .06, z1 + .04)], -W, W, "paint", True, ["dark", "paint", "paint", "paint", "paint", "paint"])
    b.tube([(-W, y0 + .028, z0 + .010), (W, y0 + .028, z0 + .010)], .022, 10, "black"); b.tube([(-W, y1 - .04, z1 + .016), (W, y1 - .04, z1 + .016)], .022, 10, "black")
    with b.at(frame(o, X_, v)):
        def lights(x0, x1, y0, y1, title, names, n, seed=0):
            with module(b, x0, x1, y0, y1, title):
                rows = -(-len(names) // n); xs = lin(x0 + .035, x1 - .035, n)
                for j in range(rows): toggles(b, xs, y1 - .050 - j * .062, names[j * n:(j + 1) * n])
        # 앞줄(가장 가까운 줄): 등 스위치와 와이퍼
        lights(-.62, -.21, .035, .185, "외부 등", "항법등 착륙등 선외등 제빙 와이퍼 시험 켬 끔 자동 수동 예열 난방".split(), 6); lights(-.205, .205, .035, .185, "실내 등", "실내등 계기등 조명 켬 끔 자동 환기 호출 내선 무전 시험 확인".split(), 6)
        with module(b, .21, .62, .035, .185, "비상"):
            [(b.guard(x, .115, m, open_=k), b.text(t, x, .066, k=kk)) for x, m, t, kk, k in ((.250, "red", "g.소화 1", .75, 0), (.310, "red", "g.소화 2", .75, 0), (.370, "red", "g.연료 차단", .68, 0), (.435, "hazard", "t.차단", 1, 0), (.495, "hazard", "t.접지", 1, 1))]; b.push(.568, .110, .044, .026, "red", up=.011); b.text("t.가동", .568, .133)
        # 가운데 줄: 전력 계통 그림(줄로 이은 스위치)
        with module(b, -.205, .205, .190, .520, "전력"):
            Lx = lin(-.150, .150, 4); b.line(-.150, .455, .150, .455, w=.0018); b.line(-.150, .335, .150, .335, w=.0018); b.line(-.100, .255, .100, .255, w=.0018)
            for i, x in enumerate(Lx): b.line(x, .335, x, .455, w=.0018); b.push(x, .425, .019, key=None, m="plast"); b.lamp(x + .021, .425, ("r", "a", "w", "w")[i], .003); b.toggle(x, .385, i > 1); b.text("t." + ("주전원", "보조", "축전지", "접지")[i], x, .4025)
            for i, x in enumerate((-.100, 0, .100)): b.line(x, .255, x, .335, w=.0018); b.rotary(x, .300); b.text("t." + ("전압", "전류", "모드")[i], x, .272, .0007)
            [b.push(x, .235, .017) for x in lin(-.160, .160, 8)]; [b.lamp(x, .212, "w" if i % 3 else "a", .003) for i, x in enumerate(lin(-.160, .160, 8))]
        for sg, t, names in ((-1, "연료", "펌프1 펌프2 유량 균형 개방 잠금 자동 수동".split()), (1, "생명 유지", "산소 환기 난방 습도 순환 배출 자동 수동".split())):
            x0, x1 = sorted((sg * .62, sg * .21))
            with module(b, x0, x1, .190, .345, t): c = (x0 + x1) / 2; [(b.gauge(c + (i - 1.5) * .092, .275, k, .066, f=((.05, 0, .28, .66), (.61, .37, .23, .53))[sg > 0][i]), b.lamp(c + (i - 1.5) * .092, .216, "w", .003)) for i, k in enumerate(("d.압력", "d.유량", "d.온도", "d.산소" if sg > 0 else "d.압력"))]
            with module(b, x0, x1, .350, .520): toggles(b, lin(x0 + .035, x1 - .035, 8), .470, names); [(b.push(x, .420, .020), b.lamp(x, .398, "w" if (i * 5 + sg) % 3 == 0 else "off", .0026)) for i, x in enumerate(lin(x0 + .035, x1 - .035, 8))]; [b.knob(x, .374, .009) for x in lin(x0 + .06, x1 - .06, 5)]
        # 뒷줄: 차단기 판. 15mm가 아니라 손가락이 들어가는 24mm 간격
        for x0, x1, t in ((-.62, -.005, "n.CB-2"), (.005, .62, "n.CB-3")):
            with module(b, x0, x1, .525, .905): 
                b.text(t, (x0 + x1) / 2, .890, k=2.0)
                for j in range(8): y = .858 - j * .041; [b.breaker(x + (i // 4 - 1.5) * .022, y, (i * 7 + j * 13) % 41 == 0, ("n.5", "n.10", "n.2", "n.5", "n.1")[(i * 3 + j) % 5]) for i, x in enumerate(lin(x0 + .065, x1 - .065, 16))]; b.line(x0 + .020, y - .020, x1 - .020, y - .020)
    for sg in (-1, 1):                                                                       # 옆면: 손잡이와 연결기
        with b.at(frame((sg * W, 20.10, 20.86), (0, sg, 0), Z_)):
            b.plate(-.30, .30, -.055, .075, .003, "paint2"); b.tube(B.bend([(-.12, 0, .003), (-.12, 0, .05), (.12, 0, .05), (.12, 0, .003)], .02), .010, 10, "steel"); [b.lathe((x, 0, .003), Z_, [(.022, 0), (.022, .006)], 12, "steel") for x in (-.12, .12)]
    return b


# =====================================================================  공용 조각(벽 좌표: x 오른쪽, y 위, z 벽에서 나오는 쪽. 원점 = 벽에 닿는 가운데)
def p_cage():
    """철망 작업등 0.14×0.24m."""
    b = B(31); b.box((0, 0, .004), (.13, .25, .008), "paint", .003, skip="z"); b.box((0, 0, .026), (.105, .205, .036), "paint", .010, skip="z"); [b.hexbolt(0, sy * .113, .008, .005) for sy in (-1, 1)]
    pr = lambda k, z: [(math.copysign(abs(math.cos(a)) ** .6, math.cos(a)) * .042 * k, math.copysign(abs(math.sin(a)) ** .6, math.sin(a)) * .088 * k, z) for a in lin(0, 2 * math.pi, 17)[:-1]]
    b.rings([pr(1.08, .044), pr(1.08, .050), pr(1, .050)], "steel", (0, 0)); b.rings([pr(.98, .046), pr(.95, .072), pr(.72, .084)], "glass", (0, 0)); b.decal("glow.white", (0, 0, .0842), .062, .134)
    for sg in (-1, 1): b.decal("glow.white", (sg * .0405, 0, .062), .150, .022, Y_, (sg * .25, 0, 1)) if sg > 0 else b.decal("glow.white", (sg * .0405, 0, .062), .150, .022, -Y_, (sg * .25, 0, 1))
    for y in (-.052, 0, .052): b.tube(B.bend([(-.052, y, .040), (-.052, y, .098), (.052, y, .098), (.052, y, .040)], .022, 4), .0032, 6, "steel")
    for x in (-.022, .022): b.tube(B.bend([(x, -.104, .040), (x, -.104, .102), (x, .104, .102), (x, .104, .040)], .030, 4), .0032, 6, "steel")
    b.gland((0, .100, .026), Y_, .009, "steel"); return b
def p_foot():
    """발밑 안내등 0.22×0.07m: 아래로 비추는 갓."""
    b = B(32); b.box((0, 0, .004), (.23, .078, .008), "dark", .002, skip="z"); b.prism([(-.012, .008), (.030, .008), (.030, .012), (.012, .040), (.004, .040)], -.095, .095, "paint2"); 
    with b.at(Matrix(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))): b.decal("glow.foot", (0, -.018, .0086), .18, .020)
    [b.screw(sx * .104, 0, .008, .004) for sx in (-1, 1)]; return b
def p_jbox(w=.18, h=.14, d=.075, key="w.W-117"):
    """접속함: 뚜껑 나사 여섯, 옆 조임 너트는 배선 쪽에서 단다."""
    b = B(33); b.box((0, 0, d / 2), (w, h, d), "paint", .006, skip="z"); b.box((0, 0, d + .003), (w + .006, h + .006, .010), "paint", .003); [b.hexbolt(x * (w / 2 - .012), y * (h / 2 - .012), d + .008, .0042) for x in (-1, 0, 1) for y in (-1, 1)]; [b.box((sx * (w / 2 + .012), 0, .003), (.028, .050, .006), "paint", .0015, skip="z") for sx in (-1, 1)]; [b.hexbolt(sx * (w / 2 + .015), 0, .006, .0045) for sx in (-1, 1)]; b.decal(key, (0, .004, d + .0086), k=1.2); return b
def p_dist():
    """분전함 0.50×0.72×0.17m: 창으로 차단기 줄이 보이고, 큰 회전 손잡이로 주전원을 끊는다."""
    b = B(34); w, h, d = .50, .72, .17; b.box((0, 0, d / 2), (w, h, d), "paint", .008, skip="z"); [b.box((sx * .17, sy * (h / 2 + .022), .004), (.06, .055, .008), "paint", .002) for sx in (-1, 1) for sy in (-1, 1)]; [b.hexbolt(sx * .17, sy * (h / 2 + .030), .008, .007) for sx in (-1, 1) for sy in (-1, 1)]
    z = d; b.box((0, 0, z + .007), (w - .03, h - .03, .016), "paint2", .004, skip="z"); [b.cyl((-w / 2 + .010, y - .035, z + .010), (-w / 2 + .010, y + .035, z + .010), .008, 10, "steel", .001) for y in (-.25, 0, .25)]; z += .015
    # 창: 안쪽에 차단기 두 줄
    b.box((0, .135, z + .001), (.40, .20, .002), "black", skip="z"); [b.box((0, .135 + sy * .105, z + .006), (.43, .020, .012), "steel", .002) for sy in (-1, 1)]; [b.box((sx * .205, .135, z + .006), (.020, .20, .012), "steel", .002) for sx in (-1, 1)]; [b.screw(sx * .205, .135 + sy * .105, z + .012, .0035) for sx in (-1, 0, 1) for sy in (-1, 1)]
    for j in range(2):
        b.box((0, .178 - j * .092, z + .0025), (.385, .062, .003), "key", .0008)
        for i in range(11): x = -.170 + i * .034; b.box((x, .178 - j * .092, z + .009), (.030, .056, .012), "plast", .0015); b.box((x, .178 - j * .092 + (.007 if (i * 5 + j) % 9 else -.007), z + .017), (.012, .014, .010), "red" if (i * 5 + j) % 9 == 0 else "key", .0015); b.decal(("n.15A", "n.30A")[i % 3 == 0], (x, .178 - j * .092 - .021, z + .0154), .018, .0075)
    b.lathe((.125, -.105, z), Z_, [(.052, 0), (.052, .006), (.048, .009)], 24, "hazard"); b.lathe((.125, -.105, z + .008), Z_, [(.030, 0), (.028, .020)], 18, "red"); b.box((.125, -.105, z + .034), (.024, .094, .020), "red", .004); b.text("t.켬", .125, -.041, z + .0006, 1.3); b.text("t.끔", .052, -.105, z + .0006, 1.3)
    b.decal("warn.volt", (-.105, -.155, z + .0006), k=1.15); [b.lamp(x, -.012, c, .006, z) for x, c in ((-.17, "w"), (-.13, "a"), (-.09, "off"))]; latch(b, w / 2 - .045, -.235, z - .002); b.box((0, -.285, z), (.30, .055, .001), "black", skip="z"); [b.box((0, -.305 + i * .010, z + .003), (.30, .007, .002), "paint2", 0, Matrix.Rotation(-.5, 3, "X")) for i in range(5)]; return b
def p_lockpanel():
    """에어록 상태판 0.28×0.40m."""
    b = B(35); b.box((0, 0, .022), (.30, .42, .044), "paint", .006, skip="z")
    with b.at(Matrix.Translation((0, 0, .044))):
        b.plate(-.135, .135, -.195, .195, .003, "dark")
        with b.at(Matrix.Translation((0, 0, .003))):
            b.screen(-.018, .118, .130, .082, "s.lock"); [b.lamp(.092, y, c, .0055) for y, c in ((.150, "w"), (.122, "off"), (.094, "r"))]; b.gauge(-.080, .008, "d.압력", .070, f=.10); b.gauge(.004, .008, "d.산소", .070, f=.53); b.rotary(.090, .010); b.text("t.모드", .090, .040)
            b.guard(-.090, -.095); b.text("t.개방", -.090, -.134); [(b.push(x, -.085, .022, up=.009), b.text("t." + t, x, -.062)) for x, t in ((-.025, "호출"), (.025, "확인"), (.075, "시험"))]; toggles(b, (-.025, .025, .075), -.140, ("환기", "배출", "수동"))
    b.gland((-.06, -.215, .022), -Y_, .0125, "steel"); return b
def p_pull():
    """비상 손잡이 0.20×0.26m: 줄무늬 테 안의 붉은 고리 손잡이."""
    b = B(36); b.box((0, 0, .004), (.21, .27, .008), "stripe", .002, skip="z"); b.box((0, 0, .009), (.155, .215, .004), "black", skip="z")
    for sx in (-1, 1): b.box((sx * .081, 0, .018), (.008, .226, .026), "paint", .002)
    for sy in (-1, 1): b.box((0, sy * .110, .018), (.170, .008, .026), "paint", .002)
    b.lathe((0, -.045, .010), Z_, [(.026, 0), (.024, .022), (.014, .026), (.014, .036)], 16, "steel"); b.tube(B.bend([(0, -.045, .040), (-.055, .010, .040), (-.055, .060, .040), (.055, .060, .040), (.055, .010, .040), (0, -.045, .040)], .022, 5), .0085, 10, "red"); b.decal("t.개방", (0, .088, .0116), k=2.0); return b
def p_phone():
    """벽 전화 0.16×0.28m: 송수화기와 꼬인 줄."""
    b = B(37); b.box((0, 0, .030), (.17, .28, .060), "paint2", .010, skip="z"); b.plate(-.070, .070, -.125, .125, .002, "dark", z=.060); b.keypad(.032, -.020, .0185, .062); b.lamp(.045, .075, "w", .004, .062); b.decal("t.내선", (.045, .100, .0626), k=1.3); b.decal("w.A-12", (.030, -.095, .0626)); x = -.035; [b.box((x, y, .072), (.040, .018, .024), "plast", .004) for y in (-.055, .055)]
    b.tube(B.bend([(x, -.085, .090), (x, -.075, .104), (x, .075, .104), (x, .085, .090)], .02, 4), .0125, 10, "black"); [b.lathe((x, y, .112), (0, 0, -1), [(.016, 0), (.024, .010), (.024, .026), (.020, .028)], 14, "black") for y in (-.082, .082)]
    P = [V(x + .010 * math.cos(t * 2.1), -.115 - .115 * math.sin(math.pi * t / 60) + .0 * t, .075 + .010 * math.sin(t * 2.1)) + V(.070 * t / 60, 0, 0) for t in range(0, 61)]; b.tube(P, .0022, 5, "black"); return b
def p_valve(r=.045):
    """관 축 = x인 게이트 밸브. 손바퀴는 +z 쪽."""
    b = B(38); L = .11; k = r / .045
    for sg in (-1, 1): b.flange((sg * L, 0, 0), X_, r, "steel", 8, Y_)
    b.lathe((-L + .012, 0, 0), X_, [(r + .004, 0), (r + .006, .030 * k), (r + .026 * k, .055 * k), (r + .030 * k, L - .012), (r + .026 * k, 2 * L - .024 - .055 * k), (r + .006, 2 * L - .024 - .030 * k), (r + .004, 2 * L - .024)], 18, "paint", (0, 0)); b.lathe((0, 0, r * .6), Z_, [(r * .82, 0), (r * .82, .055 * k), (r * 1.25, .056 * k), (r * 1.25, .068 * k), (r * 1.25, .072 * k), (r * 1.25, .084 * k), (r * .70, .086 * k), (r * .42, .125 * k), (r * .42, .145 * k)], 16, "paint")
    for i in range(6): a = i * math.pi / 3; b.lathe((r * 1.06 * math.cos(a), r * 1.06 * math.sin(a), r * .6 + .084 * k), Z_, [(.0062 * k, 0), (.0062 * k, .006 * k), (.004 * k, .009 * k)], 6, "steel")
    z = r * .6 + .145 * k; b.cyl((0, 0, z), (0, 0, z + .070 * k), .0085 * k, 10, "steel"); z += .045 * k; R = .085 * k; b.torus((0, 0, z), Z_, R, .0085 * k, 28, 8, "red"); b.lathe((0, 0, z - .010), Z_, [(.018 * k, 0), (.018 * k, .020)], 12, "red")
    for i in range(5): a = i * 2 * math.pi / 5; e = V(math.cos(a), math.sin(a), 0); b.tube([V(0, 0, z) + e * .012 * k, V(0, 0, z - .006) + e * R * .5, V(0, 0, z) + e * R], .0055 * k, 6, "red")
    return b
def p_dialpipe(f=.62):
    """관에 꽂는 압력계. 원점 = 관 겉면, 문자판은 +z, 관에서 +y로 선다."""
    b = B(39); b.cyl((0, 0, 0), (0, .035, 0), .007, 8, "brass"); b.lathe((0, .012, 0), Y_, [(.012, 0), (.012, .010)], 6, "brass"); b.box((0, .050, 0), (.020, .034, .020), "brass", .003); c = (0, .095, -.016); b.lathe(c, Z_, [(.034, 0), (.040, .004), (.040, .030), (.037, .034), (.034, .032), (.033, .026)], 24, "steel", (1, 0)); b.decal("d.압력", (0, .095, .0104), .064, .064)
    a = math.radians(225 - 270 * f); b.line(-.008 * math.cos(a), .095 - .008 * math.sin(a), .024 * math.cos(a), .095 + .024 * math.sin(a), .0125, .0018); b.lathe((0, .095, .011), Z_, [(.004, 0), (.003, .002)], 8, "plast"); return b
def p_ring():
    """바닥 고정 고리."""
    b = B(40); b.lathe((0, 0, 0), Z_, [(.062, 0), (.062, .004), (.056, .007), (.044, .007), (.042, .001)], 20, "steel", (0, 1), capm="black"); b.box((0, 0, .005), (.088, .012, .010), "steel", .002); b.torus((0, .021, .009), (0, .18, 1), .026, .0055, 18, 6, "steel"); [b.screw(.050 * math.cos(a), .050 * math.sin(a), .0068, .004) for a in (.785, 2.356, 3.927, 5.498)]; return b
def p_drain():
    """바닥 배수구 0.24m."""
    b = B(41); b.box((0, 0, .002), (.26, .26, .004), "steel", .001, skip="z"); b.box((0, 0, .0042), (.21, .21, .0008), "black", skip="z"); [b.box((x, 0, .006), (.007, .21, .005), "steel", .001) for x in lin(-.098, .098, 10)]; b.box((0, 0, .006), (.21, .010, .005), "steel", .001); [b.screw(sx * .118, sy * .118, .004, .005) for sx in (-1, 1) for sy in (-1, 1)]; return b
def p_hatch():
    """바닥 점검 뚜껑 0.60×0.60m, 접히는 손잡이 둘."""
    b = B(42); b.box((0, 0, .003), (.66, .66, .006), "dark", .002, skip="z"); b.box((0, 0, .007), (.585, .585, .006), "steel", .002, skip="z"); [b.hexbolt(sx * a, sy * c, .010, .0065) for sx in (-1, 1) for sy in (-1, 1) for a, c in ((.265, .265), (.265, .09), (.09, .265))]
    for x in lin(-.20, .20, 9):
        for j, y in enumerate(lin(-.20, .20, 9)): b.box((x, y, .0105), (.030, .006, .0022), "steel", .0008, Matrix.Rotation(.785 if (round(x * 20) + j) % 2 else -.785, 3, "Z"), skip="z") if abs(y) < .17 or abs(x) > .10 else None
    for sy in (-1, 1): b.box((0, sy * .19, .0104), (.13, .045, .001), "black", skip="z"); b.tube(B.bend([(-.05, sy * .18, .010), (-.05, sy * .195, .016), (.05, sy * .195, .016), (.05, sy * .18, .010)], .008, 3), .005, 8, "steel")
    b.decal("w.P-08", (.21, -.235, .0108), k=1.3); return b
def p_smoke():
    """천장 감지기(원점 = 천장, z 아래)."""
    b = B(43); b.lathe((0, 0, 0), Z_, [(.058, 0), (.058, .012), (.050, .016), (.048, .020), (.044, .020), (.044, .030), (.038, .040), (.020, .044)], 24, "key", capm="black"); [b.box((.044 * math.cos(a), .044 * math.sin(a), .025), (.003, .010, .009), "plast", 0, Matrix.Rotation(a, 3, "Z")) for a in lin(0, 5.89, 16)]; b.lamp(.050, 0, "r", .002, .010); return b
def p_socket():
    """전원 꽂이 둘, 뚜껑 달림 0.20×0.11m."""
    b = B(44); b.box((0, 0, .018), (.21, .115, .036), "paint2", .005, skip="z"); [b.hexbolt(sx * .093, sy * .045, .036, .004) for sx in (-1, 1) for sy in (-1, 1)]
    for x in (-.045, .045): b.lathe((x, -.004, .036), Z_, [(.032, 0), (.032, .010), (.028, .012)], 20, "plast"); b.box((x, .030, .046), (.026, .010, .010), "steel", .002); b.lathe((x, -.004, .048), Z_, [(.026, 0), (.026, .004), (.022, .006)], 16, "hazard" if x > 0 else "dark")
    b.decal("n.15A", (-.045, -.046, .0364), k=1.6); b.decal("n.30A", (.045, -.046, .0364), k=1.6); return b
def pad(b, M, w, l, t, grooves=(), side=.0, m="fabric", n=14, stitch=True):
    """누빔 쿠션. 바닥 가운데가 원점, 길이는 y, 두께는 +z. grooves = 박음질 골 자리(0~1). side = 양옆이 솟는 높이."""
    E_ = min(.16, t * .8 / l); vs = sorted({0, E_ * .12, E_ * .4, E_, 1 - E_, 1 - E_ * .4, 1 - E_ * .12, 1, *[g + d for g in grooves for d in (-.025, 0, .025)], *[(p + q) / 2 for p, q in zip((0, *grooves), (*grooves, 1))]}); R = []
    for v in vs:
        e = min(v, 1 - v); k = 1 if e >= E_ - 1e-6 else (.30 + .70 * math.sqrt(1 - (1 - e / E_) ** 2)); g = min((abs(v - q) for q in grooves), default=1); h = t * k * (.74 if g < .001 else .95 if g < .03 else 1.06 if E_ < v < 1 - E_ else 1); row = []
        for i in range(n):
            a = 2 * math.pi * (i + .5) / n; c, d = math.cos(a), math.sin(a); x = math.copysign(abs(c) ** .5, c) * w / 2 * (.86 + .14 * k); z = t * .42 + math.copysign(abs(d) ** .55, d) * (h - t * .42 if d > 0 else t * .42); row.append((x, (v - .5) * l, z + side * (abs(x) / (w / 2)) ** 5 * (d > 0)))
        R.append(row[::-1])
    with b.at(M):
        b.rings(R, m, (1, 1))
        if stitch:
            for g in grooves:
                for sg in (-1, 1): [b.line(x, (g - .5) * l + sg * .013, x + .008, (g - .5) * l + sg * .013, t * .955, .0014, "web") for x in np.arange(-w / 2 + .03, w / 2 - .03, .0135)]
def strap(b, P, side, w=.046, t=.0028, m="web"):
    """납작한 띠. P = 지나는 점, side = 폭 방향."""
    P = B.bend(P, .03, 2); R = []; side = Vector(side).normalized()
    for i, p in enumerate(P): d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); u = (side - d * side.dot(d)).normalized(); q = d.cross(u); R.append([p + u * w / 2 * a + q * t / 2 * c for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    b.rings(R, m, (1, 1), flat=True)
def p_seat():
    """조종석: 바닥 레일, 관 틀, 누빔 쿠션, 5점식 안전띠, 접는 팔걸이, 등 뒤 배선과 주머니. 앞 = -Y, 원점 = 바닥(옛 chair와 같다)."""
    b = B(45); rot = lambda a, ax="X": Matrix.Rotation(a, 4, ax)
    for sg in (-1, 1):                                                                       # 바닥 레일과 미끄럼 발
        x = sg * .19; b.box((x, 0, .006), (.060, .90, .012), "steel", .001, skip="z"); [b.box((x + q * .017, 0, .019), (.010, .90, .014), "steel", .001) for q in (-1, 1)]; [b.lathe((x, y, .0122), Z_, [(.006, 0), (.006, .001)], 8, "black") for y in lin(-.36, .36, 5)]; [b.hexbolt(x + q * .024, y, .012, .0045) for y in (-.43, .43) for q in (-1, 1)]
        for y in (-.17, .19): b.box((x, y, .036), (.052, .085, .034), "dark", .004)
        b.tube(B.bend([(x, -.17, .045), (x, -.20, .22), (x, -.19, .395)], .05, 3), .015, 8, "paint2"); b.tube(B.bend([(x, .19, .045), (x, .20, .395)], .05, 3), .015, 8, "paint2"); b.cyl((x, -.18, .075), (x, .195, .335), .011, 8, "paint2")
    for y, z in ((-.19, .20), (.195, .20)): b.cyl((-.19, y, z), (.19, y, z), .011, 8, "paint2")
    b.cyl((0, .02, .03), (0, .02, .25), .034, 14, "dark", .003); b.cyl((0, .02, .25), (0, .02, .40), .020, 12, "steel"); b.box((0, .02, .020), (.42, .09, .012), "dark", .002)
    b.cyl((-.14, -.255, .10), (.14, -.255, .10), .007, 8, "hazard"); [b.cyl((sg * .14, -.255, .10), (sg * .14, -.17, .055), .006, 8, "steel") for sg in (-1, 1)]    # 앞뒤 조절 막대
    b.box((0, 0, .415), (.50, .50, .030), "dark", .004); [b.box((sg * .252, 0, .440), (.012, .50, .085), "paint", .003) for sg in (-1, 1)]; b.box((0, .250, .440), (.50, .010, .085), "paint", .003); [b.lathe((sg * .258, y, .455), (sg, 0, 0), [(.006, 0), (.005, .004)], 6, "steel") for sg in (-1, 1) for y in (-.21, -.07, .07, .21)]
    pad(b, Matrix.Translation((0, -.022, .432)), .47, .50, .095, (.24, .42, .60, .78), .022)
    # 등받이: 기울인 판 좌표(x, 위 = y, 앞 = z)
    T = Matrix.Translation((0, .215, .47)) @ frame((0, 0, 0), X_, (0, .16, .987)); q = lambda x, y, z: T @ Vector((x, y, z))
    with b.at(T):
        b.box((0, .33, -.012), (.46, .74, .010), "paint", .003); b.box((0, .755, -.012), (.37, .11, .010), "paint", .003); fr = B.bend([(-.235, -.06, -.010), (-.235, .70, -.010), (-.175, .82, -.010), (.175, .82, -.010), (.235, .70, -.010), (.235, -.06, -.010)], .07, 4); b.tube(fr, .0165, 8, "paint2")
        [b.box((0, y, -.022), (.44, .030, .014), "dark", .002) for y in (.10, .70)]; [b.lathe((sg * .19, y, -.029), -Z_, [(.007, 0), (.006, .005)], 6, "steel") for sg in (-1, 1) for y in (.10, .70)]
    pad(b, T @ Matrix.Translation((0, .37, -.004)), .43, .70, .085, (.17, .32, .47, .62, .78), .030)
    for sg in (-1, 1): b.cyl(q(sg * .075, .76, -.005), q(sg * .075, .93, .005), .008, 8, "steel"); b.lathe(q(sg * .075, .815, -.004), T.to_3x3() @ Y_, [(.014, 0), (.014, .018)], 10, "plast")
    pad(b, T @ Matrix.Translation((0, .945, -.028)), .29, .17, .095, (), .030, stitch=False)
    # 5점식 안전띠: 어깨띠 둘, 허리띠 둘, 가랑이띠 하나가 둥근 죔쇠로 모인다
    c = V(0, -.055, .546); [strap(b, [q(sg * .065, .795, -.020), q(sg * .065, .815, .030), q(sg * .068, .74, .092), q(sg * .075, .40, .094), q(sg * .070, .12, .098), V(sg * .050, .070, .560), c + V(sg * .022, .030, .004)], X_) for sg in (-1, 1)]
    [strap(b, [V(sg * .262, .150, .470), V(sg * .250, .130, .540), V(sg * .150, .040, .562), c + V(sg * .030, .004, .004)], Y_) for sg in (-1, 1)]; strap(b, [V(0, -.285, .440), V(0, -.282, .520), V(0, -.200, .546), c + V(0, -.030, .003)], X_, .038)
    b.lathe(c + V(0, 0, .002), Z_, [(.034, 0), (.036, .006), (.034, .015), (.024, .019)], 18, "steel"); b.lathe(c + V(0, 0, .021), Z_, [(.020, 0), (.020, .006), (.016, .008)], 8, "red")
    for sg in (-1, 1):                                                                       # 길이 조절 고리와 남은 띠 끝
        with b.at(T @ Matrix.Translation((sg * .073, .47, .097))): [b.box((x, 0, .002), (.005, .040, .005), "steel", .001) for x in (-.027, .027)]; [b.box((0, y, .003), (.058, .006, .006), "steel", .001) for y in (-.018, 0, .018)]
        strap(b, [q(sg * .073, .465, .101), q(sg * .078, .40, .106), q(sg * .086, .335, .100)], X_, .040, .0024); b.box((sg * .264, .150, .468), (.008, .050, .060), "steel", .002); b.lathe((sg * .268, .150, .455), (sg, 0, 0), [(.010, 0), (.009, .006)], 6, "steel")
        # 팔걸이: 등 틀의 축에 매달려 접힌다. 밑에 높이 조절 바퀴와 레버
        x = sg * .305; h = q(sg * .235, .30, -.010); b.cyl((sg * .235, h.y, h.z), (sg * .335, h.y, h.z), .016, 12, "steel", .002); b.box((x, h.y - .01, h.z), (.034, .070, .060), "paint2", .006); b.box((x, .035, h.z - .012), (.030, .36, .026), "paint2", .004)
        pad(b, Matrix.Translation((x, .015, h.z)), .064, .37, .036, (), 0, "black", 12, False); b.lathe((x, -.110, h.z - .050), Z_, [(.016, 0), (.018, .004), (.018, .016), (.012, .026)], 12, "plast"); b.tube(B.bend([(x + sg * .014, .02, h.z - .018), (x + sg * .034, .02, h.z - .020), (x + sg * .036, -.05, h.z - .028)], .010, 3), .0045, 6, "steel"); b.lathe((x + sg * .036, -.046, h.z - .0275), (0, -1, -.1), [(.0075, 0), (.0085, .008), (.007, .024)], 8, "red")
    with b.at(frame((-.259, -.10, .445), (0, -1, 0), Z_)): b.box((0, 0, .013), (.17, .062, .026), "dark", .003); [b.toggle(x, 0, None, .026) for x in (-.055, -.025)]; b.knob(.015, 0, .010, None, .026); b.lamp(.055, .008, "w", .0036, .026)
    b.tube(B.bend([(.262, -.02, .42), (.292, -.02, .42), (.300, -.17, .45)], .02, 4), .006, 8, "steel"); b.lathe((.299, -.155, .447), (0, -1, .2), [(.009, 0), (.011, .012), (.009, .045)], 10, "hazard")          # 등받이 눕힘 레버
    # 등 뒤: 띠 감개, 서류 주머니, 배선, 산소 호스, 명판
    with b.at(T @ rot(math.pi, "Y") @ Matrix.Translation((0, 0, .018))):
        b.box((0, .655, .030), (.17, .070, .052), "dark", .006); [b.cyl((sx * .095, .655, .030), (sx * .085, .655, .030), .024, 14, "steel", .002) for sx in (-1, 1)]; [b.hexbolt(sx * .065, .655, .056, .005) for sx in (-1, 1)]; b.decal("w.A-12", (0, .655, .0565), k=.9)
        pad(b, Matrix.Translation((-.02, .275, 0)), .33, .27, .050, (.72,), 0, "fabric", 14); [strap(b, [(x, .415, .010), (x, .400, .056), (x, .300, .058), (x, .262, .056)], X_, .026) for x in (-.11, .07)]; [b.box((x, .300, .060), (.034, .022, .005), "steel", .001) for x in (-.11, .07)]; b.box((.03, .425, .022), (.20, .10, .006), "key", 0); b.box((.00, .430, .030), (.18, .09, .003), "cyel", 0)
        for i, (x, m, rr) in enumerate(((.185, "black", .005), (.198, "cgrey", .004), (.208, "cblue", .0035))): b.tube(B.bend([(x, -.02, .010), (x, .30, .010), (x, .560, .010), (.12 + i * .012, .60, .012), (.12 + i * .012, .735, .012)], .03, 4), rr, 6, m)
        [b.box((.197, y, .011), (.038, .010, .016), "plast", .002) for y in (.06, .22, .38, .54)]; b.box((.132, .762, .016), (.070, .055, .030), "plast", .004); [b.lathe((.118 + i * .028, .762, .031), Z_, [(.009, 0), (.009, .004), (.005, .005)], 10, "steel") for i in range(2)]; b.decal("t.내선", (.132, .7435, .0315), k=.8); b.decal("warn.airlock", (-.12, .555, .001), .10, .047)
        b.tube(B.bend([(-.205, -.03, .014), (-.205, .52, .014), (-.150, .60, .016), (-.150, .72, .016)], .04, 5), .011, 9, "braid"); [b.box((-.205, y, .013), (.034, .012, .026), "dark", .002) for y in (.12, .44)]; b.lathe((-.150, .715, .016), Y_, [(.015, 0), (.015, .022), (.010, .030)], 10, "steel")
    b.tube(B.bend([(-.19, .262, .44), (-.19, .29, .30), (-.10, .27, .10), (-.05, .14, .030)], .05, 5), .009, 8, "black"); b.lathe((-.05, .14, .020), Z_, [(.020, 0), (.020, .010), (.012, .018)], 10, "steel"); return b
def p_pedestal(scr="s.lift"):
    """승강기 호출 조작대: 기운 판에 화면·위아래 단추·정지 덮개·열쇠 자리, 앞에 점검 문, 옆으로 전선 인입. 앞 = -Y, 옛 pedestal과 같은 자리와 높이."""
    b = B(46); b.box((0, .01, .008), (.42, .36, .016), "dark", .003, skip="z"); [b.hexbolt(sx * .185, .01 + sy * .155, .016, .009) for sx in (-1, 1) for sy in (-1, 1)]
    b.prism([(-.125, .016), (.150, .016), (.150, 1.115), (.115, 1.175), (-.205, .990), (-.205, .935), (-.125, .850)], -.170, .170, "paint", True, ["dark", "paint", "paint", "dark", "paint", "paint", "paint"])
    for sg in (-1, 1):
        b.prism([(-.140, .016), (.162, .016), (.162, 1.122), (.122, 1.192), (-.220, .996), (-.220, .925), (-.140, .840)], *sorted((sg * .170, sg * .186)), "paint2")
        with b.at(frame((sg * .186, 0, 0), (0, sg, 0), Z_)): [b.hexbolt(sg * y, z, 0, .006) for y, z in ((-.115, .06), (.135, .06), (-.115, .80), (.135, 1.08), (-.19, .955))]; b.plate(*sorted((sg * -.085, sg * .110)), .15, .62, .004, "paint"); vents(b, *sorted((sg * -.055, sg * .080)), .46, .57, 6)
        b.tube(B.bend([(sg * .186, -.175, .980), (sg * .225, -.185, .985), (sg * .225, .085, 1.150), (sg * .186, .090, 1.145)], .022, 4), .009, 10, "steel"); [b.lathe((sg * .186, y, z), (sg, 0, 0), [(.018, 0), (.018, .004)], 12, "steel") for y, z in ((-.175, .980), (.090, 1.145))]
    with b.at(frame((0, -.205, .990), X_, (0, .320, .185))):                                   # 기운 판(높이 .37)
        b.plate(-.166, .166, .006, .364, .003, "dark")
        with b.at(Matrix.Translation((0, 0, .003))):
            b.screen(-.050, .275, .130, .082, scr); b.guard(.112, .285); b.text("t.정지", .112, .244); b.lamp(.112, .332, "r", .005)
            for x, t, m, g in ((-.085, "t.가동", "key", "w"), (.005, "t.호출", "hazard", "a")): b.box((x, .140, .003), (.066, .066, .006), "plast", .002, skip="z"); b.push(x, .140, .048, .048, m, up=.012, z=.005); b.text(t, x, .184, k=1.4); b.lamp(x + .044, .164, g, .004)
            b.lathe((.112, .165, 0), Z_, [(.017, 0), (.017, .004), (.014, .008)], 16, "steel"); b.box((.112, .165, .0085), (.003, .014, .001), "black"); b.text("t.잠금", .112, .194); b.rotary(.112, .115); b.text("t.모드", .112, .090)
            b.line(-.150, .092, .070, .092); toggles(b, lin(-.135, .060, 6), .058, "자동 수동 조명 환기 시험 재설정".split())
    with b.at(frame((0, -.125, 0), X_, Z_)):                                                  # 점검 문
        b.plate(-.140, .140, .10, .72, .006, "paint2", .003, screws=False)
        with b.at(Matrix.Translation((0, 0, .006))): latch(b, .108, .43); [b.cyl((-.146, z - .035, .002), (-.146, z + .035, .002), .007, 8, "steel", .001) for z in (.18, .64)]; b.decal("warn.volt", (0, .585, .0006), k=.95); b.decal("w.H-31", (0, .50, .0006), k=1.2); vents(b, -.095, .095, .15, .27, 7)
    for i, (x, rr, m) in enumerate(((-.09, .0125, "braid"), (-.045, .0095, "black"), (-.010, .0095, "black"), (.030, .007, "cgrey"))): b.gland((x, .150, .30 + .03 * (i % 2)), Y_, rr); b.cable([(x, .150, .30 + .03 * (i % 2)), (x, .185, .28), (x * 1.05, .200, .14), (x * 1.1, .200, 0)], rr, m, 0, 7, 0, 5); b.wall_ring((x * 1.1, .200, 0), Z_, rr)
    return b
def p_bunkkit():
    """침상 하나에 붙는 살림: 위아래 칸마다 스위치함과 꽂이, 숨구멍, 그물 주머니, 걷어 둔 커튼. 전선관은 뒤판을 타고 위 받침으로 간다. 원점 = 침상(옛 bunk와 같다)."""
    b = B(47); b.pipe([(.90, .455, .62), (.90, .455, 2.42), (.90, .37, 2.50), (.90, .37, 2.66)], .010, "steel", .04); [b.box((.90, .468, z), (.050, .012, .014), "steel", .001) for z in (.80, 1.30, 1.92, 2.22)]
    for z in (.38, 1.5):
        with b.at(frame((-.30, .474, z + .60), X_, Z_)):                                       # 스위치함: 벽등 옆
            b.box((0, 0, .016), (.20, .085, .032), "dark", .004); [b.toggle(x, .004, None, .032) for x in (-.075, -.045)]; b.knob(-.008, .002, .009, None, .032); b.lamp(-.060, .030, "w", .0035, .032)
            for x in (.035, .072): b.lathe((x, 0, .032), Z_, [(.016, 0), (.016, .003), (.0125, .003), (.0125, -.004)], 12, "plast", (0, 1))
        b.pipe([(-.40, .455, z + .60), (-.62, .455, z + .60)], .008, "steel"); b.pipe([(-.20, .455, z + .60), (.90, .455, z + .60)], .008, "steel"); b.box((.90, .452, z + .60), (.055, .044, .055), "dark", .004); [b.box((x, .468, z + .60), (.012, .012, .038), "steel", .001) for x in (.05, .50)]
        b.lathe((.62, .474, z + .72), -Y_, [(.048, 0), (.048, .010), (.036, .018), (.030, .012), (.012, .012)], 14, "plast")   # 숨구멍
        x0, x1, zb, zt = -.10, .46, z + .28, z + .49; b.cyl((x0, .440, zt), (x1, .440, zt), .005, 6, "steel"); [b.cyl((x, .474, zt), (x, .440, zt), .006, 6, "steel") for x in (x0, x1)]   # 그물 주머니
        for k in range(10): x = x0 + .02 + (x1 - x0 - .04) * k / 9; b.tube([(x, .440, zt), (x, .425, (zt + zb) / 2), (x, .455, zb), (x, .472, zb)], .0016, 3, "web", (0, 0))
        for q in (.25, .5, .75): b.tube([(x0 + .02, .440 - .015 * math.sin(q * 3.1), zb + (zt - zb) * q), (x1 - .02, .440 - .015 * math.sin(q * 3.1), zb + (zt - zb) * q)], .0016, 3, "web", (0, 0))
        b.box((.06, .452, z + .37), (.13, .020, .17), "key", .002, Matrix.Rotation(.12, 3, "Y")); b.box((.27, .448, z + .355), (.10, .028, .14), "dark", .003, Matrix.Rotation(-.1, 3, "Y"))
        top = z + (.72 if z > 1 else .98); rod = z + (.74 if z > 1 else 1.0); b.cyl((-.99, -.405, rod), (.99, -.405, rod), .007, 8, "steel"); n = 22; bot = z + .20    # 커튼
        for x0, x1 in ((.70, .985),):
            R = []
            for zz, sp in ((top, .82), (top - .10, .94), ((top + bot) / 2, 1.0), (bot, 1.04)):
                F_ = [(x1 - (x1 - x0) * sp * k / n, -.405 + (.024 if k % 2 else -.024) * (.7 + .3 * math.sin(k * 2.1)), zz) for k in range(n + 1)]; R.append(F_ + [(x, y + .004, z_) for x, y, z_ in F_[::-1]])
            b.rings(R, "fabric", (1, 1))
        for k in range(8): b.torus((.985 - .27 * k / 7, -.405, rod), X_, .011, .0018, 8, 3, "steel")
    return b
def p_ext():
    """벽걸이 소화기. 높이 .50."""
    b = B(48); b.box((0, 0, .004), (.10, .44, .008), "steel", .001); c = .075; b.lathe((0, -.21, c), Y_, [(.045, 0), (.060, .012), (.062, .03), (.062, .30), (.050, .338), (.024, .356), (.020, .385)], 18, "red"); b.lathe((0, .172, c), Y_, [(.021, 0), (.021, .025), (.015, .034)], 10, "brass")
    for y in (-.13, .06): b.lathe((0, y, c), Y_, [(.0635, 0), (.0645, .001), (.0645, .019), (.0635, .020)], 18, "steel", (0, 0)); b.box((0, y + .010, .014), (.07, .020, .02), "steel", .001); b.box((0, y + .010, c + .066), (.030, .026, .008), "steel", .002)
    for y, a in ((.215, .10), (.238, .38)): b.box((0, y, c + .045), (.020, .005, .110), "dark", .001, Matrix.Rotation(-a, 3, "X"))
    b.torus((.018, .222, c + .012), X_, .013, .0018, 10, 4, "steel"); b.lathe((-.018, .196, c), -X_, [(.014, 0), (.014, .008), (.012, .010)], 12, "key"); b.tube(B.bend([(.018, .196, c), (.075, .200, c + .01), (.088, .08, c + .02), (.080, -.12, c + .035)], .035, 4), .0075, 7, "black"); b.lathe((.080, -.115, c + .035), -Y_, [(.010, 0), (.012, .02), (.020, .085)], 10, "plast"); b.box((.050, -.09, c + .040), (.055, .014, .006), "steel", .001); b.decal("warn.fire", (0, -.035, c + .0636), .064, .030); return b
def p_captray():
    """전선 받침 끝을 벽으로 넣는 마감 상자."""
    b = B(49); b.box((0, 0, .345), (.100, .25, .69), "dark", .006); [b.box((0, 0, z), (.112, .262, .020), "paint", .003) for z in (.24, .64)]; [b.lathe((sx * .050, sy * .095, z), X_ * sx, [(.008, 0), (.007, .006)], 6, "steel") for sx in (-1, 1) for sy in (-1, 1) for z in (.32, .56)]; return b
def p_cappipe():
    """배관 두 줄 끝을 벽으로 넣는 마감 상자."""
    b = B(50); b.box((0, 0, .325), (.100, .44, .65), "paint2", .008); [b.box((0, 0, z), (.112, .452, .020), "dark", .003) for z in (.24, .61)]; [b.lathe((sx * .050, sy * .19, z), X_ * sx, [(.008, 0), (.007, .006)], 6, "steel") for sx in (-1, 1) for sy in (-1, 0, 1) for z in (.32, .54)]; return b
PIECES = dict(cage=p_cage, foot=p_foot, jbox=p_jbox, dist=p_dist, lockpanel=p_lockpanel, pull=p_pull, phone=p_phone, valve=p_valve, dialpipe=p_dialpipe, dialpipe_b=lambda: p_dialpipe(.37), dialpipe_0=lambda: p_dialpipe(0), seat=p_seat, bunkkit=p_bunkkit, ext=p_ext, pedestal=p_pedestal, pedestal_low=lambda: p_pedestal("s.lift_low"), captray=p_captray, cappipe=p_cappipe, tiering=p_ring, drain=p_drain, hatch=p_hatch, smoke=p_smoke, socket=p_socket)


class Room:
    """방 하나의 세부: 이어진 관과 선은 메시 하나(run)로, 되풀이하는 조각은 자리(put)로 남긴다."""
    def __init__(s, name, ship, seed): s.name, s.ship, s.b, s.puts, s.hide, s.lights, s.parent = name, ship, B(seed), [], [], [], "Interior"; s.count = {}; s.mgrp = {}; s.pgrp = None; s.meshes = [(name + "_run", s.b, Matrix.Identity(4))]
    def put(s, piece, M, k=1.0):
        s.puts.append((piece, M @ Matrix.Scale(k, 4) if k != 1 else M))
        if piece == "dist":                                                                   # 분전함 명판은 방마다 번호가 다르다
            with s.b.at(M): s.b.decal(s.plate("dp", DP), (-.105, -.062, DIST_Z + .0008), k=1.25)
    def plate(s, k, T): n = s.count.get(k, 0); s.count[k] = n + 1; assert n < len(T[s.name]), ("명판이 모자란다", s.name, k); return f"plate.{k}{tagno(T, s.name, n)}"
    def lamp(s, p, reach=4.0, power=.6, c=(.86, .93, 1.0)): """등기구에 딸린 채움빛(배 좌표로 받아 Unity 로컬로 적는다)."""; s.lights.append(dict(pos=dict(x=-p[0], y=p[2], z=-p[1]), color=dict(r=c[0], g=c[1], b=c[2], a=1), range=reach, intensity=power))
    def top(s, xy, z0):
        """그 자리 물건의 윗면 높이(벽이 아닌 물건까지 잰다)."""
        best = None
        for o in s.ship.made:
            inv = o.matrix_world.inverted(); ok, p, _, _ = o.ray_cast(inv @ V(*xy, z0), (inv.to_3x3() @ V(0, 0, -1)).normalized())
            if ok: z = (o.matrix_world @ p).z; best = z if best is None else max(best, z)
        assert best is not None, ("윗면을 못 찾음", xy); return best
    def hit(s, o, d, far=6.0): h = s.ship.bvh().ray_cast(Vector(o), Vector(d).normalized(), far); assert h[0] is not None, ("벽을 못 찾음", s.name, tuple(o)); return h[0]
    def deep(s, pts, d): """여러 점에서 d 쪽 벽까지 재서 가장 튀어나온 거리(앞)."""; return min((s.hit(p, d) - Vector(p)).length for p in pts)
    def tray(s, p, q, w=.20, hang=None, up=Z_, every=None, cuts=(), arm=None):
        """사다리 전선 받침. hang = 매다는 천장 높이."""
        p, q = Vector(p), Vector(q); every = every or (.75 if hang and hang - p.z < 1 else 1.5); d = (q - p).normalized(); e = d.cross(up).normalized(); L = (q - p).length; R3 = Matrix((d, e, up)).transposed(); b = s.b
        E_ = [0, *cuts, L]
        for a0, a1 in zip(E_, E_[1:]):
            m_, l_ = p + d * (a0 + a1) / 2, a1 - a0
            for sg in (-1, 1): b.box(m_ + e * sg * w / 2 + up * .022, (l_, .003, .050), "steel", 0, R3); b.box(m_ + e * sg * (w / 2 - .007) - up * .002, (l_, .014, .003), "steel", 0, R3); b.box(m_ + e * sg * (w / 2 - .005) + up * .046, (l_, .010, .003), "steel", 0, R3)
        [b.box(p + d * a + e * sg * (w / 2 + .003) + up * .022, (.12, .003, .040), "steel", 0, R3) for a in cuts for sg in (-1, 1)]
        for k in range(int(L / .15) + 1): b.box(p + d * min(L - .01, .02 + k * .15), (.020, w, .012), "steel", 0, R3)
        if hang:
            for k in range(max(2, round(L / every) + 1)):
                c = p + d * (.12 + (L - .24) * k / max(1, round(L / every))); b.box(c - up * .018, (.041, w + .10, .021), "steel", .001, R3); o = arm(.12 + (L - .24) * k / max(1, round(L / every))) if arm else None
                if o is not None:                                                             # 위에 통로가 없는 곳: 벽에서 나온 외팔 받침
                    if o: g = w / 2 + .05 + o; m0 = c - up * .042 + e * (w / 2 + .05 - g / 2); b.box(m0, (.041, g, .030), "steel", .002, R3); f = c - e * o; b.box(f - up * .10 + e * .006, (.09, .012, .24), "steel", .002, R3); b.cyl(f - up * .19 + e * .012, c - up * .055 + e * w * .2, .010, 8, "steel"); [b.lathe(f + d * sg * .028 - up * z + e * .012, e, [(.009, 0), (.009, .007)], 6, "steel") for sg in (-1, 1) for z in (.01, .19)]
                    continue
                for sg in (-1, 1): a = c + e * sg * (w / 2 + .032); top = V(a.x, a.y, hang); b.cyl(a - up * .035, top, .005, 6, "steel"); [b.lathe(a + up * z, up, [(.010, 0), (.010, .008)], 6, "steel") for z in (-.036, -.007)]; b.box(top - up * .003, (.05, .05, .006), "dark", .001, R3)
    def strut(s, p, q, out): """벽에 가로지른 C형 찬넬."""; p, q, out = Vector(p), Vector(q), Vector(out); d = (q - p).normalized(); R3 = Matrix((d, out.cross(d), out)).transposed(); L = (q - p).length; s.b.box((p + q) / 2 + out * .0105, (L, .041, .021), "steel", .002, R3); s.b.box((p + q) / 2 + out * .0214, (L - .01, .018, .001), "black", 0, R3); [(s.b.box((p + d * a) + out * .003, (.045, .085, .006), "steel", .001, R3), [s.b.lathe(p + d * a + out.cross(d) * sg * .032 + out * .006, out, [(.007, 0), (.007, .006)], 6, "steel") for sg in (-1, 1)]) for a in (.03, L - .03)]


class Wall:
    """벽 한 면. p0→p1 = 방 안에서 볼 때 왼쪽에서 오른쪽, F·C = 바닥과 천장 높이. s = 왼쪽 끝에서 잰 거리, z = 바닥에서 잰 높이."""
    HALF = dict(cage=(.06, .11), foot=(.10, .03), jbox=(.09, .06), dist=(.24, .35), lockpanel=(.14, .20), pull=(.10, .13), phone=(.08, .13), socket=(.10, .05), ext=(.08, .22)); TOP = dict(cage=(.100, .026), jbox=(.07, .037), dist=(.36, .085), lockpanel=(.21, .022), phone=(.14, .030), socket=(.0575, .018))
    def __init__(w, r, p0, p1, F, C): w.r, w.F, w.C = r, F, C; w.o = V(*p0, F); w.u = (V(*p1, F) - w.o).normalized(); w.n = w.u.cross(Z_); w.L = (V(*p1, F) - w.o).length; w.cuts = ()
    def at(w, s, z, out=0): return w.o + w.u * s + Z_ * z + w.n * out
    def dep(w, s, z): """벽 기준면에서 겉면까지 튀어나온 깊이."""; h = w.r.ship.bvh().ray_cast(w.at(s, z, 1.0), -w.n, 1.6)[0]; return 0.0 if h is None else 1.0 - (h - w.at(s, z, 1.0)).length
    def mount(w, piece, s, z, k=1.0, stub=True):
        """벽에 조각을 단다. 전기 조각이면 위로 나와 벽 속으로 꺾여 들어가는 짧은 금속관을 붙인다."""
        a, c = w.HALF.get(piece, (.05, .05)); d = max(w.dep(s + i * a * k, z + j * c * k) for i in (-1, 0, 1) for j in (-1, 0, 1)); w.r.put(piece, frame(w.at(s, z, d), w.u, Z_), k)
        if stub and piece in w.TOP and piece != "dist":
            b = w.r.b; ty, tz = w.TOP[piece]; q = z + ty + .11; e = w.dep(s, q); rr = .008
            if d + tz - e < .30: b.gland(w.at(s, z + ty, d + tz), Z_, rr, "steel"); b.pipe([w.at(s, z + ty, d + tz), w.at(s, q, d + tz), w.at(s, q, e)], rr, "steel", .025); b.wall_ring(w.at(s, q, e), w.n, rr)
        return d
    def feed(w, piece, s, z, ztop, r=.0095, m="steel", dx=0, out=None):
        """벽에 조각을 달고 위쪽 전선 받침(ztop, 벽에서 out)에서 금속관을 내려 잇는다."""
        b = w.r.b; d = w.mount(piece, s, z, stub=False); ty, tz = w.TOP[piece]; zs = [z + ty + .05 + (ztop - z - ty - .10) * i / 6 for i in range(7)]; dd = max(max(w.dep(s + dx, q) for q in zs) + r + .016, d + tz * .6); top = [w.at(s + dx, ztop - .06, dd), w.at(s + dx, ztop + .02, out)] if out else [w.at(s + dx, ztop, dd)]
        b.pipe([w.at(s + dx, z + ty, d + tz), w.at(s + dx, z + ty + .05, d + tz), w.at(s + dx, z + ty + .12, dd)] + top, r, m, .035); b.gland(w.at(s + dx, z + ty, d + tz), Z_, r, "steel")
        for q in (zs[2], zs[5]): b.ring(w.at(s + dx, q, dd), Z_, r, w.at(s + dx, q, w.dep(s + dx, q)))
        return d
    def tray(w, s0, s1, z, out, width=.20, n=8, ends=(1, 1), hang=True, seed=None, arm=None):
        """벽을 따라가는 전선 받침. 양 끝은 벽·천장을 지나는 막음 상자로 들어간다."""
        r, b = w.r, w.r.b; r.tray(w.at(s0, z, out), w.at(s1, z, out), width, (w.C - .05) if hang else None, cuts=[c - s0 for c in w.cuts], arm=(lambda a: arm(s0 + a)) if arm else None); R = B(seed or 1).r; at_ = -width / 2 + .016; k = 0
        while at_ < width / 2 - .012 and k < n:
            rr = b.r.choice((.0065, .008, .0095, .0095, .011, .0125)); c = at_ + rr; at_ += rr * 2 + b.r.uniform(.001, .006); m = b.r.choice(("black", "black", "black", "cgrey", "cgrey", "cblue", "cyel", "cred")); k += 1; N_ = max(2, round((s1 - s0) / (.55 if s1 - s0 < 12 else 1.0))); S_ = [s0 + (s1 - s0) * i / N_ for i in range(N_ + 1)]; S_ = sorted([q for q in S_ if all(abs(q - c_) > .3 for c_ in w.cuts)] + list(w.cuts)); b.cable([w.at(q, z + .008 + rr + b.r.uniform(0, .004), out + c + (b.r.uniform(-.004, .004) if s0 < q < s1 else 0)) for q in S_], rr, m, .004, 6, .003, 3)
        for e, s_, sg in ((0, s0, -1), (1, s1, 1)):
            if ends[e]: c = w.at(s_, z + .03, out); R3 = Matrix((w.u, Z_, w.n)).transposed(); b.box(c, (.06, .17, width + .08), "dark", .005, R3); [b.lathe(c - w.u * sg * .030 + w.n * a * (width / 2 + .022) + Z_ * q, -w.u * sg, [(.007, 0), (.007, .006)], 6, "steel") for a in (-1, 1) for q in (-.06, .06)]
        for i in range(1, int((s1 - s0) / 1.1) + 1): c = w.at(s0 + i * 1.1 - .3, z + .030, out); R3 = Matrix((w.u, Z_, w.n)).transposed(); b.box(c, (.010, .003, width + .006), "plast", 0, R3)
    def main(w, s0, s1, z, out, r, m="paint2", flanges=(), valves=(), hang=.0, tag=None, ends=(1, 1), every=1.4, up=0):
        """벽을 따라가는 주배관. 양 끝은 벽을 지나는 막음 판. up = 왼쪽 끝에서 천장으로 꺾는 여부."""
        b = w.r.b; b.tube([w.at(q, z, out) for q in (s0, *w.cuts, s1)], r, 14 if r > .035 else 10 if r > .015 else 8, m); [b.lathe(w.at(q - .035, z, out), w.u, [(r + .001, 0), (r + .007, .004), (r + .007, .066), (r + .001, .070)], 14, "steel", (0, 0)) for q in w.cuts]; [b.flange(w.at(s, z, out), w.u, r, "steel", 8) for s in flanges]; ks = max(1, round((s1 - s0) / every))
        for s, a in valves: v = (Z_ * math.cos(a) + w.n * math.sin(a)).normalized(); w.r.put("valve", Matrix.Translation(w.at(s, z, out)) @ Matrix((w.u, v.cross(w.u), v)).transposed().to_4x4(), r / .045)
        for i in range(ks):
            s = s0 + (s1 - s0) * (i + .5) / ks; s += .16 if any(abs(s - q) < .14 for q in list(flanges) + [v[0] for v in valves]) else 0; foot = w.at(s, z, w.dep(s, z)); b.ring(w.at(s, z, out), w.u, r, foot)
        for e, s_, sg in ((0, s0, 1), (1, s1, -1)):
            if ends[e]: b.wall_ring(w.at(s_, z, out), w.u * sg, r)
        if m == "wrap":
            for i in range(int((s1 - s0) / .6)): b.lathe(w.at(s0 + .3 + i * .6, z, out), w.u, [(r + .001, 0), (r + .0025, .001), (r + .0025, .014), (r + .001, .015)], 16, "steel", (0, 0))
        if tag: t, s = tag; a = -.35; q = w.n * math.cos(a) + Z_ * math.sin(a); v = -w.n * math.sin(a) + Z_ * math.cos(a); b.decal(t, w.at(s, z, out) + q * (r + .0025), .15, min(.034, r * .8), w.u, v); b.lathe(w.at(s - .085, z, out), w.u, [(r + .0008, 0), (r + .0012, .001), (r + .0012, .169), (r + .0008, .17)], 16, "key", (0, 0))
    def manifold(w, s, z, zmain, out, mains, names=(None, "warn.valve")):
        """벽에 단 밸브 판. 주배관에서 가는 관 넷이 내려와 밸브와 압력계를 지나 바닥으로 들어간다. mains = [(높이, 벽에서 거리, 반지름)…]"""
        r, b = w.r, w.r.b; d = max(w.dep(s + i, z + j) for i in lin(-.26, .26, 11) for j in lin(-.30, .30, 7)); R3 = Matrix((w.u, Z_, w.n)).transposed(); b.box(w.at(s, z, d + .008), (.56, .62, .016), "paint", .004, R3); [b.lathe(w.at(s + a * .255, z + q * .285, d + .016), w.n, [(.010, 0), (.010, .007)], 6, "steel") for a in (-1, 1) for q in (-1, 1)]; dv = d + .075
        for i, (a, rr, m) in enumerate(((-.19, .017, "brass"), (-.065, .017, "steel"), (.065, .0125, "brass"), (.19, .021, "paint2"))):
            zm, om, rm = mains[i % len(mains)]; x = s + a; b.pipe([w.at(x, zm - rm * .9, om), w.at(x, zm - rm - .10 - .03 * (i % 2), om), w.at(x, z + .52, dv), w.at(x, 0, dv)] if zm > z + .7 else [w.at(x, zm, om), w.at(x, 0, dv)], rr, m, .06); b.lathe(w.at(x, zm - rm + .004, om), -Z_, [(rr + .014, 0), (rr + .014, .018), (rr + .006, .030)], 8, "steel"); b.wall_ring(w.at(x, 0, dv), Z_, rr)
            for q in (z - .25, z + .25): b.ring(w.at(x, q, dv), Z_, rr, w.at(x, q, d + .016))
            q = z - .52
            if q > .25: b.ring(w.at(x, q, dv), Z_, rr, w.at(x, q, w.dep(x, q)))
            zz = z + (.05 if i % 2 else -.08); r.put("valve", Matrix.Translation(w.at(x, zz, dv)) @ Matrix((Z_, w.n.cross(Z_), w.n)).transposed().to_4x4(), max(.42, rr / .045 * 1.1))
            if i < 2: r.put(("dialpipe", "dialpipe_b", "dialpipe_0")[(i + int(s * 7)) % 3], frame(w.at(x, z + .32, dv + rr * .9), w.u, Z_))
        b.decal(names[0] or r.plate("vp", VP), w.at(s + .13, z - .265, d + .0166), None, None, w.u, Z_, k=.95); b.decal(names[1], w.at(s, z - .42, w.dep(s, z - .42) + .001), None, None, w.u, Z_, k=1.4) if z > .8 else None


def lobby(ship):
    """승강기 홀의 에어록 쪽 통로(x 1.1~3.6, y 15.5~18.9, 바닥 9.2). 선: 승강로 옆 천장 → 받침 → 분전함·등·상태판, 관: 천장 → 밸브함 → 바닥, 일부는 에어록으로."""
    r = Room("lobby", ship, 51); b = r.b; F, C = 9.23, 12.3; r.x = (1.1, 3.6); N = lambda x, z, d: frame((x, 18.9 - d, F + z), X_, Z_); SO = lambda x, z, d: frame((x, 15.5 + d, F + z), -X_, Z_)
    r.hide = ["CallLow"]; r.put("pedestal_low", ship.world("CallLow"))
    # ----- 북쪽 벽: 전기
    zt = F + 2.66; yt = 18.55; r.tray((1.40, yt, zt), (3.44, yt, zt), .22, C - .06)
    fl = r.deep([(x, 18.2, F + z) for x in (1.85, 2.05, 2.25) for z in (1.15, 1.45, 1.8)], Y_); yw = 18.2 + fl; zc = F + 1.42; r.put("dist", frame((2.05, yw, zc), X_, Z_)); d0 = 18.9 - yw
    ys = 18.9 - .108
    for z in (2.02, 2.34): r.strut((1.80, ys, F + z), (2.32, ys, F + z), -Y_)
    yo = ys - .0215; spec = [(.0095, "black"), (.0095, "black"), (.008, "cgrey"), (.011, "black"), (.008, "cgrey"), (.0065, "cred"), (.0065, "cblue"), (.0095, "black")]; xs = lin(1.90, 2.20, 8); top = zc + .36
    for i, (x, (rr, m)) in enumerate(zip(xs, spec)):
        yy = yo - rr - .001; b.cable([(1.52 + i * .016, yt - .075 + i * .021, C - .10), (1.53 + i * .016, yt - .075 + i * .021, zt + .16), (x - .16, yt - .075 + i * .021, zt + .020 + rr), (x - .03, yt - .02 + .012 * i, zt + .028 + rr), (x, yy - .012, zt - .10), (x, yy, F + 2.34), (x, yy, F + 2.02), (x, yw - .085, top + .035)], rr, m, .012, 7, .002, 5); b.gland((x, yw - .085, top), Z_, rr)
        for z in (2.02, 2.34): b.box((x, yy - rr * .3, F + z), (rr * 2 + .007, rr * 2 + .004, .014), "plast", .0015); b.lathe((x, yy - rr * 1.3 - .002, F + z), -Y_, [(.0042, 0), (.0042, .003)], 6, "steel")
    b.wall_ring((1.58, yt, C - .10), -Z_, .085)
    b.box((1.58, yt, C - .05), (.30, .30, .10), "dark", .004)
    for i in range(9):                                                                       # 받침 위로 지나가 에어록 벽으로 들어가는 간선
        y = yt - .082 + i * .0205; rr = (.009, .0095, .008, .010, .009, .0095, .0075, .009, .010)[i]; ex = 3.60; b.cable([(1.47 + (i % 3) * .02, y, C - .10), (1.50 + (i % 3) * .02, y, zt + .14), (1.72, y, zt + .016 + rr), (2.05, y, zt + .010 + rr), (2.45, y + .002, zt + .008 + rr), (2.85, y, zt + .010 + rr), (3.22, y - .002, zt + .008 + rr), (ex, y, zt + .010 + rr)], rr, ("black", "black", "cgrey", "black", "cyel", "black", "cblue", "cgrey", "black")[i], .004, 7, .003, 4)
    for x in (2.35, 2.95): b.box((x, yt, zt + .030), (.010, .200, .003), "plast"); [b.box((x, yt + sg * .099, zt + .012), (.010, .003, .036), "plast") for sg in (-1, 1)]; b.decal("w.W-204", (x + .04, yt - .112, zt + .022), None, None, X_, Z_, k=.9)
    xe = r.hit((3.0, yt, zt + .06), X_).x; b.box((xe - .006, yt, zt + .030), (.012, .32, .17), "dark", .003); b.box((xe - .013, yt, zt + .024), (.004, .24, .075), "black")
    for y in (-.14, .14): [b.lathe((xe - .012, yt + y, zt + .03 + z), -X_, [(.007, 0), (.007, .006)], 6, "steel") for z in (-.06, .06)]
    # 분전함 아래: 금속관 둘이 상태판과 꽂이로 간다
    zp = F + 1.42; xp = 3.12; yp = 18.2 + r.deep([(xp + a, 18.2, zp + c) for a in (-.13, .13) for c in (-.18, .18)], Y_); r.put("lockpanel", frame((xp, yp, zp), X_, Z_))
    zl = F + .62; yl = 18.9 - .118; low = zc - .36
    for i, (x0, x1, z1, rr) in enumerate(((2.02, xp - .06, zp - .24, .0125), (2.09, 2.62, F + .74, .0125))):
        z = zl - i * .042 + .04; yq = yl - .002; end = (x1, yp - .022, z1) if i == 0 else (x1, yq, z1); b.pipe([(x0, yw - .085, low - .02), (x0, yq, low - .10), (x0, yq, z), (x1, yq, z), (x1, yq, z1 - .10)] + ([(x1, yp - .022, z1)] if i == 0 else [(x1, yq, z1)]), rr, "steel", .05); b.gland((x0, yw - .085, low), -Z_, rr, "steel")
        for x in ((2.32, 2.62, 2.92) if i == 0 else (2.32,)): yb = r.hit((x, 18.3, z), Y_).y; b.ring((x, yq, z), X_, rr, (x, yb, z))
    r.put("socket", frame((2.62, r.hit((2.62, 18.3, F + .80), Y_).y, F + .80), X_, Z_)); b.gland((2.62, yl, F + .7425), -Z_, .0125, "steel")
    b.cable([(1.88, yw - .06, low), (1.88, yw - .055, low - .12), (1.87, 18.9 - .12, F + .55), (1.87, 18.9 - .145, F + .30), (1.87, 18.9 - .150, F + .02)], .010, "cyel", 0, 7); b.gland((1.88, yw - .06, low), -Z_, .010); b.wall_ring((1.87, 18.75, F), Z_, .012)
    # 등: 철망등 둘과 받침에서 내려오는 금속관
    for x in (2.66,): zz = F + 2.20; y = r.hit((x, 18.2, zz), Y_).y; r.put("cage", frame((x, y, zz), X_, Z_)); b.pipe([(x, y - .026, zz + .118), (x, y - .026, F + 2.40), (x, ys - .012, F + 2.50), (x, ys - .012, zt - .02), (x, yt + .06, zt + .02)], .008, "steel", .03)
    for x in (1.90, 2.98): r.put("foot", frame((x, r.hit((x, 18.0, F + .16), Y_).y, F + .16), X_, Z_))
    b.decal("warn.airlock", (xp, r.hit((xp, 18.2, F + 1.84), Y_).y - .001, F + 1.84), None, None, X_, Z_, k=2.0)
    # ----- 남쪽 벽: 배관
    zA = F + 2.60; yA = 15.92; xe = r.hit((3.0, yA, zA), X_).x
    b.pipe([(1.45, yA, C - .08), (1.45, yA, zA), (3.60, yA, zA)], .045, "paint2", .13); b.wall_ring((1.45, yA, C - .10), -Z_, .045); b.box((1.45, yA, C - .05), (.22, .22, .10), "dark", .004); b.wall_ring((xe, yA, zA), -X_, .045)
    b.flange((1.45, yA, zA + .22), Z_, .045, "steel", 8); b.flange((3.16, yA, zA), X_, .045, "steel", 8); r.put("valve", frame((2.36, yA, zA), X_, (0, .64, .77)) @ Matrix.Rotation(math.pi, 4, "X"))
    yB = 16.14; b.pipe([(1.45, yB, C - .08), (1.45, yB, zA + .02), (3.60, yB, zA + .02)], .058, "wrap", .15); b.wall_ring((1.45, yB, C - .10), -Z_, .058); b.box((1.45, yB, C - .05), (.24, .21, .10), "dark", .004); b.wall_ring((r.hit((3.0, yB, zA), X_).x, yB, zA + .02), -X_, .058)
    for x in (1.95, 2.55, 3.05): b.lathe((x, yB, zA + .02), X_, [(.0595, 0), (.0605, .001), (.0605, .013), (.0595, .014)], 18, "steel", (0, 0)); b.box((x + .007, yB, zA - .042), (.014, .018, .010), "steel", .002)
    for x in (1.80, 2.86):                                                                    # 두 관을 함께 받치는 걸이
        top = r.hit((x, 16.03, zA + .2), Z_).z; b.box((x, 16.03, zA - .056), (.041, .42, .021), "steel", .002); [(b.cyl((x, y, zA - .08), (x, y, top), .006, 6, "steel"), b.lathe((x, y, zA - .078), Z_, [(.011, 0), (.011, .009)], 6, "steel"), b.lathe((x, y, zA - .045), Z_, [(.011, 0), (.011, .009)], 6, "steel"), b.box((x, y, top - .003), (.06, .06, .006), "dark", .001)) for y in (15.85, 16.22)]
        for y, rr in ((yA, .045), (yB, .058)): b.lathe((x - .008, y, zA + (.02 if y == yB else 0)), X_, [(rr + .001, 0), (rr + .005, 0), (rr + .005, .016), (rr + .001, .016)], 18, "dark", (0, 0))
    for x, key, y, rr, z in ((2.72, "p.냉각수 →", yA, .045, zA), (2.24, "p.난방 →", yB, .058, zA + .02)):                     # 관에 두른 표식: 통로에서 보이는 아래 앞쪽
        a = -.75; n = V(0, math.cos(a), math.sin(a)); t = V(0, -math.sin(a), math.cos(a)); b.decal(key, V(x, y, z) + n * (rr + .0025), .15, .034, -X_, t); b.lathe((x - .085, y, z), X_, [(rr + .0008, 0), (rr + .0012, .001), (rr + .0012, .169), (rr + .0008, .17)], 18, "key", (0, 0))
    # 갈래관: 본관에서 내려와 밸브 셋과 압력계를 지나 바닥으로
    tz = F + 1.32; yb = max(r.hit((3.2 + i, 16.4, tz + j), -Y_).y for i in lin(-.25, .02, 8) for j in lin(-.30, .30, 7)); yv = yb + .016 + .070; M = [(3.02, .017, "brass"), (3.14, .017, "steel"), (3.26, .0125, "brass"), (3.38, .021, "paint2")]
    b.box((3.20, yb + .008, tz), (.52, .016, .62), "paint", .004); [b.lathe((3.20 + sx * .235, yb + .016, tz + sz * .285), Y_, [(.010, 0), (.010, .007)], 6, "steel") for sx in (-1, 1) for sz in (-1, 1)]
    for i, (x, rr, m) in enumerate(M):
        src = (x, yA, zA - .040) if i in (0, 1) else (x, yB, zA - .035); b.pipe([src, (x, src[1], zA - .16 - .03 * (i % 2)), (x, yv, zA - .30 - .03 * (i % 2)), (x, yv, F + .0)], rr, m, .07); b.lathe((x, src[1], src[2] - .012), -Z_, [(rr + .014, 0), (rr + .014, .018), (rr + .006, .030)], 8, "steel"); b.wall_ring((x, yv, F), Z_, rr)
        for z in (F + .45, F + 1.10, F + 1.55, F + 2.05): yb2 = r.hit((x, 16.2, z), -Y_).y if z != F + 1.10 and z != F + 1.55 else yb + .016; b.ring((x, yv, z), Z_, rr, (x, yb2, z))
        zz = tz + (.03 if i % 2 else -.07); k = max(.42, rr / .045 * 1.12); r.put("valve", Matrix.Translation((x, yv, zz)) @ Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))), k)
    for i in (0, 1): x, rr = M[i][:2]; r.put(("dialpipe", "dialpipe_b")[i], frame((x - .0, yv + rr * .4, tz + .36), -X_, Z_) @ Matrix.Translation((0, 0, rr * .9)))
    b.decal(r.plate("vp", VP), (3.20, yb + .0166, tz - .265), None, None, -X_, Z_, k=1.0); b.decal("warn.valve", (3.20, r.hit((3.2, 16.4, F + .80), -Y_).y + .001, F + .80), None, None, -X_, Z_, k=1.6)
    # 바닥과 천장
    r.put("tiering", Matrix.Translation((1.45, 17.95, F))); r.put("tiering", Matrix.Translation((3.10, 17.95, F))); r.put("drain", Matrix.Translation((2.78, 16.15, F))); r.put("hatch", Matrix.Translation((2.35, 17.15, F)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    cz = r.hit((2.95, 17.55, F + 2), Z_).z; r.put("smoke", frame((2.95, 17.55, cz), X_, -Y_)); b.pipe([(2.95, 17.60, cz - .012), (2.95, 18.15, cz - .012), (2.95, 18.44, zt + .06)], .007, "steel", .03); [b.ring((2.95, y, cz - .012), Y_, .007, (2.95, y, cz)) for y in (17.8, 18.05)]
    return r


# =====================================================================  방 불러오기와 그림
EMIT = dict(EmitWhite=((255, 238, 214), 6), EmitAmber=((255, 150, 40), 6), EmitGreen=((90, 255, 130), 4), EmitCyan=((110, 220, 255), 5), EmitRed=((255, 40, 24), 6), EmitGrow=((255, 190, 235), 5))
LAMP = dict(warm=(1, .86, .70), white=(.93, .96, 1), cyan=(.45, .85, 1), red=(1, .12, .07), amber=(1, .6, .25), grow=(1, .72, .92))
SHIP = f"{GAME}/ship"


def shader(name, tex):
    """게임과 같은 텍스처와 값으로 미리보기 재질을 만든다."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); L = nt.links.new
    def img(path, data=False): n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(path, check_existing=True); n.image.colorspace_settings.name = "Non-Color" if data else "sRGB"; return n
    lin_ = lambda c: tuple((v / 255) ** 2.2 for v in c)
    if name in EMIT: c, p = EMIT[name]; b.inputs["Base Color"].default_value = (*lin_(c), 1); b.inputs["Emission Color"].default_value = (*lin_(c), 1); b.inputs["Emission Strength"].default_value = p; return m
    if name == "Screen": t = img(f"{SHIP}/Screens.png"); L(t.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.6; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Roughness"].default_value = .3; return m
    if name in ("Glass", "Frost"): g = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs[0].default_value = .12; b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .06; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); L(g.outputs[0], mx.inputs[1]); L(b.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0]); return m
    p = f"{tex}/kit_detail" if name == "kit_detail" else f"{GAME}/gear/hands/arms_fp/arms_fp" if name == "arms_fp" else f"{SHIP}/{name}"
    if not os.path.exists(p + "_color.jpg"): b.inputs["Base Color"].default_value = (.2, .2, .2, 1); return m
    L(img(p + "_color.jpg").outputs[0], b.inputs["Base Color"]); k = img(p + "_mask.png", True); s = nt.nodes.new("ShaderNodeSeparateColor"); L(k.outputs[0], s.inputs[0]); L(s.outputs[0], b.inputs["Metallic"]); i = nt.nodes.new("ShaderNodeMath"); i.operation = "SUBTRACT"; i.inputs[0].default_value = 1; L(k.outputs[1], i.inputs[1]); L(i.outputs[0], b.inputs["Roughness"]); k.image.alpha_mode = "CHANNEL_PACKED"
    n = nt.nodes.new("ShaderNodeNormalMap"); L(img(p + "_normal.jpg", True).outputs[0], n.inputs["Color"]); L(n.outputs[0], b.inputs["Normal"])
    if name == "kit_detail": L(img(p + "_emission.png").outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 3.0
    return m


class Ship:
    """게임의 ship.json과 ship_kit.fbx로 실내를 그대로 세운다."""
    def __init__(s):
        bpy.ops.import_scene.fbx(filepath=f"{SHIP}/ship_kit.fbx"); [bpy.ops.import_scene.fbx(filepath=f"{SHIP}/ship_extra.fbx") for _ in (1,) if os.path.exists(f"{SHIP}/ship_extra.fbx")]; s.K = {}; s.J = json.load(open(f"{SHIP}/Source~/ship.json", encoding="utf8")); s.mats = {m["name"]: m["mats"] for m in s.J["meshes"]}; s.N = {}; s.made = []
        for o in list(bpy.data.objects):
            if o.type == "MESH": o.data.transform(o.matrix_world); s.K[o.name[2:]] = o.data
            bpy.data.objects.remove(o)
        g = lambda d: tuple(d[k] for k in "xyzw" if k in d)
        for n in s.J["nodes"]:
            p, r, c = g(n["pos"]), g(n["rot"]), g(n["scale"]); L = Matrix.Translation((-p[0], -p[2], p[1])) @ Quaternion((r[3], r[0], r[2], -r[1])).to_matrix().to_4x4(); S_ = Matrix.Diagonal((c[0], c[2], c[1], 1)); par = s.N.get(n["parent"]); s.N[n["name"]] = dict(n, L=(par["L"] @ par["S"] if par and par["kind"] != "light" else Matrix.Identity(4)) @ L, S=S_)
    def world(s, name): n = s.N[name]; return n["L"] @ n["S"]
    def all(s, mesh, lo, hi): return [s.world(k) for k, n in s.N.items() if n["mesh"] == mesh and all(lo[i] <= s.world(k).translation[i] <= hi[i] for i in range(3))]
    def bvh(s):
        """세운 조각들의 벽을 재는 나무."""
        if getattr(s, "_n", 0) != len(s.made):
            from mathutils.bvhtree import BVHTree
            P, F, s._n = [], [], len(s.made)
            for o in s.made:
                if not o.name.startswith(("wall", "door", "ceiling", "floor", "window", "strip", "locker", "Side_Portal")): continue
                k = len(P); P += [o.matrix_world @ v.co for v in o.data.vertices]; F += [[k + i for i in f.vertices] for f in o.data.polygons]
            s._b = BVHTree.FromPolygons(P, F)
        return s._b
    def build(s, lo, hi, skip=()):
        """상자 안에 원점이 있는 실내 조각과 등을 세운다."""
        for name, n in s.N.items():
            M = s.world(name); p = M.translation; portal = name in ("Side_Portal", "Side_Portal2", "Cargo_Frame") and n["mesh"] in s.K
            if portal: q = [M @ Vector(c) for c in s.K[n["mesh"]].vertices and [v.co for v in s.K[n["mesh"]].vertices]]; p = sum(q, Vector()) / len(q); p.x = max(p.x, -5.6) if name == "Cargo_Frame" else p.x   # 옆문 틀: 원점이 배 원점이라 가운데로 찾는다
            if name in skip or any(o.name == name for o in s.made) or not all(lo[i] <= p[i] <= hi[i] for i in range(3)): continue
            if n["kind"] == "light": c = name.split(".")[1]; l = bpy.data.lights.new(name, "POINT"); l.energy = n["scale"]["z"] * 11; l.color = LAMP[c]; l.shadow_soft_size = .12; o = bpy.data.objects.new(name, l); o.location = p; bpy.context.scene.collection.objects.link(o); continue
            if n["mesh"] not in s.K or not (portal or n["kind"] in ("kit", "door") or n["mesh"] in ("lift",)): continue
            me = s.K[n["mesh"]]
            if n["mesh"] in s.mats and [m.name if m else "" for m in me.materials] != s.mats[n["mesh"]]: [me.materials.__setitem__(i, bpy.data.materials.get(m) or bpy.data.materials.new(m)) for i, m in enumerate(s.mats[n["mesh"]])]
            o = bpy.data.objects.new(name, me); o.matrix_world = M; bpy.context.scene.collection.objects.link(o); s.made.append(o)


def setup(res):
    s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = res[1]; s.cycles.use_denoising = True; s.cycles.max_bounces = 6; s.cycles.sample_clamp_indirect = 4
    s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.render.resolution_x = res[0]; s.render.resolution_y = round(res[0] * 9 / 16); s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 92; s.view_settings.exposure = .5
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; nt = w.node_tree; g = nt.nodes.new("ShaderNodeTexGradient"); t = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, math.pi / 2, 0); r = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(t.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0]); nt.links.new(g.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs[1].default_value = 1.0
    e = r.color_ramp.elements; e[0].position = .0; e[0].color = (.40, .27, .15, 1); e[1].position = 1; e[1].color = (.52, .47, .40, 1); return s


def shot(name, eye, at_, out, fov=75, clip=.02):
    s = bpy.context.scene; c = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if c.name not in s.collection.objects: s.collection.objects.link(c)
    c.data.sensor_width = 36; c.data.angle = math.radians(fov); c.data.clip_start = clip; c.location = eye; c.rotation_euler = (Vector(at_) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); s.camera = c; s.render.filepath = f"{out}/{name}.jpg"; bpy.ops.render.render(write_still=True); print("G", name)


def hand(tip, d, thumb):
    """크기 비교용: 게임의 1인칭 오른팔(장갑). 검지 끝을 tip에 두고 d 쪽으로 뻗는다. thumb = 엄지 쪽."""
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{GAME}/gear/hands/arms_fp/arms_fp.fbx"); new = [o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update(); arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.type == "MESH": o.data.materials.clear(); o.data.materials.append(shader("arms_fp", "")); o.hide_render = o.name.startswith("Mesh_L")
    for f in ("Middle", "Ring", "Pinky"):                                                    # 검지만 펴고 나머지는 굽힌다
        for k in (1, 2, 3): b = arm.pose.bones[f"{f}{k}_R"]; q = b.bone.matrix_local.to_3x3().inverted() @ V(0, 0, 1); b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(q, 1.0 if k < 3 else .6)
    d = Vector(d).normalized(); t = Vector(thumb); t = (t - d * t.dot(d)).normalized(); R = Matrix((d, t.cross(d), t)).transposed().to_4x4(); arm.matrix_world = Matrix.Translation(tip) @ R @ Matrix.Translation((-.748, .2, .205)) @ arm.matrix_world; bpy.context.view_layer.update(); arm.matrix_world = Matrix.Translation(Vector(tip) - arm.matrix_world @ arm.pose.bones["Index3_R"].tail) @ arm.matrix_world; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for o in [o for o in new if o.type == "MESH" and not o.hide_render]:                      # 뼈대를 굳혀 보통 물체로 둔다(뼈대째로는 그림에 안 나왔다)
        e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e); me.transform(e.matrix_world); q = bpy.data.objects.new("hand", me); bpy.context.scene.collection.objects.link(q); o.hide_render = True; P = [v.co for v in me.vertices]; print("G 굳힌 손", len(P), [tuple(round(f(c[i] for c in P), 2) for i in range(3)) for f in (min, max)], [m.name if m else None for m in me.materials])
    [print("G 손", o.name, o.hide_render, [tuple(round(f((o.matrix_world @ Vector(c))[i] for c in o.bound_box), 2) for i in range(3)) for f in (min, max)]) for o in new if o.type == "MESH"]; print("G 손끝", tuple(round(v, 3) for v in arm.matrix_world @ arm.pose.bones["Index3_R"].tail), "바라는 자리", tuple(round(v, 3) for v in tip))


def bridge(ship):
    """함교: 조작반을 새것으로 바꾸고 머리 위 조작반을 단다. 뒤 벽 분전함에서 오른쪽 벽 아래로 굵은 선이 가서 조작반 옆구리로 들어간다."""
    r = Room("bridge", ship, 61); r.meshes += [("bridge_helm", helm(), ship.world("helm.537")), ("bridge_over", overhead(), Matrix.Identity(4))]; r.hide = ["helm", "chair", "CallHigh"]; b = r.b; F, C = 18.93, 21.04; [r.put("seat", ship.world(n)) for n in ("chair.538", "chair.539")]; r.put("pedestal", ship.world("CallHigh"))
    so, ea, we = Wall(r, (2, 15.4), (-2, 15.4), F, C), Wall(r, (2, 20.8), (2, 15.4), F, C), Wall(r, (-2, 15.4), (-2, 20.8), F, C)
    spec = [(.0095, "black"), (.011, "black"), (.008, "cgrey"), (.0095, "black"), (.0065, "cred"), (.0065, "cblue"), (.011, "black"), (.008, "cgrey")]; Z0 = .36
    ds = so.mount("dist", .62, 1.16); oe = max(ea.dep(q, Z0 + d) for q in lin(1.0, 4.9, 27) for d in (-.08, 0, .08)) + .030; os_ = max(so.dep(q, Z0) for q in lin(.45, .85, 5)) + .030; hs = lin(Z0 + .085, Z0 - .085, 8)
    r.put("jbox", frame(ea.at(.95, Z0, oe - .030), ea.u, Z_), 1.5); b.box(ea.at(.95, Z0, (oe - .030) / 2), (oe - .030, .24, .18), "dark", .003)
    for i, ((rr, m), z) in enumerate(zip(spec, hs)):                                          # 분전함 아래 → 모서리 → 오른쪽 벽 → 접속함
        x = .45 + i * .046; b.gland(so.at(x, .80, ds + .085), -Z_, rr); b.cable([so.at(x, .80, ds + .085), so.at(x, .70, ds + .080), so.at(x - .01, z + .10, os_ + .02), so.at(x - .06 if x > .5 else x - .03, z + .015, os_), V(2 - oe - .06, 15.4 + os_ + .015, F + z), V(2 - oe, 15.4 + os_ + .12, F + z)] + [ea.at(q, z, oe) for q in (4.6, 4.05, 3.5, 2.95, 2.4, 1.85, 1.35, 1.09)], rr, m, .007, 7, .002, 4); b.gland(ea.at(1.083, z, oe), ea.u, rr)
    R3 = Matrix((ea.u, Z_, ea.n)).transposed()
    for q in (4.6, 4.05, 3.5, 2.95, 2.4, 1.85, 1.35):                                         # 안장쇠: 벽에서 나온 받침과 누르는 띠
        d = ea.dep(q, Z0); b.box(ea.at(q, Z0, (d + oe - .012) / 2), (.030, .235, max(.004, oe - .012 - d)), "dark", .002, R3); b.box(ea.at(q, Z0, oe + .013), (.020, .235, .003), "steel", .001, R3); [(b.box(ea.at(q, Z0 + sg * .116, oe), (.020, .003, .028), "steel", 0, R3), b.lathe(ea.at(q, Z0 + sg * .108, oe + .014), ea.n, [(.006, 0), (.006, .005)], 6, "steel")) for sg in (-1, 1)]
    for i, (rr, m) in enumerate(((.0125, "braid"), (.0125, "braid"), (.0095, "black"))):         # 접속함 → 바닥 → 조작반 옆구리
        q = .95 + (i - 1) * .06; y = 20.8 - q; b.gland(ea.at(q, Z0 - .105, oe + .02), -Z_, rr); b.cable([ea.at(q, Z0 - .105, oe + .02), ea.at(q, Z0 - .20, oe + .03), V(1.62, y, F + .035), V(1.40, y + .02, F + rr + .002), V(1.22, y + .02, F + .05), V(1.105, y + .02, F + .115)], rr, m, 0, 8, 0, 5); b.gland((1.10, y + .02, F + .115), X_, rr); b.box((1.40, y + .02, F + rr), (.020, rr * 2 + .034, rr * 2 + .006), "dark", .002)
    for sg in (-1, 1):                                                                       # 머리 위 조작반 → 천장: 금속관 둘씩
        for y in (19.86, 19.93): c = r.hit((sg * .74, y, 20.75), Z_).z; b.gland((sg * .63, y, 20.90), X_ * sg, .0125, "steel"); b.pipe([(sg * .63, y, 20.90), (sg * .74, y, 20.90), (sg * .74, y, c)], .0125, "steel", .035); b.wall_ring((sg * .74, y, c), -Z_, .0125)
    ow = max(we.dep(q, .30 + d) for q in lin(.42, 2.2, 16) for d in (-.05, 0, .05, .14)) + .060      # 왼쪽 벽 아래: 기기 냉각관. 뒤 벽에서 나와 밸브를 지나 바닥으로
    b.pipe([we.at(.02, .30, ow), we.at(2.35, .30, ow), we.at(2.35, 0, ow)], .038, "paint2", .10); b.wall_ring(we.at(so.dep(3.8, .30), .30, ow), Y_, .038); b.wall_ring(we.at(2.35, 0, ow), Z_, .038); b.flange(we.at(1.72, .30, ow), Y_, .038, "steel", 8); r.put("valve", Matrix.Translation(we.at(1.15, .30, ow)) @ Matrix((Y_, V(0, 0, 1).cross(Y_), Z_)).transposed().to_4x4(), .85); [b.ring(we.at(q, .30, ow), Y_, .038, we.at(q, .30, we.dep(q, .30))) for q in (.62, 1.95)]
    b.pipe([we.at(.02, .44, ow - .03), we.at(2.20, .44, ow - .03), we.at(2.20, 0, ow - .03)], .014, "brass", .05); b.wall_ring(we.at(so.dep(3.8, .44), .44, ow - .03), Y_, .014); b.wall_ring(we.at(2.20, 0, ow - .03), Z_, .014); [b.ring(we.at(q, .44, ow - .03), Y_, .014, we.at(q, .44, we.dep(q, .44))) for q in (.62, 1.35, 1.95)]
    top = 1.90
    we.feed("phone", .56, 1.34, top); we.mount("pull", 1.02, 1.30); so.feed("cage", 1.45, 1.52, top); so.feed("cage", 3.10, 1.52, top)
    [we.mount("foot", q, .13) for q in (.55, 1.75)]; [ea.mount("foot", q, .13) for q in (3.2, 4.4)]
    # ----- 창틀: 기둥을 타고 오른 선이 창 위를 돌아 머리 위 조작반 앞쪽으로 들어간다
    sp2 = [(.0095, "black"), (.008, "cgrey"), (.0095, "black"), (.0065, "cred"), (.008, "black")]; zh = 1.910; fr_ = Wall(r, (-2, 20.8), (2, 20.8), F, C); block = lambda w, q, z, d, u, v: b.box(w.at(q, z, d), (u, v, .012), "dark", .002, Matrix((w.u, Z_, w.n)).transposed())
    of = max(fr_.dep(q, zh) for q in lin(.3, 3.7, 18)) + .014
    for w, mir in ((ea, 0), (we, 1)):                                                         # w의 앞쪽 끝: 동 = s 0, 서 = s 5.4
        S_ = (lambda q: 5.4 - q) if mir else (lambda q: q); sp = 2.80; op = max(w.dep(S_(sp + i), z) for i in (-.05, 0, .05) for z in lin(.55, 1.9, 9)) + .014; oh = max(w.dep(S_(q), zh) for q in lin(.35, 2.7, 14)) + .014
        for i, (rr, m) in enumerate(sp2):
            o = (i - 2) * .024; z = zh + (i - 2) * .018; x_ = lambda d: (2 - d) if not mir else (d - 2); end = (.63 if not mir else -.63); yf = 20.8 - of - rr
            low = [w.at(S_(sp + o), Z0 + .10, oe)] if not mir else [w.at(S_(sp + o), .52, op)]
            b.cable(low + [w.at(S_(sp + o), .75, op + rr), w.at(S_(sp + o), 1.30, op + rr), w.at(S_(sp + o), 1.85, op + rr), w.at(S_(sp + o - .02), z - .02, max(op, oh) + rr), w.at(S_(2.45), z, oh + rr), w.at(S_(1.70), z, oh + rr), w.at(S_(.95), z, oh + rr), w.at(S_(of + .16), z, oh + rr), V(x_(oh + .13), yf, F + z), V((x_(oh) + end) / 2, yf, F + z), V(end * 1.12, yf, F + z), V(end * 1.03, 20.50, F + z + .02), V(end, 20.44 - .012 * i, F + 1.985)], rr, m, .004, 5, .0015, 2)
        for z in (.75, 1.30, 1.85): block(w, S_(sp), z, op + .024, .150, .016); block(w, S_(sp), z, op - .006, .150, .030)
        for q in (2.45, 1.70, .95): block(w, S_(q), zh, oh + .024, .014, .105); block(w, S_(q), zh, oh - .006, .030, .105)
        q = (2 - .30 - oh) * (-1 if mir else 1); block(fr_, q + 2, zh, of + .024, .014, .105); block(fr_, q + 2, zh, of - .006, .030, .105)
        if mir: j = w.mount("jbox", S_(sp), .44, stub=False); [b.gland(w.at(S_(sp + (i - 2) * .024), .52, op), Z_, .008) for i in range(5)]
        # 창 아래: 성에 제거 공기관. 창마다 납작한 분사구 셋
        zd = .775; od = max(w.dep(S_(q), zd) for q in lin(.35, 2.6, 14)) + .034; a, c_ = S_(2.62), S_(.42); b.pipe([w.at(a, zd - .20, od), w.at(a, zd, od), w.at(c_, zd, od), w.at(c_, zd - .20, od)] , .020, "wrap", .05); [b.lathe(w.at(k, zd - .20, od), Z_, [(.030, 0), (.030, .012), (.022, .020)], 12, "steel", (1, 0)) for k in (a, c_)]; [b.box(w.at(k, zd - .24, od - .025), (.10, .10, .09), "dark", .004) for k in (a, c_)]
        for k in (.80, 1.50, 2.20): b.box(w.at(S_(k), zd + .030, od), (.24, .024, .036), "dark", .004, Matrix((w.u, Z_, w.n)).transposed()); b.box(w.at(S_(k), zd + .0425, od), (.21, .001, .012), "black", 0, Matrix((w.u, Z_, w.n)).transposed())
        for k in (1.15, 1.85): b.ring(w.at(S_(k), zd, od), w.u, .020, w.at(S_(k), zd, w.dep(S_(k), zd)))
    # ----- 머리 위 조작반의 매달림: 옆 꺾쇠 넷(방진 고무), 뒤쪽 당김대 둘, 천장으로 들어가는 굵은 선
    for sg in (-1, 1):
        for y in (19.70, 20.30): c = r.hit((sg * .70, y, 20.60), Z_).z; b.box((sg * .640, y, 20.905), (.012, .11, .10), "steel", .002); b.box((sg * .690, y, 20.950), (.105, .11, .010), "steel", .002); b.cyl((sg * .705, y, 20.955), (sg * .705, y, 20.979), .020, 12, "black", .003); b.cyl((sg * .705, y, 20.979), (sg * .705, y, max(c, 20.985)), .008, 8, "steel"); [b.lathe((sg * .646, y + e, 20.89), X_ * sg, [(.009, 0), (.008, .007)], 6, "steel") for e in (-.035, .035)]; b.lathe((sg * .705, y, 20.945), -Z_, [(.011, 0), (.011, .008)], 6, "steel")
        f = r.hit((sg * .50, 19.53, 20.90), -Y_).y; b.box((sg * .50, (f + 19.545) / 2, 20.900), (.050, 19.545 - f, .008), "steel", .001); b.box((sg * .50, f + .004, 20.900), (.10, .008, .085), "steel", .001); b.box((sg * .50, 19.541, 20.900), (.10, .008, .085), "steel", .001); [b.lathe((sg * .50 + e, f + .008, 20.900), Y_, [(.009, 0), (.008, .007)], 6, "steel") for e in (-.034, .034)]
    f = r.hit((0, 19.53, 20.90), -Y_).y; g = r.hit((0, 18.98, 20.90), Y_).y; print("G 보", round(f, 3), round(g, 3)); [b.box((0, y, 20.900), (.42, .008, .075), "dark", .002) for y in (f + .004, g - .004)]; [b.lathe((sx * .195, y, 20.90 + dz), Y_ * sy, [(.007, 0), (.006, .005)], 6, "steel") for sx in (-1, 1) for dz in (-.024, .024) for y, sy in ((f + .008, 1), (g - .008, -1))]
    for i in range(9):
        x = -.16 + i * .040; rr = (.011, .0095, .0125)[i % 3]; m = ("black", "black", "braid", "cgrey", "black", "cred", "black", "cblue", "black")[i]; c = r.hit((x, g - .09, 20.80), Z_).z; b.cable([(x, 19.545, 20.90), (x, (f + 19.545) / 2, 20.888), (x, f, 20.90)], rr, m, 0, 7, 0, 3); [b.gland((x, y, 20.90), Y_ * sy, rr) for y, sy in ((f + .008, 1), (g - .008, -1))]
        b.tube(B.bend([(x, g, 20.90), (x, g - .09, 20.90), (x, g - .09, c)], .06, 6), rr, 8, m)
    c = r.hit((0, g - .09, 20.80), Z_).z; b.box((0, g - .09, c - .004), (.42, .075, .010), "dark", .002)
    c = r.hit((0, 18.65, 20.5), Z_).z; r.put("smoke", frame((0, 18.65, c), X_, -Y_)); return r


def reactor_room(ship):
    """동력실(x ±4.2, y -19.5~-10.62, 높이 5). 전기: 동력로 위 통 → 가로 받침 → 왼쪽 벽 받침 → 분전함 둘 → 앞뒤 벽. 냉각: 동력로 → 오른쪽 벽 본관 둘 → 밸브판 → 바닥."""
    r = Room("reactor", ship, 71); b = r.b; F, C = 6.83, 11.8; yr = -15.1
    we, ea, no, so = Wall(r, (-4.2, -19.5), (-4.2, -10.62), F, C), Wall(r, (4.2, -10.62), (4.2, -19.5), F, C), Wall(r, (-4.2, -10.62), (4.2, -10.62), F, C), Wall(r, (4.2, -19.5), (-4.2, -19.5), F, C)
    # ----- 전기(왼쪽)
    zt, ot = 2.95, .50; s0, s1 = .30, 8.58; we.tray(s0, s1, zt, ot, .30, 9, seed=5); zc = 3.55
    r.tray((-1.45, yr, F + zc), (-3.62, yr, F + zc), .34, C - .05); b.box((-1.22, yr, F + zc + .06), (.16, .46, .26), "paint", .008); [b.lathe((-1.30, yr + sy * .20, F + zc + .06 + sz * .10), -X_, [(.010, 0), (.010, .008)], 6, "steel") for sy in (-1, 1) for sz in (-1, 1)]
    for i in range(7):                                                                       # 동력로에서 나오는 굵은 선: 절반은 앞, 절반은 뒤 벽 받침으로
        y = yr - .135 + i * .045; rr = .0155; o = ot + .02 + (i % 4) * .036 - .05; go = 1 if i > 3 else -1; b.gland((-1.30, y, F + zc + .035), -X_, rr); x = -4.2 + o
        b.cable([(-1.30, y, F + zc + .035), (-1.55, y, F + zc + .024), (-2.10, y, F + zc + .022), (-2.70, y, F + zc + .022), (-3.30, y, F + zc + .022), (x + .10, y, F + zc + .010), (x, y + go * .06, F + zc - .16), (x, y + go * .16, F + zt + .12), (x, y + go * .42, F + zt + .048), (x, y + go * 1.1, F + zt + .046), (x, y + go * 1.8, F + zt + .046)] + ([(x, -12.28 - .05 * (i - 4), F + zt + .046), (x + .02, -12.20 - .05 * (i - 4), F + zt - .04)] if go > 0 else [(x, -18.72 + .05 * i, F + zt + .046), (x + .02, -18.80 + .05 * i, F + zt - .04)]), rr, ("black", "black", "cred", "black", "black", "cblue", "black")[i], .010, 8, .003, 4)
    for n, sd in ((0, .72), (1, 7.36)):                                                      # 분전함 둘: 굵은 선이 위로 들어간다
        d = we.mount("dist", sd, 1.42); top = 1.42 + .36; k = 4 if n == 0 else 3; [r.strut(we.at(sd - .33, q, d - .0215), we.at(sd + .33, q, d - .0215), we.n) for q in (1.20, 1.64)] if d > .05 else None
        for j in range(k):
            i = j if n == 0 else j + 4; x = -4.2 + ot + .02 + (i % 4) * .036 - .03; y0 = (-18.80 + .05 * i) if n == 0 else (-12.20 - .05 * j); y1 = we.at(sd - .12 + j * .08, 0).y; b.cable([(x, y0, F + zt - .04), (x - .04, (y0 + y1) / 2, F + zt - .28), V(-4.2 + d + .10, y1, F + top + .42), V(-4.2 + d + .085, y1, F + top + .14), V(-4.2 + d + .085, y1, F + top)], .0155, ("black", "black", "cred", "black", "black", "cblue", "black")[i], 0, 8, 0, 5); b.gland(V(-4.2 + d + .085, y1, F + top), Z_, .0155)
    for q in (2.35, 6.40): we.feed("cage", q, 2.12, zt - .02, out=ot - .13); r.lamp(we.at(q, 2.05, .75), 4.5, .7)
    for q in (1.45, 4.44, 6.60): we.mount("foot", q, .16)
    we.feed("jbox", 5.55, 1.55, zt - .02, out=ot - .13)
    # ----- 냉각(오른쪽)
    A, D = (2.86, .40, .058), (2.56, .56, .048); ea.main(.12, 8.76, A[0], A[1], A[2], "wrap", every=1.45, tag=None); ea.main(.12, 8.76, D[0], D[1], D[2], "paint2", flanges=(2.75, 6.10), valves=((3.45, .9),), every=1.45, tag=("p.냉각수 →", 5.3))
    for sg, (z, o, rr), m in ((1, A, "wrap"), (-1, D, "paint2")):                              # 동력로 위 통 ↔ 본관
        y = yr + sg * .26; x = 4.2 - o; xb = math.sqrt(1.2 ** 2 - .26 ** 2); b.pipe([(xb, y, F + 3.95), (x, y, F + 3.95), (x, y, F + z)], rr * .92, m, .15); b.wall_ring((xb - .004, y, F + 3.95), X_, rr * .92); b.flange((xb + .22, y, F + 3.95), X_, rr * .92, "steel", 8); b.flange((x, y, F + z + .30), Z_, rr * .92, "steel", 8); b.lathe((x, y, F + z + rr * .4), Z_, [(rr + .012, 0), (rr + .012, rr * .8), (rr + .002, rr * 1.3)], 16, "steel", (0, 0)); [(b.cyl((q, y, F + 3.95 + rr), (q, y, C - .02), .006, 6, "steel"), b.lathe((q - .010, y, F + 3.95), X_, [(rr * .92 + .001, 0), (rr * .92 + .005, 0), (rr * .92 + .005, .020), (rr * .92 + .001, .020)], 16, "dark", (0, 0))) for q in (2.0, 3.1)]
    ea.manifold(1.45, 1.36, D[0], D[1], [D]); ea.manifold(7.65, 1.36, D[0], D[1], [D])
    for q in (2.55, 6.45): d = ea.mount("cage", q, 2.08, stub=False); b.pipe([ea.at(q, 2.19, d + .026), ea.at(q, 2.34, d + .026), ea.at(q, 3.02, d + .026), ea.at(q, 3.10, .10)], .008, "steel", .03) if d < .30 else None; b.gland(ea.at(q, 2.18, d + .026), Z_, .008, "steel"); r.lamp(ea.at(q, 2.0, .75), 4.5, .7)
    for q in (2.4, 4.44, 6.55): ea.mount("foot", q, .16)
    # ----- 앞뒤 벽: 문 옆 손 닿는 것
    no.mount("lockpanel", 2.55, 1.42); so.mount("phone", 2.45, 1.38); so.mount("pull", 6.02, 1.36); so.mount("socket", 1.35, .82)
    # ----- 바닥
    for x, y in ((2.35, -12.0), (2.35, -18.3)): r.put("drain", Matrix.Translation((x, y, F)))
    for x, y in ((-2.2, -11.6), (2.2, -13.3), (-2.2, -18.7), (2.2, -17.0)): r.put("tiering", Matrix.Translation((x, y, F)))
    r.put("hatch", Matrix.Translation((-2.35, -13.6, F))); r.put("hatch", Matrix.Translation((-2.35, -16.6, F)))
    return r


def four(r, x0, x1, y0, y1, F, C):
    """네모 방의 네 벽: 서, 동, 북, 남. s는 서 = y-y0, 동 = y1-y, 북 = x-x0, 남 = x1-x."""
    return Wall(r, (x0, y0), (x0, y1), F, C), Wall(r, (x1, y1), (x1, y0), F, C), Wall(r, (x0, y1), (x1, y1), F, C), Wall(r, (x1, y0), (x0, y0), F, C)
def smoke(r, x, y, z): c = r.hit((x, y, z), Z_).z; r.put("smoke", frame((x, y, c), X_, -Y_))
def floor_bits(r, F, ties=(), drains=(), hatches=()): [r.put(k, Matrix.Translation((x, y, F))) for k, L in (("tiering", ties), ("drain", drains), ("hatch", hatches)) for x, y in L]


CUT_W, CUT_E = [3., 4.85, 9.7, 12., 15., 18.], [3., 6., 9., 12., 15., 18.]                 # 옆벽 칸 경계(뒤 벽 y -10.5에서 잰 거리). 서쪽 셋째 칸 = 화물문
DOOR = ("W3", "W3U")
def bay(p):
    """격납고 옆벽의 3m 칸 이름. W·E = 서·동, 1(뒤)~7(앞), U = 위 통로. 옆벽이 아니면 빈 이름."""
    return "" if abs(p[0]) < 3.6 else ("W" if p[0] < 0 else "E") + str(1 + sum(p[1] + 10.5 >= c for c in (CUT_W if p[0] < 0 else CUT_E))) + ("U" if p[2] > 9.1 else "")
def bays(r):
    """이어진 메시를 칸마다 나눈다. 3m보다 긴 덩어리(받침, 관, 전선)는 이음매에서 면으로 가르고 나머지는 덩어리째 한 칸에 넣는다."""
    b = r.b; par = list(range(len(b.v)))
    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for f in b.f:
        a = root(f[0])
        for i in f[1:]: par[root(i)] = a
    box = {}
    for i, p in enumerate(b.v): q = box.setdefault(root(i), [list(p), list(p)]); q[0] = [min(x, y) for x, y in zip(q[0], p)]; q[1] = [max(x, y) for x, y in zip(q[1], p)]
    own = {k: None if hi[1] - lo[1] > 2.9 and abs(lo[0] + hi[0]) > 7.2 else bay([(x + y) / 2 for x, y in zip(lo, hi)]) for k, (lo, hi) in box.items()}; out = {}; at_ = 0; soft = set(b.soft)
    for n, f in enumerate(b.f):
        g = own[root(f[0])]; g = bay([sum(b.v[i][k] for i in f) / len(f) for k in range(3)]) if g is None else g; o = out.setdefault(g, (B(1), {})); q, m = o; I = []
        for i in f:
            if i not in m: m[i] = len(q.v); q.v.append(b.v[i])
            I.append(m[i])
        if n in soft: q.soft.append(len(q.f))
        q.mats = b.mats; q.f.append(tuple(I)); q.uv += b.uv[at_:at_ + len(f)]; q.mi.append(b.mi[n]); q.fl.append(b.fl[n]); at_ += len(f)
    r.meshes = [("hangar_" + (g or "run"), q, Matrix.Identity(4)) for g, (q, _) in sorted(out.items())]; r.mgrp = {"hangar_" + g: g for g in out if g}; r.pgrp = [(bay(M.translation), "") for _, M in r.puts]
    for l in r.lights: l["group"] = bay((-l["pos"]["x"], -l["pos"]["z"], l["pos"]["y"]))
def shown(g, when=""): return g not in OPEN and (not when or when in OPEN)


def hangar(ship):
    """격납고 아래층 벽(통로 난간 밑)과 위 통로. 왼쪽 = 전기 받침과 분전함, 오른쪽 = 물·유압 본관과 밸브판."""
    r = Room("hangar", ship, 81); F, C = 5.63, 9.03; we, ea, no, so = four(r, -5.45, 5.45, -10.5, 10.5, F, C); zt, ot = 2.86, .50; we.cuts, ea.cuts = CUT_W, CUT_E
    we.tray(.35, 20.65, zt, ot, .28, 9, seed=6, arm=lambda q: None if q > 9.75 else ot - we.dep(q, zt - .10) if q < 4.8 else 0)
    for sd in (1.55, 19.2): d = we.mount("dist", sd, 1.42); r.b.gland(we.at(sd, 1.78, d + .085), Z_, .0125); [r.b.cable([we.at(sd + o, 1.78, d + .085), we.at(sd + o, 1.92, d + .10), we.at(sd + o * 1.4, zt - .22, ot - .06), we.at(sd + o * 1.4, zt + .02, ot - .04 + o)], .0125, m, 0, 7, 0, 5) for o, m in ((-.09, "black"), (-.045, "cred"), (0, "black"), (.045, "cblue"), (.09, "black"))]; [r.b.gland(we.at(sd + o, 1.78, d + .085), Z_, .0125) for o in (-.09, -.045, .045, .09)]
    for q in (2.45, 13.75, 17.2): we.feed("cage", q, 2.10, zt - .02, out=ot - .12); r.lamp(we.at(q, 2.0, .8), 5, .7) if q in (2.45, 13.75) else None
    we.feed("jbox", 10.3, 1.95, zt - .02, out=ot - .12); we.feed("socket", 14.75, 1.12, zt - .02, out=ot - .12); we.mount("phone", 14.1, 1.38)
    ea.main(.15, 20.85, 2.82, .42, .055, "paint2", flanges=(3.2, 9.4, 15.5), valves=((5.35, .9), (17.3, .9)), every=1.36, tag=("p.← 회수", 8.2)); ea.main(.15, 20.85, 2.58, .56, .040, "wrap", every=1.36)
    ea.manifold(6.45, 1.36, 2.82, .42, [(2.82, .42, .055)]); ea.manifold(19.6, 1.36, 2.82, .42, [(2.82, .42, .055)])
    for q in (2.6, 9.2, 13.4, 17.9): ea.mount("cage", q, 2.10); r.lamp(ea.at(q, 2.0, .8), 5, .7) if q in (2.6, 13.4) else None
    [w.mount("foot", q, .16) for w, L in ((we, (2.1, 16.6)), (ea, (3.4, 7.4, 12.1, 16.1))) for q in L]
    no.mount("lockpanel", 3.40, 1.42); no.mount("pull", 7.55, 1.36); so.mount("phone", 3.05, 1.38); so.mount("pull", 7.95, 1.36)
    floor_bits(r, F, [(sx * 2.6, y) for sx in (-1, 1) for y in (-8.9, -6.6, 5.0, 7.4)], [(-3.1, -6.4), (3.1, 4.4)], [(3.3, -9.3)])
    U = 9.23; wu, eu, nu, su = four(r, -5.45, 5.45, -10.5, 10.5, U, 13.1)                      # 위 통로: 철망등과 발밑등만. 넓은 벽은 비운다
    [(w.mount("cage", q, 2.15), w.mount("foot", q + f, .22) if f else None) for w, L in ((wu, ((2.3, 0), (11.0, 1.4), (16.0, 1.4))), (eu, ((2.8, 1.4), (8.8, 1.4), (14.8, 1.4)))) for q, f in L]; nu.mount("phone", 3.35, 1.38); bays(r)
    for w, piece, z in ((we, "captray", zt + .03), (ea, "cappipe", 2.71)):                    # 칸을 비울 때만 보이는 마감: 받침과 관이 벽으로 들어가는 상자
        for c in w.cuts:
            for sg in (-1, 1): r.puts.append((piece, frame(w.at(c + sg * .055, z, 0), w.u, Z_))); r.pgrp.append((bay(w.at(c + sg * 1.5, z, 0)), bay(w.at(c - sg * 1.5, z, 0))))
    keep = [i for i, g in enumerate(r.pgrp) if g[0] not in DOOR]; r.puts = [r.puts[i] for i in keep]; r.pgrp = [(r.pgrp[i][0], "" if r.pgrp[i][1] in DOOR else r.pgrp[i][1]) for i in keep]; r.meshes = [q for q in r.meshes if r.mgrp.get(q[0], "") not in DOOR]; r.lights = [l for l in r.lights if l["group"] not in DOOR]   # 화물문 자리는 비운다
    return r


def fore(ship):
    """정비소(아래층 앞): 작업대 위 전기, 기계 쪽 공기관."""
    r = Room("fore", ship, 82); F, C = 5.63, 8.95; we, ea, no, so = four(r, -3.6, 3.6, 10.62, 17.0, F, C); zt, ot = 2.72, .42
    we.tray(.30, 6.10, zt, ot, .22, 7, seed=7); no.mount("dist", .60, 1.42)
    d = no.dep(.60, 1.42); [(r.b.gland(no.at(.60 + o, 1.78, d + .085), Z_, .0125), r.b.cable([no.at(.60 + o, 1.78, d + .085), no.at(.60 + o, 1.95, d + .10), no.at(.57 + o * .8, 2.45, .34), no.at(.50 + o * .5, zt + .06, .50), no.at(ot + .03 + o * .5, zt + .035, .85), no.at(ot + .03 + o * .5, zt + .035, 1.6)], .0125, m, 0, 7, 0, 5)) for o, m in ((-.06, "black"), (-.02, "cred"), (.02, "black"), (.06, "cblue"))]
    for q in (1.05, 5.55): we.feed("socket", q, 1.22, zt - .02, out=ot - .09)
    for q in (3.18,): we.feed("cage", q, 2.18, zt - .02, out=ot - .09); r.lamp(we.at(q, 2.1, .7), 4, .7)
    ea.main(.15, 6.2, 2.66, .40, .040, "paint2", flanges=(1.2, 4.9), valves=((3.4, .9),), tag=("p.공기 →", 2.6)); ea.manifold(.75, 1.36, 2.66, .40, [(2.66, .40, .040)]); ea.mount("cage", 4.05, 2.12)
    [w.mount("foot", q, .16) for w, q in ((ea, 3.6), (no, 5.6), (so, 5.4))]; so.mount("phone", 1.75, 1.38); no.mount("pull", 5.35, 1.36); smoke(r, .6, 13.8, F + 2); floor_bits(r, F, [(-1.2, 13.2), (1.2, 15.8)], [(1.5, 13.4)], [(0, 12.3)]); return r


def store(ship):
    """창고: 선반 위 벽에 등과 감지기, 문 옆 전원. 나머지는 비운다."""
    r = Room("store", ship, 83); F, C = 5.63, 8.95; we, ea, no, so = four(r, -3.6, 3.6, 17.12, 20.0, F, C); zt = 2.74
    so.tray(.3, 6.9, zt, .40, .18, 6, seed=8); so.feed("cage", 1.75, 2.15, zt - .02, out=.33); so.feed("cage", 5.45, 2.15, zt - .02, out=.33); so.feed("jbox", 5.05, 1.42, zt - .02, out=.33); so.mount("pull", 2.05, 1.36); so.mount("ext", 1.64, .95); ea.main(.12, 2.76, 2.62, .36, .024, "brass", valves=((1.0, .9),), every=.9); ea.main(.12, 2.76, 2.47, .34, .030, "paint2", flanges=(1.9,), every=.9); r.lamp(so.at(3.6, 2.4, 1.0), 4, .6)
    we.main(.1, 2.75, 2.62, .40, .036, "wrap"); [w.mount("foot", q, .16) for w, q in ((so, 1.9), (so, 5.3))]; smoke(r, .9, 18.5, F + 2); floor_bits(r, F, [(-1.2, 18.0), (1.2, 18.0)], [(.0, 18.6)]); return r


def mess(ship):
    """식당과 침상: 주방으로 가는 물관, 침상 머리맡 등과 꽂이, 문 옆 전화."""
    r = Room("mess", ship, 84); F, C = 9.23, 12.3; we, ea, no, so = four(r, -3.6, 3.6, 10.62, 15.38, F, C); zt = 2.74
    we.tray(.25, 4.5, zt, .36, .18, 6, seed=9); [(we.feed("socket", q, 2.30, zt - .02, out=.30)) for q in (.55, 4.25)]
    ea.main(.12, 4.65, 2.72, .38, .034, "wrap", every=1.2); ea.main(.12, 4.65, 2.58, .36, .022, "brass", valves=((3.0, .9),), every=1.2)
    so.mount("jbox", 5.75, 1.62); so.mount("phone", 5.30, 1.38); no.mount("lockpanel", 5.45, 1.42); so.mount("cage", 5.75, 2.12); r.lamp(so.at(5.75, 2.0, .6), 3.5, .5, (1, .93, .84)); no.mount("cage", .75, 2.35)
    [r.put("bunkkit", M) for M in ship.all("bunk", (-3.6, 10.6, 9), (3.6, 15.4, 12))]; g = r.top((3.0, 10.80), F + 2.45); pq = ea.at(4.30, 2.58, .36); r.b.lathe(pq - Z_ * .018, -Z_, [(.030, 0), (.030, .016), (.020, .026)], 8, "steel"); r.b.pipe([pq, V(pq.x, pq.y, g + .16), V(3.0, 10.80, g + .16), V(3.0, 10.80, g)], .014, "brass", .05); r.b.gland((3.0, 10.80, g), Z_, .014); [w.mount("foot", q, .16) for w, q in ((so, 5.5), (no, 2.05), (no, 5.2))]; smoke(r, .9, 13.8, F + 2); smoke(r, -1.4, 11.9, F + 2); floor_bits(r, F, (), [(.55, 11.6)], [(-.6, 14.3)]); return r


def cryo(ship):
    """동면실: 동면기 다섯으로 가는 냉각 본관과 갈래, 뒤 벽 분전함."""
    r = Room("cryo", ship, 85); F, C = 9.23, 12.3; we, ea, no, so = four(r, -3.6, 3.6, 19.02, 21.7, F, C); b = r.b
    no.main(.12, 7.08, 2.74, .46, .050, "wrap", every=1.25, tag=("p.냉각수 →", 5.6)); no.main(.12, 7.08, 2.54, .52, .030, "paint2", flanges=(1.7, 4.25), every=1.25)
    for x in (-2.5, -1.25, 0, 1.25, 2.5):                                                    # 갈래 둘씩: 본관 → 동면기 머리(높이는 재서 맞춘다)
        for sg, (z, o, rr), m in ((-1, (2.74, .46, .050), "braid"), (1, (2.54, .52, .030), "steel")): q = x + 3.6 + sg * .07; top = r.top((x + sg * .07, 20.9), F + 2.45); b.lathe(no.at(q, z - rr + .004, o), -Z_, [(.026, 0), (.026, .018), (.018, .028)], 8, "steel"); b.cable([no.at(q, z - rr, o), no.at(q, z - rr - .06, o), no.at(q, (z + top - F) / 2, .66), V(x + sg * .07, 20.9, top + .07), V(x + sg * .07, 20.9, top)], .013, m, 0, 8, 0, 5); b.gland((x + sg * .07, 20.9, top), Z_, .013, "steel")
    so.tray(.25, 6.95, 2.74, .36, .18, 6, seed=11); so.feed("jbox", 1.74, 1.50, 2.72, out=.30); so.mount("lockpanel", 5.45, 1.42); so.mount("pull", 5.45, 1.02); ea.mount("cage", .55, 2.2); we.mount("cage", 2.1, 2.2); r.lamp((0, 20.0, F + 2.4), 4, .5)
    [so.mount("foot", q, .16) for q in (2.05, 5.15)]; smoke(r, .9, 19.9, F + 2); floor_bits(r, F, (), [(-.7, 19.9)]); return r


def aft(ship):
    """재생·수경실: 물통 셋에서 나온 관이 밸브판을 지나 재배대로 간다."""
    r = Room("aft", ship, 86); F, C = 6.83, 10.0; we, ea, no, so = four(r, -3.6, 3.6, -26.0, -19.62, F, C)
    we.main(.12, 6.28, 2.70, .40, .050, "paint2", flanges=(.9, 5.5), valves=((3.1, .9),), tag=("p.← 회수", 4.6)); we.main(.12, 6.28, 2.52, .52, .036, "brass"); ea.main(.12, 6.28, 2.70, .38, .036, "paint2", flanges=(3.2,)); so.manifold(5.95, 1.36, 2.56, .40, [(2.56, .40, .040)]) ; so.main(.12, 7.08, 2.56, .40, .040, "paint2", tag=("p.난방 →", 3.2))
    no.mount("dist", 1.35, 1.42); d = no.dep(1.35, 1.42); [(r.b.gland(no.at(1.35 + o, 1.78, d + .085), Z_, .0125), r.b.pipe([no.at(1.35 + o, 1.78, d + .085), no.at(1.35 + o, r.hit(no.at(1.35 + o, 1.9, d + .085), Z_).z - F, d + .085)], .0125, "steel")) for o in (-.08, 0, .08)]
    no.mount("phone", 5.45, 1.38); no.mount("cage", 5.45, 2.15); no.mount("cage", 1.95, 2.15); so.mount("cage", 3.6, 2.1); r.lamp(no.at(5.45, 2.05, .6), 3.5, .5); [no.mount("foot", q, .16) for q in (2.05, 5.15)]; smoke(r, -.9, -20.6, F + 2); floor_bits(r, F, (), [(-1.2, -21.4), (1.5, -22.5)], [(-1.2, -24.6)]); return r


def airlock(ship):
    """에어록: 압력을 맞추는 공기관과 밸브, 양쪽 문 옆 상태판."""
    r = Room("airlock", ship, 87); F, C = 9.23, 11.7; we, ea, no, so = four(r, 3.72, 6.6, 15.7, 18.7, F, C)
    so.main(.10, 2.78, 2.20, .40, .036, "paint2", valves=((1.9, .9),), tag=("p.공기 →", 1.0)); [(w.mount("lockpanel", .40, 1.45), w.mount("pull", .40, .92, stub=False)) for w in (we, ea)];                # 문 단추(반대쪽 기둥)를 가리지 않는다
    [w.mount("foot", q, .16) for w, q in ((no, .35), (so, 2.55))]; no.mount("cage", 1.44, 2.12); r.lamp(no.at(1.44, 2.0, .6), 3, .5); floor_bits(r, F, [(4.2, 16.6), (6.1, 17.9)], [(5.16, 17.2)]); return r


def hab(ship):
    """떨어지는 거주 모듈(x ±3.0, y -6.1~5.0). 접속함에서 나온 선이 침상 등과 꽂이로 간다."""
    H = ship.world("Hab").translation; r = Room("hab", ship, 88); r.parent = "Hab"; F, C = H.z + 2.47, H.z + 5.5; we, ea, no, so = four(r, H.x - 3.0, H.x + 3.0, H.y - 6.1, H.y + 5.0, F, C); zt = 2.62
    we.tray(.25, 10.8, zt, .36, .18, 6, seed=10); ea.main(.12, 10.95, 2.44, .34, .034, "wrap", every=1.5); ea.tray(.25, 10.8, zt, .36, .18, 5, seed=12); [r.put("bunkkit", M) for M in ship.all("bunk", H + V(-3.2, -6.2, 2), H + V(3.2, 5.1, 5.6))]; no.mount("ext", 4.75, .80); we.main(8.1, 10.95, 2.36, .30, .016, "brass", valves=((8.6, .9),), every=.9); g = r.top((H.x - 2.62, H.y + 3.0), F + 2.25); q = we.at(9.1, 2.36, .30); r.b.lathe(q - Z_ * .012, -Z_, [(.024, 0), (.024, .014), (.016, .022)], 8, "steel"); r.b.pipe([q, V(q.x, q.y, g + .10), V(H.x - 2.62, H.y + 3.0, g + .10), V(H.x - 2.62, H.y + 3.0, g)], .010, "brass", .035); r.b.gland((H.x - 2.62, H.y + 3.0, g), Z_, .010); no.mount("dist", .75, 1.42); d = no.dep(.75, 1.42); [(r.b.gland(no.at(.75 + o, 1.78, d + .085), Z_, .0125), r.b.cable([no.at(.75 + o, 1.78, d + .085), no.at(.75 + o, 1.95, d + .10), no.at(.60 + o, 2.40, .40), no.at(.36 + o * .6, zt + .035, .75), no.at(.36 + o * .6, zt + .035, 1.5)], .0125, m, 0, 7, 0, 5)) for o, m in ((-.06, "black"), (0, "cred"), (.06, "black"))]
    [we.feed("socket", q, 2.12, zt - .02, out=.30) for q in (.35, 5.05)]; we.feed("cage", 5.75, 2.02, zt - .02, out=.30); ea.mount("cage", 5.2, 2.05); no.mount("lockpanel", 4.55, 1.42); no.mount("pull", 4.95, 1.36); [no.mount("foot", q, .16) for q in (1.3, 4.6)]; smoke(r, H.x + .7, H.y - .4, F + 1.6); return r


# 방: (불러올 상자 아래, 위, 만드는 함수, 미리보기에서 빼는 옛 조각)
ROOMS = dict(bridge=((-2.6, 15, 18.5), (2.6, 21.2, 21.6), bridge, ("helm.537", "chair.538", "chair.539", "CallHigh")), lobby=((-3.7, 15.3, 9), (3.75, 19.1, 12.6), lobby, ("CallLow",)), reactor=((-4.7, -19.6, 6.5), (4.7, -10.45, 12), reactor_room, ()),
    hangar=((-5.6, -10.6, 5.3), (5.6, 10.6, 13.6), hangar, ()), fore=((-3.8, 10.45, 5.3), (3.8, 17.05, 9), fore, ()), store=((-3.8, 17.06, 5.3), (3.8, 20.2, 9), store, ()), mess=((-3.8, 10.45, 9), (3.8, 15.45, 12.6), mess, ()), cryo=((-3.8, 18.95, 9), (3.8, 21.9, 12.6), cryo, ()), aft=((-3.8, -26.2, 6.5), (3.8, -19.55, 10.4), aft, ()), airlock=((3.7, 15.6, 9), (6.95, 18.8, 12), airlock, ()), hab=None)
H_ = Matrix.Translation((0, 20.15, 18.93)); hp = lambda x, y, z: tuple(H_ @ Vector((x, y, z)))
CUTS = dict(bridge=((0, 18.75, 20.55), (0, 20.4, 19.98), 75), bridge_L=(hp(-.75, -.78, 1.50), hp(-.62, .0, .86), 60), bridge_C=(hp(.12, -.62, 1.40), hp(0, .02, .88), 60), bridge_R=(hp(.75, -.78, 1.50), hp(.62, 0, .86), 60),
    bridge_near=(hp(-.80, -.55, 1.12), hp(-.86, -.20, .80), 60), bridge_near2=(hp(.30, -.30, 1.25), hp(.2, .06, .98), 60), bridge_over=((0, 19.35, 20.5), (0, 20.1, 20.72), 80), bridge_hand=(hp(-.42, -.72, 1.34), hp(-.86, -.22, .82), 60), bridge_seat=((-.10, 18.45, 20.45), (-.78, 19.10, 19.65), 75), bridge_seatF=((-.05, 19.62, 20.35), (-.80, 18.95, 19.75), 75), bridge_ped=((-1.0, 18.35, 20.45), (-1.66, 18.6, 19.85), 70), bridge_hang=((.95, 19.15, 20.42), (.05, 19.62, 20.92), 80), bridge_win=((-.3, 19.3, 20.45), (1.75, 20.7, 20.75), 80), bridge_post=((-.3, 18.9, 20.35), (1.95, 18.6, 20.2), 80), bridge_low=((.3, 18.2, 19.9), (0, 19.9, 19.4), 70), bridge_wide=((-1.35, 16.3, 20.55), (.5, 20.4, 19.8), 80), bridge_E=((-.2, 18.4, 20.5), (2.0, 17.0, 19.4), 80), bridge_W=((.3, 18.4, 20.5), (-2.0, 16.6, 19.5), 80),
    reactor=((0, -11.4, 8.48), (-.6, -16, 8.7), 80), reactor_W=((-1.9, -13.2, 8.48), (-4.2, -11.6, 8.5), 75), reactor_W2=((-1.7, -16.6, 8.48), (-3.4, -14.8, 10.2), 80), reactor_E=((1.7, -13.4, 8.48), (4.2, -11.9, 8.6), 75), reactor_E2=((1.9, -18.6, 8.48), (3.6, -14.6, 9.7), 80), reactor_near=((3.0, -12.5, 8.4), (4.1, -11.95, 8.2), 60),
    hangar=((-3.3, -9.6, 7.28), (-4.6, 2, 7.6), 80), hangar_E=((3.4, 7.6, 7.28), (5.4, 3.0, 7.5), 80), hangar_W=((-3.4, 7.6, 7.28), (-5.4, 9.2, 7.3), 75), hangar_door=((2.2, -1.2, 7.28), (-5.4, -4.2, 7.7), 84), hangar_aft=((-1.0, -4.5, 7.28), (-5.4, -9.2, 7.6), 80), fore=((1.6, 11.2, 7.28), (-2.4, 15.5, 7.2), 80), fore_E=((-1.0, 13.6, 7.28), (3.6, 15.6, 7.4), 75), store=((.4, 19.0, 7.28), (-1.6, 17.1, 7.3), 80), mess=((.3, 11.0, 10.88), (3.0, 15.0, 10.9), 80), store_E=((.4, 18.9, 7.28), (2.1, 17.15, 6.75), 78), cryo_SW=((-1.6, 20.1, 10.88), (-2.9, 19.0, 10.3), 78), mess_bunk=((-1.35, 13.1, 10.75), (-2.9, 14.5, 10.45), 75), mess_near=((.9, 12.2, 10.88), (3.0, 10.75, 11.2), 75), mess_S=((-.6, 14.6, 10.88), (-2.0, 10.6, 10.9), 80), cryo=((-2.6, 19.4, 10.88), (1.6, 21.6, 11.2), 80), cryo_S=((1.0, 20.2, 10.88), (3.0, 19.0, 10.8), 80), aft=((1.5, -20.1, 8.48), (-2.2, -26, 8.6), 80), airlock_E=((4.6, 16.7, 10.88), (6.6, 18.2, 10.5), 80), airlock_W=((5.9, 17.5, 10.88), (3.7, 16.0, 10.5), 80), airlock=((4.0, 17.9, 10.88), (6.3, 15.9, 10.8), 80),
    lobby=((.6, 17.2, 10.88), (3.4, 17.3, 10.7), 75), lobby_N=((2.3, 16.7, 10.88), (2.45, 18.9, 10.80), 75), lobby_S=((2.6, 17.9, 10.88), (2.75, 15.5, 10.9), 75), lobby_near=((2.35, 18.10, 10.95), (2.05, 18.75, 10.75), 60), lobby_near2=((3.05, 16.25, 10.75), (3.2, 15.6, 10.62), 60), lobby_up=((1.6, 17.0, 10.88), (2.6, 17.4, 12.1), 80))
HANDS = dict(bridge_hand=(hp(-.955, -.262, .800), (-.55, .60, -.50), (-.5, -.3, .6)))


def room_box(S, name):
    if ROOMS[name]: return ROOMS[name]
    h = S.world("Hab").translation; return tuple(h + V(-3.3, -6.4, 2.2)), tuple(h + V(3.3, 5.15, 5.8)), hab, ()
def open_ship(tex, res=(1600, 96)): ATL.update(json.load(open(f"{tex}/atlas.json", encoding="utf8"))); bpy.ops.wm.read_factory_settings(use_empty=True); setup(res); return Ship()
def view(tex, out, cuts, wid=1600, spp=96):
    """컷 이름 = 방[_자리]. 뒤에 !를 붙이면 세부 없이(지금 게임) 그린다."""
    os.makedirs(out, exist_ok=True); S = open_ship(tex, (wid, spp)); old = any(c.endswith("!") for c in cuts); cuts = [c.rstrip("!") for c in cuts]; pcs = {}; add = lambda n, me, M: (lambda o: (setattr(o, "matrix_world", M), bpy.context.scene.collection.objects.link(o)))(bpy.data.objects.new(n, me))
    for name in dict.fromkeys(c.split("_")[0] for c in cuts):
        lo, hi, fn, skip = room_box(S, name); S.build(lo, hi, () if old else skip); bpy.context.view_layer.update()
        if old: continue
        try: r = fn(S)
        except Exception: import traceback; print("G 실패", name, traceback.format_exc().replace("\n", " | ")[-700:]); cuts = [c for c in cuts if c.split("_")[0] != name]; continue
        r.meshes = [q for q in r.meshes if shown(r.mgrp.get(q[0], ""))]; r.lights = [l for l in r.lights if shown(l.get("group", ""))]
        if r.pgrp: r.puts = [q for q, g in zip(r.puts, r.pgrp) if shown(*g)]
        t = {n: b.tris() for n, b, M in r.meshes}; [add(n, b.mesh(n), M) for n, b, M in r.meshes]
        for i, q in enumerate(r.lights): l = bpy.data.lights.new(f"fill{i}", "POINT"); l.energy = q["intensity"] * 11; l.color = tuple(q["color"][k] for k in "rgb"); l.shadow_soft_size = .08; o = bpy.data.objects.new(l.name, l); o.location = (-q["pos"]["x"], -q["pos"]["z"], q["pos"]["y"]); bpy.context.scene.collection.objects.link(o)
        for p, _ in r.puts:
            if p not in pcs: q = PIECES[p](); pcs[p] = (q.mesh("D_" + p), q.tris())
        [add(f"{name}_{p}{i}", pcs[p][0], M) for i, (p, M) in enumerate(r.puts)]; print("G 삼각형", name, t, "조각", len(r.puts), sum(pcs[p][1] for p, _ in r.puts), "합", sum(t.values()) + sum(pcs[p][1] for p, _ in r.puts))
    for m in list(bpy.data.materials): shader(m.name.split(".")[0], tex) if "." not in m.name else None
    for o in bpy.data.objects:                                                               # 가져온 재질의 겹친 이름을 하나로
        if o.type == "MESH":
            for i, m in enumerate(o.data.materials):
                if m and "." in m.name: o.data.materials[i] = bpy.data.materials.get(m.name.split(".")[0]) or shader(m.name.split(".")[0], tex)
    for c in cuts:
        if c in HANDS: hand(*HANDS[c])
        if c.startswith("hab"): h = S.world("Hab").translation; CUTS.update(hab=(h + V(-.3, 4.3, 4.1), h + V(-1.4, -6, 3.9), 80), hab_N=(h + V(.6, -.6, 4.1), h + V(-1.2, 5, 3.9), 80))
        shot(c + ("_old" if old else ""), *CUTS[c][:2], out, CUTS[c][2])


def export(tex, out):
    """메시는 원점 = 배 원점(조각은 제 원점), 자리는 Unity 로컬로 적는다."""
    S = open_ship(tex); os.makedirs(out, exist_ok=True); J = dict(rooms=[], meshes=[]); M_ = {}; T = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    def node(name, mesh, M):
        l, q, s = M.decompose(); return dict(name=name, mesh=mesh, pos=dict(x=-l.x, y=l.z, z=-l.y), rot=dict(x=q.x, y=-q.z, z=q.y, w=q.w), scale=dict(x=s.x, y=s.z, z=s.y))
    def keep(n, b): M_[n] = b.mesh(n); J["meshes"].append(dict(name=n, mats=b.mats, tris=b.tris()))
    for name in ROOMS:
        lo, hi, fn, skip = room_box(S, name);         S.made.clear(); S._n = 0; S.build(lo, hi, skip); bpy.context.view_layer.update(); r = fn(S); P = S.world(r.parent).inverted(); [keep(n, b) for n, b, _ in r.meshes]
        for p, _ in r.puts:
            if "D_" + p not in M_: keep("D_" + p, PIECES[p]())
        J["rooms"].append(dict(name=name, parent=r.parent, hide=r.hide, nodes=[dict(node(n, n, P @ M), group=r.mgrp.get(n, "")) for n, _, M in r.meshes], pieces=[dict(node(f"{p}.{i}", "D_" + p, P @ M), **dict(zip(("group", "when"), r.pgrp[i] if r.pgrp else ("", "")))) for i, (p, M) in enumerate(r.puts)], lights=r.lights))
    bpy.ops.object.select_all(action="DESELECT")
    for n, m in M_.items(): o = bpy.data.objects.new("M_" + n, m); bpy.context.scene.collection.objects.link(o); o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=f"{out}/ship_detail.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
    json.dump(J, open(f"{out}/ship_detail.json", "w", encoding="utf8"), ensure_ascii=False); T = {m["name"]: m["tris"] for m in J["meshes"]}
    for r in J["rooms"]: print("G 방", r["name"], "메시", sum(T[n["mesh"]] for n in r["nodes"]), "조각", len(r["pieces"]), sum(T[n["mesh"]] for n in r["pieces"] if not n["when"]))


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    if a[0] == "view": view(a[1], a[2], a[3].split(","), *(int(x) for x in a[4:6]))
    if a[0] == "export": export(a[1], a[2])
