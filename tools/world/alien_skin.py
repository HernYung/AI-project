"""외계 종 갈래별 겉모습: 색, 표면, 광택. alien_concept.py가 쓴다(셰이더는 creature_kit의 Sh로 쌓는다).
갈래: shell 껍질, wing 막날개, bare 맨살, long 긴몸, root 뿌리, voice 목소리, hive 하이브·첨탑.
표면은 크기 세 단계로 쌓는다: 큰 주름(5~8cm) → 살갗 조각과 모공(0.6~2cm) → 가루와 긁힘(2mm). 무늬는 몸의 축을 따라 흐른다(조각할 때 적은 q0·q1·q2 = 축에서 뻗은 방향, qu = 축을 따라간 길이).
젖음은 damp가 적힌 곳(입, 상처, 접힌 곳)에만 준다. 청록 핏줄(glow = 자리)만 모든 군체에 같고 종마다 양이 다르다."""
from creature_kit import *
import creature_kit as ck, creature_brood as CB   # CB.k_husk: 합격한 군체 갑각 무늬(색만 갈래마다 바꿔 쓴다). KIND에는 불러올 때 스스로 등록된다
K = (.62, .55, .56)
AXIS = [False]      # 몸이 한 줄기(긴몸)일 때만 축을 따라 흐르는 좌표를 쓴다
def flow(s, size, st=1., across=False, off=0.):
    """몸의 축을 따라 흐르는 좌표. st = 축을 따라 늘어난 배율. across = 축을 가로지르는 주름."""
    if not AXIS[0]:                                       # 줄기가 여럿이면 길이 좌표(qu)가 경계에서 급히 변해 무늬가 나이테처럼 눌린다 → 물체 좌표
        k = 1 / (size * min(st, 2.) ** .5); c = s.n("ShaderNodeVectorMath", operation="MULTIPLY_ADD"); s.l(s.P, c.inputs[0]); c.inputs[1].default_value = (k,) * 3; c.inputs[2].default_value = (off, off * 1.3, off * 1.6); return c.outputs[0]
    a, b = (1 / (size * st), 1 / size) if across else (1 / size, 1 / (size * st)); u = s.attr("qu"); c = s.n("ShaderNodeCombineXYZ")
    for i in range(3): s.l(s.add(s.mul(s.attr(f"q{i}"), a), s.mul(u, b * K[i]), off * (1 + .3 * i)), c.inputs[i])
    return c.outputs[0]
def fnoise(s, v, det=4, dist=0., rough=.6):
    x = s.n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = 1; x.inputs["Detail"].default_value = det; x.inputs["Roughness"].default_value = rough; x.inputs["Distortion"].default_value = dist; s.l(v, x.inputs["Vector"]); return x.outputs[0]
def fcell(s, v, warp=.35):
    """(가장자리까지 거리, 칸 난수, 가운데까지 거리)"""
    w = s.n("ShaderNodeTexNoise"); w.inputs["Scale"].default_value = 1.3; w.inputs["Detail"].default_value = 3; s.l(v, w.inputs["Vector"]); q = s.n("ShaderNodeVectorMath", operation="MULTIPLY_ADD"); s.l(w.outputs["Color"], q.inputs[0]); q.inputs[1].default_value = (warp,) * 3; s.l(v, q.inputs[2]); R = []
    for f in ("DISTANCE_TO_EDGE", "F1"): x = s.n("ShaderNodeTexVoronoi", feature=f); x.inputs["Scale"].default_value = 1; s.l(q.outputs[0], x.inputs["Vector"]); R.append(x)
    c = s.n("ShaderNodeSeparateColor"); s.l(R[1].outputs["Color"], c.inputs[0]); return R[0].outputs["Distance"], c.outputs[0], R[1].outputs["Distance"]
def k_pelt(s, base, alt, hot, vein, pale, dark, rough=.80, u=1., veins=.35, fold=1., net=1., flake=.6, scratch=.5, pore=1., spot=.0, knob=1.):
    """살갗(코끼리·코뿔소·악어 피부의 짜임). 노이즈의 0값 선이나 사인파를 골로 쓰지 않는다: 등고선처럼 돌아서 나뭇결로 보인다.
    굵은 주름 = 조각할 때 관절에만 적은 fold. 다각형 비늘 = 크기 셋(6cm는 조각한 pol, 2.4cm, 0.9cm)이 crs(거친 정도)에 따라 섞인다. 넓은 면은 잔 모공과 각질."""
    big, blot, mid, fine, mic = s.noise(.34 * u, 4), s.noise(.10 * u, 5, off=4), s.noise(.028 * u, 5, off=8), s.noise(.006 * u, 4), s.noise(.0017 * u, 3); crs, pol, fd = s.attr("crs"), s.attr("pol"), s.attr("fold"); cw = s.add(.75, s.var(blot, 1.6))
    e2, r2, _ = s.cell(.024 * u, .75); e3, r3, _ = s.cell(.0095 * u, .7); c4 = s.cell(.0046 * u, .5)[2]; wide = s.ramp(s.add(crs, s.var(blot, .8)), .25, .70); l1 = s.mul(s.ramp(pol, .13, .0), crs); l2 = s.mul(s.ramp(e2, .075, .0), s.add(.25, s.mul(wide, .75)), cw); l3 = s.mul(s.ramp(e3, .10, .0), s.add(.75, s.mul(wide, -.35)), cw); pit = s.mul(s.ramp(c4, .24, .06), s.ramp(mid, .42, .58))
    ve = s.cell(.17 * u, 1.7)[0]; ve2 = s.cell(.07 * u, 1.5)[0]; vv = s.mul(s.clamp(s.add(s.ramp(ve, .040, .0), s.mul(s.ramp(ve2, .035, .0), .45))), s.ramp(big, .42, .60))
    fl = s.mul(s.ramp(s.add(s.noise(.075 * u, 5, off=13), s.var(mid, .30), s.var(r3, .10)), .56, .61), s.ramp(s.noise(.4 * u, 2, off=15), .40, .56)); sc = s.mul(s.ramp(s.noise(.012 * u, 3, (1, 9, 5), .1, off=6), .69, .74), s.ramp(blot, .52, .62))
    col = s.mix(s.ramp(s.add(big, s.var(blot, .6)), .38, .64), lin(base), lin(alt)); col = s.mix(s.mul(s.ramp(s.add(blot, s.mul(s.attr("jnt"), .14)), .52, .74), .50), col, lin(hot)); col = s.mix(s.mul(vv, veins), col, lin(vein))
    if spot: col = s.mix(s.mul(s.ramp(s.noise(.05 * u, 4, off=19), .58, .64), spot), col, lin(dark))
    col = s.scale(col, s.add(1., s.mul(s.var(r2, .26), net), s.mul(s.var(r3, .22), net), s.var(mid, .40), s.var(fine, .50), s.var(mic, .30))); col = s.mix(s.clamp(s.add(s.mul(l1, .60), s.mul(l2, .50 * net), s.mul(l3, .34 * net))), col, lin(dark)); col = s.mix(s.mul(pit, .40 * pore), col, lin(dark)); col = s.mix(s.mul(fl, flake), col, s.scale(lin(pale), s.add(1., s.var(fine, .7), s.mul(l3, -.4)))); col = s.mix(s.mul(sc, scratch), col, lin(pale)); col = s.mix(s.clamp(s.mul(fd, .85 * fold)), col, lin(dark))
    h = s.add(s.mul(l1, -.0022 * u), s.mul(s.ramp(e2, .0, .24), .0024 * u * net, s.add(.3, wide)), s.mul(s.ramp(e3, .0, .26), .0010 * u * net), s.mul(s.var(r2, .0012 * u), wide), s.mul(pit, -.0007 * u * pore), s.mul(vv, .0014 * u * veins), s.mul(fl, .0007 * u * flake), s.mul(sc, -.0005 * u * scratch), s.var(mid, .0024 * u * knob), s.var(fine, .0008 * u), s.var(mic, .00022 * u))
    return col, s.add(rough, s.var(blot, .20), s.var(fine, .16), s.mul(fl, .12)), h
def k_horny(s, base, alt, edge, dark, rough=.70, u=1., ring=1., crack=.6, chalk=.4, ledge=1.):
    """굳은살·갑각: 갈라진 금, 잔 조각, 곰보, 긁힘, 이 빠진 가장자리. 나이테 무늬는 쓰지 않는다. ledge = 가장자리에 한 번 덧자란 턱."""
    pe = s.attr("pe"); big, blot, mid, fine, mic = s.noise(.30 * u, 4), s.noise(.09 * u, 5, off=4), s.noise(.024 * u, 5, off=8), s.noise(.005 * u, 4), s.noise(.0016 * u, 3); ck_, r, _ = s.cell(.062 * u, 1.); es, rs, _ = s.cell(.017 * u, .8); cr = s.mul(s.ramp(ck_, .035, .0), s.ramp(blot, .44, .58)); sub = s.mul(s.ramp(es, .07, .0), s.ramp(s.noise(.13 * u, 3, off=9), .46, .60)); pit = s.mul(s.ramp(s.cell(.0095 * u, .5)[2], .30, .08), s.ramp(mid, .42, .60)); sc = s.mul(s.ramp(s.noise(.014 * u, 4, (1, 10, 4), .1, off=6), .68, .72), s.ramp(big, .42, .56)); wear = s.mul(s.ramp(s.add(pe, s.var(mid, .30)), .20, .04), .75); ch = s.mul(s.ramp(s.add(blot, s.var(fine, .35)), .55, .70), chalk); st = s.ramp(s.add(pe, s.var(mid, .55), s.var(blot, .7)), .34, .40)
    col = s.mix(s.ramp(s.add(big, s.var(blot, .5)), .40, .60), lin(base), lin(alt)); col = s.scale(col, s.add(.94, s.var(mid, .55), s.var(fine, .45), s.var(mic, .25), s.var(r, .26), s.var(rs, .18), s.mul(st, .10 * ledge))); col = s.mix(ch, col, s.scale(lin(edge), .80)); col = s.mix(wear, col, s.scale(lin(edge), s.add(1., s.var(fine, .7), s.var(mid, .5)))); col = s.mix(s.mul(sc, .5), col, lin(edge)); col = s.mix(s.clamp(s.add(s.mul(cr, crack), s.mul(sub, .45), s.mul(pit, .5))), col, lin(dark))
    h = s.add(s.mul(st, .0040 * u * ledge), s.mul(cr, -.0040 * u * crack), s.mul(sub, -.0016 * u), s.mul(s.var(rs, .0012 * u), 1.), s.mul(pit, -.0014 * u), s.mul(sc, -.0006 * u), s.var(blot, .0040 * u), s.var(mid, .0036 * u), s.var(fine, .0010 * u), s.var(mic, .00025 * u))
    return col, s.add(rough, s.var(mid, .22), s.var(fine, .14), s.mul(cr, .12), s.mul(ch, .10)), h
def k_scales(s, base, alt, edge, dark, rough=.55, u=1., size=.040):
    """겹비늘: 칸마다 색과 기울기가 다르고 가장자리에 허연 각질과 흙이 낀다."""
    e, r, c = fcell(s, flow(s, size * u, 1.7), .25); e2, r2, _ = fcell(s, flow(s, size * .30 * u, 1.5, False, 4.), .3); big, mid, fine, mic = s.noise(.4 * u, 4, dist=1.), s.noise(.03 * u, 5), s.noise(.006 * u, 4), s.noise(.0016 * u, 3); sc = s.mul(s.ramp(s.noise(.014 * u, 4, (1, 10, 4), .1, off=6), .68, .73), s.ramp(big, .45, .6))
    col = s.mix(s.ramp(s.add(big, s.var(r, .5)), .38, .64), lin(base), lin(alt)); col = s.scale(col, s.add(1., s.var(r, .8), s.var(mid, .5), s.var(fine, .5))); col = s.mix(s.mul(s.ramp(e, .20, .07), s.ramp(mid, .42, .62), .55), col, lin(edge)); col = s.mix(s.mul(sc, .5), col, lin(edge)); col = s.mix(s.mul(s.ramp(e, .06, .01), .9), col, lin(dark))
    return col, s.add(rough, s.var(mid, .25), s.var(fine, .15), s.mul(s.ramp(e, .16, .04), .30), s.var(r, .16)), s.add(s.mul(s.ramp(e, .0, .16), .0034 * u), s.mul(s.ramp(e, .1, .5), .0020 * u), s.mul(s.ramp(e2, .0, .12), .0005 * u), s.mul(sc, -.0006 * u), s.var(mid, .0016 * u), s.var(fine, .0007 * u), s.var(mic, .0002 * u))
def k_bark(s, base, alt, edge, dark, moss, moss2, rough=.88, u=1., green=.6, size=.11):
    """뿌리 갈래의 마른 겉: 크기가 섞인 거북등 판과 깊은 틈, 부스러기, 이끼와 지의. 나뭇결과 나이테는 쓰지 않는다."""
    e, r, _ = fcell(s, flow(s, size * u, 1.6), .9); e2, r2, _ = s.cell(size * .36 * u, .9); e3 = s.cell(size * .12 * u, .8)[0]; big, blot, mid, fine, mic = s.noise(.55 * u, 4), s.noise(.13 * u, 5, off=4), s.noise(.03 * u, 5), s.noise(.007 * u, 5), s.noise(.002 * u, 3); fis = s.ramp(e, .10, .0); f2 = s.mul(s.ramp(e2, .09, .0), s.ramp(s.noise(.24 * u, 3, off=9), .40, .56), .8); f3 = s.mul(s.ramp(e3, .10, .0), .35)
    col = s.mix(s.ramp(s.add(big, s.var(r, .5)), .38, .62), lin(base), lin(alt)); col = s.scale(col, s.add(1., s.var(r2, .45), s.var(mid, .6), s.var(fine, .6), s.var(mic, .4))); col = s.mix(s.mul(s.ramp(e, .22, .12), s.ramp(mid, .45, .62), .5), col, lin(edge)); col = s.mix(s.clamp(s.add(fis, f2, f3)), col, lin(dark))
    up = s.n("ShaderNodeSeparateXYZ"); s.l(s.N, up.inputs[0]); mk = s.mul(s.ramp(s.add(blot, s.var(big, .5), s.mul(up.outputs[2], .10), s.var(fine, .3)), .56, .66), green); col = s.mix(mk, col, s.scale(s.mix(s.ramp(mid, .42, .58), lin(moss), lin(moss2)), s.add(1., s.var(fine, 1.1), s.var(mic, .6))))
    return col, s.add(rough, s.var(mid, .14), s.mul(mk, .08)), s.add(s.mul(fis, -.0110 * u), s.mul(f2, -.0045 * u), s.mul(f3, -.0016 * u), s.var(r2, .0022 * u), s.var(mid, .0060 * u), s.var(fine, .0020 * u), s.mul(mk, s.add(.0016 * u, s.var(mic, .0030 * u))))
def k_gore(s, base, alt, vein, rough=.34, u=1., pale=(190, 150, 136)):
    """드러난 속살: 결, 기름막, 핏줄, 말라붙은 자리. 젖은 윤은 damp가 따로 준다."""
    f = fnoise(s, flow(s, .016 * u, 7), 5, .5); big, mid, fine = s.noise(.09 * u, 4, dist=1.), s.noise(.022 * u, 5), s.noise(.004 * u, 4); e = fcell(s, flow(s, .05 * u, 2.), 1.2)[0]; v = s.ramp(e, .05, .0); dry = s.mul(s.ramp(s.add(s.noise(.13 * u, 5, dist=1., off=27), s.var(mid, .5)), .50, .64), .8); fat = s.mul(s.ramp(s.add(f, s.var(big, .5)), .62, .74), .6); col = s.mix(s.ramp(s.add(f, s.var(mid, .4)), .34, .64), lin(alt), lin(base)); col = s.mix(fat, col, lin(pale)); col = s.mix(s.mul(v, .55), col, lin(vein)); col = s.scale(col, s.add(1., s.var(big, .7), s.var(fine, .4))); col = s.mix(dry, col, s.scale(lin(alt), s.add(.55, s.var(f, .9), s.var(fine, .5))))
    return col, s.add(rough, s.mul(dry, .28), s.var(big, .30), s.var(mid, .2), s.mul(fat, .1)), s.add(s.var(f, .0052 * u), s.mul(v, .0010 * u), s.var(mid, .0022 * u), s.var(fine, .0006 * u))
def k_pouch(s, base, alt, vein, rough=.50, u=1.):
    """알주머니: 얇은 살갗 밑으로 핏줄과 웅크린 덩어리가 비친다. 스스로 빛나지 않는다."""
    e = s.cell(.10 * u, 1.3)[0]; e2 = s.cell(.036 * u, 1.2)[0]; c = s.cell(.15 * u, .5)[2]; mid, fine = s.noise(.04 * u, 5), s.noise(.006 * u, 4); wr = s.ramp(s.cell(.022 * u, 1.)[0], .08, .0); lump = s.fmix(.55, s.ramp(s.add(c, s.var(mid, .6)), .12, .60), 1.); col = s.mix(lump, lin(alt), lin(base)); col = s.mix(s.clamp(s.add(s.mul(s.ramp(e, .05, .0), .8), s.mul(s.ramp(e2, .045, .0), .4))), col, lin(vein)); col = s.scale(col, s.add(1., s.var(mid, .6), s.var(fine, .4)))
    return col, s.add(rough, s.var(mid, .25), s.var(fine, .15)), s.add(s.mul(s.ramp(e, .05, .0), .0024 * u), s.mul(wr, -.0014 * u), s.var(mid, .0024 * u), s.var(fine, .0005 * u))
def k_mucus(s, base=(54, 20, 40), alt=(26, 9, 22), web=(112, 60, 78), rough=.22, u=1.):
    """점막: 자줏빛 막 위로 그물 핏줄이 돋는다(hive_build.py와 같은 생김새)."""
    e = s.cell(.11 * u, .8)[0]; e2 = s.cell(.035 * u, .9)[0]; big, mid, fine = s.noise(.22 * u, 5, dist=1.), s.noise(.04 * u, 5), s.noise(.005 * u, 4); v, v2 = s.ramp(e, .10, .0), s.ramp(e2, .07, .0)
    col = s.mix(s.ramp(s.add(big, s.var(mid, .4)), .38, .62), lin(alt), lin(base)); col = s.mix(s.clamp(s.add(s.mul(v, .4), s.mul(v2, .2))), col, lin(web)); col = s.scale(col, s.add(1., s.var(fine, .45), s.var(mid, .5)))
    return col, s.add(rough, s.var(big, .34), s.var(fine, .12)), s.add(s.mul(v, .0020 * u), s.mul(v2, .0008 * u), s.var(mid, .0014 * u), s.var(fine, .0003 * u))
ck.KIND.update(mucus=k_mucus, pelt=k_pelt, horny=k_horny, scales=k_scales, bark=k_bark, gore=k_gore, pouch=k_pouch)

# 갈래 표. skin = 바탕 살갗, crust = 갑각·굳은살, rim = 갈라진 가장자리, raw = 드러난 속살, wet = 입과 상처, sac = 주머니. shape = 조각하는 결의 세기.
DARK = (26, 18, 16)
PAL = dict(
    shell=dict(skin=("pelt", dict(base=(92, 70, 52), alt=(60, 44, 34), hot=(116, 66, 50), vein=(50, 34, 32), pale=(168, 146, 112), dark=(28, 20, 15), rough=.82)), crust=("horny", dict(base=(122, 96, 62), alt=(72, 54, 36), edge=(184, 162, 122), dark=(30, 21, 14), rough=.64)), rim=(176, 154, 116),
               soft=dict(base=(170, 146, 126), alt=(132, 102, 90), hot=(146, 94, 80), vein=(74, 48, 62), pale=(202, 184, 158), dark=(38, 15, 17), rough=.70, veins=1., flake=.45, scratch=.15, net=1., knob=1.8, fold=1.2),      # 갓 벗은 물렁한 속몸
               raw=((150, 88, 70), (96, 54, 44), (66, 28, 30)), wet=((112, 44, 40), (58, 18, 20), (38, 8, 14)), sac=((160, 112, 78), (96, 54, 40), (64, 26, 24)), bone=((132, 110, 78), (70, 54, 38)), husk=((132, 104, 68), (70, 52, 34), (190, 168, 126)), dust=((150, 122, 90), .60)),
    wing=dict(skin=("pelt", dict(base=(196, 184, 166), alt=(152, 138, 124), hot=(166, 128, 114), vein=(104, 84, 92), pale=(224, 214, 194), dark=(66, 48, 40), rough=.88, fold=1.3, veins=.5)), crust=("horny", dict(base=(172, 158, 134), alt=(118, 102, 84), edge=(216, 202, 174), dark=(52, 38, 30), rough=.80)), rim=(196, 178, 146),
              raw=((168, 104, 92), (112, 58, 56), (80, 36, 46)), wet=((128, 62, 56), (66, 24, 26), (42, 12, 18)), sac=((184, 150, 116), (120, 80, 62), (86, 42, 44)), bone=((172, 156, 126), (96, 78, 58)), husk=((156, 134, 104), (98, 78, 58), (208, 190, 156)), membrane=((208, 186, 156), (162, 132, 108), (98, 52, 50)), dust=((160, 136, 106), .16)),
    bare=dict(skin=("pelt", dict(base=(150, 131, 114), alt=(108, 94, 85), hot=(138, 100, 86), vein=(84, 78, 104), pale=(196, 176, 158), dark=(62, 38, 40), rough=.80, veins=.62, flake=.45)), crust=("horny", dict(base=(142, 122, 98), alt=(98, 80, 66), edge=(190, 174, 146), dark=(52, 36, 32), rough=.86, ring=.2, ledge=.45, crack=.9)), rim=(160, 134, 116),
              raw=((150, 88, 80), (104, 50, 52), (70, 24, 38)), wet=((132, 42, 46), (64, 12, 22), (40, 6, 18)), sac=((178, 134, 116), (112, 66, 64), (90, 40, 56)), bone=((150, 132, 102), (72, 56, 44)), husk=((138, 118, 96), (90, 72, 60), (188, 172, 144)), dust=((150, 122, 92), .55)),
    long=dict(skin=("scales", dict(base=(38, 38, 40), alt=(62, 56, 48), edge=(128, 116, 94), dark=(10, 9, 10), rough=.56)), crust=("horny", dict(base=(46, 44, 44), alt=(26, 25, 28), edge=(132, 120, 98), dark=(9, 8, 9), rough=.52)), rim=(124, 110, 90),
              raw=((164, 142, 122), (112, 84, 78), (84, 48, 58)), wet=((168, 92, 84), (110, 46, 50), (62, 20, 34)), sac=((156, 120, 98), (96, 60, 56), (66, 28, 40)), bone=((184, 170, 136), (110, 92, 66)), husk=((52, 49, 47), (28, 27, 29), (134, 122, 100)), membrane=((150, 104, 92), (92, 48, 52), (58, 20, 32)), dust=((142, 116, 88), .45)),
    root=dict(skin=("bark", dict(base=(108, 90, 70), alt=(70, 57, 46), edge=(152, 136, 110), dark=(22, 17, 14), moss=(92, 100, 58), moss2=(140, 146, 112))), crust=("bark", dict(base=(126, 110, 88), alt=(84, 72, 58), edge=(170, 154, 128), dark=(26, 20, 16), moss=(104, 108, 66), moss2=(160, 164, 134), size=.16)), rim=(150, 132, 104),
              raw=((150, 100, 68), (92, 50, 38), (62, 26, 24)), wet=((112, 58, 44), (56, 24, 20), (34, 12, 12)), sac=((186, 152, 100), (112, 72, 48), (90, 46, 34)), bone=((150, 134, 104), (72, 58, 42)), husk=((118, 100, 76), (74, 60, 46), (168, 150, 120)), dust=((146, 122, 92), .45)),
    voice=dict(skin=("pelt", dict(base=(134, 118, 114), alt=(88, 74, 90), hot=(126, 72, 78), vein=(66, 52, 88), pale=(178, 162, 150), dark=(48, 36, 46), rough=.74, veins=.80, fold=1.1, flake=.30, scratch=.30, net=.35, knob=.55)), crust=("horny", dict(base=(178, 174, 168), alt=(132, 130, 136), edge=(222, 216, 202), dark=(60, 56, 64), rough=.76, ring=.5)), rim=(206, 200, 186),
               raw=((168, 134, 138), (112, 84, 96), (74, 46, 74)), wet=((92, 46, 58), (42, 15, 28), (26, 8, 20)), sac=((150, 122, 116), (106, 78, 90), (66, 44, 72)), bone=((116, 106, 98), (48, 42, 44)), husk=((180, 176, 168), (130, 126, 130), (224, 218, 204)), membrane=((134, 112, 110), (88, 68, 80), (58, 34, 58)), dust=((120, 112, 108), .12)),
    hive=dict(skin=("pelt", dict(base=(136, 129, 120), alt=(98, 92, 87), hot=(118, 80, 66), vein=(76, 50, 46), pale=(178, 169, 152), dark=(30, 20, 18), rough=.84, veins=.65, fold=1.7, flake=.22, scratch=.4, knob=1.3)), crust=("horny", dict(base=(150, 140, 124), alt=(96, 88, 80), edge=(196, 186, 164), dark=(30, 25, 22), rough=.86, ring=.3)), rim=(168, 154, 130),
              raw=((104, 70, 58), (70, 46, 40), (44, 26, 24)), wet=((104, 46, 38), (50, 20, 19), (30, 8, 10)), sac=((158, 134, 102), (92, 62, 48), (74, 30, 26)), bone=((220, 210, 184), (182, 168, 138)), husk=((126, 114, 96), (76, 66, 57), (184, 170, 142)), membrane=((150, 126, 98), (98, 74, 58), (72, 32, 27)), dust=((150, 128, 100), .34)))
def materials(kind, u):
    """갈래 kind의 재질을 정한다. u = 무늬 크기 배율(큰 몸은 키우되 몸만큼 키우지는 않는다)."""
    p = PAL[kind]; AXIS[0] = kind == "long"; ck.MATS.clear(); ck.AOS[0] = u; ru = u ** (.62 if u < 6 else .42); (sk, sa), (ck_, ca) = p["skin"], p["crust"]; g3 = lambda k, r: dict(base=p[k][0], alt=p[k][1], vein=p[k][2], rough=r, u=ru)
    body = [layer(sk, u=ru * (.40 if kind == "hive" and u > 10 else .6 if kind == "hive" else 1.), **sa), (layer("pelt", "raw", u=ru, **p["soft"]) if "soft" in p else layer("gore", "raw", **g3("raw", .56))), layer("mucus", "creep", rough=.55, u=ru), layer("pouch", "sac", **g3("sac", .52)), layer("gore", "wet", **g3("wet", .36)), layer(ck_, "crust", u=ru, **ca), layer("horny", "rim", base=p["rim"], alt=tuple(v * .7 for v in p["rim"]), edge=tuple(min(255, v * 1.15) for v in p["rim"]), dark=DARK, rough=.80, u=ru, ring=.4)]
    dz = (.0, .30 * u ** .7); layers("body", body, dust=p["dust"], dust_z=dz, cavity=.62, edge=.18); h = p["husk"]
    layers("shell", [layer("husk", base=h[0], alt=h[1], stain=tuple(.5 * (x + y) for x, y in zip(h[1], p["raw"][0])), worn=h[2], dark=DARK, flesh=p["raw"][1], rough=.70, u=ru * 1.7)], dust=p["dust"], dust_z=dz, cavity=.6, edge=.15); b = p["bone"]
    layers("bone", [layer("horny", base=b[1], alt=tuple(.62 * v for v in b[1]), edge=b[0], dark=tuple(.28 * v for v in b[1]), rough=.70, u=ru * 3.2, ledge=0., crack=.42) if kind == "hive" else layer("horn", base=b[1], tip=b[0], rough=.58, u=ru * 1.6)], dust=(p["dust"][0], .3), dust_z=dz, cavity=.7, edge=.25); layers("tooth", [layer("tooth", base=tuple(v * 1.12 for v in b[0]), root=tuple(v * .6 for v in p["raw"][1]), rough=.40, u=ru * 1.4)], cavity=.6, edge=.1); layers("horn", [layer("horn", base=(70, 54, 46), tip=(24, 19, 18), rough=.5, u=ru)], cavity=.6, edge=.3)
    layers("rawbone", [layer("horny", base=(188, 166, 128), alt=(142, 108, 80), edge=(218, 202, 170), dark=(78, 34, 28), rough=.55, u=ru * .8, ledge=0., crack=.9)], cavity=.8, edge=.2)
    layers("muscle", [layer("gore", base=(116, 50, 42), alt=(78, 28, 26), vein=(160, 120, 98), rough=.40, u=ru * .7)], cavity=.6, edge=.15)
    layers("eye", [layer("eye", iris=(150, 118, 58), white=(58, 40, 34), slit=.55, u=ru)]); m = p.get("membrane", ((150, 110, 96), (96, 60, 56), (60, 26, 34))); layers("membrane", [layer("membrane", base=m[0], alt=m[1], vein=m[2], rough=.70, u=ru * (2.2 if kind == "wing" else 1.4))], cavity=.35, edge=.1)
    layers("wall", [layer("horny", base=(74, 58, 58), alt=(44, 34, 38), edge=(112, 92, 86), dark=(12, 8, 10), rough=.72, u=2.2, ring=.0), layer("mucus", "creep", base=(48, 30, 42), alt=(24, 15, 24), web=(82, 58, 70), rough=.60, u=1.6)], cavity=.6, edge=.2)
    if kind == "hive":
        layers("sacskin", [layer("pouch", base=(206, 178, 150), alt=(168, 126, 104), vein=(88, 26, 28), rough=.34, u=ru * 1.1)], cavity=.3, edge=.1)
        layers("sacglow", [layer("gore", **g3("wet", .5))])
        layers("soil", [layer("horny", base=(136, 106, 76), alt=(98, 75, 54), edge=(166, 136, 102), dark=(48, 35, 26), rough=.92, u=ru * 1.6, ledge=0., crack=.5)], dust=((150, 122, 90), .5), dust_z=(.0, .4 * u ** .7), cavity=.7, edge=.2)
def peek(m):
    """이미 만든 재질에 노드를 더 얹는다(Sh는 새로 비우므로 겉만 흉내 낸다)."""
    s = ck.Sh.__new__(ck.Sh); s.nt = m.node_tree; g = s.n("ShaderNodeNewGeometry"); s.P, s.N = g.outputs["Position"], g.outputs["Normal"]; s.memo = {}; return s
def finish(u, teal=1., deep=False):
    """재질을 짓고 젖음(damp), 얇은 곳의 빛 번짐, 청록 핏줄을 얹는다."""
    ck.build_mats(); ru = u ** (.62 if u < 6 else .42)
    for m in bpy.data.materials:
        if not m.use_nodes or m.name in ck.EMIT or m.name.startswith("st_"): continue
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not b: continue
        b.inputs["Coat IOR"].default_value = 1.38; b.inputs["Coat Roughness"].default_value = .12; b.inputs["Coat Weight"].default_value = dict(eye=1., tooth=.25).get(m.name, 0.); b.inputs["Specular IOR Level"].default_value = .38
        if m.name == "shell": b.inputs["Specular IOR Level"].default_value = .15
        if m.name == "membrane": b.inputs["Transmission Weight"].default_value = 0.; s = peek(m); t = s.n("ShaderNodeBsdfTranslucent"); src = b.inputs["Base Color"].links[0].from_socket; s.l(s.scale(src, 1.25), t.inputs[0]); x = s.n("ShaderNodeMixShader"); x.inputs[0].default_value = .48; o = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"); s.l(b.outputs[0], x.inputs[1]); s.l(t.outputs[0], x.inputs[2]); s.l(x.outputs[0], o.inputs[0])
        if m.name == "sacskin":                                                                                                     # 알주머니 막: 뒤에서 온 빛에 속의 웅크린 그림자가 비친다. 굵은 핏줄과 비스듬한 자리는 덜 비친다
            s = peek(m); v = s.clamp(s.add(s.ramp(s.cell(.13 * u, 1.6)[0], .035, .0), s.mul(s.ramp(s.cell(.050 * u, 1.4)[0], .03, .0), .5))); src = s.mix(v, s.mix(s.noise(.10 * u, 5), lin((190, 150, 122)), lin((150, 100, 84))), lin((74, 18, 20))); s.l(src, b.inputs["Base Color"]); b.inputs["Roughness"].links and m.node_tree.links.remove(b.inputs["Roughness"].links[0]); b.inputs["Roughness"].default_value = .32; b.inputs["Coat Weight"].default_value = .4
            t = s.n("ShaderNodeBsdfTranslucent"); s.l(src, t.inputs[0]); x = s.n("ShaderNodeMixShader"); x.inputs[0].default_value = .5; o = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"); s.l(b.outputs[0], x.inputs[1]); s.l(t.outputs[0], x.inputs[2]); q = s.n("ShaderNodeBsdfTransparent"); q.inputs[0].default_value = (.95, .70, .55, 1); lw = s.n("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35; y = s.n("ShaderNodeMixShader"); s.l(s.mul(s.ramp(lw.outputs["Facing"], .80, .15), s.add(1., s.mul(v, -.85)), .60), y.inputs[0]); s.l(x.outputs[0], y.inputs[1]); s.l(q.outputs[0], y.inputs[2]); s.l(y.outputs[0], o.inputs[0])
        if m.name not in ("body", "wall"): continue
        s = peek(m); w = s.ramp(s.add(s.mul(s.attr("damp"), .80), s.var(s.noise(.09 * ru, 5, dist=.8, off=31), 1.5)), .38, .78); s.l(s.mul(w, .45 if m.name == "wall" else .75 if u < 3 else .60 if u < 5 else .22), b.inputs["Coat Weight"]); src = b.inputs["Base Color"].links[0].from_socket; col = s.mix(w, src, s.scale(src, .62)); rl = b.inputs["Roughness"].links[0].from_socket; s.l(s.fmix(s.mul(w, .6), rl, .30), b.inputs["Roughness"])
        if m.name == "wall": s.l(col, b.inputs["Base Color"]); continue
        ao = s.n("ShaderNodeAmbientOcclusion", samples=6, inside=True); ao.inputs["Distance"].default_value = .06 * ru; thin = s.ramp(ao.outputs["AO"], .30, .75); s.l(s.mul(thin, s.add(.45, s.mul(s.attr("raw"), -.34))), b.inputs["Subsurface Weight"]); b.inputs["Subsurface Radius"].default_value = (1., .35, .22); b.inputs["Subsurface Scale"].default_value = .022 * ru
        if bpy.data.materials.get("soil"):                                                                                         # 하이브·첨탑: 재가 흘러내린 자국, 그을음, 작은 숨구멍 떼
            fl = s.add(1., s.mul(s.attr("wet"), -1.)); a1, a2 = s.noise(.075 * u, 5, (1, 1, .09), .3, off=51), s.noise(.045 * u, 5, (1, 1, .07), .3, off=53); col = s.mix(s.mul(s.ramp(a1, .52, .70), fl, .50), col, lin((182, 176, 164))); col = s.mix(s.mul(s.ramp(a2, .55, .72), fl, .62), col, lin((50, 43, 40)))
            hole = s.mul(s.ramp(s.cell(.085 * u, .8)[2], .17, .10), s.ramp(s.noise(.55 * u, 3, off=55), .50, .60), fl); col = s.mix(s.mul(hole, .92), col, lin((22, 11, 10)))
        g = s.attr("glow"); ru = u ** .62 * (1.25 if u > 5 else 1.); e = fcell(s, flow(s, .20 * ru, 2.6, False, 11.), 1.7)[0]; e2 = fcell(s, flow(s, .075 * ru, 2.4, False, 13.), 1.5)[0]; br = s.mul(s.ramp(s.noise(.16 * ru, 4, off=33), .44, .62), s.add(1., s.mul(s.attr("crust"), -.85))); v = s.clamp(s.add(s.ramp(e, .015, .002), s.mul(s.ramp(e2, .011, .001), .45))); halo = s.clamp(s.add(s.ramp(e, .10, .0), s.mul(s.ramp(e2, .08, .0), .4))); on = s.mul(s.ramp(g, .15, .60), br)
        wide = s.clamp(s.add(s.ramp(e, .085, .0), s.mul(s.ramp(e2, .06, .0), .55))); col = s.mix(s.mul(s.clamp(s.add(s.ramp(e, .030, .004), s.mul(s.ramp(e2, .022, .002), .6))), on, .38), s.mix(s.mul(wide, on, .26), col, lin((76, 86, 82))), lin((44, 82, 78))) if deep else s.mix(s.mul(halo, on, .80), col, lin((9, 20, 20)));      # deep = 살갗 밑에서 번져 비치는 핏줄
        s.l(col, b.inputs["Base Color"]); b.inputs["Emission Color"].default_value = (*lin((40, 190, 168)), 1); s.l(s.mul(v, on, s.ramp(s.noise(.05 * ru, 4, off=37), .36, .62), (.09 if deep else 1.15) * teal), b.inputs["Emission Strength"])
    m = bpy.data.materials.get("sacglow")
    if m:
        m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); [m.node_tree.links.remove(l) for k in ("Base Color", "Emission Color", "Emission Strength") for l in list(b.inputs[k].links)]; b.inputs["Base Color"].default_value = (.30, .08, .05, 1); b.inputs["Emission Color"].default_value = (1., .46, .26, 1); b.inputs["Emission Strength"].default_value = 1.1
    m = bpy.data.materials.get("st_slime")
    if m:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        for k, v in {"Base Color": (.90, .86, .74, 1), "Roughness": .05, "IOR": 1.33, "Transmission Weight": 1., "Coat Weight": .0}.items(): b.inputs[k].default_value = v

# 토착(감염 전): 사는 곳의 흙빛, 핏줄이 덜 비치고 마르다
PAL["bare0"] = {**PAL["bare"], "skin": ("pelt", dict(base=(138, 124, 110), alt=(98, 87, 79), hot=(122, 98, 88), vein=(82, 70, 74), pale=(186, 168, 142), dark=(58, 44, 38), rough=.86, veins=.18, flake=.4, fold=.6, scratch=.3)), "wet": ((112, 62, 58), (64, 26, 28), (44, 14, 20)), "raw": ((112, 66, 58), (74, 40, 38), (48, 22, 26))}
# 조각하는 결의 세기(몸 크기 S에 곱하는 m): mus 힘살, ven 핏줄 돋음, wart 혹. wr 관절 주름 배율, poly 다각형 비늘 배율
SHAPE = dict(bare0=dict(mus=.011, wr=1., ven=.0, wart=.004, poly=1.), shell=dict(mus=.008, wr=.8, ven=.0, wart=.006, poly=.5), wing=dict(mus=.010, wr=1.2, ven=.003, wart=.003, poly=.6), bare=dict(mus=.014, wr=1., ven=.003, wart=.007, poly=.8), long=dict(mus=.006, wr=.6, ven=.0, wart=.0, poly=.0), root=dict(lip=2., mus=.018, wr=.4, ven=.0, wart=.012, poly=.0), voice=dict(mus=.011, wr=1., ven=.004, wart=.0, poly=.25), hive=dict(lip=3., mus=.010, wr=.5, ven=.006, wart=.014, poly=1.2))
