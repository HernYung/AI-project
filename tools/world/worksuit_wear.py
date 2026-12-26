"""다 합친 텍스처(bake/Suit_{Body,Arms}_*.png)에 3차원 자리로 닳음과 때를 입힌다(다시 굽지 않음). tex 다음에 한 번 부른다. python worksuit_wear.py 폴더 [Body,Arms,L1,L2] [pre] → ship/(pre: 절반 크기로 pre/)에 쓴다.
1) 굵기가 고른 밝은 모서리 선을 둘레 칠로 지우고  2) 부딪히고 손 닿는 모서리에만 굵기가 들쭉날쭉한 속쇠를 드러내고  3) 칠의 좁은 반사를 풀고
4) 발과 정강이 흙, 피스톤 둘레 기름, 등 배기구 그을음  5) 갈아 끼운 듯 색이 다른 판 두 장  6) 무릎 받침 팔의 톱니 같은 흰 조각"""
import sys, os, json; import numpy as np; from PIL import Image; from scipy.ndimage import gaussian_filter, distance_transform_edt as edt, map_coordinates, binary_dilation; from scipy.spatial import cKDTree
ALL = "helmet collar chest core back belt armL armR legL legR".split(); SETS = dict(Body=[p for p in ALL if p[:3] != "arm"], Arms=["armL", "armR"], L1=ALL, L2=ALL); PAINT = ("paint", "paint2", "patch"); Image.MAX_IMAGE_PIXELS = None
SWAP = [("armL", (-.02, .48, 1.73), (1.07, 1.10, 1.13)), ("belt", (-.02, -.285, 1.16), (.90, .97, 1.02))]      # (부위, 판의 가운데쯤, 칠에 곱할 색)
key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1); sm = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
def noise(P, s, seed):
    g = np.random.default_rng(seed).random((48, 48, 48)).astype(np.float32); o = np.empty(len(P), np.float32)
    for i in range(0, len(P), 1 << 20): o[i:i + (1 << 20)] = map_coordinates(g, (P[i:i + (1 << 20)] / s).T, order=1, mode="grid-wrap")
    return o
def parts(F, V):
    _, w = np.unique(np.round(V * 2e4).astype(np.int64), axis=0, return_inverse=True); g = w.ravel()[F]; lab = np.arange(g.max() + 1)
    while True:
        m = lab[g].min(1); l2 = lab.copy(); [np.minimum.at(l2, g[:, i], m) for i in range(3)]; l2 = l2[l2]
        if (l2 == lab).all(): return lab[g[:, 0]]
        lab = l2
def run(out, st, n=4096, to="ship"):
    L = int(st[1]) if st[0] == "L" else 0; full = (4096, 2048, 1024)[L]; n = n if L == 0 else full; k0 = full // n                                                                              # n=2048는 미리보기
    Z = np.load(out + f"/bake/L{L}_uv.npz"); rd = lambda k: np.asarray(Image.open(f"{out}/bake/Suit_{st}_{k}.png").convert("RGB").resize((n, n), Image.BOX))[::-1].copy(); C = rd("color").reshape(-1, 3).astype(np.float32); O = rd("orm").reshape(-1, 3).astype(np.float32); Nm = rd("normal").reshape(-1, 3)
    pos = np.zeros((n * n, 3), np.float32); kind = np.zeros(n * n, np.uint8); swap = np.zeros(n * n, np.uint8); up = np.zeros(n * n, np.float32); lab = np.zeros(n * n, bool)      # kind: 1 칠, 2 그 밖, 3 무릎 받침 팔
    knee, hands, rams = {}, {}, []
    for p in SETS[st]:
        d = np.load(f"{out}/lod{L}/p_{p}.npz"); nm = [str(x) for x in d["names"]]; mt = dict(zip(map(tuple, key(d["V"][d["F"][:, :3]]).tolist()), d["M"].tolist())); V, F, uv = Z[p + "|V"].astype(float), Z[p + "|F"], Z[p + "|uv"].astype(float) * n; m = np.array([nm[mt[tuple(k)]] if tuple(k) in mt else "" for k in key(V[F]).tolist()]); FR = dict(zip([str(x) for x in d["FRn"]], d["FRm"])); T = V[F]; c = T.mean(1); nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        q = np.load(f"{out}/bake/r{L}_{p}.npz"); i = (q["idx"][q["label"][:, 0] > 0] if "label" in q.files else q["idx"][:0]).astype(np.int64); lab[(i // full // k0) * n + i % full // k0] = True; rams += [np.array(r[e], float) for r in json.loads(str(np.load(f"{out}/p_{p}.npz")["rams"])) for e in "ab"] if p.startswith("leg") else []
        k = np.where(np.isin(m, PAINT), 1, 2)
        if "Knee_" + p[-1] in FR: kn = FR["Knee_" + p[-1]][:3, 3]; knee[p] = kn; k[np.isin(m, ("paint2", "")) & (np.linalg.norm(c - kn, axis=1) < .20) & (np.abs(c[:, 1]) > .25)] = 3      # 이름 없는 면 = 나중에 붙인 바깥 뚜껑. 텍스처 칸이 작아 이웃 칸의 흰 값이 새어 든다
        if "Hand_" + p[-1] in FR: hands[p] = FR["Hand_" + p[-1]][:3, 3]
        sw = np.zeros(len(F), int); cc = parts(F, V)
        for a, (pp, at, _) in enumerate(SWAP, 1):
            if pp == p: J = np.where(np.isin(m, PAINT))[0]; j = J[np.linalg.norm(c[J] - at, axis=1) < .16]; u, ct = np.unique(cc[j], return_counts=True); a3 = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); b = max(u, key=lambda x: a3[j][cc[j] == x].sum()); sw[(cc == b) & np.isin(m, PAINT)] = a; print("바꾼 판", p, V[F[cc == b]].reshape(-1, 3).min(0).round(2), V[F[cc == b]].reshape(-1, 3).max(0).round(2))
        for j in np.argsort(k == 3, kind="stable"):
            a, b, e = uv[j]; D = (b[0] - a[0]) * (e[1] - a[1]) - (e[0] - a[0]) * (b[1] - a[1])
            if abs(D) < 1e-6: continue
            x0, y0 = np.maximum(np.floor(uv[j].min(0)) - 3, 0).astype(int); x1, y1 = np.minimum(np.ceil(uv[j].max(0)) + 3, n).astype(int); y, x = np.mgrid[y0:y1, x0:x1]; r, s = x + .5 - a[0], y + .5 - a[1]; g = (r * (e[1] - a[1]) - s * (e[0] - a[0])) / D; h = (s * (b[0] - a[0]) - r * (b[1] - a[1])) / D; t = (3.0 if k[j] == 3 else 1.2) / np.sqrt(abs(D)); o = (g > -t) & (h > -t) & (g + h < 1 + t)
            if not o.any(): continue
            i = (y[o] * n + x[o]); pos[i] = T[j, 0] + g[o][:, None] * (T[j, 1] - T[j, 0]) + h[o][:, None] * (T[j, 2] - T[j, 0]); kind[i] = k[j]; swap[i] = sw[j]; up[i] = nn[j, 2]
    got = kind > 0; kb = k0 * (1, 2.6, 5.2)[L]; pa = (kind == 1) & ~lab; im = lambda a: a.reshape(n, n); lum = C.max(1); met = O[:, 2]
    def around(a, m, s): w = gaussian_filter(im(m).astype(np.float32), s) + 1e-4; return (gaussian_filter(im(np.where(m, a, 0).astype(np.float32)), s) / w).ravel()
    # 1) 밝은 모서리 선 찾기: 칠보다 뚝 밝거나 쇠인 칸
    base0 = around(lum, pa, 9 / kb); line = pa & ((lum > base0 * 1.13 + 4) | (met > 45)); good = pa & ~binary_dilation(im(line), iterations=2 if L == 0 else 1).ravel(); near_ = around(good.astype(np.float32), pa, 9 / kb)
    for c in range(3): b1, b2 = around(C[:, c], good, 5 / kb), around(C[:, c], good, 26 / kb); mix = np.clip(near_ * 3, 0, 1); fill = mix * b1 + (1 - mix) * b2; j = binary_dilation(im(line)).ravel() & pa; C[j, c] = fill[j]
    j = binary_dilation(im(line)).ravel() & pa; O[j, 2] = 0; O[j, 1] = around(O[:, 1], good, 12 / kb)[j]
    e = edt(~im(line)).ravel().astype(np.float32) * 1.3e-3 * kb                                        # 모서리까지(m, 한 칸이 약 1.3mm)
    I = np.where(got)[0]; P = pos[I]; pi = pa[I]; e = e[I]; n1, n2, n3, n4 = noise(P, .085, 1), noise(P, .021, 2), noise(P, .0062, 3), noise(P, .0026, 4)
    # 닿는 곳: 손등과 손가락, 무릎, 어깨 바깥, 신발, 팔뚝 아래쪽
    ex = np.full(len(I), .30, np.float32); near = lambda c, r: np.clip(1.3 - np.linalg.norm(P - c, axis=1) / r, 0, 1)
    for c in hands.values(): ex = np.maximum(ex, near(c - np.array((0, 0, .06)), .16))
    for c in knee.values(): ex = np.maximum(ex, near(c + np.array((.08, 0, 0)), .20) * .9)
    ex = np.maximum(ex, sm(.52, .60, np.abs(P[:, 1])) * .75); ex = np.maximum(ex, sm(.20, .10, P[:, 2]) * .95)
    wide = (sm(.47, .70, n1 * .62 + n2 * .38 + (ex - .5) * .34)) * (.0015 + .0095 * ex) * (.35 + 1.3 * n3); chip = pi & (e < wide * (.55 + .9 * n4)); fleck = pi & (n2 * .5 + n3 * .5 > .80 - .07 * ex) & (n4 > .35); chip |= fleck
    ch = np.zeros(n * n, np.float32); ch[I] = chip; soft = gaussian_filter(im(ch), .7 / kb).ravel()[I]; rim = np.clip(gaussian_filter(im(ch), 2.6 / kb).ravel()[I] * 1.7, 0, 1) * (1 - soft) * pi; c = C[I]; o = O[I]
    c = c * (1 - .50 * rim[:, None]) + np.array((74, 48, 34)) * .50 * rim[:, None]; steel = np.array((110, 105, 97)) * (.72 + .5 * n4)[:, None]; c = c * (1 - soft[:, None]) + steel * soft[:, None]; o[:, 2] = o[:, 2] * (1 - soft) + 185 * soft; body = 172 + 46 * (n1 - .5) + 26 * (n3 - .5); o[:, 1] = np.where(pi, np.maximum(o[:, 1], body) * (1 - soft) + (118 + 40 * n3) * soft, o[:, 1]); print(st, "모서리 선 %.3f → 드러난 쇠 %.3f(칠한 면에서)" % (line[I][pi].mean(), chip[pi].mean()))
    # 5) 갈아 끼운 판
    for a, (_, _, k) in enumerate(SWAP, 1): j = (swap[I] == a) & pi; c[j] = c[j] * (1 - soft[j, None]) * np.array(k) + c[j] * soft[j, None]
    # 4) 자리마다 다른 때
    ao = o[:, 0] / 255; deep = np.clip(1.25 - ao, 0, 1); z = P[:, 2]
    if st != "Arms":
        lg = np.abs(P[:, 1]) > .01; d1 = sm(.60, .04, z + (n1 - .5) * .30) * lg; cake = sm(.42, .72, n1 * .45 + n2 * .35 + n3 * .20 + deep * .25 + .22 * np.clip(up[I], 0, 1) - .10); soil = np.clip(d1 * (.16 + .62 * cake), 0, .72) + sm(.80, .25, z) * lg * (n2 * .55 + n3 * .45 > .72) * .40; soil = np.clip(soil, 0, .75); soil *= z < .85; col = np.array((118, 92, 68)) * (.74 + .5 * n3)[:, None]; c = c * (1 - soil[:, None]) + col * soil[:, None]; o[:, 1] = o[:, 1] * (1 - soil) + 226 * soil; o[:, 2] *= 1 - soil
        oil = np.zeros(len(I), np.float32)
        for r in rams: v = P - r; h = np.hypot(v[:, 0], v[:, 1]); oil = np.maximum(oil, sm(.115, .025, np.sqrt(h ** 2 + np.where(v[:, 2] < 0, (v[:, 2] * .42) ** 2, (v[:, 2] * 1.3) ** 2)) + (noise(P * (1, 1, .16), .011, 6) - .5) * .075))
        oil *= .30 + .62 * n2; col = np.array((33, 27, 21)); c = c * (1 - .80 * oil[:, None]) + col * .80 * oil[:, None]; o[:, 1] = o[:, 1] * (1 - oil) + 92 * oil; o[:, 2] *= 1 - .5 * oil
        soot = np.zeros(len(I), np.float32); bk = P[:, 0] < -.20
        for y, z0, z1, w in ((.035, 1.46, 1.82, .085), (-.105, 1.87, 1.95, .080)): dz = np.where(z > z1, (z - z1) * .55, np.maximum(z0 - z, 0) * 1.5); dy = np.maximum(np.abs(P[:, 1] - y) - w, 0); soot = np.maximum(soot, sm(.15, .0, np.hypot(dy, dz) + (n1 - .5) * .09 + (noise(P * (1, 1, .2), .016, 8) - .5) * .05))
        soot *= bk * (.58 + .55 * n1); c = c * (1 - .82 * soot[:, None]) + np.array((24, 22, 21)) * .82 * soot[:, None]; o[:, 1] = o[:, 1] * (1 - soot) + 232 * soot; o[:, 2] *= 1 - .8 * soot; print("흙 %.3f 기름 %.3f 그을음 %.3f" % ((soil > .3).mean(), (oil > .3).mean(), (soot > .3).mean()))
    if st != "Body":                                                                            # 팔: 손과 팔뚝 아래에는 손때와 옅은 먼지
        g = sm(.42, .75, n1 * .6 + n2 * .2 + deep * .4) * pi * .38 * (np.abs(P[:, 1]) > .32) * (z > .8); c = c * (1 - g[:, None]) + np.array((70, 60, 47)) * g[:, None]; o[:, 1] = o[:, 1] * (1 - g) + 212 * g
    C[I] = c; O[I] = o
    # 6) 무릎 받침 팔: 이웃 면의 빛이 비친 톱니를 지우고 고른 주물로
    kk = kind == 3
    if kk.any():
        q = np.where(kk)[0]; p_ = pos[q]; v = noise(p_, .03, 11) * .6 + noise(p_, .006, 12) * .4; med = np.median(C[q], 0) * 1.12; t = np.clip(v * 1.6 - .95, 0, 1)[:, None]; C[q] = med * (.78 + .44 * v)[:, None] * (1 - .5 * t) + np.array((84, 58, 40)) * .5 * t; O[q, 0] = np.maximum(O[q, 0], 165); O[q, 1] = 168 + 40 * v; O[q, 2] = 40; w = Nm[q][:, 2] < 250; Nm[q[w]] = (128, 128, 255); print("무릎 팔 칸", len(q), "편 노멀", int(w.sum()))
    fill = edt(~im(got), return_distances=False, return_indices=True); j = (fill[0] * n + fill[1]).ravel(); os.makedirs(f"{out}/{to}", exist_ok=True)
    for k, a in (("color", C), ("orm", O), ("normal", Nm)): Image.fromarray(np.clip(a[j] + (.5 if k != "normal" else 0), 0, 255).astype(np.uint8).reshape(n, n, 3)[::-1]).save(f"{out}/{to}/Suit_{st}_{k}.png", compress_level=4)
if __name__ == "__main__": [run(sys.argv[1], s, *((2048, "pre") if "pre" in sys.argv else ())) for s in (sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "pre" else "Body,Arms,L1,L2").split(",")]
