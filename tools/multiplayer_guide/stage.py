"""Stage real multiplayer games on the Pi host (headless) with computer pilots, and save
screenshots for the guide."""
import os, sys, tempfile, importlib, random, math
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'hosts', 'pi'))
import pygame, run
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
W, H = 1280, 720
h = run.Host(scale=2, full=False, save_dir=tempfile.mkdtemp(), layout="elite", wide=True)
h.pads.pads.clear()
h.window = pygame.display.set_mode((W, H)); h._fit()
h.full = True   # (no frame-time counter)
a = h.app
duel = importlib.import_module(run.PKG + ".duel")
config = importlib.import_module(run.PKG + ".config")
import bots
DT = 0.04
duel.COUNTDOWN = 3.0


class Air:
    def __init__(s): s.links = []


class Link:
    def __init__(s, air, ident):
        s.air, s.id, s.inbox = air, ident, []
        air.links.append(s)

    def send(s, m):
        for l in s.air.links:
            if l is not s:
                l.inbox.append((s.id, bytes(m)))

    def recv(s):
        return s.inbox.pop(0) if s.inbox else (None, None)


class Tee:
    def __init__(s, air): s.air = air; s.n = 10
    def add_bot(s, ident):
        s.n += 1
        return Link(s.air, bytes([3, 0, 0, 0, 0, s.n]))


NAMES = ["CATHERINE", "BEN", "EVE", "DAN", "GUS", "FRANKIE", "HAL"]


def shot(name):
    h._paint(a.draw)
    pygame.image.save(h.window, os.path.join(OUT, name + ".png"))
    print("saved", name)


def stage(mode, nbots, setup=None, seed=1):
    random.seed(seed)
    air = Air()
    a.mode = "menu"
    a.game = None
    a.dueling = False
    d = duel.Duel(Link(air, bytes([2, 0, 0, 0, 0, 1])), "JAMESON", 4)
    d.device = duel.DEV_FAST
    a.duel = d
    d.host(mode)
    if setup:
        setup(d)
    tee = Tee(air)
    bs = []
    for i in range(nbots):
        b = bots.Bot(tee, NAMES[i], (i * 3 + 1) % 8, bots.NORMAL)
        b.d.device = duel.DEV_FAST
        bs.append(b)
    a.mode = "duel"
    for _ in range(40):
        h.step(40)
        for b in bs:
            b.step(DT, True, d.link.id)
    return d, bs


def go(d, bs):
    assert d.start_game(), d.can_start()
    for _ in range(3):
        h.step(40)
        for b in bs:
            b.step(DT, True, d.link.id)
    assert a.mode == "flight", a.mode


def fly(bs, n, d=None, each=None):
    for i in range(n):
        if each:
            each(i)
        h.step(40)
        for b in bs:
            b.step(DT, True, a.duel.link.id)
