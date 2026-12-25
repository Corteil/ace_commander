"""pad_usb.py with a stand-in for the firmware's usbhost: reports in, the game's controls out."""
import importlib.util
import os
import struct
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
host = types.ModuleType("usbhost")
host.on, host.queue, host.devs, host.n = False, [], [], 0
host.active = lambda: host.on
host.start = lambda: setattr(host, "on", True)
host.stop = lambda: setattr(host, "on", False)
host.hid_changes = lambda: host.n
host.hid_devices = lambda: host.devs
host.connected = lambda: bool(host.devs)
host.hid_read = lambda: host.queue.pop(0) if host.queue else None
sys.modules["usbhost"] = host
leds = [True]               # how the badge sends its LEDs' data: True, in small pieces
sys.modules["esp32"] = types.SimpleNamespace(RMT=types.SimpleNamespace(
    bitstream_rmt=lambda *v: leds.__setitem__(slice(None), v or leds) or leds[0]))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, path))
    m = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


pkg = sys.modules["cockpit"] = types.ModuleType("cockpit")
pkg.__path__ = []
pkg.controls_pi = load("cockpit.controls_pi", "hosts/pi/controls_pi.py")
pkg.pad_core = load("cockpit.pad_core", "hosts/pi/pad_core.py")
pad_usb = load("cockpit.pad_usb", "hosts/hdmi/app/pad_usb.py")
Controls = load("controls", "controls.py").Controls


def report(buttons=0, lt=0, rt=0, lx=0, ly=0, rx=0, ry=0):
    return struct.pack("<BBHBBhhhh", 0, 20, buttons, lt, rt, lx, ly, rx, ry) + bytes(6)


class Game:
    over = False
    ejected = False
    autodock = False


class Ace:
    mode, paused, fsub, analog, game = "menu", False, None, None, Game()


ace, controls = Ace(), Controls()
p = pad_usb.UsbPads(lambda: ace)
p.feed.attach(controls)
p.start()
assert host.on and p.ours and leds == [False]
p.poll(20)
host.devs, host.n = [(1, 1, 5, 6, b""), (7, 3, 0x45e, 0x28e, b"")], 1
host.queue = [(1, bytes(8)), (7, report(1 << 12))]
p.poll(20)
assert controls.hit("confirm") and controls.held("C") and ace.analog is None
# a press and its release between two frames still count
controls.end_frame()
host.queue = [(7, report()), (7, report(1 << 13)), (7, report())]
p.poll(20)
assert controls.hit("cancel")
p.poll(50)
assert not controls.held("cancel") and not controls.held("C")
# contacts that bounce, on the way down and up, across frames: one press
hits = 0
for b in (1, 0, 1, 1, 1, 1, 0, 1, 0, 0, 0, 0):
    controls.end_frame()
    host.queue = [(7, report(b << 12))]
    p.poll(17)
    hits += controls.hit("confirm")
assert hits == 1 and not controls.held("C"), hits
# two real presses, 70 ms apart, are two
for b in (1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0):
    controls.end_frame()
    host.queue = [(7, report(b << 12))]
    p.poll(17)
    hits += controls.hit("confirm")
assert hits == 3, hits
# off the flight the left stick is the joystick: up is up
host.queue = [(7, report(ly=32767))]
p.poll(20)
assert controls.held("j_up") and not controls.held("j_down")
# flying: analogue, up on the right stick is a negative pitch, triggers fire
ace.mode = "flight"
host.queue = [(7, report(rt=255, ly=32767, rx=32767, ry=32767, lx=-32768))]
p.poll(20)
a = ace.analog
assert (a.roll, a.pitch, a.yaw, a.speed) == (1, -1, -1, 1), (a.roll, a.pitch, a.yaw, a.speed)
assert controls.held("k_SPACE") and not controls.held("j_up")
# unplugged with the trigger held: it lets go
host.devs, host.n = [], 2
p.poll(20)
assert not controls.held("k_SPACE") and ace.analog is None and not p.last
# lost: not said at once (a pad drops and comes back as it starts), nor for ever, nor once it is back
assert not p.lost()
p.poll(1600)
assert p.lost()
host.devs, host.n = [(9, 3, 0x45e, 0x28e, b"")], 21
p.poll(20)
assert not p.lost() and p.last
host.devs, host.n = [], 22
p.poll(20)
p.poll(5000)
assert p.lost()
p.poll(7000)
assert not p.lost()
p.stop()
assert not host.on and leds == [True]
# a pad with Nintendo's labels: the right-hand button (Xbox's B) is printed A, and chooses
assert p.names is pad_usb._BITS
real_open = open
pad_usb.open = lambda path: real_open(settings) if path.endswith("/pad.json") else real_open(path)
settings = os.path.join(tempfile.mkdtemp(), "pad.json")
with real_open(settings, "w") as f:
    f.write('{"labels": "nintendo"}')
ace.mode = "menu"
controls.clear()
n = pad_usb.UsbPads(lambda: ace)
n.feed.attach(controls)
n.start()
host.devs, host.n = [(8, 3, 0x45e, 0x28e, b"")], 3
host.queue = [(8, report(1 << 13))]
n.poll(20)
assert controls.held("confirm") and not controls.held("cancel")
host.queue = [(8, report(1 << 12))]
n.poll(20)
n.poll(50)          # (it lets go BOUNCE_MS later)
assert controls.held("cancel") and not controls.held("confirm")
# the log says what came and what the game was told
n.log = pad_usb.Log(n.feed)
host.queue = [(8, report())]
n.poll(20)
n.poll(50)
assert [x.split(": ", 1)[1] for x in n.log.lines] == ["pad: b up", "  game: up F"], n.log.lines
# the badge's setting, from the USB gamepad app: it goes before pad.json, and nonsense is ignored
badge = types.ModuleType("settings")
sys.modules["settings"] = badge
for saved, want in (("xbox", "a"), ("nintendo", "b"), (None, "b"), (5, "b")):
    badge.get = lambda key, default=None: saved if key == "gamepad_labels" else default
    assert pad_usb._names(pad_usb._settings())[12] == want, saved
settings = settings + ".none"       # no pad.json
badge.get = lambda key, default=None: "nintendo"
assert pad_usb._names(pad_usb._settings())[12] == "b"
badge.get = lambda key, default=None: None
assert pad_usb._names(pad_usb._settings()) == pad_usb._BITS
print("pad_usb.py: all passed")
