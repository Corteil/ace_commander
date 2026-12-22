"""hosts/i2c_pads.py: the Adafruit Mini I2C Gamepad's driver on a stand-in that answers as
seesaw does (hosts/sim_pads.py), and finding either pad on the Qw/ST port."""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hosts"))
import i2c_pads     # noqa: E402
from sim_pads import NAMES, PINS, SeesawBus     # noqa: E402

bus = SeesawBus()
pad = i2c_pads.open_pad(bus)
assert isinstance(pad, i2c_pads.SeesawPad) and pad.address == 0x50
want = 0
for p in PINS.values():
    want |= 1 << p
assert bus.inputs == bus.pulled == bus.high == want, "every button's pin an input, pulled up"
assert not any(pad.read_buttons().values()) and set(pad.read_buttons()) == set(NAMES), "qwstpad's names"
for name in PINS:
    bus.down = {name}
    got = [k for k, v in pad.read_buttons().items() if v]
    assert got == [{"START": "+", "SELECT": "-"}.get(name, name)], (name, got)
bus.down = set()
for x, y, name in ((1, 0, "R"), (-1, 0, "L"), (0, 1, "U"), (0, -1, "D")):
    bus.x, bus.y = x, y
    assert [k for k, v in pad.read_buttons().items() if v] == [name], name
bus.x, bus.y = 1, 1
b = pad.read_buttons()
assert b["R"] and b["U"], "a diagonal is both"
s = pad.steer()
assert s.roll > 0.95 and s.pitch < -0.95 and s.speed is None and s.yaw == 0, "up is negative pitch, as the joystick"
bus.x, bus.y = 0.1, -0.1
pad.read_buttons()
s = pad.steer()
assert s.roll == 0 and s.pitch == 0, "the dead zone"
bus.x = 0.45
assert not pad.read_buttons()["R"] and 0 < pad.steer().roll < 0.3, "half over: a gentle roll, no D-pad"
bus.plugged = False
try:
    pad.read_buttons()
    raise AssertionError("unplugged should raise")
except OSError:
    pass
assert i2c_pads.open_pad(bus) is None
assert i2c_pads.open_pad(SeesawBus(address=0x52)).address == 0x52, "its address jumpers"
assert i2c_pads.open_pad(SeesawBus(product=4991)) is None, "another seesaw board is not the pad"
assert i2c_pads.open_pad(SeesawBus(chip=0x12)) is None, "nor another chip at its address"


class Both(SeesawBus):
    def scan(self):
        return [0x21, 0x50]


q = types.ModuleType("qwstpad")
q.QwSTPad = lambda i2c, address: ("qwst", address)
sys.modules["qwstpad"] = q
assert i2c_pads.open_pad(Both()) == ("qwst", 0x21), "the Qw/ST Pad first"
del sys.modules["qwstpad"]
assert i2c_pads.named({"A": "+", "C": "A"}, pad) == {"A": "START", "C": "A"}
assert i2c_pads.named(("B back   + done",), pad) == ("B back   START done",)
labels = {"A": "+"}
assert i2c_pads.named(labels, object()) is labels, "the Qw/ST Pad's names are the maps' own"
print("Adafruit Mini I2C Gamepad: buttons, stick, unplugging, hint names; either pad found: ok")
