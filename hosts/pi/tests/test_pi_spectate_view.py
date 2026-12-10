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
import spectate_panes      # noqa: E402
sv.HD = True                # (the views as the shortcuts run them, --hd)
netplay = spectate.netplay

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
check("start: the director on, the main view OVERALL, layout MAIN", v.director.on
      and v.main == "overall" and v.layout == "MAIN")
v.director.on = False               # these checks follow by hand
v.pick(0)
frame(v, 5, M)
o = v.scene.ships[M.d[0].link.id]
check("follow: ANN first (slot 0)", v.slot == 0 and v.followed().name == "ANN")


def shoulder(o):
    """The followed ship seen over its right shoulder (build 253): left of the middle and
    below it, about FOLLOW_BACK ahead."""
    return (-sv.SHOULDER_SIDE * 1.3 < o.x < -sv.SHOULDER_SIDE * 0.6
            and -sv.SHOULDER_UP * 1.3 < o.y < -sv.SHOULDER_UP * 0.5
            and abs(o.z - sv.FOLLOW_BACK) < 150)


check("follow: the others ahead, so over her shoulder at one of them (build 253)",
      v.cam.target is not None and shoulder(o), (v.cam.target, o.x, o.y, o.z))
t = v.cam.target
to = (v.scene.ships[M.d[t[1]].link.id] if t[0] == "p" else None)
check("follow: her target in the middle of the view", to is not None and to.z > 0
      and abs(to.x) < to.z * 0.05 and abs(to.y) < to.z * 0.05, (to.x, to.y, to.z) if to else t)
scale = H / float(sv.VIEW)
sx = W / 2 + o.x * cockpit.FOCAL / o.z * scale     # (over the shoulder: low left)
sy = H / 2 - o.y * cockpit.FOCAL / o.z * scale
check("follow: drawn there", lit(sx - 40, sy - 25, sx + 40, sy + 25) > 30,
      lit(sx - 40, sy - 25, sx + 40, sy + 25))
check("follow: the others ahead (ANN faces the middle)", len(v.scene.ships) == 4)
shot("spectate_follow_ann")

check("keys: 3 follows CAT", v.key(pygame.K_3) and v.followed().name == "CAT")
frame(v, 1, M)
o = v.scene.ships[M.d[2].link.id]
check("keys: the camera goes straight to CAT (over her shoulder)", shoulder(o), (o.x, o.y, o.z))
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

# the shoulder view's target (build 253): enemies ahead within a laser's reach; not a team-mate,
# not one behind; held TARGET_HOLD; nobody: the plain chase spot
class FakeP:
    def __init__(self, slot, pos, nose=(0.0, 0.0, 1.0)):
        self.slot, self.pos, self.dpos, self.dead = slot, pos, None, False
        self.m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0] + list(nose)
        self.dm = None

    def live(self):
        return True


class FakeSpec:
    def __init__(self, mode, players, npcs=None, teams=None):
        self.mode, self.ps, self.npcs = mode, players, npcs or {}
        self.teams = teams or {}

    def players_in(self):
        return self.ps

    def team_of(self, slot):
        return self.teams.get(slot, 0)


me = FakeP(0, (0.0, 0.0, 0.0))
mate, foe = FakeP(1, (0.0, 0.0, 3000.0)), FakeP(2, (500.0, 0.0, 6000.0))
back_foe = FakeP(3, (0.0, 0.0, -2000.0))
cam = sv.Camera()
sp = FakeSpec(duel.TEAMS, [me, mate, foe, back_foe], teams={0: 0, 1: 0, 2: 1, 3: 1})
cam.follow(me, DT, sp)
check("shoulder: not the team-mate nearer ahead, not the foe behind: the foe ahead",
      cam.target == ("p", 2), cam.target)
far = FakeP(4, (0.0, 0.0, game.LASER_RANGE + 500.0))
cam = sv.Camera()
cam.follow(me, DT, FakeSpec(duel.FFA, [me, back_foe, far]))
check("shoulder: nobody ahead in reach: the plain chase spot", cam.target is None
      and abs(cam.pos[2] + sv.FOLLOW_BACK) < 1 and abs(cam.pos[1] - sv.FOLLOW_UP) < 1, cam.pos)
cam = sv.Camera()
near = FakeP(5, (0.0, 0.0, 2000.0))
sp = FakeSpec(duel.FFA, [me, foe])
cam.follow(me, DT, sp)
sp.ps = [me, foe, near]
cam.follow(me, DT, sp)
check("shoulder: a better target within TARGET_HOLD: the first kept", cam.target == ("p", 2))
for _ in range(int(sv.TARGET_HOLD / DT) + 2):
    cam.follow(me, DT, sp)
check("shoulder: after it, the nearer one", cam.target == ("p", 5), cam.target)
cam = sv.Camera()
cam.follow(me, DT, FakeSpec(duel.COOP, [me], npcs={7: spectate.Npc(7, 0)}))
check("shoulder: no pirate ahead (at the middle, beside us): plain", cam.target is None, cam.target)
pir = spectate.Npc(8, 0)
pir.pos = (0.0, 300.0, 4000.0)
cam.follow(me, DT, FakeSpec(duel.COOP, [me], npcs={8: pir}))
check("shoulder: a pirate ahead is a target", cam.target == ("n", 8), cam.target)

# moving: the camera eases after a moving ship and keeps up
v.key(pygame.K_2)
frame(v, 1, M)
M.g[1].speed = 25.0
frame(v, 60, M)
o = v.scene.ships[M.d[1].link.id]
check("follow: a moving ship stays in view, near the chase spot",
      abs(o.x) < 400 and abs(o.y) < 400 and abs(o.z - sv.FOLLOW_BACK) < 400, (o.x, o.y, o.z))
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

# ---- 1st / 3rd person (build 206): V puts every follow view in the player's cockpit
v.key(pygame.K_2)
v.key(pygame.K_v)
frame(v, 2, M)
ben = M.s.roster[1]
pos, m = sv.drawn(ben)
check("V: 1st person, the camera at BEN's ship, on his axes", v.first and v.cam.pos is not None
      and max(abs(a - b) for a, b in zip(v.cam.pos, pos)) < 1e-6
      and max(abs(a - b) for a, b in zip(v.cam.m, m)) < 1e-6)
check("V: his own ship isn't drawn from his cockpit", v.scene.ships[ben.id] not in v.scene.g.objs)
v.key(pygame.K_1)                   # ANN's cockpit, ANN firing: the game's twin beams
frame(v, 2, M)
s_ = H / 240.0
bx, by = W / 2 - 30 * s_, H / 2 + 50 * s_       # half way along the left beam (-60, 100) -> (0, 0)
quiet = lit(bx - 4, by - 4, bx + 4, by + 4)
M.s.roster[0].flags |= 1
v.draw()
check("V: from ANN's cockpit her lasers are the twin beams to the crosshair",
      lit(bx - 4, by - 4, bx + 4, by + 4) > quiet, (quiet, lit(bx - 4, by - 4, bx + 4, by + 4)))
M.s.roster[0].flags &= ~1
shot("spectate_cockpit")
v.key(pygame.K_l)                   # the small panes from the cockpits too
frame(v, 2, M)
check("V: the strip's panes from the cockpits", all(c.pos is not None for c in v.cams.values()))
v.layout = sv.LAYOUTS[0]
v.key(pygame.K_v)
frame(v, 2, M)
check("V again: 3rd person, behind the ship as before", not v.first
      and v.scene.ships[M.s.roster[0].id] in v.scene.g.objs)

# ---- up to 8 players (build 206): the keys 1-8 and the panes
picked = []
real_pick = v.pick
v.pick = picked.append
for k in range(pygame.K_1, pygame.K_9):
    v.key(k)
v.key(pygame.K_9)
v.pick = real_pick
off = 1 if M.s.served else 0
check("keys: 1-8 pick players 1-8 (9 doesn't)", picked == [i + off for i in range(8)], picked)


class Eight:
    flying = True
    roster = {i: None for i in range(1, 9)}


real_spec = v.spec
v.spec = Eight()
for lay in ("STRIP", "GRID"):
    v.layout = lay
    fol = [r for k, _, r in v.panes() if k == "follow"]
    check("8 players: %s has a pane for each, inside the window, none overlapping" % lay,
          len(fol) == 8 and all(surf.get_rect().contains(r) for r in fol)
          and not any(a.colliderect(b) for i, a in enumerate(fol) for b in fol[i + 1:]),
          [tuple(r) for r in fol])
v.layout = "GRID"
check("8 players: GRID is the eight and SCORES, nine cells",
      [k for k, _, _ in v.panes()] == ["follow"] * 8 + ["score"])
v.spec = real_spec
v.layout = sv.LAYOUTS[0]
v.key(pygame.K_2)
frame(v, 1, M)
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

# ---- build 188: ships hide each other (Brian: "visible through each other") ----------------
check("solid: the spectator turns SOLID_SHIPS on", cockpit.SOLID_SHIPS)
sc = sv.Scene(M.s, pkg.ace.SHIPS)
cam_ = sv.Camera()
cam_.pos = (0.0, 0.0, 0.0)
st = sc._stars(cam_, (W / 2) / (H / sv.VIEW), sv.VIEW / 2.0)
xs = [p[0] * cockpit.FOCAL / p[2] for p in st]
ys = [p[1] * cockpit.FOCAL / p[2] for p in st]
hw_ = (W / 2) / (H / sv.VIEW)
check("stars: a sky in every direction, across the whole view",
      len(st) > 60 and min(xs) < -hw_ * 0.8 and max(xs) > hw_ * 0.8
      and min(ys) < -sv.VIEW * 0.4 and max(ys) > sv.VIEW * 0.4, (len(st), min(xs), max(xs)))
from ctx_pygame import Ctx as _Ctx  # noqa: E402
g2 = game.Game(pkg.ace.SHIPS)
g2.set_anchor(0.0, 0.0, 0.0, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])
bp = g2.types["COBRA MK III"]
near = game.Obj(bp, "player", 0.0, 0.0, 0.0)
far = game.Obj(bp, "player", 0.0, 0.0, 0.0)
side = [0.0, 0, -1.0, 0, 1.0, 0, 1.0, 0, 0]     # seen side on: its whole length shows
g2.place(near, 0.0, 0.0, 700.0, side)
g2.place(far, 0.0, 0.0, 1100.0, side)
near.rgb, far.rgb = (1, 0.25, 0.2), (0.3, 0.55, 1)
g2.objs = [far, near]                           # far first, as the views sort them
g2.dust, g2.booms, g2.beam, g2.lock, g2.space = [], [], 0, None, None


def blue_inside():
    surf.fill((0, 0, 0))
    cockpit._draw_world(_Ctx(surf, H / float(sv.VIEW)), g2)
    n = 0
    for x in range(W // 2 - 60, W // 2 + 60, 2):
        for y in range(H // 2 - 8, H // 2 + 8, 2):
            c = surf.get_at((x, y))
            if c.b > 150 and c.r < 120:         # the far (blue) ship's lines
                n += 1
    return n


cockpit.SOLID_SHIPS = False
see_through = blue_inside()
cockpit.SOLID_SHIPS = True
hidden = blue_inside()
check("solid: the far ship's lines hidden behind the near one", hidden < see_through / 3,
      (see_through, hidden))

# ---- build 180: OVERALL, the map, the scoreboard, the layouts, the director ----------------
M = Match(duel.FFA, 4, seed=11)
v = sv.View(M.s, pkg.ace.SHIPS, surf)
frame(v, 10, M)
check("overall: the main view OVERALL (3D) while nothing happens", v.main == "overall"
      and v.followed() is None and v.orbit.pos is not None)
cam = v.orbit
inside = 0
for p in M.s.players_in():          # every player in front of the orbit camera and on screen
    x, y, z = (p.pos[i] - cam.pos[i] for i in range(3))
    cx = x * cam.m[0] + y * cam.m[1] + z * cam.m[2]
    cy = x * cam.m[3] + y * cam.m[4] + z * cam.m[5]
    cz = x * cam.m[6] + y * cam.m[7] + z * cam.m[8]
    hh = sv.VIEW / 2.0
    if cz > 0 and abs(cx * cockpit.FOCAL / cz) < hh * W / H and abs(cy * cockpit.FOCAL / cz) < hh:
        inside += 1
check("overall: the orbit keeps all four players in frame", inside == 4, inside)
check("overall: drawn", lit(0, 0, W, H) > 300)
shot("spectate_overall")
a0 = v.orbit.angle
frame(v, 25, M)
check("overall: it orbits", v.orbit.angle > a0)
v.key(pygame.K_m)
frame(v, 5, M)
check("map: M shows the map", v.use_map and v.main == "overall")
spots = [v.map.to_screen(p.pos[0], p.pos[2], (W / 2) / (H / sv.VIEW), sv.VIEW / 2.0)
         for p in M.s.players_in()]
check("map: every player on it", all(abs(x) < (W / 2) / (H / sv.VIEW) and abs(y) < sv.VIEW / 2
                                      for x, y in spots), spots)
scale = H / sv.VIEW
lit_at = [lit(W / 2 + x * scale - 6, H / 2 + y * scale - 6, W / 2 + x * scale + 6, H / 2 + y * scale + 6)
          for x, y in spots]
check("map: an arrow drawn at each player", all(n > 4 for n in lit_at), lit_at)
shot("spectate_map")
v.key(pygame.K_m)
lines = [t for t, _, _ in spectate_panes.score_lines(M.s)]
check("score: mode, match of rounds, time, a line per player", lines[0] == "FREE FOR ALL"
      and lines[1].startswith("ROUND 1") and sum(1 for t in lines if t.split()[0] in
                                                  ("ANN", "BEN", "CAT", "DAN")) == 4, lines)
v.key(pygame.K_l)
frame(v, 3, M)
kinds = [k for k, _, _ in v.panes()]
check("layout: L to STRIP: the main view and four players down the side", v.layout == "STRIP"
      and kinds == ["main", "follow", "follow", "follow", "follow"], kinds)
r4 = v.panes()[1][2]
check("strip: each player's view 4:3, like an old TV", abs(r4.w / float(r4.h) - 4.0 / 3) < 0.03,
      (r4.w, r4.h))
mr = v.panes()[0][2]
check("strip: the scores drawn over the main view's right side",
      lit(mr.right - int(mr.w * sv.SCORE_W) + 4, 4, mr.right - 4, 120) > 40)
r = v.panes()[1][2]
check("strip: a player's pane drawn", lit(r.x + 2, r.y + 2, r.right - 2, r.bottom - 2) > 50)
shot("spectate_strip")
v.key(pygame.K_l)
frame(v, 3, M)
kinds = [k for k, _, _ in v.panes()]
check("layout: GRID: 3 x 3: four FOLLOW panes, the map, OVERALL, the scores last", v.layout == "GRID"
      and kinds == ["follow"] * 4 + ["map", "overall", "score"]
      and v.panes()[-1][2].bottomright == surf.get_rect().bottomright, kinds)
check("grid: each pane drawn", all(lit(r.x + 2, r.y + 2, r.right - 2, r.bottom - 2) > 30
                                    for _, _, r in v.panes()))
shot("spectate_grid")
t0 = time.perf_counter()
for _ in range(20):
    v.step(DT)
    v.draw()
ms = (time.perf_counter() - t0) * 1000 / 20
print("     (a GRID frame, 960x540: %.1f ms)" % ms)
check("grid: frame time under 30 ms", ms < 30, ms)
v.key(pygame.K_l)
check("layout: and round to MAIN", v.layout == "MAIN")
# the director: a kill -> the victim; a fight -> the shooter; then OVERALL again
M.d[2].last_by, M.d[2].last_by_t = 0, 0.0
M.g[2]._hurt(1000.0)
frame(v, 4, M)
check("director: a kill: FOLLOW the victim (CAT)", v.main == "follow" and v.slot == 2
      and v.director.why == "KILL", (v.main, v.slot, v.director.why))
frame(v, int((spectate_panes.KILL_HOLD + spectate_panes.DIR_MIN) / DT) + 5, M)
check("director: then back to OVERALL", v.main == "overall", (v.main, v.director.why))
d = spectate_panes.Director()
d.held = 99
M.s.roster[0].flags |= netplay.FIRING
ann, ben = M.s.roster[0], M.s.roster[1]
ann.dpos, ann.dm = (0.0, 0.0, 0.0), [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
ben.dpos = (0.0, 0.0, 1500.0)
check("director: firing at someone near: the shooter", d.step(M.s, DT) == 0 and d.why == "FIGHT")
for _ in range(int(spectate_panes.DIR_MAX / DT) + 2):
    d.step(M.s, DT)
check("director: never more than DIR_MAX on one player, then OVERALL", d.target == "overall"
      and 0 in d.rest)
# build 250 (Brian, 2026-12-09: a duel, shooting, "focus was not changing"): a fight at laser
# range counts, a missile after someone is followed, and a quiet game tours the players
d = spectate_panes.Director()
d.held = 99
ben.dpos = (0.0, 0.0, 8000.0)
check("director: firing at someone 8000 off (a duel's range): the shooter",
      d.step(M.s, DT) == 0 and d.why == "FIGHT", (d.target, d.why))
M.s.roster[0].flags &= ~netplay.FIRING
d = spectate_panes.Director()
seen = set()
for _ in range(int(spectate_panes.DIR_MAX * 9 / DT)):
    seen.add(d.step(M.s, DT))
check("director: a quiet game tours the players, OVERALL between",
      "overall" in seen and len(seen - {"overall"}) >= 3, seen)
d = spectate_panes.Director()
d.held = 99
M.s.shots[(0, 1)] = spectate.Shot(0, 1, ("p", 2), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
check("director: a missile after CAT: follow CAT", d.step(M.s, DT) == 2 and d.why == "MISSILE",
      (d.target, d.why))
M.s.shots.clear()
M.s.roster[0].flags &= ~netplay.FIRING
v.key(pygame.K_2)
check("keys: 2 follows BEN and turns the director off", not v.director.on and v.main == "follow"
      and v.slot == 1)
v.key(pygame.K_o)
check("keys: O: OVERALL", v.main == "overall" and v.followed() is None)
v.key(pygame.K_a)
check("keys: A: the director on again", v.director.on)
check("spectator never sends", M.slink.sent == 0)
if sv.sdl_controller is not None:
    check("pad: A the director, B OVERALL, X the map, Y the layout, the d-pad players",
          sv.pad_key(pygame.CONTROLLER_BUTTON_A) == pygame.K_a
          and sv.pad_key(pygame.CONTROLLER_BUTTON_B) == pygame.K_o
          and sv.pad_key(pygame.CONTROLLER_BUTTON_X) == pygame.K_m
          and sv.pad_key(pygame.CONTROLLER_BUTTON_Y) == pygame.K_l
          and sv.pad_key(pygame.CONTROLLER_BUTTON_DPAD_RIGHT) == pygame.K_RIGHT
          and sv.pad_key(pygame.CONTROLLER_BUTTON_BACK) == pygame.K_ESCAPE)

# ---- every mode's marks: the convoy, the station, the rings -------------------------------
for mode, n, want in ((duel.COOP, 2, ("convoy", "mark")), (duel.SCOOP, 2, ("mark",)),
                      (duel.CTF, 2, ("mark", "mark"))):
    M = Match(mode, n, seed=4)
    v = sv.View(M.s, pkg.ace.SHIPS, surf)
    frame(v, 5, M)
    kinds = tuple(o.kind for _, o in v.scene.marks)
    check("%s: its marks in the scene" % duel.MODE_NAMES[mode], sorted(kinds) == sorted(want), kinds)
    shot("spectate_" + duel.MODE_NAMES[mode].lower().replace(" ", "_"))
# ---- Capture Flag's rocks (build 224): the same field everywhere, solid here --------------
M = Match(duel.CTF, 2, seed=7)      # badges: no rocks (build 235)
frame(sv.View(M.s, pkg.ace.SHIPS, surf), 3, M)
check("ctf rocks: badges playing: none heard, none in the scene",
      M.s.field_size == duel.FIELD_NONE and not M.s.field and not M.d[0].field)
M = Match(duel.CTF, 4, seed=6, device=duel.DEV_PC)
v = sv.View(M.s, pkg.ace.SHIPS, surf)
v.director.on = False
frame(v, 5, M)
host_f = M.d[0].field
check("ctf rocks: the spectator heard the host's seed", M.s.field_seed == M.d[0].field_seed
      and len(M.s.field) == len(host_f) > 20)
check("ctf rocks: the same field (shapes and places)",
      [(r.shape, r.x, r.y, r.z) for r in M.s.field] == [(r.shape, r.x, r.y, r.z) for r in host_f])
check("ctf rocks: all in the scene, the big ones filled (SOLID_SHIPS)",
      len(v.scene.rocks) == len(host_f) and cockpit.SOLID_SHIPS
      and any(o.rock_fill for _, o in v.scene.rocks))
far = 0.0
for d_, g_ in zip(M.d, M.g):
    for (rk, o) in d_.rocks:
        x, y, z = g_.world_point(o.x, o.y, o.z)
        far = max(far, abs(x - rk.x), abs(y - rk.y), abs(z - rk.z))
check("ctf rocks: every badge has each rock where the field puts it", far < 5, far)
v.pick(1)
frame(v, 3, M)
shot("spectate_ctf_follow")
v.main = spectate_panes.OVERALL
frame(v, 3, M)
shot("spectate_ctf_overall")
v.key(pygame.K_m)
frame(v, 3, M)
check("ctf rocks: drawn on the map", v.use_map and lit(0, 0, W, H) > 300)
shot("spectate_ctf_map")
v.key(pygame.K_m)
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

# build 256 (Brian: "the scores on the bottom overlap each other, 2 rows"): eight long names
# along the bottom go in two rows, none overlapping, at 16:9 and 4:3; four stay in one row
import results_pane as _rp                              # noqa: E402

_names = ["CPU ACE", "CPU BLADE", "CPU COBRA", "CPU DART", "CPU EAGLE", "CPU FANG",
          "CPU GHOST", "CPU HAWK"]


class _BP:
    def __init__(self, i):
        self.slot, self.name = i + 1, _names[i]

    def live(self):
        return True


class _BS:
    def __init__(self, n):
        self.n = n

    def players_in(self):
        return [_BP(i) for i in range(self.n)]

    def number(self, p):
        return p.slot

    def kills_of(self, p):
        return 10

    def rgb_of(self, p):
        return (1.0, 1.0, 1.0)


_drawn = []
_real_text = sv.cockpit.text
sv.cockpit.text = lambda ctx, t, x, y, size, rgb, align=0: _drawn.append((t, x, y, size, align))
try:
    for _n, _w, _h in ((8, 1280, 720), (8, 1024, 768), (4, 1280, 720)):
        _v = sv.View.__new__(sv.View)
        _v.spec, _v.main, _v.slot = _BS(_n), "overall", None
        _sc = _h / float(sv.VIEW)
        _ctx = sv.hd_ctx(pygame.Surface((_w, _h)), _sc)
        del _drawn[:]
        _v._draw_players(_ctx, _w / 2.0 / _sc, sv.VIEW / 2.0)
        _rows = {}
        for _t, _x, _y, _size, _al in _drawn:
            _wd = _rp._width(_ctx, _t, _size)
            _x0 = _x if _al < 0 else _x - _wd / 2.0
            _rows.setdefault(round(_y, 1), []).append((_x0, _x0 + _wd))
        if _n > 4:                      # build 258: two rows in columns, from the left
            _xs = sorted(round(d[1], 1) for d in _drawn if d[4] < 0)
            check("%d players at %dx%d: both rows from the left, in the same columns"
                  % (_n, _w, _h), len(_xs) == _n and len(set(_xs)) == (_n + 1) // 2, _xs)
        _bad = [1 for _r in _rows.values() for _a, _b in zip(sorted(_r), sorted(_r)[1:])
                if _a[1] > _b[0]]
        _edge = all(_a >= -_w / 2.0 / _sc and _b <= _w / 2.0 / _sc
                    for _r in _rows.values() for _a, _b in _r)
        check("%d players along the bottom at %dx%d: %d row(s), none overlapping"
              % (_n, _w, _h, 2 if _n > 4 else 1),
              len(_drawn) == _n and len(_rows) == (2 if _n > 4 else 1) and not _bad and _edge,
              (len(_rows), _bad, _edge))
finally:
    sv.cockpit.text = _real_text

# build 257 (Brian: "the director messages and game messages can clip each other, make the game
# messages smaller and start lower down"): on the output the feed starts under the caption's
# DIRECTOR line, smaller, and no line reaches past the middle


class _Dir:
    on, why = True, "CPU BLADE FIRING AT CPU EAGLE"


class _FS(_BS):
    feed = [("CPU BLADE > CPU EAGLE: MISSILE", 0.5), ("CPU HAWK > CPU EAGLE: MISSILE", 1.0),
            ("CPU HAWK > CPU EAGLE: ECM", 1.5), ("CPU BLADE > CPU EAGLE: ECM", 2.0),
            ("CPU HAWK > CPU EAGLE", 2.5)]
    result = False


_drawn2 = []
sv.cockpit.text = lambda ctx, t, x, y, size, rgb, align=0: _drawn2.append((t, x, y, size, align))
try:
    for _w, _h in ((1280, 720), (1024, 768)):
        _v = sv.View.__new__(sv.View)
        _v.spec, _v.director, _v.out_style, _v.first, _v.use_map = _FS(8), _Dir(), True, False, False
        _sc = _h / float(sv.VIEW)
        _hw, _hh = _w / 2.0 / _sc, sv.VIEW / 2.0
        _ctx = sv.hd_ctx(pygame.Surface((_w, _h)), _sc)
        del _drawn2[:]
        _v._draw_caption(_ctx, None, _hw, _hh)
        _cap = [d for d in _drawn2]
        del _drawn2[:]
        _v._draw_feed(_ctx, _hw, _hh)
        _cap_low = max(d[2] + d[3] / 2.0 for d in _cap)
        _top = min(d[2] - d[3] / 2.0 for d in _drawn2)
        _left = min(d[1] - _rp._width(_ctx, d[0], d[3]) for d in _drawn2)
        check("%dx%d output: the feed under the DIRECTOR line, smaller, right half only" % (_w, _h),
              len(_drawn2) == 5 and _top > _cap_low + 4 and _left >= -0.5
              and all(d[3] <= sv.FEED_OUT_SIZE for d in _drawn2), (_top, _cap_low, _left))
finally:
    sv.cockpit.text = _real_text

# build 258 (Brian: "players names should be small and not clip over other text"): names are
# NAME_SIZE, moved off the pane's text and off each other, left out if nowhere is clear
_placed = []
_keep_real = sv._real_text
sv._real_text = lambda ctx, t, x, y, size, rgb, align=0: _placed.append((t, x, y, size))
try:
    _ctx = sv.hd_ctx(pygame.Surface((1280, 720)), 3.0)
    _hud = [(_ctx, -40, 20, 40, 30)]            # some text where the first name would go
    _nm = [("CPU DART", 0, 25, (1, 1, 1)), ("CPU BLADE", 0, 25, (1, 1, 1))]   # far, near
    sv.place_names(_ctx, _nm, 213, 120, _hud)
    _bx = []
    for _t, _x, _y, _size in _placed:
        _wd = _rp._width(_ctx, _t, _size)
        _bx.append((_x - _wd / 2, _y - _size * 0.6, _x + _wd / 2, _y + _size * 0.6))
    _hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    check("names small, clear of the text and of each other (nearest placed first)",
          len(_placed) == 2 and all(d[3] == sv.NAME_SIZE < 10 for d in _placed)
          and not any(_hit(b, (-40, 20, 40, 30)) for b in _bx) and not _hit(_bx[0], _bx[1])
          and _placed[0][0] == "CPU BLADE", _placed)
    del _placed[:]
    _wall = [(_ctx, -300, -200, 300, 200)]      # text everywhere: the name is left out
    sv.place_names(_ctx, [("CPU ACE", 0, 0, (1, 1, 1))], 213, 120, _wall)
    check("a name with nowhere clear is left out", not _placed, _placed)
finally:
    sv._real_text = _keep_real

if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("ALL PI SPECTATE VIEW TESTS PASSED")
