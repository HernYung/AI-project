"""gear_kit.finish()가 쓴 것 하나를 Unity 폴더로 옮긴다. 사용: python gear_to_unity.py 출력폴더 이름 갈래(arms|hands|base|supply|field|tools|wear|mods|parts|robots|living|build|hive|landmarks|people|fp|vehicles)
결과: game/Assets/World/Props/gear/<갈래>/<이름>/{이름}.fbx, _color.jpg, _normal.jpg, _mask.png(R 금속, G 가림, A 매끈함)"""
import sys, os, shutil
from PIL import Image
SRC, name, cat = sys.argv[1:4]; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/gear", cat, name); os.makedirs(OUT, exist_ok=True)
im = lambda k: Image.open(f"{SRC}/{name}_{k}.png").convert("RGB")
im("color").save(f"{OUT}/{name}_color.jpg", quality=92, subsampling=0); im("normal").save(f"{OUT}/{name}_normal.jpg", quality=92, subsampling=0)
o = im("orm"); r, m = None, None; o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{OUT}/{name}_mask.png")
shutil.copy(f"{SRC}/{name}.fbx", f"{OUT}/{name}.fbx"); [shutil.copy(f"{SRC}/{name}.motion.json", OUT) for _ in [0] if os.path.exists(f"{SRC}/{name}.motion.json")]; print(name, round(sum(os.path.getsize(f"{OUT}/{f}") for f in os.listdir(OUT)) / 1e6, 1), "MB")
