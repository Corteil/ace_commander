"""The M5Stack AtomS3 Lite (an ESP32-S3) as the bridge (main.py), under stock MicroPython
(the ESP32_GENERIC_S3 build). It has no screen, so its one RGB LED (a WS2812 on GPIO35)
shows the state, and its screen button (GPIO41, low when pressed) held at start keeps the
bridge from starting. Pins from M5Stack's AtomS3 Lite pin map.

The LED:
- blue, blinking: hunting for badges (no badge heard on this channel lately);
- green: badges heard on this channel; brighter while the computer is talking;
- a white flicker: a packet passed (either way);
- red: the radio refused a send in the last 2 seconds.

Setting one up (once):
1. MicroPython: ESP32_GENERIC_S3 from micropython.org/download (1.21 or later). Hold the
   side (reset) button about 2 seconds, till the green LED inside lights: download mode.
     esptool.py --chip esp32s3 --port /dev/ttyACM0 erase_flash
     esptool.py --chip esp32s3 --port /dev/ttyACM0 write_flash -z 0 ESP32_GENERIC_S3-....bin
   then press reset once.
2. The bridge (not tidal_screen.py):
     mpremote connect /dev/ttyACM0 fs cp tools/bridge/main.py tools/bridge/atoms3_led.py :
     mpremote connect /dev/ttyACM0 reset
3. On the Pi: run.py --bridge (it finds it: an Espressif USB port that answers MAC_ASK).
To change files later, hold the screen button while it starts (or ctrl-C from mpremote).
"""
import time
from machine import Pin
import neopixel

BUTTON = 41             # the screen button (the side one is reset)
LED = 35                # the WS2812
DIM = 6                 # the LED is very bright: keep it low (0-255)
FLASH_MS = 30           # a packet's flicker
FAIL_MS = 2000          # red this long after a refused send
BLINK_MS = 400          # hunting: on this long, off this long


class Status:
    def __init__(self):
        self.np = neopixel.NeoPixel(Pin(LED, Pin.OUT), 1)
        self.shown = None
        self.flash_t = None
        self.fail_t = None
        self.set((0, 0, 0))

    def set(self, rgb):
        if rgb != self.shown:           # write only on a change (it costs ~50 us)
            self.shown = rgb
            self.np[0] = rgb
            self.np.write()

    def packet(self, now):
        self.flash_t = now

    def failed(self, now):
        self.fail_t = now

    def show(self, now, found, pi_ok):
        """Called every pass of the bridge's loop."""
        d = DIM
        if self.fail_t is not None and time.ticks_diff(now, self.fail_t) < FAIL_MS:
            rgb = (d * 3, 0, 0)
        elif self.flash_t is not None and time.ticks_diff(now, self.flash_t) < FLASH_MS:
            rgb = (d * 2, d * 2, d * 2)
        elif found:
            rgb = (0, d * 3 if pi_ok else d, 0)
        elif (now // BLINK_MS) & 1:
            rgb = (0, 0, d * 2)
        else:
            rgb = (0, 0, 0)
        self.set(rgb)

    def off(self):
        self.set((0, 0, 0))
