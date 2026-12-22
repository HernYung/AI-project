"""외판 조각·중계탑 재질 텍스처와 계기판 화면 아틀라스를 만든다. 크레딧을 쓰지 않는다.
사용: python ship_textures.py ambientCG폴더 출력폴더
- ShipPaint: PaintedMetal012(흰 칠). 벗겨진 얼룩의 대비를 낮추고, 판 이음매·리벳(높이 → 노멀)을 그려 넣는다.
- ShipBurnt: MetalPlates013(녹슨 강판). 어두운 외장, 바닥, 그을린 부분에 색만 바꿔 쓴다.
- ShipHazard: PaintedMetal016(경고 줄무늬).
- 각 세트: _color.jpg, _normal.jpg, _metallic.png(R 금속성, A 매끈함 = 1 - 거칠기)
- Screens.png: 4×2 칸 계기판 화면. ship_kit.py의 화면 칸 순서와 같고, ship_to_unity.py가 가져간다."""
import sys, os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
SETS = dict(ShipPaint="PaintedMetal012", ShipBurnt="MetalPlates013", ShipHazard="PaintedMetal016")


def load(s, k, mode="RGB"):
    return Image.open(f"{SRC}/{s}/{s}_2K-JPG_{k}.jpg").convert(mode)


def panels(n=1024, seed=3):
    """이음매 있는 판 무늬(가장자리가 이어지는 1장). 판마다 밝기가 조금씩 다르고 이음매를 따라 리벳이 있다. 높이, 판 밝기를 돌려준다."""
    r = random.Random(seed); hgt = np.zeros((n, n), np.float32); tone = np.ones((n, n), np.float32)
    def split(x0, y0, x1, y1, d):
        w, h = x1 - x0, y1 - y0
        if d > 4 or (max(w, h) < n * .3 and r.random() < .35) or max(w, h) < n * .14:
            tone[y0:y1, x0:x1] = 1 + r.uniform(-.05, .05); return
        if w >= h: c = x0 + int(w * r.choice((.5, .5, .33, .67))); split(x0, y0, c, y1, d + 1); split(c, y0, x1, y1, d + 1)
        else: c = y0 + int(h * r.choice((.5, .5, .33, .67))); split(x0, y0, x1, c, d + 1); split(x0, c, x1, y1, d + 1)
    split(0, 0, n, n, 0)
    edge = (np.abs(np.diff(tone, axis=0, append=tone[:1])) > 1e-4) | (np.abs(np.diff(tone, axis=0, prepend=tone[-1:])) > 1e-4)
    edge |= (np.abs(np.diff(tone, axis=1, append=tone[:, :1])) > 1e-4) | (np.abs(np.diff(tone, axis=1, prepend=tone[:, -1:])) > 1e-4)
    edge[0, :] = edge[:, 0] = True
    seam = np.asarray(Image.fromarray((edge * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
    hgt -= seam
    ys, xs = np.nonzero(edge[::18, ::18])
    for y, x in zip(ys * 18, xs * 18):
        if r.random() < .5: continue
        for dy, dx in ((7, 0), (-7, 0), (0, 7), (0, -7)):
            yy, xx = (y + dy) % n, (x + dx) % n
            if not edge[yy, xx]:
                Y, X = np.ogrid[-4:5, -4:5]; d = np.clip(1 - (X * X + Y * Y) / 16, 0, 1); hgt[np.ix_(np.arange(yy - 4, yy + 5) % n, np.arange(xx - 4, xx + 5) % n)] += d * .6; break
    return hgt, tone, seam


def normal_from(h, k=3.0):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1); return np.stack([-gx * nz, gy * nz, nz], -1)


for name, s in SETS.items():
    c = np.asarray(load(s, "Color").resize((1024, 1024), Image.LANCZOS), np.float32)
    nrm = np.asarray(load(s, "NormalGL").resize((1024, 1024), Image.LANCZOS), np.float32) / 127.5 - 1
    m = np.asarray(load(s, "Metalness", "L").resize((1024, 1024), Image.LANCZOS), np.float32); rgh = np.asarray(load(s, "Roughness", "L").resize((1024, 1024), Image.LANCZOS), np.float32)
    if name == "ShipPaint":                                                    # 흰 칠: 얼룩을 옅게 하고 판 이음매와 리벳을 넣는다
        blur = np.asarray(Image.fromarray(c.astype(np.uint8)).filter(ImageFilter.GaussianBlur(40)), np.float32)
        c = blur.mean((0, 1)) + (c - blur) * .3
        h, tone, seam = panels()
        c = c * tone[..., None] * (1 - .3 * seam[..., None])
        pn = normal_from(h * 1.4); nrm = pn + nrm * np.array([.35, .35, 0]); nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
        rgh = rgh * .8 + seam * 60
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}_color.jpg", quality=92)
    Image.fromarray(np.clip((nrm + 1) * 127.5, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}_normal.jpg", quality=92)
    rgba = np.stack([m, m, m, 255 - np.clip(rgh, 0, 255)], -1).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(f"{OUT}/{name}_metallic.png")

# ---------- 계기판 화면 ----------
T = 512
atlas = Image.new("RGB", (T * 4, T * 2))
F = lambda n, b=False: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf" if b else "C:/Windows/Fonts/malgun.ttf", n)
MONO = lambda n: ImageFont.truetype("C:/Windows/Fonts/consola.ttf", n)
RED, AMB, CYN, GRN, DIM = (255, 60, 40), (255, 170, 50), (80, 220, 255), (90, 255, 140), (70, 90, 100)
rnd = random.Random(7)


def tile(i, accent, title, lines, draw_extra=None):
    im = Image.new("RGB", (T, T), (4, 8, 10)); d = ImageDraw.Draw(im)
    for y in range(0, T, 4): d.line([(0, y), (T, y)], fill=(8, 14, 17))                      # 주사선
    d.rectangle([10, 10, T - 11, T - 11], outline=tuple(v // 2 for v in accent), width=3)
    d.rectangle([10, 10, T - 11, 74], fill=tuple(v // 4 for v in accent))
    d.text((26, 18), title, font=F(34, True), fill=accent)
    if draw_extra: draw_extra(d)
    y = 96
    for text, col, size in lines:
        d.text((28, y), text, font=F(size, size >= 30), fill=col); y += size + 16
    glow = im.filter(ImageFilter.GaussianBlur(4))
    im = Image.blend(im, glow, 0.35)
    atlas.paste(im, ((i % 4) * T, (i // 4) * T))


def schematic(d):
    ox, oy = 300, 215
    for (x0, y0, x1, y1, bad) in ((0, -170, 60, -110, 0), (-5, -110, 65, -40, 0), (0, -40, 60, 30, 0), (5, 30, 55, 90, 0), (-5, 90, 65, 150, 1), (10, 150, 50, 190, 1)):
        d.rectangle([ox + x0 - 30, oy + y0 + 20, ox + x1 - 30, oy + y1 + 20], outline=RED if bad else CYN, width=3)
    for s in (-1, 1): d.rectangle([ox - 30 + 30 + s * 95 - 18, oy + 60, ox - 30 + 30 + s * 95 + 18, oy + 150], outline=RED if s < 0 else CYN, width=3)
    d.rectangle([40, 462, 56, 478], fill=RED); d.text((64, 454), "손상", font=F(22), fill=DIM); d.rectangle([140, 462, 156, 478], fill=CYN); d.text((164, 454), "정상", font=F(22), fill=DIM)


def wave(d):
    pts = [(28 + x, 330 + int(40 * math.sin(x * .09) * rnd.random() + rnd.gauss(0, 14))) for x in range(0, 456, 3)]
    d.line(pts, fill=AMB, width=2)


def bars(d):
    for k, (lab, v, c) in enumerate((("O₂", .98, GRN), ("기압", .94, GRN), ("온도", .71, AMB), ("수분", .88, GRN))):
        y = 300 + k * 44; d.text((30, y), lab, font=F(22), fill=DIM); d.rectangle([110, y + 6, 470, y + 26], outline=DIM); d.rectangle([110, y + 6, 110 + int(360 * v), y + 26], fill=c)


def pods(d):
    for k in range(6):
        x, y = 40 + (k % 3) * 150, 250 + (k // 3) * 120; bad = k in (2, 4)
        d.rounded_rectangle([x, y, x + 120, y + 96], 12, outline=AMB if bad else CYN, width=3)
        d.text((x + 14, y + 8), f"0{k + 1}", font=MONO(30), fill=AMB if bad else CYN); d.text((x + 14, y + 52), "동력 부족" if bad else "안정", font=F(22), fill=AMB if bad else GRN)


def flat(d):
    pts = [(28 + x, 300 + (int(60 * math.exp(-((x - 80) / 30) ** 2) * math.sin(x * .5)) if x < 160 else 0)) for x in range(0, 456, 2)]
    d.line(pts, fill=RED, width=3); d.line([(28, 300), (484, 300)], fill=DIM, width=1)


def radar(d):
    c = (256, 330)
    for r in (60, 110, 160): d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=(20, 70, 60), width=2)
    d.line([c, (c[0] + 150, c[1] - 60)], fill=GRN, width=3); d.ellipse([c[0] - 6, c[1] - 6, c[0] + 6, c[1] + 6], fill=GRN)


tile(0, RED, "경고 · WARNING", [("주 추진기 출력 없음", RED, 34), ("이륙 불가", RED, 34), ("엔진 손상 · 좌현 포드 이탈", AMB, 24), ("선체 손상 23%", AMB, 24), ("궤도 복귀 경로 없음", DIM, 22)])
tile(1, CYN, "선체 상태", [], schematic)
tile(2, AMB, "통신", [("장거리 통신 어레이 손상", AMB, 28), ("개척단 신호 미확인", RED, 28), ("재시도 0412 · 응답 없음", DIM, 22)], wave)
tile(3, GRN, "생명 유지", [("생명 유지 장치 정상", GRN, 30), ("탑승자 의식 회복 확인", CYN, 24)], bars)
tile(4, CYN, "동면 장치", [("6기 중 6기 수면 유지", CYN, 24), ("해동 불가 · 동력 부족", AMB, 24)], pods)
tile(5, RED, "주 동력로", [("주 동력로 정지", RED, 32), ("보조 전원 31%", AMB, 26)], flat)
tile(6, CYN, "질량 변환 제작기", [("대기 중", CYN, 34), ("사이오닉 에너지 0.0", DIM, 26), ("광석을 투입하십시오", CYN, 24)])
tile(7, GRN, "항법", [("위치: 미등록 행성 표면", GRN, 24), ("개척단 좌표: 불명", AMB, 24)], radar)
atlas.save(f"{OUT}/Screens.png")
print("텍스처 완료", OUT)
