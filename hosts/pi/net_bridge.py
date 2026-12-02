"""The Pi's radio link through a badge or dongle on USB (run.py --bridge [DEVICE]): a
2024 badge running the ESP-NOW Link app (Corteil/tildagon-espnow-link), or an ESP32 with
MicroPython running espnow-bridge's dongle (Corteil/espnow-bridge, `dongle/`: an M5Stack
AtomS3 Lite; it was tools/bridge/ here until build 196), passes the game's packets between
ESP-NOW and USB serial, so a Pi, a PC or the CardputerZero plays with badges
(plans/MULTIPLAYER.md, "the Pi on ESP-NOW through a bridge").

Since build 196 the USB side is the espnow-bridge library's host.Link (espnow_bridge/
here, a copy: espnow-bridge's `tools/vendor.py hosts/pi --host --no-device`; the tests
check it with --check). It finds the bridge, speaks the line protocol (hex lines, ">" out,
"<" in, MAC_ASK / INFO_ASK), asks INFO when quiet (so the link shows COMPUTER: ONLINE for
a computer that only listens, the spectator), and opens the port again when the bridge
restarts. This file adds the game's parts: the envelope (envelope.py) round every packet,
the version check, and the NETWORK INFO lines.

The same interface as net_udp.Link and the badge's net_espnow.Link: id, send(bytes),
recv() -> (sender, bytes) or (None, None), close(). id is the link's radio address,
what the badges see this player's packets come from (a random id if nothing answers).
The sender is the player id in the packet's envelope, not the radio address.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import envelope                                                     # noqa: E402
from espnow_bridge import host                                      # noqa: E402
from espnow_bridge.protocol import (ADDR, BROADCAST, MAC_ASK, MAC_IS, INFO_ASK,  # noqa: E402,F401
                                    INFO_IS, STOP, MAX, OUT, IN, frame)
from espnow_bridge.host import Frames, QUIET_S, ESPRESSIF, TILDAGON  # noqa: E402,F401


def find_dongle():
    """The link's serial port, or None: the first port (Espressif's, then the badges')
    whose program answers MAC_ASK: ESP-NOW Link or espnow-bridge's dongle. Linux,
    Windows and macOS alike (pyserial's list)."""
    return host.find_link()


class Link(host.Link):
    def __init__(self, device="auto", baud=115200, ser=None):
        if device in (None, "auto") and ser is None:
            device = find_dongle()
            if device is None:
                raise OSError("no link found: start ESP-NOW Link on a badge (or a bridge dongle)")
        self.mismatch = envelope.Mismatch()
        host.Link.__init__(self, device, baud, ser)

    def send(self, msg):
        self.send_raw(envelope.wrap(self.id, msg))

    def send_raw(self, data):
        """A whole envelope onto the radio, as it is (net_relay passes others' on)."""
        host.Link.send(self, data)

    def recv_raw(self):
        """(radio address, data) for the next packet heard, or None. Quiet for QUIET_S:
        asks the link its channel (it goes no further than the link)."""
        addr, msg = host.Link.recv(self)
        return None if addr is None else (addr, msg)

    def recv(self):
        """(sender's player id, packet) from the envelope; another version is noted."""
        while True:
            f = self.recv_raw()
            if f is None:
                return None, None
            who, msg = envelope.open_(f[0], f[1], self.mismatch)
            if who is None or who == self.id:
                continue
            return who, msg

    def version_issues(self):
        return self.mismatch.issues()

    def net_info(self):
        """The NETWORK INFO page's lines: (text, kind), kind "ok", "warn" or "". Asks
        the link its channel again, for the next time (the answer comes in recv)."""
        self.info()
        if self.ser is None:            # the bridge restarted: opening it again
            ch = ("LINK RESTARTING: WAITING", "warn")
        elif self.channel is None:
            ch = ("CHANNEL: ASKING THE LINK", "warn")
        elif self.channel == 0:         # the link's radio won't start
            ch = ("NO ESP-NOW ON THE LINK", "warn")
        elif self.found:
            ch = ("CHANNEL: %d (BADGES FOUND)" % self.channel, "ok")
        else:
            ch = ("CHANNEL: %d HUNTING" % self.channel, "warn")
        return [("LINK: BADGE LINK (USB)", "ok"),
                ("PORT: " + os.path.basename(os.path.realpath(self.device))[:20], ""),
                ch,
                ("YOU: " + ":".join("%02x" % x for x in self.id[3:]), "")]
