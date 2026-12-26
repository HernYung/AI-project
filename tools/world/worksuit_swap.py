"""강화복에서 몇 부품만 새것으로 바꾼다(나머지는 펼친 자리와 구운 텍스처를 그대로 쓴다).
1) SUIT_ONLY=1 worksuit_build.py 새폴더 armL,..        K.new() 안의 조각만 만든다
2) python worksuit_swap.py 폴더 새폴더 armL,..         → 폴더/lod0~2에서 옛 부품을 빼고 새 부품을 뒤에 붙인다(n0 = 새 면의 시작, gone = 뺀 면의 점 셋)
3) blender -b --python worksuit_swap.py -- 폴더 armL,..  → bake/L0.blend에서 옛 면을 지운다. 그다음 worksuit_bake.py add, patch 0"""
import sys, os; import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
VK = lambda P: np.round(np.asarray(P, float) * 2e4).astype(np.int64) @ np.array([1, 1 << 20, 1 << 40])
def comps(F, n):
    lab = np.arange(n)
    while True:
        m = lab[F].min(1); l2 = lab.copy(); [np.minimum.at(l2, F[:, i], m) for i in range(3)]; l2 = l2[l2]
        if (l2 == lab).all(): return lab
        lab = l2
def old(d, p, pins):
    """빼야 할 옛 면. 팔 = 팔꿈치 주름관과 입구 마개, 다리 = 무릎 실린더의 받침쇠와 눈."""
    V, F = d["V"], d["F"][:, :3]; bn = [str(x) for x in d["bones"]]; nm = [str(x) for x in d["names"]]; out = np.zeros(len(F), bool); b0 = np.array([bn[i] for i in d["B"][np.arange(len(V)), (d["W"] > .5).astype(int)]]); D = "_" + p[-1]
    if p.startswith("arm"):
        vo = np.r_[0, np.cumsum(d["kind"][:, 0])]
        for i, (nv, nf, s) in enumerate(d["kind"]):
            k = (F[:, 0] >= vo[i]) & (F[:, 0] < vo[i + 1])
            if s and k.any() and nm[np.bincount(d["M"][k]).argmax()] == "rubber" and set(b0[F[k]].ravel()) <= {"UpperArm" + D, "LowerArm" + D}: out |= k; print(p, "뺌: 고무", nv, V[vo[i]:vo[i + 1]].mean(0).round(3), nf)
        return out
    c = comps(F, len(V))[F[:, 0]]
    for i in np.unique(c):
        k = c == i; u = np.unique(F[k]); m = nm[np.bincount(d["M"][k]).argmax()]; q = V[u].mean(0); b = b0[u[0]]; near = min(np.linalg.norm(q - x) for x in pins); sz = np.linalg.norm(np.ptp(V[u], axis=0))
        if m in ("dark", "steel") and sz < .16 and ((near < .075 and b in ("UpperLeg" + D, "LowerLeg" + D)) or (near < .004 and b.startswith("Ram_UpperLeg"))): out |= k; print(p, "뺌:", m, b, "핀에서 %.3f 크기 %.3f 면 %d" % (near, sz, k.sum()))
    return out
def swap(out, new, p):
    import json, worksuit_lod as L; os.environ["SUIT_ONLY"] = "1"; r = [q for q in json.loads(str(np.load(f"{new}/p_{p}.npz")["rams"])) if q["A"].startswith("UpperLeg")]; pins = [np.array(q[k]) for q in r for k in "ab"]
    for lv in (0, 1, 2):
        f = f"{out}/lod{lv}/p_{p}.npz"; a = dict(np.load(f)); g = old(a, p, pins); print(p, lv, "새 부품", L.low(new, lv, p)); b = dict(np.load(f"{new}/lod{lv}/p_{p}.npz")); an, ab = ([str(x) for x in a[k]] for k in ("names", "bones")); [an.append(x) for x in map(str, b["names"]) if x not in an]; [ab.append(x) for x in map(str, b["bones"]) if x not in ab]; nv = len(a["V"]); F = a["F"][~g]; n0 = len(F); gone = a["V"][a["F"][g][:, :3]]
        a["kind"][:, 1] = 0; a["M"] = np.concatenate([a["M"][~g], np.array([an.index(str(x)) for x in b["names"]])[b["M"]]]).astype(np.int16); a["B"] = np.concatenate([a["B"], np.array([ab.index(str(x)) for x in b["bones"]])[b["B"]]]).astype(np.int16); a["F"] = np.concatenate([F, b["F"] + nv]); a["names"], a["bones"] = np.array(an), np.array(ab); a["kind"] = np.concatenate([a["kind"], b["kind"]])
        for k in ("V", "N", "C", "W", "tone"): a[k] = np.concatenate([a[k], b[k]])
        a.pop("n0", 0); a.pop("gone", 0); np.savez(f, n0=n0, gone=gone, **a); print(p, "단계", lv, "면", n0 + g.sum(), "→", len(a["F"]), "(뺀 면", int(g.sum()), ")")
def knee(bm, d, p):
    """무릎 받침 팔의 바깥 뚜껑: 텍스처 자리가 옆면에 잘못 이어져 줄무늬로 늘어났다. 같은 모양인 안쪽 뚜껑의 자리를 그대로 쓴다."""
    X = np.linalg.inv(dict(zip([str(x) for x in d["FRn"]], d["FRm"]))["Knee_" + p[-1]]); uv = bm.loops.layers.uv.active; loc = lambda v: X[:3, :3] @ np.array(v.co[:]) + X[:3, 3]; IN, n = {}, 0; c = {f: [loc(v) for v in f.verts] for f in bm.faces if np.linalg.norm(loc(f.verts[0])) < .30}; k2 = lambda P: tuple(sorted((round(q[0] * 700), round(q[2] * 700)) for q in P))
    for f, P in c.items(): IN.setdefault((np.mean([q[1] for q in P]) > 0, k2(P)), []).append((float(np.mean([q[1] for q in P])), f, P))
    for L in IN.values():
        if len(L) < 2 or len(set(k2(L[0][2]))) < 3: continue
        L.sort(key=lambda x: abs(x[0])); (y0, f0, P0), (y1, f1, P1) = L[0], L[-1]
        if not .010 < abs(y1) - abs(y0) < .035: continue
        for l, q in zip(f1.loops, P1): l[uv].uv = min(zip(f0.loops, P0), key=lambda t: (t[1][0] - q[0]) ** 2 + (t[1][2] - q[2]) ** 2)[0][uv].uv.copy()
        n += 1
    print("G", p, "무릎 팔 뚜껑의 자리를 바로잡은 면", n, flush=True)
def cut(out, P):
    import bpy, bmesh; f = f"{out}/bake/L0.blend"; bpy.ops.wm.open_mainfile(filepath=f)
    for o in [x for x in bpy.data.objects if x.name.startswith("LOW_")]:
        p = o.name[4:].split(".")[0]
        if p not in P: continue
        G = set(VK(np.load(f"{out}/lod0/p_{p}.npz")["gone"].reshape(-1, 3)).tolist()); bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); h = {v for v, k in zip(bm.verts, VK([v.co[:] for v in bm.verts]).tolist()) if k in G}; K = [q for q in bm.faces if all(v in h for v in q.verts)]; n = len(bm.faces); bmesh.ops.delete(bm, geom=K, context="FACES"); p.startswith("leg") and knee(bm, np.load(f"{out}/lod0/p_{p}.npz"), p); bm.to_mesh(o.data); print("G", p, "면", n, "→", len(bm.faces), flush=True); bm.free()
    bpy.ops.wm.save_as_mainfile(filepath=f, compress=True)
if __name__ == "__main__":
    if "--" in sys.argv:
        a = sys.argv[sys.argv.index("--") + 1:]
        if a[1] == "knee":                                                                      # 뚜껑을 덮은 뒤(worksuit_caps.py) 세 단계의 무릎 팔만 바로잡는다
            import bpy, bmesh
            for lv in (0, 1, 2):
                f = f"{a[0]}/bake/L{lv}.blend"; bpy.ops.wm.open_mainfile(filepath=f)
                for o in [x for x in bpy.data.objects if x.name.startswith("LOW_leg")]: p = o.name[4:].split(".")[0]; bm = bmesh.new(); bm.from_mesh(o.data); knee(bm, np.load(f"{a[0]}/lod{lv}/p_{p}.npz"), p); bm.to_mesh(o.data); bm.free()
                bpy.ops.wm.save_as_mainfile(filepath=f, compress=True)
        else: cut(a[0], a[1].split(","))
    else: [swap(sys.argv[1], sys.argv[2], p) for p in sys.argv[3].split(",")]
