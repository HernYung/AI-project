import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fp_kit import *
"""주인공 시점 물건(갈래 fp)을 한 번 켤 때 여러 개 이어서 만들고 1인칭 그림까지 낸다.
사용: bash gb.sh fp_build.py 출력폴더 이름[,이름…]|all 크기(0 = 굽지 않고 색만, 1 = 정한 크기) [again = 끝난 것도 다시]
물건은 fp_visor.py(투구 테두리), fp_gear.py(단말기, 지도), fp_props.py(소품), fp_cockpit.py(조종석)의 ALL = {이름: (만드는 함수, 그림 함수, 텍스처 크기)}"""
import importlib, gc
ALL = {}
for f in ("fp_visor", "fp_gear", "fp_props", "fp_cockpit"):
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), f + ".py")): ALL.update(importlib.import_module(f).ALL)
A = sys.argv[sys.argv.index("--") + 1:]; OUT, names, mode = A[0], list(ALL) if A[1] == "all" else A[1].split(","), int(A[2]); bake = gk._bake
for n in names:
    f, look, size = ALL[n]; size = 0 if mode == 0 else size if mode == 1 else mode; out = f"{OUT}/{n}"; mark = f"{out}/done_{size}"
    if size and os.path.exists(mark) and "again" not in A: print("G 건너뜀", n); continue
    try:
        t = time.time(); start(); sk.PAL.clear(); sk.PAL.update(PAL0); gk._bake = bake if size else flat; P, kw, mo, info = f(); kw = dict(kw); kw["points"] = {k: tuple(v) for k, v in (kw.get("points") or {}).items()}
        finish(n, P, out, size=size, **kw); mk.write(out, n, mo, info)
        for m in bpy.data.materials:
            if m.name not in sk.PAL and m.name != n: tint(m)
        look(n, out, mo); open(mark, "w").close(); print("G 완료", n, round(time.time() - t), "초")
    except Exception: traceback.print_exc()
    gc.collect()
