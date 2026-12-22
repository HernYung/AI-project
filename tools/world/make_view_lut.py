"""Blender 미리보기와 같은 화면 색(AgX)을 Unity에서 내는 LUT(1024x32)를 만든다. 블렌더에서 정한 그림체가 게임에서도 그대로 보이게 하려는 것.
사용: blender -b --factory-startup --python make_view_lut.py -- 출력.png
Unity 쪽 순서: 후처리 노출 -2 EV → Neutral 톤매핑 → 이 LUT(Color Lookup). LUT가 앞 두 단계를 거꾸로 풀고 AgX를 입힌다. RegionBuilder.CreatePostProcessing과 짝이다."""
import bpy, sys
import numpy as np
OUT = sys.argv[-1]; N = 32; EV = -2.0
def curve(x): a, b, c, d, e, f = .2, .29, .24, .272, .02, .3; return (x * (a * x + c * b) + d * e) / (x * (a * x + b) + d * f) - e / f
ws = 1 / curve(5.3); xs = np.concatenate([[0], np.geomspace(1e-5, 5.3 / ws, 200000)]); ys = curve(xs * ws) * ws                       # URP의 NeutralTonemap
s = np.linspace(0, 1, N); lin = np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4); v = np.interp(lin, ys, xs) / 2 ** EV
px = np.ones((N, N * N, 4), np.float32); g, b, r = np.meshgrid(v, v, v, indexing="ij"); px[..., 0] = r.reshape(N, -1); px[..., 1] = g.reshape(N, -1); px[..., 2] = b.reshape(N, -1)
im = bpy.data.images.new("lut", N * N, N, float_buffer=True, alpha=False); im.colorspace_settings.name = "Linear Rec.709"; im.pixels.foreach_set(px.ravel()); im.update()
sc = bpy.context.scene; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "None"; sc.render.dither_intensity = 0; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"; sc.render.image_settings.color_depth = "8"
im.save_render(OUT, scene=sc); print("LUT 최대 입력", v.max().round(2))
