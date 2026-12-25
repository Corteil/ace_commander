"""Cockpit view for the flight game: ships, radar and gauges on the round
240x240 screen (origin at the centre, y down).

Measured on the badge, a filled rectangle costs about 0.03 ms, a line about
0.35 ms and a piece of text about 4 ms. So everything that is drawn every
frame is built from rectangles where it can be, including the numbers, and
text is kept for messages that only show now and then.
"""
import math

try:
    from . import config
    from .layout import BADGE as _BADGE
except ImportError:     # imported on its own (tests/test_game.py)
    import config
    from layout import BADGE as _BADGE

try:
    from time import ticks_us as _tus, ticks_diff as _tdiff
except ImportError:     # off the badge
    from time import perf_counter as _pc

    def _tus():
        return int(_pc() * 1000000)

    def _tdiff(a, b):
        return a - b
# microseconds spent drawing the sun, planet and station since the game last
# read it, while PERF lines are printed (config.perf_log); None: not timed
T_SPACE = [0] if config.perf_log else None

FOCAL = 208.0    # pixels; gives a field of view of about 60 degrees
VIEW_NAMES = ("FRONT", "REAR", "LEFT", "RIGHT")   # as game.VIEW_NAMES; this module imports no game
NEAR = 30.0      # nothing closer than this is drawn
# Half the 3D view's width and height in pixels, about the ctx origin. 120 and 120 is the
# Tildagon's 240x240 view. draw_world and draw_tunnel set them from the layout
# (layout.py, config.layout) and draw_hud puts them back.
VIEW_HW = 120
VIEW_HH = 120
TAU = 2 * math.pi
MENU_K = config.menu_k      # list menus' spacing (1 on the badge; see menu_rows)
WIRE_MIN = config.wire_min   # ships that look smaller than this (pixels) are drawn as a marker
STREAK_MIN = 300  # world units: the shortest stardust streak with the jump drive on

RADAR_Y = 88
RADAR_RX = 58
RADAR_RY = 24
RADAR_RANGE = 10000.0
RADAR_GRID = (0.85, 0.85, 0.9)  # the radar's ellipse and cross and the compass ring: near
                                # white, the same on every device (Brian, build 139; the Pi's
                                # SCAN_RGB; was 0.38, 0.38, 0.48 on the badge and the Tufty)
_RADAR = tuple(
    (RADAR_RX * math.cos(i * TAU / 24) - 0.75, RADAR_Y + RADAR_RY * math.sin(i * TAU / 24) - 0.75)
    for i in range(24)
)

_RADAR_R = int(RADAR_RANGE)
_RADAR_R2 = _RADAR_R * _RADAR_R

WHITE = (1, 1, 1)
DIM = (0.2, 0.2, 0.26)
GREEN = (0.3, 1, 0.4)
YELLOW = (1, 0.85, 0.2)
RED = (1, 0.25, 0.2)
ORANGE = (1, 0.55, 0.1)
CYAN = (0.3, 0.9, 1)
MAGENTA = (1, 0.3, 1)
LIGHT_PURPLE = (0.75, 0.6, 1)
POLICE_BLUE = (0.35, 0.5, 1)
GREY = (0.7, 0.7, 0.75)
# your laser's beam, by type (game.LASERS); the LEDs flash the same colour on
# each shot. Enemy lasers are ORANGE, which none of these is.
LASER_COLOURS = {
    "pulse": MAGENTA,
    "beam": (0.25, 0.5, 1),
    "military": GREEN,
    "mining": YELLOW,
}
# enemy missiles are orange like enemy lasers (all enemy fire), yours light purple
ROCK_RADAR = (0.45, 0.38, 0.3)  # Capture Flag's rocks on the radar (build 224): dim, so ships stand out
UPGRADE_RGB = GREEN     # a practice upgrade canister (game.UPGRADES), on screen and radar
COLOUR = {"ship": WHITE, "rock": GREY, "can": YELLOW, "missile": ORANGE, "pmissile": LIGHT_PURPLE,
          "station": WHITE, "player": (0.3, 0.9, 1),     # player: another player's ship (duel.py)
          "npc": WHITE, "convoy": YELLOW, "mark": GREY}   # the host's ships, the convoy, rings
PLANET = (0.35, 0.6, 1)
# each system's planet is one of these, picked from its number (Space.planet):
# (the disc's colour, its outline's)
PLANET_COLOURS = (
    ((0.12, 0.25, 0.55), (0.35, 0.6, 1)),       # ocean blue
    ((0.12, 0.4, 0.18), (0.4, 0.9, 0.45)),      # green
    ((0.5, 0.38, 0.2), (0.95, 0.75, 0.45)),     # desert
    ((0.5, 0.18, 0.12), (1, 0.45, 0.3)),        # red
    ((0.32, 0.32, 0.36), (0.75, 0.75, 0.8)),    # grey
    ((0.32, 0.16, 0.45), (0.75, 0.5, 1)),       # purple
    ((0.1, 0.38, 0.4), (0.4, 0.9, 0.9)),        # teal
)
SUN = (1, 0.8, 0.25)
# each system's sun is one of these, picked from its number (Space.sun)
SUN_COLOURS = (
    (1, 0.35, 0.2),     # red
    (1, 0.6, 0.2),      # orange
    (1, 0.8, 0.25),     # yellow
    (1, 0.95, 0.8),     # white
    (0.7, 0.85, 1),     # blue-white
)

# seven-segment digits: which of the segments a-g are lit for 0-9
_SEGS = ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgedc", "abc", "abcdefg", "abcdfg")


def _digit_rects(w, h, t):
    """For each digit, the rectangles (x, y, w, h) that draw it in a w by h cell."""
    half = (h - t) / 2.0
    seg = {
        "a": (0, 0, w, t),
        "b": (w - t, 0, t, half + t),
        "c": (w - t, half, t, half + t),
        "d": (0, h - t, w, t),
        "e": (0, half, t, half + t),
        "f": (0, 0, t, half + t),
        "g": (0, half, w, t),
    }
    return tuple(tuple(seg[c] for c in segs) for segs in _SEGS)


_BIG = (7, 11, 2, _digit_rects(7, 11, 2))      # (width, height, thickness, rectangles)
_SMALL = (4, 7, 1, _digit_rects(4, 7, 1))


def number(ctx, value, x, y, font=_BIG, align=0):
    """Draw a whole number out of rectangles in the current colour. (x, y) is
    the top of the number: its centre for align 0, its left edge for align -1,
    its right edge for align 1. Returns the width drawn."""
    w, h, t, rects = font
    s = str(int(value))
    step = w + t + 1
    width = len(s) * step - (t + 1)
    if align == 0:
        x -= width / 2.0
    elif align > 0:
        x -= width
    for ch in s:
        if ch != "-":
            for rx, ry, rw, rh in rects[ord(ch) - 48]:
                ctx.rectangle(x + rx, y + ry, rw, rh).fill()
        x += step
    return width


def menu_rows(rows, step):
    """A list menu's lines shown at once and their spacing: as given on the badge;
    with MENU_K (a host with bigger text) fewer lines, further apart, in about
    the same height."""
    if MENU_K == 1:
        return rows, step
    return max(2, int(rows / MENU_K)), step * MENU_K


def menu_lines(ctx, items, sel, y, step, rows, faded=()):
    """A list of setting lines from y down, sel highlighted, at most rows of
    them (Options with TEXT ENTRY has nine lines, the hints sit below eight:
    build 131). A longer list loops (Brian: "make the menu items loop"): the
    chosen line stays in the middle and the list goes on round past its ends,
    a short dim rule where the last line meets the first. faded: the lines that
    can't change here (OPTIONS, build 202), drawn dimmer."""
    rows, step = menu_rows(rows, step)
    n = len(items)
    if n <= rows:
        for i in range(n):          # the chosen line green, no box (build 136)
            text(ctx, items[i], 0, y, 13, _menu_rgb(i, sel, faded))
            y += step
        return y
    first = sel - rows // 2
    for k in range(rows):
        i = (first + k) % n
        if i == 0 and k > 0:        # the end of the list: back to its start
            ctx.rgb(*DIM).rectangle(-20, y - step // 2, 40, 1).fill()
        text(ctx, items[i], 0, y, 13, _menu_rgb(i, sel, faded))
        y += step
    return y


FADED = (0.4, 0.4, 0.46)        # a menu line that can't change here
FADED_SEL = (0.25, 0.55, 0.3)   # and chosen


def _menu_rgb(i, sel, faded):
    if i in faded:
        return FADED_SEL if i == sel else FADED
    return GREEN if i == sel else GREY


class _Show:
    """A ship as draw_ship wants it, for the pages that show one turning (spin_ship)."""
    kind = "ship"
    hit = 0.0

    def __init__(self, bp):
        self.bp = bp
        self.x = self.y = self.z = 0.0
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


def spin_ship(ctx, bp, a, py, rgb, px=60.0, qx=0, wide=0):
    """bp turned a radians, its middle py pixels above the screen's middle (and qx right of
    it), scaled to about px pixels across: the Shipyard, the Hangar, the Repair Shop and the
    ship picker (build 240; it was docked.py's). wide: config.wide, kept to the ship's shape."""
    o = _Show(bp)
    z = max(200.0, bp.size * FOCAL / px)
    o.z = z
    o.x = qx * z / FOCAL
    o.y = py * z / FOCAL
    ca, sa = math.cos(a), math.sin(a)
    t = 0.35
    ct, st = math.cos(t), math.sin(t)
    o.m = [ca, -sa * st, sa * ct, 0.0, ct, st, -sa, -ca * st, ca * ct]
    if wide:                # the host stretches across by up to this: keep the ship's shape
        q = 1.0 / wide
        o.m[0] *= q
        o.m[3] *= q
        o.m[6] *= q
    draw_ship(ctx, o, rgb, 3, True)


def text(ctx, s, x, y, size, rgb, align=0):
    """Text centred on (x, y), or with align -1 starting at x, 1 ending at x."""
    ctx.font_size = size
    ctx.text_align = ctx.CENTER if align == 0 else (ctx.LEFT if align < 0 else ctx.RIGHT)
    ctx.text_baseline = ctx.MIDDLE
    ctx.rgb(*rgb).move_to(x, y).text(s)


BANNER_ALPHA = 0.996        # marks a banner (hosts/fit_core.py BANNER_ALPHA, the same)


def banner(ctx, s, size=12, rgb=(1.0, 1.0, 1.0), x=0):
    """A word over the top of the screen that takes no part in its layout (build 245, Brian:
    FLYING "superimposed at the top of the screen, but has no effect on layout"): drawn at
    y -100 here; the wide hosts' fitting leaves it out and puts it at their window's top,
    above x (canvas units: over the ship it names on a side-by-side page)."""
    ctx.font_size = size
    ctx.text_align = ctx.CENTER
    ctx.text_baseline = ctx.MIDDLE
    ctx.rgba(rgb[0], rgb[1], rgb[2], BANNER_ALPHA).move_to(x, -100).text(s)


TAG_RGB = (0.85, 0.85, 0.85)


def dev_tag(ctx, tag, x, y, size=9):
    """A device's tag (duel.DEV_TAGS: B, T, P4, CZ, P5; build 238): its letters in black on a
    light box, its left edge at x, centred on y. Returns how wide it is: the same for every
    tag (two letters' width), so the names after them line up (Brian, build 241)."""
    w = int(2 * size * 0.62) + 4
    h = size + 2
    ctx.rgb(*TAG_RGB).rectangle(x, y - h // 2, w, h).fill()
    text(ctx, tag, x + w // 2, y, size, (0, 0, 0))
    return w


COUNT_SIZE = 140        # a match's countdown: 3, 2, 1 in the middle of the view (build 205, Brian;
                        # 72 until 2026-12-09: "the count down text should be large across all
                        # screens"; the server's output too)
GO_SIZE = 100           # and GO!


def draw_countdown(ctx, g, y=0):
    """Multiplayer's 3, 2, 1, GO! (duel._countdown says them as messages), large in the
    middle of the view instead of the message line. Returns True if drawn."""
    if g.msg_t <= 0 or getattr(g, "net", None) is None:
        return False
    m = g.msg
    if m == "GO!":
        size = GO_SIZE
    elif m and m.isdigit() and getattr(g.net, "count_t", 0) > 0:
        size = COUNT_SIZE
    else:
        return False
    text(ctx, m, 1, y + 1, size, (0, 0, 0))     # a shadow, so it reads against anything
    text(ctx, m, 0, y, size, YELLOW)
    m = getattr(g.net, "opening", None) if size == COUNT_SIZE else None
    if m:                       # over the number: FREE FOR ALL: FIRST TO 5, RED TEAM, ROUND 2
        ctx.rgba(0, 0, 0, 0.6).rectangle(-92, y - 75, 184, 18).fill()
        text(ctx, m, 0, y - 66, 13, YELLOW)
    return True


# On the badge every float result is a new 16-byte object on the heap, and a
# frame that makes many of them soon has to stop for a garbage collection.
# Small whole numbers cost nothing, so the loops below work in whole numbers:
# positions in world units, directions times 4096, and screen positions in
# whole pixels.
IFOCAL = int(FOCAL)
INEAR = int(NEAR)
_PX = [0] * 96      # screen x of each vertex of the ship being drawn
_PY = [0] * 96      # screen y
_OK = [False] * 96  # False if the vertex is behind the viewer
_VIS = [False] * 64  # which faces of the ship being drawn can be seen
_PZ = [0] * 96      # how far away each vertex is
_VX = [0] * 96      # and where it is across and up, before the perspective
_CX = [0]           # _cut's point on screen (build 230: a rock cut at the near plane)
_CY = [0]
_VY = [0] * 96


def draw_ship(ctx, o, rgb=None, wire_min=WIRE_MIN, solid=False):
    """Draw one object, in its kind's colour or rgb, as a wireframe if it looks
    at least wire_min pixels across. With solid, its outline is filled black
    first, hiding whatever was drawn behind it. Returns True if any of it was
    on screen."""
    z = int(o.z)
    bp = o.bp
    x = int(o.x)
    y = int(o.y)
    near = getattr(o, "rock_r", 0) and z < bp.isize     # a rock partly behind you (230): cut
    if near:
        if z + bp.isize <= INEAR:
            return False
        pr = 9999
    else:
        if z < INEAR:
            return False
        sx = x * IFOCAL // z
        sy = -(y * IFOCAL // z)
        pr = bp.isize * IFOCAL // z     # how big it looks, in pixels
        if sx - pr > VIEW_HW or sx + pr < -VIEW_HW or sy - pr > VIEW_HH or sy + pr < -VIEW_HH:
            return False
    ctx.rgb(*(RED if o.hit > 0 else rgb or COLOUR[o.kind]))
    if pr < 3 and wire_min > 0:     # too far away to make out: a dot (wire_min 0: never)
        ctx.rectangle(sx - 1, sy - 1, 2, 2).fill()
        return True
    if pr < wire_min:   # middle distance: a small marker, much cheaper than lines
        ctx.rectangle(sx - pr, sy - 1, 2 * pr, 1.5).fill()
        h = pr // 2
        ctx.rectangle(sx - 1, sy - h, 1.5, 2 * h).fill()
        return True

    if getattr(o, "mstale", False):     # turned in whole numbers since (game.Obj.m): no floats
        m = o.mi
        m0 = m[0] >> 2
        m1 = m[1] >> 2
        m2 = m[2] >> 2
        m3 = m[3] >> 2
        m4 = m[4] >> 2
        m5 = m[5] >> 2
        m6 = m[6] >> 2
        m7 = m[7] >> 2
        m8 = m[8] >> 2
    else:
        m = o.m
        m0 = int(m[0] * 4096)
        m1 = int(m[1] * 4096)
        m2 = int(m[2] * 4096)
        m3 = int(m[3] * 4096)
        m4 = int(m[4] * 4096)
        m5 = int(m[5] * 4096)
        m6 = int(m[6] * 4096)
        m7 = int(m[7] * 4096)
        m8 = int(m[8] * 4096)
    px = _PX
    py = _PY
    ok = _OK
    dz = _PZ
    wx = _VX
    wy = _VY
    i = 0
    for vx, vy, vz in bp.verts:
        pz = z + ((vx * m2 + vy * m5 + vz * m8) >> 12)
        qx = x + ((vx * m0 + vy * m3 + vz * m6) >> 12)
        qy = y + ((vx * m1 + vy * m4 + vz * m7) >> 12)
        dz[i] = pz
        wx[i] = qx
        wy[i] = qy
        if pz < INEAR:
            ok[i] = False   # behind the viewer
        else:
            ok[i] = True
            px[i] = qx * IFOCAL // pz
            py[i] = -(qy * IFOCAL // pz)
        i += 1

    # A face shows if its normal points back towards you from a point on the
    # face. (Elite judged it from the ship's middle, which is the same far off
    # but shows the far side of a big ship you are close to, such as a
    # station's back rim as you fly in.) A zero normal always shows.
    vis = _VIS
    fv = bp.face_vert
    i = 0
    for nx, ny, nz in bp.normals:
        if nx == 0 and ny == 0 and nz == 0:
            vis[i] = True
        else:
            v = fv[i]
            if v < 0:
                ax, ay, az = x, y, z
            else:
                ax, ay, az = wx[v], wy[v], dz[v]
            vis[i] = (((nx * m0 + ny * m3 + nz * m6) >> 8) * ax
                      + ((nx * m1 + ny * m4 + nz * m7) >> 8) * ay
                      + ((nx * m2 + ny * m5 + nz * m8) >> 8) * az < 0)
        i += 1

    col = RED if o.hit > 0 else rgb or COLOUR[o.kind]
    # close enough that a corner just past the near plane may land thousands of pixels
    # off the screen, where the badge's ctx wraps round (build 234): lines clipped
    # (a corner is at most isize from the middle: |px| <= (|x| + isize) * IFOCAL / (z - isize))
    careful = near or (abs(x) + abs(y) + bp.isize) * IFOCAL >= LIM * (z - bp.isize)
    if bp.parts:    # not convex: its convex parts back to front, each hiding what is behind
        order = []
        for vs, es, hides in bp.parts:
            d = 0
            for v in vs:
                d += dz[v]
            order.append((d // len(vs), vs, es, hides))
        order.sort(key=lambda t: -t[0])
        edges = bp.edges
        side_on = -2048 < m8 < 2048     # the nose more across the view than along it
        for d, vs, es, hides in order:
            # blacking out costs about 2 ms: only a part nearer than the middle
            # can hide another, and some only when seen side-on
            if d < z and (hides == 1 or (hides == 2 and side_on)):
                _fill_hull(ctx, vs, col)
            ctx.rgb(*col)
            ctx.begin_path()
            for e in es:
                a, b, f1, f2 = edges[e]
                if (vis[f1] or vis[f2]) and ok[a] and ok[b]:
                    if careful:
                        _line(ctx, px[a], py[a], px[b], py[b])
                    else:
                        ctx.move_to(px[a], py[a])
                        ctx.line_to(px[b], py[b])
            ctx.stroke()
        return True
    if near:
        _draw_cut(ctx, bp, col, solid)
        return True
    if solid:
        if bp.name == "RING":
            _fill_band(ctx, bp, col)
        else:
            _fill_hull(ctx, bp.core, col)     # (not its aerials: Blueprint.core)
    ctx.rgb(*col)
    ctx.begin_path()
    if careful:
        for a, b, f1, f2 in bp.edges:
            if (vis[f1] or vis[f2]) and ok[a] and ok[b]:
                _line(ctx, px[a], py[a], px[b], py[b])
    else:
        for a, b, f1, f2 in bp.edges:
            if (vis[f1] or vis[f2]) and ok[a] and ok[b]:
                ctx.move_to(px[a], py[a])
                ctx.line_to(px[b], py[b])
    ctx.stroke()
    return True


LIM = 2000      # (build 234) the badge's ctx keeps coordinates x 8 in 16 bits (CTX_SUBDIV 8:
                # about +-4000 pixels from the corner); past that a line wraps round and
                # crosses the screen. Lines and fills that may go further are clipped to this.


def _line(ctx, ax, ay, bx, by):
    """The line a-b, cut to the square +-LIM (Liang-Barsky) if it goes outside it."""
    if -LIM < ax < LIM and -LIM < ay < LIM and -LIM < bx < LIM and -LIM < by < LIM:
        ctx.move_to(ax, ay)
        ctx.line_to(bx, by)
        return
    dx = bx - ax
    dy = by - ay
    t0 = 0.0
    t1 = 1.0
    for p, q in ((-dx, ax + LIM), (dx, LIM - ax), (-dy, ay + LIM), (dy, LIM - ay)):
        if p == 0:
            if q < 0:
                return
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return
                if r < t1:
                    t1 = r
    ctx.move_to(int(ax + t0 * dx), int(ay + t0 * dy))
    ctx.line_to(int(ax + t1 * dx), int(ay + t1 * dy))


def _clip_poly(pts):
    """The convex outline pts cut to the square +-LIM (Sutherland-Hodgman)."""
    for axis, sign in ((0, 1), (0, -1), (1, 1), (1, -1)):
        out = []
        n = len(pts)
        for i in range(n):
            p = pts[i]
            q = pts[(i + 1) % n]
            pin = p[axis] * sign <= LIM
            qin = q[axis] * sign <= LIM
            if pin:
                out.append(p)
            if pin != qin:
                t = (sign * LIM - p[axis]) / (q[axis] - p[axis])
                out.append((int(p[0] + (q[0] - p[0]) * t), int(p[1] + (q[1] - p[1]) * t)))
        pts = out
        if len(pts) < 3:
            return pts
    return pts


def _cut(a, b):
    """Where the edge from vertex a (in front) to b (behind you) crosses the near plane,
    on screen (into _CX, _CY; whole numbers)."""
    za = _PZ[a]
    zb = _PZ[b]
    d = za - zb
    t = za - INEAR
    qx = _VX[a] + (_VX[b] - _VX[a]) * t // d
    qy = _VY[a] + (_VY[b] - _VY[a]) * t // d
    _CX[0] = qx * IFOCAL // INEAR
    _CY[0] = -(qy * IFOCAL // INEAR)


def _draw_cut(ctx, bp, col, solid):
    """A rock some of which is behind you (build 230), cut at the near plane: its
    edges in front, those running behind you to where they cross the plane, and (solid)
    the fill round the part in front, its corners in front and those crossings (a convex
    rock's cut is the smallest convex shape round them). Uses draw_ship's projection."""
    ok = _OK
    px = _PX
    py = _PY
    vis = _VIS
    edges = bp.edges
    if solid:
        pts = []
        for i in range(len(bp.verts)):
            if ok[i]:
                pts.append((px[i], py[i]))
        for a, b, f1, f2 in edges:
            if ok[a] != ok[b]:
                if ok[a]:
                    _cut(a, b)
                else:
                    _cut(b, a)
                pts.append((_CX[0], _CY[0]))
        _fill_pts(ctx, pts, col)
    ctx.rgb(*col)
    ctx.begin_path()
    for a, b, f1, f2 in edges:
        if not (vis[f1] or vis[f2]):
            continue
        if ok[a] and ok[b]:
            _line(ctx, px[a], py[a], px[b], py[b])
        elif ok[a] or ok[b]:
            if ok[a]:
                _cut(a, b)
                _line(ctx, px[a], py[a], _CX[0], _CY[0])
            else:
                _cut(b, a)
                _line(ctx, px[b], py[b], _CX[0], _CY[0])
    ctx.stroke()


FILL_TINT = 0.0     # what a ship's hiding fill is: 0 black (the badges, and the Pi's BLACK), else the
                    # share of the ship's own colour (the Pi's DIM: OPTIONS > DISPLAY > SHIP FILL, 0.25)
FILL_DIM = 0.25
FILL_RINGS = False          # with SOLID_SHIPS, a ring is filled too, as a band between its two
                            # outlines (the hole stays see-through); the Pi's SHIP FILL (build 248)
FILL_SMALL_ROCKS = False    # and the field's small rocks, once big enough to be drawn as lines


def _fill_rgb(col):
    t = FILL_TINT
    if t <= 0 or col is None:
        return 0, 0, 0
    return col[0] * t, col[1] * t, col[2] * t


def _fill_band(ctx, bp, col):
    """A ring (two same-sided rings of vertices, the outer first): the band between them, a
    four-cornered piece at a time, so what is seen through the hole is not hidden."""
    n = len(bp.verts) // 2
    for k in range(n):
        j = (k + 1) % n
        _fill_hull(ctx, (k, j, n + j, n + k), col)


def _fill_hull(ctx, idx, col=None):
    """Fill the outline (black, or FILL_TINT of col) round the projected vertices numbered in
    idx (the smallest convex shape holding them all), if none is behind the viewer."""
    px = _PX
    py = _PY
    pts = []
    for i in idx:
        if not _OK[i]:
            return
        pts.append((px[i], py[i]))
    _fill_pts(ctx, pts, col)


def _fill_pts(ctx, pts, col=None):
    """Fill (black, or FILL_TINT of col) the smallest convex shape round the screen points pts
    (a list, sorted here); nothing if fewer than three (a rock cut to almost nothing, build 230)."""
    if len(pts) < 3:
        return
    pts.sort()
    # Andrew's monotone chain: the lower then the upper half of the outline
    hull = []
    for half in (pts, pts[::-1]):
        start = len(hull)
        for p in half:
            while len(hull) >= start + 2:
                ax, ay = hull[-2]
                bx, by = hull[-1]
                if (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax) > 0:
                    break
                hull.pop()
            hull.append(p)
        hull.pop()
    if len(hull) < 3:
        return
    for x, y in hull:
        if x <= -LIM or x >= LIM or y <= -LIM or y >= LIM:
            hull = _clip_poly(hull)      # (build 234: the badge's ctx wraps far out)
            if len(hull) < 3:
                return
            break
    ctx.rgb(*_fill_rgb(col))
    ctx.begin_path()
    ctx.move_to(*hull[-1])
    for p in hull:
        ctx.line_to(*p)
    ctx.fill()


def _enemy_beam(ctx, o):
    """An enemy laser: from the ship's gun to your cockpit, which is just
    below the view, so the beam runs off the bottom of the screen."""
    bp = o.bp
    m = o.m
    vx, vy, vz = bp.verts[bp.gun] if bp.gun < len(bp.verts) else (0, 0, 0)
    pz = o.z + vx * m[2] + vy * m[5] + vz * m[8]
    if pz < NEAR:
        return
    k = FOCAL / pz
    gx = (o.x + vx * m[0] + vy * m[3] + vz * m[6]) * k
    gy = -(o.y + vx * m[1] + vy * m[4] + vz * m[7]) * k
    if gy > VIEW_HH:
        return
    ctx.line_width = 2.5
    ctx.rgb(*(o.beam_rgb or ORANGE))    # another player's chosen colour (duel.py)
    ctx.begin_path()
    ctx.move_to(gx, gy)
    ctx.line_to(gx * 0.25, VIEW_HH + 6)
    ctx.stroke()
    ctx.line_width = 1.5


# the hyperspace streaks: (direction x, y times 256, starting radius in pixels)
_WARP_T = 1.2       # the same as game.WARP_TIME
_STREAKS = tuple(
    (int(256 * math.cos(i * TAU / 18 + 0.2)), int(256 * math.sin(i * TAU / 18 + 0.2)),
     8 + (i * 29) % 34)
    for i in range(18))


# A station's colour says what kind of government runs the system, warm for
# the dangerous ones and cool for the safe ones, in the order of
# galaxy.GOVERNMENTS. It is used for the tunnel's mouth and the badge's LEDs as
# you launch. No red (the LEDs flash red when you are hit) and no white (the
# tunnel is white).
STATION_COLOURS = (
    ORANGE,             # Anarchy
    YELLOW,             # Feudal
    MAGENTA,            # Multi-government
    (1, 0.5, 0.75),     # Dictatorship: pink
    (0.65, 0.4, 1),     # Communist: violet
    (0.4, 0.55, 1),     # Confederacy: blue
    CYAN,               # Democracy
    GREEN,              # Corporate State
)


def station_colour(government):
    """The colour of a station in a system with this government (0 to 7), or
    green if it isn't known."""
    if government is None:
        return GREEN
    return STATION_COLOURS[government & 7]


# ---- the station's tunnel, for launching and docking --------------------
#
# Each station has its own tunnel (Tunnel): every ring is the shape of the
# station's slot (a flat letterbox, level as you come in), and the gaps
# between the rings follow a pattern of the station's own. At the end it
# opens into a bigger docking bay of the same shape, with the doors at the back.
TUNNEL_RINGS = 12
TUNNEL_FOCAL = 62.0     # pixels across a ring of radius 1 at distance 1
SLOT_ASPECT = {"CORIOLIS": 3.0, "DODO": 2.0}    # from their slots' vertices: 20 x 60 and 32 x 64
# the tunnel opens into the docking bay: the same shape, this much bigger and
# this deep, whatever the spacing; its far wall is the bay doors
BAY_SCALE = 3.0
BAY_DEPTH = 3.6
# ships parked in the bay: ship units to a tunnel unit (a slot is 2 units
# wide), and only ships that would fit through the slot
SHIP_SCALE = 150.0
SLOT_ROOM = 0.95        # how much of the slot a ship may fill
# where they park: either side of the way in, two rows deep (x, depth into
# the bay), in tunnel units
PARK_SPOTS = ((-1.6, 1.3), (1.6, 1.3), (-1.6, 2.7), (1.6, 2.7))
PARKED_RGB = (0.75, 0.75, 0.75)
# your own ship, seen from behind as it flies through the tunnel: this far
# ahead of the view (tunnel units), a little below the middle of the slot
# (a fraction of its half height), in your ship's colour
ME_AHEAD = 2.0
ME_LOW = 0.35
ME_RGB = (0.3, 0.9, 1)
# Taking off and landing in the bay: on launch the ship rises off the bay floor
# over the first ME_LIFT of the scene before flying out (the view closing in
# on it meanwhile); on docking it settles onto the floor over the last ME_LAND.
ME_LIFT = 0.3
ME_LAND = 0.3
# the colours a ship can be painted at the Repair Shop: (name, rgb)
SHIP_COLOURS = (
    ("CYAN", (0.3, 0.9, 1)),
    ("WHITE", (1, 1, 1)),
    ("RED", (1, 0.25, 0.2)),
    ("ORANGE", (1, 0.55, 0.1)),
    ("YELLOW", (1, 0.9, 0.2)),
    ("GREEN", (0.3, 1, 0.35)),
    ("BLUE", (0.35, 0.5, 1)),
    ("VIOLET", (0.75, 0.4, 1)),     # (PURPLE until build 182)
    ("INDIGO", (0.45, 0.35, 1)),    # build 182: added last, so saved paint numbers keep their colour
)
# the multiplayer PLAYER page's colours, ship and laser (Brian, build 182: "the colours of
# the rainbow plus white"): red, orange, yellow, green, blue, indigo, violet, white
RAINBOW = (2, 3, 4, 5, 6, 8, 7, 1)


def draw_duel_over(ctx, g, top):
    """A duel's end screen when you are destroyed (duel.Duel.over_lines), in a dark box
    from y = top: the badge's HUD and both dashboards (dash_pi, dash_tufty) draw it."""
    lines = g.net.over_lines()
    n = len(lines)
    gap = 8 if n <= 4 else (5 if n <= 6 else 3)     # more lines (build 217): closer, and higher
    top -= 6 * max(0, n - 4)
    h = 24 + sum(size + gap for _, size, _ in lines)
    ctx.rgba(0, 0, 0, 0.8).rectangle(-100, top, 200, max(120, h)).fill()
    y = top + 20
    for s, size, rgb in lines:
        text(ctx, s, 0, y, size, rgb)
        y += size + gap


# a multiplayer laser colour (duel.py, party mode): STANDARD (by laser type; others see
# enemy orange) or one of the paints
LASER_STANDARD = 255


def laser_name(i):
    return SHIP_COLOURS[i][0] if 0 <= i < len(SHIP_COLOURS) else "STANDARD"


def laser_rgb(i):
    """A laser colour number as drawn, or None for STANDARD."""
    return SHIP_COLOURS[i][1] if isinstance(i, int) and 0 <= i < len(SHIP_COLOURS) else None


def ship_rgb(i):
    """The colour of paint number i (SHIP_COLOURS), cyan if unknown."""
    return SHIP_COLOURS[i][1] if isinstance(i, int) and 0 <= i < len(SHIP_COLOURS) else ME_RGB
# lit windows along both side walls of the bay, high up, overlooking the ships:
# how many a side, how high on the wall (fractions of its half height) and
# how long each is (tunnel units), and the colour of their frames (only the
# frames are drawn)
BAY_WINDOWS = 3
WINDOW_Y = (0.3, 0.7)
WINDOW_LEN = 0.7
WINDOW_FRAME = (1.0, 1.0, 1.0)

# the gaps between rings, from the mouth inwards, before they are scaled to
# add up to TUNNEL_RINGS - 1 (so a tunnel is always the same length)
TUNNEL_SPACINGS = (
    ("EVEN", (1,) * 11),
    ("WIDENING", tuple(0.4 + 0.12 * i for i in range(11))),
    ("NARROWING", tuple(1.6 - 0.12 * i for i in range(11))),
    ("PAIRS", tuple(0.45 if i % 2 else 1.55 for i in range(11))),
    ("THREES", tuple(2.0 if i % 3 == 2 else 0.5 for i in range(11))),
)


class Tunnel:
    """One station's tunnel. Ring 0 is the mouth; the last ring before the
    bay is where the tunnel opens into it, and the last ring of all is the
    bay doors, BAY_SCALE times the slot's size. depth[j] is ring j's distance in from the mouth (0 to
    TUNNEL_RINGS - 1); pts the slot's four corners, the same for every ring,
    as whole numbers, 16ths of a pixel at distance 1. seed (the system's
    number) picks the spacing; station (its ship name) the slot's shape."""

    def __init__(self, seed=0, station="CORIOLIS"):
        seed = int(seed) & 0xFF
        sp = (seed // 4 + seed // 17) % len(TUNNEL_SPACINGS)
        self.names = ("SLOT", TUNNEL_SPACINGS[sp][0])
        last = TUNNEL_RINGS - 1
        gaps = TUNNEL_SPACINGS[sp][1][:last - 1]    # between the rings; then the bay
        k = (last - BAY_DEPTH) / sum(gaps)
        self.depth = []
        d = 0.0
        for j in range(last):
            if j:
                d += gaps[j - 1] * k
            self.depth.append(d)
        self.depth[last - 1] = last - BAY_DEPTH
        self.depth.append(float(last))              # the doors, at the back of the bay
        aspect = SLOT_ASPECT.get(station, 3.0)
        w = int(TUNNEL_FOCAL * 16)
        h = int(TUNNEL_FOCAL * 16 / aspect)
        self.pts = ((w, h), (-w, h), (-w, -h), (w, -h))
        self.mouth_in = 1.0 / aspect    # the slot's half height, for the stars beyond
        self.aspect = aspect
        self.parked = []                # ships in the bay (_Parked): see park
        self.me = None                  # your ship, drawn flying through (see _draw_me)
        self.me_rgb = ME_RGB            # and its paint

    def fits(self, bp):
        """True if this ship would fit through the slot, level."""
        hw = max([abs(v[0]) for v in bp.verts] or [0])
        hh = max([abs(v[1]) for v in bp.verts] or [0])
        room = SHIP_SCALE * SLOT_ROOM
        return hw <= room and hh <= room / self.aspect

    def fly(self, bp, rgb=ME_RGB):
        """Show this ship (your own, painted rgb) flying through the tunnel. One
        too big for the slot (a Boa, Python or Anaconda in a Coriolis, whose slot
        is three times as wide as high) is drawn shrunk to just fit (Brian: the
        ship you fly was missing from the scene)."""
        self.me_rgb = rgb
        if bp is None:
            self.me = None
            return
        k = 1.0
        if not self.fits(bp):
            hw = max([abs(v[0]) for v in bp.verts] or [1])
            hh = max([abs(v[1]) for v in bp.verts] or [1])
            room = SHIP_SCALE * SLOT_ROOM
            k = 0.95 * min(room / hw, room / self.aspect / hh)
        self.me = _MeInTunnel(bp, k)

    def park(self, bps, rnd):
        """Park these ships (blueprints) in the bay, the ones that fit the
        slot, one to a spot, each facing in or out, a little askew."""
        spots = list(PARK_SPOTS)
        self.parked = []
        floor = BAY_SCALE / self.aspect
        for bp in bps:
            if not spots or not self.fits(bp):
                continue
            x, d = spots.pop(rnd.randrange(len(spots)))
            hh = max([abs(v[1]) for v in bp.verts] or [0])
            a = rnd.uniform(-0.3, 0.3) + (math.pi if rnd.random() < 0.5 else 0.0)
            self.parked.append(_Parked(bp, x, -floor + hh / SHIP_SCALE,
                                       TUNNEL_RINGS - 1 - BAY_DEPTH + d, a))


class _MeInTunnel:
    """Your ship in the tunnel: what draw_ship needs, facing straight ahead."""
    kind = "ship"
    hit = 0.0

    def __init__(self, bp, k=1.0):
        self.bp = bp
        self.m = [k, 0.0, 0.0, 0.0, k, 0.0, 0.0, 0.0, k]      # k < 1: shrunk to fit the slot
        self.x = self.y = self.z = 0.0
        self.hh = k * max([abs(v[1]) for v in bp.verts] or [0])    # how far down its hull goes


class _Parked:
    """A ship parked in the bay: tunnel units across (x), up (y) and its
    depth in from the mouth; turned by a about the vertical. Has what
    draw_ship needs."""
    kind = "ship"
    hit = 0.0

    def __init__(self, bp, x, y, depth, a):
        self.bp = bp
        self.tx = x
        self.ty = y
        self.depth = depth
        c = math.cos(a)
        sn = math.sin(a)
        # side, roof, nose: level, the nose a round from straight ahead
        self.m = [c, 0.0, -sn, 0.0, 1.0, 0.0, sn, 0.0, c]
        self.x = self.y = self.z = 0.0


_TUNNEL0 = None


def _tunnel(tun):
    global _TUNNEL0
    if tun is not None:
        return tun
    if _TUNNEL0 is None:
        _TUNNEL0 = Tunnel(0)
    return _TUNNEL0


# where each corner of each ring lands on the screen, while drawing
_SX = [0] * (TUNNEL_RINGS * 4)
_SY = [0] * (TUNNEL_RINGS * 4)


def _draw_rings(ctx, tun, zs, rgb, doors):
    """Draw the rings at distances zs[j] (None if not drawn): the mouth in
    the station's colour, the tunnel's rings and its four long edges, the
    wall where it opens into the bay, and (if doors) the bay's edges and its
    doors, filled dimly, in the station's colour."""
    ctx.line_width = 1.5
    sx = _SX
    sy = _SY
    last = TUNNEL_RINGS - 1
    shown = []
    for j in range(TUNNEL_RINGS):
        z = zs[j]
        if z is None:
            continue
        shown.append(j)
        kk = int(1024 / z)
        if j == last:
            kk = int(kk * BAY_SCALE)
        base = j * 4
        for i in range(4):
            x, y = tun.pts[i]       # the tunnel doesn't turn: each ring is a scale of these
            sx[base + i] = x * kk >> 14
            sy[base + i] = y * kk >> 14
    # far to near, so the doors are filled before anything is drawn over them
    shown.sort(key=lambda j: -zs[j])
    for j in shown:
        z = zs[j]
        b = 1.0 if z < 2 else 2.0 / z      # dimmer further in
        base = j * 4
        if j == last:
            ctx.rgb(rgb[0] * 0.25, rgb[1] * 0.25, rgb[2] * 0.25)
            _ring_path(ctx, base)
            ctx.fill()
        if j == 0 or j == last:
            ctx.rgb(rgb[0] * b, rgb[1] * b, rgb[2] * b)
        else:
            ctx.rgb(b, b, b)
        _ring_path(ctx, base)
        ctx.stroke()
    tube = [j for j in shown if j < last]
    if len(tube) > 1:       # the rings are all the same shape, so these are straight
        near = tube[-1] * 4
        far = tube[0] * 4
        ctx.rgb(*GREY)
        ctx.begin_path()
        for i in range(4):
            ctx.move_to(sx[near + i], sy[near + i])
            ctx.line_to(sx[far + i], sy[far + i])
        ctx.stroke()
    # the bay: its front wall (round the tunnel's end) and its four edges back
    # to the doors, from the nearest point still in front of you
    zo = zs[last - 1] if zs[last - 1] is not None else (0.4 if zs[last] is not None else None)
    if zo is None:
        return
    ko = int(1024 * BAY_SCALE / zo)
    ox = [x * ko >> 14 for x, y in tun.pts]
    oy = [y * ko >> 14 for x, y in tun.pts]
    b = 1.0 if zo < 2 else 2.0 / zo
    ctx.rgb(b, b, b)
    if zs[last - 1] is not None:
        ctx.begin_path()
        ctx.move_to(ox[3], oy[3])
        for i in range(4):
            ctx.line_to(ox[i], oy[i])
        ctx.stroke()
    if zs[last] is not None:
        d = last * 4
        ctx.rgb(*GREY)
        ctx.begin_path()
        for i in range(4):
            ctx.move_to(ox[i], oy[i])
            ctx.line_to(sx[d + i], sy[d + i])
        ctx.stroke()


def _ring_path(ctx, base):
    sx = _SX
    sy = _SY
    ctx.begin_path()
    ctx.move_to(sx[base + 3], sy[base + 3])
    for p in range(base, base + 4):
        ctx.line_to(sx[p], sy[p])


def _pulse(s, passes, mouth_flash):
    """How bright the LEDs are when s has gone past the first few of passes
    (the s at which each ring goes by, in order): a fading pulse after each
    ring, and after the mouth (the ring passes[mouth_flash], if any) a full
    flash fading to 0.4."""
    last = None
    for n, p in enumerate(passes):
        if s >= p:
            last = n
    if last is None:
        return 0.0
    p = s - passes[last]
    if last == mouth_flash:
        return 1.0 - 0.6 * min(1.0, p)
    return 0.5 * (1 - p) * (1 - p) if p < 1 else 0.0


def tunnel_glow(f, tun=None):
    """How bright the LEDs are at point f (0 to 1) of the launch: a pulse as
    each ring goes by, then full once you are out of the mouth."""
    tun = _tunnel(tun)
    last = TUNNEL_RINGS - 1
    s = (TUNNEL_RINGS + 1) * f * f
    if s >= last + 0.2:                 # out of the mouth
        return 1.0
    # ring j goes by when last - depth[j] + 0.6 - s = 0.4; the doors behind you don't
    passes = [last - tun.depth[j] + 0.2 for j in range(last - 1, -1, -1)]
    return _pulse(s, passes, None)


# Docking is the launch the other way round: in through the mouth, the rings
# coming at you more and more slowly, to a stop at the bay doors at the back.
DOCK_START = 3.0        # the mouth starts this far ahead
DOCK_END = BAY_DEPTH + 0.2     # and you stop with the doors this far ahead: at the way into the bay


def _dock_depth(f):
    """How far into the tunnel you are at point f (0 to 1) of docking:
    quick through the mouth, slowing to a stop."""
    g = 1.0 - f
    return (DOCK_START + TUNNEL_RINGS - 1 - DOCK_END) * (1.0 - g * g)


def dock_glow(f, tun=None):
    """How bright the LEDs are at point f (0 to 1) of docking: rising as the
    mouth comes up, a flash going through it, then a pulse for each ring."""
    tun = _tunnel(tun)
    s = _dock_depth(f)
    first = DOCK_START - 0.4            # the mouth goes by when s reaches this
    if s < first:
        return 0.4 * s / first
    return _pulse(s, [d + first for d in tun.depth], 0)


# stars seen through the mouth of the tunnel: (x, y, distance from the centre)
def _scatter(n):
    out = []
    v = 12345
    for _ in range(n):
        v = (v * 1103515245 + 12345) & 0x7FFFFFFF
        x = (v >> 8) % 221 - 110
        v = (v * 1103515245 + 12345) & 0x7FFFFFFF
        y = (v >> 8) % 221 - 110
        out.append((x, y, int(math.sqrt(x * x + y * y))))
    return tuple(out)


_STARS = _scatter(40)
_ZS = [None] * TUNNEL_RINGS


def _layout():
    """The flight layout (layout.py): the host's in config.layout, or the badge's."""
    return config.layout or _BADGE


def draw_tunnel(ctx, f, t, rgb=GREEN, inward=False, tun=None):
    """A tunnel (_draw_tunnel) where the layout puts it."""
    global VIEW_HW, VIEW_HH
    lay = _layout()
    lay.tunnel(ctx)
    VIEW_HW = lay.tunnel_hw
    VIEW_HH = lay.tunnel_hh
    try:
        _draw_tunnel(ctx, f, t, rgb, inward, tun)
    finally:
        VIEW_HW = VIEW_HH = 120
        lay.done(ctx)


def _draw_tunnel(ctx, f, t, rgb=GREEN, inward=False, tun=None):
    """The launch: flying out along the station's tunnel (tun, a Tunnel). f
    goes from 0 at the start to 1 at the mouth; t is the time in seconds
    (unused: the tunnel doesn't turn); rgb is the station's colour, for the mouth. With inward,
    docking instead: f goes from 0 outside the mouth to 1 stopped at the
    doors."""
    tun = _tunnel(tun)
    ctx.rgb(0, 0, 0).rectangle(-VIEW_HW, -VIEW_HH, 2 * VIEW_HW, 2 * VIEW_HH).fill()
    zs = _ZS
    last = TUNNEL_RINGS - 1
    if inward:
        s = _dock_depth(f)
        for j in range(TUNNEL_RINGS):
            z = tun.depth[j] + DOCK_START - s
            zs[j] = z if z >= 0.4 else None
        _draw_rings(ctx, tun, zs, rgb, True)
        _draw_windows(ctx, tun, DOCK_START - s, zs[TUNNEL_RINGS - 2])
        _draw_parked(ctx, tun, DOCK_START - s, zs[TUNNEL_RINGS - 2])
        k = (f - (1.0 - ME_LAND)) / ME_LAND       # landing: 0 to 1 over the last part
        _draw_me(ctx, tun, ME_AHEAD, _ease(k))
        return
    s = (TUNNEL_RINGS + 1) * f * f      # slow at first, then faster
    # space, through the mouth: as far out as the circle inside it
    z = 0.6 - s + last
    seen = 170 if z < 0.4 else int(tun.mouth_in * TUNNEL_FOCAL / z)
    if seen > 4:
        ctx.rgb(*GREY)
        for x, y, r in _STARS:
            if r < seen:
                ctx.rectangle(x, y, 1.5, 1.5).fill()
    for j in range(TUNNEL_RINGS):
        z = last - tun.depth[j] + 0.6 - s
        zs[j] = z if z >= 0.4 and j < last else None    # the doors are behind you
    _draw_rings(ctx, tun, zs, rgb, False)
    _draw_windows(ctx, tun, None, None, last + 0.6 - s)
    _draw_parked(ctx, tun, None, None, last + 0.6 - s)
    # taking off: it rises from the floor where it stands while the view
    # closes in, then flies out ME_AHEAD in front
    s_lift = (TUNNEL_RINGS + 1) * ME_LIFT * ME_LIFT
    _draw_me(ctx, tun, ME_AHEAD + s_lift - min(s, s_lift), 1.0 - _ease(f / ME_LIFT))


def _ease(k):
    """0 to 1, smoothly (k is clipped to 0..1)."""
    if k <= 0:
        return 0.0
    if k >= 1:
        return 1.0
    return k * k * (3.0 - 2.0 * k)


def _draw_me(ctx, tun, ahead, down):
    """Your ship, ahead tunnel units in front of the view, level and flying
    the way you look: in from the mouth when docking, out to it on launch.
    down is 0 at its flying height in the slot, 1 standing on the bay floor.
    Filled black inside its outline so the tunnel behind it doesn't show
    through; the rings nearer than it are all bigger than it, so none would
    cross it."""
    o = tun.me
    if o is None:
        return
    fly = -ME_LOW / tun.aspect
    floor = -BAY_SCALE / tun.aspect + o.hh / SHIP_SCALE
    o.x = 0.0
    o.y = (fly + (floor - fly) * down) * SHIP_SCALE
    o.z = ahead * FOCAL / TUNNEL_FOCAL * SHIP_SCALE
    draw_ship(ctx, o, tun.me_rgb, 3, True)


def _draw_windows(ctx, tun, ahead, gate, back=None):
    """Lit windows along the bay's side walls (see BAY_WINDOWS). Distances
    and gate as for _draw_parked."""
    if BAY_WINDOWS <= 0:
        return
    last = TUNNEL_RINGS - 1
    start = last - BAY_DEPTH
    step = (BAY_DEPTH - 0.4) / BAY_WINDOWS
    wall = BAY_SCALE                        # the side walls, in tunnel units
    half = BAY_SCALE / tun.aspect           # the bay's half height
    ylo = WINDOW_Y[0] * half
    yhi = WINDOW_Y[1] * half
    f = TUNNEL_FOCAL
    for k in range(BAY_WINDOWS):
        d1 = start + 0.3 + k * step
        d2 = d1 + WINDOW_LEN
        if back is None:
            z1 = d1 + ahead
            z2 = d2 + ahead
        else:
            z1 = back - d1
            z2 = back - d2
        if z1 > z2:
            z1, z2 = z2, z1
        if z2 < 0.3:
            continue                        # behind you
        if z1 < 0.3:
            z1 = 0.3                        # cut off where it passes you
        if gate is not None:                # in the tunnel still: seen through the opening?
            zc = (z1 + z2) / 2
            if wall / zc > 1.0 / gate or yhi / zc > 1.0 / tun.aspect / gate:
                continue
        for side in (-1, 1):
            x1 = int(side * f * wall / z1)
            x2 = int(side * f * wall / z2)
            pts = ((x1, int(-f * yhi / z1)), (x2, int(-f * yhi / z2)),
                   (x2, int(-f * ylo / z2)), (x1, int(-f * ylo / z1)))
            ctx.rgb(*WINDOW_FRAME)
            ctx.begin_path()
            ctx.move_to(*pts[3])
            for p in pts:
                ctx.line_to(*p)
            ctx.stroke()


def _draw_parked(ctx, tun, ahead, gate, back=None):
    """The ships parked in the bay. A ship at depth d is d + ahead away
    (docking), or back - d (launching, looking out). gate is how far
    ahead the tunnel opens into the bay, or None once you are in it: until
    then only ships seen through the opening are drawn."""
    zk = FOCAL / TUNNEL_FOCAL * SHIP_SCALE      # tunnel distance to world units
    for o in tun.parked:
        z = o.depth + ahead if back is None else back - o.depth
        if z < 0.2:
            continue
        o.x = o.tx * SHIP_SCALE
        o.y = o.ty * SHIP_SCALE
        o.z = z * zk
        if gate is not None:    # in the tunnel still: is it in sight through the opening?
            sx = TUNNEL_FOCAL * o.tx / z
            sy = TUNNEL_FOCAL * o.ty / z
            if (abs(sx) > TUNNEL_FOCAL / gate
                    or abs(sy) > TUNNEL_FOCAL / tun.aspect / gate):
                continue
        draw_ship(ctx, o, PARKED_RGB, 3)    # never a marker: these are close


def draw(ctx, g, ms=None, ring=True):
    """Draw the whole cockpit for Game g. ms is the frame time to show, or None."""
    draw_world(ctx, g)
    draw_hud(ctx, g, ms, ring)


# While the docking computer flies, the view is from behind and above your own
# ship (Brian's idea): the camera sits CHASE_BACK behind you and CHASE_UP above.
CHASE_BACK = 760
CHASE_UP = 130
CHASE_DOCK = 220        # docking: the camera closes in to this far outside the slot's face
CHASE_CLOSE = 0.5       # as you dock (Brian: the station bigger before the tunnel),
                        # coming this much closer for each unit you do
_auto_in = None
CHASE_SHRINK = 600      # docking: your ship shrinks over this last stretch to the slot's face
                        # to fit the slot (the Cobra is 256 across, a Coriolis slot 60), as
                        # in the tunnel scene, and is seen going in (Brian, build 102)


def chase_back(g):
    """How far behind your ship the chase camera is: CHASE_BACK, closing in
    on the docking computer's final approach so that when the ship is
    game.AUTO_IN inside the slot (docked) the camera is CHASE_DOCK outside
    the slot's face, the station filling the screen."""
    global _auto_in
    sp = g.space
    st = sp.station if sp is not None else None
    if st is None or getattr(g, "auto_phase", 0) != 2:
        return float(CHASE_BACK)
    if _auto_in is None:        # looked up once (cockpit doesn't import game at start)
        from . import game
        _auto_in = game.AUTO_IN
    d = sp.d_station - st.bp.front + _auto_in     # 0 when docked
    near = CHASE_DOCK + _auto_in
    return max(float(near), min(float(CHASE_BACK), near + d * CHASE_CLOSE))
_me = None      # your ship, for that view: [Obj, the Game whose blueprint it is,
                # bank, pitch, the ship's name (a new ship bought keeps the same Game),
                # its scale to fit the slot (k_fit), the station blueprint that's for]


def _slot_fit(ship, station):
    """The scale that fits ship (a blueprint), level, through station's slot:
    the small rectangle on its front face, long side across (the docking
    computer rolls it so), SLOT_ROOM of it. 1 if it fits as it is."""
    f = station.front
    xs = [abs(v[0]) for v in station.verts if v[2] >= f - 1 and max(abs(v[0]), abs(v[1])) < f * 0.5]
    ys = [abs(v[1]) for v in station.verts if v[2] >= f - 1 and max(abs(v[0]), abs(v[1])) < f * 0.5]
    if not xs:
        return 1.0
    a, b = max(xs), max(ys)
    across, high = max(a, b), min(a, b)
    hw = max([abs(v[0]) for v in ship.verts] or [1])
    hh = max([abs(v[1]) for v in ship.verts] or [1])
    return min(1.0, SLOT_ROOM * across / hw, SLOT_ROOM * high / hh)


def _chase_shift(g, dy, dz):
    """Move everything drawn by (0, dy, dz): into the chase camera's view and
    back out again (only while drawing; the rules never see it)."""
    for o in g.objs:
        o.y += dy
        o.z += dz
    idy = int(dy)
    idz = int(dz)
    for p in g.dust:
        p[1] += idy
        p[2] += idz
    for boom in g.booms:
        for p in boom.parts:
            p[1] += idy
            p[2] += idz
    sp = g.space
    if sp is not None:
        sp.py += dy
        sp.pz += dz
        sp.sy += dy
        sp.sz += dz
        if sp.station is not None:
            sp.station.y += dy
            sp.station.z += dz


class _Me:
    """Your own ship, as draw_ship wants it: straight ahead of the chase
    camera, facing the way you fly."""

    def __init__(self, bp):
        self.bp = bp
        self.kind = "ship"
        self.x = 0.0
        self.y = -float(CHASE_UP)
        self.z = float(CHASE_BACK)      # draw_world moves it in as the camera closes in
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        self.hit = 0.0


def _my_ship(g):
    global _me
    name = getattr(g, "ship_name", "COBRA MK III")      # the ship you fly
    if _me is None or _me[1] is not g or _me[4] != name:
        bp = g.types.get(name)
        if bp is None:
            return None
        _me = [_Me(bp), g, 0.0, 0.0, name, 1.0, None]
    # bank and pitch with the docking computer's stick, eased, so you can see it fly
    p, r = getattr(g, "auto_stick", (0.0, 0.0))
    _me[2] += (r * 0.5 - _me[2]) * 0.2
    _me[3] += (p * 0.25 - _me[3]) * 0.2
    b, a = _me[2], _me[3]
    cb, sb, ca, sa = math.cos(b), math.sin(b), math.cos(a), math.sin(a)
    # on the docking computer's run in: shrinking to fit the slot by its face
    k = 1.0
    sp = g.space
    st = sp.station if sp is not None else None
    if st is not None and getattr(g, "auto_phase", 0) == 2:
        if _me[6] is not st.bp:
            _me[5] = _slot_fit(_me[0].bp, st.bp)
            _me[6] = st.bp
        d = (sp.d_station - st.bp.front) / CHASE_SHRINK     # 1 at the start, 0 at the face
        k = _me[5] + (1.0 - _me[5]) * _ease(d)
    # side, roof, nose: rolled by b (right wing down), then nose up by a
    # (y is up: the nose rises, the roof leans back; Brian, build 102: it was
    # drawn nose up while the computer pitched down); all scaled by k
    kc, ks = k * ca, k * sa
    _me[0].m = [k * cb, -k * sb, 0.0, sb * kc, cb * kc, -ks, sb * ks, cb * ks, kc]
    return _me[0]


def _streak_tail(view, tail):
    """Where a speck of stardust was, from where it is now, in the view's
    frame (x, z), with the jump drive on: the dust rushes at you from the
    front, away from you at the back and across the side views (left: from
    the right; right: from the left), so each streak trails the way it came
    (game.Game.view_dust)."""
    if view == 1:
        return 0, -tail
    if view == 2:
        return tail, 0
    if view == 3:
        return -tail, 0
    return 0, tail


def draw_world(ctx, g):
    """The 3D view (_world) where the layout puts it: the view's size is
    VIEW_HW x VIEW_HH until draw_hud has drawn the HUD."""
    global VIEW_HW, VIEW_HH
    lay = _layout()
    lay.view(ctx)
    VIEW_HW = lay.view_hw
    VIEW_HH = lay.view_hh
    g.dust_x = lay.dust_x       # the stardust spreads across this view (game.py)
    _world(ctx, g)


def _world(ctx, g):
    """Space, ships, explosions and laser beams; from behind your ship while
    the docking computer flies."""
    if getattr(g, "autodock", False):
        me = _my_ship(g)
        if me is not None:
            back = chase_back(g)
            # and drops in behind it, so the slot's face is seen square on
            near = CHASE_DOCK + (_auto_in or 0.0)
            up = CHASE_UP * max(0.0, back - near) / (CHASE_BACK - near)
            me.y = -up
            me.z = back
            _chase_shift(g, -up, back)
            try:
                _draw_world(ctx, g, 0)     # the station in 3D however far off it is
                # then your ship over it: shrunk to fit the slot by its face
                # (_my_ship), so going in it is seen inside the slot's opening
                draw_ship(ctx, me, getattr(g, "ship_rgb", CYAN), 0, True)
            finally:
                _chase_shift(g, up, -back)
            return
    if g.view:      # rear, left or right: the world turned into that view (Game.enter_view)
        dust = g.dust
        g.dust = g.view_dust()
        g.enter_view()
        try:
            _draw_world(ctx, g)
        finally:
            g.leave_view()
            g.dust = dust
        # below the practice score, the multiplayer line and the frame time along the
        # top (build 151: it overlapped them): on the round screen, and on a dashboard
        # layout's shorter view (the Pi's, the Tufty's) as far down from its top
        y = -84 if VIEW_HH >= 120 else 26 - VIEW_HH
        net = getattr(g, "net", None)
        if net is not None and any(r[2] > 10 for r in net.hud_rows()):
            y += 14             # below multiplayer's second line (the station's shield)
        text(ctx, VIEW_NAMES[g.view] + " VIEW", 0, y, 11, GREY)
        return
    _draw_world(ctx, g)


SHOW_NAMES = True   # Options > NAMES (build 164): HIDDEN leaves only a flag carrier's *FLAG*
NAMES_THROUGH_ROCKS = False     # a player behind a field rock: no name (Capture Flag; Brian,
                    # 2026-12-08); the Pi's spectator and server show them anyway (True there)
NAME_SINK = None    # a list: players' names go there as (label, x, y, rgb), not drawn (the
                    # Pi's spectator places them clear of other text: build 258)
SOLID_SHIPS = False     # ships filled black under their lines, so a nearer one hides a farther
                        # one (the objects are drawn far to near); off on the badge (it costs
                        # a fill a ship), on for the Pi's spectator and server (build 188)


def _draw_obj(ctx, g, o):
    """One object, with another player's name under it and its laser if firing."""
    ring = o.bp.name == "RING"      # a hoop, seen through (227): filled only as a band (FILL_RINGS)
    drawn = draw_ship(ctx, o, UPGRADE_RGB if o.upgrade else o.rgb, WIRE_MIN,
                      (SOLID_SHIPS and (FILL_RINGS or not ring))
                      or (o.kind == "convoy" and not ring))   # (the convoy hides what is behind
                                                  # it, on every device: Brian, 2026-12-09)
    label = o.label
    if label and not SHOW_NAMES:    # names hidden: only who has a flag
        label = "*FLAG*" if label.endswith("*FLAG*") else None
    if label and g.field and not NAMES_THROUGH_ROCKS and g.hidden(o):
        label = None                # hidden by a rock: no name to give them away
    if drawn and label and o.z > INEAR and not g.over:      # another player: their name
        z = int(o.z)
        x = int(o.x) * IFOCAL // z
        y = -(int(o.y) * IFOCAL // z) + o.bp.isize * IFOCAL // z + 8
        if NAME_SINK is not None:   # (the Pi's spectator places them itself: build 258)
            NAME_SINK.append((label, x, y, o.rgb or WHITE))
        else:
            text(ctx, label, x, y, 10, o.rgb or WHITE)
    if o.beam > 0:
        _enemy_beam(ctx, o)
    elif o.beam_far > 0 and o.beam_way is not None:
        _far_beam(ctx, g, o)


FAR_BEAM_LEN = 3000.0   # another player's laser at nobody: drawn this far (the spectator's)
FAR_BEAM_CONE = 0.98    # aimed at a ship this close to its line: drawn to it (duel.BEAM_CONE)


def _far_beam(ctx, g, o):
    """Another player's laser at someone else (Brian, 2026-12-08): from its gun (or the side
    of the ship it fires from) to the ship it is aimed at, or FAR_BEAM_LEN on, in their
    colour; cut at NEAR. (The spectator's Scene._draw_beams, the same rule.)"""
    wx, wy, wz = o.beam_way
    bp = o.bp
    if o.beam_view == 0 and bp.gun < len(bp.verts):
        m = o.m
        vx, vy, vz = bp.verts[bp.gun]
        ax = o.x + vx * m[0] + vy * m[3] + vz * m[6]
        ay = o.y + vx * m[1] + vy * m[4] + vz * m[7]
        az = o.z + vx * m[2] + vy * m[5] + vz * m[8]
    else:
        r = bp.radius
        ax, ay, az = o.x + wx * r, o.y + wy * r, o.z + wz * r
    best = FAR_BEAM_LEN
    for t in g.objs:
        if t is o or t.dead or not (t.kind == "player" or t.kind == "npc" or t.kind == "convoy"):
            continue
        dx, dy, dz = t.x - o.x, t.y - o.y, t.z - o.z
        d = (dx * dx + dy * dy + dz * dz) ** 0.5
        if 1 < d < best and (dx * wx + dy * wy + dz * wz) / d > FAR_BEAM_CONE:
            best = d
    bx, by, bz = o.x + wx * best, o.y + wy * best, o.z + wz * best
    if az < NEAR and bz < NEAR:
        return
    if az < NEAR or bz < NEAR:          # cut where it crosses NEAR
        f = (NEAR - az) / (bz - az)
        cx, cy = ax + (bx - ax) * f, ay + (by - ay) * f
        if az < NEAR:
            ax, ay, az = cx, cy, NEAR
        else:
            bx, by, bz = cx, cy, NEAR
    ctx.line_width = 2.5
    ctx.rgb(*(o.beam_rgb or ORANGE))
    ctx.begin_path()
    _line(ctx, ax * FOCAL / az, -ay * FOCAL / az, bx * FOCAL / bz, -by * FOCAL / bz)
    ctx.stroke()
    ctx.line_width = 1.5


FILLS_MAX = config.rock_fills  # rocks filled a frame at most, the nearest (build 224; build 233:
                    # each fill costs 6-9 ms on the badge, so 1 there, 3 on the Pi)
ROCK_WIRE = config.rock_wire    # a rock that looks smaller than this (pixels) is a diamond or a
                    # dot, all of them drawn in one go (build 233: a rock's wireframe is 5-7 ms
                    # on the badge, and even its dot through draw_ship 1.3 ms); 0: as ships
_BOXR = [0] * 128       # and whether each was a rock (build 229: covering a ring or ship first)
_BOX = [0] * 4 * 128     # the screen boxes of what has been drawn this frame: x0, y0, x1, y1
_FOBJ = [None] * 128    # what is on screen this frame, far to near (build 233: each object's
_VPR = [0] * 128        # box worked out once), how big it looks,
_FVX = [0] * 128        # and its middle on screen
_FVY = [0] * 128
_MARKS = [0] * 3 * 128  # rocks waiting to be drawn as diamonds / dots: x, y, size


_SB = [0, 0, 0, 0]      # _screen_box's box: x0, y0, x1, y1


def _screen_box(o):
    """o's box on screen into _SB, and how big it looks (pixels; -1 off the screen or
    behind you). A rock you are close enough to that some of it may be behind you (its
    middle nearer than its furthest corner, build 230): the whole view, very big."""
    z = int(o.z)
    r = o.bp.isize
    sb = _SB
    if z < r and o.rock_r:
        far = z + r
        if far <= INEAR:
            return -1
        # its part in front of you is within x - r to x + r, y - r to y + r, and from
        # INEAR to far ahead: on screen, each side at its nearest or its farthest
        x = int(o.x)
        y = -int(o.y)
        a = x - r
        b = x + r
        x0 = min(a * IFOCAL // INEAR, a * IFOCAL // far)
        x1 = max(b * IFOCAL // INEAR, b * IFOCAL // far)
        a = y - r
        b = y + r
        y0 = min(a * IFOCAL // INEAR, a * IFOCAL // far)
        y1 = max(b * IFOCAL // INEAR, b * IFOCAL // far)
        if x0 > VIEW_HW or x1 < -VIEW_HW or y0 > VIEW_HH or y1 < -VIEW_HH:
            return -1
        sb[0] = x0
        sb[1] = y0
        sb[2] = x1
        sb[3] = y1
        return 9999
    if z < INEAR:
        return -1
    sx = int(o.x) * IFOCAL // z
    sy = -(int(o.y) * IFOCAL // z)
    pr = r * IFOCAL // z
    if sx - pr > VIEW_HW or sx + pr < -VIEW_HW or sy - pr > VIEW_HH or sy + pr < -VIEW_HH:
        return -1
    sb[0] = sx - pr
    sb[1] = sy - pr
    sb[2] = sx + pr
    sb[3] = sy + pr
    return pr


def _far(o):
    return -o.z


def _marks(ctx, q, n, rgb):
    """The rocks waiting in q (n numbers: x, y, size a rock) drawn at once (build 233): a
    diamond each in one path, then a dot each for those too small for one."""
    ctx.rgb(*rgb)
    ctx.begin_path()
    dots = False
    i = 0
    while i < n:
        r = q[i + 2]
        if r < 3:
            dots = True
        else:
            x = q[i]
            y = q[i + 1]
            ctx.move_to(x, y - r)
            ctx.line_to(x + r, y)
            ctx.line_to(x, y + r)
            ctx.line_to(x - r, y)
            ctx.line_to(x, y - r)
        i += 3
    ctx.stroke()
    if dots:
        i = 0
        while i < n:
            if q[i + 2] < 3:
                ctx.rectangle(q[i] - 1, q[i + 1] - 1, 2, 2).fill()
            i += 3


def _draw_field(ctx, g):
    """Every object far to near; a big rock (o.rock_fill) is filled black, hiding what is
    behind it, only when its box on screen overlaps something farther, and only the
    nearest FILLS_MAX such rocks (or every big rock with SOLID_SHIPS: the Pi's spectator
    and server). Small rocks never fill. Stardust is drawn first, so a speck can show
    through a rock that had nothing else behind it (plans/MULTIPLAYER_EXTRAS.md 4).
    Two passes: the boxes on screen far to near (which big rocks cover something), then
    the drawing (build 226: the nearest big rocks that cover something, not the nearest
    big rocks, so a near rock at the edge doesn't take the fill from one in front of a ring).
    Build 229: a rock covering a ring or a ship (not only other rocks) comes first: the
    nearest FILLS_MAX of those, then any fills left to the nearest covering only rocks.
    Build 233 (the badge's speed): each box worked out once, in pass 1; a rock smaller than
    ROCK_WIRE on screen is a diamond or a dot (unless it is to be filled), drawn together,
    just before the next filled rock (only a fill hides anything) or at the end."""
    objs = sorted(g.objs, key=_far)
    box = _BOX
    rockb = _BOXR
    vis = _FOBJ
    vpr = _VPR
    vx = _FVX
    vy = _FVY
    nb = 0
    nv = 0
    fills = None            # rocks covering a ring or a ship, far to near
    lesser = None           # rocks covering only rocks
    sb = _SB
    rw = ROCK_WIRE
    for o in objs:          # pass 1: each object's box on screen (None off it)
        pr = _screen_box(o)
        if pr < 0:
            continue
        x0 = sb[0]
        y0 = sb[1]
        x1 = sb[2]
        y1 = sb[3]
        if nv < len(vis):
            vis[nv] = o
            vpr[nv] = pr
            vx[nv] = (x0 + x1) >> 1
            vy[nv] = (y0 + y1) >> 1
        else:
            vis.append(o)
            vpr.append(pr)
            vx.append((x0 + x1) >> 1)
            vy.append((y0 + y1) >> 1)
        nv += 1
        if o.rock_fill and not SOLID_SHIPS and FILLS_MAX > 0 and pr >= WIRE_MIN:
            i = 0
            over = 0            # 1: covers rocks only, 2: covers a ring or a ship
            while i < nb:       # something farther, under it on screen?
                if box[i] < x1 and box[i + 2] > x0 and box[i + 1] < y1 and box[i + 3] > y0:
                    if not rockb[i >> 2]:
                        over = 2
                        break
                    over = 1
                i += 4
            if over == 2:
                if fills is None:
                    fills = []
                fills.append(o)     # far to near: the last FILLS_MAX are the nearest
                if len(fills) > FILLS_MAX:
                    fills.pop(0)
            elif over:
                if lesser is None:
                    lesser = []
                lesser.append(o)
                if len(lesser) > FILLS_MAX:
                    lesser.pop(0)
        if nb < len(box):
            box[nb] = x0
            box[nb + 1] = y0
            box[nb + 2] = x1
            box[nb + 3] = y1
            rockb[nb >> 2] = o.rock_r
            nb += 4
    if lesser is not None:  # fills left over: the nearest rocks covering only rocks
        if fills is None:
            fills = []
        k = len(lesser)
        while len(fills) < FILLS_MAX and k > 0:
            k -= 1
            fills.append(lesser[k])
    q = _MARKS
    nq = 0
    mrgb = None
    for j in range(nv):     # pass 2: draw
        o = vis[j]
        vis[j] = None       # (holds nothing past the frame)
        if o.rock_r:
            solid = ((SOLID_SHIPS and (o.rock_fill or (FILL_SMALL_ROCKS and vpr[j] >= WIRE_MIN)))
                     or (fills is not None and o in fills))
            if vpr[j] < rw and not solid:
                if nq + 3 > len(q):
                    _marks(ctx, q, nq, mrgb)
                    nq = 0
                q[nq] = vx[j]
                q[nq + 1] = vy[j]
                q[nq + 2] = vpr[j]
                nq += 3
                mrgb = o.rgb or COLOUR[o.kind]
                continue
            if solid and nq:    # what is behind it first, so the fill hides it
                _marks(ctx, q, nq, mrgb)
                nq = 0
            draw_ship(ctx, o, o.rgb, WIRE_MIN, solid)
        else:
            _draw_obj(ctx, g, o)
    if nq:
        _marks(ctx, q, nq, mrgb)


def _draw_world(ctx, g, station_wire=WIRE_MIN):
    ctx.rgb(0, 0, 0).rectangle(-VIEW_HW, -VIEW_HH, 2 * VIEW_HW, 2 * VIEW_HH).fill()
    ctx.line_width = 1.5

    if g.warp > 0:      # just out of hyperspace: streaks rushing out from the centre
        k = 256 - int(g.warp * 256 / _WARP_T)       # 0 at the start to 256 at the end
        if k < 0:
            k = 0
        ctx.rgb(*CYAN)
        ctx.begin_path()
        for dx, dy, r0 in _STREAKS:
            a = r0 + (k * 40 >> 8)
            b = a + 12 + (k * 110 >> 8)
            ctx.move_to(dx * a >> 8, dy * a >> 8)
            ctx.line_to(dx * b >> 8, dy * b >> 8)
        ctx.stroke()

    sp = g.space
    st = sp.station if sp is not None else None
    if sp is not None:
        if T_SPACE is not None:     # PERF: how long the sun, planet and station take
            t = _tus()
            _draw_space(ctx, sp, station_wire, g)
            T_SPACE[0] += _tdiff(_tus(), t)
        else:
            _draw_space(ctx, sp, station_wire, g)

    # stardust, so speed and turning can be seen (close to you, so drawn over the
    # planet and sun); with the jump drive on, each speck is a streak back to
    # where it was two steps ago
    if g.jumping:
        ctx.rgb(*WHITE)
        tail = 2 * g.fwd
        if tail < STREAK_MIN:
            tail = STREAK_MIN
        tx, tz = _streak_tail(g.view, int(tail))
        ctx.begin_path()
        for p in g.dust:
            z = int(p[2])
            if z > INEAR:
                x = int(p[0])
                y = int(p[1])
                ctx.move_to(x * IFOCAL // z, -(y * IFOCAL // z))
                x += tx
                z += tz
                if z <= INEAR:      # rear view: where it was is behind the screen
                    z = INEAR + 1
                ctx.line_to(x * IFOCAL // z, -(y * IFOCAL // z))
        ctx.stroke()
    else:
        ctx.rgb(*GREY)
        for p in g.dust:
            z = int(p[2])
            if z > INEAR:
                ctx.rectangle(int(p[0]) * IFOCAL // z, -(int(p[1]) * IFOCAL // z), 1.5, 1.5).fill()


    field = getattr(g, "field", None)
    if field:               # Capture Flag's rocks (build 224): far to near, rocks hiding
        _draw_field(ctx, g)
    else:
        objs = g.objs
        for o in objs:      # far to near when there is a convoy, so it hides what is behind
            if o.kind == "convoy":      # it (Brian, 2026-12-09)
                objs = sorted(objs, key=_far)
                break
        for o in objs:
            if st is not None and st.z > NEAR and o.z > st.z:
                continue            # beyond the station: drawn before it (_draw_space)
            _draw_obj(ctx, g, o)

    for boom in g.booms:
        fade = 1.0 - boom.t / boom.life
        if fade <= 0:
            continue
        ctx.rgb(1, 0.5 + 0.5 * fade, 0.2 * fade)
        for p in boom.parts:
            z = int(p[2])
            if z > INEAR:
                ctx.rectangle(int(p[0]) * IFOCAL // z - 1,
                              -(int(p[1]) * IFOCAL // z) - 1, 2.5, 2.5).fill()

    if g.beam > 0:      # the player's twin lasers meet at the crosshair
        ctx.rgb(*(g.laser_rgb or LASER_COLOURS.get(g.laser, RED)))
        ctx.begin_path()
        ctx.move_to(-60, 100)
        ctx.line_to(0, 0)
        ctx.move_to(60, 100)
        ctx.line_to(0, 0)
        ctx.stroke()

    t = g.lock
    if t is not None and t.z > NEAR:    # missile sights: a diamond round the ship, red
        k = FOCAL / t.z                 # (white for a low-risk ship) until the missile has locked on, then green
        h = int(t.bp.size * k) + 5
        if h < 9:
            h = 9
        elif h > 48:
            h = 48
        bx = int(t.x * k)
        by = -int(t.y * k)
        ctx.rgb(*(GREEN if g.locked else RED if hostile(t) else WHITE))
        ctx.begin_path()
        ctx.move_to(bx, by - h)
        ctx.line_to(bx + h, by)
        ctx.line_to(bx, by + h)
        ctx.line_to(bx - h, by)
        ctx.line_to(bx, by - h)
        ctx.stroke()


def hostile(o):
    """A ship that is a danger to you: a pirate, or anything attacking you
    (red on the radar and in the missile sights). A hull left adrift after
    its crew bailed out isn't (build 92: low-risk ships' sights are white)."""
    if o.state == "drift":
        return False
    return o.role == "pirate" or o.state == "attack" or o.state == "break"


def _sphere(x, y, z, r):
    """Where a sphere is on screen: (x, y, radius) in pixels, or None if it is
    behind you, too close to draw as a circle, or off screen."""
    if z < r * 0.5:
        return None
    k = FOCAL / z
    x *= k
    y *= -k
    r *= k
    if x - r > VIEW_HW or x + r < -VIEW_HW or y - r > VIEW_HH or y + r < -VIEW_HH:
        return None
    return x, y, r


# The sun and the planet are drawn to their true edge (build 104, Brian: the
# planet's horizon "just pops out of view", then "should not see the transfer"
# and "make the same for the sun"). A sphere seen in perspective is not the
# circle _sphere gives round its centre's image: 12 pixels out at 40 pixels
# across near the side of the view, worse close by, where _sphere drops it
# (centre under half a radius ahead) and the planet vanished. So unless it is
# tiny (GLOBE_MIN pixels, where the circle is within a pixel), each is one
# filled shape through its true edge: a horizon across the view that stays as
# you fly past, the planet's bright ring stroked along it (not along the
# screen's edge).
#
# Build 106: the edge is the circle of directions at the sphere's angular
# radius round its centre's; GLOBE_N directions round it from a table, in
# whole numbers (GLOBE_ONE = 1), each put on the screen; the part far to the
# side or behind you cut off (z under GLOBE_ZMIN) and the shape closed off
# the screen there. Before, near the planet it was worked out row by row
# in floats: on the badge every float is a new object, and the 6-8 KB of them
# a frame brought the 100 ms pause to collect them every few frames (the PERF
# lines: up to 117 ms frames there).
GLOBE_MIN = 6.0         # pixels: a smaller sphere is drawn as a circle
# the badge swapped the sphere's colour and space's when the shape reached a few
# thousand pixels off the screen (its drawing's numbers overflow; the old
# circles stopped at 2000): past this the shape is cut to just round the screen
GLOBE_SAFE = 600
CLIP_M = 4              # pixels round the screen the cut shape reaches
SUN_BAND = 4            # the old name (build 99)
GLOBE_N = 96            # directions round the edge (fewer for a small sphere)
GLOBE_ONE = 4096        # 1 in the whole numbers
# the cut: directions more than 60 degrees off straight ahead (z under half),
# where nothing is on the screen (its corners are 39 degrees off): every point
# then lands within about 360 pixels of the middle, so nothing needs cutting to
# the screen (an earlier cut just in front of you reached 13000 pixels out, and
# cutting that back took the badge 20 ms)
GLOBE_ZMIN = GLOBE_ONE // 2
_GCS = tuple((int(math.cos(i * TAU / GLOBE_N) * GLOBE_ONE), int(math.sin(i * TAU / GLOBE_N) * GLOBE_ONE))
             for i in range(GLOBE_N))
_GPX = [0] * GLOBE_N    # each edge direction (whole numbers)
_GPY = [0] * GLOBE_N
_GPZ = [0] * GLOBE_N
_EX = [0] * (GLOBE_N + 40)      # the shape on the screen (whole pixels)
_EY = [0] * (GLOBE_N + 40)
_EL = [False] * (GLOBE_N + 40)  # the line from this point to the next is the sphere's edge
_CAX = [0] * (GLOBE_N + 48)     # the shape cut to the screen, side by side (_poly_clipped)
_CAY = [0] * (GLOBE_N + 48)
_CBX = [0] * (GLOBE_N + 48)
_CBY = [0] * (GLOBE_N + 48)
_SEG = [0, 0, 0, 0]             # a line cut to the screen (_clip_seg)
_FAR_ARC = 12                   # points along the far closing arc


def _globe(ctx, cx, cy, cz, rad, fill, edge=None):
    """A sphere (centre cx, cy, cz, radius rad) to its true edge: filled in
    fill, its outline in edge (None: none). Inside it, all of it."""
    hw, hh = VIEW_HW, VIEW_HH
    d2 = cx * cx + cy * cy + cz * cz
    r2 = rad * rad
    if d2 <= r2:        # inside the edge (the sun's heat kills a little deeper in)
        ctx.rgb(*fill).rectangle(-hw, -hh, 2 * hw, 2 * hh).fill()
        return
    if cz > 0.0 and rad * FOCAL < GLOBE_MIN * cz:     # tiny: the circle is right
        c = _sphere(cx, cy, cz, rad)
        if c is not None:
            ctx.rgb(*fill).arc(c[0], c[1], c[2], 0, TAU, 0).fill()
            if edge is not None:
                ctx.rgb(*edge).arc(c[0], c[1], c[2], 0, TAU, 0).stroke()
        return
    d = math.sqrt(d2)
    cx /= d
    cy /= d
    cz /= d
    sa = rad / d                        # sin and cos of its angular radius
    ca = math.sqrt(1.0 - sa * sa)
    # all of it behind the view: its edge more than 50 degrees off straight ahead
    if cz < 0.64 and math.acos(cz) - math.asin(sa) > 0.87:
        return
    # two directions across the centre's, to go round it by
    if cy < 0.9 and cy > -0.9:
        ux, uy, uz = cz, 0.0, -cx       # (0, 1, 0) x c
    else:
        ux, uy, uz = 0.0, -cz, cy       # (1, 0, 0) x c
    k = 1.0 / math.sqrt(ux * ux + uy * uy + uz * uz)
    ux *= k
    uy *= k
    uz *= k
    vx = cy * uz - cz * uy              # c x u
    vy = cz * ux - cx * uz
    vz = cx * uy - cy * ux
    one = GLOBE_ONE
    # in whole numbers from here: no new object per point
    ccx = int(cx * ca * one)
    ccy = int(cy * ca * one)
    ccz = int(cz * ca * one)
    sux = int(ux * sa * one)
    suy = int(uy * sa * one)
    suz = int(uz * sa * one)
    svx = int(vx * sa * one)
    svy = int(vy * sa * one)
    svz = int(vz * sa * one)
    # fewer directions for a smaller one (its size on the screen, about)
    size = FOCAL * sa / (cz if cz > 0.2 else 0.2)
    n = 1 if size > 60.0 else 2 if size > 25.0 else 4
    m = GLOBE_N // n
    px, py, pz = _GPX, _GPY, _GPZ
    gcs = _GCS
    seen = 0
    j = 0
    for i in range(0, GLOBE_N, n):
        co, si = gcs[i]
        z = ccz + ((suz * co + svz * si) >> 12)
        px[j] = ccx + ((sux * co + svx * si) >> 12)
        py[j] = ccy + ((suy * co + svy * si) >> 12)
        pz[j] = z
        if z >= GLOBE_ZMIN:
            seen += 1
        j += 1
    if seen == 0:
        # its edge all behind you: all of the view, or none of it
        if cz >= ca:
            ctx.rgb(*fill).rectangle(-hw, -hh, 2 * hw, 2 * hh).fill()
        return
    f = int(FOCAL)
    zmin = GLOBE_ZMIN
    xs, ys, el = _EX, _EY, _EL
    q = 0
    if seen == m:       # all in front of you: the edge goes all the way round
        for i in range(m):
            z = pz[i]
            xs[i] = f * px[i] // z
            ys[i] = -f * py[i] // z
            el[i] = True
        q = m
    else:
        # round the edge, cut where it passes behind you, the shape closed by
        # an arc far off the screen between where it went out and came back
        out_x = out_y = 0
        for i in range(m):
            i2 = i + 1 if i + 1 < m else 0
            z1 = pz[i]
            z2 = pz[i2]
            in1 = z1 >= zmin
            in2 = z2 >= zmin
            if in1:
                xs[q] = f * px[i] // z1
                ys[q] = -f * py[i] // z1
                el[q] = True
                q += 1
            if in1 != in2:      # crossing the cut: the point on it
                x = px[i] + (px[i2] - px[i]) * (zmin - z1) // (z2 - z1)
                y = py[i] + (py[i2] - py[i]) * (zmin - z1) // (z2 - z1)
                sx = f * x // zmin
                sy = -f * y // zmin
                if in1:         # going out: from here round the far arc
                    xs[q] = sx
                    ys[q] = sy
                    el[q] = False
                    q += 1
                    out_x = sx
                    out_y = sy
                else:           # coming back: the far arc to here first
                    q = _far_arc(xs, ys, el, q, out_x, out_y, sx, sy, cx, cy, cz, ca) \
                        if q > 0 else q
                    xs[q] = sx
                    ys[q] = sy
                    el[q] = True
                    q += 1
        # if the edge started out behind you, the arc to its first point is left
        if pz[0] < zmin and q > 0:
            # the shape's first point came in from the cut; the last went out
            q = _far_arc(xs, ys, el, q, out_x, out_y, xs[0], ys[0], cx, cy, cz, ca)
    if q < 3:
        return
    big = False
    lim = GLOBE_SAFE
    for i in range(q):
        if xs[i] > lim or xs[i] < -lim or ys[i] > lim or ys[i] < -lim:
            big = True
            break
    if big:     # reaching far off the screen: cut to just round it first
        _poly_clipped(ctx, xs, ys, q, fill, edge, el)
    else:
        _poly(ctx, xs, ys, q, fill, edge, el)


def _far_arc(xs, ys, el, q, x0, y0, x1, y1, cx, cy, cz, ca):
    """Points along an arc off the screen from (x0, y0) to (x1, y1), going
    round the way that is inside the sphere's image (centre direction cx, cy,
    cz, cos of its angular radius ca), after the q points in xs, ys. Returns
    the new count. The arc's points come from the table (_GCS): a few floats
    once a frame to find where it starts and ends, and which way round."""
    n = GLOBE_N
    i0 = int(math.atan2(y0, x0) * n / TAU) % n
    i1 = int(math.atan2(y1, x1) * n / TAU) % n
    r = math.sqrt(x0 * x0 + y0 * y0)
    r1 = math.sqrt(x1 * x1 + y1 * y1)
    if r1 > r:
        r = r1
    steps = (i1 - i0) % n               # anticlockwise on the screen, i0 to i1
    if steps == 0:
        steps = n
    co, si = _GCS[(i0 + steps // 2) % n]
    # its middle as a direction: (x, -y, f) for (x, y) r out on the screen
    dx = co / GLOBE_ONE
    dy = -si / GLOBE_ONE
    dz = FOCAL / r
    if (dx * cx + dy * cy + dz * cz) < ca * math.sqrt(dx * dx + dy * dy + dz * dz):
        steps -= n                      # the other way round
    ri = int(r) + 2
    di = 1 if steps > 0 else -1
    every = (steps if steps > 0 else -steps) // _FAR_ARC + 1
    i = i0
    gcs = _GCS
    for k in range(0, steps if steps > 0 else -steps, every):
        co, si = gcs[i % n]
        xs[q] = ri * co >> 12
        ys[q] = ri * si >> 12
        el[q] = False
        q += 1
        i += di * every
    return q


def _poly(ctx, xs, ys, n, fill, edge, el):
    """Fill the closed shape through the first n points of xs, ys, and
    stroke in edge (None: not) the lines from each point el marks to the next."""
    ctx.rgb(*fill)
    ctx.begin_path()
    ctx.move_to(xs[0], ys[0])
    for i in range(1, n):
        ctx.line_to(xs[i], ys[i])
    ctx.fill()
    if edge is None:
        return
    ctx.rgb(*edge)
    ctx.begin_path()
    drawing = False
    for i in range(n):
        j = i + 1 if i + 1 < n else 0
        if el[i]:
            if not drawing:
                ctx.move_to(xs[i], ys[i])
                drawing = True
            ctx.line_to(xs[j], ys[j])
        else:
            drawing = False
    ctx.stroke()


def _clip_side(sx, sy, n, dx, dy, axis, lim, sign):
    """Cut the shape in sx, sy (n points) by one side of the box, keeping
    sign * coordinate <= lim (Sutherland-Hodgman), into dx, dy. Whole
    numbers only. Returns how many points that leaves."""
    if n == 0:
        return 0
    m = 0
    px = sx[n - 1]
    py = sy[n - 1]
    pin = sign * (px if axis == 0 else py) <= lim
    edge = sign * lim
    for i in range(n):
        x = sx[i]
        y = sy[i]
        cin = sign * (x if axis == 0 else y) <= lim
        if cin != pin:      # crossing the side: where
            if axis == 0:
                dx[m] = edge
                dy[m] = py + (y - py) * (edge - px) // (x - px)
            else:
                dx[m] = px + (x - px) * (edge - py) // (y - py)
                dy[m] = edge
            m += 1
        if cin:
            dx[m] = x
            dy[m] = y
            m += 1
        px = x
        py = y
        pin = cin
    return m


def _code(x, y, lx, ly):
    """Which sides of the box |x| <= lx, |y| <= ly the point is beyond (bits)."""
    c = 0
    if x < -lx:
        c = 1
    elif x > lx:
        c = 2
    if y < -ly:
        c |= 4
    elif y > ly:
        c |= 8
    return c


def _clip_seg(x0, y0, x1, y1, lx, ly):
    """The part of the line from (x0, y0) to (x1, y1) inside the box |x| <= lx,
    |y| <= ly (Cohen-Sutherland, whole numbers): True with it in _SEG, or
    False if none of it is."""
    c0 = _code(x0, y0, lx, ly)
    c1 = _code(x1, y1, lx, ly)
    while True:
        if not (c0 | c1):
            seg = _SEG
            seg[0] = x0
            seg[1] = y0
            seg[2] = x1
            seg[3] = y1
            return True
        if c0 & c1:
            return False
        c = c0 or c1
        if c & 8:
            x = x0 + (x1 - x0) * (ly - y0) // (y1 - y0)
            y = ly
        elif c & 4:
            x = x0 + (x1 - x0) * (-ly - y0) // (y1 - y0)
            y = -ly
        elif c & 2:
            y = y0 + (y1 - y0) * (lx - x0) // (x1 - x0)
            x = lx
        else:
            y = y0 + (y1 - y0) * (-lx - x0) // (x1 - x0)
            x = -lx
        if c == c0:
            x0 = x
            y0 = y
            c0 = _code(x0, y0, lx, ly)
        else:
            x1 = x
            y1 = y
            c1 = _code(x1, y1, lx, ly)


def _poly_clipped(ctx, xs, ys, n, fill, edge, el):
    """As _poly, for a shape reaching far off the screen: the fill cut to the
    screen plus CLIP_M, the outline's lines cut to it too (so never drawn
    along the cut). Whole numbers, into lists made once."""
    lx = VIEW_HW + int(CLIP_M)
    ly = VIEW_HH + int(CLIP_M)
    m = _clip_side(xs, ys, n, _CAX, _CAY, 0, lx, 1)
    m = _clip_side(_CAX, _CAY, m, _CBX, _CBY, 0, lx, -1)
    m = _clip_side(_CBX, _CBY, m, _CAX, _CAY, 1, ly, 1)
    m = _clip_side(_CAX, _CAY, m, _CBX, _CBY, 1, ly, -1)
    if m >= 3:
        cx = _CBX
        cy = _CBY
        ctx.rgb(*fill)
        ctx.begin_path()
        ctx.move_to(cx[0], cy[0])
        for i in range(1, m):
            ctx.line_to(cx[i], cy[i])
        ctx.fill()
    if edge is None:
        return
    ctx.rgb(*edge)
    ctx.begin_path()
    seg = _SEG
    for i in range(n):
        j = i + 1 if i + 1 < n else 0
        if el[i] and _clip_seg(xs[i], ys[i], xs[j], ys[j], lx, ly):
            ctx.move_to(seg[0], seg[1])
            ctx.line_to(seg[2], seg[3])
    ctx.stroke()


def _sun(ctx, sp, sun=None):
    _globe(ctx, sp.sx, sp.sy, sp.sz, sp.sr, SUN_COLOURS[sp.sun % len(SUN_COLOURS)])


def _sun_bands(ctx, sp):
    """The sun (the old name, build 99)."""
    _sun(ctx, sp)


def _planet(ctx, sp, planet=None):
    """The planet: filled in its colour with a brighter outline, to its true edge."""
    fill, edge = PLANET_COLOURS[sp.planet % len(PLANET_COLOURS)]
    _globe(ctx, sp.px, sp.py, sp.pz, sp.pr, fill, edge)


def _draw_space(ctx, sp, wire=WIRE_MIN, g=None):
    """The sun (filled), the planet (an outline, filled black if it is in
    front of the sun) and the station, in its government's colour. With g, the
    ships beyond the station are drawn before it, and it is drawn solid over them
    (build 151: they showed through it); _draw_world draws the rest after."""
    sun = _sphere(sp.sx, sp.sy, sp.sz, sp.sr)
    planet = _sphere(sp.px, sp.py, sp.pz, sp.pr)
    # whichever is nearer is drawn last, over the other
    sun_near = (sp.sx * sp.sx + sp.sy * sp.sy + sp.sz * sp.sz
                < sp.px * sp.px + sp.py * sp.py + sp.pz * sp.pz)
    if sun_near:
        _planet(ctx, sp, planet)
        _sun(ctx, sp, sun)
    else:
        _sun(ctx, sp, sun)
        _planet(ctx, sp, planet)
    st = sp.station
    if st is not None:
        # in front of the planet or the sun (filled discs) and over them: the station
        # hides them (build 151: over its outline only, before; the disc showed through)
        solid = False
        if st.z > NEAR:
            sd = st.x * st.x + st.y * st.y + st.z * st.z
            for disc, cx, cy, cz in ((planet, sp.px, sp.py, sp.pz), (sun, sp.sx, sp.sy, sp.sz)):
                if disc is not None and sd < cx * cx + cy * cy + cz * cz:
                    k = FOCAL / st.z
                    dx = st.x * k - disc[0]
                    dy = -st.y * k - disc[1]
                    if math.sqrt(dx * dx + dy * dy) < disc[2] + st.bp.size * k:
                        solid = True
        if g is not None and st.z > NEAR:
            for o in g.objs:
                if o.z > st.z:
                    _draw_obj(ctx, g, o)
                    solid = True    # hide what of it is behind the station
        # wire 0 (the docking computer's view): a wireframe at its true size
        # however far off, never a dot or marker
        draw_ship(ctx, st, station_colour(sp.gov), wire, solid or SOLID_SHIPS)


# the compass, right of the radar: a ring with a dot that points to the planet,
# or to the station in the safe zone; bright if it is ahead, dim behind
COMPASS_X = 80
COMPASS_Y = 60
COMPASS_R = 9
_COMPASS = tuple(
    (COMPASS_X + COMPASS_R * math.cos(i * TAU / 16) - 0.75,
     COMPASS_Y + COMPASS_R * math.sin(i * TAU / 16) - 0.75)
    for i in range(16)
)


COOL_CABIN = 30         # the same as game.COOL_CABIN
SCOOP_TEMP = 224        # the same as game.SCOOP_TEMP
SCOOP_ALT = 2000.0      # and game.SCOOP_ALT: the scoops' height, marked on the AL gauge
SUN_HEAT = 36.0         # the same as game.SUN_HEAT
# the altitude gauge is full where the cabin starts to warm, empty at the
# sun's surface: in sun radii above it, so it fits every sun's size
SUN_GAUGE_ALT = math.sqrt((285 - COOL_CABIN) / SUN_HEAT) - 1.0
# the cabin temperature gauge's colour, from cool to too hot: green while it
# is safe, through yellow and orange to red near the surface
CT_COLOURS = ((0.0, (0.2, 1.0, 0.3)), (0.45, (1.0, 0.9, 0.1)), (0.7, (1.0, 0.55, 0.1)),
              (0.86, (1.0, 0.15, 0.1)))
MAX_FUEL = 70           # the Cobra's full tank, tenths of a light year (Game.fuel_max: the ship's)


def ct_colour(cabin):
    """The cabin temperature gauge's colour (see CT_COLOURS), blended."""
    f = (cabin - COOL_CABIN) / (255.0 - COOL_CABIN)
    last = CT_COLOURS[0]
    for at, rgb in CT_COLOURS:
        if f <= at:
            if at == last[0]:
                return rgb
            k = (f - last[0]) / (at - last[0])
            a = last[1]
            return (a[0] + (rgb[0] - a[0]) * k, a[1] + (rgb[1] - a[1]) * k,
                    a[2] + (rgb[2] - a[2]) * k)
        last = (at, rgb)
    return last[1]


def _sun_gauges(ctx, g, sp):
    """Near the sun: cabin temperature (CT) and altitude above the sun (AL),
    two bars across the top of the screen, and the fuel (FU) under them. CT
    goes from green through yellow and orange to red near the surface; AL is
    full where the cabin starts to warm and empty at the sun's surface; FU is
    red below a quarter of a tank."""
    ctx.rgba(0, 0, 0, 0.6).rectangle(-74, -99, 148, 19).fill()    # readable against the sun
    text(ctx, "CT", -66, -92, 9, GREY)
    text(ctx, "AL", 66, -92, 9, GREY)
    ctx.rgb(*DIM).rectangle(-58, -94, 50, 4).fill()
    ctx.rgb(*DIM).rectangle(8, -94, 50, 4).fill()
    t = (g.cabin - COOL_CABIN) * 50 // (255 - COOL_CABIN)
    ctx.rgb(*ct_colour(g.cabin))
    ctx.rectangle(-58, -94, t, 4).fill()
    d = math.sqrt(sp.sx * sp.sx + sp.sy * sp.sy + sp.sz * sp.sz) - sp.sr
    a = int(50 * d / (SUN_GAUGE_ALT * sp.sr))
    a = 0 if a < 0 else 50 if a > 50 else a
    ctx.rgb(*CYAN).rectangle(8, -94, a, 4).fill()
    if getattr(g, "fuel_scoops", False):    # where the scoops start to fill (game.SCOOP_ALT)
        m = int(50 * SCOOP_ALT / (SUN_GAUGE_ALT * sp.sr))
        if 0 < m < 50:
            ctx.rgb(*YELLOW).rectangle(8 + m, -96, 1, 8).fill()
    full = getattr(g, "fuel_max", MAX_FUEL)     # the ship's own tank (ships.tank)
    if g.fuel is not None and full:     # the fuel, under them: watch it fill as you skim
        text(ctx, "FU", -66, -83, 9, GREY)
        ctx.rgb(*DIM).rectangle(-58, -85, 116, 4).fill()
        f = min(g.fuel, full) * 116 // full
        ctx.rgb(*(RED if g.fuel < full // 4 else GREEN)).rectangle(-58, -85, f, 4).fill()


PLANET_GAUGE_ALT = 1.0  # planet radii above its surface: nearer, the altitude gauge shows


def _planet_gauge(ctx, sp):
    """Near the planet (Brian, build 104): the altitude above it (AL), centred
    at the top, full PLANET_GAUGE_ALT radii up and empty at the surface, red in
    its last tenth. Nothing further out."""
    d = math.sqrt(sp.px * sp.px + sp.py * sp.py + sp.pz * sp.pz) - sp.pr
    if d >= PLANET_GAUGE_ALT * sp.pr:
        return
    # centred under the frame time (Brian), the label on its left
    ctx.rgba(0, 0, 0, 0.6).rectangle(-40, -99, 72, 10).fill()      # readable against the planet
    text(ctx, "AL", -33, -92, 9, GREY)
    ctx.rgb(*DIM).rectangle(-25, -94, 50, 4).fill()
    a = int(50 * d / (PLANET_GAUGE_ALT * sp.pr))
    a = 0 if a < 0 else 50 if a > 50 else a
    ctx.rgb(*(RED if a < 5 else CYAN)).rectangle(-25, -94, a, 4).fill()


def compass_target(g):
    """(x, y, z, rgb) the compass points at: the planet, the station in its safe zone,
    or in multiplayer what the mode wants (duel.Duel.compass); None for nothing."""
    sp = g.space
    if sp is not None:
        if sp.witch:
            return None
        st = sp.station
        if sp.safe and st is not None:
            return st.x, st.y, st.z, station_colour(sp.gov)
        return sp.px, sp.py, sp.pz, PLANET
    net = getattr(g, "net", None)
    t = net.compass() if net is not None else None
    if t is None:
        return None
    o, rgb = t
    return o.x, o.y, o.z, rgb


NET_DIM = (0.25, 0.25, 0.3)     # a gauge's empty part


def draw_net_line(ctx, g, y):
    """Multiplayer's line along the top (duel.Duel.hud_rows), y its middle: the score, or
    the convoy's or station's energy, time left, shield and pirates docked. Rectangles
    only (build 163: the text it was cost 20-30 ms a frame on the badge)."""
    net = getattr(g, "net", None)
    if net is None:
        return
    top = y - 6
    for kind, x, dy, a, b, rgb in net.hud_rows():
        yy = top + dy
        if kind == "bar":
            w = int(a * b + 0.5) if b > 0 else 0
            if w < a:
                ctx.rgb(*NET_DIM).rectangle(x + w, yy, a - w, 5).fill()
            if w > 0:
                ctx.rgb(*rgb).rectangle(x, yy, w, 5).fill()
        elif kind == "num":
            ctx.rgb(*rgb)
            number(ctx, a, x, yy, _BIG, b)
        elif kind == "clock":   # m:ss
            ctx.rgb(*rgb)
            x += number(ctx, a // 60, x, yy, _BIG, -1) + 2
            ctx.rectangle(x, yy + 2, 2, 2).fill()
            ctx.rectangle(x, yy + 7, 2, 2).fill()
            x += 4
            x += number(ctx, (a % 60) // 10, x, yy, _BIG, -1) + 3
            number(ctx, a % 10, x, yy, _BIG, -1)
        elif kind == "of":      # /b after the number a: a slash of five steps
            ctx.rgb(*rgb)
            x += 10 * len(str(a)) + 1
            for i in range(5):
                ctx.rectangle(x + 4 - i, yy + 2 * i, 2, 3).fill()
            number(ctx, b, x + 9, yy, _BIG, -1)
        else:                   # pips: b marks, a of them lit
            for i in range(b):
                ctx.rgb(*(rgb if i < a else NET_DIM)).rectangle(x + i * 9, yy, 6, 6).fill()


FLAG_LAMP = (-80, 70)    # Capture Flag's lamp on the round HUD (build 225), across from the compass


def flag_lamp(g):
    """Capture Flag's lamp (build 225): None (no lamp: not Capture Flag), False (unlit: you
    carry no flag) or the colour of the flag you carry."""
    net = getattr(g, "net", None)
    if net is None or not hasattr(net, "flag_lamp"):
        return None
    return net.flag_lamp()


def team_mark(g):
    """Our team in a multiplayer team mode (build 263): (name, colour), else None."""
    net = getattr(g, "net", None)
    if net is None or not hasattr(net, "team_mark"):
        return None
    return net.team_mark()


def radar_kind(o):
    """How a scanner shows o specially: "rock" (a dim dot, no stick), "ring" (a hollow
    square) or None (as usual). Builds 224-225; the Pi's and the Tufty's scanners ask too."""
    if o.rock_r:
        return "rock"
    if o.kind == "mark" and o.bp.name == "RING":
        return "ring"
    return None


def _compass(ctx, t):
    ctx.rgb(*RADAR_GRID)        # its ring as bright as the radar's (build 139)
    for px, py in _COMPASS:
        ctx.rectangle(px, py, 1.5, 1.5).fill()
    x, y, z, rgb = t
    d = math.sqrt(x * x + y * y + z * z)
    if d < 1:
        return
    k = (COMPASS_R - 2) / d
    dx = COMPASS_X + int(x * k)
    dy = COMPASS_Y - int(y * k)
    if z >= 0:
        ctx.rgb(*rgb).rectangle(dx - 1.5, dy - 1.5, 3, 3).fill()
    else:
        ctx.rgb(rgb[0] * 0.4, rgb[1] * 0.4, rgb[2] * 0.4).rectangle(dx - 1, dy - 1, 2, 2).fill()


def _vbar(ctx, x, frac, rgb):
    ctx.rgb(*DIM).rectangle(x, -30, 6, 60).fill()
    if frac > 0:
        if frac > 1:
            frac = 1
        h = 60 * frac
        ctx.rgb(*rgb).rectangle(x, 30 - h, 6, h).fill()


def draw_hud(ctx, g, ms=None, ring=True):
    """The HUD: the layout's own (a dashboard), or the round one (_hud); then
    back to the 240 canvas for the pause menu."""
    global VIEW_HW, VIEW_HH
    lay = _layout()
    if not lay.leds:            # no LEDs to be seen: show being hit on the screen
        ring = True
    try:
        if not lay.hud(ctx, g, ms, ring):
            _hud(ctx, g, ms, ring)
    finally:
        VIEW_HW = VIEW_HH = 120
        lay.done(ctx)


def _hud(ctx, g, ms=None, ring=True):
    """Crosshair, gauges, radar and numbers. ring: flash a red ring when hit
    (for badges where the LEDs can't be used for that)."""
    # crosshair (not in the docking computer's view from behind your ship)
    if not getattr(g, "autodock", False) and g.laser is not None:      # as Elite: only with a laser here
        ctx.rgb(*GREEN)
        ctx.rectangle(6, -0.75, 8, 1.5).fill()
        ctx.rectangle(-14, -0.75, 8, 1.5).fill()
        ctx.rectangle(-0.75, 6, 1.5, 8).fill()
        ctx.rectangle(-0.75, -14, 1.5, 8).fill()

    # gauges: speed and laser heat on the left, shield and energy on the right
    _vbar(ctx, -112, g.speed / getattr(g, "max_speed", 40.0), CYAN if g.jumping else GREEN)
    _vbar(ctx, -103, g.heat, RED if g.hot else YELLOW)
    _vbar(ctx, 97, g.shield / 100.0, CYAN)
    _vbar(ctx, 106, g.hull / 100.0, GREEN if g.hull > 30 else RED)

    # missiles left, one slot for each of the ship's pylons (build 82)
    for i in range(getattr(g, "max_missiles", 4)):
        ctx.rgb(*(GREEN if i < g.missiles else DIM)).rectangle(-70 + i * 9, 56, 6, 4).fill()

    # radar: across is left-right, up the ellipse is ahead, sticks show height
    ctx.rgb(*RADAR_GRID)
    for px, py in _RADAR:
        ctx.rectangle(px, py, 1.5, 1.5).fill()
    ctx.rectangle(-RADAR_RX, RADAR_Y - 0.5, 2 * RADAR_RX, 1).fill()
    ctx.rectangle(-0.5, RADAR_Y - RADAR_RY, 1, 2 * RADAR_RY).fill()
    for o in g.objs:        # in whole numbers, like draw_ship
        x = int(o.x)
        z = int(o.z)
        if x * x + z * z > _RADAR_R2:
            continue
        bx = x * RADAR_RX // _RADAR_R
        by = RADAR_Y - z * RADAR_RY // _RADAR_R
        h = int(o.y) * 22 // _RADAR_R
        if h > 22:
            h = 22
        elif h < -6:
            h = -6
        if o.rock_r:        # a field rock (build 224): a small dim dot at its height, no stick
            ctx.rgb(*ROCK_RADAR)
            ctx.rectangle(bx - 1, by - h - 1, 2, 2).fill()
            continue
        if o.kind == "mark" and o.bp.name == "RING":    # Capture Flag's rings (build 225): a
            ctx.rgb(*o.rgb)                             # bigger hollow square, to find at a glance
            if h >= 0:
                ctx.rectangle(bx, by - h, 1, h).fill()
            else:
                ctx.rectangle(bx, by, 1, -h).fill()
            y = by - h
            ctx.rectangle(bx - 3, y - 3, 7, 1).fill()
            ctx.rectangle(bx - 3, y + 3, 7, 1).fill()
            ctx.rectangle(bx - 3, y - 2, 1, 5).fill()
            ctx.rectangle(bx + 3, y - 2, 1, 5).fill()
            continue
        if o.rgb is not None and not o.upgrade:     # another player's, the convoy, a ring
            ctx.rgb(*o.rgb)
        elif o.kind == "ship" or o.kind == "npc":   # hostile ships red, the police blue, traders white
            if hostile(o):
                ctx.rgb(*RED)
            elif o.role == "police":
                ctx.rgb(*POLICE_BLUE)
            else:
                ctx.rgb(*WHITE)
        else:
            ctx.rgb(*(UPGRADE_RGB if o.upgrade else o.rgb or COLOUR[o.kind]))
        if h >= 0:
            ctx.rectangle(bx, by - h, 1, h).fill()
        else:
            ctx.rectangle(bx, by, 1, -h).fill()
        ctx.rectangle(bx - 1, by - h - 1, 3, 3).fill()
    t = compass_target(g)       # nothing to point at in witchspace
    if t is not None:
        _compass(ctx, t)
    lamp = flag_lamp(g)
    if lamp is not None:        # Capture Flag: the flag lamp, left of the radar (build 225)
        x, y = FLAG_LAMP
        if lamp:
            ctx.rgb(*lamp).rectangle(x - 5, y - 5, 10, 10).fill()
        else:
            ctx.rgb(*GREY).rectangle(x - 5, y - 5, 10, 10).fill()
            ctx.rgb(0, 0, 0).rectangle(x - 4, y - 4, 8, 8).fill()
    sp = g.space
    if sp is not None:
        st = sp.station     # far off it is beyond cheap whole numbers, so check first
        if st is not None and -_RADAR_R < st.x < _RADAR_R and -_RADAR_R < st.z < _RADAR_R:
            x = int(st.x)
            z = int(st.z)
            if x * x + z * z <= _RADAR_R2:
                bx = x * RADAR_RX // _RADAR_R
                by = RADAR_Y - z * RADAR_RY // _RADAR_R
                h = int(max(-6000.0, min(22000.0, st.y))) * 22 // _RADAR_R
                ctx.rgb(*station_colour(sp.gov))
                if h >= 0:
                    ctx.rectangle(bx, by - h, 1, h).fill()
                else:
                    ctx.rectangle(bx, by, 1, -h).fill()
                ctx.rectangle(bx - 2, by - h - 2, 5, 5).fill()
        if g.cabin > COOL_CABIN:
            _sun_gauges(ctx, g, sp)
        elif not sp.witch:
            _planet_gauge(ctx, sp)

    # combat practice: wave (yellow) and score (white), as one centred row of
    # digits; a commander's flight has neither, nor a duel (its score is on its end screen)
    if sp is None and getattr(g, "net", None) is None:
        wave = str(g.wave)
        score = str(g.score)
        width = (len(wave) + len(score)) * 10 - 6 + 9
        x = -width / 2.0
        ctx.rgb(*YELLOW)
        x += number(ctx, g.wave, x, -102, _BIG, -1) + 9
        ctx.rgb(*WHITE)
        number(ctx, g.score, x, -102, _BIG, -1)
    elif sp is None:        # multiplayer: its score along the top
        draw_net_line(ctx, g, -98)
    if ms is not None:      # frame time in ms, small, just above
        ctx.rgb(*GREY)
        number(ctx, ms, 0, -114, _SMALL)

    if g.bomb_t > 0:    # the energy bomb: the screen flashes white
        ctx.rgba(1, 1, 1, min(1.0, g.bomb_t * 2.0)).rectangle(-VIEW_HW, -VIEW_HH, 2 * VIEW_HW, 2 * VIEW_HH).fill()
    if g.over and g.ejected:
        ctx.rgba(0, 0, 0, 0.8).rectangle(-100, -42, 200, 100).fill()
        text(ctx, "ESCAPE POD", 0, -22, 24, YELLOW)
        text(ctx, "ship and cargo lost", 0, 6, 13, WHITE)
        text(ctx, "C: to the station" if g.again.endswith("station") else g.again,
             0, 30, 12, GREY)
        text(ctx, "F: title screen", 0, 46, 12, GREY)
    elif getattr(g, "net", None) is not None and g.net.showing(g):   # multiplayer's end screen
        draw_duel_over(ctx, g, -52)
    elif g.over:
        ctx.rgba(0, 0, 0, 0.8).rectangle(-100, -42, 200, 100).fill()
        text(ctx, "GAME OVER", 0, -22, 26, RED)
        text(ctx, "SCORE %d   KILLS %d" % (g.score, g.kills), 0, 6, 14, WHITE)
        text(ctx, g.again, 0, 30, 12, GREY)
        text(ctx, "F: title screen", 0, 46, 12, GREY)
    elif draw_countdown(ctx, g):
        pass
    elif g.msg_t > 0:
        # a dark band behind it, so it can be read against the sun
        ctx.rgba(0, 0, 0, 0.6).rectangle(-78, -75, 156, 18).fill()
        text(ctx, g.msg, 0, -66, 14, YELLOW)

    if ring and g.flash > 0:     # just been hit
        ctx.line_width = 6
        ctx.rgb(*RED).arc(0, 0, 116, 0, TAU, 0).stroke()
        ctx.line_width = 1.5
