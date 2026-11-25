"""Replay both full rats on one scanline using joypad input and read-only OAM.

Run with PyBoy, Pillow, and the matching compiler symbol file.
"""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

from cartridge import END, FEEDBACK, READY, RESOLVE, SHOT, Cartridge, read_noi
from PIL import Image

# Each turn is (clockwise angle, zero-based power, zero-based brake tick).
ROUTE = ((56, 2, 66), (38, 2, None), (51, 2, 50), (45, 2, 50))
# The renderer can publish one transient FX object per frame.
EFFECTS = {
    36: "impact_or_launch",
    38: "skid",
    42: "drain",
    44: "bank",
    48: "steal",
    50: "pickup",
}


class Replay(Cartridge):
    def __init__(self, rom, sym, out):
        self.effects = {}
        super().__init__(rom, sym, out)

    def frame(self, *buttons):
        super().frame(*buttons)
        if self.mode in (SHOT, RESOLVE, FEEDBACK):
            self.observe_fx()

    def aim(self, angle, power):
        player = self.p.memory[self.w + 72] + 1
        self.choose_shot({"angle": angle, "power": power, "player": player})

    def launch(self):
        self.wait(lambda: self.mode == SHOT, "a")

    def turn(self, angle, power, brake):
        self.aim(angle, power)
        start = self.started
        self.launch()
        for _ in range(720):
            if self.mode != SHOT:
                break
            # A video frame may end within rb_step. Count entries to identify
            # the first simulation tick that can still accept our next edge.
            buttons = ("b",) if self.started - start == brake else ()
            self.frame(*buttons)
        assert self.mode != SHOT, "shot did not resolve"
        self.wait(lambda: self.mode in (READY, END))

    def rats(self):
        entries = []
        for player in range(2):
            addr = self.w + player * 14
            x, y = (
                int.from_bytes(bytes(self.p.memory[k : k + 2]), "little") // 64
                for k in (addr, addr + 2)
            )
            entries.append({"x": x, "y": y, "bag": self.p.memory[addr + 10]})
        return entries

    def observe_fx(self):
        if self.p.memory[0xFF40] & 0x82 != 0x82:
            return
        oam = self.oam()
        assert oam["peak_count"] <= 10, oam
        for obj in oam["oam"]:
            name = EFFECTS.get(obj["tile"])
            if not name:
                continue
            # A marker on an uncertain aim ray shares the hit tile. Exclude
            # the previous display buffer when it still contains guide dots.
            if any(piece["tile"] == 34 for piece in oam["oam"]):
                continue
            halves = [piece for piece in oam["oam"] if piece["tile"] < 32]
            overlap = (
                len(halves) == 4
                and max(h["y"] for h in halves) - min(h["y"] for h in halves)
                < oam["height"]
            )
            score = (overlap, oam["peak_count"])
            if name not in self.effects or score > self.effects[name][0]:
                self.effects[name] = (
                    score,
                    {
                        "frame": oam["frame"],
                        "both_rats_share_scanline": overlap,
                        "line": oam["peak_scanline"],
                        "count": oam["peak_count"],
                        "indices": oam["peak_indices"],
                        "tile": obj["tile"],
                    },
                )

    def oam(self):
        lcdc = self.p.memory[0xFF40]
        assert lcdc & 0x82 == 0x82, "LCD and OBJ must be enabled"
        height = 16 if lcdc & 4 else 8
        entries = []
        rows = [[] for _ in range(144)]
        for i in range(40):
            addr = 0xFE00 + i * 4
            sy, sx, tile, pal = self.p.memory[addr : addr + 4]
            top, left = sy - 16, sx - 8
            if top + height <= 0 or top >= 144:
                continue
            entries.append(
                {"index": i, "x": left, "y": top, "tile": tile, "attributes": pal}
            )
            # LCD object search uses Y, even if X is outside the visible screen.
            for line in range(max(0, top), min(144, top + height)):
                rows[line].append(i)
        peak_line = max(range(144), key=lambda y: len(rows[y]))
        return {
            "frame": self.p.frame_count,
            "height": height,
            "peak_scanline": peak_line,
            "peak_count": len(rows[peak_line]),
            "peak_indices": rows[peak_line],
            "oam": entries,
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("symbols", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    digest = hashlib.sha256(args.rom.read_bytes()).hexdigest()
    addresses = read_noi(args.symbols, digest)
    run = Replay(args.rom, addresses, args.output)
    records, frames = {}, {}
    try:
        run.enter(READY)
        for turn in ROUTE:
            run.turn(*turn)
        rats = run.rats()
        assert [r["bag"] for r in rats] == [3, 3], rats
        assert rats[0]["y"] == rats[1]["y"], rats
        run.aim(32, 0)  # Horizontal guide shares both full rats' scanline.

        def capture(name, full):
            state = run.oam()
            # Objects 0..3 are the two halves of both visible rats.
            rat_halves = [obj for obj in state["oam"] if obj["tile"] < 32]
            assert len(rat_halves) == 4, state
            assert {obj["attributes"] & 7 for obj in rat_halves} == {0, 1}, state
            assert all(0 <= obj["x"] < 160 for obj in rat_halves), state
            assert (
                max(obj["y"] for obj in rat_halves)
                - min(obj["y"] for obj in rat_halves)
                < state["height"]
            )
            assert state["peak_count"] <= 10, state
            if full:
                assert run.rats()[0]["bag"] == run.rats()[1]["bag"] == 3
            records[name] = state
            frames[name] = run.p.screen.image.copy().convert("RGB")

        # Allow the engine to publish and DMA each fresh OAM buffer.
        for _ in range(5):
            run.frame()
        capture("aim", True)
        assert records["aim"]["peak_count"] == 9, records["aim"]
        run.launch()
        run.wait(lambda: any(o["tile"] == 36 for o in run.oam()["oam"]))
        run.frame()
        capture("launch", True)
        run.wait(lambda: any(o["tile"] == 38 for o in run.oam()["oam"]), "b")
        run.frame()
        capture("brake", True)
        image = Image.new("RGB", (160 * len(frames), 144))
        for i, frame in enumerate(frames.values()):
            image.paste(frame, (160 * i, 0))
        image.save(args.output / "scanlines.png")
        # Sample every effect class in a second, independent clean boot.
        # Both-full theft is ineligible, and a falling rat is removed.
        # The report records the actual body overlap in each legal frame.
        match = Replay(args.rom, addresses, args.output)
        try:
            match.enter(READY)
            route = Path(__file__).resolve().parents[1] / "verification" / "route.json"
            for turn in json.loads(route.read_text())["turns"]:
                match.turn(turn["angle"], turn["power"], turn["brake"])
            assert match.mode == END
            effect_samples = {k: v[1] for k, v in match.effects.items()}
            assert set(effect_samples) == set(EFFECTS.values()), effect_samples
        finally:
            match.p.stop(save=False)
        report = {
            "rom_sha256": digest,
            "pyboy": importlib.metadata.version("pyboy"),
            "route": ROUTE,
            "rats_after_four_turns": rats,
            "samples": records,
            "effects_in_separate_match": effect_samples,
        }
        (args.output / "scanlines.json").write_text(json.dumps(report, indent=2) + "\n")
        print({key: sample["peak_count"] for key, sample in records.items()}, rats)
    finally:
        run.p.stop(save=False)


if __name__ == "__main__":
    main()
