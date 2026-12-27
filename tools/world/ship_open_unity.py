"""구운 가구를 Unity 폴더로 옮긴다: python ship_open_unity.py <굽기 폴더> [2]. 색·결은 jpg, orm은 금속·가림·매끈함 mask(절반 크기)."""
import sys, os, shutil
from PIL import Image
a = sys.argv[1]; n = sys.argv[2] if len(sys.argv) > 2 else ""; d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/ship")
for k in ("color", "normal"): Image.open(f"{a}/kit_open{n}_{k}.png").convert("RGB").save(f"{d}/kit_open{n}_{k}.jpg", quality=93, subsampling=0)
o = Image.open(f"{a}/kit_open{n}_orm.png").convert("RGB"); o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{d}/kit_open{n}_mask.png")
shutil.copy(f"{a}/ship_open{n}.fbx", f"{d}/ship_open{n}.fbx"); shutil.copy(f"{a}/ship_open{n}.json", f"{d}/Source~/ship_open{n}.json"); print("옮김")
