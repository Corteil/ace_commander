"""A wired gamepad in the badge's second USB socket (J8), for the cockpit: pads that speak the
Xbox 360 protocol (firmware with usbhost and its gamepad driver). What each control does is
pad_core.py's, the Pi's. While this is on, the badge is not a USB device: no REPL on J7."""
import struct
import time

try:
    import usbhost
except ImportError:         # firmware without it: no pad
    usbhost = None

from . import controls_pi, pad_core

TRY_MS = 2500               # no pad after this long: its power goes off and on again...
TRIES = 3                   # ... this many times
PAD = 3                     # usbhost.hid_devices()'s kind
_BITS = ("dpup", "dpdown", "dpleft", "dpright", "start", "back", "leftstick", "rightstick",
         "leftshoulder", "rightshoulder", "guide", None, "a", "b", "x", "y")


def power_cycle():
    """J8's 5 V off and on. The pad here often stops answering once the socket has been switched
    off, until its power goes. Only if the 5 V is on: the firmware does that for a device."""
    try:
        import power
        from machine import I2C
        if not I2C(7).readfrom_mem(0x5A, 2, 1)[0] & 0x10:   # the switch's pin, on the port expander
            return False
        power.Enable5V(False)
        time.sleep_ms(400)
        power.Enable5V(True)
        time.sleep_ms(100)
        return True
    except (ImportError, OSError):      # (a computer's tests; a chip that doesn't answer)
        return False


class UsbPads:
    def __init__(self, app):
        self.feed = controls_pi.Feed()
        self.pads = pad_core.Pads(self.feed, app)
        self.ours = False       # we turned the USB host on
        self.seen = -1
        self.tries = 0
        self.waited = 0         # ms without a pad
        self.last = {}          # a pad's id -> its last report

    def start(self):
        if usbhost is None or self.ours:
            return
        self.tries = TRIES
        self.waited = 0
        if not usbhost.active():
            power_cycle()
            usbhost.start()
            self.ours = True
        self.seen = -1

    def stop(self):
        for pid in list(self.last):
            self._gone(pid)
        if self.ours:
            self.ours = False
            usbhost.stop()

    def _gone(self, pid):
        self.last.pop(pid, None)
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
            for pid, d in now.items():
                if pid not in self.last:
                    self.last[pid] = b""
                    self.pads.add(pid, "%04x:%04x" % (d[2], d[3]))
        if self.last:
            self.waited = 0
        elif self.ours and self.tries:
            self.waited += ms
            if self.waited > TRY_MS:
                self.waited = 0
                self.tries -= 1
                if not usbhost.connected() and not usbhost.hid_devices():
                    power_cycle()
        for _ in range(40):             # (a pad can send 250 a second)
            got = usbhost.hid_read()
            if got is None:
                break
            pid, r = got
            if pid in self.last and r != self.last[pid] and len(r) >= 14:
                self._report(pid, r, self.last[pid])
                self.last[pid] = r
        self.pads.tick(ms / 1000)

    def _report(self, pid, r, old):
        pads = self.pads
        if r[4:14] != old[4:14]:
            lt, rt, lx, ly, rx, ry = struct.unpack("<BBhhhh", r[4:14])
            pads.axis(pid, "lefttrigger", lt / 255)
            pads.axis(pid, "righttrigger", rt / 255)
            pads.axis(pid, "leftx", max(-1.0, lx / 32767))
            pads.axis(pid, "lefty", max(-1.0, -ly / 32767))      # the pad's up is positive
            pads.axis(pid, "rightx", max(-1.0, rx / 32767))
            pads.axis(pid, "righty", max(-1.0, -ry / 32767))
        now = r[2] | r[3] << 8
        changed = now ^ (old[2] | old[3] << 8 if old else 0)
        if changed:
            for i in range(16):
                if changed >> i & 1 and _BITS[i]:
                    pads.button(pid, _BITS[i], bool(now >> i & 1))
