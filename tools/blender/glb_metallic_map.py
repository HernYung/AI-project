"""GLB의 금속도·거칠기 텍스처를 Unity URP Lit용 Metallic 맵으로 바꿔 저장한다. Blender 없이 돈다.

glTF: 한 장에 G=거칠기, B=금속도.  Unity URP Lit: R=금속도, A=매끈함(=1-거칠기), Smoothness Source = Metallic Alpha.
FBX는 이 텍스처를 넘기지 못해서 따로 뽑아 재질에 끼운다.

사용: python3 glb_metallic_map.py <입력.glb> <출력_metallic.png> [크기, 기본 1024]
"""
import sys, json, struct, io
import numpy as np
from PIL import Image

raw = open(sys.argv[1], "rb").read()
off = 12; ch = []
while off < len(raw):
    ln, ty = struct.unpack("<II", raw[off:off + 8]); ch.append(raw[off + 8:off + 8 + ln]); off += 8 + ln
J = json.loads(ch[0]); B = ch[1]
pbr = J["materials"][0].get("pbrMetallicRoughness", {})
if "metallicRoughnessTexture" not in pbr:
    sys.exit("금속도·거칠기 텍스처가 없다: " + sys.argv[1])
ii = J["textures"][pbr["metallicRoughnessTexture"]["index"]]["source"]
bv = J["bufferViews"][J["images"][ii]["bufferView"]]; o = bv.get("byteOffset", 0)
im = np.asarray(Image.open(io.BytesIO(B[o:o + bv["byteLength"]])).convert("RGB")).astype(np.float32) / 255
mf = pbr.get("metallicFactor", 1.0); rf = pbr.get("roughnessFactor", 1.0)
metal = np.clip(im[..., 2] * mf, 0, 1); smooth = 1 - np.clip(im[..., 1] * rf, 0, 1)
out = np.zeros(im.shape[:2] + (4,), np.uint8)
out[..., 0] = out[..., 1] = out[..., 2] = (metal * 255).astype(np.uint8)
out[..., 3] = (smooth * 255).astype(np.uint8)
size = int(sys.argv[3]) if len(sys.argv) > 3 else 1024  # 금속·매끈은 1K면 충분하다(용량 4분의 1)
Image.fromarray(out, "RGBA").resize((size, size), Image.LANCZOS).save(sys.argv[2], optimize=True)
print("METAL", sys.argv[2], "금속 평균 %.2f 매끈 평균 %.2f" % (metal.mean(), smooth.mean()))
