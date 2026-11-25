"""Combine Midnight Take with frame-synchronized, unpitched retail cartridge cues.
Run capture_record.py and compose.py first. The edit maps editorial seconds
to source frames in the 800-samples/frame retail capture. Writes a stereo
PCM master and a JSON cue sheet with the in-game sound events.
"""

import json
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CAPTURE = HERE.parent / "capture"
SECTIONS = json.loads((HERE.parent / "timeline.json").read_text())
SR = 48000
SPF = 800


def read(p):
    with wave.open(str(p)) as f:
        assert (
            f.getsampwidth() == 2 and f.getnchannels() == 2 and f.getframerate() == SR
        )
        return (
            np.frombuffer(f.readframes(f.getnframes()), "<i2")
            .reshape(-1, 2)
            .astype("f8")
            / 32768
        )


music = read(HERE / "score.wav")
cap = read(CAPTURE / "audio.wav")
manifest = json.loads((CAPTURE / "manifest.json").read_text())
cues = manifest["apu_cues"]
fx = np.zeros_like(music)
duck = np.zeros(len(music))
gains = {
    "launch": 0.53,
    "wall": 0.47,
    "pickup": 0.62,
    "bank": 0.69,
    "ready": 0.39,
    "steal": 0.78,
    "drain": 0.77,
    "brake": 0.53,
    "win": 0.72,
}
dips = {
    "launch": 1.35,
    "wall": 0.70,
    "pickup": 1.30,
    "bank": 2.3,
    "ready": 0.65,
    "steal": 2.8,
    "drain": 2.5,
    "brake": 1.2,
    "win": 2.35,
}
logs = []
for cut in SECTIONS:
    secs, frames = map(np.array, zip(*cut))
    chosen = [
        (i, c) for i, c in enumerate(cues) if frames[0] <= c["frame"] < frames[-1]
    ]
    for row, (i, cue) in enumerate(chosen):
        name = cue["name"]
        frame = cue["frame"]
        second = np.interp(frame, frames, secs)
        fr = frame * SPF
        # Stop before the next hardware event or cut. Use the true source
        # sample rate even when the pictured rat is editorially slowed.
        nextframe = cues[i + 1]["frame"] if i + 1 < len(cues) else len(cap) // SPF
        srcend = min(nextframe, int(frames[-1]), frame + 55)
        original = cap[fr : srcend * SPF]
        loud = np.max(np.abs(original), axis=1) > 0.0013
        if not loud.any():
            continue
        srcend = min(len(original), np.flatnonzero(loud)[-1] + round(0.005 * SR))
        wavelet = original[:srcend].copy()
        nextcut = secs[-1]
        if row + 1 < len(chosen):
            nextcut = min(nextcut, np.interp(chosen[row + 1][1]["frame"], frames, secs))
        length = min(len(wavelet), round((nextcut - second) * SR))
        wavelet = wavelet[:length]
        if length < 8:
            continue
        attack = min(round(0.0007 * SR), length // 3)
        release = min(round(0.004 * SR), length // 3)
        wavelet[:attack] *= np.linspace(0, 1, attack)[:, None]
        wavelet[-release:] *= np.linspace(1, 0, release)[:, None]
        start = round(second * SR)
        end = start + length
        fx[start:end] += wavelet * gains[name]
        # Musical sidechain in dB, used only around the priority sound.
        hold = end - min(round(0.025 * SR), length // 5)
        down = round(0.017 * SR)
        up = round((0.10 if name in ("bank", "drain", "win", "steal") else 0.060) * SR)
        env = np.interp(
            np.arange(start - down, end + up),
            [start - down, start, hold, end + up],
            [0, dips[name], dips[name], 0],
        )
        duck[start - down : end + up] = np.maximum(env, duck[start - down : end + up])
        logs.append(
            {
                "frame": frame,
                "name": name,
                "trailer_time": round(second, 5),
                "duration": round(length / SR, 4),
            }
        )
pre = music * np.exp(-duck[:, None] * np.log(10) / 20) + fx
gain_db = 2.0
raw = pre * 10 ** (gain_db / 20)
# Rounded soft knee with a true-peak safety margin. At nominal gains it
# engages only at isolated collisions of a loud cartridge cue with the score.
knee = 0.84
ceiling = 0.92
mag = np.abs(raw)
master = np.where(
    mag <= knee,
    raw,
    np.sign(raw)
    * (knee + (ceiling - knee) * np.tanh(np.maximum(mag - knee, 0) / (ceiling - knee))),
)
pcm = np.rint(master * 32767).astype("<i2")
with wave.open(str(HERE / "master.wav"), "wb") as f:
    f.setparams((2, 2, SR, 0, "NONE", "not compressed"))
    f.writeframes(pcm.tobytes())
print(
    f"{len(master)} frames; {len(logs)} cartridge cues; sample peak {20 * np.log10(abs(master).max()):.2f} dBFS; knee engaged {100 * np.mean(mag > knee):.4f}%"
)
(HERE / "cue-sheet.json").write_text(json.dumps(logs, indent=2) + "\n")
