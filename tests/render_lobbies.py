"""Draw every multiplayer lobby (build 279, Brian: "render every lobby layout and make sure it
looks right"): the HOSTING and JOINING pages in all eight modes with 1 to 8 players, on the
badge's round screen, and say where text runs into other text or off the screen.

    python3 tests/render_lobbies.py [--sheets]      # --sheets: contact sheets in tests/shots/

The names are long on purpose (10 letters shown). Also run by test_lobbies.py.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs
from badge_stubs import PilCtx

bs.install()
import ace_commander
from ace_commander import duel

OUT = os.path.join(HERE, "shots")
DT = 1 / 30.0
NAMES = ("JAMESON", "CATHERINE", "WILHELMINA", "EVE", "FRANKIE", "MAXIMILIAN", "HAL", "GWENDOLINE")
DEVS = (duel.DEV_BADGE, duel.DEV_PC, duel.DEV_FAST, duel.DEV_ZERO, duel.DEV_BADGE,
        duel.DEV_FAST, duel.DEV_BADGE, duel.DEV_RP2350)
EDGE = 119.0            # the round screen's radius, less a hair


class Air:
    def __init__(self):
        self.links = []


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox = air, ident, []
        air.links.append(self)

    def send(self, msg):
        for l in self.air.links:
            if l is not self:
                l.inbox.append((self.id, bytes(msg)))

    def recv(self):
        if self.inbox:
            host, msg = self.inbox.pop(0)
            return bytearray(host), bytearray(msg)
        return None, None


class BoxCtx(PilCtx):
    """PilCtx that keeps where each text went: (string, x0, y0, x1, y1), the ink's box."""

    def __init__(self, scale=2):
        PilCtx.__init__(self, scale)
        self.boxes = []

    def text(self, s):
        if str(s).strip():
            x, y = self._p(*self.cur)
            anchor = {"left": "lm", "right": "rm"}.get(self.text_align, "mm")
            k = float(self.s)
            b = _font(int(self.font_size * self.s)).getbbox(str(s), anchor=anchor)
            self.boxes.append((str(s), (x + b[0]) / k - 120, (y + b[1]) / k - 120,
                               (x + b[2]) / k - 120, (y + b[3]) / k - 120))
        return PilCtx.text(self, s)


FONTS = {}


def _font(px):
    """PilCtx's font, kept."""
    from PIL import ImageFont
    if px not in FONTS:
        try:
            FONTS[px] = ImageFont.truetype("DejaVuSans.ttf", px)
        except OSError:
            FONTS[px] = ImageFont.load_default()
    return FONTS[px]


def faults(boxes, slack=1.0):
    """What is wrong with a page's texts: overlaps, and any corner off the round screen."""
    out = []
    for i, (s, x0, y0, x1, y1) in enumerate(boxes):
        far = max(math.hypot(x, y) for x in (x0, x1) for y in (y0, y1))
        if far > EDGE:
            out.append("OFF by %d: %s" % (far - EDGE + 0.5, s))
        for t, a0, b0, a1, b1 in boxes[i + 1:]:
            if min(x1, a1) - max(x0, a0) > slack and min(y1, b1) - max(y0, b0) > slack:
                out.append("OVERLAP: %s | %s" % (s, t))
    return out


def lobby(mode, n, setup=None):
    """(the host's app, the last guest's app or None): n players in mode's lobby."""
    air = Air()
    ds = []
    for i in range(n):
        d = duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, 1 + i])), NAMES[i], i + 1)
        d.device = DEVS[i]
        ds.append(d)

    def settle(k):
        for _ in range(k):
            for d in ds:
                d.lobby_step(DT)
    ds[0].host(mode)
    if setup is not None:
        setup(ds[0])
    settle(10)
    for d in ds[1:]:
        d.join(d.hosts()[0])
        settle(10)
    apps = []
    for d in (ds[0], ds[-1] if n > 1 else None):
        if d is None:
            apps.append(None)
            continue
        a = ace_commander.AceCommander()
        a.duel, a.mode = d, "duel"
        apps.append(a)
    return apps


def full(h):
    """The settings that make a guest's page longest."""
    h.set_party(True)
    h.set_starts3d(True)
    h.step_host_ship(3)
    h.step_host_ship(5, 1)
    h.step_lives(3)
    h.kills_to_win = 50


def pages(modes=None):
    """Every page (of these modes): (name, ctx, faults)."""
    for mode in (range(len(duel.MODE_NAMES)) if modes is None else modes):
        for n in range(1, duel.MODE_MAX[mode] + 1):
            for label, setup in (("", None), (" FULL", full)):
                h, g = lobby(mode, n, setup)
                if h is not None:
                    rows = h._host_rows(h.duel)
                    for sel in (0, len(rows) // 2, len(rows) - 1):
                        h.d_row = sel
                        c = BoxCtx()
                        h.draw(c)
                        yield "%s %d host%s line %d" % (duel.MODE_NAMES[mode], n, label, sel), c, faults(c.boxes)
                if g is not None:
                    c = BoxCtx()
                    g.draw(c)
                    yield "%s %d guest%s" % (duel.MODE_NAMES[mode], n, label), c, faults(c.boxes)


def _mode_pages(mode):
    return [(name, c.img.resize((240, 240)), f) for name, c, f in pages((mode,))]


def all_pages():
    """Every page as (name, picture, faults), the modes shared between three processes."""
    import multiprocessing
    with multiprocessing.Pool(3) as pool:
        return [p for ps in pool.map(_mode_pages, range(len(duel.MODE_NAMES)), 1) for p in ps]


def main():
    from PIL import Image, ImageDraw
    sheets, bad, total = {}, 0, 0
    for name, im, f in all_pages():
        total += 1
        if f:
            bad += 1
            print("%-40s %s" % (name, "; ".join(f)))
        kind = "guest" if " guest" in name else "host"
        sheets.setdefault(kind, []).append((name, im, f))
    print("%d pages, %d with faults" % (total, bad))
    if "--sheets" in sys.argv:
        os.makedirs(OUT, exist_ok=True)
        for kind, ims in sheets.items():
            if kind == "host":
                ims = [i for i in ims if " line 0" in i[0]]
            cols = 8
            sheet = Image.new("RGB", (cols * 250, ((len(ims) + cols - 1) // cols) * 262), (40, 40, 40))
            dr = ImageDraw.Draw(sheet)
            for i, (name, im, f) in enumerate(ims):
                x, y = (i % cols) * 250, (i // cols) * 262
                ImageDraw.Draw(im).ellipse((0, 0, 239, 239), outline=(70, 70, 70))
                sheet.paste(im, (x, y + 14))
                dr.text((x, y + 1), name, fill=(255, 90, 90) if f else (200, 200, 200))
            p = os.path.join(OUT, "lobbies_%s.png" % kind)
            sheet.save(p)
            print("wrote", p, sheet.size)


if __name__ == "__main__":
    main()
