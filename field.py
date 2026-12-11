"""Capture Flag's asteroid field (build 224, plans/MULTIPLAYER_EXTRAS.md section 4).

The host picks a seed and sends it in START; every device makes the same field from
it (make), so the rocks cost nothing on the radio. Rules only: no badge imports.

The rocks are rock_ships.py's nine shapes (three designs, each SMALL, MEDIUM, LARGE).
They stay where they are, turn slowly (each about one of its own axes, by the match's
time, so every device has them the same way round) and can't be destroyed: ramming
one bounces and hurts, a laser stops at one, a missile touching one explodes, and
there is no missile lock through one (game.py: Obj.rock_r, Game.field).

The field: FIELD_LARGE large rocks near the middle (where the fight is), FIELD_MEDIUM
medium and FIELD_SMALL small further out, none within CLEAR of the line from a team's
ring back past its start (so the starts and the rings are open), none touching another.
DENSE (make(seed, True), Pi-only games) is a sphere (build 231): DENSE_* of each inside
SPHERE_R, crowded in the middle and thinning out, the tubes still open.
The first large rock is always a lump across the middle of the line between the rings
(the blocker, build 226). Every straight line from one ring to the other crosses the
middle within a ring's radius (duel.RING_R, 480) of the line between their centres, and
the lump's faces are at least 636 from its middle (the game's sphere, rock_r, 881), so
less BLOCK_XY across the diagonal (141) that still covers it: no flight is direct.

Random numbers come from our own generator (_Rand), not the random module: MicroPython's
random isn't CPython's, and every device must draw the same field.
"""
import math

from . import game

FIELD_LARGE = 4
FIELD_MEDIUM = 8
FIELD_SMALL = 12
# DENSE (Pi-only games: duel.DENSE_DEVICES; build 227, a sphere since build 231, Brian):
# every rock wholly inside a sphere of SPHERE_R round the middle (the rings at 5000, the starts
# at 6500 inside it), the large ones within LARGE_K of it, the medium MEDIUM_K, the small all
# of it. The sphere is also the playing field's edge in every Capture Flag game (DENSE since
# build 231, every field since 264; duel.py: a warning, then RETURN TO FIELD, then out of the
# match), never drawn.
SPHERE_R = 10000
DENSE_LARGE = 12
DENSE_MEDIUM = 36
DENSE_SMALL = 60
# HUGE (build 237, games of Pi 5s and computers only: duel.HUGE_DEVICES; Brian: 432 rocks): DENSE
# times HUGE_K at the same crowding, so the sphere is HUGE_K's cube root bigger (a whole number
# here, so every device works out the same field)
HUGE_K = 4
HUGE_R = 15874          # SPHERE_R * 4 ** (1 / 3)
LARGE_K = 0.55
MEDIUM_K = 0.8
FIELD_X = 4500          # the field: x within this either side of the middle,
FIELD_Y = 2000          # y within this,
FIELD_Z = 5500          # and z (the rings are at +-5000: duel.RING_Z)
LARGE_Z = 2500          # the large rocks within this of the middle along z,
MEDIUM_Z = 4500         # the medium ones within this
CLEAR = 1800            # nothing within this (plus its size) of the tube from a ring back
CLEAR_FROM = 3500       # from this far along z from the middle
CLEAR_TO = 7500         # to this far (past the starts: duel.RING_Z + RING_BEHIND = 6500)
RING_Z = 5000           # the rings' NORMAL distance (duel.RING_Z), which the numbers above are for
EDGE_ROOM = 4000        # a DENSE / HUGE edge at least this far past FAR rings (build 261)
GAP = 300               # rocks at least this far apart (surface to surface)
BLOCK_XY = 100          # the blocker: a large lump this close to the line between the rings
BLOCK_Z = 300           # and this close to the middle along z (build 226)
SPIN_MIN = 0.02         # radians a second each rock turns, from this
SPIN_MAX = 0.07         # to this
SMALL, MEDIUM, LARGE = 0, 1, 2      # the sizes, as rock_ships.ROCKS's order within a design
LUMP, SPLINTER, CHUNK = 0, 1, 2     # the designs

_BPS = None


def blueprints():
    """The nine rock blueprints, rock_ships.ROCKS's order: design * 3 + size."""
    global _BPS
    if _BPS is None:
        from . import rock_ships
        _BPS = [game.Blueprint(e) for e in rock_ships.ROCKS]
    return _BPS


class _Rand:
    """A small generator that gives the same numbers on every device (xorshift32)."""

    def __init__(self, seed):
        self.s = (seed * 2654435761 + 12345) & 0xFFFFFFFF or 1
        for _ in range(8):      # stir: nearby seeds give quite different fields
            self.next()

    def next(self):
        s = self.s
        s ^= (s << 13) & 0xFFFFFFFF
        s ^= s >> 17
        s ^= (s << 5) & 0xFFFFFFFF
        self.s = s
        return s

    def below(self, n):
        return (self.next() >> 8) % n       # (the high bits: the low ones repeat soonest)

    def within(self, a):
        """A whole number from -a to a."""
        return self.below(2 * a + 1) - a


class Rock:
    """One rock of the field: its shape (blueprints() number), where it is in the world
    (whole numbers), its axes (side, roof, nose x 16384, whole numbers), the two of them
    it turns between (0 side, 1 roof, 2 nose) and how fast, and its size for the game's
    tests: r (a sphere: collisions, lasers, lock) and box (a splinter's, game.Obj.box)."""

    def __init__(self, shape, x, y, z, axes, turn, spin):
        self.shape = shape
        self.x, self.y, self.z = x, y, z
        self.axes = axes
        self.turn = turn
        self.spin = spin
        bp = blueprints()[shape]
        self.size = shape % 3
        self.design = shape // 3
        d = 0.0
        for vx, vy, vz in bp.verts:
            d += math.sqrt(vx * vx + vy * vy + vz * vz)
        self.r = int(d / len(bp.verts))     # its middle radius (lumps and chunks are round)
        self.far = bp.isize                 # its furthest corner
        self.out = [0] * 9                  # axes_at's (made once)

    def axes_at(self, t):
        """Its axes at match time t (x 16384, whole numbers; the same list each call)."""
        a = self.spin * t
        c = int(math.cos(a) * 16384)
        s = int(math.sin(a) * 16384)
        b = self.axes
        o = self.out
        o[:] = b
        p, q = self.turn
        p *= 3
        q *= 3
        for k in (0, 1, 2):
            u = b[p + k]
            v = b[q + k]
            o[p + k] = (c * u + s * v + 8192) >> 14
            o[q + k] = (c * v - s * u + 8192) >> 14
        return o


def _axes(rnd):
    """Random axes (rows side, roof, nose, x 16384)."""
    while True:
        n = (rnd.within(1000), rnd.within(1000), rnd.within(1000))
        ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if 100 < ln <= 1000:
            break
    nz = (n[0] / ln, n[1] / ln, n[2] / ln)
    up = (0.0, 1.0, 0.0) if abs(nz[1]) < 0.9 else (1.0, 0.0, 0.0)
    sx = (up[1] * nz[2] - up[2] * nz[1], up[2] * nz[0] - up[0] * nz[2], up[0] * nz[1] - up[1] * nz[0])
    ln = math.sqrt(sx[0] * sx[0] + sx[1] * sx[1] + sx[2] * sx[2])
    sx = (sx[0] / ln, sx[1] / ln, sx[2] / ln)
    ry = (nz[1] * sx[2] - nz[2] * sx[1], nz[2] * sx[0] - nz[0] * sx[2], nz[0] * sx[1] - nz[1] * sx[0])
    return [int(v * 16384) for v in sx + ry + nz]


def _clear(x, y, z, r, tube=(CLEAR_FROM, CLEAR_TO)):
    """Not in either team's open tube (from CLEAR_FROM to CLEAR_TO along z, round the axis;
    tube: (from, to), moved with the rings by make)."""
    c_from, c_to = tube
    for s in (-1, 1):
        zz = z * s
        if zz < c_from:
            dz = c_from - zz
        elif zz > c_to:
            dz = zz - c_to
        else:
            dz = 0
        if x * x + y * y + dz * dz < (CLEAR + r) ** 2:
            return False
    return True


def _spin(rnd):
    """How fast a rock turns (radians a second, either way)."""
    spin = SPIN_MIN + (SPIN_MAX - SPIN_MIN) * rnd.below(1001) / 1000.0
    return -spin if rnd.below(2) else spin


def sphere_r(kind, ring_z=RING_Z):
    """The playing field's edge for a field kind (duel.FIELD_NAMES): DENSE's or HUGE's sphere,
    made bigger if need be so the starts behind FAR rings (ring_z) are well inside it (build 261)."""
    return max(HUGE_R if kind == 3 else SPHERE_R, int(ring_z) + EDGE_ROOM)


def make(seed, dense=False, ring_z=RING_Z):
    """The field for seed (0-65535): a list of Rock, the blocker first, then the other large
    ones. dense: DENSE's (build 227; True or 1), more rocks and some behind the rings, or 3
    HUGE's (build 237: duel.FIELD_HUGE); 0 or False NORMAL. ring_z: how far the rings are from
    the middle (the host's RINGS, build 261): NORMAL's field spreads along z with them, and the
    open tubes move with them (the same field as before at RING_Z)."""
    ring_z = int(ring_z)
    tube = (ring_z - (RING_Z - CLEAR_FROM), ring_z + (CLEAR_TO - RING_Z))
    rnd = _Rand(seed)
    rocks = [Rock(LUMP * 3 + LARGE, rnd.within(BLOCK_XY), rnd.within(BLOCK_XY),
                  rnd.within(BLOCK_Z), _axes(rnd), (0, 1), _spin(rnd))]
    if dense == 3:
        return _sphere(rnd, rocks, tube, HUGE_K, HUGE_R)
    if dense:
        return _sphere(rnd, rocks, tube)
    else:
        groups = ((LARGE, FIELD_LARGE - 1, LARGE_Z * ring_z // RING_Z),
                  (MEDIUM, FIELD_MEDIUM, MEDIUM_Z * ring_z // RING_Z),
                  (SMALL, FIELD_SMALL, FIELD_Z * ring_z // RING_Z))
    wx = FIELD_X
    for size, n, zr in groups:
        made = 0
        tries = 0
        while made < n and tries < 400:
            tries += 1
            design = rnd.below(3)
            shape = design * 3 + size
            far = blueprints()[shape].isize
            x = rnd.within(wx)
            y = rnd.within(FIELD_Y)
            z = rnd.within(zr)
            if not _clear(x, y, z, far, tube):
                continue
            if any((x - o.x) ** 2 + (y - o.y) ** 2 + (z - o.z) ** 2 < (far + o.far + GAP) ** 2
                   for o in rocks):
                continue
            axes = _axes(rnd)
            turn = (0, 1) if design != SPLINTER else (1, 2)     # a splinter tumbles end over end
            rocks.append(Rock(shape, x, y, z, axes, turn, _spin(rnd)))
            made += 1
    return rocks


def _sphere(rnd, rocks, tube, mul=1, big_r=None):
    """DENSE's rocks after the blocker (rocks[0]): inside SPHERE_R (build 231); HUGE's
    (mul HUGE_K inside big_r HUGE_R, build 237)."""
    big_r = big_r or SPHERE_R
    for size, n, k in ((LARGE, DENSE_LARGE * mul - 1, LARGE_K), (MEDIUM, DENSE_MEDIUM * mul, MEDIUM_K),
                       (SMALL, DENSE_SMALL * mul, 1.0)):
        rr = int(big_r * k)
        made = 0
        tries = 0
        while made < n and tries < 3000 * mul:
            tries += 1
            design = rnd.below(3)
            shape = design * 3 + size
            far = blueprints()[shape].isize
            x = rnd.within(rr)
            y = rnd.within(rr)
            z = rnd.within(rr)
            if x * x + y * y + z * z > (rr - far) * (rr - far):
                continue        # (all of it inside)
            if not _clear(x, y, z, far, tube):
                continue
            if any((x - o.x) ** 2 + (y - o.y) ** 2 + (z - o.z) ** 2 < (far + o.far + GAP) ** 2
                   for o in rocks):
                continue
            turn = (0, 1) if design != SPLINTER else (1, 2)
            rocks.append(Rock(shape, x, y, z, _axes(rnd), turn, _spin(rnd)))
            made += 1
    return rocks
