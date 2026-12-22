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
check("GRIM REAPER to the most kills (when picked)", "GRIM REAPER" in aw["ANN"], aw)
check("CANNON FODDER to the most deaths", "CANNON FODDER" in aw["BEN"], aw)
check("SITTING DUCK to the one destroyed standing still", "SITTING DUCK" in aw["CAT"], aw)
check("KAMIKAZE to the crash", "KAMIKAZE" in aw["DAN"], aw)
check("MISSILE MAGNET and ECM WIZARD", "MISSILE MAGNET" in aw["ANN"] and "ECM WIZARD" in aw["ANN"], aw)
check("SHARPSHOOTER: the best hit rate", "SHARPSHOOTER" in aw["ANN"], aw)
check("SPRAY AND PRAY: the most missed shots", "SPRAY AND PRAY" in aw["BEN"], aw)
check("an award only to who earned it most", "GRIM REAPER" not in aw["BEN"] | aw["CAT"] | aw["DAN"]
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

# build 217: each player's nemesis (who destroyed them most; a tie, the latest; the pirates too)
t = tally.Tally(duel.FFA)
for s_, n in enumerate(("ANN", "BEN", "CAT")):
    t.player(s_, n)
t.kill(1, 0)
t.kill(1, 2)
t.kill(1, 2)
t.kill(1, 0)                                # BEN: ANN 2, CAT 2, ANN last
t.kill(2, duel.NPC_SRC)
t.kill(0, duel.NOBODY)                      # ANN crashed: nobody's
t.end()
g = tally.Tally(duel.FFA)
g.add(t)
nem = {l.name: l.nemesis for l in g.results(random.Random(1))}
check("nemesis: the most, a tie to the latest; never the pirates or a crash (build 218)",
      nem == {"BEN": ("ANN", 2), "CAT": None, "ANN": None}, nem)
co = tally.Tally(duel.COOP)
co.player(0, "ANN")
co.player(1, "BEN")
co.kill(1, 0)
co.end()
check("nemesis: none in a co-op game (build 218)", all(l.nemesis is None for l in co.results()))

# build 210: an award passes to the runner-up when the winner has MAX_AWARDS
t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
t.tick(60.0, {0, 1}, set())
for _ in range(3):
    t.kill(1, 0, speed=30)                  # ANN: GRIM REAPER; BEN: CANNON FODDER, SITTING DUCK?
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
        both = {"GRIM REAPER", "CANNON FODDER", "MISSILE MAGNET", "SITTING DUCK", "SURVIVOR"}
        given = set(got["ANN"]) | set(got["BEN"])
        assert len(given) == len(got["ANN"]) + len(got["BEN"]), got
    if "GRIM REAPER" in got["BEN"]:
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
        if "GRIM REAPER" in l.award_names():
            wins[l.name] += 1
check("a tie: either can win", wins["ANN"] > 20 and wins["BEN"] > 20, wins)

# build 211: MOSTLY HARMLESS to the fewest kills; SHARPSHOOTER on accuracy
t = tally.Tally(duel.FFA)
for s_, n in enumerate(("ANN", "BEN", "CAT")):
    t.player(s_, n)
t.tick(60.0, {0, 1, 2}, set())
t.kill(1, 0)
t.kill(2, 0)
t.kill(0, 1)                                # ANN 2 kills, BEN 1, CAT none (and a death)
t.end()
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99   # (no limit: who ranks first wins)
every = {"ANN": None, "BEN": None, "CAT": None}  # the awards someone always gets
for k in range(100):                        # (others may get one as their closest)
    for l in t.results(random.Random(k)):
        got = set(l.award_names())
        every[l.name] = got if every[l.name] is None else every[l.name] & got
tally.MAX_AWARDS = keep
check("MOSTLY HARMLESS: the fewest kills (deaths don't matter)", "MOSTLY HARMLESS" in every["CAT"], every)
check("GRIM REAPER: the most kills", "GRIM REAPER" in every["ANN"], every)

t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
t.tick(2.8, {0, 1}, {0, 1})                 # both fire 2.8 s: 40 shots each
t.tick(60.0, {0, 1}, {1})                   # BEN fires on, a minute more: 857 more shots
for _ in range(30):
    t.hit(1, 0)                             # ANN: 30 hits from 40 shots
for _ in range(100):
    t.hit(0, 1)                             # BEN: more hits, far more shots
t.end()
a, b = t.stats[0], t.stats[1]
check("shots worked out from the firing time", abs(a.shots() - 40) < 0.5, a.shots())
check("accuracy: hits for each shot", abs(a.accuracy() - 0.75) < 0.01 and b.accuracy() < 0.15,
      (a.accuracy(), b.accuracy()))
t.shots(0, 3)
t.shots(0, 0)
t.shots(0, 7)                               # (build 220: the poses' count, not the time)
check("shots counted by the poses win over the firing time", a.shots() == 10 and a.counted == 3,
      (a.shots(), a.counted))
a.lasers = a.counted = 0                    # (the rest of these use the firing time)
g2 = tally.Tally(duel.FFA)
g2.add(t)
check("a counted player's shots add up into the game", g2.stats[1].shots() == b.shots())
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99
sharp = all("SHARPSHOOTER" in l.award_names() for k in range(50)
            for l in t.results(random.Random(k)) if l.name == "ANN")
tally.MAX_AWARDS = keep
check("SHARPSHOOTER: the best accuracy, not the most hits", sharp)
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99
spray = all("SPRAY AND PRAY" in l.award_names() for k in range(50)
            for l in t.results(random.Random(k)) if l.name == "BEN")
tally.MAX_AWARDS = keep
check("SPRAY AND PRAY: the most missed shots, though the most hits", spray)
t = tally.Tally(duel.FFA)                   # the time counts: poor aim briefly v. fair aim for long
t.player(0, "ANN")
t.player(1, "BEN")
t.player(2, "CAT")                          # (the best aim: SHARPSHOOTER, so BEN can have SPRAY)
t.tick(2.1, {0, 1, 2}, {0, 1, 2})           # all 30 shots
for _ in range(25):
    t.hit(0, 2)                             # CAT: 25 hits in 30
t.tick(60.0, {0, 1, 2}, {1})                # BEN fires on: 887 shots in all
t.hit(1, 0)                                 # ANN: 1 hit in 30 (29 missed, 3% accuracy)
for _ in range(200):
    t.hit(0, 1)                             # BEN: 200 hits in 887 (687 missed, 23% accuracy)
t.end()
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99
spray = all("SPRAY AND PRAY" in l.award_names() for k in range(50)
            for l in t.results(random.Random(k)) if l.name == "BEN")
tally.MAX_AWARDS = keep
check("SPRAY AND PRAY: firing for long counts, not only the accuracy (build 213)", spray
      and t.stats[0].accuracy() < t.stats[1].accuracy())
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99
barn = all("CAN'T HIT A BARN DOOR" in l.award_names() for k in range(50)
           for l in t.results(random.Random(k)) if l.name == "ANN")
tally.MAX_AWARDS = keep
check("CAN'T HIT A BARN DOOR: the worst accuracy (build 214)", barn)

# build 215: never SHARPSHOOTER with SPRAY AND PRAY or CAN'T HIT A BARN DOOR
t = tally.Tally(duel.FFA)
t.player(0, "ANN")
t.player(1, "BEN")
t.tick(60.0, {0, 1}, {0})                   # ANN fires all the time: the most misses...
for _ in range(100):
    t.hit(1, 0)                             # ...and still the best aim (BEN never fires)
t.tick(2.0, {0, 1}, {1})                    # BEN: 28 shots, none hit
t.end()
keep, tally.MAX_AWARDS = tally.MAX_AWARDS, 99
both = 0
for k in range(200):
    for l in t.results(random.Random(k)):
        names = set(l.award_names())
        if "SHARPSHOOTER" in names and names & {"SPRAY AND PRAY", "CAN'T HIT A BARN DOOR"}:
            both += 1
tally.MAX_AWARDS = keep
check("SHARPSHOOTER never with SPRAY AND PRAY or CAN'T HIT A BARN DOOR (build 215)", both == 0, both)
few = tally.Tally(duel.FFA)
few.player(0, "ANN")
few.tick(0.7, {0}, {0})                     # 10 shots, one hit: too few to count
few.hit(1, 0)
few.end()
check("SHARPSHOOTER needs SHARP_SHOTS shots", not any("SHARPSHOOTER" in l.award_names()
                                                       for l in few.results(random.Random(1))))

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

# build 279 (Brian: "co-op games show pirate kills"): the results' kills are pirates in co-op
t = tally.Tally(duel.SCOOP)
t.player(1, "ANN", 0)
t.player(2, "BEN", 0)
t.host_scores([0, 4, 7])                # (as the host scores them, by slot)
t.kill(2, 1)                            # friendly fire: TRAITOR, no kill, no points
t.end(True)
ln = {l.name: l for l in t.results()}
check("co-op: kills are pirates, as the host has them", (ln["ANN"].kills, ln["BEN"].kills) == (4, 7)
      and ln["BEN"].kd == "7.0" and ln["ANN"].kd == "4*", [(l.name, l.kills, l.kd) for l in ln.values()])
check("co-op: a team-mate shot down is a team kill", t.stats[1].team_kills == 1 and t.stats[1].kills == 0)
t = tally.Tally(duel.SRAID)
t.player(1, "ANN", 0)
t.host_scores([0, 4])
check("a raid's kills are players, as before", t.stats[1].pirates == 0 and t.results()[0].kills == 0)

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
# build 260 (Brian: "the player scores visible during a round should vanish between rounds"):
# the round's table is up, the players along the bottom are not
bottom = []
real_players = spectate_view.cockpit.text
spectate_view.cockpit.text = lambda ctx, t, x, y, size, rgb, align=0: bottom.append(str(t))
try:
    v._draw_players(spectate_view.hd_ctx(surf, 540 / 240.0), 213, 120)
finally:
    spectate_view.cockpit.text = real_players
check("between rounds: no players' scores along the bottom", S.result and not bottom, bottom)
# the last round: its kills and deaths for FINAL_DELAY, then the game's full results
S.final = True
S.game_results = S.game_tally.results()
S.results_t = 0.0
check("the last round: kills and deaths first", not S.final_shown())
M.fly(int(tally.FINAL_DELAY / DT) + 2)
check("the full results FINAL_DELAY (10 s) after the last round",
      S.final_shown() and abs(tally.FINAL_DELAY - 10.0) < 1e-9, S.results_t)
# build 255 (Brian: "unable to see the kill table on the results, the scores run over each other"):
# eight players with two awards each fit, kill table included, and no text runs into the next
import results_pane                                     # noqa: E402


class FitLine:
    def __init__(self, i, names):
        self.slot, self.name, self.number = i + 1, names[i], i + 1
        self.kills, self.deaths, self.kd, self.points = 20 - i, 23 - i, "0.87", 200 - i
        self.rank, self.nemesis, self.crashes = "MOSTLY HARMLESS", (names[(i + 1) % 8], 7), 1
        self.victims = [9] * 8
        self.awards = [0, 1]
        self.rgb = (1.0, 1.0, 1.0)

    def award_names(self):
        return ["CAN'T HIT A BARN DOOR", "MISSILE MAGNET"]


fit_names = ["CPU ACE", "CPU BLADE", "CPU COBRA", "CPU DART", "CPU EAGLE", "CPU FANG",
             "CPU GHOST", "CPU HAWK"]
fit_lines = [FitLine(i, fit_names) for i in range(8)]
drawn = []
real_text = results_pane.cockpit.text


def rec_text(ctx, s, x, y, size, rgb, align=0):
    drawn.append((str(s), x, y, size, align))
    real_text(ctx, s, x, y, size, rgb, align)


def overlaps(ctx):
    rows = {}
    for s, x, y, size, align in drawn:
        wd = results_pane._width(ctx, s, size)
        x0 = x if align < 0 else (x - wd / 2.0 if align == 0 else x - wd)
        rows.setdefault(round(y, 1), []).append((x0, x0 + wd, s))
    bad = []
    for y, row in rows.items():
        row.sort()
        for a, b in zip(row, row[1:]):
            if a[1] > b[0] + 0.5:
                bad.append((a[2], b[2]))
    return bad


results_pane.cockpit.text = rec_text
try:
    for W, H in ((1280, 720), (1024, 768)):
        fs = pygame.Surface((W, H))
        sc = H / float(spectate_view.VIEW)
        hw, hh = W / 2.0 / sc, spectate_view.VIEW / 2.0
        ctx = spectate_view.hd_ctx(fs, sc)
        del drawn[:]
        spectate_view.draw_results_for(ctx, None, fit_lines, "GAME OVER: FINAL RESULTS",
                                       hw * 0.94, hh * 0.96)
        kt_rows = [d for d in drawn if d[0] == "8 CPU HAWK"]
        check("%dx%d final results: the kill table's 8 rows drawn on the screen" % (W, H),
              len(kt_rows) == 2 and all(abs(d[2]) <= hh for d in drawn),
              (len(kt_rows), max(abs(d[2]) for d in drawn)))
        check("%dx%d final results: nothing runs into the next column" % (W, H),
              not overlaps(ctx), overlaps(ctx)[:4])
        del drawn[:]
        results_pane.draw_round(ctx, fit_lines, "ROUND 2 OF 3 RESULTS", hw * 0.7, hh, None,
                                None, {l.slot: l for l in fit_lines})
        check("%dx%d round results: nothing runs into the next column" % (W, H),
              not overlaps(ctx) and all(abs(d[2]) <= hh for d in drawn), overlaps(ctx)[:4])
finally:
    results_pane.cockpit.text = real_text
print("results fit eight players, kill table and all, with no text overlapping: ok")
print("ALL PI TALLY TESTS PASSED")
