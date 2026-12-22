## Ace Commander 1.3.0

## What's new since v1.2.0

**Two more Pimoroni devices, the PicoSystem and the Presto, and a second game pad for the Tufty.** The game on the badge, the Pi and the CardputerZero is the same as 1.2.0, and 1.2.0 and 1.3.0 devices can play multiplayer together.

### PicoSystem (new)
- **Fighting only.** The PicoSystem's memory is too small for the galaxy, trading and docking, so it has combat practice and matches against computer pilots: DUEL, FREE FOR ALL, TEAMS (two or three a side) and CAPTURE FLAG. It has no radio, so you can't play other people.
- **One file to install.** The `.uf2` holds Pimoroni's MicroPython firmware and the game. Switch the PicoSystem off, hold X while switching it on, plug it in, and copy the file to the RPI-RP2 drive. A computer or an Android phone will do. The game then starts at every switch-on.
- **⚠️ Installing it erases everything on the PicoSystem**, including the game's best scores and settings when you update.
- **Battery display** on the title screen and under the flight menu, with BATTERY LOW in flight.
- **DEBUG** on the flight menu (X + Y) has cheats for trying things out, and a frame rate display.
- It runs at about 20 frames a second on a real PicoSystem.

### Presto (new, not yet tried on a real one)
- **The whole game except multiplayer**, with sound on the Presto's buzzer and the badge's lights on its back LEDs.
- It needs a game pad on the Qw/ST connector: Pimoroni's Qw/ST Pad, or Adafruit's Mini I2C Gamepad with seesaw (product 5743). There are no touch controls.
- It needs Presto firmware v2.0.0.

### Tufty 2350
- **Adafruit's Mini I2C Gamepad with seesaw** works as well as the Qw/ST Pad. Its stick steers as far as you push it, START is + and SELECT is -. Not yet tried with a real gamepad.

Builds 266-274. The PicoSystem version has been played on a real PicoSystem. The Presto version and the Adafruit gamepad have only been tested on a PC, so please open an issue if you try either.

## Other devices (below, under Assets)
- **ace_commander-picosystem-1.3.0.uf2**: for the Pimoroni PicoSystem. Copy it to the RPI-RP2 drive, as above.
- **ace_commander-presto-1.3.0.zip**: for the Pimoroni Presto. Copy `play_ace_commander.py` and the folder `ace_commander_app` to it with Thonny or mpremote, then choose Ace Commander in its launcher. README.md in the zip has the controls.
- **ace_commander-tufty-1.3.0.zip**: for the Pimoroni Tufty 2350.
- **ace_commander-pi-1.3.0.zip**: for a Raspberry Pi, Windows or any computer with Python 3 and pygame, and the **M5 CardputerZero**. Run `python3 ace_commander/hosts/pi/run.py --sound`. Add `--duel` for multiplayer over your network, `--bridge` for badges through ESP-NOW Link, `--spectate` for the server and spectator (`--two-screens` for the desk), and `--hd` for HD drawing. README_PI.txt has the details. On a Pi, the one-line setup updates it: `curl -sSL https://raw.githubusercontent.com/Corteil/ace_commander/main/hosts/pi/setup_pi.sh | bash`

## Guides
- **ace_commander-picosystem-1.3.0-KEY_GUIDE.pdf**: the PicoSystem's controls, games and dashboard on one page.
- **Ace_Commander_Multiplayer_Guide.pdf**: the flight screen, the keys, the game modes and the waiting room.
- **Ace_Commander_Key_Guide.pdf**: every badge button and keyboard key on one page.
- **Ace_Commander_Pad_Guide.pdf**: the game pad layouts, drawn.
- **Ace_Commander_Server_Guide.pdf**: the server, spectator, replays and the director's desk.
