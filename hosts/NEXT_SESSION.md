# Plan for the next session (written 2026-12-03)

The older plans that stood here are done: the Tufty's first run on hardware and the platform
layer (builds 100-109), and the spectator (PR #79, builds 178-180; its polish PR #80 merged
2026-12-02). Their text is in git history; what they built is in CLAUDE.md and BUILD_NOTES.md.

## Where things stand
- **Released:** v0.10.0 (2026-12-02, compiled from main `285a75d`), builds up to 200.
- **Main since the release** (PR #94, merged 2026-12-03):
  - Build 201: Pi host only. Full screen kept the window's placement, so the text sat at the top.
  - Build 202: the OPTIONS menu (`optmenu.py`, `plans/MENUS.md`). One menu with pages,
    the same from the title screen, docked and the pause menu, on every device. It changes
    the badge, so **a release is needed once it is checked** (step 1 below).
- **No open pull requests**, and no branch with commits that aren't on main.
- **Rule:** copy / reset / REPL on the badge or the Tufty only after Brian says OK.

## 1. Check build 202 (OPTIONS), then release 0.11.0
Build 202 was written in a cloud session: PC tests only, without the Elite files.
1. On the Pi, with the Elite files: `python3 tests/run_all.py`. Six were updated but never run:
   `test_app`, `test_commander`, `test_find`, `test_leds`, `test_missions` and
   `tests/render.py` (render, then look at `tests/shots/sheet.png`: the OPTIONS pages, the pause
   menu, DEBUG). Fix whatever fails.
2. Compile every changed badge file with the badge's own mpy-cross (CLAUDE.md "Tests"); the cloud
   session used PyPI's 1.28.0.post2.
3. With Brian's OK, copy to the badge (`optmenu.py` is new: `deploy.bat` and the loading screen
   list it) and try, with Brian:
   - OPTIONS from the title screen, docked (C on Status, `=`) and the pause menu: the pages, up /
     down, left / right and C change, F back, the faded lines and their yellow reason.
   - GAME page: HARDCORE and LEVEL FIXED; PRACTICE LEVEL changes a practice flight at once;
     PRACTICE HARDCORE faded in flight. DEBUG > COMMANDER still changes LEVEL and HARDCORE.
   - TILT SETUP from flight; FRAME TIME and GAMEPAD on their new pages; PLAYER (multiplayer)
     opens and comes back to OPTIONS.
4. On the Pi: OPTIONS > DISPLAY (LAYOUT, FULL SCREEN, HD, saved in `pi.json`), and F11 to full
   screen and back with the text placed right (build 201).
5. The Tufty (with and without the Pad) and the CardputerZero: OPTIONS opens and reads well.
   The CardputerZero has no HD line (Brian, 2026-12-03).
6. Release 0.11.0: version in `tildagon.toml` and `metadata.json` on main, then
   `tools/make_release.py 0.11.0 --commit --push`; attach the Tufty and Pi zips.

## 2. Still to check on devices (from BUILD_NOTES)
- Build 195: the fake pilots breaking off so they don't clump. Not yet watched with a badge in
  the game.
- Build 200: the ECM's range by hand and "MISSILE IN ECM RANGE" with its beep, on the badge.
- Builds 193-194: the AtomS3 Lite bridge's LED states. Its first run worked; the LED isn't
  confirmed.

## 3. Elsewhere
- **`~/Code/espnow_link`** (not reachable from a cloud session): on 2026-12-01 `app.py` counted
  any line from the computer as ONLINE (plus 2 tests), uncommitted, already on link badge
  64e8337211380000. Check whether it was committed and released.
- **Spectator:** Brian said ships "should be in colour"; it's still unclear what was grey (asked,
  no answer).

## 4. Older open items (CLAUDE.md)
- Tilt steering doesn't feel right (Brian, 2026-11-13). Ask before changing sensitivity
  (`TILT_FULL`), dead zone (`TILT_DEADZONE`) or the D hold time (`HOLD_MISSILE`).
- Hardcore: no HARDCORE marker on the HUD yet.
- Tufty: the shared Elite dashboard (Brian unsure: try it); a text entry the Pad can use;
  the dashboard's cost (about 32 ms of the frame).
- Pi (`hosts/pi/PLAN.md`): KMS without a desktop, the HyperPixel Round; P4 extras.
- CLAUDE.md's "Not yet confirmed on the badge" list dates from the early builds; worth pruning
  against BUILD_NOTES.

## Questions for Brian at the start
- OK to copy build 202 to the badge (and the Tufty) to try OPTIONS?
- Release 0.11.0 once it's checked, or wait for more?
- Spectator colours: which ships looked grey?
