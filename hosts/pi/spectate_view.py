"""The spectator's window (plans/SPECTATOR.md, build 179): FOLLOW, a camera behind and
above one player, drawn with the game's own 3D (cockpit._draw_world), on the Pi and PCs
only. `run.py --spectate` with `--duel` and/or `--bridge` opens it.

Keys (build 180):
- 1-8: FOLLOW that player in the main view; left / right: the previous or next player.
- R: record the match (again: stop and save it; replay.py, build 207).
- V: the follow views from the cockpit (1st person: the player's own view, their twin lasers
  meeting at the crosshair) or from behind (3rd person), build 206.
- O: OVERALL in the main view; M: OVERALL as the map, or 3D again.
- L: the layout: MAIN, STRIP (MAIN + the players down the side) or GRID.
- A: the director on or off (on at the start; 1-4, left / right and O turn it off).
- F11: full screen (on and off).
- Esc: in full screen, back to a window; in a window, Esc twice within ESC_AGAIN seconds to
  leave ("PRESS ESC AGAIN TO LEAVE"), so one stray press doesn't end the watch.

The game draws one view from its own ship. Here a Game of our own (the Scene) holds a copy
of every ship, pirate, missile and mark. Each frame its anchor is set to the camera and
everything is placed from the spectator's world coordinates (spectate.Spectator), then drawn.
Explosions and lasers are drawn here, in the world, since the game keeps those round its
own ship.

Build 180: OVERALL, the map, the scoreboard, the director and the layouts are in
spectate_panes.py (Orbit, Map, score_lines, Director) and View below.
"""
import math
import os
import random
import time

import pygame

import fill_pref
import replay
import results_pane
import spectate
import spectate_panes
from ctx_pygame import Ctx

duel = spectate.duel
netplay = spectate.netplay
game = spectate.game
cockpit = spectate.importlib.import_module(spectate.PKG + ".cockpit")
cockpit.SOLID_SHIPS = True  # (build 188: ships hide each other, Brian: "visible through each other")
cockpit.NAMES_THROUGH_ROCKS = True  # (the spectator shows names behind rocks: Brian, 2026-12-08)

FOLLOW_BACK = 900.0         # the follow camera: this far behind the ship
FOLLOW_UP = 40.0            # and this far above: nearly level (Brian), so a laser fired straight
                            # ahead looks it, not climbing to the horizon as from the game's
                            # higher chase view (cockpit.CHASE_UP)
# over the shoulder (build 253, Brian, 2026-12-09: "the chase camera look over shoulder with
# the target in full view if possible"): with someone ahead to fight, the camera sits behind
# the ship on the line from them, out to its right shoulder and up, looking at them, so the
# ship is low on the left and the target past it; with nobody, the plain chase view above
SHOULDER_SIDE = 260.0       # this far to the right of that line
SHOULDER_UP = 170.0         # and this far up
TARGET_CONE = 0.3           # a target: an enemy within this cosine of the nose (about 73 degrees)
TARGET_KEEP = 0.0           # kept while still ahead of the ship at all
TARGET_HOLD = 2.0           # and at least this long (no flicking between two ships)
TARGET_STICKY = 0.75        # after that, another must score this much better to take over
EASE = 6.0                  # the camera catches up at this rate (1/s): smooth at 15 poses a second
STARS_N = 1500              # distant stars all round (directions only): every view has a sky
                            # (build 189, Brian: "the star fields should cover the whole of their view")
STAR_FULL_H = 480           # a pane this many pixels high or more has every star and speck; a
                            # smaller one fewer, in proportion (Brian, 2026-12-09: small strip
                            # boxes were all stars)
STAR_FAR = 50000            # drawn as stardust this far off (only their direction matters)
DUST_N = 80                 # stardust round the camera, fixed in the world, so motion is seen
DUST_R = 1600.0
BEAM_LEN = 3000.0           # another player's laser, aimed at nobody: this far ahead
BEAM_OWN = 3000.0           # the followed player's beam, aimed at nobody: this far ahead
BOOM_SPREAD = 350.0         # an explosion's dots fly off at up to this a second (game.Boom)
BOOM_LIFE = 1.3             # and are gone after this (game.Boom.life)
FPS = 60                    # frames a second (a frame is ~3 ms: smooth on a 60 Hz screen)
ESC_AGAIN = 2.0             # a window: a second Esc within this many seconds leaves
VIEW = 240                  # the game's view is drawn for a screen this many pixels high
BG = (0, 0, 0)


def drawn(p):
    """Where player p is drawn: the smoothed copy, or the pose until there is one."""
    return (p.dpos, p.dm) if p.dpos is not None else (p.pos, p.m)


class Camera:
    """Where the view is from: a position and axes (side, roof, nose), eased."""

    def __init__(self):
        self.pos = None
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        self.target = None          # ("p", slot) or ("n", npc id): who the shoulder view frames
        self.target_t = 0.0         # seconds it has been the target

    def follow(self, p, dt, spec=None):
        """Behind player p, from the drawn copy (spectate._smooth), so it moves as smoothly
        as the ship: over its shoulder at its target (pick_target) if it has one, else a
        little above (FOLLOW_BACK, FOLLOW_UP)."""
        pos, m = drawn(p)
        t = self.pick_target(spec, p, pos, m, dt) if spec is not None else None
        if t is not None:
            d = game._unit(t[0] - pos[0], t[1] - pos[1], t[2] - pos[2])     # ship -> target
            rx, ry, rz = m[3], m[4], m[5]                                   # the ship's roof
            sx, sy, sz = game._unit(ry * d[2] - rz * d[1], rz * d[0] - rx * d[2],
                                    rx * d[1] - ry * d[0])                  # side = roof x d
            ux, uy, uz = (d[1] * sz - d[2] * sy, d[2] * sx - d[0] * sz,
                          d[0] * sy - d[1] * sx)                            # up = d x side
            back = FOLLOW_BACK
            want = (pos[0] - d[0] * back + sx * SHOULDER_SIDE + ux * SHOULDER_UP,
                    pos[1] - d[1] * back + sy * SHOULDER_SIDE + uy * SHOULDER_UP,
                    pos[2] - d[2] * back + sz * SHOULDER_SIDE + uz * SHOULDER_UP)
            n = game._unit(t[0] - want[0], t[1] - want[1], t[2] - want[2])  # looking at it
            sx, sy, sz = game._unit(uy * n[2] - uz * n[1], uz * n[0] - ux * n[2],
                                    ux * n[1] - uy * n[0])
            wm = [sx, sy, sz, n[1] * sz - n[2] * sy, n[2] * sx - n[0] * sz,
                  n[0] * sy - n[1] * sx, n[0], n[1], n[2]]
            self.ease(want, wm, dt)
            return
        back, up = FOLLOW_BACK, FOLLOW_UP
        want = (pos[0] - m[6] * back + m[3] * up,
                pos[1] - m[7] * back + m[4] * up,
                pos[2] - m[8] * back + m[5] * up)
        self.ease(want, m, dt)

    def pick_target(self, spec, p, pos, m, dt):
        """Where p's target is, or None: the enemy (a player not on p's team, or a pirate)
        within a laser's reach and TARGET_CONE of its nose, nearest and most ahead first;
        one is kept TARGET_HOLD at least, then while still ahead and not beaten by
        TARGET_STICKY."""
        reach = game.LASER_RANGE
        teamed = duel.TEAMED[spec.mode]
        mine = spec.team_of(p.slot) if teamed and p.slot is not None else None
        best, best_key, best_pos, cur = None, None, None, None
        cands = []
        for q in spec.players_in():
            if q is p or not q.live() or q.dead or q.pos is None:
                continue
            if mine is not None and q.slot is not None and spec.team_of(q.slot) == mine:
                continue
            cands.append((("p", q.slot), drawn(q)[0]))
        for k, o in spec.npcs.items():
            cands.append((("n", k), o.pos))
        for key, tp in cands:
            dx, dy, dz = tp[0] - pos[0], tp[1] - pos[1], tp[2] - pos[2]
            dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            if dist < 1 or dist > reach:
                continue
            c = (dx * m[6] + dy * m[7] + dz * m[8]) / dist
            if key == self.target and c > TARGET_KEEP:
                cur = (dist * (2.0 - c), tp)
            if c < TARGET_CONE:
                continue
            score = dist * (2.0 - c)
            if best is None or score < best:
                best, best_key, best_pos = score, key, tp
        self.target_t += dt
        if cur is not None and (self.target_t < TARGET_HOLD or best is None
                                or best_key == self.target or best >= cur[0] * TARGET_STICKY):
            return cur[1]
        if best_key != self.target:
            self.target = best_key
            self.target_t = 0.0
        return best_pos

    def cockpit(self, p):
        """From player p's cockpit (1st person, build 206): their position and axes as drawn,
        not eased (it is their own view, as steady as the ship)."""
        pos, m = drawn(p)
        self.pos = tuple(pos)
        self.m = list(m)

    def ease(self, want, wm, dt):
        if self.pos is None or dt <= 0:
            self.pos = want
            self.m = list(wm)
            return
        k = 1.0 - math.exp(-EASE * dt)
        self.pos = tuple(a + (b - a) * k for a, b in zip(self.pos, want))
        for i in range(9):
            self.m[i] += (wm[i] - self.m[i]) * k
        game._ortho(self.m)

    def snap(self):
        self.pos = None


class Scene:
    """The things to draw, as game.Obj, kept in step with the spectator."""

    def __init__(self, spec, ships):
        self.spec = spec
        g = self.g = game.Game(ships)
        g.space = None
        g.warp = 0
        g.jumping = False
        g.beam = 0
        g.lock = None
        g.over = False
        g.view = 0
        g.booms = []
        g.objs = []
        self.ships = {}             # player id -> Obj
        self.npcs = {}              # npc id -> Obj
        self.shots = {}             # (slot, n) -> Obj
        self.marks = []             # [(kind, Obj)]
        self.marks_for = None       # (mode, station) they were made for
        self.rocks = []             # Capture Flag's rocks (build 224): [(field.Rock, Obj)]
        self.rocks_for = None       # (the field they were made for)
        rnd = self.rnd = random.Random(178)
        self.clouds = {}            # id(spectator's boom) -> (boom, dot velocities)
        self.dust = [[rnd.uniform(-DUST_R, DUST_R) for _ in range(3)] for _ in range(DUST_N)]
        self.stars = []             # unit directions, even over the sphere
        for _ in range(STARS_N):
            z = rnd.uniform(-1.0, 1.0)
            a = rnd.uniform(0.0, 2 * math.pi)
            r = math.sqrt(1.0 - z * z)
            self.stars.append((r * math.cos(a), r * math.sin(a), z))

    def _ship_bp(self, i=0):
        """A player's ship (duel.NET_SHIPS[i], build 240; the Cobra Mk III if unknown here)."""
        g = self.g
        bp = g.types.get(duel.ship_name(g, i))
        return bp or next(b for b in g.types.values() if b.energy and b.name != "MISSILE")

    def sync(self):
        """Make, keep or drop an Obj for everything the spectator has."""
        s, g = self.spec, self.g
        keep = set()
        for p in s.players_in():
            if not p.live() or p.dead:
                continue
            o = self.ships.get(p.id)
            si = s.ship_of(p)
            if o is None or getattr(o, "ship_i", 0) != si:
                o = self.ships[p.id] = game.Obj(self._ship_bp(si), "player", 0.0, 0.0, 0.0)
                o.ship_i = si
            o.rgb = s.rgb_of(p)
            carrying = s.mode == duel.CTF and p.slot in s.carrier
            o.label = p.name + " *FLAG*" if carrying else p.name
            o.world = drawn(p)
            keep.add(p.id)
        for k in [k for k in self.ships if k not in keep]:
            del self.ships[k]
        for k in [k for k in self.npcs if k not in s.npcs]:
            del self.npcs[k]
        for k, n in s.npcs.items():
            o = self.npcs.get(k)
            if o is None or o.npc_type != n.type:
                bp = g.types.get(n.name) or self._ship_bp()
                o = self.npcs[k] = game.Obj(bp, "npc", 0.0, 0.0, 0.0)
                o.npc_type = n.type
            o.world = (n.pos, n.m)
        for k in [k for k in self.shots if k not in s.shots]:
            del self.shots[k]
        for k, sh in s.shots.items():
            o = self.shots.get(k)
            if o is None and g.missile_bp is not None:
                o = self.shots[k] = game.Obj(g.missile_bp, "missile", 0.0, 0.0, 0.0)
                o.rgb = s.rgb_of(s.roster[sh.shooter]) if sh.shooter in s.roster else None
            if o is not None:
                o.world = (sh.pos, sh.m)
        self._sync_marks()

    def _sync_marks(self):
        s, g = self.spec, self.g
        want = (s.mode, s.station_i, s.flying)
        if want != self.marks_for:
            self.marks_for = want
            self.marks = []
            for kind, pos, rgb in (s.marks() if s.flying else ()):
                if kind == "ring":
                    bp = duel.ring_blueprint()
                elif kind == "convoy":
                    bp = duel.convoy_blueprint()
                elif duel.STATIONED[s.mode]:
                    bp = duel.station_blueprint(s.station_i)
                else:
                    bp = g.types.get("CORIOLIS") or g.types.get("DODO")
                if bp is None:
                    continue
                o = game.Obj(bp, "convoy" if kind == "convoy" else "mark", 0.0, 0.0, 0.0)
                self.marks.append((kind, o))
        fld = s.field if s.flying else []
        if fld is not self.rocks_for:       # the field's rocks, solid (cockpit.SOLID_SHIPS)
            self.rocks_for = fld
            self.rocks = []
            bps = spectate.field.blueprints()
            for rk in fld:
                o = game.Obj(bps[rk.shape], "mark", 0.0, 0.0, 0.0)
                o.rgb = duel.ROCK_RGB
                o.rock_r = rk.r
                o.rock_fill = rk.size != spectate.field.SMALL
                self.rocks.append((rk, o))
        for rk, o in self.rocks:            # turned by the match's time, as on the badges
            a = rk.axes_at(s.mtime)
            o.world = ((rk.x, rk.y, rk.z), [v / 16384.0 for v in a])
        for (kind, o), (_, pos, rgb) in zip(self.marks, s.marks() if s.flying else ()):
            o.rgb = rgb if kind == "ring" else None
            o.world = (pos, _IDENT)

    def objs(self):
        for _, o in self.marks:
            yield o
        for _, o in self.rocks:
            yield o
        yield from self.npcs.values()
        yield from self.ships.values()
        yield from self.shots.values()

    # ---- drawing ------------------------------------------------------------------------

    def draw(self, ctx, cam, hw, hh, cam_p=None, dust=True, first=False):
        """The view from cam into ctx, hw x hh (the game's pixels) round its middle; no
        stardust for OVERALL (far out, it only clutters). first: cam is cam_p's cockpit
        (1st person): its own ship isn't drawn, its lasers are the game's twin beams to the
        crosshair, and the crosshair is drawn."""
        g = self.g
        g.set_anchor(cam.pos[0], cam.pos[1], cam.pos[2], cam.m)
        own = self.ships.get(cam_p.id) if first and cam_p is not None else None
        objs = []
        for o in self.objs():
            if o is own:
                continue
            pos, m = o.world
            g.place(o, pos[0], pos[1], pos[2], m)
            objs.append(o)
        objs.sort(key=lambda o: -o.z)       # far ones first
        g.objs = objs
        g.field = [o for _, o in self.rocks]    # (cockpit._draw_field: rocks hide what's behind)
        ph = 2.0 * hh * getattr(ctx, "s", 1.0)  # (the pane's height in pixels)
        every = max(1, int(round(STAR_FULL_H / max(1.0, ph))))
        g.dust = ((self._dust(cam) if dust else []) + self._stars(cam, hw, hh))[::every]
        cockpit.VIEW_HW, cockpit.VIEW_HH = int(hw), int(hh)
        if first and cam_p is not None:     # their lasers as on their own screen
            g.beam = 1 if (cam_p.firing and cam_p.live() and not cam_p.dead) else 0
            g.laser_rgb = cockpit.laser_rgb(cam_p.laser)
        sink = cockpit.NAME_SINK = []       # (the names: placed after the pane's text)
        try:
            cockpit._draw_world(ctx, g)
        finally:
            cockpit.NAME_SINK = None
        names = getattr(self, "names", None)
        if names is not None:
            names.append((ctx, sink, hw, hh))
        else:                               # (drawn on its own: placed now)
            place_names(ctx, sink, hw, hh, [])
        g.beam = 0
        self._draw_beams(ctx, None if first else cam_p, skip=cam_p if first else None)
        if first:
            ctx.rgb(*cockpit.GREEN)         # the crosshair, as the game's (cockpit._hud)
            ctx.rectangle(6, -0.75, 8, 1.5).fill()
            ctx.rectangle(-14, -0.75, 8, 1.5).fill()
            ctx.rectangle(-0.75, 6, 1.5, 8).fill()
            ctx.rectangle(-0.75, -14, 1.5, 8).fill()
        me = self.ships.get(cam_p.id) if cam_p is not None and not first else None
        if me is not None:      # the followed ship again, filled: it hides the beams behind it
            cockpit.draw_ship(ctx, me, me.rgb, cockpit.WIRE_MIN, True)
        self._sync_booms()
        self._draw_booms(ctx)

    def _dust(self, cam):
        """The stardust in the camera's frame, each speck kept within DUST_R of it."""
        out = []
        cx, cy, cz = cam.pos
        a = self.g.anchor
        w = a.m
        span = 2 * DUST_R
        for p in self.dust:
            for i, c in enumerate((cx, cy, cz)):
                d = p[i] - c
                if d > DUST_R:
                    p[i] -= span
                elif d < -DUST_R:
                    p[i] += span
            x, y, z = p
            out.append([int(a.x + x * w[0] + y * w[3] + z * w[6]),
                        int(a.y + x * w[1] + y * w[4] + z * w[7]),
                        int(a.z + x * w[2] + y * w[5] + z * w[8])])
        return out

    def _stars(self, cam, hw, hh):
        """The distant stars in view, in the camera's frame (as stardust, far off): turning
        moves them, flying doesn't."""
        m = cam.m
        kx = (hw + 4) / cockpit.FOCAL
        ky = (hh + 4) / cockpit.FOCAL
        out = []
        f = STAR_FAR
        for dx, dy, dz in self.stars:
            z = dx * m[6] + dy * m[7] + dz * m[8]
            if z <= 0.05:
                continue
            x = dx * m[0] + dy * m[1] + dz * m[2]
            y = dx * m[3] + dy * m[4] + dz * m[5]
            if -kx * z < x < kx * z and -ky * z < y < ky * z:
                out.append([int(x * f), int(y * f), int(z * f)])
        return out

    def _cam_point(self, x, y, z):
        a = self.g.anchor
        w = a.m
        return (a.x + x * w[0] + y * w[3] + z * w[6], a.y + x * w[1] + y * w[4] + z * w[7],
                a.z + x * w[2] + y * w[5] + z * w[8])

    def _line(self, ctx, p, q):
        """A world line, clipped to in front of the camera."""
        near = cockpit.NEAR
        (x1, y1, z1), (x2, y2, z2) = self._cam_point(*p), self._cam_point(*q)
        if z1 < near and z2 < near:
            return
        if z1 < near or z2 < near:
            t = (near - z1) / (z2 - z1)
            xn, yn = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            if z1 < near:
                x1, y1, z1 = xn, yn, near
            else:
                x2, y2, z2 = xn, yn, near
        f = cockpit.FOCAL
        ctx.move_to(x1 * f / z1, -y1 * f / z1)
        ctx.line_to(x2 * f / z2, -y2 * f / z2)

    def _draw_beams(self, ctx, cam_p, skip=None):
        """Lasers. The followed player's (cam_p, seen from behind): one beam from the centre
        of the ship's front, the side its laser fires from (build 203, Brian; it was twin
        beams from the wings meeting ahead), in their laser's colour, to what they aim at
        or BEAM_OWN ahead (not the horizon: from behind, that looks like the beam climbs).
        Since build 243 the pose says through which view (netplay.VIEW_SHIFT): a rear or
        side laser goes that way, from that side of the ship. Anyone else's: one beam from
        the ship's gun (front) or its side, as the game draws an enemy's
        (cockpit._enemy_beam), to whoever it is aimed at (duel.BEAM_CONE), or BEAM_LEN on."""
        s = self.spec
        for p in s.players_in():
            if p is skip or not (p.firing and p.live() and not p.dead):
                continue            # (skip: the cockpit's own, drawn as the game's twin beams)
            pos, m = drawn(p)
            view = (p.flags >> netplay.VIEW_SHIFT) & 3
            v3 = netplay.view_dir(m, view)
            if view:                # a rear or side laser: from that side of the ship
                o = self.ships.get(p.id)
                r = o.bp.radius if o is not None else 0.0
                start = tuple(pos[i] + v3[i] * r for i in range(3))
                ctx.line_width = 2.5
                ctx.rgb(*(cockpit.laser_rgb(p.laser) or cockpit.ORANGE))
                ctx.begin_path()
                self._line(ctx, start, self._beam_end(p, pos, m, BEAM_LEN, v3))
                ctx.stroke()
                continue
            if p is cam_p:
                o = self.ships.get(p.id)
                front = o.bp.front if o is not None else 0.0
                start = tuple(pos[i] + m[6 + i] * front for i in range(3))
                ctx.line_width = 2.5
                ctx.rgb(*(cockpit.laser_rgb(p.laser) or cockpit.LASER_COLOURS.get(self.g.laser, cockpit.RED)))
                ctx.begin_path()
                self._line(ctx, start, self._beam_end(p, pos, m, BEAM_OWN))
                ctx.stroke()
                continue
            o = self.ships.get(p.id)
            bp = o.bp if o is not None else None
            v = bp.verts[bp.gun] if bp is not None and bp.gun < len(bp.verts) else (0, 0, 0)
            gun = tuple(pos[i] + v[0] * m[i] + v[1] * m[3 + i] + v[2] * m[6 + i] for i in range(3))
            ctx.line_width = 2.5
            ctx.rgb(*(cockpit.laser_rgb(p.laser) or cockpit.ORANGE))   # their chosen colour
            ctx.begin_path()
            self._line(ctx, gun, self._beam_end(p, pos, m))
            ctx.stroke()
        ctx.line_width = 1.5

    def _beam_end(self, p, pos, m, far=BEAM_LEN, way=None):
        """Where p's beam stops: the nearest ship it points at (within BEAM_LEN), or far on.
        way: the way it fires (netplay.view_dir), the nose if None."""
        if way is not None:
            m = (0, 0, 0, 0, 0, 0) + tuple(way)
        best, end = BEAM_LEN, None
        targets = [drawn(q)[0] for q in self.spec.players_in() if q is not p and q.live() and not q.dead]
        targets += [n.pos for n in self.spec.npcs.values()]
        for t in targets:
            d = math.dist(t, pos)
            if 1 < d < best and sum((t[i] - pos[i]) * m[6 + i] for i in range(3)) / d > duel.BEAM_CONE:
                best, end = d, t
        return end or tuple(pos[i] + m[6 + i] * far for i in range(3))

    def _sync_booms(self):
        """A cloud of dots for each new explosion, as game.Boom: each flies off at up to
        BOOM_SPREAD a second in a random direction, and they fade over BOOM_LIFE."""
        live = {}
        for b in self.spec.booms:
            c = self.clouds.get(id(b))
            if c is None or c[0] is not b:
                n = b[4] if len(b) > 4 else spectate.BOOM_SHIP
                r = self.rnd
                c = (b, [[r.uniform(-BOOM_SPREAD, BOOM_SPREAD) for _ in range(3)] for _ in range(n)])
            live[id(b)] = c
        self.clouds = live

    def _draw_booms(self, ctx):
        f = cockpit.FOCAL
        for b, parts in self.clouds.values():
            x, y, z, t = b[0], b[1], b[2], b[3]
            fade = 1.0 - t / BOOM_LIFE
            if fade <= 0:
                continue
            ctx.rgb(1, 0.5 + 0.5 * fade, 0.2 * fade)
            for vx, vy, vz in parts:
                cx, cy, cz = self._cam_point(x + vx * t, y + vy * t, z + vz * t)
                if cz > cockpit.NEAR:
                    ctx.rectangle(cx * f / cz - 1, -cy * f / cz - 1, 2.5, 2.5).fill()


_IDENT = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


try:                        # game pads, as the game uses them (pad_pi)
    from pygame._sdl2 import controller as sdl_controller
except Exception:
    sdl_controller = None
# a pad's buttons as the keys (plans/SPECTATOR.md: "keyboard or pad")
PAD_KEYS = {
    "dpleft": pygame.K_LEFT, "dpright": pygame.K_RIGHT,
    "leftshoulder": pygame.K_LEFT, "rightshoulder": pygame.K_RIGHT,
    "a": pygame.K_a,            # the director
    "b": pygame.K_o,            # OVERALL
    "x": pygame.K_m,            # the map
    "y": pygame.K_l,            # the layout
    "dpup": pygame.K_v,         # 1st / 3rd person (build 206)
    "dpdown": pygame.K_v,
    "start": pygame.K_F11,      # full screen
    "back": pygame.K_ESCAPE,    # Esc (twice in a window to leave)
    "guide": pygame.K_ESCAPE,
}
if sdl_controller is not None:
    _PAD_BUTTONS = {
        pygame.CONTROLLER_BUTTON_A: "a", pygame.CONTROLLER_BUTTON_B: "b",
        pygame.CONTROLLER_BUTTON_X: "x", pygame.CONTROLLER_BUTTON_Y: "y",
        pygame.CONTROLLER_BUTTON_BACK: "back", pygame.CONTROLLER_BUTTON_GUIDE: "guide",
        pygame.CONTROLLER_BUTTON_START: "start",
        pygame.CONTROLLER_BUTTON_LEFTSHOULDER: "leftshoulder",
        pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: "rightshoulder",
        pygame.CONTROLLER_BUTTON_DPAD_LEFT: "dpleft", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "dpright",
        pygame.CONTROLLER_BUTTON_DPAD_UP: "dpup", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "dpdown",
    }
else:
    _PAD_BUTTONS = {}


def pad_key(button):
    """The key a pad button (SDL's number) stands for, or None."""
    return PAD_KEYS.get(_PAD_BUTTONS.get(button))


LAYOUTS = ("MAIN", "STRIP", "GRID")  # L cycles: the main view alone; with each player down
                                    # the side and the scores; a FOLLOW pane each, map, scores
MAX_PANES = 8               # player panes in STRIP and GRID (build 206: up to 8 players)
STRIP_ASPECT = 4.0 / 3.0    # the strip's player views: 4:3, like an old TV (Brian, build 189),
                            # four down the right; the scores over the main view's right side
SCORE_W = 0.36              # (that share of the main view)
TEXT_MIN = 0.9              # small panes: text no smaller than at this scale (was 1.1: too
                            # big in small cells, Brian 2026-12-09)
LABEL_CHAR_W = 0.62         # a capital's width, times its size (fitting a cell's label)


DESTROYED_SHOW = 1.0        # seconds DESTROYED shows on a view (Brian, 2026-12-09)


def destroyed(p):
    """p has just been destroyed: DESTROYED shows for DESTROYED_SHOW seconds."""
    return p.dead and getattr(p, "dead_t", 0.0) < DESTROYED_SHOW


def corner(ctx, label, hw, hh, size, rgb, align=-1):
    """A cell's label in its top left (align 1: top right) corner, inside the cell: as small
    as it must be to fit its width, and kept off the edges (Brian, 2026-12-09: "the cell text
    is clipping the edge of the cells")."""
    k = getattr(ctx, "text_k", 1.0)
    room = 2 * hw - 10
    size = min(size, room / (max(1, len(label)) * LABEL_CHAR_W * k))
    eff = size * k                  # (its height in canvas units)
    y = -hh + eff * 0.6 + 3
    x = -hw + 5 if align < 0 else hw - 5
    cockpit.text(ctx, label, x, y, size, rgb, align)
HD_LINE_K = 0.3             # HD (build 192, Brian: "the server screens can use HD gfxs"): lines this
                            # many screen pixels per canvas point (1 px at 540p, 2 px at 1080p)


HD = False                  # run.py --hd turns it on (a flag in the shortcut, not a default)


PLAYER_ASPECT = 4.0 / 3.0   # a player's view is always 4:3 (Brian, 2026-12-08), boxed in its pane


def fit43(surf):
    """A player's view in surf: at least a 4:3 box (Brian, 2026-12-09: "always 4:3 box as a
    minimum, if the box is larger fill it"): a pane taller than 4:3 gets the 4:3 middle,
    bars above and below; a wider one is filled."""
    w, h = surf.get_size()
    if h < 2 or w < 2:
        return surf
    if h > w / PLAYER_ASPECT + 1:
        nh = int(w / PLAYER_ASPECT)
        return surf.subsurface(pygame.Rect(0, (h - nh) // 2, w, nh))
    return surf


def hd_ctx(surf, scale):
    """A Ctx for the views: in HD (HD) thin anti-aliased lines, smooth shapes, fine dots."""
    ctx = Ctx(surf, scale)
    if HD:
        ctx.hd = True
        ctx.line_k = max(1.0 / 1.5, scale * HD_LINE_K)
    return ctx
def draw_results_for(ctx, spec, lines, title, hw, hh, foot=None):
    """The results panel in the players' colours and numbers (kept on each line)."""
    by = {l.slot: l for l in lines}
    results_pane.draw_results(ctx, lines, title, hw, hh,
                              lambda s: getattr(by.get(s), "rgb", cockpit.WHITE),
                              lambda s: getattr(by.get(s), "number", s + 1), foot)


HINT = "1-8 FOLLOW  V 1ST / 3RD  O OVERALL  M MAP  L LAYOUT  A DIRECTOR  N NAMES  R RECORD"
EDGE = (60, 60, 70)
FEED_OUT_TOP = 52           # the output's feed: under the caption and its DIRECTOR line
FEED_OUT_SIZE, FEED_OUT_STEP = 8, 11
PLAYERS_GAP = 10            # between the names along the bottom (game pixels)
NAME_SIZE = 7               # players' names under their ships (build 258: was 10)
NAME_TRIES = (0, 9, -9, 18, -18, 27, -27)   # moved down / up this much to clear other text
_real_text = cockpit.text
_HUD = None                 # while a pane is drawn: [(ctx, x0, y0, x1, y1)] of its text


def _rec_text(ctx, s, x, y, size, rgb, align=0):
    """cockpit.text, also noting where the text went while a pane is drawn (build 258: the
    names are placed clear of it)."""
    _real_text(ctx, s, x, y, size, rgb, align)
    if _HUD is not None:
        wd = results_pane._width(ctx, s, size)
        x0 = x if align < 0 else (x - wd / 2.0 if align == 0 else x - wd)
        _HUD.append((ctx, x0, y - size * 0.6, x0 + wd, y + size * 0.6))


cockpit.text = _rec_text


def place_names(ctx, names, hw, hh, taken):
    """Players' names (label, x, y, rgb) small, under their ships, the nearest first (the
    list is far to near); each moved down or up (NAME_TRIES) to clear the pane's other text
    and the names placed before it; left out if nowhere is clear (Brian, build 258: "players
    names should be small and not clip over other text")."""
    boxes = [(a, b, c, d) for cx, a, b, c, d in taken if cx is ctx]
    for label, x, y, rgb in reversed(names):
        wd = results_pane._width(ctx, label, NAME_SIZE)
        x = min(max(x, -hw + wd / 2.0 + 2), hw - wd / 2.0 - 2)
        for dy in NAME_TRIES:
            yy = y + dy
            box = (x - wd / 2.0 - 1, yy - NAME_SIZE * 0.6, x + wd / 2.0 + 1, yy + NAME_SIZE * 0.6)
            if box[1] < -hh or box[3] > hh:
                continue
            if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3]
                       for b in boxes):
                _real_text(ctx, label, x, yy, NAME_SIZE, rgb, 0)
                boxes.append(box)
                break


def names_placed(draw):
    """A pane's drawing with its players' names placed last, clear of its text (build 258).
    Nested panes: only the outermost places them."""
    def wrapped(self, *a, **k):
        global _HUD
        if _HUD is not None:
            return draw(self, *a, **k)
        _HUD = []
        self.scene.names = []
        try:
            return draw(self, *a, **k)
        finally:
            taken, _HUD = _HUD, None
            for ctx, names, hw, hh in self.scene.names:
                place_names(ctx, names, hw, hh, taken)
            self.scene.names = []
    return wrapped


class View:
    """The window (build 180): a layout of panes. The main view is FOLLOW (a player) or
    OVERALL (the orbiting 3D camera, or the map with M); the director picks it until a key
    does. Layouts: MAIN (the main view, the players along the bottom, the feed), STRIP (the
    main view with each player's FOLLOW and the scores down the side) and GRID (a FOLLOW
    pane for each player, the map and the scores)."""

    def __init__(self, spec, ships, window, clock=time.monotonic, record=True):
        self.rec = None             # R records what the spectator hears (replay.Recorder)
        if record:
            self.rec = spec.link = replay.Recorder(spec.link)
        self.spec = spec
        self.clock = clock          # seconds, for the Esc-twice guard (tests pass their own)
        self.esc_at = None          # when Esc was last pressed in a window
        self.out_style = False      # the two-screen output's captions (desk.Desk sets it)
        self._clock_held = None     # the clock as the round ended (clock_text)
        self.scene = Scene(spec, ships)
        self.cam = Camera()         # the main view's FOLLOW camera
        self.cams = {}              # slot -> Camera, the small FOLLOW panes'
        self.orbit = spectate_panes.Orbit()
        self.map = spectate_panes.Map()
        self.director = spectate_panes.Director()
        self.window = window
        self.slot = 0               # who the main view follows (when it follows)
        self.main = spectate_panes.OVERALL  # OVERALL or "follow"
        self.use_map = False        # OVERALL as the map (M) instead of 3D
        self.layout = LAYOUTS[0]
        self.hints = True           # keys hints in the panes (off on the desk's output)
        self.full = False
        self.first = False          # V: the follow views from the cockpit (1st person, build 206)

    # ---- keys -------------------------------------------------------------------------

    def key(self, k):
        """A key (pygame's); False to leave. Esc in full screen clears self.full (run()
        then goes back to a window); in a window it leaves only when pressed again within
        ESC_AGAIN seconds. 1-4, left / right and O take the main view from the director."""
        if k == pygame.K_ESCAPE:
            if self.full:
                self.full = False
                self.esc_at = None
                return True
            now = self.clock()
            if self.esc_at is not None and now - self.esc_at <= ESC_AGAIN:
                return False
            self.esc_at = now
            return True
        self.esc_at = None          # any other key: start again
        if pygame.K_1 <= k <= pygame.K_8:   # a player's number (spectate.number), up to 8
            self.director.on = False
            self.pick(k - pygame.K_1 + (1 if self.spec.served else 0))
        elif k == pygame.K_r and self.rec is not None:
            self.rec.toggle()               # start, or stop and save
        elif k == pygame.K_v:
            self.first = not self.first     # 1st / 3rd person, every follow view
            self.cam.snap()
            for c in self.cams.values():
                c.snap()
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            self.director.on = False
            slots = sorted(self.spec.roster)
            if slots:
                i = slots.index(self.slot) if self.slot in slots else 0
                self.pick(slots[(i + (1 if k == pygame.K_RIGHT else -1)) % len(slots)])
        elif k == pygame.K_o:
            self.director.on = False
            self.main = spectate_panes.OVERALL
        elif k == pygame.K_m:
            self.use_map = not self.use_map
            if self.main != spectate_panes.OVERALL and not self.director.on:
                self.main = spectate_panes.OVERALL
        elif k == pygame.K_l:
            self.layout = LAYOUTS[(LAYOUTS.index(self.layout) + 1) % len(LAYOUTS)]
        elif k == pygame.K_a:
            self.director.on = not self.director.on
            self.director.held = spectate_panes.DIR_MIN     # free to cut at once
        elif k == pygame.K_n:
            self.set_names(not cockpit.SHOW_NAMES)
        elif k == pygame.K_t:
            fill_pref.toggle(cockpit)       # SHIP FILL: black / dim / off, kept
        return True

    def set_names(self, on):
        """N: players' names under their ships and on the map, on or off (Brian, 2026-12-08;
        a flag carrier's *FLAG* stays)."""
        cockpit.SHOW_NAMES = bool(on)

    def pick(self, slot):
        """FOLLOW slot in the main view."""
        if slot in self.spec.roster:
            if slot != self.slot or self.main != "follow":
                self.cam.snap()
            self.slot = slot
            self.main = "follow"

    def followed(self):
        """The player the main view follows: the one picked, or the first in the game;
        None while it shows OVERALL."""
        if self.main != "follow":
            return None
        r = self.spec.roster
        if self.slot not in r and r:
            self.slot = min(r)
            self.cam.snap()
        return r.get(self.slot)

    # ---- each frame -------------------------------------------------------------------

    def step(self, dt):
        s = self.spec
        if self.rec is not None:
            self.rec.tick(dt)
        s.step(dt)
        if not s.flying:
            self.main = spectate_panes.OVERALL
            self.cams = {}
            self.orbit.snap()
            self.map.box = None
            self.scene.sync()
            return
        if self.director.on:
            t = self.director.step(s, dt)
            if t == spectate_panes.OVERALL:
                self.main = spectate_panes.OVERALL
            elif t != self.slot or self.main != "follow":
                self.pick(t)
        else:
            self.director.step(s, dt)   # (it keeps count of kills meanwhile)
        p = self.followed()
        if p is not None and p.pos is not None:
            self.cam.cockpit(p) if self.first else self.cam.follow(p, dt, s)
        for q in s.players_in():        # the small panes' cameras, every player
            c = self.cams.setdefault(q.slot, Camera())
            if q.pos is not None:
                c.cockpit(q) if self.first else c.follow(q, dt, s)
        self.orbit.step(s, dt)
        self.map.step(s, dt)
        self.scene.sync()

    def esc_waiting(self):
        """True while a second Esc would leave."""
        return self.esc_at is not None and self.clock() - self.esc_at <= ESC_AGAIN

    # ---- drawing ------------------------------------------------------------------------

    def panes(self):
        """The layout's panes: [(kind, arg, pygame.Rect)], kind "main", "follow" (arg: the
        slot), "map" or "score"."""
        w, h = self.window.get_size()
        R = pygame.Rect
        if self.layout == "MAIN" or not self.spec.flying:
            return [("main", None, R(0, 0, w, h))]
        slots = sorted(self.spec.roster)[:MAX_PANES]
        if self.layout == "STRIP":
            ph = h // max(4, len(slots))        # four down the side; more, smaller
            pw = int(ph * STRIP_ASPECT)
            out = [("main", None, R(0, 0, w - pw, h))]
            for i, s in enumerate(slots):
                out.append(("follow", s, R(w - pw, i * ph, pw, ph)))
            return out
        # GRID: nine cells, 3 x 3 (Brian, 2026-12-09): the players in order, then the map
        # and OVERALL while there is room, SCORES always the last cell
        kinds = [("follow", sl) for sl in slots[:8]]
        for extra in (("map", None), (spectate_panes.OVERALL, None)):
            if len(kinds) < 8:
                kinds.append(extra)
        out = []
        for i, (kind, arg) in enumerate(kinds):
            c, r = i % 3, i // 3
            out.append((kind, arg, R(w * c // 3, h * r // 3, w * (c + 1) // 3 - w * c // 3,
                                     h * (r + 1) // 3 - h * r // 3)))
        out.append(("score", None, R(w * 2 // 3, h * 2 // 3, w - w * 2 // 3, h - h * 2 // 3)))
        return out

    def draw(self):
        self.window.fill(BG)
        for kind, arg, rect in self.panes():
            if rect.w < 8 or rect.h < 8:
                continue
            surf = self.window.subsurface(rect)
            self._draw_pane(surf, kind, arg)
        if self.layout != "MAIN" and self.spec.flying:
            for _, _, rect in self.panes():
                pygame.draw.rect(self.window, EDGE, rect, 1)
        self._draw_results()
        if self.esc_waiting():
            w, h = self.window.get_size()
            scale = h / float(VIEW)
            cockpit.text(hd_ctx(self.window, scale), "PRESS ESC AGAIN TO LEAVE", 0, 20, 14,
                         cockpit.YELLOW)
        self._draw_rec()

    def _draw_results(self, surf=None):
        """A round over: its results over the views till the next starts (the game's
        after the last round). Build 208. surf: where (the window if None; build 246: the
        output screen)."""
        s = self.spec
        if not (s.flying and s.result) or s.round_results is None:
            return
        surf = self.window if surf is None else surf
        w, h = surf.get_size()
        ctx = hd_ctx(surf, h / float(VIEW))
        hw, hh = w / 2.0 / (h / float(VIEW)), VIEW / 2.0
        if s.final_shown():         # the game's full results, FINAL_DELAY after the end
            ctx.rgba(0, 0, 0, 0.9).rectangle(-hw, -hh, 2 * hw, 2 * hh).fill()  # the whole window
            draw_results_for(ctx, s, s.game_results, results_pane.title_for(s, True),
                             hw * 0.94, hh * 0.96)
        else:                       # a round's end: kills and deaths only
            by = {l.slot: l for l in s.round_results}
            results_pane.draw_round(ctx, s.round_results, results_pane.title_for(s, False),
                                    hw * 0.7, hh, lambda k: getattr(by.get(k), "rgb", cockpit.WHITE),
                                    lambda k: getattr(by.get(k), "number", k + 1),
                                    s.game_so_far if s.rounds != 1 else None)

    def _draw_rec(self):
        """Top middle: REC and how long while recording; the file's name once saved."""
        r = self.rec
        if r is None:
            return
        w, h = self.window.get_size()
        ctx = hd_ctx(self.window, h / float(VIEW))
        top = -VIEW / 2.0 + 10
        if r.recording:
            t = int(r.elapsed())
            if int(r.t * 2) % 2 == 0:       # the dot blinks
                ctx.rgb(*cockpit.RED).arc(-34, top, 4, 0, 6.2832, 0).fill()
            cockpit.text(ctx, "REC %d:%02d" % (t // 60, t % 60), -26, top, 12, cockpit.RED, -1)
        elif r.saved is not None and r.t - r.saved[1] < replay.SAVED_FOR:
            cockpit.text(ctx, "SAVED " + os.path.basename(r.saved[0]), 0, top, 11, cockpit.GREEN)
        elif r.error is not None:
            cockpit.text(ctx, "CAN'T SAVE: " + r.error[:40], 0, top, 11, cockpit.RED)

    def finish(self):
        """The window is closing: a recording under way is saved."""
        if self.rec is not None and self.rec.recording:
            self.rec.stop()

    def _ctx(self, surf):
        w, h = surf.get_size()
        scale = h / float(VIEW)
        ctx = hd_ctx(surf, scale)
        ctx.text_k = max(1.0, TEXT_MIN / scale)     # small panes: readable text
        return ctx, w / 2.0 / scale, h / 2.0 / scale

    @names_placed
    def _draw_pane(self, surf, kind, arg):
        if kind == "follow":
            surf = fit43(surf)              # (a player's view: 4:3)
        ctx, hw, hh = self._ctx(surf)
        s = self.spec
        if not s.flying:
            self._draw_waiting(ctx, hh)
            return
        if kind == "score":
            spectate_panes.draw_score(ctx, s, hw, hh, hint=HINT if hw > 120 and self.hints else None)
        elif kind == "map":
            self.map.draw(ctx, s, hw, hh)
            corner(ctx, "MAP", hw, hh, 9, cockpit.GREY, -1)
        elif kind == "follow":
            p = s.roster.get(arg)
            cam = self.cams.get(arg)
            if p is not None and cam is not None and cam.pos is not None:
                self.scene.draw(ctx, cam, hw, hh, p, first=self.first)
            if p is not None:
                self._draw_tag(ctx, p, hw, hh)
        elif kind == spectate_panes.OVERALL:    # (GRID's spare cells: build 246)
            self.draw_source(surf, ("overall", None), False)
        else:
            self._draw_main(ctx, hw, hh)
            if self.layout == "STRIP":      # the scores over the main view's right side
                w, h = surf.get_size()
                sw = int(w * SCORE_W)
                sub = surf.subsurface(pygame.Rect(w - sw, 0, sw, h))
                sctx, shw, shh = self._ctx(sub)
                spectate_panes.draw_score(sctx, s, shw, shh,
                                          hint=HINT if shw > 120 and self.hints else None)

    @names_placed
    def draw_source(self, surf, src, whole=False):
        """One source in surf (build 246, the director's desk): ("auto", None) the main
        view as the director (or a key) chose it, ("follow", slot), ("overall", None),
        ("map", None) or ("score", None). whole: surf is the whole screen, so the main
        view's captions, the players along the bottom and the feed go on it."""
        if src[0] == "follow":
            surf = fit43(surf)              # (a player's view: 4:3, Brian 2026-12-08)
        ctx, hw, hh = self._ctx(surf)
        s = self.spec
        kind, arg = src
        if not s.flying:
            return
        if kind == "score":
            spectate_panes.draw_score(ctx, s, hw, hh)
        elif kind == "map":
            self.map.draw(ctx, s, hw, hh)
            corner(ctx, "MAP", hw, hh, 9, cockpit.GREY, -1)
        elif kind == "overall":
            if self.orbit.pos is not None:
                self.orbit.hh = hh
                self.scene.draw(ctx, self.orbit, hw, hh, None, dust=False)
            if whole:
                self._draw_caption(ctx, None, hw, hh, "OVERALL")
            else:
                corner(ctx, "OVERALL", hw, hh, 9, cockpit.GREY, -1)
        elif kind == "follow":
            p = s.roster.get(arg)
            cam = self.cams.get(arg)
            if p is not None and cam is not None and cam.pos is not None:
                self.scene.draw(ctx, cam, hw, hh, p, first=self.first)
            if p is None:
                cockpit.text(ctx, "NO PLAYER", 0, 0, 12, cockpit.GREY)
            elif whole:
                self._draw_caption(ctx, p, hw, hh, director=False)
                if p.dead or not p.live():
                    self._draw_tag(ctx, p, hw, hh, line=False)
            else:
                self._draw_tag(ctx, p, hw, hh)
        else:                               # "auto": the main view
            p = self.followed()
            if p is not None and self.cam.pos is not None:
                self.scene.draw(ctx, self.cam, hw, hh, p, first=self.first)
            elif self.use_map and p is None:
                self.map.draw(ctx, s, hw, hh)
            elif p is None and self.orbit.pos is not None:
                self.orbit.hh = hh
                self.scene.draw(ctx, self.orbit, hw, hh, None, dust=False)
            if whole or (hw > 150 and ctx.text_k <= 1.0):     # (a big cell only)
                self._draw_caption(ctx, p, hw, hh)
            else:
                name = p.name if p is not None else ("MAP" if self.use_map else "OVERALL")
                corner(ctx, "AUTO: " + name, hw, hh, 9,
                             s.rgb_of(p) if p is not None else cockpit.GREY, -1)
        if whole and kind != "score":       # (SCORES lists them already: Brian, 2026-12-08)
            self._draw_players(ctx, hw, hh)
            self._draw_feed(ctx, hw, hh)

    @names_placed
    def _draw_main(self, ctx, hw, hh):
        s = self.spec
        p = self.followed()
        if p is not None and self.cam.pos is not None:
            self.scene.draw(ctx, self.cam, hw, hh, p, first=self.first)
            self._draw_caption(ctx, p, hw, hh)
        elif self.use_map:
            self.map.draw(ctx, s, hw, hh)
            self._draw_caption(ctx, None, hw, hh)
        elif self.orbit.pos is not None:
            self.orbit.hh = hh              # (fitted to this pane's height from the next step)
            self.scene.draw(ctx, self.orbit, hw, hh, None, dust=False)
            self._draw_caption(ctx, None, hw, hh)
        else:
            self._draw_caption(ctx, None, hw, hh)
        if self.layout == "MAIN":
            self._draw_players(ctx, hw, hh)
            self._draw_feed(ctx, hw, hh)

    def _draw_waiting(self, ctx, hh):
        s = self.spec
        text = cockpit.text
        text(ctx, "SPECTATOR", 0, -60, 20, cockpit.CYAN)
        line = s.ended or "WAITING FOR A GAME"
        text(ctx, line, 0, -30, 12, cockpit.WHITE)
        y = 0
        for _, name, mode, n, flying in s.games()[:6]:
            text(ctx, "%s: %s, %d %s%s" % (name, duel.MODE_NAMES[mode], n,
                                           "PLAYER" if n == 1 else "PLAYERS",
                                           " (FLYING)" if flying else ""), 0, y, 11, cockpit.GREY)
            y += 16
        text(ctx, HINT, 0, hh - 28, 9, cockpit.GREY)
        text(ctx, "F11 FULL SCREEN   ESC TWICE: leave", 0, hh - 14, 10, cockpit.GREY)

    def _draw_caption(self, ctx, p, hw, hh, title=None, director=True):
        """Top left: what the main view shows (and whether the director chose it)."""
        s = self.spec
        text = cockpit.text
        top = -hh + 12
        d = self.director
        if self.out_style:          # the two-screen output (Brian, 2026-12-09): no game type,
            label = (("COCKPIT: " if self.first else "FOLLOWING ") + p.name if p is not None
                     else title or ("OVERALL: MAP" if self.use_map else "OVERALL"))
            text(ctx, label, 0, top, 13, s.rgb_of(p) if p is not None else cockpit.WHITE)
            if d.on and director:   # (the follow text in the middle at the top)
                text(ctx, "DIRECTOR" + ((": " + d.why) if d.why else ""), 0, top + 16, 10,
                     cockpit.GREY)
            if p is not None and destroyed(p):
                text(ctx, "DESTROYED", 0, -20, 18, cockpit.RED)
            if s.result:
                text(ctx, "GAME OVER" if s.final else "ROUND OVER", 0, -hh + 50, 16, cockpit.YELLOW)
            return
        if p is not None:
            text(ctx, ("COCKPIT: " if self.first else "FOLLOWING ") + p.name, -hw + 8, top, 13,
                 s.rgb_of(p), -1)
        else:
            text(ctx, title or ("OVERALL: MAP" if self.use_map else "OVERALL"), -hw + 8, top, 13,
                 cockpit.WHITE, -1)
        mode = duel.MODE_NAMES[s.mode] if 0 <= s.mode < len(duel.MODE_NAMES) else "?"
        t = int(s.mtime)
        sub = "%s  %d:%02d" % (mode, t // 60, t % 60)
        if d.on and director:
            sub += "   DIRECTOR" + ((": " + d.why) if d.why else "")
        text(ctx, sub, -hw + 8, top + 16, 10, cockpit.GREY, -1)
        if p is not None and destroyed(p):
            text(ctx, "DESTROYED", 0, -20, 18, cockpit.RED)
        if s.result:
            text(ctx, "GAME OVER" if s.final else "ROUND OVER", 0, -hh + 50, 16, cockpit.YELLOW)

    def _draw_tag(self, ctx, p, hw, hh, line=True):
        """A small pane's caption: key, name, score, lives; DESTROYED or OUT (line False:
        only those)."""
        s = self.spec
        rgb = s.rgb_of(p)
        left = spectate_panes.lives_left(s, p)
        if line:
            text = "%d %s %d" % (s.number(p), p.name, s.kills_of(p))
            if left is not None:
                text += "  LIVES %d" % left
            corner(ctx, text, hw, hh, 10, rgb, -1)
        if p.dead and left == 0:
            cockpit.text(ctx, "OUT", 0, 0, 14, cockpit.RED)
        elif destroyed(p):
            cockpit.text(ctx, "DESTROYED", 0, 0, 14, cockpit.RED)
        elif not p.live():
            cockpit.text(ctx, "NO SIGNAL", 0, 0, 12, cockpit.GREY)
        if line and self.main == "follow" and p.slot == self.slot:
            corner(ctx, "MAIN", hw, hh, 9, cockpit.GREEN, 1)

    def _draw_players(self, ctx, hw, hh):
        """Along the bottom: each player's number key, name and score, the followed one lit.
        Build 256 (Brian: "the scores on the bottom overlap each other, 2 rows"): in cells by
        the text's own width; when one row can't hold them all, two rows, and smaller text if a
        row still won't fit. Build 260 (Brian: "the player scores visible during a round should
        vanish between rounds"): not while a round is over (its results are up)."""
        s = self.spec
        if getattr(s, "result", False):
            return
        ps = s.players_in()
        if not ps:
            return
        labels = ["%d %s %d" % (s.number(p), p.name, s.kills_of(p)) for p in ps]
        rows = 1
        need = max(results_pane._width(ctx, t, 11) for t in labels) + PLAYERS_GAP
        if need * max(4, len(ps)) > 2 * hw and len(ps) > 1:
            rows = 2
        per = (len(ps) + rows - 1) // rows
        cell = 2 * hw / max(4 if rows == 1 else 1, per)
        k = min(1.0, cell / need)
        for i, (p, label) in enumerate(zip(ps, labels)):
            r, c = i // per, i % per
            y = hh - 12 * k - (rows - 1 - r) * 14 * k
            on = self.main == "follow" and p.slot == self.slot
            rgb = s.rgb_of(p) if on or p.live() else cockpit.GREY
            if rows > 1:                # columns, each name from its left (Brian, build 258)
                cockpit.text(ctx, label, -hw + cell * c + PLAYERS_GAP / 2.0, y,
                             (11 if on else 10) * k, rgb, -1)
            else:
                cockpit.text(ctx, label, -hw + cell * (c + 0.5), y, (11 if on else 10) * k, rgb)

    def clock_text(self):
        """The round's clock: the time left if it has a limit (HOLD for the convoy and station),
        else the time so far; held where it was once the round is over (Brian, 2026-12-09:
        "should stop at the game end")."""
        s = self.spec
        if s.result:
            if self._clock_held is None:
                self._clock_held = self._clock_now()
            return self._clock_held
        self._clock_held = None
        return self._clock_now()

    def _clock_now(self):
        s = self.spec
        m = s.mode
        if duel.GUARDED[m]:
            t = max(0, int((s.time_limit or duel.CONVOY_TIME) - s.mtime))
            return "HOLD %d:%02d" % (t // 60, t % 60)
        if s.time_limit:
            t = max(0, int(s.time_limit - s.mtime + 0.999))
        else:
            t = int(s.mtime)
        return "%d:%02d" % (t // 60, t % 60)

    def _draw_feed(self, ctx, hw, hh):
        y = -hh + 12
        lines = self.spec.feed[-5:]
        size, step = 10, 14
        if self.out_style:          # (under the timer; no WATCHING ...: MODE line)
            y = -hh + FEED_OUT_TOP  # build 257 (Brian: the director's and the game's messages
            size, step = FEED_OUT_SIZE, FEED_OUT_STEP   # clipped each other): smaller, lower
            lines = [(l, t) for l, t in self.spec.feed if not l.startswith("WATCHING ")][-5:]
        for line, t in lines:
            rgb = cockpit.WHITE if t < 4 else cockpit.GREY
            fs = size
            if self.out_style:      # no wider than the right half: clear of the caption
                wd = results_pane._width(ctx, line, size)
                if wd > hw - 8:
                    fs = size * (hw - 8) / wd
            cockpit.text(ctx, line, hw - 8, y, fs, rgb, 1)
            y += step


def run(link, ace, full=False, frames=None, size=(960, 540)):
    """The spectator's window until Esc (or frames frames, for tests)."""
    window = open_window(full, size)
    view = View(spectate.Spectator(link), ace.SHIPS, window)
    view.full = full
    loop(view, link, full, frames, size)


def open_window(full, size):
    pygame.init()
    pygame.display.set_caption("Ace Commander: spectator")
    flags = pygame.FULLSCREEN if full else pygame.RESIZABLE
    return pygame.display.set_mode((0, 0) if full else size, flags)


def loop(view, link, full=False, frames=None, size=(960, 540)):
    """The window's loop for view (anything with key(k), step(dt), draw(), .full and
    .window): keys and pads in, step, draw, until it leaves (or frames frames). Build 246,
    for the director's desk (desk.py), if view has them: mouse(e) for the mouse,
    window_closed(e) (True: one of its own windows, carry on) and present() after draw()."""
    mouse = getattr(view, "mouse", None)
    closed = getattr(view, "window_closed", None)
    present = getattr(view, "present", None)
    clock = pygame.time.Clock()
    pads = {}
    if hasattr(view, "pads"):       # (photo mode flies with the sticks: build 276)
        view.pads = pads
    if sdl_controller is not None:
        try:
            sdl_controller.init()
        except Exception:
            pass
    n = 0
    running = True
    why = "frames done"
    while running:
        dt = clock.tick(FPS) / 1000.0
        for e in pygame.event.get():
            key = None
            if e.type == pygame.QUIT:
                running = False
                why = "the window was closed"
            elif e.type == pygame.KEYDOWN:
                key = e.key
                if mouse is not None:
                    view.mods = e.mod       # (Shift: straight to the output)
            elif e.type == pygame.WINDOWCLOSE and closed is not None:
                if not closed(e):           # the desk itself: leave
                    running = False
                    why = "the window was closed"
            elif mouse is not None and e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                                  pygame.MOUSEMOTION, pygame.MOUSEWHEEL):
                mouse(e)
            elif sdl_controller is not None and e.type == pygame.CONTROLLERDEVICEADDED:
                try:
                    if sdl_controller.is_controller(e.device_index):
                        pads[e.device_index] = sdl_controller.Controller(e.device_index)
                except Exception:
                    pass
            elif sdl_controller is not None and e.type == pygame.CONTROLLERBUTTONDOWN:
                key = getattr(view, "pad_key", pad_key)(e.button)
            if key is not None:
                if key == pygame.K_F11:
                    view.full = not view.full
                elif not view.key(key):
                    running = False
                    why = "key " + pygame.key.name(key)
                if view.full != full:       # F11, or Esc in full screen
                    full = view.full
                    view.window = pygame.display.set_mode((0, 0) if full else size,
                                                          pygame.FULLSCREEN if full else pygame.RESIZABLE)
            elif e.type == pygame.VIDEORESIZE and not full:
                view.window = pygame.display.get_surface()
        view.step(min(dt, 0.1))
        view.draw()
        if present is not None:
            present()               # (the output screen)
        pygame.display.flip()
        n += 1
        if frames is not None and n >= frames:
            running = False
    finish = getattr(view, "finish", None)
    if finish is not None:
        finish()                    # (a recording under way is saved)
    print("%s: ended (%s) after %d frames" % (getattr(view, "name", "spectator"), why, n), flush=True)
    close = getattr(link, "close", None)
    if close is not None:
        close()
    pygame.quit()
