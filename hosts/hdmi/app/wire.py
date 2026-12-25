"""Ships and stations on the monitor: what cockpit.draw_ship draws, turned and put on the screen
in compiled code, in whole monitor pixels. Shapes it isn't for go to the game's own: those made of
several parts, a rock partly behind you, and anything so close that its lines go far off the view."""
import sys
from array import array

MOST = 128                  # edges
_P = array("i", bytes(4 * 16))          # x, y, z, the nine of its axes, ox, oy, focal, near
_W = array("i", bytes(4 * 6 * 96))      # each corner: screen x, y, seen, then its place
_PTS = array("i", bytes(4 * 4 * MOST))  # the lines: x, y * 2 (+ 1: a line to here)
_shapes = {}                            # a Blueprint's id -> (it, its numbers)


def _numbers(bp):
    """A Blueprint as one array: how many corners, faces and edges, then each (faces: the way
    they face, at most 1024 long so that the sums fit 32 bits, and a corner)."""
    out = [len(bp.verts), len(bp.normals), len(bp.edges)]
    for v in bp.verts:
        out.extend([int(c) for c in v])
    for (x, y, z), v in zip(bp.normals, bp.face_vert):
        big = max(abs(x), abs(y), abs(z), 1)
        if big > 590:       # (590 * sqrt 3 = 1022)
            x, y, z = x * 590 / big, y * 590 / big, z * 590 / big
        out.extend((int(x), int(y), int(z), v))
    for e in bp.edges:
        out.extend(e[:4])
    return array("i", out)


def _wire_py(p, s, w, pts):
    x, y, z, m0, m1, m2, m3, m4, m5, m6, m7, m8, ox, oy, f, near = p
    nv, nn, ne = s[0], s[1], s[2]
    i = 3
    for k in range(0, nv * 6, 6):
        vx, vy, vz = s[i], s[i + 1], s[i + 2]
        i += 3
        # places in quarter units
        qx = (x << 2) + ((vx * m0 + vy * m3 + vz * m6) >> 10)
        qy = (y << 2) + ((vx * m1 + vy * m4 + vz * m7) >> 10)
        qz = (z << 2) + ((vx * m2 + vy * m5 + vz * m8) >> 10)
        w[k + 3], w[k + 4], w[k + 5] = qx, qy, qz
        w[k + 2] = 0
        if qz >= near:
            w[k], w[k + 1], w[k + 2] = ox + qx * f // qz, oy - qy * f // qz, 1
    faces = i
    i += nn * 4
    n = 0
    for _ in range(ne):
        a, b = s[i] * 6, s[i + 1] * 6
        if w[a + 2] and w[b + 2]:
            for k in (2, 3):
                j = faces + s[i + k] * 4
                nx, ny, nz, v = s[j], s[j + 1], s[j + 2], s[j + 3]
                if v < 0:
                    ax, ay, az = x, y, z
                else:
                    ax, ay, az = w[v * 6 + 3] >> 2, w[v * 6 + 4] >> 2, w[v * 6 + 5] >> 2
                if (nx == 0 and ny == 0 and nz == 0) or (
                        ((nx * m0 + ny * m3 + nz * m6) >> 8) * ax + ((nx * m1 + ny * m4 + nz * m7) >> 8) * ay
                        + ((nx * m2 + ny * m5 + nz * m8) >> 8) * az < 0):
                    pts[n], pts[n + 1] = w[a], w[a + 1] << 1
                    pts[n + 2], pts[n + 3] = w[b], w[b + 1] << 1 | 1
                    n += 4
                    break
        i += 4
    return n


if sys.implementation.name == "micropython":
    import micropython

    @micropython.viper
    def _corners(p_, s_, w_) -> int:
        p = ptr32(p_)
        s = ptr32(s_)
        w = ptr32(w_)
        f = p[14]
        near = p[15]
        i = 3
        k = 0
        end = s[0] * 6
        while k < end:
            vx = s[i]
            vy = s[i + 1]
            vz = s[i + 2]
            i += 3
            t = vx * p[3]
            t += vy * p[6]
            t += vz * p[9]
            qx = (p[0] << 2) + (t >> 10)
            t = vx * p[4]
            t += vy * p[7]
            t += vz * p[10]
            qy = (p[1] << 2) + (t >> 10)
            t = vx * p[5]
            t += vy * p[8]
            t += vz * p[11]
            qz = (p[2] << 2) + (t >> 10)
            w[k + 3] = qx
            w[k + 4] = qy
            w[k + 5] = qz
            w[k + 2] = 0
            if qz >= near:
                w[k] = p[12] + (qx * f) // qz
                w[k + 1] = p[13] - (qy * f) // qz
                w[k + 2] = 1
            k += 6
        return i

    @micropython.viper
    def _faces(p_, s_, w_, i: int) -> int:
        """Which faces show, into w (after the corners' part of it, from 480 on)."""
        p = ptr32(p_)
        s = ptr32(s_)
        w = ptr32(w_)
        k = 480
        end = k + s[1]
        while k < end:
            nx = s[i]
            ny = s[i + 1]
            nz = s[i + 2]
            v = s[i + 3] * 6
            i += 4
            if v < 0:
                ax = p[0]
                ay = p[1]
                az = p[2]
            else:
                ax = w[v + 3] >> 2
                ay = w[v + 4] >> 2
                az = w[v + 5] >> 2
            t = nx * p[3]
            t += ny * p[6]
            t += nz * p[9]
            d = (t >> 8) * ax
            t = nx * p[4]
            t += ny * p[7]
            t += nz * p[10]
            d += (t >> 8) * ay
            t = nx * p[5]
            t += ny * p[8]
            t += nz * p[11]
            d += (t >> 8) * az
            if d < 0:
                w[k] = 1
            elif (nx | ny | nz) == 0:
                w[k] = 1
            else:
                w[k] = 0
            k += 1
        return i

    @micropython.viper
    def _edges(s_, w_, pts, i: int) -> int:
        s = ptr32(s_)
        w = ptr32(w_)
        q = ptr32(pts)
        n = 0
        end = i + (s[2] << 2)
        while i < end:
            if w[480 + s[i + 2]] | w[480 + s[i + 3]]:
                a = s[i] * 6
                b = s[i + 1] * 6
                if w[a + 2] & w[b + 2]:
                    q[n] = w[a]
                    q[n + 1] = w[a + 1] << 1
                    q[n + 2] = w[b]
                    q[n + 3] = (w[b + 1] << 1) | 1
                    n += 4
            i += 4
        return n

    def _wire(p, s, w, pts):
        return _edges(s, w, pts, _faces(p, s, w, _corners(p, s, w)))
else:
    _wire = _wire_py


def draw(ctx, ck, old, o, rgb, wire_min, solid):
    """As cockpit.draw_ship (old)."""
    bp = o.bp
    z = int(o.z)
    r = bp.isize
    if bp.parts or z <= r or ctx.scale != 2 or len(bp.edges) > MOST or len(bp.verts) > 80 or len(bp.normals) > 90:
        return old(ctx, o, rgb, wire_min, solid)
    x = int(o.x)
    y = int(o.y)
    F = ck.IFOCAL
    if z < ck.INEAR:
        return False
    sx = x * F // z
    sy = -(y * F // z)
    pr = r * F // z
    if sx - pr > ck.VIEW_HW or sx + pr < -ck.VIEW_HW or sy - pr > ck.VIEW_HH or sy + pr < -ck.VIEW_HH:
        return False
    if pr < wire_min or pr < 3 and wire_min > 0 or z > 60000 or (abs(x) + abs(y) + r) * F >= 8000 * (z - r) \
            or (solid and bp.name == "RING"):
        return old(ctx, o, rgb, wire_min, solid)
    col = ck.RED if o.hit > 0 else rgb or ck.COLOUR[o.kind]
    kept = _shapes.get(id(bp))
    if kept is None or kept[0] is not bp:
        if len(_shapes) > 60:
            _shapes.clear()
        kept = _shapes[id(bp)] = (bp, _numbers(bp))
    p = _P
    p[0], p[1], p[2] = x, y, z
    if getattr(o, "mstale", False):     # its axes in whole numbers (game.Obj.m)
        m = o.mi
        for i in range(9):
            p[3 + i] = m[i] >> 2
    else:
        m = o.m
        for i in range(9):
            p[3 + i] = int(m[i] * 4096)
    ox, oy = int(ctx.ox), int(ctx.oy)
    p[12], p[13], p[14], p[15] = ox, oy, 2 * F, 4 * ck.INEAR
    w = _W
    n = _wire(p, kept[1], w, _PTS)
    if solid:
        pts = []
        for i in bp.core:
            i *= 6
            if not w[i + 2]:
                break
            pts.append(((w[i] - ox) >> 1, (w[i + 1] - oy) >> 1))
        else:
            ck._fill_pts(ctx, pts, col)
    if n:
        ctx.shape(_PTS, 0, None, col, n)
    return True
