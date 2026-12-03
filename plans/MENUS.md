# Plan: one SETTINGS menu, on every device

Status: **plan only, 2026-12-03.** Nothing in the code has changed. Brian asked: "I should be able to
change all settings for the game in a single menu, including switching between the different modes.
Plan and map out each menu for all versions before any code is changed."

Read against the branch `claude/ace-commander-menu-design-e5z4r0` (from main after build 200). The
questions at the end need Brian's answers before building.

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
| SOUND / VOLUME / SOUND PORT | with sound | with sound | with sound | |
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

1. **The same list has three names**: OPTIONS (title, docked) and SETTINGS (in flight).
2. **Lines appear and disappear with where you are**, so a setting can't be found from memory:
   TILT SETUP, NAME and DATA are missing in flight; DOCKING and CONSTRICTOR need a commander.
3. **Real settings are hidden in DEBUG** (FRAME TIME, GAMEPAD) or on other pages (practice LEVEL
   and HARDCORE, the multiplayer PLAYER page), and **some are keys only** (the Pi's F10 / F11).
4. **No way to change mode from a menu** except going back to the title screen. Career LEVEL and
   HARDCORE can't be changed at all without DEBUG (Brian's rule, build 74).
5. The list is flat and long: with a commander and sound on the badge it is 13 lines; the round
   screen shows 8.

---

## 2. The proposal: one SETTINGS menu

- **One name, SETTINGS**, one tree, reached the same way from everywhere:
  - title screen: the OPTIONS line becomes **SETTINGS**;
  - docked: C on Status and `=` as now;
  - in flight: SETTINGS on the pause menu as now (and multiplayer: the pause menu's SETTINGS).
- **Sub-pages by subject**, at most 7 lines each, so a page fits the round screen without
  scrolling. The top page is a short list of pages; every page has the same lines wherever it is
  opened from.
- **A line that can't change here is shown greyed with why** ("DATA: OWN  (on the title screen)",
  "LEVEL: NORMAL  (locked)"), not hidden. Only a line that **the device lacks** is left out (no
  LEDs, no tilt sensor, no radio, no sound): the menu differs between devices, never between
  places.
- Saved as now: `options.json` keeps every key it has; the commander's choices stay in the save.
  The Pi's layout and full screen stay in `pi.json`.
- The controls stay: up / down picks, left / right or C changes, C opens a page, F goes back.

### 2.1 The tree (every line any device can show)

```
SETTINGS
├─ GAME MODE ▸
│   ├─ PLAY: CAREER / COMBAT PRACTICE / MULTIPLAYER / SHIP VIEWER   (C switches: see 2.3)
│   ├─ CAREER LEVEL: EASY / NORMAL / HARD          (locked after NEW COMMANDER?  Q1)
│   ├─ CAREER HARDCORE: ON / OFF                   (locked after NEW COMMANDER?  Q1)
│   ├─ PRACTICE LEVEL: EASY / NORMAL / HARD        (moved from the practice page; page kept)
│   ├─ PRACTICE HARDCORE: ON / OFF
│   ├─ DATA: OWN / ELITE (RESTART)                 (with the Elite files; off-flight only)
│   └─ NEW COMMANDER ▸                             (the existing page)
├─ COMMANDER ▸                                     (with a commander)
│   ├─ NAME: <name>                                (C types it)
│   ├─ DOCKING: MANUAL / ASSISTED / AUTOMATIC      ("MANUAL" fixed in Hardcore)
│   ├─ CONSTRICTOR: 2 MIN / ORIGINAL
│   └─ SAVE COMMANDER                              (Hardcore, docked only)
├─ CONTROLS ▸
│   ├─ STEER: TILT / JOYSTICK                      (tilt sensor)
│   ├─ CONTROLS: NORMAL / UP/DOWN / L/R / BOTH     (tilt sensor; else PITCH: NORMAL / SWAPPED)
│   ├─ TILT SETUP ▸                                (tilt sensor; the existing page, now in flight too: Q4)
│   ├─ TEXT ENTRY: PICKER / BADGE                  (badge)
│   └─ GAMEPAD: ON / OFF                           (Tufty with a Pad: moved out of DEBUG)
├─ SOUND & LIGHTS ▸
│   ├─ SOUND: ON / MUTED                           (sound)
│   ├─ VOLUME: 1-11                                (sound on)
│   ├─ SOUND PORT: 1-6                             (badge I2S, sound on)
│   └─ LEDS: ON / OFF                              (LED ring, real or drawn)
├─ DISPLAY ▸
│   ├─ LAYOUT: BADGE / ELITE                       (Pi: same as F10)
│   ├─ FULL SCREEN: ON / OFF                       (Pi: same as F11)
│   └─ FRAME TIME: ON / OFF                        (moved out of DEBUG: Q3)
├─ MULTIPLAYER ▸                                   (with a radio)
│   ├─ PLAYER ▸  NAME / SHIP / LASER               (the lobby's page, reachable here too)
│   └─ NAMES: SHOWN / HIDDEN
└─ DEBUG ▸                                         (DEBUG_MENU only; unchanged groups)
```

### 2.2 What can change where

| Line | Title | Docked | In flight (career) | Practice flight | Multiplayer flight |
|---|---|---|---|---|---|
| PLAY (switch mode) | yes | yes (confirm) | yes (confirm, flight ends as QUIT TO TITLE does) | yes (confirm) | RETURN TO LOBBY / leave (confirm) |
| CAREER LEVEL / HARDCORE | Q1 | Q1 | Q1 | grey | grey |
| PRACTICE LEVEL / HARDCORE | yes | yes | grey | yes: the next fight (Q2) | grey |
| DATA | yes | grey "(on the title screen)" | grey | grey | grey |
| NEW COMMANDER | yes | confirm | grey | grey | grey |
| COMMANDER page | with a commander | yes | yes (NAME too) | grey "(no commander here)" | grey |
| SAVE COMMANDER | grey | Hardcore | grey | — | — |
| CONTROLS, SOUND & LIGHTS, DISPLAY | yes | yes | yes | yes | yes |
| TILT SETUP | yes | yes | Q4 | Q4 | no (the game runs on) |
| MULTIPLAYER > PLAYER | yes | yes | grey | grey | grey (sent at the next lobby) |
| VIEW | — stays on the pause menu (it is flying, not a setting) — | | | | |

The game never pauses in multiplayer, so in a multiplayer flight SETTINGS works as it does now
(the game carries on behind it).

### 2.3 Switching mode from SETTINGS

`PLAY: <mode>` shows the mode you are in; left / right picks another, C switches:
- **CAREER**: as CONTINUE (docked, or a part-way flight carries on); with no commander it opens
  NEW COMMANDER.
- **COMBAT PRACTICE**: flies at once with PRACTICE LEVEL and HARDCORE (the practice page is
  skipped since both are on GAME MODE; the title's COMBAT PRACTICE line still shows the page).
- **MULTIPLAYER**: into the lobby (radio only).
- **SHIP VIEWER**: the viewer; F comes back to SETTINGS.
- From a flight it asks first: "LEAVE THIS FLIGHT? C: YES  F: NO" (career: as QUIT TO TITLE, which
  keeps the part-way flight for CONTINUE; Hardcore: unsaved progress since docking is lost, said on
  the question).

---

## 3. Each version's SETTINGS

What the device decides: `tilt_ok`, `platform.leds`, sound (`_sound_ok`), `platform.sound_port`,
`platform.radio`, `platform.picker_choice`, `platform.gamepad`, the Elite files, and (new) whether the
host offers LAYOUT / FULL SCREEN. Lines below are those shown; (g) greyed in some places.

### 3.1 Tildagon / Spaceagon badge (2026 front board)

```
SETTINGS
├─ GAME MODE ▸  PLAY · CAREER LEVEL · CAREER HARDCORE · PRACTICE LEVEL · PRACTICE HARDCORE ·
│               DATA (Elite files only) · NEW COMMANDER
├─ COMMANDER ▸  NAME · DOCKING · CONSTRICTOR · SAVE COMMANDER (Hardcore, docked)
├─ CONTROLS ▸   STEER · CONTROLS · TILT SETUP · TEXT ENTRY
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · SOUND PORT · LEDS
├─ DISPLAY ▸    FRAME TIME
├─ MULTIPLAYER ▸  PLAYER · NAMES
└─ DEBUG ▸      (debug.txt or the Easter egg)
```
Hints: "C: open / change   F: back". F on the top page goes back to where SETTINGS was opened.
With only FRAME TIME on DISPLAY (Q3 no: none), DISPLAY is left out on the badge.

### 3.2 Raspberry Pi (`hosts/pi`, keyboard and game pad; badge or Elite layout)

```
SETTINGS
├─ GAME MODE ▸  as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH (no tilt sensor)
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · LEDS (the drawn ring)
├─ DISPLAY ▸    LAYOUT: BADGE / ELITE · FULL SCREEN · FRAME TIME
├─ MULTIPLAYER ▸  PLAYER · NAMES   (with --duel or --bridge)
└─ DEBUG ▸      (--debug)
```
F10 / F11 keep working and the lines follow them. The title's QUIT stays. LAYOUT and FULL SCREEN
are the host's, so the game asks the platform for extra lines (a small hook: `platform.settings()`
gives `(label, change)` pairs; nothing on the badge).

### 3.3 M5 CardputerZero (`hosts/cardputerzero`, the Pi host on a 320 x 170 LCD)

```
SETTINGS
├─ GAME MODE ▸  as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH  (STEER · CONTROLS · TILT SETUP if its tilt is on: --no-tilt)
├─ SOUND & LIGHTS ▸  SOUND · VOLUME · LEDS
├─ DISPLAY ▸    FRAME TIME   (always full screen, Elite layout: no LAYOUT / FULL SCREEN)
├─ MULTIPLAYER ▸  PLAYER · NAMES   (with --duel / --bridge)
└─ DEBUG ▸
```
Pages of 7 lines or fewer suit `config.menu_k` (fewer lines further apart): no page should need
to scroll here.

### 3.4 Tufty 2350 with the Qw/ST Pad (`hosts/tufty`)

```
SETTINGS
├─ GAME MODE ▸  as the badge
├─ COMMANDER ▸  as the badge
├─ CONTROLS ▸   PITCH · GAMEPAD: ON / OFF   (from DEBUG > DISPLAY)
├─ SOUND & LIGHTS ▸  SOUND · VOLUME (Qwiic buzzer) · LEDS (border and case lights)
├─ DISPLAY ▸    FRAME TIME
└─ DEBUG ▸
```
No radio, so no MULTIPLAYER page and PLAY offers no MULTIPLAYER.

### 3.5 Tufty 2350 without the Pad (`config.practice_only`)

Four buttons, only COMBAT PRACTICE. The title stays one line, plus SETTINGS (new: today there is no
Options at all here), cut down:
```
SETTINGS
├─ PRACTICE LEVEL · PRACTICE HARDCORE
├─ SOUND · VOLUME · LEDS
├─ PITCH
└─ GAMEPAD: OFF (turning it on asks for the Pad)
```
One flat page (it fits): B is back, A / C / UP / DOWN pick and change. Q6.

### 3.6 Pimoroni Presto (planned, `hosts/presto/PLAN.md`, nothing built)

As the Tufty with a Pad, plus touch picking lines when the host is built. Listed so the menu's
data stays device-free: the Presto then only declares what it has.

### 3.7 Spectator / server (Pi `--spectate`)

Not the game's menus (no ship, no settings of the game's): unchanged.

---

## 4. How it would be built (after Brian agrees)

1. **One table of settings** in a new `settings.py` (no badge imports, so tested on a PC): each
   entry `(page, key, label(app), can(app) -> True / False / "why", change(app, left))`, made once
   at import (tuples, no per-frame garbage beyond today's label strings). `_settings` and `_change`
   in `ace.py` become a lookup of this table; the three callers (title, docked, flight) draw one
   page renderer (`_draw_list`-style, 7 rows).
2. `options.json` keys unchanged; the practice page and the NEW COMMANDER page read the same
   values. Saves stay compatible both ways.
3. `platform.settings()` for host lines (Pi LAYOUT / FULL SCREEN; Tufty GAMEPAD moves here).
4. Mode switch (`PLAY`) through the existing `_choose()` / `_to_title()` paths, with the
   confirmation page.
5. Move FRAME TIME and GAMEPAD out of DEBUG (if Q3 yes); keep the DEBUG groups otherwise as they are.
6. Tests: a new `tests/test_settings.py` (every line on every device stand-in, greyed reasons,
   saving), and update `test_keys.py`, the hosts' tests and `tests/render.py` shots of each page.
   Key guides (`tools/make_key_guide.py`) where the word OPTIONS appears.
7. Compile with the badge's mpy-cross; measure heap at start-up on the badge (the table adds a
   little), say plainly what was only tested on a PC.

Rough size: one new module (~250 lines), `ace.py` loses about as much as it gains; one build.

---

## 5. Questions for Brian

- **Q1.** Career LEVEL and HARDCORE are fixed after NEW COMMANDER (your rule, build 74). In SETTINGS
  should they (a) stay **locked and greyed** (DEBUG still changes them), (b) be changeable only
  **while docked**, or (c) be changeable anywhere?
- **Q2.** Changing PRACTICE LEVEL / HARDCORE during a practice flight: (a) grey there, or (b) take
  effect from the next fight (today a changed level starts a fresh practice fight)?
- **Q3.** Move FRAME TIME (all) and GAMEPAD (Tufty) out of DEBUG into SETTINGS?
- **Q4.** TILT SETUP in flight: allow it (the game pauses, it is a career / practice pause menu)
  or keep it off-flight as now?
- **Q5.** Sub-pages (as above) or one long flat list with headings that scrolls? Sub-pages fit the
  round screen; a flat list is one press less to reach a line.
- **Q6.** The Tufty without the Pad: add a SETTINGS line to its title screen?
- **Q7.** Keep the name OPTIONS on the title screen and docked, or rename it to
  SETTINGS everywhere as proposed?
- **Q8.** Should VIEW also be in SETTINGS, or stay only on the pause menu (proposed: stay)?
