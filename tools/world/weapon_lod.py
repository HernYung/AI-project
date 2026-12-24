"""무기 조각을 게임용으로 줄인다: python weapon_lod.py 폴더 [만드는 스크립트=weapon_build.py] [오차 배율=1] → {폴더}/low/p_<부품>.npz
주물(거리 함수 조각)은 worksuit_qem.js로 줄이고, 작은 부품은 만드는 스크립트를 SUIT_LOW=0으로 돌려 가볍게 다시 만든다."""
import os, sys, subprocess, struct, glob, time; os.environ["OPENBLAS_NUM_THREADS"] = "1"; import numpy as np; from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); BPY = "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe"
def qem(L, tag):
    """[(점, 삼각형, 오차, 목표 수)] → [(점, 삼각형)]"""
    a, b = tag + ".in", tag + ".out"; open(a, "wb").write(struct.pack("<i", len(L)) + b"".join(struct.pack("<iiif", len(V), len(T), n, t) + V.astype("<f4").tobytes() + T.astype("<i4").tobytes() for V, T, t, n in L)); subprocess.run(["node", "--max-old-space-size=1800", HERE + "/worksuit_qem.js", a, b], check=True, creationflags=0x4000); q = open(b, "rb").read(); os.remove(a); os.remove(b); o = 0; R = []
    for _ in L: nv, nt = struct.unpack_from("<ii", q, o); o += 8; V = np.frombuffer(q, "<f4", nv * 3, o).reshape(-1, 3); o += nv * 12; T = np.frombuffer(q, "<i4", nt * 3, o).reshape(-1, 3); o += nt * 12; R.append((V, T))
    return R
def main(out, src="weapon_build.py", k=1.):
    t0 = time.time(); low = out + "/low"; tmp = out + "/_tmp"; os.makedirs(low, exist_ok=True); pr = subprocess.run([BPY, f"{HERE}/{src}", tmp], env=dict(os.environ, SUIT_LOW="0", PYTHONUTF8="1"), capture_output=True, text=True, encoding="utf8", errors="replace", creationflags=0x4000); pr.returncode and sys.exit(pr.stderr[-1500:]); tot = 0
    for fn in sorted(glob.glob(out + "/p_*.npz")):
        n = os.path.basename(fn); d = np.load(fn); kind = d["kind"]; vo, fo = np.r_[0, np.cumsum(kind[:, 0])], np.r_[0, np.cumsum(kind[:, 1])]; DV, DF = d["V"], d["F"]; L = []
        for i, (nv, nf, sd) in enumerate(kind):
            if not sd: continue
            V = DV[vo[i]:vo[i + 1]]; F = DF[fo[i]:fo[i + 1]] - vo[i]; T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]; e = np.linalg.norm(np.ptp(V, axis=0)); L.append((V, T, k * .00042 * min(1.25, max(.55, e / .20)), 12))
        R = qem(L, f"{out}/_{n}") if L else []; s1 = sum(len(t) for _, t in R); V, F, G, o = [], [], [], 0
        for v, t in R: V.append(v); F.append(t + o); G.append(np.zeros(len(t), np.int8)); o += len(v)
        if os.path.exists(f"{tmp}/{n}"):
            e = np.load(f"{tmp}/{n}"); nm = [str(x) for x in e["names"]]; T = np.concatenate([e["F"][:, [0, 1, 2]], e["F"][:, [0, 2, 3]]]); M = np.tile(e["M"], 2); q = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2]); V.append(e["V"]); F.append(T[q] + o); g = np.isin(M[q], [i for i, x in enumerate(nm) if x == "glow"]).astype(np.int8); pi = np.isin(M[q], [i for i, x in enumerate(nm) if x == "glow2"])
            if pi.any(): from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; T2 = T[q][pi]; c = connected_components(coo_matrix((np.ones(len(T2) * 2), (T2[:, [0, 1]].ravel(), T2[:, [1, 2]].ravel())), (len(e["V"]),) * 2), False)[1][T2[:, 0]]; u, ix, inv = np.unique(c, return_index=True, return_inverse=True); g[pi] = 2 + np.argsort(np.argsort(ix))[inv]      # 잔량등은 한 칸씩 따로(만든 차례대로 Pip_00..)
            G.append(g); e.close()
        V, F, G = np.concatenate(V), np.concatenate(F), np.concatenate(G); np.savez(f"{low}/{n}", V=V.astype(np.float32), F=F.astype(np.int32), G=G); tot += len(F); print(n, "삼각형", len(F), "주물", s1, "작은 부품", len(F) - s1, [len(t) for _, t in R], flush=True)
    import shutil; shutil.rmtree(tmp, ignore_errors=True); print("합", tot, round(time.time() - t0), "초")
if __name__ == "__main__": main(sys.argv[1], *(sys.argv[2:3] or ["weapon_build.py"]), float(sys.argv[3]) if len(sys.argv) > 3 else 1.)
