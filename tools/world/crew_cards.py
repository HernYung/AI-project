"""머리카락을 얇은 가닥 판(헤어 카드)으로 만들어 crew_head.py가 심은 두상에 씌운다. 그림은 crew_atlas.py가 그린 한 장을 같이 쓴다.
사용: blender -b --python crew_cards.py -- 설정.json   (bob: end 끝 높이(눈에서), bang 앞머리 끝 높이, bun 떼어 낼 쪽머리)
꼭짓점 색 R 뿌리에서 끝, G 겉일수록 1, B 판마다의 밝기. 노멀은 두상처럼 둥글게 눕혀 판이 따로 보이지 않게 한다."""
import bpy, sys, json, math, numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
C = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8")); B = C.get("bob", {}); who, OUT = C["who"], C["out"]; rng = np.random.default_rng(7); ex, ez = C["eye"]; step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); say = lambda *a: print("INFO", *a, flush=True)
def world(o): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("co", a); M = np.array(o.matrix_world); return a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
def only(*o): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
def drop(o, bad): m = o.modifiers.new("d", "MASK"); g = o.vertex_groups.new(name="_keep"); g.add(np.flatnonzero(~bad).tolist(), 1, "REPLACE"); m.vertex_group = "_keep"; only(o); bpy.ops.object.modifier_move_to_index(modifier="d", index=0); bpy.ops.object.modifier_apply(modifier="d"); o.vertex_groups.remove(o.vertex_groups["_keep"])
bpy.ops.wm.read_factory_settings(use_empty=True); sets = {}
for kind in ("tied",) if "draft" in sys.argv else ("bare", "tied"):
    have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx"); new = [o for o in bpy.data.objects if o not in have]; sets[kind] = (next(o for o in new if o.type == "ARMATURE"), {o.name.split(".")[0]: o for o in new if o.type == "MESH" and not o.name.startswith("Mesh_Hair")})
head = sets["tied"][1]["Mesh_Head"]; HP = world(head); bx, b0, b1 = B.get("bun", C.get("bun", [-9, 0, 0])); bun = (HP[:, 0] < bx) & (HP[:, 2] > b0) & (HP[:, 2] < b1)
head.data.calc_loop_triangles(); T = np.array([t.vertices[:] for t in head.data.loop_triangles]); T = T[~bun[T].any(1)]; BV = BVHTree.FromPolygons(HP.tolist(), T.tolist()); ctr = np.array([-.012, 0, ez + .018])
# 두피: 원본에 조각된 옛 머리카락을 걷어내고 매끈한 두피를 깐다. 방위와 높이 1도 눈금의 지도에서 계산한다. 귀와 얼굴은 원본 그대로 둔다
AZ, EL = np.arange(-180, 180), np.arange(-78, 91); na, ne = len(AZ), len(EL); H_ = C["scalp"]; pad_ = H_.get("pad", 3); line = np.interp(np.abs(AZ), H_["az"], H_["hair"]); zl = line - pad_; Z = EL[None, :] > zl[:, None]
R = np.full((na, ne), np.nan); CO = np.zeros((na, ne, 3)); im = bpy.data.images.load(f"{OUT}/{who}_head_c.png"); px = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(px); px = px.reshape(im.size[1], im.size[0], 4); TA = np.array([(t.vertices[:], t.loops[:]) for t in head.data.loop_triangles])[~bun[np.array([t.vertices[:] for t in head.data.loop_triangles])].any(1)]; UVH = np.empty(len(head.data.loops) * 2, "f4"); head.data.uv_layers[0].data.foreach_get("uv", UVH); UVH = UVH.reshape(-1, 2)
E0, DZ = -34., .0024; te_ = np.linspace(-90, 90, 3601); ts_ = step(E0 - 22, E0 + 22, te_); tp_ = np.cumsum(ts_) * .05; tp_ += 90 - tp_[-1]; to_ = np.cumsum((1 - ts_)[::-1])[::-1] * .05 * DZ   # E0도 아래로 가며 방향은 서서히 묶이고 중심이 목을 따라 내려간다. 목을 비스듬히 재서 면이 일그러지는 일을 막는다
phi = lambda e: np.radians(np.interp(e, te_, tp_)); drop_ = lambda e: np.interp(e, te_, to_)
def dirv(a, e): a, e = np.radians(a), phi(e); return np.stack([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)], -1)
def orgv(e): e = np.asarray(e, float); return ctr + np.stack([e * 0, e * 0, -drop_(e)], -1)
def par(X):   # 점마다 방위, 높이 칸, 중심, 방향, 거리
    X = np.asarray(X, float); d = X - ctr; rh = np.hypot(d[:, 0], d[:, 1]); lo, hi = np.full(len(X), -90.), np.full(len(X), 90.)
    for _ in range(26): m = (lo + hi) / 2; up = (d[:, 2] + drop_(m)) * np.cos(phi(m)) - rh * np.sin(phi(m)) > 0; lo, hi = np.where(up, m, lo), np.where(up, hi, m)
    e = (lo + hi) / 2; o = orgv(e); v = X - o; L = np.linalg.norm(v, axis=1); return np.degrees(np.arctan2(d[:, 1], d[:, 0])), e, o, v / (L[:, None] + 1e-9), L
def mpos(M, X): a, e = par(X)[:2]; x, y = (a + 180) % 360, np.clip(e - EL[0], 0, ne - 1.001); i, j = x.astype(int) % na, y.astype(int); u, v = x - x.astype(int), y - j; i2 = (i + 1) % na; return (M[i, j] * (1 - u) + M[i2, j] * u) * (1 - v) + (M[i, j + 1] * (1 - u) + M[i2, j + 1] * u) * v
dirs = dirv(*np.meshgrid(AZ, EL, indexing="ij")); org = orgv(np.broadcast_to(EL[None], (na, ne))); xe, ze, ea, eb = ex + H_["ear"][0], ez + H_["ear"][1], H_["ear"][2], H_["ear"][3]
for i in range(na):
    for j in range(ne):
        d = dirs[i, j]; h = BV.ray_cast(V(org[i, j] + d * .3), V(-d), .29)
        if h[0] is None: continue
        R[i, j] = .3 - h[3]; v, lp = TA[h[2]]; A_, B_, C_ = HP[v]; m = np.linalg.lstsq(np.stack([B_ - A_, C_ - A_], 1), np.array(h[0]) - A_, rcond=None)[0]; uv = UVH[lp[0]] * (1 - m.sum()) + UVH[lp[1]] * m[0] + UVH[lp[2]] * m[1]; CO[i, j] = px[int(np.clip(uv[1] % 1 * im.size[1], 0, im.size[1] - 1)), int(np.clip(uv[0] % 1 * im.size[0], 0, im.size[0] - 1)), :3]
hit = org + dirs * np.nan_to_num(R, nan=.1)[..., None]; earm = (((hit[..., 0] - xe) / (ea * 1.7)) ** 2 + ((hit[..., 2] - ze) / (eb * 1.5)) ** 2 < 1) & (np.abs(AZ)[:, None] > 55) & (np.abs(AZ)[:, None] < 142); bad = np.isnan(R) | earm; Z = Z | earm | ((np.abs(AZ)[:, None] > 88) & (hit[..., 0] < xe - .008) & (hit[..., 2] > ez + H_.get("nape", -.098)))   # 새 면은 머리카락 밑과 귀 둘레, 뒷목만 덮는다. 볼과 턱은 원본 살 그대로다
def fill(M, know, n=2500):   # 모르는 곳을 둘레 값으로 잇는다
    M = np.where(know, M, np.nanmean(M[know])); 
    for _ in range(n): Q = (np.roll(M, 1, 0) + np.roll(M, -1, 0) + np.concatenate([M[:, :1], M[:, :-1]], 1) + np.concatenate([M[:, 1:], M[:, -1:]], 1)) / 4; M = np.where(know, M, Q)
    return M
def blur(M, k):
    for _ in range(k): M = (np.roll(M, 1, 0) + np.roll(M, -1, 0) + 2 * M) / 4; M = (np.concatenate([M[:, :1], M[:, :-1]], 1) + np.concatenate([M[:, 1:], M[:, -1:]], 1) + 2 * M) / 4
    return M
R1 = R.copy(); R0 = fill(R, ~bad); low = R0.copy()
for _ in range(4): low = np.minimum.reduce([low, np.roll(low, 1, 0), np.roll(low, -1, 0), np.c_[low[:, 1:], low[:, -1:]], np.c_[low[:, :1], low[:, :-1]]])
base = blur(low, 30); under = np.clip((EL[None, :] - line[:, None]) / 14, 0, 1) * H_.get("inset", .003); base = base - under; know = ~Z & ~bad; r = base + fill(np.where(know, blur(R0, 10) - base, 0.), know); r = np.where(Z | bad, r, R0); say("두피 지도", "옛 머리와의 차이 mm", round(float(np.nanmedian((R0 - r)[Z])) * 1000, 1))
skin = np.stack([fill(CO[..., k], know & (CO.mean(-1) > .25), 4000) for k in range(3)], -1); sq = (org + dirs * r[..., None]).reshape(-1, 3); BG = BVHTree.FromPolygons(sq.tolist(), [(i * ne + j, (i + 1) % na * ne + j, (i + 1) % na * ne + j + 1, i * ne + j + 1) for i in range(na) for j in range(ne - 1)]); rs = r.copy(); sd_ = np.stack([np.cos(np.radians(AZ))[:, None] * np.cos(np.radians(EL))[None], np.sin(np.radians(AZ))[:, None] * np.cos(np.radians(EL))[None], np.broadcast_to(np.sin(np.radians(EL))[None], (na, ne))], -1)
for i in range(na):
    for j in np.flatnonzero(EL < E0 + 22)[::-1]: h = BG.ray_cast(V(ctr + sd_[i, j] * .3), V(-sd_[i, j]), .29); rs[i, j] = .3 - h[3] if h[0] is not None else rs[i, j + 1]
R = blur(rs, 6)
def look(M, d): a, e = math.degrees(math.atan2(d[1], d[0])), math.degrees(math.asin(np.clip(d[2], -1, 1))); x, y = (a + 180) % 360, np.clip(e - EL[0], 0, ne - 1.001); i, j = int(x) % na, int(y); u, v = x - int(x), y - j; i2 = (i + 1) % na; return (M[i, j] * (1 - u) + M[i2, j] * u) * (1 - v) + (M[i, j + 1] * (1 - u) + M[i2, j + 1] * u) * v
def rad(d): return look(R, d)
def mlook(M, D): a, e = np.degrees(np.arctan2(D[:, 1], D[:, 0])), np.degrees(np.arcsin(np.clip(D[:, 2], -1, 1))); x, y = (a + 180) % 360, np.clip(e - EL[0], 0, ne - 1.001); i, j = x.astype(int) % na, y.astype(int); u, v = x - x.astype(int), y - j; i2 = (i + 1) % na; return (M[i, j] * (1 - u) + M[i2, j] * u) * (1 - v) + (M[i, j + 1] * (1 - u) + M[i2, j + 1] * u) * v
EN = np.load(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "ear_cc0.npz")); EP, EF = EN["P"].astype(float), EN["F"]; ears = []; near01 = step(.70, .84, np.sqrt((EP[:, 0] / .031) ** 2 + (EP[:, 2] / .040) ** 2)); k_ = H_["ear"][4] / .054; dip = np.full(Z.shape, 9.); deepc = np.zeros(Z.shape); onear = np.zeros(Z.shape)
for sd in (1, -1):
    q = EP * [k_, k_ * .85, k_]; q[:, 0] += xe; q[:, 2] += ze; q[:, 1] *= sd; rim = near01 > .2; base_y = []
    for p in q[rim][::5]:   # 귀 둘레가 두피에 닿도록 옆 위치를 찾는다
        lo, hi = .02, .12
        for _ in range(18): m = (lo + hi) / 2; d = np.array([p[0], sd * m, p[2]]) - ctr; n = np.linalg.norm(d); (lo, hi) = (m, hi) if n < look(rs, d / n) else (lo, m)
        base_y.append((p[0], p[2], sd * lo - p[1]))
    base_y = np.array(base_y); co_ = np.linalg.lstsq(np.c_[base_y[:, :2], np.ones(len(base_y))], base_y[:, 2], rcond=None)[0]; q[:, 1] += np.c_[q[:, [0, 2]], np.ones(len(q))] @ co_; D = q - ctr; L = np.linalg.norm(D, axis=1); D /= L[:, None]; want = mlook(rs, D) + .0005; L = L * (1 - near01) + want * near01; q = ctr + D * L[:, None]; ears.append((q, EF if sd > 0 else EF[:, ::-1])); BE = BVHTree.FromPolygons(q.tolist(), EF.tolist())
    for i, j in np.argwhere((hit[..., 1] * sd > 0) & (np.abs(AZ)[:, None] > 50) & (np.abs(AZ)[:, None] < 150) & (EL[None, :] > -60) & (EL[None, :] < 25)):
        h = BE.ray_cast(V(org[i, j] + dirs[i, j] * .3), V(-dirs[i, j]), .28)
        if h[0] is not None: rr = .3 - h[3]; onear[i, j] = 1; deepc[i, j] = max(0., r[i, j] + .001 - rr); dip[i, j] = rr - .0015 if rr < r[i, j] - .0003 else 9.
in_ = onear > .5; onear = blur(onear, 1); deepc = blur(deepc, 1); dip = np.minimum.reduce([dip, np.roll(dip, 1, 0), np.roll(dip, -1, 0), np.c_[dip[:, 1:], dip[:, -1:]], np.c_[dip[:, :1], dip[:, :-1]]]); dip = np.where(in_, dip, 9.); up2 = lambda M: (M[i, j] * (1 - u[..., 0]) + M[i2, j] * u[..., 0]) * (1 - v[..., 0]) + (M[i, j + 1] * (1 - u[..., 0]) + M[i2, j + 1] * u[..., 0]) * v[..., 0]
def rough(az):   # 이마선이 자로 그은 듯하면 가발로 보인다. 카드와 두피 그림이 같은 굴곡을 쓴다
    az = np.asarray(az, float); return H_.get("rough", 0.) * (np.sin(az * .31 + 1) + .7 * np.sin(az * .53 + 2.1) + .5 * np.sin(az * .97)) * step(14, 30, np.abs(az))
# 두피 그림: 살색에서 머리 뿌리 색으로 결 따라 옅어진다
SW, SH = 2880, 1256; gx, gy = np.meshgrid((np.arange(SW) + .5) / SW * na, (np.arange(SH) + .5) / SH * (ne - 1)); i, j = gx.astype(int) % na, np.minimum(gy.astype(int), ne - 2); u, v = (gx - gx.astype(int))[..., None], (gy - j)[..., None]; i2 = (i + 1) % na; tex = (skin[i, j] * (1 - u) + skin[i2, j] * u) * (1 - v) + (skin[i, j + 1] * (1 - u) + skin[i2, j + 1] * u) * v; 
near_ = Z.copy(); deep = np.zeros(Z.shape)
from mathutils.kdtree import KDTree   # 이음 띠의 깊이는 각도가 아니라 살 위의 실제 거리로 잰다(1.4mm가 한 칸)
HR = org + dirs * np.where(Z | bad, r, R0)[..., None]; zq = HR[Z]; kz = KDTree(len(zq)); [kz.insert(p, k) for k, p in enumerate(zq)]; kz.balance(); deep = np.where(Z, 0., np.array([kz.find(p)[2] for p in HR.reshape(-1, 3)]).reshape(Z.shape) / .0014); near_ = deep < 16
dp_ = up2(deep); yy, xx = np.nonzero((dp_ > 1.5) & (dp_ < 15.99)); E_ = gy[yy, xx] + EL[0]; DD = dirv(gx[yy, xx] - 180, E_); OO = orgv(E_); hp, ht = np.zeros((len(DD), 3)), np.full(len(DD), -1)
for k in range(len(DD)):
    h = BV.ray_cast(V(OO[k] + DD[k] * .3), V(-DD[k]), .29)
    if h[0] is not None: hp[k] = h[0]; ht[k] = h[2]
g_ = ht >= 0; vv = np.array([t[0] for t in TA])[ht]; ll = np.array([t[1] for t in TA])[ht]; a_, b_, c_ = HP[vv[:, 0]], HP[vv[:, 1]], HP[vv[:, 2]]; n0 = np.cross(b_ - a_, c_ - a_); qq = (n0 ** 2).sum(1) + 1e-20; w0, w1 = (np.cross(c_ - b_, hp - b_) * n0).sum(1) / qq, (np.cross(a_ - c_, hp - c_) * n0).sum(1) / qq; uv = UVH[ll[:, 0]] * w0[:, None] + UVH[ll[:, 1]] * w1[:, None] + UVH[ll[:, 2]] * (1 - w0 - w1)[:, None]
fine = px[np.clip((uv[:, 1] % 1 * im.size[1]).astype(int), 0, im.size[1] - 1), np.clip((uv[:, 0] % 1 * im.size[0]).astype(int), 0, im.size[0] - 1), :3]; e_ = (step(2, 7, dp_[yy, xx]) * g_)[:, None]; tex[yy, xx] = tex[yy, xx] * (1 - e_) + fine * e_; say("이음매 색을 옮긴 점", len(DD))
def wide(A, k):   # 두피 그림을 넓게 흐린다(가로는 한 바퀴 이어짐)
    fx, fy = np.fft.fftfreq(A.shape[0] * 2)[:, None], np.fft.rfftfreq(A.shape[1])[None]; G_ = np.exp(-2 * (np.pi * k) ** 2 * (fx ** 2 + fy ** 2)); return np.fft.irfft2(np.fft.rfft2(np.r_[A, A[::-1]]) * G_, (A.shape[0] * 2, A.shape[1]))[:A.shape[0]]
gd = np.ones(tex.shape[:2])   # 옛 머리카락과 그림자가 남긴 자국: 둘레 살색에서 벗어난 점을 빼고 고른 색으로 덮는다. 귀는 그대로 둔다
for tol in (.10, .05, .03): lo_t = np.stack([wide(tex[..., q] * gd, 26) for q in range(3)], -1) / (wide(gd, 26)[..., None] + 1e-4); gd = (np.abs(tex - lo_t).max(-1) < tol).astype(float)
lo_t = np.stack([wide(tex[..., q] * gd, 26) for q in range(3)], -1) / (wide(gd, 26)[..., None] + 1e-4); em2 = (1 - step(.05, .4, up2(onear)))[..., None]; hy, hz = up2(np.abs(HR[..., 1])), up2(HR[..., 2]) - ez; brow = (1 - step(1, 1.2, np.hypot((hy - .046) / .020, (hz - .016) / .014))) * (1 - step(.80, .95, tex.sum(-1) / np.maximum(1e-3, lo_t.sum(-1)))); em2 = em2 * (1 - np.clip(wide(brow, 1.2) * 2.2, 0, 1))[..., None]   # 눈썹 꼬리는 남긴다
tex = tex * (1 - em2) + (lo_t + np.clip(tex - lo_t, -.010, .010)) * em2
nz = rng.normal(0, 1, (SH, SW)); nz = (nz + np.roll(nz, 1, 0) + np.roll(nz, 2, 0) + np.roll(nz, 3, 0) + np.roll(nz, 4, 0) + np.roll(nz, 5, 0)) / 2.45; hl = np.interp(np.abs(gx - 180), H_["az"], H_["hair"]) + rough(gx - 180); dk = step(-1., 9., gy + EL[0] - hl + nz * 1.6)[..., None] * (1 - step(.3, .9, up2(onear)))[..., None]; tex = tex * (1 - step(.0, .016, up2(deepc))[..., None] * np.array([.22, .42, .46])); tex = tex * (1 - dk) + np.array(H_["root"]) * dk; im2 = bpy.data.images.new("scalp", SW, SH); q = np.ones((SH, SW, 4), "f4"); q[..., :3] = tex; im2.pixels.foreach_set(q.ravel()); im2.filepath_raw = f"{OUT}/{who}_scalp_c.png"; im2.file_format = "PNG"; im2.save()
fo_ = np.clip((deep - 5) / 5, 0, 1); gp0 = org + dirs * np.where(Z | bad, r, blur(R0, 10) * (1 - fo_) + blur(R0, 1) * fo_)[..., None]; cs_ = np.zeros(Z.shape); cs_[:, :-1] = np.linalg.norm(np.diff(gp0, axis=1), axis=-1); ok_ = Z | (cs_ < np.where(np.abs(AZ)[:, None] > 98, .02, .006)); er_ = ok_.copy()
for _ in range(2): er_ &= np.roll(er_, 1, 0) & np.roll(er_, -1, 0) & np.c_[er_[:, 1:], er_[:, -1:]] & np.c_[er_[:, :1], er_[:, :-1]]
km_ = Z | ((deep < 4) & near_ & er_); ga, ge = np.roll(gp0, -1, 0) - np.roll(gp0, 1, 0), np.gradient(gp0, axis=1); gn = np.cross(ga, ge); gn /= np.linalg.norm(gn, axis=-1, keepdims=True) + 1e-12; gn = np.where((gn * dirs).sum(-1, keepdims=True) < .15, dirs, gn); gn = np.stack([blur(gn[..., k], 5) for k in range(3)], -1); gn /= np.linalg.norm(gn, axis=-1, keepdims=True) + 1e-12
em_ = np.where(gp0[..., 1] * np.sign(AZ)[:, None] > .03, np.hypot((gp0[..., 0] - xe) / (.031 * k_), (gp0[..., 2] - ze) / (.040 * k_)), 9.)   # 귀 바탕 안쪽 칸은 비우고 귀가 대신한다
GP = (gp0 + gn * np.where(Z | bad, .0003, .0003 - .00012 * np.maximum(0, deep - 8))[..., None]).reshape(-1, 3); GF, GU = [], []
for i in range(na):
    for j in range(ne - 1):
        i2 = (i + 1) % na
        if near_[i, j] and near_[i2, j] and near_[i, j + 1] and near_[i2, j + 1] and max(em_[i, j], em_[i2, j], em_[i, j + 1], em_[i2, j + 1]) > .90 and ok_[i, j]: GF.append((i * ne + j, i2 * ne + j, i2 * ne + j + 1, i * ne + j + 1)); GU += [(x / na, y / (ne - 1)) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
gm = bpy.data.meshes.new("scalp"); gm.from_pydata(GP.tolist(), [], GF); gm.uv_layers.new(name=head.data.uv_layers[0].name).data.foreach_set("uv", np.array(GU, "f4").ravel()); gm.polygons.foreach_set("use_smooth", [True] * len(GF)); gm.materials.append(bpy.data.materials.new("HeadScalp")); used = np.zeros(len(GP), bool); used[np.array(GF).ravel()] = True
def fine_(o):   # 이음 띠에 걸친 큰 삼각형을 잘게 나눠 두피 면에 딱 앉게 한다. 노멀은 모서리 값으로 실어 나른다
    import bmesh
    me = o.data; cn = np.empty(len(me.loops) * 3, "f4"); me.corner_normals.foreach_get("vector", cn); at = me.attributes.new("cn_", "FLOAT_VECTOR", "CORNER"); at.data.foreach_set("vector", cn); b = bmesh.new(); b.from_mesh(me); M = np.array(o.matrix_world); sc = np.linalg.norm(M[:3, 0])
    for _ in range(3):
        b.verts.ensure_lookup_table(); X = np.array([v.co[:] for v in b.verts]) @ M[:3, :3].T + M[:3, 3]; b.verts.index_update(); band = (mpos(deep, X) < 15.9) & (mpos(deep, X) > .5) & (X[:, 0] < ex - .03); es = [e for e in b.edges if (band[e.verts[0].index] or band[e.verts[1].index]) and e.calc_length() * sc > .003]
        if not es: break
        bmesh.ops.subdivide_edges(b, edges=es, cuts=1, use_grid_fill=False); bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
    b.to_mesh(me); b.free(); me.update(); cn = np.empty(len(me.loops) * 3, "f4"); me.attributes["cn_"].data.foreach_get("vector", cn); cn = cn.reshape(-1, 3); cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-9; me.attributes.remove(me.attributes["cn_"]); me.normals_split_custom_set(cn.tolist()); say("이음 띠를 나눈 뒤 점", len(me.vertices))
def neck(M):   # 머리와 몸이 만나는 목을 한 면으로 잇는다. 굵기와 빛 방향은 둘레 지도를 고르게 펴서, 살색은 몸 그림을 머리 색에 맞춰서 잇는다
    H, W = M["Mesh_Head"], M["Mesh_Wear"]; nm = [m.name.split(".")[0] for m in W.data.materials]
    if "TiedSkin" not in nm: return
    W.data.calc_loop_triangles(); H.data.calc_loop_triangles(); wx, hx = world(W).astype(float), world(H).astype(float); wt_ = np.array([t.vertices[:] for t in W.data.loop_triangles]); wl_ = np.array([t.loops[:] for t in W.data.loop_triangles]); sk = np.array([t.material_index for t in W.data.loop_triangles]) == nm.index("TiedSkin"); ht_ = np.array([t.vertices[:] for t in H.data.loop_triangles]); isk = np.zeros(len(wx), bool); isk[wt_[sk].ravel()] = True
    e = np.sort(np.concatenate([wt_[sk][:, [0, 1]], wt_[sk][:, [1, 2]], wt_[sk][:, [2, 0]]]), 1); pu, pi = np.unique(np.round(wx, 5), axis=0, return_inverse=True); e = np.sort(pi.ravel()[e], 1); u, c = np.unique(e, axis=0, return_counts=True); rv = pu[np.unique(u[c == 1])]; top = rv[(rv[:, 2] > pu[pi.ravel()[np.flatnonzero(isk)]][:, 2].max() - .05) & (np.hypot(rv[:, 0] + .02, rv[:, 1]) < .085)]
    cx = (top[:, 0].min() + top[:, 0].max()) / 2; NA, SS = 180, np.arange(-.045, .0451, .0015); ns = len(SS); cyl = lambda X: (np.degrees(np.arctan2(X[:, 1], X[:, 0] - cx)) % 360 / 360 * NA, np.hypot(X[:, 0] - cx, X[:, 1])); ta, _ = cyl(top); rz = np.array([np.median(top[np.minimum(abs(ta - a), NA - abs(ta - a)) < 6][:, 2]) if (np.minimum(abs(ta - a), NA - abs(ta - a)) < 6).any() else np.nan for a in range(NA)]); ok = ~np.isnan(rz); rz = np.interp(np.arange(NA), np.flatnonzero(ok), rz[ok], period=NA)
    for _ in range(12): rz = (np.roll(rz, 1) + np.roll(rz, -1) + 2 * rz) / 4
    far_ = ht_[(hx[ht_][:, :, 2] < rz.max() + .06).all(1)]; bv = BVHTree.FromPolygons(np.r_[hx, wx].tolist(), np.r_[far_, wt_[sk] + len(hx)].tolist()); th = np.arange(NA) / NA * 2 * np.pi; Rn = np.full((NA, ns), np.nan)
    for a in range(NA):
        for k in range(ns): h = bv.ray_cast(V((cx, 0, rz[a] + SS[k])), V((math.cos(th[a]), math.sin(th[a]), 0)), .16); Rn[a, k] = h[3] if h[0] is not None else np.nan
    for a in range(NA): g = ~np.isnan(Rn[a]); Rn[a] = np.interp(np.arange(ns), np.flatnonzero(g), Rn[a][g])
    Rm = np.median(np.stack([np.roll(np.roll(np.pad(Rn, ((0, 0), (3, 3)), "edge"), i, 0), j, 1)[:, 3:-3] for i in (-2, -1, 0, 1, 2) for j in (-3, -2, -1, 0, 1, 2, 3)]), 0); sl_ = np.abs(np.gradient(Rm, SS, axis=1)); wq = 1 - step(.8, 1.8, sl_) * step(.012, .022, np.abs(SS))[None]; lim_ = np.ones_like(wq); k0 = ns // 2
    for a in [a for a in range(NA) if min(a, NA - a) < 45]:   # 위로 올라가다 턱 밑을 만나면 거기서 멈춘다. 턱은 건드리지 않는다
        bad_ = np.flatnonzero((Rm[a, k0 - 4:] > Rm[a, k0 - 4:k0 + 1].min() + .008 + .15 * np.maximum(0, SS[k0 - 4:])) | (sl_[a, k0 - 4:] > 1.3))
        if len(bad_): kb = k0 - 4 + bad_[0]; Rm[a, kb:] = Rm[a, max(0, kb - 1)]; wq[a, max(0, kb - 2):] = 0; lim_[a, max(0, kb - 1):] = 0
    def gs(A, n):
        for _ in range(n): A = (np.roll(A, 1, 0) + np.roll(A, -1, 0) + 2 * A) / 4; A = np.pad(A, ((0, 0), (1, 1)), "edge"); A = (A[:, :-2] + A[:, 2:] + 2 * A[:, 1:-1]) / 4
        return A
    limn = np.maximum(gs(lim_, 3), 1 - step(.001, .007, SS)[None]); lim_ = np.min([np.roll(lim_, i, 0) for i in range(-4, 5)], 0); lim_ = gs(np.minimum(lim_, np.pad(lim_, ((0, 0), (0, 4)), 'edge')[:, 4:]), 10)
    fre = ((1 - step(.022, .040, SS)) * (SS > .0005))[None] * lim_; Rs = Rm.copy()   # 몸은 그대로 두고 머리 쪽 목만 몸에 맞춰 부드럽게 휜다
    for _ in range(400): Q_ = np.pad(Rs, ((0, 0), (1, 1)), "edge"); Q_ = (Q_[:, :-2] + Q_[:, 2:] + np.roll(Rs, 1, 0) * .5 + np.roll(Rs, -1, 0) * .5) / 3; Rs = Rs + (Q_ - Rs) * fre * .8
    ww = gs((1 - step(.016, .036, np.abs(SS)))[None] * np.ones((NA, 1)), 3) * limn; Rq = np.pad(Rs, ((0, 0), (30, 30)), "reflect", reflect_type="odd"); Rq = gs(Rq, 70)[:, 30:-30]; pg = np.stack([cx + Rq * np.cos(th)[:, None], Rq * np.sin(th)[:, None], rz[:, None] + SS[None]], -1); ng = np.cross(np.roll(pg, -1, 0) - np.roll(pg, 1, 0), np.gradient(pg, axis=1)); ng /= np.linalg.norm(ng, axis=-1, keepdims=True); ng = np.stack([gs(ng[..., k], 14) for k in range(3)], -1)
    def at(A, a, s_): x, y = a % NA, np.clip((s_ - SS[0]) / .0015, 0, ns - 1.001); i, j = x.astype(int) % NA, y.astype(int); u_, v_ = x - x.astype(int), y - j; i2 = (i + 1) % NA; q = (lambda z: z[:, None]) if A.ndim == 3 else (lambda z: z); return (A[i, j] * q(1 - u_) + A[i2, j] * q(u_)) * q(1 - v_) + (A[i, j + 1] * q(1 - u_) + A[i2, j + 1] * q(u_)) * q(v_)
    zr = lambda a: np.interp(a % NA, np.arange(NA + 1), np.r_[rz, rz[0]])
    R1 = gs(Rm, 6)[:, ns // 2]; r1 = lambda a: np.interp(a % NA, np.arange(NA + 1), np.r_[R1, R1[0]])
    for o in [H, W] + [x for n, x in M.items() if n == "Mesh_Wear_LOD1"]:   # 뼈에 붙는 정도: 목 둘레에서는 머리와 몸이 같은 값을 쓴다. 팔과 어깨 뼈가 섞여 있으면 팔을 내릴 때 목 살이 끌려 나온다
        X = world(o).astype(float); a, rh = cyl(X); s_ = X[:, 2] - zr(a); ot = rh - r1(a); nv = len(X); hd = step(.0, .042, s_); nk = (1 - hd) * step(-.045, .012, s_); want = {"Head": hd, "Neck": nk, "UpperChest": 1 - hd - nk}
        k_ = (step(-.075, -.02, s_) * (1 - step(.012, .050, ot))) if o is not H else (1 - step(.030, .042, s_)) * (1 - step(.008, .018, np.abs(rh - at(Rm, a, s_)))); k_ = np.where(X[:, 2] > rz.max() + .06, 0, k_); gi = {g.index: g.name for g in o.vertex_groups}; [o.vertex_groups.get(n) or o.vertex_groups.new(name=n) for n in want]; ch = np.flatnonzero(k_ > .003)
        for i in ch.tolist():
            old = {gi[g.group]: g.weight for g in o.data.vertices[i].groups if g.group in gi}; tot = sum(old.values()) or 1.; mix = {n: old.get(n, 0) / tot * (1 - k_[i]) + (want[n][i] if n in want else 0) * k_[i] for n in {*old, *want}}; top4 = sorted(mix.items(), key=lambda q: -q[1])[:4]; tt = sum(v for _, v in top4); keep_ = dict(top4)
            for n in mix: g = o.vertex_groups[n]; g.add([i], keep_[n] / tt, "REPLACE") if keep_.get(n, 0) > .002 else g.remove([i])
        say("목 뼈 무게를 맞춘 점", o.name, len(ch))
    for o in [H, W] + [x for n, x in M.items() if n == "Mesh_Wear_LOD1"]:
        X = world(o).astype(float); a, rh = cyl(X); s_ = X[:, 2] - zr(a); inn = (np.abs(s_) < .0445); R0_, w_ = at(Rm, a, s_), at(ww, a, s_) * inn; skin_ = np.zeros(len(X), bool)
        if o is H: skin_[:] = True
        else: n2 = [m.name.split(".")[0] for m in o.data.materials]; [skin_.__setitem__(list(p.vertices), True) for p in o.data.polygons if n2[p.material_index] == "TiedSkin"]
        d = rh - R0_; mv_ = at(fre, a, s_) ** .5 * inn if o is H else 0.; hug = 1 - step(.004, .008, np.abs(d)); dr = mv_ * hug * (at(Rs, a, s_) - R0_) * np.ones(len(X)); 
        if o is not H: ov = rh - at(Rs, a, s_); dr = np.where(skin_ & (s_ > -.012) & (s_ < .02) & (ov > 0), -ov * step(-.012, -.004, s_) * (1 - step(.002, .009, ov)), dr)   # 어깨로 벌어지는 자리는 서서히 놓아준다. 뚝 끊으면 접힌 조각이 삐져나온다
        if o is H: ov = rh - at(Rs, a, s_); fx = inn & (s_ < .016) & (ov > .0015) & (at(lim_, a, np.minimum(s_, .016)) > .3); dr = np.where(fx, -(ov + .0) * (1 - step(.008, .016, s_)), dr); say("삐져나와 당긴 목 점", int(fx.sum()), "최대 mm", round(float(ov[fx].max(initial=0)) * 1000, 1))
        X[:, 0] += dr * (X[:, 0] - cx) / (rh + 1e-9); X[:, 1] += dr * X[:, 1] / (rh + 1e-9)
        if o is H: tk = (1 - step(.0, .006, s_)) * hug * inn; X[:, 2] -= .006 * tk; q_ = 1 - .0007 * tk / (rh + 1e-9); X[:, 0] = cx + (X[:, 0] - cx) * q_; X[:, 1] *= q_   # 머리 쪽 끝을 몸 속으로 조금 겹쳐 실틈을 막는다
        cn = np.empty(len(o.data.loops) * 3, "f4"); o.data.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3); vi = np.empty(len(o.data.loops), "i4"); o.data.loops.foreach_get("vertex_index", vi); mi = np.linalg.inv(np.array(o.matrix_world)); o.data.vertices.foreach_set("co", (X @ mi[:3, :3].T + mi[:3, 3]).astype("f4").ravel()); o.data.update(); wn = (w_ * hug * skin_)[vi][:, None]; nl = at(ng, a, X[:, 2] - zr(a)) @ np.array(o.matrix_world)[:3, :3]; nl /= np.linalg.norm(nl, axis=1, keepdims=True) + 1e-9; cn = cn * (1 - wn) + nl[vi] * wn; cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-9
        if o is H:   # 턱 밑 목은 점마다 빛 방향이 튀어 빗살로 보인다. 이웃끼리 고르게 편다(턱과 볼은 그대로)
            _, wi = np.unique(np.round(X, 5), axis=0, return_inverse=True); wi = wi.ravel(); nw_ = wi.max() + 1; ac = lambda Q, i: np.stack([np.bincount(i, Q[:, k], nw_) for k in range(3)], 1); unit = lambda Q: Q / (np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9); VN = unit(ac(cn, wi[vi])); ed = np.empty(len(o.data.edges) * 2, "i4"); o.data.edges.foreach_get("vertices", ed); ed = wi[ed.reshape(-1, 2)]; ed = ed[ed[:, 0] != ed[:, 1]]
            fix = np.bincount(wi, (s_ < .004) & (hug > .5), nw_) > 0; V0 = unit(ac(nl, wi)); VN[fix] = V0[fix]   # 이음선에서는 몸과 같은 방향에 묶어 둔다
            for _ in range(60): VN[fix] = V0[fix]; VN = unit(VN + (lambda A: A / (np.linalg.norm(A, axis=1, keepdims=True) + 1e-9))(ac(VN[ed[:, 1]], ed[:, 0]) + ac(VN[ed[:, 0]], ed[:, 1])))
            VN[fix] = V0[fix]
            wz = (inn & (s_ > -.02)) * (1 - step(.026, .042, s_)) * (1 - step(.005, .011, np.abs(rh - at(Rm, a, s_)))); wz = np.bincount(wi, wz, nw_) / np.maximum(1, np.bincount(wi, minlength=nw_)); wz = wz[wi][vi][:, None]; cn = unit(cn * (1 - wz) + VN[wi[vi]] * wz)
        o.data.normals_split_custom_set(cn.tolist()); say("목 이음", o.name, "옮긴 거리 mm", round(float(np.abs(dr).max()) * 1000, 2))
    # 살색: 이음선 바로 위 머리 색과 바로 아래 몸 색을 방위마다 견줘 몸 그림에 곱한다
    def tex_(p): t = bpy.data.images.load(p); q = np.empty(t.size[0] * t.size[1] * 4, "f4"); t.pixels.foreach_get(q); return t, q.reshape(t.size[1], t.size[0], 4)
    def samp(q, uv): return q[np.clip((uv[:, 1] % 1 * q.shape[0]).astype(int), 0, q.shape[0] - 1), np.clip((uv[:, 0] % 1 * q.shape[1]).astype(int), 0, q.shape[1] - 1), :3]
    uvs = lambda o: (lambda z: (o.data.uv_layers[0].data.foreach_get("uv", z), z.reshape(-1, 2))[1])(np.empty(len(o.data.loops) * 2, "f4")); hn = [m.name.split(".")[0] for m in H.data.materials]; HU, WU = uvs(H), uvs(W); hl_ = np.array([t.loops[:] for t in H.data.loop_triangles]); hm = np.array([hn[t.material_index] == "HeadScalp" for t in H.data.loop_triangles]); hc = hx[ht_].mean(1); wc = wx[wt_].mean(1); qh = [tex_(f"{OUT}/{who}_head_c.png")[1], tex_(f"{OUT}/{who}_scalp_c.png")[1]]; bi, qb = tex_(f"{OUT}/{who}_skin2_c.png"); a, rh = cyl(hc); s_ = hc[:, 2] - zr(a); g = (s_ > .001) & (s_ < .012) & (np.abs(rh - at(Rm, a, s_)) < .004); col = np.where(hm[:, None], samp(qh[1], HU[hl_].mean(1)), samp(qh[0], HU[hl_].mean(1))); ab, rb = cyl(wc); sb = wc[:, 2] - zr(ab); gb = sk & (sb < -.001) & (sb > -.012) & (rb < .12); cb = samp(qb, WU[wl_].mean(1))
    def ringc(a, c): o_ = np.zeros((NA, 3)); n_ = np.zeros(NA); np.add.at(o_, a.astype(int) % NA, c); np.add.at(n_, a.astype(int) % NA, 1); f = np.exp(-.5 * (np.minimum(np.arange(NA), NA - np.arange(NA)) / 6.) ** 2); F_ = lambda z: np.real(np.fft.ifft(np.fft.fft(z, axis=0) * np.fft.fft(f).reshape((-1,) + (1,) * (z.ndim - 1)), axis=0)); return F_(o_) / np.maximum(1e-6, F_(n_))[:, None]
    gain = np.clip(ringc(a[g], col[g]) / np.maximum(.05, ringc(ab[gb], cb[gb])), .7, 1.4); say("목 살색 맞춤 가운데", np.median(gain, 0).round(3).tolist()); Hh, Ww = qb.shape[:2]; mul = np.ones((Hh, Ww, 3), "f4"); av, _ = cyl(wx); sv = wx[:, 2] - zr(av); gv = 1 + (np.stack([np.interp(av, np.arange(NA + 1), np.r_[gain[:, k], gain[0, k]]) for k in range(3)], 1) - 1) * (1 - step(.0, .10, -sv))[:, None]
    for t, l in zip(wt_[sk], wl_[sk]):
        d_ = gv[t]
        if np.abs(d_ - 1).max() < .003: continue
        q = WU[l] * [Ww, Hh] - .5; x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0); x1, y1 = np.ceil(q.max(0)).astype(int) + 3; x1, y1 = min(x1, Ww), min(y1, Hh); X_, Y_ = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); (ax, ay), (bx_, by), (cx_, cy) = q; D = (by - cy) * (ax - cx_) + (cx_ - bx_) * (ay - cy)
        if abs(D) < 1e-6 or not X_.size: continue
        p_ = ((by - cy) * (X_ - cx_) + (cx_ - bx_) * (Y_ - cy)) / D; r_ = ((cy - ay) * (X_ - cx_) + (ax - cx_) * (Y_ - cy)) / D; o_ = 1 - p_ - r_; tol = -2 * max(abs(bx_ - cx_) + abs(by - cy), abs(ax - cx_) + abs(ay - cy), abs(ax - bx_) + abs(ay - by)) / abs(D); K_ = (p_ > tol) & (r_ > tol) & (o_ > tol); p_, r_, o_ = (np.clip(z, 0, 1) for z in (p_, r_, o_)); t_ = p_ + r_ + o_; p_, r_, o_ = p_ / t_, r_ / t_, o_ / t_; mul[y0:y1, x0:x1][K_] = (np.clip(p_, 0, 1)[..., None] * d_[0] + np.clip(r_, 0, 1)[..., None] * d_[1] + np.clip(o_, 0, 1)[..., None] * d_[2])[K_]
    qb = qb.copy(); qb[..., :3] = np.clip(qb[..., :3] * mul, 0, 1); bi.pixels.foreach_set(qb.ravel()); bi.filepath_raw = f"{OUT}/{who}_skin2_c.png"; bi.file_format = "PNG"; bi.save()
def scalp(o, rig):
    """옛 머리카락 면을 지우고 두피를 붙인다."""
    fine_(o); X = world(o); L = par(X)[4]; kill = (mpos(km_.astype(float), X) > .6) & (L > .02); o.data.calc_loop_triangles(); kill |= bun[:len(X)] if len(X) == len(bun) else False; fs_ = np.array([kill[list(q.vertices)].mean() > .5 for q in o.data.polygons]); only(o); o.data.vertices.foreach_set("select", np.zeros(len(X), bool)); o.data.edges.foreach_set("select", np.zeros(len(o.data.edges), bool)); o.data.polygons.foreach_set("select", fs_); bpy.context.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.delete(type="FACE"); bpy.ops.object.mode_set(mode="OBJECT")
    E = np.array([e.vertices[:] for e in o.data.edges]); n = len(o.data.vertices); lab = np.arange(n)   # 떨어져 나온 부스러기를 치운다
    while True:
        m = np.minimum(lab[E[:, 0]], lab[E[:, 1]]); nw = lab.copy(); np.minimum.at(nw, E[:, 0], m); np.minimum.at(nw, E[:, 1], m); nw = nw[nw]
        if (nw == lab).all(): break
        lab = nw
    X = world(o); cnt = np.bincount(lab, minlength=n)[lab]; cx = np.bincount(lab, X[:, 0], minlength=n)[lab] / cnt; bit = ((cnt < 260) & (cx < ex - .045) | (cnt < 90) & (cx < ex - .024)); drop(o, bit); say("지운 점", int(kill.sum()), "부스러기", int(bit.sum())); g = bpy.data.objects.new("scalp", gm.copy()); bpy.context.scene.collection.objects.link(g); drop(g, ~used); 
    for q, f in ears:
        em = bpy.data.meshes.new("ear"); em.from_pydata(q.tolist(), [], f.tolist()); pa_ = par(q); uv = np.c_[((pa_[0] + 180) % 360) / na, (pa_[1] - EL[0]) / (ne - 1)]; em.uv_layers.new(name=gm.uv_layers[0].name).data.foreach_set("uv", uv[f.ravel()].astype("f4").ravel()); em.materials.append(gm.materials[0]); em.polygons.foreach_set("use_smooth", [True] * len(f)); eo = bpy.data.objects.new("ear", em); bpy.context.scene.collection.objects.link(eo); only(g, eo); bpy.ops.object.join()
    g.vertex_groups.new(name="Head").add(list(range(len(g.data.vertices))), 1, "REPLACE"); GX = world(g); GN = np.array([v.normal[:] for v in g.data.vertices]); ns = len(g.data.vertices) - sum(len(q) for q, _ in ears); gl = lambda Q_: np.stack([mpos(gn[..., k], Q_) for k in range(3)], -1); GN[:ns] = gl(GX[:ns])   # 두피와 이음매 둘레의 얼굴이 같은 노멀 지도를 써서 빛이 이어진다
    g0_ = np.linalg.norm(gp0 - org, axis=-1); XO = world(o); _, _, OO, DO, LO = par(XO); ro = mpos(g0_, XO); ws = mpos(1 - step(8, 15, deep), XO) * (LO > .05) * (1 - step(.004, .008, np.abs(LO - ro))); XN = OO + DO * (LO * (1 - ws) + ro * ws)[:, None]   # 이음매 둘레의 얼굴을 두피와 같은 면에 앉힌다. 겹친 조각이 찢겨 보이지 않는다
    mi = np.linalg.inv(np.array(o.matrix_world)); cn0 = np.empty(len(o.data.loops) * 3, "f4"); o.data.corner_normals.foreach_get("vector", cn0); o.data.vertices.foreach_set("co", (XN @ mi[:3, :3].T + mi[:3, 3]).astype("f4").ravel()); o.data.update()
    XO = world(o); LO = par(XO)[4]; wo = mpos(1 - step(12, 20, deep), XO) * (LO > .05) * (1 - step(ex - .05, ex - .03, XO[:, 0])); near_r = np.abs(LO - mpos(g0_, XO)) < .006; wo = (wo * near_r)[:, None]; vi = np.empty(len(o.data.loops), "i4"); o.data.loops.foreach_get("vertex_index", vi); cn = cn0.reshape(-1, 3); cn = cn * (1 - wo[vi]) + gl(XO)[vi] * wo[vi]; cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-9; o.data.normals_split_custom_set(cn.tolist())
    e_ = np.tile(near01, 2)[:, None]; q_ = gl(GX[ns:]); GN[ns:] = GN[ns:] * (1 - e_) + q_ * e_; GN /= np.linalg.norm(GN, axis=1, keepdims=True) + 1e-9; g.data.normals_split_custom_set_from_vertices(GN.tolist()); g.matrix_world = o.matrix_world @ (o.matrix_world.inverted()); only(o, g); bpy.ops.object.join()
def sl(a, b, t): a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); w = math.acos(np.clip(a @ b, -1, 1)); return a if w < 1e-4 else (math.sin((1 - t) * w) * a + math.sin(t * w) * b) / math.sin(w)
P, F, U, N_, K_ = [], [], [], [], []; KIND = {"full": (0, 1, 2), "mid": (3, 4, 5), "thin": (6,), "wisp": (7,)}
def smooth(a, k):
    for _ in range(k): a[1:-1] = a[1:-1] * .5 + (a[:-2] + a[2:]) * .25
    return a
def card(path, out, width, kind, occ, cols=4, bulge=.10, tip=.75, ball=.75, cut=0., twist=0., far=1., root=0., fin=0.):
    """길을 따라 판 하나. width 판 너비(m), occ 겉 1 속 0, ball 노멀을 두상 쪽으로 눕히는 정도, cut 끝을 얼마나 짧게 자를지(그림의 아래쪽을 버린다)."""
    path, out = smooth(np.array(path, float), 4), smooth(np.array(out, float), 4); t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; out = out - t * (out * t).sum(1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9; s = np.cross(t, out); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; LL = L[-1]; L /= LL; w = width * (.8 + .2 * step(0, .2, L)) * (1 - (1 - tip) * step(.4, 1, L)); root *= rng.uniform(.5, 1.4); fin *= rng.uniform(.4, 1.5); n0 = len(P); c = rng.choice(KIND[kind]); tone = rng.uniform(0, 1); fl = rng.random() < .5; xs = np.linspace(-.5, .5, cols)
    for i in range(len(path)):
        a = twist * L[i]; sa = s[i] * math.cos(a) + out[i] * math.sin(a); oa = out[i] * math.cos(a) - s[i] * math.sin(a)
        for x in xs: P.append(path[i] + sa * w[i] * x + oa * w[i] * bulge * (1 - (2 * x) ** 2)); u = -x if fl else x; U.append(((c + .5 + u * .94) / 8, 1 - L[i] * (1 - cut))); n = oa + sa * x * bulge * 6; n /= np.linalg.norm(n); q = P[-1] - ctr; q = q * [1, 1, .55]; q /= np.linalg.norm(q) + 1e-9; n = n * (1 - ball) + q * ball; N_.append(n / np.linalg.norm(n)); K_.append((L[i] * far, occ, tone, float((step(0, root, L[i] * LL) if root else 1.) * (1 - step(LL - fin, LL, L[i] * LL) if fin else 1.))))
    for i in range(len(path) - 1):
        for k in range(cols - 1): a = n0 + i * cols + k; F.append((a, a + 1, a + 1 + cols, a + cols))
u3 = lambda az, el: np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
def puff(t, hi, base): return base + (1 - base) * step(0, hi, t)   # 볼륨은 가르마에서도 거의 다 살아 있어야 한다. 가르마만 두피에 붙으면 정수리가 두 쪽으로 갈라져 보인다
def dome(d, k=1.):   # 옆머리 윗부분(정수리와 귀 사이)의 볼륨을 줄여 정수리를 봉긋하게 한다. 어디나 똑같이 부풀리면 머리가 네모나고 평평해 보인다. (볼륨 배수, 층 두께 배수)
    side_ = k * step(.22, .52, abs(d[1])); z = d[2]; return 1 - side_ * (1 - np.interp(z, [.05, .35, .60, .80, .93], [1., .55, .10, .10, .9])), 1 - side_ * (1 - np.interp(z, [.2, .5, .8, .95], [1., .7, .7, 1.]))
def bob():
    def side(phi, off, width, end, kind, occ, front=False, wob=0., bow=0., **kw):
        """phi = 정면에서 잰 방위(도, 왼쪽이 +). 앞쪽 판은 관자놀이를 쓸고 귀 위를 넘어 귀 뒤로, 뒤쪽 판은 정수리에서 곧게 떨어진다."""
        s_ = np.sign(phi); a = abs(phi); rx = np.interp(a, [30, 60, 100, 180], [.050, .036, .0, -.040]) + rng.normal(0, .006); q = np.array([rx, -s_ * rng.uniform(.002, .016), .1]); r0 = q / np.linalg.norm(q); tuck = a < 112 and not front; a1 = 112 + (112 - a) * .02 + rng.uniform(-3, 12) if tuck else a
        r1 = u3(s_ * a1, -8. if a1 > 100 else -4.); rm = u3(s_ * (a * .55 + 42), np.interp(a, [46, 112], [-6, 40]) + rng.normal(0, 3)) if tuck else None; path, out = [], []
        for t in np.linspace(.0, 1, 13): d = sl(sl(r0, rm, t), sl(rm, r1, t), t) if tuck else sl(r0, r1, t); kv, ko = dome(d); lift = off * ko * step(-.12, .20, t) + kv * B.get("vol", .006) * puff(t, .16, .84) * (.5 + .5 * step(52, 100, a) * step(-.1, .25, t) + .5 * (1 - step(-.1, .25, t))) * (1 - .35 * step(.6, 1, t)) + .003 * math.sin(math.pi * t); path.append(ctr + d * (rad(d) + lift)); out.append(d)
        b = path[-1]; p = math.radians(s_ * a1); ho = np.array([math.cos(p), math.sin(p), 0]); z1 = ez + end
        for t in np.linspace(0, 1, 10)[1:]: z = b[2] + (z1 - b[2]) * t; inn = -.013 * math.sin(math.pi * min(1, t * 1.05)) + .022 * step(.55, 1.05, t); path.append(np.array([b[0], b[1], z]) - ho * inn + np.array([-math.sin(p), math.cos(p), 0]) * (wob * math.sin(t * 2.6) + (s_ * (.005 * t - bow * math.sin(math.pi * t)) if front else 0)) + (np.array([.030, 0, 0]) * step(.15, 1, t) * (1 - step(112, 132, a1)) if tuck else 0)); out.append(ho + np.array([0, 0, -.35 * step(.6, 1, t)]))
        card(path, out, width, kind, occ, **kw)
    end_, fc = B["end"], B.get("face", 46)
    for off, n, w, dz, kind, occ in ((.0020, 46, .026, .012, "full", .15), (.0050, 52, .024, .006, "full", .45), (.0078, 60, .021, .002, "full", .8), (.0100, 64, .018, -.002, "mid", 1.), (.0112, 40, .015, -.002, "mid", 1.)):
        for i in range(n): phi = -180 + 360 * (i + rng.uniform(-.4, .4)) / n; phi = (phi + 180) % 360 - 180; abs(phi) > fc and side(phi, off + rng.normal(0, .0007), w * rng.uniform(.85, 1.15), end_ - .010 + dz + rng.normal(0, .002) + .008 * step(110, 180, abs(phi)), kind, occ, cut=.17, tip=.9, fin=.014)
    for i in range(26): side(rng.choice([-1, 1]) * rng.uniform(fc + 8, 180), .0125 + rng.uniform(-.001, .0015), rng.uniform(.012, .018), end_ + rng.normal(-.004, .006), "wisp" if i % 3 else "thin", 1., wob=rng.normal(0, .004))
    for off, n, w, kind, occ in ((.0045, 5, .013, "mid", .7), (.0070, 6, .012, "mid", 1.), (.0090, 5, .011, "thin", 1.)):   # 앞머리와 옆머리를 잇는 층: 관자놀이를 덮고 귀 앞으로 가늘게 내려온다
        for s_ in (-1, 1):
            for i in range(n): a = 45 + 33 * (i + rng.uniform(-.4, .4)) / n; side(s_ * a, off + rng.normal(0, .0005), w * rng.uniform(.8, 1.2), np.interp(a, [45, 60, 78], [-.030, -.055, -.085]) + rng.normal(0, .007), kind, occ, True, rng.normal(0, .002), tip=.6)
    for s_ in (-1, 1):
        for i in range(12): a = 40 + 26 * (i + rng.uniform(0, 1)) / 12; side(s_ * a, .0030 + rng.random() * .0045, .015, np.interp(a, [40, 66], [-.018, -.050]) + rng.normal(0, .007), "mid", 1., True, rng.normal(0, .002), tip=.6, root=.02, fin=.02)
    for s_ in (-1, 1):   # 정수리에서 곧게 떨어져 귀 위에서 끝나는 짧은 층. 앞머리 판과 귀 뒤로 넘긴 판 사이의 비스듬한 단과 빈틈을 덮는다
        for i in range(44): a = 56 + 24 * (i + rng.uniform(0, 1)) / 44; side(s_ * a, .0085 + rng.random() * .0035, rng.uniform(.008, .014), np.interp(a, [56, 72, 84, 102], [-.034, -.026, -.006, .002]) + rng.normal(0, .007), ("mid", "thin", "mid", "wisp")[i % 4], 1., True, rng.normal(0, .002), tip=.55, root=.02, fin=.03)
    baby(260, lambda az: u3(np.sign(az) * 118, 22), 84, -6, 5, .34, (.004, .009), .004, skip=48)
    for s_ in (-1, 1):   # 볼선을 감싸며 턱까지 내려오는 긴 옆머리
        for i in range(3): a = rng.uniform(70, 86); side(s_ * a, .0085 + rng.normal(0, .0012), rng.uniform(.008, .014), rng.uniform(-.115, -.080), ("thin", "wisp", "mid")[i % 3], 1., True, rng.normal(0, .003), rng.uniform(.004, .011), tip=.35)
    def bang(y, off, width, end, lean, kind, occ):
        q = np.array([.050 + rng.normal(0, .004), y * .42, .1]); r0 = q / np.linalg.norm(q); path, out = [], []; ye = y * 1.0 + lean
        for t in np.linspace(0, 1, 15):
            el = math.radians(np.interp(t, [0, 1], [math.degrees(math.asin(r0[2])), math.degrees(math.atan2(end - .018, .105))])); yy = q[1] / .112 * (1 - t) + ye / .112 * t; d = np.array([math.sqrt(max(1e-4, 1 - yy * yy)) * math.cos(el), yy, math.sin(el)]); d /= np.linalg.norm(d); path.append(ctr + d * (rad(d) + off * (.4 + .6 * step(0, .3, t)) + B.get("vol", .006) * puff(t, .22, .84) * (1 - step(.55, 1, t)) + .007 * math.sin(math.pi * min(1, t * 1.15)))); out.append(d)
        card(path, out, width, kind, occ, tip=.7)
    wide = B.get("wide", .070)
    for off, n, w, kind, occ, up in ((.0020, 11, .010, "mid", .6, .006), (.0036, 12, .008, "mid", .9, .0), (.0052, 22, .007, "thin", 1., -.007), (.0064, 16, .008, "wisp", 1., -.010)):
        for i in range(n): y = -wide + 2 * wide * (i + rng.uniform(-.35, .35)) / (n - 1); bang(y, off + rng.normal(0, .0005), w * rng.uniform(.8, 1.2), B["bang"] - .010 + up + rng.normal(0, .006) + .006 * math.exp(-(y / .014) ** 2) - .014 * step(.036, .056, abs(y)) - .040 * step(.052, .072, abs(y)), rng.normal(0, .003) + .10 * y, kind, occ)
BW = [BVHTree.FromPolygons(world(o).tolist(), [q.vertices[:] for q in o.data.polygons]) for _, M in sets.values() for n, o in M.items() if n.startswith("Mesh_Wear") and "LOD1" not in n]
def settle(p, gap):
    """몸(두 차림 모두) 밖으로 민다."""
    for T_ in BW:
        h = T_.find_nearest(V(p), .07)
        if h[0] is not None: g = float((V(p) - h[0]).dot(h[1])); p = p + np.array(h[1]) * (gap - g) if g < gap else p
    return p
def settle_path(path, gap, k0, skull=True):
    """길 전체를 몸과 뒤통수 밖으로 민다. 점마다 따로 밀면 닿는 자리에서 뚝 꺾여 검은 조각이 생긴다."""
    Q0 = np.array(path); D = np.zeros_like(Q0)
    for _ in range(3):
        for i in range(k0, len(Q0)):
            q = settle(Q0[i] + D[i], gap); v = q - ctr; L = np.linalg.norm(v); d = v / L
            if skull and d[2] > -.80: q = ctr + d * max(L, rad(d) + .006 + gap)
            D[i] = q - Q0[i]
        for _ in range(10): D[1:-1] = D[1:-1] * .5 + (D[:-2] + D[2:]) * .25; D[-1] = D[-2]
    return list(Q0 + D)
hair_el = lambda az: float(np.interp(abs(az), H_["az"], H_["hair"]) + rough(az))
def baby(n, toward, wide=78, lo=-3.5, hi=1.5, far=.24, w=(.010, .016), up=.0035, skip=0):
    """머리선의 짧은 솜털: 살에서 머리로 넘어가는 자리를 부드럽게 한다."""
    for i in range(n):
        az = rng.uniform(skip, wide) * rng.choice([-1, 1]) if skip else rng.uniform(-wide, wide); r0 = u3(az, hair_el(az) + rng.uniform(lo, hi) + 1.6 * math.sin(math.radians(az) * 9 + 1) * step(5, 20, abs(az))); r1 = toward(az); path, out = [], []; g = rng.uniform(.10, far)
        for t in np.linspace(0, 1, 7): d = sl(r0, r1, t * g); path.append(ctr + d * (rad(d) + .0008 + up * t)); out.append(d)
        card(path, out, rng.uniform(*w), "thin" if i % 3 else "wisp", 1., cols=3, tip=.9, far=.3, root=.028)
def long():
    """옆가르마에서 갈라져 귀 뒤와 어깨로 흘러내리는 긴 웨이브."""
    G = C["long"]; py, vol = G["part"], G.get("vol", .010); LK, lr = {}, np.random.default_rng(G.get("seed", 5))   # 다발: 같은 다발의 판은 같은 굽이로 함께 흐른다(판마다 따로 굽으면 땋은 머리로 보인다)
    def lock(s_, a1):
        k = (s_, int(a1 // 11))
        if k not in LK: LK[k] = (k[1] * .8 + s_ + lr.normal(0, .55), lr.uniform(.100, .135), lr.uniform(.65, 1.25), lr.uniform(.062, .126), lr.normal(0, .014), lr.normal(.062, .010))
        return LK[k]
    def one(s_, a, off, width, kind, occ, dz=0., line_=False, tip=.6, near=False):
        kf = 1 - step(26, 52, a) if not line_ else 0.; width *= 1 - .55 * kf   # 이마선 바로 위의 넓은 판은 아래쪽 절반이 이마로 내려와 빗살로 보인다
        pe = math.radians(max(hair_el(0) + 6 * kf + 1, np.interp(a, [20, 60, 100, 180], [hair_el(0) + 7, 62, 86, 114]) + rng.normal(0, 3))); q = np.array([math.cos(pe) * .1, py - s_ * (rng.uniform(.0005, .004) if near else rng.uniform(.002, .016)) * step(66, 80, math.degrees(pe)), math.sin(pe) * .1]); r0 = q / np.linalg.norm(q)
        if line_: az0 = math.degrees(math.atan2(py, .075)) + s_ * rng.uniform(1, 62); k5 = 1 - step(16, 40, abs(az0 - math.degrees(math.atan2(py, .075)))); r0 = u3(az0, hair_el(az0) + rng.uniform(-1.5, 3) + k5 * rng.uniform(7, 10)); a = 30 + abs(az0) * .6
        tuck = a < 112 and (s_ < 0 and rng.random() > (.20 if a > 40 and off > .004 else 0.) or a > G.get("open", 60)); front = a < 112 and not tuck; a1 = 108 + rng.uniform(0, 22) if tuck else (np.interp(a, [20, 112], [84, 114]) + rng.uniform(-6, 6) if front else a); LP, LW, LA, LY, LZ, LX = lock(s_, a1); inn_ = off < .006 and a1 >= 112 or off < .004; wp = LP + rng.normal(0, .22); AZ = abs(az0) if line_ else 0; r1 = u3(s_ * a1, -14. if a1 < 125 else -20.); rm = u3(s_ * (a * .35 + 50 + .85 * step(78, 114, a) * (a * .65 - 50) if tuck else np.interp(a, [20, 112], [47, 96])), np.interp(a, [20, 112], [G.get('arch', 31) + 5, 42]) + rng.normal(0, 3)) if a < 112 else None; rm = u3(s_ * (AZ * .5 + rng.uniform(42, 50)), hair_el(AZ) * .6 + 13 + rng.normal(0, 3.5)) if line_ else rm; path, out = [], []   # 이마선은 아치처럼 옆으로 돌아 내려간다. 가르마에서 귀로 곧장 가면 관자놀이를 비스듬히 덮는다
        for t in np.linspace(0, 1, 14): d = sl(sl(r0, rm, t), sl(rm, r1, t), t) if rm is not None else sl(r0, r1, t); wv_ = .055 * math.sin(math.pi * step(.45, 1, t)) * math.sin(9 * t + wp); d = d + np.array([-d[1], d[0], 0]) * wv_; d /= np.linalg.norm(d); kv, ko = dome(d, G.get("dome", 1.)); lift = .003 * math.cos(9 * t + wp) * step(.4, .8, t) + off * ko * step(-.12, .2, t) + kv * vol * (step(0., .24, t) if line_ else puff(t, .16, .84 * step(hair_el(0) + 2, hair_el(0) + 24, math.degrees(pe)))) * (1 - .5 * step(.55, 1, t)); path.append(ctr + d * (rad(d) + lift)); out.append(d)
        b = path[-1]; z1 = ez + G["end"] + dz + LZ + rng.normal(0, .010); fwd = a1 < 112 or (a1 < 126 and rng.random() < .55); tg = np.array([.062 + rng.normal(0, .012), s_ * rng.uniform(.072, .128)]) if fwd and inn_ else np.array([LX + rng.normal(0, .007), s_ * (LY + rng.normal(0, .008))]) if fwd else np.array([-.105, b[1] * 1.12 + rng.normal(0, .006)]); ph = LP + rng.normal(0, .25); p_ = math.radians(s_ * a1); ho = np.array([math.cos(p_), math.sin(p_), 0]); tn = np.array([-math.sin(p_), math.cos(p_), 0]); A_ = G.get("wave", .017) * (LA if not inn_ else .35 if a1 >= 112 else .8) * rng.uniform(.85, 1.15)
        for t in np.linspace(0, 1, 46)[1:]:
            z = b[2] + (z1 - b[2]) * t; m = step(.04, .80, t); xy = b[:2] * (1 - m) + tg * m; k = A_ * step(-.05, .25, t) * (1 + .35 * t); w = 6.283 * (z - ez) / LW + ph; q = np.array([xy[0], xy[1], z]) + tn * k * math.sin(w) + ho * k * .6 * math.cos(w); q = settle(q, .0035 + off * .8 + .002 * (1 + math.sin(w * 1.0 + 1))); path.append(q); o2 = q - np.array([-.01, 0, z]); out.append(o2 / (np.linalg.norm(o2) + 1e-9))
        pa = smooth(np.array(path), 4); tv = np.diff(pa, axis=0); tv /= np.linalg.norm(tv, axis=1, keepdims=True) + 1e-9
        if (tv[1:] * tv[:-1]).sum(1)[13:].min() < .62: path = settle_path(list(smooth(np.array(path), 40)), .0035 + off * .8, 14, False)   # 어깨에 부딪혀 뚝 꺾인 가닥은 넓게 휘어 넘어가게 한다
        card(path, out, width, kind, occ, tip=tip, bulge=.16, ball=.45, cut=.05, root=.040 if line_ else .012, fin=.03)
    for off, n, w, kind, occ, dz in ((.0015, 44, .026, "full", .15, .030), (.0045, 50, .024, "full", .45, .012), (.0075, 56, .021, "full", .8, .0), (.0100, 58, .018, "mid", 1., -.004), (.0118, 34, .015, "mid", 1., -.010)):
        for i in range(n): phi = -180 + 360 * (i + rng.uniform(-.4, .4)) / n; phi = (phi + 180) % 360 - 180; abs(phi) > 20 and one(np.sign(phi), abs(phi), off + rng.normal(0, .0007), w * rng.uniform(.85, 1.15), kind, occ, dz)
        for s_ in (-1, 1): off < .009 and [one(s_, rng.uniform(20, 58), off * .7 + .001, .012, "mid", max(occ, .6), dz, near=True) for _ in range(9)]   # 가르마 옆을 촘촘히 채워 두피가 넓게 드러나지 않게 한다
        for s_ in (-1, 1): [one(s_, 40, off * .8 + rng.normal(0, .0005), w * .8, kind if off < .008 else "mid", max(occ, .5), dz, True) for _ in range(6)]
    for i in range(56): one((-1, 1)[i % 2], 127 + 53 * (i + rng.uniform(0, 1)) / 56, .0025 + .003 * rng.random(), rng.uniform(.027, .034), "full", .3, rng.normal(-.012, .010), tip=1.)   # 등 쪽 속을 채워 살이 비치지 않게 한다
    for i in range(30): one(rng.choice([-1, 1]), rng.uniform(25, 178), .0135 + rng.uniform(-.001, .003), rng.uniform(.012, .018), "wisp" if i % 3 else "thin", 1., rng.normal(0, .015))
    for i in range(72):   # 가르마를 따라 이마에서 뒤로 넘긴 가닥. 양쪽 뿌리의 잘린 끝이 정수리 윤곽에 톱니로 서는 것을 덮고 가르마를 옆으로 쓸어 넘긴 듯 보이게 한다
        e0 = hair_el(0) + rng.uniform(2, 52) ** 1.; e1 = e0 + rng.uniform(34, 62); s_ = (-1, 1)[i % 2]; y0 = py + s_ * rng.uniform(-.006, .016); sw = s_ * rng.uniform(.030, .085); path, out = [], []
        for t in np.linspace(0, 1, 18): e = math.radians(e0 + (e1 - e0) * t); d = np.array([math.cos(e) * .1, y0 + sw * t ** 1.25, math.sin(e) * .1]); d /= np.linalg.norm(d); path.append(ctr + d * (rad(d) + .001 + vol * (.25 + .67 * step(0, .14, t)) * step(hair_el(0) - 4, hair_el(0) + 20, math.degrees(e)) + rng.uniform(.0, .0004) + .0022 * (i % 3) / 2)); out.append(d)
        card(path, out, rng.uniform(.007, .012), ("mid", "thin", "wisp")[i % 3], 1., tip=.6, root=.03, fin=.05)
    baby(16, lambda az: u3(np.sign(az - math.degrees(math.atan2(py, .075))) * 95, 25), 34, 3, 7, .24, (.004, .007))
    baby(260, lambda az: u3(np.sign(az - math.degrees(math.atan2(py, .075))) * 100, 20), 50, -4, 4, .30, (.0035, .008), .006)
    for i in range(90):   # 이마에서 귀까지의 가장자리를 풀어 주는 잔머리: 큰 흐름보다 조금 아래로 흘러 귀 앞뒤로 사라진다
        s_ = (-1, 1)[i % 2]; az = rng.uniform(24, 78); r0 = u3(s_ * az, hair_el(az) + rng.uniform(-1, 7) + 8 * (1 - step(28, 52, az))); d1 = u3(s_ * rng.uniform(80, 104), rng.uniform(-16, 14)); rm = u3(s_ * (az * .5 + rng.uniform(38, 50)), hair_el(az) * .55 + rng.uniform(-6, 6)); path, out = [], []; g = rng.uniform(.45, 1.)
        for t in np.linspace(0, 1, 12): t = t * g; d = sl(sl(r0, rm, t), sl(rm, d1, t), t); path.append(ctr + d * (rad(d) + .0012 + .009 * math.sin(math.pi * t) + .003 * t)); out.append(d)
        card(path, out, rng.uniform(.0035, .008), ("thin", "wisp", "thin")[i % 3], 1., cols=3, tip=.5, root=.03, fin=.035)
    for i in range(150):   # 귀 앞 구레나룻: 이마선 끝에서 아래로 가늘게 흩어진다. 없으면 관자놀이가 잘린 듯 보인다
        s_ = (-1, 1)[i % 2]; az = rng.uniform(56, 88); r0 = u3(s_ * az, hair_el(az) + rng.uniform(0, 7)); d1 = u3(s_ * (az + rng.uniform(4, 12)), hair_el(az) - rng.uniform(4, 11) - 9 * step(66, 78, az) * (1 - step(84, 90, az)) * rng.random()); path, out = [], []
        for t in np.linspace(0, 1, 8): d = sl(r0, d1, t); path.append(ctr + d * (rad(d) + .0009 + .0022 * math.sin(math.pi * t))); out.append(d)
        card(path, out, rng.uniform(.003, .007), "thin" if i % 3 else "wisp", 1., cols=3, tip=.4, root=.006, fin=.016)
def pony():
    """머리선에서 뒤쪽 높은 매듭으로 모아 묶고, 꼬리는 굽이쳐 떨어진다."""
    G = C["pony"]; T0 = np.array([ex + G["tie"][0], 0, ez + G["tie"][1]]); dT = (T0 - ctr) / np.linalg.norm(T0 - ctr); RT = max(np.linalg.norm(T0 - ctr), rad(dT) + G.get("vol", .010) * .6 + .006); T0 = ctr + dT * RT
    hp = np.array([u3(a, hair_el(a)) for a in range(-180, 181)]); HL_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hp, axis=0), axis=1))]; HL_ /= HL_[-1]
    for off, n, w, kind, occ in ((.0010, 56, .022, "full", .65), (.0030, 60, .019, "full", .85), (.0048, 84, .016, "mid", 1.), (.0060, 60, .014, "thin", 1.), (.0066, 90, .012, "wisp", 1.)):
        for i in range(n):
            az = float(np.interp((i + rng.uniform(-.4, .4)) / n % 1, HL_, np.arange(-180, 181))); r0 = u3(az, hair_el(az) + (rng.uniform(5, 17) if kind == "full" else rng.uniform(1, 14) if kind == "mid" else rng.uniform(-3, 13)) + 1.6 * math.sin(math.radians(az) * 9 + 1) * step(5, 20, abs(az)) + 4 * step(112, 135, abs(az))); f = 0.; bw_ = (.075 * math.sin(math.radians(az) * 5 + 2) + .03 * math.sin(math.radians(az) * 9) + rng.normal(0, .010)) * (1 - step(70, 110, abs(az))); path, out = [], []; cl = .0030 * (math.sin(math.radians(az) * 5 + off * 260) + .7 * math.sin(math.radians(az) * 11 + 1 + off * 400)); sag = cl + rng.normal(0, .0022 if off > .004 else .0008); up = u3(az * .92, 40)
            for t in np.linspace(f, 1, 17): gw = 1 - step(75, 150, abs(az)); d = sl(sl(r0, sl(dT, up, gw), t * gw), dT, (step(0, 1, t) * .35 + t * .65) * gw + t * (1 - gw)); d = d + np.array([-d[1], d[0], 0]) * bw_ * math.sin(math.pi * t ** .8); d /= np.linalg.norm(d); kv, ko = dome(d, G.get("dome", .8)); k = step(.50, 1., t); path.append(ctr + d * ((rad(d) + off * ko * step(-.05, .3, (t - f) / (1 - f)) + kv * G.get("vol", .010) * math.sin(math.pi * min(1, t * 1.02)) ** 1.5 + sag * math.sin(math.pi * t)) * (1 - k) + (RT + off * .6) * k)); out.append(d)
            card(path, out, w * rng.uniform(.85, 1.15), kind, occ, tip=.45, cut=.18, root=.045 + .03 * step(112, 135, abs(az)))
    ax = np.array(G.get("ax", [-.62, 0, .78])); ax /= np.linalg.norm(ax); e1 = np.array([0, 1., 0]); e2 = np.cross(ax, e1); base = T0 - ax * .004
    for k in range(5):   # 매듭을 감은 머리카락
        path = [base + ax * (.002 + .0042 * k) + (e1 * math.cos(x) + e2 * math.sin(x)) * (G.get("wrap", .0205) + .0012 * (k % 2)) for x in np.linspace(k * 1.3, k * 1.3 + 6.6, 22)]; out = [(q - base - ax * ((q - base) @ ax)) / .016 for q in path]; card(path, out, .010, "full", .85, tip=1., ball=0., cut=.3)
    P3 = np.array(G["tail"])
    for off, n, kind, w, occ in ((.30, 26, "full", .024, .85), (.60, 34, "full", .022, .92), (.85, 40, "full", .019, .96), (1., 44, "mid", .017, 1.), (1.12, 26, "thin", .015, 1.), (1.25, 12, "wisp", .015, 1.)):
        for i in range(n):
            th = 6.283 * (i + rng.uniform(-.4, .4)) / n; e = P3 + rng.normal(0, .010, 3) + [0, 0, rng.uniform(-.028, .030)]; e = np.array([ex + e[0], e[1], ez + e[2]]); c1 = base + ax * G.get("rise", .085) + [0, 0, .022]; c2 = np.array([base[0] - .062, base[1] + P3[1] * .45, (base[2] * .5 + e[2] * .5) + .02]); ph = th * .25 + rng.normal(0, .3); path, out = [], []; A_ = G.get("wave", .016) * rng.uniform(.6, 1.3)
            for t in np.linspace(0, 1, 26):
                q = (1 - t) ** 3 * base + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t * t * c2 + t ** 3 * e; dq = 3 * (1 - t) ** 2 * (c1 - base) + 6 * (1 - t) * t * (c2 - c1) + 3 * t * t * (e - c2); dq /= np.linalg.norm(dq); u_ = np.cross(dq, e1); u_ /= np.linalg.norm(u_) + 1e-9; v_ = np.cross(dq, u_); ro = off * G.get("fat", 1.) * (.011 + .028 * math.sin(math.pi * min(1, t * .92 + .04)) ** .8 * (1 - .35 * t)); o2 = v_ * math.cos(th) + u_ * math.sin(th); ww = 6.283 * t * 2.3 + ph; q = q + o2 * ro + v_ * A_ * step(.2, .7, t) * math.sin(ww) + u_ * A_ * .5 * step(.2, .7, t) * math.cos(ww); path.append(q); out.append(o2)
            path = settle_path(path, .004 + .006 * off, 9); card(path, out, w * rng.uniform(.85, 1.15), kind, occ, tip=.5, bulge=.14, ball=0., cut=.04, fin=.03)
    for s_ in (-1, 1):   # 관자놀이에서 흘러내린 옆머리. 가닥이 따로 놀면 살에 긁힌 줄로 보여 두 다발로 모으고, 뿌리는 빗어 올린 머리 속에 묻는다
        for az0, e1, a1_, bw0, m in ((46, -50, 60, .020, 15), (61, -34, 74, .013, 9)):
            az0 += rng.uniform(-4, 4); e1 += rng.uniform(-7, 7); wv = rng.uniform(0, 6)
            for i in range(m):
                az = s_ * (az0 + rng.normal(0, 3.4)); r0 = u3(az, hair_el(az) + 9); d1 = u3(s_ * (a1_ + rng.normal(0, 4.5)), e1 + rng.uniform(-10, 22)); rm = u3(s_ * (az0 * .8 + 10 + rng.normal(0, 1.5)), hair_el(az) * .35 + rng.normal(0, 2)); path, out = [], []; bw = bw0 * rng.uniform(.75, 1.2)
                for t in np.linspace(0, 1, 20): d = sl(sl(r0, rm, t), sl(rm, d1, t), t); d = d + np.array([-d[1], d[0], 0]) * .035 * math.sin(5.5 * t + wv) * step(.3, .8, t); d /= np.linalg.norm(d); path.append(ctr + d * (rad(d) + .0045 + bw * math.sin(math.pi * t) * .7 + .003 * t)); out.append(d)
                card(path, out, rng.uniform(.0035, .0065), ("mid", "thin", "wisp")[i % 3], 1., tip=.35, root=.02, fin=.03)
    baby(1100, lambda az: dT, 104, -7, 8, .46, (.0035, .008), .0045)
    baby(1300, lambda az: dT, 180, -9, 6, .40, (.003, .008), .004, skip=62)   # 귀 둘레와 목덜미의 잔머리
next(f for n, f in (("long", long), ("pony", pony), ("bob", bob)) if n in C)()
P, U, N_, K_ = map(np.array, (P, U, N_, K_)); say("점", len(P), "면", len(F) * 2)
me = bpy.data.meshes.new("cards"); me.from_pydata(P.tolist(), [], F); me.polygons.foreach_set("use_smooth", [True] * len(F)); l = me.uv_layers.new(name="UV"); ix = np.empty(len(me.loops), "i4"); me.loops.foreach_get("vertex_index", ix); l.data.foreach_set("uv", U[ix].astype("f4").ravel()); a_ = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER"); a_.data.foreach_set("color", K_[ix].astype("f4").ravel()); me.normals_split_custom_set(N_[ix].tolist()); lm = bpy.data.materials.new("HairCard"); me.materials.append(lm)
order = []
for kind, (rig, M) in sets.items():
    scalp(M["Mesh_Head"], rig); neck(M); w = bpy.data.objects.new("wig", me.copy()); bpy.context.scene.collection.objects.link(w); wt = step(*H_.get("fall", [ez - .22, ez - .10]), P[:, 2]); g1, g2 = w.vertex_groups.new(name="Head"), w.vertex_groups.new(name="UpperChest"); [(wt[i] > .004 and g1.add([i], float(wt[i]), "REPLACE"), wt[i] < .996 and g2.add([i], float(1 - wt[i]), "REPLACE")) for i in range(len(P))]; w.parent = rig; w.matrix_parent_inverse = rig.matrix_world.inverted(); w.modifiers.new("a", "ARMATURE").object = rig; M["Mesh_Hair"] = w; order.append((kind, rig, M))
for kind, rig, M in order:
    for i, o in enumerate(list(bpy.data.objects)): o.name = f"x_{i}"
    rig.name = who
    for n, o in M.items(): o.name = n; [setattr(mm, "name", mm.name.split(".")[0]) for mm in o.data.materials]
    only(rig, *M.values()); bpy.ops.export_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", colors_type="LINEAR", use_armature_deform_only=False); say("내보냄", kind, [(n, len(o.data.polygons)) for n, o in M.items()])
