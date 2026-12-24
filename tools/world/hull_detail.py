"""외판 세부 무늬: 판 이음, 리벳, 긁힘, 먼지. 배와 난파선 외피 재질 위에 세 방향 투영으로 겹친다(원래 텍스처는 굽지 않는다).
사용: python hull_detail.py 내보낼폴더   →  hull_detail_data.png, hull_detail_normal.png, hull_detail.json
data.png (선형, sRGB 끔): R 색 배수(0.5 = 그대로), G 거칠기 더하기(0.5 = 그대로), B 높이(0.5 = 판 면)."""
import json, os, sys
import numpy as np
from PIL import Image
N, TILE, SEED = 1024, 2.0, 12                                                             # 픽셀, 한 장이 덮는 길이(m)
PARAMS = dict(tile_m=TILE, near_m=6.0, far_m=25.0, albedo=1.0, contrast=1.7, roughness=.9, bump_m=.014, luma_max=.27, base_paint=dict(bow=(.086, .086, .072), mid=(.082, .081, .066), stern=(.080, .079, .067), tower=(.092, .092, .080), hab=(.190, .182, .160), pod=(.082, .081, .069)), normal=1.0, blend_power=4,
    formula=["w = 1 - smoothstep(near_m, far_m, 카메라 거리)", "우리 함선: p = 물체 좌표(m) / tile_m, 무게 b = |물체 법선|^blend_power 를 합 1로", "난파선: 조각이 돌아가 있으므로 같은 투영을 배의 원래 좌표에서 미리 계산해 둘째 UV(Detail)에 담았다. D = data(uv2) 한 번만 읽는다", "D = b.x*data(p.yz) + b.y*data(p.xz) + b.z*data(p.xy)", "albedo *= min(1, luma_max / luma(albedo))  (그려 넣은 흰 반사광 누르기, 세부 무늬보다 먼저)", "난파선만: Wear.b(늘어나거나 새로 생긴 면)로 albedo = lerp(albedo, base_paint*(0.85~1.6 잡음), smoothstep(.25,.70, Wear.b+잡음)), 원래 노멀도 그만큼 약하게", "난파선만: 셋째 UV(Ground).x = 땅에서 잰 높이(m). 모래 = 1 - smoothstep(.04,.20, 높이 + (잡음-.5)*.40)", "외피 표면값: metallic *= .35, roughness = max(roughness, .78), specular .28 (비스듬한 햇빛에 갑판이 하얗게 타지 않게)", "난파선만: data 대신 hull_wreck_data.png를 uv2*0.62로 읽는다(한 장 3.2m). n = lerp(1, .35, smoothstep(3.8, 7.0, uv3.x)); k = 0.40*n*(1 - smoothstep(.45,.68, 원본 채도(명도 .10 넘는 곳만))); albedo = lerp(albedo, base_paint 잡음색 * min(1.25, .45 + 6*luma(albedo)), k); 원래 노멀 *= 1 - .7*k; contrast = 1.4 + .5*n; 카메라 거리 /= 1 + .6*n", "난파선만, 안쪽 도장(primer): albedo *= lerp(1, pow(2*hull_wreck_data(uv2).r, 1.3), .8)", "난파선만, 단열재(insul): 누빔 t = smoothstep(.30,.49, max(|frac(12*uv2.x)-.5|, |frac(12*uv2.y)-.5|)); albedo = lerp(albedo, (.050,.047,.038), .62*t), 높이 -.03m*t", "albedo *= lerp(1, pow(2*D.r, contrast), w*albedo_k)", "roughness = saturate(roughness + (D.g - 0.5)*w*roughness_k)", "normal: 세 방향의 normal.png를 whiteout으로 섞고 w*normal 세기로 원래 노멀에 더한다"])
def noise(q, lo, hi):
    """이어 붙는 잡음: 파장 lo~hi(m) 사이만 남긴다. 평균 0, 표준편차 1."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(N, TILE / N), np.fft.fftfreq(N, TILE / N))); a = np.fft.ifft2(np.fft.fft2(q.normal(size=(N, N))) * np.exp(-(f * lo) ** 2) * (1 - np.exp(-(f * hi) ** 2))).real; return a / a.std()
def make():
    q = np.random.default_rng(SEED); v, u = np.mgrid[0:N, 0:N] * TILE / N; v = TILE - v; wrap = lambda d: np.abs((d + TILE / 2) % TILE - TILE / 2); sst = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    rows = [0, .52, .90, 1.46]; cols = [[.10, 1.12], [.62], [.30, 1.51], [.80]]; deep = [.8, .22, .6, .3]; seam = np.full((N, N), 9.); D = np.ones((N, N)); tint = np.zeros((N, N)); R = []; run = np.zeros((N, N))
    for i, y0 in enumerate(rows):                                                         # 엇갈린 판
        y1 = rows[i + 1] if i + 1 < len(rows) else TILE; m = (v >= y0) & (v < y1); e = wrap(v - y0); D = np.where(e < seam, deep[i], D); seam = np.minimum(seam, e); c = cols[i]
        for j, x in enumerate(c):
            e = wrap(u - x); D = np.where(m & (e < seam), .9, D); seam = np.where(m, np.minimum(seam, e), seam); nx = c[(j + 1) % len(c)] + (TILE if j + 1 == len(c) else 0); k = m & (((u - x) % TILE) < (nx - x if len(c) > 1 else TILE)); tint[k] = q.uniform(-.05, .05)
            for y in np.arange(y0 + .05, y1 - .03, .075): R += [(x + .022, y), (x - .022, y)] if (i + j) % 2 else [(x + .022, y)]
        for x in np.arange(.03, TILE, .075):
            if i % 2 == 0: R.append((x, y0 + .022))
    h = .5 - .34 * D * (1 - sst(.0025, .006, seam)) + .010 * noise(q, .10, .5); col = .5 + tint + .030 * noise(q, .12, .9) + .018 * noise(q, .004, .03); rough = .5 + .05 * noise(q, .05, .5)
    grime = D * np.exp(-seam / .018) * np.clip(.6 + .5 * noise(q, .05, .3), 0, 1.3); col -= .13 * grime + .20 * D * (1 - sst(.002, .005, seam)); rough += .10 * grime
    worn = np.exp(-((seam - .008) / .0035) ** 2) * (noise(q, .02, .16) > .75); col += .20 * worn; rough -= .16 * worn
    for x, y in R:                                                                       # 리벳과 밑으로 흐른 때
        d = np.hypot(wrap(u - x), wrap(v - y)); s = d < .02; h[s] = np.maximum(h[s], .5 + .30 * np.sqrt(np.clip(1 - (d[s] / .0055) ** 2, 0, 1))); col[s] -= .15 * np.exp(-((d[s] - .0068) / .002) ** 2); col[s] += .05 * (d[s] < .004); dv = (y - v) % TILE; L = q.uniform(.02, .16); run += q.uniform(0, 1) ** 2 * np.exp(-(wrap(u - x) / .004) ** 2) * (dv < L) * (1 - dv / L)
    col -= .16 * np.clip(run, 0, 1); a0 = q.uniform(0, np.pi)
    for i in range(150):                                                                 # 긁힘: 몇 방향으로 몰린다
        a = (.25, 1.35, 2.7)[i % 3] + q.normal() * .22; L = float(np.exp(q.normal(-2.6, .7))); x, y = q.uniform(0, TILE, 2); n = int(L / TILE * N * 1.5) + 2; t = np.linspace(0, L, n); w = q.uniform(.4, 1); X = ((x + t * np.cos(a) + .1 * t ** 2 * q.normal()) / TILE * N).astype(int) % N; Y = (N - 1 - (y + t * np.sin(a)) / TILE * N).astype(int) % N; f = np.sin(np.linspace(.1, np.pi, n)) * w; col[Y, X] += .22 * f; col[(Y + 1) % N, X] -= .08 * f; rough[Y, X] -= .22 * f; h[Y, X] -= .07 * f
    chip = sst(2.25, 2.45, noise(q, .010, .10) + .55 * noise(q, .1, .6)); col += .13 * chip; rough -= .14 * chip; h -= .05 * chip; dust = np.clip(noise(q, .02, .4) - .4, 0, 2); col += .035 * dust; rough += .07 * dust
    return np.clip(np.stack([col, rough, h], -1), 0, 1)
def heavy():
    """난파선 눈높이용 굵은 무늬: 너비 1cm 홈, 2.4cm 볼트, 점검 뚜껑, 길게 긁힌 자국. 5~10m에서도 읽힌다."""
    q = np.random.default_rng(SEED + 1); v, u = np.mgrid[0:N, 0:N] * TILE / N; v = TILE - v; wrap = lambda d: (d + TILE / 2) % TILE - TILE / 2; sst = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    seam = np.full((N, N), 9.); side = np.zeros((N, N)); tint = np.zeros((N, N)); B = []; rows = [0, .74, 1.28]; cols = [[.18, 1.30], [.72], [.42, 1.62]]
    for i, y0 in enumerate(rows):
        y1 = rows[i + 1] if i + 1 < 3 else TILE; m = (v >= y0) & (v < y1); e = wrap(v - y0); k = np.abs(e) < seam; seam = np.where(k, np.abs(e), seam); side = np.where(k, np.sign(e), side); c = cols[i]
        for j, x in enumerate(c):
            e = wrap(u - x); k = m & (np.abs(e) < seam); seam = np.where(k, np.abs(e), seam); side = np.where(k, np.sign(e), side); nx = c[(j + 1) % len(c)] + (TILE if j + 1 == len(c) else 0); tint[m & (((u - x) % TILE) < (nx - x if len(c) > 1 else TILE))] = q.uniform(-.055, .055)
            B += [(x + .038, y) for y in np.arange(y0 + .07, y1 - .04, .125)]
        B += [(x, y0 + .038) for x in np.arange(.06, TILE, .125)]
    lid = np.full((N, N), 9.); L_ = [(1.66, 1.02, .12, .14)]
    for x, y, a, b in L_: dx, dy = np.abs(wrap(u - x)) - a + .03, np.abs(wrap(v - y)) - b + .03; d = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - .03; lid = np.where(np.abs(d) < np.abs(lid), d, lid); B += [(x + sx * (a - .032), y + sy * (b - .032)) for sx in (-1, 1) for sy in (-1, 1)]
    al = np.abs(lid); g = np.maximum(1 - sst(.0035, .0065, seam), .85 * (1 - sst(.0025, .005, al))); h = .5 - .40 * g + .012 * noise(q, .10, .5) + .04 * (lid < 0); col = .5 + tint + .022 * noise(q, .12, .9) + .016 * noise(q, .004, .03); rough = .5 + .05 * noise(q, .05, .5)
    gr = np.maximum(np.exp(-seam / .022), .8 * np.exp(-al / .015)) * np.clip(.65 + .5 * noise(q, .05, .3), 0, 1.3); col -= .11 * gr + .28 * g; rough += .10 * gr; ed = np.exp(-((seam - .0105) / .0032) ** 2) * (side > 0); wn = np.clip(noise(q, .02, .2) * .8 + .5, 0, 1.4); col += .17 * ed * wn; rough -= .15 * ed * wn; run = np.zeros((N, N))
    for x, y in B:
        dx, dy = wrap(u - x), wrap(v - y); d = np.hypot(dx, dy); hx = np.maximum(np.abs(dx), np.abs(dx) * .5 + np.abs(dy) * .866); s = d < .04; top = hx < .0115; h[s & top] = .86; h[s & ~top & (d < .0175)] = .60; col[s] -= .24 * np.exp(-((d[s] - .0185) / .0035) ** 2); col[s & top] += .06; col[s & top & (np.abs(hx - .0105) < .0014)] += .13; L = q.uniform(.03, .24); dv = (y - v) % TILE; run += q.uniform(0, 1) ** 2 * np.exp(-(dx / .007) ** 2) * (dv < L) * (1 - dv / L)
    col -= .17 * np.clip(run, 0, 1)
    for i in range(95):
        a = (.25, 1.35, 2.7)[i % 3] + q.normal() * .16; L = float(np.clip(np.exp(q.normal(-1.75, .7)), .03, .8)); x, y = q.uniform(0, TILE, 2); n = int(L / TILE * N * 2) + 2; t = np.linspace(0, L, n); w = q.uniform(.35, 1); cv = q.normal() * .12; f = np.sin(np.linspace(.1, np.pi, n)) * w * (.6 + .4 * (q.uniform(size=n) > .25)); wd = 1 + (L > .15) + (i % 9 == 0)
        for o in range(wd): X = ((x + t * np.cos(a) - o * np.sin(a) * TILE / N + cv * t ** 2) / TILE * N).astype(int) % N; Y = (N - 1 - (y + t * np.sin(a) + o * np.cos(a) * TILE / N) / TILE * N).astype(int) % N; col[Y, X] = np.maximum(col[Y, X], .5 + .24 * f); rough[Y, X] -= .16 * f; h[Y, X] -= .05 * f
        col[(Y + 1) % N, X] -= .10 * f
    chip = sst(2.1, 2.4, noise(q, .010, .10) + .55 * noise(q, .1, .6)); col += .15 * chip; rough -= .14 * chip; h -= .05 * chip; return np.clip(np.stack([col, rough, h], -1), 0, 1)
def main(out):
    os.makedirs(out, exist_ok=True); D = make(); D[..., 0] += .5 - D[..., 0].mean(); Image.fromarray((np.clip(D, 0, 1) * 255 + .5).astype(np.uint8)).save(out + "/hull_detail_data.png")
    W = heavy(); W[..., 0] += .5 - W[..., 0].mean(); Image.fromarray((np.clip(W, 0, 1) * 255 + .5).astype(np.uint8)).save(out + "/hull_wreck_data.png")
    h = D[..., 2] * PARAMS["bump_m"]; s = TILE / N; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * s); gy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * s); n = np.stack([-gx, -gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); Image.fromarray(((n * .5 + .5) * 255 + .5).astype(np.uint8)).save(out + "/hull_detail_normal.png")      # OpenGL 방향(+Y 위), Unity와 같다
    json.dump(PARAMS, open(out + "/hull_detail.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("저장", out)
if __name__ == "__main__": main(sys.argv[1])
