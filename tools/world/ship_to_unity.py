"""ship_build.py 결과와 텍스처를 Unity 폴더로 옮긴다. 배와 소품의 색은 손대지 않는다. 차량만 흰 도장을 배 색조로 누른다.
사용: python ship_to_unity.py 부품폴더 kit폴더 조립폴더 Screens.png game/Assets/World/Props/ship [차량GLB폴더 차량조립폴더]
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
    indoor = .4 if name.startswith(("kit_", "prop_")) else 1                             # 닫힌 실내에는 하늘빛이 고르게 차지 않는다. 가림 값을 눌러 등불만 남긴다
    color.convert("RGB").save(f"{OUT}/{name}_color.jpg", quality=95, subsampling=0); normal.convert("RGB").save(f"{OUT}/{name}_normal.jpg", quality=95, subsampling=0)
    o, r, m = orm.convert("RGB").resize((2048, 2048), Image.BOX).split(); Image.merge("RGBA", (m, o.point(lambda v: int(v * indoor)), m, r.point(lambda v: 255 - v))).save(f"{OUT}/{name}_mask.png"); print(name, color.size)


for n in ("bow", "mid", "stern", "tower", "pod", "turret", "hab", "leg"): save(n, *glb_images(f"{SRC}/{n}/{n}.glb"))
for n in ("kit_wall", "kit_deck", "kit_prop", "kit_heavy", "kit_deco", "prop_suit", "prop_tank", "prop_console", "prop_doorpad"): save(n, *(Image.open(f"{KIT}/{n}_{k}.png") for k in ("color", "normal", "orm")))
Image.open(SCREENS).convert("RGB").save(f"{OUT}/Screens.png")
for f in ("ship_hull.fbx", "ship_kit.fbx"): shutil.copy(f"{BUILD}/{f}", f"{OUT}/{f}")
shutil.copy(f"{BUILD}/ship.json", f"{OUT}/Source~/ship.json")
if len(sys.argv) > 7:
    for n in ("rover", "strider", "scout"):
        c, no, orm = glb_images(f"{sys.argv[6]}/{n}.glb"); r, g, b = c.convert("RGB").split(); save("veh_" + n, Image.merge("RGB", [ch.point(lambda v, k=k: int(255 * (v / 255) ** 1.25 * k)) for ch, k in ((r, .58), (g, .575), (b, .51))]), no, orm)   # 흰 도장을 배의 바랜 올리브 회색 쪽으로 눌러 함께 서 있어도 뜨지 않게
    shutil.copy(f"{sys.argv[7]}/vehicles.fbx", f"{OUT}/vehicles.fbx"); shutil.copy(f"{sys.argv[7]}/vehicles.json", f"{OUT}/Source~/vehicles.json")
