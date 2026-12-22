"""긴 몸·촉수·막 날개 생물의 보조 함수(creature_burrower / skyray / lurker가 같이 쓴다). creature_kit 위에 얹는다."""
from creature_kit import *
import creature_kit as K

def rq(M):
    """회전 행렬 → (끄덕임, 돌리기, 기울기)도. Rq의 반대."""
    return (math.degrees(math.asin(max(-1, min(1, M[2][0])))), math.degrees(math.atan2(M[1][0], M[0][0])), math.degrees(math.atan2(M[2][1], M[2][2])))
def turn(axis, deg): return Matrix.Rotation(rad(deg), 3, V(axis).normalized())
def keyed(name, length, keys, conv, loop=False, over=None, **kw):
    """clip()과 같은 열쇠 보간이지만, 값을 그대로 쓰지 않고 conv(값들, 초)로 자세를 만든다. over(초, 자세) = 덧씌울 잔떨림."""
    ch = {}
    for t, p in keys: [ch.setdefault(k, []).append((t, tuple(np.atleast_1d(np.asarray(v, float))))) for k, v in p.items()]
    F_ = {}
    for k, L in ch.items():
        if L[0][0] > 0: L.insert(0, (0., L[-1][1] if loop else L[0][1]))
        if loop and L[-1][0] < length: L.append((length, L[0][1]))
        F_[k] = ([a for a, _ in L], [b for _, b in L])
    raw = lambda t: {k: pchip(T, Y, np.array([t % length if loop else min(max(t, 0), length)]), loop)[0] for k, (T, Y) in F_.items()}      # 촉수처럼 마디마다 늦게 볼 때
    memo = {}
    def fn(t):
        t = round(t, 4)
        if t not in memo:
            v = raw(t); v['raw'] = raw; p = conv(v, t); memo[t] = {**p, **(over(t, p) if over else {})}
        return dict(memo[t])
    bake_clip(name, length, fn, loop, **kw)
class Path:
    """점들을 지나는 길. at(s) = 길이 s에서의 자리."""
    def __init__(s, pts, n=24): s.C = spline(pts, [0] * len(pts), n)[0]; s.S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s.C, axis=0), axis=1))])
    def at(s, q): return np.array([np.interp(q, s.S, s.C[:, i]) for i in range(3)])
    def near(s, p): return float(s.S[np.linalg.norm(s.C - np.asarray(p), axis=1).argmin()])
def pitchyaw(d): d = d / max(np.linalg.norm(d), 1e-9); return math.degrees(math.asin(max(-1, min(1, d[2])))), math.degrees(math.atan2(d[1], d[0]))
def blade(c, u, n, L, W, t, bone, mat="horn", curl=0., cup=0., shape=None, chip=0., nu=6, nv=6, sym=False, rnd=None, keel=0.):
    """삽날: 뿌리 c에서 u 쪽으로 L만큼 뻗은 넓은 각질판. n = 바깥 면, curl = 끝이 n 반대로 휘는 높이, cup = 양옆이 휘는 높이, chip = 끝이 깨진 정도, keel = 가운데 등성이."""
    c, u = V(c), V(u).normalized(); n = V(n); n = (n - u * n.dot(u)).normalized(); v = n.cross(u); shape = shape or (lambda a: (.55 + .45 * math.sin(math.pi * min(1, a * 1.25) * .5)) * max(.05, 1 - max(0, a - .55) ** 2 / .2025 * .75) ** .5); r = random.Random(rnd or 1); cut = [1 - chip * r.random() for _ in range(nv + 1)]; O, I_, A = [], [], []
    for i in range(nu + 1):
        for j in range(nv + 1):
            b = -1 + 2 * j / nv; a = i / nu * (1 - (1 - cut[j]) * (i / nu) ** 2); w = shape(a); e = (1 - .8 * abs(b) ** 3) * (1 - .8 * a ** 3); q = c + u * (a * L) + v * (b * w * W / 2) - n * (curl * a * a + cup * b * b * w); O.append(q + n * (t * e * .6 + keel * max(0, 1 - 2.5 * abs(b)) * (1 - a))); I_.append(q - n * t * e * .4); A.append(min(1., max(a ** 3, abs(b) ** 5)))
    k = len(O); g = lambda i, j: i * (nv + 1) + j; F = [q for i in range(nu) for j in range(nv) for q in ((g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)), (k + g(i, j + 1), k + g(i + 1, j + 1), k + g(i + 1, j), k + g(i, j)))]
    rim = [g(i, 0) for i in range(nu)] + [g(nu, j) for j in range(nv)] + [g(i, nv) for i in range(nu, 0, -1)] + [g(0, j) for j in range(nv, 0, -1)]; F += [(a, k + a, k + b, b) for a, b in zip(rim, rim[1:] + rim[:1])]
    o = K._part(obj("plate", O + I_, F, mat, {"t": A * 2}), bone)
    if sym: blade(my(c), my(u), my(n), L, W, t, flip(bone), mat, curl, cup, shape, chip, nu, nv, False, (rnd or 1) + 50, keel)
    return o
def args(): a = sys.argv[sys.argv.index("--") + 1:]; return a, a[0], a[1], int(a[2]) if len(a) > 2 and a[2].isdigit() else 4096
def shots(L, z=0, ground=(150, 115, 80)):
    """동작의 큰 그림들: (동작, 프레임, 가운데, 방향, 거리)."""
    for n, f, at, d, dist in L: play(n, f); gpu(48); stage([bpy.data.objects["Mesh"]], human=False, ground=ground, z=z); shot(f"act_{n}", at, d, dist, (1400, 900))
def sheet(ribs, W, nu=10, nv=5, sag=.15, bulge=0., up=(0, 0, 1), mat="membrane", a0=0.):
    """한 겹 막(Unity가 양면으로 그린다). ribs = [[점들]…], W = 갈비마다 [(뼈, 어디까지 0~1)…]. bulge = 가운데가 up으로 부푸는 높이(m), sag = 가장자리가 파이는 비율."""
    C = [spline(r, [0] * len(r), 8)[0] for r in ribs]; S = [np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]) for c in C]; at = lambda i, a: np.array([np.interp(a * S[i][-1], S[i], C[i][:, k]) for k in range(3)]); up = np.asarray(up, float); m = len(ribs)
    def wt(i, a):
        R, lo = {}, 0.
        for j, (b, hi) in enumerate(W[i]): R[b] = R.get(b, 0) + (1 if j == 0 else float(sm(lo - .07, lo + .07, a))) * (1 if j == len(W[i]) - 1 else float(sm(hi + .07, hi - .07, a))); lo = hi
        t = sum(R.values()); return {b: x / t for b, x in R.items()}
    P, A, X = [], [], []
    for i in range(m - 1):
        for j in range(nv + (i == m - 2)):
            f = j / nv; q = 4 * f * (1 - f)
            for k in range(nu + 1):
                a = a0 + (1 - a0) * k / nu; a *= 1 - sag * q * a; P.append(at(i, a) * (1 - f) + at(i + 1, a) * f + up * bulge * q * math.sin(math.pi * min(1, a * .8 + .1))); A.append(k / nu); w0, w1 = wt(i, a), wt(i + 1, a); X.append({b: w0.get(b, 0) * (1 - f) + w1.get(b, 0) * f for b in {*w0, *w1}})
    g = lambda c, k: c * (nu + 1) + k; F = [(g(c, k), g(c + 1, k), g(c + 1, k + 1), g(c, k + 1)) for c in range(len(P) // (nu + 1) - 1) for k in range(nu)]; o = obj("membrane", P, F, mat, {"t": A})
    N = getN(o.data)
    if float((N @ up.astype(F32)).sum()) < 0: o.data.flip_normals()
    a = o.data.attributes.new("memb", "BOOLEAN", "FACE"); a.data.foreach_set("value", [True] * len(F)); return K._part(o, None, {b: np.array([x.get(b, 0) for x in X]) for b in {b for x in X for b in x}})
def split_membrane():
    """load() 뒤에 부른다: 막 면에 'membrane' 재질을 따로 준다(텍스처와 UV는 같다)."""
    o = bpy.data.objects["Mesh"]; a = o.data.attributes.get("memb")
    if not a: return
    v = np.empty(len(o.data.polygons), bool); a.data.foreach_get("value", v); m = o.data.materials[0].copy(); m.name = "membrane"; o.data.materials.append(m); i = np.empty(len(v), np.int32); o.data.polygons.foreach_get("material_index", i); i[v] = len(o.data.materials) - 1; o.data.polygons.foreach_set("material_index", i); o.data.attributes.remove(a); o.data.update(); log("막 면", int(v.sum()), [m.name for m in o.data.materials])
def preview(HI, body, n, dense=(), soft=.22):
    """굽지 않고 무게와 동작부터 본다: 저해상도 + 단색 재질을 {OUT}/prev/에 저장하고 그 폴더를 돌려준다. 뒤이어 animate()를 'film'으로 부른다."""
    d = f"{K.OUT}/prev"; os.makedirs(d, exist_ok=True); col = dict(body=(120, 100, 82), tooth=(200, 180, 140), claw=(60, 50, 42), horn=(90, 72, 56), shell=(84, 64, 48), beak=(110, 84, 58), stem=(90, 90, 60), membrane=(150, 90, 70), membrane_leaf=(70, 96, 48), eye=(12, 10, 10), EmitEye=(255, 170, 60)); LOW = lowpoly(HI, n, dense); weights(LOW, body, soft)
    for o in list(bpy.data.objects):
        if o.name.startswith("st_") or o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
    bpy.data.objects.remove(HI)
    for m in bpy.data.materials: m.use_nodes = True; m.node_tree.nodes.clear(); s = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled"); s.inputs["Base Color"].default_value = (*lin(col.get(m.name, (120, 110, 100))), 1); s.inputs["Roughness"].default_value = .6; m.node_tree.links.new(s.outputs[0], m.node_tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    log("삼각형", len(tris(LOW.data)), "+ 조각", {m: sum(len(tris(o.data)) for o in PARTS if o.data.materials[0].name == m) for m in {o.data.materials[0].name for o in PARTS}}); pick([LOW] + PARTS); bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = "Mesh"; S = bpy.context.scene; S["bones"] = json.dumps({k: (p, list(a), list(b)) for k, (p, a, b) in BONES.items()}); bpy.ops.wm.save_as_mainfile(filepath=f"{d}/{K.NAME}_low.blend"); return d
def carve(body, relief, masks, src, h2):
    """고해상도 살을 빚고 조각한다. 결과를 {이름}_hi.blend에 남기고, 살 코드가 그대로면 다음부터 불러 쓴다(메모리와 시간을 아낀다).
    src = 스크립트 경로, h2 = 갑각을 얹을 때만 쓰는 성긴 살의 칸. (HI, 성긴 살의 BVH)를 돌려준다."""
    import hashlib, gc, creature_kit; bpy.context.preferences.edit.use_global_undo = False; t = open(src, encoding="utf8").read(); t = t[t.index("\nstart("):t.index("# ---------- 단단한 조각")]; key = hashlib.md5((t + str(body.h)).encode()).hexdigest(); f = f"{K.OUT}/{K.NAME}_hi.blend"; HI = None
    c = body.mesh(h2, "Coarse"); tree = bvh(c); m = c.data; bpy.data.objects.remove(c); bpy.data.meshes.remove(m)
    if os.path.exists(f) and os.path.exists(f + ".key") and open(f + ".key").read() == key:
        with bpy.data.libraries.load(f) as (a, b): b.objects = ["High"]
        HI = b.objects[0]; bpy.context.scene.collection.objects.link(HI); log("고해상도 다시 씀", len(HI.data.vertices))
        for i, q in enumerate(HI.data.materials):
            if q.name != "body" and "body" in bpy.data.materials: HI.data.materials[i] = bpy.data.materials["body"]
    else:
        HI = body.mesh()
        if relief: sculpt(HI, body, relief, masks); gc.collect(); bpy.data.libraries.write(f, {HI}, compress=True); open(f + ".key", "w").write(key); log("고해상도 저장")
    gc.collect(); return HI, tree
