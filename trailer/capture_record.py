"""Capture the trailer source takes from the release ROM in an isolated PyBoy session.

Run from any working directory. Writes native RGB frames, a 60 fps stereo
audio track, the raw APU samples, and frame-accurate cue data into capture/.
"""

import hashlib
import importlib.metadata
import json
import shutil
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

TRAILER = Path(__file__).resolve().parent
ROOT = TRAILER.parent
OUT = TRAILER / "capture"
sys.path.insert(0, str(ROOT / "tests"))
from cartridge import (
    AIM,
    END,
    FEEDBACK,
    GATE,
    OPTIONS,
    READY,
    SHOT,
    TITLE,
    Cartridge,
    read_noi,
)

ROM = ROOT / "dist/rat_bastards.gbc"
DIGEST = hashlib.sha256(ROM.read_bytes()).hexdigest()
assert DIGEST == "5acf477f58232520c02a1a9af889d494c2a80f62c4a0c7873ffca265f556c567"
SYMS = read_noi(ROOT / "verification/retail.noi", DIGEST)
ROUTE = json.loads((ROOT / "verification/route.json").read_text())["turns"]
NAMES = ("launch", "wall", "hit", "steal", "pickup", "bank", "drain", "brake")


class Tape(Cartridge):
    def __init__(self, local_rom):
        self.record = False
        self.frame_index = 0
        self.ticks = []
        self.sfx = []
        self.markers = {}
        self.sample_counts = []
        self.track = []
        self.previous_cue = None
        self.turn_number = 0
        self.shots = []
        self.cues_by_address = {
            value: key.removeprefix("Frb_audio$").split("$")[0]
            for key, value in SYMS.items()
            if key.startswith("Frb_audio$")
        }
        OUT.mkdir(exist_ok=True)
        (OUT / "frames").mkdir(exist_ok=True)
        super().__init__(local_rom, SYMS, OUT)
        assert self.p.sound.sample_rate == 48000
        self.hook("XG$rb_audio_update$0$0", self.watch_sfx)

    def watch_sfx(self, _):
        if not self.record:
            return
        m = self.p.memory
        k = SYMS["_sfx_play_sample"]
        address = (m[SYMS["_sfx_play_bank"]] << 16) + m[k] + (m[k + 1] << 8)
        name = self.cues_by_address.get(address)
        if name is not None and name != self.previous_cue:
            self.sfx.append(
                {"frame": self.frame_index, "name": name, "turn": self.turn_number}
            )
        self.previous_cue = name

    def _after(self, _):
        super()._after(_)
        if self.record and self.turn_number:
            flags = self.step_events[-1]
            self.ticks.append(
                {
                    "tick": self.p.memory[self.w + 75] - 1,
                    "frame": self.frame_index,
                    "flags": flags,
                    "events": [n for i, n in enumerate(NAMES) if flags & (1 << i)],
                }
            )

    def frame(self, *buttons):
        super().frame(*buttons)
        if not self.record:
            return
        self.p.screen.image.convert("RGB").save(
            OUT / "frames" / f"{self.frame_index:05}.png", compress_level=2
        )
        self.track.append(self.p.sound.ndarray.copy())
        self.sample_counts.append(len(self.track[-1]))
        self.frame_index += 1

    def mark(self, name):
        self.markers[name] = self.frame_index - 1
        return self.frame_index - 1

    def aim_angles(self, shot):
        player = self.p.memory[self.w + 72]
        for offset, target, pos, neg in [
            (12, shot["angle"], "right", "left"),
            (13, shot["power"], "up", "down"),
        ]:
            addr = self.w + player * 14 + offset
            for _ in range(35):
                old = self.p.memory[addr]
                if old == target:
                    break
                inc = (target - old) % 64 <= 32 if offset == 12 else target > old
                self.press(
                    pos if inc else neg, lambda a=addr, v=old: self.p.memory[a] != v
                )
            assert self.p.memory[addr] == target

    def make(self):
        self.select(2)
        self.enter(OPTIONS)
        self.select(1)
        self.press("a", lambda: self.p.memory[self.u + 8] == 0)
        assert self.p.memory[self.u + 9]
        self.press("b", lambda: self.mode == TITLE)
        self.drain_frames(60)
        assert not self.p.sound.ndarray.any()
        self.record = True
        self.drain_frames(140)
        self.mark("title_last")
        self.enter(READY)
        self.drain_frames(16)
        self.mark("first_handoff_clean")
        for i, shot in enumerate(ROUTE):
            self.turn_number = i + 1
            t = {
                "turn": i + 1,
                "player": shot["player"],
                "round": i // 2 + 1,
                "input_angle": shot["angle"],
                "input_power": shot["power"],
                "input_brake_tick": shot["brake"],
                "ready": self.frame_index - 1,
            }
            self.drain_frames(30)
            self.enter(GATE)
            self.wait(lambda: self.mode == AIM)
            self.drain_frames(20)
            t["aim"] = self.frame_index - 1
            if i == 0:
                self.mark("aim_sweep_start")
                for _ in range(75):
                    self.frame("right")
                self.drain_frames(15)
                for _ in range(110):
                    self.frame("left")
                self.drain_frames(12)
                self.mark("aim_sweep_end")
            self.aim_angles(shot)
            self.drain_frames(26)
            t["aim_set"] = self.frame_index - 1
            base = self.started
            self.ticks = []
            self.wait(lambda: self.mode == SHOT, "a")
            t["launch"] = self.frame_index - 1
            while self.mode == SHOT:
                self.frame(*(["b"] if self.started - base == shot["brake"] else []))
            self.wait(lambda: self.mode == FEEDBACK)
            t["resolve"] = self.frame_index - 1
            t["resolve_flags"] = self.p.memory[self.w + 88]
            self.drain_frames(4)
            t["feedback_clean"] = self.frame_index - 1
            assert self.checksum(1) == shot["checksum"], (i, self.checksum(1), shot)
            assert len(self.ticks) == shot["ticks"]
            actual = [
                {"tick": x["tick"], "flags": x["flags"]}
                for x in self.ticks
                if x["flags"]
            ]
            assert actual == shot["events"], (i, actual, shot["events"])
            t.update(
                ticks=list(self.ticks),
                events=[x for x in self.ticks if x["flags"]],
                bag=shot["bag"],
                bank=shot["bank"],
                checksum=shot["checksum"],
            )
            self.wait(lambda: self.mode in (READY, END))
            t["next_ready_or_result"] = self.frame_index - 1
            self.drain_frames(8)
            t["next_clean"] = self.frame_index - 1
            self.shots.append(t)
            print(
                "turn",
                i + 1,
                "launch",
                t["launch"],
                "resolve",
                t["resolve"],
                "events",
                [(e["frame"], e["events"]) for e in t["events"]],
                flush=True,
            )
        assert self.mode == END
        self.mark("results_clean")
        self.drain_frames(160)
        self.mark("results_last")
        self.enter(READY)
        self.drain_frames(24)
        self.mark("rematch_ready_clean")
        assert self.p.memory[self.w + 71 : self.w + 73] == [1, 1]
        self.drain_frames(90)
        self.enter(GATE)
        self.wait(lambda: self.mode == AIM)
        self.drain_frames(25)
        self.mark("rematch_aim_start")
        for _ in range(75):
            self.frame("right")
        self.drain_frames(20)
        self.mark("rematch_aim_end")
        self.record = False

    def write(self):
        def output(name, pcm):
            with wave.open(str(OUT / name), "wb") as wav:
                wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
                wav.writeframes(pcm.astype("<i2").tobytes())

        # High-pass the emulator's nonnegative DAC levels to recover AC audio.
        # Preserve exact unprocessed integer levels in a separate file.
        data = np.concatenate(self.track, axis=0).astype(np.float64)
        output("audio-emulator-raw.wav", data * 256)

        def ac(buf):
            dc = np.zeros(2)
            result = np.zeros_like(buf, dtype=np.float64)
            for j, frame in enumerate(buf):
                dc += 0.002 * (frame - dc)
                result[j] = frame - dc
            return result

        filtered = ac(data)
        stretch = []
        pos = 0
        for count in self.sample_counts:
            c = filtered[pos : pos + count]
            pos += count
            if not count:
                c = np.zeros((800, 2))
            if len(c) != 800:
                t = np.linspace(0, len(c) - 1, 800)
                c = np.stack(
                    [np.interp(t, np.arange(len(c)), c[:, k]) for k in range(2)], axis=1
                )
            stretch.append(c)
        timeline = np.concatenate(stretch, axis=0)
        maxabs = np.max(np.abs(timeline))
        output("audio.wav", (timeline * (22500 / maxabs)).round())
        self.markers["title_start"] = 0
        info = {
            "rom_sha256": DIGEST,
            "emulator": "PyBoy " + importlib.metadata.version("pyboy"),
            "frames": self.frame_index,
            "fps": 60,
            "numbering": "0-based %05d.png. Each tick frame contains the CPU event; the visible animation follows the engine display buffer, usually 1–3 frames later. Ranges are inclusive unless noted.",
            "v": {
                "width": 160,
                "height": 144,
                "pixel_aspect": "1:1",
                "colour": "unmodified native framebuffer RGB",
            },
            "audio": {
                "editorial": "audio.wav",
                "rate": 48000,
                "channels": 2,
                "samples_per_frame": 800,
                "processing": "Original emulator SFX, music disabled in Options. DC removal, constant gain to -3.3dBFS and per-frame sample normalization for 60fps editing.",
                "original": "audio-emulator-raw.wav",
                "raw_sample_counts": self.sample_counts,
            },
            "markers": self.markers,
            "shots": self.shots,
            "apu_cues": self.sfx,
        }
        (OUT / "manifest.json").write_text(json.dumps(info, indent=2))
        # List natural cue centers and a concise plain-text index.
        lines = [f"{k}: {v}" for k, v in self.markers.items()]
        for t in self.shots:
            lines.append(
                f"Turn {t['turn']}: aim {t['aim']}, launch {t['launch']}, "
                + ", ".join(
                    f"{e['frame']} {'+'.join(e['events'])}" for e in t["events"]
                )
                + f", resolve {t['resolve']}, feedback {t['feedback_clean']}, ready/result {t['next_clean']}, bank {t['bank']}"
            )
        (OUT / "index.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    # The emulator may read adjacent save data. Boot a private cartridge copy
    # so a player's saves can never affect this recording.
    with tempfile.TemporaryDirectory(prefix="rat-bastards-capture-") as work:
        local_rom = Path(work) / "retail.gbc"
        shutil.copyfile(ROM, local_rom)
        capture = Tape(local_rom)
        try:
            capture.make()
            capture.write()
        finally:
            capture.p.stop(save=False)
