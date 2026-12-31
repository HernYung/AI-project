"""얼굴 살 다듬기: 볼·이마·턱에 점처럼 파이거나 솟은 자국을 없애고, 목의 살색을 몸과 잇는다. 눈·눈썹·코·입과 전체 생김새는 그대로 둔다.
1) blender -b --python crew_clean.py -- 설정.json   (out 폴더의 <who>_{bare,tied}.fbx를 고쳐 다시 쓰고 <who>_clean.npz를 남긴다)
2) python crew_clean.py 설정.json                    (out 폴더의 <who>_head_{c,n}.png를 고친다)"""
import sys, json, numpy as np
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
try: import bpy
except ImportError: bpy = None
C = json.load(open(sys.argv[-1], encoding="utf-8")); who, OUT = C["who"], C["out"]; ex, ez = C["eye"]
def zone(X):
    """살만 1. 눈과 눈썹, 코, 입은 0."""
    y, z = np.abs(X[:, 1]), X[:, 2] - ez; e = lambda cy, cz, ry, rz: st(1, 1.3, np.hypot((y - cy) / ry, (z - cz) / rz)); front = st(ex - .055, ex - .035, X[:, 0])
    return 1 - front * (1 - e(.031, .008, .026, .022) * e(0, -.030, .021, .032) * e(0, -.067, .028, .012))
if bpy:
    from mathutils.kdtree import KDTree
    def world(o): a = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("co", a); M = np.array(o.matrix_world); return a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    for kind in ("tied", "bare"):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx"); O = {o.name.split(".")[0]: o for o in bpy.data.objects}; h = O["Mesh_Head"]; me = h.data; X = world(h).astype(float); nv = len(X)
        _, cls = np.unique(np.round(X, 5), axis=0, return_inverse=True); cls = cls.ravel(); nc = cls.max() + 1; P = np.zeros((nc, 3)); P[cls] = X   # 그림 이음매에서 갈라진 점을 한 점으로 본다
        ed = np.empty(len(me.edges) * 2, "i4"); me.edges.foreach_get("vertices", ed); E = np.unique(np.sort(cls[ed.reshape(-1, 2)], 1), axis=0); E = E[E[:, 0] != E[:, 1]]; deg = np.maximum(1, np.bincount(E.ravel(), minlength=nc))[:, None]
        lone = (np.bincount(E.ravel(), minlength=nc) == 0)[:, None]
        def mean(A): s = np.zeros_like(A); np.add.at(s, E[:, 0], A[E[:, 1]]); np.add.at(s, E[:, 1], A[E[:, 0]]); return np.where(lone, A, s / deg)
        me.calc_loop_triangles(); T = np.array([t.vertices[:] for t in me.loop_triangles]); TL = np.array([t.loops[:] for t in me.loop_triangles]); Tc = cls[T]; ec = np.sort(np.concatenate([Tc[:, [0, 1]], Tc[:, [1, 2]], Tc[:, [2, 0]]]), 1); u, n = np.unique(ec, axis=0, return_counts=True); rim = np.zeros(nc, bool); rim[u[n == 1].ravel()] = True
        w = zone(P) * ~rim; S = P.copy(); bz = st(ex - .05, ex - .035, P[:, 0]) * st(.013, .018, P[:, 2] - ez) * (1 - st(.045, .055, P[:, 2] - ez)) * ~rim   # 눈썹은 그림만 남기고 조각된 부스러기는 눕힌다
        for _ in range(8): S += .6 * (mean(S) - S) * bz[:, None]
        for _ in range(25): S += .5 * (mean(S) - S) * w[:, None]; S -= .52 * (mean(S) - S) * w[:, None]   # 부피를 지키며 고른다
        d = np.linalg.norm(S - P, axis=1); S = P + (S - P) * np.minimum(1, .0025 / np.maximum(d, 1e-9))[:, None]; d = np.minimum(d, .0025); print("INFO", kind, "옮긴 거리 mm 가운데/최대", round(float(np.median(d)) * 1e3, 3), round(float(d.max()) * 1e3, 2), flush=True)
        eyez = 1 - st(1, 1.15, np.hypot((np.abs(P[:, 1]) - .031) / .026, (P[:, 2] - ez) / .017)); eyez *= P[:, 0] > ex - .045   # 속눈썹: 눈 둘레에서 가시처럼 가늘어 둘레 면들이 서로 반대를 보는 곳. 원본은 살색이라 떠 보인다
        ff = np.cross(P[Tc[:, 1]] - P[Tc[:, 0]], P[Tc[:, 2]] - P[Tc[:, 0]]); fs, fa = np.zeros((nc, 3)), np.zeros(nc); [np.add.at(fs, Tc[:, k], ff) for k in range(3)]; [np.add.at(fa, Tc[:, k], np.linalg.norm(ff, axis=1)) for k in range(3)]; thin = 1 - np.linalg.norm(fs, axis=1) / (fa + 1e-12)
        lash = eyez * st(*C.get("lash_thin", [.22, .42]), thin) * np.where(P[:, 2] < ez - .002, .5, 1.)   # 아래 속눈썹은 옅게
        print("INFO 속눈썹 점", int((lash > .5).sum()), "/", int((eyez > .5).sum()))
        def norms(Q): f = np.cross(Q[Tc[:, 1]] - Q[Tc[:, 0]], Q[Tc[:, 2]] - Q[Tc[:, 0]]); N = np.zeros((nc, 3)); [np.add.at(N, Tc[:, k], f) for k in range(3)]; return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
        N = norms(S)
        for _ in range(4): N = N * .5 + mean(N) * .5
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        kq = KDTree(nc); [kq.insert(q, k_) for k_, q in enumerate(S)]; kq.balance(); face_ = np.flatnonzero((zone(P) > .9) & (P[:, 2] > ez - .10) & (P[:, 0] > ex - .11)); chip = 0
        for i in face_:   # 떨어진 조각이나 뒤집힌 면은 빛 방향이 엉뚱해 점으로 보인다. 둘레 살의 방향을 쓴다
            q_ = np.median([N[q[1]] for q in kq.find_n(S[i], 24)], 0); q_ /= np.linalg.norm(q_) + 1e-9
            if N[i] @ q_ < .9 or w[i] < .9: N[i] = q_; w[i] = 1.; chip += 1
        print("INFO 볼에서 빛 방향을 고친 점", chip)
        body = O["Mesh_Wear"]; mats = [m.name.split(".")[0] for m in body.data.materials]; BX = world(body); near = np.linalg.norm(BX - [0, 0, P[rim][:, 2].min()], axis=1) < .20; idx = np.flatnonzero(near); kd = KDTree(len(idx)); [kd.insert(BX[i], k) for k, i in enumerate(idx)]; kd.balance(); BN = np.array([body.data.vertices[i].normal[:] for i in idx]); rr = np.flatnonzero(rim); hit = [kd.find(P[i]) for i in rr]; ring = rr[[q[2] is not None and q[2] < .012 and P[i][2] < ez - .07 for i, q in zip(rr, hit)]]; print("INFO 목둘레 점", len(ring))
        kr = KDTree(len(ring)); [kr.insert(P[i], k) for k, i in enumerate(ring)]; kr.balance(); dr = np.array([kr.find(p)[2] for p in S]) if len(ring) else np.full(nc, 1.); wr = 1 - st(.001, .016, dr); bn = np.stack([np.mean([BN[q[1]] for q in kd.find_n(p, 6)], 0) if wr[i] > 0 else (0, 0, 0) for i, p in enumerate(S)])
        co = np.linalg.inv(np.array(h.matrix_world)); loc = S[cls] @ co[:3, :3].T + co[:3, 3]; me.vertices.foreach_set("co", loc.astype("f4").ravel()); vi = np.empty(len(me.loops), "i4"); me.loops.foreach_get("vertex_index", vi); cn = np.empty(len(vi) * 3, "f4"); me.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3); wl = w[cls[vi]][:, None]; cn = cn * (1 - wl) + N[cls[vi]] * wl; wl = wr[cls[vi]][:, None]; cn = cn * (1 - wl) + bn[cls[vi]] * wl; cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-9; me.update(); me.normals_split_custom_set(cn.tolist())
        if kind == "tied":
            uv = lambda o: (lambda a: (o.data.uv_layers[0].data.foreach_get("uv", a), a.reshape(-1, 2))[1])(np.empty(len(o.data.loops) * 2, "f4")); U = uv(h); BU = uv(body); sk = mats.index("TiedSkin"); cen = [(np.mean([BX[v] for v in p.vertices], 0), BU[p.loop_indices[0]]) for p in body.data.polygons if p.material_index == sk and near[p.vertices[0]]]; bc = np.array([c for c, _ in cen]); bu = np.array([c for _, c in cen]); dd = np.array([np.linalg.norm(P[ring] - c, axis=1).min() for c in bc]); ok = dd < .022
            hv = np.flatnonzero((dr[cls[vi]] < .012)); np.savez(f"{OUT}/{who}_clean.npz", tc=Tc, pos=S, edge=E, wv=w, lash=lash, tri=U[TL], w=w[Tc].min(1), ring=(1 - st(.002, .034, dr))[Tc].mean(1), head=U[hv], body=bu[ok]); print("INFO 몸 살 자리", int(ok.sum()))
        M = {k: o for k, o in O.items()}; bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.fbx(filepath=f"{OUT}/{who}_{kind}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", colors_type="LINEAR", use_armature_deform_only=False)
else:
    from PIL import Image, ImageDraw, ImageFilter
    from scipy import ndimage as nd
    Z = np.load(f"{OUT}/{who}_clean.npz"); c = np.asarray(Image.open(f"{OUT}/{who}_head_c.png").convert("RGB")).astype("f4") / 255; n = np.asarray(Image.open(f"{OUT}/{who}_head_n.png").convert("RGB")).astype("f4") / 127.5 - 1; H = c.shape[0]; k = H // 2048
    def draw(val):
        im = Image.new("L", (H, H)); d = ImageDraw.Draw(im); q = Z["tri"] * [H, -H] + [0, H]
        for t, v in zip(q, val): d.polygon([tuple(p) for p in t], fill=int(v * 255 + .5))
        return np.asarray(im).astype("f4") / 255
    w = draw(Z["w"]); cov = draw(np.ones(len(Z["w"]))) > 0; inner = nd.gaussian_filter(nd.minimum_filter(w, 5 * k), 3 * k)[..., None]; g = lambda A, s: np.stack([nd.gaussian_filter(A[..., i] * cov, s) for i in range(3)], -1) / (nd.gaussian_filter(cov.astype("f4"), s)[..., None] + 1e-4)
    small = np.asarray(Image.fromarray((c * 255).astype("u1")).resize((1024, 1024), Image.BOX)); med = np.stack([nd.median_filter(small[..., i], 17) for i in range(3)], -1); med = np.asarray(Image.fromarray(med).resize((H, H), Image.BICUBIC)).astype("f4") / 255
    lum = (c - med) @ np.array([.3, .59, .11], "f4"); spot = (np.abs(lum) > .028) | (np.abs(c - med).max(-1) > .05); spot = nd.gaussian_filter(nd.maximum_filter(spot.astype("f4"), 5 * k), 1.5 * k)[..., None].clip(0, 1); out = c * (1 - inner * spot) + med * inner * spot
    px = lambda A, uv: A[np.clip(((1 - uv[:, 1]) * A.shape[0]).astype(int), 0, A.shape[0] - 1), np.clip((uv[:, 0] * A.shape[1]).astype(int), 0, A.shape[1] - 1)]
    if len(Z["body"]) and len(Z["head"]):
        a, b = np.median(px(np.asarray(Image.open(f"{OUT}/{who}_skin2_c.png").convert("RGB")) / 255., Z["body"]), 0), np.median(px(out, Z["head"]), 0); gain = np.clip(b * 0 + a / b, .75, 1.35); rg = nd.gaussian_filter(draw(Z["ring"]), 2 * k)[..., None]; out = out * (1 + (gain - 1) * rg); print("목 살색 몸/머리", a.round(3), b.round(3))
    # 그림 조각이 만나는 자리의 살색 단차를 면을 따라 고르게 편다
    Tc, E, wv, uv = Z["tc"], Z["edge"], Z["wv"], Z["tri"]; nc = len(wv); so = np.stack([nd.uniform_filter(out[..., i], 3 * k) for i in range(3)], -1); mid = uv.mean(1, keepdims=True); cc = px(so, (uv * .8 + mid * .2).reshape(-1, 2)); VC = np.stack([np.bincount(Tc.ravel(), cc[:, i], nc) for i in range(3)], 1) / np.maximum(1, np.bincount(Tc.ravel(), minlength=nc))[:, None]
    sk = np.median(VC[wv > .99], 0); ok = ((np.abs(VC / (VC.sum(1, keepdims=True) + 1e-6) - sk / sk.sum()).max(1) < .045) & (VC.sum(1) > sk.sum() * .80) & (wv > .5)).astype(float)
    from scipy import sparse as sp
    G = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (nc, nc)).tocsr() + sp.eye(nc) * 4; W_ = sp.diags(1 / np.asarray(G.sum(1)).ravel()) @ G
    def soft(A, it):
        a_, b_ = A * ok[:, None], ok[:, None].copy()
        for _ in range(it): a_, b_ = W_ @ a_, W_ @ b_
        return np.where(b_ > 1e-6, a_ / np.maximum(b_, 1e-6), A)
    dl = (soft(VC, 700) - soft(VC, 5)) * ok[:, None]; dl[~np.isfinite(dl).all(1)] = 0; dl = dl.clip(-.06, .06); fd = np.minimum(wv, ok)
    for _ in range(30): fd = np.minimum(fd, W_ @ fd)
    dl = dl * fd[:, None]; print("단차 값 가운데", np.median(dl[fd > .5], 0).round(3), "90%", np.percentile(np.abs(dl[fd > .5]), 90).round(3)); Q = uv * [H, -H] + [0, H] - .5
    def paint(V_, base, low):   # 점마다의 값을 그림 위 세모마다 고르게 칠한다
        A = np.full((H, H, V_.shape[1]), base, "f4")
        for t, q in zip(Tc, Q):
            d_ = V_[t]
            if np.abs(d_ - base).max() < low: continue
            x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, H); X_, Y_ = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); (ax, ay), (bx, by), (cx, cy) = q; D = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(D) < 1e-6 or not X_.size: continue
            a_ = ((by - cy) * (X_ - cx) + (cx - bx) * (Y_ - cy)) / D; b_ = ((cy - ay) * (X_ - cx) + (ax - cx) * (Y_ - cy)) / D; g_ = 1 - a_ - b_; tol = -1.2 * max(abs(bx - cx) + abs(by - cy), abs(ax - cx) + abs(ay - cy), abs(ax - bx) + abs(ay - by)) / abs(D); M = (a_ > tol) & (b_ > tol) & (g_ > tol) & (((a_ > -.02) & (b_ > -.02) & (g_ > -.02)) | ~cov[y0:y1, x0:x1]); w3 = np.stack([a_[M], b_[M], g_[M]], 1).clip(0, 1); A[y0:y1, x0:x1][M] = w3 / w3.sum(1, keepdims=True) @ d_
        return A
    add = paint(dl, 0., .002)
    base = paint(np.nan_to_num(soft(VC, 4)), 0., .001); res = np.abs(out - base).max(-1) * (base.max(-1) > .1); mk = nd.gaussian_filter(nd.maximum_filter((res > .018).astype("f4"), 5 * k), 1.5 * k)[..., None].clip(0, 1) * inner; out = out * (1 - mk) + base * mk; print("단차를 새로 칠한 넓이 %", round(float(mk.mean()) * 100, 2))   # 그림 조각이 만나는 날카로운 단차와 점은 둘레 색으로 새로 칠한다
    p_ = Z["pos"]; ay, dz = np.abs(p_[:, 1]), p_[:, 2] - ez; fr = st(ex - .055, ex - .035, p_[:, 0]); rz = fr * np.maximum(st(.047, .051, ay) * (1 - st(.070, .078, ay)) * (1 - st(.018, .024, np.abs(dz))), st(.027, .030, ay) * (1 - st(.045, .052, ay)) * (1 - st(.014, .020, np.abs(dz + .070)))); rm = paint(rz[:, None].astype("f4"), 0., .02); cl = paint(np.nan_to_num(soft(VC, 260)), 0., .001); lt = st(.62, .80, out.sum(-1, keepdims=True) / np.maximum(1e-3, cl.sum(-1, keepdims=True))); rm = nd.gaussian_filter(rm[..., 0], 2 * k)[..., None] * nd.gaussian_filter(nd.minimum_filter(lt[..., 0], 3 * k), 1.5 * k)[..., None] * st(.82, .92, cl.sum(-1, keepdims=True) / sk.sum()); out = out * (1 - rm) + cl * rm; print("눈꼬리와 입꼬리 옆 얼룩을 고른 넓이 %", round(float(rm.mean()) * 100, 2))   # 눈꼬리 선처럼 어두운 것은 남긴다
    nr = paint(np.nan_to_num(soft(VC, 40)), 0., .001); jj = nd.distance_transform_edt(nr.sum(-1) < .1, return_distances=False, return_indices=True); nr = nr[jj[0], jj[1]]; w2 = np.where(cov, w, 1.); w2 = nd.gaussian_filter(nd.minimum_filter(w2, 5 * k), 2 * k); ed_ = nd.distance_transform_edt(np.pad(cov, 1))[1:-1, 1:-1]; sm = w2 * (1 - st(9 * k, 16 * k, ed_)) * cov * nd.gaussian_filter(paint((1 - st(-.004, .006, dz))[:, None].astype("f4"), 0., .0005)[..., 0], k); dk = st(.55, .72, out.sum(-1) / np.maximum(1e-3, nr.sum(-1))) * st(.82, .92, nr.sum(-1) / sk.sum()); sm = (sm * nd.gaussian_filter(nd.minimum_filter(np.where(cov, dk, 1.), 3 * k), 1.5 * k))[..., None]; out = out * (1 - sm) + nr * sm; print("이음매 옆을 둘레 색으로 고른 넓이 %", round(float(sm.mean()) * 100, 2))   # 위의 고침은 그림 조각 가장자리를 건너뛰어 그 띠에만 얼룩이 남는다. 눈높이 위는 머리카락 색이 이마로 번지므로 하지 않는다
    lash = paint(Z["lash"][:, None].astype("f4"), 0., .02); out = out + add; dark = np.array(C.get("lash", [.16, .11, .09])); out = out * (1 - lash) + np.minimum(out, dark) * lash; print("살색 단차 고침, 가장 큰 값", round(float(np.abs(add).max()), 3), "살로 본 점", int(ok.sum()), "/", nc)
    m = g(n, 9 * k); m /= np.linalg.norm(m, axis=-1, keepdims=True) + 1e-6; iw2 = w2[..., None]; n = n * (1 - .9 * iw2) + m * .9 * iw2; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    # 게임의 피부는 노멀을 흐린 밉으로도 읽는다. 조각 경계 둘레는 평평하게, 조각 바깥은 가장 가까운 안쪽 값으로 채워 경계가 빛에서 선으로 보이지 않게 한다
    lo_, hi_ = np.full((nc, 2), 9.), np.full((nc, 2), -9.); np.minimum.at(lo_, Tc.ravel(), uv.reshape(-1, 2)); np.maximum.at(hi_, Tc.ravel(), uv.reshape(-1, 2)); sv = (hi_ - lo_).max(1) > .002; im = Image.new("L", (H, H)); d = ImageDraw.Draw(im)
    for t, q in zip(Tc, uv * [H, -H] + [0, H]):
        for a_, b_ in ((0, 1), (1, 2), (2, 0)):
            if sv[t[a_]] and sv[t[b_]]: d.line([tuple(q[a_]), tuple(q[b_])], fill=255, width=2)
    ds = nd.distance_transform_edt(np.asarray(im) == 0); fl = (1 - np.clip((ds - 10 * k) / (16 * k), 0, 1))[..., None] * iw2; n = n * (1 - fl) + np.array([0, 0, 1], "f4") * fl; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6; ii = nd.distance_transform_edt(~cov, return_distances=False, return_indices=True); n = n[ii[0], ii[1]]; out = out[ii[0], ii[1]]; print("경계 둘레를 고른 넓이 %", round(float(fl.mean()) * 100, 2))
    Image.fromarray((out.clip(0, 1) * 255 + .5).astype("u1")).save(f"{OUT}/{who}_head_c.png"); Image.fromarray(((n * .5 + .5).clip(0, 1) * 255 + .5).astype("u1")).save(f"{OUT}/{who}_head_n.png"); print(who, "점 자국 넓이 %", round(float((spot * inner).mean()) * 100, 2))
    rp = f"{OUT}/{who}_head_r.png"; ri = Image.open(rp); ra = np.asarray(ri).astype("f4"); ra = ra[..., None] if ra.ndim == 2 else ra; iw = np.asarray(Image.fromarray((inner[..., 0] * 255).astype("u1")).resize(ri.size, Image.BILINEAR)).astype("f4")[..., None] / 255   # 윤기 그림도 살에서는 한 값으로 고른다. 그림 조각 경계가 빛에서 선으로 보인다
    md = np.median(ra[iw[..., 0] > .9], 0); ra = ra * (1 - iw) + md * iw; Image.fromarray((ra.squeeze() + .5).clip(0, 255).astype("u1"), ri.mode).save(rp); print("윤기 그림 가운데 값", md)
