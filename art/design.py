"""Draw the original source assets. pack.py can also pack hand-edited PNGs."""

import re
from pathlib import Path
from PIL import Image, ImageDraw
from glyphs import GLYPHS, ICONS

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art"
BG = ROOT / "project/assets/backgrounds"
SPR = ROOT / "project/assets/sprites"
BOARD = (ROOT / "project/plugins/rat_bastards/engine/include/rb_board.h").read_text()
G = {k: int(v) for k, v in re.findall(r"#define RB_(\w+) (\d+)", BOARD)}

# Palette entries are dark to light, matching both custom UI and OBJ encoding.
PALETTES = [
    ["#182526", "#293c39", "#374b43", "#506455"],  # quiet linoleum
    ["#172427", "#374842", "#62745c", "#a2a180"],  # enamel rim
    ["#1a2425", "#575047", "#918064", "#c7a97b"],  # worn wooden block
    ["#161e23", "#293c39", "#374b43", "#b1ad85"],  # sink and drain
    ["#171f24", "#293c39", "#b86667", "#f5bba2"],  # garnet
    ["#171f24", "#293c39", "#66a299", "#c1efc8"],  # sea glass
    ["#171f24", "#374b43", "#e4a953", "#fff0ab"],  # cheese on linoleum
    ["#171f24", "#394740", "#98a68a", "#f5efd8"],  # warm paper / inks
]
TITLE_P = [p[:] for p in PALETTES]
TITLE_P[0] = ["#171f24", "#293733", "#435046", "#7e8972"]
TITLE_P[1] = ["#171f24", "#433239", "#a25862", "#ffc2a2"]
TITLE_P[2] = ["#171f24", "#653e3e", "#e49b67", "#fff2ca"]
TITLE_P[3] = ["#171f24", "#664538", "#e4a953", "#fff0ab"]


def source(w=160, h=144):
    return Image.new("L", (w, h), 0)


def save_bg(img, attrs, name, palettes):
    rgb = Image.new("RGB", img.size)
    pix = img.load()
    for y in range(img.height):
        for x in range(img.width):
            c = palettes[attrs.getpixel((x // 8, y // 8))][pix[x, y]]
            rgb.putpixel((x, y), tuple(bytes.fromhex(c[1:])))
    rgb.save(BG / (name + ".png"), optimize=True)
    # A visible, indexed tile-attribute swatch map for a pixel editor.
    attr_file = Image.frombytes("P", attrs.size, attrs.tobytes())
    attr_file.putpalette([channel for fam in palettes for channel in bytes.fromhex(fam[2][1:])])
    attr_file.save(ART / (name + "_attributes.png"))


def title():
    im, attr = source(), source(20, 18)
    d, a = ImageDraw.Draw(im), ImageDraw.Draw(attr)
    # A segmented, greasy midnight backsplash. Leave the logo silhouette quiet.
    for y in range(6, 92, 12):
        for x in range(-24 if (y // 12) & 1 else -8, 162, 30):
            d.line((x + 4, y, x + 25, y), 1)
            d.line((x + 27, y + 2, x + 27, y + 8), 1)
    # Copper upper trim and four screw heads, with a stepped lower frame.
    d.line((4, 2, 155, 2), 1)
    for x in (3, 155):
        d.line((x, 4, x, 86), 1)
        d.line((x + 1, 4, x + 1, 12), 2)
    # Upper right rat cutout, side profile looking left, ears raised, paw on loot.
    a.rectangle((10, 0, 18, 6), 1)

    def poly(p, c):
        d.polygon(p, fill=c)

    def line(p, c, w=1):
        d.line(p, fill=c, width=w)

    # Outer shape and shadow. A sharply folded rat muzzle and curved neck.
    poly(
        [
            (84, 35),
            (89, 30),
            (103, 23),
            (108, 18),
            (109, 10),
            (112, 5),
            (117, 3),
            (122, 4),
            (126, 8),
            (128, 14),
            (131, 10),
            (136, 8),
            (141, 9),
            (144, 13),
            (145, 19),
            (143, 24),
            (138, 28),
            (143, 35),
            (148, 41),
            (151, 49),
            (147, 56),
            (107, 56),
            (109, 49),
            (103, 46),
            (93, 45),
            (87, 41),
        ],
        0,
    )
    poly(
        [
            (88, 34),
            (96, 30),
            (104, 25),
            (114, 22),
            (118, 16),
            (127, 17),
            (134, 22),
            (139, 29),
            (142, 36),
            (149, 45),
            (147, 52),
            (117, 55),
            (112, 51),
            (112, 46),
            (104, 43),
            (94, 42),
            (89, 39),
        ],
        2,
    )
    poly(
        [
            (101, 40),
            (111, 40),
            (122, 36),
            (132, 28),
            (137, 28),
            (143, 39),
            (149, 47),
            (144, 53),
            (118, 53),
            (112, 47),
        ],
        1,
    )
    # Back ear, then forehead, then near ear with cut-in highlights.
    d.ellipse((127, 8, 144, 26), fill=0)
    d.ellipse((129, 9, 143, 24), fill=2)
    d.ellipse((132, 12, 141, 22), fill=1)
    line([(132, 13), (136, 11), (140, 12)], 3)
    poly(
        [
            (103, 25),
            (107, 20),
            (117, 17),
            (127, 17),
            (138, 22),
            (138, 30),
            (132, 33),
            (125, 29),
            (111, 31),
        ],
        2,
    )
    d.ellipse((108, 3, 129, 25), fill=0)
    d.ellipse((109, 4, 127, 23), fill=2)
    d.ellipse((112, 7, 124, 20), fill=1)
    line([(111, 11), (113, 7), (116, 6), (120, 6)], 3)
    line([(117, 15), (119, 12), (122, 12), (123, 15), (120, 18)], 2, 2)
    # Burglar eye mask knotted behind the near ear. Squint faces the lettering.
    poly(
        [
            (91, 32),
            (102, 25),
            (110, 24),
            (121, 26),
            (128, 23),
            (134, 24),
            (130, 28),
            (124, 28),
            (116, 33),
            (107, 33),
            (101, 31),
            (96, 34),
        ],
        0,
    )
    poly([(97, 31), (102, 28), (109, 27), (106, 30), (103, 31)], 3)
    d.rectangle((103, 28, 105, 30), fill=0)
    d.point((102, 28), fill=3)
    poly([(125, 24), (132, 20), (140, 20), (135, 24), (142, 25), (138, 27), (128, 27)], 0)
    # Ivory muzzle, pink nose, incisors, and long whiskers.
    poly([(89, 34), (98, 33), (105, 35), (111, 36), (108, 40), (103, 41), (93, 39)], 3)
    poly([(85, 34), (89, 32), (94, 33), (94, 36), (89, 38), (86, 37)], 0)
    line([(86, 34), (90, 33)], 2)
    poly([(97, 40), (103, 41), (101, 44), (98, 44)], 3)
    line([(101, 37), (112, 33), (119, 32)], 0)
    line([(104, 38), (116, 37), (122, 38)], 0)
    line([(102, 39), (111, 42), (117, 42)], 0)
    # Paw and sleeve curl over a wedge.
    poly(
        [(132, 36), (135, 33), (141, 37), (138, 41), (130, 44), (122, 45), (118, 42), (121, 39)], 0
    )
    poly(
        [(126, 40), (131, 38), (134, 36), (136, 38), (132, 40), (127, 42), (122, 43), (120, 42)], 3
    )
    # Cheese below the silhouette has golden palette aligned to whole tiles.
    a.rectangle((10, 6, 15, 6), 3)
    poly([(93, 50), (107, 43), (116, 46), (118, 54), (92, 54)], 0)
    poly([(94, 49), (106, 44), (114, 46), (106, 50), (94, 52)], 3)
    poly([(94, 52), (106, 50), (115, 46), (116, 52), (109, 55), (94, 55)], 2)
    line([(106, 47), (107, 47)], 1, 2)
    d.rectangle((101, 52, 103, 53), fill=1)
    d.point((112, 50), fill=1)

    # Custom compressed sign lettering, drawn from 7-row hand-cut masks.
    def word(txt, x, y, sx, sy, tilt=0, drop=3):
        mask = Image.new("1", im.size)
        md = ImageDraw.Draw(mask)
        for n, ch in enumerate(txt):
            for j, bits in enumerate(GLYPHS[ch]):
                for i in range(5):
                    if bits & (16 >> i):
                        off = ((6 - j) * tilt) // 6
                        xx = x + n * 6 * sx + i * sx + off
                        yy = y + j * sy
                        md.rectangle((xx, yy, xx + sx - 1, yy + sy - 1), fill=1)
        # Offset ink and copper extrusion, then a warm face. Narrow tip gleams.
        for dx, dy, ink in [
            (0, 0, 0),
            (2, drop + 1, 0),
            (1, drop, 1),
            (1, drop - 1, 1),
            (1, 1, 2),
            (0, 0, 3),
        ]:
            im.paste(ink, (dx, dy, im.width + dx, im.height + dy), mask)
        for yy in (y + 2 * sy + 1, y + 5 * sy + 1):
            for xx in range(x, min(160, x + len(txt) * 6 * sx + tilt)):
                if mask.getpixel((xx, yy)) and not mask.getpixel((xx, yy + 1)):
                    im.putpixel((xx, yy), 2)

    a.rectangle((0, 1, 9, 6), 2)
    word("RAT", 9, 14, 4, 4, 3, 4)
    a.rectangle((0, 7, 19, 10), 2)
    word("BASTARDS", 7, 58, 3, 3, 2, 3)
    # Brass register and menu frame, letterbox below art open for live text.
    a.rectangle((0, 11, 19, 17), 7)
    d.line((8, 88, 151, 88), 2)
    for x in (8, 149):
        d.rectangle((x, 87, x + 2, 89), fill=3)
    d.line((8, 93, 8, 135), 1)
    d.line((151, 93, 151, 135), 1)
    d.line((11, 138, 148, 138), 1)
    for x in range(12, 150, 8):
        d.line((x, 139, x + 2, 139), 1)
    save_bg(im, attr, "rb_title", TITLE_P)


def kitchen():
    im, attr = source(), source(20, 18)
    d, a = ImageDraw.Draw(im), ImageDraw.Draw(attr)
    hud = G["HUD_HEIGHT"]

    def bounds(name):
        return (G[name + "_L"], hud + G[name + "_T"], G[name + "_R"] - 1, hud + G[name + "_B"] - 1)

    def palette(r, p):
        x0, y0, x1, y1 = r
        a.rectangle((x0 // 8, y0 // 8, x1 // 8, y1 // 8), fill=p)

    left, top, right, bottom = bounds("WALL")
    a.rectangle((0, 0, 19, 1), 7)
    # A slightly uneven lino floor: interior shift by tile cluster, sparse scuffs.
    d.rectangle((left, top, right, bottom), fill=1)
    for y in range(top, bottom + 1, 16):
        for x in range(left, right + 1, 16):
            k = ((x - left) // 16 + (y - top) // 16) % 2
            d.rectangle((x, y, min(x + 15, right), min(y + 15, bottom)), fill=1 + k)
            if ((x - left) // 16 + 2 * ((y - top) // 16)) % 5 == 0:
                d.line((x + 4, y + 11, x + 7, y + 11), 2 - k)
                d.point((x + 9, y + 10), fill=2 - k)
    # Recessed enamel wall, straight inner edge at collision boundary.
    for wall in [
        (0, hud, 159, top - 1),
        (0, bottom + 1, 159, 143),
        (0, top, left - 1, bottom),
        (right + 1, top, 159, bottom),
    ]:
        palette(wall, 1)
        d.rectangle(wall, fill=1)
    d.rectangle((2, hud + 2, 157, 141), outline=2)
    d.rectangle((left - 2, top - 2, right + 2, bottom + 2), outline=0)
    for x in range(9, 156, 16):
        d.line((x, hud + 2, x + 9, hud + 2), 3)
        d.line((x, 141, x + 7, 141), 2)
        for y in (hud + 4, 139):
            d.point((x + 11, y), fill=0)
            d.point((x + 12, y), fill=2)
    for y in range(top + 7, bottom, 24):
        for x in (3, 155):
            d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=0)
            d.point((x - 1, y - 1), fill=3)
    palette((0, hud, 7, 23), 1)
    # Scoring interiors include exactly the colored stitching. Matching numbered
    # badges and stripe/diamond motifs make the dens readable without color.
    for n in (1, 2):
        x, y, r, b = bounds("DEN" + str(n))
        palette((x, y, r, b), 3 + n)
        # Shared floor ink outside partial den tiles prevents a bright four-pixel
        # overhang from suggesting a score for a center just beyond the edge.
        d.rectangle(((x // 8) * 8, y, ((r // 8) + 1) * 8 - 1, b), fill=1)
        d.rectangle((x, y, r, b), fill=0, outline=2)
        d.line((x + 2, y + 5, x + 2, b - 5), 1)
        d.line((r - 2, y + 5, r - 2, b - 5), 1)
        for xx in (x, r - 3):
            for yy in (y, b - 3):
                d.rectangle((xx, yy, xx + 3, yy + 3), fill=3)
        cx = (x + r) // 2
        for xx in range(x + 4, r - 1, 5):
            d.line((xx, y, xx + 1, y), 3)
            d.line((xx, b, xx + 1, b), 3)
        if n == 1:
            d.line([(cx, y + 4), (cx + 4, y + 8), (cx, y + 12), (cx - 4, y + 8), (cx, y + 4)], 2)
        else:
            d.rectangle((cx - 4, y + 4, cx - 2, y + 10), fill=2)
            d.rectangle((cx + 1, y + 4, cx + 3, y + 10), fill=2)
        for j, bits in enumerate(GLYPHS[str(n)]):
            for i in range(5):
                if bits & (16 >> i):
                    d.point((cx - 2 + i, b - 9 + j), fill=2)
    # End-grain chopping block, bevels and knife scoring inside the solid area.
    x, y, r, b = bounds("BLOCK")
    palette((x, y, r, b), 2)
    d.rectangle((x, y, r, b), fill=0)
    d.rectangle((x + 1, y + 1, r - 1, b - 3), fill=2)
    d.line((x + 2, y + 1, r - 2, y + 1), 3)
    d.line((x + 1, y + 2, x + 1, b - 5), 3)
    for yy, xx, length in [(5, 3, 6), (10, 8, 4), (20, 5, 6), (25, 3, 3)]:
        d.line((x + xx, y + yy, x + xx + length - 1, y + yy - 2), 1)
    d.rectangle((x + 3, y + 3, x + 5, y + 4), fill=0)
    d.line((x + 1, b - 2, r - 1, b - 2), 1)
    # Drilled opening with a bright outer lip and large dark center.
    cx, cy, rr = G["DRAIN_X"], hud + G["DRAIN_Y"], G["DRAIN_R"]
    palette((cx - rr - 1, cy - rr - 1, cx + rr + 1, cy + rr + 1), 3)
    d.ellipse((cx - rr - 1, cy - rr - 1, cx + rr + 1, cy + rr + 1), fill=2, outline=3)
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=0)
    for k in (-2, 2):
        d.line((cx + k - 1, cy - 3, cx + k + 1, cy + 3), 1)
    save_bg(im, attr, "rb_kitchen", PALETTES)


# ASCII cels use dot as transparency. Ink 1 is the dark contour, 2 the coat,
# and 3 the bright face and markings. Each rat's nose points to the right.
RAT = [
    "................",
    ".........111....",
    "......11.1221...",
    ".....122112321..",
    "......121122211.",
    "....11122222221.",
    "...1222222211131",
    "..12233222133111",
    "..12233222223331",
    ".112222222223311",
    "121122222211111.",
    "1..12222113.11..",
    ".11.111131......",
    ".....111........",
    "................",
    "................",
]


def indexed(rows, size=None):
    width = max(len(s) for s in rows) if size is None else size[0]
    height = len(rows) if size is None else size[1]
    img = source(width, height)
    for y, line in enumerate(rows):
        for x, c in enumerate(line):
            if c != ".":
                img.putpixel((x, y), int(c))
    return img


def rats():
    # Both identities share poses and anchors. Different ears, jacket marks,
    # and tail postures read even when the handheld is viewed in grayscale.
    sheet = source(64, 32)
    for player in range(2):
        for pose in range(4):
            img = indexed(RAT)
            d = ImageDraw.Draw(img)
            if player:
                d.line((5, 7, 5, 9), fill=1)
                d.line((7, 6, 7, 9), fill=1)
                d.line((4, 8, 4, 9), fill=3)
                d.line((6, 7, 6, 9), fill=3)
                d.rectangle((9, 1, 11, 2), fill=0)
                d.line([(9, 3), (12, 2), (13, 3)], fill=1)
                d.line((11, 3, 12, 3), fill=3)
            if pose == 1:
                # Fast slide flattens the ears and extends the near hindleg.
                d.rectangle((6, 0, 13, 4), fill=0)
                d.polygon([(6, 3), (10, 4), (13, 4), (13, 6), (9, 5), (6, 4)], fill=1)
                d.line((8, 4, 10, 4), fill=3 if player else 2)
                d.line((3, 11, 6, 11), fill=1)
                d.line((2, 12, 5, 12), fill=3)
                d.line((1, 13, 3, 13), fill=1)
            elif pose == 2:
                # Feet pushed forward to skid, eyebrows lowered.
                d.line((6, 12, 10, 12), fill=3)
                d.line((5, 13, 10, 13), fill=1)
                d.line((11, 10, 14, 11), fill=3)
                d.line((12, 12, 14, 12), fill=1)
                d.line((11, 6, 14, 7), fill=1)
            elif pose == 3:
                d.line((10, 6, 12, 6), fill=3)
                d.rectangle((10, 7, 12, 8), fill=3)
                d.point((12, 7), fill=1)
                d.line((12, 10, 14, 10), fill=1)
            sheet.paste(img, (pose * 16, player * 16))
        strip = sheet.crop((0, player * 16, 64, player * 16 + 16))
        native = Image.frombytes("P", strip.size, strip.tobytes())
        native.putpalette(
            [0x65, 0xFF, 0x00, 7, 24, 33, 0x86, 0xC0, 0x6C, 0xE0, 0xF8, 0xCF] + [0] * 756
        )
        native.save(SPR / f"rb_rat_{player + 1}.png")


EFFECTS = [
    [
        "......1.",
        "....1131",
        "..113331",
        "11333221",
        "13221221",
        "12222221",
        "12122121",
        "11111111",
    ],
    [
        "........",
        "........",
        "...11...",
        "..1331..",
        "..1331..",
        "...11...",
        "........",
        "........",
    ],
    [
        "...1..1.",
        ".1.31.3.",
        "..33231.",
        "11133321",
        ".133321.",
        "..21331.",
        ".21.121.",
        "........",
    ],
    [
        ".....111",
        "....331.",
        "......1.",
        "...113..",
        "..331...",
        "......1.",
        "..1131..",
        ".331....",
    ],
    [
        "..1111..",
        ".133331.",
        "..1331..",
        "...11...",
        "........",
        "........",
        "........",
        "........",
    ],
    [
        "..1111..",
        ".122221.",
        "13211221",
        "121..121",
        "121..121",
        "12211231",
        ".122221.",
        "..1111..",
    ],
    [
        "...1....",
        "..131...",
        ".13331..",
        "1133311.",
        "..131...",
        ".13231..",
        "1133311.",
        "........",
    ],
    [
        "..1111..",
        ".13..31.",
        "11....11",
        "1......1",
        "1......1",
        "11....11",
        ".13..31.",
        "..1111..",
    ],
    [
        "....11..",
        "..11331.",
        "11332331",
        "13321321",
        "12223221",
        ".121221.",
        "..1111..",
        "........",
    ],
    [
        "...11...",
        "..1331..",
        "...11...",
        ".1...11.",
        "13..1331",
        ".1...11.",
        "........",
        "........",
    ],
]


def assets():
    BG.mkdir(exist_ok=True, parents=True)
    SPR.mkdir(exist_ok=True, parents=True)
    title()
    kitchen()
    rats()
    fx = source(len(EFFECTS) * 8, 8)
    for i, rows in enumerate(EFFECTS):
        fx.paste(indexed(rows), (i * 8, 0))

    def save_cels(pic, filename):
        indexed_pic = Image.frombytes("P", pic.size, pic.tobytes())
        indexed_pic.putpalette(
            [0x65, 0xFF, 0x00, 0x17, 0x1F, 0x24, 0xE4, 0xA9, 0x53, 0xFF, 0xF0, 0xAB]
        )
        indexed_pic.save(ART / filename)

    save_cels(fx, "effects.png")
    f = source(16 * 8, 7 * 8)
    for code in range(32, 128):
        rows = GLYPHS.get(chr(code).upper(), [])
        d = ImageDraw.Draw(f)
        for y, bits in enumerate(rows):
            for x in range(5):
                if bits & (16 >> x):
                    d.point((((code - 32) % 16) * 8 + x + 1, ((code - 32) // 16) * 8 + y), fill=3)
    for i, rows in enumerate(ICONS):
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c == "#":
                    f.putpixel((i * 8 + x, 48 + y), 3)
    save_cels(f, "font.png")


if __name__ == "__main__":
    assets()
