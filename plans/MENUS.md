# Plan: one OPTIONS menu, on every device

Status: **built in build 202 (2026-12-03)**; agreed with Brian the same day (section 5). Brian asked: "I should be able to
change all settings for the game in a single menu, including switching between the different modes.
Plan and map out each menu for all versions before any code is changed."

Read against the branch `claude/ace-commander-menu-design-e5z4r0` (from main after build 200). Section 5
lists Brian's decisions; the plan is agreed.

---

## 1. The menus today

### 1.1 Where the settings are now

Settings are spread over **nine places**. Some can only be reached from one of them.

| Setting | Title > OPTIONS | Docked Options (C on Status, `=`) | In-flight SETTINGS | Elsewhere |
|---|---|---|---|---|
| STEER (TILT / JOYSTICK) | yes | yes | yes | |
| CONTROLS (flips) / PITCH | yes | yes | yes | |
| TILT SETUP (6 lines + test) | yes | yes | **no** | its own page |
| SAVE COMMANDER (Hardcore) | | docked only | | |
| NAME (commander) | with a commander | yes | **no** | NEW COMMANDER page |
| DOCKING (MANUAL / ASSISTED / AUTOMATIC) | with a commander | yes | career only | |
| CONSTRICTOR (2 MIN / ORIGINAL) | with a commander | yes | career only | |
| LEDS | badge | badge | badge | |
| SOUND / VOLUME / SOUND PORT / TEST SOUND | with sound | with sound | with sound | |
| NAMES (multiplayer labels) | with a radio | with a radio | with a radio | |
| TEXT ENTRY (PICKER / BADGE) | badge | badge | badge | |
| DATA (OWN / ELITE) | with the Elite files | yes | **no** | |
| LEVEL (career) | | | | NEW COMMANDER page, then **only DEBUG > COMMANDER** (build 74) |
| HARDCORE (career) | | | | NEW COMMANDER page, then **only DEBUG > COMMANDER** (build 74) |
| PRACTICE LEVEL / HARDCORE | | | practice flight's Settings has none | **only** the COMBAT PRACTICE page |
| VIEW (front / rear / left / right) | | | top of the pause menu | keys 1-4, V |
| PLAYER: NAME, SHIP colour, LASER colour | | | | **only** MULTIPLAYER > lobby > PLAYER |
| FRAME TIME | | | | **only** DEBUG > DISPLAY |
| GAMEPAD (Tufty: Pad on / off) | | | | **only** DEBUG > DISPLAY |
| Pi LAYOUT (BADGE / ELITE) | | | | **only** the F10 key, or `--layout` |
| Pi FULL SCREEN | | | | **only** F11, or `--full` / `--window` |
| Pi HD drawing (thin anti-aliased lines, fine dots; build 192) | | | | **only** `--hd` at start |
| CardputerZero sound, tilt, pad type | | | | command-line flags only |

### 1.2 The menus as they are, one tree

```
TITLE SCREEN                      (left/right or up/down pick, C chooses, F leaves)
├─ CONTINUE                       (with a commander)
├─ NEW COMMANDER  ── page: NAME / LEVEL / HARDCORE, C starts
├─ COMBAT PRACTICE ── page: LEVEL / HARDCORE, C flies
├─ MULTIPLAYER    (with a radio)
│   ├─ lobby: HOST A GAME / JOIN <name>… / PLAYER: <name> / link lines (Pi) / NETWORK INFO
│   │   ├─ PLAYER ── NAME / SHIP / LASER / DONE
│   │   ├─ HOSTING ── MODE / SIDES / PICK / TEAM / PIRATES / DEFENDERS / STATION /
│   │   │             TIME / WAVES / LIVES / ROUNDS / PARTY
│   │   └─ NETWORK INFO
│   └─ JOINING ── YOU: <team>
├─ SHIP VIEWER
├─ OPTIONS ── the settings list (above) + TILT SETUP page + DEBUG pages
└─ QUIT                           (Pi and CardputerZero only)

DOCKED (tabs)  STATUS ─ C ─▶ OPTIONS (the same list as the title's, plus SAVE COMMANDER)
               INVENTORY, MARKET, EQUIP SHIP, SHIPYARD (> REPAIR SHOP), HANGAR,
               GALACTIC CHART, LOCAL CHART, SYSTEM DATA;  A launches

IN FLIGHT  A ─▶ pause menu
           RESUME / VIEW: <view> / HYPERSPACE / LOCAL CHART / DOCKING COMPUTER /
           GALACTIC JUMP / STATUS / SETTINGS / RETURN TO LOBBY / QUIT TO TITLE / DEBUG
           └─ SETTINGS ── the list, less TILT SETUP, NAME and DATA
           └─ DEBUG ── SHIP (+ SHIP CONFIG) / SPAWN / TRAVEL / COMMANDER / DISPLAY
```

### 1.3 What is wrong with it

1. **The same list has two names**: OPTIONS (title, docked) and SETTINGS (in flight).
2. **Lines appear and disappear with where you are**, so a setting can't be found from memory:
   TILT SETUP, NAME and DATA are missing in flight; DOCKING and CONSTRICTOR need a commander.
3. **Real settings are hidden in DEBUG** (FRAME TIME, GAMEPAD) or on other pages (practice LEVEL
   and HARDCORE, the multiplayer PLAYER page), and **some are keys only** (the Pi's F10 / F11).
4. **No way to change mode from a menu** except going back to the title screen. Career LEVEL and
   HARDCORE can't be changed at all without DEBUG (Brian's rule, build 74).
5. The list is flat and long: with a commander and sound on the badge it is 13 lines; the round
   screen shows 8.

---

## 2. The proposal: one OPTIONS menu

- **One name, OPTIONS** (Brian, Q7), one tree, reached the same way from everywhere:
  - title screen: the OPTIONS line, as now;
  - docked: C on Status and `=`, as now;
  - in flight: the pause menu keeps **the game's own lines** (RESUME, VIEW, HYPERSPACE, LOCAL
    CHART, DOCKING COMPUTER, GALACTIC JUMP, STATUS, RETURN TO LOBBY, QUIT TO TITLE) and one
    **OPTIONS** sub-menu (the SETTINGS line renamed), which opens the same menu (multiplayer too:
    the game carries on behind it, as now). DEBUG moves into OPTIONS like everywhere else.
- **The game mode is chosen only on the title screen, as now** (Brian, Q1): CONTINUE, NEW
  COMMANDER, COMBAT PRACTICE, MULTIPLAYER, SHIP VIEWER stay there. OPTIONS has no mode switch.
- **Career HARDCORE can't change during a game; only DEBUG can bypass it** (Brian, Q1). It is shown
  greyed in OPTIONS ("HARDCORE: ON  (fixed)"), and DEBUG > COMMANDER > HARDCORE stays as it is.
- **Career LEVEL is chosen only when a new commander is made** (Brian): greyed in OPTIONS
  ("LEVEL: NORMAL  (fixed)"). Practice's level doesn't count: it changes at once, anywhere.
- **VIEW stays as it is** (Brian): on the pause menu and keys 1-4 / V, not in OPTIONS.
- **Sub-pages by subject** (Brian, Q5), at most 7 lines each, so a page fits the round screen
  without scrolling. The top page is a short list of pages; every page has the same lines wherever
  it is opened from.
- **A line that can't change here is shown greyed with why** ("DATA: OWN  (on the title screen)"),
  not hidden. Only a line that **the device lacks** is left out (no LEDs, no tilt sensor, no radio,
  no sound): the menu differs between devices, never between places.
- Saved as now: `options.json` keeps every key it has; the commander's choices stay in the save.
  The Pi's layout and full screen stay in `pi.json`.
- The controls stay: up / down picks, left / right or C changes, C opens a page, F goes back.

### 2.1 The tree (every line any device can show)

```
OPTIONS
├─ GAME ▸
│   ├─ LEVEL: EASY / NORMAL / HARD                 (the commander's: greyed, fixed at NEW COMMANDER)
│   ├─ HARDCORE: ON / OFF                          (the commander's: greyed, fixed; DEBUG changes it)
│   ├─ PRACTICE LEVEL: EASY / NORMAL / HARD        (changeable anywhere; in a practice flight at once)
│   ├─ PRACTICE HARDCORE: ON / OFF                 (changeable off a flight; greyed in one)
│   └─ DATA: OWN / ELITE (RESTART)                 (with the Elite files; title screen only)
├─ COMMANDER ▸                                     (with a commander)
│   ├─ NAME: <name>                                (C types it; in flight too)
│   ├─ DOCKING: MANUAL / ASSISTED / AUTOMATIC      ("MANUAL" fixed in Hardcore)
│   ├─ CONSTRICTOR: 2 MIN / ORIGINAL
│   └─ SAVE COMMANDER                              (Hardcore, docked only)
├─ CONTROLS ▸
│   ├─ STEER: TILT / JOYSTICK                      (tilt sensor)
│   ├─ CONTROLS: NORMAL / UP/DOWN / L/R / BOTH     (tilt sensor; else PITCH: NORMAL / SWAPPED)
│   ├─ TILT SETUP ▸                                (tilt sensor; now in flight too: Q4)
│   ├─ TEXT ENTRY: PICKER / BADGE                  (badge)
│   └─ GAMEPAD: ON / OFF                           (Tufty: moved out of DEBUG, Q3)
├─ SOUND & LIGHTS ▸
│   ├─ SOUND: ON / MUTED                           (sound)
│   ├─ VOLUME: 1-11                                (sound on)
│   ├─ SOUND PORT: 1-6                             (badge I2S, sound on; IN USE: another hexpansion's)
│   ├─ TEST SOUND                                  (plays a tune on that port; changing the port is silent)
│   └─ LEDS: ON / OFF                              (LED ring, real or drawn)
├─ DISPLAY ▸
│   ├─ LAYOUT: BADGE / ELITE                       (Pi: same as F10)
│   ├─ FULL SCREEN: ON / OFF                       (Pi: same as F11)
│   ├─ HD: ON / OFF                                (Pi: thin anti-aliased lines, as --hd)
│   └─ FRAME TIME: ON / OFF                        (moved out of DEBUG, Q3)
├─ MULTIPLAYER ▸                                   (with a radio)
│   ├─ PLAYER ▸  NAME / SHIP / LASER               (the lobby's page, reachable here too)
│   └─ NAMES: SHOWN / HIDDEN
└─ DEBUG ▸                                         (DEBUG_MENU only; groups as now, less
                                                    FRAME TIME and GAMEPAD; the pause menu's
                                                    DEBUG line moves here)
```

### 2.2 What can change where

| Line | Title | Docked | Career flight | Practice flight | Multiplayer flight |
|---|---|---|---|---|---|
| LEVEL (commander's) | grey | grey | grey | grey | grey |
| HARDCORE (commander's) | grey | grey | grey | grey | grey |
| PRACTICE LEVEL | yes | yes | yes | yes: at once | yes |
| PRACTICE HARDCORE | yes | yes | grey | grey | grey |
| DATA | yes | grey "(on the title screen)" | grey | grey | grey |
| COMMANDER page | with a commander | yes | yes | grey "(no commander here)" | grey |
| SAVE COMMANDER | grey | Hardcore | grey | — | — |
| CONTROLS, SOUND & LIGHTS, DISPLAY | yes | yes | yes | yes | yes |
| TILT SETUP | yes | yes | yes (paused) | yes (paused) | no: the game runs on |
| MULTIPLAYER > PLAYER | yes | yes | grey | grey | grey "(in the lobby)" |

### 2.3 The in-flight pause menu (A)

```
PAUSED                               (career)            (practice)        (multiplayer)
├─ RESUME                              yes                 yes               yes
├─ VIEW: FRONT / REAR / LEFT / RIGHT   yes                 yes               yes   (as now)
├─ HYPERSPACE / LOCAL CHART            yes                 —                 —
├─ DOCKING COMPUTER / DOCK COMPUTER OFF  with one          —                 —
├─ GALACTIC JUMP                       with the hyperdrive —                 —
├─ STATUS                              yes                 —                 —
├─ OPTIONS ▸                           yes                 yes               yes   (was SETTINGS)
├─ RETURN TO LOBBY                     —                   —                 yes
└─ QUIT TO TITLE                       yes                 yes               yes
```
F (or A again) in OPTIONS comes back to this menu; F here resumes, as now.

The NEW COMMANDER page still picks LEVEL and HARDCORE, and the COMBAT PRACTICE page still shows
PRACTICE LEVEL and HARDCORE before a practice flight: both read and write the same values as
OPTIONS.

---

## 3. Each version's OPTIONS

What the device decides: `tilt_ok`, `platform.leds`, sound (`_sound_ok`), `platform.sound_port`,
`platform.radio`, `platform.picker_choice`, `platform.gamepad`, the Elite files, and (new) whether the
host offers LAYOUT / FULL SCREEN. A page with no lines on a device is left out.

### 3.1 Tildagon / Spaceagon badge (2026 front board)

```
TITLE: CONTINUE · NEW COMMANDER · COMBAT PRACTICE · MULTIPLAYER · SHIP VIEWER · OPTIONS
OPTIONS
├─ GAME ▸       LEVEL · HARDCORE · PRACTICE LEVEL · PRACTICE HARDCORE · DATA (Elite files only)
├─ COMMANDER ▸  NAME · DOCKING · CONSTRICTOR · SAVE COMMANDER (Hardcore, docked)
├─ CONTROLS ▸   STEER · CONTROLS · TILT SETUP · TEXT ENTRY
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · SOUND PORT · TEST SOUND · LEDS
├─ DISPLAY ▸    FRAME TIME
├─ MULTIPLAYER ▸  PLAYER · NAMES
└─ DEBUG ▸      (debug.txt or the Easter egg)
```
Hints: "C: open / change   F: back". F on the top page goes back to where OPTIONS was opened.

### 3.2 Raspberry Pi (`hosts/pi`, keyboard and game pad; badge or Elite layout)

```
TITLE: as the badge, plus QUIT
OPTIONS
├─ GAME ▸       as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH (no tilt sensor)
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · LEDS (the drawn ring)
├─ DISPLAY ▸    LAYOUT: BADGE / ELITE · FULL SCREEN · HD: ON / OFF · FRAME TIME
├─ MULTIPLAYER ▸  PLAYER · NAMES   (with --duel or --bridge)
└─ DEBUG ▸      (--debug)
```
F10 / F11 keep working and the lines follow them. **HD** (Brian, 2026-12-03) switches the
build 192 drawing (`run.Host.hd`: `ctx.hd`, thin lines at `spectate_view.HD_LINE_K`) on and off
while playing: the host makes its Ctx again, as F10 does for the layout. Kept in `pi.json`
("hd"); `--hd` still turns it on for that run. LAYOUT, FULL SCREEN and HD are the host's, so the
game asks the platform for extra lines (a small hook: `platform.settings()` gives
`(page, label, change)` entries; nothing on the badge).

### 3.3 M5 CardputerZero (`hosts/cardputerzero`, the Pi host on a 320 x 170 LCD)

```
TITLE: as the Pi
OPTIONS
├─ GAME ▸       as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH  (STEER · CONTROLS · TILT SETUP when its tilt is on)
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · LEDS
├─ DISPLAY ▸    FRAME TIME   (always full screen, Elite layout: no LAYOUT / FULL SCREEN; no HD:
│               Brian, 2026-12-03)
├─ MULTIPLAYER ▸  PLAYER · NAMES   (with --duel / --bridge)
└─ DEBUG ▸
```
No HD here (Brian, 2026-12-03): its `Host` is the Pi's (`run_cz.Host(pi_run.Host)`), so the
CardputerZero's platform must leave the Pi's HD line out.
Pages of 7 lines or fewer suit `config.menu_k` (fewer lines further apart): no page scrolls.

### 3.4 Tufty 2350 with the Qw/ST Pad (`hosts/tufty`)

```
TITLE: CONTINUE · NEW COMMANDER · COMBAT PRACTICE · SHIP VIEWER · OPTIONS   (no radio)
OPTIONS
├─ GAME ▸       as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH · GAMEPAD: ON / OFF
├─ SOUND & LIGHTS ▸  SOUND · VOLUME (Qwiic buzzer) · LEDS (border and case lights)
├─ DISPLAY ▸    FRAME TIME
└─ DEBUG ▸
```

### 3.5 Tufty 2350 without the Pad (`config.practice_only`)

Only COMBAT PRACTICE; the title gains **OPTIONS** (Brian, Q6). With only five buttons the OPTIONS here is
**one page**, no sub-pages (it fits):
```
TITLE: COMBAT PRACTICE · OPTIONS
OPTIONS (one page)
  PRACTICE LEVEL · PRACTICE HARDCORE · PITCH · SOUND · VOLUME · LEDS ·
  GAMEPAD: OFF (ON looks for the Pad again)
```
Buttons as the rest of that mode (`controls_tufty.py`): UP / DOWN pick a line, A / C change it
(left / right), B changes it too, A + C together goes back (the badge's F). In flight the pause
menu (UP + DOWN together) gets an OPTIONS line to reach it.

### 3.6 Pimoroni Presto (built, build 267: `hosts/presto/`)

As the Tufty with a Pad, plus touch picking lines one day. Listed so the menu's
data stays device-free: the Presto then only declares what it has.

### 3.7 Spectator / server (Pi `--spectate`)

Not the game's menus (no ship, no settings of the game's): unchanged.

---

## 4. How it would be built

1. **One table of options** in a new `options.py` (no badge imports, so tested on a PC): each
   entry `(page, key, label(app), can(app) -> True / "why", change(app, left))`, made once at
   import (tuples, no per-frame garbage beyond today's label strings). `_settings` and `_change`
   in `ace.py` become lookups of this table; title, docked and flight draw the same page renderer
   (`_draw_list`-style, 7 rows).
2. `options.json` keys unchanged; the NEW COMMANDER and COMBAT PRACTICE pages read the same
   values. Saves stay compatible both ways.
3. PRACTICE LEVEL in a practice flight changes `Game.level` at once (the ships now flying take
   the new level's numbers too), and the part-way fight carries on.
4. TILT SETUP from the pause menu (not multiplayer): `ts_from` returns to the flight's OPTIONS.
5. Pause menu: game lines, then OPTIONS (was SETTINGS); its DEBUG line moves into OPTIONS.
6. `platform.settings()` for host lines (Pi LAYOUT / FULL SCREEN / HD, HD saved in `pi.json`;
   none of them on the CardputerZero); Tufty GAMEPAD and FRAME TIME
   leave DEBUG > DISPLAY (SPEED TEST stays there).
7. Tufty without the Pad: OPTIONS on its title, one flat page.
8. (Was: the rename; now step 5.)
9. Tests: a new `tests/test_options.py` (every line on every device stand-in, greyed reasons,
   saving, HARDCORE never changeable outside DEBUG), and update `test_keys.py`, `test_hardcore.py`,
   the hosts' tests and `tests/render.py` shots of each page. Key guides
   (`tools/make_key_guide.py`) where SETTINGS appears.
10. Compile with the badge's mpy-cross; measure the heap at start-up on the badge (the table adds
    a little); say plainly what was only tested on a PC.

Rough size: one new module (~250 lines), `ace.py` loses about as much as it gains; one build.

---

## 5. Brian's decisions (2026-12-03)

- **Q1** Mode: chosen only on the title screen, as now. HARDCORE can't change during a game; only
  DEBUG can bypass it.
- **Q2** PRACTICE LEVEL can be changed (in a practice flight too); PRACTICE HARDCORE can't during a
  flight.
- **Q3** FRAME TIME and GAMEPAD move out of DEBUG into OPTIONS: yes.
- **Q4** TILT SETUP in flight: yes.
- **Q5** Sub-pages.
- **Q6** The Tufty without the Pad gets OPTIONS: yes.
- **Q7** The name is **OPTIONS** (in flight too).
- **Q8 (corrected)** VIEW stays as it is: on the pause menu, not in OPTIONS.
- **Career LEVEL** is chosen only when a new commander is made; practice doesn't count.
- **PRACTICE LEVEL** changed in a practice flight takes effect **at once**.
- **The pause menu** has the game's lines and an OPTIONS sub-menu.
- **The Pi** gets an option to switch HD drawing on and off (DISPLAY > HD).

- **HD on the CardputerZero**: no (Brian, corrected 2026-12-03); HD is the Pi's only.
- **DEBUG > COMMANDER > LEVEL** (the cheat) is kept, as HARDCORE's is: OK.

Nothing is open: the plan is agreed and ready to build.
