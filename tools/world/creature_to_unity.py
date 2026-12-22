"""creature_kit의 save()가 쓴 생물 하나를 Unity 폴더로 옮긴다. 사용: python creature_to_unity.py 출력폴더 이름
결과: game/Assets/World/Creatures/<이름>/{이름}.fbx, .json, _color.jpg, _normal.jpg, _mask.png(R 금속, G 가림, A 매끈함. 절반 크기)"""
import sys, os, shutil, json
from PIL import Image
SRC, name = sys.argv[1:3]; OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Creatures", name))
need = [f"{name}{e}" for e in (".fbx", ".json", "_color.png", "_orm.png", "_normal.png")]; miss = [f for f in need if not os.path.exists(f"{SRC}/{f}")]
if miss: sys.exit(f"없는 파일: {miss}")
J = json.load(open(f"{SRC}/{name}.json", encoding="utf8")); lack = [c for c in ("Idle", "Hit", "Death") if c not in J["clips"]]
if lack: print("주의: 빠진 동작", lack)
os.makedirs(OUT, exist_ok=True); im = lambda k: Image.open(f"{SRC}/{name}_{k}.png").convert("RGB")
im("color").save(f"{OUT}/{name}_color.jpg", quality=92, subsampling=0); im("normal").save(f"{OUT}/{name}_normal.jpg", quality=92, subsampling=0)
o = im("orm"); o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{OUT}/{name}_mask.png")
for e in (".fbx", ".json"): shutil.copy(f"{SRC}/{name}{e}", f"{OUT}/{name}{e}")
print(name, J["triangles"], "삼각형", J["bones"], "뼈", list(J["clips"]), round(sum(os.path.getsize(f"{OUT}/{f}") for f in os.listdir(OUT)) / 1e6, 1), "MB →", OUT)
