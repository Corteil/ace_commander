"""The spectator's window (plans/SPECTATOR.md, build 179): FOLLOW, a camera behind and
above one player, drawn with the game's own 3D (cockpit._draw_world), on the Pi and PCs
only. `run.py --spectate` with `--duel` and/or `--bridge` opens it.

Keys:
- 1-4: follow that player.
- Left / right: the previous or next player.
- F11: full screen (on and off).
- Esc: in full screen, back to a window; in a window, Esc twice within ESC_AGAIN seconds to
  leave ("PRESS ESC AGAIN TO LEAVE"), so one stray press doesn't end the watch.

The game draws one view from its own ship. Here a Game of our own (the Scene) holds a copy
of every ship, pirate, missile and mark. Each frame its anchor is set to the camera and
everything is placed from the spectator's world coordinates (spectate.Spectator), then drawn.
Explosions and lasers are drawn here, in the world, since the game keeps those round its
own ship.

Coming (build 180 on): OVERALL (an orbiting 3D camera and a map), the scoreboard, the
layouts with several panes, then the director.
"""
import math
import os
import random
import time

import pygame

import spectate
from ctx_pygame import Ctx

duel = spectate.duel
game = spectate.game
cockpit = spectate.importlib.import_module(spectate.PKG + ".cockpit")

FOLLOW_BACK = 900.0         # the follow camera: this far behind the ship
FOLLOW_UP = 40.0            # and this far above: nearly level (Brian), so a laser fired straight
                            # ahead looks it, not climbing to the horizon as from the game's
                            # higher chase view (cockpit.CHASE_UP)
EASE = 6.0                  # the camera catches up at this rate (1/s): smooth at 15 poses a second
DUST_N = 80                 # stardust round the camera, fixed in the world, so motion is seen
DUST_R = 1600.0
BEAM_LEN = 3000.0           # another player's laser, aimed at nobody: this far ahead
BEAM_MEET = 700.0           # the followed player's twin beams meet this far ahead, and go on as one
BEAM_OWN = 3000.0           # the followed player's twin beams, aimed at nobody: meet this far ahead
BEAM_WING = 0.85            # their guns, this far out along each wing (of the ship's half span)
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

    def follow(self, p, dt):
        """Behind and a little above player p (FOLLOW_BACK, FOLLOW_UP), from the drawn
        copy (spectate._smooth), so it moves as smoothly as the ship."""
        pos, m = drawn(p)
        back, up = FOLLOW_BACK, FOLLOW_UP
        want = (pos[0] - m[6] * back + m[3] * up,
                pos[1] - m[7] * back + m[4] * up,
                pos[2] - m[8] * back + m[5] * up)
        self.ease(want, m, dt)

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
        rnd = self.rnd = random.Random(178)
        self.clouds = {}            # id(spectator's boom) -> (boom, dot velocities)
        self.dust = [[rnd.uniform(-DUST_R, DUST_R) for _ in range(3)] for _ in range(DUST_N)]

    def _ship_bp(self):
        g = self.g
        bp = g.types.get("COBRA MK III")    # practice flies a Cobra Mk III: so do they (duel)
        return bp or next(b for b in g.types.values() if b.energy and b.name != "MISSILE")

    def sync(self):
        """Make, keep or drop an Obj for everything the spectator has."""
        s, g = self.spec, self.g
        keep = set()
        for p in s.players_in():
            if not p.live() or p.dead:
                continue
            o = self.ships.get(p.id)
            if o is None:
                o = self.ships[p.id] = game.Obj(self._ship_bp(), "player", 0.0, 0.0, 0.0)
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
        for (kind, o), (_, pos, rgb) in zip(self.marks, s.marks() if s.flying else ()):
            o.rgb = rgb if kind == "ring" else None
            o.world = (pos, _IDENT)

    def objs(self):
        for _, o in self.marks:
            yield o
        yield from self.npcs.values()
        yield from self.ships.values()
        yield from self.shots.values()

    # ---- drawing ------------------------------------------------------------------------

    def draw(self, ctx, cam, hw, hh, cam_p=None):
        """The view from cam into ctx, hw x hh (the game's pixels) round its middle."""
        g = self.g
        g.set_anchor(cam.pos[0], cam.pos[1], cam.pos[2], cam.m)
        objs = []
        for o in self.objs():
            pos, m = o.world
            g.place(o, pos[0], pos[1], pos[2], m)
            objs.append(o)
        objs.sort(key=lambda o: -o.z)       # far ones first
        g.objs = objs
        g.dust = self._dust(cam)
        cockpit.VIEW_HW, cockpit.VIEW_HH = int(hw), int(hh)
        cockpit._draw_world(ctx, g)
        self._draw_beams(ctx, cam_p)
        me = self.ships.get(cam_p.id) if cam_p is not None else None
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

    def _draw_beams(self, ctx, cam_p):
        """Lasers as the game draws them. The followed player's (cam_p): twin beams from
        the guns on the wings, thin, in the laser's colour, as on their own screen
        (cockpit._draw_world, g.beam), meeting at what they aim at or BEAM_OWN ahead (not
        at the horizon: from behind, that looks like the beams climb). Anyone else's: one orange beam
        from the ship's gun, as the game draws an enemy's (cockpit._enemy_beam), to whoever
        it is aimed at (duel.BEAM_CONE), or BEAM_LEN ahead."""
        s = self.spec
        for p in s.players_in():
            if not (p.firing and p.live() and not p.dead):
                continue
            pos, m = drawn(p)
            if p is cam_p:      # twin beams from the wingtips meet BEAM_MEET ahead, then one beam on
                o = self.ships.get(p.id)
                wing = BEAM_WING * max((abs(v[0]) for v in o.bp.verts), default=100) if o else 60.0
                end = self._beam_end(p, pos, m, BEAM_OWN)
                d = math.dist(end, pos)
                meet = tuple(pos[i] + m[6 + i] * min(BEAM_MEET, d) for i in range(3))
                ctx.line_width = 1.5
                ctx.rgb(*(cockpit.laser_rgb(p.laser) or cockpit.LASER_COLOURS.get(self.g.laser, cockpit.RED)))
                ctx.begin_path()
                for side in (-wing, wing):
                    self._line(ctx, tuple(pos[i] + m[i] * side for i in range(3)), meet)
                if d > BEAM_MEET:
                    self._line(ctx, meet, end)
                ctx.stroke()
                ctx.line_width = 2.5        # the merged beam: the two together, so brighter
                ctx.begin_path()
                if d > BEAM_MEET:
                    self._line(ctx, meet, end)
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

    def _beam_end(self, p, pos, m, far=BEAM_LEN):
        """Where p's beam stops: the nearest ship its nose points at (within BEAM_LEN), or
        far ahead."""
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


class View:
    """The window: one big FOLLOW view, the player row and the feed."""

    def __init__(self, spec, ships, window, clock=time.monotonic):
        self.spec = spec
        self.clock = clock          # seconds, for the Esc-twice guard (tests pass their own)
        self.esc_at = None          # when Esc was last pressed in a window
        self.scene = Scene(spec, ships)
        self.cam = Camera()
        self.window = window
        self.slot = 0               # who we follow
        self.full = False

    # ---- keys -------------------------------------------------------------------------

    def key(self, k):
        """A key (pygame's); False to leave. Esc in full screen clears self.full (run()
        then goes back to a window); in a window it leaves only when pressed again within
        ESC_AGAIN seconds."""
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
        if pygame.K_1 <= k <= pygame.K_4:
            self.pick(k - pygame.K_1)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            slots = sorted(self.spec.roster)
            if slots:
                i = slots.index(self.slot) if self.slot in slots else 0
                self.pick(slots[(i + (1 if k == pygame.K_RIGHT else -1)) % len(slots)])
        return True

    def pick(self, slot):
        if slot in self.spec.roster and slot != self.slot:
            self.slot = slot
            self.cam.snap()

    def followed(self):
        """The player followed: the one picked, or the first in the game."""
        r = self.spec.roster
        if self.slot not in r and r:
            self.slot = min(r)
            self.cam.snap()
        return r.get(self.slot)

    # ---- each frame -------------------------------------------------------------------

    def step(self, dt):
        self.spec.step(dt)
        p = self.followed() if self.spec.flying else None
        if p is not None and p.pos is not None:
            self.cam.follow(p, dt)
        self.scene.sync()

    def esc_waiting(self):
        """True while a second Esc would leave."""
        return self.esc_at is not None and self.clock() - self.esc_at <= ESC_AGAIN

    def draw(self):
        self._draw_view()
        if self.esc_waiting():
            w, h = self.window.get_size()
            scale = h / float(VIEW)
            cockpit.text(Ctx(self.window, scale), "PRESS ESC AGAIN TO LEAVE", 0, 20, 14,
                         cockpit.YELLOW)

    def _draw_view(self):
        surf = self.window
        surf.fill(BG)
        w, h = surf.get_size()
        scale = h / float(VIEW)
        ctx = Ctx(surf, scale)
        hw, hh = w / 2.0 / scale, h / 2.0 / scale
        s = self.spec
        p = self.followed() if s.flying else None
        if p is None or self.cam.pos is None:
            self._draw_waiting(ctx, hh)
            return
        self.scene.draw(ctx, self.cam, hw, hh, p)
        self._draw_caption(ctx, p, hw, hh)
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
        text(ctx, "ESC TWICE: leave", 0, hh - 14, 10, cockpit.GREY)

    def _draw_caption(self, ctx, p, hw, hh):
        s = self.spec
        text = cockpit.text
        rgb = s.rgb_of(p)
        top = -hh + 12
        text(ctx, "FOLLOWING " + p.name, -hw + 8, top, 13, rgb, -1)
        mode = duel.MODE_NAMES[s.mode] if 0 <= s.mode < len(duel.MODE_NAMES) else "?"
        t = int(s.mtime)
        text(ctx, "%s  %d:%02d" % (mode, t // 60, t % 60), -hw + 8, top + 16, 10, cockpit.GREY, -1)
        if p.dead:
            text(ctx, "DESTROYED", 0, -20, 18, cockpit.RED)

    def _draw_players(self, ctx, hw, hh):
        """Along the bottom: each player's number key, name and score, the followed one lit."""
        s = self.spec
        ps = s.players_in()
        if not ps:
            return
        cell = 2 * hw / max(4, len(ps))
        x = -hw + cell / 2
        for p in ps:
            on = p.slot == self.slot
            label = "%d %s %d" % (p.slot + 1, p.name, s.kills_of(p))
            cockpit.text(ctx, label, x, hh - 12, 11 if on else 10,
                         s.rgb_of(p) if on or p.live() else cockpit.GREY)
            x += cell

    def _draw_feed(self, ctx, hw, hh):
        y = -hh + 12
        for line, t in self.spec.feed[-5:]:
            rgb = cockpit.WHITE if t < 4 else cockpit.GREY
            cockpit.text(ctx, line, hw - 8, y, 10, rgb, 1)
            y += 14


def run(link, ace, full=False, frames=None, size=(960, 540)):
    """The spectator's window until Esc (or frames frames, for tests)."""
    pygame.init()
    pygame.display.set_caption("Ace Commander: spectator")
    flags = pygame.FULLSCREEN if full else pygame.RESIZABLE
    window = pygame.display.set_mode((0, 0) if full else size, flags)
    spec = spectate.Spectator(link)
    view = View(spec, ace.SHIPS, window)
    view.full = full
    clock = pygame.time.Clock()
    n = 0
    running = True
    why = "frames done"
    while running:
        dt = clock.tick(FPS) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
                why = "the window was closed"
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_F11:
                    view.full = not view.full
                elif not view.key(e.key):
                    running = False
                    why = "key " + pygame.key.name(e.key)
                if view.full != full:       # F11, or Esc in full screen
                    full = view.full
                    view.window = pygame.display.set_mode((0, 0) if full else size,
                                                          pygame.FULLSCREEN if full else pygame.RESIZABLE)
            elif e.type == pygame.VIDEORESIZE and not full:
                view.window = pygame.display.get_surface()
        view.step(min(dt, 0.1))
        view.draw()
        pygame.display.flip()
        n += 1
        if frames is not None and n >= frames:
            running = False
    print("spectator: ended (%s) after %d frames" % (why, n), flush=True)
    close = getattr(link, "close", None)
    if close is not None:
        close()
    pygame.quit()
