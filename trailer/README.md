# The Midnight Job

[Watch the Rat Bastards trailer](../dist/rat-bastards-trailer.mp4). The 36-second film combines a ten-turn match played on the release cartridge in PyBoy, two illustrated cutaways, and an original chiptune score. Both steals, the drain fall, and the 7–6 finish come from that match.

## Rebuild the film

Run these commands from the repository root. The release edit used Python 3.13.12, PyBoy 2.7.0, Pillow 12.3.0, NumPy 2.5.5, and FFmpeg 7.1 with libx264 and AAC. Install FFmpeg on your path or set `FFMPEG` to its executable.

```sh
python3 -m venv trailer/build/venv
. trailer/build/venv/bin/activate
python -m pip install pyboy==2.7.0 Pillow==12.3.0 numpy==2.5.5
python trailer/capture_record.py
python trailer/music/compose.py
python trailer/music/master.py
python trailer/render.py
```

The export is [dist/rat-bastards-trailer.mp4](../dist/rat-bastards-trailer.mp4), a 1920 × 1080, 60 fps H.264 film with stereo 48 kHz AAC audio. Pass `--output path/to/cut.mp4` to render a separate version. Use `--sheet` to preview sixteen editorial frames in `trailer/build/contact.jpg`.

The delivered MP4 decoded through all 2,160 frames. Its audio measured −14.6 LUFS integrated and −1.2 dBTP. Its SHA-256 is `b910e2e404a1c73ecfc4cec25206ad1d5ecbfeafa06734686452ea15c7093f81`.

## Make another cut

- [capture_record.py](capture_record.py) drives the [release ROM](../dist/rat_bastards.gbc) with handheld button inputs. It produces 3,188 native 160 × 144 frames, the cartridge audio, and a manifest of in-game events in `trailer/capture/`. The script checks the ROM fingerprint against the retained symbol map.
- [timeline.json](timeline.json) maps trailer seconds to source frame numbers. Each group is a continuous clip. The picture and audio share these edit points. The mixer preserves the original pitch of the cartridge effects when the footage slows down.
- [render.py](render.py) controls the camera, typography, illustrated shots, and transitions. The two illustrated plates are in [art](art/). The included Barlow Condensed and JetBrains Mono typefaces have their licenses in [fonts](fonts/).
- [compose.py](music/compose.py) synthesizes the original 120 BPM score. [master.py](music/master.py) mixes it with 32 cartridge cues and saves the stereo master and a cue sheet in `trailer/music/`.
