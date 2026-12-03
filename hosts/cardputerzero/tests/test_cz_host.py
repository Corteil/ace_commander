"""The CardputerZero host (Phase 1): a 320 x 170 screen, bigger text stretched
across off the flight, fonts without fc-list, W/A/S/D as the arrows on screens
(Q / Z / X as the badge's A / C / D), the stop file. Headless (SDL's dummy driver).

    python3 hosts/cardputerzero/tests/test_cz_host.py
"""
import os
import sys
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HOME = tempfile.mkdtemp(prefix="ace_cz_home_")
os.environ["HOME"] = HOME           # the stop file and screenshots land here
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import pygame       # noqa: E402

import run_cz       # noqa: E402
import fit_pygame   # noqa: E402  (the Pi's, on the path run_cz sets)


def key(h, k, ch="", frames=2):
    h.handle(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=ch, mod=0))
    h.step(40)
    h.handle(pygame.event.Event(pygame.KEYUP, key=k, unicode=ch, mod=0))
    for _ in range(frames):
        h.step(40)


# fonts by path, never fc-list
assert pygame.font.match_font is run_cz.match_font
p = run_cz.match_font("DejaVuSans")
assert p is None or p.endswith("DejaVuSansCondensed-Bold.ttf"), p
assert run_cz.match_font("nosuchfont") is None
print("fonts: DejaVu by path, no fc-list: ok")

h = run_cz.Host(save_dir=tempfile.mkdtemp(prefix="ace_cz_"), sound=False)
h.pads.pads.clear()
a = h.app
assert h.window.get_size() == run_cz.SIZE, h.window.get_size()
assert h.layout == "elite" and h.ctx.text_k == run_cz.TEXT_K
for _ in range(3):
    h.step(40)
assert fit_pygame.screen_key(a) == ("menu", None) and h.wide
print("320 x 170, Elite layout, text x%.1f: ok" % run_cz.TEXT_K)
# F10: the badge layout's round screen is small, so its text is the badge's size
h.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F10, unicode="", mod=0))
assert h.layout == "badge" and h.ctx.text_k == run_cz.BADGE_TEXT_K, h.ctx.text_k
h.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F10, unicode="", mod=0))
assert h.layout == "elite" and h.ctx.text_k == run_cz.TEXT_K
print("F10: badge layout text x%.1f, back to x%.1f: ok" % (run_cz.BADGE_TEXT_K, run_cz.TEXT_K))

# list menus: fewer lines, further apart (config.menu_k, 1 on the badge)
ck = h.ck
assert ck.MENU_K == run_cz.MENU_K
assert ck.menu_rows(8, 16) == (int(8 / run_cz.MENU_K), 16 * run_cz.MENU_K)
print("menus: %d of 8 lines shown, %.1f apart: ok" % ck.menu_rows(8, 16))

# the title keeps one placement while its ships come and go (Brian: it jumped about as
# the ship changed; paths, the ships' wireframes, don't count in the fit)
for _ in range(500):
    h.step(40)
title = [v for (k, row, w, area), v in h.fitter.places.items() if k == ("menu", None)]
assert len(title) == 1, title
before = title[0]
for _ in range(500):
    h.step(40)
assert [v for (k, row, w, area), v in h.fitter.places.items() if k == ("menu", None)] == [before]
print("title: one placement through 40 s of ships: ok")

# the title: D is right (the next line), A left; Z picks (the badge's C)
first = a.choices()[a.menu]
key(h, pygame.K_d, "d")
assert a.choices()[a.menu] != first, "D moves right on the title"
key(h, pygame.K_a, "a")
assert a.choices()[a.menu] == first, "A moves back"
while a.choices()[a.menu] != "NEW COMMANDER":
    key(h, pygame.K_d, "d")
key(h, pygame.K_RETURN)
key(h, pygame.K_z, "z")
assert a.mode == "docked", a.mode
print("title: A / D left and right, Z picks: ok")

# docked: D the next tab; the market's hint names X for selling, and X sells
tab = a.dock.name()
key(h, pygame.K_d, "d")
assert a.dock.name() != tab, "D: the next tab"
while a.dock.name() != "MARKET":
    key(h, pygame.K_d, "d")
h.step(40)
import ctx_pygame   # noqa: E402
assert ctx_pygame.relabel("C: buy   D: sell", h.ctx.labels) == "C: buy   X: sell", h.ctx.labels
# the market fitted: its hints in one row at the bottom, the rest across the LCD's width
place = [v for (k, row, w, area), v in h.fitter.places.items() if k == ("docked", "MARKET") and "X: sell" in row][0]
sx, sy, y0, tk = place
assert sx > h.scale * 1.5 and sy >= h.scale and tk == run_cz.TEXT_K, place
low = [y for y in range(130, 170) if any(h.window.get_at((x, y))[:3] == fit_pygame.GREY
                                          for x in range(0, 320, 2))]
assert low and min(low) > 150, "the hint row at the very bottom"
print("market fitted: %.2f x %.2f the plain scale, hints in the bottom row: ok" % (sx / h.scale, sy / h.scale))
cr = a.cmdr.cash
key(h, pygame.K_z, "z")             # buy one
assert a.cmdr.cash < cr, "Z buys"
cr = a.cmdr.cash
key(h, pygame.K_x, "x")             # sell it
assert a.cmdr.cash > cr, "X sells"
print("docked: D next tab, Z buys, X sells, hints say X: ok")

# Q launches (the badge's A); in flight W / A / S / D are flight keys again, unstretched
key(h, pygame.K_q, "q")
for _ in range(300):
    h.step(40)
    if a.mode == "flight":
        break
assert a.mode == "flight", a.mode
assert h.ctx.sx == h.scale, "flight isn't stretched"
assert not h.on_screen()
h.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s, unicode="s", mod=0))
assert pygame.K_s not in h._held, "S flies in flight"
h.handle(pygame.event.Event(pygame.KEYUP, key=pygame.K_s, unicode="s", mod=0))
print("Q launches; in flight W/A/S/D fly, not stretched: ok")

# the stop file ends it
open(run_cz.STOP, "w").close()
h.step(40)
h.show(40)
assert not h.running
os.remove(run_cz.STOP)
print("stop file: ok")
print("ALL CARDPUTERZERO HOST TESTS PASSED")
