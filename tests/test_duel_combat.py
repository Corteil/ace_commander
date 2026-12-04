"""Duel combat (duel.py, Brian 2026-11-25): lasers, missiles and ramming between two
players, the ECM by hand, being destroyed and flying again. Two Games on a pretend
radio; they start 2000 apart here (not 8000) so missiles arrive quickly. Uses the
game's own ship data, so it runs without Elite's files."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PARENT = os.path.dirname(REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, PARENT)
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import duel, game, netplay, rules
COUNTDOWN = duel.COUNTDOWN
duel.COUNTDOWN = 0.0             # (no 3, 2, 1 here: build 184; tested on its own)
SHIPS = ace_commander.ace.SHIPS
DT = 0.04
fails = []
duel.START = ((0.0, 0.0, -1000.0, 0.0, 0.0, 1.0), (0.0, 0.0, 1000.0, 0.0, 0.0, -1.0))
duel.START_Z = 1000.0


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


def flight(seed):
    random.seed(seed)
    g = game.Game(SHIPS)
    g.rules = rules.GameRules(False)
    g.ecm = True                # practice flies with an ECM
    g.missiles = 4
    return g


def pair():
    air = Air()
    h = duel.Duel(Link(air, bytes([2, 0, 0, 0, 0, 1])), "ANN", 2)
    j = duel.Duel(Link(air, bytes([2, 0, 0, 0, 0, 2])), "BEN", 5)
    h.host()
    for _ in range(10):
        h.lobby_step(DT)
        j.lobby_step(DT)
    j.join(j.hosts()[0])
    for _ in range(10):
        h.lobby_step(DT)
        j.lobby_step(DT)
    h.start_game()
    ga, gb = flight(1), flight(2)
    h.start(ga)
    j.lobby_step(DT)
    j.start(gb)
    return air, h, ga, j, gb


def player(g):
    return [o for o in g.objs if o.kind == "player"]


def frames(n, a_ctl=None, b_ctl=None):
    """n frames; a_ctl / b_ctl: (pitch, roll, throttle, fire, missile) or None (sit still)."""
    for _ in range(n):
        for g_, d_, c in ((ga, da, a_ctl), (gb, db, b_ctl)):
            p, r, t, f, m = c or (0.0, 0.0, -1.0, False, False)
            g_.step(DT, p, r, t, f, m)
            d_.flight_step(g_, DT)


def energy(g):
    return g.shield + g.hull


air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
frames(5)
check("start: the ECM is by hand in a duel", ga.rules.manual_ecm and gb.rules.manual_ecm)
check("start: each game knows its duel", ga.net is da and gb.net is db)
check("start: each sees the other ahead", len(player(ga)) == 1 and player(ga)[0].z > 1500)

# ---- lasers: A fires at B, dead ahead: B takes the damage, A sees its hit
before = energy(gb)
frames(1, a_ctl=(0.0, 0.0, -1.0, True, False))
frames(2)
check("laser: B takes A's laser damage", abs((before - energy(gb)) - ga.laser_damage / gb.tough) < 0.01,
      "%.2f lost, laser %.2f" % (before - energy(gb), ga.laser_damage))
hits = []
for _ in range(3):
    frames(1, a_ctl=(0.0, 0.0, -1.0, True, False))
    hits.append(player(ga)[0].hit)
check("laser: A's view shows the hit", max(hits) > 0, str(hits))
# B sees A's laser, aimed at it
frames(1, a_ctl=(0.0, 0.0, -1.0, True, False))
frames(1, a_ctl=(0.0, 0.0, -1.0, True, False))
check("laser: B sees A's beam (A is aiming at B)", player(gb)[0].beam > 0)
# A turned well away: B sees no beam at it
ob = player(gb)[0]
ob.beam = 0.0
frames(25, a_ctl=(1.0, 0.0, -1.0, False, False))
frames(1, a_ctl=(0.0, 0.0, -1.0, True, False))
frames(1)
check("laser: aimed away, no beam drawn at B", player(gb)[0].beam <= 0)

# ---- missiles: A locks on to B and fires; B's game flies it at B; it hits; A's copy goes
air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
frames(int(game.LOCK_TIME / DT) + 5)
check("missile: A locks on to B's ship", ga.locked and ga.lock is not None and ga.lock.kind == "player")
before = energy(gb)
frames(1, a_ctl=(0.0, 0.0, -1.0, False, True))
frames(1)
mb = [o for o in gb.objs if o.kind == "missile"]
ma = [o for o in ga.objs if o.kind == "pmissile"]
check("missile: B has an incoming missile, A a copy", len(mb) == 1 and len(ma) == 1 and ma[0].ghost,
      "%d %d" % (len(mb), len(ma)))
# (build 200: launched this close it is already in ECM range, so the by-hand warning shows)
check("missile: B is warned (INCOMING MISSILE, or in ECM range)",
      gb.msg in ("INCOMING MISSILE", "MISSILE IN ECM RANGE"), gb.msg)
check("missile: one missile used", ga.missiles == 3)
frames(int(3.0 / DT))
check("missile: it hit B (the ECM didn't fire by itself)", energy(gb) < before - 20 and not mb[0].ecmed,
      "%.1f -> %.1f" % (before, energy(gb)))
check("missile: A's copy is gone", not [o for o in ga.objs if o.kind == "pmissile" and not o.dead]
      and da.ghosts == {})
check("missile: B's game said GONE (no missile left on its list)", db.incoming == {})

# ---- the ECM by hand: B destroys A's missile; A hears "ECM"
air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
frames(int(game.LOCK_TIME / DT) + 5)
frames(1, a_ctl=(0.0, 0.0, -1.0, False, True))
frames(3)
before = energy(gb)
check("ecm: B fires its ECM", gb.fire_ecm())
frames(3)
check("ecm: the missile is destroyed, B unhurt (but for the ECM's cost)",
      not [o for o in gb.objs if o.kind == "missile" and not o.dead] and energy(gb) >= before - game.ECM_COST - 0.01)
check("ecm: A hears ECM and its copy goes", ga.msg == "ECM" and da.ghosts == {}, ga.msg)

# repeated missile packets don't make two missiles
air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
frames(int(game.LOCK_TIME / DT) + 5)
frames(1, a_ctl=(0.0, 0.0, -1.0, False, True))
frames(2)
check("missile sent 3 times: one missile at B", len([o for o in gb.objs if o.kind == "missile"]) == 1)

# ---- ramming: each game hurts its own ship, once, not every frame
air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
frames(3)
o = player(ga)[0]
o.x, o.y, o.z = 0.0, 0.0, 40.0
before = energy(ga)
ga._collide()
hurt = before - energy(ga)
ga._collide()
check("ram: A's ship is hurt", hurt > 5, "%.1f" % hurt)
check("ram: not again at once", abs((before - energy(ga)) - hurt) < 0.01)

# ---- destroyed (build 182: the host scores a duel; LIVES 2 here): B blows up, A sees
# it and the score; B comes back by itself after RESPAWN, at its end
air, da, ga, db, gb = pair()
ga.speed = gb.speed = 0.0
da.lives = db.lives = 2
frames(5)
db.last_by, db.last_by_t = 0, 0.0   # (as ANN's laser hit would)
gb._hurt(1000.0)
check("dead: B's game is over", gb.over)
frames(3)
check("dead: A sees B destroyed by A, scored", ga.msg == "YOU DESTROYED BEN" and player(ga) == []
      and da.scores[:2] == [1, 0], "%s %s" % (ga.msg, da.scores))
lines = [l[0] for l in db.over_lines()]
check("dead: B's end screen: BY ANN, back in, a life left", lines[:2] == ["DESTROYED", "BY ANN"]
      and lines[2].startswith("BACK IN") and "1 LIFE LEFT" in lines[3], str(lines))
frames(int(duel.RESPAWN / DT) + 5)
check("again: B is back at its end by itself, A sees it again", not gb.over and len(player(ga)) == 1 and
      math.dist(gb.world_pose()[:3], (0, 0, 1000)) < 80 and db.deaths == 1)
check("again: the ECM is still by hand after flying again", gb.rules.manual_ecm)

# ---- the loadout: every duel ship has an ECM and a full rack (Brian: "ECM should be enabled")
air, da, ga, db, gb = pair()
for g_ in (ga, gb):
    g_.ecm = False
    g_.missiles = 0
    g_.reset()
    g_.anchor = None
frames(1)
check("loadout: both have an ECM, a full rack, no bomb (B is the ECM)",
      all(g_.ecm and g_.missiles == g_.max_missiles and g_.bombs == 0 for g_ in (ga, gb)))
check("loadout: the ECM fires", gb.fire_ecm() and gb.msg == "ECM")

# ---- rounds (build 182): LIVES 1, so B destroyed ends the match: ANN wins it; after
# RESULT_FOR both back at their ends with fresh loadouts, ROUND 2; after ROUNDS (3) the
# game's score, then the lobby
air, da, ga, db, gb = pair()
frames(40, a_ctl=(0.5, 0.3, 1.0, False, False), b_ctl=(0.0, 0.0, 1.0, False, False))
ga._hurt(60.0)
ga.missiles = 1
db.last_by, db.last_by_t = 0, 0.0
gb._hurt(1000.0)
frames(3)
lines = [l[0] for l in db.over_lines()]
check("match won: B out of lives: ANN WINS, match 1 of 3", da.result == 10 and db.result == 10
      and lines[0] == "ANN WINS" and any(l.startswith("ROUND 1 OF 3: NEXT IN") for l in lines), str(lines))
la = [l[0] for l in da.over_lines()]
check("match won: this round's and the game's tallies, the nemesis (build 217)",
      lines[1:4] == ["ROUND: KILLS 0  DEATHS 1", "GAME: KILLS 0  DEATHS 1", "NEMESIS: ANN (1)"]
      and la[1:3] == ["ROUND: KILLS 1  DEATHS 0", "GAME: KILLS 1  DEATHS 0"]
      and not any(l.startswith("NEMESIS") for l in la), str((lines, la)))
check("match won: one win to ANN, both know", da.wins[0] == 1 and db.wins[0] == 1 and not db.final)
# MATCH OVER (build 187): everyone held, guns quiet, no harm till the next match
frames(5, a_ctl=(0.5, 0.3, 1.0, True, False))
check("match over: both held (no controls), stopped", da.frozen() and db.frozen()
      and ga.speed == 0.0 and gb.speed == 0.0 and ga.beam == 0)
import struct as _st        # noqa: E402
e0 = ga.shield + ga.hull
da.link.inbox.append((db.link.id, _st.pack(duel.HIT_FMT, netplay.MAGIC, duel.HIT_PKT, da.slot,
                                           db.slot, 16 * 40)))
ga._hurt(30.0)              # (a pirate's laser or a missile in its own game)
frames(2)
check("match over: a hit, a laser or a missile does no harm", ga.shield + ga.hull == e0,
      "%.1f -> %.1f" % (e0, ga.shield + ga.hull))
a_moved = math.dist(ga.world_pose()[:3], (0, 0, -1000))
frames(int(duel.RESULT_FOR / DT) - 2)   # (7 frames of it used above)
check("round 2: B at its end", math.dist(gb.world_pose()[:3], (0, 0, 1000)) < 80 and not gb.over)
check("round 2: not held any more, harm again (the cheat's god as it was)", not da.frozen()
      and not ga.god and not gb.god)
check("round 2: A back at its end too", a_moved > 200 and math.dist(ga.world_pose()[:3], (0, 0, -1000)) < 80,
      "A had moved %.0f; now %.0f off" % (a_moved, math.dist(ga.world_pose()[:3], (0, 0, -1000))))
check("round 2: A's loadout fresh (shields, energy, missiles, ECM)",
      ga.shield == 100.0 and ga.hull == 100.0 and ga.missiles == ga.max_missiles and ga.ecm)
check("round 2: both say ROUND 2", ga.msg == "ROUND 2" and gb.msg == "ROUND 2" and da.match == 1
      and db.match == 1, "%s / %s" % (ga.msg, gb.msg))
check("round 2: the round's tally starts again from 0, the game's kept", db.my_deaths == 0
      and da.my_kills == 0 and db.game_deaths == 1 and da.game_kills == 1,
      str((da.my_deaths, db.my_deaths)))
check("round 2: each sees the other again", len(player(ga)) == 1 and len(player(gb)) == 1)
# round 2 to BEN, round 3 to ANN: the game is ANN's 2-1
da.last_by, da.last_by_t = 1, 0.0
ga._hurt(1000.0)
frames(3)
check("round 2: BEN wins it: 1-1", da.wins[:2] == [1, 1] and db.wins[:2] == [1, 1], str(db.wins))
frames(int(duel.RESULT_FOR / DT) + 5)
db.last_by, db.last_by_t = 0, 0.0
gb._hurt(1000.0)
frames(3)
lines = [l[0] for l in db.over_lines()]
check("round 3, the last: GAME OVER, ANN WINS THE GAME, 2 OF 3 ROUNDS (build 215)", db.final
      and da.final and lines[:4] == ["ANN WINS THE ROUND", "GAME OVER", "ANN WINS THE GAME", "2 OF 3 ROUNDS"]
      and lines[-1].startswith("LOBBY IN"), str(lines))
check("the game's end: the whole game's tally and the nemesis (build 217)",
      lines[4:6] == ["KILLS 1  DEATHS 2", "NEMESIS: ANN (2)"], str(lines))
lines_a = [l[0] for l in da.over_lines()]
check("the winner's: YOU WIN (not WINS)", lines_a[:3] == ["YOU WIN THE ROUND", "GAME OVER",
                                                          "YOU WIN THE GAME"], str(lines_a))
frames(int(duel.FINAL_FOR / DT) + 5)
check("game over: both games end, the lobby to say who won", da.ended == "YOU WON, 2 OF 3 ROUNDS"
      and db.ended == "ANN WON, 2 OF 3 ROUNDS", "%s / %s" % (da.ended, db.ended))
da.stop(ga)
db.stop(gb)
check("game over: back in the lobby, saying so", da.role == duel.LOBBY and db.role == duel.LOBBY
      and db.notice == "ANN WON, 2 OF 3 ROUNDS")

# ---- TIME (build 182): a free-for-all-style duel with no lives ends at TIME, most kills wins
air, da, ga, db, gb = pair()
da.lives = db.lives = 0
da.times[0] = db.times[0] = 1           # 3 min
ga.speed = gb.speed = 0.0
frames(3)
check("time: the clock on the HUD", any(r[0] == "clock" for r in da.hud_rows()))
db.last_by, db.last_by_t = 0, 0.0
gb._hurt(1000.0)
frames(3)
check("time: unlimited lives: a kill doesn't end it", da.result == 0 and da.scores[0] == 1)
da.mtime = 181.0
frames(3)
check("time up: the most kills wins", da.result == 10 and db.result == 10)
air, da, ga, db, gb = pair()
da.lives = db.lives = 0
da.times[0] = db.times[0] = 1
frames(3)
da.mtime = 181.0
frames(3)
check("time up level: a DRAW", da.result == duel.DRAW and db.result == duel.DRAW
      and db.over_lines()[0][0] == "DRAW", str(db.over_lines()))

# ---- through the app: the end screen, then the next round by itself
a = ace_commander.AceCommander()
air2 = Air()
mine, theirs = Link(air2, bytes([2, 0, 0, 0, 0, 3])), Link(air2, bytes([2, 0, 0, 0, 0, 4]))
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
hd = duel.Duel(theirs, "HAL", 1)
hd.host()
for _ in range(10):
    hd.lobby_step(DT)
    bs.tick(a)
bs.tick(a, fresh=["JOYDOWN"])
bs.tick(a, fresh=["CONFIRM"])
for _ in range(10):
    hd.lobby_step(DT)
    bs.tick(a)
hd.start_game()
hg = flight(9)
hd.start(hg)
for _ in range(5):
    hg.step(DT, 0.0, 0.0, 0.0, False, False)
    hd.flight_step(hg, DT)
    bs.tick(a)
check("app: a duel ship has an ECM", a.game.ecm and a.game.missiles == a.game.max_missiles)
a.game._hurt(1000.0)
for _ in range(4):                      # HAL (the host) hears it and says who won the match
    bs.tick(a)
    hg.step(DT, 0.0, 0.0, 0.0, False, False)
    hd.flight_step(hg, DT)
bs.tick(a)
c = bs.CountCtx()
a.draw(c)
texts = [t[0] for t in c.texts]
check("app: the duel's end screen (the match result), not GAME OVER", "HAL WINS" in texts
      and "GAME OVER" not in texts, str(texts))
for _ in range(20):
    bs.tick(a)
bs.tick(a, fresh=["CONFIRM"])           # C does nothing: the next round comes by itself
for _ in range(int(duel.RESULT_FOR / DT) + 5):
    hg.step(DT, 0.0, 0.0, 0.0, False, False)
    hd.flight_step(hg, DT)
    bs.tick(a)
check("app: round 2 by itself for both", not a.game.over and a.duel.match == 1 and hd.match == 1,
      "%s %d %d" % (a.game.over, a.duel.match, hd.match))

# ---- stop: practice's rules again
da.stop(ga)
check("stop: the ECM back to practice's own, no duel hooked in",
      not ga.rules.manual_ecm and ga.net is None)
check("stop: weapons on again for practice", not ga.weapons_off)

# ---- the countdown (build 203, Brian): no weapons or targeting before the match starts
duel.COUNTDOWN = COUNTDOWN
air, da, ga, db, gb = pair()
gb.bombs = 1
frames(2)
check("countdown: running, weapons off in both games", da.count_t > 0 and ga.weapons_off
      and gb.weapons_off, "%.2f" % da.count_t)
frames(int(game.LOCK_TIME / DT) + 5, a_ctl=(0.0, 0.0, -1.0, True, True))
check("countdown: B dead ahead, held in the sights: no target, no lock", ga.lock is None
      and not ga.locked and ga.lock_t == 0.0)
check("countdown: fire and missile do nothing", ga.beam <= 0 and ga.missiles == 4)
check("countdown: no ECM, no arming, no energy bomb", not ga.fire_ecm() and not ga.arm_missile()
      and not gb.energy_bomb() and gb.bombs == 1 and not ga.armed)
from ace_commander import cockpit   # noqa: E402
c = bs.CountCtx()
cockpit.draw_hud(c, ga)
big = [t for t in c.texts if t[0] == ga.msg]
check("countdown: the number large in the middle (build 205), not on the message line",
      ga.msg.isdigit() and big and all(t[2] == cockpit.COUNT_SIZE and abs(t[1][1]) <= 1 for t in big),
      "%r %r" % (ga.msg, big))
frames(int(da.count_t / DT) + 3)
check("GO: weapons on again", da.count_t == 0 and not ga.weapons_off and not gb.weapons_off)
c = bs.CountCtx()
cockpit.draw_hud(c, ga)
check("GO!: large in the middle too", any(t[0] == "GO!" and t[2] == cockpit.GO_SIZE for t in c.texts),
      str(c.texts))
ga.say("MISSILE AWAY", 1.0)
c = bs.CountCtx()
cockpit.draw_hud(c, ga)
check("after GO: other messages on the message line as before",
      any(t[0] == "MISSILE AWAY" and t[2] == 14 for t in c.texts))
frames(int(game.LOCK_TIME / DT) - 5)
check("GO: B in the sights builds a lock, not yet green", ga.lock is not None and not ga.locked)
frames(10)
check("GO: green after LOCK_TIME, as usual", ga.locked)
da.stop(ga)
db.stop(gb)
duel.COUNTDOWN = 0.0

# build 232 (Brian): no energy bomb and no escape pod in a multiplayer game
air, da, ga, db, gb = pair()
ga.bombs, ga.pod = 1, True
frames(3)
check("multiplayer: the energy bomb does nothing (kept)", not ga.energy_bomb() and ga.bombs == 1)
check("multiplayer: Esc's escape pod does nothing", not ga.eject() and not ga.over and ga.pod)
da.stop(ga)
db.stop(gb)
g = flight(9)
g.bombs, g.pod = 1, True
check("single player: the energy bomb still goes off", g.energy_bomb())
check("single player: the escape pod still launches", g.eject() and g.ejected)

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL DUEL COMBAT TESTS PASSED")
