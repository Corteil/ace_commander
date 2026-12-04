# Multiplayer extras: results, awards, tunes, convoy and Capture Flag (plan, 2026-12-04)

Brian, 2026-12-04: "the following for all modes, pi server only. kill table, kills to death
ratio, elite ratings for the match, badges like golden eye 64 and the other rare p v p games
for example sitting duck, cannon folder, missale magnet and so on. victury and defeat tunes.
for convoy p v p the sheild fo the ship needs to last longer. start posistion for the player
grauding the ship should be faceing the station and be along the ship in formation. the
pirates come from one direction. the number of pirates should increase slowly, start with one
each player and increase to a set max. the convoy ship should be solid and pirates unable to
fly thought. for caputre the flag, the game should be set in an asroid field, work three sizes
of asroids and three desgins, the large size should be big enogh to hide behind. the player
cockpit shouls have a lamp that shows when you have the flag. on the radar the loop should be
larger. at the end of the game the above information should be displyed."

Brian's answers (2026-12-04):
- The convoy and Capture Flag changes go to **every device, badges included**: a new envelope
  version (0xA4), so a device not updated shows UPDATE REQUIRED.
- Results and tunes: **the server and every player, only when a round or the game ends.**
- The match's Elite rating: **from a match score** (kills, deaths, flags, defence), not kills only.
- Solid asteroids on the badge: **build them, measure the badge's frame rate, then decide.**
- Results only in **server-hosted games** (no badge host works them out).
- The convoy's toughness is a **HOSTING setting, EASY / NORMAL / HARD, NORMAL three times today's**.
- **Players bounce off the convoy too.**
- The asteroids are **all indestructible.**

"Pi server only": the results are worked out by the server (`hosts/pi/`), which already
hears every packet. They are for games hosted by a server (`run.py --spectate`); a game hosted
by a badge or a player's Pi shows the result screen it has today (Brian).

## 1. Results: kill table, K/D, Elite rating, awards (server; no badge change)

The spectator (`hosts/pi/spectate.py`) already hears everything needed, so the server keeps a
tally per player with no new packets:

| What | From |
|---|---|
| Kills, and who killed whom | KILLED (victim, `by`) |
| Deaths: by a player, by pirates (`NPC_SRC`), by crashing or the sun (`by` NOBODY) | KILLED |
| Laser hits, given and taken, and damage | HIT, NPC_HIT |
| Missiles fired, hit, beaten by ECM, missed | MISSILE, GONE (why) |
| Pirates destroyed | NPCS (a ship marked destroyed, with its killer) |
| Flags taken and captured | STATE (carrier, team scores) |
| Convoy or station energy lost while you lived | STATE (hp) |
| Time alive, longest life | POSE (DEAD flag) |

**The kill table:** a grid of who killed whom (rows the killer, columns the victim; the
diagonal is crashes and the sun), with totals, and per player: kills, deaths, K/D (kills
divided by deaths; with no deaths, the kills and a star), accuracy (hits / shots).

**The match score and Elite rating:** points per player, then mapped onto the game's ten
ranks (HARMLESS, MOSTLY HARMLESS, POOR, AVERAGE, ABOVE AVERAGE, COMPETENT, DANGEROUS,
DEADLY, ACE (the game's own), ELITE: `commander.RANKS`). Suggested points (tuned after playing):

| Action | Points |
|---|---|
| A player destroyed | +10 |
| A pirate destroyed | +4 |
| A flag taken / captured | +5 / +15 |
| Convoy or station alive at the end (each defender) | +15 |
| Destroyed by a player / by pirates | -3 |
| Crashed, or the sun | -5 |
| A team-mate destroyed | -10 |

Rating: the match's points against the best possible for that match length (points per
minute): under 2 HARMLESS ... 20 or more ACE, 24 or more ELITE (a table in the code, so it can be tuned).

**When (Brian, 2026-12-04):** at the end of a round only each player's kills and deaths; at
the end of the game, 10 seconds after the last round ends ("10 delay at the end of the last
round then the results"), the full results: score, rating, kill table and awards.

**Awards (our own, in the spirit of end-of-match awards in party shooters).** Each game the
earned awards are taken in a random order (Brian: "randomly pick badges to be used, max 2
per player"): each goes to the one with the most (a tie picked at random); if they already
have two it passes to the runner-up, and so on down (build 210); then anyone with none gets
the one they came closest to:

| Award | For |
|---|---|
| GRIM REAPER | The most kills (was MOST WANTED; build 211) |
| SITTING DUCK | Destroyed the most while flying slowly or standing still |
| CANNON FODDER | The most deaths |
| MISSILE MAGNET | The most missiles taken (hit or not) |
| ECM WIZARD | The most missiles beaten with ECM |
| SHARPSHOOTER | The best laser accuracy, hits for each shot (at least 20 shots; build 211) |
| SPRAY AND PRAY | The most shots missed: time firing and poor accuracy (at least 20 shots; build 213) |
| CAN'T HIT A BARN DOOR | The worst laser accuracy (at least 20 shots; Brian, build 214) |
| SURVIVOR | The longest life without being destroyed |
| KAMIKAZE | The most crashes (rams, the sun, the station) |
| PIRATE HUNTER | The most pirates destroyed |
| FLAG RUNNER | The most flags captured (Capture Flag) |
| GUARDIAN | The most damage stopped near the convoy or station (defenders) |
| TRAITOR | Destroyed a team-mate |
| GHOST | No hits taken |
| MOSTLY HARMLESS | The fewest kills (build 211) |
| SLOTH | The lowest average speed (Brian, 2026-12-04) |
| MARATHON RUNNER | The furthest flown (Brian, 2026-12-04) |

## 2. The results on every screen, and the tunes (all devices; envelope 0xA4)

At the end of each round and of the game the server sends **RESULTS**, one packet per
player (repeated, as START is): their slot, the round or game, kills, deaths, the score, the
Elite rating (0-9) and their awards (a 32-bit mask: 18 awards since build 214). Small: under 20 bytes.

- **The server** shows the whole table (kill table, K/D, ratings, awards per player) over its
  views after each round and at the game's end, until the next round or the lobby.
- **Each player** (badge, Pi, Tufty, CardputerZero): a YOUR RESULTS page after the game's
  final end screen (Brian, 2026-12-04): "RATING: DANGEROUS", the score, then each award with
  its reason, until a button is pressed, then the lobby. Only for the whole game (a round's end
  shows kills, deaths and the nemesis, build 217).
- **Tunes:** a short original victory tune for the winners and a defeat tune for the rest,
  on every device that has sound (badge I2S, the Pi, the Tufty's buzzer), on the game over
  screen (Brian, 2026-12-04: the final end screen, not the results page). Square-wave notes through `sfx.py` / `i2s_sound.Synth` (a tune = a list of notes and
  lengths). Our own melodies, a few seconds long; a draw plays the defeat tune's softer cousin.

**The laser shots, counted (Brian, 2026-12-04; build 220):** bits 2-4 of the pose's flags byte
count each player's laser shots (wrapping at 8), so the server's accuracy awards use real shots,
not the time spent firing. The packet stays 32 bytes.

**Friendly fire, switchable (Brian, 2026-12-04):** a FRIENDLY FIRE line, ON / OFF (OFF by default,
as today), on the HOSTING page of the server and of a badge or Pi host, in every mode with
team-mates (TEAMS, CAPTURE FLAG, the convoy and station modes). The host's team options byte
(`teamopt`, in every HELLO and START) has a spare bit (128) for it. Today each player's game marks
a team-mate's ship `friend`, so their lasers and missiles pass by; with it ON a team-mate is a
target like anyone else (the convoy and station stay friends). Each player's game reads it, so it
goes with this build's update. The server's tally already counts a team kill (TRAITOR, -10).

## 3. Convoy modes (CONVOY CO-OP and CONVOY RAID)

- **A tougher convoy, the host's choice:** a CONVOY line on the HOSTING page, **EASY /
  NORMAL / HARD** (for the defenders): NORMAL 4500 (three times today's 1500, Brian), EASY
  9000, HARD 2250 (suggested; tuned after playing). The station modes' energy stays.
- **Escorts start in a V, facing the station (Brian: "like how birds fly long distances";
  build 223):** behind the convoy, level with it, nose along +z (the way it flies, to the
  station): pairs left and right, each further back and out, as many as play. After being
  destroyed an escort comes back in its place, wherever the convoy is then. Raiders keep
  starting ahead of it.
- **Pirates' ways in (Brian: "can come from different directions after first contact of the
  start of the wave"):** each wave's first half comes in from ahead of the convoy, within a
  narrow cone (~30 degrees) of its path; the rest 5 s later from any side.
- **Pirate numbers grow slowly:** the first wave is one pirate per player; each wave after
  adds one, up to a maximum the host picks on the HOSTING page: **PIRATES MAX** 2 / 4 / 6 / 8
  (8 is what one NPCS packet carries). GROW_EVERY stays as the time between increases.
- **A solid convoy:** pirates steer round it and can't fly through it; one that touches it
  bounces off and takes damage (as ramming another player). Players bounce off it too, the same
  way (Brian).

## 4. Capture Flag

- **An asteroid field:** three sizes and three designs (nine shapes), our own, made with
  `tools/shipmaker.py` as the original ships are:
  - small (~150 across: about half a Cobra), medium (~600) and large (~2,000, big enough to
    hide a ship and more) ;
  - three designs: a rounded lump, a long splinter and a cratered chunk.
  - The host picks a seed and sends it in START; every device builds the same field from it,
    so the rocks cost nothing on the radio. About 24 rocks: more large ones near the middle,
    where the fight is, none on the line between a team's start and its ring.
  - Rocks stay put, turn slowly, and can't be destroyed (Brian). Ramming one
    bounces and hurts (as a ship). A laser stops at a rock, and a missile hitting one
    explodes, so hiding works.
  - **The radar shows everything** (Brian, 2026-12-04): a ship behind a rock is still on it, as
    in Elite. Rocks hide ships from your eyes and your lasers, not from the scanner.
  - **Drawing: how a rock hides what is behind it** (2026-12-04). Two ways, both on the same
    outline:
    - **The outline:** the rocks are convex, and `draw_ship` already knows which faces point at
      you, so the outline is the edges between a face that does and one that doesn't. Each
      design's outlines can be kept in order once, when it is built, or `_fill_hull` run on those
      corners only (fewer points than all of them). Either way less Python than today's ~2 ms.
    - **Fill (painter's), the main way, on every device:** the objects are drawn far to near
      (as now); a rock fills its outline black and then draws its lines, so it covers what was
      drawn behind it. Measured on the badge: a fill is 1-1.5 ms even full-screen, a filled circle
      worse (7 ms at radius 100), so outlines, not discs. To keep it cheap:
      1. **Fill only when something is behind it:** each object drawn keeps its screen box
         (centre and size, whole numbers, already worked out to cull it); a rock fills only if its
         box overlaps one drawn before it (a ship, a ring, a farther rock). Most rocks most frames
         have nothing behind them: no fill.
      2. **Small rocks never fill** (they hide little); far ones are dots or markers as now.
      3. **At most N fills a frame**, the nearest first (N set by measuring, say 3).
      The cost: stardust and the stars are drawn first, so a speck can show through a rock that
      had nothing else behind it.
    - **Masking (a clip), an experiment on the badge only:** draw near to far instead; after
      each rock, clip out its outline (a path of the whole screen with the outline wound the
      other way), so everything drawn after it, stars and stardust included, is cut off there.
      Each rock narrows the clip further. No fills, and it hides everything. But: the clip's cost
      on the badge isn't known (and every line drawn after it pays it), `ctx.clip()` with the
      inverse path isn't confirmed in the badge's binding, and the Pi (pygame clips to rectangles)
      and the Tufty (Badgeware v3 clips to rectangles) can't do it: there they keep fills.
    - **To decide, on the badge (with Brian):** a REPL test: does `ctx.clip()` exist, does the
      screen-plus-reversed-outline path mask, how long one clip takes and how much it slows the
      lines after it; and the frame time in the middle of the field with fills (N = 0, 1, 3).
      If clipping is cheap the badge masks and the others fill; else fills, or none on the badge.
      The Pi and the server always draw the rocks solid (as `SOLID_SHIPS`, build 188).
    - Not used: a depth buffer (no pixel access in ctx, and too slow in Python), cutting each
      line where a rock covers it (many floats a line, garbage), BSP trees (overkill for 24 rocks
      that don't move).
  - **Hiding in play** (separate from the drawing, and cheap):
    - **Lasers:** when a shot is fired, the line from you to the target is checked against
      each rock's sphere (once a shot, ~24 sums); a rock in the way takes the hit.
    - **Missiles:** each frame its position against the rocks' spheres (whole numbers); touching
      one explodes it.
    - **Lock:** none while a rock is between you and the target (the same line test, a few
      times a second, not every frame).
    - **Ramming:** the splinters are solid boxes, as the convoy (`Obj.box`, `Game._solid`, build
      223); the lumps and chunks, every size, spheres (a box round a lump would bump at its
      empty corners: build 224).
- **The flag lamp:** a lamp on the cockpit, lit in the enemy team's colour (the flag you
  carry) while you have it, off otherwise. On the badge's round HUD beside the radar; on the
  Pi's and the Tufty's dashboards with the other lamps.
- **The rings on the radar:** drawn as a bigger hollow ring (7 x 7, in the team's colour)
  instead of a 3 x 3 dot, so you can find them at a glance.

## Build order

Each step is tested on the PC, then on the badge and Pi with Brian.

1. **Build A (server only, no protocol change):** the server's tally, kill table, K/D,
   match score, ratings and awards, shown on the server at each round end and the game end.
   Tests: the recorded four-player game from test_multiplayer, the tally checked.
2. **Build B (envelope 0xA4; builds 219-222, done):** RESULTS to every player, their result
   screen, the tunes; the FRIENDLY FIRE switch; the shot counter.
3. **Build C (build 223, done):** the convoy: energy, the V, pirates from ahead then round
   about growing to PIRATES MAX, the solid convoy.
4. **Build D:** Capture Flag (steps 1-5: builds 224-225, done on the PC), in this order:
   1. The nine rocks (three sizes, three designs), made with `tools/shipmaker.py` and committed,
      as the convoy ship is.
   2. The field from a seed in START (under 0xA4 while no device has it): ~24 rocks, more big
      ones near the middle, none on a team's line from its start to its ring; a large lump
      always across the middle of the line between the rings (build 226: no direct flight).
      DENSE for Pi-only games (builds 227-228; a sphere since build 231: 108 rocks inside a
      radius of 10000, which is also the playing field's edge: a warning, RETURN TO FIELD 10,
      then out of the match); the device in HELLO.
   3. Collisions; lasers, missiles and lock stopped by the rocks; the radar unchanged.
   4. Drawing: fill only when something is behind, small rocks never, at most N a frame; solid
      always on the Pi and the server. Masking left for the badge test.
   5. The flag lamp, and the bigger rings on the radar.
   6. On the badge with Brian: the clip test and the frame time in the field; then N, masking,
      or no fills on the badge.
5. Release, with every badge updated (UPDATE REQUIRED for older ones).

## Open questions for Brian

1. **Formation:** a V (Brian, 2026-12-04; build 223).
2. **Awards:** the list above all right? Any to add, rename or drop?
3. **Convoy EASY / HARD:** 9000 and 2250 (Brian: "looks good. Can always adjust later").
