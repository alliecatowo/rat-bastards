# Rat Bastards v0.1 verification

**Passed on the delivered cartridge.** Two players completed a ten-turn match using joypad input. Player 1 reached six on turn nine. Player 2 banked three on the last shot of the round, won 7–6, and took the first turn of the rematch. All ten settled-state checksums and all per-tick event sequences matched the shared C fixtures. [Emulator highlights](frames/highlights.gif) · [Inputs and expected events](route.json) · [Recorded results](frames/run.json)

## Cartridge identity

| Field | Verified value |
| --- | --- |
| File | [dist/rat_bastards.gbc](../dist/rat_bastards.gbc) |
| Size | 131,072 bytes / 128 KiB |
| SHA-256 | `5acf477f58232520c02a1a9af889d494c2a80f62c4a0c7873ffca265f556c567` |
| Header title and color flag | RATBASTARDS, `0xC0` (CGB-only) |
| Mapper | MBC5, type `0x1E`. The GB Studio header declares RAM, battery and rumble. P0 uses session RAM for match settings. |
| Integrity | Nintendo logo valid, header checksum `0x35`, independently computed global checksum `0x8581` |
| Source | [GB Studio project](../project/project.gbsproj) and [project-local scene plugin](../project/plugins/rat_bastards/engine) |
| Build | Official GB Studio 4.3.2 CLI, GBDK 4.5.0, SDCC 4.5.1 #15267. [Release build script](../scripts/build.sh) |

The official native build, the main workspace release build, and two independently copied and rebuilt checkouts matched byte-for-byte. GB Studio hashes transient project metadata into its save signature. The release script pins that field to `0x87524018` and repairs the global checksum. The engine's optimizer reported two control-flow simplifications in the dirty pickup-tile loops. The compiled project passed both pickup and refill checks.

The built-in browser opened the official Binjgb export. Its ROM has SHA-256 `1eb9172ddb842ecf0fec755a53889a19b45ca5858bae397ecff7e261061fc468`. A full byte comparison located six differences from the release, the save signature and its checksum. All PyBoy evidence below uses the release SHA above.

## Four milestones

| Milestone | Evidence |
| --- | --- |
| Native physics and turn-taking | An early 128 KiB cartridge ran the custom scene with two placeholder rats and the drain disabled. In that ROM, four joypad-driven shots at angles 4, 28, 55 and 35 demonstrated both players launching, rebounding, braking, collecting, stealing and banking. Banked totals progressed through 1–0, 1–1, 1–1 and 1–3. Its SHA-256 was `938d45aa8308e312d869607699ca800ae60a3a3f9f42348574cef1af9870a683`. |
| Complete match rules | The release replay used every power, a full bag, two steals, multiple deposits and an equal-turn comeback. Deterministic fixtures separately exercised off-turn banking, simultaneous deposits and a tied extra round. |
| Drains and input recovery | Turn one collected cheese and fell. Player 1 respawned empty and took the next scheduled P1 turn. Aim and motion pauses preserved state for 60 frames each. Quick handoff waited 500 frames, then gated held A+B for another 60. Resume, cancel, confirmed restart, confirmed return to title and timeout launch passed. |
| Presentation and rematch | The final ROM showed both instruction panels, score and bag icons, power, brake status, guide, visible transfers, target notice and result controls. One A press from results produced the reset P2 Ready screenshot within nine video frames, including the capture wait. |

[Instructions](frames/instructions-2.png) · [Aiming](frames/aim.png) · [Motion](frames/motion.png) · [Drain](frames/drain.png) · [Theft](frames/theft.png) · [Bank](frames/bank.png) · [Target](frames/target.png) · [Results](frames/results.png) · [Rematch](frames/rematch.png)

## Deterministic checks

All S01–S18 fixtures passed against the production C simulation and controller, including accounting, closing-contact theft, cyclic contention, occupied fallback spawns, gates, pause, restart and match reset. A 160-shot stress run with seed `0x52415453` observed 305 rat-impact ticks and 391 static-impact ticks. AddressSanitizer and UndefinedBehaviorSanitizer also passed. A separate injected fault verified watchdog recovery. No ordinary fixture or release replay needed recovery. [Host test log](host.txt) · [Fixture definitions](../tests/fixtures.c)

The board validator found 168 legal static tile centers, including 24 mutually separated centers. Each possible dynamic blocker can exclude at most one of that separated set. Even with three other rats and all four cheese slots occupied, a fallback remains available.

The title diagnostic ran the same motion, collision, theft, brake, settlement and banking fixture on the cartridge and returned **98D4**, matching the host. The full match additionally checked the live native state against a canonical little-endian checksum after every turn. The harness issued buttons and observed symbols, OAM and the framebuffer. [Native diagnostic](frames/diagnostic.png) · [Release symbols](retail.noi)

## Timing, sprites and sound

- **Timing.** PyBoy 2.7.0 ran at normal speed with graphics and audio emulation enabled. Across 771 simulation ticks, all 761 adjacent intervals within shots were one VBlank. The longest measured physics call took 99,324 CGB CPU clocks. The busiest measured scene update, including its own renderer, took 121,724 of 140,448 double-speed clocks per frame. A continuous Quick-mode rotation launched on aim tick 480, with all 479 adjacent intervals at one VBlank. The profile covers this match and angle sweep. [Per-shot measurements](performance.json)
- **Sprites.** Four legal shots placed two full rats at x66 and x93 on the same arena row, y61. Their four 8×16 halves, active marker and full aim guide occupied nine of ten possible objects on the busiest line. Launch and skid each used six. Four loose cheese were background tiles. A separate match sampled each transient effect in OAM. [Same-row framebuffer capture](scanlines.png) · [OAM measurements](scanlines.json)
- **Sound.** The original hUGETracker loop produced nonzero APU samples. With music muted, actual gameplay produced nonzero samples for all eleven cue streams, including a plain rat impact, theft, bank, drain, Ready, timer warning and match end. Muting both controls produced a zero peak during a launch and collision. The audio excerpt joins captured emulator output and scales its volume for listening. [Captured cues](audio/cues.wav) · [PCM measurements and cue order](audio/audio.json)

## Tuning and remaining validation

At the original opening angles, an untouched medium shot hit the chopping board and returned with an empty bag. Angles 5 and 37 are the smallest symmetric adjustment that let both players collect and keep cheese on that opening shot. The release retains the specified arena and physical defaults.

Early native timing showed missed frames on curved contacts and during held rotation. Bounded contact arithmetic, broad-phase rejection, a clipped aiming ray, dirty bag digits and deferred steal text brought the measured interactions within budget. The bag update and moving cheese begin on the contact frame.

**Human two-player sessions and a physical Chromatic run remain pending.** The emulator verified the gameplay and timing reported above. Whether players understand a reversal at a glance, exploit den camping, favor the first shot, or voluntarily request a rematch still needs tabletop observation.

## Reproduce

Run from the repository root. Host fixtures need a C11 compiler. The native checks used Python 3.13, PyBoy 2.7.0, Pillow 12.3.0 and NumPy in the ModRetro emulator environment. Set `PY` to that environment's Python executable or use a Python environment with these packages.

```sh
./scripts/build.sh
./tests/run.sh
./tests/run.sh --route > /tmp/rat-bastards-route.json
cmp /tmp/rat-bastards-route.json verification/route.json

PY="${PY:-python3}"
rom=dist/rat_bastards.gbc
symbols=verification/retail.noi
"$PY" tests/cartridge.py "$rom" "$symbols" build/checks/frames --diagnostic 98D4
"$PY" tests/scanlines.py "$rom" "$symbols" build/checks/oam
"$PY" tests/sound.py "$rom" "$symbols" build/checks/audio
"$PY" scripts/profile_rom.py "$rom" "$symbols" --output build/checks/timing.json
```

For a changed game, use the fresh symbol map from the build, regenerate the expected route and compare the diagnostic against the new host result. The retained symbols identify this release only.
