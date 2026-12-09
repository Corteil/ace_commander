"""SHIP FILL (build 247): a ship's hiding fill black, or dim (FILL_DIM of its own colour);
kept in pi.json, switched in OPTIONS > DISPLAY, by T in the views and by --fill.

    python3 hosts/pi/tests/test_pi_fill.py
"""
import os
import random
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PI))
sys.path.insert(0, PI)
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.dirname(REPO))

import badge_stubs as bs     # noqa: E402

bs.install()
import ace_commander         # noqa: E402
from ace_commander import cockpit, game     # noqa: E402
import fill_pref             # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


class Rec:
    """A ctx that notes the colour each fill is drawn in."""
    CENTER = LEFT = RIGHT = MIDDLE = "x"

    def __init__(self):
        self.col = None
        self.fills = []
        self.lines = 0
        self.line_width = 1

    def rgb(self, r, g, b):
        self.col = (r, g, b)
        return self

    def rgba(self, *a):
        return self

    def begin_path(self):
        return self

    def move_to(self, x, y):
        return self

    def line_to(self, x, y):
        self.lines += 1
        return self

    def stroke(self):
        return self

    def fill(self):
        self.fills.append(self.col)
        return self

    def rectangle(self, *a):
        return self

    def arc(self, *a):
        return self

    def __getattr__(self, name):
        return lambda *a, **k: self


def ship_at(z):
    random.seed(1)
    g = game.Game(ace_commander.ace.SHIPS)
    name = "COBRA MK III" if "COBRA MK III" in g.types else next(iter(g.types))
    return game.Obj(g.types[name], "player", 0.0, 0.0, float(z))


def hull_fills(tint):
    cockpit.FILL_TINT = tint
    c = Rec()
    cockpit.draw_ship(c, ship_at(900), None, 0, True)
    return [f for f in c.fills if f is not None]


try:
    black = hull_fills(0.0)
    check("black: the hiding fill is black", black and all(f == (0, 0, 0) for f in black), black)
    dim = hull_fills(cockpit.FILL_DIM)
    want = tuple(c * cockpit.FILL_DIM for c in cockpit.COLOUR["player"])
    check("dim: a share of the ship's own colour", dim and any(
        all(abs(a - b) < 1e-9 for a, b in zip(f, want)) for f in dim), (dim, want))
    check("dim: same number of fills as black", len(dim) == len(black), (len(dim), len(black)))
    check("dim: darker than the lines (never as bright)", all(max(f) < 0.5 for f in dim), dim)
finally:
    cockpit.FILL_TINT = 0.0

# ---- the setting, kept next to the other pi.json settings
d = tempfile.mkdtemp()
fill_pref.update(d, layout="elite", hd=True)
check("update keeps the other settings", fill_pref.read(d) == {"layout": "elite", "hd": True})
check("not dim to begin with", not fill_pref.is_dim(d))
check("toggle -> dim, kept", fill_pref.toggle(cockpit, d) and fill_pref.is_dim(d)
      and cockpit.FILL_TINT == cockpit.FILL_DIM and fill_pref.read(d)["layout"] == "elite")
check("label says DIM", fill_pref.label(cockpit) == "SHIP FILL: DIM")
check("toggle again -> black", not fill_pref.toggle(cockpit, d) and not fill_pref.is_dim(d)
      and cockpit.FILL_TINT == 0.0 and fill_pref.label(cockpit) == "SHIP FILL: BLACK")
check("an unreadable pi.json is just black", not fill_pref.is_dim(tempfile.mkdtemp()))

# ---- the game's OPTIONS > DISPLAY line, and a restart remembers it
import run  # noqa: E402

sd = tempfile.mkdtemp()
h = run.Host(2, False, save_dir=sd)
labels = [l for l, _ in h.option_lines()]
check("OPTIONS > DISPLAY has SHIP FILL: BLACK", "SHIP FILL: BLACK" in labels, labels)
h.toggle_fill()
labels = [l for l, _ in h.option_lines()]
check("choosing it makes DIM", "SHIP FILL: DIM" in labels and cockpit.FILL_TINT > 0, labels)
h.toggle_hd()
check("another setting saved after it keeps it", fill_pref.is_dim(sd))
h2 = run.Host(2, False, save_dir=sd)
check("a new run starts DIM", cockpit.FILL_TINT > 0)
h3 = run.Host(2, False, save_dir=sd, fill_dim=False)
check("--fill black beats the kept setting for the run", cockpit.FILL_TINT == 0.0)
cockpit.FILL_TINT = 0.0

print("ALL PI FILL TESTS PASSED" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
