"""구운 감압실 부품을 Unity로 옮긴다: python airlock_to_unity.py <굽기 폴더>. 색·결은 jpg, orm은 금속·가림·매끈함 mask(절반 크기)."""
import sys, os, shutil
from PIL import Image
a = sys.argv[1]; d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/airlock"); os.makedirs(d, exist_ok=True)
for k in ("color", "normal"): Image.open(f"{a}/kit_lock_{k}.png").convert("RGB").save(f"{d}/kit_lock_{k}.jpg", quality=93, subsampling=0)
o = Image.open(f"{a}/kit_lock_orm.png").convert("RGB"); o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{d}/kit_lock_mask.png")
shutil.copy(f"{a}/airlock.fbx", f"{d}/airlock.fbx"); shutil.copy(f"{a}/airlock.json", f"{d}/airlock.json"); print("옮김")
