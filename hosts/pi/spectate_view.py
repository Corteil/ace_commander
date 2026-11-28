"""The spectator's window (plans/SPECTATOR.md, build 179): FOLLOW, a camera behind and
above one player, drawn with the game's own 3D (cockpit._draw_world), on the Pi and PCs
only. `run.py --spectate` with `--duel` and/or `--bridge` opens it.

Keys:
- 1-4: follow that player.
- Left / right: the previous or next player.
- F11: full screen.
- Esc or F: leave.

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

import pygame

import spectate
from ctx_pygame import Ctx

duel = spectate.duel
game = spectate.game
cockpit = spectate.importlib.import_module(spectate.PKG + ".cockpit")

EASE = 6.0                  # the camera catches up at this rate (1/s): smooth at 15 poses a second
DUST_N = 80                 # stardust round the camera, fixed in the world, so motion is seen
DUST_R = 1600.0
BEAM_LEN = 2500.0           # a firing player's laser, drawn this far ahead of its nose
BEAM_WING = 60.0            # from this far out on each side
VIEW = 240                  # the game's view is drawn for a screen this many pixels high
BG = (0, 0, 0)


class Camera:
    """Where the view is from: a position and axes (side, roof, nose), eased."""

    def __init__(self):
        self.pos = None
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]

    def follow(self, p, dt):
        """Behind and above player p, as the game's chase view (cockpit.CHASE_BACK, _UP)."""
        m = p.m
        back, up = float(cockpit.CHASE_BACK), float(cockpit.CHASE_UP)
        want = (p.pos[0] - m[6] * back + m[3] * up,
                p.pos[1] - m[7] * back + m[4] * up,
                p.pos[2] - m[8] * back + m[5] * up)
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
        rnd = random.Random(178)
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
            o.world = (p.pos, p.m)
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

    def draw(self, ctx, cam, hw, hh):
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
        self._draw_beams(ctx)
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

    def _draw_beams(self, ctx):
        s = self.spec
        for p in s.players_in():
            if p.firing and p.live() and not p.dead:   # twin beams from the wings, meeting ahead
                m = p.m
                q = tuple(p.pos[i] + m[6 + i] * BEAM_LEN for i in range(3))
                ctx.rgb(*s.rgb_of(p))
                ctx.begin_path()
                for side in (-BEAM_WING, BEAM_WING):
                    self._line(ctx, tuple(p.pos[i] + m[i] * side for i in range(3)), q)
                ctx.stroke()

    def _draw_booms(self, ctx):
        f = cockpit.FOCAL
        for x, y, z, t in self.spec.booms:
            cx, cy, cz = self._cam_point(x, y, z)
            if cz < cockpit.NEAR:
                continue
            fade = 1.0 - t / spectate.BOOM_FOR
            r = (40.0 + 500.0 * t) * f / cz
            ctx.rgb(1, 0.5 + 0.5 * fade, 0.2 * fade)
            sx, sy = cx * f / cz, -cy * f / cz
            for k in range(12):
                a = k * math.pi / 6
                ctx.rectangle(sx + r * math.cos(a) - 1, sy + r * math.sin(a) - 1, 2.5, 2.5).fill()


_IDENT = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


class View:
    """The window: one big FOLLOW view, the player row and the feed."""

    def __init__(self, spec, ships, window):
        self.spec = spec
        self.scene = Scene(spec, ships)
        self.cam = Camera()
        self.window = window
        self.slot = 0               # who we follow
        self.full = False

    # ---- keys -------------------------------------------------------------------------

    def key(self, k):
        """A key (pygame's); False to leave."""
        if k in (pygame.K_ESCAPE, pygame.K_f):
            return False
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

    def draw(self):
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
        self.scene.draw(ctx, self.cam, hw, hh)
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
        text(ctx, "ESC: leave", 0, hh - 14, 10, cockpit.GREY)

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
    clock = pygame.time.Clock()
    n = 0
    running = True
    while running:
        dt = clock.tick(30) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_F11:
                    full = not full
                    view.window = pygame.display.set_mode((0, 0) if full else size,
                                                          pygame.FULLSCREEN if full else pygame.RESIZABLE)
                elif not view.key(e.key):
                    running = False
            elif e.type == pygame.VIDEORESIZE and not full:
                view.window = pygame.display.get_surface()
        view.step(min(dt, 0.1))
        view.draw()
        pygame.display.flip()
        n += 1
        if frames is not None and n >= frames:
            running = False
    close = getattr(link, "close", None)
    if close is not None:
        close()
    pygame.quit()
