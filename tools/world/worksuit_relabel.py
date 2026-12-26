"""표식만 다시 그린다(다시 굽지 않음): python worksuit_relabel.py 폴더 armL,armR → bake/r0_<부위>.npz의 label 값을 decals_kr.png로 새로 셈한다.
원본의 표식 판(p_<부위>.npz의 label<k>)을 저폴리 텍스처 칸에 비춰 칠 몫을 적는다. 먼저 worksuit_bake.py dump로 bake/L0_uv.npz를 만든다."""
import sys, os; import numpy as np; from scipy.spatial import cKDTree; from scipy.ndimage import gaussian_filter, map_coordinates; from PIL import Image
KR = (2, 11)                                                                              # decals_kr.png에서 새로 그린 칸
def main(out, parts, n=4096):
    Z = np.load(out + "/bake/L0_uv.npz"); A = np.asarray(Image.open(os.path.dirname(out) + "/decals_kr.png").convert("L"), np.float32) / 255; rng = np.random.default_rng(3); wear = gaussian_filter(rng.random((n // 4, n // 4)).astype(np.float32), 1.6); wear = (wear - wear.mean()) / wear.std()
    for p in parts:
        d = np.load(f"{out}/p_{p}.npz"); nm = [str(x) for x in d["names"]]; V, F, uv = Z[p + "|V"].astype(float), Z[p + "|F"], Z[p + "|uv"].astype(float) * n; f = f"{out}/bake/r0_{p}.npz"; r = dict(np.load(f)); lab = np.zeros(n * n, np.uint8); lab[r["idx"]] = r["label"][:, 0]; T = V[F]; nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        for k in KR:
            if f"label{k}" not in nm: continue
            q = d["F"][d["M"] == nm.index(f"label{k}")]; q = q.reshape(-1, 288, 4)
            for Q in q:                                                                          # 표식 하나 = 24 × 12칸
                P = d["V"][Q].astype(float); t = d["tone"][Q]; u = np.floor(t + 1e-4); w = np.stack([u / 24, (t - u) * 2], -1); s = (np.arange(10) + .5) / 10; a, b = np.meshgrid(s, s); a, b = a.ravel(), b.ravel(); W4 = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], 1); S = np.einsum("sk,fkj->fsj", W4, P).reshape(-1, 3); UV = np.einsum("sk,fkj->fsj", W4, w).reshape(-1, 2); tr = cKDTree(S); c = S.mean(0); R_ = np.linalg.norm(S - c, axis=1).max(); nl = np.linalg.svd(S - c, full_matrices=False)[2][2]
                size = np.linalg.norm(P[:, 0] - P[:, 1], axis=1).mean() * 24; cell = A[k // 4 * 256:(k // 4 + 1) * 256, k % 4 * 512:(k % 4 + 1) * 512]; px = size * 770 * .7; blur = gaussian_filter(cell, max(.5, 512 / px * .45)); cnt = 0
                for j in np.where((np.linalg.norm(T.mean(1) - c, axis=1) < R_ + np.linalg.norm(np.ptp(T, axis=1), axis=1)) & (np.abs(nn @ nl) > .35))[0]:
                    a_, b_, c_ = uv[j]; D = (b_[0] - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (b_[1] - a_[1])
                    if abs(D) < 1e-6: continue
                    x0, y0 = np.maximum(np.floor(uv[j].min(0)) - 1, 0).astype(int); x1, y1 = np.minimum(np.ceil(uv[j].max(0)) + 1, n).astype(int); X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); X, Y = X.ravel(), Y.ravel(); x, y = X + .5 - a_[0], Y + .5 - a_[1]; g = (x * (c_[1] - a_[1]) - y * (c_[0] - a_[0])) / D; h = (y * (b_[0] - a_[0]) - x * (b_[1] - a_[1])) / D; m = 1.1 / np.sqrt(abs(D)); o = (g > -m) & (h > -m) & (g + h < 1 + m)
                    if not o.any(): continue
                    X, Y, g, h = X[o], Y[o], g[o], h[o]; pt = np.outer(1 - g - h, T[j, 0]) + np.outer(g, T[j, 1]) + np.outer(h, T[j, 2]); ds, i = tr.query(pt); e = pt - S[i]; tang = np.linalg.norm(e - np.outer(e @ nl, nl), axis=1); o = (ds < .009) & (tang < size / 200)
                    if not o.any(): continue
                    X, Y, i = X[o], Y[o], i[o]; al = map_coordinates(blur, [(1 - (.01 + UV[i, 1] * .98)) * 256 - .5, (.01 + UV[i, 0] * .98) * 512 - .5], order=1); al = al * np.clip(1.25 - .30 * np.maximum(wear[Y // 4, X // 4], 0), .35, 1) * .85; lab[Y * n + X] = np.clip(al * 255, 0, 255).astype(np.uint8); cnt += len(X)
                print(p, "표식", k, "가운데", c.round(2).tolist(), "가로(m) %.3f" % size, "칠한 칸", cnt)
        r["label"] = lab[r["idx"]][:, None]; np.savez_compressed(out + "/bake/_r2.npz", **r); os.replace(out + "/bake/_r2.npz", f)
def raster(uv, n, pad=.0):
    """삼각형(면, 3, 2)이 덮는 칸."""
    m = np.zeros((n, n), bool)
    for a, b, c in uv * n:
        D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(D) < 1e-9: continue
        q = np.stack([a, b, c]); x0, y0 = np.maximum(np.floor(q.min(0) - pad - 1), 0).astype(int); x1, y1 = np.minimum(np.ceil(q.max(0) + pad + 1), n).astype(int)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); ok = np.ones(X.shape, bool)
        for p, w in ((a, b), (b, c), (c, a)): e = w - p; ok &= ((X - p[0]) * -e[1] + (Y - p[1]) * e[0]) * np.sign(D) > -(.71 + pad) * np.hypot(*e)
        m[y0:y1, x0:x1] |= ok
    return m
def wrist(out, parts, n=4096):
    """손목의 겹 고무와 고리: 면을 뒤집어 되살리면서 모서리 칸의 가림이 0으로 구워져 검은 톱니로 보였다. 가림에 바닥을 두고, 옆으로 꺾인 노멀을 편다."""
    Z = np.load(out + "/bake/L0_uv.npz"); key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1)
    for p in parts:
        d = np.load(f"{out}/lod0/p_{p}.npz"); nm = [str(x) for x in d["names"]]; mt = dict(zip(map(tuple, key(d["V"][d["F"][:, :3]]).tolist()), d["M"].tolist())); V, F, uv = Z[p + "|V"], Z[p + "|F"], Z[p + "|uv"].astype(float); FR = dict(zip([str(x) for x in d["FRn"]], d["FRm"])); D = "_" + p[-1]; h, l = FR["Hand" + D][:3, 3], FR["LowerArm" + D][:3, 3]; u = (l - h) / np.linalg.norm(l - h); c = V[F].mean(1) - h; t = c @ u; r = np.linalg.norm(c - np.outer(t, u), axis=1); m = np.array([nm[mt[tuple(k)]] if tuple(k) in mt else "" for k in key(V[F]).tolist()]); j = (t > -.03) & (t < .105) & (r < .13) & np.isin(m, ("strap", "dark", "steel", "pad", "rubber")); g = raster(uv[j], n, 2.).ravel(); f = f"{out}/bake/r0_{p}.npz"; R = dict(np.load(f)); k = g[R["idx"]]; b = k & (R["ao"][:, 0] < 150); w = k & (R["normal"][:, 2] < 190); R["ao"][b] = 150; R["normal"][w] = (128, 128, 255); print(p, "손목 면", int(j.sum()), "칸", int(k.sum()), "가림 올린 칸", int(b.sum()), "노멀 편 칸", int(w.sum())); np.savez_compressed(out + "/bake/_r2.npz", **R); os.replace(out + "/bake/_r2.npz", f)
def cloth(out, parts, n=4096):
    """다리 뒤 누빔: 도드라진 곳이 굽기 껍질을 벗어나 까맣게 비어 구워진 칸을 둘레의 성한 천 색으로 메운다(노멀은 성하다). 무릎 받침 팔도 안쪽 면의 그늘이 바깥 뚜껑에 비치므로 함께 메운다."""
    from scipy.ndimage import binary_dilation, uniform_filter
    Z = np.load(out + "/bake/L0_uv.npz"); key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1)
    for p in parts:
        d = np.load(f"{out}/lod0/p_{p}.npz"); nm = [str(x) for x in d["names"]]; mt = dict(zip(map(tuple, key(d["V"][d["F"][:, :3]]).tolist()), d["M"].tolist())); V, F, uv = Z[p + "|V"], Z[p + "|F"], Z[p + "|uv"].astype(float); m = np.array([nm[mt[tuple(k)]] if tuple(k) in mt else "" for k in key(V[F]).tolist()]); fold = np.isin(m, ("rubber", "quilt")); kn = dict(zip([str(x) for x in d["FRn"]], d["FRm"]))["Knee_" + p[-1]][:3, 3]; arm = np.isin(m, ("paint2",)) & (np.linalg.norm(V[F].mean(1) - kn, axis=1) < .20); soft = raster(uv[fold], n, 1.); g = soft | raster(uv[arm], n, 1.); f = f"{out}/bake/r0_{p}.npz"; R = dict(np.load(f)); I = R["idx"].astype(np.int64); C = np.zeros((n, n, 3), np.float32); C.reshape(-1, 3)[I] = R["color"]; O = np.zeros((n, n), np.float32); O.ravel()[I] = R["ao"][:, 0]; Q = np.zeros((n, n, 2), np.float32); Q.reshape(-1, 2)[I] = np.concatenate([R["rough"], R["metal"]], 1); got = np.zeros((n, n), bool); got.ravel()[I] = True; g &= got
        lum = C.max(2); wl = gaussian_filter(g.astype(np.float32), 14) + 1e-6; near = gaussian_filter(np.where(g, lum, 0), 14) / wl; dark = g & ((lum < 26) | (O < 70) | (lum < near * .62)); hole = binary_dilation(uniform_filter(dark.astype(np.float32), 3) > .30, iterations=2) & g; ok = g & ~hole; w = gaussian_filter(ok.astype(np.float32), 10) + 1e-6; w2 = gaussian_filter(ok.astype(np.float32), 45) + 1e-6; mix = np.clip(w * 12, 0, 1); rng = np.random.default_rng(5); gr = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), .9); gr /= gr.std(); fill = lambda A: mix * gaussian_filter(np.where(ok, A, 0), 10) / w + (1 - mix) * gaussian_filter(np.where(ok, A, 0), 45) / w2
        k = hole.ravel()[I]
        for c in range(3): C[..., c][hole] = (fill(C[..., c]) * (1 + .06 * gr))[hole]
        O[hole] = np.maximum(fill(O)[hole], 120)
        for c in range(2): Q[..., c][hole] = fill(Q[..., c])[hole]
        nz = np.full((n, n), 255, np.float32); nz.ravel()[I] = R["normal"][:, 2]; nz = gaussian_filter(nz, .8); lift = 1.30 - .85 * np.clip((246 - nz) / 40, 0, 1); g &= soft; C[g] *= lift[g][:, None]; O[g] *= (1 - .30 * np.clip((246 - nz) / 40, 0, 1))[g]      # 박음선 골은 어둡게, 도드라진 칸은 밝게
        R["color"] = np.clip(C.reshape(-1, 3)[I] + .5, 0, 255).astype(np.uint8); R["ao"] = np.clip(O.ravel()[I] + .5, 0, 255).astype(np.uint8)[:, None]; q = np.clip(Q.reshape(-1, 2)[I] + .5, 0, 255).astype(np.uint8); R["rough"], R["metal"] = q[:, :1], q[:, 1:]; print(p, "천 칸", int(g.sum()), "메운 칸", int(k.sum())); np.savez_compressed(out + "/bake/_r2.npz", **R); os.replace(out + "/bake/_r2.npz", f)
def spots(out, parts, n=4096):
    """천, 고무, 무릎 받침 팔에 남은 작은 검은 점: 둘레(가운뎃값)보다 뚝 어두운 칸만 둘레 색으로 바꾼다. 박음선처럼 길게 이어진 골은 둔다."""
    from scipy.ndimage import label, median_filter, binary_dilation, distance_transform_edt
    Z = np.load(out + "/bake/L0_uv.npz"); key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1)
    for p in parts:
        d = np.load(f"{out}/lod0/p_{p}.npz"); nm = [str(x) for x in d["names"]]; mt = dict(zip(map(tuple, key(d["V"][d["F"][:, :3]]).tolist()), d["M"].tolist())); V, F, uv = Z[p + "|V"], Z[p + "|F"], Z[p + "|uv"].astype(float); m = np.array([nm[mt[tuple(k)]] if tuple(k) in mt else "" for k in key(V[F]).tolist()]); kn = dict(zip([str(x) for x in d["FRn"]], d["FRm"])); hand = kn.get("Hand_" + p[-1]); kn = kn.get("Knee_" + p[-1], np.full((4, 4), 9.))[:3, 3]; g = raster(uv[np.isin(m, ("rubber", "quilt", "pad")) | ((m == "paint2") & (np.linalg.norm(V[F].mean(1) - kn, axis=1) < .20))], n, 1.); f = f"{out}/bake/r0_{p}.npz"; R = dict(np.load(f)); I = R["idx"].astype(np.int64); C = np.zeros((n, n, 3), np.uint8); C.reshape(-1, 3)[I] = R["color"]; O = np.full((n, n), 255, np.uint8); O.ravel()[I] = R["ao"][:, 0]; got = np.zeros((n, n), bool); got.ravel()[I] = True; j = distance_transform_edt(~got, return_distances=False, return_indices=True); C = C[j[0], j[1]]; O = O[j[0], j[1]]; g &= got; lum = C.max(2); med = median_filter(lum[::2, ::2], 11).repeat(2, 0).repeat(2, 1); mo = median_filter(O[::2, ::2], 11).repeat(2, 0).repeat(2, 1); bad = g & (((lum < med * .62) & (med > 18)) | (O < mo * .55)); lb, k = label(binary_dilation(bad, iterations=1)); a = np.bincount(lb.ravel()); sm_ = a < 900; sm_[0] = False; h = sm_[lb] & g
        for c in range(3): w = median_filter(C[::2, ::2, c], 11).repeat(2, 0).repeat(2, 1); C[..., c][h] = w[h]
        O[h] = np.maximum(mo[h], 110)
        if hand is not None: q = np.linalg.norm(V[F].mean(1) - hand[:3, 3], axis=1) < .125; s_ = raster(uv[(m == "rubber") | (q & np.isin(m, ("strap", "rubber", "pad", "dark", "glove")))], n, 1.) & got; O[s_] = np.maximum(O[s_], 140)      # 팔꿈치 볼, 칼라, 손목 주름의 새까만 골
        R["color"] = C.reshape(-1, 3)[I]; R["ao"] = O.ravel()[I][:, None]; print(p, "점", int(sm_.sum()), "칸", int(h.sum())); np.savez_compressed(out + "/bake/_r2.npz", **R); os.replace(out + "/bake/_r2.npz", f)
def worn(out, parts, new, n=4096):
    """갈아 끼운 주물(무릎 실린더 받침쇠)에 둘레 장갑과 같은 벗겨짐, 녹, 때를 입힌다. 볼록한 곳은 원본의 볼록한 정도(C)로 안다. 한 번만 부른다."""
    Z = np.load(out + "/bake/L0_uv.npz")
    def noise(P, s, seed): g = np.random.default_rng(seed).random((64, 64, 64)).astype(np.float32); return map_coordinates(g, (P / s).T, order=1, mode="grid-wrap")
    for p in parts:
        d = np.load(f"{new}/p_{p}.npz"); nm = [str(x) for x in d["names"]]; q = np.unique(d["F"][d["M"] == nm.index("paint")]); S, C, B = d["V"][q].astype(float), d["C"][q], d["B"][q, 0]; t = cKDTree(S); V, F, uv = Z[p + "|V"].astype(float), Z[p + "|F"], Z[p + "|uv"].astype(float) * n; l = np.load(f"{out}/lod0/p_{p}.npz"); ln = [str(x) for x in l["names"]]; f1 = l["F"][int(l["n0"]):, :3][l["M"][int(l["n0"]):] == ln.index("paint")]; key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1); K = {tuple(x) for x in key(l["V"][f1]).tolist()}; J = [i for i, x in enumerate(key(Z[p + "|V"][F]).tolist()) if tuple(x) in K]; X, Y, Q = [], [], []
        for j in J:
            a, b, c = uv[j]; D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(D) < 1e-6: continue
            x0, y0 = np.maximum(np.floor(uv[j].min(0)) - 1, 0).astype(int); x1, y1 = np.minimum(np.ceil(uv[j].max(0)) + 1, n).astype(int); x, y = (v.ravel() for v in np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))); u, v = x + .5 - a[0], y + .5 - a[1]; g = (u * (c[1] - a[1]) - v * (c[0] - a[0])) / D; h = (v * (b[0] - a[0]) - u * (b[1] - a[1])) / D; m = 1.1 / np.sqrt(abs(D)); o = (g > -m) & (h > -m) & (g + h < 1 + m); T = V[F[j]]; X.append(x[o]); Y.append(y[o]); Q.append(np.outer(1 - g - h, T[0])[o] + np.outer(g, T[1])[o] + np.outer(h, T[2])[o])
        i = np.concatenate(Y) * n + np.concatenate(X); P = np.concatenate(Q); i, k = np.unique(i, return_index=True); P = P[k]; e, w = t.query(P, k=4); c = C[w].mean(1); n1 = noise(P, .0045, 1) * .55 + noise(P, .0016, 2) * .45; n2 = noise(P, .022, 3); n3 = noise(P * (1, 1, .22), .0035, 4); chip = np.clip((c * 1.5 + (n1 - .5) * 1.7 + (n2 - .5) * .7 - .50) / .10, 0, 1) + np.clip((n1 * .6 + n2 * .6 - .93) / .04, 0, 1); chip = np.clip(chip, 0, 1)[:, None]; halo = np.clip((c * 1.5 + (n1 - .5) * 1.5 + (n2 - .5) * .9 - .30) / .22, 0, 1)[:, None]; dirt = np.clip(-c * 2.2 + (n2 - .42) * 1.3 + (n3 - .5) * .9, 0, 1)[:, None]
        f = f"{out}/bake/r0_{p}.npz"; R = dict(np.load(f)); at = np.full(n * n, -1, np.int64); at[R["idx"]] = np.arange(len(R["idx"])); r = at[i]; o = r >= 0; r, chip, halo, dirt = r[o], chip[o], halo[o], dirt[o]; co = R["color"][r].astype(float); co = co * (1 - .55 * dirt) + np.array((58, 46, 34)) * .30 * dirt; co = co * (1 - .55 * halo) + np.array((92, 58, 38)) * .55 * halo; co = co * (1 - chip) + np.array((104, 98, 90)) * chip; R["color"][r] = np.clip(co, 0, 255).astype(np.uint8); R["metal"][r] = np.clip(R["metal"][r] * (1 - chip) + 190 * chip, 0, 255).astype(np.uint8); R["rough"][r] = np.clip(np.maximum(R["rough"][r], 150 + 60 * dirt) * (1 - chip) + 125 * chip, 0, 255).astype(np.uint8); print(p, "받침쇠 칸", len(r), "벗겨진 몫 %.2f 때 %.2f" % (chip.mean(), (dirt > .3).mean())); np.savez_compressed(out + "/bake/_r2.npz", **R); os.replace(out + "/bake/_r2.npz", f)
if __name__ == "__main__" and len(sys.argv) > 4 and sys.argv[3] == "worn": worn(sys.argv[1], sys.argv[2].split(","), sys.argv[4])
elif __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "spots": spots(sys.argv[1], sys.argv[2].split(","))
elif __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "cloth": cloth(sys.argv[1], sys.argv[2].split(","))
elif __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "wrist": wrist(sys.argv[1], sys.argv[2].split(","))
elif __name__ == "__main__": main(sys.argv[1], sys.argv[2].split(","))
