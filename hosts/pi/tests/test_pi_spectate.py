"""The spectator (hosts/pi/spectate.py, build 178): a Pi watching a multiplayer game on a
pretend radio, with no ship. It must:
- hear the roster, the poses, the pirates, the scores, the kills and the missiles;
- fly its own copy of each missile close to the real one;
- never send.

    python3 hosts/pi/tests/test_pi_spectate.py
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PI))
sys.path.insert(0, PI)
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs    # noqa: E402

bs.install()
import importlib            # noqa: E402

PKG = os.path.basename(REPO)
pkg = importlib.import_module(PKG)
duel = importlib.import_module(PKG + ".duel")
game = importlib.import_module(PKG + ".game")
rules = importlib.import_module(PKG + ".rules")
import spectate             # noqa: E402

SHIPS = pkg.ace.SHIPS
DT = 0.04
fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


class Air:
    def __init__(self):
        self.links = []


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox, self.sent = air, ident, [], 0
        air.links.append(self)

    def send(self, msg):
        self.sent += 1
        for l in self.air.links:
            if l is not self:
                l.inbox.append((self.id, bytes(msg)))

    def recv(self):
        if self.inbox:
            host, msg = self.inbox.pop(0)
            return bytearray(host), bytearray(msg)
        return None, None


NAMES = ("ANN", "BEN", "CAT", "DAN")


class Match:
    """n players (the first hosts mode) and a spectator, all on one radio."""

    def __init__(self, mode, n, seed=1):
        self.air = Air()
        self.slink = Link(self.air, bytes([9, 9, 9, 9, 9, seed]))
        self.s = spectate.Spectator(self.slink)
        self.d = [duel.Duel(Link(self.air, bytes([2, 0, 0, 0, seed, i + 1])), NAMES[i], i + 1)
                  for i in range(n)]
        h = self.d[0]
        h.host(mode)
        self.lobby()
        for j in self.d[1:]:
            j.join(j.hosts()[0])
            self.lobby()
        self.lobby()
        assert h.start_game(), h.can_start()
        self.g = []
        for i in range(n):
            random.seed(seed * 10 + i)
            g = game.Game(SHIPS)
            g.rules = rules.GameRules(False)
            self.g.append(g)
        h.start(self.g[0])
        self.lobby(2)
        for d_, g_ in zip(self.d[1:], self.g[1:]):
            d_.start(g_)
        for g_ in self.g:
            g_.speed = 0.0

    def lobby(self, n=8):
        for _ in range(n):
            for d_ in self.d:
                if not d_.flying:
                    d_.lobby_step(DT)
            self.s.step(DT)

    def fly(self, n, extra=()):
        for _ in range(n):
            for d_, g_ in zip(self.d, self.g):
                if d_.flying:
                    g_.step(DT, 0.0, 0.0, -1.0, False, False)
                    d_.flight_step(g_, DT)
            self.s.step(DT)
            for e in extra:
                e.step(DT)


def wpos(g):
    return g.world_pose()[:3]


# ---- the lobby: the host's game is listed --------------------------------------------
air = Air()
s = spectate.Spectator(Link(air, b"\x09" * 6))
h = duel.Duel(Link(air, bytes([2, 0, 0, 0, 1, 1])), "ANN", 1)
h.host(duel.FFA)
for _ in range(10):
    h.lobby_step(DT)
    s.step(DT)
check("lobby: the host's game listed, not flying",
      s.games() == [(h.link.id, "ANN", duel.FFA, 1, False)], s.games())

# ---- four players, free for all ------------------------------------------------------
M = Match(duel.FFA, 4)
M.fly(5)
S = M.s
check("ffa: watching, from the start", S.flying and S.host_id == M.d[0].link.id)
check("ffa: the roster: slots 0-3, by name, in their colours",
      [(p.slot, p.name, p.colour) for p in S.players_in()]
      == [(0, "ANN", 1), (1, "BEN", 2), (2, "CAT", 3), (3, "DAN", 4)],
      [(p.slot, p.name, p.colour) for p in S.players_in()])
check("ffa: every player where their game has them",
      all(math.dist(p.pos, wpos(g_)) < 50 for p, g_ in zip(S.players_in(), M.g)),
      [(p.pos, wpos(g_)) for p, g_ in zip(S.players_in(), M.g)])
check("ffa: their headings", all(abs(p.m[8] - g_.world_pose()[3][8]) < 0.01
                                 for p, g_ in zip(S.players_in(), M.g)))
M.g[1].speed = 20.0
M.fly(25)
check("ffa: a moving ship followed (carried on between poses)",
      math.dist(S.players_in()[1].pos, wpos(M.g[1])) < 60, (S.players_in()[1].pos, wpos(M.g[1])))
M.g[1].speed = 0.0

# a kill: A's laser on C, then C destroyed
M.fly(1)
M.d[2].last_by, M.d[2].last_by_t = 0, 0.0
M.g[2]._hurt(1000.0)
M.fly(10)
check("ffa: the kill in the feed", any(t == "ANN > CAT" for t, _ in S.feed), S.feed)
check("ffa: the score from the host's STATE", S.kills_of(S.roster[0]) == 1 and S.state_seen,
      S.scores)
check("ffa: an explosion where C was", any(math.dist(b[:3], wpos(M.g[2])) < 300 for b in S.booms),
      (S.booms, wpos(M.g[2])))

# a missile: ANN fires at DAN; DAN's game flies it; the spectator flies a copy
M.fly(int(duel.RESPAWN / DT) + 5)
dan = [o for o in M.g[0].objs if o.kind == "player" and o.label == "DAN"][0]
ghost = game.Obj(M.g[0].missile_bp, "pmissile", 0.0, -40.0, 80.0)
M.d[0].missile_fired(ghost, dan)
M.fly(3)
check("missile: the spectator has it", (0, ghost.net_id) in S.shots, list(S.shots))
check("missile: in the feed", any(t == "ANN > DAN: MISSILE" for t, _ in S.feed), S.feed)
real = next(iter(M.d[3].incoming.values()))
gap = []
for _ in range(60):
    M.fly(1)
    shot = S.shots.get((0, ghost.net_id))
    if shot is None or real.dead:
        break
    gap.append(math.dist(shot.pos, M.g[3].world_point(real.x, real.y, real.z)))
check("missile: the copy follows the real one (DAN's game) closely",
      len(gap) > 30 and max(gap) < 150, "%d frames, most %.0f" % (len(gap), max(gap or [0])))
print("     (drift at a still target: most %.0f over %d frames)" % (max(gap), len(gap)))
M.fly(300)
check("missile: GONE ends the copy", (0, ghost.net_id) not in S.shots)
check("missile: its end in the feed: HIT", any(t == "ANN > DAN: HIT" for t, _ in S.feed), S.feed)

# a missile at a target that turns hard and flies (the worst case for the copy)
ghost = game.Obj(M.g[0].missile_bp, "pmissile", 0.0, -40.0, 80.0)
ben = [o for o in M.g[0].objs if o.kind == "player" and o.label == "BEN"][0]
M.d[0].missile_fired(ghost, ben)
M.fly(3)
real = next(iter(M.d[1].incoming.values()))
gap = []
ben0 = wpos(M.g[1])
nose0 = M.g[1].world_pose()[3][6:9]
M.g[1].speed = 30.0
for _ in range(150):
    for d_, g_ in zip(M.d, M.g):
        if d_.flying:
            g_.step(DT, 1.0 if g_ is M.g[1] else 0.0, 0.5 if g_ is M.g[1] else 0.0, 0.0, False, False)
            d_.flight_step(g_, DT)
    S.step(DT)
    shot = S.shots.get((0, ghost.net_id))
    if shot is None or real.dead:
        break
    gap.append(math.dist(shot.pos, M.g[1].world_point(real.x, real.y, real.z)))
check("missile: BEN really flew and turned", math.dist(ben0, wpos(M.g[1])) > 1000
      and sum(a * b for a, b in zip(nose0, M.g[1].world_pose()[3][6:9])) < 0.9,
      (math.dist(ben0, wpos(M.g[1])),))
print("     (drift at a turning target: most %.0f over %d frames)" % (max(gap or [0]), len(gap)))
check("missile: at a turning target, still close", gap and max(gap) < 400, max(gap or [0]))
M.g[1].speed = 0.0
M.fly(300)

# arriving late: a second spectator has the roster within a second
late = spectate.Spectator(Link(M.air, b"\x08" * 6))
M.fly(int(duel.FLY_HELLO_EVERY / DT) + 3, extra=(late,))
check("late: watching with the roster", late.flying and len(late.roster) == 4,
      len(late.roster))
check("late: and the poses", all(p.pos is not None for p in late.players_in()))

# leaving: a guest, then the host
M.d[3].stop(M.g[3])
M.fly(3)
check("leave: DAN LEFT, the rest go on", S.flying and 3 not in S.roster
      and any(t == "DAN LEFT" for t, _ in S.feed), S.feed)
M.d[0].stop(M.g[0])
M.fly(3)
check("leave: the host leaves: the game is over", not S.flying and S.ended is not None, S.ended)

check("never sends", M.slink.sent == 0 and late.link.sent == 0, M.slink.sent)

# ---- convoy co-op: pirates and the convoy ----------------------------------------------
M = Match(duel.COOP, 2, seed=5)
M.fly(int(duel.WAVE_FIRST / DT) + 10)
S = M.s
pir = [o for o in M.g[0].objs if o.kind == "ship" and not o.dead]
check("coop: the pirates heard", len(S.npcs) >= len(pir) >= 1, (len(S.npcs), len(pir)))
check("coop: where the host has them", all(
    min(math.dist(M.g[0].world_point(o.x, o.y, o.z), n.pos) for n in S.npcs.values()) < 150
    for o in pir))
conv = [o for o in M.g[0].objs if o.kind == "convoy"][0]
check("coop: the convoy where the host has it",
      math.dist(S.convoy_pos(), M.g[0].world_point(conv.x, conv.y, conv.z)) < 50,
      (S.convoy_pos(), M.g[0].world_point(conv.x, conv.y, conv.z)))
check("coop: the convoy and the station in marks()",
      [k for k, _, _ in S.marks()] == ["convoy", "station"])
check("coop: never sends", M.slink.sent == 0)

# ---- a duel: no STATE, the kills counted from the poses ----------------------------------
M = Match(duel.DUEL, 2, seed=7)
M.fly(5)
S = M.s
M.g[1]._hurt(1000.0)
M.fly(5)
check("duel: BEN's death counted for ANN", S.kills_of(S.roster[0]) == 1
      and S.roster[1].deaths == 1 and any(t == "ANN > BEN" for t, _ in S.feed), S.feed)

# ---- capture the flag: the rings ------------------------------------------------------
M = Match(duel.CTF, 2, seed=8)
M.fly(5)
check("ctf: two rings in team colours", [(k, rgb) for k, _, rgb in M.s.marks()]
      == [("ring", duel.TEAM_RGB[0]), ("ring", duel.TEAM_RGB[1])])

if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("ALL PI SPECTATE TESTS PASSED")
