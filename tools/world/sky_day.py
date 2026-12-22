"""낮밤 하늘의 재료를 만든다: 지금 하늘 사진에서 해무리와 달을 빼낸 사진(SkyBase.hdr), 두 달의 무늬(Moons.png), 구름·별구름용 이어지는 잡음(Noise.png).
빼낸 해무리와 달은 셰이더(Resources/Sky/Sky.hlsl)가 같은 식으로 다시 더하므로 한낮(12시)은 지금 사진과 같다. 먼저 make_sky.py가 한 일(색 물들이기, 지평선 정리)을 달만 빼고 똑같이 한다.
사용: python sky_day.py 원본4k.hdr Assets/Resources/Sky [지금 region01_sky.hdr: 있으면 차이를 잰다]"""
import sys, os, math
import numpy as np
from PIL import Image

def load(p):
    b = open(p, 'rb').read(); i = b.index(b'\n\n') + 2; j = b.index(b'\n', i); t = b[i:j].split(); h, w = int(t[1]), int(t[3]); d = np.frombuffer(b[j + 1:], np.uint8)
    if len(d) == h * w * 4: e = d.reshape(h, w, 4)
    else:
        e = np.empty((h, w, 4), np.uint8); k = 0
        for y in range(h):
            k += 4
            for c in range(4):
                x = 0
                while x < w:
                    n = int(d[k]); k += 1
                    if n > 128: e[y, x:x + n - 128, c] = d[k]; k += 1; x += n - 128
                    else: e[y, x:x + n, c] = d[k:k + n]; k += n; x += n
    return (e[..., :3] * np.ldexp(1.0, e[..., 3].astype(int) - 136)[..., None]).astype('f4')

def save(p, a):
    h, w, _ = a.shape; m, x = np.frexp(np.maximum(a.max(-1), 1e-9)); e = np.empty((h, w, 4), np.uint8); e[..., :3] = np.clip(a * (m * 256 / np.maximum(a.max(-1), 1e-9))[..., None] + .5, 0, 255); e[..., 3] = x + 128
    open(p, 'wb').write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n' + f'-Y {h} +X {w}\n'.encode() + e.tobytes())

def half(a): return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
def unit(az, e): az, e = math.radians(az), math.radians(e); return np.array([math.cos(az) * math.cos(e), math.sin(e), math.sin(az) * math.cos(e)])
def grid(h, w):
    U, V = np.meshgrid((np.arange(w) + .5) / w, 1 - (np.arange(h) + .5) / h); lon, el = (.5 - U) * 2 * math.pi, (V - .5) * math.pi
    return el, np.stack([np.cos(lon) * np.cos(el), np.sin(el), np.sin(lon) * np.cos(el)], -1)

SUN = unit(-35.9, 37.9)
# 해무리: 1 + Σ 세기·exp(-각/폭). Sky.hlsl의 Glow()와 같은 값
GLOW = ((3.0, 27.0), (4.2, 4.5), (32.0, 1.2))
def glow(D): a = np.degrees(np.arccos(np.clip(D @ SUN, -1, 1))); return 1 + sum(g * np.exp(-a / s) for g, s in GLOW), a

def noise(n=256):
    rng = np.random.default_rng(11); f = np.fft.fftfreq(n) * n; r = np.hypot(*np.meshgrid(f, f)); r[0, 0] = 1; out = []
    for power, low in ((1.75, 2), (1.35, 5), (2.3, 1), (1.0, 16)):   # 구름 덩어리, 결, 아주 큰 얼룩, 고운 먼지
        s = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * r ** -power * (r >= low)).real; k = s.argsort(None).argsort().reshape(n, n) / (n * n - 1); out.append(k)   # 고르게 펴서 0~1이 같은 넓이를 갖는다
    return np.stack(out, -1)

def moons(n=512):
    """R 큰 달, G 작은 달의 무늬(1.5로 나눈 값). make_sky.py와 같은 난수 순서라 낮에 보이던 무늬 그대로다."""
    rng = np.random.default_rng(3); y, x = np.mgrid[0:n, 0:n]; px, py = (x + .5) / n * 2 - 1, 1 - (y + .5) / n * 2; out = []
    for _ in range(2):
        f = np.ones((n, n))
        for _ in range(90): a, b = rng.uniform(-1, 1, 2); rr = rng.uniform(.02, .16) ** 1.1; d = np.hypot(px - a, py - b) / rr; f += np.where(d < 1, -.16 * (1 - d ** 4), .10 * np.exp(-((d - 1.1) / .16) ** 2))
        for k in range(5): a = rng.uniform(0, 6.28, 2); fr = 2.2 * 1.7 ** k; f += .10 / (k + 1) * np.sin(px * fr * 2 + a[0] + 1.3 * np.sin(py * fr + a[1]))
        out.append(np.clip(f, 0, 1.5) / 1.5)
    return np.stack(out + [np.zeros((n, n))], -1)

if __name__ == '__main__':
    src, dst = sys.argv[1:3]; C = load(src).astype('f8'); h, w, _ = C.shape; el, D = grid(h, w)
    t = np.clip(el / math.radians(50), 0, 1)[..., None]; lum = C.mean(-1, keepdims=True); C = (C * .62 + lum * .38) * ((1 - t) * np.array([1.22, .96, .70]) + t * np.array([1.05, .97, .86]))
    hz = C[(el > 0) & (el < math.radians(4))].mean(0); k = np.clip(el / math.radians(5) + .15, 0, 1)[..., None]; C = C * k + hz * (1 - k)
    C = np.where(C <= .0031308, C * 12.92, 1.055 * np.maximum(C, 1e-9) ** (1 / 2.4) - .055)   # 지금 쓰는 사진은 저장될 때 sRGB 곡선이 한 번 먹었다. 고른 모습이 그것이므로 그대로 따른다
    if len(sys.argv) > 3:
        now = load(sys.argv[3]); a, b = (np.degrees(np.arccos(np.clip(D @ unit(*q), -1, 1))) for q in ((118, 27), (88, 41))); off = (a > 8) & (b > 2.5); print('달 밖에서 지금 사진과의 차이(중앙값, 99%)', np.percentile(np.abs(now - C)[off], [50, 99]).round(4))
    C = half(C); el, D = grid(*C.shape[:2]); g, ang = glow(D)
    far = ang > 75; rows = np.array([np.median(C[y][far[y]], 0) if far[y].any() else [0, 0, 0] for y in range(C.shape[0])]); last = np.maximum.accumulate(np.where(rows[:, 0] > 0, np.arange(len(rows)), 0)); last[last == 0] = np.argmax(rows[:, 0] > 0); base = rows[last][:, None]   # 꼭대기는 모두 해와 가까워 아래 줄을 쓴다
    ratio = (C / np.maximum(base, 1e-3)).mean(-1); up = el > math.radians(6)
    for r in (1, 2, 3, 5, 8, 12, 18, 25, 35, 50, 65, 80): m = up & (np.abs(ang - r) < max(.4, r * .06)); print(f'{r:3d}도 해무리: 사진 {np.median(ratio[m]):.2f} 식 {np.median(g[m]):.2f}')
    clean = C / g[..., None]; cap = np.percentile(clean[(ang > 6) & up].max(-1), 99.9); clean = np.minimum(clean, cap); near = clean[(ang > 6) & (ang < 10)].mean(0); q = np.clip((ang - 3) / 4, 0, 1)[..., None]; clean = near + (clean - near) * q * q * (3 - 2 * q)   # 해가 있던 자리는 둘레 색으로 메운다
    os.makedirs(dst, exist_ok=True)
    save(f'{dst}/SkyBase.hdr', clean.astype('f4')); Image.fromarray((noise() * 255).astype('u1'), 'RGBA').save(f'{dst}/Noise.png'); Image.fromarray((moons() * 255).astype('u1'), 'RGB').save(f'{dst}/Moons.png'); print('지평선색', hz.round(3), '상한', round(float(cap), 2))
