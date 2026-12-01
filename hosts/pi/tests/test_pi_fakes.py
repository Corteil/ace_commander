"""Fake players (fakes.py, build 186): the pilot turns onto a target and fires; six fakes
join a server, fly, score and come back to the lobby after GAME OVER; a fake host starts
its own game when enough have joined. A pretend radio.

    python3 hosts/pi/tests/test_pi_fakes.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from spectate_rig import Air, Link, DT, SHIPS, duel, game, rules, pkg   # noqa: E402

import fakes                # noqa: E402
import server               # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


mods = (pkg, duel, game, rules)

# ---- the pilot: a target up and to the right comes onto the nose, then it fires ------------
g = game.Game(SHIPS)
g.rules = rules.GameRules(False)
g.set_anchor(0.0, 0.0, 0.0, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])
o = game.Obj(g.types["COBRA MK III"], "player", 0.0, 0.0, 0.0)
g.objs = [o]
g.place(o, 900.0, 700.0, 1500.0, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])
import math                 # noqa: E402
off0 = math.atan2(math.hypot(o.x, o.y), o.z)
fired = False
for _ in range(120):
    p, r, t, f = fakes.pilot(g)
    g.step(DT, p, r, 0.0, f, False)
    o.speed = 0.0
    fired = fired or f
off = math.atan2(math.hypot(o.x, o.y), o.z)
check("pilot: turns the target onto the nose", off < 0.1 and off < off0, "%.2f -> %.2f" % (off0, off))
check("pilot: and fires at it", fired)
g.objs = []
check("pilot: nobody about: a slow turn, no fire", fakes.pilot(g)[3] is False)

# ---- six fakes join a server, fly and fight; ROUNDS 1: GAME OVER, back to the lobby, again --
air = Air()
srv = server.Server(Link(air, b"\x07" * 6), SHIPS)
srv.duel.set_mode(duel.FFA)
srv.duel.rounds = 1
srv.duel.times[duel.mode_kind(duel.FFA)] = 1       # TIME 3 min: the match ends
fs = [fakes.Fake(mods, Link(air, bytes([4, 0, 0, 0, 0, i + 1])), fakes.NAMES[i], 2 + i % 6)
      for i in range(4)]


def run(n):
    for _ in range(n):
        srv.step(DT)
        srv.spec.step(DT)
        for f in fs:
            f.step(DT)


run(20)
check("fakes: all four join the server", len(srv.duel.guests) == 4 and all(f.d.accepted() for f in fs),
      [f.state() for f in fs])
srv.start()
run(3)
check("fakes: flying, players 1-4", sorted(f.d.slot for f in fs) == [1, 2, 3, 4], [f.state() for f in fs])
run(int(60 / DT))
check("fakes: a minute in, there's fighting (kills scored)", sum(srv.duel.scores) > 0, srv.duel.scores)
check("fakes: they count in and out", all(f.link.out > 100 and f.link.inn > 100 for f in fs))
srv.duel.mtime = 181.0                              # TIME up: the one game's last match
run(int((duel.FINAL_FOR + 3) / DT))
check("fakes: GAME OVER, everyone back in the lobby", not srv.flying and not any(f.d.flying for f in fs),
      [f.state() for f in fs])
run(20)
check("fakes: and they join again", len(srv.duel.guests) == 4, len(srv.duel.guests))

# ---- a fake host: starts when three have joined -----------------------------------------------
air = Air()
h = fakes.Fake(mods, Link(air, b"\x05" * 6), "ALFA", 2, host_mode=duel.FFA, start_at=3)
others = [fakes.Fake(mods, Link(air, bytes([5, 0, 0, 0, 0, i + 2])), fakes.NAMES[i + 1], 3, join="ALFA")
          for i in range(2)]
for _ in range(40):
    for f in [h] + others:
        f.step(DT)
check("fake host: started once three were in", h.d.flying and all(f.d.flying for f in others),
      [f.state() for f in [h] + others])

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL PI FAKES TESTS PASSED")
