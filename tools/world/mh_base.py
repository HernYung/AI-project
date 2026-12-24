"""MakeHuman 바탕 몸(base.obj와 *.target.gz, CC0)을 numpy만으로 읽어 한 사람의 몸을 만든다. 확장 프로그램을 설치하지 않는다.
make(T, H) → dict(P 점(m, 앞 -Y, 위 +Z, +X = 그 사람의 왼쪽, 발바닥 0), F 면, UV, 조각). T = {타깃 이름: 세기}. l-·r-는 이름 앞을 빼고 쓰면 양쪽에 걸린다."""
import os, gzip, glob, functools; import numpy as np
D = "C:/코딩/게임개발/_참고자료/downloads/mpfb/x/data"
@functools.lru_cache(None)
def index(): return {os.path.basename(f)[:-10]: f for f in glob.glob(D + "/targets/**/*.target.gz", recursive=True) if "/expression/" not in f.replace("\\", "/")}
def read(f):
    i, d = [], []
    for l in gzip.open(f, "rt"):
        q = l.split()
        if len(q) == 4 and q[0].isdigit(): i.append(int(q[0])); d.append([float(x) for x in q[1:]])
    return np.array(i, int), np.array(d, float).reshape(-1, 3)
@functools.lru_cache(None)
def base():
    P, U, G, g = [], [], {}, None
    for l in open(D + "/3dobjs/base.obj"):
        if l[:2] == "v ": P.append([float(x) for x in l.split()[1:4]])
        elif l[:3] == "vt ": U.append([float(x) for x in l.split()[1:3]])
        elif l[:2] == "g ": g = l[2:].strip()
        elif l[:2] == "f ": G.setdefault(g, []).append([[int(x) - 1 for x in q.split("/")[:2]] for q in l.split()[1:]])
    return np.array(P), np.array(U), G
def names(k):
    I = index(); L = [k] if k in I else [q for q in ("l-" + k, "r-" + k) if q in I]
    if not L: raise KeyError(k)
    return L
def make(T, H=None, race=None, expr=()):
    P0, U, G = base(); P = P0.copy()
    for k, w in T.items():
        for n in names(k): i, d = read(index()[n]); P[i] += d * w
    conv = lambda X: np.stack([X[:, 0], -X[:, 2], X[:, 1]], 1) * .1
    body = np.array([[c[0] for c in f] for f in G["body"]]); buv = np.array([[c[1] for c in f] for f in G["body"]]); Q = conv(P); z0 = Q[:13380, 2].min(); h = np.ptp(Q[:13380, 2]); s = H / h if H else 1.; Q[:, 2] -= z0; Q *= s
    E = {}
    for k in expr: i, d = read(f"{D}/targets/expression/units/{race}/{k}.target.gz"); X = np.zeros_like(P); X[i] = d; E[k] = conv(X) * s
    grp = {k: np.unique([c[0] for f in v for c in f]) for k, v in G.items()}; fc = {k: np.array([[c[0] for c in f] for f in v]) for k, v in G.items() if k.startswith("helper")}
    return dict(P=Q, F=body, UV=U[buv], grp=grp, fc=fc, scale=s, h0=h, expr=E)
def marks(m):
    """얼굴 기준점(m)."""
    P = m["P"]; eye = P[m["grp"]["helper-l-eye"]]; c = (eye.max(0) + eye.min(0)) / 2; B = P[:13380]; mid = np.abs(B[:, 0]) < .004; f = B[mid & (B[:, 2] > c[2] - .13) & (B[:, 1] < c[1] + .02)]; tip = f[f[:, 1].argmin()]
    return dict(eye=c, eye_r=np.ptp(eye, axis=0) / 2, tip=tip, top=B[:, 2].max(), prof=f[f[:, 2].argsort()[::-1]])
if __name__ == "__main__":
    np.set_printoptions(precision=4, suppress=True)
    for r, g in (("asian", "female"), ("caucasian", "male")):
        T = {f"{r}-{g}-young": 1, f"universal-{g}-young-averagemuscle-averageweight": 1, f"{g}-young-averagemuscle-averageweight-idealproportions": 1}
        m = make(T); k = marks(m); print(r, g, "키", round(m["h0"], 3), k["eye"], k["eye_r"], k["tip"], k["top"]); print(k["prof"][::3])
