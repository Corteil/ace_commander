"""The PicoSystem's HUD: the crosshair and messages over the 3D view, and a dashboard in the
28 lines under it. Speed, laser heat and missiles on the left, the scanner in the middle,
shields and energy on the right. Drawn with the PicoSystem's own calls, in pixels.
"""
import math

import cockpit as ck

TOP = 92                # the dashboard's first line
SX, SY = 60, 106        # the scanner's middle,
RX, RY = 27, 12         # and its half width and height
RANGE = 10000           # as the badge's radar
RANGE2 = RANGE * RANGE
_RING = tuple([(SX + int(RX * math.cos(i * math.pi / 12) + 0.5 + 100) - 100,
                SY + int(RY * math.sin(i * math.pi / 12) + 0.5 + 100) - 100) for i in range(24)])
# 3 x 5 letters for the gauges' names (the built-in font is 8 high): rows, 4 the left dot
_TINY = {"S": (3, 4, 7, 1, 6), "P": (6, 5, 6, 4, 4), "L": (4, 4, 4, 4, 7), "A": (2, 5, 7, 5, 5),
         "H": (5, 5, 7, 5, 5), "E": (7, 4, 6, 4, 7), "N": (6, 5, 5, 5, 5), "M": (5, 7, 7, 5, 5),
         "I": (7, 2, 2, 2, 7)}


def tiny(s, x, y):
    for ch in s:
        r = y
        for bits in _TINY[ch]:
            if bits & 4:
                pixel(x, r)
            if bits & 2:
                pixel(x + 1, r)
            if bits & 1:
                pixel(x + 2, r)
            r += 1
        x += 4


def message(s, y, r, g, b):
    """A message in the middle of the screen, on black (y: its top); one too wide for the
    screen goes on two lines, split at the space nearest its middle."""
    w = measure(s)[0]
    if w > 116 and " " in s:
        best = -1
        for i in range(len(s)):
            if s[i] == " " and (best < 0 or abs(2 * i - len(s)) < abs(2 * best - len(s))):
                best = i
        message(s[:best], y, r, g, b)
        message(s[best + 1:], y + 9, r, g, b)
        return
    x = 60 - w // 2
    pen(0, 0, 0)
    frect(x - 2, y - 1, w + 3, 9)
    pen(r, g, b)
    text(s, x, y)


def bar(x, y, frac, r, g, b):
    pen(3, 3, 4)
    frect(x, y, 21, 5)
    n = int(frac * 21 + 0.5)
    if n > 0:
        pen(r, g, b)
        frect(x, y, min(n, 21), 5)


def draw(g, best=0):
    """Everything but the 3D view (cockpit.draw_world, drawn first, with clip on it)."""
    if not g.over:
        pen(5, 15, 6)
        hline(63, 46, 4)
        hline(53, 46, 4)
        vline(60, 49, 4)
        vline(60, 39, 4)
        pen(15, 13, 3)
        text("W%d" % g.wave, 2, 2)
    s = str(g.score)
    pen(15, 15, 15)
    text(s, 118 - measure(s)[0], 2)

    pen(0, 0, 0)
    frect(0, TOP, 120, 28)
    pen(5, 5, 7)
    hline(0, TOP, 120)
    pen(11, 11, 12)
    tiny("SP", 1, 96)
    tiny("LA", 1, 104)
    tiny("MI", 1, 112)
    tiny("SH", 89, 96)
    tiny("EN", 89, 104)
    bar(10, 96, g.speed / g.max_speed, 5, 15, 6)
    if g.hot:
        bar(10, 104, g.heat, 15, 4, 3)
    else:
        bar(10, 104, g.heat, 15, 13, 3)
    bar(98, 96, g.shield / 100, 5, 14, 15)
    if g.hull > 30:
        bar(98, 104, g.hull / 100, 5, 15, 6)
    else:
        bar(98, 104, g.hull / 100, 15, 4, 3)
    for i in range(g.max_missiles):
        if i < g.missiles:
            pen(5, 15, 6)
        else:
            pen(3, 3, 4)
        frect(10 + i * 4, 112, 3, 5)
    if g.bombs:                 # an energy bomb aboard (the pause menu sets it off)
        pen(15, 13, 3)
        frect(98, 112, 5, 5)

    pen(8, 8, 9)
    for x, y in _RING:
        pixel(x, y)
    hline(SX - RX, SY, 2 * RX + 1)
    vline(SX, SY - RY, 2 * RY + 1)
    for o in g.objs:
        x = int(o.x)
        z = int(o.z)
        if x * x + z * z > RANGE2:
            continue
        kind = o.kind
        if kind == "ship":
            if ck.hostile(o):
                pen(15, 4, 3)
            else:
                pen(15, 15, 15)
        elif o.upgrade:
            pen(5, 15, 6)
        else:
            c = ck.COLOUR[kind]
            pen(int(c[0] * 15), int(c[1] * 15), int(c[2] * 15))
        bx = SX + x * RX // RANGE
        by = SY - z * RY // RANGE
        h = int(o.y) * 11 // RANGE
        if h > 0:
            vline(bx, by - h, h)
        elif h < 0:
            if h < -4:
                h = -4
            vline(bx, by, -h)
        frect(bx - 1, by - h - 1, 2, 2)

    if g.bomb_t > 0.2 and not g.over:   # the energy bomb: a white flash over the view (0.2 s)
        pen(15, 15, 15)
        frect(0, 0, 120, TOP)
    if g.over:
        message("GAME OVER", 26, 15, 4, 3)
        message("SCORE %d" % g.score, 40, 15, 15, 15)
        if best and g.score >= best:
            message("NEW BEST", 50, 5, 15, 6)
        else:
            message("BEST %d" % best, 50, 11, 11, 12)
        message("A: again  B: title", 66, 11, 11, 12)
    elif g.msg_t > 0:
        message(g.msg, 14, 15, 13, 3)
