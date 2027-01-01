"""개척지 터와 거기까지의 큰길을 땅에 새긴다. region의 height.r16을 읽어 Source~/colony.bin(고친 땅의 네모)과 colony_road.txt(길의 점)를 쓴다.
실행: python tools/world/colony_land.py  →  Unity에서 ColonySetup.Apply"""
import heapq, os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../game/Assets/World/Region01/Source~')
CX, CZ, FLAT, WIDE, HMAX = 1890, 950, 60, 150, 640.0
raw = np.fromfile(f'{ROOT}/height.r16', '<u2').reshape(2049, 2049) / 65535 * HMAX
def blur(a, s):
    r = int(s * 3); w = np.exp(-(np.arange(-r, r + 1) / s) ** 2 / 2); w /= w.sum(); n = a.shape[0] + 2 * r
    for _ in range(2): f = np.fft.irfft(np.fft.rfft(np.pad(a, ((r, r), (0, 0)), 'edge'), 2 * n, axis=0) * np.fft.rfft(w, 2 * n)[:, None], 2 * n, axis=0); a = f[2 * r:2 * r + a.shape[0]].T
    return a
def ease(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
zz, xx = np.mgrid[0:2049, 0:2049]; d = np.hypot(xx - CX, zz - CZ)
soft = blur(raw, 16) + (raw - blur(raw, 5)) * .6  # 큰 굴곡은 눕히고 잔 결은 남긴다
k = ease((d - FLAT) / (WIDE - FLAT)); near = ease((d - 110) / 90)
pad = round(float(raw[d < FLAT].mean())) - 1.0
land = pad * (1 - k) + (soft * (1 - near) + raw * near) * k
# 길: 관문에서 터 서쪽 문까지, 오르막을 피해서
st = 8; s = blur(land, 4)[::st, ::st]; n = s.shape[0]; a = (1084 // st, 1296 // st); b = (CZ // st, (CX - 62) // st)
cost = np.full((n, n), 1e9); cost[a] = 0; back = {}; q = [(0,) + a]
while q:
    c, z, x = heapq.heappop(q)
    if c > cost[z, x]: continue
    for dz in range(-2, 3):
        for dx in range(-2, 3):
            Z, X = z + dz, x + dx
            if dz == dx == 0 or not (0 <= Z < n and 0 <= X < n) or (abs(dz) == 2 and dx == 0) or (abs(dx) == 2 and dz == 0): continue
            far = st * np.hypot(dz, dx); g = abs(s[Z, X] - s[z, x]) / far; c2 = c + far * (1 + 90 * g * g + (80 * (g - .16) if g > .16 else 0))
            if c2 < cost[Z, X]: cost[Z, X] = c2; back[Z, X] = (z, x); heapq.heappush(q, (c2, Z, X))
p = [b]
while p[-1] != a: p.append(back[p[-1]])
p = np.array([(x * st, z * st) for z, x in p[::-1]], float)
for _ in range(6): r = p.copy(); r[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4; p = r
p = np.r_[p, [[CX - 44, CZ], [CX - 20, CZ]]]
t = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; m = np.arange(0, t[-1], 3); way = np.c_[np.interp(m, t, p[:, 0]), np.interp(m, t, p[:, 1])]
y = land[way[:, 1].round().astype(int), way[:, 0].round().astype(int)]
for _ in range(400): # 길의 기울기를 0.2 아래로 눕힌다
    e = y.copy(); e[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4; y = e
    if np.abs(np.diff(y)).max() < .2 * 3: break
near_d = np.full(raw.shape, 1e9); near_y = np.zeros(raw.shape)
for (x, z), h in zip(way, y):
    i0, i1, j0, j1 = max(0, int(z) - 30), min(2049, int(z) + 31), max(0, int(x) - 30), min(2049, int(x) + 31)
    dd = np.hypot(xx[i0:i1, j0:j1] - x, zz[i0:i1, j0:j1] - z); w = dd < near_d[i0:i1, j0:j1]; near_d[i0:i1, j0:j1][w] = dd[w]; near_y[i0:i1, j0:j1][w] = h
kr = ease((near_d - 5) / 22); out = np.where(near_d < 27, near_y * (1 - kr) + land * kr, land)
g = np.hypot(*np.gradient(out)); ring = (d > FLAT) & (d < WIDE)
print(f'터 높이 {pad:.0f}m, 길 {t[-1]:.0f}m, 가장 가파른 곳 {np.abs(np.diff(y)).max() / 3:.2f}, 깎고 메운 높이 {np.abs(out - raw).max():.0f}m, 둘레 경사 {np.percentile(g[ring], [50, 90, 99]).round(2)}')
x0, z0, x1, z1 = 1240, 700, 2049, 1240; assert np.abs((out - raw)[np.r_[0:z0, z1:2049]]).max() < .01 and np.abs((out - raw)[:, :x0]).max() < .01
with open(f'{ROOT}/colony.bin', 'wb') as f: np.array([x0, z0, x1 - x0, z1 - z0], '<f4').tofile(f); out[z0:z1, x0:x1].astype('<f4').tofile(f)
np.savetxt(f'{ROOT}/colony_road.txt', np.c_[way[::2, 0], y[::2], way[::2, 1]], '%.2f')
