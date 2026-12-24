"""worksuit_build.py가 만든 강화복 조각(p_*.npz)에 재질을 입히고 그림을 그린다. 새로 굽지 않는 확인용이다.
사용: blender -b --python worksuit_render.py -- 작업폴더 [부위,...] [그림,...] [표본=64] [크기 비율=1]
그림: front q side back backq close helm hand clay scale leg(함선 다리 옆). 끝난 뒤 90초 동안 {폴더}/next.txt(같은 인자 한 줄)를 기다려 이어서 그린다(모두 8분 안)."""
import bpy, sys, os, math, time, json, traceback, numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
TEX = "C:/코딩/게임개발/_참고자료/downloads/surface"; T0 = time.time(); rad = math.radians
def log(*a): print("G", f"{time.time() - T0:4.0f}s", *a, flush=True)
lin = lambda c: tuple(((x / 255) / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4) for x in c); rgb = lambda *c: (*lin(c), 1)
class N:
    """짧게 쓰는 노드 잇기."""
    def __init__(s, m): m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear(); s.o = s.t.nodes.new("ShaderNodeOutputMaterial")
    def __call__(s, kind, out=0, **k):
        n = s.t.nodes.new("ShaderNode" + kind)
        for q, v in k.items():
            if q.startswith("i_"): i = n.inputs[int(q[2:])]; s.t.links.new(v, i) if hasattr(v, "node") else setattr(i, "default_value", v)
            else: setattr(n, q, v)
        return n.outputs[out]
    def f(s, op, a, b=0., clamp=False): return s("Math", operation=op, use_clamp=clamp, i_0=a, i_1=b)
    def add(s, *a): return a[0] if len(a) == 1 else s.f("ADD", a[0], s.add(*a[1:]))
    def mul(s, *a): return a[0] if len(a) == 1 else s.f("MULTIPLY", a[0], s.mul(*a[1:]))
    def mix(s, f, a, b, t="MIX"): return s("Mix", 2, data_type="RGBA", blend_type=t, i_0=f, i_6=a, i_7=b)
    def step(s, v, a, b, c=0., d=1.): return s("MapRange", interpolation_type="SMOOTHSTEP", i_0=v, i_1=min(a, b), i_2=max(a, b), i_3=c if a < b else d, i_4=d if a < b else c)
    def at(s, k): return s("Attribute", 2, attribute_name=k)
    def noise(s, sc, det=5, st=None, dist=0., rough=.6, w=0.): p = s.pos if st is None else s("Mapping", i_0=s.pos, i_3=st); return s("TexNoise", noise_dimensions="4D", i_0=p, i_1=w, i_2=sc, i_3=det, i_4=rough, i_8=dist)
    def img(s, n, kind, tile, shift=None):
        v = s("VectorMath", operation="SCALE", i_0=s.pos, i_3=1 / tile); v = v if shift is None else s("VectorMath", operation="ADD", i_0=v, i_1=s("CombineXYZ", i_0=shift, i_1=shift, i_2=shift)); i = bpy.data.images.load(f"{TEX}/{n}/{n}_2K-JPG_{kind}.jpg", check_existing=True); i.colorspace_settings.name = "Non-Color"; return s("TexImage", image=i, projection="BOX", projection_blend=.2, i_0=v)
    def bsdf(s, **k):
        b = s.t.nodes.new("ShaderNodeBsdfPrincipled")
        for q, v in k.items(): i = b.inputs[q.replace("_", " ")]; s.t.links.new(v, i) if hasattr(v, "node") else setattr(i, "default_value", v)
        s.t.links.new(b.outputs[0], s.o.inputs[0]); return b
PAINT = dict(white=(158, 156, 144), paint=(101, 102, 91), paint2=(63, 61, 55), patch=(92, 86, 71)); METAL = dict(dark=((46, 45, 42), .46), steel=((112, 108, 100), .38), weld=((88, 87, 78), .58), chrome=((190, 188, 182), .13), inner=((36, 35, 33), .6), copper=((150, 92, 58), .35)); SOFT = dict(rubber=((26, 26, 25), .62), hose=((24, 24, 23), .50), black=((9, 9, 9), .6), pad=((58, 52, 44), .85), cloth=((74, 68, 52), .92), strap=((44, 40, 34), .88), quilt=((50, 47, 39), .90), glassy=((26, 34, 38), .06), glove=((34, 32, 30), .74), wire=((112, 52, 24), .5), orange=((176, 82, 24), .5), cap=((52, 50, 46), .95)); GLOW = dict(lamp=((255, 238, 206), 14), lampw=((255, 238, 214), 6), cyan=((140, 216, 255), 7), screen=((38, 104, 118), .55))
def common(n):
    n.pos = n("NewGeometry"); n.nz = n("SeparateXYZ", 2, i_0=n("NewGeometry", 1)); n.z = n("SeparateXYZ", 2, i_0=n.pos); n.C = n.at("conv"); n.tone = n.at("tone"); n.ao = n("AmbientOcclusion", 1, samples=8, only_local=True, i_1=.05); n.cav = n.f("MAXIMUM", n.step(n.C, -.03, -.17), n.step(n.ao, .80, .25))
def dust(n, col, k=.42):
    d = n.mul(n.add(n.mul(n.step(n.nz, .35, .95), .50), n.step(n.z, .8, 0., 0, .30)), n.step(n.noise(9, 6), .36, .66), k); return n.mix(d, col, rgb(150, 126, 96)), d
def paint(m, c):
    """두꺼운 도장: 모서리와 부딪힌 곳이 벗겨져 바탕칠과 맨쇠가 보인다."""
    n = N(m); common(n); big, mid, fine, tiny = n.noise(3.2, 3), n.noise(17, 6), n.noise(75, 6), n.noise(330, 3); sh = n.mul(n.tone, 5.); edge = n.mul(n.step(n.C, .08, .30), n.step(n.noise(5.5, 3, w=3.), .40, .60, .25, 1.))
    sx = n("SeparateXYZ", 0, i_0=n.pos); ay = n("Math", operation="ABSOLUTE", i_0=n("SeparateXYZ", 1, i_0=n.pos)); box = lambda v, a, b, e=.03: n.mul(n.step(v, a - e, a + e), n.step(v, b + e, b - e))      # 손이 닿고 부딪히는 곳: 손, 팔꿈치, 무릎, 발끝
    hot = n.f("MAXIMUM", n.f("MAXIMUM", n.mul(box(n.z, .74, 1.14), n.step(ay, .41, .45)), n.mul(box(n.z, 1.36, 1.56), n.step(ay, .50, .56))), n.f("MAXIMUM", n.mul(box(n.z, .54, .82), n.step(sx, .13, .19)), n.f("MAXIMUM", n.mul(n.step(n.z, .14, .08), n.step(sx, .18, .25)), n.mul(box(n.z, 1.62, 1.99), n.step(ay, .32, .38)))))
    pa = n("CombineXYZ", i_0=sx, i_1=ay, i_2=n.z); near = lambda c, a: n.step(n("VectorMath", 1, operation="DISTANCE", i_0=pa, i_1=c), a * 1.5, a * .6)
    grs = n.f("MAXIMUM", n.f("MAXIMUM", near((-.02, .40, 1.785), .13), near((-.04, .52, 1.463), .085)), n.f("MAXIMUM", near((.05, .24, .69), .10), near((0., .26, .205), .075))); grs = n.mul(grs, n.step(n.add(n.mul(n.noise(12, 6, w=41.), .7), n.mul(n.cav, .35)), .36, .62))
    fade = n.mul(n.step(n.noise(1.7, 5, w=21., dist=.4), .44, .64), n.step(n.nz, -.2, .7, .35, 1.)); worn = n.mul(n.step(n.noise(2.6, 6, w=33.), .55, .70), n.step(fine, .30, .58)); oil = n.mul(n.step(n.noise(1, 5, (30, 30, 3.2), .3, w=5.), .50, .66), n.step(n.ao, .98, .70), n.step(n.noise(2.2, 3, w=9.), .44, .56)); mud = n.step(n.add(n.mul(n.step(n.z, .66, .0), .34), n.mul(n.noise(8, 8, w=2.), .66), n.mul(fine, .18), n.mul(n.cav, .22), n.mul(hot, -.10)), .62, .84); scuff = n.mul(n.step(n.z, .17, .04), n.step(n.C, -.02, .20), n.step(n.noise(11, 5, w=17.), .42, .60))
    ch = n.add(n.mul(worn, .07), n.mul(edge, n.add(.24, n.mul(hot, .62))), n.mul(hot, .085), n.mul(scuff, .16), n.mul(fine, .52), n.mul(mid, .40), n.mul(n.step(big, .4, .7), .06)); chip = n.step(ch, .718, .740); prim = n.step(ch, .678, .700); bare = chip
    scr = n.mul(n.step(n.noise(1, 3, (11, 240, 170), .5, w=61.), .665, .70), n.step(n.noise(6, 3, w=71.), .52, .62), n.add(.25, n.mul(hot, .75))); smear = n.img("SurfaceImperfections020", "Roughness", .8, sh)
    t = n.add(.70, n.mul(n.tone, .42), n.mul(n.step(big, .3, .7), .16)); col = n("VectorMath", operation="SCALE", i_0=lin(c), i_3=t); col = n.mix(n.mul(n.step(mid, .42, .70), .35), col, rgb(*[min(255, x * 1.12 + 6) for x in c])); col = n.mix(n.mul(fade, .55), col, rgb(*[min(255, (x * .55 + sum(c) / 3 * .45) * 1.32 + 16) for x in c])); col = n.mix(n.mul(worn, .40), col, rgb(*[x * .62 for x in c])); col = n.mix(n.mul(edge, .13), col, rgb(*[min(255, x * 1.35 + 14) for x in c])); col = n.mix(n.mul(scr, .55), col, rgb(168, 165, 150))
    run = n.mul(n.step(n.noise(1, 5, (46, 46, 2.6), .2), .52, .70), n.step(n("Math", operation="ABSOLUTE", i_0=n.nz), .75, .3), n.step(mid, .35, .6)); col = n.mix(n.mul(run, .58), col, rgb(46, 38, 29)); col = n.mix(n.mul(n.cav, .78), col, rgb(27, 23, 18)); col = n.mix(n.mul(n.step(n.ao, .97, .45), .35), col, rgb(44, 38, 30))
    grime = n.mul(n.step(n.noise(5.2, 7, dist=.6, w=7.), .46, .66), n.step(fine, .30, .62, .55, 1.)); col = n.mix(n.mul(grime, .46), col, rgb(57, 48, 36)); rust = n.mul(n.step(ch, .600, .690), n.step(n.noise(4.1, 4, w=11.), .47, .60)); col = n.mix(n.mul(rust, .72), col, rgb(104, 60, 32))
    col = n.mix(n.mul(n.at("rr"), n.step(fine, .28, .60, .45, 1.), .85), col, rgb(98, 52, 24)); sand = n.mul(n.step(n.z, .66, .12), n.step(n.add(n.mul(n.noise(6, 6, w=81.), .8), n.mul(n.step(n.nz, -.2, .7), .25)), .48, .70)); col = n.mix(n.mul(sand, .24), col, rgb(146, 120, 88))
    met = n.mix(n.step(fine, .4, .62), rgb(158, 154, 144), rgb(104, 97, 88)); col = n.mix(prim, col, rgb(66, 50, 39)); col = n.mix(bare, col, met); col = n.mix(n.f("MAXIMUM", n.mul(oil, .80), n.mul(grs, .72)), col, rgb(24, 20, 15)); col = n.mix(n.mul(box(n.z, 1.24, 1.56), n.step(n.ao, .97, .62), n.step(n.noise(9, 5, w=55.), .30, .55), .62), col, rgb(44, 36, 27)); col, d = dust(n, col, .50); col = n.mix(n.mul(mud, .66), col, rgb(96, 78, 58))
    ro = n.add(.16, n.mul(smear, .46), n.mul(n.tone, .12), n.mul(fade, .24), n.mul(worn, .14), n.mul(mud, .5), n.mul(oil, -.30), n.mul(grs, -.22), n.mul(n.f("SUBTRACT", fine, .5), .14), n.mul(n.cav, .22), n.mul(prim, .22), n.mul(grime, .10), n.mul(rust, .15), n.mul(d, .4)); ro = n.f("SUBTRACT", ro, n.mul(bare, .22), True); h = n.add(n.mul(mid, .22), n.mul(tiny, .10), n.mul(prim, -.55), n.mul(bare, -.25), n.mul(scr, -.25), n.mul(mud, .6)); bu = n("Bump", i_0=.55, i_1=.0009, i_3=h)
    n.bsdf(Base_Color=col, Roughness=ro, Metallic=n.mul(bare, n.f("SUBTRACT", 1., n.cav), n.f("SUBTRACT", 1., mud), .95), Normal=bu, Specular_IOR_Level=.55)
def metal(m, c, r):
    n = N(m); common(n); mid, fine = n.noise(22, 6), n.noise(120, 4); edge = n.step(n.C, .05, .24); name = m.name; k = dict(chrome=.35).get(name, 1.); t = n.add(.80, n.mul(n.tone, .40)); col = n("VectorMath", operation="SCALE", i_0=lin(c), i_3=t); col = n.mix(n.mul(n.step(mid, .42, .7), .5 * k), col, rgb(62, 50, 38)); col = n.mix(n.mul(edge, n.step(fine, .35, .6), .9 if name == "dark" else .2), col, rgb(150, 146, 136)); col = n.mix(n.mul(n.cav, .75 * k), col, rgb(20, 17, 14)); col, d = dust(n, col, .30 * k)
    n.bsdf(Base_Color=col, Roughness=n.add(r, n.mul(n.f("SUBTRACT", mid, .5), .35 * k), n.mul(n.cav, .25 * k), n.mul(d, .4)), Metallic=n.mul(n.f("SUBTRACT", 1., n.mul(n.cav, .7)), .85 if name == "dark" else .97), Normal=n("Bump", i_0=.35 * k, i_1=.0006, i_3=n.add(n.mul(mid, .4), n.mul(fine, .3))))
def soft(m, c, r):
    n = N(m); common(n); mid, fine = n.noise(26, 6), n.noise(260, 3); col = n.mix(n.mul(n.step(mid, .4, .7), .4), (*lin(c), 1), rgb(*[min(255, x * 1.7 + 12) for x in c])); col = n.mix(n.mul(n.cav, .7), col, rgb(10, 9, 8)); col, d = dust(n, col, .55); n.bsdf(Base_Color=col, Roughness=n.add(r, n.mul(n.f("SUBTRACT", mid, .5), .3)), Normal=n("Bump", i_0=.4, i_1=.0006, i_3=n.add(n.mul(fine, .5), n.mul(mid, .4))))
KRP = ""                                                                                  # 한글 표지 판(worksuit_decals.py)
def atlas():
    """번호와 그림 표식은 surface_kit 것을 쓰고, 말은 한글 칸으로 바꾼다."""
    import surface_kit as su; old = su.decal_atlas(); im = bpy.data.images.get("suit_decals")
    if im or not os.path.exists(KRP): return im or old
    A = np.empty(2048 * 2048 * 4, np.float32); old.pixels.foreach_get(A); A = A.reshape(2048, 2048, 4); q = bpy.data.images.load(KRP); q.colorspace_settings.name = "Non-Color"; B = np.empty(2048 * 2048 * 4, np.float32); q.pixels.foreach_get(B); B = B.reshape(2048, 2048, 4)
    for k in range(32):
        r_, c = divmod(k, 4); C = B[(7 - r_) * 256:(8 - r_) * 256, c * 512:(c + 1) * 512, 0]
        if C.max() > .5: A[r_ * 256:(r_ + 1) * 256, c * 512:(c + 1) * 512, :3] = C[..., None]
    im = bpy.data.images.new("suit_decals", 2048, 2048); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_set(A.ravel()); im.update(); im.pack(); return im
def decal(m, k):
    n = N(m); n.pos = n("NewGeometry"); im = atlas(); a = n("TexImage", image=im, i_0=n("UVMap", uv_map="UV")); a = n.mul(a, n.step(n.noise(60, 6), .72, .60), .85); t = n("BsdfTransparent"); b = n("BsdfPrincipled", i_0=rgb(188, 186, 170), i_2=.6); n.t.links.new(n("MixShader", i_0=a, i_1=t, i_2=b), n.o.inputs[0])
def mats():
    for m in bpy.data.materials:
        k = m.name.split(".")[0]
        if m.get("done") or k.startswith("F_"): continue
        if k in PAINT: paint(m, PAINT[k])
        elif k in METAL: metal(m, *METAL[k])
        elif k in SOFT: soft(m, *SOFT[k])
        elif k in GLOW: n = N(m); n.bsdf(Base_Color=rgb(*GLOW[k][0]), Emission_Color=rgb(*GLOW[k][0]), Emission_Strength=GLOW[k][1])
        elif k.startswith("label"): decal(m, int(k[5:]))
        elif k in ("visor", "glass"):
            n = N(m); n.pos = n("NewGeometry"); g = n("BsdfGlossy", i_0=(.95, .97, 1, 1), i_1=n.step(n.noise(14, 6), .3, .8, .012, .06)); t = n("BsdfTransparent", i_0=(.075, .088, .092, 1) if k == "visor" else (.9, .93, .92, 1)); d = n("BsdfDiffuse", i_0=rgb(150, 132, 108)); s = n("MixShader", i_0=n("Fresnel", i_0=1.75), i_1=t, i_2=g); n.t.links.new(n("MixShader", i_0=n.mul(n.step(n.noise(20, 7), .48, .8), .10), i_1=s, i_2=d), n.o.inputs[0])
        else: continue
        m["done"] = 1
def smooth_sdf(me, d):
    """거리 함수 조각은 칸 경계에서 꺾지 않고 제 법선을 쓴다(모서리가 톱니로 보이던 까닭)."""
    n = len(me.vertices); vid = np.empty(n, np.int32); me.attributes["vid"].data.foreach_get("value", vid); k = d["kind"]; sd = np.repeat(k[:, 2], k[:, 0]).astype(bool)[vid]; e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2); sh = np.zeros(len(e), bool); a = me.attributes.get("sharp_edge"); a and a.data.foreach_get("value", sh); sh &= ~(sd[e].all(1)); me.edges.foreach_set("use_edge_sharp", sh); me.update()
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); N_ = np.empty(len(lv) * 3, np.float32); me.corner_normals.foreach_get("vector", N_); N_ = N_.reshape(-1, 3); q = sd[lv]; N_[q] = d["N"][vid][lv[q]]; N_ /= np.linalg.norm(N_, axis=1, keepdims=True) + 1e-9; me.normals_split_custom_set(N_)
def load(out, name):
    d = np.load(f"{out}/p_{name}.npz"); V_, F, M, names = d["V"], d["F"], d["M"], [str(x) for x in d["names"]]; q = F[:, 2] != F[:, 3]; dg = F[:, 3] == F[:, 0]; tri = dg | ~q; L = np.where(tri, 3, 4); fl = F.ravel()[np.stack([tri * 0 == 0, tri * 0 == 0, tri * 0 == 0, ~tri], 1).ravel()]; me = bpy.data.meshes.new(name); me.vertices.add(len(V_)); me.vertices.foreach_set("co", V_.ravel()); me.loops.add(len(fl)); me.loops.foreach_set("vertex_index", fl.astype(np.int32)); me.polygons.add(len(F)); st = np.r_[0, np.cumsum(L)[:-1]]; me.polygons.foreach_set("loop_start", st.astype(np.int32)); me.polygons.foreach_set("material_index", M.astype(np.int32))
    for n in names: me.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
    me.update(calc_edges=True); C = d["C"].copy(); hw = C > 5; C[hw] = 0
    for k, v in (("conv", C), ("tone", d["tone"]), ("rr", d["rr"] if "rr" in d.files else 0 * C)): a = me.attributes.new(k, "FLOAT", "POINT"); a.data.foreach_set("value", v.astype(np.float32))
    a = me.attributes.new("vid", "INT", "POINT"); a.data.foreach_set("value", np.arange(len(V_), dtype=np.int32))      # 자세를 바꿀 때 쓰는 원래 점 번호
    li = [i for i, n in enumerate(names) if n.startswith("label")]
    if li:
        uv = me.uv_layers.new(name="UV").data; U = np.zeros((len(fl), 2), np.float32); tn = d["tone"]
        for i in li:                                                                            # 표식 점의 tone = 가로 칸(0~24) + 세로/2
            k = int(names[i][5:]); f = np.where(M == i)[0]; w = (st[f][:, None] + np.arange(4)).ravel(); t = tn[fl[w]]; u = np.floor(t + 1e-4); U[w] = np.stack([(k % 4 + .01 + u / 24 * .98) / 4, (k // 4 + .01 + (t - u) * 2 * .98) / 8], 1)
        uv.foreach_set("uv", U.ravel())
    if li:
        import bmesh; bm = bmesh.new(); bm.from_mesh(me); lb = bmesh.new(); lb.from_mesh(me); isl = set(li); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in isl], context="FACES"); bmesh.ops.delete(lb, geom=[f for f in lb.faces if f.material_index not in isl], context="FACES"); m2 = bpy.data.meshes.new(name + "_label"); lb.to_mesh(m2); bm.to_mesh(me); bm.free(); lb.free(); [m2.materials.append(x) for x in me.materials]; q = bpy.data.objects.new(name + "_label", m2); q.visible_shadow = False; bpy.context.scene.collection.objects.link(q)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.validate(); me.set_sharp_from_angle(angle=rad(38)); smooth_sdf(me, d); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def face(out):
    if not os.path.exists(out + "/face.blend"): return []
    with bpy.data.libraries.load(out + "/face.blend") as (a, b): b.objects = [x for x in a.objects if x.startswith("F_")]
    M = Matrix.Translation((-.030, 0, 2.06)); L = [o for o in b.objects if o]
    for o in L: bpy.context.scene.collection.objects.link(o); o.matrix_world = M @ o.matrix_basis
    import bmesh; o = [q for q in L if q.name.startswith("F_Body")][0]; bm = bmesh.new(); bm.from_mesh(o.data); W = o.matrix_world; k = []                                  # 통신 두건: 얼굴만 남기고 덮는다
    for f in bm.faces: p = W @ f.calc_center_median(); e = (p.y / .063) ** 2 + ((p.z - 2.048) / (.050 if p.z > 2.048 else .098)) ** 2; k.append(f) if e < 1 and p.x > .02 else 0
    bmesh.ops.delete(bm, geom=k, context="FACES"); bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True); bm.normal_update(); [setattr(v, "co", v.co + v.normal * .004) for v in bm.verts]; me = bpy.data.meshes.new("cap"); bm.to_mesh(me); bm.free(); me.materials.append(bpy.data.materials.get("cap") or bpy.data.materials.new("cap")); c = bpy.data.objects.new("cap", me); c.matrix_world = W; bpy.context.scene.collection.objects.link(c); d = c.modifiers.new("s", "SOLIDIFY"); d.thickness = .004; d.offset = 1; return L + [c]
def reset(spp):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; S.cycles.device = "GPU"; S.cycles.samples = spp; S.cycles.use_denoising = True; S.cycles.max_bounces = 7; S.cycles.transparent_max_bounces = 16; S.cycles.sample_clamp_indirect = 6; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.render.image_settings.file_format = "JPEG"; S.render.image_settings.quality = 92
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(c); S.camera = c; c.data.clip_start = .02; c.data.clip_end = 900; return S
def light(kind, p, at, e, size, col=(1, 1, 1)): l = bpy.data.objects.new("l", bpy.data.lights.new("l", kind)); l.data.energy = e; l.data.color = col; setattr(l.data, "angle" if kind == "SUN" else "size", size); l.location = p; l.rotation_euler = (V(at) - V(p)).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.collection.objects.link(l); return l
def stage(sun=4.6):
    """해 지기 전 사막: 낮은 따뜻한 해, 푸른 하늘빛, 어두운 땅 반사."""
    S = bpy.context.scene; w = bpy.data.worlds.new("w"); w.use_nodes = True; S.world = w; nt = w.node_tree; b = nt.nodes["Background"]; g = nt.nodes.new("ShaderNodeNewGeometry"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); r = nt.nodes.new("ShaderNodeValToRGB"); mr = nt.nodes.new("ShaderNodeMapRange"); L = nt.links.new; L(g.outputs["Incoming"], sp.inputs[0]); L(sp.outputs[2], mr.inputs[0]); mr.inputs[1].default_value = 1; mr.inputs[2].default_value = -1; L(mr.outputs[0], r.inputs[0]); L(r.outputs[0], b.inputs[0]); E = r.color_ramp.elements; E[0].position = .46; E[0].color = (.035, .026, .018, 1); E[1].position = 1; E[1].color = (.10, .13, .17, 1)
    for p, c in ((.505, (.50, .44, .37, 1)), (.60, (.42, .41, .39, 1)), (.78, (.20, .23, .27, 1))): e = E.new(p); e.color = c
    b.inputs[1].default_value = 1.1; light("SUN", (4, 5, 5.2), (0, 0, 0), sun, rad(1.2), (1, .90, .76)); light("SUN", (-5, -3.5, 2.5), (0, 0, 0), 1.5, rad(12), (.72, .84, 1))
    bpy.ops.mesh.primitive_plane_add(size=500); m = bpy.data.materials.new("GROUND"); bpy.context.object.data.materials.append(m); n = N(m); n.pos = n("NewGeometry"); a, c = n.noise(2.2, 12), n.noise(30, 8); n.bsdf(Base_Color=n.mix(n.add(n.mul(a, .6), n.mul(c, .4)), rgb(104, 80, 56), rgb(168, 138, 102)), Roughness=.95, Normal=n("Bump", i_0=.8, i_1=.03, i_3=n.add(n.mul(a, .7), n.mul(c, .3))))
VIEW = dict(front=((0, 0, 1.16), (1, -.10, .02), 5.8, 85, (900, 1300)), q=((0, 0, 1.18), (1, .62, .05), 5.8, 85, (900, 1300)), side=((0, 0, 1.16), (.06, 1, .02), 5.8, 85, (900, 1300)), back=((0, 0, 1.16), (-1, .12, .06), 5.8, 85, (900, 1300)), backq=((0, 0, 1.18), (-1, -.62, .12), 5.8, 85, (900, 1300)),
            up=((.02, 0, 1.74), (1, .52, .06), 3.5, 85, (1400, 1250)), upf=((.02, 0, 1.74), (1, -.16, .03), 3.5, 85, (1400, 1250)), upb=((-.05, 0, 1.74), (-1, -.55, .16), 3.5, 85, (1400, 1250)), helm=((.05, 0, 2.02), (1, .34, .02), 1.7, 95, (1200, 1000)), arm=((.03, .45, 1.40), (1, .95, .12), 2.0, 85, (900, 1200)), low=((.05, 0, .52), (1, .55, .12), 3.2, 85, (1000, 1200)))
def shot(fn, at, d, dist, lens, res, rs=1.):
    S = bpy.context.scene; c = S.camera; c.data.lens = lens; c.location = V(at) + V(d).normalized() * dist; c.rotation_euler = (V(at) - c.location).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = int(res[0] * rs), int(res[1] * rs); S.render.filepath = fn; bpy.ops.render.render(write_still=True); log(os.path.basename(fn))
def leg(out, parts):
    """함선 다리(실제 크기) 옆에 세운다. 발은 땅에 닿게 내린다."""
    S = bpy.context.scene; S.render.use_simplify = True; S.cycles.texture_limit_render = "4096"; f = out.split("/astro/")[0] + "/ship/ship.blend"
    with bpy.data.libraries.load(f) as (a, b): b.objects = [q for q in a.objects if q.startswith("Leg0") or q == "Exterior"]
    O = [o for o in b.objects if o]
    for o in O: bpy.context.scene.collection.objects.link(o) if o.name not in bpy.context.scene.collection.objects else None; o.hide_render = False; o.hide_viewport = False
    bpy.context.view_layer.update(); ft = [o for o in O if "foot" in o.name][0]; q = np.array([ft.matrix_world @ v.co for v in ft.data.vertices]); c = (q.min(0) + q.max(0)) / 2; mv = Matrix.Translation((-1.9, 1.9, 0)) @ Matrix.Rotation(rad(float(os.environ.get("LEG_R", 200))), 4, "Z") @ Matrix.Translation((-c[0], -c[1], -q[:, 2].min() - .05))
    top = lambda o: o if o.parent is None else top(o.parent); R = {top(o).name: top(o) for o in O}; log("뿌리", list(R), "발 가운데", np.round(c, 2))
    for o in R.values():
        if o.name not in S.collection.objects: S.collection.objects.link(o)
        if o not in O: o.hide_render = True
        o.matrix_world = mv @ o.matrix_world
    bpy.context.view_layer.update(); W = np.array([ft.matrix_world @ v.co for v in ft.data.vertices]); mid = np.median(W, 0); low = np.array([W[k][W[k][:, 2].argmin()] for k in (((W[:, 0] - mid[0]) * i > 0) & ((W[:, 1] - mid[1]) * j > 0) for i in (1, -1) for j in (1, -1))]); g = np.linalg.lstsq(np.c_[low[:, :2], np.ones(4)], low[:, 2], rcond=None)[0]; log("네 귀 바닥", low[:, 2].round(3), "기울기(도)", np.degrees(np.arctan(np.hypot(g[0], g[1]))).round(2))
    q = V((-g[0], -g[1], 1)).rotation_difference(V((0, 0, 1))).to_matrix().to_4x4(); C0 = Matrix.Translation(V(low.mean(0)))      # 발바닥을 땅과 나란히 하고 조금 묻는다
    for o in R.values(): o.matrix_world = Matrix.Translation((0, 0, -.04 - low[:, 2].mean())) @ C0 @ q @ C0.inverted() @ o.matrix_world
    bpy.context.view_layer.update(); log("다리 발바닥 z", round(float(min((ft.matrix_world @ v.co).z for v in ft.data.vertices)), 3))
def run(a):
    out, parts = a[0], a[1].split(","); views = a[2].split(","); spp = int(a[3]) if len(a) > 3 else 64; rs = float(a[4]) if len(a) > 4 else 1.
    if not os.path.exists(out + "/face.blend"): import worksuit_man as wm; wm.face(out, log)
    S = reset(spp); O = [load(out, p) for p in parts]; O += face(out) if "helmet" in parts else []; log("불러옴", sum(len(o.data.polygons) for o in O)); stage(); mats(); g = bpy.data.objects.new("g", bpy.data.lights.new("g", "POINT")); g.data.energy = 1.0; g.data.shadow_soft_size = .02; g.data.color = (.80, .92, 1); g.location = (.15, 0, 2.135); S.collection.objects.link(g); k = bpy.data.objects.new("g", g.data.copy()); k.data.energy = .7; k.data.color = (1, .86, .7); k.location = (.155, .04, 1.955); S.collection.objects.link(k)
    if "jobs" in views:                                                                         # 여섯 직종: 덧단 장비만 갈아 끼운다
        for j in "mech medic miner scout pilot guard".split():
            n0 = set(bpy.data.objects); load(out, j); mats()
            for v in ("q", "backq"): shot(f"{out}/j_{j}_{v}.jpg", *VIEW[v], rs)
            for o in set(bpy.data.objects) - n0: bpy.data.objects.remove(o)
    for v in views:
        if v in VIEW: shot(f"{out}/s_{v}.jpg", *VIEW[v], rs)
    if "leg" in views: leg(out, parts); shot(f"{out}/s_leg.jpg", (-.6, .75, 1.35), (1, -.12, .02), 7.6, 50, (2000, 1150), rs)
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; nx = a[0] + "/next.txt"; last = None; os.path.exists(nx) and (a := open(nx, encoding="utf-8").read().split()) and os.remove(nx)
    while a:
        open(a[0] + "/busy", "w").close()
        try: run(a)
        except Exception: [print("G !!", x, flush=True) for x in traceback.format_exc().splitlines()[-8:]]
        log("끝"); out = a[0]; open(out + "/ready", "w").close(); t = time.time(); a = None
        while time.time() - t < 95 and time.time() - T0 < 480:
            if os.path.exists(nx): time.sleep(.2); a = open(nx, encoding="utf-8").read().split(); os.remove(nx); break
            time.sleep(.5)
    log("꺼짐")
