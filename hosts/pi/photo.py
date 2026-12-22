"""Photo mode (build 275, Pi and PC only): set up a shot, then play it. `run.py --photo`.

Put ships, stations, rocks, a planet and a sun where you like, fire lasers and launch
missiles at any moment, then play it at full speed or slowed down, forwards or backwards, or
a frame at a time. F12 saves the picture with none of the writing on it. H shows the keys.

How it works: a shot (Shot) is a set-up, everything's place at frame 0, and a list of events
(who fires what at whom, on which frame). bake() works the events out into missiles' paths,
beams, explosions and when each thing is destroyed; after that where everything is at frame t
is looked up, never stepped. So it plays backwards as well as forwards, comes out the same
every time, and t can be between two frames (slow motion is smooth, not frames held).

Ships fly straight at their own speed. Moving or turning one at a later frame changes the
set-up so that it is there, then: what you see is what you moved.

It draws with the spectator's Scene (spectate_view.py), so with the game's own 3D.
"""
import json
import math
import os
import random
import time

import pygame

import spectate_view as sv
from ctx_pygame import Ctx

game = sv.game
duel = sv.duel
cockpit = sv.cockpit
field = sv.spectate.field

FPS = 60                    # frames a second of the shot
DT = 1.0 / FPS
END = 20 * FPS              # its last frame
RATES = (1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125)
RATE_NAMES = ("FULL SPEED", "1/2 SPEED", "1/4 SPEED", "1/8 SPEED", "1/16 SPEED", "1/32 SPEED")
BEAM_F = 18                 # a laser shows for this many frames
BEAM_KILL_F = 9             # and a deadly one destroys its target this far in
BEAM_LEN = 3000.0           # at nobody: this far ahead
REACH = 9000.0              # with no target set: whatever is nearest within this
CONE = 0.97                 # and this close to straight ahead (cosine)
MISSILE_SPEED = game.PMISSILE_SPEED
MISSILE_F = 6 * FPS         # a missile that hits nothing blows up after this long
BOOM_LIFE = 1.3             # seconds (game.Boom)
BOOM_SPREAD = 350.0
BOOM_BIG, BOOM_SMALL = 60, 16       # dots
TURN = 1.0                  # radians a second while a turning key is held
SPEEDS = (0, 2, 5, 10, 20, 30, 40)      # Elite speed units
SUB = 4                     # the 3D is worked out this much finer than the game's 240 lines
                            # (its corners are whole pixels, which would jump about in slow motion)
PHOTO_H = 2160              # a saved picture's height, at least
REPEAT_WAIT, REPEAT = 0.35, 0.07    # left / right held: frames keep stepping
ESC_AGAIN = 2.0
GLOBES = ("PLANET", "SUN")
FIXED = ("station", "mark", "convoy", "globe")      # nothing destroys these

HELP = (
    ("OBJECTS", (("N", "add one"), ("CLICK / TAB", "select"), ("DRAG", "move it"),
                 ("SHIFT + DRAG", "nearer / farther"), ("I K  J L  U O", "pitch, yaw, roll"),
                 ("[ ]", "its speed"), ("P", "its colour"), ("B", "copy it"),
                 ("DELETE", "remove it"), ("CTRL + Z", "undo"))),
    ("ACTION", (("T, THEN CLICK", "its target"), ("Y", "turn to face the target"),
                ("F", "fire its laser"), ("SHIFT + F", "a laser that destroys"),
                ("M", "launch a missile"), ("SHIFT + M", "one that only hits"),
                ("X", "blow it up"), ("BACKSPACE", "take back the last shot"))),
    ("PLAY", (("SPACE", "play / pause"), ("SHIFT + SPACE", "play backwards"),
              ("LEFT / RIGHT", "a frame back / on"), ("+ SHIFT", "ten frames"),
              ("- / =", "slower / faster"), ("HOME / END", "start / last shot"),
              ("CLICK THE BAR", "go to that moment"))),
    ("CAMERA", (("RIGHT DRAG", "round the selected one"), ("WHEEL", "nearer / farther"),
                ("W A S D  R V", "fly"), ("Q E", "roll"), ("G", "look at it"),
                ("C", "from behind it"), ("F12", "save the picture"),
                ("CTRL + N", "new shot"), ("ESC TWICE", "leave (it is kept)"))),
)


def spin(m, i, j, a):
    """Turn axes m (rows side, roof, nose) by a in the plane of rows i and j."""
    c, s = math.cos(a), math.sin(a)
    for k in (0, 1, 2):
        p, q = m[3 * i + k], m[3 * j + k]
        m[3 * i + k] = p * c + q * s
        m[3 * j + k] = q * c - p * s


def lerp(p, q, k):
    return tuple(a + (b - a) * k for a, b in zip(p, q))


class Item:
    """One thing in the shot, as it is at frame 0."""

    KEYS = ("id", "type", "pos", "m", "speed", "paint", "target")

    def __init__(self, id, type, pos, m, speed=0, paint=None, target=None):
        self.id = int(id)
        self.type = str(type)
        self.pos = [float(v) for v in pos]
        self.m = [float(v) for v in m]
        self.speed = float(speed)
        self.paint = paint
        self.target = target
        if len(self.pos) != 3 or len(self.m) != 9 or not all(map(math.isfinite, self.pos + self.m)):
            raise ValueError("not a place")

    def at(self, t):
        """Where it is at frame t."""
        d = self.speed * game.SPEED_K * t * DT
        return tuple(self.pos[i] + self.m[6 + i] * d for i in (0, 1, 2))

    def put(self, t, pos):
        """Have it at pos at frame t."""
        d = self.speed * game.SPEED_K * t * DT
        self.pos = [pos[i] - self.m[6 + i] * d for i in (0, 1, 2)]


class Types:
    """What can be put in a shot: name -> (blueprint, kind, the name shown)."""

    def __init__(self, g):
        self.all = {}
        kinds = {"MISSILE": "missile", "CANISTER": "can", "CORIOLIS": "station", "DODO": "station",
                 "ASTEROID": "rock", "BOULDER": "rock", "SPLINTER": "rock"}
        order = {"ship": 0, "station": 1, "can": 2, "missile": 2, "rock": 3}
        for bp in sorted(g.types.values(), key=lambda b: (order[kinds.get(b.name, "ship")], b.title)):
            self.all[bp.name] = (bp, kinds.get(bp.name, "ship"), bp.title)
        self.all["CONVOY"] = (duel.convoy_blueprint(), "convoy", duel.convoy_blueprint().title)
        self.all["RING"] = (duel.ring_blueprint(), "mark", "RING")
        for i, bp in enumerate(field.blueprints()):
            self.all["ROCK %d" % (i + 1)] = (bp, "rock", "FIELD ROCK %d" % (i + 1))
        for n in GLOBES:
            self.all[n] = (None, "globe", n)
        self.names = list(self.all)

    def bp(self, item):
        return self.all[item.type][0]

    def kind(self, item):
        return self.all[item.type][1]

    def title(self, item):
        return self.all[item.type][2]

    def radius(self, item):
        if item.type == "PLANET":
            return 15000.0
        if item.type == "SUN":
            return 20000.0
        return self.bp(item).size


class Shot:
    """The set-up, the events, and what they come to (bake)."""

    def __init__(self, types):
        self.types = types
        self.items = []
        self.events = []        # [frame, "laser" / "missile" / "boom", who, at whom or None, deadly]
        self.next_id = 1
        self.baked = False

    # ---- the set-up -----------------------------------------------------------------------
    def add(self, type, pos, m, **kw):
        it = Item(self.next_id, type, pos, m, **kw)
        self.next_id += 1
        self.items.append(it)
        self.baked = False
        return it

    def get(self, id):
        for it in self.items:
            if it.id == id:
                return it
        return None

    def remove(self, it):
        self.items.remove(it)
        self.events = [e for e in self.events if e[2] != it.id]
        for e in self.events:
            if e[3] == it.id:
                e[3] = None
        for o in self.items:
            if o.target == it.id:
                o.target = None
        self.baked = False

    def fire(self, f, what, it, deadly):
        self.events.append([int(f), what, it.id, it.target, bool(deadly)])
        self.events.sort(key=lambda e: e[0])    # (kept in the order fired on the same frame)
        self.baked = False

    def data(self):
        return {"v": 1, "items": [{k: getattr(i, k) for k in Item.KEYS} for i in self.items],
                "events": [list(e) for e in self.events]}

    def load(self, d):
        """Take a set-up from data(); anything this device can't draw is left out."""
        items = [Item(**{k: i[k] for k in Item.KEYS}) for i in d["items"]]
        items = [i for i in items if i.type in self.types.all]
        ids = set(i.id for i in items)
        events = []
        for f, what, who, at, deadly in d["events"]:
            if what in ("laser", "missile", "boom") and who in ids and 0 <= int(f) <= END:
                events.append([int(f), what, who, at if at in ids else None, bool(deadly)])
        for i in items:
            if i.target not in ids:
                i.target = None
        self.items, self.events = items, sorted(events, key=lambda e: e[0])
        self.next_id = max(ids or [0]) + 1
        self.baked = False

    # ---- working it out -------------------------------------------------------------------
    def bake(self):
        """Run the events from frame 0 to END."""
        if self.baked:
            return
        self.baked = True
        self.dead = {}          # id -> the frame it is destroyed on
        self.missiles = []      # [first frame, [(pos, m) a frame]]: gone after the last
        self.beams = []         # [first frame, who, at whom or None]
        self.flashes = []       # [first frame, last, id]: drawn red, hit
        self.booms = []         # [frame, pos, [(vx, vy, vz)]]
        kills = []              # [(frame, id)] to come
        flying = []             # [its entry in missiles, at whom, deadly]
        queue = list(self.events)
        f = 0
        while f <= END:
            for k in [k for k in kills if k[0] == f]:
                kills.remove(k)
                self._kill(self.get(k[1]), f)
            while queue and queue[0][0] <= f:
                _, what, who, at, deadly = queue.pop(0)
                it = self.get(who)
                if it is None or who in self.dead:
                    continue
                to = self.get(at) if at is not None else self._ahead(it, f)
                if to is not None and to.id in self.dead:
                    to = None
                if what == "boom":
                    self._kill(it, f)
                elif what == "laser":
                    self.beams.append([f, it.id, to.id if to is not None else None])
                    if to is not None:
                        self.flashes.append((f, f + BEAM_F, to.id))
                        if deadly:
                            kills.append((f + BEAM_KILL_F, to.id))
                else:
                    p = it.at(f)
                    bp = self.types.bp(it)
                    out = (bp.front if bp is not None else 0.0) + 20.0
                    path = [(tuple(p[i] + it.m[6 + i] * out for i in (0, 1, 2)), list(it.m))]
                    self.missiles.append([f, path])
                    flying.append([self.missiles[-1], to, deadly])
            for mis in list(flying):
                if mis[0][0] < f and self._fly(mis, f):
                    flying.remove(mis)
            if flying or kills:
                f += 1
            elif queue:
                f = max(f + 1, queue[0][0])
            else:
                break

    def _ahead(self, it, f):
        """What it is pointing at, with no target set: the nearest within CONE."""
        p = it.at(f)
        best, found = REACH, None
        for o in self.items:
            if o is it or o.id in self.dead or self.types.kind(o) == "globe":
                continue
            q = o.at(f)
            d = math.dist(p, q)
            if 1 < d < best and sum((q[i] - p[i]) * it.m[6 + i] for i in (0, 1, 2)) / d > CONE:
                best, found = d, o
        return found

    def _fly(self, mis, f):
        """One frame of a missile's flight. True when it is over."""
        (f0, path), to, deadly = mis
        pos, m = path[-1]
        m = list(m)
        step = MISSILE_SPEED * DT
        age = (f - f0) * DT
        if to is not None and to.id not in self.dead:
            q = to.at(f)
            d = math.dist(pos, q)
            near = self.types.radius(to) * (1.0 if self.types.kind(to) == "globe" else 0.5)
            if d <= near + step:
                self._boom(f, pos, BOOM_SMALL)
                if deadly and self.types.kind(to) not in FIXED:
                    self._kill(to, f)
                else:
                    self.flashes.append((f, f + BEAM_F, to.id))
                return True
            # turning harder the longer it flies, so it can't circle its target for ever
            game._turn(m, (q[0] - pos[0]) / d, (q[1] - pos[1]) / d, (q[2] - pos[2]) / d,
                       (1.0 + 3.0 * age) * DT)
        if f - f0 >= MISSILE_F:
            self._boom(f, pos, BOOM_SMALL)
            return True
        path.append((tuple(pos[i] + m[6 + i] * step for i in (0, 1, 2)), m))
        return False

    def _kill(self, it, f):
        if it is None or it.id in self.dead or self.types.kind(it) in FIXED:
            return
        self.dead[it.id] = f
        self._boom(f, it.at(f), BOOM_BIG)

    def _boom(self, f, pos, n):
        r = random.Random(f * 1000 + len(self.booms))       # the same every time
        parts = []
        for _ in range(n):
            v = [r.gauss(0, 1) for _ in range(3)]
            k = BOOM_SPREAD * r.random() ** 0.5 / (math.hypot(*v) or 1.0)
            parts.append(tuple(k * c for c in v))
        self.booms.append((f, pos, parts))

    def alive(self, it, t):
        return t < self.dead.get(it.id, END + 1)

    def hit(self, it, t):
        return any(a <= t < b and i == it.id for a, b, i in self.flashes)

    def last(self):
        """The frame the last event is over by (END: none; something may be flying)."""
        self.bake()
        if not self.events:
            return END
        ends = [e[0] + BEAM_F for e in self.events]
        ends += [f0 + len(path) for f0, path in self.missiles]
        ends += [f + int(BOOM_LIFE * FPS) for f, _, _ in self.booms]
        return min(END, max(ends))


class PhotoScene(sv.Scene):
    """The spectator's scene, filled from a Shot at frame t instead of from a match."""

    def __init__(self, ships):
        sv.Scene.__init__(self, None, ships)
        self.types = Types(self.g)
        self.shot = Shot(self.types)
        self.t = 0.0
        self.cache = {}         # item id -> (type, Obj)
        self.flying = []        # Objs for the missiles in flight

    def objs(self):
        shot, t = self.shot, self.t
        shot.bake()
        out = []
        self.globes = [(i.at(t), self.types.radius(i)) for i in shot.items if self.types.kind(i) == "globe"]
        for it in shot.items:
            kind = self.types.kind(it)
            if kind == "globe" or not shot.alive(it, t):
                continue
            c = self.cache.get(it.id)
            if c is None or c[0] != it.type:
                bp = self.types.bp(it)
                o = game.Obj(bp, kind, 0.0, 0.0, 0.0)
                if kind == "rock":
                    o.rock_r = bp.isize     # close to, cut at the near plane, not dropped
                c = self.cache[it.id] = (it.type, o)
            o = c[1]
            o.item = it
            o.rgb = cockpit.ship_rgb(it.paint) if it.paint is not None else None
            o.hit = 1.0 if shot.hit(it, t) else 0.0
            o.world = (it.at(t), it.m)
            out.append(o)
        n = 0
        for f0, path in shot.missiles:
            k = t - f0
            if self.g.missile_bp is None or k < 0 or k >= len(path):
                continue
            i = int(k)
            (p, m), (q, _) = path[i], path[min(i + 1, len(path) - 1)]
            if n == len(self.flying):
                self.flying.append(game.Obj(self.g.missile_bp, "pmissile", 0.0, 0.0, 0.0))
            o = self.flying[n]
            n += 1
            o.item = None
            o.world = (lerp(p, q, k - i), m)
            out.append(o)
        return [o for o in out if not self._behind(o.world[0])]

    def _stars(self, cam, hw, hh):
        """The distant stars, but not in front of the planet or the sun."""
        discs = []
        for g, r in self.globes:
            x, y, z = to_cam(cam, g)
            d = math.hypot(x, y, z)
            if d > r:
                discs.append((x / d, y / d, z / d, math.sqrt(1.0 - (r / d) ** 2)))
        out = sv.Scene._stars(self, cam, hw, hh)
        for a, b, c, k in discs:
            out = [p for p in out if p[0] * a + p[1] * b + p[2] * c < k * math.hypot(*p)]
        return out

    def _behind(self, p):
        """The planet or sun is between the camera and p (they are drawn before everything)."""
        c = self.cam.pos
        d = math.dist(c, p)
        for g, r in self.globes:
            if d < 1 or math.dist(c, g) <= r:
                continue
            k = sum((g[i] - c[i]) * (p[i] - c[i]) for i in (0, 1, 2)) / d
            if 0 < k < d and math.dist(c, g) ** 2 - k * k < r * r:
                return True
        return False

    def _globes(self, cam):
        """The planet and sun as the game's Space, in the camera's frame (None: neither)."""
        found = {i.type: i for i in self.shot.items if i.type in GLOBES}
        if not found:
            return None
        sp = game.Space(None, 1.0, None)
        sp.pz = sp.sz = -1e9        # one that isn't there: far behind
        sp.sr = 1.0
        for name, it in found.items():
            x, y, z = to_cam(cam, it.at(self.t))
            if name == "PLANET":
                sp.px, sp.py, sp.pz, sp.pr = x, y, z, self.types.radius(it)
                sp.planet = it.paint or 0
            else:
                sp.sx, sp.sy, sp.sz, sp.sr = x, y, z, self.types.radius(it)
                sp.sun = 2 if it.paint is None else it.paint
        return sp

    def render(self, surf, cam, t):
        """The shot at frame t from cam, filling surf."""
        self.t, self.cam = t, cam
        w, h = surf.get_size()
        s = h / 240.0
        ctx = Ctx(surf, s / SUB)
        ctx.hd = True
        ctx.line_k = max(1.0 / 1.5, s * sv.HD_LINE_K)
        old = (cockpit.FOCAL, cockpit.IFOCAL, cockpit.VIEW_HW, cockpit.VIEW_HH)
        cockpit.FOCAL, cockpit.IFOCAL = old[0] * SUB, old[1] * SUB
        self.g.space = self._globes(cam)
        try:
            self.draw(ctx, cam, int(math.ceil(w / s / 2 * SUB)), 120 * SUB)
        finally:
            cockpit.FOCAL, cockpit.IFOCAL, cockpit.VIEW_HW, cockpit.VIEW_HH = old

    # ---- what Scene.draw asks for ---------------------------------------------------------
    def _draw_beams(self, ctx, cam_p, skip=None):
        shot, t = self.shot, self.t
        lines = []
        for f0, who, at in shot.beams:
            it = shot.get(who)
            if not f0 <= t < f0 + BEAM_F or not shot.alive(it, t):
                continue
            p = it.at(t)
            to = shot.get(at) if at is not None else None
            if to is not None:
                end = to.at(min(t, shot.dead.get(at, END)))
                if self.types.kind(to) == "globe":      # stopping at its surface
                    d = math.dist(p, end)
                    end = lerp(p, end, max(0.0, 1 - self.types.radius(to) / max(d, 1.0)))
            else:
                end = tuple(p[i] + it.m[6 + i] * BEAM_LEN for i in (0, 1, 2))
            bp = self.types.bp(it)
            way = game._unit(*(end[i] - p[i] for i in (0, 1, 2)))
            if sum(way[i] * it.m[6 + i] for i in (0, 1, 2)) > 0.5 and bp.gun < len(bp.verts):
                v, m = bp.verts[bp.gun], it.m
                p = tuple(p[i] + v[0] * m[i] + v[1] * m[3 + i] + v[2] * m[6 + i] for i in (0, 1, 2))
            else:       # not from its front: from the side it fires from
                p = tuple(p[i] + way[i] * bp.radius for i in (0, 1, 2))
            ctx.line_width = 2.5
            ctx.rgb(*(cockpit.ship_rgb(it.paint) if it.paint is not None else cockpit.ORANGE))
            ctx.begin_path()
            self._line(ctx, p, end)
            ctx.stroke()
            lines.append((self._cam_point(*p), self._cam_point(*end)))
        ctx.line_width = 1.5
        if lines and cockpit.SOLID_SHIPS:
            self._cover(ctx, lines)

    def _cover(self, ctx, lines):
        """Whatever is nearer than a beam that crosses it is drawn again, over the beam; then
        everything nearer than that, to keep the order."""
        again = False
        for o in self.g.objs:       # (far to near)
            again = again or any(self._crossed(o, a, b) for a, b in lines)
            if again:
                cockpit._draw_obj(ctx, self.g, o)

    @staticmethod
    def _crossed(o, a, b):
        """The beam a-b (the camera's frame) passes behind o on the screen."""
        near = cockpit.NEAR
        if o.z < near or (a[2] < near and b[2] < near):
            return False
        if a[2] < near or b[2] < near:
            cut = lerp(a, b, (near - a[2]) / (b[2] - a[2]))
            a, b = (cut, b) if a[2] < near else (a, cut)
        ax, ay, bx, by = a[0] / a[2], a[1] / a[2], b[0] / b[2], b[1] / b[2]
        ox, oy = o.x / o.z, o.y / o.z
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        k = min(1.0, max(0.0, ((ox - ax) * dx + (oy - ay) * dy) / n)) if n > 1e-12 else 0.0
        if math.hypot(ax + dx * k - ox, ay + dy * k - oy) > o.bp.size / o.z:
            return False
        z = 1.0 / (1.0 / a[2] + (1.0 / b[2] - 1.0 / a[2]) * k)      # how far off it is there
        return z > o.z + 1.0

    def _sync_booms(self):
        pass

    def _draw_booms(self, ctx):
        focal = cockpit.FOCAL
        for f, pos, parts in self.shot.booms:
            age = (self.t - f) * DT
            if not 0 <= age < BOOM_LIFE or self._behind(pos):
                continue
            fade = 1.0 - age / BOOM_LIFE
            ctx.rgb(1, 0.5 + 0.5 * fade, 0.2 * fade)
            for v in parts:
                x, y, z = self._cam_point(*(pos[i] + v[i] * age for i in (0, 1, 2)))
                if z > cockpit.NEAR:
                    r = min(2.0 * SUB, max(0.8 * SUB, 6.0 * focal / z))
                    ctx.rectangle(x * focal / z - r / 2, -y * focal / z - r / 2, r, r).fill()


def to_cam(cam, p):
    """A point of the world in the camera's frame (across, up, ahead)."""
    d = [p[i] - cam.pos[i] for i in (0, 1, 2)]
    return tuple(sum(d[i] * cam.m[r + i] for i in (0, 1, 2)) for r in (0, 3, 6))


def shots_dir(data):
    """~/Pictures/Ace Commander, as the game's screenshots, or the data folder's shots."""
    pics = os.path.join(os.path.expanduser("~"), "Pictures")
    d = os.path.join(pics, "Ace Commander") if os.path.isdir(pics) else os.path.join(data, "shots")
    os.makedirs(d, exist_ok=True)
    return d


class Photo:
    """The window: spectate_view.loop's view (key, mouse, step, draw, finish)."""

    name = "photo mode"

    def __init__(self, ships, window, path, data):
        self.window = window
        self.path = path            # where the shot is kept
        self.data = data
        self.full = False
        self.mods = 0
        self.scene = PhotoScene(ships)
        self.shot = self.scene.shot
        self.types = self.scene.types
        self.cam = sv.Camera()
        self.t = 0.0
        self.play = 0               # 1 forwards, -1 backwards, 0 paused
        self.rate = 0
        self.sel = None             # the selected Item
        self.focus = (0.0, 0.0, 0.0)
        self.mode = None            # "add", "target", "help"
        self.pick = 0               # the add list's line
        self.undos = []
        self.drag = None            # "move", "orbit", "bar"
        self.note, self.note_t = "", 0.0
        self.esc_t = 0.0
        self.rep_t = REPEAT_WAIT
        self.last_photo = None
        self.held = pygame.key.get_pressed      # (the tests give their own)
        self._ctx = None
        if not self._open():
            self.starter()
            self.mode = "help"

    # ---- keeping it -----------------------------------------------------------------------
    def _open(self):
        try:
            with open(self.path) as f:
                d = json.load(f)
        except OSError:
            return False
        except ValueError:
            d = None
        try:
            self.shot.load(d)
            c = sv.Camera()
            it = Item(0, "", d["cam"][0], d["cam"][1])
            c.pos, c.m = tuple(it.pos), it.m
            game._ortho(c.m)
            self.cam = c
            self.focus = self._ahead(1500.0)
            return True
        except (KeyError, TypeError, ValueError, IndexError):
            try:                    # not one of ours, or damaged: kept, out of the way
                os.replace(self.path, self.path + ".bad")
            except OSError:
                pass
            self.shot.load({"items": [], "events": []})
            return False

    def save(self):
        d = self.shot.data()
        d["cam"] = [list(self.cam.pos), list(self.cam.m)]
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except OSError as e:
            self.say("NOT SAVED: %s" % e)

    finish = save                   # (spectate_view.loop, on leaving)

    def starter(self):
        """A shot to begin with: one ship behind another, over a planet."""
        self.shot.load({"items": [], "events": []})
        have = [n for n in self.types.names if self.types.all[n][1] == "ship"]

        def ship(*names):
            return next((n for n in names if n in have), have[0])
        ahead = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
        me = self.shot.add(ship("COBRA MK III"), (0, 0, 0), ahead, speed=10, paint=0)
        it = self.shot.add(ship("SIDEWINDER", "MAMBA"), (250, 120, 1500), ahead, speed=10)
        spin(it.m, 0, 1, 0.5)
        me.target = it.id
        self.shot.add("PLANET", (-14000, -9000, 60000), ahead)
        self.sel = me
        self.t, self.play = 0.0, 0
        self.cam.pos, self.cam.m = (420.0, 260.0, -700.0), list(ahead)
        self.look_at((60, 20, 400))
        self.focus = tuple(me.pos)

    def remember(self):
        """Before a change: what Ctrl + Z goes back to."""
        d = json.dumps(self.shot.data())
        if not self.undos or self.undos[-1] != d:
            self.undos.append(d)
            del self.undos[:-100]

    def undo(self):
        now = json.dumps(self.shot.data())
        while self.undos and self.undos[-1] == now:
            self.undos.pop()
        if not self.undos:
            self.say("NOTHING TO UNDO")
            return
        self.shot.load(json.loads(self.undos.pop()))
        self.sel = self.shot.get(self.sel.id) if self.sel is not None else None
        self.say("UNDONE")

    def say(self, s):
        self.note, self.note_t = s, 2.5

    # ---- the camera -----------------------------------------------------------------------
    def _ahead(self, d):
        return tuple(self.cam.pos[i] + self.cam.m[6 + i] * d for i in (0, 1, 2))

    def look_at(self, p):
        n = game._unit(*(p[i] - self.cam.pos[i] for i in (0, 1, 2)))
        m = self.cam.m
        m[6], m[7], m[8] = n
        game._ortho(m)              # (the roof kept as near as it can be)
        self.focus = tuple(p)

    def behind(self, it):
        r = max(100.0, self.types.radius(it))
        p, m = it.at(self.t), it.m
        self.cam.pos = tuple(p[i] - m[6 + i] * r * 3.5 + m[3 + i] * r * 1.1 for i in (0, 1, 2))
        self.cam.m = list(m)
        self.look_at(tuple(p[i] + m[6 + i] * r * 4 for i in (0, 1, 2)))
        self.focus = p

    def _pivot(self):
        """What the camera goes round: the selected one, as long as it is there to see."""
        self.shot.bake()
        if self.sel is not None and self.shot.alive(self.sel, self.t):
            self.focus = self.sel.at(self.t)
        return self.focus

    def orbit(self, dx, dy):
        f = self._pivot()
        a, b, c = to_cam(self.cam, f)
        m = self.cam.m
        spin(m, 2, 0, dx)
        spin(m, 2, 1, dy)
        game._ortho(m)
        self.cam.pos = tuple(f[i] - m[i] * a - m[3 + i] * b - m[6 + i] * c for i in (0, 1, 2))

    def zoom(self, k):
        f = self._pivot()
        d = math.dist(f, self.cam.pos)
        near = self.types.radius(self.sel) * 1.2 if self.sel is not None else 50.0
        if k > 0:
            go = min(d * 0.12 * k, max(0.0, d - near))
        else:
            go = max(20.0, d * 0.12) * k
        self.cam.pos = self._ahead(go)

    # ---- where things are on the window ----------------------------------------------------
    def _s(self):
        return self.window.get_height() / 240.0

    def _screen(self, p):
        """A point of the world on the window, with how far ahead it is; None behind."""
        x, y, z = to_cam(self.cam, p)
        if z < cockpit.NEAR:
            return None
        k = cockpit.FOCAL * self._s() / z
        w, h = self.window.get_size()
        return w / 2.0 + x * k, h / 2.0 - y * k, z

    def find(self, pos):
        """The Item at a point of the window: the smallest-looking there, so a ship in front
        of a station or a planet is the one."""
        best = None
        self.shot.bake()
        for it in self.shot.items:
            q = self._screen(it.at(self.t))
            if q is None or not self.shot.alive(it, self.t):
                continue
            r = max(10.0, self.types.radius(it) * cockpit.FOCAL * self._s() / q[2])
            if math.hypot(q[0] - pos[0], q[1] - pos[1]) <= r and (best is None or r < best[0]):
                best = (r, it)
        return best[1] if best else None

    def _bar(self):
        w, h = self.window.get_size()
        s = self._s()
        return pygame.Rect(round(12 * s), round(h - 14 * s), round(w - 24 * s), max(4, round(5 * s)))

    def _to_bar(self, x):
        b = self._bar()
        self.play = 0
        self.t = float(round(min(1.0, max(0.0, (x - b.x) / b.w)) * END))

    # ---- changing things ------------------------------------------------------------------
    def add(self, type):
        have = next((i for i in self.shot.items if i.type == type and type in GLOBES), None)
        if have is not None:
            self.sel = have
            self.say("ONE %s AT A TIME: SELECTED IT" % type)
            return
        self.remember()
        m = self.cam.m
        side_on = [-m[6], -m[7], -m[8], m[3], m[4], m[5], m[0], m[1], m[2]]     # nose to the right
        it = self.shot.add(type, (0, 0, 0), side_on)
        r = self.types.radius(it)
        it.put(self.t, self._ahead(r * 4.0 if type in GLOBES else 300.0 + r * 5))
        self.sel = it
        self.say("ADDED " + self.types.title(it))

    def turn(self, i, j, a):
        """Turn the selected one where it is now."""
        it = self.sel
        p = it.at(self.t)
        spin(it.m, i, j, a)
        game._ortho(it.m)
        it.put(self.t, p)
        self.shot.baked = False

    def face(self):
        it, to = self.sel, self.shot.get(self.sel.target)
        if to is None:
            self.say("NO TARGET: PRESS T, THEN CLICK ONE")
            return
        self.remember()
        p, q = it.at(self.t), to.at(self.t)
        it.m[6], it.m[7], it.m[8] = game._unit(*(q[i] - p[i] for i in (0, 1, 2)))
        game._ortho(it.m)
        it.put(self.t, p)
        self.shot.baked = False

    def set_speed(self, d):
        it = self.sel
        i = min(range(len(SPEEDS)), key=lambda k: abs(SPEEDS[k] - it.speed))
        p = it.at(self.t)
        self.remember()
        it.speed = float(SPEEDS[min(len(SPEEDS) - 1, max(0, i + d))])
        it.put(self.t, p)
        self.shot.baked = False
        self.say("SPEED %d" % it.speed)

    def paint(self):
        it = self.sel
        self.remember()
        n = {"PLANET": len(cockpit.PLANET_COLOURS), "SUN": len(cockpit.SUN_COLOURS)}.get(
            it.type, len(cockpit.SHIP_COLOURS))
        k = 0 if it.paint is None else it.paint + 1
        it.paint = k if k < n else None

    def fire(self, what, deadly):
        it = self.sel
        self.shot.bake()
        f = int(round(self.t))
        if not self.shot.alive(it, f):
            self.say("IT IS DESTROYED BY NOW")
            return
        if self.types.kind(it) in (("globe",) if what != "boom" else FIXED):
            self.say("NOT FROM A " + self.types.title(it) if what != "boom" else "THAT CAN'T BE DESTROYED")
            return
        self.remember()
        self.shot.fire(f, what, it, deadly)
        self.say({"laser": "LASER", "missile": "MISSILE AWAY", "boom": "DESTROYED"}[what]
                 + " AT FRAME %d" % f + ("" if self.play else "   SPACE: PLAY"))

    def step_frame(self, n):
        self.play = 0
        t = math.floor(self.t + 1e-6) + n if n > 0 else math.ceil(self.t - 1e-6) + n
        self.t = float(min(END, max(0, t)))

    def photo(self):
        """Save the picture alone, PHOTO_H high or the window's height if that is more."""
        w, h = self.window.get_size()
        k = max(1.0, PHOTO_H / float(h))
        surf = pygame.Surface((round(w * k), round(h * k)))
        self.scene.render(surf, self.cam, self.t)
        name = os.path.join(shots_dir(self.data), time.strftime("ace-photo-%Y%m%d-%H%M%S"))
        path, n = name + ".png", 1
        while os.path.exists(path):
            path = "%s-%d.png" % (name, n)
            n += 1
        try:
            pygame.image.save(surf, path)
        except (OSError, pygame.error) as e:
            self.say("PICTURE NOT SAVED: %s" % e)
            return None
        self.last_photo = path
        self.say("PICTURE SAVED: " + os.path.basename(path))
        return path

    # ---- keys and the mouse ---------------------------------------------------------------
    def key(self, k):
        """A key went down. False: leave."""
        shift, ctrl = self.mods & pygame.KMOD_SHIFT, self.mods & pygame.KMOD_CTRL
        if k == pygame.K_ESCAPE:
            if self.mode is not None:
                self.mode = None
            elif self.full:
                self.full = False
            elif self.esc_t > 0:
                return False
            else:
                self.esc_t = ESC_AGAIN
                self.say("PRESS ESC AGAIN TO LEAVE")
            return True
        if k == pygame.K_F12:
            self.photo()
            return True
        if k == pygame.K_h:
            self.mode = None if self.mode == "help" else "help"
            return True
        if self.mode == "help":
            self.mode = None            # any key puts it away, and does what it does
        if self.mode == "add":
            n = len(self.types.names)
            if k in (pygame.K_UP, pygame.K_DOWN):
                self.pick = (self.pick + (1 if k == pygame.K_DOWN else -1)) % n
            elif k in (pygame.K_LEFT, pygame.K_RIGHT):
                rows = self._rows()
                self.pick = min(n - 1, max(0, self.pick + (rows if k == pygame.K_RIGHT else -rows)))
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.mode = None
                self.add(self.types.names[self.pick])
            elif k == pygame.K_n:
                self.mode = None
            return True
        if ctrl:
            if k == pygame.K_z:
                self.undo()
            elif k == pygame.K_n:
                self.remember()
                self.starter()
                self.say("NEW SHOT   CTRL + Z: THE OLD ONE BACK")
            elif k == pygame.K_s:
                self.save()
                self.say("SHOT KEPT")
            return True
        if k == pygame.K_SPACE:
            way = -1 if shift else 1
            self.play = 0 if self.play else way
            if self.play > 0 and self.t >= END:
                self.t = 0.0
        elif k == pygame.K_RIGHT:
            self.step_frame(10 if shift else 1)
            self.rep_t = REPEAT_WAIT
        elif k == pygame.K_LEFT:
            self.step_frame(-10 if shift else -1)
            self.rep_t = REPEAT_WAIT
        elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.rate = min(len(RATES) - 1, self.rate + 1)
        elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.rate = max(0, self.rate - 1)
        elif k == pygame.K_HOME:
            self.t, self.play = 0.0, 0
        elif k == pygame.K_END:
            self.t, self.play = float(self.shot.last()), 0
        elif k == pygame.K_n:
            self.mode = "add"
        elif k == pygame.K_TAB:
            self.shot.bake()
            its = [i for i in self.shot.items if self.shot.alive(i, self.t)]
            if its:
                i = its.index(self.sel) + (-1 if shift else 1) if self.sel in its else 0
                self.sel = its[i % len(its)]
        elif k == pygame.K_BACKSPACE:
            if self.shot.events:
                self.remember()
                last = max(self.shot.events, key=lambda e: e[0])
                last = [e for e in self.shot.events if e[0] == last[0]][-1]
                self.shot.events.remove(last)
                self.shot.baked = False
                self.say("TOOK BACK THE %s AT FRAME %d" % (
                    {"boom": "EXPLOSION"}.get(last[1], last[1].upper()), last[0]))
        elif k in (pygame.K_t, pygame.K_y, pygame.K_f, pygame.K_m, pygame.K_x, pygame.K_p, pygame.K_b,
                   pygame.K_g, pygame.K_c, pygame.K_DELETE, pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET,
                   pygame.K_i, pygame.K_k, pygame.K_j, pygame.K_l, pygame.K_u, pygame.K_o):
            if self.sel is None:
                self.say("CLICK SOMETHING FIRST   N: ADD ONE")
            else:
                self._key_sel(k, shift)
        return True

    def _key_sel(self, k, shift):
        """The keys that work on the selected one."""
        it = self.sel
        if k == pygame.K_t:
            self.mode = None if self.mode == "target" else "target"
        elif k == pygame.K_y:
            self.face()
        elif k == pygame.K_f:
            self.fire("laser", shift)
        elif k == pygame.K_m:
            self.fire("missile", not shift)
        elif k == pygame.K_x:
            self.fire("boom", True)
        elif k == pygame.K_p:
            self.paint()
        elif k == pygame.K_g:
            self.look_at(it.at(self.t))
        elif k == pygame.K_c:
            self.behind(it)
        elif k == pygame.K_LEFTBRACKET:
            self.set_speed(-1)
        elif k == pygame.K_RIGHTBRACKET:
            self.set_speed(1)
        elif k == pygame.K_DELETE:
            self.remember()
            self.shot.remove(it)
            self.sel = None
        elif k == pygame.K_b:
            if it.type in GLOBES:
                self.say("ONE %s AT A TIME" % it.type)
                return
            self.remember()
            r = self.types.radius(it) * 2.5
            new = self.shot.add(it.type, [it.pos[i] + self.cam.m[i] * r for i in (0, 1, 2)], it.m,
                                speed=it.speed, paint=it.paint, target=it.target)
            self.sel = new
        else:
            self.remember()         # a turning key: step() turns it while it is held

    def mouse(self, e):
        if e.type == pygame.MOUSEWHEEL:
            if self.mode == "add":
                self.pick = min(len(self.types.names) - 1, max(0, self.pick - e.y))
            else:
                self.zoom(e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                self._click(e.pos)
            elif e.button == 3:
                self.drag = "orbit"
        elif e.type == pygame.MOUSEBUTTONUP:
            self.drag = None
        elif e.type == pygame.MOUSEMOTION and self.drag:
            dx, dy = e.rel
            if self.drag == "bar":
                self._to_bar(e.pos[0])
            elif self.drag == "orbit":
                k = 2.5 / self.window.get_height()
                self.orbit(-dx * k, dy * k)
            elif self.sel is not None:
                self._drag_sel(dx, dy)

    def _click(self, pos):
        if self.mode == "help":
            self.mode = None
            return
        if self.mode == "add":
            i = self._line_at(pos)
            self.mode = None
            if i is not None:
                self.pick = i
                self.add(self.types.names[i])
            return
        if self._bar().inflate(0, 6 * self._s()).collidepoint(pos):
            self.drag = "bar"
            self._to_bar(pos[0])
            return
        it = self.find(pos)
        if self.mode == "target":
            self.mode = None
            if it is self.sel:
                return
            self.remember()
            self.sel.target = it.id if it is not None else None
            self.say("TARGET: " + (self.types.title(it) if it is not None else "NONE"))
            return
        self.sel = it
        if it is not None:
            self.remember()
            self.drag = "move"

    def _drag_sel(self, dx, dy):
        it = self.sel
        p = it.at(self.t)
        z = to_cam(self.cam, p)[2]
        if z < cockpit.NEAR:
            return
        m = self.cam.m
        if self.mods_now() & pygame.KMOD_SHIFT:     # nearer / farther, along the line to it
            k = math.exp(-dy * 4.0 / self.window.get_height())
            k = max(k, (self.types.radius(it) + 60.0) / z)
            q = tuple(self.cam.pos[i] + (p[i] - self.cam.pos[i]) * k for i in (0, 1, 2))
        else:
            u = z / (cockpit.FOCAL * self._s())
            q = tuple(p[i] + (m[i] * dx - m[3 + i] * dy) * u for i in (0, 1, 2))
        it.put(self.t, q)
        self.shot.baked = False

    @staticmethod
    def mods_now():
        return pygame.key.get_mods()

    # ---- every frame ----------------------------------------------------------------------
    def step(self, dt):
        self.note_t -= dt
        self.esc_t -= dt
        if self.play:
            self.t += self.play * RATES[self.rate] * dt * FPS
            if self.t <= 0 or self.t >= END:
                self.t = float(min(END, max(0, self.t)))
                self.play = 0
        if self.mode in ("add", "help"):
            return
        down, mods = self.held(), self.mods_now()
        if mods & pygame.KMOD_CTRL:
            return
        way = down[pygame.K_RIGHT] - down[pygame.K_LEFT]
        if way:
            self.rep_t -= dt
            if self.rep_t <= 0:
                self.rep_t += REPEAT
                self.step_frame(way * (10 if mods & pygame.KMOD_SHIFT else 1))
        a = TURN * dt * (0.25 if mods & pygame.KMOD_SHIFT else 1.0)
        if self.sel is not None:
            for k, i, j, d in ((pygame.K_i, 2, 1, -a), (pygame.K_k, 2, 1, a), (pygame.K_j, 2, 0, -a),
                               (pygame.K_l, 2, 0, a), (pygame.K_u, 0, 1, a), (pygame.K_o, 0, 1, -a)):
                if down[k]:
                    self.turn(i, j, d)
        roll = down[pygame.K_e] - down[pygame.K_q]
        if roll:
            spin(self.cam.m, 0, 1, -roll * a)
            game._ortho(self.cam.m)
        go = (down[pygame.K_d] - down[pygame.K_a], down[pygame.K_r] - down[pygame.K_v],
              down[pygame.K_w] - down[pygame.K_s])
        if any(go):
            v = dt * min(6000.0, max(400.0, 0.8 * math.dist(self.focus, self.cam.pos)))
            v *= 4.0 if mods & pygame.KMOD_SHIFT else 1.0
            m = self.cam.m
            self.cam.pos = tuple(self.cam.pos[i] + v * (go[0] * m[i] + go[1] * m[3 + i] + go[2] * m[6 + i])
                                 for i in (0, 1, 2))

    # ---- drawing --------------------------------------------------------------------------
    def draw(self):
        self.scene.render(self.window, self.cam, self.t)
        s = self._s()
        if self._ctx is None or self._ctx.surf is not self.window or self._ctx.s != s \
                or self._ctx.ox != self.window.get_width() / 2.0:
            self._ctx = Ctx(self.window, s)
            self._ctx.line_k = max(1.0, s * 0.3)
        ctx = self._ctx
        hw = self.window.get_width() / s / 2.0
        if self.mode != "help":
            self._draw_marks(ctx, hw)
        self._draw_bar(ctx, hw)
        if self.mode == "add":
            self._draw_add(ctx, hw)
        elif self.mode == "help":
            self._draw_help(ctx, hw)
        if self.note_t > 0:
            cockpit.text(ctx, self.note, 0, 86, 8, cockpit.YELLOW)

    def _corners(self, ctx, it, rgb):
        """Four corners round it, at least a little box; False if it isn't in view."""
        q = self._screen(it.at(self.t))
        if q is None:
            return False
        s = self._s()
        w, h = self.window.get_size()
        x, y = (q[0] - w / 2.0) / s, (q[1] - h / 2.0) / s
        r = min(110.0, max(6.0, self.types.radius(it) * cockpit.FOCAL / q[2] + 3))
        ctx.rgb(*rgb)
        ctx.line_width = 1.5
        ctx.begin_path()
        for a in (-1, 1):
            for b in (-1, 1):
                ctx.move_to(x + a * r * 0.6, y + b * r)
                ctx.line_to(x + a * r, y + b * r)
                ctx.line_to(x + a * r, y + b * r * 0.6)
        ctx.stroke()
        return True

    def _draw_marks(self, ctx, hw):
        self.shot.bake()
        it = self.sel
        if it is None:
            cockpit.text(ctx, "CLICK A SHIP   N: ADD ONE   H: KEYS", 4 - hw, -113, 7, cockpit.GREY, -1)
            return
        there = self.shot.alive(it, self.t)
        to = self.shot.get(it.target)
        if to is not None and self.shot.alive(to, self.t):
            self._corners(ctx, to, cockpit.RED)
        if there:
            self._corners(ctx, it, cockpit.GREEN)
        cockpit.text(ctx, self.types.title(it) + ("" if there else "  (DESTROYED)"), 4 - hw, -113, 8,
                     cockpit.GREEN, -1)
        cockpit.text(ctx, "SPEED %d   TARGET %s" % (it.speed, self.types.title(to) if to else "NONE"),
                     4 - hw, -103, 6.5, cockpit.GREY, -1)
        if self.mode == "target":
            cockpit.text(ctx, "CLICK ITS TARGET   (EMPTY SPACE: NONE)", 0, -90, 8, cockpit.YELLOW)
        cockpit.text(ctx, "H: KEYS", hw - 4, -113, 7, cockpit.GREY, 1)

    def _draw_bar(self, ctx, hw):
        b, s = self._bar(), self._s()
        w = self.window
        w.fill((45, 45, 55), b)
        self.shot.bake()
        x = b.x + round(b.w * self.t / END)
        w.fill((70, 110, 150), (b.x, b.y, x - b.x, b.h))
        for f, what, _, _, _ in self.shot.events:
            rgb = {"laser": (255, 140, 25), "missile": (200, 160, 255), "boom": (255, 70, 60)}[what]
            w.fill(rgb, (b.x + round(b.w * f / END) - 1, b.y - round(2 * s), 3, b.h + round(2 * s)))
        w.fill((255, 255, 255), (x - 1, b.y - round(3 * s), 3, b.h + round(6 * s)))
        how = "PAUSED" if not self.play else "PLAY" if self.play > 0 else "BACKWARDS"
        cockpit.text(ctx, "FRAME %d   %.2f S" % (int(self.t + 1e-6), self.t * DT), 12 - hw, 98, 8,
                     cockpit.WHITE, -1)
        cockpit.text(ctx, "%s   %s" % (how, RATE_NAMES[self.rate]), hw - 12, 98, 8, cockpit.WHITE, 1)

    # the add list: columns of lines, always COLS of them
    LINE, TOP, COLS = 11, -82, 3

    @property
    def COL(self):
        return min(104.0, (self.window.get_width() / self._s() - 16) / self.COLS)

    def _rows(self):
        return -(-len(self.types.names) // self.COLS)

    def _line_at(self, pos):
        s = self._s()
        w, h = self.window.get_size()
        x, y = (pos[0] - w / 2.0) / s, (pos[1] - h / 2.0) / s
        for i in range(len(self.types.names)):
            a, b = self._place(i)
            if a - 3 <= x < a + self.COL - 5 and b - self.LINE / 2.0 <= y < b + self.LINE / 2.0:
                return i
        return None

    def _place(self, i):
        rows = self._rows()
        return (i // rows - self.COLS / 2.0) * self.COL + 4, self.TOP + (i % rows) * self.LINE

    def _panel(self, ctx, hw):
        ctx.rgba(0, 0, 0.05, 0.85).rectangle(4 - hw, -108, 2 * hw - 8, 200).fill()

    def _draw_add(self, ctx, hw):
        self._panel(ctx, hw)
        cockpit.text(ctx, "ADD: CLICK ONE, OR ARROWS AND ENTER", 0, -98, 9, cockpit.CYAN)
        for i, n in enumerate(self.types.names):
            x, y = self._place(i)
            if i == self.pick:
                ctx.rgb(0.1, 0.3, 0.45).rectangle(x - 3, y - self.LINE / 2.0, self.COL - 4, self.LINE).fill()
            cockpit.text(ctx, self.types.all[n][2], x, y, min(7.5, self.COL / 13.0),
                         cockpit.WHITE if i == self.pick else (0.75, 0.75, 0.8), -1)

    def _draw_help(self, ctx, hw):
        self._panel(ctx, hw)
        cockpit.text(ctx, "PHOTO MODE", 0, -99, 10, cockpit.CYAN)
        size = min(7.0, hw / 30.0)
        for n, (title, lines) in enumerate(HELP):
            x = (0 if n % 2 else -hw) + 10
            y = -84 if n < 2 else 12
            step = 7.4
            cockpit.text(ctx, title, x, y, size + 0.5, cockpit.YELLOW, -1)
            for i, (k, what) in enumerate(lines):
                yy = y + step * (i + 1) + 1
                cockpit.text(ctx, k, x, yy, size, cockpit.WHITE, -1)
                cockpit.text(ctx, what, x + hw * 0.42, yy, size, (0.7, 0.7, 0.75), -1)


def run(ace, data, path=None, full=False, frames=None, size=(1280, 720)):
    """The photo window until Esc twice (or frames frames, for tests)."""
    window = sv.open_window(full, size)
    pygame.display.set_caption("Ace Commander: photo mode")
    view = Photo(ace.SHIPS, window, path or os.path.join(data, "photo.json"), data)
    view.full = full
    sv.loop(view, None, full, frames, size)
    return view
