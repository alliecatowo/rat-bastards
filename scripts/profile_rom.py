#!/usr/bin/env python3
"""Measure the retail ROM on an emulated CGB with audio and rendering active."""

import argparse
import hashlib
import itertools
import json
import re
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from statistics import median

from pyboy import PyBoy

ROOT = Path(__file__).resolve().parent.parent
TITLE, OPTIONS, HANDOFF, GATE, AIM, SHOT, RESULTS = 0, 3, 4, 5, 6, 7, 10

# Byte offsets in the shared engine headers, as laid out by SDCC on SM83.
RAT_BYTES, BANK, BAG, ANGLE, POWER = 14, 8, 10, 12, 13
ACTIVE, WINNER, WATCHDOG = 72, 74, 80
MODE, MENU, HELD, QUICK = 0, 1, 2, 7


def load_symbols(path, rom_hash):
    text = path.read_text()
    signature = re.search(r"^; SHA-256 ([0-9a-f]{64})$", text, re.MULTILINE)
    if signature and signature.group(1) != rom_hash:
        raise ValueError(
            "The retained symbol addresses belong to a different cartridge"
        )
    lines = re.findall(r"^DEF (\S+) 0x([0-9a-fA-F]+)$", text, re.MULTILINE)
    return {name: int(value, 16) for name, value in lines}


class Probe:
    def __init__(self, rom, symbols, speed):
        self.gb = PyBoy(str(rom), window="null", sound_emulated=True, sound_volume=0)
        self.gb.set_emulation_speed(speed)
        self.held = set()
        self.sim_starts, self.sim_ends = [], []
        self.scene_starts, self.scene_ends = [], []
        self.world = symbols["_rb_world"] & 0xFFFF
        self.ui = symbols["_rb_ui"] & 0xFFFF
        for name, callback in (
            ("_rb_step", self.sim_enter),
            ("XG$rb_step$0$0", self.sim_exit),
            ("_rat_bastards_update", self.scene_enter),
            # The scene adapter tail-calls the renderer. This is its actual return.
            ("XG$rb_draw$0$0", self.scene_exit),
        ):
            address = symbols[name]
            self.gb.hook_register(address >> 16, address & 0xFFFF, callback, None)

    def sim_enter(self, _):
        self.sim_starts.append((self.gb.frame_count, self.gb._cycles()))

    def sim_exit(self, _):
        self.sim_ends.append(self.gb._cycles())

    def scene_enter(self, _):
        self.scene_starts.append(
            (self.gb.frame_count, self.gb._cycles(), self.get_ui(MODE))
        )

    def scene_exit(self, _):
        self.scene_ends.append(self.gb._cycles())

    def get_ui(self, offset):
        return self.gb.memory[self.ui + offset]

    def get_world(self, offset):
        return self.gb.memory[self.world + offset]

    def frame(self, *buttons):
        buttons = set(buttons)
        for key in self.held - buttons:
            self.gb.button_release(key)
        for key in buttons - self.held:
            self.gb.button_press(key)
        self.held = buttons
        self.gb.tick(1, True, True)

    def wait(self, condition, *keys, limit=360):
        for _ in range(limit):
            self.frame(*keys)
            if condition():
                return
        raise AssertionError(f"Timed out at frame {self.gb.frame_count} holding {keys}")

    def press(self, key, condition):
        # Wait for the native input routine to sample release, including across redraws.
        self.wait(lambda: self.get_ui(HELD) == 0)
        self.wait(condition, key)

    def enter(self, mode):
        self.press("a", lambda: self.get_ui(MODE) == mode)

    def ready(self):
        assert self.get_ui(MODE) == HANDOFF
        self.enter(GATE)
        self.wait(lambda: self.get_ui(MODE) == AIM)

    def boot(self):
        for _ in range(180):
            self.frame()
        assert self.get_ui(MODE) == TITLE

    def set_shot(self, shot):
        base = self.get_world(ACTIVE) * RAT_BYTES
        for field, target, positive, negative in (
            (ANGLE, shot["angle"], "right", "left"),
            (POWER, shot["power"], "up", "down"),
        ):
            for _ in range(33):
                old = self.get_world(base + field)
                if old == target:
                    break
                increasing = (
                    (target - old) % 64 <= 32 if field == ANGLE else target > old
                )
                key = positive if increasing else negative
                self.press(
                    key,
                    lambda field=field, old=old: self.get_world(base + field) != old,
                )
            assert self.get_world(base + field) == target


def gaps(entries):
    return Counter(b[0] - a[0] for a, b in itertools.pairwise(entries))


def run_match(probe, route):
    probe.boot()
    probe.enter(HANDOFF)
    shots = []
    for shot in route["turns"]:
        probe.ready()
        probe.set_shot(shot)
        start = len(probe.sim_starts)
        probe.enter(SHOT)
        while probe.get_ui(MODE) == SHOT:
            # The emulator can stop midway through a tick, before its final WRAM
            # counter increment. The number of entered ticks gives the right edge.
            if len(probe.sim_starts) - start == shot["brake"]:
                probe.frame("b")
            else:
                probe.frame()
        probe.wait(lambda: probe.get_ui(MODE) in (HANDOFF, RESULTS))
        sim = probe.sim_starts[start:]
        assert len(sim) == shot["ticks"]
        assert not probe.get_world(WATCHDOG)
        banks = [probe.get_world(i * RAT_BYTES + BANK) for i in range(2)]
        bags = [probe.get_world(i * RAT_BYTES + BAG) for i in range(2)]
        assert (banks, bags) == (shot["bank"], shot["bag"])
        cycles = [end - begin[1] for begin, end in zip(sim, probe.sim_ends[start:])]
        scene_cycles = [
            end - begin[1]
            for begin, end in zip(probe.scene_starts, probe.scene_ends)
            if begin[2] == SHOT and sim[0][0] <= begin[0] <= sim[-1][0]
        ]
        shots.append(
            {
                "player": shot["player"],
                "angle": shot["angle"],
                "ticks": len(sim),
                "vblanks_between_ticks": dict(sorted(gaps(sim).items())),
                "physics_cycles_median": median(cycles),
                "physics_cycles_peak": max(cycles),
                "peak_on_tick_zero_based": cycles.index(max(cycles)),
                "scene_cycles_peak": max(scene_cycles),
            }
        )
    assert (
        probe.get_ui(MODE) == RESULTS and probe.get_world(WINNER) + 1 == route["winner"]
    )
    return shots


def run_quick(probe):
    probe.boot()
    probe.press("down", lambda: probe.get_ui(MENU) == 1)
    probe.press("down", lambda: probe.get_ui(MENU) == 2)
    probe.enter(OPTIONS)
    probe.press("a", lambda: probe.get_ui(QUICK) == 1)
    probe.press("b", lambda: probe.get_ui(MODE) == TITLE)
    probe.enter(HANDOFF)
    probe.ready()
    start = len(probe.scene_starts)
    probe.wait(lambda: probe.get_ui(MODE) == SHOT, "right", limit=700)
    entries = [row for row in probe.scene_starts[start:] if row[2] == AIM]
    costs = [
        end - begin[1]
        for begin, end in zip(probe.scene_starts[start:], probe.scene_ends[start:])
        if begin[2] == AIM
    ]
    assert len(entries) == 480
    return {
        "aim_ticks": len(entries),
        "held": "right until automatic launch",
        "vblanks_between_aim_ticks": dict(sorted(gaps(entries).items())),
        "scene_cycles_peak": max(costs),
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "rom", nargs="?", type=Path, default=ROOT / "dist/rat_bastards.gbc"
    )
    args.add_argument(
        "symbols", nargs="?", type=Path, default=ROOT / "verification/retail.noi"
    )
    args.add_argument(
        "--speed",
        type=int,
        choices=(0, 1),
        default=1,
        help="1 requests normal emulation speed, 0 removes host throttling",
    )
    args.add_argument("--output", type=Path)
    options = args.parse_args()
    rom_hash = hashlib.sha256(options.rom.read_bytes()).hexdigest()
    symbols = load_symbols(options.symbols, rom_hash)
    route = json.loads((ROOT / "verification/route.json").read_text())
    match = Probe(options.rom, symbols, options.speed)
    try:
        shots = run_match(match, route)
        assert match.gb.memory[0xFF4D] & 0x80  # CGB double-speed CPU
    finally:
        match.gb.stop(save=False)
    aim = Probe(options.rom, symbols, options.speed)
    try:
        sweep = run_quick(aim)
    finally:
        aim.gb.stop(save=False)
    data = {
        "sha256": rom_hash,
        "pyboy": version("pyboy"),
        "speed_setting": options.speed,
        "cgb_clocks_per_vblank": 140448,
        "ticks": sum(s["ticks"] for s in shots),
        "shots": shots,
        "quick_rotation": sweep,
    }
    formatted = json.dumps(data, indent=2) + "\n"
    if options.output:
        options.output.write_text(formatted)
    print(formatted, end="")
    assert all(set(s["vblanks_between_ticks"]) == {1} for s in shots)
    assert set(sweep["vblanks_between_aim_ticks"]) == {1}


if __name__ == "__main__":
    main()
