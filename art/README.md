# Editing the cartridge art

The project backgrounds and rat strips are the editable image sources. The
native renderer uses signed background tiles and 8 × 16 objects. Game builds
use the checked-in packed artwork and do not require Python or Pillow.

* Edit `project/assets/backgrounds/rb_kitchen.png` or `rb_title.png` at 160 ×
  144. Every 8 × 8 cell uses one four-color family. The matching
  `art/*_attributes.png` stores one palette index per cell, and the families
  are defined in `design.py`.
* Each `project/assets/sprites/rb_rat_*.png` holds four 16 × 16 poses in order:
  idle, slide, brake, startled. Use the existing three inks and green
  transparency key. Two 8 × 16 objects draw each pose.
* `art/effects.png` contains ten 8 × 8 cells. The packer appends an empty lower
  tile to each for 8 × 16 OAM. `art/font.png` holds ASCII 32–127 and nine HUD
  symbols in the last row. Keep the PNG palette indices when editing these
  sheets.
* Repack edited PNGs with `uv run --with Pillow==13.0.0 python art/pack.py`
  from the repository root, then run the ordinary cartridge build.
* To regenerate the original art, run
  `uv run --with Pillow==13.0.0 python art/design.py` before packing. This
  redraws the PNG files from the original shapes and pulls collision and
  den bounds from the native board header. The font masks live in
  `glyphs.py`. Hand-edited PNGs should be repacked directly.
* The screen switch and tile restoration routines live in `art/loader.c.in`.
  The packer includes them in the generated `rb_art.c`. The loader synchronizes
  the hardware and GB Studio fade palettes.

Both kits use up to eight CGB background palette families. Background patterns
above tile 127 continue at tile zero in VRAM bank 1. Text and icons occupy
128–232 and the pickup occupies 233 in bank 0. The 52 sprite tiles reside in
bank 1 at $8000. The four loose pickups use background cells, so they consume
zero OAM slots. The two den emblems (diamond and double bar), face markings,
and numeral labels differentiate the two players at low saturation.
