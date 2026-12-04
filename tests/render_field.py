"""Render Capture Flag's asteroid field (build 224) to tests/shots/field_*.png:

  field_map.png        the field from above (x across, z up) and from the side (z across,
                       y up): the rocks to scale, the two rings, the starts, the open tubes
  field_red_start.png  the badge's view from red's start, looking at the middle
  field_ring_view.png  the badge's view from red's ring straight at blue's: the blocker
  field_hide_*.png     a blue ship behind a large rock: fill when behind (the badge), no
                       fills (FILLS_MAX 0), and always solid (the Pi's spectator and server)
  field_close.png      flying close past a large splinter
  field_near.png       right by a large rock, part of it behind you (build 230: cut at the
                       near plane, filled over the ship behind it)
  field_dense_*.png    DENSE (build 227, Pi-only games; a sphere since build 231; _edge: outside it): the map, the view from red's start
                       and from red's ring, as the Pi draws them (rocks solid)

python3 tests/render_field.py [SEED]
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
from ace_commander import cockpit, duel, field, game

OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1234


class _Link:
    id = b"\x02\x00\x00\x00\x00\x01"

    def send(self, msg):
        pass

    def recv(self):
        return None, None


def _ships():
    try:
        from ace_commander.ship_data import SHIPS
    except ImportError:
        from ace_commander.original_ships import SHIPS
    return SHIPS


def _look(fx, fy, fz, tx, ty, tz):
    """Axes (rows side, roof, nose) for a camera at f looking at t, roof up."""
    n = game._unit(tx - fx, ty - fy, tz - fz)
    up = (0.0, 1.0, 0.0)
    sx = game._unit(up[1] * n[2] - up[2] * n[1], up[2] * n[0] - up[0] * n[2], up[0] * n[1] - up[1] * n[0])
    ry = (n[1] * sx[2] - n[2] * sx[1], n[2] * sx[0] - n[0] * sx[2], n[0] * sx[1] - n[1] * sx[0])
    return list(sx) + list(ry) + list(n)


def arena(cam, at, ships=(), dense=False):
    """A Game with the field, the rings and ships ((x, y, z, colour, name) each, facing
    the camera) round a camera at cam looking at at."""
    g = game.Game(_ships())
    g.set_anchor(cam[0], cam[1], cam[2], _look(*(tuple(cam) + tuple(at))))
    d = duel.Duel(_Link(), "RENDER", 1)
    d.mode = duel.CTF
    d.field = field.make(SEED, dense)
    g.objs[:] = []
    d._make_marks(g)
    cobra = g.types.get("COBRA MK III") or list(g.types.values())[0]
    for x, y, z, col, name in ships:
        o = game.Obj(cobra, "player", 0.0, 0.0, 0.0)
        o.rgb = cockpit.ship_rgb(col)
        o.label = name
        g.place(o, x, y, z, _look(x, y, z, *cam))
        g.objs.append(o)
    g.dust = []
    g.quiet = True
    g.msg_t = 0.0
    return g, d


def carrying(g, d, k):
    """The HUD as in a game: the multiplayer line, and (k) carrying team k's flag."""
    g.net = d
    d.slot = 0
    d.flying = True
    d.carrier = [duel.NOBODY, duel.NOBODY]
    if k is not None:
        d.carrier[k] = 0


def frame(g, name):
    c = PilCtx(3)
    cockpit.draw(c, g)
    c.finish(os.path.join(OUT, name))
    print("wrote", name)


def field_map(name, dense=False):
    from PIL import Image, ImageDraw
    rocks = field.make(SEED, dense)
    bps = field.blueprints()
    W, H = 760, 1000
    img = Image.new("RGB", (W * 2 + 40, H + 60), (8, 8, 14))
    d = ImageDraw.Draw(img, "RGBA")
    k = (W / 21000.0) if dense else H / 16000.0     # world units to pixels

    def panel(ox, across, up, a_name, u_name, title):
        cx = ox + W // 2
        cy = 30 + H // 2

        def p(a, u):
            return (cx + a * k, cy - u * k)
        d.rectangle([ox, 30, ox + W, 30 + H], outline=(60, 60, 80))
        d.text((ox + 6, 8), title, fill=(220, 220, 220))
        for g_ in range(-14000, 14001, 1000):    # a grid every 1000
            col = (40, 40, 56) if g_ else (70, 70, 90)
            if -W / 2 <= g_ * k <= W / 2:
                d.line([p(g_, -8000), p(g_, 8000)], fill=col)
            if -H / 2 <= g_ * k <= H / 2:
                d.line([p(-W / 2 / k, g_), p(W / 2 / k, g_)], fill=col)
        if across == 0:     # from above: the open tubes (x within CLEAR, beyond CLEAR_FROM)
            for s in (-1, 1):
                a, b = s * field.CLEAR_FROM, s * field.CLEAR_TO
                d.rectangle([p(-field.CLEAR, max(a, b))[0], p(0, max(a, b))[1],
                             p(field.CLEAR, 0)[0], p(0, min(a, b))[1]], outline=(90, 90, 40))
        if dense:           # build 231: the playing field's edge (never drawn in the game)
            for r_, col in ((field.SPHERE_R, (200, 80, 80)), (field.SPHERE_R - duel.EDGE_WARN,
                                                            (150, 130, 60))):
                d.ellipse([p(-r_, r_), p(r_, -r_)], outline=col, width=2)
        for rk in rocks:
            bp = bps[rk.shape]
            m = rk.axes_at(0.0)
            pts = []
            for vx, vy, vz in bp.verts:
                w = (rk.x + (vx * m[0] + vy * m[3] + vz * m[6]) / 16384.0,
                     rk.y + (vx * m[1] + vy * m[4] + vz * m[7]) / 16384.0,
                     rk.z + (vx * m[2] + vy * m[5] + vz * m[8]) / 16384.0)
                pts.append(p(w[across], w[up]))
            hull = _hull(pts)
            d.polygon(hull, fill=(110, 90, 60, 200), outline=(184, 153, 115))
        for s, col in ((-1, duel.TEAM_RGB[0]), (1, duel.TEAM_RGB[1])):
            rgb = tuple(int(c * 255) for c in col)
            z = s * duel.RING_Z
            if across == 0:
                d.line([p(-duel.RING_R, z), p(duel.RING_R, z)], fill=rgb, width=4)
            else:
                d.line([p(z, -duel.RING_R), p(z, duel.RING_R)], fill=rgb, width=4)
            for mate in range(4):
                x, y, zz = duel.spawn_pose(duel.CTF, 0, team=(0 if s < 0 else 1), mate=mate)[:3]
                w = (x, y, zz)
                q = p(w[across], w[up])
                d.ellipse([q[0] - 4, q[1] - 4, q[0] + 4, q[1] + 4], fill=rgb)
        d.text((ox + 6, 30 + H + 8), "%s across, %s up; grid 1000; seed %d; %s, %d rocks" % (
            a_name, u_name, SEED, ("DENSE (red: the edge, amber: FIELD EDGE)" if dense else "NORMAL"),
            len(rocks)),
               fill=(160, 160, 160))

    panel(0, 0, 2, "x", "z", "FROM ABOVE: red's ring and starts at the bottom, blue's at the top")
    panel(W + 40, 2, 1, "z", "y", "FROM THE SIDE: red on the left, blue on the right")
    img.save(os.path.join(OUT, name))
    print("wrote", name)


def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    out = []
    for half in (pts, pts[::-1]):
        start = len(out)
        for q in half:
            while len(out) >= start + 2:
                (ax, ay), (bx, by) = out[-2], out[-1]
                if (bx - ax) * (q[1] - ay) - (by - ay) * (q[0] - ax) > 0:
                    break
                out.pop()
            out.append(q)
        out.pop()
    return out


def _clear_of(rocks, p):
    """p, moved up and aside until no rock is within its size and 1500 of it."""
    x, y, z = p
    while any(math.dist((x, y, z), (r.x, r.y, r.z)) < r.far + 1500 for r in rocks):
        x += 250
        y += 150
    return (x, y, z)


def main():
    field_map("field_map.png")
    rocks = field.make(SEED)
    # red's start, looking down the field to blue's ring
    g, d = arena((-500, 0, -6500), (0, 0, 0))
    carrying(g, d, None)
    frame(g, "field_red_start.png")
    # in red's ring, looking straight at blue's: the blocker in the way (build 226)
    g, d = arena((0, 0, -duel.RING_Z), (0, 0, duel.RING_Z))
    carrying(g, d, None)
    frame(g, "field_ring_view.png")
    # carrying blue's flag home, past the middle: the flag lamp lit blue
    g, d = arena(_clear_of(rocks, (300, 200, 1500)), (-500, 0, -6500))
    carrying(g, d, 1)
    frame(g, "field_flag_home.png")
    # a blue ship just behind the nearest large rock, seen from 2500 in front of it
    big = [r for r in rocks if r.size == field.LARGE and r.design != field.SPLINTER] or \
          [r for r in rocks if r.size == field.LARGE]
    rk = big[0]
    cam = (rk.x, rk.y + 150, rk.z - 2600)
    ship = (rk.x + rk.r * 0.75, rk.y + 120, rk.z + rk.far + 500, 3, "CAT")
    for nm, solid, fills in (("field_hide_badge.png", False, 3), ("field_hide_nofill.png", False, 0),
                             ("field_hide_solid.png", True, 3)):
        cockpit.SOLID_SHIPS = solid
        cockpit.FILLS_MAX = fills
        g, _ = arena(cam, (rk.x, rk.y, rk.z), [ship])
        frame(g, nm)
    cockpit.SOLID_SHIPS = False
    cockpit.FILLS_MAX = 3
    # close past a splinter (or any large rock)
    sp = [r for r in rocks if r.design == field.SPLINTER and r.size >= field.MEDIUM] or big
    rk = sp[0]
    g, _ = arena((rk.x - rk.far * 1.4, rk.y + 200, rk.z - rk.far * 1.2), (rk.x, rk.y, rk.z))
    frame(g, "field_close.png")
    # right by a large lump, part of it behind you, a ship behind it (build 230)
    rk = [r for r in rocks if r.size == field.LARGE and r.design == field.LUMP][0]
    cam = (rk.x - 1150, rk.y + 150, rk.z - 650)
    g, _ = arena(cam, (cam[0] + 900, cam[1], cam[2] + 4000),
                 [(rk.x + 900, rk.y + 150, rk.z + 2600, 3, "CAT")])
    frame(g, "field_near.png")
    # DENSE (build 227): the Pi draws the rocks solid
    field_map("field_dense_map.png", True)
    cockpit.SOLID_SHIPS = True
    g, d = arena((-500, 0, -6500), (0, 0, 0), dense=True)
    carrying(g, d, None)
    frame(g, "field_dense_start.png")
    g, d = arena((0, 0, -duel.RING_Z), (0, 0, duel.RING_Z), dense=True)
    carrying(g, d, None)
    frame(g, "field_dense_ring_view.png")
    # build 231: just outside the sphere, looking back in, the count on screen
    g, d = arena((field.SPHERE_R * 0.6, 0, -field.SPHERE_R * 0.85), (0, 0, 0), dense=True)
    carrying(g, d, None)
    g.say("RETURN TO FIELD 7", 2.0)
    frame(g, "field_dense_edge.png")
    cockpit.SOLID_SHIPS = False


if __name__ == "__main__":
    main()
