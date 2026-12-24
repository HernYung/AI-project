"""gear_kit으로 만든 물건의 겉모습을 함선(Tripo 외형) 수준으로 끌어올리는 굽기 단계. 기존 빌드 스크립트와 gear_kit은 고치지 않는다.
사용: blender -b --python surface_kit.py -- 빌드스크립트.py [그 스크립트의 인자...]
      (gear_kit._bake만 바꿔 끼운 뒤 빌드 스크립트를 그대로 돌린다. 부품 이름, 원점, 기준점, 출력 파일은 전과 같다.)
환경 변수: SURF_PARTS=a,b (이 부품만 만든다. outpost_kit처럼 AT 표가 있는 묶음용)  SURF_VIEW=1 (빌드 스크립트의 확인 그림도 그린다)  SURF_SEED=수
          SURF_WORK=폴더 (굽지 않고 <이름>_v00.blend를 남긴다. Sculpt로 부위별로 다듬는다)  SURF_USE=폴더/@_v12.blend (다듬은 파일로 굽는다. @ = 이름)
          SURF_TEX=ambientCG 폴더
하는 일
 1. cull: 다른 조각 속에 완전히 묻힌 면을 지운다(텍스처 칸을 돌려받는다).
 2. macro: 넓고 빈 면에 덧판·배관·상자 묶음·갈빗대를 실제 형태로 덧댄다(움직이는 부품은 빼고).
 3. high: 낮은 모델의 사본에 판 나눔(홈), 볼트, 환기구, 점검창, 움푹한 기계 칸을 새긴다. 낮은 모델로 색·ORM·노멀을 굽는다.
 4. shader: 판마다 다른 색·거칠기, 모서리 벗겨짐, 틈 때, 턱 아래로 흘러내린 때와 녹, 긁힘, 윗면 먼지, 번호·화살표·경고 띠.
색은 함선 텍스처에서 잰 값(TONE)이다. 글자와 표식은 decal_atlas()가 직접 그린다(글꼴 파일을 쓰지 않는다)."""
import bpy, bmesh, sys, os, math, random, time, runpy
import numpy as np
from mathutils import Vector, Matrix, kdtree
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gear_kit as gk, ship_kit as sk
SEED = int(os.environ.get("SURF_SEED", 7)); X, Z = Vector((1, 0, 0)), Vector((0, 0, 1)); INFO = {}
TEX = os.environ.get("SURF_TEX", "C:/코딩/게임개발/_참고자료/downloads/surface")      # ambientCG CC0 (SOURCES.md)
# 재질별 색(sRGB): 함선의 밝은 판·어두운 판 두 무리에 맞춘다. (색, 거칠기, 금속, 밝은 판인가)
TONE = dict(paint=((143, 141, 132), .56, .05, 1), paint2=((158, 156, 144), .60, .05, 1), shell=((134, 132, 123), .54, .06, 1), white=((176, 174, 162), .58, .02, 1), dark=((50, 49, 44), .54, .05, 0), gun=((66, 65, 60), .48, .14, 0),
            steel=((118, 115, 106), .42, .30, 0), orange=((158, 88, 32), .6, .03, 1), hazard=((164, 100, 34), .6, .03, 1))
HARD = {"paint", "paint2", "shell", "white", "dark", "gun"}          # 판을 나누는 재질
C = dict(cull=True, macro=.40, cell=3.0, special=.22, dark=.05, decal=.14, dust=.8, drip=.9, chip=1.0, bare=.30)
for _k in filter(None, os.environ.get("SURF_C", "").split(",")): C[_k.split("=")[0]] = float(_k.split("=")[1])      # 예: SURF_C=macro=0,cell=2

# ---------- 번호와 표식(직접 그린 획) ----------
G = dict(zip("0123456789", ("00 04 24 20 00", "03 14 10|00 20", "04 24 22 02 00 20", "04 24 20 00|02 22", "04 02 22|24 20", "24 04 02 22 20 00", "24 04 00 20 22 02", "04 24 10", "00 04 24 20 00|02 22", "22 02 04 24 20 00")))
G.update(A="00 03 14 23 20|02 22", B="00 04 14 23 12 02|12 21 10 00", C="24 04 00 20", D="00 04 14 23 21 10 00", E="24 04 00 20|02 12", F="24 04 00|02 12", H="00 04|20 24|02 22", I="10 14", K="00 04|24 02 20", L="04 00 20", M="00 04 12 24 20", N="00 04 20 24", O="00 04 24 20 00", P="00 04 24 22 02", R="00 04 24 22 02 20", S="24 04 02 22 20 00", T="04 24|14 10", U="04 00 20 24", V="04 10 24", W="04 00 12 20 24", X="00 24|04 20", Y="04 12 24|12 10")
G["-"] = "02 22"; G[" "] = ""
WORDS = ["07", "12", "A-3", "C-04", "31", "B-12", "E-7", "26", "NO STEP", "LIFT", "HOT", "24V", "VENT", "LOCK", "AIR", "KEEP CLEAR", "PULL", "FUEL", "MAX 80", "SEAL 4"]
def decal_atlas():
    """2048 한 장, 가로 4 × 세로 8칸(칸 512×256). 0~19 글자, 20~31 그림 표식."""
    im = bpy.data.images.get("sk_decals")
    if im: return im
    A = np.zeros((2048, 2048), np.float32); yy, xx = np.mgrid[0:256, 0:512].astype(np.float32)
    def seg(T, p, q, w):
        p, q = np.array(p, np.float32), np.array(q, np.float32); d = q - p; t = np.clip(((xx - p[0]) * d[0] + (yy - p[1]) * d[1]) / max(1e-6, d @ d), 0, 1); r = np.maximum(np.abs(xx - p[0] - t * d[0]), np.abs(yy - p[1] - t * d[1])); np.maximum(T, np.clip(w - r + .5, 0, 1), T)
    for k in range(32):
        T = np.zeros((256, 512), np.float32)
        if k < len(WORDS):
            s = WORDS[k]; n = len(s); ch = min(150, 440 / (n * .78)); w = ch * .5; x0 = 256 - (n * ch * .78 - ch * .28) / 2
            for i, c in enumerate(s):
                for st in filter(None, G[c].split("|")):
                    P = [(x0 + i * ch * .78 + int(a[0]) * w / 2, 128 - ch / 2 + int(a[1]) * ch / 4) for a in st.split()]
                    for a, b in zip(P, P[1:]): seg(T, a, b, ch * .062)
            if k % 3 == 0: seg(T, (40, 30), (472, 30), 5)
        elif k in (20, 21): [seg(T, a, b, 15) for a, b in (((90, 128), (400, 128)), ((400, 128), (310, 210)), ((400, 128), (310, 46)))]
        elif k in (22, 23): [seg(T, a, b, 9) for a, b in (((256, 226), (150, 36)), ((150, 36), (362, 36)), ((362, 36), (256, 226)), ((256, 160), (256, 105)), ((256, 72), (256, 68)))]
        elif k in (24, 25): [seg(T, (x, 40), (x, 216), w) for x, w in zip(range(70, 460, 30), (9, 4, 4, 9, 6, 3, 9, 3, 6, 9, 4, 9, 3))]
        elif k in (26, 27): [seg(T, (x, 40), (x + 88, 128), 14) or seg(T, (x + 88, 128), (x, 216), 14) for x in (90, 200, 310)]
        elif k in (28, 29): r = np.hypot(xx - 256, yy - 128); T = np.clip(8 - np.abs(r - 92), 0, 1); seg(T, (256, 8), (256, 90), 6); seg(T, (256, 166), (256, 248), 6); seg(T, (136, 128), (218, 128), 6); seg(T, (294, 128), (376, 128), 6)
        else: [seg(T, a, b, 6) for a, b in (((40, 40), (472, 40)), ((472, 40), (472, 216)), ((472, 216), (40, 216)), ((40, 216), (40, 40)))]; [seg(T, (70, y), (300 + 40 * (y % 3), y), 5) for y in (76, 108, 140, 172)]
        r, c = divmod(k, 4); A[r * 256:(r + 1) * 256, c * 512:(c + 1) * 512] = T
    im = bpy.data.images.new("sk_decals", 2048, 2048); im.colorspace_settings.name = "Non-Color"; px = np.ones((2048, 2048, 4), np.float32); px[..., :3] = A[..., None]; im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); return im

# ---------- 면 묶음과 자르기 ----------
def soup(objs, skip=()):
    """여러 물체의 면을 한 BVH로. skip 재질은 뺀다."""
    V, F = [], []
    for o in objs:
        n = len(V); V += [v.co.copy() for v in o.data.vertices]; mats = [m.name if m else "" for m in o.data.materials]
        F += [[n + i for i in p.vertices] for p in o.data.polygons if not mats or mats[min(p.material_index, len(mats) - 1)] not in skip]
    return BVHTree.FromPolygons(V, F, epsilon=0) if F else None
def inside(bvh, p, eps):
    """세 방향 모두에서 겉껍질을 나간 횟수가 들어간 횟수보다 많으면 속에 묻힌 점이다."""
    for d in (Vector((.31, .17, .935)), Vector((-.83, .45, -.33)), Vector((.4, -.88, .25))):
        d = d.normalized(); q = p.copy(); s = 0
        for _ in range(24):
            h, n, i, t = bvh.ray_cast(q, d)
            if h is None: break
            s += 1 if n.dot(d) > 0 else -1; q = h + d * eps
        if s < 1: return False
    return True
def cull(o, bvh, eps):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); dead = []
    for f in bm.faces:
        c = f.calc_center_median(); n = f.normal * eps * 4
        if not inside(bvh, c + n, eps): continue
        if all(inside(bvh, c.lerp(v.co, t) + n, eps) for v in f.verts for t in (.55, .97)): dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(me); bm.free(); return len(dead)
def regions(bm, names, lo):
    """재질이 같고 매끈하게 이어진 면 묶음 가운데 넓은 것."""
    seen, out = set(), []
    for f in bm.faces:
        if f in seen or names[f.material_index] not in HARD: continue
        st, R = [f], [f]; seen.add(f)
        while st:
            a = st.pop()
            for e in a.edges:
                for b in e.link_faces:
                    if b not in seen and b.material_index == a.material_index and a.normal.dot(b.normal) > .90: seen.add(b); st.append(b); R.append(b)
        if sum(x.calc_area() for x in R) > lo * lo: out.append(R)
    return out
def frame(F):
    """(가운데, 법선, 오른쪽, 위, 가로, 세로, 채움 비율, 휘었나). 위는 되도록 세상의 위쪽이라 글자가 바로 선다."""
    ar = [f.calc_area() for f in F]; A = sum(ar); n = sum((f.normal * a for f, a in zip(F, ar)), Vector()) / A; flat = n.length; vs = {v for f in F for v in f.verts}
    if flat < .35: n = max(F, key=lambda f: f.calc_area()).normal.copy()
    n.normalize(); u = Z - n * n.z if abs(n.z) < .85 else X - n * n.x; u.normalize(); r = u.cross(n); a = [v.co.dot(r) for v in vs]; b = [v.co.dot(u) for v in vs]; c0 = sum((f.calc_center_median() * w for f, w in zip(F, ar)), Vector()) / A
    w, h = max(a) - min(a), max(b) - min(b); c = c0 + r * ((max(a) + min(a)) / 2 - c0.dot(r)) + u * ((max(b) + min(b)) / 2 - c0.dot(u)); return c, n, r, u, w, h, A / max(1e-9, w * h), flat < .995
def fits(F, th):
    """폭 th만큼 줄여도 모양이 뒤집히지 않는가. 둘레를 평면에 펴서 확인한다(찢어진 조각을 막는 문지기)."""
    c, n, r, u, w, h, full, bent = frame(F)
    if bent or min(w, h) < th * 3: return False
    S = set(F); E = [e for f in F for e in f.edges if sum(x in S for x in e.link_faces) == 1]; nb = {}
    for e in E: [nb.setdefault(a, []).append(b) for a, b in (tuple(e.verts), tuple(e.verts)[::-1])]
    if not nb or any(len(v) != 2 for v in nb.values()): return False
    seen, lp, v0 = set(), [], next(iter(nb)); v = v0
    while v not in seen: seen.add(v); lp.append(v); v = next((x for x in nb[v] if x not in seen), v0)
    if len(lp) != len(nb): return False                                                    # 구멍이 있거나 두 덩이
    P = [Vector((v.co.dot(r), v.co.dot(u))) for v in lp]; k = len(P); A = sum(P[i].cross(P[(i + 1) % k]) for i in range(k)) / 2
    if A < 0: P.reverse()
    Q = []
    for i in range(k):
        a, b, c_ = P[i - 1], P[i], P[(i + 1) % k]; e, f = (b - a), (c_ - b)
        if e.length < 1e-7 or f.length < 1e-7: return False
        e.normalize(); f.normalize(); d = 1 + e.dot(f)
        if d < .35: return False                                                             # 뾰족한 구석
        Q.append(b + (Vector((-e.y, e.x)) + Vector((-f.y, f.x))) * th / d)
    if any((Q[(i + 1) % k] - Q[i]).dot(P[(i + 1) % k] - P[i]) <= 0 for i in range(k)): return False      # 짧은 변이 사라지거나 뒤집힌다
    return sum(Q[i].cross(Q[(i + 1) % k]) for i in range(k)) > .2 * abs(A)
def shrink(bm, F, th, d=0.0): return bmesh.ops.inset_region(bm, faces=F, thickness=th, depth=d, use_even_offset=True, use_boundary=True)["faces"]
def split(bm, R, size, rnd, cuts, lim):
    """면 묶음을 판으로 나눈다. 칸마다 목표 크기가 달라 큰 판과 작은 판이 섞인다."""
    out, st = [], [(R, 0)]
    while st:
        F, d = st.pop(); c, n, r, u, w, h, fill, bent = frame(F); goal = size * rnd.choice((.55, .8, 1.1, 1.7)); L, ax, S = (w, r, h) if w * rnd.uniform(.8, 1.25) >= h else (h, u, w)
        if d > 7 or (L < goal and w * h < goal * goal * 1.3) or L < lim * 2.2: out.append(F); continue
        k = rnd.choice((.5, .5, .36, .64, .28, .72)); k = min(max(k, lim / L), 1 - lim / L); lo = min(v.co.dot(ax) for f in F for v in f.verts); co = ax * (lo + L * k)
        ge = list({e for f in F for e in f.edges}) + list({v for f in F for v in f.verts}) + F; q = bmesh.ops.bisect_plane(bm, geom=ge, dist=size * 1e-4, plane_co=co, plane_no=ax); N = {g for g in q["geom"] if isinstance(g, bmesh.types.BMFace)} | {f for f in F if f.is_valid}
        a = [f for f in N if f.calc_center_median().dot(ax) < lo + L * k]; b = [f for f in N if f not in set(a)]
        if not a or not b: out.append(list(N)); continue
        for g in q["geom_cut"]:
            if isinstance(g, bmesh.types.BMVert): cuts.append((g.co.copy(), n.copy()))
        st += [(a, d + 1), (b, d + 1)]
    return out

# ---------- 조각(bm에 바로 넣는다) ----------
class Put:
    def __init__(s, bm, names): s.bm, s.names, s.cell = bm, names, None
    def face(s, vs, m, c):
        f = s.bm.faces.new(vs); f.material_index = s.names.index(m); f.smooth = False
        if s.cell: f[s.cell] = c
        return f
    def slab(s, c, r, u, n, w, h, t, m, k=.0, cham=.0, tone=.5):
        """바닥 없는 모깎은 상자. t = 높이, cham = 윗면이 줄어드는 폭, k = 모서리 자르기."""
        def loop(x, y, z):
            q = min(k, x * .8, y * .8); P = [(-x + q, -y), (x - q, -y), (x, -y + q), (x, y - q), (x - q, y), (-x + q, y), (-x, y - q), (-x, -y + q)] if q > 0 else [(-x, -y), (x, -y), (x, y), (-x, y)]
            return [s.bm.verts.new(c + r * a + u * b + n * z) for a, b in P]
        cham = min(cham, w * .3, h * .3); L = [loop(w / 2, h / 2, -t * .3), loop(w / 2, h / 2, t - cham), loop(w / 2 - cham, h / 2 - cham, t)]
        for a, b in zip(L, L[1:]): [s.face((a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i]), m, tone) for i in range(len(a))]
        s.face(L[-1], m, tone)
    def rod(s, p, q, R, n, m, tone=.5, caps=True, cone=1.0):
        d = (q - p).normalized(); a = d.orthogonal().normalized(); b = d.cross(a); L = [[s.bm.verts.new(z + (a * math.cos(t) + b * math.sin(t)) * R * g) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)] for z, g in ((p, 1), (q, cone))]
        for i in range(n): f = s.face((L[0][i], L[0][(i + 1) % n], L[1][(i + 1) % n], L[1][i]), m, tone); f.smooth = n > 6
        if caps: s.face(L[1], m, tone); s.face(L[0][::-1], m, tone)
    def bolt(s, p, n, R, m="steel"): s.rod(p - n * R * .3, p + n * R * .28, R * 1.5, 14, m, .4, True, .92); s.rod(p + n * R * .2, p + n * R * .75, R, 6, m, .7, True, .9)
    def tube(s, W, R, n, m, tone=.5):
        """점들을 잇는 굽은 관(끊김 없이). 손잡이, 난간, 늘어진 전선."""
        K = len(W); T = [(W[min(i + 1, K - 1)] - W[max(i - 1, 0)]).normalized() for i in range(K)]; a = T[0].orthogonal().normalized(); L = []
        for p, d in zip(W, T): a = (a - d * a.dot(d)).normalized(); b = d.cross(a); L.append([s.bm.verts.new(p + (a * math.cos(q) + b * math.sin(q)) * R) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)])
        for u, v in zip(L, L[1:]):
            for i in range(n): f = s.face((u[i], u[(i + 1) % n], v[(i + 1) % n], v[i]), m, tone); f.smooth = True
        s.face(L[0][::-1], m, tone); s.face(L[-1], m, tone)
    def bead(s, a, b, n, R, m, rnd):
        """용접 비드: 물고기 비늘처럼 겹친 납작한 알갱이 줄."""
        d = b - a; L = d.length; d = d.normalized(); c = n.cross(d); k = max(2, int(L / (R * .8)))
        for i in range(k):
            o = a + d * L * (i + .5) / k + c * R * rnd.uniform(-.12, .12); g = R * rnd.uniform(.88, 1.12); top = s.bm.verts.new(o + n * g * .55 - d * g * .3); q = [s.bm.verts.new(o + d * math.cos(x) * g * .8 + c * math.sin(x) * g - n * g * .15) for x in np.linspace(0, 2 * math.pi, 8, endpoint=False)]; mid_ = [s.bm.verts.new(o + d * (math.cos(x) * .55 - .1) * g + c * math.sin(x) * g * .72 + n * g * .36) for x in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
            for j in range(8):
                for f in (s.face((q[j], q[(j + 1) % 8], mid_[(j + 1) % 8], mid_[j]), m, .35), s.face((mid_[j], mid_[(j + 1) % 8], top), m, .35)): f.smooth = True

def clear(bvh, F, c, n, r, u, w, h, H, off):
    """판 위 H 높이까지 비었는가(3×3점). 이미 무언가 붙은 자리에는 덧대지 않는다."""
    return all(bvh.ray_cast(c + r * w * a + u * h * b + n * off, n, H)[0] is None for a in (-.42, 0, .42) for b in (-.42, 0, .42))

def macro(o, bvh, mod, rnd, fill):
    """넓은 빈 면에 실제 형태를 덧댄다. 원래 면은 건드리지 않고 바닥 없는 조각만 더한다."""
    names = [m.name for m in o.data.materials]
    for k in ("paint", "paint2", "dark", "gun", "steel"):
        if k not in names: o.data.materials.append(sk_mat(k)); names.append(k)
    src = bmesh.new(); src.from_mesh(o.data); new = bmesh.new(); P = Put(new, names); done = 0
    for R in regions(src, names, mod * .55):
        base = names[R[0].material_index]
        for F in split(src, R, mod * 1.15, rnd, [], mod * .3):
            c, n, r, u, w, h, full, bent = frame(F); lo = min(w, h); H = mod * rnd.choice((.028, .04, .055))
            if lo < mod * .3 or rnd.random() > fill or n.z < -.6 or not clear(bvh, F, c, n, r, u, w, h, H * 6, mod * .004): continue
            alt = rnd.choice(("paint2", "paint", "gun") if base in ("paint", "paint2", "shell", "white") else ("dark", "gun", "paint")); kind = rnd.random(); done += 1
            if bent or full < .9 or kind < .5:                                            # 덧판: 칸 모양을 그대로 안으로 줄여 올린다
                t = bmesh.new(); M = {}
                for f in F: t.faces.new([M.setdefault(v, None) or M.__setitem__(v, t.verts.new(v.co)) or M[v] for v in f.verts])
                for f in t.faces: f.normal_update()
                g = lo * rnd.uniform(.07, .13)
                if not fits(list(t.faces), g + H * .6): t.free(); done -= 1; continue
                q = shrink(t, list(t.faces), g); bmesh.ops.delete(t, geom=q, context="FACES"); keep = list(t.faces)
                for v in {v for f in keep for v in f.verts}: v.co -= n * H * .2
                shrink(t, keep, H * .05, H); shrink(t, keep, H * .45, H * .4)
                M = {v: new.verts.new(v.co) for v in t.verts}
                for f in t.faces: P.face([M[v] for v in f.verts], alt, .5)
                t.free()
            elif kind < .68:                                                               # 배관 다발과 죔쇠
                (ax, L), (bx, B) = ((r, w), (u, h)) if w >= h else ((u, h), (r, w)); R_ = min(H * .55, B * .07); k = rnd.choice((2, 3))
                for i in range(k): d = bx * (i - (k - 1) / 2) * R_ * 2.9; e = L * rnd.uniform(.36, .44); P.rod(c + d - ax * e + n * R_ * 1.2, c + d + ax * e + n * R_ * 1.2, R_, 8, rnd.choice(("steel", "dark", "gun"))); [P.slab(c + d + ax * e * s, ax, bx, n, R_ * 3, R_ * 2.7, R_ * 2.7, "gun", 0, R_ * .4) for s in (-1, 1)]
                [P.slab(c + ax * L * s, ax, bx, n, R_ * 1.8, R_ * 2.9 * k + R_ * 2, R_ * 2.5, "dark", 0, R_ * .5) for s in (-.2, .2)]
            elif kind < .86:                                                               # 상자 묶음
                for i in range(rnd.choice((2, 3, 4))): bw, bh = w * rnd.uniform(.16, .38), h * rnd.uniform(.16, .38); P.slab(c + r * rnd.uniform(-1, 1) * (w * .42 - bw / 2) + u * rnd.uniform(-1, 1) * (h * .42 - bh / 2), r, u, n, bw, bh, H * rnd.uniform(.8, 2.4), rnd.choice((alt, "gun", "dark")), min(bw, bh) * .16, H * .35)
            else:                                                                          # 갈빗대
                (ax, L), (bx, B) = ((r, w), (u, h)) if w >= h else ((u, h), (r, w)); k = max(3, min(7, int(L / (mod * .16))))
                for i in range(k): P.slab(c + ax * L * .8 * ((i + .5) / k - .5), ax, bx, n, L * .8 / k * .45, B * .72, H * 1.3, alt, 0, H * .5)
    src.free(); me = bpy.data.meshes.new("macro"); bmesh.ops.triangulate(new, faces=[f for f in new.faces if len(f.verts) > 4]); new.to_mesh(me); new.free(); [me.materials.append(m) for m in o.data.materials]
    x = bpy.data.objects.new("macro", me); bpy.context.collection.objects.link(x); t = sum(len(p.vertices) - 2 for p in me.polygons); sk.pick([x]); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35)); sk.pick([o, x]); bpy.ops.object.join(); return done, t

def sk_mat(k): return bpy.data.materials.get(k) or bpy.data.materials.new(k)

def high(o, bvh, mod, rnd):
    """낮은 모델 사본에 새긴 높은 모델. 속성: cell(판마다 난수), grv(홈), duv(표식 자리와 번호)."""
    h_ = o.copy(); h_.data = o.data.copy(); h_.name = o.name + "_hi"; bpy.context.collection.objects.link(h_); names = [m.name for m in h_.data.materials]
    for k in ("paint", "paint2", "dark", "gun", "steel", "hazard", "rubber"):
        if k not in names: h_.data.materials.append(sk_mat(k)); names.append(k)
    bm = bmesh.new(); bm.from_mesh(h_.data); cell = bm.faces.layers.float.new("cell"); grv = bm.faces.layers.float.new("grv"); duv = bm.loops.layers.float_vector.new("duv"); P = Put(bm, names); P.cell = cell; cuts, cells = [], []; ix = names.index
    for f in bm.faces: f[cell] = .5
    for R in regions(bm, names, mod * .15):
        base = names[R[0].material_index]; t = rnd.random()
        for F in split(bm, R, mod * .52 * C["cell"] * (1 if TONE[base][3] else 1.6), rnd, cuts, mod * .10): cells.append((F, base))
    W, D = mod * .0065, mod * .009; stat = {}
    for F, base in cells:
        F = [f for f in F if f.is_valid]
        if not F: continue
        c, n, r, u, w, h, full, bent = frame(F); lo = min(w, h); q = rnd.random(); lightp = TONE[base][3]
        if lo < W * 5 or not fits(F, W):
            for f in F: f[cell] = q
            continue
        ring = shrink(bm, F, W)
        for f in ring: f[grv] = 1; f[cell] = q
        free = clear(bvh, F, c, n, r, u, w, h, mod * .05, mod * .003); kind = "plate"; m = base
        if lightp and rnd.random() < C["dark"] and lo > mod * .14: m = rnd.choice(("gun", "dark", "paint2"))
        elif not lightp and rnd.random() < .10 and free: m = "paint"
        if free and full > .9 and not bent and lo > mod * .16 and rnd.random() < C["special"]: kind = rnd.choice(("vent", "bay", "hatch", "hatch", "sunk", "lip"))
        elif lo > mod * .2: kind = rnd.choice(("plate", "plate", "lip", "sunk"))
        need = dict(lip=lo * .07 + D * .3, sunk=lo * .09 + D * .35, hatch=lo * .16 + D * .3, vent=lo * .12 + D * .5, bay=lo * .10 + D * .8).get(kind, 0)
        if need and not fits(F, need * 1.15): kind = "plate"
        if kind == "plate" and free and full > .9 and max(w, h) > lo * 2.6 and lo > mod * .07 and lightp and rnd.random() < .22: kind = "hazard"
        stat[kind] = stat.get(kind, 0) + 1
        for f in F: f[cell] = q; f.material_index = ix(m)
        def sink(th, d, g=0.0, mm=None, slope=.5):
            e = shrink(bm, F, th); e2 = shrink(bm, F, abs(d) * slope, d)
            for f in e + e2: f[cell] = q; f.material_index = ix(m)
            for f in e2: f[grv] = g
            if mm:
                for f in F: f.material_index = ix(mm)
        surf = c + n * ((sum((f.calc_center_median() for f in F), Vector()) / len(F)) - c).dot(n); sw, sh = w - W * 2, h - W * 2
        if kind == "lip": sink(lo * .07, D * .55)
        elif kind == "sunk": sink(lo * .09, -D * .7, .5)
        elif kind == "hatch":
            k = lo * .16; sink(k, -D, 1.0, None, .3); P.slab(surf - n * D, r, u, n, sw - k * 2 - W * 2.5, sh - k * 2 - W * 2.5, D * 1.15, m, lo * .10, D * .4, rnd.random())
            a, b = (r, u) if w > h else (u, r); P.slab(surf + b * lo * .16, a, b, n, lo * .26, lo * .05, D * 1.5, "dark", 0, D * .3); [P.bolt(surf + r * sw * .5 * i - r * k * .5 * i + u * (sh * .5 - k * .5) * j, n, min(lo * .022, mod * .010), m) for i in (-1, 1) for j in (-1, 1)]
        elif kind == "vent":
            k = lo * .12; d = D * 2.4; sink(k, -d, .8, "dark", .2); (a, L), (b, B) = ((r, sw - k * 2), (u, sh - k * 2)) if w >= h else ((u, sh - k * 2), (r, sw - k * 2)); a, L, b, B = (a, L, b, B) if rnd.random() < .5 else (b, B, a, L); g = mod * .034; N = max(3, int(B / g)); tilt = (n + b * .55).normalized()
            for i in range(N): P.slab(surf - n * d * .75 + b * B * ((i + .5) / N - .5), a, tilt.cross(a), tilt, L * .98, B / N * .62, d * .42, rnd.choice((m, m, "gun")), 0, d * .08, .5)
        elif kind == "bay":
            k = lo * .10; d = D * 3; sink(k, -d, .8, "dark", .25); fl = surf - n * d; (a, L), (b, B) = ((r, sw - k * 2.4), (u, sh - k * 2.4)) if w >= h else ((u, sh - k * 2.4), (r, sw - k * 2.4))
            for i in range(rnd.choice((2, 3))): y = b * B * rnd.uniform(-.42, .42); R_ = min(d * .42, B * .07); P.rod(fl + y - a * L * .48 + n * R_, fl + y + a * L * .48 + n * R_, R_, 12, rnd.choice(("steel", "gun", "rubber")), rnd.random())
            for i in range(rnd.choice((4, 6, 8))): bw, bh = L * rnd.uniform(.08, .24), B * rnd.uniform(.12, .36); P.slab(fl + a * rnd.uniform(-.5, .5) * (L - bw) + b * rnd.uniform(-.5, .5) * (B - bh), a, b, n, bw, bh, d * rnd.uniform(.4, .95), rnd.choice(("gun", "steel", base, "dark")), min(bw, bh) * .2, d * .12, rnd.random())
        elif kind == "hazard":
            for f in F:
                for l in f.loops: v = l.vert.co - c; l[duv] = Vector((v.dot(r) / lo, v.dot(u) / lo, 50))
        if kind in ("plate", "lip", "sunk") and lo > mod * .15 and not bent and full > .75:
            if rnd.random() < .6:                                                          # 네 귀 볼트. 넓은 판은 변을 따라 더
                k = lo * .10; R_ = min(lo * .026, mod * .011); nu = 1 + (w > mod * .7) + (w > mod * 1.2); nv = 1 + (h > mod * .7) + (h > mod * 1.2); top = surf + n * (D * .55 if kind == "lip" else 0)
                pts = {(round(x, 3), round(y, 3)) for x in np.linspace(-1, 1, nu + 1) for y in (-1, 1)} | {(x, round(y, 3)) for y in np.linspace(-1, 1, nv + 1) for x in (-1, 1)}; k2 = k if kind == "plate" else lo * .035 + R_
                if full > .97: [P.bolt(top + r * x * (sw / 2 - k2) + u * y * (sh / 2 - k2), n, R_ if kind == "plate" else R_ * .7, m) for x, y in sorted(pts)]
            if free and rnd.random() < C["decal"] * (1.8 if lo > mod * .3 else 1):
                k = min(sw * .62, sh * 1.24, mod * .62); tile = rnd.randrange(32); off = r * (sw / 2 - k * .62) * rnd.choice((-1, 0, 1)) * .8 + u * (sh / 2 - k * .33) * rnd.choice((-1, 0, 1)) * .8
                for f in F:
                    for l in f.loops: v = l.vert.co - c - off; l[duv] = Vector((v.dot(r) / k + .5, v.dot(u) / (k / 2) + .5, tile + 1))
    if cuts:                                                                              # 자른 선 위의 점만 아래로 눌러 홈을 만든다
        kd = kdtree.KDTree(len(cuts)); [kd.insert(p, i) for i, (p, _) in enumerate(cuts)]; kd.balance()
        for v in bm.verts:
            p, i, d = kd.find(v.co)
            if d < mod * 2e-4: v.co -= cuts[i][1] * D
    bm.to_mesh(h_.data); bm.free(); return h_, stat

# ---------- 칠 ----------
def shade(m, mod, zlo, zhi, big):
    """함선 외판의 낡은 칠. 길이는 모두 mod(판 하나쯤의 크기)에 맞춘다."""
    k0 = sk.PAL.get(m.name, ((90, 90, 84), .6, 0, .5, .5)); c, rough, metal, light = TONE.get(m.name, (k0[0], k0[1], k0[2], 0)); hard = m.name in TONE; chip = C["chip"] * (1 if hard else 0); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); K = nt.links.new
    def nd(t, **k): x = nt.nodes.new(t); [setattr(x, a, b) for a, b in k.items()]; return x
    def put(v, s):
        if hasattr(v, "node"): K(v, s)
        else: s.default_value = v
    def f(op, a, b=0.0, clamp=False): x = nd("ShaderNodeMath", operation=op, use_clamp=clamp); put(a, x.inputs[0]); put(b, x.inputs[1]); return x.outputs[0]
    mul = lambda *a: a[0] if len(a) == 1 else f("MULTIPLY", a[0], mul(*a[1:])); add = lambda a, b: f("ADD", a, b); inv = lambda a: f("SUBTRACT", 1.0, a)
    def ramp(v, a, b): x = nd("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); lo, hi = min(a, b), max(a, b); K(v, x.inputs[0]); x.inputs[1].default_value = lo; x.inputs[2].default_value = hi; x.inputs[3].default_value = 0 if a < b else 1; x.inputs[4].default_value = 1 if a < b else 0; return x.outputs[0]
    rgb = lambda c: (*sk.lin(c), 1)
    def mix(t, a, b, mode="MIX"): x = nd("ShaderNodeMix", data_type="RGBA", blend_type=mode, clamp_factor=True); put(t, x.inputs[0]); put(a, x.inputs[6]); put(b, x.inputs[7]); return x.outputs[2]
    geo = nd("ShaderNodeNewGeometry"); Pn = geo.outputs["Position"]; at = lambda n: nd("ShaderNodeAttribute", attribute_name=n); cell = at("cell").outputs["Fac"]; grv = at("grv").outputs["Fac"]; duv = at("duv").outputs["Vector"]
    wn = nd("ShaderNodeTexWhiteNoise", noise_dimensions="1D"); K(cell, wn.inputs["W"]); r2 = nd("ShaderNodeSeparateColor"); K(wn.outputs["Color"], r2.inputs[0]); ra, rb, rc = r2.outputs
    def noise(sc, det=5, st=None, dist=0.0, shift=None):
        v = Pn
        if st: mp = nd("ShaderNodeMapping"); mp.inputs["Scale"].default_value = st; K(Pn, mp.inputs[0]); v = mp.outputs[0]
        x = nd("ShaderNodeTexNoise", noise_dimensions="4D"); x.inputs["Scale"].default_value = sc / mod; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = .6; x.inputs["Distortion"].default_value = dist; K(v, x.inputs["Vector"])
        put(shift if shift is not None else 0.0, x.inputs["W"]); return x.outputs[0]
    nz = nd("ShaderNodeSeparateXYZ"); K(geo.outputs["Normal"], nz.inputs[0]); up = nz.outputs[2]; wall = ramp(f("ABSOLUTE", up), .75, .35)
    def ao(dist, normal=None, smp=16):
        x = nd("ShaderNodeAmbientOcclusion", samples=smp); x.inputs["Distance"].default_value = dist * mod
        if normal: x.inputs["Normal"].default_value = normal
        return x.outputs["AO"]
    def edge(rad, a, b): x = nd("ShaderNodeBevel", samples=8); x.inputs["Radius"].default_value = rad * mod; d = nd("ShaderNodeVectorMath", operation="DOT_PRODUCT"); K(x.outputs[0], d.inputs[0]); K(geo.outputs["Normal"], d.inputs[1]); return ramp(d.outputs["Value"], a, b)
    wide, tight, above = ao(.55), ao(.07), ao(.9, (0, 0, 1)); cw, ct = ramp(wide, .95, .25), ramp(tight, .92, .35); conv = inv(ct)
    e1, e2 = mul(edge(.012, .995, .90), conv), mul(edge(.045, .995, .86), conv)
    big_, mid, fine, grain = noise(1.3, 4), noise(5, 6), noise(24, 6), noise(110, 3); run = noise(1, 5, (13, 13, .8), .2); s1, s2 = noise(1, 3, (2.2, 2.2, 95), .5, mul(ra, 9.0)), noise(1, 3, (90, 24, 3), .5, mul(rb, 9.0))
    base = rgb(c); tone = add(.88, mul(cell, .22)) if hard else 1.0; hv = nd("ShaderNodeVectorMath", operation="SCALE"); hv.inputs[0].default_value = base[:3]; put(tone, hv.inputs["Scale"]); col = hv.outputs[0]
    if hard: col = mix(mul(rb, .20), col, mix(rc, rgb((c[0] * 1.04, c[1] * .98, c[2] * .93)), rgb((c[0] * .93, c[1] * 1.0, c[2] * 1.03))))          # 판마다 따뜻하거나 차갑게
    col = mix(.42, col, mix(ramp(big_, .3, .72), (.62, .62, .60, 1), (1.0, 1.0, 1.0, 1)), "MULTIPLY"); col = mix(.28, col, mix(ramp(mid, .3, .7), (.66, .65, .62, 1), (1, 1, 1, 1)), "MULTIPLY"); col = mix(mul(ramp(mid, .45, .75), .03), col, (1, 1, .97, 1), "SCREEN") if hard and light else col
    def img(n, kind, tile, ch=None, shift=0.0):
        """실제 사진에서 뜬 닳음 무늬를 상자 투영으로 입힌다. tile = 한 장의 크기(판 단위 배수)."""
        v = nd("ShaderNodeVectorMath", operation="SCALE"); K(Pn, v.inputs[0]); v.inputs["Scale"].default_value = 1 / (tile * mod); w = v.outputs[0]
        if hasattr(shift, "node"): c3 = nd("ShaderNodeCombineXYZ"); [K(shift, c3.inputs[i]) for i in range(3)]; q = nd("ShaderNodeVectorMath", operation="ADD"); K(w, q.inputs[0]); K(c3.outputs[0], q.inputs[1]); w = q.outputs[0]
        f_ = f"{TEX}/{n}/{n}_2K-JPG_{kind}.jpg"; i = bpy.data.images.load(f_, check_existing=True); i.colorspace_settings.name = "Non-Color"; x = nd("ShaderNodeTexImage", image=i, projection="BOX", projection_blend=.15); K(w, x.inputs[0]); return x.outputs[0]
    inkd = 0.0
    if hard:                                                                              # 표식: 자리 안에서만, 닳은 채로
        sp = nd("ShaderNodeSeparateXYZ"); K(duv, sp.inputs[0]); du, dv, dk = sp.outputs; T = f("ROUND", f("SUBTRACT", dk, 1.0)); insd = mul(f("GREATER_THAN", dk, .5), f("LESS_THAN", dk, 40.0), f("GREATER_THAN", du, .01), f("LESS_THAN", du, .99), f("GREATER_THAN", dv, .02), f("LESS_THAN", dv, .98))
        cx = nd("ShaderNodeCombineXYZ"); K(f("DIVIDE", add(f("FLOORED_MODULO", T, 4.0), du), 4.0), cx.inputs[0]); K(f("DIVIDE", add(f("FLOOR", f("DIVIDE", T, 4.0)), dv), 8.0), cx.inputs[1]); tx = nd("ShaderNodeTexImage", image=decal_atlas(), extension="CLIP"); K(cx.outputs[0], tx.inputs[0])
        rub = ramp(fine, .66, .52); inkd = mul(tx.outputs[0], insd, rub, .88); col = mix(inkd, col, rgb((34, 33, 30) if light else (176, 172, 158)))
        hz = f("GREATER_THAN", dk, 45.0); sw = ramp(f("FRACT", mul(add(du, dv), .9)), .46, .54); col = mix(mul(hz, ramp(mid, .72, .55)), col, mix(sw, rgb((172, 104, 34)), rgb((38, 36, 32))))
    if hard:
        gg = ramp(img("PaintedMetal012", "Roughness", 3.1, shift=mul(rc, 3.0)), .25, .75); col = mix(.22, col, mix(gg, (.72, .70, .66, 1), (1.06, 1.06, 1.05, 1)), "MULTIPLY")
        col = mix(mul(e2, .55), col, mix(.5, col, rgb((206, 203, 190))))                     # 넓고 부드러운 모서리 바램
    scr = mul(ramp(img("Scratches003", "Opacity", 1.7, shift=mul(ra, 7.0)), .10, .45), ramp(big_, .36, .60), chip); col = mix(mul(scr, .5), col, rgb([min(255, x * 1.45 + 18) for x in c]))
    ch = mul(ramp(add(mul(e2, .5), mul(fine, .62)), .55, .63), e2, ramp(mid, .40, .58), chip); ch2 = mul(ramp(img("PaintedMetal004", "Metalness", 2.3, shift=mul(rb, 5.0)), .35, .65), ramp(add(big_, mul(e2, .28)), .56, .66), ramp(e2, .10, .55), chip, C["bare"]); bare = f("MAXIMUM", f("MAXIMUM", ch, mul(e1, ramp(mid, .30, .5), chip)), ch2)
    col = mix(mul(bare, .85), col, mix(ramp(mid, .42, .66), rgb((168, 164, 150) if light else (142, 138, 126)), rgb((74, 60, 48)) if light else rgb((120, 114, 100))))
    col = mix(mul(cw, .55), col, (.30, .285, .26, 1), "MULTIPLY")                             # 넓은 가림: 덩어리 밑이 부드럽게 어두워진다
    dr = C["drip"]; ledge = ramp(above, .82, .25); drip = mul(ledge, wall, f("MAXIMUM", ramp(img("Leaking012C", "Roughness", 1.3), .13, .05), mul(ramp(run, .46, .68), .7)), .72 * dr); col = mix(drip, col, mix(.8, col, (.12, .105, .085, 1), "MULTIPLY")); rust = mul(ledge, wall, ramp(noise(1, 4, (22, 22, .9), 0, 3.0), .60, .72), .55 * dr if hard else 0.0); col = mix(rust, col, rgb((104, 62, 36)))
    line = f("MAXIMUM", mul(ct, .9), mul(grv, .58)); col = mix(mul(ct, ramp(mid, .42, .62), .5 if hard else 0.0), col, rgb((92, 58, 36))); col = mix(line, col, rgb((22, 20, 17)))
    sz = nd("ShaderNodeSeparateXYZ"); K(Pn, sz.inputs[0]); low = ramp(sz.outputs[2], zlo + (zhi - zlo) * .10, zlo) if big else 0.0; ds = C["dust"] * (1.0 if big else .35)
    dust = f("MINIMUM", mul(f("MAXIMUM", mul(ramp(up, .55, .95), add(.28, mul(ramp(mid, .35, .65), .45))), mul(low, add(.25, mul(ramp(mid, .35, .7), .45)))), ds), .75); col = mix(dust, col, rgb((146, 124, 96)))
    rg = add(rough, add(mul(f("SUBTRACT", ra, .5), .16 if hard else 0.0), add(mul(f("SUBTRACT", mid, .5), .30), mul(f("SUBTRACT", fine, .5), .28)))); rg = f("SUBTRACT", rg, mul(bare, .20)); rg = f("SUBTRACT", rg, mul(drip, .16)); rg = add(add(rg, mul(line, .22)), mul(dust, .35)); rg = f("MINIMUM", f("MAXIMUM", rg, .26), .96)
    orm = nd("ShaderNodeCombineColor"); K(add(mul(wide, tight, .8), .2), orm.inputs[0]); K(rg, orm.inputs[1]); K(f("MINIMUM", add(mul(metal, inv(line)), mul(bare, inv(line), .30)), 1.0), orm.inputs[2])
    hgt = add(mul(mid, .25), add(mul(fine, .30), mul(grain, .10))); hgt = f("SUBTRACT", f("SUBTRACT", hgt, mul(bare, .55)), mul(scr, .35)); hgt = add(hgt, mul(dust, .3)); bp = nd("ShaderNodeBump"); bp.inputs["Strength"].default_value = (.13 if light else .22) if hard else .35; bp.inputs["Distance"].default_value = .006 * mod; K(hgt, bp.inputs["Height"])
    ob = nd("ShaderNodeBevel", samples=6); ob.inputs["Radius"].default_value = .013 * mod; K(ob.outputs[0], bp.inputs["Normal"])
    out = nd("ShaderNodeOutputMaterial"); em = nd("ShaderNodeEmission"); bs = nd("ShaderNodeBsdfPrincipled"); K(bp.outputs[0], bs.inputs["Normal"])
    def use(kind):
        if kind == "look": s3 = nd("ShaderNodeSeparateColor"); K(orm.outputs[0], s3.inputs[0]); K(col, bs.inputs["Base Color"]); K(s3.outputs[1], bs.inputs["Roughness"]); K(s3.outputs[2], bs.inputs["Metallic"]); K(bs.outputs[0], out.inputs[0])
        elif kind == "normal": K(bs.outputs[0], out.inputs[0])
        else: K(col if kind == "color" else orm.outputs[0], em.inputs[0]); K(em.outputs[0], out.inputs[0])
    return use

# ---------- 굽기(gear_kit._bake 자리) ----------
def bake(main, name, out, size):
    T0 = time.time(); S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = 32; S.render.bake.margin = max(2, round(size * .0012))
    rnd = random.Random(f"{name}{SEED}"); rest, only = [], []; tri = lambda L: sum(len(p.vertices) - 2 for o in L for p in o.data.polygons); v = np.array([w.co for o in main for w in o.data.vertices]); big = S["gear_scale"] >= 1; ext = np.sort(np.ptp(v, axis=0)); one = max(float(np.sort(np.ptp(np.array([w.co for w in o.data.vertices]), axis=0))[1]) for o in main)
    mod = C.get("mod") or (min(max(one * .30, .30), .85) if big else min(max(one * .42, .3), 1.0)); t0 = tri(main); allb = soup(main); eps = mod * 1e-4
    for o in main:
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
        bad = [o.data.materials[p.material_index].name not in sk.PAL for p in o.data.polygons]
        if all(bad): o.hide_render = True; only.append(o); continue
        if any(bad):
            sk.pick(o); S.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
            r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
        sk.pick(o); bpy.ops.object.material_slot_remove_unused()
    L = [o for o in main if o not in only]; gone = 0; add = [0, 0]; still = INFO.get("still", set())
    for o in L:
        if C["cull"]: gone += cull(o, soup([o]), eps)
        if o.name in still and C["macro"]: a, b = macro(o, allb, mod, rnd, C["macro"]); add[0] += a; add[1] += b
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
    allb = soup(L + [r for _, r in rest] + only); H, stat = [], {}; WORK, USE = os.environ.get("SURF_WORK"), os.environ.get("SURF_USE")
    if USE:                                                                                # 손으로 다듬은 파일의 낮은·높은 모델을 쓴다
        with bpy.data.libraries.load(USE.replace("@", name)) as (s_, d_): d_.objects = [n for n in s_.objects if n in {o.name for o in L} | {o.name + "_hi" for o in L}]
        G_ = {o.name.split(".")[0]: o for o in d_.objects}
        for o in L: o.data = G_[o.name].data.copy(); h = G_[o.name + "_hi"]; bpy.context.collection.objects.link(h); h.hide_render = False; h.location = o.location; h.parent = None; H.append(h)
        for o in L:
            if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
    for o in L if not USE else ():
        h, st = high(o, allb, mod, rnd); H.append(h); [stat.__setitem__(k, stat.get(k, 0) + n) for k, n in st.items()]
    print("G 형태", name, "판 단위", round(mod, 3), "묻힌 면", gone, "덧댄 곳/삼각형", add, "삼각형", t0, "→", tri(L) + tri([r for _, r in rest]) + tri(only), "높은 모델", tri(H), stat, "초", round(time.time() - T0, 1))
    if WORK and not USE:                                                                   # 다듬을 파일을 남기고, 굽지 않는다
        S["mod"] = mod; S["big"] = big; S["low"] = [o.name for o in L]; os.makedirs(WORK, exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/{name}_v00.blend", copy=True)
        for o, h in zip(L, H): o.data = h.data; bpy.data.objects.remove(h)
        for o in only: o.hide_render = False
        for o, r in rest: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
        return
    T1 = time.time(); sk.pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0015); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=.0015); bpy.ops.object.mode_set(mode="OBJECT"); T2 = time.time()
    for o, h in zip(L, H): h.matrix_world = o.matrix_world
    bpy.context.view_layer.update(); z = [(h.matrix_world @ Vector(c)).z for h in H for c in h.bound_box]; use = [shade(m, mod, min(z), max(z), big) for m in {sl.material for h in H for sl in h.material_slots if sl.material}]
    g = bpy.data.materials.new(name); g.use_nodes = True; nt = g.node_tree; tx = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = tx; IM = {}; B = S.render.bake
    for o in L: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons)); o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = False; o.hide_render = True
    B.use_selected_to_active = True; B.use_cage = False; B.cage_extrusion = mod * .022; B.max_ray_distance = mod * .075
    for kind in ("color", "orm", "normal"):
        im = IM[kind] = bpy.data.images.new(f"{name}_{kind}", size, size); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"; tx.image = im; [u(kind) for u in use]; S.cycles.samples = 16 if kind == "normal" else 32
        for i, (o, h) in enumerate(zip(L, H)): o.hide_render = False; sk.pick([o, h]); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=i == 0); o.hide_render = True
        im.filepath_raw = f"{out}/{name}_{kind}.png"; im.file_format = "PNG"; im.save()
    B.use_selected_to_active = False; nt.nodes.remove(tx); b = nt.nodes["Principled BSDF"]
    def tex(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = IM[k]; return x
    nt.links.new(tex("color").outputs[0], b.inputs["Base Color"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm").outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    for h in H: me = h.data; bpy.data.objects.remove(h); bpy.data.meshes.remove(me)
    for o in L: o.hide_render = False; o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = True
    for o in only: o.hide_render = False
    for o, r in rest: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
    for m in bpy.data.materials:
        if m.name in sk.EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 5
        elif m.name == "Glass": m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .55; m.surface_render_method = "BLENDED"
    print("G 시간", name, size, "형태", round(T1 - T0, 1), "UV", round(T2 - T1, 1), "굽기", round(time.time() - T2, 1), "합", round(time.time() - T0, 1))

# ---------- 눈으로 보며 다듬기 ----------
class Sculpt:
    """v파일을 열어 화면에서 본 자리(가로, 세로 0~1, 왼쪽 위가 0)에 조각을 붙이고 지우고 칠한다. 낮은 모델과 높은 모델을 함께 고친다."""
    def __init__(s, path, shift=None):
        bpy.ops.wm.open_mainfile(filepath=path); s.S = bpy.context.scene; s.mod = s.S["mod"]; s.big = bool(s.S["big"]); s.low = [bpy.data.objects[n] for n in s.S["low"]]; s.hi = [bpy.data.objects[o.name + "_hi"] for o in s.low]; s.ex = [o for o in bpy.data.objects if o.type == "MESH" and o not in s.low and o not in s.hi]; s.sh = shift or {}; s.V = {}; s.bv = None
        for o in s.low + s.hi + s.ex: o.location = s.sh.get(o.name.split("_hi")[0].split(".")[0], (0, 0, 0)); o.hide_render = o in s.low
        bpy.context.view_layer.update(); v = np.array([o.matrix_world @ Vector(c) for o in s.low for c in o.bound_box]); s.c = Vector((v.min(0) + v.max(0)) / 2); s.R = float(np.linalg.norm(v.max(0) - v.min(0)) / 2)
    def view(s, name, d, at=(0, 0, 0), dist=4.3, lens=70, asp=.8):
        """at = 가운데에서 벗어난 거리(반지름 배수), dist = 반지름 배수."""
        d = Vector(d).normalized(); q = (-d).to_track_quat("-Z", "Y"); s.V[name] = (s.c + Vector(at) * s.R + d * s.R * dist, q, lens, asp)
    def ray(s, v, x, y):
        p, q, lens, asp = s.V[v]; k = 36 / lens; return p, (q @ Vector(((x - .5) * k, (.5 - y) * k * asp, -1))).normalized()
    def at(s, v, x, y):
        """(높은 모델 번호, 점, 법선, 면 번호). 점은 물체 좌표."""
        o, d = s.ray(v, x, y); best = None
        for i, h in enumerate(s.hi):
            t = Vector(h.location); ok, p, n, f = h.ray_cast(o - t, d)
            if ok and (best is None or (p + t - o).length < best[0]): best = ((p + t - o).length, i, p.copy(), n.copy(), f)
        assert best, ("빈 곳", v, x, y); return best[1:]
    def axes(s, n, rot=0.0, vert=None):
        u = Vector(vert) if vert else (Z - n * n.z if abs(n.z) < .85 else X - n * n.x); u = (u - n * u.dot(n)).normalized(); r = u.cross(n); c, k = math.cos(math.radians(rot)), math.sin(math.radians(rot)); return r * c + u * k, u * c - r * k
    def edit(s, i, fn, low=True, high=True):
        """fn(Put, 높은 모델인가)를 낮은·높은 모델에 차례로 부른다."""
        for o, use in ((s.low[i], low), (s.hi[i], high)):
            if not use: continue
            N = [m.name for m in o.data.materials]
            for k in TONE:
                if k not in N: o.data.materials.append(sk_mat(k)); N.append(k)
            if "rubber" not in N: o.data.materials.append(sk_mat("rubber")); N.append("rubber")
            bm = bmesh.new(); bm.from_mesh(o.data); P = Put(bm, N); P.cell = bm.faces.layers.float.get("cell"); fn(P, o is s.hi[i]); bm.normal_update(); bm.to_mesh(o.data); bm.free(); o.data.update()
    def slab(s, v, x, y, w, h, t, m="paint", cham=None, k=0.0, rot=0, sink=0.0, low=True, bolts=0, vert=None, tone=None, n=None):
        """본 자리에 모깎은 판. 길이는 mod 배수. bolts = 귀 볼트 크기(높은 모델만). sink = 면 안으로 묻는 깊이."""
        i, p, nn, _ = s.at(v, x, y); n = Vector(n) if n else nn; r, u = s.axes(n, rot, vert); M = s.mod; w, h, t = w * M, h * M, t * M; ch = (cham if cham is not None else .3) * t; tn = random.random() if tone is None else tone
        def f(P, hi):
            P.slab(p - n * sink * M, r, u, n, w, h, t, m, k * M, ch, tn)
            if bolts and hi: b = bolts * M; [P.bolt(p + n * (t - sink * M) + r * a * (w / 2 - ch - b * 2.4) + u * c * (h / 2 - ch - b * 2.4), n, b) for a in (-1, 1) for c in (-1, 1)]
        s.edit(i, f, low); return i, p, n, r, u
    def pipe(s, v, pts, R, m="steel", lift=1.1, clamps=0, sides=10):
        """본 자리들을 잇는 관. 면에서 lift×R만큼 띄우고 꺾인 곳은 둥근 마디로 잇는다."""
        Q = [s.at(v, *q) for q in pts]; i = Q[0][0]; R = R * s.mod; t0 = Vector(s.hi[i].location); W = [p + Vector(s.hi[j].location) - t0 + n * R * lift for j, p, n, _ in Q]
        def f(P, hi):
            for a, b in zip(W, W[1:]):
                P.rod(a, b, R, sides if not hi else 18, m)
                for c in range(clamps): e = a.lerp(b, (c + 1) / (clamps + 1)); d = (b - a).normalized(); P.rod(e - d * R * .55, e + d * R * .55, R * 1.35, sides if not hi else 18, "gun")
            for a in W: P.rod(a - Z * R * .01 + (W[1] - W[0]).normalized() * R * -1.2, a + (W[1] - W[0]).normalized() * R * 1.2, R * 1.25, sides if not hi else 18, "gun")
        s.edit(i, f)
    def weld(s, v, x0, y0, x1, y1, R=.012, m="paint", steps=1):
        """두 자리를 잇는 용접 자국(높은 모델만). steps를 늘리면 굽은 면을 따라간다."""
        W = [s.at(v, x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps) for k in range(steps + 1)]; rnd = random.Random(int(x0 * 1e4)); s.edit(W[0][0], lambda P, hi: [P.bead(a[1], b[1], a[2], R * s.mod, m, rnd) for a, b in zip(W, W[1:])], low=False)
    def grab(s, v, x, y, L, H=.09, R=.014, rot=0, m="gun", vert=None):
        """굽은 관 손잡이: 두 발판, 볼트, 둥근 어깨."""
        i, p, n, _ = s.at(v, x, y); r, u = s.axes(n, rot, vert); M = s.mod; L, H, R = L * M, H * M, R * M; c = min(H, L * .25) * .7
        W = [p - r * L / 2 - n * R] + [p - r * (L / 2 - c * (1 - math.cos(a))) + n * (H - c * (1 - math.sin(a))) for a in np.linspace(0, math.pi / 2, 5)] + [p + r * (L / 2 - c * (1 - math.sin(a))) + n * (H - c * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 5)] + [p + r * L / 2 - n * R]
        def f(P, hi):
            P.tube(W, R, 16 if hi else 7, m)
            for q in (-1, 1): P.slab(p + r * q * L / 2, r, u, n, R * 7, R * 4.4, R * .9, m, R * 1.2, R * .3); [P.bolt(p + r * (q * L / 2 + e * R * 2.5) + n * R * .9, n, R * .55, m) for e in (-1, 1) if hi]
        s.edit(i, f)
    def cable(s, v, x0, y0, x1, y1, R=.010, sag=.06, m="rubber", out=.03):
        """늘어진 전선과 양끝 접속구. sag = 처지는 길이, out = 면에서 뜨는 거리."""
        A, B = s.at(v, x0, y0), s.at(v, x1, y1); M = s.mod; t0 = Vector(s.hi[A[0]].location); a, b = A[1], B[1] + Vector(s.hi[B[0]].location) - t0; n = (A[2] + B[2]).normalized(); r_ = R * M; a2, b2 = a + A[2] * r_ * 3, b + B[2] * r_ * 3
        W = [a, a2] + [a2.lerp(b2, k) + (n * out - Z * sag) * M * 4 * k * (1 - k) for k in np.linspace(.08, .92, 9)] + [b2, b]
        def f(P, hi): P.tube(W, r_, 12 if hi else 6, m); [P.rod(q, q + w * r_ * 3.2, r_ * 1.8, 14 if hi else 6, "gun", .5, True, .85) for q, w in ((a, A[2]), (b, B[2]))]
        s.edit(A[0], f)
    def case(s, v, x, y, w, h, t, m="paint", rot=0, vert=None, latch=2, lid=.22):
        """접은 철판 상자: 몸통, 덮개 턱, 경첩, 걸쇠, 옆 발판 볼트, 아래 용접."""
        i, p, n, _ = s.at(v, x, y); r, u = s.axes(n, rot, vert); M = s.mod; w, h, t = w * M, h * M, t * M; e = min(w, h); g = M * .006; tn = random.random(); rnd = random.Random(int(x * 1e4)); hl = h * lid
        def f(P, hi):
            P.slab(p - u * hl / 2, r, u, n, w, h - hl - g, t, m, 0, M * .009, tn); P.slab(p + u * (h - hl) / 2, r, u, n, w + g * 2, hl, t + g * 1.6, m, 0, M * .009, tn); P.slab(p, r, u, n, w * .97, h * .97, t * .93, "dark", 0, 0)
            for k in range(latch):
                q = p + r * w * ((k + .5) / latch - .5) * 1.25 + u * (h / 2 - hl) + n * t; P.slab(q, r, u, n, M * .05, M * .075, M * .014, "gun", M * .01, M * .003)
                if hi: P.slab(q - u * M * .012 + n * M * .012, r, u, n, M * .026, M * .05, M * .012, "steel", 0, M * .003); P.rod(q - r * M * .02 + u * M * .022 + n * M * .02, q + r * M * .02 + u * M * .022 + n * M * .02, M * .006, 10, "steel")
            for a in (-1, 1):
                for b in (-.3, .3): P.slab(p + r * a * (w / 2 + M * .022) + u * b * h, r, u, n, M * .05, M * .06, M * .010, m, M * .012, M * .003, tn); hi and P.bolt(p + r * a * (w / 2 + M * .026) + u * b * h + n * M * .010, n, M * .009, m)
            if hi: P.bead(p - r * w / 2 - u * h / 2, p + r * w / 2 - u * h / 2, n, M * .009, m, rnd)
        s.edit(i, f)
    def fold(s, v, x, y, w, h, t=.012, lip=.05, m="paint", rot=0, vert=None):
        """가장자리를 접어 올린 얇은 철판(받침, 덮개). 네 변의 접힌 턱과 귀퉁이 틈이 보인다."""
        i, p, n, _ = s.at(v, x, y); r, u = s.axes(n, rot, vert); M = s.mod; w, h, t, l = w * M, h * M, t * M, lip * M; tn = random.random()
        def f(P, hi):
            P.slab(p, r, u, n, w, h, t, m, 0, t * .3, tn)
            for q in (-1, 1): P.slab(p + r * q * (w / 2 - t * .6), r, u, n, t * 1.2, h - l * .5, l, m, 0, t * .4, tn); P.slab(p + u * q * (h / 2 - t * .6), r, u, n, w - l * .5, t * 1.2, l, m, 0, t * .4, tn)
            if hi: [P.bolt(p + r * a * (w / 2 - l * .9) + u * b * (h / 2 - l * .9) + n * t, n, M * .010, m) for a in (-1, 1) for b in (-1, 1)]
        s.edit(i, f)
    def kill(s, v, x, y, low=True):
        """본 자리의 이어진 조각을 통째로 지운다."""
        i, p, n, _ = s.at(v, x, y)
        for o in (s.hi[i],) + ((s.low[i],) if low else ()):
            bm = bmesh.new(); bm.from_mesh(o.data); b = BVHTree.FromBMesh(bm); q = b.find_nearest(p); bm.faces.ensure_lookup_table(); f = bm.faces[q[2]]; seen, st = {f}, [f]
            while st:
                for e in st.pop().edges:
                    for g in e.link_faces:
                        if g not in seen: seen.add(g); st.append(g)
            bmesh.ops.delete(bm, geom=list(seen), context="FACES"); bm.to_mesh(o.data); bm.free()
    def _cell(s, v, x, y, fn):
        i, p, n, fi = s.at(v, x, y); o = s.hi[i]; bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); f = bm.faces[fi]; L = bm.faces.layers.float; c = L.get("cell"); g0 = L.get("grv"); seen, st = {f}, [f]
        while st:
            a = st.pop()
            for e in a.edges:
                for b in e.link_faces:
                    if b not in seen and abs(b[c] - f[c]) < 1e-6 and b[g0] < .5 and b.normal.dot(f.normal) > .8: seen.add(b); st.append(b)
        N = [m.name for m in o.data.materials]
        for k in ("paint", "paint2", "shell", "dark", "gun", "steel", "hazard", "orange", "white"):
            if k not in N: o.data.materials.append(sk_mat(k)); N.append(k)
        fn(bm, seen, N, p, n, c); bm.to_mesh(o.data); bm.free()
    def tone(s, v, x, y, m=None, cell=None, all=False):
        """본 자리의 판 하나를 다른 재질·밝기로. all = 판 나눔을 넘어 이어진 같은 재질 전부."""
        if all:
            i, p, n, fi = s.at(v, x, y); o = s.hi[i]; bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); f = bm.faces[fi]; k = f.material_index; N = [q.name for q in o.data.materials]
            if m not in N: o.data.materials.append(sk_mat(m)); N.append(m)
            seen, st = {f}, [f]
            while st:
                for e in st.pop().edges:
                    for b in e.link_faces:
                        if b not in seen and b.material_index in (k, N.index("dark") if "dark" in N else k): seen.add(b); st.append(b)
            for b in seen:
                if b.material_index == k: b.material_index = N.index(m)
            bm.to_mesh(o.data); bm.free(); return
        def f(bm, F, N, p, n, c):
            for a in F:
                if m: a.material_index = N.index(m)
                if cell is not None: a[c] = cell
        s._cell(v, x, y, f)
    def decal(s, v, x, y, tile, size, rot=0):
        """표식 하나. tile = 0~31, "글자"(WORDS에 있는 것), "hazard"(그 판 전체에 띠, size = 띠 폭), None(지움)."""
        tile = WORDS.index(tile) if tile in WORDS else tile
        def f(bm, F, N, p, n, c):
            r, u = s.axes(n, rot); k = size * s.mod; D = bm.loops.layers.float_vector.get("duv")
            for a in F:
                for l in a.loops: w = l.vert.co - p; l[D] = Vector((0, 0, 0)) if tile is None else Vector((w.dot(r) / k, w.dot(u) / k, 50)) if tile == "hazard" else Vector((w.dot(r) / k + .5, w.dot(u) / k * 2 + .5, tile + 1))
        s._cell(v, x, y, f)
    def save(s, path):
        tri = lambda L: sum(len(p.vertices) - 2 for o in L for p in o.data.polygons)
        for o in s.low + s.hi: sk.pick([o]); 
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True); print("G 저장", os.path.basename(path), "낮은", tri(s.low) + tri(s.ex), "높은", tri(s.hi))
    def look(s, out, views=None, res=1400, samples=48, clay=False):
        """높은 모델을 굽지 않은 칠 그대로 그린다."""
        S = s.S; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = samples; S.cycles.use_denoising = True
        z = [(o.matrix_world @ Vector(c)).z for o in s.hi for c in o.bound_box]; [shade(m, s.mod, min(z), max(z), s.big)("look") for m in {q.material for o in s.hi for q in o.material_slots if q.material}]
        for m in bpy.data.materials:
            if m.name in sk.EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = 5
        w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .66, .70, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55; S.world = w; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"
        l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = 3.6; l.data.angle = .02; l.data.color = (1, .95, .86); l.rotation_euler = Vector((-.55, .62, -.75)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(l); cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(cam); S.camera = cam; cam.data.clip_start = s.R * .01; cam.data.clip_end = s.R * 50
        S.render.resolution_x = res; S.render.image_settings.file_format = "JPEG"; S.render.image_settings.quality = 92
        for k in views or s.V: p, q, lens, asp = s.V[k]; cam.location = p; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q; cam.data.lens = lens; S.render.resolution_y = int(res * asp); S.render.filepath = f"{out}_{k}.jpg"; bpy.ops.render.render(write_still=True)
        [bpy.data.objects.remove(o) for o in (l, cam)]

_finish = gk.finish
def finish(name, parts, out, pivots=None, parent=None, apart=None, **k):
    """gear_kit.finish와 같다. 움직이지 않는 부품만 골라 덧댄 형태를 허락한다."""
    a = k.pop("args", ()); move = set(pivots or {}) | set(apart or {}); kit = parent == {}
    INFO["still"] = {o.name for o in parts if (o.name not in move or kit) and not o.name.endswith(("_L", "_R")) and not o.name.startswith("Pip")}; return _finish(name, parts, out, pivots, parent, apart, **k)
def install():
    def fin(name, parts, out, pivots=None, parent=None, apart=None, size=4096, scale=.1, *a, **k):
        for key, v in zip(("origin", "points", "wear"), a): k[key] = v
        return finish(name, parts, out, pivots, parent, apart, size=size, scale=scale, **k)
    gk._bake = bake; gk.finish = fin
    if not os.environ.get("SURF_VIEW"): gk.preview = lambda *a, **k: None

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; src = a[0]; src = src if os.path.exists(src) else os.path.join(os.path.dirname(os.path.abspath(__file__)), src); sys.modules["surface_kit"] = sys.modules["__main__"]; install(); sys.argv = [src, "--", *a[1:]]; only = os.environ.get("SURF_PARTS")
    if not only: runpy.run_path(src, run_name="__main__")
    else:
        t = open(src, encoding="utf8").read(); i = t.index("def outpost_kit"); t = t[:i] + f"AT = {{k: AT[k] for k in {only.split(',')!r}}}\n" + t[i:]; g = {"__name__": "__main__", "__file__": src}
        try: exec(compile(t, src, "exec"), g)
        except KeyError as e: print("G (일부 부품만이라 묶음 그림은 건너뛴다)", e)
