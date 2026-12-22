"""The Presto host on a PC: the real game through host_presto on stand-ins for its firmware
(sim_presto) and both pads (hosts/sim_pads). Frames go in hosts/presto/tests/shots/."""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PRESTO = os.path.dirname(HERE)
HOSTS = os.path.dirname(PRESTO)
REPO = os.path.dirname(HOSTS)
for p in (HERE, PRESTO, os.path.join(HOSTS, "tufty"), HOSTS, os.path.dirname(REPO)):
    sys.path.insert(0, p)
SHOTS = os.path.join(HERE, "shots")
os.makedirs(SHOTS, exist_ok=True)
# the game package without its PC __init__ (it imports ace before the host has set config)
spec = importlib.util.find_spec("ace_commander")
sys.modules["ace_commander"] = importlib.util.module_from_spec(spec)

import controls_tufty       # noqa: E402
import host_presto          # noqa: E402
import i2c_pads             # noqa: E402
import platform_presto      # noqa: E402
import sim_presto           # noqa: E402
import sound_presto         # noqa: E402
from sim_pads import FakePad, SeesawBus     # noqa: E402

DATA = tempfile.mkdtemp(prefix="ace_presto_")
presto = sim_presto.Presto()
gfx = presto.display
port = [None]           # what is plugged into the Qw/ST port
buzz = sim_presto.Buzzer()
h = host_presto.Host(presto, lambda: port[0], sound_presto.PrestoBuzzer(buzz), DATA)


def frames(n=1):
    for _ in range(n):
        h.last -= 40            # pretend 40 ms passed
        if h.looked is not None:
            h.looked -= 40
        assert h.update() is False


def press(pad, name, n=2):
    pad.down.add(name)
    frames(2)
    pad.down.discard(name)
    frames(n)


def shot(name):
    gfx.img.resize((480, 480), 0).save(os.path.join(SHOTS, name + ".png"))


def lit(x0, y0, x1, y1):
    px = gfx.img.load()
    return sum(px[x, y] != (0, 0, 0) for y in range(y0, y1, 2) for x in range(x0, x1, 2))


# ---- the loading screen, with nothing plugged in
frames(3)
assert h.app is None and h.done == 3 and lit(40, 10, 200, 60) > 50, "the name while loading"
shot("presto_loading")
frames(len(host_presto.STEPS) - 3)
assert h.error is None and h.loaded is not None and h.app is None, h.error
import host_tufty           # noqa: E402  (after the game, which it doesn't import)
assert host_presto.STEPS == host_tufty.STEPS, "the same modules in the same order as the Tufty"
h.t_load -= host_presto.LOAD_HOLD
frames(1)
a = h.app
assert a is not None and isinstance(a.platform, platform_presto.Platform)
assert "PLUG IN A PAD" in gfx.texts, gfx.texts
shot("presto_no_pad")
print("Presto: loads, and asks for a pad with none plugged in: ok")

# ---- a Qw/ST Pad plugged in: the whole game
port[0] = pad = FakePad()
frames(14)
assert h.pad is pad and "PLUG IN A PAD" not in gfx.texts, "found within LOOK_EVERY"
assert "NEW COMMANDER" in a.choices() and "COMBAT PRACTICE" in a.choices()
assert "MULTIPLAYER" not in a.choices(), "no radio here"
shot("presto_title")
press(pad, "D")
assert a.menu == 1
a.menu = a.choices().index("NEW COMMANDER")
press(pad, "A")
press(pad, "A")
assert a.mode == "docked", a.mode
# (commander_elite.json when the Elite data files are here, else commander.json)
SAVE = os.path.basename(sys.modules["ace_commander.ace"].SAVE_PATH)
assert os.path.exists(os.path.join(DATA, SAVE)), "saved in the data folder"
shot("presto_docked")
for i, tab in enumerate(("MARKET", "EQUIP SHIP", "GALACTIC CHART", "LOCAL CHART", "SYSTEM DATA")):
    a.dock.open(tab)
    frames(2)
    shot("presto_" + tab.lower().replace(" ", "_"))
a.dock.open("GALACTIC CHART")
press(pad, "A")
press(pad, "Y")             # the search: the letter picker
d = a.tdialog
assert d is not None and d is a.platform.dialog
press(pad, "U")             # B
press(pad, "A")
assert d.text == "B", d.text
assert d.hints == controls_tufty.PAD_TYPING_HINTS
shot("presto_find")
pad.down.add("+")
frames(4)
assert a.tdialog is None and a.mode == "docked", "the + that closed it doesn't launch"
pad.down.discard("+")
frames(2)
a.dock.open("STATUS")
press(pad, "+")
for _ in range(300):
    frames(1)
    if a.mode == "flight":
        break
assert a.mode == "flight", a.mode
shot("presto_launched")
g = a.game
g.spawn_t = g.rock_t = g.encounter_t = 1e9
s = g.speed
pad.down.add("Y")
frames(8)
pad.down.discard("Y")
assert g.speed < s, "Y: slower"
pad.down.add("U")
frames(3)
pad.down.discard("U")
assert g.stick_pitch != 0 and a.analog is None, "the D-pad steers"
frames(1)
g._hurt(10.0)
frames(1)
assert all(l[0] > 100 and l[1] == 0 for l in presto.leds), presto.leds
shot("presto_hit")
frames(20)
assert all(l[0] == 0 for l in presto.leds)
a.platform.leds_each([0, 255] + [0] * 11, (255, 255, 255))
assert presto.leds[3] == (255, 255, 255) and sum(l != (0, 0, 0) for l in presto.leds) == 1, "LED 1: top middle"
assert sorted(n for b in platform_presto.BACK for n in b) == list(range(1, 13)), "every ring LED shown once"
for i, angle in enumerate((-45, 0, 45, 90, 135, 180, 225)):     # and on the nearest
    for n in platform_presto.BACK[i]:
        ring = sys.modules["ace_commander.ace"].LED_ANGLE1 - 30 * (n - 1)
        assert abs((ring - angle + 180) % 360 - 180) <= 35, (i, n)
a.platform.leds_release()
print("Presto with a Qw/ST Pad: title, docked, search, launch, flight, back LEDs: ok")

# ---- sound
buzz.tones.clear()
g.sfx("explode")
frames(3)
assert any(f >= 50 and v > 0 for f, v in buzz.tones), buzz.tones
b = h.buzzer
b.vol = b.volume = 1
b._tone(440, 10)
quiet = buzz.tones[-1][1]
b.set_volume(11)
b.vol = b.volume
b._tone(440, 10)
assert 0 < quiet < buzz.tones[-1][1] == 0.5, "VOLUME"
assert any(i.startswith("SOUND: ") for i in a._settings(False)), "on Options"
a.platform.sound_stop()
assert buzz.tones[-1][0] == 0

# ---- pulled out in flight: the game waits; an Adafruit pad takes over
port[0] = None
h.pad = None
frames(2)
t = g.time
frames(5)
assert g.time == t and "PLUG IN A PAD" in gfx.texts, "the game waits"
shot("presto_unplugged")
bus = SeesawBus()
port[0] = i2c_pads.open_pad(bus)
frames(14)
assert g.time > t and h.labels["A"] == "START" and h.labels["B"] == "SELECT", h.labels
bus.x = 0.45                        # part way: the stick steers, and more gently than all the way
frames(6)
part = g.stick_roll
bus.x = 1.0
frames(12)
assert 0 < part < g.stick_roll, (part, g.stick_roll)
bus.x = 0.0
frames(12)
assert abs(g.stick_roll) < 0.05
press(bus, "START")
assert a.paused, "START: the pause menu"
bus.y = -1.0
frames(2)
assert a.analog is None, "off the flight the stick is a D-pad"
bus.y = 0.0
frames(2)
shot("presto_paused")
press(bus, "START")
assert not a.paused
bus.plugged = False
frames(2)
assert h.pad is None and "PLUG IN A PAD" in gfx.texts, "unplugged: seen on the next frame"
bus.plugged = True
frames(14)
assert h.pad is port[0]
print("Presto with an Adafruit gamepad: analogue steering, START, unplugging: ok")

# ---- combat practice, and leaving
a.mode = "menu"
a.menu = a.choices().index("COMBAT PRACTICE")
frames(2)
press(bus, "A")
press(bus, "A")
assert a.mode == "flight" and not a.career
frames(60)
shot("presto_practice")
a.mode = "menu"
frames(2)
bus.down.add("X")                   # the badge's F on the title: leave
h.last -= 40
left = h.update() or h.update()
assert left is True, "X leaves"
h.close()
assert presto.leds == [(0, 0, 0)] * 7 and buzz.tones[-1][0] == 0 and lit(0, 0, 240, 240) == 0
print("ALL PRESTO HOST TESTS PASSED")
