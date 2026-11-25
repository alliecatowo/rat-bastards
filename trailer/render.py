"""Compose the 36-second film from the native framebuffer and two illustrated plates."""

import argparse
import json
import math
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
EDIT = ROOT / "build"
EDIT.mkdir(exist_ok=True)
W, H, S = 1920, 1080, 2
INK = "#0a1c19"
PAPER = "#f9ead0"
GOLD = "#f4be4a"
CORAL = "#e89083"
MINT = "#a2d5b5"
N = Image.Resampling.NEAREST
C = Image.Resampling.BICUBIC


def rgb(c):
    return tuple(bytes.fromhex(c[1:]))


def p(x):
    return round(x * S)


def box(b):
    return tuple(p(x) for x in b)


def clamp(x, a=0, b=1):
    return max(a, min(b, x))


def ease(t):
    return 1 - (1 - clamp(t)) ** 3


def poly(im, pts, c):
    ImageDraw.Draw(im).polygon([(p(x), p(y)) for x, y in pts], fill=c)


def rect(im, b, c):
    ImageDraw.Draw(im).rectangle(box(b), fill=c)


def line(im, pts, c, w=1):
    ImageDraw.Draw(im).line(
        [(p(x), p(y)) for x, y in pts], fill=c, width=max(1, p(w)), joint="curve"
    )


def ring(im, xy, r, c, w):
    x, y = xy
    ImageDraw.Draw(im).ellipse(box((x - r, y - r, x + r, y + r)), outline=c, width=p(w))


def dot(im, x, y, r, c):
    ImageDraw.Draw(im).ellipse(box((x - r, y - r, x + r, y + r)), fill=c)


def blit(im, obj, x, y):
    im.paste(obj, (p(x), p(y)), obj if obj.mode == "RGBA" else None)


@lru_cache(maxsize=100)
def font(face, size):
    path = ROOT / "fonts" / (face + ".ttf")
    return ImageFont.truetype(str(path), p(size))


@lru_cache(maxsize=700)
def letters(txt, size, color, face="display", spacing=0, maxw=0):
    f = font(face, size)
    if not spacing:
        x, y, r, b = f.getbbox(txt)
        o = Image.new("RGBA", (max(1, r - x + 4), max(1, b - y + 4)))
        ImageDraw.Draw(o).text((2 - x, 2 - y), txt, font=f, fill=color)
    else:
        widths = [f.getlength(i) for i in txt]
        _, top, _, bot = f.getbbox(txt)
        o = Image.new(
            "RGBA", (int(sum(widths) + p(spacing) * (len(txt) - 1) + 16), bot - top + 5)
        )
        d = ImageDraw.Draw(o)
        at = 3.0
        for ch, wi in zip(txt, widths):
            d.text((round(at), 2 - top), ch, font=f, fill=color)
            at += wi + p(spacing)
    if maxw and o.width > p(maxw):
        o = o.resize((p(maxw), o.height), Image.Resampling.LANCZOS)
    return o


def words(im, txt, x, y, size, color=PAPER, face="display", spacing=0, maxw=0):
    blit(im, letters(txt, size, color, face, spacing, maxw), x, y)


def label(im, txt, x, y, color=PAPER, size=9, spacing=1.2):
    words(im, txt, x, y, size, color, "mono", spacing)


def reveal(im, txt, x, y, size, color, t, start, width=0):
    k = ease((t - start) / 0.25)
    if k == 0:
        return
    a = letters(txt, size, color, "display", 0, width)
    yoff = round((1 - k) * a.height)
    if yoff < a.height:
        s = a.crop((0, 0, a.width, a.height - yoff))
        blit(im, s, x + (1 - k) * 8, y + yoff / S)


def tag(im, txt, x, y, fg, bg):
    a = letters(txt, 9, fg, "mono", 1.1)
    w = a.width / S + 19
    poly(im, [(x + 4, y), (x + w, y), (x + w - 4, y + 18), (x, y + 18)], bg)
    blit(im, a, x + 9, y + 4)


def dash(im, x, y, n, col):
    for i in range(n):
        poly(
            im,
            [
                (x + i * 7, y),
                (x + i * 7 + 3, y),
                (x - 4 + i * 7, y + 11),
                (x - 7 + i * 7, y + 11),
            ],
            col,
        )


def ruled(im, x, y, w, col):
    line(im, [(x, y), (x + w, y)], col, 0.8)
    dot(im, x + w, y, 1.4, col)


RNG = np.random.default_rng(771902)
noise = RNG.normal(0, 1.6, (540, 960)).astype(np.int16)
yy, xx = np.indices((540, 960))


@lru_cache(maxsize=12)
def stock(ground):
    base = np.array(rgb(ground)).reshape(1, 1, 3)
    z = np.clip(base + noise[:, :, None], 0, 255).astype("uint8")
    return Image.fromarray(z).resize((W, H), N)


@lru_cache(maxsize=12)
def card_ground(side, accent):
    im = stock(INK).copy()
    # An asymmetrical patch of printed stock extends behind the cartridge frame.
    if side == "right":
        pts = [(505, 0), (960, 0), (960, 540), (388, 540)]
    else:
        pts = [(0, 0), (538, 0), (425, 540), (0, 540)]
    cut = Image.new("L", (960, 540))
    ImageDraw.Draw(cut).polygon(pts, fill=255)
    a = rgb(accent)
    v = 0.67 + 0.13 * xx / 960 if side == "right" else 0.8 - 0.13 * xx / 960
    factor = (v - (((xx + 2 * yy) % 9 == 0) & ((yy % 3) == 0)) * 0.36)[:, :, None]
    z = np.clip(np.array(a) * factor + noise[:, :, None] * 2, 0, 255).astype("uint8")
    color = Image.fromarray(z).resize((W, H), N)
    im.paste(color, (0, 0), cut.resize((W, H), N))
    # Misregistered ink line runs parallel to the trim.
    line(
        im,
        [(498, -4), (381, 544)] if side == "right" else [(545, -4), (432, 544)],
        accent,
        1,
    )
    return im


@lru_cache(maxsize=260)
def frame(n):
    with Image.open(ROOT / "capture/frames" / f"{n:05d}.png") as im:
        return im.convert("RGB")


def cartridge(im, n, x, y, s=3):
    w, h = 160 * s, 144 * s
    poly(
        im,
        [
            (x + 7, y + 3),
            (x + w + 9, y + 3),
            (x + w + 9, y + h + 10),
            (x + 4, y + h + 10),
        ],
        INK,
    )
    rect(im, (x - 3, y - 3, x + w + 3, y + h + 3), PAPER)
    rect(im, (x - 2, y - 2, x + w + 2, y + h + 2), INK)
    im.paste(frame(n).resize((p(w), p(h)), N), (p(x), p(y)))
    # Small corner echoes behave like a traditional print registration mark.
    for cx, cy, dx, dy in [(x - 7, y - 7, 1, 1), (x + w + 7, y + h + 7, -1, -1)]:
        line(im, [(cx + dx * 14, cy), (cx, cy), (cx, cy + dy * 14)], PAPER, 1)


def foot(im, x, y, note, accent):
    ruled(im, x, y, 303, "#567264")
    label(im, note, x, y + 11, accent, 13, 0.4)


def shotpath(im, t):
    x, y = 58, 377
    ends = [(x, y), (144, 350), (229, 373), (284, 331)]
    for a, b in pairwise(ends):
        length = math.dist(a, b)
        for j in range(0, int(length), 10):
            l = (j + ((t * 22) % 10)) / length
            if l < 1:
                dot(im, a[0] + (b[0] - a[0]) * l, a[1] + (b[1] - a[1]) * l, 1.25, GOLD)
    ring(im, (x, y), 11, GOLD, 1.5)
    dot(im, x, y, 4, CORAL)
    ring(im, ends[-1], 10, MINT, 1)
    ring(im, ends[-1], 4, MINT, 1)


def cheese(im, x, y, sz, fill):
    pts = [
        (0, 0.66),
        (0.12, 0.49),
        (0.76, 0.04),
        (0.98, 0.2),
        (1, 0.78),
        (0.87, 0.92),
        (0.03, 1),
    ]
    poly(im, [(x + a * sz, y + b * sz) for a, b in pts], fill)
    line(
        im,
        [
            (x + 0.03 * sz, y + 0.68 * sz),
            (x + 0.82 * sz, y + 0.49 * sz),
            (x + 0.96 * sz, y + 0.24 * sz),
        ],
        INK,
        1.8,
    )
    for a, b, r in [
        (0.26, 0.78, 0.055),
        (0.65, 0.68, 0.07),
        (0.60, 0.33, 0.06),
        (0.86, 0.57, 0.03),
    ]:
        dot(im, x + a * sz, y + b * sz, r * sz, INK)


def pickup_emblem(im, x, y, t):
    cheese(im, x, y, 40, GOLD)
    for j in range(8):
        dot(im, x + 54 + j * 9, y + 22 + (1.5 * math.sin(t * 4 + j * 0.4)), 1.3, PAPER)
    line(
        im,
        [
            (x + 133, y + 37),
            (x + 133, y + 11),
            (x + 145, y + 1),
            (x + 157, y + 11),
            (x + 157, y + 37),
            (x + 133, y + 37),
        ],
        GOLD,
        2,
    )
    line(
        im,
        [(x + 140, y + 36), (x + 140, y + 22), (x + 151, y + 22), (x + 151, y + 36)],
        GOLD,
        1.5,
    )


def pair(im, x, y, t):
    # A diamond and double bars are the two players' actual identifying marks.
    phase = abs(math.sin(t * 2.7)) * 5
    poly(im, [(x + 11, y), (x + 22, y + 11), (x + 11, y + 22), (x, y + 11)], CORAL)
    for j in range(5):
        dot(im, x + 36 + j * 12 + phase, y + 11, 1.3, PAPER)
    for j in range(2):
        rect(im, (x + 105 + j * 6, y, x + 108 + j * 6, y + 22), MINT)


def standard(t, n, typ):
    specs = {
        "shot": ("right", GOLD, 4),
        "bank": ("left", GOLD, 8),
        "return": ("right", MINT, 16),
        "race": ("left", CORAL, 24),
        "last": ("right", MINT, 26.5),
        "win": ("right", MINT, 30.35),
    }
    side, accent, start = specs[typ]
    dt = t - start
    im = card_ground(side, accent).copy()
    bx = 442 if side == "right" else 37
    tx = 36 if side == "right" else 555
    x = tx
    cartridge(im, n, bx, 53)
    label(im, "RAT BASTARDS", bx, 25, INK if side == "left" else PAPER, 9, 1.3)
    label(im, "GAME BOY COLOR", bx + (15 if side == "left" else 340), 505, INK, 9, 0.9)
    if typ == "shot":
        tag(im, "HOT-SEAT BILLIARDS", x, 70, INK, GOLD)
        reveal(im, "LINE UP", x, 124, 97, PAPER, dt, 0, 379)
        reveal(im, "A SHOT.", x - 1, 206, 105, GOLD, dt, 0.13, 381)
        shotpath(im, t)
        foot(im, x, 434, "D-PAD  AIM    /    A  LAUNCH", PAPER)
    elif typ == "bank":
        tag(im, "THE CHEESE HEIST", x, 70, INK, GOLD)
        reveal(im, "BAG IT.", x - 2, 126, 102, PAPER, dt, 0, 370)
        if t >= 10.69:
            reveal(im, "BANK IT.", x - 2, 211, 104, GOLD, t, 10.69, 369)
        else:
            ruled(im, x + 4, 265, 280, "#536558")
        pickup_emblem(im, x + 6, 347, t)
        foot(im, x, 434, "STOP IN YOUR DEN TO BANK IT.", PAPER)
    elif typ == "return":
        tag(im, "PLAYER 2  //  COUNTERSHOT", x, 70, INK, MINT)
        reveal(im, "STEAL IT", x - 2, 125, 102, PAPER, dt, 0, 385)
        reveal(im, "BACK.", x - 2, 211, 110, MINT, dt, 0.14, 370)
        pair(im, x + 7, 355, t)
        foot(im, x, 434, "PASS THE HANDHELD.", PAPER)
    elif typ == "race":
        tag(im, "THE FINAL ROUND", x, 71, INK, CORAL)
        if t < 25.7:
            reveal(im, "RACE", x, 128, 102, PAPER, dt, 0, 370)
            reveal(im, "TO SIX.", x, 211, 104, CORAL, dt, 0.1, 370)
        else:
            reveal(im, "6 – 4", x, 145, 144, CORAL, t, 25.7, 370)
        label(im, "PLAYER 1  /  GARNET", x + 4, 354, CORAL, 12, 0.7)
        foot(im, x, 434, "BOTH RATS GET THE SAME TURNS.", PAPER)
    elif typ == "last":
        tag(im, "PLAYER 2  //  MATCH POINT", x, 70, INK, MINT)
        reveal(im, "ONE LAST", x - 2, 125, 99, PAPER, dt, 0, 382)
        reveal(im, "SHOT.", x - 2, 211, 110, MINT, dt, 0.1, 380)
        label(im, "P1  6    /    P2  4", x + 3, 354, PAPER, 15, 0.9)
        foot(im, x, 434, "THREE CHEESE TO BANK.", MINT)
    else:
        tag(im, "FINAL TAKE", x, 70, INK, MINT)
        reveal(im, "6 – 7", x - 2, 128, 154, PAPER, dt, 0, 380)
        reveal(im, "P2 WINS.", x, 264, 76, MINT, dt, 0.07, 375)
        pair(im, x + 7, 367, t)
        foot(im, x, 434, "A ONE-CHEESE COMEBACK.", PAPER)
    return im


def closeup(t, n, typ):
    isdr = typ == "drain"
    start = 20 if isdr else 12
    accent = GOLD if isdr else CORAL
    im = stock(INK).copy()
    # Keep native pixels on a fixed six-point grid. Only the viewport moves.
    top = 73 if isdr else 33
    crop = frame(n).crop((0, top, 160, top + 61))
    cut = crop.resize((W, p(366)), N)
    im.paste(cut, (0, p(96)))
    rect(im, (0, 92, 960, 95), accent)
    rect(im, (0, 462, 960, 465), accent)
    if isdr:
        reveal(im, "ONE BAD SHOT.", 32, 17, 68, PAPER, t, start, 670)
        label(im, "KITCHEN DRAIN", 743, 57, GOLD, 11, 1.1)
        label(im, "WATCH THE POCKET", 34, 491, GOLD, 12, 1.2)
        dash(im, 891, 493, 5, GOLD)
        if 20.94 < t < 21.6:
            q = (t - 20.94) / 0.66
            ring(im, (80 * 6, 96 + (120 - top) * 6), 28 + q * 31, GOLD, 1)
    else:
        reveal(im, "OR TAKE THEIRS.", 32, 17, 69, PAPER, t, start, 670)
        label(im, "PLAYER 1", 804, 56, CORAL, 11, 1.3)
        if t < 14.52:
            label(im, "A DIRECT HIT", 34, 490, PAPER, 12, 1.1)
            dash(im, 891, 493, 5, CORAL)
        else:
            label(im, "ONE CHEESE CHANGES HANDS", 34, 490, CORAL, 12, 1.0)
            if n > 1549 and n < 1556:
                # Pull the steal notice from the actual frame. It is otherwise outside the crop.
                strip = frame(n).crop((65, 8, 151, 16)).resize((p(258), p(24)), N)
                blit(im, strip, 673, 481)
            else:
                dash(im, 891, 493, 5, CORAL)
            q = (t - 14.52) / 0.65
            if q < 1:
                ring(
                    im,
                    (39 * 6, 96 + (64 - top) * 6),
                    37 + ease(q) * 27,
                    CORAL,
                    2 if q < 0.5 else 1,
                )
    return im


@lru_cache(maxsize=2)
def art(which):
    with Image.open(ROOT / "art" / (which + ".png")) as a:
        return a.convert("RGB")


@lru_cache(maxsize=2)
def veil(which):
    # Slight local ink under the titles keeps the art in the action area untouched.
    w, h = 960, 540
    u = np.linspace(0, 1, w)
    alpha = (
        np.clip((0.61 - u) / 0.21, 0, 1) * 0.26
        if which == "hero"
        else np.clip((u - 0.38) / 0.5, 0, 1) * 0.45
    ) * 255
    arr = np.tile(alpha, (h, 1)).astype("uint8")
    return Image.fromarray(arr).resize((W, H), Image.Resampling.BILINEAR)


def art_bg(which, z, px, py, offset=0):
    a = art(which)
    w, h = a.size
    dw = w / z
    dh = dw * H / W
    if dh > h:
        dh = h
        dw = dh * W / H
    left = clamp((w - dw) * px, 0, w - dw)
    top = clamp((h - dh) * py, 0, h - dh)
    im = a.resize((W, H), C, (left, top, left + dw, top + dh))
    if offset:
        shifted = Image.new("RGB", (W, H), (3, 24, 22))
        shifted.paste(im, (p(offset), 0))
        im = shifted
    im.paste((3, 17, 16), (0, 0, W, H), veil(which))
    return im


def corner(im, x, y, c):
    line(im, [(x, y + 12), (x, y), (x + 12, y)], c, 1.2)


def ititle(t, which):
    if which == "drain":
        dt = t - 21.6
        im = art_bg("drain", 1.02 + 0.032 * (dt / 2.4), 0.28, 0.58)
        tag(im, "DRAINED", 619, 126, GOLD, INK)
        reveal(im, "GONE.", 605, 175, 119, PAPER, t, 21.63, 323)
        ruled(im, 620, 306, 246, GOLD)
        words(im, "THERE GOES", 619, 324, 29, PAPER, "sub")
        words(im, "YOUR HAUL.", 619, 353, 29, PAPER, "sub")
        return im
    final = which == "end"
    dt = t - 32 if final else t
    z = 1.045 - 0.023 * dt / 4 if final else 1.015 + 0.046 * dt / 4
    im = art_bg("hero", z, 0.76, 0.49, 50 if final else 0)
    corner(im, 30, 26, GOLD)
    if final:
        # Three visual hits share the score's three final pickup accents.
        label(im, "THE MIDNIGHT JOB", 44, 47, GOLD, 12, 1.2)
        reveal(im, "RAT", 33, 99, 147, PAPER, dt, 0, 353)
        reveal(im, "BASTARDS", 30, 219, 138, CORAL, dt, 0.34, 450)
        if dt >= 0.73:
            k = ease((dt - 0.73) / 0.35)
            poly(
                im,
                [(39, 336), (39 + 420 * k, 330), (35 + 420 * k, 338), (36, 345)],
                GOLD,
            )
        if dt > 0.86:
            reveal(im, "TWO PLAYERS. ONE HANDHELD.", 39, 373, 29, PAPER, dt, 0.86, 450)
        if dt > 1.12:
            label(im, "GAME BOY COLOR  /  MODRETRO CHROMATIC", 40, 457, MINT, 12, 0.5)
    else:
        label(im, "RAT BASTARDS  /  GAMEPLAY TRAILER", 44, 49, GOLD, 10, 1.1)
        reveal(im, "THE", 40, 119, 61, PAPER, dt, 0.04, 200)
        reveal(im, "MIDNIGHT", 33, 172, 116, PAPER, dt, 0.22, 440)
        reveal(im, "JOB.", 32, 269, 130, GOLD, dt, 0.46, 290)
        if dt > 0.72:
            k = ease((dt - 0.72) / 0.42)
            poly(
                im,
                [(36, 393), (36 + 287 * k, 387), (31 + 287 * k, 394), (31, 400)],
                CORAL,
            )
        if dt > 0.93:
            label(im, "A TWO-RAT CHEESE HEIST", 39, 453, MINT, 11, 0.9)
    return im


GROUPS = json.loads((ROOT / "timeline.json").read_text())


def source(t):
    for g in GROUPS:
        if g[0][0] <= t < g[-1][0]:
            for (a, fa), (b, fb) in pairwise(g):
                if t < b:
                    return round(fa + (fb - fa) * (t - a) / (b - a))


def pick(t):
    if t < 4:
        return ititle(t, "open")
    if t < 8:
        return standard(t, source(t), "shot")
    if t < 12:
        return standard(t, source(t), "bank")
    if t < 16:
        return closeup(t, source(t), "steal")
    if t < 20:
        return standard(t, source(t), "return")
    if t < 21.6:
        return closeup(t, source(t), "drain")
    if t < 24:
        return ititle(t, "drain")
    if t < 26.5:
        return standard(t, source(t), "race")
    if t < 30.35:
        return standard(t, source(t), "last")
    if t < 32:
        return standard(t, source(t), "win")
    return ititle(t, "end")


def picture(t):
    im = pick(t)
    # Short ink swipes cross the cut on the major musical accents, with hard cuts elsewhere.
    for cut, col in [(4, GOLD), (12, CORAL), (20, GOLD), (24, MINT), (32, CORAL)]:
        q = (t - cut + 0.097) / 0.23
        if 0 <= q < 1:
            x = -230 + 1540 * q
            poly(im, [(x, 0), (x + 100, 0), (x - 28, 540), (x - 128, 540)], INK)
            poly(im, [(x + 97, 0), (x + 108, 0), (x - 20, 540), (x - 31, 540)], col)
    return im


def sheet():
    times = [
        1.4,
        5.6,
        7.65,
        9.53,
        11.38,
        13.52,
        14.63,
        17.35,
        19.25,
        21.2,
        22.5,
        25.1,
        26.1,
        27.8,
        30.78,
        33.7,
    ]
    out = Image.new("RGB", (4 * 360, 4 * 219), (38, 39, 38))
    d = ImageDraw.Draw(out)
    for i, t in enumerate(times):
        im = picture(t)
        x = i % 4 * 360
        y = i // 4 * 219
        out.paste(im.resize((360, 202), Image.Resampling.LANCZOS), (x, y))
        d.text((x + 4, y + 203), str(t), fill="white")
    out.save(EDIT / "contact.jpg", quality=90)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sheet", action="store_true", help="render a contact sheet instead of the MP4"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT.parent / "dist/rat-bastards-trailer.mp4"
    )
    args = parser.parse_args()
    if args.sheet:
        sheet()
    else:
        ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
        if not ff:
            raise SystemExit(
                "Set FFMPEG to the path of an FFmpeg executable or install ffmpeg on PATH."
            )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if not (ROOT / "music/master.wav").exists():
            raise SystemExit("Build the soundtrack before rendering the trailer.")
        fps = 60
        with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
            staged_output = Path(staging) / "trailer.mp4"
            proc = subprocess.Popen(
                [
                    ff,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "rawvideo",
                    "-pixel_format",
                    "rgb24",
                    "-video_size",
                    f"{W}x{H}",
                    "-framerate",
                    str(fps),
                    "-i",
                    "-",
                    "-i",
                    str(ROOT / "music/master.wav"),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-vf",
                    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "256k",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "17",
                    "-threads",
                    "6",
                    "-colorspace",
                    "bt709",
                    "-color_trc",
                    "bt709",
                    "-color_primaries",
                    "bt709",
                    "-x264-params",
                    "colorprim=bt709:transfer=bt709:colormatrix=bt709",
                    "-metadata",
                    "title=Rat Bastards | The Midnight Job",
                    "-movflags",
                    "+faststart",
                    str(staged_output),
                ],
                stdin=subprocess.PIPE,
            )
            assert proc.stdin is not None
            try:
                for j in range(36 * fps):
                    im = picture(j / fps)
                    proc.stdin.write(im.tobytes())
                    if j % 240 == 0:
                        print(f"{j / fps:.0f}s", flush=True)
            finally:
                proc.stdin.close()
                status = proc.wait()
            if status:
                raise SystemExit(status)
            staged_output.replace(args.output)
