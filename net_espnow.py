"""The badge's radio link for multiplayer (duel.py): ESP-NOW broadcast, no router.
Measured with tools/espnow_link.py (plans/MULTIPLAYER.md): ~5 ms each way, no
loss side by side, ~1% at 10 m through a door. All badges must be on one
Wi-Fi channel: one on a network uses that network's; one that isn't is set to
CHANNEL (and disconnected first, so it stops hunting for its network).

Since build 197 the radio itself is the espnow-bridge library's radio.Link
(espnow_bridge/ here, a copy: espnow-bridge's tools/vendor.py; tests/test_net_espnow.py
checks it). It came from this file (build 161: the firmware's ESP-NOW service paused
while we have the radio, power saving off, RXBUF applied by a restart, only whole
packets read by counting rx_packets, a buffer error recovered from: see its docstring).
This file adds the game's parts: the envelope round every packet (made once, no garbage
per packet), the sender's player id from it, other versions noted for UPDATE REQUIRED,
and the NETWORK INFO lines. recv() is read every frame by the game.
"""
from .espnow_bridge import radio
from .espnow_bridge.radio import CHANNEL, RXBUF, BROADCAST     # noqa: F401 (the tests read them)

VERSION = 0xA5          # the envelope (hosts/pi/envelope.py, build 175): VERSION, the sender's
                        # (0xA5 since build 238: eight players; 0xA4 build 219)
HEAD = 7                # 6-byte player id, the game's packet. The id, not the radio address,
FRESH_MS = 10000        # says who sent it. Other versions are noted for UPDATE REQUIRED


def open_env(r, mismatch, ids):
    """(sender's player id, packet) from an envelope (r: the radio's [address, data]),
    or None: another version of the game is noted in mismatch (address -> (ms, newer)).
    The id is bytes (the game compares and keeps it), kept in ids by radio address and
    made again only when it changes (a relaying Pi sends many players' from one address):
    no new bytes per packet."""
    msg = r[1]
    n = len(msg)
    if n >= HEAD + 2 and msg[0] == VERSION and msg[HEAD] == 0x41 and msg[HEAD + 1] == 0x4D:
        mac = r[0]
        ident = ids.get(mac)
        if ident is None or not _same(ident, msg):
            ident = bytes(memoryview(msg)[1:HEAD])
            ids[mac] = ident
        return ident, memoryview(msg)[HEAD:]
    newer = None
    if n >= 2 and msg[0] == 0x41 and msg[1] == 0x4D:            # "AM": from before the envelope
        newer = False
    elif n >= HEAD + 2 and 0xA0 <= msg[0] <= 0xAF and msg[HEAD] == 0x41 and msg[HEAD + 1] == 0x4D:
        newer = msg[0] > VERSION
    if newer is not None:
        import time
        mismatch[bytes(r[0])] = (time.ticks_ms(), newer)
    return None


def _same(ident, msg):
    for i in range(6):
        if ident[i] != msg[1 + i]:
            return False
    return True


def _hex(b):
    return ":".join("%02x" % x for x in b)


class Link(radio.Link):
    def __init__(self, channel=CHANNEL):
        self.mismatch = {}      # address -> (ms, newer): players on another version
        self.ids = {}           # radio address -> the player id last heard from it
        self.got = [None, None] # what recv() returns, reused: no tuple per packet
        self.views = {}         # packet length -> its view of the radio's buffer (below)
        self.buf = None         # ... which buffer they are of
        radio.Link.__init__(self, channel)
        self.out = bytearray(HEAD + 250)    # the envelope, made once
        self.out[0] = VERSION
        self.out[1:HEAD] = self.id

    def net_info(self):
        """The NETWORK INFO page's lines (ace._draw_netinfo): (text, kind), kind
        "ok", "warn" or "" (plain)."""
        import network
        sta = network.WLAN(network.STA_IF)
        try:
            ch = sta.config("channel")
        except Exception:
            ch = self.channel if self.e is not None else None
        lines = [("LINK: ESP-NOW (RADIO)", "ok"),
                 ("CHANNEL: %s" % ("?" if ch is None else ch), "")]
        if sta.isconnected():
            try:
                ssid = sta.config("ssid")
            except Exception:
                ssid = "?"
            lines.append(("WI-FI: " + str(ssid)[:16], "warn"))
            try:
                lines.append(("IP: " + sta.ifconfig()[0], ""))
            except Exception:
                pass
            lines.append(("OTHERS MUST BE ON CH %s" % ch, "warn"))
        else:
            lines.append(("WI-FI: NOT CONNECTED", ""))
        if self.id:
            lines.append(("YOU: " + _hex(self.id[3:]), ""))
        return lines

    def send(self, msg):
        if self.e is None:
            self._open()        # back after minimise
        n = len(msg)
        out = self.out          # the envelope, made once: no garbage per packet
        out[HEAD:HEAD + n] = msg
        try:
            self.e.send(BROADCAST, memoryview(out)[:HEAD + n], False)
        except OSError:
            self.fails += 1     # a full send queue: the next pose will do

    def recv(self):
        """(sender's player id, packet) or (None, None). The packet is a view of a buffer
        the radio reuses, and the pair itself is reused: read it (or copy what you keep)
        before the next recv(). Another version, or not the game's: skipped.

        No garbage per packet (build 198; it was ~50 bytes, and an empty read 32): the
        radio's irecv() gives the same buffer every time (espnow.ESPNow._data[1], whose
        length is set for each packet; its memory never moves), so the view past the
        envelope is made once for each packet length and kept (the game has a few); the
        id is kept by radio address (open_env); the pair is one list."""
        while True:
            r = radio.Link.recv(self)
            if r[0] is None:
                return r
            msg = r[1]
            n = len(msg)
            if not (n >= HEAD + 2 and msg[0] == VERSION and msg[HEAD] == 0x41
                    and msg[HEAD + 1] == 0x4D):
                open_env(r, self.mismatch, self.ids)    # another version is noted
                continue
            mac = r[0]
            ident = self.ids.get(mac)
            if ident is None or not _same(ident, msg):
                ident = bytes(memoryview(msg)[1:HEAD])
                self.ids[mac] = ident
            if msg is not self.buf:     # (another buffer: views of the old one are no use)
                self.buf = msg
                self.views = {}
            v = self.views.get(n)
            if v is None:
                v = memoryview(msg)[HEAD:]
                if len(self.views) < 32:
                    self.views[n] = v
            got = self.got
            got[0] = ident
            got[1] = v
            return got

    def version_issues(self):
        """(older, newer): players heard lately on another version of the game."""
        import time
        now = time.ticks_ms()
        live = [nw for t, nw in self.mismatch.values() if time.ticks_diff(now, t) < FRESH_MS]
        return sum(1 for x in live if not x), sum(1 for x in live if x)
