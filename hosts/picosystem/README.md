# Ace Commander on the Pimoroni PicoSystem

**Combat practice only**: waves of ships, an upgrade to scoop after each wave, 18 ships to fly,
three levels and a best score for each. The PicoSystem's whole Python memory is 204 KB, so the
galaxy, trading, docking and multiplayer are left out. The fighting, ships and 3D view are the
badge game's own code. **Built and tested on a PC only: not yet run on a PicoSystem, and its
speed there isn't known.**

You need the PicoSystem MicroPython firmware v2.0.0 (the MicroPython one, not the C++ games').

| Button | In flight | Title screen |
|---|---|---|
| D-pad | steer | up / down a line, left / right changes it |
| A | laser | fly |
| B | missile, once the diamond is green | |
| X / Y | faster / slower | |
| X + Y | menu: energy bomb, volume, end the flight | |

After GAME OVER, A flies again and B goes to the title. The dashboard: SP speed, LA laser heat,
MI missiles, the scanner (red ships are attacking), SH shields, EN energy; a yellow square by the
scanner means an energy bomb is fitted. The light is red when you are hit.

## Putting it on

From a download (`ace_commander-picosystem-...zip`): copy `ace_commander.py` and the folder
`ace_app` to the PicoSystem's root, with Thonny or:

    mpremote fs cp -r ace_app ace_commander.py :

From the source, with `pip install mpremote 'mpy-cross==1.29.*'`:

    python3 hosts/picosystem/build_picosystem.py --copy auto

Hold A while switching on, then choose ace_commander.py. With `--main` it starts by itself each time
(this replaces a `main.py` already there). Best scores and settings are in `/ace_commander.json`.

## How it is made

`trim.py` cuts `game.py`, `cockpit.py` and the other modules it needs down to what combat practice uses,
afresh at every build, so a change to the game reaches the PicoSystem too. If a function it names is
renamed or removed, the build says so. `tests/test_picosystem.py` plays the cut game against the
whole one, step for step. `pico_ace.py` is the app, `dash_pico.py` the dashboard, `ctx_pico.py`
the drawing calls at half scale, `sound_pico.py` the sounds.

Measured with the compiled build in MicroPython 1.29 on a 32-bit PC build: 76 KB of heap for the
code, 122 KB with the ships loaded, at most 168 KB in flight.
