"""Multiplayer for up to four (duel.py, Brian 2026-11-25): free for all, teams, capture
the flag and the convoy modes, with up to four Games on a pretend radio. Uses the game's
own ship data, so it runs without Elite's files. Proves the rules on a PC only."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PARENT = os.path.dirname(REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, PARENT)
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import cockpit, duel, game, rules
COUNTDOWN = duel.COUNTDOWN
duel.COUNTDOWN = 0.0             # (no 3, 2, 1 here: build 184; tested on its own)
SHIPS = ace_commander.ace.SHIPS
DT = 0.04
fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not cond:
        fails.append(name)


class Air:
    def __init__(self):
        self.links = []
        self.drop = lambda msg: False


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox = air, ident, []
        air.links.append(self)

    def send(self, msg):
        if self.air.drop(msg):
            return
        for l in self.air.links:
            if l is not self:
                l.inbox.append((self.id, bytes(msg)))

    def recv(self):
        if self.inbox:
            host, msg = self.inbox.pop(0)
            return bytearray(host), bytearray(msg)
        return None, None


NAMES = ("ANN", "BEN", "CAT", "DAN", "EVE", "FAY", "GUS", "HAL")   # (build 238: eight)


def flight(seed):
    random.seed(seed)
    g = game.Game(SHIPS)
    g.rules = rules.GameRules(False)
    return g


class Match:
    """n players: the first hosts mode, the rest join in order; all flying."""

    def __init__(self, mode, n, seed=1, teams=None, pirates=True, setup=None, ship_is=None):
        self.air = Air()
        self.d = [duel.Duel(Link(self.air, bytes([2, 0, 0, 0, seed, i + 1])), NAMES[i], i + 1)
                  for i in range(n)]
        for d_, si in zip(self.d, ship_is or ()):  # each player's ship (build 240)
            d_.set_ship_i(si)
        h = self.d[0]
        h.host(mode)
        h.set_pirates(pirates)
        if setup is not None:       # the host's settings, before START (TIME, LIVES, ROUNDS)
            setup(h)
        self.lobby()
        for j in self.d[1:]:
            j.join(j.hosts()[0])
            self.lobby()
        for i, t in enumerate(teams or ()):     # each picks a team in the lobby
            self.d[i].choose_team(t)
        self.lobby()
        assert h.start_game(), h.can_start()
        self.g = [flight(seed * 10 + i) for i in range(n)]
        h.start(self.g[0])
        self.lobby(2)
        for d_, g_ in zip(self.d[1:], self.g[1:]):
            assert d_.go
            d_.start(g_)
        for g_ in self.g:
            g_.speed = 0.0

    def lobby(self, n=8):
        for _ in range(n):
            for d_ in self.d:
                if not d_.flying:
                    d_.lobby_step(DT)

    def fly(self, n, ctl=None):
        """n frames; ctl: {index: (pitch, roll, throttle, fire, missile)}, others sit still."""
        ctl = ctl or {}
        for _ in range(n):
            for i, (d_, g_) in enumerate(zip(self.d, self.g)):
                if not d_.flying:
                    continue
                p, r, t, f, m = ctl.get(i, (0.0, 0.0, -1.0, False, False))
                g_.step(DT, p, r, t, f, m)
                d_.flight_step(g_, DT)


def kind(g, k):
    return [o for o in g.objs if o.kind == k and not o.dead]


def wpos(g):
    return g.world_pose()[:3]


def world_of(g, o):
    return g.world_point(o.x, o.y, o.z)


# ---- four players, free for all ----------------------------------------------------
M = Match(duel.FFA, 4)
M.fly(5)
check("ffa: slots 0-3 in the order they joined", [d_.slot for d_ in M.d] == [0, 1, 2, 3])
check("ffa: each sees the other three", all(len(kind(g_, "player")) == 3 for g_ in M.g),
      str([len(kind(g_, "player")) for g_ in M.g]))
starts = [wpos(g_) for g_ in M.g]
check("ffa: round a circle, FFA_R from the middle",
      all(abs(math.dist(p, (0, 0, 0)) - duel.FFA_R) < 30 for p in starts), str(starts))
check("ffa: everyone starts apart", min(math.dist(a, b) for i, a in enumerate(starts)
                                         for b in starts[i + 1:]) > 4000)
c_seen_by_a = [o for o in kind(M.g[0], "player") if o.label == "CAT"][0]
check("ffa: ships in their owner's paint", c_seen_by_a.rgb == cockpit.ship_rgb(3)
      and not c_seen_by_a.friend)
check("ffa: the HUD line", M.d[1].hud()[0][0] == "KILLS 0  BEST 0/%d" % duel.FFA_WIN, str(M.d[1].hud()))

# A (slot 0, at -z facing +z) and C (slot 2, at +z facing -z) face each other: A's laser hits C
before = M.g[2].shield + M.g[2].hull
M.fly(1, {0: (0.0, 0.0, -1.0, True, False)})
M.fly(2)
check("ffa: A's laser hurts C", M.g[2].shield + M.g[2].hull < before, "%.1f" % before)
check("ffa: C knows it was A", M.d[2].last_by == 0)
M.g[2]._hurt(1000.0)
M.fly(3)
check("ffa: C destroyed by A: the host scores it for A", M.d[0].scores[0] == 1)
check("ffa: everyone has the score", all(d_.scores[0] == 1 for d_ in M.d), str([d_.scores for d_ in M.d]))
check("ffa: B is told", M.g[1].msg == "CAT DESTROYED BY ANN", M.g[1].msg)
check("ffa: A is told", M.g[0].msg == "YOU DESTROYED CAT", M.g[0].msg)
lines = [l[0] for l in M.d[2].over_lines()]
check("ffa: C's end screen: by whom, and coming back", lines[:3] == ["DESTROYED", "BY ANN", "BACK IN 5"],
      str(lines))
check("ffa: C on the end screen doesn't start again (it comes back by itself)",
      not M.d[2].again_by_c())
M.fly(int(duel.RESPAWN / DT) + 3)
check("ffa: C back after RESPAWN, at its start, full energy", not M.g[2].over and M.g[2].hull == 100.0
      and math.dist(wpos(M.g[2]), starts[2]) < 150)
check("ffa: the others see C again", all(any(o.label == "CAT" for o in kind(g_, "player"))
                                         for g_ in (M.g[0], M.g[1], M.g[3])))
# a kill a long while after the last hit is nobody's
M.d[3].last_by_t = 20.0
M.g[3]._hurt(1000.0)
M.fly(3)
check("ffa: killed by nobody: no score", sum(M.d[0].scores) == 1)
# the win: A's tenth
h = M.d[0]
h.scores[0] = duel.FFA_WIN - 1
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
M.g[1]._hurt(1000.0)
M.fly(3)
check("ffa: ten kills wins: everyone sees ANN WINS", all(d_.result == 10 for d_ in M.d)
      and [l[0] for l in M.d[2].over_lines()][0] == "ANN WINS"
      and [l[0] for l in M.d[0].over_lines()][0] == "YOU WIN", str([d_.result for d_ in M.d]))
check("ffa: the end screen shows for everyone", all(d_.showing(g_) for d_, g_ in zip(M.d, M.g)))
M.fly(int(duel.RESULT_FOR / DT) + 5)
check("ffa: then the next match: scores cleared, nobody's result", all(d_.result == 0 and d_.match == 1
                                                                       and sum(d_.scores) == 0 for d_ in M.d),
      str([(d_.result, d_.match, d_.scores) for d_ in M.d]))
check("ffa: everyone back at their start", all(math.dist(wpos(g_), s) < 150 for g_, s in zip(M.g, starts)))

# ---- a guest leaves a game of three: the others carry on; the host leaves: it ends ------
M = Match(duel.FFA, 3, seed=2)
M.fly(5)
M.d[2].stop(M.g[2])
M.fly(2)
check("leave: CAT LEFT; the other two carry on", M.d[0].ended is None and M.d[1].ended is None
      and M.g[0].msg == "CAT LEFT" and len(kind(M.g[0], "player")) == 1, M.g[0].msg)
M.d[0].stop(M.g[0])
M.fly(2)
check("leave: the host leaves: it ends for the guest", M.d[1].ended == "HOST LEFT", str(M.d[1].ended))

# ---- teams: red and blue, no friendly fire -------------------------------------------
M = Match(duel.TEAMS, 4, seed=3)
M.fly(5)
a_sees = {o.label: o for o in kind(M.g[0], "player")}
check("teams: team colours; the teammate is a friend", a_sees["CAT"].rgb == duel.TEAM_RGB[0]
      and a_sees["CAT"].friend and a_sees["BEN"].rgb == duel.TEAM_RGB[1] and not a_sees["BEN"].friend)
check("teams: red at -z, blue at +z", wpos(M.g[0])[2] < 0 and wpos(M.g[2])[2] < 0
      and wpos(M.g[1])[2] > 0 and wpos(M.g[3])[2] > 0)
check("teams: the friend can't be locked", M.g[0]._pick(5.0) is not a_sees["CAT"])
# CAT (red) right in front of ANN: ANN's laser passes by
mate = a_sees["CAT"]
before = M.g[2].hull + M.g[2].shield
M.g[0].set_anchor(wpos(M.g[2])[0], 0.0, wpos(M.g[2])[2] - 600.0, duel.spawn_pose(duel.TEAMS, 0)[3])
M.fly(2)
check("teams: CAT is dead ahead of ANN", abs(mate.x) < 120 and abs(mate.y) < 120 and 0 < mate.z < 900,
      "%.0f %.0f %.0f" % (mate.x, mate.y, mate.z))
M.fly(3, {0: (0.0, 0.0, -1.0, True, False)})
M.fly(2)
check("teams: no friendly fire", M.g[2].hull + M.g[2].shield == before)
M.d[1].last_by, M.d[1].last_by_t = 2, 0.0      # CAT got BEN
M.g[1]._hurt(1000.0)
M.fly(3)
check("teams: a kill scores for the team", all(d_.team == [1, 0] for d_ in M.d), str(M.d[3].team))
check("teams: the HUD line, both teams", [h[0] for h in M.d[3].hud()] == ["RED 1", "BLUE 0"],
      str(M.d[3].hud()))
M.d[3].last_by, M.d[3].last_by_t = 1, 0.0      # BEN got DAN, his own team: nothing
M.g[3]._hurt(1000.0)
M.fly(3)
check("teams: a teammate's kill scores nothing", M.d[0].team == [1, 0])

# ---- FRIENDLY FIRE (build 219): the host's switch, sent in teamopt bit 128 ------------
M = Match(duel.TEAMS, 4, seed=3, setup=lambda h: h.set_ff(True))
M.fly(5)
check("ff: every player's game has it", all(d_.friendly_fire() for d_ in M.d),
      str([d_.friendly_fire() for d_ in M.d]))
a_sees = {o.label: o for o in kind(M.g[0], "player")}
b_sees = {o.label: o for o in kind(M.g[1], "player")}
check("ff: the team-mate isn't a friend (for host and guest)", not a_sees["CAT"].friend
      and not b_sees["DAN"].friend and a_sees["CAT"].rgb == duel.TEAM_RGB[0])
mate = a_sees["CAT"]
before = M.g[2].hull + M.g[2].shield
M.g[0].set_anchor(wpos(M.g[2])[0], 0.0, wpos(M.g[2])[2] - 600.0, duel.spawn_pose(duel.TEAMS, 0)[3])
M.fly(2)
check("ff: the team-mate can be locked", M.g[0]._pick(5.0) is mate)
M.fly(3, {0: (0.0, 0.0, -1.0, True, False)})
M.fly(2)
check("ff: ANN's laser hurts CAT", M.g[2].hull + M.g[2].shield < before)
M.d[0].set_ff(False)
check("ff: off again in the lobby's settings, not in the game flying",
      not M.d[0].teamopt() & duel.FRIENDLY_FIRE and M.d[0].friendly_fire())
M = Match(duel.COOP, 2, seed=5, setup=lambda h: h.set_ff(True))
M.fly(5)
check("ff coop: the other player is a target, the convoy still a friend",
      not kind(M.g[0], "player")[0].friend and kind(M.g[0], "convoy")[0].friend)
M = Match(duel.TEAMS, 2, seed=3)
check("ff: off by default", not any(d_.friendly_fire() for d_ in M.d))

# ---- GAME OVER tunes (build 222): the winner "win", the rest "lose"; a team's side too ---
def one_life(h):
    h.rounds = 1
    h.lives = 1


M = Match(duel.FFA, 3, seed=8, setup=one_life)
M.fly(3)
for g_ in M.g:
    g_.sounds[:] = []
for v in (1, 2):
    M.d[v].last_by, M.d[v].last_by_t = 0, 0.0
    M.g[v]._hurt(1000.0)
    M.fly(3)
check("tunes: the game's over", all(d_.final and d_.result for d_ in M.d), str([d_.result for d_ in M.d]))
check("tunes: ANN's game plays win, the others lose",
      ["win" in g_.sounds for g_ in M.g] == [True, False, False]
      and ["lose" in g_.sounds for g_ in M.g] == [False, True, True], str([g_.sounds for g_ in M.g]))
check("tunes: and once", sum(g_.sounds.count("win") + g_.sounds.count("lose") for g_ in M.g) == 3)
M = Match(duel.TEAMS, 2, seed=9)
M.d[1].wins = [0, 3] + [0] * (duel.MAX_SLOTS - 2)
M.d[0].wins = list(M.d[1].wins)
check("tunes: by team: BLUE won, BEN (blue) wins, ANN (red) loses",
      M.d[1].outcome() == 1 and M.d[0].outcome() == -1)
M.d[0].wins = M.d[1].wins = [2, 2] + [0] * (duel.MAX_SLOTS - 2)
check("tunes: level: a draw", M.d[0].outcome() == 0 and M.d[1].outcome() == 0)

# ---- capture the flag ----------------------------------------------------------------
M = Match(duel.CTF, 2, seed=4)
M.fly(5)
for i, g_ in enumerate(M.g):
    rings = [o for o in kind(g_, "mark") if not o.rock_r]     # (and the rocks: build 224)
    check("ctf %d: two rings, red and blue" % i, sorted(o.rgb for o in rings) == sorted(duel.TEAM_RGB))
check("ctf: each starts behind its own ring", wpos(M.g[0])[2] < -duel.RING_Z and wpos(M.g[1])[2] > duel.RING_Z)
red = [o for o in kind(M.g[1], "mark") if o.rgb == duel.TEAM_RGB[0]][0]
rw = world_of(M.g[1], red)
check("ctf: the red ring where it should be, for BEN", math.dist(rw, (0, 0, -duel.RING_Z)) < 5, str(rw))
o, rgb = M.d[1].compass()
check("ctf: BEN's compass points at the red ring (theirs)", o is M.d[1].rings[0] and rgb == duel.TEAM_RGB[0])


def through(i, z_from, z_to, x=0.0):
    """Player i flies from z_from to z_to (world), level, through whatever is between."""
    g_, d_ = M.g[i], M.d[i]
    nz = 1.0 if z_to > z_from else -1.0
    g_.set_anchor(x, 0.0, z_from, duel._pose(0, 0, 0, 0, 0, nz)[3])
    d_.ring_rel = None
    g_.speed = g_.max_speed
    for _ in range(400):
        M.fly(1, {i: (0.0, 0.0, 1.0, False, False)})
        if (wpos(g_)[2] - z_to) * nz > 0 or M.d[0].result:
            break               # (a match won: everyone held on MATCH OVER, build 187)
    g_.speed = 0.0


through(1, -duel.RING_Z + 400, -duel.RING_Z - 400)
M.fly(3)
check("ctf: BEN flew through the red ring: he has the red flag", all(d_.carrier == [1, duel.NOBODY]
                                                                    for d_ in M.d), str(M.d[0].carrier))
check("ctf: the red ring goes grey for both", all(r.rgb == duel.TAKEN_RGB for r in (M.d[0].rings[0], M.d[1].rings[0])))
check("ctf: BEN is told; ANN is told", M.g[1].msg == "YOU HAVE THE RED FLAG" and M.g[0].msg == "BEN HAS THE RED FLAG",
      "%s / %s" % (M.g[1].msg, M.g[0].msg))
check("ctf: BEN's label shows the flag", [o.label for o in kind(M.g[0], "player")] == ["BEN *FLAG*"])
o, rgb = M.d[1].compass()
check("ctf: carrying, the compass points home (blue)", o is M.d[1].rings[1])
through(1, -duel.RING_Z - 400, -duel.RING_Z + 400)
M.fly(3)
check("ctf: back through the red ring: nothing", M.d[0].carrier == [1, duel.NOBODY] and M.d[0].team == [0, 0])
through(1, duel.RING_Z - 400, duel.RING_Z + 400, x=duel.RING_PASS + 100)
M.fly(3)
check("ctf: past the blue ring, not through it: nothing", M.d[0].team == [0, 0])
through(1, duel.RING_Z - 400, duel.RING_Z + 400)
M.fly(3)
check("ctf: through his own ring with it: blue scores, the flag goes home",
      all(d_.team == [0, 1] and d_.carrier == [duel.NOBODY, duel.NOBODY] for d_ in M.d), str(M.d[1].team))
check("ctf: the red ring red again", M.d[0].rings[0].rgb == duel.TEAM_RGB[0] and M.d[1].rings[0].rgb == duel.TEAM_RGB[0])
check("ctf: told", M.g[1].msg == "YOU CAPTURED THE RED FLAG" and M.g[0].msg == "BEN CAPTURED THE RED FLAG",
      "%s / %s" % (M.g[1].msg, M.g[0].msg))
# ANN (the host) takes the blue flag and is destroyed: it goes home
through(0, duel.RING_Z - 400, duel.RING_Z + 400)
M.fly(3)
check("ctf: the host takes the blue flag", M.d[1].carrier == [duel.NOBODY, 0])
M.g[0]._hurt(1000.0)
M.fly(3)
check("ctf: the carrier destroyed: the flag goes home", all(d_.carrier == [duel.NOBODY, duel.NOBODY]
                                                          for d_ in M.d) and M.g[1].msg == "BLUE FLAG RETURNED",
      M.g[1].msg)
M.fly(int(duel.RESPAWN / DT) + 3)
check("ctf: ANN comes back behind her own ring", wpos(M.g[0])[2] < -duel.RING_Z - 1000 and not M.g[0].over)
check("ctf: the rings are still where they were, for ANN",
      math.dist(world_of(M.g[0], M.d[0].rings[0]), (0, 0, -duel.RING_Z)) < 5)
M.d[0].team[1] = duel.CTF_WIN - 1
through(1, -duel.RING_Z + 400, -duel.RING_Z - 400)
through(1, duel.RING_Z - 400, duel.RING_Z + 400)
M.fly(3)
check("ctf: three captures wins: BLUE TEAM WINS", M.d[0].result == 2
      and M.d[1].over_lines()[0][0] == "BLUE TEAM WINS", str(M.d[0].result))

# ---- the convoy, co-op -----------------------------------------------------------------
duel_wave = duel.WAVE_FIRST
M = Match(duel.COOP, 2, seed=5)
M.fly(5)
ch = kind(M.g[0], "convoy")
cg = [o for o in kind(M.g[1], "npc") if o.net_id == 0]
check("coop: the convoy for both (the host's own; the guest's a copy)", len(ch) == 1 and len(cg) == 1
      and ch[0].bp.name == "CONVOY" and ch[0].friend and cg[0].friend)
check("coop: both agree where it is", math.dist(world_of(M.g[0], ch[0]), world_of(M.g[1], cg[0])) < 5)
check("coop: the station at the end, not named", any(o.bp.name in ("CORIOLIS", "DODO") and not o.label
                                                     for o in kind(M.g[0], "mark")))
check("coop: everyone starts by the convoy", all(math.dist(wpos(g_), world_of(M.g[0], ch[0])) < 2500 for g_ in M.g))
check("coop: the other player is a friend", kind(M.g[0], "player")[0].friend)
check("coop: the convoy can't be hit by its defenders", M.g[0]._pick(5.0) is not ch[0])
check("coop: HUD", M.d[1].hud()[0][0].startswith("CONVOY 100%"), str(M.d[1].hud()))
M.fly(int(duel.WAVE_FIRST / DT) + 5)
check("coop: a wave's first half comes from ahead (build 223)", len(kind(M.g[0], "ship")) == 1
      and all(world_of(M.g[0], o)[2] > duel.convoy_z(M.d[0].mtime) + 4000 for o in kind(M.g[0], "ship")),
      str([world_of(M.g[0], o) for o in kind(M.g[0], "ship")]))
M.fly(int(duel.FLANK_DELAY / DT) + 5)
pir = kind(M.g[0], "ship")
seen = kind(M.g[1], "npc")
check("coop: pirates come (the host's game flies them)", len(pir) >= 2, str(len(pir)))
check("coop: the guest sees them, where they are", len(seen) == len(pir) + 1 and all(
    min(math.dist(world_of(M.g[0], p), world_of(M.g[1], s)) for s in seen) < 120 for p in pir))
check("coop: they're hostile on the guest's radar", all(cockpit.hostile(s) for s in seen if s.net_id))
# the guest shoots one: the host's ship takes it, and scores for the guest
p = pir[0]
s = [o for o in seen if o.net_id == p.net_id][0]
e0 = p.energy
M.d[1].npc_laser(s, 10.0)
M.fly(1)
check("coop: the guest's hit hurts the host's pirate", abs(e0 - p.energy - 10.0) < 0.01, "%.1f %.1f" % (e0, p.energy))
check("coop: it turns on the guest", p.net_prey == 1)
M.d[1].npc_laser(s, 1000.0)
M.fly(3)
check("coop: destroyed: gone for both, the guest's kill", p not in M.g[0].objs and s not in M.g[1].objs
      and M.d[0].scores[1] == 1 and M.d[1].scores[1] == 1, str(M.d[0].scores))
# the pirates attack: the convoy, and the guest, are hurt
M.d[0]._spawn_pirates(M.g[0])
pir = kind(M.g[0], "ship")
for i, o in enumerate(pir):
    o.prey = None
    o.net_prey = "c" if i % 2 == 0 else 1
hp0 = ch[0].energy
hurt = M.g[1].hull + M.g[1].shield
M.fly(int(20 / DT))
check("coop: the pirates hurt the convoy", ch[0].energy < hp0, "%.0f -> %.0f" % (hp0, ch[0].energy))
check("coop: the guest sees the convoy's energy", M.d[1].hp < 255 and abs(M.d[1].hp - M.d[0].hp) <= 2,
      "%d %d" % (M.d[1].hp, M.d[0].hp))
check("coop: the host's pirates hurt the guest", M.g[1].hull + M.g[1].shield < hurt
      and M.d[1].last_by == duel.NPC_SRC, "%.0f -> %.0f" % (hurt, M.g[1].hull + M.g[1].shield))
for o in pir:
    o.prey = None
    o.net_prey = None
M.fly(int(3 / DT))          # (one breaking away from the solid convoy picks after: build 223)
targets = set(o.net_prey for o in pir if not o.dead)
check("coop: the pirates pick for themselves", targets and None not in targets and targets <= {"c", 0, 1},
      str(targets))
# the host is destroyed and comes back: the pirates stay where they were
pir = [o for o in kind(M.g[0], "ship")]
where = [world_of(M.g[0], o) for o in pir]
M.g[0]._hurt(1000.0)
M.fly(int(duel.RESPAWN / DT) + 3)
check("coop: the host back, by the convoy", not M.g[0].over and
      math.dist(wpos(M.g[0]), world_of(M.g[0], kind(M.g[0], "convoy")[0])) < 2500)
check("coop: its pirates kept", all(o in M.g[0].objs or o.dead for o in pir))
# the convoy destroyed: CONVOY LOST
c = kind(M.g[0], "convoy")[0]
for _ in range(3):          # (a hit carries 4096 at most: the convoy has 4500, build 223)
    M.d[1].npc_laser([o for o in kind(M.g[1], "npc") if o.net_id == 0][0], 99999.0)
M.fly(3)
check("coop: a friend's hits don't reach the convoy... but the host's game would take them",
      c.dead and M.d[0].result == 2)
check("coop: CONVOY LOST for both", M.d[1].result == 2 and M.d[1].over_lines()[0][0] == "CONVOY LOST"
      and M.d[1].over_lines()[1][0] == "YOU LOSE")
check("coop: the guest's copy blew up", not [o for o in kind(M.g[1], "npc") if o.net_id == 0])
# arriving wins
M = Match(duel.COOP, 1, seed=6)
check("coop alone: the host can play by itself", M.d[0].flying)
M.d[0].mtime = duel.CONVOY_TIME - 0.1
M.fly(5)
check("coop: the convoy arrives: CONVOY ARRIVED, YOU WIN", M.d[0].result == 1
      and [l[0] for l in M.d[0].over_lines()][:2] == ["CONVOY ARRIVED", "YOU WIN"])

# ---- build 223: the convoy's V, its settings, growing waves, the solid convoy ---------------
poses = [duel.spawn_pose(duel.COOP, k) for k in range(6)]
cz = duel.convoy_z(0)
check("V: the escorts left, right, left... each pair further back and out",
      [p_[0] < 0 for p_ in poses] == [True, False] * 3
      and all(abs(poses[k + 2][0]) > abs(poses[k][0]) and poses[k + 2][2] < poses[k][2] for k in range(4))
      and all(abs(poses[k][0]) == abs(poses[k + 1][0]) and poses[k][2] == poses[k + 1][2] for k in (0, 2, 4)),
      str([p_[:3] for p_ in poses]))
check("V: level with the convoy, behind it, facing the way it goes",
      all(p_[1] == 0.0 and p_[2] < cz and p_[3][6:9] == [0.0, 0.0, 1.0] for p_ in poses))
box = duel.solid_box(duel.convoy_blueprint())
check("V: none inside the convoy (and a ship's size)",
      all(abs(p_[0]) > box[1] + 200 for p_ in poses), str(box))
check("V: comes back in place wherever the convoy is", duel.spawn_pose(duel.COOP, 1, 60.0)[2]
      - duel.spawn_pose(duel.COOP, 1, 0.0)[2] == duel.convoy_z(60.0) - cz)


def hard(h):
    h.step_convoy(1)        # NORMAL -> HARD
    h.step_pmax(-1)         # 6 -> 4


M = Match(duel.COOP, 3, seed=31, setup=hard)
M.fly(5)
check("convoy setting: everyone has HARD and PIRATES MAX 4",
      all(d_.convoy_level == 2 and d_.pirates_max() == 4 for d_ in M.d))
check("convoy setting: HARD's energy", kind(M.g[0], "convoy")[0].max_energy == duel.CONVOY_ENERGIES[2])
h = M.d[0]
sizes = []
for w in range(4):          # each wave: one a player, then one more, up to PIRATES MAX
    for o in list(h.npcs.values()):
        o.dead = True
        M.g[0].objs.remove(o)
    h.npcs.clear()
    h._spawn_pirates(M.g[0])
    lead = len(h.npcs)
    h._flankers(M.g[0])
    sizes.append((lead, len(h.npcs)))
check("waves: 3 players: 3, then 4, 4, 4 (MAX 4); the first half from ahead",
      sizes == [(2, 3), (2, 4), (2, 4), (2, 4)], str(sizes))
ways = [world_of(M.g[0], o) for o in h.npcs.values()]
cz = duel.convoy_z(h.mtime, h.guard_time())
check("waves: the lead from ahead, the rest from round about",
      sum(1 for w_ in ways if w_[2] > cz + 4000) >= 2, str(ways))
c = kind(M.g[0], "convoy")[0]
check("solid: the convoy has a box, the guests' copies too", c.box is not None
      and [o for o in kind(M.g[1], "npc") if o.net_id == 0][0].box is not None)
# a pirate right inside it: put out, and it breaks away
p_ = list(h.npcs.values())[0]
p_.x, p_.y, p_.z = c.x, c.y, c.z
p_.ram_t = 0.0
e0 = p_.energy
h._solid_convoy(M.g[0], c)
m = c.m
loc = [(p_.x - c.x) * m[3 * i] + (p_.y - c.y) * m[3 * i + 1] + (p_.z - c.z) * m[3 * i + 2] for i in range(3)]
check("solid: a pirate inside is put out of the box", any(loc[i] < box[2 * i] - p_.bp.crash_r
                                                           or loc[i] > box[2 * i + 1] + p_.bp.crash_r
                                                           for i in range(3)), str(loc))
check("solid: and is hurt a little and breaks away", e0 > p_.energy >= e0 - 40 and p_.state == "break")
# a guest flies into it: bounced out, hurt, never inside
g1 = M.g[1]
cg = [o for o in kind(g1, "npc") if o.net_id == 0][0]
x, y, z = world_of(g1, cg)
g1.set_anchor(x, y, z - 600.0, [1, 0, 0, 0, 1, 0, 0, 0, 1])
M.fly(2)
hurt = g1.hull + g1.shield
inside = 0
for _ in range(int(3 / DT)):
    M.fly(1, {1: (0.0, 0.0, 1.0, False, False)})
    cg_ = cg
    mm = cg_.m
    l_ = [-(cg_.x * mm[3 * i] + cg_.y * mm[3 * i + 1] + cg_.z * mm[3 * i + 2]) for i in range(3)]
    if all(box[2 * i] < l_[i] < box[2 * i + 1] for i in range(3)):
        inside += 1
check("solid: a player flying at it never gets inside", inside == 0, inside)
check("solid: the bump hurts", g1.hull + g1.shield < hurt and g1.msg != "", "%.0f %.0f" % (hurt, g1.hull + g1.shield))

# ---- the convoy raid: red defends, blue raids ----------------------------------------------
M = Match(duel.RAID, 2, seed=7)
M.fly(5)
cg = [o for o in kind(M.g[1], "npc") if o.net_id == 0][0]
check("raid: the convoy isn't the raider's friend", not cg.friend and kind(M.g[0], "convoy")[0].friend)
check("raid: the raider starts ahead of the convoy", wpos(M.g[1])[2] > duel.convoy_z(0) + 5000)
check("raid: the other player is an enemy", not kind(M.g[0], "player")[0].friend)
hp0 = kind(M.g[0], "convoy")[0].energy
M.d[1].npc_laser(cg, 100.0)
M.fly(1)
check("raid: the raider's hit hurts the convoy", kind(M.g[0], "convoy")[0].energy == hp0 - 100.0)
M.fly(int(duel.WAVE_FIRST / DT) + 5)
seen = [o for o in kind(M.g[1], "npc") if o.net_id]
check("raid: the pirates are the raider's friends", seen and all(o.friend for o in seen))
check("raid: the pirates leave the raider alone", all(o.net_prey != 1 for o in kind(M.g[0], "ship")))

# ---- through the app: host CAPTURE FLAG with two guests -----------------------------------
air = Air()
mine = Link(air, bytes([2, 0, 0, 0, 9, 1]))
others = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, 2 + i])), NAMES[i + 1], 2) for i in range(2)]
a = ace_commander.AceCommander()
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
bs.tick(a, fresh=["CONFIRM"])           # HOST A GAME
check("app: hosting a duel first", a.duel.role == duel.HOST and a.duel.mode == duel.DUEL)
for _ in range(3):
    bs.tick(a, fresh=["JOYRIGHT"])
    bs.tick(a)
check("app: right picks the mode: CAPTURE FLAG", a.duel.mode == duel.CTF, duel.MODE_NAMES[a.duel.mode])
c = bs.CountCtx()
a.draw(c)
check("app: the page shows the mode", "< CAPTURE FLAG >" in [t[0] for t in c.texts])
for _ in range(10):
    for o in others:
        o.lobby_step(DT)
    bs.tick(a)
for o in others:
    o.join(o.hosts()[0])
for _ in range(10):
    for o in others:
        o.lobby_step(DT)
    bs.tick(a)
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: three in the party, with teams (build 238: one team a column, a device tag each)",
      len(a.duel.guests) == 2 and "BEN" in texts and "CAT" in texts and texts.count("B") >= 3,
      str(texts))
a.d_row = 3                             # the TEAM line (after MODE, SIDES, PICK); right: blue
bs.tick(a, fresh=["JOYRIGHT"])
for _ in range(8):
    for o in others:
        o.lobby_step(DT)
    bs.tick(a)
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: the host changes team on its TEAM line", a.duel.my_team() == 1 and "< YOU: BLUE >" in texts
      and others[0].party()[0][3] == 1, str(texts))
bs.tick(a, fresh=["JOYLEFT"])
for _ in range(8):
    for o in others:
        o.lobby_step(DT)
    bs.tick(a)
check("app: and back to red", a.duel.my_team() == 0)
check("app: the guests see CAPTURE FLAG", others[0].host_p.mode == duel.CTF)
bs.tick(a, fresh=["CONFIRM"])
bs.tick(a)
check("app: C starts it", a.mode == "flight" and a.dueling and a.duel.mode == duel.CTF)
gs = [flight(40 + i) for i in range(2)]
for o in others:
    o.lobby_step(DT)
for o, g_ in zip(others, gs):
    o.start(g_)
for _ in range(5):
    for o, g_ in zip(others, gs):
        g_.step(DT, 0.0, 0.0, 0.0, False, False)
        o.flight_step(g_, DT)
    bs.tick(a)
check("app: rings and two other ships", len([o for o in kind(a.game, "mark") if not o.rock_r]) == 2 and len(kind(a.game, "player")) == 2)
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
rows = a.duel.hud_rows()
check("app: the score line drawn, in digits, not text (build 163)", "RED 0" not in texts and "BLUE 0" not in texts
      and [(r[0], r[3]) for r in rows] == [("num", 0), ("num", 0)] and rows[0][5] == duel.TEAM_RGB[0]
      and c.calls.get("rectangle", 0) > 0, str(rows))
# the gauges for every mode, drawn with rectangles only
for mode_ in (duel.FFA, duel.COOP, duel.SCOOP):
    M = Match(mode_, 2, seed=60 + mode_)
    M.fly(3)
    c = bs.CountCtx()
    texts0 = len(c.texts)
    cockpit.draw_net_line(c, M.g[1], -98)
    kinds = [r[0] for r in M.d[1].hud_rows()]
    check("gauges: %s drawn without text" % duel.MODE_NAMES[mode_], len(c.texts) == texts0
          and c.calls.get("rectangle", 0) >= 3, "%s %s" % (kinds, c.calls))
check("gauges: the station's energy, clock, shield, docked marks and your pirates (build 279)",
      kinds == ["bar", "clock", "bar", "pips", "num"])
r = M.d[1].hud_rows()
check("gauges: full energy and shield, none docked", r[0][4] == 1.0 and r[2][4] == 1.0 and r[3][3] == 0
      and r[3][4] == duel.DOCK_LIMIT and 170 <= r[1][3] <= 180, str(r))
a.game._hurt(1000.0)
bs.tick(a)
for _ in range(20):
    bs.tick(a)
bs.tick(a, fresh=["CONFIRM"])
bs.tick(a)
check("app: C on the end screen doesn't restart (comes back by itself)", a.game.over)
for _ in range(int(duel.RESPAWN / DT) + 3):
    for o, g_ in zip(others, gs):
        g_.step(DT, 0.0, 0.0, 0.0, False, False)
        o.flight_step(g_, DT)
    bs.tick(a)
check("app: back after RESPAWN", not a.game.over and a.dueling)
a._to_title()
bs.tick(a)
check("app: to the title ends it", not a.dueling and a.game.anchor is None and not kind(a.game, "mark"))

# ---- choosing teams in the lobby ------------------------------------------------------
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 8, i + 1])), NAMES[i], 1) for i in range(3)]


def lob(n=8):
    for _ in range(n):
        for d_ in ds:
            d_.lobby_step(DT)


ds[0].host(duel.TEAMS)
lob()
for j in ds[1:]:
    j.join(j.hosts()[0])
    lob()
check("teams: unchosen, they alternate: red, blue, red", [e[3] for e in ds[0].party()] == [0, 1, 0])
check("teams: the guests see the same", [e[3] for e in ds[2].party()] == [0, 1, 0]
      and ds[1].my_team() == 1 and ds[2].my_team() == 0)
ds[2].choose_team(1)
lob()
check("teams: CAT asks for blue: the host takes it", [e[3] for e in ds[0].party()] == [0, 1, 1]
      and ds[2].my_team() == 1, str(ds[0].party()))
ds[1].choose_team(0)
ds[2].choose_team(0)
lob()
check("teams: everyone red: can't start", ds[0].can_start() == (False, "a player on each team"))
ds[0].choose_team(1)
lob()
check("teams: the host goes blue: 1 against 2, can start", [e[3] for e in ds[0].party()] == [1, 0, 0]
      and ds[0].can_start()[0])
check("teams: START takes the teams", ds[0].start_game())
gs = [flight(80 + i) for i in range(3)]
ds[0].start(gs[0])
lob(2)
for d_, g_ in zip(ds[1:], gs[1:]):
    d_.start(g_)
check("teams: everyone has the teams", all(d_.teams[:3] == [1, 0, 0] for d_ in ds), str([d_.teams for d_ in ds]))
check("teams: the host starts on blue's side, the two reds side by side on red's",
      wpos(gs[0])[2] > 0 and wpos(gs[1])[2] < 0 and wpos(gs[2])[2] < 0
      and abs(wpos(gs[1])[0] - wpos(gs[2])[0]) > 500)
seen = {o.label: o for o in kind(gs[1], "player")} if False else None
for _ in range(5):
    for d_, g_ in zip(ds, gs):
        g_.step(DT, 0.0, 0.0, -1.0, False, False)
        d_.flight_step(g_, DT)
b_sees = {o.label: o for o in kind(gs[1], "player")}
check("teams: BEN's teammate CAT is a friend, the host isn't", b_sees["CAT"].friend and not b_sees["ANN"].friend
      and b_sees["ANN"].rgb == duel.TEAM_RGB[1])

# ---- the raid: no pirates; and the defenders not overwhelmed ------------------------------
M = Match(duel.RAID, 2, seed=11, pirates=False)
check("raid: the guest heard PIRATES OFF", not M.d[1].pirates and not M.d[0].pirates)
M.fly(int((duel.WAVE_FIRST + 2) / DT))
check("raid, no pirates: none come", kind(M.g[0], "ship") == [] and [o for o in kind(M.g[1], "npc") if o.net_id] == [])
check("raid 1 v 1: the convoy's energy as usual", kind(M.g[0], "convoy")[0].max_energy == duel.CONVOY_ENERGIES[1])
check("raid 1 v 1: defender back in 3 s, raider in 5", M.d[0].respawn_time() == duel.DEFEND_RESPAWN
      and M.d[1].respawn_time() == duel.RESPAWN)
M = Match(duel.RAID, 4, seed=12, teams=(0, 1, 1, 1))
check("raid 1 v 3: everyone has the teams", all(d_.teams[:4] == [0, 1, 1, 1] for d_ in M.d))
check("raid 1 v 3: the convoy three times as tough", kind(M.g[0], "convoy")[0].max_energy == duel.CONVOY_ENERGIES[1] * 3)
check("raid 1 v 3: raiders wait 5 + 2 x 2 s", M.d[2].respawn_time() == duel.RESPAWN + 2 * duel.RAID_EXTRA_RESPAWN)
check("raid 1 v 3: the three raiders start apart, ahead", all(wpos(g_)[2] > duel.convoy_z(0) + 5000 for g_ in M.g[1:])
      and min(math.dist(wpos(a_), wpos(b_)) for a_, b_ in ((M.g[1], M.g[2]), (M.g[2], M.g[3]), (M.g[1], M.g[3]))) > 1000)
M.fly(int((duel.WAVE_FIRST + 2) / DT))
check("raid 1 v 3: no pirates join the raiders", kind(M.g[0], "ship") == [])
M = Match(duel.RAID, 3, seed=13, teams=(0, 0, 1))
M.fly(int((duel.WAVE_FIRST + duel.FLANK_DELAY + 2) / DT))
check("raid 2 v 1: a wave of 2 pirates on the raider's side", len(kind(M.g[0], "ship")) == 2,
      str(len(kind(M.g[0], "ship"))))
check("raid 2 v 1: both defenders by the convoy", all(wpos(g_)[2] < duel.convoy_z(M.d[0].mtime) for g_ in M.g[:2]))

# ---- the pirates' skill (build 151) --------------------------------------------------------
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, i + 1])), NAMES[i], 1) for i in range(2)]
ds[0].host(duel.COOP)
check("skill: co-op starts NORMAL, no OFF", ds[0].pirates_setting() == 1)
ds[0].step_pirates(1)
ds[0].step_pirates(1)
check("skill: co-op goes round HARD, EASY (never off)", ds[0].pirates_setting() == 0)
ds[0].step_pirates(-1)
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
ds[1].join(ds[1].hosts()[0])
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
check("skill: the guest sees HARD", (ds[1].host_p.opts >> 1) & 3 == 2)
ds[0].start_game()
gs = [flight(90), flight(91)]
ds[0].start(gs[0])
for _ in range(2):
    ds[1].lobby_step(DT)
ds[1].start(gs[1])
check("skill: the host's game flies its pirates at HARD", gs[0].level == 2 and ds[1].pirate_level == 2)
ds[0].stop(gs[0])
ds[1].stop(gs[1])
r = duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, 9])), "R", 1)
r.host(duel.RAID)
seq = []
for _ in range(4):
    r.step_pirates(1)
    seq.append(r.pirates_setting())
check("skill: a raid goes NORMAL > HARD > OFF > EASY > NORMAL", seq == [2, -1, 0, 1], str(seq))

# ---- station defence (build 153) ------------------------------------------------------------
# as on a device without Elite's ship data, even where it is on disc: None in sys.modules
# makes the import fail (ImportError), as a missing file does
_had_ship_data = sys.modules.get("ace_commander.ship_data")
sys.modules["ace_commander.ship_data"] = None
duel._STATION_BPS.clear()
check("station: the game's own two to pick from (no Elite data here)", duel.available_stations() == [0, 1]
      and duel.station_name(0) == "DRUM STATION" and duel.station_name(1) == "HALO STATION")
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 10, i + 1])), NAMES[i], 1) for i in range(2)]
ds[0].host(duel.SCOOP)
ds[0].step_station(1)
ds[0].step_time(1)              # 3 min -> 5 min
ds[0].set_growing(False)
check("station: host picks the Halo, 5 minutes, steady waves", ds[0].station_i == 1 and ds[0].guard_time() == 300.0
      and not ds[0].growing)
ds[0].step_station(1)
check("station: and round again to the Drum", ds[0].station_i == 0)
ds[0].step_station(1)
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
ds[1].join(ds[1].hosts()[0])
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
o = ds[1].host_p.opts
check("station: the guest's page has them", (o >> 6) & 3 == 1 and (o >> 3) & 3 == 2 and not o & duel.OPT_GROW)

M = Match(duel.SCOOP, 2, seed=20)
M.fly(5)
sh = kind(M.g[0], "convoy")
sg = [o for o in kind(M.g[1], "npc") if o.net_id == 0]
check("station: the host's station and the guest's copy, the Drum by default",
      len(sh) == 1 and len(sg) == 1 and sh[0].bp.name == "CORIOLIS" and not sh[0].label
      and sh[0].max_energy == duel.STATION_ENERGY)
check("station: at the middle of the world for both", math.dist(world_of(M.g[0], sh[0]), (0, 0, 0)) < 5
      and math.dist(world_of(M.g[1], sg[0]), (0, 0, 0)) < 5)
check("station: the HUD", M.d[1].hud()[0][0] in ("STATION 100%  3:00", "STATION 100%  2:59")
      and M.d[1].hud()[1][0] == "SHIELD 100%  DOCKED 0/3", str(M.d[1].hud()))
check("station: no convoy, no end-station marker", not [o for o in kind(M.g[0], "mark")])
M.fly(int((duel.WAVE_FIRST + 1) / DT))
pir = kind(M.g[0], "ship")
dockers = [o for o in pir if o.net_docker]
check("station: a wave from all round, half meaning to dock", len(pir) >= 2 and len(dockers) == (len(pir) + 1) // 2,
      "%d %d" % (len(pir), len(dockers)))
check("station: shield up: the dockers attack it first", all(o.state != "trade" and o.net_prey == "c"
                                                             for o in dockers))
s_ = sh[0]
e0 = s_.energy
check("station: its energy holds the shield too", e0 == duel.STATION_ENERGY + duel.STATION_SHIELD
      and M.d[0].hull(s_) == duel.STATION_ENERGY, "%.0f" % e0)
o = dockers[0]
o.x, o.y, o.z = s_.x, s_.y, s_.z + 60.0     # right at the slot: shield up, no docking
o.state = "trade"
o.net_prey = "dock"
M.fly(2)
check("station: with the shield up a pirate at the slot can't dock", not o.dead and M.d[0].docked == 0
      and o.state == "attack")
o.x, o.y, o.z = s_.x + 3000.0, s_.y, s_.z  # away from the slot (docked on purpose below)
# hits take the shield first, not the station's energy
s_.energy -= 300.0
M.fly(int(0.4 / DT))
check("station: hits take the shield first", M.d[0].hull(s_) == duel.STATION_ENERGY
      and M.d[0].shield == duel.STATION_SHIELD - 300.0
      and M.d[1].shield_b < 255, "%.0f %.0f %d" % (s_.energy, M.d[0].shield, M.d[1].shield_b))
s_.energy -= 800.0              # more than the shield has left: the rest hurts it
M.fly(3)
check("station: shield down, the rest hurts the station", M.d[0].shield == 0
      and M.d[0].hull(s_) == duel.STATION_ENERGY - 100.0
      and M.d[1].shield_b == 0, "%.0f %.0f" % (M.d[0].shield, s_.energy))
check("station: SHIELDS DOWN told to both", M.g[0].msg == "STATION SHIELDS DOWN" and M.g[1].msg == "STATION SHIELDS DOWN",
      "%s / %s" % (M.g[0].msg, M.g[1].msg))
check("station: shield down: the dockers fly in to dock", all(o.state == "trade" and o.net_prey == "dock"
                                                              for o in dockers if not o.dead and o.net_prey != 1))
M.d[0]._spawn_pirates(M.g[0])     # a fresh wave, far out
M.fly(2)
fresh = [o for o in kind(M.g[0], "ship") if o.net_docker and o not in dockers]
check("station: a new wave's dockers come straight in to dock", fresh and all(o.state == "trade" for o in fresh))
z0 = [math.dist(world_of(M.g[0], o), (0, 0, 0)) for o in fresh]
M.fly(int(3 / DT))
z1 = [math.dist(world_of(M.g[0], o), (0, 0, 0)) for o in fresh if not o.dead]
check("station: the dockers close in", z1 and sum(z1) / len(z1) < sum(z0) / len(z0) - 200, "%s -> %s" % (z0, z1))
# put one at the slot: it docks
o = fresh[0]
n0 = M.d[0].docked
seen = [x for x in kind(M.g[1], "npc") if x.net_id == o.net_id]
o.x, o.y, o.z = s_.x, s_.y, s_.z + 60.0
booms = len(M.g[1].booms)
M.fly(int(0.5 / DT))
check("station: a pirate docked: gone, counted for both, told", o.dead and o.docked and M.d[0].docked == n0 + 1
      and M.d[1].docked == n0 + 1 and M.g[1].msg == "PIRATE DOCKED %d/3" % (n0 + 1),
      "%d %d %d %s" % (n0, M.d[0].docked, M.d[1].docked, M.g[1].msg))
check("station: the guest's copy went without an explosion", seen and seen[0].dead
      and len(M.g[1].booms) <= booms)
check("station: no score for a docking", sum(M.d[0].scores) == 0)
# left alone, the shield comes back, and the dockers go back to attacking
for x in kind(M.g[0], "ship"):
    x.dead = True
M.fly(int((duel.SHIELD_WAIT + 2) / DT))
check("station: unhit, the shield recharges: SHIELDS UP", M.d[0].shield > 0 and M.d[1].shield_b > 0
      and "STATION SHIELDS UP" in (M.g[1].msg, M.g[0].msg), "%.0f %s" % (M.d[0].shield, M.g[1].msg))
M.d[0].shield = 0.0
M.d[0].shield_quiet = -99.0
M.d[0]._spawn_pirates(M.g[0])
M.fly(2)
M.d[0].docked = duel.DOCK_LIMIT
d2 = [x for x in kind(M.g[0], "ship") if x.net_prey == "dock"] or [x for x in kind(M.g[0], "ship")]
x = d2[0]
x.state, x.dest, x.net_prey, x.prey = "trade", "station", "dock", None
x.x, x.y, x.z = s_.x, s_.y, s_.z + 60.0
M.fly(int(0.5 / DT))
check("station: more than 3 docked: STATION LOST", M.d[0].result == 2 and M.d[1].result == 2
      and [l[0] for l in M.d[1].over_lines()][:3] == ["STATION LOST", "YOU LOSE", "PIRATES DOCKED 4"],
      str(M.d[1].over_lines()))
M = Match(duel.SCOOP, 1, seed=21)
M.d[0].mtime = M.d[0].guard_time() - 0.1
M.fly(5)
check("station: held to the end: STATION HELD", M.d[0].result == 1
      and [l[0] for l in M.d[0].over_lines()][:2] == ["STATION HELD", "YOU WIN"])
M = Match(duel.SCOOP, 1, seed=22)
st = kind(M.g[0], "convoy")[0]
st.energy = 0
st.dead = True
M.fly(3)
check("station: destroyed: STATION LOST", M.d[0].result == 2)
# unhurt, but its own energy a hair under full (a 32-bit float's error on the badge): 100%
M = Match(duel.SCOOP, 2, seed=25)
M.fly(1)
st = kind(M.g[0], "convoy")[0]
st.energy -= 0.0002
M.d[0].shield += 0.0002     # (the hit taken by the shield: its own energy as before)
M.d[0].last_energy = st.energy
M.fly(1)
check("station: unhurt but a hair under full is still 100%", M.d[0].hp == 255
      and M.d[1].hud()[0][0].startswith("STATION 100%"), str(M.d[1].hud()))
# growing waves
M = Match(duel.SCOOP, 1, seed=23)
M.d[0].mtime = 125.0
M.d[0]._spawn_pirates(M.g[0])
grown = len(kind(M.g[0], "ship"))
M = Match(duel.SCOOP, 1, seed=23)
M.d[0].growing = False
M.d[0].mtime = 125.0
M.d[0]._spawn_pirates(M.g[0])
check("station: growing waves are bigger after 2 minutes (3 against 1)", grown == 3
      and len(kind(M.g[0], "ship")) == 1, "%d %d" % (grown, len(kind(M.g[0], "ship"))))
# the raid
M = Match(duel.SRAID, 2, seed=24)
M.fly(5)
sg = [o for o in kind(M.g[1], "npc") if o.net_id == 0][0]
check("station raid: the raider can shoot the station; DEFEND / RAID",
      not sg.friend and kind(M.g[0], "convoy")[0].friend and duel.team_label(duel.SRAID, 1) == "RAID")
check("station raid: the raider starts out from the station", math.dist(wpos(M.g[1]), (0, 0, 0)) > 5000)
e0 = kind(M.g[0], "convoy")[0].energy
M.d[1].npc_laser(sg, 100.0)
M.fly(1)
check("station raid: the hit counts (on the shield first)", kind(M.g[0], "convoy")[0].energy == e0 - 100.0
      and M.d[0].shield == M.d[0].shield_max - 100.0
      and M.d[0].hull(kind(M.g[0], "convoy")[0]) == e0 - M.d[0].shield_max)
# a hit bigger than the station's own energy left, with the shield up: the shield takes it
# (it used to be destroyed at once, the shield given back only on the host's next frame)
c_ = kind(M.g[0], "convoy")[0]
M.d[0].shield = M.d[0].shield_max
c_.energy = 40.0 + M.d[0].shield
M.d[0].last_energy = c_.energy
M.d[1].npc_laser(sg, 50.0)
M.fly(1)
check("station raid: low on energy, shield up: a big hit doesn't destroy it", not c_.dead
      and M.d[0].result == 0 and M.d[0].hull(c_) == 40.0, "%s %.0f %.0f" % (c_.dead, c_.energy, M.d[0].shield))
# Elite's stations, when its ship data is here
import types
fake = types.ModuleType("ace_commander.ship_data")
fake.SHIPS = (("CORIOLIS",) + tuple(e[1:5] for e in ace_commander.original_ships.SHIPS if e[0] == "CORIOLIS")[0],
              ("DODO",) + tuple(e[1:5] for e in ace_commander.original_ships.SHIPS if e[0] == "DODO")[0])
sys.modules["ace_commander.ship_data"] = fake
check("station: with Elite's data, all four", duel.available_stations() == [0, 1, 2, 3]
      and duel.station_name(2) == "CORIOLIS" and duel.station_name(3) == "DODO")
sys.modules["ace_commander.ship_data"] = None
duel._STATION_BPS.clear()
check("station: a guest without it sees the game's own instead", duel.station_blueprint(3).name == "DODO"
      and duel.station_blueprint(3).title == "HALO STATION")
if _had_ship_data is not None:
    sys.modules["ace_commander.ship_data"] = _had_ship_data
else:
    del sys.modules["ace_commander.ship_data"]
duel._STATION_BPS.clear()

# ---- station modes: defenders launch from the station; one life (build 155) ---------------------
M = Match(duel.SCOOP, 2, seed=30)
M.fly(5)
M.g[1]._hurt(1000.0)
M.fly(2)
check("launch: a destroyed defender's end screen: LAUNCH IN 10", [l[0] for l in M.d[1].over_lines()][2] == "LAUNCH IN 10",
      str(M.d[1].over_lines()))
M.fly(int((duel.STATION_PENALTY - 1) / DT))
check("launch: the time penalty: still waiting after 9 s", M.g[1].over and not M.d[1].wants_launch)
M.fly(int(1.5 / DT))
check("launch: then it asks for the launch tunnel (still destroyed meanwhile)", M.d[1].wants_launch and M.g[1].over)
M.fly(int(3 / DT))
check("launch: and waits for it (no respawn by itself)", M.d[1].wants_launch and M.g[1].over)
M.d[1].launched(M.g[1])
st_w = world_of(M.g[0], kind(M.g[0], "convoy")[0])
p_ = wpos(M.g[1])
check("launch: out in front of the station's slot, facing out", not M.g[1].over
      and abs(p_[0]) < 1 and abs(p_[1]) < 1 and p_[2] > 200 and M.g[1].world_pose()[3][8] > 0.99, str(p_))
M = Match(duel.SRAID, 2, seed=31)
M.fly(5)
check("launch: a raider doesn't launch from the station", not M.d[1].launches() and M.d[0].launches())
M.g[1]._hurt(1000.0)
M.fly(int((duel.RESPAWN + 0.5) / DT))
check("launch: the raider is back by itself, out in space", not M.g[1].over and not M.d[1].wants_launch
      and math.dist(wpos(M.g[1]), (0, 0, 0)) > 4000)

# fixed lives
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 11, i + 1])), NAMES[i], 1) for i in range(2)]
ds[0].host(duel.SCOOP)
seq = []
for _ in range(5):
    ds[0].step_lives(1)
    seq.append(ds[0].lives)
check("lives: right goes 1, 2, 3, 5, UNLIMITED", seq == [1, 2, 3, 5, 0], str(seq))
ds[0].step_lives(1)
ds[0].step_lives(1)             # 2
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
ds[1].join(ds[1].hosts()[0])
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
check("lives: the guest's page has 2", ds[1].host_p.opts2 == 2)
M = Match(duel.SCOOP, 2, seed=32)
for d_ in M.d:
    d_.lives = 2
M.fly(5)
M.g[1]._hurt(1000.0)
M.fly(2)
check("lives 2: destroyed once: 1 LIFE LEFT, and launches again", M.d[1].lives_left() == 1
      and M.d[1].over_lines()[3][0].startswith("1 LIFE LEFT"), str(M.d[1].over_lines()))
M.fly(int((duel.STATION_PENALTY + 1) / DT))
check("lives 2: then the launch", M.d[1].wants_launch)
M.d[1].launched(M.g[1])
M.fly(3)
M.g[1]._hurt(1000.0)
M.fly(int((duel.STATION_PENALTY + 2) / DT))
check("lives 2: destroyed twice, out: no launch, still destroyed", M.g[1].over and not M.d[1].wants_launch
      and [l[0] for l in M.d[1].over_lines()][2] == "OUT: NO LIVES LEFT")
check("lives 2: everyone knows", all(1 in d_.out for d_ in M.d) and M.d[0].result == 0)
M.g[0]._hurt(1000.0)            # the host's first...
M.fly(int((duel.STATION_PENALTY + 1) / DT))
check("lives 2: the host launches again", M.d[0].wants_launch and M.d[0].result == 0)
M.d[0].launched(M.g[0])
M.fly(2)
M.g[0]._hurt(1000.0)            # ...and second
M.fly(3)
check("lives: every defender out: STATION LOST, DEFENDERS ALL OUT", M.d[0].result == 2 and M.d[1].result == 2
      and [l[0] for l in M.d[1].over_lines()][:3] == ["STATION LOST", "YOU LOSE", "DEFENDERS ALL OUT"],
      str(M.d[1].over_lines()))
M.fly(int((duel.RESULT_FOR + 1) / DT))
check("lives: the next match: everyone back in", all(not g_.over and not d_.out for d_, g_ in zip(M.d, M.g)))
M = Match(duel.SRAID, 2, seed=33)
for d_ in M.d:
    d_.lives = 1
M.fly(5)
M.g[1]._hurt(1000.0)
M.fly(3)
check("lives 1, raid: every raider out: STATION HELD, RAIDERS ALL OUT", M.d[0].result == 1
      and [l[0] for l in M.d[0].over_lines()][:3] == ["STATION HELD", "YOU WIN", "RAIDERS ALL OUT"],
      str(M.d[0].over_lines()))

# through the app: the launch tunnel
air = Air()
mine = Link(air, bytes([2, 0, 0, 0, 12, 1]))
a = ace_commander.AceCommander()
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
bs.tick(a, fresh=["CONFIRM"])
a.duel.set_mode(duel.SCOOP)
bs.tick(a)
bs.tick(a, fresh=["CONFIRM"])
bs.tick(a)
check("app launch: station co-op alone", a.mode == "flight" and a.duel.mode == duel.SCOOP)
a.game._hurt(1000.0)
for _ in range(int((duel.STATION_PENALTY + 0.5) / DT)):
    bs.tick(a)
check("app launch: after the time penalty, the launch tunnel", a.mode == "mlaunch" and a.dueling)
c = bs.CountCtx()
a.draw(c)
t0 = a.duel.mtime
for _ in range(int(ace_commander.ace.LAUNCH_TIME / DT) + 3):
    bs.tick(a)
check("app launch: the game ran on through the tunnel", a.duel.mtime > t0 + 2)
check("app launch: out of the slot, flying", a.mode == "flight" and not a.game.over
      and wpos(a.game)[2] > 200 and a.dueling)
a._to_title()
bs.tick(a)

# ---- the raids' defenders' colour (builds 157-158: red or blue) ---------------------------
check("colour: defenders blue, raiders red by default (build 183)",
      duel.raid_rgb(duel.DEFEND_COLOUR, 0) == duel.TEAM_RGB[1]
      and duel.raid_rgb(duel.DEFEND_COLOUR, 1) == duel.TEAM_RGB[0])
check("colour: defenders blue, raiders red", duel.raid_rgb(1, 0) == duel.TEAM_RGB[1]
      and duel.raid_rgb(1, 1) == duel.TEAM_RGB[0])
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 13, i + 1])), NAMES[i], 1) for i in range(3)]
ds[0].host(duel.RAID)
check("colour: a new host's raid has blue defenders", ds[0].defend_colour == 1)
ds[0].step_defend_colour(1)
check("colour: right switches to RED, again back to BLUE", ds[0].defend_colour == 0)
ds[0].step_defend_colour(-1)
for _ in range(8):
    for d_ in ds:
        d_.lobby_step(DT)
for j in ds[1:]:
    j.join(j.hosts()[0])
    for _ in range(8):
        for d_ in ds:
            d_.lobby_step(DT)
check("colour: the guests' pages have it", all(j.host_p.defend_colour == 1 for j in ds[1:]))
ds[0].start_game()
gs = [flight(95 + i) for i in range(3)]
ds[0].start(gs[0])
for _ in range(2):
    for j in ds[1:]:
        j.lobby_step(DT)
for j, g_ in zip(ds[1:], gs[1:]):
    j.start(g_)
for _ in range(5):
    for d_, g_ in zip(ds, gs):
        g_.step(DT, 0.0, 0.0, -1.0, False, False)
        d_.flight_step(g_, DT)
seen = {o.label: o.rgb for o in kind(gs[1], "player")}
check("colour: in flight the defenders are blue, the raider red", seen["ANN"] == duel.TEAM_RGB[1]
      and seen["CAT"] == duel.TEAM_RGB[1] and {o.label: o.rgb for o in kind(gs[0], "player")}["BEN"] == duel.TEAM_RGB[0],
      str(seen))

# ---- team sizes and random teams (build 159) -----------------------------------------------
air = Air()
ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 14, i + 1])), NAMES[i], 1) for i in range(4)]


def lob(n=8):
    for _ in range(n):
        for d_ in ds:
            d_.lobby_step(DT)


ds[0].host(duel.TEAMS)
while ds[0].sides() != (2, 1):
    ds[0].step_sides(1)
lob()
ds[1].choose_team(1)
ds[2].choose_team(1)            # blue has room for one only
for j in ds[1:3]:
    j.join(j.hosts()[0])
    lob()
check("sides 2 v 1: the second to ask for blue goes red", [e[3] for e in ds[0].party()] == [0, 1, 0],
      str(ds[0].party()))
check("sides 2 v 1: full at three: the fourth doesn't see the game", ds[3].hosts() == [])
ds[3].join(next(p for p in ds[3].lobby() if p.name == "ANN"))
lob()
check("sides 2 v 1: and isn't taken if it asks", len(ds[0].guests) == 2 and not ds[3].accepted())
ds[0].set_random_teams(True)
lob()
check("random: the lobby shows the teams as not known yet", [e[3] for e in ds[1].party()] == [duel.UNKNOWN] * 3
      and ds[1].my_team() == duel.UNKNOWN)
check("random: it can start", ds[0].can_start()[0])
random.seed(5)
ds[0].start_game()
lob(2)
check("random: drawn at the start, 2 v 1, the same for all", sorted(ds[0].teams[:3]) == [0, 0, 1]
      and ds[1].teams[:3] == ds[0].teams[:3] and ds[2].teams[:3] == ds[0].teams[:3], str([d_.teams for d_ in ds]))
draws = set()
for seed in range(12):
    random.seed(seed)
    draws.add(tuple(ds[0].lobby_teams(final=True)[:3]))
check("random: different draws put different players together", len(draws) >= 2, str(draws))
ds[0].sides_i = 0
draws = [tuple(ds[0].lobby_teams(final=True)[:3]) for _ in range(20)]
check("random, ANY sizes: always someone on each side", all(0 in d and 1 in d for d in draws))
c = bs.CountCtx()

# the app's HOSTING page scrolls (STATION RAID: ten lines)
air = Air()
mine = Link(air, bytes([2, 0, 0, 0, 15, 1]))
a = ace_commander.AceCommander()
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
bs.tick(a, fresh=["CONFIRM"])
a.duel.set_mode(duel.SRAID)
check("app: station raid has seventeen lines (245: a SHIP a side), grouped by what they do (build 243), PARTY last",
      a._host_rows(a.duel) == ["mode", "sides", "pick", "team", "colour", "time", "lives", "rounds",
                               "ff", "hship", "hship2", "lasers", "fit", "pirates", "station", "waves",
                               "party"],
      str(a._host_rows(a.duel)))
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: six shown, more below", "..." in texts and "LIVES: UNLIMITED" not in texts, str(texts))
a.d_row = 6
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: down at LIVES, the list has scrolled", "< LIVES: UNLIMITED >" in texts and "STATION RAID" not in texts,
      str(texts))
a.d_row = 8
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: the FRIENDLY FIRE line", "< FRIENDLY FIRE: OFF >" in texts, str(texts))
bs.tick(a, fresh=["RIGHT"])
check("app: right turns it on", a.duel.ff_on and a.duel.teamopt() & duel.FRIENDLY_FIRE)
# YOUR RESULTS (build 221): a server's game over, its RESULTS heard: the page, then the lobby
d = a.duel
a.dueling = True
d.final, d.result, d.ended = True, 11, "ANN WON"
d.results = (3, 1, 6, 42, (1 << 0) | (1 << 5))      # GRIM REAPER, SHARPSHOOTER
bs.tick(a)
check("app: after a server's game, YOUR RESULTS", a.mode == "mresults" and not a.dueling, a.mode)
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: rating, score, kills, deaths and both awards with why", "YOUR RESULTS" in texts
      and "DANGEROUS" in texts and "SCORE 42   KILLS 3  DEATHS 1" in texts and "GRIM REAPER" in texts
      and "the most kills" in texts and "SHARPSHOOTER" in texts and "the best laser accuracy" in texts,
      str(texts))
bs.tick(a, fresh=["CONFIRM"])
check("app: C goes on to the lobby", a.mode == "duel", a.mode)
a.mode, a.mr_t = "mresults", 0.05
bs.tick(a)
bs.tick(a)
check("app: or by itself after MRESULTS_FOR", a.mode == "duel", a.mode)
a.dueling = True
d.final, d.result, d.ended, d.results = True, 11, "ANN WON", None
bs.tick(a)
check("app: no RESULTS (a badge's game): straight to the lobby", a.mode == "duel", a.mode)
a._to_title()

# ---- packet sizes: the NPCS packet fits ESP-NOW's 250 bytes --------------------------------
import struct
check("sizes: every packet fits ESP-NOW (250 bytes)",
      struct.calcsize(duel.NPCS_HEAD) + duel.NPC_SIZE * (duel.NPC_SLOTS) <= 250
      and struct.calcsize(duel.FMT) <= 250 and struct.calcsize(duel.STATE_FMT) <= 250)


# ---- TIME, LIVES and ROUNDS in every mode (Brian, build 182) ------------------------------
check("settings: every mode has TIME, LIVES and ROUNDS lines",
      all({"time", "lives", "rounds"} <= set(ace_commander.AceCommander._host_rows(type("D", (), {
          "mode": m, "random_teams": False, "can_dense": lambda s: False})())) for m in range(len(duel.MODE_NAMES))))
check("settings: kept per kind: a duel's LIVES 1, free for all's unlimited",
      duel.KIND_LIVES[duel.mode_kind(duel.DUEL)] == 1 and duel.KIND_LIVES[duel.mode_kind(duel.FFA)] == 0)
M = Match(duel.FFA, 3, seed=40, setup=lambda h: h.step_lives(1))      # LIVES 1
M.fly(3)
check("lives: the guests have the host's LIVES", M.d[1].lives == 1 and M.d[2].lives == 1)
for i in (1, 2):                        # BEN then CAT destroyed: ANN is the last one left
    M.d[i].last_by, M.d[i].last_by_t = 0, 0.0
    M.g[i]._hurt(1000.0)
    M.fly(4)
check("lives: free for all, the last one left wins", M.d[0].result == 10 and M.d[1].result == 10,
      "%d %d" % (M.d[0].result, M.d[1].result))
check("lives: out, no coming back", M.g[1].over and M.d[1]._is_out(1))
M = Match(duel.TEAMS, 2, seed=41)
M.d[0].lives = 1
M.fly(3)
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
M.g[1]._hurt(1000.0)
M.fly(4)
check("lives: teams, a team all out: the other wins", M.d[0].result == 1 and M.d[1].result == 1,
      str(M.d[0].result))
M = Match(duel.TEAMS, 2, seed=42, setup=lambda h: h.step_time(1))     # 3 min
M.fly(3)
check("time: the guest has the host's TIME", M.d[1].time_limit() == 180.0, str(M.d[1].time_limit()))
M.d[0].mtime = 181.0
M.fly(3)
check("time: teams level at TIME: a DRAW", M.d[0].result == duel.DRAW and M.d[1].result == duel.DRAW)
M = Match(duel.COOP, 1, seed=43)
M.d[0].times[duel.mode_kind(duel.COOP)] = 0     # 1:30
M.fly(3)
check("time: a faster convoy for a shorter trip, the same way",
      M.d[0].guard_time() == 90.0 and abs(duel.convoy_z(45.0, 90.0) - (duel.CONVOY_Z0 + duel.CONVOY_END) / 2) < 1
      and abs(duel.convoy_z(90.0, 90.0) - duel.CONVOY_END) < 1)
M.d[0].lives = 1
M.d[0].last_by, M.d[0].last_by_t = duel.NPC_SRC, 0.0
M.g[0]._hurt(1000.0)
M.fly(3)
check("lives: co-op, every defender out: the convoy is lost", M.d[0].result == 2, str(M.d[0].result))
def one_round(h):
    h.rounds = 1
    h.lives = 1


M = Match(duel.FFA, 2, seed=44, setup=one_round)
M.fly(3)
check("rounds 1: the first match is the last, both know", M.d[0].final and M.d[1].final)
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
M.g[1]._hurt(1000.0)
M.fly(4)
lines = [l[0] for l in M.d[1].over_lines()]
check("rounds 1: who won, the tally, the nemesis, GAME OVER, no round 1 of 1 (builds 215, 217)",
      lines[:4] == ["ANN WINS", "KILLS 0  DEATHS 1", "NEMESIS: ANN (1)", "GAME OVER"]
      and lines[4].startswith("LOBBY IN")
      and not any("ROUND" in l for l in lines), str(lines))
M.fly(int(duel.FINAL_FOR / DT) + 5)
check("rounds 1: then the game ends for both (the lobby)", M.d[0].ended == "YOU WON"
      and M.d[1].ended == "ANN WON", "%s / %s" % (M.d[0].ended, M.d[1].ended))
# the nemesis (builds 217-218): the player who destroyed you most this game; a tie, the
# latest; never the pirates, never a crash; none in the co-op modes
d_ = M.d[1]
d_._game_tally()
me = d_.slot
for by in (0, 2, 2, duel.NPC_SRC, 0):
    d_._tally_kill(me, by)
check("nemesis: the most (a tie: who did it last)", d_.nemesis()[:2] == ("ANN", 2), str(d_.nemesis()))
for _ in range(5):
    d_._tally_kill(me, duel.NPC_SRC)
d_._tally_kill(me, me)
d_._tally_kill(me, duel.NOBODY)
check("nemesis: players only, not the pirates or a crash (build 218)",
      d_.nemesis()[:2] == ("ANN", 2) and d_.game_deaths == 12, str((d_.nemesis(), d_.game_deaths)))
keep_mode = d_.mode
d_.mode = duel.COOP
check("nemesis: none in a co-op game (build 218)", d_.nemesis() is None)
d_.mode = keep_mode
d_._game_tally()
check("nemesis: none in a new game", d_.nemesis() is None)

print()
# ---- whole-number maths (build 163) ---------------------------------------------------------
from ace_commander import netplay
g_ = flight(90)
g_.set_anchor(*duel._pose(1234.0, -567.0, 8901.0, 0.3, 0.2, 0.9))
for _ in range(30):         # turned about a bit, as flying does
    g_.step(DT, 0.4, 0.2, 0.1, False, False)
o1 = game.Obj(g_.types["CORIOLIS"], "mark", 0.0, 0.0, 0.0)
o2 = game.Obj(g_.types["CORIOLIS"], "mark", 0.0, 0.0, 0.0)
mf = duel._pose(0, 0, 0, -0.5, 0.4, 0.7)[3]
mi = [int(round(v * 16384)) for v in mf]
g_.place(o1, 4000.0, -2500.0, 7000.0, mf)
g_.place_i(o2, 4000, -2500, 7000, mi)
check("ints: place_i puts it where place does (within a few units)",
      math.dist((o1.x, o1.y, o1.z), (o2.x, o2.y, o2.z)) < 5, "%s %s" % ((o1.x, o1.y, o1.z), (o2.x, o2.y, o2.z)))
check("ints: and turns it the same", max(abs(a - b) for a, b in zip(o1.m, o2.m)) < 0.002)
check("ints: its position whole numbers", all(isinstance(v, int) for v in (o2.x, o2.y, o2.z)))
buf = bytearray(netplay.SIZE)
netplay.pack_pose(buf, 2, 77, g_.world_pose(), 23.0, netplay.FIRING)
mf9, mi9 = [0.0] * 9, [0] * 9
rf = netplay.read_pose(buf, mf9)
ri = netplay.read_pose_i(buf, mi9)
check("ints: read_pose_i agrees with read_pose", ri[:2] == rf[:2] and ri[5:] == rf[6:]
      and all(abs(a - b) <= 1 for a, b in zip(ri[2:5], rf[2:5]))
      and max(abs(a / 16384.0 - b) for a, b in zip(mi9, mf9)) < 0.001, "%s %s" % (ri, rf[:5]))
check("ints: read_pose_i only whole numbers", all(isinstance(v, int) for v in ri[2:5] + tuple(mi9)))
# a remote ship coasts along its nose between poses, as its pose would put it
M = Match(duel.FFA, 2, seed=91)
M.fly(10)
s_ = kind(M.g[0], "player")[0]
for g in M.g:
    g.speed = 0.0
M.g[1].speed = 20.0
M.fly(int(0.3 / DT))
a_ = world_of(M.g[0], s_)
M.fly(int(1.0 / DT))
b_ = world_of(M.g[0], s_)
check("ints: the other player's ship moves on between poses and with them", 18 < math.dist(a_, b_) * 1.0
      and math.dist(b_, wpos(M.g[1])) < 30, "%.0f %.0f" % (math.dist(a_, b_), math.dist(b_, wpos(M.g[1]))))

# ---- repeated names are numbered alike on every badge; the flags aren't named ---------
air = Air()
same = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 15, i])), n, 1)
        for i, n in ((3, "JAMESON"), (1, "JAMESON"), (2, "ANN"), (4, "JAMESON"))]
for _ in range(8):
    for d_ in same:
        d_.lobby_step(DT)
views = [sorted([d_.name] + [p.name for p in d_.lobby()]) for d_ in same]
check("repeated names numbered by address", views[0] == ["ANN", "JAMESON", "JAMESON 2", "JAMESON 3"],
      str(views[0]))
check("every badge numbers them alike", all(v == views[0] for v in views))
check("by address: the lowest keeps the name", same[1].name == "JAMESON" and same[0].name == "JAMESON 2"
      and same[3].name == "JAMESON 3" and same[2].name == "ANN")
sent = []
same[0].link.send = lambda msg: sent.append(bytes(msg))
same[0].lobby_step(1.0)
check("the name sent is the badge's own", any(b"JAMESON  " in m and b"JAMESON 2" not in m for m in sent))
m = Match(duel.CTF, 2)
check("the flags have no labels", all(r.label is None for r in m.d[0].rings))

# ---- Options > NAMES: the other players' names hidden, a flag carrier's *FLAG* kept ---
g = m.g[1]
o = game.Obj(g.types["VIPER"], "player", 0.0, 0.0, 800.0)
o.label = "ANN"
g.over = False


def labels():
    c = bs.CountCtx()
    cockpit._draw_obj(c, g, o)
    return [t[0] for t in c.texts]


check("names shown", labels() == ["ANN"], str(labels()))
cockpit.SHOW_NAMES = False
check("names hidden", labels() == [], str(labels()))
o.label = "ANN *FLAG*"
check("hidden, but who has a flag still shows", labels() == ["*FLAG*"], str(labels()))
cockpit.SHOW_NAMES = True
a = ace_commander.AceCommander()
a.platform.radio = lambda: Link(Air(), b"\x02\0\0\0\x10\x01")
check("NAMES on the Options page with a radio", "NAMES: SHOWN" in a._settings(False))
a._change("NAMES: SHOWN", False)
check("NAMES: HIDDEN hides them", not a.use_names and not cockpit.SHOW_NAMES
      and "NAMES: HIDDEN" in a._settings(False))
b = ace_commander.AceCommander()
check("and is kept (options.json)", not b.use_names and not cockpit.SHOW_NAMES)
b._change("NAMES: HIDDEN", False)
check("shown again", b.use_names and cockpit.SHOW_NAMES)

# ---- names frozen once joined: a JAMESON heard later doesn't rename our host -----------
air = Air()
fz = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 16, 3])), "JAMESON", 1),
      duel.Duel(Link(air, bytes([2, 0, 0, 0, 16, 5])), "THOMAS", 1)]


def lob_fz(n=8):
    for _ in range(n):
        for d_ in fz:
            d_.lobby_step(DT)


fz[0].host(duel.DUEL)
lob_fz()
fz[1].join(fz[1].hosts()[0])
lob_fz()
check("joined: the host is JAMESON", fz[1].accepted() and fz[1].host_p.name == "JAMESON")
fz.append(duel.Duel(Link(air, bytes([2, 0, 0, 0, 16, 1])), "JAMESON", 1))   # a lower address
lob_fz()
others = sorted(p.name for p in fz[1].lobby())
check("joined: our host keeps its name, the newcomer is numbered", fz[1].host_p.name == "JAMESON"
      and others == ["JAMESON", "JAMESON 2"], str(others))
check("hosting with a guest: our own name kept too", fz[0].name == "JAMESON")
check("the newcomer, in no party, numbers by address", fz[2].name == "JAMESON"
      and sorted(p.name for p in fz[2].lobby()) == ["JAMESON 2", "THOMAS"])

# ---- a full game takes no more guests (build 167: a duel took four) ---------------------
air = Air()
fl = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 17, i + 1])), NAMES[i], 1) for i in range(3)]


def lob_fl(n=8):
    for _ in range(n):
        for d_ in fl:
            d_.lobby_step(DT)


fl[0].host(duel.DUEL)
lob_fl()
fl[1].join(fl[1].hosts()[0])
lob_fl()
check("duel: one guest in", fl[1].accepted() and len(fl[0].guests) == 1)
check("duel: a full one isn't offered", fl[2].hosts() == [])
fl[2].join(fl[2].lobby()[0] if fl[2].lobby()[0].role == duel.HOST else fl[2].lobby()[1])
lob_fl()
check("duel: asking anyway isn't taken", not fl[2].accepted() and len(fl[0].guests) == 1
      and fl[0].can_start()[0])
fl[0].set_mode(duel.FFA)
lob_fl()
check("free for all: room for the third", fl[2].accepted() and len(fl[0].guests) == 2)
fl[0].set_mode(duel.DUEL)
lob_fl()
check("back to a duel: the first guest keeps the place", len(fl[0].guests) == 1 and fl[1].accepted()
      and not fl[2].accepted() and fl[0].can_start()[0])

# ---- two JAMESONs in one game: numbered by the game's order, alike on every badge -------
# (build 166 let each badge keep what it had: in a four-badge game one listed
# "BRIAN, JAMESON, JAMESON", and both JAMESON badges called themselves JAMESON)
air = Air()
gm = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 18, 5])), "BRIAN", 1),
      duel.Duel(Link(air, bytes([2, 0, 0, 0, 18, 7])), "JAMESON", 1),     # joins first
      duel.Duel(Link(air, bytes([2, 0, 0, 0, 18, 6])), "THOMAS", 1)]


def lob_gm(n=8):
    for _ in range(n):
        for d_ in gm:
            d_.lobby_step(DT)


gm[0].host(duel.FFA)
lob_gm()
for d_ in gm[1:]:
    d_.join(d_.hosts()[0])
    lob_gm()
gm.append(duel.Duel(Link(air, bytes([2, 0, 0, 0, 18, 1])), "JAMESON", 1))  # lower address, later
lob_gm()
gm[3].join(gm[3].hosts()[0])
lob_gm()
parties = [[e[0] for e in d_.party()] for d_ in gm]
check("one game, two JAMESONs: every badge alike", all(p == parties[0] for p in parties), str(parties))
check("by the game's order: the first to join keeps the name",
      parties[0] == ["BRIAN", "JAMESON", "THOMAS", "JAMESON 2"], str(parties[0]))
check("each badge's own name agrees", [d_.name for d_ in gm] == ["BRIAN", "JAMESON", "THOMAS", "JAMESON 2"])
del gm[2].players[gm[1].link.id]            # a player heard afresh (it had gone quiet)
lob_gm()
check("heard afresh: still numbered", [e[0] for e in gm[2].party()] == parties[0],
      str([e[0] for e in gm[2].party()]))

# ---- build 239: free for all's STARTS: 3D (Brian: n, s, e, w, up, down, facing inwards) ----
import math as _m
for n in (2, 4, 6):
    ps = [duel.spawn_pose(duel.FFA, k, ships=n, three_d=True) for k in range(n)]
    on_axis = all(sum(1 for c in p[:3] if abs(c) > 1.0) == 1 for p in ps)
    dist = all(abs(_m.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2) - duel.FFA_R) < 1.0 for p in ps)
    inward = all(abs(p[3][6] * p[0] + p[3][7] * p[1] + p[3][8] * p[2] + duel.FFA_R) < 1.0 for p in ps)
    apart = len({tuple(round(c) for c in p[:3]) for p in ps}) == n
    check("3D: %d players on the axes, FFA_R out, facing the middle, all apart" % n,
          on_axis and dist and inward and apart)
ps = [duel.spawn_pose(duel.FFA, k, ships=2, three_d=True)[:3] for k in range(2)]
check("3D: two players face each other (north and south)", ps[0][2] == -ps[1][2] != 0.0, str(ps))
ps = [duel.spawn_pose(duel.FFA, k, ships=8, three_d=True) for k in range(8)]
check("3D: eight on a cube's corners, facing the middle, all apart",
      len({tuple(round(c) for c in p[:3]) for p in ps}) == 8
      and all(abs(abs(c) - duel.FFA_R / _m.sqrt(3.0)) < 1.0 for p in ps for c in p[:3])
      and all(abs(p[3][6] * p[0] + p[3][7] * p[1] + p[3][8] * p[2] + duel.FFA_R) < 1.0 for p in ps))
check("3D: RING by default (as before)", duel.spawn_pose(duel.FFA, 1, ships=4)[1] == 0.0)


def three_d(h):
    h.set_starts3d(True)


M = Match(duel.FFA, 6, seed=47, setup=three_d)
check("3D: the guests heard STARTS: 3D in START", all(d_.starts3d for d_ in M.d))
ys = [abs(wpos(g_)[1]) for g_ in M.g]
check("3D: in the game, someone starts above and someone below", sum(1 for y in ys if y > 1000) == 2, str(ys))
check("3D: the joined page's host settings carry it", M.d[1].host_p.copt & duel.COPT_3D)
M = Match(duel.FFA, 8, seed=48)
pos = [tuple(round(c) for c in wpos(g_)) for g_ in M.g]
check("238: eight players in one free for all, all flying, round the circle apart",
      all(d_.flying for d_ in M.d) and len(set(pos)) == 8 and len(M.d[0].guests) == 7, str(pos))
M.fly(30)
check("238: ... and each sees the seven others", all(len(kind(g_, "player")) == 7 for g_ in M.g),
      str([len(kind(g_, "player")) for g_ in M.g]))

# ---- build 240: each player's ship (ships.PLAY_SHIPS, the Cobra's specs), the host's LASER ----
from ace_commander import ships as ships_
check("240: eighteen ships, the Cobra Mk III first, no station craft or stations",
      len(ships_.PLAY_SHIPS) == 18 and ships_.PLAY_SHIPS[0] == ships_.COBRA
      and not set(ships_.PLAY_SHIPS) & {"SHUTTLE", "TRANSPORTER", "CORIOLIS", "DODO"})
check("240: every one of them is in the game's ships", all(n in M.g[0].types for n in ships_.PLAY_SHIPS))
check("240: an unknown number is the Cobra", ships_.play_ship(None, 99) == ships_.COBRA
      and ships_.play_ship({"COBRA MK III": 1}, 2) == ships_.COBRA)


def pick_ships(h):
    h.step_laser_kind(1)        # BEAM for everyone


M = Match(duel.FFA, 3, seed=49, setup=pick_ships)
check("240: the guests heard LASER: BEAM in START", all(d_.laser_i == 1 for d_ in M.d))
check("240: everyone flies a beam laser", all(g_.lasers[0] == "beam" for g_ in M.g),
      str([g_.lasers[0] for g_ in M.g]))
M = Match(duel.FFA, 3, seed=50, ship_is=(0, 2, 11))     # Cobra Mk III, Python, Worm
M.fly(30)
gs_ = M.g
check("242: each flies its own ship as in the main game (speed, toughness, pylons)",
      [g_.ship_name for g_ in gs_] == ["COBRA MK III", "PYTHON", "WORM"]
      and gs_[1].max_speed < gs_[0].max_speed and gs_[1].tough > gs_[0].tough > gs_[2].tough
      and [g_.max_missiles for g_ in gs_] == [4, 4, 0],
      str([(g_.ship_name, g_.max_speed, g_.tough, g_.max_missiles) for g_ in gs_]))
check("242: the host's laser on every mount: Cobra and Python all four, the Worm front only",
      gs_[0].lasers == ["pulse"] * 4 and gs_[1].lasers == ["pulse"] * 4
      and gs_[2].lasers == ["pulse", None, None, None], str([g_.lasers for g_ in gs_]))
gk = game.Game(SHIPS, 1)
ships_.fit_play(gk, "ANACONDA", "beam")
check("242: the Anaconda (not sold): Elite's 7 missiles, four mounts",
      gk.max_missiles == 7 and gk.lasers == ["beam"] * 4, str((gk.max_missiles, gk.lasers)))
ships_.fit_play(gk, "SIDEWINDER", "beam")
check("242: the Sidewinder: front and rear, one pylon", gk.max_missiles == 1
      and gk.lasers == ["beam", "beam", None, None], str((gk.max_missiles, gk.lasers)))
seen_ = {o.net_slot: o.bp.name for o in gs_[0].objs if o.kind == "player"}
check("240: the host sees the Python and the Worm, at their own sizes (to hit)",
      sorted(seen_.values()) == ["PYTHON", "WORM"], str(seen_))
ar_ = {o.bp.name: o.area for o in gs_[0].objs if o.kind == "player"}
cob = gs_[0].types["COBRA MK III"]
check("240: hit sizes follow the model: the Python bigger than a Cobra, the Worm smaller",
      ar_["PYTHON"] > cob.area > ar_["WORM"] >= 400 and duel.player_area(gs_[0], cob) == 0,
      str(ar_))

a = ace_commander.AceCommander()
a.menu = a.choices().index("COMBAT PRACTICE")
bs.tick(a, fresh=["CONFIRM"])           # its page
bs.tick(a, fresh=["JOYDOWN"])
bs.tick(a, fresh=["JOYDOWN"])           # SHIP
bs.tick(a, fresh=["JOYRIGHT"])          # -> COBRA MK I
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("240: the practice page's SHIP line", a.p_sel == 2 and a.mp_ship == 1
      and any(t in ("< COBRA MK I >", "< KITE >") for t in texts), str(texts))
bs.tick(a, fresh=["JOYUP"])             # (C on SHIP opens the picker: fly from LEVEL)
bs.tick(a, fresh=["JOYUP"])
bs.tick(a, fresh=["CONFIRM"])
check("242: practice flies the Cobra Mk I as in the main game", a.game.ship_name == "COBRA MK I"
      and a.game.max_speed < 40.0 and a.game.max_missiles == 2, "%s %s %s" % (a.game.ship_name, a.game.max_speed, a.game.ecm))

a = ace_commander.AceCommander()
a.menu = a.choices().index("COMBAT PRACTICE")
bs.tick(a, fresh=["CONFIRM"])
a.p_sel = 2
bs.tick(a, fresh=["CONFIRM"])           # C on SHIP: the picker
check("240: C on SHIP opens the ship picker", a.mode == "ships" and a.ship_from == "practice")
a.ship_sel = a.mp_ship = 0
bs.tick(a, fresh=["JOYDOWN"])
bs.tick(a, fresh=["JOYDOWN"])
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("240: the picker shows the ship and what it is (245: no 'n of 18', no page name)",
      "SELECT SHIP" not in texts and not any(t.endswith("of 18") for t in texts)
      and ("PYTHON" in texts or "BULWARK" in texts) and any(t.startswith("trader") for t in texts),
      str(texts))
check("240: looking doesn't change the ship flown", a.mp_ship == 0)
bs.tick(a, fresh=["CANCEL"])
check("240: F goes back with the ship you had", a.mode == "practice" and a.mp_ship == 0)
bs.tick(a, fresh=["CONFIRM"])
bs.tick(a, fresh=["JOYUP"])
bs.tick(a, fresh=["CONFIRM"])
check("240: C chooses it and goes back", a.mode == "practice"
      and a.mp_ship == len(ships_.PLAY_SHIPS) - 1, str(a.mp_ship))

# ---- build 243: their rear and side lasers drawn that way (the pose's view bits) ----
from ace_commander import netplay as np_
d0 = M.d[0]
o = game.Obj(M.g[0].types["COBRA MK III"], "player", 0.0, 0.0, 1000.0)   # ahead, nose away
o.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
d0._beam_at_me(o, 0)
front = o.beam
o.beam = 0.0
d0._beam_at_me(o, 1)
check("243: a ship facing away, its front laser not at us, its rear one at us",
      front == 0 and o.beam > 0, "%s %s" % (front, o.beam))
o2 = game.Obj(M.g[0].types["COBRA MK III"], "player", 1000.0, 0.0, 0.0)  # to our right, nose ahead
o2.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
d0._beam_at_me(o2, 3)
r_ = o2.beam
d0._beam_at_me(o2, 2)
check("243: a ship on our right, its left laser at us, its right one not", r_ == 0 and o2.beam > 0)
M.g[1].view = 1
M.g[1].beam = 0.2
M.fly(4)
check("243: the pose sends the view", (M.d[0].roster[1].flags >> np_.VIEW_SHIFT) & 3 == 1,
      str(M.d[0].roster[1].flags))
M.g[1].view = 0

# ---- build 243: the host's SHIP for everyone and FITTED ----
gk = game.Game(SHIPS, 1)
ships_.fit_play(gk, "WORM", "beam", 3)
check("243: FITTED ALL VIEWS gives even the Worm four lasers", gk.lasers == ["beam"] * 4)
ships_.fit_play(gk, "PYTHON", "pulse", 1)
check("243: FITTED FRONT gives the Python one", gk.lasers == ["pulse", None, None, None])


def host_picks(h):
    h.step_host_ship(3)         # PYTHON for everyone
    h.step_fit(2)               # FRONT + REAR
    h.step_laser_kind(2)        # MILITARY


M = Match(duel.FFA, 3, seed=52, setup=host_picks, ship_is=(0, 11, 6))
M.fly(30)
check("243: the guests heard SHIP, FITTED and LASER in START",
      all(d_.host_ship == 3 and d_.fit_i == 2 and d_.laser_i == 2 for d_ in M.d))
check("243: everyone flies the host's Python, front and rear military lasers",
      all(g_.ship_name == "PYTHON" and g_.lasers == ["military", "military", None, None] for g_ in M.g),
      str([(g_.ship_name, g_.lasers) for g_ in M.g]))
check("243: and sees the others as Pythons",
      all(o.bp.name == "PYTHON" for g_ in M.g for o in g_.objs if o.kind == "player"))



def side_ships(h):
    h.step_host_ship(3)         # PYTHON for red
    h.step_host_ship(12, 1)     # WORM for blue (build 245)


M = Match(duel.TEAMS, 4, seed=53, setup=side_ships, ship_is=(0, 11, 6, 2))
M.fly(30)
check("245: the guests heard both sides' SHIPs in START",
      all(d_.host_ship == 3 and d_.host_ship2 == 12 for d_ in M.d))
check("245: each side flies its own host ship",
      all(g_.ship_name == ("WORM" if M.d[k].team_of(M.d[k].slot) else "PYTHON")
          for k, g_ in enumerate(M.g)), str([(M.d[k].team_of(M.d[k].slot), g_.ship_name)
                                             for k, g_ in enumerate(M.g)]))
check("245: and sees the others as their side's ship",
      all(o.bp.name in ("PYTHON", "WORM") for g_ in M.g for o in g_.objs if o.kind == "player")
      and any(o.bp.name == "WORM" for g_ in M.g for o in g_.objs if o.kind == "player"))
check("245: the lines are named by side", M.d[0].host_ship_label(0) == "RED SHIP"
      and M.d[0].host_ship_label(1) == "BLUE SHIP", M.d[0].host_ship_label(1))
d_ = M.d[0]
d_.set_mode(duel.FFA)
d_.host_ship, d_.host_ship2 = 0, 12
check("245: with no teams the second side's ship is ignored", d_.ship_of(5, 1) == 5)

# other players' lasers at someone else: drawn on your screen too (Brian, 2026-12-08)
g = game.Game(SHIPS)
bp = g.types["COBRA MK III"]
shooter = game.Obj(bp, "player", 0.0, 0.0, 2000.0)
shooter.beam_rgb = (0.0, 1.0, 0.0)
prey = game.Obj(bp, "player", 1500.0, 0.0, 2000.0)
g.objs = [shooter, prey]
shooter.m = [0.0, 0.0, -1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0]   # nose along +x: at prey
D = duel.Duel(Link(Air(), bytes([2, 0, 0, 0, 7, 1])), "ME", 0)
D._beam_at_me(shooter, 0, True)
check("far beam: aimed at another player, not at me: drawn their way",
      shooter.beam == 0 and shooter.beam_far > 0 and shooter.beam_way[0] > 0.99)


class LineCtx:
    def __init__(self):
        self.lines = []
        self.line_width = 1.0

    def __getattr__(self, n):
        return lambda *a, **k: self

    def move_to(self, x, y):
        self.at = (x, y)
        return self

    def line_to(self, x, y):
        self.lines.append((self.at, (x, y)))
        return self


c = LineCtx()
cockpit._far_beam(c, g, shooter)
(ax, ay), (bx, by) = c.lines[-1]
px = 1500.0 * cockpit.FOCAL / 2000.0
check("far beam: from the shooter to the player it is aimed at", c.lines and abs(bx - px) < 2,
      str(c.lines))
shooter.m = [-1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, -1.0]  # nose at me
shooter.beam = shooter.beam_far = 0.0
D._beam_at_me(shooter, 0, True)
check("far beam: aimed at me: the old beam into my cockpit instead", shooter.beam > 0
      and shooter.beam_far == 0)
npc = game.Obj(bp, "npc", 0.0, 0.0, 2000.0)
npc.m = [0.0, 0.0, -1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0]
D._beam_at_me(npc)
check("far beam: a pirate's at someone else: not drawn (players only)", npc.beam_far == 0)

# other players' missiles at someone else: a harmless copy on your screen (Brian, 2026-12-09)
M = Match(duel.FFA, 3, seed=6)
M.fly(30)
a_, b_, c_ = M.d
ga, gb, gc = M.g
tb = a_.roster[b_.slot].ship            # B's ship as A sees it
mo = game.Obj(ga.missile_bp, "pmissile", 0.0, -40.0, 80.0)
mo.target = tb
mo.t = 8.0
mo.ghost = True
ga.objs.append(mo)
a_.missile_fired(mo, tb)
M.fly(2)
copies = [o for o in gc.objs if o.kind == "pmissile" and not o.dead]
check("missiles: C sees a copy of A's missile at B, homing on B's ship, harmless",
      len(copies) == 1 and copies[0].ghost and copies[0].target is c_.roster[b_.slot].ship
      and len(c_.watched) == 1)
check("missiles: B has it incoming (as before)", len(b_.incoming) == 1)
e0 = gc.shield
for _ in range(int(14 / DT)):
    M.fly(1)
    if not b_.incoming and not c_.watched:
        break
check("missiles: when B's game says GONE, C's copy goes too", not c_.watched
      and not [o for o in gc.objs if o.kind == "pmissile" and not o.dead])
check("missiles: C took no harm from it", gc.shield >= e0)

# ---- build 282 (Brian): in STATION RAID a raider docks once the shield is down ------------


def raid(seed, teams=(0, 1), down=True):
    """ANN and BEN at a station with no pirates of the computer's, its shield down or up."""
    R = Match(duel.SRAID, 2, seed=seed, teams=teams, pirates=False)
    R.fly(3)
    if down:
        shield_down(R)
        R.fly(int(0.4 / DT))
    return R


def shield_down(R):
    c_ = R.d[0].convoy
    c_.energy -= R.d[0].shield
    R.fly(1)
    R.d[0].shield_quiet = -999.0            # (it stays down)


def at_slot(R, i, speed, side=False, out=600.0):
    """Player i that far out of the slot (or off the station's side), heading for it."""
    d_, g_ = R.d[i], R.g[i]
    k = d_.convoy.bp.front + out
    g_.set_anchor(*(duel._pose(k, 0.0, 0.0, -1.0, 0.0, 0.0) if side
                    else duel._pose(0.0, 0.0, k, 0.0, 0.0, -1.0)))
    d_._place_marks(g_)
    d_._place_convoy(g_)
    g_.speed, g_.shield, g_.msg_t = speed, 100.0, 0.0


def fly_in(R, i, speed, secs, **kw):
    at_slot(R, i, speed, **kw)
    seen = []
    for _ in range(int(secs / DT)):
        if not R.d[i].frozen():
            R.g[i].speed = speed
        R.fly(1, {i: (0.0, 0.0, 0.0, False, False)})
        if R.g[i].msg_t > 0 and R.g[i].msg not in seen:
            seen.append(R.g[i].msg)
        if R.d[i].dock_t > 0:
            break
    return seen


R = raid(240)
check("raid: SHIELDS DOWN: the raider is told to dock, the defender as before",
      R.g[1].msg == "SHIELDS DOWN: DOCK NOW" and R.g[0].msg == "STATION SHIELDS DOWN",
      "%s / %s" % (R.g[1].msg, R.g[0].msg))
said_ = fly_in(R, 1, 15.0, 4)
R.fly(int(0.4 / DT))
check("raid: slowly into the slot: docked, once, for both", R.d[0].docked == 1 and R.d[1].docked == 1
      and R.d[1].dock_t > 0, "%d %d %.1f %s" % (R.d[0].docked, R.d[1].docked, R.d[1].dock_t, said_))
check("raid: each told", R.g[1].msg == "YOU DOCKED 1/3" and R.g[0].msg == "PIRATE DOCKED 1/3",
      "%s / %s" % (R.g[1].msg, R.g[0].msg))
check("raid: unhurt, not a death or a kill", R.g[1].shield == 100.0 and not R.g[1].over
      and R.d[1].deaths == 0 and sum(R.d[0].scores) == 0)
p0_ = R.g[1].world_pose()[:3]
check("raid: at our start, held, no weapons", math.hypot(*p0_) > 3000 and R.d[1].frozen()
      and R.g[1].weapons_off and not R.d[0].frozen(), str(p0_))
R.fly(int((R.d[1].respawn_time() + 0.5) / DT), {1: (0.0, 0.0, 0.0, False, False)})
check("raid: then off again", R.d[1].dock_t <= 0 and not R.d[1].frozen() and R.g[1].speed > 0
      and not R.g[1].weapons_off)
for n_ in (2, 3):
    fly_in(R, 1, 15.0, 4)
    R.fly(int((R.d[1].respawn_time() + 0.5) / DT))
    check("raid: again: %d, the round goes on" % n_, R.d[0].docked == n_ and R.d[0].result == 0)
fly_in(R, 1, 15.0, 4)
R.fly(int(0.4 / DT))
check("raid: the fourth wins it for the raiders", [d_.result for d_ in R.d] == [2, 2], str([d_.result for d_ in R.d]))
R.fly(int((duel.RESULT_FOR + 1) / DT))
check("raid: the next round starts afresh", R.d[0].match == 1 and R.d[0].docked == 0 and R.d[1].docked == 0
      and R.d[1].dock_t <= 0)

R = raid(241)
said_ = fly_in(R, 1, 40.0, 1.5, out=1400.0)
check("raid: too fast: told to slow down, a crash, not docked", "SLOW DOWN TO DOCK" in said_ and R.d[0].docked == 0
      and R.g[1].shield < 100.0, "%s %d %.0f" % (said_, R.d[0].docked, R.g[1].shield))
fly_in(R, 1, 15.0, 3, side=True)
check("raid: into its side: a crash, not docked", R.d[0].docked == 0 and R.g[1].shield < 100.0)
fly_in(R, 0, 15.0, 3)
check("raid: a defender doesn't dock", R.d[0].docked == 0 and R.d[0].dock_t <= 0)
R.g[1].speed = 15.0
R.d[0]._claim(0, duel.DOCK, 0)
R.d[0].shield = 500.0
R.d[0]._claim(1, duel.DOCK, 0)
check("raid: the host refuses a defender's, or with the shield up", R.d[0].docked == 0)

R = raid(242, down=False)
fly_in(R, 1, 15.0, 3)
check("raid: the shield up: a crash, not docked", R.d[0].docked == 0 and R.g[1].shield < 100.0)

R = raid(243, teams=(1, 0))                 # the host raids
fly_in(R, 0, 15.0, 4)
R.fly(int(0.4 / DT))
check("raid: the host docks too", R.d[0].docked == 1 and R.d[1].docked == 1 and R.g[0].msg == "YOU DOCKED 1/3"
      and R.g[1].msg == "PIRATE DOCKED 1/3" and R.d[0].dock_t > 0 and not R.d[1].frozen(),
      "%s / %s" % (R.g[0].msg, R.g[1].msg))

# ---- build 279 (Brian): KILLS TO WIN in free for all, co-op's pirate kills ------------------
rows_of = ace_commander.ace.AceCommander._host_rows
hk = duel.Duel(Link(Air(), bytes([2, 0, 0, 0, 8, 7])), "ANN", 1)
hk.host(duel.FFA)
check("279: KILLS TO WIN on the HOSTING page, 10 by default", "kills" in rows_of(hk) and hk.kills_to_win == 10)
seen_k = []
for _ in range(len(duel.KILLS_CHOICES)):
    hk.step_kills(1)
    seen_k.append(hk.kills_to_win)
    check("279: %d there and back on the air" % hk.kills_to_win, duel.kills_from(hk.copt()) == hk.kills_to_win)
check("279: steps up and round", seen_k == [15, 20, 25, 30, 50, 3, 5, 10], str(seen_k))
hk.kills_to_win = 50
for m_ in range(len(duel.MODE_NAMES)):
    hk.set_mode(m_)
    if m_ != duel.FFA:
        check("279: only in free for all: %s" % duel.MODE_NAMES[m_], "kills" not in rows_of(hk)
              and hk.copt() >> duel.COPT_KILLS_SHIFT == 0)
check("279: an older host's byte is 10", duel.kills_from(0b11111) == 10)


def first_to_3(h):
    h.kills_to_win = 3


M = Match(duel.FFA, 3, seed=79, setup=first_to_3)
M.fly(5)
check("279: the guests have the host's", [d_.win_kills() for d_ in M.d] == [3, 3, 3])
check("281: the score is of how many: 0/3", M.d[1].hud_rows()[3][0] == "of"
      and M.d[1].hud_rows()[3][3:5] == (0, 3), str(M.d[1].hud_rows()))


class Rects:
    """How far left and right the score line's rectangles go."""
    lo, hi = 999, -999

    def rgb(self, *a): return self

    def fill(self): return self

    def rectangle(self, x, y, w, h):
        self.lo, self.hi = min(self.lo, x), max(self.hi, x + w)
        return self


for me_, best_, win_ in ((0, 0, 3), (2, 3, 5), (9, 11, 50), (48, 49, 50), (12, 12, 15)):
    M.d[1].scores[:] = [best_, me_, 0] + [0] * (len(M.d[1].scores) - 3)
    M.d[1].kills_to_win, M.d[1].hud_cache = win_, None
    c_ = Rects()
    cockpit.draw_net_line(c_, M.g[1], -98)
    check("281: the score line is centred: %d | %d/%d" % (me_, best_, win_), abs(c_.lo + c_.hi) <= 5     # (a 1 is thin)
          and -60 <= c_.lo and c_.hi <= 60, "%s to %s" % (c_.lo, c_.hi))
M.d[1].scores[:] = [0] * len(M.d[1].scores)
M.d[1].kills_to_win, M.d[1].hud_cache = 3, None
for m_ in range(len(duel.MODE_NAMES)):      # and in every other mode
    O = Match(m_, 2, seed=70 + m_, teams=(0, 1) if duel.TEAMED[m_] else None)
    O.fly(3)
    for s0_, s1_ in ((2, 3), (9, 10)):
        O.d[0].scores[:2] = [s0_, s1_]
        O.d[0].team[:] = [s0_, s1_]
        O.d[0].hud_cache = None
        c_ = Rects()
        cockpit.draw_net_line(c_, O.g[0], -98)
        check("281: the score line is centred: %s, %d and %d" % (duel.MODE_NAMES[m_], s0_, s1_),
              c_.hi > c_.lo and abs(c_.lo + c_.hi) <= 5, "%s to %s" % (c_.lo, c_.hi))
check("279: and on their HUD", M.d[1].hud()[0][0] == "KILLS 0  BEST 0/3", str(M.d[1].hud()))

# what a match opens with is over the countdown (Brian, 2026-12-25: FIRST TO 5 never seen: the
# countdown's numbers replaced it on the next frame)
from PIL import ImageFont
from badge_stubs import PilCtx
from ace_commander import cockpit


class Texts(PilCtx):
    """What was written, and how wide the widest was, but for the countdown's own number."""

    def text(self, s):
        self.said = getattr(self, "said", []) + [s]
        if len(s) > 3:
            self.widest = max(getattr(self, "widest", 0),
                              self.d.textlength(s, font=ImageFont.truetype(
                                  "DejaVuSans.ttf", int(self.font_size * self.s))) / self.s)
        return PilCtx.text(self, s)


def on_screen(g_):
    c_ = Texts(2)
    cockpit.draw_countdown(c_, g_)
    return getattr(c_, "said", []), getattr(c_, "widest", 0)


duel.COUNTDOWN, count_was = 3.0, duel.COUNTDOWN
M.d[1]._new_match(M.g[1])
M.d[1].match = 1
M.d[1].opening = M.d[1]._round_say()
M.d[1]._countdown(M.g[1], DT)
check("opening: a later round's", "ROUND 2: FIRST TO 3" in on_screen(M.g[1])[0], str(on_screen(M.g[1])))
WANT = {duel.DUEL: ("VS BEN", "VS ANN"), duel.FFA: ("FREE FOR ALL: FIRST TO 10",) * 2,
        duel.TEAMS: ("RED TEAM", "BLUE TEAM"), duel.CTF: ("RED TEAM", "BLUE TEAM"),
        duel.RAID: ("DEFEND THE CONVOY", "RAID THE CONVOY"), duel.SRAID: ("DEFEND THE STATION", "RAID THE STATION")}
for m_ in range(len(duel.MODE_NAMES)):
    O = Match(m_, 2, seed=90 + m_, teams=(0, 1) if duel.TEAMED[m_] else None)
    want_ = WANT.get(m_, (duel.MODE_NAMES[m_],) * 2)
    for n_ in (1, 30, 30):              # 3, 2, 1
        O.fly(n_)
        for i_ in (0, 1):
            said_, w_ = on_screen(O.g[i_])
            check("opening: %s, player %d, at %s" % (duel.MODE_NAMES[m_], i_, O.g[i_].msg),
                  O.g[i_].msg.isdigit() and want_[i_] in said_ and w_ <= 184, "%s %d" % (said_, w_))
    O.fly(40)
    check("opening: %s: gone at GO" % duel.MODE_NAMES[m_], O.d[0].count_t == 0
          and not any(w_ in on_screen(O.g[0])[0] for w_ in want_), str(on_screen(O.g[0])))
duel.COUNTDOWN = count_was
M = Match(duel.FFA, 3, seed=79, setup=first_to_3)
M.fly(5)
for n_ in range(3):                     # BEN (slot 1) destroys CAT three times
    check("279: no winner at %d kills" % n_, M.d[0].result == 0 and M.d[0].scores[1] == n_, str(M.d[0].scores))
    M.d[2].last_by, M.d[2].last_by_t = 1, 0.0
    M.g[2]._hurt(1000.0)
    M.fly(int((duel.RESPAWN + 1) / DT) if n_ < 2 else 5)
check("279: the third wins it, for everyone", [d_.result for d_ in M.d] == [11, 11, 11], str([d_.result for d_ in M.d]))
M.d[0].kills_to_win = 5
M.d[0].mode = duel.DUEL
check("279: a duel's own limit as before", M.d[0].win_kills() == duel.FFA_WIN)

for mode_ in (duel.COOP, duel.SCOOP):
    nm_ = duel.MODE_NAMES[mode_]
    M = Match(mode_, 2, seed=90 + mode_, setup=lambda h: h.set_ff(True))
    M.fly(int((duel.WAVE_FIRST + duel.FLANK_DELAY) / DT) + 10)
    pir_ = [o for o in kind(M.g[1], "npc") if o.net_id]
    check("279: %s: pirates to destroy" % nm_, len(pir_) >= 1, str(len(pir_)))
    M.d[1].npc_laser(pir_[0], 4000.0)
    M.fly(4)
    check("279: %s: BEN's pirate counted for BEN, on his HUD too" % nm_,
          M.d[1].my_kills == 1 and M.d[1].game_kills == 1 and M.d[0].my_kills == 0
          and M.d[1].hud_rows()[-1][:4] == ("num", 58, 0, 1), "%s %s" % (M.d[1].my_kills, M.d[1].hud_rows()[-1]))
    M.d[0].last_by, M.d[0].last_by_t = 1, 0.0       # friendly fire: not a kill
    M.g[0]._hurt(1000.0)
    M.fly(4)
    check("279: %s: a team-mate destroyed isn't one" % nm_, M.d[1].my_kills == 1 and M.d[0].my_deaths == 1)
    M.d[0]._set_state(0, 1, M.d[0].mtime, M.d[0].scores, M.d[0].team, M.d[0].carrier, M.d[0].hp)
    M.fly(4)
    said = [l[0] for l in M.d[1].over_lines()]
    check("279: %s: PIRATES and DEATHS on the round's end" % nm_, "ROUND: PIRATES 1  DEATHS 0" in said
          and "GAME: PIRATES 1  DEATHS 0" in said,
          str(said))
    left_ = [o for o in kind(M.g[1], "npc") if o.net_id]
    if left_:                           # a pirate shot after the round is over: no score
        M.d[1].npc_laser(left_[0], 4000.0)
        M.fly(4)
        check("279: %s: none once the round is over" % nm_, M.d[0].scores[1] == 1 and M.d[1].my_kills == 1)
    M.fly(int((duel.RESULT_FOR + 1) / DT))
    check("279: %s: the next round from 0, the game's kept" % nm_, M.d[1].match == 1 and M.d[1].my_kills == 0
          and M.d[1].game_kills == 1, "%s %s %s" % (M.d[1].match, M.d[1].my_kills, M.d[1].game_kills))

if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL MULTIPLAYER TESTS PASSED")
