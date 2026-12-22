"""귀 대신 숫자로 본다: 최대치, 잘림, 어택 시간, 길이, 대역 분포, 무게중심, 음량(LUFS 근사), 맑은 음의 비율(삑 소리 위험), 이음매. 스펙트로그램도 모아 그린다.
사용: python check.py <무늬(예: ../../game/Assets/World/Audio/weapon/*)> [그림.png]"""
import sys, os, glob, subprocess
import numpy as np
from scipy import signal as sg
from scipy.io import wavfile

SR = 48000
BANDS = ((20, 80), (80, 250), (250, 1000), (1000, 4000), (4000, 9000), (9000, 20000))

def stereo(path): return "/ambience/" in path.replace("\\", "/")
def looped(path): return "_loop" in path or stereo(path)

def load(path):
    if path.endswith(".wav"): return wavfile.read(path)[1].astype(float) / 32768
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-"], capture_output=True).stdout, "<f4").astype(float); return x.reshape(-1, 2) if stereo(path) else x

def kweight(x): return sg.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], sg.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0), axis=0)

def loudness(x):
    """0.4초 창의 가장 큰 값(순간 음량). 더 짧은 소리도 0.4초로 나눈다: 귀도 짧은 소리를 작게 듣는다."""
    y = kweight(x) ** 2; y = y.sum(1) if y.ndim > 1 else y; w = int(.4 * SR); c = np.cumsum(np.r_[0, y]); top = c[-1] if len(y) <= w else np.max(c[w:] - c[:-w]); return -.691 + 10 * np.log10(top / w + 1e-12)

def measure(x, loop=False):
    m = x.mean(1) if x.ndim > 1 else x; e = np.maximum.reduceat(np.abs(m), np.arange(0, len(m), 24)); hi = np.argmax(e >= .9 * e.max()); lo = np.flatnonzero(e[:hi + 1] <= .1 * e.max())
    d = dict(sec=len(m) / SR, peak=20 * np.log10(np.abs(x).max()), clip=int((np.abs(x) > .999).sum()), attack=(hi - (lo[-1] if len(lo) else 0)) * .5, lufs=loudness(x))
    f, p = sg.welch(m, SR, nperseg=min(4096, len(m))); total = p.sum() + 1e-20; d["bands"] = [round(100 * p[(f >= a) & (f < b)].sum() / total) for a, b in BANDS]; d["center"] = (f * p).sum() / total
    q = p[(f > 300) & (f < 12000)]; d["tone"] = np.maximum(q - (sg.medfilt(q, 31) + q.max() * 1e-5) * 6, 0).sum() / total  # 300Hz 위 뾰족한 봉우리에 든 힘의 비율
    if loop: w = int(.05 * SR); d["seam"] = np.abs(x[0] - x[-1]).max() / (np.percentile(np.abs(np.diff(x, axis=0)), 99) + 1e-9); d["step"] = 20 * np.log10((m[-w:].std() + 1e-9) / (m[:w].std() + 1e-9))
    return d

def sheet(paths, png, cols=6, top=16000):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    rows = -(-len(paths) // cols); fig, ax = plt.subplots(rows, cols, figsize=(cols * 3.1, rows * 2.1), squeeze=False)
    for a in ax.flat: a.axis("off")
    for a, p in zip(ax.flat, paths):
        x = load(p); m = x.mean(1) if x.ndim > 1 else x; w = 1024 if len(m) > 12000 else 256; f, t, S = sg.spectrogram(m, SR, "hann", w, int(w * .85) if len(m) < 400000 else w // 2, max(w, 2048)); S = 10 * np.log10(S + 1e-13); a.axis("on"); a.pcolormesh(t, np.maximum(f, 20), S, vmin=S.max() - 70, vmax=S.max(), cmap="magma", shading="auto", rasterized=True); a.set_yscale("log"); a.set_ylim(40, top); a.tick_params(labelsize=6); a.set_title(os.path.basename(p), fontsize=7)
        b = a.twinx(); k = max(1, len(m) // 800); b.plot(np.arange(len(m) // k) * k / SR, np.abs(m[:len(m) // k * k]).reshape(-1, k).max(1), c="cyan", lw=.5); b.set_ylim(0, 3); b.axis("off")
    fig.tight_layout(); fig.savefig(png, dpi=75); plt.close(fig)

def report(paths):
    print(f"{'name':32s}  sec  peak clip attack   LUFS center tone  <80 <250 <1k <4k <9k 9k+  seam")
    for p in paths:
        d = measure(load(p), looped(p)); name = "/".join(p.replace("\\", "/").split("/")[-2:]); print(f"{name:32s} {d['sec']:5.2f} {d['peak']:5.1f} {d['clip']:3d} {d['attack']:6.1f} {d['lufs']:6.1f} {d['center']:6.0f} {d['tone']:4.2f}  " + " ".join(f"{b:3d}" for b in d["bands"]) + (f"  {d['seam']:.2f} {d['step']:+.1f}dB" if "seam" in d else ""))

if __name__ == "__main__":
    found = sorted(q for q in glob.glob(sys.argv[1]) if q.endswith((".wav", ".ogg"))); report(found)
    if len(sys.argv) > 2: sheet(found, sys.argv[2])
