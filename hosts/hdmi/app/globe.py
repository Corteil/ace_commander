"""The planet and the sun on the monitor, to their true edge: what cockpit._globe draws, worked
out for this screen in compiled code. (Each took the badge 8 ms point by point; now about 1.)

The edge of a sphere is a circle of directions round its centre's. Turned so that the circle
starts at its point furthest ahead, the part in front of you is the same angle either way from
there: only that part is worked out, however near the planet is."""
import math
import sys
from array import array

N = 1024                    # directions round the table
ONE = 16384
ZMIN = 0.7                  # directions further than 46 degrees off ahead are left out: the
                            # view's corners are 41 off
COS = array("i", [round(math.cos(i * math.pi * 2 / N) * ONE) for i in range(N)])
_P = array("i", bytes(4 * 9))           # what _edge needs
_PTS = array("i", bytes(4 * 160))       # the shape: x, y * 2 (+ 1: a line to here), in pixels
_FX, _FY, _FE = [0] * 24, [0] * 24, [False] * 24


def _edge_py(pts, p, cos, first, step, count):
    """count points round the edge from table place first (in 1/256ths), step apart."""
    cx, cy, cz, ux, uy, uz, vx, vy, f = p
    for i in range(count):
        a = (first + i * step) >> 8
        co, si = cos[a & 1023], cos[(a - 256) & 1023]
        x = cx + ((ux * co + vx * si) >> 14)
        y = cy + ((uy * co + vy * si) >> 14)
        z = cz + ((uz * co) >> 14)
        pts[i * 2] = 320 + f * x // z
        pts[i * 2 + 1] = (180 - f * y // z) << 1 | (1 if i else 0)


if sys.implementation.name == "micropython":
    import micropython

    @micropython.viper
    def _edge(pts, p_, cos, first: int, step: int, count: int):
        q = ptr32(pts)
        p = ptr32(p_)
        c = ptr32(cos)
        i = 0
        a = first
        while i < count:
            k = a >> 8
            co = c[k & 1023]
            si = c[(k - 256) & 1023]
            t = p[3] * co
            t += p[6] * si
            x = p[0] + (t >> 14)
            t = p[4] * co
            t += p[7] * si
            y = p[1] + (t >> 14)
            t = p[5] * co
            z = p[2] + (t >> 14)
            f = p[8]
            j = i << 1
            q[j] = 320 + (f * x) // z
            y = 180 - (f * y) // z
            y = y << 1
            if i:
                y |= 1
            q[j + 1] = y
            a += step
            i += 1
else:
    _edge = _edge_py


def draw(ctx, ck, cx, cy, cz, rad, fill, edge=None):
    """As cockpit._globe. ctx has its (0, 0) at the middle of the view, two pixels a unit."""
    d2 = cx * cx + cy * cy + cz * cz
    if d2 <= rad * rad:                 # inside it
        ctx.rgb(*fill).rectangle(-160, -90, 320, 180).fill()
        return
    F = ck.FOCAL
    if cz > 0 and rad * F < 3 * cz:     # tiny: a disc, its edge another behind it
        k = F / cz
        x, y, r = cx * k, -cy * k, rad * k
        if -170 < x < 170 and -100 < y < 100:
            if edge is not None:
                ctx.rgb(*edge).arc(x, y, r + 0.5, 0, 7).fill()
            ctx.rgb(*fill).arc(x, y, r - 0.5 if r > 1 else r, 0, 7).fill()
        return
    d = math.sqrt(d2)
    cx /= d
    cy /= d
    cz /= d
    sa = rad / d                        # sin and cos of its angular radius
    ca = math.sqrt(1.0 - sa * sa)
    side = math.sqrt(1.0 - cz * cz) if -1.0 < cz < 1.0 else 0.0
    mid = cz * ca                       # the edge's z: mid + sa * side * cos(angle round)
    if mid + sa * side < ZMIN:          # none of the edge is ahead: all of the view, or none
        if cz >= ca:
            ctx.rgb(*fill).rectangle(-160, -90, 320, 180).fill()
        return
    p = _P
    p[0], p[1], p[2] = int(cx * ca * ONE), int(cy * ca * ONE), int(mid * ONE)
    k = sa * ONE
    if side > 0.0005:                   # u: towards the furthest ahead. v: across it
        q = k / side
        p[3], p[4], p[5] = int(-cx * cz * q), int(-cy * cz * q), int(side * k)
        p[6], p[7] = int(cy * q), int(-cx * q)
    else:                               # dead ahead
        p[3], p[4], p[5], p[6], p[7] = int(k), 0, 0, 0, int(k)
    p[8] = int(2 * F)
    pts = _PTS
    if mid - sa * side >= ZMIN:         # all of it ahead
        size = F * sa / cz              # about its size, in units
        m = 64 if size > 40 else 40 if size > 15 else 24
        _edge(pts, p, COS, 0, N * 256 // m, m)
        n = line = 2 * m
        if edge is not None:            # and back to the start
            pts[n], pts[n + 1] = pts[0], pts[1] | 1
            line += 2
    else:
        half = int(math.acos((ZMIN - mid) / (sa * side)) * N * 256 / ck.TAU)
        m = 41
        _edge(pts, p, COS, -half, half // 20, m)
        n = line = 2 * m
        # closed off the screen, round the way that is inside it
        q = ck._far_arc(_FX, _FY, _FE, 0, (pts[n - 2] - 320) / 2, ((pts[n - 1] >> 1) - 180) / 2,
                        (pts[0] - 320) / 2, ((pts[1] >> 1) - 180) / 2, cx, cy, cz, ca)
        for i in range(q):
            pts[n], pts[n + 1] = 320 + 2 * _FX[i], (180 + 2 * _FY[i]) << 1
            n += 2
    ctx.shape(pts, n, fill, edge, line if edge is not None else 0)
