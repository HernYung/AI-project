"""강화복의 한글 표지: python worksuit_decals.py 폴더 → {폴더}/decals_kr.png (2048, 가로 4 × 세로 8칸). 글자가 든 칸만 surface_kit.decal_atlas()의 영어 칸을 대신한다. 번호와 그림 표식은 그대로 둔다.
글꼴: Noto Sans KR(OFL)의 획을 판박이처럼 끊어 쓴다."""
import sys, numpy as np; from PIL import Image, ImageDraw, ImageFont
KR = {8: "밟지 마시오", 9: "들어 올림", 10: "고온", 12: "배기", 13: "잠금", 14: "공기", 15: "접근 금지", 16: "당김", 17: "연료", 18: "최대 80", 19: "밀폐 4"}
FONT = "C:/Windows/Fonts/NotoSansKR-VF.ttf"
def main(out):
    A = Image.new("L", (2048, 2048), 0); d = ImageDraw.Draw(A)
    for k, s in KR.items():
        r, c = divmod(k, 4); n = len(s); px = 176 if n <= 2 else 150 if n <= 4 else 112 if n <= 5 else 92; f = ImageFont.truetype(FONT, px); f.set_variation_by_axes([700]); x, y = c * 512 + 256, r * 256 + 128
        gap = px * .06; w = sum(f.getlength(q) for q in s) + gap * (n - 1); q = x - w / 2; b = f.getbbox("잠"); yy = y - (b[1] + b[3]) / 2
        for ch in s: d.text((q, yy), ch, 255, f); q += f.getlength(ch) + gap
        if n <= 2: d.rectangle((x - w / 2, y + px * .56, x + w / 2, y + px * .56 + 8), fill=255)
        if n <= 2: [d.rectangle((x + t * w * .235 - 2.5, y - 100, x + t * w * .235 + 2.5, y + 86), fill=0) for t in (-1, 1)]                # 판박이 틀의 이음 자국
    f = ImageFont.truetype(FONT, 168); f.set_variation_by_axes([800]); d.text((2 * 512 + 256, 118), "A-3", 255, f, anchor="mm"); d.rectangle((2 * 512 + 96, 212, 2 * 512 + 416, 222), fill=255)      # 어깨 부대 번호: 둥근 3이라야 뒤집힌 E로 보이지 않는다
    x, y = 3 * 512, 2 * 256; [d.polygon([(x + 96 + i * 74, y + 196), (x + 134 + i * 74, y + 196), (x + 178 + i * 74, y + 60), (x + 140 + i * 74, y + 60)], fill=255) for i in range(4)]; d.rectangle((x + 60, y + 60, x + 74, y + 196), fill=255)      # 아래팔: 글자 없는 빗금 표식
    A = A.transpose(Image.FLIP_TOP_BOTTOM) if 0 else A; A.save(out + "/decals_kr.png"); return A
if __name__ == "__main__": A = main(sys.argv[1]); A.crop((0, 512, 2048, 1280)).resize((1024, 384)).save(sys.argv[1] + "/_v.png")
