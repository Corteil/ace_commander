"""Photo mode's shots (photo.py draws and edits them): what is in one, who fires when, and
what that comes to. Nothing here draws or needs a window.

A Shot is a set-up, everything's place at frame 0, and a list of events (who fires what at
whom, on which frame). bake(f) runs the events up to frame f into missiles' paths, beams,
explosions and when each thing is destroyed; it carries on from where it got to, so flying a
ship goes on without starting again, and a change to the past (changed()) starts it again.
Everything before that is looked up at any frame, or between two, so a shot plays backwards
as well as forwards and comes out the same every time.

A thing (Item) flies straight at its own speed, or as it was flown (runs: the controls frame
by frame, flown again from where it starts, so moving it moves its whole flight).

A Film (build 276) is a recorded game (replay.py's .acr) as a Shot: the spectator plays it
once, frame by frame, and where everything was is kept. It is read a little at a time.
"""
import math
import random
import time
from array import array

import spectate

game = spectate.game
duel = spectate.duel
field = spectate.field
netplay = spectate.netplay

FPS = 60                    # frames a second of the shot
DT = 1.0 / FPS
END = 20 * FPS              # a shot's last frame (a recorded game has its own)
BEAM_F = 18                 # a laser shows for this many frames
BEAM_KILL_F = 9             # and a deadly one destroys its target this far in
REACH = 9000.0              # with no target set: whatever is nearest within this
CONE = 0.97                 # and, for a missile, this close to straight ahead (cosine): a laser goes
                            # straight and has to cross it (build 277)
MISS_BY = 1.5               # a laser meant to miss passes this many of its target's radii from it
MISSILE_SPEED = game.PMISSILE_SPEED
MISSILE_F = 6 * FPS         # a missile that hits nothing blows up after this long
BOOM_LIFE = 1.3             # seconds (game.Boom)
BOOM_SPREAD = 350.0
BOOM_BIG, BOOM_SMALL = 60, 16       # dots
GLOBES = ("PLANET", "SUN")
FIXED = ("station", "mark", "convoy", "globe")      # nothing destroys these
TOP_SPEED = 40.0            # Elite speed units
EASE = 0.15                 # the turn follows the controls this much of the way each frame
COAST = 25                  # frames of hands off after a flight, so the turn dies away
FILM_ID = 100000            # a recorded game's things are numbered from here, in the order seen
FILM_HOLD = FPS             # frames kept after its last packet
IDENT = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


def spin(m, i, j, a):
    """Turn axes m (rows side, roof, nose) by a in the plane of rows i and j."""
    c, s = math.cos(a), math.sin(a)
    for k in (0, 1, 2):
        p, q = m[3 * i + k], m[3 * j + k]
        m[3 * i + k] = p * c + q * s
        m[3 * j + k] = q * c - p * s


def lerp(p, q, k):
    return tuple(a + (b - a) * k for a, b in zip(p, q))


def times(a, b):
    """Axes a (rows, given in b's own axes) in the world: a x b."""
    return [a[r] * b[k] + a[r + 1] * b[3 + k] + a[r + 2] * b[6 + k] for r in (0, 3, 6) for k in (0, 1, 2)]


class Item:
    """One thing in the shot. pos, m and speed are at frame 0; at(t), axes(t) and
    speed_at(t) at frame t."""

    KEYS = ("id", "type", "pos", "m", "speed", "paint", "target")   # (what every file has)
    MORE = {"laser": None, "missile": None, "fill": None, "runs": ()}       # (build 276)
    OVER = {"paint": None, "laser": None, "missile": None, "fill": None, "target": None,
            "gone": False}                  # what can be changed on a recorded game's

    def __init__(self, id, type, pos, m, speed=0, paint=None, target=None, laser=None, missile=None,
                 fill=None, runs=()):
        self.id = int(id)
        self.type = str(type)
        self.pos = [float(v) for v in pos]
        self.m = [float(v) for v in m]
        self.speed = float(speed)
        self.paint, self.laser, self.missile = (None if c is None else int(c) for c in (paint, laser, missile))
        self.fill = None if fill is None else bool(fill)    # colour fill (None: as the shot's)
        self.target = target
        # how it was flown: [[frames, pitch, roll, yaw, speed], ...] from frame 0 (none: straight on)
        self.runs = [[int(r[0])] + [float(v) for v in r[1:5]] for r in runs]
        self._n = sum(r[0] for r in self.runs)
        self.gone = False           # a recorded thing taken out
        self.film = None            # a recorded thing's Track
        self.name = None            # and its player's name
        self._way = None            # its flight worked out: [(pos, m, turn)] in its own frame
        nums = self.pos + self.m + [self.speed] + [v for r in self.runs for v in r]
        if len(self.pos) != 3 or len(self.m) != 9 or not all(map(math.isfinite, nums)) or \
                any(len(r) != 5 or not 0 < r[0] <= END for r in self.runs):
            raise ValueError("not a thing in a shot")

    # ---- its flight -----------------------------------------------------------------------
    def flown(self):
        """Up to which frame it was flown."""
        return self._n

    def push(self, pitch, roll, yaw, speed):
        """Fly it one more frame with these controls (-1..1; pitch up, roll right, yaw right)."""
        run = [round(float(pitch), 3), round(float(roll), 3), round(float(yaw), 3), round(float(speed), 2)]
        if self.runs and self.runs[-1][1:] == run:
            self.runs[-1][0] += 1
        else:
            self.runs.append([1] + run)
        self._n += 1

    def cut(self, f):
        """Forget how it was flown after frame f; straight on up to there if it wasn't."""
        speed = self.speed_at(f)
        n = 0
        for i, r in enumerate(self.runs):
            if n + r[0] >= f:
                r[0] = f - n
                del self.runs[i + 1 if r[0] else i:]
                break
            n += r[0]
        self._n = sum(r[0] for r in self.runs)
        if self._way is not None:
            del self._way[f + 1:]
        while self.flown() < f:
            self.push(0, 0, 0, speed)

    def _local(self, i):
        """Its (pos, m) at frame i of its flight, in its own axes at frame 0."""
        way = self._way
        if way is None:
            way = self._way = [((0.0, 0.0, 0.0), list(IDENT), (0.0, 0.0, 0.0))]
        if i >= len(way):
            n = 0
            for run, pitch, roll, yaw, speed in self.runs:
                while n + run >= len(way):          # (this run still has frames to work out)
                    if len(way) > i:
                        return way[i]
                    pos, m, turn = way[-1]
                    turn = lerp(turn, (pitch * game.PITCH_RATE, roll * game.ROLL_RATE,
                                       yaw * game.YAW_RATE), EASE)
                    m = list(m)
                    spin(m, 2, 1, turn[0] * DT)
                    spin(m, 0, 1, -turn[1] * DT)
                    spin(m, 2, 0, turn[2] * DT)
                    game._ortho(m)
                    d = speed * game.SPEED_K * DT
                    way.append((tuple(pos[k] + m[6 + k] * d for k in (0, 1, 2)), m, turn))
                n += run
        return way[i]

    def _own(self, t):
        """Its (pos, m) at frame t in its own axes at frame 0."""
        n = self.flown()
        if t >= n:
            pos, m = self._local(n)[:2]
            d = (self.runs[-1][4] if self.runs else self.speed) * game.SPEED_K * (t - n) * DT
            return tuple(pos[k] + m[6 + k] * d for k in (0, 1, 2)), m
        i = int(t)
        a, k = self._local(i), t - i
        if not k:
            return a[:2]
        b = self._local(i + 1)
        return lerp(a[0], b[0], k), lerp(a[1], b[1], k)

    def speed_at(self, t):
        if self.film is not None:
            return self.film.speed(t)
        n = 0
        for r in self.runs:
            n += r[0]
            if t < n:
                return r[4]
        return self.runs[-1][4] if self.runs else self.speed

    # ---- where it is ----------------------------------------------------------------------
    def pose(self, t):
        """Its (pos, m) at frame t, in the world."""
        if self.film is not None:
            return self.film.pose(t)
        p, m = self._own(t)
        w = self.m
        return (tuple(self.pos[i] + p[0] * w[i] + p[1] * w[3 + i] + p[2] * w[6 + i] for i in (0, 1, 2)),
                times(m, w) if self.runs else w)

    def at(self, t):
        return self.pose(t)[0]

    def axes(self, t):
        return self.pose(t)[1]

    def put(self, t, pos):
        """Have it at pos at frame t (its whole flight moves)."""
        p = self.at(t)
        self.pos = [self.pos[i] + pos[i] - p[i] for i in (0, 1, 2)]

    def aim(self, t, m):
        """Have axes m at frame t, where it is then (its whole flight turns round that)."""
        p, _ = self.pose(t)
        own = self._own(t)[1]
        game._ortho(m)
        self.m = times([own[0], own[3], own[6], own[1], own[4], own[7], own[2], own[5], own[8]], m)
        game._ortho(self.m)
        self.put(t, p)


class Types:
    """What can be put in a shot: name -> (blueprint, kind, the name shown)."""

    def __init__(self, g):
        self.g = g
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
        self.names = list(self.all)         # (what the lists offer)

    def station(self, i):
        """A recorded game's station (duel.STATIONS[i])."""
        name = "STATION %d" % i
        if name not in self.all:
            bp = duel.station_blueprint(i)
            self.all[name] = (bp, "station", bp.title)
        return name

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
        self.events = []        # [frame, "laser" / "missile" / "boom", who, at whom or None (whatever is
                                # ahead), deadly, view (0 front, 1 rear, 2 left, 3 right), miss: None, or
                                # for a laser which side of its target it passes (an angle, across())]
        self.fill = False       # colour fill for everything but the planet and the sun
        self.film = None        # a recorded game
        self.over = {}          # what was changed on its things: id -> {Item.OVER's keys}
        self.next_id = 1
        self._reset()
        self.n = None           # the next frame to work out (None: from the start)

    @property
    def end(self):
        return self.film.end if self.film is not None else END

    def ready(self):
        """The last frame that can be shown yet (a recorded game is read a little at a time)."""
        return self.end if self.film is None else min(self.end, self.film.n - 1)

    # ---- the set-up -----------------------------------------------------------------------
    def changed(self):
        """Something about the past is different: work it out again."""
        self.n = None

    def add(self, type, pos, m, **kw):
        it = Item(self.next_id, type, pos, m, **kw)
        self.next_id += 1
        self.items.append(it)
        self.changed()
        return it

    def get(self, id):
        for it in self.items:
            if it.id == id:
                return it
        return None

    def remove(self, it):
        if it.film is not None:
            it.gone = True
        else:
            self.items.remove(it)
        self.events = [e for e in self.events if e[2] != it.id]
        for e in self.events:
            if e[3] == it.id:
                e[3] = None
        for o in self.items:
            if o.target == it.id:
                o.target = None
        self.changed()

    def fire(self, f, what, it, deadly, at=None, view=0, miss=None):
        """Add an event at frame f (at None: at whatever is ahead then; miss: a laser that
        goes past it)."""
        e = [int(f), what, it.id, at, bool(deadly), int(view), None if miss is None else float(miss)]
        i = len(self.events)
        while i and self.events[i - 1][0] > e[0]:       # (in the order fired on the same frame)
            i -= 1
        self.events.insert(i, e)
        if self.n is not None and f < self.n:
            self.changed()

    def filled(self, it):
        """It has its colour fill."""
        if it.fill is not None:
            return it.fill
        return True if self.types.kind(it) == "globe" else self.fill

    def data(self):
        out = []
        for i in self.items:
            if i.film is None:
                d = {k: getattr(i, k) for k in Item.KEYS}
                d.update((k, [list(r) for r in i.runs] if k == "runs" else getattr(i, k)) for k, v in Item.MORE.items()
                         if getattr(i, k) not in (v, []))
                out.append(d)
        over = dict(self.over)
        for i in self.items:
            if i.film is not None:
                d = {k: getattr(i, k) for k, v in Item.OVER.items() if getattr(i, k) != v}
                over.pop(i.id, None)
                if d:
                    over[i.id] = d
        d = {"v": 1, "items": out, "events": [list(e) for e in self.events]}
        if self.fill:
            d["fill"] = True
        if over:
            d["over"] = [[k, over[k]] for k in sorted(over)]
        return d

    def load(self, d):
        """Take a set-up from data(); anything this device can't draw is left out. A recorded
        game's things stay, with the changes made to them put back."""
        items = [Item(**{k: i[k] for k in tuple(Item.KEYS) + tuple(Item.MORE) if k in i or k in Item.KEYS})
                 for i in d["items"]]
        items = [i for i in items if i.type in self.types.all]
        ids = set(i.id for i in items)
        over = {int(k): {n: v for n, v in o.items() if n in Item.OVER} for k, o in d.get("over", ())}
        films = [i for i in self.items if i.film is not None]

        def known(i):
            return i in ids or (self.film is not None and isinstance(i, int) and i >= FILM_ID)
        events = []
        for e in d["events"]:
            f, what, who, at, deadly = e[:5]
            view = int(e[5]) if len(e) > 5 else 0
            if what in ("laser", "missile", "boom") and known(who) and 0 <= int(f) <= self.end:
                events.append([int(f), what, who, at if known(at) else None, bool(deadly), view & 3,
                               float(e[6]) if len(e) > 6 and e[6] is not None else None])
        for i in items:
            if not known(i.target):
                i.target = None
        self.over = over
        for i in films:
            self._dress(i)
        self.items, self.events = films + items, sorted(events, key=lambda e: e[0])
        self.fill = bool(d.get("fill"))
        self.next_id = max(ids or [0]) + 1
        self.changed()

    def _dress(self, it):
        """Put the changes made to a recorded thing on it."""
        o = self.over.get(it.id, {})
        for k, v in Item.OVER.items():
            setattr(it, k, o.get(k, v))

    def film_item(self, type, track, name=None):
        """The next thing seen in a recorded game (Film)."""
        it = Item(FILM_ID + sum(1 for i in self.items if i.film is not None), type, (0, 0, 0), IDENT)
        it.film, it.name = track, name
        self._dress(it)
        self.items.append(it)
        return it

    # ---- working it out -------------------------------------------------------------------
    def _reset(self):
        self.n = 0
        self.dead = {}          # id -> [the frames it is destroyed on]
        self.missiles = []      # [first frame, [(pos, m) a frame], who]: gone after the last
        self.beams = []         # [first frame, after its last, who, at whom or None (ahead), view,
                                #  what it hit straight ahead or None, from which frame, the way past
                                #  its target (radii across and up from the line to it) or None]
        self.flashes = []       # [first frame, after its last, id]: drawn red, hit
        self.booms = []         # [frame, pos, [(vx, vy, vz)]]
        self._kills = []        # [(frame, id)] to come
        self._flying = []       # [its entry in missiles, at whom, deadly]
        self._sweeping = []     # the beams that have hit nothing yet, and if they are deadly
        self._next = 0          # the next event

    def bake(self, upto=None):
        """Run the events up to frame upto (None: as far as there is)."""
        upto = self.ready() if upto is None else min(self.ready(), int(math.ceil(upto)))
        if self.n is None:
            self._reset()
        while self.n <= upto:
            if not self._flying and not self._kills and not self._sweeping:     # nothing until the next event
                f = self.events[self._next][0] if self._next < len(self.events) else upto + 1
                self.n = max(self.n, min(f, upto + 1))
                if self.n > upto:
                    break
            self._frame(self.n)
            self.n += 1

    def _frame(self, f):
        for k in [k for k in self._kills if k[0] <= f]:
            self._kills.remove(k)
            self._kill(self.get(k[1]), f)
        while self._next < len(self.events) and self.events[self._next][0] <= f:
            _, what, who, at, deadly, view, miss = self.events[self._next]
            self._next += 1
            it = self.get(who)
            if it is None or not self.alive(it, f):
                continue
            to = self.get(at) if at is not None else self.ahead(it, f, view, what == "laser")
            if to is not None and not self.alive(to, f):
                to = None
            tid = to.id if to is not None else None
            if what == "boom":
                self._kill(it, f)
            elif what == "laser":
                past = None
                if miss is not None and to is not None:
                    past = (MISS_BY * math.cos(miss), MISS_BY * math.sin(miss))
                aimed = tid if at is not None or past else None
                beam = [f, f + BEAM_F, it.id, aimed, view, None, f, past]
                self.beams.append(beam)
                if aimed is None:
                    self._sweeping.append((beam, deadly))
                elif past is None:
                    self._strike(beam, tid, f, deadly)
            else:
                p, m = it.pose(f)
                bp = self.types.bp(it)
                out = (bp.front if bp is not None else 0.0) + 20.0
                mis = [f, [(tuple(p[i] + m[6 + i] * out for i in (0, 1, 2)), list(m))], it.id]
                self.missiles.append(mis)
                self._flying.append([mis, to, deadly])
        for b, deadly in list(self._sweeping):      # straight ahead: it hits what crosses it
            it = self.get(b[2])
            to = self.ahead(it, f, b[4], True) if f < b[1] and self.alive(it, f) else None
            if to is not None:
                b[5], b[6] = to.id, f
                self._strike(b, to.id, f, deadly)
            if to is not None or f >= b[1] - 1:
                self._sweeping.remove((b, deadly))
        for mis in list(self._flying):
            if mis[0][0] < f and self._fly(mis, f):
                self._flying.remove(mis)

    def _strike(self, beam, id, f, deadly):
        """A laser hits the thing with that id, from frame f until the beam ends."""
        self.flashes.append((f, beam[1], id))
        if deadly:
            self._kills.append((min(f + BEAM_KILL_F, beam[1]), id))

    def _crosses(self, p, n, o, t):
        """How far along the line from p (way n) it meets thing o, as the box round its shape;
        None: it misses."""
        q, m = o.pose(t)
        near, far = 0.0, REACH
        for r, (lo, hi) in zip((0, 3, 6), box(self.types.bp(o))):
            at = sum((p[i] - q[i]) * m[r + i] for i in (0, 1, 2))
            way = sum(n[i] * m[r + i] for i in (0, 1, 2))
            if abs(way) < 1e-9:
                if not lo <= at <= hi:
                    return None
                continue
            a, b = (lo - at) / way, (hi - at) / way
            near, far = max(near, min(a, b)), min(far, max(a, b))
            if near > far:
                return None
        return near

    def ahead(self, it, t, view=0, straight=False):
        """What it is pointing at (through that view): the nearest within CONE, or straight:
        the first that a line straight ahead meets (a laser)."""
        p, m = it.pose(t)
        n = netplay.view_dir(m, view)
        best, found = REACH, None
        for o in self.items:
            if o is it or self.types.kind(o) in ("globe", "mark") or not self.alive(o, t):
                continue
            if straight:
                d = self._crosses(p, n, o, t)
                if d is not None and d < best:
                    best, found = d, o
                continue
            q = o.at(t)
            d = math.dist(p, q)
            if 1 < d < best and sum((q[i] - p[i]) * n[i] for i in (0, 1, 2)) / d > CONE:
                best, found = d, o
        return found

    def _fly(self, mis, f):
        """One frame of a missile's flight. True when it is over."""
        (f0, path, _), to, deadly = mis
        pos, m = path[-1]
        m = list(m)
        step = MISSILE_SPEED * DT
        age = (f - f0) * DT
        if to is not None and self.alive(to, f):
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
        if it is None or not self.alive(it, f) or self.types.kind(it) in FIXED:
            return
        self.dead.setdefault(it.id, []).append(f)
        self._boom(f, it.at(f), BOOM_BIG)

    def _boom(self, f, pos, n):
        self.booms.append((f, pos, sparks(f * 1000 + len(self.booms), n)))

    # ---- what is so at frame t ------------------------------------------------------------
    def died(self, it, t):
        """The frame it was destroyed on, if it is destroyed at t (None: it isn't). A recorded
        ship that comes back in its game is back."""
        since = 0 if it.film is None else (it.film.span(t) or (0,))[0]
        for f in self.dead.get(it.id, ()):
            if since <= f <= t:
                return f
        return None

    def alive(self, it, t):
        if it.film is not None and (it.gone or it.film.span(t) is None):
            return False
        return self.died(it, t) is None

    def hit(self, it, t):
        return any(a <= t < b and i == it.id for a, b, i in self.flashes)

    def beaming(self, t):
        """The beams at frame t: (who, the Item it ends at or None, view, the point it goes
        through on its way past its target or None)."""
        for b in self.beams:
            f0, f1, who, at, view, hit, since, past = b
            it = self.get(who) if f0 <= t < f1 else None
            if it is None or not self.alive(it, t):
                continue
            to = self.get(at if at is not None else hit if t >= since else None)
            if past and to is not None:
                (p, m), r = it.pose(t), self.types.radius(to)
                q = to.at(min(t, self.died(to, t) or t))
                _, a, b = across(p, m, q)
                yield it, None, view, tuple(q[i] + r * (past[0] * a[i] + past[1] * b[i]) for i in (0, 1, 2))
            else:
                yield it, to, view, None
        for f0, f1, who, _, view, _ in self.film.beams if self.film is not None else ():
            it = self.get(who) if f0 <= t < f1 else None
            if it is not None and self.alive(it, t):
                yield it, self.ahead(it, t, view, True), view, None

    def flights(self, t):
        """The missiles in flight at frame t: (pos, m, who fired)."""
        for f0, path, who in self.missiles if self.film is None else self.missiles + self.film.missiles:
            k = t - f0
            if 0 <= k < len(path):
                i = int(k)
                (p, m), (q, _) = path[i], path[min(i + 1, len(path) - 1)]
                yield lerp(p, q, k - i), m, who

    def explosions(self, t):
        """The explosions at frame t: (seconds since, pos, sparks)."""
        for f, pos, parts in self.booms if self.film is None else self.booms + self.film.booms:
            age = (t - f) * DT
            if 0 <= age < BOOM_LIFE:
                yield age, pos, parts

    def last(self):
        """The frame the last event is over by (the end, if there are none)."""
        if not self.events or self.film is not None:
            return self.ready()
        self.bake()
        ends = [e[0] + BEAM_F for e in self.events]
        ends += [f0 + len(path) for f0, path, _ in self.missiles]
        ends += [f + int(BOOM_LIFE * FPS) for f, _, _ in self.booms]
        return min(self.end, max(ends))


def across(p, m, q):
    """The way from p to q, and two ways across it, for a ship at p with axes m."""
    n = game._unit(*(q[i] - p[i] for i in (0, 1, 2)))
    up = m[3:6] if abs(sum(m[3 + i] * n[i] for i in (0, 1, 2))) < 0.9 else m[0:3]
    a = game._unit(*cross(up, n))
    return n, a, cross(n, a)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def box(bp, kept={}):
    """The box round a shape, in its own axes, without its aerials: ((low, high) along its
    side, roof and nose)."""
    b = kept.get(id(bp))
    if b is None or b[0] is not bp:
        vs = [bp.verts[i] for i in bp.core] or bp.verts
        b = kept[id(bp)] = (bp, [(min(v[k] for v in vs), max(v[k] for v in vs)) for k in (0, 1, 2)])
    return b[1]


def sparks(seed, n):
    """How an explosion's n dots fly off: the same every time."""
    r = random.Random(seed)
    parts = []
    for _ in range(n):
        v = [r.gauss(0, 1) for _ in range(3)]
        k = BOOM_SPREAD * r.random() ** 0.5 / (math.hypot(*v) or 1.0)
        parts.append(tuple(k * c for c in v))
    return parts


# ---- recorded games (build 276) -----------------------------------------------------------

class Poses:
    """(pos, m) for each of a run of frames, 48 bytes each (a list of tuples is ten times that)."""

    def __init__(self):
        self.a = array("f")

    def __len__(self):
        return len(self.a) // 12

    def __getitem__(self, i):
        i = range(len(self))[i]
        a = self.a[i * 12:i * 12 + 12]
        return tuple(a[:3]), list(a[3:])

    def append(self, pos, m):
        self.a.extend(pos)
        self.a.extend(m)


class Track:
    """Where a recorded thing was, frame by frame, and when it was there (spans)."""

    def __init__(self, f0):
        self.f0 = f0
        self.poses = Poses()
        self.speeds = array("f")
        self.spans = []             # [first frame, after its last]
        self.rgbs = []              # [(from frame, its colour or None)]
        self.lasers = []            # [(from frame, its laser's colour or None)]

    def put(self, f, pos, m, speed, rgb, laser=None):
        while len(self.poses) < f - self.f0:        # it wasn't there: where it last was
            self.poses.append(*self.poses[-1])
            self.speeds.append(0.0)
        self.poses.append(pos, m)
        self.speeds.append(speed)
        if self.spans and self.spans[-1][1] == f:
            self.spans[-1][1] = f + 1
        else:
            self.spans.append([f, f + 1])
        for kept, v in ((self.rgbs, rgb), (self.lasers, laser)):
            if not kept or kept[-1][1] != v:
                kept.append((f, v))

    def _i(self, t):
        return min(len(self.poses) - 1, max(0, int(t) - self.f0))

    def pose(self, t):
        i = self._i(t)
        p, m = self.poses[i]
        k = t - int(t)
        s = self.span(t) if k else None
        if s is None or i + 1 >= len(self.poses) or int(t) + 1 >= s[1]:
            return p, m
        q, n = self.poses[i + 1]
        return lerp(p, q, k), list(lerp(m, n, k))

    def speed(self, t):
        return self.speeds[self._i(t)]

    def span(self, t):
        for s in self.spans:
            if s[0] <= t < s[1]:
                return s
        return None

    @staticmethod
    def _then(kept, t):
        v = None
        for f, x in kept:
            if f > t:
                break
            v = x
        return v

    def rgb(self, t):
        return self._then(self.rgbs, t)

    def laser(self, t):
        return self._then(self.lasers, t)


class RockTrack(Track):
    """One of Capture Flag's rocks: it stays where it is and turns with the match's time, so only
    that is kept (a HUGE field has 432)."""

    def __init__(self, f0, rock, clock):
        Track.__init__(self, f0)
        self.rock = rock
        self.clock = clock
        self.spans.append([f0, f0])
        self.rgbs.append((f0, duel.ROCK_RGB))

    def pose(self, t):
        i = min(len(self.clock) - 1, max(0, int(t)))
        a, b = self.clock[i], self.clock[min(i + 1, len(self.clock) - 1)]
        s = a + (b - a) * (t - int(t)) if abs(b - a) < 0.2 else a
        r = self.rock
        return (float(r.x), float(r.y), float(r.z)), [v / 16384.0 for v in r.axes_at(s)]

    def speed(self, t):
        return 0.0


class Film:
    """A recorded game, read into a Shot. ValueError or OSError if it can't be played."""

    def __init__(self, path, shot):
        import replay
        self.path = path
        _, records = replay.load(path)
        if not records:
            raise ValueError("an empty recording")
        self.link = replay.ReplayLink(records)
        self.spec = spectate.Spectator(self.link)
        self.shot = shot
        self.end = max(1, int(records[-1][0] * FPS) + FILM_HOLD)
        self.n = 0                  # frames read
        self.beams = []             # as the Shot's
        self.missiles = []
        self.booms = []
        self.clock = array("f")     # the match's time, a frame
        self._items = {}            # what it is -> its Item
        self._firing = {}           # Item id -> its beam
        self._shots = {}            # the spectator's key -> (its Shot, our path)
        self._seen = []             # its explosions already kept
        self._field = []            # the rocks now there: their Items
        self._field_for = None
        self._games = 0             # how many games have started (a new one: new marks)
        self._was = False

    def read(self, seconds=None, upto=None):
        """Read on for about that long, or to frame upto. True once it is all read."""
        stop = time.perf_counter() + (seconds or 0.0)
        while self.n <= self.end and (self.n <= upto if upto is not None else time.perf_counter() < stop):
            self._read(self.n)
            self.n += 1
        return self.n > self.end

    def _put(self, key, f, type, name, pos, m, speed, rgb, laser=None):
        it = self._items.get(key)
        if it is None:
            it = self._items[key] = self.shot.film_item(type, Track(f), name)
        it.film.put(f, pos, m, speed, rgb, laser)
        return it

    def _read(self, f):
        s, types = self.spec, self.shot.types
        self.link.tick(DT)
        s.step(DT)
        self.clock.append(s.mtime)
        if s.flying and not self._was:
            self._games += 1
        self._was = s.flying
        who = {}                    # slot -> Item
        for p in s.players_in():
            if not p.live() or p.dead:
                continue
            pos, m = (p.dpos, p.dm) if p.dpos is not None else (p.pos, p.m)
            type = duel.ship_name(types.g, s.ship_of(p))
            if type not in types.all:
                type = types.names[0]
            it = self._put(("p", p.id, type), f, type, p.name, pos, m, p.speed, tuple(s.rgb_of(p)), p.laser)
            who[p.slot] = it
            view = (p.flags >> netplay.VIEW_SHIFT) & 3
            b = self._firing.get(it.id)
            if p.firing and b is not None and b[1] == f and b[4] == view:
                b[1] = f + 1
            elif p.firing:
                b = self._firing[it.id] = [f, f + 1, it.id, None, view, None]
                self.beams.append(b)
        for k, o in s.npcs.items():
            type = o.name if o.name in types.all else types.names[0]
            self._put(("n", self._games, k, type), f, type, "PIRATE", o.pos, o.m, o.speed, NPC_RGB)
        for k in [k for k in self._shots if s.shots.get(k) is not self._shots[k][0]]:
            del self._shots[k]
        for k, o in s.shots.items():
            if k not in self._shots:
                it = who.get(o.shooter)
                self._shots[k] = (o, Poses())
                self.missiles.append([f, self._shots[k][1], it.id if it is not None else None])
            self._shots[k][1].append(o.pos, o.m)
        for b in s.booms:
            if not any(b is o for o in self._seen):
                self._seen.append(b)
                self.booms.append((f, tuple(b[:3]), sparks(f * 1000 + len(self.booms), 2 * b[4])))
        self._seen = [b for b in self._seen if any(b is o for o in s.booms)]
        for i, (kind, pos, rgb) in enumerate(s.marks() if s.flying else ()):
            type = {"ring": "RING", "convoy": "CONVOY"}.get(kind) or (
                types.station(s.station_i) if duel.STATIONED[s.mode] else
                next((n for n in ("CORIOLIS", "DODO") if n in types.all), "CONVOY"))
            self._put(("m", self._games, i, type), f, type, None, pos, IDENT, 0.0,
                      tuple(rgb) if kind == "ring" else None)
        fld = s.field if s.flying else None
        if fld is not self._field_for:
            self._field_for = fld
            self._field = [self.shot.film_item("ROCK %d" % (r.shape + 1), RockTrack(f, r, self.clock))
                           for r in fld or ()]
        for it in self._field:
            it.film.spans[-1][1] = f + 1


NPC_RGB = (1.0, 1.0, 1.0)           # (photo.py: the cockpit's colour for a pirate)
