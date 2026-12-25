# Ace Commander

A wireframe space trading and combat game for the EMF Camp Tildagon / Spaceagon badge.
Fly between the stars, trade, fight pirates and bounty hunters, dock at space stations, and
take on two missions for the Commonwealth Navy across eight galaxies. Plain MicroPython: no
C and no custom firmware.

It is a fan-made game inspired by BBC Micro Elite (1984), written from scratch, with its own
ships, galaxy, market and words. It is not official, licensed or endorsed. See
[Credits](#credits-and-original-material).

## Install

From the badge's **App store**: Games > Ace Commander.

By hand: copy the files below to `/apps/ace_commander/` on the badge (for example with
`mpremote fs cp`), then restart it:

```
__init__.py app.py ace.py bench.py briefing.py chart.py cockpit.py commander.py content.py
describe.py docked.py equipment.py find.py galaxy.py game.py letters.py market.py missions.py
original_data.py original_ships.py rules.py screens.py ships.py title.py viewer.py
tildagon.toml metadata.json
```

The game shows a loading screen for a few seconds while it starts.

## The title screen

A ship tumbles under the name. Joystick left / right picks, C chooses, F leaves the app.

- **New commander** / **Continue**: the game. A new commander has a NAME (the badge's own
  name is suggested, or Elite's Jameson if it has none: with a keyboard `Tab` fills it in),
  a level (EASY, NORMAL or HARD: it sets how many kills each rank takes, how many enemies
  attack at once, and how many hits they take) and HARDCORE (ON: the E.C.M. fires only on
  its key, missiles must be armed, docking by hand). Level and HARDCORE stay as chosen for
  that commander; the name can be changed in Options. Your
  commander is saved each time you dock, and only then. Being destroyed takes you back to
  your last save, unless you have an escape pod.
- **Combat practice**: endless waves of ships, with nothing kept. When a wave is cleared
  its pirates still about leave, and the next wave comes after a 5 second countdown. Pick the level
  (EASY, NORMAL, HARD) and HARDCORE on its page before you fly; practice's HARDCORE is
  its own, apart from your commander's. The practice ship has an E.C.M.
- **Multiplayer**: up to eight badges play over the badge's own radio (ESP-NOW: no Wi-Fi
  network needed; tested to 10 m through a door). Everyone on the MULTIPLAYER page is listed
  with their commander's name and ship colour. One player picks **HOST A GAME** and a mode
  (left / right), up to three others **JOIN** the host's name, and the host presses C to
  launch everyone. In team modes the host sets SIDES (ANY, or the team sizes: 1 v 1, 1 v 2,
  2 v 1, 2 v 2, 1 v 3 or 3 v 1, which also caps how many can join) and PICK: CHOOSE (each
  player picks a team with left / right, the host on its YOU line; up / down picks the line;
  anyone who hasn't picked, or whose team is full, joins the one with more room) or RANDOM
  (the teams are drawn when the host starts). The hosting page scrolls when it has more
  lines than fit. Lasers, missiles and ramming do damage; the E.C.M. fires only by hand (**B**,
  instead of the energy bomb; **R** on a keyboard). Multiplayer always flies standard rules
  apart from that: practice's HARDCORE doesn't apply, so missiles lock by themselves.
  **B** in the lobby (or its NETWORK INFO line) shows how this badge is talking to the others:
  the link, its Wi-Fi channel, network and IP, its id and who is heard. ESP-NOW only reaches
  radios on the same channel: a badge on a Wi-Fi network is on that network's channel, one off
  it on channel 1, and NETWORK INFO's C leaves the network. Every player needs the same
  version: one on another shows as **UPDATE REQUIRED** in the lobby. In a game, the pause
  menu's **RETURN TO LOBBY** leaves it for the lobby. The modes:
  - **DUEL**: two players, 8000 apart and facing. Destroyed: C starts the next round, both
    back at their ends with full shields, missiles and E.C.M.; the score is kept.
  - **FREE FOR ALL**: everyone against everyone; the first to the host's KILLS TO WIN
    (3 to 50, 10 to start with) wins.
  - **TEAMS**: red against blue; no friendly fire; 10 team kills wins.
  - **CAPTURE FLAG**: red and blue teams, each with a ring in its colour. Fly through the
    other team's ring to take its flag (the ring goes grey and your name shows *FLAG*), then
    back through your own ring to score. A carrier destroyed drops the flag: it goes home.
    3 captures wins. The compass points at the ring to fly to.
  - **CONVOY CO-OP**: 1 to 8 players guard a big freighter on its way to a station
    (2½ minutes) from waves of pirates; it must arrive. The compass points at the convoy.
    The host picks the pirates' skill (PIRATES: EASY, NORMAL or HARD).
  - **CONVOY RAID**: red guards the convoy, blue raids it, player against player. The host
    picks PIRATES OFF, or their skill (a few pirates on blue's side, only while blue has
    fewer players).
    So the defenders aren't overwhelmed, they come back after 3 seconds, and for each raider
    more than there are defenders the convoy is tougher and the raiders wait 2 seconds longer.
  - **STATION CO-OP**: 1 to 8 players defend a space station at the middle of the arena
    from pirates coming from every side. Its shield takes hits first; pirates that mean to
    dock attack it until the shield is down, then fly in. Left alone for a few seconds the
    shield recharges, and they go back to attacking. The game is lost if the station is
    destroyed or more than 3 pirates dock; held for the time, it is won.
    The host picks the station (the game's Drum or Halo, and Elite's Coriolis or Dodo when
    Elite's data is loaded), the time (2, 3 or 5 minutes), steady or growing waves, the
    pirates' skill and LIVES. A destroyed defender waits 10 seconds (the time penalty), then
    launches from the station through its launch tunnel. With LIVES set to 1, 2, 3 or 5, a
    player destroyed that many times is out until the next match: every defender out loses
    the station (in the raid, every raider out holds it).
  - **STATION RAID**: red defends the station, blue raids it, with the same choices and the
    same help for outnumbered defenders as the convoy raid. With the station's shield down a
    raider can dock: fly slowly (half speed or less) into the slot. It counts with the
    pirates that dock, and the raider starts again from its own side.
  In both raids the host picks the defenders' colour (DEFENDERS: RED or BLUE); the raiders
  are the other.
  Except in a duel, a destroyed ship comes back after 5 seconds at its team's start (behind
  its own ring in Capture Flag); a won match shows the result for 10 seconds, then the next
  starts. The host leaving ends the game; a guest leaving drops out of it.
- **Ship viewer**: every ship in the game, turning, and the convoy's freighter.
- **Options**: every setting in one menu, the same from the title screen, docked and the
  in-flight menu, in pages: **Game** (combat practice's level and Hardcore; your commander's
  level and Hardcore are shown but fixed once the commander is made), **Commander** (name,
  docking style, how soon mission 1's target turns up), **Controls** (joystick or tilt,
  CONTROLS to flip the flight controls, tilt setup), **Sound & lights**, **Display** (the
  frame time; on a Raspberry Pi also the layout, full screen and HD drawing) and
  **Multiplayer** (your player's name and colours). A line that can't change where you are
  is shown dimmed, with the reason. Joystick up / down picks, C or left / right changes,
  C opens a page, F goes back.

## Flying

| Input | Action |
|---|---|
| Joystick | pitch and roll |
| C, or press the joystick (hold) | lasers (pulse and mining fire shots; beam and military a steady beam) |
| D | fire a missile at the boxed target (it locks after two seconds in the sights, in range) |
| B | energy bomb, if fitted |
| F / E | speed up / slow down |
| A | the in-flight menu, which pauses the game |

The in-flight menu: **Hyperspace** (to your target, or open the local chart to pick one),
**Local chart**, **Status**, **Options** and **Quit to title**, plus **Docking computer**
or **Galactic jump** when you have them. Joystick up / down picks, C chooses, F goes back,
A resumes. **Status** and the charts don't pause: as in Elite they replace the view of space
while the game runs on, so you can still be shot. The joystick and buttons work the screen,
and C or F goes back to space. On a chart C makes the system your target; jump with
**Hyperspace** (or `H`).

With tilt steering, tilting the badge steers and the joystick still works; a tap on D
re-zeroes the tilt and holding it fires a missile. A USB keyboard works too: `W` / `S` and
`A` / `D` (or the arrows) steer, `E` / `Q` or `+` / `-` speed up / down, `F` or space
lasers, `M` missile, `P` the menu. The number row is Elite's f0-f9: `1`-`4` front, rear,
left and right views, `5` galactic chart, `6` local chart, `7` system data, `8` market
prices, `9` status, `0` inventory (press it again to go back to space; docked, the same keys
pick the screen: `1` launches, `3` opens the market on what you carry, `0` the inventory, `-` the
Shipyard and `=` Options). `H` hyperspace, `Shift`+`H` galactic jump, `J` jump drive, `Esc` the escape pod (in flight;
back on menus), `Tab` or `Backspace` the energy bomb, `C` / `P` the docking computer on / off
(`P` is the menu otherwise). Docked and on the title screen the keyboard's `A`-`F` are the
badge's buttons A-F (`C` buys, `D` sells, `F` goes back...), except while typing a name or a search.
On a status, market or chart screen only steering, speed and lasers work (and the lasers
can't hit anything), as in Elite.

The badge's LEDs: red when you are hit, your laser's colour as you fire (pulse magenta,
beam blue, military green, mining yellow), white for the energy bomb, violet for the ECM,
green in a station's safe zone, orange to red near a sun, yellow pulses while you scoop
fuel from it.

## In a star system

You arrive from hyperspace a long way out. The compass points to the station; hold speed
up at full speed for the jump drive, which works only with no ships about and outside the
station's safe zone.

- **Encounters**: pirates and bounty hunters turn up from time to time, more often in
  anarchies and feudal systems; traders and the police go about their business. Nothing
  turns up in the safe zone.
- **Legal status**: carrying contraband, stims or weapons, or destroying a police ship,
  makes you an offender or a fugitive, and the police and bounty hunters come after you.
  Each jump halves it. Firing on a trader or the station makes the station refuse you.
  A stolen ship keeps you an offender while you fly it, and the police in law-abiding
  systems may recognise it; the galactic hyperdrive leaves both behind.
- **Weapons** reach as far as Elite's: your lasers hit anything in your sights, enemy
  lasers only fire from close by. Your missile locks (the box turns green) only after two
  seconds in the sights with the target within 10,000 (on the scanner); out of range it stays
  red ("OUT OF RANGE").
- **Docking**: three styles, in Options > Commander. Automatic takes you in when you reach
  the station. Assisted: line up with the slot, slow down, and a tractor beam pulls you in.
  Authentic: fly into the slot yourself, level with it and slowly. A docking computer can
  fly you in from the safe zone.
- **The sun**: fly close with fuel scoops to skim fuel, watching the cabin temperature.
- **Cargo**: destroyed ships drop canisters; scoop them (with fuel scoops) by passing over
  them. A mining laser breaks rocks into splinters you can scoop as ore.
- **Escape pods**: a badly damaged ship may bail out, leaving its hull adrift; with fuel
  scoops you can scoop the pod from below, for a tonne of slaves.
- **Witchspace**: now and then a jump goes wrong and leaves you between the stars with the
  alien Vorn.

## Docked

Screens, shown by the squares at the top: **Status**, **Inventory**, **Market**,
**Equip ship**, **Shipyard**, **Hangar**, **Galactic chart**, **Local chart**
and **System data**.
Joystick left / right (or E / B) goes round them; A launches from any screen; C on
Status opens **Options**; F goes back to Status, then to the title.

- **Inventory**: what is in the hold; C sells all of it at this station's prices.
- **Market**: joystick up / down picks a good, C buys, D sells. Prices depend on the
  system's economy: cheap food in agricultural systems, cheap machinery in industrial ones.
- **Equip ship**: fuel, missiles, lasers, a larger hold, ECM, fuel scoops, escape pod,
  energy bomb, energy unit, docking computer and galactic hyperdrive; more is on sale at
  higher tech levels. Missiles go on the ship's pylons and lasers on its laser mounts.
- **Shipyard**: buy other ships. First your own ship (D opens the **Repair Shop** to
  repaint it), then the ships for sale, one at a time (up / down for the others). C on any
  of them shows its stats: price, jump range, speed, turning, shields, hold, laser mounts,
  missile pylons and what it comes with; for one for sale, C there buys it (your ship goes
  into the hangar) and D trades yours in. F comes back.
  - Each ship flies differently: small ones are fast and nimble but fragile, big ones slow
    and tough with big holds. Jump ranges run from 5 to 10 light years; the Shuttle,
    Transporter and Worm are in-system craft that can't jump at all, and you can't end up
    with no ship that jumps.
  - Bigger ships need higher tech levels (the police Viper from 12, the navy's Constrictor
    only at 15). Pirate worlds also sell stolen ships, cheap, but a stolen ship keeps you an
    offender and the police may spot it; a pirate world's Repair Shop sells a new
    transponder (D) that makes it clean.
  - A new ship comes with its standard weapons and a full tank; cargo moves across, and
    what doesn't fit is sold here for its value. Each ship keeps its own equipment and fuel.
- **Hangar**: the ships you own, one at a time, each turning with its fit-out listed. C
  flies the picked one, D sells it. In Hardcore Mode a ship stays at the station where
  you left it.
- **Galactic chart search**: B finds a system by name (docked, after C): type it on a
  keyboard, with the best match suggested and a list to pick from, or use the badge's own
  text entry without one. Also in flight, on the Galactic chart.
- **Charts**: press C to move the cursor (F gives the joystick back to the screens); C picks
  a hyperspace target, D shows a system's data.
- **System data**: the system's government, economy, tech level, population and a line
  about it.

## Missions

Once you have enough kills, docking in the first or second galaxy brings an incoming
message from the Navy: a prototype ship has been stolen. Stations along its trail have
heard things (System data, while you hunt it). Only a military laser hurts it, and its ECM
stops missiles. Later, in the third galaxy, the Navy has a second job for you, and the Vorn
won't like it. The messages call you by your commander's name.

## Your own copy of Elite's data (optional)

The game has its own ships and galaxy. If you have your own copy of the Elite source, you
can make Elite's ships, galaxy, market, texts and missions for your own use:

```
python3 tools/import_ships.py path/to/elite-source-code-bbc-micro-disc
python3 tools/import_galaxy.py path/to/elite-source-code-bbc-micro-disc
```

for example from [Mark Moxon's annotated source](https://github.com/markmoxon/elite-source-code-bbc-micro-disc).
Copy the resulting `ship_data.py` and `game_data.py` to the badge with the rest, and choose
**Options > Game > DATA: ELITE** on the title screen (it applies from the next start). Each data set keeps its own
commander (`commander.json` for the game's own, `commander_elite.json` for Elite's). These
two files are derived from Elite (c) Acornsoft 1984, whose source has no licence: they are
git-ignored and must not be published or put in the app store.

## On a Raspberry Pi (or any computer)

`hosts/pi/` runs the same game in a window with pygame.

**Install on a Raspberry Pi** (Raspberry Pi OS with the desktop), in one go: installs git and
pygame, clones the newest build into `~/ace_commander` (or updates it) and adds "AC: Play" and
"AC: Server / Watch" to the desktop and the menu (options: `--elite DIR`, `--bridge`, `--debug`;
see the script). Run it again on every Pi to update them all to the same version.

```
curl -sSL https://raw.githubusercontent.com/Corteil/ace_commander/main/hosts/pi/setup_pi.sh | bash
```

Several Pis at once from one computer: the Ansible playbook in
[`hosts/pi/ansible/`](hosts/pi/ansible/README.md) does the same on all of them over SSH and checks
they end up on the same version.

Or by hand:

```
sudo apt update
sudo apt install -y git python3-pygame python3-serial   # python3-serial only for --bridge
```

Then either the latest release: download `ace_commander-pi-<version>.zip` from the
[latest release](https://github.com/Corteil/ace_commander/releases/latest)'s Assets (it has the
key and game pad guides too) and

```
cd ~
unzip ace_commander-pi-<version>.zip
python3 ace_commander/hosts/pi/run.py --sound
```

or the newest build, which may not be released yet:

```
cd ~
git clone https://github.com/Corteil/ace_commander.git
python3 ace_commander/hosts/pi/run.py --sound
```

(`cd ~/ace_commander && git pull` updates it later.) Keep the folder's name, `ace_commander`.
Options when starting it:

```
python3 ace_commander/hosts/pi/run.py   # as last time; --layout badge|elite, --full / --window,
                                        # --sound, --hd, --duel, --bridge
```

**On Windows** (tested on Windows 11 by Brian): install Python 3 from python.org (tick "Add
python.exe to PATH"), then in a Command Prompt `pip install pygame`. Unzip
`ace_commander-pi-<version>.zip` (from the release's Assets) and run, from the folder you
unzipped it in:

```
python ace_commander\hosts\pi\run.py --sound
```

A desktop shortcut can run `pythonw.exe` with the same path (no console window). Saves and
options go in `%USERPROFILE%\.local\share\ace_commander\`, screenshots (F12) in
`%USERPROFILE%\Pictures\Ace Commander\`.

Two layouts: the badge's round screen, or a 3D view over an Elite-style dashboard (scanner,
shields, fuel, temperatures, altitude, speed, roll, dive / climb, energy banks, missiles) that
fills the window. F10 switches between them, F11 is full screen, F12 saves a screenshot to
`~/Pictures/Ace Commander/`; the window can be any size. The Elite layout's
screens (docked, the title, the in-flight Status, Market Prices and charts) use the window's whole
width, with their hints in one row along the bottom, bigger text, and the ship beside its details
in the Shipyard and Hangar (`--no-wide`: as a square in the middle instead).

Arrows are the joystick, Enter confirms, Esc goes back, F1-F6 are the badge's buttons A-F, and
the rest of the keyboard works as the Keyboard Hexpansion. A game pad (Xbox, PlayStation,
8BitDo...) flies with analogue sticks: left stick power and yaw, right stick pitch and roll,
triggers missile and fire, bumpers E.C.M. and energy bomb, D-pad views; docked it works as the
badge, and the screens name its buttons. The 8BitDo Micro (no sticks) has its own layout: D-pad
pitch and roll, A fire, B missile, X held the jump drive, Y the docking computer, L / R slower /
faster, L2 E.C.M., R2 energy bomb, - the next view, + the pause menu, Home held a second the
escape pod; off the flight A chooses, B goes back, Y sells, L / R change tabs, + launches.
It is picked by the pad's name; `--pad micro` gives any pad that layout (the Micro's other modes
report other names), `--pad standard` none. `tools/make_pad_guide.py` draws both layouts
(`PAD_GUIDE.pdf` in the Pi zip). The multiplayer HUD, keys and game modes are in `MULTIPLAYER_GUIDE.pdf`
in the Pi zip (`tools/make_multiplayer_guide.py`).
Saves go in `~/.local/share/ace_commander/`.
With `--duel`, MULTIPLAYER is on the title screen: windows on one Pi, or computers on one
network, play over UDP. With `--bridge` a Pi plays badges, through a 2024 badge plugged in by
USB running [ESP-NOW Link](https://github.com/Corteil/tildagon-espnow-link) (start the app on it; the Pi
finds it). With both, `--bridge --duel`, badges and computers are in one game: this Pi passes
packets between the radio and the network (only one Pi in a game should do this). The
CardputerZero takes the same options. `--spectate` (with `--duel` and/or `--bridge`) is the
server and spectator: it hosts a game with no ship of its own (setup on the left, the lobby on
the right; Enter starts once players have joined; badges and computers see SERVER in their
lobby and four can play), then shows the game; E twice ends it and takes everyone back to the
lobby. W watches someone else's game instead. Every round starts with a 3, 2, 1 countdown, with no weapons or targeting until GO.
Watching a game it has no ship. A director picks what to show (A turns it off); 1-8 or left / right follow
a player, O shows the whole arena (M as a map), L switches layout (one view; the view with every
player down the side; four player views with the map and scores). F11 full screen; Esc leaves
full screen, and in a window Esc twice within 2 s leaves. A game pad works too (A director,
B overall, X map, Y layout, d-pad players, D-pad up / down 1st or 3rd person). V switches the
player views between behind the ship and the cockpit.

**Computer pilots:** COMPUTER PILOTS (OFF, 1-8) on the server's setup adds that many ships
flown by the server, named "CPU ...", so a game can start with one person or none; SKILL sets
EASY, NORMAL or HARD (HARD fires missiles and its ECM). They play every mode and in Capture the
Flag they take the flag home and chase whoever has theirs. A person joining always gets a place:
a pilot gives way, and in the lobby they leave one place open so badges can still join.

**Two screens (the director's desk):** `--two-screens` (with `--spectate`; the "AC: Server (2
screens)" shortcut) makes the window a director's desk and opens a second window, the output,
with only the match on it: on the second screen if there are two (`--two-screens 1` picks
display 1, `--two-screens window` keeps it a window; F10 moves it on). The desk works like a
vision mixer: PROGRAM (red) is what the output shows, PREVIEW (green) the next shot, and
Space (or the SWAP button) swaps them. A shot is a layout (FULL, 2-UP, QUAD, STRIP, GRID) with
a source in each pane: AUTO (the director), a player, OVERALL, MAP or SCORES. Under the
monitors are live previews of every source: drag one onto a PREVIEW pane to line it up, or onto
PROGRAM to put it on the output at once; drag a pane onto another to swap them, right click to
empty one; click a PROGRAM pane and sources and keys go straight onto it; double click a pane
for full screen (again to go back). N (or the NAMES button) turns players' names off and on.
The layout buttons work on the focused monitor (the thick frame: PROGRAM once one of its panes is
picked), lit in its colour; players' views are at least a 4:3 box (a wider pane is filled). The one-screen GRID is nine cells, 3 x 3. In the game, other players' lasers
and missiles show when they fire at someone else too. Layouts: FULL, PIP (picture in picture: a small 4:3 inset that floats over the
shot; drag it to move it, drop a source on it to change it), 2-UP, QUAD, STRIP (a small
cell per player, on the right, the left or both sides: CELLS or B), 2 + CELLS (two big cells over
rows of four, a player each; an odd number of players leaves blank cells, which take a drop too), 4:3 + SCORES (a full-height 4:3 view and the scoreboard) and GRID;
every cell takes any source. The scoreboard fills its cell, its players in two columns when there
are more than four (one column in 4:3 + SCORES); in Capture the Flag it shows each player's flags captured. The server menu works with the mouse too (click a line, then its left or right
half; the wheel; START). Between games the output shows the lobby: who has joined on the right,
and on the left the match setup and each joined device's keys in turn (LOBBY PAGES sets the
seconds each). In a party (PARTY on the HOSTING page) a Pi's PLAYER page shows its keys beside
the player's lines. Keys do the same: 1-8, A, O, M, S into the selected PREVIEW pane (with Shift
straight onto the output), Tab / left / right select a pane, L the layout. H shows every key on
the desk; `SERVER_GUIDE.pdf` (`tools/make_key_guide.py --platform server`) is the printed one.
Between games the output shows the lobby and the results.

**Replays:** R in the server or spectator starts recording the match, R again saves it (about
3 KB a second) in `~/Videos/Ace Commander/`; closing the window saves one under way.
`python3 hosts/pi/run.py --replay` plays the newest back (or `--replay FILE`) with every view as
live: Space pauses, `-` / `=` slower / faster (0.25x-8x), `,` / `.` back / on 10 s, Home from the
start, E saves it as a video (MP4, next to the replay). `--replay FILE --export [OUT.mp4]` makes
the video with no window. Video needs ffmpeg (`sudo apt install ffmpeg`). Missiles and explosions
are worked out again as it plays, so small details can differ from the live match.

**Photo mode:** `python3 hosts/pi/run.py --photo` (or the "AC: Photo Mode" shortcut) sets up a
shot: add ships, stations, rocks, a planet and a sun (N), drag them into place and turn them, and
look from anywhere. Click one and the buttons down the right change its type, its colour, its
laser's and missiles' colours and its colour fill, fire, launch a missile, destroy it or take it out (REMOVE).
- **Moving and turning:** MOVE / TURN (it opens by itself for a thing just added) has a button for each way, which
  goes on while it is held down. Or drag it with the mouse; Ctrl + drag turns it, Shift + drag brings it nearer.
  From the chase view the camera stays where it was, so you see the ship move; C goes behind it again.
- **Lasers** go straight down the middle of the ship's sight and hit only what is in the way. To hit the target
  set with T, face it first (FACE TARGET, or Y); to miss, point a little to one side.
- **History:** HISTORY (F5) lists every laser, missile and explosion, with what it hit: click one to go to its frame, X
  removes it. Or click a laser or missile in the picture, then Delete. UNDO and REDO (Ctrl + Z, Ctrl + Y) are beside it.
- **Flying:** Enter (or FLY IT) takes a ship's controls and records the flight into the shot: W / S / A / D or
  the arrows, Q / E yaw, + / - speed, Space the laser, M a missile; Enter lets go. Go back to the
  start, click another ship and fly that one alongside. A game pad flies too (Start takes the controls).
- **Views:** V goes round free, chase and the ship's own front, rear, left and right views (1-4). In
  those, a click on another ship moves to that one.
- **Playing:** Space, or Shift + Space backwards; `-` / `=` from 8x to 1/32; left / right a frame at a time.
- **Recorded games:** Ctrl + O (or GAMES, or `--photo FILE.acr`) opens a game recorded with R in the server
  or spectator, to play the same way. Its ships fly as they did, but can be coloured, filled,
  destroyed, seen from and copied, and your own things put among them.

F12 saves the picture without the writing, 2160 pixels high, in `~/Pictures/Ace Commander/`. H shows
every key. The shot is kept when you leave (`--photo FILE` keeps it in a file of your own). It needs a
mouse and a keyboard.

The spectator sends nothing, so it works with any player on 0.8 (`plans/SPECTATOR.md`).
Work in progress: see `hosts/pi/PLAN.md`.

## On Pimoroni's Tufty 2350, Presto and PicoSystem

- **Tufty 2350** (`hosts/tufty/`): the whole game. Best with a Qw/ST Pad or Adafruit's Mini I2C
  Gamepad with seesaw; without either, combat practice.
- **Presto** ([`hosts/presto/`](hosts/presto/README.md)): the whole game but multiplayer, with a
  Qw/ST Pad or the same Adafruit gamepad.
- **PicoSystem** ([`hosts/picosystem/`](hosts/picosystem/README.md)): combat practice, and
  DUEL, FREE FOR ALL, TEAMS and CAPTURE FLAG against computer pilots; the rest doesn't fit in
  its memory.

The PicoSystem version runs on a real one. The Presto version and the Adafruit gamepad have been
tried only in tests on a PC so far.

## For developers

- `python3 tests/run_all.py` runs the PC test suite, with stand-ins for the badge firmware
  (`tests/badge_stubs.py`). The repo folder must be called `ace_commander`.
  `tests/test_install.py` checks the app as the app store installs it.
- `tools/make_original_ships.py` makes `original_ships.py` from the ship designs, using
  `tools/shipmaker.py` (convex hulls from corner points, explicit faces, convex parts for
  shapes like the ring station).
- `original_data.py` holds the game's own galaxy, goods, equipment, words and missions;
  `content.py` picks it or Elite's at start-up.
- A file called `debug.txt` in the app's folder on the badge shows a **Debug** page of
  cheats (the last page of Options, wherever it is opened). It is always shown
  on a PC.
- Release tarballs leave out tests, tools and notes (`.gitattributes`), so only the app goes
  onto the badge.
- `CLAUDE.md` has project notes: firmware facts, measurements and the build history.
  `DESIGN.md` has the design.

## Credits and original material

Elite was written by David Braben and Ian Bell and published by Acornsoft in 1984. This
project is a fan-made game inspired by it, for the EMF Camp badge.

- **Code**: written from scratch in MicroPython. It contains no original Elite code and
  nothing translated from it.
- **Ideas re-implemented in new code**: the hidden-line rule, steering by rotating the
  universe around the player, the radar with height sticks, galaxies worked out from seed
  numbers, and the shape of the two missions. One message, "RIGHT ON COMMANDER!", is a line
  from the original.
- **Ships, galaxy, market and words**: the game's own (`original_ships.py`,
  `original_data.py`), designed for Ace Commander.
- **Badge firmware**: `tests/badge_stubs.py` mirrors the button-matching rules of the
  [badge firmware](https://github.com/emfcamp/badge-2024-software) so the tests behave like
  the badge.

The game was first called Elite and was renamed Ace Commander to keep clear of the
original's name.

## Licence

MIT, see [LICENSE](LICENSE). The licence covers this repository's own work, not the
optional Elite-derived files you make yourself.
