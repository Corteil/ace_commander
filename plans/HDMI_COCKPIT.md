# Ace Commander on a monitor: HDMI cockpit and gamepad

Status, 25 December 2026: **stages 1-4 run on the badge and the monitor** (flight 20-28
pictures a second, title 16), and on a computer (`hosts/hdmi/tests/shots.py`). Stage 5: the gamepad is read in
the cockpit (25-27 a second); its buttons and sticks are still to be tried by hand. The pad can stop answering after the
socket is switched off, so `pad_usb.py` switches its 5 V off and on at each start.

Brian chose a **general monitor mode** that any badge app can use (`monitor.py`, in the HDMI hexpansion's repo;
Ace has a copy), and asked for a **640 x 480 framebuffer** too: the BLIT command and `Monitor.blit()`.

The badge runs the game. A monitor on the HDMI hexpansion shows the Pi version's full cockpit: a wide 3D view over
the dashboard. It is flown with a wired gamepad in the badge's second USB-C socket (J8).

## How it works

The mirror copies the badge's 240 x 240 picture, so it has no room for a cockpit. Instead the badge sends a short
list of what to draw, and the hexpansion's Pico 2 draws it at 640 x 480.

    game -> ctx_hdmi (packs the calls) -> SPI -> Pico 2: draws the back buffer -> swap at the frame -> monitor
    gamepad -> J8 -> usbhost (firmware) -> pad_usb -> controls.Controls

All the game's drawing goes through one `ctx` object, which the Pi and the Tufty already replace. So `cockpit.py` and
`game.py` should need no changes.

## Decisions

| Question | Choice | Why |
|---|---|---|
| Picture | 640 x 480, 16 colours, two buffers | 307,200 bytes: fits in the mirror's 460,800, so no tearing |
| Colours | One palette for the view, one for the dashboard, sent with each frame | 16 are too few for both together |
| Link | SPI at 10 MHz with a length and checksum; I2C only switches the mode | The list should be 2-5 KB: 2-4 ms |
| Mode switch | EEPROM register `0x22` = 2 (0 mirror, 1 text) | Same switch as text mode; the mirror stays the default |
| Old Pico firmware | The app asks for `DRW1` before it writes anything | Older firmware could have its ID data overwritten |
| Badge screen | Redrawn rarely, with a simple status page | Sending a frame to it costs about 25 ms |
| App | A small second app, `ace_cockpit`, using the installed game's modules | Little flash needed; the normal game is unchanged |
| Gamepad | Xbox 360 protocol pads | What Brian's pad speaks; HID pads would be more work |

## Stages

Each has a test, and the next one starts when it passes.

1. **Pico drawing code** (`firmware/common/draw_*.c`): clear, rectangles, lines, filled outlines, text, clip,
   palettes. It has no Pico dependencies, so it also builds on the Pi.
   *Pass:* pictures checked on the Pi; damaged and random lists never write outside the buffer.
2. **Draw mode in the Pico firmware.**
   *Pass:* 0 late video lines; mirror and text modes still work; the EEPROM reads the same.
3. **Speed test on the badge:** 300 lines a frame.
   *Pass:* 25 pictures a second or more from the link and the Pico alone, none lost in 1000.
4. **The cockpit:** `ctx_hdmi`, layout and dashboard, first on the Pi with stage 1's code, then on the badge.
   *Pass:* a practice flight runs 10 minutes with no error; pictures recorded with the grabber.
   Target 20 frames a second, 15 acceptable.
5. **Gamepad:** firmware lets HID pads through; `pad_usb.py` reads the pad's own description; flight maps from
   `hosts/pi/pad_pi.py`.
   *Pass:* tests with recorded reports, then the pad is seen on J8. **Pressing its buttons needs Brian.**

## Limits for the first night

- Nothing is merged or released: branches `hdmi-cockpit`, `feature/draw-mode` and one for the badge firmware.
- Single player only. Multiplayer on the monitor comes later.
- Only the dev badge, 7c4fad. The save is backed up first.
- Stages 1-4 don't depend on 5. The pad is XInput (Xbox 360 protocol, 045e:028e): it has its own small
  driver in usbhost (firmware patch 0004) and needs no description read.

## Going back

- **Pico:** flash `pico2_v7.uf2` over SWD from port 1. A reset alone returns to the mirror.
- **Badge firmware:** the 4ee991e build in `~/Code/tildagon-firmware-builds-usbkbd/out`.
- **Game:** delete `/apps/ace_cockpit`.

## Risks

- **The badge's Python** is the likely limit, not the link: drawing takes 30-40 ms a frame now. The packing is
  written in viper, and leaving out the badge's screen should win back about 25 ms.
- **SPI2 is shared** with the mirror and with an SD card in SPI mode: the app detaches the mirror and puts it back.
- **USB goes away** while the pad is in use, so stage 5 is watched over the serial link on port 5.

## Speed (2026-12-25)

Whole frames on the dev badge, pauses included, without the app system's own share (about 4 ms):

| Scene | First version | Now |
|---|---|---|
| Practice, one ship | 32.8 ms | 15.9 ms |
| Fight, 8 ships | 48.8 ms | 28.6 ms |
| Career, just launched | 52.8 ms | 17.1 ms |
| Career, station ahead | 61.7 ms | 20.9 ms |

The real app with the gamepad
on: 32-42 pictures a second (first version, in play: 16).

- `buf[a:b] = data` on a long bytearray also moves everything after it: 0.9 ms a command. Compiled copies instead.
- The planet and sun (`globe.py`) and ships (`wire.py`) are worked out in viper.
- Gauges, digits and the fixed parts are packed only when they change.
- Floats are objects: rectangles go through an array and are read as bits. 10-19 KB of garbage a frame is now 3-10.
- A clean-up stops everything for 0.2 s. `more_memory()` makes them about a third as often.
- The monitor shows 60 pictures a second, each in turn: the pause menu sent 80-90, and ran 1.4-2 s behind. `show()`
  and the frame loop now keep to 60: a press is drawn in about 0.02 s.
- An `import` inside a function searches the badge's storage each time: 64 ms.
- The pad's reports made the badge's LEDs flicker; `pad_usb.steady_leds()` sends their data in one go.

## The badge's own screen (2026-12-25)

`badge_page.py`: in flight the rear view (the front, when the monitor looks another way), 4 a second; docked the status
page; on the title and paused the gamepad's buttons. BADGE in the pause menu: VIEW or STATUS.

| Pictures a second on the monitor | STATUS | VIEW |
|---|---|---|
| Career flight | 38.9 | 33.7 |
| Fight | 35.6 | 30.3 |

The badge's usual way of drawing took 100 ms a picture (a black one 58); straight to the display, without the ring, about 45.

Tests: `hosts/hdmi/tests/test_page.py`, `test_draw.py` on a computer, `badge_same.py` on the badge (compiled against plain).
