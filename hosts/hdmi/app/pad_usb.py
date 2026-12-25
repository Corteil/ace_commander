"""A wired gamepad in the badge's second USB socket (J8), for the cockpit: pads that speak the
Xbox 360 protocol (firmware with usbhost and its gamepad driver). What each control does is
pad_core.py's, the Pi's. While this is on, the badge is not a USB device: no REPL on J7."""
import struct

try:
    import usbhost
except ImportError:         # firmware without it: no pad
    usbhost = None

from . import controls_pi, pad_core

PAD = 3                     # usbhost.hid_devices()'s kind
_BITS = ("dpup", "dpdown", "dpleft", "dpright", "start", "back", "leftstick", "rightstick",
         "leftshoulder", "rightshoulder", "guide", None, "a", "b", "x", "y")


class UsbPads:
    def __init__(self, app):
        self.feed = controls_pi.Feed()
        self.pads = pad_core.Pads(self.feed, app)
        self.ours = False       # we turned the USB host on
        self.seen = -1
        self.last = {}          # a pad's id -> its last report

    def start(self):
        if usbhost is None or self.ours:
            return
        if not usbhost.active():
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
