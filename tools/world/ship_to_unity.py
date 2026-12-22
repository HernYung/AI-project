"""ship_build.py 결과와 텍스처를 Unity 폴더로 옮긴다. 색은 손대지 않는다(물들이기 없음).
사용: python ship_to_unity.py 부품폴더 kit폴더 조립폴더 Screens.png game/Assets/World/Props/ship
- <세트>_color.jpg, _normal.jpg: 4096, 품질 95. _mask.png: 2048, R 금속성, G 가림(AO), A 매끈함(1 - 거칠기).
- ship_hull.fbx, ship_kit.fbx, Source~/ship.json"""
import sys, os, io, json, struct, shutil
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
SRC, KIT, BUILD, SCREENS, OUT = sys.argv[1:6]; os.makedirs(OUT + "/Source~", exist_ok=True)


def glb_images(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); base = 28 + n; out = {}
    for im in j["images"]:
        v = j["bufferViews"][im["bufferView"]]; at = base + v.get("byteOffset", 0); out[im["name"].split("_")[0]] = Image.open(io.BytesIO(b[at:at + v["byteLength"]]))
    return out["Color"], out["NormalGL"], out["ORM"]


def save(name, color, normal, orm):
    color.convert("RGB").save(f"{OUT}/{name}_color.jpg", quality=95, subsampling=0); normal.convert("RGB").save(f"{OUT}/{name}_normal.jpg", quality=95, subsampling=0)
    o, r, m = orm.convert("RGB").resize((2048, 2048), Image.BOX).split(); Image.merge("RGBA", (m, o, m, r.point(lambda v: 255 - v))).save(f"{OUT}/{name}_mask.png"); print(name, color.size)


for n in ("bow", "mid", "stern", "tower", "pod", "turret", "hab", "leg"): save(n, *glb_images(f"{SRC}/{n}/{n}.glb"))
for n in ("kit_wall", "kit_deck", "kit_prop", "kit_heavy"): save(n, *(Image.open(f"{KIT}/{n}_{k}.png") for k in ("color", "normal", "orm")))
Image.open(SCREENS).convert("RGB").save(f"{OUT}/Screens.png")
for f in ("ship_hull.fbx", "ship_kit.fbx"): shutil.copy(f"{BUILD}/{f}", f"{OUT}/{f}")
shutil.copy(f"{BUILD}/ship.json", f"{OUT}/Source~/ship.json")
