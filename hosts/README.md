# Hosts: Ace Commander on other devices

The game in the folder above is the EMF Tildagon / Spaceagon badge app; that is what the app
store installs (this folder is left out of release tarballs: `.gitattributes`). Each folder here
runs the same game files on another device:

- `pi/`: a Raspberry Pi (or any computer with Python 3 and pygame), in a window or full screen.
  See `pi/PLAN.md`.
- `tufty/`: the Pimoroni Tufty 2350 on Badgeware v3 (since build 109).
- `cardputerzero/`: the M5 CardputerZero (320 x 170), on the Pi's host.
- `device.json` (the badge's in the app folder; each host's in its folder): the device's own
  defaults, read by the game at start (`config.device()`). So far `"tilt_axes": [across,
  pitch sign, roll sign]`: the accelerometer axis that runs across the screen (0 x, 1 y) and
  which way pitch and roll go; a new device or a correction is a change here, not in code.
  The player's own choices (TILT SETUP) are in options.json and come on top.
- `fit_core.py`: fitting the badge's 240 screens to a wider screen (hints in one row along
  the bottom, the rest spread over the width; the game's `config.wide` pages), shared by the
  Pi (`pi/fit_pygame.py`), the CardputerZero and the Tufty; plain Python that runs on
  MicroPython. On by default everywhere but the badge (the Pi's `--no-wide` turns it off).
- `presto/`: the Pimoroni Presto (RP2350, 4" square touchscreen, buzzer), with a Qw/ST Pad or
  Adafruit's Mini I2C Gamepad (build 267). See `presto/README.md`.
- `picosystem/`: the Pimoroni PicoSystem (RP2040, 120 x 120, 204 KB of heap): combat practice
  and four multiplayer modes against computer pilots, the game cut down as it is built (builds
  268, 269). See `picosystem/README.md`.
- `i2c_pads.py`: finds and reads the Qw/ST Pad or Adafruit's Mini I2C Gamepad with seesaw
  (build 266), shared by the Tufty and the Presto. `sim_pads.py`: its stand-ins for tests.

How a host works (for now): the game imports a few Tildagon firmware modules (`app`,
`events.input`, `events.joystick`, `events.keyboard`, `frontboards.common`, `system.eventbus`,
`tildagonos`, ...). A host puts stand-ins for those in `sys.modules`, then runs the real `ace.py`
unchanged: it feeds button events in, calls `update()` and `draw(ctx)`, and gives `draw` a ctx
that draws on its own screen. The badge's behaviour doesn't change. A cleaner interface (moving
the ~300 firmware-facing lines of `ace.py` into a platform layer) comes once two hosts run.

Rules: the badge build stays the main target (its tests, its compiler, a run on the badge);
its round 240x240 layout doesn't change; Elite-derived data is never committed.
