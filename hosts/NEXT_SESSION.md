# Handover for the next session (updated 2026-12-04, after build 232)

Read CLAUDE.md first (files, rules, the badge workflow), then the builds named here in
BUILD_NOTES.md.

**Rule:** copy / reset / REPL on the badge or the Tufty only after Brian says OK.

## Where things stand
- **Released:** v0.11.0 (2026-12-03), builds up to 207: the badge app on the `release` branch,
  with the Pi and Tufty zips, the key guide and the pad guide attached to the GitHub release.
- **On main since then** (PRs #102-#109, 2026-12-04):
  - Builds 208-214: the server's results and awards (server only, `hosts/pi/tally.py`,
    `results_pane.py`). 18 awards, at most 2 each, passed to the runner-up, ties at random.
  - Builds 215-218: the end screens with each player's round and game tallies and their nemesis
    (badge app: `duel.py`, `cockpit.py`).
  - **Build B, builds 219-222 (envelope 0xA4: every device must be updated together, older
    ones show UPDATE REQUIRED; older replays can't be played):**
    - 219: FRIENDLY FIRE on the HOSTING / SETUP page (bit 128 of the team set-up byte).
    - 220: the laser shots counted in bits 2-4 of the pose's flags; exact accuracy awards.
    - 221: RESULTS from the server at a game's end, and the YOUR RESULTS page after the game over
      screen (`awards.py`, new).
    - 222: win / lose / draw tunes on the game over screen (`sfx.TUNES`, our own melodies).
- **Build C, build 223** (PR #110; the convoy; also under 0xA4): CONVOY
  EASY / NORMAL / HARD (9000 / 4500 / 2250), PIRATES MAX 2-8, escorts in a V, each wave's first
  half from ahead and the rest 5 s later from any side, the convoy solid (players and pirates
  bounce off). One more byte at the end of HELLO / START.
- **Build D, builds 224-226** (Capture Flag; under 0xA4): 24 indestructible rocks (`field.py`,
  `rock_ships.py`, nine original shapes) from the host's seed (a 16-bit `H` at the end of HELLO /
  START); solid, they stop lasers and missiles and block lock; the radar shows everything (rocks as
  dim dots); a big rock filled only with something behind it (`FILLS_MAX` 3), always on the Pi's
  spectator / server. The flag lamp (badge left of the radar, Pi and Tufty dashboards) and rings as
  hollow squares on the radar. Build 226: a large lump always blocks the line between the rings
  (no direct flight), and the fills go to the nearest big rocks with something behind them.
  Build 227: DENSE (a sphere since build 231) for Pi-only games: HELLO says each
  player's device (`duel.DEV_*`), the host's FIELD line offers it when everyone is on a
  `DENSE_DEVICES` device ((DEV_PC,) until the CardputerZero is timed); DEBUG > DISPLAY > TEST
  FIELD flies a field alone, for timing. Build 228: rings are never filled (seen through).
  Build 229: the badge's three fills go first to rocks hiding a ring or a ship. Build 230: a
  rock partly behind you is cut at the near plane (drawn and filled; ships unchanged).
  Build 231: DENSE is a sphere (108 rocks inside `field.SPHERE_R`, 10000), and the sphere is
  the playing field's edge, never drawn: FIELD EDGE near it, RETURN TO FIELD and a 10 s count
  outside it, then destroyed and out of the match (`duel.DQ_SRC` in KILLED, `Duel.dq`).
- **Build 232:** no energy bomb and no escape pod in a multiplayer game (`Game.net` set).
  Renders: `python3 tests/render_field.py`.
- **The awards table:** BUILD_NOTES builds 208-214 and the table in `plans/MULTIPLAYER_EXTRAS.md`.
- **Pi install:** `hosts/pi/setup_pi.sh` (PR #100) installs or updates in one line, with desktop
  shortcuts "AC: Play" and "AC: Server / Watch". The README has the curl line.
- **Tests:** `python3 tests/run_all.py` takes about 20 s. In a cloud session, without the Elite
  files, the tests that need them fail: test_game, app, commander, galaxy, market, equipment,
  shipyard, find, equip_effects, describe, missions, and part of leds. test_game hasn't run
  since build 223 changed `Game._collide` (the solid box): run it on the Pi first.

## Confirmed (2026-12-03)
Brian tested builds 201-207 on badge 7c4fad and the Pi, with no errors in the log. That
included a three-round duel with the Pi as host. `MISSILE_RANGE` stays at 10,000 ("is fine").
Player against player on the Pis "works great". See BUILD_NOTES build 203.

## Not yet tried with real players
Nothing since build 214 has run on a badge, the Pi or the Tufty. All of it needs every device
updated at once (0xA4). With Brian's OK to copy:
- **The end screens (215-218):** a two- or three-round free for all, then a one-round game. Do
  the up to seven lines fit the round screen (`cockpit.draw_duel_over`)? Are the ROUND / GAME
  tallies and the nemesis right (a tie goes to the latest killer)? Co-op shows no nemesis.
- **FRIENDLY FIRE (219):** a TEAMS game with it ON: a team-mate can be locked and hit; OFF as before.
- **The shots (220) and RESULTS (221)** in a server game (`run.py --spectate --bridge`, `--duel`
  for computers): the accuracy awards look right; each player's YOUR RESULTS page after the game
  over screen (rating, score, kills, deaths, awards), C or 15 s to the lobby; the server's tables.
- **The tunes (222):** through the badge's I2S amp and the Tufty's buzzer (only heard on a PC:
  the WAVs were in `build/tunes/`, made with `i2s_sound.Synth.render`; ask Brian how they sound).
- **The convoy (223):** the V at the start and after being destroyed; waves from ahead then round
  about; bumping the convoy (pushed out, hurt, never through); the frame rate with the convoy in
  view (one more box test a frame); whether NORMAL's 4500 and PIRATES MAX feel right.
- **Time DENSE on the CardputerZero** (`run_cz.py --perf`, DEBUG > DISPLAY > TEST FIELD: DENSE):
  if it keeps up, add `duel.DEV_ZERO` to `duel.DENSE_DEVICES`.
- **The field (224-225), with Brian's OK, on the badge:**
  - The frame time in the middle of the field (24 more objects a frame, the sort, up to 3 fills),
    with `cockpit.FILLS_MAX` 0, 1 and 3; heap with the rocks loaded. Fewer rocks if slow.
  - The masking test from the REPL (plan section 4): does `ctx.clip()` exist, does a screen path
    with the outline wound the other way mask, its cost and how much it slows the lines after it.
  - Does flying among them feel right: sizes, spacing, bumping, hiding behind a large one, the lamp.
- Ask Brian whether the awards, the points (`PTS_*`) and the ratings (`RATE`) feel right.
- **Release:** 0.12.0 once these are checked (every badge updated: 0xA4).
- **Replays** with a real match: how big a 5-minute `.acr` is (the PC test measured about 3 KB a
  second for four players), whether E's MP4 plays, and whether the results pane shows in a
  replay.

## Next: the multiplayer extras plan (`plans/MULTIPLAYER_EXTRAS.md`)
Builds A (208-214), B (219-222), C (223) and D (224-225, on the PC) are done. Still to do:
1. **Build D's last step: done (builds 233-235, 2026-12-04).** Measured on the badge (BUILD_NOTES
   233): too slow even with diamonds; Brian: no rocks on the badge or the Tufty (build 235, FIELD
   NONE whenever one is in the game). Still open: time NORMAL / DENSE on the CardputerZero.
2. Then a release with every badge updated: older ones show UPDATE REQUIRED.

## Still open from before
- Build 195 (fake pilots not clumping) hasn't been watched with a badge. Build 200 (the ECM
  range warning) hasn't been tried on the badge. Builds 193-194 (the AtomS3 bridge LED) aren't
  confirmed.
- `~/Code/espnow_link`: on 2026-12-01, `app.py` was changed to count any line from the computer
  as ONLINE (+2 tests). The change was uncommitted, and was already on link badge
  64e8337211380000. Check it was committed and released.
- Spectator: Brian said ships "should be in colour". Which ones looked grey is still unknown.
- Tilt steering doesn't feel right. Ask before changing `TILT_FULL`, `TILT_DEADZONE` or
  `HOLD_MISSILE`.
- There is no HARDCORE marker on the HUD.
- Tufty: the shared Elite dashboard, a text entry for the Pad, and the dashboard's cost.
- Pi: KMS without a desktop, and the HyperPixel Round.
- Replays don't record the server's own countdown.
- A spectator view setting per pane (today one V switches every pane), if Brian wants it.

## Questions for Brian at the start
- OK to copy builds 215-223 to the badges (and the Tufty) to try them?
- How do the tunes sound? Any changes?
- Should a team kill with FRIENDLY FIRE on cost a point (today it scores nothing)?
- Build D next, or test and release 0.12.0 first?
