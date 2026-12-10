"""Computer pilots (build 254; Brian, 2026-12-09: "set up some computer pilots, 7 max", then
"max number cpu pilots should be eight": the server has no ship, so every place; on the
server's setup, EASY / NORMAL / HARD).

The server flies them itself. Each is a player like any other: its own player id on the
server's link (server.Tee.add_bot), the game's own multiplayer code (duel.Duel) and a Game
of its own, flown by `pilot` below instead of a person, so badges, Pis and the spectator
see it as one more ship. They are named "CPU ..." so everyone can tell.

- COMPUTER PILOTS 0-8 on the server's SETUP: that many join the server's game, as far as
  there is room; a person joining always comes first (a pilot gives up its place: Bots.step).
  In the lobby the pilots leave one place open, so the game never looks full to a person's
  badge (a full game isn't offered to join); at START the last pilot takes it (Bots.fill).
- SKILL: EASY reacts slowly, turns gently and sprays its laser; NORMAL is fakes.py's pilot;
  HARD turns hard, reacts at once, fires its missiles once locked and its ECM at a missile.
- After a game they go back to the lobby and join the next one.
- Capture Flag (Brian: "make them grab and chase the flag"): carrying the enemy flag, a pilot
  flies home through its own ring; an enemy has ours: it chases the carrier; the enemy flag
  is free: it lines up on that ring's axis and flies through; a team-mate has it: it fights
  (round the carrier). It fires at any enemy in its sights on the way (ctf_pilot).

The pilot (as fakes.py's): the nearest enemy rolled to the top of the view, the nose pulled up
to it, the laser fired when it is in the sights; any ship too near: turn away flat out.
"""
import math
import os
import random

import envelope
import spectate

duel = spectate.duel
game = spectate.game
rules = spectate.importlib.import_module(spectate.PKG + ".rules")
ace = spectate.importlib.import_module(spectate.PKG + ".ace")

MAX = 8                     # the most computer pilots (Brian: every place of a server's game)
SKILL_NAMES = ("EASY", "NORMAL", "HARD")
EASY, NORMAL, HARD = 0, 1, 2
NAMES = ("ACE", "BLADE", "COBRA", "DART", "EAGLE", "FANG", "GHOST", "HAWK")
PREFIX = "CPU "             # every pilot's name starts so
COLOURS = (2, 3, 4, 5, 6, 8, 7, 1)  # the PLAYER page's (cockpit.RAINBOW): white last

# per skill: seconds between looks at the controls, steering gain, how near the nose to fire
# (radians), how far to fire, cruise throttle, the pilot's own touch range, seconds between
# missiles once locked (None: never), seconds before the ECM answers a missile (None: never),
# how far off it aims (radians, a new error at each look: shots miss), and the share of the
# time its trigger is down (bursts, out of BURST seconds)
SKILLS = (
    {"react": 0.45, "steer": 1.5, "cone": 0.10, "range": 2500.0, "cruise": 0.45,
     "touch": (0.6, 0.85), "missile": None, "ecm": None, "wobble": 0.10, "duty": 0.5},
    {"react": 0.12, "steer": 2.5, "cone": 0.06, "range": 3500.0, "cruise": 0.55,
     "touch": (0.85, 1.15), "missile": 20.0, "ecm": 0.8, "wobble": 0.03, "duty": 0.8},
    {"react": 0.0, "steer": 3.2, "cone": 0.045, "range": 5000.0, "cruise": 0.7,
     "touch": (1.0, 1.3), "missile": 8.0, "ecm": 0.1, "wobble": 0.0, "duty": 1.0},
)
BURST = 2.0                 # seconds: a burst of fire, then a pause (duty)
TURN_SLOW = 0.7             # further off the nose than this: slow down to turn tighter
BREAK_R = 600.0             # a ship nearer than this: turn away from it
BREAK_END = 1500.0          # ... until it is this far off
ROCK_CLEAR = 450.0          # a rock ahead nearer than this past its surface: turn away
LINE_UP = 1400.0            # Capture Flag: a ring is approached from this far out on its axis
THROUGH = 0.35              # lined up: off the axis by less than this share of the way in
LEAVE_FOR = 0.6             # a pilot no longer wanted says LOBBY this long before it goes


def _clamp(v):
    return -1.0 if v < -1.0 else (1.0 if v > 1.0 else v)


def _aim(x, y, z, k):
    """(pitch, roll, off) to bring the point (x, y, z), in our view, onto the nose: rolled to
    the top, then the nose pulled up to it; off = how far off the nose (radians). k: gain."""
    roll = _clamp(k * math.atan2(x, y if (y or x) else 1.0))
    off = math.atan2(math.hypot(x, y), z)
    pitch = _clamp(k * off) if abs(math.atan2(x, y)) < 0.6 or off > 1.2 else 0.0
    return pitch, roll, off


def _enemies(g):
    return [o for o in g.objs if not o.dead and o.kind in ("player", "ship", "npc")
            and not getattr(o, "friend", False)]


def _avoid(g, mem):
    """The ship (any) within BREAK_R, or rock just ahead, to turn away from (kept till
    BREAK_END off, or the rock is behind), or None."""
    away = mem.get("away")
    if away is not None:
        r = getattr(away, "rock_r", 0)
        d2 = away.x * away.x + away.y * away.y + away.z * away.z
        if (away.dead or away not in g.objs
                or (r and (away.z < 0 or d2 > (r + 2 * ROCK_CLEAR) ** 2))
                or (not r and d2 > BREAK_END * BREAK_END)):
            away = None
    if away is None:
        near, n = None, None
        for o in g.objs:
            if o.dead:
                continue
            r = getattr(o, "rock_r", 0)
            d2 = o.x * o.x + o.y * o.y + o.z * o.z
            if r:
                if o.z > 0 and d2 < (r + ROCK_CLEAR) ** 2:
                    away = o
                    break
            elif o.kind in ("player", "ship", "npc") and (near is None or d2 < near):
                near, n = d2, o
        if away is None and n is not None and near < BREAK_R * BREAK_R:
            away = n
    mem["away"] = away
    return away


def _snap_fire(g, sk, mem):
    """An enemy in the sights now (on the way somewhere else)?"""
    ex, ey = mem.get("err", (0.0, 0.0))
    for o in _enemies(g):
        if 0 < o.z < sk["range"]:
            off = math.atan2(math.hypot(o.x + ex * o.z, o.y + ey * o.z), o.z)
            if off < sk["cone"]:
                return True
    return False


def _view_of(g, wx, wy, wz):
    """A point of the shared world in our view (the inverse of Game.world_point)."""
    a = g.anchor
    m = a.m
    return (a.x + wx * m[0] + wy * m[3] + wz * m[6],
            a.y + wx * m[1] + wy * m[4] + wz * m[7],
            a.z + wx * m[2] + wy * m[5] + wz * m[8])


def ring_point(g, k, d):
    """Where to fly to go through team k's ring (on the world's z axis at -RING_Z for team
    0, +RING_Z for 1, facing along z): LINE_UP out on its axis on our side first, then (once
    near the axis for how far in we are) through its middle and on. A point in our view."""
    rz = d.ring_z()                 # (the host's RINGS, build 261)
    zr = -rz if k == 0 else rz
    x, y, z = g.world_pose()[:3]
    side = 1.0 if z >= zr else -1.0
    along = (z - zr) * side                     # how far out on our side
    if math.hypot(x, y) < THROUGH * max(0.0, along) + 0.5 * duel.RING_PASS:
        return _view_of(g, 0.0, 0.0, zr - side * 600.0)     # lined up: through and on
    return _view_of(g, 0.0, 0.0, zr + side * LINE_UP)


def ctf_pilot(g, d, sk, touch, mem):
    """(pitch, roll, throttle, fire) in Capture Flag (module notes); None: fight as usual."""
    t = d.team_of(d.slot)
    e = 1 - t
    k = sk["steer"] * touch
    if d.carrier[e] == d.slot:
        goal = ("ring", t)                      # carrying: home
    elif d.carrier[t] not in (duel.NOBODY, d.slot):
        p = d.roster.get(d.carrier[t])          # they have ours: after the carrier
        s = p.ship if p is not None else None
        if s is None or s.dead:
            return None
        goal = ("ship", s)
    elif d.carrier[e] == duel.NOBODY:
        goal = ("ring", e)                      # free: go and take it
    else:
        return None                             # a team-mate has it: fight round it
    away = _avoid(g, mem)
    if away is not None and not (goal[0] == "ship" and away is goal[1]):
        pitch, roll, off = _aim(-away.x, -away.y, -away.z, k)
        return pitch, roll, 1.0, False
    if goal[0] == "ship":
        o = goal[1]
        ex, ey = mem.get("err", (0.0, 0.0))
        pitch, roll, off = _aim(o.x + ex * abs(o.z), o.y + ey * abs(o.z), o.z, k)
        fire = off < sk["cone"] and 0 < o.z < sk["range"]
        return pitch, roll, (-1.0 if off > TURN_SLOW else 1.0), fire
    px, py, pz = ring_point(g, goal[1], d)
    pitch, roll, off = _aim(px, py, pz, k)
    return pitch, roll, (0.0 if off > TURN_SLOW else 1.0), _snap_fire(g, sk, mem)


def pilot(g, sk, touch, mem):
    """(pitch, roll, throttle, fire) for Game g at skill sk (a SKILLS entry); touch: this
    pilot's own (how hard it turns, how fast it cruises); mem: kept between calls."""
    best, t = None, None
    for o in _enemies(g):
        d = o.x * o.x + o.y * o.y + o.z * o.z
        if best is None or d < best:
            best, t = d, o
    away = _avoid(g, mem)
    k = sk["steer"] * touch
    if away is not None:                        # too close: the opposite way, flat out
        pitch, roll, off = _aim(-away.x, -away.y, -away.z, k)
        return pitch, roll, 1.0, False
    if t is None:
        return 0.0, 0.3, sk["cruise"], False    # nobody about: a slow turn
    ex, ey = mem.get("err", (0.0, 0.0))         # where it thinks the target is (wobble)
    pitch, roll, off = _aim(t.x + ex * abs(t.z), t.y + ey * abs(t.z), t.z, k)
    fire = off < sk["cone"] and 0 < t.z < sk["range"]
    throttle = -1.0 if off > TURN_SLOW else min(1.0, sk["cruise"] * touch)
    return pitch, roll, throttle, fire


class Bot:
    """One computer pilot: joins the server's game when wanted, flies it, back to the lobby."""

    def __init__(self, tee, name, colour, skill=NORMAL):
        self.tee = tee
        self.side = tee.add_bot(os.urandom(envelope.ID_LEN))
        self.d = duel.Duel(self.side, name, colour, colour)
        self.d.set_ship_i(random.randrange(len(duel.NET_SHIPS)))    # (if players choose)
        self.skill = skill
        self.g = None
        self.touch = 1.0
        self.mem = {}
        self.ctl = (0.0, 0.0, 0.0, False)
        self.react_t = 0.0
        self.burst_t = 0.0
        self.missile_t = 0.0
        self.ecm_t = None
        self.leave_t = None         # no longer wanted: seconds left before it goes

    @property
    def id(self):
        return self.side.id

    def step(self, dt, want, host_id):
        """One frame: in the lobby, join host_id's game if want (else leave it); flying, fly."""
        d = self.d
        if not d.flying:
            d.lobby_step(dt)
            if d.go:                            # START: fly
                self._start()
                return
            if want:
                if d.role == duel.LOBBY:
                    hs = [p for p in d.hosts() if p.id == host_id]
                    if hs:
                        d.join(hs[0])
                elif d.role == duel.JOIN and (d.host_p is None or d.host_p.t >= duel.GONE):
                    d.leave()                   # the server went: look again
            elif d.role != duel.LOBBY:
                d.leave()
            return
        self._fly(dt)

    def _start(self):
        d = self.d
        g = self.g = game.Game(ace.SHIPS)
        g.rules = rules.GameRules(False)
        d.start(g)
        sk = SKILLS[self.skill]
        self.touch = random.uniform(*sk["touch"])
        self.mem = {}
        self.ctl = (0.0, 0.0, 0.0, False)
        self.react_t = 0.0
        self.burst_t = random.uniform(0.0, BURST)
        self.missile_t = (sk["missile"] or 0.0) * 0.25     # (the first sooner: a round is short)
        self.ecm_t = None

    def _fly(self, dt):
        d, g = self.d, self.g
        sk = SKILLS[self.skill]
        missile = False
        if d.frozen():
            pitch, roll, throttle, fire = 0.0, 0.0, 0.0, False
        else:
            self.react_t -= dt
            if self.react_t <= 0:               # a look at the controls (EASY: now and then)
                self.react_t = sk["react"]
                w = sk["wobble"]
                self.mem["err"] = (random.uniform(-w, w), random.uniform(-w, w))
                ctl = None
                if d.mode == duel.CTF and d.rings[0] is not None and g.anchor is not None:
                    ctl = ctf_pilot(g, d, sk, self.touch, self.mem)
                self.ctl = ctl or pilot(g, sk, self.touch, self.mem)
            pitch, roll, throttle, fire = self.ctl
            self.burst_t = (self.burst_t + dt) % BURST
            fire = fire and self.burst_t < sk["duty"] * BURST
            if sk["missile"] is not None:
                self.missile_t -= dt
                if self.missile_t <= 0 and g.locked and g.missiles > 0:
                    missile = True
                    self.missile_t = sk["missile"]
            if sk["ecm"] is not None:
                if any(g._in_ecm_range(o) for o in g.objs):
                    self.ecm_t = sk["ecm"] if self.ecm_t is None else self.ecm_t - dt
                    if self.ecm_t <= 0:
                        g.fire_ecm()
                        self.ecm_t = None
                else:
                    self.ecm_t = None
        g.step(dt, pitch, roll, throttle, fire, missile)
        d.flight_step(g, dt)
        if d.ended is not None:                 # the game is over for us: the lobby again
            d.stop(g)
            self.g = None
            d.set_ship_i(random.randrange(len(duel.NET_SHIPS)))     # another next time

    def close(self):
        if self.d.flying:
            self.d.stop(self.g)
        self.tee.drop_bot(self.side)


class Bots:
    """The server's computer pilots: as many as its duel's cpu_n, at cpu_skill, joining its
    game as far as there is room, a person first."""

    def __init__(self, srv):
        self.srv = srv
        self.bots = []
        self.leaving = []

    def ids(self):
        return set(b.id for b in self.bots + self.leaving)

    def room(self):
        """How many pilots the game has room for: its places, less the people in it or
        asking to join."""
        d = self.srv.duel
        mine = self.ids()
        host_id = self.srv.tee.link.id
        people = [p for p in d.guests if p.id not in mine and p.t < duel.GONE]
        waiting = [p for p in d.lobby() if p.id not in mine and p.role == duel.JOIN
                   and p.target == host_id and p not in d.guests]
        return max(0, d.most_players() - d.seat() - len(people) - len(waiting))

    def step(self, dt):
        srv = self.srv
        d = srv.duel
        n = max(0, min(MAX, getattr(d, "cpu_n", 0))) if srv.on else 0
        skill = getattr(d, "cpu_skill", NORMAL)
        while len(self.bots) < n:
            used = set(b.d.name for b in self.bots + self.leaving)
            i = next(k for k in range(len(NAMES)) if PREFIX + NAMES[k] not in used)
            self.bots.append(Bot(srv.tee, PREFIX + NAMES[i], COLOURS[i], skill))
        while len(self.bots) > n and not self.bots[-1].d.flying:
            b = self.bots.pop()
            b.leave_t = LEAVE_FOR
            self.leaving.append(b)
        room = self.room()                  # (a person first)
        want = n if d.flying else (n if n < room else max(0, room - 1))   # (one place open)
        host_id = srv.tee.link.id
        for i, b in enumerate(self.bots):
            if not b.d.flying:
                b.skill = skill
            b.step(dt, i < want, host_id)
        for b in list(self.leaving):
            b.step(dt, False, host_id)
            b.leave_t -= dt
            if b.leave_t <= 0 and not b.d.flying:
                b.close()
                self.leaving.remove(b)

    def fill(self):
        """START: the pilots wanted but kept out of the lobby's last place take what is
        free (the server adds them to its guests at once; they hear START as joined)."""
        srv = self.srv
        d = srv.duel
        host_id = srv.tee.link.id
        in_game = set(p.id for p in d.guests)
        free = d.most_players() - d.seat() - sum(1 for p in d.guests if p.t < duel.GONE)
        joined = sum(1 for b in self.bots if b.id in in_game)
        for b in self.bots:
            if free <= 0 or joined >= len(self.bots):
                break
            if b.id in in_game or b.d.flying:
                continue
            p = d.players.get(b.id)                 # the server has heard it
            h = b.d.players.get(host_id)            # and it the server
            if p is None or h is None or p.t >= duel.GONE:
                continue
            b.d.join(h)
            d.guests.append(p)
            free -= 1
            joined += 1

    def close(self):
        for b in self.bots + self.leaving:
            b.close()
        self.bots, self.leaving = [], []
