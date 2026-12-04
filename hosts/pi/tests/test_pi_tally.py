"""The server's results (build 208, hosts/pi/tally.py): kills, K/D, the match score, the
Elite rating and the awards, worked out from what the spectator hears."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import Match, DT, duel, game   # noqa: E402
import tally                                      # noqa: E402

import random                                     # noqa: E402


def check(name, cond, extra=""):
    if not cond:
        raise AssertionError("%s: %s" % (name, extra))
    print("%s: ok" % name)


def ever(t, runs=300):
    """name -> every award they got over many games (awards are picked in a random order,
    at most MAX_AWARDS each); checks each game keeps the rules."""
    got = {}
    for k in range(runs):
        lines = t.results(random.Random(k))
        for l in lines:
            assert len(l.awards) <= tally.MAX_AWARDS, (l.name, l.award_names())
            got.setdefault(l.name, set()).update(l.award_names())
    return got


# ---- a Tally by itself ------------------------------------------------------------------
t = tally.Tally(duel.FFA)
for s, n in enumerate(("ANN", "BEN", "CAT", "DAN")):
    t.player(s, n)
t.tick(60.0, {0, 1, 2, 3}, {0, 1})          # a minute; ANN and BEN fire all of it
t.kill(1, 0, speed=30)                      # ANN destroys BEN
t.kill(2, 0, speed=2)                       # and CAT, sitting still
t.kill(1, duel.NPC_SRC)                     # pirates get BEN
t.kill(3, duel.NOBODY)                      # DAN crashes
for _ in range(30):
    t.hit(1, 0)                             # ANN hits BEN 30 times
t.hit(0, 1)                                 # BEN hits ANN once
t.missile(1, ("p", 0))
t.missile(1, ("p", 0))
t.gone(1, ("p", 0), duel.GONE_ECM, False)   # ANN beats one with ECM
t.end()
a, b, c, d = (t.stats[s] for s in range(4))
check("kills and deaths", (a.kills, b.deaths, c.deaths, d.deaths) == (2, 2, 1, 1))
check("crashes and pirate deaths", d.crashes == 1 and b.pirate_deaths == 1)
check("K/D as shown", (a.kd(), b.kd(), d.kd()) == ("2*", "0.0", "0.0"), (a.kd(), b.kd(), d.kd()))
check("the score", a.score() == 2 * tally.PTS_KILL and d.score() == tally.PTS_CRASH
      and b.score() == 2 * tally.PTS_KILLED, (a.score(), b.score(), d.score()))
check("a rating from points a minute", a.rating() == 8 and tally.RANK_NAMES[a.rating()] == "ACE"
      and d.rating() == 0, (a.rating(), d.rating()))
lines = t.results()
check("results: the highest score first", [l.name for l in lines][0] == "ANN", [l.name for l in lines])
aw = ever(t)
check("MOST WANTED to the most kills (when picked)", "MOST WANTED" in aw["ANN"], aw)
check("CANNON FODDER to the most deaths", "CANNON FODDER" in aw["BEN"], aw)
check("SITTING DUCK to the one destroyed standing still", "SITTING DUCK" in aw["CAT"], aw)
check("KAMIKAZE to the crash", "KAMIKAZE" in aw["DAN"], aw)
check("MISSILE MAGNET and ECM WIZARD", "MISSILE MAGNET" in aw["ANN"] and "ECM WIZARD" in aw["ANN"], aw)
check("SHARPSHOOTER: the best hit rate", "SHARPSHOOTER" in aw["ANN"], aw)
check("SPRAY AND PRAY: firing, few hits", "SPRAY AND PRAY" in aw["BEN"], aw)
check("an award only to who earned it most", "MOST WANTED" not in aw["BEN"] | aw["CAT"] | aw["DAN"]
      and "KAMIKAZE" not in aw["ANN"] | aw["BEN"] | aw["CAT"], aw)
for k in range(50):
    one = t.results(random.Random(k))
    if not all(l.awards for l in one) or any(len(l.awards) > tally.MAX_AWARDS for l in one):
        raise AssertionError(("awards per player", [(l.name, l.award_names()) for l in one]))
print("every game: everyone 1 or 2 awards (max 2), picked at random: ok")
first = [tuple(l.award_names()) for l in t.results(random.Random(1))]
check("different games pick differently", any([tuple(l.award_names()) for l in t.results(random.Random(k))]
                                             != first for k in range(2, 20)))
ann = [l for l in lines if l.name == "ANN"][0]
check("the kill table's row", ann.victims == [0, 1, 1, 0], ann.victims)
check("the award mask", ann.mask() == sum(1 << a for a in ann.awards) and ann.mask(), ann.mask())

# SLOTH (the slowest flying) and MARATHON RUNNER (the furthest flown)
t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
for _ in range(40):
    t.tick(1.0, {0, 1}, set(), {0: 30, 1: 3})
t.end()
aw = ever(t)
check("MARATHON RUNNER: the furthest flown", "MARATHON RUNNER" in aw["ANN"]
      and abs(t.stats[0].flown - 40 * 30 * tally.SPEED_K) < 1e-6, (aw, t.stats[0].flown))
check("SLOTH: the slowest average speed", "SLOTH" in aw["BEN"], aw)

# teams: a team-mate destroyed is no kill, points off, TRAITOR
t = tally.Tally(duel.TEAMS)
t.player(0, "ANN", 0)
t.player(1, "BEN", 0)
t.player(2, "CAT", 1)
t.tick(30.0, {0, 1, 2}, set())
t.kill(1, 0)
t.end()
check("a team kill: no kill, TRAITOR, points off", t.stats[0].kills == 0 and t.stats[0].team_kills == 1
      and t.stats[0].score() == tally.PTS_TEAM_KILL and "TRAITOR" in ever(t)["ANN"], ever(t))
check("MOSTLY HARMLESS / GHOST: no kills, no deaths", {"MOSTLY HARMLESS", "GHOST"} & ever(t)["CAT"],
      ever(t))

# build 210: an award passes to the runner-up when the winner has MAX_AWARDS
t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
t.tick(60.0, {0, 1}, set())
for _ in range(3):
    t.kill(1, 0, speed=30)                  # ANN: MOST WANTED; BEN: CANNON FODDER, SITTING DUCK?
t.kill(0, 1, speed=2)                       # BEN gets one back, ANN sitting still
t.missile(1, ("p", 0))
t.missile(0, ("p", 1))
t.missile(0, ("p", 1))                      # BEN the bigger missile magnet
t.end()
passed = 0
for k in range(300):
    got = {l.name: l.award_names() for l in t.results(random.Random(k))}
    assert all(len(v) <= tally.MAX_AWARDS for v in got.values()), got
    # every award both qualify for is given to someone while either has room
    if len(got["ANN"]) < tally.MAX_AWARDS or len(got["BEN"]) < tally.MAX_AWARDS:
        both = {"MOST WANTED", "CANNON FODDER", "MISSILE MAGNET", "SITTING DUCK", "SURVIVOR"}
        given = set(got["ANN"]) | set(got["BEN"])
        assert len(given) == len(got["ANN"]) + len(got["BEN"]), got
    if "MOST WANTED" in got["BEN"]:
        passed += 1                         # ANN was full, so BEN (1 kill) took it
check("an award passes to the runner-up when the winner is full", passed > 0, passed)

# ties picked at random, not the lower slot
t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
t.tick(60.0, {0, 1}, set())
t.kill(1, 0)
t.kill(0, 1)                                # one kill and one death each
t.end()
wins = {"ANN": 0, "BEN": 0}
for k in range(200):
    for l in t.results(random.Random(k)):
        if "MOST WANTED" in l.award_names():
            wins[l.name] += 1
check("a tie: either can win", wins["ANN"] > 20 and wins["BEN"] > 20, wins)

# MOSTLY HARMLESS: the longest alive with no kills and no deaths
t = tally.Tally(duel.FFA)
for s, n in enumerate(("ANN", "BEN", "CAT")):
    t.player(s, n)
t.tick(20.0, {0, 1, 2}, set())
t.tick(100.0, {0, 1}, set())                # CAT joined late / left early
t.end()
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99   # (no limit: who ranks first wins)
mh = set()
for k in range(100):
    got = [l.name for l in t.results(random.Random(k)) if "MOSTLY HARMLESS" in l.award_names()]
    mh.update(n for n in got if n != "CAT")
    assert {"ANN", "BEN"} & set(got), got   # (CAT only as the award it came closest to)
tally.MAX_AWARDS = keep
check("MOSTLY HARMLESS: the longest alive (a tie at random), not the shortest", mh == {"ANN", "BEN"}, mh)

# Capture Flag: a flag taken, then brought home
t = tally.Tally(duel.CTF)
t.player(0, "ANN", 0)
t.player(1, "BEN", 1)
N = duel.NOBODY
t.flags([N, N], [N, 0], [0, 0], [0, 0])     # ANN takes blue's flag
t.flags([N, 0], [N, N], [0, 0], [1, 0])     # and brings it home: red scores
check("flags: taken and captured", t.stats[0].takes == 1 and t.stats[0].captures == 1)
t.end()
check("FLAG RUNNER", "FLAG RUNNER" in ever(t)["ANN"], ever(t))

# the game: rounds summed
g = tally.Tally(duel.FFA)
for k in range(2):
    r = tally.Tally(duel.FFA)
    r.player(0, "ANN")
    r.player(1, "BEN")
    r.tick(30.0, {0, 1}, set())
    r.kill(1, 0)
    r.end()
    g.add(r)
check("the game sums its rounds", g.stats[0].kills == 2 and g.stats[1].deaths == 2
      and abs(g.seconds - 60.0) < 1e-6)

# pirates: whoever hit it last, lately; near the convoy: GUARDIAN
t = tally.Tally(duel.COOP)
t.player(0, "ANN", 0)
t.npc_hit(0, 7)
t.npc_down(7, near_guarded=True)
t.npc_hit(0, 8)
t.tick(tally.NPC_CREDIT + 1, {0}, set())
t.npc_down(8)
t.end(True)
check("pirates: credited, not after NPC_CREDIT", t.stats[0].pirates == 1 and t.stats[0].guard == 1)
check("the defenders get points for the convoy", t.stats[0].defended == 1)
check("PIRATE HUNTER and GUARDIAN", {"PIRATE HUNTER", "GUARDIAN"} <= ever(t)["ANN"], ever(t))

# ---- from a real game: what the spectator hears ----------------------------------------
M = Match(duel.DUEL, 2)
M.fly(5)
S = M.s
check("the tally has the players", S.tally is not None and sorted(S.tally.stats) == [0, 1],
      S.tally and list(S.tally.stats))
ben = [o for o in M.g[0].objs if o.kind == "player"][0]
M.d[0].laser_hit(ben, 5.0)
M.fly(2)
check("a laser hit counted", S.tally.stats[0].hits == 1 and S.tally.stats[1].taken == 1,
      (S.tally.stats[0].hits, S.tally.stats[1].taken))
M.d[1].last_by, M.d[1].last_by_t = 0, 0.0
M.g[1]._hurt(1000.0)
M.fly(15)
check("the kill counted", S.tally.stats[0].kills == 1 and S.tally.stats[1].deaths == 1,
      (S.tally.stats[0].kills, S.tally.stats[1].deaths))
check("the round over: its results", S.result and S.round_results is not None
      and S.round_results[0].name == "ANN", (S.result, S.round_results))
check("the game's so far", S.game_tally.stats[0].kills == 1)
check("not the last round: no game results yet", S.game_results is None and not S.final_shown())
# the round's results over the views (the spectator's window)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame                                     # noqa: E402
import spectate_view                              # noqa: E402
pygame.init()
surf = pygame.Surface((960, 540))
v = spectate_view.View(S, M.g[0].types and spectate_view.spectate.importlib.import_module(
    spectate_view.spectate.PKG).ace.SHIPS, surf)
v.draw()
yellow = sum(1 for x in range(300, 660, 2) for y in range(100, 440, 2)
             if surf.get_at((x, y)).r > 200 and surf.get_at((x, y)).g > 150 and surf.get_at((x, y)).b < 100)
check("the round's results drawn over the views (the yellow title)",
      S.flying and S.result and yellow > 20, (S.flying, S.result, yellow))
# the last round: its kills and deaths for FINAL_DELAY, then the game's full results
S.final = True
S.game_results = S.game_tally.results()
S.results_t = 0.0
check("the last round: kills and deaths first", not S.final_shown())
M.fly(int(tally.FINAL_DELAY / DT) + 2)
check("the full results FINAL_DELAY (10 s) after the last round",
      S.final_shown() and abs(tally.FINAL_DELAY - 10.0) < 1e-9, S.results_t)
print("ALL PI TALLY TESTS PASSED")
