# Handover for the next session (updated 2026-12-04, after build 232, PR #114)

**For Claude Code on Brian's Raspberry Pi.** Read CLAUDE.md first (files, rules, the badge
workflow), then the builds named here in BUILD_NOTES.md.

**Rule:** copy / reset / REPL on the badge or the Tufty only after Brian says OK.

## First, on the Pi (before anything else)
Everything since build 208 was written in cloud sessions **without the Elite files** and has
run on a PC only. So start here:
1. `git checkout main && git pull` (PR #114 merged builds 227-232 on 2026-12-04).
2. Check that `ship_data.py` and `game_data.py` are present (gitignored; Brian's own copies). If
   either is missing, make it with `tools/import_ships.py` / `tools/import_galaxy.py` from his
   clone of the disc source. Never commit them.
3. `python3 tests/run_all.py`: **every** file should pass here, including the 12 that the
   cloud can't run (test_game, app, commander, galaxy, market, equipment, shipyard, find,
   equip_effects, describe, missions, leds). **test_game hasn't run since build 223** changed
   `Game._collide` (the solid box), and builds 224-232 changed `game.py` too (`n_objs`, the
   rocks, no bomb or pod with `Game.net`). Fix any failure before going further.
4. Compile every `.py` with the badge's own mpy-cross (the path is in CLAUDE.md, Tests). The
   cloud used a pip copy of 1.28, not the firmware build's.
5. `python3 tests/render_field.py` and look at `tests/shots/field_*.png` with Brian if he wants.

## Where things stand
- **Released:** v0.11.0 (2026-12-03), builds up to 207: the badge app on the `release` branch,
  with the Pi and Tufty zips, the key guide and the pad guide attached to the GitHub release.
- **On main since then** (PRs #102-#114, 2026-12-04), all under **envelope 0xA4**: every
  device must be updated together; older ones show UPDATE REQUIRED, and older replays can't
  be played.
  - **Build A, builds 208-214:** the server's results and awards (server only,
    `hosts/pi/tally.py`, `results_pane.py`). 18 awards, at most 2 each, passed to the runner-up,
    ties at random.
  - **Builds 215-218:** the end screens with each player's round and game tallies and their
    nemesis (badge app: `duel.py`, `cockpit.py`).
  - **Build B, builds 219-222:**
    - 219: FRIENDLY FIRE on the HOSTING / SETUP page (bit 128 of the team set-up byte).
    - 220: the laser shots counted in bits 2-4 of the pose's flags; exact accuracy awards.
    - 221: RESULTS from the server at a game's end, and the YOUR RESULTS page (`awards.py`).
    - 222: win / lose / draw tunes on the game over screen (`sfx.TUNES`, our own melodies).
  - **Build C, build 223:** the convoy: CONVOY EASY / NORMAL / HARD (9000 / 4500 / 2250),
    PIRATES MAX 2-8, escorts in a V, waves from ahead then from any side, the convoy solid.
    One more byte at the end of HELLO / START.
  - **Build D, builds 224-231 (Capture Flag's asteroid field):**
    - 224-225: 24 indestructible rocks (`field.py`, `rock_ships.py`) from the host's seed (a
      16-bit `H` at the end of HELLO / START). They are solid, stop lasers and missiles, and
      block lock. A big rock is filled only when something is behind it (`FILLS_MAX` 3 on the
      badge; every big rock on the Pi). The flag lamp, and rings as hollow squares on the radar.
    - 226: a large lump always blocks the line between the rings.
    - 227: **DENSE for Pi-only games.** HELLO's last byte gives each player's device
      (`duel.DEV_*`, `config.device_type`; the Pi host reads `/proc/device-tree/model`). The
      host's FIELD line offers DENSE when every player is on a `DENSE_DEVICES` device
      (`(DEV_PC,)`: a Pi 4/5 or a computer). DEBUG > DISPLAY > TEST FIELD flies a field alone.
    - 228: rings are never filled (seen through).
    - 229: the badge's 3 fills go first to rocks hiding a ring or a ship.
    - 230: a rock partly behind you is cut at the near plane (drawn and filled).
    - 231: **DENSE is a sphere** of 108 rocks inside `field.SPHERE_R` (10000), which is also the
      edge of the playing field. It is never drawn. Within `EDGE_WARN` (1500): "FIELD EDGE:
      TURN BACK". Outside: "RETURN TO FIELD 10", counting down (`EDGE_TIME`). At 0 the ship is
      destroyed and the player is out till the next match (`duel.DQ_SRC` in KILLED, `Duel.dq`).
      No packet changed.
  - **Build 232:** no energy bomb and no escape pod in a multiplayer game (`Game.net` set).
- **Pi install:** `hosts/pi/setup_pi.sh` installs or updates in one line, with desktop
  shortcuts "AC: Play" and "AC: Server / Watch".

## Confirmed (2026-12-03)
Brian tested builds 201-207 on badge 7c4fad and the Pi, with no errors in the log. That
included a three-round duel with the Pi as host. Player against player on the Pis "works
great". See BUILD_NOTES build 203.

## To try on the hardware (nothing since build 208 has run on a device)
Updating any badge means updating all of them (0xA4). Ask Brian before copying.

**On the Pi alone (no OK needed: it's this machine):**
- **DENSE's frame time:** `hosts/pi/run.py --debug` (it prints PERF lines a second in
  flight), a practice flight, then DEBUG >
  DISPLAY > TEST FIELD: DENSE. Fly through the middle of the sphere. If it drops frames, try
  fewer rocks (`field.DENSE_*`) before anything else.
- **A DENSE Capture Flag game between two Pis, or the Pi and a computer** (`--duel`): the FIELD
  line, the edge warning, RETURN TO FIELD, the DISQUALIFIED screen, the other side winning.
  Ask Brian whether 10 s and 1500 feel right.
- **Server results** (`run.py --spectate`, `--duel` for computers): the tables and awards,
  YOUR RESULTS on each player, "NAME LEFT THE FIELD" in the spectator.
- **Replays:** how big a 5-minute `.acr` is, whether E's MP4 plays, whether the results pane
  shows in a replay.
- **The CardputerZero:** time DENSE (`run_cz.py --perf`, TEST FIELD: DENSE). If it keeps up,
  add `duel.DEV_ZERO` to `duel.DENSE_DEVICES`.

**On the badges and the Tufty (with Brian's OK):**
- **The field on the badge:** the frame time in the middle of the NORMAL field with
  `cockpit.FILLS_MAX` 0, 1 and 3; the heap with the rocks loaded; the near-plane cut (build 230:
  points far off the screen, and its cost). The masking test from the REPL (plan section 4):
  does `ctx.clip()` exist, and what does it cost. Does flying among the rocks feel right.
- **The end screens (215-218):** do the up to seven lines fit the round screen? Are the ROUND /
  GAME tallies and the nemesis right?
- **FRIENDLY FIRE (219)** in a TEAMS game; **the tunes (222)** through the badge's I2S amp and
  the Tufty's buzzer; **the convoy (223):** the V, the waves, bumping it, the frame rate.
- **No bomb or pod in multiplayer (232):** Tab / Backspace / Esc do nothing in a game.

Then **release 0.12.0** (`tools/make_release.py`), with every badge updated.

## Still open from before
- Build 195 (fake pilots not clumping) hasn't been watched with a badge. Build 200 (the ECM
  range warning) hasn't been tried on the badge. Builds 193-194 (the AtomS3 bridge LED) aren't
  confirmed.
- `~/Code/espnow_link`: on 2026-12-01, `app.py` was changed to count any line from the computer
  as ONLINE (+2 tests). The change was uncommitted, and was already on link badge
  64e8337211380000. Check it was committed and released.
- Spectator: Brian said ships "should be in colour". Which ones looked grey is still unknown.
- Stardust shows through an unfilled rock (Brian: not a worry).
- Tilt steering doesn't feel right. Ask before changing `TILT_FULL`, `TILT_DEADZONE` or
  `HOLD_MISSILE`.
- There is no HARDCORE marker on the HUD.
- Tufty: the shared Elite dashboard, a text entry for the Pad, and the dashboard's cost.
- Pi: KMS without a desktop, and the HyperPixel Round.
- Replays don't record the server's own countdown.

## Questions for Brian at the start
- OK to copy builds 208-232 to the badges (and the Tufty) to try them?
- Do 10 s and 1500 feel right for the DENSE field's edge?
- How do the tunes sound?
- Should a team kill with FRIENDLY FIRE on cost a point (today it scores nothing)?
