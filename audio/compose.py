"""Write the original 64-row Night Shift loop as editable hUGETracker v6."""

import struct
from pathlib import Path

out = bytearray()


def u32(n):
    out.extend(struct.pack("<I", n))


def byte(n):
    out.append(n)


def label(s):
    data = s.encode("ascii")
    out.extend(bytes([len(data)]) + data.ljust(255, b"\0"))


u32(6)
for s in ("Night Shift", "Rat Bastards", "A kitchen raid in C minor."):
    label(s)
for kind in range(3):
    for i in range(15):
        u32(kind)
        names = (("Plucked bass", "Glass"), ("", ""), ("Pipe tap", "Tin hat"))
        label(names[kind][i] if i < 2 else "")
        u32(45 if i == 0 else 59)  # GB length counter
        byte(1)
        byte((6, 4)[min(i, 1)] if kind == 0 else 4)
        u32(1)
        byte(2)
        for _ in range(3):
            u32(0)
        byte(2 if i == 0 else 1)
        u32(0)
        u32(0)
        u32(0)
        byte(0)
        out.extend(struct.pack("<IIIIB", 90, 0, 0, 0, 0) * 64)
out.extend(bytes(512))
u32(7)
byte(0)
u32(0)
u32(4)
parts = [{} for _ in range(4)]
for bar, root in enumerate((0, 0, 5, 7)):
    for step, interval in ((0, 0), (3, 12), (6, 7), (10, 3), (12, 7), (15, 10)):
        parts[1][bar * 16 + step] = (root + interval, 1)
    for step, interval in ((2, 27), (9, 24), (14, 31)):
        parts[0][bar * 16 + step] = (root + interval, 2)
    for step in (0, 4, 7, 8, 12, 14):
        parts[3][bar * 16 + step] = (
            28 if step % 8 == 4 else 49,
            1 if step % 8 == 4 else 2,
        )
for i, part in enumerate(parts):
    u32(i)
    for row in range(64):
        note, instr = part.get(row, (90, 0))
        out.extend(struct.pack("<IIIIB", note, instr, 0, 0, 0))
for i in range(4):
    for val in (2, i, 0):
        u32(val)
out.extend(bytes(64))
(
    Path(__file__).resolve().parents[1] / "project/assets/music/night_shift.uge"
).write_bytes(out)
