"""The spectator (hosts/pi/spectate.py, build 178): a Pi watching a multiplayer game on a
pretend radio, with no ship. It must:
- hear the roster, the poses, the pirates, the scores, the kills and the missiles;
- fly its own copy of each missile close to the real one;
- never send.

    python3 hosts/pi/tests/test_pi_spectate.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import Air, Link, Match, DT, duel, game, spectate   # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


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

# ---- smooth: a ship turning hard, the radio in bursts (as over Wi-Fi or the link badge) ----
import random                                   # noqa: E402
M = Match(duel.FFA, 2, seed=3)
M.fly(10)
S = M.s
rnd = random.Random(1)
real_recv, gate = S.link.recv, [True]
S.link.recv = lambda: real_recv() if gate[0] else (None, None)
M.g[1].speed = 30.0
prev, steps, heading = None, [], []
for i in range(200):
    for d_, g_ in zip(M.d, M.g):
        if d_.flying:
            g_.step(DT, 1.0 if g_ is M.g[1] else 0.0, 0.6 if g_ is M.g[1] else 0.0, 0.0, False, False)
            d_.flight_step(g_, DT)
    gate[0] = rnd.random() < 0.35               # a third of the frames hear anything
    S.step(DT)
    p = S.roster[1]
    if prev is not None:
        steps.append(math.dist(p.dpos, prev))
    prev = p.dpos
    heading.append(sum(a * b for a, b in zip(p.m[6:9], M.g[1].world_pose()[3][6:9])))
jerk = max(abs(a - b) for a, b in zip(steps[20:], steps[21:]))
print("     (turning, radio in bursts: moves %.0f a frame, the most it changes %.1f)"
      % (sum(steps) / len(steps), jerk))
check("smooth: the drawn ship moves evenly (no jumps when poses bunch up)", jerk < 15, jerk)
check("smooth: the turn predicted between poses (heading within ~11 degrees; 25 without)",
      min(heading[20:]) > 0.98, min(heading[20:]))
check("smooth: the turn rate worked out", any(abs(x) > 0.1 for x in S.roster[1].turn))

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

# ---- a duel: KILLED and the host's STATE, as every mode (build 182) -------------------------
M = Match(duel.DUEL, 2, seed=7)
M.fly(5)
S = M.s
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0     # (as ANN's laser hit would)
M.g[1]._hurt(1000.0)
M.fly(5)
check("duel: BEN's death counted for ANN", S.kills_of(S.roster[0]) == 1
      and S.roster[1].deaths == 1 and any(t == "ANN > BEN" for t, _ in S.feed), S.feed)

# ---- capture the flag: the rings ------------------------------------------------------
M = Match(duel.CTF, 2, seed=8)
M.fly(5)
check("ctf: two rings in team colours", [(k, rgb) for k, _, rgb in M.s.marks()]
      == [("ring", duel.TEAM_RGB[0]), ("ring", duel.TEAM_RGB[1])])

# ---- the laser shots counted (build 220): bits 2-4 of each pose's flags --------------
M = Match(duel.FFA, 2, seed=7)
M.fly(5)
g1 = M.g[1]
before = g1.shots_fired
dropped = [0]
for i in range(int(4.0 / DT)):
    for d_, g_ in zip(M.d, M.g):
        g_.step(DT, 0.0, 0.0, -1.0, g_ is g1, False)
        d_.flight_step(g_, DT)
    if 30 <= i < 36:            # a few of BEN's poses lost on the way to the spectator
        keep = [(h_, m_) for h_, m_ in M.slink.inbox if not (m_[2] == 1 and h_ == M.d[1].link.id)]
        dropped[0] += len(M.slink.inbox) - len(keep)
        M.slink.inbox[:] = keep
    M.s.step(DT)
M.fly(3)
st = M.s.tally.stats[1]
fired = g1.shots_fired - before
check("shots: the game counts each shot", fired > 10, fired)
check("shots: the spectator counts every one, a few lost poses too", st.counted and st.lasers == fired
      and st.shots() == fired and dropped[0] > 0, (st.lasers, fired, dropped[0]))
check("shots: none for the one not firing", M.s.tally.stats[0].lasers == 0)

# build 265: a player leaves a server's game part-way and is let back in: the spectator
# (the server's own view) takes it out, then back in at its old slot
import random as _r                                         # noqa: E402
from spectate_rig import SHIPS, rules                       # noqa: E402
air9 = Air()
srv9 = duel.Duel(Link(air9, b"\x02\x00\x00\x00\x05\x01"), "SERVER", 1)
srv9.is_server = True
srv9.host(duel.FFA)
ps9 = [duel.Duel(Link(air9, bytes([2, 0, 0, 0, 5, i + 2])), "Q%d" % i, i + 2) for i in range(2)]
sp9 = spectate.Spectator(Link(air9, b"\x07" * 6))
every = [srv9] + ps9


def tick9(n, gs9):
    for _ in range(n):
        for d_, g_ in zip(every, gs9):
            if g_ is not None and d_.flying:
                g_.step(DT, 0.0, 0.0, -1.0, False, False)
                d_.flight_step(g_, DT)
            else:
                d_.lobby_step(DT)
        sp9.step(DT)
        for i, d_ in enumerate(every):
            if d_.go and not d_.flying:
                _r.seed(90 + i)
                gs9[i] = game.Game(SHIPS)
                gs9[i].rules = rules.GameRules(False)
                d_.start(gs9[i])


gs9 = [None, None, None]
tick9(10, gs9)
for d_ in ps9:
    d_.join([h for h in d_.hosts() if h.id == srv9.link.id][0])
    tick9(10, gs9)
assert srv9.start_game()
_r.seed(89)
gs9[0] = game.Game(SHIPS)
gs9[0].rules = rules.GameRules(False)
srv9.start(gs9[0])
tick9(int(2.0 / DT), gs9)
q9 = ps9[0]
s9 = q9.slot
check("265: the spectator watches the server's game, both players in", sp9.flying and s9 in sp9.roster)
q9.stop(gs9[1])
gs9[1] = None
tick9(int(1.5 / DT), gs9)
check("265: a player leaves part-way: the spectator takes it out", s9 not in sp9.roster)
q9.rejoin()
tick9(int(3.0 / DT), gs9)
check("265: back in: the spectator has it at its old slot",
      q9.flying and sp9.roster.get(s9) is not None and sp9.roster[s9].id == q9.link.id,
      (q9.flying, sorted(sp9.roster)))

if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("ALL PI SPECTATE TESTS PASSED")
