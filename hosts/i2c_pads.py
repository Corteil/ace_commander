"""Game pads on a host's Qw/ST (Qwiic, STEMMA QT) port, shared by the Tufty and the
Presto (each build copies this file in): a Pimoroni Qw/ST Pad, or an Adafruit Mini
I2C Gamepad with seesaw (product 5743). open_pad(i2c) finds either.

Both answer read_buttons() as Pimoroni's qwstpad does: {"U", "D", "L", "R", "A", "B",
"X", "Y", "+", "-": held}, so a host's maps and hints work with either. On the
Adafruit pad START is "+", SELECT is "-", and the stick is the D-pad; it also has
steer(): the stick as analogue flight controls (ace.AceCommander.analog), which the
hosts use while flying.

The seesaw protocol (from Adafruit's Adafruit_Seesaw library, MIT; written here for
MicroPython, no code copied): write [module, register], wait, read big-endian. The
stick is 10 bits each way, turned over as Adafruit's own example does (1023 - value):
then right and up are the high ends. The pad's buttons pull their pins low.
"""
import time

try:
    _sleep_us = time.sleep_us
except AttributeError:      # a PC (the tests)
    def _sleep_us(us):
        pass

QWST_ADDRESSES = (0x21, 0x23, 0x25, 0x27)
SEESAW_ADDRESSES = (0x50, 0x51, 0x52, 0x53)     # 0x50, and with its A0 / A1 jumpers cut
SEESAW_IDS = (0x84, 0x85, 0x86, 0x87, 0x88, 0x89)   # the ATtiny chips seesaw runs on
PRODUCT = 5743              # the pad's product number, in the top half of its version

_PINS = (("X", 6), ("Y", 2), ("A", 5), ("B", 1), ("-", 0), ("+", 16))
_MASK = 0
for _n, _p in _PINS:
    _MASK |= 1 << _p
_STICK_X, _STICK_Y = 14, 15
_BUTTON_WAIT = 250          # us from asking to reading: Adafruit's Arduino library's times
_ADC_WAIT = 500
PRESS = 0.5                 # the stick this far over counts as the D-pad
DEAD = 0.15                 # and this near the middle as let go, when steering


class Steer:
    """What the game reads (AceCommander.analog): roll, pitch, yaw -1..1 (pitch as the
    joystick: negative is up), speed None (the buttons change it)."""

    def __init__(self):
        self.roll = self.pitch = self.yaw = 0.0
        self.speed = None


def _shape(v):
    """The dead zone taken out, and gentler near the middle."""
    a = -v if v < 0 else v
    if a <= DEAD:
        return 0.0
    a = (a - DEAD) / (1.0 - DEAD)
    if a > 1.0:
        a = 1.0
    a *= a
    return -a if v < 0 else a


class SeesawPad:
    names = {"+": "START", "-": "SELECT"}   # what the pad calls qwstpad's names (named())

    def __init__(self, i2c, address=0x50):
        """Raises OSError if it doesn't answer, ValueError if it isn't this pad."""
        self.i2c = i2c
        self.address = address
        self.ask = bytearray(2)
        self.buf4 = bytearray(4)
        self.buf2 = bytearray(2)
        if self._read(0x00, 0x01, self.buf4, _BUTTON_WAIT)[0] not in SEESAW_IDS:
            raise ValueError("not a seesaw")
        v = self._read(0x00, 0x02, self.buf4, _BUTTON_WAIT)
        if (v[0] << 8 | v[1]) != PRODUCT:
            raise ValueError("not the gamepad")
        mask = bytes([(_MASK >> s) & 255 for s in (24, 16, 8, 0)])
        for reg in (0x03, 0x0B, 0x05):      # the buttons' pins: inputs, pulled, up
            i2c.writeto(address, bytes([0x01, reg]) + mask)
        self.x = self.y = 0.0       # the stick, -1..1: right and up are positive
        self.held = {}
        self._steer = Steer()

    def _read(self, module, reg, buf, wait):
        self.ask[0] = module
        self.ask[1] = reg
        self.i2c.writeto(self.address, self.ask)
        _sleep_us(wait)
        self.i2c.readfrom_into(self.address, buf)
        return buf

    def _axis(self, pin):
        b = self._read(0x09, 0x07 + pin, self.buf2, _ADC_WAIT)
        v = 1023 - (b[0] << 8 | b[1])
        return max(-1.0, min(1.0, (v - 512) / 511))

    def read_buttons(self):
        """The buttons and the stick now (about 2 ms). Raises OSError if unplugged."""
        b = self._read(0x01, 0x04, self.buf4, _BUTTON_WAIT)
        low = b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]
        h = self.held
        for name, pin in _PINS:
            h[name] = not (low >> pin) & 1
        self.x = x = self._axis(_STICK_X)
        self.y = y = self._axis(_STICK_Y)
        h["L"] = x < -PRESS
        h["R"] = x > PRESS
        h["U"] = y > PRESS
        h["D"] = y < -PRESS
        return h

    def steer(self):
        """The stick as last read, for AceCommander.analog."""
        s = self._steer
        s.roll = _shape(self.x)
        s.pitch = -_shape(self.y)
        return s


def open_pad(i2c):
    """The pad on this bus, or None. (Any other chip at a pad's address is left be.)"""
    try:
        found = i2c.scan()
    except Exception:
        return None
    for a in QWST_ADDRESSES:
        if a in found:
            try:
                import qwstpad      # in Pimoroni's firmware
                return qwstpad.QwSTPad(i2c, a)
            except Exception:
                pass
    for a in SEESAW_ADDRESSES:
        if a in found:
            try:
                return SeesawPad(i2c, a)
            except Exception:
                pass
    return None


def named(labels, pad):
    """A host's hint labels ({"A": "+", ...}) or hint lines (a tuple of strings) with the
    buttons called what this pad has printed on it. The same object for a Qw/ST Pad."""
    names = getattr(pad, "names", None)
    if not names:
        return labels
    if isinstance(labels, dict):
        return {k: names.get(v, v) for k, v in labels.items()}
    return tuple([_words(s, names) for s in labels])


def _words(s, names):
    return " ".join([names.get(w, w) for w in s.split(" ")])


def steering(app, screens):
    """True while a stick should fly the ship: in flight, not paused, no screen up (there
    the stick moves the screen's cursor, as a D-pad does). screens: fit_core.SCREENS."""
    return (app is not None and app.mode == "flight" and not app.paused
            and app.fsub not in screens)
