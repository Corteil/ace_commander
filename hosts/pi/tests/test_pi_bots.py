"""Computer pilots (build 254, bots.py): the server's COMPUTER PILOTS 0-8 join its game and fly
it (EASY / NORMAL / HARD), a person joining comes first, after the game they join the next,
hosting off sends them home. Real Duels and Games on a pretend radio.

    python3 hosts/pi/tests/test_pi_bots.py
"""
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from spectate_rig import Air, Link, DT, NAMES, SHIPS, duel, game, rules   # noqa: E402

import bots                 # noqa: E402
import server               # noqa: E402
import server_view          # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


random.seed(254)
air = Air()
slink = Link(air, bytes([7, 7, 7, 7, 7, 1]))
srv = server.Server(slink, SHIPS)
d = srv.duel
d.set_mode(duel.MODE_NAMES.index("FREE FOR ALL"))

# ---- the setup lines ------------------------------------------------------------------
rows = server_view.setup_rows(d)
check("setup: COMPUTER PILOTS right after HOSTING, OFF", rows[:2] == ["hosting", "cpu"]
      and "cskill" not in rows and server_view.row_text(d, "cpu") == "COMPUTER PILOTS: OFF", rows[:3])
server_view.change(srv, "cpu", -1)
check("setup: left from OFF: 8 (the most: every place)", d.cpu_n == bots.MAX == 8, d.cpu_n)
server_view.change(srv, "cpu", 1)
check("setup: right from 8: OFF again", d.cpu_n == 0)
for _ in range(3):
    server_view.change(srv, "cpu", 1)
rows = server_view.setup_rows(d)
check("setup: 3 pilots, and their SKILL line (NORMAL)", d.cpu_n == 3 and rows[2] == "cskill"
      and server_view.row_text(d, "cskill") == "SKILL: NORMAL", rows[:4])
check("setup: the pilots a group of their own", {1, 3} <= server_view.setup_breaks(d),
      server_view.setup_breaks(d))


def lobby(n):
    for _ in range(n):
        srv.step(DT)
        srv.spec.step(DT)


def fly(n):
    for _ in range(n):
        srv.step(DT)
        srv.spec.step(DT)


lobby(30)
names = sorted(p.name for p in d.guests)
check("lobby: 3 pilots join the server's game", names == ["CPU ACE", "CPU BLADE", "CPU COBRA"], names)
check("lobby: the server can start with them alone", srv.can_start()[0], srv.can_start())
check("start", srv.start())
fly(10)
check("game: all three flying", all(b.d.flying for b in srv.bots.bots))
check("game: the spectator sees three ships", len(srv.spec.roster) == 3, len(srv.spec.roster))
t0 = time.perf_counter()
fly(int(40 / DT))                   # 40 s
ms = (time.perf_counter() - t0) * 1000 / int(40 / DT)
print("     (three NORMAL pilots and the server: %.1f ms a frame)" % ms)
kills = sum(p.kills for p in srv.spec.roster.values())
deaths = sum(p.deaths for p in srv.spec.roster.values())
check("game: they fight (a kill in 40 s)", kills + deaths > 0, (kills, deaths))
srv.end_game()
lobby(40)
check("after: back in the lobby, joined again", sorted(p.name for p in d.guests) == names,
      [p.name for p in d.guests])

# ---- eight pilots: the last takes the open place at START; what they cost a frame ---------
d.cpu_n = 8
lobby(int(duel.GONE / DT) + 60)
check("eight pilots: seven in the lobby", len(d.guests) == 7, len(d.guests))
check("START", srv.start())
fly(10)
check("eight pilots: all eight in the game", len(srv.spec.roster) == 8, len(srv.spec.roster))
t0 = time.perf_counter()
fly(int(20 / DT))
ms = (time.perf_counter() - t0) * 1000 / int(20 / DT)
print("     (eight NORMAL pilots, the server and its spectator: %.1f ms a frame)" % ms)
check("eight pilots: all flying, under 8 ms a frame", sum(1 for b in srv.bots.bots if b.d.flying) == 8
      and ms < 8.0, ms)
srv.end_game()
lobby(20)

# ---- a person comes first -------------------------------------------------------------
d.cpu_n = 8
lobby(40)
check("eight pilots, in the lobby: seven in, one place left open for a person", len(d.guests) == 7
      and all(p.id in srv.bots.ids() for p in d.guests), len(d.guests))
people = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 1, i + 1])), NAMES[i], i + 1) for i in range(2)]


def lobby_all(n):
    for _ in range(n):
        srv.step(DT)
        srv.spec.step(DT)
        for p in people:
            p.lobby_step(DT)
            if p.role == duel.LOBBY:
                hs = [h for h in p.hosts() if h.id == slink.id]
                if hs:
                    p.join(hs[0])
            elif p.role == duel.LOBBY:
                pass


lobby_all(60)
mine = srv.bots.ids()
humans = [p.name for p in d.guests if p.id not in mine]
cpus = [p.name for p in d.guests if p.id in mine]
check("two people join: in, and a pilot gives up each place (five, one place still open)",
      sorted(humans) == ["ANN", "BEN"] and len(cpus) == 5 and len(d.guests) == 7,
      (humans, cpus))
check("... the pilots that left are gone after a moment", len(srv.bots.bots) == 8
      and not srv.bots.leaving, (len(srv.bots.bots), len(srv.bots.leaving)))
for p in people:
    p.leave()
lobby_all(1)
people = []
lobby(int(duel.GONE / DT) + 40)
check("the people go: the pilots back in (seven: one place open)", len(d.guests) == 7
      and all(p.id in srv.bots.ids() for p in d.guests), [p.name for p in d.guests])

# ---- teams: the pilots fill both sides --------------------------------------------------
d.cpu_n = 4
d.set_mode(duel.MODE_NAMES.index("TEAMS"))
lobby(60)
check("teams: four pilots in", len(d.guests) == 4, len(d.guests))
check("teams: they can start (both sides)", srv.can_start()[0], srv.can_start())
srv.start()
fly(10)
teams = [srv.spec.team_of(p.slot) for p in srv.spec.roster.values()]
check("teams: two a side", sorted(teams) == [0, 0, 1, 1], teams)
srv.end_game()
lobby(20)

# ---- Capture Flag: they grab the flag, carry it home and chase the carrier ----------------
random.seed(1)
d.cpu_n = 4
d.cpu_skill = bots.NORMAL
d.set_mode(duel.CTF)
lobby(int(duel.GONE / DT) + 60)
srv.start()
takes, last, chased = 0, None, 0
real = bots.ctf_pilot


def watched(g, dd, sk, touch, mem):
    global chased
    t = dd.team_of(dd.slot)
    if dd.carrier[t] not in (duel.NOBODY, dd.slot) and dd.carrier[1 - t] != dd.slot:
        chased += 1             # (they have our flag and we don't have theirs: after them)
    return real(g, dd, sk, touch, mem)


bots.ctf_pilot = watched
for _ in range(int(150 / DT)):
    fly(1)
    c = tuple(srv.spec.carrier)
    if last is not None:
        takes += sum(1 for k in (0, 1) if last[k] == duel.NOBODY and c[k] != duel.NOBODY)
    last = c
    if not d.flying:
        break
bots.ctf_pilot = real
score = sum(srv.spec.team) if d.flying else 1
print("     (Capture Flag, four NORMAL pilots, 150 s: %d flags taken, %d captured, %d chasing looks)"
      % (takes, score, chased))
check("Capture Flag: the pilots take flags", takes >= 2, takes)
check("Capture Flag: and bring one home", score >= 1, srv.spec.team)
check("Capture Flag: and go after the carrier when they have ours", chased > 0, chased)
srv.end_game()
lobby(20)

# ---- HARD: missiles and the ECM -------------------------------------------------------
d.cpu_n = 2
d.cpu_skill = bots.HARD
d.set_mode(duel.MODE_NAMES.index("DUEL"))
lobby(int(duel.GONE / DT) + 60)
check("duel: one pilot in the lobby, the other place open", len(d.guests) == 1,
      [p.name for p in d.guests])
srv.start()
fly(10)
check("duel: two pilots at START (DUEL takes two)", len(srv.spec.roster) == 2, len(srv.spec.roster))
check("HARD: the pilots are HARD", all(b.skill == bots.HARD for b in srv.bots.bots if b.d.flying))
launched = 0
for game_n in range(2):                 # (a HARD duel can be over in seconds: up to two games)
    prev = {}
    for _ in range(int(60 / DT)):
        fly(1)
        for b in srv.bots.bots:
            if b.g is not None:
                if b.g.missiles < prev.get(b.id, b.g.missiles):
                    launched += 1
                prev[b.id] = b.g.missiles
        if launched or not d.flying:
            break
    if launched:
        break
    if d.flying:
        srv.end_game()
    lobby(int(duel.GONE / DT) + 60)
    srv.start()
    fly(10)
check("HARD: a pilot fires a missile once locked", launched > 0, launched)
srv.end_game()
lobby(20)

# ---- EASY is worse than HARD: the first kill in a duel comes later (or not at all) --------
def first_kill(skill, seed, secs=60):
    random.seed(seed)
    d.cpu_skill = skill
    d.cpu_n = 2
    lobby(int(duel.GONE / DT) + 60)
    srv.start()
    t = None
    for f in range(int(secs / DT)):
        fly(1)
        if sum(p.kills for p in srv.spec.roster.values()):
            t = f * DT
            break
    srv.end_game()
    lobby(20)
    return secs * 2 if t is None else t


easy = [first_kill(bots.EASY, s) for s in (3, 4, 5)]
hard = [first_kill(bots.HARD, s) for s in (3, 4, 5)]
print("     (first kill, s: EASY %s, HARD %s; 120: none in a minute)" % (
    [round(x, 1) for x in easy], [round(x, 1) for x in hard]))
check("EASY takes longer to get a kill than HARD", sum(easy) > 2 * sum(hard), (easy, hard))

# ---- hosting off: the pilots go home ----------------------------------------------------
srv.set_on(False)
lobby(int(bots.LEAVE_FOR / DT) + 5)
check("hosting off: no pilots left", not srv.bots.bots and not srv.bots.leaving and not srv.tee.bots)
srv.set_on(True)
srv.close()

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL PI BOTS TESTS PASSED")
