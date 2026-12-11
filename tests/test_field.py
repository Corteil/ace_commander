"""Capture Flag's asteroid field (build 224, field.py, plans/MULTIPLAYER_EXTRAS.md 4): the
same field from the host's seed on every device, the open tubes, the rocks solid, stopping
lasers and missiles and blocking lock, turning slowly, and drawn far to near with a big rock
filled only when something is behind it. Uses the game's own ship data, so it runs without
Elite's files. Proves the rules on a PC only."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import config, cockpit, duel, field, game, rules, rock_ships
duel.COUNTDOWN = 0.0
SHIPS = ace_commander.ace.SHIPS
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
        self.air, self.id, self.inbox, self.sent = air, ident, [], []
        air.links.append(self)

    def send(self, msg):
        self.sent.append(bytes(msg))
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
    return g


def ctf(n=2, devices=None, dense=False, rings=5000, party=False):
    air = Air()
    ds = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 7, i + 1])), "P%d" % i, i + 1) for i in range(n)]
    for i, d_ in enumerate(ds):
        d_.device = devices[i] if devices else duel.DEV_PC     # (build 235: rocks need Pis)
    ds[0].host(duel.CTF)
    ds[0].field_pick = 1 if dense else 0
    ds[0].rings_pick = rings
    ds[0].set_party(party)
    for _ in range(8):
        for d_ in ds:
            d_.lobby_step(DT)
    for j in ds[1:]:
        j.join(j.hosts()[0])
        for _ in range(8):
            for d_ in ds:
                d_.lobby_step(DT)
    assert ds[0].start_game()
    gs = [flight(70 + i) for i in range(n)]
    ds[0].start(gs[0])
    for _ in range(2):
        for d_ in ds[1:]:
            d_.lobby_step(DT)
    for d_, g_ in zip(ds[1:], gs[1:]):
        assert d_.go
        d_.start(g_)
    for g_ in gs:
        g_.speed = 0.0
    return ds, gs


def fly(ds, gs, n, ctl=None):
    for _ in range(n):
        for i, (d_, g_) in enumerate(zip(ds, gs)):
            p, r, t, f, m = (ctl or {}).get(i, (0.0, 0.0, -1.0, False, False))
            g_.step(DT, p, r, t, f, m)
            d_.flight_step(g_, DT)


# ---- the shapes -----------------------------------------------------------------------
bps = field.blueprints()
check("shapes: nine (three designs, three sizes)", len(rock_ships.ROCKS) == 9 and len(bps) == 9)
for d in range(3):
    sizes = [bps[d * 3 + s].isize for s in range(3)]
    check("shapes: %s small ~75, medium ~300, large ~1000 from the middle" % rock_ships.ROCKS[d * 3][5],
          abs(sizes[0] - 75) <= 2 and abs(sizes[1] - 300) <= 2 and abs(sizes[2] - 1000) <= 2, sizes)
check("shapes: convex, every face's corners on or behind its plane (to the normals' rounding)",
      all(all(sum(n[k] * (v[k] - bp.verts[bp.face_vert[f]][k]) for k in range(3)) <= 64 * (3 + bp.isize // 60)
              for v in bp.verts) for bp in bps for f, n in enumerate(bp.normals) if bp.face_vert[f] >= 0))
check("shapes: whole numbers small enough for draw_ship (no big ints on the badge)",
      all(abs(c) <= 1024 for bp in bps for v in bp.verts for c in v))

# ---- the field --------------------------------------------------------------------------
f1 = field.make(1234)
f2 = field.make(1234)
f3 = field.make(1235)
key = lambda f: [(r.shape, r.x, r.y, r.z, r.axes, r.spin) for r in f]
check("field: the same seed, the same field", key(f1) == key(f2))
check("field: another seed, another field", key(f1) != key(f3))
counts = [sum(1 for r in f1 if r.size == s) for s in (field.SMALL, field.MEDIUM, field.LARGE)]
check("field: 12 small, 8 medium, 4 large", counts == [field.FIELD_SMALL, field.FIELD_MEDIUM,
                                                        field.FIELD_LARGE], counts)
ok_all = True
for seed in range(0, 65536, 997):
    f = field.make(seed)
    if len(f) != 24:
        ok_all = False
    for i, a in enumerate(f):
        if not field._clear(a.x, a.y, a.z, a.far):
            ok_all = False
        for b in f[i + 1:]:
            if math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) < a.far + b.far + field.GAP:
                ok_all = False
check("field: every seed: 24 rocks, none in the open tubes, none touching", ok_all)
starts = [duel.spawn_pose(duel.CTF, 0, team=t, mate=m)[:3] for t in (0, 1) for m in range(4)]
rings = [(0, 0, -duel.RING_Z), (0, 0, duel.RING_Z)]
check("field: the starts and the rings clear of every rock",
      all(math.dist(p, (r.x, r.y, r.z)) > r.far + 1000 for p in starts + rings for r in f1))
check("field: the large rocks near the middle", all(abs(r.z) <= field.LARGE_Z for r in f1
                                                     if r.size == field.LARGE))


def _inside(rk, t, p):
    """p (world) inside rock rk's real faces at match time t."""
    bp = field.blueprints()[rk.shape]
    m = rk.axes_at(t)
    d = (p[0] - rk.x, p[1] - rk.y, p[2] - rk.z)
    q = [(d[0] * m[i] + d[1] * m[i + 1] + d[2] * m[i + 2]) / 16384.0 for i in (0, 3, 6)]
    for n in bp.normals:
        if n[0] * q[0] + n[1] * q[1] + n[2] * q[2] > max(n[0] * v[0] + n[1] * v[1] + n[2] * v[2]
                                                          for v in bp.verts):
            return False
    return True


def _blocked(rocks, a, b, t):
    """The straight flight from a to b passes through a rock (its faces), sampled every 40."""
    n = int(math.dist(a, b) / 40)
    for i in range(n + 1):
        p = [a[k] + (b[k] - a[k]) * i / n for k in range(3)]
        if abs(p[2]) < 1200 and any(_inside(rk, t, p) for rk in rocks[:1]):
            return True
    return False


blk = True
rim = [(duel.RING_R * math.cos(k * math.pi / 4), duel.RING_R * math.sin(k * math.pi / 4))
       for k in range(8)] + [(0, 0)]
for seed in (1, 1234, 4321, 9999, 40000, 65535):
    f = field.make(seed)
    b0 = f[0]
    if b0.shape != field.LUMP * 3 + field.LARGE or abs(b0.x) > field.BLOCK_XY \
            or abs(b0.y) > field.BLOCK_XY or abs(b0.z) > field.BLOCK_Z:
        blk = False
    for t in (0.0, 17.0, 95.0):
        for ax, ay in rim:
            for bx, by in rim:
                if not _blocked(f, (ax, ay, -duel.RING_Z), (bx, by, duel.RING_Z), t):
                    blk = False
check("field: a large lump blocks every straight flight from one ring to the other (build 226)",
      blk)
r0 = f1[0]
a0 = list(r0.axes_at(0.0))
a1 = list(r0.axes_at(30.0))
check("field: a rock turns with the match's time", a0 != a1 and a0 == r0.axes)
check("field: and stays square (unit axes)", all(abs(math.sqrt(sum(v * v for v in a1[i:i + 3])) - 16384) < 40
                                               for i in (0, 3, 6)))

# ---- the seed in START: the same field everywhere ------------------------------------------
ds, gs = ctf(2)
check("game: the guest has the host's seed and field", ds[1].field_seed == ds[0].field_seed
      and key(ds[1].field) == key(ds[0].field) and len(ds[0].field) == 24)
check("game: the rocks in each game, as marks with a size", all(len(g_.field) == 24 and all(
      o.kind == "mark" and o.rock_r > 0 for o in g_.field) for g_ in gs))
fly(ds, gs, 30)
far = 0.0
for d_, g_ in zip(ds, gs):
    for rk, o in d_.rocks:
        x, y, z = g_.world_point(o.x, o.y, o.z)
        far = max(far, abs(x - rk.x), abs(y - rk.y), abs(z - rk.z))
check("game: each rock where the field puts it, in both games", far < 5, far)
spl = [o for rk, o in ds[0].rocks if rk.design == field.SPLINTER]
check("game: splinters are boxes, lumps and chunks spheres", all(o.box is not None for o in spl)
      and all(o.box is None for rk, o in ds[0].rocks if rk.design != field.SPLINTER))
ds[0].stop(gs[0])
check("game: leaving clears the field", gs[0].field == [] and not any(o.rock_r for o in gs[0].objs))
d = duel.Duel(Link(Air(), b"\x02\x00\x00\x00\x08\x01"), "X", 1)
d.host(duel.TEAMS)
d.start_game()
gt = flight(5)
d.start(gt)
check("game: no rocks in other modes", gt.field == [] and not d.rocks)


# ---- the rules, on one Game ------------------------------------------------------------
def rock_game(design=field.LUMP, size=field.LARGE, at=(0, 0, 3000)):
    g = flight(9)
    g.objs[:] = []
    bp = bps[design * 3 + size]
    o = game.Obj(bp, "mark", float(at[0]), float(at[1]), float(at[2]))
    o.rock_r = field.Rock(design * 3 + size, 0, 0, 0, [16384, 0, 0, 0, 16384, 0, 0, 0, 16384],
                          (0, 1), 0.0).r
    o.rock_fill = size != field.SMALL
    if design == field.SPLINTER:
        o.box = duel.solid_box(bp)
    g.objs.append(o)
    g.field = [o]
    g.speed = 0.0
    g.quiet = True          # (no pirates arriving)
    return g, o


g, o = rock_game(at=(0, 0, 0))
o.z = float(o.rock_r)       # its middle a radius ahead: you are inside
h0 = g.shield + g.hull
g.step(DT, 0.0, 0.0, 0.0, False, False)
d_now = math.sqrt(o.x ** 2 + o.y ** 2 + o.z ** 2)
check("ram: out of the rock (its size and yours, and the bounce)", d_now >= o.rock_r + game.PLAYER_R, d_now)
check("ram: it hurts", g.shield + g.hull < h0)
h1 = g.shield + g.hull
o.z = float(o.rock_r) * 0.5
g.step(DT, 0.0, 0.0, 0.0, False, False)
check("ram: not again at once (RAM_AGAIN)", g.shield + g.hull == h1)

g, o = rock_game(field.SPLINTER, field.LARGE, at=(0, 0, 0))
o.y = 0.0
o.z = 0.0           # in the middle of its box
g.step(DT, 0.0, 0.0, 0.0, False, False)
b = o.box
m = o.m
lx = -(o.x * m[0] + o.y * m[1] + o.z * m[2])
ly = -(o.x * m[3] + o.y * m[4] + o.z * m[5])
lz = -(o.x * m[6] + o.y * m[7] + o.z * m[8])
inside = (b[0] - game.PLAYER_R < lx < b[1] + game.PLAYER_R and b[2] - game.PLAYER_R < ly < b[3] + game.PLAYER_R
          and b[4] - game.PLAYER_R < lz < b[5] + game.PLAYER_R)
check("ram: a splinter: out of its box", not inside, (lx, ly, lz))


def target(g, z):
    t = game.Obj(g.types[game.PIRATES[0]], "ship", 0.0, 0.0, float(z))
    t.state = "trade"
    g.objs.append(t)
    return t


g, o = rock_game(at=(0, 0, 3000))
t = target(g, 6000)
e0 = t.energy
for _ in range(10):
    g.step(DT, 0.0, 0.0, 0.0, True, False)
check("laser: a rock in the way takes the shot", t.energy == e0 and not o.dead)
o.x = 3000.0
g.cool = 0.0
for _ in range(10):
    g.step(DT, 0.0, 0.0, 0.0, True, False)
check("laser: moved aside, the shot hits", t.energy < e0)

g, o = rock_game(at=(0, 0, 3000))
t = target(g, 6000)
check("lock: hidden behind the rock", g.hidden(t))
g.armed = True
for _ in range(int(game.LOCK_TIME / DT) + 10):
    g.step(DT, 0.0, 0.0, 0.0, False, False)
check("lock: none through a rock", g.lock is None and not g.locked)
o.x = 3000.0
for _ in range(int(game.LOCK_TIME / DT) + 10):
    g.step(DT, 0.0, 0.0, 0.0, False, False)
check("lock: in the clear, it locks", g.lock is t and g.locked)

g, o = rock_game(at=(0, 0, 3000))
t = target(g, 6000)
mi = game.Obj(g.missile_bp, "pmissile", 0.0, -40.0, 80.0)
mi.target = t
mi.t = 8.0
g.objs.append(mi)
e0 = t.energy
for _ in range(80):
    g.step(DT, 0.0, 0.0, 0.0, False, False)
check("missile: into the rock: explodes there", mi.dead and mi.rocked and t.energy == e0)
g, o = rock_game(at=(0, 0, 3000))
em = game.Obj(g.missile_bp, "missile", 0.0, 0.0, 6000.0)
game._look(em.m, 0.0, 0.0, -1.0)
em.t = 8.0
g.objs.append(em)
g.ecm = False
h0 = g.shield + g.hull
for _ in range(120):
    g.step(DT, 0.0, 0.0, 0.0, False, False)
check("missile: one at you, into the rock: explodes there, no harm",
      em.dead and em.rocked and g.shield + g.hull == h0, (em.dead, em.rocked, em.z, g.shield + g.hull, h0))

# a missile at you from another player, into a rock: GONE says so, not a hit
ds, gs = ctf(2)
key_ = (ds[1].slot, 1)
mo = game.Obj(gs[0].missile_bp, "missile", 0.0, 0.0, 3000.0)
mo.dead = True
mo.rocked = True
ds[0].incoming[key_] = mo
ds[1].link.inbox.clear()
fly(ds, gs, 1)
gone = [m_ for m_ in ds[0].link.sent if m_[2] == duel.GONE_PKT]
why = [duel.struct.unpack_from(duel.GONE_FMT, m_, 0)[3] for m_ in gone]
check("missile: another's, into a rock: GONE_ROCK, and it didn't hit you",
      duel.GONE_ROCK in why and ds[0].last_by == duel.NOBODY, why)


# ---- drawing: far to near, a big rock filled only with something behind it ----------------
class CountCtx:
    CENTER = LEFT = RIGHT = MIDDLE = "x"

    def __init__(self):
        self.fills = []
        self.col = None
        self.line_width = 1
        self.n_lines = 0

    def rgb(self, r, g, b):
        self.col = (r, g, b)
        return self

    def rgba(self, *a):
        return self

    def begin_path(self):
        return self

    def move_to(self, x, y):
        return self

    def line_to(self, x, y):
        self.n_lines += 1
        return self

    def rectangle(self, *a):
        return self

    def arc(self, *a):
        return self

    def stroke(self):
        return self

    def text(self, s):
        return self

    def move_to_text(self, *a):
        return self

    def save(self):
        return self

    def restore(self):
        return self

    def translate(self, *a):
        return self

    def scale(self, *a):
        return self

    def close_path(self):
        return self

    def __getattr__(self, name):        # anything else the HUD calls: does nothing
        return lambda *a, **k: self

    def fill(self):
        self.fills.append(self.col)
        return self

    def black_fills(self):
        return sum(1 for c in self.fills if c == (0, 0, 0))


def draw_count(g):
    c = CountCtx()
    cockpit.VIEW_HW = cockpit.VIEW_HH = 120
    cockpit._draw_world(c, g)
    return c.black_fills() - 1      # (the view's own black background)


cockpit.SOLID_SHIPS = False
g, o = rock_game(at=(0, 0, 3000))
check("draw: a big rock with nothing behind: not filled", draw_count(g) == 0)
t = target(g, 6000)
check("draw: a ship behind it: filled (it hides the ship)", draw_count(g) == 1)
cockpit.FILLS_MAX = 0
check("draw: FILLS_MAX 0: never", draw_count(g) == 0)
cockpit.FILLS_MAX = 3
g, o = rock_game(size=field.SMALL, at=(0, 0, 400))
t = target(g, 6000)
check("draw: a small rock: never filled", draw_count(g) == 0)
g, o = rock_game(at=(0, 0, 3000))
t = target(g, 1500)
check("draw: a ship in front of the rock: the rock not filled", draw_count(g) == 0)
g = flight(3)
g.objs[:] = []
g.field = []
rocks = []
for i in range(6):          # six big rocks in a row, one behind the other, a ship at the back
    _, o = rock_game(at=(0, 0, 0))
    o.z = 3000.0 + 2500 * i
    g.objs.append(o)
    rocks.append(o)
g.field = rocks
target(g, 30000)
check("draw: at most FILLS_MAX fills a frame", draw_count(g) == cockpit.FILLS_MAX)
cockpit.SOLID_SHIPS = True
g, o = rock_game(at=(0, 0, 3000))
check("draw: SOLID_SHIPS (the Pi's spectator): filled always", draw_count(g) == 1)
cockpit.SOLID_SHIPS = False

# build 230: a rock partly behind you (its middle level with you, beside you) is cut at the
# near plane: drawn, and filled over a ship behind it
for zc in (0.0, 300.0):
    g, o = rock_game(at=(1200.0, 0.0, zc))     # (outside it: its corners are 1000 out)
    t = target(g, 6000)
    t.x = 1300.0
    lines = CountCtx()
    cockpit.VIEW_HW = cockpit.VIEW_HH = 120
    drawn = cockpit.draw_ship(lines, o, (1, 1, 1), cockpit.WIRE_MIN, False)
    check("near: a rock beside you, its middle %d ahead: its lines drawn" % zc,
          drawn and lines.n_lines > 0, lines.n_lines)
    check("near: ... and filled over the ship behind it", draw_count(g) == 1, draw_count(g))
g, o = rock_game(at=(1200.0, 0.0, -1200.0))
check("near: a rock wholly behind you: not drawn", not cockpit.draw_ship(CountCtx(), o))
g, o = rock_game(at=(5200.0, 0.0, 250.0))
check("near: a rock beside you but far off to the side: off the screen (takes no fill)",
      cockpit._screen_box(o) < 0)
g, o = rock_game(at=(1200.0, 0.0, 250.0))
check("near: one right beside you: on the screen", cockpit._screen_box(o) > 0)
ok_cut = True
for zc in range(-990, 1000, 15):    # every distance from almost wholly behind to in front
    for xc in (1100.0, -1100.0, 0.0):
        g, o = rock_game(at=(xc, 300.0, float(zc)))
        if xc == 0.0:
            o.y = 1100.0
        for t_ in (0.0, 40.0):
            o.m[:] = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0] if t_ == 0.0 else \
                [0.6, 0.8, 0.0, -0.8, 0.6, 0.0, 0.0, 0.0, 1.0]
            try:
                cockpit.draw_ship(CountCtx(), o, (1, 1, 1), cockpit.WIRE_MIN, True)
            except Exception as e:
                ok_cut = False
check("near: cut and filled at every distance, no error (fewer than 3 points too)", ok_cut)

# build 229: a rock in front of a ring is filled before nearer rocks that cover only rocks
g, front = rock_game(at=(0, 0, 9000))
ring = game.Obj(duel.ring_blueprint(), "mark", 0.0, 0.0, 30000.0)
g.objs.append(ring)
for k in range(3):          # three nearer pairs at the edge, each a rock in front of a rock
    for z in (6000.0, 4000.0):
        _, r = rock_game(field.LUMP, field.MEDIUM, at=(-1700.0 * z / 4000.0,
                                                       (900.0 * k - 900.0) * z / 4000.0, z))
        g.objs.append(r)
        g.field.append(r)
seen = {}
real = cockpit.draw_ship


def spy(ctx, o, rgb=None, wire_min=cockpit.WIRE_MIN, solid=False):
    seen[id(o)] = solid
    return real(ctx, o, rgb, wire_min, solid)


cockpit.draw_ship = spy
draw_count(g)
cockpit.draw_ship = real
nfill = sum(1 for v in seen.values() if v)
check("draw: the rock in front of a ring is filled first (build 229)", seen.get(id(front)) is True
      and nfill == cockpit.FILLS_MAX, (seen.get(id(front)), nfill))

# ---- build 225: the flag lamp and the rings on the radar ----------------------------------
ds, gs = ctf(2)
check("lamp: Capture Flag: unlit while you carry nothing", cockpit.flag_lamp(gs[0]) is False)
ds[0].carrier[1] = ds[0].slot
check("lamp: lit in the colour of the flag you carry", cockpit.flag_lamp(gs[0]) == duel.TEAM_RGB[1])
check("lamp: none outside multiplayer", cockpit.flag_lamp(flight(1)) is None)
check("lamp: none in other modes", cockpit.flag_lamp(gt) is None)
kinds = sorted(set(cockpit.radar_kind(o) for o in gs[0].objs if o.kind == "mark"))
check("radar: rocks and rings shown their own way", kinds == ["ring", "rock"], kinds)
c = CountCtx()
cockpit.draw_hud(c, gs[0])
check("radar: the HUD draws with the field (no error)", len(c.fills) > 0)

# ---- build 227: DENSE (Pi-only games), the device in HELLO, the DEBUG test field ----------
NDENSE = field.DENSE_LARGE + field.DENSE_MEDIUM + field.DENSE_SMALL
d1 = field.make(1234, True)
check("dense: the same field from the same seed", [(r.shape, r.x, r.y, r.z) for r in d1]
      == [(r.shape, r.x, r.y, r.z) for r in field.make(1234, True)])
ok_all = True
for seed in range(0, 65536, 1999):
    f = field.make(seed, True)
    # build 231: a sphere: every rock wholly inside SPHERE_R, the large ones within LARGE_K,
    # reaching out past NORMAL's box on every axis, and some behind each ring
    if len(f) != NDENSE \
            or any(math.sqrt(r.x * r.x + r.y * r.y + r.z * r.z) + r.far > field.SPHERE_R for r in f) \
            or any(math.sqrt(r.x * r.x + r.y * r.y + r.z * r.z) + r.far > field.SPHERE_R * field.LARGE_K
                   for r in f[1:] if r.size == field.LARGE) \
            or max(abs(r.x) for r in f) <= field.FIELD_X or max(abs(r.y) for r in f) <= field.FIELD_Y \
            or not any(r.z > duel.RING_Z for r in f) or not any(r.z < -duel.RING_Z for r in f):
        ok_all = False
    for i, a in enumerate(f):
        if not field._clear(a.x, a.y, a.z, a.far):
            ok_all = False
        for b in f[i + 1:]:
            if math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) < a.far + b.far + field.GAP:
                ok_all = False
check("dense: every seed: %d rocks inside the sphere, out past NORMAL's box, some behind each "
      "ring, the tubes open, none touching" % NDENSE, ok_all)
starts = [duel.spawn_pose(duel.CTF, 0, team=t, mate=m)[:3] for t in (0, 1) for m in range(4)]
check("dense: the starts and the rings clear of every rock",
      all(math.dist(p, (r.x, r.y, r.z)) > r.far + 1000 for p in starts + rings for r in d1))
blk = True
for seed in (5, 777, 31337):
    f = field.make(seed, True)
    for ax, ay in rim[::2]:
        for bx, by in rim[::2]:
            if not _blocked(f, (ax, ay, -duel.RING_Z), (bx, by, duel.RING_Z), 0.0):
                blk = False
check("dense: the blocker still blocks the line between the rings", blk)

# build 228: rings are hoops, never filled (the Pi's solid ships too)
cockpit.SOLID_SHIPS = True
g = flight(3)
o = game.Obj(duel.ring_blueprint(), "mark", 0.0, 0.0, 2000.0)
g.objs = [o]
c = CountCtx()
cockpit._draw_obj(c, g, o)
check("rings: not filled with solid ships (seen through)", len(c.fills) == 0, len(c.fills))
cockpit.SOLID_SHIPS = False

PI, BADGE, ZERO = duel.DEV_PC, duel.DEV_BADGE, duel.DEV_ZERO
ds, gs = ctf(2, [PI, PI], dense=True)
check("device: heard in HELLO", ds[0].guests[0].device == PI if ds[0].guests else
      all(p.device == PI for p in ds[0].players.values()))
check("dense: two Pis: DENSE, in START, the same rocks in both games",
      ds[0].field_size == 1 and ds[1].field_size == 1 and len(gs[0].field) == NDENSE
      and [(rk.x, rk.z) for rk, _ in ds[0].rocks] == [(rk.x, rk.z) for rk, _ in ds[1].rocks])
fly(ds, gs, 5)
check("dense: rocks don't count against MAX_OBJECTS", gs[0].n_objs() < game.MAX_OBJECTS)
ds, gs = ctf(2, [PI, BADGE], dense=True)
check("235: a badge in the game: no rocks at all (NONE)",
      ds[0].field_size == duel.FIELD_NONE and ds[1].field_size == duel.FIELD_NONE
      and not gs[0].field and not gs[1].field and not ds[1].rocks, ds[0].field_size)
fly(ds, gs, 20)
check("235: ... a Capture Flag game still runs without them (rings there)",
      not gs[0].over and any(o.bp.name == "RING" for o in gs[1].objs))
ds, gs = ctf(2, [PI, duel.DEV_RP2350])
check("235: a Tufty in the game: no rocks", ds[0].field_size == duel.FIELD_NONE and not gs[0].field)
ds, gs = ctf(2, [BADGE, BADGE])
check("235: badges alone: no rocks", ds[0].field_size == duel.FIELD_NONE and not gs[1].field)
ds, gs = ctf(2, [PI, ZERO])
check("235: a Pi Zero 2 class: NORMAL rocks", ds[0].field_size == 0 and len(gs[1].field) == 24)
ds, gs = ctf(2, [PI, ZERO], dense=True)
check("236: a CardputerZero in the game: DENSE (Brian)", ds[0].field_size == 1, ds[0].field_size)
air = Air()
hb = duel.Duel(Link(air, bytes([2, 0, 0, 0, 8, 1])), "BADGE", 1)
hb.host(duel.CTF)
check("dense: no FIELD line when a badge hosts", not hb.can_dense())
hp = duel.Duel(Link(air, bytes([2, 0, 0, 0, 8, 2])), "PI", 2)
hp.device = PI
hp.host(duel.CTF)
hp.step_field(1)
check("dense: a Pi hosting alone: FIELD: DENSE", hp.can_dense() and hp.field_text() == "FIELD: DENSE")
hp.guests.append(duel.Player(b"\x02\x00\x00\x00\x08\x03"))
check("235: a badge joins: FIELD: NONE (NOT ALL PIS), and NONE if started",
      hp.field_text() == "FIELD: NONE (NOT ALL PIS)" and hp.field_now() == duel.FIELD_NONE,
      hp.field_text())
hp.guests[0].device = ZERO
check("236: a CardputerZero joins: FIELD: DENSE",
      hp.field_text() == "FIELD: DENSE" and hp.field_now() == 1, hp.field_text())
hp.step_field(2)        # (past HUGE: build 237)
check("235: FIELD: NONE can be picked", hp.field_text() == "FIELD: NONE" and
      hp.field_now() == duel.FIELD_NONE)
hp.step_field(-2)       # (back to DENSE)
hp.is_server = True
hp.guests[0].device = PI
check("dense: a server (no ship) with Pis: DENSE", hp.field_now() == 1)
hp.set_mode(duel.DUEL)
check("dense: only in Capture Flag", hp.field_now() == 0 and not hp.can_dense())
sys.path.insert(0, os.path.join(REPO, "hosts", "pi"))
import run as pi_run
mf = os.path.join(HERE, "_model.tmp")
FAST = duel.DEV_FAST
for model, want in (("Raspberry Pi 5 Model B Rev 1.0", FAST), ("Raspberry Pi Zero 2 W Rev 1.0", ZERO),
                    ("Raspberry Pi 3 Model B Plus Rev 1.3", ZERO), ("Raspberry Pi 500 Rev 1.0", FAST),
                    ("Raspberry Pi Compute Module 5 Lite Rev 1.0", FAST),
                    ("Raspberry Pi 4 Model B Rev 1.5", PI), ("Raspberry Pi 400 Rev 1.0", PI),
                    ("Raspberry Pi Compute Module 4 Rev 1.0", PI),
                    ("Raspberry Pi Compute Module 0 Rev 1.0", ZERO)):
    with open(mf, "w") as f_:
        f_.write(model + "\0")
    check("device: the Pi host reads its model: " + model, pi_run.device_type(mf) == want)
os.remove(mf)
check("237: a computer (no model file) is DEV_FAST", pi_run.device_type("/nonexistent") == FAST)

# build 237: HUGE, 4 x DENSE inside HUGE_R, only with every player (and a server) on a Pi 5 class
hf = field.make(1234, duel.FIELD_HUGE)
check("237: HUGE: 432 rocks, all inside HUGE_R, none touching", len(hf) == 432 and all(
    math.sqrt(r.x * r.x + r.y * r.y + r.z * r.z) + r.far <= field.HUGE_R for r in hf), len(hf))
check("237: HUGE: the same field from the same seed",
      [(r.x, r.z) for r in field.make(77, 3)] == [(r.x, r.z) for r in field.make(77, 3)])
check("237: sphere_r: DENSE 10000, HUGE 15874", field.sphere_r(1) == 10000 and field.sphere_r(3) == 15874)
air = Air()
h5 = duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, 1])), "PI5", 1)
h5.device = FAST
h5.host(duel.CTF)
order = []
for _ in range(4):
    order.append(h5.field_text())
    h5.step_field(1)
check("237: the FIELD line goes NORMAL, DENSE, HUGE, NONE",
      order == ["FIELD: NORMAL", "FIELD: DENSE", "FIELD: HUGE", "FIELD: NONE"], order)
h5.field_pick = duel.FIELD_HUGE
check("237: a Pi 5 alone: HUGE", h5.field_now() == duel.FIELD_HUGE)
h5.guests.append(duel.Player(b"\x02\x00\x00\x00\x09\x02"))
h5.guests[0].device = PI
check("237: a Pi 4 joins: DENSE, the line says why",
      h5.field_now() == 1 and h5.field_text() == "FIELD: HUGE (NOT ALL PI 5S)", h5.field_text())
h5.guests[0].device = ZERO
check("237: a CardputerZero joins: DENSE", h5.field_now() == 1)
h5.guests[0].device = BADGE
check("237: a badge joins: NONE", h5.field_now() == duel.FIELD_NONE)
h5.guests[0].device = FAST
h5.is_server = True
h5.device = PI
check("237: a server on a Pi 4 (it draws them all): DENSE", h5.field_now() == 1)


def ctf_huge(devices):
    air_ = Air()
    ds_ = [duel.Duel(Link(air_, bytes([2, 0, 0, 0, 6, i + 1])), "P%d" % i, i + 1)
           for i in range(len(devices))]
    for d_, dv in zip(ds_, devices):
        d_.device = dv
    ds_[0].host(duel.CTF)
    ds_[0].field_pick = duel.FIELD_HUGE
    for _ in range(8):
        for d_ in ds_:
            d_.lobby_step(DT)
    for j in ds_[1:]:
        j.join(j.hosts()[0])
        for _ in range(8):
            for d_ in ds_:
                d_.lobby_step(DT)
    assert ds_[0].start_game()
    gs_ = [flight(80 + i) for i in range(len(devices))]
    ds_[0].start(gs_[0])
    for _ in range(2):
        for d_ in ds_[1:]:
            d_.lobby_step(DT)
    for d_, g_ in zip(ds_[1:], gs_[1:]):
        d_.start(g_)
    return ds_, gs_


ds, gs = ctf_huge([FAST, FAST])
check("237: two Pi 5s: HUGE in START, the same 432 rocks in both games",
      ds[0].field_size == 3 and ds[1].field_size == 3 and len(gs[0].field) == 432
      and [(rk.x, rk.z) for rk, _ in ds[0].rocks] == [(rk.x, rk.z) for rk, _ in ds[1].rocks])
ds, gs = ctf_huge([FAST, PI])
check("237: a Pi 5 and a Pi 4: DENSE", ds[0].field_size == 1 and len(gs[1].field) == NDENSE)

app = ace_commander.AceCommander()
app.game = None
app._start_flight(False)
g = app.game
n0 = g.n_objs()
app._debug("TEST FIELD: OFF")
check("test field: NORMAL round a practice flight", app.tfield_kind == 1 and len(g.field) == 24
      and g.anchor is not None and g.n_objs() == n0 + 2, (len(g.field), g.n_objs(), n0))
for _ in range(30):
    bs.tick(app)
c = CountCtx()
app.draw(c)
check("test field: flies and draws", app.tfield_f > 0 and len(c.fills) > 0)
app._debug("TEST FIELD: NORMAL")
check("test field: DENSE", app.tfield_kind == 2 and len(g.field) == NDENSE)
app._debug("TEST FIELD: DENSE")
check("237: test field: HUGE", app.tfield_kind == 3 and len(g.field) == 432, len(g.field))
app._debug("TEST FIELD: HUGE")
check("test field: OFF: rocks, rings and anchor gone", app.tfield is None and not g.field
      and g.anchor is None and not any(o.rock_r for o in g.objs))
app._debug("TEST FIELD: OFF")
app._start_flight(False)
check("test field: gone with a new flight", app.tfield is None and not app.game.field)
app.dueling = True
check("test field: not offered in a multiplayer game", not app._cheat_ok("TEST FIELD", True))
app.dueling = False

# ---- build 231: the sphere is the playing field's edge (DENSE only) ----------------------
IDENT = [1, 0, 0, 0, 1, 0, 0, 0, 1]


def put(g_, x, y, z):
    g_.set_anchor(x, y, z, IDENT)


ds, gs = ctf(2, [PI, PI], dense=True)
R = field.SPHERE_R
gs[1].god = True                    # (no rock can end the test; the edge still does)
fly(ds, gs, 3)
check("edge: inside the field: nothing said", ds[1].edge == 0 and not gs[1].over)
put(gs[1], 0.0, R - duel.EDGE_WARN + 300, 0.0)
fly(ds, gs, 2)
check("edge: near it: FIELD EDGE", ds[1].edge == 1 and "FIELD EDGE" in gs[1].msg, gs[1].msg)
put(gs[1], 0.0, R + 500, 0.0)
fly(ds, gs, 2)
check("edge: outside: RETURN TO FIELD and the count", ds[1].edge == 2
      and gs[1].msg == "RETURN TO FIELD %d" % int(duel.EDGE_TIME), gs[1].msg)
fly(ds, gs, int(5.0 / DT))
check("edge: the count goes down", gs[1].msg.startswith("RETURN TO FIELD")
      and int(gs[1].msg.split()[-1]) <= int(duel.EDGE_TIME) - 4 and not gs[1].over, gs[1].msg)
put(gs[1], 0.0, 0.0, 0.0)
fly(ds, gs, 2)
check("edge: back inside: the count stops and resets", ds[1].edge == 0
      and ds[1].edge_t == duel.EDGE_TIME and not gs[1].over and "BACK" in gs[1].msg, gs[1].msg)
put(gs[1], 0.0, -(R + 500), 0.0)
fly(ds, gs, int(duel.EDGE_TIME / DT) + 4)
check("edge: out of time: destroyed (the DEBUG cheat too) and disqualified",
      gs[1].over and ds[1].slot in ds[1].dq and ds[1]._is_out(ds[1].slot))
check("edge: the others hear it: LEFT THE FIELD, out on their side too",
      ds[1].slot in ds[0].dq and "LEFT THE FIELD" in gs[0].msg, gs[0].msg)
t1 = ds[0].team_of(ds[1].slot)
check("edge: the other side wins the match (its last one out)", ds[0].result == 1 + (1 - t1),
      ds[0].result)
fly(ds, gs, int(duel.RESULT_FOR / DT) + 30)
check("edge: the next match: back in", not ds[0].dq and not ds[1].dq and not ds[0]._is_out(ds[1].slot))

# three players: the match goes on, and the one who left stays out
ds, gs = ctf(3, [PI, PI, PI], dense=True)
tm = [ds[0].team_of(d_.slot) for d_ in ds]
q = [i for i in range(1, 3) if tm.count(tm[i]) == 2][0]     # one with a team-mate
put(gs[q], 0.0, 0.0, R + 700)
fly(ds, gs, int(duel.EDGE_TIME / DT) + 4)
ol = ds[q].over_lines()
check("edge: the end screen says DISQUALIFIED", ol[0][0] == "DISQUALIFIED" and "LEFT" in ol[1][0], ol)
check("edge: a team-mate still in: the match goes on", ds[0].result == 0, ds[0].result)
fly(ds, gs, int(10.0 / DT))
check("edge: no respawn after leaving the field", gs[q].over and ds[q]._is_out(ds[q].slot))

# build 263 (Brian: "player keeps flag when disqualified"): a carrier who leaves the field
# drops the flag: it goes home, on every device
ds, gs = ctf(3, [PI, PI, PI], dense=True)
tm = [ds[0].team_of(d_.slot) for d_ in ds]
q = [i for i in range(1, 3) if tm.count(tm[i]) == 2][0]
k = 1 - tm[q]
zr = ds[0].ring_z() * (1 if k else -1)
gs[q].god = True
put(gs[q], 0.0, 0.0, zr - 300.0)
fly(ds, gs, 1)
put(gs[q], 0.0, 0.0, zr + 300.0)
fly(ds, gs, 4)
check("263: through the other side's ring: carrying its flag", ds[0].carrier[k] == ds[q].slot,
      ds[0].carrier)
put(gs[q], 0.0, R + 700, 0.0)
fly(ds, gs, int(duel.EDGE_TIME / DT) + 6)
check("263: disqualified carrying it: the flag goes home, on every device",
      ds[q]._is_out(ds[q].slot) and all(d_.carrier[k] == duel.NOBODY for d_ in ds),
      [d_.carrier for d_ in ds])
check("263: ... and its ring is no longer grey", cockpit.flag_lamp(gs[q]) is not True
      and ds[1].rings[k].rgb == duel.TEAM_RGB[k], ds[1].rings[k].rgb)

# however a carrier ends up out (a KILLED missed, out of lives), the host sends the flag home
ds, gs = ctf(3, [PI, PI, PI])
tm = [ds[0].team_of(d_.slot) for d_ in ds]
q = [i for i in range(1, 3) if tm.count(tm[i]) == 2][0]
k = 1 - tm[q]
zr = ds[0].ring_z() * (1 if k else -1)
put(gs[q], 0.0, 0.0, zr - 300.0)
fly(ds, gs, 1)
put(gs[q], 0.0, 0.0, zr + 300.0)
fly(ds, gs, 4)
ds[0].dq.add(ds[q].slot)            # (out, with nothing else said)
fly(ds, gs, 8)
check("263: a carrier out of the match by any route: the host sends the flag home, everyone hears",
      all(d_.carrier[k] == duel.NOBODY for d_ in ds) and ds[0].result == 0,
      ([d_.carrier for d_ in ds], ds[0].result))

# build 263: our team for the Pi's dashboard (under the left-hand bars)
tmk = [cockpit.team_mark(g_) for g_ in gs]
check("263: team_mark: each player's own team name and colour",
      all(m == (duel.TEAM_NAMES[ds[0].team_of(d_.slot)], duel.TEAM_RGB[ds[0].team_of(d_.slot)])
          for m, d_ in zip(tmk, ds)), tmk)
check("263: team_mark: none outside multiplayer", cockpit.team_mark(flight(1)) is None)
ds[1].mode = duel.FFA
check("263: team_mark: none in a mode without teams", cockpit.team_mark(gs[1]) is None)
ds[1].mode = duel.CTF

# a team game: a side all out by leaving the field loses (no LIVES set)
ds, gs = ctf(2, [PI, PI], dense=True)
ds[0].lives = 0
put(gs[1], R + 800, 0.0, 0.0)
fly(ds, gs, int(duel.EDGE_TIME / DT) + 6)
t1 = ds[0].team_of(ds[1].slot)
check("edge: a team all out of the field loses (LIVES off)", ds[0].result == 1 + (1 - t1), ds[0].result)

# build 264 (Brian: "the out of bounds did not trip"): NORMAL and NONE have the edge too
for devs, want in (([PI, PI], 0), ([PI, BADGE], duel.FIELD_NONE)):
    ds, gs = ctf(2, devs)
    check("264: the field is %s" % duel.FIELD_NAMES[want], ds[1].field_size == want, ds[1].field_size)
    r_ = field.sphere_r(ds[1].field_size, ds[1].ring_z())
    gs[1].god = True
    put(gs[1], 0.0, r_ - duel.EDGE_WARN + 300, 0.0)
    fly(ds, gs, 2)
    check("264: %s field: near the edge, FIELD EDGE" % duel.FIELD_NAMES[want],
          ds[1].edge == 1 and "FIELD EDGE" in gs[1].msg, gs[1].msg)
    put(gs[1], 0.0, r_ + 500, 0.0)
    fly(ds, gs, int((duel.EDGE_TIME + 1) / DT))
    check("264: %s field: outside too long, disqualified" % duel.FIELD_NAMES[want],
          gs[1].over and ds[1]._is_out(ds[1].slot))

# build 264: a party's game left (Esc twice) or ended: back in the host's lobby, not the
# MULTIPLAYER page; not a party: the MULTIPLAYER page as before
for party in (True, False):
    ds, gs = ctf(2, [PI, PI], party=party)
    hp = ds[1].host_p
    ds[1].stop(gs[1])                   # the guest leaves (ace._to_lobby)
    w = "party" if party else "no party"
    check("264 %s: a guest who leaves: %s" % (w, "asks its host again" if party else "the lobby"),
          (ds[1].role == duel.JOIN and ds[1].host_p is hp) if party
          else (ds[1].role == duel.LOBBY and ds[1].host_p is None), (ds[1].role, ds[1].host_p))
    ds[0].stop(gs[0])                   # the host ends it
    check("264 %s: the host: %s" % (w, "hosting again, same mode" if party else "the lobby"),
          (ds[0].role == duel.HOST and ds[0].mode == duel.CTF and ds[0].party_on) if party
          else ds[0].role == duel.LOBBY, ds[0].role)
    if party:
        for _ in range(10):
            for d_ in ds:
                d_.lobby_step(DT)
        check("264: the host has the guest back in its lobby", ds[1].accepted() and ds[1] .host_party())
ds, gs = ctf(2, [PI, PI], party=True)
for _ in range(int(duel.GONE / DT) + 10):   # the host has gone (LOST): nobody to ask
    ds[1].lobby_step(DT)
    ds[1].host_p.t = duel.GONE + 1
ds[1].stop(gs[1])
check("264: the host gone: the guest goes to the lobby", ds[1].role == duel.LOBBY)

# build 233 (the badge's speed): a rock smaller than ROCK_WIRE on screen is a diamond or a dot,
# drawn without draw_ship, all in one go; one to be filled is still drawn in full
check("233: the badge's defaults: ROCK_WIRE 40, FILLS_MAX 1",
      config.rock_wire == 40 and config.rock_fills == 1)
cockpit.SOLID_SHIPS = False
g = flight(4)
g.objs[:] = []
g.field = []
for i in range(5):          # five big rocks far off side by side (each about 10 px): markers
    _, r = rock_game(at=(0, 0, 0))
    r.x = -8000.0 + 4000.0 * i
    r.z = 20000.0
    g.objs.append(r)
    g.field.append(r)
seen = {}
cockpit.draw_ship = spy
c = CountCtx()
cockpit.VIEW_HW = cockpit.VIEW_HH = 120
cockpit._draw_world(c, g)
cockpit.draw_ship = real
check("233: far rocks: no draw_ship", not seen, len(seen))
check("233: ... a diamond each (4 lines)", c.n_lines == 4 * 5, c.n_lines)
cockpit.ROCK_WIRE = 0
seen = {}
cockpit.draw_ship = spy
cockpit._draw_world(CountCtx(), g)
cockpit.draw_ship = real
check("233: ROCK_WIRE 0 (the Pi): every rock through draw_ship", len(seen) == 5, len(seen))
cockpit.ROCK_WIRE = config.rock_wire
g, o = rock_game(at=(0, 0, 9000))       # about 23 px: under ROCK_WIRE, but hides a ship
t = target(g, 30000)
check("233: a small-looking rock hiding a ship: still filled", draw_count(g) == 1, draw_count(g))

# build 234: a big rock close by: no point handed to ctx past +-LIM (the badge's ctx keeps
# coordinates x 8 in 16 bits, so a corner just past the near plane, thousands of pixels out,
# wrapped round into a line across the screen)
class RecCtx(CountCtx):
    def __init__(self):
        CountCtx.__init__(self)
        self.far = 0

    def _see(self, x, y):
        self.far = max(self.far, abs(x), abs(y))
        return self

    def move_to(self, x, y):
        return self._see(x, y)

    def line_to(self, x, y):
        self.n_lines += 1
        return self._see(x, y)


worst = 0
lines_seen = 0
for zc in range(-900, 3000, 37):
    for xc in (0.0, 400.0, -900.0, 1500.0, 3000.0):
        for spin in (0.0, 0.5, 1.1):
            g, o = rock_game(at=(xc, 200.0, float(zc)))
            c_, s_ = math.cos(spin), math.sin(spin)
            o.m[:] = [c_, s_, 0.0, -s_, c_, 0.0, 0.0, 0.0, 1.0]
            o.mstale = False
            for solid in (False, True):
                r = RecCtx()
                cockpit.VIEW_HW = cockpit.VIEW_HH = 120
                cockpit.draw_ship(r, o, (1, 1, 1), cockpit.WIRE_MIN, solid)
                worst = max(worst, r.far)
                lines_seen += r.n_lines
check("234: a rock close by: nothing past +-LIM handed to ctx", worst <= cockpit.LIM, worst)
check("234: ... and its lines still drawn", lines_seen > 1000, lines_seen)
a = RecCtx()
cockpit._line(a, -5000, 0, 5000, 0)
check("234: _line cuts a long line to the square", a.far == cockpit.LIM and a.n_lines == 1, a.far)
a = RecCtx()
cockpit._line(a, 5000, 5000, 6000, 3000)
check("234: _line: a line wholly outside: nothing", a.n_lines == 0)
check("234: _clip_poly cuts a big triangle to the square",
      max(max(abs(x), abs(y)) for x, y in cockpit._clip_poly([(-9000, -50), (9000, -50), (0, 9000)]))
      <= cockpit.LIM)

# a player behind a rock: no name under them (Brian, 2026-12-08); the spectator shows it
g, o = rock_game(at=(0, 0, 3000))
t = target(g, 6000)
t.kind, t.label = "player", "ANN"
said = []
real_text = cockpit.text
cockpit.text = lambda ctx, s_, *a, **k: said.append(s_)
try:
    ctx = Ctx() if "Ctx" in globals() else None
    class _C:
        def __getattr__(self, n):
            return lambda *a, **k: self
    c = ctx or _C()
    cockpit._draw_obj(c, g, t)
    hidden_said = list(said)
    del said[:]
    cockpit.NAMES_THROUGH_ROCKS = True
    cockpit._draw_obj(c, g, t)
    spect_said = list(said)
    cockpit.NAMES_THROUGH_ROCKS = False
    del said[:]
    o.x = 3000.0
    cockpit._draw_obj(c, g, t)
    clear_said = list(said)
finally:
    cockpit.text = real_text
check("names: behind a rock, no name", "ANN" not in hidden_said, hidden_said)
check("names: the spectator's views show it anyway", "ANN" in spect_said, spect_said)
check("names: in the clear, the name", "ANN" in clear_said, clear_said)

# the convoy hides what is behind it (Brian, 2026-12-09): far to near, filled, on every device
g, o = rock_game(at=(0, 0, 3000))
g.field = []
g.objs.remove(o)
near = target(g, 2500)
far = target(g, 6000)
near.kind, far.kind, far.label = "convoy", "player", "ANN"
g.objs[:] = [near, far]             # (the convoy first in the list: drawing must sort)
seen = []
real_ds = cockpit.draw_ship
cockpit.draw_ship = lambda ctx, ob, rgb=None, wm=0, solid=False: (seen.append((ob.kind, solid)), True)[1]
try:
    cockpit.SOLID_SHIPS = False     # (as on the badge)
    cockpit._draw_world(c, g)
finally:
    cockpit.draw_ship = real_ds
check("convoy: drawn after the ship behind it, filled (badge too)",
      seen[-2:] == [("player", False), ("convoy", True)], seen)

# ---- RINGS (build 261): how far apart the flags are ----------------------------------------
hr = duel.Duel(Link(Air(), bytes([2, 0, 0, 0, 8, 9])), "BADGE", 1)
hr.host(duel.CTF)
check("261: RINGS on the HOSTING page in Capture Flag, on a badge too",
      "rings" in ace_commander.ace.AceCommander._host_rows(hr) and hr.rings_text() == "RINGS: NORMAL")
seen_r = []
for _ in range(3):
    hr.step_rings(1)
    seen_r.append(hr.rings_text())
check("261: RINGS steps NORMAL, FAR, NEAR, NORMAL", seen_r == ["RINGS: FAR", "RINGS: NEAR", "RINGS: NORMAL"],
      seen_r)
hr.set_mode(duel.TEAMS)
check("261: no RINGS line outside Capture Flag", "rings" not in ace_commander.ace.AceCommander._host_rows(hr))
key = lambda f: [(r.shape, r.x, r.y, r.z, r.axes, r.spin) for r in f]
check("261: NORMAL rings: the same fields as before",
      key(field.make(1234)) == key(field.make(1234, 0, 5000)) and
      key(field.make(77, 1)) == key(field.make(77, 1, duel.RING_Z)))
for ri, name in ((1, "NEAR"), (2, "FAR")):
    rz = duel.RING_DISTANCES[ri]
    for kind in (0, 1, 3):
        ok_r = True
        for seed in range(0, 65536, 4999):
            f = field.make(seed, kind, rz)
            want = 24 if kind == 0 else None
            if want and len(f) != want:
                ok_r = False
            tube = (int(rz) - 1500, int(rz) + 2500)
            for i, a in enumerate(f):
                if i and not field._clear(a.x, a.y, a.z, a.far, tube):
                    ok_r = False        # (the blocker, f[0], is always in the middle)
                for b in f[i + 1:]:
                    if math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) < a.far + b.far + field.GAP:
                        ok_r = False
            ends = [duel.spawn_pose(duel.CTF, 0, team=t, mate=m, ring_z=rz)[:3]
                    for t in (0, 1) for m in range(4)]
            if not all(math.dist(p, (r.x, r.y, r.z)) > r.far + 1000 for p in ((0, 0, -rz), (0, 0, rz))
                       for r in f) or not all(math.dist(p, (r.x, r.y, r.z)) > r.far + 300
                                              for p in ends for r in f):
                ok_r = False
            if not all(math.dist(p, (0, 0, 0)) < field.sphere_r(kind, rz) - duel.EDGE_WARN
                                for p in ends):
                ok_r = False            # (no FIELD EDGE warning at the start)
        check("261: %s rings, %s field: rocks clear of the rings (1000), starts (300) and tubes"
              % (name, duel.FIELD_NAMES[kind]), ok_r)
    ds, gs = ctf(2, [PI, PI], dense=True, rings=int(rz))
    rw = [[o.world for o in d_.rings] for d_ in ds]
    check("261: %s rings: sent in START, both games' rings at %d" % (name, rz),
          ds[1].ring_dist == int(rz) and rw[0] == rw[1] == [(0, 0, -int(rz)), (0, 0, int(rz))], rw)
    check("261: %s rings: the same rocks in both games" % name,
          [(rk.x, rk.z) for rk, _ in ds[0].rocks] == [(rk.x, rk.z) for rk, _ in ds[1].rocks])
    zs = [g_.world_pose()[2] for g_ in gs]
    check("261: %s rings: each starts behind its own ring" % name,
          zs[0] < -rz - 1000 and zs[1] > rz + 1000, zs)
ds, gs = ctf(2, [PI, PI], rings=3000)
rz = duel.RING_DISTANCES[1]
gs[1].set_anchor(0.0, 0.0, -rz + 300.0, duel.spawn_pose(duel.CTF, 0, team=0)[3])
gs[1].speed = 0.0
fly(ds, gs, 1)
gs[1].set_anchor(0.0, 0.0, -rz - 300.0, duel.spawn_pose(duel.CTF, 0, team=0)[3])
fly(ds, gs, 4)
check("261: NEAR rings: through red's ring at its own distance takes the flag",
      ds[0].carrier[0] == ds[1].slot, ds[0].carrier)
ds, gs = ctf(2, [PI, PI])
check("261: NORMAL by default (0 on the air: what older devices do)",
      ds[1].ring_dist == 5000 and ds[1].ring_z() == duel.RING_Z)

# build 262: a server sets any distance, RING_MIN to RING_MAX in RING_STEPs
hs = duel.Duel(Link(Air(), bytes([2, 0, 0, 0, 8, 10])), "SERVER", 1)
hs.is_server = True
hs.host(duel.CTF)
got = [hs.rings_text()]
hs.step_rings(1)
got.append(hs.rings_text())
for _ in range(40):
    hs.step_rings(-1)
got.append(hs.rings_text())
for _ in range(40):
    hs.step_rings(1)
got.append(hs.rings_text())
check("262: a server's RINGS: a number in 500s, 2500 to 10000, presets named",
      got == ["RINGS: 5000 (NORMAL)", "RINGS: 5500", "RINGS: 2500", "RINGS: 10000"], got)
check("262: every distance survives the air", all(duel.ring_from(*duel.ring_code(z)) == z
                                                   for z in range(duel.RING_MIN, duel.RING_MAX + 1, 500)))
check("262: the presets keep their old codes (older devices: NORMAL is 0)",
      [duel.ring_code(z) for z in (5000, 3000, 7500)] == [(0, 0), (1, 0), (2, 0)])
for z in (2500, 6500, 10000):
    ds, gs = ctf(2, [PI, PI], dense=True, rings=z)
    rw = [[o.world for o in d_.rings] for d_ in ds]
    zs = [g_.world_pose()[2] for g_ in gs]
    check("262: rings at %d: in START, both games the same, starts behind" % z,
          ds[1].ring_dist == z and rw[0] == rw[1] == [(0, 0, -z), (0, 0, z)]
          and zs[0] < -z - 1000 and zs[1] > z + 1000, (ds[1].ring_dist, rw, zs))
    check("262: rings at %d: convoy options and FIELD unharmed" % z,
          ds[1].convoy_level == ds[0].convoy_level and ds[1].pmax_i == ds[0].pmax_i
          and ds[1].field_size == 1 and not ds[1].starts3d)
ok_c = True
for z in range(duel.RING_MIN, duel.RING_MAX + 1, 500):
    for kind in (0, 1, 3):
        for seed in range(0, 65536, 9973):
            f = field.make(seed, kind, z)
            tube = (z - 1500, z + 2500)
            ends = [duel.spawn_pose(duel.CTF, 0, team=t, mate=m, ring_z=z)[:3] for t in (0, 1) for m in range(4)]
            if (kind == 0 and len(f) != 24) or any(i and not field._clear(a.x, a.y, a.z, a.far, tube)
                                                   for i, a in enumerate(f)):
                ok_c = False
            if not all(math.dist(p, (r.x, r.y, r.z)) > r.far + 1000 for p in ((0, 0, -z), (0, 0, z)) for r in f):
                ok_c = False
            if not all(math.dist(p, (r.x, r.y, r.z)) > r.far + 300 for p in ends for r in f):
                ok_c = False
            if not all(math.dist(p, (0, 0, 0)) < field.sphere_r(kind, z) - duel.EDGE_WARN for p in ends):
                ok_c = False
check("262: every server distance, every field: rocks clear, starts inside the edge", ok_c)

print("ALL FIELD TESTS PASSED" if not fails else "%d FAILED: %s" % (len(fails), ", ".join(fails)))
sys.exit(1 if fails else 0)
