# Handover for the next session on Brian's Pi (written 2026-12-03)

Builds 201-207 were written in a cloud session, which has **no badge, no Tufty, no Elite files
and no pyserial**. Everything in them passed the PC tests there, but none of it has run on real
hardware, and the tests that need the Elite files were updated without being run. This session
is on the Pi, where those are, so its first job is to check them. Read CLAUDE.md first (files,
rules, the badge workflow), then the builds named here in BUILD_NOTES.md.

**Rule:** copy / reset / REPL on the badge or the Tufty only after Brian says OK.

## Where things stand
- **Released:** v0.10.0 (2026-12-02, compiled from main `285a75d`), builds up to 200.
- **On main** (PRs #94-#97, merged 2026-12-03): builds 201-205.
- **Not yet merged:** builds 206-207 on branch `claude/ace-commander-menu-design-e5z4r0`
  (no pull request yet; Brian decides). `git fetch origin` and check
  `git log --oneline origin/main..origin/claude/ace-commander-menu-design-e5z4r0`; if they're
  still there, ask Brian whether to open the PR and merge before testing.
- Nothing else is open on GitHub.

## What builds 201-207 changed (details in BUILD_NOTES.md)
| Build | What | Where it runs |
|---|---|---|
| 201 | Pi: full screen kept the window's text placement (text at the top) | Pi |
| 202 | **OPTIONS**: every setting in one menu with pages (`optmenu.py`, `plans/MENUS.md`); pause menu has the game's lines + OPTIONS; Pi gets an HD switch | badge, Pi, Tufty, CardputerZero |
| 203 | Missile lock green only in range (`MISSILE_RANGE` 10,000) after `LOCK_TIME`; practice clears a wave's pirates, next wave after `WAVE_WAIT`; multiplayer: no weapons or targeting until GO (`Game.weapons_off`); spectator: one beam from the ship's front | badge + Pi |
| 204 | `test_pi_bridge` fakes its serial port (no hardware or pyserial); `run_all.py` stops a test after 600 s | tests |
| 205 | Multiplayer countdown large in the middle of the view | badge, Pi, Tufty |
| 206 | Spectator / server: V for 1st (cockpit) or 3rd person; keys 1-8; strip and grid panes for up to 8 | Pi |
| 207 | **Replays**: R records in the spectator / server (`hosts/pi/replay.py`, `.acr` in `~/Videos/Ace Commander/`); `run.py --replay [FILE]` plays back; E or `--export` makes an MP4 with ffmpeg | Pi |

## 1. Tests on the Pi (no hardware needed)
1. `git pull` (and the branch above if Brian wants it), then `python3 tests/run_all.py`, with
   the Elite files in place (`ship_data.py`, `game_data.py`; gitignored; make them with
   `tools/import_*.py` if missing). The whole run should take well under a minute now.
2. These were changed in builds 202-203 **without being run** (they need the Elite files):
   `test_app`, `test_commander`, `test_find`, `test_leds`, `test_missions`, `test_game`,
   `test_equip_effects`, and `tests/render.py`. Fix what fails. `test_leds` also stopped part
   way in the cloud (Elite files); check it's only that.
3. `python3 tests/render.py`, then look at `tests/shots/sheet.png`: the OPTIONS pages
   (`1e2_docked_options`, `1e3_...commander`, `4c_pause_menu`, `4c2_options_controls`).
4. Compile every changed badge file with the badge's own mpy-cross (CLAUDE.md "Tests"): at
   least `ace.py optmenu.py cockpit.py docked.py game.py duel.py app.py`. The cloud used PyPI's
   1.28.0.post2.
5. If ffmpeg isn't installed: `sudo apt install ffmpeg` (ask Brian), then
   `python3 hosts/pi/tests/test_pi_replay.py` runs its video checks too.

## 2. On the badge (with Brian's OK)
Copy the build (`optmenu.py` is new: `deploy.bat` and app.py's loading list have it), then
with Brian:
- **OPTIONS** from the title screen, docked (C on Status, or `=`) and the pause menu: pages,
  up / down, left / right and C change, F back, faded lines with their yellow reason (HARDCORE
  and LEVEL "FIXED", PRACTICE HARDCORE "NOT IN FLIGHT"); PRACTICE LEVEL changes a practice
  flight at once; TILT SETUP from flight; FRAME TIME and GAMEPAD on their new pages; DEBUG >
  COMMANDER still changes LEVEL and HARDCORE.
- **Missile lock:** red past 10,000 even after 2 s, green when it comes in range, "OUT OF RANGE"
  on firing out of range. Ask Brian if 10,000 feels right (`game.MISSILE_RANGE`).
- **Combat practice:** clear a wave: the rest of its pirates vanish, "WAVE n IN 5..4.." then the
  next wave, with and without upgrades.
- **Multiplayer** (two badges, or a badge and the Pi with `--bridge`): the 3, 2, 1, GO large in
  the middle; no lock, laser, missile, ECM or bomb before GO; normal from GO.
- Watch the frame time and the log for errors (`tools/badge_log.py`).

## 3. On the Pi's own window
- `python3 hosts/pi/run.py`: OPTIONS > DISPLAY (LAYOUT, FULL SCREEN, HD; kept in `pi.json`);
  F11 to full screen and back: the text placed right both ways (build 201).
- **Server / spectator** with real badges (`run.py --spectate --bridge`, and `--duel` for
  computers): V switches cockpit / behind (D-pad up / down on a pad); 1-8 pick players; the
  laser beam from the ship's front; L through the layouts.
- **Replays:** R during a match (REC blinks at the top), R again (SAVED name); then
  `python3 hosts/pi/run.py --replay`: Space, - / =, , / ., Home, the bar; E makes an MP4 next to
  the `.acr`. Check the replay matches what was seen (missiles and explosions are worked out
  again, so small differences are expected), and how big a 5-minute file is (the PC test
  measured ~3 KB a second for four players). Play the MP4.
- The Tufty and the CardputerZero: OPTIONS opens and reads well (the CardputerZero has no HD
  line, Brian's choice); on the Tufty the countdown is as big as its largest font (~28 px).

## 4. Then
- Release 0.11.0 once Brian is happy: version in `tildagon.toml` and `metadata.json` on main,
  `python3 tools/make_release.py 0.11.0 --commit --push`, attach the Tufty and Pi zips. Builds
  202, 203 and 205 change the badge.
- Record what was confirmed in BUILD_NOTES.md (as earlier builds do) and update this file.

## Still open from before
- Build 195 (fake pilots not clumping) not watched with a badge; build 200 (ECM range warning)
  not tried on the badge; builds 193-194 (AtomS3 bridge LED) not confirmed.
- `~/Code/espnow_link`: on 2026-12-01 `app.py` counted any line from the computer as ONLINE
  (+2 tests), uncommitted, already on link badge 64e8337211380000. Check it was committed and
  released.
- Spectator: Brian said ships "should be in colour"; which ones looked grey is still unknown.
- Tilt steering doesn't feel right (ask before changing `TILT_FULL`, `TILT_DEADZONE`,
  `HOLD_MISSILE`); no HARDCORE marker on the HUD; Tufty: the shared Elite dashboard, a text
  entry for the Pad, the dashboard's cost; Pi: KMS without a desktop, the HyperPixel Round.
- Replays aren't recorded for the server's own countdown; a spectator view setting per pane
  (one V switches all) if Brian wants it.

## Questions for Brian at the start
- Merge builds 206-207 (the branch above) first?
- OK to copy to the badge (and the Tufty) to try OPTIONS, the lock range, practice waves and
  the multiplayer countdown?
- OK to install ffmpeg on the Pi (for video export), if it isn't there?
- Release 0.11.0 once checked?
