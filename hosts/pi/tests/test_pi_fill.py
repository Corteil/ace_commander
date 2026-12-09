"""SHIP FILL (builds 247, 248): every ship, rock, station and ring (a see-through band) filled
black or dim (FILL_DIM of its own colour), or off; kept in pi.json, switched in OPTIONS >
DISPLAY, by T in the views and by --fill.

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
from ace_commander import cockpit, game, duel     # noqa: E402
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
        self.polys = []
        self.path = []
        self.lines = 0
        self.line_width = 1

    def rgb(self, r, g, b):
        self.col = (r, g, b)
        return self

    def rgba(self, *a):
        return self

    def begin_path(self):
        self.path = []
        return self

    def move_to(self, x, y):
        self.path.append((x, y))
        return self

    def line_to(self, x, y):
        self.lines += 1
        self.path.append((x, y))
        return self

    def stroke(self):
        return self

    def fill(self):
        self.fills.append(self.col)
        self.polys.append(list(self.path))
        return self

    def rectangle(self, *a):
        return self

    def arc(self, *a):
        return self

    def __getattr__(self, name):
        return lambda *a, **k: self


def new_game():
    random.seed(1)
    return game.Game(ace_commander.ace.SHIPS)


def ship_at(z, kind="player"):
    g = new_game()
    name = "COBRA MK III" if "COBRA MK III" in g.types else next(iter(g.types))
    return game.Obj(g.types[name], kind, 0.0, 0.0, float(z))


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


def obj_fills(o, mode, hd=False):
    fill_pref.apply(cockpit, mode)
    try:
        c = Rec()
        cockpit._draw_obj(c, new_game(), o)
        return [f for f in c.fills if f is not None]
    finally:
        fill_pref.apply(cockpit, "off")


# ---- every kind of object, by mode
check("a ship: filled in black / dim, not off",
      len(obj_fills(ship_at(900), "black")) >= 1 and len(obj_fills(ship_at(900), "dim")) >= 1
      and not obj_fills(ship_at(900), "off"))
rock = ship_at(900, "rock")
check("a rock: filled when on", len(obj_fills(rock, "black")) >= 1 and not obj_fills(rock, "off"))
ring = game.Obj(duel.ring_blueprint(), "mark", 0.0, 0.0, 1500.0)
rb, rd, ro = obj_fills(ring, "black"), obj_fills(ring, "dim"), obj_fills(ring, "off")
check("a ring: a band of 12 pieces (not a disc), black / dim", len(rb) == 12 and len(rd) == 12, (len(rb), len(rd)))
check("a ring: not filled when off", not ro)
check("a ring: dim pieces are its colour dimmed",
      all(max(f) <= max(cockpit.COLOUR["mark"]) * cockpit.FILL_DIM + 1e-9 for f in rd), rd[:1])
def covers(poly, x, y):
    """Is (x, y) inside the convex polygon poly?"""
    sgn = 0
    for i in range(len(poly)):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % len(poly)]
        c = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if c:
            if sgn and (c > 0) != (sgn > 0):
                return False
            sgn = 1 if c > 0 else -1
    return True


fill_pref.apply(cockpit, "black")
cr = Rec()
cockpit._draw_obj(cr, new_game(), ring)
fill_pref.apply(cockpit, "off")
check("a ring's hole is not covered: no piece of the band holds the middle of the view",
      len(cr.polys) == 12 and not any(covers(p, 0, 0) for p in cr.polys)
      and any(covers(p, 0, -cockpit.IFOCAL * 440 // 1500) or covers(p, 0, cockpit.IFOCAL * 440 // 1500)
              or covers(p, cockpit.IFOCAL * 440 // 1500, 0) for p in cr.polys), len(cr.polys))

# the station (_draw_space): filled over its own lines when on, even with nothing behind it
g = new_game()
g.enter(5000, "CORIOLIS", "arrive", 3)
g.space.station.x = g.space.station.y = 0.0     # close and ahead (far off it is a dot: no fill)
g.space.station.z = 1500.0
g.space.pz = g.space.sz = -1.0e7      # planet and sun behind you: nothing behind the station
cs = {}
for m in ("off", "black"):
    fill_pref.apply(cockpit, m)
    c = Rec()
    cockpit._draw_space(c, g.space, cockpit.WIRE_MIN, g)
    cs[m] = len(c.fills)
fill_pref.apply(cockpit, "off")
check("the station: a fill more when on", cs["black"] > cs["off"], cs)

# ---- the field's small rocks fill too once they are drawn as lines
check("modes set the cockpit's switches",
      (fill_pref.apply(cockpit, "dim"), cockpit.SOLID_SHIPS and cockpit.FILL_RINGS
       and cockpit.FILL_SMALL_ROCKS and cockpit.FILL_TINT > 0)[1]
      and (fill_pref.apply(cockpit, "off"), not (cockpit.SOLID_SHIPS or cockpit.FILL_RINGS
                                                   or cockpit.FILL_SMALL_ROCKS or cockpit.FILL_TINT))[1])

# ---- the setting, kept next to the other pi.json settings
d = tempfile.mkdtemp()
fill_pref.update(d, layout="elite", hd=True)
check("update keeps the other settings", fill_pref.read(d) == {"layout": "elite", "hd": True})
check("black to begin with", fill_pref.read_mode(d) == "black")
fill_pref.apply(cockpit, "black")
check("toggle: black -> dim, kept", fill_pref.toggle(cockpit, d) == "dim" and fill_pref.read_mode(d) == "dim"
      and cockpit.FILL_TINT == cockpit.FILL_DIM and fill_pref.read(d)["layout"] == "elite")
check("label says DIM", fill_pref.label(cockpit) == "SHIP FILL: DIM")
check("toggle: dim -> off", fill_pref.toggle(cockpit, d) == "off" and not cockpit.SOLID_SHIPS
      and fill_pref.label(cockpit) == "SHIP FILL: OFF")
check("toggle: off -> black", fill_pref.toggle(cockpit, d) == "black" and fill_pref.label(cockpit) == "SHIP FILL: BLACK")
check("an unreadable or odd pi.json is black", fill_pref.read_mode(tempfile.mkdtemp()) == "black"
      and fill_pref.mode_in({"fill": "pink"}) == "black")

# ---- the game's OPTIONS > DISPLAY line, and a restart remembers it
import run  # noqa: E402

sd = tempfile.mkdtemp()
h = run.Host(2, False, save_dir=sd)
labels = [l for l, _ in h.option_lines()]
check("OPTIONS > DISPLAY has SHIP FILL: BLACK", "SHIP FILL: BLACK" in labels and cockpit.SOLID_SHIPS, labels)
h.toggle_fill()
labels = [l for l, _ in h.option_lines()]
check("choosing it makes DIM", "SHIP FILL: DIM" in labels and cockpit.FILL_TINT > 0, labels)
h.toggle_hd()
check("another setting saved after it keeps it", fill_pref.read_mode(sd) == "dim")
h2 = run.Host(2, False, save_dir=sd)
check("a new run starts DIM", cockpit.FILL_TINT > 0)
h3 = run.Host(2, False, save_dir=sd, fill_mode="off")
check("--fill off beats the kept setting for the run", not cockpit.SOLID_SHIPS)
fill_pref.apply(cockpit, "off")

# ---- build 249: a ship's fill goes round its body, not its aerials, guns or prongs
from ace_commander import ship_data, original_ships     # noqa: E402
for e in tuple(ship_data.SHIPS) + tuple(original_ships.SHIPS):
    bp = game.Blueprint(e)
    deg = [0] * len(bp.verts)
    for a, b, f1, f2 in bp.edges:
        if a in bp.core and b in bp.core:
            deg[a] += 1
            deg[b] += 1
    check(bp.name + ": every fill corner is on two body edges",
          all(deg[i] >= 2 for i in bp.core), [i for i in bp.core if deg[i] < 2])
krait = game.Blueprint([e for e in ship_data.SHIPS if e[0] == "KRAIT"][0])
check("the Krait's prong tips are not filled round", 5 not in krait.core and 6 not in krait.core)
cobra = game.Blueprint([e for e in ship_data.SHIPS if e[0] == "COBRA MK III"][0])
check("nor the Cobra's gun", 20 not in cobra.core and 21 not in cobra.core)
check("the Cobra's body is", len(cobra.core) >= 11)
o = game.Obj(krait, "ship", 0, 0, 600)
o.m = [1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 1.0, 0.0]    # seen from above, nose up the screen
r = Rec()
cockpit.draw_ship(r, o, (0, 255, 0), 3, True)
body = set((cockpit._PX[i], cockpit._PY[i]) for i in krait.core)
corners = [p for poly in r.polys for p in poly]
check("a Krait from above: every fill corner one of its body's, not a prong's",
      corners and all(p in body for p in corners)
      and (cockpit._PX[5], cockpit._PY[5]) not in corners, corners)

print("ALL PI FILL TESTS PASSED" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
