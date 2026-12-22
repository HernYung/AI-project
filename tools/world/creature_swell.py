"""creature_kit에 '뼈 부풀리기'를 더한다(도구는 고치지 않는다). 자세에 "뼈*": (a, b, c)를 적으면 그 뼈의 크기가 1+a, 1+b, 1+c배(뼈의 옆, 길이, 옆)가 된다. 끝뼈에만 쓴다.
쓰기: from creature_kit import * 다음에 import creature_swell"""
#ANIM 동작에만 쓰는 파일이라 굽기 열쇠에서 뺀다
import math, creature_kit as K
_solve, _setpose, _save, _now = K.solve, K.setpose, K.save, {}
SWELL = set()
def solve(pose): _now.clear(); _now.update({k[:-1]: v for k, v in pose.items() if k.endswith("*")}); return _solve(pose)
def setpose(G, H, frame=None, last={}):
    _setpose(G, H, frame, last)
    for b in SWELL:
        pb = K.RIG.pose.bones[b]; pb.scale = [1 + x for x in _now.get(b, (0, 0, 0))]
        if frame is not None: pb.keyframe_insert("scale", frame=frame, group=b)
def swell(*names):
    """부풀릴 끝뼈를 등록한다. rig() 다음에 부른다."""
    SWELL.update(names)
def save(*a, **k):
    K.RIG.animation_data.action = None; [setattr(b, "scale", (1, 1, 1)) for b in K.RIG.pose.bones]; return _save(*a, **k)
K.solve, K.setpose, K.save = solve, setpose, save
_clip, _gait = K.clip, K.gait
def clip(name, length, keys, *a, **k):
    """같은 관절의 값 개수가 열쇠마다 달라도 되게 0으로 채운다."""
    n = {}; [n.__setitem__(j, max(n.get(j, 0), len(v))) for _, p in keys for j, v in p.items()]; return _clip(name, length, [(t, {j: tuple(v) + (0,) * (n[j] - len(v)) for j, v in p.items()}) for t, p in keys], *a, **k)
def gait(*a, toe={}, **k):
    """toe {다리: 배율}: 발을 옮길 때 발끝이 처지는 정도. 발가락이 길면 줄여야 땅을 뚫지 않는다."""
    old = K.bake_clip; K.bake_clip = lambda n, L, fn, *r, **q: old(n, L, lambda t: {j: (*v[:4], v[4] * toe[j]) if j in toe else v for j, v in fn(t).items()}, *r, **q)
    try: _gait(*a, **k)
    finally: K.bake_clip = old
TAIL = {}; LIFT = set()
_solve2 = K.solve
def solve(pose):
    """TAIL = {뼈: 땅에서 띄울 높이(m)}: 꼬리 끝이 그 아래로 가면 모자란 만큼 마디를 들어 땅에 눕힌다."""
    R = _solve2(pose)
    for _ in range(8 if LIFT else 0):                                                      # LIFT = {다리}: 짚은 손이 어깨에 너무 가까우면 손을 미는 대신 몸을 든다
        up = 0.
        for n in LIFT:
            c = K.LEGS[n]["c"][K.LEGS[n]["ik"]:]; t = (tuple(pose.get(n, ())) + (0,) * 6)[:6]
            if len(c) > 3 and t[2] < .03 and t[5] == 0: up = max(up, t[2] - (R[1][c[3]].z - K.BONES[c[3]][1].z))
        if up < 5e-4: break
        h = pose.get("Hips@", (0, 0, 0)); pose = {**pose, "Hips@": (h[0], h[1], h[2] + up * 1.3)}; R = _solve2(pose)
    for _ in range(5 if TAIL else 0):
        for b, c in TAIL.items():
            G, H = R[:2]; d = G[b] @ (K.BONES[b][2] - K.BONES[b][1]); f = c - (H[b].z + d.z)
            if f > 1e-3: q = pose.get(b, (0, 0, 0)); pose = {**pose, b: (q[0] - math.degrees(min(.9, f / d.length)), *q[1:])}; R = _solve2(pose)
    return R
K.solve = solve
#END
