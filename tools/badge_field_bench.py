# Run on the badge (mpremote connect PORT run tools/badge_field_bench.py), with the app
# copied to /apps/ace_commander: times Capture Flag's field (builds 224-231) as the badge
# draws it, for plans/MULTIPLAYER_EXTRAS.md section 4. Prints lines starting FB.
#  1. heap: the field's rocks loaded (mem_alloc before / after)
#  2. frames from three places in the field, the camera turning, with cockpit.FILLS_MAX
#     0, 1 and 3: draw (world + HUD), end_frame, placing the rocks, garbage, fills a frame
#  3. masking: does ctx.clip() exist, the cost of a screen-minus-outline clip, and how much
#     slower lines are drawn after it. The masked frame is left on screen for 4 s.
# MicroPython only.
import gc
import math
import sys
import time

import system.scheduler  # noqa: F401  (the firmware's eventbus needs it first)
import display

sys.path.insert(0, "/apps")
from ace_commander import cockpit, duel, field, game  # noqa: E402

try:
    from ace_commander.ship_data import SHIPS
except ImportError:
    from ace_commander.original_ships import SHIPS

SEED = 1234
FRAMES = 40
SKIP = 4
us = time.ticks_us
diff = time.ticks_diff


def unit(x, y, z):
    d = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / d, y / d, z / d)


def look(fx, fy, fz, tx, ty, tz):
    n = unit(tx - fx, ty - fy, tz - fz)
    sx = unit(n[2], 0.0, -n[0])                 # up (0, 1, 0) x n
    ry = (n[1] * sx[2] - n[2] * sx[1], n[2] * sx[0] - n[0] * sx[2], n[0] * sx[1] - n[1] * sx[0])
    return [sx[0], sx[1], sx[2], ry[0], ry[1], ry[2], n[0], n[1], n[2]]


gc.collect()
a0 = gc.mem_alloc()
g = game.Game(SHIPS)
g.objs[:] = []
g.dust = []
g.quiet = True
gc.collect()
a1 = gc.mem_alloc()
rocks = field.make(SEED)
objs = duel.rock_objs(g, rocks)
bp = duel.ring_blueprint()
rings = []
for k in (0, 1):
    o = game.Obj(bp, "mark", 0.0, 0.0, 0.0)
    o.rgb = duel.TEAM_RGB[k]
    o.label = None
    o.world = (0, 0, int(duel.RING_Z) if k else -int(duel.RING_Z))
    g.objs.append(o)
    rings.append(o)
gc.collect()
a2 = gc.mem_alloc()
print("FB heap: game %d B, field (%d rocks + 2 rings) %d B, free %d" % (
    a1 - a0, len(rocks), a2 - a1, gc.mem_free()))


def place(t):
    duel.place_rocks(g, objs, t)
    for o in rings:
        x, y, z = o.world
        g.place_i(o, x, y, z, duel._IDENT_I)


fills = [0]
_draw_ship = cockpit.draw_ship


def counting(ctx, o, rgb, wire, solid=False, *a):
    if solid:
        fills[0] += 1
    return _draw_ship(ctx, o, rgb, wire, solid, *a)


# (name, camera, the point it turns round): red's start, the middle, red's ring
VIEWS = (
    ("START", (-500.0, 0.0, -6500.0), (0.0, 0.0, 0.0)),
    ("MIDDLE", (300.0, 400.0, -1500.0), (0.0, 0.0, 2000.0)),
    ("RING", (0.0, 0.0, -5000.0), (0.0, 0.0, 5000.0)),
)
TURN = 0.6      # radians the camera swings either side of its target over the run


def run(name, cam, at, n):
    cockpit.FILLS_MAX = n
    tw = te = tp = th = 0
    worst = 0
    garb = 0
    fsum = 0
    cockpit.draw_ship = counting
    for f in range(FRAMES + SKIP):
        a = TURN * math.sin(f * 6.283 / FRAMES)
        dx = at[0] - cam[0]
        dz = at[2] - cam[2]
        c = math.cos(a)
        s = math.sin(a)
        tx = cam[0] + dx * c - dz * s
        tz = cam[2] + dx * s + dz * c
        t0 = us()
        g.set_anchor(cam[0], cam[1], cam[2], look(cam[0], cam[1], cam[2], tx, at[1], tz))
        place(f * 0.05)
        t1 = us()
        gc.collect()
        gc.disable()
        m0 = gc.mem_alloc()
        fills[0] = 0
        ctx = display.get_ctx()
        t2 = us()
        cockpit.draw_world(ctx, g)
        t25 = us()
        cockpit.draw_hud(ctx, g)
        t3 = us()
        m1 = gc.mem_alloc()
        gc.enable()
        display.end_frame(ctx)
        t4 = us()
        if f >= SKIP:
            tp += diff(t1, t0)
            w = diff(t3, t2)
            tw += w
            worst = max(worst, w)
            te += diff(t4, t3)
            th += diff(t3, t25)
            garb += m1 - m0
            fsum += fills[0]
    cockpit.draw_ship = _draw_ship
    print("FB %-6s FILLS_MAX %d: draw %.1f ms (worst %.1f; HUD %.1f), end_frame %.1f, place all %.1f, "
          "garbage %d B, fills %.2f a frame" % (
              name, n, tw / FRAMES / 1000, worst / 1000, th / FRAMES / 1000, te / FRAMES / 1000, tp / FRAMES / 1000,
              garb // FRAMES, fsum / FRAMES))


keep = g.objs[:]
g.objs[:] = rings          # baseline: the rings alone, no rocks
g.field = []
for name, cam, at in VIEWS:
    run(name + "-", cam, at, 0)
g.objs[:] = keep
g.field = [o for _, o in objs]
for name, cam, at in VIEWS:
    for n in (0, 1, 3):
        run(name, cam, at, n)
cockpit.FILLS_MAX = 3


# 3. masking
ctx = display.get_ctx()
print("FB ctx has: clip %s, save %s, restore %s, reset_clip %s" % (
    hasattr(ctx, "clip"), hasattr(ctx, "save"), hasattr(ctx, "restore"),
    hasattr(ctx, "reset_clip")))
display.end_frame(ctx)

OUTLINE = [(-60, -50), (10, -80), (70, -30), (60, 40), (-10, 70), (-70, 20)]   # convex, clockwise


def mask_path(ctx):
    ctx.begin_path()
    ctx.move_to(-120, -120)         # the whole screen one way round
    ctx.line_to(120, -120)
    ctx.line_to(120, 120)
    ctx.line_to(-120, 120)
    ctx.close_path()
    x, y = OUTLINE[0]
    ctx.move_to(x, y)               # the rock's outline the other way round
    for x, y in OUTLINE[:0:-1]:
        ctx.line_to(x, y)
    ctx.close_path()


LINES = []
for i in range(60):
    x = (i * 73 + 31) % 231 - 115
    y = (i * 57 + 11) % 231 - 115
    LINES.append((x, y, -x // 2, 115 - (i * 37) % 231))


def lines(ctx):
    ctx.rgb(1, 1, 1)
    ctx.line_width = 1.5
    ctx.begin_path()
    for ax, ay, bx, by in LINES:
        ctx.move_to(ax, ay)
        ctx.line_to(bx, by)
    ctx.stroke()


def frame(clip, n=20):
    tc = tl = te = 0
    for _ in range(n):
        ctx = display.get_ctx()
        ctx.rgb(0, 0, 0).rectangle(-120, -120, 240, 240).fill()
        t0 = us()
        if clip:
            ctx.save()
            mask_path(ctx)
            ctx.clip()
        t1 = us()
        lines(ctx)
        ctx.rgb(0.2, 0.4, 1.0).rectangle(-120, -120, 240, 240).fill()   # would cover all
        lines(ctx)
        t2 = us()
        if clip:
            ctx.restore()
        display.end_frame(ctx)
        t3 = us()
        tc += diff(t1, t0)
        tl += diff(t2, t1)
        te += diff(t3, t2)
    return tc / n / 1000, tl / n / 1000, te / n / 1000


if hasattr(ctx, "clip") and hasattr(ctx, "save"):
    c0, l0, e0 = frame(False)
    try:
        c1, l1, e1 = frame(True)
        print("FB clip: setting it %.2f ms; lines + a full fill + lines %.2f ms without, "
              "%.2f ms with it (end_frame %.1f / %.1f)" % (c1, l0, l1, e0, e1))
        ctx = display.get_ctx()             # leave the masked frame on screen
        ctx.rgb(0, 0, 0).rectangle(-120, -120, 240, 240).fill()
        ctx.save()
        mask_path(ctx)
        ctx.clip()
        ctx.rgb(0.2, 0.4, 1.0).rectangle(-120, -120, 240, 240).fill()
        ctx.restore()
        ctx.rgb(1, 0.6, 0)
        ctx.line_width = 2
        ctx.begin_path()
        x, y = OUTLINE[0]
        ctx.move_to(x, y)
        for x, y in OUTLINE[1:]:
            ctx.line_to(x, y)
        ctx.close_path()
        ctx.stroke()
        display.end_frame(ctx)
        print("FB on screen now: blue all round, BLACK inside the orange outline = masking works; "
              "blue inside it = it doesn't")
        time.sleep(4)
    except Exception as e:
        print("FB clip failed:", repr(e))
print("FB done")
