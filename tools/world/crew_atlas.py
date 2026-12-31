"""머리카락 가닥 판에 쓰는 그림 한 장(세 사람이 함께 쓴다). 사용: python crew_atlas.py 나올그림.png
가로로 여덟 칸. 0~2 빽빽, 3~5 보통, 6 성김, 7 몇 올. 위가 뿌리. R 올마다의 밝기, G 깊이, B 기울기, A 덮임."""
import sys, numpy as np
from PIL import Image
S, W, X = 2048, 256, 2; rng = np.random.default_rng(11); O = np.zeros((S, S, 4), "f4"); v = (np.arange(S) + .5) / S   # v 0 = 뿌리
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
for c, (n, wd, e0, clump) in enumerate(((120, 3.4, .80, .25), (110, 3.5, .74, .45), (105, 3.3, .78, .35), (62, 3.1, .66, .55), (54, 3.1, .60, .6), (48, 3., .62, .5), (24, 2.9, .5, .5), (9, 2.8, .45, .2))):
    k = max(2, n // 11); cc = np.linspace(.12, .88, k) + rng.normal(0, .02, k); x0 = rng.uniform(.05, .95, n) if n > 30 else np.linspace(.12, .88, n) + rng.normal(0, .02, n); g = np.abs(x0[:, None] - cc).argmin(1); end = rng.uniform(e0, 1., n) * (1 - .10 * np.abs(x0 - .5) * 2); beg = rng.uniform(0, (.09, .09, .09, .17, .17, .17, .20, .16)[c], n); z = rng.uniform(0, 1, n); lum = np.clip(rng.normal(.5, .2, n), 0, 1); ph, am, fr = rng.uniform(0, 6.28, n), rng.normal(0, .012, n), rng.uniform(1.5, 5, n); px = (np.arange(W * X) + .5) / (W * X)
    pos = x0[:, None] + (cc[g] - x0)[:, None] * clump * st(.15, 1, v)[None] + am[:, None] * np.sin(fr[:, None] * v[None] + ph[:, None]) * (1 + 1.5 * v[None]) + (rng.normal(0, .05, n) if n < 30 else rng.normal(0, .02, n))[:, None] * v[None] ** 2; pos = np.clip(pos, .03, .97); slope = np.gradient(pos, axis=1) * S * 16 / 170; w = wd / W * rng.uniform(.7, 1.3, n)[:, None] * (.35 + .65 * st(0, .06, v[None] - beg[:, None])) * (1 - .8 * st(-.30, 0, v[None] - end[:, None]))
    on = (v[None] > beg[:, None]) & (v[None] < end[:, None]); fade = st(0, .03, v[None] - beg[:, None]) * (1 - st(-.05, 0, v[None] - end[:, None]))
    for r in range(S):
        d = np.abs(px[:, None] - pos[:, r]); cov = np.clip((w[:, r] / 2 - d) * W * X / 1.5 + .5, 0, 1) * on[:, r] * fade[:, r]; best = np.where(cov.max(1) > .02, (cov * (.3 + z)).argmax(1), d.argmin(1)); a = 1 - np.prod(1 - cov, axis=1); row = np.stack([np.clip(lum[best] + .12 * (1 - 2 * d[np.arange(len(px)), best] / np.maximum(w[best, r], 1e-4)).clip(-1, 1), 0, 1), .25 + .75 * z[best], np.clip(.5 + .5 * slope[best, r], 0, 1), a], 1); O[r, c * W:(c + 1) * W] = row.reshape(W, X, 4).mean(1)
Image.fromarray((np.clip(O, 0, 1) * 255 + .5).astype("u1"), "RGBA").save(sys.argv[1]); print("덮임", [round(float(O[:, i * W:(i + 1) * W, 3].mean()), 2) for i in range(8)])
