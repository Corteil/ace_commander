"""The spectator's other panes (plans/SPECTATOR.md phase 1, build 180): OVERALL (an
orbiting 3D camera, or the map), the scoreboard and the director. Pi and PC only.

Nothing here draws the 3D world itself: spectate_view.Scene does, from whatever camera it
is given. These are the camera for OVERALL, the top-down map, the scoreboard's lines and
the director's choice of what the main view shows.
"""
import math

import spectate

duel = spectate.duel
game = spectate.game
cockpit = spectate.importlib.import_module(spectate.PKG + ".cockpit")

# OVERALL 3D: the camera orbits the players' middle, far enough out to keep them all in frame
ORBIT_SPIN = 0.12           # rad/s round the middle
ORBIT_UP = 0.45             # rad above level, looking down on the arena
ORBIT_MIN = 2500.0          # never closer than this
ORBIT_FIT = 1.35            # the spread fills this much less than the view's half height
ORBIT_EASE = 1.5            # 1/s: the middle and the distance follow slowly (no lurching)

# the map: top-down, x across, z up the screen
TRAIL_EVERY = 0.25          # a trail point this often
TRAIL_N = 16                # this many kept (4 s)
MAP_EASE = 1.0              # 1/s: the map's box follows the ships (grows at once)
MAP_MIN = 3000.0            # the box is never smaller than this across
ARROW = 7.0                 # a ship's arrow, game pixels

# the director (Brian, 2026-11-28: "automatic, with a key to turn it off")
DIR_MIN = 3.0               # a shot is held at least this long (no flicker)
DIR_MAX = 10.0              # and a player at most this long
KILL_HOLD = 3.0             # a kill: follow the victim this long
FIGHT_NEAR = 3000.0         # firing at someone this close: worth watching
ATTACK_HOLD = 3.0           # the convoy or station hurt within this: worth watching
REST_AFTER = 5.0            # a player shown DIR_MAX isn't picked again for this long
OVERALL = "overall"


def _drawn(p):
    return (p.dpos, p.dm) if p.dpos is not None else (p.pos, p.m)


def _live(spec):
    return [p for p in spec.players_in() if p.live() and not p.dead]


# ---- OVERALL 3D ---------------------------------------------------------------------------

class Orbit:
    """The OVERALL camera: round the middle of the players (or the arena's marks), looking
    at it from above, as far out as it takes to see them all."""

    def __init__(self):
        self.pos = None
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        self.angle = 0.0
        self.mid = None
        self.dist = ORBIT_MIN

    def points(self, spec):
        pts = [_drawn(p)[0] for p in _live(spec)]
        if not pts:                     # nobody in view: the arena's marks
            pts = [pos for _, pos, _ in spec.marks()]
        return pts

    hh = 110.0                  # the pane's half height (game pixels), set by the view

    def step(self, spec, dt):
        hh = self.hh
        pts = self.points(spec)
        if not pts:
            return
        n = float(len(pts))
        mid = tuple(sum(p[i] for p in pts) / n for i in range(3))
        spread = max(math.dist(mid, p) for p in pts)
        want = max(ORBIT_MIN, spread * cockpit.FOCAL * ORBIT_FIT / max(20.0, hh))
        if self.mid is None or dt <= 0:
            self.mid, self.dist = mid, want
        else:
            k = 1.0 - math.exp(-ORBIT_EASE * dt)
            self.mid = tuple(a + (b - a) * k for a, b in zip(self.mid, mid))
            if want > self.dist:        # zoom out at once to keep everyone in, in slowly
                self.dist = want
            else:
                self.dist += (want - self.dist) * k
        self.angle += ORBIT_SPIN * dt
        a, up, r = self.angle, ORBIT_UP, self.dist
        c = self.mid
        self.pos = (c[0] + math.sin(a) * r * math.cos(up), c[1] + r * math.sin(up),
                    c[2] - math.cos(a) * r * math.cos(up))
        game._look(self.m, *game._unit(c[0] - self.pos[0], c[1] - self.pos[1], c[2] - self.pos[2]))

    def snap(self):
        self.mid = None


# ---- the map --------------------------------------------------------------------------------

class Map:
    """Top-down: every ship an arrow in its colour with a short trail, the pirates grey,
    the rings, the convoy's route and the station, missiles as dots, kills flashing."""

    def __init__(self):
        self.trails = {}            # id -> [(x, z)]
        self.trail_t = 0.0
        self.box = None             # (middle x, middle z, half size), eased

    def step(self, spec, dt):
        self.trail_t -= dt
        if self.trail_t <= 0:
            self.trail_t = TRAIL_EVERY
            keep = set()
            for p in _live(spec):
                pos = _drawn(p)[0]
                t = self.trails.setdefault(p.id, [])
                t.append((pos[0], pos[2]))
                del t[:-TRAIL_N]
                keep.add(p.id)
            for k in [k for k in self.trails if k not in keep]:
                del self.trails[k]
        pts = self._points(spec)
        if not pts:
            return
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        z0, z1 = min(p[1] for p in pts), max(p[1] for p in pts)
        want = ((x0 + x1) / 2, (z0 + z1) / 2, max(MAP_MIN, x1 - x0, z1 - z0) / 2 * 1.15)
        if self.box is None or dt <= 0:
            self.box = want
        else:
            k = 1.0 - math.exp(-MAP_EASE * dt)
            cx, cz, h = (a + (b - a) * k for a, b in zip(self.box, want))
            self.box = (cx, cz, max(h, want[2]))     # never let a ship off the map

    def _points(self, spec):
        pts = [(_drawn(p)[0][0], _drawn(p)[0][2]) for p in _live(spec)]
        pts += [(n.pos[0], n.pos[2]) for n in spec.npcs.values()]
        for kind, pos, _ in spec.marks():
            pts.append((pos[0], pos[2]))
        if duel.GUARDED[spec.mode] and not duel.STATIONED[spec.mode]:
            pts += [(0.0, duel.CONVOY_Z0), (0.0, duel.CONVOY_END)]
        return pts

    def to_screen(self, x, z, hw, hh):
        """A world (x, z) on the map: game pixels round the pane's middle."""
        cx, cz, h = self.box or (0.0, 0.0, MAP_MIN / 2)
        k = min(hw - 10, hh - 10) / h
        return (x - cx) * k, -(z - cz) * k

    def draw(self, ctx, spec, hw, hh):
        if self.box is None:
            self.step(spec, 0.0)
        sp = lambda x, z: self.to_screen(x, z, hw, hh)
        k = min(hw - 10, hh - 10) / (self.box[2] if self.box else MAP_MIN / 2)
        ctx.line_width = 1.0
        if duel.GUARDED[spec.mode] and not duel.STATIONED[spec.mode]:   # the convoy's route
            ctx.rgb(*cockpit.GREY)
            ctx.begin_path()
            ctx.move_to(*sp(0.0, duel.CONVOY_Z0))
            ctx.line_to(*sp(0.0, duel.CONVOY_END))
            ctx.stroke()
        for rk in (spec.field if spec.flying else ()):     # Capture Flag's rocks (build 224)
            x, y = sp(rk.x, rk.z)
            ctx.rgb(*[c * 0.6 for c in duel.ROCK_RGB])
            ctx.begin_path()
            ctx.arc(x, y, max(1.5, rk.r * k), 0, 2 * math.pi)
            ctx.fill()
        for kind, pos, rgb in spec.marks():
            x, y = sp(pos[0], pos[2])
            if kind == "ring":
                ctx.rgb(*rgb)
                ctx.begin_path()
                ctx.arc(x, y, max(3.0, duel.RING_R * k), 0, 2 * math.pi)
                ctx.stroke()
            elif kind == "convoy":
                ctx.rgb(*duel.CONVOY_RGB)
                ctx.begin_path()
                ctx.move_to(x, y - 6)
                ctx.line_to(x + 6, y)
                ctx.line_to(x, y + 6)
                ctx.line_to(x - 6, y)
                ctx.close_path()
                ctx.fill()
            else:                       # a station
                ctx.rgb(*cockpit.WHITE)
                ctx.rectangle(x - 5, y - 5, 10, 10).fill()
        for pid, t in self.trails.items():      # trails, then the ships over them
            p = spec.players.get(pid)
            if p is None or len(t) < 2:
                continue
            ctx.rgb(*[c * 0.5 for c in spec.rgb_of(p)])
            ctx.begin_path()
            ctx.move_to(*sp(*t[0]))
            for q in t[1:]:
                ctx.line_to(*sp(*q))
            ctx.stroke()
        for n in spec.npcs.values():
            self._arrow(ctx, sp(n.pos[0], n.pos[2]), n.m, cockpit.GREY, ARROW * 0.7)
        for s in spec.shots.values():
            x, y = sp(s.pos[0], s.pos[2])
            ctx.rgb(*cockpit.LIGHT_PURPLE)
            ctx.rectangle(x - 1.5, y - 1.5, 3, 3).fill()
        for b in spec.booms:                    # a kill: a ring that grows and fades
            x, y = sp(b[0], b[2])
            f = b[3] / spectate.BOOM_FOR
            ctx.rgb(1, 0.6 * (1 - f) + 0.2, 0.1)
            ctx.begin_path()
            ctx.arc(x, y, 3 + 14 * f, 0, 2 * math.pi)
            ctx.stroke()
        for p in _live(spec):
            pos, m = _drawn(p)
            xy = sp(pos[0], pos[2])
            rgb = spec.rgb_of(p)
            self._arrow(ctx, xy, m, rgb, ARROW)
            carrying = spec.mode == duel.CTF and p.slot in spec.carrier
            cockpit.text(ctx, p.name + (" *FLAG*" if carrying else ""), xy[0], xy[1] + 11, 9, rgb)

    @staticmethod
    def _arrow(ctx, xy, m, rgb, size):
        """A triangle pointing the way the ship's nose points (seen from above)."""
        nx, nz = m[6], m[8]
        d = math.hypot(nx, nz)
        if d < 0.05:                    # nose straight up or down: a dot
            ctx.rgb(*rgb)
            ctx.rectangle(xy[0] - 2, xy[1] - 2, 4, 4).fill()
            return
        fx, fy = nx / d, -nz / d        # forward on the map
        sx, sy = -fy, fx
        x, y = xy
        ctx.rgb(*rgb)
        ctx.begin_path()
        ctx.move_to(x + fx * size, y + fy * size)
        ctx.line_to(x - fx * size * 0.6 + sx * size * 0.6, y - fy * size * 0.6 + sy * size * 0.6)
        ctx.line_to(x - fx * size * 0.6 - sx * size * 0.6, y - fy * size * 0.6 - sy * size * 0.6)
        ctx.close_path()
        ctx.fill()


# ---- the scoreboard -----------------------------------------------------------------------

def lives_left(spec, p):
    """How many more times p may be destroyed this match; None if unlimited."""
    if not spec.lives or p.slot is None or p.slot >= duel.MAX_SLOTS:
        return None
    return max(0, spec.lives - spec.lives_lost[p.slot])


def score_lines(spec):
    """The scoreboard as (text, rgb, size) lines: mode and match, time, each player (score,
    lives, matches won, flag, DESTROYED / OUT), team scores, the convoy or station."""
    m = spec.mode
    out = []
    mode = duel.MODE_NAMES[m] if 0 <= m < len(duel.MODE_NAMES) else "?"
    of = (" OF %d" % spec.rounds) if spec.rounds else ""
    word = "ROUND"                  # (every mode, build 190)
    out.append((mode, cockpit.WHITE, 13))
    out.append(("%s %d%s" % (word, spec.match + 1, of), cockpit.GREY, 10))
    if spec.time_limit and not duel.GUARDED[m]:
        left = max(0, int(spec.time_limit - spec.mtime))
        out.append(("TIME LEFT %d:%02d" % (left // 60, left % 60), cockpit.YELLOW, 11))
    elif duel.GUARDED[m]:
        left = max(0, int((spec.time_limit or duel.CONVOY_TIME) - spec.mtime))
        out.append(("HOLD %d:%02d" % (left // 60, left % 60), cockpit.YELLOW, 11))
    else:
        t = int(spec.mtime)
        out.append(("TIME %d:%02d" % (t // 60, t % 60), cockpit.GREY, 11))
    if duel.TEAMED[m] and m in (duel.TEAMS, duel.CTF):
        out.append(("%s %d - %d %s" % (duel.TEAM_NAMES[0], spec.team[0], spec.team[1],
                                       duel.TEAM_NAMES[1]), cockpit.WHITE, 12))
    by_slot = m in (duel.DUEL, duel.FFA)
    for p in spec.players_in():
        rgb = spec.rgb_of(p)
        line = "%s  %d" % (p.name[:10], spec.kills_of(p))
        left = lives_left(spec, p)
        if left is not None:
            line += "  " + ("OUT" if left == 0 else "LIVES %d" % left)
        if by_slot and p.slot is not None and p.slot < duel.MAX_SLOTS and spec.wins[p.slot]:
            line += "  ROUNDS %d" % spec.wins[p.slot]      # rounds won (build 215: was WON)
        if m == duel.CTF and p.slot in spec.carrier:
            line += "  *FLAG*"
        if p.dead or not p.live():
            line += "  DOWN" if p.dead else "  LOST"
            rgb = tuple(c * 0.6 for c in rgb)
        out.append((line, rgb, 11))
    if not by_slot and any(spec.wins[:2]):
        if duel.GUARDED[m] and not duel.TEAMED[m]:
            names = ("DEFENDERS", "PIRATES")
        else:
            names = (duel.team_label(m, 0), duel.team_label(m, 1))
        out.append(("ROUNDS WON: %s %d  %s %d" % (names[0], spec.wins[0], names[1], spec.wins[1]),
                    cockpit.GREY, 10))
    if duel.GUARDED[m]:
        thing = "STATION" if duel.STATIONED[m] else "CONVOY"
        out.append(("%s %d%%" % (thing, spec.hp * 100 // 255), duel.CONVOY_RGB, 11))
        if duel.STATIONED[m]:
            out.append(("SHIELD %d%%  DOCKED %d/%d" % (spec.shield * 100 // 255, spec.docked,
                                                       duel.DOCK_LIMIT),
                        cockpit.RED if spec.docked >= duel.DOCK_LIMIT else cockpit.CYAN, 10))
    if spec.result:
        out.append(("GAME OVER" if spec.final else "ROUND OVER", cockpit.YELLOW, 12))
    return out


def draw_score(ctx, spec, hw, hh, feed=True, hint=None):
    """The scoreboard in a pane hw x hh (game pixels round its middle), the feed under it."""
    y = -hh + 12
    for text, rgb, size in score_lines(spec):
        cockpit.text(ctx, text, -hw + 8, y, size, rgb, -1)
        y += size + 5
    if feed:
        y += 6
        for line, t in spec.feed[-6:]:
            if y > hh - 24:
                break
            cockpit.text(ctx, line, -hw + 8, y, 9, cockpit.WHITE if t < 4 else cockpit.GREY, -1)
            y += 13
    if hint:
        cockpit.text(ctx, hint, -hw + 8, hh - 10, 8, cockpit.GREY, -1)


# ---- the director -----------------------------------------------------------------------

class Director:
    """Picks what the main view shows (Brian: automatic, a key turns it off):
    - a kill: FOLLOW the victim for KILL_HOLD;
    - a flag carrier;
    - whoever is firing at someone near;
    - the convoy or station under attack: OVERALL;
    - otherwise OVERALL.
    A shot is held DIR_MIN at least, a player DIR_MAX at most (then OVERALL, and that
    player rests REST_AFTER)."""

    def __init__(self):
        self.on = True
        self.target = OVERALL       # OVERALL or a slot
        self.why = ""
        self.held = 0.0
        self.deaths = {}            # slot -> deaths seen (a kill: one more)
        self.kill = None            # (victim slot, seconds since)
        self.hp = None
        self.hurt_t = 99.0          # seconds since the convoy or station was last hurt
        self.rest = {}              # slot -> seconds it rests

    def step(self, spec, dt):
        self.held += dt
        for k in list(self.rest):
            self.rest[k] -= dt
            if self.rest[k] <= 0:
                del self.rest[k]
        for p in spec.players_in():     # kills, from the deaths counted (KILLED)
            was = self.deaths.get(p.slot, p.deaths)
            if p.deaths > was:
                self.kill = (p.slot, 0.0)
            self.deaths[p.slot] = p.deaths
        if self.kill is not None:
            self.kill = (self.kill[0], self.kill[1] + dt)
            if self.kill[1] > KILL_HOLD:
                self.kill = None
        hp = (spec.hp, spec.shield)
        if self.hp is not None and (hp[0] < self.hp[0] or hp[1] < self.hp[1]):
            self.hurt_t = 0.0
        else:
            self.hurt_t += dt
        self.hp = hp
        if not self.on:
            return self.target
        want, why = self.choose(spec)
        if want != self.target:
            urgent = self.kill is not None and want == self.kill[0]
            if urgent or self.held >= DIR_MIN:
                self._cut(want, why)
        elif want != OVERALL and self.held >= DIR_MAX:
            self.rest[want] = REST_AFTER
            self._cut(OVERALL, "ENOUGH OF " + spec._name(want))
        return self.target

    def _cut(self, target, why):
        self.target = target
        self.why = why
        self.held = 0.0

    def choose(self, spec):
        """(what to show, why) now, before holding rules."""
        if self.kill is not None and self.kill[0] in spec.roster:
            return self.kill[0], "KILL"
        if spec.mode == duel.CTF:
            for s in spec.carrier:
                if s in spec.roster and s not in self.rest:
                    return s, "FLAG"
        shooter = self.fighter(spec)
        if shooter is not None:
            return shooter, "FIGHT"
        if duel.GUARDED[spec.mode] and self.hurt_t < ATTACK_HOLD:
            return OVERALL, "UNDER ATTACK"
        return OVERALL, ""

    def fighter(self, spec):
        """A player firing at someone within FIGHT_NEAR (the nearest such fight)."""
        best, who = FIGHT_NEAR, None
        live = _live(spec)
        targets = [(_drawn(q)[0], q) for q in live] + [(n.pos, None) for n in spec.npcs.values()]
        for p in live:
            if not p.firing or p.slot in self.rest:
                continue
            pos, m = _drawn(p)
            for t, q in targets:
                if q is p:
                    continue
                d = math.dist(t, pos)
                if 1 < d < best and sum((t[i] - pos[i]) * m[6 + i] for i in range(3)) / d > 0.9:
                    best, who = d, p.slot
        return who
