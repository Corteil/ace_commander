# Ace: HDMI (beta)

Ace Commander's full cockpit on a monitor, from a Tildagon badge with the
[HDMI hexpansion](https://github.com/Corteil/tildagon-HDMI-hextension). While you fly, the badge's
own screen shows the rear view, or a status page. It has been tried on a 2024 and a 2026 badge, with one
gamepad, so far.

## What you need

- A 2024 or 2026 badge with **Ace Commander 1.4.0 or newer**, from the app store. Ace: HDMI runs that game, with
  the same save.
- The HDMI hexpansion with firmware **pico2-v8 or newer**, and a monitor.
- For a gamepad, the custom badge firmware
  [v2.2.1-rc1-usbhost](https://github.com/Corteil/tildagon-firmware-builds/releases/tag/v2.2.1-rc1-usbhost). Without
  a gamepad the badge's ordinary firmware will do: tried on one badge, with v2.2.1-rc1.
- For a gamepad: a **wired** one that speaks the Xbox 360 protocol, in the badge's second USB-C socket. It
  needs an adapter made for hosts ("OTG"). Without a gamepad, play with the badge's own buttons.

## Putting it on

Copy the folder `ace_hdmi` into the badge's `/apps`, for example with mpremote:

    mpremote fs cp -r ace_hdmi :/apps/
    mpremote reset

Then choose **Ace: HDMI** in the badge's menu. To go back, choose QUIT on its title screen, or press
the badge's F there if no gamepad is connected. From a flight, A (or Start on the pad) opens the
pause menu, which has QUIT TO TITLE. With the custom firmware the
monitor returns to the mirror; the ordinary firmware has no mirror.

## Gamepad

| | In flight | Docked and in menus |
|---|---|---|
| Left stick | speed and yaw | choose |
| Right stick | steer | |
| Right trigger | fire | |
| Left trigger | missile | |
| Right shoulder | energy bomb | next tab |
| Left shoulder | E.C.M. (Hardcore) | tab before |
| A | jump drive (hold) | choose, buy |
| B | docking computer | back |
| X | hyperspace; hold for galactic | sell |
| Y | screens in turn | next tab |
| D-pad | front, rear, left and right view | choose |
| Start | pause menu | launch |
| Guide | escape pod (hold) | |

If A and B are the wrong way round, your pad's letters are laid out as Nintendo's (A on the right). Open the
[USB gamepad](https://github.com/Corteil/tildagon-firmware-builds/tree/main/apps/usb_gamepad) app (in the firmware's zip), go to Setup and press
C: it asks for A, then B, and saves what it finds for Ace: HDMI too. It also tests the buttons and sticks.

The hints on the monitor name the gamepad's buttons while one is connected, and the badge's own when not. If
a gamepad drops out, GAMEPAD LOST shows until it is back, for ten seconds at most.

The pause menu has a line BADGE: VIEW / STATUS for what the badge's screen shows in flight.

## Good to know

- While the gamepad is on, the badge's other USB socket is cut off: no `mpremote` until you quit.
- A gamepad doesn't work at the same time as a keyboard and mouse in a hub.
- If the HDMI hexpansion is unplugged while you play, the game pauses and the badge says so. Plug it back
  in and the game returns to the monitor in 2 to 5 seconds, still paused. F leaves instead. A multiplayer match can't pause: it goes on.
- An SD card in SPI mode can't be used while Ace: HDMI has the monitor.
- The picture stops for about a quarter of a second now and then, while the badge tidies its memory.

If it can't start, the badge's screen says why: press F to go back. Once
you've put that right, open Ace: HDMI again.
