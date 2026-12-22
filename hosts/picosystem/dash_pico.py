"""The PicoSystem's HUD: the crosshair and messages over the 3D view, and a dashboard in the
28 lines under it. Speed, laser heat and missiles on the left, the scanner in the middle,
shields and energy on the right. Drawn with the PicoSystem's own calls, in pixels.
"""
import math

import cockpit as ck
from ctx_pico import CX, VIEW_H, shortened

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


def table(m):
    """A match's end: who won, and everyone's kills."""
    pen(0, 0, 0)
    frect(8, 12, 104, 78)
    s = m.result()
    if s == "YOU WIN":
        message(s, 15, 5, 15, 6)
    else:
        message(s, 15, 15, 4, 3)
    y = 26
    for name, kills, team in m.table():
        if name == "YOU":
            pen(15, 15, 15)
        elif m.teamed and team == 0:
            pen(5, 14, 15)
        else:
            pen(15, 6, 5) if m.teamed else pen(11, 11, 12)
        text(name, 24, y)
        k = str(kills)
        text(k, 96 - measure(k)[0], y)
        y += 9
    message("A: again  B: title", 81, 11, 11, 12)


def lasers(g):
    """Match pilots firing at each other (cockpit draws those at you), clip on the view."""
    for o in g.objs:
        p = o.prey
        if o.shot > 0 and p is not None and o.z > 60 and p.z > 60:
            c = o.rgb or ck.ORANGE
            pen(int(c[0] * 15), int(c[1] * 15), int(c[2] * 15))
            a = int(o.z)
            b = int(p.z)
            shortened(CX + int(o.x) * 104 // a, VIEW_H // 2 - int(o.y) * 104 // a,
                      CX + int(p.x) * 104 // b, VIEW_H // 2 - int(p.y) * 104 // b)


def draw(g, best=0):
    """Everything but the 3D view (cockpit.draw_world, drawn first, with clip on it)."""
    m = g.match
    if not g.over:
        pen(5, 15, 6)
        hline(63, 46, 4)
        hline(53, 46, 4)
        vline(60, 49, 4)
        vline(60, 39, 4)
        pen(15, 13, 3)
        if m is None:
            text("W%d" % g.wave, 2, 2)
    s = str(g.score)
    if m is not None:           # the time left, and you (or your side) : the best of the rest
        t = int(m.left + 0.99)
        pen(15, 13, 3)
        text("%d:%02d" % (t // 60, t % 60), 2, 2)
        s = "%d : %d" % (m.score[0], m.best())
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
        kind = o.kind
        if x * x + z * z > RANGE2:
            if kind != "mark":
                continue
            k = RANGE / math.sqrt(x * x + z * z)    # a ring past its edge: the way to it
            x = int(x * k)
            z = int(z * k)
        if kind == "ship":
            if o.friend:
                pen(5, 14, 15)
            elif m is not None or ck.hostile(o):
                pen(15, 4, 3)
            else:
                pen(15, 15, 15)
        elif o.upgrade:
            pen(5, 15, 6)
        else:
            c = o.rgb or ck.COLOUR[kind]
            pen(int(c[0] * 15), int(c[1] * 15), int(c[2] * 15))
        bx = SX + x * RX // RANGE
        by = SY - z * RY // RANGE
        h = max(-11, min(11, int(o.y) * 11 // RANGE))
        if h > 0:
            vline(bx, by - h, h)
        elif h < 0:
            if h < -4:
                h = -4
            vline(bx, by, -h)
        if kind == "mark":      # a ring: a hollow square
            rect(bx - 2, by - h - 2, 5, 5)
        else:
            frect(bx - 1, by - h - 1, 2, 2)

    if g.bomb_t > 0.2 and not g.over:   # the energy bomb: a white flash over the view (0.2 s)
        pen(15, 15, 15)
        frect(0, 0, 120, TOP)
    if m is not None and m.done:
        table(m)
    elif m is not None and g.over:
        message(m.why, 26, 15, 4, 3)
        message("BACK IN %d" % (int(m.back[0]) + 1), 50, 11, 11, 12)
    elif g.over:
        message("GAME OVER", 26, 15, 4, 3)
        message("SCORE %d" % g.score, 40, 15, 15, 15)
        if best and g.score >= best:
            message("NEW BEST", 50, 5, 15, 6)
        else:
            message("BEST %d" % best, 50, 11, 11, 12)
        message("A: again  B: title", 66, 11, 11, 12)
    elif g.msg_t > 0:
        message(g.msg, 14, 15, 13, 3)
