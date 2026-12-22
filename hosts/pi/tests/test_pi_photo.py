"""Photo mode (hosts/pi/photo.py, photo_shot.py, builds 275-278), headless, by its keys and mouse.

    python3 hosts/pi/tests/test_pi_photo.py
"""
import json
import math
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import SHIPS, PI          # noqa: E402
import pygame                               # noqa: E402
import photo                                # noqa: E402
import photo_shot                           # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if not cond else ""))
    if not cond:
        fails.append(name)


pygame.init()
home = tempfile.mkdtemp()
os.environ["HOME"] = home                   # (pictures go in the data folder)
W, H = 960, 540
win = pygame.display.set_mode((W, H))
down, mods = set(), [0]


class Held:
    def __getitem__(self, k):
        return k in down


def view(path=None):
    v = photo.Photo(SHIPS, win, path or os.path.join(tempfile.mkdtemp(), "photo.json"), home)
    v.held = Held
    v.mods_now = lambda: mods[0]
    v.mode = None
    return v


def key(v, k, mod=0):
    v.mods = mod
    return v.key(k)


def mouse(v, kind, **kw):
    v.mouse(pygame.event.Event(kind, **kw))


def pixels(v, t):
    v.t = float(t)
    v.scene.render(win, v.cam, v.t)
    return pygame.image.tobytes(win, "RGB")


SH, CT = pygame.KMOD_LSHIFT, pygame.KMOD_LCTRL

# ---- firing, and the same shot whichever way it is played
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
check("a new shot has a ship selected, with a target", v.sel is me and me.target == foe.id)
v.t = 30.0
key(v, pygame.K_m)
v.shot.bake()
f0, path, _ = v.shot.missiles[0]
hit = v.shot.dead.get(foe.id, [None])[0]
check("the missile leaves at the frame shown and destroys the target", f0 == 30 and hit and hit > 40, hit)
check("it is at the target when it hits", math.dist(path[-1][0], foe.at(hit)) < 200)
check("the target is there until then, gone after", v.shot.alive(foe, hit - 1) and not v.shot.alive(foe, hit))
key(v, pygame.K_f)
frames = [0, 30, 31, 45, hit - 1, hit, hit + 10, hit + 40]
on = [pixels(v, f) for f in frames]
back = [pixels(v, f) for f in reversed(frames)][::-1]
check("every frame is the same going back", on == back)
check("and the frames differ", len(set(on)) == len(on), len(set(on)))
v.shot.changed()
check("and the same worked out again", [pixels(v, f) for f in frames] == on)
check("slow motion moves between frames", pixels(v, 45) != pixels(v, 45.5) != pixels(v, 46))

# ---- playing
v.t = 10.0
key(v, pygame.K_RIGHT)
check("right: a frame on", v.t == 11.0)
key(v, pygame.K_LEFT)
key(v, pygame.K_LEFT)
check("left: a frame back", v.t == 9.0)
v.t = 9.4
key(v, pygame.K_RIGHT)
check("from between two frames: the next whole one", v.t == 10.0)
v.t = 9.4
key(v, pygame.K_LEFT)
check("or the one before", v.t == 9.0)
key(v, pygame.K_RIGHT, SH)
check("Shift: ten", v.t == 19.0)
down.add(pygame.K_RIGHT)
for _ in range(60):
    v.step(1 / 60.0)
down.clear()
check("held: it keeps stepping", 24 <= v.t <= 32 and v.t == int(v.t), v.t)
v.t = 100.0
key(v, pygame.K_SPACE)
v.step(0.1)
check("Space plays at full speed", abs(v.t - 106) < 1e-6, v.t)
key(v, pygame.K_MINUS)
key(v, pygame.K_MINUS)
v.step(0.1)
check("- twice: a quarter speed", abs(v.t - 107.5) < 1e-6, v.t)
key(v, pygame.K_SPACE)
key(v, pygame.K_SPACE, SH)
v.step(0.1)
check("Shift + Space: backwards", v.play == -1 and abs(v.t - 106) < 1e-6, v.t)
v.t = 0.5
v.step(0.1)
check("it stops at the start", v.t == 0.0 and v.play == 0)
v.t = photo.END - 1.0
v.play, v.rate = 1, photo.FULL
v.step(0.1)
check("and at the end", v.t == photo.END and v.play == 0)

# ---- the laser
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
key(v, pygame.K_y)
key(v, pygame.K_f)
v.shot.bake()
check("a laser hits and doesn't destroy", v.shot.hit(foe, 3) and not v.shot.dead)
key(v, pygame.K_BACKSPACE)
check("Backspace takes it back", v.shot.events == [])
key(v, pygame.K_f, SH)
v.shot.bake()
check("Shift + F destroys", foe.id in v.shot.dead)
v.t, v.sel = 200.0, foe
key(v, pygame.K_f)
check("a destroyed ship can't fire", len(v.shot.events) == 1)
key(v, pygame.K_z, CT)
v.shot.bake()
check("Ctrl + Z undoes the shot", v.shot.events == [] and not v.shot.dead)

# ---- placing things, now and at a later frame
for t in (0.0, 300.0):
    v = view()
    v.t = t
    v.shot.items[0].paint = 0
    it = v.sel = v.shot.items[0]
    v.cam.pos, v.cam.m = (it.at(t)[0], 0.0, it.at(t)[2] - 900.0), [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
    x, y, _ = v._screen(it.at(t))
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))
    mouse(v, pygame.MOUSEMOTION, pos=(int(x) + 90, int(y) - 40), rel=(90, -40), buttons=(1, 0, 0))
    mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=(int(x) + 90, int(y) - 40))
    x2, y2, _ = v._screen(it.at(t))
    check("frame %d: a dragged ship follows the mouse" % t, abs(x2 - x - 90) < 1 and abs(y2 - y + 40) < 1)
    p, nose = it.at(t), it.m[6:]
    down.add(pygame.K_j)
    for _ in range(30):
        v.step(1 / 60.0)
    down.clear()
    check("frame %d: J turns it where it is" % t, math.dist(p, it.at(t)) < 0.01 and it.m[6:] != nose)
    key(v, pygame.K_RIGHTBRACKET)
    check("frame %d: ] makes it faster, still there" % t, it.speed == 20 and math.dist(p, it.at(t)) < 0.01)
    key(v, pygame.K_y)
    q = v.shot.get(it.target).at(t)
    d = math.dist(p, q)
    check("frame %d: Y faces the target" % t, sum((q[i] - p[i]) * it.m[6 + i] for i in range(3)) / d > 0.9999)
z = photo.to_cam(v.cam, it.at(v.t))[2]
mods[0] = SH
v.drag = "move"
mouse(v, pygame.MOUSEMOTION, pos=(0, 0), rel=(0, -50), buttons=(1, 0, 0))
mods[0] = 0
check("Shift + drag up: farther", photo.to_cam(v.cam, it.at(v.t))[2] > z)

# ---- everything can be added, drawn near and far, and selected
v = view()
key(v, pygame.K_n, CT)
for n in v.types.names:
    v.shot.load({"items": [], "events": []})
    v.cam = photo.sv.Camera()
    v.cam.pos = (0.0, 0.0, 0.0)
    v.show("add")
    x, y = v._place(v.types.names.index(n))
    s = v._s()
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(W / 2 + (x + 5) * s), int(H / 2 + y * s)))
    it = v.sel
    ok = it is not None and it.type == n
    if ok:
        v.draw()
        ok = v.find((W // 2, H // 2)) is it
        for way in (3, 3, 3, -3):
            v.zoom(way)
            v.orbit(0.7, 0.3)
            v.draw()
        for k in (pygame.K_f, pygame.K_m, pygame.K_x, pygame.K_p, pygame.K_c, pygame.K_g):
            key(v, k)
            v.t = 5.0
            v.draw()
            v.t = 0.0
    if not ok:
        check("add " + n, False, it and it.type)
check("all %d kinds: added by a click, seen, turned round, fired" % len(v.types.names), True)

# ---- hiding: a ship behind the planet, and stars
v = view()
v.shot.load({"items": [], "events": []})
v.cam.pos, v.cam.m = (0.0, 0.0, 0.0), [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
v.shot.add("PLANET", (0, 0, 40000), list(v.cam.m))
front = v.shot.add("VIPER", (0, 0, 800), list(v.cam.m))
v.shot.add("VIPER", (0, 0, 90000), list(v.cam.m))
v.draw()
check("a ship behind the planet isn't drawn", [o.item for o in v.scene.objs()] == [front])
v.sel = None
v.scene.dust = []
v.shot.remove(front)
v.scene.render(win, v.cam, 0.0)
check("no star shows through it", len(set(tuple(win.get_at((W // 2 + x, H // 2 + y))[:3])
                                          for x in range(-60, 60) for y in range(-60, 60))) == 1)

# ---- targets
v = view()
me, foe, planet = v.shot.items
key(v, pygame.K_t)
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(3, 200))
check("T, then empty space: no target", me.target is None and v.sel is me)
v.shot.bake()
me.m = list(foe.m)
v.sel = me
key(v, pygame.K_t)
x, y, _ = v._screen(foe.at(0))
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))
check("T, then a ship in front of the planet: the ship", me.target == foe.id and v.sel is me, me.target)
v.sel = foe
key(v, pygame.K_DELETE)
check("a removed ship is nobody's target", me.target is None and foe not in v.shot.items)
me.target = planet.id
me.m[6:] = [0.0, 0.0, 1.0]
key(v, pygame.K_TAB)
v.sel = me
key(v, pygame.K_m)
v.shot.bake()
check("a missile at a planet doesn't destroy it", not v.shot.dead)
v.draw()

# ---- keeping it
v = view()
key(v, pygame.K_m)
v.cam.pos = (1.0, 2.0, 3.0)
v.finish()
w = view(v.path)
check("the shot and the camera are kept", w.shot.data() == v.shot.data() and w.cam.pos == (1.0, 2.0, 3.0))
for bad in ("{", "[]", '{"items": [{"id": 1}], "events": [], "cam": 3}'):
    with open(v.path, "w") as f:
        f.write(bad)
    w = view(v.path)
    check("a damaged file %r: a new shot, the file put aside" % bad[:8],
          len(w.shot.items) == 3 and open(v.path + ".bad").read() == bad)

# ---- the picture
v = view()
v.say("WRITING")
p = v.photo()
img = pygame.image.load(p)
check("F12: a picture 2160 high in the window's shape", img.get_size() == (3840, 2160), img.get_size())
clean = pygame.Surface(img.get_size())
v.scene.render(clean, v.cam, v.t)
check("with nothing written on it", pygame.image.tobytes(clean, "RGB") == pygame.image.tobytes(img, "RGB"))
ck = photo.cockpit
check("the game's own 3D settings are put back", ck.FOCAL == 208.0 and ck.IFOCAL == 208 and ck.VIEW_HW == 120)

# ---- leaving, and window shapes
check("Esc once stays", key(v, pygame.K_ESCAPE) is True)
check("twice leaves", key(v, pygame.K_ESCAPE) is False)
for size in ((480, 480), (800, 480), (1024, 768), (1920, 1080)):
    v.window = pygame.Surface(size)
    s = v._s()
    v.show("add")
    for v.mode in ("add", "help", "target", None):
        v.draw()
    a, b = v._place(0), v._place(len(v.types.names) - 1)
    check("%dx%d: the add list fits" % size, a[0] * s > -size[0] / 2.0 and a[1] > -108 and
          (b[0] + v.COL - 8) * s < size[0] / 2.0 and v.TOP + (v._rows() - 1) * v.LINE < 92)

# ---- flying (build 276)
def fly(v, seconds, *keys):
    down.update(keys)
    for _ in range(int(seconds * 60)):
        v.step(1 / 60.0)
    down.clear()


def button(v, label):
    """Click a button by what it says."""
    s = v._s()
    b = next((b for b in v.buttons() if b.label == label and b.do), None)
    if b is None:
        return False
    pos = (int(W / 2 + (b.x + b.w / 2) * s), int(H / 2 + (b.y + b.h / 2) * s))
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
    mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=pos)
    return True


def nose(it, t):
    return it.axes(t)[6:9]


v = view()
me, foe = v.shot.items[0], v.shot.items[1]
v.t = 30.0
was = me.pose(30)
key(v, pygame.K_RETURN)
check("Enter takes the controls, from the chase view", v.fly and v.view == "chase" and me.flown() == 30)
v.step(0.5)
check("the clock waits for a control", v.t == 30.0)
check("nothing jumps when it is taken", math.dist(me.at(30), was[0]) < 1e-6)
fly(v, 0.5, pygame.K_w)
check("W: the nose comes up", nose(me, v.t)[1] > 0.3, nose(me, v.t))
check("the shot plays while it is flown", abs(v.t - 60) < 1.5, v.t)
fly(v, 0.5, pygame.K_RIGHT)
check("right: it rolls right, the right wing down", me.axes(v.t)[1] < -0.3, me.axes(v.t))
sp = me.speed_at(v.t - 1)
fly(v, 0.5, pygame.K_EQUALS)
check("+: faster", me.speed_at(v.t - 1) > sp + 8, me.speed_at(v.t - 1))
fly(v, 0.6, pygame.K_SPACE)
shots = [e for e in v.shot.events if e[1] == "laser"]
check("Space held: the laser, again and again", 2 <= len(shots) <= 3 and all(e[2] == me.id for e in shots), shots)
key(v, pygame.K_m)
check("M: a missile at its target", v.shot.events[-1][1] == "missile" and v.shot.events[-1][3] == foe.id)
key(v, pygame.K_v)
check("V while flying: from its front", v.view == 0 and v.scene.inside == (me, 0))
v.draw()
key(v, pygame.K_RETURN)
end = v.t
check("Enter lets go: paused, the flight kept", not v.fly and v.play == 0 and me.flown() == math.ceil(end) + photo.COAST)
frames = [0, 30, 45, 45.5, 61, 90, 100, int(end), int(end) + 60]
on = [pixels(v, f) for f in frames]
check("a flight is the same played back", [pixels(v, f) for f in reversed(frames)][::-1] == on)
check("without a jump anywhere", all(math.dist(me.at(f), me.at(f + 1)) < 25 for f in range(0, int(end) + 100)))
v.finish()
w = view(v.path)
check("a flight is kept in the file", w.shot.data() == v.shot.data()
      and math.dist(w.shot.get(me.id).at(end), me.at(end)) < 1e-6)

v.view = "free"
v.t = 80.0
a, b = me.at(80), me.at(20)
me.put(80, (a[0] + 100, a[1], a[2]))
check("moving a flown ship moves all its flight", math.dist(me.at(20), (b[0] + 100, b[1], b[2])) < 1e-3)
d = math.dist(me.at(20), me.at(80))
p = me.at(80)
v.sel = me
v.turn(2, 0, 0.6)
check("turning it turns its flight round where it is", math.dist(me.at(80), p) < 1e-3
      and abs(math.dist(me.at(20), me.at(80)) - d) < 0.5 and math.dist(me.at(20), (b[0] + 100, b[1], b[2])) > 20)

# a second ship, flown over the same time, by clicking on it
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
v.panel = False
key(v, pygame.K_RETURN)
fly(v, 1.0, pygame.K_EQUALS)
v.draw()
other = v._screen(foe.at(v.t))
check("the other ship is in the chase view", other is not None and 0 < other[0] < W and 0 < other[1] < H, other)
t = v.t
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(other[0]), int(other[1])))
check("flying, a click on another ship: that one's controls", v.fly and v.sel is foe and v.t == math.ceil(t))
fly(v, 0.5, pygame.K_a)
key(v, pygame.K_ESCAPE)
check("Esc lets go", not v.fly and me.flown() and foe.flown())
v.t = 20.0
v.sel = me
key(v, pygame.K_RETURN)
fly(v, 0.2, pygame.K_w)
check("flown again from the middle: the rest goes, the other's stays", me.flown() == math.ceil(v.t) and foe.flown() > 60)
key(v, pygame.K_RETURN)
now = me.pose(v.t)
v.panel = True
check("CLEAR FLIGHT: straight on from here", button(v, "CLEAR FLIGHT") and not me.runs
      and math.dist(me.at(v.t), now[0]) < 1e-3 and math.dist(me.axes(v.t), now[1]) < 1e-6)
key(v, pygame.K_z, CT)
check("and Ctrl + Z has it back", v.shot.get(me.id).flown() > 0)
v.play = 0
v.sel, v.t = v.shot.items[2], 0.0
key(v, pygame.K_RETURN)
check("a planet can't be flown", not v.fly)
v.sel, v.t = v.shot.items[0], float(photo.END)
key(v, pygame.K_RETURN)
check("nor anything at the very end", not v.fly)
v.t = photo.END - 5.0
key(v, pygame.K_RETURN)
fly(v, 0.3, pygame.K_w)
check("flying stops at the end of the shot", not v.fly and v.t == photo.END)

# ---- whose eyes
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
v.panel = False
seen = {}
for k, way in ((pygame.K_1, (0, 0, 1)), (pygame.K_2, (0, 0, -1)), (pygame.K_3, (-1, 0, 0)), (pygame.K_4, (1, 0, 0))):
    key(v, k)
    v.draw()
    seen[k] = pygame.image.tobytes(win, "RGB")
    m = v.cam.m
    cross = (m[1] * m[5] - m[2] * m[4], m[2] * m[3] - m[0] * m[5], m[0] * m[4] - m[1] * m[3])
    check("view %s: from the ship, looking that way, not mirrored" % pygame.key.name(k),
          v.cam.pos == me.at(v.t) and math.dist(m[6:9], way) < 1e-6 and math.dist(cross, m[6:9]) < 1e-6, m)
check("its own ship isn't in it", all(o.item is not me for o in v.scene.objs()))
key(v, pygame.K_1)
v.draw()
x, y, _ = v._screen(foe.at(v.t))
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))
v.draw()
check("a click on a ship: from that one", v.sel is foe and v.view == 0 and v.cam.pos == foe.at(v.t))
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(3, 300))
check("a click on nothing: still there", v.sel is foe)
key(v, pygame.K_3)
key(v, pygame.K_f)
check("a laser from the left view goes left", v.shot.events[-1][5] == 2)
v.draw()
key(v, pygame.K_0)
check("0: free, the camera where it was", v.view == "free" and v.cam.pos == foe.at(v.t))
v.draw()
check("and the ship is there again", foe in [o.item for o in v.scene.objs()])
seq = []
for _ in range(6):
    key(v, pygame.K_v)
    seq.append(v.view)
check("V goes round them", seq == ["chase", 0, 1, 2, 3, "free"], seq)
key(v, pygame.K_c)
v.zoom(1)
check("the wheel leaves the chase view", v.view == "free")

# ---- the buttons: colours, type, destroy, fill
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
v.draw()
s = v._s()
for what in ("paint", "laser", "missile"):
    b = [b for b in v.buttons() if b.rgb is not None][{"paint": 3, "laser": 12, "missile": 21}[what]]
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(W / 2 + (b.x + b.w / 2) * s), int(H / 2 + (b.y + 4) * s)))
    check("a colour clicked: " + what, getattr(me, what) == 3, getattr(me, what))
key(v, pygame.K_f)
key(v, pygame.K_m)
v.t = 10.0
check("the laser is drawn in its colour", v.scene.laser_colour(me) == photo.cockpit.SHIP_COLOURS[3][1])
v.scene.t = 10.0
check("and the missile in its", [o.rgb for o in v.scene.objs() if o.kind == "pmissile"]
      == [photo.cockpit.SHIP_COLOURS[3][1]])
v.t = 0.0
before, p = me.type, me.at(0)
check("> : another type, in the same place", button(v, ">") and me.type != before and me.at(0) == p)
check("< : back", button(v, "<") and me.type == before)
check("its name: the list", button(v, v.types.title(me)) and v.mode == "type")
v.choose([l[1] for l in v.lines].index("VIPER"))
check("and any type from it", me.type == "VIPER")
v.draw()
check("DESTROY", button(v, "DESTROY"))
v.shot.bake()
check("blows it up", me.id in v.shot.dead)
v.draw()
for label in ("FIRE LASER", "MISSILE", "FRONT", "REAR", "LEFT", "RIGHT", "CHASE", "FREE", "SET TARGET", "SET TARGET",
              "FILL OFF", "FILL ON", "FILL ALL", "PLAY", "PAUSE", "BACKWARDS", "+1", "-1", "SLOWER", "FASTER", "COPY",
              "REMOVE", "COLOUR FILL ON", "COLOUR FILL OFF", "ADD"):
    v.t = 0.0
    ok = button(v, label)
    v.draw()
    if not ok:
        check("button " + label, False, [b.label for b in v.buttons()])
v.mode = None
check("every button does something, and nothing falls over", True)
for size in ((480, 480), (800, 480), (1920, 1080)):
    v.window = pygame.Surface(size)
    for v.sel in v.shot.items + [None]:
        bs = v.buttons()
        hw = v._hw()
        ok = all(-hw <= b.x and b.x + b.w <= hw and b.y + b.h <= 91 for b in bs)
        ok = ok and not any(a.x < b.x + b.w - 0.01 and b.x < a.x + a.w - 0.01 and a.y < b.y + b.h - 0.01
                            and b.y < a.y + a.h - 0.01 for i, a in enumerate(bs) for b in bs[i + 1:])
        if not ok:
            check("%dx%d: the buttons fit" % size, False, v.sel and v.sel.type)
check("the buttons fit every window, none over another", True)
v.window = win

# ---- MOVE / TURN, from the chase view too (build 277)
def hold(v, label, seconds):
    """Hold a button down."""
    s = v._s()
    b = next(b for b in v.buttons() if b.label == label and b.do)
    pos = (int(W / 2 + (b.x + b.w / 2) * s), int(H / 2 + (b.y + b.h / 2) * s))
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
    for _ in range(int(seconds * 60)):
        v.step(1 / 60.0)
    mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=pos)


v = view()
v.show("add")
v.choose([l[1] for l in v.lines].index("VIPER"))
it = v.sel
check("a thing added: the MOVE / TURN buttons are up", v.placing and any(b.label == "NOSE UP" for b in v.buttons()))
v.placing = False
for t in (0.0, 200.0):
    for label, i, way in (("MOVE LEFT", 0, -1), ("MOVE RIGHT", 0, 1), ("MOVE UP", 1, 1), ("MOVE DOWN", 1, -1),
                          ("NEARER", 2, -1), ("FARTHER", 2, 1)):
        v.t = t
        v.sel, v.placing = it, True
        key(v, pygame.K_c)
        v.draw()
        cam = (v.cam.pos, list(v.cam.m))
        a = photo.to_cam(v.cam, it.at(t))
        hold(v, label, 0.3)
        v.draw()
        b = photo.to_cam(v.cam, it.at(t))
        check("frame %d: %s, seen from behind it, the camera staying" % (t, label), (b[i] - a[i]) * way > 5
              and v.view == "free" and v.cam.pos == cam[0] and v.cam.m == cam[1]
              and all(abs(b[k] - a[k]) < 1e-3 for k in (0, 1, 2) if k != i), (a, b))
p = it.at(v.t)
for label, r, k, way in (("NOSE UP", 6, 3, 1), ("NOSE DOWN", 6, 3, -1), ("TURN LEFT", 6, 0, -1),
                         ("TURN RIGHT", 6, 0, 1), ("ROLL LEFT", 0, 3, 1), ("ROLL RIGHT", 0, 3, -1)):
    key(v, pygame.K_c)
    was = list(it.axes(v.t))
    hold(v, label, 0.3)
    now = it.axes(v.t)
    go = sum(now[r + i] * was[k + i] for i in (0, 1, 2)) * way
    check(label + ": turned where it is", go > 0.2 and math.dist(it.at(v.t), p) < 1e-3 and v.view == "free", go)
now = list(it.axes(v.t))
v.step(0.5)
check("let go of, it stops", math.dist(now, it.axes(v.t)) < 1e-9)
n = len(v.undos)
hold(v, "NOSE UP", 0.5)
key(v, pygame.K_z, CT)
it = v.sel
check("Ctrl + Z: all of one press", math.dist(now, it.axes(v.t)) < 1e-6 and len(v.undos) == n)
check("LEVEL", button(v, "LEVEL") and math.dist(it.axes(v.t), m0 := [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]) < 1e-9, it.axes(v.t))

# the mouse, in the chase view
key(v, pygame.K_c)
v.draw()
x, y, _ = v._screen(it.at(v.t))
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))
check("a click on it in the chase view changes nothing", v.view == "chase" and v.sel is it)
mouse(v, pygame.MOUSEMOTION, pos=(int(x) + 60, int(y)), rel=(60, 0), buttons=(1, 0, 0))
v.draw()
check("but a drag moves it", v.view == "free" and abs(v._screen(it.at(v.t))[0] - x - 60) < 1)
for rel, k, way in (((40, 0), 0, 1), ((0, -40), 3, 1)):
    near = min((s_ * sum(it.axes(v.t)[i + j] * v.cam.m[6 + j] for j in (0, 1, 2)), s_, i) for i in (0, 3, 6) for s_ in (-1, 1))
    _, s_, i = near                         # which end of which axis is towards us

    def seen():
        return s_ * sum(it.axes(v.t)[i + j] * v.cam.m[k + j] for j in (0, 1, 2))
    a, p = seen(), it.at(v.t)
    mods[0] = pygame.KMOD_LCTRL
    mouse(v, pygame.MOUSEMOTION, pos=(0, 0), rel=rel, buttons=(1, 0, 0))
    mods[0] = 0
    check("Ctrl + drag %s: the side towards us goes with the mouse" % (rel,), seen() > a + 0.1
          and math.dist(it.at(v.t), p) < 1e-3, (a, seen()))
mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=(0, 0))
v.view = "free"
check("DRAG TURNS", button(v, "DRAG TURNS") and v.drag_turns)
now, p = list(it.axes(v.t)), it.at(v.t)
v.drag = "move"
mouse(v, pygame.MOUSEMOTION, pos=(0, 0), rel=(40, 0), buttons=(1, 0, 0))
check("then a plain drag turns it", math.dist(now, it.axes(v.t)) > 0.1 and math.dist(p, it.at(v.t)) < 1e-3)
mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=(0, 0))
v.sel = v.shot.items[2]
v.view = "free"
check("a planet moves, and has nothing to turn", not any(b.label == "NOSE UP" for b in v.buttons())
      and any(b.label == "MOVE UP" for b in v.buttons()))
for size in ((480, 480), (800, 480), (1024, 768), (1920, 1080)):
    v.window = pygame.Surface(size)
    for v.sel in v.shot.items:
        bs = v.buttons()
        ok = all(-v._hw() <= b.x and b.x + b.w <= v._hw() and b.y + b.h <= 91 for b in bs)
        ok = ok and not any(a.x < b.x + b.w - 0.01 and b.x < a.x + a.w - 0.01 and a.y < b.y + b.h - 0.01
                            and b.y < a.y + a.h - 0.01 for i, a in enumerate(bs) for b in bs[i + 1:])
        check("%dx%d: the MOVE buttons fit (%s)" % (size + (v.sel.type,)), ok)
v.window = win

# removing, whatever the view
for what in ("chase", 0, "fly", "globe"):
    v = view()
    it = v.sel = v.shot.items[2 if what == "globe" else 0]
    if what == "fly":
        key(v, pygame.K_RETURN)
        fly(v, 0.2, pygame.K_w)
    elif what != "globe":
        v.set_view(what)
    v.draw()
    check("REMOVE (%s)" % what, button(v, "REMOVE") and it not in v.shot.items and not v.fly and v.view == "free")
    v.draw()
v = view()
planet = v.shot.items[2]
v.set_view("chase")
v.draw()
for _ in range(2):
    key(v, pygame.K_TAB)
check("Tab reaches the planet from the chase view", v.sel is planet and v.view == "free")

# ---- lasers go down the sight, and can miss (build 277)
def beams(v):
    """The beams as drawn: [(from, to)] in the world."""
    drawn, line = [], v.scene._line
    v.scene._line = lambda ctx, a, b: (drawn.append((a, b)), line(ctx, a, b))
    v.draw()
    del v.scene._line
    return drawn


for off, hits in ((0, True), (400, False), (-400, False)):
    v = view()
    v.shot.load({"items": [], "events": []})
    me = v.shot.add("VIPER", (0, 0, 0), m0)
    foe = v.shot.add("SIDEWINDER", (off, 0, 3000), m0)      # (400: well inside the old 14 degrees)
    me.target = foe.id                                      # (a target set makes no difference)
    v.sel = me
    key(v, pygame.K_f, SH)
    v.shot.bake()
    b = list(v.shot.beaming(5))
    check("%d to the side: %s" % (off, "hit" if hits else "missed"),
          (foe.id in v.shot.dead) == hits and len(b) == 1 and (b[0][1] is foe) == hits
          and v.shot.hit(foe, 5) == hits and ("HITS" if hits else "MISSES") in v.note, (b, v.note))
v.t = 0.0
check("FACE TARGET", button(v, "FACE TARGET"))
v.t = 5.0
v.shot.bake()
check("and it hits", v.shot.hit(foe, 5))
for n in v.types.names:                     # every ship, turned any way, from outside
    if v.types.all[n][1] == "globe":
        continue
    v.shot.load({"items": [], "events": []})
    me = v.sel = v.shot.add(n, (100, 50, 0), m, speed=10)
    v.shot.add("VIPER", (0, 0, 9000), m0)
    v.cam.pos = tuple(-3000.0 * m[6 + i] + 4000.0 * m[i] + 500 * m[3 + i] for i in (0, 1, 2))
    v.look_at((0, 0, 0))
    for w_ in (0, 1, 2, 3):
        v.shot.events = []
        v.shot.fire(0, "laser", me, False, None, w_)
        v.view, v.t = "free", 4.0
        p, way = me.at(4), photo.netplay.view_dir(me.axes(4), w_)
        got = beams(v)
        ok = len(got) == 1 and all(math.dist(c, [p[i] + way[i] * math.dist(c, p) for i in (0, 1, 2)]) < 1e-3
                                   for c in got[0]) and math.dist(*got[0]) > 1000
        if not ok:
            check("%s, view %d: the beam is on the line of its sight" % (n, w_), False, (got, p, way))
check("every ship's beam is on the line of its sight, in each view", True)
for fill in (False, True):
    for n in ("COBRA MK III", "VIPER", "PYTHON"):
        for ax_, ay_ in ((1200, 300), (-900, -700), (0, 900), (500, 200)):
            v.shot.load({"items": [], "events": []})
            me = v.shot.add(n if n in v.types.all else "VIPER", (0, 0, 0), m0)
            me.fill = fill
            v.cam.pos = (float(ax_), float(ay_), -300.0)
            v.look_at((0, 0, 0))
            v.view, v.t, pics = "free", 4.0, []
            for fired in (False, True):
                if fired:
                    v.shot.fire(0, "laser", me, False)
                v.scene.render(win, v.cam, v.t)
                pics.append(win.copy())
            got = beams(v)
            at = v._screen(me.at(4))
            mid = [(int(at[0]) + i, int(at[1]) + j) for i in range(-3, 4) for j in range(-3, 4)]
            check("%s from %s: the beam starts at its middle, under it (fill %s)" % (n, (ax_, ay_), fill),
                  math.dist(got[0][0], me.at(4)) < 1e-6 and [pics[0].get_at(q) for q in mid] == [pics[1].get_at(q) for q in mid]
                  and pygame.image.tobytes(pics[0], "RGB") != pygame.image.tobytes(pics[1], "RGB"))
v.shot.events = []
v.shot.load({"items": v.shot.data()["items"], "events": [[0, "laser", me.id, None, False, 0, None]]})
check("a kept shot opens", v.shot.events == [[0, "laser", me.id, None, False, 0]])
v.shot.load({"items": [], "events": []})
me = v.shot.add("VIPER", (0, 0, 0), m0)
foe = v.shot.add("SIDEWINDER", (-150, 0, 1500), m0)
photo.spin(foe.m, 2, 0, math.pi / 2)
foe.speed = 40.0                            # flying across the beam while it is on
v.shot.fire(0, "laser", me, True)
v.shot.bake()
got = [f for f in range(photo_shot.BEAM_F) if v.shot.hit(foe, f)]
check("a ship that flies into the beam is hit from then", got and got[0] > 0 and foe.id in v.shot.dead, got)
check("and not before", next(v.shot.beaming(got[0] - 1))[1] is None and next(v.shot.beaming(got[0]))[1] is foe)
fr = [0, got[0] - 1, got[0], got[0] + 3, 40]
on = [pixels(v, f) for f in fr]
check("the same backwards", [pixels(v, f) for f in reversed(fr)][::-1] == on)

# ---- selecting what was fired, and the history (build 278)
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
key(v, pygame.K_y)
key(v, pygame.K_f)
v.t = 100.0
key(v, pygame.K_f)
v.t = 3.0
for eyes in ("free", 0):
    v.set_view(eyes)
    v.sel = me
    v.draw()
    (e, a, b), *_ = v._lines()
    k = 0.6 if eyes == "free" else 0.4
    pos = tuple(int(a[i] + (b[i] - a[i]) * k) for i in (0, 1))
    v.sel = foe if eyes == "free" else me
    mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
    mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=pos)
    check("a click on a beam selects it, and who fired it (%s)" % eyes, v.picked() is v.shot.events[0] and v.sel is me)
    v.draw()
clean = pygame.Surface((W, H))
v.set_view("free")
v.cam.pos = (420.0, 260.0, -700.0)
v.look_at((60, 20, 400))
v.scene.render(clean, v.cam, v.t)
a = pygame.image.tobytes(clean, "RGB")
v.shot_sel = None
v.scene.render(clean, v.cam, v.t)
check("a selected laser isn't marked in the picture", a == pygame.image.tobytes(clean, "RGB"))
v.shot_sel = v.shot.events[0]
key(v, pygame.K_DELETE)
v.shot.bake()
check("Delete removes that laser, not the ship", [e[0] for e in v.shot.events] == [100] and me in v.shot.items
      and not v.shot.hit(foe, 3), v.shot.events)
key(v, pygame.K_z, CT)
check("Ctrl + Z: it is back", [e[0] for e in v.shot.events] == [0, 100])
key(v, pygame.K_y, CT)
check("Ctrl + Y: gone again", [e[0] for e in v.shot.events] == [100])
key(v, pygame.K_z, CT)
v.draw()
x, y, _ = v._screen(v.sel.at(v.t))
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))    # (only selecting it)
mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=(int(x), int(y)))
check("REDO, after only a click", button(v, "REDO") and [e[0] for e in v.shot.events] == [100])
key(v, pygame.K_z, CT)
v.sel = v.shot.items[0]
key(v, pygame.K_p)
key(v, pygame.K_y, CT)
check("not after another change", [e[0] for e in v.shot.events] == [0, 100] and "NOTHING" in v.note)

v.t = 200.0
key(v, pygame.K_m)
v.t = 210.0
v.draw()
i = v.shot.missiles[0]
x, y, _ = v._screen(i[1][10][0])
mouse(v, pygame.MOUSEBUTTONDOWN, button=1, pos=(int(x), int(y)))
mouse(v, pygame.MOUSEBUTTONUP, button=1, pos=(int(x), int(y)))
check("a missile in flight can be selected", v.picked() is v.shot.events[2], v.shot_sel)
v.draw()
check("and REMOVE says so", button(v, "REMOVE MISSILE") and len(v.shot.events) == 2)
key(v, pygame.K_z, CT)
v.shot.items[0].m = list(m0)                # (the first laser misses now)
v.shot.changed()
v.sel = v.shot.items[0]
v.t = 1100.0
key(v, pygame.K_x)
key(v, pygame.K_F5)
v.draw()
says = [b.label for b in v._history()]
check("F5: the history says what each did", v.history and any("LASER: MISS" in s_ for s_ in says)
      and any("MISSILE AT SIDEWINDER" in s_ for s_ in says) and says[0] == "HISTORY: 4 FIRED"
      and any("DESTROYED" in s_ for s_ in says), says)
b = next(b for b in v._history() if b.label == "200")
b.do()
check("a click on one goes to its frame and selects it", v.t == 200.0 and v.picked() is v.shot.events[2])
[b for b in v._history() if b.label == "X"][1].do()
check("its X removes it", [e[0] for e in v.shot.events] == [0, 200, 1100], v.shot.events)
for f in range(0, 1200, 40):
    v.shot.fire(f, "laser", v.shot.items[0], False)
v.show_history()
v.show_history()
check("a long history opens at the latest, with pages", v.page == 2 and button(v, "EARLIER") and v.page == 1
      and button(v, "LATER") and v.page == 2)
v.page = 0
for size in ((480, 480), (800, 480), (1024, 768), (1920, 1080)):
    v.window = pygame.Surface(size)
    for v.sel in v.shot.items + [None]:
        for v.placing in (False, True):
            bs = v.buttons()
            ok = all(-v._hw() <= b.x and b.x + b.w <= v._hw() and b.y + b.h <= 91 for b in bs)
            ok = ok and not any(a.x < b.x + b.w - 0.01 and b.x < a.x + a.w - 0.01 and a.y < b.y + b.h - 0.01
                                and b.y < a.y + a.h - 0.01 for i, a in enumerate(bs) for b in bs[i + 1:])
            if not ok:
                check("%dx%d: the history fits" % size, False, v.sel and v.sel.type)
check("the history fits every window, over no other button", True)
v.window = win

# colour fill
v = view()
v.shot.load({"items": [], "events": []})
v.view = "free"
v.cam.pos, v.cam.m = (0.0, 0.0, 0.0), [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
v.scene.dust = []
v.scene.stars = []


def lit(v):
    v.scene.render(win, v.cam, 0.0)
    return sum(1 for x in range(0, W, 3) for y in range(0, H, 3) if win.get_at((x, y))[:3] != (0, 0, 0))


m = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
photo.spin(m, 2, 0, 0.7)
photo.spin(m, 2, 1, 0.4)
for n in v.types.names:
    v.shot.load({"items": [], "events": []})
    it = v.shot.add(n, (0, 0, v.types.radius(photo.Item(1, n, (0, 0, 0), m)) * 2.5 + 40), m)
    v.sel = it
    a = lit(v)
    button(v, "FILL ON") if v.shot.filled(it) else button(v, "FILL OFF")
    b = lit(v)
    a, b = (b, a) if n in photo.GLOBES else (a, b)
    if not b > a * 1.5:
        check("fill " + n, False, (a, b))
check("colour fill: every ship, object, planet and sun, on and off", True)
v.shot.load({"items": [], "events": []})
v.shot.add("VIPER", (0, 0, 600), m)
v.shot.add("ROCK 1", (300, 0, 900), m)
v.shot.add("PLANET", (0, 0, 90000), m)
key(v, pygame.K_F3)
check("F3 fills them all", all(v.shot.filled(i) for i in v.shot.items))
key(v, pygame.K_F3)
check("F3 again: none but the planet", [v.shot.filled(i) for i in v.shot.items] == [False, False, True])
off = [(5000, 0, 900), (0, 0, -900), (0, 0, 30000)]
key(v, pygame.K_F3)
for p in off:                               # off the screen, behind, a dot: nothing left over
    v.shot.items[0].pos = list(p)
    v.shot.items[1].pos = list(p)
    lit(v)
check("fill off the screen", True)
ck = photo.cockpit
check("the cockpit is as it was after it", ck._draw_obj.__module__.endswith("cockpit")
      and ck._globe.__module__.endswith("cockpit") and ck.FILL_TINT == 0.0)

# ---- a recorded game (build 276)
from spectate_rig import Match, duel, DT as MDT     # noqa: E402
import replay                               # noqa: E402

replay.REPLAY_DIR = tempfile.mkdtemp()


def record(mode, n, frames, device=None, rock=False):
    M = Match(mode, n, device=device)
    rec = replay.Recorder(M.s.link)
    M.s.link = rec
    rec.start()
    for i in range(frames):
        for k, (d_, g_) in enumerate(zip(M.d, M.g)):
            if d_.flying:
                g_.speed = 8.0 + 4 * k
                g_.step(MDT, 0.2 - 0.1 * k, 0.1, 0.0, k == 0, False)
                d_.flight_step(g_, MDT)
        if i == 40:
            M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
            M.g[1]._hurt(1000.0)
        M.s.step(MDT)
        rec.tick(MDT)
    where = {p.name: tuple(p.pos) for p in M.s.players_in() if p.pos is not None and not p.dead}
    return rec.stop(), where


path, where = record(duel.FFA, 4, 400)
v = view()
v.save()
own = v.shot.data()
key(v, pygame.K_o, CT)
check("Ctrl + O lists the recorded games", v.mode == "games" and len(v.lines) == 2 and v.lines[1][1] == path)
v.draw()
key(v, pygame.K_DOWN)
key(v, pygame.K_RETURN)
check("a game opens, looking from a player", v.shot.film is not None and v.sel is not None and v.sel.name
      and v.view == "chase", v.note)
for _ in range(2000):
    v.step(1 / 60.0)
    if v.shot.ready() >= v.shot.end:
        break
check("it is read while you look", v.shot.ready() == v.shot.end and v.t == 0.0)
check("as long as the recording", abs(v.shot.end - 400 * MDT * 60 - photo.FPS) < 60, v.shot.end)
last = v.shot.end - photo.FPS
got = {i.name: i.at(last) for i in v.shot.items if i.name and v.shot.alive(i, last)}
check("everyone where they were", set(got) == set(where) and
      max(math.dist(got[n], where[n]) for n in where) < 120, (got, where))
check("a ship destroyed is gone, and back when it came back", any(len(i.film.spans) > 1 for i in v.shot.items if i.name)
      or len(got) < 4)
check("and its explosion, and the laser", v.shot.film.booms and v.shot.film.beams)
f = [0, 100, 100.5, 101, 300, last]
on = [pixels(v, t) for t in f]
back = [pixels(v, t) for t in reversed(f)][::-1]
check("backwards the same", back == on and len(set(on)) == len(on), ([a == b for a, b in zip(on, back)], len(set(on))))
v.t = 200.0
key(v, pygame.K_LEFT)
check("a frame at a time", v.t == 199.0)
key(v, pygame.K_RIGHT, CT)
check("Ctrl + right: ten seconds", v.t == min(199.0 + 600, v.shot.end), v.t)
v.t = 100.0
v.draw()
for k in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_TAB, pygame.K_c, pygame.K_F3, pygame.K_F2):
    key(v, k)
    v.draw()
it = v.sel
key(v, pygame.K_RETURN)
check("a recorded ship isn't flown", not v.fly)
key(v, pygame.K_p)
check("but can be coloured", it.paint == 0)
v.t = 60.0
key(v, pygame.K_x)
v.shot.bake()
check("and destroyed", v.shot.died(it, 61) == 60 and not v.shot.alive(it, 61))
v.t = 30.0
key(v, pygame.K_b)
mine = v.sel
check("a copy of it is yours to fly", mine.film is None and mine is not it)
key(v, pygame.K_RETURN)
fly(v, 0.5, pygame.K_w)
key(v, pygame.K_RETURN)
check("among the recorded ones", mine.flown() > 30)
key(v, pygame.K_n)
v.choose(0)
kept = v.shot.data()
key(v, pygame.K_o, CT)
v.choose(0)
check("back to your own shot, as it was", v.shot.film is None and v.shot.data() == own)
key(v, pygame.K_o, CT)
v.choose(1)
check("and the game, with what you changed", json.dumps(v.shot.data()) == json.dumps(kept),
      (v.shot.data(), kept))
v.shot.film.read(upto=v.shot.end)
check("on the same ships", v.shot.get(it.id).paint == 0 and v.shot.get(it.id).name == it.name)
key(v, pygame.K_n, CT)
check("Ctrl + N: the game as it was recorded", v.shot.data()["events"] == [] and "over" not in v.shot.data())
v.sel = next(i for i in v.shot.items if i.name)
gone = v.sel
key(v, pygame.K_DELETE)
check("a recorded ship can be taken out", not v.shot.alive(gone, 10))
key(v, pygame.K_z, CT)
check("and put back", v.shot.alive(gone, 10))

for mode in (duel.CTF, duel.COOP, duel.SCOOP):
    path, _ = record(mode, 4, 60, device=duel.DEV_PC)
    w = photo.Photo(SHIPS, win, os.path.join(home, "x.json"), home, path)
    w.held = Held
    w.shot.film.read(upto=w.shot.end)
    kinds = sorted(set(i.type for i in w.shot.items if not i.name))
    for w.t in (0.0, 50.5, 120.0):
        w.view = "free"
        w.cam.pos = (300.0, 200.0, -2500.0)
        w.cam.m = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
        w.draw()
        w.toggle_fills()
        w.draw()
    check("mode %s: its rings, rocks, convoy or station" % duel.MODE_NAMES[mode], kinds
          and any(v_ for v_ in [w.scene.objs()]), kinds)

for bad, data_ in (("no.acr", None), ("junk.acr", b"junk"), ("cut.acr", replay.MAGIC + b"{}\n")):
    q = os.path.join(home, bad)
    if data_ is not None:
        with open(q, "wb") as fh:
            fh.write(data_)
    w = photo.Photo(SHIPS, win, os.path.join(home, "y.json"), home, q)
    check("%s: refused, your own shot opened" % bad, w.shot.film is None and "CAN'T PLAY" in w.note, w.note)

env = dict(os.environ, XDG_DATA_HOME=tempfile.mkdtemp())
r = subprocess.run([sys.executable, os.path.join(PI, "run.py"), "--photo", "--frames", "5"], env=env,
                   capture_output=True, text=True, timeout=60)
kept = os.path.join(env["XDG_DATA_HOME"], "ace_commander", "photo.json")
check("run.py --photo starts and keeps the shot", r.returncode == 0 and "photo mode: ended" in r.stdout
      and len(json.load(open(kept))["items"]) == 3, r.stdout + r.stderr)

r = subprocess.run([sys.executable, os.path.join(PI, "run.py"), "--photo", path, "--frames", "5"], env=env,
                   capture_output=True, text=True, timeout=60)
check("run.py --photo FILE.acr", r.returncode == 0 and "photo mode: ended" in r.stdout and "can't play" not in r.stdout,
      r.stdout + r.stderr)

print("FAILED: %s" % fails if fails else "ALL PI PHOTO TESTS PASSED")
sys.exit(1 if fails else 0)
