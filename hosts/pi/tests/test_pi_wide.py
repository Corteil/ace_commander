"""The Pi's --wide: in the Elite layout the badge's whole-frame screens are fitted
to the window (fit_pygame): its width used, the hints in one row along the bottom,
the game's wide pages on (config.wide); the badge layout (F10) as before.
Headless (SDL's dummy driver).

    python3 hosts/pi/tests/test_pi_wide.py
"""
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["HOME"] = tempfile.mkdtemp(prefix="ace_pi_home_")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import pygame       # noqa: E402

import fit_pygame   # noqa: E402
import run          # noqa: E402


def key(h, k, ch="", frames=2):
    h.handle(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=ch, mod=0))
    h.step(40)
    h.handle(pygame.event.Event(pygame.KEYUP, key=k, unicode=ch, mod=0))
    for _ in range(frames):
        h.step(40)


h = run.Host(scale=2, full=False, save_dir=tempfile.mkdtemp(prefix="ace_pi_wide_"), layout="elite",
             wide=True)
h.pads.pads.clear()
a = h.app
cfg = sys.modules[run.PKG + ".config"]
assert isinstance(h.ctx, fit_pygame.FitCtx) and cfg.wide == fit_pygame.MAX_ASPECT


def spread():
    """The top and bottom rows the page draws on, above the hints."""
    for _ in range(3):
        h.step(40)
    W, H = h.window.get_size()
    rows = [y for y in range(0, H - 40, 2)
            if any(h.window.get_at((x, y))[:3] != (0, 0, 0) for x in range(0, W, 4))]
    return H, min(rows), max(rows)


# F11 / a bigger window (2026-12-03, Brian: full screen put the text at the top): each
# window size gets its own placement, not the small window's kept (the title screen showed it)
small = h.window.get_size()
spread()                            # placed in the window first
h.window = pygame.display.set_mode((1920, 1080))
h._fit()
H, top, bottom = spread()
assert bottom > H * 0.75, ("the page uses the bigger window", H, top, bottom)
h.window = pygame.display.set_mode(small, pygame.RESIZABLE)
h._fit()
H, top, bottom = spread()
assert bottom < H, (H, top, bottom)
print("--wide: a bigger window (full screen) spreads the page over it, and back: ok")

while a.choices()[a.menu] != "NEW COMMANDER":
    key(h, pygame.K_RIGHT)
key(h, pygame.K_RETURN)
key(h, pygame.K_F3)
assert a.mode == "docked"
key(h, pygame.K_2, "2")             # the market
assert a.dock.name() == "MARKET"
place = [v for (k, row, w, area), v in h.fitter.places.items() if k == ("docked", "MARKET")][0]
sx, sy, y0, tk = place
assert sx > h.scale * 1.3 and tk == run.WIDE_TEXT_K, place
W, H = h.window.get_size()
grey = [y for y in range(H - 40, H) if any(h.window.get_at((x, y))[:3] == fit_pygame.GREY
                                          for x in range(0, W, 3))]
assert grey and min(grey) > H - 40, "the hints along the bottom"
print("--wide, Elite layout: the market %.2f x %.2f the plain scale, hints along the bottom: ok"
      % (sx / h.scale, sy / h.scale))

# flight's own frames aren't fitted
key(h, pygame.K_1, "1")
for _ in range(300):
    h.step(40)
    if a.mode == "flight":
        break
assert a.mode == "flight" and fit_pygame.screen_key(a) is None and h.ctx.sx == h.scale
key(h, pygame.K_9, "9")             # Status: a whole-frame screen in flight
assert fit_pygame.screen_key(a) == ("flight", "status")
key(h, pygame.K_9, "9")
print("flight's frames as before, its screens fitted: ok")
# a banner (cockpit.banner: FLYING on the ship picker, build 245) is no part of the layout
import fit_core     # noqa: E402
def picker_rows(flying):
    a.mp_ship = 15 if flying else 0
    a._open_ships("practice")
    a.ship_sel = 15
    h.step(40)
    surf = h.window
    rows = [y for y in range(60, surf.get_height() - 40, 2)
            if any(surf.get_at((x, y))[:3] == (255, 255, 255) for x in range(surf.get_width() // 2, surf.get_width(), 3))]
    top = any(surf.get_at((x, y))[:3] == (255, 255, 255) for y in range(0, 40) for x in range(0, surf.get_width(), 2))
    return rows, top
r1, t1 = picker_rows(True)
r0, t0 = picker_rows(False)
assert r1 == r0 and t1 and not t0, (r1[:3], r0[:3], t1, t0)
assert fit_core.is_banner_op(("text", "FLYING", (0, -100), 12, "center", "middle", (255, 255, 255), 254))
assert not fit_core.is_banner_op(("text", "X", (0, -100), 12, "center", "middle", (255, 255, 255), 255))
a.mode = "menu"
print("a banner over the top, the layout the same without it: ok")
# a party's PLAYER page: the keys left, the player's lines right (Brian, 2026-12-08)


class PartyDuel:
    party_on, party_game = True, True

    def host_party(self):
        return False


assert cfg.player_keys and cfg.player_keys[0][0] == "KEYBOARD"
keep_duel, a.duel, a.mode = a.duel, PartyDuel(), "player"
W, H = h.window.get_size()


def lit_cols():
    h._paint(a.draw)
    return [x for x in range(0, W, 4)
            if any(h.window.get_at((x, y))[:3] != (0, 0, 0) for y in range(60, H - 80, 3))]


cols = lit_cols()
assert min(cols) < W * 0.1 and max(cols) > W * 0.8, ("two columns in a party", min(cols), max(cols))
PartyDuel.party_on = PartyDuel.party_game = False
cols = lit_cols()
assert min(cols) > W * 0.2, ("no party: the lines in the middle, no keys", min(cols))
fit_core = sys.modules["fit_core"]


def placed(draw):
    """(columns clear, all inside the window) for a page as the fitter placed it."""
    h.fitter.places.clear()
    h._paint(draw)
    c = h.ctx
    c.start()
    draw(c)
    ops, _ = c.stop()
    ops, _ = fit_core.split_tabs(ops)
    ops, _ = fit_core.split_banners(ops)
    sx, sy, y0, tk = list(h.fitter.places.values())[-1]
    ext = c.extents(ops, tk)
    Wn, Hn = h.window.get_size()
    return fit_core.cols_clear(ext, sx), fit_core.fits(ext, sx, sy, y0, Wn, Hn)


# build 263 (Brian: "make sure text does not clip on the keys display"): at any window shape
# the keys' columns don't run into each other, and nothing is off the window
PartyDuel.party_on = PartyDuel.party_game = True
keep_size = h.window.get_size()
for size in ((960, 540), (800, 600), (1280, 1024), (1920, 1080)):
    h.window = pygame.display.set_mode(size)
    h._fit()
    ok = placed(a.draw)
    assert ok == (True, True), ("PLAYER page keys at", size, ok)
print("a party's PLAYER page: keys' columns clear at 16:9, 4:3, 5:4: ok")
# build 263 (Brian: "keys should always be displayed in lobby in party mode"): hosting and
# joining a party show the keys left too; not a party, no keys
import importlib  # noqa: E402
duel_m = importlib.import_module(run.PKG + ".duel")


class Air:
    def __init__(self):
        self.links = []


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox = air, ident, []
        air.links.append(self)

    def send(self, m):
        for l_ in self.air.links:
            if l_ is not self:
                l_.inbox.append((self.id, bytes(m)))

    def recv(self):
        return self.inbox.pop(0) if self.inbox else (None, None)


def lobby_pair(role, party):
    air = Air()
    me = duel_m.Duel(Link(air, bytes([2, 0, 0, 0, 9, 1])), "JAMESON", 1)
    other = duel_m.Duel(Link(air, bytes([2, 0, 0, 0, 9, 2])), "CATHERINE", 2)
    hd, gd = (me, other) if role == "host" else (other, me)
    hd.host(duel_m.CTF)
    hd.set_party(party)
    for _ in range(8):
        hd.lobby_step(0.04)
        gd.lobby_step(0.04)
    gd.join(gd.hosts()[0])
    for _ in range(8):
        hd.lobby_step(0.04)
        gd.lobby_step(0.04)
    return me


def has_keys(draw):
    c = h.ctx
    c.start()
    draw(c)
    ops, _ = c.stop()
    return any(op[0] == "text" and op[1] == "KEYS" for op in ops)


for role in ("host", "join"):
    for party in (True, False):
        a.duel, a.mode = lobby_pair(role, party), "duel"
        for size in ((960, 540), (800, 600)):
            h.window = pygame.display.set_mode(size)
            h._fit()
            assert has_keys(a.draw) == party, (role, party, size)
            if party:
                ok = placed(a.draw)
                assert ok == (True, True), ("lobby keys at", role, size, ok)
print("a party's lobby, hosting and joining: keys beside it, columns clear; no party, none: ok")
h.window = pygame.display.set_mode(keep_size, pygame.RESIZABLE)
h._fit()
a.duel, a.mode = keep_duel, "menu"
print("a party's PLAYER page: keys left, player right; not in a party: as before: ok")
# F10: the badge layout, the game's wide pages off
key(h, pygame.K_F10)
assert h.layout == "badge" and cfg.wide == 0
key(h, pygame.K_F10)
assert h.layout == "elite" and cfg.wide == fit_pygame.MAX_ASPECT
print("F10: badge layout without, Elite with: ok")
# without --wide nothing changes
cfg.wide = 0
h2 = run.Host(scale=2, full=False, save_dir=tempfile.mkdtemp(prefix="ace_pi_wide_"), layout="elite")
assert not h2.wide and h2.fitter is None and not isinstance(h2.ctx, fit_pygame.FitCtx) and cfg.wide == 0
print("without --wide: as before: ok")
print("ALL PI WIDE TESTS PASSED")
