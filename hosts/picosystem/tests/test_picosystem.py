"""The PicoSystem host on a PC: the modules build_picosystem.py cuts down, run with stand-ins
for the PicoSystem's builtins (sim_picosystem.py). Proves nothing about speed on the device."""
import math
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(HOST))
SHOTS = os.path.join(HERE, "shots")
sys.path.insert(0, HERE)
sys.path.insert(0, HOST)
import build_picosystem     # noqa: E402
import trim                 # noqa: E402
from sim_picosystem import Pico, UP, DOWN, LEFT, RIGHT, A, B, X, Y     # noqa: E402

if not hasattr(time, "ticks_ms"):       # MicroPython's clock, moved on by frame() below
    clock = [1000]
    time.ticks_ms = lambda: clock[0]
    time.ticks_diff = lambda a, b: a - b
    time.ticks_add = lambda a, b: a + b

tmp = tempfile.mkdtemp()
APP = os.path.join(tmp, "ace_app")
build_picosystem.write_sources(APP)
os.makedirs(SHOTS, exist_ok=True)
fails = []


def check(name, ok, got=""):
    print("%-66s %s" % (name, "ok" if ok else "FAILED %s" % (got,)))
    if not ok:
        fails.append(name)


# ---- the cut: nothing kept, or in the host's files, uses something dropped
# names that only look the same: (user, the dropped thing)
SAME_NAME = {("game", "config.practice_upgrades"), ("pico_ace", "config.practice_upgrades"),
             ("pico_ace", "cockpit.draw"), ("pico_ace", "cockpit.fly"),
             ("pico_ace", "letters.draw_ship"),
             ("cockpit", "game.view_dust")}     # (only in the other views)
sources, dropped = {}, {}
for f in sorted(os.listdir(APP)):
    if f.endswith(".py"):
        with open(os.path.join(APP, f), encoding="utf-8") as h:
            sources[f[:-3]] = h.read()
for m in trim.ROOTS:
    with open(os.path.join(REPO, m + ".py"), encoding="utf-8") as h:
        dropped[m] = trim.trim(h.read(), m)[1]
bad = [x for x in trim.missing(sources, dropped) if x not in SAME_NAME]
check("the cut modules use nothing that was dropped", not bad, bad)
check("and are much smaller", len(sources["game"]) < 100000 and len(sources["cockpit"]) < 32000,
      (len(sources["game"]), len(sources["cockpit"])))


# ---- the cut game plays exactly as the whole one
def steer(g):
    """Stick (pitch, roll) towards the nearest ship, or the upgrade canister."""
    t = None
    for o in g.objs:
        if not o.dead and (o.upgrade or (o.kind == "ship" and o.state != "drift")):
            if t is None or o.upgrade or o.x * o.x + o.y * o.y + o.z * o.z < \
                    t.x * t.x + t.y * t.y + t.z * t.z:
                t = o
    if t is None:
        return 0.0, 0.0, False
    if t.z > 0 and abs(t.x) < 0.06 * t.z and abs(t.y) < 0.06 * t.z:
        return max(-1, min(1, t.y / t.z * 12)), 0.0, True
    side = math.atan2(t.x, abs(t.y))        # how far to roll to have it straight up or down
    roll = max(-1, min(1, side * 2)) * (1 if t.y >= 0 else -1)
    return (1.0 if t.y >= 0 else -1.0) * (1 if abs(side) < 0.6 else 0.2), roll, False


def play(modules, seed, frames, log):
    """A bot's combat practice with one set of modules, from every wave on."""
    game, ships, rules = modules
    random.seed(seed)
    seen = set()
    entries = [tuple(e) for e in build_picosystem.ships()]
    g = game.Game(iter(entries), seed % 3)
    g.practice_upgrades = True
    for flight in range(6):
        g.energy_unit = g.navy = False
        g.bombs = 0
        g.reset()
        g.rules = rules.GameRules(False)
        g.ecm = True
        ships.fit_play(g, ships.PLAY_SHIPS[(seed + flight * 5) % len(ships.PLAY_SHIPS)], "pulse")
        g.missiles = g.max_missiles
        g.wave = 1 + flight * 2
        if flight == 1:         # the rarest, which launches Thargons
            g._spawn_ship(g.types["THARGOID"]).energy = 60.0
        for i in range(frames):
            if flight % 3 and not g.over:
                g.hull = max(g.hull, 50.0)
            p, r, on = steer(g)
            g.step(0.04, p, r, 0.0 if i % 50 else 1.0, on, i % 40 == 0)
            if i % 700 == 699:
                g.energy_bomb()
            for o in g.objs:
                seen.add(o.bp.name)
            if i % 25 == 0:
                log.append((g.score, g.wave, g.kills, round(g.hull, 6), round(g.shield, 6),
                            g.msg, len(g.sounds) if g.sounds else 0,
                            [(o.bp.name, round(o.x, 3), round(o.z, 3), o.state) for o in g.objs]))
            if g.over and i % 100 == 99:
                break
    return g, seen


def load(folder, names):
    sys.path.insert(0, folder)
    for n in ("game", "ships", "rules", "cockpit", "config", "layout"):
        sys.modules.pop(n, None)
    out = [__import__(n) for n in names]
    sys.path.remove(folder)
    return out


whole = load(REPO, ("game", "ships", "rules"))
cut = load(APP, ("game", "ships", "rules"))
check("the two are different files", whole[0].__file__ != cut[0].__file__)
met, same, top = set(), 0, 0
for seed in range(6):
    la, lb = [], []
    play(whole, seed, 1500, la)
    g, seen = play(cut, seed, 1500, lb)
    met |= seen
    same += la == lb and len(lb) > 50
    top = max(top, max(s[0] for s in lb))
check("six bots' fights go the same, step for step, in both", same == 6, same)
check("with ships destroyed", top > 50, top)
allv = set(e[0] for e in build_picosystem.ships())
check("every ship the build takes is met, or is one to fly",
      allv - met <= set(cut[1].PLAY_SHIPS), allv - met)
want = set(n for t in cut[0].TIERS for n in t) | set(cut[0].ROCKS) | set(cut[1].PLAY_SHIPS)
check("and it takes every one the waves and the pilot need", want <= allv, want - allv)

# ---- the app
pico = Pico()
pico.install()
for n in ("game", "ships", "rules", "cockpit", "config", "layout"):
    sys.modules.pop(n, None)
sys.path.insert(0, APP)
import pico_ace             # noqa: E402

SAVE = os.path.join(tmp, "save.json")
app = pico_ace.App(SAVE)
pico_ace.app = app


def frame(*keys, n=1, dt=40):
    for _ in range(n):
        clock[0] += dt
        pico.frame(*keys)
        pico_ace.update(0)
        pico_ace.draw(0)
        w = [t for t in pico.texts if t[1] < 0 or t[1] + t[3] > 121 or t[2] < 0 or t[2] > 112]
        assert not w, "text off the screen: %r" % (w,)


def press(*keys):
    frame(*keys)
    frame()


def words():
    return " | ".join(t[0] for t in pico.texts)


def shot(name):
    pico.save(os.path.join(SHOTS, name + ".png"))


frame(n=20)
shot("title")
check("the title: the ship, level and settings", "KESTREL" in words() and "NORMAL" in words()
      and "VOLUME 3" in words() and "PITCH NORMAL" in words() and "BEST 0" in words(), words())
names = []
for i in range(len(pico_ace.ships.PLAY_SHIPS)):
    names.append(app.show.bp.title)
    for _ in range(3):
        frame(n=5)
    if i == 2:
        shot("title_ship")
    press(RIGHT)
check("right goes through every ship and round", len(set(names)) == 18 and app.ship == 0)
press(LEFT)
check("left goes back", app.ship == 17)
press(RIGHT)
press(DOWN)
press(LEFT)
check("LEVEL: easy", app.level == 0 and "< EASY >" in words(), words())
press(DOWN)
for _ in range(9):
    press(LEFT)
check("VOLUME stops at MUTED", app.sound.volume == 0 and "< MUTED >" in words(), words())
for _ in range(9):
    press(RIGHT)
check("and at 5", app.sound.volume == 5)
press(DOWN)
press(RIGHT)
check("PITCH flipped", app.flip and "PITCH FLIPPED" in words())
press(DOWN)
check("down goes round to the ship", app.sel == 0)
again = pico_ace.App(SAVE)
check("all kept in the save", (again.ship, again.level, again.sound.volume, again.flip)
      == (0, 0, 5, True))
for text in ("{", "[]", '{"ship": 1}', '{"ship":1,"level":1,"volume":1,"flip":0,"best":[1]}'):
    p = os.path.join(tmp, "bad.json")
    with open(p, "w") as h:
        h.write(text)
    check("a spoilt save is no trouble: %s" % text[:14], pico_ace.App(p).best == [0, 0, 0])
app.flip = False

# in flight
frame(A)
g = app.game
check("A flies", app.mode == "flight" and g.wave == 1 and not g.over)
frame(A, n=10)
check("the A that started it isn't a shot", g.beam <= 0 and g.heat == 0)
frame()
frame(A)
check("A again fires", g.heat > 0 and any(p[0] == 1500 for p in pico.played), pico.played[-3:])
v = g.speed
frame(X, n=10)
check("X is faster", g.speed > v)
v = g.speed
frame(Y, n=10)
check("Y slower", g.speed < v)
o = pico_ace.game.Obj(g.types["PYTHON"], "ship", 0.0, 0.0, 1500.0)
g.objs = [o]
frame(UP, n=6)
check("up raises the nose", o.y < 0, o.y)
app.flip = True
y = o.y
frame(UP, n=12)
check("flipped, it dives", o.y > y, (y, o.y))
app.flip = False
g.objs = [o]
o.x = o.y = 0.0
o.z = 1500.0
o.speed = 0
frame(n=90)
g.over = False
o.dead = False
g.objs = [o]
o.x = o.y = 0.0
o.z = 1500.0
g.lock, g.lock_t, g.locked = o, 9.0, True
g.missiles = 4
frame(n=2, dt=1)
shot("locked")
g.lock, g.lock_t, g.locked = o, 9.0, True
frame(B)
check("B fires a missile once locked", g.missiles == 3
      and any(q.kind == "pmissile" for q in g.objs + g.new), g.missiles)
frame()
g.flash = 0.3
frame()
check("hit: the LED is red", pico.led_now == (100, 0, 0), pico.led_now)

# the menu
frame()
frame(X, Y)
check("X and Y together open the menu", app.mode == "paused" and "RESUME" in words(), words())
t = g.time
frame(n=10)
check("which stops the game", g.time == t)
shot("paused")
frame(X)
check("X flies on", app.mode == "flight")
frame()
frame(X)
frame(X, Y)
check("one after the other opens it too", app.mode == "paused")
frame()
press(DOWN)
press(A)
check("ENERGY BOMB does nothing without one", app.mode == "paused" and not g.bombs)
g.bombs = 1
g.objs = [pico_ace.game.Obj(g.types["WORM"], "ship", 300.0, 0.0, 2000.0)]
frame(A)
check("and goes off with one", app.mode == "flight" and g.bombs == 0 and g.bomb_t > 0)
frame(A, n=3)
check("(its A isn't a shot)", g.beam <= 0)
frame()

# the end
g.score = 123
g.god = False
g._hurt(500.0)
g._hurt(500.0)
frame(n=5)
check("GAME OVER, with a new best", g.over and "GAME OVER" in words() and "NEW BEST" in words(),
      words())
shot("over")
check("kept for this level", pico_ace.App(SAVE).best == [123, 0, 0], pico_ace.App(SAVE).best)
frame(A)
check("A flies again, all as new", app.mode == "flight" and not g.over and g.score == 0
      and g.hull > 90)
frame()
g._hurt(500.0)
g._hurt(500.0)
frame()
frame()
check("a lower score is no new best", "BEST 123" in words() and "NEW" not in words(), words())
press(B)
check("B goes back to the title, with the best", app.mode == "title" and "BEST 123" in words(),
      words())
frame(A)
frame()
frame(X, Y)
frame()
press(UP)
press(A)
check("END FLIGHT too", app.mode == "title")

# every message fits
frame(A)
frame()
for m in list(pico_ace.game.UPGRADE_NAMES.values()):
    app.game.say(m + " FITTED", 1.0)
    frame()
for m in ("SHIELDS RECHARGED", "MISSILE IN ECM RANGE", "MISSILE NOT ARMED", "WAVE 12 IN 5"):
    app.game.say(m, 1.0)
    frame()
shot("message")

# a long game by buttons alone, each frame drawn, on every ship from every wave
random.seed(5)
pico.longest = pico.calls = 0
frames = kills = 0
worst = 0
for flight in range(18):
    app.ship = flight
    app.level = flight % 3
    app.fly()
    g.wave = 1 + flight % 12
    for i in range(260):
        p, r, on = steer(g)
        keys = [B] if i % 37 == 0 else []
        if g.over:
            keys.append(A if i % 5 == 0 else B if flight == 7 and i % 7 == 0 else Y)
        elif on:
            keys.append(A)
        if abs(p) > 0.25:
            keys.append(UP if p > 0 else DOWN)
        if abs(r) > 0.25:
            keys.append(RIGHT if r > 0 else LEFT)
        c = pico.calls
        frame(*keys)
        worst = max(worst, pico.calls - c)
        frames += 1
        if flight == 9 and i == 120:
            shot("fight")
        if app.mode == "title":
            break
    kills += g.kills
print("  %d frames, %d kills, at most %d drawing calls a frame, longest line %d pixels"
      % (frames, kills, worst, pico.longest))
check("a long game, every ship, no errors", frames > 3500 and kills > 3, (frames, kills))
check("no line runs far off the screen", pico.longest <= 2100, pico.longest)

# leaving no half-made screen when something goes wrong
pico_ace.App = lambda: 1 / 0
sys.print_exception = lambda e: None
pico_ace.main()
check("a crash says so on the screen", "GAME STOPPED" in words()
      and "ZeroDivisionError" in words().replace(" | ", ""), words())
shot("crash")

shutil.rmtree(tmp)
print("FAILED: %s" % ", ".join(fails) if fails else "ALL PASSED")
sys.exit(1 if fails else 0)
