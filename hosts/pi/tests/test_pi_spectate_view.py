"""The spectator's window (hosts/pi/spectate_view.py, build 179), headless: FOLLOW puts the
followed player's ship behind and a little above (FOLLOW_BACK, FOLLOW_UP). It covers the number
keys and left / right, the waiting screen, every mode's marks, missiles, the frame time,
and run() end to end.

    python3 hosts/pi/tests/test_pi_spectate_view.py [SHOTS_DIR]
"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spectate_rig import Air, Link, Match, DT, duel, game, pkg, spectate   # noqa: E402

import pygame               # noqa: E402

import spectate_view as sv  # noqa: E402

SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
cockpit = sv.cockpit
fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


pygame.init()
W, H = 960, 540
surf = pygame.Surface((W, H))


def frame(view, n=1, M=None):
    for _ in range(n):
        if M is not None:
            for d_, g_ in zip(M.d, M.g):
                if d_.flying:
                    g_.step(DT, 0.0, 0.0, -1.0, False, False)
                    d_.flight_step(g_, DT)
        view.step(DT)
    view.draw()


def lit(x0, y0, x1, y1):
    """How many pixels in the box aren't black."""
    n = 0
    for x in range(max(0, int(x0)), min(W, int(x1))):
        for y in range(max(0, int(y0)), min(H, int(y1))):
            c = surf.get_at((x, y))
            if c.r or c.g or c.b:
                n += 1
    return n


def shot(name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pygame.image.save(surf, os.path.join(SHOTS, name + ".png"))


# ---- waiting: no game yet --------------------------------------------------------------
air = Air()
v = sv.View(spectate.Spectator(Link(air, b"\x09" * 6)), pkg.ace.SHIPS, surf)
frame(v)
check("waiting: the waiting screen", lit(0, 0, W, H) > 200)
shot("spectate_waiting")

# ---- free for all: follow ---------------------------------------------------------------
M = Match(duel.FFA, 4)
v = sv.View(M.s, pkg.ace.SHIPS, surf)
M.s = M.s                           # (the Match steps the spectator too: View.step does here)
frame(v, 5, M)
o = v.scene.ships[M.d[0].link.id]
check("follow: ANN first (slot 0)", v.slot == 0 and v.followed().name == "ANN")
check("follow: her ship at the follow spot, behind and a little above",
      abs(o.x) < 2 and abs(o.y + sv.FOLLOW_UP) < 2 and abs(o.z - sv.FOLLOW_BACK) < 2,
      (o.x, o.y, o.z))
scale = H / float(sv.VIEW)
sx, sy = W / 2, H / 2 + sv.FOLLOW_UP * cockpit.FOCAL / sv.FOLLOW_BACK * scale
check("follow: drawn there", lit(sx - 40, sy - 25, sx + 40, sy + 25) > 30,
      lit(sx - 40, sy - 25, sx + 40, sy + 25))
check("follow: the others ahead (ANN faces the middle)", len(v.scene.ships) == 4)
shot("spectate_follow_ann")

check("keys: 3 follows CAT", v.key(pygame.K_3) and v.followed().name == "CAT")
frame(v, 1, M)
o = v.scene.ships[M.d[2].link.id]
check("keys: the camera goes straight to CAT", abs(o.z - sv.FOLLOW_BACK) < 2 and abs(o.x) < 2,
      (o.x, o.y, o.z))
v.key(pygame.K_RIGHT)
check("keys: right: the next (DAN)", v.followed().name == "DAN")
v.key(pygame.K_RIGHT)
check("keys: and round to ANN", v.followed().name == "ANN")
v.key(pygame.K_LEFT)
check("keys: left: DAN", v.followed().name == "DAN")
# Esc: full screen goes back to a window; a window needs Esc twice within ESC_AGAIN
t = [100.0]
v.clock = lambda: t[0]
check("keys: F no longer leaves", v.key(pygame.K_f))
v.full = True
check("keys: Esc in full screen stays and goes to a window", v.key(pygame.K_ESCAPE) and not v.full)
check("keys: no 'again' prompt after leaving full screen", not v.esc_waiting())
check("keys: one Esc in a window stays", v.key(pygame.K_ESCAPE) and v.esc_waiting())
at = v.esc_at
v.esc_at = None
v.draw()
before = lit(0, 0, W, H)
v.esc_at = at
v.draw()
check("keys: PRESS ESC AGAIN drawn", lit(0, 0, W, H) > before + 50, (before, lit(0, 0, W, H)))
shot("spectate_esc_again")
t[0] += sv.ESC_AGAIN + 0.5
check("keys: the prompt goes after ESC_AGAIN", not v.esc_waiting())
check("keys: a late second Esc stays", v.key(pygame.K_ESCAPE))
t[0] += 0.5
check("keys: Esc twice in time leaves", not v.key(pygame.K_ESCAPE))
v.esc_at = None
v.key(pygame.K_ESCAPE)
v.key(pygame.K_RIGHT)
check("keys: another key between resets the guard", v.key(pygame.K_ESCAPE))
v.esc_at = None
v.clock = sv.time.monotonic

# moving: the camera eases after a moving ship and keeps up
v.key(pygame.K_2)
frame(v, 1, M)
M.g[1].speed = 25.0
frame(v, 60, M)
o = v.scene.ships[M.d[1].link.id]
check("follow: a moving ship stays in view, near the chase spot",
      abs(o.x) < 150 and abs(o.z - sv.FOLLOW_BACK) < 400, (o.x, o.y, o.z))
M.g[1].speed = 0.0

# lasers and explosions are drawn in the world: ANN's beam, seen from behind BEN (side on)
v.key(pygame.K_2)
frame(v, 1, M)
before = lit(0, 0, W, H)
M.s.roster[0].flags |= 1            # netplay.FIRING
v.draw()
check("laser: ANN's beam drawn", lit(0, 0, W, H) > before + 50, (before, lit(0, 0, W, H)))
M.s.roster[0].flags &= ~1
shot("spectate_laser")
M.d[2].last_by, M.d[2].last_by_t = 0, 0.0
M.g[2]._hurt(1000.0)
frame(v, 4, M)
check("boom: CAT's explosion in the spectator", M.s.booms and len(v.scene.ships) == 3)
shot("spectate_boom")

# a missile: drawn as a missile
M.fly(int(duel.RESPAWN / DT) + 5)
dan = [x for x in M.g[0].objs if x.kind == "player" and x.label == "DAN"][0]
ghost = game.Obj(M.g[0].missile_bp, "pmissile", 0.0, -40.0, 80.0)
M.d[0].missile_fired(ghost, dan)
frame(v, 3, M)
check("missile: in the scene", len(v.scene.shots) == 1)
frame(v, 300, M)
check("missile: gone from it after GONE", len(v.scene.shots) == 0)

# the frame time: four players drawn, the feed and the row
t0 = time.perf_counter()
for _ in range(30):
    v.step(DT)
    v.draw()
ms = (time.perf_counter() - t0) * 1000 / 30
print("     (a FOLLOW frame, 960x540: %.1f ms)" % ms)
check("frame time: under 20 ms (30 a second with room for the other panes later)", ms < 20, ms)

# ---- every mode's marks: the convoy, the station, the rings -------------------------------
for mode, n, want in ((duel.COOP, 2, ("convoy", "mark")), (duel.SCOOP, 2, ("mark",)),
                      (duel.CTF, 2, ("mark", "mark"))):
    M = Match(mode, n, seed=4)
    v = sv.View(M.s, pkg.ace.SHIPS, surf)
    frame(v, 5, M)
    kinds = tuple(o.kind for _, o in v.scene.marks)
    check("%s: its marks in the scene" % duel.MODE_NAMES[mode], sorted(kinds) == sorted(want), kinds)
    shot("spectate_" + duel.MODE_NAMES[mode].lower().replace(" ", "_"))
M = Match(duel.COOP, 2, seed=5)
v = sv.View(M.s, pkg.ace.SHIPS, surf)
frame(v, int(duel.WAVE_FIRST / DT) + 10, M)
check("coop: the pirates in the scene", len(v.scene.npcs) >= 1 and len(v.scene.npcs) == len(M.s.npcs))
shot("spectate_pirates")

# ---- the host leaves: back to waiting ----------------------------------------------------
M.d[0].stop(M.g[0])
frame(v, 3, M)
check("ended: back to the waiting screen", not M.s.flying and lit(0, 0, W, H) > 200)
check("never sends", M.slink.sent == 0)

# ---- run(): the window end to end; run.py --spectate needs a link ----------------------------
air = Air()
r = sv.run(Link(air, b"\x07" * 6), pkg.ace, frames=5, size=(640, 360))
check("run: five frames in a window, then out", r is None)
import run as run_py        # noqa: E402
try:
    run_py.main(["--spectate"])
    check("run.py --spectate alone: refused", False)
except SystemExit as e:
    check("run.py --spectate alone: refused (needs --duel or --bridge)", e.code == 2, e.code)

if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("ALL PI SPECTATE VIEW TESTS PASSED")
