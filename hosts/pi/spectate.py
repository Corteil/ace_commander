"""The spectator (plans/SPECTATOR.md, build 178; Brian, 2026-11-28: "plan for a server ...
all players ... follow mode, plus over all window", "Don't want to increase the badges
payload, pi and pc only build", "also need to track misules").

It watches a multiplayer game with no ship and no slot. Everything it needs is already
broadcast:
- HELLO and START: who is in, names, colours, teams, the mode and the options.
- POSE: where each player is.
- NPCS: the host's pirates.
- STATE: scores, time, flags, the convoy and the station.
- MISSILE and GONE: missiles.
- KILLED: kills.

It **never sends**, so the players' games can't change, and it plays with any 0.8 player.
Here is only what is going on, in world coordinates, kept for the views (follow, overall,
the map, the scoreboard). Nothing is drawn here.

It reads `duel.py`'s packet formats and constants but not its methods: `Duel` assumes it has
a slot and a ship. The badges carry none of this (hosts/ isn't in their tarball).

Missiles: after the launch, only the target's game flies a missile (duel._hear_missile).
So the spectator flies its own copy from MISSILE's start and direction, with the game's
homing (game.py: at a player 1100 a second, turning 2.2 a second, for 12 s; at the host's
ships PMISSILE_SPEED, 3.0, 8 s), at the target as the poses show it. GONE ends it.
"""
import importlib
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.basename(REPO)            # the game's package (as run.py)
for _p in (HERE, os.path.dirname(REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

duel = importlib.import_module(PKG + ".duel")
game = importlib.import_module(PKG + ".game")
field = importlib.import_module(PKG + ".field")
netplay = importlib.import_module(PKG + ".netplay")
import tally                            # noqa: E402  (build 208: the results)
tally.SPEED_K = game.SPEED_K            # (a pose's speed in world units a second)

FEED_LEN = 8                # kill feed lines kept
FEED_FOR = 12.0             # seconds a feed line stays
BOOM_FOR = 1.5              # seconds an explosion is kept for the views
BOOM_SHIP, BOOM_NPC, BOOM_MISSILE = 20, 16, 8   # its dots (duel.py: 8 + 2 x explosions, 8)
HIT_NEAR = 600.0            # GONE "hit": the copy this near the target is a hit, else MISSED
SHOT_SPARE = 3.0            # a missile copy past its life is kept this long for its GONE
K16 = 1.0 / 16384
TURN_MAX = 4.0              # rad/s: a turn rate worked out from two poses is held to this
TURN_GAP = 0.4              # poses further apart than this (lost ones) give no turn rate
SMOOTH = 6.0               # 1/s: the drawn copy (dpos, dm) catches the predicted pose up
SNAP = 900.0                # further off than this (a respawn): the drawn copy jumps
_HELLO_SIZE = struct.calcsize(duel.FMT)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _turn_rate(old, new, gap):
    """The turn (a world axis times rad/s) from axes old to new over gap seconds: half the
    sum of each old axis crossed with its new one, which is the axis times the angle for
    small turns."""
    if not 0.01 < gap < TURN_GAP:
        return (0.0, 0.0, 0.0)
    w = [0.0, 0.0, 0.0]
    for i in (0, 3, 6):
        c = _cross(old[i:i + 3], new[i:i + 3])
        for k in range(3):
            w[k] += c[k]
    k = 0.5 / gap
    w = [x * k for x in w]
    n = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
    if n > TURN_MAX:
        w = [x * TURN_MAX / n for x in w]
    return tuple(w)


def _turn(m, w, dt):
    """Turn axes m by turn rate w for dt (each axis v += w x v dt, then squared up)."""
    if not (w[0] or w[1] or w[2]):
        return
    for i in (0, 3, 6):
        c = _cross(w, m[i:i + 3])
        for k in range(3):
            m[i + k] += c[k] * dt
    game._ortho(m)


def _smooth(p, dt):
    """Ease the drawn copy (dpos, dm) after the predicted pose: a new pose that disagrees
    with the prediction slides the ship there instead of making it jump."""
    if p.dpos is None or math.dist(p.dpos, p.pos) > SNAP:
        p.dpos = p.pos
        p.dm[:] = p.m
        return
    k = 1.0 - math.exp(-SMOOTH * dt)
    p.dpos = tuple(a + (b - a) * k for a, b in zip(p.dpos, p.pos))
    dm = p.dm
    for i in range(9):
        dm[i] += (p.m[i] - dm[i]) * k
    game._ortho(dm)


class Seen:
    """A player as heard: in the lobby, and in the watched game their slot and ship."""

    def __init__(self, ident):
        self.id = ident
        self.name = "?"
        self.colour = 0
        self.laser = duel.LASER_STANDARD
        self.ship_i = 0                 # their ship (duel.NET_SHIPS, build 240)
        self.teamopt = 0
        self.rounds = duel.ROUNDS
        self.role = duel.LOBBY
        self.mode = duel.DUEL
        self.target = duel.NO_ID
        self.guests = ()
        self.teams = (0, 1, 0, 1)
        self.opts = 0
        self.lives = 0
        self.defend_colour = duel.DEFEND_COLOUR
        self.t = 0.0                # seconds since last heard (any packet)
        self.dead_t = 0.0           # seconds dead (0 while flying): DESTROYED shows a second
        self.slot = None            # in the watched game
        self.pos = None             # world (x, y, z), carried on between poses
        self.m = [0.0] * 9          # side, roof, nose
        self.m_pose = None          # the axes as the last pose gave them (for the turn rate)
        self.turn = (0.0, 0.0, 0.0)  # turn rate (rad/s, a world axis), from the last two poses
        self.dpos = None            # the drawn copy: eased after pos and m, so no jumps
        self.dm = [0.0] * 9
        self.speed = 0
        self.flags = 0
        self.pose_t = 99.0          # seconds since the last pose
        self.last_seq = None
        self.shots = None           # the last pose's shot count (0-7, build 220)
        self.kills = 0
        self.deaths = 0

    @property
    def dead(self):
        return bool(self.flags & netplay.DEAD)

    @property
    def firing(self):
        return bool(self.flags & netplay.FIRING)

    def live(self):
        """In view: a pose lately (duel.LOST)."""
        return self.pos is not None and self.pose_t < duel.LOST


class Npc:
    """One of the host's ships (a pirate) from NPCS."""

    def __init__(self, ident, typ):
        self.id = ident
        self.type = typ
        self.name = game.PIRATES[typ] if typ < len(game.PIRATES) else "?"
        self.pos = (0.0, 0.0, 0.0)
        self.m = [0.0] * 9
        self.speed = 0
        self.firing = False
        self.t = 0.0


class Shot:
    """A missile in flight, flown here (a copy)."""

    def __init__(self, shooter, n, target, pos, nose):
        self.shooter = shooter      # its shooter's slot
        self.n = n
        self.target = target        # ("p", slot) or ("n", npc id; 0 the convoy)
        self.pos = pos
        self.m = [0.0] * 9
        game._look(self.m, *game._unit(*nose))
        at_player = target[0] == "p"
        self.speed = game.MISSILE_SPEED if at_player else game.PMISSILE_SPEED
        self.turn = 2.2 if at_player else 3.0
        self.life = 12.0 if at_player else 8.0


class Spectator:
    def __init__(self, link):
        self.link = link
        self.players = {}           # id -> Seen, everyone heard lately
        self.host_id = None         # the game we watch (its host's id), None: the first to fly
        self.want = None            # the host asked for (watch())
        self.flying = False
        self.ended = None           # why the watched game ended (shown, then back to the list)
        self.roster = {}            # slot -> Seen
        self.npcs = {}              # id -> Npc
        self.shots = {}             # (shooter slot, number) -> Shot
        self.seen_shots = []
        self.seen_kills = []
        self.booms = []             # [x, y, z, seconds, dots] (dots: how big, as game._boom's n)
        self.feed = []              # [text, seconds]
        self.tally = None           # this round's counts (tally.Tally), while flying (build 208)
        self.game_tally = None      # the game's, the rounds summed
        self.round_results = None   # [tally.Line] once a round is over, till the next starts
        self.game_so_far = {}       # slot -> tally.Line: the game's totals so far (build 217)
        self.game_results = None    # [tally.Line] once the game is over (kept after it ends)
        self.results_t = 0.0        # seconds since the game's results were made
        self._game_reset()

    def _game_reset(self):
        self.mode = duel.DUEL
        self.lives = 0
        self.defend_colour = duel.DEFEND_COLOUR
        self.station_i = 0
        self.host_slot = 0          # the host's slot: always 0
        self.served = False         # a server's game: slot 0 (the server) has no ship, players 1 on
        self.time_limit = 0.0
        self.rounds = duel.ROUNDS
        self.wins = [0] * duel.MAX_SLOTS
        self.final = False
        self.match = 0
        self.result = 0
        self.mtime = 0.0
        self.field_size = 0         # NORMAL or DENSE (build 227: duel.FIELD_NAMES)
        self.kills_to_win = duel.FFA_WIN    # free for all's KILLS TO WIN (build 279)
        self.ring_dist = int(duel.RING_Z)   # the host's RINGS (builds 261-262: duel.ring_from)
        self.host_ship = 0          # the host's SHIP for everyone (build 243; 0: their own)
        self.host_ship2 = 0         # and team 1's in a teamed mode (build 245)
        self.field_seed = 0         # Capture Flag's rocks (build 224): the host's seed, and the
        self.field = []             # field made from it (field.Rock each)
        self.scores = [0] * duel.MAX_SLOTS
        self.team = [0, 0]
        self.carrier = [duel.NOBODY, duel.NOBODY]
        self.hp = 255
        self.docked = 0
        self.shield = 255
        self.state_seen = False
        self.lives_lost = [0] * duel.MAX_SLOTS

    # ---- choosing a game ------------------------------------------------------------

    def games(self):
        """The games heard: (host id, host name, mode, players, flying), hosts by name."""
        out = []
        for p in self.players.values():
            if p.t >= duel.GONE:
                continue
            if p.role in (duel.HOST, duel.SERVER) or (p.role == duel.FLYING and p.target == p.id):
                k = 0 if p.teamopt & duel.SERVED else 1
                out.append((p.id, p.name, p.mode, k + len(p.guests), p.role == duel.FLYING))
        out.sort(key=lambda e: (e[1], e[0]))
        return out

    def watch(self, host_id=None):
        """Watch the game hosted by host_id (None: whichever starts flying first)."""
        self._stop()
        self.want = host_id
        self.ended = None

    def _stop(self):
        self.flying = False
        self.host_id = None
        self.roster = {}
        self.npcs = {}
        self.shots = {}
        self.seen_shots = []
        self.seen_kills = []
        for p in self.players.values():
            p.slot = None
        self._game_reset()

    def _begin(self, host, guests, mode, teams, lives, served=False):
        """The watched game is flying: slot 0 the host, then the guests in order (1 on); a
        server's game (build 184): the server, heard, has no ship."""
        self.flying = True
        self.host_id = host.id
        self.mode = mode
        self.lives = lives
        self.defend_colour = host.defend_colour
        self.station_i = (host.opts >> 6) & 3       # duel._take_options
        times = duel.mode_times(mode)               # the host's TIME (the convoy's trip)
        self.time_limit = times[min(len(times) - 1, (host.opts >> 3) & 3)]
        self.rounds = getattr(host, "rounds", duel.ROUNDS)
        self.teams = [t & 1 for t in teams]
        self.field = (field.make(self.field_seed, self.field_size, int(self.ring_z()))
                      if mode == duel.CTF and self.field_size != duel.FIELD_NONE else [])
        self.served = served
        self.roster = {} if served else {0: host}
        host.slot = 0               # (a server: heard, no ship, so not in the roster)
        for i, gid in enumerate(guests):
            p = self.players.get(gid)
            if p is None:
                p = self.players[gid] = Seen(gid)
            p.slot = i + 1
            self.roster[i + 1] = p
        for p in self.roster.values():
            p.kills = p.deaths = 0
            p.last_seq = None
            p.shots = None
        self.game_tally = tally.Tally(mode)
        self.round_results = self.game_results = None
        self.game_so_far = {}
        self._new_round()
        self.say("WATCHING " + host.name + ": " + duel.MODE_NAMES[mode])

    # ---- the results (build 208) ------------------------------------------------------

    def _new_round(self):
        """A round starts: a fresh Tally with everyone in it."""
        self.tally = tally.Tally(self.mode)
        self.round_results = None
        for s, p in self.roster.items():
            self.tally.player(s, p.name, self.team_of(s))

    def _round_over(self):
        """The host's STATE says the round is over: its results, and the game's so far
        (the game's results too when it was the last round)."""
        t = self.tally
        if t is None:
            return
        guarded = duel.GUARDED[self.mode]
        t.end(self.result == 1 if guarded else None)    # (1: team 0, the defenders, won)
        self.round_results = self._dress(t.results())
        self.game_tally.add(t)
        self.game_so_far = {l.slot: l for l in self.game_tally.results()}    # (build 217)
        if self.final:
            self.game_results = self._dress(self.game_tally.results())
            self.results_t = 0.0

    def _dress(self, lines):
        """Each line's colour and number as shown now (kept after the game ends)."""
        for l in lines:
            p = self.roster.get(l.slot)
            l.rgb = self.rgb_of(p) if p is not None else (1, 1, 1)
            l.number = l.slot if self.served else l.slot + 1
        return lines

    def final_shown(self):
        """The game's full results are due: FINAL_DELAY after the last round ended (its
        kills and deaths till then). Brian: "10 delay at the end of the last round then the
        results"."""
        return self.game_results is not None and self.results_t >= tally.FINAL_DELAY

    def _near_guarded(self, pos):
        c = self.convoy_pos()
        return c is not None and math.dist(c, pos) < tally.GUARD_R

    def _end(self, why):
        self.say(why)
        self.ended = why
        want = self.want
        self._stop()
        self.want = want

    def team_of(self, slot):
        return self.teams[slot] & 1 if duel.TEAMED[self.mode] and slot < len(self.teams) else 0

    def team_rgb(self, t):
        if duel.RAIDED[self.mode]:
            return duel.raid_rgb(self.defend_colour, t)
        return duel.TEAM_RGB[t]

    def ship_of(self, p):
        """A player's ship (duel.NET_SHIPS number): the host's for everyone, else their own."""
        h = self.host_ship2 if self.team_of(p.slot or 0) else self.host_ship   # (build 245)
        return h - 1 if h else getattr(p, "ship_i", 0)

    def rgb_of(self, p):
        """How a player's ship is drawn: its team's colour, or its owner's paint (duel._rgb)."""
        if duel.TEAMED[self.mode] and p.slot is not None:
            return self.team_rgb(self.team_of(p.slot))
        return duel.colour_rgb(p.colour)

    # ---- each frame -----------------------------------------------------------------

    def step(self, dt):
        """Hear everything waiting, then carry the ships and missiles on by dt."""
        for p in self.players.values():
            p.t += dt
            p.pose_t += dt
        if self.game_results is not None:
            self.results_t += dt
        self._hear()
        if self.flying:
            host = self.players.get(self.host_id)  # (a server isn't in the roster)
            if host is None or host.t >= duel.GONE_END:
                self._end("HOST LOST")
                return
            for s, p in list(self.roster.items()):
                if s and p.t >= duel.GONE_END:
                    self._drop(p, "LOST")
            self.mtime += dt
            for p in self.roster.values():
                p.dead_t = p.dead_t + dt if p.dead else 0.0
                if p.live() and not p.dead:
                    _turn(p.m, p.turn, dt)
                    self._move(p.pos, p.m, p.speed * game.SPEED_K * dt, p)
                    _smooth(p, dt)
            for k in list(self.npcs):
                n = self.npcs[k]
                n.t += dt
                if n.t >= duel.NPC_GONE:
                    del self.npcs[k]
                else:
                    self._move(n.pos, n.m, n.speed * game.SPEED_K * dt, n)
            self._fly_shots(dt)
            if self.tally is not None and not self.result:
                alive = set(s for s, p in self.roster.items() if p.live() and not p.dead)
                firing = set(s for s, p in self.roster.items() if p.live() and p.firing)
                speeds = dict((s, p.speed) for s, p in self.roster.items() if s in alive)
                self.tally.tick(dt, alive, firing, speeds)
        self.booms = [b for b in self.booms if b[3] < BOOM_FOR]
        for b in self.booms:
            b[3] += dt
        self.feed = [f for f in self.feed if f[1] < FEED_FOR][-FEED_LEN:]
        for f in self.feed:
            f[1] += dt

    @staticmethod
    def _move(pos, m, d, o):
        o.pos = (pos[0] + m[6] * d, pos[1] + m[7] * d, pos[2] + m[8] * d)

    def say(self, text):
        self.feed.append([text, 0.0])
        self.feed = self.feed[-FEED_LEN:]

    def _name(self, slot):
        if slot == duel.NPC_SRC:
            return "PIRATES"
        p = self.roster.get(slot)
        return p.name if p is not None else "?"

    # ---- hearing --------------------------------------------------------------------

    def _hear(self):
        while True:
            host, msg = self.link.recv()
            if msg is None:
                return
            if len(msg) < 4 or bytes(msg[0:2]) != netplay.MAGIC:
                continue
            hid = bytes(host)
            kind = msg[2]
            if kind == netplay.POSE:
                self._hear_pose(hid, msg)
            elif kind in (duel.HELLO, duel.START_PKT, duel.END_PKT):
                if len(msg) >= _HELLO_SIZE:
                    self._hear_hello(hid, kind, msg)
            elif kind >= duel.HIT_PKT:
                p = self.players.get(hid)
                if self.flying and p is not None and p.slot is not None:
                    p.t = 0.0
                    self._hear_game(p, kind, msg)

    def _hear_hello(self, hid, kind, msg):
        (_, _, role, colour, mode, target, name, ids, pref, opts,
         teams, opts2, dcol, topt, rounds, laser, _copt, fseed, dev, ship,
         _hlaser, hship, hship2) = struct.unpack_from(duel.FMT, msg, 0)
        if role == duel.REJOIN:     # (build 265: a JOIN asking to go back in)
            role = duel.JOIN
        p = self.players.get(hid)
        if p is None:
            p = self.players[hid] = Seen(hid)
        p.t = 0.0
        p.name = bytes(name).decode("ascii", "replace").strip() or "?"
        p.colour = colour
        p.laser = laser                 # their laser colour (build 182)
        p.ship_i = ship if ship < len(duel.NET_SHIPS) else 0    # their ship (build 240)
        guests = tuple(bytes(ids[i:i + 6]) for i in range(0, 6 * duel.MAX_PLAYERS, 6)
                       if bytes(ids[i:i + 6]) != duel.NO_ID)
        p.teamopt = topt
        served = bool(topt & duel.SERVED)   # a server's game: the guests are slots 0-3
        if kind == duel.END_PKT:
            if self.flying and p.slot is not None:
                self._drop(p, "LEFT")
            return
        if kind == duel.START_PKT:
            p.role, p.mode, p.guests, p.target = duel.FLYING, mode, guests, hid
            p.teams, p.lives, p.opts, p.defend_colour = tuple(bytes(teams)), opts2, opts, dcol & 1
            p.rounds = rounds
            if not self.flying and self.want in (None, hid):
                self.host_ship = hship if hship <= len(duel.NET_SHIPS) else 0  # (build 243)
                self.host_ship2 = hship2 if hship2 <= len(duel.NET_SHIPS) else 0   # (245)
                self.field_seed = fseed
                self.field_size = (dev >> duel.FIELD_SHIFT) & 3
                self.ring_dist = self._ring_heard(dev, _copt)
                self.kills_to_win = duel.kills_from(_copt)  # (free for all's, build 279)
                self._begin(p, guests, mode, bytes(teams), opts2, served)
            return
        p.role, p.mode, p.target = role, mode, bytes(target)
        p.guests = guests if role in (duel.HOST, duel.FLYING, duel.SERVER) else ()
        if role in (duel.HOST, duel.FLYING, duel.SERVER):
            p.teams, p.opts, p.lives = tuple(bytes(teams)), opts, opts2
            p.defend_colour = dcol & 1
            p.rounds = rounds
        hosting_flight = role == duel.FLYING and p.target == hid
        if self.flying:
            if hid == self.host_id and not hosting_flight:
                self._end("GAME OVER: " + p.name + " LEFT")     # the host is back in the lobby
            elif (p.slot is not None and p.slot != self.host_slot and role != duel.FLYING
                  and not (role == duel.JOIN and p.target == self.host_id)):
                self._drop(p, "LEFT")   # (a JOIN from before START isn't leaving)
            elif p.slot is None and role == duel.FLYING and p.target == self.host_id:
                self._readmit(p)        # let back in part-way (build 265)
        elif hosting_flight and self.want in (None, hid):
            self.host_ship = hship if hship <= len(duel.NET_SHIPS) else 0
            self.host_ship2 = hship2 if hship2 <= len(duel.NET_SHIPS) else 0
            self.field_seed = fseed
            self.field_size = (dev >> duel.FIELD_SHIFT) & 3     # (a FLYING host says its game's)
            self.ring_dist = self._ring_heard(dev, _copt)
            self.kills_to_win = duel.kills_from(_copt)  # (free for all's, build 279)
            self._begin(p, guests, mode, bytes(teams), opts2, served)  # arrived mid-game

    def _readmit(self, p):
        """p left the game part-way and the server let it back in (build 265, duel's
        REJOIN): its old slot again, from the host's list of guests."""
        h = self.players.get(self.host_id)
        ids = list(getattr(h, "guests", ()) or ())
        if p.id not in ids:
            return
        slot = ids.index(p.id) + 1
        if slot in self.roster:
            return
        p.slot = slot
        self.roster[slot] = p
        p.last_seq = None
        p.shots = None
        if self.tally is not None:
            self.tally.player(slot, p.name, self.team_of(slot))
        self.say(p.name + " REJOINED")

    def _drop(self, p, word):
        if p.slot == self.host_slot:
            self._end("GAME OVER: HOST " + word)
            return
        if self.roster.get(p.slot) is p:
            del self.roster[p.slot]
            self.say(p.name + " " + word)
        p.slot = None

    def _hear_pose(self, hid, msg):
        p = self.players.get(hid)
        if not self.flying or p is None or p.slot is None:
            return
        p.t = 0.0
        mi = [0] * 9
        r = netplay.read_pose_i(msg, mi)
        if r is None:
            return
        seq = r[1]
        if p.last_seq is not None and not netplay.newer(seq, p.last_seq):
            return
        # the time between this pose and the last as sent (the sender counts SEND_HZ a
        # second), not as heard: poses that arrive bunched up still give the right turn rate
        gap = ((seq - p.last_seq) & 0xFFFF) / float(duel.SEND_HZ) if p.last_seq is not None else 0.0
        p.last_seq = seq
        was_dead = p.dead
        p.pos = (float(r[2]), float(r[3]), float(r[4]))
        new = [x * K16 for x in mi]
        old = p.m_pose
        if old is not None and not was_dead:      # averaged with the last: steadier
            w = _turn_rate(old, new, gap)
            p.turn = tuple((a + b) * 0.5 for a, b in zip(p.turn, w))
        else:
            p.turn = (0.0, 0.0, 0.0)
        p.m_pose = new
        p.m[:] = new
        p.speed, p.flags = r[5], r[6]
        p.pose_t = 0.0
        n = (r[6] & netplay.SHOTS) >> netplay.SHOT_SHIFT     # the shots since the last pose
        if p.shots is not None and self.tally is not None and not self.result:
            self.tally.shots(p.slot, (n - p.shots) & 7)
        p.shots = n
        if p.dead and not was_dead:
            self.booms.append([p.pos[0], p.pos[1], p.pos[2], 0.0, BOOM_SHIP])
            # (a duel sends KILLED and the host's STATE since build 182, like every mode)

    def _hear_game(self, p, kind, msg):
        if kind == duel.MISSILE_PKT and len(msg) >= struct.calcsize(duel.MISSILE_FMT):
            _, _, n, to, x, y, z, nx, ny, nz = struct.unpack_from(duel.MISSILE_FMT, msg, 0)
            key = (p.slot, n)
            if key in self.seen_shots:
                return
            self.seen_shots = (self.seen_shots + [key])[-32:]
            target = ("n", to & 0x7F) if to & duel.NPC_BIT else ("p", to)
            self.shots[key] = Shot(p.slot, n, target, (x * 0.25, y * 0.25, z * 0.25),
                                   (nx * K16, ny * K16, nz * K16))
            self.say(p.name + " > " + self._target_name(target) + ": MISSILE")
            if self.tally is not None:
                self.tally.missile(p.slot, target)
        elif kind == duel.GONE_PKT and len(msg) >= struct.calcsize(duel.GONE_FMT):
            _, _, n, why, whose = struct.unpack_from(duel.GONE_FMT, msg, 0)
            s = self.shots.pop((whose, n), None)
            if s is None:
                return
            tp = self._target_pos(s.target)
            near = tp is not None and math.dist(tp, s.pos) < HIT_NEAR and why != duel.GONE_ROCK
            if why == duel.GONE_ECM:
                word = "ECM"
            elif why == duel.GONE_ROCK:     # into a rock of Capture Flag's field (build 224)
                word = "ROCK"
            else:
                word = "HIT" if near else "MISSED"
            self.booms.append([s.pos[0], s.pos[1], s.pos[2], 0.0, BOOM_MISSILE])
            self.say(self._name(s.shooter) + " > " + self._target_name(s.target) + ": " + word)
            if self.tally is not None:
                self.tally.gone(s.shooter, s.target, why, near)
        elif kind == duel.KILLED_PKT and len(msg) >= struct.calcsize(duel.KILLED_FMT):
            _, _, by, no = struct.unpack_from(duel.KILLED_FMT, msg, 0)
            key = (p.slot, no)
            if key in self.seen_kills:
                return
            self.seen_kills = (self.seen_kills + [key])[-32:]
            p.deaths += 1
            if self.tally is not None:
                self.tally.kill(p.slot, by, p.speed)
            if self.lives and p.slot < duel.MAX_SLOTS:     # every mode (build 182)
                self.lives_lost[p.slot] += 1
            killer = self.roster.get(by)
            if killer is not None and killer is not p:
                killer.kills += 1
                self.say(killer.name + " > " + p.name)
            elif by == duel.NPC_SRC:
                self.say("PIRATES > " + p.name)
            elif by == duel.DQ_SRC:     # left DENSE's sphere (build 231)
                self.say(p.name + " LEFT THE FIELD")
            else:
                self.say(p.name + " DESTROYED")
        elif kind == duel.HIT_PKT and len(msg) >= struct.calcsize(duel.HIT_FMT):
            _, _, to, src, _ = struct.unpack_from(duel.HIT_FMT, msg, 0)
            if self.tally is not None:
                self.tally.hit(to, src)
        elif kind == duel.NPC_HIT_PKT and len(msg) >= struct.calcsize(duel.NPC_HIT_FMT):
            _, _, n, _ = struct.unpack_from(duel.NPC_HIT_FMT, msg, 0)
            if self.tally is not None:
                self.tally.npc_hit(p.slot, n)
        elif kind == duel.STATE_PKT and p.slot == self.host_slot and len(msg) >= struct.calcsize(duel.STATE_FMT):
            v = struct.unpack_from(duel.STATE_FMT, msg, 0)
            match = v[2]
            if self.state_seen and match < self.match and self.match - match < 128:
                return                      # an old STATE
            new_round = self.state_seen and match != self.match
            if new_round:
                self.say("ROUND %d" % (match + 1))
                self.shots = {}
                self.lives_lost = [0] * duel.MAX_SLOTS
                self._new_round()
            was_result = self.result
            n = duel.MAX_SLOTS
            if self.tally is not None and not new_round and self.state_seen:
                self.tally.flags(self.carrier, list(v[7 + n:9 + n]), self.team,
                                 list(v[5 + n:7 + n]))
            self.state_seen = True
            self.match, self.result = match, v[3]
            self.mtime = v[4] / 10.0
            self.scores = list(v[5:5 + n])
            if self.tally is not None:
                self.tally.host_scores(self.scores)
            self.team = list(v[5 + n:7 + n])
            self.carrier = list(v[7 + n:9 + n])
            self.hp, self.docked, self.shield = v[9 + n], v[10 + n], v[11 + n]
            self.wins, self.final = list(v[12 + n:12 + 2 * n]), bool(v[12 + 2 * n])
            if self.result and (not was_result or new_round):
                self._round_over()
        elif kind == duel.NPCS_PKT and p.slot == self.host_slot:
            self._hear_npcs(msg)

    def _hear_npcs(self, msg):
        hs = duel.NPCS_HEAD_SIZE
        if len(msg) < hs:
            return
        n = msg[3]
        if len(msg) < hs + n * duel.NPC_SIZE:
            return
        for i in range(n):
            v = struct.unpack_from(duel.NPC_FMT, msg, hs + i * duel.NPC_SIZE)
            ident, typ, flags, speed = v[0], v[1], v[2], v[3]
            if flags & (netplay.DEAD | duel.DOCKED):
                o = self.npcs.pop(ident, None)
                if o is not None and not flags & duel.DOCKED:
                    self.booms.append([o.pos[0], o.pos[1], o.pos[2], 0.0, BOOM_NPC])
                    if self.tally is not None:
                        self.tally.npc_down(ident, self._near_guarded(o.pos))
                continue
            o = self.npcs.get(ident)
            if o is None or o.type != typ:
                o = self.npcs[ident] = Npc(ident, typ)
            m = o.m
            m[6], m[7], m[8] = v[7] * K16, v[8] * K16, v[9] * K16
            m[3], m[4], m[5] = v[10] * K16, v[11] * K16, v[12] * K16
            m[0] = m[4] * m[8] - m[5] * m[7]
            m[1] = m[5] * m[6] - m[3] * m[8]
            m[2] = m[3] * m[7] - m[4] * m[6]
            o.pos = (v[4] * 8.0, v[5] * 8.0, v[6] * 8.0)
            o.speed = speed
            o.firing = bool(flags & netplay.FIRING)
            o.t = 0.0

    # ---- missiles -------------------------------------------------------------------

    def _target_name(self, target):
        k, i = target
        if k == "p":
            return self._name(i)
        if i == 0:
            return "STATION" if duel.STATIONED[self.mode] else "CONVOY"
        return "PIRATE"

    def _target_pos(self, target):
        k, i = target
        if k == "p":
            p = self.roster.get(i)
            return p.pos if p is not None and p.live() else None
        if i == 0:
            return self.convoy_pos()
        n = self.npcs.get(i)
        return n.pos if n is not None else None

    def _fly_shots(self, dt):
        for key in list(self.shots):
            s = self.shots[key]
            s.life -= dt
            if s.life < -SHOT_SPARE:
                del self.shots[key]         # its GONE was lost
                continue
            if s.life <= 0:
                continue                    # spent: waits for GONE where it is
            tp = self._target_pos(s.target)
            if tp is not None:
                dx, dy, dz = tp[0] - s.pos[0], tp[1] - s.pos[1], tp[2] - s.pos[2]
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                if d > 1.0:
                    game._turn(s.m, dx / d, dy / d, dz / d, s.turn * dt)
            v = s.speed * dt
            s.pos = (s.pos[0] + s.m[6] * v, s.pos[1] + s.m[7] * v, s.pos[2] + s.m[8] * v)

    # ---- the arena's marks ----------------------------------------------------------

    def convoy_pos(self):
        """The convoy (or the station) in the world, or None in modes without one."""
        if not duel.GUARDED[self.mode]:
            return None
        if duel.STATIONED[self.mode]:
            return (0.0, 0.0, 0.0)
        return (0.0, 0.0, duel.convoy_z(self.mtime, self.time_limit or duel.CONVOY_TIME))

    def ring_z(self):
        """How far each Capture Flag ring is from the middle (the host's RINGS, build 261)."""
        return float(self.ring_dist)

    @staticmethod
    def _ring_heard(dev, copt):
        return duel.ring_from((dev >> duel.RINGS_SHIFT) & 3,
                              ((copt >> duel.COPT_RING_SHIFT) & 7) | (8 if dev & duel.DEV_RING_HI else 0))

    def marks(self):
        """What else is in the arena: [(kind, (x, y, z), rgb)]: rings, the convoy, stations."""
        out = []
        if self.mode == duel.CTF:
            for k in (0, 1):
                rgb = duel.TEAM_RGB[k] if self.carrier[k] == duel.NOBODY else duel.TAKEN_RGB
                rz = self.ring_z()
                out.append(("ring", (0.0, 0.0, rz if k else -rz), rgb))
        if duel.GUARDED[self.mode]:
            if duel.STATIONED[self.mode]:
                out.append(("station", (0.0, 0.0, 0.0), (1, 1, 1)))
            else:
                out.append(("convoy", self.convoy_pos(), duel.CONVOY_RGB))
                out.append(("station", (0.0, 0.0, duel.CONVOY_END + 1500.0),
                            (1, 1, 1)))
        return out

    def number(self, p):
        """A player's number as shown: in a server's game the slot (players 1 on, the server
        0); otherwise the slot + 1."""
        return p.slot if self.served else p.slot + 1

    def players_in(self):
        """The watched game's players, by slot."""
        return [self.roster[s] for s in sorted(self.roster)]

    def kills_of(self, p):
        """A player's score: the host's STATE when it has sent one, else counted."""
        if self.state_seen and p.slot is not None and p.slot < duel.MAX_SLOTS:
            return self.scores[p.slot]
        return p.kills
