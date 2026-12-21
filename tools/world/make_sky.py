"""지구 하늘 사진(CC0 HDR)을 외계 하늘로 바꾼다: 먼지 낀 색, 낮에 비치는 큰 달과 작은 달, 지평선 아래는 안개색.
사용: blender -b --python make_sky.py -- 원본.hdr 결과.hdr 미리보기.jpg
달 방위는 Unity Skybox/Panoramic 기준: u = 0.5 - atan2(z, x) / 2π"""
import bpy, sys, os, math
import numpy as np
src, dst, pv = [os.path.abspath(x) for x in sys.argv[sys.argv.index("--") + 1:][:3]]
im = bpy.data.images.load(src); w, h = im.size; b = np.empty(w * h * 4, "f4"); im.pixels.foreach_get(b); b = b.reshape(h, w, 4).copy(); C = b[..., :3]
U, V = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h); lon, el = (.5 - U) * 2 * math.pi, (V - .5) * math.pi
D = np.stack([np.cos(lon) * np.cos(el), np.sin(el), np.sin(lon) * np.cos(el)], -1)
def unit(az, e): az, e = math.radians(az), math.radians(e); return np.array([math.cos(az) * math.cos(e), math.sin(e), math.sin(az) * math.cos(e)])   # az: +x(동)에서 +z(북)으로
t = np.clip(el / math.radians(50), 0, 1)[..., None]; lum = C.mean(-1, keepdims=True); C = (C * .62 + lum * .38) * ((1 - t) * np.array([1.22, .96, .70]) + t * np.array([1.05, .97, .86]))
sun = unit(-35.9, 37.9)
rng = np.random.default_rng(3)
def moon(C, az, e, r, tint, gain):
    c = unit(az, e); r = math.radians(r); x = np.cross([0, 1, 0], c); x /= np.linalg.norm(x); y = np.cross(c, x); m = D @ c > math.cos(r * 1.02); p = D[m]; px, py = p @ x / math.sin(r), p @ y / math.sin(r); q = px ** 2 + py ** 2; z = np.sqrt(np.clip(1 - q, 0, 1))
    N = px[:, None] * x + py[:, None] * y - z[:, None] * c; f = np.ones(len(px))                                                                         # 달 표면 법선(우리 쪽을 본다)
    for _ in range(90):
        a, bb = rng.uniform(-1, 1, 2); rr = rng.uniform(.02, .16) ** 1.1; d = np.hypot(px - a, py - bb) / rr; f += np.where(d < 1, -.16 * (1 - d ** 4), .10 * np.exp(-((d - 1.1) / .16) ** 2))
    for k in range(5): a = rng.uniform(0, 6.28, 2); fr = 2.2 * 1.7 ** k; f += .10 / (k + 1) * np.sin(px * fr * 2 + a[0] + 1.3 * np.sin(py * fr + a[1]))
    lit = np.clip(N @ sun * 1.1 + .12, 0, 1) ** .8 * np.clip(f, .25, 1.4) ** 2.2 * np.clip((1.0 - np.sqrt(q)) * r / math.radians(.12), 0, 1); haze = np.clip(D[m][:, 1] / .5, .35, 1); C[m] += (lit * gain * haze)[:, None] * np.array(tint); return C
C = moon(C, 118, 27, 7.5, (1.0, .80, .62), .34); C = moon(C, 88, 41, 1.9, (.75, .88, 1.0), .42)
hz = C[(el > 0) & (el < math.radians(4))].mean(0); k = np.clip(el / math.radians(5) + .15, 0, 1)[..., None]; C = C * k + hz * (1 - k)
b[..., :3] = C; o = bpy.data.images.new("o", w, h, float_buffer=True); o.colorspace_settings.name = "Linear Rec.709"; o.pixels.foreach_set(b.ravel().astype("f4")); o.filepath_raw = dst; o.file_format = "HDR"; o.save(); print("SKY 지평선색", hz.round(3))
s = np.clip(b[::4, ::4] * .9, 0, 1) ** (1 / 2.2); s[..., 3] = 1; p = bpy.data.images.new("p", w // 4, h // 4); p.colorspace_settings.name = "Non-Color"; p.pixels.foreach_set(s.ravel().astype("f4")); p.filepath_raw = pv; p.file_format = "JPEG"; p.save()
