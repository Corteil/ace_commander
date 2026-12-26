# Handover for the next session

## First: Ace: HDMI on a standard badge (2026-12-26, build 284)

Branch `claude/gallant-davinci-f6zier`, from a cloud session with no badge. Not merged, no pull request.
Same rules as below: copy to or reset a badge only after Brian says OK.

**The question:** does Ace: HDMI (`hosts/hdmi/`) run on the badge's ordinary firmware? Brian asked for its rule to be relaxed,
so `app.py` no longer stops when `display.attach_mirror` is missing. From the code it should work:
- `monitor.py` never reads the badge's framebuffer: its own ctx packs drawing calls, sent with `machine.SPI` on SPI2.
- The badge's screen is on SPI3 in the stock source. The mirror calls are in `try`, and sound keeps off the monitor's port.

**Tried so far:** only stand-ins on a computer. `test_package.py` (now with a no-mirror case), `test_draw.py` and
`test_pad_usb.py` pass. `test_page.py` failed in the cloud, "text touches the ring", with and without the change: maybe its
fonts, so run it here. `tests/run_all.py` was not run. The tests need the hexpansion's repo: `HDMI_REPO=PATH`.

**To do:**
1. `git fetch origin claude/gallant-davinci-f6zier && git checkout claude/gallant-davinci-f6zier`, then the four tests in
   `hosts/hdmi/tests/`.
2. Needs a badge on stock firmware with Ace Commander 1.4.0, and the hexpansion on `pico2-v8` or newer. If a badge has to be
   reflashed for this, ask Brian first and back up its save.
3. `python3 hosts/hdmi/build_hdmi.py` (keeps line numbers), then from `build/hdmi/`:
   `mpremote connect PORT fs cp -r ace_hdmi :/apps/` and reset. Brian also has this build as a zip, and one at 5 MHz.
4. Loading screen, title, some minutes of COMBAT PRACTICE with the badge's buttons, then F on the title. Log the serial:
   `HDMI ... fps` lines (32-42 on the custom firmware), and `Monitor.status()`'s `refused` should stay 0.
5. If it freezes: `_BAUD = 5_000_000` in `monitor.py`. An early bench test of `machine.SPI` hung at 10 MHz and was stable at
   5 (the hexpansion repo's `firmware/testcard/README.md`), with an older receiver, so it may not apply.
6. If the monitor is blank but the badge carries on: the 5 V boost may be off, as the hexpansion's own app can't attach
   the mirror there. `I2C(port).writeto_mem(0x50, 0x20, b"\x01", addrsize=16)`.

**Then:** if it works, change "has not been tried" in `hosts/hdmi/README.md`, build 284 in BUILD_NOTES.md, and the firmware line in
`plans/RELEASE_1.4.0.md`; the hexpansion's README and `docs/index.md` (another repo) also say monitor mode needs the custom
firmware. `monitor.py` here is a copy of that repo's `firmware/monitor/monitor.py`: change both. If it doesn't, put
the check back with what was found. The gamepad needs the `usbhost` firmware either way.

---

# The earlier handover (2026-12-22, after build 274; parts are done since, such as the 1.3.0 release)

For the Claude session on Brian's Raspberry Pi, from a cloud session that couldn't reach any device.
Read CLAUDE.md first (files, rules, the badge workflow), then builds 266-274 in BUILD_NOTES.md.

**Rules:**
- Copy / reset / REPL on the badge, the Tufty, the Presto or the PicoSystem only after Brian says OK.
- Pushing the release branch and tag, and publishing the GitHub release, are public: ask Brian first.
- Never publish Elite-derived files (`ship_data.py`, `game_data.py`, `elite_sfx.py`): no `--elite` build
  goes in a release.

## Where things stand
- **main is version 1.3.0, not released yet.** The latest release is v1.2.0 (builds up to 265).
- Merged on 2026-12-22, PRs #141 and #142:
  - 266: Adafruit's Mini I2C Gamepad (seesaw) on the Tufty (`hosts/i2c_pads.py`).
  - 267: the Presto (`hosts/presto/`), everything but multiplayer.
  - 268-273: the PicoSystem (`hosts/picosystem/`), fighting only, with computer pilots.
  - 274: the PicoSystem is released as a `.uf2`, with its key guide.
- The badge game, the Pi's and the multiplayer packets (envelope 0xA5) are unchanged since 1.2.0.

## Job 1: release 1.3.0
1. `git checkout main && git pull`; the tree must be clean.
2. Install littlefs-python for the Python that runs `make_release.py` (new: the PicoSystem's `.uf2` needs it).
   As before it also needs ReportLab, the DejaVu fonts, pygame, the badge's mpy-cross 1.28 and
   MicroPython 1.29's (`~/.local/share/venvs/mpycross129`). Pimoroni's firmware is downloaded the first time
   into `build/firmware/` and its checksum looked at.
3. `python3 tests/run_all.py`. **The whole suite was last run at build 269, in the cloud without the
   Elite files:** 14 files failed, the same 14 as on 1.2.0's code: test_app, commander, describe,
   equip_effects, equipment, find, galaxy, game, leds, market, missions, shipyard, test_pi_fill and
   test_pi_wide. Most need the Elite files, so they should pass here. **Look at test_pi_wide**: it failed on
   a "lobby keys at" check, not for want of the Elite files.
4. `python3 tools/make_release.py 1.3.0` (publishes nothing). **It hasn't been run whole since build 274
   changed it**: only its PicoSystem and Presto parts, with test version numbers. In `build/release/` there should be:
   - `ace_commander-tufty-1.3.0.zip`, `ace_commander-presto-1.3.0.zip`, `ace_commander-pi-1.3.0.zip`
   - `ace_commander-picosystem-1.3.0.uf2` (about 1.3 MB) and `ace_commander-picosystem-1.3.0-KEY_GUIDE.pdf`
5. With Brian's OK: `python3 tools/make_release.py 1.3.0 --push` (the `release` branch and tag v1.3.0).
6. The other guides, as 1.2.0 had them:

       python3 tools/make_key_guide.py --platform badge build/release/Ace_Commander_Key_Guide.pdf
       python3 tools/make_key_guide.py --platform server build/release/Ace_Commander_Server_Guide.pdf
       python3 tools/make_pad_guide.py build/release/Ace_Commander_Pad_Guide.pdf
       python3 tools/make_multiplayer_guide.py build/release/Ace_Commander_Multiplayer_Guide.pdf

7. With Brian's OK: the GitHub release on tag v1.3.0, called "Ace Commander 1.3.0", with the notes in
   `plans/RELEASE_1.3.0.md` and those nine files. If the Presto or the gamepad has been tried by then, change the
   notes: they say neither has.
8. Check the badge's app store offers 1.3.0.

## Job 2: first runs on real hardware
- **Presto** (Brian didn't have it to hand on 2026-12-22): firmware v2.0.0 and a pad on the Qw/ST connector.
  `python3 hosts/presto/build_presto.py --mpy --copy PORT`, then Ace Commander in its launcher. Look at: does
  it start, the frame rate, the text's size, the buzzer (GPIO 43), the back LEDs, both pads, the save after a
  restart. Only ever run on a PC with stand-ins.
- **Adafruit gamepad on the Tufty**: found at start-up and when plugged in later, the stick's directions and
  how it steers, START as + and SELECT as -, and the Qw/ST Pad still working.
- Then change "not yet run" in README.md, `hosts/presto/README.md` and CLAUDE.md, and add to BUILD_NOTES.md.

## The PicoSystem: what Brian has said
- It runs on Brian's, installed from an Android phone with the `.uf2`. "seems better, working well fps is reported as 20"
  (build 272); "seems to be working ok" (build 273). Which mode the 20 was in isn't known.
- **Decided:** fighting only, no radio multiplayer; released as a `.uf2`; DEBUG stays on; an update may wipe the
  best scores ("don't worry about saving scores").
- Still to hear: the frame rate with 3 A SIDE, whether HARD is fair now (`PUNCH`, `RELOAD` in `pico_match.py`), and the
  voltage at which BATTERY LOW comes up and how long it lasts after (`BARS` in `pico_ace.py` is a guess from
  lithium batteries in general).
- The emulator used in the cloud isn't in the repo: rp2040js, with the buttons' pads set to their reset value
  (0x56) and the end of each screen transfer supplied by hand. Its 20 frames a second matched the real one.

---

# Older, written 2026-12-04 (build 232)

Not looked at again since: releases up to 1.2.0 have come out, so some of this will be done. Check
BUILD_NOTES.md and ask Brian before acting on any of it. The whole old handover is in git (1b569fd).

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
- **DENSE on the CardputerZero: timed (2026-12-04),** ~39 fps, dips to 21 facing the field; Brian:
  it plays DENSE (build 236).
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
