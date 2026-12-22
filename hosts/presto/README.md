# Ace Commander on the Pimoroni Presto

The whole game (trading, missions, combat practice; no multiplayer: the Presto's WiFi doesn't
speak the badges' ESP-NOW) at the badge's 240 x 240, with sound on the Presto's buzzer and the
badge's LED ring on its seven back lights. **Built and tested on a PC only: not yet run on a Presto.**

You need Presto firmware v2.0.0 and one of these on the Qw/ST connector:

- Pimoroni's **Qw/ST Pad** (any of its four addresses), or
- Adafruit's **Mini I2C Gamepad with seesaw** (product 5743, addresses 0x50 to 0x53), through a
  STEMMA QT cable. Its stick steers as far as you push it.

Either can be plugged in or swapped while the game runs.

| | Qw/ST Pad | Adafruit gamepad | In flight | Docked and in menus |
|---|---|---|---|---|
| steer | D-pad | stick | roll and pitch | choose, change |
| fire | A | A | laser | choose, buy |
| missile | B | B | missile | sell, second action |
| faster | X | X | speed up (jump drive at full speed) | back |
| slower | Y | Y | slow down | the hint on the screen says |
| menu | + | START | the flight menu | launch |
| bomb | - | SELECT | energy bomb | the hint on the screen says |

## Putting it on

From a download (`ace_commander-presto-...zip`): copy `play_ace_commander.py` and the folder
`ace_commander_app` to the Presto's root, with Thonny or:

    mpremote fs cp -r ace_commander_app play_ace_commander.py :

From the source, with `pip install mpremote 'mpy-cross==1.29.*'`:

    python3 hosts/presto/build_presto.py --mpy --copy auto

Then choose Ace Commander in the Presto's launcher. The save is in `/state/ace_commander`.
