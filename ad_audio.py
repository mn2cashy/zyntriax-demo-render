# soundtrack for the 20s zyntriax ad, numpy only, synced to ad.py frame numbers
import numpy as np, wave, sys

SR = 48000; DUR = 20.0; N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(5)
out = np.zeros((N, 2))
fs = lambda f: (f - 1) / 30.0  # frame -> seconds

def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = np.ones_like(f)
    if lo: g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi: g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))

def place(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= N: return
    n = min(len(sig), N - i)
    out[i:i + n, 0] += sig[:n] * gain * np.sqrt((1 - pan) / 2)
    out[i:i + n, 1] += sig[:n] * gain * np.sqrt((1 + pan) / 2)

def env_t(n): return np.arange(n) / SR

def kick():
    tt = env_t(int(0.45 * SR)); f = 45 + 110 * np.exp(-tt * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7)

def clap():
    tt = env_t(int(0.25 * SR))
    return band(rng.standard_normal(len(tt)), 900, 6000) * np.exp(-tt * 22) * 0.9

def hat():
    tt = env_t(int(0.06 * SR))
    return band(rng.standard_normal(len(tt)), 7000, 0) * np.exp(-tt * 70)

def pluck(freq, dur=0.22, bright=6):
    tt = env_t(int(dur * SR))
    s = sum(np.sin(2 * np.pi * freq * k * tt) / k * np.exp(-tt * bright * k * 0.6) for k in range(1, 6))
    return s * np.exp(-tt * 9) * np.minimum(tt / 0.003, 1)

def bass(freq, dur):
    tt = env_t(int(dur * SR))
    s = np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(4 * np.pi * freq * tt) + 0.15 * np.sin(6 * np.pi * freq * tt)
    return s * np.minimum(tt / 0.005, 1) * np.exp(-tt * 2.5)

def whoosh(dur=0.5):
    n = int(dur * SR); tt = env_t(n)
    w = band(rng.standard_normal(n), 400, 5000) * np.sin(np.pi * tt / dur) ** 2
    return w

def boom(len_s=2.5):
    tt = env_t(int(len_s * SR)); f = 38 + 95 * np.exp(-tt * 6)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.8)
    crack = band(rng.standard_normal(len(tt)), 0, 4000) * np.exp(-tt * 14)
    return sub + 0.5 * crack

def riser(dur):
    n = int(dur * SR); tt = env_t(n); x = tt / dur
    ph = 2 * np.pi * np.cumsum(120 * (10 ** x)) / SR
    r = 0.5 * np.sin(ph) + 0.7 * band(rng.standard_normal(n), 2500, 12000)
    return r * x ** 2.5

# ---- intro: riser into the Z landing ----
IMP1 = fs(72); IMP2 = fs(528)
place(riser(IMP1 - 0.1), 0.1, 0.22)
place(whoosh(1.6), IMP1 - 1.5, 0.18)
place(boom(), IMP1, 0.9)
for i in range(8):  # wordmark letters popping
    place(pluck(880 * 2 ** ([0, 3, 7, 10, 12, 10, 7, 12][i] / 12), 0.12, 10), fs(84 + i * 3), 0.10, -0.6 + i * 0.17)

# ---- beat: 120 bpm from frame 120 until the whip back at frame 502 ----
BPM = 120; beat = 60 / BPM
B0 = fs(120); B1 = fs(502)
roots = [110.0, 87.31, 130.81, 98.0]          # A F C G
chords = [[220, 261.63, 329.63], [174.61, 220, 261.63], [261.63, 329.63, 392], [196, 246.94, 293.66]]
nb = int((B1 - B0) / beat)
for k in range(nb):
    at = B0 + k * beat; bar = (k // 4) % 4
    place(kick(), at, 0.75)
    if k % 2 == 1: place(clap(), at, 0.32)
    place(hat(), at + beat / 2, 0.09, 0.3)
    for h in range(2):
        place(bass(roots[bar] / 2, beat / 2 * 0.95), at + h * beat / 2, 0.30)
    if k >= 4:  # arp joins after the first bar
        for s16 in range(4):
            note = chords[bar][(k * 4 + s16) % 3] * 2
            place(pluck(note, 0.18, 7), at + s16 * beat / 4, 0.055, 0.4 * np.sin(k + s16))

# sustained pad under the beat
pad = np.zeros(N)
for k in range(int((B1 - B0) / (4 * beat)) + 1):
    a = B0 + k * 4 * beat; b = min(a + 4 * beat, B1)
    i0, i1 = int(a * SR), int(b * SR)
    tt = t[i0:i1] - a
    seg = sum(np.sin(2 * np.pi * f * tt) for f in chords[k % 4])
    seg *= np.minimum(tt / 0.3, 1) * np.minimum((b - a - tt) / 0.3, 1)
    pad[i0:i1] += seg
pad = band(pad, 0, 1500)
place(pad / (np.max(np.abs(pad)) + 1e-9), 0, 0.07)

# ---- camera whips + pops synced to the scene ----
for f in (112, 208, 354, 446):
    place(whoosh(0.45), fs(f), 0.20, 0.0)
place(whoosh(0.7), fs(500), 0.26, 0.0)
POPS = [130, 145, 160, 178, 214, 226, 241, 256, 271, 364, 372, 384, 396, 458, 473, 486]
for i, f in enumerate(POPS):
    place(pluck(1318.5 if i % 2 else 1760, 0.15, 9), fs(f + 6), 0.07, 0.3 * (-1) ** i)

# ---- outro: riser, final hit as the logo lands, sparkle on the url ----
place(riser(IMP2 - fs(502)), fs(502), 0.2)
place(boom(3.0), IMP2, 0.95)
for i, f in enumerate((1318.5, 1760, 2637, 1975.5)):
    place(pluck(f, 0.6, 3), fs(540) + i * 0.12, 0.06, -0.4 + i * 0.25)
tail = np.zeros(N); i0 = int(IMP2 * SR)
tt = t[i0:] - IMP2
tail[i0:] = sum(np.sin(2 * np.pi * f * tt) for f in (110, 164.81, 220, 277.18, 329.63)) * np.minimum(tt / 0.8, 1)
place(band(tail, 0, 1600) / 5, 0, 0.12)

# ---- reverb + master ----
Lr = int(SR * 1.8); it = np.arange(Lr) / SR
ir = rng.standard_normal((Lr, 2)) * np.exp(-it * 3.5)[:, None]; ir /= np.sqrt((ir ** 2).sum(0))
M = 1 << int(np.ceil(np.log2(N + Lr)))
wet = np.stack([np.fft.irfft(np.fft.rfft(out[:, c], M) * np.fft.rfft(ir[:, c], M), M)[:N] for c in range(2)], 1)
mix = out + 0.22 * wet
mix = np.tanh(1.5 * mix / (np.max(np.abs(mix)) + 1e-9)) / np.tanh(1.5)
mix *= np.clip((DUR - t) / 0.8, 0, 1)[:, None]
mix = mix / np.max(np.abs(mix)) * 0.89

path = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'
with wave.open(path, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes())
print('wrote', path)
