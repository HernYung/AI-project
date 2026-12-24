"""함선 AI 목소리: 사람 목소리의 높낮이를 펴고 금속성 울림을 얹는다. 사용: python ship_voice.py 입력 출력.wav 억양(0~1) 금속(0~1) [목표 높이 Hz: 줄마다 같은 높이로 맞춘다]
필요: pyworld, numpy, scipy, soundfile, ffmpeg"""
import subprocess, sys
import numpy as np, pyworld as pw, soundfile as sf
from scipy.signal import butter, sosfiltfilt
src, out, keep, metal = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]); sr = 44100
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).astype(np.float64)
f0, t = pw.harvest(x, sr, f0_floor=110, f0_ceil=420); sp = pw.cheaptrick(x, f0, t, sr); ap = pw.d4c(x, f0, t, sr)
v = f0 > 0; mid = np.exp(np.median(np.log(f0[v]))); base = float(sys.argv[5]) if len(sys.argv) > 5 else mid * .97; g = f0.copy(); g[v] = base * (f0[v] / mid) ** keep  # 억양을 눌러 한 음에 가깝게
y = pw.synthesize(g, sp, ap * .8, sr)[:len(x)]; y = np.pad(y, (0, max(0, len(x) - len(y))))
wet = np.zeros_like(y)  # 짧은 되울림 여러 겹 = 좁은 금속관에서 나는 울림
for ms, a in ((3.1, .5), (5.3, -.42), (8.9, .34), (13.7, -.24)):
    d = int(sr * ms / 1000); wet[d:] += a * y[:-d]
y = y + metal * wet; y = sosfiltfilt(butter(2, [120, 9500], "band", fs=sr, output="sos"), y)
sf.write(out, y / np.abs(y).max() * .84, sr, subtype="PCM_16")
print(out, f"가운데 음 {mid:.0f}Hz, 억양 폭(반음 표준편차) {np.std(12*np.log2(f0[v]/mid)):.2f} -> {np.std(12*np.log2(g[v]/mid)):.2f}, {len(y)/sr:.1f}초")
