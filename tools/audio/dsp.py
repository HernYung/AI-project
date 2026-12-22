"""소리 합성 도구 모음. numpy/scipy만 쓴다. 씨앗은 이름에서 뽑아 다시 돌려도 똑같다.
한 번 나는 소리는 원인→결과 순서(causal) 필터만 쓴다: 앞으로 번지는 울림이 있으면 타격이 물러진다.
반복 소리는 모두 원형(FFT)으로 만들어 이음매가 수학적으로 없다."""
import zlib
import numpy as np
from scipy import signal as sg
from scipy.interpolate import PchipInterpolator

SR = 48000


def rng(name): return np.random.default_rng(zlib.crc32(name.encode()))
def N(sec): return int(round(sec * SR))
def T(n): return np.arange(n) / SR
def db(x): return 10 ** (x / 20)


# ---------- 모양(봉투) ----------
def env(n, pts):
    """[(초, 값)]을 곧은 선으로 잇는다."""
    t, v = zip(*pts); return np.interp(T(n), t, v)

def curve(n, pts):
    """꺾이지 않는 선(단조 3차)."""
    t, v = map(np.array, zip(*pts)); return PchipInterpolator(t, v)(np.clip(T(n), t[0], t[-1]))

def decay(n, t60, attack=0.0):
    t = T(n); e = np.exp(-6.91 * t / t60)
    if attack > 0: u = np.clip(t / attack, 0, 1); e = e * u * u * (3 - 2 * u)
    return e

def wander(n, r, hz):
    """천천히 흔들리는 값(표준편차 1). 원형이다."""
    f = np.fft.rfftfreq(n, 1 / SR); g = (f > 0) / (1 + (f / hz) ** 4); x = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) * g, n); return x / (x.std() + 1e-12)


# ---------- 잡음 ----------
def noise(n, r, slope=0.0, lo=20.0):
    """slope: 옥타브마다 dB. -3 분홍, -6 갈색. 원형이다."""
    f = np.fft.rfftfreq(n, 1 / SR); g = np.where(f > 0, (np.maximum(f, lo) / 1000) ** (slope / 6.02), 0.0); x = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) * g, n); return x / x.std()

def tvnoise(n, r, gain, win=512, loop=False):
    """시간에 따라 스펙트럼이 바뀌는 잡음. gain(t[열], f[행]) -> 진폭 배열."""
    hop = win // 4; w = np.sqrt(sg.get_window("hann", win)); pad = 0 if loop else win; m = int(np.ceil((n + 2 * pad) / hop)); total = m * hop; x = r.standard_normal(total)
    if loop: assert total == n, "반복 소리는 길이가 hop의 배수여야 한다"
    idx = (np.arange(m)[:, None] * hop + np.arange(win)) % total; 
    t = np.arange(m) * hop + win / 2; t = (t % total if loop else np.maximum(t - pad, 0)) / SR; f = np.fft.rfftfreq(win, 1 / SR); out = np.zeros(total)
    for a in range(0, m, 1024): k = slice(a, a + 1024); F = np.fft.rfft((x[idx[k]] * w).astype(np.float32), axis=1); y = np.fft.irfft(F * gain(t[k, None], f[None, :]), win, axis=1) * w / 2; np.add.at(out, idx[k].ravel(), y.ravel())  # 토막 내어 메모리를 아낀다
    return out[pad:pad + n]

def bump(f, c, octaves):
    """가운데 c, 폭(옥타브)의 종 모양."""
    return np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / c) / octaves) ** 2)


# ---------- 필터 ----------
def _sos(kind, fc, order): return sg.butter(order, np.clip(np.array(fc) / (SR / 2), 1e-5, .999), kind, output="sos")
def lp(x, fc, order=2): return sg.sosfilt(_sos("low", fc, order), x)
def hp(x, fc, order=2): return sg.sosfilt(_sos("high", fc, order), x)
def bp(x, a, b, order=2): return sg.sosfilt(_sos("band", (a, b), order), x)

def cfilt(x, fn):
    """반복 소리용 원형 필터. fn(f) -> 배율."""
    n = len(x); return np.fft.irfft(np.fft.rfft(x) * fn(np.fft.rfftfreq(n, 1 / SR)), n)

def conv(x, h, loop=False):
    if not loop: return sg.fftconvolve(x, h)[:len(x)]
    n = len(x); k = np.zeros(n); m = min(n, len(h)); k[:m] = h[:m]; return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(k), n)

def resonate(x, freq, bw, block=96):
    """시간에 따라 움직이는 공명 하나(2극). 직류 이득 1이라 이어 붙이면 성도가 된다."""
    n = len(x); y = np.empty(n); z = np.zeros(2); fa, ba = np.ndim(freq) > 0, np.ndim(bw) > 0
    if not fa and not ba: block = n
    for i in range(0, n, block):
        f = freq[i] if fa else freq; b = bw[i] if ba else bw; q = np.exp(-np.pi * b / SR); c = 2 * q * np.cos(2 * np.pi * min(f, SR * .47) / SR)
        y[i:i + block], z = sg.lfilter([1 - c + q * q], [1, -c, q * q], x[i:i + block], zi=z)
    return y


# ---------- 모달 타격 ----------
def modes(n, bank):
    """bank: [(주파수, t60, 크기)]. 때린 순간 0에서 시작하는 줄어드는 진동의 합."""
    t = T(n); y = np.zeros(n)
    for f, d, a in bank:
        if f < SR * .45: m = min(n, N(d * 1.3) + 2); y[:m] += a * np.sin(2 * np.pi * f * t[:m]) * np.exp(-6.91 * t[:m] / d)
    return y

def contact(sec):
    """부딪히는 힘의 모양(반 사인). 무르거나 무거울수록 길고, 그만큼 높은 소리가 준다."""
    m = max(3, N(sec)); h = np.sin(np.pi * np.arange(m) / (m - 1)); return h / h.sum()

def bank(r, f0, count=10, t60=.1, damp=3000., kind="plate"):
    """재료의 진동 모드. damp보다 높은 모드는 빨리 죽는다. plate 판, bar 막대, shell 껍데기."""
    if kind == "bar": ratio = np.array([1, 2.756, 5.404, 8.933, 13.34, 18.64])[:count]
    elif kind == "plate":
        a = r.uniform(.5, .9); m, k = np.meshgrid(np.arange(1, 7), np.arange(1, 7)); ratio = np.sort((m ** 2 + a * k ** 2).ravel()); ratio = (ratio / ratio[0])[:count]
    else: ratio = 1 + np.cumsum(np.r_[0, r.uniform(.35, .9, count - 1)])
    f = f0 * ratio * (1 + r.normal(0, .02, len(ratio)))
    return [(q, t60 / (1 + (q / damp) ** 1.6) * r.uniform(.7, 1.3), r.uniform(.4, 1) / (1 + i * .25)) for i, q in enumerate(f)]

def strike(n, r, b, touch=.0004, grit=.15):
    """물체를 한 번 때린 소리: 접촉 힘 → 모드 + 접촉 순간의 잡음."""
    y = conv(modes(n, b), contact(touch)); k = min(n, N(max(.004, touch * 6))); c = np.zeros(n); c[:k] = r.standard_normal(k) * np.exp(-6 * np.arange(k) / k)
    return unit(y) + grit * lp(c, min(.35 / touch, 15000))

def scrape(n, r, b, gain, rate=900, touch=.0003, loop=False):
    """긁히는 소리: 작은 돌기에 걸리는 알갱이들이 모드를 때린다. gain = 시간에 따른 빠르기."""
    hit = (r.random(n) < rate / SR * np.clip(gain, 0, 3)) * r.lognormal(0, .7, n) * gain * r.choice([-1, 1], n); return unit(conv(conv(hit, contact(touch), loop), modes(N(.12), b), loop))


# ---------- 알갱이 ----------
def grains(n, r, rate, lo, hi, t60=.004, heavy=1.0, loop=False, kinds=14):
    """흩어진 작은 부딪힘(모래, 부스러기, 불티, 빗방울). rate = 초당 수(배열도 된다), lo~hi = 알갱이 하나의 울림 대역."""
    at = np.flatnonzero(r.random(n) < np.broadcast_to(np.asarray(rate, float) / SR, n)); out = np.zeros(n)
    if len(at) == 0: return out
    amp = r.lognormal(0, heavy, len(at)) * r.choice([-1, 1], len(at)); which = r.integers(0, kinds, len(at))
    for k in range(kinds):
        f = np.exp(r.uniform(np.log(lo), np.log(hi))); d = t60 * r.uniform(.5, 1.6) * (lo / f) ** .3; m = N(d * 1.2) + 8; tt = T(m)
        g = np.sin(2 * np.pi * f * tt + r.uniform(0, 1)) * np.exp(-6.91 * tt / d) * np.clip(tt / .00015, 0, 1) + .5 * r.standard_normal(m) * np.exp(-9 * tt / d)
        x = np.zeros(n); x[at[which == k]] = amp[which == k]; out += conv(x, g, loop)
    return out


# ---------- 울림과 합치기 ----------
def tail_ir(r, sec, t60=.6, dark=2500., echoes=(), pre=0.0):
    """짧은 합성 잔향. 높은 소리가 먼저 죽고, echoes = [(초, 크기, 저역통과)]는 땅이나 벽에서 한 번 돌아온 소리."""
    n = N(sec); x = tvnoise(n, r, lambda t, f: np.exp(-6.91 * t / (t60 / (1 + (f / dark) ** 1.2))) / (1 + (f / (dark * 2)) ** 2), 256); x = x * np.clip((T(n) - pre) / .012, 0, 1); x = x / (np.sqrt((x ** 2).sum()) + 1e-9)
    for at, g, fc in echoes:
        k = N(at); m = min(n - k, 256)
        if m > 8: e = np.zeros(256); e[0] = 1; x[k:k + m] += g * lp(e, fc)[:m] * 3
    return x

def wet(x, ir, amount): y = sg.fftconvolve(x, ir) * amount; y[:len(x)] += x; return y

def mix(*parts):
    """(소리, 크기, 시작 초)를 한 줄로."""
    parts = [p if len(p) == 3 else (*p, 0.0) for p in parts]; y = np.zeros(max(len(x) + N(at) for x, _, at in parts))
    for x, g, at in parts: k = N(at); y[k:k + len(x)] += x * g
    return y

def unit(x): return x / (np.abs(x).max() + 1e-12)
def level(x): return x / (x.std() + 1e-12)
def drive(x, k): return np.tanh(unit(x) * k) / np.tanh(k)

def finish(x, fade=.03, floor=-62):
    """직류를 빼고, 앞뒤 조용한 곳을 자르고, 끝을 부드럽게 줄이고, 최대치를 -1dB에 맞춘다."""
    x = hp(unit(x), 22); a = np.abs(x); m = a.max(); first = np.flatnonzero(a > m * .004)[0]; last = np.flatnonzero(a > m * db(floor))[-1]; x = x[max(0, first - N(.0006)):last + N(fade)].copy()
    k = min(N(fade), len(x) // 2); x[-k:] *= .5 + .5 * np.cos(np.pi * np.arange(k) / k); x[:24] *= np.linspace(0, 1, min(24, len(x))); return unit(x) * db(-1)

def finish_loop(x):
    """원형 소리: 직류만 빼고 최대치를 맞춘다. 끝과 처음을 건드리지 않는다. 여러 줄이면 스테레오."""
    x = np.stack([cfilt(c, lambda f: (f > 0) / np.sqrt(1 + (22 / np.maximum(f, .1)) ** 4)) for c in np.atleast_2d(x)]); return x / np.abs(x).max() * db(-1)
