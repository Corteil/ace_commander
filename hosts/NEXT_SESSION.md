# Handover for the next session (updated 2026-12-04)

Read CLAUDE.md first (files, rules, the badge workflow), then the builds named here in
BUILD_NOTES.md.

**Rule:** copy / reset / REPL on the badge or the Tufty only after Brian says OK.

## Where things stand
- **Released:** v0.11.0 (2026-12-03), builds up to 207: the badge app on the `release` branch,
  with the Pi and Tufty zips, the key guide and the pad guide attached to the GitHub release.
- **On main since then** (PRs #102-#103, 2026-12-04): builds 208-209, the server's results. These
  are server only (`hosts/pi/`), so the badge app hasn't changed since 0.11.0.
- **Pi install:** `hosts/pi/setup_pi.sh` (PR #100) installs or updates in one line, with desktop
  shortcuts "AC: Play" and "AC: Server / Watch". The README has the curl line.
- **Tests:** caught up with builds 202-203 and run on the Pi with the Elite files (PR #99).
  `python3 tests/run_all.py` takes about 20 s. In a cloud session, without the Elite files, the
  tests that need them fail: test_game, app, commander, galaxy, market, equipment, shipyard,
  find, equip_effects, describe, missions, and part of leds.
- Nothing is open on GitHub. The branch `claude/ace-commander-menu-design-e5z4r0` is the same as
  main.

## Confirmed (2026-12-03)
Brian tested builds 201-207 on badge 7c4fad and the Pi, with no errors in the log. That
included a three-round duel with the Pi as host. `MISSILE_RANGE` stays at 10,000 ("is fine").
Player against player on the Pis "works great". See BUILD_NOTES build 203.

## Not yet tried with real players
- **Builds 208-209, the server's results** (BUILD_NOTES 208-209, `hosts/pi/tally.py`,
  `results_pane.py`). Run a server game: `run.py --spectate --bridge` with badges, and `--duel`
  for computers. Check:
  - Each round's end shows only kills and deaths, the most kills first.
  - 10 s after the last round (`tally.FINAL_DELAY`) the full table comes: score, rating, K/D,
    the kill table, and at most 2 awards each, picked at random.
  - The table then shows in the lobby until any key is pressed.
  - Ask Brian whether the awards, the points (`PTS_*`) and the ratings (`RATE`) feel right.
- **Replays** with a real match: how big a 5-minute `.acr` is (the PC test measured about 3 KB a
  second for four players), whether E's MP4 plays, and whether the results pane shows in a
  replay.

## Next: the multiplayer extras plan (`plans/MULTIPLAYER_EXTRAS.md`)
Build A (the server's results) is done as builds 208-209. Still to build, in order:
1. **Build B (envelope 0xA4, every device):**
   - RESULTS sent to every player, who see their own line on the result screen: rating, kills,
     deaths, then their awards.
   - Victory and defeat tunes, our own melodies, through `sfx.py` / `i2s_sound.Synth`.
   - The FRIENDLY FIRE switch on the HOSTING page, in `teamopt` bit 128.
   - Build 209's random awards are picked on the server; RESULTS must send that pick (the
     16-bit mask), not work it out again on each device.
2. **Build C, the convoy:**
   - Its energy as a HOSTING choice, EASY / NORMAL / HARD (NORMAL is 4500).
   - Escorts start in formation, facing the station.
   - Pirates come from ahead and grow to PIRATES MAX.
   - The convoy is solid: pirates and players bounce off it.
3. **Build D, Capture Flag:**
   - Nine indestructible asteroids, the field built from a seed in START.
   - Lasers and missiles are stopped by the rocks.
   - The flag lamp, and bigger rings on the radar.
   - Then measure solid rocks on the badge and decide.
4. Then a release with every badge updated: older ones show UPDATE REQUIRED.

These questions from the plan were still open when it was written. Check with Brian:
- **Formation** for more than four escorts.
- **The award list.** Brian has since added SLOTH and MARATHON RUNNER.
- **The convoy's EASY / HARD energy:** 9000 and 2250 to start?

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
- Try the server's results (builds 208-209) with real players first, or go straight on to
  Build B?
- The open questions in the plan above.
