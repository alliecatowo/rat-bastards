<h1 align="center">Rat Bastards</h1>

<p align="center">
  <a href="LICENSE-MIT"><img alt="License: MIT OR Apache-2.0" src="https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue"></a>
  <img alt="Platform: Game Boy Color" src="https://img.shields.io/badge/platform-Game%20Boy%20Color-5a3e8c">
  <img alt="Players: 2 (Pass & Play)" src="https://img.shields.io/badge/players-2%20(pass%20%26%20play)-d97706">
</p>

<p align="center">
  <strong>A two-player Game Boy Color game for one handheld.</strong><br/>
  Raid the midnight kitchen, ricochet off the chopping board, steal a rival's cheese, and get home with the bag.
</p>

<p align="center">
  <img src="trailer/art/hero.png" alt="Rat Bastards pixel-art key art: two rival rats battling over cheese in a midnight kitchen" width="800">
</p>

**Play** with [the cartridge](dist/rat_bastards.gbc) · **Edit** [the GB Studio project](project/project.gbsproj) · **Verify** via [the verification report](verification/REPORT.md) · **Watch** [The Midnight Job (36s trailer)](dist/rat-bastards-trailer.mp4) ([editable film project](trailer/README.md))

## Gameplay in motion

<p align="center">
  <img src="verification/frames/highlights.gif" alt="Verified 10-turn Game Boy Color emulator match highlights" width="360">
</p>

| Title screen | Aim & power guide | Mid-shot cheese steal | Banking at the den |
| :---: | :---: | :---: | :---: |
| <img src="verification/frames/title.png" alt="Rat Bastards title screen with Play, How to Play, and Options" width="180"> | <img src="verification/frames/aim.png" alt="Aiming trajectory dots, power meter, and kitchen board" width="180"> | <img src="verification/frames/theft.png" alt="Player 1 colliding with Player 2 to steal carried cheese" width="180"> | <img src="verification/frames/bank.png" alt="Player 1 banking carried cheese inside their den" width="180"> |

## At the table

1. Choose **Play**. Pass the handheld to the player shown on screen and press **A** for Ready.
2. Release the action buttons. Use **Left / Right** to aim and **Up / Down** to select low, medium, or high power. The dots end at the first wall, blocker, or intervening rat.
3. Press **A** to launch. Press **B** once to brake. Every rat keeps its new position for the next turn.

Either rat can collect cheese while the shot plays out. A bag holds three. A direct closing hit lets the shooter steal one from each rival per shot if there is room. The drain empties a rat's bag. Once the entire board stops, every rat inside its own den banks its whole bag, including a rival you pushed home. Fallen rats then respawn and the kitchen refills.

The bag icon shows carried cheese. The house shows the permanent score. Player 1 has a pink diamond, Player 2 has green double bars. Bank six and **finish the round**. A tied high score earns another full round. **Rematch** switches who shoots first.

**Start** pauses during aim or motion. Resume, restart the match, or return to the title. Restart and Title ask for confirmation. A restart preserves the starter. **Options** offers untimed aim or an eight-second Quick clock and separate music and sound switches. Options last until power-off.

## Play in an emulator

Open [dist/rat_bastards.gbc](dist/rat_bastards.gbc) in a Game Boy Color emulator such as SameBoy, or open [project/project.gbsproj](project/project.gbsproj) in GB Studio 4.3.2 and choose **Run**. In the ModRetro preview, use the arrow keys, **Z** for A, **X** for B, and **Enter** for Start. Two people can share the same controller or keyboard.

In Codex, select `project/project.gbsproj` with the ModRetro plugin and open its native web preview. For a standalone browser export, use the official CLI and serve the resulting directory locally:

```sh
gb-studio-cli make:web project/project.gbsproj project/build/web
python3 -m http.server 8000 --directory project/build/web
```

Open `http://localhost:8000` in a browser to run the exported cartridge in Binjgb. A Chromatic-compatible flash cartridge can run the native ROM on the handheld. Physical play has yet to be verified.

## Build the cartridge

The release uses **GB Studio CLI 4.3.2**, its **4.2.3-v3** build-tools bundle, **GBDK 4.5.0**, and **SDCC 4.5.1 #15267**. The verified host was Apple silicon with Node **24.22.2** and a POSIX shell. In a ModRetro setup with that CLI installed at its standard macOS location, run the following from the checkout:

```sh
./scripts/build.sh
```

The script also accepts a `gb-studio-cli` executable on `PATH` or an explicit path to the official JavaScript CLI. The selected CLI must have its matching `appData`, platform build tools, and dependencies:

```sh
GB_STUDIO_CLI="/path/to/gb-studio/out/cli/gb-studio-cli.js" ./scripts/build.sh
```

The output is `dist/rat_bastards.gbc`. The compiler's symbol file is `project/build/rat_bastards.noi`. The release script stabilizes GB Studio's four-byte save signature and updates the global ROM checksum. This makes independent checkouts produce the same cartridge. The game keeps its settings in RAM.

## Edit the game

| Path | Contents |
| --- | --- |
| `project/project.gbsproj` | Color project, Midnight Kitchen scene, native scene type, authored background, and editable music event |
| `project/plugins/rat_bastards/engine/include/rb_config.h` | Physics constants, opening aim, and pool limits |
| `project/plugins/rat_bastards/engine/include/rb_board.h`, `src/rb_sim.c` | Geometry, spawn points, deterministic solver, rules, and replay checksum |
| `project/plugins/rat_bastards/engine/src/rb_control.c` | Button edges, gate, aim clock, pause, and match progression |
| `project/plugins/rat_bastards/engine/src/rb_render.c` | Native menus and their text, HUD, guide, sprite poses, and feedback |
| `project/assets/`, `art/` | Editable pixel art, palettes, font, and conversion scripts. See [the art guide](art/README.md). |
| `project/assets/music/night_shift.uge` | Original editable hUGETracker score. `audio/compose.py` recreates it. |
| `project/plugins/rat_bastards/engine/src/rb_audio.c` | Original prioritized sound-effect sequences passed to the GB Studio mixer |

The engine owns input polling, display synchronization, shadow OAM transfer, and the music timer. The scene's small rendering hook appends its objects to the current shadow buffer. The same portable C module runs the cartridge physics and host fixtures. There is one arena and two playable rats.

## Verify a checkout

```sh
./tests/run.sh
./tests/run.sh --shot RB1/home 57 2 16
```

The second command replays a shot from the home setup with angle 57, high power, and a brake at simulation tick 16. The [verification report](verification/REPORT.md) includes commands for the exact-ROM joypad, sound, and sprite checks. On the title screen, **Select + Start** runs the built-in cross-compiler fixture. **B** returns to the game.

The [implementation specification](RAT_BASTARDS_CODEX_SPEC.md) includes the release's tuning and integration decisions.

## Licence

Licensed under either of [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
