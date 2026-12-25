#!/usr/bin/env python3
"""globe.py and wire.py, the cockpit's quicker drawing: planets against the exact geometry, ships
against the game's own draw_ship.   python3 hosts/hdmi/tests/test_draw.py"""
import gc
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots
import globe
import wire

ck = shots.ck
R = random.Random(7)
m = shots.Fake()


def begin():
    c = m.ctx
    c.ox, c.oy, c.scale, c.line_width = 320, 180, 2, 1
    ck.VIEW_HW, ck.VIEW_HH = 160, 90
    return c


# ---- planets: each pixel's line of sight goes through the sphere or it doesn't ----
worst = tried = drawn = 0
for i in range(400):
    d = R.choice((1.01, 1.05, 1.2, 1.5, 2, 3, 6, 15)) * R.uniform(1, 1.1)
    a, b = R.uniform(-3.1, 3.1) if i % 3 else R.uniform(-0.6, 0.6), R.uniform(-1.5, 1.5) if i % 3 else R.uniform(-.4, .4)
    if i % 50 == 0:
        a = b = 0.0
    c = (d * math.sin(a) * math.cos(b), d * math.sin(b), d * math.cos(a) * math.cos(b))
    rad = 20000.0
    globe.draw(begin(), ck, c[0] * rad, c[1] * rad, c[2] * rad, rad, (0.0, 0.0, 1.0))
    m.show()
    bad = lit = 0
    for y in range(0, 360, 6):
        for x in range(0, 640, 6):
            v = ((x + 0.5 - 320) / 416, -(y + 0.5 - 180) / 416, 1.0)
            t = sum(p * q for p, q in zip(v, c))
            vv = sum(p * p for p in v)
            gap = sum(q * q for q in c) - (t * t / vv)      # nearest approach, squared
            inside = t > 0 and gap < 1
            seen = m.screen.pixel(x, y)[2] > 100
            lit += inside
            if inside != seen and abs(math.sqrt(max(0, gap)) - 1) * 416 / d > 1.6:   # (1.6 pixels)
                bad += 1
    tried += 1
    drawn += lit > 0
    worst = max(worst, bad)
    assert bad <= 2, ("planet", i, d, a, b, bad, lit)
print("planets: %d places, %d with some in view, most points wrong %d" % (tried, drawn, worst))

# ---- ships ----
r = shots.Run()
r.app._start_flight(False)
G = sys.modules[shots.PKG + ".game"]
bps = {b.name + b.title: b for b in gc.get_objects() if isinstance(b, G.Blueprint)}
assert len(bps) > 10, len(bps)
real = m.ctx
now = []


class Lines:
    """Takes both kinds of drawing, and keeps the lines."""
    ox, oy, scale, line_width = 320, 180, 2, 1

    def rgb(self, *a):
        return self

    def begin_path(self):
        return self

    def move_to(self, x, y):
        self.at = (x * 2 + 320, y * 2 + 180)

    def line_to(self, x, y):
        now.append(self.at + (x * 2 + 320, y * 2 + 180))
        self.at = now[-1][2:]

    def rectangle(self, *a):
        now.append(a)
        return self

    def fill(self):
        del now[:0]

    def stroke(self):
        pass

    def shape(self, pts, n, fill, edge, line):
        for i in range(0, line, 4):
            assert pts[i + 1] & 1 == 0 and pts[i + 3] & 1
            now.append((pts[i], pts[i + 1] >> 1, pts[i + 2], pts[i + 3] >> 1))


old = [c.cell_contents for c in ck.draw_ship.__closure__ if callable(c.cell_contents)
       and c.cell_contents.__name__ == "draw_ship"][0]
ctx = Lines()
same = total = quick = 0
far = 0.0
for name, bp in sorted(bps.items()):
    for i in range(60):
        o = G.Obj(bp, "ship", R.uniform(-900, 900), R.uniform(-600, 600), bp.isize * R.uniform(1.3, 6) + 100)
        axes = []
        a, b, c = [R.uniform(-3, 3) for _ in range(3)]
        ca, sa, cb, sb, cc, sc = [f(v) for v in (a, b, c) for f in (math.cos, math.sin)]
        o.m = [cb * cc, cb * sc, -sb, sa * sb * cc - ca * sc, sa * sb * sc + ca * cc, sa * cb,
               ca * sb * cc + sa * sc, ca * sb * sc - sa * cc, ca * cb]
        ck.VIEW_HW, ck.VIEW_HH = 160, 90
        del now[:]
        x = old(ctx, o, None, ck.WIRE_MIN, False)
        want = list(now)
        del now[:]
        y = ck.draw_ship(ctx, o, None, ck.WIRE_MIN, False)
        assert bool(x) == bool(y), (name, x, y)
        total += 1
        if len(want) == len(now):
            same += 1
            slack = 4 + 1000 / o.z * 4
            for p, q in zip(want, now):
                e = max(abs(s - t) for s, t in zip(p, q))
                assert e <= slack + max(abs(v) for v in p) * 0.02, (name, e, slack, p, q, o.z)
                far = max(far, e)
print("ships: %d shapes, %d drawn, %d with the same lines, furthest apart %.1f pixels" % (len(bps), total, same, far))
assert same > total * 0.98
print("test_draw.py: all passed")
