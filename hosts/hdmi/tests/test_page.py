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
app = types.SimpleNamespace(said="ace", done=0.5, real=None, pads=types.SimpleNamespace(last={1: b""}))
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
assert look("guide")[1] is False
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
if len(sys.argv) > 1:
    sheet = pygame.Surface((480 * 4, 480 * ((len(pages) + 3) // 4)))
    for i, s in enumerate(pages):
        m = pygame.Surface((480, 480))
        pygame.draw.circle(m, (255, 255, 255), (240, 240), 240)
        s.blit(m, (0, 0), special_flags=pygame.BLEND_MIN)
        sheet.blit(s, (i % 4 * 480, i // 4 * 480))
    pygame.image.save(sheet, sys.argv[1])
print("badge_page.py: all passed, %d pages" % len(pages))
