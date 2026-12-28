## What's new since v1.3.0

**Raiders can dock in STATION RAID, a choice of kills to win, a photo mode on the Pi, and a beta that puts the full cockpit on a monitor from the badge.**

### Multiplayer
- **STATION RAID: raiders can dock.** Once the station's shield is down, fly into the slot slowly. It counts as a pirate docked, and the fourth wins the round.
- **KILLS TO WIN** in FREE FOR ALL: 3, 5, 10, 15, 20, 25, 30 or 50. The score shows how many you need, such as 3/5.
- **Co-op games count the pirates you destroy**, in flight and in the results.
- **What each match opens with is now shown** over the countdown, such as FIRST TO 5 or DEFEND THE CONVOY.
- The scores along the top are centred, the lobby pages fit the round screen, and a party keeps your name and colours for the next game.

1.2.0 and 1.3.0 devices can still join, but **update every device** for the new rules: docking as a raider needs 1.4.0 on both the raider's device and the host's.

### Badge
- **TEST SOUND** in Options plays a tune on the port you chose. Changing SOUND PORT is now silent, and it leaves a port alone if another hexpansion is using it.
- Fixed: the HDMI hexpansion's picture froze when the game started with SOUND PORT on the same port.

### Every device
- **The version is shown** at the bottom of OPTIONS, so you can check that everyone has the same one.

### Raspberry Pi and PC
- **Photo mode:** set up ships, lasers and missiles, play the scene in slow motion or a frame at a time, and save pictures. Fly any ship, or open a recorded game. Start it with `--photo`, or from its desktop shortcut.

### Ace: HDMI (beta)
- **The full cockpit on a monitor**, from a badge with the [HDMI hexpansion](https://github.com/Corteil/tildagon-HDMI-hextension), and with a wired Xbox 360 type gamepad if you have one. The badge's own screen shows the rear view or a status page.
- It needs this version of the game and the hexpansion's [pico2-v8](https://github.com/Corteil/tildagon-HDMI-hextension/releases/tag/pico2-v8) firmware.
- **Updated 26 December, Ace: HDMI 0.9.1: it now runs on the badge's ordinary firmware**, played with the badge's own buttons. 0.9.0 stopped with a message there. Nothing else in it has changed.
- **Updated 28 December, Ace: HDMI 0.9.2.** The badge's F button now leaves its error messages, and opening it again tries again: it did nothing before. If the HDMI hexpansion is unplugged in flight, the game pauses and says so, and returns to the monitor when it is plugged back in.
- A gamepad still needs the badge firmware [v2.2.1-rc1-usbhost](https://github.com/Corteil/tildagon-firmware-builds/releases/tag/v2.2.1-rc1-usbhost), which is a test release.
- With it, Ace: HDMI has been tried on a 2024 and a 2026 badge, with one gamepad.
- On ordinary firmware it has been tried on one badge, with v2.2.1-rc1. The picture slows down in busy fights, to 15-20 frames a second.

Builds 275-283.

## Installing
- **Tildagon badge:** install or update Ace Commander from the badge's app store.
- **ace_commander-hdmi-0.9.2.zip**: Ace: HDMI, for the badge. Copy its `ace_hdmi` folder to the badge's `/apps`, over the old one if you have it. README.md in the zip has the steps.
- **ace_commander-pi-1.4.0.zip**: for a Raspberry Pi, Windows or any computer with Python 3 and pygame, and the M5 CardputerZero. README_PI.txt has the details. On a Pi, the one-line setup updates it: `curl -sSL https://raw.githubusercontent.com/Corteil/ace_commander/main/hosts/pi/setup_pi.sh | bash`
- **ace_commander-tufty-1.4.0.zip**: for the Pimoroni Tufty 2350.
- **ace_commander-presto-1.4.0.zip**: for the Pimoroni Presto. Not yet tried on a real one.
- **ace_commander-picosystem-1.4.0.uf2**: for the Pimoroni PicoSystem, fighting only. **⚠️ Installing it erases everything on the PicoSystem**, including the game's scores and settings.

## Guides
- **ace_commander-picosystem-1.4.0-KEY_GUIDE.pdf**: the PicoSystem's controls.
- **Ace_Commander_Multiplayer_Guide.pdf**, **Ace_Commander_Key_Guide.pdf**, **Ace_Commander_Pad_Guide.pdf** and **Ace_Commander_Server_Guide.pdf**.

