# sound design for the 10s demo, numpy only. impact lands on frame 180.
import numpy as np, wave, sys

SR = 48000; DUR = 10.0; N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(3)
IMP = (180 - 1) / 30.0
out = np.zeros((N, 2))

def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if lo: g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi: g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))

def norm(x):
    return x / (np.max(np.abs(x)) + 1e-9)

def add(sig, pan=0.0, gain=1.0):
    pan = np.broadcast_to(pan, sig.shape)
    out[:, 0] += sig * gain * np.sqrt((1 - pan) / 2)
    out[:, 1] += sig * gain * np.sqrt((1 + pan) / 2)

after = np.clip(t - IMP, 0, None)
pre = (t < IMP)

# low drone, fades in, ducks at the hit
dr = sum(np.sin(2 * np.pi * 55 * k * t + k) / k for k in range(1, 7))
dr = norm(band(dr, 0, 380)) * np.clip(t / 1.8, 0, 1) * np.where(pre, 1.0, 0.55)
add(dr, 0, 0.16)

# whoosh that follows the light bar left to right
wh = norm(band(rng.standard_normal(N), 300, 2800)) * np.exp(-((t - 2.0) / 1.1) ** 2)
add(wh, np.clip((t - 0.2) / 4.0 * 2 - 1, -1, 1), 0.16)

# riser into the hit
rs_t = np.clip((t - 3.3) / (IMP - 3.3), 0, 1) * pre
ph = 2 * np.pi * np.cumsum(150 * (8 ** rs_t)) / SR
riser = 0.6 * np.sin(ph) + 0.6 * norm(band(rng.standard_normal(N), 2500, 12000))
riser *= rs_t ** 2.6
add(riser, 0, 0.22)

# impact: pitch dropping sub + noise crack
fsub = 110 * np.exp(-after * 6) + 38
sub = np.sin(2 * np.pi * np.cumsum(fsub) / SR) * np.exp(-after * 2.0) * (~pre)
crack = norm(band(rng.standard_normal(N), 0, 3500)) * np.exp(-after * 16) * (~pre)
add(sub, 0, 0.95); add(crack, 0, 0.5)

# pad chord after the hit
pad = np.zeros(N)
for f in (110.0, 164.81, 220.0, 246.94, 261.63, 329.63):
    pad += np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t + 0.5)
pad = norm(band(pad, 0, 1800)) * np.clip((t - IMP - 0.1) / 1.4, 0, 1)
add(pad, 0, 0.10)

# sparkles for the chrome sheen
spark = np.zeros(N)
for st, f in ((6.65, 1318.5), (6.95, 1760.0), (7.25, 2637.0), (7.6, 1975.5)):
    a = np.clip(t - st, 0, None)
    spark += np.sin(2 * np.pi * f * t) * np.exp(-a * 5) * (t >= st)
add(spark, np.sin(t * 3) * 0.6, 0.05)

# reverb: exponential noise tail, stereo
L = int(SR * 2.2); it = np.arange(L) / SR
ir = rng.standard_normal((L, 2)) * np.exp(-it * 3.0)[:, None]
ir /= np.sqrt((ir ** 2).sum(0))
wet = np.zeros_like(out)
M = 1 << int(np.ceil(np.log2(N + L)))
for ch in range(2):
    wet[:, ch] = np.fft.irfft(np.fft.rfft(out[:, ch], M) * np.fft.rfft(ir[:, ch], M), M)[:N]
mix = out + 0.35 * wet

mix = np.tanh(1.4 * mix) / np.tanh(1.4)
mix *= np.clip((DUR - t) / 0.7, 0, 1)[:, None]
mix = mix / np.max(np.abs(mix)) * 0.89

path = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'
with wave.open(path, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes())
print('wrote', path)
