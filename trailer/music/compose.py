"""Midnight Take — original Rat Bastards trailer cue, 18 bars at 120 BPM.
Usage: python compose.py   Requires Python 3 and NumPy. All voices are synthesized.
"""

import wave
from pathlib import Path

import numpy as np

SR = 48000
BEAT = 0.5
BAR = 4 * BEAT
END = 18 * BAR
N = round(END * SR)
rng = np.random.default_rng(0x524154)
TAU = 2 * np.pi
mix = np.zeros((N, 2), dtype=np.float64)
room = np.zeros_like(mix)
echo = np.zeros_like(mix)


def times(duration):
    return np.arange(round(duration * SR), dtype=np.float64) / SR


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def edge(t, attack, hold, release):
    return np.minimum(1, t / max(attack, 0.0001)) * np.exp(
        -np.maximum(0, t - hold) / release
    )


def phase(f, t, bend=0, vt=0):
    # A short pitch scoop and player-like delayed vibrato.
    shape = 1 + bend * np.exp(-t / 0.029)
    if vt:
        shape = shape + vt * np.sin(TAU * 5.4 * t) * np.minimum(1, t / 0.16) ** 2
    return TAU * f * np.cumsum(shape) / SR


def put(a, s, level, pan=0, space=0, repeat=0):
    start = round(a * SR)
    end = min(N, start + len(s))
    if end <= start or start < 0:
        return
    stereo = (
        s[: end - start, None]
        * level
        * np.array([np.sqrt((1 - pan) * 0.5), np.sqrt((1 + pan) * 0.5)])
    )
    mix[start:end] += stereo
    if space:
        room[start:end] += space * stereo
    if repeat:
        echo[start:end] += repeat * stereo


def noise(t, low, high, colour=1):
    # Windowed, filtered noise for the drum head, wire and kitchen-metal voices.
    n = len(t)
    spectrum = np.fft.rfft(rng.normal(size=n))
    f = np.fft.rfftfreq(n, 1 / SR)
    response = (1 - np.exp(-((f / max(1, low)) ** 4))) * np.exp(
        -((f / high) ** (2 * colour))
    )
    x = np.fft.irfft(spectrum * response, n)
    return x / (np.sqrt(np.mean(x * x)) + 1e-8)


def bass(a, n, d, v=1, grace=0):
    t = times(d + 0.13)
    f = hz(n)
    p = phase(f, t, grace + 0.018)
    env = edge(t, 0.0035, d, 0.025) * (0.70 + 0.30 * np.exp(-t / 0.105))
    # Woody muted attack, nearly triangular CGB wave body over a sine fundamental.
    s = np.sin(p) + 0.27 * np.sin(2 * p + 0.18) * np.exp(-t / 0.28)
    s += 0.24 * np.sin(3 * p + 0.07) * np.exp(-t / 0.19) + 0.10 * np.sin(
        5 * p
    ) * np.exp(-t / 0.085)
    s += 0.14 * np.sin(8 * p + 0.95 * np.sin(2 * p)) * np.exp(-t / 0.026)
    put(a, np.tanh(s * 1.35) * env, 0.67 * v, pan=-0.025, space=0.024)


def reed(a, n, d, v=1, pan=0.09, grace=-0.022, reg=0):
    t = times(d + 0.16)
    p = phase(hz(n), t, grace, 0.003)
    # Duty-pulse harmonic series, deliberately band limited and reed-like.
    duty = 0.27 + 0.032 * np.sin(2.2 * TAU * t)
    s = np.zeros_like(t)
    for k in range(1, min(13, int(15000 / hz(n))) + 1):
        s += (
            np.sin(k * p + 0.19 * k)
            * np.sin(np.pi * k * duty)
            / (k**1.14)
            * np.exp(-k * (0.045 + 0.045 * (1 - np.exp(-t / 0.12))))
        )
    env = edge(t, 0.009, d, 0.035) * (0.72 + 0.28 * np.exp(-t / 0.15))
    s = 0.83 * s + 0.17 * np.sin(p + 0.45 * np.sin(2 * p) * np.exp(-t / 0.08))
    put(a, env * s, 0.44 * v, pan, space=0.155, repeat=0.12 if reg else 0.055)


def key(a, n, d, v=1, pan=-0.30, soft=0):
    t = times(d + 0.26)
    p = phase(hz(n), t)
    mod = (1.45 if not soft else 0.65) * np.exp(-t / 0.10) * np.sin(2 * p + 0.31)
    s = (
        np.sin(p + mod)
        + 0.24 * np.sin(2 * p + 0.3) * np.exp(-t / 0.22)
        + 0.09 * np.sin(3.995 * p) * np.exp(-t / 0.17)
    )
    env = edge(t, 0.004, d, 0.055) * (0.4 + 0.6 * np.exp(-t / 0.16))
    put(a, s * env, 0.30 * v, pan, space=0.25, repeat=0.12 if soft else 0)


def chord(a, notes, d, v=1, soft=0):
    for j, n in enumerate(notes):
        key(
            a + j * 0.004,
            n,
            d,
            v * (1 - 0.07 * j),
            [-0.41, -0.14, 0.28, 0.47][j % 4],
            soft,
        )


def pad(a, notes, d, v=0.5):
    t = times(d + 0.43)
    for j, n in enumerate(notes):
        p = phase(hz(n), t)
        s = np.sin(p) + 0.17 * np.sin(2 * p) + 0.12 * np.sin(3 * p)
        env = edge(t, 0.13, d, 0.094) * (0.9 + 0.1 * np.sin(TAU * (2.8 + j * 0.07) * t))
        put(a, s * env, 0.17 * v, -0.54 + 0.30 * j, space=0.28)


def kick(a, v=1, long=False):
    t = times(0.53 if long else 0.32)
    f = 48 if long else 53
    p = TAU * (f * t + 95 * 0.033 * (1 - np.exp(-t / 0.033)))
    body = np.sin(p) * np.exp(-t / (0.15 if long else 0.078))
    beater = noise(t, 560, 2900) * np.exp(-t / 0.011) * 0.13
    put(a, (body + beater) * np.minimum(1, t / 0.0015), 0.77 * v, space=0.025)


def snare(a, v=1, ghost=False):
    t = times(0.18 if ghost else 0.29)
    env = np.minimum(1, t / 0.0011)
    wire = noise(t, 780, 8300, 2) * np.exp(-t / (0.033 if ghost else 0.063)) * 0.28
    head = (
        np.sin(TAU * (165 * t + 4 * 0.6 * (1 - np.exp(-t / 0.036))))
        * np.exp(-t / 0.06)
        * 0.50
    )
    stick = np.sin(TAU * 935 * t) * np.exp(-t / 0.005) * 0.4
    put(
        a,
        (wire + head + stick) * env,
        0.60 * v,
        -0.055,
        space=0.17 if not ghost else 0.10,
    )


def hat(a, v=1, opened=False, pan=0.24):
    t = times(0.27 if opened else 0.115)
    ch = noise(t, 4800, 13600) * 0.55
    for f in (3239, 5783, 8207):
        ch += np.sin(TAU * f * t) * 0.10
    env = np.minimum(1, t / 0.0012) * np.exp(-t / (0.082 if opened else 0.017))
    put(a, ch * env, 0.25 * v, pan, space=0.085)


def tap(a, v=1, pan=-0.55):
    t = times(0.19)
    s = np.sin(TAU * 721 * t) * np.exp(-t / 0.027) + 0.42 * np.sin(
        TAU * 1633 * t
    ) * np.exp(-t / 0.018)
    s += 0.24 * np.sin(TAU * 2295 * t) * np.exp(-t / 0.008) + 0.10 * noise(
        t, 850, 4400
    ) * np.exp(-t / 0.010)
    put(a, s * np.minimum(1, t / 0.0015), 0.27 * v, pan, space=0.18)


def rush(a, d, v=0.60):
    t = times(d)
    env = (t / d) ** 2 * np.minimum(1, (d - t) / 0.035)
    s = (
        noise(t, 1700, 7800) * env * 0.29
        + np.sin(TAU * (88 * t + 100 * t * t / d)) * env * 0.17
    )
    put(a, s, v, -0.03, 0.10)


def fall(a, d, v):
    t = times(d)
    p = TAU * hz(53) * (0.255 * (1 - np.exp(-t / 0.255)) + 0.09 * t)
    env = edge(t, 0.005, d - 0.13, 0.025) * np.exp(-t / 0.59)
    s = (
        np.sin(p)
        + 0.33 * np.sin(3 * p)
        + 0.13 * np.sin(5 * p)
        + 0.14 * noise(t, 450, 3500) * np.exp(-t / 0.08)
    )
    put(a, s * env, 0.56 * v, -0.09, space=0.13)


# Harmonic spine. Upper voices keep an identifiable semitone counterline.
C = (51, 58, 62, 67)
AB = (51, 55, 60, 67)
FM = (53, 56, 60, 63)
G = (53, 59, 62, 68)
EB = (51, 55, 62, 65)
F6 = (53, 56, 62, 67)
voicings = [C, C, C, AB, FM, G, C, EB, AB, G, C, G, FM, AB, G, C, C, (51, 57, 62, 67)]
roots = [36, 36, 36, 32, 29, 31, 36, 31, 32, 31, 36, 31, 29, 32, 31, 36, 36, 36]

# Low-footprint cold open: bass pickup, three identifiable "sneaking" notes.
kick(0, 0.95, True)
bass(0, 36, 0.41, 0.98)
bass(0.76, 43, 0.13, 0.67)
bass(1.22, 46, 0.20, 0.62)
key(0.36, 67, 0.10, 0.72, 0.34, 1)
key(0.88, 68, 0.13, 0.68, -0.21, 1)
reed(1.53, 67, 0.22, 0.68, 0.03, -0.028, 1)
bass(2, 36, 0.42, 0.86)
bass(2.82, 39, 0.13, 0.64)
bass(3.27, 42, 0.11, 0.74)
bass(3.51, 43, 0.14, 0.83)
tap(2.25, 0.72)
tap(2.63, 0.43, 0.34)
snare(3.50, 0.65)
hat(3.76, 0.62, True)
chord(2.49, (51, 58, 62), 0.16, 0.60, 1)
rush(3.69, 0.29, 0.60)


# Different bass transcriptions and swung metallic rhythms for each phrase.
def drum_bar(b, energy, kind):
    a = 2 * b
    for idx in [0, 6, 10] if kind == 0 else [0, 7, 10] if kind == 1 else [0, 3, 8, 14]:
        kick(a + idx * 0.125, energy * (1 if idx in (0, 8) else 0.72))
    for idx in (4, 12):
        snare(a + idx * 0.125 + 0.007, energy * (0.90 if idx == 4 else 1))
    if kind == 1:
        snare(a + 1.386, 0.35 * energy, True)
    if kind == 2:
        snare(a + 0.886, 0.39 * energy, True)
    for i in range(8):
        delay = 0.013 if i % 2 else 0
        hat(
            a + i * 0.25 + delay,
            energy * ([0.63, 0.36, 0.51, 0.40, 0.65, 0.39, 0.48, 0.52][i]),
            i == 7 and kind != 0,
        )
    for idx in [3, 11] if kind == 0 else [5, 13] if kind == 1 else [3, 10, 15]:
        tap(
            a + idx * 0.125 + 0.012,
            energy * (0.49 if idx != 15 else 0.34),
            -0.51 if idx < 8 else 0.41,
        )


def walking(b, patt):
    for off, trans, d, v in patt:
        bass(2 * b + 0.125 * off, roots[b] + trans, d, v)


A = [
    (0, 0, 0.27, 0.92),
    (3, 12, 0.10, 0.63),
    (6, 7, 0.17, 0.78),
    (9, 0, 0.23, 0.83),
    (12, 10, 0.16, 0.72),
    (15, 7, 0.10, 0.58),
]
B = [
    (0, 0, 0.34, 0.92),
    (4, 7, 0.13, 0.60),
    (6, 12, 0.19, 0.76),
    (9, 3, 0.13, 0.69),
    (11, 7, 0.18, 0.82),
    (14, 10, 0.17, 0.71),
]
D = [
    (0, 0, 0.26, 0.97),
    (3, 7, 0.09, 0.67),
    (5, 12, 0.10, 0.61),
    (7, 10, 0.13, 0.68),
    (8, 0, 0.17, 0.88),
    (11, 7, 0.18, 0.79),
    (14, 11, 0.13, 0.78),
]
for b in (*range(2, 10), 12, 13, 14):
    e = 0.85 if b < 6 else 0.96 if b < 10 else 1
    drum_bar(b, e, (b - 2) % 3)
    walking(b, [A, B, D, A, B, D, B, D][(b - 2) % 8])
    ch = voicings[b]
    for step, length, vel in (
        [(2, 0.14, 0.62), (10, 0.13, 0.49)]
        if b % 2 == 0
        else [(2, 0.12, 0.59), (7, 0.10, 0.49), (13, 0.14, 0.55)]
    ):
        chord(2 * b + step * 0.125 + 0.012, ch, length, vel * e)


# The hook: short-short-long answers, a blue fifth, and a chromatic getaway.
def line(b, notes, level=1):
    for step, pitch, dur, accent in notes:
        reed(
            BAR * b + step * 0.125 + (0.010 if step % 4 == 2 else 0),
            pitch,
            dur,
            accent * level,
            0.12 if b % 2 == 0 else 0.05,
            -0.021 if dur < 0.31 else -0.037,
            1,
        )


line(
    2,
    [
        (2, 67, 0.13, 0.86),
        (5, 70, 0.14, 0.82),
        (8, 72, 0.28, 0.95),
        (13, 66, 0.12, 0.69),
        (14, 67, 0.15, 0.86),
    ],
)
line(3, [(2, 63, 0.19, 0.86), (6, 62, 0.13, 0.73), (8, 60, 0.31, 0.94)])
line(
    4,
    [
        (2, 65, 0.13, 0.86),
        (5, 68, 0.14, 0.81),
        (8, 72, 0.29, 0.96),
        (13, 70, 0.11, 0.80),
        (15, 68, 0.11, 0.73),
    ],
)
line(
    5,
    [
        (1, 67, 0.17, 0.89),
        (4, 65, 0.14, 0.73),
        (7, 62, 0.17, 0.84),
        (11, 59, 0.27, 0.91),
    ],
)
line(
    6,
    [
        (0, 72, 0.32, 0.97),
        (5, 75, 0.14, 0.77),
        (7, 74, 0.14, 0.8),
        (10, 72, 0.21, 0.86),
        (14, 67, 0.12, 0.80),
    ],
)
line(
    7,
    [
        (2, 70, 0.25, 0.85),
        (5, 67, 0.14, 0.78),
        (8, 63, 0.31, 0.88),
        (13, 65, 0.12, 0.77),
        (15, 67, 0.11, 0.81),
    ],
)
line(
    8,
    [
        (1, 68, 0.23, 0.85),
        (4, 72, 0.15, 0.80),
        (7, 75, 0.20, 0.9),
        (11, 77, 0.16, 0.77),
        (14, 75, 0.14, 0.82),
    ],
)
line(
    9,
    [
        (0, 74, 0.32, 0.93),
        (5, 71, 0.14, 0.76),
        (8, 68, 0.24, 0.86),
        (12, 67, 0.16, 0.81),
    ],
)
for b in (6, 7, 8):
    pad(2 * b, voicings[b][1:], 1.24, 0.39)
rush(19.28, 0.58, 0.63)
# Pull the soundtrack under the drain. Filtered wobble and pan taps decay into air.
fall(20, 0.78, 0.92)
kick(20, 0.67, True)
tap(20.37, 0.75, 0.48)
key(20.94, 58, 0.17, 0.63, -0.48, 1)
key(21.31, 57, 0.13, 0.40, 0.39, 1)
bass(22.00, 31, 0.33, 0.58)
tap(22.30, 0.57)
key(22.61, 59, 0.12, 0.6, 0.43, 1)
bass(23.01, 38, 0.13, 0.53)
key(23.26, 62, 0.12, 0.59, -0.21, 1)
tap(23.52, 0.56, 0.45)
hat(23.63, 0.55)
hat(23.76, 0.53, True)
rush(23.57, 0.42, 0.68)
# Comeback. The motif answers a third higher and breaks away in triplets.
line(
    12,
    [
        (0, 65, 0.19, 0.91),
        (3, 68, 0.13, 0.83),
        (6, 72, 0.33, 0.96),
        (12, 70, 0.13, 0.78),
        (14, 68, 0.16, 0.84),
    ],
)
line(
    13,
    [
        (1, 68, 0.16, 0.90),
        (4, 72, 0.16, 0.85),
        (7, 75, 0.22, 1),
        (12, 74, 0.17, 0.93),
        (15, 72, 0.10, 0.84),
    ],
)
line(
    14,
    [
        (0, 71, 0.28, 0.94),
        (4, 74, 0.12, 0.80),
        (6, 77, 0.23, 0.96),
        (11, 74, 0.13, 0.86),
        (13, 71, 0.13, 0.83),
        (15, 68, 0.09, 0.77),
    ],
)
for b in (12, 13, 14):
    pad(2 * b, voicings[b][1:], 1.62, 0.49 if b < 14 else 0.67)
kick(30, 0.85, True)
bass(30, 31, 0.23, 0.93)
tap(30.13, 0.69)
snare(30.385, 0.66)
chord(30, (53, 59, 65), 0.17, 0.65)
for j, p in enumerate([55, 60, 63, 67, 70, 74, 75]):
    t = 30.50 + j / 6
    key(t, p, 0.115, 0.98, -0.44 + 0.13 * j)
    if j >= 3:
        reed(t, p, 0.110, 0.70, 0.1, -0.01)
for t, v in ((30.50, 0.62), (30.84, 0.48), (31.17, 0.73), (31.50, 0.86)):
    snare(t, v, t < 31.0)
bass(30.5, 36, 0.25, 0.97)
bass(31, 43, 0.22, 0.86)
bass(31.5, 48, 0.20, 0.89)
reed(31.5, 79, 0.19, 0.97, 0.09, -0.02, 1)
rush(31.53, 0.37, 0.77)
# Title cadence, with a beat of negative space before the final chord.
for t, p, lead, volume in (
    (32, 36, 72, 1.03),
    (32.38, 39, 75, 0.86),
    (32.76, 43, 79, 0.92),
):
    kick(t, volume * 0.87, t == 32)
    bass(t, p, 0.21, volume)
    reed(t, lead, 0.18, volume * 0.82, 0.12, -0.016)
    chord(t, (51, 55, 62), 0.12, 0.53)
snare(33, 0.77)
tap(33.25, 0.54, 0.51)
reed(33.25, 74, 0.21, 0.88, -0.04, -0.03)
bass(33.5, 31, 0.17, 0.79)
chord(33.5, (53, 59, 62), 0.16, 0.56)
kick(34, 0.93, True)
bass(34, 36, 0.72, 1.04)
chord(34, (51, 55, 57, 62), 0.56, 0.95)
key(34.008, 72, 0.46, 0.97, 0.22)
reed(34, 72, 0.50, 0.87, 0.06, -0.038)
pad(34, (48, 55, 63, 69), 0.65, 0.70)
hat(34, 0.55, True)
tap(34, 0.45, -0.39)
# Compose a short stereo room and one lightly filtered dotted delay using only
# sends. Dry sub and kick stay centered. Tails stay below the gameplay layer.
for delay, gain, pan in (
    (0.017, 0.25, 0),
    (0.034, 0.23, 1),
    (0.052, 0.20, 0),
    (0.071, 0.19, 1),
    (0.101, 0.15, 1),
    (0.141, 0.12, 0),
    (0.194, 0.09, 1),
    (0.26, 0.07, 0),
    (0.34, 0.05, 1),
    (0.45, 0.033, 0),
    (0.57, 0.020, 1),
):
    d = round(SR * delay)
    sig = room[:-d, ::-1] if pan else room[:-d]
    mix[d:] += gain * sig
for delay, gain in ((0.1875, 0.39), (0.375, 0.17)):
    d = round(delay * SR)
    mix[d:] += gain * echo[:-d, ::-1]
# A short bus falloff before the drain and flourish gives both cuts a clean accent.
for begin, end in ((19.91, 20), (31.91, 32)):
    a, b = round(begin * SR), round(end * SR)
    mix[a:b] *= np.linspace(1, 0.13, b - a)[:, None]
# Soft knees and a preserved 5 dB digital-peak reserve for cartridge effects.
mix = np.tanh(mix * 0.94)
mix *= 10 ** (-5 / 20) / np.max(np.abs(mix))
mix[round(35.76 * SR) :] *= np.linspace(1, 0, N - round(35.76 * SR))[:, None]
mix[-240:] = 0
pcm = np.clip(np.rint(mix * 32767), -32768, 32767).astype("<i2")
dest = Path(__file__).resolve().with_name("score.wav")
with wave.open(str(dest), "wb") as out:
    out.setnchannels(2)
    out.setsampwidth(2)
    out.setframerate(SR)
    out.writeframes(pcm.tobytes())
print(f"{dest}: {len(pcm) / SR:.3f}s, {SR} Hz, stereo PCM16")
for start, stop in (
    (0, 4),
    (4, 12),
    (12, 20),
    (20, 24),
    (24, 30.5),
    (30.5, 32),
    (32, 36),
):
    block = mix[round(start * SR) : round(stop * SR)]
    print(
        f"{start:>4.1f}-{stop:>4.1f}  stereo RMS {20 * np.log10(np.sqrt(np.mean(block**2))):.1f} dBFS"
    )
