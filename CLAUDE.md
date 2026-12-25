# Ace Commander for the EMF Tildagon / Spaceagon badge

Notes for picking this project up in a new session.


## What this is

A MicroPython app for the 2026 EMF Camp "Spaceagon" badge (Tildagon with the 2026 front
board): a wireframe flight combat game plus a ship viewer, using the ship geometry and stats
of BBC Micro Elite. Brian's constraints: plain MicroPython, **no custom firmware build**.
C or `@micropython.viper` is welcome only if measurements show it would help.

Built from `DESIGN.md`: phase 1 (title screen, saved commander with rank, three levels, new
button layout) and phase 2 (galaxy, local and galactic charts, system data, hyperspace,
fuel, docked screens as tabs, launch tunnel), and the start of phase 3 (build 26: planet,
sun, station, compass, jump drive, automatic docking; build 27: docking by hand; build
30: the market; 31: scooped cargo; 32: bounties, which finishes phase 3), and the start
of phase 4 (build 33: the Equip ship screen; build 36: every item's effect). Phases 4 and
5 are done, the system description sentence (build 52) and the disc version's two
missions (build 54). Phase 6's ship types are done (builds 78-84: Shipyard, Hangar, jump
ranges, stolen ships), with NPC escape pods (86), finding a system by name (88) and a
commander name (89); released as v0.3.0 (2026-11-18), latest release v0.3.2 (2026-11-19,
builds 93-95). Hardcore Mode, the keyboard and the four views are merged (see below).
Other devices are in `hosts/`: the Pi, the Tufty 2350 since build 109 (`hosts/tufty/`), the Presto
(build 267) and the PicoSystem (builds 268-269, fighting only).
**The plan for the next session is `hosts/NEXT_SESSION.md`.**

## Files

- `app.py` - **the loading screen** (build 50). The badge's launcher imports
  `<folder>.app` and starts its `__app_export__` (firmware `system/launcher/utils.py`), so
  this file must be `app.py` and stay tiny: it draws at once, imports the other modules one
  by one with a progress bar, then hosts the real app. On a PC (tests) the package's
  `__init__` gives `ace.AceCommander` directly.
- `letters.py` - the name in block letters (rectangles), shared by `title.py` and the
  loading screen; imports nothing.
- `ace.py` - **the real app** (it was `app.py` until build 49; older notes below that say
  `app._dock`, `app.py` and so on mean this file): menu, input (reads `controls.Controls`),
  which LED effect to show, pause, PERF logging. Since build 103 it imports no firmware:
  the device's side is `self.platform` (`PLATFORM.Platform`, below).
- `config.py` - the platform layer's settings and storage (build 100): where the save,
  options.json and debug.txt live (`data_dir`, `data(name)`), and a host's switches (DEBUG
  menu, PERF log, key log, title QUIT, draw distance, `input`, `platform`). A host sets it before
  importing the game. Imports nothing.
- `controls.py` - which controls are down, by name (build 101): `held`, `hit`, `typed`,
  `keyboard`, `as_buttons`, fed by `press(key, names, ch, badge)` / `release(key)`. It
  replaced `Pad`; **older notes that say `Pad` mean this and `platform_tildagon.Input`.**
- `platform_tildagon.py` - what only the badge's firmware can do. `Input` (build 101)
  matches the firmware's button events to control names (a button counts as each of its
  parents; Keyboard Hexpansion quirks: TAB by name). `Platform` (build 103, moved out of
  `ace.py`): the LED ring, tilt (`imu`), the firmware's TextDialog (registered to the host),
  keyboard hexpansion detection, the frame loop (`run`, the scheduler shortcut) and
  `minimise`; `App` (the firmware's `app.App`, the game's base class) and `owner_name()`
  (the badge's settings). The interface is at the top of the file; a host gives
  `config.platform` its own module with the same names (the Pi: `hosts/pi/platform_pi.py`).
  Imported only when `config.platform` is None.
- `i2s_sound.py` - the game's sounds (`sfx.py`) on an I2S amp or DAC on a hexpansion port
  (build 145; replaced the Qwiic buzzer): `Synth` makes square waves and noise as they play
  (viper inner loops on the badge), writing only ~`LEAD_MS` ahead each frame; `open_i2s(port)`
  as BadgeRadio (HS1 BCLK, HS2 LRC, HS3 DIN). Opened on the first sound, closed by `minimise`.
  Options: SOUND ON / MUTED, VOLUME 1-11 (`sfx.VOLUMES`), SOUND PORT 1-6 (default 2; IN USE if another hexpansion's app has it), TEST SOUND.
  The Pi makes its sounds with it too (`Synth.render`, build 146); the Tufty has a Qwiic
  buzzer instead (`hosts/tufty/buzzer_tufty.py`: SparkFun, or Arduino Modulino).
- `layout.py` - how flight is laid out (build 105, platform layer step 4; imports nothing):
  `Layout` (the badge's: round 240 screen, all 3D view, the round HUD) with the view's and
  tunnels' half sizes, `dust_x` (the stardust's spread: `Game.dust_x`), `leds` (False: being
  hit shows on the screen) and `view` / `tunnel` / `hud` / `done`, which `cockpit.draw_world`,
  `draw_hud` and `draw_tunnel` call; a host sets `config.layout` (the Pi: `layout_pi.PiLayout`).
  Menus and docked screens stay on the 240 canvas.
- `game.py` - game rules, including the star system (`Space`, `Game.enter`). No badge
  imports, so it runs on a PC.
- `cockpit.py` - flight view, HUD, radar. Built from rectangles (see Speed).
- `duel.py`, `netplay.py`, `net_espnow.py` - multiplayer (2026-11-24, `plans/MULTIPLAYER.md`):
  MULTIPLAYER on the title screen when `platform.radio()` exists (it was DUEL until build
  148); up to four players (eight since build 238: `config.max_players`, two-column lobbies with
  device tags `duel.DEV_TAGS`), modes DUEL, FREE FOR ALL, TEAMS, CAPTURE FLAG, CONVOY CO-OP,
  CONVOY RAID, STATION CO-OP and STATION RAID (builds 148-153: the host decides score,
  flags, convoy, station and pirates); `Game.set_anchor`
  / `world_pose` / `place` keep a shared world; the 32-byte pose packet; ESP-NOW broadcast on
  the badge (`hosts/pi/net_udp.py` on the Pi with `--duel`). Other players' ships are kind
  "player", the host's pirates on the others' screens "npc", the convoy "convoy" (host) and
  rings and the station "mark" (`game.NET_KINDS`). `convoy_ship.py` (committed, original) is
  the convoy's BULK FREIGHTER, made by `tools/make_convoy_ship.py`.
  **Builds 173-177 (2026-11-28):** every packet on every link is in an envelope (version 0xA1,
  the sender's 6-byte player id, the packet: `hosts/pi/envelope.py`, inline in `net_espnow.py`);
  another version is skipped and flagged UPDATE REQUIRED. The Pi plays badges with `--bridge`
  through a 2024 badge running ESP-NOW Link (its own repo, `~/Code/espnow_link`,
  Corteil/tildagon-espnow-link; `hosts/pi/net_bridge.py`, hex lines on USB), and `--bridge --duel`
  relays badges and computers into one game (`hosts/pi/net_relay.py`, one relay a game).
  The same link for an ESP32 on stock MicroPython (an M5Stack AtomS3 Lite) is espnow-bridge's
  dongle (Corteil/espnow-bridge, `~/Code/espnow-bridge`; `tools/bridge/` here until build 196,
  now a pointer). Since build 196 `net_bridge.py` is that library's `host.Link` plus the
  envelope and NETWORK INFO (`hosts/pi/espnow_bridge/`, a copy: update it with espnow-bridge's
  `tools/vendor.py hosts/pi --host --no-device`; test_pi_bridge checks it). Since build 197
  the badge's `net_espnow.py` is that library's `radio.Link` plus the envelope (`espnow_bridge/`
  at the top, a copy: `tools/vendor.py .`; test_net_espnow checks it; the build takes that
  one folder). Measured first: the same garbage and time a recv() (BUILD_NOTES, build 197). Lobby: B or its last line opens NETWORK INFO. Multiplayer is
  on standard rules but the ECM by hand (B; R on a keyboard, also Hardcore's ECM key), and no
  energy bomb or escape pod (build 232: `Game.net` set).
  **Builds 178-179 (spectator, Pi and PC only, plans/SPECTATOR.md):** `hosts/pi/spectate.py`
  hears a game with no ship and never sends; it reads duel.py's packet formats (a packet change
  there must follow here) and flies its own copy of each missile. `hosts/pi/spectate_view.py`
  (`run.py --spectate`) draws FOLLOW with `cockpit._draw_world` on a Game of its own (the
  camera is its anchor). Nothing of it goes on the badges (Brian: no badge payload).
  **Build 207:** `hosts/pi/replay.py`: R in the spectator / server records what the spectator hears
  (`Recorder` round its link, a preamble of HELLO / START / STATE), saved as `.acr` in
  `~/Videos/Ace Commander/`; `run.py --replay [FILE]` plays it in the spectator's views (`Player`,
  `ReplayLink`), `--export` / E make an MP4 through ffmpeg. A packet format change makes old
  replays unplayable (refused by the header's envelope version and player count).
  **Build 275:** photo mode (`hosts/pi/photo.py`, `run.py --photo [FILE]`): `Shot` is a set-up at
  frame 0 plus timed events, `bake()` works them out (missile paths, beams, explosions, deaths) and
  frame t is then looked up, so it plays backwards and between frames; `PhotoScene` is
  `spectate_view.Scene` fed from it, drawn at `SUB` times the cockpit's whole pixels.
  **Build 276:** `Shot` is in `hosts/pi/photo_shot.py`: an `Item` flown by hand keeps the controls, not the
  places (`runs`; `push` / `cut` / `pose(t)`), and `bake(f)` carries on from the last frame worked out (call
  `changed()` after changing the past). `Film` is a recorded game (.acr) as Items with a `Track`, read a
  little a frame; what is changed on them is kept as `over` (`photo-<name>.json`). Colour fill is
  drawn by swapping `cockpit._draw_obj` / `_globe` while photo mode draws: `cockpit.py` is unchanged.
  **Build 277:** a laser is always the line of the ship's sight, target or not (`Shot._crosses`, the box round
  the shape), looked at on every frame of its beam.
  **Build 278:** each beam and missile keeps its event (`Shot.beams[..][7]`, `Shot.fired`), so a click finds it. A `Button` with `hold` goes on while it is down.
  **Build 208:** the server's results (`plans/MULTIPLAYER_EXTRAS.md`): `hosts/pi/tally.py` (per-round
  counts fed by the spectator, match score, Elite rating, awards) and `hosts/pi/results_pane.py`
  (the table and kill table, after each round over the views and after the game in the lobby).
  Server-hosted games only; nothing sent.
  **Build 246:** two screens (`hosts/pi/desk.py`, `run.py --spectate --two-screens [DISPLAY]`):
  the window is the director's desk (`Desk`, a `spectate_view.View`: PROGRAM / PREVIEW shots of
  layouts and sources (PIP with a floating inset, STRIP's cells right / left / both sides, 2 + CELLS, 4:3 + SCORES; cells
  follow the players), SWAP, live
  source previews, mouse drag and drop, double click for full screen, H keys guide; the server
  menu takes the mouse; between games the output's lobby shows the setup and each device's keys
  in turn). Each device's flight controls for these screens are `hosts/pi/key_help.py` (copied from
  the printed guides: change both); `config.player_keys` puts the Pi's beside a party's PLAYER page) and a second
  SDL window (`Output`, `pygame._sdl2.video`) shows PROGRAM; `View.draw_source` draws any source in
  a pane; `spectate_view.loop` passes mouse events, closing one window and `present()`.
  `tools/make_key_guide.py --platform server` is its printed guide (SERVER_GUIDE.pdf in the Pi zip).
  **Builds 181-182 (2026-12-01):** the lobby's link lines (the Pi: BADGES / NETWORK,
  `hosts/pi/links_pi.py`, found by ace through `platform.radio.rows()` / `toggle(i)`); TIME,
  LIVES and ROUNDS for every mode (kept per `duel.mode_kind`), the host scores a duel too, a
  game ends after ROUNDS matches and everyone goes back to the lobby; laser colours and the
  PLAYER page; PARTY on the HOSTING page (build 183), defenders blue by default.
  **Build 184:** a SERVER host with no ship (the Pi's spectator, `hosts/pi/server.py` and
  `server_view.py`, run.py --spectate): slot 0 with no ship (`Duel.served`), its players 1-4; per-slot fields are `MAX_SLOTS` long;
  duel.py asks `hosting()` / `hslot` / `seat()`, never "slot 0". A 3 s countdown before every
  match (`duel.COUNTDOWN`; tests set it to 0). Envelope 0xA3; 0xA4 since build 219 (Build B: FRIENDLY FIRE, bit 128); 0xA5 since build 238
  (eight players). Free for all's STARTS: 3D (build 239, `COPT_3D`).
  **`PROTOCOL.md` describes every packet byte by byte (build 240): change it with any packet
  change (`tests/test_protocol_doc.py` checks kinds, sizes and the version).** Build 240: each
  player picks a ship (`ships.PLAY_SHIPS`; since build 242 it flies as in the main game:
  `ships.fit_play`, hit at its own size) and the host the LASER (`duel.LASER_KINDS`, on every mount).
  **Build 279:** free for all's KILLS TO WIN (`duel.KILLS_CHOICES`, `step_kills`, `win_kills`; in spare bits,
  so 1.2.0 and 1.3.0 devices still join); co-op's kills are the pirates (`STATE` scores); a party keeps the
  player's name. `tests/render_lobbies.py` draws every lobby page and finds text overlapping or off the
  screen (`test_lobbies.py`): run it after changing one.
- `field.py`, `rock_ships.py` - Capture Flag's asteroid field (builds 224-226): 24 rocks from
  the host's seed in START (`field.make`, our own generator; the first, a large lump, always
  blocks the line between the rings: build 226; DENSE for Pi-only games: builds 227-228 (rings never filled: 228), since build 231 a
  sphere of 108 inside `field.SPHERE_R` that is also the playing field's edge (warning, RETURN TO
  FIELD count, then out of the match: `duel.DQ_SRC`, `Duel.dq`), `duel.DEV_*` / `DENSE_DEVICES`, `config.device_type`), nine original shapes made by
  `tools/make_rocks.py` (committed); rocks are marks with `Obj.rock_r`, listed in `Game.field`:
  solid, stop lasers and missiles (`GONE_ROCK`), block lock; drawn far to near, a big one filled
  only with something behind it (`cockpit._draw_field`, `FILLS_MAX`). `tests/render_field.py`
  renders the field. The flag lamp and hollow rings on the radar: build 225. **Build 235 (Brian): no rocks on
  the badge or the Tufty**: a game has a field only when every player is on a Pi or a computer
  (`duel.ROCK_DEVICES`), else FIELD NONE (open space). **Build 237: HUGE** (432 rocks inside
  `field.HUGE_R`) when every player and a server is on a Pi 5 class or a computer (`duel.DEV_FAST`,
  `HUGE_DEVICES`; a Pi 4 is `DEV_PC`).
- `viewer.py` - ship viewer. `bench.py` - the speed test (DEBUG > DISPLAY > SPEED TEST since build 72;
  imported only when it is opened, since 2026-11-20).
- `title.py` - title screen: block-letter name from rectangles, tumbling ship, one menu line.
- `awards.py` - the multiplayer awards' names and reasons (build 221), for the server's tally
  and a player's YOUR RESULTS page (the server's RESULTS packet sends them as a mask): keep the
  order, add at the end.
- `rules.py` - `GameRules`: Hardcore Mode's flags, one per assist. Rules only.
- `optmenu.py` - **OPTIONS, one menu** (build 202, `plans/MENUS.md`): the page list and the
  moves round it (`Menu`: page, sel; up / down, left / right or C, F back). The lines are
  `ace._opt_lines(page)`, each `(label, why)`: why None if it can change here, else drawn faded
  with the reason. Pages GAME, COMMANDER, CONTROLS, SOUND & LIGHTS, DISPLAY, MULTIPLAYER, DEBUG;
  the same lines from the title screen (mode "options"), docked (C on Status, `=`; ace works it,
  docked.py only calls `_draw_omenu`) and the pause menu (fsub "options", was SETTINGS). A host's
  own lines through `platform.settings()` (the Pi's LAYOUT, FULL SCREEN, HD: `run.Host.option_lines`;
  none on the CardputerZero). `_settings()` is every line's label (the tests' view), `_change(label,
  left)` changes one. **Older notes that say Settings or `fsub == "settings"` mean this.**
- `screens.py` - the in-flight screens on the number row (Market Prices, Commander Status,
  Inventory; the game keeps running), imported the first time one is opened.
- `commander.py` - the saved commander (level, kills, rank, star system, fuel). Rules only,
  no badge imports. Saved to `commander.json` next to the app (gitignored).
- `galaxy.py` - the 256 star systems, worked out from three seeds. Rules only.
- `chart.py` - the local and galactic charts (imported the first time one is opened).
- `find.py` - finding a system by name on the Galactic chart (build 88): the keyboard's
  page; without a keyboard ace.py uses the platform's text entry (the firmware's TextDialog).
- `docked.py` - the docked tabs: Status, Market, Local chart, Galactic chart, System data.
- `market.py` - market prices, stock, buying and selling. Rules only, no badge imports.
- `equipment.py` - the Equip ship screen's rules: what is on sale, prices, fitting.
- `ships.py` - the ship types you can own and fly (build 78): price, hold, mounts, pylons,
  fuel tank (jump range), flight stats from the blueprint, the shipyard's stock, the
  hangar's entries. Rules only.
- `describe.py` - the system description sentence ("goat soup"): the original's extended
  tokens from `game_data.py`, put together as DETOK does; also the mission texts and the
  special system sentences. Rules only.
- `missions.py` - the disc version's two missions (Constrictor, Thargoid plans). Rules only.
- `briefing.py` - INCOMING MESSAGE and the mission texts, a screen at a time, on docking.
- `original_ships.py` - **the game's own ships** (build 55), committed: 31 original
  designs, one for each role the game knows by Elite's names, with their own names
  (entry[5], `Blueprint.title`). Made by `tools/make_original_ships.py` with
  `tools/shipmaker.py` (convex hulls from corner points, explicit faces, lines on faces).
  Used when the Elite files are missing, or with Options > DATA: OWN (see `content.py`).
- `original_data.py` - **the game's own galaxy, market and equipment** (build 56),
  committed: seeds, letter pairs, start (Daenor), goods, equipment prices, and where the
  missions happen (`MISSION_PLACES`, read by `missions.use`).
- `content.py` - decides once at start-up whose content is used: Elite's
  (`ship_data.py` + `game_data.py`) or the game's own (`original_*`). Own if either Elite
  file is missing or options.json has "own" (old key "own_ships"). `ace.SHIPS`,
  `ace.game_data` and `docked.game_data` come from it.
- `ship_data.py`, `game_data.py` - generated, **gitignored** (see Licensing). 31 ships; the
  galaxy's seeds, name letter pairs, starting place, the market's 17 goods and the 14
  equipment prices. Both must be copied to the badge.
- `tools/import_ships.py`, `tools/import_galaxy.py` - make those two from the Elite source.
- `tools/build_mpy.py` - a compiled copy for the badge (2026-11-20): every module as `.mpy`
  except `app.py` and `__init__.py`, into `build/badge/ace_commander/` (gitignored); about
  176 KB against 496 KB of source, and no compiling at start-up. Needs the badge's own
  mpy-cross (1.28, the Pi's firmware build); `--elite` adds your Elite files, `--elite-only`
  leaves out the game's own content too (about 32 KB; `content.py` then falls back to Elite's
  and Options > DATA isn't offered, `content.CAN_SWITCH`), `--copy PORT`
  copies with mpremote, removes the `.py` each `.mpy` replaces (MicroPython imports `.py`
  first) and checks sizes. **Not yet tried on the badge**: check it starts, how much faster
  the loading screen is, and that tracebacks still give line numbers. Not yet known whether
  the app store takes `.mpy` in a release.
- `tools/make_release.py V [--commit] [--push]` - **the release (0.4.0 on)**: the badge app
  compiled (build_mpy, no Elite files) committed onto the `release` branch and tagged there
  (the app store installs GitHub's tarball of the tagged commit), plus the Tufty, Presto and Pi zips
  and the PicoSystem's `.uf2` (firmware and game; build 274) in `build/release/` to attach to the GitHub release. Change the version in `tildagon.toml`
  and `metadata.json` on main first. `app.py` removes old .py files that a .mpy replaces (the
  store's update deletes nothing).
- `tools/badge_log.py`, `deploy.bat` - copy to the badge, restart it, save its serial output
  to `badge_log.txt`.
- `tests/` - PC test suite with stand-ins for the badge firmware.
- `hosts/` - the same game on other devices, left out of release tarballs (`.gitattributes`).
  `hosts/pi/` (2026-11-19, P0): pygame window; `platform_pi.py` the Pi's platform (build
  103: LED ring in `LEDS`, no tilt or firmware dialog, `minimise` ends the program; it
  replaced the firmware stand-ins `pi_firmware.py`),
  `controls_pi.py` (each key and button with the control names the badge would give it,
  checked by `tests/test_pi_controls.py`; `Feed`, set as `config.input`), `ctx_pygame.py` (the ctx calls at scale), `keys_pi.py`
  (arrows = joystick, F1-F6 = badge A-F, the rest = Keyboard Hexpansion; docked, letters A-F
  are the badge's buttons, done by the game: `Controls.as_buttons`), `run.py` (`Host`:
  loop, round mask, LED ring). `pad_pi.py` (P2: a game controller; flying `FLIGHT_MAP` with analogue sticks through
  `AceCommander.analog` and `Game` yaw, on in-flight screens `SCREEN_MAP`, elsewhere `BADGE_MAP`, the pad as the badge; hints
  name the pad's buttons after a pad press: `ctx_pygame.relabel`). P3: `dash_pi.py` (the Elite layout's dashboard, the Tufty's
  layout with Elite's gauges, any window width); `run.Host` layouts "badge" / "elite" (F10),
  F11 full screen, F12 screenshot, resizable, `pi.json`; flight laid out by `layout_pi.PiLayout`
  (`config.layout`, build 105; hooks on `cockpit.draw_world` / `draw_hud` / `draw_tunnel` before). Tests:
  `hosts/pi/tests/test_pi_host.py`, `test_pi_trip.py` and `test_pi_pad.py`
  (P1: a whole trip by keys; SDL dummy driver), run by `tests/run_all.py` when pygame is there.
  `run.load_game` keeps save, options.json and debug.txt in `~/.local/share/ace_commander/`
  (it sets `config.py` before importing the game, build 100); DEBUG and PERF only with `--debug`. Plan: `hosts/pi/PLAN.md`.
  `hosts/tufty/` (build 109, from `Corteil/tufty_ace_commarder`, which it replaces): the Tufty
  2350 on Badgeware v3 (bw-1.29.0, MicroPython 1.29, ~8 MB RAM), on the same platform layer:
  `platform_tufty.py` (the LED ring in `LEDS`, painted as a border round the view and the case
  lights), `controls_tufty.py` (with the Qw/ST Pad, on I2C0 GP4/GP5 at 0x21: Tufty A/B/C = badge
  A/B/C, UP/DOWN = F/E, Pad D-pad = joystick, A=C, B=D, X=F, Y=E, + = A, - = B; without it,
  build 111: A/C/UP/DOWN = the joystick, B = the badge's C, and `config.practice_only`), `layout_tufty.py` with
  `dash_tufty.py` (a 320 x 180 view over a 320 x 60 dashboard), `ctx_tufty.py` (the ctx calls
  on Badgeware v3's `screen`: plain x, y everywhere except `screen.circle(vec2, r)` and
  `shape.custom([vec2, ...])`, one outline a call; pixel fonts picked by size), `host_tufty.py`
  and `app/__init__.py` (`run(update)`; Badgeware's names are builtins found by plain name, not
  `getattr(builtins)`). Saves in `/state/ace_commander/` (the app folder is read-only).
  `build_tufty.py [--elite] [--mpy] [--copy /media/pi/TUFTY]` makes `build/tufty/ace_commander/`
  (`--mpy`: compiled with MicroPython 1.29's mpy-cross in `~/.local/share/venvs/mpycross129`,
  not the badge's 1.28); a loading screen with a tumbling Kestrel, held 3 s; copy it
  with the TUFTY drive (`mpremote ... exec 'launch("/system/apps/mass_storage")'`, then
  `udisksctl unmount -b /dev/sda` and reset; stop any serial logger on the port first). Test:
  `hosts/tufty/tests/test_tufty_host.py` on strict v3 stand-ins (`sim_badgeware.py`).
  API reference: `~/Code/tufty2350` and `~/Code/picovector-micropython` (newer than the Tufty's
  v3.1.1 in places: check calls on the Tufty).

  `hosts/i2c_pads.py` (build 266; the Tufty and the Presto): `open_pad(i2c)` finds a Qw/ST Pad or
  Adafruit's Mini I2C Gamepad (seesaw, 5743, 0x50-0x53), both read as the Pad's button names
  (START = +, SELECT = -); the Adafruit's stick also steers in proportion (`Steer`,
  `AceCommander.analog`). Tests: `tests/test_i2c_pads.py`, stand-ins `hosts/sim_pads.py`.
  `hosts/presto/` (build 267): firmware v2.0.0, 240 x 240 PicoGraphics, the badge's round layout,
  the Tufty's controls and buzzer code; no multiplayer, no touch. `fonts_presto.py` is made by
  `tools/make_presto_fonts.py`. `build_presto.py [--elite] [--mpy] [--copy PORT]`; saves in
  `/state/ace_commander`. Test: `hosts/presto/tests/test_presto_host.py`.
  `hosts/picosystem/` (build 268): **fighting only (Brian, 2026-12-22)**: 204 KB of heap in
  all. Combat practice, and since build 269 DUEL, FREE FOR ALL, TEAMS and CAPTURE FLAG against computer
  pilots (`pico_match.py`: `Fight`, a Game subclass, and `Match`; not duel.py, no radio). Its own small app (`pico_ace.py`, not ace.py) on game.py / cockpit.py / ships.py cut
  down at build time by `trim.py` (ROOTS: what must stay; CUT: what is only reached behind a
  star system, a docking computer, another player, another view or rocks). **After changing game.py
  or cockpit.py run `hosts/picosystem/tests/test_picosystem.py`**: it plays the cut game against the
  whole one step for step, and says if a name in trim.py has gone or something kept needs
  something cut. The PicoSystem build runs on Brian's (build 270, `build_picosystem.py --uf2`); the Presto one has not run on a Presto yet (2026-12-22): copy only after Brian says OK.

The repo folder must be called `ace_commander`: the tests import the app as that package, and
it installs to `/apps/ace_commander/` on the badge.

## Working with the badge

- **On Brian's Raspberry Pi the badge is plugged in and Claude can reach it:** copy files
  with `mpremote connect auto fs cp ... :/apps/ace_commander/`, `mpremote connect auto reset`,
  and log with `python3 tools/badge_log.py SECONDS PORT` (only one program can hold the port).
  On 2026-11-19 the badge was `/dev/ttyACM0`, the Tufty 2350 `/dev/ttyACM1` and a Raspberry
  Pi Debug Probe `/dev/ttyACM2`. **Copy, reset or open a REPL on the badge or the Tufty only
  after Brian says OK.** Brian has two badges: serial
  `7c4fad337ac00000` (the usual one) and `64e83372252c0000` (build 34 put on it
  2026-11-14 over an older build; it keeps its own `commander.json`). Both run
  MicroPython 1.28; check `/dev/serial/by-id/` to see which is plugged in. To test over the REPL (`mpremote run x.py`),
  `import system.scheduler` first, or importing the app fails with
  `ImportError: can't import name eventbus` (the firmware's eventbus and scheduler import
  each other; at boot the scheduler comes first).
  The rest of this list is the older Windows / cloud-session workflow.
- Claude cannot reach the badge's serial port from its sandbox, and cannot type into a
  terminal by screen control (terminals are click-only). The loop that works: Claude writes
  files into this folder, Brian double-clicks `deploy.bat`, uses the badge, then says so, and
  Claude reads `badge_log.txt`.
- The badge was on **COM13** (`set BADGE_PORT=` at the top of `deploy.bat`).
- `deploy.bat` copies the code files; `deploy.bat all` also copies `ship_data.py`.
- A crashed app prints a traceback to serial, so it lands in `badge_log.txt`.
- All files on the badge must come from the same build. A mismatch between `app.py` and
  `cockpit.py` caused the one crash seen so far.

## Tests

`python tests/run_all.py` from the repo folder (28 test files in `tests/`, plus the
Pi host's when pygame is installed; without the Elite files the
game's own content is used, but some tests need Elite's, so generate them first with the
two `tools/import_*.py` from a clone of the disc source; they stay gitignored). `tests/render.py`
draws real frames to `tests/shots/*.png` with Pillow, which is how layout was checked.
`tests/badge_stubs.py` copies the firmware's button matching rules, so joystick-versus-button
logic is tested for real. Also compile with the badge's own compiler, which the firmware
build in `~/Code/tildagon-firmware-builds` leaves behind (v1.28.0, the badge's version; runs
on the Pi without Docker):
`~/Code/tildagon-firmware-builds/work/2026-v2.2.1-rc1-mirror/badge-2024-software/micropython/mpy-cross/build/mpy-cross -march=xtensawin -o /tmp/x.mpy app.py`
for each `.py` file. Don't use `pip install mpy-cross`: it is a newer MicroPython (v1.29).

Nothing here proves behaviour on the badge. Say so when reporting.

## Firmware facts (read from the source, not guessed)

Source: `github.com/emfcamp/badge-2024-software`, folder `modules/`. Brian's own working app
`github.com/Corteil/file_explorer` is a good reference for app structure.

- Apps are packages: `__init__.py`, `app.py`, `tildagon.toml`, `metadata.json`. The app class
  must call `super().__init__()`.
- Buttons A to F are also UP, RIGHT, CONFIRM, DOWN, LEFT, CANCEL (`BUTTON_TYPES`). To tell a
  lettered button from the joystick use `frontboards.common.FRONTBOARD_BUTTON_TYPES["A".."F"]`
  and `events.joystick.JOYSTICK_BUTTON_TYPES["UP"/"DOWN"/"LEFT"/"RIGHT"/"SELECT"]`. The
  joystick is a digital 5-way switch. Only the current firmware, which has both, is
  supported (Brian, 2026-11-18): `ace.py` imports them directly, with no fallback.
- `Buttons.get()` / `.pressed()` search every known button in Python on each call. Polling
  about 25 controls a frame was a large hidden cost; `platform_tildagon.Input` listens for
  `ButtonDownEvent` / `ButtonUpEvent` on `system.eventbus` instead and feeds `controls.Controls`.
- Frame loop (`modules/app.py`, `modules/system/scheduler/__init__.py`): the default
  `App.run` awaits `render_update`, which sleeps 50 ms after every update. `AceCommander.run`
  overrides it (`platform_tildagon.Platform.run` since build 103): sets `scheduler.render_needed`, yields once, continues. It falls back to
  `render_update` if anything raises or the app is not foregrounded.
- LEDs: `tildagonos.leds[1..12]` is the front ring (0 and 13-18 are other LEDs), values
  0-255, then `.write()`. Emit `PatternDisable()` first and `PatternEnable()` after
  (`system.patterndisplay.events`). `tildagonos.set_led_power(True)`.
- IMU: `imu.acc_read()` gives m/s^2. `imu.mag_read()` works on the 2026 board.
- Keyboard: `events.keyboard.KEYBOARD_BUTTONS` (letters, `SPACE`, `ENTER`, arrows...).
- `ctx` draws straight into the framebuffer; `display.end_frame` then sends it to the screen.
- **Garbage costs more than drawing (measured 2026-11-21, builds 106 and 108).** Every float
  is a new object on the badge. `gc.threshold()` is -1. The Python heap starts at 64 KB and
  grows (doubling) only when a collection can't free enough, and hands back any area left
  empty (MicroPython `MICROPY_GC_SPLIT_HEAP_AUTO`), so it hugs what is in use: with the
  game's ~450 KB there was room for ~60 KB of garbage, a collection (100-180 ms) every 10-15
  flight frames, seen as the stardust stuttering. `gc.mem_free()` also counts the system
  block the heap could grow into (`esp32.idf_heap_info(esp32.HEAP_DATA)`, largest free), so
  it looks far bigger than the heap's real free space. Since build 108
  `platform_tildagon.Platform._grow_heap` grows it once at start and keeps an anchor in the
  new area: collections every ~100 frames. Filling even a full-screen
  polygon or big circle adds only 1-1.5 ms to a frame, a stroked 48-point ring about 3 ms; a
  frame with nothing drawn is about 17.6 ms (`display.end_frame`). So in the frame path prefer
  whole numbers and lists made once over floats and new tuples. Measure on the badge from the
  REPL (`mpremote connect PORT resume run x.py`, `import system.scheduler` first) with
  `gc.mem_alloc()` round a call with `gc.disable()`, and `display.get_ctx()` / `end_frame`.
- A screen-reader hook prints every changed `ctx.text` string to serial, another reason to
  avoid per-frame text.

## Build history and speed measurements

Build history (builds 13 to 59, Brian's decisions per feature) and the badge speed
measurements (cost of each drawing call, garbage per frame) are in `BUILD_NOTES.md`. Read
the relevant build there before changing a feature.

## Next steps

**v0.3.0 (2026-11-18)** has ship types (`ships.py`: `Game.set_ship`, Shipyard / Hangar,
`Commander.ship` / `.stolen` / `.hangar`, per-ship fuel tanks), Elite's weapon ranges, NPC
escape pods, the CONTROLS flip, Galactic chart search (`find.py`) and the commander's
name. Brian's rules are in BUILD_NOTES.md builds 76-90. **The firmware's dialogs
(TextDialog) must be registered to `self.host`** (app.py's loader is the focused app; the
eventbus gives buttons only to focused apps), or the badge freezes (build 89).

1. **Tilt steering needs tuning: Brian doesn't like how it feels** (2026-11-13). Build 85
   added Options > TILT, build 87 made it CONTROLS (flips the flight steering up/down,
   left/right or both, joystick included; saved). Ask before changing
   the rest: sensitivity (`TILT_FULL`), dead zone (`TILT_DEADZONE`), or the D hold time
   (`HOLD_MISSILE`).
2. Missile lock (build 19): the diamond is red, then green after `LOCK_TIME` (2 s, Brian's
   choice after playing with 1 s) and only then will D fire.
3. OPTIONS has a DEBUG page of cheats, last on its top page, in flight too (build 202: no longer on
   the pause menu itself) (`DEBUG_MENU` in `ace.py`, on by default
   while the game is being built; `Game.god` is the invincibility flag). Add a cheat there for
   each new thing that is slow to reach by playing, and turn it off before publishing.
   Its title shows the version from `metadata.json` (`ace.build()`). Since the releases,
   `version` in `metadata.json` and `tildagon.toml` changes only for a release ("0.3.2");
   each build is numbered and described in `BUILD_NOTES.md` instead (build 99 on 2026-11-20).
4. Level names are EASY / NORMAL / HARD (kept for release, build 58); their numbers are
   `commander.py` (`RANK_DIVISOR`) and `game.py` (`LEVELS`).

## Not yet confirmed on the badge

This list dates from the early builds and may be out of date: later confirmations are in
`BUILD_NOTES.md`. Newest unconfirmed (2026-11-20): build 98 (the docking computer's view
shows the ship you bought) and build 99 (the sun's heat kills as in Elite; its edge drawn as
a horizon while skimming; frame time near the sun not measured).

- Tilt axis directions (`TILT_PITCH_SIGN`, `TILT_ROLL_SIGN`, `TILT_SWAP_AXES`).
- The local chart and hyperspace (build 20): cursor speed (`CURSOR_SPEED` in `chart.py`),
  whether the ring and dots read well, the streaks on arriving.
- Arriving (build 21, kept in build 26): whether 3 / 4 / 5 ships is the right fight.
- The star system (build 26): whether the planet, sun, station and compass read well;
  `ARRIVE_DIST`, `SAFE_K`, `JUMP_K`, `ENCOUNTER_EVERY` and `DOCK_DIST` by feel; the frame
  rate with the planet in view.
- Docking by hand (build 27): whether A is possible with the digital joystick (the
  tolerances above), whether B's beam feels right, crash damage and bounce; not yet on
  the badge (deployed and checked over the REPL; Brian's first test run was fine).
- The docking scene (build 28, confirmed by Brian) with build 29's varied tunnels: whether
  the shapes, morphing and spacings look good on the badge.
- The market (build 30): the layout on the badge, C / D and the repeat speed.
- Scooping into the hold, combat practice pick-ups and the green safe-zone LEDs (build 31).
- The Equip ship tab and the lasers, energy unit and fuel scoops in flight (build 33).
- Bounties (build 32): the cash message on a kill. Encounters by government and the
  planet-sized safe zone (build 32): whether the danger now feels right.
- Whether `deploy.bat`'s copy step reports failures properly (the log step is known to work).

Confirmed by Brian on 2026-11-13: F is faster and E slower; the LEDs flash on a hit and the
badge's own pattern comes back on leaving flight; ships switch from cross markers to
wireframes at a distance that looks fine (`WIRE_MIN`).

Confirmed by Brian on 2026-11-14 (build 25): the DEBUG page shows the build; the launch
tunnel's look and length; the station colours and the LED pulses on launch; the galactic
chart, cursor speed included (`G_CURSOR_SPEED`). Build 25 also flew 5 minutes with docking
and launching and no errors in the log.

## Controls (Brian's choices)

Joystick steers by default. C or joystick press fires, D missile, B energy bomb (once fitted;
it is used up), F/E speed up/down, A in-flight menu (status, settings with steering
and quit). Docked, on the market: joystick up / down picks a good, C buys, D sells (held
buttons repeat); on Equip ship: joystick picks an item, C buys. In tilt steering a tap on D re-zeroes and a hold fires the missile. Hostile ships red on the radar. Hit flash on the LEDs, not a ring
on screen. Enemy lasers run from the ship's gun to the bottom of the screen (the cockpit).

## Hardcore Mode, keyboard and views (started 2026-11-16, merged in PRs #21 and #22)

Brian's plan ("Ace Commander: Hardcore Mode & Keyboard Support"): switch the assists to manual and
control them from the keyboard (Tildagon Keyboard Hexpansion, and the Tufty's Keebdeck). Standard mode
must not change. `rules.py` (`GameRules`, no badge imports, shared with the Tufty port) holds one flag
per assist; `Game.rules` is standard by default and `ace.py` gives a flight `GameRules(...)` when it
starts. **Build 74 (Brian): HARDCORE and LEVEL are picked on the NEW COMMANDER page and then fixed;
only DEBUG > COMMANDER (LEVEL, HARDCORE; in flight at once) changes them.** `Commander.hardcore` is in
the save (`ace._hardcore()`); a save from before has None and takes options.json's old "hardcore"
(`old_hardcore`). OPTIONS > GAME shows the commander's HARDCORE and LEVEL faded (fixed; build 202). Practice's own is `p_hardcore`. Built so far: manual ECM (`Game.fire_ecm`; E key, or both speed buttons together; a pulse reaches only missiles within `ECM_RANGE`, as the automatic one does, and an enemy missile inside it shows "MISSILE IN ECM RANGE" with one beep: build 200) and armed
missiles (`Game.arm_missile` / `unarm_missile`; T / U keys, D arms then fires; lock builds only while
armed). Tests: `tests/test_hardcore.py` (needs no Elite files). Mass lock (all modes, `Game._massed`, `MASS_LOCK_K` 2 radii): the local jump drive drops out near the
planet or sun, "MASS LOCKED"; the station's mass is its safe zone, which is kept (the planet's sphere
does not cover it: the station is 3 radii out). The sun is also covered by the heat rule. Docking: the DOCKING setting exists in every mode, and Hardcore's flag `manual_docking` forces MANUAL (by hand;
the saved style is untouched and the OPTIONS line says "MANUAL"); the only help is a docking computer you
have bought (`Game.computer`). The other jump lock-outs and save-only-when-docked already exist, so they are
not Hardcore flags.
**Four views, in every mode (not a Hardcore flag: Brian, 2026-11-16; checked against the disc source's
VIEW, LOOK1, PU1, PU2, LASER, SIGHT).** `Game.view` 0 front, 1 rear, 2 left, 3 right (`VIEW_NAMES`); the
dashboard, radar and controls don't change. The world stays in the front frame; `Game.enter_view()` /
`leave_view()` flip or swap it as Elite's PU1 / PU2 do (rear: -x, -z; left: (z, -x); right: (-z, x); objects,
their axes, explosion dots, planet, sun, station, `Game.new`) to draw it (`cockpit.draw_world`) and to aim
(`Game._weapons` runs inside it, and the missile is made after leaving it: it always goes straight ahead, as
in Elite; lock follows the view's crosshair). Whole-number exact. Stardust is a copy per view
(`Game.view_dust`, `DUST_MID`): from the rear it rushes away, from the sides it streams past. A laser per
view (`Game.lasers`, `set_laser(kind, view)`; `Game.laser` is the current view's, None if none: "NO LASER", no
crosshair); `Commander.lasers` (save key "lasers", old saves load) with `laser` still the front one. The shop
(`equipment.buy(..., mount)`): D on Equip ship picks the view, a new laser refunds only that view's old one.
SHIP CONFIG has a LASER line for each view (none is possible except at the front). While not looking ahead a grey label
shows "REAR VIEW" etc. (no yellow message on a change: build 199). Change it: top in-flight menu `VIEW: FRONT`
(second line; C or right the next view, left back, and the menu stays open: Brian, 2026-11-16), number
keys 1-4 (the keyboard plan's f0-f3: front, rear, left, right), V for the next. Docking computer forces the
front view. Tests: `tests/test_views.py`. Tufty: `DUST_X` (the wider view) isn't used by `view_dust` yet.
**Keyboard, confirmed by Brian on the badge (2026-11-16):** Enter and Space fire the laser (the
firmware makes Enter a CONFIRM button, so it also works menus as C does); Esc is CANCEL, so it leaves
the pause menu. The cursor keys count as the joystick too (`Pad` gives them the `j_` names on the 2026
board), so they pick menu lines, change OPTIONS and the VIEW line, and move tabs and chart cursors.
**The rest of the keys, Elite's scheme (Brian's choice, 2026-11-16; his written plan isn't on the
Pi, so this is the agreed fallback):** `+` / `-` speed in every mode (`=` and `_` too, the same keys
without shift); J holds speed up, so at full speed it is the jump drive under the usual rules; H
hyperspace and Shift+H the galactic hyperdrive (Brian, build 65: the Keyboard Hexpansion never sends
Ctrl, so Elite's Ctrl+H can't work; a badge key log showed it sends Shift down, H down, Shift up, H
up inside one frame, so `Pad` records Shift / Ctrl at key-down as hit("mod+k_H"); Ctrl+H still works
on a keyboard that sends Ctrl; not G). `LOG_KEYS = True` prints every button event to serial.
Esc is Elite's escape pod looking at space (`Game.eject`; on a screen or menu Esc is still back) and
Tab the energy bomb (build 66); Backspace too (build 68), since an unpatched driver drops Tab. C
switches the docking computer on and P off, as Elite (P is the pause menu when it is off; both read
in any view, not while paused). Ctrl+H needs the patched driver; Shift+H works with either. The Keyboard Hexpansion driver (github.com/sodoku/tildagon-keebdexpansion,
on the EEPROM as app.mpy, the same source) sends only keys named in the firmware's KEYBOARD_BUTTONS,
so it drops TAB and LCTRL; `Pad` also matches a button named TAB (`BY_NAME`), and a driver LCTRL
with CTRL as its parent counts as Ctrl.
After the escape pod (crash or Esc) the docking scene flies the ESCAPE POD in, to scale (Brian, build
67: `_fly_in(pod=True)` / `_pick_tunnel(pod)`). The ship you fly is `_ship_name()` (always the Cobra
Mk III until ship types are built): the tunnels, the Repair Shop and the chase view (`Game.ship_name`)
all ask there.
The printable key guides are `tools/make_key_guide.py` (`--platform badge|pi|tufty|picosystem|all`: key_guide.pdf,
key_guide_pi.pdf (two pages), key_guide_tufty.pdf, gitignored; `make_release.py` puts the Pi's and the
Tufty's in their zips as KEY_GUIDE.pdf): change them when a key changes. The number row is f0-f9:
in flight 1-4 the views, 5 galactic chart, 6 local chart, 7 the target's (or here's) system data, 8
Market Prices, 9 Commander Status, 0 Inventory. Docked (`DOCK_KEYS`, build 69): 1 launch, 2 / 8 market, 3
market on the first good in the hold (Elite's Sell Cargo), 4 equip ship, 5 galactic chart, 6 local
chart, 7 system data, 9 status, 0 Inventory (a tab since build 70, drawn by `screens.draw_inventory`), and the two screens
Elite lacks on the keys after 0 (Brian): - (or _) Shipyard (was the Repair Shop), = (or +) Options. The joystick goes
round the tabs in `docked.TABS` (Brian, builds 77-80): Status, Inventory, Market, Equip ship,
Shipyard, Hangar, Galactic chart, Local chart, System data. The Repair Shop is the Shipyard's
sub-screen (D on its first page, your own ship; C there and on every page is that ship's
stats, where C buys and D trades in; `-` opens the Shipyard). Options is not a tab: C on Status opens it over
Status (`Docked.in_options`, `name()` gives "OPTIONS"), F goes back; A launches. Only the current
firmware matters (Brian, 2026-11-18: both badges run it). C on Inventory sells the whole hold (`Docked.sell_all`). Off the flight (docked, the title and its pages; not in flight, pause menu included) and not
while typing, the keyboard's A-F are the badge's buttons A-F (`Pad.as_buttons`, set each frame;
Brian 2026-11-19: "the same everywhere", badge and Pi). Build 93's B buys / S sells were dropped.
The Repair Shop is always there (build 81: its DEBUG switch removed). Tests: `tests/test_keys.py`.
**In-flight screens don't pause (Brian, build 62: "as Elite"; checked against the disc source).**
Status, Inventory, Market Prices, both charts and system data are `SCREENS`: `fsub` names one while
`paused` is False, and it is drawn instead of the space view (`_draw_screen`; the three new ones in
`screens.py`, imported on first use). The menu's STATUS / LOCAL CHART / HYPERSPACE lines open them
too, and resume. `_screen_keys` (flying, on a screen or in the menu) opens, switches and closes them:
the open screen's own key closes it, 1-4 fly on looking that way; each only when `_fitems_top()` has
its line (nothing in combat practice or during a countdown). On a screen, as Elite: the joystick,
buttons, cursor keys, Enter and Esc work the screen (C or F back); only the primary flight controls
fly (W/A/S/D or tilt, speed keys, Space / F fire); the secondary keys (M, T, U, E as ECM, J, V, the
energy bomb) do nothing (Elite's DK2 only reads them in a space view); lasers fire, heat and cost
energy but can't hit, and missile lock stops (`Game.looking` False: Elite skips laser and missile
locking off a space view, MA15). Market Prices works out the system's market on first use and keeps
it with the commander, so docking shows the same prices; nothing can be bought or sold in flight. A
jump closes any screen. On the in-flight charts C only selects (Brian, build 64): the system becomes
the target (C on where you are clears it) and the chart stays, its distance line saying "TARGET";
H or the menu's HYPERSPACE line jumps, as Elite. `Game.condition()` is Elite's GREEN / YELLOW / RED for Status. The fire lock
(the C that chose something isn't a shot) applies to C / Enter only, so Space held through closing
a screen keeps firing.
**Combat practice's page (build 72, Brian):** COMBAT PRACTICE opens `mode == "practice"` first: LEVEL
(`AceCommander.p_level`, options.json "practice_level") and HARDCORE (build 73: its own,
`p_hardcore`, "practice_hardcore", apart from the commander's; also OPTIONS > GAME, where PRACTICE LEVEL
changes a practice flight at once and PRACTICE HARDCORE is faded in any flight, build 202); up / down picks the line, left / right changes it, C flies, F
back. Practice flies with an ECM (build 73; automatic, or by hand in Hardcore). A part-way practice fight carries on only
if level and HARDCORE are unchanged. SPEED TEST left the title screen (Brian: keep it, hidden) for
DEBUG > DISPLAY (off flight only; F returns to that page).
Not built yet: a HARDCORE marker on the HUD.

## Licensing

`ship_data.py` and `game_data.py` are derived from Elite (c) Acornsoft 1984, via
`github.com/markmoxon/elite-source-code-bbc-micro-disc`, which has no licence. They are
gitignored and must not be committed, published or put in the badge app store. Brian
generated it from his own clone. The converter that reads it is fine to publish.

The GitHub repo (`Corteil/ace_commander`, called `elite_demo` until 2026-11-13)
is **public** as of 2026-11-13, so check every commit
for Elite-derived data before pushing. Describe the project as a fan-made game inspired by
Elite, written from scratch, not as a port: no original code is used. The README's
"Credits and original material" section has the wording; Brian read it and agreed to merging it on 2026-11-13.

## Pitfalls for an agent working here

- On the Pi the badge sometimes drops off USB for a moment during an mpremote copy
  (`Input/output error`, then `no device found`); it comes back as the same port. Copy
  again and check every file's checksum before resetting.
- After writing files into this folder from a cloud session, **verify by checksum**. Once, a
  write reported success but delivered a stale cached copy of the same staging path. Staging
  each build under a fresh path avoided it.
- Git on Brian's PC through the file bridge cannot delete its own lock and temp files unless
  Brian grants delete permission, so a commit made there leaves `.git/*.lock` and `tmp_obj_*`
  behind. From a cloud session or the Pi, Claude commits, pushes and opens pull requests
  itself (on a branch; `gh` there has no GraphQL, so use `gh api repos/...`).
- Say plainly what was tested only on a PC. Several early builds would have crashed on the
  badge (missing `super().__init__()`) while passing every PC test.
