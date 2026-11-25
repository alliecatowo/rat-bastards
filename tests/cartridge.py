"""Play the retail ROM through joypad input. Symbols are used for observation only."""

import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path

from pyboy import PyBoy

ROOT = Path(__file__).resolve().parents[1]
(
    TITLE,
    HOW1,
    HOW2,
    OPTIONS,
    READY,
    GATE,
    AIM,
    SHOT,
    RESOLVE,
    FEEDBACK,
    END,
    PAUSE,
    CONFIRM,
    DIAG,
    FAULT,
) = range(15)


class Cartridge:
    def __init__(self, rom, symbols, output):
        self.p = PyBoy(str(rom), window="null", sound_emulated=True, sound_volume=100)
        self.p.set_emulation_speed(0)
        self.held = set()
        self.output = output
        self.symbols = symbols
        self.w = symbols["_rb_world"]
        self.u = symbols["_rb_ui"]
        self.started = 0
        self.step_events = []
        self.audio_peak = 0
        self.frames = {}
        self.hook("_rb_step", self._before)
        self.hook("XG$rb_step$0$0", self._after)
        for _ in range(220):
            self.frame()
        assert self.mode == TITLE

    def hook(self, name, callback):
        a = self.symbols[name]
        self.p.hook_register(a >> 16, a & 65535, callback, None)

    def _before(self, _):
        self.started += 1

    def _after(self, _):
        self.step_events.append(self.p.memory[self.w + 88])

    @property
    def mode(self):
        return self.p.memory[self.u]

    def frame(self, *buttons):
        keys = set(buttons)
        for k in self.held - keys:
            self.p.button_release(k)
        for k in keys - self.held:
            self.p.button_press(k)
        self.held = keys
        self.p.tick(1, True, True)
        self.audio_peak = max(self.audio_peak, int(self.p.sound.ndarray.max()))

    def wait(self, condition, *buttons, limit=800):
        for _ in range(limit):
            self.frame(*buttons)
            if condition():
                return
        raise AssertionError(
            f"Timeout at frame {self.p.frame_count}, mode {self.mode}, keys {buttons}"
        )

    def release(self):
        self.wait(lambda: self.p.memory[self.u + 2] == 0)

    def press(self, key, condition):
        self.release()
        self.wait(condition, key)
        self.release()

    def enter(self, target):
        self.press("a", lambda: self.mode == target)

    def snap(self, name):
        self.p.screen.image.convert("RGB").save(self.output / (name + ".png"))
        self.frames[name] = self.p.frame_count

    def drain_frames(self, n):
        for _ in range(n):
            self.frame()

    def select(self, row):
        while self.p.memory[self.u + 1] != row:
            old = self.p.memory[self.u + 1]
            self.press("down", lambda old=old: self.p.memory[self.u + 1] != old)

    def choose_shot(self, shot):
        player = self.p.memory[self.w + 72]
        assert player + 1 == shot["player"]
        self.enter(GATE)
        self.wait(lambda: self.mode == AIM)
        for offset, target, inc, dec in (
            (12, shot["angle"], "right", "left"),
            (13, shot["power"], "up", "down"),
        ):
            addr = self.w + player * 14 + offset
            for _ in range(35):
                old = self.p.memory[addr]
                if old == target:
                    break
                up = (target - old) % 64 <= 32 if offset == 12 else target > old
                self.press(
                    inc if up else dec,
                    lambda addr=addr, old=old: self.p.memory[addr] != old,
                )
            assert self.p.memory[addr] == target

    def checksum(self, version):
        m = list(self.p.memory[self.w : self.w + 95])
        ordered = [version] + m[70:74] + m[68:70] + m[74:86] + m[: 14 * m[70]]
        for pos in range(56, 68, 3):
            ordered += [m[pos + 2], m[pos], m[pos + 1]]
        a = b = 0
        for v in ordered:
            a = (a + v) % 255
            b = (b + a) % 255
        return f"{b:02X}{a:02X}"

    def gameplay(self, route, version, capture=False):
        highlights = []
        durations = []

        def grab(milliseconds):
            # Nearest-neighbor enlargement preserves cartridge framebuffer pixels.
            highlights.append(self.p.screen.image.convert("RGB").resize((320, 288), 0))
            durations.append(milliseconds)

        if capture:
            grab(950)
        self.enter(READY)
        self.drain_frames(7)
        self.snap("handoff")
        shots = []
        for index, shot in enumerate(route):
            self.choose_shot(shot)
            self.drain_frames(3)
            if capture and index in (0, 4, 8, 9):
                grab(480)
            if index == 0:
                self.snap("aim")
            base = self.started
            event_base = len(self.step_events)
            self.wait(lambda: self.mode == SHOT, "a")
            while self.mode == SHOT:
                step = self.started - base
                self.frame(*(["b"] if step == shot["brake"] else []))
                completed = len(self.step_events) - event_base
                if capture and index in (0, 4, 8, 9) and self.p.frame_count % 3 == 0:
                    grab(50)
                if index == 0 and completed == 14:
                    self.snap("motion")
                if index == 0 and completed == 46:
                    self.snap("drain")
                if index == 4 and completed == 70:
                    self.snap("theft")
            self.wait(lambda: self.mode == FEEDBACK)
            self.drain_frames(4)
            if capture and index in (0, 4, 8, 9):
                grab(350)
            if index == 2:
                self.snap("bank")
            if index == 8:
                self.snap("target")
            score = [self.p.memory[self.w + 8], self.p.memory[self.w + 22]]
            assert score == shot["bank"], (index, score, shot)
            assert self.p.memory[self.w + 80] == 0, "Watchdog"
            assert self.p.memory[self.w + 85] == 0, "Spawn failure"
            crc = self.checksum(version)
            assert crc == shot["checksum"], (index, crc, shot["checksum"])
            actual = [
                {"tick": i, "flags": v}
                for i, v in enumerate(self.step_events[event_base:])
                if v
            ]
            assert actual == shot["events"], (index, actual, shot["events"])
            assert self.started - base == shot["ticks"]
            shots.append(
                {
                    "turn": index + 1,
                    "ticks": shot["ticks"],
                    "bank": score,
                    "checksum": crc,
                }
            )
            self.wait(lambda: self.mode in (READY, END))
        self.drain_frames(5)
        self.snap("results")
        if capture:
            grab(1250)
            highlights[0].save(
                self.output / "highlights.gif",
                save_all=True,
                append_images=highlights[1:],
                duration=durations,
                loop=0,
                disposal=1,
            )
        assert self.mode == END and self.p.memory[self.w + 74] == 1
        before = self.p.frame_count
        self.enter(READY)
        self.drain_frames(4)
        self.snap("rematch")
        assert self.p.memory[self.w + 71 : self.w + 73] == [1, 1]
        assert all(self.p.memory[self.w + i] == 0 for i in (8, 10, 22, 24, 76, 77, 78))
        return {
            "turns": shots,
            "rematch_frames_to_capture": self.p.frame_count - before,
        }

    def menus(self, expected):
        self.snap("title")
        assert self.audio_peak > 0, "silent title music"
        self.wait(lambda: self.mode == DIAG, "start", "select")
        d = self.symbols["_rb_native_check"]
        self.wait(lambda: self.p.memory[d] + 256 * self.p.memory[d + 1] == expected)
        self.drain_frames(5)
        self.snap("diagnostic")
        self.press("b", lambda: self.mode == TITLE)
        self.select(1)
        self.enter(HOW1)
        self.drain_frames(5)
        self.snap("instructions-1")
        self.enter(HOW2)
        self.drain_frames(5)
        self.snap("instructions-2")
        self.enter(TITLE)
        self.select(2)
        self.enter(OPTIONS)
        self.press("a", lambda: self.p.memory[self.u + 7] == 1)
        self.select(1)
        self.press("a", lambda: self.p.memory[self.u + 8] == 0)
        self.drain_frames(40)
        self.audio_peak = 0
        self.drain_frames(60)
        assert self.audio_peak == 0, "music mute"
        self.snap("options")
        self.press("b", lambda: self.mode == TITLE)
        self.enter(READY)
        self.drain_frames(500)
        assert self.mode == READY
        self.wait(lambda: self.mode == GATE, "a", "b")
        for _ in range(60):
            self.frame("a", "b")
        assert self.mode == GATE and self.p.memory[self.u + 13 : self.u + 15] == [
            224,
            1,
        ]
        self.wait(lambda: self.mode == AIM)
        self.press("start", lambda: self.mode == PAUSE)
        frozen = self.p.memory[self.u + 13 : self.u + 15]
        self.drain_frames(60)
        assert self.p.memory[self.u + 13 : self.u + 15] == frozen
        self.enter(GATE)
        self.wait(lambda: self.mode == AIM)
        self.audio_peak = 0
        self.wait(lambda: self.mode == SHOT, limit=520)
        quick_sound = self.audio_peak
        assert quick_sound > 0, "no warning PCM with music muted"
        self.wait(lambda: self.p.memory[self.w + 75] >= 7)
        self.press("start", lambda: self.mode == PAUSE)
        world = self.p.memory[self.w : self.w + 95]
        self.drain_frames(60)
        self.snap("pause")
        assert self.p.memory[self.w : self.w + 95] == world
        self.select(2)
        self.enter(CONFIRM)
        self.press("b", lambda: self.mode == PAUSE)
        self.enter(GATE)
        self.wait(lambda: self.mode == SHOT)
        self.wait(lambda: self.p.memory[self.w + 75] >= 10)
        self.press("start", lambda: self.mode == PAUSE)
        self.select(1)
        self.enter(CONFIRM)
        self.select(1)
        self.enter(READY)
        assert self.p.memory[self.w + 71 : self.w + 73] == [0, 0]
        self.enter(GATE)
        self.wait(lambda: self.mode == AIM)
        self.press("start", lambda: self.mode == PAUSE)
        self.select(2)
        self.enter(CONFIRM)
        self.select(1)
        self.enter(TITLE)
        return {
            "diagnostic": f"{expected:04X}",
            "quick_handoff_frames": 500,
            "quick_gate_frames": 60,
            "pause_frames_per_state": 60,
            "muted_music_peak": 0,
            "warning_pcm_peak": quick_sound,
        }


def read_noi(path, rom_hash):
    text = path.read_text()
    binding = re.search(r"^; SHA-256 ([0-9a-f]{64})$", text, re.MULTILINE)
    if binding and binding[1] != rom_hash:
        raise ValueError("The symbol file belongs to a different cartridge")
    return {
        name: int(address, 16)
        for name, address in re.findall(r"^DEF (\S+) 0x(\w+)$", text, re.MULTILINE)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument(
        "symbols", type=Path, help="Matching .noi or shipped hash-bound symbols.json"
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--diagnostic", required=True, type=lambda x: int(x, 16))
    args = parser.parse_args()
    romhash = hashlib.sha256(args.rom.read_bytes()).hexdigest()
    keys = ("_rb_world", "_rb_ui", "_rb_native_check", "_rb_step", "XG$rb_step$0$0")
    if args.symbols.suffix == ".noi":
        allsym = read_noi(args.symbols, romhash)
        symbols = {k: allsym[k] for k in keys}
    else:
        auth = json.loads(args.symbols.read_text())
        assert auth["sha256"] == romhash
        symbols = auth["symbols"]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "symbols.json").write_text(
        json.dumps({"sha256": romhash, "symbols": symbols}, indent=2) + "\n"
    )
    version = int(
        re.search(
            r"#define RB_SIM_VERSION (\d+)",
            (
                ROOT / "project/plugins/rat_bastards/engine/include/rb_config.h"
            ).read_text(),
        )[1]
    )
    route = json.loads((ROOT / "verification/route.json").read_text())["turns"]
    results = {"sha256": romhash}
    with tempfile.TemporaryDirectory() as td:
        # Isolate this emulator's cartridge save namespace.
        local = Path(td) / "test.gbc"
        local.write_bytes(args.rom.read_bytes())
        for test in ("menus", "gameplay"):
            game = Cartridge(local, symbols, args.output)
            try:
                results[test] = (
                    game.menus(args.diagnostic)
                    if test == "menus"
                    else game.gameplay(route, version, capture=True)
                )
                results[test]["screenshot_frames"] = game.frames
            finally:
                game.p.stop(save=False)
    (args.output / "run.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
