"""Photo mode (hosts/pi/photo.py, build 275), headless, by its keys and mouse.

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
f0, path = v.shot.missiles[0]
hit = v.shot.dead.get(foe.id)
check("the missile leaves at the frame shown and destroys the target", f0 == 30 and hit and hit > 40, hit)
check("it is at the target when it hits", math.dist(path[-1][0], foe.at(hit)) < 200)
check("the target is there until then, gone after", v.shot.alive(foe, hit - 1) and not v.shot.alive(foe, hit))
key(v, pygame.K_f)
frames = [0, 30, 31, 45, hit - 1, hit, hit + 10, hit + 40]
on = [pixels(v, f) for f in frames]
back = [pixels(v, f) for f in reversed(frames)][::-1]
check("every frame is the same going back", on == back)
check("and the frames differ", len(set(on)) == len(on), len(set(on)))
v.shot.baked = False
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
v.play, v.rate = 1, 0
v.step(0.1)
check("and at the end", v.t == photo.END and v.play == 0)

# ---- the laser
v = view()
me, foe = v.shot.items[0], v.shot.items[1]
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
    v.mode = "add"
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
    for v.mode in ("add", "help", "target", None):
        v.draw()
    a, b = v._place(0), v._place(len(v.types.names) - 1)
    check("%dx%d: the add list fits" % size, a[0] * s > -size[0] / 2.0 and a[1] > -108 and
          (b[0] + v.COL - 8) * s < size[0] / 2.0 and v.TOP + (v._rows() - 1) * v.LINE < 92)

env = dict(os.environ, XDG_DATA_HOME=tempfile.mkdtemp())
r = subprocess.run([sys.executable, os.path.join(PI, "run.py"), "--photo", "--frames", "5"], env=env,
                   capture_output=True, text=True, timeout=60)
kept = os.path.join(env["XDG_DATA_HOME"], "ace_commander", "photo.json")
check("run.py --photo starts and keeps the shot", r.returncode == 0 and "photo mode: ended" in r.stdout
      and len(json.load(open(kept))["items"]) == 3, r.stdout + r.stderr)

print("FAILED: %s" % fails if fails else "ALL PI PHOTO TESTS PASSED")
sys.exit(1 if fails else 0)
