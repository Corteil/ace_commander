# Ace Commander on the Pimoroni PicoSystem

**Fighting only**, against the computer, with 18 ships to fly and three levels:

| Mode | | Ends at |
|---|---|---|
| PRACTICE | waves of ships, an upgrade to scoop after each; a best score for each level | when you are shot down |
| DUEL | you against one computer pilot | 3 kills |
| FREE FOR ALL | you and 3 or 5 pilots, everyone for themselves | 6 kills |
| TEAMS | 2 or 3 a side; your side is blue, the other red | 10 kills |
| CAPTURE FLAG | 2 or 3 a side: through their ring to take the flag, home through yours with it | 3 flags |

A match also ends after 3 minutes. Whoever is shot down is back 3 seconds later. A flag counts only
while your own is at home; shot down, whoever had one loses it. The level sets how fast
the pilots fire and how hard they hit you.

The PicoSystem's whole Python memory is 204 KB, so the galaxy, trading and docking are left out,
and so is playing other people (it has no radio). The fighting, ships and 3D view are the
badge game's own code. It runs on a real PicoSystem, at about 20 frames a second.

You need the PicoSystem MicroPython firmware v2.0.0 (the MicroPython one, not the C++ games').

| Button | In flight | Title screen |
|---|---|---|
| D-pad | steer | up / down a line, left / right changes it |
| A | laser | fly |
| B | missile, once the diamond is green | |
| X / Y | faster / slower | |
| X + Y | menu (the game stops): energy bomb, volume, DEBUG, end the flight | |

After GAME OVER, A flies again and B goes to the title. The dashboard: SP speed, LA laser heat,
MI missiles, the scanner (red: attacking you; blue: your side; hollow squares: the rings), SH shields, EN energy; a yellow square by the
scanner means an energy bomb is fitted (practice). In a match the top line is the time left, and your
score : the best of the others. The light is red when you are hit.

The battery is at the top right of the title screen, and under the X + Y menu with its voltage: about
4.1 V is full, and 3.4 V nearly empty. Red is time to charge it, and BATTERY LOW is said in flight. While it is
charging the voltage reads high.

DEBUG has cheats for testing: INVINCIBLE, DAMAGE (what a hit does to you: HALF, NORMAL, DOUBLE), FULL
SHIELDS, MISSILES, ADD A BOMB, KILL ENEMIES, ADD AN ENEMY, NEXT WAVE, and FRAME RATE (frames a second and
the memory free, at the bottom left of the view). A does or changes a line, B goes back, X or Y flies on. A
flight with a cheat in it doesn't set a best score. INVINCIBLE, DAMAGE and FRAME RATE last until it is
switched off.

## Putting it on

### One file, from a phone or a computer

`ace_commander-picosystem.uf2` holds Pimoroni's MicroPython firmware (v2.0.0) and the game.
**It erases what is on the PicoSystem.** Switch the PicoSystem off, hold X while switching it on, and
plug it in: it is a USB drive called RPI-RP2. Copy the file there. It restarts by itself, and the game
starts each time it is switched on. An error at the very end of the copy is usual: the drive goes away.

To make the file, from the source, with `pip install 'mpy-cross==1.29.*' littlefs-python` and
`pimoroni-picosystem-v2.0.0-micropython.uf2` from
[Pimoroni's releases](https://github.com/pimoroni/picosystem/releases/tag/v2.0.0):

    python3 hosts/picosystem/build_picosystem.py --uf2 pimoroni-picosystem-v2.0.0-micropython.uf2

### Beside what is already on it

From a download (`ace_commander-picosystem-...zip`): copy `ace_commander.py` and the folder
`ace_app` to the PicoSystem's root, with Thonny or:

    mpremote fs cp -r ace_app ace_commander.py :

From the source, with `pip install mpremote 'mpy-cross==1.29.*'`:

    python3 hosts/picosystem/build_picosystem.py --copy auto

If the PicoSystem has Pimoroni's examples (their "with-examples" firmware), hold A while switching on
and choose ace_commander.py from their launcher. Without them there is no launcher, and holding A gives a
blank screen: use `--main`, and it starts by itself each time (this replaces a `main.py` already there). Best scores and settings are in `/ace_commander.json`.

## How it is made

`trim.py` cuts `game.py`, `cockpit.py` and the other modules it needs down to what combat practice uses,
afresh at every build, so a change to the game reaches the PicoSystem too. If a function it names is
renamed or removed, the build says so. `tests/test_picosystem.py` plays the cut game against the
whole one, step for step. `pico_ace.py` is the app, `pico_match.py` the matches and
their pilots (the game's own ships, hunting each other), `dash_pico.py` the dashboard, `ctx_pico.py`
the drawing calls at half scale, `sound_pico.py` the sounds.

Measured with the compiled build in MicroPython 1.29 on a 32-bit PC build: 85 KB of heap for the
code, 134 KB with the ships loaded, at most 171 KB in flight.
