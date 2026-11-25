# Rat Bastards implementation specification

Version 1.0 — 24 November 2026

## Delivered version 0.1

This checkout implements the two-player P0 game in a GB Studio 4.3.2 color project. Midnight Kitchen uses the project-local RAT_BASTARDS engine scene type. Its controller owns the menu and turn state. GB Studio supplies the frame loop, joypad polling, music timer and double-buffered OAM transfer. The scene uses a small rendering extension to append its native sprites to the engine's current buffer. The standalone ROM and the emulator-backed web export both use that project.

### Tuning and implementation decisions

- The opening aim angles are **5 and 37** on the clockwise 64-direction dial. The original 0 and 32 sent an untouched medium shot directly into the blocker and home with an empty bag. The new symmetric angles give each player a visible cheese pickup without changing the shot's power. The timer remains untimed by default.
- The original arena geometry, launch speeds, wall and rat restitution, drag, brake duration and multiplier, rest threshold, solver order and watchdog are retained. The first playable cartridge ran with the drain disabled. The release uses the authored six-pixel drain.
- The guide shows the initial ray. Three dots and an endpoint mark the first static obstruction; a different end marker indicates another rat. Cheese is drawn on the background because all eight pad centers align with tiles. The same den geometry drives the authored image and the scoring test.
- The HUD identifies players with a diamond or double bar as well as palette and number. Steals update bags immediately and send a cheese across the contact. A short text notice follows on a quiet tick. Deposits send a distinct effect toward the permanent score.
- Collision arithmetic uses bounded integer operations and immutable lookup data on the SM83. Impulse quantization guards kinetic energy on grazing contacts. These choices preserve fixed-time, integer simulation at native speed. Final profiling and canonical checksums are recorded in `verification/REPORT.md`.
- All menu copy and controls are editable in the project-local scene source. The original loop is an editable `.uge` tracker asset. Music and effects use the engine mixer. The session keeps option values in RAM.
- Packaging stabilizes the compiler-generated four-byte save signature and the corresponding cartridge checksum to support byte-for-byte independent builds.

## Implementation directive

Implement Rat Bastards as a native Game Boy Color game playable on ModRetro Chromatic. Deliver a complete two-player game on one handheld: players pass the device between short turns, launch their rats like billiard balls, collect and steal cheese, and bank it by stopping at home.

Build the complete P0 scope in this specification. Work through the milestones, compile the real cartridge, playtest that cartridge, fix observed problems, and provide the source and playable build. Make routine implementation decisions independently and record meaningful departures from this specification. Preserve any supplied repository instructions, existing project, and unrelated work.

The immediate implementation target is version 0.1: one good arena, two players, all core interactions, clear feedback, a complete match, and immediate rematches. P1 and P2 describe subsequent expansion. Their dependencies must not delay a complete P0 delivery.

The design defaults below are starting values for playtesting. Rules marked authoritative define version 0.1. Values marked tunable may change when measured play or native performance justifies it; update the configuration, documentation, and relevant fixtures together.

## Product and experience

**Working title:** Rat Bastards.

**Pitch:** You are the pinball. Your friends are carrying the loot. Every shot can change the position they have to play from next.

Players are tiny criminal rats raiding a kitchen after midnight. The entire shared arena remains visible. Rats slide, bounce, collide, and steal. A shot can collect a useful bag, ruin a rival's return route, accidentally score for that rival, or leave the victim with a better opportunity.

The experience should produce three repeatable moments:

1. A clever shot: collect or steal, rebound, and stop at home.
2. A malicious shot: take cheese and deliberately displace another player.
3. A reversal: a position intended to hurt someone becomes their next great shot.

A player should understand the essentials from this instruction:

> Get cheese. Stop in your den to score. Hit another rat to steal. A launches. B brakes once.

The primary pleasures are readable physical consequences, greed, tactical positioning, and personal rivalry. Keep the live board and the next shot central to the experience.

## Platform and delivery contract

Target a genuine Game Boy Color cartridge, with the intended CGB compatibility flag confirmed from its header. The display is 160 by 144 pixels. A native browser preview, when available, must run the compiled cartridge in an emulator. The final artifact must also be usable independently of that preview. Sources for platform facts appear at the end.

For a fresh project, use a real GB Studio color project with a project-local engine plugin defining a Rat Bastards scene type for the physics arena. Keep menus, assets, and authored scenes editable. Inspect the installed GB Studio version and its scene-plugin examples before defining the plugin manifest and engine integration.

GB Studio's documented extension system supports custom scene types with native initialization and per-frame update functions. Use a small native simulation module behind that adapter. Preserve the engine's rendering, audio, and input ownership rather than installing conflicting loops or interrupt handlers.

If the supplied repository already uses a native GBDK project, preserve that established build system and implement the same game there. A demonstrated blocker in the default integration can justify a documented native alternative. Keep the delivered source reproducible and identify the actual build path used.

Required final outputs:

- Editable native project and all source assets.
- A native cartridge, preferably named rat_bastards.gbc.
- A build command or script that works with documented dependency versions.
- A README with controls, game rules, build instructions, and emulator instructions.
- This specification, updated for intentional implementation changes.
- A verification report tied to the delivered cartridge's SHA-256.
- Genuine emulator screenshots or a short capture showing the implemented game.
- A native playable preview when the available environment supports it.

Cartridge compilation, emulator play, human play, and physical Chromatic testing are separate verification levels. Report each accurately.

## Priorities

| Priority | Required result |
| --- | --- |
| P0 | Complete two-player hot-seat game, one arena, launch and brake, deterministic collisions, collecting, stealing, banking, drain and respawn behavior, match completion, instructions, essential sound and visual feedback, rematch, native build and verification. |
| P1 | Three- and four-player hot-seat modes with authored layouts, additional boards, richer character animation, a short cup, optional rivalry statistics, further audio polish. |
| P2 | Two-player link-cable mode, additional cosmetic unlocks, experimental modes. |

Use data structures that can hold four rats, but expose only the player counts that have passed their own gameplay and rendering checks. Version 0.1 ships with two-player play.

An AI opponent, character abilities, an inventory of weapons, progression economies, and online services are outside the first release.

## Authoritative core rules

### Match setup

- Two players start with zero banked and zero carried cheese.
- Maximum carried cheese is three per rat.
- The score target is six banked cheese.
- Each player has one home den and one normal home spawn.
- Player order is fixed for the match.
- A round consists of one turn for every player in that order.
- The first initial match starts with Player 1. Each rematch rotates the starting player; positions and identities remain associated with the same player.
- Rats remain where they stop between turns, except when a drain requires a respawn.
- Every player always receives their scheduled turn. Falling does not eliminate a player or skip a turn.

### Launch and movement

On their turn, the active player selects an angle and one of three launch powers, then launches their rat. All other rats begin at rest but can move through collisions.

During shot resolution, the active player can activate their brake once. They cannot steer after launch. Other players have no reactive controls during that turn.

Equal masses and a common collision radius apply to all rats. Carried cheese does not change mass, speed, launch power, friction, or braking in version 0.1.

### Collecting loose cheese

Any on-board rat can collect cheese during shot simulation, including a rat moved by another player's shot.

A pickup succeeds when its center is within eight pixels of an eligible rat's center and that rat carries fewer than three cheese. Eight pixels is the complete center-to-center capture distance; do not add the rat radius again. Use the same eight-pixel rat exclusion distance when checking pickup clearance for refill and respawn. For pickup-versus-static-geometry checks, use a three-pixel pickup radius. Remove a collected pickup immediately and increment that rat's carried count.

A full bag leaves the pickup on the board. Pickups are never awarded by handoff, respawn placement, replenishment, or cleanup outside shot simulation.

Process occupied pickup slots in ascending slot ID. If multiple rats qualify for one pickup in the same substep, award it to the nearest rat center. Resolve exact distance ties using cyclic player order beginning with the active player. Award each pickup exactly once.

### Stealing

During a shot, a qualifying direct collision between the active rat and another rat may transfer one cheese from that rival to the active rat.

A transfer requires:

- A genuine closing collision event, not stationary overlap or positional correction.
- The victim carries at least one cheese.
- The active rat carries fewer than three.
- The active rat has not already successfully stolen from that victim during this shot.

Mark a victim's theft bit only after a successful transfer. A hit against an empty rival does not consume the allowance.

The active rat remains the only potential thief throughout its shot. Its direct collisions qualify even if another moving rat rebounds into it after the active rat has stopped. Collisions between two inactive rats only transfer momentum.

Repeated hits on an already-robbed rival still move bodies but transfer no more cheese. A full thief or an empty victim also leaves the collision physics intact.

Track actual contact events so unresolved overlap does not create a stream of new hits. Contact separation alone never awards a theft.

For simultaneous eligible victims competing for the last bag slot, process their theft events in cyclic player order beginning immediately after the active player.

### Settlement and banking

Banking occurs once, after the entire surviving board has settled.

Check every on-board rat's final position. If its center is inside its own authored den scoring rectangle, transfer its whole bag to its banked score and set its carried count to zero.

The scoring rectangle is the visible den interior. Use the same coordinates for rendering and the scoring test. Version 0.1 uses a center-in-rectangle check with inclusive minimum and exclusive maximum bounds.

This rule permits off-turn banking. Pushing a rival home can score for that rival.

Passing through a den during motion does not bank. Briefly stopping there while another body remains in motion does not bank. A rat may subsequently be knocked out before global settlement.

Bank in place. Successful banking does not teleport a rat, confer immunity, or create a physical barrier. Banked cheese is permanent.

Resolve all deposits before evaluating the winner. Deposit animations must not determine who wins.

### Drains

A rat falls when its center enters the authored drain capture circle. The visible hole must communicate that capture area.

On falling:

- Remove the rat from physical collision and pickup processing for the rest of the shot.
- Discard its carried cheese and set its carried count to zero.
- Preserve its banked score.
- Keep simulating the other rats.
- Disable further brake control if the active rat fell.
- Queue an empty, stationary respawn after banking.

Drained cheese does not become additional world pickups. The ordinary replenishment system supplies fresh cheese later.

A contact that knocks a rat into a drain resolves its valid theft before the drain loss. All cleanup respawns happen after the shot's banking evaluation.

### Respawning

Attempt the rat's authored home spawn first, then its authored nearby fallbacks in order. If these are occupied, search legal tile centers by increasing squared distance from home, breaking ties by y and then x.

A valid spawn must fit the whole collision circle and must not overlap a wall, solid obstacle, drain capture area, another rat, or a loose-cheese pickup area.

When multiple rats need respawning, process them in cyclic order beginning with the next player due to act. Newly placed rats block subsequent placements.

Respawn with zero velocity and zero carried cheese. Do not move existing rats to make room, award pickups during placement, or skip the respawning player's turn.

The board validator and fixtures must prove that at least one legal position exists for every queued respawn. A failure to find a position is a development error with retained state, not a reason to place a rat inside another object.

### Cheese replenishment

Use a fixed pool of four loose cheese slots and eight authored central spawn pads.

Fill toward four loose cheese at match initialization and after each shot's banking and respawns. Replenishment happens before the next Ready screen.

Maintain a cyclic cursor through the eight pads. If four pickups already exist, return immediately without examining pads or changing the cursor. Otherwise examine each pad at most once per refill attempt, advancing the cursor on every examined pad. Stop immediately when the pool reaches four. Spawn only when there is an available pickup slot and the location is clear of rats, solids, drains, and existing pickup areas.

Skip blocked pads. If fewer than four pickups fit, continue the match with that number and retry after the next shot. Never spawn directly under a parked rat or delay a turn waiting for a spawn.

There is no mid-shot replenishment. A player sees the completed board before accepting their next turn.

### Winning and ties

At the end of each complete round:

1. If nobody has at least six banked cheese, continue.
2. If the highest banked score is at least six and has one owner, that player wins.
3. If the highest qualifying score is tied, play another complete round and compare again.

All players remain active during extra rounds. In future group play, a player outside an earlier tie can catch up and win.

Announce that the target has been reached, but complete the current round. Do not award an immediate victory in the middle of another player's turn.

The winner screen shows final banked totals and offers Rematch and Title. Rematch resets all match data and rotates the starting player.

## Controls and input rules

| State | Input | Result |
| --- | --- | --- |
| Handoff | Fresh A press | Accept the device and prepare to aim. |
| Aim | Left or Right | Rotate aim by one angle step. Holding repeats after a short delay. |
| Aim | Up or Down | Select high, medium, or low power, clamped at the ends. |
| Aim | Fresh A press | Launch using the displayed angle and power. |
| Shot | Fresh B press | Activate the one available brake. |
| Aim or shot | Start | Pause, freezing simulation and the aim clock. |
| Pause | Resume | Return through an input-release gate to the same state. |
| Menus | D-pad, A, B | Navigate, confirm, back. |

Use 64 equally spaced aim directions initially. A 64-entry direction lookup table is sufficient; do not compute trigonometry at runtime.

Suggested aim repeat: immediate first step, 12-tick initial delay, then one step every 3 ticks. Treat these as tunable.

Default power is medium. Retain each player's last selected power and angle during a match; reset initial angles toward the arena center on a new match.

After Ready, wait for A, B, and Start to be released before enabling launch and starting the aim clock. Clear stale edge state on every handoff, pause transition, and rematch.

A and B pressed together to launch do not also brake. A brake requires a new B edge on a later simulation tick. Holding B never repeatedly brakes.

Offer two aim-clock settings: Untimed and Quick at eight seconds. Default version 0.1 to Untimed for teaching and early tuning. Quick is selected from Options; its clock begins only after Ready and release gating. It pauses with the game and never runs during device handoff.

Quick-mode expiry launches the currently displayed shot. Give a visible countdown and short warning sounds before expiry.

## Turn state machine

Keep turn state explicit. Do not spread progression across unrelated animation callbacks.

| State | Responsibility and exit |
| --- | --- |
| Title | Play, How to Play, Options. |
| Match initialization | Reset authoritative state, spawn rats, fill cheese, choose turn order. |
| Handoff | Identify the next player; world and timers frozen; wait for Ready. |
| Release gate | Wait for stale action buttons to be released. |
| Aim | Change angle and power, render guide, launch or pause. |
| Simulate | Advance all bodies at fixed ticks; accept one brake; collect events. |
| Resolve | Deposit all eligible bags, respawn fallen rats, refill cheese. |
| Round check | On the last turn of a round, evaluate scores and ties. |
| Match end | Show results and accept Rematch or Title. |
| Pause overlay | Preserve the underlying state, physics, and clock; resume through a release gate. |

A turn advances exactly once after Resolve. A shot does not finish merely because its active rat stopped or fell. It finishes when every surviving body settles.

Keep the banking and refill feedback brief, approximately 0.3 seconds total by default. Players can inspect the resulting board during the next Handoff.

## Physics specification

### Core approach

Use a small deterministic, fixed-point, two-dimensional circle simulation. Rats are equal-mass circles. The initial world consists of straight walls, one axis-aligned rectangular blocker, and one drain region.

The native simulation must be independent of rendering and sound. Hardware input becomes an explicit per-tick input value. Simulation produces game events that the presentation layer consumes.

Use one simulation tick per emulated video frame, approximately 60 ticks per second, with two collision substeps per tick. This is a target that must be profiled. A documented fixed 30 Hz alternative is acceptable only if native measurements require it, real-time tuning is adjusted consistently, and the delivered configuration and fixtures specify the actual cadence.

Never use host wall-clock time, variable delta time, or unrecorded random calls to advance authoritative physics.

### Numerical representation

Recommended storage is signed 16-bit position and velocity values in units of 1/64 pixel. This gives a position range of approximately minus 512 through plus 512 pixels and covers the arena safely.

Signed 16-bit values with eight fractional bits cannot represent all positive screen x coordinates; do not silently use that representation for positions.

Use explicit-width integer types. Promote operands before multiplication, squared distance, or dot products. Prove intermediate bounds and use 32-bit temporaries where needed; assigning an already-overflowed product to a larger destination is insufficient.

Avoid implementation-dependent signed shifts, integer-promotion assumptions, and host-specific rounding. Define signed rounding helpers and share them between native and host-test builds.

Precompute direction tables. Use broad-phase rejection before expensive collision math. Keep invariant assets and tables in ROM. The GBDK guidance listed in the references explains relevant integer, lookup-table, and performance considerations.

### Initial tunable configuration

| Parameter | Initial value |
| --- | --- |
| Rat collision radius | 5 pixels |
| Rat visual footprint | Approximately 16 by 16 pixels |
| Position scale | 64 fixed units per pixel |
| Aim directions | 64 |
| Low launch speed | 1.25 pixels per simulation tick |
| Medium launch speed | 2.0 pixels per simulation tick |
| High launch speed | 2.75 pixels per simulation tick |
| Ordinary surface drag | Multiply velocity components by 127/128 once per full tick, with explicit rounding toward zero |
| Wall restitution | 7/8 of incoming normal velocity |
| Rat restitution | Start with 7/8 along the collision normal |
| Brake | Multiply active velocity by 3/4 for each of six full ticks after its single activation, in addition to ordinary drag |
| Rest threshold | Absolute value of each velocity component at or below 4 fixed units, equivalent to 1/16 pixel per tick |
| Global rest confirmation | Six consecutive ticks with every surviving body at rest |
| Shot watchdog | 240 simulation ticks at the nominal 60 Hz cadence |
| Rat-to-cheese pickup distance | 8 pixels center to center |
| Loose-cheese limit | 4 |
| Carry limit | 3 |
| Score target | 6 |

These defaults require playtesting. Place them together in a named configuration module. Change feel deliberately rather than scattering new values throughout the code.

A valid brake activation sets its remaining duration to six ticks. Apply the first brake multiplier at the end of that same full tick, after ordinary drag, then decrement the counter after each application. Exactly six applications occur unless the active rat falls or the shot resolves sooner.

Use a rounding-consistent subdivision method so two substeps sum to the intended whole-tick displacement. Do not repeatedly truncate away odd fixed-point remainders in one direction.

At rest, snap velocity to zero. Normal shots should visibly finish in roughly two to four seconds or less. If the watchdog fires, retain the pre-recovery state and a fault flag, perform the final bounded static cleanup, zero every surviving rat's velocity, and enter Resolve exactly once. Debug builds display the watchdog fault. Any watchdog activation during required verification fails that check and requires investigation; forced resolution is recovery behavior, not a normal way to end shots.

### Collision behavior

- Resolve wall contacts using the rat's radius and legal center bounds.
- Resolve rectangle contacts using the closest point or an equivalent correct corner treatment; do not treat a diagonal corner as a large invisible square.
- Resolve equal-mass rat collisions along their contact normal. Preserve tangential motion apart from ordinary drag.
- Apply impulses only when the pair is closing.
- Separate overlaps with bounded positional correction.
- Within each substep, use exactly two solver passes. Each pass resolves static geometry in ascending rat-ID order, then rat pairs in lexicographic order: (0,1), (0,2), (0,3), (1,2), (1,3), (2,3), omitting absent IDs. Finish with one static-geometry cleanup pass. Record an intentional solver change as a simulation-version change.
- For exact coincident centers, use relative velocity or a deterministic pair-ID normal; never divide by zero.
- Contact correction must not award theft, collect a remote pickup, increase kinetic energy without a defined source, or push bodies through a wall.
- Validate maximum-power and clustered contacts. Increase substeps or improve swept checks if tunneling is observed.
- Derive visual positions from simulation state; keep the authoritative geometry out of VRAM.

### Authoritative processing order

For each full simulation tick:

1. Read the recorded input edge; activate a valid brake once.
2. Run the substep sequence below exactly twice, finishing all its event processing before starting the next substep.
3. Apply ordinary drag and any active brake friction once for the full tick.
4. Snap resting velocities and update global settlement.
5. Emit presentation events without letting animation or sound change authoritative state.

Within each of the two substeps:

1. Integrate displacement and resolve physical contacts using the fixed solver order.
2. Apply qualifying direct-theft events from those contacts.
3. Process drain entry and remove fallen bodies.
4. Process remaining loose-cheese pickups with the stated contention rule.

If multiple contacts and pickups happen close together, this ordering is the rule. Physics code, tests, replays, and any later link implementation must agree.

After global settlement:

1. Bank every eligible rat.
2. Respawn queued rats.
3. Replenish loose cheese.
4. Advance the completed-turn count.
5. If the round is complete, evaluate winner or tie.
6. Enter the next Handoff or Match end.

## Initial arena

Use a fixed camera. Reserve the top 16 screen pixels for the HUD. The gameplay area below it is 160 by 128 pixels.

All coordinates in this section are local to that gameplay area. Rendering adds 16 to y. Rectangles use minimum-inclusive, maximum-exclusive bounds.

| Element | Initial coordinates |
| --- | --- |
| Playfield | x from 0 to 160, y from 0 to 128 |
| Inside boundary of enclosing walls, with the outside solid | x from 8 to 152, y from 8 to 120 |
| Player 1 den scoring rectangle | x from 12 to 36, y from 48 to 80 |
| Player 1 home spawn | 24, 64 |
| Player 1 fallback spawns | 24, 48; 24, 80; 40, 64 |
| Player 2 den scoring rectangle | x from 124 to 148, y from 48 to 80 |
| Player 2 home spawn | 136, 64 |
| Player 2 fallback spawns | 136, 48; 136, 80; 120, 64 |
| Central rectangular chopping board | x from 72 to 88, y from 48 to 80 |
| Drain center and capture radius | 80, 104; radius 6 |
| Cheese spawn pad 0 | 60, 36 |
| Cheese spawn pad 1 | 100, 92 |
| Cheese spawn pad 2 | 100, 36 |
| Cheese spawn pad 3 | 60, 92 |
| Cheese spawn pad 4 | 52, 60 |
| Cheese spawn pad 5 | 108, 60 |
| Cheese spawn pad 6 | 68, 28 |
| Cheese spawn pad 7 | 92, 28 |

Initialize the spawn cursor at zero. The first four pickups therefore begin in balanced pairs around the central obstacle. Validate every authored spawn and den against the real collision geometry.

The den outline must visibly match its scoring rectangle. The den is ordinary floor, not a pocket that captures moving rats.

Prove the launch, theft, and banking loop with the drain disabled during the earliest physics milestone. Enable the specified drain and its complete recovery behavior before finishing P0.

These coordinates are an initial authored layout, not a claim that the map is balanced. Adjust geometry after native playtests when paths are uninteresting, safe collection loops dominate, or bank approaches become unreasonable. Keep the board data, drawing, guide geometry, and test fixtures synchronized.

## Aiming guide and visual clarity

Show a clear active-rat marker, a direction guide, and the selected power.

The guide predicts the initial ray and first collision against static walls or the fixed blocker. It should respect the rat radius. Stop or mark uncertainty at an intervening rat; do not claim a precise multi-body trajectory.

A first static rebound can be shown if the budget permits. A shorter honest guide is preferable to an inaccurate prediction. The guide uses the same authoritative board geometry as the simulation.

During motion, make a stolen cheese visibly travel from victim to thief. Update carried indicators immediately. Banking gets a different cue and moves the bag into the permanent score.

At Handoff, identify the next player by number, color, and shape. Keep enough of the board visible to understand the consequence of the previous shot.

The active player, each carried count, each banked score, and the brake's availability must remain legible. Color alone must not encode player identity.

## Art direction and asset budget

Use expressive pixel art with a grimy midnight-kitchen atmosphere. The rats are petty thieves treating scraps like a major heist.

A suitable palette family combines charcoal, dusty pink, warm cream, cheese yellow, and a muted kitchen green. Assign player palettes and markings with strong contrast against the floor.

Required P0 art:

- One arena tileset and tilemap.
- Two distinguishable rat appearances built from a shared animation set.
- Den markings and player identifiers.
- Cheese, bag-state indicators, and the drain.
- A compact bitmap font and HUD symbols.
- Launch, skid/brake, theft, banking, and drain feedback.
- Title, instruction, handoff, and result presentation.

Useful rat animations include a launch crouch, flattened ears in motion, claw marks when braking, a startled theft reaction, and a smug deposit. Start with a small reusable set; preserve collision readability.

The native hardware permits 40 hardware sprites total and no more than 10 on a scanline. A 16 by 16 rat can use two 8 by 16 hardware sprites when the chosen engine layout supports that mode. Budget the actual engine allocation, not only the theoretical hardware limit.

Render static cheese and den details as background tiles where practical. Show carried counts in the HUD and/or rat frames rather than adding three separate moving cheese sprites per rat.

For four-player work, four rats alone may consume eight sprites on one scanline. Design guide markers and effects around that fact. Essential actors may not disappear to make room for decoration.

Write only dirty tile regions at safe times through the engine's supported rendering path. Preserve background tiles when temporary guides are erased. Keep art source files and conversion scripts with the project.

## Audio

Use original, licensed, or clearly compatible source material. Keep source music and sound assets editable.

P0 needs distinct cues for launch, wall hit, rat impact, successful theft, pickup, bank, drain, Ready, and match end. Prioritize sounds that explain the current shot.

Aim for a short, mischievous bass-driven chiptune loop with crisp percussion. Keep important effects audible over it. Basic sound settings should allow music and effects to be muted.

Audio event priorities should prevent a cluster of ordinary impacts from suppressing a theft, drain, or bank cue. Music or sound playback must not delay simulation, mutate game state, or consume player input.

Richer soundtrack content belongs after the core feels good.

## UI and teaching

Title options: Play, How to Play, Options.

Play starts the two-player match without character-selection friction. Options contains the aim-clock choice and sound settings. Keep these settings for the current session; persistent save support is optional for version 0.1.

Use two short instruction panels:

1. Left/right aims. Up/down chooses power. A launches. B brakes once.
2. Carry up to three. Hit a rival to steal one. Stop in your den to bank. Target six; finish the round.

The HUD must distinguish carried cheese from banked score. Use a bag icon for carried and a den or bank icon for permanent score.

Display TARGET REACHED and FINISH ROUND briefly when appropriate. In a tied qualifying round, display TIED — ONE MORE ROUND.

Pause offers Resume, Restart match, and Title. Restart and Title require a second local confirmation because they discard the ongoing match. Restart clears the match while preserving its current starting player and chosen options; only result-screen Rematch rotates the starter. This is an in-game interaction, not a development approval workflow.

A rematch should need one confirmation from the result screen and take approximately one second to reach the first Ready screen once assets are resident.

## Suggested code organization

Keep the authoritative simulation small enough to build in both the native toolchain and a host-side test executable.

| Module | Responsibility |
| --- | --- |
| rb_config | Tunable constants, limits, simulation version. |
| rb_state | Match, rat, pickup, turn, and shot structures. |
| rb_physics | Fixed-point motion, world contacts, rat contacts, settlement. |
| rb_rules | Pickups, theft eligibility, banking, drains, respawn, refill, win checks. |
| rb_board | Authored geometry, dens, spawns, spawn pads, validation. |
| rb_input | Button edge handling, aim controls, Ready and pause release gates. |
| rb_scene | GB Studio scene adapter or equivalent native application glue. |
| rb_render | Hardware-safe sprites, tile updates, guides, HUD, animations. |
| rb_audio | Music and prioritized sound events. |
| rb_tests | Host simulation scenarios and native comparison fixtures. |

Prefix custom globals and engine interfaces with rb_ or an equally specific namespace.

Recommended authoritative fields include:

- Match: player count, stable player IDs, starting player, round index, turn index, state, aim-clock option.
- Rat: fixed-point position and velocity, carried count, banked count, fallen flag, saved aim and power.
- Shot: active player, tick index, brake used flag, brake ticks remaining, successful-theft victim mask, contact state, settlement counter, watchdog flag.
- World: pickup-slot occupancy and positions, refill cursor, immutable board definition.
- Input: explicit per-tick button edges or a compact action representation.

Keep bounded arrays and explicit pool limits. Avoid heap allocation during matches.

Render state and cosmetic randomness are not authoritative. Do not checksum raw C structures with padding; serialize authoritative fields in a defined order when computing replay or verification hashes.

A compact debugging shot record can contain initial state, angle index, power index, and brake tick, with a sentinel for no brake. This supports reproducible bug reports without requiring a general replay UI.

## Required verification

### Simulation fixtures

Exercise the shared native simulation code. Host tests must not be a separate reimplementation of the rules.

| ID | Scenario and required outcome |
| --- | --- |
| S01 | Same initial state and input ticks produce identical authoritative results. |
| S02 | Cheese accounting across a shot equals initial total plus explicit refill creations minus explicit drain discards; transfers and banking preserve totals. |
| S03 | Maximum-power wall and corner shots remain inside legal geometry and do not gain energy from corrective contacts. |
| S04 | Head-on, glancing, coincident-center, and clustered rat contacts resolve without permanent overlap, division by zero, or stuck turns. |
| S05 | Hit one victim twice in a shot: at most one successful theft. Hit another victim: one more is possible if capacity remains. |
| S06 | Inactive-to-inactive collision transfers momentum and no cheese. Stationary contact creates no free theft. |
| S07 | A full bag leaves loose cheese in the world and does not remove a victim's cheese on impact. |
| S08 | Competing pickups have one deterministic owner. A later valid theft from a formerly empty victim follows the successful-transfer rule. |
| S09 | Crossing a den does not bank. Settling inside one's own den does. Settling inside another den does not. Off-turn banking succeeds. |
| S10 | Multiple qualifying deposits resolve before the end-of-round winner comparison. |
| S11 | Drain loss removes carried cheese only, the other bodies finish moving, and the fallen player receives its next scheduled turn. |
| S12 | Occupied home spawns, occupied fallbacks, and multiple simultaneous respawns produce distinct legal positions without pickups or displaced bystanders. |
| S13 | Refill skips occupied pads, never exceeds four pickups, advances its cursor deterministically, and continues when fewer than four fit. |
| S14 | Held B and repeated B presses produce one brake. Ready, launch, and pause edges do not leak into another state or player. |
| S15 | A stopped or fallen active rat does not end the shot while another rat is moving. |
| S16 | Reaching six, completing the round, tied extra rounds, winning, and rematching follow the specified lifecycle. |
| S17 | Pause freezes physics, shot ticks, and aim timing. Handoff never consumes aim time. |
| S18 | Rematch clears bags, banked scores, inputs, contacts, theft mask, brake state, fallen flags, refill state, and old winner state. |

Add one short, fixed-seed collision stress run to find impossible states. Keep it bounded and reproducible.

If host tests are used, run a representative fixture in the native build and compare a canonical result checksum. Include motion, collision, theft, and banking so native arithmetic differences are exercised.

### Native emulator checks

Build and inspect the exact delivered cartridge. Boot it in a genuine compatible emulator and use real input to:

- Start a match and complete both players' turns.
- Aim at multiple angles and use all three power settings.
- Launch, brake, collect, steal, bank, fall, and recover.
- Pause and resume during both aiming and motion.
- Reach the score target, complete the round, observe the winner, and rematch.
- Verify sound during actual gameplay.

Retain screenshots or a short capture of aiming, motion, a theft, banking/handoff, and match results. Identify the ROM hash associated with that evidence.

Exercise both rats on the same scanline with full carried indicators and all allowed effects. Later four-player mode must repeat this check with all four actors. Critical information must remain visible.

Profile the busiest supported state at normal emulation speed. Rendering and sound must not alter simulation cadence. Report observed performance and any remaining limits.

### Human play and tuning

When human testers are available, play several complete matches and record:

- Whether the initial instructions suffice.
- Whether players can explain why their shot succeeded or failed.
- Whether they watch the other player's shot.
- Whether banking a small amount, pursuing a larger bag, and attacking are each useful.
- Whether clever shots, malicious shots, and reversals occur.
- Whether players voluntarily request a rematch.

Inspect den camping, repeated safe scoring routes, first-player advantage, and excessive braking. Change the geometry or core tuning before adding systems to compensate.

If only automated and agent-driven emulator play is available, deliver the working ROM with human fun validation marked pending. Keep that distinction explicit.

## Build milestones

### Milestone one — Native vertical slice

Create or select the intended project, establish the build command, and boot a native ROM early.

Implement one board, two placeholder rats, aiming, launching, static rebounds, rat collisions, and the single brake. Demonstrate both players taking turns.

This milestone answers whether the motion is controllable, readable, and fast enough on the native target.

### Milestone two — Complete scoring loop

Add bags, shared pickups, direct stealing, global settlement, banking, central refill, and the equal-turn match rules.

Complete a full match and rematch in the emulator. Add the rules fixtures alongside implementation.

### Milestone three — Recovery and interaction quality

Enable the drain, deterministic respawns, blocked-spawn handling, pause, input release gates, and the optional aim timer.

Check collision edge cases and common exploits. Tune the arena until players have meaningful routes and opportunities to interfere.

### Milestone four — Playable version 0.1

Replace placeholders with readable authored art. Add instructions, complete HUD, essential audio, feedback, results, and quick rematches.

Run the required native verification on the final build. Package source, assets, ROM, build instructions, and the verification report.

Complete these four milestones as the initial implementation assignment. Do not stop after a title screen or an unverified physics demonstration.

## P1 expansion requirements

Three- and four-player support requires more than increasing the player-count constant.

Author layouts with fair access to central cheese, broad accessible dens, and collision routes that create interaction. Validate every spawn, pickup capacity, HUD layout, and simultaneous scanline load.

Measure the interval between a player's turns, including physical handoff. Keep the clock stopped until Ready. Test whether repeated off-turn theft prevents anyone banking; tune geometry and travel distances before introducing protection rules.

Additional boards can each introduce one clear physical difference:

- Laundromat: a small number of visible spring bumpers.
- Freezer: marked ice strips with reduced drag.
- Gutter: a clearly indicated current that adds a small fixed force.

Every new physical effect must remain deterministic and visible. Keep the base kitchen available for comparison and teaching.

A short cup can preserve match wins across a few boards. Cosmetic rats may share identical mechanics. Optional awards can count stolen cheese, drain falls, and accidental off-turn deposits.

Save data, if added, should store settings and local records in a versioned structure with a validated default fallback. Core play must continue to work when no save is present.

## P2 link-cable design

The first linked version uses the same alternating-turn rules, with each player holding their own handheld. Simultaneous volleys would be a different ruleset and are not part of this extension.

ModRetro's official link setup supports two devices with the same multiplayer cartridge on each. GB Studio documents host, join, and variable-transfer operations, but a reliable game protocol still has to be implemented and tested.

The important wrinkle is the live brake. Sending only angle and power at the start is insufficient if both screens are to show the same live shot.

A reasonable initial protocol:

1. Handshake on game version, simulation version, board/configuration checksum, player assignment, and initial state.
2. Transmit the launch command with a sequence number and intended simulation tick.
3. Exchange a compact per-tick control value during the shot, including the one possible brake edge.
4. Advance only after the required input for the authoritative tick is available.
5. Compare a canonical authoritative-state checksum after settlement.
6. Apply a documented resync or stop clearly if the peers disagree.

Treat the supported transfer cadence as something to measure on the actual stack. A post-shot replay on the second device is a separate fallback design and must not be presented as live synchronized play.

On disconnect or timeout, freeze the match and provide a clear reconnect or exit path. Preserve the last agreed state; never silently continue divergent games or allow unbounded blocking link calls to hang the application.

Link acceptance requires two genuinely linked instances and, when claiming physical support, two tested devices. Independent emulator windows are not link verification.

Keep P0 input, simulation, and rendering separable so this work can be added later. Implement the protocol only when the linked milestone is in scope.

## Implementation judgment and completion report

Maintain the core relationships when making tradeoffs:

- Collecting more increases the amount at risk.
- Contact steals a small amount and changes future positioning.
- Banking makes progress permanent.
- Other players can help or hurt you through the same consistent physics.
- Each turn resolves promptly and leaves a clear next decision.

When budget or schedule requires cuts, reduce extra boards, cosmetic variety, elaborate animations, optional statistics, and link work first. Preserve readable controls, collision quality, correct rules, complete matches, and quick rematches.

The completion report should state:

1. What P0 gameplay is implemented.
2. The source/project and build entry point.
3. The exact ROM path, size, CGB status, and SHA-256.
4. Which automated fixtures and native emulator checks passed.
5. Whether humans played and whether physical Chromatic testing occurred.
6. Measured timing or resource concerns.
7. Any changed defaults and why they changed.
8. The smallest concrete remaining issue, if one remains.

Completion means a new player can boot the delivered native ROM, learn the controls, play a full two-player match, understand the important steals and deposits, and start a rematch without developer intervention.

## Primary references

These references ground platform and toolchain constraints. The gameplay rules, layout, tuning values, and architecture choices above are the authored specification.

- ModRetro, Welcome to Chromatic: Know Your Chromatic — display, controls, and connection overview: https://support.modretro.com/en_us/welcome-to-chromatic-know-your-chromatic-SJS5feAZg
- ModRetro, Link Cable — two-device multiplayer and same-game cartridge requirement: https://modretro.com/products/link-cable
- GB Studio, Plugins — project-local plugins and additional native scene types: https://www.gbstudio.dev/docs/extending-gbstudio/plugins/
- GB Studio, Building Your Game — native ROM and emulator-backed web exports: https://www.gbstudio.dev/docs/build/
- GB Studio, Miscellaneous scripting events — Link Host, Join, Transfer, and Close: https://www.gbstudio.dev/docs/scripting/script-glossary/miscellaneous/
- GBDK, Coding Guidelines — explicit integer types, fixed point, lookup tables, rendering and arithmetic considerations: https://gbdk.org/docs/api/docs_coding_guidelines.html
- GBDK, Supported Consoles and Hardware Summaries — display, sprite, and CGB palette limits: https://gbdk.org/docs/api/docs_supported_consoles.html
