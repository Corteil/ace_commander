"""Build 203: the missile lock goes green only with the target in range (MISSILE_RANGE) and
after LOCK_TIME; combat practice clears a wave's pirates and brings the next after WAVE_WAIT.
Uses the game's own ship data, so it runs without Elite's files."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PARENT = os.path.dirname(REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, PARENT)
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import game, rules
SHIPS = ace_commander.ace.SHIPS
DT = 0.04


def flight(seed=1):
    random.seed(seed)
    g = game.Game(SHIPS)
    g.rules = rules.GameRules(False)
    g.rock_t = g.encounter_t = g.spawn_t = 1e9
    g.objs[:] = []
    return g


def ship_name(g):
    return next(n for n in g.types if g.types[n].energy and n != "MISSILE")


def target(g, z):
    """A ship held still, dead ahead in the sights, z away."""
    o = game.Obj(g.types[ship_name(g)], "ship", 0.0, 0.0, float(z))
    game._look(o.m, 0.0, 0.0, -1.0)
    o.state = "break"; o.t = 99; o.aim = [1.0, 0.0, 0.0]
    o.pin = (0.0, 0.0, float(z))
    g.objs.append(o)
    return o


def run(g, secs, missile=False):
    for _ in range(int(round(secs / DT))):
        for o in g.objs:
            if hasattr(o, "pin"):
                o.x, o.y, o.z = o.pin
        g.step(DT, 0, 0, 0, False, missile)


# ---- in range: red, then green after LOCK_TIME (as before)
g = flight()
t = target(g, 4000)
run(g, game.LOCK_TIME - 0.2)
assert g.lock is t and not g.locked, "in range, not yet LOCK_TIME: red"
run(g, 0.4)
assert g.locked, "in range, after LOCK_TIME: green"
print("in range: green after LOCK_TIME: ok")

# ---- out of range: in the sights as long as you like, never green; no missile goes
g = flight()
t = target(g, game.MISSILE_RANGE + 1500)
run(g, game.LOCK_TIME * 3)
assert g.lock is t and not g.locked, "out of range: stays red"
n = g.missiles
run(g, DT, missile=True)
assert g.missiles == n and g.msg == "OUT OF RANGE", (g.missiles, g.msg)
print("out of range: red, missile refused (OUT OF RANGE): ok")

# ---- it comes into range: green at once (the time in the sights already counted)
t.pin = (0.0, 0.0, game.MISSILE_RANGE - 1500)
run(g, DT * 2)
assert g.locked, "came into range after LOCK_TIME: green"
# ---- and out again: red again
t.pin = (0.0, 0.0, game.MISSILE_RANGE + 1500)
run(g, DT * 2)
assert g.lock is t and not g.locked, "went out of range: red again"
print("into range: green; out again: red: ok")

# ---- the automatic missile (Easy's auto_missile) waits for range too
g = flight()
g.auto_missile = True
t = target(g, game.MISSILE_RANGE + 1500)
n = g.missiles
run(g, game.AUTO_LOCK_TIMES[g.level] + 1.0)
assert g.missiles == n and not g.locked, "auto missile: nothing fired out of range"
print("auto missile: none out of range: ok")

# ---- combat practice: a wave cleared takes its pirates (and their missiles) away,
# and the next wave comes after WAVE_WAIT
for upgrades in (False, True):
    g = flight(3)
    g.practice_upgrades = upgrades
    g.wave, g.wave_kills = 1, 0
    ships = [target(g, 3000 + 400 * i) for i in range(5)]
    for o in ships:
        del o.pin
    m = game.Obj(g.types["MISSILE"], "missile", 0.0, 0.0, 6000.0)
    g.objs.append(m)
    can = game.Obj(g.can_bp, "can", 100.0, 0.0, 2000.0) if g.can_bp else None
    if can:
        g.objs.append(can)
    score0 = g.score
    for o in ships[:2]:
        g._kill(o)
    assert g.wave == 1 and not ships[2].dead, "two kills: wave 1 goes on"
    g._kill(ships[2])                   # 2 + wave: wave 1 cleared
    assert g.wave == 2
    assert all(o.dead for o in ships[3:]) and m.dead, "the wave's other pirates and missile: gone"
    assert can is None or not can.dead, "a cargo canister stays to be scooped"
    gained = g.score - score0
    assert gained == 3 * (10 + ships[0].bp.bounty // 5), ("no score for the ones removed", gained)
    if upgrades:                        # the upgrade canister first, then the countdown
        up = [o for o in g.objs + g.new if o.upgrade]
        assert up and g.wave_hold > 0
        for o in up:
            o.dead = True               # (collected)
        g.spawn_t = 0.0
        g._director(DT)
    assert g.wave_wait > 0, "the countdown to wave 2"
    g.spawn_t = 0.0
    secs = 0.0
    while g.wave_wait > 0:
        g._director(DT)
        secs += DT
        alive = [o for o in g.objs + g.new if o.kind == "ship" and not o.dead]
        assert not alive or g.wave_wait <= 0, "nobody comes during the countdown"
    assert abs(secs - game.WAVE_WAIT) < 0.2, secs
    assert g.msg == "WAVE 2"
    g.objs.extend(g.new); g.new[:] = []
    g.spawn_t = 0.0
    g._director(DT)
    alive = [o for o in g.objs + g.new if o.kind == "ship" and not o.dead]
    assert alive, "wave 2 arrives after the countdown"
    print("practice%s: wave cleared, pirates gone, wave 2 after %.1f s: ok"
          % (" with upgrades" if upgrades else "", game.WAVE_WAIT))

print("ALL LOCK AND WAVE TESTS PASSED")
