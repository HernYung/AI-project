"""GLB 기본색 텍스처에서 네온·생체광 색을 골라 발광 맵을 만들고 GLB에 넣는다. Blender 없이 돈다.

사용: python3 glb_emission.py <입력.glb> <출력.glb> <발광.png> <색 목록> [--strength 3] [--recolor crimson]
  색 목록: cyan,magenta,violet,teal,amber 중 쉼표로. 모델 도장 색과 겹치는 색은 빼야 한다
          (예: 노란 도장 트럭에 amber를 넣으면 차체 전체가 빛난다).
  --recolor crimson: 연분홍으로 빠진 생체 색을 진홍으로 되돌린다(청록·보라 발광부는 그대로).

발광 PNG는 Unity 재질의 Emission Map에 따로 쓰려고 함께 저장한다.
"""
import sys, json, struct, io, argparse
import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("png"); ap.add_argument("colors")
ap.add_argument("--strength", type=float, default=3.0)
ap.add_argument("--recolor", default="")
a = ap.parse_args()

raw = open(a.src, "rb").read()
assert raw[:4] == b"glTF"
off = 12; chunks = []
while off < len(raw):
    ln, ty = struct.unpack("<II", raw[off:off + 8]); chunks.append((ty, raw[off + 8:off + 8 + ln])); off += 8 + ln
J = json.loads(chunks[0][1]); BIN = bytearray(chunks[1][1])

def img_bytes(ii):
    bv = J["bufferViews"][J["images"][ii]["bufferView"]]
    o = bv.get("byteOffset", 0); return bytes(BIN[o:o + bv["byteLength"]])

mat = J["materials"][0]
bc_tex = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
bc_img = J["textures"][bc_tex]["source"]
im = Image.open(io.BytesIO(img_bytes(bc_img))).convert("RGB")
rgb = np.asarray(im).astype(np.float32) / 255
hsv = np.asarray(im.convert("HSV")).astype(np.float32) / 255
H, S, Vv = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]

def hue_in(lo, hi): return (H >= lo) & (H <= hi) if lo <= hi else (H >= lo) | (H <= hi)
# (색상 시작, 끝, 최소 채도, 최소 밝기). AI 텍스처의 발광부는 빛이 구워져 채도가 낮고 면적이 작다.
rules = {"cyan": (165, 210, 0.2, 0.35), "teal": (145, 190, 0.2, 0.3), "magenta": (290, 340, 0.25, 0.35),
         "violet": (250, 295, 0.2, 0.3), "amber": (28, 48, 0.6, 0.78),
         "pale_cyan": (150, 225, 0.06, 0.55)}  # 생체 알주머니처럼 옅게 빛나는 청록
mask = np.zeros(H.shape, np.float32)
for c in a.colors.split(","):
    lo, hi, smin, vmin = rules[c]
    m = hue_in(lo, hi) & (S >= smin) & (Vv >= vmin)
    # 경계를 부드럽게: 밝을수록 강하게
    mask = np.maximum(mask, m * np.clip((Vv - vmin) / (1 - vmin + 1e-6) * 1.5 + 0.3, 0, 1))
mimg = Image.fromarray((mask * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1.2))
mask = np.asarray(mimg).astype(np.float32) / 255

if a.recolor == "crimson":
    keep = mask > 0.15
    hs = H.copy(); s2 = S.copy(); v2 = Vv.copy()
    sel = ~keep & ~hue_in(140, 300)
    # 색상은 원(0°=360°)이라 가까운 쪽으로 돌려 섞는다
    dh = (352 - hs[sel] + 180) % 360 - 180
    hs[sel] = (hs[sel] + 0.75 * dh) % 360
    s2[sel] = np.clip(s2[sel] * 1.9 + 0.18, 0, 1)
    v2[sel] = v2[sel] * 0.62
    new = Image.fromarray(np.stack([hs / 360 * 255, s2 * 255, v2 * 255], -1).astype(np.uint8), "HSV").convert("RGB")
    buf = io.BytesIO(); new.save(buf, "JPEG", quality=90)
    bv = J["bufferViews"][J["images"][bc_img]["bufferView"]]
    # 새 기본색은 버퍼 끝에 붙이고 bufferView를 갈아 끼운다
    while len(BIN) % 4: BIN.append(0)
    J["bufferViews"].append({"buffer": 0, "byteOffset": len(BIN), "byteLength": len(buf.getvalue())})
    BIN += buf.getvalue(); J["images"][bc_img]["bufferView"] = len(J["bufferViews"]) - 1
    J["images"][bc_img]["mimeType"] = "image/jpeg"
    rgb = np.asarray(new).astype(np.float32) / 255

emis = (rgb * mask[..., None] * 1.2).clip(0, 1)
eimg = Image.fromarray((emis * 255).astype(np.uint8))
eimg.save(a.png, optimize=True)
buf = io.BytesIO(); eimg.save(buf, "PNG", optimize=True); data = buf.getvalue()
while len(BIN) % 4: BIN.append(0)
J["bufferViews"].append({"buffer": 0, "byteOffset": len(BIN), "byteLength": len(data)})
BIN += data
J["images"].append({"bufferView": len(J["bufferViews"]) - 1, "mimeType": "image/png", "name": "emission"})
J["textures"].append({"source": len(J["images"]) - 1, "sampler": J["textures"][bc_tex].get("sampler", 0)})
for m in J["materials"]:
    # 같은 기본색 텍스처를 쓰는 재질에만 건다(속 슈트·피스톤 같은 덧붙인 재질은 빼고)
    if m.get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index") != bc_tex: continue
    m["emissiveTexture"] = {"index": len(J["textures"]) - 1}
    m["emissiveFactor"] = [1.0, 1.0, 1.0]
    m.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {"emissiveStrength": a.strength}
ext = J.setdefault("extensionsUsed", [])
if "KHR_materials_emissive_strength" not in ext: ext.append("KHR_materials_emissive_strength")
while len(BIN) % 4: BIN.append(0)
J["buffers"][0]["byteLength"] = len(BIN)
js = json.dumps(J, separators=(",", ":")).encode()
while len(js) % 4: js += b" "
outb = b"glTF" + struct.pack("<II", 2, 12 + 8 + len(js) + 8 + len(BIN))
outb += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(BIN), 0x004E4942) + bytes(BIN)
open(a.dst, "wb").write(outb)
print("EMIT", a.dst, "lit %.2f%%" % (100 * (mask > 0.2).mean()), "size", len(outb))
