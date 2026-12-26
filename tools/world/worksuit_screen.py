"""손목 화면에 뜨는 그림(글자 없음): python worksuit_screen.py 폴더 → ship/Suit_Screen.png (768 × 1024, 세로). 게임에서는 이 재질(Suit_Screen)의 그림만 바꾸면 실제 값을 보여 줄 수 있다.
위에서부터: 방위 눈금띠, 둘레 탐지기, 가로 막대 넷(그림 표식 + 채운 칸), 심박 꼴의 선."""
import sys, math; import numpy as np; from PIL import Image, ImageDraw, ImageFilter
W, H = 768, 1024; S = 2; HI, MID, LOW = (206, 236, 246), (120, 172, 192), (44, 74, 90)
def main(out):
    im = Image.new("RGB", (W * S, H * S), (7, 14, 20)); d = ImageDraw.Draw(im); L = lambda p, c, w: d.line([(x * S, y * S) for x, y in p], fill=c, width=int(w * S), joint="curve"); R = lambda x0, y0, x1, y1, c: d.rectangle((x0 * S, y0 * S, x1 * S, y1 * S), fill=c); E = lambda x, y, r, c, w: d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), outline=c, width=int(w * S))
    for i in range(25): x = 60 + i * 27; L([(x, 48), (x, 48 + (44 if i % 6 == 0 else 24))], HI if i % 6 == 0 else MID, 6)                # 방위 눈금
    d.polygon([(384 * S, 104 * S), (366 * S, 134 * S), (402 * S, 134 * S)], fill=HI)
    cx, cy = 384, 352; [E(cx, cy, r, c, w) for r, c, w in ((196, MID, 7), (130, LOW, 5), (64, LOW, 5))]; L([(cx - 196, cy), (cx + 196, cy)], LOW, 4); L([(cx, cy - 196), (cx, cy + 196)], LOW, 4)      # 둘레 탐지기
    for a in range(0, 360, 15): q = math.radians(a); r0 = 176 if a % 45 else 164; L([(cx + r0 * math.cos(q), cy + r0 * math.sin(q)), (cx + 196 * math.cos(q), cy + 196 * math.sin(q))], MID, 5)
    d.pieslice(((cx - 190) * S, (cy - 190) * S, (cx + 190) * S, (cy + 190) * S), -78, -40, fill=(28, 58, 72)); q = math.radians(-40); L([(cx, cy), (cx + 190 * math.cos(q), cy + 190 * math.sin(q))], HI, 7)
    for x, y, r in ((84, -96, 13), (-70, 58, 10), (32, 120, 9)): d.ellipse(((cx + x - r) * S, (cy + y - r) * S, (cx + x + r) * S, (cy + y + r) * S), fill=HI)
    d.polygon([(cx * S, (cy - 20) * S), ((cx - 15) * S, (cy + 16) * S), ((cx + 15) * S, (cy + 16) * S)], fill=HI)
    for j, (n, k) in enumerate(((13, 0), (10, 1), (15, 2), (7, 3))):                                                                         # 막대 넷: 공기, 전기, 물, 온도
        y = 600 + j * 66; x = 78
        if k == 0: [E(x + a, y + 18 + b, r, HI, 6) for a, b, r in ((-9, 0, 15), (14, 8, 9))]
        elif k == 1: d.polygon([((x + a) * S, (y + 18 + b) * S) for a, b in ((8, -24), (-14, 4), (-1, 4), (-8, 24), (14, -5), (1, -5))], fill=HI)
        elif k == 2: d.polygon([((x + a) * S, (y + 18 + b) * S) for a, b in ((0, -25), (13, -2), (15, 8), (9, 19), (0, 22), (-9, 19), (-15, 8), (-13, -2))], fill=HI)
        else: L([(x, y - 4), (x, y + 26)], HI, 9); d.ellipse(((x - 11) * S, (y + 18) * S, (x + 11) * S, (y + 40) * S), fill=HI)
        for i in range(18): R(126 + i * 32, y, 126 + i * 32 + 23, y + 36, HI if i < n else LOW)
    y = 926; P = [(56, y), (180, y), (206, y - 22), (232, y), (262, y), (284, y + 26), (312, y - 78), (342, y + 48), (366, y), (450, y), (476, y - 22), (502, y), (532, y), (554, y + 26), (582, y - 78), (612, y + 48), (636, y), (712, y)]; L([(56, y + 62), (712, y + 62)], LOW, 4); L(P, HI, 8)
    im = im.resize((W, H), Image.LANCZOS); g = im.filter(ImageFilter.GaussianBlur(9)); A = np.asarray(im, np.float32) + .35 * np.asarray(g, np.float32); yy = np.arange(H)[:, None, None]; A = A * (1 - .06 * ((yy // 4) % 2)); Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(out + "/ship/Suit_Screen.png")
if __name__ == "__main__": main(sys.argv[1])
