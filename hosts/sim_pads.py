"""PC stand-ins for the pads the hosts take (hosts/i2c_pads.py), for their tests: an I2C
bus with an Adafruit Mini I2C Gamepad on it that answers as seesaw does, and a Qw/ST
Pad's read_buttons(). Written from Adafruit's and Pimoroni's sources; no code copied."""

PINS = {"X": 6, "Y": 2, "A": 5, "B": 1, "SELECT": 0, "START": 16}
NAMES = ("U", "D", "L", "R", "A", "B", "X", "Y", "+", "-")


class FakePad:
    """A Qw/ST Pad (or either pad, as a host sees its buttons), from the names held."""

    def __init__(self):
        self.down = set()

    def read_buttons(self):
        return {k: (k in self.down) for k in NAMES}


class SeesawBus:
    """An I2C bus with the gamepad: hold names in .down, push the stick with .x, .y
    (-1..1, right and up positive), and .plugged = False pulls it out."""

    def __init__(self, address=0x50, chip=0x87, product=5743):
        self.address = address
        self.chip = chip
        self.version = product << 16 | 1234
        self.down = set()
        self.x = self.y = 0.0
        self.plugged = True
        self.asked = None
        self.inputs = self.pulled = self.high = 0

    def scan(self):
        return [self.address] if self.plugged else []

    def _check(self, address):
        if not self.plugged or address != self.address:
            raise OSError(5)

    def writeto(self, address, data):
        self._check(address)
        data = bytes(data)
        if len(data) == 2:
            self.asked = data
            return
        assert len(data) == 6 and data[0] == 0x01, data
        mask = int.from_bytes(data[2:], "big")
        if data[1] == 0x03:
            self.inputs |= mask
        elif data[1] == 0x0B:
            self.pulled |= mask
        elif data[1] == 0x05:
            self.high |= mask
        else:
            raise AssertionError("an unexpected register: %r" % data)

    def readfrom_into(self, address, buf):
        self._check(address)
        a = self.asked
        self.asked = None
        assert a is not None, "read without asking"
        if a == b"\x00\x01":
            v = self.chip << 24
        elif a == b"\x00\x02":
            v = self.version
        elif a == b"\x01\x04":
            v = self.inputs & self.pulled & self.high     # let go: pulled high
            for n in self.down:
                v &= ~(1 << PINS[n])
        elif a[0] == 0x09 and a[1] - 0x07 in (14, 15):
            s = self.x if a[1] - 0x07 == 14 else self.y
            v = 1023 - max(0, min(1023, int(512 + s * 511)))
            assert len(buf) == 2
            buf[:] = v.to_bytes(2, "big")
            return
        else:
            raise AssertionError("an unexpected read: %r" % a)
        assert len(buf) == 4
        buf[:] = v.to_bytes(4, "big")
