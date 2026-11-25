"""Match each engine SFX stream to nonzero samples from the emulated CGB APU."""

import argparse
import hashlib
import json
import re
import tempfile
import wave
from pathlib import Path

import numpy as np
from cartridge import OPTIONS, READY, ROOT, SHOT, TITLE, Cartridge, read_noi

NAMES = (
    "ready",
    "launch",
    "wall",
    "hit",
    "steal",
    "pickup",
    "brake",
    "bank",
    "drain",
    "warning",
    "win",
)


class SoundRun(Cartridge):
    def __init__(self, rom, symbols, output):
        self.samples = {}
        self.onsets = {}
        self.sound_data = {symbols["Frb_audio$" + n + "$0_0$0"]: n for n in NAMES}
        self.pointer = symbols["_sfx_play_sample"]
        self.bank = symbols["_sfx_play_bank"]
        super().__init__(rom, symbols, output)
        self.hook("XG$rb_audio_update$0$0", self.capture_start)

    def capture_start(self, _):
        m = self.p.memory
        address = (m[self.bank] << 16) + m[self.pointer] + (m[self.pointer + 1] << 8)
        name = self.sound_data.get(address)
        if name and name not in self.onsets:
            self.onsets[name] = self.p.frame_count

    def frame(self, *buttons):
        super().frame(*buttons)
        for name, start in self.onsets.items():
            if self.p.frame_count - start < 13:
                self.samples.setdefault(name, []).append(self.p.sound.ndarray.copy())

    def snap(self, name):
        pass

    def options(self, quick=False, effects=True):
        self.select(2)
        self.enter(OPTIONS)
        if quick:
            self.press("a", lambda: self.p.memory[self.u + 7] == 1)
        self.select(1)
        self.press("a", lambda: self.p.memory[self.u + 8] == 0)
        if not effects:
            self.select(2)
            self.press("a", lambda: self.p.memory[self.u + 9] == 0)
        self.press("b", lambda: self.mode == TITLE)
        self.drain_frames(36)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    for k in ("rom", "symbols", "output"):
        args.add_argument(k, type=Path)
    args = args.parse_args()
    symbols = read_noi(args.symbols, hashlib.sha256(args.rom.read_bytes()).hexdigest())
    route = json.loads((ROOT / "verification/route.json").read_text())["turns"]
    version = int(
        re.search(
            r"#define RB_SIM_VERSION (\d+)",
            (
                ROOT / "project/plugins/rat_bastards/engine/include/rb_config.h"
            ).read_text(),
        )[1]
    )
    samples = {}
    muted_peak = None
    with tempfile.TemporaryDirectory() as td:
        rom = Path(td) / "sound.gbc"
        rom.write_bytes(args.rom.read_bytes())
        for kind in ("match", "impact", "quick", "muted"):
            g = SoundRun(rom, symbols, args.output)
            try:
                g.options(quick=kind == "quick", effects=kind != "muted")
                g.audio_peak = 0
                if kind == "match":
                    g.gameplay(route, version)
                    g.drain_frames(20)
                else:
                    g.enter(READY)
                    g.choose_shot({"player": 1, "angle": 56, "power": 2})
                    if kind == "quick":
                        g.wait(lambda g=g: g.mode == SHOT)
                    else:
                        g.wait(lambda g=g: g.mode == SHOT, "a")
                    g.drain_frames(180)
                    if kind == "muted":
                        muted_peak = g.audio_peak
                for name, frames in g.samples.items():
                    if len(frames) >= 8:
                        samples.setdefault(name, np.concatenate(frames))
            finally:
                g.p.stop(save=False)
    assert set(samples) == set(NAMES), set(NAMES) - set(samples)
    peaks = {n: int(samples[n].max()) for n in NAMES}
    assert min(peaks.values()) > 0 and muted_peak == 0
    args.output.mkdir(parents=True, exist_ok=True)
    # Join excerpts with 100 ms of silence. Center and scale the emulator's
    # low-volume square waves for a listenable evidence clip.
    with wave.open(str(args.output / "cues.wav"), "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        for name in NAMES:
            sample = samples[name].astype(np.int16)
            wav.writeframes(
                ((sample - int(sample.mean())) * 750).astype("<i2").tobytes()
            )
            wav.writeframes(bytes(4800 * 4))
    summary = {
        "sha256": hashlib.sha256(args.rom.read_bytes()).hexdigest(),
        "music_muted": True,
        "pcm_peak_by_cue": peaks,
        "both_muted_peak": muted_peak,
        "clip_order": NAMES,
    }
    (args.output / "audio.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
