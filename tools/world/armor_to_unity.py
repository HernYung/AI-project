"""강화복 모형과 정비대를 Unity로 옮긴다: python armor_to_unity.py <강화복 ship 폴더> <1인칭 팔 fbx> <정비대 굽기 폴더>. 색·결은 jpg, orm은 금속·가림·매끈함 mask(절반 크기)."""
import sys, os, shutil
from PIL import Image
suit, arms, dock = sys.argv[1:4]; root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World"); A = f"{root}/Characters/power_suit"; B = f"{root}/Props/armor_dock"; [os.makedirs(d, exist_ok=True) for d in (A, B)]
def sheet(src, dst):
    for k in ("color", "normal"): Image.open(f"{src}_{k}.png").convert("RGB").save(f"{dst}_{k}.jpg", quality=92, subsampling=0)
    o = Image.open(f"{src}_orm.png").convert("RGB"); o = o.resize((o.width // 2, o.height // 2), Image.BOX); ao, r, m = o.split(); Image.merge("RGBA", (m, ao, m, r.point(lambda v: 255 - v))).save(f"{dst}_mask.png")
for n in ("Body", "Arms", "L1", "L2"): sheet(f"{suit}/Suit_{n}", f"{A}/Suit_{n}"); shutil.copy(f"{suit}/Suit_{n}_emit.png", f"{A}/Suit_{n}_emit.png")
for f in ("Suit.fbx", "Suit_Anim.fbx", "Suit.json", "Suit_Screen.png"): shutil.copy(f"{suit}/{f}", f"{A}/{f}")
shutil.copy(arms, f"{A}/Suit_Arms_fp.fbx"); sheet(f"{dock}/kit_dock", f"{B}/kit_dock"); [shutil.copy(f"{dock}/{f}", f"{B}/{f}") for f in ("dock.fbx", "dock.json")]; print("옮김")
