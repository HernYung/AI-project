"""모든 소리를 만든다: python build.py [모듈 이름] [열쇠의 일부]. 결과: game/Assets/World/Audio/<갈래>/이름_번호.wav|ogg.
반복 소리와 생물 소리는 ogg(용량), 나머지는 wav. 다 만든 뒤 table.py가 sounds.json(크기·거리·동시 수)을 쓴다."""
import os, re, sys, subprocess, importlib, time
import numpy as np
from scipy.io import wavfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "game", "Assets", "World", "Audio"))
MODULES = ("weapons", "impacts", "machines", "body", "creatures", "ambience", "feel")

def ogg(path, q):
    """압축하면 최대치가 조금 넘친다. 풀어 보고 넘친 만큼 줄여 다시 쓴다."""
    ch = 1 if q.ndim == 1 else q.shape[1]
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", str(ch), "-i", "-", "-c:a", "libvorbis", "-q:a", "6", path], input=q.astype("<i2").tobytes(), check=True)
        top = np.abs(np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4")).max()
        if top <= 10 ** (-.95 / 20): return
        q = np.round(q * (10 ** (-1.1 / 20) / top))

def writer(only=""):
    def out(key, k, x, loop=False):
        x = np.atleast_2d(x); os.makedirs(os.path.dirname(f"{ROOT}/{key}"), exist_ok=True); path = f"{ROOT}/{key}_{k + 1}"; r = np.random.default_rng(1)
        q = np.round(x.T * 32767 + (r.random(x.T.shape) - r.random(x.T.shape)) * .5).clip(-32768, 32767).astype("<i2")
        if loop or key.startswith("creature"): ogg(path + ".ogg", q)
        else: wavfile.write(path + ".wav", 48000, q[:, 0] if len(x) == 1 else q)
    if only:  # 고른 것만 쓴다
        full = out; out = lambda key, k, x, loop=False: full(key, k, x, loop) if re.search(only, key) else None
    return out

def run(job):
    t = time.time(); importlib.import_module(job[0]).build(writer(job[1])); return f"{job[0]} {time.time() - t:.0f}초"

if __name__ == "__main__":
    names = [sys.argv[1]] if len(sys.argv) > 1 else MODULES; only = sys.argv[2] if len(sys.argv) > 2 else ""
    for m in names: print(run((m, only)), flush=True)  # 한 번에 하나씩: 같은 PC의 다른 일이 메모리를 쓴다
