"""저폴리 판(worksuit_build의 _pr)은 한쪽 뚜껑만 있다. 그 열린 쪽이 밖에서 보이는 판(무릎 받침 팔, 실린더 받침쇠)에 뚜껑을 덮는다. UV는 반대쪽 뚜껑의 것을 함께 쓴다(다시 굽지 않는다).
blender -b --python worksuit_caps.py -- 폴더 [단계,..] → bake/L<단계>.blend (이미 덮은 단계는 다시 하지 않는다)"""
import sys; import numpy as np, bpy, bmesh; from mathutils import Vector as Ve; from mathutils.bvhtree import BVHTree
def plates(V, F):
    """점 2n개(아래 n, 위 n), 면 3n-2개인 조각 → [(첫 점, n)]"""
    lab = np.arange(len(V))
    while True:
        m = lab[F].min(1); l2 = lab.copy(); [np.minimum.at(l2, F[:, i], m) for i in range(3)]; l2 = l2[l2]
        if (l2 == lab).all(): break
        lab = l2
    c = lab[F[:, 0]]; r = []
    for k in np.unique(c):
        g = F[c == k]; u = np.unique(g); n = len(u) // 2
        if len(u) == 2 * n and n >= 3 and u[-1] - u[0] == 2 * n - 1 and len(g) == 3 * n - 2 and (g >= u[0] + n).all(1).sum() == n - 2: r.append((int(u[0]), n))
    return r
if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--") + 1]; rk = lambda p: tuple(np.round(np.asarray(p, float) * 2e4).astype(int).tolist()); q = np.arange(64) + .5; ph = np.arccos(1 - 2 * q / 64); th = np.pi * (1 + 5 ** .5) * q; D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
    lv = sys.argv[sys.argv.index("--") + 2:]
    for L in map(int, lv[0].split(",") if lv else (0, 1, 2)):
        f = f"{out}/bake/L{L}.blend"; bpy.ops.wm.open_mainfile(filepath=f); tot = 0
        for o in sorted((x for x in bpy.data.objects if x.name.startswith("LOW_")), key=lambda x: x.name):
            p = o.name[4:].split(".")[0]; d = np.load(f"{out}/lod{L}/p_{p}.npz"); V, F = d["V"].astype(float), d["F"][:, :3]; t = BVHTree.FromPolygons(V.tolist(), F.tolist()); bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.active; at = {}; n_ = 0; ar = 0
            for v in bm.verts: at.setdefault(rk(v.co), []).append(v)
            PL = plates(V, F); want = {}; key = lambda P: np.sort(np.round(P * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40]), axis=1); nr = lambda P: np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])      # 뒤집힌 판(거울로 찍은 다리 등)은 면 방향을 바로 세운다
            for a, n in PL: g = F[(F >= a).all(1) & (F < a + 2 * n).all(1)]; P = V[g]; N = nr(P); sg = np.sign(((P.mean(1) - V[a:a + 2 * n].mean(0)) * N).sum()); want.update(zip(map(tuple, key(P).tolist()), N * sg))
            bm.faces.ensure_lookup_table(); P = np.array([[v.co[:] for v in q_.verts] for q_ in bm.faces], float); N = nr(P); rev = [bm.faces[i] for i, k in enumerate(key(P).tolist()) if tuple(k) in want and N[i] @ want[tuple(k)] < 0]
            if rev: bmesh.ops.reverse_faces(bm, faces=rev); print("G", L, p, "바로 세운 면", len(rev), flush=True)
            for a, n in PL:
                B, T = V[a:a + n], V[a + n:a + 2 * n]; nn = np.cross(B[1:-1] - B[0], B[2:] - B[0]).sum(0); A = np.linalg.norm(nn) / 2
                if A < 2e-4: continue
                nn /= 2 * A; dn = np.mean(B - T, 0); s = 1 if nn @ dn > 0 else -1; nn = nn * s; w = D[D @ nn > .2]; op = np.mean([t.ray_cast(Ve(c + nn * 6e-4), Ve(x), .30)[0] is None for c in (B.mean(0), *(B * .75 + B.mean(0) * .25)) for x in w])
                if op < .04: continue
                vb = [at.get(rk(x)) for x in B]; vt = [at.get(rk(x)) for x in T]
                if any(x is None for x in vb): continue
                U = [next((l[uv].uv.copy() for v in (vt[i] or []) for l in sorted(v.link_loops, key=lambda l: -abs(l.face.normal.dot(Ve(nn))))), None) for i in range(n)]; g = next((x for x in U if x), Ve((0, 0))); U = [x or g for x in U]
                for j in range(1, n - 1):
                    i = (0, j, j + 1) if s > 0 else (0, j + 1, j)
                    try: fc = bm.faces.new([vb[k][0] for k in i])
                    except ValueError: continue
                    fc.smooth = True; [setattr(l[uv], "uv", U[k]) for l, k in zip(fc.loops, i)]; n_ += 1
                    for e in fc.edges: e.smooth = False
                ar += A * 1e4
            if n_ or rev: bm.to_mesh(o.data)
            bm.free(); tot += n_; n_ and print("G", L, p, "덮은 면", n_, "넓이(cm2) %.0f" % ar, flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=f, compress=True); print("G 단계", L, "더한 면", tot, flush=True)
