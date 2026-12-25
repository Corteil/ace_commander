"""badge_page.py: the badge's own screen from the real game.
    python3 hosts/hdmi/tests/test_page.py [PICTURE.png]"""
import math
import os
import sys
import types

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
import shots
import badge_page
from ctx_pygame import Ctx

pygame.init()
game = shots.importlib.import_module(shots.PKG + ".game")
market = shots.importlib.import_module(shots.PKG + ".market")
commander = shots.importlib.import_module(shots.PKG + ".commander")
r = shots.Run()
r.frames(2)
a = r.app
app = types.SimpleNamespace(said="ace", done=0.5, real=None, pads=types.SimpleNamespace(last={1: b""}, lost=lambda: False),
                            badge_view=False)
pages = []


def look(kind):
    p = badge_page.page(app, game.legal_name, market.hold_used)
    assert p[0] == kind, p
    s = pygame.Surface((480, 480))
    c = Ctx(s)
    badge_page.draw(c, p)
    # nothing but the ring itself from radius 109 out
    for i in range(720):
        t = math.radians(i / 2)
        px = s.get_at((int(240 + 218 * math.cos(t)), int(240 + 218 * math.sin(t))))[:3]
        assert px == (0, 0, 0), ("text touches the ring", kind, i / 2, px)
    pages.append(s)
    return p


look("load")
app.said, app.real = None, a
look("guide")
app.pads.last = {}
assert look("guide")[1] == ""
app.pads.lost = lambda: True
assert look("guide")[1] == "lost"
app.pads.lost = lambda: False
app.pads.last = {1: b""}
a._start_flight(False)
a.mode = "flight"
r.frames(3)
assert look("status")[2] == "PRACTICE"
c = a.cmdr = commander.Commander(0)
a._dock()
r.frames(2)
if a.galaxy is not None:
    p = look("status")
    assert p[3] == "DOCKED" and ("CASH", c.cash_text()) in [x[:2] for x in p[4]]
    # the longest there is
    c.cash, c.fuel, c.kills, c.legal = 99999999, 70, 10 ** 6, 255
    c.cargo[0] = c.hold = 35
    names = [a.galaxy.system(i).name for i in range(256)]
    a.target = max(range(256), key=lambda i: len(names[i]))
    a._start_flight(True)
    a.mode = "flight"
    r.frames(2)
    p = look("status")
    assert p[3] in ("GREEN", "YELLOW", "RED"), p
    assert p == badge_page.page(app, game.legal_name, market.hold_used)     # no change, no picture
    a.paused = True
    look("guide")
else:
    print("(no galaxy data here: career pages not looked at)")
# the view behind, and ahead when the monitor looks another way: the game is left as it was
app.badge_view, a.paused = True, False


def state(g):
    sp = g.space
    return (g.view, g.beam, [(o.x, o.y, o.z, tuple(o.m)) for o in g.objs], [tuple(d) for d in g.dust],
            g.dust_x, sp and (sp.px, sp.py, sp.pz, sp.sx, sp.sz, sp.station and (sp.station.x, sp.station.z)),
            shots.ck.VIEW_HW, shots.ck.VIEW_HH, shots.ck.draw_ship, shots.ck._globe, shots.ck.number, shots.config.layout)


def see(which, name):
    p = badge_page.page(app, game.legal_name, market.hold_used)
    assert p[0] == "view" and p[2] == which, p
    s = pygame.Surface((480, 480))
    c = Ctx(s)
    was = state(a.game)
    badge_page.view(c, p, shots.ck, shots.config, a.game)
    assert state(a.game) == was
    pages.append(s)
    return pygame.image.tobytes(s, "RGB")


for career in (False, True):
    if career and a.galaxy is None:
        break
    a._start_flight(career)
    a.mode = "flight"
    r.frames(2)
    g = a.game
    for _ in range(3):
        g._spawn_ship()
    r.frames(1)
    for i, o in enumerate(g.objs):
        o.x, o.y, o.z = i * 120 - 100, 60 - 50 * i, (-700 if i % 2 else 900)
    rear = see(1, "rear")
    g.beam = 0.1
    assert see(1, "rear, firing") == rear       # your laser isn't in it
    pages.pop()
    g.beam = 0
    g.set_view(2)
    front = see(0, "front")
    assert front != rear
    a.paused = True             # paused: ahead, whichever way the monitor looked, or docking
    assert see(0, "paused") == front
    pages.pop()
    g.set_view(0)
    g.autodock = True
    assert see(0, "paused, docking") == front and g.autodock
    pages.pop()
    a.paused = False
    assert badge_page.page(app, game.legal_name, market.hold_used)[0] == "status"
    g.autodock = False
# the pause menu on the monitor: every line whole, wherever the dashboard's colours begin
if a.galaxy is not None:
    top = a._fitems_top
    a.paused = True
    for n in range(4, 12):
        a._fitems_top = lambda: ["LINE"] * n
        heights = set()
        for i in range(n):
            a.fmenu = i
            r.frames(1)
            y = 240 + 2 * ((-44 + 13 * i) if n > 6 else (-40 + 16 * i))
            lit = [any(r.m.screen.pixel(x, y + d) not in ((0, 0, 0),) for x in range(290, 350)) for d in range(-7, 7)]
            green = {r.m.screen.pixel(x, y + d) for x in range(290, 350) for d in range(-7, 7)} - {(0, 0, 0)}
            assert len(green) == 1, ("a menu line in two colours", n, i, green)
            heights.add(tuple(lit))
        assert len(heights) == 1, ("a menu line is cut", n, heights)
    a._fitems_top = top
    a.paused = False
# your laser is on the monitor, each time it fires, in its own colour (Brian: it wasn't)
r.pad.press("fire", ("k_SPACE",))
for career in (False, True):
    for laser in ("pulse", "beam", "military", "mining"):
        a._start_flight(career)
        a.mode = "flight"
        r.frames(3)
        a.game.set_laser(laser)
        want = [int(v * 255) for v in shots.ck.LASER_COLOURS[laser]]
        on = 0
        for i in range(40):
            a.game.shield = 1.0
            r.frame(33)
            if a.game.beam > 0 and not a.game.over:
                on += 1
                got = [r.m.screen.pixel(x, 280) for x in range(255, 266)]
                assert [p for p in got if max(abs(u - v) for u, v in zip(p, want)) < 24], (career, laser, i, got)
        assert on > 5, (career, laser, on)
r.pad.release("fire")
if len(sys.argv) > 1:
    sheet = pygame.Surface((480 * 4, 480 * ((len(pages) + 3) // 4)))
    for i, s in enumerate(pages):
        m = pygame.Surface((480, 480))
        pygame.draw.circle(m, (255, 255, 255), (240, 240), 240)
        s.blit(m, (0, 0), special_flags=pygame.BLEND_MIN)
        sheet.blit(s, (i % 4 * 480, i // 4 * 480))
    pygame.image.save(sheet, sys.argv[1])
print("badge_page.py: all passed, %d pages" % len(pages))
