"""human_kit의 save_human()이 쓴 사람 하나를 Unity 폴더로 옮긴다. 사용: python human_to_unity.py 출력폴더 이름 [텍스처를 빌려 쓸 이름]
결과: game/Assets/World/Characters/<이름>/{이름}.fbx, .json, _color.jpg, _normal.jpg, _mask.png(R 금속, G 가림, A 매끈함. 절반 크기).
셋째 인자를 주면 텍스처를 복사하지 않고 json의 "textures"에 그 이름을 적는다(같은 UV를 쓰는 1인칭 몸)."""
import sys, os, shutil, json
from PIL import Image
SRC, name = sys.argv[1:3]; TEX = sys.argv[3] if len(sys.argv) > 3 else None; OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Characters", name))
need = [f"{name}{e}" for e in (".fbx", ".json") + (() if TEX else ("_color.png", "_orm.png", "_normal.png"))]; miss = [f for f in need if not os.path.exists(f"{SRC}/{f}")]
if miss: sys.exit(f"없는 파일: {miss}")
os.makedirs(OUT, exist_ok=True); J = json.load(open(f"{SRC}/{name}.json", encoding="utf8")); J["textures"] = TEX or name; im = lambda k: Image.open(f"{SRC}/{name}_{k}.png").convert("RGB")
if not TEX:
    im("color").save(f"{OUT}/{name}_color.jpg", quality=92, subsampling=0); im("normal").save(f"{OUT}/{name}_normal.jpg", quality=92, subsampling=0)
    o = im("orm"); o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{OUT}/{name}_mask.png")
shutil.copy(f"{SRC}/{name}.fbx", f"{OUT}/{name}.fbx"); json.dump(J, open(f"{OUT}/{name}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print(name, J["triangles"], "삼각형", J["bones"], "뼈", list(J["clips"]), J.get("meshes"), round(sum(os.path.getsize(f"{OUT}/{f}") for f in os.listdir(OUT)) / 1e6, 1), "MB →", OUT)
