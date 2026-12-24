"""강화복을 게임용 단계로 줄인다: python worksuit_lod.py 폴더 0|1|2 [부위,..] → lod<단계>/p_<부위>.npz (p_<부위>.npz와 같은 꼴, 뼈·무게 포함)
거리 함수 조각은 worksuit_qem.js로 줄이고(오차 기준), 작은 부품은 worksuit_build.py를 SUIT_LOW로 돌려 가볍게 다시 만든다."""
import os, sys, subprocess, struct; os.environ["OPENBLAS_NUM_THREADS"] = "1"; import numpy as np; from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); BPY = "C:/Program Files/Blender Foundation/Blender 5.3/5.3/python/bin/python.exe"; PARTS = "helmet collar chest core back armL armR belt legL legR".split(); JOBS = "mech medic miner scout pilot guard".split()
TOL = (.0008, .0032, .0085); SOFT = {"rubber": 1.6, "quilt": 1.9, "cloth": 1.9, "pad": 1.5}      # 주름은 굽기가 대신한다: 허용 오차 배율
LEAST = (.030, .055, .10)                                          # 허용 오차(m), 이보다 작은 조각은 버린다
def low(out, L, part):
    d = np.load(f"{out}/p_{part}.npz"); kind = d["kind"]; vo, fo = np.r_[0, np.cumsum(kind[:, 0])], np.r_[0, np.cumsum(kind[:, 1])]; J = []; buf = [b""]; inner = [str(x) for x in d["names"]]
    for i, (nv, nf, s) in enumerate(kind):
        if not s: continue
        V = d["V"][vo[i]:vo[i + 1]]; F = d["F"][fo[i]:fo[i + 1]] - vo[i]; T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]; e = np.linalg.norm(np.ptp(V, axis=0))
        if e < LEAST[L]: continue
        small = min(1., e / .16); mt = inner[np.bincount(d["M"][fo[i]:fo[i + 1]]).argmax()]; buf.append(struct.pack("<iiif", len(V), len(T), 12, TOL[L] * max(.45, small) * SOFT.get(mt, 1.)) + V.astype("<f4").tobytes() + T.astype("<i4").tobytes()); J.append(i)
    a, b = f"{out}/_q{part}.in", f"{out}/_q{part}.out"; buf[0] = struct.pack("<i", len(J)); open(a, "wb").write(b"".join(buf)); subprocess.run(["node", "--max-old-space-size=900", HERE + "/worksuit_qem.js", a, b], check=True, creationflags=0x4000); q = open(b, "rb").read(); os.remove(a); os.remove(b); o = 0; R = []; bn = [str(x) for x in d["bones"]]; nm = [str(x) for x in d["names"]]
    for i in J:
        nv, nt = struct.unpack_from("<ii", q, o); o += 8; V = np.frombuffer(q, "<f4", nv * 3, o).reshape(-1, 3); o += nv * 12; T = np.frombuffer(q, "<i4", nt * 3, o).reshape(-1, 3); o += nt * 12; t = cKDTree(d["V"][vo[i]:vo[i + 1]]); k = t.query(V)[1] + vo[i]; mf = d["M"][fo[i]:fo[i + 1]]; ff = d["F"][fo[i]:fo[i + 1]]; fc = cKDTree(d["V"][ff].mean(1)); m = mf[fc.query(V[T].mean(1))[1]]; R.append((V, T, d["B"][k], d["W"][k], m, d["tone"][k]))
    env = dict(os.environ, SUIT_LOW=str(L)); tmp = f"{out}/_low{L}"; os.makedirs(tmp, exist_ok=True); pr = subprocess.run([BPY, HERE + ("/worksuit_jobs.py" if part in JOBS else "/worksuit_build.py"), tmp, part], env=env, capture_output=True, text=True, encoding="utf8", errors="replace", creationflags=0x4000)
    f = f"{tmp}/p_{part}.npz"
    if pr.returncode: print(pr.stderr[-800:])
    elif os.path.exists(f):
        e = np.load(f); b2 = [str(x) for x in e["bones"]]; [bn.append(x) for x in b2 if x not in bn]; n2 = [str(x) for x in e["names"]]; [nm.append(x) for x in n2 if x not in nm]; F = e["F"]; T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); M = np.tile(e["M"], 2); k = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2]); R.append((e["V"], T[k], np.array([bn.index(x) for x in b2])[e["B"]], e["W"], np.array([nm.index(x) for x in n2])[M[k]], e["tone"])); e.close(); os.remove(f)
    n = 0; Fs = []
    for r in R: Fs.append(r[1] + n); n += len(r[0])
    V = np.concatenate([r[0] for r in R]).astype(np.float32); F = np.concatenate(Fs); nn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V); [np.add.at(N, F[:, i], nn) for i in range(3)]; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    os.makedirs(f"{out}/lod{L}", exist_ok=True); np.savez(f"{out}/lod{L}/p_{part}.npz", V=V, F=np.c_[F, F[:, 0]].astype(np.int32), N=N * 0, C=np.full(len(V), 9, np.float32), M=np.concatenate([r[4] for r in R]).astype(np.int16), tone=np.concatenate([r[5] for r in R]).astype(np.float32), names=np.array(nm), B=np.concatenate([r[2] for r in R]).astype(np.int16), W=np.concatenate([r[3] for r in R]).astype(np.float32), bones=np.array(bn), FRn=d["FRn"], FRm=d["FRm"], kind=np.array([(len(r[0]), len(r[1]), 1 if i < len(J) else 0) for i, r in enumerate(R)], np.int32)); s = sum(len(r[1]) for r in R[:len(J)]); return len(F), s, len(J)
if __name__ == "__main__":
    out, L = sys.argv[1], int(sys.argv[2]); P = sys.argv[3].split(",") if len(sys.argv) > 3 else PARTS; tot = 0
    for p in P: n, s, k = low(out, L, p); tot += n; print(f"LOD{L} {p}: 삼각형 {n} (판 {k}개 {s} + 작은 부품 {n - s})", flush=True)
    print("합", tot)
