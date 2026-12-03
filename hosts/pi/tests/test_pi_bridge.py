"""The Pi's link through a USB ESP-NOW dongle (net_bridge.py, --bridge): frames both
ways, packets in pieces, resyncing after junk; and the Link on a pretend serial port
(a pty pair, wrapped as pyserial's Serial would be: PtyPort), the dongle's side played by
the test. Needs no hardware and no pyserial (build 204: without pyserial it used to hang).

    python3 hosts/pi/tests/test_pi_bridge.py
"""
import faulthandler
import fcntl
import os
import struct
import sys
import termios
import time

faulthandler.dump_traceback_later(60, exit=True)    # a hang fails the test, with where it was

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import net_bridge as nb     # noqa: E402
import envelope             # noqa: E402


def E(ident, msg):
    """A game packet ("AM" + msg) in the envelope, from player ident."""
    return envelope.wrap(ident, b"AM" + msg)

MAC = bytes(range(1, 7))

# a line, and lines out of a stream that comes in pieces, with the firmware's own
# prints between (as the 2024 badge's ESP-NOW Link app has)
f = nb.frame(MAC, b"POSE-1")
assert f == b">010203040506504f53452d31\n", f
fr = nb.Frames()
stream = (b"ESP-NOW: listener(s) present\r\n" + nb.frame(MAC, b"POSE-1", nb.IN)
          + b"<zz not hex\n<0102\n" + nb.frame(MAC, b"second", nb.IN) + b"ACE LINK\r\n"
          + nb.frame(MAC, b"", nb.IN))
for i in range(0, len(stream), 3):          # three bytes at a time
    fr.feed(stream[i:i + 3])
got = []
while True:
    x = fr.next()
    if x is None:
        break
    got.append(x)
assert got == [(MAC, b"POSE-1"), (MAC, b"second"), (MAC, b"")], got
assert b"\x03" not in nb.frame(MAC, bytes(range(256))[:nb.MAX]), "no Ctrl-C on the wire"
print("lines: in pieces, prints and bad lines skipped, empty packets, no Ctrl-C: ok")
try:
    nb.frame(MAC, bytes(nb.MAX + 1))
    raise AssertionError("too long")
except ValueError:
    pass
print("a packet over ESP-NOW's 250 bytes is refused: ok")

# the Link on a pty: the test is the dongle
import pty, tty     # noqa: E401,E402
master, slave = pty.openpty()
tty.setraw(slave)
tty.setraw(master)


class PtyPort:
    """The pty's far end as the Link uses a pyserial Serial (write, read, in_waiting,
    reset_input_buffer, close), so no pyserial is needed."""

    def __init__(self, fd):
        self.fd = fd
        os.set_blocking(fd, False)

    @property
    def in_waiting(self):
        return struct.unpack("i", fcntl.ioctl(self.fd, termios.FIONREAD, b"\0\0\0\0"))[0]

    def read(self, n):
        try:
            return os.read(self.fd, n)
        except BlockingIOError:
            return b""

    def write(self, data):
        return os.write(self.fd, data)

    def reset_input_buffer(self):
        termios.tcflush(self.fd, termios.TCIFLUSH)

    def close(self):
        os.close(self.fd)


# the dongle answers MAC_ASK with its address, which becomes the link's id; a badge's
# packet that arrives meanwhile is kept for recv()
import threading    # noqa: E402
DONGLE = b"\xf4\x12\xfa\x4e\x4d\xb0"


def dongle():
    got = b""
    while nb.frame(nb.MAC_ASK, b"") not in got:
        got += os.read(master, 100)
    os.write(master, nb.frame(MAC, E(MAC, b"early"), nb.IN) + nb.frame(nb.MAC_IS, DONGLE, nb.IN))


th = threading.Thread(target=dongle, daemon=True)     # (daemon: a failure can't leave it waiting)
th.start()
link = nb.Link(os.ttyname(slave), ser=PtyPort(slave))
th.join()
assert link.id == DONGLE, link.id
who, msg = link.recv()
assert who == MAC and bytes(msg) == b"AMearly", (who, msg)
os.write(master, nb.frame(nb.INFO_IS, b"\x06\x01", nb.IN))
time.sleep(0.05)
assert link.recv() == (None, None) and link.channel == 6 and link.found
print("id: the dongle's address; a packet meanwhile kept; INFO_IS gives channel 6: ok")
link.send(b"AMHELLO")
time.sleep(0.05)
out = os.read(master, 100)
assert out == nb.frame(nb.BROADCAST, envelope.wrap(DONGLE, b"AMHELLO")), out
print("send: in the envelope with the link's id, broadcast: ok")
link.wrote_t -= nb.QUIET_S + 0.1            # quiet for QUIET_S (a listener, the spectator)
link.recv()
time.sleep(0.05)
out = os.read(master, 100)
assert out == nb.frame(nb.INFO_ASK, b""), out
link.recv()
time.sleep(0.05)
os.set_blocking(master, False)
try:
    more = os.read(master, 100)
except BlockingIOError:
    more = b""
os.set_blocking(master, True)
assert more == b"", more
print("quiet for QUIET_S: INFO_ASK to the link (it shows COMPUTER: ONLINE), only then: ok")
os.write(master, nb.frame(MAC, E(MAC, b"from a badge"), nb.IN)[:7])     # half a frame
time.sleep(0.05)
assert link.recv() == (None, None), "not yet"
PC = b"\x09" * 6
os.write(master, nb.frame(MAC, E(MAC, b"from a badge"), nb.IN)[7:]
         + nb.frame(MAC, E(PC, b"relayed"), nb.IN)                       # another id, the same radio address
         + nb.frame(MAC, b"AM\x02old badge", nb.IN)                       # from before the envelope
         + nb.frame(MAC, E(DONGLE, b"echo"), nb.IN))                      # our own
time.sleep(0.05)
who, msg = link.recv()
assert who == MAC and bytes(msg) == b"AMfrom a badge", (who, msg)
who, msg = link.recv()
assert who == PC and bytes(msg) == b"AMrelayed", (who, msg)
assert link.recv() == (None, None), "the old one and our own skipped"
assert link.version_issues() == (1, 0), link.version_issues()
os.write(master, nb.frame(nb.MAC_ASK, b"") + b">>> \r\n" + nb.frame(MAC, E(MAC, b"after echo"), nb.IN))
time.sleep(0.05)
who, msg = link.recv()
assert who == MAC and bytes(msg) == b"AMafter echo", (who, msg)
print("build 196: a link at its REPL echoing our '>' lines: skipped: ok")
lines = [t for t, k in link.net_info()]
assert "CHANNEL: 6 (BADGES FOUND)" in lines and lines[0] == "LINK: BADGE LINK (USB)", lines
ser = link.ser
link.ser, link.lost_t = None, time.time()   # (the bridge restarted: being opened again)
lines = [t for t, k in link.net_info()]
assert "LINK RESTARTING: WAITING" in lines, lines
link.ser = ser
print("NETWORK INFO: the channel; LINK RESTARTING while the bridge is opened again: ok")
link.close()
os.close(master)
print("recv: the envelope's id is the sender, half frames waited for, old flagged, own skipped: ok")
# build 196: hosts/pi/espnow_bridge/ is espnow-bridge's own (tools/vendor.py --check)
import subprocess   # noqa: E402
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
VENDOR = os.path.join(os.path.dirname(REPO), "espnow-bridge", "tools", "vendor.py")
if os.path.exists(VENDOR):
    r = subprocess.run([sys.executable, VENDOR, os.path.dirname(HERE), "--check", "--host",
                        "--no-device"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    print("espnow_bridge/ is the library's own (vendor.py --check): ok")
else:
    print("skip: espnow_bridge/ against the library (no ../espnow-bridge checkout)")
print("ALL PI BRIDGE TESTS PASSED")
