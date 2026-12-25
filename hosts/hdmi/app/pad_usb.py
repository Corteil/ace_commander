"""A wired gamepad in the badge's second USB socket (J8), for the cockpit: pads that speak the
Xbox 360 protocol (firmware with usbhost and its gamepad driver). What each control does is
pad_core.py's, the Pi's. While this is on, the badge is not a USB device: no REPL on J7."""
import json
import struct
import time

try:
    import usbhost
except ImportError:         # firmware without it: no pad
    usbhost = None

from . import controls_pi, pad_core

TRY_MS = 2500               # no pad after this long: its power goes off and on again...
TRIES = 2                   # ... this many times
OFF_MS = 400                # how long the power stays off
LOST_MS = 1500              # a pad gone this long is lost (it drops and comes back as it starts up)
NOTICE_MS = 10000           # and how long that is said
BOUNCE_MS = 40              # a button let go of for less than this was never let go of: its
                            # contacts bounce, and one press counted as several
PAD = 3                     # usbhost.hid_devices()'s kind
_BITS = ("dpup", "dpdown", "dpleft", "dpright", "start", "back", "leftstick", "rightstick",
         "leftshoulder", "rightshoulder", "guide", None, "a", "b", "x", "y")


# A pad labelled as Nintendo's (A right, B bottom, X top, Y left) still sends Xbox's names by
# place, and nothing it says tells the two apart. The USB gamepad app asks the player and saves it
# in the badge's settings (gamepad_labels: "xbox" or "nintendo"), so each button does what is printed
# on it, as the hints on the screen say. Without that, pad.json in the app's folder: {"labels": "nintendo"}.
_NINTENDO = {"a": "b", "b": "a", "x": "y", "y": "x"}


def _settings():
    try:
        with open(__file__.rsplit("/", 1)[0] + "/pad.json") as f:
            got = json.load(f)
    except (OSError, ValueError, NameError):
        got = None
    if not isinstance(got, dict):
        got = {}
    try:
        import settings
        labels = settings.get("gamepad_labels")
    except (ImportError, AttributeError):       # (a computer's tests)
        labels = None
    if labels in ("xbox", "nintendo"):
        got["labels"] = labels
    return got


def _names(settings):
    if settings.get("labels") == "nintendo":
        return tuple([_NINTENDO.get(b, b) for b in _BITS])
    return _BITS


class Log:
    """{"log": true} in pad.json: what the pad sent and what the game was told, into pad_log.txt
    as the game is left. n: reports so far (4 ms each on most pads); ms: the game's clock."""

    def __init__(self, feed):
        self.lines = []
        self.n = self.ms = 0
        down, up = feed.down, feed.up
        feed.down = lambda key: (self.add("  game: down " + key.name), down(key))
        feed.up = lambda key: (self.add("  game: up " + key.name), up(key))

    def add(self, what):
        if len(self.lines) < 600:
            self.lines.append("%d ms, report %d: %s" % (self.ms, self.n, what))

    def save(self):
        try:
            with open(__file__.rsplit("/", 1)[0] + "/pad_log.txt", "w") as f:
                for line in self.lines:
                    f.write(line + "\n")
        except OSError as e:
            print("pad log:", e)


def host_on():
    """Turn the USB host on, and J8's 5 V off and on around it. The pad here stops answering
    once a host has gone, until its power goes; and it looks for a host only in the first
    second after it gets power, so the host comes first. (Measured 2026-12-25: found 5 times in 5
    this way, never when it had waited 1 s.) It connects, drops and connects as it starts up:
    firmware without the fix in ESP-IDF's hub driver can restart the badge at that.
    Only if the 5 V is on already: the badge's firmware does that when a device is plugged in."""
    try:
        import power
        from machine import I2C
        on = I2C(7).readfrom_mem(0x5A, 2, 1)[0] & 0x10      # the switch's pin, on the port expander
    except (ImportError, OSError):      # (a computer's tests; a chip that doesn't answer)
        on = 0
    if on:
        power.Enable5V(False)
        time.sleep_ms(OFF_MS)
    try:
        usbhost.start()
        if on:
            time.sleep_ms(200)
    finally:
        if on:
            power.Enable5V(True)


def steady_leds(on, was=None):
    """The badge's LEDs flicker with a pad on: their data is sent in small pieces that an interrupt
    must top up in time, and the pad's 250 reports a second make it late. On: sent in one go
    instead, with interrupts off (0.6 ms). Returns how it was, to give back as was."""
    try:
        from esp32 import RMT
        before = RMT.bitstream_rmt()
        RMT.bitstream_rmt(False if on else was)
        return before
    except (ImportError, AttributeError):
        return None


class UsbPads:
    def __init__(self, app):
        self.feed = controls_pi.Feed()
        self.pads = pad_core.Pads(self.feed, app)
        settings = _settings()
        self.names = _names(settings)
        self.log = Log(self.feed) if settings.get("log") else None
        self.now = 0            # ms, by the game's clock
        self.letting = {}       # (pad's id, button) -> when it was let go of (BOUNCE_MS)
        self.ours = False       # we turned the USB host on
        self.leds = None        # how the LEDs' data was sent before (steady_leds)
        self.seen = -1
        self.tries = 0
        self.waited = 0         # ms without a pad
        self.last = {}          # a pad's id -> its last report
        self.gone = None        # ms since the last pad went, or None: there is one, or never was

    def start(self):
        if usbhost is None or self.ours:
            return
        self.tries = TRIES
        self.waited = 0
        if self.leds is None:
            self.leds = steady_leds(True)
        if not usbhost.active():
            host_on()
            self.ours = True
        self.seen = -1
        self.gone = None

    def lost(self):
        """True for a while after a pad has gone, until one is back."""
        return self.gone is not None and LOST_MS <= self.gone < LOST_MS + NOTICE_MS

    def stop(self):
        for pid in list(self.last):
            self._gone(pid)
        if self.log is not None:
            self.log.save()
        if self.ours:
            self.ours = False
            usbhost.stop()
        if self.leds is not None:
            steady_leds(False, self.leds)
            self.leds = None

    def _gone(self, pid):
        self.last.pop(pid, None)
        for key in [k for k in self.letting if k[0] == pid]:
            del self.letting[key]
        self.pads.remove(pid)

    def poll(self, ms):
        """Once a frame, before the game's update."""
        if usbhost is None or not usbhost.active():
            return
        if usbhost.hid_changes() != self.seen:
            self.seen = usbhost.hid_changes()
            now = {d[0]: d for d in usbhost.hid_devices() if d[1] == PAD}
            for pid in list(self.last):
                if pid not in now:
                    self._gone(pid)
                    self.gone = 0
            for pid, d in now.items():
                if pid not in self.last:
                    self.last[pid] = b""
                    self.pads.add(pid, "%04x:%04x" % (d[2], d[3]))
        if self.gone is not None:
            self.gone = None if self.last else self.gone + ms
        if self.last:
            self.waited = 0
        elif self.ours and self.tries:
            self.waited += ms
            if self.waited > TRY_MS:
                self.waited = 0
                self.tries -= 1
                if not usbhost.connected() and not usbhost.hid_devices():
                    usbhost.stop()
                    host_on()
        self.now += ms
        log = self.log
        if log is not None:
            log.ms = self.now
        moved = {}                      # a pad's id -> its sticks as this frame began
        for _ in range(40):             # (a pad can send 250 a second)
            got = usbhost.hid_read()
            if got is None:
                break
            pid, r = got
            if log is not None:
                log.n += 1
            if pid in self.last and r != self.last[pid] and len(r) >= 14:
                old = self.last[pid]
                if pid not in moved:
                    moved[pid] = old
                self._buttons(pid, r, old)      # every report: a quick tap may be in two of them
                self.last[pid] = r
        for pid, old in moved.items():          # the sticks: only where they are now
            self._axes(pid, self.last[pid], old)
        if self.letting:
            for key in [k for k, t in self.letting.items() if self.now - t >= BOUNCE_MS]:
                del self.letting[key]
                self.pads.button(key[0], key[1], False)
        self.pads.tick(ms / 1000)

    def _axes(self, pid, r, old):
        pads = self.pads
        if r[4:14] != old[4:14]:
            lt, rt, lx, ly, rx, ry = struct.unpack("<BBhhhh", r[4:14])
            pads.axis(pid, "lefttrigger", lt / 255)
            pads.axis(pid, "righttrigger", rt / 255)
            pads.axis(pid, "leftx", max(-1.0, lx / 32767))
            pads.axis(pid, "lefty", max(-1.0, -ly / 32767))      # the pad's up is positive
            pads.axis(pid, "rightx", max(-1.0, rx / 32767))
            pads.axis(pid, "righty", max(-1.0, -ry / 32767))

    def _buttons(self, pid, r, old):
        now = r[2] | r[3] << 8
        changed = now ^ (old[2] | old[3] << 8 if old else 0)
        if changed:
            for i in range(16):
                name = self.names[i]
                if changed >> i & 1 and name:
                    if self.log is not None:
                        self.log.add("pad: %s %s" % (name, "down" if now >> i & 1 else "up"))
                    if not now >> i & 1:
                        self.letting[(pid, name)] = self.now
                    elif self.letting.pop((pid, name), None) is None:   # (else a bounce)
                        self.pads.button(pid, name, True)
